# Distinguishing Version Vectors from Similarity Search Vectors

In NoSQL documentation, the word **vector** can appear in two completely unrelated discussions:

- **Version vector** (often explained alongside *vector clocks*): a metadata structure for tracking **causal relationships between versions** when data is modified across multiple nodes, replicas, or devices. It helps answer: "Which version already knows about which?", "Is this update sequential after or concurrent with that one?"
- **Similarity search vector** (*embedding vector*, *feature vector*): an array of numbers representing content or an entity in a feature space. It helps answer: "Which text, image, or product is **closest in representation to the query**?"

Both concepts use multi-dimensional representations, yet **the meaning of each dimension, comparison operations, update mechanics, returned results, and guarantees** are completely different. A version vector such as `{deviceA: 2, deviceB: 1}` is not an embedding for semantic search. An embedding `[0.12, -0.48, 0.73, ...]` does not prove two records are causally related or which one is newer.

This lesson belongs to the **Conflict and Synchronization** chapter of the **NoSQL Databases** module. We will cover both types of vectors, work through calculations, see how they coexist in a single NoSQL system, and establish rules so you never confuse **version synchronization** with **similarity ranking**.

---

## 1. Two Questions Leading to Two Types of Vectors

Suppose a note-taking app supports offline editing:

- Phone A changes the note title to "Travel Schedule."
- Laptop B simultaneously changes the body to "Friday Meeting."
- The server must know whether the two updates are **causally related** or arose **independently**.

That is the problem of **version vectors**, or an equivalent versioning and conflict-management mechanism.

Meanwhile, the same app lets users search for "weekend meeting." The server must retrieve notes with similar meaning even when they do not share exact query words.

That is the problem of **embedding vectors and similarity search**.

```text
                                   NoSQL Note
                                  /           \
                                 /             \
              A/B Sync, Conflicts                Semantic Search
                     |                                  |
                     v                                  v
              Version vector                      Embedding vector
              {A: 2, B: 1}                     [0.12, -0.48, ...]
                     |                                  |
                 Causal order                      Cosine / dot / L2
                     |                                  |
             Dominates / concurrent                 Top-K neighbors
```

**Fundamental distinction:** one kind of vector describes **update history**; the other describes **content features**.

---

## 2. Quick Comparison Table

| Criterion | Version Vector | Similarity Search Vector |
| --- | --- | --- |
| English terms | Version vector, vector clock, dotted version vector in some systems | Embedding vector, feature vector, dense vector |
| Purpose | Track causal relationships between versions | Measure and rank similarity between objects |
| What one dimension represents | An actor, replica, or site per protocol | A feature dimension produced by a model or algorithm |
| Typical values | Non-negative counters, monotonic per actor | Real numbers, positive or negative |
| Dimensionality | Depends on actor set and metadata strategy | Depends on embedding model and index configuration |
| Comparison | Partial order: before / after / equal / concurrent | Cosine, dot product, Euclidean distance, etc. |
| Output | Version relationship or concurrency detection | Similarity/distance scores, top-K |
| How updated | Increment appropriate counter on new event; propagate causal context | Recompute vector when content or model changes |
| Specialized index | Usually no vector similarity index needed | Typically uses vector index and kNN/ANN |
| Data correctness | Helps detect some conflicts; **does not resolve them automatically** | Provides neither consistency nor conflict detection |
| Example | `{A: 3, B: 1}` | `[0.08, -0.21, 0.55, 0.04]` |

Both types of vectors can appear as fields in the same NoSQL document, yet they must never be used interchangeably.

---

# Part I — Version Vectors and Causality

## 3. Why Some Orderings Need More Than Timestamps

A record edited on multiple devices can carry:

```text
Device A: savedAt = 10:05:01
Device B: savedAt = 10:05:03
```

Did B observe A's edit before making its own? **You cannot infer that.**

- Clocks on A and B may be skewed.
- Both devices may be offline.
- An earlier edit can reach the server later.
- A timestamp indicates when a clock recorded an event; it **does not directly record "which version was seen."**

The problem to solve is *causality*:

> If operation Y is created after the actor performing Y observed the outcome of operation X, then X can causally precede Y.

Standard notation:

\[
X \rightarrow Y
\]

read as "X happened-before Y."

When no causal relation holds in either direction, the two events are **concurrent (causally concurrent)**. They do not have to happen in the exact same millisecond; they can be minutes apart while neither side knew about the other.

## 4. How Do Vector Clocks and Version Vectors Relate?

In introductory explanations, the two terms are often used closely; distinguish their scope:

- **Vector clock:** a logical clock mechanism attached to events/actors, used to infer *happens-before* when causal information propagates properly.
- **Version vector:** metadata attached to **versions of an object**, enabling comparison of causal knowledge across update branches for that object.
- **Dotted version vector:** a variant adding a *dot* (identifying a single distinct event) alongside causal context, useful when concurrent updates occur or clients write through multiple servers.

In this lesson's examples, we use a simple vector model mapping **actor → counter**. This model suffices to learn comparisons and concurrency detection, though it does not capture every real-world version-vector protocol.

**Never assume every `version` or `vectorClock` field in a product shares identical semantics with this simplified model.** Each engine may implement sibling versions, dotted vectors, operation IDs, log positions, or custom conflict resolution.

## 5. Structure of a Version Vector

Suppose there are two actors A and B:

\[
V = \{A:a,\ B:b\}
\]

Where:

- `A` is the stable identifier of actor A.
- `a` is the count of events observed by this version along A's history.
- `B` and `b` are analogous.
- An actor missing from the vector is typically interpreted as having counter 0 in **the active model**.

Example:

```json
{
  "versionVector": {
    "phone-A": 3,
    "laptop-B": 1
  }
}
```

This means the version carries causal context up to mark 3 from A and mark 1 from B **as defined by the protocol**. Do not read this as "A edited the current content exactly three times" if counters include other protocol events.

### 5.1. No "Linguistic Meaning" Axes

In a version vector, axis `phone-A` is not a feature like "color" or "billing topic." It is solely **an event-emitting source**.

The counters are not scores and must never be normalized to `[0,1]` like an embedding.

### 5.2. Actor Identifiers Must Be Managed

If device A is reinstalled, reuses ID A, and resets its counter to 0, monotonicity breaks. A proper implementation must manage incarnations/epochs or mint fresh IDs.

---

## 6. Three Key Relations When Comparing Version Vectors

Consider two vectors \(V\) and \(W\). Define the relation per actor \(i\).

**\(V \preceq W\)** if:

\[
\forall i,\ V_i \le W_i.
\]

That is, every counter in \(V\) is less than or equal to the corresponding counter in \(W\).

Cases:

1. **Equal:** \(V_i=W_i\) for all \(i\).
2. **\(W\) dominates \(V\) (*dominates*):** \(V\preceq W\) and at least one dimension of \(W\) is strictly greater.
3. **\(V\) dominates \(W\):** the reverse.
4. **Concurrent:** there exists a dimension where \(V_i>W_i\) and another where \(V_j<W_j\).

### 6.1. Equal

```text
V = {A:2, B:1}
W = {A:2, B:1}
```

Both vectors share the **same causal context** in the model.

Note: equal vectors **are not a content comparison**. If records share identical version metadata while payloads differ outside protocol allowance, that indicates a bug or anomaly to investigate—never assume two payloads are equal.

### 6.2. One Vector Dominates Another

```text
V = {A:2, B:1}
W = {A:3, B:1}
```

W dominates V because:

\[
3\ge2,\quad 1\ge1
\]

and at least one dimension is strictly larger.

Under a protocol preserving causal context, W represents a branch **already aware of** the events recorded in V.

### 6.3. Concurrent

```text
V = {A:3, B:1}
W = {A:2, B:2}
```

Along dimension A, \(V_A>W_A\); along dimension B, \(V_B<W_B\). Neither vector dominates the other.

This signals **two histories that do not encompass each other**, typically requiring retaining both candidates or running a conflict-resolution policy.

### 6.4. Why Not Sum the Counters?

```text
V = {A:3, B:1}   -> sum 4
W = {A:2, B:2}   -> sum 4
```

Equal sums **do not mean identical histories**. Summing counters or comparing left-to-right destroys the partial-order relation.

---

## 7. Timeline of Two Devices Editing Offline

Initially a note has `title="Note"` and vector:

```text
V0 = {A:0, B:0}
```

Phone A is offline and edits the title:

```text
A edits title -> V_A = {A:1, B:0}
```

Laptop B is also offline and edits the body:

```text
B edits body  -> V_B = {A:0, B:1}
```

Diagram:

```text
                       V0 {0,0}
                       /       \
                      /         \
            A edits title     B edits body
                    |             |
             V_A {1,0}       V_B {0,1}
                      \         /
                       \       /
                    Sync at server
```

\(V_A\) and \(V_B\) are concurrent. The server **must not infer** that whichever arrives later is "causally newest."

### 7.1. Do the Two Branches Actually Conflict in Content?

If A only edited `title` and B only edited `body`, the application can **merge the two non-overlapping fields**, provided it knows the base copy and merge policy.

If both A and B edited `title` to different values, the application must:

- Let the user choose.
- Apply a precedence rule (if acceptable to the business).
- Retain sibling versions.
- Use a data type with dedicated merge semantics.

**Version vectors detect concurrency; they do not know whether edited contents can be merged safely.**

---

## 8. Merging Version Vectors: Component-Wise Max

To merge **causal contexts**, apply component-wise join:

\[
(V\sqcup W)_i = \max(V_i,W_i).
\]

With:

```text
V_A = {A:1, B:0}
V_B = {A:0, B:1}
```

Causal context after observing both:

```text
join(V_A, V_B) = {A:1, B:1}
```

If A performs a new event **after observing both branches**, the vector becomes:

```text
V_merged_write = {A:2, B:1}
```

Vector `{A:2,B:1}` dominates both `{A:1,B:0}` and `{A:0,B:1}`.

### 8.1. Merging Metadata Differs from Merging Payloads

Component-wise `max` merges only **causal knowledge**. It does not say that `balance` should be maxed, summed, or overwritten.

Example:

```text
A: stock = 9,  version {A:1,B:0}
B: stock = 8,  version {A:0,B:1}
```

You cannot pick `stock=9` just because the joined vector metadata uses `max` per component. Nor can you blindly add `stock=17`.

Merging values requires business rules, CRDTs, event logs, or user resolution.

### 8.2. Algebraic Properties of Join

For valid vectors:

- Commutative: \(V\sqcup W=W\sqcup V\).
- Associative: \((U\sqcup V)\sqcup W=U\sqcup(V\sqcup W)\).
- Idempotent: \(V\sqcup V=V\).

These properties ensure causal contexts merge consistently regardless of arrival order. **Never assume merged payloads automatically inherit those three properties.**

---

## 9. Java: Comparing Version Vectors Component-Wise

The Java 17 example below is database-independent and uses `Map<String,Long>`. It demonstrates **the comparison model**, not a complete production sync protocol.

```java
import java.util.HashMap;
import java.util.HashSet;
import java.util.Map;
import java.util.Set;

public final class VersionVectorExample {

    enum Relation {
        EQUAL, LEFT_BEFORE_RIGHT, LEFT_AFTER_RIGHT, CONCURRENT
    }

    static Relation compare(
            Map<String, Long> left,
            Map<String, Long> right
    ) {
        Set<String> actors = new HashSet<>(left.keySet());
        actors.addAll(right.keySet());

        boolean leftGreater = false;
        boolean rightGreater = false;

        for (String actor : actors) {
            long a = left.getOrDefault(actor, 0L);
            long b = right.getOrDefault(actor, 0L);

            if (a < 0 || b < 0) {
                throw new IllegalArgumentException("Negative counter");
            }

            if (a > b) leftGreater = true;
            if (a < b) rightGreater = true;
        }

        if (leftGreater && rightGreater) {
            return Relation.CONCURRENT;
        }
        if (leftGreater) {
            return Relation.LEFT_AFTER_RIGHT;
        }
        if (rightGreater) {
            return Relation.LEFT_BEFORE_RIGHT;
        }
        return Relation.EQUAL;
    }

    static Map<String, Long> join(
            Map<String, Long> left,
            Map<String, Long> right
    ) {
        Map<String, Long> result = new HashMap<>(left);

        right.forEach((actor, count) ->
            result.merge(actor, count, Math::max)
        );

        return result;
    }

    static Map<String, Long> nextEvent(
            Map<String, Long> context,
            String actor
    ) {
        Map<String, Long> next = new HashMap<>(context);
        next.merge(actor, 1L, (oldValue, one) ->
            Math.addExact(oldValue, one)
        );
        return next;
    }

    public static void main(String[] args) {
        Map<String, Long> phone = Map.of("A", 1L);
        Map<String, Long> laptop = Map.of("B", 1L);

        System.out.println(compare(phone, laptop));
        // CONCURRENT

        Map<String, Long> context = join(phone, laptop);
        System.out.println(context);
        // {A=1, B=1} (Map print order is not fixed)

        Map<String, Long> next = nextEvent(context, "A");
        System.out.println(compare(phone, next));
        // LEFT_BEFORE_RIGHT

        System.out.println(compare(laptop, next));
        // LEFT_BEFORE_RIGHT
    }
}
```

### 9.1. Why Take the Union of Actors?

`{A:1}` and `{B:1}` must be compared along both axes A and B; missing actors default to 0 in this example.

Iterating solely over `left`'s keys would **miss concurrency evidence along axis B**.

### 9.2. Why Not Use Timestamps?

Version vector comparison relies on **causally propagated counter ordering**, not comparing `updatedAt`.

### 9.3. Code Limitations

This snippet does not handle actor incarnations, metadata bounds, concurrent counter allocation, dot IDs, durable persistence of causal contexts, retries, duplicate events, or payload conflicts. Those require a purposefully designed sync protocol.

---

## 10. A Version Vector Is Not a Single Version Number

A common field:

```json
{
  "_id": "doc-17",
  "version": 42
}
```

`version` can serve as an **optimistic concurrency token** in a system with a single write authority:

```javascript
db.docs.updateOne(
  { _id: "doc-17", version: 42 },
  {
    $set: { title: "New" },
    $inc: { version: 1 }
  }
);
```

If `matchedCount=0`, another actor modified or deleted the document. This is great for **compare-and-set**.

However, a scalar `version=42` carries no information about whether branch A saw B or B saw A **when offline devices operate independently**.

### 10.1. Both Can Be Used Together

A document can contain:

```json
{
  "_id": "doc-17",
  "revision": 42,
  "causalVersion": {
    "device-A": 3,
    "device-B": 1
  }
}
```

- `revision` supports CAS at the current authority.
- `causalVersion` supports sync protocols with other clients when enforced properly by the application.

Never assume **MongoDB natively understands a custom `causalVersion` field**. If you simply store it in JSON, comparison rules remain the application/protocol's responsibility.

---

## 11. Version Vectors Differ from Lamport Clocks and Hybrid Logical Clocks

### 11.1. Lamport Clocks

A scalar logical clock guarantees that if \(X\rightarrow Y\) then \(L(X)<L(Y)\), when updated properly by protocol. Yet the converse **does not hold in general**:

\[
L(X)<L(Y)\not\Rightarrow X\rightarrow Y.
\]

Two concurrent events can still receive distinct numbers. Thus never use a single Lamport timestamp to assert causality definitively.

### 11.2. Hybrid Logical Clocks (HLC)

HLC combines physical time information with a logical component to support ordering and wall-clock proximity in many systems. It provides specific protocol ordering guarantees, **without automatically replacing vector clocks for detecting all concurrent event pairs**.

### 11.3. Wall-Clock Timestamps / LWW

A *last-write-wins* (LWW) policy selects a value by timestamp or priority. It ensures convergence under its chosen rule, yet **can discard a concurrent update**.

### 11.4. Choosing by Need

| What Do You Need? | Direction to Consider |
| --- | --- |
| CAS on a document at one authority | Scalar revision/version |
| Recording logical order under a protocol | Lamport / HLC / log index where appropriate |
| Detecting two concurrent offline branches | Version vector / vector clock or equivalent causal metadata |
| Fast winner selection, accepting dropped edits | LWW with explicit policy |
| Merging data with valid merge algebra | CRDT / operation log |
| Critical transactions needing invariants | Atomic/conditional writes, transactions, appropriate consensus |

---

## 12. Version Vectors Do Not Guarantee Eventual Convergence Alone

Suppose two replicas detect two concurrent branches:

```text
A: title = "Copy A", vector {A:1,B:0}
B: title = "Copy B", vector {A:0,B:1}
```

To converge, the system must **decide what to do with the payload**:

- Retain both sibling versions for the client to resolve.
- Merge by field when proven safe.
- Pick by a deterministic order, accepting loss of one branch.
- Use a CRDT for data with suitable merge algebra.
- Transition to a conflict state requiring intervention.

Version vectors are only part of **conflict detection**, not a complete resolution algorithm.

### 12.1. Avoid "Double-Counting Merges"

If A and B both increment a business counter independently, you cannot simply add two **snapshot values** without subtracting the common baseline—doing so double-counts shared prior history.

For instance, a CRDT G-Counter maintains per-actor counters merged via component-wise max, but that is a **specific counter data structure**, not every version vector carrying arbitrary business numbers.

### 12.2. Invariants Require an Authority

One seat remains, yet two offline devices both "reserve a seat," producing two concurrent requests. Version vectors detect the non-sequential branches; **they do not make both reservations valid**.

Preserving "never sell more than one seat" requires a reservation authority, escrow, atomic preconditions, or an appropriate allocation protocol.

---

## 13. Sibling Versions and Dotted Version Vectors

Some multi-version/conflict-aware NoSQL designs retain multiple versions of the same key instead of silently overwriting.

```text
Key = profile:user-42

Sibling 1:
  payload.title = "Copy from phone"
  context      = {A:2, B:0}

Sibling 2:
  payload.title = "Copy from laptop"
  context      = {A:1, B:1}
```

The two contexts are concurrent. If a client reads both, resolves the conflict, and writes a new version carrying **the joined causal context**, the new branch encompasses both.

### 13.1. Why Are Dotted Vectors Useful?

A *dot* typically identifies a single event, such as `(actor, counter)`. This structure pairs a new dot with the known causal context to avoid losing track of **multiple concurrent writes**, especially when multiple clients write through the same server.

Conceptual example:

```text
Prior context: {server-A: 7, server-B: 4}
New event:     dot = (server-A, 8)
```

Do not treat those two lines as a universal wire format across all implementations. The key lesson is that **metadata must distinguish a specific update from the set of events that update already observed**.

### 13.2. Multiple Clients Through the Same Server

If server A receives two consecutive writes from clients unaware of each other, merely "bumping server A's counter" in a single vector can **obscure client-level concurrency** if the protocol is poorly designed.

Therefore, systems supporting siblings/dotted contexts must manage **client-submitted causal contexts alongside distinct event identifiers**, not just a server's total write count.

---

## 14. Costs and Limits of Version Vectors

Version vectors are not free.

### 14.1. Metadata Cost

With \(n\) actors, a full vector can hold \(O(n)\) counters. Comparing or joining also inspects relevant dimensions, typically \(O(n)\) in a basic model.

If millions of devices each get a distinct actor ID, storing a permanent entry per device on every document becomes infeasible.

### 14.2. Dynamic Membership

The system must address:

- Actors joining and leaving.
- Devices being reinstalled.
- Replicas being replaced.
- Whether counters/epochs are ever reused.
- When old actor metadata can be compacted.
- Actors returning after months offline with stale history.

A design cannot simply "delete old keys to shrink vectors" without proving that essential causality information remains intact.

### 14.3. Limiting Metadata Leakage

Actor IDs may reveal sensitive device IDs or internal replica IDs. Do not expose raw internal topology to clients unnecessarily; use opaque causal tokens or architecturally safe identifiers.

### 14.4. Replays and Duplicate Events

A redelivered event must be handled idempotently; never increment a counter for **duplicate message deliveries**. Counters must track **logical events**, not network delivery attempts.

---

# Part II — Vectors Used for Similarity Search

## 15. What Is an Embedding Vector?

An embedding is a sequence of real numbers representing an object in a feature space:

\[
\mathbf{e}=(e_1,e_2,\ldots,e_d)\in\mathbb{R}^{d}.
\]

The object may be:

- Text or a user query.
- A document chunk.
- An image.
- Audio.
- A product.
- A user or interaction session in a recommender system.
- A state or sensor reading in a machine learning model.

An **illustrative** 4-dimensional example (not actual output from a real embedding model):

```json
{
  "id": "note-17",
  "embedding": [0.12, -0.48, 0.73, 0.09]
}
```

Each dimension is typically a learned feature coordinate. You **cannot arbitrarily assign** "dimension 1 = history" or "dimension 2 = billing" to a trained model unless the model explicitly defines such semantics.

### 15.1. Embeddings Are Not Versions

When text changes, its embedding can change while its version number keeps incrementing. Two very similar texts can have nearly identical embeddings despite being created years apart.

### 15.2. Same Model and Same Vector Space

Comparing two embeddings is meaningful only if they inhabit compatible spaces under the chosen model:

- Same model/version or proven compatible mapping.
- Matching dimensionality.
- Consistent preprocessing and normalization.
- Same distance/similarity metric configured in the index and query.

Never mix 384-dimensional and 768-dimensional embeddings, or outputs from two different models, and compute cosine similarity as if they shared one coordinate system.

---

## 16. Generating Embeddings on Write and Query Paths

A typical pipeline:

```text
NoSQL document
     |
     v
Normalize content per policy
     |
     v
Embedding model M
     |
     v
Vector [x1, x2, ..., xd]
     |
     v
Vector index (with metadata filters)
```

When a user searches:

```text
User query
     |
     v
Compatible embedding model M
     |
     v
Query vector q
     |
     v
Top-K nearest neighbors
     |
     v
Filter tenant/ACL + re-rank if needed
     |
     v
Results
```

Many systems use ANN indexes such as HNSW or IVF to avoid scanning every vector. **ANN may return approximate results**, trading off recall, latency, memory, and index build cost.

### 16.1. You Do Not Need One Vector per Field

You can embed `title + body`, or embed individual paragraphs/chunks. For long documents, chunking improves passage retrieval, at the cost of more vectors and mapping chunks back to source documents.

### 16.2. Content Edits Require Re-Embedding

If a note changes from "Redis Guide" to "Cassandra Guide," the old embedding no longer represents its content. You need an update pipeline, version tracking, and indexing-lag management.

### 16.3. Model Upgrades Are Migrations

Changing the embedding model can alter vector dimensions or metric semantics. A new index, backfill, and canary cutover may be required rather than merely renaming a field.

---

## 17. Cosine Similarity

For two non-zero real vectors \(\mathbf{x}\) and \(\mathbf{y}\), cosine similarity is:

\[
\cos(\mathbf{x},\mathbf{y})=
\frac{\mathbf{x}\cdot\mathbf{y}}
{\|\mathbf{x}\|_2\,\|\mathbf{y}\|_2}.
\]

Where:

\[
\mathbf{x}\cdot\mathbf{y}=\sum_i x_i y_i
\]

and:

\[
\|\mathbf{x}\|_2=\sqrt{\sum_i x_i^2}.
\]

Cosine measures the **angle/direction** between vectors, independent of magnitude when properly normalized.

### 17.1. A 2D Hand-Calculation Example

Given:

```text
Query q = (1, 0)
Doc A   = (0.8, 0.6)
Doc B   = (0, 1)
```

These vectors have unit norm:

\[
\cos(q,A)=0.8,\quad \cos(q,B)=0.
\]

By cosine similarity, A is closer to the query than B.

**These coordinates merely illustrate the math**; real semantic embeddings do not have just two dimensions.

### 17.2. What Do Negative Values Mean?

Mathematically, cosine ranges from -1 to 1. Index implementations may rescale scores, round values, or assume unit-normalized vectors.

Never hardcode a threshold like "cosine 0.8 means identical" across models and domains without empirical evaluation.

### 17.3. Non-Zero Norm Requirement

Cosine is **undefined** if a vector has zero norm. Pipelines must handle empty or invalid vectors before indexing or querying.

---

## 18. How Dot Product and Euclidean Distance Differ from Cosine

### 18.1. Dot Product

\[
\mathbf{x}\cdot\mathbf{y}=\sum_i x_i y_i.
\]

If vectors are not normalized, **magnitude** affects the score. Example:

```text
q = (1, 0)
A = (0.8, 0.6)
B = (10, 10)
```

Dot scores:

\[
q\cdot A=0.8,\qquad q\cdot B=10.
\]

Dot product picks B, whereas cosine gives:

\[
\cos(q,A)=0.8,\qquad \cos(q,B)\approx0.707.
\]

Cosine picks A. **Different metrics can change rankings.**

### 18.2. Euclidean Distance

L2 distance:

\[
d_2(\mathbf{x},\mathbf{y})
=
\sqrt{\sum_i(x_i-y_i)^2}.
\]

With L2, **smaller means closer**; with cosine or dot product (in typical usage), **larger means more similar**.

### 18.3. When Does Cosine Correlate with Dot / L2?

If all vectors are unit-normalized (\(\|\cdot\|_2=1\)):

\[
\mathbf{x}\cdot\mathbf{y}
=
\cos(\mathbf{x},\mathbf{y})
\]

and:

\[
\|\mathbf{x}-\mathbf{y}\|_2^2
=
2-2\cos(\mathbf{x},\mathbf{y}).
\]

Then their rankings are monotonically related. **Do not apply this equivalence to unnormalized vectors.**

---

## 19. Plain Python: Finding Top-K by Cosine

This Python 3 snippet demonstrates exact search over a tiny set with no external libraries.

```python
from math import sqrt

def dot(left, right):
    if len(left) != len(right):
        raise ValueError("Vector dimensions differ")
    return sum(a * b for a, b in zip(left, right))

def l2_norm(vec):
    return sqrt(sum(x * x for x in vec))

def cosine(left, right):
    denominator = l2_norm(left) * l2_norm(right)
    if denominator == 0:
        raise ValueError("Cosine is undefined for zero vectors")
    return dot(left, right) / denominator

query = [1.0, 0.0]

documents = [
    ("A", [0.8, 0.6]),
    ("B", [0.0, 1.0]),
    ("C", [0.6, 0.8]),
]

ranked = sorted(
    (
        (doc_id, cosine(query, embedding))
        for doc_id, embedding in documents
    ),
    key=lambda item: item[1],
    reverse=True,
)

for doc_id, score in ranked:
    print(doc_id, round(score, 3))
```

Expected output:

```text
A 0.8
C 0.6
B 0.0
```

This is an **exact linear scan**, costing roughly \(O(Nd)\) for \(N\) \(d\)-dimensional vectors in a basic model. When \(N\) grows large, specialized indexes and ANN are typically needed. None of this involves a version-vector algorithm.

---

## 20. kNN, ANN, and Vector Indexes

**k-Nearest Neighbors (kNN)** finds the \(k\) closest points to a query under the chosen metric.

**Approximate Nearest Neighbor (ANN)** retrieves near candidates using algorithms/indexes optimized for speed and memory, potentially missing some true nearest neighbors.

Example:

```text
Query embedding q
       |
       v
Vector index
       |
       +--> candidate 1 (score 0.92)
       +--> candidate 2 (score 0.89)
       +--> candidate 3 (score 0.87)
       |
       v
Filter, rank, retrieve documents
```

Names like HNSW or IVF describe **indexing/search algorithm families**, not replication versioning mechanisms.

### 20.1. Parameters to Balance

- **Recall@K:** fraction of true nearest neighbors retrieved.
- **Latency p95/p99:** query response time.
- **Index build time:** time to construct or rebuild.
- **Memory/disk footprint:** vector index size.
- **Update latency:** delay before new documents appear.
- **Filter selectivity:** whether tenant/type/date filters restrict candidates.
- **Candidate count:** initial candidate pool size.
- **Reranking cost:** lexical or ML rescoring step.

### 20.2. Similarity Scores Are Not Accuracy Probabilities

A score of `0.89` does not automatically mean "89% probability of being correct." It is simply the value of the configured **scoring metric**; converting scores to probabilities requires separate calibration and evaluation data.

---

## 21. How Do NoSQL Databases Store Embeddings?

A document might include:

```json
{
  "_id": "note-17",
  "tenantId": "tenant-1",
  "title": "Project Meeting",
  "body": "Agree on deployment schedule...",
  "embedding": [0.12, -0.48, 0.73, 0.09],
  "embeddingModel": "model-M-v1",
  "contentRevision": 18,
  "indexedRevision": 18
}
```

Here:

- `embedding` is **search vector data**.
- `embeddingModel` identifies the space/model that generated the vector.
- `contentRevision` is the **scalar revision** of the content.
- `indexedRevision` tracks how far the indexing pipeline has processed.

`indexedRevision` is not automatically a version vector, and `embedding` is not a change history. These are distinct metadata layers.

### 21.1. Embedding Indexes Do Not Replace Document Indexes

Queries filtering by `tenantId`, `status`, `createdAt`, or `_id` may require dedicated indexes and filters. Vector indexes optimize **nearest-neighbor similarity**, not arbitrary relational/range queries or access control.

### 21.2. Filtering Is Part of Security Requirements

In multi-tenant systems, never run Top-K across **the entire database** and display unverified results. Enforce tenant/ACL isolation in the query filter or an authoritative authorization layer, accounting for index lag.

### 21.3. Embeddings Can Be Sensitive Data

Vectors can leak information about underlying text or introduce privacy considerations when sent to model providers. Enforce access control, encryption, retention, and eligibility policies for embedding data.

---

## 22. MongoDB Atlas Vector Search: Query Example

Some MongoDB deployments support vector search via dedicated indexes. The `$vectorSearch` syntax below is **illustrative for an Atlas environment with the appropriate feature, version, and index configured**; it does not run on every `mongod` or every version.

Suppose a collection:

```javascript
const lab = db.getSiblingDB("vector_learning_lab");

lab.notes.insertMany([
  {
    _id: "n1",
    tenantId: "t1",
    title: "MongoDB Guide",
    embedding: [0.8, 0.6, 0.0, 0.0]
  },
  {
    _id: "n2",
    tenantId: "t1",
    title: "How to Create Indexes",
    embedding: [0.6, 0.8, 0.0, 0.0]
  },
  {
    _id: "n3",
    tenantId: "t2",
    title: "Another Tenant's Document",
    embedding: [1.0, 0.0, 0.0, 0.0]
  }
]);
```

These are synthetic 4-dimensional embeddings, **not semantic vectors from a real model**. A vector search index named `notes_embedding_idx` must be defined on the 4-dimensional `embedding` field with `tenantId` configured as a filter field.

Illustrative query:

```javascript
lab.notes.aggregate([
  {
    $vectorSearch: {
      index: "notes_embedding_idx",
      path: "embedding",
      queryVector: [1.0, 0.0, 0.0, 0.0],
      numCandidates: 100,
      limit: 5,
      filter: { tenantId: "t1" }
    }
  },
  {
    $project: {
      _id: 1,
      title: 1,
      tenantId: 1,
      score: { $meta: "vectorSearchScore" }
    }
  }
]);
```

### 22.1. Prerequisites

- The deployment supports this feature.
- The vector search index has **the exact type and dimensionality**.
- `tenantId` is indexed as a filter field as required.
- Query vectors match document dimensionality and model/metric.
- Driver/SDK and aggregation syntax match the running version.

### 22.2. Do Not Treat Scores as Versions

`vectorSearchScore` is a search ranking score. If `n1` scores higher than `n2`, it **does not mean `n1` was edited after `n2`**, does not detect concurrent edits, and guarantees nothing about freshness.

### 22.3. Vector Search Results Can Lag

Index/search pipelines may exhibit update lag or separate visibility timing. When you need the latest note immediately after an edit, read the canonical document or use appropriate session/read policies rather than assuming ANN is already up to date.

---

## 23. Other NoSQL Systems and Vector Search

Distributed stores support vector search in different ways:

| System Category | Conceptual Organization | What to Verify |
| --- | --- | --- |
| Document NoSQL | Embedding stored as a document field | Vector index, filters, re-indexing on content edits |
| Distributed search engine | ANN/dense vector index + keyword/full-text | Hybrid ranking, shard fan-out, index freshness |
| Key-value with search module | Keys/indexes holding vectors and metadata | Module/version, distance metric, ACLs |
| Dedicated vector database | Vector collections + payload/filters | Replication/consistency guarantees, upserts, index rebuilds |
| Wide-column NoSQL with vector features | Product-specific vector fields/queries | Version support, dimensions/metrics, per-partition limits |

Never assume all products share identical SQL/CQL/JSON APIs or use the same HNSW implementation.

### 23.1. "Vector Database" Differs from "Version-Vector Database"

A product called a *vector database* is built primarily for **vector similarity retrieval**. That name **does not imply** it uses version vectors to resolve concurrent writes.

Conversely, a key-value store with causal version metadata **does not automatically** provide semantic nearest-neighbor search.

---

# Part III — When Both Vectors Coexist

## 24. A Document Containing Both Types of Vectors

Illustrative model:

```json
{
  "_id": "note-17",
  "tenantId": "tenant-a",
  "title": "Team Meeting Summary",
  "body": "Decisions from the meeting...",
  "causalVersion": {
    "phone-A": 3,
    "laptop-B": 1
  },
  "contentRevision": 18,
  "embedding": [0.12, -0.48, 0.73, 0.09],
  "embeddingModel": "text-model-v1",
  "embeddingSourceRevision": 18,
  "updatedAt": "2026-11-14T08:00:00Z"
}
```

### 24.1. What Does Each Field Answer?

| Field | Question |
| --- | --- |
| `causalVersion` | Which update branches has this version observed? |
| `contentRevision` | Which revision is the canonical content at? |
| `embedding` | Where does the content sit in feature space? |
| `embeddingModel` | Which model/space does the vector belong to? |
| `embeddingSourceRevision` | Which content revision generated this embedding? |
| `updatedAt` | Recorded timestamp per clock source, subject to its own limits |

### 24.2. Fields Must Have Clear Names

Avoid ambiguous names like:

```json
{ "vector": [1, 3], "version": [0.13, 0.72] }
```

Ambiguous names cause serialization and validation bugs. Use distinct names like `causalVersion`, `embedding`, `embeddingModel`, and revisions/watermarks.

### 24.3. Never Infer Causality from Embeddings

Two notes can have nearby embeddings **simply because they cover the same topic**, even if neither was copied from the other. Conversely, a note edited repeatedly may keep almost the same embedding if its core meaning barely changed.

---

## 25. Offline Sync Pipeline and Embedding Updates

Suppose A and B edit a note offline concurrently.

```mermaid
flowchart TD
    A[Phone A writes content + causal context] --> C[Sync API]
    B[Laptop B writes content + causal context] --> C
    C --> D{Compare version vectors}
    D -->|Dominates| E[Accept newer copy per protocol]
    D -->|Concurrent| F[Keep siblings or resolve conflict]
    E --> G[New canonical note revision]
    F --> G
    G --> H[Outbox/CDC: NoteContentChanged]
    H --> I[Embedding worker]
    I --> J[Generate vector with model version]
    J --> K[CAS: update only if revision still matches]
    K --> L[Vector index serves search]
```

### 25.1. Correct Order

1. Determine and resolve the **canonical** state.
2. Assign the content revision.
3. Emit a change event for re-embedding.
4. Worker generates the vector.
5. Write the vector alongside **source revision**.
6. Prevent stale job outputs from overwriting embeddings of newer revisions.
7. Index updates and begins serving updated results.

### 25.2. Race Conditions During Asynchronous Embedding

Suppose:

```text
T0: content revision 18, worker W18 starts.
T1: content revision 19, worker W19 starts.
T2: W19 finishes, saves embedding from rev19.
T3: W18 finishes late.
```

If W18 updates solely by `_id`, the embedding can **regress back to rev18**.

Conceptual guard:

```javascript
db.notes.updateOne(
  {
    _id: "note-17",
    contentRevision: 18
  },
  {
    $set: {
      embedding: [0.12, -0.48, 0.73, 0.09],
      embeddingSourceRevision: 18,
      embeddingModel: "text-model-v1"
    }
  }
);
```

If `contentRevision` is already 19, the rev18 update matches nothing. When vectors live in a separate index store, enforce a **version guard at the sink or outbox consumer** rather than checking one DB and writing externally non-atomically.

### 25.3. Embedding Model Upgrades

When upgrading from v1 to v2, track both **content revision** and **model version**. A vector from rev19/v1 does not replace rev18/v2 along a single scalar order. Keep parallel indexes/model versions during transitions.

---

## 26. Case Study: Multi-Device Work Notes

Requirements:

- Users can edit offline.
- When online, the app syncs and flags conflicts if two edits are causally unrelated.
- Users can search notes semantically.
- Notes from other tenants must never appear.
- Updated search results appear within a committed freshness SLA.

### 26.1. Conceptual Schema

```json
{
  "_id": "note-123",
  "tenantId": "t1",
  "ownerId": "u7",
  "title": "Project Meeting Schedule",
  "body": "Meeting with operations team on Friday afternoon",
  "causalContext": {
    "phone-A": 4,
    "laptop-B": 2
  },
  "canonicalRevision": 12,
  "embedding": [0.31, 0.07, -0.45, 0.82],
  "embeddingSourceRevision": 12,
  "embeddingModel": "notes-model-v1"
}
```

### 26.2. Sync API

Device requests should include:

- `noteId`.
- Stable `operationId` to deduplicate retries.
- `baseCausalContext` observed by the client.
- Patch/payload and operation type.
- Authenticated actor identity or token.
- Permission and tenant context.

The server verifies permissions, compares causal history, and handles concurrent writes per protocol.

### 26.3. Search API

Search requests need:

- Query text or valid query embedding.
- Tenant/ACL filters.
- Embedding model/index version.
- Top-K / limit and pagination strategy.
- Freshness expectations or watermark if required.

**The Search API does not need clients to send version vectors to compute cosine.** Conversely, the Sync API does not need semantic embeddings to decide if two events are concurrent.

### 26.4. Same Title Does Not Mean Same History

Two independent notes can both be titled "Weekly Meeting" with nearly identical embeddings. They remain **two separate notes with separate histories**, and must never be merged merely because similarity > 0.9.

---

## 27. Case Study: Semantically Similar Products with Distinct Identities

A store lists:

```text
Product P1: "Noise-canceling headphones, black"
Product P2: "Wireless sound-isolating headphones, dark color"
```

Their embeddings may sit close together due to similar descriptions. Yet:

- P1 and P2 may be **two distinct SKUs**.
- Price, stock, warranty, and merchant may differ.
- P1's version vector carries no causal meaning for P2.
- Similarity is not grounds to "delete duplicate records."

### 27.1. Search May Suggest Both

Vector search can return P2 when a shopper searches "black noise-canceling headphones," even without exact keyword overlap.

### 27.2. Inventory Sync Needs a Separate Authority

If the same SKU is adjusted in two offline warehouses, causal metadata and inventory rules apply. Never use nearby embeddings to reconcile stock counts.

### 27.3. Deduplication Differs from Conflict Resolution

- **Entity deduplication:** determining whether two records represent the same real-world object; requires IDs, rules, and evidence.
- **Conflict resolution:** determining how two edits to **the same logical object** should be reconciled.

Similarity can surface candidate duplicates for review, yet never establishes identity or causal history on its own.

---

## 28. Security and Access Control When Both Vectors Coexist

### 28.1. A Version Vector Is Not an Authorization Token

If a client submits:

```json
{ "causalVersion": {"server-admin": 1000} }
```

the server must never treat that as proof of write authorization. Causal metadata must be **verified per protocol and actor identity**.

### 28.2. Embeddings Are Not Encryption

An embedding vector is neither a cryptographic hash, a digital signature, nor "guaranteed anonymized data." Original content can sometimes be partially reconstructed or inferred from embeddings depending on the model and threat model.

### 28.3. Search Indexes Must Not Cross Tenant Boundaries

Running a global "Top-K nearest" query across all tenants and filtering afterward risks leaks via snippets, logs, scores, candidate counts, or buggy code paths. Design proper pre-filtering and authorization checks.

### 28.4. Permission Revocation and Index Lag

When a user's read access to a note is revoked, the vector index may still contain the old entry briefly. The API must enforce **authoritative permissions at access time** or strong suppression, never relying solely on eventual index updates.

### 28.5. Data Deletion

When a note is deleted, clean up canonical data, vector indexes, caches, backups/retention, and metadata per policy. Version vectors only track history; they **do not automatically purge propagated embeddings**.

---

## 29. Why Cosine Cannot Detect Concurrent Updates

Suppose:

```text
V_A = {A:3, B:1}
V_B = {A:2, B:2}
```

We know these two vectors are concurrent from component-wise ordering.

If someone turns them into arrays:

```text
[3,1] and [2,2]
```

and computes cosine similarity, they get a relatively high score because the two vectors point in similar directions. Yet that score **reflects zero causality**.

An even worse example:

```text
V_old = {A:1,B:1}
V_new = {A:100,B:100}
```

Both point in the exact same direction, giving cosine = 1, even though under version comparison `V_new` clearly **dominates** `V_old`.

### 29.1. Cosine Discards Magnitude

Scaling a vector by a positive constant leaves its cosine direction unchanged. Counters growing dramatically still yield cosine = 1.

### 29.2. "Close" Does Not Mean "Observed"

Version vectors answer **which events were observed in causal context**. Similarity answers **angle or distance in a feature space**.

### 29.3. Never Use ANN to Fetch "The Latest Version"

To find causally maximal versions, use **partial-order comparison** and sibling/conflict policies. ANN returning Top-K "closest to query" answers a completely unrelated question.

---

## 30. Why Component-Wise Embedding Comparison Cannot Determine History Either

Suppose a note's embeddings are:

```text
E1 = [0.40, -0.10, 0.12]
E2 = [0.42, -0.09, 0.10]
```

`E2` is very close to `E1`, yet:

- They could be two consecutive edits of the same note.
- They could be two unrelated notes on the same topic.
- They could be the same content embedded with two model versions.
- They could be the same content recomputed by a different pipeline.

**These coordinates contain no actors, counters, or causal events.**

### 30.1. Component-Wise Comparison Is Not Version Dominance

For embeddings:

```text
E1 = [0.5, 0.2]
E2 = [0.6, 0.3]
```

Even though every coordinate of `E2` exceeds `E1`, you cannot say `E2` is "newer" than `E1`. Embedding dimensions are not monotonic counters.

### 30.2. Re-Embedding Can Shift Every Dimension

Changing the model or preprocessing can shift the vector dramatically while business content and version remain untouched. That is a change in **representation**, not a data edit by an actor.

---

## 31. Common Misconceptions About the Word "Vector"

### 31.1. "A version vector is an embedding of the version"

False. It is causal-relationship metadata, not a semantic representation.

### 31.2. "An embedding with higher cosine is a newer version"

False. Similarity scores do not order time or causality.

### 31.3. "Two edits with close embeddings cannot conflict"

False. Two edits can concurrently modify the same field even with nearly identical text.

### 31.4. "Two distant embeddings mean two concurrent edits"

False. One person can rewrite a document completely within a sequential history.

### 31.5. "Taking component-wise max of embeddings merges content"

False. Component-wise `max` is the join of **causal counters** in version vectors. Applying it to embeddings corrupts representation semantics.

### 31.6. "Averaging version vectors resolves conflicts"

False. Averaged counters represent no valid history and destroy causal information.

### 31.7. "Use timestamps instead of vectors because clocks have nanosecond resolution"

Precision or resolution does not establish causality when two devices never exchanged causal context.

### 31.8. "Using version vectors eliminates conflicts"

On the contrary, vectors **help detect conflicts**. You still need a merge or resolution policy.

### 31.9. "Version vectors automatically prevent double-booking"

False. Two concurrent offline bookings still require an authority or invariant-enforcing protocol.

### 31.10. "Equal vectors guarantee identical payloads"

They cannot serve as a content check; content hashes, protocol invariants, and validation may be needed.

### 31.11. "Having a vector index gives NoSQL causal consistency"

False. Vector indexes accelerate similarity search; consistency comes from separate replication and transaction mechanisms.

### 31.12. "All vector search uses cosine"

False. Dot product, L2, and other metrics carry different semantics and produce different results.

### 31.13. "A score of 0.85 means 85% probability of correctness"

False. Similarity scores are not calibrated probabilities.

### 31.14. "A new embedding model can be compared directly against an old one"

Not by default. Compatibility of vector space, dimensionality, and preprocessing must be verified.

### 31.15. "Having `updatedAt` proves which copy saw which"

False. Timestamps do not encode full causal history.

### 31.16. "DynamoDB/MongoDB replicate data, so they provide app-level version vectors automatically"

Do not assume that. Products define their own consistency, version/ETag/stream metadata, and conflict semantics; application version vectors require explicit protocol implementation if not provided natively.

### 31.17. "Removing an actor from a vector is harmless"

It can erase causal history, making branches look falsely concurrent or inverting dominance. Compaction requires safety proofs.

### 31.18. "Vector embeddings can serve as unique IDs"

False. Distinct objects can yield identical or near-identical embeddings; separate primary keys and identity rules are required.

---

## 32. Comparing Three Concepts Often Named "Version"

| Concept | Example | What It Protects |
| --- | --- | --- |
| **Scalar revision/ETag** | `revision: 18` | CAS / optimistic concurrency at an authority |
| **Causal version vector** | `{phone: 3, laptop: 1}` | Comparing multi-actor update histories |
| **Embedding model version** | `"notes-embed-v2"` | Identifying compatible embedding spaces |

A complex NoSQL system may need all three.

### 32.1. Scalar Revisions and Causal Vectors Complement Each Other

When a server receives an offline edit, it can use the causal vector to detect concurrency and then update the canonical document using a scalar CAS revision to prevent races between concurrent sync requests hitting the server.

### 32.2. Model Version Is Not Data Version

An unchanged document re-embedded with a new model gets a **new embedding model version** while keeping its **old content revision**. Do not emit a business edit event merely for a model upgrade.

### 32.3. Never Put Model Versions into a Vector Clock as an Actor

A model name is not a replica generating causal edits. Keep model versions separate; only **logical events from valid actors** belong in causal metadata per protocol.

---

## 33. Measuring and Operating Both Vector Types

### 33.1. Metrics for Sync and Conflicts

- Rate of edits detected as concurrent.
- Sibling version count per document/key.
- Conflict resolution latency.
- Offline device count and offline duration.
- Number of actor entries in causal metadata.
- Rate of retries / duplicate operations.
- Count of manual merges required.
- Detected conflict-related data-loss incidents.
- Log/change-stream sync lag.
- Writes rejected by CAS due to revision changes.

### 33.2. Metrics for Similarity Search

- Recall@K and precision on evaluation datasets.
- Query p50/p95/p99 latency.
- Embedding generation latency and cost.
- Vector index build/update lag.
- Percentage of documents whose embeddings match their current `contentRevision`.
- Distribution of similarity scores.
- Rate of zero or invalid vectors.
- Metadata filter selectivity and results filtered out by ACLs.
- Index storage and memory usage.
- Model-version distribution within the same index.

### 33.3. Shared Metric Names with Different Meanings

`lag` can refer to:

- Sync lag: causal events not yet delivered to replicas/devices.
- Index lag: embeddings not yet updated to the latest content revision.

The two lags are not interchangeable. A note may be synced between A and B yet missing from search, or indexed while still holding unresolved conflicts.

### 33.4. Alerts Must Align with Business Impact

- Growing conflict backlogs leave users staring at unmerged versions.
- Embedding lag causes search to return stale content.
- ACL revocation lag creates security risk and demands fail-closed or authoritative checks.

Never configure a generic "vector error" alert without knowing whether the failure is in **causal metadata or the search index**.

---

## 34. Designing Tests for Each Goal

### 34.1. Testing Version Vectors

Create three actors A, B, and C and run sequences:

1. A edits without receiving B.
2. B edits without receiving A.
3. Compare: concurrent.
4. Server reads both, resolves, and emits a covering context.
5. C receives the resolved version and edits further.
6. Compare C's vector against both old branches.

Properties to verify:

- Dominance holds accurately when causality exists and metadata propagates properly.
- Concurrency holds when neither branch encompasses the other.
- Join is commutative, associative, and idempotent.
- Missing actors are handled consistently.
- Duplicate deliveries do not create new causal edits.
- Actor restarts/rejoins never reuse stale counters improperly.

### 34.2. Testing Similarity Search

Build a corpus containing:

- Sentences phrased differently with the same meaning.
- Sentences sharing keywords with different meanings.
- Multilingual cases if required by the product.
- Vectors with differing norms if the metric is norm-sensitive.
- Multiple tenants.
- Recently edited or deleted documents.
- Dual v1/v2 model content if migrations occur.

Evaluate:

- Recall@K and ranking quality.
- Latency/cost across values of K.
- ANN vs. exact scan on test sets.
- Filtering/ACL impact on recall.
- Index freshness after updates.
- Protection against stale jobs overwriting newer embeddings.

### 34.3. Never Evaluate Version Clocks Using Recall@K

A test claiming "95% version-vector similarity" proves nothing about causal order. Likewise, passing `dominates()` unit tests proves nothing about semantic search quality.

---

## 35. Practice Exercises

### Exercise 1 — Identifying Vectors

Classify:

```text
X = {"node-A": 4, "node-B": 2}
Y = [0.14, -0.73, 0.28, 0.09]
Z = {"revision": 19}
```

**Hint:** X is causal version metadata; Y is a numeric feature vector; Z is a scalar revision, not a version vector.

### Exercise 2 — Dominance

Given:

```text
V = {A:2,B:1}
W = {A:3,B:1}
```

Which vector dominates?

**Hint:** W, because no dimension is smaller than V and dimension A is strictly greater.

### Exercise 3 — Concurrent

Given:

```text
V = {A:4,B:1}
W = {A:3,B:2}
```

What can be concluded?

**Hint:** Concurrent under partial order.

### Exercise 4 — Equal Sums

```text
V = {A:3,B:1}
W = {A:2,B:2}
```

Both sum to 4. Are the two vectors equal?

**Hint:** No; they are concurrent.

### Exercise 5 — Merging Contexts

Compute:

\[
\{A:4,B:1,C:0\}\sqcup\{A:3,B:2,C:5\}.
\]

**Hint:** `{A:4,B:2,C:5}`.

### Exercise 6 — Post-Merge Event

After A observes context `{A:4,B:2,C:5}` and creates a new event, what is the vector in the simple model?

**Hint:** `{A:5,B:2,C:5}`.

### Exercise 7 — Missing Actor

Compare `{A:1}` against `{A:1,B:1}` when missing actors default to 0.

**Hint:** The vector with `B=1` dominates.

### Exercise 8 — Wall Clock

A edits at 10:00 by A's clock; B edits at 10:02 by B's clock while both are offline.

**Question:** Can you conclude B knew about A's edit?

**Hint:** No. Timestamps do not carry full causal context.

### Exercise 9 — Payload Merge

A edits `title` and B edits `body` from the same base, yielding concurrent vectors.

**Question:** Can they be merged?

**Hint:** Yes, if suitable base/patch semantics exist; version vectors only signal concurrency.

### Exercise 10 — Inventory

Two devices sell the last item offline, yielding concurrent vectors.

**Question:** Does joining with max preserve the inventory invariant?

**Hint:** No. An authority/reservation protocol is required to protect inventory.

### Exercise 11 — Scalar Revision

Two requests edit a document at `revision=7`; only one CAS succeeds to reach 8.

**Question:** What did scalar revision solve, and what does it miss for offline multi-actor edits?

**Hint:** Prevents lost updates at the authority; does not represent independent offline causal history.

### Exercise 12 — Dotted Versions

A server receives multiple independent edits from clients unaware of each other. Why is a single server counter insufficient?

**Hint:** You must separate the individual event from the known causal context.

### Exercise 13 — Hand-Calculating Cosine

Given `q=(1,0)`, `A=(0.6,0.8)`, `B=(0,1)`. Compute cosine similarity.

**Hint:** `A=0.6`, `B=0`; A is closer.

### Exercise 14 — Dot Product vs. Cosine

Given `q=(1,0)`, `A=(0.8,0.6)`, `B=(10,10)`.

**Question:** Can dot product and cosine pick different winners?

**Hint:** Dot selects B; cosine selects A.

### Exercise 15 — Zero Vector

Why can't cosine be computed with `[0,0,0]`?

**Hint:** Zero norm makes the denominator zero.

### Exercise 16 — Embedding Dimensions

An index is built for 384-dimensional vectors, and a client sends a 768-dimensional query.

**Question:** Can you simply slice the first 384 values?

**Hint:** No; compatible model, dimensions, and index are required.

### Exercise 17 — ANN vs. Exact

Why can ANN fail to return the exact global top-K?

**Hint:** It trades recall to lower latency, memory, and traversal cost.

### Exercise 18 — Similarity Scores

Does a score of `0.92` mean a 92% probability the document is relevant?

**Hint:** Not without calibration and metric definition.

### Exercise 19 — Nearby Embeddings

Two notes with different IDs have embedding cosine `= 0.98`. Can the documents be merged automatically?

**Hint:** No. Semantic similarity proves neither shared entity identity nor shared history.

### Exercise 20 — Distant Embeddings

A note before and after an edit has very distant embeddings. Are they two concurrent branches?

**Hint:** Cannot be inferred. It could be two sequential edits by the same actor.

### Exercise 21 — Stale Embedding Job

A worker for rev18 finishes after the worker for rev19. Which guard prevents embedding regression?

**Hint:** Check source revision / model version and apply CAS at the vector store.

### Exercise 22 — Model Upgrade

Note content is unchanged, while the model upgrades from v1 to v2.

**Question:** Should `causalVersion` increment for this?

**Hint:** Not automatically. This changes search representation, not business content.

### Exercise 23 — Multi-Tenancy

Vector search returns nearest results from tenant B to a user in tenant A.

**Question:** What must be done?

**Hint:** Enforce tenant/ACL filters and read-time authorization, not just ranking.

### Exercise 24 — Deleting Notes

A document is deleted from the canonical DB while the ANN index still surfaces it.

**Question:** What is the risk?

**Hint:** Stale search and potential data/ACL leaks; apply suppression and index cleanup.

### Exercise 25 — API Design

Propose payloads for `POST /notes/{id}/sync` and `POST /notes/search`. Which fields handle causal conflicts, and which handle semantic ranking?

**Hint:** Sync carries operation and base causal context; search carries query, filters, model, and topK.

### Exercise 26 — Testing

List five tests for version vectors and five tests for embedding retrieval, explaining why they cannot share a single metric.

**Hint:** Version tests check dominance/concurrency/join; search tests check Recall@K/latency/model/index/ACLs.

### Exercise 27 — End-to-End Scenario

A notes app has two offline clients editing the same title; the server retains siblings. Once the user chooses one copy, the system re-embeds and updates the index.

**Question:** What is a safe execution sequence?

**Hint:** Resolve conflict with causal context → canonical revision → durable event → embed with model → CAS revision → publish to index, with auth and freshness gates.

### Exercise 28 — Stating Limitations

A team proposes taking the cosine between two version vectors because "both are vectors." Give at least three concise reasons not to.

**Hint:** Cosine ignores dominance, dimensions are actor counters, and identical directions can span hundreds of distinct events.

---

## 36. Decision Process: When to Use Which Kind of Vector?

### Phase A — Identify the Question

1. Need to know **which version preceded or saw another**? Look at causal/version metadata.
2. Need to know **which content is semantically closest**? Look at embeddings and similarity metrics.
3. Need to prevent overwrites when concurrent server requests edit one document? Look at CAS revisions / ETags.
4. Need to read from a replica/source that is fresh enough? Look at the engine's read consistency, session, or commit watermark.
5. Need to arbitrate two actions on a single finite resource? Look at transactions, guards, or reservations—not metadata alone.

### Phase B — Data Design

6. Name fields clearly: `causalVersion`, `contentRevision`, `embedding`, `embeddingModel`, `embeddingSourceRevision`.
7. Define actor identities, increment/merge rules, and concurrency handling for version vectors.
8. Define model, dimensionality, metric, and filters for embeddings.
9. Specify how causal metadata and embeddings are persisted, compacted, and deleted.
10. Never mix data across tenants or incompatible model spaces.

### Phase C — Correctness Safeguards

11. Detect concurrency via partial-order comparisons, never via similarity scores.
12. Resolve payloads using appropriate rules, CRDTs, transactions, or manual resolution—never just `max` counters.
13. Use scalar CAS where canonical state commits to prevent races.
14. Generate embeddings from **accepted content revisions**.
15. Tag model + revision and block stale workers from overwriting newer vectors.
16. Enforce read permissions/ACLs at query and canonical reads rather than trusting index freshness.
17. Protect resource invariants separately: uniqueness, quotas, inventory, payments.

### Phase D — Measurement and Operations

18. Test concurrent offline branches, duplicates, and actor rejoins.
19. Test Top-K quality, latency, and ANN recall.
20. Monitor conflict backlogs and embedding index lag **separately**.
21. Plan embedding model/index migrations without breaking search.
22. Maintain procedures to rebuild indexes from canonical sources/outboxes.
23. Enforce data-deletion policies across both canonical stores and vector indexes.
24. Document consistency and freshness SLOs for both search and sync APIs.

### Final Decision Matrix

| Requirement | Appropriate Tool | Never Substitute With |
| --- | --- | --- |
| Know if two offline edits are concurrent | Version vector / causal metadata | Cosine, dot, ANN |
| Know which update observed another | Version vector / vector clock per protocol | Standalone timestamps |
| Merge causal contexts | Component-wise max in vector model | Averaging embeddings |
| Resolve payload conflicts | CRDT / merge policy / manual / authority | Metadata join alone |
| CAS a record at one authority | Scalar revision / ETag / condition | Embedding similarity |
| Find items semantically close to query | Embedding + metric + kNN/ANN | Version vector |
| Filter search by tenant/permissions | Metadata filters + authorization | Similarity score |
| Know if embeddings caught up to content | Source revision + model version + index watermark | Raw causal vector |
| Prevent double-booking / negative quotas | Conditional writes / transactions / escrow | Any vector type alone |
| Offline sync + semantic search in one app | Use **both vector types**, each in its proper role | One overloaded `vector` field |

**Conclusion:** **Version vectors** describe **causal knowledge across updates**: per-actor counters, partial-order comparisons, and detecting concurrent branches. **Similarity search vectors** represent **content features**: real-valued coordinates, cosine/dot/L2 metrics, and Top-K retrieval via kNN/ANN. They can coexist inside one NoSQL document, yet they never substitute for each other. A sound system **compares versions with causal metadata, resolves conflicts by business rules, searches with embeddings**, and binds every embedding to the exact revision and model that produced it. Never let a similarity score dictate update history, and never let a version vector decide which documents share the closest meaning.
