# Integration testing on real engines and explicitly documenting mock/emulator limits

## 1. Opening scenario: every mock is green, yet production still loses data

A Java ticketing system uses a NoSQL database. The development team writes a `TicketRepository` class, then mocks the repository for testing:

~~~java
when(repository.getAvailable("concert-7"))
    .thenReturn(1L);

when(repository.reserve("concert-7", 1))
    .thenReturn(true);

assertTrue(service.buyTicket("concert-7"));
~~~

The test passes. Yet when two Java instances try to buy the last ticket at the same time, production hits this schedule:

~~~text
Client A reads available = 1
Client B reads available = 1
Client A writes available = 0, creates reservation A
Client B writes available = 0, creates reservation B
Both return SUCCESS
~~~

The mock returned whatever values the test author stubbed; it **did not enforce the atomicity, indexes, transactions, write concerns, or failover semantics of the NoSQL database**. A `synchronized` in-memory fake can even accidentally behave more safely than the real distributed implementation.

The team switches to an emulator. Tests remain green, yet on the real managed service they encounter throttling, eventual index propagation, permission errors, and post-commit timeouts. Emulators help exercise APIs, but they do not automatically reproduce cloud infrastructure, replication, IAM, or all service limits.

Finally, the team runs a real database container. Conditional updates test properly on one node, yet the run injects no failover, no network partitions, and no replica lag. That result is valuable, still it does not prove the correctness of a **distributed cluster**.

**This lesson belongs to the NoSQL Database module, Correctness Testing chapter, covering “Integration testing on real engines and explicitly documenting mock/emulator limits”.**

The goal is to pick test fidelity per requirement, build Java integrations against real engines, document remaining assumptions and gaps, and avoid turning a scoped `PASS` signal into promises beyond what was actually verified.

### Learning objectives

After this lesson, you will be able to:

1. Distinguish mocks, stubs, fakes, emulators, simulators, single-node real engines, real clusters, and managed environments.
2. Explain why unit tests/mocks cannot verify atomicity, consistency, replication, durability, indexes, and driver behaviors.
3. Identify which contracts must be tested against a real database engine.
4. Use Testcontainers/JUnit 5 for Java integration tests with MongoDB and Redis.
5. Design contract tests portable across source/target adapters.
6. Build concurrency tests with barriers, operation histories, and independent oracles.
7. Assess the limits of DynamoDB Local, LocalStack, and managed-service emulation environments.
8. Plan testing for Cassandra, MongoDB replica sets/sharding, Redis Cluster/Sentinel, Elasticsearch/OpenSearch, and Couchbase per required topology.
9. Distinguish `PASS`, `FAIL`, `UNKNOWN`, `NOT_COVERED`, and `NOT_REPRESENTATIVE`.
10. Structure CI into tiers, pairing fast tests with failover/recovery suites in appropriate environments.
11. Record versions, configs, seeds, datasets, fault schedules, and evidence to reproduce failures.
12. Produce transparent reports stating **what has been proven** and **what remains unproven**.

---

## 2. What exactly is “integration testing”?

Unit tests focus on a relatively isolated piece of logic; integration tests verify the interaction across real components within a defined scope.

In NoSQL systems, an integration test typically comprises:

~~~mermaid
flowchart LR
    T["JUnit test harness"] --> A["Java service/repository adapter"]
    A --> D["Real NoSQL driver"]
    D --> E["Real database process"]
    E --> P["Persistent/temporary storage"]
    T --> O["Independent oracle"]
    O --> E
~~~

Key elements:

- The test invokes the **real Java code** used by the application, without replacing the repository with `when(...).thenReturn(...)`.
- The real driver serializes requests, manages connections, and handles engine responses.
- The real database engine executes queries, indexes, conditional updates, or transactions.
- An oracle verifies state from the appropriate source instead of merely asserting no exception was thrown.
- The test environment's topology, config, and versions are explicitly documented.

A test with a real database process queried via a fake driver still fails to test the production connection path. Conversely, running a real driver against a fake server only verifies wire protocol/serialization to the degree the fake server simulates it.

### 2.1. Integration testing does not equal full production

A single-node MongoDB container verifying `$inc` and unique indexes is very helpful, yet reveals nothing about replica elections under network partitions. A standalone Redis server does not test Redis Cluster hash slots or failovers.

### 2.2. What to claim instead

Rather than “database tested”, state:

> “Verified atomic conditional updates on MongoDB engine version X running in a replica-set test container, twenty concurrent Java clients, single document, no fault injection. Network partitions, sharded clusters, and cross-region failovers were not tested.”

That is scoped evidence, not lack of confidence.

---

## 3. The test fidelity ladder

| Tier | Environment | What can be trusted relatively well | What cannot be inferred yet |
|---|---|---|---|
| L0 | Pure model/unit test | Business logic, state transitions, boundaries | Database behavior |
| L1 | Mock/stub repository | Service orchestration, programmed error mapping | Real queries/indexes/atomicity |
| L2 | In-memory fake | Fake behavior and selected contracts | Durability, multi-node concurrency, query optimizer |
| L3 | Emulator/local service | Simulated subset of API/wire behavior | Full managed behavior and production topology |
| L4 | Real engine, single node | Queries, indexes, atomic writes, protocol on that version | Replication/failover/quorums |
| L5 | Real engine, multi-node | Membership, replication, election/consistency in test topology | All cloud/provider failure modes |
| L6 | Real managed staging service | Managed APIs, IAM, certain quotas/limits, real configs | Does not prove all production traffic/scale scenarios |
| L7 | Staged disaster/chaos drills | Exercised failure paths measured in practice | Untriggered or unobserved failures |

### 3.1. Higher tiers do not replace lower tiers

L6 tests are slow/expensive and hard to debug. Pure L0 models excel at exploring thousands of command sequences and shrinking counterexamples.

### 3.2. Do not judge coverage by test count alone

A thousand unit tests with a mocked `reserve()` cannot replace a single integration test proving a real conditional write blocks two successful reservations for the last ticket.

### 3.3. Fidelity is multi-dimensional

Even under “real engine”, these dimensions still vary:

- Engine version.
- Driver version.
- Network topology.
- Storage type.
- Replication/sharding.
- Authentication/TLS.
- Write/read concerns and consistency levels.
- Indexes, TTLs, and schemas.
- Load, data size, and skew.
- Clocks, regions, and failure domains.
- Managed control plane.

Therefore, no single `REAL=true` label captures test fidelity.

---

## 4. Mocks, stubs, spies, fakes, emulators, and simulators

### 4.1. Stub

Returns canned data to test code branches:

~~~java
when(profileGateway.find("user-1"))
    .thenReturn(Optional.of(profile));
~~~

Does not execute any NoSQL behavior.

### 4.2. Mock

In addition to returning data, verifies interactions such as `verify(repository).save(...)`. Useful to confirm a service called a dependency the expected number of times along a code path.

**Does not prove** the database committed, the transaction was atomic, or writes replicated.

### 4.3. Spy

Observes a real or partial object, while downstream dependencies may still be faked. Document its scope.

### 4.4. In-memory fake

A lightweight repository implementation backed by `HashMap` supporting domain tests. It can accidentally:

- Always serialize calls because every method is `synchronized`.
- Never time out.
- Enforce no item size limits.
- Lack indexes or a query planner.
- Have no partial failures.
- Return the newest write immediately on all reads.
- Skip TTL/GC or purge strictly by fake clock.

### 4.5. Emulator

A local service/binary mimicking the API and a subset of the target system's behavior—such as DynamoDB Local or AWS components emulated by LocalStack.

Emulators help validate SDK requests, serialization, and `ConditionExpressions` within supported limits. **They do not match real managed services** on IAM, stream delivery, global replication, throttling/quotas, latency, or operations.

### 4.6. Simulator

An environment modeling time, networks, and replication to exercise specifications. Its value depends on its assumptions and model completeness, not the label “simulator”.

### 4.7. Real engine

The actual binary/server containing the product's real engine or supported distribution. It verifies far more authentic semantics, strictly within the configured flags and topology.

---

## 5. Questions to pick the right tier

Before writing each test, ask:

1. Which invariant or contract is being protected?
2. Does that behavior live in Java logic or in the NoSQL engine?
3. Does it depend on networking, process crashes, elections, or replication?
4. Do we need to test managed APIs such as IAM, PITR, or global tables?
5. Do data volume and workload need to be representative?
6. If a lower-tier test passes, **what bugs can still slip through**?
7. How long/costly is running the higher tier?
8. Can fast business logic stay in model tests while risky data paths move into integration tests?

Examples:

| Requirement | Minimum valuable tier | Complementary tier |
|---|---|---|
| DTO mapping with missing fields | Unit/contract | Real engine for BSON/SDK representation |
| MongoDB unique compound index | Real MongoDB | Concurrent creates/failover |
| Cassandra `IF` conditional update | Real Cassandra | Multi-node LWT fault tests |
| DynamoDB conditional write | DynamoDB Local for smoke | AWS staging for managed fidelity |
| Redis Lua atomicity | Real Redis server | Redis Cluster/failover for durability |
| MongoDB replica election | Real multi-member replica set | Fault injection |
| Global table conflicts | Managed multi-region test | Chaos/reconciliation |
| Tenant access policy | API + real DB data | IAM/role integration |
| CDC resume after failover | Real engine + stream integration | Restarts/network faults |
| Restore RPO/RTO | Restore drill | Representative scale/DR environment |

Never confuse “minimum tier” with comprehensive proof; it is the starting floor for a specific contract.

---

## 6. What mocks excel at

Mocks are great for verifying:

- A service skips the database call when input is invalid.
- When a gateway returns `NotFound`, the API maps it to `404`.
- When a dependency returns conflict, the service does not send a confirmation email.
- Deadline, retry budget, and backoff orchestration in Java code.
- Application-layer authorization gates ahead of the repository.
- A saga invoking compensation steps in the modeled order.
- Validation rules such as `quantity > 0` or currency scale.
- Logging/redaction and metric emission.
- Pure state-machine transitions.

### 6.1. Mocks need clear boundaries

Mocking an external payment provider to test business workflow logic is reasonable; however, if a test claims to prove MongoDB `updateOne` atomicity, **do not mock MongoDB**.

### 6.2. Do not measure performance with mocks

A mock returning in 1 ms tells you nothing about network latency, query planners, disk I/O, compaction, pooling, throttling, or replication.

### 6.3. Mocks often mirror author assumptions

If an author assumes transactions always succeed, their mock will always succeed. Tests confirm code follows that assumption without catching that the assumption itself is false.

### 6.4. Zero errors from mocks do not mean errors are impossible

Production brings timeouts, failovers, partial writes, duplicate events, stale replicas, and unknown commit results that mocks rarely emit unless explicitly programmed.

---

## 7. False confidence: classic green-mock illusions

| Mock/fake test | Common false conclusion | What actually needs verification |
|---|---|---|
| `save()` returns success | Write is durable | Write concern/ACK/storage |
| `find()` returns latest | Every read is fresh | Read preference/consistency |
| Two sequential method calls | Atomic transaction | Engine transaction boundary |
| `HashMap.putIfAbsent` | Distributed uniqueness | Unique index/conditional create |
| In-memory atomic counter | No overselling | Multi-instance conditional update |
| Fake sorting/filtering in memory | Query sort/filter correct | Index/collation/query semantics |
| Fake deletes at exact TTL time | Instant physical TTL | Engine TTL cleanup and app expiry check |
| Fake processes event once | Exactly-once effect | At-least-once delivery + dedupe |
| `sleep()` simulates lag | Replica consistency verified | Real replication/CDC watermarks |
| Fake cluster always healthy | Failover works | Multi-node election/partitions |
| Mock IAM allow | Production IAM works | Real managed permissions |
| Test with one small document | Item limits safe | Max item/partition sizes, large values |
| Simple key-value fake | MongoDB aggregation compatible | Real query operators |
| Fixed stubbed exceptions | Driver retries work | Real error classes, timeouts, unknown outcomes |

**Rule:** whenever an outcome relies on behavior invented by the mock, report clearly that you tested the mock/service logic—not the database.

---

## 8. What should real-engine tests check first?

### 8.1. Data types and serialization

Document types, null/missing fields, decimal precision, UUID/BSON ObjectId, binaries, timestamps/timezones, nested arrays/maps.

### 8.2. Query semantics

Predicates, sorting/collation, projections, pagination, aggregations, secondary indexes, and scan restrictions.

### 8.3. Writes and atomicity

Create, update, upsert, partial update, conditional writes, optimistic locking, uniqueness, and transaction commit/abort.

### 8.4. Driver behavior

Connection strings, TLS, authentication, timeouts, retryable errors, server discovery, connection pool reuse, and max connections.

### 8.5. Storage lifecycle

TTLs, deletions/tombstones, index maintenance, background cleanup, schema migrations, and backup/restore APIs.

### 8.6. Consistency and concurrency

Read-your-writes, stale-read contracts, last-resource races, conflict detection, and duplicate request handling.

### 8.7. Replication/failover

Test on a **real multi-node cluster**, never extrapolate from single-node integration tests.

---

## 9. Before running a test: define the contract and oracle

A worthwhile integration test specifies:

~~~yaml
testId: IT-RESERVE-001
contract: "At most one successful reservation for the last ticket"
authority: "inventory + reservation ledger"
precondition:
  capacity: 1
  activeReservations: 0
concurrency:
  clients: 20
  sameEvent: true
expected:
  successfulReservations: 1
  available: 0
  held: 1
  duplicateSeatAssignments: 0
evidence:
  - request IDs and results
  - authoritative state after logical commit
  - reservation ledger
environment:
  engine: MongoDB
  topology: replica-set test container
limitations:
  - "No leader failover injected"
  - "No sharding"
  - "No cross-region replication"
~~~

### 9.1. Independent oracle

Do not merely assert `repository.reserve()` returned `true`. Inspect state at the authoritative source, operation history, and invariants.

### 9.2. Distinguish success from absence of exceptions

Depending on driver/method, a rejected conditional write might not throw an exception; inspect `matchedCount`, affected rows, `wasApplied`, or transaction responses.

### 9.3. Distinguish `UNKNOWN`

A timeout after commit can leave persisted changes. Tests must resolve status via idempotency keys/ledgers instead of assuming rollback.

### 9.4. When can you report `PASS`?

Only when predicates, test data, and actual environment align with documented assumptions. If checkpoints are missing or required topology was absent, report `NOT_COVERED` or `UNKNOWN`.

---

## 10. Correctness depends on committed snapshots

Example invariant:

\[
available + held + sold = capacity.
\]

To check this on a real engine, read values belonging to the **same logical snapshot**.

### 10.1. False failures from skewed reads

If `available` is read before a transaction commits and `held` after, the sum can drift momentarily purely due to cross-time reads.

### 10.2. False passes from counters lacking a ledger

Buggy code might return two successful reservations while `available` stays non-negative due to a lost update. Inspect active reservation IDs / sold seats too.

### 10.3. History properties

Never allow two successful receipts for the same last unit. Inspecting only the final state after compensation can hide an earlier violation.

### 10.4. Engine-specific boundaries

A single-document atomic update in MongoDB differs from a multi-document transaction; a DynamoDB conditional write differs from a cross-item transaction; Redis Lua single-primary atomicity differs from a durable global commit; Cassandra LWT differs from a CQL batch.

---

## 11. Data types: where fakes routinely diverge from real engines

Legacy document example:

~~~json
{
  "orderId": "o-7",
  "amount": "100.00",
  "createdAt": "2026-11-14T02:03:04Z",
  "discount": null
}
~~~

Newer record:

~~~json
{
  "orderId": "o-8",
  "amountMinor": 10000,
  "createdAt": 1794621784000
}
~~~

Verify:

- Exact String ↔ decimal mapping.
- Timezones and epoch seconds vs. milliseconds.
- `null` vs. missing fields.
- Empty arrays vs. absent fields.
- UTF-8/Unicode normalization.
- UUID/BSON types.
- Binary serialization.
- Unknown enum values.
- Field name escaping/reserved words.
- Numeric overflow, rounding, and unsigned assumptions.

### 11.1. A bug missed by fakes

A fake stores `BigDecimal` inside a Java `Map<String,Object>`, while the real driver serializes it as `Double` or String depending on codec converters. Monetary values silently shift while unit tests stay green.

### 11.2. Real round-trips

Write via the real Java mapper, read via the real driver/codec, and compare canonical domain representations. Avoid comparing raw JSON bytes when field order or wire encoding is outside the contract.

### 11.3. Test legacy cohorts

Fixtures built solely from current DTOs fail to catch 3-year-old documents with different field types or missing attributes.

---

## 12. Query/index semantics: matching small result sets is not proof

### 12.1. Real query planners

A fake filters `List<Order>` in memory. The real engine may require indexes, forbid scans/unindexed filters, or pick expensive access paths.

### 12.2. Sort/collation

- `createdAt DESC` with multiple records sharing identical timestamps.
- Case-insensitive matching.
- Locale/Unicode collation rules.
- Missing/`null` sort placement.
- Numeric vs. lexicographical ordering.
- Nested array query semantics.

### 12.3. Pagination

Offset, keyset, and opaque continuation tokens behave differently. Test multiple pages, inserts/deletes mid-pagination, and tie-breakers.

### 12.4. Query output is not everything

Add `EXPLAIN`/index-usage checks where supported when avoiding full scans is required; measure p99 on representative data sizes. A functionally correct query that scans 100 million items still violates operational contracts.

### 12.5. Index uniqueness

A `HashMap` fake might enforce uniqueness only on `_id`, whereas the target needs unique `(tenantId, normalizedEmail)` or partial uniqueness on active accounts only.

---

## 13. Atomic updates: start with one thread, then ramp contention

Last-ticket scenario:

~~~text
Initial state:
  available=1
  held=0

20 clients:
  reserve(eventId, quantity=1)

Expected:
  exactly 1 logical success
  19 rejected by condition
  available=0
  held=1
~~~

### 13.1. Round 1: single-threaded

Test boundary quantities `q=0`, `q=1`, `q=2`, and result mapping.

### 13.2. Round 2: concurrent

Launch twenty clients simultaneously behind a barrier; check successful effects/receipts and final state.

### 13.3. Round 3: failover

Use a real cluster and inject faults after commit before ACK. Verify unknown outcome resolution + idempotent retries.

### 13.4. Round 4: restore

Restore from checkpoint and verify zero double allocation and intact ledgers preventing duplicate replays.

### 13.5. Scope caveat

Passing a concurrent test against a single primary does not prove safety under asynchronous replica promotion or cross-region conflicts.

---

## 14. Multi-document/item transactions: mocks give zero isolation

Suppose a service does:

~~~text
read inventory
create reservation
decrement available
write outbox event
~~~

If the store guarantees atomicity only per document, those steps do not form a transaction automatically.

### 14.1. Questions to answer

- Is there a real transaction API?
- Are all writes inside a supported transaction?
- What are the commit/abort conditions?
- Do transaction retries or unknown commit results occur?
- What isolation level applies to concurrent reads?
- Are there transaction item/partition/size limits?
- Do external providers sit outside the transaction?

### 14.2. Fault paths to test

Inject exceptions after step 2, commit timeouts, process kills, and transaction callback retries. Assert zero orphan reservations and zero missing outbox intents.

### 14.3. Do not substitute a different DB as an “in-memory engine”

H2/SQLite or a key-value fake cannot replace MongoDB transactions, Cassandra LWT, or DynamoDB conditional write semantics. Use them for domain tests if helpful, never call them engine-fidelity integration tests.

---

## 15. Durability and ACKs: a clean response does not prove durability

A write passes through distinct durability stages:

~~~text
Client sends
  -> server receives
  -> memory write
  -> local WAL/journal durability
  -> replication/consensus condition
  -> ACK to client
~~~

Depending on engine and settings, an ACK does not always guarantee survival across every failure domain.

### 15.1. Mocks have zero durability

`when(save).thenReturn(success)` writes no WAL, disk blocks, or replicas.

### 15.2. One real node is still insufficient

Killing/restarting a single node tests local recovery, not synchronous replication or regional RPO.

### 15.3. Unknown outcomes

If the server commits and drops the response, the client sees a timeout. Tests need operation-ID oracles so side-effecting actions are not sent blindly twice.

### 15.4. Tests must log configuration

Write concern, read concern, consistency level, `fsync`/AOF, replication topology, and isolation settings all shape what passed.

---

## 16. TTL and expired data: emulators oversimplify this easily

Requirement:

> Sessions must not be accepted after `expiresAt`.

A fake might evict the session the instant its fake clock reaches `expiresAt`. Real engines often clean up asynchronously.

### 16.1. Correct safety invariant

\[
now\ge expiresAt\Rightarrow authorizationDenied.
\]

### 16.2. Physical deletion is separate

Test storage-cleanup policies if storage/retention requires them. Never treat physical deletion timing as the sole oracle for authorization.

### 16.3. Engine-specific TTL mechanics

MongoDB's TTL monitor, DynamoDB TTL deletion, Redis key expiration, and Cassandra TTL/tombstones behave differently. Consult version-specific docs and poll within appropriate bounds.

### 16.4. Avoid flaky timing

Inject an application `Clock`, probe boundaries around `expiresAt`, and run physical-cleanup checks only with bounded polling and realistic timeouts. Never demand millisecond physical cleanup when the engine makes no such promise.

---

## 17. CDC and streams: mock message listeners are insufficient

A pipeline:

~~~text
NoSQL write
   -> CDC/change stream
   -> event broker
   -> Java consumer
   -> search/read model
~~~

### 17.1. Contracts to test

- Insert/update/delete event shapes.
- Ordering scope.
- Resume/checkpoints.
- Retries and duplicate deliveries.
- Schema versions.
- Before/after image semantics.
- Log retention limits.
- Backfill + CDC races.
- Consumer idempotency.
- Recovery after restarts/failovers.

### 17.2. Fake streams hide real bugs

If a fake always emits ordered events exactly once, it never tests production duplicates, lag, or expired source log retention.

### 17.3. Run real streams

Apply mutations on the real engine, consume via the real driver/connector, track source versions/opaque tokens, and inspect downstream projections. Failover/resume tests require supporting topology.

### 17.4. Never assume global ordering

A partitioned stream is ordered within a partition, not across all partitions. Express requirements as per-key/per-entity version predicates.

---

## 18. Security also requires real integration tests

### 18.1. TLS

Verify trust chains and SAN hostnames/IPs. A mocked repository cannot verify that the driver rejects invalid server certificates.

### 18.2. Authentication

Test valid and invalid credentials/roles against the real engine or managed staging—never merely mock `authorize=true`.

### 18.3. Authorization

Verify Tenant A cannot read/modify Tenant B's records across APIs, direct DB roles, search indexes, and cache paths.

### 18.4. Managed service IAM

DynamoDB Local does not replace AWS IAM evaluation; testing IAM resource/action policies requires an authorized AWS staging environment.

### 18.5. Secrets and permissions

Never use production keys or PII in local integration tests. Use dedicated, narrowly scoped test identities and rotate/clean up routinely.

---

## 19. Even a real database process differs from production

Sources of divergence:

| Dimension | Local test | Production | Risk |
|---|---|---|---|
| Version | `mongo:7` | Different engine build | Semantics/feature drift |
| Topology | Single node | Replica set/sharded | Missing failover/quorums |
| Network | `localhost` | Multi-AZ/region | Different timeouts/partitions |
| Disk | Docker ephemeral | Persistent SSD/network volume | Different durability/latency |
| Auth | Disabled | TLS + RBAC/IAM | Permission bugs |
| Data | 100 records | 100 million records | Hot indexes/partitions |
| Workload | Sequential | Concurrent spikes | Races/throttling |
| Clock | Single host | Multi-host skew | Lease/expiry bugs |
| Config | Defaults | Tuned flags | Query/TTL/replication differences |
| Managed | None | Service quotas/control plane | Throttling/restore differences |
| Drivers | Dev version | Older deployed version | Retry/codec mismatches |

**Bringing real engines into CI is a huge step forward, yet it is not a certificate of production parity.**

---

## 20. Test environment as code: pin versions and configs

A test can pass “by luck” with image tag `latest` on a developer laptop while CI or production runs a different release.

### 20.1. Pin image versions

Use project-approved Docker image tags/digests. When testing upgrades, run an explicit version matrix rather than floating tags.

### 20.2. Pin Java driver versions

MongoDB Java Driver, DataStax/Apache Cassandra Java Driver, AWS SDK, Lettuce/Jedis, and Elasticsearch/OpenSearch clients differ in defaults and APIs across versions.

### 20.3. Pin schemas and configs

Provision indexes, tables, and roles using the application's real migration scripts. Avoid hand-rolled test shortcuts that omit validators, TTLs, read concerns, or index options.

### 20.4. Record topology

- Node/voter counts.
- Replica/shard assignments.
- Failure domains.
- Read/write settings.
- TLS/auth configuration.
- Storage backends.
- Endpoint discovery setup.

### 20.5. Never let local defaults mislead conclusions

A test with auth disabled does not validate production RBAC. A test with replica count 1 does not validate quorum write availability.

---

## 21. What Testcontainers brings to the table

**Testcontainers** launches container dependencies programmatically from test code—commonly paired with JUnit 5—letting integration suites run real database processes without pre-provisioned shared servers.

### 21.1. Strengths

- Clean environment per test suite.
- Dynamic host/mapped port allocation.
- Portable across Docker-compatible CI runners.
- Eliminates collisions across developer machines.
- Simplifies engine version matrices.
- Built-in lifecycle setup/teardown.
- Pairs cleanly with network/proxy containers for fault injection.

### 21.2. Limits

- Requires a container runtime and image pulls.
- Startup incurs time and CPU overhead.
- A single container is not automatically a multi-node cluster.
- Does not simulate regional outages, managed IAM, cloud throttling, or managed storage backends.
- Still requires explicit readiness checks, fixtures, schemas, and failure oracles.

### 21.3. Name things accurately

`MongoDBContainer` runs a **real MongoDB process inside a container**, not a mock MongoDB. `DynamoDB Local` inside a container remains a **local emulator/implementation**—Testcontainers does not magically turn it into managed AWS DynamoDB.

---

## 22. Java dependencies and JUnit 5

A Java 17 Gradle project can declare test dependencies using **project-approved versions**:

~~~kotlin
dependencies {
    testImplementation(platform(
        "org.junit:junit-bom:<approved-junit-version>"
    ))
    testImplementation("org.junit.jupiter:junit-jupiter")

    testImplementation(platform(
        "org.testcontainers:testcontainers-bom:<approved-tc-version>"
    ))
    testImplementation("org.testcontainers:junit-jupiter")
    testImplementation("org.testcontainers:mongodb")
    testImplementation("org.testcontainers:testcontainers")

    testImplementation(
        "org.mongodb:mongodb-driver-sync:<approved-driver-version>"
    )
    testImplementation(
        "redis.clients:jedis:<approved-jedis-version>"
    )
}

tasks.test {
    useJUnitPlatform()
}
~~~

**Coordinate syntax and BOM support depend on your chosen Testcontainers release.** Replace placeholders with verified compatible versions and artifacts; this snippet is an illustrative template, not a directly runnable `build.gradle.kts`.

### 22.1. Why avoid `latest`?

Under “the same test”, changing library versions silently alters APIs, retry defaults, serializers, and edge behaviors. Pinning preserves reproducibility.

### 22.2. Use strictly test-scoped credentials

Local MongoDB/Redis test containers hold synthetic data. Managed-staging integration suites require dedicated short-lived credentials with minimal permissions.

### 22.3. Do not treat reading this snippet as running Gradle

Adapt imports and module coordinates to match your real project stack.

---

## 23. Example 1 — Real Redis: verifying `SETNX` atomicity

Requirement: inside a test namespace, out of twenty concurrent requests racing for one key, **exactly one** creates the key.

Using a real Redis process launched by Testcontainers:

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.util.ArrayList;
import java.util.List;
import java.util.UUID;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;

import org.junit.jupiter.api.Test;
import org.testcontainers.containers.GenericContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.testcontainers.utility.DockerImageName;

import redis.clients.jedis.JedisPooled;

@Testcontainers
class RedisSetNxIntegrationTest {

    @Container
    static final GenericContainer<?> redis =
        new GenericContainer<>(
            DockerImageName.parse("redis:7.4")
        ).withExposedPorts(6379);

    @Test
    void onlyOneConcurrentCreateWins() throws Exception {
        String key = "it:lock:" + UUID.randomUUID();

        try (JedisPooled client = new JedisPooled(
                redis.getHost(),
                redis.getMappedPort(6379))) {

            int contenders = 20;
            ExecutorService pool =
                Executors.newFixedThreadPool(contenders);

            CountDownLatch start = new CountDownLatch(1);
            List<Future<Long>> outcomes = new ArrayList<>();

            try {
                for (int i = 0; i < contenders; i++) {
                    String requestId = "r-" + i;

                    outcomes.add(pool.submit(() -> {
                        if (!start.await(
                                10, TimeUnit.SECONDS)) {
                            throw new IllegalStateException(
                                "Start barrier timed out"
                            );
                        }

                        return client.setnx(key, requestId);
                    }));
                }

                start.countDown();

                long wins = 0;
                for (Future<Long> outcome : outcomes) {
                    if (outcome.get(
                            30, TimeUnit.SECONDS) == 1L) {
                        wins++;
                    }
                }

                assertEquals(1L, wins);
                assertNotNull(client.get(key));
            } finally {
                start.countDown();
                pool.shutdownNow();
            }
        }
    }
}
~~~

### 23.1. What this test proves

On the launched Redis instance, for the same key and `SETNX` API call, exactly one concurrent command created the key in the observed run when the test completes.

### 23.2. What this test does not prove

- That the key survives a crash/power loss.
- That the key replicated before primary failure.
- Absence of duplicate side effects on an external resource guarded by the lock.
- Distributed lease/fencing safety.
- Redis Cluster hash-slot or multi-key semantics.
- Identical behavior across all topologies or failure schedules.

### 23.3. Versions and images

`redis:7.4` is an example pinned tag. Real pipelines pin approved releases/digests, verify Testcontainers/Jedis compatibility, and record versions in test outputs.

### 23.4. Next extensions

Test TTLs, clock/expiry, failovers, duplicate request IDs, and stale owner epochs. Never rely on `SETNX` alone when work can outlive the lease.

---

## 24. Example 2 — Real MongoDB: conditional update racing for the last ticket

Specification:

> When one ticket remains, concurrent conditional writes targeting that document permit `available` to drop from 1 to 0 only once.

Java 17 + JUnit 5 + MongoDB synchronous driver + Testcontainers example:

~~~java
import static com.mongodb.client.model.Filters.and;
import static com.mongodb.client.model.Filters.eq;
import static com.mongodb.client.model.Filters.gte;
import static com.mongodb.client.model.Updates.combine;
import static com.mongodb.client.model.Updates.inc;
import static org.junit.jupiter.api.Assertions.*;

import java.util.ArrayList;
import java.util.List;
import java.util.UUID;
import java.util.concurrent.*;

import com.mongodb.client.MongoClient;
import com.mongodb.client.MongoClients;
import com.mongodb.client.MongoCollection;
import org.bson.Document;

import org.junit.jupiter.api.Test;
import org.testcontainers.containers.MongoDBContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.testcontainers.utility.DockerImageName;

@Testcontainers
class MongoConditionalReservationIT {

    @Container
    static final MongoDBContainer mongo =
        new MongoDBContainer(
            DockerImageName.parse("mongo:7.0")
        );

    @Test
    void onlyOneReservationWins() throws Exception {
        try (MongoClient client =
                MongoClients.create(mongo.getReplicaSetUrl())) {

            MongoCollection<Document> inventory =
                client.getDatabase("tickets_integration")
                      .getCollection("inventory");

            String eventId = "e-" + UUID.randomUUID();

            inventory.insertOne(
                new Document("_id", eventId)
                    .append("available", 1)
                    .append("held", 0)
            );

            int contenders = 20;
            ExecutorService pool =
                Executors.newFixedThreadPool(contenders);
            CountDownLatch start = new CountDownLatch(1);

            List<Future<Long>> effects = new ArrayList<>();

            try {
                for (int i = 0; i < contenders; i++) {
                    effects.add(pool.submit(() -> {
                        if (!start.await(
                                10, TimeUnit.SECONDS)) {
                            throw new IllegalStateException(
                                "Start barrier timed out"
                            );
                        }

                        return inventory.updateOne(
                            and(
                                eq("_id", eventId),
                                gte("available", 1)
                            ),
                            combine(
                                inc("available", -1),
                                inc("held", 1)
                            )
                        ).getModifiedCount();
                    }));
                }

                start.countDown();

                long successes = 0;
                for (Future<Long> effect : effects) {
                    successes += effect.get(
                        30, TimeUnit.SECONDS);
                }

                assertEquals(1L, successes);

                Document state = inventory.find(
                    eq("_id", eventId)
                ).first();

                assertNotNull(state);
                assertEquals(
                    0, state.getInteger("available")
                );
                assertEquals(
                    1, state.getInteger("held")
                );
            } finally {
                start.countDown();
                pool.shutdownNow();
            }
        }
    }
}
~~~

### 24.1. Why is this fundamentally different from a mock?

The real engine evaluates `available >= 1` and applies `$inc` on one document under concurrent contention. A naive mock returning `modifiedCount=1` for every call hides races or behaves unlike the engine.

### 24.2. Important caveats

This test **updates only a single inventory document**. It writes no reservation ledger, carries no request ID/idempotency check, tests no multi-document transaction, and does not prevent two API successes on retry after service faults.

### 24.3. Replica set in a container

`MongoDBContainer` with `getReplicaSetUrl()` provides a replica-set endpoint supporting replica-set features in the module's configuration. That does not make it a multi-voter production topology. Record the exact topology created.

### 24.4. Extending toward the full contract

Add multi-document transactions or a unique receipt model; test post-timeout retries, crashes around commit, client sessions, read concerns, and write concerns.

### 24.5. Cleanup/test isolation

Generate a unique event ID per test; depending on pipeline needs, isolate databases/collections and clean up safely when suites finish. Never run cleanup against production clusters.

---

## 25. Contract tests: sharing one test suite across adapters

When migrating from MongoDB to DynamoDB, protect the repository contract both before and after switching.

~~~java
import java.math.BigDecimal;
import java.util.Optional;

public interface OrderRepository {
    Optional<Order> find(
        String tenantId,
        String orderId
    );

    boolean updateAmountIfVersion(
        String tenantId,
        String orderId,
        long expectedVersion,
        BigDecimal newAmount
    );

    record Order(
        String tenantId,
        String orderId,
        BigDecimal amount,
        long version
    ) {}
}
~~~

### 25.1. Behavioral requirements in the contract suite

- Wrong tenant cannot read the order.
- Unknown order returns `Optional.empty()`.
- Stale version updates are rejected.
- Successful conditional updates increment version accurately.
- Monetary precision is preserved.
- Retries sharing an operation ID do not multiply effects.
- Read paths meet freshness contracts.

### 25.2. Run each adapter on its appropriate backend

- Source adapter → real MongoDB engine.
- Target adapter → DynamoDB Local for API-level checks.
- Target adapter → AWS DynamoDB staging for managed behaviors unavailable locally.

### 25.3. Contract tests do not replace design reviews

If the target GSI is eventually consistent whereas the old source path gave read-your-writes, both adapters passing basic CRUD does not prove the read-freshness contract holds.

---

## 26. DynamoDB Local: strong for API contracts, limited in managed fidelity

DynamoDB Local is useful for validating:

- AWS SDK request/response serialization and attribute mapping.
- Table creation.
- Primary-key access.
- `ConditionExpressions`.
- `UpdateExpressions`.
- Supported query, scan, and transaction APIs within local limits.
- Repository mapping and error handling for locally implemented cases.
- Fixtures without needing an AWS account.

### 26.1. Do not assume local fidelity for

- AWS IAM authorization.
- AWS VPC endpoints/network policies.
- Real Global Table multi-region replication.
- Production capacity allocation/throttling.
- CloudWatch metrics/control-plane mechanics.
- Managed PITR/backup/restore lifecycles.
- Production-equivalent Streams delivery semantics.
- Service quotas and scale behavior.
- Region or AZ failures.

Partial support varies across releases; always verify the **feature matrix of your exact Local build**.

### 26.2. Local endpoints commonly use HTTP

Point the SDK to the local endpoint strictly inside isolated tests. Never let local endpoints or dummy credentials leak into production configs.

### 26.3. Illustrative SDK setup

~~~java
import java.net.URI;

import software.amazon.awssdk.auth.credentials.AwsBasicCredentials;
import software.amazon.awssdk.auth.credentials.StaticCredentialsProvider;
import software.amazon.awssdk.regions.Region;
import software.amazon.awssdk.services.dynamodb.DynamoDbClient;

public final class LocalDynamoClient {

    public static DynamoDbClient forLocal(String endpoint) {
        return DynamoDbClient.builder()
            .endpointOverride(URI.create(endpoint))
            .region(Region.US_EAST_1)
            .credentialsProvider(
                StaticCredentialsProvider.create(
                    AwsBasicCredentials.create(
                        "local-test",
                        "local-test"
                    )
                )
            )
            .build();
    }
}
~~~

Strictly for isolated DynamoDB Local endpoints like `http://127.0.0.1:<mapped-port>`; credentials are dummy values never valid on real AWS. Manage client closing and table teardown across the test lifecycle.

### 26.4. Managed staging tests require real managed staging

To verify IAM denials, throttling, PITR, Global Tables, region failovers, or quotas, run authorized tests in a dedicated AWS test account/region with resource and cost controls.

---

## 27. LocalStack: service simulation does not equal full AWS semantics

LocalStack helps when integration flows span multiple AWS-style APIs like SQS, SNS, DynamoDB, and S3 in one local environment.

### 27.1. Where it adds value

- SDK endpoint wiring.
- Smoke-testing event-driven flows.
- Request shapes and orchestration across implemented behaviors.
- Account-free testing for baseline paths.

### 27.2. Always log version, edition, and config

Feature fidelity depends heavily on LocalStack version, edition, resource config, and exact API features invoked.

### 27.3. Do not over-extrapolate from green simulated runs

A simulated SQS→Lambda→DynamoDB workflow does not prove IAM policies, throughput limits, retries, ordering, DLQs, or failure domains match real managed AWS.

### 27.4. Feature coverage matrix

Document per feature:

~~~text
Feature: conditional DynamoDB update
Local emulator: PASS in version X
Managed staging: PASS in region Y
Production assumption: same API contract, monitored

Feature: IAM Deny on target table
Local emulator: NOT REPRESENTATIVE
Managed staging: REQUIRED
~~~

### 27.5. Never use emulators as compliance proof

Network/data residency, KMS key policies, auditing, and authorization controls must be verified on real infrastructure or backed by authoritative provider evidence.

---

## 28. Cassandra: one real node does not represent cluster consistency

Cassandra behavior depends closely on partition keys, replication factors, consistency levels, and peer state.

### 28.1. Suitable for single-node tests

- CQL schema migrations.
- Serialization/codec mapping.
- Partition/clustering key ordering.
- Basic reads and writes.
- Scoped conditional/LWT behavior.
- Configured TTL/tombstone mechanics.
- Driver prepared statements and connection basics.

### 28.2. Requires multi-node/multi-DC topologies

- `ONE`, `QUORUM`, `LOCAL_QUORUM` with realistic replica placement.
- Unavailable replicas.
- Coordinator failures.
- Hints, repair, and streaming.
- Consistency under network partitions.
- Node rejoins after downtime.
- Tombstone/repair horizons.
- Schema agreement across nodes.
- Multi-DC failure modes.

### 28.3. Avoid misinterpreting `R+W>N`

Quorum overlap underpins many consistency models yet does not automatically prove linearizability for every CQL operation—particularly conditional writes and multi-partition workflows with distinct semantics.

### 28.4. A single-node container does not solve cluster testing

A `CassandraContainer` or `GenericContainer` handles CRUD/CQL nicely, yet testing RF=3 or DC failover requires deploying a real multi-node topology and validating driver contact points/datacenter routing.

### 28.5. LWT and races

Race two clients on the same `IF` condition inside a real partition, verify `applied` outcomes and invariants, and expand to failovers/network faults when required by contract.

---

## 29. MongoDB: standalone vs. replica set vs. sharded cluster

### 29.1. Standalone process

Good for CRUD, query, index, and serialization checks, but unable to test replica elections, rollbacks, or replica-set-dependent features.

### 29.2. Replica set

Enables testing read preferences, sessions, majority write concerns, Change Streams, and transactions within supported setups.

### 29.3. Multi-member replica set

Necessary to test elections, secondary lag, step-downs, majority availability, and unknown commit outcomes.

### 29.4. Sharded cluster

Necessary when invariants rely on shard keys, mongos routing, distributed transactions, chunk migrations, or shard metadata.

### 29.5. Watch indexes and collations

In-memory fakes rarely reproduce unique partial indexes, collations, or aggregation pipelines—a strong reason to adopt the real engine early.

### 29.6. Change Streams

Trust resume/failover handling only after testing on a supporting topology with real fault injection. An always-ordered mock listener proves nothing comparable.

---

## 30. Redis: standalone server, Sentinel, and Cluster are three distinct scopes

### 30.1. Standalone server

Tests RESP protocol handling, atomic commands, Lua scripts, data structures, TTLs, and persistence flags on a single server.

### 30.2. Replication and failover

Testing how promotions retain or drop writes requires a primary/replica topology with failure injection.

### 30.3. Redis Sentinel

Tests primary discovery, Sentinel quorum/failover, and client reconnection.

### 30.4. Redis Cluster

Tests hash slots, `MOVED`/`ASK` redirections, multi-key slot restrictions, resharding, and per-slot availability.

### 30.5. `SETNX` is not fencing

A TTL-bounded lock does not stop a paused/stale holder from mutating an external sink. Mutual exclusion over side effects requires epoch/fencing guards at the destination.

### 30.6. RDB/AOF/ACK

A Lua script passing before a crash does not prove durability. Check persistence/replication/failover behavior against your RPO contract and save traces.

---

## 31. Elasticsearch/OpenSearch: queries, refresh, and cluster health

### 31.1. Needs the real engine for

- Analyzers and mappings.
- Tokenization and normalization.
- Numeric/date/text/keyword field types.
- Nested queries.
- Sorting/facets/aggregations.
- Index aliases.
- Refresh visibility.
- Optimistic concurrency/versioning.
- Index templates and ingest pipelines.

### 31.2. One node does not cover shard movement

A single-node container validates query responses yet misses replica allocation, node loss, shard relocation, and cluster-manager elections.

### 31.3. Read-model freshness

An acknowledged index response does not make the document searchable instantly. Test against refresh policies/watermarks rather than demanding “instant search” outside the contract.

### 31.4. Do not substitute embedded Lucene for full Elasticsearch

The Lucene API does not cover Elasticsearch/OpenSearch REST layers, distributed query execution, analyzer configs, mappings, aliases, or cluster shard coordination.

### 31.5. Large datasets

A 500-document index will not reveal query degradation across tens of millions of documents, segment merges, disk watermarks, or indexing bursts.

---

## 32. Couchbase: transactions/CAS, indexes, and multi-service clusters

Couchbase spans KV/document ops, CAS, SQL++/N1QL queries, indexing, multiple services, and cluster topologies.

### 32.1. Requires real-engine integration

- CAS updates/replacements.
- KV operations and codecs.
- Query indexes.
- Durability levels.
- TTL/expiration.
- Document size limits.
- Transactions within supported limits.
- SDK node discovery and routing.

### 32.2. Requires multi-node clusters

- Rebalancing.
- Failovers.
- Replica placement.
- vBucket ownership.
- Warm-up behavior.
- Service availability when a node drops.

### 32.3. Never call an HTTP JSON mock a Couchbase test

Stubbing Query-API JSON validates neither index freshness, KV consistency, nor CAS conflicts.

### 32.4. Version-specific behavior

Document exact Couchbase Server/SDK versions, active services, and capabilities rather than assuming one product name guarantees everything.

---

## 33. Test data must be realistic enough to expose bugs

Fixtures should cover:

- Normal baseline records.
- Legacy schema versions.
- Missing vs. explicit `null` fields.
- Number/decimal overflow and precision boundaries.
- Unicode/UTF-8/collation variants.
- Nested arrays and empty collections.
- Near-max item sizes.
- Large partitions and hot keys.
- Distinct IDs sharing identical timestamps.
- Multi-tenant data reusing identical logical IDs.
- Soft-deleted records and near-expiry TTLs.
- Mutations occurring mid-pagination.
- Duplicate idempotency keys.
- Out-of-order event versions.
- Concurrent update/cancel collisions.
- Invalid/expired credentials in security suites.

### 33.1. Synthetic data should not be uniformly random

Incorporate skew, spikes, and edge characteristics observed in production via approved metadata. Uniform random keys rarely create hot partitions.

### 33.2. Never use raw PII as test fixtures

Use synthetic or masked datasets. If an approved production subset is ever authorized, enforce isolated accounts, dedicated KMS keys, retention rules, strict RBAC, and clean logging.

### 33.3. Fixtures must match production migrations

If production relies on partial indexes, validators, TTLs, and ACLs, create them in test environments using real migration scripts.

---

## 34. Seeds, initial state, and cleanup

### 34.1. Determinism

Scope IDs by test namespace plus a logged random seed, and use controllable clocks for business TTL logic.

### 34.2. Zero test-order dependence

Test A must never rely on leftover records from Test B. On shared containers, isolate by database/table/keyspace/prefix or reset fixtures cleanly.

### 34.3. Cleanup can fail too

Always clean up in `finally`/teardown, while preserving critical diagnostic traces on failure before erasing evidence.

### 34.4. Never run destructive cleanup against the wrong environment

Enforce sentinel guards, endpoint allowlists, test-only credentials, and resource naming conventions. A `dropDatabase()` helper in an integration suite must be **incapable of targeting production**.

### 34.5. Container reuse

Reusing containers cuts startup time yet raises state-leakage risks if resets miss anything. Critical suites should prefer isolation and explicitly document reuse policies.

---

## 35. Testcontainers in CI: prerequisites

- A working Docker-compatible container runtime.
- Image pulls from approved registries/mirrors.
- Sufficient CPU, RAM, disk, and network quotas.
- Compatible Testcontainers, JUnit, and driver versions.
- Least-privilege container access on CI runners.
- No production credentials injected unnecessarily into CI jobs.
- Engine-appropriate startup probes and timeouts.
- Automated log/artifact capture on failures.
- Cleanup after both normal completion and job cancellation.

### 35.1. When CI lacks container support

Never silently fall back to mocks and report “integration passed”. Mark suites `SKIPPED_INFRA`/`NOT_RUN`, report the coverage gap, and schedule execution in an integration-capable runner.

### 35.2. Quotas

Multi-node Cassandra or Elasticsearch clusters consume substantial resources; place them in nightly lanes rather than blocking every PR.

### 35.3. Image security

Pin versions/digests, minimize privileged Docker flags, and scan images per organizational security policy.

### 35.4. Startup time is not a fixed constant

Startup slows down on busy CI nodes; use real readiness probes instead of `Thread.sleep(30000)`.

---

## 36. Multi-tier CI architecture

~~~mermaid
flowchart TD
    PR["Pull request"] --> U["Unit/model/mock tests"]
    U --> I["Real single-node Testcontainers"]
    I --> C["Real engine contract tests"]
    C --> R["Release candidate"]
    R --> N["Nightly multi-node/fault tests"]
    R --> M["Managed staging integration"]
    N --> G["Go/no-go evidence"]
    M --> G
    G --> D["Controlled deployment"]
    D --> P["Runtime reconciliation/monitoring"]
~~~

### 36.1. PR fast lane

Pure business rules, mappers, repository mock checks, and fast single-node engine tests.

### 36.2. Nightly lane

Multi-node clusters, partitions, leader failovers, repairs, long-running CDC, and soak/stress runs.

### 36.3. Release lane

Managed staging permissions, TTLs/Streams/PITR, capacity, realistic load, backup/restore drills, and security suites.

### 36.4. Production canaries

Never break quorums or delete production data to “test”. Canaries must stay tightly scoped with explicit rollback plans.

### 36.5. Flag missing lanes honestly

A PR might pass mocks while nightly multi-node suites are red; release gates must reflect policy for critical invariants.

---

## 37. Test oracles: avoid self-confirming the same bug

Suppose a Java service has a buggy `BigDecimal -> double` mapper. If the integration test reads the target back through that exact buggy mapper and compares against the pre-serialized object, both sides round identically and pass.

### 37.1. Canonical domain representation

Use approved canonical types:

~~~text
orderId: canonical string
amountMinor: exact integer
currency: ISO code
createdAt: UTC instant with required precision
tenant: authenticated scope
version: monotonic counter
deleted: explicit lifecycle status
~~~

### 37.2. Independent sources

- Payment provider receipts for payments.
- Reservation ledgers for inventory.
- Native database queries with proper consistency.
- Immutable event histories to prove transitions.
- A second independent invariant-checker implementation for high-risk paths.

### 37.3. Snapshot consistency

Never sum counters read from different shards at different instants and claim conservation broke. Use consistent cuts, transactional snapshots, or committed event replays.

### 37.4. Unknown is not a pass

If lag is severe or histories were dropped, invariants cannot be proven. Record `UNKNOWN` along with the reason.

---

## 38. Concurrency tests: more than just spawning threads

### 38.1. Start barriers

Force contenders to collide on the same key. Sequential execution misses read-modify-write races.

### 38.2. Multiple Java clients

Threads inside one JVM singleton might still accidentally synchronize on a JVM lock. Run multiple processes/clients to eliminate local serialization assumptions.

### 38.3. Targeted interleavings

Inject delays between read and write, after commit before ACK, or between DB commit and event publish using a fault proxy/harness.

### 38.4. Stateful models

Check return outcomes, final state, state transitions, and idempotency ledgers.

### 38.5. Repetition and seeds

Iterate across multiple schedules; store seeds, traces, container digests, and fault timings for reproduction.

### 38.6. One green concurrency run is not proof

Concurrency bugs are intermittent. Pair property/model testing with formal reasoning and production safeguards for critical invariants.

---

## 39. Fault injection: which points should fail?

Lifecycle of a write:

~~~text
A client sends request
B server receives
C server commits local state
D replicas acknowledge per policy
E server sends ACK
F client receives ACK
G CDC event is consumed
H external side effect completes
~~~

Fault scenarios:

| Point | Injected fault | Invariant to verify |
|---|---|---|
| Before B | Packet drop | Zero effect if request never arrives |
| Between B and C | Process crash | Proper rollback/recovery |
| After C, before F | Lost response | Unknown outcome + idempotent retry |
| Before D | Replica unavailable | ACK/durability obeys consistency contract |
| After D | Leader crash | Acknowledged writes survive per contract |
| Between F and G | CDC lag/restart | Replay loses zero events |
| After G, before H | Consumer crash | Intent is not dropped |
| After H, before consumer ACK | Duplicate redelivery | Side effects do not multiply |
| After backup, before restore | Delete request | Deleted records stay deleted per policy |

### 39.1. What proxies help with

Network proxies add latency and drop/reset TCP connections. However, proxies only affect traffic routed through them—they do not create disk corruption or internal engine elections on their own.

### 39.2. Clock skew

Be careful: shifting system clocks affects TLS certificates, TTLs, and cluster coordinators. Restrict clock faults strictly to approved isolated test nodes.

### 39.3. Unknown write results are a real state

A timeout never licenses the client to assume rollback. Oracles must consult authoritative ledgers.

### 39.4. Fault tests require safety boundaries

Never run destructive faults on production outside explicitly authorized programs; bound blast radius, cleanup, resource budgets, and incident escalation.

---

## 40. Network errors vs. database errors

A client may observe:

~~~text
ConnectTimeout
TLS handshake failure
ReadTimeout
ServerSelectionTimeout
ConditionalCheckFailed
NotPrimary / leader moved
UnprocessedItems
Throttling
TransactionConflict
~~~

Not all errors share the same semantics.

### 40.1. Connection failures before send

Sometimes you can confirm nothing left the client; if bytes might have transmitted, handle cautiously.

### 40.2. Timeouts after send

The write may already have committed; `UNKNOWN` is the proper classification absent an authoritative receipt.

### 40.3. Conditional conflicts

A failed precondition is a definite rejection—never retry indefinitely with the same stale version.

### 40.4. Throttling

Retry with bounded backoff/jitter within deadlines; unbounded retries trigger retry storms.

### 40.5. Mock error tests still add value

Use mocks to test Java handling per error category, then pair with real integration tests verifying **which concrete errors the real driver/engine throws** under those failures.

---

## 41. Consistency tests need an explicit contract

### 41.1. Read-your-writes

After a successful write, must the same session observe the new value on the specified read path?

### 41.2. Monotonic reads

Once a client reads version 8, may it later read version 6?

### 41.3. Linearizability

When a register, lock, or atomic condition must behave as a single real-time-ordered sequence of atomic operations, validate operation histories with a suitable checker/model.

### 41.4. Eventual convergence

Once writes stop and networks/streams stabilize, do replicas/projections converge within policy bounds?

### 41.5. Never conflate consistency with freshness SLOs

An eventual projection with p99 lag under 5 seconds is not linearizable. Conversely, quorum writes stay safe yet become unavailable when quorums are lost.

### 41.6. Version/watermark-based oracles

Inspect causal/session tokens, commit indexes, or source versions wherever engines expose them. Wall-clock timestamps alone are rarely enough.

---

## 42. Testing linearizability on real engines

Minimal counterexample history:

~~~text
write(x=5) invoked at t1, returned success at t2
read(x) invoked at t3 > t2, returned 3 at t4
~~~

With no intervening valid write under a linearizable contract, that is a violation.

### 42.1. Capture complete histories

Client IDs, operation IDs, invoke/response timestamps, keys, results, target node endpoints, and fault context.

### 42.2. Clocks

`System.nanoTime()` measures elapsed time within one JVM, not across hosts. Use a coordinator tracer, explicit clock-skew bounds, or causal ordering metadata.

### 42.3. Histories containing `UNKNOWN`

When a write times out, checkers must evaluate whether it could have committed rather than marking it failed automatically.

### 42.4. Engine guarantees vary by operation

Never assume all of MongoDB, Cassandra, DynamoDB, or Redis share one uniform consistency guarantee across every query and transaction mode.

### 42.5. When specialized tools help

High-criticality systems can adopt Jepsen/Elle-style history checkers or custom state-machine harnesses while staying clear on checker assumptions and bounds. Tools do not replace proper specs.

---

## 43. Using emulators responsibly: maintain a Limitations Ledger

Store a transparent descriptor alongside each suite:

~~~yaml
suite: dynamodb-local-order-contracts
tested:
  sdk: aws-sdk-java-v2
  engine: DynamoDB Local
  mode: isolated-container
  operations:
    - GetItem
    - UpdateItem with condition
    - TransactWriteItems within tested limits
  observations:
    - "No stale-version write was accepted in tested runs"
notProven:
  - IAM enforcement in AWS
  - realistic provisioned/on-demand throttling
  - global tables conflicts
  - PITR and region recovery
  - actual service availability SLO
followUps:
  - aws-staging-iam-deny-tests
  - aws-staging-throttle-budget-tests
  - cross-region-drill
result: "API_CONTRACT_PARTIALLY_VERIFIED"
~~~

### 43.1. Version and date everything

Emulators evolve rapidly; upgrading versions alters feature parity. Never recycle a years-old compatibility table as current proof.

### 43.2. Assign ownership

Who runs the follow-up tests, when, and are any of them release blockers?

### 43.3. Break down limits feature by feature

A DynamoDB Local suite may be solid for `ConditionExpression` while useless for IAM resource policies. Never summarize as “emulator is 90% accurate”, which is technically meaningless.

---

## 44. Test result statuses you must distinguish

| Status | Meaning | Counts as PASS? |
|---|---|---|
| `PASS` | Oracle verified within stated test scope | Yes, strictly within scope |
| `FAIL` | Counterexample/violation observed | No |
| `UNKNOWN` | Insufficient evidence to conclude | No |
| `NOT_RUN` | Test never executed | No |
| `SKIPPED_INFRA` | Missing Docker/cluster/account access | No |
| `NOT_COVERED` | Required scenario omitted from suite | No |
| `NOT_REPRESENTATIVE` | Environment fails to model asserted behavior | No |
| `FLAKY_UNRESOLVED` | Intermittent failure without root cause | Never treat as safe |
| `EXPECTED_REJECT` | Engine properly rejected negative input | May pass if oracle requires rejection |

### 44.1. Labels do not replace evidence

Every `PASS` record needs a test ID, scope, versions, oracle, seeds/traces, and execution timestamp.

### 44.2. Never mark “temporary PASS” for deadlines

If managed IAM or regional failover wasn't tested, record `NOT_COVERED` with explicit risk acceptance/owner—never paint it green.

### 44.3. Handle flakiness rigorously

An intermittently failing concurrency test likely uncovered a real race. Preserve the counterexample and trace rather than bumping test retries to hide it.

---

## 45. Per-invariant fidelity matrix

Example:

| Invariant | Mock | Real single-node | Real cluster | Managed staging |
|---|---|---|---|---|
| Negative quantity rejected | PASS | PASS | Optional | Optional |
| MongoDB atomic decrement | Unproven | PASS | PASS + fault tests needed | N/A |
| No double charge after unknown timeout | Policy test | Partial | Fault test | Provider sandbox reconciliation |
| Cassandra quorum availability | Unproven | NOT_REPRESENTATIVE | REQUIRED | Deployment-dependent |
| DynamoDB IAM tenant policy | Mock path only | DynamoDB Local: NOT_REPRESENTATIVE | N/A | REQUIRED |
| Redis key TTL deletion behavior | Fake clock rule | PARTIAL | Dedicated cluster/failover | Managed-specific semantics |
| MongoDB Change Streams failover | Listener mock | Partial | REQUIRED | Managed test if applicable |
| Search index freshness | Expected map only | Real index + refresh | Scale/replica tests | Scope-dependent managed integration |
| Node recovery/RPO | No | Crash recovery partial | REQUIRED | DR drill |

“PARTIAL” and “REQUIRED” describe coverage expectations, not pass/fail outcomes; standardize missing tests as `NOT_COVERED` paired with follow-ups.

---

## 46. Keeping CI fast without losing integrity

### 46.1. Share containers per suite

Static `@Container` instances amortize startup across tests in a class while keeping per-test data isolated.

### 46.2. Split lanes by risk

Fast PR lane for critical engine CRUD/index/CAS checks; nightly lane for multi-node/faults; release-candidate lane for managed staging.

### 46.3. Bound parallelism

Spinning up too many heavy containers concurrently causes CI swapping/OOMs and spurious timeouts. Enforce runner resource budgets.

### 46.4. Pre-seeded clean fixtures

Apply real migrations and deterministic generated datasets; avoid restoring dirty snapshots shared across unrelated suites.

### 46.5. Controlled image caching

Internal registries/mirrors stabilize CI while still pinning digests and enforcing security policies.

### 46.6. Never delete critical tests just to speed up builds

Move slow suites into the right lane with clear release gates, preserving visibility into coverage.

---

## 47. Metrics for the test harness itself

Monitor **test-harness health**:

- Container startup duration and failure rate.
- Readiness retry counts.
- Driver connection/server-selection latency.
- Successful vs. failed operations.
- Unknown outcome rate.
- Oracle verification duration.
- Test dataset sizes.
- Concurrency levels and fault schedules.
- Dropped traces/events.
- Assertion failure breakdown.
- Cleanup failure rates.
- Test DB CPU/memory/disk saturation.
- Image, driver, and config versions.
- Actual executed case counts.

### 47.1. A skipped test is never a success

If JUnit skips tests because Docker is missing, dashboards must surface the coverage gap prominently.

### 47.2. Missing traces weaken conclusions

A chaos run that drops request history during a crash leaves double-charge invariants `UNKNOWN`, never `PASS`.

### 47.3. Test infrastructure can fail too

A DB container killed by a CI runner OOM is not a controlled fault injection. Still investigate it, separating infrastructure noise from data correctness defects.

---

## 48. Error-handling tests: combining mocks and real engines

Practical workflow:

1. Use mocks to test **how the service reacts** to `WriteConflict`, throttling, or `UNKNOWN`.
2. Use real engines to verify **what exceptions/results the real driver produces** in those cases.
3. Inject faults to force commit/ACK timeouts and connection resets.
4. Consult operation ledgers / authoritative reads to classify outcomes.
5. Verify retry budgets and idempotency.
6. Run repeatedly under contention.
7. Document every fault scenario not yet simulated.

### 48.1. Not every fault is easy to trigger

Managed services rarely expose hooks to force internal leader failovers on demand. When untestable directly, log the limitation and rely on documented contracts plus compensating evidence.

### 48.2. Core negative cases

- Wrong tenant.
- Stale version.
- Invalid index/key.
- Untrusted TLS certificate.
- Missing permissions.
- Unsupported query shape.
- Oversized items.
- Throttling.
- Duplicate request IDs.
- Expired tokens.
- Unexpected schema versions.

### 48.3. Check for unintended mutations

Rejected requests must leave business state clean beyond allowed bounds—do not assert only the error message string.

---

## 49. 40-scenario integration/fidelity matrix

| ID | Test | Minimum suitable environment | Oracle / limitations |
|---|---|---|---|
| I01 | MongoDB null vs. missing field | Real MongoDB | Correct filter/mapping |
| I02 | BSON Decimal128 round-trip | Real MongoDB | Exact monetary amount |
| I03 | MongoDB compound index sort | Real MongoDB | Ordering/tie-breaks/index plan |
| I04 | MongoDB unique partial index | Real MongoDB | Duplicate rejection |
| I05 | MongoDB `$inc` last ticket | Real MongoDB | Single successful update |
| I06 | MongoDB multi-document rollback | Replica-set test | Zero partial commits |
| I07 | MongoDB step-down during commit | Multi-member replica set | Unknown outcome/retry resolution |
| I08 | MongoDB Change Streams resume | Replica set + faults | Zero lost/duplicate effects |
| I09 | Cassandra CQL mapping | Real Cassandra | Partition/clustering layout |
| I10 | Cassandra LWT concurrent conflict | Real Cassandra | `applied` outcome/CAS |
| I11 | Cassandra `LOCAL_QUORUM` loss | Multi-node/DC topology | Read/write contract |
| I12 | Cassandra offline stale replica | Real cluster/controlled rejoin | Zero zombie data |
| I13 | DynamoDB condition expression | DynamoDB Local + AWS staging | API semantics; managed behaviors separate |
| I14 | DynamoDB item size boundary | AWS staging or verified local support | Proper rejection |
| I15 | DynamoDB GSI read after write | AWS staging | Eventual visibility contract |
| I16 | DynamoDB IAM deny | AWS staging | Access denied |
| I17 | DynamoDB throttle/retry | AWS staging/bounded scenario | Retry budget honored |
| I18 | DynamoDB PITR restore | AWS staging/DR | Table/data/config integrity |
| I19 | DynamoDB Global Table conflict | Multi-region managed staging | Conflict resolution policy |
| I20 | Redis `SETNX` race | Single real Redis node | Exactly one create |
| I21 | Redis Lua atomic update | Real Redis | State invariant |
| I22 | Redis TTL/expiry behavior | Real Redis | Logical expiry vs. physical purge |
| I23 | Redis async failover | Primary/replica topology | Acked-write data-loss bounds |
| I24 | Redis Cluster `MOVED`/`ASK` | Redis Cluster | Client slot routing |
| I25 | Redis cross-slot multi-key op | Redis Cluster | Proper restriction/error |
| I26 | Elasticsearch text mapping | Real Elasticsearch | Analyzer behavior |
| I27 | Elasticsearch refresh visibility | Real Elasticsearch | Search freshness |
| I28 | Elasticsearch shard relocation | Multi-node search cluster | Availability/consistency |
| I29 | Couchbase CAS conflict | Real Couchbase | Stale version rejected |
| I30 | Couchbase rebalance | Multi-node Couchbase | Service/vBucket placement |
| I31 | Concurrent identical request ID | Real authority + ledger | At-most-once effect |
| I32 | Commit succeeds, response lost | Real DB + fault proxy | UNKNOWN/reconciliation |
| I33 | Tenant A reads Tenant B doc | Real API/DB role context | Zero leakage |
| I34 | Expired session still present | Real DB + app clock | Denied despite cleanup lag |
| I35 | CDC old event after newer event | Real stream + projection | Monotonic version guard |
| I36 | Delete followed by old backfill | Real target + ledger | Zero resurrection |
| I37 | Equal counts, differing IDs | Real stores + checker | Detect content mismatch |
| I38 | Lagging replica reads | Real multi-node cluster | Freshness contract |
| I39 | Restore from snapshot | DR/staging restore | Data invariants and RPO/RTO |
| I40 | Emulator passes, managed fails | Local vs. managed comparison | Explicit limitation report |

No single suite must run all 40 scenarios on every PR. Distribute them across tiers by severity and environment, ensuring critical uncovered cases appear prominently in release reports.

---

## 50. A complete test evidence record

Result record template:

~~~yaml
id: IT-ORDER-CAS-007
businessInvariant: no-lost-update
owner: order-platform
codeRevision: <git-sha>
testSuiteRevision: <git-sha>
environment:
  engine: MongoDB
  image: "mongo:<approved-version>"
  driver: "<approved-driver-version>"
  topology: single-member-replica-set
  storage: ephemeral-container-volume
  tls: test-configuration
  writeConcern: "explicitly-recorded"
  readConcern: "explicitly-recorded"
data:
  entities: 10000
  tenantCohorts: 20
  hotKeyDistribution: skewed
workload:
  clients: 20
  durationSeconds: 60
  randomSeed: 847201
faults:
  - none
oracle:
  source: authoritative-state-plus-request-history
  predicate: "no stale CAS accepted"
outcome: PASS
limitations:
  - "No multi-member failover"
  - "No region fault"
artifacts:
  - redacted-operation-history
  - container-logs
  - invariant-report
~~~

### 50.1. Never fabricate SHAs or versions

Test runners must populate placeholders with actual observed values. Never label a local run with production environment names.

### 50.2. Capture structured error context

Failures must save root context, observed error types, and reproduction steps—not just a bare `AssertionError`.

### 50.3. Redaction

Never store credentials, PII, TLS private keys, or access tokens inside artifacts.

---

## 51. From `PASS` to a release decision

A release readiness checklist should ask:

- Does every business-critical invariant have corresponding tests?
- Which tests ran only against mocks/fakes?
- Which tests ran against real engines?
- Which tests require multi-member topologies?
- Which managed-service behaviors remain untested?
- Do test environments match target versions and configs?
- Are concurrency, retries, and unknown outcomes tested?
- Are skewed data distributions and hot keys represented?
- Is the data correctness oracle independent?
- Are deletions, permissions, and tenant isolation tested?
- Have backup/restore/failover been exercised proportionate to release risk?
- Are any flaky/unresolved failures outstanding?
- Is there a named owner/risk acceptance for every gap?
- Are artifacts sufficient to reproduce failures?

### 51.1. Not every gap blocks every release

An organization might accept missing multi-region DR tests for a low-risk feature, yet gaps around duplicate payments or cross-tenant leaks must block release. Risk owners decide—not test frameworks.

### 51.2. Never replace scope with pass percentages

“98% tests pass” can disguise 2% failures in safety-critical tests. Reports should weight by invariant severity and coverage scope.

---

## 52. Runbook: moving a repository from mocks to real integration

### Phase A — Define the contract

1. List repository methods.
2. Map each critical method to its business invariant.
3. Classify query, atomicity, consistency, and transaction semantics.
4. Document input/output/error contracts.
5. Select authoritative oracles.

### Phase B — Choose environments

6. Pure mapping logic → unit/mock tests.
7. Query/index/CAS behavior → real engine.
8. Replica/quorum behavior → multi-node cluster.
9. Managed IAM/PITR/Global Tables → managed staging.
10. Document every behavior emulators fail to represent.

### Phase C — Build the test harness

11. Pin engine/driver versions and schema migrations.
12. Set up Testcontainers or isolated test resources.
13. Configure endpoints, TLS, auth, and connectivity.
14. Seed synthetic data and legacy cohorts.
15. Guard teardown so production can never be targeted.
16. Capture logs, traces, seeds, and versions.

### Phase D — Author tests

17. Baseline CRUD, queries, and serialization.
18. Uniqueness, indexes, and TTL behavior.
19. Atomic updates, CAS, and transactions.
20. Concurrent races and post-timeout retries.
21. Failover and replication in higher-topology environments.
22. Negative security cases.
23. CDC, restore, and reconciliation where required.

### Phase E — Evaluate evidence

24. Verify with independent oracles.
25. Classify `PASS`/`FAIL`/`UNKNOWN`/`NOT_COVERED`.
26. Record versions, timestamps, and fidelity tier.
27. Assign owners and follow-ups for limitations.
28. Wire suites into appropriate CI lanes.
29. Claim guarantees strictly within the tested scope.

---

## 53. Systematic diagnosis when an integration test fails

| Symptom | Likely root cause category | Evidence to gather |
|---|---|---|
| Container fails to start | Docker/image/resource limits | Startup logs, exit code |
| DB slow to become ready | Recovery/initialization | Readiness logs and timeouts |
| Driver fails to connect | Host/mapped port/DNS | Runtime endpoint URI |
| TLS failure | Truststore/SAN/certificate | Handshake errors |
| Auth failure | User/role/credentials | DB security logs |
| Migration DDL failure | Version/schema mismatch | Applied schema/version |
| Query output differs | Null/collation/index semantics | Exact query + fixture |
| Concurrent CAS fails | Race/wrong condition | Request history/versions |
| Sporadic timeouts | Pool/CPU/IO/network saturation | Client/DB metrics |
| CDC emits no events | Topology/feature flag/consumer | Source stream config |
| Count mismatch | Snapshot lag/write race | Watermarks and IDs |
| Emulator passes, managed fails | Missing managed behavior | Feature coverage ledger |
| Fails only in CI | Runner resources/scheduler/config | CI vs. local environment diff |
| Failover test skipped | Single-node topology | Test preconditions/gaps |
| Oracle lost trace | Instrumentation failure | Trace capture logs |
| Cleanup fails | Leaked namespace/permissions | Resource inventory |

### 53.1. Never “fix” by disabling verification

A TLS mismatch means fixing the SAN or truststore—never setting `trustAll=true`. A failing security test is signal to preserve.

### 53.2. Never mask slow queries by raising timeouts blindly

If a test fails due to slow table scans, raising timeouts hides the bug. Investigate indexes, query shapes, load, and runner resources.

### 53.3. Never downgrade real tests back to fakes for “stability”

If a real engine test catches an intermittent race, swapping in a mock strips away coverage. Isolate infrastructure flakiness from data correctness issues while keeping the assertion alive.

---

## 54. Exercise 1 — Building an application Fidelity Matrix

An application stack:

~~~text
Java Order API -> MongoDB
Redis -> idempotency cache
Kafka -> events
Elasticsearch -> search
Payment provider -> capture/refund
~~~

Tasks:

1. List 10 business invariants.
2. For each invariant, choose mock, real single-node, real cluster, or managed staging.
3. Explain why a lower tier is insufficient.
4. Define the oracle and evidence to capture.
5. List at least three `NOT_COVERED` items after the PR lane.
6. Propose nightly and release lanes.
7. Identify critical go/no-go release blockers.

---

## 55. Exercise 2 — Spotting an overly safe fake

A fake repository:

~~~java
public synchronized boolean reserve(
        String eventId, int quantity) {

    long current = available.get(eventId);
    if (current < quantity) return false;

    available.put(eventId, current - quantity);
    return true;
}
~~~

In production, the service issues separate `GET` then `PUT` operations.

Tasks:

1. Explain why the fake behaves more safely than production.
2. Write an interleaving that oversells inventory.
3. Define the business invariant and oracle.
4. Pick a conditional write mechanism on a real engine.
5. Design a 20-client concurrency test.
6. Extend it to test `requestId`/idempotency.
7. Identify a failure mode appearing only on failover.

---

## 56. Exercise 3 — DynamoDB Local vs. AWS staging

A Local suite passed:

~~~text
GetItem
PutItem
UpdateItem ConditionExpression
Query GSI
~~~

Product requirements:

~~~text
IAM blocks cross-scope tenants.
GSI has a measured freshness SLO.
Region-loss RPO <= 5 minutes.
Retries never create duplicate orders.
~~~

Tasks:

1. Show which requirements Local can partially validate at the API level.
2. Show which require AWS staging or DR drills.
3. Design negative IAM deny tests.
4. Design a read-freshness test.
5. Define the idempotency contract.
6. Write the limitations ledger.
7. Explain how to stop dummy credentials from reaching production.

---

## 57. Exercise 4 — Testing MongoDB transactions

Two collections:

~~~text
inventory
reservations
~~~

Business rules require creating a reservation and decrementing stock to be all-or-nothing.

1. Write preconditions and postconditions.
2. Configure a MongoDB replica-set test environment.
3. Test successful transaction commit.
4. Inject an exception before commit.
5. Verify abort leaves no orphan documents.
6. Inject a timeout at commit/ACK.
7. Verify unknown-outcome resolution/retries.
8. Run concurrent reservations competing for the last ticket.
9. State the limits of a single-member test topology.

---

## 58. Exercise 5 — Testing Cassandra consistency

A keyspace has `RF=3` and the Java API uses `LOCAL_QUORUM`.

Tasks:

1. Propose a minimal meaningful test topology.
2. Explain why a single-node `CassandraContainer` is insufficient.
3. Seed partition keys and data distribution.
4. Test single-replica failure.
5. Test multiple replica failures in the local DC.
6. Distinguish `Unavailable` from timeouts.
7. Review read-after-write guarantees.
8. Explain why `R+W>N` alone does not prove multi-table transactions.
9. Capture fault traces and recovery criteria.

---

## 59. Exercise 6 — Redis TTL and failover

A service stores in Redis:

~~~text
idempotency:<chargeId>
lease:<resourceId>
session:<userId>
~~~

Tasks:

1. Classify the business invariants per key pattern.
2. Test TTL logic against a real Redis server.
3. Explain why physical deletion is not authorization expiry.
4. Write a `SETNX` concurrency test.
5. Build a primary/replica failover test.
6. Quantify potential data loss from asynchronous replication.
7. Design fencing for stale lease holders.
8. State which tests remain unproven by mocks/fakes.

---

## 60. Exercise 7 — Writing a bounded Test Report

A team observes:

~~~text
Mock tests: 500 PASS
DynamoDB Local: 120 PASS
Real MongoDB single node: 40 PASS
Redis Cluster tests: NOT_RUN
Managed IAM tests: NOT_RUN
Payment idempotency fault test: FAIL once
~~~

Tasks:

1. Write a transparent report hiding zero gaps.
2. Separate potential regression vs. infrastructure failure.
3. Identify release blockers.
4. Assign follow-up owners and deadlines.
5. Specify artifacts to save for reproducing the payment failure.
6. Explain why “660 tests passed” is misleading.
7. Draft a concise technical-risk brief for the product owner.

---

## 61. Exercise 8 — Designing an end-to-end test strategy

A NoSQL system requires:

- Fast PR feedback.
- Real database driver integration.
- Concurrency/CAS/transaction testing.
- Multi-region failover verification.
- Backup/restore validation.
- Source/target migration checks.
- Security/TLS/IAM checks.
- Peak load resilience.
- Controlled CI cost.
- Traceable test histories.

Design a plan covering:

1. Unit/mock suite.
2. Testcontainers real-engine suite.
3. Multi-node fault suite.
4. Managed staging suite.
5. Chaos/DR drills.
6. Representative test fixtures.
7. Oracle and invariant catalog.
8. Fidelity/limitations ledger.
9. Owners and release gates.
10. `PASS`/`FAIL`/`UNKNOWN`/`NOT_COVERED` reporting.

Never frame the plan as a promise that finite tests prove absolute distributed safety under every failure mode.

---

## 62. Common misconceptions

| Misconception | Accurate understanding |
|---|---|
| “Passing mocks means the DB works.” | Mocks test programmed service assumptions, not engine semantics |
| “A `HashMap` fake acts like NoSQL.” | No real indexes, consistency, durability, or error modes |
| “A `synchronized` fake proves thread safety.” | Can be artificially safer than multi-instance production |
| “An emulator is the real managed service on localhost.” | API fidelity is partial |
| “Passing LocalStack means AWS IAM works.” | IAM requires real managed staging/policy checks |
| “DynamoDB Local simulates regional failures.” | Unsupported and cannot be inferred |
| “A real-engine container already tests quorums.” | One node has no distributed cluster topology |
| “MongoDB `getReplicaSetUrl` implies multiple voters.” | Container modules often boot single-member replica sets |
| “One Cassandra node validates `LOCAL_QUORUM` outages.” | Requires real RF/multi-replica topology |
| “Redis Lua atomicity means durable across failovers.” | Atomic execution differs from replication durability |
| “Redis `SETNX` is a distributed fencing lock.” | Requires epochs/fencing at the sink |
| “Local Elasticsearch search proves shard recovery.” | Multi-node shard mechanics remain untested |
| “DB ping success proves transactions work.” | Ping tests connectivity only |
| “Matching counts mean matching contents.” | IDs, types, deletes, and invariants may diverge |
| “A query returning 10 records scales fine.” | Planners, indexes, and partition skew change at scale |
| “Mocking timeouts tests unknown commits.” | Real commit+lost-ACK scenarios and reconciliation are needed |
| “One green concurrency test proves races impossible.” | Finite schedules leave untested interleavings |
| “`Thread.sleep` stabilizes eventual tests.” | Use bounded polling and watermarks |
| “TTL purges items physically at exact `expiresAt`.” | Cleanup can run asynchronously |
| “Mock event listeners prove CDC recovery.” | Resume/replay/failover needs real streams |
| “New drivers preserve identical error/retry semantics.” | Defaults, codecs, timeouts, and retries can change |
| “Test DB config need not match production.” | Config flags directly alter semantics |
| “Docker `latest` tags are reproducible.” | Tags move as new versions release |
| “Skipping tests without Docker counts as green.” | Report `NOT_RUN`/`SKIPPED_INFRA` |
| “Retry flaky correctness tests until green.” | May hide real races |
| “Single-node crashes mimic region loss.” | Distinct failure domains |
| “High pass counts offset one critical fail.” | Safety/tenant/payment gates depend on severity |
| “If an index exists in code, no integration test is needed.” | Query shape and index usage must be verified |
| “Emulator suites certify compliance.” | Security/residency requires real infrastructure evidence |
| “Real engines make unit/mocks obsolete.” | Unit/mocks remain ideal for fast pure policy logic |
| “More integration tests everywhere is always better.” | Stratify by risk and cost |
| “Use production secrets so staging feels real.” | Violates least privilege and raises exposure |
| “Reports only need PASS/FAIL.” | Include `UNKNOWN`/`NOT_COVERED`/`NOT_REPRESENTATIVE` |
| “Zero errors means correctness holds.” | Always check an independent oracle |
| “Passing on version X guarantees all versions.” | Re-validate across engine/driver upgrades |
| “Eventual replica reads prove current truth.” | Replicas can lag |
| “RPO/RTO can be proven with mocks.” | Requires real backup/restore drills |
| “Passing load tests proves zero corruption.” | Collect histories and run invariant checkers |
| “Drop tests for features emulators lack.” | Document the gap and follow up on staging |
| “A container test covers the full distributed system.” | Always state exact topology and operation scope |

---

## 63. Checklist for a high-value integration suite

- [ ] Concrete business requirement/invariant attached.
- [ ] Tested scope and **unproven limits** documented explicitly.
- [ ] Appropriate fidelity tier chosen (mock/fake/emulator/real engine/cluster).
- [ ] Driver and server versions pinned.
- [ ] Production-matching schemas, indexes, and migrations applied in tests.
- [ ] Connection, endpoint, TLS, and auth match what is being verified.
- [ ] Real-engine tests exercise the real production repository adapter.
- [ ] Data covers boundaries, legacy cohorts, null/missing, large items, and hot keys.
- [ ] Negative tenant-isolation and authorization tests included.
- [ ] Atomic/CAS/transaction tests cover critical writes.
- [ ] Concurrency tests use barriers and multi-client contention.
- [ ] Timeout/unknown-commit retries verified.
- [ ] Independent oracles and authoritative source checks in place.
- [ ] Consistent snapshot/watermark reads used where required.
- [ ] Eventual replica reads never used to assert strong correctness.
- [ ] Logical TTL checks separated from physical cleanup timing.
- [ ] CDC/stream duplicate, ordering, and resume tests included when used.
- [ ] Multi-node/failover tests run for distributed contracts.
- [ ] Managed staging tests run for IAM/PITR/Global Tables when needed.
- [ ] Data sizes and workloads align with scale assumptions.
- [ ] Zero accidental use of production credentials or production data.
- [ ] Cleanup strictly scoped so production cannot be deleted.
- [ ] Resource limits and readiness probes configured.
- [ ] Random seeds and operation IDs logged during concurrency runs.
- [ ] Failure traces/logs captured and properly redacted.
- [ ] Outcomes separate `PASS`/`FAIL`/`UNKNOWN`/`NOT_RUN`.
- [ ] `SKIPPED`/`NOT_REPRESENTATIVE` never counted as `PASS`.
- [ ] Limitations ledger maintained per feature, emulator, and version.
- [ ] Versions, configs, and topologies attached to test reports.
- [ ] Fast PR lane separated from slow fault/managed lanes.
- [ ] Named owners assigned to critical gaps and release gates.
- [ ] TLS/consistency/durability never weakened just to turn tests green.
- [ ] Flaky tests never hidden behind unlimited retries.
- [ ] Security, deletion/restore, and idempotency tested when in scope.
- [ ] Critical test runs carry timestamps and evidence freshness.
- [ ] Reports never claim guarantees beyond the tested scope.
- [ ] Maintenance schedule exists when engines, drivers, schemas, or topologies evolve.

---

## 64. Summary

**Trustworthy NoSQL testing is not choosing between mocks and real databases—it is routing each correctness question to an environment capable of answering it.** Mocks excel at validating business orchestration. Emulators help exercise partial APIs. Real engines prove queries, indexes, serialization, and single-node atomic semantics. Real clusters are essential for replication, quorums, and failovers. Managed staging and restore drills cover behaviors local containers cannot reproduce.

Ten key principles:

1. **Tie every test to an invariant/contract before picking tools.** The goal is protecting business behavior, not inflating test counts.
2. **Mocks cannot verify database semantics.** Anything mocked must be tested at another tier or recorded as a limitation.
3. **Emulators do not equal managed services.** Track exact feature coverage, versions, and untested APIs.
4. **A single-node real engine does not prove distributed cluster behavior.** Elections, replication, partitions, and DR require dedicated topology and fault tests.
5. **Test through the real Java driver and production adapter.** Serialization, errors, retries, connection pools, and protocol behavior are core parts of integration.
6. **Use independent oracles, consistent evidence, and operation histories.** A clean API success does not guarantee stored data, receipts, or side effects are valid.
7. **Cover concurrency and unknown-outcome scenarios.** Hard bugs emerge between commit, ACK, failover, and retry.
8. **Make data, versions, and configs representative and reproducible.** Never infer production parity from default container settings.
9. **Tier CI with clear lane scopes.** Fast unit tests and nightly/managed suites complement each other rather than substituting.
10. **Report `PASS`, `FAIL`, `UNKNOWN`, and `NOT_COVERED` honestly.** Unrun tests or unrepresentative environments are never safety proof.

> **Takeaway: “Mocks verify whether our code reacts as we assumed. Real engines verify whether the database behaves as we expect. Real clusters and managed environments test our distributed and operational assumptions. Always state clearly what each layer proved—and what it did not.”**
