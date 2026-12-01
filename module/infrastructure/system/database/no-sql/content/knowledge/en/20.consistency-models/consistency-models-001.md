# Consistency Is the Set of Observable Read/Write Histories

A common question when learning NoSQL databases is: **“Is this system strongly consistent or eventually consistent?”**. If we only answer “reads always see fresh data” or “reads may be slightly stale,” we are only describing intuition—not precisely describing **which behaviors the system is allowed to return** when multiple clients read and write concurrently.

A more rigorous way of thinking is:

> **A consistency model defines the set of read/write operation histories that clients are allowed to observe.** A history outside that set violates the model; a history inside that set is permitted behavior, even if it differs from a user's intuitive expectation.

This is the core focus of the lesson **“Consistency Is the Set of Observable Read/Write Histories”** in the **Consistency Models** chapter of the **NoSQL Database** module.

For example, suppose key `x` is initially `0`. Client A writes `x = 1` and receives a success response, and only then does Client B start reading `x`:

~~~text
Time ─────────────────────────────────────────────────────>

Client A: WRITE x=1 ─────── OK
                              |
Client B:                     |── READ x ───> 0
~~~

A system guaranteeing **linearizability for key x** must not return `0` on this read by B if no other valid operation set `x` back to `0`. However, a system with **eventual consistency** may let B read from a lagging replica and return `0` during synchronization, provided the model's convergence conditions are eventually satisfied.

From **the same history**, we can classify models, pinpoint bugs, write tests, and choose an appropriate read path for the application. This lesson walks from basic history notation to linearizability, sequential consistency, causal consistency, eventual consistency, session guarantees, and interactions with transactions.

## 1. Why Start with Histories Instead of Product Names?

A distributed database might look like this:

~~~text
Client A ───> Node P (primary/leader)
                      |
                 replication
                      |
Client B ───> Node R (replica/follower)
~~~

A writes a value at P; the change takes some time to reach R. If B reads from R too early, B may receive an old value.

However, simply knowing “the system uses asynchronous replication” does not answer everything:

- Is B allowed to read stale data **after A has received an ACK**?
- Is B allowed to read a **new value and then read an old value** when switching replicas?
- Is A itself guaranteed to read back and see **its own write**?
- If A writes `x = 1` and then `y = 1`, can B observe `y = 1` while `x = 0`?
- If two clients write concurrently, must all clients observe **the same order**?
- If no new writes arrive, is the system allowed to keep replicas divergent forever?

Each question corresponds to **a constraint on observable histories**.

A consistency model does not merely slap a label onto a database. It must specify:

1. **The object** being protected: a single key, a document, a set of keys, or a transaction.
2. **The operations** covered by the model: `read`, `write`, `compareAndSet`, `delete`, transaction commit…
3. **The ordering relations** that must be respected: per-client order, real-time order, causal order…
4. **Valid read results** corresponding to state and writes.
5. **Assumptions** about failures, network, replicas, sessions, and when operations complete.

Without these details, a marketing claim of “strongly consistent” can be misleading when applied to a specific read path.

## 2. What Is a *History*?

Consider a key `balance` initially equal to `100`. Two clients execute operations:

~~~text
Client A: write(balance, 80) → OK
Client B: read(balance)      → 80
~~~

To analyze accurately, we need to record **when each call starts and when its result is returned**. An operation is not just “a row was updated”; it is an **active time interval**.

### 2.1. Invocation and Response

An operation typically consists of:

- **Invocation:** the client calls `write(x, 1)` or `read(x)`.
- **Response:** the server returns `OK`, a value, an error, a timeout, or another defined outcome.

Simple notation:

~~~text
invoke_A(write, x=1)
return_A(OK)
invoke_B(read, x)
return_B(1)
~~~

A **history H** is a sequence of invocation/response events, along with client identifiers and the objects involved.

For example:

~~~text
H1:
  A: inv write(x,1)
  A: ret OK
  B: inv read(x)
  B: ret 1
~~~

Unlike:

~~~text
H2:
  A: inv write(x,1)
  B: inv read(x)
  B: ret 0
  A: ret OK
~~~

In H2, read operation B **overlaps in time** with write operation A. If the model requires linearizability, B can still read `0` because we can place the read's effective point before the write's effective point within the overlapping intervals.

### 2.2. Completed Operations and Pending Operations

A call that has an invocation without a response yet is called a **pending operation**.

~~~text
Client A: write(x,1) ────────── ?
Client B:        read(x) ───> 1
~~~

Client A timing out does not mean the write definitely failed. The DBMS may have processed the write while the ACK was lost. When analyzing a history, pending operations must be handled according to the rules of the model and checking method; you cannot arbitrarily treat every timeout as a write that never happened.

**This is also why retries need idempotency**, even though the focus of this lesson is consistency models.

## 3. Three Important Orders in a History

When classifying histories, three types of relations must be separated.

### 3.1. Program Order — Order Within a Single Client

A client executes sequentially:

~~~text
Client A:
  write(x,1) → OK
  write(y,1) → OK
~~~

**Program order** requires A's first operation to precede A's second operation in that client's own execution order.

If code issues multiple overlapping asynchronous requests, you must look at **the order in which the application actually issues calls**, rather than assuming all process activity has a single total sequential order.

### 3.2. Real-Time Order — Non-Overlapping Order

If operation A completes **before** operation B begins:

~~~text
A: [ write x=1 ] OK
                      B: [ read x ] → ?
~~~

then we say A **precedes B in real time**.

Notation:

\[
A \prec_{rt} B
\]

Here `rt` stands for *real time*. This relation is stronger than A and B merely having “close” timestamps: it is based on two **non-overlapping** operation intervals.

If A and B overlap, real-time order **does not force** A before B or vice versa from those two intervals alone.

### 3.3. Causal Order — Cause-and-Effect Order

The causal (*happens-before*) relation can be formed by:

1. Operation order within the same client.
2. A client **reading the result** of a write and then performing an operation that depends on that result.
3. Transitive closure of those dependencies.

Example:

~~~text
Client A: write(order.status = PAID)
                |
                | B reads PAID
                v
Client B: read(order.status) = PAID
          write(notification.status = READY)
~~~

B's write `notification.status = READY` **causally depends** on A's write `PAID`, because B only executes it after reading `PAID`.

Causal relationships can exist **even when the two operations come from different machines**, and they do not necessarily require tightly synchronized physical clocks.

**Do not confuse causal order with “happened earlier on a wall clock.”** Two writes from two independent clients may have different timestamps yet carry no dependency information; they can still be **causally concurrent**.

## 4. Value Validity vs. Ordering Validity

Suppose register `x` starts at 0. We only allow:

~~~text
write(x,v) : replaces the current value of x with v
read(x)    : returns the current value of x
~~~

Under the sequential specification:

~~~text
write(x,1)
read(x)    → 1
write(x,2)
read(x)    → 2
~~~

is a valid schedule.

However:

~~~text
write(x,1)
read(x)    → 7
~~~

is invalid **if there was no write of 7 or other valid state source**, no matter how stale the consistency model allows reads to be. Eventual consistency **does not mean clients may receive arbitrary values that do not originate from a valid update history**.

### A History Can Be Valid Under One Model and Invalid Under Another

~~~text
Initially x=0
A: write(x,1) → OK
B: read(x)    → 0
~~~

In the case where B starts **after** A completes:

- **Linearizability:** not allowed, because it violates real-time order.
- **Sequential consistency:** may be allowed, because B reading 0 can be ordered before A writing 1 in a sequential order that preserves each client's own order.
- **Eventual consistency:** may be allowed while replicas have not caught up yet, provided convergence conditions are met later.

This is the most important reason to express consistency via **sets of permitted histories**, rather than using “strong/weak” without stating the rules.

## 5. Notation for a Set of Permitted Histories

Let:

\[
\mathcal{H}
\]

be the set of all histories conceivable under the operation specification. A consistency model `M` selects a subset:

\[
\mathcal{H}_M \subseteq \mathcal{H}
\]

A system satisfies `M` within its promised scope if **every real history the system can produce under those conditions belongs to** `\mathcal{H}_M`.

For example:

~~~text
Set of all expressible histories
┌─────────────────────────────────────────────────────┐
│                                                     │
│   Valid histories for a weaker model                │
│   ┌─────────────────────────────────────────────┐   │
│   │                                             │   │
│   │   Valid histories for a stronger model      │   │
│   │   ┌─────────────────────────────────────┐   │   │
│   │   │                                     │   │   │
│   │   └─────────────────────────────────────┘   │   │
│   └─────────────────────────────────────────────┘   │
└─────────────────────────────────────────────────────┘
~~~

A model with **more constraints** generally permits **fewer histories**.

If `M1` is strictly stronger than `M2` under the same scope and object specification, we can picture:

\[
\mathcal{H}_{M1}\subseteq\mathcal{H}_{M2}
\]

However, **not every pair of models can be lined up on a single axis from strong to weak**. One model may preserve session order without preserving a transactional property; another may guarantee atomic visibility across multiple keys while permitting stale reads. They can be **incomparable directly** when guarantees lie along different dimensions.

## 6. Linearizability: Must Respect Real Time

**Linearizability** is typically stated for operations on an object such as a register, map, counter, or key-value operation. A history is linearizable if its operations can be arranged into **a valid sequential order** such that:

1. Each operation takes effect as if it occurred at **a single point** between its invocation and response.
2. That sequential order **respects the real-time order** of non-overlapping operations.
3. Each operation's result satisfies the object's sequential specification.

The hypothetical point within an operation's interval is called the **linearization point**. We do not need to know which exact CPU instruction executed that point; what matters is that **a valid ordering exists**.

### 6.1. Linearizable Example

~~~text
Initially x=0

Time ──────────────────────────────────────────>
A: [------ write(x,1) ------] OK
B:                              [-- read(x) --] 1
~~~

We can order:

~~~text
write(x,1) ; read(x)=1
~~~

and both the values and real-time order match.

### 6.2. Example Violating Linearizability

~~~text
Initially x=0

A: [------ write(x,1) ------] OK
B:                              [-- read(x) --] 0
~~~

The write completed before the read started, so the write must precede the read in any sequential schedule. For a register with no other writes, reading `0` **cannot be explained by any linearizable order**.

### 6.3. Overlapping Operations Can Have Multiple Valid Results

~~~text
Initially x=0

A: [------ write(x,1) --------] OK
B:        [--- read(x) ---] 0
~~~

Because the two intervals overlap, we can choose the order:

~~~text
read(x)=0 ; write(x,1)
~~~

to explain the history, so reading 0 **can be valid**.

If B returns 1 in that overlapping history, we can likewise choose:

~~~text
write(x,1) ; read(x)=1
~~~

and that result can also be valid.

**Linearizability does not mean a read overlapping a write must see the new value.** It requires that a sequential order exists that satisfies the real-time constraints.

## 7. When Is Linearizability Useful?

Operations that require a decision “right at the moment of acceptance” are typical candidates:

- Checking and claiming a unique username.
- Compare-and-set on a version/token.
- Issuing a unique sequence number.
- Updating a tightly bounded quota counter.
- Changing the state of an exclusive resource held by only one owner.

However, **a linearizable single key is not enough to make a multi-key operation atomic**.

For example:

~~~text
inventory:SKU-1.available = 5
reservation:R-1           = NOT_FOUND
~~~

If the application must both decrement inventory and create a reservation, **separate** per-key linearizability does not prevent a state like:

~~~text
available = 2
reservation:R-1 = NOT_FOUND
~~~

from being observed by a client between **two separate write operations**. To make them commit together, you need an appropriate transaction or aggregate boundary.

A consistency specification must always state **the object and scope**: per-key, per-document, a batch, a collection, or an entire transaction.

## 8. Sequential Consistency: A Common Order Without Cross-Client Real-Time Constraints

**Sequential consistency** requires the existence of **a single common sequential order** of operations that:

1. Respects the **program order** of each client.
2. Makes every read return a value consistent with the state in that common order.

Unlike linearizability, sequential consistency **does not require respecting real-time order between independent clients**.

### 8.1. History Valid Under Sequential Consistency but Not Linearizability

~~~text
Initially x=0

A: write(x,1) → OK
                      B: read(x) → 0
~~~

In real time, B reads after A has finished writing. Linearizability forbids the stale read. But if no program-order relation couples A and B, sequential consistency can explain the history with:

~~~text
Hypothetical sequential order:

1. B: read(x) → 0
2. A: write(x,1) → OK
~~~

That order **differs from real-time order**, yet still respects A's and B's individual program orders.

### 8.2. Why Sequential Does Not Mean “Read Anything”

Suppose a single client executes:

~~~text
A:
  write(x,1) → OK
  read(x)    → 0
~~~

If there is no other writer, there is no sequential order keeping A's `write` before A's `read` in which `read` returns `0`. This history **violates sequential consistency**.

In other words, sequential consistency imposes real constraints; it simply **does not require preserving cross-client real-time order**.

### Comparison Table

| Question | Linearizability | Sequential consistency |
| --- | --- | --- |
| Is there a valid sequential order? | Yes | Yes |
| Respects program order? | Yes for sequential operations | Yes |
| Respects real-time order across clients? | **Yes** | **Not required** |
| Can B reading x=0 after A finishes writing x=1 be valid? | **No** if no other valid write occurred | **Possibly** |
| Can a client write x=1 and then itself read x=0? | No in the no-other-write example | No in that example |

We have:

\[
\mathcal{H}_{linearizable}\subseteq\mathcal{H}_{sequential}
\]

for the same objects and corresponding applicable semantics.

## 9. Causal Consistency: Preserving Cause-and-Effect Dependencies

**Causal consistency** focuses on ensuring that **causally related** operations are observed in a consistent order. Writes that are **independent and causally concurrent** may be seen by different clients in different orders, depending on the model/implementation.

### 9.1. Causal Example

Client A:

~~~text
W1: write(order:O-1.status = PAID)
W2: write(notification:O-1 = READY)
~~~

If W2 executes after W1 in the same sequential program, there is a relation:

\[
W1 \rightarrow W2
\]

Client B reads the notification `READY`, then reads the order. A history like:

~~~text
B: read(notification) → READY
B: read(order.status) → PENDING
~~~

can be a sign of **violating causal visibility** if B's read session guarantees causal consistency across the two keys, the `READY` version depends on `PAID`, and no subsequent valid write reverted the order back to `PENDING`.

If a system only provides eventual consistency independently per key, a replica may replicate the notification before the order and temporarily produce this observation.

### 9.2. Causality Is Not Just Same-Client Writes

~~~text
Client A: write(x=1)
                  |
                  v
Client B: read(x)=1
          write(y=1)
~~~

B's write `y=1` depends on B having read A's `x=1`. Even though the two writers are on different machines, `x=1` must be treated as a cause of `y=1` when expressing a causal model.

This relation can be propagated via **session context, logical clocks, version vectors, or metadata** depending on the system; it does not require perfectly synchronized physical timestamps.

### 9.3. Independent Writes Can Be Seen in Different Orders

~~~text
Client A: write(x=1)
Client B: write(y=1)
~~~

There is no evidence A saw B's result or vice versa. The two writes can be **causally concurrent**.

A causal system may allow:

~~~text
Client C sees x=1 first, while y is still =0
Client D sees y=1 first, while x is still =0
~~~

as long as defined causal/session guarantees are not violated. Causal consistency **does not force every client to agree on a single total order for all independent writes** the way sequential consistency does.

## 10. A History Acceptable Under Causal Consistency but Not Sequential Consistency

To see the difference clearly, use two keys `x` and `y`, both initially 0:

~~~text
Client A: write(x,1) → OK
Client B: write(y,1) → OK

Client C:
  read(x) → 1
  read(y) → 0

Client D:
  read(y) → 1
  read(x) → 0
~~~

Suppose A's and B's writes are **causally unrelated**; this illustrates replicas propagating updates in different orders.

To explain this with **one common sequential order**, we would need:

~~~text
From Client C:
  write(x=1) must precede C.read(x=1)
  C.read(x=1) precedes C.read(y=0)
  C.read(y=0) must precede write(y=1)

Therefore: write(x=1) precedes write(y=1)
~~~

Meanwhile from Client D:

~~~text
write(y=1) precedes D.read(y=1)
D.read(y=1) precedes D.read(x=0)
D.read(x=0) precedes write(x=1)

Therefore: write(y=1) precedes write(x=1)
~~~

The two inferred orders **contradict each other**, so no single common sequential order can satisfy both clients.

Yet because the two writes are causally independent, causal clients may temporarily observe them in **two different orders**, if the system provides the corresponding guarantees and execution schedule.

This is how histories distinguish models:

- **Sequential consistency:** one total order shared as a common explanation across all clients.
- **Causal consistency:** respects causal dependencies, without forcing one global order on all independent writes.

## 11. Eventual Consistency: Allows Lag, Requires Convergence Under Suitable Conditions

**Eventual consistency** is commonly described as: if no new updates occur and synchronization/recovery conditions are met, replicas will eventually **converge** to a consistent state.

Example:

~~~text
             WRITE x=1
                 |
                 v
Primary P: x=1 ------------------------------->
                 \ 
                  \ replication delay
                   \__________________________
                                              \
Replica R: x=0 ───────────────> x=1 -----------> 

Client B reads R:
  right after write → may receive 0
  after R catches up → receives 1
~~~

This is the intuition behind eventual consistency: **before convergence completes, stale state can be read**.

### What Eventual Consistency Does Not Promise by Itself

If only a general eventual guarantee is provided, it usually **does not automatically promise**:

- Immediately after a writer receives an ACK, all replicas already see the new value.
- A client switching replicas will always read a value **no older than its previous read**.
- A client is guaranteed to read its own write immediately.
- Two business-related keys are observed in an atomic snapshot.
- Convergence time has a fixed upper bound like 10 ms or 1 second.
- There are no conflicts between concurrent writes; the engine must have appropriate conflict resolution.

Depending on the system, eventual consistency may be paired with stronger guarantees such as session consistency, causal delivery, or bounded staleness conditions.

### “Eventually” Requires Progress Assumptions

If the network stays partitioned forever or a replica never receives updates, replicas cannot be expected to converge regardless of real-world conditions. An eventual consistency statement makes sense under conditions such as:

- No new writes occur during the observation window.
- Necessary replicas remain able to communicate.
- Synchronization/repair mechanisms continue executing fairly.
- Conflict resolution has rules that drive the system toward a converged state.

**Eventual does not mean “will converge even if the network and processes stay down forever.”**

### Safety and Liveness

Linearizability imposes **safety** constraints: a single read returning out of order after a completed write can be finite evidence of a violation.

Eventual convergence also involves **liveness/progress** properties: replicas must reach convergence in the future when appropriate conditions hold. A few seconds of stale reads is **not enough** to prove eventual consistency is violated without knowing the deadline or environment assumptions.

This is why testing eventual consistency differs from finding a short history violating linearizability.

## 12. Eventual Consistency Does Not Mean a Simple “Strong/Weak” Linear Scale

Consider two kinds of guarantees:

**Guarantee A:** replicas eventually converge, but during catch-up synchronization a client may see `x=1` and then `x=0`.

**Guarantee B:** a client always sees reads that do not go backward within a session, though the system may still take time to update all replicas.

B is better than A along the **monotonic reads** dimension, yet B still does not necessarily provide linearizability or a time-bounded convergence guarantee.

Similarly, one system may guarantee **atomic visibility of a multi-key transaction** while allowing reads from an old snapshot; another may offer linearizable point reads per key without multi-key atomic snapshots.

Therefore:

> **A consistency model is a set of conditions on histories, often multi-dimensional; it is not a single slider from “strong” to “weak.”**

To compare two systems, you must hold fixed **the same operation specification, the same key/transaction scope, and the same failure model**.

## 13. Session Guarantees: Protecting a Single User's Experience

In web/mobile applications, a user's requests may pass through multiple backend instances or replicas within one session. Four guarantees are commonly used to describe session-level consistency:

| Guarantee | What Must Hold | Example |
| --- | --- | --- |
| **Read-your-writes (RYW)** | After a successful write, the session reads back the effect of its write or a newer compatible state | Updating an avatar and refreshing still shows the new image |
| **Monotonic reads** | A session never sees data history move backward | Once `SHIPPED` is observed, it does not revert to `PENDING` just from switching replicas |
| **Monotonic writes** | Consecutive writes from the same session are applied in a consistent order | Writing a new title then updating description does not invert dependent effects |
| **Writes-follow-reads** | A write after a read is ordered/applied consistently with the changes observed by the session | Reading document version 7 and then posting a comment that depends on that version |

These concepts are **composable guarantees**, not something every DBMS provides simultaneously by default.

### 13.1. Read-Your-Writes

~~~text
Client A:
  write(profile.name="An Nguyen") → OK
  read(profile.name) → "An"
~~~

If no other valid write intervened, this violates RYW in a session claiming RYW.

Solutions vary by system:

- Reading from the leader/primary after a write.
- Using a session token or version bookmark requiring the replica to have caught up.
- Sticky routing to an appropriate replica within the session.
- Returning UI state only after receiving the required acknowledgment.

**Reading from the same API process** does not guarantee RYW if that process hits a different replica on each request.

### 13.2. Monotonic Reads

~~~text
Client A:
  read(order.status) → SHIPPED
  read(order.status) → PAID
~~~

If no valid operation transitioned the state back to `PAID`, the user is seeing data **go backward**. An application claiming monotonic reads must not allow this history within the same session, even when replicas synchronize at different speeds.

### 13.3. Monotonic Writes

~~~text
Client A:
  write(document.version=2)
  write(document.version=3)
~~~

A's updates must be applied in a guaranteed order; a replica receiving version 3 and then getting overwritten by an older version 2 write can violate this if the system does not handle versions/ordering.

### 13.4. Writes-Follow-Reads

~~~text
Client A:
  read(task.status) → APPROVED
  write(invoice.ready) → true
~~~

Writing `invoice.ready=true` depends on A having observed `task.status=APPROVED`. The writes-follow-reads guarantee prevents dropping causal relationships established by prior reads.

## 14. How Do Causal Consistency and Session Consistency Relate?

Session guarantees can combine to build a model grounded in causal order.

Example:

~~~text
Writer A:
  W1: publish(article)

Reader B:
  R1: read(article) = published
  W2: addComment(article)

Reader C:
  R2: read(comment) = visible
  R3: read(article) = missing
~~~

If the comment was created **because** B saw the article published, observing the comment without seeing the article can violate causal visibility. When choosing a model, ask **how clients' session contexts are propagated** across services and replicas.

This explains why a system may need:

- A token representing the observed version.
- Causal dependency context attached to requests.
- A mechanism to serve reads only once the replica is fresh enough.
- Metadata ensuring causal delivery in proper order.

Not every application needs complex metadata. If all requests go through a leader with appropriate guarantees, the requirement may be met via a simpler path with different availability/latency trade-offs.

## 15. Bounded Staleness: Allowing Staleness, but Up to What Limit?

Another model is **bounded staleness**: permitting stale data within a clearly defined bound.

The bound can be expressed by:

- **Time:** results must not lag behind completed writes by more than `Δ` seconds under defined semantics.
- **Version count:** data must not fall behind a reference state by more than `k` updates.
- **Session watermark:** reads must reach at least the version the client has already observed.

Example requirement:

~~~text
The dashboard only needs statistics that are at most 5 seconds stale.
~~~

That is a **measurable freshness contract**, rather than merely saying “eventually consistent.”

### Why Must the Bound Be Stated Explicitly?

Replication normally having an average lag of 100 ms does not mean it **guarantees** results are always less than 5 seconds stale. Under congestion or network partitions, lag can grow significantly.

To promise bounded staleness, a system needs mechanisms to:

- Track reliable version/timestamp watermarks.
- Reject, wait, or reroute reads when a replica is too stale.
- Document under which failure conditions the bound holds.
- Measure and alert when the bound cannot be met.

**Observed replication lag SLOs** differ from a model's **enforced consistency guarantee**.

## 16. Single-Key Consistency vs. Multi-Key Atomic Visibility

Suppose an application transfers funds across two records:

~~~text
wallet:A.balance = 1000
wallet:B.balance = 500
total = 1500
~~~

The application wants to transfer 200:

~~~text
wallet:A.balance = 800
wallet:B.balance = 700
~~~

If two separate writes are issued:

~~~text
T1: write(wallet:A.balance,800)
T2: read(A)=800; read(B)=500
T3: write(wallet:B.balance,700)
~~~

Each individual key read can be **linearizable** in real-time order, yet the pair of results at T2 still sums to `1300` — an intermediate state **unacceptable if the business logic requires an atomic transfer**.

The root cause is not that per-key linearizability failed. The cause is that **the entire transfer was not defined as a multi-key atomic transaction**.

### Transaction Atomicity Is Another Axis

If the transfer must be one unit:

~~~text
BEGIN TRANSACTION
  Debit A by 200 if sufficient
  Credit B by 200
  Insert ledger record
COMMIT
~~~

we must evaluate:

- Do all changes commit together?
- Does the transaction prevent lost updates / overspending?
- Do readers see a valid snapshot or can they see partial effects?
- How are committed results reflected to replicas / read models?

Claiming “strong key reads” does not automatically answer those questions.

## 17. ACID Consistency vs. Distributed System Consistency Models

The **C** in ACID and “consistency” in distributed models share the same word but ask different questions.

| Concept | Main Question |
| --- | --- |
| **ACID Consistency** | Does the transaction preserve schema constraints and declared invariants? |
| **Linearizability / causal / eventual consistency** | **Which read/write histories** can clients observe? |
| **Isolation / serializability** | Do concurrent transactions produce outcomes equivalent to a valid order? |
| **Durability** | After a commit ACK, which failures does the data survive? |

For example, each transaction updates a document accurately according to invariants, yet a client reads from a lagging replica and sees stale data. **ACID C at the source does not automatically make every replica linearizable**.

Conversely, a database with linearizable per-key reads/writes where the application writes `available=-5` due to missing input validation still breaks business invariants. **Linearizability does not inherently know inventory cannot be negative**.

### Avoid Using “Consistent” as a Substitute for a Concrete Contract

In design documents, instead of:

> “Data is always consistent.”

write:

> “Conditional updates on inventory execute atomically at the primary; requests receive success only when sufficient stock matches; the catalog screen may read from a read model lagging up to the agreed SLO.”

The second statement enables testing and operations because each component has a specific guarantee.

## 18. Transaction Serializability vs. Operation Linearizability

**Serializability** is a transaction isolation property: the outcome of concurrent transactions is equivalent to a valid **serial transaction schedule**.

**Linearizability** typically applies to single operations and enforces **real-time order** between operations.

When both serializable transactions and real-time order between transactions are required, we refer to **strict serializability**.

### Example of a Non-Serializable Transaction Schedule

A system requires at least one doctor on call at all times:

~~~text
Initially:
  doctorA.onCall = true
  doctorB.onCall = true
~~~

Two transactions:

~~~text
T1:
  read A=true, B=true
  write A=false

T2:
  read A=true, B=true
  write B=false
~~~

If both commit after reading an older snapshot, the outcome:

~~~text
A=false, B=false
~~~

violates the invariant even though T1 and T2 wrote to different documents. This is **write skew** under certain snapshot isolation models.

A system with **serializable transactions** must prevent this non-serializable schedule, for example by aborting one transaction or coordinating appropriately.

**Important:** per-key operation consistency and multi-key transaction isolation must not be conflated. When reading DBMS documentation, check both **read consistency** and **transaction isolation**.

## 19. How Does Replication Lag Create Stale-Read Histories?

A simple replicated system:

~~~text
                   write(x=1)
Client A ────────────────> Leader L
                            x=1
                             |
                            ACK
                             |
                     async replication
                             |
                             v
Client B ────────────────> Replica R
                            x=0 (not updated yet)
~~~

History:

~~~text
T1: A invokes write(x,1)
T2: L applies write
T3: A receives OK
T4: B invokes read(x) on R
T5: B receives 0
T6: R applies replication x=1
~~~

In this example with no other writes:

- B's read at T4–T5 **violates linearizability** on the key if the system promises that read route is linearizable.
- B's stale read can fit an **eventual consistency** model on a read replica.
- After T6, R can return 1 if no new updates or failures occur; that is convergence in this illustrative model.

### One System Can Support Multiple Read Paths

~~~text
GET key from leader    → may be designed with stronger guarantees
GET key from follower  → may allow stale reads
GET key via GSI/search → may use a separate asynchronous index
~~~

Do not claim “DBMS X is always linearizable” just because **one API** offers a strong read option. Specify:

- Where is the read served from?
- Is a transaction used?
- Is a session token required?
- What is the read concern / consistency level?
- Are indexes / read models updated synchronously?

## 20. What Quorum Reads/Writes Help With, and What They Do Not Automatically Guarantee

In a leaderless replication system, suppose a key has **N replicas**:

~~~text
N = 3
Write quorum W = 2
Read quorum  R = 2
~~~

We have:

\[
R+W>N
\]

This means any set of 2 replicas used for a read and any set of 2 replicas that ACKed a write **share at least one overlapping replica** in the simple set model.

Example:

~~~text
Replica A: x=1  (ACKed write)
Replica B: x=1  (ACKed write)
Replica C: x=0  (not caught up yet)

Read from B,C:
  B returns 1
  C returns 0
~~~

If the system has a suitable version-selection rule, a quorum read can discover the newer version on B. However, understand that:

- **Quorum intersection** increases the chance of observing an ACKed change.
- It **is not by itself proof of linearizability for the whole system**.

### Why R+W>N Alone Is Not Enough

You must also examine:

1. **Concurrent writes**: when two clients update the same key, how does the system determine order and conflicts?
2. **Versioning/metadata**: how is the truly newer valid version identified?
3. **Topology and membership**: is the set of N replicas stable, or are sloppy quorums / hinted handoffs used?
4. **Read repair and incomplete writes**: how can partially written states without full ACK become visible?
5. **Clock skew and timestamps**: if using LWW, timestamps from different nodes may yield an order that does not match real time.
6. **Fault model**: are there network partitions, failed replicas, leader changes, or replica replacements?

A system aiming for linearizable reads/writes also needs an **appropriate coordination protocol**, not just tuning numbers `R` and `W`. In a specific system, quorum settings may have specific consistency semantics; rely on real documentation and mechanisms rather than inferring from the inequality alone.

## 21. What Trade-Offs Do Network Partitions Introduce?

Suppose a cluster splits into two unreachable groups:

~~~text
  Group A                X                Group B
  replica 1           network             replica 2
  replica 3          partition
~~~

During the partition:

- One side may reject writes/reads by policy to preserve strong guarantees.
- One side may accept operations and deal with synchronization/conflicts later.
- Some operations may succeed and some may fail depending on quorum, leader, and topology.

A common saying is:

> “During a partition, choose consistency or availability.”

This is the intuition from **CAP**, but it must not be used to pigeonhole every DBMS into just one of two boxes “CP/AP” across every API. Guarantees depend on the operation, key scope, failure handling, and configuration. CAP is not synonymous with ACID Consistency, nor does it collapse all read/write histories into a one-dimensional table.

### Thinking in Terms of Histories

During a network partition, ask:

1. Are clients on both sides allowed to **write to the same key**?
2. If both write, can the system create **two conflicting histories**?
3. When connectivity recovers, how are conflicts resolved?
4. Before recovery, are reads allowed to return stale values?
5. Can an operation that already received an ACK be “made to disappear” by another write?

These questions test **the exact set of permitted histories**, which is far more useful than reading an AP/CP label.

## 22. Last-Write-Wins Does Not Mean a Unique Real-Time Order

Some systems resolve conflicts with **last-write-wins (LWW)** based on a chosen timestamp/version.

Example:

~~~text
Client A: write(profile.city = "Ha Noi")
Client B: write(profile.city = "Da Nang")
~~~

If the two writes are concurrent, one value wins under the LWW rule. But note the distinctions:

- **Last by timestamp** is not necessarily the write that finished last on a physical clock.
- A replica may temporarily return an older version until updated.
- LWW picks **one value**; it does not automatically merge both effects.

With a counter:

~~~text
A reads count=10 then writes count=11
B reads count=10 then writes count=11
~~~

LWW may store 11, even though two independent requests both meant +1 and the correct business result is 12. This is an application-level **lost update**, which is not fixed merely by changing replication metadata strategy.

Solutions may include atomic increment, compare-and-set, transactions, or a suitable mergeable data type such as a CRDT counter, depending on the invariant.

**The consistency model and operation semantics must go together.** If the operation is `set(value)`, two `set(11)` calls differ from two `increment(1)` calls.

## 23. When Can a History That Looks Like a “Stale Read” Still Be Linearizable?

Analyze two similar-looking histories:

### History A — Overlapping

~~~text
x=0

Time ───────────────────────────────────────────────>
Writer: [-------- write(x,1) ----------------] OK
Reader:       [------ read(x) ------] 0
~~~

Because the read overlaps with the write, **reading 0 can be valid** under linearizability if we place the read before the write in the linear order.

### History B — Non-Overlapping

~~~text
x=0

Time ───────────────────────────────────────────────>
Writer: [--- write(x,1) ---] OK
Reader:                         [--- read(x) ---] 0
~~~

This is a **violation** because the write finished before the read started.

**Key takeaway:** in testing, logging “read returned 0 after I sent write 1” is not enough. You must know **whether the write had already returned ACK before the read was invoked**, not just which command was initiated first.

## 24. Histories With Errors and Timeouts Must Be Read Carefully

Suppose:

~~~text
Client A:
  write(x,1) → timeout

Client B:
  read(x) → 1
~~~

There are at least two possibilities:

1. A's write executed, but the response was lost.
2. Another valid write produced `x=1`.

If no other write exists, B reading 1 is evidence A's write may have taken effect; however, **A's timeout does not by itself confirm success or failure**.

Conversely:

~~~text
Client A:
  write(x,1) → timeout
Client B:
  read(x) → 0
~~~

B reading 0 also does not prove A definitely failed if B is reading from a lagging replica or A's write has not completed yet.

### When Analyzing Linearizability

For pending operations, a history checker must examine whether pending operations can be **completed or discarded according to the definition's rules and evidence** to form a valid schedule. You should not automatically mark every timed-out operation as `write=failed`.

At the application layer, to prevent duplicate side effects:

- Use a stable `requestId` / idempotency key.
- Query committed state via an authoritative key.
- Retry with the same ID within protocol boundaries.
- Never generate a new request ID just because an ACK was lost.

This is the **unknown outcome** problem—distinct from defining a consistency model, yet critical for real recorded histories.

## 25. A History Often Involves Multiple Keys, Multiple Clients, and Multiple Sessions

A simple log file:

~~~json
[
  {
    "op": "write",
    "client": "A",
    "key": "x",
    "input": 1,
    "invocation": 10,
    "response": 20,
    "result": "OK"
  },
  {
    "op": "read",
    "client": "B",
    "key": "x",
    "invocation": 30,
    "response": 40,
    "result": 0
  }
]
~~~

The example above illustrates logical timestamps on **a single reliable test timeline**. In multi-machine systems, host-generated timestamps can suffer from clock skew, making real-time order reconstruction harder.

A useful history record should include:

| Field | Purpose |
| --- | --- |
| `operationId` | Pair the invocation and response of a single call |
| `clientId/sessionId` | Reconstruct program/session order |
| `key / transactionId` | Identify object scope |
| `operation type` | Read, write, CAS, transaction… |
| `arguments` | Written value, condition, expected revision |
| `returned value / error` | Outcome observed by the client |
| `start/end interval` | Check overlap and real-time precedence |
| `requestId` | Detect retries / duplicate intent |
| `read path` | Leader, follower, cache, GSI, read model… |
| `version / token` | Analyze ordering and freshness if available |

For accurate analysis, **do not store only the final value**. Two very different histories can end at the same final value while exhibiting different consistency guarantees.

## 26. Hands-On: Simulating Replica Lag in Java

The following Java example intentionally keeps **two in-memory copies of data** to demonstrate that a write can be ACKed at the primary while a read from a replica still returns the old value.

It is **not a full simulation of a NoSQL DBMS**—there is no networking, WAL, transactions, or failure recovery. Its sole purpose is to generate a **controlled observable history**.

Create the file `ReplicaHistoryDemo.java`:

~~~java
import java.util.HashMap;
import java.util.Map;

public class ReplicaHistoryDemo {

    public static void main(String[] args) {
        Map<String, Integer> primary = new HashMap<>();
        Map<String, Integer> replica = new HashMap<>();

        // Initial synchronized state.
        primary.put("x", 0);
        replica.put("x", 0);

        // A performs write on primary and receives ACK.
        System.out.println("A INVOKE write(x,1)");
        primary.put("x", 1);
        System.out.println("A RETURN OK");

        // B starts reading AFTER A receives ACK.
        System.out.println("B INVOKE read(x) on replica");
        int stale = replica.get("x");
        System.out.println("B RETURN " + stale);

        // Simulate replication catching up.
        System.out.println("REPLICATE x from primary");
        replica.put("x", primary.get("x"));

        System.out.println("B INVOKE read(x) on replica");
        int fresh = replica.get("x");
        System.out.println("B RETURN " + fresh);
    }
}
~~~

Compile/run:

~~~bash
javac ReplicaHistoryDemo.java
java ReplicaHistoryDemo
~~~

Expected output:

~~~text
A INVOKE write(x,1)
A RETURN OK
B INVOKE read(x) on replica
B RETURN 0
REPLICATE x from primary
B INVOKE read(x) on replica
B RETURN 1
~~~

### History Analysis

B's two reads return `0` and `1` respectively. Because **the first read takes place after the write's ACK**:

- If this replica read path promises **linearizability**, the history is invalid.
- If it only promises **eventual consistency**, the history can be valid during the pre-convergence window; after the replication step, the replica returns the new value.
- B seeing 0 then 1 **does not violate monotonic reads**. However, if after seeing 1, B switches to another lagging replica and sees 0 again, that is a problem for a session guaranteeing monotonic reads.

**Do not use this example to claim a specific product always returns stale reads.** Actual behavior depends on the protocol, read concern, replication, topology, and configuration.

## 27. Hands-On: Classifying a History by Real-Time Conditions

For a single register, we can perform a tiny check:

~~~text
Initial x=0
Write W: [start=10, end=20], writes x=1, result OK
Read  R: [start=30, end=40], returns x=0
~~~

Since:

\[
end(W)<start(R)
\]

W must precede R in every valid linear schedule. If there is no other write, R returning 0 **violates linearizability**.

Conversely:

~~~text
Write W: [start=10, end=40], writes x=1
Read  R: [start=20, end=30], returns x=0
~~~

The two operations overlap. We can place R before W in the linear order; reading 0 **is not by itself proof of a violation**.

### Small Checks Do Not Replace a Full Checker

The rules above are **sanity checks for simple histories**, not a full linearizability verification algorithm for complex multi-client histories.

A proper checker needs to:

1. Match invocations/responses and handle pending operations.
2. Construct ordering constraints from real-time precedence.
3. Explore possible orderings of concurrent operations.
4. Apply the object's sequential specification to validate read/CAS/write results.
5. Find a valid ordering or prove none exists.

For histories with many concurrent operations, merely checking “the latest write by timestamp” easily leads to wrong conclusions.

## 28. Why Must We Not Compare Timestamps Alone to Verify?

Suppose two machines have skewed clocks:

~~~text
Host A clock:  10:00:05
Host B clock:  10:00:03
~~~

A write on A can complete before a read on B starts in real time, yet log timestamps make it look like the read occurred earlier.

In addition:

- Network requests have round-trip transit times.
- When the server receives an operation differs from when the client invoked it.
- OS clocks can be stepped or adjusted.
- A document's timestamp might be **client-supplied** rather than reflecting commit order.
- A cached result may carry the source data's timestamp rather than the read time.

So when reliable histories are needed:

- Use a **test driver** capable of recording invocation/response intervals with a monotonic clock on a shared time source, if the test setup allows.
- Or use versioning/metadata and synchronization mechanisms to infer ordering relations.
- Never infer cluster-wide order solely from unsynchronized wall-clock timestamps without error bounds.

**Linearizability is about actual operation precedence**, not picking the value with the largest timestamp.

## 29. Which Histories Cannot Be Classified from a Single Read?

Observing:

~~~text
GET x → 0
~~~

Is insufficient to conclude anything about linearizability, sequential consistency, or eventual consistency because we do not know:

- The initial value of `x`.
- Whether any write occurred.
- When the write completed.
- Whether another write reset `x=0`.
- Which replica/cache served the read.
- Whether operations overlapped or finished sequentially.
- Whether the model applies to a single key or a transaction.

A value that looks stale only becomes a **violation** when placed in **the full context of the history and consistency contract**.

Similarly:

~~~text
PUT x=1 → OK
GET x  → 1
~~~

is not enough to prove the entire system is linearizable: one “clean” history inside the valid set does not prove **all possible histories** are valid.

In distributed systems testing, the goal is usually to **find a counterexample** (a forbidden history) using varied workloads, crashes, failovers, and controlled network partitions. Not finding a counterexample in one test run **is not a mathematical proof that the system is always correct**.

## 30. Consistency Directly Shapes UI and Business Design

Two endpoints can use **different observable models** and still both be correct for the product.

### 30.1. Product Listing Page

~~~text
Source: Product database
Read path: Cache or asynchronous search index
Requirement: Tolerates slightly stale data per policy
~~~

A listing page can tolerate slightly delayed prices or descriptions within a bound, **but checkout must re-verify against authoritative data**.

### 30.2. Order Status Screen for the User Who Just Placed an Order

~~~text
Client: create order O-501 → success
Client: GET /orders/O-501 → NOT_FOUND
~~~

This history can happen if GET is served from a lagging read model. Yet that experience may be unacceptable. The app may need **read-your-writes** via a version-token/leader read path or by waiting for the read model to catch up.

### 30.3. Issuing Discount Codes With a Tight Quota

~~~text
Initial quota = 100
Two requests simultaneously ask for the 100th slot
~~~

An eventual read from a replica to check “slots remaining” **is not enough** for a strict allocation decision. It requires an atomic conditional write path, transaction, or equivalent coordination at the authoritative source.

### 30.4. Summary Dashboard

~~~text
Hourly order volume
Requirement: can lag by a few minutes
~~~

An eventually converging materialized view / event pipeline can work well if the UI clearly displays **when the data was last updated**, users understand numbers are provisional, and reconciliation exists.

**Consistency is not a goal of “stronger is always better everywhere.”** It is a decision driven by invariants, latency, availability, cost, and user experience.

## 31. Cache Read Paths Introduce Another Observable History

A real system usually involves more than a database and replicas:

~~~text
Browser
   |
   v
API backend
   |
   +---- Redis cache
   |
   +---- Authoritative database
   |
   +---- Search/read model
~~~

Suppose the primary database has written `price=120000`, yet the cache still holds `price=100000`. A GET from the API returning 100000 creates an **application-system history**, even if the underlying database provides linearizable reads on itself.

### Two Different Guarantee Layers

**Direct DB path:**

~~~text
write DB price=120000 → ACK
read DB price          → 120000
~~~

**API path through cache:**

~~~text
write DB price=120000 → ACK
read API /product      → cached price=100000
~~~

There is no contradiction if the API's consistency contract **allows stale cache entries**. But if the product promises “the new price must appear immediately after editing,” the API broke its promise even though the underlying DBMS worked as designed.

### Decisions to Document Explicitly

- What is the cache TTL, and is invalidation triggered on write?
- Can cache entries be evicted and reloaded at any time?
- How much lag is allowed for the search index / read model?
- Does the writer get a dedicated **read-your-writes** path?
- Do critical steps such as checkout bypass the cache?

**Evaluate consistency at the boundary the user actually observes**, not merely from the central database's label.

## 32. Consistency and Availability Requirements Under Failure

One system may choose not to return an old value when it cannot confirm fresh state:

~~~text
Client GET
   |
   v
Cannot reach leader/quorum
   |
   v
Return error / timeout instead of uncertain freshness
~~~

Another system may prioritize returning stale data from a replica/cache:

~~~text
Client GET
   |
   v
Leader unreachable
   |
   v
Return known replica snapshot
~~~

This is a **per-operation trade-off**. For a news feed, stale reads may be preferable to errors. For verifying spendable balance, returning stale data and authorizing a transaction can be very dangerous.

### Separating “Stale” Information from Operational Authority

If an API may serve stale data, consider:

~~~json
{
  "value": 120,
  "version": 47,
  "asOf": "2026-11-14T09:00:00Z",
  "freshness": "possibly_stale"
}
~~~

This is an **application-specific custom payload pattern**, not a standard format across all NoSQL DBMSs. Version/timestamp metadata helps clients make sound decisions when a reliable freshness mechanism exists.

A UI may display provisional figures, but business logic with strict invariants must verify against a source with appropriate guarantees before committing.

## 33. When Reading DBMS Documentation, Pin Down the Exact Scope

In practice, different systems provide different read/write and transaction options. Do not assume from a product name that every operation shares the same guarantees.

### MongoDB

When designing, distinguish **read preference**, **read concern**, **write concern**, and transaction options. Reading from a secondary can have different freshness than reading from the primary; certain read concerns provide specific guarantees within specific scopes.

Example questions:

~~~text
After write with chosen write concern:
  Does a read from this route observe the acknowledged write?
  Is the guarantee for one document or a transaction?
~~~

### DynamoDB

Distinguish read paths on the base table, secondary indexes, and consistency options supported by the service. In particular, **GSIs are generally updated asynchronously and use eventually consistent reads**; they should not be relied upon as sole proof of a just-completed write when business rules require strong verification.

### Cassandra

Cassandra provides **consistency levels** for reads/writes, replication, and **lightweight transactions** for compare-and-set conditions. A `QUORUM` setting should not be naively interpreted as serializability or linearizability for every operation.

### Redis

On a primary, single commands have execution semantics suited to a single instance; reads from replicas may reflect replication lag. Mechanisms like `WAIT`, persistence, and failover relate to different guarantees; they cannot be lumped under a blanket label of “every read is always fresh.”

### A General Verification Template

For each system, document:

~~~yaml
database: "Name and version"
operation: "Read / Write / CAS / Transaction"
scope: "Key / document / partition / multi-record"
readRoute: "Leader / follower / cache / index"
writeAcknowledgment: "Exact configured behavior"
consistencyGuarantee: "Specific model and conditions"
failureModel: "What failures are tolerated"
sessionRequirement: "Read-your-writes, monotonic reads, ..."
~~~

This is an **analysis template**, not a configuration for a specific product. Specific service settings and version features must be checked against the documentation of the deployed DBMS.

## 34. Do Not Confuse Data Freshness, Linearizability, and Response Speed

Three distinct metrics:

1. **Latency:** how long does a request take to return a result?
2. **Freshness/staleness:** how far is the result behind the latest state in time or versions?
3. **Consistency guarantee:** which observable histories are permitted?

A read can be fast yet return stale data. A read can be slow waiting for a quorum yet return data satisfying strong guarantees. A read returning “fresh” results most of the time can still violate linearizability in a rare history.

### Example of API Routes

| Read Path | Hypothetical p95 Latency | Result | What Is Not Proven |
| --- | ---: | --- | --- |
| Cache | 3 ms | Usually very fast, may be stale | Cannot infer linearizability |
| Read replica | 12 ms | May lag by a few versions | Session guarantees must be verified |
| Coordinated read | 45 ms | Can promise stronger guarantees | Must read exact protocol and scope |

The numbers are **hypothetical illustrations**, not benchmarks of any product.

An SLO like:

> “p95 latency under 50 ms.”

does not specify consistency. A requirement like:

> “After order creation returns success, reading the order from the same session must not return NOT_FOUND due to replication lag.”

is a testable **history constraint**.

## 35. Comparing Models by History

| Model / Guarantee | What Must the History Preserve? | What May Still Be Allowed? |
| --- | --- | --- |
| **Linearizability** | Valid sequential order respecting real-time precedence | A read overlapping a write may see old or new value in valid order |
| **Sequential consistency** | One common sequential order respecting program order | A read after another client's write in real time may see stale data |
| **Causal consistency** | Causally dependent operations observed in consistent order | Independent writes may be seen in different orders |
| **Eventual consistency** | Under suitable conditions and no new writes, replicas eventually converge | Stale reads, backward jumps during sync if no other guarantee exists |
| **Read-your-writes** | A session sees effects of its own completed writes | Other sessions may still read stale data |
| **Monotonic reads** | A session never observes data moving backward | Does not necessarily see other clients' new writes immediately |
| **Bounded staleness** | Value is no staler than a defined time/version limit | Still may not be the instantaneous latest value |
| **Serializable transactions** | Transactions can be ordered as a valid serial schedule | May not enforce real-time precedence unless strict |
| **Strict serializability** | Serializable plus real-time order between transactions | Concurrent transactions may still take different valid orders |

**Read the table by scope:** not every row addresses the same object type. Session guarantees, transactional isolation, and single-key consistency are **different dimensions**; a system may combine multiple conditions.

## 36. Practice Exercises

### Exercise 1 — Writing a History from a Story

Key `x` is initially 0. Client A calls `write(x,1)` and receives `OK`. Afterward, Client B calls `read(x)` and receives 0.

Write the history using invocation/response notation, identify real-time precedence, and conclude whether the history is linearizable.

**Hint:** A's write completed before B's read began; with no other writes, there is no valid linear order explaining a read of 0.

### Exercise 2 — Overlapping vs. Non-Overlapping

Given:

~~~text
W: [10, 40], write x=1
R: [20, 30], read x→0
~~~

Why **can** reading 0 be linearizable? If R changes to `[50,60]` while still reading 0, how does the conclusion change?

**Hint:** in the first history R can be placed before W; in the second, W already completed before R.

### Exercise 3 — Sequential but Not Linearizable

Construct a valid sequential order for the history:

~~~text
A: write(x,1) → OK
B: read(x) → 0
~~~

where B invokes read after A's ACK, but A and B are two different clients with one operation each.

**Hint:** place B's read before A's write in the hypothetical sequential order; analyze why that does not satisfy real-time order.

### Exercise 4 — Program Order

A single client:

~~~text
write(x,1) → OK
read(x) → 0
~~~

There are no other writes. Does this history satisfy sequential consistency? Why?

**Hint:** program order requires write before read; reading 0 cannot be validly explained.

### Exercise 5 — Causal Order

Client A writes an article, then Client B reads the article and posts a comment. Client C reads the comment, then reads the article and receives NOT_FOUND.

Draw the causal edges and identify what condition causes this history to violate causal consistency.

**Hint:** write article → B reads article → B writes comment → C reads comment; requires preserving causal context for session C and assuming no valid article deletion occurred.

### Exercise 6 — Independent Writes and Different Orders

Two independent clients write `x=1` and `y=1`. C reads `x=1,y=0`; D reads `y=1,x=0` in sequential sessions as shown in the lesson example.

Explain why no single common sequential order exists, yet a causal system may accept this if the two writes are independent.

**Hint:** C forces `write x` before `write y`; D forces the opposite order.

### Exercise 7 — Eventual Consistency and Convergence

Replica R holds `x=0` for 2 seconds after the primary ACKed `x=1`; then R receives the update and returns `1`. Does this prove the system violates eventual consistency? Does it violate linearizability if stale reads after ACK occurred on a route promising linearizability?

**Hint:** temporary stale reads can fit eventual consistency; however, they violate a linearizable read path in the single-key example.

### Exercise 8 — Monotonic Reads

An application reads order status `SHIPPED` from replica A, then switches to replica B and sees `PAID`. There is no valid state transition from SHIPPED back to PAID.

What is violated if the application promises monotonic reads? Propose a session version mechanism.

**Hint:** track the highest observed version and read only from replicas at or above that version, or fall back to a stronger read path.

### Exercise 9 — Read-Your-Writes

After a user updates their display name, the next screen still shows the old name from a search index. Describe two ways to guarantee read-your-writes without assuming every user must read from the primary.

**Hint:** session token / read watermark, sticky routing / read-after-write path, or UI using confirmed write output combined with refreshing from an authoritative source.

### Exercise 10 — Quorum

With `N=5`, `W=3`, `R=3`, check `R+W>N`. Why is that condition alone insufficient to prove every read/write history is linearizable?

**Hint:** concurrent writes, conflicting version order, membership changes, sloppy quorum, network failures, and read repair mechanics.

### Exercise 11 — Per-Key vs. Multi-Key

Transfer 200 from A to B using two independent writes. A reader sees the new A and old B. Why does this not necessarily violate **per-key linearizability**, yet still breaks an “atomic transfer” promise?

**Hint:** single-key consistency differs from atomicity/snapshot across a pair of keys.

### Exercise 12 — Unknown Outcome

A client calls `write(x,1)` and times out; another client reads `x=1`. Can we conclude A's write was ACKed or the transaction returned success to A?

**Hint:** a timeout does not mean rollback or ACK; you need a request ID, knowledge of which writer took effect, and clear separation of observed results.

### Exercise 13 — Choosing Consistency for Business Cases

Consider:

1. A product catalog allowed to be a few seconds stale.
2. A user who just created an order must read back their own order.
3. Issuing at most 100 total vouchers.
4. An hourly total-orders dashboard lagging at most per SLO.

State the minimum history constraint and the read/write path to consider for each case.

**Hint:** eventual/bounded staleness; RYW; conditional atomic update or transaction; read model with watermark/lag monitor.

### Exercise 14 — Classifying Root Cause

A system has linearizable reads on the primary, yet the API reads from cache and returns an old price after a write. Is the bug in the DBMS or in **the API's consistency contract**?

**Hint:** the DBMS may be completely fine; the API must define and enforce cache freshness/invalidation.

### Exercise 15 — Test History Log

Design a JSON log schema for `write(x,1)` and `read(x)` containing client ID, operation ID, invocation/response timestamps, returned value, route, and request ID. Why do you need both start and end times rather than just a single “log entry” timestamp?

**Hint:** to know whether two operations overlap; cross-machine clock skew must also be accounted for.

### Exercise 16 — Vague Consistency Claims

A project document states:

> “Our NoSQL database is strongly consistent, while our cache is eventually consistent.”

Rewrite this into **verifiable statements** specifying read/write scope, sessions, ACKs, stale reads, TTL/index lag, and when business logic must verify against the authoritative source.

**Hint:** write per endpoint / access pattern rather than attaching one blanket label to every data path.

## 37. A 6-Step Method to Evaluate a History

When faced with “is this read/write history valid?”, follow these steps in order:

### Step 1 — State the Object and Initial State

~~~text
Object: key x
Initial value: 0
Operations: read(x), write(x,v)
~~~

Do not omit the initial state; if you do not know where `x` started, evaluating a read of 0 lacks context.

### Step 2 — Record Complete Invocations and Responses

~~~text
A: inv write(x,1)
A: ret OK
B: inv read(x)
B: ret 0
~~~

If there is a timeout, keep it in a pending/unknown state rather than assuming success or failure.

### Step 3 — Identify Ordering Relations That Must Hold

~~~text
Program order: within each client
Real-time order: an operation ending before another starts
Causal order: dependencies from write/read and program order
~~~

Do not rely on cluster-wide timestamp order unless there is a sound basis for it.

### Step 4 — Apply the Operation Specification

For a register:

~~~text
read returns the value of the latest write in
the sequential order under consideration, or the initial value
if no preceding write applies.
~~~

For counters or transactions, the specification may differ; always use the exact operation semantics.

### Step 5 — Try to Find a Valid Schedule Under the Model

- For **linearizability**, find a valid sequential order **that also** respects real-time precedence.
- For **sequential consistency**, find one common sequential order respecting program order.
- For **causal consistency**, check preservation of causal dependencies and session observation rules.
- For **eventual consistency**, consider whether stale reads are allowed during synchronization and whether convergence holds under proper conditions.

### Step 6 — Conclude Within the Exact Scope

Instead of:

> “This database is broken.”

write:

> “In history H, the write on key x was ACKed before the read on route R was invoked, yet the read returned the old value. If route R promises linearizable reads for x and no other valid write intervened, this is a counterexample violating that contract.”

This conclusion clearly states **the history, model, scope, assumptions, and evidence**.

## 38. Consistency Contract Design Checklist

A system can specify:

~~~yaml
feature: "Order detail after create"
sourceOfTruth: "Orders database"
operations:
  - "createOrder(requestId)"
  - "getOrder(orderId)"
scope:
  write: "One authoritative order aggregate"
  read: "Order by primary key"
historyGuarantees:
  - "A user who receives create success can read own order"
  - "Reads in one session must not regress behind observed version"
writeAcknowledgment:
  meaning: "Defined commit/durability condition"
readRouting:
  default: "Replica or read model when fresh enough"
  afterWrite: "Route with minimum version watermark"
staleness:
  otherUsers: "Define whether stale data is acceptable"
  maxDelay: "SLO if guaranteed/monitored"
failures:
  ifRequiredVersionUnavailable: "Wait, reroute or return explicit error"
  unknownCommitOutcome: "Resolve using stable requestId"
authorization:
  scope: "Authenticated tenant and resource ownership"
verification:
  - "Write success followed by immediate read"
  - "Switch replica between consecutive session reads"
  - "Replication lag during failover"
  - "Network partition with read route fallback"
  - "Retry after lost response"
metrics:
  - "Observed version versus required watermark"
  - "Replica/index lag"
  - "Stale reads and reroutes"
  - "p95/p99 latency under failure"
~~~

This is a **design documentation template**, not a configuration for any specific DBMS. Requirements must be mapped to the corresponding APIs, consistency levels, read/write concerns, session tokens, or transactions of the system in use.

## 39. Common Misconceptions

| Misleading Claim | Accurate Understanding |
| --- | --- |
| “Consistency means every read always sees the latest value.” | That only approximates certain strong guarantees; each model permits a different set of histories. |
| “Write was called before read, so read must see write.” | Check whether the write **had already completed** and whether the two operations overlapped. |
| “A linearizable read overlapping a write must see the new value.” | It may see old or new as long as a valid linear order exists. |
| “Sequential consistency is the same as linearizability.” | Sequential does not enforce cross-client real-time order. |
| “Causal consistency forces every client to see all writes in the same order.” | Only causal dependencies must be ordered; independent writes can differ in order. |
| “Eventual consistency allows returning arbitrary values.” | Valid semantics and convergence rules still apply; it does not permit fabricated data. |
| “Eventual means guaranteed convergence in exactly 1 second.” | Without a separate bounded staleness / SLO contract, there is no fixed time bound. |
| “Quorum R+W>N automatically gives linearizability.” | Appropriate protocol, versioning, and fault assumptions are also needed. |
| “If one key is linearizable, a two-key transfer is atomic.” | Multi-key transactions or aggregates are required. |
| “ACID Consistency is eventual/strong consistency.” | ACID C concerns invariants, unlike distributed observable history models. |
| “Serializable always respects real time.” | Strict serializability adds the real-time constraint. |
| “Reading a new value then an old value is still monotonic reads.” | Unless a valid write reverted it, that is a read regression. |
| “Strong leader means every API is strong.” | Caches, followers, search indexes, and API routes have their own guarantees. |
| “A write timeout means the write failed.” | It may have committed while the ACK was lost; handle unknown outcomes explicitly. |
| “One test without stale reads proves the system is linearizable.” | One valid history does not prove every history the system can produce is valid. |
| “Comparing timestamps across machines tells you the exact order.” | Clock skew, network delay, and timestamp semantics can mislead. |

## 40. Summary

When we say **“consistency is the set of observable read/write histories”**, we replace the vague question “is the data fresh?” with a specification that **can be reasoned about and tested**.

Key takeaways:

1. **A history records each operation's invocation and response.** Analyzing consistency requires knowing which client called what, when it finished, and what read/write outcomes occurred.
2. **Ordering is central.** Program order, real-time precedence, and causal order impose distinct constraints across models.
3. **Linearizability requires a valid sequential order respecting real time.** A read starting after an ACKed write must not see pre-write state unless another valid write modified it.
4. **Sequential consistency only requires one common sequential order respecting program order.** It may permit a read from another client to return old data even after a write finished earlier in real time.
5. **Causal consistency preserves cause-and-effect dependencies**, without forcing all clients to agree on an order for truly independent writes.
6. **Eventual consistency allows replicas to diverge temporarily and requires convergence under suitable progress conditions.** It does not automatically promise read-your-writes, monotonic reads, or a fixed convergence deadline.
7. **Guarantees must be tied to scope.** Per-key linearizability, transaction serializability, session guarantees, replica freshness, and business invariants are related dimensions that do not replace one another.
8. **Verify with counterexample histories.** A stale read only proves a violation when it contradicts the promised model in a complete history; a passing test run does not prove the system is always right.

**Practical rule:** before writing “strong consistency” or “eventual consistency” in an architecture document, write down at least **one permitted read/write history** and **one forbidden history** for the exact operations and access paths your application uses. If the team cannot agree on those two histories, the team has not yet stated the system's consistency contract clearly enough.
