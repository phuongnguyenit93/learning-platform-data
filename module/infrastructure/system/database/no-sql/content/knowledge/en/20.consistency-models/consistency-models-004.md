# Sequential Consistency and Common Observation Order in NoSQL

## 1. Why Can Multiple Clients Reading One System Disagree on Order?

Suppose an application has two attributes initially equal to `0`:

```text
order.approved = 0
order.published = 0
```

A worker always **approves first and publishes afterward**:

```text
Worker A:
    WRITE approved = 1
    WRITE published = 1
```

Client B executes in order:

```text
    READ published -> 1
    READ approved  -> 0
```

If both writes belong to the same thread A and both reads belong to the same thread B, this outcome is problematic: B saw the **later** change without seeing the **earlier** change from A's own sequence of operations.

A consistency model used to analyze this question is **sequential consistency (SC)**.

Intuitive idea:

> Every read/write operation must be explainable as if all operations executed in **one common sequential order**, and that order preserves **each client/process's own program order**.

The subtle point is that SC **does not require** that common order to match real-time order across different clients. Thus SC differs from **linearizability**, even though both rely on the idea of a common order.

In NoSQL, this matters greatly across multiple replicas, partitions, read models, sessions, and APIs with different consistency modes. A single successful read or a replica “having received the update” does not prove the overall read/write history satisfies sequential consistency.

## 2. Two Core Conditions of Sequential Consistency

To state it precisely, consider a **history** \(H\) of reads and writes performed by multiple processes/clients on shared objects.

Sequential consistency requires the existence of **one total order** \(S\) of operations (a *sequential history*) such that:

1. **Preserves *program order***: if the same process A executes operation \(a\) before operation \(b\), then \(a\) must precede \(b\) in \(S\).
2. **Respects the object's sequential specification**: each read in \(S\) must return a value valid if operations were executed **one by one in \(S\)**. For a simple read/write register, a read returns the value of the most recent preceding write in \(S\), or the initial value if no write precedes it.

Notation:

\[
\exists S:
\quad S \text{ is a valid total order}
\quad\land\quad
\forall p,\; S|_p = H|_p
\]

Here \(S|_p\) is the projection of the common order onto process \(p\)'s operations, and \(H|_p\) is that process's program order. In addition to preserving per-process order, \(S\) must also be valid under the object's read/write semantics.

We can picture it as:

```text
Actual execution history (concurrent clients)

Client A:   W(x=1) ---------- W(y=1)
Client B:       R(x)=1 ----------- R(y)=1
Client C:            R(y)=0

One logical order explaining the results:

W(x=1) -> R(x)=1 -> R(y)=0 -> W(y=1) -> R(y)=1
```

This order keeps A's `W(x)` before `W(y)`, keeps B's `R(x)` before `R(y)`, and produces the right values for every read. It is **a witness** for SC on the illustrated history.

### “Common Order” Does Not Have to Be a Physical Log File

The definition requires **that a logical order can exist** explaining the history. It does not force every architecture to maintain a single global log with unique timestamps. A system might use a sequencer/unified log, another coordination mechanism, or simply only permit histories for which a valid order exists.

What matters is **the observable property**, not the name of an infrastructure component.

### “Common” Does Not Mean Every Client Sees the Same Version at the Exact Same Second

Clients may read at **different positions** along the logical order. SC does not require them to simultaneously see the exact same latest prefix by wall clock. However, all read outcomes must still **be jointly explainable by a single total order** that preserves each client's program order.

## 3. What Program Order Is—and Is Not

**Program order** is the order in which a single process/session executes operations that the program explicitly sequenced before–after.

Example:

```text
Client A:
    W(x=1)  ->  W(y=1)

Client B:
    R(y)    ->  R(x)
```

In every valid order \(S\):

\[
W_A(x=1) <_S W_A(y=1)
\]

\[
R_B(y) <_S R_B(x)
\]

Yet there is **no direct program-order constraint** between an operation of A and an operation of B merely because A's wall-clock time was earlier than B's. That is what linearizability adds, not a general requirement of SC.

### Concurrent Requests Within the Same Application

Do not assume every call from the same application automatically has a strict order. Consider Java spawning two concurrent tasks:

```java
CompletableFuture<Void> first = CompletableFuture.runAsync(
    () -> repository.write("x", 1)
);
CompletableFuture<Void> second = CompletableFuture.runAsync(
    () -> repository.write("y", 1)
);
CompletableFuture.allOf(first, second).join();
```

This example only illustrates async APIs (assuming an application-defined `repository`). The two writes do not automatically gain a `W(x)`-before-`W(y)` ordering just because the line creating `first` sits above the line creating `second`: both execute concurrently. To establish program order, the program must create a real **dependency/happens-before** edge, such as awaiting `first` before starting `second`.

When testing SC, record **each client's exact operation order**, rather than inferring order from timestamps across two independent processes.

## 4. Stale Read After ACK: SC Can Permit It, Linearizability Cannot

Consider a register initially `x=0`:

```text
Real time:

Client A:  W(x=1) ---- ACK
                            \
Client B:                    R(x) ---> 0
```

Suppose A received ACK **completely before** B began reading. The two operations belong to **two different clients**.

Under SC, we can pick the logical order:

```text
R_B(x) -> 0    before    W_A(x=1)
```

This logical order differs from real-time order, yet preserves each client's program order and returns valid values. **Therefore, B reading an old value after A's ACK alone is not enough to prove an SC violation.**

For **linearizability**, the extra condition is:

> If operation A finishes before operation B starts in real time, A must precede B in the linear order.

Hence in this example, **linearizability forbids** B from reading `0` if no other write reset `x` to `0`.

### However, Within the Same Client It Is Different

```text
Client A:
    W(x=1) -> ACK -> R(x) -> 0
```

If no other write explains `0`, this history **violates SC**, because program order forces `W(x=1)` before `R(x)`, so the read must see `1`.

**Key distinction:**

- After **another client's** ACK: SC does not enforce cross-client real-time order.
- Reading after **the same client/process's** own write: program order must be preserved.

If requests hop across threads/sessions where the program needs read-your-writes, design the backend to preserve that ordering relation; never assume random routing across replicas will maintain it automatically.

## 5. Valid Example: Clients Reading at Different Logical Points

Initially `x=0`, one client writes `x=1`:

| Client | Operation Sequence |
|---|---|
| A | `W(x=1)` |
| B | `R(x)=0`, then `R(x)=1` |
| C | `R(x)=1` |

A feasible total order:

```text
R_B(x)=0
   |
   v
W_A(x=1)
   |
   v
R_B(x)=1
   |
   v
R_C(x)=1
```

It keeps B reading `0` before `1`, and no read asks for an impossible value under the order.

Here SC **does not specify** after how many milliseconds B must switch from `0` to `1`. It is a condition on **history ordering and validity**, not a replication-lag SLA.

## 6. Impossible Example: Seeing Published Without Seeing Approved

Initially `approved=0`, `published=0`.

```text
Process A:
    W(approved=1)     (A1)
    W(published=1)    (A2)

Process B:
    R(published)=1    (B1)
    R(approved)=0     (B2)
```

From A's program order:

\[
A1 <_S A2
\]

For B to read `published=1`, A2 must precede B1:

\[
A2 <_S B1
\]

From B's program order:

\[
B1 <_S B2
\]

For B to read `approved=0`, when only A1 writes `approved=1` and no other writes occur, B2 must precede A1:

\[
B2 <_S A1
\]

Combining them:

\[
A1 <_S A2 <_S B1 <_S B2 <_S A1
\]

This is a **precedence cycle**, which cannot be a valid total order. Therefore the history is **not sequentially consistent**.

### Assumptions of This Example

This conclusion rests on assuming:

- Both attributes started at `0`.
- No hidden write reverted `approved` back to `0`.
- B read `published` before reading `approved` in program order.
- Operations behave as register reads/writes under the specified semantics.

If a third write like `W(approved=0)` exists, the entire history must be re-evaluated; **you cannot draw conclusions from a partial log missing writes**.

## 7. The “Store Buffering” Litmus Test: Can Both Read 0?

A standard test pattern:

```text
Initially: x=0, y=0

Process P1                Process P2
-----------               -----------
W(x=1)                    W(y=1)
R(y) -> 0                 R(x) -> 0
```

From program order:

\[
W_1(x) <_S R_1(y)
\]

\[
W_2(y) <_S R_2(x)
\]

For `R_1(y)=0`, the read must precede `W_2(y)`. For `R_2(x)=0`, the read must precede `W_1(x)`.

Thus:

```text
W1(x) -> R1(y)=0 -> W2(y) -> R2(x)=0 -> W1(x)
```

A cycle appears. **Both reads returning 0 is forbidden under SC** assuming only those two writes occurred.

If a distributed data store lets each client write to its own replica and read from another stale replica, you can sometimes observe a history like this. That is a clear sign the behavior cannot be explained by a system-wide sequential order.

### Other Outcomes That Can Be Valid

```text
P1 reads y=1, P2 reads x=0
```

Try the order:

```text
W2(y) -> W1(x) -> R1(y)=1 -> R2(x)=0 ?
```

That candidate order **is wrong**, because if `W1(x)` precedes `R2(x)`, then `R2(x)` would have to return `1`. A valid order is:

```text
W2(y) -> R2(x)=0 -> W1(x) -> R1(y)=1
```

It preserves P2's program order (`W2(y)` before `R2(x)`) and P1's (`W1(x)` before `R1(y)`). One read returning `1` and the other returning `0` is explainable.

**Lesson:** never judge a pair of values just by a hunch of “looks stale”; try to construct **a single total order** for all operations, or prove a constraint cycle exists.

## 8. IRIW: Two Observers See Two Independent Writes in Opposite Orders

**IRIW** (*Independent Reads of Independent Writes*) uses two independent writes and two readers:

```text
Initially x=0, y=0

P1                  P2
--                  --
W(x=1)              W(y=1)

P3                  P4
--                  --
R(x) -> 1           R(y) -> 1
R(y) -> 0           R(x) -> 0
```

P3 saw `x=1` without seeing `y=1`. P4 saw `y=1` without seeing `x=1`.

Label them:

- `Wx`: P1 writes `x=1`.
- `Wy`: P2 writes `y=1`.
- `P3x` then `P3y`: P3's two reads in order.
- `P4y` then `P4x`: P4's two reads in order.

From P3's observations:

\[
Wx <_S P3x <_S P3y <_S Wy
\]

From P4's observations:

\[
Wy <_S P4y <_S P4x <_S Wx
\]

This implies `Wx < Wy < Wx`, impossible.

**Conclusion:** this IRIW history **is not SC**. It shows why “each key looks ordered on its own” is still insufficient for operations across **multiple keys** to share one common observation order.

### Note the Boundary With Per-Object Linearizability

Do not confuse **per-key sequential consistency** with **per-key linearizability**. Sequential consistency in general **is not compositional**: each individual object can have a valid sequential order while the combined multi-object history has no global order.

Linearizability, for properly defined independent objects under the same history model, **is compositional**: if each object is linearizable, the composed system is linearizable for individual operations. Yet even that property **does not create an atomic multi-key transaction**; a multi-operation workflow can still interleave with other operations.

These are two separate questions: “is each per-key operation linearizable?” and “is a group of keys updated/read atomically as one unit?”

## 9. A Shared Write Order Alone Is Not Enough If Reads Observe Wrong States

A system may commit **all writes** into one log:

```text
Log:
  101: W(x=1)
  102: W(y=1)
```

Yet suppose replicas serve reads from states that are **not valid prefixes** of that log:

```text
Replica A applied write 101, not 102: x=1, y=0
Replica B applied write 102, not 101: x=0, y=1
```

Two observers can reproduce the IRIW history above.

**A global write order is helpful, but insufficient if reads are served from replicas applying updates out of order.** To preserve a common observation order, reads must align with the write order—for instance, reading an ordered **prefix** while maintaining session monotonicity across replica switches.

If write 102 was applied while skipping 101, the replica **does not** represent a log prefix. That design breaks expectations if the system is supposed to provide SC across those keys.

## 10. Comparing Sequential Consistency and Linearizability

Both models are frequently mislabeled together as “strong consistency.”

| Property | Sequential Consistency | Linearizability |
|---|---|---|
| Single total order explaining the history | Yes | Yes |
| Preserves each process's program order | Yes | Yes, under appropriate operation specs |
| Preserves real-time order between **non-overlapping** operations | **Not required** | **Mandatory** |
| Can a read after another client's ACK return an old value? | Possibly, if explainable by a valid sequential order | No, if the read starts after the write completed and no other write intervened |
| How long must a client wait to see a write? | No time bound in definition | No latency bound, but constrains outcomes by real time |
| Compositional across independent objects | Generally no | Yes |
| Automatically ensures atomic multi-key transactions? | No | No, if operations/keys are independent |

### How to Remember

**Sequential consistency:** “There is one shared sequential history that all clients can agree on, preserving each client's command order.”

**Linearizability:** “In addition to that shared history, anything that **finished before a new operation started** must appear before it.”

A linearizable system satisfies a stricter constraint than SC for read/write histories in this model. The converse does not hold.

### Common Timing Trap

```text
A: W(x=1) completes at 10:00:01
B: R(x)=0 starts at 10:00:02
```

If A and B are different processes, SC **can** order `R_B` before `W_A` to explain the history. Linearizability **cannot**.

However, if B executes two consecutive reads `R(x)=1` and then `R(x)=0` with no write resetting `x` to 0, **SC forbids it too**, because B's two reads cannot be kept in program order within any valid history.

## 11. Causal Consistency and SC

**Causal consistency** preserves the order of causally related operations; **causally unrelated** operations may be observed in different orders by different replicas/clients.

A causal relationship can arise from:

1. **Program order:** the same process writes `approved=1` then `published=1`.
2. **Read-from:** B reads A's update and writes a result depending on it.
3. **Transitivity:** if A causes B and B causes C, then A causes C.

Example:

```text
Alice: WRITE comment="Ready"
Bob:   READ comment="Ready"
Bob:   WRITE reply="Approved"
```

A causal model must not let an observer see `reply="Approved"` without being able to observe its causal prerequisite `comment="Ready"`, according to the system's causal visibility semantics.

### Does Causal Consistency Require One Global Order?

**No.** Two independent writes `W(x=1)` and `W(y=1)` may have no causal link. Different observers can see them in opposite orders as long as protected causal relationships are preserved.

SC is stronger in **requiring a single total order explaining every operation**, rather than only a partial order over dependent operations.

IRIW is an especially memorable example: two independent writes to `x` and `y` can be observed in different directions under models permitting that divergence, yet **cannot both be explained by one SC total order**.

### Why Does “Causal” Sound Strong Yet Can Be Weaker Than SC?

“Causal” states **what must stay ordered**; “sequential” states **whether the entire history fits one valid sequence**. Any global total order automatically respects read-from/program-order dependencies in the history, whereas many divergent observations of independent writes are causally valid yet not SC-valid.

## 12. Eventual Consistency and Session Guarantees

**Eventual consistency** emphasizes that if new updates stop and the system runs under assumed progress conditions, replicas will eventually **converge**. It does not inherently require that at every instant multi-client reads can be serialized into an SC history.

Example:

```text
Write x=1
Replica A received it
Replica B has not yet
Client B reads B -> 0
Later, B receives update -> 1
```

A stale read **alone does not prove an SC violation** right after another client wrote; yet eventual consistency **can** permit richer anomalies (such as cross-key anomalies) that SC forbids.

### Common Session Guarantees

| Session Guarantee | Brief Meaning |
|---|---|
| **Read-your-writes** | After a client writes, its subsequent reads do not miss that write per contract |
| **Monotonic reads** | A client never reverts to an older snapshot than it already observed |
| **Monotonic writes** | A later write from the same client is not applied before an earlier one per contract |
| **Writes-follow-reads** | A write depending on a read is ordered consistently with the data read |

Session guarantees shield users from many confusing anomalies, yet **do not automatically establish a shared global sequential order across multiple clients and multiple keys**.

For example, each client seeing non-decreasing versions per session can still fail if clients observe **incompatible** subsets of updates across multiple keys.

### Safety vs. Liveness

SC is a **safety property** over operation histories: a single invalid read outcome is a counterexample. Eventual convergence is a **progress guarantee** under assumptions of quiescence and live execution.

So you should not rank all properties on a single linear scale as if they measured one quantity. Always state **the dimension being compared**: read/write order, real-time freshness, convergence, availability, or durability.

## 13. How Does Sequential Consistency Differ from Serializability?

Both terms involve a sequential order, yet **the unit being ordered differs**.

### Sequential Consistency

Typically applies to **operations on shared objects**, such as register/key reads and writes or operations with a sequential object spec. Each process's operations must preserve program order in a logical sequence.

### Serializability

Applies to **transactions**. A concurrent execution history must be equivalent to some **serial order of transactions**, such that each transaction's effects appear as a unit under isolation semantics.

Example transfer transaction:

```text
T1:
    Debit Account A 100
    Credit Account B 100
```

If those two operations interleave with another transaction so that a transaction reads state incompatible with any serial transaction order, the history may fail serializability.

### SC Does Not Create Multi-Key Transactions

```text
P1: W(a=90) ; W(b=110)
P2: R(a)=90 ; R(b)=100
```

Suppose initially `a=100, b=100`. A common order:

```text
W(a=90) -> R(a)=90 -> R(b)=100 -> W(b=110)
```

is **completely valid under SC**: P2 observed an intermediate state between the two writes. If the business requires both balances to change **atomically together**, you need transactions or suitable invariant design. Sequential consistency on individual operations **does not provide group atomicity**.

### Strict Serializability

**Strict serializability** combines transaction-level serializability with real-time order for non-overlapping transactions. It matches the intuition “transactions execute atomically in real-time order” more closely than SC.

| Property | Primary Unit | Cross-Client Real-Time Order |
|---|---|---|
| Sequential consistency | Operation / object call | Not required |
| Linearizability | Operation / object call | Yes |
| Serializability | Transaction | Not required |
| Strict serializability | Transaction | Yes |

None of these should be confused with **durability**: transactions can be ordered properly while data is still lost if ACK/persistence settings do not survive the corresponding crash class.

## 14. Total Order Does Not Mean All Keys Update Simultaneously

In SC, total order is an order of **individual operations**, not grouping them into one transaction. One client can observe state **between** two writes of another client.

Valid example:

```text
Initially x=0, y=0

P1: W(x=1) -> W(y=1)
P2: R(x)=1 -> R(y)=0
```

Sequential order:

```text
W(x=1) -> R(x)=1 -> R(y)=0 -> W(y=1)
```

This order preserves program order and is completely valid.

Compare with section 6:

```text
P1: W(x=1) -> W(y=1)
P2: R(y)=1 -> R(x)=0
```

which has **no** valid order.

The two cases differ solely by **the order of P2's reads**. Always analyze the actual history rather than only looking at the set of final values that appeared.

## 15. Architecture of a Global Sequencer or Unified Log

One way to implement **a common order** is routing operations through a sequencer:

```text
                Client A      Client B       Client C
                   \             |             /
                    \            |            /
                     v           v           v
                        Global Sequencer
                                |
                                v
                      Ordered Operation Log
                       [101] W(x=1)
                       [102] W(y=1)
                       [103] R(x)
                                |
                   +------------+------------+
                   |                         |
                   v                         v
             Replica A                  Replica B
          apply 101,102,103          apply ordered prefix
```

A sequential log helps:

- Assign a stable order to writes.
- Distribute changes to replicas in the same sequence.
- Track which **log position** each replica has applied.
- Use version/read tokens so clients never move backward to an earlier position.

Yet **reads** still matter: if reads inspect non-prefix snapshots or a client routes to a replica behind its prior version, the system can lose SC guarantees.

### What If the Sequencer Is Linearizable?

A leader/consensus log paired with real-time read barriers can provide **linearizability**, which is stronger than SC. That is an architectural choice; SC **does not force** every read to wait on a global linearizable read barrier if only program order and a common sequential order are needed.

### Costs

- A single coordination path can become a bottleneck.
- Latency grows from network hops, batching, or waiting for log positions.
- Failover must protect committed order and prevent history forks.
- Replication lag requires version-aware read routing.
- Across multiple geographic regions, every coordinated decision adds round-trip latency.

Not every NoSQL workload needs cluster-wide SC; many workloads only need strong consistency within **one aggregate** and eventual consistency in projections.

## 16. Limitations of Per-Partition Logs

A system may partition data:

```text
Partition 0 log:  x=1, x=2, ...
Partition 1 log:  y=1, y=2, ...
```

Each partition has its own event sequence. That **does not automatically create a total order across both partitions**, especially when readers access the two partitions in different orders.

### Kafka as an Ordering-Scope Example

In a partitioned broker like Kafka, records are ordered **within one partition** by offset. There is no single global offset ordering every record across all partitions of a topic or across topics.

Sending events for the same aggregate under **the same partition key** preserves per-aggregate order under corresponding producer/consumer conditions. It **does not turn all reads/writes across MongoDB, Redis, search, and brokers into a global SC history**.

When invariants span multiple partitions, you typically need:

- An appropriately scoped transaction coordinator / source.
- An aggregate state machine holding the decision state.
- Conditional transfer/reservation protocols.
- Or accepting eventual consistency with explicit compensation/reconciliation.

An ordered event log also does not automatically provide **atomic multi-key transactions** on downstream targets.

## 17. Replication, Replica Lag, and Session-Aware Reads

Suppose a write committed at the primary while a secondary lags:

```text
Primary:   logPosition = 105
Replica A: logPosition = 105
Replica B: logPosition = 103
```

Client A wrote/read at position 105. If A's next request hits B and reads snapshot 103, the client can experience a **monotonic-read / read-your-writes violation**.

One design pattern carries a **session position token**:

```text
Client sends request with minPosition = 105
          |
          v
Router picks replica with applied >= 105
          |
       or waits / falls back to primary
          |
          v
Returns data meeting the requested position
```

This token is not automatically a universal standard API across every NoSQL store; it illustrates **read barriers or version watermarks**. With multiple independent shards/logs, a single global integer may not exist; vector metadata or stronger coordination is required.

**Warning:** maintaining read-your-writes and monotonic reads per session alone does not prove a global sequential order for the whole system. You must also inspect how all keys and replicas establish shared ordering.

### Are Sticky Sessions Enough?

Pinning a client to one replica can avoid some read regressions, yet:

- Replicas might apply writes in different orders than other replicas.
- Failover switches the active replica.
- Data spans multiple shards.
- Another service may read from a cache/search index with its own consistency.

Hence sticky routing is **one tool**, not a certification of SC.

## 18. Evaluating SC When Using Real NoSQL Systems

Never label an entire product “SC” or “not SC” from its name. Specify **API, object, topology, read/write settings, and operation type**.

### MongoDB

MongoDB provides `readConcern`, `writeConcern`, and session semantics. An atomic single-document update does not mean all reads across all secondaries immediately see the update simultaneously. Causal-consistent sessions are a different contract from forcing every client and key into one global SC history.

When strong guarantees are needed at a decision point, specify read/write concerns and topology; never infer multi-document SC or cluster-wide linearizability from a plain `findOne`.

### DynamoDB

DynamoDB provides strongly consistent read options **where supported**, while GSIs and cross-region replication carry their own eventual properties. Correctness of a single-item lookup does not establish a single shared observation order across APIs, indexes, regions, and workflows.

When updating or checking invariants across multiple items, examine transaction/conditional write APIs rather than relying on filters and GSI queries alone.

### Cassandra

Cassandra uses replication factors and consistency levels like `ONE`, `QUORUM`, and `LOCAL_QUORUM`; those tune replica participation per operation. They do not create one global total order for all operations across all partitions.

From `R+W>RF` under idealized assumptions, you also **cannot infer** global SC or cross-partition linearizability under real concurrency, timestamps, reconciliation, topology changes, and failure modes.

### Redis

A Redis primary processes commands in server order and provides atomic execution for individual commands. Yet replication is usually asynchronous; replica reads and failovers change what clients see. **A command order on the primary** does not automatically make all topology/cache read paths SC.

If business logic needs multiple changes to apply atomically in Redis, choose `MULTI/EXEC`, Lua scripts, or appropriate primitives and understand their scope. Atomicity inside Redis is not a distributed transaction shared with MongoDB or a message broker.

### Graph and Search

Graph databases may provide transaction and consistency semantics per topology, yet traversing multiple nodes/edges is not automatically a strong snapshot just because a query uses `MATCH`. Asynchronously updated search indexes are usually **read models**; refresh lag must not be mistaken for source SC guarantees.

### Pre-Commitment Checklist Table

| Must Specify | Example Questions |
|---|---|
| Protected object | One key, one partition, one collection, or multiple keys? |
| Read path | Primary, secondary, GSI, cache, search, local replica? |
| Write path | Where is ACK issued, which quorum, which commit? |
| Client ordering | Session tokens, monotonic reads, program-order routing? |
| Multi-key ordering | Shared log/coordinator or independent per-shard logs? |
| Failover | Can ACKed writes be rolled back or reordered? |
| Read–write overlap | What may a read overlapping a write return? |
| Transactions | Are multiple operations grouped into one atomic unit? |

**Never use documentation for a single read API to declare a consistency model for every component in the system.**

## 19. Sequential Consistency Does Not Solve Durability

SC verifies **observed values and ordering**, without specifying:

- Whether writes were fsynced durably to disk.
- Whether replicas exist across AZs/regions.
- How much data could be lost during backup restore.
- Which ACKs survive a crash.
- Whether a cache holds data past its TTL.

For instance, a system could serve every read from one consistent leader yet return ACKs before logs flush durably; after a crash, some ACKed writes vanish. **Durability** and **consistency** are separate evaluation axes.

Conversely, ultra-durable backups do not magically make reads from lagging replicas sequentially consistent.

When analyzing failovers, define which history is evaluated, which writes completed, and what the system promised for them. An ACKed write getting rolled back can violate consistency/durability contracts depending on the model and API; you cannot brush it off as “it's eventual so it's normal” when the application requires strong guarantees.

## 20. Observation Order vs. Access Control: Never Substitute SC for Authorization

Suppose a document's permissions are revoked at the source, while a search index or cache has not updated yet. Even if read/write operations have an SC explanation in some scope, the API can still **leak data** if it skips current authorization checks.

For sensitive invariants:

- Derive `tenantId` from the authenticated identity.
- Check permissions at data delivery time against an authoritative source or fail-closed equivalent.
- Version/epoch access policies if needed.
- Never treat “the projection will receive the revoke event eventually” as sufficient security enforcement.

**Consistency models and authorization policies solve different questions.** A globally ordered system can still return **data the user is forbidden to read** in perfect order if authorization is checked incorrectly.

## 21. Testing Sequential Consistency Using Histories, Not Timestamps Alone

A test harness can log:

```text
operationId
clientId / processId
programSequence
operationType (READ/WRITE)
key
writeValue
readReturnedValue
startTime, endTime (to check linearizability if needed)
readReplica / requestRoute (for investigation)
```

For SC, the checker attempts to find **one total order** satisfying:

1. Each process preserves its `programSequence`.
2. Every read returns a value matching sequential execution in that order.

Timestamps can be logged for diagnostics, yet **must not force every operation of Client A before Client B just because `endTime < startTime`** when checking **pure SC**. That is linearizability's constraint.

### 21.1. A Mini Checker for Small Histories

The Python snippet below uses brute force for **simple registers initialized to 0**, suitable only for tiny histories without transactions:

```python
from itertools import permutations

# Each entry: (client, kind, key, write_value, read_result)
# Appearance order for the same client represents program order.
history = [
    ("P1", "W", "x", 1, None),
    ("P1", "R", "y", None, 0),
    ("P2", "W", "y", 1, None),
    ("P2", "R", "x", None, 0),
]

def is_sequentially_consistent(operations, initial=None):
    initial = dict(initial or {"x": 0, "y": 0})
    count = len(operations)

    for order in permutations(range(count)):
        position = {op_index: rank for rank, op_index in enumerate(order)}

        # Preserve each client's program order.
        if any(
            operations[i][0] == operations[j][0]
            and position[i] > position[j]
            for i in range(count)
            for j in range(i + 1, count)
        ):
            continue

        state = dict(initial)
        valid = True

        for index in order:
            _, kind, key, value, result = operations[index]
            if kind == "W":
                state[key] = value
            elif kind == "R":
                if state.get(key) != result:
                    valid = False
                    break
            else:
                raise ValueError("Unknown operation")

        if valid:
            return True, order

    return False, None

print(is_sequentially_consistent(history))
# (False, None) - store buffering, both reads returned 0.
```

With \(n\) operations, searching \(n!\) permutations quickly explodes. Real checkers use constraint solving, cycle detection, handling of incomplete operations, concurrency awareness, and complex object specifications. This toy script merely clarifies what **“there exists an order”** means.

### 21.2. SC History That Is Not Linearizable

Replace `history` with:

```python
history = [
    ("A", "W", "x", 1, None),
    ("B", "R", "x", None, 0)
]
```

`is_sequentially_consistent` returns `True` because B's read can be placed before A's write. If we know **A's write finished before B's read started**, that same history **is not linearizable**. The SC checker above intentionally ignores timestamps.

### 21.3. Do Not Certify Production From One Small History

One history showing no SC violation **does not prove the system is always SC**. You must test contention, failovers, replica switches, cross-key patterns, and lag across real product API routes. A single-client single-key test almost never exposes complex global ordering bugs.

## 22. Designing Workloads and Litmus Tests for NoSQL

### Group A — Program Order

```text
Client 1: W(x=1); R(x)
Expected under SC if no competing write x=0: R(x)=1
```

This tests read-your-writes within the same session/access path.

### Group B — Message Passing

```text
Client 1: W(payload=1); W(flag=1)
Client 2: R(flag)=1; R(payload)=0
```

With two ordered writes and no hidden writes, this outcome **violates SC**. This test catches replicas exposing a new flag alongside a stale payload in an order that cannot be serialized.

### Group C — Store Buffering

```text
Client 1: W(x=1); R(y)=0
Client 2: W(y=1); R(x)=0
```

Both reads returning 0 **has no SC witness**.

### Group D — Independent Writes, Independent Readers

```text
Client 1: W(x=1)
Client 2: W(y=1)
Client 3: R(x)=1; R(y)=0
Client 4: R(y)=1; R(x)=0
```

This is IRIW; it tests shared ordering across **multiple keys**.

### Group E — Failover and Session Migration

```text
Client A: W(x=1) -> ACK
Failover/reroute
Client A: R(x) -> ?
```

If no write reset `x` to 0 and the API promises per-client program order, reading 0 can violate SC for this history. Distinguish:

- Was the write actually acknowledged/committed per contract?
- Did the read belong to the same logical client/session?
- Did another request write `0`?
- Did replica/failover drop an ACKed update?

### Group F — Multi-Key Transaction

```text
Transaction T: W(a=90), W(b=110)
Reader: R(a)=90, R(b)=100
```

Reads like this **can be explained under operation-level SC**. If both fields must transition together, tests must verify **transaction-level serializability / atomic visibility** per contract, not just SC.

### When Injecting Faults

Run experiments in an isolated environment with synthetic data—never kill nodes or power off production. Store test histories independently of the datastore under test; if test logs are lost during a crash, your conclusions will lack evidence.

## 23. Workflow for Analyzing a Suspected SC Violation

A manual approach:

**Step 1 — Define the object model.** What are the initial values of each key? Are any reads/writes/transactions missing from the history?

**Step 2 — Add program-order edges.** Draw arrows between consecutive operations of each client.

**Step 3 — Derive edges from read values.** If `R(x)=1` and only `W(x=1)` produces that value, the write must precede the read in the common order. If `R(x)=0` and no write resets `x` to 0, the read must precede the first write changing `x` away from 0.

**Step 4 — Search for a total order.** Interleave each client's sequence while checking read outcomes.

**Step 5 — If constraints form a cycle, no witness exists.** Examples: message passing or store buffering.

**Step 6 — If a witness exists, SC is not violated by this history.** It could still fail linearizability or business invariants.

**Step 7 — Separate consistency from permissions and durability.** Another client reading stale data after an ACK may be valid under SC yet forbidden by product SLA; non-atomic transfers need transactions, not merely global ordering.

**Step 8 — Verify actual API configuration.** Is the reader hitting a secondary, GSI, or cache? Are read concerns or session tokens used? How many shards and replicas exist? Those details determine what the system actually guarantees.

## 24. Common Misconceptions

| Misconception | Accurate Understanding |
|---|---|
| “Sequential = every operation follows wall-clock order” | SC preserves program order and a shared history, **without requiring cross-client real-time order** |
| “Having a global write log guarantees SC” | Reads must also align with a valid sequential order |
| “Two replicas returning different versions violates SC” | Can be valid if all reads still fit one common history |
| “Stale read after another client's ACK definitely violates SC” | That boundary distinguishes SC from linearizability |
| “Read-your-writes is enough for SC” | A single session guarantee does not create a cross-client/cross-key total order |
| “If each key has its own order, the whole system is SC” | Sequential consistency **is not compositional** |
| “Per-key linearizability cannot compose into a linearizable system” | For independent objects, **linearizability is compositional**; yet still does not create atomic multi-key transactions |
| “SC guarantees paired fields change simultaneously” | Individual operations can still interleave; transactions/atomic grouping are required |
| “SC and serializability are the same” | Units differ: operations vs. transactions |
| “Quorum always implies multi-key SC” | Consistency level / write concern does not replace a global history proof |
| “Kafka offsets make the whole system SC” | Offsets are per partition, not a global order across every DB/API |
| “Sticky sessions are enough to guarantee SC” | Only helps certain session guarantees; does not coordinate all replicas |
| “Every NoSQL datastore is always eventually consistent” | Guarantees depend on API, configuration, scope, and topology |
| “SC means data can never be lost” | Durability is an orthogonal dimension |
| “Common observation order means every UI updates immediately” | SC has no latency bound in its definition |
| “One clean test run proves SC” | You must stress multi-client histories, cross-key interactions, failovers, and routing |

## 25. Practice Exercises

### Exercise 1 — SC or Not?

Initially `x=0`. A executes `W(x=1)`. B executes `R(x)=0`, then `R(x)=1`. No other operations occur. Can a valid sequential order be constructed? Write it out.

*Hint:* B reads 0, A writes 1, B reads 1.

### Exercise 2 — SC but Not Linearizable?

A writes `x=1` and receives ACK at 10:00:01. B starts reading at 10:00:02 and returns `0`. No other writes occur. Why does this scenario fail to refute SC yet refute linearizability?

### Exercise 3 — Program Order

The same client A writes `x=1`, receives ACK, and then reads `x=0`; no other write occurs. Does the history satisfy SC? If both calls were dispatched concurrently from two separate threads, could you still assume the same program-order edge?

### Exercise 4 — Message Passing

Writer writes `payload=1` then `flag=1`. Reader reads `flag=1` then `payload=0`. Diagram the four operations, derive ordering constraints, and prove the cycle.

### Exercise 5 — Store Buffering

P1 writes `x=1`, reads `y=0`. P2 writes `y=1`, reads `x=0`. Initially `x=y=0`. Can this outcome be explained under SC? Try building an order and show the contradiction.

### Exercise 6 — IRIW and Compositionality

P1 writes `x=1`, P2 writes `y=1`. P3 reads `x=1` then `y=0`. P4 reads `y=1` then `x=0`. Why can each key look valid under its own order while the combined history is not SC? Compare with linearizability's compositionality.

### Exercise 7 — Atomic Transactions

P1 writes `balanceA=90` then `balanceB=110` via two separate updates. P2 reads `90` and `100`. Does this contradict SC? If the business requires total assets to stay consistent as one transfer, what else is needed?

### Exercise 8 — Read Barriers

A client already observed log position 105, then gets routed to a replica applied only up to 103. Give two ways to reduce read regressions and explain why sticky sessions or per-session tokens alone do not prove global SC.

### Exercise 9 — Kafka Partitions

Event `OrderSubmitted` is in partition 0 and `PaymentConfirmed` is in partition 1. Can offsets establish a total order between the two events? When should you route by aggregate key or use a workflow coordinator?

### Exercise 10 — Designing Instrumentation

Design a NoSQL test with four clients, two keys, and a recorder logging `clientId`/`programSequence`, read values, timestamps, and target replicas. Which fields are needed to check SC, and which extra fields are needed to check linearizability?

### Exercise 11 — Choosing Consistency by Business Need

Analyze three APIs: catalog search browsing, order confirmation, and revoking read permissions. Which API may tolerate stale reads per SLA? Which must use authoritative checks? Should global SC be forced on the entire system or only on aggregates requiring invariants?

### Exercise 12 — Reading One History Under Multiple Models

A system satisfies SC yet lets B read an old value after A's ACK. Could the system still satisfy causal consistency? Is it linearizable? If replicas eventually converge, does convergence make SC and linearizability identical? Explain in terms of order, real time, and progress.

## 26. Summary

**Sequential consistency** requires the existence of a **shared sequential order of operations**, preserving **each process/client's program order**, such that every read outcome is valid under that order. It is a definition over **observable histories**.

Key takeaways:

1. **One global order, not necessarily wall-clock order.** SC differs from linearizability by not enforcing real-time precedence across operations from different clients.
2. **Reads participate in the shared order too.** Putting all writes into one log is insufficient if replicas serve reads from incompatible non-prefix states.
3. **Program order is a hard boundary.** A client writing and then reading cannot revert to pre-write state unless another valid operation explains it.
4. **Litmus tests prove violations via cycles.** Message passing, store buffering, and IRIW expose histories with no sequential order.
5. **Scope must be explicit.** One key, one partition, a session, or a multi-key system are distinct scopes; SC does not make multi-key groups atomic transactions.
6. **Do not conflate consistency models.** Causal preserves cause-and-effect, eventual addresses convergence, serializability addresses transactions, and linearizability adds real-time ordering.
7. **Examine real NoSQL APIs and topologies.** Primaries/replicas, GSIs, caches, search, quorums, CDC, and cross-partition routing can carry different consistency semantics.

When designing or testing a NoSQL system, instead of asking only **“which replica has the newest data?”**, ask:

> “Can all observed operations be arranged into **one valid sequential history** preserving each client's program order? And if the product also requires reads after another client's ACK to see the new data, are we actually asking for **linearizability** rather than SC?”

Answering those two questions pinpoints the exact consistency level required, guides read/write routing choices, and prevents relying on a vague “strong consistency” label for the entire distributed system.
