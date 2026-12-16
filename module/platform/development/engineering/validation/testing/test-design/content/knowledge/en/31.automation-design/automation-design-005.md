# Designing Minimal, Independent Fixtures with Clear Cleanup

An automated test may verify functionality accurately today yet turn flaky tomorrow if shared data is modified, tests depend on execution order, or cleanup steps leave behind garbage records. Many failures stem not from assertions but from how data is prepared: overly large fixtures obscure expected outcomes, shared fixtures cause tests to interfere with one another, or data is not cleaned up after a test fails.

Good fixture design must achieve three goals simultaneously:

- **Minimal:** create only the data necessary to trigger the behavior under test.
- **Independent:** tests can run alone, repeatedly, and in parallel without depending on other tests.
- **Clear cleanup:** created resources have an owner, a defined lifetime scope, and a deterministic release mechanism.

Within **VALIDATION_TESTING_TEST_DESIGN**, fixtures are part of test design because they determine inputs, preconditions, and result reproducibility. This lesson presents how to select small yet meaningful data, organize setup/teardown, manage resources outside the database, handle parallel tests, and verify cleanup. Examples use common frameworks; teams should adapt them to their project's architecture, tooling, and policies.

## 1. What Is a Fixture and Why Design It?

A fixture is data, state, or a resource prepared so a test can execute under deterministic conditions. Fixtures can include:
- Database records.
- Users, roles, permissions, and tenants.
- Files or objects in storage.
- Messages in queues.
- Mock servers or stub responses.
- Clocks, timezones, or configurations.
- Cache entries.
- Accounts or resources in external sandboxes.

Fixtures are not just sample data. They also define the context a test uses to prove a rule.

For example, a test checking that a customer cannot read another tenant's order needs at least:
- Two tenants.
- One user in each tenant.
- One order belonging to the target tenant.
- Credentials corresponding to the calling user.
- An expected response per policy.
- A way to verify the order was not modified.

There is no need to create dozens of users, hundreds of orders, and multiple product categories if they do not affect the rule under test.

### 1.1. How Do Fixtures and Test Data Relate?

- **Test data** are the input values or data used in testing.
- **Fixture** is how that data/state is prepared, supplied, and managed.
- **Precondition** describes the state that must exist before the test runs.
- **Cleanup** returns resources created by the test to a defined state after the test finishes.

One test case may use multiple fixtures; one fixture builder may generate multiple sets of test data. It must be clear which fixture belongs to which test so ownership of cleanup is unambiguous.

### 1.2. Fixtures Are Part of the Expected Result

If a test creates an order in `PENDING` status, the expected result should state:
- Which fields the initial order has.
- Which relationships exist.
- Which records do not exist.
- After the operation, which fields are allowed to change.
- Which side effects must not occur.
- Which resources cleanup will delete or release.

Vague fixtures lead to vague expected results. Tests can then pass even if the system creates unintended extra data.

## 2. Three Principles of Fixture Design

### 2.1. Minimal for the Rule Under Test

A fixture should contain the smallest set needed to distinguish right from wrong behavior.

Example testing filtering orders by status:
- One `PAID` order must appear.
- One `PENDING` order must be excluded.
- If tenant scope needs checking, add one `PAID` order from another tenant.
- Full customer, product, and payment histories are unnecessary if the API only queries orders and fixtures can satisfy foreign keys with minimal data.

Minimal does not mean creating only one record. To test boundaries, both valid and invalid records may be needed.

### 2.2. Independence Between Tests

Every test must be able to run:
- Alone.
- After any other test.
- Before any other test.
- Multiple times consecutively.
- In parallel with other tests if supported by the environment.

Do not let outcomes depend on data created by a prior test, test order, auto-increment IDs, or run timing.

### 2.3. Verifiable Cleanup

Cleanup must:
- Know precisely which resources were created by the test.
- Delete or release only resources owned by that test.
- Run even after assertion failures or exceptions.
- Be safe to re-run.
- Be verifiable as completed.
- Never delete shared or out-of-scope data.

Do not treat the test finishing as proof that cleanup succeeded.

## 3. Selecting Minimal Fixtures from Requirements

Start by decomposing the test case, then build the fixture. Avoid pre-building a massive dataset and trying to reuse it for every test.

### 3.1. Identify Behavior and Deciding Conditions

For each test, note:
1. Behavior to verify.
2. Input conditions affecting behavior.
3. Data that must exist.
4. Data that must be absent.
5. Required relationships or permissions.
6. Observation points for expected results.
7. Resources generated during execution.

Example testing order update:
- Behavior: transition order from `DRAFT` to `CONFIRMED`.
- Conditions: user has permission and order is in `DRAFT` status.
- Fixture: one authorized user, one `DRAFT` order belonging to a valid user or tenant.
- Absent data: no `OrderConfirmed` event yet.
- Expected: `CONFIRMED` status and one corresponding event.
- Cleanup: delete test order and event, or roll back transaction per the chosen mechanism.

### 3.2. Create Fixtures That Distinguish Right and Wrong

If a test contains only data meeting a condition, an implementation that ignores the filter can still pass. Add a non-matching control item when it helps expose bugs.

| Rule | Valuable minimal fixture |
|---|---|
| Fetch only PAID orders | One PAID and one PENDING |
| Only owner can read resource | One resource owned by caller and one by someone else |
| Sort by date descending | At least two records with different dates |
| Tie-breaker when dates match | Two records with same date, different IDs |
| Maximum quantity limit | Values below, at, and above the limit |
| Do not create record on validation failure | Initial state has no corresponding record |
| Do not emit event on rollback | Initially empty event sink or filtered by operation ID |

### 3.3. Negative Data and Absent Data

Some rules require proving absence:
- No order for customer.
- No permission.
- No reservation.
- No event.
- No file.
- No cache entry.

Verify the observation scope. For instance, "no event" should check for events carrying the test's correlation ID within the relevant window or partition, rather than just checking that a shared queue happens to be empty.

## 4. Small, Clear, and Readable Fixtures

Fixtures should highlight the test's conditions. Variable names, IDs, and states should describe meaning rather than using obscure random data.

Good examples:
- `userWithoutExportPermission`
- `orderOwnedByAnotherTenant`
- `paidOrderAtBoundary`
- `reservationCreatedByCurrentTest`

Avoid generic names like `data1`, `recordA`, `objectX` without explanation.

### 4.1. Using Stable IDs in Expectations

Fixed IDs can be used in isolated tests, or generated random IDs can be saved into the fixture context. Expected results must come from the created fixture's ID rather than guessing the next sequence value.

Never assume the first order always gets ID 1 or the next ID equals max ID plus one. Other tests, migrations, or database sequences can alter those values.

### 4.2. Creating Only Necessary Relationships

When testing an order belonging to a customer:
- Create the customer.
- Create the order referencing the customer.
- Omit the entire transaction history if it does not affect the rule.

If the database has foreign keys, create data in dependency order. During cleanup, delete in reverse order or rely on verified cascade mechanisms.

### 4.3. Avoid Overly Clever Fixtures

Builders with too many hidden defaults can make tests hard to follow. For example, a builder that silently creates a tenant, user, role, address, payment, and inventory when the test only needs an order.

Prefer fixture APIs that surface what matters:
~~~java
Order order = orderFixture()
    .forTenant(tenantA)
    .withStatus(PENDING)
    .ownedBy(customerA)
    .create();
~~~

Irrelevant defaults can be tucked away, while deciding conditions must appear explicitly in the test.

## 5. Choosing How to Create Fixtures

There are several ways to create data. No single method fits every test type.

| Creation method | Best suited for | Points to watch |
|---|---|---|
| Inline setup | Small tests, little data | Can duplicate code |
| Fixture builder | Objects with many fields or relations | Avoid excessive hidden defaults |
| Factory | Creating many variants of one type | Must control generated data |
| Seed data | Shared versioned baseline datasets | Easily causes coupling and hard cleanup |
| SQL fixture | Integration tests needing exact state | Coupled to schema/database |
| API setup | E2E or testing real flows | Slow setup with side effects |
| Snapshot/restore | Large datasets, isolated environments | Cost and compatibility |
| In-memory fake | Unit/component tests | Does not replace integration evidence |

### 5.1. Inline Setup

Use when data is simple and creating it is an understandable part of the test.

~~~java
@Test
void rejectsOrderWithoutOwnerPermission() {
    Tenant tenant = tenantRepository.save(new Tenant("tenant-a"));
    User owner = userRepository.save(new User("owner", tenant));
    User caller = userRepository.save(new User("caller", tenant));
    Order order = orderRepository.save(new Order(owner, tenant, DRAFT));

    Response response = api.as(caller).get("/orders/" + order.getId());

    assertForbidden(response);
}
~~~

This example shows the necessary objects right inside the test. If multiple tests repeat the same creation steps, move to a builder.

### 5.2. Builder

Builders suit objects with many fields where a test cares about only a few.

~~~java
Order order = orderFixture()
    .withStatus(PAID)
    .withTotal(500)
    .forTenant(tenantA)
    .create();
~~~

Builders should:
- Provide valid defaults.
- Allow overriding key fields.
- Avoid unintended external writes.
- Return handles containing IDs and cleanup metadata.
- Fail clearly when mandatory dependencies are missing.

### 5.3. Factory

Factories help when many variants are needed:
- Users with different roles.
- Orders in various states.
- Files of different types.
- Resources across tenants.

Factories should not generate excessive unrelated data. If creating a whole object graph, document that graph clearly and provide ownership-based deletion.

### 5.4. Seed Data

Seed data suits stable reference data such as catalogs, configurations, or reference tables. Avoid shared seed data across tests if any test can mutate those records.

If seed data is shared:
- Mark it read-only.
- Disallow direct test mutation.
- Version and initialize it clearly.
- Have each test create copies or dedicated records when modifications are needed.

## 6. Distinguishing Shared Fixtures from Per-Test Fixtures

Shared fixtures reduce setup time but raise dependency risks.

| Type | Example | Rule |
|---|---|---|
| Immutable shared fixture | Read-only country catalog | Can be shared if never mutated |
| Per-test fixture | Order updated during test | Created fresh per test |
| Per-class fixture | Expensive server or container startup | Must not hold shared mutable business state |
| Per-suite fixture | Immutable baseline dataset | Versioned and write-isolated |
| External shared resource | Sandbox account | Separate namespace or serialized per policy |

### 6.1. Shared Data Must Be Immutable

If tests can mutate a fixture, it is not truly safe to share. One test updating a shared user's role can cause another test to pass or fail depending on timing.

Separate immutable data from mutable data. For mutable fixtures, create per test or isolate via transactions/snapshots.

### 6.2. Do Not Rely on Test Order

Test B must not assume Test A created a customer. If B needs a customer, B must create its own fixture or receive an explicitly managed setup dependency at the right scope.

If a test checks migrations or seed data, declare that as a suite precondition and verify the version before running.

## 7. Lifecycle-Based Setup and Teardown

Setup prepares state; teardown releases resources after the test. Frameworks commonly provide hooks such as `beforeEach`/`afterEach`, `setUp`/`tearDown`, or fixture scopes.

A general lifecycle:

~~~mermaid
flowchart TD
    A["Start test"] --> B["Create fixture context"]
    B --> C["Register cleanup immediately upon resource creation"]
    C --> D["Execute action"]
    D --> E["Assert response and side effects"]
    E --> F["Run cleanup in finally/teardown"]
    F --> G["Verify resources are released"]
    G --> H["End test"]
~~~

Key point: register cleanup immediately after successfully creating a resource, without waiting until the end of setup. If creating the second resource fails, the first resource must still be cleaned up.

### 7.1. Cleanup in `finally`

~~~java
Resource resource = resourceClient.create();
try {
    Response response = api.get(resource.id());
    assertSuccess(response);
} finally {
    resourceClient.deleteIfExists(resource.id());
}
~~~

Use `finally` or an equivalent mechanism so cleanup runs even if assertions or mid-test operations throw exceptions.

### 7.2. Teardown Must Not Mask the Root Error

If an assertion failed and cleanup also fails, the report must preserve both:
- The primary test failure.
- The cleanup failure and leftover resources.

Do not let a cleanup exception overwrite the root cause of a test failure. Frameworks or helpers should record cleanup failures separately.

### 7.3. Teardown Must Follow Dependency Order

If resource B depends on resource A, cleanup typically deletes B before A. For example:
- Delete order items before orders if cascade is absent.
- Delete orders before customers.
- Cancel jobs before deleting data those jobs might read.
- Revoke links/files before deleting object storage entries.

Encode dependency order in fixture helpers or a cleanup registry.

## 8. Registering Cleanup Immediately Upon Resource Creation

A common mistake is adding cleanup only at the end of setup. If setup fails partway through, previously created resources are left orphaned.

Resource management pattern:

~~~python
class CleanupStack:
    def __init__(self):
        self.actions = []

    def register(self, action):
        self.actions.append(action)

    def run(self):
        errors = []
        for action in reversed(self.actions):
            try:
                action()
            except Exception as error:
                errors.append(error)
        if errors:
            raise CleanupError(errors)
~~~

Usage:
~~~python
cleanup = CleanupStack()
try:
    tenant = create_tenant()
    cleanup.register(lambda: delete_tenant_if_exists(tenant.id))

    user = create_user(tenant.id)
    cleanup.register(lambda: delete_user_if_exists(user.id))

    order = create_order(user.id)
    cleanup.register(lambda: delete_order_if_exists(order.id))

    run_test(order)
finally:
    cleanup.run()
~~~

The registry executes in reverse order: order, user, tenant. In real projects, avoid lambdas capturing mutable loop variables; use `functools.partial` or closures that capture explicit ID values.

### 8.1. Idempotent Cleanup

Cleanup functions should be safe to invoke multiple times without corrupting state:
- Delete if exists.
- Cancel subscription if active.
- Close client if not closed.
- Remove file if present.
- Revoke credential if not yet revoked.

For example, deleting an already deleted resource may return 404. Helpers can treat 404 as already cleaned up if allowed by contract. Do not swallow all errors, as that could hide permission or connection errors.

### 8.2. Bounded-Timeout Cleanup

Cleanup should not wait indefinitely. Set an appropriate deadline for resource release, while ensuring timeouts raise warnings and log resource IDs for follow-up handling. Never mark cleanup as successful simply because the test runner exited.

## 9. Database Cleanup

The database is where fixtures are most frequently created. Choose a strategy based on test type and transaction boundaries.

### 9.1. Transaction Rollback

For tests running inside one controlled transaction, rolling back afterward reverts data.

Appropriate when:
- All operations occur on the same connection/transaction.
- Code under test does not commit independent transactions.
- No other worker or service needs to read committed data.
- The test does not need to verify actual commit behavior.

Inappropriate when:
- APIs execute in another process.
- The test verifies transaction commits.
- Async workers read data from another database connection.
- Side effects occurred in systems outside the transaction.

### 9.2. Deleting by Test Namespace

For integration or E2E tests, each test can use a separate namespace such as `testRunId` or a dedicated test tenant. Cleanup deletes data matching that namespace.

Example:
~~~sql
DELETE FROM order_items
WHERE order_id IN (
  SELECT id FROM orders WHERE test_run_id = :test_run_id
);

DELETE FROM orders
WHERE test_run_id = :test_run_id;
~~~

Check foreign keys, triggers, and deletion order. Avoid overly broad predicates like deleting the entire `orders` table.

### 9.3. Cascade Delete

Cascades can help clean up data graphs, but never assume they are always right:
- Audit tables may disallow cascades.
- Events/outboxes may need preservation.
- Shared relationships may exist.
- Triggers may produce other side effects.
- Soft delete may be used instead of hard delete.

Cleanup tests need to verify child resources and secondary records per policy.

### 9.4. Tagged Test Data

A `test_run_id` or dedicated marker can be added to test-created data. Markers aid cleanup and orphan investigation. Do not add test-only columns to production schemas without justification and approved design; use namespace IDs, metadata, or separate tracking tables in test environments.

## 10. File and Object Storage Cleanup

Files can live outside the database:
- Temporary files on disk.
- Objects in buckets.
- Thumbnails or previews.
- Multipart uploads.
- Presigned URLs.
- Search indexes or metadata caches.

Tests need to record storage keys immediately upon successful upload. Cleanup deletes exact keys and checks that objects are no longer accessible per policy.

### 10.1. Temporary Files

Use a separate temporary directory per test or test run. Do not overwrite shared files. Close file handles before deletion to prevent errors on Windows or operating systems that lock open files.

### 10.2. Object Storage

Each test should have its own prefix, for example:
~~~text
test-runs/<run-id>/<test-id>/uploads/<generated-file-id>
~~~

Do not use a shared prefix where cleanup could delete objects belonging to parallel tests. Check object versions too if bucket versioning is enabled.

### 10.3. Mid-Upload Failures

Simulate failures after initiating a multipart upload but before completing it. Cleanup must abort the multipart upload or rely on test-environment lifecycle rules. Verify no unexpected upload sessions or temporary objects remain.

## 11. Queue, Event, and Background Job Cleanup

Message brokers and workers create asynchronous state, making cleanup more complex than deleting rows.

Tests can:
- Use per-test-run topics/queues.
- Attach correlation IDs or test namespaces to messages.
- Stop consumers before cleanup if needed.
- Wait for job completion or cancel jobs.
- Verify dead-letter queues contain no test messages.
- Delete or expire dedicated subscriptions.
- Ensure messages from other tests are never deleted.

Never purge a shared queue after each test. Doing so can wipe out messages from parallel tests or other environment data.

### 11.1. Cleanup While Jobs Are Running

If a job has started, deleting source records alone can cause workers to error or leave behind orphaned data. Instead:
1. Request cancellation per the API/job contract.
2. Wait for a terminal state or confirm the worker stopped.
3. Clean up secondary resources.
4. Delete source data last.
5. Verify no retries or scheduled tasks remain active.

### 11.2. Published Events

It is not always possible to "delete" events from a broker after consumers receive them. In event-driven tests, the safe approach is isolating topics/subscriptions or filtering by event ID/correlation ID, then cleaning up state created by consumers.

## 12. External Service and Sandbox Cleanup

External services may hold accounts, transactions, webhooks, or resources outside the internal database.

Rules:
- Use only approved sandboxes or endpoints.
- Create resources with test-specific references.
- Record references immediately when returned by the provider.
- Use appropriate cleanup/void/cancel APIs.
- Verify final status via lookup APIs.
- Avoid delete operations if the provider requires retaining audit history.
- Have a fallback plan when the cleanup API itself times out.

### 12.1. Payment Sandboxes

If a test creates a payment intent or authorization:
- Store the provider reference.
- Use a test-scoped idempotency key.
- Void or cancel if uncaptured.
- Refund via sandbox workflow if captured and permitted by the test.
- Verify ledger and provider state.
- Never treat a timeout response as proof that a transaction does not exist.

### 12.2. Email, SMS, and Notifications

Never send to real addresses or phone numbers in tests. Use sinks, sandboxes, or fake providers. Cleanup can delete messages in test inboxes or reset fixtures, but externally delivered notifications cannot be recalled.

### 12.3. External Accounts and Quotas

Tests can consume sandbox quotas. Document limits, account owners, and reset procedures. If a provider does not support deleting resources, use TTL-tagged namespaces or dedicated test-suite accounts.

## 13. Test Independence and Isolation

Test isolation means one test does not alter the outcome of another test outside controlled shared dependencies.

### 13.1. Common Sources of Coupling

- Shared database records.
- Static/global state.
- Singleton caches.
- System clock.
- Random seeds.
- Modified environment variables.
- Fixed ports.
- Fixed file paths.
- Shared queues/topics.
- Shared sandbox accounts.
- Shared rate limits or quotas.
- Order-dependent or prior-test state dependencies.

### 13.2. Namespace Isolation

Create unique namespaces per test run and test case for:
- Tenants or owners.
- Object storage prefixes.
- Queues/topics.
- Cache keys.
- File paths.
- External references.
- Correlation IDs.

Namespaces help locate and clean up resources. They do not replace authorization; tests still must verify real permission scoping.

### 13.3. Transaction or Container Isolation

Options include:
- Transaction rollback for repository tests.
- Dedicated database/schema/container per suite.
- Dedicated container per dependency.
- In-memory fakes for unit tests.
- Dedicated sandbox accounts for integration tests.

Choose an isolation level matching the behavior under test. If a test must prove commits, it cannot rely solely on transaction rollback on the same connection.

### 13.4. Tests Must Not Depend on Execution Order

A test running after another test must receive the exact same input conditions as when run alone. If a test needs state produced by a workflow, execute that workflow inside the test itself or use a versioned, explicitly managed setup fixture.

## 14. Parallel Tests and Avoiding Data Collisions

When running in parallel, two tests can:
- Use the same unique username or email.
- Update the same record.
- Delete each other's fixtures.
- Use the same file path or queue.
- Exceed shared rate limits.
- Call a sandbox with the same idempotency key.

### 14.1. Use Unique Identifying Data

Each test generates unique values within its namespace. Avoid bare timestamps as IDs since resolution may collide when multiple workers run simultaneously. Combine UUIDs or `testRunId` with test case IDs.

### 14.2. Never Share Mutable Fixtures in Parallel

Immutable fixtures can be shared. Mutable fixtures must be created separately, copied, or protected with intentional synchronization. Locks should only be used when a resource genuinely cannot be isolated; locks reduce concurrency and risk deadlocks.

### 14.3. Cleanup Must Delete Only the Test's Own Data

Cleanup must filter by resource IDs or namespaces owned by the test. Never delete with broad conditions like "all records with status TEST" if multiple suites can run concurrently.

### 14.4. Checking for Cleanup Races

A test may finish while a background worker is still using its fixture. Premature cleanup causes hard-to-reproduce errors. Wait for terminal job status, cancel workers, or use leases/ownership to know whether resources are still in use.

## 15. Determinism: Time, Randomness, and Ordering

Independent fixtures can still be flaky if they depend on real wall-clock time or uncontrolled random data.

### 15.1. Clock Control

Use fake clocks or clock injection to test:
- Token expiration.
- Retention periods.
- Start/end dates.
- Retry backoff.
- Scheduled jobs.
- Timezone boundaries and daylight saving time.

Avoid waiting real minutes to test expiry. Set timestamps via a test clock and advance time deterministically.

### 15.2. Random Seeds

If tests use random data:
- Record the seed when tests fail.
- Support re-running with that seed.
- Ensure generated data still obeys constraints.
- Avoid using randomness to create deciding conditions without verifying expectations.

For property-based tests, seeds and shrinking outputs are vital evidence for reproducing failures.

### 15.3. Query Ordering

Never assume databases return rows in insertion order. When order matters, queries need `ORDER BY` and fixtures need explicit expected ordering.

### 15.4. Locale and Timezone

Set locale/timezone explicitly in tests when they affect parsing, formatting, or sorting. Do not rely on developer machine or CI runner defaults.

## 16. Fixtures Across Test Levels

Each level has distinct setup and cleanup needs.

| Level | Appropriate fixtures | Cleanup |
|---|---|---|
| Unit | Small objects, fakes, fake clocks | Reset object/state |
| Component | Local DB or fake repository, dependency stubs | Rollback or delete namespace |
| Integration | Test database, broker, storage | Delete resources, reset container or schema |
| API | Principal, resource, request fixtures | Delete data and revoke credentials |
| E2E | User flows, browser, sandbox | Close session, cancel jobs, clean resources |
| Performance | Dataset of defined scale | Restore snapshot or delete dedicated dataset |

Do not spin up heavy E2E fixtures for a pure logic rule. Conversely, do not use a fake repository to conclude that real database transactions and constraints work properly.

## 17. Example with pytest Fixtures

Pytest supports fixture scopes and teardown via `yield`. Example:

~~~python
import pytest

@pytest.fixture
def tenant(api_client):
    created = api_client.create_tenant({"name": "test-tenant"})
    try:
        yield created
    finally:
        api_client.delete_tenant_if_exists(created["id"])

@pytest.fixture
def customer(api_client, tenant):
    created = api_client.create_customer({
        "tenantId": tenant["id"],
        "name": "Test Customer"
    })
    try:
        yield created
    finally:
        api_client.delete_customer_if_exists(created["id"])

def test_customer_can_read_own_profile(api_client, customer):
    response = api_client.as_user(customer).get("/profile")

    assert response.status_code == 200
    assert response.json()["id"] == customer["id"]
~~~

Here:
- Tenant is created before customer.
- Customer cleanup runs before tenant cleanup due to reverse dependency teardown order.
- Each test receives its own fixture under the default `function` scope.
- Delete helpers must handle already-deleted states per contract and surface real errors.

### 17.1. Fixture Scopes

- `function`: one fixture per test.
- `class`: shared within a class.
- `module`: shared within a module.
- `session`: shared across the entire test session.

Wider scopes reduce setup cost but increase state-sharing risks. Use wide scopes only for immutable resources or resources with proven isolation.

### 17.2. Avoid Implicit Fixture Dependencies

If Fixture A depends on B, declare it via parameters or explicit dependencies. Do not read global registries or hidden environment variables to pull resources unknown to the test.

## 18. Example with JUnit and Resource Lifecycle

JUnit can use setup/teardown methods or resource-managing extensions.

~~~java
class OrderApiTest {
    private Tenant tenant;
    private Customer customer;
    private Order order;

    @BeforeEach
    void setUp() {
        tenant = tenantFixture.createUnique();
        customer = customerFixture.createFor(tenant);
        order = orderFixture.createFor(customer, OrderStatus.DRAFT);
    }

    @AfterEach
    void tearDown() {
        orderFixture.deleteIfExists(order);
        customerFixture.deleteIfExists(customer);
        tenantFixture.deleteIfExists(tenant);
    }

    @Test
    void confirmsDraftOrder() {
        Response response = orderApi.confirm(order.id());

        assertEquals(200, response.statusCode());
        assertEquals(OrderStatus.CONFIRMED, orderApi.get(order.id()).status());
    }
}
~~~

If setup can fail partway through, unassigned fields must be null-checked or managed via a cleanup registry so only successfully created resources are cleaned up. Extensions/`AutoCloseable` can help close resources in reverse order.

## 19. Arrange, Act, Assert Style Fixtures

AAA makes tests read cleanly:
- **Arrange:** create fixtures and preconditions.
- **Act:** execute the behavior under test.
- **Assert:** compare actual results against expected.

~~~text
Arrange:
  tenant A and tenant B
  user A in tenant A
  order B in tenant B

Act:
  user A calls API to read order B

Assert:
  response is denied per contract
  body contains no order B data
  order B is unchanged
  no success event or notification

Cleanup:
  delete order B
  delete user A
  delete both tenants
~~~

Cleanup usually lives in teardown/`finally`, yet should be described in test design so reviewers know which resources require release.

### 19.1. Do Not Let Arrange Overwhelm Act and Assert

If a test needs 80 lines of setup for one simple assertion, consider:
- Clearly named builders.
- Factories with valid defaults.
- Domain-specific fixture helpers.
- Splitting tests by individual rule.
- Readable test data objects.

Do not bury everything in a single generic helper that obscures the conditions under test.

## 20. Fixtures on Failure and Cleanup When Tests Fail

Tests can fail at any stage:
- Creating resources.
- Sending requests.
- Assertions.
- Waiting on async jobs.
- Running cleanup.
- Connecting to the environment.

### 20.1. Partial Setup

Suppose a test creates a tenant successfully but fails creating the customer. Cleanup must still delete the tenant. Therefore, register cleanup right after each successful creation step.

### 20.2. Assertion Failure

Teardown still executes. Before deleting, capture any snapshots or evidence needed for investigation. Do not delete critical data prior to capturing evidence if debugging workflows require retaining it.

### 20.3. Killed Processes

`finally`/teardown is not guaranteed to run if a process is killed, power is lost, or a runner is forcefully terminated. For out-of-process resources:
- Attach TTLs or expirations where supported.
- Run janitor jobs to sweep old namespaces.
- Record ownership and `createdAt`.
- Provide safe manual cleanup commands.
- Prevent janitor jobs from deleting resources of still-active runs.

### 20.4. Cleanup Failure

When cleanup fails:
- Log the resource ID and error.
- Flag the test/run as having leaked resources.
- Retry cleanup with limits if operations are idempotent.
- Escalate to manual cleanup if needed.
- Do not report an unconditional PASS if criteria require successful cleanup.

## 21. TTL and Janitors for Test Resources

TTLs are valuable for resources that cannot be cleaned up immediately or might be orphaned after crashes.

Examples:
- Expiring test tenants after a period.
- File prefixes tagged by test run.
- Sandbox jobs with expirations.
- Cache keys with short TTLs.
- Self-expiring temporary credentials.

Janitors should:
1. Scan only namespaces marked for testing.
2. Skip active runs or valid leases.
3. Check resource age against policy.
4. Delete in dependency order.
5. Audit/log everything cleaned up.
6. Report errors and allow safe re-runs.

Do not set TTLs so short that active tests have their resources deleted mid-run. TTL must exceed maximum runtime plus a safety margin.

## 22. Verifying Cleanup

Cleanup requires dedicated assertions when resource leaks pose a risk.

| Resource | Cleanup evidence |
|---|---|
| Database row | Lookup by ID returns no record or proper deleted status |
| Temporary file | File no longer exists and handles are closed |
| Object storage | HEAD/GET by key returns absent per contract |
| Queue/job | Job is terminal/cancelled with no active retries |
| Subscription | Subscription is closed or revoked |
| External payment | Provider reference is in void/refund/cancel state |
| Credential | Token/key is no longer valid |
| Cache | Key is invalidated or expired per TTL policy |
| Container/client | Resource is closed and ports are released |

Not every test needs to check every resource type. Verify only what the test created or is responsible for managing.

### 22.1. Cleanup Differs from Business State

Deleting fixtures is not always right. Tests checking audits or retention may need records preserved for assertions. Payment tests may need voiding rather than deletion. Cleanup must respect resource semantics.

### 22.2. Retaining Evidence While Cleaning Data

You can retain:
- Test ID and run ID.
- Resource IDs.
- Sanitized responses (secrets stripped).
- Trace IDs.
- Cleanup outcomes.
- Minimal permitted snapshots.

Do not store full sensitive payloads solely for debugging. Evidence must comply with data protection policies.

## 23. Fixture Anti-Patterns

| Anti-pattern | Why it is problematic | Fix |
|---|---|---|
| One huge dataset for all tests | Coupling and hard to understand | Rule-specific fixtures |
| Test depends on prior test | Fails when run alone | Create own preconditions |
| Fixed IDs in shared environments | Key collisions in parallel runs | Unique namespaces/IDs |
| Relying on next sequence value | Run order shifts IDs | Use IDs returned from creation |
| Global mutable fixture | Tests interfere with each other | Immutable shared or per-test |
| Cleanup at end of setup | Setup failure leaks resources | Register cleanup right after create |
| Cleanup swallows all exceptions | Hides leaked resources | Log and report cleanup failures |
| Deleting whole test tables | Deletes other tests' data | Delete by ownership/namespace |
| Purging shared queues | Drops messages from other suites | Dedicated queues or correlation scope |
| Fixed sleep waiting for jobs | Flaky and slow | Poll conditions with deadline |
| Using production data | Data exposure risk | Synthetic or approved data |
| Helpers with too many defaults | Preconditions obscure in tests | Builders showing deciding fields |
| Unverified cleanup | Garbage resources accumulate | Cleanup assertions and janitors |

## 24. Sample Test Cases for Fixture Lifecycle

| Test ID | Scenario | Expected |
|---|---|---|
| FIX-01 | Test creates minimal fixture | Only required resources created |
| FIX-02 | Setup creates resource A then fails creating B | A is still cleaned up |
| FIX-03 | Assertion fails | Teardown still runs |
| FIX-04 | Cleanup invoked twice | Safe result, no duplicate side effects |
| FIX-05 | Two tests run in parallel | No shared mutable data |
| FIX-06 | Two tests simultaneously create unique resources | No ID/unique key collisions |
| FIX-07 | Test ends while job is running | Job cancelled/awaited terminal before cleanup |
| FIX-08 | Process forcefully killed | TTL/janitor locates orphaned resources |
| FIX-09 | Provider cleanup times out | Pending state recorded with safe retry |
| FIX-10 | Fixture has parent/child relations | Cleanup follows proper order |
| FIX-11 | Test attempts to mutate shared seed | Mutation prevented or isolated |
| FIX-12 | Test re-run multiple times | Same expected result, no data accumulation |
| FIX-13 | Test changes clock/random seed | Reproducible results per configuration |
| FIX-14 | Cleanup targets out-of-namespace resource | Test detects or blocks operation |
| FIX-15 | Cleaning data with audit requirements | Evidence retained per policy |

### 24.1. Test Independence

Run a test:
- Individually.
- Repeatedly.
- Before and after other tests.
- In a parallel group.
- With shuffled test order.

Expected results must stay unchanged, aside from permitted random values captured for reproduction.

### 24.2. Cleanup After Failure Test

Intentionally fail an assertion in a controlled test. Then verify:
- The test's resources were cleaned up.
- Other tests' resources remain intact.
- Cleanup errors are reported if any occurred.
- Run ID remains sufficient for investigation.

## 25. Fixture Design Process for a Test Case

1. Read the requirement and identify the exact rule to prove.
2. Identify actors, resources, relationships, and initial state.
3. List data that must exist and data that must be absent.
4. Select the smallest fixture distinguishing right and wrong behavior.
5. Choose creation mechanism: inline, builder, factory, seed, or API setup.
6. Define scope: per-test, per-class, per-suite, or immutable shared.
7. Record generated resources and register cleanup.
8. Run the test and verify responses, state, and side effects.
9. Run cleanup in dependency order.
10. Verify resources have been released.
11. Run the test alone, repeatedly, and in parallel where appropriate.
12. Save fixture ID, test ID, evidence, and cleanup outcome.

### 25.1. Fixture Specification Template

~~~text
Test Case ID: TC-ORDER-OWNER-04
Requirement: REQ-ORDER-AUTH-02

Fixture:
  tenant A: create unique
  user A: role CUSTOMER, tenant A
  tenant B: create unique
  user B: role CUSTOMER, tenant B
  order B: owned by user B, status PAID

Expected precondition:
  order B exists
  caller user A has no permission on tenant B
  no operation is pending

Action:
  user A requests GET order B

Expected:
  deny according to API contract
  response contains no order data
  order B remains unchanged
  no success event or notification

Cleanup:
  delete order B
  delete user A and user B
  delete tenant A and tenant B
  verify all test-owned resources are absent

Isolation:
  unique run ID and resource IDs
  no shared mutable fixture
~~~

### 25.2. Cleanup Registry Template

~~~text
Resource ownership:
  runId: RUN-2026-001
  testId: TC-ORDER-OWNER-04

Registered cleanup actions:
  1. delete order O-TEST-04 if present
  2. revoke test credential C-TEST-04 if active
  3. delete user U-TEST-A if present
  4. delete tenant T-TEST-A if present

Cleanup policy:
  reverse creation order
  idempotent operations
  bounded timeout
  retain failure evidence
  retry only when safe

Verification:
  resource lookup returns absent/deleted
  no active job references the fixture
  no test-owned object remains in storage
~~~

## 26. Tracing Fixtures to Requirements and Test Results

Fixtures need identifiers so others understand why the data was created.

| Trace item | Example |
|---|---|
| Requirement ID | REQ-ORDER-AUTH-02 |
| Test Case ID | TC-ORDER-OWNER-04 |
| Fixture ID | FIX-ORDER-OWNER-04 |
| Run ID | RUN-2026-001 |
| Resource IDs | T-TEST-A, U-TEST-A, O-TEST-04 |
| Setup method | orderFixture builder |
| Isolation scope | Per-test |
| Cleanup method | Cleanup registry |
| Cleanup result | PASS |
| Evidence | Response, DB snapshot, audit trace |

When a test fails, fixture ID and run ID help reproduce conditions and locate leftover resources. Do not use secret IDs or real tokens as labels.

## 27. Reviewing Fixture Cost and Complexity

Too small a fixture may miss critical conditions; too large a fixture makes tests slow and hard to follow. Reviews should balance:
- Number of resources to create.
- Number of relationships and constraints.
- Setup time.
- Cost of external API calls.
- Parallelizability.
- Reproducibility.
- Cleanability.
- Clarity of expected results.

If a fixture is used by many tests, check whether the shared portion is truly immutable or merely hiding dependencies. Splitting fixtures by purpose usually speeds up failure localization.

### 27.1. When Should Large Datasets Be Used?

Large datasets fit when the goal is:
- Performance and load.
- Query plans or deep pagination.
- Batch processing.
- Memory usage.
- Distributed data processing capability.

Do not use large datasets to unit test a simple rule. Separate small functional tests from performance tests and manage large datasets via dedicated snapshots or lifecycles.

### 27.2. When Should Shared Environments Be Used?

Use only when dependencies cannot be spun up independently or shared integration behavior must be tested. In that case:
- Allocate separate namespaces.
- Control concurrency.
- Never delete out-of-ownership resources.
- Document limits and cleanup owners.
- Have recovery procedures if tests are interrupted.

## 28. Review Checklist for Minimal, Independent Fixtures and Cleanup

**Data design**
- Does the fixture directly serve the rule under test?
- Are there controls to catch faulty implementations?
- Is absent data verified?
- Are IDs and names readable, stable, or captured?
- Are relationships created only when needed?
- Are real data and out-of-policy secrets avoided?

**Independence**
- Can the test run alone?
- Can the test re-run without accumulating data?
- Is it free of test-order dependence?
- Are mutable fixtures created individually?
- Are shared fixtures immutable?
- Do parallel tests use separate namespaces?
- Are clock, random, locale, and timezone controlled?

**Setup and cleanup**
- Is cleanup registered right after creating resources?
- Does cleanup run when assertions or setup fail?
- Does cleanup order match dependencies?
- Is cleanup idempotent with timeouts?
- Are cleanup failures reported rather than swallowed?
- Are resources outside the database checked?
- Are jobs/workers stopped before deleting source data?
- Are TTLs/janitors present for process crashes if needed?

**Evidence and traceability**
- Are Fixture ID, Test Case ID, and Run ID linked?
- Do expected results specify before/after states?
- Is cleanup verified?
- Is enough evidence retained for investigation without containing secrets?
- Can failed tests be reproduced using recorded fixtures?
- Is cleanup scoped so it cannot delete other tests' data?

## 29. Conclusion

Good fixtures make tests understandable, reproducible, and safe to run independently or in parallel. Start from the rule to prove, build the smallest dataset capable of distinguishing right from wrong behavior, and define clear scopes and ownership for each resource. Shared data should be used only when immutable; mutable data must be isolated per test or test run.

Cleanup is part of fixture design, not an afterthought after the test finishes. Register cleanup immediately upon resource creation, clean up in dependency order, handle mid-setup failures, and verify outcomes. For out-of-process resources, use namespaces, TTLs, or janitors with clear ownership. When fixtures, test cases, run IDs, evidence, and cleanup results are linked, teams can trust automation outcomes and investigate bugs without leaving garbage data for the next run.
