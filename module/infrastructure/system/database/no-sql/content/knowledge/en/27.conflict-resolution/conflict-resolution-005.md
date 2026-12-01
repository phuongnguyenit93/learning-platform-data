# Vector Clocks / Version Vectors and Detecting Concurrent Updates

A customer changes their shipping address on their phone while offline. At the same time, a support agent updates the address in another session. When both devices synchronize again, what should the NoSQL database do? If it simply compares write times and keeps the record with the newer timestamp, the system may silently erase one person's valid edit. If it overwrites in server message arrival order, slow networks can replace newer data with older data.

**Vector clocks** and **version vectors** answer a far more important question: *are two versions causally related—meaning one was built upon the other—or were they created independently and therefore potentially conflicting?* This tool is used in distributed systems theory and multi-replica/multi-region storage designs to **detect concurrent updates**. Once detected, the system still chooses a handling policy: retain multiple versions, prompt the user to merge, apply business-rule merging, or use a data type capable of automatic convergence.

This lesson belongs to the **Conflict and Synchronization** chapter of the **NoSQL Databases** module, covering the causality model, vector structure, comparison operations, multi-replica examples, Java algorithms, integration into reads/writes/anti-entropy, metadata limits, and practical scenarios.

**Scope Note:** *Concurrent updates* under a vector do not necessarily mean two operations occurred at the exact same clock instant. It means **no causal relationship can be established between them within the tracked event model**. Vector clocks / version vectors are ordering-detection metadata; they **do not create transactions, resolve conflicts automatically, or enforce arbitrary business invariants**.

## 1. Problem: Two Equally Valid Versions in Two Places

Suppose a profile has an initial state:

~~~json
{
  "customerId": "u42",
  "shippingAddress": "12 Street A",
  "phone": "0900000000"
}
~~~

Replicas **A** and **B** both hold the base version. During a network outage:

- At A, the user updates `shippingAddress` to `"18 Street B"`.
- At B, a support agent updates `phone` to `"0911111111"`.
- Each side accepts the local write; neither side knows about the other's change.

When connectivity recovers:

~~~text
Original version V0:
  address = "12 Street A"
  phone   = "0900000000"

Replica A, version VA:
  address = "18 Street B"
  phone   = "0900000000"

Replica B, version VB:
  address = "12 Street A"
  phone   = "0911111111"
~~~

Keeping VA via *last-write-wins* (LWW) drops the new phone number. Keeping VB drops the new address. Worse, if both edited **the same field**, automatic combination may be invalid. Before deciding how to merge, the system must recognize that **VA and VB are two branches originating from V0**, not one version created after reading the other.

That is the primary job of causal metadata.

## 2. Why Physical Timestamps Are Insufficient

A naive approach attaches wall-clock times:

~~~text
A: address updated at 10:00:05.100
B: phone   updated at 10:00:05.090
~~~

Picking the larger timestamp lets VA "win." Yet physical timestamps do not prove causal order:

- Clocks across two machines can skew, even with NTP enabled.
- A late-arriving request might carry a stale edit.
- Two updates can be logically concurrent even when their timestamps differ.
- LWW picks one copy by rule; it **does not detect or preserve both changes**.
- Increasing timestamps do not guarantee one writer observed the other writer's data.

In systems where the business permits LWW (such as ephemeral display state), it can still be a valid **conflict-resolution policy**. However, when users must be warned about parallel edits, or independent fields must be merged, LWW causes **lost updates**.

Vector clocks focus on **causal ordering** rather than wall-clock time.

## 3. Causal Relationship: Happens-Before

In distributed systems, `a → b` denotes that event `a` **happens-before** event `b` when causal evidence follows from three rules:

1. Two events on the same process/actor are ordered such that the earlier event happens-before the later one.
2. Sending a message happens-before receiving that corresponding message.
3. The relation is transitive: if `a → b` and `b → c`, then `a → c`.

If neither `a → b` nor `b → a` can be proven, we write `a ∥ b`, meaning **concurrent**.

### 3.1. Single-Branch and Two-Branch Example

~~~mermaid
flowchart LR
    V0["V0: base data"] --> A1["A1: edit address"]
    V0 --> B1["B1: edit phone"]
    A1 --> M["M: merge"]
    B1 --> M
    M --> C["C: subsequent update after merge"]
~~~

- `V0 → A1` and `V0 → B1`.
- `A1 ∥ B1` if neither side exchanged observations before editing.
- `A1 → M` and `B1 → M` if the merge genuinely observed both.
- `M → C`, so C's history encompasses both branches.

A record may have been created earlier by wall clock yet not be an ancestor of another record. Vectors are a mechanism to track these relationships.

## 4. What Is a Vector Clock?

A vector clock associates a **logical counter** with each participating actor/process/replica:

\[
V = [v_A,v_B,v_C,\dots]
\]

Example:

~~~text
V0 = [A:1, B:0]
VA = [A:2, B:0]
VB = [A:1, B:1]
~~~

Meaning: the vector summarizes **the causal history observed by a version or event**, where each actor's counter advances when that actor generates an event within the model.

In the standard form:

1. Each actor maintains its own vector, initialized with 0s.
2. When an actor performs a tracked local event, it increments its own component.
3. When receiving a message carrying a vector, it takes the **component-wise maximum** with its current vector.
4. If message receipt or a subsequent update counts as an event, it increments the actor's component per protocol definition.

Vector clocks do not require synchronized real-time clocks across machines. They require **stable actor identities, sound logical counter issuance rules**, and propagating metadata across relevant messages and versions.

### 4.1. Sparse-Map Vectors

Instead of fixed-position arrays, many designs store:

~~~json
{
  "A": 2,
  "B": 0,
  "C": 5
}
~~~

Or omit zero entries:

~~~json
{
  "A": 2,
  "C": 5
}
~~~

Both representations are equivalent if **missing keys are interpreted as counter 0** and the protocol ensures actor IDs are not arbitrarily reused. Thus actor-ID-to-counter maps suit dynamic membership well, though metadata cost scales with actor count.

## 5. Vector Comparison Operations

Given two vectors `X` and `Y`, compare **actor by actor**, treating missing components as 0.

Definition:

\[
X \preceq Y \quad\Longleftrightarrow\quad
\forall i:\ X_i \leq Y_i.
\]

And:

\[
X \prec Y
\quad\Longleftrightarrow\quad
X \preceq Y\ \land\ X\neq Y.
\]

There are four possible outcomes:

| Relation | Condition | Interpretation Under Standard Causal Protocol |
|---|---|---|
| **EQUAL** | `X_i = Y_i` for all actors | Identical causal summary; payloads need not match if protocol has bugs |
| **BEFORE** | `X ≺ Y` | `X` is an ancestor / already encompassed by `Y` |
| **AFTER** | `Y ≺ X` | `X` encompasses `Y` |
| **CONCURRENT** | Some component of `X` exceeds `Y` and another is smaller than `Y` | Two branches with no proven happens-before relation |

Key point: **vector comparison defines a partial order**. Not every pair is ordered as before/after.

### 5.1. Comparison Examples

| X | Y | Result of X vs. Y | Explanation |
|---|---|---|---|
| `[1,0]` | `[2,0]` | BEFORE | Y advanced further on branch A |
| `[1,1]` | `[2,1]` | BEFORE | No component of X exceeds Y |
| `[2,0]` | `[1,1]` | CONCURRENT | X is larger at A, smaller at B |
| `[2,3]` | `[2,3]` | EQUAL | Identical counters |
| `[4,1]` | `[3,2]` | CONCURRENT | Divergent increments |
| `[0,0]` | `[0,2]` | BEFORE | Zero vector precedes |
| `[3,2,1]` | `[3,2,1]` | EQUAL | Matches across all actors |

A very common bug is summing components and picking the larger sum. For example, `[3,0]` and `[1,2]` sum to 3 and 3, yet they are **CONCURRENT**. Even when sums differ, summing never proves ancestry.

## 6. Concurrent Updates Do Not Require Equal Timestamps

Suppose:

~~~text
A updates at 09:00:00; sends no information to B.
B updates at 09:05:00; B still only knows the base copy.
~~~

Even though B writes **5 minutes** after A, B can create a version concurrent with A because B never observed A's branch. Conversely:

~~~text
A updates at 09:00:00.
A sends version to B and B reads/receives it.
B updates at 09:00:02 based on A.
~~~

Here, B's update causally follows A; B's vector must dominate A's vector. A short elapsed gap does not make two operations concurrent if a causal path connects them.

**Vector clocks answer "which events are known/observed?"**—not "who started first by wall clock?" or "which update has higher business value?"

## 7. Complete Example: Two Replicas Partitioned

Starting when A and B both hold base `V0={A:1,B:0}`:

~~~text
T0: A and B have synchronized the base copy:
    value = {"address":"12 Street A","phone":"0900"}
    vector = {A:1, B:0}

T1: A loses connectivity with B.
T2: A edits address:
    VA = {A:2, B:0}

T3: B edits phone based on V0:
    VB = {A:1, B:1}

T4: Connectivity recovers.
    A and B exchange VA/VB.
~~~

Comparison:

~~~text
A component: VA[A]=2 > VB[A]=1
B component: VA[B]=0 < VB[B]=1

=> VA ∥ VB: concurrent
~~~

The system can retain both **siblings** and require merging. If the business allows merging the two independent fields, produce:

~~~json
{
  "address": "18 Street B",
  "phone": "0911"
}
~~~

The causal context acknowledging both branches is formed by component-wise max:

\[
\operatorname{join}(V_A,V_B)
=
[\max(2,1),\max(0,1)]
=
[A:2,B:1].
\]

If A emits a new write for the **merged value** under a single-actor versioning protocol, A increments its counter:

\[
V_{\mathrm{merged}}=[A:3,B:1].
\]

The new vector **dominates both VA and VB**. When B receives the merged copy, it knows both old branches are covered and no longer needs to keep old siblings unless auditing requires it.

### 7.1. Warning: Merging Metadata Is Not Merging Content

Taking `max(VA,VB)` and arbitrarily keeping VA's payload does not resolve the conflict. If the new version claims to encompass VB while dropping VB's phone change, you have **dropped data either intentionally or by bug**.

Before producing a version dominating both, apply a **value rule**: accept one and log the discard, merge fields, surface the conflict to the user, or apply a semantically valid CRDT.

## 8. Three Replicas: Vectors Evolving via Message Passing

Example vector ordered `[A,B,C]`:

~~~text
A creates event a1: [1,0,0]
A sends a1 to B.
B receives a1:      [1,0,0]
B creates b1:       [1,1,0]
C has seen nothing yet, creates c1:
                  [0,0,1]
B sends b1 to A.
A receives b1:      [1,1,0]
A creates a2:       [2,1,0]
C is still isolated.
~~~

Relationships:

- `a1 → b1 → a2`.
- `c1 ∥ a1`, `c1 ∥ b1`, and `c1 ∥ a2` while C has not exchanged messages.
- If C receives `a2` and then creates `c2`, C's context merges to `[2,1,1]` and increments C to `[2,1,2]`; `c2` causally follows both `a2` and `c1`.

Graph representation:

~~~mermaid
flowchart LR
    A1["A: a1 [1,0,0]"] --> B1["B: b1 [1,1,0]"]
    B1 --> A2["A: a2 [2,1,0]"]
    C1["C: c1 [0,0,1]"] --> C2["C: c2 [2,1,2]"]
    A2 --> C2
~~~

In the diagram, arrows denote causal edges. No path connects `c1` and `a2` before C receives `a2`.

## 9. Where Can Vector Clocks Detect Concurrent Updates?

Common scenarios:

- Two replicas accept writes during a network partition and later resync.
- Offline-first apps save edits across devices and must detect forks.
- Multiple writers update a document/key without a linearizing coordinator.
- Anti-entropy exchanges records from peers and must distinguish stale, newer, and parallel versions.
- Reads must return multiple siblings for client-side reconciliation.
- Multi-source document sync where **conflicts** must be surfaced rather than silently overwritten.

Vector clocks are not suitable for every case:

- If the system has **a single sequential writer**, a scalar version number can suffice for ordering a record.
- If the workload consists solely of append-only immutable events with unique IDs, per-event vectors for "concurrent edits to the same document" may be unnecessary.
- If serializable/linearizable transactions are required to deduct quotas, detecting concurrency post-write **cannot repair a violated invariant**.
- If a CRDT supports semantically valid merging, causal metadata may live inside the protocol without exposing traditional vector clocks to the application.

## 10. Vector Clocks vs. Lamport Clocks

A **Lamport scalar clock** stores a single integer updated on events and message receipts. It preserves one direction:

\[
a\to b\ \Longrightarrow\ L(a)<L(b).
\]

The converse **does not hold in general**: `L(a)<L(b)` does not imply `a` happens-before `b`. Two concurrent events can carry different Lamport numbers.

A well-behaved vector clock satisfying protocol prerequisites enables:

\[
a\to b\ \Longleftrightarrow\ V(a)\prec V(b).
\]

This equivalence assumes vectors are updated and propagated faithfully across the actor/event model. It breaks if metadata is dropped, actor IDs are reused, or clients omit causal context.

| Property | Lamport Scalar | Vector Clock |
|---|---|---|
| Metadata | One counter plus optional actor ID tie-breaker | Counter per actor |
| Detects whether `a` precedes `b` | Necessary condition only | Compares causal ancestry |
| Detects concurrency | Cannot accurately from scalar alone | Detects when vectors are incomparable |
| Size | Small | Grows with tracked actors |
| Typical use | Logical ordering / tie-breaking | Causal tracking / concurrent versions |

Never use a larger Lamport number to claim a writer read every update with a smaller number.

## 11. Version Vectors Differ from Vector Clocks in Focus

The two terms are closely related and sometimes used interchangeably in product docs; inspect the exact protocol:

- **Vector clocks** typically model logical clocks of **events/processes** for inferring happens-before.
- **Version vectors** typically track the history/versions of **a replicated object or dataset**, allowing version comparison (ancestor, descendant, concurrent) during sync.
- **Dotted version vectors**, **version vectors with exceptions**, and other variants isolate individual updates or compact/represent causal contexts in specific protocols.

Example version vector attached to a record:

~~~json
{
  "key": "profile:u42",
  "value": {"phone": "0911111111"},
  "version": {"A": 1, "B": 1}
}
~~~

Not every system using version vectors stores this exact JSON. A record might keep a shared **context** with a separate **dot** per sibling, or keep metadata internal without exposing it on the API.

### 11.1. Never Infer Guarantees from Terminology Alone

When a database mentions "version vectors" or "vector clocks," check:

- Do actor IDs map to nodes, replicas, clients, or vnodes?
- Are versions minted at write receipt or at commit?
- How is context carried in read responses and write requests?
- Do two concurrent writes produce siblings or trigger an LWW policy?
- Does merging siblings produce a proper causal descendant?
- How can clocks/vectors be compacted or pruned?
- Does conflict resolution run in the engine, the application, or the user interface?

A data structure's name is a clue; it **does not replace a consistency contract**.

## 12. Vectors Define a Partial Order, Not a Total Order

Consider two versions:

~~~text
X = {A:4, B:1}
Y = {A:3, B:2}
~~~

We have `X[A]>Y[A]` and `X[B]<Y[B]`. If an API must display **one** "latest" copy, vectors cannot choose between X and Y on their own. The system must:

1. Return both X and Y.
2. Apply a domain merge.
3. Apply a deterministic policy (e.g., LWW) accepting loss of the discarded branch.
4. Ask the user to choose.
5. Use transactions/coordination to prevent two branches from forming in the first place if invariants require it.

**Conflict detection and conflict resolution are two separate problems.** Keep that distinction central throughout this lesson.

## 13. Algorithm for Comparing Two Vectors

To compare X against Y, iterate over the **union of actor IDs**, treating absent entries as 0:

~~~text
function compare(X, Y):
    xGreater = false
    yGreater = false

    for actor in union(keys(X), keys(Y)):
        x = X.getOrDefault(actor, 0)
        y = Y.getOrDefault(actor, 0)

        if x > y: xGreater = true
        if x < y: yGreater = true

        if xGreater and yGreater:
            return CONCURRENT

    if not xGreater and not yGreater:
        return EQUAL
    if xGreater:
        return AFTER
    return BEFORE
~~~

If each vector exceeds the other in at least one component, they are **CONCURRENT**, regardless of counter sums or wall-clock timestamps. Using sparse maps with up to `m` actor IDs, comparison runs in `O(m)` time; building a temporary union key set uses `O(m)` memory. You never need to sort vectors into a total order to determine causality.

## 14. Java 17: Implementing an Immutable `VersionVector`

Below is a Java 17 example demonstrating core operations—**not a complete replication protocol**:

~~~java
import java.util.HashMap;
import java.util.HashSet;
import java.util.Map;
import java.util.Set;

public record VersionVector(Map<String, Long> counters) {
    public enum Relation {
        BEFORE, AFTER, EQUAL, CONCURRENT
    }

    public VersionVector {
        if (counters == null) {
            throw new IllegalArgumentException("counters");
        }
        for (var entry : counters.entrySet()) {
            if (entry.getKey() == null
                    || entry.getKey().isBlank()
                    || entry.getValue() == null
                    || entry.getValue() < 0) {
                throw new IllegalArgumentException(
                    "Invalid vector entry"
                );
            }
        }
        counters = Map.copyOf(counters);
    }

    public static VersionVector empty() {
        return new VersionVector(Map.of());
    }

    private long count(String actor) {
        return counters.getOrDefault(actor, 0L);
    }

    public VersionVector increment(String actor) {
        if (actor == null || actor.isBlank()) {
            throw new IllegalArgumentException("actor");
        }
        Map<String, Long> next = new HashMap<>(counters);
        next.put(actor, Math.addExact(count(actor), 1L));
        return new VersionVector(next);
    }

    public VersionVector join(VersionVector other) {
        Map<String, Long> result = new HashMap<>(counters);
        for (var entry : other.counters.entrySet()) {
            result.merge(entry.getKey(), entry.getValue(), Math::max);
        }
        return new VersionVector(result);
    }

    public Relation compareTo(VersionVector other) {
        Set<String> actors = new HashSet<>(counters.keySet());
        actors.addAll(other.counters.keySet());

        boolean greater = false;
        boolean less = false;

        for (String actor : actors) {
            long a = count(actor);
            long b = other.count(actor);

            if (a > b) greater = true;
            if (a < b) less = true;
            if (greater && less) return Relation.CONCURRENT;
        }

        if (!greater && !less) return Relation.EQUAL;
        return greater ? Relation.AFTER : Relation.BEFORE;
    }
}
~~~

Component-wise max join satisfies the laws of a join-semilattice:

\[
X\sqcup Y=Y\sqcup X,\qquad
(X\sqcup Y)\sqcup Z=X\sqcup(Y\sqcup Z),\qquad
X\sqcup X=X.
\]

That means **commutativity, associativity, and idempotency** for *causal context*. However, **do not infer that payloads automatically merge cleanly**. Data updates still require an explicit content-merging or selection policy.

### 14.1. Calling the Operations

~~~java
import java.util.Map;

public class VectorDemo {
    public static void main(String[] args) {
        VersionVector base =
            new VersionVector(Map.of("A", 1L));

        VersionVector a = base.increment("A");
        VersionVector b = base.increment("B");

        System.out.println(a.counters()); // {A=2}
        System.out.println(b.counters()); // {A=1, B=1}
        System.out.println(a.compareTo(b)); // CONCURRENT

        VersionVector context = a.join(b);  // {A=2, B=1}
        VersionVector resolved = context.increment("A");
        // {A=3, B=1}

        System.out.println(resolved.compareTo(a)); // AFTER
        System.out.println(resolved.compareTo(b)); // AFTER
    }
}
~~~

Precondition of this example: actor A issues sequence numbers serially per protocol so no two distinct writes both receive counter 3. This Java snippet implements only map operations and **does not** synchronize actor counters across threads or processes.

## 15. Two Writers Sharing an Actor Must Never Mint Duplicate Counters

Counterexample:

~~~text
Node A has vector {A:5}.
Writer X reads and creates {A:6} with payload "X".
Writer Y also reads and creates {A:6} with payload "Y".
No atomic assignment or serialization.
~~~

Two distinct payloads carry identical vectors; comparison yields **EQUAL** despite two independent write events. That is a **version-issuance protocol bug**, not a bug in `compare`.

To prevent this:

- Give each actor a serialized/atomic counter allocator within its scope.
- Use CAS/transactions when minting versions on the same key.
- Use an event dot carrying a unique update identifier per protocol.
- Include an epoch/incarnation in actor IDs to prevent reuse after restarts.
- Never allow untrusted clients to submit arbitrary counters that the server accepts blindly.

A vector is meaningful only when **every event under an actor is uniquely identified and causal order is maintained**.

## 16. Read–Modify–Write Should Carry Causal Context

Conceptual protocol:

~~~text
GET /profiles/u42
Response:
  value: {...}
  context: {A:4, B:2}

Client edits and sends:
PUT /profiles/u42
Body:
  desiredValue: {...}
  observedContext: {A:4, B:2}
  mutationId: "mut-1001"

Server:
  Validate authorization, mutationId, context.
  Assign a unique new version/dot.
  Compare against currently stored siblings.
  Preserve concurrent versions not seen by client.
  Return new context or conflict for resolution.
~~~

If the client **omits context**, the server cannot tell which updates the client observed. Some systems issue opaque server-side version tokens; others use `ETag`/`If-Match` with CAS.

**Never let clients increment vectors themselves and trust them blindly.** A forged high counter can falsely claim a client saw every branch, causing the engine to drop unmerged branches. Causal context must be bound to the right tenant/key and validated/controlled by the protocol.

## 17. Concurrent Does Not Always Mean Payload Conflict

Two concurrent updates:

~~~text
A edits profile.displayName.
B edits profile.notificationLanguage.
~~~

If the two fields are independent, they can merge into one document. However:

~~~text
A sets preferredContact = EMAIL.
B sets preferredContact = SMS.
~~~

Modifying the same field differently requires an explicit policy.

With hard invariants:

~~~text
A decrements availableStock by 1.
B decrements availableStock by 1.
~~~

Merely knowing A and B are concurrent **does not prevent** two decrements from exceeding quota. Vectors detect forks after the fact; business invariants require conditional writes, escrow, or appropriate coordination.

| Relation | Edit Pattern | Handling |
|---|---|---|
| BEFORE/AFTER | Valid descendant | Ancestor can be discarded when protocol guarantees safety |
| CONCURRENT | Two independent fields | Field-wise merge if permitted by domain |
| CONCURRENT | Same field, two values | Conflict policy / UX |
| CONCURRENT | Two hard-quota decrements | Invariant-enforcing protocol |
| EQUAL | Differing payloads | Investigate version collision or corruption |

## 18. Siblings: Retaining Incomparable Versions

Some multi-writer designs store multiple **siblings** instead of silently overwriting:

~~~json
{
  "key": "profile:u42",
  "siblings": [
    {
      "value": {"address": "18 Street B", "phone": "0900"},
      "context": {"A": 2}
    },
    {
      "value": {"address": "12 Street A", "phone": "0911"},
      "context": {"A": 1, "B": 1}
    }
  ]
}
~~~

Upon receiving version `N`:

- If `old BEFORE N`: `N` encompasses `old`, so `old` can be replaced if payload semantics permit.
- If `N BEFORE old`: `N` is stale; do not overwrite `old`.
- If `CONCURRENT`: retain multiple siblings or run a merge policy.
- If `EQUAL`: deduplicate and verify payload fingerprint.

When a client **reads all siblings** and submits a merged write, the new version encompasses both causal contexts. The engine can then prune the old siblings once the merge commits.

If writers continually update offline, **sibling explosion** increases storage, bandwidth, CPU, and UX complexity. Enforce safe limits per policy, monitor sibling counts, and run resolution workflows—never drop unmerged branches randomly.

## 19. Anti-Entropy Between Two Replicas

Example:

~~~text
Replica A: VA={A:5,B:2}
Replica B: VB={A:4,B:3}

A is greater at A, B is greater at B.
=> CONCURRENT.
~~~

During anti-entropy, the system can exchange both siblings and merge. Never declare `VA` "newer" simply because component A is larger.

Conversely:

~~~text
Replica A: {A:5,B:3}
Replica B: {A:4,B:3}
~~~

`A` dominates `B`. `B` can update to the descendant if payload/version checks pass and no other branch needs preservation.

A version vector on **one key** does not prove all keys in the cluster have converged. Stream offsets, per-partition anti-entropy progress, and sibling contexts carry distinct semantics.

## 20. Stale Updates and Mutations Based on Old Copies

Suppose:

~~~text
Server current:
  S={A:5,B:4}

Offline client sends stale snapshot:
  Old={A:3,B:2}
~~~

`Old` is an ancestor and normally must not overwrite `S`. However, if the client sends a **new mutation derived from `Old`**, distinguish:

- An old snapshot being replayed → ignore per protocol.
- A full-document replacement derived from `Old` → can conflict with `S`.
- An idempotent operation such as add-tag or append-event → process by operation ID or merge.
- A write stamped with a fresh server vector while its payload remains stale → can cause a **lost update** if context is ignored.

Issuing a higher vector **does not make a stale payload right**. The server may mark a version as dominating another only after actually reconciling or resolving that branch per contract.

## 21. CAS, ETags, and Version Vectors Do Not Replace One Another

**Compare-and-set (CAS)** asks: "Write only if the current value/version still matches what I read." With an authoritative source, this atomic check stops two writers from silently overwriting stale state.

**Version vectors** ask: "Do two versions share an observed history, or did they fork across different actors?" They are useful when replicas may temporarily accept independent writes.

| Tool | Question Answered | Does Not Solve on Its Own |
|---|---|---|
| Integer version + CAS | Is the current version still what the client read? | Fork histories across independent writers |
| ETag / `If-Match` | Is the client updating the exact representation? | Merging two concurrent values |
| Vector clock / version vector | Ancestor, descendant, or concurrent? | Domain merges and invariants |
| Transactions / consensus | Must operations share a valid commit order? | External side effects outside the DB |
| CRDT | Is there a semantically sound convergent merge? | Arbitrary hard invariants |
| LWW | Which copy wins under a timestamp/order rule? | Preserving both edits |
| Idempotency ledger | Has this business intent already applied? | Causal ordering of all events |

CAS and version vectors **can work together**. For instance, a server uses CAS to atomically update **a new sibling set and metadata**, while vectors decide which siblings have become ancestors.

## 22. Updating the Sibling Set Must Be Atomic

A common bug:

~~~text
Writer X reads siblings = [V0].
Writer Y reads siblings = [V0].

X creates VX, writes siblings = [VX].
Y creates VY, writes siblings = [VY].

VX is lost even though Y never read VX.
~~~

Attaching a vector to each version is **insufficient** if replacing the sibling set uses an unprotected read–then–write.

Conceptual pattern:

~~~text
loop with bounded retries:
    current = load(key)  // revision + sibling set
    proposed = classifyAndMerge(current, incomingVersion)
    ok = conditionalReplace(
        key,
        expectedRevision = current.revision,
        next = proposed
    )
    if ok: break
    else: refetch and retry/reconcile
~~~

The revision-conditioned replacement must be atomic within the database. If a multi-leader system allows writes in disconnected locations, a **replication protocol** is also needed so both updates persist until compared/merged; local CAS on one leader cannot prevent cross-region forks.

## 23. Deleting Data Must Also Be a Causal Event

If A deletes a record while B holds a stale offline copy, B can "resurrect" the record upon syncing if deletion is represented merely by **the absence of a row**.

A versioned tombstone:

~~~json
{
  "key": "profile:u42",
  "deleted": true,
  "context": {"A": 7, "B": 3},
  "deletedAt": "2026-11-14T10:00:00Z"
}
~~~

During sync:

- Tombstone dominates the stale copy → deletion wins per protocol.
- Tombstone concurrent with an update → apply **delete-wins, update-wins, siblings, or manual merge** per domain.
- Late-arriving stale snapshot → must not resurrect the record outside contract.

Tombstones cannot be purged arbitrarily while long-offline peers can still replay stale versions. Retention/garbage collection requires causal stability, membership/epochs, or bounded time windows accepted by the contract.

**TTL is not an automatic conflict-resolution mechanism.** A record expiring via TTL on one replica does not prove all actors observed the deletion.

## 24. Actor IDs: Replica, Vnode, or Client?

An actor can represent:

| Granularity | Advantage | Problem |
|---|---|---|
| Stable replica | Compact vectors with few replicas | Must serialize updates from many clients |
| Vnode | Ties logical owner to replication | Resharding/rebalancing and incarnations |
| Service instance | Easy per-instance IDs | Churn/restarts lengthen context |
| Offline device | Tracks independent writers | Thousands of devices → huge vectors |
| Single per-document writer authority | Simple sequential versioning | Can become a coordination bottleneck |
| Client session | Useful for causal sessions | Must handle new/expired sessions |

No single actor mapping fits every system. Identify **the entity whose counters will never collide within the sync scope**. If an actor loses state and restarts with its old ID and counter reset to 1, **version collisions** occur; mitigate with durable persisted counters or new incarnation/epoch IDs.

## 25. Basic Vectors Carry `O(number of actors)` Metadata Cost

If a key is edited via three replicas, vectors stay compact. If every offline device acts as an independent actor and 50,000 devices have edited a key, a basic vector grows to tens of thousands of entries.

Consequences:

- Read/write payloads carry heavy metadata.
- Comparisons and joins iterate over more actor entries.
- Item sizes, network traffic, and replication logs grow.
- Storing multiple siblings multiplies the cost.
- Actor churn leaves stale context entries hard to clean up.
- Risk of hitting database item/request size limits.
- Anti-entropy and cursor tokens bloat with metadata.

**Never arbitrarily drop actors with small counters** to save memory: truncating a vector can flip `BEFORE`/`AFTER`/`CONCURRENT` outcomes. Garbage collection must follow a protocol proving the relevant branches are stable or explicitly accepting documented tradeoffs.

## 26. Dotted Version Vectors: Separating "Seen History" from "New Event"

A **dotted version vector (DVV)** or similar variant describes an update using:

- **Causal context:** events already observed by the writer.
- **Dot:** identity of the new event, typically `(actor, counter)`.

Illustrative representation:

~~~json
{
  "context": {"A": 2, "B": 1},
  "dot": {"actor": "A", "counter": 3},
  "value": {"displayName": "Linh"}
}
~~~

The dot represents the **new event** sitting atop the observed context. DVV protocols define complete dot/context dominance rules and cannot be substituted by comparing only `context` fields like plain vector clocks.

### 26.1. Why Can a Single Replica Counter Create Ambiguity?

Suppose two clients both read base context `{A:2}` and both write to server A:

~~~text
Client X saw {A:2}, sends value X.
Server issues dot (A,3).

Client Y also saw only {A:2}, sends value Y.
Server issues dot (A,4).
~~~

In **server processing order**, Y arrived after X. Yet in the **causal context of the values submitted**, Y **had neither seen nor resolved** X. Simply comparing version vectors `{A:4}` vs. `{A:3}` and overwriting would wrongly treat X as an ancestor of Y.

Dotted metadata variants distinguish them: dot `(A,4)` was created against **context `{A:2}`**, not a context already containing `(A,3)`. Thus X and Y can be preserved as siblings when required by the domain.

This is a primary motivation for DVV in systems accepting concurrent client updates through the same replica. Never improvise DVV by adding a JSON `dot` field and running standard vector comparison; implement the **exact dot/context dominance rules** of the chosen protocol.

## 27. Version Vectors with Exceptions and "Gappy" Vectors

Some causal streams cannot assume "seeing counter 10 implies seeing 1–9" when message delivery has gaps. Example:

~~~text
Observed events from actor A:
  A1, A2, A4, A5

Not yet observed:
  A3
~~~

A high-water mark `A:5` **does not prove all of A1–A5 were seen** unless the protocol guarantees prefix-closed delivery/commit. A **version vector with exceptions** or gap-aware log explicitly represents missing entries.

In a standard vector clock, actor counters reflect continuous causally transmitted histories—never take the highest sequence from a gappy stream as a complete causal summary. When events arrive out of order, buffer/replay them or track gaps explicitly.

Always ask **what the counter actually defines**: count of contiguous known events, or merely the highest ID seen so far? Only the former supports prefix inference per protocol.

## 28. Causal Stability and Garbage Collection

An event is **causally stable** in certain models when sufficient evidence guarantees all relevant participants have advanced to a point where no concurrent events affecting it can still arrive, given the system's membership and delivery assumptions.

This property helps:

- Prune causal metadata or tombstones more safely.
- Summarize stabilized history.
- Clean up siblings already covered by every required participant.
- Shrink anti-entropy state.

However, stability depends on **who counts as a participant**. With mobile devices offline for months, declaring every actor caught up may be infeasible without membership, expiry, or epoch policies.

Never confuse "current replication lag is 0" with system-wide causal stability, especially when offline clients or un-replayed event queues exist.

## 29. Concurrency Detection and Resolution Pipeline

A multi-step workflow:

~~~mermaid
flowchart TD
    A["Receive update + observed context"] --> B["Validate auth, key, mutation ID"]
    B --> C["Load current version set"]
    C --> D["Compare causal versions/dots"]
    D --> E{"Relation?"}
    E -->|Ancestor| F["Discard stale / accept descendant"]
    E -->|Concurrent| G["Keep siblings or domain merge"]
    E -->|Equal| H["Deduplicate / verify payload"]
    G --> I["Create merged event if truly resolved"]
    F --> J["Atomic commit / replication"]
    H --> J
    I --> J
    J --> K["Return new context + outcome"]
~~~

Key boundaries:

1. **Validate:** a client must never write into another tenant or forge a causal context.
2. **Observe:** load all siblings/versions needed for comparison.
3. **Assign:** mint a unique new dot/version.
4. **Decide:** use causal ordering; never pick a blind winner.
5. **Commit:** update data and metadata atomically within the required scope.
6. **Replicate:** propagate branches or merged descendants alongside metadata.
7. **Reconcile:** handle reconnecting peers, duplicates, and out-of-order arrivals.
8. **Audit:** retain history when the business requires tracing lost or merged edits.

## 30. Merge Policies by Data Semantics

Options to consider:

| Data Type | Example Conflict | Policies to Consider |
|---|---|---|
| Profile, two independent fields | A edits name, B edits language | Field-wise merge |
| Profile, same field | A sets name X, B sets name Y | UI/manual resolution or deterministic priority |
| Add-only set | A adds tag X, B adds tag Y | Union / suitable set CRDT |
| Remove/add set | A removes X, B adds X | Define add-wins vs. remove-wins |
| View counter | A +5, B +7 | Counter CRDT per protocol, event dedup if needed |
| Shopping cart | A adds item, B removes item | OR-set / dot semantics, business merge rules |
| Text document | Both edit same paragraph | OT/CRDT or merge tool |
| Order status | A `CANCELLED`, B `PAID` | State machine / reconciliation, never free-merge |
| Inventory quota | A reserves 1, B reserves 1 | Escrow / quorum / transaction protecting capacity |
| Permission revoked | A revokes, B edits profile | May need to prioritize security / fail closed |

**Being able to detect concurrency does not mean automatic merging is safe.** The business domain determines which conflicts need user intervention and which must be prevented before commit.

## 31. CRDTs and Version Vectors Are Related but Distinct

CRDTs (*Conflict-free Replicated Data Types*) design operations or state so replicas converge under suitable conditions. Some CRDTs use **dots, causal contexts, or version vectors** to track additions, removals, or updates.

Key differences remain:

- Version vectors capture **causality**, not the merged value itself.
- CRDTs define **state/operation merge rules** for specific structures.
- A counter CRDT can converge without requiring the application to manage siblings manually.
- CRDTs do not enforce arbitrary multi-object invariants, such as preventing overselling a single unique ticket.
- An LWW register is a timestamp/order choice; it converges yet still drops meaningful concurrent updates.

Choose a CRDT when **business semantics accept its defined merge**, not merely because you want "multi-region always-writable."

## 32. Causal Consistency Differs from Linearizability

**Causal consistency** requires processes to observe causally related operations in a compatible order, while **not enforcing a single global order** across concurrent events.

**Linearizability** requires operations to appear to take effect at a single point between invocation and response, honoring real-time order across non-overlapping operations.

Example:

~~~text
A writes x=1 and receives ACK.
Afterward, B starts GET x via another path.
~~~

If B does not causally depend on A through session/message context, a causally consistent system may return a version before A's write, whereas a linearizable `GET` on the same object cannot return pre-write state once a write has completed and no newer write occurred.

Vector clocks aid in enforcing or reasoning about causal order, yet **do not automatically make reads linearizable**. Stronger consistency requires an appropriate protocol (leader/quorum/consensus/transactions) within a defined scope.

## 33. Version Vectors Do Not Guarantee Durability or Exactly-Once

A system can attach vectors to every update and detect concurrency accurately, yet still:

- Lose acknowledged data due to un-replicated durable writes.
- Emit duplicate or dropped messages when outbox writes are not atomic.
- Apply the same payment charge twice due to retries with fresh IDs.
- Let two concurrent reservations exceed quota.
- Serve stale search projections.
- Restore a backup that misaligns data and version metadata.
- Write two differing payloads under the same vector ID due to actor counter collisions.

Keep these concerns separate:

| Property | Core Mechanism |
|---|---|
| Causal ordering | Vector clocks / version vectors |
| Conflict handling | Domain merges, siblings, CRDTs, or explicit policies |
| Uniqueness / idempotency | Stable business IDs, unique constraints, result ledgers |
| Atomicity | Appropriate transactions / CAS |
| Durability | Journals, replication, ACK contracts, backups |
| Strong consistency | Scoped read/write/consensus protocols |
| Event delivery | Outbox/Inbox, retries, and reconciliation |

Adding a vector field does not replace any of these layers.

## 34. Dynamo, DynamoDB, and Vector Clocks: Separate History from Product

In distributed systems history, the **Dynamo** paper is renowned for describing multiple versions and causal metadata to detect conflicts when replicas accept concurrent writes, letting applications reconcile conflicts. Dynamo-inspired systems adopted vector clocks, siblings, read repair, and anti-entropy.

**Do not equate the Dynamo research paper with every mode of Amazon DynamoDB today.** DynamoDB provides conditional writes, transactions, consistency modes, and configurable multi-region replication options; never claim a `GetItem` call automatically returns vector-clock siblings like the theoretical model.

When using any managed NoSQL service, verify the contract of **your exact version and mode**:

1. Under which scenarios can multi-region writes conflict?
2. Does the engine use last-writer-wins or another conflict-resolution mechanism?
3. Are causal tokens or version vectors exposed to the application?
4. Are conditional writes regional or global as required?
5. What can a late-arriving replica event overwrite?
6. Must the application implement its own business version/merge protocol?

You can store a causal context inside an item yourself, yet doing so **does not make the database enforce vector-based concurrency control**. Specifically, if two writers modify an item in separate regions without shared atomicity, an embedded JSON version map can still be overwritten.

## 35. Riak and Sibling-Retaining Systems: Design Lessons

Systems such as **Riak** in historical versions/configurations used vector-clock metadata and later **dotted version vector** variants to capture causal history and concurrent updates.

The valuable design loop to learn is:

~~~text
Read key, obtain value(s) + causal context.
Client computes update from observed data.
Write carrying context.
System distinguishes descendants from concurrent versions.
If concurrent, retain siblings or apply resolver.
After merge, return causal context of the new version.
~~~

If a client ignores siblings, picks one, and writes it back as a "resolved" copy, it can wipe out unseen branches. If a server-side LWW resolver is enabled, siblings may never reach the application for resolution.

Never take an old Riak API example and copy it verbatim onto a modern version of another engine; field names, context tokens, and cleanup semantics must come from product documentation.

## 36. CouchDB Revision Trees Differ from Simplified Vector Clocks

**CouchDB** uses document revisions and replication/conflict tracking; a document can accumulate revision branches during distributed updates. However, a `_rev` identifier is **not** an `actor→counter` vector clock map.

Conceptual example:

~~~json
{
  "_id": "profile:u42",
  "_rev": "3-someRevisionHash",
  "name": "Linh"
}
~~~

A revision token identifies a specific version and supports optimistic updates per API, yet seeing a larger generation prefix does not prove that revision **encompasses another branch** during replication conflicts. Evaluating ancestry requires consulting the engine's revision lineage and conflict contract.

Shared principle with vector-based designs: distinguish **a linear history** from **concurrent branches**, and resolve conflicts safely. Difference: representation, comparison, old-revision compaction, and conflict exposure are engine-specific.

## 37. Cassandra/ScyllaDB: Timestamp Reconciliation Is Not Vector Comparison

In Cassandra-family models, cell conflict resolution typically relies on write timestamps and engine reconciliation rules alongside consistency levels, replication, and repair. It does not promise that every CQL row carries a version vector compared by the application to catch every concurrent business write.

Example:

~~~text
Client A: set profile.phone = "0900" with timestamp TA
Client B: set profile.phone = "0911" with timestamp TB

Replication may pick one value per reconciliation rule.
The application does not necessarily receive both versions.
~~~

If you must detect that "two devices edited the same field without seeing each other," you may need application revisions/causal tokens, conditional updates within engine limits, or a different data model. **LWT/CAS** prevents one class of lost updates by serializing preconditions within scope, without turning regular writes into causal vector versions.

Which approach you pick depends on requirements: prioritize write availability with a resolver, or prioritize zero lost updates per key with coordination.

## 38. MongoDB: Version Fields and Conditional Updates Are a Different Tool

A MongoDB document can store an integer version:

~~~javascript
{
  _id: "profile:u42",
  version: 7,
  displayName: "Linh"
}
~~~

If a client reads version 7, allow writing only while version remains 7:

~~~javascript
db.profiles.updateOne(
  { _id: "profile:u42", version: 7 },
  {
    $set: { displayName: "Linh Nguyễn" },
    $inc: { version: 1 }
  }
);
~~~

If `matchedCount=0`, the caller must reload and decide whether to retry or merge—never force version 8 over stale state.

This is **single-document optimistic concurrency control via CAS**, not a native vector clock. When multiple writers exist and the app wants to retain concurrent offline branches, an authoritative integer version **forces conflict detection at commit time** rather than storing siblings for later merging.

If you embed a vector inside a MongoDB document yourself, use conditional writes or transactions when updating the vector alongside the payload/sibling set. Doing `findOne → compare vectors → replaceOne` without a guard risks losing a concurrent update.

## 39. Redis: Atomic Operations and Vector Metadata Are Separate Things

Redis provides atomic operations within a server or hash-slot scope, yet does not automatically track version vectors across multi-replica writes.

Example application storing JSON causal context:

~~~json
{
  "value": {"displayName": "Linh"},
  "vector": {"A": 2, "B": 1}
}
~~~

If a worker reads the JSON, modifies it, and `SET`s it back in a separate step, two workers can still cause a lost update despite the scientific-looking `vector` field. You need an atomic CAS/Lua script/transaction pattern respecting key/slot scope, or an authoritative source outside Redis.

In Redis Cluster, if siblings/context span keys in different hash slots, a multi-key Lua script is not atomic across slots under the cluster model. Redis replication and failover also carry specific durability/consistency limits; vector tracking cannot recover writes lost on a failed primary before replication.

## 40. Summary Across NoSQL Engines

| Design | Common Mechanism | Built-In Vector Siblings? |
|---|---|---|
| Dynamo (historical research architecture) | Causal metadata / vector clocks, reconcile concurrent versions | Core architectural idea |
| Some historical Riak deployments | Vector / dotted version metadata and siblings | Depends on version/config |
| CouchDB | Revision trees, document conflicts | Do not treat `_rev` as a vector map |
| MongoDB | Per-document atomic updates, CAS, transactions | No built-in vector sibling API |
| DynamoDB | Conditional writes, transactions, replication modes | Not identical to Dynamo paper protocol |
| Cassandra/ScyllaDB | Timestamp reconciliation, CL, scoped LWT | No built-in version-vector sibling contract |
| Redis | Scoped atomic commands/scripts and replication | No built-in causal-version tracking |

This table is a **conceptual orientation**, not a comprehensive feature matrix for every current release. Never choose an engine solely because it "has vector clocks" if your problem actually requires transactions, durability, indexing, or quota enforcement.

## 41. Granularity: Attach Vectors to Objects or Fields?

Attaching a vector to **the whole profile document** causes two versions editing independent fields to be flagged as concurrent siblings. That preserves information safely, yet generates conflicts even when merging is trivial.

Attaching vectors **per field** keeps phone and address edits out of each other's conflict domain, yet inflates metadata and risks bypassing **cross-field invariants** if fields merge independently.

| Causal Version Scope | Benefit | Risk |
|---|---|---|
| Whole document | Simple single version per object | Flags concurrent edits on disjoint fields |
| Per field | Fine-grained merging | Large metadata and difficult cross-field rules |
| Per business aggregate | Aligns with invariant boundaries | Oversized aggregates become hot keys |
| Per operation/event | Captures intent cleanly | Requires reducers/state machines and causal ordering |
| Per replica stream | Convenient for anti-entropy | Insufficient to relate two versions of one key |

Choose conflict boundaries by semantics. A `shippingAddress` may include street, postal code, and country; merging individual subfields arbitrarily can construct a nonexistent address. Treating the address as a small sub-aggregate is safer.

## 42. Offline Edits and Synchronization Tokens

An offline-first app typically stores:

~~~json
{
  "documentId": "note-1001",
  "baseContext": {"deviceA": 4, "deviceB": 2},
  "mutationId": "m-1001",
  "changes": [
    {"op": "replace", "path": "/title", "value": "New note"}
  ]
}
~~~

Upon reconnecting:

1. Authenticate user/session and edit permissions.
2. Read current server state and causal metadata.
3. Deduplicate retries via `mutationId`.
4. Compare `baseContext` against current version(s).
5. If a server descendant modified the same field, apply conflict policy.
6. If changes are independent, merge and mint a new version.
7. Persist outcome/context so client retries remain safe.
8. Return the new version/sibling state to the client.

Never trust an unverified client `baseContext` blindly as absolute proof. In multi-device apps, also handle **device reinstalls / actor incarnations** and what happens when a device stays offline longer than tombstone/causal-history retention.

## 43. Vector Metadata in Message Brokers: Use Properly

An event:

~~~json
{
  "eventId": "evt-1001",
  "aggregateId": "profile:u42",
  "sourceActor": "A",
  "causalContext": {"A": 5, "B": 2},
  "operation": "PROFILE_UPDATED"
}
~~~

Causal context helps consumers see which prior updates an event depends on. However:

- Brokers may be **at-least-once** → deduplicate by event ID.
- Events can arrive out of order → buffer or handle gaps when ordering matters.
- A profile's vector is not a database-wide vector.
- A consumer seeing `eventId` and context does not prove the source transaction committed cleanly if the outbox was not atomic.
- Event payloads may lack fields needed for merging; preserve operation semantics.
- Enforce access control and tenant scope: never trust untrusted external contexts.

For example, a projection receives event vector `{A:5,B:2}` while holding only `{A:3,B:2}`. If the protocol guarantees full-state snapshots in every event, applying the descendant directly may be valid. If events are incremental deltas, **skipping A4** corrupts the projection even though the vector is higher. Thus causal metadata **does not replace event replay or understanding event types**.

## 44. Experiment 1: Comparing Vectors Across a Fixed Test Set

Using the Java class above or your own `compare(X,Y)`:

| X | Y | Expected |
|---|---|---|
| `{}` | `{}` | EQUAL |
| `{}` | `{A:1}` | BEFORE |
| `{A:1}` | `{A:1}` | EQUAL |
| `{A:1}` | `{A:2}` | BEFORE |
| `{A:3}` | `{A:2}` | AFTER |
| `{A:2,B:0}` | `{A:1,B:1}` | CONCURRENT |
| `{A:2,B:2}` | `{A:3,B:2}` | BEFORE |
| `{A:3,B:1}` | `{A:2,B:2}` | CONCURRENT |
| `{A:2,C:3}` | `{A:2,B:1,C:3}` | BEFORE |
| `{A:4,B:4,C:1}` | `{A:4,B:4,C:1}` | EQUAL |

`{A:2,B:0}` and `{A:2}` represent the same causal vector when missing=0. A common bug is iterating only over `X`'s keys and skipping actors present solely in `Y`.

### 44.1. Verifying Algebraic Laws with Property-Based Tests

~~~text
compare(X,X) = EQUAL

If X BEFORE Y:
    compare(Y,X) = AFTER

If X CONCURRENT Y:
    compare(Y,X) = CONCURRENT

join(X,Y) = join(Y,X)

join(X,join(Y,Z)) = join(join(X,Y),Z)

join(X,X) = X

compare(X,join(X,Y)) in {BEFORE,EQUAL}
compare(Y,join(X,Y)) in {BEFORE,EQUAL}
~~~

These test **data algebra**. They do not test actor counter/dot allocation protocols, sibling storage, crashes/retries, or payload merge correctness.

## 45. Experiment 2: Two Offline Writers

Model:

~~~text
Initial:
  document = {"title":"T0","body":"B0"}
  vector = {A:1}

Disconnect A and B.

Writer A:
  document = {"title":"T1","body":"B0"}
  vector = {A:2}

Writer B:
  document = {"title":"T0","body":"B1"}
  vector = {A:1,B:1}

Reconnect and anti-entropy.
~~~

Expected outcomes:

1. Both versions are `CONCURRENT`.
2. Neither version is selected solely by a larger timestamp.
3. If retaining siblings, both payloads remain retrievable.
4. If merging fields, the new document has `title=T1` and `body=B1`.
5. The merged causal context covers both branches.
6. Any post-merge update dominates A and B.
7. Replaying the same messages does not spawn infinite siblings.
8. A client that has not seen B cannot claim to have resolved B.
9. A late-arriving stale snapshot does not overwrite the merged descendant.
10. Differing arrival orders of A/B messages never drop either branch.

Repeat the test with both A and B **editing `title`**. Now a manual conflict or deterministic precedence policy is required. If using LWW, explicitly document which branch is lost and why—never claim "the vector clock automatically found the right version."

## 46. Experiment 3: Version-Issuance Race

Start with record `{A:5}`. Two writers run concurrently:

~~~text
read current
increment actor counter
write payload + vector
~~~

Without atomic counter issuance, both can emit `{A:6}` with different payloads.

Test variants: per-actor serialized issuance, CAS/unique dots, revision-based atomic sibling-set updates, and idempotent mutation IDs. Once all workers finish, assert **no two distinct payloads are falsely identified as EQUAL due to counter collisions**. This tests version issuance, not merely payload conflicts.

## 47. Experiment 4: Partition and Recovery

Run only in an authorized fault-injection lab environment:

~~~text
T0: A, B, C have the base copy.
T1: C loses connectivity with A/B.
T2: A/B receive update X.
T3: C receives update Y if topology allows.
T4: Connectivity recovers.
T5: Anti-entropy exchanges versions.
T6: Detect concurrent histories.
T7: Merge or keep siblings per policy.
T8: Re-read from all replicas under appropriate consistency mode.
~~~

Record actor IDs, counter/dot issuance, contexts seen by each client, ACK status, replica placement, post-reconnect siblings, behavior under duplicate/out-of-order delivery, metadata size, and lag. Never conclude "vector clocks fix network partitions"; they help **detect forked histories** as part of a broader solution.

## 48. Observability of Causal Versions

| Metric | Question |
|---|---|
| Concurrent version rate | How many updates fork? |
| Siblings per key | Which keys hold too many unresolved versions? |
| Conflict resolution latency | How long does merging take? |
| Manual conflicts pending | How many cases await user action? |
| Vector component count | Is metadata growing too large? |
| Actor churn / epochs | Are restarts/rebalances multiplying IDs? |
| Equal vector, different payload | Are counter collisions or corruption occurring? |
| Context validation failures | Are clients submitting invalid contexts? |
| Anti-entropy lag | How long do replicas miss updates? |
| Tombstone resurrection | Is deleted data reappearing? |
| Mutation dedup hits | Are retries being deduplicated? |
| Resolution payload loss | Are branches being dropped against business policy? |
| Read p95/p99 | Do many siblings slow down GETs? |
| Network/storage overhead | How much space do vectors/contexts consume? |

Write-success metrics alone hide users struggling with hundreds of conflicts. Measure **safety, conflict visibility, convergence latency, and merge experience**.

## 49. Common Misconceptions

| Misconception | Why Wrong | Solution |
|---|---|---|
| Concurrent means identical timestamps | Vectors track causality | Compare component-wise |
| Larger vector sum means newer | Partial order | Can be `CONCURRENT` |
| Just pick the higher counter for actor A | Actor B may be higher in the other vector | Compare all components |
| EQUAL means payloads must match | Version collision / corruption | Fingerprints and unique issuance |
| Clients can assign huge vectors freely | Can wipe out unseen branches | Authority / context validation |
| Joining two vectors merges content | Max context knows nothing of business values | Domain merge |
| Having vectors removes the need for CAS | Sibling set still suffers lost updates | Atomic writes / transactions |
| CAS at one leader captures offline forks | CAS guards only local current state | Causal sync protocol |
| LWW preserves all changes | Picks winner and drops loser | Expose siblings when needed |
| Vectors prevent overselling | Only detect forks post-write | Quorums / escrow / conditional quotas |
| Tombstones can be deleted immediately | Offline peers can resurrect data | Retention / causal stability |
| A dot is just another vector | Dot is the event; context is history | Follow exact DVV protocol |
| Actor counters reset on restart | Version collisions | Persist counters / epochs |
| Every NoSQL store uses native vector clocks | Products differ | Read engine contracts |
| MongoDB integer versions are version vectors | Scalar CAS differs from causal vectors | Distinguish the tools |
| DynamoDB matches the Dynamo paper | Managed APIs have their own semantics | Check specific modes |
| CouchDB `_rev` is an `actor→counter` map | Revision lineage differs from vector maps | Use revision contract |
| Event vectors replace Inbox/Outbox | Retries and atomicity are separate problems | Deduplication / event workflows |
| Vectors with replication guarantee durability | Durability depends on ACKs and logs | Separate properties |

## 50. Exercise A — Vector Classification

Given versions:

~~~text
P = {A:2,B:0,C:0}
Q = {A:1,B:1,C:0}
R = {A:2,B:1,C:0}
S = {A:2,B:1,C:1}
T = {A:3,B:0,C:1}
~~~

Tasks:

1. Compare P vs. Q.
2. Compare P vs. R.
3. Compare Q vs. R.
4. Compare R vs. S.
5. Compare S vs. T.
6. Compute `join(P,Q)`.
7. Compute `join(S,T)`.
8. List every concurrent pair in the set.
9. Explain why summing counters of S and T to pick a winner is wrong.
10. If B creates a merged write from S and T, compute the vector after join and B's increment.

**Hint:** Build a per-actor table; mark which component is larger and which is smaller; conclude `BEFORE`/`AFTER` only when **all** differing components point the same way.

## 51. Exercise B — Offline-First Notes

A note-taking app has:

- User devices A and B belonging to the same user.
- Offline edits lasting up to 7 days.
- Notes containing `title`, `body`, and `tags`.
- Concurrent user edits across both devices.
- Requirement not to silently lose text edits.
- Server able to retain siblings and send a conflict UI.

Design:

1. Should actor IDs be device IDs or server replicas? Trade-offs.
2. Which token format carries context in client responses?
3. Which mutation ID stops retries from duplicating edits?
4. When A edits `title` and B adds a `tag`, how do they merge?
5. When A and B both edit the same paragraph in `body`, is UI, OT, CRDT, or another policy needed?
6. If A reconnects before B, which version does the server store?
7. When B reconnects after 7 days, how is concurrency detected?
8. What if B built on a context predating A's earlier merge of another branch?
9. How does reinstalling the app affect actor incarnation?
10. What tombstone policy must govern offline note deletions?
11. How do high sibling counts impact UX and storage?
12. How must retries after commit-success-response-lost reuse the mutation ID?
13. After user merge, how does the new vector subsume resolved siblings?
14. Which metrics prove data is not being silently lost?

Sketch the state machine `CLEAN → CONCURRENT_SIBLINGS → RESOLVING → RESOLVED`. For each state, specify data, causal context, and permitted client operations.

## 52. Exercise C — Vectors vs. Inventory: Different Problems

An event has only **1 ticket** left; A and B both allow reserving it during a partition:

~~~text
Initial capacity:
  available=1, vector={A:1,B:0}

A: reserve(R1) -> available=0, vector={A:2,B:0}
B: reserve(R2) -> available=0, vector={A:1,B:1}
~~~

Tasks:

1. Prove the two vectors are concurrent.
2. When connectivity returns, does joining vectors and writing `available=0` fix overselling?
3. Did confirming two reservations for one ticket violate the invariant?
4. If LWW drops one branch, how is the promise to the other customer handled?
5. Propose a reservation authority with conditional commits.
6. Propose pre-allocated escrow rights so the two regions hold disjoint quotas.
7. If B runs out of local quota while A still has some, how must B behave during a partition?
8. Idempotency keys on R1/R2 prevent duplicate retries, yet do they prevent two distinct intents from competing for quota?
9. If payment was already captured, how are voids, refunds, and reconciliation handled?
10. Why is a version vector a **history-detection** tool rather than a replacement for transactions or escrow?

## 53. Self-Check Questions

1. From which rules is `happens-before` defined?
2. Can two updates five minutes apart be concurrent?
3. How does a vector clock's focus differ from physical timestamps?
4. What does `X ≺ Y` mean?
5. When are two vectors incomparable by before/after?
6. Why are `[2,0]` and `[1,1]` concurrent?
7. How are missing components interpreted?
8. Can a Lamport scalar accurately detect concurrency from the number alone?
9. What does a version vector attached to a record describe?
10. Which algebraic properties does `join = max` satisfy?
11. Does joining causal contexts automatically merge payloads?
12. Why can two writers under the same actor mint colliding counters?
13. When is an actor epoch/incarnation needed?
14. Why must clients send back their observed causal context?
15. How can a forged context cause the system to drop valid branches?
16. What are siblings and when should they be kept?
17. When can an ancestor be discarded?
18. How does a mutation based on a stale snapshot differ from replaying a stale snapshot?
19. Do delete tombstones need causal metadata?
20. When does causal stability allow pruning metadata?
21. How do dotted version vectors differ from plain version vectors?
22. How can two updates arriving at the same replica from the same old context be mishandled?
23. Which gaps do version vectors with exceptions represent?
24. How can CAS and vector clocks complement each other?
25. What additional problem do CRDTs address?
26. How does causal consistency differ from linearizability?
27. Why don't version vectors guarantee durable ACKs?
28. Should the Dynamo paper and DynamoDB be assumed to have the same API/conflict policy?
29. Is CouchDB's `_rev` an `actor→counter` map?
30. Does MongoDB integer-version CAS represent all multi-master forks?
31. Can two fields always merge independently in every schema?
32. Why do consumers still need to deduplicate by event ID?
33. Which metric catches sibling explosion?
34. Which test exposes actor-counter collisions?
35. If data must never oversell, are vectors sufficient?

## 54. Summary: Detect Relationships First, Resolve Values Second

**Vector clocks / version vectors** capture a partial **causal history** in distributed systems. Comparing actor-by-actor distinguishes:

~~~text
X BEFORE Y:
  Y already encompasses X's history.

X AFTER Y:
  X already encompasses Y's history.

X EQUAL Y:
  Same causal summary per protocol.

X CONCURRENT Y:
  Neither side proves it encompasses the other's history.
~~~

From that classification, the system decides whether to **retain siblings, merge by domain rules, return conflicts to the user, or apply coordination to prevent forks up front**. When merging into a new version, genuinely reconcile the branch contents before declaring that the new vector dominates them.

Mental checklist:

~~~text
1. Define key/aggregate, actors, and scope.
2. Specify how causal context is created, propagated, and validated.
3. Guarantee unique actor counters/dots.
4. Compare vectors via component-wise partial order.
5. Distinguish ancestor, descendant, equal, and concurrent.
6. Apply business-appropriate merge policies when concurrent.
7. Write payload and version/sibling metadata atomically.
8. Ensure anti-entropy tolerates duplicates, reordering, gaps, and retries.
9. Manage tombstones, actor churn, and metadata compaction.
10. Measure conflicts, siblings, convergence, and lost updates.
11. Keep idempotency, transactions, and durability as separate concerns.
~~~

The most important takeaway: **detecting concurrent updates is not the same as knowing which copy is "right" or "newest."** Vectors tell you which histories the system has observed; merged values and invariants must come from **business contracts paired with sound storage protocols**. Respecting that boundary lets NoSQL systems synchronize multiple replicas without silently dropping meaningful updates.
