# Testing Read-After-Write, Stale Reads, and Connection Session Changes in NoSQL

## 1. Scenario: Updating a Profile and Immediately Seeing Old Data

A Java application lets users update their delivery address:

```text
                 NoSQL primary                 Replica / cache
                        |                             |
Client A -- WRITE v11 ->|                             |
         <-- SUCCESS ---|                             |
                        | -- async replication -----> |
Client A -- READ ------------------------------------->|
         <-- v10 (old address) ------------------------|
```

The user sees "Update successful," yet a read immediately afterward returns the old address. Reloading again or opening the app on another device may yield different results.

An engineer tests using the same connection to the primary node and always sees the new data. The test is marked *PASS*. However, production uses connection pools, load balancers, read replicas, caches, and may open new sessions after timeouts. The test **verified only one path**, failing to prove read-after-write behavior across other paths.

An even trickier scenario:

```text
T0: Session S1 reads profile revision 10.
T1: Session S1 writes revision 11; receives acknowledged success.
T2: Client reconnects; session S2 reads revision 10.
T3: S2 reads revision 11.
T4: A cache or another replica returns revision 10 again.
```

The result at T2 violates **read-your-writes** if the application contract promises read-your-writes across reconnects. The result at T4 also implicates **monotonic reads**: once revision 11 has been observed, reads should never regress to revision 10 within the promised session-guarantee scope.

The goal of this lesson, in the **Correctness Testing** chapter of the **Database NoSQL** module, is to turn vague claims like "our NoSQL is consistent" into **repeatable operation histories, observation conditions, and experiments**, especially when clients switch sessions, nodes, regions, or read through derived data layers.

## 2. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **read-after-write / read-your-writes**, **monotonic reads**, **causal consistency**, **linearizability**, and **eventual consistency**.
2. Identify whether a guarantee applies per **key, partition, client, session, connection, process, user, or system-wide**.
3. Write **test oracles** grounded in source revisions or operation IDs rather than subjective impressions that data "looks fresh."
4. Interpret write acknowledgments, durability, read concerns, quorums, and exact guarantee scopes per NoSQL engine.
5. Capture read/write histories containing invocation/completion times, session IDs, endpoints/nodes, revisions, and error classes.
6. Test stale reads across replicas, caches, search indexes, connection switches, and region switches.
7. Build deterministic experiments with barriers, bounded fault injection, stress tests, and reconnect recovery checks.
8. Write a Java 17 test harness using abstract interfaces to verify consistency contracts.
9. Compare MongoDB, Cassandra, DynamoDB, Redis, Elasticsearch/OpenSearch, Cosmos DB, and Neo4j options without slapping simplistic labels on entire products.
10. Identify mitigations: session tokens/bookmarks, leader/read routing, strong reads, version gates, bounded retries, or UX adjustments where weak consistency is acceptable.

## 3. Definitions to Align On Before Testing

| Concept | Concrete Statement |
|---|---|
| **Read-after-write / RYW** | After a session completes a successful write, subsequent reads in that session observe that write or a newer state |
| **Monotonic reads** | A session never observes data regressing to an older version than one it already observed |
| **Monotonic writes** | Writes within the same session execute in their specified order |
| **Writes-follow-reads** | Writes issued after a read respect causal ordering relative to the read data |
| **Causal consistency** | Causally related operations are observed in causal order; concurrent independent writes may differ in order |
| **Linearizability** | Each operation appears to take effect at a single point between invocation and response, respecting real-time order |
| **Eventual consistency** | When updates cease, replicas converge under the system's liveness assumptions |
| **Bounded staleness** | Data lags by no more than a defined version or time bound per the model |

### RYW Is a Session Guarantee

Suppose writer A creates revision 11 and receives success, then reads within the same session A:

```text
write(v11) ---- ACK ---- read() => v10
``

If the contract promises read-your-writes, this is a **violation**. However, if independent reader B has received no causal context from A and the service promises only session consistency, B reading v10 may be **permitted**.

### Linearizability Is Stronger Than RYW Within Its Scope

For an object with linearizable reads/writes, any read **starting after** a successful write completes must observe that write or a later state, regardless of client or session. RYW applies only within the contracted session or causal context.

### Do Not Equate Eventual Consistency with "Unlimited Staleness Is Fine"

Eventual consistency relies on assumptions that the system makes progress, faults clear, and replication/reconciliation proceeds. Products may also publish freshness SLAs or bounded staleness; measure against the **published contract**.

## 4. RYW Does Not Always Mean Returning the Exact Value You Just Wrote

Two clients may write to the same object:

```text
Client A writes status=PAID, revision=11, receives success.
Client B subsequently writes status=CANCELED, revision=12.
Client A reads status=CANCELED, revision=12.
```

This is **not** a read-after-write failure: A observed a **newer** state. A naive assertion:

```java
assertEquals("PAID", read().status());
```

will falsely fail whenever a valid concurrent write supersedes yours.

### Better Test Oracle

When the model provides a totally ordered source revision per entity:

```text
observedRevision >= acknowledgedWriteRevision
```

However, **increasing versions** prove what you intend only when:

- Revisions are issued by a trusted authority.
- Ordering is meaningful on that exact entity/partition.
- Versions do not reset across delete/recreate without an incarnation/epoch.
- The read payload matches the business state at that revision.
- Under concurrent branches or vector clocks, you do not compare versions as a fake scalar integer.

If the system uses merges, CRDTs, or per-field versions, build oracles around **causal dominance or invariants** rather than assuming one scalar revision suffices.

## 5. Guarantee Scope Matters More Than Labels

A contract table should specify:

| Scope | What Can Be Promised | What Cannot Be Inferred |
|---|---|---|
| Single physical connection | Requests on the same socket may hit the same backend | Reconnects preserve session metadata |
| Single SDK session | Driver carries causal/session metadata | Session is thread-safe or eternal |
| Single process / JVM | App can track minimum revisions in RAM | App restarts preserve RYW |
| Single login / user session | Token can travel across requests | Token follows user across devices |
| Single entity / partition | Guarantees scoped per key or partition | Cross-partition total order |
| Single region | Regional read/write policies | Instant cross-region visibility |
| Whole service | Router/SDK may provide higher-level contracts | Every downstream cache/search automatically complies |

### Defining "Session" in Tests

Never write "same session" without specifying:

- A driver session object or a TCP connection?
- A user's web authentication session?
- A client SDK instance?
- A logical session ID stored in a distributed store?
- Which session token, bookmark, or revision comprises the context?
- Does context cross HTTP gateways, message buses, app restarts, or mobile devices?

**Application sessions** and **database driver sessions** are distinct concepts. An HTTP backend may allocate a brand-new database session on every request even though the user holds the same login cookie.

## 6. Separating Read-After-Write, Read-Your-Writes, and Monotonic Reads

History:

```text
S1: write X=1 [ACK]
S1: read X -> 1
S1: read X -> 0
```

The second read violates both:

- RYW, because it sees a state older than S1's write.
- Monotonic reads, because it regresses to `0` after observing `1`.

Another history:

```text
S1: read X -> 5
S1: read X -> 4
```

Violates monotonic reads if revisions `5` and `4` are comparable, **even though S1 never wrote anything**. Thus, a write-then-read-once test fails to cover monotonic reads thoroughly.

### What Read-Your-Writes Does Not Solve

RYW does not automatically guarantee:

- Another client sees the write immediately.
- Atomic snapshots when reading multiple keys.
- Protection against concurrent stale overwrites.
- No double-commits on write timeouts.
- Cross-region failover with RPO=0.
- Global total ordering across all operations.

**Each property needs its own test oracle.**

## 7. Write Contracts: What Does "ACK" Mean?

An RYW test begins after a "successful write." Yet success requires definition:

```text
Client -- write request --> Database
    |
    +-- accepted into memory?
    +-- written to leader?
    +-- persisted in journal/WAL?
    +-- replicated to quorum?
    +-- visible to same node?
    +-- visible to read replicas?
```

### Critical Questions

1. Under which contract does a success response mean the **write committed**?
2. What is the write concern / consistency level?
3. Is the operation a put, replace, conditional update, or append delta?
4. Is there asynchronous indexing or refresh after commit?
5. On response timeout, is commit status unknown?
6. After failover to a new leader, does the acknowledged write survive?

### Do Not Equate ACK with Global Durability

A primary may ACK a local write before replication completes depending on configuration. Reading a lagging replica returns stale data; if that primary crashes, some ACKed writes may not survive per desired durability contracts. Measure **read visibility** and **post-failure durability** separately.

## 8. Read Concern and the Full Read Path

In practice, a `read()` may traverse several layers:

```text
Java service
   |
   +-- in-process cache
   +-- Redis cache
   +-- load balancer / region router
   +-- database primary / leader
   +-- database replica
   +-- search / materialized view
``

A stale response from Redis does not prove the core NoSQL database has weak read concern. Conversely, testing direct primary reads proves nothing about API RYW when production routes through caches.

### Separate Two Types of Tests

**Storage contract tests:** read and write directly through the driver with explicit settings to test datastore guarantees.

**End-to-end service contract tests:** traverse the exact HTTP, cache, routing, and authorization path users hit to verify application guarantees.

On failure, compare both to isolate the layer:

| Direct Storage | End-to-End API | Hypothesis |
|---|---|---|
| Pass | Pass | Tested path satisfies contract |
| Pass | Fail | Cache, routing, app session, or read model |
| Fail | Fail | Consistency mode, replica lag, or test setup |
| Fail | Pass | App may compensate via primary routing/version gates/cache; inspect contract |

## 9. Define Staleness by Version, Not Only Wall Clocks

Response:

```json
{
  "orderId": "O100",
  "status": "PENDING",
  "revision": 10,
  "sourceCommittedAt": "2026-11-14T10:00:00Z"
}
```

The writer ACKed revision 11; the reader returned revision 10. For the same source entity, that is a **stale read** under entity ordering.

### Measuring Lag by Time

Given an authoritative commit timestamp \(t_c\) and read observation \(t_r\), a rough measure is:

\[
\mathrm{StalenessAge}\approx t_r-t_c
\]

However, this is valid only when clocks are trustworthy and timestamps share consistent semantics. Across replicas with clock skew, client clocks cannot prove server snapshot ages by themselves.

### Stronger Measurement

- Capture **revision / commit sequence / source log position** at write ACK.
- Capture observed revision on read.
- Where the source provides per-key total order, check `observed >= expected`.
- Measure elapsed time with a monotonic client timer until the revision appears.
- Report clock-derived freshness metrics separately with uncertainty bounds.

### Distinguish Missing from Stale

A `404` immediately after an insert can also reflect stale visibility if a replica or cache has not seen the insert yet. A deleted record still appearing after deletion is **stale resurrection**, requiring tombstone/revision oracles.

## 10. Test Outcome Model

A test produces more than `PASS`/`FAIL`:

```text
PASS:
  observed contract satisfied under known settings

FAIL:
  confirmed violation with trustworthy history

INCONCLUSIVE:
  insufficient evidence, ambiguous commit, telemetry gap,
  wrong scope, token expired, uncontrolled concurrent writer
```

**`INCONCLUSIVE` must never be counted as `PASS`**, nor should you blame the datastore when test setup cannot support a conclusion.

### History to Retain

```json
{
  "runId": "RYW-2026-11-14-001",
  "entityId": "synthetic-order-001",
  "sessionId": "logical-S1",
  "writerAckRevision": 11,
  "readObservedRevision": 10,
  "writeResultClass": "ACKNOWLEDGED",
  "readResultClass": "SUCCESS",
  "route": "replica-in-zone-B",
  "writeCompletedAt": "2026-11-14T10:01:10Z",
  "readInvokedAt": "2026-11-14T10:01:11Z",
  "consistencyMode": "configured-mode",
  "verdict": "FAIL_IF_RYW_PROMISED_FOR_SCOPE"
}
```

These IDs and timestamps are **synthetic**. Production histories must mask PII/tokens and avoid dumping raw payloads.

## 11. "Start Reading After Write Finishes" Is Mandatory

Compare two histories:

```text
History A:
write invocation 10:00:00
read invocation  10:00:01
write ACK        10:00:02
read returns old 10:00:03

History B:
write invocation 10:00:00
write ACK        10:00:02
read invocation  10:00:03
read returns old 10:00:04
```

History A has **overlapping** operations; returning old data does not necessarily violate linearizability or RYW depending on session ordering and contract. History B is decisive: the write completed before the read started.

### Use Barriers Instead of Arbitrary `sleep`

In tests:

1. Issue write on a unique test key.
2. Await write completion **per API contract**.
3. Record ACK/revision and release a latch.
4. Only after the latch opens, issue the read.
5. Classify output with timeouts, without treating every timeout as stale.

`Thread.sleep(1000)` never proves causal ordering; it only adds delay.

## 12. Read-After-Write Experiment Matrix

| Configuration | Write | Read Right After ACK | What to Check |
|---|---|---|---|
| Same session, same connection | v11 | Same path | Baseline RYW |
| Same logical session, new physical connection | v11 | Reconnect | Does driver session context survive? |
| New driver session, same Java client | v11 | Replica | Does guarantee span driver sessions? |
| New JVM, same user identity | v11 | Replica | Token/revision propagation |
| New device, same user | v11 | Different region | App-level session guarantee |
| Same session, switch primary → secondary | v11 | Replica | Causal read / bookmark / concern |
| App API, Redis cache hit | v11 | Cache | Invalidation / version gate |
| Search index | v11 | Immediate search | Async refresh / freshness contract |
| Failover between ACK and read | v11 | New primary | Durability and post-failover RYW |
| Network partition | v11 ACK per policy | Minority / majority path | Availability vs. consistency trade-off |

### Test Against Promised Scope

If an engine promises causal consistency **only when carrying the same session context**, creating an independent session without passing the causal token **does not prove the engine broke its guarantee**. It is, however, a valid test of the application contract if the app promises RYW across login sessions or devices.

## 13. Parameters to Pin for Reproducibility

A test report needs:

```yaml
test:
  id: "ryw-session-switch"
  environment: "isolated-test"
  source:
    engine: "specified-nosql"
    version: "documented"
    cluster_id: "test-cluster"
    topology: "3 replicas across 3 fault domains"
  client:
    driver_version: "documented"
    pool_settings: "documented"
    retry_policy: "documented"
  write:
    operation: "conditional-set"
    concern: "configured"
  read:
    operation: "get-by-primary-key"
    concern: "configured"
    routing: "replica"
  session:
    same_logical_user: true
    same_driver_session: false
    causal_context_propagated: false
  fault:
    class: "none"
  oracle:
    minimum_revision: 11
```

This is an **illustrative experiment contract**, not YAML for a specific tool.

### Why Pin SDK Versions?

Drivers vary in topology discovery, defaults, read preferences, retries, session handling, token propagation, and failover. Upgrading an SDK can alter consistency behavior even when the database cluster stays unchanged.

## 14. Classifying Sources of Stale Reads

| Source | Example | How to Verify |
|---|---|---|
| Async replica | Secondary has not applied v11 | Replica applied/visible position |
| Lost causal context | Reconnect opened new session | Compare session tokens / `afterClusterTime` / bookmarks |
| Cache | Redis key v10 still within TTL | Cache version, hit/miss, bypass comparison |
| Derived index | Source CDC committed, search unrefreshed | Source-to-visible revision |
| Client caching | Mobile app / offline state | Disable cache, compare wire responses |
| Failover | New leader lacks write due to weak ACK | Write concern, oplog/commit history |
| Load balancer | Reader routed to lagging region | Node/region route trace |
| Concurrent writer | v12 written after v11 | Event history; do not mislabel valid newer state as stale |
| Stale transaction snapshot | Read txn began before write | Snapshot/transaction start time |
| TTL / delete | Record expired while replica/index lags | Tombstone/expiry contract |

Never say "that's just NoSQL eventual consistency" before identifying which layer returned the response and **that layer's exact contract**.

## 15. A Good Test Oracle Separates Revision from Content

Suppose a record is:

```json
{
  "id": "P100",
  "tenantId": "T01",
  "address": "new-address",
  "revision": 11
}
```

Seeing `revision=11` is insufficient if `address` still holds the old value due to a projection or serialization bug. Assert two things:

**Order:** `observedRevision >= acknowledgedRevision` per the entity's revision authority.

**Content and invariants:** the payload at that revision reflects the committed operation or a valid newer one.

### Testing Without Concurrent Writers

To isolate RYW, use a unique synthetic key with zero competing writers:

```text
create key K with value v0
write K=v1, revision=1
await ACK
read K
assert revision >=1 AND value=v1
``

This is narrow and decisive.

### Testing with Concurrent Writers

Record a history of acknowledged writes containing parent revisions and operation IDs. When a read returns a newer revision, verify its state derives from a **legal sequential/causal history**. Never assert `value == v1` if a concurrent write `v2` validly superseded it.

### When Multi-Key Checks Are Needed

If a transaction updates both `order` and `payment`, per-key RYW does not guarantee atomic visibility:

```text
order v11 visible
payment v10 visible
``

Use a **transaction/snapshot consistency** oracle; separate tests for atomic multi-document reads.

## 16. Testing Existence, Updates, and Deletes

RYW covers more than single-field updates:

| Operation | Post-Success Read Assertion |
|---|---|
| Insert | Read by exact ID sees the new entity and revision |
| Replace / Update | Read sees the mutation or a valid later state |
| Conditional update | Assert only when condition applied; condition-not-met is not a write ACK |
| Delete | Read no longer returns live record per contract; may see tombstone if exposed |
| TTL update | Read honors expiry timestamp / TTL semantics |
| Bulk write | Check per-item outcomes; top-level HTTP success can hide partial results |
| Transaction | Verify commit outcome and matching snapshot/read concern |

### Deletes Are Harder to Test Than Inserts

A cache or search index can keep serving the old live record right after deletion:

```text
Source DELETE O1 revision=12 acknowledged.
API read through cache returns O1 revision=11.
``

When deletes carry privacy or authorization semantics, stale reads are far more severe than missing a newly created profile.

### Tombstones Need Versions

If deletes are represented as `deleted=true, revision=12`, test oracles can catch stale replicas or CDC replays at v11 resurrecting the record. If targets delete physically and drop version metadata, another mechanism must block stale replays.

## 17. RYW and Post-Failover Durability Are Independent Tests

Simple sequence:

```text
1. Write revision 11 to current primary; receive ACK.
2. Read immediately from same primary; see revision 11.
3. Crash/isolate primary.
4. Reconnect to new primary.
5. Read; see revision 10.
``

Steps 1–2 **PASS same-node RYW**. Steps 3–5 reveal either loss of an acknowledged write or reading from a lagging replica depending on ACK/consistency contracts and topology. Never conflate findings:

- "Same-node visibility" may pass.
- "Majority durable write survives failover" may fail under weak configuration.
- "RYW across reconnect" may not be guaranteed if session context was dropped.

### Inspecting Authority

After failover, verify:

1. Actual write concern / ACK level of the operation.
2. Validly elected new primary/leader and its epoch/term.
3. Read concern and route of the read.
4. Source commit/revision history.
5. Whether concurrent overwrites or documented rollbacks occurred.

Never declare data loss from a single stale post-failover read without checking commit and durability evidence.

## 18. Why Do Connection Sessions Change?

```text
Java SDK client
    |
    +-- TCP connection closed / idle timeout
    +-- TLS session renegotiation / network reset
    +-- connection pool replacement
    +-- leader or replica topology change
    +-- load balancer route change
    +-- driver retries with another server
    +-- JVM restart, SDK client recreation
    +-- HTTP request served by another app pod
    +-- mobile device reconnect / region failover
``

### Physical Connections Are Not Causal Contexts

A driver can run multiple operations over different sockets within the same **logical session**. Conversely, two requests sharing one TCP socket do not automatically belong to one application causal session.

### Vary Only the Target Variable in Tests

To test *physical reconnect*, keep the logical session and causal token intact (where supported) while changing only socket/route.

To test *logical session reset*, open a new session **without** propagating the token.

To test *context propagation*, open a new session **while** passing minimum revision, session token, or bookmark per contract.

Changing region, SDK version, consistency level, and session token simultaneously makes failures impossible to diagnose.

## 19. Three Essential Reconnect Experiments

### Case A — Keep Logical Session, Switch Physical Connection

```text
S1: write K=v11 -> ACK
force socket reconnection / pool refresh
S1: read K -> ?
``

If the driver promises causal sessions on S1 and the route can satisfy it, reads must not be stale. Verify instrumentation confirms the socket actually rotated while session context remained intact.

### Case B — Open New Logical Session Without Context

```text
S1: write K=v11 -> ACK
close S1
create S2 with no causal context
S2: read K -> ?
``

If the datastore provides only session guarantees and reads are eventual, S2 reading stale data may satisfy the contract. This serves as a **negative/control experiment** separating session semantics.

### Case C — Open New Session and Propagate Context

```text
S1: write K=v11 -> ACK + causal marker M
close S1
create S2 carrying M
S2: read K with min-visible marker M
``

If the API supports portable markers and reads wait or route to an up-to-date node, tests expect no version older than the boundary. If the API lacks portable causal context, never pretend tokens can be injected.

## 20. Session Tokens, Bookmarks, and Minimum Revisions

Conceptual flow:

```text
Write response:
  sourceRevision = 11
  causalToken    = opaque M11

Next read request:
  requiredMinimumRevision = 11
  causalContext = M11
``

Different engines implement this differently:

- Some expose causal session time / cluster time.
- Some issue opaque session tokens to SDKs/clients.
- Some provide bookmarks ensuring follower routing catches up.
- Some offer strong reads only on leaders/quorums with no portable session token.
- Some require the app to track minimum revisions and compare versions itself.

### Never Mutate Opaque Tokens

Session tokens and bookmarks are provider metadata—not integers an application can increment by `+1`. They may encode partitions, cluster incarnations, consistency levels, or auth scopes.

### Keep Tokens Secure

- Never dump raw tokens into broad-access logs or traces.
- Bind tokens to user, tenant, and source region if required by policy.
- Never allow clients to forge tokens to bypass authorization.
- Version, expire, and rotate tokens per API policy.
- Never store one user's token in an unscoped shared cache.

**Causal ordering never replaces tenant authentication and authorization.**

## 21. Testing RYW Latency and Timeouts

A system may uphold RYW by **waiting for a replica to catch up**, increasing latency:

```text
Write v11 acknowledged at t0.
Read routed to replica at t0+5ms.
Replica currently v10.
Read waits 150ms for v11.
Read returns v11 at t0+155ms.
``

This passes RYW **safety**, yet if the application p99 SLO is 100 ms, latency **FAILS**.

### Separate Three Outcomes

1. Read returns v10 before deadline → RYW FAIL if v11 was contracted.
2. Read waits and returns v11 within deadline → RYW PASS; evaluate latency SLO separately.
3. Read times out waiting for replica catch-up → zero stale value returned, yet **availability/latency FAIL** per business contract.

Never turn stale reads into infinite timeouts just to claim "perfect consistency." Measure both correctness and availability.

## 22. Bounded Staleness: Measuring Exact Bounds and Distributions

A store may not promise instant RYW for every reader, while the app requires:

```text
95% reads see updates within 2 seconds
99.9% reads see updates within 10 seconds
``

This is an application **freshness SLO** to measure empirically, never assumed from "eventual consistency."

### Experiment

1. Write a new revision under the defined write concern.
2. After ACK, poll the target read route at \(0, 100, 200, \ldots\) ms.
3. Measure **time to first visibility** and **stale read frequency**.
4. Repeat across enough samples, AZs, regions, and realistic load.
5. Also measure **regressions**: after observing v11, does any subsequent read revert to v10?

### Never Infer Cluster-Wide Convergence from One Read Seeing v11

A reader may see v11 from replica A and then hit replica B returning v10. Measure per replica/route and monotonic reads—not just first visibility.

### Percentiles and Histograms

You cannot compute cluster p99 visibility delay by averaging per-replica p99s. Use proper histograms aggregated over the full scope, recording misses and timeouts separately to avoid survivorship bias on successful reads only.

## 23. Negative Controls and Positive Controls

To prove your test actually detects stale data:

**Positive control:** read directly from a strongly configured authoritative path or valid causal context, expecting v11.

**Negative control:** deliberately read a delayed replica or lab-injected stale adapter returning v10, verifying the oracle reports FAIL.

If the negative control passes, your assertion is broken or the harness is reading the wrong revision.

### Do Not Confuse a Control with a Product Guarantee

A negative control reading v10 from an eventual replica is not a "product bug" when eventual reads permit it. It verifies **the harness catches staleness**, after which your scoped contract test determines PASS/FAIL.

### Reproducibility

Save seeds, test IDs, topology, injected delays, regional routing, and results. Running 1,000 random trials with zero stale observations **does not prove** staleness cannot occur in future schedules.

## 24. Designing a Driver-Independent Oracle Layer

Decouple test infrastructure:

```text
Test scenario
    |
    +-- Operation scheduler / barriers
    +-- Client/session manager
    +-- Driver adapter for engine
    +-- History recorder
    +-- Oracle for contract
    +-- Report / metrics
``

Why?

- Switching from MongoDB to Cassandra tests the exact same business contract while swapping only the adapter's read/write concern mapping.
- Changing driver/session handling leaves the oracle untouched.
- During failover tests, the scheduler injects faults cleanly right after ACK.
- On failure, the recorded history reconstructs what happened without relying solely on server logs.

### Minimum Fields per Operation Record

```text
operationId
entityId / key (synthetic)
logicalClientId
logicalSessionId
driverSessionId/causalContext identifier if accessible
endpoint/region/route
operation type
invocation time
completion time
write ACK / unknown / rejected
acknowledged revision/commit token
read observed revision/value
exception category and retry attempts
``

Never write raw session tokens or PII into reports; use hashed or redacted correlation IDs.

## 25. Testing One Client Does Not Represent All Clients

A test doing only:

```text
Client A write then Client A read through same connection.
``

will pass even when:

- The same user opens the app on another phone and sees old data.
- The next HTTP request lands on another pod, dropping the session token.
- The load balancer switches replicas.
- A cache serves stale entries.
- Multi-region routing shifts.
- A reconnect opens a fresh driver session.

### Axes to Control

| Axis | Values to Test |
|---|---|
| SDK session | same / new-with-token / new-without-token |
| Physical socket | same / new |
| App pod | same / different |
| Storage read route | leader / replica |
| Region | same / other |
| Cache | bypass / hit / miss |
| Concurrent updates | none / one / many |
| Fault | none / delay / replica pause / election |
| Read mode | configured eventual / strong / causal |

You do not need every Cartesian combination; apply **pairwise and risk-based coverage**, ensuring every path promised by the application is exercised.

## 26. Causal Consistency May Require Sequential Ops Within One Session

A causal session typically expects sequential order:

```text
S: write K=v11 -> ACK
S: read K       -> at least v11
``

If two threads share a non-thread-safe session object and issue parallel calls, tests may violate SDK rules. When testing:

- Check whether the driver supports concurrent operations on one logical session.
- Enforce `write ACK precedes read invocation` via barriers.
- Never share mutable session objects across threads if disallowed by the SDK.
- When propagating causal context across requests, use official APIs or an explicit app protocol.

### Thread Schedules vs. Causal Schedules

Two threads running in one JVM have no causal ordering simply because thread B runs slightly later on the wall clock. Use `CompletableFuture` chaining, latches, or explicit token handoffs to define causality.

## 27. One Reconnect Experiment Has Three Separate Verdicts

Suppose the application promises RYW within a **web login session**:

```text
POST /profile => 200, revision=11
GET  /profile from pod-A => revision=11
GET  /profile from pod-B => revision=10
``

A **storage-only test** may pass. The **application-level RYW contract** fails because pod-B lacked the minimum revision from the login session or cache/version store.

Report clearly:

- `STORAGE_SESSION_RYW: PASS` on driver session A, if that experiment passed.
- `APP_LOGIN_SESSION_RYW: FAIL` across pod A → B switch.
- Hypothesis: session token did not propagate across stateless gateway, pod-local cache, or replica lag.

Do not blindly force every `GET` onto the primary under heavy traffic; evaluate version tokens, conditional waits, cache invalidation, bounded sticky routing, and SLO-compliant fallbacks.

## 28. Java 17: Modeling the Contract with an Interface

To stay driver-agnostic, define an adapter interface:

```java
public interface VersionedNoSql {
    interface Session extends AutoCloseable {
        @Override void close();
    }

    record WriteAck(
        String operationId,
        long revision,
        String causalContext
    ) {}

    record ReadValue(
        String entityId,
        long revision,
        String payload
    ) {}

    // null context means a genuinely new logical session.
    // Non-null context is legal only if the adapter/provider supports it.
    Session openSession(String causalContext);

    // The adapter must only return WriteAck for an acknowledged,
    // successful write under the configured write concern.
    WriteAck put(
        Session session,
        String entityId,
        String operationId,
        long newRevision,
        String payload
    ) throws Exception;

    // Read mode and route are configured by the adapter/test scenario.
    ReadValue read(
        Session session,
        String entityId
    ) throws Exception;
}
```

### Mandatory Adapter Rules

- Use **synthetic entity IDs** isolated from other writers.
- Never fabricate a `WriteAck` when the driver reported a timeout or unknown outcome.
- Document write concern, read mode, route/node, and session semantics.
- If `causalContext` is not portable in an engine, **never fake** `openSession(context)` support.
- Never compare revisions from different source authorities.
- Never compute the next source revision by reading an eventual replica and adding `+1` when strict uniqueness/ordering is required.

This lets the harness test the exact application **expectation** while the adapter faithfully exposes real NoSQL guarantees.

## 29. Java 17: RYW Probe Within the Same Driver Session

```java
import java.util.UUID;

public final class ReadYourWritesProbe {
    public enum Verdict {
        PASS, STALE_READ, UNEXPECTED_VALUE, INCONCLUSIVE
    }

    public static Verdict sameSession(VersionedNoSql store)
            throws Exception {
        String entityId = "canary-" + UUID.randomUUID();
        String operationId = "write-" + UUID.randomUUID();
        long expectedRevision = 11L;
        String expectedValue = "synthetic-v11";

        try (VersionedNoSql.Session session =
                 store.openSession(null)) {
            VersionedNoSql.WriteAck ack = store.put(
                session,
                entityId,
                operationId,
                expectedRevision,
                expectedValue
            );

            if (ack == null
                    || !operationId.equals(ack.operationId())
                    || ack.revision() != expectedRevision) {
                return Verdict.INCONCLUSIVE;
            }

            // Synchronous ACK completes BEFORE read begins.
            VersionedNoSql.ReadValue value =
                store.read(session, entityId);

            if (value == null) {
                return Verdict.STALE_READ;
            }
            if (value.revision() < ack.revision()) {
                return Verdict.STALE_READ;
            }
            if (!expectedValue.equals(value.payload())) {
                // In this isolated canary there are no other writers.
                return Verdict.UNEXPECTED_VALUE;
            }
            return Verdict.PASS;
        }
    }
}
```

### Interpreting Results

`STALE_READ` is a **contract violation** only when the test configuration promises same-session RYW. When probing an eventual read path **without** that guarantee, it proves staleness can happen on that path rather than a contract breach.

### Example Limitations

- Hard-coding revision `11` applies only on a **brand-new key** where the adapter/source accepts client-supplied initial revisions; production normally assigns versions server-side.
- A `read()` throwing an exception indicates timeout or unavailability. Outer harnesses must classify it separately rather than labeling exceptions as stale.
- No retries, cleanup, or metrics are shown; real probes need scoped namespaces, TTLs, and least-privilege credentials.
- The payload assertion assumes **zero concurrent writers**.
- This probe does not prove post-failover durability without fault injection.

## 30. Java: Closing a Session and Opening a New One

Isolating two variables:

```java
import java.util.UUID;

public final class SessionSwitchProbe {
    public record Result(
        long writtenRevision,
        long observedRevision,
        boolean satisfiesMinimum
    ) {}

    public static Result switchLogicalSession(
            VersionedNoSql store,
            boolean propagateCausalContext) throws Exception {

        String id = "canary-" + UUID.randomUUID();
        VersionedNoSql.WriteAck ack;

        try (VersionedNoSql.Session first =
                 store.openSession(null)) {
            ack = store.put(
                first, id, "op-" + id, 1L, "synthetic"
            );
        }

        // A non-null causalContext is passed only for adapters
        // that explicitly support importing causal metadata.
        String nextContext = propagateCausalContext
            ? ack.causalContext()
            : null;

        try (VersionedNoSql.Session second =
                 store.openSession(nextContext)) {
            VersionedNoSql.ReadValue read =
                store.read(second, id);

            long observed = (read == null)
                ? -1L
                : read.revision();

            return new Result(
                ack.revision(),
                observed,
                observed >= ack.revision()
            );
        }
    }
}
```

### Comparing the Two Runs

| Run | Context Across Sessions | Expectation |
|---|---|---|
| A | Not propagated | Measures reset behavior without assuming guarantees |
| B | Propagated per API | RYW if promised by provider/app and read path supports it |

Run both on **separate test keys** or cleanly reset source state. If Run B is unsupported by the provider, record "unsupported contract" rather than forging tokens.

### Never Equate "New Session" with "New Socket"

SDKs often pool and reuse physical sockets even when `openSession(null)` creates a fresh logical session. To verify physical reconnection, instrumentation must confirm the socket or route actually changed.

## 31. Java: Asynchronous Barriers Eliminating Write/Read Overlap

In async code:

```java
import java.util.concurrent.CompletableFuture;

public final class AsyncCausalityProbe {
    public static CompletableFuture<VersionedNoSql.ReadValue>
            readOnlyAfterAck(
                CompletableFuture<VersionedNoSql.WriteAck>
                    acknowledgedWrite,
                java.util.function.Function<
                    VersionedNoSql.WriteAck,
                    CompletableFuture<VersionedNoSql.ReadValue>
                > startRead) {

        // thenCompose starts reading only once write future succeeds.
        return acknowledgedWrite.thenCompose(startRead);
    }
}
```

If the future completes when the SDK **merely enqueues the request in memory**, that is not a write ACK; the adapter must complete the future only on real server acknowledgment. Also handle cancellations and unknown outcomes. `thenCompose` prevents client-side overlap without changing the database's **consistency mode**.

### Never Use `Thread.sleep` as a Synchronization Primitive

```java
sendWriteAsync();
Thread.sleep(200);
read();
``

This **does not guarantee** the write was ACKed before the read began. On slow hosts, GC pauses, or network stalls, ordering can invert.

## 32. Java: Testing Monotonic Reads Across Route Changes

When an adapter reads the same entity across configured routes:

```java
public final class MonotonicReadOracle {
    public static void assertNonDecreasing(
            long[] observedRevisions) {
        long last = Long.MIN_VALUE;
        for (long revision : observedRevisions) {
            if (revision < last) {
                throw new AssertionError(
                    "Read regressed from " + last +
                    " to " + revision
                );
            }
            last = revision;
        }
    }
}
```

Trace:

```text
Read 1 from replica-A -> revision 11
Read 2 from replica-B -> revision 10
Read 3 from primary   -> revision 12
``

The oracle catches the regression at Read 2. However, this is a "violation" only when the logical session or account contract requires monotonic reads across those routes.

### Watch Out For

- Never encode a read error or timeout as revision `-1` in this oracle; classify errors separately.
- If entities can be deleted and recreated, include source incarnation/epoch in revisions.
- If reads return multiple causally concurrent versions, a scalar comparator is insufficient.
- Inside a snapshot transaction pinned at `T0`, seeing older data is **valid snapshot behavior**; do not apply monotonic/RYW oracles out of scope.

## 33. Java: Polling Visibility and Measuring Convergence Time

When the contract promises only **eventual visibility** or bounded freshness, measure until the session observes the revision:

```java
import java.time.Duration;
import java.util.concurrent.TimeUnit;

public final class VisibilityProbe {
    public static long waitUntilVisibleNanos(
            VersionedNoSql store,
            VersionedNoSql.Session session,
            String id,
            long minimumRevision,
            Duration deadline,
            Duration interval) throws Exception {

        if (deadline.isNegative() || deadline.isZero()
                || interval.isNegative() || interval.isZero()) {
            throw new IllegalArgumentException("durations");
        }

        long start = System.nanoTime();
        long limit = deadline.toNanos();

        while (System.nanoTime() - start < limit) {
            VersionedNoSql.ReadValue value =
                store.read(session, id);

            if (value != null
                    && value.revision() >= minimumRevision) {
                return System.nanoTime() - start;
            }

            TimeUnit.NANOSECONDS.sleep(interval.toNanos());
        }
        throw new java.util.concurrent.TimeoutException(
            "not visible within observation window"
        );
    }
}
```

### Limitations

- The timer starts when polling begins; to measure from write ACK, pass the monotonic timestamp captured right at ACK.
- A blocking read can exceed the deadline, so adapters need **per-read timeouts**.
- `sleep` here sets the **post-ACK polling cadence**, not causal ordering.
- Tight polling adds load; enforce rate budgets and jitter.
- Observing the revision once does not prove subsequent reads remain monotonic.
- Timing out does not prove eventual convergence will never occur; it proves **the observation window was exceeded**.
- If the system promises immediate RYW, never use polling to hide an initial stale response and mark RYW `PASS`.

## 34. Java: Recording Histories with Invocation and Completion

```java
import java.time.Instant;

public record OperationHistory(
    String runId,
    String operationId,
    String logicalClientId,
    String logicalSessionId,
    String route,
    String operation,
    long invokeNano,
    long completeNano,
    Instant observedWallTime,
    String resultClass,
    Long writtenRevision,
    Long readRevision
) {
    public OperationHistory {
        if (completeNano < invokeNano) {
            throw new IllegalArgumentException(
                "completion precedes invocation");
        }
    }
}
```

### Clocks

`System.nanoTime()` accurately measures intervals **within one JVM**; values cannot order operations across separate JVMs. `Instant.now()` helps correlation yet is subject to clock drift. Distributed history checkers require causal/barrier edges and clock-skew uncertainty bounds rather than sorting multi-host logs as absolute truth.

### Recorded Result Classes

```text
ACKNOWLEDGED
CONDITION_NOT_MET
REJECTED
TIMEOUT_UNKNOWN_OUTCOME
READ_SUCCESS
READ_NOT_FOUND
READ_TIMEOUT
READ_ERROR
``

Separate **timeout with unknown commit** from "definitely not committed" to avoid false positives and duplicate side effects on retry.

## 35. Measuring Stale Ratio and Time-to-First-Visibility

Over \(N\) eligible read attempts in a test:

\[
\mathrm{StaleReadRatio} =
\frac{\#\mathrm{reads\ returned\ an\ older\ version}}
{\#\mathrm{eligible\ completed\ reads}}
\]

This metric applies **strictly to the tested route and consistency mode**, not the entire system if traffic sampling is skewed.

### Separate Failure Classes

Report:

```text
Total read attempts:     10000
Fresh/allowed reads:      9620
Stale successful reads:    230
Read timeouts:             120
Other errors:               30
``

Among **completed reads returning data**, the stale ratio is \(230 / (9620 + 230)\), while SLOs covering all attempted logical reads must report timeouts and errors separately rather than hiding availability failures inside a success-only denominator.

### Never Infer Certainty from 0 Stale Reads in 100 Runs

`0/100` failures does not prove zero failure probability; it only shows no failure occurred in that sample. Statistical confidence intervals help interpret samples, while formal correctness still requires **adversarial histories** and protocol reasoning.

## 36. Stress Tests Must Preserve Per-Client Causal Ordering

For 100 logical clients:

```text
For each client i:
  write K_i revision r_i
  await ACK
  read K_i after forced route/session change
  record outcome

Across clients:
  run concurrently at bounded rate
``

Sharing one mutable session object across all threads violates SDK thread-safety rules and invalidates the test.

### Build Realistic Workloads

- Multiple readers and replicas.
- Varying read preferences.
- Peak/off-peak profiles and tail latency.
- Driver connection-pool churn.
- Leader elections or AZ losses in **approved labs**.
- App pod failovers and network partitions.

### Bounded Testing

Use synthetic data, bounded concurrency, TTL/cleanup, abort thresholds, and zero real payments. A correctness test must never take down production with unbounded load.

## 37. MongoDB: Primary, Secondary, and Causal Sessions

MongoDB lets you configure write concern, read concern, read preference, and client sessions. These are **per-operation choices**, not a single uniform guarantee across all operations.

### Baseline Scenario

```text
Replica set: A=primary, B/C=secondaries

Write to A with configured acknowledgment.
Read immediately from B:
  B may not have applied the new operation yet.
``

Reading from a secondary without causal context can observe stale state even when primary ACKed under a strong write concern. To test replica RYW, inspect **session causality and read concern** rather than just "write then pick secondary."

### Causal Consistency Check

When MongoDB causal consistency sessions are enabled, key conditions typically include:

- Executing operations sequentially within the **same causally consistent session**.
- Using `majority` write concern for writes acting as causal boundaries.
- Using `majority` read concern for reads inside the causal session.
- Routing via a supported read preference where the node can satisfy the causal time.

Under documented conditions, the session propagates session/cluster time so subsequent reads never return state preceding the causal boundary. If a replica lags behind, reads wait or time out within limits; **never return stale data and claim causal guarantees succeeded**.

### Java MongoDB Sync Driver — Sketch

```java
import com.mongodb.ClientSessionOptions;
import com.mongodb.ReadConcern;
import com.mongodb.ReadPreference;
import com.mongodb.WriteConcern;
import com.mongodb.client.ClientSession;
import com.mongodb.client.MongoClient;
import com.mongodb.client.MongoCollection;
import com.mongodb.client.model.Filters;
import com.mongodb.client.model.UpdateOptions;
import com.mongodb.client.model.Updates;
import org.bson.Document;

public final class MongoCausalExample {
    public static Document updateThenRead(
        MongoClient client,
        String id,
        long nextRevision
    ) {
        MongoCollection<Document> collection = client
            .getDatabase("consistency_lab")
            .getCollection("canaries")
            .withWriteConcern(WriteConcern.MAJORITY)
            .withReadConcern(ReadConcern.MAJORITY)
            .withReadPreference(ReadPreference.secondaryPreferred());

        var options = ClientSessionOptions.builder()
            .causallyConsistent(true).build();

        try (ClientSession session =
                 client.startSession(options)) {
            var result = collection.updateOne(
                session,
                Filters.eq("_id", id),
                Updates.combine(
                    Updates.set("revision", nextRevision),
                    Updates.set("payload", "synthetic")
                ),
                new UpdateOptions().upsert(true)
            );
            if (!result.wasAcknowledged()) {
                throw new IllegalStateException(
                    "Write was not acknowledged");
            }

            return collection
                .find(session, Filters.eq("_id", id))
                .first();
        }
    }
}
```

This illustrates the API. Production semantics tests must also record driver/server versions, write outcomes, timeouts, node routes, and ensure unique synthetic records with no competing writers.

### Subtle Pitfalls to Avoid

- `secondaryPreferred` **can fall back to primary**, so verify the actual route if your goal is testing secondaries. To force secondaries, configure accordingly and handle no-secondary-available outcomes.
- `ClientSession` objects are not thread-safe for concurrent access across threads.
- Opening a fresh session without advancing causal/operation time changes guarantees.
- `majority` read concern and `majority` write concern alone **do not replace causal sessions** for RYW on arbitrary secondaries.
- `upsert` in the example creates missing records; when testing conditional updates, verify whether matched/modified or insert occurred.

### Different Test: Linearizable Reads

MongoDB offers `linearizable` read concern with specific prerequisites—typically on the primary with matching write concern for single-document real-time order. It is **not identical** to causal session reads on secondaries; check read preference and command restrictions in your MongoDB version.

## 38. MongoDB: Is Preserving Cluster Time Across Sessions Enough?

A common question:

```text
HTTP request 1: startSession S1 -> write -> close S1
HTTP request 2: startSession S2 -> read
``

Unless causal/operation time or an application-level version fence passes between requests, **user cookies alone** do not stitch RYW across independent driver sessions.

### Testing Options

1. Reuse the same MongoDB `ClientSession` across sequential operations within an appropriate lifecycle (never assuming it can live across pods indefinitely).
2. Use supported driver/server mechanisms to carry causal metadata where permitted, validating provenance and version compatibility.
3. Route RYW-sensitive reads to the primary or a stronger read path.
4. Carry the write's source revision in app context; if a secondary read returns an older version, wait, reroute, or fall back within a deadline.

### Never Serialize Session Objects to JSON

Driver sessions manage lifecycles, resources, and thread-safety state. A JVM session object is not an arbitrary bearer token you can serialize into Redis and deserialize on another pod. Supporting "RYW across HTTP requests" requires an **application protocol or supported driver API**, never copying internal fields.

## 39. DynamoDB: Eventually Consistent vs. Strongly Consistent Reads

DynamoDB lets supported read operations choose **eventually consistent** or **strongly consistent** reads within documented limits.

### Base-Table / Item Tests

```text
PutItem key K with value v11 -> successful ACK.
GetItem key K with ConsistentRead=false -> may see old state.
GetItem key K with ConsistentRead=true  -> check supported strong semantics.
``

For reads on a **base table or Local Secondary Index (LSI)** within one region, the API supports strongly consistent reads. **Global Secondary Indexes (GSIs)** propagate asynchronously and do not support `ConsistentRead=true`.

### Java AWS SDK v2 — The Difference

```java
import software.amazon.awssdk.services.dynamodb.DynamoDbClient;
import software.amazon.awssdk.services.dynamodb.model.*;
import java.util.Map;

public final class DynamoStrongReadExample {
    public static GetItemResponse readByPrimaryKey(
            DynamoDbClient client, String id) {
        return client.getItem(
            GetItemRequest.builder()
                .tableName("ConsistencyCanaries")
                .key(Map.of(
                    "pk", AttributeValue.builder().s(id).build()
                ))
                .consistentRead(true)
                .build()
        );
    }
}
```

This shows only the read; an ACKed write must precede it, and table key schema `pk` must match. Inspect `item()`, source revision, and errors. Never pass `consistentRead(true)` to a GSI query and treat the resulting API exception as a stale read.

### GSI Read-After-Write

```text
PutItem base table v11 ACK.
Query GSI by email/status -> may not yet include v11.
``

If an API must return a newly created record immediately after writing:

- Read the base table by primary key when the key is known.
- Return the written representation from the write response alongside a refresh policy.
- Use an application read model or version gate.
- Adjust UX or data modeling if GSI freshness cannot meet the SLA.

### Global Tables and Regional Context

DynamoDB Global Tables offer multiple replication and consistency modes depending on configuration. **Never apply a blanket claim like "all Global Table reads are eventual" or "all regions are strong" to every mode.** Record regional endpoints, Global Table mode, failover policies, and the exact read guarantee of that mode.

## 40. DynamoDB: Testing Across App Client or Region Changes

Separate two tests:

```text
Writer client A -> region R1 -> PutItem ACK.
Reader client B -> region R1 -> ConsistentRead=true.

Writer client A -> region R1 -> PutItem ACK.
Reader client C -> region R2 -> configured read mode.
``

These are **not equivalent**. RYW via strong reads in R1 does not prove the same revision replicated to R2.

### Transactional Reads

`TransactGetItems` provides DynamoDB's transactional read guarantees within supported scope; never confuse it with global strong reads across all indexes, regions, and downstream caches.

### Caching Layers

With DAX or client-side caches, cached reads follow different consistency/freshness rules from direct `GetItem`. A direct table pass combined with an HTTP API failure points to stale cache behavior.

### Driver Retries

After a `PutItem` timeout, **never assume the write failed**. For the same item/version, use conditional puts/updates or reconcile before retrying. RYW tests must start assertions only after confirmed successful writes, handling unknown outcomes separately.

## 41. Cassandra / ScyllaDB: Consistency Levels Govern Read Paths

In a datacenter with `RF=3`:

```text
Replica A: new value v11
Replica B: new value v11
Replica C: old value v10
``

If a write succeeds at `LOCAL_QUORUM` (two replicas), a `ONE` read may hit Replica C and return v10. Stronger read contracts require matching read consistency levels to the replication topology.

### \(R+W>N\) Is an Intersection Condition, Not a Universal Guarantee

Idealized case:

\[
N=3,\quad W=2,\quad R=2\Rightarrow R+W=4>N
\]

Overlapping read and write quorums increases the chance reads observe ACKed writes per protocol. However, **never infer full linearizability automatically** across every Cassandra deployment; account for timestamp resolution, last-write-wins, concurrent writes, hinted handoff, read repair, topology changes, write timeouts/unknown outcomes, and single-datacenter scope.

### Tests to Distinguish

1. `WRITE ONE + READ ONE`.
2. `WRITE LOCAL_QUORUM + READ ONE`.
3. `WRITE LOCAL_QUORUM + READ LOCAL_QUORUM`.
4. Multi-DC with `LOCAL_QUORUM` across separate DCs.
5. Conditional operations (LWT) vs. regular writes.
6. Replica C delayed and then allowed to catch up.

### LWT

Cassandra/ScyllaDB LWTs carry Paxos/serial consistency semantics. Never assume normal `UPDATE`s become linearizable simply because another operation uses `IF`. Test against the **exact CQL statement and consistency settings**.

### Clocks and Timestamps

Timestamp-based last-write-wins can behave surprisingly when clients supply skewed timestamps. Oracles should rely on trustworthy source revisions/operation IDs rather than using `writetime()` as a global transaction number without preconditions.

## 42. Redis: Primary Reads vs. Replica Reads

Redis commonly replicates **asynchronously** from primary to replicas:

```text
SET profile:C1 "v11" on primary -> OK.
GET profile:C1 on primary       -> v11 (normal path).
GET profile:C1 on replica       -> possibly v10.
``

### Route Tests

- Direct primary read after write ACK.
- Replica read immediately after ACK.
- Replica read after replication delay.
- Read after primary failover and replica promotion.
- Redis Cluster client switching routes/slots after reconnect.
- Client-side cache tracking invalidations during network drops.

### `WAIT` Does Not Create Strong Global Consensus

Redis `WAIT` waits for replicas to acknowledge receiving writes up to an offset on that connection, yet **does not turn Redis replication into a consensus protocol guaranteeing zero data loss across every failover**. Distinguish replication acknowledgments, persistence, failover election, and RPO.

### Caches and Authorization

When Redis caches permissions, stale allows are critical. Test:

```text
Source revoke role ADMIN -> ACK.
Redis entry still allows ADMIN.
API tries sensitive action -> ?
``

Never excuse serving revoked permissions beyond the revocation contract as "eventual consistency." Use fail-closed/versioned caches, active invalidation, or authoritative reads for sensitive actions.

### TTL and Stale Caches

An old cached key can linger under TTL while the source database moved to a new revision. End-to-end API tests must measure cache hits and stale responses, not solely direct Redis replication.

## 43. Elasticsearch / OpenSearch: Real-Time `GET` vs. Near-Real-Time Search

An acknowledged index write:

```text
Index O1 revision 11 -> ACK.
GET O1 by _id             -> may see indexed write through realtime GET path.
SEARCH for O1             -> may still reflect old searchable view until refresh.
``

### Distinguish the Two APIs

- **Document `GET`**: typically real-time by document ID per API/options.
- **Search**: depends on index searchers and refresh cycles, offering near-real-time visibility.
- **Point-in-time search (PIT)**: pins a search view at a point in time; intentionally serves older snapshots despite newer writes.

Passing `GET` after a write does not prove search queries see the document.

### Refresh Options

Write APIs may support `refresh=wait_for` to wait until the next refresh makes data searchable within API limits. `refresh=true` forces an immediate refresh at substantial cost under frequent writes. Measure latency and throughput impact, especially during bulk ingestion.

### Test

```text
1. Index synthetic document revision 11.
2. Receive write acknowledgment.
3. Search through application alias -> revision ?
4. Repeat after refresh / with refresh wait.
5. Create PIT before write; compare PIT search to fresh search.
``

If a PIT was opened before the write, seeing old data inside that PIT **is not a bug**; it honors the snapshot contract. Record exact PIT creation timing.

### Versioning

Optimistic concurrency uses `_seq_no`/`_primary_term` or API versioning to block stale overwrites. Business source revisions do not automatically equal Elasticsearch sequence numbers; CDC ingestion needs an explicit version/mapping protocol.

## 44. Azure Cosmos DB: Session Consistency and Tokens

Cosmos DB consistency levels include **Session** within supported APIs and configurations. Session consistency covers RYW and monotonic reads within the causal/session contract scope.

### SDK Instance vs. User Identity

```text
Application pod A:
  Cosmos SDK client A
  write item K -> ACK / session token tracked
  read K -> sees own write

Application pod B:
  Cosmos SDK client B
  no session token transferred
  read K -> may behave differently
``

SDKs track session tokens per client instance, which does not automatically share tokens across app pods or mobile devices.

### Proper Tests

- Record account and request consistency levels.
- Keep the same SDK client and logical partition key.
- Open a new SDK client without transferring the session token.
- Open a new SDK client transferring the session token via **supported APIs**.
- Test regional preferences, failover, and token behavior.
- Test partition scope of tokens; never pass tokens across wrong logical partitions.

### Never Use Session Tokens for Authorization

Session tokens govern consistency, **not access control**. Authorization relies on identity/tenant policies. Avoid logging or leaking tokens widely; validate and scope them across service boundaries.

### Never Assume "Session" Means Instant Cross-Region Success

When a remote region lacks required data, reads may reroute, wait, or fail per deadline/availability policy. Verify exact API/version contracts rather than allowing stale responses simply because routing switched regions.

## 45. Neo4j: Bookmarks Across Driver Session Switches

In a Neo4j cluster, a write commits on the leader while a new read session may route to a lagging follower.

### Bookmarks Carry Causal Dependencies

```text
Session S1:
  CREATE/UPDATE node N
  transaction commits
  obtain bookmark B

Session S2:
  open with bookmark B
  execute MATCH query
  expect required causal state to be visible
``

Driver bookmarks chain causal dependencies across sessions per API. Opening `S2` **without a bookmark** when follower reads are enabled may miss that causal boundary.

### Distinguish Transaction Results from Commit

Reading result records before the write transaction commits is the wrong test boundary. Wait for commit completion, capture the bookmark, and then open the read session.

### Multi-Request Web Apps

A user may hit pod A (write) on request 1 and pod B (read) on request 2. Achieving RYW across pods requires forwarding bookmarks/causal context or choosing another routing/consistency strategy. Never assume Neo4j's driver on pod B knows pod A's bookmarks automatically.

### Graph-Specific Invariants

Traversals inspect multiple nodes and relationships. Verify:

- Newly created nodes are visible.
- Newly created relationships are traversable.
- Multi-hop queries see a valid graph snapshot per transaction contract.
- Session switches carry accurate bookmarks/versions.

Seeing a single node via `MATCH (n {id:...})` does not guarantee multi-hop traversals share equivalent snapshot consistency.

## 46. Couchbase: KV `GET` vs. Index Queries

Couchbase separates KV reads from SQL++/index queries, so a successful mutation does not automatically mean **every index query immediately** sees the update.

### Two Test Paths

```text
Upsert KV document K revision 11 -> ACK.
KV GET K -> verify document.

SQL++ SELECT ... WHERE secondary_indexed_field=...
     -> may see earlier index state depending on scan consistency.
``

### Relevant Options

Query options such as `request_plus` or `at_plus`/`consistentWith` (per SDK/server API) require indexes to reach a target state rather than relying on default scan consistency. `at_plus` requires mutation tokens from prior writes.

### Test

1. Write a synthetic document with an indexed field.
2. Capture mutation token/result.
3. Run KV `GET`.
4. Run SQL++ query with default scan consistency.
5. Run SQL++ query with supported mutation-consistent strategy.
6. Switch SDK sessions/connections and verify token propagation.

Never let a passing KV `GET` imply query/index read-after-write also passes. Exact capabilities and syntax depend on API and SDK versions.

## 47. Cross-NoSQL Comparison

| Engine / Read Path | Stale Read Possible After ACK? | Mechanism to Test | Never Infer |
|---|---|---|---|
| MongoDB secondary | Yes, depends on read concern/session | Causal sessions, majority concerns, routing | Majority read gives RYW across session resets |
| DynamoDB base table eventual | Yes | `ConsistentRead` where supported | Strong base table makes GSI strong |
| DynamoDB GSI | Yes (async projection) | Separate index freshness/model | `ConsistentRead=true` works on GSI |
| Cassandra `ONE` | Yes | W/R CL and replica placement | `LOCAL_QUORUM` is global linearizability |
| Redis replica | Yes (async replication) | Primary routing, replica offsets, failover | `WAIT` is global consensus/durability |
| Elasticsearch Search | Yes, before refresh | Refresh strategy, PIT, index visibility | `GET` and Search share read semantics |
| Cosmos DB Session | Depends on token/partition/client scope | SDK session token propagation | Login cookie carries DB session token |
| Neo4j follower read | Yes, without causal marker | Bookmarks | Same user equals same driver session |
| Couchbase SQL++ index | Yes (index lag) | Scan consistency / mutation tokens | KV `GET` pass implies query parity |

Never use this table in place of version-specific documentation. Every row assumes specific routes, operations, and settings; datastore capabilities evolve across releases.

## 48. Testing with Caches: Fresh Source, Stale Cache

Service flow:

```text
POST /profile:
  MongoDB update profile revision 11 -> ACK

GET /profile:
  Redis cache key profile:T01:C01 -> revision 10
``

If the API promises RYW within a login session, passing core MongoDB causal reads is not enough.

### Mitigation 1 — Invalidate Cache After Write

```text
write source -> invalidate cache -> next read miss -> source
``

If invalidation fails, retries lag, or a concurrent stale reader refills the cache, old entries reappear.

### Mitigation 2 — Versioned Cache

Cache payload:

```json
{
  "revision": 10,
  "payload": "old profile"
}
``

When a request requires minimum revision `11`, a cached `v10` hit must **never be returned to the client**. The service bypasses cache, waits for source/index catch-up, or fails clearly at deadline.

### Mitigation 3 — Write-Through / Version-Guarded Update

Updating the cache after DB commit with a version guard still spans two systems with a failure window; retain reconciliation/invalidation and never treat them as atomic without a coordination protocol.

### Crucial Race Test

```text
T0 Reader R loads source revision 10.
T1 Writer updates source to revision 11 and cache to v11.
T2 Reader R writes its old revision 10 into cache.
T3 User read -> v10.
``

If cache `SET` is unconditional, **cache regression** occurs. Enforce conditional version checks, invalidate-after-fill strategies, or never cache stale reads past a watermark.

## 49. Testing Read Models / CDC: Source ACKed While Projection Lags

Pipeline:

```text
Orders NoSQL source
     |
     v
CDC connector -> stream broker -> consumer -> search index
                                             |
                                             v
                                          API read
``

After committing source revision `11`:

- The connector may not have read the source log yet.
- The broker may hold the event before the consumer applies it.
- The consumer may checkpoint before the search sink makes it visible.
- The search index may have indexed without refreshing.
- A front-end cache in front of search may serve stale hits.

### Track Multiple Checkpoints

| Checkpoint | Proves |
|---|---|
| Source write ACK | Source met write contract |
| Connector checkpoint | Which log position the reader captured |
| Broker published offset | Event entered broker per publisher contract |
| Consumer sink checkpoint | Which state consumer persisted |
| Search-visible revision | Query actually surfaces revision |
| Application response | User receives matching state |

### Ask More Than "Is Consumer Lag = 0?"

Offset lag can read `0` when the source connector stopped publishing or the sink has not refreshed. End-to-end RYW over read models must measure **source commit to query visibility**, not merely Kafka offset lag.

### Consumer Reconnects and Duplicate Events

If a consumer applies `v11` twice after restarting, queries must still stay accurate. For delta-only events with side effects, duplicate replay can corrupt state—requiring version guards, idempotent sinks, or ledgers.

## 50. How Can Applications Enforce RYW?

No single solution fits all cases:

| Approach | Advantage | Trade-Off |
|---|---|---|
| Route reads to leader / primary | Simple model when source supports it | Increases leader load; does not fix cache hits |
| API strong read | Stronger consistency within scope | Higher latency/cost; availability risk on quorum loss |
| Causal session tokens / bookmarks | Requires only minimal replica catch-up | Token propagation and lifecycle management |
| App-level minimum revision | User/entity-scoped across layers | Needs revision authority and fallback |
| Sticky sessions / routes | Reduces sudden replica switches | Fails across failovers/restarts; hotspots |
| Cache version gates | Blocks stale cache hits when minimum known | Metadata and invalidation complexity |
| Return written state in write response | UI shows fresh state immediately | Subsequent `GET`s still need consistency |
| Await projection catch-up | Achieves RYW on search/read models | Adds latency; timeouts must be handled |
| Async / pending UI | Fits eventual business flows | Must never falsely claim "search-ready" prematurely |

### Choose Based on Data Criticality

- **Profiles:** usually require RYW when users edit and reopen.
- **Inventory / bookings:** often require strong consistency and conditional writes.
- **Search indexes:** accept documented lag while displaying sync status clearly.
- **User permissions:** stale allows are often unacceptable; fail closed on revocation.
- **Analytics:** eventual freshness suffices when data-as-of timestamps are explicit.

Tests must mirror **business intent and risk**, rather than forcing linearizability onto every read at unnecessary cost.

## 51. Application-Level Minimum Revision Across HTTP Requests

Two HTTP requests from the same user land on different app pods:

```text
Client browser
  |
  | PATCH /profile
  v
Pod A -> DB write rev 11 -> ACK
  |
  | Response: ETag: "rev-11"
  v
Browser stores min required rev 11
  |
  | GET /profile
  | If-Required-Revision: 11 (illustrative application header)
  v
Pod B -> cache rev10 -> reject cache
      -> source/replica rev11 -> response
``

Here `If-Required-Revision` is an **illustrative custom header**, not a universal HTTP standard or native NoSQL feature.

### Required Protocol Rules

1. Server generates monotonically ordered revisions per entity.
2. After write ACK, responses carry the revision or opaque causal context.
3. Clients retain minimum revisions per entity/tenant within session lifetime.
4. Subsequent requests send the minimum revision over authenticated channels.
5. Backends never serve revisions older than the requested minimum.
6. If no sufficiently fresh state is available by deadline, return an **explicit meaningful response** (`timeout`, `retryable`, `pending`) instead of serving v10.

### Never Substitute Tokens for Authentication

A forged header claiming `999999999` could stall backend waits indefinitely. Validate bounds, scope, source identity, and permissions—or issue opaque/signed tokens where required by threat models. Revision metadata never grants read access to another tenant's entities.

### Browser / Mobile Sessions Differ from Driver Sessions

When users open new tabs or switch devices, decide whether tokens persist/sync. If the contract is "current device only," state it; if "all devices see saves immediately," use strong reads or cross-device propagation.

## 52. Java 17: Version Gate Before Serving Cached Responses

Application example:

```java
import java.time.Duration;

record VersionedProfile(
    String id,
    long revision,
    String displayName
) {}

interface VersionedProfileRepository {
    VersionedProfile readFromCache(String id);
    VersionedProfile readFromAuthority(
        String id, Duration deadline);
}

public final class VersionGatedProfileReader {
    private final VersionedProfileRepository repository;

    public VersionGatedProfileReader(
            VersionedProfileRepository repository) {
        this.repository = repository;
    }

    public VersionedProfile read(
            String verifiedId,
            long requiredRevision,
            Duration deadline) {

        if (requiredRevision < 0
                || deadline.isNegative()
                || deadline.isZero()) {
            throw new IllegalArgumentException(
                "invalid consistency requirement");
        }

        VersionedProfile cached =
            repository.readFromCache(verifiedId);

        if (cached != null
                && cached.revision() >= requiredRevision) {
            return cached;
        }

        VersionedProfile source =
            repository.readFromAuthority(verifiedId, deadline);

        if (source == null ||
                source.revision() < requiredRevision) {
            throw new IllegalStateException(
                "required revision not available");
        }
        return source;
    }
}
```

### Key Caveats

- `verifiedId` must come from an **authorization-scoped route**; this helper does not verify tenant ownership itself.
- `readFromAuthority` must use a read mode satisfying the contract; if it hits a lagging eventual replica, fallback solves nothing.
- `revision >= requiredRevision` is valid only when revisions are comparable and never reset incompatibly.
- If a record is deleted at the newer revision, model a `Tombstone`/`DeletedResult` explicitly rather than ambiguous `null`.
- Production should not throw `IllegalStateException` directly as an HTTP policy: add error mapping, bounded waits/retries, metrics, and explicit response semantics.
- A cache returning a high revision with a mismatched payload still breaks correctness; validate data integrity too.

### Version Gates Do Not Increase Durability

If a source ACKed v11 and then rolled back to v10 on failover, the gate **refuses to return v10** and times out. It prevents stale responses without recreating lost writes; durability requires proper quorum/write-concern contracts and recovery.

## 53. Sticky Sessions: Easy to Enable, Not a Durable Guarantee

A load balancer may pin a user to one pod, or a service may prefer one replica briefly:

```text
User U -> App pod A -> Replica R1
``

If `R1` already saw revision 11, consecutive reads are more likely to stay monotonic.

Yet stickiness breaks whenever:

- Pod A restarts.
- `R1` fails over or shards move.
- The user switches devices or regions.
- Session cookies expire.
- Connection pools recycle.
- Caches on other pods hold stale entries.

### Tests Must Intentionally Break Stickiness

A solution passing only while pinned to one pod fails **RYW across reconnects**. If the business only promises RYW while sticky routing holds, document that narrow boundary and verify failure behavior when routing breaks.

### Never Replace Invariants with Stickiness

Payments and permission checks cannot rely on sticky sessions for global correctness. Enforce authoritative conditional writes and appropriate consistency levels.

## 54. Concurrent Writes Easily Mislead Simple Tests

Two writers:

```text
A: read rev 10
B: read rev 10
A: write rev 11 status=PAID   -> ACK
B: write rev 11 status=FAILED -> ACK
A: read -> FAILED rev 11
``

If clients increment revisions locally, **two conflicting states share revision 11**. A naive oracle `readRevision >= ackRevision` passes falsely.

### Protect Writes

- Conditional updates `WHERE version=10` so only one writer wins revision 11.
- Server-assigned sequences, ETags, or CAS semantics.
- Unique event IDs and causal parent references.
- Documented conflict resolution where multi-master writes exist.

### Test Setup

For pure RYW probes, use single-writer unique keys. For concurrent correctness tests, capture full histories and assert legal outcomes and invariants.

Never call a concurrent-update test a pure RYW test; it also exercises lost updates, conflicts, and atomicity.

## 55. Testing Causal Chains Across Multiple Services

Business flow:

```text
Service A writes Order O1 revision 11.
    |
    v
Service B receives event OrderUpdated(rev11).
    |
    v
Service B reads Order O1.
    |
    v
Service B creates ShippingTask linked to rev11.
``

If B reads replica v10 and emits a shipping task using an outdated shipping address, it breaks **writes-follow-reads / causal dependency**.

### Tests

1. Service A commits v11 and emits a durable event carrying operation ID and revision.
2. Ensure Service B receives the event per workflow.
3. Hold replica B at v10 in the lab.
4. Have B read with its required consistency context.
5. Verify the task never commits from v10 when the event already specified v11.

### Mitigations

- Carry minimum revision / causal tokens in event metadata.
- Read from a source/replica passing a version gate.
- Wait for propagation or apply bounded retries/failures.
- Where events carry complete authorized state, process directly from the versioned event to avoid unnecessary read-backs.

### Distinguish Event Order from State Order

Per-partition broker offsets do not establish global source order across all entities and partitions. Choose keying, ordering, and causal metadata carefully.

## 56. Transaction Snapshots Can Intentionally Read Older State

A snapshot transaction starting before a write:

```text
T0: Transaction R begins at snapshot rev10.
T1: Another session commits rev11.
T2: R reads object -> rev10.
``

Under snapshot isolation, observing rev10 is **correct** for its snapshot. You cannot treat "read invoked at T2" as an independent fresh read when the transaction pinned its snapshot at T0.

### Tests Must Record Snapshot Boundaries

- When did the transaction begin?
- What is its read timestamp / snapshot boundary?
- Did the write occur inside the **same transaction**?
- Did the transaction commit or abort?
- What read concerns apply inside vs. outside transactions?

### "Read Own Uncommitted Writes"

Reading uncommitted writes inside the **same open transaction** is intra-transaction visibility, distinct from **read-after-write after an ACKed committed write**. Never conflate the two.

### Client Pool Reuse

If Java code accidentally leaks an old transaction context or snapshot across HTTP requests, endpoints serve stale data repeatedly. When debugging staleness, inspect transaction lifecycles as well as replication lag.

## 57. Cross-Region Failover and Session Context

Scenario:

```text
R1 write rev11 ACK.
Region router fails over client to R2.
R2 read returns rev10.
``

Questions to answer:

1. Is cross-region replication synchronous or asynchronous?
2. What does an ACK in R1 guarantee about R2?
3. Are session tokens meaningful in R2?
4. Does R2 support waiting, routing, or failing by minimum revision?
5. What are the documented RPO and read freshness contracts on failover?
6. Can dual-primary conflict resolution make revisions non-linear across regions?

### Never Fix by Blindly Raising Local Read Consistency

Region R2 may not have received the write yet even if R2 executes a locally strong read **inside R2**. Local strong reads cannot teleport uncommitted bytes from R1 to R2.

### Failover Tests

- Write v11 in R1 and capture ACK.
- Record regional replication position.
- Sever routes to R1 in an approved lab environment.
- Read in R2 under documented semantics.
- Reconnect and verify token handling.
- Check durability and invariants after failback.

Separate findings into **regional RYW, cross-region visibility, failover RPO, and session portability**.

## 58. Network Partitions: Stale Reads Can Be a Valid Degraded Mode

During a partition:

```text
Minority side:
  local replica last visible rev10

Majority side:
  write rev11 committed
``

A product catalog API may **allow returning rev10** briefly under a freshness budget, whereas a payment or authorization endpoint must reject if it cannot guarantee the minimum revision.

### Safe Testing

- Use synthetic records, isolated test namespaces, and fault injectors with TTLs and kill switches.
- Place clients on both majority and minority sides.
- Classify responses: fresh, stale within budget, stale beyond budget, timeout/error.
- Never equate `HTTP 200` with business correctness.
- After healing, verify zero stale regressions and inspect final state.

### Every System Must Choose a Trade-Off

An isolated minority partition cannot simultaneously serve arbitrary strong writes and strong reads when quorum is unreachable. Design **degraded stale/read-only modes or fail-closed gates** per business contract.

## 59. Cache Failovers and Session-Level Stale Regressions

History:

```text
T0 Redis primary holds profile rev11.
T1 Client reads rev11.
T2 Primary fails before replica applies last change.
T3 Replica promoted with rev10.
T4 Client reads rev10.
``

If Redis is only a cache, the app can discard the stale entry and read from the authoritative database. If Redis is the source of truth for session state, evaluate the durability/RPO of that Redis topology.

### What to Test

- Replica lag prior to failover.
- Client routing after promotion.
- Cache invalidation and key generations.
- Minimum revision propagation from prior reads.
- Whether the source suffered data loss/regression or only the cache lagged.

Do not confuse a lagging cache with the authoritative database losing an acknowledged write, even though both produce stale API responses.

## 60. Testing Moments Where Session Context Is Lost

Application events that drop context:

- JWT refresh or auth session rotation.
- HTTP gateway restarts.
- Microservice pod rollouts.
- Mobile app backgrounding or process kill.
- WebSocket reconnects.
- Database driver/client re-instantiation.
- Load balancer cookie resets.
- Circuit breakers rerouting traffic.
- Session store TTL expiration.

### Matrix

| Event | Same User? | Same DB Session? | Should Context Persist? |
|---|---|---|---|
| New TCP socket | Yes | Possibly | Yes, if DB API keeps logical session |
| New HTTP request | Yes | Often no | Yes if app promises cross-request RYW |
| JVM restart | Yes | Usually no | Requires external/app token strategy |
| New phone | Yes | No | Only if contract spans devices |
| User logs out/in | Same account | New session | App-contract dependent; document clearly |
| Region failover | Yes | May differ | Requires cross-region replication/causal protocol |

Each row is a **test scenario**, not an automatic NoSQL guarantee.

## 61. Testing Stale Data and Authorization Revocation

Flow:

```text
T0 User U has ADMIN permission rev10.
T1 Admin revokes ADMIN; source permission rev11 ACK.
T2 Service B reads stale rev10.
T3 Service B authorizes sensitive write.
``

If security contracts require immediate revocation (or within a tight bound), the stale read at T2 causes a **security breach**, not a minor UX glitch.

### Testing

1. Create synthetic test users/roles in the lab.
2. Write revocation rev11 to the authority.
3. Deliberately delay caches/replicas.
4. Send sensitive requests from a fresh session/connection.
5. Verify the action is denied when fresh state is unavailable.
6. Log evidence without touching real admin credentials.

### Mitigations

Use versioned policy epochs, fail-closed gates, short authoritative checks for critical actions, or explicit token revocation lists. **Never allow stale-while-revalidate on authorization grants** if security policy forbids it.

## 62. Testing Stale Data Across Pagination and Multi-Page Reads

A client reads page 1 from Replica A (revision 11) and page 2 from Replica B (revision 10):

```text
Page 1: sort snapshot S11
Page 2: sort snapshot S10
``

Consequences:

- Duplicate items across pages.
- Missing items.
- Shifted sort order.
- An entity written by the user appears on page 1 yet disappears on page 2.

### Different from Single-Key RYW

Multi-page reads require snapshot, PIT, or cursor continuation semantics; **per-key session RYW** does not automatically create a globally consistent pagination snapshot.

### Tests

- Record exact query, filters, sort order, and session tokens.
- Use unique tie-breaker keys.
- Record snapshot/PIT boundaries.
- Switch physical routes between pages (where permitted).
- Assert zero duplicates or omissions relative to the expected snapshot set.

Never run offset pagination over rapidly mutating datasets and blame replica consistency for every skipped or duplicated item.

## 63. Never Measure Freshness Using Untrusted Client Clocks

If a mobile device runs 3 minutes fast, Server A runs 1 minute slow, and Server B is accurate:

```text
Client timestamp: 10:03
Source commit timestamp: 09:59
Read response timestamp: 10:00
``

Differences reflect clock skew as well as replica lag. In correctness tests, prefer:

- Authoritative source revisions, sequences, or operation IDs.
- Causal tokens or bookmarks.
- Monotonic elapsed timers within a single process.
- Server-side log/commit positions where exposed.
- Explicit error bounds when measuring time across hosts.

When cross-host wall clocks are unavoidable, record NTP sync status and uncertainty bounds rather than treating raw timestamp subtraction as exact staleness age.

## 64. False Positives in RYW Tests

Setup errors:

1. Write timed out, yet the test counted it as ACKed.
2. A concurrent writer committed v12 while the oracle demanded exact v11.
3. A read transaction opened its snapshot before the write.
4. The test key was deleted/recreated, resetting its revision.
5. The test read the wrong tenant, partition, or region.
6. A cache intercepted the response instead of the intended test route.
7. Session tokens/objects were dropped between calls.
8. Code failed to await an async write future's completion.
9. Revisions from two separate authorities were compared directly.
10. Hidden driver retries switched routes without the test logging it.

### Reporting When Evidence Is Incomplete

If you cannot verify which replica served the read, report "application read returned stale response," never "replica B broke its guarantee" without route proof.

## 65. False Negatives in RYW Tests

Ways tests miss real bugs:

1. Tests always hit primary while production reads secondaries.
2. Tests always reuse one JVM/driver session.
3. Sleeping 5 seconds before every read hides transient staleness.
4. Asserting only HTTP `200` without inspecting revisions/payloads.
5. Testing inserts on unique keys without testing deletes.
6. Never forcing reconnects, pod rollovers, or failovers.
7. Tracking averages while ignoring p99/max tails.
8. Stopping as soon as v11 appears without checking monotonic regression.
9. Testing only under idle load when replicas always keep up.
10. Hitting one hot cached record from app-local state.

### Fixes

Include **route/session perturbations, replica lag injection, cache controls, and concurrent workloads**. Keep happy-path checks, yet never treat them as proof of production contracts.

## 66. Fault Injection: Deliberately Slowing a Replica in the Lab

Testing only when replica lag $\approx 0$ misses production behaviors. In approved labs:

- Pause or delay replication apply on one test replica using supported tooling.
- Inject narrow inter-node network latency or packet loss.
- Pin read preference/routes to a known lagging replica.
- Rotate connection pools or sessions between write and read.
- Trigger leader failover right after write ACK and before read.
- Briefly disconnect cache invalidation streams.
- Pause a CDC consumer to simulate search freshness lag.

### Illustrative Experiment

```text
Steady state: 3 replicas, synthetic tenant.
T0: Hold replica C at revision 10.
T1: Write revision 11 through legal primary route -> ACK.
T2: Read from replica C without causal context -> observe.
T3: Read from replica C with required context -> observe.
T4: Release replication hold; measure convergence.
``

### What Good Results Look Like

- Reads without RYW guarantees on C may return v10; the harness detects staleness accurately.
- Reads with causal requirements **never return v10**; they wait or time out per API contract.
- After releasing the hold, C converges; time-to-visibility is recorded.
- Session routes and metadata in logs match the fault scope.

### Safety

Run strictly on synthetic data in approved environments with TTLs, kill switches, and abort thresholds. Never break production replication or drop a production AZ just to test a single-key RYW assertion.

## 67. Testing Failover Between ACK and Read

Scenario:

```text
Writer         Primary A         Replica B/C
  |-- v11 write --->|
  |<-- ACK ---------|
  |                [A becomes unavailable]
  |                [new leader elected]
  |-- read v11 via new route ------------> ?
``

### Four Distinct Outcomes

1. New leader returns v11 → PASS for observed read; test longer durability if RPO applies.
2. New leader returns v10 → stale; inspect write durability/concern, session propagation, and routing.
3. Read times out → availability/latency failure; do not equate with returning stale values.
4. Write ACK was actually ambiguous → cannot assert "ACKed write lost"; reconcile first.

### Data Integrity Check

After recovery, read the authoritative source record with appropriate consistency settings; reading one stale replica alone does not prove data loss.

### Forbidden Runbook Actions

- Lowering write concern/durability just to return faster responses.
- Retrying non-idempotent payments/orders with new operation IDs after timeouts.
- Forcing an old leader back online without fencing or consensus protocols.

## 68. Investigating a Stale Response in Production

A user reports "I updated my email, yet the old email still appears":

```text
Step 1: Identify exact request and tenant-scoped entity.
   |
   v
Step 2: Verify write outcome and source revision.
   |
   v
Step 3: Trace GET route: cache / read replica / search / app state.
   |
   v
Step 4: Compare observed revision with required minimum.
   |
   v
Step 5: Check session context and connection changes.
   |
   v
Step 6: Inspect replica/CDC/cache lag and recent failover.
   |
   v
Step 7: Mitigate safely and verify user-visible contract.
``

### Concrete Triage

| Evidence | Primary Hypothesis |
|---|---|
| Source primary v11, Redis cached v10 | Broken invalidation / version gate |
| Source primary v11, secondary v10 | Replication lag / read preference |
| Same driver session PASS, new pod FAIL | Session context not propagated |
| Direct DB PASS, search API FAIL | CDC / index refresh / read-model lag |
| Source after failover holds only v10 | Weak write ACK / durability, rollback, or identity |
| Source validly at v12, app returns status != v11 | Concurrent update; check revision oracle |
| Client UI v10, HTTP API v11 | Client-side cache / offline state |
| Read timeout with causal token | Replica behind causal boundary, routing, or unavailability |

### Never Debug Using Raw PII in Logs

Use synthetic reproductions, redacted IDs, authorized trace IDs, and per-key version metadata. Where real user records are involved, inspect minimal fields strictly under incident and authorization policies.

## 69. Layered Runbook for Fixing RYW Bugs

### Database Layer

- Audit write/read concerns, read preferences/CLs, and quorum/replica placement.
- Check driver, topology, and retry configurations.
- Verify the source revision or commit position that was ACKed.
- For RYW, use supported causal sessions, strong reads, or target version preconditions.

### Application Layer

- Propagate minimum revisions or causal tokens across HTTP and message boundaries.
- Scope tokens strictly to user, tenant, and entity.
- Never compare version numbers across distinct source authorities.
- When a reader lags, apply bounded retries/fallbacks or return an explicit pending/error response.

### Cache / Search Layer

- Invalidate or version-gate caches.
- Route critical operations to authoritative reads.
- Use refresh/visibility tokens or await matching projection watermarks.
- Measure source-to-visible lag continuously.

### Operations Layer

- Never silence stale-read alerts broadly.
- Assign runbook owners, SLOs, and error budgets.
- Maintain regression tests for reconnects and failovers.
- Monitor capacity impacts of strong reads and causal waits.

### Recovery Verification

A fix is complete only when:

1. Contract test oracles report zero violations in scope.
2. Error, timeout, and latency SLOs stay within budget.
3. No duplicate data or authorization bypasses were introduced.
4. End-to-end APIs (not just direct DB queries) return the required version.

## 70. Why "Switch All Reads to Strong" Is Not Always the Answer

A quick fix:

```text
Read replica has occasional lag.
=> Force all reads to primary/strong mode.
``

While it resolves some stale reads, it:

- Increases leader/quorum load and cross-AZ network cost.
- Raises read tail latency when quorum is degraded.
- Still leaves global active-active consistency dependent on cross-region replication.
- Does not protect search, CDC, or caches if apps still read them.
- Forces catalog-wide overhead even when RYW is needed **only for the user who just wrote**.

### Fit Consistency to the Operation

| Operation | Suggested Contract to Evaluate |
|---|---|
| User views profile right after saving | RYW within logical user session |
| Public product listing | Bounded staleness or eventual freshness |
| Payment status | Never contradict acknowledged state |
| Permission check | Revocation-consistent / fail-closed |
| Search indexing | Source-to-visible freshness SLO |
| Analytics dashboard | Explicit snapshot timestamp |

Never assign one blanket consistency level without understanding access patterns, SLOs, and correctness trade-offs.

## 71. End-to-End Test Scenarios for Web Applications

Java API with web login sessions, Request A hitting Pod A and Request B hitting Pod B:

```text
Preparation:
  create synthetic user and profile record rev 1

Write:
  PATCH /profile -> rev 2 acknowledged

Scenario 1:
  GET /profile through pod A -> rev ?

Scenario 2:
  GET /profile through pod B -> rev ?

Scenario 3:
  restart pod A, keep user session -> GET rev ?

Scenario 4:
  read with cache hit rev1 -> rev ?

Scenario 5:
  regional routing failover -> GET rev ?
``

### Data to Capture

- HTTP request/response correlation IDs.
- Logical user session ID (redacted).
- Write ACK revision / operation ID.
- App pod identifier.
- Database/session/route mode.
- Cache hit/miss and cached revision.
- Read response revision and value hash.
- Time to first visibility, stale ratio, and timeouts.

### Works with Any HTTP Test Harness

No specific tool is required. What matters are **request sequencing, route controls, oracles, and evidence**. If a harness cannot reliably force pod or route switches, mark that axis inconclusive rather than assuming coverage.

## 72. Risk-Based Test Matrix by Business Domain

| Domain | Same Session | New Session | Failover | Cache / Read Model | Priority |
|---|---|---|---|---|---|
| Profile update | Yes | Yes | Yes | Yes | UX + data accuracy |
| Password change / access revoke | Yes | Yes | Yes | Yes | Security, fail-closed |
| Order status after payment | Yes | Yes | Yes | Yes | Never contradict ACKed effect |
| Inventory reservation | Yes | Yes | Yes | Per design | Preserve invariants |
| Search product metadata | Yes | Yes | Yes | Yes | Freshness bound |
| Social feed like count | Yes | Yes | Yes | Yes | Eventual if documented |
| Analytics aggregate | Not necessarily RYW | Snapshot timestamp | Per RPO | Pipeline | Freshness SLA |

### Scale Complexity Progressively

You do not need millions of requests before writing a baseline test. Start with **one synthetic key, one verified ACK, and one versioned read**, then escalate:

```text
same session
  -> physical reconnect
  -> logical session switch
  -> different app pod
  -> replica/cache route change
  -> failover/network partition
  -> multi-region and CDC projection
``

## 73. Alerting and Observability for Stale Reads

Suggested metrics:

| Metric | Meaning |
|---|---|
| `ryw_check_total{result=pass|stale|error}` | Synthetic RYW probe outcomes |
| `minimum_revision_wait_seconds` | Wait time for replica catch-up |
| `read_revision_gap` | Observed version lag in tests |
| `replication_applied_lag` | Replica lag per source-specific metric |
| `cache_version_regression_total` | Cache overwritten by older version |
| `cdc_source_to_visible_age_seconds` | Projection freshness lag |
| `driver_server_selection_seconds` | Server discovery and routing time |
| `connection_reconnect_total` | Connection churn rate |
| `session_context_missing_total` | Share of requests lacking needed causal context |
| `read_timeout_total` | Availability cost of waiting for causal boundaries |
| `write_outcome_unknown_total` | Uncertain writes excluded from RYW assertions |

These are **illustrative metric names**, not built-in defaults across all SDKs.

### Keep Labels Free of Sensitive Data

Good labels: `service, region, route_class, consistency_mode, outcome`—low-cardinality enums.

Never put in metric labels: raw `userId`, `email`, `sessionToken`, `orderId`, raw query payloads, or per-request revisions.

### An Actionable Alert

```text
[P2] Profile RYW synthetic probe failures after app-pod switch
Scope: prod / region R1 / profile-service
Observed: 3% stale values out of 1000 verified writes in last 10m
Owner: profile on-call
Runbook: trace cache version, session context and read routing
``

Thresholds are illustrative. For permission revocation or cross-tenant leaks, **a single confirmed violation** warrants immediate escalation regardless of rate.

### Missing Telemetry Is Not PASS

If a probe dies during a regional outage and stops emitting metrics, never treat stale ratio as `0`. Maintain heartbeat/no-data alerts and independent black-box probes.

## 74. Evaluating Performance Alongside Correctness

Change example:

```text
Before:
  stale responses 2%
  p99 read latency 80ms

After enabling causal waits:
  stale responses 0% (observed)
  p99 read latency 950ms
  read timeouts 3%
``

You cannot declare "success" just because stale reads dropped to `0`. If user SLOs demand `< 200 ms` p99 and high availability, the new design is unhealthy.

### What to Measure

- % RYW-passing reads across eligible post-ACK reads.
- % timeouts and errors.
- Tail latency, not just averages.
- Replica lag distributions.
- Extra leader/quorum capacity consumed.
- Cross-region network egress.
- Consistency wait duration.
- End-to-end business workflow completion.

### Ground Decisions in Real Experiments

Numbers above are hypothetical; cost and latency impacts depend on **actual workloads and fault profiles** rather than a fixed constant per consistency setting.

## 75. Tie Test Reports to Explicit Hypotheses

```text
Experiment ID: RYW-SWITCH-2026-11
Hypothesis:
  Within one web login session, writes acknowledged by
  profile API are visible to subsequent reads even when
  the next request is handled by a different app pod.

Source:
  synthetic profile P
  datastore/version/topology documented

Controls:
  no concurrent writer
  revision monotonic and authoritative
  write ACK verified
  new HTTP request after ACK
  pod route change confirmed

Observed (hypothetical):
  1000 verified writes
  1000 post-ACK reads
  7 stale reads from pod B cache
  12 read timeouts
  981 fresh reads

Verdict:
  FAIL RYW for specified app-level contract
  FAIL latency/availability separately for timed-out reads

Suspected cause:
  cache version gate absent on pod B

Action:
  introduce minimum-revision propagation and guarded cache reads
  replay the identical scenario after fix
``

This is a **hypothetical report template**, not real telemetry. Never claim "datastore broken" when evidence shows the application cache returned stale data.

## 76. Case Study A: Same-Connection PASS, Reconnect FAIL

### Context

An application stores user profiles in a MongoDB replica set—writes go to primary, reads to secondaries. During testing:

```text
T0: Write profile rev21 using S1 -> majority ACK
T1: Read rev21 within S1 -> PASS
T2: Close S1 and re-create driver session S2
T3: Route read to secondary -> rev20
T4: Wait 200 ms -> read rev21
``

### Analysis

- Same-session testing covered one causal path, proving nothing about new sessions.
- Session `S2` carried no causal context.
- Secondary lag explains the stale read at T3.
- If the app contract promises RYW across HTTP requests / login sessions, T3 is a violation.
- If the datastore promises causal RYW only within a preserved causal session, T3 sits outside that guarantee.

### Fix and Retest

1. Define the application-level contract explicitly.
2. For secondary RYW, propagate supported causal metadata or enforce minimum-revision gates.
3. Avoid forcing all queries to primary before profiling workload and latency.
4. After fixing, retest same session, new session with context, new session without context, and failover.

### Takeaway

**Session scope is part of the contract**, not an implementation detail to ignore.

## 77. Case Study B: DynamoDB Base Table Matches, GSI Returns Missing

### Context

An account registration flow:

```text
PutItem user U123, emailHash H -> ACK.
GetItem U123 from base table, strong read -> U123.
Query GSI by emailHash H immediately -> no matching items.
Query GSI after propagation -> U123.
``

### Analysis

GSI queries do not share the consistency contract of strongly consistent base-table `GetItem`. Passing `GetItem` never implies immediate email lookup via GSI will pass.

### Options

- Right after signup, carry the ID from the write ACK and read the base table.
- Enforce email uniqueness via an **authoritative conditional claim**, never an eventual GSI query-then-insert.
- If immediate email lookup is mandatory, redesign the data model or authoritative store.
- Communicate indexing/activation pending states in the UI if acceptable to business.

### Follow-Up Test

Stress concurrent signups with the same normalized email; GSI lag must never allow two accounts to be created when uniqueness is required. That tests an invariant broader than RYW.

## 78. Case Study C: Two Consecutive Reads Regress

### Context

```text
Replica R1 applied revision 45.
Replica R2 applied revision 43.

Session S:
  Read 1 routed R1 -> rev45.
  TCP reconnect.
  Read 2 routed R2 -> rev43.
``

### Analysis

- Session S issued zero writes, yet suffered a monotonic-read violation.
- Connection rotation broke sticky routing or minimum-revision tracking.
- Permitted under pure eventual reads; broken if the logical session promises monotonic reads.

### Mitigation

Enforce minimum-revision gates, supported session tokens, or routes guaranteed to hold at least revision `45`. If unmet by deadline, wait or return a clear bounded error instead of returning `43`.

### Test

Feed `45 → 43` into the oracle and confirm detection. Also confirm `45 → 46` passes and timeouts are not misclassified as stale.

## 79. Case Study D: CDC Search Index Sees Deletes Too Late

### Context

An app deletes an order from search results:

```text
T0: Source delete order O1 at revision 18 -> ACK.
T1: API direct source GET O1 -> not found.
T2: Search index query returns O1 revision 17.
T3: CDC connector restarts.
T4: Search index eventually removes O1.
``

### Analysis

Not all source writes appear in search immediately. Yet when deletes enforce privacy or authorization boundaries, stale exposure is unacceptable.

### Testing

- Create synthetic deletes retaining tombstones/versions.
- Measure source ACK to index-visible deletion.
- Pause CDC in the lab to test retention and catch-up.
- Inspect query responses and cache layers.
- Ensure index restarts never resurrect deleted records via old replays.

### Mitigation

If business requires hiding `O1` immediately after delete ACK, filter against an authoritative deletion registry, suppress stale search hits, or delay delete completion semantics per contract. **Never claim every replica is wiped just because the source returned 200.**

## 80. Case Study E: Fresh Read Times Out Instead of Returning Stale

### Context

A session writes revision 55, then reads a lagging replica carrying its causal marker:

```text
Write rev55 -> ACK.
Read with min rev55 -> waits.
Read times out after 2s.
No stale response returned.
``

### Analysis

The safety rule "never return an older version" held, yet the application **failed read availability and latency**.

### Tests Need Two Assertions

1. Safety: zero stale success responses.
2. Liveness: requests finish within deadline at the contracted success rate.

Never mark timeouts as "RYW PASS" and exclude them from user-facing error budgets. If causal waits queue up under load, adjust capacity or routing rather than raising timeouts endlessly.

## 81. Case Study F: The "ACK" Was Not Actually an ACK

### Context

An app calls an async API:

```java
CompletableFuture<Void> future = submitWrite();
// Bug: tests mark write successful here, before future completes.
VersionedProfile p = readProfile();
``

The test observes stale data and reports "NoSQL violates read-your-writes."

### Analysis

The write had not finished, so **write ACK precedes read invocation** never held. The history proves no RYW bug.

### Fix

Await future completion with confirmed commit outcome per SDK contract. If the future times out, record `UNKNOWN_WRITE_OUTCOME` and reconcile rather than assuming success.

### Lesson

A consistency test without an exact **success boundary** generates both false positives and false negatives.

## 82. Thirty Practice Exercises

### Exercise 1 — Detecting an RYW Violation

Client A writes `X=1` and receives a successful ACK. Next, A reads `X=0` in the same causal session. Which guarantee broke? How does your verdict change if A requested only eventual reads with no RYW contract?

### Exercise 2 — Concurrent Writers

A writes `status=PAID` rev11, B then writes `status=CANCELED` rev12, and A reads rev12. Is asserting "must return PAID" right or wrong? Write the proper assertion when revisions are totally ordered per entity.

### Exercise 3 — Monotonic Reads

A client reads rev8 and then rev7 from another replica without issuing any write. Is this an RYW violation? Which property describes it accurately?

### Exercise 4 — Linearizability

Client A's write v11 finishes before Client B's read starts, yet B reads v10. What broke if the object contract is linearizable? Why does this not automatically violate a session-only guarantee when B lacks causal context?

### Exercise 5 — Overlap

Write starts at T0, read starts at T1, write ACKs at T2, and read returns old data at T3 (`T0 < T1 < T2 < T3`). Why cannot this history be used as decisive proof of a read-after-success violation?

### Exercise 6 — ACK Semantics

A NoSQL database ACKs writes locally on primary before replication, and primary dies right after ACK. Design two tests: read visibility while primary lives, and durability/RYW after failover. Which configurations must be recorded?

### Exercise 7 — Session Scope

A web app uses a 24-hour user cookie while opening a new MongoDB driver session per HTTP request. Does the shared user cookie imply a shared database causal session? Propose an application-level guarantee.

### Exercise 8 — Physical Reconnect

Design a test where the driver socket closes while the logical session persists. What evidence proves the physical connection actually changed without losing causal context?

### Exercise 9 — Logical Session Reset

Keep the same SDK client, close session S1, and open S2 without passing a causal token. If S2 reads stale data, what is the verdict when the engine promises RYW only within S1?

### Exercise 10 — Token Propagation

S1 writes revision 11 and emits token M; S2 receives M and reads. Design a test confirming S2 never returns below the minimum while handling timeouts if replicas lag.

### Exercise 11 — Java Async

Code calls `sendWriteAsync()`, `sleep(100ms)`, then reads. Why is causal ordering unreliable? Rewrite using `CompletableFuture.thenCompose` and an explicit completion boundary.

### Exercise 12 — MongoDB Majority

A test sets `majority` write concern and `majority` read concern on a secondary, yet opens a fresh session without causal context. Can you conclude RYW works across session resets? How should the setup change?

### Exercise 13 — MongoDB Read Preference

You configure `secondaryPreferred` and pass 1,000 runs. Why might all reads actually have fallen back to the primary? What route evidence must you collect?

### Exercise 14 — DynamoDB GSI

`PutItem` ACKs and `GetItem(ConsistentRead=true)` sees the new item, while `Query` on a GSI misses it. Is this necessarily a bug? How else can signup lookups meet UX needs?

### Exercise 15 — DynamoDB Global Tables

A writer writes in R1 and a reader reads in R2. List every fact needed about Global Table mode, read mode, replication, and session/region routing before issuing a verdict.

### Exercise 16 — Cassandra Quorums

`RF=3`, `W=2`, `R=1`. Two replicas hold v11 while the third holds v10. What can a read return? How does changing `R=2` affect idealized intersection, and why is it still insufficient to prove global linearizability?

### Exercise 17 — Cassandra LWT

Compare a normal `UPDATE` against conditional `UPDATE ... IF version=10`. Which tests require serial consistency, and why should you never assume normal writes match LWT strength?

### Exercise 18 — Redis Replicas

`SET` succeeds on primary; an immediate replica read returns stale data. Design tests for primary reads, replica reads, and failover. Why does `WAIT` not guarantee absolute durability across every failover?

### Exercise 19 — Elasticsearch Refresh

Document indexing ACKs; real-time `GET` sees it while Search misses it. Explain why. What questions do `refresh=wait_for` and pre-/post-write PIT tests answer?

### Exercise 20 — Neo4j Bookmarks

Session S1 commits a relationship and S2 reads from a follower. Design tests with and without bookmarks, specifying transaction commit waiting and traversal targets.

### Exercise 21 — Cosmos DB Sessions

An app runs two SDK client instances across two pods. Pod A writes, Pod B reads stale data. Why is sharing a user ID insufficient? Design a session-token propagation test per logical partition.

### Exercise 22 — Couchbase Queries

A KV upsert succeeds while an indexed SQL++ query returns old data. Name the scan consistency / mutation token mechanisms to verify, and explain why KV `GET` passing does not prove query parity.

### Exercise 23 — Cache Version Races

Reader R loads v10, Writer W commits v11 and updates cache, then R writes v10 back into cache. Propose version guards / conditional fills to prevent stale regressions.

### Exercise 24 — Cross-Service Causal Chains

Service A writes Order rev11 and publishes an event. Service B consumes the event, reads rev10 from source, and creates a `ShippingTask`. Design causal tokens / minimum revisions and fail-safe gates preventing stale tasks.

### Exercise 25 — Deletes and Privacy

Deleting user record rev12 ACKs, yet the search index still surfaces rev11. If security forbids exposure after delete ACK, how must APIs, search, filters, and revisions behave? What tests verify it?

### Exercise 26 — Transaction Snapshots

A read transaction begins before write rev11 and returns rev10 after the write ACKs. Is this an RYW violation for a fresh read? Explain snapshot boundaries.

### Exercise 27 — Bounded Staleness

An app promises 99.9% of updates appear in search within 10 seconds. Design an experiment measuring time-to-first-visibility, misses/timeouts, and post-visibility regressions.

### Exercise 28 — Test Reporting

Out of 10,000 read attempts: 9,620 fresh, 230 stale, 120 timeouts, 30 errors. Compute the stale ratio over completed reads vs. all non-fresh outcomes. Explain why timeouts must remain in availability SLOs.

### Exercise 29 — Failover

Write rev99 ACKs, primary dies, session shifts to another region, and reads return rev98. List hypotheses across **durability, cross-region replication, session portability, routing, and concurrent writers**, plus evidence distinguishing each.

### Exercise 30 — Capstone Design

Design a test suite for:

```text
Browser (same login across requests)
    |
    v
Java API (multiple pods)
    |
    +-- Redis cache
    |
    +-- MongoDB source + replicas
    |
    +-- CDC -> Kafka -> Elasticsearch read model
``

The suite must include:

- RYW in the same driver session and across session resets.
- Pod/client route switches and app-level causal context propagation.
- Reads across primary, secondaries, and stale Redis caches.
- CDC/search freshness and tombstone/delete handling.
- Bounded concurrency, revision oracles, single-writer and concurrent-writer cases.
- Lab failover and network partition tests with abort criteria.
- Monotonic reads across reconnects.
- Separate correctness, availability, and latency verdicts.
- Evidence/metrics free of raw PII.
- Fix-and-retest runbooks.

## 83. Design and Execution Checklist

### 83.1. Contract and Source of Truth

1. Exact guarantee named: RYW, monotonic reads, causal, bounded staleness, or linearizability?
2. Exact scope specified: key, partition, session, user, process, or region?
3. Time, availability, and freshness SLOs defined?
4. Source revisions authoritative, ordered, and incarnation-aware?
5. Concurrent writers accounted for so `value == expected` does not falsely fail?
6. Write ACK semantics clear regarding concern, quorum, and durability?
7. Write timeouts / unknown outcomes separated cleanly?
8. Reads inside pre-write transaction snapshots distinguished?
9. Source-vs-source comparisons separated from source-vs-derived read models?
10. Business invariants verified alongside revisions?

### 83.2. Sessions, Routing, and Data Paths

11. Driver sessions preserved properly and thread-safety rules respected?
12. Physical reconnects and logical session resets tested independently?
13. New SDK clients, JVMs, pods, and cross-device flows tested where promised?
14. Causal contexts, tokens, and bookmarks passed via supported APIs?
15. Tokens verified not to drop across HTTP gateways, session stores, or regional routes?
16. Tests confirmed to actually switch replicas, nodes, or regions as intended?
17. Read concerns, read preferences, and CLs recorded explicitly?
18. Cache hits/misses and cached revisions observable?
19. GSI, search, and CDC distinguished from base-table / primary reads?
20. Pagination, snapshots, and PIT semantics verified for multi-item reads?

### 83.3. Operation Histories and Oracles

21. Read invocations start strictly **after write ACK** when testing RYW?
22. Barriers/futures used instead of `sleep` for ordering?
23. Operation IDs, session IDs, routes, and result classes recorded?
24. Stale results, missing records, timeouts, authz errors, and unknown writes separated?
25. Both revisions and payloads/invariants checked where applicable?
26. Insert, update, delete, TTL, and tombstone semantics tested?
27. Negative controls deliberately returning stale data included to validate oracles?
28. Monotonic regressions tested after observing newer revisions?
29. Time-to-visible and stale ratios reported with exact denominators/windows?
30. Unverified routes, sources, or tokens marked `inconclusive`?

### 83.4. Faults, Safety, and Operations

31. Replica lag, reconnects, and leader failovers tested in approved environments?
32. Fault injectors enforce scopes, timeouts, and abort/rollback controls?
33. Zero real payments, PII, or destructive production impacts?
34. Rate limits, TTL cleanup, and bounded concurrent probes enforced?
35. Independent monitoring remains operational during fault-domain failures?
36. Errors and latency measured when causal reads wait or time out?
37. Session loss analyzed during app rollouts and JVM restarts?
38. Regional failovers tested with RPO and source revision reconciliation?
39. Alerts and metrics cover stale responses, min-revision waits, and telemetry loss?
40. Owners, runbooks, evidence, and post-fix regression scenarios maintained?

## 84. Common Misconceptions

| Misconception | Better Understanding |
|---|---|
| "Once a write is ACKed, every replica sees it immediately." | Depends on write concern, read concern, replication, and route |
| "One passing primary read proves system-wide RYW." | Proves only the tested path |
| "Same web login = same database session." | Not automatic; apps may allocate a new DB session per request |
| "A new TCP socket loses causal context." | Driver sessions can retain context across socket reconnects |
| "Same socket keeps causal session." | Not guaranteed; logical sessions have separate lifecycles |
| "Only returning exact v11 satisfies RYW." | Returning a valid newer v12 after a concurrent write also satisfies RYW |
| "A higher revision is always newer." | Must share one authority/order without resets or conflicts |
| "A write timeout means commit failed." | Remote commit may have succeeded while the ACK dropped |
| "Sleeping 1 second guarantees ordering." | Must await write completion / barrier |
| "Stale eventual reads are database bugs." | Permitted outside an RYW contract |
| "A causal read timing out means perfect availability." | Avoids staleness yet fails latency/availability |
| "Quorum overlap guarantees full linearizability." | Depends on protocol, concurrency, topology, and read/write settings |
| "MongoDB majority read preserves RYW across session resets." | Causal context / supported session protocols may be needed |
| "DynamoDB strong `GetItem` makes GSIs strong." | GSIs use separate async propagation and eventual reads |
| "Redis `WAIT` is a global transaction commit." | Replication ACKs do not guarantee consensus or zero-loss across all failovers |
| "Elasticsearch `GET` and Search share visibility." | Search depends on refresh and PIT semantics |
| "Neo4j bookmarks are merely tracing metadata." | Bookmarks actively enforce causal chaining per API |
| "Cosmos DB sessions follow users across SDK instances automatically." | Client-side token propagation and partition scope matter |
| "Cache invalidation never races." | Concurrent stale readers can write v10 over v11 |
| "CDC lag = 0 means search API has RYW." | Connectors, sink commits, refreshes, and caches still sit in the path |
| "0 stale reads in 100 runs proves staleness is impossible." | Insufficient to cover all interleavings |
| "Old read-only snapshots are stale-read bugs." | Snapshot contracts intentionally pin a point in time |
| "Sticky sessions solve reconnects and failovers." | Stickiness breaks across topology changes |
| "Making all reads strong is always optimal." | Must balance correctness, latency, capacity, and cost |

## 85. Conclusion

To test **read-after-write, stale reads, and session changes** in NoSQL, never stop at:

```text
save(x)
assert read(x) == x
``

A meaningful test explicitly states:

1. **Which write completed successfully**, under which ACK / write concern?
2. **Which read started afterward**, under which session, connection, region, and route?
3. **Which exact guarantee** is claimed, for which scope?
4. **Which revision or causal boundary** defines "no older than"?
5. **How differing outcomes**—fresh, stale, timeout, unknown—are classified?
6. **Whether session context survives or resets** across driver, JVM, pod, or region changes?
7. **Where caches, replicas, indexes, CDC, and transaction snapshots** sit on the read path?
8. **During failover or replication lag**, does the system wait, reject, fall back, or return stale data per policy?
9. **Is the test reproducible** with recorded histories, fault models, version settings, and synthetic data?
10. **After remediation**, do consistency, latency, availability, and business invariants all hold?

### Six Principles to Remember

- **RYW is a scoped guarantee, not a blanket product label.**
- **Stale reads are proven only via trustworthy histories and authoritative revisions.**
- **Write ACKs, read concerns, session tokens, and routes must be recorded explicitly.**
- **Physical reconnects differ from logical session resets or dropped causal contexts.**
- **Read models, indexes, and caches maintain freshness contracts distinct from source databases.**
- **Never "fix" stale reads by hiding errors, waiting forever, or bypassing durability and authorization.**

A design question worth keeping front of mind:

> **"Once a user receives confirmation that a write succeeded, if their very next read lands on a different session or a lagging replica/cache, what mechanism and automated test prove the application will never return an older version than promised—or will reject cleanly when freshness cannot be met?"**

Only when you answer with **explicit ACK boundaries, version/causal tokens, end-to-end histories, fault injection, and scope-accurate oracles** can you confirm your NoSQL read-after-write behavior honors the business contract even when connections and topologies shift.
