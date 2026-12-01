# CRDTs and the Conditions for Operations to Converge

## 1. Two Devices Editing the Same Data Offline

A note-taking app runs on a phone and a laptop. The user is working offline:

- Phone A adds the tag `important` to note `N42`.
- Laptop B adds the tag `review` to that same note.
- For several minutes, A and B cannot exchange data.
- When connectivity recovers, the system must synchronize both copies.

If implemented as "whichever record has the larger `updatedAt` overwrites the whole document," the system may keep `review` and lose `important`, or vice versa.

A model can preserve both tags by treating `tags` as a **grow-only set** and using set union:

\[
\{\text{important}\}\cup\{\text{review}\}
=\{\text{important},\text{review}\}
\]

If merged in the opposite order, the result is identical:

\[
A\cup B=B\cup A
\]

If the same copy arrives again, the result remains unchanged:

\[
A\cup A=A
\]

These properties form the foundation of a family of data structures called **CRDTs — Conflict-free Replicated Data Types**.

However, if A and B both book **the very last ticket**, you cannot swap in set union for business logic and let both bookings succeed. The final state may converge to "two bookings" yet still **violate the single-ticket limit**.

This is the central theme of the **NoSQL Databases — Conflict and Synchronization** lesson:

> **CRDTs allow replicas to converge despite concurrent updates, differing delivery orders, or intermittent connectivity. Yet only operations with matching semantics and merge protocols converge properly; convergence does not guarantee preserving every business invariant.**

### Learning Objectives

After this lesson, you will be able to:

1. Distinguish *eventual consistency*, *strong eventual consistency*, and business safety.
2. Explain **state-based**, **operation-based**, and **delta-state CRDTs**.
3. State the algebraic conditions **associativity, commutativity, and idempotency** for state merging.
4. Describe a **join-semilattice**, partial orders, and inflationary updates.
5. Explain why duplicate, reordered, or dropped messages affect different CRDT designs differently.
6. Implement G-Counters and PN-Counters using per-replica component vectors.
7. Understand G-Sets, 2P-Sets, OR-Sets, *add-wins*, *remove-wins*, LWW-Registers, and MV-Registers.
8. Analyze **causal contexts**, dots/tags, version vectors, and tombstone garbage collection.
9. Evaluate metadata cost, bandwidth, anti-entropy, replica identity, and offline recovery.
10. Design convergence tests under partitions, reordering, duplicate deliveries, and replica restarts.
11. Identify CRDT limits regarding quotas, uniqueness, money, inventory, and authorization.
12. Determine when to supplement with escrow, transactions, conditional writes, consensus, or compensation.

## 2. What Is a CRDT—and What Is It Not?

A **CRDT** is a data structure designed so replicas can accept concurrent updates and **converge to equivalent states** under explicit assumptions, often without requiring a central conflict-arbitration step on every update.

The name "conflict-free" does **not** mean:

- No concurrent updates occur.
- No temporary divergence exists between replicas.
- Every operation preserves the exact intent users wanted.
- The newest global result is immediately readable during a network partition.
- Every write can always be accepted.
- Every business invariant is protected automatically.
- You do not need to track which updates occurred.
- You do not need synchronization or metadata storage.
- Nothing goes wrong if a replica resets, loses state, or receives untrusted inputs.

A properly designed CRDT resolves **disagreements over how to merge data**, while the wider system must still handle **transport, durable storage, identity, authorization, crash recovery, and business requirements**.

### 2.1. Glossary

| Concept | Explanation |
|---|---|
| **Replica** | A copy of CRDT state capable of accepting local updates |
| **Concurrent updates** | Two updates with no causal happens-before relation |
| **Causal order** | The "happens-before" relationship between events |
| **Merge/join** | Function combining two states per CRDT rules |
| **Inflationary update** | Update that only moves forward in the partial order, never backward |
| **Semilattice** | Structure with a join operation yielding a least upper bound |
| **Anti-entropy** | Mechanism for exchanging and repairing state across replicas |
| **Delta** | A mergeable partial change sent instead of full state |
| **Dot/tag** | Unique identifier attached to an add or update event |
| **Version vector** | Metadata reflecting observed updates per source |
| **Tombstone** | Deletion marker retained to prevent resurrecting stale data |
| **Causal stability** | Condition where an event is stable across replicas, enabling compaction |
| **Strong eventual consistency (SEC)** | Replicas having integrated the same set of updates hold equivalent state, under proper transport/implementation assumptions |

## 3. Eventual Consistency vs. Strong Eventual Consistency

### 3.1. Eventual Consistency

A common guarantee: if new writes stop and networking/sync recovers, replicas will eventually converge.

However, the phrase "eventually consistent" alone does not specify:

- Which exact merge rule applies.
- Whether concurrent updates can be lost.
- When an update counts as committed.
- How long convergence takes.
- Whether certain versions take precedence during conflicts.
- Which operations may run offline.

### 3.2. Strong Eventual Consistency

Under the standard CRDT model, SEC can be stated as:

> If two replicas have integrated **the exact same set of updates** for an object under valid rules, they must hold **observationally equivalent state**, regardless of the order in which concurrent updates were integrated.

Additionally, for all replicas to eventually receive the same set of updates requires **eventual dissemination**—valid accepted updates must eventually reach every replica needing sync, assuming the system is not partitioned forever and data is not permanently lost.

**SEC does not promise bounded latency, linearizability, multi-object snapshots, or global uniqueness.**

### 3.3. Two Independent Questions

1. **Convergence safety:** once replicas receive the same information, does merging always yield the same result?
2. **Dissemination liveness:** does that information actually reach every replica that needs it?

Even a mathematically perfect join cannot let B observe A's update if the system permanently loses both state and every copy of that update.

### 3.4. Example of Convergent Yet Business-Incorrect Behavior

```text
A offline: reserve ticket T42 for user X.
B offline: reserve ticket T42 for user Y.

After sync:
  reservations = {X, Y}
```

The reservation set **converges cleanly** so both A and B end up with `{X,Y}`, yet one ticket was promised to two people. The CRDT satisfies convergence without protecting:

\[
\#confirmedReservations(T42)\le1
\]

## 4. Why "Overwrite with the Newest Copy" Is Not Always Enough

A common strategy is Last-Write-Wins (LWW). Each record carries a timestamp or version order, and replicas pick one "winner."

Example:

```json
{
  "noteId": "N42",
  "tags": ["important"],
  "updatedAt": "2026-11-14T10:00:01Z"
}
```

While offline, B holds:

```json
{
  "noteId": "N42",
  "tags": ["review"],
  "updatedAt": "2026-11-14T10:00:02Z"
}
```

If B wins, tag `important` is lost. A system with a completely deterministic winner rule can still **discard concurrent intent**.

### 4.1. Convergence Differs from Zero Lost Updates

LWW with a deterministic total comparator converges to the same winner once every replica sees the same candidates. Yet that convergence may mean "accepting loss of the losing update."

### 4.2. Physical Clocks Introduce Risk

Client-supplied `updatedAt` values can skew due to:

- Misconfigured device clocks.
- Timezone mismatches / clock skew.
- NTP clock steps.
- Clients staying offline for hours.
- Low-resolution timestamps.
- Identical timestamps from two writers.

An LWW register needs a comparison rule with a **well-defined total order**, including deterministic tie-breaking by replica ID or operation ID. That secures convergence, **without proving the winner happened "last" in real time**.

### 4.3. Choose the CRDT Type by Semantics

For a `tags` field needing both additions preserved, an OR-Set fits better than document-wide LWW. For a scalar preference where the product intentionally accepts "one value wins," LWW may suffice. For concurrent edits needing multiple options preserved, an MV-Register fits better.

**Choosing a CRDT starts from how the product defines the meaning of concurrent operations—not merely sync speed.**

## 5. State-Based CRDTs: Merging State Instead of Replaying Commands

In a **state-based CRDT** (also called a *convergent replicated data type*, CvRDT), each replica holds state \(s\), local updates produce a new state, and replicas exchange states or sufficient mergeable summaries.

```mermaid
flowchart LR
    A["Replica A: state A"] --> M["join(A,B)"]
    B["Replica B: state B"] --> M
    M --> C["Merged state"]
    C --> A
    C --> B
```

The centerpiece is a join operation \(\sqcup\) with algebraic properties ensuring different delivery schedules never yield different outcomes.

### 5.1. Partial-Order Model

Let \(S\) be the set of valid states. Define \(x\sqsubseteq y\) as "\(y\) already contains at least all information represented by \(x\)" in the data model.

For a grow-only set:

\[
A\sqsubseteq B \iff A\subseteq B
\]

An inflationary update:

\[
s\sqsubseteq update(s)
\]

never discards information needed for reconciliation.

### 5.2. Join-Semilattice

A **join-semilattice** gives every pair of states \(a,b\) a least upper bound \(a\sqcup b\)—the state containing information from both under the partial order without adding anything unnecessary within \(S\).

The join must satisfy:

**Commutative:**

\[
a\sqcup b=b\sqcup a
\]

**Associative:**

\[
(a\sqcup b)\sqcup c=a\sqcup(b\sqcup c)
\]

**Idempotent:**

\[
a\sqcup a=a
\]

Because of these three laws:

- Merging A then B or B then A yields the same result.
- Grouping merges in any parenthesization yields the same result.
- Receiving the same state or delta repeatedly leaves state unchanged.

### 5.3. Relation to Partial Order

Equivalently:

\[
a\sqsubseteq b\iff a\sqcup b=b
\]

If \(a\sqsubseteq b\), \(b\) already subsumes \(a\)'s information, so joining \(a\) into \(b\) leaves \(b\) unchanged.

### 5.4. Common Join Operations

| Data Structure | Join | Notes |
|---|---|---|
| Grow-only set | Set union \(\cup\) | Does not support direct removal |
| G-Counter components | Per-element `max` | Each replica increments only its own entry |
| Grow-only boolean flag | Logical OR | Once `true`, never reverts to `false` |
| Monotonic bitset | Bitwise OR | Suitable for "already occurred" markers |
| Version-vector entries | Per-actor `max` | Causal metadata, not a business counter |
| Map of semilattices | Per-key join | Key deletion/tombstones must be defined |
| LWW register | Max by total comparator | Can discard a concurrent value |
| OR-Set | Join add tags + causal remove metadata | Cannot simply union raw elements |

There is no universal rule saying "using `max` on anything makes it a CRDT." Operations must match the semantic structure of each type.

## 6. Three Commonly Overlooked Conditions of State-Based CRDTs

A sound state-based implementation is more than a method named `merge`.

### 6.1. Every Local Update Must Be Inflationary

If current state is \(s\) and an update yields \(s'\), it must hold that:

\[
s\sqsubseteq s'
\]

under that CRDT's partial order.

Consider a G-Counter whose components only increase. If a node resets its component from 100 back to 0 on restart while keeping the same replica identity, it stepped **backward** in the order and can lose counts or corrupt state on further writes.

### 6.2. The Merge Must Be a True Join

Consider two sets:

```text
A = {a}
B = {b}
```

The operation:

```text
merge(A,B) = A
```

is not commutative. The operation:

```text
merge(A,B) = union(A,B)
```

satisfies all required properties for a grow-only set.

### 6.3. Accepted Information Must Be Exchangeable

If A accepted an update, then had its disk wiped before any other replica received that update, no join operation can conjure lost data out of thin air.

Define durability, delta persistence, anti-entropy, replication health, and recovery.

## 7. Anti-Entropy: Propagating State Between Replicas

State-based CRDTs typically exchange state periodically via gossip or on-demand sync upon reconnection.

```mermaid
sequenceDiagram
    participant A as Replica A
    participant B as Replica B
    Note over A,B: Initially both have state 0
    A->>A: update local a=2
    B->>B: update local b=1
    Note over A,B: Network outage
    A->>B: state A
    B->>B: merge(B,A)
    B->>A: state B
    A->>A: merge(A,B)
    Note over A,B: Both have equivalent state
```

### 7.1. Exchange Order Should Not Matter

Because join is commutative, associative, and idempotent, messages from A and B can arrive reordered or duplicated without corrupting state-based merges.

### 7.2. Yet "Eventual Delivery" Is a Real Assumption

If a replica remains permanently partitioned, it cannot receive updates from the rest of the cluster. SEC does not require the system to "guess" unseen updates.

### 7.3. Anti-Entropy Has Real Costs

- Bandwidth to exchange state.
- CPU for merging.
- Disk I/O for persisting merged state.
- Causal metadata size.
- Sync duration after long offline periods.
- Membership and replica identity coordination.
- Amplified traffic when many replicas sync pairwise.

Optimize according to state size and update patterns.

## 8. Operation-Based CRDTs: Sending Effects Instead of Full State

In an **operation-based CRDT** (CmRDT), a replica prepares an operation against local state and broadcasts an **effect** for other replicas to apply.

```text
A: prepare(add("important")) -> effect E1
B: prepare(add("review"))    -> effect E2

Replica X applies E1, E2.
Replica Y applies E2, E1.
```

To converge, effects of **concurrent** operations must commute within the model, or the protocol must supply ordering/causal metadata to reach the same result.

### 8.1. Core Differences from State-Based

| Aspect | State-Based | Operation-Based |
|---|---|---|
| Exchanged payload | Joinable full state or delta-state | Operations / effects |
| Duplicate messages | Idempotent join tolerates duplicates | Usually needs exact delivery contract or dedup |
| Reordering | Join tolerates reordering | Concurrent ops must commute; causal dependencies must be respected |
| Message loss | Anti-entropy resyncs state | Needs retransmission, recovery log, or snapshot fallback |
| Metadata | Can grow with replicas/elements | Smaller payload, yet needs causal context / dedup |
| Transport requirement | Eventual dissemination | Standard designs often require reliable causal broadcast |
| Best suited for | State sync / offline snapshots | Streaming operations when infrastructure supports it |

### 8.2. Why Does `increment(1)` Need Duplicate Delivery Care?

Additive increments commute:

\[
(x+1)+1=(x+1)+1
\]

so distinct increments can apply in any order. Yet if **the same single increment event** `E1` is delivered twice:

```text
count=0
apply E1(+1) -> 1
apply E1(+1) -> 2
```

that is a duplicate effect. Commutativity **does not imply idempotency**.

An operation-based counter tolerating duplicate deliveries needs exactly-once delivery within protocol bounds, **durable unique op IDs + deduplication**, or turning the operation into an idempotently joinable effect by design.

### 8.3. Causal Delivery and Dependencies

One operation can depend on an earlier operation:

```text
E1: add element with tag t1
E2: remove observed tag t1
```

If `E2` is applied before `E1` without sufficient causal context, the replica may let `t1` "resurrect."

Implementations either require **causal delivery** or use metadata, buffering, and specialized designs to preserve semantics under network reordering. Never claim every op-based CRDT unconditionally tolerates arbitrary permutations and duplicates.

### 8.4. Specify Transport Guarantees Explicitly

During design, answer:

- Can updates be dropped?
- Are there redeliveries?
- Is there a durable operation log?
- Are messages along the same causal chain ordered?
- Are actor/op IDs unique?
- Where does a replica offline for weeks fetch missed history?
- Is deduplication metadata ever purged?
- Is there a snapshot-sync fallback?

Data type convergence **depends** on the system actually upholding these assumptions.

## 9. Delta-State CRDTs: Exchanging Changes While Preserving Join

**Delta-state CRDTs** combine smaller wire transfers with join-semilattice semantics: a local update generates a **delta state** \(\delta\) that joins directly into state:

\[
s' = s\sqcup \delta
\]

For example, a counter map spans 1,000 replicas, yet only A increments its entry from 10 to 11: instead of shipping the entire vector, send a delta containing just enough to join.

### 9.1. A Delta Is Not Simply a `+1` Command

If the delta is:

```text
{A: 11}
```

and join uses `max`, receiving it twice does not inflate the count.

If the delta were merely:

```text
increment 1
```

that is an operation, not a delta-state CRDT with an idempotent join.

### 9.2. Delta Dissemination Has Conditions

Some delta-CRDTs require **causal delta-merging conditions** to preserve semantics, especially structures with removals or causal contexts. Not every arbitrary "send a diff" qualifies as a valid delta-state CRDT.

### 9.3. Advantages and Costs

- Fewer bytes transferred for small edits.
- Deltas can be batched.
- Requires delta buffering and compaction.
- Long-offline peers may still require full state/snapshots.
- Must track what was received via versions or causal contexts.
- Some deltas carry more metadata than business payload.

## 10. Grow-Only Counter (G-Counter): The Simplest CRDT Example

Suppose two replicas A and B count non-decreasing interactions.

Instead of a single integer, each replica maintains a vector:

\[
G=[g_A,g_B]
\]

Rules:

- A increments only A's own \(g_A\).
- B increments only B's own \(g_B\).
- Join takes **component-wise `max`**.
- The displayed value is the sum of components.

\[
merge(G,H)_i=\max(G_i,H_i)
\]

\[
value(G)=\sum_i G_i
\]

### 10.1. Offline Execution Example

Initially:

```text
A sees [0,0] -> value 0
B sees [0,0] -> value 0
```

A increments twice:

```text
A = [2,0]
```

B increments once:

```text
B = [0,1]
```

After merge:

\[
merge([2,0],[0,1])=[2,1]
\]

Total:

\[
value([2,1])=2+1=3
\]

### 10.2. Why Not Merge by Vector Addition?

If you defined:

```text
merge(A,B) = A+B
```

then:

```text
merge([2,0],[0,1]) = [2,1]
merge([2,1],[0,1]) = [2,2]   // B gets counted twice!
```

Not idempotent. With `max`:

```text
merge([2,1],[0,1]) = [2,1]
```

### 10.3. Why Not Store a Scalar and Take `max`?

If A has count 2 and B has count 1, `max(2,1) = 2` drops B's independent increment.

A per-replica vector isolates **independent contributions**, so summing after merge gives 3.

### 10.4. Preconditions for Use

- Replica IDs are unique and stable across the sync scope.
- Each actor increments only its own component in the model.
- Component values never decrease across restarts or restores.
- Components are never arbitrarily deleted.
- Integer overflow is handled.
- The actor set does not grow unboundedly without a compaction plan.
- Counts do not imply "at most one right granted" when multiple replicas decide concurrently.

### 10.5. Interaction Counts vs. Money

G-Counters suit telemetry and view counts meaning "increments accepted across actors" once duplicate operations are deduplicated at the source. They never stop two replicas from issuing the same serial number or exceeding a budget.

## 11. Java 17: Implementing a Simple State-Based G-Counter

This snippet demonstrates `max` merging and summing components. It does **not** implement durable storage, membership, or transport. Production code must secure identity and recovery.

```java
import java.util.HashMap;
import java.util.Map;
import java.util.Objects;

public final class GCounter {
    private final String localReplicaId;
    private final Map<String, Long> components = new HashMap<>();

    public GCounter(String localReplicaId) {
        this.localReplicaId = Objects.requireNonNull(localReplicaId);
        if (localReplicaId.isBlank()) {
            throw new IllegalArgumentException("Replica ID is blank");
        }
    }

    // Only the local actor may increment its own component.
    public synchronized void increment(long amount) {
        if (amount <= 0) {
            throw new IllegalArgumentException("amount must be positive");
        }

        long current = components.getOrDefault(localReplicaId, 0L);
        components.put(localReplicaId, Math.addExact(current, amount));
    }

    // Return an independent snapshot so callers cannot mutate internals.
    public synchronized Map<String, Long> snapshot() {
        return Map.copyOf(components);
    }

    // Pointwise max state join.
    public synchronized void merge(Map<String, Long> remoteState) {
        Objects.requireNonNull(remoteState);
        for (var entry : remoteState.entrySet()) {
            String actor = Objects.requireNonNull(entry.getKey());
            Long incoming = Objects.requireNonNull(entry.getValue());

            if (incoming < 0L) {
                throw new IllegalArgumentException(
                    "G-Counter component must be non-negative"
                );
            }

            components.merge(actor, incoming, Math::max);
        }
    }

    public synchronized long value() {
        long sum = 0L;
        for (long component : components.values()) {
            sum = Math.addExact(sum, component);
        }
        return sum;
    }

    public static void main(String[] args) {
        var a = new GCounter("replica-A");
        var b = new GCounter("replica-B");

        a.increment(2L); // A: {replica-A:2}
        b.increment(1L); // B: {replica-B:1}

        // A and B receive data in two arbitrary orders.
        a.merge(b.snapshot());
        b.merge(a.snapshot());

        System.out.println(a.value()); // 3
        System.out.println(b.value()); // 3

        // Re-delivering the same state does not increment again.
        a.merge(b.snapshot());
        a.merge(b.snapshot());
        System.out.println(a.value()); // still 3
    }
}
```

### 11.1. What Does This Code Demonstrate?

- Independent replicas increment their own components.
- Joining via `max` makes duplicate state exchanges safe.
- Replicas holding the same information compute the exact same sum.
- `Math.addExact` catches 64-bit integer overflow rather than wrapping silently.

### 11.2. What Does This Code Not Protect?

- No disk persistence of state.
- No component recovery after restart.
- Two processes could configure duplicate replica IDs.
- No defense against clients forging remote components.
- No bound on actor count in the map.
- No authentication or authorization.
- No anti-entropy retries.
- No deduplication of business requests before calling `increment`.
- No snapshot schema versioning.
- If multiple devices share a replica ID and increment from stale snapshots, contributions collide or disappear.

The key lesson: **CRDT correctness resides in state and merge invariants, not just a few lines of `Math.max`.**

## 12. PN-Counter: Supporting Both Increments and Decrements

G-Counters only increase. To support decrements, a **PN-Counter** pairs two G-Counters:

- \(P\): increments.
- \(N\): decrements.

\[
value(P,N)=\sum_i P_i-\sum_i N_i
\]

Join applies independently per vector:

\[
merge((P,N),(P',N'))=(P\sqcup P', N\sqcup N')
\]

### 12.1. Example

Initially:

```text
A: P=[0,0], N=[0,0]
B: P=[0,0], N=[0,0]
```

A increments by 5:

```text
A: P=[5,0], N=[0,0]  -> value=5
```

B decrements by 2 offline:

```text
B: P=[0,0], N=[0,2]  -> value=-2
```

After merge:

```text
P=[5,0], N=[0,2]
value=5-2=3
```

### 12.2. PN-Counters Can Go Negative

If B decrements before observing A's increment, B reads `-2`. Even after merging, if total decrements exceed total increments, the value turns negative.

This is **not a convergence bug**. A PN-Counter is designed to merge increments and decrements—not to enforce:

\[
value\ge0
\]

### 12.3. Mistake: Using a PN-Counter for Remaining Seats

Both replicas observe one remaining seat and each decrements by 1. After merging, the value becomes `-1`. The system accurately summed both decrements without protecting the non-negative bound.

Reservations require escrow/bounded counters or an authoritative coordinator.

## 13. Grow-Only Set and Two-Phase Set

### 13.1. G-Set

A **grow-only set** supports only `add(e)`.

State:

\[
S\subseteq Elements
\]

Update:

\[
add(S,e)=S\cup\{e\}
\]

Merge:

\[
merge(A,B)=A\cup B
\]

Characteristics:

- Simple, clean join.
- No deletion.
- Fits irrevocable facts in a model, such as "message IDs observed," given proper storage/retention.
- Can grow unboundedly; lifecycle planning is needed.

### 13.2. Two-Phase Set (2P-Set)

A 2P-Set tracks:

- \(A\): added elements.
- \(R\): removed elements.

\[
contains(e)\iff e\in A\land e\notin R
\]

Merge:

\[
(A_1,R_1)\sqcup(A_2,R_2)
=(A_1\cup A_2,\ R_1\cup R_2)
\]

### 13.3. Limitation of 2P-Set

Once `e` enters \(R\), it **can never be re-added** under that same identity in a 2P-Set, even if the app invokes `add(e)` again.

"A user can remove a tag and later re-attach it" is an everyday requirement, making 2P-Set unsuitable there. Supporting add–remove–re-add under concurrency calls for a richer set CRDT such as an OR-Set.

## 14. Observed-Remove Set (OR-Set): Removing Only What Was Observed

An OR-Set solves this scenario:

- A adds `important`.
- B also independently adds `important`.
- A removes the addition it observed.
- B concurrently adds without having seen A's removal.

Storing only a raw set `{important}` makes it impossible to distinguish independent additions or capture removal intent accurately.

### 14.1. Unique Tag per Addition

Each addition mints a **unique tag/dot**:

```text
add("important", tag=A:7)
add("important", tag=B:3)
```

State can be represented as:

```json
{
  "adds": {
    "important": ["A:7", "B:3"]
  },
  "removedTags": []
}
```

### 14.2. Remove Affects Only Observed Tags

Suppose A only saw `A:7` and removes `important`:

```text
remove("important") at A:
  mark tag A:7 as removed
```

Meanwhile B concurrently adds `B:3`:

```text
B: add("important", B:3)
```

After merge:

```text
adds        = {A:7, B:3}
removedTags = {A:7}
visibleTags = {B:3}
contains("important") = true
```

This illustrates **add-wins semantics**: a concurrent add unseen by the remove survives.

### 14.3. Why Not Simply Delete the Key from the Map?

If A deletes the local entry while B still retains the old add, a naive union merge brings the entry back even when B only held **the exact old tag** A intended to delete.

For removals to stick, state must retain metadata letting replicas see **which tags were removed**, or an equivalent causal-context representation.

### 14.4. Re-Adding After Removal

After tag `A:7` is removed, A can add the element again with a fresh tag `A:8`. The new tag is distinct from the removed addition:

```text
adds        = {A:7, A:8}
removedTags = {A:7}
visibleTags = {A:8}
```

### 14.5. Multiple Implementation Variants Exist

Some OR-Sets store explicit tombstones; others use causal contexts or dotted version vectors to compress metadata. Do not assume every implementation literally stores two JSON fields `adds` and `removedTags` as shown.

**What matters is add/remove semantics and merge rules**, not one illustrative schema.

## 15. Add-Wins and Remove-Wins Are Distinct Business Choices

When add and remove happen **concurrently**:

| Variant | Outcome for the Same Element | Suitable When |
|---|---|---|
| **Add-wins** | Concurrent add survives | Tags, non-sensitive memberships |
| **Remove-wins** | Concurrent remove takes priority | Workflows where deletion is decisive |
| **LWW-element-set** | Higher timestamp/order wins | Dropping the losing update is acceptable |
| **Multi-value resolution** | Retains conflict for user decision | Interactive conflict resolution required |

### 15.1. Remove-Wins Requires a Different Protocol

You cannot turn an add-wins OR-Set into remove-wins simply by renaming a function. Remove-wins generally requires removal/causal metadata or different rules so a concurrent add is invalidated.

### 15.2. Authorization Cannot Rely on "Remove-Wins" Alone When Immediate Revocation Is Required

Suppose access is revoked in region A while region B is offline. Even if the datatype uses remove-wins and eventually converges to "no access," offline B can still grant access from stale state in the meantime.

**Eventual convergence does not substitute for consistent security enforcement.** Short token expirations, revocation authorities, or fail-closed checks are needed depending on the use case.

### 15.3. Question the Intent

"A user can re-add a tag after deleting it" differs from "once banned, a user cannot rejoin a group on their own." Choose the data type to match domain rules, not merely for automatic merging.

## 16. LWW-Register: Converging by Selecting One Winner

A **register** holds a single scalar value, such as `displayName`. An LWW-Register stores the value alongside an **order key**:

```text
(value, timestamp, tieBreaker)
```

Merging picks the value with the larger order key under a defined comparator:

\[
join(a,b)=\max_{\prec}(a,b)
\]

When the comparator defines a stable total order, `max` is associative, commutative, and idempotent over that representation.

### 16.1. Equal Timestamps Need a Tie-Breaker

Given:

```text
A: (value="Mai", time=100, actor="A")
B: (value="Lan", time=100, actor="B")
```

if replicas compare only timestamps, one may pick Mai and another Lan depending on arrival order.

Define a deterministic rule such as comparing `(timestamp, actorId, operationId)`. If identical order keys ever carry differing payloads, the schema must treat that as an invalid collision or define a further comparator.

### 16.2. Physical Clocks Do Not Determine Causality

If client B's clock is 10 minutes fast, an earlier real-time write by B can beat later writes. LWW selects the winner by **order key**, not necessarily causal order or physical real time.

Logical or hybrid clocks can be used in some designs, provided their assumptions and tie-breaking are understood.

### 16.3. LWW Is a Controlled Lost-Update Policy

If the product wants "one value wins, others need not be kept," LWW fits. If users should see two incompatible changes and choose, use an MV-Register or an explicit conflict-resolution workflow.

### 16.4. LWW Does Not Resolve Transactions

Two payments converging to `PAID` does not mean only one charge occurred; register convergence does not protect external side effects.

## 17. MV-Register: Retaining Concurrent Values

A **Multi-Value Register (MV-Register)** does not pick a single winner when writes are truly concurrent. It preserves all values **not yet causally overwritten by a subsequent write**.

Example:

```text
A offline: title = "Design A"
B offline: title = "Design B"
```

Two concurrent writes:

```text
MVRegister = {"Design A", "Design B"}
```

Once a user sees both and submits:

```text
Causal write: title = "Final Design"
```

if that new write observed both prior versions and carries the appropriate causal context, the earlier versions are superseded:

```text
MVRegister = {"Final Design"}
```

### 17.1. Causal Information Is Required

Inspecting two timestamps cannot tell whether A wrote before B or they wrote concurrently. Version vectors, dots, or equivalent causal metadata distinguish them.

### 17.2. "Retaining Multiple Values" Does Not Mean Keeping Duplicates

Replicas may deliver the same operation multiple times. The CRDT must recognize identical causal versions to avoid spawning endless copies. Identical values produced by two independent operations must also reflect proper causal history per semantics.

### 17.3. Product Cost

An MV-Register can return multiple candidates. UI and backend must decide:

- Should the user pick one?
- Should text auto-merge?
- Should both be audited?
- Can state stay pending in conflict?
- May downstream side effects fire before conflict resolution?

CRDTs preserve information; they do not make human business decisions.

## 18. Causal Order, Version Vectors, and Dots

Understanding OR-Sets and MV-Registers requires understanding causality.

### 18.1. Happens-Before

Event \(e_1\) *happens-before* \(e_2\) if:

- They occur in sequence within the same process, or
- Information from \(e_1\) arrived before \(e_2\) was created, or
- Transitivity holds across intermediate events.

If neither happens before the other under this relation, they are **concurrent**.

### 18.2. Example

```text
A: add(t1) -> send state to B
B: receive -> remove(t1)
```

The remove at B observed add `t1`, so causally the remove follows that add.

Conversely:

```text
A: add(t1)
B: remove(element) without seeing t1
```

These two operations can be concurrent. An add-wins OR-Set preserves `t1`.

### 18.3. Version Vectors

A version vector:

```json
{
  "A": 7,
  "B": 3,
  "C": 0
}
```

represents how many updates per actor a replica has observed in a contiguous-sequence model.

Comparing vectors \(V,W\):

\[
V\preceq W \iff \forall i: V_i\le W_i
\]

If \(V\preceq W\) and \(W\npreceq V\), \(W\) reflects strictly more progress than \(V\). If neither dominates the other, they represent concurrent contexts in the model.

### 18.4. Dots / Tags

A *dot* typically has the form:

```text
(actorId, sequenceNumber)
```

For example `(A,7)` identifies a single event in actor A's sequence. Dots must be **unique across the system scope**; two incarnations of an actor must never both emit `A:7` and be treated as the same event.

### 18.5. Vector Clocks Are Not Physical Clocks

Vector versions represent causality. They do not tell you "11:03:25 UTC" and do not impose a total order over concurrent events.

### 18.6. Causal Contexts Can Be Compacted

Some CRDTs use dotted version vectors, interval representations, or context compaction. Compaction is valid only if it never loses the information needed to separate observed adds from concurrent adds.

## 19. Tombstones: Deletion Does Not Mean Vanishing Completely

In a CRDT set supporting removals, to prevent stale replicas from resurrecting elements, the system typically retains **deletion markers** or an equivalent causal context.

Example:

```text
A: add x (tag A:1)
B: receives add A:1
B: remove x (mark A:1 removed)
A: offline and still has add A:1
```

When A reconnects, B must distinguish `A:1` (already removed) from a brand-new unseen addition.

If B simply deleted the element from state without retaining metadata, a union-like merge from A would restore `x`.

### 19.1. Tombstones Can Grow Without Bound

If a chat system processes millions of adds and removes, tombstone metadata can dwarf live data. Compaction is needed, yet **must never prune recklessly**.

### 19.2. Causal Stability

Historical metadata can be pruned safely only once the protocol proves removed metadata is no longer needed to defend against replays from relevant replicas or update logs.

*Causal stability* captures this condition, though exact mechanics depend on membership, offline replicas, and anti-entropy protocols.

### 19.3. Long-Offline Replicas

A laptop offline for six months holds old state. The server compacted tombstones after 30 days. When the laptop returns, merging without a causal guard can resurrect deleted elements.

Design options:

- Retain tombstones longer than the offline horizon.
- Require a **full resync** protocol for overly stale replicas.
- Reset/rotate replica identity via a controlled procedure.
- Use compacted causal contexts that still preserve sufficient history.
- Allow old replicas only to rebase local operations onto fresh state.
- Re-check authorization in case the account or device was revoked.

Never assume a 30-day metadata TTL is safe for clients offline for six months.

### 19.4. Garbage Collection Is Part of Correctness

A CRDT merge can pass every 10-minute test yet fail after three months due to faulty compaction. Convergence testing must cover **extended offline periods, late messages, and tombstone cleanup**—not just the happy path.

## 20. Replica Identity: A Small Integer Can Cause a Big Bug

For a G-Counter:

```text
A: component A=100
```

If A crashes, loses state, and restarts reusing actor ID A from 0:

```text
A' (still ID A): component A=1
B still holds A=100
merge -> A=100
```

New increments on `A'` are swallowed by `max` because `1` is not greater than `100`.

### 20.1. When Is a Fixed ID Safe?

If state is durably persisted and recovered, keeping a stable actor ID can work—provided counters never regress after restart.

### 20.2. When Is an Incarnation ID Needed?

An actor that suffers total state loss needs a fresh incarnation:

```text
A#incarnation-1
A#incarnation-2
```

However, continually spawning new incarnations inflates vector metadata. Use evidence-backed membership retirement and compaction rather than minting a new UUID on every request.

### 20.3. Device IDs Are Not Automatically Safe Replica IDs

If two browser tabs on one device share an actor ID and increment from two local snapshots, one increment can vanish during merge. Coordinate actor-local updates or give each tab its own actor identity.

### 20.4. Replica Identity Also Has Security Implications

Clients must never be allowed to forge another client's counter component or mint unbounded actors to exhaust memory. Servers need authentication, authorization, bounds, and validation.

## 21. Convergence Does Not Mean Everyone Sees the New Value Immediately

During a network partition:

```text
A: GCounter=[5,0] -> value=5
B: GCounter=[0,4] -> value=4
```

Both replicas accept local writes. Before syncing, reads return 5 or 4 depending on location.

After merge:

```text
A: [5,4] -> 9
B: [5,4] -> 9
```

SEC guarantees identical state once identical information arrives; it **does not guarantee instant cross-device read-your-writes, globally latest reads, or latency bounds**.

### 21.1. Causal Consistency Is a Separate Requirement

An app may require users to see their own edits across devices within a causal session. CRDTs supply the merge foundation, yet session tokens, routing, or sync completion checks may still be needed for that UX.

### 21.2. Multi-Object Snapshots Are a Separate Requirement

A dashboard reading PN-Counter A and G-Set B from two replicas at different sync points can observe an inconsistent cross-aggregate view. CRDTs do not create atomic multi-object snapshots automatically.

### 21.3. Query Indexes Can Still Be Stale

The source CRDT has merged, yet a search index, materialized view, or cache lags behind. Queries against the index can miss updates. Document freshness contracts per read path.

## 22. Which Invariants Can CRDTs Preserve?

CRDTs shine when operations **compose without needing an exclusive decision at execution time**.

Examples:

- Counting interactions toward an eventual total.
- Adding tags to documents.
- Tracking an append-only set of "occurred" facts.
- Aggregating telemetry.
- Merging collaborative edits suited to CRDTs.
- Recording offline notes/metadata with documented conflict semantics.
- Syncing drafts or shopping lists with chosen add/remove semantics.

Yet certain invariants are not closed under local-state merging.

### 22.1. Non-Negativity Invariants

Suppose:

\[
available\ge0
\]

Two independent regions both observe `available=1` and each decrements by 1. Each sees 0 locally, appearing valid. After merging a PN-Counter of those decrements, `available` becomes `-1`.

### 22.2. Global Uniqueness

Two regions simultaneously grant username `alice` to two different accounts. A CRDT set holding usernames cannot pick one "rightful owner" while honoring both promises.

### 22.3. Money Transfers

Increments and decrements converge to the exact arithmetic balance. Yet accepting two overdraft withdrawals offline is already a violation, even if every replica converges to the same negative number.

### 22.4. Permission Revocation

If one region serves reads from stale ACL state, a CRDT eventually converging to "revoked" cannot undo unauthorized access that already happened.

### 22.5. Takeaway

> **Convergence is a property of state merging. Invariant preservation is a property of admitting and executing operations. They must be evaluated separately.**

## 23. Invariant Confluence and Coordination-Free Conditions

A useful lens is asking whether independently valid states remain valid after merging.

Let \(I(s)\) be an invariant on state \(s\). Intuitively, *invariant confluence* requires:

\[
I(a)\land I(b)\ \Longrightarrow\ I(a\sqcup b)
\]

for any states \(a,b\) reachable from **a common ancestor state** via permitted independent operations, under the assumed merge.

### 23.1. Invariant Closed Under Union

If the invariant is simply "the tag set contains only allow-listed tags," and every add is validated against that allow-list, the union of two valid sets remains valid.

### 23.2. Invariant Not Closed Under Merge

Two independent reservations:

```text
a = {seat42 reserved for X}
b = {seat42 reserved for Y}
```

Each local state looks valid with one reservation. Their union contains both X and Y, violating uniqueness.

### 23.3. Analyze the Full Model Carefully

Do not substitute a brief formula for a protocol proof. Specify:

- The common ancestor state.
- Permitted operations.
- The exact merge function.
- Which state the invariant applies to.
- Multi-record constraints.
- Metadata and side effects.
- Rules for offline or unauthorized clients.

Invariant confluence tells you **when coordination can be avoided** for a specific class of operations; it is not a blank check to skip consensus everywhere.

## 24. Escrow and Bounded Counters: Keeping Decrements Within Limits

One way to enforce invariants like:

\[
used\le limit
\]

is **pre-allocating finite consumption rights** across replicas.

Suppose 10 seats remain:

```text
Replica A is granted rights for up to 4 seats.
Replica B is granted rights for up to 3 seats.
Replica C is granted rights for up to 3 seats.
Total granted rights = 10.
```

If each replica confirms bookings strictly within its remaining local rights, regions grant seats locally without ever exceeding 10 overall.

### 24.1. Bounded Counter / Escrow CRDTs

Some designs use CRDTs to represent rights allocation, rights transfers, and consumption so non-negativity invariants hold by protocol.

Do not simply take a plain PN-Counter and call it a "bounded counter." You need explicit **rights accounting** guaranteeing no right is ever created or spent twice.

### 24.2. When One Region Exhausts Its Quota

B may still have demand after using all 3 seats. During a partition, it cannot take more from A without a valid transfer/allocation. It must:

- Wait for sync / rights transfer.
- Reject or mark pending.
- Route the request to a region with spare rights if reachable.
- Use an explicit oversell policy **only if the business genuinely permits it**, never silently.

### 24.3. Transferring Rights Must Also Be Exact

A transfer of 2 rights from A to B must never apply twice upon message redelivery. Use unique transfer IDs, a CRDT rights matrix, or transactions per the chosen algorithm.

### 24.4. When to Use Escrow?

When:

- The invariant maps to finite divisible rights.
- Pre-allocating quotas is acceptable.
- Multi-region offline progress is needed.
- A reliable rights-transfer protocol exists.
- Temporary local scarcity in one region is tolerable.

Do not use escrow when no sensible rights model fits the domain.

## 25. CRDTs and Business-Request Idempotency

**State joining** is idempotent:

\[
s\sqcup\delta\sqcup\delta=s\sqcup\delta
\]

Yet this does **not** mean an API receiving the same user action twice creates only one logical event.

### 25.1. Retried Click Example

A user taps like once; the request times out and the client retries:

```text
POST /like operationId=L42
POST /like operationId=L42
```

If each HTTP attempt triggers a fresh local increment on a G-Counter:

```text
component A: 0 -> 1 -> 2
```

The G-Counter faithfully converges to 2, yet the user's intent was one like. That is **duplicate counting**, not a merge bug.

### 25.2. Deduplicate at the Intent Layer

Use:

```text
(tenantId, userId, operationId)
```

as a unique claim/ledger key. Increment the counter only the first time that operation is accepted.

Alternatively, if business semantics mean "user U liked item I," an OR-Set with element identity `(U,I)` naturally prevents duplicate memberships by design—though add/remove toggling still needs clear rules.

### 25.3. Distinct User Actions Must Stay Distinct

Two separate taps that the product wants counted twice must carry distinct IDs. Never deduplicate all actions from a user just to suppress retries.

### 25.4. Merge Idempotency Differs from Command Idempotency

- State-based merges tolerate duplicate states.
- Op-based effects may need deduplication.
- Business retries need stable intent IDs.
- External side effects need provider/consumer idempotency.

These four forms of idempotency do not substitute for one another.

## 26. CRDTs and Transactions/Consensus Are Not Mutually Exclusive

You can use CRDTs for suitable fields and consensus/transactions for fields requiring strict invariants.

Order example:

```text
Order aggregate:
  paymentStatus -> transactionally controlled
  inventoryReservation -> conditional/transactional
  customerNotes -> CRDT text/map
  viewCount -> G-Counter/PN-Counter per semantics
  collaborativeTags -> OR-Set
```

**A multi-field document need not force every field into the same consistency model.** Still, verify whether your storage/API supports independent updates and schema compatibility cleanly.

### 26.1. Multi-Part Operations

If "confirm order and add tag" must be business-atomic, a well-merging tag CRDT does not excuse leaving status half-updated. Use sagas, transactions, or explicit intermediate states.

### 26.2. CRDTs Do Not Provide Linearizable Reads

CRDT state may be replica-local. If an API promises real-time latest reads, a separate read-consistency protocol is required.

### 26.3. CRDTs Do Not Provide Global Unique IDs

Dots are unique within the actor protocol's scope; they do not enforce uniqueness constraints on usernames, seats, vouchers, or invoice numbers.

## 27. CRDTs vs. Operational Transformation (OT)

Both CRDTs and **Operational Transformation** appear in collaborative editing, yet handle concurrent edits differently.

| Topic | CRDT | OT |
|---|---|---|
| Core idea | Data types/operations designed to converge under given assumptions | Transform operations relative to concurrent operations |
| Offline | Very natural when protocol/model allows | Supported depending on algorithm/server |
| Ordering | Join / causal metadata / identifier order | Transformation / context |
| Text insert/delete | Sequence CRDT with stable IDs and ordering | Transform insert/delete indices |
| Metadata | Can accumulate IDs and tombstones | Maintains operation history / transformation context |
| Correctness | Proving CRDT convergence properties | Proving transformation properties / protocol |
| Product semantics | Still must define concurrent behavior | Also must define concurrent behavior |

Never state dogmatically that "CRDTs are always better than OT" or "OT cannot work offline." Evaluate complexity, storage, conflict UX, latency, and implementation correctness for both.

## 28. Sequence CRDTs in Text Editing

Text editing is harder than a grow-only set because element order matters.

Two users insert characters at the same spot:

```text
Initially: "AC"
A inserts "B" between A and C.
B inserts "X" between A and C.
```

A sequence CRDT must define:

- Stable identity for each character/element.
- Relative position via known relationships.
- Deterministic tie-breaking for concurrent inserts at the same position.
- Causal dependencies between inserts and deletes.
- Metadata to delete without resurrection.
- Behavior when an operation arrives late.

### 28.1. Algorithm Families

Well-known families in research and practice include **RGA**, **Logoot**, **LSEQ**, and other sequence structures, each trading off identifier size, ordering, tombstone storage, and lookup speed.

### 28.2. "Identical Text After Sync" Does Not Guarantee Identical Intent

If two people edit the same sentence, a sequence CRDT merges all operations so both devices display the exact same string, yet the merged sentence may read incoherently. Applications still need undo semantics, conflict highlighting, history, and UX.

### 28.3. Rich Text and Nested Structures

Bold formatting, comments, ranges, embeds, blocks, mentions, and tables require richer types and operations than a flat character sequence. You cannot wrap a G-Set and call it a rich-text CRDT editor.

## 29. CRDT Maps, Nested Objects, and Schema Evolution

A document can contain multiple CRDT fields:

```json
{
  "docId": "N42",
  "title": "<MVRegister>",
  "tags": "<ORSet>",
  "likes": "<GCounter>",
  "comments": "<SequenceCRDT>"
}
```

### 29.1. Map Merging Must Define Key Deletion

For a map:

```text
A: key K -> GCounter 5
B: remove key K
```

Simply unioning keys and merging values can resurrect `K`. Define map-entry lifecycles and causal removals explicitly.

### 29.2. Schema Migrations Must Also Converge

If client v1 treats `title` as an LWW scalar while client v2 treats it as an MV-register, automatic merging breaks. Use versioned codecs, migration protocols, and compatibility windows.

### 29.3. Unknown Fields

An old client unaware of a new field can accidentally strip it by sending a full-document replacement. Preserve CRDT state across version skew via field-wise merging and retaining unknown metadata.

### 29.4. Plain JSON Cannot Express CRDT Semantics

Seeing JSON-like output tells you nothing about causal tags, version vectors, or merge rules. Never serialize only the visible value and drop metadata if offline convergence must continue.

## 30. Optimizing Metadata, Bandwidth, and Storage

CRDTs are not zero-overhead.

### 30.1. Full State vs. Delta

- Full-state exchange is simple and duplicate-tolerant, yet uses more bytes.
- Delta-state shrinks transfers when state is large and edits are small.
- Op-based sends tiny messages, yet needs durable delivery, dedup, and causal support.
- Snapshots + operation logs help long-offline clients without retaining full history forever.

### 30.2. Metadata Growth

- G-Counters scale per actor.
- OR-Sets accumulate tags/causal contexts across events.
- MV-Registers retain metadata to separate causal writes.
- Sequence CRDTs retain stable IDs and tombstones/ordering metadata.

Apps with frequent online/offline sessions must manage actor lifecycles so vectors do not grow endlessly.

### 30.3. Merge Cost

Measure:

- CPU and bytes per merge.
- Object counts and metadata sizes.
- Cold-sync duration.
- Peak memory during deserialization.
- Buffered delta counts.
- Inter-region / device bandwidth.
- Tombstone GC duration.
- Index update amplification.
- Query p95/p99 latency over merged values.

### 30.4. Never Compact by Size Alone

Premature metadata GC breaks convergence even while shrinking disk usage. Compaction must obey protocol and replica-scope guarantees—never a crude "if over 1 MB, drop half the tombstones."

## 31. Recovery After Restarts, Data Loss, and Long Partitions

A CRDT needs explicit recovery procedures:

1. Replicas persist local state / update logs durably per contract.
2. On restart, reload the same state and valid actor identity.
3. If state was lost, mint a new incarnation or full-resync per protocol.
4. Never emit updates under previously used sequence numbers.
5. Reconcile local offline operations against fresh snapshots.
6. Verify causal contexts and tombstones remain intact.
7. Never let a stale replica grant revoked access.
8. Reject updates from unauthenticated actors.
9. Track missing deltas, replays, and backfills.
10. Verify post-recovery state equivalence across replicas.

### 31.1. A Network Can Heal While Data Remains Missing

If A's operation log was purged and A lost its local disk before B received the update, healing the network cannot recover the lost event. Do not blame the join function; that is a **durability/dissemination assumption failure**.

### 31.2. Sync Is More Than "Opening a Socket"

The protocol must define:

- Who syncs with whom?
- Where to fetch the latest snapshot?
- How missing updates are detected?
- Can replays duplicate?
- How versions and causal contexts are verified?
- When sync counts as complete?
- After what offline duration must a client full-reset?
- Are updated access policies fetched?

## 32. Which NoSQL Products Use CRDTs?

**Not all NoSQL replication is CRDT-based.** Different systems use LWW, consensus, quorums, MVCC, custom conflict resolution, or application-layer CRDTs.

### 32.1. Redis

Redis OSS / Redis Cluster has its own replication and failover semantics; never say every Redis key **automatically becomes a CRDT** just because replicas exist. **Redis Enterprise Active-Active** supports CRDT mechanisms for specific data types and operations depending on version. Always verify the exact product and deployment capabilities.

### 32.2. Cassandra

Cassandra relies on replication, consistency levels, timestamp ordering, and engine reconciliation. Cell LWW and counters carry specific semantics; never assume every CQL collection or table is a standard state-based OR-Set or PN-Counter.

Building a business CRDT on Cassandra may require application-level encoding and update protocols; Cassandra concurrent writes do not automatically grant SEC for arbitrary application types.

### 32.3. DynamoDB

DynamoDB global tables offer different multi-region replication and consistency modes by feature. LWW-style conflict resolution modes do not automatically protect concurrent increments, uniqueness, or quotas. Know **your exact mode**, transaction/conditional-write scope, and whether the application needs a custom CRDT layer.

### 32.4. MongoDB

MongoDB replica sets and sharded clusters do not natively accept disconnected multi-replica offline writes and merge them as generic CRDTs. Write concerns, read concerns, and transactions differ from CRDT convergence. You can store CRDT representations inside documents, yet **the application must enforce the merge protocol**.

### 32.5. Riak, AntidoteDB, Yjs, Automerge

Systems and libraries known for CRDTs or collaborative sync models:

- **Riak** provides CRDT-based data types in applicable versions/editions.
- **AntidoteDB** is a database project featuring CRDTs and consistency primitives.
- **Yjs** and **Automerge** are collaborative sync libraries built around CRDT techniques, typically operating in the application layer rather than acting purely as a "NoSQL database server."

Each has distinct models, metadata, transport, persistence, sync, APIs, and limits. Never extrapolate guarantees from one library's data type onto another database.

### 32.6. Do Not Equate CRDTs with Multi-Master

A system with two primaries accepting writes and picking winners by timestamp may converge on one value without providing rich CRDT semantics that preserve concurrent contributions. "Active–active" is a topology/operation model; **CRDT** refers to specific data type, merge, and protocol properties.

## 33. Designing an Offline Shopping List App

An app lets multiple devices edit a shared shopping list:

```text
List: Groceries
Items: milk, bread, eggs
```

Operations:

- Add item.
- Remove item.
- Mark bought.
- Rename item.
- Reorder items.
- Share list with family.

### 33.1. Split by Data Type

| Field | Candidate CRDT Type | Semantics to Decide |
|---|---|---|
| Set of item IDs | OR-Set | Concurrent add/remove: add-wins or remove-wins? |
| Item name | LWW / MV-Register | Keep both names on offline conflict? |
| Quantity | PN-Counter or register | Relative add/subtract or absolute set? |
| Ordering | Sequence CRDT | How to resolve concurrent reorders? |
| Notes | Sequence CRDT / MV-Register | Merge text or ask user to resolve? |
| Bought status | Boolean / register | Concurrent bought/unbought: which wins? |
| Membership permissions | Not CRDT alone if immediate revoke needed | Authorization / fail-closed |
| Split payments | Not CRDT alone | Transactions / payment authority |

### 33.2. A Timeline

```text
T0: A and B have item milk.
T1: A goes offline and removes milk.
T2: B goes offline and adds milk with a new tag.
T3: Two-way sync.
```

Under an add-wins OR-Set, B's concurrent add keeps `milk` present. If UX demands that deletion always defeats concurrent additions, use a remove-wins model or another policy.

### 33.3. No Universal "Right Choice" for Every Product

In a shopping list, `milk` reappearing after deletion may be tolerable or mildly annoying. In an ACL, a revoked membership reappearing is a security breach. Identical data operations require different semantics in different domains.

## 34. Multi-Region Interaction Counter Example

Three regions A, B, and C want to count accepted events so the final total equals the number of unique logical events.

### 34.1. Using a G-Counter for Totals

Each region maintains its component:

```text
A: [120, 0, 0]
B: [0, 90, 0]
C: [0, 0, 70]
```

After merge:

```text
[120, 90, 70] -> total 280
```

### 34.2. The Duplicate Problem

If event `E42` is processed twice in region A, A's component increases by two and all replicas converge to **281**. That is accurate convergence over **double-counted input**.

You need:

- Stable event IDs.
- Per-region or global deduplication per contract.
- Separating delivery identity from business operation identity.
- Scoping distribution so the same logical event cannot be independently "accepted" multiple times unintentionally.

### 34.3. Cross-Region Duplicate Claims

If the same `eventId` hits both A and B during a WAN partition, both may increment their components, and the G-Counter sums both. To count globally unique events, consider a grow-only set of unique event IDs (trading metadata size), an authoritative deduplication service, or an approximate distinct counter if approximation is acceptable.

**A CRDT counter does not automatically turn at-least-once delivery into exactly-once business counting.**

## 35. When Not to Use a CRDT as the Sole Source of Truth

Consider other architectures or added coordination when:

- Exactly one username, voucher, or ticket may be issued.
- Balances must never go negative under real-time business rules.
- A payment intent must never capture twice.
- A document requires multi-field transactions with strong isolation.
- Revoked access must take effect immediately.
- Readers must observe the globally latest value at decision time.
- Operations lack acceptable merge semantics.
- State depends on non-idempotent external side effects.
- Regulatory or audit rules demand a canonical total order over operations.
- Replica lifecycles and tombstone compaction cannot be managed safely.

CRDTs can still power **projections**, dashboards, collaborative metadata, or telemetry. You do not need to banish CRDTs everywhere simply because one workflow needs consensus.

## 36. Designing the Update and Sync Protocol

A complete CRDT design should answer:

### 36.1. Data Model

1. Data type name and supported operations.
2. What is the visible value?
3. Which metadata is required?
4. Are local updates inflationary?
5. Is merge associative, commutative, and idempotent?
6. What are the concurrent add/remove semantics?
7. Are overflow, bounds, or truncation handled?

### 36.2. Replica Lifecycle

1. Where are actor IDs assigned?
2. How are sequences/dots persisted across restarts?
3. How long can an old client stay offline before reconnecting?
4. When is a new incarnation created?
5. When can an actor be retired?
6. What evidence governs tombstone GC?
7. Can restoring an old snapshot reintroduce stale state?

### 36.3. Transport

1. Full state, deltas, or operations?
2. What are the delivery guarantees?
3. Can messages reorder or duplicate?
4. If op-based, how is causal delivery guaranteed?
5. If logs are lost, how does snapshot fallback work?
6. How do peers know which updates a sync includes?
7. Are backpressure, rate limits, and batch sizes configured?

### 36.4. Business

1. Which invariants must hold immediately after every local write?
2. Are invariants closed under merge?
3. Are there external side effects?
4. How are repeated logical intents deduplicated?
5. Which fields require authoritative transactions?
6. Do stale reads pose financial or security risk?
7. Must the UI surface conflicts or pending state?

## 37. Testing Convergence with Permutations and Replays

### Test 1 — Commutative State Merge

Generate valid states A and B and verify:

\[
merge(A,B)=merge(B,A)
\]

under **semantic equality**, not necessarily identical byte serialization if map key order varies.

### Test 2 — Associative State Merge

For A, B, and C:

\[
merge(merge(A,B),C)=merge(A,merge(B,C))
\]

### Test 3 — Idempotent State Merge

\[
merge(A,A)=A
\]

Deliver the same snapshot/delta repeatedly.

### Test 4 — Local Inflation

Generate a sequence of local updates and verify:

\[
s_i\sqsubseteq s_{i+1}
\]

under that datatype's partial order.

### Test 5 — Offline G-Counter

A increments 2, B increments 1, partition then heal. Expect every replica to reach total 3.

### Test 6 — Duplicate G-Counter State

Send B's snapshot to A three times. Total must not increase further.

### Test 7 — G-Counter Restart

A increments to 100, crashes, and restarts from stale state 90. Verify how the protocol prevents component regression or recovers cleanly.

### Test 8 — Op-Based Duplicate Delivery

Deliver increment operation `E42` twice. Under at-least-once delivery, deduplication must ensure a single business effect, or the datatype must use idempotent effects.

### Test 9 — Causal Reorder

Deliver `remove(t1)` before `add(t1)` on one network path. The implementation must buffer, use causal contexts, or use another protocol to avoid wrongful resurrection.

### Test 10 — OR-Set Concurrent Add/Remove

A adds `t1`, B removes observed tags, C concurrently adds `t2`. Assert the chosen add-wins policy holds.

### Test 11 — OR-Set Re-Add

`Add(x)` → `remove(x)` → `add(x)` with a fresh tag. Assert `x` is present if the datatype supports re-adds.

### Test 12 — LWW Tie-Break

Two writes share a timestamp with differing actors/values. Reverse delivery order; every replica must pick the same winner.

### Test 13 — MV-Register Concurrent Writes

A and B write concurrent values; merge retains both. A subsequent causal write observing both supersedes them per protocol.

### Test 14 — Tombstone GC and Long-Offline Devices

A stays offline for 90 days; B deletes `x` and compacts metadata. A returns carrying the old add. Verify `x` does not resurrect if semantics require remove to beat the old add.

### Test 15 — Replica Identity Collision

Two workers share the same actor ID and sequence. The system must detect this or define recovery rather than silently losing one contribution.

### Test 16 — Extended Network Partition

Replicas accept valid independent edits; once healed and anti-entropy completes, all converge to the same semantic state.

### Test 17 — Anti-Entropy Message Loss

Drop messages while retaining retransmission or full-state fallback. Expect convergence after recovery; if every copy of an update is permanently lost, record a delivery/durability assumption violation.

### Test 18 — Inventory Invariant

Both replicas start with `available=1` and decrement 1 offline. Confirm a plain PN-Counter **does not** protect non-negativity; escrow or an authority handles it per contract.

### Test 19 — Double-Counting via HTTP Retry

The same business event ID is retried and fed to a G-Counter. Verify upstream deduplication ensures the total reflects one unique intent—not just the join itself.

### Test 20 — Version Skew

An old-schema client syncs with a newer client carrying extra CRDT fields. Verify causal metadata is not wiped out by full-document replacement.

## 38. Monitoring CRDTs in Production

| Metric | Meaning |
|---|---|
| `replica_state_version` | Observed state mark/version per scope |
| `anti_entropy_rounds` | Number of sync rounds |
| `anti_entropy_lag_seconds` | Elapsed time since last useful sync |
| `pending_delta_count` | Unsent or unacknowledged deltas |
| `pending_operation_log_bytes` | Size of operations awaiting replay |
| `causal_dependency_wait_count` | Ops buffered awaiting dependencies |
| `duplicate_operation_drops` | Op-based messages deduplicated |
| `merge_duration_p99` | Tail latency of merges |
| `crdt_state_bytes` | State size |
| `crdt_metadata_bytes` | Tags, vectors, and tombstones size |
| `tombstone_count` | Deletion compaction backlog |
| `replica_offline_age_max` | Longest-offline device/replica |
| `actor_identity_collision_count` | Collisions in actor IDs or dots |
| `repair_snapshot_requests` | Fallbacks when delta/op logs are insufficient |
| `convergence_probe_mismatches` | Synced replicas with semantically differing states |
| `lww_concurrent_writes_lost` | Concurrent candidates discarded by policy, if measurable |
| `mv_register_conflicts` | Registers currently holding multiple values |
| `invariant_violations` | Quota, uniqueness, or security violations |
| `business_duplicate_effects` | Repeated effects caused by request retries |

### 38.1. Do Not Confuse Checksum Differences with Convergence Failures

If two maps serialize keys in different orders while representing equivalent semantic state, differing raw JSON bytes do not mean failed convergence. Use canonical serialization or semantic comparison.

### 38.2. Use Side-Effect-Free Probes

A probe can maintain a dedicated test G-Counter or set, write unique op IDs, and check that all replicas eventually agree. Never use financial or authorization records for uncontrolled fault probes.

### 38.3. Separate Transport Bugs from Datatype Bugs

- State never arrives: delivery/sync issue.
- Same state arrives yet merges differ: CRDT implementation bug.
- State converges yet oversells: invariant / business model bug.
- State converges yet search is stale: index/projection lag.
- User sees state revert to an older version: session / read-routing issue.

## 39. Common Misconceptions

| Misconception | Why Wrong | Proper Approach |
|---|---|---|
| "CRDTs have no conflicts" | Concurrent updates still happen; datatypes define merges | Document concurrent semantics clearly |
| "Convergence = strong consistency" | SEC does not promise latest real-time reads | Separate consistency levels |
| "Sending state twice inflates a G-Counter" | In a valid G-Counter, `max` join is idempotent | Separate state-based from op-based |
| "Duplicate op-based increments are harmless" | Increments are not idempotent | Reliable dedup / exact-once contract |
| "Scalar max suffices for counters" | Drops independent increments | Per-actor components |
| "Vector components can reset on restart" | Breaks monotonicity | Durable state / incarnations |
| "Mint a fresh actor ID per request" | Unbounded metadata growth | Actor lifecycle management |
| "Duplicate replica IDs are fine" | Contributions can be swallowed | Unique actor namespace |
| "OR-Set is just raw set union" | Removals cannot be represented cleanly | Tags / causal context |
| "Deleting an entry erases it forever" | Stale state can resurrect it | Tombstones / causal removals |
| "Tombstones can use arbitrary short TTLs" | Returning offline replicas resurrect data | Causal stability / full resync |
| "Concurrent remove and add always favors remove" | Depends on datatype | Pick add-wins vs. remove-wins |
| "Larger timestamp means later write" | Clock skew / offline edits | Causal metadata or explicit LWW policy |
| "LWW loses no data" | Losing concurrent values are dropped | MV-Register / conflict resolution when needed |
| "MV-Register knows what the user wants" | Only retains conflicts | UI / resolution workflow |
| "Any delta can be applied safely" | Deltas need join/causal conditions | Proper delta-state protocol |
| "Commutative operations alone are enough" | Dependencies, duplicates, and drops still happen | Causal delivery / deduplication |
| "CRDTs guarantee the network recovers" | Delivery/liveness is a system assumption | Anti-entropy and recovery |
| "PN-Counter stays non-negative" | Offline decrements can sum below zero | Escrow / bounded counters |
| "CRDTs prevent overselling" | Convergence differs from invariants | Authority / escrow |
| "LWW resolves double-bookings" | Picking one record does not revoke a user promise | Reservation protocol / compensation |
| "G-Counters prevent retry double-counting" | Retries create fresh increments | Business operation deduplication |
| "CRDTs protect external payments" | Provider side effects sit outside merges | Idempotency / provider reconciliation |
| "Redis OSS replication is a CRDT by default" | Replication semantics differ | Check exact product and features |
| "Cassandra counters are standard PN-Counters" | Semantics vary by engine/driver | Read docs for your version |
| "All global tables are CRDTs" | Multi-writer/LWW is not a full CRDT | Distinguish conflict modes |
| "CRDTs have zero metadata cost" | IDs, tombstones, and logs grow | Budget, compact, and monitor |
| "CRDTs give multi-object snapshots" | Each object merges independently | Use transactions/snapshots when needed |
| "CRDTs suit instant ACL revocation" | Stale replicas can still grant access | Authoritative revocation / fail-closed |
| "A few property tests suffice for production" | Membership, GC, and recovery are complex | Long-horizon chaos testing |

## 40. Practice Exercises

### Exercise 1 — Proving Join Laws

Given:

\[
a\sqcup b=\max(a,b)
\]

over non-negative integers.

**Task:** Prove commutativity, associativity, idempotency, and identify the induced partial order.

**Hint:** Standard ordering \(\le\).

### Exercise 2 — G-Set

A adds `x`, B adds `y` offline. Both exchange state multiple times out of order.

**Task:** Write the final state and explain why duplicates never appear.

**Hint:** Set union.

### Exercise 3 — Broken Scalar Counter

A increments 2, B increments 3. A developer uses `merge=max(localCount,remoteCount)`.

**Task:** State the final result and logical flaw. Design a proper G-Counter.

**Hint:** Per-actor contribution vector, pointwise `max`, then sum.

### Exercise 4 — G-Counter

A increments 3, B increments 4, C increments 2.

**Task:** Write the 3 local vectors before sync and the vector after sync. If B's state arrives 10 more times, does the total change?

**Hint:** Final vector `[3,4,2]`, total `9`, idempotent merge.

### Exercise 5 — PN-Counter

A increments 5; offline B decrements 7. After merge:

**Task:** Compute the value and explain why convergence can still violate \(value\ge0\).

**Hint:** `-2`; bounded counters or escrow are needed if non-negativity is required.

### Exercise 6 — OR-Set

A adds `milk` with tag `A:1`; B observes `A:1` and removes it; C concurrently adds `milk` with tag `C:1`.

**Task:** Show the post-merge state and whether `milk` is present in an add-wins OR-Set.

**Hint:** `A:1` is removed; `C:1` remains live.

### Exercise 7 — Re-Adding

A 2P-Set previously removed `x`. A user calls `add(x)` again.

**Task:** Explain why 2P-Set fails here and pick a better type.

**Hint:** OR-Set with fresh tags.

### Exercise 8 — LWW-Register

A and B write different names at the exact same `timestamp=100`.

**Task:** Propose a deterministic tie-breaker and explain why it does not guarantee the chosen value happened later in real time.

**Hint:** Tuple `(logicalClock/physicalTime, actorId, operationId)` with a total comparator.

### Exercise 9 — MV-Register

A and B concurrently write titles `X` and `Y`. C reads both and writes `Z`.

**Task:** Explain state before and after C's write given full causal context.

**Hint:** `{X,Y} → {Z}` per protocol.

### Exercise 10 — Operation-Based Duplicates

An op-based system receives `increment(E42,+1)` twice due to broker redelivery.

**Task:** Why doesn't commutativity help? Propose deduplication approaches.

**Hint:** Unique operation ID / ledger or designing an idempotently joinable effect.

### Exercise 11 — Causal Delivery

B sends `remove(tag=A:7)` before the receiver observes `add(tag=A:7)`.

**Task:** Describe conditions preventing element resurrection. Contrast op-based and state-based representations.

**Hint:** Causal buffering, causal contexts, and tombstones.

### Exercise 12 — Tombstone GC

A client goes offline for 6 months while the server purges all remove metadata after 1 month.

**Task:** Describe the failure when the client reconnects and at least two mitigations.

**Hint:** Causal stability and full-resync policies.

### Exercise 13 — G-Counter Restart

A has component 100, loses its disk, and restarts at 0 reusing actor ID A. After 5 new increments, it merges with B still holding `A=100`.

**Task:** What happens to the 5 increments? Propose recovery.

**Hint:** `max(100,5)=100`; durable persistence or managed new incarnations.

### Exercise 14 — Shopping List

User A removes `milk` while user B simultaneously adds `milk`.

**Task:** Choose add-wins or remove-wins and explain the UX impact; there is no single right answer.

### Exercise 15 — Inventory

Two offline stores both sell the last item.

**Task:** Show why a plain PN-Counter fails, and design 1-unit escrow or a single authoritative reservation.

### Exercise 16 — Multi-Region Click Counting

One event triggers an HTTP retry and the same `eventId` is processed in two regions.

**Task:** Why can a G-Counter converge to 2 instead of 1? Design deduplication / unique IDs.

### Exercise 17 — Sequence CRDT

Two users insert characters at the exact same index.

**Task:** Describe the minimum metadata needed so all replicas agree on the same order without dropping characters.

**Hint:** Stable element IDs, deterministic concurrent insert ordering, causal context.

### Exercise 18 — Choosing Data Types

For fields `lastViewedAt`, `tags`, `likes`, `accountBalance`, and `accessPolicy`, propose fitting CRDTs or alternative consistency primitives.

**Hint:** Each field carries distinct semantics and invariants; never force CRDTs onto every field.

### Exercise 19 — Property-Based Testing

Write pseudocode generating random states/updates and shuffling merge orders.

**Task:** Verify commutativity, associativity, idempotency, inflation, and convergence; explain limits of random tests compared to proofs and protocol tests.

### Exercise 20 — End-to-End Design

An offline notes app has an OR-Set for `tags`, an MV-Register for `title`, and revocable sharing permissions.

**Task:** Identify which parts use CRDTs, which need authoritative access control, how to handle stale clients after revocation, and a tombstone GC plan.

## 41. Pre-CRDT Checklist

### Algebra and Semantics

- [ ] Are the datatype's operations and visible state clearly defined?
- [ ] Is merge commutative, associative, and idempotent?
- [ ] Are local updates inflationary for state-based models?
- [ ] Are concurrent-write semantics acceptable to the product?
- [ ] Did you distinguish add-wins, remove-wins, LWW, and MV?
- [ ] Are equal-timestamp tie-breaks tested and deterministic?
- [ ] Are state-based and op-based duplicate semantics separated?

### Transport and Causality

- [ ] Does eventual dissemination hold under the failure model?
- [ ] For op-based CRDTs, are causal dependencies propagated and respected?
- [ ] Are unique operation/dot IDs and deduplication present where needed?
- [ ] Is there recovery when logs or deltas are lost?
- [ ] Is full-state snapshot / cold sync supported for long-offline peers?
- [ ] Is there a mechanism to detect missing updates?
- [ ] Can sync completion be verified within scope?

### State Lifecycle

- [ ] Are actor/replica IDs collision-free?
- [ ] Do counter components never regress after restarts?
- [ ] Is there an incarnation/version protocol after state loss?
- [ ] Are tombstones and causal contexts retained long enough?
- [ ] Does GC run only under proven safety conditions?
- [ ] Are schema evolution and unknown fields handled?
- [ ] Are metadata, CPU, and bandwidth bounded?
- [ ] Are overflow and negative values handled?

### Business and Security

- [ ] Which invariants must hold **immediately** after every local write?
- [ ] Are invariants closed under merge?
- [ ] Do uniqueness, stock, quotas, or money require an authority or escrow?
- [ ] Do sensitive permission checks avoid stale replicas?
- [ ] Is business idempotency enforced across concurrent retries?
- [ ] Are external side effects kept outside CRDT merges?
- [ ] Is auditing or compensation present when conflicts discard edits?
- [ ] Are clients prevented from forging actor IDs, dots, or version vectors?
- [ ] Are rate limits in place against metadata/actor exhaustion?

### Testing and Operations

- [ ] Are property tests written for join and inflation?
- [ ] Are reordering, duplicate, and dropped deliveries tested?
- [ ] Are multi-day partitions and late syncs tested?
- [ ] Is tombstone GC tested before and after offline recovery?
- [ ] Are actor collisions, restarts, and restores tested?
- [ ] Are convergence lag and state mismatches monitored?
- [ ] Are business invariants verified after merges?
- [ ] Are merge bugs clearly distinguished from transport, index, and cache bugs?

## 42. References

When implementing, read primary sources and verify **the exact CRDT variant, library version, transport, storage, and failure model**:

- [Shapiro et al. — Conflict-free Replicated Data Types](https://hal.inria.fr/inria-00609399/document) — foundational paper on CRDTs, state-based and operation-based.
- [CRDT.tech](https://crdt.tech/) — research resources and CRDT families.
- [A Comprehensive Study of Convergent and Commutative Replicated Data Types](https://hal.inria.fr/inria-00555588/document) — study of convergence conditions and data types.
- [Delta State Replicated Data Types](https://arxiv.org/abs/1410.2803) — delta CRDTs and merge mechanics.
- [Yjs Documentation](https://docs.yjs.dev/) — collaborative CRDT library, providers, awareness, and persistence.
- [Automerge Documentation](https://automerge.org/docs/) — local-first collaboration and CRDT APIs.
- [AntidoteDB](https://www.antidotedb.eu/) — database approach with CRDTs and consistency primitives.
- [Riak Data Types](https://docs.riak.com/riak/kv/latest/developing/data-types/index.html) — data types under the Riak model; check version docs.
- [Redis Enterprise Active-Active](https://redis.io/docs/latest/operate/rs/databases/active-active/) — multi-region CRDT features in applicable products.
- [Apache Cassandra Documentation](https://cassandra.apache.org/doc/latest/) — consistency, timestamps, counters, and LWT to avoid conflation.
- [DynamoDB Global Tables](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/GlobalTables.html) — multi-region replication and consistency modes.
- [MongoDB Replication](https://www.mongodb.com/docs/manual/replication/) — leader/secondary replication, not synonymous with CRDTs.
- [Designing Data-Intensive Applications](https://dataintensive.net/) — concurrency, replication, conflict resolution, and consistency.

There is no single "CRDT" fitting every data type. Even when a library promises merge convergence, still verify actor identity, deduplication, tombstone cleanup, and external side-effect contracts in your application.

## 43. Conclusion

**CRDTs allow replicas to merge concurrent updates convergently, but only when both the data type and the protocol uphold their required conditions.**

For **state-based CRDTs**, the foundation is partially ordered state, inflationary local updates, and an **associative, commutative, idempotent join**. For **operation-based CRDTs**, concurrent operations must have commuting effects paired with reliable transport handling causality, duplicates, and message loss. **Delta-state CRDTs** reduce wire traffic while still preserving join semantics and necessary causal context.

G-Counters, PN-Counters, OR-Sets, LWW-Registers, MV-Registers, and sequence CRDTs do not share identical semantics. They differ in how they define updates, removals, concurrency, tie-breaking, metadata, and sync overhead. Replica restarts, version skew, tombstone GC, and long-offline devices can break assumptions if implemented carelessly.

Even more importantly, **convergence does not protect invariants like zero overselling, non-negative balances, uniqueness, or immediate access revocation**. Whenever two local operations look valid individually yet merging them breaks an invariant, choose alternatives such as escrow/bounded rights, conditional writes, transactions, consensus, or reconciliation workflows.

When designing a NoSQL sync model, always answer four questions:

1. **Which updates may execute concurrently, and what should they mean when they meet?**
2. **Which properties must the merge and transport satisfy so replicas receiving the same information converge?**
3. **Do metadata, actor identities, and offline recovery preserve those conditions over time?**
4. **Once converged, do all business invariants and user promises still hold?**

Only when all four questions have concrete, testable answers does a CRDT become a trustworthy tool for distributed data—rather than a convenient-looking "auto-merge."
