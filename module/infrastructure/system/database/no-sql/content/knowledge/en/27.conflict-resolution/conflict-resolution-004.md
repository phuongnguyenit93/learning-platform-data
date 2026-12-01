# Version Numbers, Logical Clocks, and Happens-Before Relationships

In a distributed NoSQL system, multiple replicas can receive changes at different times. An event may arrive late, be replayed after a timeout, or be logged on a machine with a skewed clock. Looking only at a write time `updatedAt` or a bare `version` number without understanding its semantics makes it easy to **overwrite newer data, miss conflicts, apply stale events on top of newer state, or merge user intent incorrectly**.

To handle conflicts and synchronization accurately, distinguish three layers of information:

- **Version number:** The version of an entity, mutation, or log entry within a specific scope. Typically used to prevent lost updates, check preconditions, or detect stale events.
- **Logical clock:** A clock representing the **logical order of events**, without attempting to measure physical elapsed seconds. Lamport clocks and vector clocks provide different levels of information about causal relationships.
- **Happens-before relation (`happens-before`):** A partial causal order over events, formed from program execution order within a process, message send/receive pairs, and transitivity. Two events with no such relationship in either direction are **causally concurrent (`concurrent`)**, even if they occurred at different physical wall-clock times.

**Key takeaway to internalize:** A "higher version" does not always mean "aware of all prior changes." A "larger timestamp" does not prove an event happened *later* causally. And two replicas may both hold valid values while **lacking enough information to pick a business-correct winner automatically**.

In the **Conflict and Synchronization** chapter of NoSQL Databases, this lesson builds from event histories, worked calculations, Java code, and entity/event version management through conflict-resolution policies and testing.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain **events**, **processes**, **messages**, **partial order**, **causality**, and **concurrent events**.
2. Define `happens-before` using its three foundational rules and distinguish it from physical clock order.
3. Assign and update **Lamport scalar clocks** for local events, sends, and receives; prove why `a → b ⇒ L(a) < L(b)` while the converse does not hold.
4. Use **vector clocks** to tell whether one version is an ancestor of another or whether two versions are concurrent.
5. Compare **per-record versions**, **log offsets**, **leader terms**, **Lamport timestamps**, **vector clocks**, and **hybrid logical clocks (HLC)**.
6. Design **optimistic concurrency control / CAS** with `expectedVersion` and understand its limits in multi-writer/multi-region setups.
7. Handle **out-of-order events, duplicate deliveries, retries after timeouts, tombstones, and resynchronization** without letting state regress.
8. Explain why **last-write-wins (LWW)** can converge while dropping an acknowledged change.
9. Choose among **conflict rejection, domain-aware merging, multi-value registers, CRDTs, and single authority** according to business invariants.
10. Construct event timelines and tests that separate **total order**, **causality**, **record freshness**, and **API consistency**.

## 2. Running Example: Two Replicas Concurrently Updating a Customer Profile

Suppose a customer profile is stored across two regions, A and B:

~~~json
{
  "tenantId": "shop-7",
  "customerId": "C42",
  "shippingAddress": "12 Nguyen Trai",
  "phone": "0900000000",
  "version": 7
}
~~~

Before the network outage, both replicas hold **the exact same data at version 7**.

~~~text
                   Customer C42
                        |
             +----------+----------+
             |                     |
         Replica A             Replica B
         version 7             version 7
         address=old           address=old
             |                     |
      Client on A           Client on B
~~~

During a network partition:

| Local Observation Order | Region A | Region B |
| --- | --- | --- |
| 1 | Reads C42 at version 7 | Reads C42 at version 7 |
| 2 | Updates `shippingAddress` to the new address | Updates `phone` to the new number |
| 3 | A acknowledges local write | B acknowledges local write |
| 4 | Network heals; both sides exchange changes | Both changes must be reconciled |

Both A and B may locally increment the version to 8:

~~~text
Replica A: version=8, address=new, phone=old
Replica B: version=8, address=old, phone=new
~~~

**Having the same version 8 does not mean the two copies are identical.** Without a single authority issuing a unique version per mutation, a local scalar number is **insufficient to represent conflicting branches**.

Separate three questions:

1. **Did A and B originate from the same base copy?** Yes; in this example both started from v7.
2. **Did A know about B's update when A wrote?** No.
3. **Did B know about A's update when B wrote?** No.

Therefore, the two writes are **causally concurrent**. One timestamp happening to be larger does not turn them into "A knew about B."

## 3. Physical Time, Logical Order, and Causality

### 3.1. Wall-Clock Timestamps Measure "When" According to One Clock

Example:

~~~text
Node A local clock: 10:00:00.500
Node B local clock: 10:00:00.200
~~~

You must not conclude write A occurred after write B merely because A's timestamp is larger. Node A's clock may be **400 ms ahead of real time** while B is 300 ms behind. NTP adjustments, VM pauses, leap adjustments, or manual clock changes all affect timestamps.

Wall clocks are useful for auditing, TTLs, retention, and reporting when clock uncertainty is managed; they are **not proof of causality on their own**.

### 3.2. Happens-Before Is a Partial Order

Notation:

\[
a \rightarrow b
\]

is read as **"event `a` causally precedes `b` (`happens-before`)"**.

This **does not** require knowing how many milliseconds elapsed between `a` and `b`. The relation is derived from program execution order and message exchanges.

Two events are **concurrent** if:

\[
\neg(a\rightarrow b)\quad\land\quad\neg(b\rightarrow a)
\]

Here, concurrent **does not mean occurring in the exact same millisecond**. It means the model contains no chain of causal dependencies linking the two events.

### 3.3. Logical Clocks Do Not Attempt to Measure Real Time

Lamport clocks assign an increasing order number to events. Vector clocks use multiple components to capture causal knowledge. Both operate without requiring synchronized wall clocks across servers.

### 3.4. Version Numbers Have Multiple Meanings

In system documentation, "version" may refer to:

- The number of times a document changed under an authority.
- A token for **optimistic concurrency control**.
- An `offset` in a log partition.
- A shard sequence number.
- A leader `term` or `epoch`.
- A logical event timestamp.
- A vector of per-replica counters.
- An opaque ETag that clients may only compare for **equality or inequality**.

Never compare numbers from **two different scopes** and claim the larger one represents newer state for the same data.

## 4. Defining the Happens-Before Relation

In the distributed event model, `→` is defined by three rules:

1. **Program order:** If `a` and `b` belong to the same process and `a` executes before `b`, then `a → b`.
2. **Message order:** If `a` is the **send** of a message and `b` is the **receive** of that same message, then `a → b`.
3. **Transitivity:** If `a → b` and `b → c`, then `a → c`.

Never add `a → b` merely because `a`'s physical timestamp is smaller than `b`'s or because both events belong to the same system.

### 4.1. Causal Message Diagram

~~~text
Process A                      Process B

A1: local change
    |
A2: send message M ---------> B2: receive M
    |                              |
A3: local work                    B3: update state
                                   |
                                   v
                                B4: send reply
                                   |
A4: receive reply <---------------+
~~~

We can deduce:

~~~text
A1 -> A2
A2 -> B2
B2 -> B3 -> B4
B4 -> A4
=> A1 -> B3, A1 -> A4
~~~

However, there is not necessarily any causal link between **A3** and **B3**, as those two events can execute independently after `M` is sent. Knowing `A2` precedes both does not let us infer `A3 → B3` or vice versa.

### 4.2. Properties of a Partial Order

| Property | Interpretation |
| --- | --- |
| Causal | `A` can influence `B` via program execution or messages |
| Transitive | If `A` precedes `B` and `B` precedes `C`, then `A` precedes `C` |
| Not required to compare every pair | Concurrent events can exist |
| Does not measure duration | Captures only ordering relationships |
| Depends on the observation model | "Out-of-band" communication not captured as messages can leave causal edges missing from a trace |

### 4.3. Example of Two Concurrent Writes

~~~text
Region A                         Region B
A0: read version 7               B0: read version 7
    |                                 |
A1: write address                B1: write phone
    |                                 |
A2: ACK                          B2: ACK

          (network link disconnected)
~~~

No message links `A1` and `B1`, so under this history:

~~~text
not (A1 -> B1)
not (B1 -> A1)
=> A1 concurrent with B1
~~~

This is why conflicts cannot be handled simply via `if incoming.version > local.version` when versions are issued **independently**.

## 5. Lamport Logical Clocks: Scalar Clocks

A Lamport clock uses **one monotonically increasing integer per process**. Every local event, send, and receive gets a logical timestamp.

Let `L_i` be process `i`'s counter, initialized to 0.

### 5.1. Update Rules

**Local event or send:**

\[
L_i\leftarrow L_i+1
\]

When sending message `M`, attach `timestamp = L_i` to `M`.

**Receive message `M` carrying timestamp `t`:**

\[
L_i\leftarrow\max(L_i,t)+1
\]

Assign this new timestamp to the receive event.

### 5.2. Concrete Example

~~~text
Process A                              Process B

A1 local: L_A=1                        B1 local: L_B=1
A2 send M: L_A=2 -------------------> B2 receive M:
                                      L_B=max(1,2)+1=3
A3 local: L_A=3                        B3 local: L_B=4
~~~

Relationships:

~~~text
A1 -> A2 -> B2 -> B3
L(A1)=1 < L(A2)=2 < L(B2)=3 < L(B3)=4
~~~

Note that `A3` and `B3` may have **no causal relationship**, even though `L(A3)=3 < L(B3)=4`.

### 5.3. Essential Property

\[
a\rightarrow b\quad\Longrightarrow\quad L(a)<L(b)
\]

However, the converse fails:

\[
L(a)<L(b)\quad\not\Longrightarrow\quad a\rightarrow b
\]

Two concurrent events can still receive different Lamport numbers.

**A Lamport clock is a necessary condition for causality, not a tool to definitively distinguish causal from concurrent pairs.**

### 5.4. Equal Numbers Across Two Processes

Two independent events can both receive Lamport timestamp 5. That does not mean they are the same event or carry the same data.

To order all events deterministically, use the pair:

~~~text
(lamportCounter, processId)
~~~

Example:

~~~text
(5, "A") < (5, "B")
~~~

sorted lexicographically when counters tie. This creates a **chosen total order**, yet tie-breaking **never creates causality that did not exist**.

### 5.5. Java: A Simple Lamport Clock

~~~java
public final class LamportClock {
    private long counter = 0;

    public synchronized long event() {
        return ++counter;
    }

    public synchronized long send() {
        return ++counter;
    }

    public synchronized long receive(long messageTimestamp) {
        counter = Math.max(counter, messageTimestamp) + 1;
        return counter;
    }

    public synchronized long value() {
        return counter;
    }
}
~~~

Conceptual usage example:

~~~java
LamportClock a = new LamportClock();
LamportClock b = new LamportClock();

long a1 = a.event();       // 1
long a2 = a.send();        // 2, attached to message M
long b1 = b.event();       // 1
long b2 = b.receive(a2);  // max(1,2)+1 = 3
~~~

**Limitations of this demo:**

- `synchronized` only protects a Java object **within one JVM**, not distributed consensus.
- The counter is meaningful only for a single **incarnation/process identity**; restarting from 0 without a durable generation can collide with old timestamps.
- Never use a Lamport scalar as cluster-wide CAS or uniqueness proof without a corresponding authority/commit protocol.
- If the counter approaches overflow or resets, handle lifecycles/epochs cleanly rather than silently wrapping to 0.

## 6. Lamport Total Order Differs from Causal Order

Consider two processes that exchange no messages:

~~~text
Process A: local update address, L=1
Process B: local update phone,   L=1
~~~

A system may choose:

~~~text
(1,A) < (1,B)
~~~

and process B after A under total order. This is an **ordering decision**, not proof that update B was created after observing A.

### 6.1. When Total Order Is Useful

- Deterministic ordering so nodes process **the same event list** in a consistent order.
- Logging and debugging.
- Serving as a component in mutual exclusion or ordering algorithms alongside additional conditions.

### 6.2. When Total Order Is Insufficient

- Detecting two independent updates that require merging.
- Determining whether one write observed another write.
- Protecting uniqueness or stock using only a timestamp comparator.
- Guaranteeing an event committed across a quorum.

**Distinguish "being able to order every event" from "the system having agreed to commit every event in that order."** Lamport timestamps do not implement consensus on their own.

## 7. Per-Record Version Numbers and Optimistic Concurrency Control

The most common version number in business applications is an **integer version per aggregate or document**, incremented when a valid mutation commits.

Example:

~~~json
{
  "orderId": "O900",
  "status": "CREATED",
  "version": 17
}
~~~

Two clients both read v17:

~~~text
Client A reads v17  -------> update status=PAID, expectedVersion=17
Client B reads v17  -------> update status=CANCELLED, expectedVersion=17
~~~

If the database guarantees **atomic compare-and-set on the same authoritative record**, one update succeeds and increments to v18; the other fails because version is no longer 17.

### 7.1. CAS Rule

~~~text
if stored.version == expectedVersion
   and businessTransitionAllowed(stored, mutation):
    atomically apply mutation
    stored.version = expectedVersion + 1
    return SUCCESS
else:
    return CONFLICT
~~~

"Reading the version and checking with an `if` in application code" **cannot** substitute for database-level CAS: the stored value can change between read and write.

### 7.2. Illustrative SQL-Style Example

~~~sql
UPDATE orders
SET status = 'PAID',
    version = version + 1
WHERE order_id = 'O900'
  AND status = 'CREATED'
  AND version = 17;
~~~

The application checks the affected row count:

~~~text
rowsAffected=1 -> conditional mutation succeeded
rowsAffected=0 -> state/version differed from expected; must re-read
~~~

This is the conceptual CAS model; exact atomicity, predicate support, transactions, and read consistency must be verified against your **specific NoSQL engine and API**.

### 7.3. MongoDB-Style Example

~~~javascript
db.orders.updateOne(
  {
    tenantId: "tenant-a",
    orderId: "O900",
    version: 17,
    status: "CREATED"
  },
  {
    $set: { status: "PAID" },
    $inc: { version: 1 }
  }
);
~~~

Given an appropriate document, filter, and atomic-update contract, a second client still passing `version: 17` cannot succeed after v18 commits.

### 7.4. Why Retrying After a Conflict Differs from Retrying After a Timeout

**Conflict:** The predicate failed; reload the entity and re-evaluate the business intent.

**Timeout:** The mutation may have already applied while the response was lost; retrying unconditionally or fetching the new version and reapplying a delta can **double-decrement or double-charge**. To be safe, combine a **`logicalOperationId` with idempotent outcomes**, or look up the version/operation outcome from the authoritative source.

### 7.5. Locally Incremented Versions vs. Global Authority

A single authority can issue `v17 → v18 → v19` for **one entity**; here, the version indicates the order of mutations accepted by that authority.

However, if **two uncoordinated replicas** both issue `v18` for two different writes, `v18` **cannot detect the conflict**. An authoritative version issuer or richer causal metadata is needed whenever an application accepts concurrent multi-writer updates.

### 7.6. Per-Entity Versions Do Not Order Across Entities

~~~text
Order O900 version=42
Customer C42 version=13
~~~

You cannot conclude Order's mutation happened after Customer's merely because `42 > 13`. The two counters belong to **separate scopes**.

### 7.7. The ABA Problem and Record Lifecycles

In value-based CAS, state can cycle:

~~~text
A -> B -> A
~~~

A client checking only `state=A` may miss that two mutations intervened. A monotonically increasing version catches it:

~~~text
(A, v7) -> (B, v8) -> (A, v9)
~~~

A client holding `expectedVersion=7` will not mistake state A at v9 for the old A. However, if a record is deleted and recreated with its version **reset** under the same key, ABA can return; use generations/epochs/tombstones or new domain IDs.

## 8. Per-Record Versions Are Not Cross-Replica Causal Order

A single scalar version works best when **all writes contend at a single atomic checkpoint or authority**.

In a multi-writer system:

~~~text
Base: C42 version 7

Region A accepts update A, says version 8.
Region B accepts update B, says version 8.
~~~

If the application keeps only `version=8`, it does not know:

- Do the two copies have identical content?
- Did B descend from A?
- Did A descend from B?
- Are these two child branches of v7?

**Vector clocks / version vectors** supply the causal history needed to distinguish these cases.

## 9. Vector Clocks: One Counter per Actor or Replica

A **vector clock** maintains a vector of logical counters keyed by stably identified processes or replicas.

With two replicas A and B:

\[
V=[v_A,v_B]
\]

For instance, in a model propagating full causal context:

~~~text
[3,1] = context has observed 3 events from A
        and 1 event from B
~~~

These components are neither physical timestamps nor counts of documents stored on each node.

### 9.1. Increment and Message-Receive Rules

For a fixed process set, a classical vector clock obeys:

1. Initialize all components to 0.
2. Before a local event or send at process `i`: increment component `i` by 1.
3. On send: attach the vector snapshot to the message.
4. On receive carrying vector `M`: take the component-wise maximum of the local vector and `M`, then increment the receiving process's component to record the receive event.

For **object version vectors**, the rule is typically "join the contexts of the observed versions, then increment once when creating the new version," rather than incrementing on every local/send/receive step. These two variants are related but distinct.

### 9.2. Two Concurrent Writes Example

Initially:

~~~text
A sees [0,0]
B sees [0,0]
~~~

During a network partition:

~~~text
Replica A writes address -> [1,0]
Replica B writes phone   -> [0,1]
~~~

Two vectors:

\[
V_A=[1,0], \qquad V_B=[0,1]
\]

We cannot say \(V_A\le V_B\) because A's component in \(V_A\) is larger. Nor can we say \(V_B\le V_A\) because B's component in \(V_B\) is larger.

Conclusion: **the two writes are causally concurrent under the recorded causal order**.

### 9.3. When One Version Knows Both Branches

Suppose A receives B's version and creates a new version incorporating both:

\[
\max([1,0],[0,1])=[1,1]
\]

If A then produces a subsequent mutation:

\[
[1,1]\xrightarrow{\text{write at A}}[2,1]
\]

Version `[2,1]` is a **causal descendant** of both `[1,0]` and `[0,1]` in this model.

| Version | Vector | Relation |
| --- | --- | --- |
| Base | `[0,0]` | Ancestor |
| Write A | `[1,0]` | Concurrent with B |
| Write B | `[0,1]` | Concurrent with A |
| Merged context | `[1,1]` | Knows both A and B |
| Next write at A | `[2,1]` | Descendant of both A and B |

**Vector metadata can be merged by taking the component-wise max of counters, whereas business content does not merge meaningfully via max.**

## 10. Comparing Vectors: Before, After, Equal, Concurrent

Given two vectors over the same actor set:

\[
V=(v_1,\ldots,v_n), \quad W=(w_1,\ldots,w_n)
\]

Define:

\[
V\preceq W\iff \forall i,\;v_i\le w_i
\]

`V` strictly precedes `W` if:

\[
V\prec W\iff V\preceq W\ \land\ V\ne W
\]

And they are concurrent if:

\[
\neg(V\preceq W)\ \land\ \neg(W\preceq V)
\]

### 10.1. Comparison Table

| V | W | Conclusion |
| --- | --- | --- |
| `[1,0]` | `[2,0]` | V before W |
| `[1,1]` | `[2,1]` | V before W |
| `[2,1]` | `[1,2]` | Concurrent |
| `[3,4]` | `[3,4]` | Equal |
| `[2,3]` | `[4,5]` | V before W |
| `[3,1]` | `[1,3]` | Concurrent |

### 10.2. Never Compare Counter Sums

~~~text
A = [3,1]  sum=4
B = [1,3]  sum=4
~~~

Their sums are equal, yet A and B are **concurrent**.

~~~text
A = [9,0]  sum=9
B = [0,4]  sum=4
~~~

A having a larger sum does not make B an ancestor of A. **Always compare component by component.**

### 10.3. Missing Actors in a Map

Real systems often represent vectors as maps:

~~~json
{
  "replica-a": 3,
  "replica-b": 1
}
~~~

If the protocol treats an absent component as 0, maps with different key sets can still be compared. However, you must manage **actor incarnations/generations** so a restarted node never reclaims an old ID starting back at counter 0.

### 10.4. Vectors Reflect Only Propagated Context

If a client reads write A and then issues write B, yet the client or replica B **fails to carry A's causal context**, the vector created at B drops that dependency. A vector reflects causality accurately only when the rules for **updating, propagating, and receiving context** are strictly followed.

## 11. Java: Version Vector and Comparison

This Java example represents a vector as a map where an absent actor defaults to 0. Its purpose is to demonstrate comparison semantics, not to serve as a full replication library.

~~~java
import java.util.HashMap;
import java.util.HashSet;
import java.util.Map;
import java.util.Set;

public final class VersionVector {
    public enum Relation {
        BEFORE, AFTER, EQUAL, CONCURRENT
    }

    private final Map<String, Long> counters;

    public VersionVector() {
        this.counters = new HashMap<>();
    }

    private VersionVector(Map<String, Long> data) {
        this.counters = new HashMap<>(data);
    }

    public VersionVector increment(String actorId) {
        Map<String, Long> next = new HashMap<>(counters);
        long oldValue = next.getOrDefault(actorId, 0L);
        next.put(actorId, Math.addExact(oldValue, 1));
        return new VersionVector(next);
    }

    public VersionVector join(VersionVector other) {
        Map<String, Long> next = new HashMap<>(counters);
        for (Map.Entry<String, Long> entry : other.counters.entrySet()) {
            next.merge(entry.getKey(), entry.getValue(), Math::max);
        }
        return new VersionVector(next);
    }

    public Relation compare(VersionVector other) {
        Set<String> actors = new HashSet<>(counters.keySet());
        actors.addAll(other.counters.keySet());

        boolean less = false;
        boolean greater = false;
        for (String actor : actors) {
            long left = counters.getOrDefault(actor, 0L);
            long right = other.counters.getOrDefault(actor, 0L);
            less |= left < right;
            greater |= left > right;
        }

        if (less && greater) return Relation.CONCURRENT;
        if (less) return Relation.BEFORE;
        if (greater) return Relation.AFTER;
        return Relation.EQUAL;
    }

    @Override
    public String toString() {
        return counters.toString();
    }
}
~~~

Usage example:

~~~java
VersionVector base = new VersionVector();
VersionVector a1 = base.increment("A");  // {A=1}
VersionVector b1 = base.increment("B");  // {B=1}

System.out.println(a1.compare(b1));      // CONCURRENT

VersionVector context = a1.join(b1);    // {A=1, B=1}
VersionVector a2 = context.increment("A");

System.out.println(a1.compare(a2));      // BEFORE
System.out.println(b1.compare(a2));      // BEFORE
~~~

Limitations: this code does not manage actor incarnations, persistence, event transport, duplicate delivery, client-side causal context propagation, or sibling payloads. `join` merges only **metadata counters**, not business values.

## 12. Vector Clocks and Metadata Growth

If every client gets its own component, an object edited by 10,000 clients accumulates 10,000 entries—imposing substantial storage, network, and merge costs.

Protocol-level solutions can include:

- **Replica-scoped version vectors:** One component per stable replica actor rather than per end user.
- **Dotted version vectors:** Separating the causal context from the new event's dot/identity.
- **Actor incarnations/epochs:** Ensuring node restarts or cluster membership changes do not collide with old counter histories.
- **Rule-governed pruning/truncation:** Removing entries only when the protocol proves conflict detection remains sound.
- **Log/partition-scoped causal metadata** instead of storing a full vector on every individual object.

### 12.1. Arbitrary Pruning Corrupts History

~~~text
Original context: {A:5, B:8, C:3}
Pruned context:   {A:5, B:8}
~~~

If C later returns with an older version, the system can **mistake a forgotten past event for a concurrent one or resurrect deleted data**. Never prune "inactive" components without understanding protocol semantics.

### 12.2. Actor Identity Must Be Durable

~~~text
Old actor A counter = 100.
New process reused ID A, counter = 0.
~~~

This violates the monotonic-counter assumption for that actor. Persist actor state or mint a fresh generation/actor ID per protocol.

## 13. Causal Context, Sibling Versions, and Domain Merging

Suppose Customer C42 ends up with two versions after a partition:

~~~text
Version A:
  value  = {address:"new", phone:"000"}
  vector = {A:1}

Version B:
  value  = {address:"old", phone:"999"}
  vector = {B:1}
~~~

Upon receiving two concurrent versions, a system using **multi-value registers / siblings** can retain both:

~~~json
{
  "key": "C42",
  "siblings": [
    {
      "value": {"address": "new", "phone": "000"},
      "vector": {"A": 1}
    },
    {
      "value": {"address": "old", "phone": "999"},
      "vector": {"B": 1}
    }
  ]
}
~~~

### 13.1. Merging Independent Fields

If business rules permit separating address and phone:

~~~json
{
  "address": "new",
  "phone": "999"
}
~~~

The resulting version must retain a causal context reflecting **both A and B**, and then mint a new version/event. Dropping the context causes the next sync to re-flag the old versions as a new conflict.

### 13.2. Never Merge Every Field Mechanically

An address composed of street, city, and postal code may form **a single business unit**. Mixing subfields from two updates can create an address neither user ever confirmed.

Design merges around **domain invariants**, never blindly picking the newer timestamp per field simply because two vectors are concurrent.

### 13.3. Cost of Siblings

Keeping both versions avoids silently dropping updates, at the cost of increased storage, read-API complexity, reconciliation logic, and UX complexity. Repeated unresolved conflicts can bloat the sibling set, requiring clear merge and compaction policies.

## 14. Dotted Version Vectors and Mutation Dots

Dotted version vectors distinguish:

~~~text
Causal context: {A:5, B:2}
New event dot:  (B,3)
~~~

The context captures the event history already observed; the dot identifies **the new mutation**. Separating the two helps represent concurrent writes cleanly on a single object.

### 14.1. Dots Must Be Issued Uniquely

Two clients might read the same context and both route writes through replica B. If both increment the counter client-side from the same snapshot, both could mint `(B,3)`.

A sound protocol must **guarantee dot uniqueness per actor/incarnation** and propagate causal contexts properly. This is not something solved by casually incrementing JSON fields.

### 14.2. Do Not Build Full Version Vectors from Scratch for Production

Production use requires handling actor membership, dot allocation, anti-entropy, deletion semantics, compaction, sibling resolution, crash recovery, and retries; rely on proven capabilities provided by an appropriate engine.

## 15. Hybrid Logical Clocks (HLC): Close to Real Time, Logically Ordered

Lamport clocks do not track physical time. Vector clocks capture causal ancestry, yet their metadata can grow large. A **Hybrid Logical Clock (HLC)** combines:

~~~text
HLC = (physicalComponent, logicalComponent)
~~~

Core idea:

- The **physical** part stays close to wall-clock time when physical clocks operate within skew bounds.
- The **logical** part increments to distinguish events when the physical component does not advance or when receiving a message with a higher physical timestamp.
- If `a` **happens-before** `b` and the protocol updates correctly, `HLC(a) < HLC(b)` under lexicographic comparison.

### 15.1. Local Event

Given current clock state `(p,l)` and physical clock reading `now`:

~~~text
newP = max(now, p)

if newP == p:
    newL = l + 1
else:
    newL = 0
~~~

Assign `(newP,newL)` to the local event.

### 15.2. Receiving a Message

A node receives a message carrying HLC `(p_m,l_m)` while its local clock is `(p,l)`:

~~~text
nextP = max(now, p, p_m)

if nextP == p AND nextP == p_m:
    nextL = max(l, l_m) + 1
else if nextP == p:
    nextL = l + 1
else if nextP == p_m:
    nextL = l_m + 1
else:
    nextL = 0
~~~

This is the **algorithmic model of HLC** for local and receive events. Production implementations also require synchronized access, persistence across restarts, bounded drift enforcement, overflow handling, and encoding/tie-breaking.

### 15.3. Skewed Physical Clocks Example

~~~text
Node A wall clock = 1000
Node B wall clock =  995

A event: HLC (1000,0).
A sends message with (1000,0).

B receives:
  nextP = max(995,0,1000) = 1000
  nextL = 0 + 1 = 1
  B receive event HLC = (1000,1).
~~~

Because `(1000,0) < (1000,1)`, B's receive event is ordered after A's send event **even though B's clock lags behind A's**.

### 15.4. HLC Does Not Fully Detect Concurrency

Two independent events can have:

~~~text
A: HLC (1000,0)
B: HLC (1001,0)
~~~

`HLC(A) < HLC(B)`, yet this **does not prove `A → B`**. The two events may be concurrent with slightly different physical clocks.

HLC produces well-ordered timestamps compatible with causal order, **without replacing vector clocks when exact concurrency detection is required**.

### 15.5. Never Assume HLC Grants Linearizability

HLC timestamps do not replace leaders/quorums, transaction protocols, or read consistency rules. Mutations can carry well-ordered HLCs while a replica still serves stale reads.

When a node receives a physical component **far in the future**, HLC may hold that elevated physical value for some time. Review your engine's clock-skew assumptions before relying on HLC for data coordination or TTL evaluation.

## 16. Comparing Clock and Version Mechanisms

| Mechanism | Information Stored | Detects Concurrent Writes? | Close to Wall Clock? | Best Suited For |
| --- | --- | --- | --- | --- |
| `updatedAt` | Node physical timestamp | Unreliable from timestamp alone | Yes, subject to skew | Auditing, TTLs, reporting |
| Per-record `version` | Counter/generation in one authority | CAS conflicts within record scope | No | Optimistic concurrency |
| Log offset | Position within one log partition | Not across partitions by default | No | Ordered replay within a partition |
| Lamport clock | Scalar counter | No; implies one direction only | No | Causal-compatible ordering |
| Vector clock | Per-actor counters | Yes, when context propagates fully | No | Conflict detection |
| Dotted version vector | Context plus event dot | Yes, per protocol | No | Multi-writer versioning |
| HLC | Physical + logical component | Not completely like vector clocks | Conditionally close | Distributed timestamping |
| Leader term/epoch | Write-authority/leadership generation | Does not replace vector clocks | No | Fencing and consensus |
| Opaque ETag | Token representing resource state | Mainly equality/preconditions | Not necessarily | HTTP conditional requests |

### 16.1. Pick the Tool from the Question

- "Has anyone modified this order since I read it?" → `version` / CAS.
- "Which event comes after which in a single log?" → partition offset/sequence within that log scope.
- "Could A have influenced B via messages?" → Lamport/vector reasoning.
- "Are two independent writes present that must both be preserved?" → vector clocks / version vectors or equivalent causal metadata.
- "Do I need near-real-time timestamps to order logs?" → HLC / physical timestamps with clock-skew policy.
- "Is an old worker still authorized to write?" → term / epoch / destination fencing.
- "Has the write committed by consensus?" → consensus/transaction/commit protocol, **not a timestamp alone**.

## 17. Last-Write-Wins: Convergent, Yet Capable of Losing Intent

A common policy is **LWW**: replicas select the value with the timestamp deemed newer; on ties, a deterministic tie-breaker decides.

Example:

~~~text
Region A:
  status=CANCELLED
  timestamp=1002
  ack=SUCCESS

Region B:
  status=CONFIRMED
  timestamp=1003
  ack=SUCCESS

Reconcile with LWW -> CONFIRMED.
~~~

Both replicas converge to `CONFIRMED`, yet user A **was already told the order was cancelled**. Final state convergence does not guarantee previously acknowledged commitments remain valid.

### 17.1. "Last" According to Which Timestamp?

Verify:

- Client timestamp or server timestamp?
- Wall-clock, Lamport, HLC, log sequence, or another version?
- When two timestamps tie, what is the tie-breaker?
- Under clock skew, which write wins?
- Can a late-arriving causal descendant ever be discarded?

### 17.2. Lamport Timestamps Do Not Solve Merging Either

If A and B are concurrent, the system can pick a deterministic winner via `(lamport,actorId)`. This yields a **total order**, yet does not tell you "which is the right business choice" for an invoice, payment, or shipping address.

### 17.3. When Is LWW Acceptable?

- Caches or read models rebuildable from an authoritative source.
- Non-critical preferences where losing a concurrent edit is acceptable.
- States explicitly governed by an ordered winner policy.
- UIs and workflows that clearly surface that an edit may be superseded.

Whenever **no user intent may be silently lost**, blind LWW is usually unsuitable.

### 17.4. Abnormally High Timestamps Have Long-Lived Impact

If one writer's clock runs several minutes fast, wall-clock LWW can cause subsequent legitimate writes from other nodes **to lose repeatedly**, even though they occurred later in reality. This demands clock-skew safeguards, an authority, or a different merge policy.

## 18. CRDTs: Algebraic Convergence with Boundaries

**Conflict-free Replicated Data Types (CRDTs)** are designed so compatible updates merge and converge by mathematical rules. Some CRDTs do not require a full vector clock on every mutation; exact metadata depends on the CRDT type.

### 18.1. G-Counter Example

Consider a counter across two replicas:

~~~text
Initial state: [0,0]

A increments twice -> [2,0]
B increments three times -> [0,3]
~~~

Merge via component-wise maximum:

\[
\operatorname{merge}([2,0],[0,3])=[2,3]
\]

Logical value:

\[
\operatorname{value}([2,3])=2+3=5
\]

This is a **state-based G-Counter** and its state-merge rule. The numbers in this vector track per-replica contributions rather than an object's causal version vector.

### 18.2. CRDTs Do Not Protect Non-Negative Stock Automatically

A PN-Counter merges increments and decrements to converge. Yet during a partition, two regions both seeing `stock=1` and each decrementing 1 can oversell. Counter convergence **does not enforce a global invariant like `stock ≥ 0`**.

Enforcing bounded quantities may require:

- An authority or conditional transaction.
- **Escrow / bounded counters** with pre-allocated decrement budgets.
- Changing business workflows to support backorders or compensation.

### 18.3. Set Semantics and Removals

A replicated set must define whether a concurrent `remove` beats `add`. OR-Sets and add-wins/remove-wins sets behave differently; dumping items into a JSON array with set union or timestamps does not give you a sound CRDT.

### 18.4. CRDTs and Vector Clocks Are Not Synonyms

A vector clock is **causal metadata**; a CRDT is a **data type with merge/update semantics**. They can complement each other, yet a vector clock does not merge invoices on its own, and a CRDT may use different internal metadata depending on the algorithm.

## 19. Event Delivery Does Not Preserve Causal Order by Default

Suppose the Order source emits:

~~~text
E1: Order O900 status=PAID    sourceVersion=17
E2: Order O900 status=SHIPPED sourceVersion=18
~~~

Due to event bus retries, a consumer may observe:

~~~text
Receive E2 first.
Receive E1 later.
~~~

If the consumer blindly applies events in **receipt order**, the read model can regress from `SHIPPED` back to `PAID`.

### 19.1. Guarding with Source Version

A read model can store:

~~~json
{
  "orderId": "O900",
  "status": "SHIPPED",
  "lastAppliedSourceVersion": 18
}
~~~

Given **a single authority issuing monotonically increasing versions per Order**, the rule:

~~~text
if incoming.sourceVersion > lastAppliedSourceVersion:
    apply incoming full state
    lastAppliedSourceVersion = incoming.sourceVersion
else:
    ignore as duplicate/older
~~~

works **when events carry full snapshots or updates whose semantics allow skipping intermediate versions**.

### 19.2. Beware of Delta Events

Given:

~~~text
E1: +5 points, version 17
E2: -2 points, version 18
~~~

applying E2 before E1 and dropping E1 due to its lower version **yields the wrong total**. Delta events require sequential ordering, buffering, replay from a checkpoint, or an operation-based protocol with suitable convergence properties.

**Checking `incoming.version > current.version` is not valid for every event type.**

### 19.3. Source Versions Must Be Scoped

A per-Order source version cannot be compared against a per-Shop version or global event offset:

~~~text
Order O900 version 18
Shop S12 version 30
~~~

This does not imply the Shop event causally followed the Order event. Ordering across aggregates requires causal contexts or transaction log semantics.

### 19.4. Duplicates and Retries

An event can be delivered multiple times:

~~~text
E2 attempt1 -> applied
E2 attempt2 -> duplicate
~~~

If the consumer triggers external side effects, **returning the cached outcome by idempotency key** matters even more than avoiding a second read-model write.

## 20. Transactional Outbox and Causal Order

An application typically updates an Order and emits an event:

~~~text
Update order in DB
Publish "OrderPaid" to broker
~~~

Crashing in between commits the DB update without publishing the event.

A **transactional outbox** persists the business change and outbox record within the same supported transaction or atomic boundary:

~~~text
Transaction:
  Order O900 version=18
  Outbox event E18 carrying sourceVersion=18
Commit.

CDC/worker later publishes E18.
~~~

### 20.1. Outbox Does Not Guarantee End-to-End Exactly-Once Everywhere

A publisher can send an event and crash before marking it published, causing redelivery. Consumers must still be **idempotent**.

### 20.2. An Outbox Can Span Multiple Streams

If outboxes across multiple shards or partitions publish concurrently, global order across all events may not hold. To preserve per-aggregate order, use **partition keys, sequences, or transactional source ordering** matching the protocol.

### 20.3. Causality Can Span Services

~~~text
OrderPaid E18
    -> InventoryReserved E5
         -> ShipmentCreated E2
~~~

When services propagate causal context or request correlation, the dependency chain remains traceable. Still, **individual aggregate version numbers cannot be compared directly**; `Order.version=18` and `Shipment.version=2` belong to separate scopes.

## 21. Deletes, Tombstones, and Resurrection Risk

Deletion in an asynchronously replicated system carries a dangerous failure mode:

~~~text
Replica A: deleted user U42 at version 15.
Replica B: offline, still stores U42 at version 14.
Network heals.
~~~

If A simply performs a **physical delete** leaving no metadata behind, B can replicate stale copy v14 as if it were "new," **resurrecting** the deleted user.

### 21.1. Versioned / Causally Tagged Tombstones

A logical tombstone:

~~~json
{
  "id": "U42",
  "deleted": true,
  "sourceVersion": 15,
  "deletedAt": "2026-11-14T10:00:00Z"
}
~~~

If a source authority issues monotonically increasing versions, tombstone v15 beats v14. In multi-writer setups with concurrent deletes and updates, define **remove-wins, add-wins, or domain-specific conflict resolution**.

### 21.2. How Long Must Tombstones Be Retained?

Never purge tombstones simply because "5 minutes passed" if replicas can stay offline longer and still replay old state. Account for:

- Maximum offline duration for replicas/clients.
- Anti-entropy and repair guarantees.
- Stream/log retention.
- Bootstrapping, snapshots, and reconciliation.
- Permanent erasure policies and privacy compliance.

Once tombstones are compacted/garbage-collected, the protocol must provide another mechanism so overly stale copies are never accepted.

### 21.3. Retrying Deletions

Repeating the same delete request may be idempotent with respect to "record absent," yet audits, events, counters, or downstream side effects can still duplicate if mishandled.

## 22. A Timeout Outcome Does Not Prove an Event Did Not Happen

Example:

~~~text
T0: Client sends UPDATE version 17 -> 18.
T1: DB commits version 18.
T2: Response gets lost.
T3: Client observes TIMEOUT.
~~~

The client cannot assume the mutation failed. Retrying the same intent by fetching the new version and reapplying a delta can **double-decrement or double-charge**.

### 22.1. Logical Operation ID

~~~json
{
  "logicalOperationId": "reserve-R42",
  "expectedVersion": 17,
  "operation": "RESERVE",
  "quantity": 1
}
~~~

Keep the same ID across retries. An idempotency ledger can return the previously committed outcome instead of applying the operation twice.

### 22.2. Expected Version and Operation ID Mitigate Different Risks

| Mechanism | Prevents | Does Not Prevent on Its Own |
| --- | --- | --- |
| §expectedVersion§ CAS | Concurrent lost updates on a record | Double external side effects; retries without a ledger |
| Logical operation ID | Duplicate execution of the same intent | Two distinct intent IDs racing on one resource |
| Vector clock | Detecting causal ancestry and concurrency | Stock or uniqueness business invariants |
| Leader term/fencing | Stale owners, when enforced at destination | Duplicate logical operations from the same owner |
| Event sequence | Replay/ordering within stream scope | Global order across independent streams |

### 22.3. Error Classification

**CONFLICT:** Conditional predicate failed; re-evaluate against current state.

**UNKNOWN:** No reliable outcome received; look up operation status/ledger or mark `PENDING`.

**SUCCESS:** Operation committed per the specific ACK contract, while durability and read visibility still depend on configuration.

## 23. Causal Consistency Does Not Equal Linearizability

Once versions or logical clocks are in place, a major question is: **what consistency level does the API actually promise?**

### 23.1. Causal Consistency

In a causally consistent model, if one operation **causally depends** on another, the system must present them in a compatible order to observers. **Concurrent** operations may be observed in different orders without necessarily violating causal consistency.

Session guarantees commonly discussed in this context:

- **Read-your-writes:** After completing a write, subsequent reads within a promised session observe that write or a newer state.
- **Monotonic reads:** Within a session, a client never reads an older version after observing a newer one.
- **Monotonic writes:** Sequential writes from the same client apply in the required order.
- **Writes-follow-reads:** A write following a read is ordered after all updates causally observed by that read.

Exact guarantees depend on **session/context propagation and the product contract**. Never assume an "eventually consistent" store provides all of them automatically.

### 23.2. Writes-Follow-Reads Example

~~~text
Region A:
  W1: Order marked PAID.

Client reads W1 at A,
then moves to Region B and writes:
  W2: Create shipment for the paid order.
~~~

W2 depends on W1 because the client created the shipment only after observing Order `PAID`.

If B receives W2 before W1, a system promising causal consistency must enforce the dependency (wait, carry causal context, or order via protocol) rather than applying W2 and serving reads as if W1 never happened.

### 23.3. Linearizability Is a Different Requirement

**Linearizability** additionally requires respecting the **real-time order of non-overlapping operations**, even across independent clients that never exchange causal context directly.

Example:

~~~text
Client A: write(x=1) returns SUCCESS.
                         |
                         v
Client B: read(x) begins after that success.
~~~

With a linearizable register and no intervening write, B's read must return `1` even though B never received causal context from A.

A causally consistent system may not enforce such real-time constraints across independent sessions.

### 23.4. Do Not Infer Causal Consistency Merely from Having Vector Clocks

Vector metadata helps identify dependencies, yet the system still needs a **read/write protocol** enforcing causal visibility, session migration, dependency waiting, or version routing. Simply storing a vector inside JSON and querying any replica does not create a consistency guarantee.

## 24. Event Ordering: Easily Confused Concepts

| Concept | Scope Within Which Order Is Guaranteed |
| --- | --- |
| Program order | Events within a single process |
| Happens-before | Causal edges between events |
| Lamport total order | Deterministic comparator; does not capture full causal dependency |
| Per-key version | Mutations on the same key under an authority/version protocol |
| Partition log offset | Records within one log partition |
| Global transaction order | Only when explicitly defined by engine/protocol |
| Wall-clock timestamp order | Clock readings; can invert real order due to skew |
| Leader term | Write-ownership generation order, not total order of all events |
| Vector partial order | Compares ancestry/concurrency via causal context |

### 24.1. Log Offsets Do Not Give Free Global Order

~~~text
Kafka-like partition 0:
  offset 100 -> Order O900 PAID

Partition 1:
  offset 99 -> Customer C42 ADDRESS_CHANGED
~~~

You cannot conclude the Order event followed the Customer event because `100 > 99`. **Offsets are scoped per partition**, unless a specific system defines a shared order.

### 24.2. Identical Timestamps Do Not Mean Identical Events

Two messages can share the same Lamport scalar or pre-tie-break HLC tuple; a dedicated event ID is required for deduplication.

### 24.3. Event IDs and Version IDs Differ

An event ID can identify a publish/delivery attempt; a source version numbers state transitions; a transaction ID groups multiple mutations. On retries, how event IDs are reused must be explicit so a single change is not turned into two distinct intents.

## 25. HTTP `ETag` and `If-Match` as Optimistic Concurrency

A REST API may return:

~~~http
HTTP/1.1 200 OK
ETag: "order-O900-v17"
Content-Type: application/json

{"orderId":"O900","status":"CREATED"}
~~~

The client sends a conditional update:

~~~http
PATCH /orders/O900 HTTP/1.1
If-Match: "order-O900-v17"
Content-Type: application/json

{"status":"PAID"}
~~~

If the resource changed and the ETag no longer matches under the HTTP precondition semantics used, the server can return:

~~~http
HTTP/1.1 412 Precondition Failed
~~~

### 25.1. ETags Are Opaque Tokens

Clients should not parse `"order-O900-v17"` to infer recency or magnitude. An ETag may be a hash, revision, or opaque server identifier. Applications should rely on **precondition matching per the HTTP/API contract**.

### 25.2. Does Not Solve Cross-Service Transactions

A `PATCH` with §If-Match§ protects the resource per API semantics; it does not make sending an email or charging a payment atomic with the resource update.

### 25.3. Caution with Weak ETags

HTTP defines strong and weak entity tags with different matching rules. When using §If-Match§ to prevent lost updates, follow HTTP's **strong comparison requirements** and your implementation's contract rather than assuming any ETag-shaped token acts as a strong OCC version.

## 26. Three Strategies for Handling Conflicts

When two concurrent writes occur, there are three major approaches:

### 26.1. Prevent Conflicts at the Source

An authority using CAS or transactions can disallow two writers from committing incompatible transitions.

Example:

~~~text
Order status CREATED
  -> PAID
  -> SHIPPED
~~~

A §CANCELLED§ request racing against §SHIPPED§ should be governed by the state machine and invariants, never merged blindly.

Pros: straightforward invariant enforcement. Cons: requires coordination, adding latency or reducing availability during partitions.

### 26.2. Retain Siblings and Resolve Later

Both concurrent copies are stored, and the API or a background merger resolves them:

~~~text
Conflict Set:
  version A: address=new
  version B: phone=new
~~~

Pros: no silent write drops. Cons: the application must define conflict semantics and handle multiple branches and metadata.

### 26.3. Use Mergeable Data Types

Additive counters, suitable sets, or CRDTs merge algebraically.

Pros: automatic convergence for compatible operations. Cons: cannot enforce invariants like unique bookings or non-negative inventory without added escrow or authority.

### 26.4. Business Decision Matrix

| Data | Characteristics | Direction to Consider |
| --- | --- | --- |
| Like/view counts | Additive | Aggregation / CRDT if semantics match |
| Offline shopping cart | Concurrent additions/removals | OR-Set / domain-aware merge |
| User preferences | Acceptable to lose one edit? | LWW if allowed by policy; otherwise conflict UI |
| Full mailing address | Interdependent fields | Atomic aggregate / explicit conflict |
| Order state machine | Constrained transitions | Conditional updates / authority |
| Last seat | No double booking | Conditional reservation / authoritative inventory |
| Payments | No double charging | Ledgers, provider idempotency, reconciliation |
| Search index | Read model may lag | Source versions and replay |
| Access revocation | Must not permit stale access | Stronger authority / read policy |

## 27. Case Study: Synchronizing Customer Between A and B

Let's revisit Customer C42 with two concurrent changes.

### 27.1. Timeline with Versions and Contexts

| Step | Region A | Region B |
| --- | --- | --- |
| 1 | Base v7 / context `[0,0]` | Base v7 / context `[0,0]` |
| 2 | Edits address, vector `[1,0]` | Edits phone, vector `[0,1]` |
| 3 | Local ACK | Local ACK |
| 4 | Receives version B | Receives version A |
| 5 | Vector compare: `CONCURRENT` | Vector compare: `CONCURRENT` |
| 6 | Resolves domain merge | Receives resolved version/context |

When fields are independent, both replicas can agree on:

~~~json
{
  "address": "new",
  "phone": "999",
  "resolvedFrom": [
    {"A": 1},
    {"B": 1}
  ],
  "context": {"A": 2, "B": 1}
}
~~~

The context above illustrates joining `[1,1]` and creating a new event at A yielding `[2,1]`. Field §resolvedFrom§ is explanatory metadata, not a specific database's built-in schema.

### 27.2. When Merging Is Not Possible

If both A and B edit §shippingAddress§ to **two different addresses**, the domain may require:

- Showing the conflict to the user.
- Selecting a higher-authority source (e.g., a verified workflow update).
- Routing writes through a single authority per business key.
- Storing history/intents and requesting confirmation.

Never pick "the larger timestamp" solely because it makes the database converge to a single value.

### 27.3. Reading from Another Region Right After Local ACK

If A returns ACK while replication to B is still in flight, a client moving to B can read stale data. Vector contexts let the client **request at least the causal version already observed**, provided the product supports session/causal read semantics. Never assume every read on B immediately sees A's result.

### 27.4. When a Region Is Offline Too Long

A region offline for days can resend:

- Stale updates.
- Stale deletes.
- Duplicated events.
- Changes derived from outdated causal contexts.

Anti-entropy, tombstones, log retention, and conflict policies must withstand long outages—not only 1–2 second partitions.

## 28. Test Matrix for Logical Clocks and Versions

| Scenario | Objective | What to Observe |
| --- | --- | --- |
| Concurrent local writes | Detect siblings | Incomparable vectors |
| Message send/receive | Causal clock progression | Receiver timestamp exceeds sender's |
| Clock skew | Avoid blind reliance on `updatedAt` | Logical order remains intact |
| Client retry after timeout | Avoid applying business effect twice | IDs and deduplication |
| Out-of-order snapshots | Prevent source state regression | Version guards |
| Out-of-order deltas | Avoid dropping additions/subtractions | Replay and buffering |
| Long-offline replica | Prevent resurrecting deleted records | Tombstone/version retention |
| Actor restart | Avoid colliding actor counters | Generations / incarnations |
| Multi-region concurrent updates | Avoid treating equal scalar versions as equal state | Conflict detection |
| Clock far in the future | HLC/LWW must not fail silently | Skew handling |
| Distinct log partitions | Avoid comparing offsets directly | Scoped ordering |
| New replica joins | Accurate causal context and repair | Bootstrap / catch-up |

### 28.1. Use Timelines with Causal Edges

Each test event should log:

~~~json
{
  "logicalOperationId": "op-C42-address",
  "attemptId": "attempt-1",
  "entityId": "C42",
  "region": "A",
  "actorId": "A#generation-3",
  "priorVersion": 7,
  "newVersion": 8,
  "vector": {"A#generation-3": 1},
  "lamportTime": 12,
  "eventType": "UPDATE_ADDRESS",
  "result": "LOCAL_ACK"
}
~~~

Across multi-node reads/writes, also record **invoke/response times, message send/receive IDs, source log positions, and consistency mode**. Never treat a single timestamp as proof of every ordering.

### 28.2. Do Not Equate ACK with System-Wide Durability

During testing, verify what §LOCAL_ACK§ actually means: written to RAM, local disk, majority commit, or a specific quorum? A local write can be ACKed yet later rolled back under the configured contract. Causal metadata does not by itself make a write durable.

### 28.3. Separate Correctness Tests from Benchmarks

Uniform-key throughput benchmarks prove nothing about conflict resolution during partitions. Correctness suites must exercise concurrent writes, retries, network splits, process restarts, and checkpoints; benchmarks measure p95/p99 latency, storage/index overhead, and metadata size.

## 29. Production Observability

| Metric / Log Dimension | Used to Detect |
| --- | --- |
| §version_conflict_total§ | CAS conflicts from concurrent writers |
| §vector_concurrent_versions_total§ | Number of sibling pairs detected |
| §sibling_count_per_key§ | Keys accumulating too many branches |
| §merge_duration_ms§ | Cost of conflict resolution |
| §replication_lag_ms§ | Lagging replica updates |
| §out_of_order_event_total§ | Events arriving out of source sequence |
| §duplicate_event_total§ | At-least-once redeliveries |
| §skipped_source_version_total§ | Gaps detected in delta streams |
| §tombstone_retention_age§ | Risk of pruning tombstones too early |
| §clock_skew_estimate_ms§ | Physical clock divergence across nodes |
| §future_timestamp_rejections§ | Far-future clocks bounded/rejected |
| §actor_generation_mismatch_total§ | Events from stale actor incarnations |
| §unknown_write_outcome_total§ | Timeouts with unresolved commit status |
| §reconciliation_backlog§ | Unprocessed intents or conflicts |
| §business_invariant_violations§ | Overselling, double bookings, duplicate charges |

### 29.1. Watch Metric Cardinality

Never place raw entity IDs, user IDs, or event IDs into time-series metric labels if millions exist. Aggregate by shard, region, actor group, and conflict reason; keep request-level IDs in **access-controlled traces and logs**.

### 29.2. Do Not Measure Replication Lag Alone

Two replicas converging in 3 seconds may still have violated a business invariant—for instance, both confirmed selling the last unit. Track **correctness/invariants** alongside lag and recovery.

## 30. Common Misconceptions

| Misconception | Why Is It Wrong? | Accurate Understanding |
| --- | --- | --- |
| "A larger timestamp always means a later event." | Clock skew, concurrency | Compare causal contexts/protocols |
| "Two copies at version 8 are identical." | Two writers may both assign v8 | Authority or vector conflict |
| "Order version 20 is newer than User version 15." | Different scopes | Compare only within a defined scope |
| "A lower Lamport timestamp proves happens-before." | Converse does not hold | Only `A→B` implies `L(A)<L(B)` |
| "Two events with the same Lamport counter are the same event." | Independent processes can match | Event IDs and actor tie-breaks |
| "Total ordering implies causal dependency." | Tie-breakers impose arbitrary order | Distinguish deterministic order from causal order |
| "A larger vector sum means newer." | Vectors must be compared component-wise | Partial order |
| "Equal vectors guarantee identical payloads." | Corrupt metadata, protocol bugs, or two payloads sharing a dot | Event identity and integrity checks |
| "Concurrent means the same microsecond." | Concurrent means no causal edge | Happens-before model |
| "Merging vectors via max merges data too." | Counter metadata differs from business values | Domain-aware merge / CRDTs |
| "HLC proves every smaller timestamp is a causal ancestor." | Guarantee holds one way only | HLC does not replace vectors |
| "Having a logical clock yields linearizability." | Lacks commit/read protocol | Requires authority/quorum/transactions |
| "LWW always keeps the real-time last write." | Clock skew, timestamp source | Explicit winner contract |
| "CRDTs always prevent overselling." | Convergence differs from invariants | Escrow / conditional authority |
| "A higher event `sourceVersion` lets you drop all lower ones." | Delta events can be lost | Gap detection / buffering |
| "Deleting and discarding metadata is enough." | Stale replicas can resurrect data | Tombstones / causal deletion |
| "Having an ETag gives global consensus." | ETags are mainly precondition tokens | Check API scope |
| "A timeout means nothing committed." | Response may have been lost | Idempotency / outcome lookup |
| "Partition A log offset 100 follows B offset 99." | Offsets are scoped per partition | Compare only within the same log context |
| "If replicas converge, all business promises held." | Intents may be lost or double-acked | Audit history and invariants |

## 31. Practice Exercises

### Exercise 1 — Constructing Happens-Before

Given events:

~~~text
Process A: A1 -> A2(send M) -> A3
Process B: B1 -> B2(receive M) -> B3
~~~

1. List all certain causal edges.
2. Can you assert `A3` precedes `B3`?
3. Can you assert `B1` precedes `A1`?
4. Which pairs may be concurrent?

### Exercise 2 — Computing Lamport Timestamps

Initially both A and B have Lamport counter = 0:

~~~text
A: local event -> send M -> local event
B: local event -> receive M -> send N
A: receive N
~~~

Compute every timestamp using `+1` for local/send and `max(local, received)+1` for receive. Explain why a receive event always has a strictly larger timestamp than its corresponding send.

### Exercise 3 — Counterexample to the Lamport Converse

Two independent processes:

~~~text
A event with Lamport 4
B event with Lamport 9
No message connection in the modeled history.
~~~

1. Can you infer `A → B`?
2. Can you order them via `(Lamport, processId)`?
3. Does that total order prove B observed A?

### Exercise 4 — Vector Comparison

With vectors ordered `[A,B,C]`, classify:

~~~text
V1=[2,1,0], V2=[3,1,0]
V3=[1,4,0], V4=[2,3,0]
V5=[1,1,1], V6=[1,1,1]
V7=[2,2,0], V8=[1,3,0]
~~~

For each pair: `BEFORE`, `AFTER`, `EQUAL`, or `CONCURRENT`? Do not compare counter sums.

### Exercise 5 — Merging Vector Contexts

Before a partition, both replicas held `[4,2]`. During the partition:

~~~text
A: creates [5,2]
B: creates [4,3]
~~~

1. Are the two versions concurrent?
2. What does merging contexts via max yield?
3. If A creates a new version incorporating both, what is the next vector?
4. Why doesn't merging metadata automatically resolve business values?

### Exercise 6 — Contending Version Numbers

Order O900 is at version 17. Clients A and B both read 17:

~~~text
A: status=PAID, expectedVersion=17
B: status=CANCELLED, expectedVersion=17
~~~

1. With atomic CAS at an authority, what outcomes can occur?
2. How should the losing client proceed?
3. If two regions independently issue version 18, what breaks?
4. Does `expectedVersion` replace an idempotency ledger for retries?

### Exercise 7 — ABA

A record transitions through:

~~~text
state=A, version=5
state=B, version=6
state=A, version=7
~~~

1. What mistake can a client checking only `state=A` make?
2. How does adding `expectedVersion=5` help?
3. If deleting and recreating resets the version, what generation metadata is needed?

### Exercise 8 — Siblings and Resolution

A base Customer has `address` and `phone`. A edits `address` and B edits `phone` during a partition.

- Classify the relationship between their version vectors.
- If the domain permits, construct the merged payload.
- Construct the new causal context for the merged version.
- When must fields not be merged independently?

### Exercise 9 — HLC

Node A has HLC `(200,4)` and physical `now=198`; Node B has HLC `(199,2)` and physical `now=199`.

1. A generates a local event—what does its HLC become?
2. A sends a message with the new HLC.
3. B receives the message—compute B's HLC via the receive rule.
4. Why must the logical component increment even when B's wall clock did not advance?

### Exercise 10 — LWW and Clock Skew

Node A's clock is 120 seconds fast; node B's clock is accurate. During a partition, B creates an update after A in real time without knowing about A's update.

1. Why can wall-clock timestamps let A win?
2. Is there a happens-before relation between the two events?
3. What would a vector clock detect if context propagated properly?
4. Which policy should be used if both updates matter?

### Exercise 11 — Snapshot Events vs. Delta Events

A consumer receives in order:

~~~text
E18: FULL_STATE status=SHIPPED, version=18
E17: FULL_STATE status=PAID, version=17
~~~

And in another scenario:

~~~text
E18: DELTA -2 points, version=18
E17: DELTA +5 points, version=17
~~~

1. Can a version guard discard E17 in the `FULL_STATE` case, and under what condition?
2. Why is discarding E17 wrong in the `DELTA` case?
3. How should buffering, replay, and checkpoints handle it?

### Exercise 12 — Delete Resurrection

Replica A holds a tombstone for User v15; offline B still holds User v14.

1. If A physically purges the tombstone before B reconnects, what bug can happen?
2. What factors determine tombstone retention?
3. If B creates a concurrent update alongside the delete, what policy does the application need?

### Exercise 13 — Causal Reads vs. Linearizable Reads

Client A writes `x=1` and receives an ACK. Client B in a separate session begins a read after the ACK.

- Under a linearizable contract, what must B's read return if no other writer intervened?
- Does causal consistency automatically provide that same real-time guarantee across two sessions?
- How do session contexts / read-your-writes help Client A observe its own updates?

### Exercise 14 — Outbox

An Order transitions to `PAID` and must emit an event:

~~~text
DB update succeeded
Publisher crashed before acknowledging event publish
~~~

1. How does an outbox prevent losing the event?
2. Why might consumers still receive duplicates?
3. How are source version and operation ID used?
4. If the broker has multiple partitions, is there a global order across them?

### Exercise 15 — Versions of Different Resources

An API receives:

~~~json
{
  "orderVersion": 25,
  "customerVersion": 40,
  "shipmentVersion": 3
}
~~~

1. Can system-wide mutations be ordered using these three numbers?
2. What metadata is needed to preserve the dependency `OrderPaid → ShipmentCreated`?
3. When can a distributed transaction log provide a different ordering?

### Exercise 16 — Choosing Conflict Resolution for Business Data

Select a policy for each data type:

~~~text
User avatar preference
Collaborative shopping cart
Inventory stock left=1
Unique event seat
Daily view counter
Payment capture
Order status state machine
Search read model
~~~

For each item, specify: invariants, whether LWW is acceptable, whether vectors/siblings or CRDTs are needed, whether authority/CAS is required, and retry/consistency contracts.

### Exercise 17 — Analyzing an Operation History

Given:

~~~text
W1: invoke=0, response=10, write x=1
W2: invoke=5, response=8,  write x=2
R:  invoke=11,response=13, read x=1
~~~

1. Do `W1` and `W2` overlap?
2. Does a valid linearization order exist that yields `read x=1`?
3. If instead `W2` started at `12`, how does the conclusion change?
4. Why is sorting by response time alone insufficient?

### Exercise 18 — Designing a Multi-Region Profile

A system spans 3 regions, each serving offline mobile edits:

~~~text
Profile contains:
  displayName
  shippingAddress
  phone
  marketingPreferences
~~~

Design a strategy:

1. Which units/aggregates can merge independently?
2. How are causal contexts / version vectors used?
3. When two updates both edit `shippingAddress`, how does the UI respond?
4. How are actor IDs and metadata growth bounded?
5. When a replica is offline for 30 days, what do tombstones and repair require?
6. Which operations require a single authority?

## 32. Solution Hints for Selected Calculations

These sample calculations are provided for self-checking methodology and do not substitute for solving all exercises.

### 32.1. Exercise 4: Component-Wise Comparison

~~~text
V1=[2,1,0] vs V2=[3,1,0]  -> BEFORE
V3=[1,4,0] vs V4=[2,3,0]  -> CONCURRENT
V5=[1,1,1] vs V6=[1,1,1]  -> EQUAL
V7=[2,2,0] vs V8=[1,3,0]  -> CONCURRENT
~~~

### 32.2. Exercise 5: Merging Causal Contexts

~~~text
[5,2] concurrent [4,3].
join([5,2],[4,3]) = [5,3].
A creates a new event after observing both -> [6,3].
~~~

Crucially, **the new write must build on the merged context**, never from only a single received sibling.

### 32.3. Exercise 9: HLC

~~~text
A old HLC=(200,4), now=198.
A local event -> (200,5).

B old HLC=(199,2), now=199.
Message HLC=(200,5).
nextP=max(199,199,200)=200.
nextP equals message p only.
B receive -> (200,6).
~~~

The receive event's HLC exceeds the send event's even though B's physical clock is 199.

### 32.4. Exercise 17: Overlapping Writes

Because `W1` and `W2` overlap, `W2` can be linearized before `W1`; a read starting after both and returning `1` is valid under the register model. If `W2` instead starts at `t=12` after `W1` finished at `t=10`, read `R` starting at `t=11` overlaps `W2`; `R` seeing `1` remains valid because `R` can linearize before `W2`. Proving a violation requires a clear real-time precedence forcing a different value.

## 33. Checklist for Version and Sync Design

1. **What scope does the version belong to?** One entity, one shard, one stream, or system-wide?
2. **Who issues versions?** A single authority, a leader, multiple writers, or self-incrementing clients?
3. **Is the version strictly monotonic?** Across failovers, restarts, recreations, and resharding?
4. **Is the CAS condition checked atomically at the data source?**
5. **Must concurrent writes be distinguished?** If so, is a scalar version enough?
6. **Does vector metadata propagate causal context across clients and services?**
7. **Do actor identities include incarnations/epochs?** How many actor components exist?
8. **Is there a safe metadata pruning strategy?**
9. **Can LWW drop an acknowledged intent?** Does the domain tolerate that?
10. **Does the merge policy preserve aggregate invariants?**
11. **Does a CRDT fit the data and operations?** How are bounded constraints enforced?
12. **Are events full-state or deltas?** Can lower-versioned events safely be skipped?
13. **Is the event sequence scoped clearly?** Per entity, partition, or cluster?
14. **Do consumers handle duplicates, gaps, and reordering?**
15. **Do deletes carry tombstones, versions, and contexts?** Is repair retention long enough?
16. **Are clock skew and HLC physical components bounded by policy?**
17. **Does read consistency enforce causal context or read-your-writes?**
18. **Are timeouts treated as `UNKNOWN` until reconciled?**
19. **Are idempotency records committed safely alongside business effects?**
20. **Have you tested network partitions, restarts, concurrent mutations, and read lag?**
21. **Are conflict frequencies, sibling growth, and business invariant violations instrumented?**
22. **Have you read the official DB/SDK contracts for versions, CAS, and replication?**

## Conclusion

In a multi-replica NoSQL system, "newer" is a concept that demands careful definition. **Version numbers**, **logical clocks**, and **happens-before relationships** answer different questions:

- **Per-record versions** detect entity changes, implement CAS, and prevent lost updates **when backed by an authority and atomicity in the right scope**.
- **Lamport clocks** preserve the direction of causal order: `a→b` implies `L(a)<L(b)`, yet `L(a)<L(b)` **does not prove** `a→b`.
- **Vector clocks** use component-wise comparisons to distinguish **ancestors/descendants from concurrent versions**, provided contexts propagate faithfully per protocol.
- **HLCs** combine physical and logical components for near-wall-clock timestamps compatible with causal order, **without replacing vector conflict detection or consensus**.
- **LWW** helps replicas converge yet **can lose an acknowledged concurrent update**; use it only when the domain accepts that tradeoff.
- **CRDTs** achieve convergence for suitable data types, yet do not automatically protect non-negative stock, unique reservations, or payment workflows.
- **Event versions and log offsets are scoped**. Never compare counters across distinct resources or partitions; out-of-order delta events require replay or buffering rather than arbitrary skipping.
- **Tombstones and causal deletions** prevent stale data from resurrecting when offline replicas reconnect.
- **API consistency is a contract separate from timestamp metadata**. Carrying causal context does not make every read linearizable.
- **A timeout after a write can be an unknown outcome**. Pair versions/CAS with idempotency, deduplication ledgers, and reconciliation whenever business side effects exist.

When designing data synchronization, always ask: **"Who issued this version, within what scope is it ordered, did the two changes actually know about each other, and if they are independent, do business invariants require keeping both, merging them, or allowing only one to commit?"**
