# Measuring Replication Lag and Distinguishing It From Read Freshness

In a replicated NoSQL system, the question **"How far behind is the replica?"** is not identical to **"Are users reading the latest data?"**. The two questions are related yet differ in **scope, measurement point, consistency, routing path, caching, indexing, visibility delay, and application behavior**.

A dashboard might report replication lag of just 20 ms, yet a user who just updated an order status still sees stale data for seconds because the read hits an uninvalidated cache. Conversely, a follower may lag by 2 seconds on a lightly accessed partition while reads hitting the primary/leader still observe every write committed before the read began. Furthermore, a replica whose last update timestamp was 24 hours ago **is not 24 hours behind** if zero writes occurred during those 24 hours.

This lesson belongs to the **Observability and Diagnosis** chapter of the **Database No SQL** module. We establish a conceptual and measurement framework to answer accurately:

- **Replication progress:** Up to what position in the change history has a replica received, persisted durably, or applied?
- **Replication delay:** How long does it take a committed source mutation to be received, applied, and served by a replica per contract?
- **Read freshness/staleness:** Which **version** does a read return compared to the writes it ought to see under its consistency contract and read timing?
- **End-to-end freshness:** How long does it take from source write success until the API, cache, search index, or read model actually returns the new result?
- **Confidence:** Does our measurement rule out clock skew, sampling bias, missing events, resharding, and multi-region conflicts?

> **Key principle:** Measuring replication lag measures progress on **a specific stream/authority**. Measuring read freshness verifies the **returned value/version along the actual read path** against a meaningful reference point. Never infer the latter solely from an average lag chart.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **write acknowledged**, **committed**, **replicated/received**, **durable**, **applied**, and **query-visible** per engine contract.
2. Understand replication lag measured by **time**, **offset/sequence gap**, **byte backlog**, and **operation backlog**.
3. Distinguish **replica progress** from **read-your-writes**, **monotonic reads**, **bounded staleness**, and **linearizable reads**.
4. Identify why APIs return stale data despite low replica lag due to **caches, search refresh, routing, sessions, or read models**.
5. Explain why wall-clock timestamp measurements fail under **clock skew, idle periods, timestamp origin mismatch, and granularity limits**.
6. Design **sentinel/canary writes + versioned reads** to measure write-to-visible latency.
7. Interpret metrics and limits accurately across MongoDB, Redis, Cassandra/ScyllaDB, DynamoDB Global Tables, and Elasticsearch/OpenSearch.
8. Use Java to measure `ack→visibility` with `System.nanoTime()` and **avoid marking a read fresh solely because the target shares the same timestamp**.
9. Diagnose replication backlogs, follower read staleness, failovers, network partitions, retries, and multi-region conflicts.
10. Design dashboards, SLOs, alerts, experiments, and runbooks grounded in **the read path users actually traverse**.

## 2. Running Scenario: Updating an Order and Reading It Back

An Order Service stores orders in a replicated NoSQL cluster:

~~~text
                  Write: Order O900 status=PAID, version=18
                               |
                               v
                         Primary / Leader
                               |
                +--------------+--------------+
                |                             |
                v                             v
           Replica A                     Replica B
         apply delay 30ms             apply delay 800ms
                |                             |
                +--------------+--------------+
                               |
                            Read API
                               |
                      Cache / Search model
                               |
                             Client
~~~

A client sends `POST /orders/O900/confirm`, receives a success response, and then calls `GET /orders/O900`. Sometimes the client receives `status=CREATED` even though the Order on the leader is already `PAID`.

Several possibilities exist:

1. The `GET` routed to Replica B before it applied mutation v18.
2. The `GET` reached the fresher Replica A, yet a Java cache still holds v17.
3. The `GET` queried a search index with refresh/indexing delay rather than the origin record.
4. The `GET` used a different session, losing the **causal/session context** needed for read-your-writes.
5. The `POST` API responded **before true commit** in application code, breaking the "write committed" assumption.
6. Another concurrent write or merge rule modified the record; this is not purely lag.
7. The read hit another region with conflicts/reconciliation or a different replication scope.

What needs diagnosing is **which version the user saw, where it came from, and which version the request was contracted to see**.

### 2.1. An Illustrative Timeline

~~~text
Wall-clock of conceptual source timeline:

t=0ms      Leader commits O900 v18
t=10ms     Client receives write ACK
t=30ms     Replica A receives and applies v18
t=80ms     Client GET through cache returns v17
t=150ms    Search pipeline has received the event
t=300ms    Search index refresh makes v18 searchable
t=800ms    Replica B finally applies v18
t=1500ms   Cache TTL expires, GET returns v18
~~~

In this illustrative timeline:

- Replica A apply lag: ~30 ms.
- Replica B apply lag: ~800 ms.
- Search write-to-search-visible: ~300 ms.
- API-through-cache write-to-visible: ~1,500 ms.
- **A single `replicationLag=30 ms` metric captures none of that full picture.**

Timestamps are conceptual; real write ACKs, commit points, receive/apply/durable stages, and visibility carry engine-specific semantics. Never assume "ACKed" always equals "durable on quorum" if write concern does not guarantee it.

### 2.2. Two Diagrams to Keep Separate

~~~mermaid
flowchart LR
    L["Leader log/commit"] --> X["Ship records"]
    X --> R["Replica receives"]
    R --> D["Replica durable"]
    R --> A["Replica applies"]
    A --> V["Replica query-visible"]
~~~

~~~mermaid
flowchart LR
    W["Write accepted"] --> L["Leader state"]
    L --> R["Replica selected by read policy"]
    R --> C["Application cache"]
    C --> S["Search/projection if used"]
    S --> A["API response observed by client"]
~~~

The second diagram illustrates **layers that may participate in a read path**; not every request traverses both cache and search in that exact order. For direct leader APIs, the path is much shorter.

## 3. Vocabulary: Milestones Often Conflated

| Milestone | Conceptual meaning | What cannot be inferred automatically |
| --- | --- | --- |
| **Write received** | Server received the write command | Does not prove commit |
| **Write ACK** | Client received reply per write concern/durability mode | Not automatically quorum-durable |
| **Commit point** | Mutation became committed per protocol | Not automatically applied on all replicas |
| **Replica received** | Replica received the record/change | Not necessarily applied/query-visible |
| **Replica persisted/durable** | Replica persisted durably per contract | Not necessarily applied for reads |
| **Replica applied/replayed** | Mutation applied to local state machine/data structures | Not guaranteed visible in all queries/search indexes |
| **Replica query-visible** | A specific read form can observe the state | Not guaranteed the request routed there |
| **Cache invalidated/refreshed** | Cache no longer serves the old version | Does not mean the search index refreshed |
| **Client observed** | API/client actually received a value/version | Must compare against expected consistency |

**Note:** The ordering between durable and applied **has no single universal rule** across all engines. Some write a WAL before applying; some in-memory replication designs have different durability contracts; rely on vendor-documented semantics and metrics.

### 3.1. Source, Authority, and Replica

In leader–follower systems, the "source" is usually the leader/primary at a specific term/epoch. However, peer-to-peer, quorum, multi-master, or active-active systems **lack a simple single global leader**.

When multiple writers exist, specify:

~~~text
Replication of what?
  From which region / authority / term?
  To which replica / region?
  For which partition / key?
  To what observable state?
~~~

Never cite "cluster-wide lag" without those scopes.

### 3.2. Write Concern Defines the ACK Milestone

A write ACK may mean:

- Received/buffered in server memory.
- Committed to the primary node's log.
- Acknowledged by some number of replicas.
- Persisted durably on some number of replicas.

Guarantees vary by engine and consistency mode. **Define `t_ack` before using it as an SLO start timestamp.**

### 3.3. Read Concern Defines the Observation Milestone

Reads configured as eventual, quorum, majority, causal session, linearizable, or bounded staleness carry distinct contracts:

- Reading an arbitrary follower can return stale versions.
- A "majority committed" read may demand majority-committed data without guaranteeing the **absolute latest commit at read start time**.
- A linearizable read (where supported and configured) requires strong recency matching real-time order.
- Causal consistency/session tokens can guarantee read-your-writes within documented scopes and conditions.

Hence **you cannot interpret a "stale read" without knowing the request's consistency contract**.

## 4. Three Common Measures: Time Lag, Position Lag, and Byte Lag

### 4.1. Time Lag

One usable definition when compatible timestamps exist:

\[
L_{\mathrm{apply}}(t)=
t_{\mathrm{now}}-t_{\mathrm{commit}}(P_{\mathrm{lastApplied}})
\]

Where \(P_{\mathrm{lastApplied}}\) is the newest log position applied by the replica, and the origin reports that position's commit time within **a comparable clock domain**.

**Warning:** If no writes arrive for hours, `now - lastAppliedCommitTime` climbs even though the replica is completely caught up. Calling it *lag* usually requires comparing **leader vs. replica progress**, not just the age of the last record.

Another formulation:

\[
L_{\mathrm{timestamp}} =
T_{\mathrm{leaderLatest}}-T_{\mathrm{replicaLatestApplied}}
\]

provided both timestamps share **the same source/ordering semantics**. This measures relative progress; it breaks or becomes meaningless if timestamps come from unsynchronized per-node wall clocks.

### 4.2. Position/Sequence Lag

If a partition's leader log is at offset 9,500 and the replica applied up to offset 9,350:

\[
L_{\mathrm{position}}=9500-9350=150\text{ log entries}
\]

Within an **ordered append-only stream of the same identity/epoch**, that represents 150 unapplied entries per that offset rule. It **does not by itself tell you how many milliseconds or bytes those 150 entries represent**.

### 4.3. Byte Backlog

If source log progress is 1.80 GiB and the replica has received/consumed 1.65 GiB in the same stream:

\[
B_{\mathrm{backlog}}=1.80-1.65=0.15\text{ GiB}
\]

A 150 MiB backlog may be trivial over a 10 Gbit/s link yet huge if replaying random disk writes or a slow transaction apply.

### 4.4. "Entries Behind" Differs From "Seconds Behind"

One entry might be a tiny metadata op; another might carry a 1 MiB document or trigger expensive index updates. **Never blindly divide entries by QPS** to promise time lag.

### 4.5. Receive Lag Differs From Apply Lag

~~~text
Leader offset:     10000
Replica received:   9990
Replica durable:    9820
Replica applied:    9500
~~~

In this example:

- **Ship/receive gap:** 10 entries.
- **Durable gap:** 180 entries.
- **Apply gap:** 500 entries.

Networking is nearly caught up while local apply lags, perhaps due to CPU, locks, index maintenance, or storage. This is a conceptual model; products name and order milestones differently.

## 5. Distinguishing "Data Age" From "Read Freshness"

### 5.1. An Unchanged Record Is Not Stale

A customer profile was last edited **six months ago** with no newer writes. A read today returning that same old version is **completely accurate and fresh**.

~~~text
Last write: 2026-05-01
Latest committed version today: v7
Read today returns: v7
~~~

`updatedAt` age is six months, yet **version staleness = 0**.

### 5.2. Record Age and Read Staleness Differ

| Metric | Question |
| --- | --- |
| **Record age** | How long since the record was last modified? |
| **Replica progress lag** | How many changes remain unreceived/unapplied on the replica? |
| **Read-version gap** | How many versions behind the authority is the read result? |
| **Write-to-visible delay** | How long does a committed write take to become visible on the read path? |
| **Read-your-writes violation** | Did a client write and then read without seeing its own write? |
| **Bounded staleness violation** | Is the result older than the agreed business/consistency bound? |

Never use `now - record.updatedAt` as a replication lag metric.

### 5.3. Freshness Must Be Tied to Comparison Criteria

To declare "GET O900 is stale", answer:

1. Which write **actually committed**?
2. Did that write finish **before the GET started**, before the GET ended, or concurrently?
3. Which consistency policy did the read use?
4. Which replica/cache/index served the GET?
5. What version/ETag or payload was returned?
6. Did concurrent writes/conflict resolution advance the origin version?

If a write was still in flight when a read began, returning the older state may **not violate** even a strong consistency contract under valid concurrency. You must establish operation history.

### 5.4. Read Your Writes

A client sends `PUT O900 v18` and receives an ACK meeting the contract. Within the same session/caller context, the next `GET` is expected to observe at least v18 if the system provides a **read-your-writes guarantee**.

In eventual consistency without session pinning or causal tokens, this expectation is not guaranteed. Applications can:

- Read from the leader/primary per policy.
- Pass session/causal consistency tokens and wait for replicas to catch up.
- Use conditional/linearizable reads if supported.
- Show optimistic UI / "syncing" when UX tolerates eventual visibility.

### 5.5. Monotonic Reads

A client sees Order v18 on the first `GET`, then sees v17 on the second `GET` because the load balancer routed to an older replica:

~~~text
GET #1 -> Replica A -> v18
GET #2 -> Replica B -> v17
~~~

This is a client-visible **read regression**. A system offering monotonic reads/session consistency prevents this within its guarantee scope; raw eventual reads can exhibit it.

### 5.6. Search Freshness Differs From Point-Read Freshness

A search index may have ingested event v18 without having refreshed its segment to make the document searchable. A key-based document `GET` can have different visibility semantics than a search query. Never use "follower replica caught up" to claim a search index is fresh.

### 5.7. Cache TTL Does Not Directly Equal Replica Lag

A 10-second cache TTL can keep serving v17 even after both primary and followers have applied v18. When the API serves from cache:

\[
\text{API freshness delay}
\approx\text{cache invalidation/expiry delay}
\]

In that case, replication transport is not the dominant bottleneck. Staleness can even exceed TTL under stale-while-revalidate, refresh failures, or broken invalidation.

## 6. Why a Single `replication_lag_seconds` Chart Misleads

### 6.1. Averages Hide the Slowest Replica

Suppose 5 replicas have lags:

~~~text
Replica A: 20 ms
Replica B: 30 ms
Replica C: 40 ms
Replica D: 50 ms
Replica E: 5,000 ms
~~~

Mean lag is ~1,028 ms; that figure hides **one replica lagging 5 seconds**. If the load balancer still sends 20% of reads to E, user p95/p99 degrades severely.

Analyze **max per replica/partition**, traffic-weighted exposure by read routing, and read-version observations.

### 6.2. With Zero Writes, `lastAppliedAge` Grows

~~~text
00:00 leader last write L100
00:00 replica applied L100
12:00 leader still at L100; replica still at L100
~~~

The replica is caught up, even though `now - lastAppliedWallClock = 12 hours`. The metric measures only last-event age, **not** backlog.

To measure during idle periods, emit **heartbeats/progress markers** through the matching origin stream; never assume a network heartbeat proves every key was applied.

### 6.3. Clock Skew Produces False Negative or Positive Lag

If the leader clock runs 500 ms ahead of a follower, `follower now - leader timestamp` can report negative or inflated lag. Instead:

- Compare source positions/offsets within the same stream.
- Use source-assigned timestamps sharing a single clock domain and contract.
- Measure monotonic elapsed duration inside one process for probe writes/reads.
- Track clock-sync telemetry with uncertainty bounds if cross-node timestamps must be compared.

### 6.4. Unsynchronized Metric Scrapes

A collector scraping leader progress at 12:00:01 and follower progress at 12:00:05 and subtracting them creates **phantom lag** under high write rates. Synchronize or correlate snapshots, record collection timestamps, and note measurement error.

### 6.5. Offset Gaps Across Shards Are Not Directly Comparable

~~~text
Shard A: leader offset 1000, follower 900
Shard B: leader offset 50,   follower 48
~~~

Do not sum `100 + 2` and call it a 102-entry backlog on a uniform queue when log positions and shard operations differ in size and weight. Track **per stream/shard**, then aggregate coherently and tie to read routing.

### 6.6. Replicas Caught Up Yet Reads Still Stale

Causes:

- Uninvalidated cache.
- `GET` routed to another unsynchronized region.
- Search refresh or derived projection lagging.
- Read served from a long-lived snapshot/transaction.
- Client-side local cache.
- `read concern` permitting older versions.
- Key moved across shards while routing/topology metadata lags.

**Zero reported lag does not prove every read is latest.**

### 6.7. High Replica Lag Yet Reads Still Fresh

`GET` forces primary reads with strong consistency; follower B lagging 5 seconds does not directly affect that `GET`. Still, **availability and failover risk** remain critical if Replica B is a promotion candidate or needed for quorum.

## 7. SLOs: Define Business Freshness Before Measuring

A system should separate:

**SLO A — Replication progress**

> For every read-eligible follower, 99% of the time commit-to-apply lag stays under 500 ms, excluding declared failover windows.

**SLO B — Read-your-writes**

> After `PUT Order` receives an ACK under the defined write concern, the next `GET` in the same session observes that write per request contract.

**SLO C — Search freshness**

> 99% of committed changes appear in search results within 3 seconds.

**SLO D — Analytics/read-model freshness**

> 99% of mutations in supported datasets appear in the materialized view within 60 seconds.

**SLO E — Lag during failover**

> During failover, the system marks replicas exceeding staleness thresholds ineligible for reads and routes no traffic to them until recovered.

All thresholds above are **hypothetical learning examples**, not commitments for any specific NoSQL engine.

### 7.1. Define the SLI Properly

Example:

\[
\mathrm{SLI}_{\mathrm{freshReads}} =
\frac{\text{Eligible reads meeting defined freshness contract}}
{\text{All eligible reads observed}}
\]

For read-your-writes, eligible reads must carry **recorded write ACK + session/version context** to evaluate. Do not take arbitrary `GET`s and check `updatedAt`, since many keys have no recent writes.

### 7.2. Freshness May Not Be a Number of Seconds

An application often cares more about **"did I see at least version v18?"** than "how many milliseconds late was it?". Version-bound or causal guarantees are verified via version or operation identity. One `GET` seeing v18 50 ms after ACK succeeds; another returning v17 in 5 ms violates read-your-writes despite blazing speed.

### 7.3. One SLO May Require Multiple Measurement Types

- **Replica progress lag** to catch slow followers before users notice.
- **Versioned probe reads** to measure what users actually observe.
- **Search refresh/indexing lag** to separate CDC from search.
- **Cache hit/freshness** to expose stale caches.
- **Error/timeout/retry rates** to avoid measuring only successful probes.

### 7.4. One Overly Broad Metric Cannot Represent Multiple Contracts

Never set `max_lag < 1s` and assume it proves:

~~~text
No stale reads
No lost acknowledged writes
No cross-region conflicts
No eventual search lag
No read-your-writes violations
~~~

Each has its own scope and verification method.

## 8. Designing Log-Progress Replication Lag Measurement

One leader–follower observation approach collects:

~~~text
source partition ID
source term / epoch
source commit/high-water position
replica received position
replica durable position
replica applied position
replica last query-visible position (if exposed by API)
sample timestamps and collector identity
~~~

If the replica lacks a query-visible position concept, **do not fabricate it by copying `lastApplied`**. Use higher-level read probes instead.

### 8.1. Per-Partition Collection Table

| Layer | Example position | Relative lag |
| --- | ---: | ---: |
| Leader last committed | 4,800 | 0 |
| Replica received | 4,796 | 4 entries |
| Replica persisted | 4,790 | 10 entries |
| Replica applied | 4,720 | 80 entries |
| Target search index visible | No matching position | Cannot be inferred |

Only subtract positions **belonging to the same ordered stream and generation/term**. If log truncation or failover creates a new epoch, use API metadata to reconcile rather than subtracting incompatible offsets.

### 8.2. If Replica Receive Is Close Yet Apply Lags

Possible causes:

- High replica CPU, throttling, or GC.
- Write amplification and index maintenance.
- Storage write/fsync latency.
- Long transactions or apply locks.
- Replay blocked by dependency/ordering constraints.
- One partition carrying far costlier mutations than others.

Networking is unlikely to be the bottleneck when bytes have already arrived and the apply queue is growing.

### 8.3. If Replica Receive Lags

Possible causes:

- Network congestion/packet loss between nodes or regions.
- Source log shipper throttled.
- Bandwidth, quota, or egress limits.
- Follower unable to fetch due to retries or connection churn.
- Lag so large it requires snapshot/reseed.
- Replica ineligible or currently bootstrapping/recovering.

Measure **source send rate**, follower receive rate, byte backlog, retransmits, network RTT, and replica health state.

### 8.4. If Durable Lags While Applied Is Fast

Never assume a replica is failover-safe just because reads show new state if your durability contract requires persisted/quorum ACKs. Depending on the engine, background fsync and state-machine apply may order differently; measure the **true durability milestone** and confirm promotion/ACK guarantees.

### 8.5. If the Leader Has No New Writes

In an event-driven stream, matching source and replica positions indicate log catch-up, yet **delivery latency for a brand-new write** goes untested. Use low-frequency probe writes if SLOs require continuous measurement; never assume replication is fast simply because it is idle.

### 8.6. Conditions Required for a Timestamp-Based Metric

To use:

\[
L=T_{\text{source-most-recent-commit}}-
T_{\text{replica-most-recent-applied-commit}}
\]

you need:

1. Both timestamps represent **the same logical commit timeline**.
2. Source and replica do not use incomparable clock domains.
3. Writes are recent enough; if idle, emit heartbeats.
4. One fast shard does not mask a lagging shard.
5. Metric updates or GC do not skew sampling windows.

## 9. Measuring From the Reader's View: Versioned Write-to-Visible Probes

To verify whether an API or follower returns fresh data, **create an identifiable versioned change and read it back along the exact path under test**.

### 9.1. Basic Probe Protocol

1. Pick a dedicated, PII-free test key and a specific **target route**.
2. Write a new value carrying `probeId`, `generation`, and `version` per source mutation contract.
3. Start the `ack→visible` timer only after the **write ACK** meets the defined consistency level.
4. Record `t_ack` using a **monotonic clock in the same probe process**.
5. Poll `GET` along the tested read path with sensible deadlines and poll intervals.
6. The first read returning `generation/version >= expected` with matching payload records `t_visible`.
7. Compute:

\[
L_{\mathrm{write\to visible}} =
t_{\mathrm{visible}}-t_{\mathrm{ack}}
\]

8. If the deadline expires without visibility, record a **censored observation/timeout**—never drop it from statistics.

To measure from **source commit** instead of client ACK, you need compatible source commit timestamps/positions and must account for ACK transit delay; never silently label `ack→visible` as `commit→visible`.

### 9.2. Sample Probe Data

~~~json
{
  "probeKey": "__observability/replication/probe-17",
  "generation": "run-2026-11-14-a",
  "version": 381,
  "nonce": "fixed-for-logical-write",
  "payload": "synthetic-only"
}
~~~

`nonce` and version detect stale reads; never use a client timestamp as a version **unless the consistency contract guarantees it**.

### 9.3. Which Read Path to Probe?

Reads may take different paths:

~~~text
Probe A -> direct leader primary-key read
Probe B -> direct follower primary-key read
Probe C -> regional read endpoint with normal routing
Probe D -> Java repository with application cache enabled
Probe E -> public API with CDN/edge caching
Probe F -> search/materialized view
~~~

Each probe is **a distinct SLI**. Never blend all six into one `replicationLag` histogram.

### 9.4. Why Not Use a Single Probe Key?

One key might live on a healthy partition while other partitions lag badly due to hot keys, placement, compaction, or replication conflicts.

Maintain a **controlled set of probes spread across partitions, ranges, regions, and read routes** with bounded frequency and cost. Key selection must mirror production distribution if results represent cluster-wide behavior.

### 9.5. Avoid Piling Writes Onto One Probe Key

Overwriting the same key before the previous version becomes visible can cause the probe to see v400 while waiting for v398. For "observed at least state after v398" that may be acceptable, but for **per-write exact visibility**, overlapping updates prevent v398 from ever being observed individually.

Options:

- Separate keys per sample or generation.
- Low in-flight probe concurrency.
- `>= expected` success semantics if causal progress suffices.
- Source commit event/position mapping when analyzing every mutation.

### 9.6. Poll Intervals Introduce Error

Polling every 250 ms means a write visible after 10 ms may only be detected at t=250 ms. The measurement carries **resolution/detection delay** roughly bounded by the poll interval plus scheduling/network overhead. Never claim 1 ms precision from a 250 ms poll loop.

### 9.7. Failed Reads and Timeouts

If `GET` times out 10 times before the 11th attempt sees the new version, `t_visible − t_ack` includes the read-failure window. That accurately reflects end-to-end user experience. To separate **replication progress** from **API availability**, track read error rates and latencies separately.

### 9.8. Security and Cleanup

Probe writes must:

- Never trigger billing, payments, emails, or real business workflows.
- Contain zero PII.
- Have bounded TTL/retention/cleanup.
- Never overheat a single partition.
- Use a dedicated namespace and permissions.
- Avoid distorting metrics if TTL deletion behaves like a new mutation changing versions unexpectedly.

## 10. Comparing Observed Versions Against Origin Ground Truth

In production, you cannot test every real read with synthetic probes. Another approach is **attaching origin version/ETag metadata to writes and reads** and comparing whenever context exists.

### 10.1. A Versioned Order Record

~~~json
{
  "tenantId": "tenant-a",
  "orderId": "O900",
  "status": "PAID",
  "version": 18,
  "generation": 1
}
~~~

If a client just received an ACK for version 18 and `GET` returns version 17, that is direct proof of a **read regression relative to the client's write**, **provided** versions increase monotonically under that authority and the read contract requires read-your-writes.

### 10.2. Versions Do Not Equal Wall-Clock Time

`version=18` does not tell you how long ago the update occurred. Measuring seconds-to-visible requires monotonic probe timing or a reliable clock domain.

### 10.3. Two Versions Behind Does Not Mean "One Second" Behind

`sourceVersion=100`, `readVersion=97` means **3 transitions** are missing, which could span 1 ms or 3 days. The metric:

\[
\mathrm{versionGap}=100-97=3
\]

is meaningful only if versions increment contiguously within a key scope without resets; when sources reserve or skip sequence numbers, the delta does not equal mutation count.

### 10.4. Multi-Writer and Version Resets

If two regions concurrently assign version 18, `max(version)` does not pick a clear winner. If an Order is deleted and recreated under the same key resetting version to 1, a fresh v1 read is not stale relative to an old v19 tombstone when accompanied by a new **generation/epoch**.

### 10.5. Binding Expected Version to Session Context

The application can store:

~~~text
sessionId: session-77
lastAcknowledgedWrite:
  aggregateId: tenant-a/O900
  generation: 1
  version: 18
~~~

Subsequent `GET`s in that session can use this context to:

- Route to an adequately caught-up replica if the driver supports it.
- Wait within a bounded deadline.
- Fall back to a stronger read policy.
- Or return an eventual status carrying `currentVersion=17` and a `syncing` flag.

Never use a volatile local Redis counter instead of an authoritative source version.

### 10.6. Read-Version Sampling in Production

Selected requests can log:

~~~json
{
  "requestId": "synthetic-trace-92",
  "readRoute": "follower-region-b",
  "aggregateIdHash": "stable-anonymized-hash",
  "expectedGeneration": 1,
  "expectedVersion": 18,
  "observedVersion": 17,
  "consistencyContract": "causal-session",
  "result": "VERSION_BEHIND"
}
~~~

Never put raw customer IDs, payloads, or session secrets into metrics. Stratify log sampling by region, shard, and read policy so failures are not sampled away.

## 11. Four Distinct Delays Along One Read Path

A write sent to the system eventually appears on the search endpoint:

~~~text
t0: source commit Order v18
t1: source follower applies v18
t2: CDC connector receives event v18
t3: target index writes document v18
t4: target search refresh makes v18 searchable
t5: application cache invalidates
t6: user GET/search returns v18
~~~

This yields four stages:

\[
L_{\mathrm{sourceReplica}}=t_1-t_0
\]

\[
L_{\mathrm{CDC}}=t_2-t_0
\]

\[
L_{\mathrm{indexVisible}}=t_4-t_0
\]

\[
L_{\mathrm{userObserved}}=t_6-t_0
\]

**Warning:** If `t1…t6` come from hosts with different clocks, never subtract them as if clocks were perfectly synchronized. These formulas illustrate *conceptual event time intervals*; real measurement requires monotonic probes, source-commit timestamps with clear semantics, distributed tracing with clock uncertainty, or position correlation.

### 11.1. Application Cache Can Be the Slowest Link

If the follower applies v18 in 50 ms and search sees it in 200 ms, yet the cache holds v17 for 5 seconds, user-visible staleness is dictated by the cache.

### 11.2. CDC Lag Does Not Equal Database Replication Lag

A CDC connector reads from the origin and pushes to a broker/target index. A CDC `consumer_lag=1000 offsets` measures **connector progress** on a stream, not storage-engine primary/follower replication lag.

### 11.3. Search Indexing ACK Differs From Search Visibility

Target index acknowledgment can precede query visibility depending on refresh and consistency settings. Some search engines offer real-time `GET` by ID with different visibility than search queries. Measure the **exact endpoint users call**.

### 11.4. Replicas Have Latest State While API Serves Stale Cache

To isolate:

1. Read the authoritative source version.
2. Read directly from the selected replica (bypassing app cache).
3. Read through the cached Java repository.
4. Read through the public API/CDN.
5. Compare versions under the same expected write context.

Do not run these steps far apart in time and treat them as one snapshot if the origin is still mutating; use versioned probes or histories.

### 11.5. Stale API Responses Are Not Always Bugs

An analytics endpoint promising "data delayed at most 5 minutes" satisfies its contract with a 30-second-old snapshot. Conversely, a checkout endpoint validating inventory or unique reservations may be forbidden from trusting an eventual read model even if average lag is 100 ms.

**Correctness is judged against the contract, not merely data age.**

## 12. Consistency Models and Interpreting Stale Reads

### 12.1. Eventual Consistency

If writes stop and replicas continue synchronizing, data eventually converges per system guarantees. A read from an arbitrary follower can observe older versions prior to convergence.

"Eventually" **does not imply a 500 ms bound**. If your application needs bounded freshness, you need an explicit SLO, routing policy, and measurement.

### 12.2. Strongly Consistent / Linearizable Reads

Where supported, linearizability requires reads to reflect a state consistent with the real-time order of completed operations. A read starting after a write completes cannot "look backward" past that write under the same object/authority contract.

Never label a read linearizable merely because it hits the primary; verify the exact API, read concern, write concern, failover protocol, and product guarantees.

### 12.3. Causal Consistency

Causal consistency preserves "my write happened before my read" when clients pass valid **session/causal tokens** supported by the driver and engine. It does not guarantee that every read across unrelated sessions sees the latest cluster-wide writes.

### 12.4. Monotonic Reads

A client that has observed v18 must not regress to v17 on subsequent reads within scope. If a load balancer switches followers without session tokens, eventual reads can regress.

### 12.5. Bounded Staleness

A system may bound staleness by **time \(K\)** or **versions \(N\)** within product guarantees, yet you cannot infer bounded staleness from an observed average lag metric.

To verify, check:

- Replica selection/eligibility algorithm.
- Engine-enforced version/time bounds.
- Behavior under partitions, failovers, and quorum loss.
- Exceptions when unavailable or deadlines expire.

### 12.6. Quorum Reads/Writes Do Not Always Guarantee Latest Reads

In leaderless/quorum NoSQL systems, read/write quorum intersection is a core model, yet real behavior depends on RF, timing, sloppy quorums, hinted handoff, concurrent writes, repair, conflict resolution, clock/timestamp semantics, and API options. Never treat the slogan `R + W > N` as universal proof of linearizable reads across all failure histories.

### 12.7. Read Routing May Intentionally Pick the Nearest Replica

Read-preference/geo-routing often picks a nearby replica to cut latency. That is a documented latency-vs.-freshness/consistency trade-off. Track **observedVersion and route** rather than assuming a fast follower reply means latest data.

## 13. Replication Lag During Abnormal Events

### 13.1. Replica Failover

A leader change can:

- Advance the term/epoch/log generation.
- Roll back or discard writes lacking required durability/quorum guarantees.
- Trigger reconfiguration/recovery and shift read eligibility.
- Temporarily increase catch-up lag.

**Never compute `leaderOffset - followerOffset` across incompatible epochs.** Align metrics and write ACK guarantees with failover semantics.

### 13.2. Network Partitions

A partitioned follower stops receiving/applying while lag grows with write traffic. If the app keeps routing reads there, staleness climbs. Alternatively, the system may **reject reads from isolated replicas**, turning staleness into timeouts/failovers.

Monitor both **staleness and availability/rejections**, not lag alone.

### 13.3. Source Write Bursts

Write rate 100,000/s while replica apply capacity is 70,000/s:

\[
\Delta\mathrm{backlog}/s =
100\,000-70\,000=30\,000\text{ entries/s}
\]

After 60 seconds, theoretical backlog grows by 1.8 million entries assuming steady rates and no other effects. Catch-up time after the burst ends depends on **surplus apply capacity**, not backlog divided by total apply rate while writes continue.

### 13.4. Apply Rate Bottlenecked by One Partition

A replica may have spare aggregate CPU while one partition/shard runs heavy transactions or compaction, stalling keys on that shard. Replica-wide average lag can hide severe staleness for one slice of customers.

### 13.5. Replica Seeding / Initial Sync

A new replica must snapshot/backfill before catching up on live changes. It may enter `INITIAL_SYNC`, `RECOVERING`, or equivalent and remain **ineligible** for reads. Never add it to the read pool just because its lag metric is shrinking before the engine marks it ready.

### 13.6. Disk or Apply Contention

Source shipping is healthy and the replica has received records, yet apply stalls on compaction, fsync, GC, or indexing. Inspect separate received/apply/durable positions where exposed instead of looking only at network throughput.

### 13.7. Lag Spikes After Backups, CDC, or Read Scans

A backup or analytics scan can contend with replication for network, disk, or cache. When lag rises, inspect **resource overlap** and deployment/job timelines before blaming the replication daemon.

## 14. MongoDB: Replica Set Optimes Differ From Query Freshness

A MongoDB replica set has a primary and secondaries replicating via the **oplog**. Concepts such as **last applied optime, last durable optime, majority commit point**, and timestamps appear depending on server version, topology, and metric source.

### 14.1. Inspecting Replica Set Status

In an authorized MongoDB shell session:

~~~javascript
// Example for an authorized MongoDB shell session.
const s = rs.status();
printjson(s.members.map(m => ({
  name: m.name,
  stateStr: m.stateStr,
  optime: m.optime,
  optimeDurable: m.optimeDurable,
  optimeDate: m.optimeDate,
  optimeDurableDate: m.optimeDurableDate
})));
~~~

Exact fields and representations **vary by MongoDB server/shell version**. Some environments expose `lastAppliedWallTime`, `lastDurableWallTime`, `optimes`, or equivalent metrics. Never build production monitors on unverified version schemas.

### 14.2. `rs.printSecondaryReplicationInfo()` Does Not Measure End-to-End Read Freshness

MongoDB helpers display secondary delay relative to the primary in seconds. That is a replica-set progress signal; it does not answer:

- Which read preference did the actual `GET` use?
- Did the `GET` carry a session/causal token?
- Is there an application cache or search index in front?
- Did read concern request majority or linearizable?
- Which write concern governed the write ACK?

### 14.3. Primary Optime vs. Secondary Optime

A simplified view:

~~~text
Primary latest optime:   (Timestamp, term)
Secondary applied:       older position in same history
Secondary durable:       may differ from applied
~~~

**Never subtract timestamps across incompatible terms** during rollbacks or elections; use replica-set methods and documented metrics to evaluate valid progress.

### 14.4. `readPreference=secondary` Does Not Imply Read-Your-Writes

If the driver selects a secondary, `GET` may return Order v17 while the primary committed v18 if the read contract permits it. Use causal sessions, primary reads, or stronger modes when workflows demand recency, and verify official docs on read/write concern combinations.

### 14.5. `maxStalenessSeconds` Is a Server Selection Policy, Not an Application SLO

MongoDB supports filtering secondaries by estimated staleness under eligible read preferences. Exact semantics and resolution depend on driver and topology. Never treat `maxStalenessSeconds=90` as a guarantee that "every `GET` is at most 90 seconds behind every write" or as a read-your-writes guarantee.

### 14.6. `readConcern: majority` Is Not Automatically Latest Snapshot

`majority` read concern reads majority-committed data per product contract. It is not inherently equivalent to **linearizable** or "every secondary read reflects the latest committed write" under all concurrent schedules.

### 14.7. Causal Consistency With the Java Driver

A causally consistent session carries causal context across writes and reads; specific guarantees typically require pairing compatible read and write concerns. Consult documentation for your exact MongoDB Java driver, session, and deployment. Never execute `GET` on a **separate implicit session** and expect read-your-writes.

### 14.8. Isolating MongoDB Replica Lag From App Caching

An investigation sequence:

1. Check primary/secondary optimes via supported metrics.
2. Read Order v18 directly from the primary with appropriate read concern.
3. Read the same Order from the secondary targeted by the API.
4. Read through the cached Java repository.
5. Read through the public API.

If the secondary already returns v18 while the public API returns v17, replication log lag **is not the direct cause of the stale result**.

### 14.9. Catch-Up After Failover

Check server states, terms, rollbacks, and secondary eligibility. A previously healthy secondary may enter `RECOVERING` after a rollback/resync; an absent or stale "lag=0" field must **never** justify routing reads to it.

## 15. Redis: Replication Offsets and Replica Read Freshness

Redis replication streams from primary to replicas; status can be inspected via:

~~~text
INFO replication
~~~

Fields such as `master_repl_offset`, `slave_repl_offset`/replica metadata, link status, and replica acknowledgment offsets appear depending on version and role. Consult documentation for your Redis version or compatible engine.

### 15.1. Replication Offsets Measure Stream Bytes/Positions

If the primary is at offset 2,000,000 and a replica has acknowledged 1,995,000 in the same replication stream:

\[
\mathrm{offsetGap}=5000
\]

This is a **replication stream byte/position gap per contract**, not 5,000 user commands and not 5,000 ms.

### 15.2. Replica Reads Can Be Stale

~~~text
SET order:O900 "PAID" -> primary ACK
GET order:O900 -> replica before apply -> "CREATED"
~~~

When an API reads from replicas, this is normal eventual behavior. Achieving read-your-writes requires an appropriate read path, session pinning, or protocol support in your design.

### 15.3. `WAIT` Is Not a Distributed Transaction

Redis provides `WAIT` to block until a number of replicas acknowledge replication progress. **Replica acknowledgment** does not automatically guarantee fsync durability on every replica or linearizable reads from arbitrary replicas. Verify `WAIT`, persistence, and failover guarantees for your version.

### 15.4. Distinguish Replication Delay From Eviction

If a key disappears on a replica due to eviction, expiration, or config, that is not necessarily lag. Check `INFO memory`, eviction stats, key TTLs, and read routing. Do not call it "stale" if the key was legitimately deleted or evicted from a non-authoritative store.

### 15.5. TTL and Expiration

Expiration follows specific primary/replica replication semantics. A freshness probe using short TTL keys can expire mid-test and distort version detection. Use generous TTLs for freshness canaries and track delete/expire events separately.

### 15.6. Redis Cluster

When data is sharded across hash slots, measure lag **per primary/replica pair**, not against a single endpoint. After slot migration or failover, re-evaluate stream identity and offsets. Healthy replication for slot A says nothing about slot B.

## 16. Cassandra/ScyllaDB: Replica Convergence Has No Global "Seconds Behind Leader"

Cassandra/ScyllaDB are distributed wide-column stores with **per-partition replica sets** and tunable consistency levels; they do not replicate via a single global primary oplog like a MongoDB replica set.

Consequently, "how many seconds behind the primary is the secondary?" usually **has no direct equivalent metric**.

### 16.1. Consistency Levels and Visible Values

A write at consistency `ONE` is acknowledged once one replica responds per contract. Other replicas may not have received or applied the mutation yet.

A `ONE` read may hit another replica and see an older version. With read/write quorums, safety depends on `RF`, CLs, concurrency, timestamps, and repair/conflict semantics.

### 16.2. `R + W > RF` Is Not Complete Proof in Every Scenario

Quorum intersection is a valuable model, yet it does not automatically cover:

- Concurrent conflicting writes and timestamps.
- Sloppy quorums and hinted handoff per engine/config.
- Replica failures and recoveries.
- Read repair and anti-entropy.
- Clock skew and last-write-wins conflict rules.
- In-flight writes, timeouts, and client retries.

Linearizable semantics require explicit primitives such as LWTs where appropriate—never just "low lag".

### 16.3. Hints and Repair Backlogs

Hints and repairs help an offline replica catch up. However, **hint counts and repair progress do not directly measure per-key read staleness**. No universal formula converts hints into "seconds of lag".

### 16.4. Read Repair Does Not Guarantee Instant Cluster-Wide Freshness

A read can detect divergent replicas and repair them per engine/version mechanics. It does not replace full anti-entropy; per-key freshness requires **versioned probes and matching read consistency**.

### 16.5. `nodetool netstats` and Streaming Operations

Commands like `nodetool netstats` show data streaming during bootstrap, rebuild, or repair. **Streaming progress** is an operational signal, not the freshness delay of live incoming writes on a partition.

### 16.6. Server Timestamps and Last-Write-Wins

Cassandra stores cell timestamps per engine contract. If clients supply timestamps or clocks drift, a late-arriving write can carry an unexpected timestamp relative to causal order. Versioned probes should use **meaningful domain versions/authority guards** rather than treating `writetime()` as a global commit clock.

### 16.7. Using Sentinels to Measure Observed Freshness

On a test partition/key:

1. Write v18 at a chosen CL.
2. Wait for ACK.
3. Read the same key at `ONE`, `LOCAL_QUORUM`, or your target business CL.
4. Record `observedVersion`, selected coordinator/region if exposed by the SDK, timeouts, and latency.
5. Repeat across token ranges, RF settings, and failure scenarios.

Never extrapolate from a single sentinel key to every partition.

### 16.8. LWT/CAS and Applied Mutations

For conditional operations, track **CAS success and winning version** rather than merely whether a replica replied. A CAS conflict is a business/consistency outcome, distinct from replication lag.

## 17. DynamoDB: Global Tables Replication and Intra-/Cross-Region Reads

DynamoDB is a managed NoSQL service with different semantics than self-managed leader–follower systems. Within one Region, read freshness depends on consistency options and resource type. With **Global Tables**, data replicates across Regions per supported mode and configuration.

### 17.1. Global Tables Replication Delay

AWS CloudWatch may expose a metric named **`ReplicationLatency`** for Global Tables / replication paths in supported modes. Verify:

- Whether the metric exists for your table mode and topology.
- Which source/destination Regions and dimensions it measures.
- Whether the statistic is average, sample, max, or percentiles.
- Scope, period, sample semantics, and behavior during zero-write intervals.

Never treat a single CloudWatch average as proof every item in every Region is latest.

### 17.2. Strongly Consistent Reads Have Scope

DynamoDB supports strongly consistent reads for certain intra-Region operations/resources per API contract. That **does not automatically provide strongly consistent cross-region reads** across all Global Table modes.

Different multi-region strong-consistency features carry distinct assumptions and constraints; verify **your active service mode and version** rather than transferring guarantees across modes.

### 17.3. GSI Lag and Global Table Lag Are Separate Paths

A **Global Secondary Index (GSI)** query can lag behind the base table within the same Region due to asynchronous index updates and eventual read semantics. A Global Table read in another Region incurs cross-region replication delay. **These are neither the same metric nor the same bottleneck.**

### 17.4. Global Tables and Concurrent Writers

If multiple Regions write the same item concurrently, observed values depend on the mode's conflict resolution. Concurrent writes can produce unexpected winners or merges. A read returning a different status is not always replication lag; it may reflect a **conflicting committed write**.

### 17.5. DynamoDB Streams and Event Processing

DynamoDB Streams enable event-driven pipelines. Stream consumer iterator age measures **change-record processing progress**, not base-table read freshness or cross-region Global Table replication.

### 17.6. TTL and Read Staleness

TTL deletions run asynchronously in the background; expired items may persist briefly before removal. If business rules forbid returning expired records at time `t`, the API must **filter on the business expiration field** rather than relying on physical TTL deletion. That is business freshness, not replica lag.

### 17.7. Diagnostic Matrix for a DynamoDB App

| What users observe | What to check |
| --- | --- |
| Same-Region base-table `GET` returns old value | Read consistency, write outcome, routing, cache |
| GSI query returns old value | GSI eventual indexing, key/query, projection |
| Region B `GET` differs from Region A | Global Table replication/mode/region conflict |
| Stream consumer misses a write | Stream enablement, shard progress, retention |
| App returns stale even though base read is fresh | SDK/app cache, read model |

## 18. Elasticsearch/OpenSearch: Replication Progress Differs From Search Visibility

A search engine manages shard replicas and an indexing pipeline. It can acknowledge and index a write while **search queries still miss the document** due to refresh semantics, even when shard replication/recovery metrics look green.

### 18.1. Indexing ACK, Refresh, and Query

~~~text
Index document v18 acknowledged
  -> Lucene/index buffers
  -> refresh makes searchable
  -> query sees v18
~~~

An HTTP `GET` by ID can exhibit different real-time visibility than a search query depending on engine and API.

### 18.2. Sequence Numbers and Checkpoints

Engines expose `seq_no`, local/global checkpoints, and shard replication/recovery metrics. These measure **intra-shard replication/progress** per product contract. Never treat `global checkpoint == local checkpoint` as proof search queries see the document if refresh has not occurred.

### 18.3. Refresh Interval

Refresh interval balances indexing/search visibility against background merge work. Never crank the refresh interval near zero to "improve freshness" without measuring indexing throughput, segment merges, CPU, and memory.

### 18.4. `refresh=wait_for` and API Contracts

Some search APIs let a write wait for the next refresh to guarantee search visibility within scope. That costs latency and concurrency—and still does not imply cross-region replication or external caches updated.

### 18.5. Cross-Cluster Replication

Replication lag between leader and follower indexes across clusters (when using CCR) is another layer. Separate:

- Origin index write.
- CCR fetch/apply.
- Target index refresh.
- Application search result cache.

### 18.6. Query Routing and Stale Pages

Search services may cache query results, or clients may hold pagination/search-after contexts. Even after index refresh, a query may read from an older point-in-time snapshot context. That is **read-context semantics**, not necessarily replica lag.

## 19. CDC / Read-Model Lag: Multiple Chained Queues

Another architecture:

~~~mermaid
flowchart LR
    DB["Source NoSQL commit"] --> LOG["Change stream / CDC"]
    LOG --> BROKER["Broker topic"]
    BROKER --> C["Consumer"]
    C --> TARGET["Read model"]
    TARGET --> CACHE["API cache"]
    CACHE --> USER["Client read"]
~~~

You have at least four progress signals:

1. **Source replica lag:** Origin storage replicas catching up to the commit point.
2. **CDC cursor lag:** How far the connector has read origin changes.
3. **Broker consumer lag:** How far consumers have read/committed offsets.
4. **Target apply/visible lag:** How far target state is persisted and query-visible.

### 19.1. Committed Consumer Offset Can Exceed Target Applied State

If a connector commits broker offsets **before applying to the target**, a crash can drop events permanently. Broker lag reads 0 while the target is missing records. Separate **read/received/committed offsets from last durable apply**.

### 19.2. Consumer Lag = 0 Does Not Guarantee Fresh Data

A pipeline might miss origin events due to a CDC gap or connector outage while the consumer stays caught up on **events that reached the broker**. You need end-to-end markers/sequences and reconciliation, not just broker offset deltas.

### 19.3. Time Since Last Event Differs From Replication Lag

If Order Service receives no writes for an hour, a consumer's last-processed timestamp being an hour old is not an error. Use origin progress/heartbeats/canaries accordingly.

### 19.4. Checkpoint After Target Apply

In at-least-once delivery:

~~~text
Read E18
  -> apply E18 idempotently to target
  -> verify durable success
  -> checkpoint/ack E18
~~~

Checkpointing before apply yields clean lag metrics with missing target data. Applying before checkpointing permits replay duplicates, so the target needs idempotency/version guards.

### 19.5. Tombstones and Deletes

A target may retain deleted records because delete events never arrived, retention expired, or deletes were mishandled. This is **existence/state freshness**, which cannot be measured via `updatedAt` of a deleted record since it **no longer exists at the origin**.

### 19.6. Freshness of Joined / Materialized Projections

When a view joins `Order` and `Payment`, each source has its own watermark. A view might hold Order v18 alongside Payment v5. You need a **vector of source positions/watermarks or transaction coordination** per consistency needs, not a meaningless scalar lag.

## 20. Java: Building a Versioned `write ACK → read visible` Probe

To validate a read path, build a **write/read abstraction** and measure with a monotonic clock inside the **same JVM**.

The design must separate:

- **Write ACK** returning the accepted mutation's version/identity.
- **Read** returning the version/identity actually observed on the tested read path.
- **Probe result** capturing visibility wait time, attempts, and errors.
- **Observation timeout** distinct from "measured lag equal to timeout".

### 20.1. Interfaces for Origin and Read Path

~~~java
public record ProbeValue(
    String generation,
    long version,
    String payloadHash
) {}

public interface VersionedProbeStore {
    // Contract: returns only when the configured write ACK condition is met.
    ProbeValue writeAndAwaitAck(String key, String generation);

    // Contract: reads through the exact path selected for measurement.
    // This may be a replica, region, cache, search or public API.
    ProbeValue read(String key);
}
~~~

Concrete implementations must call the target NoSQL engine's SDK/API. Not every engine returns a native `long version`; the application may maintain a controlled incrementing field per key or an origin-generated causal token.

### 20.2. Result DTO

~~~java
public record ProbeObservation(
    String probeKey,
    String targetRoute,
    long expectedVersion,
    long observedVersion,
    boolean visible,
    boolean timedOut,
    long elapsedNanosFromAck,
    int readAttempts,
    int readFailures
) {}
~~~

`timedOut` separates **censored samples** from samples finishing right at the deadline. `readFailures` supports availability tracking.

### 20.3. Illustrative Java Implementation

~~~java
import java.time.Duration;
import java.util.Objects;
import java.util.concurrent.TimeUnit;

public final class VisibilityProbe {
    private final VersionedProbeStore store;
    private final String route;

    public VisibilityProbe(VersionedProbeStore store, String route) {
        this.store = Objects.requireNonNull(store);
        this.route = Objects.requireNonNull(route);
    }

    public ProbeObservation run(
        String probeKey,
        String generation,
        Duration maxObserveTime,
        Duration pollInterval
    ) throws InterruptedException {
        if (maxObserveTime.isNegative() || pollInterval.isZero()
                || pollInterval.isNegative()) {
            throw new IllegalArgumentException("invalid durations");
        }

        // Write method must have a well-documented ACK contract.
        ProbeValue expected =
            store.writeAndAwaitAck(probeKey, generation);

        // Start timer immediately after successful write ACK.
        long startNanos = System.nanoTime();
        long budgetNanos = maxObserveTime.toNanos();
        long pollNanos = pollInterval.toNanos();
        int attempts = 0;
        int failures = 0;
        long observedVersion = -1L;

        while (true) {
            long elapsed = System.nanoTime() - startNanos;
            if (elapsed >= budgetNanos) {
                return new ProbeObservation(
                    probeKey, route, expected.version(),
                    observedVersion, false, true,
                    Math.max(0L, elapsed), attempts, failures
                );
            }

            attempts++;
            try {
                ProbeValue observed = store.read(probeKey);
                if (observed != null) {
                    observedVersion = observed.version();
                    boolean sameGeneration =
                        expected.generation().equals(
                            observed.generation()
                        );
                    boolean caughtUp =
                        sameGeneration
                        && observed.version() >= expected.version();

                    if (caughtUp) {
                        return new ProbeObservation(
                            probeKey, route, expected.version(),
                            observedVersion, true, false,
                            System.nanoTime() - startNanos,
                            attempts, failures
                        );
                    }
                }
            } catch (RuntimeException readError) {
                // Record a metric with the error class, then retry under
                // a bounded policy. Production code needs classification:
                // not every error should be retried.
                failures++;
            }

            long remaining =
                budgetNanos - (System.nanoTime() - startNanos);
            if (remaining <= 0L) {
                continue;
            }
            long sleepNanos = Math.min(pollNanos, remaining);
            TimeUnit.NANOSECONDS.sleep(sleepNanos);
        }
    }
}
~~~

### 20.4. Scope of This Example

This illustrative snippet **is not a production-ready module**, because:

- `writeAndAwaitAck` must define version source and mutation uniqueness.
- A write error may be an **unknown outcome**, never blindly assumed failed.
- `read()` could block past `remaining` if the SDK lacks a per-attempt timeout.
- A `RuntimeException` might be an auth/validation error that should not retry.
- `Duration.toNanos()` can overflow for huge durations.
- Production code needs jitter/backoff, cancellation, clean shutdown, metrics, and tracing.
- `>= expectedVersion` holds only if `generation/version` truly has **per-key monotonic semantics**.
- If the same version holds a different payload due to a bug or conflict, integrity errors must be caught via `payloadHash`.

### 20.5. Why Not Use `Instant.now()` to Measure 200 ms?

`System.nanoTime()` measures elapsed time within one process, insulated from wall-clock jumps. Never send `nanoTime()` over HTTP to a replica and subtract `replica.nanoTime - client.nanoTime`, because monotonic origins are not shared across processes.

### 20.6. Why `>= expected` Can Be Useful

Suppose the probe writes v18, and before the read, another valid writer writes v19. Reading v19 under the same generation/authority proves the read path advanced past v18 if history is linear and v19 preserves the verified effect. If v19 overwrites or reverses business state, **seeing a higher version does not guarantee seeing v18's payload**; verify invariants, payloads, or history when business effects matter.

### 20.7. Never Cause Write Conflicts With Live Data

Never unconditionally probe a live customer Order. Use dedicated synthetic keys free of PII and **isolated from side-effecting workflows**. In tenant-partitioned stores, spread probe keys cleanly across partitions rather than hammering one key hot.

## 21. Java: Instrumenting Read-Your-Writes at the API Boundary

Synthetic probes provide proactive coverage, yet you may also monitor **real requests carrying an expected version**.

### 21.1. Illustrative HTTP Contract

~~~text
PUT /orders/O900
Request:
  expectedVersion = 17
  status = PAID

Response 200:
  orderId = O900
  generation = 1
  version = 18

GET /orders/O900
Headers:
  X-Min-Order-Generation: 1
  X-Min-Order-Version: 18
~~~

These headers are **application design examples**, not HTTP standards. When a user/session requires read-your-writes, the backend must:

1. Propagate expected generation/version.
2. Read from a path able to satisfy the contract, or wait/fallback.
3. Never return v17 as a fresh success if the contract demands `>= v18`.
4. If unable to satisfy within deadline, return a clearly defined retryable/degraded status.

### 21.2. Java Helper to Compare Observed Versions

~~~java
public final class ReadFreshness {
    public enum Result {
        SATISFIED,
        STALE,
        UNCOMPARABLE,
        MISSING
    }

    public static Result compare(
        ProbeValue expected,
        ProbeValue actual
    ) {
        if (actual == null) {
            return Result.MISSING;
        }
        if (!expected.generation().equals(actual.generation())) {
            return Result.UNCOMPARABLE;
        }
        return actual.version() >= expected.version()
            ? Result.SATISFIED
            : Result.STALE;
    }
}
~~~

`UNCOMPARABLE` calls for domain policy (key recreated, source epoch changed, multi-writer conflict) rather than forcing `fresh` or `stale`. `MISSING` must distinguish uncreated records, valid deletes, cache misses, and read errors.

### 21.3. Expected Versions Must Come From a Trusted Source

Never accept arbitrary client-forged versions that force backends to spin indefinitely or bypass quotas. Session tokens/expected versions need integrity protection, scope, TTL, authorization, tenant isolation, and bounded wait budgets.

### 21.4. Stronger Reads Carry Cost

A `GET` requiring `>= v18` may need to hit the leader or quorum rather than a nearby replica, raising network RTT, CPU, and availability trade-offs. When an API serves both eventual dashboards and critical checkouts, choose **consistency per operation** rather than flipping the entire system to strongest reads blindly.

### 21.5. `write ACK` Must Tie to Outcome Identity

If a client times out after a write, it may not know whether the origin committed. Without a confirmed ACK, you cannot establish the new expected version yet. Run **idempotency key/operation lookup** before claiming reads are stale.

## 22. Collecting Histograms and Handling Unseen Samples

### 22.1. Censored Observations

If a probe hits a 2-second deadline without seeing v18:

~~~text
expectedVersion = 18
lastObservedVersion = 17
elapsed = 2,000 ms
visible = false
timedOut = true
~~~

Never record this as a successful measurement of **lag = exactly 2,000 ms**. True visibility delay exceeds 2 seconds **or reads failed to observe it**—this is a **right-censored/unknown** sample.

### 22.2. Never Drop Failed Samples From Percentiles

If 90 probes succeed under 100 ms and 10 probes time out at 5 seconds, reporting p99 across only the 90 successes looks rosy yet misrepresents user experience. Report at minimum:

- Completion/visibility rate within SLO deadline.
- Timeout/non-visible count.
- Successful visibility latency percentiles.
- Read error rate.
- Read attempt count and polling interval.

When censoring-aware percentiles are needed, use survival-analysis methods or report explicit percentile bounds rather than substituting timeouts as exact latencies.

### 22.3. p99 Requires Sufficient Samples

With 100 samples, a single outlier swings p99 wildly. Collect adequate sample counts, slice by region/shard, avoid relying on means alone, and track confidence/variability across deploys.

### 22.4. Never Average Per-Pod p99 Values

Percentiles **are not linearly additive**. One pod handles 100 requests and another 100,000; averaging their p99s is not system p99. Aggregate compatible histograms by count or raw observations per your tooling.

### 22.5. Polling Overhead Can Corrupt Metrics

Polling the same key every 1 ms across 100 probes generates artificial load that slows down the origin or replica—and then you measure your own self-inflicted slowdown. Bound frequency, concurrency, and per-tenant quotas; document poll intervals, sampled routes, and overhead.

### 22.6. Measure Write-to-First-Visible and Write-to-Stable-Visible

One read sees v18, then another read route sees v17. `firstVisibleTime=50ms` looks great while **monotonic reads fail**. Also track:

- First observation of at least version v18.
- Fraction of subsequent reads that regress.
- Time until **all eligible routes** or a target share satisfy `minVersion`.
- Max staleness observed per route.

"All replicas" can shift during cluster/partition changes; define eligible read pools explicitly.

### 22.7. Biased Read Sampling

If probes hit only the fastest replica favored by the load balancer, a lagging follower still serving occasional traffic goes unseen. To reflect user exposure, log actual selected routes or sample proportional to route weights alongside direct per-replica probes.

## 23. Separating `commit→apply` and `ACK→visible` on One Dashboard

An ideal dashboard separates:

~~~text
Panel 1: Leader/replica progress (per shard/node)
Panel 2: Received vs applied vs durable backlog (if exposed)
Panel 3: Synthetic ack-to-visible per read route
Panel 4: Real session read-your-writes violations
Panel 5: Search/CDC/consumer lag
Panel 6: Read errors/timeouts and traffic routing
Panel 7: Network/CPU/disk/compaction/GC health
~~~

### 23.1. Correct Interpretation Examples

| Replica apply lag | ACK→API visible | What to check |
| --- | --- | --- |
| 30 ms | 20 ms | API likely reading primary; no clear issue on this route |
| 30 ms | 5 s | Cache, search, another route, or misconfigured probe |
| 4 s | 30 ms | API reading leader or fresher follower; replica lag remains a risk |
| 4 s | 5 s | Replica lag likely contributing; verify route/version evidence |
| Unmeasurable | 100 ms | UX looks fine, yet replica health is blind |
| 0 entries | Version unseen | Idle writes, stale cache, wrong key/region, or broken offset metric |

### 23.2. Correlate Against the Same Origin Milestone

If Panel 1 measures leader shard A while Panel 3 probes Region B or search index C, never jump to causal claims before tracing data flow. Tag traces with:

~~~text
source identity
source region / shard / epoch
read region / replica
target index/cache identity
version / event identity
consistency mode
timestamp sample window
~~~

### 23.3. Percentiles by User Route

A low-traffic route lagging 10 seconds can still be critical for a premium tenant or payment flow. Pair traffic-weighted p99 with **per-region/per-route maxes and error budgets**.

## 24. Read-Your-Writes and Sticky Routing: Benefits and Limits

A practical strategy pins a client's reads briefly to the leader/region that accepted its write, or attaches a **session version token** so reads do not regress.

### 24.1. Sticky Routing Is Not Proof of Correctness

If a leader fails over, session state shifts, or an app cache still holds v17, sticky routing alone fails. Verify true origin state and session/consistency contracts.

### 24.2. Read Repair / Fallback

When a replica `GET` returns `version < minVersion`, the app can:

1. Wait briefly for the replica to catch up.
2. Fall back to leader/strong reads.
3. Return `still synchronizing` if unable to meet the deadline.

Each step needs **bounded waits, rate limits, and retry budgets**. If every stale `GET` falls back to the leader during an outage, the leader can collapse; enforce admission control and capacity planning.

### 24.3. Versioned Cache Invalidation

A cache entry can store:

~~~json
{
  "key": "tenant-a/O900",
  "generation": 1,
  "version": 17,
  "value": {"status": "CREATED"},
  "cachedAt": "2026-11-14T09:00:00Z"
}
~~~

When a request carries `minVersion=18`, the cache **must not treat v17 as sufficient**. Bypass or refresh from a stronger path. Out-of-order invalidation notifications also need version guards so old updates never overwrite newer cache entries.

### 24.4. TTL Is a Fallback, Not an Invariant

Short TTLs shrink stale cache windows for some workloads, yet raise origin load and never guarantee immediate read-your-writes after ACK. Even a 10-second TTL key can refresh from a stale follower or linger under stale-while-revalidate.

### 24.5. Cache Stampedes

If invalidation causes 100,000 concurrent cache misses hitting the leader, the origin can melt down. Version-aware caches need **single-flight/coalescing, admission control, and bounded fallback** aligned with domain SLOs.

### 24.6. Multi-Level Caches

A request can pass through:

~~~text
browser/service worker
  -> CDN/edge cache
  -> API response cache
  -> local Java cache
  -> distributed Redis cache
  -> DB replica
~~~

When the origin DB is already fresh, locate the **first cache layer returning stale data**. Never widen database replication bandwidth to fix a browser cache holding an old response.

## 25. Managing Clocks When Measuring Lag in Time

### 25.1. Three Clock Families

1. **Wall clocks** (e.g., Unix timestamps): can drift or jump under NTP adjustments; use in logs/audits with explicit uncertainty.
2. **Monotonic elapsed clocks** (e.g., `System.nanoTime()`): measure durations within one process; origins are not shared across hosts.
3. **Logical/source clocks** (log positions, terms, vector clocks, aggregate versions): provide ordering semantics within declared scopes; do not convert straight into seconds.

### 25.2. Client-Supplied `updatedAt` Is Not a Commit Timestamp

Client A with a clock 2 minutes fast writes a future `updatedAt`, making `now − updatedAt` negative; Client B with a slow clock makes records look ancient. An `updatedAt` not updated atomically with the business write can also misrepresent versions.

### 25.3. Understand Source Timestamp Granularity

Even server-assigned commit timestamps may have millisecond/second granularity or be logical timestamps rather than pure wall time. Never subtract two identically formatted `Timestamp` values across different partitions or epochs without confirming semantics.

### 25.4. Compare Progress Instead of Clocks Whenever Possible

When leader and follower expose valid offsets in the same log, comparing positions is far more reliable than comparing wall clocks. Still, offset lag does not tell you **seconds of staleness**; pair with throughput and visibility probes.

### 25.5. When Cross-Host Timestamps Are Unavoidable

Record:

~~~text
sourceTimestamp
sourceClockDomain
collectorTimestamp
collectorClockOffsetEstimate
clockUncertainty
sampleTime
~~~

If uncertainty is 30 ms while reported lag is 5 ms, the measurement lacks resolution to claim 5 ms. Factor uncertainty into SLOs or switch to monotonic end-to-end probes.

### 25.6. Heartbeat Measurement

A heartbeat **written/committed through the same ordered replication channel** estimates delay during idle business periods. Still:

- Transport-level heartbeat arrival does not prove query visibility if apply paths differ.
- A heartbeat on shard A proves nothing about shard B.
- Heartbeat interval and scheduling limit measurement resolution.
- If heartbeats use a special cache/route, they do not represent user read paths.

## 26. Backpressure and Load: Lag Can Self-Amplify

If the origin writes 10,000 mutations/s while a replica applies 8,000/s:

\[
\Delta B=10\,000-8\,000=2\,000\text{ entries/s}
\]

After 15 minutes, idealized backlog reaches:

\[
2\,000\times900=1\,800\,000\text{ entries}
\]

If origin traffic later drops to 6,000/s while the replica still applies 8,000/s, **surplus catch-up capacity** is 2,000 entries/s:

\[
T_{\mathrm{catchup}}
=\frac{1\,800\,000}{8\,000-6\,000}
=900\text{ s}=15\text{ minutes}
\]

This simple queue model assumes uniform entry cost, no TTL/compaction changes, and steady apply capacity. In practice, networking, compaction, per-partition ordering, and large transactions can slow catch-up further.

### 26.1. Throttle Writes or Scale Replicas?

Options:

- Throttle batch writes/bulk imports while followers catch up.
- Add apply capacity if CPU/disk is bottlenecked.
- Reduce index/write amplification.
- Fix hot partition distribution.
- Isolate analytics, cache, and search workloads.
- Shift read traffic away from lagging replicas.

Do not just raise `replication network threads` if receive has caught up and the apply queue is the bottleneck.

### 26.2. Read Retries Can Worsen Lag

If every stale `GET` retries immediately 10 times, an overloaded replica serves 10× extra reads, stealing CPU/disk from replication apply. Use bounded retries, fallback, session eligibility, and backoff.

### 26.3. Replica Lag vs. Failover RPO

Progress lag does not automatically translate into **acknowledged writes at risk of loss** on failover. RPO/durability depends on quorum ACKs, commit points, promotion rules, and failure modes. ACKs issued before durable replication carry very different risk than majority/quorum durable ACKs.

### 26.4. Replica Lag vs. Availability

Pulling too many stale replicas out of read eligibility concentrates load on the remaining replicas, driving up read latency and errors even as freshness holds. Observe this **consistency, availability, and latency** trade-off rather than forcing every metric to zero simultaneously.

## 27. Dashboards for Replication and Freshness

A solid dashboard separates **source–replica health** from **end-user read behavior**.

### 27.1. Source Layer

| Conceptual metric | Scope | Purpose |
| --- | --- | --- |
| `source_committed_position` | Source/shard/epoch | Authority progress |
| `replica_received_position` | Replica/shard/epoch | Records received |
| `replica_durable_position` | Replica/shard/epoch | Durability progress if exposed |
| `replica_applied_position` | Replica/shard/epoch | Apply progress |
| `replica_apply_backlog_entries` | Replica/shard | Queued entries |
| `replica_receive_backlog_bytes` | Replica/shard | Network/log shipping backlog |
| `replica_apply_rate` | Replica/shard | Apply throughput |
| `replica_recovery_state` | Replica/node | Healthy, recovering, resync... |
| `replication_transport_errors_total` | Replica/source path | Network/auth/stream errors |
| `replication_term_changes_total` | Source/partition | Elections/epoch changes |

Metric names are **conceptual design patterns**, not universal vendor names. Map them to exact product metrics and semantics.

### 27.2. Read-Route Layer

| Metric | Purpose |
| --- | --- |
| `read_requests_total` | Request volume by route/consistency |
| `read_versions_observed` | Version/generation distribution under expected context |
| `read_your_writes_violations_total` | Session reads missing expected version |
| `read_regressions_total` | Subsequent client read seeing older version |
| `read_freshness_probe_attempts_total` | Probe attempts |
| `read_freshness_probe_visible_total` | Probe successes within deadline |
| `read_freshness_probe_timeout_total` | Not visible before deadline |
| `read_freshness_probe_duration_seconds` | Histogram of ACK→visible on completion |
| `read_freshness_probe_read_errors_total` | Errors during polling |
| `read_freshness_stale_by_route_total` | Stale counts by primary/follower/region/cache |
| `read_route_fallback_total` | Reads falling back to stronger source |
| `read_route_ineligible_replicas` | Replicas excluded for health/staleness |

Never put specific version numbers or Order IDs into high-cardinality time-series metric labels.

### 27.3. Cache / Search / CDC Layer

| Metric | Why needed |
| --- | --- |
| `cache_stale_reads_total` | Cache returned version below `minVersion` |
| `cache_invalidation_lag` | Mutation/invalidation signal to cache update |
| `cdc_source_read_position` | How far CDC has read origin |
| `cdc_target_applied_position` | How far target has durably applied |
| `broker_consumer_lag` | Consumer offset gap behind broker |
| `search_index_visible_lag` | When search queries observe the mutation |
| `target_version_regressions_total` | Target applied an older version |
| `target_tombstone_resurrections_total` | Deleted record resurrected |

### 27.4. Resource Layer

- Leader/follower per-core CPU and cgroup throttling.
- Network RTT, retransmissions, bandwidth/egress.
- Disk read/write latency, WAL/fsync, IOPS, compaction.
- JVM heap/GC for JVM engines or services.
- Hot shard/partition write distribution.
- Read traffic hitting lagging replicas.
- Running snapshot/backup/repair/rebalance jobs.

Without CPU, network, and disk telemetry, distinguishing **slow receive** from **slow apply** during a lag spike is guesswork.

## 28. Multi-Layer Investigation Table

Suppose Order v18 committed while users read v17 for 2 seconds:

| Layer | Measurable evidence | Interpretation if fresh vs. stale |
| --- | --- | --- |
| Primary/source | Direct authoritative read v18 | Write exists at authority |
| Follower A | Direct read v18 | A is not causing this stale result |
| Follower B | Direct read v17 | B is behind or not yet query-visible |
| CDC cursor | Processed source E18 | CDC read the event |
| Read model target | Stored v18 | Target storage has the new version |
| Search query | Returns v17 | Refresh, query cache, or routing delay |
| API cache | Entry version 17 | API is serving stale cache |
| Public API | Returns v17 | Client actually sees stale data |

**Do not inspect layers at different times while ignoring concurrent writes**: a record might advance to v19 mid-investigation. Use trace/version/causal context to pinpoint stale values and their source, not just query timestamps.

### 28.1. Signature of True Replication Lag

~~~text
Primary v18
Follower direct read v17
Follower applied position behind commit of v18
Read API routed to that follower
~~~

Stronger evidence than a lone lag chart. Check whether the read policy permits staleness or breached its SLO.

### 28.2. Signature of Stale Cache

~~~text
Primary v18
Follower direct read v18
API cache entry v17
Public API returns v17
~~~

Adding replication bandwidth will not fix caching; inspect invalidation, TTL, refresh, and version checks.

### 28.3. Signature of Search Refresh Delay

~~~text
Source v18
CDC delivered E18
Target write ACK v18
Search query still returns v17
Search refresh later exposes v18
~~~

This is indexing/search visibility delay, not origin replica lag.

### 28.4. Signature of Insufficient Evidence

~~~text
GET returns old looking timestamp
No expected version, no source commit ID,
no read route, no consistency mode.
~~~

You cannot conclude a stale read solely from an old `updatedAt`. Add provenance and version telemetry first.

## 29. Investigation Runbook: User Just Wrote Yet Reads Stale Data

### Step 1 — Verify Write Outcome

Collect:

~~~text
logicalOperationId
write request start/end
write ACK status
source cluster/region
write concern/consistency
committed aggregate version
transaction/commit position if available
~~~

If the write timed out with unclear commit, **query the origin/idempotency ledger**. Never start chasing "replica lag" before confirming the write committed.

### Step 2 — Identify the Read Contract

Is `GET` eventual, causal, bounded-stale, or linearizable? Was a session token or `minVersion` supplied? Under eventual reads, stale data may be protocol-legal while still breaching a **business freshness SLO**.

### Step 3 — Trace the Actual Read Path

Trace:

~~~text
client -> CDN? -> API cache? -> repository?
    -> primary or follower?
    -> which region/shard?
    -> search/read model?
~~~

Never inspect follower metrics in Region A if the request actually hit Region B.

### Step 4 — Compare Versions Layer by Layer

Read the origin authority, targeted replica, cache/index, and API for one expected version; record timestamps and requests under the same trace/correlation ID.

### Step 5 — Measure Progress Backlogs

- Leader/origin commit position.
- Follower receive/durable/applied positions.
- CDC/broker/target positions.
- Stream epoch/term and replica state.
- Competing scan/repair/compaction/backfill workloads.

### Step 6 — Locate Resource Saturation

- Network loss/RTT/egress limits between source and replica?
- Replica apply CPU/GC/fsync?
- Hot partition?
- Replica initial sync/reshard?
- Target search refresh?
- Cache invalidation backlog?

### Step 7 — Mitigate Under Control

- Remove lagging followers from the **read-eligible pool** if policy permits.
- Fall back to stronger reads on critical endpoints with bounded deadlines.
- Throttle background scans/bulk writes choking apply.
- Dampen retry storms.
- Fix cache invalidation or add version-aware reads.
- Scale resources where bottleneck and contract allow.

Never lower write concern/quorum just to speed replication at the cost of durability/consistency guarantees.

### Step 8 — Prove Recovery

Do not stop at `lagSeconds=0`. Verify:

- Replica applied position caught up to origin.
- Versioned probes across read routes meet SLOs.
- Cache/index/search visible versions are current.
- Zero read regressions.
- Error/timeout rates returned to baseline.
- Failover/replica eligibility safely restored.

### Step 9 — Postmortem

Document root cause, affected keys/regions, duration, impacted users, data loss vs. delay, consistency trade-offs, why alerts missed early detection, and long-term fixes.

## 30. Decision Tree for Stale Results

~~~mermaid
flowchart TD
    A["Client read sees unexpected old value"] --> B{"Write outcome known committed?"}
    B -->|No| Q["Resolve unknown outcome / operation ID"]
    B -->|Yes| C{"Read contract requires newer version?"}
    C -->|No| D["Eventual lag within or beyond freshness SLO?"]
    C -->|Yes| E{"Direct authoritative read has expected version?"}
    E -->|No| F["Conflict, wrong key, authority or write assumption"]
    E -->|Yes| G{"Direct selected replica has expected version?"}
    G -->|No| H["Replica progress/consistency/routing issue"]
    G -->|Yes| I{"Cache or search path returns older version?"}
    I -->|Yes| J["Invalidation/index refresh/derived model lag"]
    I -->|No| K["App mapping/session/context/observability issue"]
~~~

This tree guides **the next diagnostic check**, not an automated root-cause proof. For instance, an active-active conflict can prevent the "authoritative" state from reducing to a single scalar version.

## 31. Case Study A — MongoDB Follower Lagging Yet User Reads Stay Fresh

**Context:** A replica set has primary `P` and secondaries `S1`, `S2`. `S2` lags ~6 seconds after storage maintenance.

~~~text
P:  latest committed Order v100
S1: applied Order v100
S2: applied Order v97

Critical GET routes: primary only
Analytics GET routes: secondary allowed
~~~

### 31.1. Symptoms

- Critical `GET`s always return v100.
- Analytics `GET`s occasionally return v97.
- Dashboard shows cluster-wide max lag of 6 seconds.

### 31.2. Diagnosis

Max replication lag shows `S2` is behind, yet **critical reads are not stale**. Analytics staleness depends on its read contract. Verify with route IDs and session version telemetry.

### 31.3. Action

If `S2` breaches the analytics freshness SLO, pull it from the eligible analytics read pool via supported controls while monitoring recovery, failover safety, and read capacity on `S1`/`P`.

### 31.4. Lesson

Replication lag governs **risk and routes hitting lagging replicas**—it is not a single metric substituting for all user-facing read freshness.

## 32. Case Study B — Near-Zero Replication Lag, Cache Still Serves Stale Data

~~~text
Write O900 v18 committed:       10:00:00
All storage replicas applied:   10:00:00.030
Distributed cache retains v17: until 10:00:10
GET through API at 10:00:03:   returns v17
~~~

### 32.1. Common Mistake

The team widens database replica bandwidth or adds a secondary. Stale reads persist because the DB was not the bottleneck.

### 32.2. Verification

Direct versioned reads on the replica return v18; cache diagnostics show entry v17 and delayed invalidation events. API traces point to cache hits.

### 32.3. Fix

Version-aware caching, a checkpointed/retried invalidation pipeline, fallback when `minVersion` exceeds cached version, bounded TTLs, and coalescing to prevent stampedes.

### 32.4. What to Measure

Not just `cache invalidated`; measure **ACK→API visible p95/p99** and read-your-writes violations post-fix.

## 33. Case Study C — Cassandra `ONE` Reads Observe Different Versions

**Context:** `RF=3`, writes use one consistency level and reads can hit different replicas.

~~~text
Logical write: Order O500 version 11
Replica A: v11
Replica B: v10
Replica C: v10
~~~

If the write only satisfied A at its chosen CL, `ONE` reads hitting B or C legally observe v10 per protocol.

### 33.1. Why "lag=0 on Node A" Fails to Explain User Reads

User reads may route to B, and there is no global primary log lag scalar. Observe **per-key results and consistency levels**.

### 33.2. Experiment

Write a synthetic key with a version, read repeatedly under controlled CL/region/coordinator routes, and measure stale/version-gap ratios, errors, and convergence time. Never generalize from one sentinel key to all partitions.

### 33.3. Action

Select CLs and read policies matching business needs while addressing replica health, repairs, hints, and timeouts. Raising CL trades latency and availability—evaluate before changing.

## 34. Case Study D — DynamoDB Global Table Region B Lagging

~~~text
Region A write Order v18 receives ACK.
Region A direct read sees v18.
Region B reads initially see v17.
Eventually Region B sees v18.
~~~

### 34.1. Three Hypotheses

1. Cross-region replication is delayed.
2. Region B reads hit a GSI or cache with extra delay.
3. A concurrent Region B writer created another conflict/winner.

### 34.2. Measure Properly

Compare versions and regions, Global Table replication metrics for your mode, direct base-table reads, GSI queries, and cache/API routes. Never treat mean CloudWatch lag as version-exact proof.

### 34.3. SLO

If checkout requires cross-region read-your-writes and the mode does not promise it, design session routing or a supported strong-consistency feature, or avoid critical decisions from eventual Region B reads.

## 35. Case Study E — Search Index Acknowledged Yet Not Query-Visible

~~~text
t=0ms    Source Order v18 committed
t=80ms   CDC consumer applied indexing request
t=90ms   Search index write ACK
t=850ms  Search refresh exposes v18
t=900ms  Client search query returns v18
~~~

**Origin follower replication** may lag just 15 ms; **search freshness** is ~900 ms on this path. With a 500 ms search SLO, investigate index refresh and indexing load rather than follower replication.

A `GET` by ID may expose v18 earlier than a search query per engine/API semantics; test the exact read type.

## 36. Case Study F — Zero Writes Yet "Lag" Chart Climbs Steadily

~~~text
12:00   Source latest commit at position P100
12:00   Follower applied P100
18:00   No newer writes; both still at P100
Dashboard: now - lastAppliedWallTime = 6 hours
~~~

Calling those 6 hours "replication lag" misdefines the metric for idle periods. **Both progress positions are equal.**

Emit periodic committed heartbeats on the same origin stream to verify liveness when idle, with bounded quotas and cleanup; never infer lag solely from last-event age.

## 37. Case Study G — Read Version Regression After Failover

~~~text
GET #1 from healthy replica A: version 42
Failover/re-routing occurs
GET #2 from recovering route B: version 40
~~~

If the contract promises monotonic reads, investigate:

- Was the session causal token dropped?
- Replica eligibility and term metadata?
- Stale local cache?
- Rollbacks or conflicting writes in origin history?
- Do versions share the same generation/authority?

If `GET`s hit eventual replicas without session/monotonic guarantees, this behavior may be protocol-allowed yet still require UX/SLO fixes.

## 38. Case Study H — Low Receive Backlog, High Apply Backlog

~~~text
Source committed:       position 50,000
Replica received:       position 49,995
Replica durable:        position 49,980
Replica applied:        position 45,000
Replica CPU:            heavily throttled
Replica disk queue:     increasing
~~~

The bottleneck is **not primarily network shipping**; the replica received nearly everything yet applies slowly. Inspect CPU quotas, disk fsync/compaction, expensive indexes, or a long transaction. Adding network bandwidth will not clear an apply backlog.

## 39. Case Study I — Broker Consumer Lag = 0 Yet Target Missing Records

~~~text
Source committed E100.
CDC failed to ship E100 due to expired token.
Broker topic has E1..E99.
Consumer processed E99, lag=0.
Target lacks E100.
~~~

This is a **CDC gap**. Broker metrics cannot see E100 because it never entered the topic. Use end-to-end checkpoints/origin high-water comparisons, gap detection, reconciliation, or rebootstrapping; never declare the target fresh from broker lag = 0.

## 40. Case Study J — Great p99 While Most Probes Time Out

~~~text
100 total synthetic writes.
80 were visible in <=80ms.
20 not visible within 5 seconds.

Dashboard reports: p99(successful only)=80ms.
~~~

This dashboard hides 20% failures/unknowns. Report accurately:

- `visibleWithin5s = 80%`.
- `nonVisibleAt5s = 20%`.
- `successfulLatency p99 <=80ms` across the 80 successful samples.
- Read errors and poll counts.

Never record 5 seconds as the exact latency of the 20 unseen samples; you only know they exceeded the deadline or failed observation.

## 41. Controlled Experiments: Separating Replication Lag From Read Freshness

The following experiments are strictly for **test/staging or authorized canary environments**. Never cut production networks, drop replicas, alter write concerns, or generate heavy live load solely to validate a metric.

### 41.1. Dataset and Measurement Setup

~~~yaml
experiment: "replication-vs-read-freshness"
source:
  name: "orders-primary"
  region: "region-a"
probe:
  namespace: "__monitoring/replication"
  keysAcrossPartitions: 30
  writeAckMode: "documented-per-engine"
  versionField: "version"
  generationField: "generation"
readPaths:
  - "direct-source"
  - "direct-follower-region-a"
  - "direct-follower-region-b"
  - "application-cache"
  - "public-order-api"
  - "search-index"
limits:
  maxConcurrentProbes: 5
  pollIntervalMillis: 100
  visibilityDeadlineSeconds: 5
~~~

This is a **metadata template**, not a runnable config file for a specific SDK. For NoSQL engines without leader/follower roles, replace `direct-follower` with the product's actual read routes and consistency options.

### 41.2. Healthy Baseline

1. Write synthetic versions to keys spread across multiple partitions.
2. Wait for ACK per chosen contract.
3. Read across each path and record time to first visibility.
4. Collect leader/follower progress metrics using the same origin IDs.
5. Record read success/error rates.
6. Repeat for adequate sample counts across load windows.

Present results **per route and per partition**, not just means:

| Read route | p50 ACK→visible | p95 | p99 | Visible within 5 s |
| --- | ---: | ---: | ---: | ---: |
| Source direct | 15 ms | 25 ms | 60 ms | 100% |
| Local follower | 40 ms | 120 ms | 350 ms | 99.9% |
| Remote follower | 150 ms | 700 ms | 2,000 ms | 99% |
| App cache | 900 ms | 3,000 ms | 4,800 ms | 97% |
| Search API | 300 ms | 1,000 ms | 2,500 ms | 99.5% |

These are **hypothetical numbers** to illustrate reporting, not benchmarks of any product.

### 41.3. Experiment A — Deliberately Slow Follower Receive

In an authorized lab, inject network delay or bandwidth caps on the leader→follower link (without impacting client→API):

- Monitor receive position/byte backlog.
- Compare applied progress.
- Probe direct follower and direct leader.
- Ensure read routing does not silently fall back and mask the test.

**Expected:** Follower lag and ACK→follower visibility rise; ACK→leader direct visibility stays near baseline while the authority remains healthy.

### 41.4. Experiment B — Follower Receives Fast Yet Applies Slowly

Simulate CPU quota or disk contention on the follower in staging:

- Received position stays close to leader.
- Applied position falls behind.
- Direct follower probes slow down.
- Disk/CPU/compaction telemetry highlights the apply bottleneck.

**Expected:** Widening network bandwidth does not fix apply lag in this test.

### 41.5. Experiment C — Slow Cache TTL / Invalidation

Leave replication untouched. Configure test cache to retain v17 for a bounded window:

- Direct follower already returns v18.
- API cache returns v17.
- Public API returns v17.
- Direct DB probes remain fast.

**Expected:** Storage lag stays low while user-visible freshness delay matches cache behavior.

### 41.6. Experiment D — Delayed Search Index Refresh

Let CDC/indexing ACK normally while delaying search visibility in the test environment:

- Origin and follower hold v18.
- Target index acknowledged v18.
- Search query sees only v17.
- After refresh, search sees v18.

**Expected:** Origin replication lag shows no meaningful change.

### 41.7. Experiment E — Zero Business Writes

Pause synthetic writes in the lab (without blocking unrelated workloads if shared):

- Leader and replica positions stay stationary.
- `timeSinceLastApplied` rises.
- Zero backlog exists.

**Expected:** Monitoring does not claim growing follower lag merely from inactivity. Dedicated committed heartbeats can measure liveness if enabled.

### 41.8. Experiment F — Cross-Region Route Switch

After ACK in Region A, send a synthetic `GET` to Region B:

- Record region and origin version.
- Compare against same-region `GET`.
- Inspect cross-region replication metrics.
- Confirm no concurrent writer conflicts occurred.

**Expected:** Differences between global table replication and same-region reads/caches become quantifiable.

### 41.9. Experiment G — Clock Skew

Skew wall clocks in a simulator or inject skew **at the metrics-collection layer only**, never breaking production NTP:

- `now - updatedAt` turns negative or inflated.
- Monotonic ACK→visible inside one probe process stays accurate.
- Position-based progress stays immune to client clock skew.

**Expected:** Monitoring flags clock uncertainty or avoids relying on skewed timestamps for freshness.

### 41.10. Experiment H — Failover and Term Changes

In the lab:

1. Record origin position/term.
2. Trigger failover using the engine's tooling.
3. Observe replica eligibility and the new term.
4. Read the same synthetic key with session/version token.
5. Verify monitors do not subtract offsets across epochs wrongly.

**Expected:** Under a post-failover read-your-writes contract, the app must not regress; under eventual consistency, measure convergence/errors and document bounds clearly.

### 41.11. Experiment I — CDC Retention Gap

Pause a connector longer than retention in test:

~~~text
Source commits E100.
Connector cannot resume before E100.
Broker remains caught up with all it received.
Target misses E100.
~~~

**Expected:** An end-to-end origin→target gap alarm fires rather than showing green on broker lag = 0.

### 41.12. Experiment J — Read Regression Across Replicas

1. Client reads version 18 from healthy Replica A.
2. Route shifts to lagging Replica B.
3. Read again with and without `minVersion` session context.
4. Record observed versions.

**Expected:** Under a monotonic-read session contract, the system waits, falls back, or rejects rather than returning v17; under eventual reads, regression rates are measured against the business SLO.

### 41.13. Experiment K — Probe Timeout Despite Source Persistence

Allow write ACK to succeed, then inject delay on the read endpoint:

- Probe hits deadline.
- Origin/follower positions may already have caught up.
- `visible=false`, `timedOut=true`.

**Expected:** Reports separate *unobserved due to read failure* from *confirmed stale version*, avoiding treating the timeout as exact replica apply lag.

### 41.14. Experiment L — Overlapping Writes to One Key

Write v18 and then v19 faster than the poll interval; the first `GET` already sees v19:

- If measuring progress `>= v18`, it passes.
- If exact v18 visibility is required, there is no proof v18 was ever read individually.
- If v19 alters business semantics, verify effects and event history.

**Expected:** Probe design explicitly states whether `>= expected` is valid.

## 42. Using Trace/Operation Histories to Prove Read Anomalies

A bug report should contain a **versioned operation history**:

~~~text
Client session S:
  op-1: write Order O900 version 18
        ACK received at local monotonic t=1000ms
        write concern = documented mode

  op-2: read Order O900, started t=1010ms
        observed version 17
        route = follower B, region A
        read concern = eventual
        ended t=1030ms

  op-3: read Order O900, started t=1400ms
        observed version 18
        route = follower A, region A
        ended t=1418ms
~~~

This history demonstrates **read-your-writes was not satisfied** if expected by the business contract, or **valid behavior of an eventual read policy** if causal consistency was never promised.

### 42.1. Reads Can Overlap Writes

If `GET` starts before `PUT` is acknowledged/committed, reading v17 can still satisfy linearizability when the two operations overlap. Do not label every v17 read a violation; analyze **real-time precedence**.

### 42.2. API Write ACK Is Not Always DB Commit ACK

An API may return `202 Accepted` before an async worker writes to the DB. A `GET` seeing v17 right after `202` reflects eventual workflow timing, not slow replicas.

To separate them, record:

~~~text
HTTP accepted (202)
DB mutation committed
Replica applied
API read visible
~~~

Never treat HTTP `2xx` alone as proof of DB commit.

### 42.3. Cache Hits Need Provenance

Traces should record:

~~~text
cacheLayer=local-caffeine
cacheHit=true
cacheEntryVersion=17
cacheEntryAgeMs=4500
minRequiredVersion=18
~~~

Keep version/timing metadata anonymized; never put full order payloads in traces.

### 42.4. Write Conflicts Are Not Stale Reads

If Order v18 `PAID` is updated by another valid request to v19 `CANCELLED`, a `GET` seeing v19 is not stale relative to v18. Checking only `status != PAID` and screaming "stale read" is wrong. Use version/generation and business event history.

### 42.5. Delete Semantics

If the origin committed `DELETE` v20, `GET` returning `404` is fresh; `GET` returning document v19 is stale. A probe checking only for existing records breaks on deletes; use **tombstone/delete version markers** or guarded non-existence checks.

## 43. Reading the Latest Can Cost More Than Reading the Nearest

Real trade-offs span availability, latency, and consistency:

| Read type | Benefit | Cost/risk |
| --- | --- | --- |
| Nearby eventual follower | Low latency, load spread | May be stale |
| Leader/primary read | Close to authority | Loads leader; still depends on read concern |
| Quorum/majority read | Guarantees per quorum/commit contract | Extra fan-out/latency; not always linearizable |
| Causal/session read | Protects session's prior writes in scope | Must pass tokens; waits or falls back |
| Linearizable read | Strong recency per contract | Can be costly/slow/unavailable on partitions |
| Cache read | Very fast, offloads DB | Requires invalidation, versioning, TTL |
| Search/materialized view | Flexible queries, fast read patterns | Indexing/CDC/refresh lag |

### 43.1. Consistency by Business Need

- **Inventory reservation:** Usually demands conditional/atomic origin truth, never eventual search/cache decisions.
- **Order status right after checkout:** Read-your-writes/session context keeps UX coherent.
- **Public product catalog:** Can tolerate declared bounded staleness.
- **Analytics dashboards:** Can display a `dataAsOf` watermark.
- **Audit/ledgers:** Require integrity, event history, and authority rather than inferring from average lag.

### 43.2. Value of `dataAsOf`

A projection read API can return:

~~~json
{
  "orders": [{"orderId": "O900", "status": "PAID"}],
  "dataAsOf": "2026-11-14T08:00:00Z",
  "sourceWatermark": "opaque-source-position"
}
~~~

`dataAsOf` is meaningful only when backed by a **contracted watermark for that dataset, partition, or transaction scope**. Never stamp `serverNow` into `dataAsOf` and imply real-time freshness.

### 43.3. Multi-Source Datasets Need Vector Watermarks

~~~json
{
  "projection": "order-finance",
  "sourceProgress": {
    "orders": "opaque-orders-position",
    "payments": "opaque-payments-position"
  }
}
~~~

Without a global consistent cut, a single scalar `dataAsOf` misleads users. Report per-source freshness or explicit coordination rules.

### 43.4. Graceful Degradation

When origin lag breaches SLO:

- Let non-critical read-only dashboards continue with a "syncing" badge and real watermark.
- Let critical endpoints fall back to leader/strong reads or return a clear error rather than disallowed stale data.
- Shed load to protect the origin.
- Never blindly force strongest consistency across every endpoint and trigger a cascading outage.

## 44. Common Observability Mistakes

| Mistake | Why it is wrong | How to fix |
| --- | --- | --- |
| `now - updatedAt` as replication lag | Unchanged records stay fresh | Versions/origin positions and probes |
| `now - lastAppliedTime` when idle | Age grows with zero writes | Compare source/replica positions, heartbeats |
| Cluster-wide average lag | Hides a badly lagging replica/shard | Max/per-route lag and exposure |
| Origin lag=0 implies API is fresh | Cache/search/routing may still lag | ACK→API visible probes |
| Broker consumer lag=0 implies target fresh | CDC gaps or unpersisted target applies | Source-to-target watermarks/reconciliation |
| Subtracting offsets across partitions | No total order across streams | Per-stream checkpoints |
| Using client timestamp as commit clock | Clock skew/non-atomic updates | Origin version/commit metadata |
| Dropping timeouts from histograms | Biases freshness SLI | Visible rate + censored samples |
| Probing only one healthy key | Misses hot/lagging partitions | Stratified probes |
| Probing once and calling it a distribution | Zero p99 confidence | Adequate samples and windows |
| `GET` before write ACK labeled a violation | Operations overlapped | Operation history/precedence |
| HTTP 202 treated as DB commit | 202 may only mean accepted | Track commit event/ACK |
| Majority read treated as linearizable | Different guarantees | Read the consistency contract |
| Secondary `maxStaleness` treated as SLA | Server selection ≠ user freshness | Probes + consistency checks |
| Retrying write timeout then measuring stale | Write had unknown outcome | Idempotency/outcome lookup |
| Higher version always includes earlier effect | Overwrites/conflicts happen | Check domain invariants/history |
| GSI freshness equated with Global Table replication | Separate pipelines | Measure base/GSI/region separately |
| Search index ACK treated as searchable | Refresh may lag | Search query visibility probes |
| Slow TTL deletion called replication lag | TTL runs asynchronously | Business expiration filters + metrics |
| Reading stale follower then adding bandwidth | Bottleneck may be cache or apply/disk | Step-by-step trace |
| Increasing retries when replicas lag | Retries amplify pressure | Bounded retries/fallback/limits |
| Reporting only p99 of successful probes | Ignores censoring | `visibleWithinDeadline` SLI |
| Subtracting log positions across failover epochs | Offset histories diverged | Term/epoch awareness |
| Omitting read region/route from logs | Impossible to trace staleness | Route provenance |
| Blending primary/follower/search/cached latencies | Incompatible contracts | Separate read paths |

## 45. Incident Report Template

~~~yaml
incident:
  title: "Order GET returned older version after acknowledged write"
  affectedService: "order-api"
  sourceSystem: "NoSQL source name / version"
  readPath: "region-b/follower/cache"
  writeContract: "specific write concern / consistency"
  readContract: "eventual / causal / linearizable ..."
  affectedTimeRange: "from ... to ..."
  expected:
    keyHash: "anonymized-key"
    generation: 1
    version: 18
  observed:
    generation: 1
    version: 17
    route: "region-b"
  sourceProgress:
    committedPosition: "opaque"
    replicaReceivedPosition: "opaque"
    replicaAppliedPosition: "opaque"
  targetProgress:
    cdcPosition: "opaque"
    cacheEntryVersion: 17
  symptoms:
    staleReadRate: "measured"
    readErrorRate: "measured"
    visibleWithinSlo: "measured"
  rootCause: "supported by evidence, not guess"
  mitigation: "bounded traffic/routing/cache action"
  rollback: "defined"
  followUp: "regression test and dashboard change"
~~~

This template preserves **evidence**, not a replacement for vendor monitoring. Hash/anonymize user identifiers per security policy.

## 46. Hands-On Exercises

### Exercise 1 — Record Age Is Not Staleness

An Order has `updatedAt=2025-01-01`, and it is now November 2026. No writes occurred since then. Primary and all replicas hold version 7.

1. How old is the record in terms of time since last update?
2. Is a read returning version 7 stale?
3. Why is `now - updatedAt` not replication lag?
4. What should you inspect to verify replicas are caught up?

### Exercise 2 — Position Lag

A stream has leader commit offset 50,000, follower received 49,900, and follower applied 49,200.

1. Compute the receive position gap.
2. Compute the apply position gap.
3. Why can't you convert 800 entries into 800 ms?
4. If follower durable is only at 49,000, what durability questions arise?

### Exercise 3 — Zero Business Writes

From 10:00 to 16:00, leader and follower both sit at offset 200 with zero writes.

1. What will `now - lastAppliedWallTime` report?
2. What is the actual backlog?
3. How can you verify replication health while idle?
4. Does a heartbeat on shard A prove shard B is caught up?

### Exercise 4 — Clock Skew

The leader clock runs 500 ms fast. A probe client writes a document with a client timestamp and computes `replicaClockNow - clientUpdatedAt`.

1. Why can the result turn negative?
2. Can you subtract `System.nanoTime()` across two JVMs?
3. What metadata is required when using cross-host timestamps?
4. What does an origin position solve, and what does it not solve?

### Exercise 5 — Read Your Writes

A client receives ACK for `PUT O900 version 18`, then a `GET` from a follower returns version 17.

1. If the `GET` contract is eventual, is this necessarily a system bug?
2. If the `GET` contract guarantees read-your-writes, how should it be handled?
3. How can a `minVersion` token be carried in the client/session?
4. If the write API returned `202 Accepted` before DB commit, how does the conclusion change?

### Exercise 6 — Monotonic Reads

~~~text
GET #1: version 21, follower A
GET #2: version 19, follower B
GET #3: version 22, leader
~~~

1. Did a read regression occur?
2. Does a replica replication lag metric tell you whether regression will occur?
3. How do you prevent regression when re-routing?
4. If the origin has concurrent writers and version resets, what metadata is needed?

### Exercise 7 — Two Replicas and a Cache

~~~text
Primary O900: v18
Replica A:    v18
Replica B:    v17
Cache:        v17
Public API:   v17
~~~

1. Can you conclude the public API definitely read Replica B?
2. Which probe separates cache from follower lag?
3. If disabling cache makes the API return v18, where does the primary fault likely sit?
4. Why must read routes be observed?

### Exercise 8 — Averaging Lag

5 replicas lag in milliseconds: `20, 30, 40, 50, 5000`.

1. Compute the mean lag.
2. Does this mean represent user read p99 well?
3. How does impact change if Replica E serves 1% of reads vs. 50%?
4. Would you alert on max, mean, or weighted exposure?

### Exercise 9 — Write-to-Visible

A probe receives ACK at monotonic `t=100 ms` and polls `GET` at `t=150, 250, 350 ms`. At `t=150` and `250` it sees v17; at `t=350` it sees v18.

1. What is the measured ACK→first-observed-visible duration?
2. Can you assert the mutation first became visible at exactly `t=350`?
3. What is the error range from the poll interval?
4. If `GET` at `t=250` timed out, what else must be recorded beyond duration?

### Exercise 10 — Timeouts as Censored Samples

100 probes show 85 successes under 200 ms and 15 unseen before the 5-second deadline.

1. What is the visible-within-deadline rate?
2. Should you report `p99=200ms` across all probes?
3. Should you assign 5 seconds as the true duration of the 15 probes?
4. Design at least three metrics to report accurately.

### Exercise 11 — Fresh Origin Replicas, Stale Search

~~~text
Source commit v18:     t=0
Follower apply v18:    t=30ms
CDC consumer apply:    t=100ms
Search write ACK:      t=120ms
Search query sees v18: t=900ms
~~~

1. What is the origin replica apply lag?
2. What is the search write-to-query-visible latency?
3. Where should you investigate if the search SLO is 500 ms?
4. Why is search indexing ACK insufficient?

### Exercise 12 — GSI vs. Cross-Region Differences

An application uses a DynamoDB base table in Region A, a GSI in Region A, and a Global Table copy in Region B.

1. What are the three read paths?
2. Does GSI query lag equal Region B replication lag?
3. What does `ReplicationLatency` measure, and what scopes must be verified?
4. Does a strongly consistent read in Region A guarantee identical results in Region B across every mode?

### Exercise 13 — MongoDB Secondary Read Preference

The driver uses `secondaryPreferred`, and the app just wrote v18 with a specific write concern.

1. Can `GET` hit the primary or a secondary?
2. Does read preference alone guarantee read-your-writes?
3. What does `maxStalenessSeconds` govern in routing/selection?
4. With causal sessions, which conditions must be verified?

### Exercise 14 — Redis Offsets

Primary replication offset 800,000; replica 795,000.

1. Compute the offset gap.
2. How many user commands remain unreplicated?
3. Can you infer lag in seconds?
4. What does `WAIT` guarantee and not guarantee per contract?

### Exercise 15 — Cassandra QUORUM

`RF=3`, a write ACKs at `CL ONE`, and a subsequent `GET` reads at `CL ONE` from another replica.

1. Why might the `GET` return stale data?
2. Does `R+W>N` apply here, and under what assumptions?
3. Is there a universal replication lag scalar as in leader–follower systems?
4. For what purpose do versioned probes read the same partition?

### Exercise 16 — Multi-Region Conflict

Region A writes `Order=PAID` version 10; Region B concurrently writes `Order=CANCELLED` version 10.

1. Can numeric max version pick a winner?
2. Why does wall-clock last-write-wins carry trade-offs?
3. If `GET` returns `CANCELLED`, is it necessarily stale compared to `PAID`?
4. Where should domain authority/conflict resolution be designed?

### Exercise 17 — Deletes and Tombstones

Origin deletes Order O900 at generation 1 version 20. Target search still holds version 19.

1. Can you detect staleness via `updatedAt` of the deleted record?
2. What delete/tombstone event and metadata does the target need?
3. What happens if a v19 snapshot arrives after the delete?
4. If O900 is recreated at generation 2 version 1, how must versions be compared?

### Exercise 18 — Version Gap Does Not Equal Time Lag

Origin version 100; read version 97.

1. What is the version gap?
2. Can you tell whether lag is 3 ms or 3 days?
3. If version numbers have gaps from ID allocation, does the difference still mean mutation count?
4. When is source commit timestamp/position mapping needed?

### Exercise 19 — Catch-Up Throughput

Origin writes 12,000 entries/s while follower applies 9,000/s for 10 minutes. Afterward origin drops to 7,000/s while follower still applies 9,000/s.

1. How much backlog accumulated over the 10 minutes?
2. What is the subsequent surplus catch-up capacity in entries/s?
3. What is the idealized catch-up duration?
4. Why do disk/compaction/transaction costs make forecasts diverge?

### Exercise 20 — Failover Epochs

Old leader epoch 7 offset 10,000; new leader epoch 8 offset 9,900.

1. Can you conclude the system "went backward 100 records" from the offset difference alone?
2. Which election/commit-point/rollback metadata must be checked?
3. Why must acknowledged write durability account for write concern?
4. How do you verify read-your-writes across a failover?

### Exercise 21 — Flawed SLI Definition

A team defines:

~~~text
freshness = now() - latestOrder.updatedAt
SLO: freshness < 3 seconds
~~~

1. When does this metric climb indefinitely even while all replicas are caught up?
2. When can it stay low even while the API serves stale data?
3. Design an alternative using `visibleWithin3s` and origin positions.
4. Where should expected versions come from?

### Exercise 22 — Kafka Lag = 0

CDC origin loses E120 due to an expired resume token. Broker holds E1..E119, and the consumer finishes all of them.

1. What is the broker lag?
2. Is the target fresh relative to the origin?
3. What must an end-to-end watermark/gap alarm check?
4. When is rebootstrap/reconciliation needed?

### Exercise 23 — Read Policy and UX

An application has:

~~~text
Checkout inventory decision:   requires strong source correctness
Order status after checkout:   user wants read-your-writes
Analytics dashboard:           60s lag acceptable
Public catalog:                10s bounded staleness acceptable
~~~

Pick distinct read policies, origins, and SLIs for the four endpoints. Avoid trusting eventual search caches as authority for inventory stock.

### Exercise 24 — Synthetic Probes Causing Overload

A team runs 10,000 probes, each polling the DB every 1 ms.

1. Roughly what is the worst-case poll rate per second?
2. Could this load itself worsen replication lag?
3. Propose limits on concurrent probes and poll intervals.
4. How do you sample across shards and routes without creating hot keys?

### Exercise 25 — Clock Uncertainty

Cross-host clock offset uncertainty is ±40 ms, and the dashboard reports 8 ms lag.

1. Can you assert 8 ms accurately?
2. How should uncertainty/bounds be reported?
3. How do origin positions and monotonic probes improve measurement?
4. For a 20 ms SLO alert, how must the measurement method be adjusted?

### Exercise 26 — Target Apply and Checkpointing

CDC consumer:

~~~text
1. Reads E50.
2. Commits broker offset E50.
3. Crashes before writing E50 to target.
~~~

1. Can the target permanently miss E50?
2. If you swap the order to apply → checkpoint, what duplicates arise?
3. When can target state and checkpoint commit atomically together?
4. Why can `consumer_lag = 0` hide a lost event?

### Exercise 27 — Censored Latency and SLOs

An endpoint has a 2 s deadline:

~~~text
Success under 200ms: 70%
Success from 200ms to 2s: 20%
No visible result by 2s: 10%
~~~

1. What is the `VisibleWithin2s` SLI?
2. Against a 99% target, did it pass?
3. Can you determine exact population p99 latency?
4. How should failed read samples be reported?

### Exercise 28 — App Cache, API, and Fallback

API receives `minVersion=18`; cache entry is `version=17`, follower is `version=17`, leader is `version=18`:

1. Should it return cache entry v17 if the contract requires `minVersion=18`?
2. Can you blindly fall back to the leader on every `GET`?
3. What bounded wait, concurrency, and fallback budgets are needed?
4. If the leader is overloaded, how should the API degrade?

### Exercise 29 — Search and CDC SLOs

A team measures:

~~~text
Source follower lag p99:     30ms
CDC processing lag p99:      800ms
Search refresh lag p99:      1200ms
API cache TTL:               5s
~~~

1. Can you conclude public search freshness p99 equals `30 + 800 + 1200 + 5000`?
2. Why can spans overlap and metrics cover different scopes?
3. Which end-to-end probe is needed?
4. Which layer should be fixed first if public search versions arrive 5 seconds late?

### Exercise 30 — Writing a Runbook

A client receives write ACK v18, yet the next `GET` returns v17 in Region B. Metrics show:

~~~text
Source region A:          v18
Remote base table B:      v18
Remote GSI B:             v17
Java cache in region B:   v17
Public API:               v17
~~~

Tasks:

1. State at least three hypotheses.
2. Propose a probe sequence to isolate whether the API read the GSI or the cache.
3. Explain why Global Table replication is unlikely to be the root cause.
4. Design a mitigation protecting critical reads without overloading the base table.
5. Specify SLIs to keep watching after the fix.

## 47. Solution Hints and Reasoning

### 47.1. Exercise 1 — Record Age

Order version 7 is the latest on both origin and replicas because no newer write occurred. An old `updatedAt` **does not mean** the read is stale. Use origin/replica positions or a versioned probe to verify replication and read paths remain healthy.

### 47.2. Exercise 2 — Offset Gap

~~~text
Leader:    50,000
Received:  49,900  -> receive gap = 100 entries
Applied:   49,200  -> apply gap = 800 entries
~~~

Without entry sizes, apply rate, or commit timestamps, you cannot convert into seconds. If durable is only 49,000, understand `durable` vs. `applied` in that engine and which writes qualify for promotion/ACKs.

### 47.3. Exercise 3 — Idle Stream

Both positions are 200, so positional backlog is 0. `now - lastAppliedWallTime` climbs to 6 hours simply due to idleness; it does not measure lag on new writes. Committed heartbeats in the same stream test liveness/delay, representing only the stream/shard traversed.

### 47.4. Exercise 4 — Clock Skew

If `updatedAt` used a fast client clock, subtracting it from replica wall-clock time can go negative. `System.nanoTime()` measures duration **inside one JVM**, with no shared origin across hosts. Cross-host comparisons need source clock semantics and uncertainty; log positions resolve ordering/progress within scope without converting directly into milliseconds.

### 47.5. Exercise 5 — Read-Your-Writes

`GET` v17 after write ACK v18 may be **legal** under an eventual read contract. Under read-your-writes, the app must protect expected version via causal sessions or bounded stronger/fallback reads, or signal syncing rather than returning stale data as current success. If `PUT` returned HTTP `202` before DB commit, separate accepted from committed; `202` is not ACK v18.

### 47.6. Exercise 8 — Mean Lag

\[
\bar{L}=\frac{20+30+40+50+5000}{5}
=1028\text{ ms}
\]

The 1,028 ms mean hides one replica lagging 5,000 ms. User impact depends on **traffic routed to that replica, consistency policy, and key distribution**. Dashboards should show per-replica lag/max, eligibility, and per-route `ACK→visible`/error histograms rather than just the mean.

### 47.7. Exercise 9 — Polling Resolution

First seen v18 at `t=350 ms`, write ACK at `t=100 ms`:

\[
L_{\mathrm{observed}}=350-100=250\text{ ms}
\]

Since `t=250 ms` read v17 and `t=350 ms` saw v18, true **visibility began between those two reads** under matching route/monotonicity assumptions; never claim exactly 350 ms. A `GET` timeout at 250 ms does not prove v17 was present then, only that observation failed.

### 47.8. Exercise 10 — Right-Censoring

`VisibleWithin5s = 85%`. There is insufficient data to claim population p99 is 200 ms. The 15 **non-visible at deadline** samples must be reported separately as timeouts/censored observations; true latency may exceed 5 seconds or reads may be broken. Report visibility rate, successful latency histogram, read errors, and deadline.

### 47.9. Exercise 11 — Search Delay

Follower apply lag is 30 ms. Search saw v18 at `t=900 ms`, so origin commit → search-visible is ~900 ms on a shared conceptual timeline. Against a 500 ms SLO, investigate **CDC processing (100 ms), indexing ACK (120 ms), and refresh/query-visible (900 ms)**—especially `ACK→refresh`. Never equate indexing ACK with searchable.

### 47.10. Exercise 14 — Redis Offsets

Offset gap:

\[
800\,000-795\,000=5\,000
\]

In a valid stream, this is 5,000 offset/byte units per contract—**not 5,000 commands or milliseconds**. Time lag needs markers, heartbeats, or probes. `WAIT` provides Redis replica acknowledgment semantics, not a cluster-wide transaction or guaranteed durability across every replica.

### 47.11. Exercise 18 — Version Gap

Version difference = 3. Yet you do not know when those 3 transitions occurred or whether the sequence had gaps. You need per-key origin version semantics and commit-time mapping to estimate delay in seconds.

### 47.12. Exercise 19 — Catch-Up Capacity

Over 10 minutes:

\[
(12\,000-9\,000)\times600=1\,800\,000
\text{ entries}
\]

Post-burst:

\[
9\,000-7\,000=2\,000\text{ surplus entries/s}
\]

\[
T_{\mathrm{catchup}}=\frac{1\,800\,000}{2\,000}
=900\text{ s}=15\text{ minutes}
\]

Valid only under constant apply capacity, write rate, and entry cost. Apply queues can still stall on a large transaction, compaction, disk/CPU contention, or network bottlenecks.

### 47.13. Exercise 20 — Failover Epochs

Offset 10,000 in epoch 7 and 9,900 in epoch 8 do **not** allow computing a `-100 entries` lag or concluding 100 committed writes rolled back. Inspect log history, terms, commit points, elections, and rollback metadata. Quorum-durable ACKs carry different protection than in-memory ACKs; test post-failover read-your-writes against the exact policy.

### 47.14. Exercise 21 — Flawed SLO

`now − latestOrder.updatedAt` grows during idle periods even when replicas are fresh, and can stay small while caches serve stale data if `updatedAt` came from another record or client clock. Replace with **fraction of versioned probe writes read accurately on the user route in `≤3s`** alongside origin/follower progress metrics.

### 47.15. Exercise 22 — Zero Broker Lag

The consumer caught up to broker E119 so broker lag is 0, yet origin E120 never left CDC. The target **is not fresh relative to the origin**. Track origin commit position → CDC → broker → target apply, detect origin log gaps, and reconcile/rebootstrap if unreplayable.

### 47.16. Exercise 24 — Probe Overload

10,000 probes × 1,000 polls/s yields a **theoretical peak of 10 million read attempts/s** if unthrottled; actual rates hit latency/thread/connection limits. That massive load can trigger the very lag you are measuring. Cap concurrency, widen poll intervals, stratify sampling, enforce rate budgets, and set stop conditions.

### 47.17. Exercise 25 — Clock Uncertainty

An 8 ms reading under ±40 ms uncertainty cannot support claiming 8 ms accuracy or passing a 20 ms SLO. Publish uncertainty bounds or switch to **monotonic end-to-end probes** and log positions. Alert thresholds must account for measurement resolution and error.

### 47.18. Exercise 26 — Checkpoint Before Target Apply

Committing offset E50 and crashing before target apply can permanently drop E50 on restart. Applying before checkpointing allows duplicate replays, which stay safe under **idempotent/conditional target applies**. If checkpoint and target state share a supported atomic transaction, commit them together.

### 47.19. Exercise 27 — Visibility Rate

Within-deadline success = `70% + 20% = 90%`, missing the 99% target. Data is insufficient for exact population p99 because 10% are censored at 2 seconds. Report timeout rate and successful latency distribution separately.

### 47.20. Exercise 29 — Never Naively Sum p99s

The p99s of follower lag, CDC lag, refresh lag, and TTL **do not necessarily belong to the same events/requests, and stages can overlap**. The sum of p99s is not end-to-end p99. Use an origin write version → **public search query** probe while tracing individual stages to locate the critical path.

### 47.21. Exercise 30 — Proving Root Cause

Region B base table holding v18 shows **at least the checked base read path caught up**, while GSI and cache hold v17. The API may be reading GSI, cache, or both. Probe:

1. Bypass cache while keeping the GSI query.
2. Bypass GSI using a base-key read per policy.
3. Read the public API with `minVersion`.
4. Log `cacheHit`, `targetRoute`, and `observedVersion`.

Mitigation: version-aware cache/index handling, bounded fallback for critical reads, admission control protecting the base table, and `ACK→API-visible` measurement. Never blame Cross-Region replication without proof.

## 48. Checklist for Designing Replication Lag Measurement

### 48.1. Identify Source and Scope

1. Is the origin leader–follower, leaderless quorum, multi-master, or managed regional replication?
2. Does the metric specify **which source to which replica**, on which partition, region, and epoch?
3. Is that replica **read-eligible**?
4. To what **commit/durability** level does a write ACK commit?
5. What is the read consistency of affected endpoints?
6. Are term/epoch/shard identities recorded alongside offsets?
7. Are "received", "durable", and "applied" clearly defined for your engine?
8. Is origin latest commit position separated from latest observed wall-clock time?

### 48.2. Lag Metrics

9. Do position/byte backlogs belong to the same stream and epoch?
10. Are origin progress and replica progress sampled **in the same window**?
11. Are idle periods prevented from inflating `last event age` into false lag?
12. Do wall-clock lag metrics account for clock skew?
13. Is lag tracked per shard/per replica rather than only as a cluster mean?
14. Are **receive gaps** separated from **apply gaps** where supported?
15. Are `RECOVERING`, `INITIAL_SYNC`, resync, and failover states surfaced?
16. Are byte backlogs, apply rates, and origin write rates tracked to estimate catch-up?
17. Is heartbeat transport lag separated from real query visibility?

### 48.3. Read Freshness

18. Do you capture expected generation/version from the **acknowledged/committed origin**?
19. Do `GET` results expose observed version/ETag or equivalent metadata?
20. Do logs record actual read route, region/replica, and cache hit?
21. Are read-your-writes separated from eventual read contracts?
22. Are monotonic reads/regressions checked?
23. Does the version comparator handle key recreation and active-active conflicts?
24. Do you avoid treating `updatedAt` as a commit sequence?
25. Are deletes, non-existence, and tombstones probed?
26. Do you distinguish "value updated again" from "older version"?

### 48.4. Probes and Statistics

27. Do synthetic probes avoid real business side effects?
28. Do probes record `t_ack` with a monotonic clock after write ACK?
29. Are poll intervals and deadlines documented?
30. Are probe QPS, concurrency, and key counts capped to prevent overload?
31. Are probe keys distributed across partitions, regions, and read paths?
32. Is `ACK→visible` measured at the **public API**, not just direct DB?
33. Is exact-version visibility distinguished from at-least-version progress?
34. Are timeouts/non-visible samples recorded as censored outcomes?
35. Are `visibleWithinSLO`, error rates, and successful p50/p95/p99 all reported?
36. Are sample/trial counts sufficient for p99?
37. Are percentiles aggregated from proper histograms/observations rather than averaging p99s?

### 48.5. Cache, CDC, and Search

38. Is storage replication separated from CDC connector lag?
39. Can committed broker consumer offsets get ahead of durable target applies?
40. Are source-to-target watermarks/reconciliation in place to catch CDC gaps?
41. Is search indexing ACK distinguished from query visibility?
42. Are refresh intervals, cache invalidations, TTLs, and stale-while-revalidate measured?
43. Are browser, CDN, local, and distributed caches verified by version?
44. If a read model joins multiple origins, does it track per-source watermarks?
45. Is there an audit/repair plan when targets miss delete/tombstone events?

### 48.6. Safety and Operations

46. Do alerts watch max lag and per-route freshness failures instead of cluster averages alone?
47. Is a bounded-deadline strong-read fallback defined for critical endpoints?
48. Do bounded retries and load shedding protect the origin when lag rises?
49. Are unknown write outcomes distinguished from stale reads?
50. Are failovers, term changes, and cross-region conflicts tracked?
51. Are freshness vs. availability/latency SLO trade-offs understood?
52. Do fault-injection tests cover network delay, apply stalls, stale caches, and failovers?
53. Are server CPU, disk, GC, and network monitored alongside growing replication backlogs?
54. Do dashboards pair stage-specific metrics with an end-to-end probe?
55. Do runbooks verify version layer by layer instead of guessing config tweaks?
56. Are origin/driver versions, topology, and vendor guarantee conditions documented?
57. Are PII and raw row payloads kept out of metrics and traces?
58. After fixes, are both progress lag and read freshness verified?
59. Are incident records preserved with operation history, origin version, and actual read route?
60. Are owners clearly assigned for origin replication, CDC, caches, and API SLOs?

## 49. Cheat Sheet: What to Measure for Each Question

| Question | Metric to start with | Metric that is **not enough** |
| --- | --- | --- |
| Did the follower receive changes? | Source vs. follower receive position | A record's `updatedAt` |
| Did the follower apply them? | Last applied position and origin commit point | Bytes received on socket |
| Did the follower persist durably? | Durable position / ACK contract | Applied version alone |
| Can a user read back their just-written data? | Versioned `ACK→user-read` probe | Average replica lag |
| Does search reflect the write yet? | Actual search query visibility | Index write ACK |
| Is the cache serving the latest version? | Entry version vs. expected `minVersion` | DB log offset |
| Has another region caught up? | Region-specific write→read probe + global replication metrics | Same-region latency |
| Is a key unchanged for days stale? | Compare latest committed version | Record age |
| Is target fresh when broker lag = 0? | Origin→target applied watermark + state compare | Broker offset lag = 0 |
| Did reads regress after failover? | Per-session version history/generation | CPU or mean lag |
| Is lag from network or apply? | Received vs. applied gaps + resource telemetry | Single "seconds behind" number |
| Has the system recovered after an outage? | Replica caught up + API freshness SLI + error rate | `Lag=0` alone |

## Conclusion

**Replication lag** and **read freshness** both concern unsynchronized data, yet they are not synonymous:

- **Replication lag** describes replication progress from an origin/authority to a replica scoped by log, partition, term, and received/durable/applied milestones.
- **Read freshness** describes which version the **actual read path** returns compared to writes that should be visible under the consistency contract and business SLO.
- **Record age** (`now − updatedAt`) is not replication lag; a record unchanged for months can still be completely current.
- **Low average lag** does not rule out one badly lagging replica/hot shard, a stale cache, or an unrefreshed search index.
- **High follower lag** does not always make user reads stale if policy routes them to the leader or healthier replicas.
- **Commit/ACK, received, durable, applied, query-visible, and client-observed** are distinct milestones; compare them only when you understand the contract.
- **Source positions, log offsets, replica generations, aggregate versions, and wall-clock time** serve different purposes and cannot be swapped arbitrarily.
- **Versioned write-to-visible probes**, using monotonic clocks along the real read route, are essential for measuring freshness from the application's perspective.
- **Timeouts/non-visible samples** must be reported separately; never drop them and present only successful p99.
- **Read-your-writes, monotonic reads, causal consistency, bounded staleness, and linearizability** impose different requirements, so choose read policies per business need.
- **CDC, brokers, search, and caches** add delays independent of storage replica replication; each layer needs position/visibility SLIs and end-to-end measurement.
- **NoSQL engines differ** in instrumentation: MongoDB exposes oplog/optimes, Redis exposes replication offsets, Cassandra uses quorum/repair semantics, DynamoDB uses Global Tables/GSI paths, and search engines expose refresh/checkpoint paths.
- **During incidents**, verify write commit outcomes, expected versions, actual read routes, origin/replica progress, and cache/target visibility before blindly scaling network, CPU, or connection pools.

The question to carry forward from this lesson is:

> **"Are we measuring one replica's progress on a stream, or the version users actually receive? For an acknowledged write, what evidence proves the read met its consistency contract and promised freshness latency?"**

Answering both independently—and linking them via versioned traces and fault injection—keeps you from tuning the wrong layer and helps build NoSQL systems that are both **observable** and **data-correct**.
