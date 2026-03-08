#!/usr/bin/env python3
"""
RentEase Backend API Test Suite
Tests user registration, login, role selection, AI description generation, listings, and reviews
"""

import requests
import json
import sys
from datetime import datetime
import uuid
import time

class RentEaseAPITester:
    def __init__(self, base_url="http://localhost:8001"):
        self.base_url = base_url
        self.tokens = {}  # Store multiple user tokens
        self.users = {}   # Store user data
        self.test_results = {
            "passed": [],
            "failed": [],
            "critical_bugs": [],
            "flaky_endpoints": []
        }

    def log_result(self, test_name, success, message="", is_critical=False):
        """Log test result"""
        result = {
            "test": test_name,
            "success": success,
            "message": message,
            "timestamp": datetime.now().isoformat()
        }
        
        if success:
            self.test_results["passed"].append(result)
            print(f"✅ {test_name}: PASSED")
        else:
            self.test_results["failed"].append(result)
            print(f"❌ {test_name}: FAILED - {message}")
            if is_critical:
                self.test_results["critical_bugs"].append(result)
        
        if message:
            print(f"   {message}")

    def test_api_health(self):
        """Test if API is running"""
        try:
            response = requests.get(f"{self.base_url}/api", timeout=10)
            if response.status_code == 200:
                data = response.json()
                if data.get("status") == "healthy":
                    self.log_result("API Health Check", True, "API is running and healthy")
                    return True
                else:
                    self.log_result("API Health Check", False, f"API unhealthy: {data}", True)
                    return False
            else:
                self.log_result("API Health Check", False, f"HTTP {response.status_code}", True)
                return False
        except Exception as e:
            self.log_result("API Health Check", False, f"Connection error: {str(e)}", True)
            return False

    def test_register_without_role(self):
        """Test user registration without role selection"""
        test_user = f"testuser_{uuid.uuid4().hex[:8]}"
        test_email = f"{test_user}@example.com"
        test_password = "TestPassword123!"
        
        try:
            response = requests.post(f"{self.base_url}/api/auth/register", 
                json={
                    "name": test_user,
                    "email": test_email,
                    "password": test_password
                }, timeout=10)
            
            if response.status_code == 200:
                data = response.json()
                if (data.get("success") and 
                    data.get("requiresRoleSelection") == True and
                    data.get("user", {}).get("role") is None):
                    # Store user data for later tests
                    self.users["test_user"] = {
                        "name": test_user,
                        "email": test_email,
                        "password": test_password,
                        "id": data["user"]["id"]
                    }
                    self.tokens["test_user"] = data["token"]
                    self.log_result("Register Without Role", True, "User registered without role, requiresRoleSelection=True")
                    return True
                else:
                    self.log_result("Register Without Role", False, 
                        f"Unexpected response format: requiresRoleSelection={data.get('requiresRoleSelection')}, role={data.get('user', {}).get('role')}")
                    return False
            else:
                self.log_result("Register Without Role", False, f"HTTP {response.status_code}: {response.text}")
                return False
                
        except Exception as e:
            self.log_result("Register Without Role", False, f"Error: {str(e)}")
            return False

    def test_login_existing_user(self):
        """Test login with existing user (should show requiresRoleSelection)"""
        if "test_user" not in self.users:
            self.log_result("Login Existing User", False, "No test user available (register test must pass first)")
            return False
            
        user = self.users["test_user"]
        try:
            response = requests.post(f"{self.base_url}/api/auth/login",
                json={
                    "email": user["email"],
                    "password": user["password"]
                }, timeout=10)
            
            if response.status_code == 200:
                data = response.json()
                if (data.get("success") and 
                    data.get("requiresRoleSelection") == True and
                    data.get("user", {}).get("role") is None):
                    # Update token
                    self.tokens["test_user"] = data["token"]
                    self.log_result("Login Existing User", True, "Login successful, requiresRoleSelection=True for user without role")
                    return True
                else:
                    self.log_result("Login Existing User", False, 
                        f"Unexpected login response: requiresRoleSelection={data.get('requiresRoleSelection')}, role={data.get('user', {}).get('role')}")
                    return False
            else:
                self.log_result("Login Existing User", False, f"HTTP {response.status_code}: {response.text}")
                return False
                
        except Exception as e:
            self.log_result("Login Existing User", False, f"Error: {str(e)}")
            return False

    def test_role_selection_owner(self):
        """Test role selection for OWNER"""
        if "test_user" not in self.tokens:
            self.log_result("Role Selection (Owner)", False, "No test user token available")
            return False
            
        try:
            headers = {"Authorization": f"Bearer {self.tokens['test_user']}"}
            response = requests.post(f"{self.base_url}/api/user/select-role",
                json={"role": "OWNER"},
                headers=headers, timeout=10)
            
            if response.status_code == 200:
                data = response.json()
                if (data.get("success") and 
                    data.get("user", {}).get("role") == "OWNER"):
                    # Update user data
                    self.users["test_user"]["role"] = "OWNER"
                    self.log_result("Role Selection (Owner)", True, "Role set to OWNER successfully")
                    return True
                else:
                    self.log_result("Role Selection (Owner)", False, f"Role selection failed: {data}")
                    return False
            else:
                self.log_result("Role Selection (Owner)", False, f"HTTP {response.status_code}: {response.text}")
                return False
                
        except Exception as e:
            self.log_result("Role Selection (Owner)", False, f"Error: {str(e)}")
            return False

    def test_role_switching(self):
        """Test switching roles (Owner -> Customer -> Owner)"""
        if "test_user" not in self.tokens:
            self.log_result("Role Switching", False, "No test user token available")
            return False
            
        try:
            headers = {"Authorization": f"Bearer {self.tokens['test_user']}"}
            
            # Switch to CUSTOMER
            response = requests.post(f"{self.base_url}/api/user/select-role",
                json={"role": "CUSTOMER"},
                headers=headers, timeout=10)
            
            if response.status_code != 200 or not response.json().get("success"):
                self.log_result("Role Switching", False, "Failed to switch to CUSTOMER")
                return False
            
            # Switch back to OWNER
            response = requests.post(f"{self.base_url}/api/user/select-role",
                json={"role": "OWNER"},
                headers=headers, timeout=10)
            
            if response.status_code == 200:
                data = response.json()
                if (data.get("success") and 
                    data.get("user", {}).get("role") == "OWNER"):
                    self.log_result("Role Switching", True, "Successfully switched OWNER->CUSTOMER->OWNER")
                    return True
                else:
                    self.log_result("Role Switching", False, f"Failed to switch back to OWNER: {data}")
                    return False
            else:
                self.log_result("Role Switching", False, f"HTTP {response.status_code}: {response.text}")
                return False
                
        except Exception as e:
            self.log_result("Role Switching", False, f"Error: {str(e)}")
            return False

    def test_ai_description_generation(self):
        """Test AI description generation API"""
        if "test_user" not in self.tokens:
            self.log_result("AI Description Generation", False, "No test user token available")
            return False
            
        try:
            headers = {"Authorization": f"Bearer {self.tokens['test_user']}"}
            response = requests.post(f"{self.base_url}/api/ai/generate-description",
                json={
                    "title": "Beautiful 2BHK Apartment",
                    "type": "apartment",
                    "location": "Downtown Mumbai",
                    "price": "25000",
                    "facilities": "WiFi, AC, Parking, Kitchen"
                },
                headers=headers, timeout=30)  # AI calls might take longer
            
            if response.status_code == 200:
                data = response.json()
                if data.get("success") and data.get("description"):
                    description = data["description"]
                    if len(description) > 50:  # Should be substantial content
                        self.log_result("AI Description Generation", True, f"AI generated description ({len(description)} chars)")
                        return True
                    else:
                        self.log_result("AI Description Generation", False, f"Description too short: {description}")
                        return False
                else:
                    self.log_result("AI Description Generation", False, f"Invalid response format: {data}")
                    return False
            else:
                self.log_result("AI Description Generation", False, f"HTTP {response.status_code}: {response.text}", True)
                return False
                
        except Exception as e:
            self.log_result("AI Description Generation", False, f"Error: {str(e)}", True)
            return False

    def test_create_listing_owner_only(self):
        """Test creating listing (owner only)"""
        if "test_user" not in self.tokens:
            self.log_result("Create Listing (Owner Only)", False, "No test user token available")
            return False
            
        try:
            headers = {"Authorization": f"Bearer {self.tokens['test_user']}"}
            listing_data = {
                "title": "Test Apartment Listing",
                "type": "apartment",
                "price": 15000,
                "squareFeet": 850,
                "facilities": ["WiFi", "AC", "Parking"],
                "addressText": "123 Test Street, Mumbai",
                "latitude": 19.0760,
                "longitude": 72.8777,
                "description": "A beautiful test apartment",
                "bedrooms": 2,
                "bathrooms": 1,
                "images": ["https://example.com/image1.jpg"],
                "status": "available"
            }
            
            response = requests.post(f"{self.base_url}/api/listings",
                json=listing_data,
                headers=headers, timeout=10)
            
            if response.status_code == 200:
                data = response.json()
                if data.get("success") and data.get("listing"):
                    listing_id = data["listing"]["id"]
                    self.users["test_user"]["listing_id"] = listing_id
                    self.log_result("Create Listing (Owner Only)", True, f"Listing created with ID: {listing_id}")
                    return True
                else:
                    self.log_result("Create Listing (Owner Only)", False, f"Invalid response: {data}")
                    return False
            else:
                self.log_result("Create Listing (Owner Only)", False, f"HTTP {response.status_code}: {response.text}")
                return False
                
        except Exception as e:
            self.log_result("Create Listing (Owner Only)", False, f"Error: {str(e)}")
            return False

    def test_create_listing_customer_forbidden(self):
        """Test that customers cannot create listings"""
        # Create a customer user
        customer_user = f"customer_{uuid.uuid4().hex[:8]}"
        customer_email = f"{customer_user}@example.com"
        
        try:
            # Register customer
            response = requests.post(f"{self.base_url}/api/auth/register", 
                json={
                    "name": customer_user,
                    "email": customer_email,
                    "password": "TestPassword123!"
                }, timeout=10)
            
            if response.status_code != 200:
                self.log_result("Create Listing (Customer Forbidden)", False, "Failed to create customer user")
                return False
            
            customer_token = response.json()["token"]
            
            # Set role to CUSTOMER
            headers = {"Authorization": f"Bearer {customer_token}"}
            response = requests.post(f"{self.base_url}/api/user/select-role",
                json={"role": "CUSTOMER"},
                headers=headers, timeout=10)
            
            if response.status_code != 200:
                self.log_result("Create Listing (Customer Forbidden)", False, "Failed to set customer role")
                return False
            
            # Try to create listing as customer (should fail)
            listing_data = {
                "title": "Customer Listing (Should Fail)",
                "type": "room",
                "price": 5000,
                "squareFeet": 200,
                "facilities": [],
                "addressText": "123 Customer Street",
                "description": "This should not be allowed"
            }
            
            response = requests.post(f"{self.base_url}/api/listings",
                json=listing_data,
                headers=headers, timeout=10)
            
            if response.status_code == 403:
                self.log_result("Create Listing (Customer Forbidden)", True, "Customer correctly forbidden from creating listings")
                return True
            else:
                self.log_result("Create Listing (Customer Forbidden)", False, 
                    f"Expected 403, got {response.status_code}. Customers should not be able to create listings")
                return False
                
        except Exception as e:
            self.log_result("Create Listing (Customer Forbidden)", False, f"Error: {str(e)}")
            return False

    def test_get_listings(self):
        """Test getting all listings"""
        try:
            response = requests.get(f"{self.base_url}/api/listings", timeout=10)
            
            if response.status_code == 200:
                data = response.json()
                if data.get("success") and "listings" in data:
                    listings = data["listings"]
                    self.log_result("Get Listings", True, f"Retrieved {len(listings)} listings")
                    return True
                else:
                    self.log_result("Get Listings", False, f"Invalid response format: {data}")
                    return False
            else:
                self.log_result("Get Listings", False, f"HTTP {response.status_code}: {response.text}")
                return False
                
        except Exception as e:
            self.log_result("Get Listings", False, f"Error: {str(e)}")
            return False

    def test_get_single_listing(self):
        """Test getting a single listing by ID"""
        if "test_user" not in self.users or "listing_id" not in self.users["test_user"]:
            self.log_result("Get Single Listing", False, "No test listing ID available")
            return False
            
        listing_id = self.users["test_user"]["listing_id"]
        try:
            response = requests.get(f"{self.base_url}/api/listings/{listing_id}", timeout=10)
            
            if response.status_code == 200:
                data = response.json()
                if data.get("success") and data.get("listing"):
                    listing = data["listing"]
                    if listing.get("id") == listing_id:
                        self.log_result("Get Single Listing", True, f"Retrieved listing: {listing.get('title')}")
                        return True
                    else:
                        self.log_result("Get Single Listing", False, f"Wrong listing returned: {listing.get('id')}")
                        return False
                else:
                    self.log_result("Get Single Listing", False, f"Invalid response format: {data}")
                    return False
            else:
                self.log_result("Get Single Listing", False, f"HTTP {response.status_code}: {response.text}")
                return False
                
        except Exception as e:
            self.log_result("Get Single Listing", False, f"Error: {str(e)}")
            return False

    def test_reviews_api(self):
        """Test reviews API functionality"""
        if "test_user" not in self.users or "listing_id" not in self.users["test_user"]:
            self.log_result("Reviews API", False, "No test listing available")
            return False
        
        # Create a customer to write review
        customer_user = f"reviewer_{uuid.uuid4().hex[:8]}"
        customer_email = f"{customer_user}@example.com"
        
        try:
            # Register and setup customer
            response = requests.post(f"{self.base_url}/api/auth/register", 
                json={
                    "name": customer_user,
                    "email": customer_email,
                    "password": "TestPassword123!"
                }, timeout=10)
            
            if response.status_code != 200:
                self.log_result("Reviews API", False, "Failed to create reviewer user")
                return False
            
            customer_token = response.json()["token"]
            headers = {"Authorization": f"Bearer {customer_token}"}
            
            # Set role to CUSTOMER
            response = requests.post(f"{self.base_url}/api/user/select-role",
                json={"role": "CUSTOMER"},
                headers=headers, timeout=10)
            
            if response.status_code != 200:
                self.log_result("Reviews API", False, "Failed to set customer role for reviewer")
                return False
            
            listing_id = self.users["test_user"]["listing_id"]
            
            # Test getting reviews (should be empty initially)
            response = requests.get(f"{self.base_url}/api/reviews/{listing_id}", timeout=10)
            if response.status_code != 200:
                self.log_result("Reviews API", False, f"Failed to get reviews: HTTP {response.status_code}")
                return False
            
            # Create a review
            response = requests.post(f"{self.base_url}/api/reviews/{listing_id}",
                json={
                    "rating": 4,
                    "comment": "Great place, would recommend!"
                },
                headers=headers, timeout=10)
            
            if response.status_code == 200:
                data = response.json()
                if data.get("success") and data.get("review"):
                    # Verify the review was created
                    response = requests.get(f"{self.base_url}/api/reviews/{listing_id}", timeout=10)
                    if response.status_code == 200:
                        review_data = response.json()
                        if (review_data.get("success") and 
                            len(review_data.get("reviews", [])) > 0 and
                            review_data.get("stats", {}).get("totalReviews", 0) > 0):
                            self.log_result("Reviews API", True, f"Review created and retrieved successfully")
                            return True
                    
                    self.log_result("Reviews API", False, "Review created but not retrievable")
                    return False
                else:
                    self.log_result("Reviews API", False, f"Failed to create review: {data}")
                    return False
            else:
                self.log_result("Reviews API", False, f"HTTP {response.status_code}: {response.text}")
                return False
                
        except Exception as e:
            self.log_result("Reviews API", False, f"Error: {str(e)}")
            return False

    def run_all_tests(self):
        """Run all backend tests in sequence"""
        print("="*60)
        print("🧪 Starting RentEase Backend API Tests")
        print("="*60)
        
        tests = [
            self.test_api_health,
            self.test_register_without_role,
            self.test_login_existing_user,
            self.test_role_selection_owner,
            self.test_role_switching,
            self.test_ai_description_generation,
            self.test_create_listing_owner_only,
            self.test_create_listing_customer_forbidden,
            self.test_get_listings,
            self.test_get_single_listing,
            self.test_reviews_api
        ]
        
        for test in tests:
            print(f"\n{'─'*40}")
            print(f"Running: {test.__name__}")
            print('─'*40)
            try:
                test()
            except Exception as e:
                self.log_result(test.__name__, False, f"Test crashed: {str(e)}", True)
            
            time.sleep(0.5)  # Small delay between tests
        
        self.print_summary()
        return len(self.test_results["failed"]) == 0

    def print_summary(self):
        """Print test summary"""
        print("\n" + "="*60)
        print("📊 TEST SUMMARY")
        print("="*60)
        
        passed = len(self.test_results["passed"])
        failed = len(self.test_results["failed"])
        critical = len(self.test_results["critical_bugs"])
        
        print(f"✅ Passed: {passed}")
        print(f"❌ Failed: {failed}")
        print(f"🚨 Critical: {critical}")
        print(f"📈 Success Rate: {passed/(passed+failed)*100:.1f}%")
        
        if self.test_results["failed"]:
            print(f"\n🔍 FAILED TESTS:")
            for failure in self.test_results["failed"]:
                print(f"  • {failure['test']}: {failure['message']}")
        
        if self.test_results["critical_bugs"]:
            print(f"\n🚨 CRITICAL ISSUES:")
            for bug in self.test_results["critical_bugs"]:
                print(f"  • {bug['test']}: {bug['message']}")

def main():
    tester = RentEaseAPITester()
    success = tester.run_all_tests()
    
    # Save results for reporting
    with open("/app/test_results_backend.json", "w") as f:
        json.dump(tester.test_results, f, indent=2)
    
    return 0 if success else 1

if __name__ == "__main__":
    sys.exit(main())