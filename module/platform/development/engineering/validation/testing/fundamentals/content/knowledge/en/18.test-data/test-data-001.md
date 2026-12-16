# The Role of Data in Triggering and Observing Behavior

## 1. Data Determines Whether a Test Actually Reaches the Target Behavior

A tester verifies a voucher application feature. The test case states: "Enter a valid voucher, confirm the order receives a discount." The tester uses the code `SAVE10`, but the cart contains a product excluded from the promotion. The system rejects the voucher according to policy. The test is marked FAIL because the author assumed the voucher was always valid. On another run, the voucher had already been used previously, so the result differed again. With the exact same test case, different data and states alter the observed behavior.

In testing, data is not merely the values typed into a form or sent in a request body. Data can:

- Trigger a conditional branch or a business rule.
- Put an entity into a specific state.
- Produce interactions across multiple components or multiple records.
- Expose defects at boundaries, under high load, or when data is missing or inconsistent.
- Provide the basis for comparing the actual result against the expected result.
- Help trace, reproduce, and explain a failure.

**Test data is data prepared or selected purposefully to trigger the behavior under test and provide evidence for evaluating the result.** Good data enables a test to establish the right conditions, observe the right outcome, and be repeatable. Unsuitable data can prevent a test from reaching the target branch, produce misleading results, or mask a defect.

In the **VALIDATION_TESTING_FUNDAMENTALS** module, learners build a testing foundation ranging from distinguishing error, defect, and failure to verification, validation, test levels, and test types; learning how to design test cases, prepare data/environments, choose manual or automated testing, log defects, and evaluate coverage by risk. This lesson belongs to the **Test Data** chapter and focuses on the role of data in purposefully triggering behavior and observing results.

After this lesson, you can:

- Explain how data acts as stimulus, state, and evidence in a test.
- Distinguish input data, reference/background data, relational data, and observation data.
- Design data to trigger partitions, boundaries, branches, states, and errors.
- Prepare valid, invalid, boundary, and interacting data.
- Choose suitable fixtures, factories, generators, seed data, or synthetic data.
- Make test data traceable, reproducible, and isolated.
- Manage sensitive data, masking, synthetic data, and data lifecycle.
- Evaluate whether data actually proves the behavior and risk under test.

## 2. Data Has Two Primary Roles: Triggering and Observing

### 2.1. Data as Stimulus

**Stimulus** is the input or condition that causes the system to execute a behavior. Data can trigger:

- A conditional branch: an amount smaller than, equal to, or greater than a threshold.
- A business rule: Gold customers receive free shipping at a dedicated threshold.
- A state: an order in `PENDING_PAYMENT`, `PAID`, or `CANCELLED`.
- An error: an expired token, a missing required field, or a dependency returning a timeout.
- An interaction: a voucher combined with a membership tier and a product category.
- A resource limit: many concurrent requests or a large queue.

For example, to verify the rule "Gold members receive free shipping when the post-discount merchandise subtotal is at least 400,000 VND," simply entering a cart with a 600,000 VND total is not enough. The data must define the Gold tier, the post-discount amount, the applicable policy, and all related conditions.

### 2.2. Data as Observation Basis

Data is also what the system produces or modifies for the tester to observe:

- Values returned by an API.
- Record state before and after an operation.
- Remaining resource quantity.
- Events emitted or received.
- Transaction history, audit records, or notifications.
- Logs, metrics, and traces that help explain the request path.

For example, a booking cancellation test does not merely send a successful request. It must observe that the booking transitions to `CANCELLED`, the seat count is released exactly once, and no duplicate side effects occur.

### 2.3. Connecting Stimulus, Behavior, and Evidence

~~~mermaid
flowchart LR
    A["Test data and initial state"] --> B["Stimulus: action / request / event"]
    B --> C["System behavior"]
    C --> D["Outcome and post-processing data"]
    D --> E["Observation: response / DB / event / log"]
    E --> F["Comparison against oracle"]
    F --> G["PASS / FAIL / BLOCKED / INCONCLUSIVE"]
~~~

If the data does not trigger the right condition, the test may run without actually testing its target. Without suitable observation data, the test may trigger behavior yet lack sufficient evidence to draw a conclusion.

## 3. Common Data Categories in Testing

| Data Category | Role | Examples |
| --- | --- | --- |
| **Input data** | Values sent directly into the feature | Email, quantity, voucher code, request body |
| **Reference/master data** | Background data used to apply rules | Product catalog, price table, tax rate, membership tier |
| **State data** | Current state of an entity | `PAID` order, `CONFIRMED` booking, `LOCKED` account |
| **Relational data** | Relationships among multiple entities | Customer owns order; order contains line items |
| **Identity and permission data** | Identity, roles, and permissions | User, role, tenant, ownership |
| **Temporal data** | Time, effective dates, and event ordering | Valid voucher, expired token, late callback |
| **Volume/load data** | Size, count, and data distribution | 10,000 orders, 100 concurrent requests |
| **Fault/exception data** | Error or abnormal conditions | Null, malformed payload, duplicate event, timeout |
| **Observation data** | Data used to verify outcomes | Response, DB state, event, log, trace |

A single value can belong to multiple categories. For example, a timestamp can simultaneously be an input, determine voucher validity, and be written to a log for traceability.

### 3.1. Input Data Is Not All Test Data

An API receives a request:

~~~json
{
  "customer_id": "C-101",
  "coupon_code": "SAVE10",
  "items": [
    {"sku": "A-01", "quantity": 2}
  ]
}
~~~

The request body alone does not fully describe the test conditions. One also needs to know:

- Does customer `C-101` exist and is it `ACTIVE`?
- Is SKU `A-01` active for sale and in stock?
- Is voucher `SAVE10` valid, within usage limits, and applicable to this SKU?
- Which membership tier and tenant apply?
- What are the policy version and test timestamp?
- Does the system use a real promotion service, a sandbox, or a stub?

If background data is missing, the request may be rejected before ever reaching the voucher logic the test intends to verify.

### 3.2. Observation Data Must Be Chosen Up Front

Before running a test, determine which data proves the behavior:

- Does the response include the discount amount and rejection reason code?
- Does the DB record the correct order total?
- Does the voucher usage count increment exactly once?
- Is the `OrderCreated` event emitted?
- Does the trace link the request to the promotion service?

Do not wait until a test fails to think about how to observe it. A test without proper observation points can be very difficult to diagnose.

## 4. Designing Data from Partitions and Rules

Test data should derive from requirements, contracts, policies, and risks. A practical workflow:

1. Identify the behavior or rule to verify.
2. List the data fields and states that affect the behavior.
3. Divide the input domain into equivalence partitions.
4. Identify boundaries and error conditions.
5. Identify relationships among fields and entities.
6. Select representative values based on risk.
7. Document expected results and the oracle source.
8. Define how outcomes will be observed.

### 4.1. Partitioning Example for Product Quantity

Suppose an API allows integer quantities from 1 to 20:

| Data Group | Representative Value | Objective |
| --- | ---: | --- |
| Typical valid | 7 | Verify basic flow |
| Minimum value | 1 | Verify lower valid boundary |
| Maximum value | 20 | Verify upper valid boundary |
| Below domain | 0 | Verify rejection |
| Negative number | -1 | Verify invalid data handling |
| Above domain | 21 | Verify maximum limit |
| Wrong type | `"7"`, 7.5 | Verify data type contract |
| Missing/null | Field omitted, null | Verify required-field rule |

Using only the value 7 proves a typical valid flow, but provides no evidence for boundaries or invalid data.

### 4.2. Boundary Data Must Tie to an Oracle

The value 20 is meaningful as an upper boundary only when the requirement specifies a maximum limit of 20. If another document specifies a maximum of 25, the data and the oracle will conflict. Always record the rule source and version.

### 4.3. Do Not Generate Broad Data Without Purpose

A test suite with thousands of random values—without seed control, without knowing which partitions were exercised, and without saving failing inputs—struggles to produce useful evidence. Data volume does not replace test design.

## 5. Data Must Reflect Business Relationships

Many failures come not from a single field, but from relationships between records or states.

### 5.1. Example: Customer – Order – Payment Relationship

~~~text
Customer C-101
  └── Order O-501
        ├── Line item A-01 × 2
        ├── Payment P-701
        └── Shipment S-301
~~~

To test "a customer can only view their own orders," you need at least:

- Customer A owns Order A.
- Customer B owns Order B.
- Customer A logs in and requests Order A: allowed.
- Customer A requests Order B: rejected per the security contract.

Creating only one customer and one order cannot prove that the system prevents cross-customer access.

### 5.2. Invariants Across Data

Examples:

- The sum of line items must match the subtotal according to pricing rules.
- A payment transaction ID must not be recorded twice.
- The count of `CONFIRMED` bookings must not exceed slot capacity.
- `Order.customer_id` must match the owner per policy.
- When an order transitions to `CANCELLED`, the reservation is released exactly once.

Test data must establish a state satisfying invariants prior to the action, unless the goal is to test the system's detection of inconsistent data. If a fixture creates nonsensical data, the test may fail due to setup rather than the target behavior.

### 5.3. Inconsistent Data Is Also a Purposeful Test Category

Not all data must be valid. Some tests need to create abnormal states to verify detection and recovery capabilities:

- An order exists, but the payment record is missing.
- An event is delivered repeatedly.
- A reference ID points to a deleted resource.
- The cache diverges from the database.
- Two records both violate uniqueness.

These situations must be documented as intentional fault/inconsistent data, with an isolated scope and clear expected behavior. Never let them accidentally leak into fixtures for normal tests.

## 6. State Data and Action Sequences

Some features only make sense when data is driven through multiple states in sequence.

### 6.1. Order Lifecycle Example

~~~mermaid
stateDiagram-v2
    [*] --> CART
    CART --> PENDING_PAYMENT: Checkout
    PENDING_PAYMENT --> PAID: Payment confirmed
    PENDING_PAYMENT --> CANCELLED: Cancel / timeout policy
    PAID --> REFUND_PENDING: Refund requested
    REFUND_PENDING --> REFUNDED: Refund completed
    PAID --> FULFILLING: Start fulfillment
    FULFILLING --> COMPLETED: Delivered
~~~

This is an illustrative model. Actual state transitions must follow the confirmed domain policy.

### 6.2. Selecting Data to Trigger Transitions

| Behavior to Verify | Initial Data/State | Stimulus | Observation |
| --- | --- | --- | --- |
| Checkout | Cart with valid items, sufficient stock | Send checkout | Order `PENDING_PAYMENT` |
| Payment confirmation | Order `PENDING_PAYMENT`, valid payment intent | Success callback | Order `PAID`, payment recorded once |
| Order cancellation | Order in cancellable state | Send cancel | Order `CANCELLED`, reservation released |
| Refund | Order `PAID`, refund policy allows | Submit refund request | `REFUND_PENDING` or contract state |
| Duplicate callback | Already processed payment event | Resend same event ID | No duplicate side effects |

### 6.3. Sequence Data

When testing a multi-step workflow, data in a later step often depends on the output of a prior step. Record:

- IDs generated at each step.
- State after each step.
- Which data is passed to the next step.
- Conditions required to continue.
- How to handle failure in an intermediate step.

If the objective is to test only the refund step, a `PAID` order can be set up directly. If the objective is to test the entire checkout-to-refund flow, the order creation and payment steps must not be skipped.

## 7. Time and Event Data

Time often triggers behaviors such as expiration, timeout, scheduled runs, retries, SLAs, or cancellation deadlines.

### 7.1. Time-Bound Voucher Example

Suppose a voucher is valid from 00:00 on 01/12 until before 00:00 on 01/01 UTC:

| Time Data | Expectation |
| --- | --- |
| 30/11 23:59:59 UTC | Not yet valid |
| 01/12 00:00:00 UTC | Valid if start is inclusive |
| 15/12 12:00:00 UTC | Valid |
| 31/12 23:59:59 UTC | Valid |
| 01/01 00:00:00 UTC | Expired if end is exclusive |

Boundary values are valid only if the policy defines inclusive/exclusive bounds as in the example. Always record timezone, timestamp precision, and clock source.

### 7.2. Controlling Time in Tests

For unit/component tests, a fixed clock or time provider can be injected. For integration/system tests, an environment with a controlled clock or explicit conditional event waiting can be used.

Avoid using fixed sleeps as proof that an event occurred. For instance, waiting 5 seconds does not prove a queue processed a message properly. It is better to wait for a state or an event carrying a correlation ID with a defined timeout.

### 7.3. Event Ordering Data

Asynchronous systems need tests for:

- Events arriving in order.
- Late-arriving events.
- Duplicate events.
- Lost or unacknowledged events.
- Two events arriving concurrently.

Data should include appropriate event ID, aggregate ID, sequence/version, and timestamp to test ordering and idempotency.

## 8. Fault and Abnormal Data

Invalid data is an essential tool for testing validation, error handling, and resilience.

### 8.1. Fault Data Categories

| Category | Examples | Behavior to Verify |
| --- | --- | --- |
| Missing field | Omit `customer_id` | Reject with clear error |
| Null/empty | `coupon_code: null`, empty string | Handle per contract |
| Wrong type | Quantity is an object instead of integer | No crash or misprocessing |
| Out of range | Quantity = -10 or 999999 | Reject per limits |
| Malformed format | Unparseable timestamp | Return understandable error |
| Non-existent data | Missing SKU or customer ID | Handle not-found per contract |
| Duplicate data | Repeated event ID or payment ID | Proper idempotency/uniqueness |
| Contradictory data | Order `CANCELLED` while payment `CAPTURED` | Detect or handle per reconciliation policy |
| Oversized data | Payload/file exceeds limit | Reject safely without exhausting resources |
| Special characters/encoding | Unicode, control characters | Normalize and store safely |

### 8.2. Fault Data Must Be Isolated

When creating abnormal data:

- Use a dedicated test namespace or tenant.
- Clearly document the objective and the intentionally created inconsistent state.
- Do not share fault data with other tests.
- Have explicit cleanup or reset procedures.
- Avoid creating data that could trigger real emails, SMS, payments, or external actions.

## 9. Scale and Performance Data

A feature may work correctly with 10 records yet become slow or fail with 100,000 records. Performance data must reflect both size and distribution, not just total record count.

### 9.1. Load Data Dimensions

- Number of records and size of each record.
- Value distribution (uniform, heavily skewed, hot keys).
- Read/write ratio.
- Number of relationships and join depth.
- Duplicate rate or cache hit/miss ratio.
- Number of concurrent tenants, users, and sessions.
- Payload and file sizes.
- Event generation rate and dependency latency.

### 9.2. Performance Datasets Must Be Representative

For example, if production has one tenant accounting for 60% of orders, testing with uniformly distributed data can miss hot-partition issues. If the database has many orders with dozens of line items, testing with only one line item does not represent real queries.

### 9.3. Avoid Uncontrolled Load Generation

Load/performance tests require agreed-upon environments, data, and limits. Do not run heavy load against production or third-party services without established procedures and guardrails. Use synthetic data, sandboxes, or dedicated performance environments as appropriate.

## 10. Preparing Data: Fixtures, Factories, Seeds, and Generators

### 10.1. Fixtures

A fixture is pre-prepared data or state used by a test. Example:

~~~json
{
  "customer": {
    "id": "C-TEST-101",
    "status": "ACTIVE",
    "tier": "GOLD"
  },
  "voucher": {
    "code": "SAVE10-TEST",
    "status": "ACTIVE",
    "discount_percent": 10,
    "max_discount": 30000
  }
}
~~~

Fixtures are readable and well-suited for tests with fixed inputs. However, if shared and mutated, fixtures can introduce order dependencies or conflicts during parallel execution.

### 10.2. Factories and Builders

A factory/builder constructs parameterized data, usually providing valid defaults:

~~~python
def customer_factory(
    customer_id="C-TEST-101",
    status="ACTIVE",
    tier="GOLD",
):
    return {
        "id": customer_id,
        "status": status,
        "tier": tier,
    }

customer = customer_factory(tier="STANDARD")
~~~

Factories reduce duplication and let tests highlight only the differences that matter. However, default values must be clearly understood. Avoid factories that silently create extra orders, payments, or side effects unknown to the test.

### 10.3. Seed Data

Seed data is background data loaded into an environment or database before testing. Suitable for:

- Infrequently changing catalogs and configurations.
- Standard roles/permissions.
- Policy versions and reference data.
- Large shared read-only datasets.

Seed data requires a version, reset mechanism, and owner. When policies change, determine which seeds must be updated and which tests are affected.

### 10.4. Data Generators

Generators produce large volumes of data by rules or randomness:

~~~python
def generate_order(order_id, customer_id, item_count, unit_price):
    return {
        "id": order_id,
        "customer_id": customer_id,
        "items": [
            {
                "sku": f"SKU-{index:03d}",
                "quantity": 1,
                "unit_price": unit_price,
            }
            for index in range(item_count)
        ],
    }
~~~

Generators are useful for large-scale testing, property-based testing, and many combinations. Ensure that:

- Generated data conforms to the domain model when the target is a happy path.
- There is a mode to produce intentional fault data when negative testing is needed.
- Seeds/random states are saved for reproducibility.
- IDs and data relationships are controlled.
- Generated data does not exceed environment limits.

### 10.5. Choosing a Preparation Method by Objective

| Objective | Commonly Suitable Method |
| --- | --- |
| Pure logic unit test | Direct values or object builder |
| Component test | Fixture/factory and fake/stub dependencies |
| Database integration test | Seed or API setup in a dedicated test database |
| System/E2E | API setup combined with UI actions; per-run unique IDs |
| Performance test | Generator with controlled distribution and volume |
| Security/negative test | Dedicated accounts/roles, fault payloads, and isolated data |

There is no single best method for every level. Choose a setup approach that does not bypass the target behavior and does not distort state.

## 11. Data Must Be Traceable and Reproducible

When a test fails, the team must know the exact data that triggered the failure. If a test uses random data without saving the seed or inputs, reproduction may be impossible.

### 11.1. Metadata to Record

| Metadata | Purpose |
| --- | --- |
| Test run ID | Link data to a specific run |
| Test case ID | Know which objective the data served |
| Data set/fixture version | Know which dataset and structure were used |
| Random seed | Reproduce generator output |
| Policy/config version | Know which rules applied |
| Build/environment | Link results to system version |
| Correlation/request ID | Trace across services |
| Creation time/timezone | Understand validity and ordering |
| Owner/cleanup rule | Know who manages it and when to clean up |

### 11.2. Use Unique IDs Per Run

One ID naming convention can combine the run ID and test case ID:

~~~text
run-20261214-001 / TC-ORDER-04 / order-test-20261214-001
run-20261214-002 / TC-ORDER-04 / order-test-20261214-002
~~~

Example IDs should not contain personal data. Unique IDs prevent parallel tests from overwriting or misreading each other's data.

### 11.3. Save Minimal Failing Data

When a generator uncovers a failure, save:

- The smallest reproducible input.
- Seed and configuration.
- Expected and actual results.
- Build and environment.
- Necessary traces/logs with sensitive data stripped.

If the data is large, its size or relationships can be minimized, provided the defect-triggering condition remains intact.

## 12. Stability, Isolation, and Data Lifecycle

Good data must support independent test execution and avoid unintended interference with other tests.

### 12.1. Data Isolation

Common techniques:

- Separate database/schema/container per suite or worker.
- Dedicated tenants and namespaces.
- Unique IDs per test run.
- Transaction rollback when appropriate for the objective.
- Shared immutable fixtures.
- Least-privilege API setup and cleanup.

Do not share mutable records across parallel tests. For example, two tests decrementing inventory on the same SKU can make outcomes order-dependent.

### 12.2. Cleanup and Retention

After a test, determine:

- Which data needs to be deleted?
- Which data must be retained for investigation?
- Are there events, files, caches, or object storage items to clean up?
- Must test tokens, sessions, or credentials be revoked?
- How long is data retained and who has access?

Avoid blind cleanup that deletes all records sharing a prefix while other tests may still be running. Cleanup must target only resources owned by the current run.

### 12.3. Prevent Leftover Test Data from Becoming Business Data

Leftover test data can:

- Distort dashboards or reports.
- Exhaust quotas or storage capacity.
- Trigger unwanted emails/SMS.
- Pollute training or analytics data.
- Affect subsequent test results.

Tag test data, use dedicated tenants, exclude it from business reports when appropriate, and enforce retention/cleanup policies.

## 13. Protecting Personal and Sensitive Data

Do not copy production data into test environments simply out of convenience. Real data can contain identifying information, payment details, health data, locations, or authentication secrets.

### 13.1. Safe Management Approaches

- **Synthetic data:** generate artificial data that does not directly represent a real individual.
- **Masking:** obscure part of a value when structure or format must be preserved.
- **Tokenization:** replace sensitive values with tokens backed by controlled mapping.
- **Pseudonymization:** replace direct identifiers while still allowing re-linking under controlled conditions.
- **Anonymization:** process data so individuals are no longer identifiable under applicable criteria and context; re-identification risk must be evaluated.
- **Data minimization:** use only the fields and volume required for the test objective.

Masking or pseudonymization does not automatically make data anonymous. If re-linking remains possible, data still requires appropriate access controls and retention.

### 13.2. Data That Should Not Enter Fixtures

- Real passwords, access tokens, refresh tokens, or API secrets.
- Payment card numbers, CVVs, or payment authentication details.
- OTPs, private keys, or system credentials.
- Real emails, phone numbers, and physical addresses when unnecessary.
- Sensitive personal content unrelated to the test objective.

### 13.3. Synthetic Data Should Be Realistic Enough for the Objective

Synthetic data does not need to match every production detail, but it must reflect characteristics that affect behavior:

- Length and value-type distributions.
- Relationships between records.
- State proportions.
- Data skew or hot keys for performance testing.
- Time boundaries and rare states.

For example, to test a regional report, synthetic data must span multiple regions with sufficient distribution to catch group-by bugs. Putting all records in a single region will not trigger grouping defects.

## 14. Data in Manual Testing and Automated Testing

### 14.1. Manual Testing

Testers must:

- Clearly record entered values and background data.
- Verify the correct account, role, and state.
- Save IDs of created objects.
- Capture or save contextual evidence.
- Avoid reusing mutated data without resetting it.
- Take notes whenever data is altered during exploratory testing.

A manual test still requires purposeful data. Writing only "enter valid info" makes it hard for others to repeat the result.

### 14.2. Automated Testing

Automation requires stable data and automated setup/cleanup:

- Factories/builders with clear defaults.
- Versioned fixtures.
- Generators that save seeds.
- API setup establishing state per contract.
- Dedicated namespace per test run.
- Assertions checking initial state and outcome.
- Cleanup deleting only data belonging to the test run.

Do not let automated tests depend on production data or a shared account whose state changes continuously.

### 14.3. Exploratory Testing

During exploratory testing, testers may create or modify data while learning system behavior. Record:

- Objective/charter.
- Key data used.
- Before and after states.
- New ideas discovered.
- Conditions to reproduce a defect.

Not every minor action needs logging, but enough information must be kept to turn findings into repeatable test cases.

## 15. Practical Example: Designing Data for a Voucher

Suppose the study policy is:

- Voucher `SAVE10` gives 10% off, capped at 30,000 VND.
- Applies only to products in group A.
- Each customer may use it once.
- The voucher is valid within a specified time window.
- Not applicable to already paid orders.

### 15.1. Baseline Dataset

| Data ID | Customer | Product group | Voucher state | Order state | Objective |
| --- | --- | --- | --- | --- | --- |
| D-01 | C-101, unused | A | ACTIVE | CART | Happy path |
| D-02 | C-102, unused | B | ACTIVE | CART | Inapplicable product |
| D-03 | C-103, already used | A | ACTIVE | CART | Per-customer limit |
| D-04 | C-104, unused | A | EXPIRED | CART | Expired voucher |
| D-05 | C-105, unused | A | ACTIVE | PAID | Not applicable after payment |
| D-06 | C-106, unused | A | NOT_YET_VALID | CART | Before validity window |

States must be created according to actual policy and data models. This table shows illustrative data, not a mandatory schema design.

### 15.2. Data to Test the Maximum Discount Cap

| Case | Subtotal | Raw 10% discount | Cap | Expected discount |
| --- | ---: | ---: | ---: | ---: |
| D-07 | 100,000 | 10,000 | 30,000 | 10,000 |
| D-08 | 300,000 | 30,000 | 30,000 | 30,000 |
| D-09 | 500,000 | 50,000 | 30,000 | 30,000 |

Three values exercise three behavioral zones: below cap, at cap, and above cap. Using only a 100,000 subtotal fails to test the maximum limit.

### 15.3. Observation Data

To prove the voucher works correctly, observe:

- Response discount amount.
- Applied or rejection reason code.
- Order subtotal, discount, net, and total.
- Voucher usage count before/after.
- Events or audit records if part of the contract.
- No double increment of usage on request retry.

Seeing `success: true` in the response is insufficient if the system might record usage incorrectly or compute an inconsistent total.

## 16. Observing Outcomes and Checking Against the Oracle

Input data only triggers behavior; to conclude, you must know where to observe and what basis to compare against.

### 16.1. Selecting Observation Points by Behavior

| Behavior | Observation Point | Question |
| --- | --- | --- |
| Price calculation | Response breakdown, order total | Are the monetary components correct? |
| Order persistence | Database state, transaction result | Was the order saved exactly once? |
| Event emission | Event ID, payload, consumer state | Does the event match schema and avoid duplicates? |
| Authorization | HTTP response and resource access | Can the user access only permitted resources? |
| Voucher expiration | Response, policy decision, timestamp | Does the outcome follow the right timestamp and timezone? |
| Error handling | Error code, log, trace | Is the error classified and traced accurately? |

### 16.2. Observation Must Not Alter Behavior

Some observation actions can produce side effects:

- Querying a DB in another transaction may see a different state due to commit timing.
- Reading a message queue may consume the message instead of merely inspecting it.
- Calling a check endpoint may update a last-access timestamp.
- Retrying a request to inspect the result may create a duplicate transaction if idempotency is missing.

Choose observation methods that do not mutate state, or understand their impact. For asynchronous systems, use correlation IDs, read-only queries, or appropriate test hooks.

### 16.3. Observations Must Link to the Test Run

Record test run ID, request ID, object ID, timestamp, and build to distinguish data from the current run from leftover data. Do not reuse shared IDs that mix logs/traces across different tests.

## 17. Evaluating Test Data Quality

A good dataset is not merely large or diverse. It must support test objectives and remain manageable.

### 17.1. Evaluation Criteria

| Criterion | Question |
| --- | --- |
| **Relevance** | Does the data trigger the exact behavior/risk under test? |
| **Validity** | Does the data conform to the domain model for happy-path tests? |
| **Coverage** | Does it represent key partitions, boundaries, states, and interactions? |
| **Observability** | Is there enough data to verify expected results? |
| **Reproducibility** | Can the exact same input and state be recreated? |
| **Isolation** | Is the test unaffected by other tests? |
| **Maintainability** | Does the data have an owner, version, and update process? |
| **Safety/privacy** | Is sensitive data minimized and access properly restricted? |
| **Representativeness** | Does the data reflect key production characteristics for the test objective? |

### 17.2. Data Coverage

Dimensions that can be tracked:

- Number of input partitions with test data.
- Number of critical boundaries triggered.
- Number of states and transitions tested.
- Number of high-risk condition combinations represented.
- Percentage of tests with clear expected results and observation points.
- Number of tests `BLOCKED` due to missing data or dependencies.

Do not simply count fixture rows or database records. One million records in the same state can provide less coverage than a small dataset covering key states and boundaries.

### 17.3. Missing Data Can Represent a Test Gap

If there is no data for locked accounts, duplicate callbacks, or expired vouchers, those behaviors lack evidence. Record this as a data/test coverage gap rather than assuming the feature works properly.

## 18. Common Mistakes

| Mistake | Consequence | Better Practice |
| --- | --- | --- |
| Preparing only the request body | Missing state and background data to trigger behavior | Account for input, reference, state, relations, and dependencies |
| Using one dataset for all tests | Order/state dependence and frequent conflicts | Create datasets per objective and per run |
| Testing only happy paths | Missed boundaries, fault data, and rare states | Partition data by requirements/risk |
| Data ignoring relationships | Inconsistent fixtures or inability to trigger defects | Establish and verify invariants across records |
| Using random data without saving seeds | Failures cannot be reproduced | Save seeds, inputs, and generator versions |
| Observing only status codes | Missed corrupted persistence or wrong side effects | Observe responses, state, events, and required invariants |
| Sharing accounts/test records | Parallel tests interfere with one another | Dedicated namespaces, IDs, and resources |
| Copying production data indiscriminately | Privacy and security risks | Policy-compliant synthetic/masking/tokenization |
| No cleanup or overly broad cleanup | Data clutter or accidental deletion of other tests' data | Clean up by owner/run ID |
| Creating unisolated fault data | Other tests unexpectedly hit abnormal states | Dedicated namespace and controlled resets |
| Counting only data volume | High superficial coverage with few behaviors triggered | Evaluate partition, boundary, state, and risk coverage |

## 19. Test Data Design and Management Workflow

1. **Read the test basis:** identify requirements, rules, state models, and risks.
2. **Define the behavior:** state the stimulus and outcomes to observe.
3. **List the data:** input, reference, state, relations, time, identity, and dependencies.
4. **Partition:** valid/invalid, boundary, state, and interaction.
5. **Select representatives:** based on branch-triggering capability and risk level.
6. **Define the oracle:** expected result and verification source.
7. **Choose creation method:** fixture, factory, seed, generator, API setup, or UI.
8. **Verify state:** check background data and invariants before the action.
9. **Choose observation points:** response, DB, event, log, metric, or trace.
10. **Isolate and protect:** unique IDs, permissions, masking/synthetic data, and cleanup.
11. **Execute test:** save seed, build, environment, and evidence.
12. **Maintain:** update when policies, schemas, states, or test objectives change.

### 19.1. Test Data Specification Template

~~~text
Test case ID:
Test objective / risk:
Requirement / policy version:

Stimulus:
  - Action/request/event:

Input data:
  - Fields and values:

Reference/master data:
  - Background data and version:

Initial state / relationships:
  - Entities and states:
  - Relationships/invariants:

Time / identity / configuration:
  - Timestamp/timezone:
  - User/role/tenant:
  - Feature flag/dependency:

Data setup:
  - Fixture/factory/generator/API/UI:
  - Seed/run ID:

Expected result / oracle:
  - Result:
  - Source:

Observation:
  - Response/state/event/log/trace:

Cleanup / retention:
  - Owned resources:
  - Retention period:
~~~

This template can be condensed for unit tests or expanded for performance/security tests. Keep only fields that help reproduce and evaluate behavior.

## 20. Practice Exercises

### Exercise 1 — Identify Data to Trigger a Voucher

Policy: voucher `SAVE10` gives 10% off, capped at 30,000 VND, applies only to product group A, and each customer can use it once.

Design at least five datasets to test different branches.

**Hint:** Unused customer + group A + subtotal below cap; unused customer + group A + subtotal above cap; group B; customer already used; expired/non-existent voucher. Clearly state background data and voucher state.

### Exercise 2 — Distinguish Input and Background Data

An order creation request contains `customer_id`, `sku`, and `quantity`. List the data outside the request needed to test a customer successfully purchasing an in-stock product.

**Hint:** `ACTIVE` customer, purchase permission, existing and active-for-sale SKU, sufficient inventory, valid price/policy, tenant/config, and payment sandbox if the flow requires payment.

### Exercise 3 — Design Data to Verify Access Permissions

Requirement: staff members may view orders only from their own branch.

Create data for an expected PASS test and an expected FAIL test, specifying actor, resource, and observation.

**Hint:** Staff A belongs to Branch A; Order A belongs to Branch A → allowed. Same Staff A requests Order B belonging to Branch B → rejected. Observe status/response and ensure no data from Order B leaks.

### Exercise 4 — Detect Inconsistent Data

A fixture creates a `CANCELLED` order, yet its reservation remains in `ACTIVE` state. The next test attempts to create a new order for the same slot and receives an out-of-capacity error.

Where is the problem? How would you redesign the data?

**Hint:** The fixture violates the invariant between order and reservation, distorting capacity. Create state via a service/factory that updates relationships, or verify the reservation is released before the next test.

### Exercise 5 — Reproduce a Generator Failure

A property-based test discovers an input that produces a negative total, but the next run fails to reproduce it.

What information do you need to save?

**Hint:** Random seed, minimal input, generator version, policy/config, build, environment, expected/actual, trace/log, and test run ID. Once the input is minimized, convert it into a fixed regression case if the failure is confirmed.

### Exercise 6 — Evaluate Observation Data

A payment test checks only HTTP 200. Propose at least four additional observation points to verify the transaction was recorded exactly once.

**Hint:** Payment status, order state, unique transaction ID, idempotency record, callback/event ID, audit record, and reconciliation result. Avoid retries with side effects when you only intend to observe.

## 21. Test Data Design Checklist

- [ ] Data is tied to test objectives, requirements, and risks.
- [ ] Required inputs, reference data, states, relations, time, and identities are identified.
- [ ] Valid, invalid, boundary, and critical state data are included.
- [ ] Data is sufficient to trigger the target branch/transition under test.
- [ ] Relationships and invariants across records are consistent.
- [ ] Expected results have a clear oracle and source.
- [ ] Observation points are sufficient to verify outcomes and side effects.
- [ ] Fixtures/factories/generators have owners, versions, and seeds where needed.
- [ ] Tests have isolated IDs/namespaces and no order dependencies.
- [ ] Sensitive data is minimized, masked, or replaced with synthetic data.
- [ ] Cleanup/retention affects only data owned by the test run.
- [ ] Failures are traceable to input, state, build, and environment.
- [ ] Coverage is evaluated across partitions, boundaries, states, and risks.

## 22. Key Takeaways

**Test data both triggers behavior and provides the basis for observing and evaluating that behavior.** The request body is only part of the picture; background data, states, relationships, identities, time, configuration, and dependencies can all determine which branch the system takes.

Select data based on requirements and risks, establish consistent states, define expected results and observation points beforehand, and manage data using traceable fixtures/factories/generators. Isolating data, saving seeds, protecting sensitive information, and having owner-scoped cleanup keep tests repeatable. **A test dataset is valuable when it triggers the exact conditions under test and enables the team to explain the evidence collected.**
