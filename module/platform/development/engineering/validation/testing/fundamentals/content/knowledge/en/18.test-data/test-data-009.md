# Isolating Data Per Test and Preparing for Cleanup

## Learning Objectives

After this lesson, learners can:

1. Explain why a test's data must be isolated from other tests' data.
2. Design a data lifecycle covering preparation, creation, usage, evidence capture, and cleanup.
3. Choose suitable data creation methods: fixtures, factories, API setup, seed data, transactions, or ephemeral environments.
4. Manage shared data, per-test data, and per-run data.
5. Handle conflicts when tests run in parallel, retry, or abort mid-flight.
6. Design safe, scoped, idempotent cleanup that does not erase evidence needed for investigation.
7. Detect orphan data, govern retention periods, and protect sensitive data in test environments.

## 1. Why Must Data Be Isolated Per Test?

A test suite may contain hundreds or thousands of tests. Many tests interact with accounts, products, orders, inventory, or database records. If one test mutates data used by another test, outcomes can become dependent on execution order.

Example:

- `TC-01` orders two items and drops inventory from 5 to 3.
- `TC-02` assumes starting inventory is still 5.
- Running `TC-02` alone passes; running after `TC-01` fails.

`TC-02` depends on state left behind by another test. Its outcome no longer reflects solely the feature under test.

Another scenario occurs when two workers concurrently run an order-creation test with a hardcoded ID `ORDER-001`. One worker creates the order first; the other hits a duplicate-ID error. Tests can fail intermittently even when the ordering feature works properly.

**Test data isolation** organizes data and state so every test or run has a clear data scope, limiting unintended mutual interference. The goal is making results:

- Repeatable under identical conditions.
- Free from execution-order dependencies.
- Safe for parallel execution.
- Easy to investigate on failure.
- Cleanable without harming unrelated data.

Data isolation does not necessarily require giving every test its own database. You can use namespaces, unique identifiers, transactions, separate schemas, or ephemeral environments depending on test level and cost.

## 2. Test Data Lifecycle

Test data should be managed as a resource with a lifecycle rather than created ad hoc before execution and abandoned indefinitely.

~~~mermaid
flowchart TD
    A["Identify objective and required data"] --> B["Choose isolation scope and owner"]
    B --> C["Create data and verify preconditions"]
    C --> D["Execute test"]
    D --> E["Collect results and evidence"]
    E --> F{"Retain data for investigation?"}
    F -->|"Yes"| G["Mark time-bound retention"]
    F -->|"No"| H["Run scoped cleanup"]
    G --> I["Retention expires"]
    I --> H
    H --> J["Verify cleanup and record"]
~~~

A standard lifecycle covers these stages:

1. **Design:** determine needed data, initial state, and isolation strategy.
2. **Setup:** create or restore data before running.
3. **Verify setup:** confirm data genuinely satisfies preconditions.
4. **Execute:** perform test actions and observe results.
5. **Capture evidence:** save outcomes, IDs, logs, or required states.
6. **Cleanup or retain:** clean up data or retain under control for investigation.
7. **Verify cleanup:** confirm resources were cleaned or marked retained per policy.

If a test aborts mid-way, cleanup must still get a chance to execute. If the test runner terminates abruptly, mechanisms must detect and sweep leftover data.

## 3. Classifying Data by Usage Scope

Not every piece of data must be freshly created per test. Classifying up front helps choose proper management.

| Data Type | Examples | Typical Scope | Management Approach |
| --- | --- | --- | --- |
| Stable reference data | Country catalogs, currencies, status codes | Many tests or entire environment | Versioned seeds, read-only if possible. |
| Shared fixtures | Sample accounts, standard products | A test group with shared goal | Clear permissions, states, and owners; avoid arbitrary mutation. |
| Per-test data | Carts, orders, login sessions | One test | Created in setup, tagged with test ID, cleaned post-run. |
| Per-run data | Request IDs, test emails, namespaces | One test run or worker | Generate unique IDs, save for traceability and cleanup. |
| Runtime-generated data | Order IDs, transactions, event IDs | Created during execution | Capture from responses/logs and link to run ID. |
| Defect investigation data | Failure-reproducing records | One investigation or fixed window | Isolate, retain evidence, clean only when permitted. |

### 3.1. Reference Data

Reference data changes infrequently, such as shipping methods or currency codes. It can be seeded once per environment or version-controlled. Restrict write permissions so one test cannot accidentally alter data depended on by many others.

If reference data evolves across business versions, tests must know which version applies. Never assume seed data loaded months ago remains accurate.

### 3.2. Shared Fixtures

A fixture is pre-prepared data or state for a test or group of tests—for example, a test account permitted to browse products.

Shared fixtures are safe only when:

- Consuming tests do not mutate shared state, or reliable restoration exists.
- Data is not deleted by one test while another still uses it.
- Permissions and usage scope are documented clearly.
- An owner or update workflow exists.

If a test mutates balances, permissions, stock, or order states, create a dedicated record instead of modifying a shared fixture.

### 3.3. Per-Test and Per-Run Data

Dedicated data lets each test establish its own preconditions—for instance, creating one customer, one test SKU, and one order with unique IDs per run. Data is tagged with a test ID or run ID for precise querying and cleanup.

A test may use run-scoped data so multiple steps within the same scenario reference it. That does not permit other tests to share that data.

## 4. Choosing an Isolation Strategy

Multiple isolation approaches exist; choose based on data scope, controllability, and cost.

### 4.1. Unique Identifiers and Namespaces

Generate distinct IDs per run or worker. Examples:

- `run-20261214-worker-03-customer-001`
- `test-ORD-05-9f31-product`
- `qa+run4821@example.test`

Identifiers should:

- Never collide across concurrent runs.
- Link cleanly to test ID/run ID.
- Contain no real personal info or secrets.
- Fit system format constraints.

Avoid relying solely on timestamps if multiple tests can create records within the same time unit. Combine run ID, worker ID, and sequence numbers or sufficiently long random tokens.

### 4.2. Worker- or Schema-Scoped Data

For database-backed integration tests, assign a separate schema or tenant per worker. This reduces worker contention while requiring schema provisioning, permissions, and teardown management.

Example:

| Worker | Namespace |
| --- | --- |
| Worker A | `test_run_4821_a` |
| Worker B | `test_run_4821_b` |
| Worker C | `test_run_4821_c` |

If the application lacks multi-tenant or multi-schema support, use an `owner`/`run_id` column to distinguish records, provided every query and cleanup respects that scope.

### 4.3. Transactions and Rollbacks

At component or integration levels using one controllable database, tests can execute inside a transaction and roll back afterward.

Advantages:

- Fast cleanup.
- Eliminates manual delete statements.
- Prevents tests from leaving committed changes inside that transaction.

Limitations:

- Not all engines or systems support rolling back every operation.
- Transactions may not span external services, message brokers, emails, or payment gateways.
- Tests may emit external side effects before rollback occurs.
- Explicit commits or async background jobs can escape the transaction.

Never assume a database rollback undoes every test impact. Multi-system workflows need dedicated cleanup or compensation per dependency.

### 4.4. Ephemeral Environments or Resources

For high isolation needs, provision:

- Temporary databases/schemas.
- Dedicated containers or service instances.
- Queues, topics, or buckets named per run.
- Test tenants or workspaces.
- Separate sandboxes if providers support them.

Ephemeral environments prevent collisions and delete cleanly by run, yet incur resource, lifetime, and cost overhead. If provisioning is slow, reserve it for high-risk tests or scheduled pipelines.

### 4.5. Quick Comparison

| Strategy | Isolation Level | Advantages | Limitations |
| --- | --- | --- | --- |
| Unique ID/namespace | Medium to high if all queries obey | Lightweight, traceable, parallel-friendly | Every component must respect/filter namespace. |
| Read-only shared fixtures | Good for immutable data | Fast, minimal setup | Unsuitable if tests mutate state. |
| Transaction rollback | High within transaction boundary | Fast cleanup, minimal residue | Does not cover external side effects. |
| Separate schema/tenant | High | Clean data separation | Resource cost and lifecycle management needed. |
| Ephemeral environment | Very high if all deps isolated | Near-total independence | Slow, costly, operationally complex. |

## 5. Preparing Data with Fixtures, Factories, and API Setup

### 5.1. Fixtures

Fixtures describe data or state needed by a test. A good fixture has an intention-revealing name, explicit scope, and minimal hidden behavior.

Example:

~~~python
@pytest.fixture
def available_product(test_run):
    product = create_product(
        sku=test_run.unique_id("sku"),
        status="ACTIVE",
        price=100000,
        stock=5,
        owner_run=test_run.id,
    )
    yield product
    delete_product(product.id, owner_run=test_run.id)
~~~

This is pytest-style pseudocode. In real projects, creation and deletion must use authorized APIs or mechanisms; cleanup must verify ownership before deleting.

### 5.2. Factories

Factories construct records from parameters and purposeful defaults. For example, a product factory may let tests specify:

- `ACTIVE` or `INACTIVE` status.
- Price, stock, and product category.
- Per-run identifier.
- Extra attributes needed for a given test.

Factories prevent duplicated setup code while avoiding excessive hidden defaults. Tests should explicitly show which attributes matter to their objective.

### 5.3. API Setup

Admin APIs or test-environment endpoints can create data. Advantages include passing through system validation and logic, reducing coupling to internal table schemas.

Yet API setup may:

- Run slower than direct fixtures.
- Trigger multiple services and extra side effects.
- Be unable to construct certain error states or abnormal data.
- Face permission limits or not exist in production-like environments.

Choose API setup when valid application-workflow data is needed; use dedicated factories or fixtures when exact, isolated, reproducible states are required.

### 5.4. Seed Data

Seed data is initial data loaded into an environment. Suitable for reference data or stable shared datasets. Seeds should:

- Have versioned source scripts.
- Be safely repeatable (idempotent) if workflows require it.
- Define update and cleanup rules.
- Avoid real secrets or unnecessary personal data.
- Resist arbitrary modification by ordinary tests.

Do not use shared seed data for tests that mutate long-lived state. Clone isolated copies or reset to a known fixture before each run.

## 6. Designing Setup and Teardown

**Setup** prepares data and state before execution. **Teardown** frees resources or restores state afterward. Design them as a pair.

### 6.1. Setup Must Be Verifiable

Setup must not merely fire creation calls and assume success. Verify:

- Records created with expected IDs.
- States, permissions, and relationships match.
- Dependencies are ready.
- Data belongs to the test's namespace/run.
- Preconditions stayed intact prior to execution.

If setup fails, mark the test `BLOCKED` or setup error per convention rather than reporting `FAIL` on the feature under test.

### 6.2. Teardown Must Be Scoped

Cleanup must pinpoint exact test-created resources. Never delete using broad conditions like "delete all `DRAFT` orders," which risks wiping another user's or another test's data.

For instance, cleanup targets only records owned by the current run:

~~~sql
DELETE FROM test_orders
WHERE test_run_id = :test_run_id;
~~~

This is an illustrative example. In real systems, respect foreign-key order, access permissions, and approved deletion workflows. Before deleting, verify `test_run_id` is right and affected counts fit within expectations.

### 6.3. Ensure Teardown Runs When Tests Fail

If a test aborts on an assertion mid-way, cleanup must still run. Use fixture teardown, `finally` blocks, or framework resource-management hooks.

~~~python
resource = None
try:
    resource = create_test_resource(owner_run=run_id)
    run_scenario(resource)
    assert_expected_result(resource)
finally:
    if resource is not None:
        cleanup_resource(resource.id, owner_run=run_id)
~~~

This illustrates `finally`-based cleanup. If cleanup itself throws an error, log the cleanup error separately and preserve IDs for follow-up. Never let cleanup errors mask the primary test failure.

### 6.4. Cleanup Should Be Idempotent

Good cleanup is idempotent: the first run frees resources; subsequent runs neither throw dangerous errors nor delete unrelated data.

Examples:

- If a record is already deleted, cleanup logs "already absent" and finishes safely.
- If a temporary queue was released, subsequent cleanup does not delete a same-named queue from a newer run.
- If a resource is marked retained, cleanup honors the retention flag.

Idempotent does not mean swallowing all errors. If a resource exists under a different owner, cleanup must halt and report an ownership conflict rather than deleting it.

## 7. Managing Data During Parallel Test Execution

Parallel execution cuts pipeline duration yet increases data-collision risk.

### 7.1. Types of Collisions

- Two tests updating the same account or balance.
- Two workers using the same email, SKU, or request ID.
- One test deleting a fixture while another test uses it.
- One test resetting a table while another asserts against it.
- Two runs creating queues or buckets with hardcoded names.
- Async jobs from an old run writing data into a new run's namespace.

### 7.2. Preventing Collisions

1. Generate unique IDs per run, worker, and test.
2. Use separate namespaces or tenants wherever possible.
3. Keep shared data read-only.
4. Never reset the entire environment while other tests run.
5. Tag generated resources with owner/run IDs.
6. Clean within scope and verify ownership before deletion.
7. For un-isolatable resources, enforce deliberate locks or concurrency caps.

Avoid sharing one account across all tests if tests change its permissions, password, status, or cart. Read-only tests may share an account, yet write tests need dedicated data or explicit synchronization.

### 7.3. Per-Run Namespace Example

Suppose a pipeline runs two workers:

| Attribute | Worker A | Worker B |
| --- | --- | --- |
| run ID | `RUN-4821` | `RUN-4821` |
| worker ID | `A` | `B` |
| test email | `qa+RUN4821-A@example.test` | `qa+RUN4821-B@example.test` |
| request ID | `RUN4821-A-REQ-001` | `RUN4821-B-REQ-001` |
| owner tag | `RUN-4821-A` | `RUN-4821-B` |

When Worker A cleans up, it deletes only resources tagged `RUN-4821-A`. Worker B's data stays untouched.

## 8. Data for Asynchronous and Multi-System Tests

In systems using message queues, webhooks, email, or external services, in-process teardown does not guarantee all side effects have settled.

### 8.1. Messages and Events

A test may emit an order-created event and finish before consumers process it. If cleanup deletes the order immediately, consumers may later receive the delayed event and create orphan records.

Ways to handle this:

- Attach correlation IDs or run IDs to events if supported by contract.
- Wait for completion conditions with explicit timeouts instead of fixed sleeps.
- Confirm consumers processed or rejected the event.
- Clean up dependent records in proper order.
- Isolate queues/topics or use dedicated routing keys when possible.

### 8.2. Email, SMS, and Notifications

Prefer test sinks or mailboxes to capture notifications. Never send to real unauthorized addresses or phone numbers. Notification records should link to the run ID for verification and cleanup.

### 8.3. Payments and External Services

Use sandboxes or provider-approved test modes. When sandbox transactions are created, cleanup may require calling void/refund or compensating APIs. Never assume deleting an internal order cancels the external transaction.

### 8.4. Compensation When Rollback Is Impossible

In distributed systems, an operation cannot always roll back in database terms. Compensating actions may be needed, such as:

- Releasing stock reservations.
- Cancelling test orders.
- Refunding sandbox transactions.
- Revoking test tokens.
- Deleting temporary objects in external services.

Compensating actions can themselves fail or execute asynchronously. Record status and retry under control; never report cleanup succeeded right after firing a request without verifying the outcome.

## 9. Orphan Data and Periodic Cleanup Mechanisms

**Orphan test data** is test data or resources no longer tied to an active test run yet still lingering in the environment. Causes include:

- Tests killed or runner hosts losing connectivity.
- Teardown skipped or never invoked.
- Cleanup API failures.
- Late-arriving async jobs.
- Resources created before setup failed prior to saving their IDs.

### 9.1. Tagging Resources with Metadata

Where systems allow, test resources should carry:

- Owner or test run ID.
- Test case ID or pipeline ID.
- Creation timestamp.
- Retention duration or TTL.
- Cleanup/retention status.

Metadata clarifies who owns the data and when it may be purged.

### 9.2. TTL and Periodic Cleanup

TTL (time to live) sets an expiration window for test resources. A scheduled job can scan expired resources and sweep them per policy.

Before purging:

1. Verify the owning run is no longer active.
2. Confirm resources sit within a test namespace.
3. Confirm no investigation retention flag is set.
4. Check scope and dependency relationships.
5. Log purged counts and cleanup results.

Never delete old records solely based on age. An ongoing defect investigation may need data kept past default TTL; approved production-like datasets may sit outside sweep scope.

### 9.3. Detecting Cleanup Failures

Track:

- Resources created per run.
- Resources cleaned up.
- Cleanup failure count and causes.
- Orphan counts by age and resource type.
- Retained resources and approving owners.

Cleanup is part of test-environment quality. If orphans accumulate steadily, stale data slows tests down, causes collisions, and breeds flakiness.

## 10. Retaining Data for Defect Investigation

Not every piece of data should be purged right after a test ends. When a test exposes a bug, its data can serve as critical evidence for reproduction.

### 10.1. Retention Workflow

When a defect surfaces:

1. Save test run ID, test case ID, version, and configuration.
2. Save requests/responses, trace IDs, logs, and needed data states.
3. Identify which records must be retained for reproduction.
4. Mark resources `RETAINED` or move to an investigation namespace.
5. Record who requested retention, why, and the review deadline.
6. Once investigation finishes, clean up per permissions and workflow.

### 10.2. Avoid Retaining Unnecessary Sensitive Data

Keeping evidence does not mean keeping raw bulk data. You can:

- Mask or strip personal info.
- Keep minimal snapshots sufficient to reproduce.
- Retain IDs and filtered logs rather than complete records.
- Restrict access to the investigation namespace.
- Set retention deadlines and accountable owners.

If retaining sensitive data is unavoidable, comply with organizational data-protection and access-control policies.

## 11. Complete Example: Isolating Data for an Ordering Test

Using a hypothetical store:

- `SKU-100` is `ACTIVE`.
- Price is 100,000 VND.
- Initial stock needed is 5.
- Customer must log in and order 2 units.
- Expected outcome is creating exactly one order with stock reduced to 3.

### 11.1. Per-Run Resource Design

| Resource | Per-Run Value | Owner |
| --- | --- | --- |
| Customer | `C-RUN-4821-A` | `RUN-4821-A` |
| Product | `SKU-RUN-4821-A` | `RUN-4821-A` |
| Request | `REQ-RUN-4821-A-001` | `RUN-4821-A` |
| Order | Returned from response | `RUN-4821-A` |
| Inventory fixture | 5 units | `RUN-4821-A` |

Do not share `SKU-100` if tests mutate stock and multiple runs execute in parallel. Use a dedicated SKU clone or dedicated data namespace.

### 11.2. Execution Steps

1. Generate run ID and test namespace.
2. Create an `ACTIVE` customer inside the namespace.
3. Create an `ACTIVE` product priced at 100,000 VND with stock 5.
4. Verify customer, product, and stock match.
5. Submit order request for two items carrying the run's request ID.
6. Verify success response and save order ID.
7. Query the order; verify quantity 2 and total 200,000 VND.
8. Verify remaining stock is 3.
9. Save evidence and outcome.
10. Unless retention is needed, clean up by the run's owner tag.

### 11.3. Scoped Cleanup Example

~~~python
def cleanup_order_test(run_id, resource_ids):
    owner = f"test:{run_id}"

    for resource in resource_ids:
        current = get_resource(resource.kind, resource.id)
        if current is None:
            continue
        if current.owner_tag != owner:
            raise OwnershipMismatch(resource.id)
        if current.retention_status == "RETAINED":
            continue
        delete_resource(resource.kind, resource.id, owner_tag=owner)

    verify_no_owned_resources(run_id, owner_tag=owner)
~~~

This is pseudocode. Real implementations must handle dependency deletion order, permissions, network errors, and external side effects. If deleting a resource fails, record the error and retry instead of ignoring it and claiming cleanup succeeded.

### 11.4. Outcomes to Record

| Item | Example Value |
| --- | --- |
| Run ID | `RUN-4821-A` |
| Setup | `PASS` |
| Test execution | `PASS` |
| Evidence | Order ID, request ID, before/after stock |
| Cleanup | `PASS` |
| Remaining resources | 0 owned resources, excluding policy-governed logs |

If the test fails and needs investigation, mark the order and product fixture `RETAINED`, log the reason and requester; cleanup jobs must not delete them before expiration.

## 12. Handling Failure Scenarios in Setup and Cleanup

| Scenario | Proper Handling |
| --- | --- |
| Setup creates customer yet product creation fails | Save customer ID immediately upon creation; clean up partial creations; report setup failure/`BLOCKED`. |
| Test fails at an assertion | Save evidence first; clean up or retain per defect workflow. |
| Cleanup times out | Record unverified state, perform controlled retries, and retain ID list. |
| Runner terminates abruptly | Rely on owner/run metadata and TTL for periodic jobs to detect orphans. |
| Resource already deleted prior to cleanup | Idempotent cleanup logs non-existence and completes safely. |
| Resource exists but belongs to another run | Halt cleanup and report ownership mismatch; do not delete. |
| Events arrive after cleanup | Use correlation IDs, await completion or run compensating cleanup; watch for late orphans. |
| Need to keep defect data | Mark retained, restrict access, and set review deadline. |
| Shared data mutated by a test | Restore from controlled fixtures or switch to isolated data; assess impacted tests. |

## 13. Common Anti-Patterns When Managing Test Data

| Anti-Pattern | Consequence | Improvement |
| --- | --- | --- |
| All tests share one account and dataset | Contention, order dependence, flaky outcomes. | Use read-only fixtures or per-test/per-run data. |
| Hardcoded IDs in parallel tests | Key collisions or data overwrites. | Generate unique IDs and record for traceability. |
| No teardown | Data piles up, causing slowness and collisions. | Design cleanup alongside setup. |
| Broad-condition cleanup deletes | May wipe another test's or user's data. | Verify owner/run ID and scope before deletion. |
| Assuming rollback undoes all side effects | External services retain mutated data. | Use compensation and verify state in each system. |
| Cleanup fails yet test reports `PASS` | Orphans pile up and mask bugs. | Report cleanup status separately, save IDs, and retry. |
| Cleaning up before capturing evidence | Defect cannot be reproduced. | Capture evidence prior to cleanup or retention. |
| Overly short TTL | Deletes data under active investigation. | Support retained flag and renewal permissions. |
| Tests mutate seed data directly | Subsequent tests run on corrupted baseline state. | Keep seeds read-only or clone per run. |
| Skipping setup verification | Tests fail from bad data yet blame product logic. | Verify preconditions before executing. |

## 14. Checklist for Designing Data Isolation and Cleanup

### Before Execution

- [ ] Distinguished which data is reference, shared fixture, or dedicated data.
- [ ] Selected isolation scope fitting the test level.
- [ ] Resources carry run IDs/owner tags or sufficiently unique identifiers.
- [ ] Setup creates data repeatably.
- [ ] Preconditions are verified.
- [ ] No real secrets or personal data used outside permitted scope.

### During Execution

- [ ] Test mutates only data within its scope.
- [ ] IDs and links of generated resources are saved.
- [ ] Parallel tests share no mutable write resources without synchronization.
- [ ] Evidence is captured before cleaning investigation-needed data.

### After Execution

- [ ] Cleanup is scoped and verifies ownership before deleting.
- [ ] Cleanup runs even when tests fail or raise exceptions.
- [ ] Cleanup can run repeatedly safely.
- [ ] External side effects have compensation or dedicated handling.
- [ ] Cleanup outcome is logged independently of test outcome.
- [ ] Retained data has rationale, accountable owner, and expiration.
- [ ] Mechanisms exist to detect and sweep orphan test data.

## 15. Practice Exercises

### Exercise 1 — Detecting Data-Dependent Tests

`TC-01` places an order and lowers stock from 5 to 3. `TC-02` always expects starting stock of 5. `TC-02` fails only when executed after `TC-01`. Explain the cause and propose a fix.

**Self-check hint:** `TC-02` relies on shared data mutated by `TC-01`. Create isolated inventory for `TC-02` or reset fixtures under control before each run; never depend on test order.

### Exercise 2 — Choosing an Isolation Strategy

Two workers concurrently run tests creating customers and orders. Choose how to prevent duplicate emails and order codes.

**Self-check hint:** Generate emails, request IDs, and namespaces per run/worker; attach owner tags; save generated IDs. Use separate tenants/schemas if supported. Cleanup deletes only resources owned by the respective owner.

### Exercise 3 — Is a Transaction Enough?

An order test opens a transaction in Order Service's database while emitting an event to a message broker. After rollback, the consumer still receives the event. Why?

**Self-check hint:** The transaction covers only its local database scope; the message broker is an external side effect outside the transaction. Use a transactional outbox or dedicated event isolation/cleanup, correlation IDs, and verify consumers processed or discarded the event.

### Exercise 4 — Designing Safe Cleanup

One run creates 10 orders and 2 are retained for defect investigation. List conditions cleanup must check.

**Self-check hint:** Verify run ID and owner; target only the run's resources; skip the 2 `RETAINED` orders; check dependency relations; save evidence and logs; clean the remaining 8 orders; verify outcome; record who requested retention and deadline for the 2 orders.

### Exercise 5 — Handling Orphans

A runner shuts down before teardown. A day later, a cleanup job discovers data bearing an old run ID. Should the job delete it immediately?

**Self-check hint:** Do not delete based solely on age. Verify the run is no longer active, owner belongs to a test namespace, resources are not marked retained, TTL has expired, and cleanup scope is safe. Log results and preserve if an active investigation request exists.

## Key Takeaways

Every test must know which data belongs to it, which state must exist beforehand, and which resources must be handled afterward. Design setup and cleanup together, attach IDs/owners to data, isolate write tests, verify preconditions, and save evidence before purging.

Cleanup is an integral part of the testing lifecycle, not an optional afterthought. When cleanup is scoped, repeatable, respectful of retained data, and backed by orphan sweeps, suites run more reliably, execute safely in parallel, and keep test environments maintainable.
