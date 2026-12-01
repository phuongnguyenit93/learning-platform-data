# Identifying Multiple Versions of the Same Data in Distributed Systems

In a distributed NoSQL database, the same record can be stored across multiple nodes, multiple geographic regions, or on user devices working offline. When all changes are propagated and applied in the same order, replicas can eventually represent an identical state. However, **networks are not always reliable, clients can write concurrently, and synchronization often occurs asynchronously**. As a result, two locations can hold data sharing the same identifier while differing in content and update history.

For example, a customer profile management application stores a document:

~~~json
{
  "tenantId": "T-01",
  "customerId": "C-100",
  "email": "an@example.test",
  "phone": "0900000000",
  "status": "ACTIVE"
}
~~~

While Region A and Region B lose connectivity:

- A client in A updates `phone` to `0911111111`.
- A client in B updates `email` to `an.new@example.test`.
- Both sides may return local success according to the deployment's write policy.
- Upon resynchronization, the system sees **two different versions of the same `customerId=C-100`**.

We need to answer: which version descends from which, which versions were created independently, is there a genuine conflict, and what information must be preserved before reconciliation? Simply comparing timestamps or treating the "newest" replica by wall clock as authoritative can inadvertently lose a valid update.

This lesson in the **Conflict and Synchronization** chapter focuses on **identifying multiple versions**: identifying records and change operations, determining causal relationships, using revisions/ETags, vector clocks, version vectors, logical clocks, causal metadata, event history, tombstones, and replica comparison mechanisms. Conflict resolution (last-write-wins, merge, CRDTs, or business review) is presented as the next step, and must not be confused with the identification step.

> **Scope:** The terms `revision`, `version`, `timestamp`, `etag`, `vector clock`, `sibling`, `conflict`, `MVCC`, and `replication sequence` have specific meanings that vary across NoSQL systems. Examples from the Dynamo/Cassandra family, CouchDB, MongoDB, DynamoDB, Cosmos DB, or offline sync are used solely to illustrate questions that need to be verified. Do not assume from a product name alone that every version or configuration stores siblings or supports the same causal guarantees.

## 1. What Defines "The Same Data"?

Before comparing versions, the system must determine **whether two values belong to the same logical entity**.

~~~text
Identity:
    (tenantId, entityType, entityId)

Example:
    (T-01, Customer, C-100)
~~~

A document on node A and a document on node B may share the ID `C-100`, but if their tenants differ, they are **not** the same entity. Conversely, a single entity may have read models and copies with different physical IDs.

### 1.1. Three Layers Easily Confused

| Layer | Meaning | Example |
|---|---|---|
| **Logical entity** | Business entity with a stable identity | Customer C-100 of tenant T-01 |
| **Version** | A state or change with provenance metadata | C-100 at revision 8 |
| **Replica/copy** | Storage location holding a copy of a version or state | A, B, and C all holding revision 8 |

Three replicas all holding the exact same revision 8 **do not mean there are three conflicting versions**. They are simply three copies of one history.

### 1.2. Identity Must Remain Stable Across Synchronization

An offline application that creates a record on a device using a random UUID and then syncs to the server may need to preserve a stable `entityId` so all subsequent operations target the same entity. If every retry generates a new ID, the system may treat one intent as multiple distinct entities rather than a "version conflict."

### 1.3. One Entity Can Have Multiple Materializations

~~~text
Customer source document
  -> Search index entry
  -> Customer-by-email lookup
  -> Analytics projection
  -> Local offline cache
~~~

These materialized copies often update with delay. A difference between the source and the search index **does not automatically constitute two concurrent versions** needing a merge; it may simply be pipeline lag.

### 1.4. Version Scope

A version counter on `Customer C-100` is distinct from the version of `Order O-200`. Having `version=8` on two different entities establishes no temporal or causal relationship between them unless the system provides additional metadata or protocol guarantees for that scope.

## 2. Causes That Produce Multiple Versions

### 2.1. Concurrent Writes

Two clients read revision 7 and modify it simultaneously:

~~~text
Client A reads v7 -> writes phone.
Client B reads v7 -> writes email.
~~~

If the system allows both writes without a sufficiently strong compare-and-set or transaction guard, it can produce two outcomes sharing the same parent revision 7.

### 2.2. Network Partition

Region A and Region B cannot communicate. Each region may continue accepting writes under a multi-writer or local-availability mode. The change history branches.

### 2.3. Replication Lag

Node A already has the new version while node B has not received it yet. This may be an **older and newer version in an ancestor–descendant relationship**, rather than two concurrent writes.

### 2.4. Retries and Lost ACKs

The server commits version 8, but the client does not receive the response; the client retries with a new command ID and creates version 9. This is **applying the same intent twice** if idempotency is missing. A duplicate command must be distinguished from a legitimate concurrent update.

### 2.5. Offline-First / Mobile Devices

Two devices both open v7, go offline for a day, and make different edits. Upon reconnecting, the server cannot rely solely on upload time to infer that "the change uploaded later must descend from the earlier one."

### 2.6. Leader Changes and Failover

An old leader has uncommitted writes in its local log; the new leader commits a different history. Uncommitted entries may be rolled back according to the protocol and should not be confused with committed sibling versions exposed by the product.

### 2.7. Restores or Stale Replays

A worker reads snapshot v7 and replays an old event after the source has already reached v10. Without a version or epoch check, it can overwrite newer data with stale state.

### 2.8. Deleting and Recreating the Same ID

One replica sees a tombstone (deleted), while another replica still holds the old document. Without deletion metadata, anti-entropy can resurrect deleted data. Sharing an ID is not enough to determine "which copy is newer."

## 3. One Timeline: Stale Copy, Newer Copy, and Two Branches

Starting point:

~~~text
v7 = {name: "An", phone: "0900", email: "old@example.test"}
~~~

Three scenarios:

**Scenario A — Pure lag**

~~~text
v7 ----> v8(phone="0911")
          ^
          A already has v8

B only has v7.
~~~

If v8 descends from v7, they are causally ordered; B simply needs to catch up.

**Scenario B — Concurrent writes**

~~~text
          +----> v8A(phone="0911")
v7 ------|
          +----> v8B(email="new@example.test")
~~~

v8A and v8B share ancestor v7 without observing each other's changes. They are **concurrent versions** if metadata or the protocol confirms that relationship.

**Scenario C — Merge**

~~~text
          +----> v8A ----+
v7 ------|               +----> v9M (merged)
          +----> v8B ----+
~~~

v9M records that **both branches** have been accounted for. If v9M's causal metadata encompasses both v8A and v8B, it can **dominate** those versions.

### 3.1. Different Values Are Not Always Concurrent

`v7.email=old` and `v8.email=new` can be sequential updates. Do not trigger a "conflict" UI for every instance of replica lag.

### 3.2. Identical Values Do Not Guarantee the Same History

Two independent clients both write `status=ACTIVE`. The payloads match, yet they may be two concurrent writes. This matters for auditing, idempotency, and downstream side effects.

### 3.3. Equal Timestamps Do Not Mean the Same Version

Millisecond resolution can collide, and clocks can skew. Do not use `updatedAt` as a unique version ID when histories must be distinguished.

## 4. Causal Relationship: Happens-Before

The notation \(a \rightarrow b\) means event \(a\) **happens-before** event \(b\): there is a causal relationship or ordering propagated through communication. Broadly:

1. Within a single sequential execution thread, an earlier event happens before a later event.
2. Sending a message happens before receiving that same message.
3. The relation is transitive: if \(a\rightarrow b\) and \(b\rightarrow c\), then \(a\rightarrow c\).

If there is **no** evidence of \(a\rightarrow b\) or \(b\rightarrow a\), the two events can be considered **concurrent** in the causal model.

### 4.1. Concurrent Does Not Necessarily Mean the Same Millisecond

Two writes 10 minutes apart by wall-clock time can still be **causally unrelated** if two regions are partitioned and have not seen each other's writes. "Concurrent" in causal ordering **does not merely mean simultaneous wall-clock time**.

### 4.2. Happens-Before Differs from Physical Time Order

Node A's clock may be 30 seconds ahead of B's. B can receive an event from A and then perform a subsequent write whose local timestamp on B is smaller than A's timestamp. \(A\rightarrow B\) still holds, even though wall-clock comparison looks reversed.

### 4.3. Partial Order

Not every pair of versions is comparable in causal order:

~~~text
A dominates B      -> A already knows B's history.
B dominates A      -> B already knows A's history.
A concurrent B     -> Neither branch encompasses the other.
A equal B context  -> Same causal context; requires an additional dot/version ID
                       if individual events must be distinguished.
~~~

### 4.4. Why Is Causal Metadata Needed?

Inspecting only the document payload and timestamp cannot distinguish "B has not yet synced A's v8" from "B independently updated from v7." Metadata provides the evidence needed to avoid arbitrarily discarding a valid version.

## 5. Common Ways to Attach Versions

| Approach | Representation | What It Helps With | What It Does Not Solve |
|---|---|---|---|
| Scalar integer | `version: 8` | OCC on a single owner/sequential stream | Causal concurrency across independent writers |
| ETag/revision token | `"etag":"opaque-token"` | Conditional updates, cache validation | Causality if the token is purely opaque |
| Wall-clock timestamp | `updatedAt` | Display, retention, LWW if chosen by policy | Clock skew, concurrent causality |
| Lamport logical clock | `(counter, actor)` | Logical ordering respecting one-way happens-before | Full concurrency detection |
| Vector clock | `{A:3,B:2}` | Dominance/concurrency over an actor set | Metadata growth, actor lifecycle |
| Version vector / dotted | Causal context + event dot | Causality with multiple updates/replicas | Domain merge semantics |
| Commit log position | `(term,index)` or sequence | Ordering within a replication group | Cross-group global ordering |
| MVCC transaction ID | Revision/snapshot version | Snapshot reads and distinguishing local versions | Global causal histories unless designed for it |
| Event sequence | Stream partition offset | Replay/ordering within a stream partition | System-wide ordering across partitions |
| Content hash | `sha256(payload)` | Content verification / byte deduplication | Causal order, uniqueness of intent |

### 5.1. There Is No Single "Best Version Metadata" for Every System

An API that writes only to an authoritative leader can use an integer version + conditional update. A multi-master offline app may require causal metadata. An event-sourced system can use per-aggregate sequences and immutable event IDs.

### 5.2. Version ID and Causal Context Are Two Distinct Dimensions

`versionId` identifies a specific version; `causalContext` tells you which writes that version has seen. An opaque UUID is great for distinguishing two writes, but it does not by itself tell you which UUID descends from which.

### 5.3. Clock Values and Revision Values Are Different Things

`updatedAt` serves time-based reporting; `revision` typically serves concurrency control; `eventId` serves deduplication; `vector` serves causality. Do not arbitrarily overload a single field with every responsibility.

## 6. Integer Version + Optimistic Concurrency Control

For a document written through **a single authoritative source** whose API supports atomic conditional updates:

~~~json
{
  "tenantId": "T-01",
  "customerId": "C-100",
  "version": 7,
  "phone": "0900",
  "email": "old@example.test"
}
~~~

Clients A and B both read version 7. A wants to change `phone`, and B wants to change `email`.

~~~text
A: UPDATE Customer
   SET phone="0911", version=8
   WHERE id=C-100 AND version=7
   -> SUCCESS

B: UPDATE Customer
   SET email="new@example.test", version=8
   WHERE id=C-100 AND version=7
   -> CONDITION_FAILED
~~~

If the condition and update are **atomic** on the owner, B does not silently overwrite A. B must read version 8, apply its change on top of it, and attempt `version=8 -> 9` if appropriate.

### 6.1. Monotonically Increasing Versions Require a Single Authority

Two regions independently incrementing `version=7 -> 8` while partitioned can both produce **different version 8s**. The scalar `8` does not explain which branch wins or which encompasses which. Multi-writer setups require an appropriate mechanism to track source/causal history.

### 6.2. Do Not Rely on Uncoordinated Read–Then–Write

~~~text
GET version=7
if version == 7:
    WRITE new document without condition
~~~

Two clients can both pass the `if` check. CAS/conditional writes must be enforced at the commit boundary.

### 6.3. On Version Mismatch, Do Not Default to Auto-Merge

If A changes `phone` and B changes `email`, merging the two fields may be reasonable. However, if A executes `CANCEL Order` and B executes `CONFIRM Order`, you cannot simply merge or pick the latest state without checking business transition rules.

### 6.4. OCC Prevents Conflicts Rather Than Storing Every Sibling

With a single authoritative owner, B can be rejected immediately, so only one committed branch exists. An offline/multi-writer system may **accept** both branches and store metadata for later reconciliation; these are two different models.

## 7. ETag and Opaque Revision Tokens

An API may return:

~~~http
HTTP/1.1 200 OK
ETag: "cust-C100-rev7"
Content-Type: application/json

{"customerId":"C-100","phone":"0900"}
~~~

The client sends:

~~~http
PUT /customers/C-100 HTTP/1.1
If-Match: "cust-C100-rev7"
Content-Type: application/json

{"customerId":"C-100","phone":"0911"}
~~~

The server updates if the ETag still matches; if it has changed, it can return `412 Precondition Failed` per the API contract.

### 7.1. An ETag Is a Token, Not a Timestamp

ETags should generally be treated as **opaque**. Do not parse `"rev7"` to assert causal order or compute the next ETag yourself unless the server explicitly publishes that format.

### 7.2. ETags Are Not Inherently Globally Unique

An API may generate ETags per resource and representation. Read the scope carefully: does the token apply to the base resource, a projection, a replica, an item, or a partition? Never use a search index's token to update the source document.

### 7.3. `If-None-Match` Can Be Used

Create-if-absent via HTTP preconditions or conditional puts helps prevent duplicate resource identities when supported by the API. However, if the response is lost after commit, the client needs a stable intent ID to tell whether a subsequent `AlreadyExists` response was caused by itself or another writer.

### 7.4. ETags and Merging

Upon receiving `412`, the client can fetch the current representation, compare it against the base revision it originally read, and decide on a three-way merge. The server will require a new CAS check to commit the merged result so a third writer cannot slip in between.

## 8. Lamport Clocks: Logical Ordering Without Full Concurrency Detection

A **Lamport logical clock** increments on local events and adjusts upon receiving a message:

~~~text
On local event:
    L = L + 1

On receive message with clock M:
    L = max(L, M) + 1
~~~

Key property:

\[
a\rightarrow b \implies L(a)<L(b).
\]

However, the converse **does not hold**: \(L(a)<L(b)\) does not prove \(a\rightarrow b\). Two independent events can still receive different counter values.

### 8.1. Total Order with a Tie-Breaker

A system can sort by `(lamportClock, actorId)` to establish a total order over writes. This is a **policy ordering**, not proof that the event with the larger clock observed the one with the smaller clock.

### 8.2. Lamport Clocks and Domain Conflicts

If you use total ordering to pick a single winner, you have already chosen a **resolution policy**. That does not magically make the discarded update "never exist"; you must still consider audit history and writes already acknowledged to clients.

### 8.3. When Are Lamport Clocks Useful?

They are useful in event ordering, causal-aware messaging, or systems needing a logical order cheaper than vector clocks. However, to reliably identify pairs of concurrent writes, vector-like causality is usually more suitable.

## 9. Vector Clocks: Representing Causal History

A **vector clock** assigns one counter per participating actor/replica:

~~~json
{
  "A": 3,
  "B": 2,
  "C": 0
}
~~~

Each component describes how much history from the corresponding actor has been observed within the scope managed by the vector.

### 9.1. Conceptual Rules

- When actor A generates a new event from an existing causal context, increment A's component.
- When receiving/merging contexts, take the **component-wise maximum** per actor.
- Compare two vectors **component-wise**.
- An actor absent from a vector is treated as having counter 0 in a basic vector clock model.

### 9.2. Dominance Relation

For vectors \(x,y\):

\[
x\preceq y \iff \forall i,\ x_i\leq y_i.
\]

If \(x\preceq y\) and at least one component is strictly smaller, \(y\) already encompasses the causal history of \(x\):

\[
x\prec y.
\]

If neither \(x\preceq y\) nor \(y\preceq x\) holds, the two vectors are called **concurrent/incomparable**.

### 9.3. Sequential Example

~~~text
v1 = {A:1, B:0}
v2 = {A:2, B:0}
v3 = {A:2, B:1}

v1 <= v2 <= v3
~~~

Under this model, v3 has observed updates A:1, A:2, and B:1.

### 9.4. Conflicting Branches Example

From a base:

~~~text
base = {A:2, B:1}

A writes:
    x = {A:3, B:1}

B writes concurrently from base:
    y = {A:2, B:2}
~~~

Compare component by component:

~~~text
x[A]=3 > y[A]=2
x[B]=1 < y[B]=2

Neither x <= y nor y <= x.
=> x and y concurrent.
~~~

You cannot decide that x or y descends from the other merely because B sent its mutation to the server an hour later than A.

### 9.5. Merging Causal Contexts

Once the application has reconciled x and y, it can construct the joined context:

~~~text
join(x,y) = component-wise max
          = {A:3, B:2}
~~~

If actor A emits a new merge event, increment A:

~~~text
merged = {A:4, B:2}
~~~

`merged` dominates both x and y. **Note:** vector join only merges **causal knowledge**; it does not automatically merge `phone`/`email` values or enforce domain invariants.

## 10. A Complete Example: Two Regions Lose Connectivity

Initially, Region A and Region B both know Customer C-100 at base vector `{A:4,B:3}`.

~~~mermaid
flowchart TD
    BASE["Base v7 context {A:4,B:3}"] --> A["Region A: edit phone; {A:5,B:3}"]
    BASE --> B["Region B: edit email; {A:4,B:4}"]
    A --> CHECK{"Causal compare"}
    B --> CHECK
    CHECK --> CONC["Two concurrent versions"]
    CONC --> MERGE["Domain merge + causal join"]
    MERGE --> M["Merged version context {A:6,B:4}"]
~~~

Timeline:

~~~text
T0: both regions have base.
T1: network partition.
T2: A accepts phone edit.
T3: B accepts email edit.
T4: network heals.
T5: replicas exchange versions and causal context.
T6: compare => concurrent.
T7: resolver merges fields if permitted by business policy.
T8: merged version records both parents' causal history.
~~~

### 10.1. Why Is Upload Timestamp Insufficient?

B may reconnect after A so B's version arrives at the server later, yet B had not seen A's phone update. Arrival time does not establish causality for operations performed prior to receiving a message.

### 10.2. What If Both Edited the Same Phone Field?

That is a conflict requiring business policy:

~~~text
A: phone = 0911
B: phone = 0922
~~~

It cannot be merged by copying "non-overlapping fields." You may ask the user to choose, pick an authoritative source, or apply LWW if losing one update is acceptable. Regardless of the choice, preserve audit/history per policy.

### 10.3. What If A Already Received B Before Editing?

If A merges B's context and then creates a new version, its vector can dominate B. In that case B is an ancestor, no longer concurrent, even if a read model still looks different due to lag.

### 10.4. What If There Is No Causal Metadata?

The system cannot reliably infer causality from payload and `updatedAt` alone. It can treat discrepancies as potential conflicts, use server-authoritative CAS, or rely on version history—never conclusively claiming "A happened after B."

## 11. Implementing Vector Clock Comparison in Java

The Java 17+ example below focuses on **comparing causal contexts**. It does not write to a NoSQL store or provide distributed consensus:

~~~java
import java.util.HashMap;
import java.util.HashSet;
import java.util.Map;
import java.util.Set;

public enum CausalRelation {
    EQUAL,
    BEFORE,
    AFTER,
    CONCURRENT
}

public record VectorClock(Map<String, Long> ticks) {
    public VectorClock {
        if (ticks == null) {
            throw new IllegalArgumentException("ticks cannot be null");
        }
        for (var e : ticks.entrySet()) {
            if (e.getKey() == null || e.getKey().isBlank()
                    || e.getValue() == null || e.getValue() < 0) {
                throw new IllegalArgumentException("invalid vector entry");
            }
        }
        ticks = Map.copyOf(ticks);
    }

    public VectorClock increment(String actor) {
        if (actor == null || actor.isBlank()) {
            throw new IllegalArgumentException("actor is required");
        }
        Map<String, Long> next = new HashMap<>(ticks);
        next.put(actor, Math.addExact(next.getOrDefault(actor, 0L), 1L));
        return new VectorClock(next);
    }

    public VectorClock join(VectorClock other) {
        Map<String, Long> result = new HashMap<>(ticks);
        other.ticks.forEach((actor, value) ->
            result.merge(actor, value, Math::max)
        );
        return new VectorClock(result);
    }

    public CausalRelation compare(VectorClock other) {
        Set<String> actors = new HashSet<>(ticks.keySet());
        actors.addAll(other.ticks.keySet());
        boolean less = false;
        boolean greater = false;

        for (String actor : actors) {
            long a = ticks.getOrDefault(actor, 0L);
            long b = other.ticks.getOrDefault(actor, 0L);
            less |= a < b;
            greater |= a > b;
        }

        if (less && greater) return CausalRelation.CONCURRENT;
        if (less) return CausalRelation.BEFORE;
        if (greater) return CausalRelation.AFTER;
        return CausalRelation.EQUAL;
    }
}
~~~

### 11.1. Usage Example

~~~java
VectorClock base = new VectorClock(Map.of("A", 2L, "B", 1L));
VectorClock onA = base.increment("A");
VectorClock onB = base.increment("B");

assert onA.compare(onB) == CausalRelation.CONCURRENT;
assert base.compare(onA) == CausalRelation.BEFORE;

VectorClock merged = onA.join(onB).increment("A");
assert onA.compare(merged) == CausalRelation.BEFORE;
assert onB.compare(merged) == CausalRelation.BEFORE;
~~~

### 11.2. What Does `EQUAL` Mean?

Two equal vectors mean the same **causal context within the model**. This does **not by itself** prove identical payloads or that two writes are a single event. A stable write ID or dot is needed if concurrency algorithms can produce multiple versions with matching contexts.

### 11.3. Actor IDs and Restarts

Do not reuse `node-1` with a counter reset to 0 after a restart if there is any risk of colliding with old history. Actor identity must include a generation/epoch, or the counter must be durably persisted per protocol. Changing IPs or node names also affects vector metadata.

### 11.4. Unbounded Actor Growth

If every new mobile device becomes a distinct actor, vectors can bloat to millions of entries. Production systems require causal context compaction, stable replica actors, dotted version vectors, or another suitable protocol; do not copy this implementation as a complete solution for millions of devices.

## 12. Unit Tests for Causal Relations

~~~java
import static org.junit.jupiter.api.Assertions.*;
import java.util.Map;
import org.junit.jupiter.api.Test;

class VectorClockTest {
    @Test
    void ancestorAndDescendantAreOrdered() {
        var base = new VectorClock(Map.of("A", 1L, "B", 2L));
        var child = new VectorClock(Map.of("A", 2L, "B", 2L));
        assertEquals(CausalRelation.BEFORE, base.compare(child));
        assertEquals(CausalRelation.AFTER, child.compare(base));
    }

    @Test
    void twoIndependentBranchesAreConcurrent() {
        var x = new VectorClock(Map.of("A", 3L, "B", 1L));
        var y = new VectorClock(Map.of("A", 2L, "B", 2L));
        assertEquals(CausalRelation.CONCURRENT, x.compare(y));
        assertEquals(CausalRelation.CONCURRENT, y.compare(x));
    }

    @Test
    void missingActorMeansZeroInThisModel() {
        var x = new VectorClock(Map.of("A", 1L));
        var y = new VectorClock(Map.of("A", 1L, "B", 1L));
        assertEquals(CausalRelation.BEFORE, x.compare(y));
    }

    @Test
    void joinedAndIncrementedVersionDominatesParents() {
        var a = new VectorClock(Map.of("A", 5L, "B", 3L));
        var b = new VectorClock(Map.of("A", 4L, "B", 4L));
        var merged = a.join(b).increment("A");
        assertEquals(CausalRelation.BEFORE, a.compare(merged));
        assertEquals(CausalRelation.BEFORE, b.compare(merged));
    }

    @Test
    void equalContextsAreEqualInVectorOrder() {
        var x = new VectorClock(Map.of("A", 4L, "B", 2L));
        var y = new VectorClock(Map.of("B", 2L, "A", 4L));
        assertEquals(CausalRelation.EQUAL, x.compare(y));
    }
}
~~~

These tests only verify vector comparison logic inside the JVM. They **do not prove** that the database's replication layer stores vectors accurately, preserves causal context without dropping it, or safely handles actor lifecycles.

### 12.1. Property-Based Tests Are Useful

Verify reflexivity, transitivity of dominance, symmetry of concurrency, and the property that join dominates parents across randomly generated valid vectors. Keep **algebraic logic** separate from **storage consistency**.

### 12.2. Multi-Node Synchronization

An integration test must simulate two writers starting from the same base across a network partition, then verify that reading yields both versions or a conflict signal depending on the API. Unit-testing vector comparison alone is insufficient.

## 13. Version Vectors, Event Dots, and Dotted Version Vectors

**Version vectors** and **vector clocks** are often used interchangeably, but in algorithms that retain multiple values/siblings, the representation can be subtler. One key requirement is distinguishing:

- **Causal context**: writes already known.
- **New event**: the specific write just generated.

A conceptual representation is the **dot**:

~~~text
dot = (actorId, sequenceNumber)

Example:
    (replica-A, 17)
~~~

A version can carry:

~~~json
{
  "versionId": "write-7bb1",
  "dot": {"actor": "A", "sequence": 17},
  "causalContext": {"A": 16, "B": 9},
  "value": {"phone": "0911"}
}
~~~

### 13.1. Why Is a Dot Needed?

Suppose two writes arrive at the same server representing two requests without properly propagated causal relationships. If they are only stamped with a shared post-merge vector context, two separate events can be **accidentally collapsed** or siblings may not be represented cleanly. A dot disambiguates the event's identity from the causal history that event observed.

### 13.2. Dotted Version Vectors Are More Than "A Vector Plus a Field"

Real algorithms define rules for issuing dots, joining contexts, discarding dominated dots, handling sync/retries, and garbage collection. The JSON above is only an intuitive model, **not** a universal serialization format or sufficient on its own to build a safe CRDT/replication engine.

### 13.3. Siblings

A system may retain multiple concurrent values for the same key:

~~~json
{
  "key": "T-01/Customer/C-100",
  "siblings": [
    {
      "versionId": "va",
      "clock": {"A": 5, "B": 3},
      "value": {"phone": "0911", "email": "old@example.test"}
    },
    {
      "versionId": "vb",
      "clock": {"A": 4, "B": 4},
      "value": {"phone": "0900", "email": "new@example.test"}
    }
  ]
}
~~~

This is an illustrative representation. Some products store conflicting revisions, some return only a winner, some merge silently, and some prevent concurrent writes via transactions/CAS.

### 13.4. Version Context Must Accompany Updates

If a client sends only a new full document without a base revision or causal token, the server may not know whether the update originated from v7 or v8. Use `If-Match`, revision tokens, or session causal contexts per the API to reduce blind overwrites.

## 14. Hybrid Logical Clocks (HLC) and Physical Timestamps

Some systems use a **Hybrid Logical Clock**, combining a physical time component with a logical counter to produce timestamps that respect ordering relationships defined by the protocol.

A conceptual representation:

~~~text
HLC = (physicalTimeComponent, logicalCounter, nodeId)
~~~

### 14.1. Intuitive Advantages

- Stays close to wall-clock time, making debugging and tracing convenient.
- The logical component distinguishes events when physical timestamps match or clocks experience issues.
- With an appropriate send/receive protocol, it can preserve the property that a causal predecessor has a smaller HLC than its successor.

### 14.2. HLC Is Not a Vector Clock

A total ordering by HLC **does not prove causality in the reverse direction**. \(HLC(a)<HLC(b)\) can occur due to physical time or the tie-breaker even when a and b are independent. Detecting concurrency completely still requires causal context or a protocol with specific guarantees.

### 14.3. Clock Skew and Limitations

HLC can mitigate some ordering issues, but it does not eliminate all clock assumptions. A system claiming bounded uncertainty or strong external consistency relies on dedicated protocols and clock assumptions. Do not assume that using HLC automatically makes every read globally linearizable.

### 14.4. Timestamp LWW Is a Policy, Not a Perfect Detector

When choosing the write with the larger timestamp, the system is **resolving** conflicts using an LWW policy. A timestamp alone cannot prove that the winning write actually observed the other write.

## 15. Multi-Version Concurrency Control (MVCC)

**MVCC** retains multiple versions of data so transactions/reads can observe a consistent snapshot and writers do not necessarily block readers the way in-place locking does.

~~~text
Document C-100:
    committed at version 10: phone=0900
    committed at version 11: phone=0911
    committed at version 12: email=new@example.test

Snapshot at version 10 -> old state.
Snapshot at version 12 -> newer committed state.
~~~

### 15.1. Multiple MVCC Versions Do Not Necessarily Mean a Replication Conflict

Two committed versions kept to serve older snapshots can belong to **a single ordered history**. Retaining two physical copies inside the engine does not imply two concurrent siblings.

### 15.2. Snapshot Timestamps Differ from Causal Vectors

A transaction snapshot ID is meaningful within the supporting transaction manager or cluster. It does not by itself describe the causal history of offline devices or independent multi-region writers.

### 15.3. Snapshot Isolation Still Has Anomalies

A transaction reading a consistent snapshot is not equivalent to serializable isolation: two transactions can update different records based on a shared invariant and cause **write skew**. Appropriate transaction isolation or a guard record is required.

### 15.4. MVCC Garbage Collection

Old versions can be vacuumed or compacted once no active snapshot needs them, depending on the engine. If an offline client relies on a base revision that has already been garbage-collected, the system must have a full-resync, merge, or conflict-resolution strategy rather than assuming every ancestor is kept forever.

## 16. Replication Log Position, Term, and Stream Offsets

Some systems expose log ordering:

~~~text
Replication group P:
    term=14
    index=101 -> Update C-100 phone
    index=102 -> Update C-100 email
~~~

### 16.1. Ordering Within a Single Group

Within a consensus-replicated log, `(term,index)` or an appropriate commit sequence can determine the order of committed entries for the **same group**. It does not automatically establish a total order across all shards or regions unless the system explicitly guarantees it.

### 16.2. Partitioned Event Streams

Kafka-like offsets and CDC sequence numbers are typically ordered only within a single partition/stream. `offset=300` in partition X is not "temporally newer" than `offset=200` in partition Y.

### 16.3. Log Sequence Differs from Document Version

A log contains events for many entities. `index=102` might update Customer B rather than Customer C-100. To determine an entity's current version, you must combine the logical entity ID with a per-entity sequence or source commit metadata.

### 16.4. Failover and Uncommitted Logs

An old leader may have local uncommitted log entries that are truncated after an election. Do not identify an entry "present on the leader's disk" as valid and user-confirmed if the contract requires a quorum commit.

## 17. Comparing Versions Across Replicas

One replica exchanges a record:

~~~json
{
  "entityId": "C-100",
  "versionId": "write-A-17",
  "clock": {"A": 17, "B": 8},
  "valueHash": "sha256:<digest>",
  "deleted": false
}
~~~

The other replica holds:

~~~json
{
  "entityId": "C-100",
  "versionId": "write-B-9",
  "clock": {"A": 16, "B": 9},
  "valueHash": "sha256:<other-digest>",
  "deleted": false
}
~~~

### 17.1. Verification Workflow

1. Confirm `tenantId/entityId` match.
2. Verify that version metadata belongs to the same generation/membership/algorithm.
3. Compare causal contexts/commit ordering per the contract.
4. If one version dominates the other, classify the other as an ancestor/stale copy.
5. If concurrent, retain candidates/metadata for the resolver according to policy.
6. If contexts are equal yet payload hashes differ, investigate collisions, inconsistent metadata/actor identity, or an algorithm allowing multiple event dots.
7. Record the decision along with provenance and the new causal context if merged.

### 17.2. Hashes Only Verify Content

A SHA-256 of the payload indicates whether two serialized values are identical or different (assuming canonical serialization). It **does not indicate** which version is causally newer and does not replace a version clock.

### 17.3. Canonical Serialization

JSON objects can differ in field order, whitespace, numeric representation `1` vs `1.0`, or Unicode normalization. To use hashes for logical byte comparison, canonical encoding matching the schema is required. Otherwise, identical data can yield different hashes without any semantic conflict.

### 17.4. Conflict Detection Does Not Always Require Fetching Full Payloads

Replicas can exchange version metadata and digests first, then fetch bodies only for disagreeing candidates. This saves bandwidth when most keys are already in sync.

## 18. Anti-Entropy and Merkle Trees: Finding Divergent Keys

At large distributed scale, comparing every record on every sync round is expensive. **Anti-entropy** is the family of exchange and reconciliation mechanisms by which replicas detect and repair differences.

One technique is the **Merkle tree**:

~~~text
               Root hash
              /         \
         hash(L)         hash(R)
         /    \           /   \
       H1      H2        H3     H4
       |       |         |      |
    keys A  keys B     keys C  keys D
~~~

Two replicas can compare root hashes; if they differ, they descend only down differing branches to narrow down the key ranges that need to be exchanged.

### 18.1. Merkle Trees Detect Differences, Not Winners

The tree reveals that a range has differing contents/digests. It **does not** by itself determine which version descends from which; replicas must still exchange version metadata and apply reconciliation policy.

### 18.2. Consistent Snapshot/Range Semantics Are Required

If one replica builds its tree at T1 and another at T2 while writes continue, root hashes may differ simply because data is changing. Anti-entropy protocols must account for snapshots, checkpoints, or version ranges to avoid false positives or repair loops.

### 18.3. Partition Keys and Ranges

Two replicas should only compare key sets for which they share ownership under valid topology/membership. If rebalancing recently changed owners, proper routing/ownership epochs are needed so migrated data is not mistaken for "missing."

### 18.4. Read Repair and Background Repair

A read can detect differing replica versions and trigger repair; background anti-entropy can sync even without reads. Both must understand conflicts, tombstones, and version metadata to avoid dropping updates.

### 18.5. Repair Does Not Replace Durability

If all replicas have lost an acknowledged write and no recovery log remains, anti-entropy cannot invent the data back. Backup/commit guarantees and repair belong to separate layers of responsibility.

## 19. Tombstones Are Versions with Delete Semantics

In a replicated system, `DELETE` often needs to be represented as **a deletion event** rather than simply removing the record from a single node.

~~~json
{
  "tenantId": "T-01",
  "entityId": "C-100",
  "versionId": "delete-B-10",
  "clock": {"A": 17, "B": 10},
  "deleted": true
}
~~~

### 19.1. Risk of Resurrection

~~~text
T0: Replica A, B have Customer C-100.
T1: B deletes C-100; retains tombstone.
T2: A disconnected, still has old live value.
T3: Tombstone removed too early at B.
T4: A reconnects, sends old live value.
T5: System sees value without delete marker -> resurrected.
~~~

### 19.2. Deletes Can Also Be Concurrent with Updates

From base v7:

~~~text
A updates phone -> v8A.
B deletes entity -> tombstone v8B.
~~~

If the two versions are concurrent, whether "delete wins or update wins" is a **resolution policy**—it cannot be decided solely because one copy has `deleted=true`. A system may choose remove-wins, add-wins, or a domain workflow.

### 19.3. Tombstone Retention

Do not garbage-collect delete markers before the system has evidence that relevant replicas/clients have observed the deletion, or before a sufficiently strong retention/sync protocol window has elapsed. Offline devices reconnecting after months make determining safe GC particularly difficult.

### 19.4. Business Erasure Differs from Logical Tombstones

Tombstones prevent resurrection during replication, but they do not automatically physically erase data from every backup, index, or object store. Privacy and retention requirements need a separate lifecycle policy.

## 20. Identifying Conflicts Before Choosing a Resolution Strategy

**Detection** answers:

~~~text
Is version A an ancestor of B?
Is version B an ancestor of A?
Are A and B concurrent?
Are these duplicate writes of one command?
~~~

**Resolution** answers:

~~~text
If concurrent:
    which value(s) are retained?
    how are fields merged?
    what business invariant must hold?
    who confirms the decision?
    how is the merge version recorded?
~~~

| Resolution Policy | Behavior | Risk |
|---|---|---|
| **Last-write-wins** | Picks one version based on ordering/timestamp rule | May lose an acknowledged update |
| **Multi-value register** | Retains multiple sibling values | Application/user must resolve |
| **Field-level merge** | Merges independent fields | Incorrect if fields are interdependent |
| **CRDT** | Merges operations/states using suitable algebra | Does not automatically enforce arbitrary invariants |
| **Application/domain merge** | Applies business rules and creates a new revision | Complex; requires audit/retry |
| **Reject one writer via CAS** | Disallows concurrent commits within scope | Reduces write availability when coordination is needed |

### 20.1. LWW Is Not Conflict Detection

If the system retains only the winner, the application may **never see siblings** to handle them. You must know whether the API exposes conflict metadata/history or only the final value.

### 20.2. Field Merging Cannot Always Be "Automatic"

Changing `phone` and `email` may be mergeable. Changing `status=CANCELED` and `charge=CAPTURED` involves a state machine with invariants; combining both can produce an invalid state.

### 20.3. Causal Join Must Accompany the Mutation

If the resolver reads branches x/y, computes a result, and writes the new record without including both causal contexts, the system may keep reporting the same conflict after replication. The merged version must be written with the appropriate metadata/protocol.

### 20.4. Resolution Itself Can Encounter Conflicts

While the resolver is processing x/y, writer C may create z. Committing the merged revision requires compare-and-set/causal validation; otherwise, it can overwrite z. "Merging once" does not grant permanent exclusivity.

## 21. Event Sourcing: Versioning via Event Streams

A system stores events per aggregate:

~~~json
{
  "aggregateId": "Order-O-100",
  "sequence": 41,
  "eventId": "evt-9d01",
  "type": "OrderConfirmed",
  "commandId": "cmd-6001"
}
~~~

### 21.1. Per-Aggregate Sequence

If an Order stream has a single authority appending with `expectedSequence`, event 42 must follow event 41. If two writers both read `expectedSequence=41`, only one append succeeds when the API enforces the condition atomically.

### 21.2. Two Independent Writers

If offline devices assign `sequence=42` locally, two events share the same number with different content. Server authority, stable event IDs, or a causal/multi-writer protocol is needed; local integer sequences alone do not resolve conflicts.

### 21.3. Idempotency

`eventId` identifies the event, while `commandId` identifies the user's intent. Retrying a command with a new `eventId` can create duplicate business events. The system should enforce consistent deduplication rules on retry.

### 21.4. Projection Lag

The Order stream already has event 42, while the read model has only replayed up to 40. This is lag; do not treat projection version 40 as a concurrent branch of the source event stream.

### 21.5. Snapshots and Replay

Snapshotting an aggregate at sequence 40 and replaying 41..42 reconstructs the current state. If a snapshot is restored with the wrong sequence, replay can miss or duplicate effects; event ordering, checkpoints, and idempotent projections are required.

## 22. Offline Sync: Base Revision and Three-Way Comparison

An offline client edits a Profile. Upon reconnecting, three states exist:

~~~text
BASE   = version the client read before going offline.
LOCAL  = state modified by the client from BASE.
REMOTE = current server state.
~~~

Example:

~~~json
{
  "base": {
    "version": "r7",
    "name": "An",
    "phone": "0900",
    "email": "old@example.test"
  },
  "local": {
    "baseVersion": "r7",
    "name": "An",
    "phone": "0911",
    "email": "old@example.test"
  },
  "remote": {
    "version": "r8",
    "name": "An",
    "phone": "0900",
    "email": "new@example.test"
  }
}
~~~

### 22.1. Three-Way Diff

- BASE → LOCAL changed `phone`.
- BASE → REMOTE changed `email`.
- If domain policy confirms the two fields are independent, both changes can be merged.

### 22.2. A Real Base Is Needed, Not Just Latest Local

Without BASE, looking only at LOCAL and REMOTE cannot tell whether a field was deliberately deleted by the user or is simply stale. Keep the base revision/diff or enough context to reconstruct it.

### 22.3. Differing Diffs Alone Do Not Guarantee Causality

Three-way merge works well when LOCAL and REMOTE are known to share a base or valid ancestry. When version lineage is complex, a revision DAG or causal metadata is required to avoid erroneous merges.

### 22.4. Is Partial Patch Better Than Full Replace?

A PATCH changing only `phone` can reduce lost updates if the server enforces proper semantics, but it does not by itself preserve cross-field invariants. Full replacement requires stricter CAS so it does not overwrite fields the client never read in their newer state.

### 22.5. Devices Offline Too Long

The server may have garbage-collected the base revision, deleted the user, or changed the schema. The client must perform a full resync, report a conflict, or run a migration rather than assuming every local state can be merged losslessly.

## 23. Cross-Region Writes and the Scope of a Revision

A service operates in two regions:

~~~text
Region A:
  entity C-100, localRevision=12

Region B:
  entity C-100, localRevision=12
~~~

Both having `12` does not mean they are the same version. Each region may increment its counter independently.

### 23.1. Identifiers with Region/Actor/Generation

An event identity can use:

~~~text
(entityId, writerActorId, actorEpoch, actorSequence)
~~~

alongside its own causal context. `actorEpoch` prevents confusing post-restart or post-lease-change sequences with old sequences. Actor identity does not replace a security principal; a writer may be a replica or coordinator depending on the protocol.

### 23.2. Causal Metadata Cannot Fix an Inventory Invariant

When two regions concurrently reserve 8 units from `stock=10`, vector clocks can **detect** the two independent branches. However, once both have already returned `RESERVED`, vectors cannot make a total of 16 valid. Preserving invariants requires an authority/quorum, escrow quotas, or explicit business compensation.

### 23.3. Session Consistency

A client that just wrote version x in Region A expects read-your-writes in B. B needs to catch up or accept a session token/causal context per the API. A local `GET` on B returning an ancestor may satisfy an eventual-consistency contract while violating a read-your-writes contract.

### 23.4. Global vs. Local Ordering

A database may offer strong consistency within a single region/item while cross-region async replication produces different histories. Document the scope and topology of `revision`, `timestamp`, and commit tokens; never compare them across regions unless the API supports it.

## 24. Read Repair Can Both Detect and Mutate State

A read across multiple replicas:

~~~text
Read key K:
    A returns version x
    B returns version y
    C returns version x
~~~

The coordinator compares version metadata:

- If x dominates y, B can be treated as lagging and repaired per protocol.
- If x and y are concurrent, siblings must be retained/resolved per policy.
- If x and y share the same context yet differ in payload, investigate metadata/protocol corruption or the conflict scheme rather than ignoring it.

### 24.1. Reads Are Not Necessarily Purely Passive

Some systems trigger read repair or anti-entropy when a read detects divergence; this can add background writes, IO, and latency. Read SLO planning must account for potential repair work.

### 24.2. Repairing from Whichever Replica "Looks Newest" Is Dangerous

Simply picking the max `updatedAt` under clock skew can overwrite a concurrent branch. Causal metadata distinguishes a stale ancestor from an independent writer.

### 24.3. A Read Quorum Does Not Automatically See the Causal Winner

Set intersection of R and W alone does not fully resolve concurrent writes, sloppy quorums, conflict resolution, and clock assumptions. Always inspect the exact semantics of the system in use.

### 24.4. Do Not Compare Too Many Versions on the Hot Read Path

If a key accumulates thousands of siblings, loading and merging all of them on every GET can become far too slow. Bounded version limits, resolver workflows, conflict backlogs, and safe compaction are needed.

## 25. Causal Metadata and Storage Costs

Per-record vector clocks can increase metadata size:

~~~text
10 actor entries x ~20 bytes metadata ~= 200 bytes
1000 actor entries x ~20 bytes metadata ~= 20 KiB
~~~

These are illustrative estimates, not actual serialization sizes.

### 25.1. Metadata Costs

- Document, index, and WAL storage footprint grows.
- Replication bandwidth increases.
- Comparing vectors consumes CPU and allocations.
- Per-device clocks grow as new devices continually appear.
- Garbage collection and tombstone retention become more complex.

### 25.2. The Actor Set Can Be Bounded

Some systems assign actors to fixed **replication nodes/regions** instead of individual clients. This keeps vector size manageable, but requires a protocol to reflect writes through coordinators and avoid accidentally merging "two writes from the same actor."

### 25.3. Compaction Must Not Strip Needed Causality

Prune actor A's counter too early, and an old version from an offline device can look new, causing false conflicts or lost dominance. Garbage collection needs evidence that the actor's history has been covered or retired per protocol.

### 25.4. Metadata Schema Versioning

When migrating from scalar revisions to vector clocks, do not compare `version=10` against `{A:6,B:4}` using ad-hoc rules. Use a migration bridge or explicit generations; mixed-mode writers can introduce ambiguity.

### 25.5. When Is a Central Authority Simpler?

If the business must preserve serializable invariants and writing during partitions is not a hard requirement, a single-writer/transaction authority + CAS may be a better fit than multi-value conflict reconciliation. Do not deploy vector clocks just because NoSQL is labeled "distributed."

## 26. Protecting Version Information Against Security Risks

### 26.1. Tenant Scope

A version key:

~~~text
(tenantId, entityId, versionId)
~~~

must be authorized per tenant. Never allow a token or API query for tenant A's version to access tenant B's document.

### 26.2. A Revision Token Is Not an Authorization Token

Knowing an ETag or revision ID does not grant read/write permission. Every request must still pass access control and ownership checks.

### 26.3. Version History Can Retain Modified or Deleted Data

Keeping many revisions for auditing can inadvertently retain PII past its expiration. Apply retention and access policies to history, snapshots, backups, and conflict siblings—not only the current document.

### 26.4. Hashes Do Not Conceal Sensitive Data

A content hash of a small or predictable payload can be vulnerable to dictionary attacks or leak equality. Using hashes/digests in logs or telemetry must consider the threat model; never assume SHA-256 anonymizes data on its own.

### 26.5. Client-Supplied Clocks Cannot Be Trusted Blindly

A malicious or misbehaving offline client could send a vector with a huge counter or a future timestamp to "win" LWW. The server must validate causal tokens, actor identity, size bounds, and counter-issuance rules; never treat external metadata as proof of authority.

## 27. Observability: Distinguishing Replica Lag from Real Conflicts

| Metric / Signal | Question |
|---|---|
| Replica apply/commit lag | How far behind is the replica? |
| Version conflict count | How many entities have concurrent candidates? |
| Sibling count distribution | How many unresolved versions does a key hold? |
| Conflict resolution latency | How long does merging take? |
| Dropped/LWW-overwritten updates | How many writes were discarded by policy? |
| CAS/ETag mismatch rate | Are there hot entities or concurrent edits? |
| CDC lag and sequence gaps | Has the projection caught up to the source? |
| Anti-entropy backlog | How many key ranges await comparison? |
| Read repair rate | Do reads frequently encounter divergent replicas? |
| Tombstone age/GC backlog | Is there a risk of resurrection? |
| Offline client age | How many devices hold very old base revisions? |
| Idempotency duplicate attempts | Are retries duplicating writes or being deduplicated? |
| Actor/vector size p95/p99 | Is metadata growing unboundedly? |
| Region conflict rate | Which regions generate the most branches? |
| Business invariant violations | Are merges producing invalid states? |

### 27.1. Distinguish Conflicts from Stale Reads

A read from B returning v7 when A already has v8 may be normal replication lag. Counting every stale read as a "conflict" creates false alarms. Inspect the **causal relation**, not merely differing `versionId` values.

### 27.2. Attach Proper Scope

Record `entityType`, region, bucket/shard, consistency mode, actor generation, and source commit/version tokens where feasible. Avoid using unbounded-cardinality `entityId` as a metric label; keep IDs in properly protected logs/traces.

### 27.3. Conflict Resolution Is a Workflow

If the application relies on users to resolve conflicts, track queue depth, age of sibling branches, retry/merge failures, and business impact—not only the count of detected conflicts.

### 27.4. Do Not Log Entire Sensitive Versions

Logs should favor metadata, safe IDs, appropriate hashes, and diagnostics; personal or financial payloads require protective policies.

## 28. Testing Pitfall-Prone Distributed Schedules

### 28.1. Test Stale Ancestor

Have A commit v8 from v7. Block replication to B so B still holds v7. Compare metadata and assert v7 is classified as an ancestor/stale copy rather than a concurrent sibling.

### 28.2. Test Two Writers from the Same Base

A and B read v7, get partitioned, and each issues a write. Under multi-writer mode, after healing, verify that the system either detects concurrent versions or applies the published conflict-resolution contract—never silently claiming one update causally superseded the other.

### 28.3. Test Merge Lineage

Resolve v8A and v8B into v9M. The causal context of v9M must encompass both parents per the algorithm; anti-entropy must not re-raise the same conflict if no new write occurred.

### 28.4. Test Equal Content, Distinct Events

Two writers both set `status=ACTIVE` from a shared base. Verify the system does not collapse two commands into a single event when audit or idempotency semantics require distinguishing them.

### 28.5. Test Clock Skew

Skew clocks between two regions in a test environment. Analyze how timestamp LWW can select the "business-wrong" version while protocol-managed causal metadata still determines the true causal relation.

### 28.6. Test Delete–Update Race

One side deletes a record while another updates from an old base. After sync, enforce the configured remove-wins, add-wins, or domain policy and verify no resurrection occurs when a tombstone has not yet propagated.

### 28.7. Test Stale Offline Client

A device holds a 3-month-old base revision after the server has compacted history. Sync must trigger fallback, full refresh, or review rather than overwriting current state with a stale full document.

### 28.8. Test Actor Restart

Restart replica A and ensure counters do not reset in a way that collides with old dots. If actor identity/epoch changes, the algorithm must interpret the new metadata correctly.

### 28.9. Test Topology Changes

When shards or replicas are added or moved, never mix version vectors across different membership generations; repair must not let a stale copy on an old owner overwrite the new owner.

### 28.10. Test Duplicate Command After ACK Loss

Have the server commit a write, drop the response, and have the client retry with the same `commandId`. Expect no second business mutation; a transport attempt or log entry may still be recorded depending on implementation, but the final outcome must be idempotent.

### 28.11. Test Read Model Snapshots

Source is at revision 10 while the search projection has only processed revision 8. The API must recognize this as projection lag and never promote the search revision over the source.

### 28.12. Never Chaos-Test Production Recklessly

Injecting partitions, killing leaders, delaying replication, or skewing clocks must only happen in authorized environments with test data, monitoring, and proper cleanup.

## 29. Case Study: User Profile Across Two Offline Devices

**Context:** A user opens their Profile on a phone and a laptop at version `r7`. The phone edits the phone number while offline; the laptop edits the email address while offline.

### 29.1. Naive Design

~~~text
On reconnect:
    PUT entire profile.
    Last request to reach server wins.
~~~

If the laptop syncs last, it can overwrite the new phone number with the old one. Using arrival timestamp as LWW can silently lose user changes without warning.

### 29.2. Base-Revision-Aware Design

Each client sends:

~~~json
{
  "entityId": "C-100",
  "baseRevision": "r7",
  "commandId": "device-phone-edit-881",
  "patch": [
    {"op": "replace", "path": "/phone", "value": "0911"}
  ]
}
~~~

The server can use CAS or conflict-aware sync. If another update has already moved the state to r8, the server does not blindly apply a full outdated snapshot from r7; it evaluates the patch against base/current revisions and domain rules.

### 29.3. Causal Context in True Multi-Writer Mode

If servers A and B both accept offline writes independently, vector clocks can distinguish the two branches:

~~~text
phone branch: {A:5,B:3}
email branch: {A:4,B:4}
=> concurrent
~~~

### 29.4. Domain Merge

Because phone and email are independent under business assumptions, the resolver can produce:

~~~json
{
  "phone": "0911",
  "email": "new@example.test",
  "mergedFrom": ["phone-branch", "email-branch"]
}
~~~

and store the new causal context covering both branches, then commit with CAS to avoid overwriting a third concurrent write.

### 29.5. What If Both Edited the Same Email?

There is no field-disjoint merge. The UX can display both values and ask the user to choose or apply a precedence policy. Never assume "the last device to sync" reflects the user's final intent.

## 30. Case Study: Shopping Cart, OR-Set, and Operation Conflicts

A Shopping Cart is modified from two devices:

~~~text
Base cart: {A, B}

Phone: add C
Laptop: remove B
~~~

### 30.1. Using Full-State LWW

Phone sends `{A,B,C}`; Laptop sends `{A}`. If Laptop arrives later, C can be lost. If Phone arrives later, B can be resurrected.

### 30.2. Using an Operation-Centric Representation

~~~text
Add(C, operationId=op-31)
Remove(B, observedTags=[tag-B1], operationId=op-32)
~~~

An OR-set (observed-remove set) CRDT can merge additions and removals using tags and causal context, according to the chosen add-wins or remove-wins semantics.

### 30.3. CRDTs Do Not Manage Inventory Automatically

The cart may validly converge to `{A,C}`, yet item C could be out of stock. Checkout still requires an inventory authority or conditional reservation to prevent overselling.

### 30.4. Quantity Is More Than Set Membership

Per-SKU quantities, remove-all, undo, price at checkout, and coupons each carry distinct semantics. Do not force a textbook CRDT set onto every part of a shopping cart if state transitions require extra invariants.

### 30.5. Distinguish Commands from Versions

A cart update carries `operationId` to prevent duplicates on retry, while state version/causal context distinguishes synchronization history. These two pieces of metadata serve different responsibilities even when carried in the same event envelope.

## 31. Case Study: Multi-Region Inventory and the Limits of Conflict Detection

Total stock is 10 units. A and B are two regions that have lost connectivity:

~~~text
Base stock=10.
Region A confirms reservation of 8.
Region B confirms reservation of 8.
~~~

Vector clocks can show:

~~~text
A reservation branch: {A:4,B:2}
B reservation branch: {A:3,B:3}
=> concurrent
~~~

However, **detecting the two branches after both returned CONFIRMED** does not prevent overselling 16 > 10.

### 31.1. Detection Does Not Replace Prevention

Invariants that must hold at commit time require an authority, transactions, or an appropriate allocation protocol—never waiting until anti-entropy to discover the violation.

### 31.2. Single Authority

All reservations execute an atomic conditional update at a single owner. During a partition, the side unable to reach the owner may have to return `PENDING` or reject. The tradeoff is lower write availability in exchange for invariant safety.

### 31.3. Escrow Quotas

Pre-allocate 6 units to A and 4 units to B; each region only accepts within its quota. Transferring quota requires a protocol that avoids double allocation. Causal metadata remains useful for audit/sync, but allocation rights must be protected independently.

### 31.4. Conflict Resolution After an Incident

If overselling has already occurred, picking a winner via LWW cannot erase commitments already confirmed to customers. Business compensation, reservation reconciliation, and appropriate notifications are required.

## 32. API Contracts for Version-Aware Reads and Writes

A read API may return:

~~~json
{
  "entityId": "C-100",
  "version": {
    "id": "rev-8a",
    "etag": "opaque-token",
    "causal": {"A": 5, "B": 3}
  },
  "data": {
    "phone": "0911",
    "email": "old@example.test"
  },
  "status": "CURRENT_WITHIN_READ_CONSISTENCY"
}
~~~

The `status` field is an example of a **custom-designed contract**, not a built-in NoSQL enum. The system must document whether `CURRENT` means current within the source, region, session, or globally linearizable.

### 32.1. Writes with Expected Version

~~~json
{
  "commandId": "update-profile-881",
  "entityId": "C-100",
  "expectedVersionId": "rev-8a",
  "patch": [
    {"op": "replace", "path": "/phone", "value": "0922"}
  ]
}
~~~

The server applies the update only if it matches at the authoritative commit point, or returns a conflict with data to facilitate re-reading. Never treat `expectedVersionId` as an access-control credential.

### 32.2. Multi-Value Reads

If the read API can return multiple siblings:

~~~json
{
  "entityId": "C-100",
  "state": "CONFLICT",
  "siblings": [
    {"versionId": "rev-A", "causal": {"A": 5, "B": 3}},
    {"versionId": "rev-B", "causal": {"A": 4, "B": 4}}
  ]
}
~~~

The application must know which resolver is responsible, the resolution deadline, and how the update API will create a revision that encompasses both contexts.

### 32.3. Do Not Let Search Indexes Serve as Authoritative Source

A search read returning version 7 while the source is at version 8 does not mean the source is in conflict. The API should separate `sourceVersion` and `projectionCheckpoint` in its contract when supporting debugging or sync.

### 32.4. Do Not Expose Full Internal Causal Metadata Arbitrarily

Vector clocks may reveal node IDs, topology, or internal counters. Public APIs can use opaque session/revision tokens to avoid coupling clients to internals; only expose fields needed for conflict UIs when safe to do so.

## 33. A Workflow for Identifying Versions During Synchronization

1. **Determine logical identity.** Include tenant and entity type; never mix distinct records.
2. **Identify write identity.** Use a stable `commandId`, `eventId`, or dot to distinguish retries from independent writes.
3. **Check the source of truth.** Replicas, caches, search indexes, and CDC projections have different scopes.
4. **Extract valid version metadata.** Revision/ETag, causal context, commit sequence, deletion marker, and schema generation.
5. **Confirm metadata shares a frame of reference.** Same partition, actor membership, and clock version?
6. **Compare relationships.** Equal context, ancestor/dominated, descendant, or concurrent.
7. **Classify stale lag.** If the older version is an ancestor, simple catch-up or repair may suffice.
8. **Preserve concurrent candidates.** Do not discard the loser before the resolution policy is executed and recorded.
9. **Detect tombstones.** Delete vs. update can be concurrent and requires explicit rules.
10. **Apply domain resolution if needed.** LWW, field merge, CRDT, user decision, or reject/conditional retries.
11. **Write the merged version with causal lineage.** Cover all parents and check that no new write intervened.
12. **Synchronize/repair replicas.** Maintain idempotency and source authority.
13. **Monitor backlogs and cost.** Conflict counts, sibling size, lag, and tombstone retention.
14. **Test failure timelines.** Offline devices, partitions, ACK loss, actor restarts, and reconfigurations.
15. **Review privacy and retention.** Histories and conflict copies can retain deleted data.

### 33.1. Decision Matrix

| Copy A vs. B | Evidence | Baseline Action |
|---|---|---|
| A equals B | Same stable version ID/context and payload per contract | No merge needed |
| A is ancestor of B | A's context is dominated by B | Catch up A; do not raise a business conflict |
| B is ancestor of A | B's context is dominated by A | Catch up B |
| Concurrent | Neither dominates | Keep siblings and run the appropriate resolver |
| Duplicate command | Same stable `commandId` and payload | Deduplicate / return previous outcome |
| Same ID, different payload under same context | Inconsistent metadata or missing event dots | Investigate/reject; do not pick arbitrarily |
| Tombstone vs. live ancestor | Tombstone dominates live | Preserve deletion; repair stale copy |
| Tombstone vs. concurrent update | Causally incomparable | Apply remove-wins, add-wins, or domain policy |
| Incompatible context generations | Cannot compare directly | Use migration bridge, full resync, or manual recovery |

## 34. Common Pitfalls

### "Three replicas means three versions"

False. Multiple copies of the same committed revision are not sibling versions.

### "Two different payloads mean two concurrent writes"

False. They may be an ancestor and descendant, or projection lag.

### "Two identical payloads mean a single write"

False. They may be two independent writes with the same value requiring distinct event IDs/auditing.

### "A larger `updatedAt` is always causally newer"

False. Clock skew, offline edits, and upload delays can invert physical order.

### "A larger Lamport clock proves it saw the smaller event"

False. Happens-before implies Lamport order in one direction only.

### "Vector clocks automatically merge JSON"

False. Vectors only describe causal history; domain merging is a separate responsibility.

### "Equal vector clocks guarantee identical payloads"

False if metadata is mismanaged or multiple event dots are not represented.

### "Integer version 8 is enough for all multi-region writes"

False. Two independent writers can both produce scalar version 8.

### "ETags are timestamps you can parse"

You should not. ETags are typically opaque tokens whose scope is defined by the API.

### "MVCC keeping multiple versions means the system is in conflict"

False. MVCC can retain sequential committed history to serve snapshots.

### "A higher CDC offset in partition A means newer than partition B"

False. Offsets across different partitions are generally not directly comparable.

### "Differing Merkle roots tell you which version won"

False. Merkle trees detect differences; they do not establish causal order.

### "Read repair can just pick the highest timestamp"

That can lose concurrent updates, especially when clocks are unsynchronized.

### "Deleting removes the record so no version is needed"

False. Missing tombstones or causal delete markers can resurrect old data.

### "Merging siblings once makes the conflict go away permanently"

False if the merged revision lacks its parents' causal context or a new writer intervenes.

### "LWW resolving a conflict means no data is lost"

False. LWW can discard acknowledged writes; evaluate business impact and auditing.

### "Any CRDT protects inventory limits"

False. Convergence does not automatically enforce constrained quotas or invariants.

### "A user offline for 6 months can always merge cleanly with the source"

False. Base history and tombstones may be garbage-collected; fallback or full resync is needed.

### "Client-supplied version metadata is always trustworthy"

False. Clients can be buggy or forge counters/timestamps; the server must validate.

### "Keeping only the current revision is always sufficient"

False for offline sync and conflict-aware applications; maintain an appropriate policy for retaining parents, contexts, or deltas.

### "Running repair recovers every acknowledged write"

False. If data no longer exists on any durable source, repair cannot recreate it.

### "Transaction snapshots imply multi-region causal synchronization"

False. Snapshot isolation within a transaction has a different scope from multi-region causal history.

## 35. Practice Exercises

### Exercise 1 — Replica vs. Version

Nodes A, B, and C all hold Customer revision r9. B has not yet received revision r10 from A. How many logical versions are being observed? When is this pure replication lag rather than a conflict?

### Exercise 2 — Scalar Collision

Two regions both read `version=7` and each commits a local `version=8` during a partition, with different payloads. Why is scalar 8 insufficient to determine ancestry or concurrency?

### Exercise 3 — Compare Vectors

Given \(x=\{A:3,B:1\}\), \(y=\{A:2,B:2\}\), and \(z=\{A:4,B:2\}\), classify x/y, x/z, and y/z and explain each component.

### Exercise 4 — Join Contexts

Given \(a=\{A:5,B:2,C:1\}\) and \(b=\{A:4,B:4,C:1\}\), compute `join(a,b)`. If B emits a new merge event, what is the next vector? Does merging contexts automatically select the payload?

### Exercise 5 — Causality and Wall Clocks

Writer A creates an event at 10:00 on machine A; writer B observes A's event and writes at 09:59 on machine B. Analyze happens-before and explain why comparing timestamps alone fails.

### Exercise 6 — Lamport Limitation

Two independent events have Lamport timestamps 5 and 9. Can you conclude event 5 happened-before event 9? If not, what metadata is needed to detect concurrency?

### Exercise 7 — Optimistic Concurrency

Two clients both read r7 and update using `If-Match:r7`. A succeeds and B receives 412. Design a re-read + three-way merge + CAS retry flow, accounting for a writer C appearing during the merge.

### Exercise 8 — Opaque ETags

An application parses an ETag to extract `revisionNumber` and increments it before sending a PUT. Identify the dangerous assumptions regarding scope/format and describe how to use ETags properly per contract.

### Exercise 9 — Dotted Version Vectors

Explain the difference between an event identity `(actor,seq)` and a causal context vector; why is vector context alone sometimes insufficient to distinguish two independent writes?

### Exercise 10 — MVCC

A database retains committed revisions 10, 11, and 12 for old snapshot reads. Is the system holding three conflicting siblings? Contrast this with two concurrent writes descending from revision 10.

### Exercise 11 — CDC Offsets

Order events in stream partition P0 are at offset 99; Customer events in P1 are at offset 130. Can you conclude the Customer event is causally newer than the Order event? What information is required?

### Exercise 12 — Merkle Trees

Two replicas have different root hashes. Describe how to traverse the tree to locate divergent key ranges. Why can't the root hash be used to pick a winning version?

### Exercise 13 — Tombstone Resurrection

Offline replica A holds live Customer r7; B deletes Customer and the tombstone is garbage-collected early. A reconnects and syncs. Describe the resurrection risk and how to retain/GC delete metadata safely per protocol.

### Exercise 14 — Delete vs. Concurrent Update

A updates `phone` from r7; B deletes from r7. Compare their causal contexts and propose remove-wins, add-wins, or business review; describe the consequences of each policy.

### Exercise 15 — Offline Three-Way Merge

BASE has `phone=0900,email=old`. LOCAL changes `phone=0911`, and REMOTE changes `email=new`. Construct the merged version. If both LOCAL and REMOTE change `phone` to different values, how should that be handled?

### Exercise 16 — Equal Content, Distinct Commands

Two clients both send `status=ACTIVE` with different commandIds. The resulting payload is identical. When should two business events be recorded, when can they be deduplicated, and by what key?

### Exercise 17 — Vector Clock Actor Restart

Replica A issued dot `(A,19)`, restarted, and re-issued `(A,1)` because its counter was lost. Describe the risks and how to use durable sequences or generations/epochs.

### Exercise 18 — Memory Growth

An offline system has 500,000 devices as potential writers. Why is one vector entry per device impractical? Propose stable replica actors, context compaction, or an appropriate causal protocol.

### Exercise 19 — Conflict Backlog

A key accumulates 500 siblings because merges omit causal lineage. Analyze why conflicts reappear after repair and how the resolver must record the context of all parents.

### Exercise 20 — Clock Skew and LWW

Region A's clock is 3 minutes fast while B's clock is accurate. A updates from an older revision with a larger timestamp. Under LWW, which update can be lost? Why does causal metadata reveal the difference?

### Exercise 21 — Inventory Invariant

Two regions simultaneously reserve 8 from stock 10 and vector clocks detect the conflict. Why doesn't detection prevent overselling? Design an authority or escrow-quota approach along with business confirmation rules.

### Exercise 22 — Source vs. Projection

The Order source is at version r10 while the search index reflects r8. How do you determine this is lag rather than a sibling conflict? Which checkpoints and metrics are needed?

### Exercise 23 — API Versioning

Design a `GET` returning an ETag/revision and a `PATCH` accepting `expectedVersion`/`commandId`. Distinguish `412`, `409`, unknown timeouts, and read-your-writes behavior according to the contract.

### Exercise 24 — Metadata Migration

A system migrates from integer revisions to vector clocks. Design a coexistence/mapping plan, generation IDs, and handling for un-updated writers so the two formats are never compared arbitrarily.

### Exercise 25 — Security

A client submits an artificially huge vector counter to win LWW and sends an ETag belonging to another tenant. Specify the validation and authorization checks required, as well as how to protect sensitive version histories.

### Exercise 26 — Test Harness

Write an integration test specification: two writers from the same base, a network partition, writes on both branches, healing, causal comparison, lineage-preserving merge, anti-entropy execution, and verification that the old conflict does not recur. Distinguish a known ACK from an unknown outcome.

---

**Conclusion:** Identifying multiple versions of the same data in distributed NoSQL systems must begin with **logical identity, write identity, and consistency scope**, followed by determining the **historical relationship** between versions. A lagging replica may hold an ancestor; two writers unaware of each other can produce **concurrent siblings**; two identical payloads can still represent two separate events; and a tombstone is itself a meaningful version required to prevent data resurrection. **Scalar revisions and ETags** are highly effective for optimistic concurrency at an authority, whereas **vector clocks and dotted version vectors** model causality across multiple independent writers. Lamport clocks, HLCs, timestamps, and log offsets aid ordering within specific scopes but **do not automatically replace causal conflict detection**. Anti-entropy, Merkle trees, and read repair locate, compare, and synchronize divergent copies; the **resolution** step must still apply business rules and record the new causal lineage. Separating **identification, reconciliation, and commit-time invariant protection** is the key to avoiding silent loss of valid changes when systems disconnect and resynchronize.
