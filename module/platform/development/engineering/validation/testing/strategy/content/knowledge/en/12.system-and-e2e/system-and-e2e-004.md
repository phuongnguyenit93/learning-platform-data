# Choosing Verification via UI, API, or Combined Interfaces

Within the validation testing strategy (**VALIDATION_TESTING_STRATEGY**), system testing and end-to-end testing must verify product behavior at meaningful boundaries. A behavior can be verified through the user interface (UI), through the application programming interface (API), or by combining both. Making the right choice enables the team to test real risks, produce clear evidence, and keep the test suite stable.

No single testing interface fits every objective. UI tests show whether users can perform actions and receive proper results on the interface. API tests show how the system handles requests, business rules, and data across the API contract. Combined testing can verify that a UI action produces the right result in the API or database, or that API-prepared data renders properly in the UI. Decisions should be driven by requirements, risks, and missing evidence.

## 1. Distinguishing UI and API verification

### 1.1. Verification via the user interface

UI tests interact with the product through what users see and operate: browsers, mobile apps, desktops, or specialized devices. Tests click buttons, enter data, choose menus, navigate, read messages, and check rendered state.

UI tests are suited to verify:

- Elements render properly and are interactive.
- Navigation flows, forms, loading states, and error messages.
- Behavior dependent on browsers, devices, screen sizes, or access permissions.
- Usability, accessibility, and keyboard or screen-reader interactions.
- Users completing a critical journey from start to finish.
- Backend data being presented accurately and updated properly on the interface.

For example, in a login flow, a UI test can verify that a user enters credentials, submits the form, sees an error message for a wrong password, and is redirected to the main page upon successful login.

UI tests provide evidence close to the user experience, yet they are generally slower and more sensitive to rendering, animations, networking, shared data, and UI changes. They are also inefficient for checking hundreds of data combinations or every API error code.

### 1.2. Verification via API

API tests send requests directly to endpoints or service interfaces, then verify status codes, headers, payloads, errors, data, and observable side effects.

API tests are suited to verify:

- Business rules enforced through requests.
- Authentication, authorization, and resource ownership.
- Request/response schemas, status codes, and error representations.
- Creating, updating, querying, and deleting data.
- Idempotency, pagination, filtering, sorting, and rate limiting.
- API compatibility across versions or consumers.
- Behavior on bad input, dependency timeouts, or service rejections.

For instance, a test sends an order-creation request with a valid cart and verifies the API returns a creation success code with an `orderId`, accurate total amount, and proper initial status.

API tests are generally faster and more stable than UI tests for backend rules. They also cover numerous data variants at low cost. Still, an API returning the right output does not prove users can find the action button, fill out the form, or understand messages on the interface.

### 1.3. Comparing UI tests and API tests

| Aspect | UI test | API test |
|---|---|---|
| Interaction point | User interface in browser or device. | Endpoint or service interface. |
| Primary evidence | Visual display and user interaction behavior. | Responses, contracts, business rules, and data via API. |
| Speed | Typically slower due to UI initialization and rendering waits. | Typically faster, easy to run many variants. |
| Stability | Can be sensitive to layout, animations, selectors, and browser environment. | Usually more stable, though still dependent on environment and data. |
| Strong scope | Navigation, display, interactions, accessibility, and user journeys. | Backend logic, authentication, authorization, data, schema, and errors. |
| Limitations | Hard to test many data combinations thoroughly and hard to isolate backend defects. | Does not prove the UI works or renders results accurately. |
| When appropriate | Risk lies in user experience or UI integration. | Risk lies in contracts and backend behavior. |

A test called a system test or E2E test does not have to operate through the UI. API tests can exercise the system broadly if they traverse the real components requiring verification. Test layer names should reflect scope and objective, not merely the tool used.

## 2. When to choose UI testing

Prioritize UI tests when the behavior to verify can only be fully evaluated through the interface or when the UI itself is a primary risk area.

### 2.1. Interactive behavior and navigation

UI tests are needed when requirements concern how users operate:

- A button or link functions properly.
- Forms validate inputs and display errors beside the right fields.
- Users navigate to the right page or next step.
- Modals, menus, tabs, filters, and open/close states behave correctly.
- Keyboard operations and focus order meet requirements.
- Loading, disabled, and retry states are presented properly.

For example, the API might create an order successfully, yet the "Place Order" button gets wrongly disabled when a user enters a valid postal code. An API test would never catch this defect.

### 2.2. Data presentation and user feedback

Use UI tests when verifying:

- Prices, dates, currencies, or statuses are formatted properly.
- Success and error messages are clear and non-misleading.
- Data updates after saving or reloading the page.
- Tables, charts, lists, and pagination display accurately.
- Content adapts by role, language, or configuration.
- Empty states, large datasets, and long strings render properly.

For example, the API returns `totalAmount` as `120000`, yet the UI displays the wrong unit or rounds incorrectly. UI verification is needed to confirm presentation.

### 2.3. Browser, device, and accessibility differences

If the product supports multiple browsers, operating systems, screen sizes, or input methods, select UI tests for high-risk combinations.

Checks may include:

- Responsive layouts at committed screen breakpoints.
- Touch, mouse, and keyboard interactions.
- Focus, labels, error announcements, and accessible states.
- Language display, fonts, special characters, and long content.
- File download, upload, camera, or device permissions when used by the product.

Do not run every business case on every browser. Select a platform matrix based on usage levels, support commitments, and defect history. Backend rules independent of browsers should be checked via APIs or lower layers.

## 3. When to choose API testing

API tests fit when objectives sit in system logic, data, or communication contracts and do not require proving UI operations.

### 3.1. Business rules and data variants

Use API tests to verify cases such as:

- Valid, invalid, and boundary-value inputs.
- Pricing calculation rules, limits, conditions, and states.
- Different roles or access permissions.
- Resource state before and after operations.
- Duplicate requests, idempotency, and update conflicts.
- Pagination, filtering, and sorting with representative data.

For instance, an order search API may need tests across combinations of status, creation date, owner, and result pages. Checking these variants via API is far faster than manipulating every filter in the UI.

### 3.2. Contracts and compatibility

API tests or contract tests help verify:

- HTTP methods, paths, headers, and content types.
- Required fields, data types, and nullable rules.
- Status codes for success and errors.
- API schemas and versioning.
- Handling of unknown or newly introduced fields.
- Backward compatibility with supported clients.

For example, an API changes a field from `customerId` to `accountId`. Contract tests catch incompatible older consumers before UI tests even run.

### 3.3. Security and authorization at service boundaries

API tests are especially effective for testing direct access:

- Unauthenticated users cannot access protected endpoints.
- Users cannot read or modify another user's resources.
- Read-only roles cannot execute write operations.
- Expired or invalidly signed tokens are rejected.
- Sensitive data does not appear in responses beyond permitted scope.
- Administrative endpoints are properly protected.

The UI might hide unauthorized buttons, but that does not prove the API rejects direct requests. Permission checks must occur at the relevant security boundary.

### 3.4. Side effects and persisted data

API tests can verify resource creation or updates by reading back via public APIs or inspecting state through approved test mechanisms. For persistence risks, ensure tests traverse real storage paths rather than mocking repositories.

For example, send an order cancellation request, verify a subsequent query returns `CANCELLED`, and verify refund details are represented accurately if part of the contract.

## 4. When to combine UI and API

Combined testing helps when a conclusion needs evidence from both user experience and backend behavior. The team can use APIs to prepare data, perform an action through the UI, and verify results via API; or perform an operation via API and verify the UI displays the updated data.

### 4.1. UI performs the action, API verifies the outcome

This fits when proving both that users can complete the operation and that the backend stores the outcome correctly.

Example:

1. Create a test account and initial data via API.
2. Log in through the UI.
3. User updates the shipping address.
4. UI displays a save confirmation message.
5. Call the profile-read API and verify the saved address matches.

The UI proves the interaction flow; the API provides independent confirmation of backend state.

Ensure the verification API is a proper observation interface and does not bypass the behavior under test. If the goal includes confirming the user actually sees the saved data after reload, add a page-reload step and check the UI again.

### 4.2. API prepares data, UI verifies presentation

This fits when setup data is complex or cumbersome to create through the UI.

Example:

1. Call API to create an order in `DELIVERED` state.
2. Log in with an authorized viewer account.
3. Open the order history page.
4. Verify the order appears with accurate date, total, and delivery status.

The API creates data quickly with deterministic state. The UI test focuses on presentation and user data access.

However, if requirements cover the full order-creation journey, preparing the order via API bypasses that step. In that case, maintain a separate UI test executing the creation flow.

### 4.3. API verifies state, UI verifies notifications and navigation

Some behaviors involve both backend outcomes and visual feedback:

- After canceling an order, API returns `CANCELLED` and UI shows confirmation notice.
- After updating permissions, API reflects new role and UI displays only permitted features.
- After submitting a form, API returns validation error and UI displays error beside the right field.
- After payment, API shows completed transaction and UI displays the confirmation page.

In these cases, both assertion types provide complementary evidence. There is no need to repeat every API test dataset in the UI; pick representative cases to verify the connection between both sides.

### 4.4. Distinguishing combined testing from checking the same thing twice

Combining UI and API does not automatically make a test stronger. If both merely confirm the same trivial status without checking an extra boundary, cost rises while evidentiary value barely changes.

Before adding assertions, state each distinct question:

- UI: can the user perform the operation and receive proper feedback?
- API: did the backend persist and return the right state?
- Combined: did the real UI action produce the matching backend state, and does the UI reflect that state?

## 5. Decision matrix for UI, API, or combined approaches

The table below guides initial approach selection by objective.

| Objective to verify | Preferred approach | Rationale |
|---|---|---|
| Pricing rules and boundary values | API or unit tests at suitable layer | Numerous data combinations need fast execution. |
| API schemas and error codes | API/contract test | Objective sits at the service contract. |
| Endpoint authorization | API test | Direct requests must be tested at the security boundary. |
| Buttons, forms, and navigation | UI test | Behavior emerges only through the interface. |
| Responsiveness and accessibility | UI test | Requires observing layout and interaction methods. |
| Post-action data state | API test or integration test | Can re-read data across service boundary or data store. |
| User acts and backend persists accurately | UI + API | Requires evidence from both interaction and state. |
| Backend data displays properly | API setup + UI | API creates input state; UI verifies presentation. |
| Critical checkout journey | UI E2E + selective API assertions | Needs verification of both experience and transaction result. |
| Multi-browser compatibility | UI test | API tests do not check rendering or browser behavior. |

Quick guiding questions:

- If a user skips the UI and calls the API directly, is the tested behavior still meaningful? If yes, API testing may fit.
- If the API responds accurately yet users can still encounter defects, is UI testing necessary? If yes, test the interface.
- If you must prove UI actions produce exact backend state, are both needed? If yes, design a combined scenario with distinct assertions for each side.

## 6. Designing reliable combined test flows

A combined test must define clear roles for each interface, dataset, and checkpoint. Otherwise, tests turn complex and hard to diagnose.

### 6.1. Defining entry point and primary action

Specify whether the test begins via API or UI, and which action must happen through the real interface.

For example, if testing a user changing their shipping address, the address-change action must occur in the UI. If creating historical orders is merely preparation, API setup saves time.

### 6.2. Preparing data via API under control

API setup can create users, roles, orders, or required states. Data must:

- Carry a unique identifier per run.
- Stay independent of other tests' data.
- Have a clear initial state.
- Be cleaned up or isolated after testing.
- Contain no real secrets or unnecessary personal data.

If API setup bypasses behavior within the target test scope, create a separate test covering that behavior via UI or API appropriately.

### 6.3. Executing target actions via UI

Use stable selectors such as roles, accessible names, or managed test IDs. Prefer interactions closely matching real user actions. Avoid relying on pixel coordinates or overly deep DOM structures unnecessarily.

Wait on meaningful conditions—button enabled, notification visible, loading complete, or page transitioned to expected state. Avoid long fixed waits because they slow suites and still fail when environments run slower than expected.

### 6.4. Verifying backend via API

After UI actions, call APIs reading relevant data or state. Check fields meaningful to the objective, such as:

- Resource ID.
- Business status.
- Amount, currency, or updated fields.
- Timestamp and owner.
- Asynchronous processing status.

If data updates asynchronously, use bounded polling with clear conditions rather than querying once and assuming readiness.

### 6.5. Re-verifying UI when needed

If the objective includes users seeing the updated state, reload or navigate to the appropriate screen and verify the UI reflects backend state accurately. This catches stale caches, sync bugs, or faulty display mappings.

### 6.6. Data cleanup and evidence retention

Clean up test-created resources safely. Record test IDs, sanitized requests/responses, useful screenshots, trace IDs, and assertion results. When a test fails, evidence must clearly show whether the defect happened in UI interaction, API processing, or synchronization.

## 7. Example: testing an ordering flow

Suppose users can place orders on a website. The flow covers login, viewing cart, selecting address, confirming order, calling checkout API, saving the order, and displaying confirmation.

### 7.1. Decomposing objectives

| Objective | UI | API | Combined |
|---|---|---|---|
| User can open cart | Verify navigation and display. | Not needed for UI goal. | API creates cart beforehand as data setup. |
| Total calculated properly | One representative scenario shows total. | Test numerous price, tax, and discount combinations. | Verify one representative order displays backend-returned total accurately. |
| Invalid address rejected | Check error shown beside field. | Check error code and response schema. | Submit via UI then verify response or non-creation of order. |
| Order created properly | Verify confirmation page. | Check creation, status, and returned data. | UI submits order; API reads order by ID to confirm. |
| User cannot view others' orders | Verify page shows no unauthorized data. | Call endpoint directly as another user and verify denial. | Combine when needing proof neither API nor UI leaks data. |

### 7.2. Combined flow example

An E2E scenario might execute:

1. API creates test account and cart containing one product.
2. UI logs in with that account.
3. UI opens cart and verifies product and displayed total.
4. UI selects address and clicks confirm order.
5. UI displays confirmation page with order ID.
6. API reads the order by that ID and verifies owner, total, address, and status.
7. UI reloads the order detail page and verifies status remains accurate.

Each step answers a distinct question: API setup creates input data; UI verifies user behavior; API assertion confirms backend state; UI reload checks stable presentation after server response.

If the objective is solely testing the order-creation API, do not launch a browser. If the objective is solely rendering an existing order state, create the order via API and test only the UI. Combine both only when requirements or risks demand evidence from both sides.

## 8. Security and consistency when combining UI and API

Combining interfaces introduces risks if tests use overly broad privileges or bypass controls real users must pass.

### 8.1. Preserving accurate authentication context

If the UI uses session cookies, CSRF tokens, or an auth mechanism different from API tests, do not assume API tokens fully substitute for the login journey. Clarify objectives:

- If testing login, run via the in-scope UI or login protocol.
- If only preparing data, dedicated API test accounts or fixtures may be used.
- If testing authorization, use distinct roles and identities.
- If testing session expiration, trigger actual expiration or controlled simulation.

Never share production credentials in tests. Use test accounts with least privilege and manage secrets properly.

### 8.2. Preventing API setup from invalidating UI tests

If the goal is verifying a user can create a cart, pre-creating the cart via API bypasses that behavior. Use APIs for background data while keeping target actions in the UI.

Likewise, if testing an authentication flow, do not pre-authenticate via API and treat opening an authenticated page as proof that login works.

### 8.3. Handling eventual consistency

Some systems update data asynchronously. The UI might show `PENDING` while workers process. API assertions must understand the state model and wait for proper conditions within time limits.

Do not treat brief latency as a defect if the contract allows eventual consistency. Conversely, if state must update synchronously per requirements, verify that directly rather than loosening timeouts to mask bugs.

### 8.4. Avoiding reliance on unstable internal APIs

If a UI test calls an internal endpoint solely for test setup, restrict permissions and document it as a data-preparation mechanism. Do not use internal endpoints to verify user behavior if they can change independently of product contracts.

Prefer public APIs or managed test interfaces. If accessing internal data for diagnostics, keep it separate from main assertions and prevent tests from coupling to out-of-scope implementation details.

## 9. Evaluating quality and cost of the choice

After choosing UI, API, or combined testing, monitor whether the approach produces trustworthy evidence at reasonable cost.

Factors to review:

- **Execution time:** API tests suit high variant counts; UI tests should focus on critical behaviors.
- **Stability:** monitor flaky tests, timeouts, broken selectors, and shared data.
- **Diagnosability:** tests should pinpoint defects in UI, API, auth, data, or sync.
- **Representativeness:** do environments, browsers, configs, and data reflect tested risks?
- **Maintenance cost:** do layout tweaks break too many tests unnecessarily? Do API changes complicate setup?
- **Evidentiary value:** does each assertion verify an additional critical behavior or boundary?
- **Reproducibility:** can tests run independently with isolated data and clear cleanup?

Do not optimize purely for speed. A slow UI test serving as the sole evidence for a critical checkout flow may need to stay. Conversely, hundreds of UI tests re-checking identical backend rules can shift most variants into API tests.

## 10. Template for documenting decisions and test scope

Use this template when planning a system journey:

~~~text
Feature / journey name:
Version / environment:
Objective and risks:

Verification targets:
- User behavior:
- Backend rules:
- Data state:
- API contract:
- Accessibility / platform:

Test selection:
- UI tests:
- API tests:
- Combined UI + API:

Entry and exit points:
Test data and accounts:
Configuration / feature flags:
Dependencies and async states:

UI assertions:
API assertions:
Wait conditions and timeouts:
Data cleanup approach:
Retained evidence:

Limitations and assumptions:
Owner:
Completion criteria:
~~~

For every combined test, specify which actions run in the UI, what data is seeded via API, and which APIs verify results. This helps maintainers understand what the test proves and avoids accidentally skipping behaviors needing verification.

## 11. Common mistakes

- **Using UI alone for all backend rules:** slows tests and makes broad data coverage difficult.
- **Using API alone to conclude user experience works:** misses display, navigation, interaction, and accessibility bugs.
- **Combining UI/API without distinct goals:** adds redundant assertions without extra evidence.
- **Seeding via API what should be tested via UI:** causes the test to bypass the exact behavior requiring proof.
- **Asserting overly deep internals via API:** tightly couples tests to implementation and breaks on architectural changes.
- **Using overly privileged accounts:** masks authorization bugs and introduces environment risk.
- **Waiting fixed durations:** makes tests slow or flaky; wait on meaningful conditions instead.
- **Ignoring eventual consistency:** triggers false failures or hides real synchronization defects.
- **Skipping data cleanup:** causes test runs to interfere with each other.
- **Saving logs or screenshots containing sensitive data:** risks leaking user info or tokens.

## 12. Review checklist before finalizing UI/API strategy

- [ ] Test objectives are written as concrete behaviors or outcomes.
- [ ] Team identified what needs evidence from UI experience.
- [ ] Team identified what needs evidence from APIs or backend data.
- [ ] UI tests focus on interactions, rendering, navigation, and risky platforms.
- [ ] API tests focus on business rules, contracts, data, and security.
- [ ] Combined tests assign distinct roles to UI and API, avoiding duplicate assertions.
- [ ] API setup does not skip behaviors within UI test targets.
- [ ] Authentication and authorization use proper context and test roles.
- [ ] Wait conditions handle asynchronous states and eventual consistency.
- [ ] Data, accounts, configs, and cleanup are reproducible.
- [ ] Tests produce diagnostic logs and evidence without exposing sensitive data.
- [ ] Every test has an owner and risk-linked rationale for maintenance.

## Conclusion

Choosing UI, API, or a combination depends on what needs to be proven. UI tests verify that users can interact and receive proper feedback; API tests verify that the backend enforces contracts, rules, and data; combined tests prove actions in one interface reflect accurately in the other. When each layer holds a clear goal, data is controlled, and evidence ties to risk, system and E2E testing deliver high value while preserving speed and maintainability.
