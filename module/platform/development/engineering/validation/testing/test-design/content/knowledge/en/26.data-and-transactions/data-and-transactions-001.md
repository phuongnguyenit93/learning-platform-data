# Designing Tests for Constraints, Relationships, and Data Invariants

In **VALIDATION_TESTING_TEST_DESIGN**, an operation may return success yet still leave corrupted data behind: orphan records, duplicate identifiers, negative quantities, mismatched totals, or a half-committed transaction. Therefore, data testing must verify both the operation's outcome and the rules that must always hold true in the database and the business model.

Schema constraints protect data at the storage level. Relationships between records define how data is linked. Business invariants describe conditions that must hold across operations and state transitions. Transactions specify which changes must succeed or fail together. A meaningful test suite needs to cover all four layers.

This lesson explains how to translate data rules into test cases with clear inputs, initial state, actions, expected results, and assertions. Topics include constraints, referential relationships, cardinality, invariants, transaction atomicity/isolation, boundary data, concurrency testing, and building reliable fixtures.

## 1. Distinguishing Constraints, Relationships, and Invariants

These concepts are related but differ in scope:

| Concept | Meaning | Example |
|---|---|---|
| Constraint | Rule enforced by the database or schema | `quantity > 0`, non-null email, unique order code |
| Relationship | Association between records or aggregates | `Order` has many `OrderLine`s; `OrderLine` references `Product` |
| Cardinality | Allowed number of associations | An order has at least one line item |
| Business invariant | Business condition that must always hold within its applicable scope | Order total equals sum of line items plus fees minus discount |
| Transaction invariant | Condition that must hold after a completed transaction | Debit and credit in a money transfer must be consistent |

Constraints can usually be tested directly via insert/update/delete operations. Relationships require checking both keys and link semantics. Invariants may span multiple tables or business steps, so a single constraint may not be enough to protect them.

For example, `CHECK (quantity > 0)` can prevent an invalid quantity in a line item. However, it does not prove that the order total is calculated correctly or that total reserved quantity does not exceed inventory.

## 2. Starting from Testable Data Rules

Before writing tests, translate requirements into clear statements:

- Which fields are required to have a value?
- Which values must be unique and within what scope?
- What is the valid value domain?
- Which records are allowed to reference other records?
- How many records are allowed on each side of a relationship?
- When deleting or modifying a parent record, how must child data be handled?
- Which fields must change together?
- Which conditions must remain true after every operation?
- What happens when a step mid-transaction fails?

Each rule should have an observable expected result. Avoid vague requirements such as "data must be consistent." Write them as verifiable conditions, for example: "each order line must reference an existing product at order creation time" or "the balance after transfer equals the prior balance plus/minus the exact transfer amount."

## 3. Testing NOT NULL and Required Fields

`NOT NULL` ensures a column does not store an SQL `NULL` value. It does not automatically mean an empty string, zero, or an empty collection is invalid; those conditions require separate rules.

For required fields, distinguish between:

| Input | Question to Determine |
|---|---|
| Field omitted from request | Does the API apply a default or reject it? |
| SQL NULL | Does the database reject it? |
| Empty string | Is it valid under the business domain? |
| Whitespace-only string | Is it trimmed and rejected? |
| Default value | Is it assigned automatically? |
| Value `0` or `false` | Is this a valid value? |

For example, `display_name` may be `NOT NULL` while an empty string is still accepted by the database. If the requirement calls for at least one non-whitespace character, appropriate validation or a `CHECK` constraint and dedicated tests are needed.

Tests should verify both layers when needed:

1. The API/service returns an understandable validation error for invalid input.
2. The database still rejects invalid data if another write path bypasses service validation.

Do not use a mock repository to conclude that a `NOT NULL` constraint exists. Send operations to a test database with a real schema and observe the error or post-operation state.

## 4. Testing UNIQUE and Uniqueness

A `UNIQUE` constraint protects a column or group of columns from duplicate values according to database semantics. Tests need to clarify the uniqueness scope:

- System-wide or per tenant?
- Are codes case-sensitive?
- Is whitespace trimmed before comparison?
- Do soft-deleted records still occupy the code?
- How are `NULL` values handled by the database engine in use?
- Does uniqueness apply to a single column or a combination?

For example, if email is unique per tenant, the rule may correspond to a unique key on `(tenant_id, normalized_email)`, rather than a global email constraint.

### Basic Test Suite

| Test | Data | Expected |
|---|---|---|
| U1 | Insert a new code | Succeeds |
| U2 | Re-insert the same code in the same scope | Rejected |
| U3 | Same code in a different tenant | Per uniqueness scope policy |
| U4 | Different casing | Per normalization/collation rules |
| U5 | Record soft-deleted then code recreated | Per reuse policy |
| U6 | Two concurrent transactions create the same code | Only one succeeds if uniqueness is global within that scope |

Concurrency tests matter because checking first with a `SELECT` before `INSERT` does not guarantee uniqueness when two requests run simultaneously. The database constraint must be the final line of defense.

### Multi-Column UNIQUE

For composite unique keys, the entire combination must be tested:

~~~sql
UNIQUE (tenant_id, external_reference)
~~~

Tests should demonstrate:
- Same tenant and same reference are rejected.
- Same tenant but different reference are accepted.
- Different tenant with the same reference is handled per the exact rule.
- Updating one component of the key does not create a duplicate.

Do not test only two identical values across all columns; vary each component to verify the constraint's scope.

## 5. Testing CHECK Constraints and Value Domains

`CHECK` constraints restrict values by an expression. For example:

~~~sql
CHECK (quantity > 0)
CHECK (discount_percent >= 0 AND discount_percent <= 100)
CHECK (valid_to > valid_from)
~~~

For each value domain, select data at:

- The lowest allowed value.
- Just below the boundary.
- Exactly on the boundary.
- Just above the boundary.
- A typical mid-domain value.
- Extreme values of the data type.
- `NULL` if the column allows it or has a specific rule.

For example, with discount from 0 to 100:

| Input | Expected for domain [0, 100] |
|---:|---|
| -1 | Rejected |
| 0 | Accepted |
| 50 | Accepted |
| 100 | Accepted |
| 101 | Rejected |

Note: in SQL, `CHECK` typically rejects only `FALSE` expressions; an `UNKNOWN` result due to `NULL` may not be rejected. Therefore, if `NULL` is invalid, `NOT NULL` or an equivalent condition and a dedicated test are required. Exact semantics should also be verified on the actual engine.

## 6. Testing FOREIGN KEY and Referential Integrity

Foreign keys ensure a foreign key value references an existing key or is handled according to the schema policy. Tests should cover:

- Inserting a child record with a valid parent key.
- Inserting a child record with a non-existent parent key.
- Changing the foreign key to another valid parent.
- Changing the foreign key to a non-existent parent.
- Deleting a parent record while child records still exist.
- Deleting a parent record when no child records remain.
- `ON DELETE`/`ON UPDATE` behavior per contract.

Common policies:

| Policy | Behavior to Verify |
|---|---|
| RESTRICT/NO ACTION | Rejects deleting/changing parent key while children exist per engine semantics |
| CASCADE | Deletes or updates child records along with the parent operation |
| SET NULL | Sets child foreign key to `NULL` if the column permits it |
| SET DEFAULT | Assigns default if supported by the schema and engine |

Do not only assert that the parent operation succeeds or fails. Read back the child data to verify actual state. For cascade, verify the exact set of affected records and ensure unrelated data remains intact.

### Avoiding Confusing Validation with Referential Integrity

A service may check that a product exists before creating an `OrderLine`. However, if the product is deleted between the check and the insert, service-level validation alone may be insufficient. Foreign keys help protect integrity at write time. Tests must verify the actual database constraint and how the service handles violation errors.

## 7. Testing Cardinality and One-to-Many / Many-to-Many Relationships

Data relationships can have the following cardinalities:

- One-to-one (1:1).
- One-to-many (1:N).
- Many-to-many (N:M) via a junction table.
- Zero-or-one (0:1) or zero-or-many (0:N) depending on requirements.

For example, `Order` and `OrderLine` are 1:N. Tests should verify:

- An order can have multiple valid lines.
- A line belongs to exactly one order.
- A line cannot be created referencing a non-existent order.
- Whether the rules allow an empty order.
- Deleting an order handles lines per policy.
- A line cannot be attached to two orders simultaneously.

Some cardinalities cannot be expressed solely via foreign keys. For example, "every order must have at least one line" typically requires transaction logic, triggers, or an appropriate storage model. Tests must check this through complete business operations, without assuming an FK already enforces that condition.

For N:M relationships, test the junction table:
- Is the key pair `(student_id, course_id)` unique?
- Can the same association be added twice?
- Does deleting one side handle associations properly?
- Are relationship attributes such as `role` or `enrolled_at` stored correctly?

## 8. Testing Parent-Child Relationships and Data Lifecycle

Relationships are not just keys. The lifecycle of related objects must be tested:

For example, `Customer`, `Order`, and `Invoice`:
- An order must belong to a valid customer.
- An invoice must reference the correct order.
- Do not create an invoice for a cancelled order if prohibited by rules.
- Do not delete a customer if order history must be preserved.
- If a customer is deactivated, transaction history remains retrievable.

Distinguish:
- Hard delete: removing records from storage.
- Soft delete: marking records as no longer active.
- Archive: moving data to archival storage.

Tests should verify whether default queries filter out soft-deleted records, whether FK relationships remain intact, and how uniqueness rules apply to soft-deleted data.

## 9. Business Invariants Across Multiple Records

Many invariants cannot be tested via single-row constraints alone:

- Sum of line items equals order total.
- Reserved quantity does not exceed available inventory.
- Total debits and credits balance, minus defined fees.
- An invoice has at most one corresponding successful payment.
- An account does not have a negative balance.
- A reservation is released only once.
- Total allocated portions do not exceed the quota.

Example order total:

\[
OrderTotal = \sum_i (LineQuantity_i \times UnitPrice_i) + ShippingFee - Discount
\]

Tests must prepare multi-line data with varying prices, quantities, fees, and discounts; after the operation, read back persisted data and compute the expected result independently from the rules. Do not reuse the application's own total calculation function to generate the expected result, as bugs could repeat in both the implementation and the oracle.

### Global Invariants and State-Specific Invariants

- Global invariant: always true, e.g., an order line's quantity must be positive.
- State-specific invariant: true when an object is in a certain state, e.g., a `PAID` order must have a payment reference.
- Transition invariant: must hold after an operation, e.g., cancelling an order must release active reservations.

Explicitly document the applicable scope so you do not over-assert during valid intermediate states.

## 10. Testing Derived/Duplicate Data and Cross-Field Consistency

Some rules depend on multiple fields within the same record:

- `start_at < end_at`.
- `status = PAID` requires `paid_at` to have a value.
- `status = CANCELLED` requires `cancelled_at` to have a value.
- `currency` must be compatible with precision or amount type.
- `country_code` determines postal code format.
- A field is only allowed to have a value when another field is in a corresponding state.

Tests should build a decision table for combinations:

| Status | paid_at | Expected |
|---|---|---|
| PENDING | NULL | Valid |
| PAID | Has value | Valid |
| PAID | NULL | Rejected if invariant requires it |
| CANCELLED | Has paid_at | Per refund/history policy |
| PENDING | Has paid_at | Rejected if disallowed |

If a rule spans multiple tables or steps, test at the service/transaction boundary to verify the full invariant.

## 11. Transactions and Atomicity

A transaction groups multiple operations into a single logical unit. Atomicity requires that all changes within a transaction commit together or roll back together per contract.

Example money transfer:

1. Subtract balance from source account.
2. Add balance to target account.
3. Write transfer record.

If step 2 or 3 fails, the final state must not leave only the debit without the corresponding credit or transaction record.

### Mid-Transaction Failure Test Matrix

| Failure Point | Expected |
|---|---|
| Before debit | No data changed |
| After debit, before credit | Debit rolled back if in the same transaction |
| After credit, before transfer record | Both changes rolled back if in the same transaction |
| Commit succeeds | Both balances and transfer record reflect the transaction together |
| Commit fails | No partially committed state |

Tests should inject controlled failures at each necessary point, then open a new transaction/connection to read committed state. Reading from the same uncommitted transaction may not reflect the state visible to other clients.

### Not Confusing Test Framework Rollback with Application Rollback

Some test frameworks automatically wrap each test in a transaction and roll it back at the end. While convenient for cleanup, this can mask bugs if the application opens nested transactions, commits, or uses a separate connection.

When testing atomicity, ensure the test observes the application's actual transaction. Use a dedicated test database, an independent connection, and actively verify after the operation completes.

## 12. Testing Isolation and Transaction Anomalies

Isolation defines how concurrent transactions see and affect each other's data. Depending on the isolation level and engine, the following may occur:

- Dirty read: reading uncommitted data from another transaction.
- Non-repeatable read: reading the same row twice in one transaction and seeing different values.
- Phantom read: re-running the same query returns a different set of rows because another transaction inserted/deleted rows.
- Lost update: one update overwrites another update.
- Write skew: two transactions update different rows but together violate an overall invariant.

Do not assume every database behaves identically at the same isolation level. Tests must run on an engine and configuration close to production, specify the isolation level, and verify behavior against the contract.

Example invariant: at least one doctor must always be on duty. Two transactions both read that two doctors are on duty, and each takes one off duty. Without appropriate locking or constraints, both can commit and leave zero doctors on duty. Tests must coordinate both transactions to read the snapshot before updating, then verify that at least one transaction is rejected/retried or the invariant still holds.

## 13. Testing Concurrency and Race Conditions

To make concurrency tests meaningful:

1. Establish a deterministic initial state.
2. Open two or more independent transactions.
3. Use a barrier/latch to synchronize read or write points.
4. Execute competing operations according to the scenario.
5. Let transactions complete.
6. Read final state via a new connection.
7. Verify invariants and side-effect counts.

Do not rely on fixed sleeps to induce races; execution scheduling can differ across machines and CI. Use synchronization primitives or test hooks at appropriate boundaries.

### Example: Two Requests Ordering the Last Unit Simultaneously

Initial state: available stock equals 1. Two transactions simultaneously attempt to reserve 1 unit.

Expected:
- At most one reservation succeeds.
- Stock is non-negative.
- No two orders receive the same last unit.
- Reservation history accurately reflects the outcome.

If both requests return success while stock becomes negative or reservations are duplicated, the invariant has been broken.

## 14. Testing Optimistic Locking and Version Fields

Optimistic locking commonly uses a version number or updated timestamp to detect two updates based on the same version.

Scenario:
1. Two transactions read the same record at version 5.
2. Transaction A updates and increments version to 6.
3. Transaction B attempts to update with the condition that version is still 5.
4. The database updates 0 rows or returns a conflict depending on the adapter.
5. The service handles the conflict per contract: returning an error, retrying, or reloading and recalculating.

Assertions:
- A's update is not lost.
- B does not silently overwrite newer data.
- Version increments the exact number of times.
- Conflict is clearly categorized.
- If retried, business rules are recalculated on the new state.

Do not check HTTP status alone. Read the record back and verify values, version, and invariants.

## 15. Testing Idempotency and Duplicate Transactions

Requests may be resent due to timeouts, client retries, or at-least-once message processing. Idempotency ensures the same logical request does not produce duplicate side effects outside policy.

Example with `idempotency_key`:
- First call: creates order and payment attempt.
- Second call with same key and payload: returns equivalent result or references the same order.
- Same key but different payload: handled per contract, typically rejected as a conflict.
- Different key: treated as a new request.
- Two concurrent requests with the same key: only one business effect is produced.

Tests must verify both data and side effects:
- Only one order is created.
- Only one payment intent/charge per contract.
- Retry response links to the same outcome.
- Payload conflict does not overwrite existing data.
- Key expiration or reuse follows defined policy.

A unique constraint on the idempotency key is often an essential part, but duplicate request handling logic also needs checks on payload, state, and stored response.

## 16. Testing Outbox and Database-to-Event Consistency

In an event-driven architecture, a business operation may both update the database and emit an event. If the database write succeeds but event publishing fails, consumers do not know the change occurred. If the event is sent first and the transaction rolls back, consumers may receive an event without corresponding data.

Transactional outbox stores events in the same transaction as business data. A separate publisher sends events after commit.

Tests can verify:
- When the business operation rolls back, no committed outbox event exists.
- When commit succeeds, both data and outbox record exist together.
- The publisher sends events and marks status per contract.
- Retries do not lose events.
- Redelivery can occur, so consumers need idempotency if delivery is at-least-once.

Do not assert that an event was sent to the broker immediately inside the transaction if the design uses an asynchronous outbox. Test at the right boundaries: outbox row after commit, then publisher/broker in integration tests.

## 17. Testing Monetary, Quantity, and Precision Data

Monetary and quantity data often carry critical invariants:

- Amount is non-negative or strictly positive depending on the operation.
- Currency is clearly specified.
- Precision and scale are appropriate.
- Component sums match the final total.
- No overflow or wrap-around.
- Rounding follows published rules.

Tests should select:
- 0, minimum valid value, and just below it.
- Maximum supported value and just above the limit.
- Values with decimal places at allowed scale and exceeding scale.
- Negative, positive, and very large values.
- Combinations where the sum exceeds limits.
- Multiple line items comparing per-line rounding vs. total rounding.

For money, prefer decimal or integer in the smallest currency unit. Do not compute expected values using floating-point arithmetic in the same way as the implementation if it can lead to the same rounding error.

Example:

\[
Total = \sum_i (Quantity_i \times UnitPrice_i) + Fee - Discount
\]

Tests must clearly establish per-line rounding vs. total-only rounding, currency scale, and how discounts exceeding subtotal are handled.

## 18. Testing Time and Validity Intervals

Temporal relationships often have error-prone boundaries:

- `start_at < end_at` or `start_at <= end_at`?
- Is the interval `[start, end)`, `(start, end]`, or another form?
- Are overlapping intervals allowed?
- Are timezones stored in UTC or local time?
- How do DST or date rollovers affect behavior?
- Is an expiring record still considered active right at the boundary timestamp?

For example, a reservation valid over `[created_at, expires_at)`:
- One small time unit before `expires_at`: still valid.
- Exactly at `expires_at`: expired.
- After `expires_at`: expired.

Use a controlled clock in service tests and timezone-explicit timestamp data in database tests. Do not use the machine's current wall-clock time as an implicit expected value.

## 19. Testing Historical Data and Schema Updates

Migrations can alter constraints, data types, defaults, or relationships. Migration tests should verify:
- The new schema has the expected constraints.
- Legacy data is transformed properly.
- Invalid data is handled according to plan.
- Unique indexes can be created after resolving existing duplicates.
- Foreign keys do not leave orphan records.
- Rollback migrations if required by the system.
- The new application version can read/write migrated data.

Do not merely check that the migration exits with code 0. Inspect the schema or execute intentional inserts/updates to verify constraints were actually created.

For large datasets, migration tests may need fixtures representing legacy data classes: nulls, duplicates, boundary values, missing relationships, and soft-deleted records.

## 20. Preparing Fixtures and Isolating Test Data

Test data needs a clear initial state without execution-order dependencies:

- Use a dedicated ID or namespace per test.
- Create data in dependency order: parents before children.
- Do not share mutable fixtures across parallel tests.
- Clean up data respecting relationships and FK policies.
- Use transaction rollback where appropriate, without letting it hide commit behavior that needs testing.
- Verify cleanup does not accidentally delete out-of-scope data.
- Use a dedicated database or schema per CI job when needed.

For transaction/concurrency tests, avoid wrapping the whole test in a framework transaction if independent connections must observe commits. Choose cleanup via dedicated schema/database or deletion by test namespace.

### Fixture Builders

Fixture builders help create valid data by default:

~~~ts
const order = anOrder()
  .forCustomer(customerId)
  .withLine({ productId, quantity: 2, unitPrice: 10000 })
  .withStatus("PENDING_PAYMENT")
  .build();
~~~

When testing a constraint, intentionally modify only the single property under test to create invalid data. This reduces the risk of a test failing because another field was accidentally missing.

## 21. Distinguishing Validation, Constraint, and Transaction Errors

An invalid input can be rejected at multiple layers:

| Layer | Example | Expected |
|---|---|---|
| API validation | Missing required email | Request error specifying the field |
| Domain validation | Cannot cancel a delivered order | Business error |
| Database constraint | Duplicate key inserted via direct write path | Unique violation handled |
| Transaction | Second write step fails | Rollback or compensating state per contract |
| Concurrency control | Version has changed | Conflict/retry per policy |

Do not assert that every case simply returns a generic error. Categorizing errors helps clients know whether to fix the request, retry, reconcile, or escalate.

At the same time, do not let service validation become an excuse to skip database constraints. Multiple write paths may exist; the database still needs to protect core data rules.

## 22. Composite Test Matrix for Order

Suppose an order consists of a header and multiple lines, references a customer and products, and has a total amount, status, and payment record.

| Test | Condition/Operation | Key Assertion |
|---|---|---|
| D1 | Create order with valid customer | Header saved and FK valid |
| D2 | Non-existent customer | Rejected; no orphan order |
| D3 | Create line with `quantity = 0` | Rejected by validation/constraint |
| D4 | Create two lines with valid products | Cardinality and relationships valid |
| D5 | Duplicate idempotency key | Second order not created |
| D6 | Line sum and header total mismatch | Rejected or recalculated per contract |
| D7 | Header save succeeds but line insert fails | Transaction rolls back leaving no partial order |
| D8 | Two requests reserve last stock unit | At most one reservation succeeds |
| D9 | Payment declined | Not marked `PAID` and no success payment created |
| D10 | Retry same key after timeout | No duplicate charge/record created |

This matrix is a starting point. Each test needs specific fixtures, expected results, and observation points. Tests can be separated at repository, service, or integration level depending on the goal.

## 23. Choosing Assertions and Observation Points

Assertions should verify actual state after the operation:
- Re-read records via an authoritative repository or query.
- Check counts of created/updated/deleted rows.
- Verify FKs and unique keys with real database operations.
- Verify aggregates via independent calculations.
- Verify transactions via another connection after commit/rollback.
- Check outbox/events at the proper processing stage.
- Check side-effect counts and idempotency.

Do not merely assert that an exception was thrown. An exception can occur after partial data has already committed. Read back state and verify invariants.

Do not assert on the entire object if it includes metadata fields outside the contract. Select meaningful fields, relationships, and aggregates; when needed, assert both counts and ID sets to catch missing or duplicated records.

## 24. When Is Testing Against a Real Database Needed?

Use a real database engine in tests when the objective involves database semantics:
- `UNIQUE`, `FOREIGN KEY`, `CHECK`, and `NOT NULL` constraints.
- Transactions, rollbacks, and isolation.
- Locking, optimistic versioning, and concurrency.
- Numeric types, precision, collation, and timezones.
- Triggers, generated columns, or stored procedures.
- Queries, indexes, and migrations.

In-memory databases or fakes can differ from the production engine. If used, document limitations and supplement with tests on a compatible engine. A test using a mock repository cannot prove that a database constraint exists.

Not every unit test needs to spin up a database. Use integration tests selectively where evidence of real persistence and transactions is required.

## 25. Common Mistakes When Designing Data Tests

1. **Checking only the API response.** Misses corrupted data or committed side effects.
2. **Testing only writes through the service.** Fails to prove database constraints protect all write paths.
3. **Mocking repositories when testing FK/UNIQUE.** Mocks do not enforce database semantics.
4. **Skipping boundary data.** Misses `>`/`>=`, precision, and null bugs.
5. **Failing to distinguish NULL from empty string.** Tests the wrong data domain.
6. **Not testing unique key scope.** Misses tenant or composite key bugs.
7. **Testing only FK inserts.** Ignores updates, deletes, and cascades.
8. **Not checking cardinality.** Relationships can be wrong even with valid FKs.
9. **Computing expected results using the implementation itself.** The oracle repeats the same bug.
10. **Not inducing mid-transaction failures.** Fails to prove rollback/atomicity.
11. **Using a single connection to check commit.** May fail to observe what another client sees.
12. **Using sleep to induce races.** Non-deterministic tests.
13. **Not controlling isolation levels.** Results differ across engines or environments.
14. **Wrapping tests in a transaction that prevents real commits.** Can mask transaction bugs.
15. **Not testing concurrent idempotency.** Two requests can both create side effects.
16. **Ignoring soft deletes and historical data.** Unique/FK semantics may break.
17. **Not testing migrations.** Constraints exist in code but are missing from the actual schema.
18. **Unisolated cleanup.** Tests become order-dependent or delete the wrong data.

## 26. Checklist for Designing Constraint, Relationship, and Invariant Tests

- [ ] Each data rule is written as a testable condition.
- [ ] Schema constraints, relationships, cardinality, and business invariants are distinguished.
- [ ] `NOT NULL` is tested separately from empty string, missing, and default.
- [ ] `UNIQUE` is tested for exact scope, composite keys, and concurrency.
- [ ] `CHECK` has boundary tests and `NULL` cases where relevant.
- [ ] Foreign keys are tested for insert, update, delete, and cascade behavior.
- [ ] Cardinality and parent-child lifecycles are verified.
- [ ] Multi-record invariants are computed from an independent oracle.
- [ ] Transactions are tested at mid-flight failure points.
- [ ] Isolation/concurrency tests use controlled connections and synchronization.
- [ ] Idempotency is tested for retries and concurrent requests.
- [ ] Outbox/events are verified at exact commit and publish boundaries.
- [ ] Money, quantities, time, and precision have appropriate boundary tests.
- [ ] Fixtures are independent, created in order, and deterministically cleaned up.
- [ ] Tests run against an appropriate database when real semantics must be verified.
- [ ] Assertions verify persisted data, not just exceptions or responses.
- [ ] Tests trace back to the requirements and invariants being protected.

## 27. Practice Exercise

An inventory management system has tables `Product`, `Warehouse`, `StockBalance`, `Reservation`, and `OrderLine`. Rules:

- Each `StockBalance` belongs to exactly one product and one warehouse.
- The pair `(product_id, warehouse_id)` is unique.
- On-hand quantity and reservation quantity are non-negative.
- Total active reservations do not exceed reservable quantity.
- An `OrderLine` references an existing product.
- When two orders request the last remaining unit simultaneously, at most one reservation is confirmed.

Complete the following:

1. List the required `NOT NULL`, `UNIQUE`, `CHECK`, and `FOREIGN KEY` constraints.
2. Write tests for duplicate composite keys and negative/zero/boundary values.
3. Design tests for the `Product`–`StockBalance`–`Reservation`–`OrderLine` relationships.
4. Write invariants for available stock and total reservations.
5. Simulate a failure between creating a reservation and updating stock balance; define the expected state.
6. Design two concurrent transactions reserving the last unit using a barrier instead of sleep.
7. Verify that retrying with the same idempotency key does not create duplicate reservations.
8. Choose assertions and post-commit read points.
9. Identify which tests require a real database engine and which can use fakes.

**Self-assessment criteria:** Constraints are tested directly; relationships and cardinality have dedicated tests; invariants hold after success, rejection, and failure; transactions leave no partial data; concurrency tests are deterministic; expected results are independent of the implementation.

Designing tests for data requires looking end-to-end from a single column and relationship to an entire transaction. When constraints are tested on a real database, relationships and cardinality are verified, invariants are independently calculated, and mid-transaction failure paths are covered, tests provide evidence that data stays consistent under realistic and competing operations.
