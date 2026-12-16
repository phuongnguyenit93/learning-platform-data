# Running Parallel Suites with Isolated Data, Caches, and Queues

## 1. Practice Problem: Speeding Up an Integration Suite Without Cross-Test Interference

An e-commerce system built with Spring Boot includes an Order API, PostgreSQL, Redis, Kafka, and an asynchronous order-processing worker. The integration suite currently has 480 cases. Running sequentially, it takes 38 minutes and stays mostly green. When parallel execution is turned on in CI, runtime drops to 13 minutes, yet intermittent failures begin appearing:

- Test A creates order `ORD-1001`, Test B reuses the same ID and reads the wrong status.
- Test C deletes a Redis key right after Test D writes to the cache.
- Two tests share a Kafka topic and consumer group; one test consumes the other's event.
- Test E's worker keeps running after `@AfterEach`, writing to the database as Test F begins.
- Spring contexts are cached across classes while the PostgreSQL container has already stopped.
- A test uses `@Transactional` rollback at method end while a consumer thread needs to read a committed fixture.
- CI shard 2 fails with out-of-memory, yet the aggregator summarizes only the remaining shards and marks the suite passing.

This cannot be fixed by simply raising timeouts. Under parallel execution, tests must have **explicit data and resource ownership**, proper synchronization with asynchronous processing, and compatible lifecycles across JUnit, Spring TestContext, and Testcontainers.

This lesson belongs to the **Comprehensive Practice** chapter of module `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST`: learning to design integration tests verifying real interactions across APIs, services, databases, messaging, and external dependencies; practicing JUnit, Spring TestContext, Testcontainers, fixtures, transactions, and data isolation to keep suites stable in CI.

### Learning Outcomes

After this lesson, you will be able to:

1. Design a test run with isolated namespaces for database rows, tenants, cache keys, queues, topics, and consumer groups.
2. Choose the right isolation level: per-test, per-class, per-worker, per-shard, or per-run.
3. Use fixture factories and transaction boundaries so async workers can observe data at the right moment.
4. Synchronize listener readiness, message processing, and background workers using conditions/barriers rather than `Thread.sleep`.
5. Configure compatible JUnit parallelism, Spring context caching, and Testcontainers lifecycles.
6. Run tests in parallel while preserving clear oracles, safe cleanup, and correlation-ID-backed evidence.
7. Design CI sharding, expected shard manifests, and aggregate reports that never mask missing results.
8. Distinguish application bugs from test isolation bugs, infrastructure errors, and resource contention.
9. Practice an end-to-end flow: HTTP → PostgreSQL → outbox → Kafka → consumer → Redis → read API.
10. Establish a checklist and exit criteria for enabling parallel execution step by step.

## 2. Lab Goal and System Architecture

The lab models this flow:

~~~mermaid
flowchart LR
    T1[Test worker A] --> API[Order API]
    T2[Test worker B] --> API
    API --> DB[(PostgreSQL)]
    DB --> O[Outbox relay]
    O --> K[(Kafka)]
    K --> C[Order consumer]
    C --> DB
    C --> R[(Redis)]
    T1 -. read-only assertions .-> DB
    T2 -. read-only assertions .-> R
    T1 -. isolated topic .-> K
~~~

Each test creates an order through the real API. The API writes the order and an outbox event in one transaction. The relay publishes the event; the consumer processes it and updates state; the projection is written to Redis; the test queries the read API or repository to verify final state.

**Business oracle** of the lab:

- An order exists only inside the tenant that created it.
- The order row and outbox intent commit atomically.
- The consumer processes events for the right order and never multiplies business effects on duplicate deliveries.
- Redis projections are never deleted or overwritten by other tests.
- The read API eventually returns the expected order status/version.
- Cleanup for one test never touches another test's data.

### 2.1. Test Infrastructure Components

| Component | Used to Verify | Resources Requiring Isolation |
| --- | --- | --- |
| JUnit 5 | Lifecycle and parallel scheduling | Test instances/state |
| Spring TestContext | Real application wiring | Contexts/configs/container lifecycles |
| PostgreSQL Testcontainer | Transactions, constraints, migrations | Schemas/databases/tenants/test rows |
| Kafka Testcontainer | Outbox and consumers | Topics/groups/partition offsets |
| Redis Testcontainer | Caches/projections/TTLs | Key namespaces |
| HTTP stub | External provider behavior | Server ports, request journals, scenarios |
| Awaitility | Eventual consistency | Deadlines and predicates |
| CI matrix/shards | Parallel execution across runners | Run/shard IDs, artifacts |

### 2.2. Distinguishing Parallelism Across Layers

There is no single switch:

- JUnit can execute test methods/classes concurrently within one JVM.
- Maven Surefire/Failsafe or Gradle can spawn multiple forks/JVMs.
- CI can launch multiple jobs/shards across runners.
- Testcontainers can start multiple containers.
- The Spring app handles concurrent HTTP requests and consumer threads.

A test that is safe inside one JUnit thread pool is not automatically safe across two JVMs or two CI jobs sharing a broker. Every resource needs **explicit ownership boundaries** crossing process limits.

## 3. Design Rule: Every Mutable Resource Must Have an Owner and Namespace

A practical rule:

> Every test execution must know which resources it owns, which it only reads, and under what conditions owned resources may be deleted.

For mutable resources, use a unique namespace per run/test. One ID format:

~~~text
testRunId = CI_RUN_ID + "-" + CI_ATTEMPT
shardId   = CI_MATRIX_SHARD
testId    = stableLogicalTestId
workerId  = JUnit worker or invocation ID

namespace = testRunId + shardId + testId + workerId
~~~

In code, capture these identifiers inside a `TestScope` and pass it through fixture factories and API requests. Never derive IDs solely from local wall time or `System.nanoTime()` expecting reproducibility; pair random UUIDs with a seed recorded in the report.

### 3.1. Per-Test, Per-Class, Per-Shard, and Per-Run

| Scope | When to Use | Example |
| --- | --- | --- |
| Per-test/invocation | Mutable state prone to collision | Order ID, Redis key, tenant |
| Per-class | Expensive resource owned exclusively by a class | One HTTP stub server per class |
| Per-worker/JVM | Dedicated connection pools/consumers per worker | Kafka consumer client |
| Per-shard | Shared container stack or schema within a shard | PostgreSQL schema `it_shard_2` |
| Per-run | Immutable container image/version or isolated cluster | Docker network/run namespace |

Not every resource needs to be per-test. A PostgreSQL container can be shared across a shard if each test gets its own schema/tenant/IDs and cleans up safely. Redis keys usually should be per-test. Pick the narrowest isolation scope that meets safety at reasonable cost.

### 3.2. Namespaces Must Be Applied End-to-End

If the order row has a unique tenant ID while the Kafka topic is shared and Redis keys lack prefixes, isolation is incomplete. A message can trigger updates on the wrong row, and shared cache keys still collide.

~~~text
HTTP:
  X-Tenant-ID = tenant_<namespace>

PostgreSQL:
  tenant_id = tenant_<namespace>
  test_run_id = <namespace>

Redis:
  it:<namespace>:order:<orderId>

Kafka:
  topic = it.<namespace>.order-events
  group = it.<namespace>.order-consumers

HTTP stub:
  scenario = <namespace>
  request journal = owned by this test scope
~~~

### 3.3. Avoid Global Mutable State

Dangerous patterns:

- `static Order currentOrder` shared across multiple test methods.
- A `@BeforeAll` inserting fixed table rows while each test wipes the table.
- Redis `FLUSHALL` after each test.
- Unfiltered `DELETE FROM orders` lacking a test-owned predicate.
- One Kafka consumer group shared across the entire test suite.
- One HTTP stub scenario named `default` reset concurrently by multiple tests.

Replace these with factories and cleanup keyed by exact ownership tokens.

## 4. Designing `TestScope`: Centralizing IDs and Resource Ownership

Java example:

~~~java
import java.util.UUID;

public record TestScope(
    String runId,
    String shardId,
    String testId,
    String invocationId,
    String tenantId
) {
    public static TestScope create(
            String runId,
            String shardId,
            String testId) {
        String invocation = UUID.randomUUID().toString();
        String prefix = "it_" + shortToken(
            runId + shardId + testId + invocation);
        return new TestScope(
            runId, shardId, testId, invocation,
            "tenant_" + prefix);
    }

    public String namespace() {
        return shortToken(runId + shardId + testId + invocationId);
    }

    public String redisPrefix() {
        return "it:" + namespace() + ":";
    }

    public String kafkaGroupId() {
        return "it." + namespace() + ".consumer";
    }

    public String topicName() {
        return "it." + namespace() + ".order-events";
    }

    private static String shortToken(String input) {
        return Integer.toUnsignedString(input.hashCode(), 36);
    }
}
~~~

This is illustrative code. `String.hashCode()` is unsuitable as a unique or security identifier in large suites; production harnesses should use UUIDs or wide hashes and validate character/length limits of each backend. The key principle is **one scope** generating all namespaces so helpers never invent diverging IDs.

### 4.1. Binding `TestScope` to the JUnit Lifecycle

Create the scope in a `BeforeEachCallback` extension or `@BeforeEach`. Under parallel execution, the scope belongs to the test invocation/thread context, never a static mutable singleton.

~~~java
class TestScopeExtension
        implements BeforeEachCallback, AfterEachCallback {

    private final ExtensionContext.Namespace key =
        ExtensionContext.Namespace.create(TestScopeExtension.class);

    @Override
    public void beforeEach(ExtensionContext context) {
        String runId = System.getenv()
            .getOrDefault("CI_RUN_ID", "local");
        String shard = System.getenv()
            .getOrDefault("CI_SHARD_ID", "local-0");
        TestScope scope = TestScope.create(
            runId, shard,
            context.getRequiredTestMethod().getName());
        context.getStore(key).put("scope", scope);
    }

    @Override
    public void afterEach(ExtensionContext context) {
        // Cleanup is delegated to registered, scope-owned resources.
    }
}
~~~

Abbreviated example: real implementations choose the proper `ExtensionContext.Store` namespace/parent lifecycle and expose the scope via a parameter resolver or store lookup. If using `ThreadLocal`, always clear in `finally`; reused parallel threads leak prior values if cleanup is missed.

### 4.2. Reproducing Failures with Seeds and Namespaces

UUIDs prevent collisions yet do not make data patterns reproducible. Record `testRunId`, `testId`, `invocationId`, random seed, shard, and dependency versions in failure reports. Allow local replays with a pinned `TEST_SEED` so fixture factories generate identical data patterns while IDs remain namespaced against resource collisions.

### 4.3. Never Trust Arbitrary Client-Supplied Tenant IDs in Production

A test harness may provision tenant IDs via test-only admin APIs or DB setup. In the application, authorization must verify the authenticated principal and tenant membership; never trust user-supplied `X-Tenant-ID` headers without proper security enforcement.

## 5. PostgreSQL: Isolating Data by Schema, Tenant, or Test-Owned Rows

Three common strategies:

| Strategy | Isolation | Cost | Best Fit |
| --- | --- | --- | --- |
| Dedicated database/container per test | Very high | High startup/resource cost | Special migration/DB configuration tests |
| Dedicated schema per test/shard | High if `search_path` is clean | Moderate | Many tests sharing PostgreSQL |
| Tenant/test-run ID on rows | Depends on every query/filter | Low | Multi-tenant apps with tenant boundaries |
| Shared tables + unique IDs | Depends on cleanup/query accuracy | Lowest | Small tests with strong repository isolation |

A test must never wipe shared data. Dangerous example:

~~~sql
DELETE FROM orders;
DELETE FROM outbox_events;
~~~

Instead, clean up strictly by namespace:

~~~sql
DELETE FROM outbox_events
WHERE test_run_id = :testRunId
  AND tenant_id = :tenantId;

DELETE FROM orders
WHERE test_run_id = :testRunId
  AND tenant_id = :tenantId;
~~~

When foreign keys enforce deletion order, delete child-before-parent or use reviewed cascades. Ensure background workers have stopped/settled before cleanup.

### 5.1. Tenant Isolation Must Test the Query Path Too

Generating unique tenant IDs is useless if a repository query forgets the tenant filter. An integration test should create tenants A and B, each owning an order, and invoke the API under A's principal attempting to read/modify B's order; assert denial and **zero DB side effects**. Parallelism can hide cross-tenant bugs if fixture IDs overlap accidentally.

### 5.2. Schema-per-Shard

A shared PostgreSQL Testcontainer database can create schema `it_<run>_<shard>`. Datasource/schema/`search_path` must be bound cleanly to the connection pool. A pooled connection retaining an old `search_path` will read the wrong schema if `SET search_path` is altered per connection without resetting upon pool return.

### 5.3. When to Use Database-per-Test?

Migration tests starting from differing baseline schemas or changing global database settings may require dedicated databases/containers. Do not spin up a new PostgreSQL container for every method by default when tests can share per-class containers/schemas. Measure the startup vs. isolation tradeoff.

### 5.4. Never Rely on Test-Managed Rollback for All Side Effects

JUnit transaction rollback never rolls back:
- Published Kafka messages.
- HTTP requests sent to providers.
- Redis writes from other threads.
- Background jobs committing their own transactions.
- Emails/webhooks or other out-of-DB side effects.

For asynchronous flows, use test-owned IDs and explicit cleanup; never assume `@Transactional` rollback cleans the whole system.

## 6. Redis: Key Namespaces, TTLs, and Safe Cleanup

Redis is frequently shared in one container across many tests. One test executing `DEL order:123` or `FLUSHALL` destroys another test's cache.

### 6.1. Prefix Keys with `TestScope`

~~~java
String cacheKey(TestScope scope, String orderId) {
    return scope.redisPrefix() + "order:" + orderId;
}
~~~

Example:

~~~text
it:run42-shard2-order-event-abc:order:ORD-1001
it:run42-shard3-payment-retry-def:order:ORD-1001
~~~

Even if two fixtures reuse a business order ID, their keys stay in separate namespaces. Better still, fixture factories generate unique order IDs per scope so DB and cache both stay distinct.

### 6.2. Cleanup by Prefix, Never Wipe a Shared Redis Database

Avoid:

~~~text
FLUSHALL
FLUSHDB
DEL order:*
~~~

Scan safely using the owned prefix:

~~~text
SCAN <cursor> MATCH it:<namespace>:* COUNT 200
UNLINK <owned-key-1> <owned-key-2> ...
~~~

`SCAN` can return duplicate keys and is not a transactional snapshot. Loop until cursor reaches end, deduplicate keys if needed, and unlink only the test's owned prefix. If multiple workers write under that prefix, wait for workers to settle before cleanup. Never run `KEYS *` on a large Redis instance as it blocks the server.

### 6.3. TTLs and Eventual Consistency

TTL tests must manage clocks and deadlines carefully:

- Distinguish absent keys (`TTL=-2`) from non-expiring keys (`TTL=-1`).
- Never wait 10 real minutes for a TTL if short TTLs can be configured in the test profile.
- When testing expiration, inject clocks for business time; Redis server TTLs still rely on Redis server elapsed time—understand the distinction.
- Assert cache projection version, not just key existence.
- Never assume Redis keys expire at an exact millisecond boundary; assert within a bounded interval.

### 6.4. Cache Stampedes and Concurrent Writers

If two unrelated tests share a cache key, one sees the other's values. For lock/stampede tests, isolate each scenario in its own key namespace and assert loader count per exact key. When testing concurrency between two users of **the same order**, both requests must deliberately share the same key inside one `TestScope`; never give the two actors separate namespaces or you fail to test the real race.

### 6.5. Redis Projection Tests Must Cross-Check an Authoritative Source

Suppose the order committed at version 4 while Redis projection currently holds version 3. Poll until version 4 within the deadline and assert payload. If the cache already progressed to version 5 from a subsequent event, avoid strict equality when the contract allows monotonic versions; assert `>= 4` and version-consistent content. Tie every assertion to order ID + tenant + namespace.

## 7. Kafka: Topic, Consumer Group, Partition, and Offset Isolation

Kafka isolation spans multiple layers. Creating separate topics while sharing one consumer group still triggers rebalances/competition among test instances.

### 7.1. One Namespace for Topic and Consumer Group

~~~java
String topic = scope.topicName();
String group = scope.kafkaGroupId();
~~~

A test invocation can create its own topic via `AdminClient`, await topic metadata/partition readiness, and then trigger the API. If per-test topic creation adds too much overhead, use per-shard topics paired with unique keys/consumer groups, provided message filtering and cleanup stay safe.

### 7.2. Explicit Topic Creation Lifecycle

~~~java
try (Admin admin = Admin.create(adminProperties)) {
    NewTopic topic = new NewTopic(scope.topicName(), 1, (short) 1);
    admin.createTopics(List.of(topic)).all().get(10, TimeUnit.SECONDS);
}
~~~

Illustrative snippet: configure broker properties for Testcontainers, ensure replication factor never exceeds broker count, and handle `TopicExistsException` by ownership. With shared topics, never delete a topic while another test still uses it.

### 7.3. Consumer Group Per-Test or Per-Shard?

| Strategy | Pros | Cons |
| --- | --- | --- |
| Per-test group/topic | Strong isolation, clear offsets | Many topics/groups, metadata overhead |
| Per-shard topic, per-test group | Topic reuse, independent consumers | Requires message/test-ID filtering |
| Suite-wide shared group | Fewer resources | Tests compete for partitions/offsets, unclear ownership |

A test explicitly verifying rebalance behavior within a group should create an **intentionally shared group scoped inside that test**, while keeping that group ID unique from other tests.

### 7.4. Never Use a Same-Group Consumer Observer to "Peek" at Messages

An observer sharing the app's group steals partitions and starves the application consumer. Use `AdminClient` to inspect metadata/offsets, or a dedicated observer consumer group with `read_committed`/`read_uncommitted` as needed. To verify business effects, query the processed-event ledger/DB rather than consuming the app's messages.

### 7.5. Wait for Consumer Readiness Before Publishing

Producer ACK confirms only that the broker persisted the message per config; it does not prove the consumer subscribed or committed business effects. With `auto.offset.reset=latest`, a record published before the group gets an assignment/offset may be skipped by the consumer.

Use a readiness barrier matching the application contract: listener container reports partitions assigned, consumer group holds an assignment/position, and only then publish. Do not settle for checking TCP port 9092 open.

### 7.6. Idempotency and Duplicate Delivery

Kafka can redeliver events. Tests should deliberately publish the same event ID twice or restart a consumer after committing the side effect before committing the offset, verifying the business effect occurs once. Use a unique event ID in the test scope and verify `processed_events`/business ledgers. Never assert the broker delivers at most once when the real contract is at-least-once.

### 7.7. Topic and Consumer Cleanup

After the test:

1. Stop consumer listeners and await thread/container termination.
2. Confirm workers are no longer processing messages for the test.
3. Delete owned topics/groups by exact namespace if the broker permits.
4. On shared topics, prune test records via retention/compaction or test harness filters rather than purging the whole topic.
5. Record cleanup failures separately without deleting resources before capturing failure evidence.

## 8. RabbitMQ and Queue Isolation

When using RabbitMQ instead of Kafka, the same principles apply, adapted to queue/exchange/binding lifecycles:

~~~text
exchange = it.<namespace>.order-events
queue    = it.<namespace>.order-consumer
routing  = it.<namespace>.order.created
consumer = consumer-<namespace>
~~~

### 8.1. Queue Per-Test

Per-test queues isolate cleanly, yet ensure the consumer binds and is ready before publishing. If queues are `auto-delete`/`exclusive`, their lifetimes depend on the owning connection; early connection closure drops the queue mid-test.

### 8.2. Never Use `basicGet` to Spy on the Application Queue

`basicGet` removes messages from the queue (unless requeued) and disrupts the real consumer. Verify business effects via the DB ledger, or set up a deliberate queue tap/alternate test exchange. Observers must never consume resources under measurement.

### 8.3. Acknowledge, Requeue, and Poison Messages

Integration tests must distinguish:

- Message delivered yet un-ACKed.
- ACK sent after business transaction commit.
- NACK/requeue on transient failure.
- Dead-letter routing on permanent failure or max delivery count.
- Duplicate delivery after connection drop.

Queue isolation tests require exact queues, consumer tags, delivery tags, and scoped message IDs. When testing redelivery, ensure no sibling test consumes the poison message first.

## 9. HTTP Stubs and External Dependencies Must Also Be Isolated

WireMock/MockWebServer and provider simulators typically share request journals and scenarios. Two tests resetting the server concurrently erase each other's request evidence.

### 9.1. Isolating Scenarios and Request Correlation

Pass correlation/test IDs via request headers or provider idempotency keys:

~~~http
POST /charges
Idempotency-Key: it-run42-shard1-payment-abc
X-Test-Run-ID: run42-shard1
Content-Type: application/json
~~~

Stubs should index journals by request ID/tenant/intent so each test reads only entries in its scope. Only invoke global server journal resets when the server is strictly per-test or idle.

### 9.2. Fixed Ports Are Unsafe in Parallel

Never bind every test class to `localhost:8089`. Use OS/server-assigned dynamic ports and inject them via Spring properties. With Testcontainers, retrieve mapped ports after startup rather than hardcoding host ports.

### 9.3. Stateful Provider Simulators

A solid fake payment service tracks:

- Requests/attempts.
- Idempotency keys.
- Successful business charges.
- Configured fault responses (timeout/connection reset/5xx).
- Request correlation/test scope.

Timeout-after-success tests must simulate the provider committing the charge and cutting the connection before returning the response. On retry, assert one successful charge per intent rather than one HTTP call.

### 9.4. Never Call Real External Providers

Integration suites must target local stubs/authorized sandboxes per policy; never trigger real payments, customer emails, or production webhooks. When external sandboxes are used, manage credentials/network/tenant scopes strictly and exclude untrusted PRs.

## 10. Queue Workers, Schedulers, and Background Task Lifecycles

A test may finish its HTTP assertions while a background task continues executing. `@AfterEach` deleting fixtures too early causes the worker to write post-cleanup rows, polluting the next test.

### 10.1. Every Job Has an Observable ID and Status

Example job table:

~~~text
job_id
test_run_id
tenant_id
status: QUEUED / RUNNING / SUCCEEDED / FAILED / CANCELLED
attempt
lease_until
started_at
finished_at
last_error_code
~~~

The test triggers a job and polls that exact `job_id` to a terminal state. Never poll "any job SUCCEEDED", as another test's job can satisfy it.

### 10.2. Stopping Workers Deliberately

- Use the test profile to cap worker concurrency or expose controlled start/stop hooks.
- Pause workers only when testing scheduling specifically; end-to-end tests must let workers run for real.
- After the test, await job terminal state, stop test-owned workers, or revoke leases—never just cancel a future and assume the thread halted.
- If a worker fails to stop within a bounded timeout, record a cleanup failure and fail the test/environment rather than deleting rows underneath a live worker.

### 10.3. Schedulers Should Not Rely on Wall-Clock Sleeps

For scheduled tasks, use an injected `Clock`, test trigger hooks, or scheduler abstractions for controlled invocation. When testing cron expressions specifically, verify timezone/zone IDs and next execution times rather than sleeping for minutes.

### 10.4. Late Writes Signal Ownership Violations

If test A has finished cleanup yet worker A inserts a DB row afterward, that is a lifecycle/isolation bug. Propagate `test_run_id` into job contexts/logs, enforce cleanup barriers, and assert zero residual rows after worker termination. Never patch around it by adding delays before test B.

## 11. Fixture Factories: Independent, Readable, and Easy to Clean Up

Fixtures should be **`TestScope`-backed factories**, not shared static datasets.

~~~java
public final class OrderFixture {
    private final TestScope scope;
    private final OrderRepository orders;

    public OrderFixture(TestScope scope, OrderRepository orders) {
        this.scope = scope;
        this.orders = orders;
    }

    public Order createPendingOrder(String sku, int quantity) {
        String orderId = "ord-" + scope.namespace() + "-" + UUID.randomUUID();
        Order order = Order.pending(
            orderId, scope.tenantId(), sku, quantity);
        return orders.saveAndFlush(order);
    }
}
~~~

### 11.1. Fixtures Must Express Invariants, Not Just Fill Columns

Never build an `Order` with 30 arbitrary default fields ignoring business rules. Provide named methods: `createPendingOrder`, `createPaidOrder`, `createOrderWithOutboxEvent`. Fixtures should state their initial state and pre-existing side effects explicitly.

### 11.2. Avoid Mutable Singleton Fixtures

A `static final Order SHARED_ORDER` can be mutated by another test. Use immutable templates cloned with unique IDs so every invocation gets an isolated instance.

### 11.3. Seeding via API vs. Repository?

| Seeding Method | When Appropriate | Notes |
| --- | --- | --- |
| Real API | Verifying full business paths | Slower setup, realistic |
| Repository/SQL | Quickly setting up complex initial states | Must still respect schema/constraints |
| Test builder/factory | Creating meaningful domain states | Watch out for hidden defaults |
| Migration fixture | Upgrade compatibility | Versioned baselines, never mutable DB copies |

Seeding via repository never replaces API/transaction assertions when the test targets the API path. Choose simple fixture setup that preserves the right boundary oracle.

### 11.4. Seed Data Must Commit Before Async Workers Read It

If a test method is `@Transactional`, seeded rows stay uncommitted when a Kafka consumer thread queries them. Commit fixtures in a dedicated setup transaction:

~~~java
transactionTemplate.execute(status -> {
    orderRepository.save(order);
    return null;
}); // transaction committed before publishing the event
~~~

Verify actual app propagation/isolation; never mistake `flush()` for a committed transaction.

## 12. Business Concurrency Tests: Keep Intentional Races Inside the Test

Isolation does not mean serializing every request. Distinguish two forms of concurrency:

- **Suite parallelism:** independent test cases running concurrently without touching each other's data.
- **Scenario concurrency:** multiple actors inside one test deliberately contending on one business resource to test race conditions.

For example, inventory has 5 units and two checkouts each request 4 units. The test fires both requests concurrently within **one `TestScope`**:

~~~java
var start = new CountDownLatch(1);
var pool = Executors.newFixedThreadPool(2);

Future<Response> a = pool.submit(() -> {
    start.await();
    return checkout(tenantId, sku, 4);
});
Future<Response> b = pool.submit(() -> {
    start.await();
    return checkout(tenantId, sku, 4);
});

start.countDown();

Response ra = a.get(10, TimeUnit.SECONDS);
Response rb = b.get(10, TimeUnit.SECONDS);
~~~

Then assert total reserved quantity does not exceed 5, at most one checkout succeeds per contract, and stock never turns negative. Wrap pools in `try/finally` with shutdown, bounded waits, and scoped resources so no threads leak past the test.

### 12.1. Do Not Isolate Two Contending Actors from Each Other

If an oversell test gives each actor its own tenant or database schema, it stops testing shared inventory contention. Both actors must target **the exact same SKU/warehouse/stock row** per domain rules, while that test invocation remains namespaced apart from other tests.

### 12.2. Barriers Beat Staggered Future Submissions

`CountDownLatch`/barriers align start times without guaranteeing both HTTP requests reach the DB transaction simultaneously. When testing exact races, add controlled instrumentation/test hooks at the appropriate boundary and run multiple controlled rounds. Never assume submitting two futures automatically creates exact overlap.

### 12.3. Assert Invariants, Never Assert the Winner

Never assert request A must win; thread schedulers and DB locks decide dynamically. Assert invariants: `reserved quantity <= stock`, never two confirmed reservations exceeding capacity, and loser receives conflict/insufficient-stock per contract.

### 12.4. Verify Isolation Across Concurrent Runs of the Same Race Scenario

Run the oversell test twice concurrently under two distinct `TestScope`s. Each scenario owns its SKU/warehouse/tenant without cross-contamination; inside each scenario, two actors contend on one inventory row. This achieves both suite isolation and genuine concurrency testing.

## 13. Cleanup: Delete Resources Only After Consumers/Workers Relinquish Ownership

Cleanup is part of correctness. Deleting Redis keys or DB rows before background work finishes creates teardown races.

### 13.1. Recommended Cleanup Sequence

~~~mermaid
flowchart TD
    A[Test assertion completed or failed] --> B[Capture bounded failure evidence]
    B --> C[Stop new triggers for this scope]
    C --> D[Await in-flight jobs and consumers]
    D --> E{All owned workers terminal?}
    E -->|No| F[Record cleanup timeout and keep diagnostic state]
    E -->|Yes| G[Delete test-owned Redis keys]
    G --> H[Delete owned Kafka/Rabbit resources]
    H --> I[Delete test-owned DB rows/schema]
    I --> J[Close HTTP stubs and executors]
    J --> K[Verify no residual owned resources]
~~~

Exact ordering depends on the app. For example, if the consumer reads the DB to finish, never delete DB rows before stopping the consumer. If testing consumer shutdown itself, capture evidence and verify termination per contract.

### 13.2. Idempotent Cleanup

Cleanup may run in `@AfterEach`, JUnit extension `close`, or fallback hooks. Make it idempotent: already-absent resources succeed; unowned resources stay untouched; one resource error never skips cleaning the rest. Collect teardown errors separately without masking the primary assertion failure.

### 13.3. Register Resources Immediately Upon Creation

A `TestResourceRegistry` tracks cleanup callbacks per scope:

~~~java
try (TestResourceRegistry resources =
         TestResourceRegistry.forScope(scope)) {
    String topic = resources.createKafkaTopic();
    String schema = resources.createDatabaseSchema();
    String keyPrefix = resources.registerRedisPrefix();

    // Execute test and assertions.
}
~~~

This interface is illustrative. The registry should close in reverse creation order when dependencies require, enforce timeouts, preserve primary test exceptions, and attach suppressed cleanup errors. Never share a static registry across parallel invocations.

### 13.4. Cleanup Timeouts Are Diagnosable Failures

If a consumer fails to stop after 10 seconds, log thread name, group ID, partition assignment, in-flight event ID, and resource namespace. Never kill threads with unsafe deprecated APIs; stop listeners/executors cleanly, interrupt where supported, and await bounded termination. If still hung, fail cleanup/environment and protect subsequent runs from leaked state.

### 13.5. Residual Resource Sweeper

A CI sweeper job can reap resources labeled with `testRunId` after the run finishes or once stale past TTL. The sweeper must:

- Delete only resources carrying harness-issued ownership labels/namespaces.
- Never delete shared containers/topics/schemas of unknown ownership.
- Support dry-run/pre-deletion counts where appropriate.
- Log orphaned resources and why per-test cleanup missed them.
- Never replace per-test cleanup with an end-of-day sweeper.

## 14. Database Isolation and Locking

Not every race is isolated away with namespaces; some require genuine database synchronization tests.

### 14.1. Pessimistic Locking

When the app uses `SELECT ... FOR UPDATE`, create contention across two transactions/threads verifying one waits/observes the right state. Use separate connections; two operations sharing one persistence context/connection cannot test concurrency.

### 14.2. Optimistic Locking

With `@Version`, let two transactions read the same version before updating. Expect one update to succeed and the other to receive optimistic locking failure/retry per contract. Force real transaction overlap; sequential repository calls do not test races.

### 14.3. Unique Constraints and Idempotency

Verify unique constraints like `(tenant_id, idempotency_key)` with two concurrent inserts. Assert one commits and the other receives conflict/idempotent replay per contract. Never rely solely on Java `synchronized`, since multiple app instances/JVMs share no monitor.

### 14.4. Isolation Levels and Visibility

Tests must understand transaction isolation (`READ COMMITTED`, `REPEATABLE READ`, etc.) and snapshot creation timing. A test reading inside an older transaction misses newly committed rows; open a fresh transaction/clear persistence context before asserting. `flush()` sends SQL without committing.

### 14.5. Advisory Locks and Test Ownership

If the app uses PostgreSQL advisory locks, scope lock keys intentionally to the business resource. Unrelated tests must never share advisory lock keys accidentally; conversely, concurrency tests must share the lock key inside one scenario to test mutual exclusion.

## 15. Spring Transactions and Asynchronous Boundaries

### 15.1. Test Transaction Rollback Only Covers the Test-Managed Transaction

Even if a `@SpringBootTest` method carries `@Transactional` and rolls back afterward:

- `REQUIRES_NEW` service transactions commit independently.
- Kafka listener threads run in separate transactions.
- HTTP stubs have already recorded request journals.
- Redis projections have already mutated.
- Schedulers/jobs have committed state.

Therefore tests must perform explicit cleanup outside the DB transaction for all these resources.

### 15.2. Testing Outbox Atomicity

Inject a failure mid-transaction and assert both order and outbox commit or roll back together. Because publishers run post-commit, never assert broker delivery inside the DB transaction; the contract is durable outbox first, relay publish second. For crash-window tests, stop/restart the relay at controlled checkpoints.

### 15.3. Testing After-Commit Listeners

A Spring `@TransactionalEventListener(AFTER_COMMIT)` will not fire unless the transaction commits. Trigger it via the API/service inside a real transaction and await listener effects; never invoke the listener method directly, bypassing the transactional event phase.

### 15.4. Never Let Rollback Erase Data Before Observers Read It

If a test seeds rows in an uncommitted transaction, worker threads cannot see them. If assertions run in a stale persistence context, they see stale entities. Separate setup/trigger/observe transaction boundaries using fresh repositories or cleared entity managers per contract.

## 16. Test Fixture Versioning and Data Reset

Parallel suites need predictable fixtures without sharing mutable snapshots.

### 16.1. Builder- and Scenario-Driven Fixtures

~~~java
OrderScenario scenario = OrderScenario.builder(scope)
    .tenant(scope.tenantId())
    .sku("SKU-BOOK")
    .stock(5)
    .paymentMode(PaymentMode.AUTHORIZED)
    .build();

scenario.seed();
~~~

Scenario builders describe business state while `seed()` writes DB/Redis/topics within the scope. Never auto-publish events inside `seed()` if the test verifies outbox/relay behavior; keep `seedDatabaseState`, `publishInputEvent`, and `awaitProjection` distinct.

### 16.2. Migration Baseline Fixtures

Migration tests require versioned baselines (e.g., schema v12) with small sample datasets. Never reuse a PostgreSQL volume holding leftover migrations from an earlier run. Spin up fresh DBs/schemas or restore checksummed baseline fixtures, run real migrations, and assert data/schema.

### 16.3. Reset Strategies

| Reset Method | Best For | Cautions |
| --- | --- | --- |
| Delete test-owned rows | Shared DB tables | Respect FK ordering and async workers |
| Drop test-owned schema | Schema-per-test/shard | Connection `search_path` hygiene |
| Truncate entire tables | Exclusive DB/container | Never run in parallel shared DBs |
| Restart container | Per-class/per-test isolation | Startup cost and context cache |
| Redis prefix delete | Shared Redis | `SCAN` loop and late writes |
| Topic per test | Kafka | Metadata cleanup |
| Queue per test | RabbitMQ | Consumer/connection lifecycle |

### 16.4. Deterministic Data and Random Seeds

Use fixed seeds for reproducible data generators while keeping namespaces unique. For instance, the same seed generates consistent SKU/quantity patterns under distinct order IDs/`testRunId`s. Store seeds in failure artifacts for replay.

### 16.5. Avoid Implicit Timing and Sequential ID Assumptions

Never depend on `MAX(id)+1`, millisecond timestamps, or test execution order for IDs. Use UUIDs/sequences/DB-generated IDs and store associations inside `TestScope`. Never assert that test A runs before test B under concurrent JUnit/CI.

## 17. Diagnosing Failures Under Parallel Execution

When a suite fails, classify first:

| Category | Symptom | Evidence |
| --- | --- | --- |
| Data collision | Test reads another test's row | `tenant`/`testRunId`/row ownership |
| Cache contamination | Unexpected payload/version | Redis key prefixes + writer IDs |
| Queue cross-consumption | Event ID missing or belongs to another test | Topic/group/partition/offset |
| Late worker write | Row appears after cleanup | Job ID, thread, timestamps |
| Stale context/container | Connection refused to old port | Context ID + container lifecycle |
| Transaction visibility | Consumer misses seeded fixture | Commit timestamps/transaction IDs |
| Resource exhaustion | Widespread timeouts in parallel | CPU/RAM/DB pool/container logs |
| Real business race | Invariant broken by actors on one resource | Transaction timeline/ledger |

### 17.1. Diagnostic Logs Must Carry Scope

Include `testRunId`, `shardId`, `testId`, `tenantId`, `orderId`, `eventId`, `redisPrefix`, and `topic` in structured logs (never logging passwords, tokens, or real PII). Without scope fields, tracing which test wrote an orphan row is guesswork.

### 17.2. Capture Limited Snapshots Before Deleting Anything

On assertion failure, capture bounded read-only snapshots before cleaning up: order/outbox rows, processed events, Redis versions, Kafka offsets, HTTP stub journals, and worker statuses. Never consume messages or reset servers just to "peek".

### 17.3. Preserve First Failures and Attempt History

If a test fails first and passes on rerun, record `FLAKY_RERUN_PASS` rather than overwriting the failure. Keep identical SHAs/configs/resource versions for comparison; reruns on different environments prove nothing about flakiness.

### 17.4. Distinguishing Parallelism Bugs from Production Bugs

Compare isolated runs, same-scope runs, and full parallel suites to localize:

- Fails both isolated and parallel → likely deterministic regression or test defect.
- Passes isolated, fails parallel within same scope → shared state/resource contention or production race.
- Fails only under high DB/broker load → resource capacity/liveness or timing-sensitive bug.
- Fails only when another shard runs → cross-process namespace isolation is incomplete.

These patterns guide investigation rather than proving root cause automatically.

## 18. End-to-End Lab: Concurrent Order Creation and Projection Check

This section applies isolation rules to a scenario in a sample Spring Boot project. Class/repository names are illustrative; adapt to your project's APIs/domain.

### 18.1. Scenario Contract

Input:
- Two parallel test invocations, each with its own `TestScope`.
- Each invocation creates an order via the HTTP API.
- Each order emits an outbox event; consumer updates state and Redis projection.
- Each invocation may resend a duplicate event to test idempotency.

Expected:
- Both orders use distinct IDs/tenant namespaces.
- Each order produces one processed business effect.
- Outbox rows and order rows maintain exact transactional linkage.
- Redis keys never overwrite each other.
- Each read API returns the right tenant/order.
- Invocation A's cleanup leaves invocation B untouched.

### 18.2. Arrange: Initialize `TestScope` and Fixtures

~~~java
TestScope scope = TestScope.create(
    ciRunId, ciShardId, "order-e2e-it");

String orderId = orderFixture.createPendingOrderId(scope);
String eventId = "evt-" + scope.namespace();

testResourceRegistry.register(scope);
~~~

Harness factories generate IDs and record ownership. Never hardcode the same `orderId` across tests. When testing duplicates, replay the same `eventId` within one scope—never share an event ID across invocations.

### 18.3. Act: Call the Real API

~~~java
OrderResponse created = orderClient.createOrder(
    scope.tenantId(),
    new CreateOrderRequest(orderId, "SKU-BOOK", 1),
    Map.of("X-Test-Run-ID", scope.runId()));

assertThat(created.orderId()).isEqualTo(orderId);
assertThat(created.status()).isEqualTo("PENDING");
~~~

If the API generates `orderId` server-side, read it from the response and attach it to scope evidence rather than guessing. If authentication validates tenant claims, supply matching test-only principals/credentials rather than relying on unauthenticated tenant headers.

### 18.4. Wait: Consumer Readiness and Committed Effect

Before publishing a duplicate directly, ensure the test-owned consumer is ready. For outbox-emitted events, await the processed-event ledger containing the event ID and committed order state—never assert right after HTTP 202.

~~~java
await("consumer commits event")
    .atMost(Duration.ofSeconds(20))
    .untilAsserted(() -> {
        assertThat(processedEvents.exists(scope.tenantId(), eventId))
            .isTrue();
        assertThat(orderRepository.findStatus(orderId, scope.tenantId()))
            .contains(OrderStatus.CONFIRMED);
    });
~~~

### 18.5. Assert: Authoritative Source and Projection

~~~java
assertThat(paymentLedger.successfulCharges(scope.tenantId(), orderId))
    .isEqualTo(1);

await("redis projection catches up")
    .atMost(Duration.ofSeconds(10))
    .untilAsserted(() -> {
        OrderView view = orderReadApi.get(scope.tenantId(), orderId);
        assertThat(view.status()).isEqualTo("CONFIRMED");
        assertThat(view.version()).isGreaterThanOrEqualTo(2);
    });
~~~

If cache eventual consistency specifies another SLA, pull the deadline from the contract. Never assert Redis payloads before event processing finishes, and never read another test scope's projection.

### 18.6. Duplicate Event: Verify Exactly-Once Business Effect

Resend the same event ID within the same test scope, await consumer duplicate handling, and assert processed ledger/charge counts did not increase. Under at-least-once delivery, delivery count may exceed one; the invariant under test is that **business side effects** never duplicate.

### 18.7. Teardown: Stop, Capture, Clean Up

In `finally`/extension:
1. Stop new event triggers for the scope.
2. Await in-flight consumers/jobs reaching terminal state or timeout with diagnostics.
3. Capture evidence if the test failed.
4. Delete scope-owned Redis prefixes, topics/groups, and DB rows.
5. Close HTTP stub scenarios and executors.
6. Verify zero residual owned resources.

Never use `FLUSHDB`, truncate shared tables, or delete entire shared topics.

## 19. CI Workflow: Shard Isolation and Aggregate Completeness

A matrix job can partition test lanes by boundary:

~~~yaml
name: integration-parallel

on:
  pull_request:
  merge_group:
    types: [checks_requested]
  push:
    branches: [main]

permissions:
  contents: read

jobs:
  integration:
    strategy:
      fail-fast: false
      matrix:
        shard: [db, api, messaging, cache]
    runs-on: ubuntu-latest
    env:
      CI_RUN_ID: ${{ github.run_id }}
      CI_ATTEMPT: ${{ github.run_attempt }}
      CI_SHARD_ID: ${{ matrix.shard }}
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: "21"
          cache: maven
      - name: Run shard suite
        run: ./mvnw -B -ntp verify -Pci-${{ matrix.shard }}
      - name: Upload reports and ownership manifest
        if: always()
        uses: actions/upload-artifact@v4
        with:
          name: it-${{ github.run_id }}-${{ matrix.shard }}
          path: |
            **/target/failsafe-reports/**
            **/target/it-manifest/**
          if-no-files-found: warn

  aggregate:
    if: ${{ always() }}
    needs: [integration]
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/download-artifact@v4
        with:
          pattern: it-*
          path: evidence
          merge-multiple: true
      - name: Validate expected shards and test IDs
        env:
          MATRIX_RESULT: ${{ needs.integration.result }}
          CANDIDATE_SHA: ${{ github.sha }}
        run: ./ci/aggregate-integration-results.sh
~~~

This example illustrates structure, not a complete production workflow; configure Maven profiles and aggregator scripts per repository. The aggregate step must hold an independent **expected shard set**; `download-artifact` retrieves only uploaded artifacts and cannot prove all matrix jobs completed.

### 19.1. Why `fail-fast: false`?

In integration suites, if the DB shard fails, you still want messaging/cache shards to finish collecting evidence and shorten debug cycles. Meanwhile, the aggregate gate still fails whenever any required shard fails. `fail-fast: false` does not make the suite non-blocking.

### 19.2. Every Shard Needs a Distinct Namespace

Include `CI_SHARD_ID` in `TestScope`. If shards share a PostgreSQL host or remote broker, schemas/topics/groups/cache prefixes must stay distinct. A CI run ID alone is insufficient if all shards share it without a shard component.

### 19.3. Candidate SHA Must Match Across All Shards

Every shard must check out and test the exact same candidate ref/SHA. Never let a job check out latest `main` independently; merge groups must test the merge candidate SHA. The aggregator blocks if any envelope reports a mismatched SHA.

### 19.4. `if-no-files-found: warn` Is Not Permission to Pass

`if-no-files-found: warn` only keeps the upload step from failing prematurely. The aggregate gate must still block when required reports are missing, XML is invalid, or executed test count is 0. Missing artifacts must never be interpreted as "0 failures".

### 19.5. Matrix Lanes Are Not Automatic Class Sharding

The matrix above splits by boundary lane. When partitioning class lists across shards, selectors must generate a deterministic manifest and verify:
- Union of shards equals selected test IDs.
- Zero omitted test IDs.
- Zero duplicate executions outside policy.
- Expected shard count matches actual job outcomes.
- Required logical IDs appear in reports.

## 20. Tuning Parallelism with Metrics

Adding threads can slow suites down if DB pools, broker partitions, or the Docker host saturate.

### 20.1. Metrics to Collect

| Metric | Meaning |
| --- | --- |
| Test queue wait | JUnit/Gradle workers waiting for threads |
| Container startup p50/p95 | DB/Kafka/Redis readiness |
| PostgreSQL active connections | Connection pool saturation |
| Kafka consumer assignment time | Group startup/rebalance overhead |
| Redis command latency | Cache contention |
| CPU/memory/disk I/O | Runner/container pressure |
| Test duration p50/p95 | Runtime regressions |
| Timeout/flaky rate | Scheduling/resource interference |
| Cleanup duration/failures | Worker/resource leaks |
| Residual resources | Isolation/teardown debt |

### 20.2. Step Up Concurrency Incrementally

Suggested rollout:
1. Run sequentially first, enabling namespaces and cleanups.
2. Enable parallel methods within classes free of global state.
3. Enable parallel classes within one JVM.
4. Add multiple JVM forks.
5. Enable CI shards with cross-process namespaces.
6. Scale matrix/parallelism only after measuring capacity.

After each step, compare functional outcomes, first-failure rates, p95 runtimes, and residual resources. If errors rise, pause scaling and diagnose rather than starting at max parallelism.

### 20.3. Do Not Use One Thread Count for Every Lane

DB migration tests may require serial execution in dedicated schemas; API tests scale horizontally; Kafka consumer tests are bounded by partitions; cache tests contend on shared Redis CPU. Tune lane concurrency around each dependency's bottleneck.

### 20.4. Context Reuse and Container Reuse Are Separate Decisions

You can reuse a Spring context while isolating data by test-owned rows; or share a container across distinct contexts. Avoid forcing everything into "reuse all" or "restart all". Define clearly for each resource: who starts it, who references it, who stops it, and when deletion is safe.

### 20.5. When CI Runners Are Overloaded

Reduce shard counts or concurrent containers; never pad Awaitility deadlines indefinitely. If tests explicitly verify load behavior, use bounded capacity budgets; for correctness tests, never let runner contention induce nondeterminism.

## 21. Acceptance Criteria for a Parallel-Ready Suite

Mark a suite parallel-ready only when:

- Every test owns stable IDs, scope, and ownership metadata.
- Mutable DB/cache/queue resources are namespaced or intentionally serialized.
- Zero global cleanup can damage sibling tests.
- Async fixtures commit at the right boundary.
- Consumer/job readiness and completion emit observable signals.
- Spring context and container lifecycles align.
- Total concurrency across JUnit, Maven/Gradle, and CI is accounted for.
- Failures capture correlation IDs and first-failure evidence.
- Cleanup awaits workers, is idempotent, and enforces bounds.
- Expected shards/reports/logical IDs aggregate completely.
- Both isolated runs and full parallel runs pass.
- Zero residual rows/keys/topics/workers remain after runs.
- Performance and flake metrics remain within policy thresholds.

### 21.1. Repeat Tests to Expose Noise, Never Just Count Passes

A test can pass 100 times alone yet fail inside the full suite. Stress-test/repeat under true parallel conditions, saving seeds, unique namespaces, and first-failure evidence. Repetition is a discovery tool, not a replacement for causal fixes.

### 21.2. Ensure the Suite Has No Hidden Order Dependencies

Run classes in multiple randomized orders (where framework-supported) to surface ordering assumptions. Never write test B assuming test A seeded data; every test or explicitly owned scenario group sets up its own state.

### 21.3. Verify Shutdown After Failure Paths

Run a deliberately failing scenario on a test branch, verifying consumer/executor/container cleanup runs cleanly and the next shard sees zero stale data. Teardown is proven only when failure paths are tested alongside happy paths.

## 22. Spring TestContext: Caching Contexts Without Stale Dependencies

Spring TestContext caches `ApplicationContext` instances to save startup time. Helpful as this is, it creates a lifecycle coupling: cached contexts can keep DataSource/Kafka/Redis connections pointing at stopped containers.

### 22.1. Context Cache Keys and Dynamic Properties

Two test classes with matching configs reuse one context. If dynamic properties vary container host/port without updating the Spring cache key properly, the context points at stale endpoints. Never swap container instances behind an already-initialized context without aligning cache lifecycles.

### 22.2. Per-Suite Container Pattern

~~~java
@Testcontainers
@SpringBootTest
class OrderEventIT {

    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");

    @Container
    static final KafkaContainer kafka =
        new KafkaContainer(
            DockerImageName.parse("apache/kafka-native:3.8.0"));

    @DynamicPropertySource
    static void properties(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", postgres::getJdbcUrl);
        registry.add("spring.datasource.username", postgres::getUsername);
        registry.add("spring.datasource.password", postgres::getPassword);
        registry.add("spring.kafka.bootstrap-servers",
            kafka::getBootstrapServers);
    }
}
~~~

Illustrative snippet: verify Testcontainers Kafka images/modules against your project versions. `static @Container` normally ties lifetimes to the class; when Spring TestContext caches contexts across classes, containers may stop after the first class while the context stays cached. A shared suite needs singleton containers managed outside class lifecycles or explicit context eviction—never mix lifecycles arbitrarily.

### 22.3. Singleton Container Patterns Need Explicit Shutdown

One approach uses a JVM-lifecycle test infrastructure singleton starting containers before Spring contexts and stopping them after the suite finishes. Conditions:

- No individual test may stop the shared container.
- Dynamic properties bind after containers start.
- All test classes use identical immutable endpoints.
- On suite shutdown, Spring contexts close cleanly in controlled order.
- CI job termination cleans up containers without relying solely on `@AfterAll` in hard-kill scenarios.

### 22.4. When to Use `@DirtiesContext`?

`@DirtiesContext` evicts/closes the cached context, useful when a test intentionally mutates a singleton bean or global context state. Overuse slows startup severely. It does **not** automatically clean DB/Kafka/Redis data and cannot cure shared-resource contamination. Prefer test-owned data and explicit bean state resets.

### 22.5. Parallel Tests and Mutable Spring Beans

Singleton beans are shared across request threads. Production services must be thread-safe; tests should likewise avoid mutating `@MockBean`/shared configurations across parallel classes sharing a context. Stateful test fakes must key state by test scope or run in isolated contexts.

## 23. Testcontainers: Choosing Lifecycle by Resource Scope

| Pattern | Container Lifecycle | When Suitable | Risk |
| --- | --- | --- | --- |
| Per-method | Each test invocation | Maximum isolation, tiny suites | Prohibitive startup cost |
| Per-class static | Single class | Dedicated to class, no stale contexts | Dangerous across cross-class context reuse |
| Per-shard | One stack per worker/shard | Parallel CI with scoped schemas/namespaces | Shared intra-shard state |
| Per-suite singleton | Whole JVM | Local/CI suites with unified context | Needs explicit context/shutdown management |
| Remote shared test service | Multiple jobs | Heavy dependencies, managed service | Namespace/permissions/network coupling |

### 23.1. Container Readiness Must Match the Service Contract

An open port does not mean database migrations finished or Kafka listeners have partition assignments. Use appropriate service wait strategies/health checks and expose application readiness signals. `container.isRunning()` only indicates the container process is alive.

### 23.2. Networks and Dynamic Ports

Never assume fixed host ports for containers. Retrieve mapped ports post-startup and bind via Spring properties. When running tests concurrently, let Testcontainers/OS assign dynamic ports. Container network aliases help containerized apps talk cleanly, keeping networks/resources scoped per run/shard.

### 23.3. Container Reuse and Mutable State

Container reuse speeds up local development, yet DB/Redis/Kafka state lingers across runs. Shared CI runners must not enable reuse indiscriminately. If using reusable containers, make cleanup/test namespaces and schema migrations deterministic—never treat a cached mutable database volume as a fresh integration environment.

### 23.4. Pin Reproducible Image Versions

Pin image versions/digests per policy. Never use `latest`, which causes two shards on the same commit to pull different broker versions mid-run. Log container images, JDK, DB versions, and Testcontainers versions in failure metadata.

### 23.5. Resource Limits and Cleanup

A single shard may run PostgreSQL, Kafka, Redis, and the app context simultaneously. Enforce CPU/memory budgets, log caps, and timeouts. On failure, capture bounded logs before stopping; clean up test-owned containers/networks/volumes. CI runners need out-of-process orphan reaping if killed mid-job so dead containers do not fill disk.

## 24. JUnit 5 Parallel Execution: Layering Carefully and Auditing Shared State

JUnit Jupiter parallel execution is configured in `junit-platform.properties`:

~~~properties
junit.jupiter.execution.parallel.enabled = true
junit.jupiter.execution.parallel.mode.default = concurrent
junit.jupiter.execution.parallel.mode.classes.default = concurrent
junit.jupiter.execution.parallel.config.strategy = fixed
junit.jupiter.execution.parallel.config.fixed.parallelism = 4
junit.jupiter.execution.parallel.config.fixed.max-pool-size = 4
~~~

This is a starting point, not universally optimal. Effective parallelism multiplies across Surefire/Failsafe forks, Gradle workers, and CI shards. Four forks × 4 JUnit threads × 4 shards yields up to 64 concurrent test invocations (plus application worker threads).

### 24.1. Resource Locks for Genuinely Shared Resources

JUnit `@ResourceLock` serializes tests accessing a global resource:

~~~java
@ResourceLock(
    value = "shared-test-broker-admin",
    mode = ResourceAccessMode.READ_WRITE
)
class BrokerAdminConfigurationIT {
    // Tests that modify broker-wide configuration.
}
~~~

Locks apply only within the JUnit engine/plan coordinating them—never across separate JVMs or CI jobs. Never abuse resource locks as a substitute for data namespacing. A test writing its own Redis key should not lock all of Redis.

### 24.2. `@Execution(SAME_THREAD)` Does Not Lock Across Processes

`@Execution(SAME_THREAD)` serializes within a specific JUnit execution scope, yet sibling CI shards still run concurrently. If tests mutate shared database tables, isolate the resource or apply cross-process database locks—never assume the annotation locks the whole pipeline.

### 24.3. Test Instance Lifecycle

`PER_METHOD` creates a fresh instance per method, curbing shared instance-field leaks. `PER_CLASS` shares one instance (allowing non-static `@BeforeAll`), requiring thread-safe fields when methods run concurrently. Never store `currentOrderId` in a shared field on a concurrent `PER_CLASS` test class.

### 24.4. Parallelism Can Expose Real Production Races

If two requests racing to reserve stock oversell, parallel tests help expose the bug. Never serialize every concurrency test just to make CI green. Distinguish **test contamination** (unrelated tests accidentally sharing fixtures) from **business concurrency scenarios** (multiple actors intentionally targeting one resource per requirements). Preserve concurrency inside the latter.

### 24.5. Cap Concurrency by Dependency Capacity

One test may open 10 JDBC connections and 3 Kafka consumers. Scaling the JUnit pool from 4 to 16 can exhaust DB pools or container memory. Size concurrency to connection pools, broker partitions, CPU/RAM/disk, and p95 startup times—not CPU core count alone.

## 25. Maven/Gradle and CI: Preventing Uncontrolled Parallelism Multiplication

Parallelism multiplies across layers:

~~~text
CI matrix:  4 shards
Maven forkCount: 2 per shard
JUnit pool: 4 per fork
Potential test invocations: 4 × 2 × 4 = 32
~~~

If each invocation opens 2 consumers, that is 64 active consumers. Budget capacity and resource ownership accordingly.

### 25.1. Maven Failsafe/Surefire

Configure fork/thread parameters deliberately. Never crank up `forkCount`, plugin `parallel`, and JUnit thread pools simultaneously without measuring. `reuseForks` affects static state/container reuse; spawning a fresh fork does not grant a new database namespace if scopes rely solely on global env vars.

### 25.2. Gradle Workers

Gradle `maxParallelForks` launches multiple test JVMs. Test data isolation must cross process boundaries; in-JVM static maps/locks do not synchronize across JVMs. CI must inject `CI_SHARD_ID` and process/worker identifiers so namespaces never collide.

### 25.3. CI Sharding

Partition tests by duration or stable hashes, ensuring manifests prove shard union equals all selected tests with zero dropped shards. Give each shard its own DB schema/topic/Redis namespace or test-owned IDs; never share consumer groups across jobs.

### 25.4. Expected Shard Manifest

~~~json
{
  "runId": "ci-485",
  "candidateSha": "abc123",
  "expectedShards": ["db-0", "api-1", "messaging-2", "cache-3"],
  "requiredLogicalTests": [
    "order-commit-it",
    "consumer-replay-it",
    "projection-convergence-it"
  ]
}
~~~

The aggregator must block if `messaging-2` is missing, XML is malformed, SHA differs, or a required logical ID is absent—never aggregate only whatever reports happened to upload.

### 25.5. Distinct Report Paths

Name artifacts with run/shard/lane/module identifiers, e.g., `it-ci485-messaging-2`. Never let two jobs write to a shared workspace/network volume or upload colliding artifact names that overwrite one another. Aggregate reports should link directly to raw reports and attempt histories.

## 26. Deterministic Synchronization: Readiness, Barriers, and Bounded Polling

Asynchronous tests must never guess durations with sleeps. Identify the causal milestones:

~~~mermaid
sequenceDiagram
    participant T as Test
    participant API as Order API
    participant DB as PostgreSQL
    participant K as Kafka
    participant C as Consumer
    participant R as Redis
    T->>API: POST /orders (unique scope)
    API->>DB: INSERT order + outbox
    DB-->>API: COMMIT
    API-->>T: 202 + orderId
    Note over T,K: Wait for test-owned consumer readiness
    DB->>K: Outbox relay publishes event
    K->>C: Deliver event
    C->>DB: Commit processed-event + order state
    C->>R: Update projection version
    T->>DB: Poll committed order state
    T->>R: Poll projection version
    T->>T: Assert invariant before deadline
~~~

### 26.1. Distinguishing Readiness from Completion

- Container running: container process is alive.
- Service ready: health/readiness contract satisfied.
- Kafka listener assigned: consumer holds partitions.
- Producer acknowledged: broker accepted record.
- Consumer committed: business transaction/processed ledger committed.
- Projection converged: Redis/read API reflects required version.

Tests must wait for the exact milestone they assert. Never substitute `producer acknowledged` for `consumer committed`.

### 26.2. Awaitility with Finite Timeouts

~~~java
await("order becomes CONFIRMED")
    .atMost(Duration.ofSeconds(15))
    .pollInterval(Duration.ofMillis(200))
    .untilAsserted(() ->
        assertThat(orderRepository.findStatus(orderId, tenantId))
            .contains(OrderStatus.CONFIRMED));
~~~

Base deadlines on CI p95/p99 latencies and business SLAs—never expand them infinitely to mask liveness regressions. On timeout, log the last observed state, attempt count, and correlation IDs.

### 26.3. Pre-Publish Barriers

For Kafka, await listener partition assignment/position before publishing when tests require immediate consumption. For HTTP stubs, confirm port bind and scenario registration. For scheduled workers, await job lease/worker readiness. Barriers must reflect real application state, never a fixed sleep.

### 26.4. Monotonic Time for Elapsed Deadlines

Use Awaitility/monotonic elapsed clocks for timeouts, and UTC `Instant` for audit timestamps. Wall clocks shift under NTP/DST; never compute elapsed durations by subtracting `LocalDateTime.now()`. Inject `Clock` explicitly for business time.

### 26.5. Negative Assertions Must Know Processing Finished

Asserting "no payment charge" immediately after a request can pass simply because the worker has not run yet. Wait for a terminal/rejected marker or contracted processing window before checking provider ledgers and DB side effects. Never treat "not seen within 100ms" as negative proof.

## 27. Failure Drills: Deliberately Injecting Interference to Prove Isolation

A suite is parallel-ready only after testing failure paths, not just happy paths.

### Drill A — Redis Key Collision

Create two distinct `TestScope`s with identical business order IDs. Write different payloads to both cache keys concurrently, clean up scope A, and verify scope B's key remains intact.

**Expected:** prefixes differ; cleaning A never deletes B.

### Drill B — Kafka Cross-Consumption

In a sandbox, share one topic/group between two consumers, send tagged events, and observe partition assignment/cross-consumption. Then switch to isolated topic/group namespaces and re-run.

**Expected:** contamination reproduces cleanly; isolation eliminates cross-consumption. Never run against production brokers or real data.

### Drill C — Worker Writes Post-Cleanup

Build a slow latched worker. Trigger a job and deliberately run cleanup early to observe late writes; fix with a terminal-state barrier and residual-row verification.

**Expected:** cleanup waits until owned workers are terminal; timeouts emit diagnostics.

### Drill D — Spring Context Pointing to a Stopped Container

Combine a cached Spring context with a class-scoped Testcontainer. Run class A then class B to observe stale connections. Fix via per-suite containers or matching context lifecycles.

**Expected:** no cached context keeps connections to a stopped container.

### Drill E — JUnit Parallel Exposing a Global Field

Create a `PER_CLASS` test class with a mutable `orderId` field and run methods concurrently. After reproducing corruption, move state into per-invocation `TestScope`/parameter injection.

**Expected:** zero shared mutable test data; intra-test business concurrency stays intact.

### Drill F — Missing Shard

Intentionally cancel one matrix job before uploading reports. The aggregator receives three of four reports.

**Expected:** `MISSING_SHARD`, aggregate gate fails; never mark the suite passing from partial reports.

### Drill G — Duplicate Event

Send the same event ID twice to a test-owned topic. Inspect processed ledger and payment provider ledger.

**Expected:** two transport deliveries yield one business effect per idempotency contract.

### Drill H — Uncommitted Async Fixture

Seed a row inside a test-managed transaction, publish an event pre-commit, and observe the consumer missing it. Fix setup to commit fixtures before triggering.

**Expected:** workers run only against fixtures committed and visible to independent transactions.

### Drill I — Resource Contention

Raise JUnit threads from 2 to 8; measure DB pool wait, Kafka assignment time, container startup p95, and timeout rates. Tune concurrency to dependency capacity.

**Expected:** pick parallelism from measured data, not the highest thread count.

### Drill J — Failure-Path Cleanup

Fail an assertion mid-test; verify evidence captures pre-cleanup, workers stop, registries close, and the subsequent test sees zero stale data.

**Expected:** teardown functions properly even when assertions throw.

## 28. Comprehensive Practice Exercises

Each exercise requires submitting a **TestScope design, isolation boundary, synchronization, oracle, cleanup plan, and expected CI evidence**.

### Exercise 1 — Two Tests Both Creating `ORD-1001`

Two classes run concurrently using identical hardcoded order IDs.

**Requirement:** design unique IDs/tenant scopes.

**Hint:** per-invocation `TestScope`, ID factory, ownership metadata.

### Exercise 2 — Redis Cleanup Breaking Another Test

Test A runs `FLUSHDB`; Test B is asserting cache projections.

**Requirement:** fix cleanup and prove isolation.

**Hint:** per-test prefixes, `SCAN`/`UNLINK` owned keys, wait for workers to settle.

### Exercise 3 — Kafka Event Consumed by Another Test

Two tests share a topic/group; one receives the wrong message.

**Requirement:** design topic/group isolation and readiness.

**Hint:** per-test or per-shard topics, per-test groups, listener assignment barriers.

### Exercise 4 — Producer ACKs While Consumer Is Unready

Producer sends successfully while consumer with `auto.offset.reset=latest` lacks partition assignment.

**Requirement:** build deterministic synchronization.

**Hint:** listener/group readiness signal; never rely solely on open ports.

### Exercise 5 — `@Transactional` Fixture Invisible

Test seeds an order inside a transaction and publishes before commit.

**Requirement:** fix the transaction boundary.

**Hint:** commit fixtures via `TransactionTemplate`/API before publishing; assert in a fresh transaction.

### Exercise 6 — Worker Writes After `@AfterEach`

A background scheduled job writes to the DB post-cleanup.

**Requirement:** design worker lifecycle and teardown.

**Hint:** job ID, terminal state, bounded await, stop/revoke leases before deleting rows.

### Exercise 7 — Stale Spring Context Datasource

Per-class Testcontainers stops the container while the Spring context stays cached.

**Requirement:** pick a sound lifecycle.

**Hint:** suite-singleton container or context eviction; never mix per-class containers with cross-class cached contexts.

### Exercise 8 — `PER_CLASS` Shared Field

A test class uses a `currentOrderId` field across concurrent methods.

**Requirement:** design scope-safe state.

**Hint:** `PER_METHOD` or per-invocation parameter/`ExtensionContext` store; never static mutables.

### Exercise 9 — Oversell Scenario

Stock holds 5 units; two requests concurrently check out 4 units.

**Requirement:** preserve intra-scenario concurrency while isolating the suite.

**Hint:** share SKU within one `TestScope`; give other scenarios distinct `TestScope`s; assert `reserved <= stock`.

### Exercise 10 — Optimistic Locking

Two transactions read the same version before updating.

**Requirement:** force overlap and verify outcomes.

**Hint:** two connections/transactions, barrier, assert one success and conflict/retry per contract.

### Exercise 11 — Testing Outbox Atomicity

A failure occurs after order insert yet before outbox insert.

**Requirement:** prove both-or-neither.

**Hint:** transaction rollback, PostgreSQL read on independent connection; distinguish post-commit relay publishing.

### Exercise 12 — Duplicate Kafka Delivery

Consumer receives the same event ID twice after restart.

**Requirement:** verify exactly-once business effect.

**Hint:** processed-event ledger/provider ledger; never assert the broker delivers only once.

### Exercise 13 — HTTP Stub Journal Reset

Two tests share MockWebServer/WireMock; one resets requests.

**Requirement:** isolate scenarios and request journals.

**Hint:** per-test servers or correlation IDs/namespaces; reset only test-owned resources.

### Exercise 14 — Fixed Port Collision

Multiple tests bind `localhost:8089`.

**Requirement:** design dynamic port binding.

**Hint:** port 0/server-assigned ports, inject dynamic Spring properties post-startup.

### Exercise 15 — Missing Shard Report

CI plan lists db/api/messaging/cache; the messaging artifact never uploads.

**Requirement:** aggregator decision.

**Hint:** expected shard manifest, candidate SHA, missing report = FAIL.

### Exercise 16 — 64 Concurrent Test Invocations

4 shards × 2 Maven forks × 8 JUnit threads.

**Requirement:** assess resource impact and tune.

**Hint:** calculate total concurrency, DB connections, consumers, Docker RAM/CPU, measure p95.

### Exercise 17 — Cleanup Fails After Assertion Failure

Assertion fails; consumer refuses to stop and Redis keys remain.

**Requirement:** preserve primary failure, capture evidence, record suppressed cleanup failure.

**Hint:** idempotent cleanup, bounded stop, preserve first failure, labeled residual sweeper.

### Exercise 18 — Monotonic Cache Version

DB at version 4, Redis at version 5 from a valid replayed event; test asserts `== 4`.

**Requirement:** align oracle with contract.

**Hint:** `version >= 4` and consistent payload rather than strict equality once projections advance.

### Exercise 19 — RabbitMQ Queue Consumed by Observer

Test uses `basicGet` to inspect messages, starving the application consumer.

**Requirement:** design a non-destructive observer.

**Hint:** DB effects/ledgers, management API metadata, or independent queue taps—never steal messages from the main queue.

### Exercise 20 — CI Shards Sharing One Schema

Two jobs share a PostgreSQL schema and truncate tables during cleanup.

**Requirement:** choose schema-per-shard or row-level ownership.

**Hint:** unique schemas/`search_path` or `test_run_id` filters; connection pools must reset schema state.

### Exercise 21 — Passes Isolated, Fails Parallel

**Requirement:** build a diagnostic plan.

**Hint:** audit shared static fields, DB rows, cache keys, groups/topics, late workers, context lifecycles, and resource capacity.

### Exercise 22 — Fixed Sleep Masking a Race

Test calls `Thread.sleep(5000)` then asserts order `CONFIRMED`.

**Requirement:** switch to readiness/polling.

**Hint:** consumer assignment barriers, bounded Awaitility, committed-state oracles, timeout diagnostics.

### Exercise 23 — Container Reuse Retaining Old State

Local test passes on stale Redis/Postgres data from prior runs; CI fresh containers fail.

**Requirement:** build deterministic fixtures/resets.

**Hint:** test-owned namespaces, fresh schemas/migration baselines, never rely on cached mutable volumes.

### Exercise 24 — Tests Sharing a Tenant

Two tests share one tenant and query `findFirstByStatus(PENDING)`.

**Requirement:** eliminate ambiguous queries.

**Hint:** unique tenant/order IDs and repository queries scoped by exact IDs.

### Exercise 25 — `TestScope` ID Hash Collision

Harness uses `String.hashCode` to shorten namespaces.

**Requirement:** strengthen uniqueness and replayability.

**Hint:** UUID/random tokens + recorded seeds; validate length/character constraints of Redis/Kafka/DB identifiers.

### Exercise 26 — Testcontainers Readiness Checking Only `isRunning`

PostgreSQL container is running yet migrations haven't completed.

**Requirement:** add real readiness checks.

**Hint:** JDBC health/readiness, migration completion, Spring context readiness—never infer from container state alone.

### Exercise 27 — JUnit Resource Lock Fails to Lock CI Jobs

Two CI shards modify broker config concurrently; `@ResourceLock` fails to stop interference.

**Requirement:** design cross-process isolation.

**Hint:** per-shard brokers/topics/configs or distributed locks with owners/leases; annotations work only inside one JUnit engine.

### Exercise 28 — Wrong Eventual Consistency Assertion

Test checks Redis immediately after HTTP 202.

**Requirement:** establish causal checkpoints and deadlines.

**Hint:** outbox commit → broker publish → consumer commit → projection version; bounded polling.

### Exercise 29 — Worker Continues Processing After Test Cancellation

CI job cancels while a background worker on a shared service keeps running.

**Requirement:** design run leases and a sweeper.

**Hint:** `testRunId` propagation, cancellation hooks, lease expiration, resource labels, never clean up while owner remains active.

### Exercise 30 — Selecting Isolation Strategies for 4 Resources

Shared PostgreSQL, shared Redis, shared Kafka, per-class HTTP stub.

**Requirement:** draft an ownership/lifecycle/cleanup table.

**Hint:** schemas/tenant rows per shard/test; Redis prefix per invocation; topics/groups per test/shard; stub scenarios per test, dynamic port per class.

## 29. Checklist Before Enabling Parallel Suites in CI

### 29.1. Scopes and IDs

- [ ] Every test invocation gets a unique `TestScope`.
- [ ] Includes run ID, shard ID, logical test ID, and invocation ID.
- [ ] Tenant/order/event/job IDs are never hardcoded and shared.
- [ ] Test seeds and namespaces are logged in failure evidence.
- [ ] Mutable state never lives in static/shared fields.
- [ ] Scope propagates across HTTP, DB, brokers, caches, and background jobs.
- [ ] Business concurrency actors share resources properly inside one scenario.
- [ ] Distinct test suites never accidentally share business IDs.

### 29.2. PostgreSQL and Transactions

- [ ] Explicit choice of database/schema/tenant/row isolation.
- [ ] Never wipe entire tables on shared DBs.
- [ ] Schema/`search_path` safely bound/reset across connection pools.
- [ ] Query assertions filter by exact tenant/order/test IDs.
- [ ] Fixtures commit before async workers need to read them.
- [ ] Understood that test-managed rollbacks do not undo Kafka/Redis/HTTP side effects.
- [ ] Pessimistic/optimistic locking tests use separate transactions/connections.
- [ ] Migration fixtures have explicit baselines/versions.
- [ ] `flush` is never confused with `commit`.
- [ ] Cleanup follows ownership and foreign-key ordering.

### 29.3. Redis, Kafka, and RabbitMQ

- [ ] Redis keys use per-test/per-scope prefixes.
- [ ] Zero `FLUSHALL`/`FLUSHDB` on shared instances.
- [ ] `SCAN`/`UNLINK` cleanup touches only owned keys after workers settle.
- [ ] TTL tests enforce bounded waits and distinguish server vs. business clocks.
- [ ] Kafka topics/groups/partition offsets are properly namespaced.
- [ ] Consumer assignment/readiness verified before publish when required.
- [ ] Producer ACK is never confused with consumer business commit.
- [ ] Observers never steal partitions/queues from app consumers.
- [ ] Duplicate delivery tests verify business effect idempotency.
- [ ] RabbitMQ queues/exchanges/bindings define clear owners/lifecycles.
- [ ] Poison/requeue tests use isolated queue/consumer scopes.
- [ ] Topic/queue cleanup never deletes another test's resources.

### 29.4. HTTP Stubs, Workers, and Fixtures

- [ ] Stub request journals/scenarios carry correlation IDs.
- [ ] Never reset global stub state while other tests run.
- [ ] Servers use dynamic ports under parallel execution.
- [ ] Provider simulators track attempts separately from successful business effects.
- [ ] External production endpoints/credentials are never invoked.
- [ ] Fixture factories take `TestScope`; no shared mutable singletons.
- [ ] Named fixtures clearly convey initial business state.
- [ ] Async setup/trigger/observe transaction boundaries are explicit.
- [ ] Background jobs carry job IDs and terminal states.
- [ ] Workers stop/await completion before cleanup.
- [ ] Scheduler tests use `Clock`/hooks instead of fixed sleeps.

### 29.5. JUnit, Spring, and Testcontainers

- [ ] JUnit parallelism rolled out incrementally and measured.
- [ ] `PER_CLASS` mutable fields audited for thread safety.
- [ ] `ResourceLock` not mistaken for a cross-process lock.
- [ ] Surefire/Failsafe forks × JUnit threads × CI shards accounted for in total.
- [ ] Spring context cache/lifecycle aligns with container lifecycles.
- [ ] `DirtiesContext` used sparingly where needed, never as data cleanup.
- [ ] Singleton beans hold zero test-scoped mutable state.
- [ ] Testcontainers image versions/digests are pinned.
- [ ] Readiness verifies service/migrations/listeners, not just `isRunning`.
- [ ] Container networks/ports are dynamic and per-run scoped.
- [ ] Container reuse never carries stale mutable data across CI runs.
- [ ] Resource limits/cleanup/orphan sweepers follow explicit policies.

### 29.6. CI, Evidence, and Reporting

- [ ] CI run/attempt/shard IDs injected into tests.
- [ ] Shard partition manifests verify union equals selected tests.
- [ ] Expected shard set maintained independently of received reports.
- [ ] Candidate SHA matches across all shards.
- [ ] Artifact names include run/shard/lane/module.
- [ ] Missing shards/reports, invalid XML, or 0 tests fail the gate.
- [ ] JUnit XML and raw failure evidence are preserved.
- [ ] First failure is never overwritten by a passing rerun.
- [ ] Correlation IDs tie tests to DB/Kafka/Redis/HTTP stubs.
- [ ] Failure snapshots are read-only, bounded, and sanitized.
- [ ] Cleanup failures are logged separately without hiding assertion failures.
- [ ] Aggregate reports include attempt history and missing IDs.

### 29.7. Rollout and Operations

- [ ] Sequential baseline established before enabling parallelism.
- [ ] Parallel methods/classes enabled within one JVM first.
- [ ] Forks/shards expanded only after cross-process namespaces are ready.
- [ ] Failure drills and deliberate cancel/missing-shard scenarios tested.
- [ ] Stress-tested across the full parallel suite, not merely isolated repeats.
- [ ] Measured p50/p95 durations, container startups, DB pools, memory, and flake rates.
- [ ] Rollback path to bounded parallelism ready if instability rises.
- [ ] Never inflate timeouts infinitely to mask races/readiness bugs.
- [ ] Test isolation preserves intra-scenario business concurrency coverage.
- [ ] Zero residual DB rows, cache keys, topics, queues, or workers after runs.

## 30. Summary

**Safe parallel suite execution starts with resource ownership, not cranking up thread counts.** Every test needs an isolated scope for its data and mutable resources; database rows, tenants, Redis keys, Kafka topics/groups, RabbitMQ queues, HTTP stub journals, and background jobs all require matching namespaces, lifecycles, and cleanups.

Within a single test, concurrency must still be preserved whenever business rules pit two actors against the same inventory, idempotency key, or database row. Cross-test isolation must never erase real race conditions the system needs to handle. Fixtures must commit before async workers run, consumer readiness must precede triggers, and tests must assert only after business effects commit. Producer ACK, container running, and HTTP 202 are distinct checkpoints, never interchangeable.

Spring TestContext caches, Testcontainers lifecycles, JUnit thread pools, Maven/Gradle forks, and CI shards form one integrated system. Namespaces must cross process boundaries; cleanup must await workers, delete only owned resources, and preserve first-failure evidence. CI aggregation must verify expected shards and test IDs so missing reports never pass silently.

Enable parallel execution step by step, measure resource capacity and flakiness, run both isolated and full parallel suites, and raise concurrency only when evidence confirms determinism. The goal is not merely shrinking runtime from 38 to 13 minutes; the goal is ensuring **every test runs concurrently, observes its own exact business state, never corrupts another test's state, and leaves actionable evidence whenever something breaks**.
