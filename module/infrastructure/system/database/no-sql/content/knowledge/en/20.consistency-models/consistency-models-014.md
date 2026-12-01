# Designing a Minimal History to Distinguish Two Models

In a distributed NoSQL system, two consistency models can produce the **same results in most normal runs** yet differ on a very short history: just one write, one read from another client, or two read–write operations occurring concurrently. If you only run a single sequential thread in order, the system might always return the "right" result while still leaving you unsure whether it guarantees **linearizability**, **sequential consistency**, **causal consistency**, or merely **eventual consistency**.

For example: Client A writes **x = 1** and receives OK. After that, Client B begins reading **x** and receives **0**. If no valid write brings x back to 0, that history cannot be explained by linearizability. However, with two independent clients, it can still be arranged into a sequential history under **sequential consistency**: B's read is ordered before A's write in logical order, even though that order contradicts real time.

The key here is **designing a distinguishing history**: a set of operations small enough that the weaker model **allows** it, while the stronger model **must reject** it. This is a very useful technique when studying consistency theory, writing API specifications, building concurrency tests, or investigating a "strange" result after failover.

This lesson focuses on the **method for constructing and proving minimal histories**, rather than merely listing model names. We will use key–value registers, sessions, ordering relations, and transactions to create counterexamples between linearizability/sequential consistency, causal/sequential consistency, causal/PRAM, causal/eventual, serializability/strict serializability, and snapshot isolation/serializability. Then we cover how to instrument, test, minimize failures, and avoid false conclusions about MongoDB, DynamoDB, Cassandra, Redis, or distributed read models.

## 1. The Goal of a Distinguishing History

Suppose **M_strong** and **M_weak** are two models applying to the same object type and the same set of operations. If:

\[
\mathcal{H}(M_{\mathrm{strong}})
\subseteq
\mathcal{H}(M_{\mathrm{weak}})
\]

then every history accepted by M_strong is also accepted by M_weak, though the converse is not necessarily true. A **distinguishing history** H must satisfy:

\[
H \in \mathcal{H}(M_{\mathrm{weak}})
\quad\text{and}\quad
H \notin \mathcal{H}(M_{\mathrm{strong}})
\]

where **\(\mathcal{H}(M)\)** is the set of histories allowed by model M under a defined specification.

To prove this properly, **both halves** must be completed:

1. **Acceptance half:** show why M_weak allows the outcomes, for example by constructing a sequential order that preserves program order without preserving real-time order.
2. **Rejection half:** show why M_strong disallows it, typically via a chain of constraints leading to a contradiction or a violated invariant.

Merely saying "reading a stale value means model A is weaker than model B" is not enough. A stale value might be valid because two operations **overlapped**, because a write had **not completed**, because **another write** intervened, or because the model did not advertise a guarantee for that particular read path.

### When Two Models Do Not Have a Containment Relation

Some guarantees are **not directly comparable**. For example, **read-your-writes** and **monotonic reads** are two distinct session properties: a model satisfying the first does not automatically satisfy the second, and vice versa.

In that case, two witnesses are required:

~~~text
H1: allowed by A, rejected by B
H2: allowed by B, rejected by A
~~~

You must not construct a single history and declare A stronger than B if the two models actually protect **different dimensions**.

## 2. Defining a History Before Debating the Results

A **history** records the events related to client-requested operations on one or more objects.

~~~text
invoke(P, op)    Client/process P starts calling op
return(P, op, r) Client/process P receives result r
~~~

For example, register **x** with an initial value of 0:

~~~text
A: invoke write(x, 1)
A: return write(x, 1) -> OK
B: invoke read(x)
B: return read(x) -> 0
~~~

A history used for checking needs to declare at least:

| Component | Meaning | Example |
|---|---|---|
| **Object/key** | The object under consideration | x |
| **Initial state** | Value prior to test operations | x = 0 |
| **Client/session** | Issuing source and program order | A, B |
| **Operation** | read, write, CAS, transaction… | write(x,1) |
| **Invocation** | Timestamp/point when operation starts | t = 1 |
| **Response** | Timestamp/point when operation completes, value or error | t = 3, OK |
| **Operation ID** | Distinguishes original command from retries | op-101 |
| **Known dependencies** | Definite real-time/causal relations | A completes before B starts |

For a write API that may return **accepted** while executing asynchronously, you must state clearly whether that response is an **ACK that the request was received** or an **ACK that the effect is already in force**. Linearizability is evaluated against the published contract of the operation; you must not conflate "enqueued" with "written to the source of truth".

## 3. Choosing a Very Simple Sequential Specification

A history cannot be evaluated without knowing how the object **must behave when operations run sequentially**.

We start with a **single-value register**:

~~~text
State:
  x = 0

write(x, v):
  x := v
  return OK

read(x):
  return x
~~~

With the sequential history:

~~~text
write(x, 1) -> OK
read(x)     -> 1
write(x, 2) -> OK
read(x)     -> 2
~~~

the specification is satisfied.

With:

~~~text
write(x, 1) -> OK
read(x)     -> 0
~~~

the specification is not satisfied unless there is another write(x,0) in between.

**Not every object is a register.** For a counter, increment has different semantics from write; for a set, add/remove/contains differ from reading a numeric value; for a queue, enqueue/dequeue must account for element ordering. The test must use a **sequential model matching the real API**.

## 4. Three Types of Order That Must Not Be Mixed Up

### 4.1. Program Order (Client/Session Order)

One client completes command A before calling B:

~~~text
Client P:
  write(x,1) -> OK
  read(y)    -> 0
~~~

We write:

\[
W_x \prec_{\mathrm{po}} R_y
\]

This is the order that **sequential consistency** requires preserving for operations within the same process.

### 4.2. Real-Time Order

Two different clients:

~~~text
Client A: write(x,1) ---------> OK

                                   Client B: read(x) -> 0
~~~

If **response(A)** occurs before **invocation(B)**, we have:

\[
A \prec_{\mathrm{rt}} B
\]

This is the constraint added by **linearizability** and **strict serializability**. It does not mean "A's timestamp is smaller than B's timestamp" on two server clocks that may drift.

### 4.3. Causal Order

Example:

~~~text
P: write(x,1)
Q: read(x) -> 1
Q: write(y,1)
~~~

Q reads P's effect before writing y. Therefore:

\[
W_x \rightarrow R_x \rightarrow W_y
\]

Causality comprises **order within a single process**, **reading a value produced by a write**, and **transitivity**. Two writes on two processes without such a dependency path can be causally **concurrent** even if they have some occurrence order in physical time.

**Common mistake:** a causal/sequential distinguishing test accidentally adds a message between the two clients, turning two previously independent writes into causally related ones. The desired outcome may then no longer be valid under causal consistency.

## 5. What Criterion Makes a History "Minimal"?

A small witness can be optimized according to several criteria:

| Criterion | Question |
|---|---|
| **Operation count** | As few reads/writes/CAS/transactions as possible? |
| **Client/session count** | How many independent operation sources are needed? |
| **Object/key count** | Is one key enough, or are two keys required? |
| **Transaction count** | Are one or two interacting transactions needed? |
| **Observed result count** | Can a read be dropped while still proving a contradiction? |
| **Ordering relation count** | Are there unnecessary barriers or messages? |
| **Injected fault count** | Is failover/partition needed, or is pure concurrency enough? |

A test with four operations might be shortest in **operation count** yet use more clients than another variant. Therefore, state clearly:

> "This history is small in operation count and sufficient to distinguish under the stated register/session model."

Only claim **"absolute minimality"** when you have a lower-bound argument or exhaustive verification showing no smaller history exists under the **same assumptions**.

The learning goal is usually a **small, transparent, easy-to-prove, and easy-to-reproduce witness**, not a contest to shave off one character by changing model semantics.

## 6. Recipe for Designing a Distinguishing History

~~~mermaid
flowchart TD
    A["Choose two models and scope"] --> B["Identify the stronger guarantee"]
    B --> C["Choose simple objects and operations"]
    C --> D["Write initial state and program order"]
    D --> E["Construct an outcome allowed by the weak model"]
    E --> F["Add needed real-time/causal/transaction constraints"]
    F --> G{"Can the strong model explain it?"}
    G -->|"Yes"| H["Adjust history; not yet distinguishing"]
    G -->|"No"| I["Prove cycle or invariant violation"]
    I --> J["Show valid history for the weak model"]
    J --> K["Remove redundant operations/edges"]
    K --> L["Test and record invocation/response"]
~~~

Practical procedure:

1. **Name the exact model pair**, such as sequential consistency vs. linearizability, along with the register data type.
2. **Pinpoint the extra constraint of the stronger model**: real-time, causal dependency, transaction serial order, or snapshot.
3. **Use as few keys and operations as possible** to create that constraint.
4. **Lock down the initial state and rule out hidden writes** so there are no alternative explanations.
5. **Build a timeline with clear invocation/response**, not just timestamp-less log lines.
6. **Specify a response that intentionally creates a contradiction** with the stronger model.
7. **Prove validity under the weaker model**, via a concrete order or a valid replica/session view.
8. **Prove impossibility under the stronger model**, such as a forced relation cycle.
9. **Minimize** while keeping both proof halves intact.
10. **Only then run the real system** and look for an execution matching the witness.

## 7. Example A: Sequential Consistency vs. Linearizability

### A Two-Operation History

Initially **x = 0**. There are exactly two clients, one write and one read:

~~~text
Time       1       2       3       4       5

Client A   |-- write(x,1) --|
                            OK

Client B                              |-- read(x) -> 0 --|
~~~

In tabular form:

| Operation | Client | Invoke | Response | Result |
|---|---|---:|---:|---|
| W1 | A | 1 | 2 | write(x,1) → OK |
| R1 | B | 3 | 4 | read(x) → 0 |

**Core condition:** response(W1) precedes invoke(R1), and there are no other writes.

### Why Does Sequential Consistency Allow It?

Sequential consistency requires a **valid sequential order preserving each client's program order**. Here each client has only one operation, so there is no program-order constraint forcing W1 before R1.

Choose:

~~~text
R1: read(x) -> 0
W1: write(x,1) -> OK
~~~

This logical order is valid with respect to the register and each client's program order. Therefore, the history **can satisfy sequential consistency**, even though the read occurred later in real life.

### Why Does Linearizability Reject It?

Linearizability must preserve:

\[
W1 \prec_{\mathrm{rt}} R1
\]

So every valid linear order must place **W1 before R1**. With no subsequent write back to 0, the read must return **1**, contradicting the result **0**.

Hence:

\[
H \in SC,\qquad H \notin LIN
\]

This is a **two-operation, two-client, one-key** witness. A single operation alone does not establish a contradiction about **the order of two operations**; under this register specification, two operations are a natural lower bound for this model pair.

### A Mistake That Makes the Witness Non-Distinguishing

If you use the **same client**:

~~~text
Client A:
  write(x,1) -> OK
  read(x) -> 0
~~~

then **program order** already forces the write before the read; both sequential consistency and linearizability reject it. This history distinguishes read-your-writes from a weaker guarantee, but it **does not specifically distinguish SC from linearizability**.

## 8. Watch Out for Overlapping Operations

Initially x = 0:

~~~text
Write W:  |---------------- write(x,1) ----------------|
Read R:             |-- read(x) -> 0 --|
~~~

W and R **overlap**. Choose the linearization point of R before W's linearization point:

~~~text
R -> W
~~~

This history **can be linearizable**. R returning 0 is not yet evidence of a stale read violating linearizability.

An SC-vs-LIN witness must have an **irreversible real-time relation**: the write completes before the read begins.

### An Additional Check

~~~text
W1: write(x,1), invoke=1, response=8
R1: read(x)->1, invoke=2, response=3
R2: read(x)->0, invoke=4, response=5
~~~

R1 and R2 both overlap W1, yet **R1 finishes before R2 begins**. For R1 to see 1, W1 must precede R1; R2 seeing 0 forces R2 to precede W1. Real-time order forces R1 before R2:

\[
W1 < R1 < R2 < W1
\]

That is a cycle, so the history is **not linearizable**. A single overlapping read can be valid; **multiple reads combined** can create a contradiction.

## 9. Example B: Eventual Consistency vs. Read-Your-Writes

**Read-your-writes (RYW)** is a session guarantee: after a client's own acknowledged write, subsequent reads in that session must not revert to a state prior to that write, according to the object contract.

Initially x = 0:

~~~text
Client A:
  write(x,1) -> OK
  read(x)    -> 0
~~~

This history has only **two operations, one client, one key**.

**RYW rejects:** program order forces the read after the completed write; with no other write, reading 0 fails to reflect the session's own write.

**Eventual consistency can allow:** the write is accepted by the primary, while the subsequent read goes through a lagging replica and returns 0. Once updates stop, the system can still converge to 1 later.

You must distinguish:

- The finite history above is **compatible with eventual consistency**; it does not by itself prove an implementation will actually **converge** once writes cease.
- If the write was only **enqueued** without reaching the published ACK level, a read returning 0 may be valid per the API; determine the exact contract.
- If a valid write(x,0) occurred after write(x,1), reading 0 could be consistent with a stronger model; therefore lock down the context of **no other writes**.

### How to Test

Have the same client write via the primary/source path and immediately read through the exact path advertised as having **RYW**. If it reads from a cache advertised as eventual, returning 0 does not violate the cache's eventual contract.

## 10. Example C: Eventual Consistency vs. Monotonic Reads

**Monotonic reads** means that within a session, once a client has observed a version of data, subsequent reads must not go backward to an older version according to the version order recognized by the model.

Suppose there is a write **x = 1** from another source, with initially x = 0:

~~~text
Client W:
  write(x,1) -> OK

Client R:
  read(x) -> 1
  read(x) -> 0
~~~

There is no write(x,0) afterward.

**Monotonic reads rejects:** R already saw the post-update value, then was routed to a stale replica and saw 0.

**Eventual consistency can allow:** R read the first time from a caught-up replica and the second time from an unsynchronized replica. The replicas can still converge to 1 once the system stabilizes.

Two ways to reduce this at the API layer:

- Maintain a **session token/version watermark** and only serve reads meeting the watermark.
- Use a strongly consistent read path or properly designed conditional stickiness.

Do not mechanically treat stickiness as an absolute guarantee: failover, cache eviction, node changes, and session boundaries still need to be handled.

## 11. Read-Your-Writes and Monotonic Reads Do Not Imply Each Other

This is an important example where two models are **not stronger–weaker along a single axis**.

| History | RYW | Monotonic reads |
|---|---|---|
| Client itself writes(x,1) OK then reads(x)=0 | **Violated** | No two reads to violate |
| Client only reads(x)=1 then reads(x)=0, without writing itself | No session write to violate | **Violated** |

In the table, each history is understood to have an appropriate initial state and external writes; no valid write returns x to 0 in between.

Therefore **RYW does not automatically imply monotonic reads**, and **monotonic reads does not automatically imply RYW**. If a "session guarantees" model includes both, that is a **combined contract**; each property must be tested individually.

When asked to "distinguish two models", first determine whether they have a **containment relation** or require **two witnesses in opposite directions**.

## 12. Example D: Causal Consistency vs. Sequential Consistency

A famous short history is **store buffering**. There are two keys **x=0, y=0** and two clients P, Q:

~~~text
Client P:                     Client Q:
  W(x,1) -> OK                 W(y,1) -> OK
  R(y)   -> 0                  R(x)   -> 0
~~~

Each client writes one key and then reads the other client's key. The two writes **have no causal relationship with each other** by assumption: no message or read-from links W(x,1) to W(y,1) before they execute.

### How Can Causal Consistency Allow This?

Client P sees **its own write** x=1 but has not yet seen Q's y=1, so R(y)=0. Client Q sees its own write y=1 but has not yet seen P's x=1, so R(x)=0.

When two writes are causally independent, causal consistency does not force all clients to observe them in a **single global order**.

### How Does Sequential Consistency Reject This?

Notation:

~~~text
Wx  = P writes x := 1
Ry0 = P reads y and gets 0
Wy  = Q writes y := 1
Rx0 = Q reads x and gets 0
~~~

Program order:

\[
Wx < Ry0,\qquad Wy < Rx0
\]

For R(y)=0 in a register starting at 0 with only one write y:=1:

\[
Ry0 < Wy
\]

For R(x)=0:

\[
Rx0 < Wx
\]

Combining these:

\[
Wx < Ry0 < Wy < Rx0 < Wx
\]

We get an **ordering cycle**: Wx must precede Wx itself, which is impossible in a sequential order. Thus:

\[
H \in CAUSAL,\qquad H \notin SC
\]

under the definition where causal consistency preserves causal order without imposing a total order on independent writes.

This is a **four-operation, two-client, two-key** witness; shorter than setups constructing multiple replicas and multiple reads, while still producing a clear conflicting constraint.

### A Crucial Condition

You must not add:

~~~text
P sends a message containing x=1 to Q,
Q receives it before writing y=1.
~~~

Then **Wx → Wy** becomes a causal relation, and the original history may no longer be allowed by causal consistency. A distinguishing witness must control **not only timestamps but also dependencies**.

## 13. IRIW: Another Example Highlighting Two Observation Orders

**Independent Reads of Independent Writes (IRIW)** uses two independent writes and two readers:

~~~text
Initial: x=0, y=0

Writer P:  W(x,1) -> OK
Writer Q:  W(y,1) -> OK

Reader A:  R(x) -> 1;  R(y) -> 0
Reader B:  R(y) -> 1;  R(x) -> 0
~~~

The two readers observe **two opposite orders** of the two independent writes:

- A sees new x but old y.
- B sees new y but old x.

In a single global sequential order:

~~~text
W(x,1) < R_A(x)=1 < R_A(y)=0 < W(y,1)
W(y,1) < R_B(y)=1 < R_B(x)=0 < W(x,1)
~~~

This implies:

\[
W_x < W_y < W_x
\]

which is absurd. Therefore the history is not sequentially consistent.

Under causal consistency, because **Wx and Wy are causally independent**, two readers can temporarily observe different subsets of updates without breaking any causal relation.

**IRIW requires more operations than store buffering**, so it is usually not the smallest witness by operation count. It is very helpful for illustrating the phenomenon where **each client has a different observation order**.

## 14. Example E: PRAM/FIFO vs. Causal Consistency

**PRAM/FIFO consistency**, under the common definition, requires writes from the **same process** to be observed by other processes in the order they were issued, but does not necessarily preserve **causality across multiple writers**.

Let us create a dependency passing through a read:

~~~text
Initial: x=0, y=0

Client A:
  W(x,1) -> OK

Client B:
  R(x) -> 1
  W(y,1) -> OK

Client C:
  R(y) -> 1
  R(x) -> 0
~~~

### Why Does Causal Consistency Reject It?

The relations are:

\[
W_x \rightarrow R_B(x)=1
\rightarrow W_y
\rightarrow R_C(y)=1
\]

This means **Wy causally depends on Wx**. C has observed y=1, so a subsequent read in that session must not "forget" the causal predecessor x=1 and return x=0 unless there was another valid write.

### Why Can PRAM/FIFO Allow It?

Considering only write order per individual writer:

- A has only one write x=1.
- B has only one write y=1.

There are no **two writes from the same writer** to impose a FIFO constraint between them. An implementation that only preserves per-writer order can let C see B's write before seeing A's write. Causal consistency, however, must account for **cross-writer read-from paths**.

This illustrates a stronger constraint created by **communication/observed dependency**. The names PRAM, FIFO, or processor consistency may be used differently across sources; when comparing, state the **exact definition** rather than relying solely on the label.

## 15. Example F: Eventual Consistency vs. Causal Consistency

A shorter history can distinguish **causal** from **eventual** without needing three clients:

~~~text
Initial: x=0, y=0

Client A:
  W(x,1) -> OK
  W(y,1) -> OK

Client B:
  R(y) -> 1
  R(x) -> 0
~~~

Because the two writes in the same session A satisfy:

\[
W_x \rightarrow W_y
\]

B, having observed the effect **y=1**, must have a view that does not omit the cause **x=1** when subsequently reading x. Returning x=0 violates causal consistency, assuming no new valid write set x back to 0.

An eventual system that does not guarantee causal visibility may have applied y on the replica B reads from without yet applying x. If writes stop and replicas fully converge later, this finite history remains **compatible with eventual consistency**.

### Do Not Confuse "Eventual Allows" with "Eventual Is Proven"

Eventual consistency generally includes the requirement of **eventual convergence once updates stop and appropriate liveness conditions hold**. A short history only shows an outcome not forbidden by eventual consistency; it cannot prove an unbounded convergence process in the future.

Testing eventual convergence requires a separate step: halt writes, wait according to policy, and measure convergence. That part is **different** from constructing a witness that refutes causal consistency.

## 16. Example G: Serializability vs. Strict Serializability

In chapters on NoSQL transactions, it is essential to distinguish **operations** from **transactions**. Two transactions:

~~~text
Initial: x=0

Transaction T1 (Client A):
  write(x,1)
  COMMIT -> OK

Only after T1 has committed:

Transaction T2 (Client B):
  read(x) -> 0
  COMMIT -> OK
~~~

### Pure Serializability Can Allow This

Serializability only requires transactions to be equivalent to some **serial** history, not necessarily matching real-time order between transactions from different clients.

Choose the order:

~~~text
T2: read(x) -> 0
T1: write(x,1)
~~~

Given the initial state, that order is valid under serializability requirements alone.

### Strict Serializability Rejects This

Strict serializability adds:

\[
\mathrm{commit/response}(T1)
\prec_{\mathrm{rt}}
\mathrm{begin}(T2)
\]

Hence T1 must precede T2 in the serial order, forcing T2 to see x=1 when no other transaction writes x=0.

A history with **two transactions on one key** suffices to illustrate the difference:

\[
H \in SERIALIZABLE,\qquad H \notin STRICT\_SERIALIZABLE
\]

Do not infer from this example that every database labeled "serializable" in practice will return this kind of stale read. It is a **history permitted by pure serializability**, not an assertion that a specific engine will necessarily produce that outcome.

## 17. Per-Key Linearizability Does Not Automatically Create Multi-Key Transactions

Suppose:

~~~text
Initial: x=0, y=0
Business invariant: x+y <= 1
~~~

Two clients:

~~~text
Client A:
  read(y) -> 0
  CAS(x, 0, 1) -> success

Client B:
  read(x) -> 0
  CAS(y, 0, 1) -> success
~~~

If both reads happen before the other side's CAS takes effect, **each individual key** can still be linearizable, yet:

~~~text
x=1, y=1
~~~

violates the sum invariant.

This is **not** a witness proving that single-key operations are non-linearizable. It proves something else: **single-key consistency strength does not replace atomic transactions or cross-key coordination**.

To distinguish the two engineering promises, define the object accurately:

- **Promise A:** each CAS on x/y is linearizable.
- **Promise B:** the entire business operation "claim one of the two slots" is a strict serializable/atomic transaction.

A test that merely observes x+y=2 must not conclude the engine "violates CAS linearizability"; it may be that **the application composed valid individual operations into a flawed workflow**.

## 18. Example H: Snapshot Isolation vs. Serializability

**Write skew** is a classic witness distinguishing snapshot isolation (SI) from serializability.

Suppose at least one doctor must always be on duty:

~~~text
doctor_A.onDuty = true
doctor_B.onDuty = true
Invariant:
  A.onDuty OR B.onDuty = true
~~~

Two concurrent transactions read the initial snapshot:

~~~text
Transaction T1:                 Transaction T2:
  read A -> true                  read A -> true
  read B -> true                  read B -> true
  write A := false                write B := false
  COMMIT                          COMMIT
~~~

### Why Can SI Allow This?

If T1 and T2 both see the initial snapshot and **write to two different rows**, a snapshot isolation mechanism that only detects write–write conflicts on the same object may allow both to commit.

Result:

~~~text
A = false
B = false
~~~

The invariant is broken, even though each transaction applied atomically to the rows it wrote.

### Why Is This Not Serializable?

If T1 precedes T2, then T2 must see **A=false**, contradicting its read of A=true.

If T2 precedes T1, then T1 must see **B=false**, contradicting its read of B=true.

No serial transaction order exists that explains both initial read results and both commits. This is a **read–write antidependency** cycle.

**SI is not inherently serializable.** However, an engine with added serializability checks, predicate locking, or other business rules might block this history; do not take an API's "snapshot read" label and assume all transaction behavior of the engine.

## 19. Testing Read Committed vs. Repeatable Read

Not every comparison pair is a replication consistency model. Some pairs are transaction **isolation levels**:

~~~text
Initial: x=0

Transaction T1:
  read(x) -> 0

Transaction T2:
  write(x,1)
  COMMIT

Transaction T1:
  read(x) -> 1
  COMMIT
~~~

A variant of **read committed** can allow this **non-repeatable read**: T1's two statements observe two different committed states. In a **repeatable read** model that guarantees stably re-reading the same row throughout a transaction, this history is rejected.

You need to state the product's exact isolation definition, because **repeatable read**, **snapshot isolation**, **serializable**, and phantom handling can vary across engines. Do not use a transaction history to prove a session/replica property if the two models do not share the same operation type.

### Scope Note

A history reading x twice **outside a transaction** does not prove a transaction isolation level. You must mark **BEGIN/COMMIT**, transaction IDs, and which transaction each read belongs to.

## 20. Why Show Contradictions Using a Graph?

With multiple operations, the easiest proof to verify is constructing an **ordering constraint graph**.

Each node represents an operation or transaction; an edge **A → B** means every valid order of the model under consideration must place A before B.

Edge sources:

- **Program order:** the same client executes A then B.
- **Real-time order:** A returns its response before B invokes.
- **Reads-from:** a read receives a value produced only by a specific write.
- **Read-old constraint:** if only one write changes 0 to 1, a read returning 0 must precede that write in a sequential register order.
- **Transaction conflict:** reads/writes observing old versions and writes of another transaction.

Store buffering example:

~~~mermaid
flowchart LR
    Wx["W(x)=1"] -->|"program order"| Ry["R(y)=0"]
    Ry -->|"read old y"| Wy["W(y)=1"]
    Wy -->|"program order"| Rx["R(x)=0"]
    Rx -->|"read old x"| Wx
~~~

A total-order constraint graph containing a **cycle** means no total order satisfies all edges, so a model requiring a corresponding total order will reject it.

However, **having no cycle does not automatically prove every complex specification is satisfied**. For queues, CAS, multi-step transactions, or pending operations, you also need to verify the validity of return values/transitions in the chosen order.

## 21. Matrix of Model Pairs and Candidate Witnesses

| Pair to Distinguish | Compact Witness | Allowing Model | Rejecting Model |
|---|---|---|---|
| Linearizability vs sequential | A writes x=1 OK; B starts afterward, reads x=0 | Sequential | Linearizable |
| RYW vs eventual | Same session writes x=1 OK then reads x=0 | Eventual may allow | RYW |
| Monotonic reads vs eventual | Session reads x=1 then reads x=0, no write to 0 | Eventual may allow | Monotonic reads |
| Sequential vs causal | P W(x)=1; R(y)=0 and Q W(y)=1; R(x)=0 | Causal | Sequential |
| Causal vs PRAM/FIFO | A W(x); B reads x then W(y); C reads new y, old x | PRAM/FIFO per stated def. | Causal |
| Causal vs eventual | One session W(x)=1; W(y)=1; another client sees y=1 then x=0 | Eventual may allow | Causal |
| Strict serializable vs serializable | T1 commits write x=1; T2 starts later yet reads x=0 | Serializable | Strict serializable |
| Serializable vs snapshot isolation | Two transactions read both A,B then each turns off one on-duty doctor | SI may allow | Serializable |
| Repeatable read vs read committed | T1 reads x=0; T2 commits x=1; T1 reads x=1 | Read committed may allow | Repeatable read per def. |

**"May allow" is the key phrase.** It describes outcomes not forbidden by the weaker model in the stated scenario, not a guarantee that every engine implementing that model will definitely produce that history.

A good comparison table also specifies **operation scope**, **object type**, **session boundaries**, **excluded other writes**, and **resource/freshness conditions**.

## 22. A Witness Must Rule Out Alternative Explanations

Suppose you observe:

~~~text
write(x,1) -> OK
read(x) -> 0
~~~

Before drawing a conclusion, ask:

1. **Is it the same logical key?** Two different tenants or partitions might use the same name x.
2. **What does the write ACK mean?** Accepted/queued differs from committed/visible.
3. **Did the read start after the write response?** If they overlapped, the old result may be valid.
4. **Did a valid write(x,0) intervene?** If so, reading 0 may be right.
5. **Which path did the read take?** Base table, GSI, cache, read replica, search index, or source-of-truth?
6. **Was the read intentionally from an older point-in-time snapshot?** Historical snapshot reads do not necessarily promise latest.
7. **Did an operation time out / have unknown outcome?** It is unknown whether the write took effect.
8. **Did another user/worker modify data outside the test harness?**
9. **Did TTL/expiration or a tombstone change the state?**
10. **Did the sessions have the right identity and share the same commitment scope?**

A strong counterexample typically uses an **isolated test key, verified initial state, versioned payload, a single test writer, and no background jobs**.

## 23. Choosing Distinguishable Values and Avoiding ABA

If you only use two values, 0 and 1, a sequence:

~~~text
x = 0
write x := 1
write x := 0
read x -> 0
~~~

can be valid under linearizability even though at first glance it looks like a stale read.

The **ABA** phenomenon: the current value returns to A after previously changing to B. Looking only at the value does not reveal how many state transitions occurred.

When instrumenting histories, use something like:

~~~json
{
  "logicalKey": "seat:show-07:A12",
  "state": "HELD",
  "version": 17,
  "operationId": "claim-9001"
}
~~~

A version or operation ID helps distinguish versions carrying the same value. However, merely adding a version in the response does not automatically give a system a consistency guarantee; the version must be generated and protected by a proper mechanism, such as CAS or a reliable commit sequence number.

If the test target is a simple register, **eliminating writes back to old values** usually makes the witness smallest and the proof clearest.

## 24. Do Not Pin Everything to Wall-Clock Timestamps

A history may be recorded across multiple machines:

~~~text
Client A local time: 10:00:00.500  -> write OK
Client B local time: 10:00:00.300  -> read invoke
~~~

You cannot conclude B started before A finished just because B's timestamp is smaller. A/B's clocks may be skewed or adjusted.

For a witness involving real-time order, you can build a **verifiable barrier**:

~~~text
Coordinator:
  1. send write command to A
  2. wait for A to return OK and record response
  3. only then allow B to start read
~~~

The relation response(A) before invoke(B) is then established by **orchestration flow**, independent of comparing two clocks without a shared reference.

For operations that need to overlap, the coordinator can issue two start signals and intentionally introduce network delay, then record only the relations actually known. Do not invent real-time edges between operations that your measurement setup cannot prove.

### Log Events Should Be Kept Separate from Business Data

~~~json
{
  "operationId": "op-1007",
  "clientId": "client-B",
  "sessionId": "session-B",
  "key": "test:x",
  "type": "read",
  "invokedAt": "monotonic-counter-or-harness-event-15",
  "respondedAt": "monotonic-counter-or-harness-event-16",
  "outcome": "OK",
  "value": 0
}
~~~

On a centralized test harness, event milestones can establish reliable temporal relations. Across multiple machines, also record **barrier/communication edges**, and do not treat monotonic nanosecond numbers from different machines as sharing a common origin.

## 25. Definite Errors, Timeouts, and Pending Operations

A history checker should not lump every response into just two generic buckets: "OK" and "FAIL".

| Outcome | Meaning | How to Include in Analysis |
|---|---|---|
| **OK** | Operation has a confirmed result per contract | Verify returned value/state |
| **CONDITION_FAILED** | CAS/conditional update definitely failed | Include failure result in CAS specification |
| **DEFINITE_NO_EFFECT** | System guarantees no effect was applied | Can omit corresponding mutation per spec |
| **UNKNOWN_TIMEOUT** | Client received no definite response | Do not assume no effect |
| **PENDING** | Invocation exists with no response yet | Needs completion/extension rules |
| **TRANSPORT_ERROR** | Network error, uncertain whether request reached server | Usually needs outcome reconciliation |

In the definition of linearizability, a pending operation may be **completed in a history extension** or excluded from the corresponding completed history, depending on the rule. "Cleaning logs" by deleting all timeouts can hide a write that actually took effect and cause the checker to reach a false conclusion.

Example:

~~~text
A: invoke write(x,1)
A: timeout (unknown whether write finished)
B: read(x) -> 1
~~~

You must not use A's timeout as evidence that B read a value that was "never written". A may have been linearized successfully while its response was lost.

## 26. From Theoretical Counterexamples to Real NoSQL Tests

A good test has two separate parts:

**Specification:** a history that, if it occurs, distinguishes the two models.

**Experimental scenario:** how to create conditions under which the distributed system can produce such a history.

Example for SC vs. LIN:

~~~text
Setup:
  Create key test:x = 0.

Writer:
  Write test:x = 1 using the advertised API.
  Wait for a true success response.

Reader:
  Only start after the writer has reported its response.
  Read through the API you want to verify.

Observation:
  If read -> 0, with no new write back to 0,
  then the counterexample refutes linearizability for
  that exact write/read contract.
~~~

**Never declare a system only has "sequential consistency" just because tests haven't hit a stale read yet.** Failing to find a counterexample does not prove a property. A stronger system also accepts every valid history of a weaker model.

Exposing bugs requires scenarios like replica lag, leader change, network partition, high write load, or stale caches—but only run fault injection in a controlled environment with proper authorization.

## 27. MongoDB Example: Distinguishing Strong Reads and Replica Reads

In MongoDB, the atomicity of a single-document **updateOne**, **write concern**, **read concern**, and **read preference** are separate concepts.

Suppose writing state:

~~~javascript
db.seats.updateOne(
  {
    _id: "show-07:A12",
    state: "AVAILABLE"
  },
  {
    $set: {
      state: "HELD",
      heldBy: "res-9001"
    }
  },
  {
    writeConcern: { w: "majority" }
  }
);
~~~

After receiving success, another client reads from a **secondary with a potentially stale mode**:

~~~text
Write W on primary -> ACK
Read R on secondary starting after W -> AVAILABLE
~~~

This history can refute an **end-to-end linearizable** promise for that API pair if the application advertised that reads return the latest state of that object. It **does not prove** MongoDB violates linearizable read concern, because an eventual secondary read path **is not a linearizable read path**.

When you want a read with linearizable semantics within MongoDB's supported scope, you must use **readConcern "linearizable"** properly, read on the appropriate topology/mode, and pair it with the documented write concern. Do not assume **readConcern "majority"** means the same thing.

If the test writes through the primary and then reads through an application Redis cache, it is the **overall API contract** being evaluated; you must not blame stale cache results directly on a MongoDB operation the client never called.

## 28. DynamoDB Example: Base Table and GSI Are Two Different Read Paths

DynamoDB supports strongly consistent reads in supported APIs/scopes on the **base table/LSI**, whereas a **GSI** uses eventual consistency.

Suppose an item:

~~~text
PK = SHOW#07#SEAT#A12
state = AVAILABLE
~~~

Client A performs a conditional update:

~~~text
UpdateItem:
  only set state = HELD if state = AVAILABLE
  result: success
~~~

Client B starts a Query on a **GSI by state** after A's response and still sees the seat in the AVAILABLE group while the index has not caught up.

If the GSI only promises eventual consistency, this is not evidence that the GSI violates a nonexistent linearizable promise. But if the application uses the GSI Query as the **final decision to sell the seat**, the business logic can send invalid requests. The solution is to place the decision in a **conditional update on the base item** and treat the GSI as a potentially stale suggestion/display path.

A distinguishing history must clearly record:

~~~text
Write path: UpdateItem base table
Read path: Query GSI
Model scope: end-to-end API or individual component?
~~~

Do not use the base table's model to claim the GSI has strong reads.

## 29. Cassandra Example: Ordinary Quorum Does Not Turn Read-Then-Write into CAS

Cassandra has consistency levels for ordinary reads/writes, and **LWT** for conditional writes within supported scopes.

Two clients both do:

~~~text
Read seat A12 state -> AVAILABLE
If AVAILABLE:
  UPDATE state = HELD, reservationId = ...
~~~

Even when each read/write is sent with an appropriate quorum level, **two separate operations** do not automatically become a compare-and-set. Both clients can read AVAILABLE and then overwrite each other's claim according to the engine's conflict resolution rules.

If the test goal is **"only one claim succeeds"**, the operation must be the corresponding **LWT/conditional update**:

~~~sql
UPDATE seat_claims
SET state = 'HELD',
    reservation_id = 'res-9001'
WHERE show_id = 'show-07'
  AND seat_id = 'A12'
IF state = 'AVAILABLE';
~~~

The application must inspect **[applied]**, the consistency scope, and the returned state. A history showing both reads returned AVAILABLE **does not by itself prove** LWT violates linearizability, because both reads may have happened before the first claim was applied.

To test the guarantee of the **claim operation**, you must inspect the **success/condition-failed** responses of the conditional operation itself, not just pre-check reads.

## 30. Redis Example: Atomic Commands, Replicas, and Failover

Redis processes commands such as SET, INCR, and DECRBY sequentially on the instance responsible for the key. However, replica read paths can lag, and replication/persistence/failover configuration affects system-wide guarantees.

~~~text
Primary:
  SET test:x 1 -> OK

Replica:
  has not received write yet, still x=0

Other client:
  GET test:x on replica -> 0
~~~

This is an SC-vs-LIN witness **if** the write ACKed before the read began and that API pair was expected to be linearizable. In practice, if replica reads are advertised as eventual, that history fits the weaker contract.

A Lua script or MULTI/EXEC can prevent other clients' commands from interleaving between steps on the appropriate instance, but it **does not automatically provide SQL-style rollback on a runtime error inside the script**, nor does it automatically guarantee that all replicas/failovers preserve ACKs under a global linearizable consistency model.

Do not confuse **atomicity of a command on one instance** with **linearizability/durability of a multi-node service across all failures**.

## 31. A Simple Checker for a Register

For small histories, you can use **backtracking** over completed operations to search for a valid linear order.

Suppose each operation has:

~~~typescript
type Operation = {
  id: string;
  clientId: string;
  kind: "read" | "write";
  value?: number;            // Write argument or read response
  invokeOrder: number;
  responseOrder: number;
};
~~~

Conceptual algorithm:

~~~text
function isLinearizable(ops, initialValue):
    constraints = {
      A -> B
      if response(A) occurs before invoke(B)
    }

    function search(prefix, remaining, currentValue):
        if remaining empty:
            return true

        candidates =
            every op in remaining
            whose required predecessors are all in prefix

        for op in candidates:
            if op is read:
                if op.returnValue != currentValue:
                    continue
                nextValue = currentValue

            if op is write:
                if op.response does not match spec:
                    continue
                nextValue = op.argument

            if search(prefix + op, remaining - op, nextValue):
                return true

        return false

    return search([], ops, initialValue)
~~~

A matching order returns **true**. If every candidate placement conflicts with return values or precedence, the history returns **false**.

This is **logic-explaining pseudocode**, not a production checker: it does not yet fully handle pending operations, errors with unknown effects, CAS, real-time measurement uncertainty, transactions, search optimizations, or linearizability completion rules. For large histories, backtracking can suffer combinatorial explosion.

### How Does Checking Sequential Consistency Differ?

For a simple register under the same assumptions, replace the input constraint set with:

~~~text
A -> B only if A, B belong to the same process
and program order places A before B
~~~

If an order exists satisfying **program order + register spec**, while no order satisfies **real-time order + register spec**, that is a witness for SC but not LIN.

In a checker implementation, represent **model constraints** as part of the specification rather than hard-coding every stale-read failure as a "linearizability violation".

## 32. Automatically Minimizing a Failing History

When running real tests, a history might contain 100,000 operations. A checker flags it as non-linearizable, yet it is hard to explain. We need **history minimization** or **delta debugging**.

Procedure:

1. **Save the entire raw history** without modifying the original.
2. Identify the relevant **object/key** and a time window where the failure occurred.
3. Remove operations on unrelated keys **if the model's correctness permits such partitioning**.
4. Try dropping a subset of operations.
5. Re-run the predicate: **does the strong model still reject? does the weak model still allow?**
6. If it remains a witness, keep the reduced version; if lost, restore the just-removed operations.
7. Repeat until no further operations can easily be dropped.
8. Retain essential **invocation/response, session, and causal edges**.

Minimization condition:

\[
\mathrm{Distinguishes}(H)
= \mathrm{Allowed}(M_{\mathrm{weak}},H)
\land \neg\mathrm{Allowed}(M_{\mathrm{strong}},H)
\]

A reduction algorithm checking only **\(\neg Allowed(M_{\mathrm{strong}},H)\)** without checking validity under the weak model might yield an "ultra-short" result that **no longer properly distinguishes the two models**.

Do not delete the **initial-state setup write** if removing it leaves the read value without a known origin. Do not drop a read-from message creating a dependency if proving causal consistency.

## 33. From Minimal Theory to Barrier-Orchestrated Test Runs

An SC-vs-LIN test can be orchestrated like this:

~~~typescript
// Pseudocode: DB calls and barriers depend on the driver.
async function testReadAfterRemoteWrite(db) {
  const key = uniqueTestKey();
  await initializeAndVerify(key, 0);

  const writeResult = await db.write(key, 1);
  assertCommittedSuccess(writeResult);

  // Explicit barrier: start the read only after the write has returned OK.
  const readResult = await db.readFromAdvertisedPath(key);

  recordHistory({
    key,
    writeResult,
    readResult,
    order: "write-response-before-read-invoke"
  });
}
~~~

This is not an optimal stress test for every engine; it describes the ordering relation **required so that the history, if read returns 0, genuinely distinguishes SC and LIN**.

For store buffering, you must intentionally **overlap the appropriate operations**:

~~~text
Setup x=y=0.

Barrier START:
  Client P writes x=1.
  Client Q writes y=1.

Client P after write x ACKs:
  read y.

Client Q after write y ACKs:
  read x.

Collect:
  P read y = ?
  Q read x = ?
~~~

If both reads return 0, and there are no unintended dependencies, that is a witness **possible under causal consistency yet impossible under sequential consistency** per the stated specification.

If the writes happen sequentially at a single linearizable primary and reads are not stale, the test might **fail** to produce a witness. That does not turn a causal model into a sequential one by definition; it only shows that the observed execution happened to fit a stronger model.

## 34. Test Conditions Directly Affect Conclusions

| Test Design Aspect | If Left Uncontrolled | Consequence |
|---|---|---|
| Initial state | Old data or tombstones present | Unclear where read 0 came from |
| Key identity | Two requests hit different tenants/keys | Comparing the wrong two objects |
| Operation ACK | Accepted only, not committed | Imposing false real-time constraints |
| Client session | Session switches inadvertently | Invalid RYW/monotonic test |
| Read path | Cache, GSI, or eventual replica | Misattributing guarantees to source DB |
| Concurrent writers | Hidden write back to 0 | "Stale read" might be valid |
| Clock | Two machines have clock skew | Inferring false real-time edges |
| Timeout | Dropping pending writes from history | Checker misinterprets values |
| Retries | One intent becomes two operations | Misreading idempotency and order |
| TTL | Key expires between reads | Old/missing value may be a valid transition |
| Transactions | Not recording begin/commit | Cannot distinguish SI/serializability |
| Failover | Unclear ACK/durability semantics | Conflating lost writes with stale reads |

### Reporting "No Counterexample Found"

A sequence of 10,000 valid test runs **does not prove the stronger model is guaranteed**. The bug might only appear when a leader changes, a replica lags, a session migrates nodes, or during a rare race condition.

Accurate statement:

> "Across the tested workloads and failure schedules, no history violating model X was observed."

Do not write:

> "Database X has been proven always linearizable because there were zero errors in 10,000 runs."

General correctness requires guarantees from the algorithm/specification and appropriate verification; it cannot be inferred solely from a finite test set.

## 35. Distinguishing Consistency Models from Business Invariants

A history can be completely linearizable yet still violate business rules:

~~~text
Initial stock is 5.

Client A:
  read stock -> 5

Client B:
  read stock -> 5

Client A:
  write stock := 1 -> OK

Client B:
  write stock := 1 -> OK
~~~

The individual read/write operations can be arranged into a linearizable order; yet if both requests report **"reserved 4 items successfully"**, the system has oversold inventory.

To protect the invariant, the business operation must become a **conditional atomic update/CAS**:

~~~text
Reserve(4):
  if stock >= 4, subtract 4 and return success
  otherwise, do not subtract and return insufficient
~~~

The new history must check **both Reserve responses**: both cannot succeed when initial stock is only 5 with no replenishment.

Therefore, distinguish:

- **Consistency model:** which operation histories are permitted.
- **Sequential specification:** what an operation means.
- **Business invariant:** which states are considered valid.
- **Atomicity/transaction scope:** whether multiple changes belong to the same operation.

A consistency test does not replace business-rule testing; passing a business test also does not prove every read is linearizable.

## 36. Choosing Meaningful Models for Real APIs

| API | Candidate Model/Guarantee | Witness to Care About |
|---|---|---|
| **GET seats from cache** | Eventual with latency SLO | Reads can be stale after claim; UI must handle |
| **POST claim seat** | Conditional atomic operation at source | Two competing claims cannot both succeed |
| **GET authoritative claim status** | Strong/linearizable read in supported scope | Read starting after claim ACK must not see old AVAILABLE |
| **GET reporting dashboard** | Eventual or causal per contract | Converges once source stops changing |
| **PUT preferences then GET in session** | RYW | Same session writes OK then reads old state |
| **Read newsfeed across multiple nodes** | Monotonic reads/causal depending on UX | Having seen a newer post, never regress to older snapshot |
| **Transfer ownership across two items** | Transaction/isolation or coordinator | Write skew, lost update, duplicate claim |
| **Aggregate transaction read** | Snapshot/serializability if needed | Two reads inside a transaction observe an invalid state |

Choose witnesses based on **user-facing errors that are genuinely unacceptable**, rather than picking a strong model as a decorative label and forcing every screen to use the same read concern.

## 37. Two-Column Self-Proof Checklist for a Witness

Before putting a history into a test suite, fill out:

| Column A — Weak Model Allows | Column B — Strong Model Rejects |
|---|---|
| Which relations must the model preserve? | Which additional relations does the model require? |
| What order/visibility can be chosen? | What contradiction do the extra edges lead to? |
| Under what state is the read value valid? | Where does that value violate the specification? |
| Are the writes causally independent? | Is there a mandatory causal/real-time dependency? |
| Are extra implementation assumptions needed? | Could a hidden write/timeout explain it away? |

Example SC vs. LIN:

~~~text
Weak (SC):
  choose R(x)=0 before W(x)=1.
  each client has only one operation -> preserves program order.

Strong (LIN):
  W(x)=1 returned OK before R started
  -> must place W before R
  -> reading 0 is invalid.
~~~

Example causal vs. sequential:

~~~text
Weak (causal):
  Wx and Wy are independent; each client sees its own write,
  not yet the other's write.

Strong (SC):
  Wx < Ry0 < Wy < Rx0 < Wx
  -> cycle; no sequential order exists.
~~~

If **either column cannot be completed**, the history is not ready to serve as an explanation of model differences.

## 38. Common Misconceptions

| Misconception | Consequence | Right Approach |
|---|---|---|
| "Reading an old value always violates linearizability" | False conclusion when read overlaps write | Check response-before-invocation |
| "Any two differently named models always have a single-key witness" | Fails to construct SI/serializability distinction | Pick the right object/transaction scope |
| "A witness rejected by the strong model is enough" | The weak model might reject it too | Prove both halves |
| "One operation suffices to distinguish any models" | Lacks ordering/observation constraints | Determine the lower bound per model pair |
| "SC preserves real-time order across all clients" | Confused with linearizability | SC preserves program order within a global order |
| "Causal forces all concurrent writes into a common order" | Wrongly rejects store buffering/IRIW | Causal only enforces dependencies |
| "PRAM preserves all cross-writer dependencies" | Confuses per-writer order with causality | Add a read-from chain to distinguish |
| "RYW and monotonic reads are the same" | Misjudges session guarantees | Build two witnesses in two directions |
| "Serializable is always strict serializable" | Ignores real-time order | Use transaction T1 committing before T2 begins |
| "SI prevents all write skew" | Multi-row invariants can break | Design appropriate transactions/isolation |
| "Strong single-key CAS means multi-key workflows are atomic" | Duplicate claims or wrong totals | Distinguish operations from transactions |
| "Using QUORUM automatically gives linearizability" | Ignores protocol/read modes | Check the engine's exact guarantees |
| "DynamoDB GSI has the same strong semantics as base table" | Tests the wrong endpoint | State read path and consistency mode clearly |
| "Every retry is a harmless new operation" | `$inc` or payments get doubled | Use operationId/idempotency |
| "Timeout definitely means no write occurred" | Mistakenly drops completed effects | Mark UNKNOWN/pending |
| "Two local clocks give a system-wide order" | Adds false real-time edges | Use reliable barriers/causal messages |
| "A finite history proves eventual consistency" | Skips checking convergence | Distinguish compatibility from liveness |
| "Passing tests prove the property" | Overconfidence in finite testing | Scope conclusions to the tested workload |
| "Getting the final read right is enough" | Misses stale reads mid-execution | Record both invocation and response |
| "A cycle in any graph refutes all models" | Mixes up constraint types and scopes | Only use edges belonging to the model under test |

## 39. Practice Exercises

### Exercise 1 — Proving a Two-Operation Witness

Initially x=0. A write(x,1) returns OK at t=3; B starts reading at t=4 and receives 0 at t=5. Construct an order proving sequential consistency allows it, then point out the real-time edge causing linearizability to reject it.

### Exercise 2 — Changing Just One Edge

Keep the two operations from Exercise 1, but move B's read start to t=2, before A receives OK. The read still returns 0. Explain why the new history **can be linearizable** and give a candidate linearization point.

### Exercise 3 — Same Client

Client A writes x=1 OK then reads x=0, with no other writes. Why do both SC and LIN reject this? Which pair of models is better suited to use this history as a witness?

### Exercise 4 — Two Reads Overlapping a Write

W(x,1) executes from t=1 to t=10. R1 reads 1 during t=2..3; R2 reads 0 during t=4..5. Prove the cycle and state whether the history is linearizable.

### Exercise 5 — RYW and Monotonic Reads

Write two histories: one violating RYW without violating monotonic reads, and one violating monotonic reads without violating RYW. Explain why these two guarantees do not imply each other.

### Exercise 6 — Store Buffering

Initially x=y=0. P writes x=1 then reads y=0; Q writes y=1 then reads x=0. Draw the four-node graph and prove it cannot be sequentially consistent. Why can causal consistency still allow it?

### Exercise 7 — Adding a Dependency

In Exercise 6, add Q receiving a message sent by P after writing x and before Q writes y. What causal relation appears, and does the "two independent writes" argument still hold?

### Exercise 8 — IRIW

Two writers independently produce x=1 and y=1. Reader A sees x=1 then y=0; reader B sees y=1 then x=0. Write the chain of ordering inequalities leading to a cycle, and explain why this outcome does not necessarily violate causal consistency.

### Exercise 9 — PRAM vs. Causal

Client A writes x=1, Client B reads x=1 then writes y=1, Client C reads y=1 then reads x=0. Draw the causal edges and show why per-writer write order is insufficient to protect cross-writer dependencies.

### Exercise 10 — Eventual vs. Causal

One client writes x=1 then y=1; another client reads y=1 then x=0. Explain both halves of the witness and why this history alone does not prove replicas will converge later.

### Exercise 11 — Serializability vs. Strict Serializability

T1 writes x=1 and finishes committing, then T2 begins afterward yet reads x=0. Write the serial order allowed by pure serializability and the reason strict serializability forbids it.

### Exercise 12 — Write Skew

Two doctors are both on duty. T1 and T2 both see both doctors on duty and respectively take A and B off duty on two different rows. Show why SI can let both commit, yet no valid serial transaction order exists.

### Exercise 13 — Don't Confuse Consistency with Invariants

Two clients read stock=5, then each runs SET stock=1 and reports reserving 4 units. Write a linearization order for the individual reads/writes, then propose a CAS/conditional reserve operation to protect the no-oversell invariant.

### Exercise 14 — Pending Write

Write(x,1) times out, and afterward a read returns 1. Explain how to incorporate the pending operation into the proof, and why deleting the timed-out operation from the history can cause a checker to report falsely.

### Exercise 15 — Redis and Replicas

Primary receives SET x=1 and returns OK; a read starting afterward on a replica returns 0. Analyze the **read-path contract** rather than just the name Redis, and list additional questions about replication/failover/durability.

### Exercise 16 — MongoDB

Design a read-after-write test on the same document with an appropriate writeConcern. Compare a read with readConcern linearizable in a supported scope against a read from an eventual secondary. Which promise does the stale result violate, and which does it not violate?

### Exercise 17 — DynamoDB

An item is updated using UpdateItem, and afterward a Query on a GSI by status does not yet show the new value. Why must this not be treated as a counterexample against strong reads on the base table? If a claim API needs a unique decision, what condition must it use?

### Exercise 18 — Minimize History

A test has 1,000 operations and a checker flags it as non-linearizable. Describe how to drop unrelated operations, preserve invocation/response constraints, and check both **weak allowed** and **strong rejected** after each reduction step.

### Exercise 19 — Building a Harness Free of Skewed Clocks

Write a coordinator scenario guaranteeing A's write response occurs before B's read invoke, then record the history by operationId. Explain why merely comparing two timestamps taken from different local clocks is insufficient.

### Exercise 20 — Design Your Own Witness

Choose **one model pair** from the lesson and write a complete package:

1. Object specification and initial state.
2. List of clients, operations, invocations, responses.
3. Required orders by program order/real-time/causality.
4. Order/visibility proving the weak model allows it.
5. Contradiction proving the strong model rejects it.
6. A way to remove redundant operations and why it remains a witness.
7. How to run the test, control hidden writes, and handle UNKNOWN outcomes.

### Exercise 21 — Incomparable Models

Suppose system A guarantees RYW but not monotonic reads, while system B guarantees monotonic reads but not RYW. Write two distinguishing histories in opposite directions. Why can't you conclude A is "stronger than" B from a single read?

### Exercise 22 — Convergence Level and Time Bounds

A read model is advertised as eventual with no convergence deadline commitment; product stakeholders want to claim "data is never stale by more than 2 seconds". Distinguish a finite history compatible with eventual consistency from a **bounded staleness** test. What additional timing/freshness measurements are needed to verify the 2-second promise?

---

**Conclusion:** To distinguish two consistency models in NoSQL, start from the **operation specification and the ordering constraints added by the stronger model**, then craft a **small yet sufficiently constrained history** whose outcomes are **allowed by the weaker model and rejected by the stronger model**. For linearizability, the decisive edge is usually **a write returning OK before a read starts**; for sequential consistency, **program-order and read-value constraints** can form a cycle; for causal consistency, you must track **read-from and cross-client dependencies**; for transactions, you must examine **serial order, real-time order, and multi-row conflicts**. A reliable witness must declare **initial state, keys, clients, invocation/response, outcomes, pending operations, and API scope**, while ruling out hidden writes or alternative interpretations. Only after proving it on paper should you turn it into a barrier-orchestrated test with a history log and checker. **The smaller the history and the clearer the proof, the harder it becomes for implementation details to obscure the difference between two models.**
