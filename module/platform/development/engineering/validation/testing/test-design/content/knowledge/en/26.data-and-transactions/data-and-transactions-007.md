# Defining Data Isolation Conditions Between Tests

In **VALIDATION_TESTING_TEST_DESIGN**, a test case must produce deterministic inputs, verify expected outcomes, and be independently rerunnable. When multiple tests share a database, account, tenant, cache, or queue without controlling data lifecycles, one test's outcome can alter another's. As a result, a test may pass in isolation yet fail in a suite run, or depend on execution order.

**Test data isolation** ensures every test starts in a controlled initial data state and suffers no unintended interference from other tests. Good isolation keeps tests independent, parallel-safe, reproducible, and easy to investigate on failure.

Isolation boundaries extend beyond the database. A test can leave state behind in caches, files, message queues, object storage, sandbox accounts, mock servers, or in-process static variables. Designers must inventory all shared resources, assign dedicated scopes per test, and ensure cleanup runs even when tests fail.

After this lesson, learners will be able to:

- Distinguish test-level data isolation from database transaction isolation levels.
- Identify data sources and resources capable of causing cross-test contamination.
- Select isolation strategies using rollbacks, cleanup, dedicated schemas/databases, or dedicated namespaces.
- Design fixtures, factories, and minimal data per test.
- Make tests order-independent and parallel-safe.
- Handle caches, queues, files, async tasks, and external resources.
- Detect leftover data, interdependent tests, and incomplete cleanup.
- Verify isolation via repeated runs, randomized order, and parallel execution.
- Maintain traceability from requirements to fixtures, tests, and evidence.

## 1. What Is Data Isolation Between Tests?

One test may create customers, orders, and payments. If it fails to delete data or use a separate scope, the next test may observe those records. The second test's outcome then depends on whether the first ran beforehand.

Example:

~~~text
Test A:
    create customer with email = "user@example.test"
    assert customer created

Test B:
    create customer with email = "user@example.test"
    expect customer created
~~~

If Test A does not clean up and `email` has a unique constraint, Test B fails when run after A. Yet when Test B runs alone, it passes.

Test isolation requires each test to start from a clear initial state unaffected by data created by other tests.

### Properties of an Isolated Test

- **Independent:** outcome does not depend on which test ran previously.
- **Reproducible:** identical inputs and config produce explainable, repeatable outcomes.
- **Parallel-safe:** concurrent tests do not overwrite or misread each other's data.
- **Cleanable:** created resources can be reclaimed after the test.
- **Scoped clearly:** clear ownership of which data and resources belong to the test.

Not every test needs a dedicated database. Isolation levels should match risk, cost, and resource type.

### Test Data Isolation vs. Transaction Isolation

These two concepts are related but solve different problems:

| Concept | Goal |
|---|---|
| Test data isolation | Prevent one test's data or resources from affecting another test |
| Transaction isolation | Define how concurrent transactions observe each other's changes |

High database transaction isolation levels do not clean up committed test data on their own. Conversely, running each test in a separate schema can still test transaction behavior incorrectly if application transactions are poorly designed.

## 2. Identifying Sources of Cross-Contamination

Before choosing an isolation strategy, list everywhere tests read or write. Looking solely at the database is rarely enough.

### Database and Relational Data

Risks:

- Records lingering from prior tests.
- Unique key collisions.
- Foreign keys causing cleanup failures.
- Tests mutating shared fixture records.
- Sequences or auto-increment counters shifting ID-dependent assertions.
- Transactions committing outside the test-wrapping transaction.
- Parallel tests updating the same row.

### Cache and In-Process State

Risks:

- Shared cache keys across tests.
- Static fields or singletons retaining stale data.
- ORM identity maps returning cached entities.
- Sessions or security contexts not reset.
- Feature flags or configs modified by other tests.

### Message Queues and Background Jobs

Risks:

- Leftover messages from prior tests in queues.
- Consumers processing messages after a test ends.
- Residual items in retry or dead-letter queues.
- Background jobs reading resources deleted by another test.
- Tests consuming another test's events.

### Files and Object Storage

Risks:

- Two tests using the same filename.
- Temporary files not deleted.
- Shared buckets or prefixes.
- One test overwriting a file another test is reading.
- Signed URLs or metadata outliving tests.

### External Services

Risks:

- Shared sandbox accounts or customer IDs.
- Payment gateways persisting state across runs.
- Late-arriving webhooks.
- Shared rate limits.
- Real emails or notifications triggered from multiple tests.
- Cloud or staging resources left unclaimed.

### Time, Randomness, and Configuration

Risks:

- Tests relying on current wall-clock time.
- Randomly generated data colliding.
- Differing timezones or locales across workers.
- Environment variables mutated per test.
- Mock clocks not reset.

### Resource Inventory Table

| Resource | Potentially Shared State | Common Isolation Approach |
|---|---|---|
| Database | Records, keys, transactions | Rollback, cleanup, dedicated schema or database |
| Cache | Key/value entries and sessions | Dedicated prefix, namespace, or per-test clear |
| Queue | Messages, retries, consumer offsets | Dedicated queue/topic, correlation ID, and drain |
| File store | Files, folders, object keys | Dedicated directory or prefix |
| External sandbox | Accounts, transactions, rate limits | Dedicated fixtures, idempotency keys, and cleanup |
| Process state | Static fields, singletons, clock | Reset fixtures or dedicated processes |
| Config | Feature flags, tenant context | Test-scoped configuration |

## 3. Selecting a Database Isolation Strategy

No single strategy fits every suite. Choose based on test type, rollback capability, speed, and parallelism.

### Transaction Rollback Per Test

Each test runs inside a dedicated transaction, rolling back when finished to discard changes.

~~~text
beforeEach:
    begin transaction
    seed fixture

test:
    execute application action
    assert results

afterEach:
    rollback transaction
~~~

Advantages:

- Fast on databases supporting transactions.
- Avoids deleting individual records afterward.
- Keeps fixtures and operations in the same transaction.

Limitations:

- Rolls back only changes within that transaction.
- If the app opens separate connections or transactions, changes escape the test transaction.
- Messages, emails, files, or external calls do not auto-roll back.
- Some DDL statements or storage mechanisms have different transaction semantics.
- Async tasks may execute after the test transaction has rolled back.

Thus, rollback works only when tests and code under test truly share the required transaction boundary.

### Post-Test Cleanup

Tests create data and delete it by owned IDs or namespaces:

~~~text
beforeEach:
    testScope = createUniqueScope()
    seed data under testScope

afterEach:
    delete resources under testScope
~~~

Advantages:

- Works when the application commits its own transactions.
- Can clean up multiple resource types post-test.
- Easy to apply to API or integration tests.

Limitations:

- Cleanup itself can fail.
- Deletion order must respect foreign keys.
- Cascade deletes may erase unrelated data if scopes are loose.
- Other tests might read data before cleanup runs.

Cleanup must delete strictly resources owned by the test, avoiding broad wipe commands on shared databases.

### Dedicated Schema Per Test or Worker

Each test or worker runs inside an isolated schema:

~~~text
test_run_abc.test_customer
test_run_xyz.test_customer
~~~

Advantages:

- Clean separation of relational data.
- Easy parallelization when databases support multiple schemas.
- Entire schema can be dropped post-run.

Limitations:

- Schema creation and migration overhead.
- More complex connection configuration.
- Some databases impose schema limits or differing semantics.
- Auxiliary services may be unaware of custom schemas.

### Dedicated Database Per Test or Worker

A separate database provides stronger isolation than schemas in some environments—using temporary, containerized, or per-run databases.

Advantages:

- Minimizes data collisions.
- Easy reset to a clean baseline.
- Valuable for migration and integration tests.

Limitations:

- Slower startup and higher resource cost.
- Requires managing migrations and seeding.
- Does not isolate queues, caches, or external services automatically.

### Dedicated Namespace or Tenant

If the system supports tenants, workspaces, or projects, provision a test-specific scope:

~~~text
tenantId = "test-run-42-case-07"
~~~

All queries and fixtures bind to that tenant. Namespaces must be uniquely generated and enforced across all read/write paths. Merely prefixing IDs without ensuring queries filter by prefix or tenant provides no real isolation.

### Strategy Comparison

| Strategy | Speed | Isolation | Main Limitations |
|---|---|---|---|
| Transaction rollback | Usually fast | Good within same transaction | Misses external connections/side effects |
| Scoped cleanup | Moderate | Depends on scope tightness | Requires reliable cleanup |
| Dedicated schema | Moderate | High at schema level | Migration and config overhead |
| Dedicated database | Usually costlier | High at database level | Resource and startup time |
| Dedicated tenant/namespace | System-dependent | Good if all queries enforce scope | Can leak if any query omits filtering |

## 4. Designing Fixtures and Minimal Data

A fixture is the pre-test state or prepared data. Good fixtures are explicit, small, and contain only what the test needs.

### Creating Purposeful Data

For example, an order cancellation test needs only:

- One valid customer.
- One order belonging to that customer.
- An order status allowing cancellation.
- Mandatory relationships required by the API.

Do not generate hundreds of records or unrelated data. Oversized fixtures slow tests and obscure failure causes.

### Using Factories or Builders

Factories generate objects with valid defaults; builders let tests override specific fields:

~~~text
customer = CustomerFactory.create(
    tenantId = testTenant,
    status = ACTIVE
)

order = OrderBuilder()
    .forCustomer(customer)
    .withStatus(PENDING)
    .withTotal(195000)
    .build()
~~~

Default values must obey domain rules without hiding critical test conditions. When a test requires a specific state, explicitly state which fields are overridden.

### Avoiding Shared Mutable Fixtures

Global fixtures or singletons can be mutated by one test and leak into the next. Prefer fresh instances per test. If immutable fixtures are shared for performance, ensure no mutation paths or mutable nested data exist.

### Minimal Data with Sufficient Relationships

A cross-tenant access test needs at least two tenants with resources in each. An ownership authorization test needs two users with distinct ownership links. Data must suffice to distinguish allowed vs. denied behavior.

### Avoiding Auto-Increment ID Assumptions

Never assume the first record always has `ID = 1`. IDs shift due to other tests, non-rollback sequences, or seed data. Use IDs returned by factories or unique test-generated identifiers.

## 5. Unique Data and Namespaces for Tests

When multiple tests share infrastructure, each test needs distinct resource identifiers.

### Generating Scoped IDs

Combine:

- Run ID.
- Worker or shard ID.
- Test case ID.
- Unique suffix.

Example:

~~~text
run = "run-2026-12-10-03"
case = "refund-duplicate"

email = "refund-duplicate+run-2026-12-10-03@example.test"
idempotencyKey = "run-2026-12-10-03-refund-duplicate"
~~~

Identifiers must respect system format limits and exclude sensitive data. For test emails, use reserved test domains or fake addresses incapable of emailing real people.

### Do Not Rely Solely on Timestamps

Timestamps can collide under parallel execution or coarse clock resolution. Combine run IDs, test IDs, or harness-generated UUIDs.

### Prefixes and Cleanup

Every created resource should carry a traceable scope:

~~~text
test-runs/<runId>/<testCaseId>/input.csv
~~~

Cleanup deletes strictly resources matching the exact scope. Avoid broad wildcards like `test-*` that might match another run's resources.

### Uniqueness Alone Does Not Replace Isolation

Distinct IDs reduce key collisions, yet two tests can still mutate a shared setting, share a cache key, or read the same account. Audit all shared data and side effects.

## 6. Order Independence and Parallel Execution

An independent test must produce the same result whether run before or after other tests, within a defined environment and seed.

### Test Order Dependency

Symptoms:

- Test passes alone but fails in the suite.
- Running the suite twice yields different outcomes.
- Fails only when a specific prior test runs.
- Test relies on data created by another test.
- Test passes only in a fixed execution order.

Common causes:

- Uncleaned data.
- Unreset caches or static state.
- Shared IDs or accounts.
- Test toggling feature flags.
- Consumers processing delayed messages.
- Tests depending on sequences or wall-clock time.

### Parallel Execution

When running concurrently, tests can:

- Write to the same record.
- Delete data another test is reading.
- Share the same queue or file key.
- Contend on rate limits.
- Concurrently update caches or configs.

To stay safe:

- Assign dedicated namespaces per test or worker.
- Never share mutable fixtures.
- Avoid global wipes.
- Attach correlation IDs to messages and logs.
- Isolate external resources or throttle concurrency.
- Ensure background tasks from Test A cannot affect Test B.

### When Tests Intentionally Share Data

Some tests verify interactions between multiple users or transactions on one resource. Sharing data inside a single such test is necessary, yet must stay confined to that test's fixture scope.

For example, two transactions updating one account to test optimistic locking share that single record inside the test case, while other test cases still use separate accounts and namespaces.

### Never Fix Dependent Tests by Serializing the Whole Suite

Running serially hides cross-contamination and slows down suites. Restrict concurrency only when a resource genuinely cannot be isolated or when testing a specific concurrency behavior. Always diagnose and fix the underlying dependency.

## 7. Isolating Caches, Sessions, and Process State

A clean database does not ensure a clean test if caches or in-process state hold stale data.

### Caches

Strategies:

- Use dedicated cache namespaces or key prefixes.
- Evict only keys created by the test.
- Disable caching in tests only when caching is not under test.
- Verify cache invalidation separately when required.
- Never flush a shared cache while other tests are running.

### Sessions and Security Contexts

Each test should establish its own session or principal. Afterward:

- Log out or invalidate sessions as needed.
- Reset the security context.
- Clear temporary tokens and credentials.
- Avoid sharing broad-privilege tokens across tests checking authorization.

### Static State and Singletons

Static collections, singleton services, or registries can carry state across tests. Options:

- Instantiate fresh instances.
- Reset via explicit test APIs.
- Use separate processes for tests needing strong isolation.
- Avoid mutable global state in test designs.

Do not use reflection to arbitrarily wipe internal fields if a supported boundary reset exists.

### Clocks, Randomness, and Locales

Inject clocks or RNGs so tests control:

- Current time.
- Expiration boundaries.
- Data seeds.
- Timezone and locale.

Restore default configs afterward or use test-scoped instances. A test mutating process-wide timezone affects parallel tests.

## 8. Isolating Message Queues and Asynchronous Tasks

Messages can be processed after a test finishes. Uncontrolled stale messages can corrupt data or interfere with new tests.

### Dedicated Queues or Topics

If supported by the environment, provision queues/topics per run or test to separate messages and consumer offsets.

### Correlation IDs

When sharing a queue, tag messages with correlation IDs or test scopes. Consumers and assertions handle only messages belonging to the active test.

Do not filter solely on the test assertion side if real consumers still pick up another test's messages and mutate shared data.

### Waiting on Processing Conditions

~~~text
wait until:
    message with correlationId = currentTestId is processed

assert:
    resulting state matches expectation
~~~

Apply timeouts and capture observed state on timeout. Avoid fixed sleeps assuming the consumer finished.

### Draining Queues and Cleaning Jobs

- Cancel or await jobs spawned by the test.
- Clean retry and dead-letter records within the test scope.
- Verify consumers have no remaining work touching cleaned resources.
- Never purge a shared queue while other tests may be using it.

### Testing Retries and Duplicates

To test duplicate handling, send multiple controlled messages inside one test case against controlled resources. Never let a leftover message from a prior test leak into the next and masquerade as a retry.

## 9. Isolating Files, Object Storage, and External Services

External resources require the same lifecycle management as databases.

### Files and Object Storage

Use dedicated directories or prefixes:

~~~text
test-runs/<runId>/<testCaseId>/input.csv
~~~

Tests should:

- Create files inside their own scope.
- Verify contents and required metadata.
- Delete strictly their own prefix post-test.
- Clean temporary files on processing failures.
- Never use fixed filenames prone to overwrites.

### External Services

For payment sandboxes, email gateways, or third-party APIs:

- Use separate sandbox accounts or merchants where possible.
- Attach unique idempotency keys and correlation IDs.
- Use fake servers or contract tests where live provider calls are unnecessary.
- Throttle requests and avoid sending notifications to real people.
- Reclaim sandbox resources or test transactions as supported.

Never assume external service calls roll back with a database transaction.

### Late-Arriving Webhooks

A webhook may arrive after cleanup ran. Safeguards:

- Use test-specific endpoints or secrets if supported.
- Check correlation IDs.
- Await or cancel subscriptions per harness.
- Ignore callbacks belonging to other runs.
- Ensure old callbacks cannot mutate new resources reusing IDs.

## 10. Safe and Reliable Cleanup

Cleanup is part of test design, not an afterthought. It must execute on pass, fail, or timeout whenever the environment remains reachable.

### Cleaning Up by Tracked Ownership

Register resources at creation time:

~~~text
scope = TestResourceScope()

customer = createCustomer(...)
scope.register(customer)

file = uploadFile(...)
scope.register(file)

afterEach:
    scope.cleanup()
~~~

A registry tracks exactly what the test created and minimizes accidental deletion of unrelated resources.

### Dependency-Ordered Cleanup

Example order:

1. Stop jobs or consumers belonging to the test.
2. Delete messages or temporary subscriptions.
3. Delete child records.
4. Delete parent records.
5. Delete files or objects.
6. Delete the namespace or tenant if created.

Exact order depends on foreign keys and architecture. Files may need deletion before or after records depending on reference rules.

### Cleanup Must Be Idempotent

Calling cleanup multiple times must not break:

- Deleting already-deleted resources raises no unhandled error.
- Cancelling already-finished jobs remains safe.
- Prefix deletion affects no other scope.
- Cleanup continues through remaining steps if an earlier step fails.

### Reporting Cleanup Failures

Never swallow all teardown exceptions. If cleanup fails:

- Log exact leftover resources.
- Record run ID and test ID.
- Flag the environment as potentially contaminated.
- Block reusing dirty fixtures or namespaces if needed.
- Provide controlled manual cleanup commands for maintainers.

A passing test whose cleanup failed can still render subsequent suites unreliable.

## 11. Verifying Your Isolation Strategy

Do not assume cleanup or rollbacks work. Build tests or harness checks proving data never leaks between tests.

### Running Alone vs. in Suite

Pick key tests and:

1. Run alone on a clean state.
2. Run after tests creating similar data.
3. Run before and after other tests.
4. Compare outcomes and data state.

If outcomes diverge, inspect fixtures, cleanup, caches, or background tasks.

### Reordering Execution

Run suites in varying orders or randomized order. Save the ordering seed so discovered dependencies can be reproduced.

### Parallel Execution

Run the same test across multiple workers or run tests touching similar data simultaneously. Check for:

- Unexpected unique constraint conflicts.
- Accidental overwrites or deletions.
- Misrouted messages.
- Overwritten files.
- Cross-scope resource access.

### Residual Data Checks

After a run, inspect harness-owned namespaces:

- Any unexpected leftover records?
- Any pending jobs or messages?
- Any temporary files or objects?
- Any unclosed tenants or test accounts?

Never run global residual wipes on environments hosting non-test data.

### Harness Self-Tests

Maintain dedicated tests verifying:

- Factories generate unique IDs.
- Cleanup deletes strictly within scope.
- Test transactions roll back properly.
- Queues partition cleanly.
- Fixtures reset process state.

These test the test infrastructure itself, catching bugs inside the isolation mechanism.

## 12. Practical Example: Two Tests Creating Similar Customer Data

Suppose a customer registration API requires unique emails.

### Cross-Contamination Pattern

~~~text
beforeAll:
    sharedEmail = "customer@example.test"

test A:
    register(sharedEmail)
    assert success

test B:
    register(sharedEmail)
    assert success
~~~

Tests A and B share one email. B's result depends on whether A already ran.

### Test-Scoped Isolation

~~~text
beforeEach:
    testId = uniqueTestId()
    email = "customer+" + testId + "@example.test"

test:
    register(email)
    assert response success
    saved = readCustomerFromFreshContext(email)
    assert saved exists

afterEach:
    deleteCustomerByTestScope(testId)
~~~

Expected:

- Each test uses its own email.
- Re-reading via a fresh context verifies persistence.
- Cleanup deletes only customers within the test scope.
- Running A and B in any order yields identical results.

To test duplicate email rejection, send two requests with the same email inside a single test case. Never share emails across independent tests.

## 13. Practical Example: Transaction Rollback and Background Tasks

Suppose a test creates an order, stores an outbox event, and an async publisher sends messages.

### Problem

A test opens a transaction, creates an order and outbox record, then rolls back. However, if the publisher reads from another source or the test emits an event pre-commit, consumers can still process it and trigger side effects.

### Isolation Conditions

- Publisher reads only committed outbox records.
- Rollback tests never emit successful events.
- Any deliberately emitted test message carries a dedicated correlation ID.
- Consumers update strictly data within the test scope.
- Cleanup awaits or cancels jobs before deleting related resources.

### Rollback Test

1. Start transaction.
2. Create order and outbox record.
3. Inject failure pre-commit.
4. Roll back.
5. Read via a fresh context and confirm order/outbox do not exist.
6. Confirm publisher sent no event for that correlation ID.
7. Confirm zero consumer side effects.

### Commit Test

1. Create order and outbox record.
2. Commit.
3. Wait for publisher to process the test's message.
4. Verify consumer produced the expected outcome.
5. Clean up messages/jobs and in-scope data.

Commit and rollback tests should have distinct scopes so neither reads the other's events.

## 14. Common Mistakes

| Mistake | Consequence | Improvement |
|---|---|---|
| Sharing mutable fixtures | Later tests receive mutated state | Create fresh fixtures or share strictly immutable data |
| Rolling back only the test transaction | Changes from separate connections persist | Inspect the app's actual transaction boundaries |
| Truncating whole tables post-test | Deletes data of other running tests | Clean up by owned IDs or namespaces |
| Using hardcoded IDs | Key collisions and order dependence | Generate unique IDs per run/test |
| Prefixing only one field | Other queries still read shared data | Ensure all query paths enforce scope |
| Ignoring queues and background tasks | Delayed messages contaminate next test | Correlation IDs, dedicated queues, and job cleanup |
| Using sleep to wait for consumers | Flaky and slow | Wait on bounded observable conditions |
| Running cleanup only on pass | Leftover data after failures | Use teardown/finally blocks and resource registries |
| Swallowing cleanup errors | Next suite runs on dirty environment | Report errors and flag contaminated scopes |
| Assuming external services roll back | Transactions or emails persist | Fakes, dedicated sandboxes, and compensation |
| Running suites only serially | Masks races and conflicts | Verify with randomized order and parallel runs |
| Using uncontrolled production data | Data leaks and poor reproducibility | Synthetic or sanitized data |

## 15. Isolation Condition Design Templates

### Isolation Specification Template

| Field | Content |
|---|---|
| Isolation ID | Isolation strategy identifier |
| Test scope | Test, worker, run, or suite |
| Resources | Database, cache, queue, file, external service |
| Initial state | Pre-test state |
| Provisioning | How data and namespaces are created |
| Isolation mechanism | Rollback, cleanup, schema, database, or tenant |
| Parallel policy | How concurrent execution is handled |
| Async policy | Correlation, waiting, draining, or cancelling |
| Cleanup | Owned resources and teardown order |
| Failure handling | Action when cleanup or reset fails |
| Evidence | Checks confirming zero out-of-scope residual data |

### Test Case Template

~~~text
Test ID:
Requirement / Risk ID:
Isolation ID:
Test scope:

Shared resources:
- Database:
- Cache:
- Queue:
- File/object:
- External service:
- Process/config:

Initial state:
Provisioning:
- Test/run ID:
- Fixture factory:
- Unique namespace:

Isolation mechanism:
- Transaction:
- Schema/database/tenant:
- Queue/cache/file scope:

Action:
Expected result:
State assertions:
Interaction/side-effect assertions:

Cleanup:
- Resources owned:
- Cleanup order:
- Failure handling:

Isolation verification:
- Run alone:
- Reordered:
- Parallel:
- Residual resource check:
~~~

### Example Traceability Matrix

| Requirement / Risk | Test ID | Isolation Mechanism | Evidence |
|---|---|---|---|
| RULE-CUSTOMER-01: Unique email | TC-ISO-CUSTOMER-01 | Dedicated email and customer scope | Re-read via fresh context; cleanup by test ID |
| INV-TRANSFER-01: No changes left on rollback | TC-ISO-TRANSFER-01 | Dedicated transaction | Balances read via fresh context unchanged |
| RULE-OUTBOX-01: No uncommitted events emitted | TC-ISO-OUTBOX-01 | Correlation ID and transaction | Zero messages or side effects |
| RULE-FILE-01: Test files do not overwrite each other | TC-ISO-FILE-01 | Dedicated prefix per test | Scoped content and object keys |
| RULE-PARALLEL-01: Parallel-independent tests | TC-ISO-PARALLEL-01 | Per-worker namespace | Zero conflicts or cross-reads |

These IDs are illustrative examples. Use managed requirement, risk, and test IDs in real projects.

## 16. Process for Defining Data Isolation Conditions

1. **Inventory resources:** list every database, cache, queue, file, session, and external service used by tests.
2. **Assign ownership:** document which test creates, reads, modifies, and deletes each resource.
3. **Select scope:** test, worker, run, tenant, schema, or database depending on risk.
4. **Build fixtures:** use factories/builders with minimal data and unique IDs.
5. **Pick mechanisms:** rollback, cleanup, namespaces, or dedicated resources; document limitations.
6. **Control async work:** correlation IDs, dedicated queues, wait conditions, and job cleanup.
7. **Verify independence:** read back via fresh contexts or appropriate read paths.
8. **Verify cleanup:** ensure resources are reclaimed even when tests fail.
9. **Test ordering and parallelism:** run alone, reordered, repeated, and in parallel.
10. **Traceability:** link Isolation ID, Requirement ID, Risk ID, Test ID, and evidence.

## 17. Pre-Completion Checklist

- [ ] Test initial state is clearly defined.
- [ ] All shared resources appear in the inventory.
- [ ] Tests clearly own data and resources they create.
- [ ] Fixtures are freshly created or strictly immutable if shared.
- [ ] IDs and namespaces do not collide across tests or workers.
- [ ] Rollback strategies align with actual transaction boundaries.
- [ ] Cleanup deletes strictly resources within the test scope.
- [ ] Caches, sessions, and process state are reset or namespaced.
- [ ] Queues and background jobs use correlation IDs and drain/cancel workflows.
- [ ] Files and object storage use dedicated prefixes.
- [ ] External services use fakes or controlled sandboxes.
- [ ] Tests are independent of execution order.
- [ ] Parallel execution is verified when the suite supports concurrency.
- [ ] Cleanup executes on pass, fail, or timeout.
- [ ] Cleanup failures are reported, never ignored.
- [ ] Residual data and resource checks run post-execution.
- [ ] Requirement, Risk, Isolation, and Test IDs are linked.

## Conclusion

Data isolation between tests starts by identifying all shared resources and the initial state each test requires. Rollbacks, cleanup, dedicated schemas/databases, and dedicated namespaces offer different scopes of protection; no single strategy isolates caches, queues, or external services automatically. When each test clearly owns its data, uses minimal fixtures, controls asynchronous work, and verifies cleanup, test suites become order-independent, safer under parallel runs, and straightforward to reproduce on failure.
