# Determining Data Types and States Required for Each Objective

In the **VALIDATION_TESTING_STRATEGY** module, test data is part of test design. A test case is only meaningful when the initial data and state match the objective being verified. The same API, screen, or workflow can yield different outcomes depending on the data, user permissions, object state, timing, and relationships with other records.

Therefore, data should not be chosen simply because it is easy to create or already available. It is necessary to determine **which data types** and **which states** are needed to test a specific behavior. For example, to verify an order cancellation rule, order data in pending payment, confirmed, shipped, and completed states can lead to different outcomes. To test access permissions, the same record needs to be tried with the owner, a user in the same organization, and a user out of scope.

This lesson presents how to start from the test objective, classify data, determine required states and relationships, select data generation sources, manage data lifecycle and isolation, and build a traceable data matrix. The goal is to produce data that is representative enough to verify behavior and risk, repeatable, safe, and suitable for the environment.

## 1. Starting from the Test Objective

### 1.1. Data Serves a Test Question

Before creating or selecting data, write down clearly what needs to be verified. A good objective describes the behavior or rule that needs to be proven.

Examples:

- Confirm that an eligible customer can place an order for an in-stock product.
- Confirm that the system rejects a quantity greater than available inventory.
- Confirm that a shipped order cannot be cancelled through the standard cancellation flow.
- Confirm that a user cannot view data belonging to another tenant.
- Confirm that resending the same payment request does not create duplicate transactions.
- Confirm that reporting calculates revenue accurately when there is a partially refunded order.

From the objective, identify the input data, reference data, initial state, actions, and expected observable results. Do not start with a large dataset and then figure out how to use it for every test; that approach often creates redundant data and makes it hard to tell which case is testing which rule.

### 1.2. Distinguishing Objective, Data, and State

Three concepts need to be recorded separately:

- **Test objective:** what needs to be proven or what risk needs to be detected.
- **Data type:** the nature and characteristics of the data used, such as valid, boundary, invalid, reference, or transactional data.
- **Data/object state:** the condition at the time of testing, such as newly created, confirmed, expired, locked, deleted, or processing.

Example for the objective "a user may only cancel their own order":

- Data type: two valid orders belonging to two different customers.
- State: both orders are in a state that allows cancellation.
- Actor: customer A.
- Check: customer A cancels their own order successfully, but cannot cancel customer B's order.
- Evidence: order A's state changes; order B remains unchanged; the API does not leak unauthorized data.

Simply creating one valid order and checking the Cancel button is not enough to prove the ownership rule.

### 1.3. Separating Preconditions from Input Data

Preconditions describe the context that must exist before execution. Input data is the value or information supplied during the operation.

Example of a booking test:

- Preconditions: the user is logged in, the service is active, and the time slot has availability.
- Input data: date, time, service type, and booker information.
- Action: submit the booking request.
- Expected result: the booking is created and available slots decrease by exactly one.

Some data acts as both a precondition and an object to observe. For example, initial slot availability is a precondition; slot availability after booking is a result to verify. Record the reading timestamp clearly to avoid confusing data before and after the operation.

## 2. Classifying Data by Purpose of Use

A test suite typically needs multiple types of data. There is no single classification that fits every product; the groups below can be combined.

### 2.1. Valid Data

Valid data satisfies the schema, business rules, and conditions of the action under test.

Examples:

- An email that is properly formatted and not yet registered.
- A product that is actively sold and in stock.
- A booking date within the allowed range.
- A user who has permissions on the resource.
- A transaction quantity and amount within valid limits.

Valid data is commonly used to test success flows. However, "valid" depends on context. An account may be valid for logging in but lack permission to approve a transaction. An order may be structurally valid but ineligible for cancellation.

### 2.2. Invalid Data

Invalid data violates one or more specified conditions.

Examples:

- Missing required fields.
- Wrong type, wrong format, or out-of-bounds values.
- Quantity equal to 0 or negative when the rule requires a positive number.
- Expired or non-existent discount code.
- End date earlier than start date.
- ID referencing a non-existent object.
- Status value not in the allowed set.

When testing invalid data, change one primary factor at a time to clearly identify which rule is violated. Then add combined cases if needed to verify how the system handles multiple errors simultaneously.

### 2.3. Boundary Data

Boundary data lies at or near the edge of a rule. Bugs often appear in greater-than/less-than conditions, minimum/maximum quantities, deadlines, or lengths.

For example, if the allowed quantity is from 1 to 10, the values to consider include 0, 1, 2, 9, 10, and 11. If policy allows cancellation at least 12 hours before the appointment, test immediately below 12 hours, at exactly 12 hours, and immediately above 12 hours in the appropriate time unit.

Boundary data must explicitly state the unit, rounding method, time zone, and whether the boundary is inclusive or exclusive. Do not infer boundary conditions on your own if the requirement has not been confirmed.

### 2.4. Reference Data and Catalog Data

Reference data describes values used across multiple transactions, for example:

- Product types, service groups, and categories.
- Currency codes, units of measure, and regions.
- Roles, permission groups, and account types.
- Allowed statuses and classification codes.
- Tax rates, fee policies, or regional configurations.

Reference data must be consistent with the environment's version and configuration. A test can fail because a catalog or region code has not been loaded, rather than because the feature's logic is wrong.

### 2.5. Transactional Data and Historical Data

Transactional data arises from business operations, such as orders, payments, bookings, support requests, or audit records.

Historical data may be needed to test:

- Queries and reports over time ranges.
- Reading data created by older versions.
- Data conversion or migration.
- Completed, cancelled, or archived states.
- Reconciliation and calculations based on transaction history.

It is necessary to determine whether historical data can still be edited or is read-only, and whether it is subject to new rules or retains its interpretation at creation time.

### 2.6. Relational Data and Dependent Data

Many behaviors cannot be tested with a single isolated record. Relationships need to be created, such as:

- Customer – order – line items.
- User – role – permission – tenant.
- Order – payment – refund.
- Appointment – time slot – staff – location.
- Event – consumer – processing result.

For example, to test an order total, you need the order, line items, applicable prices, discounts, taxes, and fees. If a relationship is missing, the result may not represent a real-world scenario.

### 2.7. Sensitive Data and Protected Data

Data may contain personal, financial, authentication information, trade secrets, or regulated protected data. Classify data by sensitivity level before use.

Common ways to create data:

- Newly generated synthetic data.
- Mock data with identifiers not belonging to real individuals.
- Anonymized or transformed data following an approved process.
- Production data granted access in a special, controlled scope.

Do not copy production data into test environments merely for convenience. Policy, access permissions, intended use, storage location, and retention period must be followed. Masking a name or email does not guarantee anonymization if other fields can still be linked to identify an individual.

## 3. Classifying States to Verify

Data type indicates what characteristics the data has; state indicates what stage or condition an object is in. The same record can be structurally valid yet in a state that does not permit the operation.

### 3.1. Lifecycle States

A business object typically goes through multiple states:

- Non-existent.
- Created or newly initialized.
- Pending confirmation.
- Confirmed or active.
- Processing.
- Completed.
- Rejected.
- Cancelled.
- Expired.
- Locked or suspended.
- Archived or soft-deleted.

Not every object has all of these states. Use the state model defined for the business domain and identify which states are relevant to the test objective.

### 3.2. Valid States and Disallowed Operation States

For each action, build a table of current states and permitted outcomes.

Example for an order:

| Current state | Cancel action | Result to verify |
|---|---|---|
| DRAFT | Cancel | Cancel or delete draft according to policy |
| PENDING_PAYMENT | Cancel | Transition state and release reservation if any |
| CONFIRMED | Cancel | Allow or require a separate cancellation workflow |
| SHIPPED | Cancel | Reject or route to return workflow |
| COMPLETED | Cancel | Disallow cancellation via standard flow |
| CANCELLED | Cancel again | Repeated behavior must be consistent without new side effects |

This table only illustrates how to organize the information. Actual states and actions must be confirmed against product rules.

### 3.3. Time-Based States

Some rules depend on timing:

- Before due date, on due date, or overdue.
- Valid or expired token.
- Active or expired login session.
- Promotion not yet started, active, or ended.
- Appointment in the future, ongoing, or past.
- Recent, old, or past-retention data.

When creating time-based data, avoid relying on the machine's real clock if you can control the clock or use fixed timestamps in the test environment. Record the time zone and reference timestamp clearly so results are reproducible.

### 3.4. Permission and Ownership States

For authorization testing, state is not only business state but also includes the relationship between the caller and the resource:

- Owner.
- User in the same organization or tenant.
- User with shared permissions.
- User with an administrative role.
- Unauthorized user.
- Locked account or revoked permissions.
- Logged-in account whose session or token is no longer valid.

A permission data matrix needs both callers and resources. Creating many accounts without defining ownership relationships makes it hard to properly verify access scope.

### 3.5. Asynchronous and Uncertain Processing States

For systems using queues or external services, an object can be in states such as:

- Pending processing.
- Sent without a response yet.
- Retrying.
- Processed successfully.
- Retryable failure.
- Final failure.
- Uncertain outcome due to timeout.
- Reconciling or awaiting intervention.

These states are critical when testing retry, idempotency, webhooks, and recovery. Do not assume a timed-out operation means no side effects occurred. Data must be sufficient to determine whether the system has processed, is processing, or has not processed the request.

## 4. Linking Objectives with Data Types and States

### 4.1. Objective – Data – State Matrix

A matrix helps turn test objectives into purposeful datasets.

| Test objective | Required data type | Required state | Primary result to observe |
|---|---|---|---|
| Create order successfully | Valid customer and product, sufficient stock | Product on sale, valid cart | Order created and total is correct |
| Reject exceeding stock | Product with limited stock, quantity exceeding limit | Product on sale but insufficient stock | Order exceeding quantity is not confirmed |
| Verify quantity limits | Data at min/max and near boundaries | Product available | Accepted or rejected accurately at boundaries |
| Cancel order per policy | Order with payment and shipping details | Pre-shipment and post-shipment states | State transition and side effects are correct |
| Verify access control | Multiple users and owned resources | Active, locked, or under-privileged accounts | Allows within scope and rejects the rest |
| Payment retry | Request with idempotency key and reference transaction | Success, timeout, processing, or unknown | No duplicate transaction created |
| Revenue reporting | Orders, payments, cancellations, and refunds | Completed, partially refunded, cancelled | Aggregated accurately per rules |
| Data migration | Legacy records, missing fields, or old values | Pre-migration state | Migrated data preserves intended meaning |

This matrix is a starting point. For critical objectives, multiple datasets may be needed to isolate individual rules and individual states.

### 4.2. Identifying Minimum Data to Prove a Rule

Use the smallest dataset that still proves the behavior. For example, to confirm one person cannot view another person's order, you only need:

- Two different users.
- Two orders with clear ownership relationships.
- An authenticated session for the first user.
- One request to read their own order and one request to read the other person's order.

This dataset is easy to understand and isolates the objective. When testing multiple tenants, roles, or account states is required, expand into a dedicated matrix.

### 4.3. Avoiding Redundant Data and Implicit Dependencies

Redundant data increases preparation time and makes diagnosis harder. Implicit dependencies arise when a test only passes because of an old record, a shared account, or a prior execution order.

To mitigate this:

- Clearly record which records are created by the test.
- Declare relationships and preconditions.
- Create data per run or per test case when needed.
- Do not rely on hardcoded IDs if the environment can be refreshed.
- Do not assume data from another test still exists.
- Verify data before execution and after cleanup.

## 5. Selecting Data Generation Sources and Methods

### 5.1. Synthetic Data

Synthetic data is newly generated for testing without directly copying real personal information.

Advantages:

- Can be tailored to scenarios and boundary values.
- Easy to repeat and isolate.
- Can be generated at high volume.
- Reduces data exposure risk when designed properly.

Limitations:

- May not reflect real data distributions, skew, or complex relationships.
- May miss characteristics of legacy or malformed data.
- Requires understanding rules to generate representative data.

Synthetic data must conform to schemas and business invariants. A random yet inconsistent dataset does not support good testing.

### 5.2. Anonymized or Transformed Data

When characteristics close to real data are needed, the organization may use anonymized, pseudonymized, or transformed data under an approved process.

Considerations:

- Re-identification risk when combining multiple fields.
- Whether relationships between records are preserved.
- Whether distributions and boundary values remain representative.
- Whether referential integrity constraints are maintained.
- Whether sensitive fields are handled per policy.
- Who has permission to generate, access, and store the dataset.

Do not assume masking a few fields makes data safe. Processing must follow organizational policies and guidelines.

### 5.3. Fixtures, Factories, and Builders

Common techniques for creating data:

- **Fixture:** a pre-prepared dataset, typically used for stable scenarios.
- **Factory:** a function or tool that creates objects with valid defaults and allows customization.
- **Builder:** a way to construct complex objects through clearly named steps.
- **Seed data:** initial reference data loaded into the environment.
- **Generator:** a tool that produces data according to rules or distributions.

Pseudocode example:

```text
order = OrderFactory.create(
    customer = CustomerFactory.active(),
    status = PENDING_PAYMENT,
    items = [ProductFactory.inStock(quantity = 3)],
    payment = PaymentFactory.notStarted()
)
```

This construction style helps readers understand the state and purpose of the data. Factories should produce valid defaults; invalid or boundary cases should be explicitly shown in test cases rather than hidden inside confusing configuration.

### 5.4. Using APIs to Create Data When Appropriate

Creating data through business APIs helps ensure rules and relationships are applied just like in the real system. However, this approach can be slow and makes it difficult to set up special states.

These can be combined:

- APIs or UI to create objects in standard valid states.
- Test-only mechanisms or approved fixtures to create rare states.
- Admin APIs or seed tools to prepare reference data.
- Read-only queries to verify results.

Do not write directly to the database to create states if doing so bypasses critical invariants or is not permitted. If a special state must be created directly, document the limitation clearly and ensure data remains consistent.

### 5.5. Data from External Systems

For partner APIs or sandboxes, data may be controlled by the provider. Identify:

- Supported test accounts and test values.
- Special responses or error codes that can be triggered.
- How state is reset.
- Call rate limits.
- Retention period for test data and transactions.
- Differences between sandbox and production.

If a sandbox does not support a scenario, service virtualization can be used to test application logic while explicitly noting which integration parts remain unverified.

## 6. Managing States and State Transitions

### 6.1. Modeling States Before Creating Data

For objects with a lifecycle, draw a state diagram or transition table. Example:

~~~mermaid
stateDiagram-v2
    [*] --> Draft
    Draft --> PendingPayment: Submit
    PendingPayment --> Confirmed: PaymentSuccess
    PendingPayment --> Cancelled: Cancel
    Confirmed --> Processing: StartFulfillment
    Processing --> Shipped: Dispatch
    Shipped --> Completed: DeliveryConfirmed
    Confirmed --> Cancelled: CancelAllowed
    Completed --> [*]
    Cancelled --> [*]
~~~

This diagram only illustrates a simple flow. The real model may include failed, refunded, returned, or pending reconciliation states. Clearly define valid states, transition events, and permitted actors.

### 6.2. Preparing Data for Each State

A representative dataset can be created:

| Data ID | Object | Initial state | Test objective |
|---|---|---|---|
| ORD-01 | Order | DRAFT | Test order submission |
| ORD-02 | Order | PENDING_PAYMENT | Test payment or cancellation |
| ORD-03 | Order | CONFIRMED | Test fulfillment and cancellation per policy |
| ORD-04 | Order | SHIPPED | Test disallowing cancellation via standard flow |
| ORD-05 | Order | COMPLETED | Test post-completion behavior |
| ORD-06 | Order | CANCELLED | Test repeated actions and idempotency |

There is no need to create every state for every test case. Select the states that can alter the outcome of the action under test.

### 6.3. Testing Valid and Invalid State Transitions

For each state, verify:

- Which events are allowed?
- Which roles are permitted to execute them?
- Which data conditions must be satisfied?
- What is the target state?
- Which side effects must occur?
- Does repeating the event create additional side effects?
- How are invalid transitions rejected?

A state transition table can serve as a source for generating test cases. Verify both the target state and related data, not just the API response.

### 6.4. Inconsistent or Partial Data States

Some scenarios require data in an intermediate or controlled inconsistent state:

- Order created, but payment result has not arrived.
- Transaction processed, but webhook has not arrived.
- Event published, but consumer has not updated data yet.
- Partial records written before a subsequent step failed.
- Referenced record was deleted or changed state.
- Cache holds stale values compared to the database.

These cases are useful for recovery, reconciliation, and consistency testing. They must be created in an isolated environment with cleanup mechanisms, because inconsistent data can affect other tests.

## 7. Covering Data Without Creating Excessive Combinations

### 7.1. Equivalence Partitioning

Divide data into groups expected to be handled identically, then select representatives.

For example, valid purchase quantity from 1 to 10:

- Low invalid group: less than 1.
- Valid group: from 1 to 10.
- High invalid group: greater than 10.

Select one or more representatives from each group, then add boundary checks where risk requires.

### 7.2. Boundary Value Analysis

For limits from 1 to 10, test 0, 1, 2, 9, 10, and 11. For deadlines, test before, exactly at, and after the threshold. For text fields, test length 0, maximum length, and exceeding the limit.

### 7.3. Decision Tables

When outcomes depend on multiple conditions, use a decision table to avoid missing combinations.

Example of applying a discount code:

| Eligible customer | Valid code | Order meets minimum value | Result |
|---|---|---|---|
| Yes | Yes | Yes | Apply code |
| Yes | Yes | No | Reject due to not meeting minimum value |
| Yes | No | Yes | Reject due to expired code |
| No | Yes | Yes | Reject due to ineligible customer group |
| No | No | No | Reject; verify error ordering or message priority per rules |

Not every combination needs a separate test if coverage can be justified with an appropriate technique. However, conditions and error priorities must be agreed upon.

### 7.4. Pairwise and Risk-Based Combinations

When there are many data dimensions such as role, browser, state, region, and payment method, full combinations grow rapidly. Pairwise or risk-based combinatorial design can be used to ensure important pairs of values appear at least once.

Pairwise does not replace testing high-consequence combinations. If a rule depends on three conditions simultaneously or a specific combination carries severe risk, add purposeful cases.

### 7.5. State and Transition Coverage

For objects with a lifecycle, consider these levels:

- Cover every critical state.
- Cover every valid transition.
- Cover high-risk invalid transitions.
- Cover repeated or concurrent events.
- Cover recovery states and uncertain states.

It is not necessary to test every possible path if the number is too large. Prioritize paths affecting data, permissions, money, or core journeys.

## 8. Managing Test Data Lifecycle

### 8.1. Creating, Using, Refreshing, and Cleaning Up Data

A basic lifecycle:

~~~mermaid
flowchart TD
    A[Identify test objectives and data requirements] --> B[Create or load data]
    B --> C[Verify preconditions]
    C --> D[Execute test]
    D --> E[Collect evidence]
    E --> F{Keep data?}
    F -- Yes --> G[Tag and protect data]
    F -- No --> H[Clean up or reset state]
    G --> I[Review retention period]
    H --> J[Verify no side effects remain]
~~~

Data should be created right before it is needed or pulled from managed fixtures. After execution, clean up data according to policy and verify that cleanup does not accidentally delete shared data.

### 8.2. Isolation Between Test Cases

To avoid dependencies and conflicts:

- Use unique identifiers per test run.
- Create separate accounts or tenants when needed.
- Do not share a mutable order across multiple tests.
- Reset state before each case that requires initial baseline data.
- Avoid execution order dependencies.
- Manage locks or resource limits when running in parallel.
- Record the relationship between data and test ID.

If one test needs data created by another test, treat it as an intentional chain and document the dependency explicitly; otherwise, each test should prepare its own conditions.

### 8.3. Safe Data Cleanup

Determine:

- Which data is permitted to be deleted.
- Which data must be retained for investigation.
- Whether a cleanup API can be used or an administrative process is needed.
- Whether dependencies cause deleting one record to affect others.
- Whether the data is being used by parallel tests.
- Whether appropriate retention periods and access permissions exist.

Prefer deleting by test run ID or dedicated namespace. Never run cleanup commands against production or shared data without approval and exact scope.

### 8.4. Time-Unstable Data

Data can change on its own due to background jobs, synchronization, expiration schedules, or other users. To control this:

- Use a mock clock or fixed timestamps if the system supports it.
- Disable or isolate background jobs in dedicated tests when appropriate.
- Choose time offsets far enough from thresholds if the objective is not boundary testing.
- Record creation time and expiration time.
- Verify state immediately before execution.
- Use locking or snapshots when consistency must be guaranteed.

## 9. Data for Integration, E2E, and Performance Testing

### 9.1. Integration Testing

Integration data must reflect relationships between services:

- Consistent IDs and reference keys.
- Compatible schemas and contract versions.
- Reconcilable states between provider and consumer.
- Input data covering both success and error responses.
- Correlation IDs for traceability.
- Data for timeouts, retries, and duplicate events if needed.

When a service is mocked, explicitly document which data and behaviors are produced by the mock.

### 9.2. E2E Testing

E2E data should represent realistic journeys and be independent enough to run repeatedly:

- Users with appropriate roles and permissions.
- Business objects with complete relationships.
- Dependent services in known states.
- Data identifiable by execution run.
- Ability to verify final outcomes at an authoritative source.
- A mechanism to clean up or reset state.

Avoid using a single large shared dataset for all journeys if scenarios can mutate each other's state.

### 9.3. Performance Testing

Performance data must represent the scale, distribution, and relationships the system will handle. A database with only a few records does not reflect query costs on large datasets.

Consider:

- Record volume and distribution over time.
- Hot/cold data ratio.
- Field lengths and diversity.
- Degree of joins across tables or objects.
- Read/write ratio and query patterns.
- Cache state and reference data.
- Impact of duplicate, skewed, or unevenly distributed data.

Do not use real personal data solely to reach scale. Synthetic data can be generated following realistic distributions and relationships while explicitly documenting model limitations.

## 10. Comprehensive Example: Order and Refund Verification

Suppose the objective is to confirm that the system calculates refund amounts accurately and never refunds more than the captured amount.

### 10.1. Identifying Data Types

Required:

- Valid customer and an account authorized to request refunds.
- An order with one or more line items.
- Prices, taxes, fees, and discounts.
- Original payment transaction.
- One or more prior refund transactions.
- Refund policy by status and product type.

### 10.2. Identifying States

| Dataset | Order status | Payment status | Objective |
|---|---|---|---|
| REF-01 | CONFIRMED | CAPTURED | Full refund when eligible |
| REF-02 | COMPLETED | CAPTURED | Verify post-completion policy |
| REF-03 | CONFIRMED | PARTIALLY_REFUNDED | Refund remaining balance |
| REF-04 | CANCELLED | REFUNDED | Do not refund beyond captured amount |
| REF-05 | CONFIRMED | PENDING | Reject or wait for payment result per policy |
| REF-06 | CONFIRMED | REFUND_PENDING | Test retry and reconciliation |

### 10.3. Creating Data and Expected Results

Suppose an order has a total captured amount of 500,000, with 100,000 already refunded and a maximum remaining refundable amount of 400,000 per policy.

Cases:

- Refund request of 200,000: accepted if other conditions are valid; total refunded becomes 300,000.
- Subsequent refund request of 400,000: rejected as it exceeds the remaining balance.
- Resending the same request after timeout: does not create a duplicate refund transaction.
- Pending refund transaction: not counted as completed if the contract distinguishes pending and completed states.
- Unauthorized user: rejected without modifying transactions.

Results must be reconciled across the order, original transaction, refund transactions, and reporting. Checking only the "Refund request successful" message is insufficient.

## 11. Recording Data and Traceability

### 11.1. Test Data Catalog Template

| Field | Meaning |
|---|---|
| Data ID | Unique data identifier |
| Test objective / Test ID | Objective or test case using the data |
| Data type | Valid, invalid, boundary, reference, transactional, sensitive... |
| Entity | Business object |
| Initial state | State prior to execution |
| Relationships | Relationships with users or other objects |
| Source | Synthetic, fixture, factory, API, sandbox, or approved source |
| Environment | Permitted environments for use |
| Expected transition | Expected state after action |
| Evidence | How data and outcomes are verified |
| Owner | Responsible person or team |
| Lifecycle | How data is created, refreshed, retained, and cleaned up |
| Sensitivity | Classification level and protection measures |

### 11.2. Linking Data to Tests

A useful traceability chain:

~~~text
Test objective
    -> Business rule
        -> Data type and state
            -> Test data ID
                -> Test case
                    -> Result and evidence
~~~

Examples:

| Objective | Data | State | Test case | Evidence |
|---|---|---|---|---|
| Do not purchase over stock | Product has 2 units, request 3 | ACTIVE / IN_STOCK | TC-INV-02 | Response and post-run inventory |
| Do not cancel shipped order | Order has recipient and tracking code | SHIPPED | TC-ORD-08 | Unchanged state and contract error |
| Do not access other tenant | Two tenants and two accounts | ACTIVE | TC-AUTH-05 | No data returned and records unchanged |
| No duplicate refund | One original transaction and idempotency key | REFUND_PENDING | TC-PAY-11 | Refund transaction count and final state |

### 11.3. Versioning and Reproducibility

To reproduce a run, store the necessary information:

- Application and schema versions.
- Fixture or factory version.
- Test run ID and Data ID.
- Environment, configuration, and timestamp.
- Seed or data generation method.
- Pre- and post-execution states.
- Correlation ID or evidence reference.

Do not store secrets or sensitive data in the repository unless authorized. You can store the generation logic and reference IDs while actual data is managed in an appropriate secure system.

## 12. Common Mistakes

1. **Using one dataset for every objective:** data fails to reflect the exact conditions of each rule.
2. **Creating only valid data:** misses boundary data, invalid data, and abnormal states.
3. **Not distinguishing data type from state:** knowing values without knowing what stage the object is in.
4. **Ignoring record relationships:** testing objects in isolation without verifying business constraints.
5. **Using shared mutable data:** tests overwrite or mutate each other's states.
6. **Depending on execution order:** a test only passes when another test created data beforehand.
7. **Using production data without controls:** creates privacy, security, and compliance risks.
8. **Creating states by bypassing invariants:** test data cannot exist in real-world conditions yet is used as evidence.
9. **Not verifying data before execution:** environment changes render preconditions invalid.
10. **Not cleaning up data:** pollutes the environment and causes errors in subsequent runs.
11. **Using overly small datasets for performance testing:** results do not represent real-world scale.
12. **Not recording data source and version:** impossible to reproduce or explain results.

## 13. Checklist for Determining Data Types and States Required for Each Objective

- [ ] Test objectives and rules to verify have been clearly described.
- [ ] Preconditions, input data, and expected observable results have been identified.
- [ ] Required valid, invalid, boundary, and reference data have been classified.
- [ ] Transactional data, historical data, and object relationships have been identified.
- [ ] Relevant initial and target states have been listed.
- [ ] Time-based, ownership, asynchronous processing, and uncertain states have been considered.
- [ ] Selected data is sufficient to prove the objective without redundant dependencies.
- [ ] Data sources, fixtures, factories, or generation methods have been defined.
- [ ] Sensitive data is classified and handled according to policy.
- [ ] Data is isolated between test cases and parallel runs.
- [ ] Safe creation, refresh, retention, and cleanup processes are in place.
- [ ] Appropriate coverage techniques such as equivalence partitioning, boundary values, or decision tables have been selected.
- [ ] Integration, E2E, and performance data are appropriately representative of the objective.
- [ ] Data IDs are linked to test cases, states, and evidence.
- [ ] Sufficient information is recorded to reproduce results and investigate discrepancies.

Determining the right data types and states ensures each test case reflects a specific business condition. When data is selected from objectives, has clear relationships and lifecycles, and is properly isolated and traceable, the team can test behavior more accurately, reproduce defects more easily, and make well-grounded quality decisions.
