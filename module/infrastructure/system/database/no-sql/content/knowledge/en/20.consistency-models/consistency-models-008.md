# Reading Stale Data and Staleness Bounds Where Applicable

In a distributed NoSQL system, an API may confirm a write succeeded, yet immediately afterward a read request still returns **an older version of the data**. That case is called a **stale read**. It can be permitted behavior under the consistency model—not necessarily a technical bug. However, if stale data drives decisions about payments, inventory, or access permissions, the consequences can be severe.

Suppose a customer changes their address from `Ha Noi` to `Da Nang`. The server finishes updating, yet the detail page still shows the prior address. The cause may be a lagging replica, an un-invalidated cache, or an asynchronously synced read model.

This lesson belongs to the **Consistency Models** chapter in **NoSQL Database**. Its focus is identifying stale reads, staleness bounds **where applicable**, session guarantees, differences between eventual consistency and bounded staleness, and trade-offs among response latency, freshness, and availability.

## 1. What Reference Point Defines a Read as Stale?

Initial document:

~~~javascript
{
  _id: "customer-101",
  tenantId: "shop-17",
  address: "Ha Noi",
  version: NumberLong("10")
}
~~~

Application updates:

~~~javascript
{
  _id: "customer-101",
  tenantId: "shop-17",
  address: "Da Nang",
  version: NumberLong("11")
}
~~~

A subsequent read returns `version=10`. If the app already wrote version 11 successfully and the API promised users see their own updates, this is a contract-violating stale read.

Yet if a client is viewing **a report frozen at an earlier point in time**, fetching a version 10 snapshot can be completely valid. Staleness must be evaluated against **the data point the request is entitled to require**, not merely the age of an `updatedAt` field.

## 2. Related Phenomena That Are Not the Same

| Phenomenon | Characteristic | Example |
|---|---|---|
| Stale read | Returns a version older than the required point | GET v10 when v11 should be visible |
| Replication lag | Follower has not applied all source changes yet | Secondary still holds v10 |
| Read-your-writes violation | Client misses its own write | PATCH v11 then GET v10 |
| Monotonic-reads violation | Client saw newer version then saw older version | GET v11 followed by GET v10 |
| Cache stale | Cache holds older source data | Redis still has old price |
| Search/index lag | Search projection trails behind source | Search still shows ACTIVE after lock |
| Lost update | One write overwrites another's change | Two users save the same form concurrently |
| Dirty read | Sees uncommitted changes | Sees value that later rolls back |
| Non-repeatable read | Repeated read in a transaction sees changed value | Same row changes between two reads |
| Phantom read | Query result set changes | A new matching Order appears |

Never rely on one mechanism for everything: CAS prevents lost updates without making caches catch up; cache invalidation helps freshness without replacing source transactions.

## 3. Three Replicas and a Stale Read

Diagram:

~~~mermaid
flowchart TD
    Client --> Leader["Leader: version 11"]
    Leader --> A["Follower A: version 11"]
    Leader -. "Replicating" .-> B["Follower B: version 10"]
    Client --> Router["Read router"]
    Router --> B
~~~

Timeline:

~~~text
t0 Leader, A, B all at version 10
t1 Client sends write version 11
t2 Leader acknowledges write per write policy
t3 Follower A receives version 11
t4 Follower B has not received it yet, still version 10
t5 GET routes to Follower B
t6 GET returns version 10
t7 B catches up; subsequent GETs can return version 11
~~~

A replica can lag due to network, CPU, disk I/O, apply backlogs, restarts, or cross-region disconnects. **Replication lag** and **read routing** jointly determine the outcome: if the router hits a different node, the request may see newer data.

## 4. When Can Stale Reads Be Acceptable?

| Use Case | Tolerance | Reason |
|---|---|---|
| Popular posts list | Can tolerate staleness | Exploratory/discovery information |
| View counts and charts | Can lag per SLO | Near-real-time statistics |
| Service search | Can use eventual projection | Must re-check source before acting |
| Just-edited profile | Usually requires read-your-writes | Avoids jarring UX regressions |
| Inventory at checkout | Never decide from stale preview | Requires conditional writes |
| Balances, payment transactions | Stronger guarantees required | Business invariants |
| Permission revocation | High risk if stale | Requires authoritative authorization path |
| Closed historical reports | Can use snapshots | Point-in-time consistency preferred |

Not every part of a system needs one uniform consistency level. Lightweight read models work well for search, while strong conditional writes protect payments.

## 5. What Is Eventual Consistency?

A general description:

> If no new changes arrive, surviving replicas can exchange/repair discrepancies, and synchronization mechanisms operate normally, they eventually converge under the system's conflict-resolution rules.

Example:

~~~text
Time        Source  Replica
t0          v10     v10
t1          v11     v10
t2          v12     v10
t3          v12     v11
t4          v12     v12
~~~

Reads at t1–t3 may see stale copies. Eventual consistency **does not automatically promise**:

- Seeing the client's own write immediately.
- Never reading backward versions.
- Maximum lag of 100 ms, 5 seconds, or 1 minute.
- Zero conflicts when multiple regions write concurrently.
- Search indexes/caches syncing simultaneously with the source.
- Reading from an arbitrary replica always returns the latest value.

Convergence also does not guarantee the final value is what every writer intended; conflict resolution may select a winner by a specific ordering rule or timestamp.

## 6. Eventual Consistency Has No Default Time Bound

Suppose:

~~~text
Region A: v10 -> v11 -> v12 -> v13
Region B: v10, receives no updates from A
Network partition lasts 2 hours
~~~

A client in B can still read v10 for 2 hours if the system allows serving from the isolated copy. Only once connectivity and sync recover can data converge.

Thus a normal p99 replication lag of 200 ms **does not prove a 200 ms hard bound** during outages. Normal percentiles and worst-case guarantees are distinct concepts.

## 7. Read Latency vs. Staleness

- **Read latency:** time from client sending a request until receiving a response.
- **Staleness:** how far behind the returned data is relative to the required version or write.

Example:

| Read Source | Illustrative Latency | Version | Lag Behind v12 |
|---|---:|---:|---:|
| Follower B | 5 ms | v10 | 2 versions |
| Follower A | 12 ms | v12 | 0 versions |
| Leader | 60 ms | v12 | 0 versions |
| Search projection | 8 ms | v9 | 3 versions |

A very fast read can return very stale data. Guaranteeing freshness often changes routing, waiting, or timeout behavior, impacting latency or availability.

## 8. Version-Based vs. Time-Based Staleness

### Version-Based Staleness

If a single entity has a monotonically increasing version:

~~~text
Source customer-101: version 24
Response:            version 22
Lag:                 2 versions
~~~

We can compute:

\[
\Delta_v = v_{\text{latest known}} - v_{\text{read}}
\]

However, a gap of 2 versions could span 1 ms or several days. And one document's version number cannot be compared directly against another document's version.

### Time-Based Staleness

A read might miss a write committed 10 seconds ago. In time terms, that read missed a valid update from 10 seconds earlier.

However, `now - updatedAt` **does not reliably measure staleness**: a record untouched for two years can still be the latest version, while a record with `updatedAt` 1 second ago can already be stale if the source committed a newer write 100 ms ago.

Measuring time-based staleness requires trusted commit/checkpoint timestamps, bounded clock skew, and comparison against the source.

## 9. Bounded Staleness

**Bounded staleness** is a class of guarantees capping how stale a successful read may be. Systems can define the bound by:

- **Version count K:** no more than K versions behind.
- **Time T:** never missing a write committed more than T time ago.
- Combined K/T rules defined by the specific database engine.

Example `K=2`:

~~~text
Source latest v108
Allowed results: v106, v107, v108
Disallowed: v105 or older
~~~

A time-bound contract might state: “A successful GET never misses a write committed more than 5 seconds before the read.”

Such statements demand **scope**, **exact semantics**, **enforcement mechanisms**, and **failure behavior when unmet**. Never assume every product labeled “bounded staleness” combines K/T identically.

### If Replicas Fall Behind

The system can wait, route to a fresher source, or return an error/timeout. If it still returns overly stale data and reports success as if the bound were met, the guarantee is broken.

## 10. Hard Guarantees, SLOs, and Statistics

| Statement | Kind |
|---|---|
| “P99 lag was 300 ms last week” | Observed metric |
| “99.9% of GETs see fresh data under 2 seconds” | SLO |
| “Every successful GET trails by at most 2 versions” | Guarantee if engine enforces it |
| “Average read is 10 ms” | Latency |
| “Usually updates appear within a few seconds” | Expectation, not a bound |

SLOs permit a defined violation budget. A guarantee on successful reads is a correctness property of the model. **Never mistake a percentile chart for a hard bound.**

## 11. Linearizability and Strong Reads

A **linearizable** operation can be treated as taking effect at a single point between its start and completion, respecting real-time order of non-overlapping operations.

~~~text
Write W11: [---------- successful]
                                Read R: [----- result]
=> If read is linearizable, R must not return v10
   when W11 is the latest applicable write.
~~~

Yet the guarantee is scoped:

- It may cover only a single item/key/document.
- It does not automatically create a multi-document transaction snapshot.
- A “strong read” in one region is not automatically strong across all regions.
- Caches/search indexes may follow different models.
- Under network partitions, the system may wait or reject reads rather than serving stale data.

**Strong reads do not reserve the future.** If a GET reports 1 unit in stock, another request can buy it right after the GET; checkout still requires a conditional write at the source.

## 12. Read-Your-Writes

**Read-your-writes (RYW)** guarantees a client/session observes its own completed writes in subsequent reads.

~~~text
Client A:
  PATCH address="Da Nang" -> success v11
  GET profile             -> must return v11 or newer
~~~

Techniques include reading from the authoritative source, preserving session context, passing causal tokens, or waiting for followers to reach the applied version.

RYW **for A does not mean B in another region immediately sees v11**. It is a guarantee scoped to a specific client/session.

## 13. Monotonic Reads

Client reads:

~~~text
GET via Follower A -> v11
GET via Follower B -> v10
~~~

This is a **monotonic-reads violation**. The same client saw a newer version and then saw an older version.

A session can track:

~~~text
minimumObservedVersion(customer-101) = 11
~~~

Subsequent reads must return `version >= 11`, or wait/reroute/time out per policy. Unlike RYW, monotonic reads also protects newer versions **written by others** that the client has already observed.

## 14. Causal Consistency

A causal dependency example:

~~~text
W1: A publishes a post
R1: B reads that post
W2: B posts a comment
R2: C sees the comment without seeing the original post
~~~

Where causal consistency is required, seeing W2 may require seeing W1 because W2 depends on W1. This model protects causal relationships within its scope; it does not put all independent writes into one global order.

Commonly discussed session guarantees include read-your-writes, monotonic reads, monotonic writes, and writes-follow-reads. Always verify how the engine implements and propagates session tokens across reads and writes.

## 15. Consistent Prefix and Snapshots

Suppose:

~~~text
W1 Create Order
W2 Confirm Order
W3 Mark Shipped
~~~

A read seeing W3 without its preceding prerequisite steps produces an illogical history. Consistent prefix guarantees reads observe a contiguous valid prefix of history per the model definition.

Snapshot consistency reads a dataset consistently at one logical point in time. **Snapshots can intentionally lie in the past**: consistent at a point in time does not mean latest.

## 16. Multi-Layer Read Paths Cause Staleness

An application may fetch data through CDNs, browser caches, Redis, database followers, materialized views, or search indexes. Even when database-node replication has zero lag, another layer can still hold stale copies.

Distinct delay types include:

- **Replication lag:** follower trails behind the source.
- **Indexing lag:** read model has not processed committed changes yet.
- **Search visibility delay:** index ingested the change, yet searchers have not refreshed.
- **Cache invalidation delay:** stale cache entry has not expired or been purged yet.
- **End-to-end visibility lag:** time from write confirmation until the target API observes it.
- **UX lag:** time from user clicking Save until the UI displays the new version.

Always map **the actual read path** before investigating. A database replica lag = 0 dashboard does not prove caches or search are up to date.

## 17. Cache TTL Is Not a Freshness Bound

Suppose a cache TTL is 30 seconds. That **does not guarantee staleness is at most 30 seconds**, because:

1. The cache may have populated from a follower already 40 seconds behind.
2. CDN and Redis TTLs stack cumulatively.
3. `stale-while-revalidate` modes keep serving old entries.
4. Cache refreshes can fail or retry.
5. Invalidation events can drop or arrive out of order.
6. Browsers maintain their own caches.

A **soft TTL** may trigger background refresh; a **hard TTL** may stop serving an entry. Yet an entry's hard TTL does not equal a hard bound from the source write unless the system knows how fresh the cached source state was when loaded.

In systems using `stale-while-revalidate`, users immediately get past-soft-TTL copies to keep latency low. That suits feeds and approximate counters, not transactions or sensitive authorization.

## 18. Replication Lag Metrics Are Not Per-Request Guarantees

A dashboard reports 100 ms average lag, yet:

- One replica may lag by 5 seconds.
- The router may pick that exact replica.
- Metrics may sample only every few seconds.
- An isolated node may stop emitting fresh metrics.
- Write ACKs and apply checkpoints have different semantics.
- Requests may hit a cache rather than a replica.

To guarantee every successful read stays within a bound, you need an **enforced read-path mechanism** or an engine consistency level with that guarantee. High-lag alerts are operational tools—they do not block contract-violating reads.

## 19. Quorums: Intersection Alone Does Not Prove Linearizability

In some replicated designs, people check `R + W > N`, where `N` is replica count, `W` is write-acknowledging replicas, and `R` is read-participating replicas.

For example, `N=3, W=2, R=2` forces two-node quorums to overlap. This is an important intuition, yet **does not automatically prove every NoSQL store is linearizable**:

- The system may use sloppy quorums or hinted handoff.
- Replicas may ACK before applying or persisting to a certain level.
- Concurrent writes need proper ordering and conflict resolution.
- Last-write-wins may rely on timestamps affected by clock skew.
- Repair/anti-entropy may be incomplete.
- Quorums may be scoped per datacenter/region.
- Multi-key transactions do not arise automatically from single-key quorums.

Always read the consistency model, read/write concerns, and failure assumptions of the actual product.

## 20. MongoDB: Read Preference Chooses Where to Read

MongoDB replica sets let drivers route reads via preferences such as `primary`, `secondary`, `primaryPreferred`, `secondaryPreferred`, and `nearest` within topology and driver rules.

- `primary` reads target the primary, yet read concern still matters.
- `secondary` reads can experience replication lag.
- `nearest` optimizes latency/topology distance—**not newest data**.
- Preferred/fallback modes behave differently when nodes fail.

A write acknowledged on the primary does not make an immediate read on a secondary see that write.

Distinguish three questions:

- **Read preference:** which node serves the read?
- **Read concern:** what guarantee governs the data allowed to be observed?
- **Write concern:** to what scope was the write acknowledged/persisted?

Also account for session/causal context: hitting the right node does not protect read-your-writes if session context was dropped.

## 21. MongoDB: Majority Read vs. Latest Read

MongoDB offers read concerns including `local`, `majority`, `snapshot`, and `linearizable` for supported operations and topologies.

A `majority` read returns data that has been majority-committed under MongoDB semantics. However, **majority-committed does not mean globally latest at request time**. A replica may not yet reflect a newer write even though the data it returns was once majority-committed.

`snapshot` provides consistent point-in-time reads where supported, though that point can intentionally lie in the past.

`linearizable` read concern has stricter prerequisites and scope, typically single-document reads on the primary paired with appropriate write acknowledgments. It does not apply automatically to secondary reads or multi-document transactions. During network partitions when source authority cannot be verified, reads may block or time out; set appropriate timeouts.

## 22. MongoDB: Causal Sessions and Read-Your-Writes

With a causally consistent session and matching read/write concerns, MongoDB can preserve causal relationships like read-your-writes within supported scope.

Picture a client writing Customer v11 and receiving causal operation/cluster time; the next read carries session context so the system never serves state prior to the required point.

Common pitfalls:

- Subsequent HTTP requests open a new session and lose causal context.
- Multi-service apps fail to forward the appropriate token.
- Read/write concerns fail the prerequisites for the guarantee.
- Followers lag behind, causing requests to wait.
- Parallel operations reuse the same session against driver rules.
- Confusing session guarantees with atomic multi-document transactions.

Never enable secondary reads and blindly assume users always see their own writes.

## 23. MongoDB `maxStalenessSeconds`

A MongoDB read preference can specify `maxStalenessSeconds` during server selection to exclude secondaries **estimated to be too stale** per driver/server mechanics and configuration constraints.

Yet this is not proof that every HTTP response stays within N seconds of the source. It is a **node-selection policy** based on metadata estimates—it does not provide causal sessions or linearizability.

If no eligible node remains, server selection waits or errors per configuration. Never advertise a hard freshness bound merely because a parameter contains the word `staleness`.

## 24. DynamoDB: Eventual vs. Strongly Consistent Reads

DynamoDB's eventually consistent reads may not reflect recent writes immediately. It also supports strongly consistent reads for specific request/index types and scopes.

On base tables and local secondary indexes, strong reads can be requested per DynamoDB capabilities. **Global Secondary Indexes (GSIs)** sync asynchronously and do not support base-table/LSI strong-read semantics.

Thus after updating an item:

- Eventual `GetItem` from the table may see the old copy.
- Strong `GetItem` on supported API/tables provides stronger guarantees in that scope.
- `Query` via a GSI may miss the new item or return stale projected attributes.

To confirm an item's latest state, read the base table by key with strong consistency—or better yet, enforce invariants directly in a conditional write.

## 25. DynamoDB Global Tables and Multi-Region

With Global Tables, a write in Region A does not instantaneously appear in Region B across every replication mode.

For example, Region A has Order v11 while Region B still holds v10. A “strong” read in Region B must not be assumed to “see every write just committed anywhere in the world.”

Specify:

1. Global Tables mode and conflict-resolution mechanics.
2. Which region accepts writes and which serves reads.
3. Whether sticky-region sessions or causal tokens are required.
4. Which semantics decide concurrent multi-region writes to the same item.
5. If a read region partitions, does the API wait or serve stale?
6. Are business invariants region-local or global?

**Consistency always has a scope**; a consistency level name never replaces understanding topology.

## 26. Cassandra: Consistency Levels

Cassandra provides consistency levels like `ONE`, `QUORUM`, `LOCAL_QUORUM`, and `ALL` depending on capabilities and topology.

With replication factor 3, a write at CL=ONE and a read at CL=ONE can hit replicas with different states. Matching quorum reads/writes improves write visibility, yet you still must evaluate:

- Concurrent writes and conflict resolution rules.
- Timestamps and clock skew.
- Repair, hinted handoff, and anti-entropy.
- Datacenter/partition scope.
- Exact semantics of the read/write CLs.
- CAS requirements needing Lightweight Transactions (`IF`).

Never claim `QUORUM` is always linearizable, and never use a normal quorum read instead of conditional updates when insert-if-absent is required.

## 27. Managed NoSQL With Bounded Staleness

Managed services such as Azure Cosmos DB expose named consistency levels including strong, bounded staleness, session, consistent prefix, and eventual across supported configurations.

To use bounded staleness accurately, check documentation for **your exact version and deployment mode**:

- Is the bound K versions, T time, or a combined rule?
- Is scope per partition, region, or account?
- When replication lag exceeds the threshold, does the system wait, throttle throughput, or error?
- What are the configurable bounds for K/T?
- How are session tokens maintained?
- Do multi-region writes affect guarantees?
- How do read latency and availability behave under load and faults?

Never assign one universal number to every service with “bounded” in its label.

## 28. Search Projections Can Be Stale Even When the Source Is Strong

A Catalog system has a source DB and a Search index fed via CDC/outbox/queue.

Timeline:

- `t0`: Source has `Service ACTIVE, version 10`.
- `t1`: Source commits `Service INACTIVE, version 11`.
- `t2`: Search index has not processed the event yet, still `ACTIVE v10`.
- `t3`: Indexer applies event v11.
- `t4`: Searcher refreshes and queries observe `INACTIVE v11`.

A strong read from the source at t2 sees INACTIVE while Search still returns ACTIVE. There is no contradiction: the two read paths have **different sources and consistency semantics**.

For booking or permission decisions, never trust an eventual search hit alone—re-check the authoritative source.

## 29. Out-of-Order Events Regressing Read Models

Source:

- v10: PENDING.
- v11: CONFIRMED.
- v12: CANCELLED.

The indexer receives v12 first and delayed v11 afterward. Unconditional updates revert Search status from CANCELLED back to CONFIRMED.

Consumers need conditional apply keyed by `sourceVersion`: only apply events with a strictly newer version. The check and update must execute atomically **at the projection** to prevent two consumers racing on read-then-write.

For deletes, versioned tombstones may be needed so late events do not recreate documents. CAS at the source does not prevent out-of-order bugs in async copies.

## 30. Security: Stale Authorization

Revoking access or locking an account is security-sensitive. If an ACL cache or Search projection holds stale info, the API can grant unauthorized access.

Consider:

- Authoritative source checks for sensitive actions.
- Explicit cache invalidation/revocation flows.
- Failing closed when current permissions cannot be verified.
- Tenant isolation both in queries and at the source.
- Never using session consistency tokens as authorization proof.
- Auditing access decisions alongside source version state.

Freshness can be **a security requirement**, not merely a UX goal.

## 31. Strong Reads Do Not Replace Conditional Writes

Even if a linearizable GET shows 1 item left at 10:00:00, another request can buy it at 10:00:01. By 10:00:02, checkout still needs a conditional guard at the write source.

MongoDB example:

~~~javascript
db.inventory.updateOne(
  {
    _id: "shop-17#sku-A",
    available: { $gte: 1 }
  },
  {
    $inc: { available: -1 }
  }
);
~~~

In a single-document atomic update, the inventory predicate and decrement run together. A strong read shows state at one instant **without locking future mutations**.

## 32. Building a Read-Your-Writes API With Minimum Versions

Suppose a user PATCHes a profile and the server returns:

~~~http
HTTP/1.1 200 OK
ETag: "v11"
Content-Type: application/json

{"id":"customer-101","version":11}
~~~

The next GET can send:

~~~http
GET /customers/customer-101
X-Min-Version: 11
~~~

`X-Min-Version` is a **custom application header**, not a primitive supported automatically by every NoSQL store.

A server can:

1. Select a replica that has applied at least version 11.
2. If lagging, wait within a bounded deadline.
3. Fall back to the authoritative source or a sufficiently fresh replica.
4. If unmeetable before deadline, return an error/timeout.
5. Never silently return v10 while claiming RYW succeeded.

Pseudocode:

~~~text
getCustomer(id, minVersion, deadline):
    while before deadline:
        result = readFromPermittedSource(id)
        if result.version >= minVersion:
            return result
        waitOrRouteToNewerSource()
    return FRESHNESS_UNAVAILABLE
~~~

### Limitations

- Versions must advance monotonically across all write paths of the entity.
- Deleting a document produces a newer “not found” state; version/tombstone semantics are required.
- Recreating the same ID and resetting versions risks ABA issues; generations/epochs are needed.
- Per-document versions do not create multi-document snapshots.
- Client-supplied `minVersion` values that are too high can trigger unbounded waits if unvalidated.
- Session tokens do not replace authentication and tenant authorization.
- A fresh cached response does not guarantee multi-resource transaction invariants.

This is an API pattern that must map onto your real database's read concerns and session capabilities.

## 33. Sessions Across HTTP Requests

A flow:

~~~text
PATCH /profile -> success version 18
Client stores minimumVersion=18
GET /profile -> sends minimumVersion=18
Server returns version >=18 or reports unavailable
~~~

Edge cases to handle:

- Browser reloads, multiple tabs, mobile app background/foreground cycles.
- HTTP load balancers shifting API instances.
- Region switches when mobile devices change networks.
- Expired or lost session tokens.
- Deleted and recreated entities.
- User logouts and account switches.
- Forged tokens or cross-tenant scope misuse.

Sticky routing reduces follower hopping, yet does not guarantee the sticky replica caught up to all required writes. **Session guarantees must be enforced**, not merely hoped for via routing.

## 34. Old Timestamps Do Not Prove Staleness

Document:

~~~javascript
{
  _id: "product-101",
  name: "Mechanical keyboard",
  updatedAt: ISODate("2024-01-01T00:00:00Z")
}
~~~

If no writes happened after 2024, reading it in 2026 is still the latest version. Record age does not imply missing updates.

Conversely, a record with `updatedAt` from 1 second ago can already be stale if the source committed a newer write 100 ms ago.

Measuring staleness requires comparing against **a committed write the read missed** or a source checkpoint/version—not just computing `Date.now() - updatedAt`.

## 35. Clock Skew and Commit Times

Time-based staleness can span multiple milestones:

- Client sends write.
- Server receives write.
- Source commits.
- Replica applies.
- Search index refreshes.
- API responds.

These milestones often run on different clocks. Clock skew makes naive subtraction negative or artificially tiny.

Best practices:

- Use meaningful commit/checkpoint times from reliable sources.
- Monitor clock skew when absolute time is needed.
- Use monotonic clocks when measuring durations inside one process.
- Distinguish event time, ingest time, and commit time.
- Use log positions/sequences when timestamps fall short.
- Document error bounds when millisecond precision is impossible.

**Time-bound consistency must never be inferred merely from a client-supplied timestamp.**

## 36. Measuring Search/Replica Visibility Lag With Probes

One technique uses a probe record with incrementing versions:

1. Write version N to the source.
2. Wait for write acknowledgment under the chosen write concern.
3. Record T0 using the test process's monotonic clock.
4. Read via the exact target API/read route.
5. Poll until version N appears or the deadline expires.
6. Log elapsed time, node/region/route, timeouts, and errors.
7. Never exclude timeouts from statistics.

Pseudocode:

~~~text
sequence = nextProbeSequence()
writeProbe(sequence)
awaitAcknowledgment()
t0 = monotonicNow()
seen = false

while monotonicNow() - t0 < timeout:
    r = readProbeThroughTargetRoute()
    if r.sequence >= sequence:
        recordVisibilityDelay(monotonicNow() - t0)
        seen = true
        break

if not seen:
    recordTimeoutAndRoute()
~~~

### Why Probes Do Not Prove Hard Guarantees

- Probes may land on a lightly loaded partition compared to production data.
- Probe cache keys or routes may differ.
- Some paths may bypass Search or CDN in test harnesses.
- Write acknowledgment may not equal commit time as defined.
- Probes measure an **observed** distribution, not every real read.
- Dropping timed-out probes creates **survivorship bias**.

Supplement probes with node-level lag checkpoints, fault tests, and data-quality validation.

## 37. Testing Read-Your-Writes and Monotonic Reads

### RYW Test

~~~text
Session S:
  GET Customer -> version 10
  PATCH Customer -> success version 11
  GET Customer in same session
  ASSERT version >= 11
~~~

Intentionally route GET to a lagging follower; verify the app waits, reroutes, or times out per contract.

### Monotonic Reads Test

~~~text
Session S:
  GET via Follower A -> version 20
  GET via Follower B -> version 19
  ASSERT no successful result below version 20
~~~

If the API promises monotonic reads, returning v19 successfully is a violation. It must wait or reject reads when freshness is unmet.

Also test:

- API instance/server switches.
- Follower restarts.
- Leader failovers.
- Dropped session tokens.
- Cross-region reads.
- Deleted and recreated documents.
- Expired or cross-tenant tokens.

## 38. Fault Injection for Consistency

| Scenario | What to Observe |
|---|---|
| Replication blocked | Growing staleness and read behavior |
| Follower restart | Whether reads serve before catch-up |
| Leader failover | RYW, acknowledgments, error handling |
| Router hopping nodes continuously | Monotonic-reads violations |
| Lost cache invalidation | How long stale entries persist |
| Search indexer stopped | Index visibility lag and recovery |
| Out-of-order events | Whether projections regress `sourceVersion` |
| Clock skew | Whether freshness dashboards report bogus values |
| Slow cross-region network | Latency vs. freshness trade-off |
| Insufficiently fresh replica | Wait, fallback, or timeout? |

Never run destructive fault injection in production without isolation and formal approval.

## 39. Metrics to Track

### Replication

- Lag per node/region and apply log position.
- Catch-up duration.
- Actual read routing / read preference used.
- Write concern / quorum failures.
- Leader elections.
- Server selection timeouts.

### Cache and Projections

- Cache hit/miss and stale-serve counts.
- Soft/hard TTL expirations.
- CDC/outbox/queue lag.
- Indexer `sourceVersion` and Search visibility delay.
- Event retries, DLQs, and out-of-order counts.
- Source-to-projection drift.

### API / Session

- Read latency p50/p95/p99.
- Read-your-writes violation count.
- Monotonic read violation count.
- Freshness wait duration and timeout rate.
- Version lag distribution when source watermarks exist.
- Fallback rate to authoritative source.
- Requests unable to satisfy hard-bound consistency.

**Never merge read latency and freshness into one metric.** An API can respond very fast while serving stale versions.

## 40. Data-As-Of and Watermarks for Reporting

A reporting API:

~~~json
{
  "reportDate": "2026-11-14",
  "confirmedOrders": 12540,
  "dataAsOf": "2026-11-14T09:00:00Z",
  "generatedAt": "2026-11-14T09:05:00Z"
}
~~~

`generatedAt` is when the report was generated; `dataAsOf` must reflect the point through which the pipeline has completely processed data **by the pipeline's exact definition**.

Across multiple partitions, never take the newest timestamp from one partition and claim every partition reached that mark. Event-time watermarks also carry late-arrival semantics distinct from commit log positions.

## 41. Designing Multi-Mode Freshness APIs

| Mode | Example Read Path | Contract |
|---|---|---|
| `FAST` | Cache / follower | Best-effort, may be stale |
| `SESSION` | Session-aware replica / source | Read-your-writes / `minVersion` |
| `AUTHORITATIVE` | Strong / source path per engine | Stronger guarantee or error when unmet |

Application requests can allow:

~~~http
GET /customers/customer-101
X-Read-Mode: SESSION
X-Min-Version: 11
~~~

Response:

~~~http
HTTP/1.1 200 OK
ETag: "v11"
X-Data-Version: 11
Cache-Control: private, no-store
~~~

`X-Read-Mode` and `X-Data-Version` are custom design headers, not universal NoSQL standards. The app must enforce tenant authorization, load limits, and reject clients requesting unsupported modes.

## 42. When a Hard Bound Cannot Be Satisfied

Contract: “Every successful GET is at most 5 seconds stale.” Region B is isolated for two minutes while the source in A keeps accepting writes.

B has these options:

- Wait for the network to recover.
- Route to a sufficiently fresh source if reachable.
- Return timeout / unavailable.
- Expose a separate endpoint documented as **best-effort stale** if the product wants graceful UX degradation.

You cannot keep returning v10 with 200 OK in hard-bound mode once newer writes have exceeded the allowed threshold. Returning stale data and calling it bounded does not make it a guarantee.

Under partitions, strict freshness can raise latency or lower availability. Never reduce all NoSQL engines to a single system-wide AP/CP label, as different APIs and levels have different scopes.

## 43. Common Mistakes

**“Eventual consistency means data lags at most a few seconds.”** There is no default hard bound.

**“Replica lag is 0, so every GET is latest.”** Caches, read routing, and Search can still be stale.

**“Fast reads mean fresh data.”** Read latency and staleness are separate.

**“An old `updatedAt` proves the replica is lagging.”** A record may simply have gone unchanged for years.

**“A 30-second cache TTL guarantees at most 30 seconds of staleness.”** Caches can load from lagging replicas or serve stale beyond soft TTL.

**“R+W>N automatically proves linearizability.”** Conflict resolution, ordering, and implementation details matter.

**“MongoDB majority read always returns the latest write.”** Majority-committed and latest-read are distinct properties.

**“MongoDB `maxStalenessSeconds` is a hard per-HTTP-response bound.”** It has specific server-selection semantics.

**“DynamoDB GSIs support strong reads like base tables.”** GSIs sync asynchronously.

**“Strong read in one region sees all global writes.”** Check cross-region replication semantics.

**“Cassandra QUORUM is serializable for every transaction.”** Consistency levels differ from LWT/transaction semantics.

**“Read-your-writes for A ensures B sees it immediately.”** RYW is scoped per session/client.

**“Causal consistency means a globally latest snapshot.”** It preserves causal order, not instantaneous freshness.

**“Good p99 lag SLO proves a hard bounded guarantee.”** Observed statistics differ from hard guarantees.

**“A strong GET protects the checkout that follows.”** Conditional writes are still required because state can change after the GET.

**“CAS at the source prevents Search from ever being stale.”** Projections run on separate pipelines with lag and reordering.

**“If the bound isn't met, returning stale data as success is fine.”** Violates the published hard guarantee.

## 44. Practice Exercises

### Exercise A — Latency and Freshness

A follower returns a GET in 8 ms with v10, while the source already committed v12 before the request.

**Question:** Is it fresh because the GET was very fast?

**Solution guide:** No. Response latency is 8 ms, staleness is two versions; time staleness is unknown without commit timestamps.

### Exercise B — Eventual Consistency

Region B is partitioned for 15 minutes and keeps serving old reads.

**Question:** Does that alone prove eventual consistency was violated?

**Solution guide:** No; eventual consistency has no inherent time bound. Check the contract and convergence after connectivity recovers.

### Exercise C — RYW

A client PATCHes to v11, then GETs v10 in the same session.

**Question:** What if the API promised RYW?

**Solution guide:** Violates read-your-writes.

### Exercise D — Monotonic Reads

A session reads v20 and then reads v19 from another replica.

**Question:** What is the issue?

**Solution guide:** Violates monotonic reads if the API promises that guarantee.

### Exercise E — Version-Bound

Source is at v108; max allowed lag is 2 versions.

**Question:** Is v105 valid?

**Solution guide:** No; v106 or higher is required.

### Exercise F — Partition and Hard Bound

An API promises data at most 5 seconds stale, yet the read region is isolated for two minutes while the source continues updating.

**Question:** Can it keep returning stale data with success and honor the promise?

**Solution guide:** No; it must wait, reroute, error, or expose a separately documented mode.

### Exercise G — Cache TTL

Cache TTL is 30 seconds, populated from a replica lagging by 40 seconds.

**Question:** Can staleness exceed 30 seconds?

**Solution guide:** Yes. TTL measures entry age, not the age of missed source updates.

### Exercise H — MongoDB Secondary

PATCH profile succeeds on primary, while a secondary GET returns stale data.

**Question:** How can RYW be improved?

**Solution guide:** Read from an appropriate source, use causal sessions/tokens with matching read/write concerns, and handle waits/timeouts.

### Exercise I — DynamoDB GSI

`PutItem` succeeds, and an immediate GSI `Query` does not see the item.

**Question:** Did the write definitely fail?

**Solution guide:** No; the GSI may simply not have caught up yet.

### Exercise J — Cassandra Quorum

`RF=3, R=2, W=2`. An operations team concludes all concurrent writes are linearizable.

**Question:** Is that sufficient?

**Solution guide:** No; timestamp/conflict-resolution semantics, quorum implementation, and fault model still matter.

### Exercise K — Inventory

A strong GET shows 1 unit remaining; another request buys it before the current checkout writes.

**Question:** Was the strong GET enough to prevent overselling?

**Solution guide:** No; an atomic conditional decrement or transaction at the source is required.

### Exercise L — Search Index

Source has `status=INACTIVE v11`; Search still shows `ACTIVE v10`. A user clicks Book.

**Question:** Where must you verify?

**Solution guide:** At the business source of truth during commit, not just from Search hits.

### Exercise M — Timestamps

A document has `updatedAt` from last year with no subsequent writes.

**Question:** Is a read stale?

**Solution guide:** Not by default; it can still be the latest version.

### Exercise N — Probe Timeouts

Out of 1,000 probes, 950 see updates within 1 second and 50 time out. A dashboard drops the 50 timeouts and reports 100% under 1 second.

**Question:** Where is the flaw?

**Solution guide:** Dropping failed samples biases statistics and never proves a hard guarantee.

## 45. Endpoint Consistency Design Checklist

1. Identify the entity's source of truth.
2. Document the read path: primary, secondary, cache, GSI, Search, or reports.
3. State where staleness causes harm.
4. Pick the guarantee: eventual, session, RYW, monotonic, causal, bounded, or strong.
5. Specify exact scope: key, partition, region, transaction, or session.
6. If bounded, define K/T, measurement reference, conditions, and failure behavior.
7. Include version/session tokens and how they propagate across requests.
8. Document timeouts, retries, and fallbacks.
9. Use conditional writes for invariants rather than relying on prior strong reads.
10. Enforce authorization and tenant isolation.
11. Measure both read latency **and** freshness.
12. Test partitions, failovers, stale caches, and out-of-order events.
13. Monitor `sourceVersion`, lag, and violation metrics.
14. Document UX behavior for update timing and in-flight sync states.

Example contract:

~~~yaml
endpoint: GetOwnProfile
owner: CustomerService
sourceOfTruth: CustomerDocument
consistency:
  guarantee: readYourWrites
  scope: authenticatedClientSession
  token: lastSuccessfulWriteVersion
  ifUnavailable: timeoutOrError
readPath:
  preferred: sessionAwareReplica
  fallback: authoritativeSource
freshness:
  metric: perEntityVersion
  hardTimeBound: unspecified
response:
  includeVersion: true
security:
  tenantIsolation: required
  authorization: authoritative
observability:
  - readYourWritesViolations
  - monotonicReadViolations
  - replicationLag
  - freshnessWaitDuration
  - freshnessTimeouts
~~~

This YAML is an illustrative design artifact, **not a configuration applied directly by MongoDB, DynamoDB, or Cassandra**. Implement it using real database APIs, drivers, session tokens, read/write concerns, and routing.

## 46. Conclusion

**Stale reads** occur when followers, caches, Search, or read projections lag behind the source. That can be a sensible trade-off for lower latency and higher availability, provided the business genuinely tolerates it.

**Eventual consistency provides no automatic time bound.** **Bounded staleness** is meaningful only when bounds, scope, and failure behavior are documented and enforced. **Session/causal guarantees** protect client-level relationships and causal order. **Linearizability** protects real-time ordering within supported operation scopes, typically trading off latency or availability under network or node failures.

> **Fast reads are not necessarily fresh reads. Healthy replicas do not guarantee fresh caches. A pretty lag chart is not a hard guarantee. And a fresh GET never protects the write that comes next.**

Start from business invariants, write freshness contracts per API, guard write conditions at the authoritative source, measure both latency and staleness, and test under faults. That turns potential data lag into a managed engineering trade-off rather than a surprise that breaks application behavior.
