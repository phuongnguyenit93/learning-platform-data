# Counters, Sets, and Deletion Semantics That Must Be Chosen Explicitly in NoSQL

## 1. Opening Scenario: Synchronized Yet Wrong?

An application stores a favorites list on a phone and a tablet. Both devices can operate offline:

```text
                 favorites = {POST-A}
                         |
               NETWORK PARTITION
                   /          \
                  v            v
           Phone (R1)       Tablet (R2)
           remove A         add A
                  |            |
                  +-----+------+
                        |
                      MERGE

              Result = {} or {A} ?
```

You cannot answer simply with "the system supports eventual consistency." The outcome depends on the **deletion semantics** chosen by the product:

- **Add-wins:** an addition concurrent with a removal that had not observed that addition keeps the element present.
- **Remove-wins:** concurrent removal takes precedence, so the element disappears.
- **Last-write-wins (LWW):** a timestamp or version order picks the winning operation, which may contradict user intuition.
- **Strongly coordinated write:** both changes must be ordered by a single decision-making authority.

The same problem arises with **counters**. Both replicas see `views=100` and each increments once. If both overwrite the entire value to `101` and the system picks one final copy, the result is 101 instead of 102. Conversely, if it blindly adds every copy received on every sync round, a redelivered message gets counted multiple times.

In the **Conflict and Synchronization** chapter, counters, sets, and deletions are three canonical cases showing why **merging is more than picking the newest version**, and why even a cleanly converging algorithm can still **violate business invariants** such as preventing overselling or revoking access.

## 2. Learning Objectives

After this lesson, you should be able to:

1. Distinguish an **atomic operation on a single primary** from **merging updates accepted independently across multiple replicas**.
2. Understand G-Counters and PN-Counters, especially per-actor merging, retries, resets, and negative values.
3. Distinguish G-Sets, 2P-Sets, OR-Sets, add-wins, remove-wins, and LWW-Element-Sets.
4. Understand **causal order**, **concurrent updates**, **dots/tags**, and **causal context** when removing an element.
5. Distinguish logical removal, tombstones, TTL, clearing all items, and physical erasure.
6. Know when coordination, conditional updates, escrow rights, request ledgers, or transactions are required instead of CRDTs alone.
7. Evaluate how Redis, MongoDB, DynamoDB, and Cassandra provide atomic operators/counters/sets that **do not automatically equate** to CRDTs.
8. Design experiments against lost updates, duplicate increments, stale deletes, and zombie data.

## 3. Separate Three Questions Before Choosing a Structure

| Design Axis | Question | Example |
|---|---|---|
| **Operations** | Increment, decrement, add, remove, reset, or clear? | View counts, shopping carts, favorites |
| **Write authority scope** | One leader or multiple offline replicas writing concurrently? | Single primary shard vs. multi-region active-active |
| **Invariants** | Eventual convergence sufficient, or must it hold immediately? | View counts can lag briefly; stock cannot go negative |

Add operational constraints: can requests **retry**, can messages arrive **duplicated or out of order**, how long can clients stay offline, can **metadata ever be deleted**, and which read paths require visibility?

A database can support atomic `INCR` and `SADD` on a single node without defining **how to merge two independent primaries writing concurrently**. Never mistake command names for proof of CRDTs, multi-region convergence, or linearizability.

## 4. Concurrent Differs from Causally After

In distributed systems, the **happens-before** relation expresses that operation A can causally influence operation B:

\[
A \rightarrow B
\]

If two operations execute without either having seen the other:

\[
A \parallel B
\]

they are **causally concurrent**, without needing to happen in the exact same millisecond.

**Case 1 — Remove observed the add:**

```text
R1: add(X) -> sync -> R2 sees X -> R2: remove(X)
```

Under an observed-remove add-wins set, the remove deletes X because it already observed the addition it intends to remove.

**Case 2 — Remove and add are concurrent:**

```text
R1: add(X)   (offline)
R2: remove(X) (offline, does not observe R1's add)
```

Add-wins keeps X; remove-wins discards X. **The conflict policy must be stated explicitly in the product specification.**

Machine clock timestamps do not establish causality automatically: one device's clock can run several minutes ahead of another's.

## 5. Overwrite Counters and the Lost Update Bug

Suppose both replicas hold `count=100`:

```text
             R1                      R2
           count=100               count=100
                |                      |
             +1 = 101               +1 = 101
                |                      |
                +-------- MERGE -------+
                         |
                      LWW=101
                  Expected=102
```

This is a **lost update**: an "increment by 1" intent was turned into a scalar overwrite "set to 101."

### Different Ways to Represent Counters

| Storage Model | Update | Considerations |
|---|---|---|
| Scalar + LWW | `count=101` | A concurrent increment can be lost |
| Event log | `Increment(eventId)` | Must deduplicate events and aggregate totals |
| Sharded counter | Increment individual shard | Reading total requires fan-out or aggregation |
| G-/PN-Counter | Increment per-actor component, merge via max | Actor metadata, input retries, resets |
| Conditional update at authority | `count=count+1` in one atomic write | Depends on routing, consistency, and timeout outcomes |

No single solution fits every workload. An analytics counter has very different accuracy, latency, and write-authority needs from an account balance or seat inventory.

## 6. G-Counter: Grow-Only Counter

A G-Counter (*grow-only counter*) allocates one non-negative slot per actor/replica:

\[
G=[g_A,g_B,g_C]
\]

Value:

\[
\operatorname{value}(G)=\sum_i g_i
\]

An actor may increment only the component it owns. Example:

```text
Initial state:
  A=[0,0,0]
  B=[0,0,0]

A increments three times -> [3,0,0]
B increments twice       -> [0,2,0]
```

Merging takes the **component-wise maximum**:

\[
(G_1\sqcup G_2)[i]=\max(G_1[i],G_2[i])
\]

```text
[3,0,0] JOIN [0,2,0] = [3,2,0]
value = 5
```

### Why Not Add the Whole Vectors During Merge?

If you merge a snapshot and later receive an identical snapshot again, vector addition double-counts. Max, however, satisfies:

\[
G\sqcup G=G
\]

so receiving the same state any number of times never inflates the total.

### Limitations of G-Counters

- Cannot decrement.
- Resetting a component to 0 can be overwritten by stale state during merge.
- Actor IDs must be stable and owned by a single valid writer; two independent writers must never increment the same component.
- Component maps can bloat as replicas join and leave.
- **Idempotent merging does not make an HTTP increment request idempotent.** If the origin processes the same request twice, its component increments twice.
- Integer overflow breaks component monotonicity.

## 7. PN-Counter: Increment and Decrement

A PN-Counter pairs two G-Counters:

- `P` tracks increments.
- `N` tracks absolute magnitudes of decrements.

\[
\operatorname{value}(PN)=\sum_i P_i-\sum_i N_i
\]

Example:

```text
A increases by 5:
  P=[5,0], N=[0,0]

B decreases by 2:
  P=[0,0], N=[0,2]

Merge:
  P=[5,0], N=[0,2]
  value=3
```

In a state-based PN-Counter, both `P` and `N` merge via component-wise max. Each underlying G-Counter **grows monotonically**, even while the displayed PN value decreases.

### PN-Counters Do Not Protect Non-Negative Bounds

Initial stock has one item:

```text
R1 offline: decrement 1
R2 offline: decrement 1
Merged stock = 1 - 2 = -1
```

The CRDT faithfully merged both sales intents, yet **the product was oversold**. Never use a PN-Counter as the final stock confirmation store when `stock >= 0` is required without adding an authority or bounded rights.

### Resetting Is Not Just Setting `P` and `N` to 0

```text
Old replica: P=[100,0]
Reset replica: P=[0,0]
Merge by max: P=[100,0]
```

Stale state comes right back. You need **epochs/generations**, time-scoped namespaces, a dedicated reset protocol, or coordination.

## 8. What Properties Does a CRDT Merge Have?

For state-based CRDTs, join is designed to satisfy:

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

Consequently, duplicate snapshots, differing exchange orders, and retried state syncs leave the final result unchanged.

Yet these three properties **do not automatically guarantee**:

- Instant linearizable reads at every replica.
- Zero double-increments from retried requests at the origin.
- Non-negative counter values.
- Immediate revocation enforcement on offline replicas.
- Write durability across crashes.
- Atomic transactions between a database and an external provider.

**Convergence is one piece of correctness**, not the entirety of correctness.

## 9. State-Based, Operation-Based, and Delta-State

| Type | Transmitted Data | Conditions and Trade-Offs |
|---|---|---|
| **State-based** | Full CRDT state, then join | Idempotent merge; state size can grow large |
| **Operation-based** | Operations such as `increment(eventId)` | Must satisfy delivery, ordering, and dedup requirements |
| **Delta-state** | Joinable partial state changes | Saves bandwidth; needs matching causal context/checkpoints |

Example event:

```json
{
  "eventId": "EV-1001",
  "actorId": "R1",
  "operation": "INCREMENT",
  "quantity": 1
}
```

If a consumer receives the same event twice and adds blindly, the count is wrong. Op-based CRDTs may require causal delivery or other delivery guarantees by definition; never assume **Kafka offsets** or **HTTP retries** satisfy them automatically.

A state-based G-Counter tolerates duplicate snapshots without double-counting, yet if a handler on R1 calls `increment()` twice for one business intent, the state validly records two increments from the CRDT's perspective.

## 10. Java 17: A Testable G-/PN-Counter Model

The snippet below illustrates merging only. Actor IDs are assumed to be **unique, single-writer-owned**, and never reused across destructive restores. Production systems also require persistence, atomic snapshots, and membership protocols.

```java
import java.util.HashMap;
import java.util.Map;

final class GCounter {
    private final Map<String, Long> slots = new HashMap<>();

    public synchronized void increment(String actor, long n) {
        if (n < 0) throw new IllegalArgumentException("negative");
        long old = slots.getOrDefault(actor, 0L);
        slots.put(actor, Math.addExact(old, n));
    }

    public synchronized Map<String, Long> snapshot() {
        return Map.copyOf(slots);
    }

    public synchronized void merge(Map<String, Long> remote) {
        for (var entry : remote.entrySet()) {
            if (entry.getValue() < 0)
                throw new IllegalArgumentException("invalid state");
            slots.merge(entry.getKey(), entry.getValue(), Math::max);
        }
    }

    public synchronized long value() {
        long sum = 0;
        for (long n : slots.values()) sum = Math.addExact(sum, n);
        return sum;
    }
}

final class PNCounter {
    private final GCounter positive = new GCounter();
    private final GCounter negative = new GCounter();

    public void add(String actor, long delta) {
        if (delta >= 0) positive.increment(actor, delta);
        else negative.increment(actor, Math.negateExact(delta));
    }

    public void merge(PNCounter other) {
        positive.merge(other.positive.snapshot());
        negative.merge(other.negative.snapshot());
    }

    public long value() {
        return Math.subtractExact(positive.value(), negative.value());
    }
}

// Example:
// PNCounter a = new PNCounter();
// PNCounter b = new PNCounter();
// a.add("A", 5);
// b.add("B", -2);
// a.merge(b);   // 3
// b.merge(a);   // 3
// a.merge(b);   // still 3
```

**Technical limitations:** `synchronized` guards memory inside a single JVM; it cannot prevent two separate processes from sharing an actor ID. PN state is not snapshotted atomically across two separate `GCounter`s as written if multiple threads run concurrently; production requires locking or transactions for consistent snapshots. `Math.addExact` exposes overflow without defining a handling policy. Neither an idempotency ledger nor durable storage exists in this demo.

## 11. Non-Negative Counters: Conditional Authority or Escrow

Initial stock is 10; regions A and B go offline and each sells 8:

```text
Initial stock: 10
Region A: sold 8
Region B: sold 8
PN merge: -6
```

To preserve the invariant:

\[
stock \ge 0
\]

change how sales are confirmed:

**Approach A — Conditional write at an authority:** allow `decrement(quantity)` only when current value `>= quantity`, enforcing the condition and write inside a single atomic operation or transaction.

**Approach B — Escrow / bounded counter:** pre-allocate selling rights:

```text
Total stock = 10
Region A rights = 6
Region B rights = 4

A may sell at most 6 while offline.
B may sell at most 4 while offline.
```

Transferring rights from B to A requires a protocol ensuring **one unit of right is never spent twice**. If A runs out of rights while partitioned even though B still holds stock, A must reject or queue—trading availability to uphold the bound.

**Never call "each region keeps its own counter" escrow.** You need authoritative persistence of entitlements, transfers, and spends, plus idempotency, recovery, and rollback protection across failovers.

## 12. Resets, Time Windows, and Actor Membership

Daily view counts are usually modeled with **time-bucketed keys**:

```text
views:POST-1:2026-11-14
views:POST-1:2026-11-15
```

rather than resetting a G-Counter to zero on one replica. Still, clarify:

- Are days defined in UTC or a business timezone?
- Do late events count toward event day or processing day?
- If client clocks skew, who assigns valid timestamps?
- When does an old counter close to further writes?

### Actors Leaving the Cluster

If actor `A` previously contributed 1,000, deleting `A`'s slot on one replica is insufficient: another replica holding `A=1000` can sync it right back. You need a **compaction protocol, base checkpoint, or epoch** with proof that stale state cannot be re-applied erroneously.

### Restoring Old Snapshots

A process restoring an old disk snapshot with a stale sequence counter and reusing its actor ID can lose new increments or misrepresent duplicate contributions. Actor generations and recovery procedures must protect monotonicity.

## 13. Grow-Only Set: G-Set

When an application only adds and never removes, use a G-Set:

\[
S_{merged}=S_1\cup S_2
\]

```text
R1: {A,B}
R2: {A,C}
MERGE: {A,B,C}
```

Union is commutative, associative, and idempotent. It suits sets of seen IDs or strictly forward-only milestones.

**However, a G-Set has no remove.** If you drop an element from visible state via `S = S - {A}` and later merge with an older replica, union brings `A` back.

Never choose G-Set for favorites, group memberships where users can leave, shopping carts needing item removal, or ACLs with revocations.

## 14. 2P-Set: Remove Once, Never Re-Add

A 2P-Set (*two-phase set*) stores:

- `A` — set of all added elements.
- `R` — set of all removed elements.

\[
\operatorname{value}=A\setminus R
\]

```text
add(X):     A = A union {X}
remove(X):  R = R union {X}
merge:      union A and union R
```

Once `X` enters `R`, re-adding `X` **never restores it**:

```text
ADD X    -> visible X
REMOVE X -> absent
ADD X    -> still absent
```

2P-Set suits IDs that are **permanently revoked** within the domain, yet fails for favorites where users expect to re-add items.

It also **does not physically erase traces**: metadata `R` must remain to block re-adds. If elements contain personal data, design retention or anonymization accordingly.

## 15. OR-Set: Each Addition Carries a Unique Dot/Tag

An OR-Set (*Observed-Remove Set*) supports adding, removing, and re-adding by attaching a **unique tag to each addition**.

Example:

```text
R1 ADD X at dot (R1,1)

adds:
  X -> {R1:1}
removed dots:
  {}

visible:
  {X}
```

Once R2 observes `R1:1` and removes `X`, it marks **only observed dots** as removed:

```text
adds X: {R1:1}
removed: {R1:1}
visible: {}
```

### Add Concurrent with Remove

```text
R1: ADD X with dot R1:2, offline
R2: REMOVE X, only observes R1:1

After merge:
  adds X = {R1:1, R1:2}
  removed = {R1:1}
  X visible because R1:2 survives
```

This is **observed-remove add-wins**: removal eliminates only additions it observed; an unseen concurrent addition survives.

### Removal After Synchronization

If R2 later observes `R1:2` and removes `X`:

```text
removed = {R1:1, R1:2}
visible = {}
```

Thus **add-wins does not mean remove never wins**. A removal causally after an addition removes the element.

### Why Must Dots Be Unique?

If tag `R1:2` is reused for a later addition after a crash, an old tombstone targeting `R1:2` can mistakenly delete the fresh addition. Actor IDs and counters/generations must be managed durably.

## 16. Add-Wins, Remove-Wins, LWW: Business Choices

Suppose two replicas have not seen each other:

```text
Device A: ADD user U2 to group
Device B: REMOVE user U2 from group
```

| Policy | Post-Merge Result | Potentially Suitable Scenarios |
|---|---|---|
| **Add-wins** | U2 present | Favorites, favoring new additions |
| **Remove-wins** | U2 absent | Block/unsubscribe flows prioritizing removal |
| **LWW** | By timestamp/tie-break | Settings accepting one final decision |
| **2P-Set** | U2 permanently absent for that ID | Retired IDs never re-activated |
| **Strong authority** | One decided commit order | Seats, strict ACLs, ownership |

### Remove-Wins Can Still Allow Re-Adding

A causally sound remove-wins CRDT can permit **a fresh add created after observing the remove** to restore the element. It favors remove only when **concurrent**, rather than banning forever like a 2P-Set.

### Never Implement Remove-Wins with a Naive Flag

A bare `boolean deleted` without version or causal context can be overwritten by stale updates. Use a proper remove-wins CRDT protocol, or an authority/epoch to arbitrate.

### Specification Rule

Before picking a library, fill in:

> When someone adds X on replica A and someone else removes X on replica B **without either having seen the other**, the system must return ______, because ______.

If the product team has not agreed on that answer, the database cannot guess it for them.

## 17. LWW-Element-Set and Clock Skew Risk

An LWW-Element-Set stores timestamps/versions for additions and removals:

```text
ADD X at timestamp 100
REMOVE X at timestamp 101
=> absent
```

Yet wall clocks on two machines can diverge:

```text
Replica A clock 2 minutes fast:
  ADD X at logical real time 12:00, timestamp 12:02

Replica B later:
  REMOVE X at real time 12:00:30, timestamp 12:00:30

LWW by timestamp -> ADD wins
```

This can contradict the intent "remove happened later." HLC or Lamport timestamps help express ordering in some protocols, yet **do not grant linearizability or preserve business intent by themselves**. Define tie-breakers and decide whether client clocks may participate in ordering.

LWW is a rule for **picking one competing change**, not preserving additive intent like a PN-Counter.

## 18. OR-Set and Removed Dots: Java 17 Example

This is a **single-threaded** illustration of add-wins semantics. Never deploy it verbatim in production: it lacks durable storage, serialization, causal GC, membership, thread safety, and dot-issuance guards.

```java
import java.util.HashMap;
import java.util.HashSet;
import java.util.Map;
import java.util.Set;

record Dot(String actor, long sequence) {}

final class AddWinsORSet {
    private final Map<String, Set<Dot>> additions = new HashMap<>();
    private final Set<Dot> removals = new HashSet<>();

    void add(String item, Dot dot) {
        additions.computeIfAbsent(item, k -> new HashSet<>()).add(dot);
    }

    // Remove only add dots observed at this replica.
    void removeObserved(String item) {
        removals.addAll(additions.getOrDefault(item, Set.of()));
    }

    void merge(AddWinsORSet other) {
        for (var entry : other.additions.entrySet()) {
            additions.computeIfAbsent(
                entry.getKey(), k -> new HashSet<>()
            ).addAll(entry.getValue());
        }
        removals.addAll(other.removals);
    }

    boolean contains(String item) {
        for (Dot dot : additions.getOrDefault(item, Set.of())) {
            if (!removals.contains(dot)) return true;
        }
        return false;
    }

    Set<String> visible() {
        Set<String> result = new HashSet<>();
        for (String item : additions.keySet())
            if (contains(item)) result.add(item);
        return result;
    }
}

// Thought experiment:
// A and B both observed ADD X tagged A:1.
// A removes observed dot A:1.
// B concurrently adds X tagged B:2.
// Merge A with B -> X remains because B:2 survives.
```

### Why Not Merge Visible Sets Alone?

Two replicas both displaying `{X}` can hold **completely different dots**. Stripping tag metadata and merging visible values alone prevents the system from knowing which additions a removal observed—causing **resurrection** or erasing unrelated fresh additions.

### When Must Metadata Be Optimized?

If an item is added and removed millions of times, tags and tombstones accumulate. Production CRDT implementations use **dotted version vectors, causal contexts, compaction**, or other encodings to shrink metadata, pruning only once the protocol proves safety.

## 19. Causal Context, Version Vectors, and Observation Order

A per-actor vector:

```text
Replica A context: {A:5, B:2}
Replica B context: {A:4, B:3}
```

Neither covers the other: A has seen `A:5` while B has seen `B:3`. They can hold **concurrent** changes.

A dot `(actorId, localSequence)` identifies a specific operation. Removals can reference observed dots explicitly or compress them using a causal context.

### Vector Clocks Do Not Resolve Conflicts Automatically

Vectors distinguish "seen" from "unseen." They **do not choose** add-wins, remove-wins, or LWW for the business.

### Membership and Restore Issues

- Actor IDs can outlive processes or machines.
- Multi-day offline replicas hold stale contexts.
- Snapshot restores can regress sequences unless protected by epochs.
- Context metadata can grow with actor count.
- Causal stability holds only once key peers have verifiably observed changes.

Never prune dots or tombstones simply because a timestamp looks old.

## 20. "Delete" Can Mean Five Different Behaviors

| Delete Mechanism | Meaning | Sync Risk |
|---|---|---|
| Remove visible membership | Drop X from displayed set | Stale replica can re-add X |
| Observed-remove | Remove observed add tags | Concurrent add survives |
| Remove-wins | Concurrent removal wins | Concurrent add may be dropped |
| LWW tombstone | Choose delete by version/time | Clock/order sensitivity and old replays |
| Strong business delete/revoke | Authority decides delete and write guards | May need to reject offline writes |

A bare `DELETE` command never tells you **which additions it removes, whether re-adding is permitted, or how it defends against offline replicas**.

### Removing One Element vs. Clearing the Whole Container

`remove(X)` in an OR-Set targets a single element. `clearAll()` on favorites or `deleteCart()` interacts with **items being added concurrently offline**. You need an epoch/generation or explicit observed-clear semantics.

## 21. Clear All: Observed Clear or Global Reset?

Device A holds:

```text
Favorites observed: {POST-1, POST-2}
```

While offline, A taps "Clear all"; simultaneously device B adds `POST-3`.

**Observed clear:** A removes only tags it observed. After merge, `POST-3` remains.

**Global authoritative clear:** Business rules may require invalidating every write from the prior generation. That needs:

```text
favorites generation = 12
clear -> authoritative generation = 13
old offline write carrying generation 12 -> reject/fence
```

If offline replicas are allowed to ACK writes under generation 12 and the server accepts them after moving to generation 13, the global clear invariant breaks.

**Resets are not free in systems allowing unbounded offline writes.** Define rejoin and conflict policies, and reject obsolete edits when required.

## 22. Tombstones: Deletion Proof Preventing Resurrection

Offline replica B holds record X. A and C delete X. If A and C physically erase all traces and later union-merge with B:

```text
Before: A={X}, B={X}, C={X}
B offline
A removes X, C learns deletion
A,C erase all delete metadata
B reconnects with X
Merge may resurrect X
```

A **tombstone** records that a version or addition was deleted:

```json
{
  "_id": "POST-1",
  "sourceVersion": 18,
  "deleted": true,
  "deleteOperationId": "DEL-18"
}
```

In an OR-Set, tombstones may be removed dots rather than a document-level `deleted=true` flag.

### Do Not Conflate States

- **Absent key:** may never have existed, not yet replicated, or already deleted.
- **`null` value:** schema data value, not necessarily deletion.
- **Tombstone:** proof that a version or addition was removed.
- **TTL/expiry:** time-based expiration requiring clear application and sync semantics.
- **Physical erasure:** scrubbing bytes from storage and backups via a separate process.

### Zombie Data

If a tombstone is purged before an old replica learns of the deletion, stale records can return—commonly known as **resurrection / zombie data**.

## 23. Tombstone Cleanup, Causal Stability, and Offline Replicas

Suppose:

```text
Day 1: X deleted at version 18.
Day 2: Tombstone removed at A and C.
Day 20: Offline replica B returns with X at version 17.
```

With no metadata left to reject version 17, X resurrects.

### When Is Cleanup Safe?

Require protocol-backed evidence:

- Replicas permitted to sync have observed the deletion.
- Replicas offline past the horizon must **full-resync** or rejoin under a new epoch instead of pushing stale state authoritatively.
- Snapshot and log retention are aligned.
- Backup restores never re-inject stale data into a newer generation.
- Stale events are never accepted as authoritative writes within the same namespace.

This reflects **causal stability** / safe garbage collection, with specifics depending on implementation.

### "Tombstone TTL = 7 Days" Is a Policy, Not a Proof

If peers offline for 30 days can reconnect with stale state while tombstones live only 7 days, the protocol needs another guard against resurrection—otherwise your cleanup schedule is flawed.

In Cassandra or LSM-based stores with tombstones, understand **grace periods, repair, topology, and replication** for your exact version. Never copy a tombstone TTL blindly from another system.

## 24. TTL and Time-Based Expiration

A token has a 24-hour TTL:

```text
R1: expires token T at 10:00
R2: offline with old token T
R2 reconnects at 11:00
```

If expiry is purely local physical erasure, R2 can re-propagate T. Representing expiry via versioned deletes/tombstones or checking `expiresAt` at an authority keeps behavior controlled.

### Relative TTL vs. Absolute Expiry

| Type | Example | Trade-Off |
|---|---|---|
| Relative TTL | Expires 24 hours after each write | Replays or copies can accidentally extend lifetime |
| Absolute expiry | `expiresAt=2026-11-15T10:00Z` | Requires clock/skew policy |
| Server authority | One place decides expiration | Depends on connectivity/quorum |
| Lease + fencing | Expired lease rejects old worker | Must be enforced where side effects occur |

**TTL-expiring a record does not stop expired-TTL idempotency requests from replaying.** Ledger and tombstone retention must cover queues, backups, replays, and maximum offline durations.

### Erasing Private Data

Logical convergence to `deleted=true` does not prove all bytes vanished from backups, logs, snapshots, or offline devices. Maintain dedicated retention, access-control, and erasure workflows rather than delegating privacy entirely to CRDTs.

## 25. OR-Maps and Shopping Carts: A Map Is More Than a Set

A cart might look like:

```json
{
  "cartId": "CART-101",
  "items": {
    "SKU-A": {"quantity": 2},
    "SKU-B": {"quantity": 1}
  }
}
```

An eventual design might combine:

- **OR-Map** for item-key membership.
- **PN-Counter** for quantities when offline increments/decrements are allowed.
- **Versioned register** for per-item attributes.
- **Generations/tombstones** when removing an item or deleting the whole cart.

### Race Between Removing an Item and Increasing Quantity

```text
Replica A: REMOVE SKU-A
Replica B: quantity(SKU-A) += 2 concurrently
```

Options:

1. Add-wins: the item may reappear due to the concurrent update/reattach.
2. Remove-wins: the item disappears, discarding the concurrent quantity change.
3. Authority: both operations are serialized via versions or transactions.

Never equate "set quantity=0" with "remove membership" unless confirmed; the two intents may carry different semantics.

### Checkout Still Requires Verification

An eventually consistent offline cart gives smooth UX, while **prices, promotions, inventory, and purchase eligibility** must still be confirmed at an authority during checkout. A cart PN-Counter never protects system-wide SKU stock.

## 26. Revoking Access: Even Eventual Remove-Wins May Be Insufficient

An admin revokes profile read access in region A. Offline region B still holds the stale ACL and serves requests:

```text
T0: U has READ.
T1: Admin revokes READ on A.
T2: B has not received revoke.
T3: U accesses private document through B.
```

Even if the CRDT applies **remove-wins on merge**, the request at T3 was already permitted by B prior to convergence.

Separate two properties:

- **Conflict resolution:** once both updates are known, which state wins?
- **Authorization guarantee:** must a new read observe committed revocations?

If immediate revocation is contractual, use **authoritative ACL checks, permission epochs, revocable sessions/tokens, or fail-closed reads when verification is unavailable**. Never let an eventual cache make final authorization decisions for sensitive data.

### Product Policy

For favorites, add-wins may be great. For blocklists, remove-wins makes sense. For financial permissions, **picking a CRDT set alone is insufficient** when security requirements demand stricter guarantees.

## 27. Deleting a Document Differs from Removing a Reference from a Set

Suppose favorites stores document IDs:

```text
Favorites OR-Set: {POST-1}
Documents source: POST-1 deleted at version 18
```

A dangling reference in favorites must never recreate the deleted document. Two metadata layers may be needed:

1. **Membership tombstones** for favorite add/remove tags.
2. **Document tombstones / authority versions** for `POST-1`'s content.

If a consumer receives `favoriteAdded(POST-1)` late, it must not use that event to resurrect document content.

Deleting and **recreating** the same ID also needs a new generation/incarnation so delayed updates from the previous life never bleed into the new document.

```text
Document POST-1 generation 4 -> deleted
Document POST-1 generation 5 -> recreated
Delayed update generation 4 -> reject/ignore under policy
```

## 28. Retrying Deletes: "Idempotent in Isolation" Is Insufficient

A delete repeats cleanly when no other writer intervenes:

```text
DELETE X
DELETE X again
=> X absent
```

When an add intervenes:

```text
T0: Client A sends REMOVE X.
T1: REMOVE succeeds, response lost.
T2: Client B adds X again.
T3: Client A retries REMOVE X.
T4: X absent (B's new add erased).
```

If A only intended to remove **the older addition**, retrying at T3 wiped out a brand-new add. That is why OR-Set removals **target observed dots**, and versioned-authority designs require `expectedVersion`/`operationId`.

An old delete event at version 5 must never delete an object legitimately recreated at version 6 / new generation.

### Operation Idempotency

Send the same `requestId` across retries and persist applied outcomes/preconditions at the authority. When a queue replays an event, consumers check `eventId` or conditional versions so stale intents never re-execute.

## 29. MongoDB: Atomic Operators Are Not Automatically OR-Sets

MongoDB supports single-document updates:

```javascript
db.posts.updateOne(
  { _id: "POST-1" },
  { $inc: { viewCount: 1 } }
);

db.users.updateOne(
  { _id: "U1" },
  { $addToSet: { favorites: "POST-1" } }
);

db.users.updateOne(
  { _id: "U1" },
  { $pull: { favorites: "POST-1" } }
);
```

On an authoritative write path, these operators avoid whole-document overwrite races within MongoDB's atomicity boundary.

However:

- Retrying `$inc` twice increments twice.
- `$addToSet` does not store **OR-Set dots or causal contexts**.
- `$pull` does not define add-wins vs. remove-wins across two independent custom primaries.
- Secondary reads can lag depending on read concern and session settings.
- Write concerns distinguish primary ACK from every replica having applied the write.

### Conditional Inventory

```javascript
const qty = 2;
const result = db.inventory.updateOne(
  { _id: "SKU-A", available: { $gte: qty } },
  { $inc: { available: -qty } }
);

if (result.modifiedCount === 0) {
  // Item does not exist or insufficient available quantity per condition.
}
```

Atomic conditions guard stock on a single document, **yet if the response is lost**, retrying a stock deduction requires an operation ledger, idempotency, or a transaction so it never deducts twice.

## 30. Redis: `INCR` and `SADD/SREM` Differ from CRDT Merging

Example:

```redis
INCR views:POST-1
SADD favorites:U1 POST-1
SREM favorites:U1 POST-1
SMEMBERS favorites:U1
```

Redis executes single commands atomically within a key/server; **that does not turn them into PN-Counters or OR-Sets for multi-writer offline merging**.

| Operation | Retry After Lost Response |
|---|---|
| `INCR key` | Can increment twice |
| `SADD set X` | Does not add a duplicate X in the same set absent intervening ops |
| `SREM set X` | Late retry can erase a subsequent new add |
| `DEL key` | Can delete a newly recreated value |

### Failover and Persistence

Redis replication is commonly asynchronous; a primary may ACK before replicas catch up. Evaluate persistence, replication/failover semantics, and idempotency—never treat "atomic `INCR`" as durable across all nodes.

### Redis Caches and Deleted Flags

Deleting a key from a cache does not delete the source of truth; a stale cache replica can still serve old values. Sensitive deletions and revocations require dedicated cache invalidation and authoritative checks.

## 31. DynamoDB: Atomic Counters, Set Updates, and Global Tables

DynamoDB supports `UpdateItem` with update expressions for numeric additions and set updates; illustrative expressions:

```text
SET viewCount = if_not_exists(viewCount, 0) + :one
ADD tags :newStringSet
DELETE tags :removedStringSet
```

Actual syntax, types, and condition expressions follow the real SDK/API.

- Conditional item updates protect state within API bounds.
- If a response is lost, retrying `+1` can add again; idempotency is required.
- GSIs are secondary indexes with separate read semantics, never an authority proving whether a write committed.
- `ADD`/`DELETE` on set attributes **do not carry causal dots** of an OR-Set.
- Multi-region conflict behavior depends on the Global Tables consistency mode and version/feature; never assume every mode shares identical add-wins/remove-wins semantics.

### Request Ledger

A conditionally created `(tenantId,eventId)` key can mark an event processed. Yet if writing the ledger and incrementing the count are **two separate non-atomic writes**, a crash between them creates gaps or duplicates. Use an API-supported transaction or a properly designed event log/aggregator with replay and deduplication.

## 32. Cassandra/ScyllaDB: Counters, Collection Sets, and Tombstones

Cassandra provides CQL counters and collections:

```sql
CREATE TABLE page_counts (
    page_id text PRIMARY KEY,
    views counter
);

UPDATE page_counts
SET views = views + 1
WHERE page_id = 'POST-1';
```

CQL counters carry specific restrictions and retry semantics depending on version and deployment. A timeout does not prove an increment missed replicas; retrying can make the total wrong for **a single logical operation**.

Set example:

```sql
CREATE TABLE profiles (
    user_id text PRIMARY KEY,
    tags set<text>
);

UPDATE profiles SET tags = tags + {'java'}
WHERE user_id = 'U1';

UPDATE profiles SET tags = tags - {'java'}
WHERE user_id = 'U1';
```

CQL set updates are not mathematically equivalent to an add-wins OR-Set. Under concurrent mutations, examine the engine's exact timestamp, consistency, repair, and tombstone semantics.

### Zombie Data on Tombstone Cleanup

An offline replica can retain old data; purging tombstones too early before repair and safe replica rejoin can resurrect stale data. Operations must account for **tombstone grace periods, repair, compaction, replica downtime, and engine version**—never pick an arbitrary TTL instead of a protocol.

### Counts vs. Quotas

Counters work well for statistics. Whenever overselling must be prevented, never read an eventual counter and approve without conditional authority or escrow.

## 33. Multi-Region: Convergent Yet Not Always Automatically Right

For replicas to converge eventually:

1. Updates use appropriate data structures or operation semantics.
2. Synchronization eventually delivers all required data and causal context.
3. Snapshots, redo logs, and tombstones are never dropped prematurely.
4. Actor IDs and epochs remain valid across crashes and membership changes.
5. Merges uphold the join/ordering contract.

**Eventual** never guarantees every read sees new state within 100 ms; if the app needs read-your-writes, monotonic reads, or bounded staleness, add routing, session tokens, or version checks.

### Business Double-ACK Risk

If two offline regions both confirm the same single seat for two customers, having a post-merge rule pick one record cannot make both "booking confirmed" promises valid. Use an authority or an escrow/rights model suited to the invariant.

### Never Choose Remove-Wins Just Because It Sounds "Safe"

If a user likes a post on device A and accidentally unlikes/removes it concurrently from device B, remove-wins drops the new like. Conversely, when an admin revokes access, add-wins creates a security risk. **Business intent matters more than algorithm labels.**

## 34. Choosing Policies per Use Case

| Scenario | Starting Direction | Invariants / Pitfalls |
|---|---|---|
| Multi-region total views | G-/PN-Counter or event ledger | Duplicate requests, resets, time windows |
| Unique user views | Set/sketch + dedup | Cannot simply increment per request |
| Offline favorites | Add-wins OR-Set depending on UX | Concurrent remove may not win |
| Blocklist | Remove-wins or authority | Access revoked prior to convergence |
| Shopping cart | OR-Map + quantity policy | Item remove vs. concurrent increment |
| Inventory | Conditional update / escrow | Must stay non-negative |
| Single-use voucher | Unique claim + idempotency | Two regions must not both claim |
| Access control | Strong authoritative ACL where needed | Stale replicas can still `ALLOW` |
| Document tags | OR-Set / LWW per requirements | Re-adding after deletion |
| Account deletion | Delete workflow + tombstones + retention | Backups / offline restores |
| Coupon usage cap | Escrow / quota authority | Even converging counters can exceed cap |

### Example Policy Document

```yaml
resource: favorites
scope: tenantId + userId
offlineWritesAllowed: true
mergePolicy: observed-remove-add-wins
removeSemantics: remove-observed-add-tags
reAddAllowed: true
deleteWholeList:
  semantics: authoritative-generation-bump
rejoin:
  staleGeneration: require-resync
readConsistency: eventual-with-session-version-when-needed
```

This is purely an **illustrative contract**, not configuration for a specific CRDT library. Guarantees require real implementation enforcement; writing YAML creates no guarantees on its own.

## 35. Monitoring Metadata and Convergence

| Suggested Metric | What to Watch |
|---|---|
| `crdt_merge_backlog` | How many replicas await synchronization |
| `counter_component_count` | Number of components/actors |
| `counter_value_disagreement` | Divergence across read scopes |
| `increment_dedup_count` | Replays blocked by deduplication |
| `orset_add_tag_count` | Retained add metadata |
| `orset_removed_tag_count` | Tombstones / removed tags |
| `causal_context_bytes` | Vector/context payload size |
| `stale_delete_rejected_count` | Old versions/generations blocked |
| `resurrected_record_detected_count` | Deleted records reappearing |
| `gc_waiting_for_offline_replica` | Compaction blocked awaiting safety |
| `escrow_rights_exhausted_count` | Offline requests rejected due to exhausted rights |
| `read_staleness_seconds` | Staleness measured per read path |

These names are instrumentation examples, **not default built-in database metrics**.

Never put high-cardinality emails, user IDs, or raw keys into metric labels; group by service, region, replica group, data type, and operation class, keeping granular IDs in access-controlled logs.

### Do Not Measure "Final States Equal" Alone

Two replicas eventually matching does not prove the system returned valid answers at every moment. If an API served unauthorized reads during a partition, post-partition convergence does not erase the incident.

## 36. Fault Injection in the Lab

Run only with synthetic data in authorized environments.

### Test A — Offline Increments

```text
A starts [0,0]; B starts [0,0]
A +3; B +2
Merge B -> A, A -> B, B -> A again
Expected final value: 5
```

Next, retry **one logical increment** at A with the same `requestId`. Without input deduplication, the count becomes 6. Separate request-replay bugs from join correctness.

### Test B — Decrementing Past Stock

`Stock=1`; two offline replicas both decrement 1. Merge the PN-Counter and observe `-1`; design escrow or conditional authority to block overselling.

### Test C — Add-Wins OR-Set

Initially X has tag `A:1`. R1 removes observed `A:1`; R2 concurrently adds X with tag `B:2`. Merge in both orders; X survives.

### Test D — Causally Later Removal

R1 syncs and observes `B:2`, then calls `removeObserved(X)`. Merge again; X disappears. Explain why this does not contradict add-wins.

### Test E — Tombstone GC

An offline replica holds an old copy; remaining replicas delete and prematurely purge tombstones in the lab. Observe resurrection risk, then enforce rejoin / full-resync policies.

### Test F — Reset

One replica has component `A=100`; another resets to 0, then merges. Observe old state returning; test new epochs with fencing.

### Test G — LWW Clock Skew

Create two devices with skewed clocks and concurrent add/remove operations. Compare LWW outcomes against add-wins and remove-wins; state expected product behavior.

### Test H — Business Invariant

Simulate two regions accepting reservations for one last seat while partitioned. Let both ACK and then merge; explain why picking a single winner afterward does not make both initial ACKs valid.

## 37. Common Misconceptions

| Misconception | Accurate Understanding |
|---|---|
| "Sync counters by adding both totals" | Duplicate states double-count |
| "LWW preserves all increments" | Concurrent updates can be dropped |
| "G-Counters support decrements" | Grow-only; PN-Counters separate add/subtract |
| "PN-Counters stay non-negative" | Offline decrements can push totals negative |
| "Just reset to zero and merge" | Stale state brings old counts back |
| "Idempotent merge means idempotent increment API" | Retries at the origin still increment again |
| "Sets only need to union visible values" | Removals can resurrect |
| "2P-Sets support re-adding after removal" | Not under the same element ID |
| "Add-wins means remove never wins" | A remove that observed the add deletes it |
| "Remove-wins bans re-adding forever" | A new add after observing removal can succeed |
| "Higher timestamp always means newer intent" | Clock skew and causal order |
| "DELETE on one replica means deleted everywhere" | Offline peers can retain old copies |
| "Expired tombstone TTL is always safe" | Rejoins and replays can resurrect records |
| "OR-Set equals Redis `SADD`/`SREM`" | Missing causal tag metadata |
| "MongoDB `$addToSet` resolves multi-primary conflicts" | Atomic single-primary operator, not an OR-Set protocol |
| "DynamoDB `ADD` makes counters CRDTs everywhere" | Check consistency and conflict modes |
| "Cassandra counter retries never double-count" | Timeouts and retries still require idempotency care |
| "Remove-wins CRDT protects revocations while offline" | Unsynced replicas can still serve `ALLOW` |
| "Logical delete means all physical copies are gone" | Backups, logs, and caches have separate lifecycles |
| "Merge convergence proves every ACK was right" | Convergence does not protect business invariants |

## 38. Practice Exercises

### Exercise 1 — Lost Update

`Count=100`. A and B both increment and write `101`. What does LWW produce, and why is it wrong when both increments represent independent intents?

### Exercise 2 — G-Counter

Given `G1=[4,0,1]` and `G2=[3,5,0]`. Compute the component-wise max join, final sum, and result if `G2` arrives twice more.

### Exercise 3 — Idempotency

A G-Counter merges properly, yet a client calls increment twice due to a timeout. Why does the result rise by two? Propose a `requestId`/ledger guard.

### Exercise 4 — PN-Counter

A adds 7 and subtracts 2; B adds 4 and subtracts 6 during a partition. Compute the post-merge value. If this tracks inventory, what invariant is missing?

### Exercise 5 — Reset

Replica A holds component 120; replica B sets zero, then merges. Explain the outcome and propose a generation or day-namespace solution.

### Exercise 6 — Escrow

`Stock=15`; A holds 9 rights and B holds 6. A spends all 9 while B spent 2; offline A tries to sell one more. Should A ACK? Design rights transfers.

### Exercise 7 — G-Set vs. 2P-Set

X is added, removed, and re-added. Compare outcomes and explain which type fits favorites.

### Exercise 8 — Concurrent OR-Set

Initially X has dot `A:1`. R1 removes observed `A:1`; R2 concurrently adds X with `B:2`. After merge, is X present? Why?

### Exercise 9 — Causal Remove

R1 observes dot `B:2` from Exercise 8, then calls `removeObserved(X)`. What is the post-merge state?

### Exercise 10 — Conflict Policy

Compare add-wins, remove-wins, and strong authority for favorites, blocklists, and sensitive ACLs. State invariants.

### Exercise 11 — Clock Skew

Device A adds X with a clock 2 minutes fast; device B removes X later in real time with a lower timestamp. Which does LWW choose?

### Exercise 12 — Clear All

A clears favorites while seeing only `POST-1` and `POST-2`; B concurrently adds `POST-3`. Does observed clear delete `POST-3`? If all prior-generation updates must be wiped, what design is needed?

### Exercise 13 — Tombstone

B is offline for 30 days. A and C purge tombstones after 7 days, and B rejoins with stale data. What happens? What resync / causal stability rules are needed?

### Exercise 14 — TTL

A token expires on A while offline B still holds it. Distinguish physical erasure, versioned expiry, and authoritative checks.

### Exercise 15 — MongoDB

Compare `$inc`, `$addToSet`, and `$pull` against G-/PN-Counters and OR-Sets. What do these commands guarantee, and what do they not guarantee?

### Exercise 16 — Redis

`SREM X` succeeds yet its ACK is lost; another user runs `SADD X`; then the old client retries `SREM X`. Why does X vanish? How do `operationId`/dots/versions help?

### Exercise 17 — DynamoDB and Cassandra

A counter update times out. Analyze why "timeout = did not increment" is false, and propose request ledgers, conditional transactions, or aggregators.

### Exercise 18 — Shopping Cart

A removes `SKU-A` while B concurrently increases `SKU-A` quantity by `+2`. State outcomes under add-wins, remove-wins, and strong authority; what must checkout verify?

### Exercise 19 — Privacy

A user requests full account erasure. List responsibilities beyond logical tombstones: backups, caches, indexes, event replays, offline devices, and audit retention.

### Exercise 20 — Test Plan

Design a 3-replica lab with counters and OR-Sets simulating partitions, duplicate syncs, request retries, stale deletes, resets, GC, and crashes/rejoins. Record expected invariants, metrics, and conclusion boundaries.

## 39. Design Checklist

1. **Define operations:** increment/decrement, add/remove, clear/reset, or document deletion?
2. **Define invariants:** can eventual counts drift? Can stock go negative? Must revocations apply immediately?
3. **Choose write scope:** single authority or multiple offline replicas?
4. **Specify concurrency:** when unseen add and remove meet, who wins?
5. **Pick representation:** G-/PN-Counter, G-/2P-/OR-/remove-wins set, LWW, or transactions/escrow.
6. **Define retry policy:** does one logical operation carry a `requestId` and deduplication?
7. **Define causal metadata:** where are actor IDs, dots, vectors, generations, and versions minted?
8. **Define deletion:** observed-remove, concurrent remove, tombstones, TTL, or physical erasure?
9. **Design GC/rejoin:** how long can an offline replica still sync incrementally?
10. **Protect permissions:** are authoritative read paths and fail-closed rules present where needed?
11. **Verify the engine:** do atomic commands genuinely provide the desired merge semantics?
12. **Test contention:** have you tested partitions, retries, replays, resets, tombstone GC, and snapshot restores?
13. **Monitor convergence:** do you measure lag, context/tombstone size, and resurrection detection?
14. **Define retention:** do tombstones, ledgers, backups, and PII follow matching policies?

## 40. Conclusion

**Counters, sets, and deletion semantics are problems of business intent.** A counter can converge by merging components and a set can converge via causal tags, yet no data type automatically knows "the user meant permanent deletion," "this increment counts only once," or "never oversell."

Remember:

- **G-Counters / PN-Counters** preserve individual contributions instead of overwriting scalars; merging state by max guards against duplicate snapshots, not duplicate user requests.
- **G-Sets, 2P-Sets, OR-Sets, remove-wins, and LWW** offer distinct promises under concurrent adds and removes. Never swap them carelessly.
- **Causal order** determines which additions a removal observed. Add-wins does not mean deletions never take effect.
- **Tombstones, versions, and generations** prevent stale events or replicas from resurrecting deleted data; purging metadata early causes zombie data.
- **TTLs and logical deletes are not complete physical erasure**; privacy and backup retention require dedicated workflows.
- **Convergent counters do not enforce non-negativity**; inventory, quotas, payments, unique claims, and ACLs may require an authority or escrow.
- **Atomic operators in MongoDB, Redis, DynamoDB, and Cassandra** differ in scope and semantics from multi-writer CRDTs; verify your exact engine and version.
- **Retries and unknown outcomes** require request ledgers / operation IDs; otherwise increments double-count and retried deletes wipe out new additions.

Before adding a counter or set to a distributed NoSQL system, ask:

> **"How must two mutually unseen edits merge; should a deletion wipe out a concurrent addition; what data or metadata must survive to stop resurrection; and are there invariants that cannot wait for replicas to converge?"**

Answering those four questions accurately is the foundation for choosing the right data types, operators, retry strategies, and synchronization policies.
