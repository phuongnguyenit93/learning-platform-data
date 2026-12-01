# Designing Convergence Test Cases and Limits of Conflict Resolution Mechanisms

## 1. Opening Problem: Replicas Are Identical, Yet the Result Is Wrong

An application stores a favorites list across two geographic regions. Users can edit the list while offline, and their devices later sync back to the NoSQL system.

~~~text
Initially:
  Region A: favorites = {book}
  Region B: favorites = {book}

Connectivity between regions is lost.

Device at A:
  add camera
  A: {book, camera}

Device at B:
  add laptop
  B: {book, laptop}

Connectivity recovers.
~~~

If the conflict resolution mechanism simply applies **last-write-wins (LWW)** to the entire document, all replicas may end up holding `{book, laptop}`. The system **has converged** because both sides are identical, yet the addition of `camera` was lost relative to user intent.

An even more dangerous case is inventory stock:

~~~text
Initially available=1 in both regions.

Region A: reads available=1 -> confirms Order A.
Region B: reads available=1 -> confirms Order B.

After synchronization, policy selects available=0 on every replica.
~~~

Here too, all replicas **converge to `available=0`**, yet **two orders were confirmed for a single item**. Checking only whether "all replicas match" is insufficient.

This lesson belongs to the **NoSQL Database** module, **Conflict Resolution and Synchronization** chapter, directly covering **Designing Convergence Test Cases and Limits of Conflict Resolution Mechanisms**. The goal is to write **tests with explicit oracles, fault models, and business invariants**, rather than waiting for replication lag to hit 0 and reporting success.

### Learning Objectives

After this lesson, you will be able to:

1. Distinguish **conflict detection**, **conflict resolution**, **replication**, and **convergence**.
2. Understand **eventual convergence**, **strong eventual consistency (SEC)**, and the assumptions required for a test to be meaningful.
3. Choose oracles for **final values**, **causal order**, **business invariants**, and **convergence latency**.
4. Verify the algebraic properties **commutativity, associativity, and idempotence** of merges.
5. Design tests for **concurrent writes**, offline clients, retries/duplicates, reordered delivery, and partitions.
6. Test LWW, version vectors, sibling resolution, custom merges, and CRDTs according to their respective semantics.
7. Identify **clock skew**, tombstone/TTL issues, delete resurrection, and lagging anti-entropy.
8. Distinguish convergence of **source data** from caches, search indexes, secondary indexes, or materialized views.
9. Build staging/fault-injection matrices, telemetry, and operational runbooks.
10. Write Java/JUnit tests that reproduce order-independent outcomes and verify invariants.

---

## 2. Define Before Testing: What Is a "Conflict"?

In a distributed system, a **conflict** typically arises when multiple changes modify the same logical object while lacking sufficient information to establish or coordinate an authoritative order.

Example:

~~~text
Replica A: update profile.phone = "090..."
Replica B: update profile.phone = "091..."

Both changes occur while A and B cannot communicate.
~~~

Not every concurrent modification should be treated as an "error". Concurrent updates may:

- Modify disjoint fields, allowing a merge.
- Add elements to a set, allowing a union.
- Write the same value, making them idempotent.
- Write conflicting values, forcing selection of one or retention of both.
- Perform two individually valid actions whose combination violates an invariant.
- Update different documents where the business workflow requires a joint transaction.

### 2.1. Four Distinct Layers

| Layer | Core Question | Example |
|---|---|---|
| Replication | Which replicas receive the changes? | Has A sent deltas to B yet? |
| Conflict detection | Does the system know two changes are concurrent? | Do version vectors indicate concurrency? |
| Conflict resolution | How does the system handle diverging changes? | LWW, set merge, application reconciliation |
| Convergence | Do replicas eventually reach the same state? | A/B/C all hold the same value set |
| Business correctness | Are the final state and side effects valid? | No overselling tickets, no double-charging |

A system can **replicate completely** yet merge incorrectly; it can **merge technically correctly** yet produce an invalid business state; or it can produce identical final values while its read/write history violates stronger consistency guarantees.

### 2.2. "Latest" Must Be Explicitly Defined

Latest according to:

- Real time between invocation and response?
- Server timestamp?
- Client timestamp?
- Lamport/logical sequence?
- Version under a leader?
- Causal order?
- Business rules (e.g., status `CANCELLED` must never revert to `PAID`)?

These definitions are not equivalent. A test that does not specify what "latest" means cannot define an accurate oracle.

---

## 3. Convergence, Eventual Consistency, and SEC

### 3.1. Eventual Convergence

In an asynchronous replication model, if all relevant updates are reliably propagated, the system stops receiving new writes, and sufficient synchronization time/capacity exists, replicas within the scope gradually reach equivalent states.

Saying "eventually" does not mean "within exactly 100 ms". Distinguish a **theoretical conditional guarantee** from a **measurable convergence-time SLO**.

### 3.2. Strong Eventual Consistency (SEC)

In SEC models commonly used when discussing CRDTs, a key property is: **replicas that have received the same set of valid updates have equivalent states**, regardless of delivery order, within the algorithm's assumptions.

Do not assume every eventually consistent NoSQL store satisfies SEC. A clock-based LWW policy, a non-deterministic custom merge, or a buggy deduplication pipeline can violate those properties.

### 3.3. Equal State Is Not a Single Concept

Two replicas may differ in internal metadata while being observably equivalent:

~~~text
Replica A:
  value = {book, camera}
  metadata: vector/version history X

Replica B:
  value = {book, camera}
  metadata: compacted history Y
~~~

Depending on the contract, tests may compare:

1. Canonicalized **user-visible values**.
2. **Logical state** including tombstones/versions to ensure no future divergence.
3. **Quorum/committed history** in leader-based systems.
4. **Downstream read models** against their own watermarks.

**Comparing only JSON payloads can overlook tombstone/version discrepancies that trigger bugs later.**

### 3.4. Boundary Assumptions

When any of the following hold:

- A partition never heals.
- A replica lacks source data after log expiration.
- Events are lost in a stream.
- An old node overwrites state invalidly.
- Tombstones are garbage-collected too early.
- Continuous writes arrive with no quiescence point in the test.

then claiming "all replicas will converge in finite time" is invalid. Tests must explicitly record when **writes stop**, when the network heals, and whether synchronization preconditions hold.

---

## 4. Defining the Oracle: What Must the Test Answer?

A good test case is not just inputs plus a sleep; it specifies:

- **Setup:** initial state, schema, topology, replica membership.
- **History:** operations with invocation and response times.
- **Fault schedule:** network partitions, crashes, delays, reordering, duplicates.
- **Resolution policy:** rules determining the final state.
- **Convergence trigger:** network heal, engine-specific anti-entropy/repair.
- **Oracle:** pass/fail criteria.
- **Observation points:** key/replica/region, read mode, and timestamp/watermark.
- **Timeout:** test wait bound, distinct from theoretical guarantees.
- **Cleanup:** ensuring no leftover fault state contaminates subsequent tests.

### 4.1. Three Independent Oracle Categories

| Oracle | Assertion Example | Limitation |
|---|---|---|
| **Convergence** | All replicas return the same logical value after repair | Does not prove business validity |
| **Intent preservation** | Two concurrent user additions are both present | Not every policy preserves both |
| **Business invariant** | Total confirmed seats never exceed capacity | Aggregate merges can converge while overselling |

### 4.2. Adding Time Oracles

Example designed SLO:

~~~text
Once link A-B heals and no new updates arrive,
99% of keys in the test set converge within 30 seconds.
~~~

This is a **measured system target**, not a universal property of NoSQL. Define the sample, measurement start time, how "healed" is determined, and which read path is queried.

### 4.3. Do Not Use `sleep(5000)` as an Oracle

Wrong:

~~~java
Thread.sleep(5000);
assertEquals(readRegionA(key), readRegionB(key));
~~~

If the cluster slows down due to compaction, the test may fail spuriously. If the cluster happens to sync at second 5 while deletion metadata is broken, the test may pass falsely.

Better:

- Poll observation points until a deadline.
- Record convergence latency/time.
- Assert against specific states and policies.
- Retain operation history for diagnostics.
- Re-check after GC/restarts/repairs where relevant.

---

## 5. Modeling Conflicts Using Causal Relationships

Two operations A and B can stand in one of three relations:

- A happens before B under **happens-before**.
- B happens before A.
- A and B are **concurrent** when no causal order exists between them in the model.

~~~text
Client 1:
  write x=v1 -> ACK
  then write x=v2

Client 2:
  offline write x=v3
  without seeing v2
~~~

Depending on context/version metadata, `v2` and `v3` may be concurrent. **Never infer real-time ordering from an offline device's local clock.**

### 5.1. Lamport Clocks

Lamport clocks help represent an order consistent with causality:

\[
A\rightarrow B\implies L(A)<L(B)
\]

However, the converse does not hold: \(L(A)<L(B)\) does not prove A caused B. Two concurrent events can still receive an arbitrary total order.

### 5.2. Version Vectors

Version vectors track observed updates per actor/replica.

Example:

~~~text
V1 = {A:2, B:0}
V2 = {A:1, B:1}
~~~

If neither vector is element-wise less than or equal to the other, neither strictly subsumes the other; this signals concurrency in the corresponding version vector model.

### 5.3. Test Metadata, Not Only Values

Two updates carrying the identical string `"ACTIVE"` but different causal contexts still matter when one supersedes or deletes against version history. Tests that only compare strings can miss concurrency-detection bugs.

### 5.4. Vector Metadata Also Has Limits

Version vectors grow with the number of writers/replicas and require handling actor churn, pruning, recovery, and compaction. Do not assume an arbitrary fixed-size vector suffices for unbounded history.

---

## 6. Algebraic Properties for State-Based CRDT Merges

One way to guarantee convergence is designing state with a **join/merge** operation satisfying join-semilattice properties.

For states \(a,b,c\), we expect:

### 6.1. Commutativity

\[
merge(a,b)=merge(b,a).
\]

**Testing significance:** changing the arrival order of state A and state B does not alter the logical result.

### 6.2. Associativity

\[
merge(merge(a,b),c)
=
merge(a,merge(b,c)).
\]

**Significance:** merging via different trees, batches, or topologies yields equivalent results.

### 6.3. Idempotence

\[
merge(a,a)=a.
\]

**Significance:** duplicate delivery/replay of the same state does not amplify its effect.

### 6.4. Monotonicity Under a Partial Order

In an appropriate join-semilattice model:

\[
a\le merge(a,b),\quad
b\le merge(a,b).
\]

State advances toward states encompassing prior information under the **CRDT model's partial order**—not necessarily an integer counter or timestamp increasing numerically.

### 6.5. Identity (When Defined)

Some structures have an empty state \(e\):

\[
merge(a,e)=merge(e,a)=a.
\]

### 6.6. These Properties Do Not Prove Business Invariants

A G-Counter CRDT converges even if clients misuse it to track **remaining seats** by independently counting ticket sales. The CRDT preserves every increment accurately while allowing total sales to exceed capacity.

**Algebraically valid merges are one layer; allocation authority, uniqueness, and transactional invariants are another.**

### 6.7. Operation-Based CRDTs Have Different Requirements

For op-based CRDTs, delivery assumptions, deduplication, causal ordering, or commutativity of concurrent operations play a different role from state-based merges. Do not apply state-merge tests unchanged to every operation stream without inspecting the protocol.

---

## 7. Simple Example: Last-Write-Wins and Its Limits

An LWW register typically stores a pair:

~~~text
(timestamp-or-version, value)
~~~

Merge picks the entry with the highest tag under the rule. To be deterministic, ties must be broken deterministically, such as `(timestamp, actorId)`.

### 7.1. Concurrent Test Case

~~~text
A writes phone = 0901, tag (10, A)
B writes phone = 0902, tag (11, B)

Merge(A,B) returns B.
Merge(B,A) must also return B.
~~~

If comparators agree and the total order is deterministic, LWW merge can satisfy ACI for the register state.

### 7.2. Deterministic Does Not Mean Business-Correct

One user updates `shippingAddress` at A; another updates `note` at B. Document-level LWW can drop one field change even though the two updates modified non-overlapping attributes.

You must decide whether to merge **per document, per field, per operation, or per domain entity**. No single global policy fits every attribute.

### 7.3. Clock Skew

~~~text
Real time:
  T1: A writes x=1, A clock +5 minutes.
  T2: B writes x=2, B clock -2 minutes.
  T2 occurs after T1.
~~~

Comparing client wall-clock timestamps lets A win even though B occurred later in real time.

**Tests must distinguish "LWW by timestamp" from "last operation in real time."** Satisfying LWW policy does not confer linearizability.

### 7.4. Ties and Non-Determinism

If two values share the same timestamp tag and node A keeps whichever arrived first while node B keeps whichever arrived last, replicas can diverge.

Use a deterministic total-order tie-breaker or preserve multi-value conflicts. Random tie-breaking per replica is dangerous.

### 7.5. Deletes in LWW

A delete is a versioned state/tombstone. Physically erasing the field without metadata lets an older replica replay its previous value and resurrect the data. Tombstones must be tested explicitly.

---

## 8. Multi-Value Registers and Sibling Resolution

Some systems/patterns store multiple values upon detecting concurrent writes rather than picking one by timestamp.

~~~text
Replica A: profile nickname = "Lan"
Replica B: profile nickname = "May"

After sync:
  siblings = {"Lan", "May"}
~~~

This can be a **valid converged system state** if the policy promises to preserve unresolved choices.

### 8.1. Do Not Enforce a "Single Final Value" Oracle

If a multi-value register intentionally preserves concurrency, the test should assert the **set of siblings/version contexts**, not force a single scalar.

### 8.2. Application Resolution

When a user selects `"May"` after observing both siblings, the new write must carry the appropriate causal context showing those values were observed and resolved.

Without that context, the system may create yet another sibling or fail to clear the conflict.

### 8.3. Sibling Explosion

If devices stay offline for long periods, writer churn is high, or the application fails to resolve siblings, concurrent branches can accumulate. Tests should measure:

- Number of conflict branches.
- Bytes of version metadata.
- Merge latency.
- Manual resolution effort.
- Ability to prune causal history after resolution.

### 8.4. Never Defer to User Selection When Invariants Need Automatic Enforcement

Keeping two siblings for "who bought the seat" does not resolve two conflicting purchase promises already issued. The domain needs authoritative or conditional allocation, not post-hoc UI resolution.

---

## 9. CRDTs by Data Type: Tests Must Match Semantics

| Type | Example | Benefit | Boundaries to Test |
|---|---|---|---|
| G-Counter | Per-replica accumulating event counts | Increments converge | No decrement, no quota enforcement |
| PN-Counter | Add/subtract via two G-Counters | Increments/decrements converge | Does not enforce non-negative values |
| G-Set | Add-only set | Simple union | No removal support |
| OR-Set | Add/remove set with causal dots | Clear concurrent add/remove rules | Tombstone/dot GC, actor metadata |
| LWW Register | Value with priority tag | Deterministic selection | Lost updates, clock skew |
| MV-Register | Retains concurrent versions | Never silently drops conflicts | Requires application resolution |
| Sequence CRDT | Collaborative lists/text | Merges concurrent edits | Ordering/metadata growth, intention |
| Map CRDT | Multiple CRDT-typed fields | Structured merges | Mixed field policies, deleted map keys |

### 9.1. G-Counter

Each replica maintains a non-decreasing component:

~~~text
A component = 3
B component = 2

State = {A:3, B:2}
Value = 5
~~~

Merge takes the per-replica maximum:

\[
merge(a,b)[i]=\max(a[i],b[i]).
\]

If A receives B's state twice, taking `max` prevents double-counting.

### 9.2. PN-Counter

Uses two G-Counters `P` and `N`:

\[
value=\sum_i P_i-\sum_i N_i.
\]

Merge each vector independently with `max`. The result converges once states are exchanged.

However, two regions both seeing `available=1` and subtracting one independently can converge to `-1`. **Convergence does not guarantee non-negativity.**

### 9.3. OR-Set

Each add attaches a unique "dot" such as `(actor, sequence)`. A remove can eliminate only observed dots under add-wins semantics:

~~~text
Initial: no X.

A concurrently add X with dot A:1.
B concurrently remove X without seeing A:1.

After merge, X remains in add-wins OR-Set.
~~~

If the business expected remove-wins, that is a **policy mismatch**, not an add-wins OR-Set bug.

### 9.4. Sequence Editing

Two clients concurrently inserting characters near the same position may converge deterministically to a single string, yet the **textual intent** (such as sentence word order) may still look wrong. Tests must check both convergence and domain-specific semantic expectations.

---

## 10. Core Testing Matrix

Organize test suites by operation, history, and fault type:

| ID | Scenario | Fault/Concurrency | Critical Oracle |
|---|---|---|---|
| C01 | Single write, slow replica | Delay one link | Replicas eventually observe valid state |
| C02 | Two writes, same value | Duplicate/reorder | No unintended side effects outside policy |
| C03 | Two writes, different values | Concurrent partition | LWW/MV resolution follows rules |
| C04 | Concurrent add of two elements | A/B offline | Under set-union policy, both preserved |
| C05 | Concurrent increments | Out-of-order | Sum matches CRDT semantics |
| C06 | Duplicate delta delivery | Delivered 3 times | Protocol idempotence/dedup holds |
| C07 | Remove vs. concurrent add | Partition | Add-wins or remove-wins per contract |
| C08 | Delete then stale replica returns | Long outage | No unlawful resurrection |
| C09 | Non-simultaneous TTL expiration | Clock skew | Expiry semantics hold |
| C10 | Clock drift | A fast / B slow | LWW follows tag order; no false real-time promise |
| C11 | Replica crash during sync | Restart mid-merge | Committed updates preserved per contract |
| C12 | Interrupted anti-entropy | Stream reset | Checkpoints/replay work and converge |
| C13 | Old/new schema versions | Mixed-version rollout | Compatible merge or explicit rejection |
| C14 | Ownership rebalance | Membership change | Keys/versions/tombstones not dropped |
| C15 | Global read model | CDC delay | Source and index have distinct freshness contracts |
| C16 | Network heals under continuous writes | No quiet period | Check against watermark/chunk instead of frozen values |
| C17 | Business invariant | Two regions allocate resource | No double grant; convergence alone is insufficient |
| C18 | Timed-out write retry | Lost response | Idempotent intent, no duplicates |
| C19 | Metadata compaction | Causal context GC | Future convergence remains intact |
| C20 | Partial region outage | One side disconnected | Do not promise convergence before preconditions hold |
| C21 | Concurrent field updates | A edits field X, B edits Y | Per-field preservation/loss matches policy |
| C22 | Read under replication lag | Stale read | Do not confuse eventual convergence with RYW |
| C23 | Failover/restart after ACK | New node active | Durability/commit contract upheld |
| C24 | Duplicate broker events | Consumer replay | Idempotent apply and consistent read model |

**Not every engine shares the same conflict model.** In single-leader systems, concurrent client writes may be serialized by the primary; in multi-region active-active setups, writes can be accepted in separate regions and resolved later.

---

## 11. Test Design C01: One Write and a Slow Replica

### Setup

~~~text
Key K = v0
A/B/C are synced at v0.

Network A -> C is delayed.
Client writes K=v1 under the write contract.
~~~

### Steps

1. Record `requestId`, version, and write concern/consistency mode.
2. Submit the write through the authorized path.
3. Inspect the ACK response and classify durability.
4. Read from A/B/C using defined read modes.
5. Remove network delay.
6. Trigger/wait for anti-entropy or replication per engine support.
7. Poll until the measurement deadline.
8. Compare states and required metadata.

### Oracle

- If the write committed under policy, replicas within the replication scope must eventually obtain the expected version once sync conditions hold.
- A stale read on C **before the network heals** must not be flagged as an eventual consistency failure.
- If the write received only a weak ACK and legitimately rolled back on failover, expectations differ; the test must specify write concern.

### Data to Capture

~~~text
ackType
committedVersion
replicaReadVersions
replicationLagAtHeal
timeToConverge
repairRounds
~~~

---

## 12. Test Design C03: Two Conflicting Concurrent Writes

### Setup

~~~text
Initial K="DRAFT" on A/B.

Partition A | B.

At A:
  Write K="READY" with metadata MA.

At B:
  Write K="CANCELLED" with metadata MB.
~~~

### Oracle by Policy

**If LWW:** the final value is whichever record wins under the **published comparator**, not necessarily the write that hit the server last in wall time.

**If MV-register:** the final expected value is the set of concurrent versions unless causal context indicates one truly superseded the other.

**If domain state machine:** one transition may need rejection via authority or conditional transition rules. Not every business status merges by picking a string.

### Variants to Test

- A receives B's delta first, then B receives A's delta.
- Both receive the same delta twice.
- Identical timestamps.
- Different writer ID tie-breaks.
- A replica restarts immediately after merge.
- A write times out yet still commits.
- Schema version mismatch between A and B.

### Common Failure Pattern

Both replicas converge to `K="READY"` in one run, while replaying with a different message order makes both converge to `K="CANCELLED"` despite identical metadata. If the policy requires determinism, this is a **non-determinism bug** even though each run individually converged.

---

## 13. Test Design C04: Two Independent Additions

### Setup

~~~text
Initial wishlist = {book}

A offline:
  add camera

B offline:
  add laptop
~~~

### Expected Outcomes by Data Type

- **LWW document:** may retain only one branch if specified by policy.
- **Add-only G-Set:** expected `{book,camera,laptop}`.
- **OR-Set:** expected to include both additions unless an eligible remove targeted them.
- **Custom per-field merge:** depends on field semantics.

### Key Assertion

Do not apply a single expected value across policies. If the product promises "no independent adds lost", document-level LWW **fails product requirements**, even if the LWW implementation works as coded.

### Additional Check

If both clients add `camera`:

- A G-Set still contains one `camera` under set semantics.
- A duplicate-allowing list may hold two items.
- An OR-Set may keep two internal dots even though the user-visible element appears once.
- Metadata assertions should not require erasing every dot trace the instant the logical set converges.

---

## 14. Designing Remove-vs-Add and Delete Resurrection Tests

This class of bugs often surfaces only when a replica stays offline for an extended period.

### 14.1. Old Deletes Meet Stale Replicas

~~~text
T0: A/B/C hold K=v1.
T1: C goes offline.
T2: A/B confirm DELETE K, storing tombstone version 9.
T3: A long time passes.
T4: C returns still holding K=v1 version 7.
~~~

If A/B have already **garbage-collected the tombstone** without retaining protocol deletion evidence, stale updates from C may resurrect K.

### 14.2. Tests Must Cross the GC Horizon

A test checking immediately at T2 that K looks deleted will miss this bug. Add steps:

1. Keep C offline past the test environment's retention window.
2. Verify repair/tombstone GC policy.
3. Reconnect C.
4. Run synchronization per DBMS mechanics.
5. Re-read K on all replicas.
6. Confirm no contract-violating resurrection occurs.

Never alter dangerous retention settings in production; use isolated staging environments with test data.

### 14.3. Concurrent Remove and Add

If A removes X while offline B adds X:

- Add-wins OR-Set keeps X.
- Remove-wins set removes X.
- Delete-wins LWW depends on tags.
- Domains may require manual review.

Tests must state the **rule explicitly** rather than asserting intuitive values.

### 14.4. TTL Differs from Explicit DELETE

TTL depends on clocks and expiration mechanisms; engines store expiry metadata differently. Tests should verify:

- Which clock governs expiry?
- From which write is TTL computed?
- How are expirations/tombstones replicated?
- Can a stale replica reintroduce expired data?
- Does the read path filter already-expired records?

Never assume TTL behaves as an instantaneous atomic delete at the exact same microsecond across every replica.

---

## 15. Testing Clock Skew, Monotonic Clocks, and Timestamp Ties

### 15.1. Scenario

~~~text
A clock: +90 seconds
B clock: -120 seconds

Real-time:
  A writes value=1.
  A's write completes.
  B later writes value=2.
~~~

If the policy compares wall-clock timestamps, A can win. That may be **valid under timestamp LWW**, yet not latest in real time.

### 15.2. Cases to Cover

- Positive and negative clock skew.
- Two writes with identical timestamps.
- Client sending far-future timestamps.
- Node reboots after a clock adjustment.
- Updates arriving from offline devices hours later.
- Timezone/serialization changes leaving version ordering intact.
- Whether tags include actor IDs.
- Whether post-restart merges stay deterministic.

### 15.3. Separating Requirements

**If the product only needs deterministic LWW:** assert the comparator returns the same winner on all replicas.

**If the product needs causal ordering:** use proper causal metadata/ordering protocols.

**If the product needs linearizability:** use a protocol guaranteeing real-time operation ordering within supported scope, not max-timestamp selection.

### 15.4. Do Not Use Unsynchronized Runner Wall Clocks as the Sole Oracle

Two test clients with skewed clocks cannot use per-machine timestamps to prove one operation finished before another. When real-time history is needed, the test runner must collect invocation/response intervals via appropriate coordination/timing.

---

## 16. Duplicate Delivery, Reordering, and Retries

Replication, CDC, and brokers can deliver an event multiple times or out of order under normal operating conditions.

### 16.1. One Event Processed Twice

~~~text
Event E1: AddItem("camera")
Delivered to B twice.
~~~

If the model is an idempotent set add, the user-visible result remains one camera. If the action is "charge 100,000 VND", a duplicate causes a double charge.

**Idempotent CRDT merges do not automatically make business side effects idempotent.**

### 16.2. Two Reordered Events

~~~text
E1: set order status=PAID
E2: set order status=REFUNDED
~~~

If the contract requires `E2` to transition after `E1`, applying E2 then E1 in arrival order breaks state. Use version checks, state machines, ordered streams, or principled reconciliation.

### 16.3. Replay from Checkpoints

Have the consumer process E1/E2, crash before committing offsets, and replay. Assert:

- Final DB state satisfies policy.
- Outbox/inbox deduplication prevents duplicate payments or notifications.
- Watermarks/checkpoints advance only after state application completes per process rules.
- Backlogs drain cleanly.

### 16.4. Beware Testing Only with Fixed Event IDs

If retries mint a new `eventId`, event-ID deduplication fails to recognize the shared business intent. Tests must track both the **logical operation ID** and the **delivery attempt ID**.

---

## 17. Anti-Entropy and Repair: Convergence Needs Reliable Transport

Even when merges are ACI, replicas cannot converge if some updates **never reach their destination**.

### 17.1. Verification Phases

~~~mermaid
sequenceDiagram
    participant A as Replica A
    participant B as Replica B
    participant C as Replica C
    Note over A,C: B offline, A/C keep receiving updates
    A->>C: Replicate update E1
    Note over B: Missing E1
    B-->>A: Rejoin / anti-entropy
    A->>B: Digest/range comparison
    A->>B: Missing state/delta E1
    B-->>A: Checkpoint/ACK per protocol
    Note over A,C: Observe all replicas after repair
~~~

This diagram illustrates the concept only. Cassandra repair, DynamoDB replication, MongoDB oplog replication, Redis replication, and CRDT stores synchronize via very different mechanisms.

### 17.2. Testing Repeated Sync Restarts

1. Start anti-entropy.
2. Delay selected messages.
3. Crash/restart a node or consumer in staging.
4. Restore connectivity.
5. Let the job restart/retry.
6. Verify no key/range is skipped and final state is valid.

### 17.3. ACKs May Not Be Durable

Depending on the engine, a node that acknowledges deltas from memory and crashes before disk persistence may lose them. If the contract relies on durable ACKs, tests must cover disk persistence and fsync semantics.

### 17.4. Repair May Require Sufficient History

When synchronization relies on a changelog, a replica cannot catch up if:

~~~text
Offline duration > log retention window.
~~~

In that case, the system requires a full resync/rebuild per protocol, or must report inability to auto-repair. Never promise convergence once source history is gone.

### 17.5. Backpressure and Repair Backlogs

An overly slow replica can accumulate an ever-growing backlog. Tests should measure lag, update generation rate, effective repair throughput, and catch-up behavior once traffic stabilizes.

---

## 18. Testing Failover, Membership, and Migration

Convergence tests cannot assume a static replica set if the system supports scale-out, rebalancing, or leader changes.

### 18.1. New Node Joining

A new node receives a snapshot followed by deltas:

~~~text
Snapshot at version K.
Then replay updates K+1...K+n.
~~~

Tests must verify:

- No gap between the snapshot and delta stream.
- Deltas are not applied out of order when ordering is required.
- No writes or strong reads are served prematurely from the joining node.
- Tombstones and conflict metadata are transferred completely.
- Rejoin resumes cleanly after crashes.

### 18.2. Returning Old Nodes

An old node holding stale state may:

- Catch up and rejoin as a valid replica.
- Be re-seeded.
- Be removed from membership.
- Need fencing against old write authority.

Never allow it to emit authoritative writes with stale metadata if the contract requires single-owner writes.

### 18.3. Split-Brain and Conflict Resolution

Under multi-writer eventual resolution, two sides accept concurrent writes and merge later. Under leader consensus/majority linearizability, one side must reject writes during a partition.

**Do not force tests to expect ACKs on both sides if the product does not promise minority-partition availability.**

### 18.4. Membership Churn

As actor IDs or replicas join and leave frequently, causal metadata may grow or be garbage-collected. Tests must observe metadata state and watch for lost updates when an old actor returns.

---

## 19. Convergence Differs from Linearizability and Serializability

An LWW system can converge every replica to the same value while still allowing stale reads after an acknowledged write, depending on the read/write consistency contract.

### 19.1. Convergence Is a Long-Term Property

It describes eventual end states after replication/repair under stated assumptions.

### 19.2. Linearizability Is a Real-Time History Property

If `write(x=2)` completes before `read(x)` with no intervening writes in a linearizable scope, the read must not return `x=1`.

Polling two replicas later and seeing both equal 2 **does not prove** earlier reads were linearizable.

### 19.3. Transaction Serializability Is a Separate Question

Transferring funds between two accounts:

~~~text
A.balance -= 100
B.balance += 100
~~~

Each key may converge individually while total system balance is corrupted if the two updates are not atomic/serializable when the workflow demands it.

### 19.4. CRDTs Do Not Replace Transactions for Every Invariant

A PN-Counter converges and can go negative. A G-Set converges yet cannot enforce "at most one owner per seat". Use CRDTs for safely mergeable state, and authority/escrow/transactions when coordinating scarce allocations.

---

## 20. Business Oracles: Matching Replicas Are Not Enough

Define invariants **before choosing a conflict policy**.

| Use Case | Invariant | Is Simple Merge Enough? |
|---|---|---|
| Favorites | Two independent adds are never lost | Set union / OR-Set may fit |
| Profile display name | Single final name chosen by user | LWW or manual resolution per requirements |
| Inventory | Confirmed <= capacity | LWW counter is usually insufficient |
| Wallet/ledger | Never create/lose money outside rules | Requires transaction/ledger semantics |
| Chat unread count | Accurate event counts handling retries | Counter/dedup with explicit semantics |
| Unique username | One name cannot belong to two accounts | Needs authority/conditional uniqueness |
| Event log | Never execute a business event twice | Idempotency keys/inbox |
| Wishlist remove/add | Add-wins or remove-wins? | Valid only once policy is decided |
| ACL/security role | Never retain revoked permissions | Merge must prioritize revocations/authority |
| Order status | Never transition `REFUNDED -> PAID` | State machine / versioned transitions |

### 20.1. Oversell Test

~~~text
Capacity=1.
A offline confirms reservation A.
B offline confirms reservation B.

After heal:
  Both replicas agree available=0.
~~~

`converged=true` **must not count as a business pass**. Assert:

\[
confirmedAllocations\le1.
\]

If the system must accept offline allocations in both regions, pre-allocate rights via escrow/quota partitioning or define an explicit compensation policy; you cannot simultaneously guarantee uncoordinated conflicting allocations without coordination.

### 20.2. Security Invariants Rarely Tolerate Arbitrary LWW

If an administrator revokes a permission in one region while another region updates the profile, whole-document merging could reinstate the revoked role. Tests must verify that **revoked permissions remain revoked** under contract.

### 20.3. Causal Order in Workflows

`PAID` status may require committed payment proof; `REFUNDED` requires referencing an actual payment. Merging status strings via `max(timestamp)` can produce syntactically valid yet business-invalid states.

---

## 21. Choosing the Right Observation Level When Testing

A test may read via multiple paths:

~~~text
Client -> source leader/base table
Client -> secondary replica
Client -> cache
Client -> global secondary index
Client -> search index
Client -> analytics read model
~~~

### 21.1. Source State and Read Models Have Separate Convergence Times

Source A/B may already be synchronized while the search index still lags by 20 seconds. Do not mark the source merge algorithm buggy just because CDC has not finished; conversely, do not advertise UX as "updated everywhere" if users query search while search lags behind.

### 21.2. Per-Read-Path Watermarks

Track:

~~~text
sourceCommitVersion = 120
replicaBAppliedVersion = 120
searchAppliedVersion = 117
analyticsAppliedVersion = 110
~~~

Field names are illustrative. Tests can await each downstream layer reaching its required watermark instead of sleeping arbitrarily.

### 21.3. Compare Under Matching Consistency Modes

If region A uses strong source reads while region B uses eventual secondary reads, differing results at time T are not automatically a merge bug. Configure matching read concerns/consistency levels and scopes when evaluating oracles.

### 21.4. Read-Your-Writes Is a Separate Oracle

A session that already observed version 120 may forbid reading back version 117 even in an eventually replicated system. That requires session tokens, sticky routing, watermarks, or appropriate read paths—it does not arise automatically from eventual convergence.

---

## 22. Controlled Fault-Injection Matrix

Practical testing varies **one fault axis** first, then combines valuable fault modes.

| Fault | Staging Simulation Method | What to Observe |
|---|---|---|
| Network partition | Block communication between replica groups | How each side handles writes |
| Latency | Delay one replication link | Replica lag, read staleness |
| Packet loss | Drop packets probabilistically | Retries and convergence |
| Message duplication | Replay events/deltas from harness | Idempotence |
| Reordering | Reorder reorderable events | Merge determinism |
| Process crash | Restart at append/merge points | Recovery, missing updates |
| Disk pressure | Safely throttle I/O in test env | Repair backlog |
| Clock skew | Use clock fault tools in isolated env | LWW/TTL behavior |
| Stale client | Go offline then reconnect | Causal context, siblings |
| Expired log | Keep replica offline past retention in staging | Full resync/repair |
| Tombstone GC | Configure short test retention | Delete resurrection |
| Membership change | Supported join/leave/rebalance ops | Metadata continuity |
| Version skew | Rolling upgrade in test cluster | Schema compatibility |
| Concurrent load | N writers hitting same key/partition | Conflict rate, invariants |
| Failover | Controlled leader switch | Committed vs. uncommitted state |
| Consumer redelivery | Crash before broker ACK | Deduplication / side effects |

**Safety:** Never induce partitions, delete data, skew clocks, or force GC/repairs in production outside approved procedures. Exercises belong exclusively in staging or disposable test clusters.

---

## 23. Harness Design: Deterministic History Recording and Replay

A test harness separates responsibilities cleanly:

~~~mermaid
flowchart TD
    S["Scenario generator"] --> H["History recorder"]
    S --> F["Fault scheduler"]
    S --> W["Clients/writers"]
    W --> A["Replica/Region A"]
    W --> B["Replica/Region B"]
    F --> A
    F --> B
    A --> O["State observer"]
    B --> O
    O --> C["Convergence + invariant checker"]
    H --> C
    C --> R["Artifacts: history, seed, metrics"]
~~~

### 23.1. Saving Random Seeds

Example:

~~~text
seed=3872026
writers=4
operations=500
faults=[partition(A,B), delay(A,C), duplicate(E17)]
healingAt=step480
~~~

When a test fails, reusing the seed reproduces the generated operation sequence. Since real network scheduling also involves nondeterminism, persist the observed timeline and fault trigger IDs as well.

### 23.2. Recording Invocations and Responses

~~~json
{
  "operationId": "op-001",
  "writer": "client-A",
  "kind": "ADD",
  "key": "wishlist:42",
  "value": "camera",
  "invokeMonotonicNanos": 100000,
  "respondMonotonicNanos": 110000,
  "result": "ACK",
  "context": {
    "region": "A",
    "version": "A:8"
  }
}
~~~

This is an illustrative test-runner event. `System.nanoTime()` across separate processes is not a directly comparable global timestamp; cross-host real-time comparison requires proper coordination/clock infrastructure.

### 23.3. Unknown Outcomes

A timed-out write might actually have persisted. If the harness naively omits it from expected operations, tests can produce false positives or false negatives.

Track:

- Was the attempt sent?
- Was an ACK received?
- Was authoritative state persisted?
- What is the request/idempotency ID?
- Can state be read to reconcile?
- Under `UNKNOWN` outcome, which histories are valid in the oracle?

### 23.4. Canonicalization

For logical sets, ignore JSON array order when comparing. For maps, normalize key ordering. **Never strip causal metadata or tombstones that the test needs to verify.**

---

## 24. Time-Bounded Convergence Testing

Structure:

~~~text
Given:
  Write history H and chosen policy P.

When:
  All writes in H are stopped.
  Faults are removed.
  Network and replication paths are healthy.
  Repair/anti-entropy can make progress.

Then:
  Poll eligible replicas until deadline D.
  Assert semantic state equivalence according to P.
  Assert domain invariants.
  Record time-to-converge.
~~~

### 24.1. Fair Progress Assumptions

If a replica stays permanently offline, failing to converge by deadline D does not indict the eventual consistency mechanism. Distinguish:

- **Convergence failure:** preconditions hold yet states fail to converge.
- **Environment blocked:** network or repair is stuck.
- **SLO violation:** converges, but slower than operational target.
- **Policy failure:** converges to a state violating business expectations.
- **Observation artifact:** read path is stale even though sources match.

### 24.2. Do Not Stop After Observing Equality Once

Observe over a stability window or trigger additional repair/restart steps:

~~~text
T1: A/B equal at v10.
T2: Stale C rejoins and sends v7.
T3: A/B may regress due to incorrect tombstone/merge.
~~~

Checking A/B only at T1 misses C's delayed interference.

### 24.3. Under Continuous Writes

If writes cannot pause, attach a watermark/version:

~~~text
Expected updates up to seq=1000.
All eligible replicas have applied through seq=1000.
~~~

Then compare the logical projection up to that watermark rather than expecting byte-for-byte equality across all replicas at the exact same instant under live traffic.

### 24.4. Convergence Time Has a Distribution

Measure p50/p95/p99 of time-to-converge across scenarios and key cohorts rather than just a mean. Factor in backlog size, network RTT, anti-entropy schedules, and foreground load.

---

## 25. Java: State-Based CRDT G-Counter Model

Below is an illustrative **Java 17** example: each replica holds a non-decreasing component, merge takes element-wise maximum, and reading sums all components.

~~~java
import java.util.HashMap;
import java.util.Map;
import java.util.Objects;

public final class GCounter {

    private final Map<String, Long> components;

    private GCounter(Map<String, Long> data) {
        this.components = Map.copyOf(data);
    }

    public static GCounter empty() {
        return new GCounter(Map.of());
    }

    public static GCounter from(Map<String, Long> values) {
        Objects.requireNonNull(values, "values");
        values.forEach((actor, count) -> {
            if (actor == null || actor.isBlank()
                    || count == null || count < 0) {
                throw new IllegalArgumentException(
                    "Invalid actor/counter"
                );
            }
        });
        return new GCounter(values);
    }

    public GCounter increment(String actor) {
        if (actor == null || actor.isBlank()) {
            throw new IllegalArgumentException("actor required");
        }

        Map<String, Long> next = new HashMap<>(components);
        long current = next.getOrDefault(actor, 0L);
        next.put(actor, Math.addExact(current, 1L));
        return new GCounter(next);
    }

    public GCounter merge(GCounter other) {
        Objects.requireNonNull(other, "other");

        Map<String, Long> merged = new HashMap<>(components);
        other.components.forEach((actor, right) ->
            merged.merge(actor, right, Math::max)
        );
        return new GCounter(merged);
    }

    public long value() {
        return components.values().stream()
            .reduce(0L, Math::addExact);
    }

    public Map<String, Long> components() {
        return components;
    }

    @Override
    public boolean equals(Object other) {
        return other instanceof GCounter c
            && components.equals(c.components);
    }

    @Override
    public int hashCode() {
        return components.hashCode();
    }
}
~~~

### 25.1. Why Choose Max Instead of Adding Maps?

Suppose A already has `A:3`, and B received and stored `A:3`. If merge summed maps, the result could become `A:6` despite only three increments.

Taking `max` preserves the fact "actor A has been observed up to count 3" without inflating when identical states arrive repeatedly.

### 25.2. Constraints of This Example

- Each actor must update **its own component** in order, without two independent processes concurrently incrementing and overwriting the same actor entry.
- Map keys assume stable actor IDs; actor churn/GC is not addressed.
- `Math.addExact` throws on `long` overflow instead of silently wrapping.
- The code uses simple immutable snapshots, not a production CRDT store implementation.
- No persistence, transport, or anti-entropy layer is included.
- Unsuitable for enforcing inventory stock limits by itself.

### 25.3. State Example

~~~text
A starts empty.
A.increment(A) twice -> {A:2}

B starts empty.
B.increment(B) once  -> {B:1}

merge(A,B) = {A:2,B:1}, value=3
merge(B,A) = {A:2,B:1}, value=3
~~~

---

## 26. Java/JUnit 5: Testing ACI

Using JUnit Jupiter for unit test examples below.

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.util.Map;
import org.junit.jupiter.api.Test;

public class GCounterPropertiesTest {

    private final GCounter a =
        GCounter.from(Map.of("A", 3L));

    private final GCounter b =
        GCounter.from(Map.of("A", 1L, "B", 2L));

    private final GCounter c =
        GCounter.from(Map.of("C", 4L));

    @Test
    void mergeIsCommutative() {
        assertEquals(
            a.merge(b),
            b.merge(a)
        );
    }

    @Test
    void mergeIsAssociative() {
        assertEquals(
            a.merge(b).merge(c),
            a.merge(b.merge(c))
        );
    }

    @Test
    void mergeIsIdempotent() {
        assertEquals(a, a.merge(a));
        assertEquals(b, b.merge(b));
    }

    @Test
    void repeatedReplicaDeliveryDoesNotDoubleCount() {
        GCounter merged = a.merge(b);
        GCounter repeated = merged.merge(b).merge(b);

        assertEquals(5L, repeated.value());
        assertEquals(merged, repeated);
    }

    @Test
    void interleavedUpdatesConvergeWhenStatesExchange() {
        GCounter aLocal = GCounter.empty()
            .increment("A")
            .increment("A");

        GCounter bLocal = GCounter.empty()
            .increment("B");

        GCounter stateAtA = aLocal.merge(bLocal);
        GCounter stateAtB = bLocal.merge(aLocal);

        assertEquals(stateAtA, stateAtB);
        assertEquals(3L, stateAtA.value());
    }
}
~~~

### 26.1. ACI Is a Property of the Implemented Merge

These tests verify representative examples; they are **not a mathematical proof over all states**. Combine model/property-based testing with code review and theoretical verification for stronger assurance.

### 26.2. Unit Tests Do Not Replace Integration Tests

Even if `GCounter.merge` is flawless, replicas will fail to converge if the transport drops an update. Likewise, a correct merge paired with premature metadata deletion in storage still causes bugs later.

### 26.3. Do Not Use GCounter to Decrement Inventory

`GCounter` does not support decrement. Using a `PN-Counter` to subtract stock can converge to negative numbers. Enforcing `available >= 0` requires transactions, escrow, or conditional allocations.

---

## 27. Java: Property-Style Testing Across Merge Orders

We can generate a test suite iterating across varied inputs and merge orders using a fixed seed for reproducibility.

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import java.util.Map;
import java.util.Random;
import org.junit.jupiter.api.Test;

public class GCounterPermutationTest {

    @Test
    void mergingAllStatesConvergesRegardlessOfOrder() {
        List<GCounter> snapshots = List.of(
            GCounter.from(Map.of("A", 5L)),
            GCounter.from(Map.of("B", 7L)),
            GCounter.from(Map.of("A", 3L, "C", 2L)),
            GCounter.from(Map.of("B", 4L, "C", 9L))
        );

        GCounter expected = GCounter.empty();
        for (GCounter state : snapshots) {
            expected = expected.merge(state);
        }

        Random random = new Random(3872026L);

        for (int iteration = 0; iteration < 1000; iteration++) {
            List<GCounter> shuffled =
                new ArrayList<>(snapshots);

            Collections.shuffle(shuffled, random);

            GCounter actual = GCounter.empty();
            for (GCounter state : shuffled) {
                actual = actual.merge(state);
            }

            // Repeat one state to simulate duplicate delivery.
            actual = actual.merge(shuffled.get(0));

            assertEquals(
                expected,
                actual,
                "Failed iteration " + iteration
            );
        }

        assertEquals(21L, expected.value());
    }
}
~~~

### 27.1. Why Is expected=21?

The maximum per-actor components are:

~~~text
max A = 5
max B = 7
max C = 9
sum   = 21
~~~

### 27.2. Limitations of This Test

- Tests only 1,000 seeded permutations, not the full state space.
- Does not simulate genuine concurrent mutations on the same actor.
- Does not exercise persistence, transport, crashes, GC, or network partitions.
- Does not verify business correctness of the counter-incrementing events.
- Does not evaluate memory scaling as actor counts grow without bound.

### 27.3. Advanced Property-Based Testing

Using a data generation library (such as jqwik or an equivalent framework), generators can produce:

- Actor counts `1..N`.
- Component values `0..max`.
- Duplicate snapshots.
- Arbitrary merge trees.
- Valid increment/merge execution traces.
- Restart and checkpoint replay sequences.

Shrinking finds minimal failing counterexamples. Choose library names and versions matching the project; no specific framework is mandatory.

---

## 28. PN-Counter Test: Convergent Yet Does Not Enforce Bounds

Suppose the system records units **sold** in a PN-Counter:

~~~text
Initial capacity=1
Sales counter P={A:0,B:0}

Partition A|B:
  A increments sale count -> P={A:1,B:0}
  B increments sale count -> P={A:0,B:1}

After merge:
  P={A:1,B:1}
  sold=2
~~~

The state converges cleanly to **sold=2**, yet:

\[
sold=2>capacity=1.
\]

### 28.1. This Is Not a Merge Bug

The defect lies in **write authorization**: both sides independently granted a scarce resource without sufficient tokens, quotas, or coordination authority.

### 28.2. Better Design Options

Depending on requirements:

- Single authoritative allocation/transaction.
- Conditional update/CAS.
- Leader/quorum coordination for the resource.
- Escrow/quota pre-allocation ensuring granted quotas never sum above capacity.
- Reservation holds with an explicit conflict/compensation contract.

### 28.3. Test Case Must Include Both Assertions

~~~text
Assert convergence:
  All regions agree sold=2.   -> PASS

Assert business safety:
  sold <= capacity.           -> FAIL
~~~

A good test suite keeps **both results independent**, never masking a business violation behind a "replication healthy" message.

---

## 29. Testing Uniqueness Constraints and Ownership

Scenario:

~~~text
Username "alex" is unclaimed.

Region A offline: assign alex to User 101.
Region B offline: assign alex to User 202.

After heal, LWW selects User 202.
~~~

Eventually every replica agrees `alex -> User202`, yet Region A may have already emailed "You now own alex" to User101.

### 29.1. Invariant

\[
\forall username,\quad
\#\{\text{active authoritative owners}\}\le1.
\]

### 29.2. Downstream Conflict Resolution Cannot Undo Promises Already Issued

If the system promises exclusive names immediately in two uncoordinated regions, tests must define the conflict/escrow model or block immediate confirmation in disconnected regions. Post-hoc LWW resolves only the **stored value**, not user-facing effects already sent.

### 29.3. Testing Side Effects

Check:

- How many confirmation emails were sent?
- Did the API return HTTP 200/201 to both users?
- Is retraction/compensation implemented?
- Does the API distinguish `PENDING` from `CONFIRMED`?
- Do retries reuse the same `requestId`?

---

## 30. Testing Schema Evolution and Mixed-Version Replicas

During rolling upgrades in distributed systems, two app instances or replicas can run different schemas or merge logic.

### 30.1. Example

~~~text
V1 document:
  {name, email}

V2 document:
  {name, email, verifiedAt, consent}
~~~

If V1 deserializes, drops unknown fields, and re-serializes, it can wipe out `verifiedAt` or `consent` written by V2.

### 30.2. Required Tests

1. V1 write followed by V2 read.
2. V2 write followed by V1 read and update to another field.
3. Syncing versions with and without new fields.
4. Concurrent V1/V2 merges.
5. Restart/rollback during deployment.
6. Tombstones/TTLs involving newly added fields.
7. Rebuilding indexes over mixed-version data.

### 30.3. Backward Compatibility Invariants

If the contract preserves unknown fields, tests must verify older writers do not erase fields outside their update scope. If an intentional schema migration drops a field, document an explicit versioned policy rather than treating data loss as normal.

### 30.4. Upgrading Merge Functions

Replicas running different merge functions may lack a common normal form. Never assume determinism within a single version guarantees convergence across mixed versions.

---

## 31. Engine-Specific Testing: Avoid Applying the Wrong Model

### 31.1. Cassandra

Regular writes rely on replication and timestamp-based reconciliation across many write paths; CL and RF govern acknowledgment and replica read rules, while repair/anti-entropy handles convergence.

Cases to consider:

- Concurrent writes to the same partition/column.
- Timestamp ties and clock skew.
- Write timeouts and retries.
- Replica downtime followed by repair.
- Tombstone GC interacting with stale replicas.
- TTL/expiring cells.
- `LOCAL_QUORUM` per datacenter.
- LWT/Paxos for conditional operations when business arbitration is needed.

**Do not conclude `CL=QUORUM` makes all concurrent business updates serializable or linearizable.** LWT carries semantics distinct from regular writes.

### 31.2. DynamoDB Global Tables

DynamoDB is a managed service whose global replication and conflict semantics depend on **global table version, consistency mode, and service configuration**.

Test cases:

- Concurrent regional writes where supported by mode.
- Region lag or partitions.
- Configured conflict resolution behavior.
- Strong base-table reads vs. eventual GSIs.
- Conditional writes/transactions within contract scope.
- Global read-your-writes and regional failover.
- TTL/deletes and replication delay.
- Retries using client request tokens/idempotency where API-supported.

Do not assume every global-table mode uses identical LWW rules, nor infer global linearizability from `ConsistentRead` on a local read path.

### 31.3. MongoDB Replica Sets

A standard MongoDB replica set is primary–secondary, not an independent dual-primary multi-writer LWW document store.

Appropriate tests:

- Primary failover mid-write.
- `w:1` vs. majority acknowledgment and rollbacks.
- Majority/linearizable read concern within supported scope.
- Retryable writes/transactions and unknown commit outcomes.
- Secondary lag and causal sessions.
- Sharded routing/migrations where used.
- Application-level offline merges when mobile clients submit divergent versions.

**Do not fabricate "two independent MongoDB primaries concurrently committing to one replica set" as normal supported behavior.**

### 31.4. CouchDB-Style Revision Conflicts

Document replication systems with revision trees/conflict branches may preserve multiple revisions of a document; the application must account for deterministic winner selection and explicit conflict resolution.

Tests:

- Concurrent offline edits across branches.
- Bidirectional replication.
- Deterministic winning revision under contract.
- Detection of losing conflict branches.
- Application resolution creating a superseding revision.
- Deletes, compaction, and revision history.
- Repeated reconnect cycles.

Never treat "winning revision displays identically" as proof that losing branches were intentionally resolved.

### 31.5. Redis Primary/Replica and Active-Active Variants

Standard Redis primary/replica uses asynchronous replication; after failover, acknowledged writes may be missing on the promoted replica depending on configuration.

When using an Active-Active/CRDT Redis product, test specifically against **its documented data types and merge semantics**. Never attribute CRDT semantics to OSS Redis primary/replica merely because they share the Redis name.

### 31.6. Azure Cosmos DB

Consistency levels, multi-region writes, and conflict resolution in Cosmos DB vary by configured mode and feature set. Tests must match the configured conflict resolution policy, session tokens/read regions, and published failover semantics.

Do not assume an LWW resolver or stored-procedure custom resolver behaves identically across all APIs, data models, or versions.

---

## 32. Pre-Test Contract Matrix

Specify these fields clearly per collection/table:

~~~yaml
entity: "Wishlist"
key_scope: "tenantId + userId"
replication:
  mode: "multi-region asynchronous"
  regions: ["A", "B"]
  read_modes: ["eventual", "session-if-supported"]
conflict_policy:
  type: "add-wins-set"
  delete_behavior: "observed-remove with causal context"
  duplicate_behavior: "idempotent state merge"
expected_convergence:
  condition: "no new writes, network healed, repair progress"
  target_slo: "measured, not a protocol proof"
business_invariants:
  - "concurrent independent adds are preserved"
  - "removed observed versions do not resurrect"
test_faults:
  - "partition"
  - "reorder"
  - "duplicate"
  - "offline client"
  - "restart"
~~~

This is a **test documentation template**, not a native configuration schema for MongoDB/Cassandra/DynamoDB/Cosmos DB.

### 32.1. Different Entities Need Different Contracts

For `Inventory`, you might write:

~~~yaml
entity: "InventoryAllocation"
invariant:
  - "confirmed quantity never exceeds capacity"
write_authority: "conditional transaction or escrow allocation"
convergence:
  - "replicas eventually expose committed allocation history"
not_acceptable:
  - "LWW drops one confirmed allocation without reconciliation"
~~~

Wishlist policies should never be copied verbatim onto Inventory.

---

## 33. Pass/Fail Criteria for Convergence Tests

### 33.1. PASS

A test passes when:

- Recorded environmental preconditions are satisfied.
- Final states match under defined semantic equality.
- Conflict policy preserves/selects the intended versions.
- All business invariants hold.
- No duplicate or lost side effects occur outside contract.
- If an SLO applies, convergence latency meets test thresholds or required percentiles.
- Sufficient telemetry explains why it passed.

### 33.2. FAIL_CONVERGENCE

For example, the network heals, repair progresses, no new writes arrive, yet A and B permanently retain differing logical states or oscillate due to non-deterministic merging.

### 33.3. FAIL_SEMANTICS

A and B eventually match, yet dropped a concurrent add that the business contract required preserving, or retained a revoked permission.

### 33.4. FAIL_BUSINESS_INVARIANT

A and B converge to identical state, yet confirmed two reservations when capacity=1.

### 33.5. FAIL_SLO

Replicas converge accurately, yet p99 convergence latency exceeds the published operational target.

### 33.6. INCONCLUSIVE

The test environment remained partitioned, a replica stayed dead, repair could not execute under assumptions, source logs were purged outside setup, or the test runner lost history data.

**Never label an unobservable or broken-environment run as a "convergence bug".**

---

## 34. Metrics and Telemetry to Collect

| Category | Metric | Purpose |
|---|---|---|
| Replication | Lag bytes/time, applied sequence | Is transport keeping up? |
| Conflict | Conflicts per key, sibling counts | How frequently do conflicts occur? |
| Merge | Merge duration/errors, tie-break count | Any stalls or nondeterminism? |
| Repair | Pending repairs, failures, last successful run | Is anti-entropy progressing? |
| Tombstone | Tombstone age/count, GC events | Resurrection risk |
| Metadata | Vector/dot size, actor cardinality | Is metadata bloating over time? |
| Availability | Region/node outage duration | How long were convergence preconditions blocked? |
| Consistency | RYW/monotonic-read violations | Session guarantees |
| Correctness | Oversell, duplicate grant, balance mismatch | Business invariants |
| CDC/index | Source vs. downstream watermark | Are read models stale? |
| Retry | Attempts per request/event ID | Duplicate side effects |
| Performance | Read/write p99, repair I/O | Foreground impact |
| Storage | SSTables/segments, compaction backlog | Cleanup impact |
| Convergence | Time-to-converge p50/p95/p99 | Actual SLO behavior |
| Test | Seed, fault schedule, operation history | Reproducibility and investigation |

### 34.1. Cohort-Level Metrics

Do not rely solely on cluster-wide averages. Segment by:

- Hot vs. cold keys.
- Tenant.
- Region pair.
- Records with vs. without tombstones.
- Document size.
- Age of offline clients.
- Merge policy type.
- Retry/repair workload.

### 34.2. Keep Sensitive Data Out of Logs

Test traces should log IDs and hashes rather than personal payloads, secrets, or payment data. Reproducibility logs must never introduce security exposure.

---

## 35. Warning Signs of Non-Conclusive Tests

These practices frequently produce false "green" passes:

1. Comparing **only one replica** against a local cache.
2. Testing only single sequential writes with no concurrency.
3. Waiting 2 seconds and assuming all replicas match.
4. Ignoring `UNKNOWN` write outcomes.
5. Omitting duplicate/reordered replication cases.
6. Never restarting processes mid-merge.
7. Failing to test stale replicas rejoining **after** tombstone GC.
8. Not checking business invariants.
9. Comparing final JSON only, ignoring causal/tombstone metadata.
10. Using random seeds without saving operation histories.
11. Testing LWW using real-time wall clocks as expected winners, violating LWW semantics.
12. Treating single-leader MongoDB as dual-primary active-active.
13. Marking B "offline" while client reads still route to A.
14. Neglecting topology and consistency modes per read.
15. Declaring convergence while partitions remain unhealed.
16. Failing to verify that anti-entropy actually ran.
17. Conflating source state with read models.
18. Skipping `delete -> stale rejoin` transitions.
19. Conflating "slow convergence SLO" with "broken merge".
20. Ignoring message retention and actor GC effects.
21. Leaving insufficient time for engine compaction/repair.
22. Running unauthorized fault injection in production.
23. Checking stored data equality while ignoring external side effects.
24. Failing to clean up or reset state between scenarios.

---

## 36. Triage Runbook When Replicas Fail to Converge

### Step 1 — Verify Requirements

- Which entity and key?
- LWW, MV, CRDT, or application merge policy?
- Was any business invariant violated?
- Does a convergence SLO apply?
- Which region/shard/replica scope?

### Step 2 — Gather State from Appropriate Sources

- Read replicas/regions via authorized paths.
- Record version/timestamp/tombstone metadata.
- Record read consistency levels and client session contexts.
- Compare canonical logical values.
- Avoid unintended state mutations while investigating.

### Step 3 — Inspect Replication Paths

- Has the network healed?
- Where are lag and checkpoints?
- Is sufficient source log history available?
- Did repair run and succeed?
- Does any node have stale membership or routing state?

### Step 4 — Inspect Conflict Resolution

- Are comparators and tie-breakers deterministic?
- Are version vectors/dots intact?
- Is duplicate delivery handled idempotently?
- Is merge commutative/associative for the data model?
- Are clock skew or actor churn involved?

### Step 5 — Inspect Deletes and GC

- Were tombstones purged too early?
- How long was the replica offline?
- Did a full resync run after the expiration window?
- Was a stale snapshot replayed?
- Did TTL or backup restores reintroduce old records?

### Step 6 — Inspect Schemas and Versions

- Are nodes running the same merge logic version?
- Could older clients omit causal context?
- Were unknown fields dropped?
- Is a migration or backfill in progress?

### Step 7 — Verify Business Impact

- Were there oversells or duplicate allocations?
- Were revoked permissions restored?
- Were payments, emails, or events emitted twice?
- Is compensation or reconciliation required?

### Step 8 — Recover Safely

Use the engine's **official** repair/rebuild/restore tools under approved procedures. Never delete tombstones manually, tweak timestamps, or force a replica winner without understanding downstream impact.

### Step 9 — Close and Prevent Recurrence

- Save timeline, seed, and minimal counterexample.
- Separate transport, merge, metadata, and business root causes.
- Add targeted regression tests.
- Update retention/repair schedules, telemetry, and policies.
- Audit the affected key cohort if needed.

---

## 37. Exercise 1: ACI and Merge Order

Given three states:

~~~text
A = {replicaA: 4}
B = {replicaB: 3}
C = {replicaA: 2, replicaC: 5}
~~~

Using per-actor max G-Counter merge:

1. Compute `merge(A,B)`.
2. Compute `merge(B,A)`.
3. Compute `merge(merge(A,B),C)`.
4. Compute `merge(A,merge(B,C))`.
5. Compute `merge(A,A)`.
6. What is the final total value?
7. If `max` were replaced with `sum`, what error occurs when B arrives twice?

**Hint:** The final state under max is `{replicaA:4,replicaB:3,replicaC:5}`, with value 12. Merge does not depend on delivery order or duplicates.

---

## 38. Exercise 2: LWW and Clock Skew

A record receives two updates:

~~~text
Real time:
  A writes status=READY at 10:00:00.
  A gets ACK.
  B writes status=CANCELLED at 10:00:01.

Assigned timestamps:
  A: 10:05:00
  B: 09:59:00
~~~

1. Which status wins under timestamp-based LWW?
2. Does it pick the write that occurred "later" in real time?
3. If B did not see A's write and they are concurrent per causal metadata, what other policy might fit?
4. If both timestamps match, what tie-breaker is needed?
5. If business rules forbid transitioning CANCELLED back to READY, is picking the max timestamp enough?
6. How would you write different test oracles for an `LWW register` versus an `Order state machine`?

**Hint:** Comparing physical timestamps validates only the comparator's winner, not linearizability.

---

## 39. Exercise 3: Tombstones and Offline Replicas

~~~text
T0: K=v1 on A/B/C.
T1: C offline.
T2: A/B delete K with tombstone version 9.
T3: Tombstone GC happens.
T4: C returns with K=v1 version 7.
~~~

1. What could cause K to resurrect?
2. Why is testing immediately at T2 insufficient?
3. Under which contract should repair/rejoin be tested before and after tombstone GC?
4. If log retention expires before C returns, is a full resync required?
5. Which oracle inspects values, and which inspects metadata?
6. How do you ensure production retention is never altered just to reproduce this?

---

## 40. Exercise 4: Convergent Inventory That Oversells

~~~text
Capacity=2.
Region A offline confirms 2 units.
Region B offline confirms 2 units.
After merge: sold=4 everywhere.
~~~

1. Does the convergence test pass?
2. Does the business invariant test pass?
3. Is the PN-Counter merge wrong, or is the allocation policy wrong?
4. If business requires availability in both regions, how do escrow/pre-allocated quotas help?
5. If uniqueness cannot be enforced offline, what state should the API return before obtaining authority?
6. If confirmation emails went out on both sides, what compensation is required?

---

## 41. Exercise 5: Building a Java Test Harness

Extend the `GCounter` class tests to:

- Generate N random states with a fixed seed.
- Shuffle and merge across many permutations.
- Inject duplicates into the event/state stream.
- Assert ACI over valid states.
- Log the minimal failing seed/trace.
- Reject negative counts and overflows.
- Test invalid actor IDs and empty states.
- Measure metadata size as N actors grow.
- Exercise crash/snapshot restore in integration tests.
- Separate merge-function unit tests from network replication tests.

**Requirement:** Never use unseeded random timestamps as an oracle; results must be reproducible.

---

## 42. Exercise 6: Designing a Multi-Region Test Matrix

An application uses:

~~~text
Region A and Region B.
Wishlist uses add-wins OR-Set.
Profile nickname uses LWW register.
Inventory uses transactional conditional allocation.
Search index consumes CDC eventually.
Clients can stay offline for 24 hours.
~~~

Design at least ten test cases, each detailing:

1. Initial setup/version.
2. Writers and operations.
3. Fault schedule.
4. Expected conflict behavior.
5. Convergence oracle.
6. Domain invariant.
7. Read mode/source.
8. Time budget and outcome classification.
9. Telemetry.
10. Cleanup.

Hints: concurrent adds, add/remove, clock skew, tied timestamps, delete + stale rejoin, 24h offline, duplication, leader failover, conditional inventory race, CDC lag.

---

## 43. Exercise 7: Critiquing an Unsound Claim

An engineering team states:

> "The system is eventually consistent because after 10 seconds all replicas held identical values. Therefore no data can be lost, inventory cannot oversell, sessions always get read-your-writes, and search is always accurate."

Point out the unsupported conclusions:

- Observing equality once does not prove every history converges.
- Merging may select a winner while discarding valid updates.
- LWW does not automatically preserve real-time order.
- Deletes/TTL and stale rejoins remain untested.
- Business invariants differ from convergence.
- Read-your-writes is a distinct session guarantee.
- Search/index freshness differs from source replication.
- ACK durability across failover differs from convergence.
- Timed-out/`UNKNOWN` writes must be evaluated.
- Repair, log retention, and schema evolution can introduce delayed failures.

Rewrite this into a scoped test statement, for example:

> "In staging, under policy X, once writes stop and connectivity recovers, replicas A/B/C for key cohort K reach identical logical state within deadline D across N runs. This result does not replace tests for inventory invariants, durability, or read-your-writes."

---

## 44. Convergence Test Design Checklist

Before declaring a conflict policy safe, verify:

- [ ] Entity/key scope and replication topology are documented.
- [ ] Conflict policy is specified per field/operation.
- [ ] "Equivalent state" is defined (values/versions/tombstones).
- [ ] Business invariants are verified independently of convergence.
- [ ] Concurrent writes are tested under both delivery orders.
- [ ] Duplicates/replays are tested against idempotency semantics.
- [ ] Merge functions satisfy ACI or algorithm-specific properties.
- [ ] Version vectors/dots/context are preserved where required.
- [ ] Tied timestamps and clock skew have been tested.
- [ ] Concurrent delete vs. add has explicit expected behavior.
- [ ] Tombstone GC and stale replica rejoin have been tested.
- [ ] TTL, log retention, and offline horizons are accounted for.
- [ ] Crashes during copy/repair/merge do not drop committed history.
- [ ] Membership migrations and catch-up preserve metadata.
- [ ] Read-your-writes/session consistency has dedicated tests.
- [ ] Search/GSI/caches and sources have separate freshness contracts.
- [ ] Multi-region conflict policy is tested under actual product mode.
- [ ] Mixed-version schemas/rolling upgrades are tested.
- [ ] Idempotency ledgers and external side effects enforce invariants.
- [ ] Fault injection runs only in approved environments.
- [ ] Tests capture seeds, traces, request IDs, and `UNKNOWN` outcomes.
- [ ] Convergence deadlines are distinguished from eventual proofs.
- [ ] Metrics cover repair lag, conflicts, sibling counts, and business anomalies.
- [ ] Runbooks exist for mismatches and tombstone resurrection.
- [ ] Never report "PASS" when environmental preconditions are unmet.

---

## 45. Summary

A distributed NoSQL system can "converge" in several senses. What matters is knowing **what it converges to, through which mechanism, and under which conditions**.

Key takeaways to remember:

1. **Replication, conflict detection, resolution, and convergence are distinct layers.** Successful message delivery alone does not prove a valid merge.
2. **Commutativity, associativity, and idempotence** are core properties for many state-based CRDTs; testing merges across arrival orders and duplicates exposes bugs early.
3. **Identical final state is insufficient**: LWW can silently drop concurrent updates, counters can converge negative, and inventory can oversell.
4. **Oracles must match actual policy**: LWW winners, MV siblings, OR-Set add/remove rules, G-Counter per-actor max, and domain state machines require different expected outcomes.
5. **Clock skew, tied timestamps, deletes/tombstones, and long-offline replicas** are critical test cases whose bugs often appear only after GC or rejoin.
6. **Anti-entropy/repair is a progress condition**: convergence cannot occur if needed history is lost or replication stays blocked.
7. **Distinguish convergence tests from stronger consistency tests**: linearizability, RYW, transactional atomicity, durability, and business invariants do not come automatically from eventual convergence.
8. **Different NoSQL engines behave differently**: Cassandra regular writes, MongoDB primary replication, DynamoDB global modes, CouchDB revision conflicts, Redis variants, and Cosmos DB cannot share a single unverified oracle.
9. **Tests must be reproducible** via seeds, invocation/response histories, fault schedules, versions/watermarks, and telemetry.
10. **Outcomes must carry explicit scope and bounds**: report `PASS_CONVERGENCE`, `FAIL_SEMANTICS`, `FAIL_BUSINESS_INVARIANT`, `FAIL_SLO`, or `INCONCLUSIVE` clearly.

**Key takeaway: "Convergence testing asks not only whether replicas eventually look the same, but also whether they preserved every allowed change, resolved conflicts under published rules, and upheld every business invariant throughout synchronization."**
