# Eventual Consistency and the Conditions for Replicas to Converge

## 1. Why Can Two Users Read Different Results?

An e-commerce system stores product information across three data replicas:

~~~text
Replica A: product P101, price = 100.000
Replica B: product P101, price = 100.000
Replica C: product P101, price = 100.000
~~~

An administrator updates the price to 120.000. Afterward, two customers call the same endpoint yet receive different results:

~~~text
09:00:00.000   PUT price=120.000 to replica A
09:00:00.020   A acknowledges write per current configuration
09:00:00.040   Customer X reads A -> price=120.000
09:00:00.050   Customer Y reads B -> price=100.000
09:00:00.180   B receives update -> 120.000
09:00:00.230   C receives update -> 120.000
~~~

Briefly, **the replicas disagree**, yet later all return 120.000. This is the intuitive picture of **eventual consistency**.

The hard part is not “data can lag.” The deeper question is:

> **Which conditions ensure replicas truly converge in the end, instead of drifting apart or letting deleted/old data resurrect?**

This lesson belongs to the **Consistency Models** chapter of the **NoSQL Database** module. Techniques and examples cover leader-based systems, leaderless replication, active-active writes, Cassandra/ScyllaDB, MongoDB, DynamoDB, Redis, and read models such as search indexes.

After this lesson, you will be able to:

1. State eventual consistency accurately along with the hidden assumptions behind “eventually.”
2. Distinguish **read freshness**, **update ordering**, **convergence**, and **business correctness**.
3. Identify essential conditions: network recovery, durable mutations, replica repair, deterministic conflict resolution, and sufficient tombstone retention.
4. Explain concurrent writes, lost updates, last-write-wins, logical versions, vector clocks, and CRDTs.
5. Analyze quorums, read repair, hinted handoff, anti-entropy, and their limits.
6. Design read-your-writes, optimistic UX, event-driven projections, retries, and reconciliation.
7. Measure replication lag, convergence delay, replica drift, and test network partitions or nodes rejoining after long outages.

## 2. A More Precise Definition of Eventual Consistency Than “Sooner or Later They Match”

### 2.1. Steady-State Formulation

A common formulation:

**If no new updates occur for an object and necessary operational conditions hold, replicas will eventually converge to the same effective state under the system's rules.**

In short:

~~~text
After some time T, no new mutations occur for K.

If participating replicas synchronize completely
and apply the same conflict-resolution rules,
then K's state across replicas becomes identical.
~~~

This is a **convergence property once updates stop**, not a guarantee that every replica matches right after a PUT.

### 2.2. Assumptions That Must Not Be Overlooked

“Eventually” depends on concrete conditions:

- Accepted changes **are not permanently lost** before being replicated or recovered.
- Involved nodes remain alive or are replaced/rejoined through proper procedures.
- Networks and transport mechanisms eventually permit exchanging the required changes.
- Missed mutations are redelivered, or anti-entropy/snapshot repair restores them.
- Concurrent write conflicts have deterministic resolution rules producing the same outcome everywhere.
- Tombstones, versions, or causal metadata are not purged too early to distinguish stale state from deleted state.
- Configuration and data-processing logic do not cause replicas to interpret identical mutations inconsistently.

**Eventual consistency is not an unconditional promise that data always heals itself after a fixed number of seconds.**

### 2.3. There Is Not Necessarily a Fixed Time Bound

Pure eventual consistency usually **does not promise a maximum number of seconds** to converge.

~~~text
Lag 100 ms -> can happen.
Lag 5 s    -> can happen.
Lag 2 hours -> can still happen during prolonged incidents.
~~~

A product may publish an additional SLO, bounded staleness mode, or stronger consistency option. Yet you cannot read the word “eventual” and infer “guaranteed under 1 second.”

### 2.4. Stopping Writes Is an Analytical Assumption, Not an Operational Requirement

Real systems receive continuous updates, so replicas may constantly chase a stream of mutations. It can be hard to point to an instant when **every replica is equal** if new updates arrive whenever they nearly catch up.

The “if no new updates occur” clause defines convergence formally. In production, measure **lag behind source version** and sync health rather than waiting for all writes to halt.

## 3. Separating Four Frequently Confused Questions

### 3.1. Freshness: How Recent Is a Replica?

~~~text
Source version=12
Replica B version=10
~~~

B is two versions behind. If an API reads B, it may return data valid at an older snapshot without reflecting the latest mutations.

### 3.2. Convergence: Do Replicas Eventually Match?

If B and C receive or reconcile all mutations up to version=12, they can converge:

~~~text
A=12, B=12, C=12
~~~

Yet equal version numbers are insufficient if two writers independently assign the same version number. Versions need **defined scope and ordering**.

### 3.3. Conflict Semantics: Which Value Do They Match On?

Two writers update concurrently:

~~~text
Region A: displayName = "An"
Region B: displayName = "Anna"
~~~

If the system uses last-write-wins, replicas converge on one of the two values. That does not guarantee both users' edits are preserved.

**Convergence does not mean zero lost business updates.**

### 3.4. Business Correctness: Do Invariants Still Hold?

For example, only one unit remains in stock, yet two regions simultaneously accept:

~~~text
Region A: confirms selling the last unit for Order O1.
Region B: confirms selling the last unit for Order O2.
~~~

Even if inventory eventually converges to `quantity=0`, **two confirmed orders** still violate the “never oversell stock” rule.

Eventual consistency is a model of data observation/convergence. It **does not protect arbitrary invariants across multiple operations or regions**.

## 4. Three Architectural Patterns That Produce Eventual Consistency

### 4.1. Leader–Follower With Asynchronous Replication

~~~text
                Write
Client ----------> Leader A
                    | \
                    |  \ asynchronous replication
                    v   v
               Follower B  Follower C

Reading B while lagging -> may return old value.
~~~

A leader typically decides primary write order. Followers replay mutations via logs/replication protocols.

If the leader ACKs before changes reach required durability/replication levels, failover can risk **losing ACKed writes** depending on configuration. Thus both convergence and durability of accepted writes depend on the system contract.

### 4.2. Leaderless or Quorum-Replicated Writes

A coordinator sends mutations to multiple replicas, accepts once the configured write consistency level is met, and lagging replicas catch up via repair/handoff.

~~~text
            Coordinator
            /    |    \
           v     v     v
           A     B     C
           ACK   ACK   Offline
~~~

Data on C stays stale until C receives the change. Such systems must define version/timestamp resolution rules to handle divergent mutations across replicas.

### 4.3. Active-Active or Multi-Leader

~~~text
Region A <------ async replication ------> Region B
  PUT K=red                                  PUT K=blue
~~~

Both sides accept writes before learning of each other's changes. The challenge is therefore not just **shipping mutations** but **resolving concurrent conflicts**.

### 4.4. Event-Driven Read Models

~~~text
Transactional source
       |
       v
CDC / Outbox / Event bus
       |
       +--> Search index
       +--> Redis cache
       +--> Dashboard projection
~~~

This is also eventual convergence, yet **differs from physical database replication**. Workers may reshape schemas, join data, filter fields, or build indexes; hence “convergence” means the projection accurately reflects the source transformation rather than byte-for-byte identical storage.

## 5. First Condition: Mutations Must Survive Long Enough to Propagate

### 5.1. An ACK Does Not Automatically Prove Full Replication

Suppose:

~~~text
t1 Leader receives PUT K=v2.
t2 Leader returns ACK.
t3 Leader loses data before followers receive v2.
t4 Follower with v1 is promoted to leader.
~~~

If the ACK at t2 was not backed by adequate durability/replication, v2 may **have no remaining source to replicate from**, preventing convergence to v2.

The requirement “accepted mutations are not lost” depends on **the acknowledged write level**: WAL/fsync, commit log, quorum, majority, consensus, failover policy, or equivalent mechanisms.

### 5.2. Replication Logs and Changelogs Have Retention Limits

If a follower/consumer is disconnected:

~~~text
Source versions: 100 -> 101 -> ... -> 500
Consumer still at: 100
Log retains only:  450 -> 500
~~~

The consumer cannot resume from version=101 if the log was truncated. A **full snapshot, backfill, or reconciliation** is required to rebuild valid state.

### 5.3. “At Least Once” and Duplicate Events

A worker can receive the same mutation multiple times during retries:

~~~text
EVENT K version=12
EVENT K version=12 (redelivered)
~~~

If processed as a **versioned state assignment**, duplicates can be safely ignored. If processed as:

~~~text
INCREMENT counter by 1
~~~

two deliveries count 2 unless deduplication or appropriate increment semantics exist.

### 5.4. “Exactly Once” Must Be Understood Within Scope

A connector/framework may offer exactly-once processing inside a defined pipeline. That does not mean external side effects, databases, and message brokers share a single global transaction.

For final state to converge properly, handle **duplicates, retries, and checkpoints** at the actual boundaries the application uses.

## 6. Second Condition: Replicas Must Communicate and Repair Missing Updates

### 6.1. Network Partitions

~~~text
Cluster A | network partitioned | Cluster B

A receives PUT K=v5.
B still holds K=v4.
~~~

If the partition stays permanent or B is evicted without repair/replacement, B cannot be expected to receive v5.

Convergence requires a sufficiently long window where network and resources allow synchronization to make progress.

### 6.2. Handoff When a Replica Is Temporarily Unreachable

Some systems buffer mutations for temporarily unreachable nodes, such as **hinted handoff** in Cassandra-family stores.

Picture:

~~~text
A receives mutation M.
C is offline.
System stores a hint to deliver M to C later.
~~~

Yet hints have retention/config limits and do not replace full repair in every outage. If C stays offline too long, deeper data repair is necessary.

### 6.3. Anti-Entropy

**Anti-entropy** is the process of comparing and reconciling state across replicas to detect missing or divergent mutations.

Techniques can include:

- Comparing key ranges and hashes.
- Merkle trees or other dataset digest structures.
- Streaming differing key ranges.
- Using versions/timestamps to reconcile.
- Rebuilding snapshots when a replica is too far behind.

Not every database uses the same algorithm. Read your engine's documentation before operating repairs.

### 6.4. Merkle Trees Help Detect Divergence

A hash tree summarizing data ranges:

~~~text
              H(ALL)
             /      \
         H(A..M)    H(N..Z)
          /   \      /   \
         ...  ...   ...  ...
~~~

Two replicas compare root and subtree hashes to pinpoint differing ranges. When hashes differ, repair reads and exchanges the affected keys to reconcile.

Merkle trees **do not decide which version is right**. They primarily detect and localize discrepancies; conflict resolution remains a separate rule.

### 6.5. Read Repair

Some systems perform **read repair**: a read path collects differing versions from replicas and synchronizes lagging copies per engine rules.

Advantage: reads help heal replicas organically.

Limitation: **keys that are never read** remain divergent. You cannot rely solely on read repair for whole-dataset convergence without anti-entropy or log-based replication.

### 6.6. Repair Can Be Outpaced by Write Load or Resource Limits

If sync throughput lags behind incoming mutation rate, backlogs grow:

~~~text
New mutations generated: 10,000 records/s
Repair work completed:    6,000 records/s equivalent
Backlog: grows over time
~~~

This illustrates capacity mismatch, not an exact repair-rate formula since record sizes and costs vary.

A system with convergence mechanisms that **lacks capacity to finish repairs** can sustain huge replication lag indefinitely in production.

## 7. Third Condition: Deterministic Conflict-Resolution Rules Across Replicas

### 7.1. Concurrent Writes Do Not Always Have an Obvious “Last Write”

Two regions accept PUT K:

~~~text
Region A: K = red, localTime=10:00:00.100
Region B: K = blue, localTime=10:00:00.090
~~~

Before communicating, neither knows which mutation came “after” the other causally. Machine clocks can also drift.

To converge, the system needs a common rule, such as:

- Selecting mutations by timestamp/sequence number with a deterministic tiebreaker.
- Accepting writes only when a version/condition matches.
- Using vector clocks to flag concurrent versions and surface conflicts for resolution.
- Merging data via convergent operations like CRDTs.
- Routing all updates for a key through one leader or serialization point.

### 7.2. Every Replica Must Resolve Conflicts Consistently

If A picks by timestamp while B picks by arrival order:

~~~text
A receives: red then blue.
B receives: blue then red.
~~~

they can retain different values. Even after exchanging every event, the divergence will not heal by itself.

A convergent rule must guarantee that whenever two replicas hold **the same set of updates**, merging yields the same result, or they continue exchanging state until reaching agreement.

## 8. Last-Write-Wins (LWW): Converges, but Can Lose Updates

### 8.1. Principle

**Last-write-wins** selects the winning mutation with the highest timestamp/ordering key according to a deterministic rule.

Example:

~~~text
PUT K="red", timestamp=100
PUT K="blue", timestamp=105
~~~

If every replica applies the larger-timestamp rule, all converge to `blue`.

### 8.2. The Word “Last” Is Misleading

In many systems, “last” means **largest by timestamp or logical ordering key**, not necessarily the command executed latest in physical time.

Skewed physical clocks can cause:

~~~text
Real time:
  A writes red at 10:00:01.
  B writes blue at 10:00:02.

Client-generated timestamps:
  A = 10:00:05 (fast clock).
  B = 10:00:02.

LWW by timestamp:
  red can win even though User B acted later.
~~~

### 8.3. Tiebreakers

When two mutations share the exact same timestamp, the system needs a deterministic tiebreaker so replicas do not pick randomly different winners.

Never invent an application-level tiebreaker that clashes with internal database rules. Understand how the engine handles tombstones, fields, equal timestamps, and merges.

### 8.4. Lost Updates

Suppose a document contains:

~~~json
{"name":"An","phone":"090...","version":7}
~~~

Two clients read version 7:

- A edits name to “Anna.”
- B edits phone number.

If each client PUTs **the entire document** from the old snapshot, the later mutation overwrites the field changed by the other client.

~~~text
A PUT {"name":"Anna","phone":"090..."}
B PUT {"name":"An","phone":"091..."}

After LWW: name may revert to "An".
~~~

Replicas still converge, yet A's name change is silently lost.

### 8.5. How to Protect Against Lost Updates

Depending on invariants:

- Field-level patches instead of full-document overwrites when supported with proper semantics.
- Optimistic concurrency with versions, ETags, or conditional writes.
- Transactions or single-leader serialization for conflicting operations.
- Application-level merge when sufficient context exists.
- CRDTs for suitable data types.

Never treat LWW as a general solution for balances, inventory, or access permissions.

## 9. Logical Clocks, Lamport Clocks, and Version Vectors

### 9.1. Physical Time Does Not Measure Causality Accurately

Two events with close timestamps do not prove one occurred after observing the other. Clocks drift, NTP steps clocks, networks delay packets, and events replay.

**Happens-before** captures cause-and-effect: if B was created after observing A, B may depend on A. Two mutations generated independently in two regions can be **concurrent**, having no causal order.

### 9.2. Lamport Clocks

Lamport clocks assign monotonically increasing logical numbers across events and message exchanges, guaranteeing:

\[
A \rightarrow B \implies L(A) < L(B)
\]

where \(A \rightarrow B\) means A causally precedes B.

Yet the converse does not hold:

\[
L(A) < L(B)
\not\implies A \rightarrow B.
\]

Thus a Lamport clock helps establish a logical order, yet alone cannot determine whether two changes are **causally concurrent**.

### 9.3. Version Vectors

A version vector tracks observed progress across writers/replicas:

~~~text
vA = {A:2, B:0}
vB = {A:1, B:1}
~~~

Here neither `vA` is component-wise greater-than-or-equal to `vB`, nor `vB` to `vA`. They are **concurrent** under version vector comparison.

If:

~~~text
vC = {A:2, B:1}
~~~

then `vC` component-wise dominates both `vA` and `vB`, representing that it has observed progress from both.

### 9.4. Version Vectors Do Not Merge Content Automatically

Version vectors help detect:

- Which version is strictly older.
- Which version causally includes another.
- Which two versions cannot be causally ordered.

Yet when two versions are **concurrent**, the application or engine must still decide:

- Keep multiple siblings?
- Merge fields?
- Apply a winner policy?
- Ask the user to resolve?

Metadata **detects conflicts**; it does not resolve arbitrary business conflicts by itself.

### 9.5. Metadata Overhead

Version vectors grow as the number of actors/writers increases. Real systems use variants or bound metadata by cluster membership/versions. Do not assume simplified JSON illustrations reflect every engine's internal format.

## 10. CRDTs: Designing Merges So Message Order Matters Less

### 10.1. Core Idea

**Conflict-free Replicated Data Types (CRDTs)** are data structures designed so replicas can update independently and merge deterministically toward convergence under defined assumptions.

State-based CRDTs use a **join** (`merge`) operation with three algebraic properties:

1. **Commutative:** \(merge(A,B)=merge(B,A)\).
2. **Associative:** \(merge(merge(A,B),C)=merge(A,merge(B,C))\).
3. **Idempotent:** \(merge(A,A)=A\).

These properties ensure out-of-order or duplicate deliveries still converge to the same final state.

### 10.2. Grow-Only Counter Example

Two replicas keep per-replica counters:

~~~text
Replica A: {A:3, B:0}
Replica B: {A:0, B:5}
~~~

Merge by component-wise max:

~~~text
merge -> {A:3, B:5}
total = 3 + 5 = 8
~~~

If the same state arrives twice, component-wise max yields the same vector. This avoids duplicate deliveries inflating counts under an appropriate CRDT model.

### 10.3. PN-Counter

A **PN-counter** pairs two grow-only structures: P for increments and N for decrements. Value:

\[
value = \sum P_i - \sum N_i.
\]

This works well for certain distributed counters.

**Limitation:** PN-counter convergence does not prevent negative values or enforce “never oversell inventory” when multiple regions decrement concurrently. Hard invariants need separate guards.

### 10.4. Sets With Adds and Removes

A set:

~~~text
Cart = {itemA, itemB}
~~~

If A adds `itemC` and B removes `itemA` while offline, a CRDT set can use metadata to merge under defined semantics.

Whether “add wins over remove” or “remove wins over add” is a design choice. With an **Observed-Remove Set (OR-Set)**, a remove typically removes only add-tags already observed under its model.

Never merge sets via plain set union when DELETE must stick, because union resurrects deleted elements.

### 10.5. CRDTs Are Not Free

Costs include:

- Metadata and add/remove tombstones or tags.
- Protocols for shipping state or operations.
- Safe garbage collection boundaries.
- Recovering nodes after long offline periods.
- Difficulty expressing cross-object invariants.

CRDTs fit data types that decompose and merge meaningfully—**not a magic cure for every business conflict**.

## 11. Event Ordering and Duplicates in Read Models

### 11.1. Out-of-Order Events

Source emits:

~~~text
v10: PRODUCT_UPDATED price=100
v11: PRODUCT_UPDATED price=120
v12: PRODUCT_DELETED
~~~

A search worker might receive:

~~~text
v12 -> v10 -> v11
~~~

If processed in arrival order:

~~~text
DELETE v12
UPSERT v10
UPSERT v11
~~~

the deleted document **resurrects** in search. This is not merely temporary lag; it can leave broken state indefinitely if no newer event ever arrives to fix it.

### 11.2. Version-Aware Projectors

A worker should store the latest applied version:

~~~text
ProjectionMetadata:
  entityId=P101
  lastAppliedVersion=12
  deleted=true
~~~

And reject stale versions 10/11:

~~~text
if incomingVersion <= lastAppliedVersion:
    ignore as stale-or-duplicate
~~~

**Critical condition:** Checking the version and updating projection/metadata must be **atomic or properly coordinated**. If two workers read the same old version and write unconditionally, the worker handling the older event can still win last.

### 11.3. Versions Need Global Ordering per Entity

Never let each worker or region independently generate:

~~~text
Event A: entityVersion=7
Event B: entityVersion=7
~~~

and assume comparing `7` resolves conflicts. Versions must come from an authoritative rule with clear scope; for version vectors or timestamps, comparison rules differ.

### 11.4. Rebuilding from an Older Snapshot

~~~text
t1 Source snapshot: P101 version 10
t2 Source updates P101 version 11
t3 Source deletes P101 version 12
t4 Search index rebuilds from t1 snapshot
~~~

If the rebuild fails to replay v11/v12 events or reconcile against current source state, P101 can reappear.

To converge properly, snapshots need a **watermark**, change streams must replay from that exact point, duplicates/reordering must be handled, and reconciliation should run before shifting traffic to the new index.

## 12. Tombstones: Preventing Deleted Data From Resurrecting

### 12.1. Deletion Is a Mutation

In a multi-replica system:

~~~text
Replica A: K = ACTIVE, version 7
Replica B: K = ACTIVE, version 7
Replica C: K = ACTIVE, version 7
~~~

C goes offline, while A and B receive DELETE version 8:

~~~text
A: TOMBSTONE K, version 8
B: TOMBSTONE K, version 8
C: ACTIVE K, version 7
~~~

If A/B simply **erased all trace of K**, when C returns, C would spread the old ACTIVE copy. A **proof of deletion** must be retained long enough per storage/replication rules.

### 12.2. Cassandra and `gc_grace_seconds`

In Cassandra, tombstones and **`gc_grace_seconds`** govern when deleted data becomes eligible for garbage collection during compaction, alongside other safety conditions.

If a tombstone is purged before an offline replica is repaired, **zombie data / data resurrection** can occur.

Operational parameters to align:

- Maximum duration a node may stay offline.
- Hinted handoff retention limits.
- Whether anti-entropy repair covered the necessary ranges.
- Conditions under which compaction may drop tombstones.
- Whether a long-dead replica should be rebuilt rather than rejoined directly.

Never lower grace periods solely to speed up tombstone scans without ensuring repairs finish safely.

### 12.3. Business Tombstones

In outbox/search projections, storage engines may not retain business tombstones long enough to block late events. Applications can maintain metadata:

~~~json
{
  "entityId": "P101",
  "lastVersion": 12,
  "deleted": true,
  "generation": "G1"
}
~~~~

(Preserving the exact code fence in source: `~~~json ... ~~~` — note source uses `~~~json` on line 692 and `~~~` on line 699, let's keep `~~~`!)
It blocks late UPDATE events for versions 10/11.

### 12.4. ID Reuse and Generations

~~~text
G1: P101 is deleted at version 12.
G2: A new product reuses ID P101.
Late DELETE event from G1 arrives.
~~~

Checking ID alone would delete G2. Avoid reusing IDs or use **generation/epoch** markers and clear ownership rules.

### 12.5. TTL Is Not an Exact Deletion Clock

TTL expires items per engine semantics, while physical cleanup can run asynchronously. If an API must expire tokens on time, check expiration in business/authorization logic rather than relying solely on physical TTL cleanup.

A replica still holding an expired item must never treat it as valid if business rules consider it expired.

## 13. How Do Quorums and Eventual Consistency Relate?

### 13.1. N, W, and R

In a simple quorum model:

- \(N\): number of replicas for the relevant data.
- \(W\): number of replicas required to ACK a write.
- \(R\): number of replicas participating/responding in a read per protocol.

A well-known condition:

\[
W + R > N.
\]

If read and write sets are genuinely subsets of **the same group of N replicas**, this guarantees at least one overlapping replica.

### 13.2. Example With N=3

~~~text
N = 3
W = 2
R = 2

W + R = 4 > 3
~~~

A write ACKed by two replicas and a read across two replicas share at least one overlapping replica in the idealized model.

### 13.3. Intersection Does Not Automatically Guarantee Linearizability

Quorum intersection **is not unconditional proof** that every read always sees the latest version:

- Two writers may write concurrently.
- Replicas may resolve conflicts via timestamps.
- Reads must reconcile and return valid protocol state.
- Topology and replica sets can change during failover/reconfiguration.
- Multi-datacenter setups distinguish local quorum from global quorum.
- Hinted handoff / sloppy quorums in some designs alter set overlap.
- Clock skew or incomplete repairs affect semantics.
- Some engines provide separate serial/linearizable guarantees via consensus/LWT/transactions.

So `W+R>N` is **a useful intersection condition under specific assumptions**, not a guarantee that “every quorum database is strongly consistent.”

### 13.4. Quorums Reduce Stale Reads Without Replacing Repair

Even when quorum reads/writes surface newer mutations, absent replicas still need missing data. For keys never read, read repair alone misses cold data.

**Anti-entropy and mutation propagation** remain essential so all replicas converge, not only actively queried keys.

### 13.5. Quorums Trade Off Availability and Latency

If live replicas drop below W or R, requests fail or time out. Higher consistency levels generally require broader coordination and reduce availability under node outages, depending on the engine.

Do not crank every query to the highest level if most workloads tolerate brief staleness; choose per invariant and UX requirement.

## 14. Eventual, Strong, Causal, and Session Guarantees

### 14.1. Eventual Consistency

Readers may observe stale values after writes, while replicas eventually converge under necessary conditions.

### 14.2. Strong Consistency

“Strong” spans multiple levels and must be pinned down: strong read, linearizable operation, serializable transaction, and snapshot isolation are not identical.

When an API publishes **linearizable reads/writes** within a defined scope, operations must fit a single order respecting real-time precedence of non-overlapping operations. That is stronger than pure eventual consistency.

### 14.3. Read-Your-Writes (RYW)

A user updating their profile and reading back must see at least their own update:

~~~text
Client PUT profile version=12 -> success.
Client GET profile -> must not return version 11 if RYW is promised.
~~~

Plain eventual consistency **does not provide RYW automatically** when reads route to lagging replicas.

### 14.4. Monotonic Reads

Once a session has observed version 12, subsequent reads must not regress to version 11:

~~~text
Read 1: version 12
Read 2: version 11  -> violates monotonic reads.
~~~

A load balancer spreading requests across followers with different lag can cause this without appropriate session routing or tokens.

### 14.5. Monotonic Writes

Mutations from the same client must apply in proper order, rather than a later update getting overwritten by an earlier update arriving late.

### 14.6. Causal Consistency

If mutation B was created after observing A, clients can require B never to appear before its necessary causal dependencies under the system's causal model.

Example:

~~~text
A: Create post.
B: Comment on post after reading A.
~~~

A viewer should not see comment B without seeing post A if the system promises causal consistency in that scope.

### 14.7. User-Experience Needs Table

| Experience | Guarantee to Consider |
|---|---|
| View counts can update slightly late | Eventual may suffice |
| Editing profile must reflect immediately | Read-your-writes |
| Already saw newer state, must not go backward | Monotonic reads |
| Comments must not appear without parent post | Causal ordering/consistency |
| Two users cannot buy the same last seat | Conditional write / transaction / invariant protection |
| Revoked tokens must not be accepted | Auth path with appropriate consistency/revocation |

None of these requirements are satisfied merely by saying “the system uses eventual NoSQL.”

## 15. Implementing Read-Your-Writes on an Eventual System

### 15.1. Reading from Leader or Authoritative Source

Where supported by architecture, post-write reads can route to the leader/primary or a guaranteed-fresh path. Verify commit level and read concern/consistency settings.

### 15.2. Session Affinity

Clients temporarily stick to the replica that accepted the write:

~~~text
Write goes to A.
Recent reads in the same session also go to A.
~~~

This reduces stale reads, yet must handle:

- Replica A failing or being replaced.
- Load balancer rerouting.
- Writes originating from another service.
- Session switching regions.

Affinity is not an unconditional guarantee.

### 15.3. Version Tokens

The write API returns a token representing the committed version:

~~~json
{
  "entityId": "P101",
  "status": "UPDATED",
  "committedVersion": 12
}
~~~

The client sends reads requiring at least that version:

~~~http
GET /products/P101
X-Min-Version: 12
~~~

The service can:

1. Read from a replica that is fresh enough.
2. Wait for a replica to catch up within a deadline.
3. Fall back to the authoritative source.
4. Return an error/retry signal if freshness cannot be met.

This is an **API design pattern**, not a universal HTTP header across every NoSQL store.

### 15.4. Optimistic UI

An app can immediately render user-submitted state in the UI while awaiting server confirmation and sync. This improves perceived responsiveness without solving transactions:

- If the write fails, UI must roll back / resync.
- Never display “payment succeeded” solely from optimistic state.
- Other clients can still read the old version.

### 15.5. Caching and Versioning

Cache-aside can repopulate stale values:

~~~text
t0 Request A reads source version 10.
t1 Request B writes version 11.
t2 Cache invalidation.
t3 Request A SETs cache to version 10.
~~~

If the cache supports version-aware writes, it can reject writing v10 after v11. Simply deleting the cache key once without source coordination risks **re-polluting the cache with stale data**.

## 16. Java Example: Projector Rejecting Stale Events

### 16.1. Versioned Events

An event payload:

~~~json
{
  "eventId": "EVT-1201",
  "entityId": "P101",
  "generation": "G1",
  "version": 12,
  "operation": "UPDATE",
  "payload": {
    "name": "Fountain pen",
    "priceMinor": 120000
  }
}
~~~

Every event must have identity and version following source rules. With concurrent multi-writers, simple per-region integer versions are **insufficient** for global comparison.

### 16.2. Designing a Projector

Java-like pseudocode:

~~~java
record ChangeEvent(
    String eventId,
    String entityId,
    String generation,
    long version,
    boolean deleted,
    String payloadJson
) {}

enum ApplyResult {
    APPLIED,
    STALE_OR_DUPLICATE,
    GENERATION_CONFLICT
}

ApplyResult apply(ChangeEvent incoming) {
    // repository must support CAS/transaction within the same scope
    // for reading/comparing and writing metadata + projection.
    return repository.compareVersionAndApplyAtomically(incoming);
}
~~~

The crux is **`compareVersionAndApplyAtomically`**. A buggy implementation:

~~~java
if (incoming.version() > repository.findVersion(incoming.entityId())) {
    repository.savePayload(incoming);
    repository.saveVersion(incoming.entityId(), incoming.version());
}
~~~

still races if two workers read the old version and write out of order.

### 16.3. Atomic Apply Pseudocode

~~~text
apply(event):
    atomic transaction/conditional mutation:
        current = getProjectionMetadata(event.entityId)

        if current.generation != event.generation:
            followExplicitGenerationPolicy()

        if event.version <= current.lastAppliedVersion:
            return STALE_OR_DUPLICATE

        if event.operation == DELETE:
            deleteVisiblePayload()
            retainMinimalTombstone(event.version)
        else:
            upsertPayload(event.payload)
            saveLastAppliedVersion(event.version)

    return APPLIED
~~~

If payload lives in a search engine while version metadata lives in a separate database, they **do not automatically share a transaction**. Use the search engine's conditional/versioned write support or appropriate serialization/reconciliation rather than mistaking the pseudocode above for a real cross-system transaction.

### 16.4. Idempotency

Event `EVT-1201` may be delivered twice. Consumers must detect duplicates via `eventId` or `version`/`generation` per operation semantics.

For a SET like “price=120.000 at v12,” replays can be guarded by version. For **INCREMENT `salesCount`**, per-event deduplication or appropriate CRDT/counter semantics are vital to avoid double counting.

### 16.5. Ordering Within a Partition / Event Stream

An event bus may guarantee ordering **per partition/key** without global ordering across all partitions. Assign events of the same entity to a consistent routing key to minimize reordering.

However, event ordering does not replace duplicate handling or consumer recovery from older checkpoints.

## 17. Eventual Consistency Across Multiple Records Is Not a Transaction

### 17.1. Two Items Updated Separately

~~~text
Order O101.status = PAID
Payment P101.status = CAPTURED
~~~

A projection may receive the Order event before the Payment event:

~~~text
t1: Order read model -> PAID
t2: Payment read model -> PENDING
t3: Payment event arrives -> CAPTURED
~~~

Both projections eventually converge, yet during t1–t3 readers see **mixed state**.

### 17.2. Atomic Commit at the Source Does Not Create Atomic Visibility in Projections

Even if Order and Payment updated inside one ACID transaction at the source, two independent projectors can apply the two halves at different times.

If a dashboard needs a logically consistent snapshot:

- Use a combined projection receiving the same transaction/event version.
- Publish new projection views by watermark once all parts arrive.
- Read directly from the transactional source for sensitive actions.
- Use snapshot/versioned reads supported by the store.

### 17.3. Monotonic Aggregates

A daily revenue dashboard may lag. Using a naive “latest event version” across multiple shards incrementing versions independently produces invalid comparisons. Use per-partition watermarks, logical clocks, transaction log positions, or well-defined aggregation rules.

### 17.4. Do Not Infer Global Snapshots from Independent Replicas

Each key eventually converging does not mean the system provides **one consistent point-in-time snapshot across all keys**. That is a stronger guarantee involving transactions, snapshot isolation, or causal consistency.

## 18. Cassandra/ScyllaDB: Latest State and Anti-Entropy

### 18.1. Replication Factor and Consistency Levels

A Cassandra table with `RF=3` stores each partition on three replicas. Depending on read/write consistency levels, the coordinator acknowledges once a subset of replicas responds.

~~~text
RF=3
Write at ONE:
  One replica acknowledges.
  Other replicas may update later.

Read at ONE:
  May read a lagging replica.
~~~

Conceptual illustration—always check exact configuration and version contracts.

### 18.2. Timestamps and Conflict Resolution

Cassandra uses mutation timestamps when reconciling cells, with additional rules for tombstones and timestamp ties.

Therefore:

- “Reached the coordinator last” does not necessarily win.
- Skewed/wrong timestamps can let older mutations win.
- Updating multiple cells independently is not a serializable multi-partition transaction.

### 18.3. Read Repair and Scheduled Repairs

Reads can trigger repair of discrepancies, yet periodic anti-entropy repairs remain essential to synchronize **partitions that are rarely queried**.

When a node returns after a long outage, do not assume all tombstones are intact for it to catch up cleanly. Check repair policies, `gc_grace_seconds`, and node-rebuild procedures.

### 18.4. LWT for Decisions Requiring Stronger Than Eventual

If two clients race for the same username:

~~~sql
INSERT INTO usernames_by_tenant (
    tenant_id, username_canonical, user_id
) VALUES (
    'T17', 'alice', 550e8400-e29b-41d4-a716-446655440001
) IF NOT EXISTS;
~~~

uses a **lightweight transaction** within supported scope to protect create-if-absent. This illustrates choosing stronger guarantees where invariants forbid two winners.

Never read at ONE followed by a regular INSERT when unique ownership is required.

## 19. MongoDB: Secondary Lag, Write Concern, and Read Concern

### 19.1. Primary and Secondaries

In a MongoDB replica set, the primary handles writes and secondaries replicate/apply changes per replication mechanics.

Reading from a secondary can lag behind the primary:

~~~text
Primary:   profile version 12
Secondary: profile version 11
~~~

Lag varies with load and node health.

### 19.2. Majority Write Concern

A write with majority write concern is acknowledged per MongoDB's replication/durability definition for the deployment. That reduces rollback risks compared to weaker write concerns.

**However, a majority write does not mean every secondary has caught up, nor that querying any node gives read-your-writes.**

### 19.3. Read Concern and Causal Sessions

MongoDB provides read concerns and causally consistent sessions under supported conditions. To achieve RYW/monotonic reads, align read preference, write concern, read concern, and session tokens rather than enabling secondary reads and assuming clients always see their writes.

### 19.4. Change Streams Are a Separate Pipeline

If dashboards/search build from a MongoDB change stream, that layer adds its own **consumer lag and oplog retention**. Secondaries converging **does not prove** external projections are caught up.

## 20. DynamoDB: Strong Reads, Eventual GSIs, and Global Tables

### 20.1. Eventual Reads vs. Strongly Consistent Reads

DynamoDB offers strongly consistent reads within supported scopes, such as single-region base-table reads. Many access paths default to eventually consistent reads.

An eventual query can return stale data after a write.

### 20.2. Global Secondary Indexes

**GSIs** update asynchronously and support only eventually consistent reads. Thus:

~~~text
PutItem to base table -> success.
Query GSI immediately -> may not see the new item yet.
~~~

If an API queries a GSI to check “email not taken” and then creates the user, it risks races and stale reads. Enforce uniqueness via primary keys, conditional writes, or appropriate transaction claims.

### 20.3. Global Tables

DynamoDB Global Tables offer modes with different guarantees depending on configuration/features, including multi-Region eventual replication and stronger consistency options under supported conditions.

Under **multi-Region eventual replication**, two regions can accept concurrent updates to the same item before converging. That mode's conflict-resolution rules govern final state; do not assume local transactions or local conditional writes produce global serializability in every configuration.

### 20.4. TTL Does Not Clean Up Instantly Either

Items past `expiresAt` can remain readable until background TTL deletion runs. For tokens/permissions, verify expiration timestamps in business logic rather than treating physical presence as active authorization.

### 20.5. DynamoDB Streams and Projectors

Streams can feed caches/search. Workers must handle checkpoints, duplicates, retries, retention, and ordering within the stream's documented scope. Never assume every downstream target processes stream events exactly once automatically.

## 21. Redis: Asynchronous Replication and Convergent Caches

### 21.1. Primary–Replica

In typical Redis deployments, replicas receive changes asynchronously from the primary. Right after a SET:

~~~text
Primary K=v2
Replica K=v1
~~~

Replica reads may be stale until synced. Failover and persistence also govern durability of ACKed mutations depending on setup.

### 21.2. WAIT Does Not Replace All Guarantees

Redis provides commands like `WAIT` to await replication acknowledgment from some replicas within supported command scope. However, **replica ACKs do not equal a durable consensus transaction or linearizable cluster failover**.

To prevent overselling or double-granting access, use primitives/sources whose contract actually covers that invariant.

### 21.3. Cache Invalidation

Good cache design requires:

- Identifying the source of truth.
- Invalidating or updating the exact keys.
- Blocking stale events from resurrecting old cache values.
- Treating TTL as a secondary safeguard, not a substitute for version conditions.
- Defining fallback behavior when cache is slow or unavailable.

### 21.4. Negative Caches and Tombstones

If a user is deleted, a negative cache can block requests from reloading old data. Yet you still need versions/generations or deletion gates on the serving path to prevent races where another worker populates the cache from a pre-delete snapshot.

## 22. Search Indexes: Eventual Projections Differ from Replicated Sources

### 22.1. Pipeline

~~~text
Source commit v12
   |
   v
CDC/Outbox v12
   |
   v
Indexer processes v12
   |
   v
Search engine accepts update
   |
   v
Refresh -> search query observes v12
~~~

An indexer receiving an update does not make queries see it immediately; engines like Elasticsearch/OpenSearch have explicit **refresh** intervals.

### 22.2. Two Kinds of Lag

**Replication/ingestion lag:** from source commit until the worker/search write path applies the mutation.

**Search visibility lag:** from search write ACK until queries observe the change after refresh.

End-to-end search delay includes both.

### 22.3. Search and Source May Use Different Representations

Source table stores:

~~~json
{"productId":"P101","priceMinor":120000,"status":"ACTIVE"}
~~~

Search document may enrich:

~~~json
{
  "productId": "P101",
  "searchText": "fountain pen",
  "priceBucket": "100k-200k",
  "status": "ACTIVE"
}
~~~

Convergence means the search document reflects **the correct projection** of source v12, not byte-for-byte equality.

### 22.4. Search–Hydrate–Validate

When price and inventory must be exact at checkout:

1. Search returns candidate product IDs by keyword.
2. API hydrates current details from the authoritative source.
3. Checkout validates sellability, stock, and price at transaction time.

Eventual search results should be treated as **candidates**, never as final proof for strict invariants.

## 23. Convergence Conditions in Multi-Layer Systems

A platform has:

~~~text
Operational NoSQL
   |
   +--> Cross-region replicas
   +--> Cache
   +--> Search
   +--> Analytics
   +--> Notifications
~~~

To say the system “converged” for users, define **the scope**:

- Source replicas hold the same version/state per rules.
- Caches no longer serve stale entries.
- Search reflects the new projection after refresh.
- Analytics reflects events up to a watermark or aggregation window.
- Notifications are external side effects; they cannot simply “converge” by resending if already sent twice.

**A system can be converged at the database layer while still unconverged at the user-facing API layer.**

### 23.1. Dependency Graph

~~~mermaid
flowchart TD
    A["Commit at source"] --> B["Cluster replicas"]
    A --> C["Outbox/CDC"]
    C --> D["Event bus"]
    D --> E["Search index"]
    D --> F["Cache invalidation"]
    D --> G["Analytics projection"]
    B --> H["API read path"]
    E --> H
    F --> H
    G --> I["Dashboard"]
~~~

On a read path combining multiple sources, freshness is bounded by **the required dependencies for that feature**, not whichever component has the lowest replication lag.

### 23.2. Do Not Wait on Every Component for Every Operation

An order-creation API can wait for the source transaction without waiting for analytics dashboards or emails before responding. Meanwhile, an auth API must verify access permissions with higher consistency.

The goal is **classifying consistency needs per operation**, rather than forcing maximum strength or weakest eventual everywhere.

## 24. Distinguishing Consistency, Availability, and Partition Tolerance

### 24.1. Network Partitions Force Hard Choices

If two regions lose connectivity, the system must decide:

- Keep accepting potentially conflicting writes?
- Reject certain mutations to preserve invariants?
- Serve only stale reads?

Choices depend on the contract. No single “eventual” flag avoids all trade-offs.

### 24.2. CAP Must Be Scoped

During a network partition, a system cannot simultaneously guarantee timely non-error responses on all sides **and** maintain strong consistency such as linearizability over the same conflicting data.

Yet do not oversimplify by labeling every NoSQL store “AP” and every SQL store “CP.” One product offers multiple consistency levels, replication modes, and transactions; each operation class can choose a different trade-off.

### 24.3. Eventual Does Not Mean Always Available

An eventual system can still reject writes due to:

- Too few live replicas.
- Write quorum unreachable.
- Full disks, throttling, or overload.
- Ongoing leader election.
- Inability to persist data durably per contract.

A consistency model does not guarantee availability under every fault.

### 24.4. Strong Does Not Mean Never Slow—Nor Always Stale-Free Without Cost

A strong system may wait on coordination or time out during network faults. Stronger guarantees entail specific latency/availability costs. Choose based on **the business consequence of stale data**, not average latency alone.

## 25. Distinguishing “Stale Allowed” from “Stale Forbidden”

| Data / Feature | Example | Can Use Eventual? | Condition |
|---|---|---|---|
| View counts | Delayed count updates | Usually yes | Tolerates lag + deduplication |
| Search product listings | Search slightly behind edits | Usually yes | Re-validate price/stock at checkout |
| Profile page after edit | User expects to see own change | Yes, with RYW | Session token / leader read / optimistic UI with rollback |
| Summary dashboard | Revenue with lagging watermark | Usually yes | Display “updated as of” and reconcile |
| Booking the last seat | No double-booked seat | Eventual alone is insufficient | Conditional reservation / transaction |
| Money transfer | Balances stay conserved | Eventual projections may assist | Invariants enforced in ledger transactions |
| Permission revocation | Locked user/token | Must not rely on stale cache | Authoritative check / revocation path |
| Unique username | Single owner | Not eventual search/GSI alone | Unique index / conditional claim |
| Personal data deletion | Never serve deleted profiles | Eventual projections need gates | Block read paths, deletion workflow |

**Rule:** Display replicas may lag, yet a lagging replica must never serve as **the decision authority for transactions or permissions** when invariants require fresh data.

## 26. Measuring Convergence Time in Production

### 26.1. Replication Lag

A basic metric:

\[
\text{ReplicationLag}
= t_{\text{replica applied mutation}}
- t_{\text{source commit}}.
\]

For systems with log positions or sequence numbers, measure the distance between the source's committed position and the replica's replayed position.

Do not look solely at **network latency**, because consumers can suffer processing backlogs, slow disks, or retry loops.

### 26.2. Visibility Lag

For search/dashboards:

\[
\text{VisibilityLag}
= t_{\text{first observable correct result}}
- t_{\text{source commit}}.
\]

If an event reached a worker yet is not query-visible until refresh, `consumer lag=0` **is insufficient** to represent user experience.

### 26.3. Convergence Delay

For a mutation at version `v`:

\[
\text{ConvergenceDelay}(v)
= t_{\text{all in-scope replicas reflect v}}
- t_{\text{commit}(v)}.
\]

In practice it is hard to observe all replicas instantaneously, especially under continuous writes. Use watermarks, health checks, reconciliation, and synthetic probes. Clearly define **in-scope replicas**: active serving nodes, regions, read models, or offline stores too.

### 26.4. SLOs Are Not the Definition of Eventual Consistency

Example operational targets:

~~~text
99% of product search updates visible within 5 seconds.
99.9% of cache invalidations applied within 2 seconds.
No revoked permissions served after revocation gate completes.
Remaining deletion jobs tracked and reconciled.
~~~

These are **self-defined SLO examples**, not built-in guarantees from Cassandra, DynamoDB, or a search engine. A system can breach an SLO while still satisfying eventual consistency, or suffer a severe outage where convergence conditions no longer hold.

### 26.5. Metrics to Combine

| Metric | Meaning |
|---|---|
| Source commit rate | Rate of incoming mutations |
| Replica apply lag / log offset lag | How many changes a replica trails behind |
| Oldest unapplied mutation age | Longest-stuck work item |
| Anti-entropy repair backlog | Unreconciled divergence |
| Number of stale replicas | Count of lagging replicas |
| Conflict count / resolution type | Frequency of concurrent writes and outcomes |
| LWW overwrite count | Risk of lost updates |
| Tombstone/TTL metrics | Risk of data resurrection |
| Outbox/CDC consumer lag | Lagging projections |
| DLQ/retry count | Events failing processing |
| Reconciliation mismatch count | Copies diverging from source |
| p95/p99 visibility lag | End-user-observable delay |
| RYW violation rate | Users missing their own writes |
| Region failover/rejoin health | Recovery and convergence readiness |

### 26.6. Watermarks

A projector can publish:

~~~text
Source committed through eventId=1200.
Search processed through eventId=1180.
Analytics processed through eventId=1175.
~~~

Yet an **auto-incrementing `eventId` is not a valid watermark** if events span multiple partitions without a global total order. Use per-partition log offsets/sequences or vector watermarks covering all shards.

### 26.7. Version/Hash Reconciliation

A reconciliation job can compare:

~~~text
Source  P101: version=12, hash=H12
Search  P101: version=11, hash=H11
~~~

and proactively rebuild P101. Compute hashes over **matching projected fields**, not raw JSON across systems with different schemas.

## 27. When a Replica Fails for a Long Time: Do Not Just Resume Reading Logs

### 27.1. Node Offline for Days

~~~text
Day 1: Node C goes offline.
Day 2: K updated to v10.
Day 3: K deleted at v11.
Day 4: Old WAL/hints or changelogs expire retention.
Day 10: C rejoins with K at v9.
~~~

Without v10/v11 history or deletion proofs for repair, C cannot simply “catch up” by reading whatever log remains.

### 27.2. When Is a Rebuild Required?

Depending on engine:

- Offline duration exceeded safety thresholds.
- Replica has an unresumable log gap.
- SSTables/tombstones were GCed per policy.
- Membership/topology changed.
- Data corruption or incompatible snapshots occurred.

In these cases, **replace or rebuild the node from a healthy source** via official procedures.

### 27.3. Never Reattach an Old Node Carelessly

In Cassandra or leaderless systems, rejoining a long-stale node without following repair/rebuild rules risks zombie data or corrupt reads. Likewise, projection workers resuming from ancient checkpoints may fail or miss deletions.

**Replica recovery is part of the convergence conditions**, not just restarting a process.

## 28. Convergence Flow and Failure Points

~~~mermaid
flowchart TD
    A["New mutation accepted"] --> B{"Mutation durable enough?"}
    B -- "No" --> X["Risk of losing ACKed write"]
    B -- "Yes" --> C["Replication / Event log"]
    C --> D{"Replicas received everything?"}
    D -- "Not yet" --> E["Retry, handoff, anti-entropy, or rebuild"]
    E --> D
    D -- "Yes" --> F{"Concurrent writes?"}
    F -- "Yes" --> G["Conflict resolution / merge rules"]
    F -- "No" --> H["Apply source state"]
    G --> H
    H --> I{"Tombstones/causal metadata intact?"}
    I -- "No" --> Y["Risk of resurrection or lost updates"]
    I -- "Yes" --> J["Replicas converge within scope"]
    J --> K["Projection/cache/search visible per SLO"]
~~~

This diagram illustrates the required conditions. Not every engine has identical components—for instance, consensus systems confirm and replicate state differently than anti-entropy engines.

The common principle is **you cannot skip a critical stage and still expect proper convergence** merely by labeling the system “eventually consistent.”

## 29. Testing Convergence: Do Not Test Only Under Healthy Networks

### 29.1. Replication Lag Tests

1. Write K version 1 then version 2.
2. Immediately read from each replica within supported scope.
3. Record observed versions and convergence timestamps.
4. Repeat under load and varied item types/sizes.

The goal is measuring **staleness distribution**, not demanding every read return version 2 under an eventual contract.

### 29.2. Network Partition Tests

Simulate isolated nodes/regions in a test environment:

~~~text
Before partition: A=B=C, K=v1
During partition: A receives K=v2, B/C do not
After recovery: check repair and final K
~~~

For multi-writer systems, also test two concurrent mutations on the same key.

### 29.3. Concurrent Write Tests

~~~text
Writer A: set field x=10
Writer B: set field y=20
~~~

Observe:

- Do all replicas eventually hold identical documents?
- Did whole-document overwrites cause lost updates?
- What is the documented merge rule?
- Do clients receive conflicts or lose edits silently?

### 29.4. Delete During Replica Outage Tests

1. Take one replica out of the cluster per test procedure.
2. DELETE K on the remaining replicas.
3. Rejoin the node both before and after simulated retention boundaries.
4. Check tombstones, repair, data resurrection, and safeguards preventing stale reads.

**Never run destructive fault injection on production** without an approved plan and recovery path.

### 29.5. Consumer Crash Tests

~~~text
Worker receives event v11.
Worker writes projection.
Worker crashes before saving checkpoint.
Worker restarts and redelivers v11.
~~~

The result must avoid duplicate side effects. For INCREMENT events, deduplicate; for versioned SETs, verify version checks.

### 29.6. Reordering Tests

Feed a projector:

~~~text
v12 DELETE
v10 UPDATE
v11 UPDATE
~~~

Ensure v10/v11 never resurrect the deleted record. If `entityId` can be reused in a new generation, also test late DELETE events from the prior generation.

### 29.7. Snapshot Restore Tests

Restore a snapshot taken before a DELETE, then verify deletion-ledger replay and search/cache rebuilds. If deleted items reappear in production paths, the restore procedure failed to preserve delete decisions.

### 29.8. RYW and Monotonic Reads Tests

Within one session:

~~~text
PUT K=v2 -> ACK
GET K -> v2
GET K -> v1  (forbidden if monotonic reads are promised)
~~~

Run across load balancers, regions, and failovers to verify session tokens/routing genuinely enforce the promised scope.

## 30. Common Misconceptions

| Misconception | Why It Is Wrong | Right Direction |
|---|---|---|
| Eventual means replicas match after exactly 1 second | The model defines no default time bound | Define explicit SLOs / lag targets |
| Eventual means arbitrary results forever are fine | Conditional convergence is the core property | State assumptions and verify convergence |
| One PUT ACK means every replica already has it | ACK depends on write concern / consistency level | Read the write ACK contract |
| Having a log means consumers never miss events | Logs have retention and workers can lag out | Use snapshots / backfill / reconciliation |
| Quorum W+R>N is always linearizable | Missing assumptions on membership, conflicts, topology | Inspect real consistency levels and protocols |
| A strong read before INSERT prevents two writers from colliding | Both strong reads can see absent | Use atomic conditional creates / unique constraints |
| LWW means the last physical write wins | Clocks skew and rules differ | Understand clocks, ordering, and tiebreakers |
| Equal replicas mean no updates were lost | LWW can discard a concurrent mutation | Use CAS, transactions, or proper merges |
| Version vectors resolve conflicts automatically | They only detect causality/concurrency | Define merge/resolution policies |
| CRDTs protect every invariant | Convergence does not enforce non-negative balances | Guard hard invariants separately |
| Read repair syncs every key | Only affects queried read paths | Schedule full anti-entropy/repairs |
| Hinted handoff replaces repair forever | Hints expire after retention limits | Maintain repair/rebuild schedules |
| Purging tombstones aggressively is harmless savings | Old replicas can resurrect deleted data | Align GC, repair, and grace periods |
| Expired TTL means purged everywhere | Cleanup, storage, and backups have separate lifecycles | Distinguish expiry from physical purge |
| RYW comes free with eventual consistency | Reads can route to lagging replicas | Use version tokens, leader reads, or sessions |
| Source transactions update GSIs/search atomically | Eventual projections run on separate pipelines | Use watermarks or source fallbacks |
| Consumer lag=0 means search is visible | Search refresh can still lag | Measure end-to-end visibility |
| Same version number always means same state | Versions may not be globally unique | Define authoritative version/generation sources |
| Bringing a replica back online fixes it automatically | Logs or tombstones may be gone | Follow engine-specific repair/rebuild steps |
| Eventual systems are always available | Quorums, full disks, overload, failovers still block | Evaluate availability separately |
| One node reading right proves all replicas converged | Other nodes may still lag | Probe, monitor, and reconcile across scope |
| Converged replicas mean valid business invariants | Replicas can converge on an oversold state | Enforce invariants via transactions/CAS |

## 31. Practice Exercises

### Exercise 1. Describing Eventual Consistency

Record K behaves as:

~~~text
T0: A=B=C=v1.
T1: A receives v2.
T2: A=v2, B=v1, C=v1.
T3: B=v2, C=v1.
T4: A=B=C=v2.
~~~

1. Which interval exhibits stale reads?
2. At T2, does a GET returning `v1` necessarily violate an eventual contract?
3. What does T4 demonstrate?
4. If C disconnects permanently and is never replaced, can we claim all replicas converged?
5. What changes if a writer continuously produces v3, v4, v5?

### Exercise 2. Conditions for Convergence

List at least five necessary conditions for replicas to eventually converge to a valid state.

**Hint:** Consider durability, network, replica health, retry/repair, conflict resolution, and tombstones.

### Exercise 3. LWW With Clock Skew

~~~text
Real time:
  A updates name="An" at 10:00:01.
  B updates name="Anna" at 10:00:02.

Timestamps:
  A=10:00:05 due to fast clock.
  B=10:00:02.
~~~

1. If largest timestamp wins, what is the final value?
2. Why does that not match “the last person who edited”?
3. If the name must not suffer lost updates, what mechanism should be used?
4. If both timestamps tie, what must the system define so every replica picks the same result?

### Exercise 4. Version Vectors

Given:

~~~text
V1 = {A:3, B:1}
V2 = {A:2, B:2}
V3 = {A:3, B:2}
~~~

1. Are V1 and V2 in a dominates relation or concurrent?
2. How does V3 compare to V1 and V2?
3. If V1 and V2 hold different profile values, does the version vector pick a winner automatically?
4. Propose a reasonable merge policy or conflict workflow.

### Exercise 5. Quorums

Suppose a system has `N=5, W=3, R=3`.

1. Does `W+R>N` hold?
2. What is the minimum replica overlap between read and write sets in a shared-N model?
3. Why is the formula insufficient to prove serializable transactions or linearizable reads in all cases?
4. If regions use only local quorums while writing concurrently in two regions, what issues must be examined?

### Exercise 6. DELETE and Zombie Data

~~~text
A/B receive tombstone for K version 9.
C is offline holding K version 8.
Tombstone on A/B is purged before C is repaired.
C rejoins days later.
~~~

1. How can K resurrect?
2. What roles do `gc_grace_seconds` and anti-entropy repair play?
3. Why does hinted handoff not cover every case?
4. If the application has a search index and late UPDATE events, what mechanism must the projector implement?

### Exercise 7. Read-Your-Writes

A user updates their avatar and immediately calls `GET profile` through a load balancer. The PUT is ACKed, yet GET hits a lagging follower.

1. Is pure eventual consistency violated?
2. What is the user experience?
3. Propose at least three ways to provide RYW.
4. If all mechanisms temporarily fail to meet the required freshness, what should the API do rather than silently returning stale data while claiming RYW?

### Exercise 8. DynamoDB Eventual GSIs

An app writes an item with an email into the base table, then queries an email GSI to decide whether the email is a duplicate.

1. Why does not finding the item in the GSI fail to prove the email is unused?
2. Design a claim item keyed by `tenant+email`.
3. State the conditional write required.
4. When creating both the claim and user profile must succeed together, which transaction API can be used?
5. If two eventual regions accept concurrent writes, what additional condition is needed for global uniqueness?

### Exercise 9. Out-of-Order Search Projection

Source emits:

~~~text
v11: Product updated.
v12: Product deleted.
~~~

Search worker receives v12 first and v11 second.

1. What happens if it blindly upserts v11?
2. Design tombstone and version checks.
3. Compare consumer lag and search visibility lag.
4. When rebuilding the index from a snapshot prior to v12, what steps prevent resurrecting the product?

### Exercise 10. Separating Lag-Tolerant Data from Strong Invariants

An application handles:

- Post view counts.
- Total revenue dashboard.
- Product prices shown in search.
- Final price at checkout.
- Booking the last seat.
- Login permission revocation.

Choose a consistency strategy for each case. State which can be eventual, which require source checks, conditional writes, or transactions, and why.

### Exercise 11. CRDT Counters

A two-replica G-counter holds:

~~~text
A = {A:5, B:0}
B = {A:0, B:7}
~~~

1. What vector results from component-wise max merge?
2. What is the merged total?
3. If A receives B's state a second time, does the total inflate wrongly?
4. Why does a G-counter not solve keeping inventory non-negative?

### Exercise 12. Repair Backlogs

A system processes new mutations faster than a follower can sync for several hours.

1. Does eventual consistency specify when the follower will catch up?
2. Which metrics should be monitored?
3. If the changelog exceeds retention before the follower catches up, what must happen?
4. If an SLO requires “99% visible within 5 seconds,” which components must end-to-end measurement cover?

### Exercise 13. Fault-Injection Testing

Design a test plan:

~~~text
3 replicas, 2 writers, 1 search read model.
One replica goes offline during WRITE and DELETE.
Two writers update the same key.
Search worker restarts and replays events.
~~~

Include:

- Conditions under which the replica may rejoin.
- How newer vs. older updates are distinguished.
- How DELETE resurrection is prevented.
- How convergence is observed.
- Expectations for RYW and replica reads.
- Behavior when logs no longer suffice for replay.
- Which business invariants must never rely solely on eventual consistency.

## 32. Summary

**Eventual consistency** does not mean “stale data is always fine” or “the database magically fixes itself.” It states that **once new updates cease and necessary conditions hold, replicas eventually converge to the same state under the system's rules**.

To rely on that safely, you need:

1. **Protect ACKed mutations:** appropriate durability/replication contracts so changes are not lost before syncing.
2. **Deliver or recover missing changes:** network recovery, live replicas, retries/handoff/anti-entropy, or full rebuilds when logs expire.
3. **Resolve concurrent writes deterministically:** LWW/sequences, version vectors with conflict policies, CRDTs, or source serialization.
4. **Preserve deletes and versions:** tombstones, TTLs, generations, and repairs must prevent stale data from resurrecting.
5. **Do not mistake convergence for isolation or invariants:** replicas can converge on lost updates, oversells, or invalid business states.
6. **Choose guarantees per feature:** eventual for lag-tolerant search/dashboards; read-your-writes for immediate user edits; conditional writes/transactions for uniqueness, inventory, payments, and permissions.
7. **Measure lag and reconcile within scope:** replication lag, visibility lag, conflict counts, repair backlogs, RYW violations, deletion drift, and projection watermarks.

The design question to ask is not merely **“Does this store have eventual consistency?”**, but:

> **“If every writer stopped right now, do all participating replicas have enough preserved data, transport mechanisms, and deterministic conflict-resolution rules to eventually reach the same valid state—and while convergence is still in flight, which business operations must still be protected?”**
