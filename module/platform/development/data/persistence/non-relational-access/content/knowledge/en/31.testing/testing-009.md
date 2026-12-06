# Testing TTL, Expiration, and Eventual Consistency with Bounded Waits

> **Scope:** Testing a Java system accessing NoSQL when records have a time-to-live (**TTL**) or reads are synchronized asynchronously under **eventual consistency**. The focus is writing tests faithful to each datastore's semantics, with explicit bounded wait times, clear failure diagnostics, and stable CI execution.

## 1. Why Must Time and Consistency Be Tested Separately?

For synchronous queries on an already-updated single source, ordinary tests can write data and read it back immediately to compare results. In NoSQL architectures, however, two realities often break that pattern:

- **TTL:** data has an expiration deadline, yet the moment reads begin rejecting it and the moment the system physically reclaims it may differ.
- **Eventual consistency:** a write acknowledged at the primary source may not appear immediately in caches, replicas, search indexes, or read models. Reading too early yields stale results; waiting indefinitely hangs the test suite.

Within **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS**, Java applications must properly test the behavior of Redis (key-value), MongoDB (document), Cassandra (wide-column), and Neo4j (graph), while accounting for drivers, read/write commands, consistency, indexes, partitioning, retries, and operational faults.

**Goal:** replace assumptions like "wait a few seconds and it's probably done" with an explicit contract: *what state must be observed, when measurement starts, how much delay is allowed, how often to re-check, and how to fail if the budget expires*.

### Running Scenario

A Java service handles commands to create login sessions and orders:

1. Store login sessions in Redis with a 3-second TTL. Once expired, the API must reject the stale session.
2. Store session metadata with `expiresAt` in MongoDB; a TTL index cleans up expired documents in the background.
3. Store a temporary record in Cassandra with a TTL; after expiration, reading by key no longer returns the value.
4. Write an order to the primary source, then emit an event to update a read model (such as MongoDB or a lookup model in Neo4j). The read model may lag behind the write source, yet must converge within the service's committed timeframe.

These four cases require distinct tests. Specifically, a Redis test checking "reading the key returns nothing" is not equivalent to a MongoDB test checking "the document was physically deleted by the TTL monitor," and both differ from "the replica received the latest write."

## 2. Distinguishing Commonly Confused Concepts

| Concept | Meaning in testing | Appropriate evidence |
|---|---|---|
| **TTL configured** | A record/key carries the configured lifetime | TTL/remaining TTL or `expiresAt` field at the store |
| **Logical expiration** | Application must not return/accept expired data | API rejects token; query filters `expiresAt > now` |
| **Storage expiration** | Engine treats the value as expired and omits it from matching reads | Redis `GET` returns nil; Cassandra reads expired cell as absent |
| **Physical cleanup** | Background data, tombstones, or records actually reclaimed | Cleanup/compaction/TTL monitor state; never inferred from a single `GET` |
| **Read-after-write** | A read immediately following a write sees the written version | Demand only when the read/write mechanism guarantees it |
| **Eventual consistency** | When updates stop under healthy operation, replicas eventually converge | Poll until target version appears within a test budget |
| **Test timeout** | Limit on how long the test waits for a state before failing | Fixed deadline, failure message reporting last observed state and elapsed time |

**Timeline milestones to record:**

```text
t0: write command succeeds / acknowledgement received
  |
  +---- tExpire: expires per TTL contract
  |       |
  |       +---- tCleanup: engine/worker physically reclaims (may be later)
  |
  +---- tVisibleReplica: new version appears in read model
                  |
                  +---- deadline = t0 + allowedPropagationDelay
```

`tVisibleReplica` does not have to occur before or after `tExpire`: they are independent mechanisms. If an event arrives after the data has expired, the read model must follow business rules rather than accidentally resurrecting stale data.

**Key point:** eventual consistency is a convergence property when a system operates under its designed assumptions; the term itself **does not promise** any hard millisecond bound. Wait budgets such as 2 seconds or 10 seconds in tests are **product SLOs/acceptance criteria**, not universal guarantees of every NoSQL store.

## 3. Turning Business Requirements into Test Contracts

Before writing `await()` or `sleep()`, lock down the start condition, success condition, wait threshold, and observation scope.

| Scenario | Start condition | Acceptance condition | Example max wait |
|---|---|---|---|
| Redis cache | `SET ... EX 3` returns success | Initial value readable; after expiry `GET` returns null and API rejects | 6 seconds after write |
| MongoDB TTL – logical | Document has fixed `expiresAt` | API stops returning document at expiry instant, even before cleanup | Can use mocked `Clock`, no sleeping |
| MongoDB TTL – cleanup | TTL index ready and document past expiry | Document actually disappears after TTL monitor sweep | Separate integration budget, wide enough and configurable |
| Cassandra TTL | Insert succeeds with configured TTL | Temporary column no longer returned after expiry; do not demand instant compaction | TTL + processing margin |
| Projection/replica | Primary write completes; event accepted for emission | Reading along the real eventual path sees the **new version** | Propagation SLO, e.g., 5 seconds |
| Delete propagation | Delete at source confirmed | Read model no longer exposes deleted entity | Delete SLO, e.g., 5 seconds |

Values like **3/5/6 seconds are illustrative** and must come from product contracts and environmental realities. Wait limits must be generous enough to avoid spurious failures under light CI load, yet never loosened so far that SLO violations go unnoticed.

State the **observation endpoint** explicitly: Redis primary or replica; MongoDB primary or secondary; Cassandra consistency level; Neo4j writer or read replica; API before or after cache. Two tests using the same ID along different read paths can legitimately have different expectations.

## 4. Three-Layer Testing Strategy

### 4.1. Unit Tests: Controlling Application Logic's Clock

For logic like "session is invalid after `expiresAt`," inject `java.time.Clock` rather than calling `Instant.now()` directly. This lets you test right before, at, and after the expiration boundary without depending on CI speed.

```java
import org.junit.jupiter.api.Test;
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.ZoneOffset;
import static org.junit.jupiter.api.Assertions.*;

class SessionExpiryTest {

    static boolean isActive(Instant expiresAt, Clock clock) {
        // At exact expiresAt, the session is already expired.
        return clock.instant().isBefore(expiresAt);
    }

    @Test
    void expiresExactlyAtBoundary() {
        Instant t0 = Instant.parse("2026-11-29T00:00:00Z");
        Instant expiresAt = t0.plus(Duration.ofSeconds(3));
        Clock base = Clock.fixed(t0, ZoneOffset.UTC);

        assertTrue(isActive(expiresAt, base));
        assertTrue(isActive(expiresAt,
            Clock.offset(base, Duration.ofSeconds(3).minusNanos(1))));
        assertFalse(isActive(expiresAt,
            Clock.offset(base, Duration.ofSeconds(3))));
        assertFalse(isActive(expiresAt,
            Clock.offset(base, Duration.ofSeconds(4))));
    }
}
```

Property to enforce: **`now < expiresAt` is valid**. If the product defines a different boundary, update contract, code, and tests consistently. Unit tests should also cover timezones, leap days, time parsers, and already-expired inputs when relevant.

> `Clock.fixed` controls only **the clock of Java code injected with `Clock`**. It does not speed up Redis TTL, MongoDB's TTL monitor, Cassandra, or systems running outside the JVM.

### 4.2. Integration Tests: Using Real Engines to Verify TTL

Use Testcontainers or a dedicated integration environment to test command syntax, engine TTL behavior, and real driver semantics. Use unique keys/documents/partitions per test and ensure cleanup. Never use an in-memory mock to conclude that server TTL actually works.

### 4.3. End-to-End/Contract Tests: Verifying the Asynchronous Path

Run `source write → event/CDC → consumer → read model → API` through real components. Tests must poll from the **eventual read point** that users actually hit. Reading directly from the primary source can leave a test green while failing to catch a stopped consumer.

```mermaid
flowchart LR
    A["Java API / command"] --> B["Primary write source"]
    B --> C["Outbox / CDC / event"]
    C --> D["Consumer"]
    D --> E["Read model / cache"]
    F["Test: write and receive ACK"] --> A
    F --> G["Poll with deadline"]
    G --> E
    G --> H{"Target version?"}
    H -- "No, time left" --> G
    H -- "Yes" --> I["PASS"]
    H -- "Deadline exceeded" --> J["FAIL + diagnostics"]
```

## 5. Bounded Waiting via Polling, Avoiding Fixed Sleeps

Tests like this are brittle:

```java
repository.save(entity);
Thread.sleep(5_000); // Does not prove convergence reliably.
assertEquals("READY", view.read(entity.id()).state());
```

If sync finishes in 100 ms, the test wastes 4.9 seconds. If it takes 5.1 seconds, the test fails even though it may still meet the published SLO. If the event was dropped, sleeping reveals nothing about why.

With Java/JUnit 5, **Awaitility** polls until the condition passes or the deadline expires:

```java
import static org.awaitility.Awaitility.await;
import static org.junit.jupiter.api.Assertions.assertEquals;
import java.time.Duration;
import java.util.function.Supplier;

public final class EventualAssertions {
    private EventualAssertions() {}

    public static void eventuallyEquals(
        String expected,
        Supplier<String> actualReader,
        Duration deadlineBudget
    ) {
        await("read model converges to target state")
            .pollInterval(Duration.ofMillis(100))
            .atMost(deadlineBudget)
            .untilAsserted(() ->
                assertEquals(expected, actualReader.get()));
    }
}
```

Example call inside an integration test with real adapters running:

```java
String orderId = "order-" + java.util.UUID.randomUUID();

// publishAndWaitForAck must wait for confirmation at the committed write boundary.
writePort.publishAndWaitForAck(orderId, "CONFIRMED");

EventualAssertions.eventuallyEquals(
    "CONFIRMED",
    () -> projectionPort.findState(orderId).orElse(null),
    Duration.ofSeconds(5)
);
```

`writePort` and `projectionPort` are project-provided adapter fixtures. If publishing only enqueues work without confirming the source write, adjust the measurement start point to match the contract.

**Polling rules:**

1. Derive `atMost` from the agreed propagation SLO plus environmental margin. If separating "production SLO" from "CI test budget," record both; never quietly relax thresholds.
2. `pollInterval` should be small enough to detect convergence promptly without overloading the target; 50–200 ms is a reasonable starting point for short examples, depending on the system.
3. Stop immediately once the condition is met; upon timeout, the test **must fail** and report the last observed value.
4. Retry only states *expected to be transient*: missing record, older version, in-progress flag. Auth errors, wrong tenant, schema errors, or programming bugs must surface distinctly; never use `ignoreExceptions()` to swallow arbitrary exceptions.
5. Set driver read timeouts **shorter than** the total deadline; if one read can hang longer than the budget, `atMost` cannot guarantee finishing on time.
6. If verifying that state stays **stable** after converging, add a consecutive-observation window while noting that it does not guarantee permanence forever.

You can check stability over a short window with Awaitility:

```java
await("projection stays confirmed while observed")
    .pollInterval(Duration.ofMillis(100))
    .during(Duration.ofMillis(500))
    .atMost(Duration.ofSeconds(6))
    .until(() -> "CONFIRMED".equals(
        projectionPort.findState(orderId).orElse(null)));
```

`during` requires the condition to remain true across polls in the observation window; this is a **sampled check**, not a substitute for transactional/linearizable guarantees.

### 5.1. Timeout Clocks and Business Clocks Differ

- **Expiration timestamps:** use `Instant`/UTC per contract, matching the database convention.
- **Measuring wait durations:** use a monotonic clock such as `System.nanoTime()` (Awaitility handles timeout math) so system wall-clock adjustments cannot skew elapsed time.
- **Engine TTL:** depends on the engine's clock and semantics. Redis TTL follows Redis server time; MongoDB TTL indexes compare document Date fields in a background sweep; Cassandra TTL follows Cassandra's storage mechanism.
- **Boundary testing:** prefer a mocked `Clock` where possible; when real time is required, avoid asserting "exact to the millisecond," because TTL resolution, OS scheduling, network jitter, and clock skew introduce variance.

Never alter the OS clock in a shared environment to speed up tests; that breaks other processes and cannot be coordinated across nodes.

## 6. Redis: Testing Key Expiration on a Real Engine

Redis supports per-key TTL. `SET key value EX seconds` sets value and TTL atomically in one command, avoiding a gap between `SET` and `EXPIRE`. `GET` on an expired key returns nil; Redis removes keys lazily upon access (passive expiration) or via background sampling (active expiration).

### 6.1. JUnit 5 + Testcontainers + Lettuce + Awaitility Example

Test dependencies: JUnit Jupiter, Testcontainers core and JUnit Jupiter module, Lettuce, Awaitility. The example below starts a Redis container and connects via the real driver; image versions should be pinned and managed consistently with the project.

```java
import io.lettuce.core.RedisClient;
import io.lettuce.core.api.StatefulRedisConnection;
import io.lettuce.core.api.sync.RedisCommands;
import org.junit.jupiter.api.Test;
import org.testcontainers.containers.GenericContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.testcontainers.utility.DockerImageName;
import java.time.Duration;
import java.util.UUID;

import static org.awaitility.Awaitility.await;
import static org.junit.jupiter.api.Assertions.*;

@Testcontainers
class RedisExpiryIntegrationTest {

    @Container
    static final GenericContainer<?> redisServer =
        new GenericContainer<>(DockerImageName.parse("redis:7.4-alpine"))
            .withExposedPorts(6379);

    @Test
    void keyStopsBeingReadableAfterTtl() {
        String url = "redis://" + redisServer.getHost() + ":"
            + redisServer.getMappedPort(6379);
        RedisClient client = RedisClient.create(url);
        StatefulRedisConnection<String, String> connection = client.connect();
        try {
            RedisCommands<String, String> redis = connection.sync();
            String key = "testing:session:" + UUID.randomUUID();

            assertEquals("OK", redis.setex(key, 3, "ACTIVE"));
            assertEquals("ACTIVE", redis.get(key));
            assertTrue(redis.ttl(key) > 0);

            await("redis key expires")
                .pollInterval(Duration.ofMillis(100))
                .atMost(Duration.ofSeconds(7))
                .until(() -> redis.get(key) == null);

            assertEquals(-2L, redis.ttl(key).longValue());
        } finally {
            connection.close();
            client.shutdown();
        }
    }
}
```

**Expectation breakdown:** `TTL` returns `-2` if the key does not exist and `-1` if the key exists with no expiry; non-negative values indicate remaining seconds (second resolution). `PTTL` reads remaining time at millisecond resolution. The test first confirms `SET EX` and immediate readback, then **waits for the true condition** `GET == null` rather than sleeping a fixed duration.

Additional tests to include:

- A new `SET` on the same key can overwrite or clear TTL depending on command options; test `KEEPTTL` if business rules require preserving the existing deadline.
- `EXPIRE` on missing keys, `PERSIST`, `TTL = -1/-2`, updating TTL, and extending TTL on activity.
- After session expiration, **the auth API must reject it** even if a Java-process cache still holds it.
- With Redis replicas, identify the read path and consistency requirements; testing the primary does not prove replicas converge instantaneously.
- With clusters, control unique keys and slot routing; never use `KEYS *` to clean up test data in shared environments.

**Pitfall:** testing "physical memory deletion happens at exactly 3 seconds" is wrong because Redis combines passive and active expiration. The property that usually needs proof is **expired values are no longer readable**.

## 7. MongoDB: Separating Logical Filtering Tests from Background TTL Index Cleanup

MongoDB supports TTL indexes that delete documents containing an expiration date field (BSON Date) in the background. For expiration of the form "expires at timestamp `expiresAt`," create a TTL index with `expireAfterSeconds: 0`:

```javascript
// mongosh: illustrative example on a test sessions collection
db.sessions.createIndex(
  { expiresAt: 1 },
  { expireAfterSeconds: 0 }
);

db.sessions.insertOne({
  _id: "s-demo",
  tenantId: "t-demo",
  expiresAt: new Date(Date.now() + 3000),
  state: "ACTIVE"
});
```

For API queries that must *never return an expired session*, **do not rely solely on whether the TTL monitor has deleted the document yet**. Add a logical expiration condition:

```javascript
db.sessions.findOne({
  _id: "s-demo",
  tenantId: "t-demo",
  expiresAt: { $gt: new Date() }
});
```

Use consistent UTC/BSON Date timestamps and verify how the application determines "now" when nodes can have clock skew. The TTL index must finish building before asserting its effect; if missing or if the field has the wrong type, documents will not be deleted as expected.

### Two Test Types to Keep Separate

**Test A – Exact Business Boundary Correctness:**

- Create `expiresAt`, using `Clock.fixed` in the Java service layer to simulate before, at, and after expiration.
- Verify the API filters by tenant and `expiresAt`; at the boundary, it must reject/treat as expired.
- Do not wait for the TTL monitor. The test runs fast, stays stable, and pinpoints application bugs directly.

**Test B – Cleanup Executed by the MongoDB Engine:**

1. Run real MongoDB (e.g., Testcontainers) and create the proper index.
2. Insert a document with `expiresAt` in the past; verify the document exists initially or record the insert result.
3. Poll `findOne({_id: ...}) == null` on the **raw collection**, without filtering `expiresAt > now`.
4. Set a **separate** integration timeout wide enough for the TTL monitor cycle, load latency, and environment settings; record observed timings.
5. On timeout, report index state, `expiresAt`, cluster status, and the last read result.

The TTL monitor typically runs roughly once per minute; actual deletion can lag further under heavy load. Therefore, **never** set a 3-second TTL and assert MongoDB physically deletes the document at second 3. Integration budgets must reflect the engine, test config, and cleanup SLO if one exists. If the business requires immediate expiry enforcement, test logical filtering on the read path.

**Sign of a broken test:** using `find({_id, expiresAt: {$gt: now}})` to claim the TTL monitor cleaned up the document; that query proves only *logical filtering*, not physical deletion.

## 8. Cassandra: Cell TTL, Tombstones, and Consistency Levels

Cassandra applies TTL to non-primary-key column values. Once a value expires, normal reads stop returning it; expired data involves tombstones and compaction, so you cannot infer "physically deleted immediately."

```sql
-- CQL example on test data
CREATE TABLE session_tokens_by_id (
    tenant_id text,
    token_id text,
    payload text,
    PRIMARY KEY ((tenant_id), token_id)
);

INSERT INTO session_tokens_by_id (tenant_id, token_id, payload)
VALUES ('t-test', 'session-test-001', 'ACTIVE')
USING TTL 3;

SELECT payload, TTL(payload)
FROM session_tokens_by_id
WHERE tenant_id = 't-test'
  AND token_id = 'session-test-001';
```

Immediately after insert succeeds, `TTL(payload)` can confirm the cell is still alive. After expiration, poll a `SELECT` with the exact partition key to verify `payload` is no longer returned. When primary key columns exist without live data columns, check how your schema and driver represent empty rows when writing assertions; bind assertions directly to the **protected `payload` field** rather than equating "no payload" with "row compacted."

Good integration tests record:

- Partition key, clustering key, actual TTL, and read/write consistency levels.
- Replication factor, node count, timeout/retry policy, poll count, and latency.
- Behavior when columns have differing TTLs; subsequent updates can reset timestamps/TTLs.
- Tombstone and large-partition impact on performance; a passing TTL test does not prove compaction completed.

When testing *convergence* across Cassandra replicas, use a CL suited to the scenario and log the read target. Do not use results from a stronger CL to conclude that production running at a weaker CL shares the same behavior. Separate read/write consistency tests from data lifetime tests.

## 9. Neo4j: Testing Application-Layer Expiration and Cleanup

Neo4j does not provide an automatic built-in TTL across arbitrary nodes/relationships the way Redis `EXPIRE` does for keys. When a graph model contains entities needing expiration (such as temporary access-grant relationships), you typically design an `expiresAt` property and application-level filtering/cleanup.

```cypher
// Store expiration property using Neo4j temporal type
CREATE (s:Session {
  id: $sessionId,
  tenantId: $tenantId,
  expiresAt: datetime() + duration({seconds: 30})
});

// Logical read: exclude expired sessions
MATCH (s:Session {id: $sessionId, tenantId: $tenantId})
WHERE s.expiresAt > datetime()
RETURN s;
```

**Two separate contracts:** application reads must exclude expired sessions immediately per time rules; graph cleanup workers/jobs perform `DELETE` or `DETACH DELETE` per policy on their own completion budget. `DETACH DELETE` removes connected relationships, so use it only where the data model and permissions allow; never turn it into an indiscriminate production cleanup operation.

Tests should cover: valid node before expiry; node excluded by conditional query after expiry; scheduled physical deletion job after expiry; related links not deleted erroneously; and identical `sessionId` in another tenant left untouched. On a Neo4j cluster, check version and causal bookmarks when read-your-writes is needed rather than blaming TTL for every stale read.

## 10. Writing Falsifiable Eventual Consistency Tests

### 10.1. Specify the Target Version

Seeing "record exists" is too weak: the record could be an earlier version. Use a monotonically increasing `version` field or a meaningful event sequence; the test passes only when the read model reflects **the exact written version/value**.

```text
Write source: orderId=O21, version=7, state=CONFIRMED
Initial read model: orderId=O21, version=6, state=PENDING

Expected: version >= 7 and state=CONFIRMED
Within: propagation SLO measured from clear source ACK point
```

Do not let a test pass solely on `state=CONFIRMED` if an earlier revision already had that state. For ordered updates, check version and value together; reject a high version paired with payload from a different event.

Example assertion with a result record:

```java
record Projection(long version, String state) {}

static void awaitProjection(
    java.util.function.Supplier<java.util.Optional<Projection>> reader,
    long requiredVersion,
    String expectedState,
    java.time.Duration budget
) {
    org.awaitility.Awaitility.await("projection version visible")
        .pollInterval(java.time.Duration.ofMillis(100))
        .atMost(budget)
        .untilAsserted(() -> {
            Projection actual = reader.get().orElseThrow(
                () -> new AssertionError("read model not populated"));
            org.junit.jupiter.api.Assertions.assertTrue(
                actual.version() >= requiredVersion,
                "version=" + actual.version());
            org.junit.jupiter.api.Assertions.assertEquals(
                expectedState, actual.state());
        });
}
```

In real projects, choose `version == expectedVersion` vs. `>=` according to concurrent update rules: if another valid update can follow immediately, strict equality can fail even when the system works properly; if the business requires seeing every discrete version, use snapshots or event history.

### 10.2. Avoid Testing the Wrong Data Path

A single request might traverse cache → replica → projection. To prove eventual synchronization, test the real endpoint/adapter users actually call:

- MongoDB: specify `readPreference`, read concern, session, and target replica.
- Redis: distinguish cache hit/miss, primary/replica, TTL, and key namespace.
- Cassandra: fix read/write CL and topology matching the application.
- Neo4j: record database, access mode, and causal bookmarks when required.
- Event pipeline: distinguish "source write succeeded," "event published," and "consumer updated projection" as separate milestones.

With a `transactional outbox`, verify events are not lost if the process crashes after commit; that is a dedicated resilience scenario and cannot be inferred merely from one successful convergence read.

### 10.3. Test Creates, Updates, Deletes, and Contention

| Scenario | Primary check | Bugs exposed |
|---|---|---|
| Create | Absent → write → eventually present at right version | Stopped consumer, wrong routing |
| Update | Version 4 → 5 → eventually sees 5 | Stale cache retaining 4, slow event processing |
| Delete | Present → tombstone/delete → eventually absent | Projection keeping deleted records |
| Consecutive updates | Write 5, 6; final read must reflect 6 | Out-of-order events, 5 overwriting 6 |
| Duplicate delivery | Redeliver event with same ID | Missing idempotency, duplicated graph edges |
| Recovery | Stop consumer, build backlog, restart | Dropped events or unrecoverable retries |
| Tenant isolation | Two tenants with same logical ID | Cache key/query missing tenant scope |
| Network delay/partition | Temporary connection errors or lag spike then recovery | Timeouts, retry storms, bad error handling |

To keep tests discriminatory, use unique keys and known initial state. Do not let multiple test workers update the same document concurrently without ordering control. For intentional network fault tests, use isolated environments and restore resources afterward.

## 11. Testing TTL with Caches, Replicas, and Late Events

A dangerous defect is **resurrecting expired data**:

```mermaid
sequenceDiagram
    participant API as Java API
    participant DB as Primary DB
    participant Bus as Event queue
    participant RM as Read model/cache
    API->>DB: Write session expiresAt = T
    DB-->>API: ACK
    DB->>Bus: SessionCreated (delayed)
    Note over RM: T passes, session has expired
    Bus->>RM: Apply SessionCreated
    RM-->>API: Session ACTIVE (bug if T not checked)
```

In a sound design, expired data must never become valid again simply because an old creation event arrives late. Mitigations depend on the architecture: carry `expiresAt`/version in events, compare versions on apply, discard stale events, keep short-lived deletion tombstones, and enforce expiry on the read path. TTL may count from **creation time at source** or from **projection cache write time**; both yield different outcomes. Tests must assert explicitly which contract applies.

Counterexample to include in the test suite:

1. Create session `S` with `expiresAt=T` and intentionally delay the creation event.
2. Advance past `T` via the logic's mocked clock or valid elapsed time.
3. Deliver the creation event to the consumer after `T`.
4. Read through the API from the projection; session `S` must be rejected.
5. Even if background cleanup runs late, verify the session remains unusable via the API.

With cache-aside, also test the `stale read → fill cache` race occurring right after a transaction updates data and invalidates the cache. If cached values lack versions, responses can regress to stale data even after a newer value was already read.

## 12. Common Test Bugs and Fixes

| Anti-pattern | Why it fails | Fix |
|---|---|---|
| `Thread.sleep(5000)` then one assertion | Slow when fast, flaky when slow | Poll target state with `atMost` |
| Polling without a deadline | CI hangs when the pipeline breaks | Total timeout + clear diagnostic failure |
| Polling primary to test replica sync | Does not test the eventual path | Read the real replica/cache/projection |
| Asserting existence only | May be stale data or an older version | Assert ID, tenant, version, and payload |
| Catching all exceptions and retrying | Masks auth/schema or config bugs | Retry only designated transient states |
| Expecting 3s MongoDB TTL to physically wipe at 3s | TTL monitor runs asynchronously | Separate logical expiry from background cleanup |
| Equating Redis TTL with MongoDB/Cassandra TTL | Different TTL targets and reclamation mechanics | Write per-engine contracts |
| Advancing JVM clock to speed up DB TTL | Does not control storage clocks | Mock clock for unit; real engine for integration |
| Sharing test data across tests | Races, key overwrites, instability | Dedicated namespaces/UUIDs and scoped cleanup |
| Not waiting for indexes/migrations ready | Confuses startup failures with TTL bugs | Fixture setup verifies schema/index readiness |
| Asserting "gone" immediately after eventual delete | Delete may still be propagating | Poll until deletion converges within SLO |
| Checking only final result after multiple events | Hides regressions or duplicates | Test idempotency, ordering, and versions |
| Raising timeouts after every flake | Hides real operational lag | Measure lag distributions, fix root cause, set realistic budgets |

## 13. Designing Stable, Diagnosable CI Execution

Time-sensitive tests must be consistent in data setup, environment conditions, and failure diagnostics.

**Before the test:** start containers/clusters and wait for genuine readiness; confirm required TTL indexes and schemas exist; set consistency levels; allocate dedicated tenants/IDs; keep application clocks injectable in unit tests. Container startup time **must not** be accidentally counted inside the propagation budget if the contract measures from source ACK.

**During the test:** record `t0` after the contracted acknowledgement; poll with explicit interval and timeout; configure finite driver request timeouts; measure actual lag `tVisible - t0`; verify version/tenant in results. For multi-stage flows, budget each stage explicitly rather than resetting an unbounded deadline on every retry.

**On test failure:** log at minimum operation, trace/correlation ID, store type, index/collection/table, sanitized query fingerprint (without sensitive data), expected version/state, last observed version/state, poll attempts, elapsed wait time, consistency/read preference, queue lag, or remaining TTL if available. Never log tokens, real session values, or user PII into CI logs.

**After the test:** clean up only keys/documents/rows/nodes owned by the test; stop containers via the framework lifecycle; release clients/connections and retry workers; prevent dangling work from corrupting subsequent tests.

### Suite Budget Estimation

If 100 tests each sleep a fixed 5 seconds, waiting alone consumes 500 seconds sequentially. Condition-based polling reduces average runtime, yet **never guarantees** total suite time drops in every scenario: startups, load, and tests genuinely waiting out TTLs still take time. Group tests clearly:

- **Unit (fast):** mocked `Clock`, zero real waiting.
- **Integration (medium):** real Redis/Cassandra TTL with short test lifetimes and margins.
- **Slow integration:** real MongoDB TTL monitor/cleanup, limited to representative cases.
- **E2E/chaos:** pipeline eventual consistency, retries, lag, rollback/recovery.

Give wait thresholds explicit names in test config (`ttlCleanupBudget`, `projectionConvergenceBudget`); tune them from SLOs and measurements, never blindly bumping them whenever a test fails.

## 14. Practice: Verifying Login Sessions and Order Projections

**Problem statement:** A Java application stores Redis sessions with a 3-second TTL, creates orders in the primary store, and reads orders via an asynchronously updated projection. Business requirements: expired sessions cannot be used; new orders appear in the projection within at most 5 seconds of source ACK (under test operating conditions). If a separate MongoDB TTL cleanup exists, background deletion is only promised under a separate operational budget.

Build three test layers:

1. **Unit:** use `Clock.fixed` to test before/at/after `expiresAt`; deliberately introduce `now <= expiresAt` temporarily to confirm the test catches off-by-one boundary bugs.
2. **Integration:** use real Redis with `SET EX 3`, confirm initial `GET` and poll until nil; record actual TTL, margin, and wait duration; add a TTL extension test.
3. **End-to-end:** create an order with a new version, poll the real API/projection until the target version appears within 5 seconds; deliberately pause the consumer to confirm the test fails upon deadline expiry, then resume to confirm recovery.

For Cassandra, add a test with a column TTL read at the matching partition key and consistency level. For MongoDB, separate API logical-expiry filtering tests from raw-collection TTL monitor deletion tests. For Neo4j, test time conditions on nodes/relationships and verify cleanup jobs do not affect other tenants.

### Sample Report Table

| Field | Example |
|---|---|
| Test name | `projectionConvergesAfterOrderWrite` |
| Starting point | Source write ACK (trace `trace-42`) |
| Path observed | API → MongoDB projection (secondary, per test config) |
| Expected | `orderId=O21, version=7, state=CONFIRMED` |
| Poll interval / budget | 100 ms / 5 s |
| Actual | version 6 at 420 ms, version 7 at 610 ms |
| Result | PASS if contract met; FAIL if budget exceeded |
| Evidence | Redacted logs, lag timings, poll count, final version |

This sample report illustrates the metrics to capture, not output from a real system run.

## 15. Expected Learning Outcomes

After this lesson, learners can:

- Explain differences between TTL in Redis, MongoDB, Cassandra, and application-level expiration policies in Neo4j.
- Write time-boundary unit tests with `Clock`, real-engine TTL integration tests, and eventual consistency end-to-end tests.
- Choose **deadlines, poll intervals, read paths, consistency levels, and pass/fail criteria** aligned with contracts.
- Detect stale data, late events, out-of-order updates, cache resurrection of expired records, and slow background cleanup.
- Prove with measurements that data converges within the required operational budget while knowing when to fail instead of waiting longer.

The core value of time and consistency testing lies not in "waiting long enough," but in proving **the right state at the right time, along the right read path, within the right wait bound**.
