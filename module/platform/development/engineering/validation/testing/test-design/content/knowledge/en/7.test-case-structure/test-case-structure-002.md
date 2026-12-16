# Writing Preconditions and Minimal Initial State

In **VALIDATION_TESTING_TEST_DESIGN**, a test case only yields reliable results when execution conditions and initial data are clearly defined. The exact same action can produce different outcomes depending on user permissions, object state, related data, and the environment in which the system is running. If these conditions are merely implied, different executors may prepare different data, making the test hard to reproduce or causing false failure attributions.

Preconditions describe what must be true before the test's action step begins. Initial state describes the concrete state of involved objects and data at that exact moment. Explicitly stating both parts ensures a test case can be prepared consistently, run independently, and linked to its expected result.

## 1. Distinguishing Preconditions from Initial State

The two concepts are related but not synonymous:

- **Precondition:** the set of conditions regarding actors, permissions, environment, configuration, dependent services, and context that must be satisfied before executing the test.
- **Initial state:** the concrete data and status of the relevant objects immediately prior to the action under test.

Example for an order placement test:

| Item | Classification | Reason |
|---|---|---|
| User is logged in | Precondition | Defines authentication context prior to placing an order |
| User has purchase permission | Precondition | Defines actor authorization |
| Order service is running in the test environment | Precondition | Establishes feasibility of executing the test |
| Order ORD-TEST-001 is in DRAFT status | Initial state | Concrete state of the object under test |
| Shopping cart contains 2 units of product A | Initial state | Concrete data at the starting point |
| Product A has 5 available units | Initial state | Baseline data affecting the ordering decision |

Some conditions can be expressed from either angle. "User has permission to place orders" is a high-level precondition; "account U-TEST-01 has role CUSTOMER and permission order:create" describes how that condition is established in the test environment. When writing a test case, be specific enough for others to verify without repeating identical details across multiple fields.

### Do Not Confuse Preconditions with Execution Steps

Preconditions must hold true before the test begins its primary action. Execution steps describe the operations the test intends to verify. For example:

- "User is logged in" is a precondition.
- "Open the shopping cart page" may be a preparation step or navigation action.
- "Click Place Order" is the primary action if the test objective is verifying order creation.

If the test objective is verifying the login flow, logging in cannot be assumed as a precondition—it is the action under test. A step may be a precondition in one test yet the action in another; its role depends on the objective.

## 2. Identifying Required Preconditions

To identify preconditions, read the requirement and ask what must be true for the action to execute within the intended scope. Consider the following categories:

| Category | Question | Example |
|---|---|---|
| Actor | Who executes the test? | Customer, administrator, support staff |
| Authentication and permissions | Is the user authenticated and holding required permissions? | Account has `order:create` permission |
| Environment | Which environment and configuration does the test run in? | Staging with sandbox payment gateway |
| Dependent services | Which external components must be ready? | Inventory service is responsive |
| Baseline data | Must reference data exist beforehand? | Product A is actively on sale |
| Features and configuration | Which feature flags or policies must be enabled? | Online ordering feature is enabled |
| Timing | Are there date, time, or deadline constraints? | Order is still within the payment window |
| Related state | What stage must related objects be in? | Account is active |

Do not force every category into every test case. Record only conditions that affect scenario validity or outcomes. For instance, a test verifying total price calculation may not need to specify email service status if email does not participate in that flow.

### Writing Verifiable Preconditions

Avoid vague descriptions:

| Insufficiently Clear Description | Verifiable Description |
|---|---|
| Valid user | Account U-TEST-01 is authenticated, active, and has `order:create` permission |
| Product ready | Product SKU-A is on sale and has 5 available units in warehouse WH-01 |
| System ready | Staging order API is reachable and sandbox configuration is active |
| Valid order | Order ORD-TEST-001 belongs to user U-TEST-01 and is in DRAFT status |
| Not expired | Test execution time is before the payment deadline configured for the order |

Never include secrets such as real passwords, tokens, or real personal data in test cases. Use test accounts, synthetic data, and approved credential-provisioning mechanisms for the test environment.

## 3. Describing Minimal Yet Sufficient Initial State

Initial state must contain all data that affects the processing branch, expected result, or side effects under test. "Minimal" means preparing only what is necessary for the scenario to be meaningful and reproducible; it does not mean omitting critical data.

For example, to test an order rejected due to insufficient inventory:

**Preconditions:** User U-TEST-01 is authenticated and authorized to place orders.

**Initial state:**

- Cart contains 2 units of SKU-A.
- Warehouse WH-01 has only 1 available unit of SKU-A.
- No order has been created yet for the test request.

There is no need to create extra purchase history, secondary shipping addresses, or dozens of unrelated products if they do not affect the rule under test. However, if the system requires a shipping address before allowing order placement, a valid address must be included in the prepared state or preconditions.

### Common Elements in Initial State

- **Object identifiers:** user ID, order ID, product ID, or transaction ID.
- **Business status:** DRAFT, PENDING_PAYMENT, ACTIVE, or specified state.
- **Outcome-affecting attributes:** quantity, balance, price, ownership, expiration date.
- **Object relationships:** which user owns the order, which product a line item references.
- **Related data:** inventory, limits, configuration, or reference records.
- **Non-existence conditions:** no transaction exists yet, no record exists, or no success event has occurred if that is part of the scenario.

The "absence of a record" is also part of initial state. For instance, a test creating an account with a new email needs to confirm that the email is not already in use before submitting the registration request.

## 4. Choosing Setup Depth Appropriate to the Test Level

How data is prepared depends on the test's objective and boundaries. No single setup approach fits every test level.

| Test Level | Common Setup Approach | What to Watch Out For |
|---|---|---|
| Unit test | Small fixtures, object builders, mocks, or stubs for dependencies | Prepare only the state needed by the unit under test |
| Integration test | Setup APIs, data factories, test databases, or service containers | Keep real integration boundaries within the scope to verify |
| API test | Setup API calls or controlled data seeding | Verify data readiness before calling the target API |
| UI / end-to-end test | Create data via UI or helper APIs, then interact through UI | Avoid relying on shared data and test execution order |
| Performance test | Datasets with representative scale, distribution, and state | Specify dataset size, generation method, and load profile |

For example, a unit test for state transition rules can directly instantiate an order object in PENDING_PAYMENT state. An integration test needs to verify data persistence and retrieval across actual integration boundaries. An end-to-end test may create an order via a setup API and then perform payment via the UI if the objective is verifying the user payment flow.

If direct database access is used for setup, ensure it is an authorized mechanism at that test level and does not bypass the very boundary under test. Acceptance tests should generally observe data through the UI or supported contracts.

## 5. Initial State Preparation Workflow

A clear workflow reduces data-related errors and makes tests easy to rerun:

1. **Read the test objective.** Identify the behavior, decision branch, or transition to verify.
2. **List mandatory conditions.** Record actors, permissions, environment, and dependent services.
3. **Identify involved objects.** List only objects that influence the outcome.
4. **Set up baseline data.** Create or select data with clear identifiers, deterministic values, and valid relationships.
5. **Bring objects to the required state.** Set source statuses and guard-affecting attributes.
6. **Verify setup.** Query state back through an appropriate observation channel before executing the primary action.
7. **Record actual data used.** Save identifiers and necessary values for reproduction.
8. **Execute the test.** Start the primary action only after setup passes verification.
9. **Collect results and clean up.** Save evidence; delete or revert test data per environment policy.

Overview diagram:

~~~mermaid
flowchart TD
    A[Read objective and requirements] --> B[Identify preconditions]
    B --> C[Describe minimal initial state]
    C --> D[Set up data and environment]
    D --> E{Setup verified?}
    E -- No --> F[Fix setup or mark BLOCKED]
    F --> D
    E -- Yes --> G[Execute test action]
    G --> H[Compare actual vs expected]
    H --> I[Save evidence]
    I --> J[Clean up or revert]
~~~

Do not proceed to conclude a product defect if preconditions have not been met. Classify such cases as setup failure, environment failure, or blocked test based on the evidence.

## 6. Writing Preconditions and Initial State in a Test Case

Separating them into two fields makes the test case easier to follow:

**Preconditions**

- Environment and configuration.
- Actor, authentication status, and permissions.
- Dependent services.
- Timing conditions or reference data.

**Initial State**

- Object identifiers.
- Concrete statuses and attributes.
- Related data and relationships.
- Objects or side effects that must not exist before the action.

Usable template:

~~~text
ID: TC-ORDER-005
Objective: Reject order placement when inventory is insufficient
Requirement: REQ-ORDER-02

Preconditions:
  - Environment: staging, test warehouse configuration enabled.
  - Actor: U-TEST-01 is logged in and has order:create permission.
  - Inventory and order services are ready.

Initial state:
  - Cart CART-TEST-05 belongs to U-TEST-01.
  - Cart contains 2 units of SKU-A.
  - Warehouse WH-01 has 1 available unit of SKU-A.
  - No order has been created from CART-TEST-05.

Action:
  - Submit order placement request from cart CART-TEST-05.

Expected result:
  - Request is rejected per contract.
  - No new order is created.
  - Available inventory remains 1.
  - No order-created success event is emitted.

Evidence:
  - API response.
  - Order lookup result.
  - Inventory status via business API.
~~~

Identifiers and values in this example are illustrative. Actual tests must use codes, rules, and states confirmed within the product.

## 7. Avoiding Implicit State and Shared Data

Tests relying on implicit state often pass on the author's machine but fail in other environments. Common sources of implicit state include:

- Accounts or records created by a previously executed test.
- Sample data that changes across deployments.
- Auto-incrementing counters or sequences across runs.
- Personal configuration on the executor's machine.
- Real-world wall-clock time altering expiration conditions.
- Test execution order or leftover data from prior runs.
- Shared resources updated concurrently by another test.

To reduce dependencies:

- Each test creates or selects data with its own dedicated identifiers.
- Never assume another test has already run beforehand.
- Do not rely on execution order unless that order itself is the test objective.
- Use a simulated clock or controlled timestamps when testing timeouts and expirations.
- Reinitialize mutable data before each run.
- Isolate accounts, carts, orders, and resources across parallel tests.
- Explicitly document configuration and baseline data versions.

### Using Dedicated Identifiers

If multiple tests share a fixed email or order code, one run may cause subsequent runs to fail because the data already exists. Use namespaces, test-dedicated identifiers, or a factory mechanism that generates unique data.

Avoid relying on random values without recording them. If an identifier is auto-generated, the test must capture the actual value for traceability and result verification.

## 8. Verifying Setup Before Performing the Primary Action

Setup can fail just like the product itself. For instance, a test needs an authorized account, but seed data failed to assign the permission properly. If the test proceeds to call the order API and reports that the product rejected it, the root cause conclusion will be wrong.

Before the primary action, verify critical conditions:

- Correct account with required permissions.
- Object exists and belongs to the right owner.
- Current state matches the source state.
- Boundary values or balances/inventory have expected values.
- No duplicate records or stale side effects interfere.
- Dependent services and configuration are in the right state.

If setup checks fail, the test should halt at the preparation phase and clearly report which condition failed. Never log that as a defect of the action under test.

A clear way to express this:

~~~text
Setup assertion:
  account.status == ACTIVE
  account.permissions contains "order:create"
  cart.ownerId == account.id
  inventory.available(SKU-A, WH-01) == 1
  no order exists for test correlation key

If any condition is false:
  Stop test with status BLOCKED/SETUP_FAILED.
~~~

## 9. Isolation, Cleanup, and Repeatability

A good test controls its own impact on the environment. After execution, leftover data can affect subsequent tests. Choose among these strategies:

- **Create fresh data per run:** suitable when data can be created quickly and does not need long-term retention.
- **Revert state:** restore objects to an initial snapshot when the environment supports it.
- **Transactional rollback:** useful for certain data or integration tests, though out-of-transaction side effects require care.
- **Namespace cleanup:** delete records tagged with a specific test ID or correlation ID.
- **Disposable environments:** spin up a fresh environment or container per test group.

Do not assume a database rollback will undo outgoing emails, webhooks, payment transactions, or emitted events. External side effects need sandboxes, fake endpoints, or dedicated compensating procedures.

Tests must also be repeatable. A test that runs only once because data is consumed or state is unrecoverable is hard to use for regression. Clearly specify cleanup conditions and how initial state is recreated.

## 10. Timing and Concurrency Cases

Some preconditions depend on time:

- Login session is still valid.
- Order has not reached its payment deadline.
- Verification code has not expired.
- Quotas refresh periodically.
- Background jobs have completed before the next action starts.

For stable tests, establish explicit timestamps and use a controlled clock if supported by the system. Avoid writing "today" or "wait a bit" without stating exact timestamps and timeouts.

For concurrency tests, the initial state must identify shared resources and initial values. For example, to test two customers simultaneously buying a product with only one unit left, the initial state should specify inventory equals 1, both carts contain the product, and both requests are dispatched under defined contention conditions.

When running tests in parallel, each test needs independent data or deliberate synchronization. If multiple tests modify the same record, outcomes may depend on arbitrary timing.

## 11. Common Mistakes When Writing Preconditions

1. **Writing overly broad conditions.** "Valid user" does not state required account, permissions, and status.
2. **Putting the action under test into preconditions.** If the objective is testing login, you cannot assume the user is already logged in.
3. **Omitting related data.** Testing order placement without stating inventory, cart ownership, or product status.
4. **Over-preparing data.** Bloated fixtures slow tests down, obscure intent, and introduce extra failure points.
5. **Using leftover data.** Tests depend on prior runs and become irreproducible.
6. **Skipping setup verification.** When setup fails, defects are wrongly blamed on the product.
7. **Sharing resources across parallel tests.** Tests overwrite each other's state.
8. **Not controlling time and configuration.** Tests expire unexpectedly or run under varying feature flags.
9. **Incomplete cleanup.** Leftover data or side effects pollute subsequent runs.
10. **Including unnecessary internal details.** Acceptance tests become coupled to table names or seeding mechanics rather than observable business conditions.

## 12. Checklist Before Running a Test Case

- [ ] Test objective and primary action are clearly defined.
- [ ] Preconditions include only conditions that must hold before the action.
- [ ] Initial state specifies relevant objects, states, data, and relationships.
- [ ] Initial data is minimal yet sufficient to trigger the intended scenario.
- [ ] Actors, permissions, environment, and dependent services are verified.
- [ ] No dependency on previously executed tests or uncontrolled shared data.
- [ ] Identifiers and necessary data are recorded for reproduction.
- [ ] Timing, configuration, and concurrency conditions are controlled where relevant.
- [ ] Setup is verified before performing the primary action.
- [ ] An appropriate cleanup or revert strategy is in place.
- [ ] When setup fails, the test reports preparation failure or blocked status instead of misattributing a product defect.

## 13. Practice Exercise

A test needs to verify that a user can cancel an order while it is awaiting payment. Write two separate sections:

**Preconditions**

- Identify required environment and services.
- Identify account type, authentication status, and required permissions.
- Identify time policies affecting cancellation.

**Initial State**

- Create test-specific user ID and order ID.
- Set the order to belong to the right user and be in awaiting-payment status.
- Specify reserved inventory data, if policy reserves stock.
- Confirm the order is not yet canceled and has no shipping request.

Then:

1. Write preparation steps to establish the initial state.
2. Write setup verification assertions before canceling.
3. Specify the cancel action and expected result.
4. Identify side effects to check, such as releasing stock exactly once.
5. Describe data cleanup or reversion so the test can rerun.
6. Describe a broken-setup scenario and how the test must report BLOCKED/SETUP_FAILED.

**Self-assessment criteria:** Anyone else can prepare the exact same state without guessing; initial state is sufficient to trigger the scenario; data does not depend on other tests; setup is verified; actions and outcomes are separated; the test can rerun in a controlled environment.

Writing preconditions and minimal initial state helps every test case start from an unambiguous context. When actors, permissions, environment, data, and source state are described just thoroughly enough, executors can reproduce scenarios, distinguish setup errors from product defects, and produce consistent test evidence.
