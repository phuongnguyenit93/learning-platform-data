# Linearizability and the Real-Time Order of Operations

A user clicks **“Book Seat A12”** and receives **“Booking successful.”** After that confirmation appears, another person checks the same seat, still sees **“Available”**, and proceeds to book it. If the system promises that seat state is read and updated with **linearizability**, such a stale read—when no other valid state-changing operation occurred in between—must not happen.

This scenario highlights a core trait of distributed systems: **the observed real-time order of operations** matters just as much as the final value stored in the database. A replica may receive a write late, the network may drop a response, clients may retry, and two operations may overlap. We therefore need a standard to answer: *Can every operation be viewed as taking effect sequentially at a single point in time, in an order that never contradicts what users have observed?*

**Linearizability** is that standard. It is used to reason about the correctness of shared objects: locks, registers, counters, queues, seat states, leases, ownership lists, and more. In NoSQL, this standard sits alongside options such as strongly consistent reads, eventual reads, quorums, transactions, and compare-and-set mechanisms.

This lesson explains the definition using operation histories, distinguishes **sequential** from **overlapping** operations, walks through reading a history, compares **linearizability** with **sequential consistency**, **causal consistency**, **serializability**, and **strict serializability**, and examines examples in MongoDB, DynamoDB, Cassandra, Redis, and etcd. The focus is on **verifiable guarantees within an exact scope**, not labeling a NoSQL system “always linearizable” based purely on a product name.

## 1. From a Stale Read to a Question About Real-Time Order

Suppose key **seat:show-07:A12** initially has value **AVAILABLE**.

~~~text
T1: Client A sends a request to book seat A12.
T2: Database writes HELD successfully.
T3: Client A receives "seat held".
T4: Client B starts reading A12 status.
T5: Client B receives AVAILABLE.
~~~

Assuming no valid operation reverted the seat from HELD back to AVAILABLE between T3 and T4, B's result clearly contradicts A's already-completed experience.

For a simple **register** object with **write(value)** and **read()**, a linearizable history must order the **HELD** write before any read that begins after that write's response. The read cannot return the stale value AVAILABLE.

Conversely, if B **started reading before A finished writing**, the two operations overlap, and B may observe one of the states allowed by valid linearizations. You cannot conclude from B reading the old value alone that the system violated linearizability.

The crucial distinction is not “how many milliseconds apart they were,” but **the relationship between when operations start and finish**.

## 2. What Is Linearizability?

**Linearizability** can be stated as follows:

> Every operation on a shared object can be viewed as taking effect at **a single point** somewhere between when the operation is invoked and when it returns its result; those points form a valid sequential order and **never invert the real-time order of operations where one completed before another began**.

Three ideas sit inside this definition:

1. **Every operation spans an execution interval:** invocation → response.
2. **A linearization point can be chosen** within that interval to explain the operation's effect.
3. **The chosen order must be valid under the object's specification**, while respecting *A's response occurred before B's invocation*.

The database does not have to store a physical timestamp called `linearizationPoint`. This is **a semantic proof criterion**: whether everything clients observed can be explained by a single sequential history that does not contradict real time.

The definition is typically applied **per object or per set of operations promised by the system**. Do not extrapolate a promise of “single-item reads/writes are linearizable” into “a workflow updating three items is automatically an atomic transaction.”

## 3. Invocation, Response, and an Operation History

An operation has two boundary events:

~~~text
invoke(op)      The client begins calling the operation.
response(op)    The client receives the operation's completion result.
~~~

Example:

~~~text
op W1: write(1)
  invoke at t=10
  response at t=30

op R1: read() -> 1
  invoke at t=40
  response at t=55
~~~

We say **W1 precedes R1 in real time**, written:

\[
W1 \prec_{\mathrm{rt}} R1
\]

when **response(W1)** occurs before **invoke(R1)**.

If two intervals intersect, they **overlap**. Completion order alone or invocation order alone is not enough to force a single linear order between them.

For a history **H**, we seek a sequential order **S** such that:

- **S is valid under the object's specification.** For instance, a register read returns the value of the most recent preceding write in S, or the initial value if none precedes it.
- **S preserves real-time order** for every pair of non-overlapping operations.
- Operations that are **pending or have unknown outcomes** are handled carefully under the history model; never arbitrarily assume a timeout had no effect.

A history may admit multiple valid orders S. Linearizability requires **at least one valid order exists**, not that every client knows which internal order the database picked.

## 4. Visualizing the Linearization Point

Suppose a register starts at 0.

~~~text
Time        0       10       20       30       40       50

Client A    |---- write(1) ---------| 
            invoke                 response
                    ^
                    a linearization point may lie
                    anywhere inside invoke..response

Client B                                        |-- read() -> 1 --|
                                                invoke          response
~~~

Because A's write returned before B's read started, every valid linear history must place **write(1)** before **read() -> 1**, assuming no other write intervened.

Another way to picture it:

~~~mermaid
sequenceDiagram
    participant A as Client A
    participant DB as Data Object
    participant B as Client B
    A->>DB: invoke write(1)
    Note over DB: Logical effective point of write
    DB-->>A: response OK
    B->>DB: invoke read()
    DB-->>B: response 1
~~~

Note: **the linearization point is a logical point between invocation and response**, not necessarily coinciding with disk flush, network packet arrival, or a timestamp inside a document. The concrete algorithm must have a basis proving such a point exists.

## 5. Non-Overlapping Operations: Mandatory Order

Suppose key K starts at 0:

| Step | Client | Event |
|---|---|---|
| 1 | A | invoke write(K, 1) |
| 2 | A | response OK |
| 3 | B | invoke read(K) |
| 4 | B | response 0 |

There are no other writes in this example. This is a **non-linearizable history**, because every real-time-respecting order forces write(1) before read; returning 0 does not match the register specification.

If step 4 returned **1** instead, the history can be linearizable.

Adding another write:

~~~text
A: write(K, 1) -> OK    completed
C: write(K, 2) -> OK    completed
B: read(K) -> 2        started after both writes
~~~

Read returning 2 is valid. Do not state too rigidly that “every read after write(1) must see 1”: if a valid **write(2)** was linearized in between, the read must observe the newer write's effect under that order.

The true rule is **you must not revert to a state older than an operation that completed before the read**, unless a subsequent valid operation actually wrote that value back.

## 6. Overlapping Operations: Multiple Valid Orders

Initial value K = 0:

~~~text
Timeline:       10         20         30         40

Write W:       |----------- write(1) -----------|
Read R:                    |-- read() --|
~~~

Read R **started after W started and finished before W completed**. They overlap. We may choose:

- **R before W** → R returns 0.
- **W before R** → R returns 1.

Both can satisfy linearizability for a simple register, as long as **other operations in the history** do not create a contradiction.

Response order alone does not dictate the entire linear order of two overlapping operations. For example, R returning before W does not force R to be linearized before W; W's logical point can still lie inside W's interval prior to R's logical point.

**Do not declare a violation solely because a read overlapping a write returned an old value.** Examine the entire history and timing constraints.

## 7. Even an Overlapping History Can Fail Linearizability

Suppose initially K=0 with only one write(K,1). Two reads do not overlap each other at all:

~~~text
Write W:   |------------------- write(1) -------------------|
Read R1:       |-- read() -> 1 --|
Read R2:                                  |-- read() -> 0 --|
~~~

R1 already returned **1**, whereas R2 started **after R1 finished** yet returned **0**. For a register with only one write(K,1) and no operation writing 0, no linear order can explain this:

1. R1 returns 1 → W must precede R1 in order S.
2. R1 finishes before R2 starts → R1 must precede R2 in S.
3. R2 returns 0 → R2 must precede W in S.

The three conditions form a contradictory cycle:

\[
W < R1 < R2 < W
\]

Thus the history is **not linearizable**, even though both R1 and R2 occurred while W was still in flight.

This shows **linearizability is not checked per read–write pair in isolation**, but by finding **one consistent global order for the entire history**.

## 8. Distinguishing Real-Time Order from Wall-Clock Time

In linearizability's definition, **real time** primarily means the precedence relation:

~~~text
response(A) occurs before invoke(B)
~~~

Two servers do not need UTC clocks synchronized to the microsecond to implement a linearizable algorithm. Many algorithms rely on **consensus, leaders, log indexes, revisions, or coordination protocols**, rather than trusting wall-clock values sent by client machines.

Timestamps can mislead:

~~~text
Client A clock: 09:00:00.500
Client B clock: 09:00:00.300
~~~

If B's clock is skewed, B having a smaller timestamp than A **does not prove** B's operation actually occurred earlier. Nor can you simply use **last-write-wins by client timestamp** and declare all reads/writes linearizable.

For testing, recording invoke/response times needs enough precision to establish operation intervals; ideally measure with a monotonic clock in a controlled harness, or use trusted event ordering. Distributed histories with clock skew must be analyzed cautiously; never invent real-time precedence from untrusted timestamps.

## 9. Linearizability Is a Safety Property, Not a Guarantee of Fast Responses

In distributed systems theory, linearizability is a **safety property**: whenever the system returns results, they must not contradict a valid sequential order and real-time precedence.

It does not by itself promise:

- Every request finishes in bounded time.
- Requests are served immediately during a network partition.
- p99 latency stays small.
- The database cannot time out or reject writes.
- Liveness/progress holds under arbitrary node failures.

A system may **preserve correctness by refusing to answer certain requests** when quorum is unavailable or leadership cannot be confirmed. This is a practical trade-off between availability and strong consistency under specific network partition conditions.

**A request timeout is not proof that linearizability was violated**; neither is it proof the request had no effect.

## 10. Incomplete Operations and Unknown Outcomes

Timeline:

~~~text
Client A                  Database
   |---- write(K,1) ------->|
   |                       | may have committed
   |<--- response --X      | network drops response
   |
   | timeout
~~~

In the client's history, the write has an **invoke without an observed completion response**. It may or may not have modified data.

When analyzing linearizability, pending operations must follow the model's rules: a pending operation can be completed in a history extension or omitted during evaluation depending on the proof method. Never automatically treat every timed-out request as a **guaranteed failed write**.

In application design:

1. Use a stable **logical operation ID** (`orderId`, `reservationId`, `paymentIntentId`).
2. When an outcome is UNKNOWN, read/verify at the authoritative source.
3. When retrying, use **idempotent** operations or conditional writes to avoid double effects.
4. Distinguish **a request that took no effect** from **a request that succeeded whose response was lost**.
5. Store a pending state or run reconciliation if immediate determination is impossible.

Especially for **$inc**, **DECRBY**, or payment requests, repeating an atomic operation can still produce the business effect twice.

## 11. Definition on a Register: Reads, Writes, and Linearization

An easy object to study is a **read–write register**:

~~~text
State:
  value = 0

Operations:
  write(v):
    set value = v
    return OK

  read():
    return value
~~~

A valid sequential history:

~~~text
write(1) -> OK
read()   -> 1
write(2) -> OK
read()   -> 2
~~~

An invalid sequential history:

~~~text
write(1) -> OK
read()   -> 0       // No intervening write(0)
~~~

For histories with overlapping operations, we search for an ordering equivalent to a valid sequential history while preserving **response-before-invocation** precedence.

Other objects have different specifications:

- **Counter:** increments increase value by rule; reads return corresponding state.
- **Set:** add/remove/contains follow element membership rules.
- **Queue:** enqueue/dequeue follow item extraction rules where ordering and concurrency matter.
- **Lock:** acquire/release enforce ownership and fencing rules.
- **Seat claim:** claim succeeds at most once if the seat belongs to no one else.

You cannot verify linearizability of an object merely by checking “the final value matches.” You must define **valid operations and their responses**.

## 12. Compare-and-Set Turns Decisions Into a Single Operation

A common source of concurrency bugs is:

~~~text
GET state
IF state == AVAILABLE:
    SET state = HELD
~~~

Two clients can both GET AVAILABLE, then both SET HELD and both report “success,” even though there is only one seat.

A **compare-and-set (CAS)** or conditional update operation has semantics:

\[
\mathrm{CAS}(K,\ expected,\ newValue)
\]

It writes `newValue` only if the current value matches `expected`, and accurately reports whether the condition succeeded, within the atomicity scope supported by the engine.

Conceptual example:

~~~text
K = AVAILABLE

Client A: CAS(K, AVAILABLE, HELD_BY_A) -> success
Client B: CAS(K, AVAILABLE, HELD_BY_B) -> false

Final K:
  HELD_BY_A
~~~

When CAS is linearizable on the same object, two competing requests can be placed into one order, and **only the first request satisfying the condition wins**. Afterward, the client still needs idempotency to distinguish a retry of the same request from a new request.

**CAS is a way to build correct single-object operations, not proof that multi-object transactions automatically become linearizable / strictly serializable.**

## 13. Linearizability vs. Other Consistency Levels

Consistency models answer different questions, so distinguish them concisely:

| Model / Property | Key Point | What Must Not Be Inferred |
|---|---|---|
| **Eventual consistency** | When updates stop and convergence conditions hold, replicas eventually reach a consistent state | Reads right after a completed write always see the new value |
| **Read-your-writes** | A session/client sees its own prior writes within the contract | Other clients immediately afterward also see the new value |
| **Monotonic reads** | A session never regresses to an older version than already seen | All sessions share one absolute real-time order |
| **Causal consistency** | Preserves causal relationships within the guaranteed scope | All causally unrelated operations have a global linear order |
| **Sequential consistency** | Valid sequential order preserving each client's program order | Preserves cross-client real-time order |
| **Linearizability** | Valid sequential order **and** respects response-before-invocation order | Multi-object workflows are atomic or serializable merely from individual objects |
| **Serializability** | Concurrent transactions are equivalent to some serial transaction order | That order necessarily matches external real time |
| **Strict serializability** | Serializable transactions **and** respects real-time order | External services automatically participate without coordination |

Do not read labels like **strong**, **quorum**, **majority**, or **snapshot** and drop them blindly into this table. Those terms carry different technical semantics across systems and sometimes specify only part of the required protocol.

## 14. How Does Linearizability Differ from Sequential Consistency?

**Sequential consistency** requires a history equivalent to a sequential order **preserving each client's program order**. It does not require preserving every real-time relationship across clients.

Example:

~~~text
Initially K=0.

Client A:
  write(K,1) -> OK
  ... A has completed ...

Client B:
  starts read(K) after A received OK
  read(K) -> 0
~~~

If the two clients share no program-order coupling, a sequential order placing **B's read before A's write** can still satisfy sequential consistency for the two clients individually. Yet it **does not satisfy linearizability**, because in reality `response(A)` occurred before `invocation(B)`.

**Remember:** sequential consistency preserves **program order**; linearizability adds **real-time precedence across clients**.

This matters especially when two users communicate **out-of-band outside the database**: A messages B “I booked the ticket,” and then B opens the status page. Even though B never read data A previously read, A's completion occurred before B's read in real time. A linearizability promise must account for that relationship.

## 15. How Does Linearizability Differ from Serializability?

**Serializability** is a property typically applied to **transactions**. It requires outcomes equivalent to a valid serial schedule of transactions.

Suppose two transactions do not overlap:

~~~text
T1: updates K from 0 to 1 -> COMMIT

After T1 completes:

T2: reads K -> 0 -> COMMIT
~~~

An explanation placing T2 before T1 may still satisfy **pure serializability** if no real-time constraint is added, yet fails **strict serializability** because T1 finished before T2 began.

Meanwhile, **linearizability** is usually stated for **single operations** on one or more objects; **strict serializability** combines linearizable thinking with **multi-operation transactions**.

| Concept | Unit Being Ordered | Requires Real-Time Order? |
|---|---|---|
| Linearizability | Operations on objects per published semantics | Yes, for non-overlapping operations |
| Serializability | Transactions | Not by default |
| Strict serializability | Transactions | Yes |

A database can have **atomic single-document operations** without automatically offering **strictly serializable multi-document transactions**. Always verify specific isolation and transaction limits.

## 16. Linearizable Individual Objects Do Not Protect Cross-Object Invariants

Suppose **A** and **B** are two independent keys, each supporting linearizable CAS:

~~~text
A = 0
B = 0

Business rule:
  A + B <= 1
~~~

Two requests:

~~~text
Request X:
  read B -> 0
  CAS(A, 0, 1) -> success

Request Y:
  read A -> 0
  CAS(B, 0, 1) -> success
~~~

If both reads happen before either CAS takes effect, both requests can succeed on their respective keys:

~~~text
A = 1
B = 1
~~~

Each **individual object** remains linearizable, yet the invariant **A+B<=1** is violated because the application executed a **multi-key** decision via separate uncoordinated operations.

This does not contradict linearizability's **compositionality/locality**: individual objects with linearizable histories compose into a linearizable history of **individual operations**. It **does not turn multiple application operations into a single atomic operation with a cross-object precondition**.

To protect the invariant, you can:

- Combine conditions and updates into **one item/document** if scale permits.
- Use a transaction with appropriate isolation/condition checks.
- Use a **central quota/claim object** with CAS.
- Use a stateful reservation workflow and reconciliation if cross-system transactions are unavailable.

## 17. A Linearizable Register Does Not Prevent Overwrites by a Stale Client

An easily misunderstood case:

~~~text
K = {stock: 10, version: 5}

A reads version 5.
B reads version 5.

A writes stock = 9, version = 6.
B writes stock = 8, version = 6 using unconditional SET.
~~~

The two SETs can be placed into a valid linear order, and B's operation still overwrites A. **Linearizability does not judge whether B's value is business-valid.**

To block stale writers, use CAS:

~~~text
A: CAS(version 5 -> 6, stock 9) -> success
B: CAS(version 5 -> 6, stock 8) -> false
~~~

Similarly, holding an expired lease lock does not stop a stale worker from writing if the target fails to check a **fencing token** or version. Linearizability is the foundation for executing CAS properly; **business logic must still supply the right guard**.

## 18. How Does Linearizability Relate to Read-Your-Writes?

On a linearizable object:

~~~text
Client A:
  write(K,1) -> OK
  read(K)    -> ?
~~~

If the read starts after the write finishes and no other write intervenes, the read must return 1. That behaves like **read-your-writes**.

However, linearizability demands even more:

~~~text
Client A:
  write(K,1) -> OK

Client B:
  starts read(K) after A's OK response
~~~

Client B must also see at least A's completed write in valid order, not just A's own session.

Session **read-your-writes** can be achieved via sticky routing, session tokens, or causal/session consistency while other clients still read stale data. Therefore, you cannot prove a system is linearizable merely by testing “one user writes and reads back their own write.”

## 19. Reading from Replicas: Risk of Stale Reads After Write ACK

A common architecture:

~~~mermaid
flowchart LR
    W["Client A writes K=1"] --> L["Leader/Primary"]
    L --> R1["Replica 1 received K=1"]
    L -.-> R2["Replica 2 lagging, K=0"]
    B["Client B reads K"] --> R2
~~~

Suppose A received **write OK**, and then B begins a read. If B reads replica R2 still holding K=0, the system violates a linearizability promise on object K.

This is why we must distinguish:

- **Leader acknowledged** vs. **durable/replicated acknowledgment**.
- Reading from the primary/leader vs. reading from a potentially lagging follower.
- **Strongly consistent / linearizable** reads vs. **eventual / stale** reads.
- A replica having the new value vs. knowing it is authorized to serve reads in valid order during leadership changes.

Merely **reading from the leader** is not an absolute guarantee in every situation. The algorithm must also handle **leadership authority, epochs/terms, quorums, failovers, and incomplete writes**.

## 20. Quorum Is Not a Magic Spell Guaranteeing Linearizability

A frequently cited formula in replication:

\[
R + W > N
\]

where **N** is the replica count, **W** is the write quorum, and **R** is the read quorum. If the two quorum sets intersect, there is theoretically a basis for reads contacting at least one replica involved in the write.

However, **intersection** is only one component of an algorithm—**it does not by itself prove the whole system is linearizable**.

Remaining questions include:

1. Which replicas are chosen, and which value wins when replicas return different versions?
2. Could an incomplete write reach some replicas before the client timed out?
3. Can one read see an incomplete write's value while a subsequent read sees the old value?
4. Is there **read repair / write-back, fencing, epoch, or protocol coordination** guaranteeing a consistent order?
5. How are two competing writes ordered?
6. During failover, is ACKed data guaranteed to remain committed/preserved per policy?
7. Is the consistency level applied on **both the read path and write path**, or only one side?

Leader-based systems, consensus engines, and quorum protocols protect consistency differently. Do not assume **QUORUM read + QUORUM write** in any NoSQL database automatically equals a linearizable operation.

In particular, **read repair** occurring after detecting stale data does not undo the fact that the client just received a stale value violating the contract on that request.

## 21. Leaders, Consensus, and Choosing a Valid Order

Systems using consensus (such as Raft or Paxos depending on design) aim to establish a **shared decision log/order** for committed operations:

~~~text
Client A write(K,1)
        |
        v
Leader proposes log entry
        |
        v
Quorum commits per protocol
        |
        v
Write is ACKed per policy
~~~

For linearizable reads, simply checking **the leader's in-memory state** is sometimes insufficient. The leader must confirm it is still valid or ensure reads do not miss commits from a newer leader. Algorithms use **read index, properly bounded leases, quorum confirmation**, or other mechanisms depending on the system.

After a network partition:

- The minority side without quorum must not commit new writes or serve reads advertised as linearizable.
- An old node that still thinks it is leader must not issue acknowledgments contradicting a new leader.
- Retries after leadership change must handle operation IDs and already-committed data.

**Consensus** is a tool for building order; it does not mean every endpoint and every read mode of a consensus-backed product is linearizable by default. Check read modes, caches, and the exact protected object scope.

## 22. MongoDB: Linearizable Read Concern and Write Concern

MongoDB provides multiple read concerns and write concerns. When linearizable guarantees are needed for eligible reads on **a single document**, MongoDB provides **readConcern: "linearizable"** subject to version-documented conditions and limits. It must be understood alongside **write concern**, topology, and read routing.

Example in **mongosh** on an eligible deployment:

~~~javascript
// Conditional state write on a single document.
// Majority acknowledgment protects durability
// according to replica set policy.
const update = db.seats.updateOne(
  {
    _id: "show-07:A12",
    state: "AVAILABLE"
  },
  {
    $set: {
      state: "HELD",
      heldBy: "reservation-9001"
    }
  },
  {
    writeConcern: { w: "majority" }
  }
);

printjson(update);
~~~

To read on the primary with linearizable read concern where supported by API/version:

~~~javascript
db.runCommand({
  find: "seats",
  filter: { _id: "show-07:A12" },
  readConcern: { level: "linearizable" },
  maxTimeMS: 5000
});
~~~

Points to understand:

- **A single `updateOne`** on one document applies atomically at document scope, without creating a multi-document transaction.
- **writeConcern majority** and **readConcern linearizable** serve distinct roles: write acknowledgment vs. real-time read guarantees under eligible conditions.
- Linearizable reads have **limits on operation types, topology, and version**; consult product docs rather than assuming they apply to all aggregations, secondary reads, or multi-document transactions.
- Reading from an **eventual secondary replica** does not inherit linearizability simply because the preceding write was ACKed.
- When a node cannot verify leadership/ability to respond, a linearizable read may **block or time out**. Set appropriate timeouts so requests do not hang indefinitely.
- **Read concern "majority"** is not the same as **read concern "linearizable"**; they carry different semantics and guarantees.

If the business rule is “only one person holds a seat,” **conditional update** is the critical lock. Never use `findOne` followed by an unguarded `updateOne`, even if `findOne` used a strong read concern.

## 23. DynamoDB: Strongly Consistent Reads and Conditional Writes

DynamoDB supports **strongly consistent reads** on base tables and local secondary indexes within product scope, whereas **Global Secondary Indexes (GSIs)** use **eventually consistent reads**.

Example item:

~~~text
Table: Seats
PK = "SHOW#07#SEAT#A12"
state = "AVAILABLE"
version = 3
~~~

Conditional write:

~~~text
UpdateItem
Key:
  PK = "SHOW#07#SEAT#A12"

ConditionExpression:
  #state = :available AND #version = :expected

UpdateExpression:
  SET #state = :held, #version = :newVersion

ExpressionAttributeNames:
  #state = "state"
  #version = "version"

ExpressionAttributeValues:
  :available = "AVAILABLE"
  :held = "HELD"
  :expected = 3
  :newVersion = 4
~~~

The snippet above illustrates **API semantics**; real SDK calls require typed `AttributeValue`s, condition-failure handling, and tenant/owner details.

Read path requiring the latest value:

~~~text
GetItem
Key: PK = "SHOW#07#SEAT#A12"
ConsistentRead: true
~~~

Within supported scope, strongly consistent reads return the latest committed state per DynamoDB's contract, while conditional writes prevent two clients from both claiming the seat.

Limits to distinguish:

- **GSIs do not support strongly consistent reads** in standard DynamoDB semantics; GSI queries may lag behind the base table.
- Strongly consistent **GetItem** per item does not turn a sequence of two `GetItem` calls into a multi-item snapshot transaction.
- **TransactWriteItems/TransactGetItems** have specific multi-item guarantees and limits; use the right APIs.
- In **multi-Region** architectures, replication/conflict resolution and global modes differ. Do not infer global linearizability from single-Region strong reads.
- Application-maintained caches, DAX, or read models have separate contracts and can return stale data.

If an API queries a GSI to display AVAILABLE seats and then issues a conditional update on the **base item**, the display may lag, yet **the seat-claiming decision** remains protected by the atomic condition on the source item. Stale UI must never be treated as proof the seat is still claimable.

## 24. Cassandra: QUORUM and LWT Are Not the Same Promise

Apache Cassandra lets you configure consistency levels for ordinary reads/writes, such as ONE, QUORUM, or LOCAL_QUORUM. However, regular quorum levels **do not turn a read–modify–write sequence into a linearizable CAS**.

Suppose two users try to claim a seat. If the application runs:

~~~text
SELECT state WHERE show_id='show-07' AND seat_id='A12'

If AVAILABLE:
  UPDATE state='HELD'
~~~

both clients can still see AVAILABLE before either writes. Even if SELECT and UPDATE use a higher consistency level, **separate read then write** does not become a single CAS operation.

With **lightweight transactions (LWT)**, Cassandra uses consensus for conditional writes:

~~~sql
CREATE TABLE seat_claims (
    show_id text,
    seat_id text,
    state text,
    reservation_id text,
    PRIMARY KEY ((show_id), seat_id)
);

-- Assume the row was initialized with state='AVAILABLE'.
UPDATE seat_claims
SET state = 'HELD',
    reservation_id = 'res-9001'
WHERE show_id = 'show-07'
  AND seat_id = 'A12'
IF state = 'AVAILABLE';
~~~

The application must inspect **[applied]** and handle the false case. LWT is designed to provide conditional compare-and-set / linearizable consistency within Cassandra's documented boundaries and conditions, at higher **coordination and contention cost**. Check `SERIAL`/`LOCAL_SERIAL` along with read/write consistency levels and deployment configuration.

**Do not conclude every CQL BATCH or every partition read is linearizable just because keys share a partition key.** BATCH, LWT, ordinary writes, and read repair are separate mechanisms with distinct guarantee scopes.

## 25. Redis: Command Atomicity vs. Failover Limits

On a single Redis server executing key commands, a command like **SET**, **INCR**, or **DECRBY** executes atomically on Redis data per its single-threaded command model.

~~~redis
SET counter:orders 0
INCR counter:orders
GET counter:orders
~~~

In a sequence of commands executed on the same instance, outcomes can be explained by a single command order. However, when **asynchronous replication, failover, persistence policies, Redis Cluster, or replica reads** are involved, verify the contract boundaries:

- A write ACKed by the primary may not have reached a replica before that replica serves a read.
- Failover under topology/configuration rules can affect whether an ACKed write survives a leader switch.
- A Lua script or `MULTI/EXEC` prevents interleaving commands within Redis's supported scope, yet **has no SQL-style rollback** if an internal command hits a runtime error.
- Even a well-written Lua script still needs an operation ID to prevent **$inc-like double effects** on retry.
- Redis Cluster restricts multi-key operations spanning different hash slots.
- TTL/expiration mutates key state on its own schedule and must be included in the object spec if testing linearizability of expiring keys.

Thus, the accurate statement is **“single operations on one Redis instance have atomic/ordered execution semantics, but durable linearizability across arbitrary failovers and replicas must not be assumed.”**

If an application requires ownership decisions that must survive failover, carefully evaluate **durability, replication acknowledgment, fencing, and authoritative sources**, rather than relying solely on `SET NX` returning OK.

## 26. etcd: Example of a Consensus-Backed Key–Value Store

**etcd** is often used for metadata, service coordination, and small-scale state requiring strong consistency. It uses consensus to agree on revisions for key–value operations.

etcd read APIs offer **linearizable** and **serializable** modes per its product contract. Linearizable reads guarantee never returning stale values violating real-time order within promised scope; serializable reads can be faster on some paths while potentially returning stale data.

Conceptual logic:

~~~text
Key:
  /locks/order-9001

Transaction:
  Compare createRevision(key) == 0
  If true:
    Put key = worker-17
  Else:
    fail / inspect current owner
~~~

Here, **revision checks and compare-then-put inside one Txn** protect a conditional claim. Yet creating a lock key alone does not protect all external side effects:

- If a lease expires and an old worker keeps running, the target resource needs a **fencing token** or version check.
- A payment call to an external provider does not automatically join an etcd transaction.
- Watch streams have their own event/revision semantics; do not treat a watch callback as a linearizable read of all related state.
- Multi-key operations must stay within supported transaction and namespace/protocol limits.

**Do not treat a coordination store as a massive business data warehouse merely because it uses consensus.** Quorum overhead, dataset size, and write throughput must match the workload.

## 27. Comparison Table: Ask About Scope Before Calling a System “Strong”

| System | Relevant Mechanisms | Guarantees to Verify in Deployment |
|---|---|---|
| **MongoDB** | Atomic document updates, majority writes, linearizable read concern | Single-document primary reads, topology, write concern, timeouts, transaction scope |
| **DynamoDB** | Strongly consistent base-table/LSI reads, conditional writes, transactions | Single item vs. multi-item; GSI eventual; multi-Region / cache |
| **Cassandra** | Ordinary consistency levels, LWT/Paxos, SERIAL/LOCAL_SERIAL | Scope of conditional writes; ordinary QUORUM does not replace LWT |
| **Redis** | Single-command execution, Lua/MULTI, replication/persistence | Single instance vs. replicas/failover; multi-key scripts; TTL |
| **etcd** | Consensus revisions, linearizable reads, Txn/CAS, leases | Read mode, quorum, fencing, watch semantics, external side effects |
| **Multi-NoSQL applications** | Local transactions + events/outbox/sagas | No automatic global linearizability / strict serializability across services |

An application using multiple databases can still enforce strong invariants through proper design, yet **cannot add local guarantees together and pretend they form a cross-system transaction**.

## 28. Linearizability and Network Partitions: Why Reads Sometimes Must Fail

Suppose a cluster has leader L and two followers F1, F2. The network splits in two:

~~~text
Group A:
  L (isolated, cannot reach quorum)

Group B:
  F1 + F2 (can elect a leader per protocol)
~~~

If L still accepts **linearizable write OKs** from a client while Group B elects a new leader and confirms different writes on the same key, the two sides risk producing conflicting histories.

A properly designed consensus-based system must restrict committing or serving operations requiring linearizability on the side lacking valid authority. A request may **time out or return unavailable** rather than returning unverified data.

~~~mermaid
flowchart TD
    A["Client requests strong read/write"] --> B{"Does node hold valid proof per protocol?"}
    B -->|"Yes"| C["Read/commit and return valid result"]
    B -->|"No"| D["Wait, reroute, or return unavailable/timeout"]
    D --> E["Do not claim stale result is linearizable"]
~~~

This **does not mean CP systems halt completely on any network glitch**, nor that AP systems always return wrong results. APIs/modes may allow stale reads to raise availability when users accept it. Document clearly which endpoints are **strong** and which are **eventual**.

## 29. Latency and Availability Trade-Offs

Real-time strong reads may require:

- Contacting the leader/quorum or confirming leader authority.
- Waiting for required log entries to be applied.
- Waiting on contended transactions or conditional operations.
- Refusing to return stale data when order cannot be verified.

Hence some workloads benefit clearly from linearizability while others do not:

| Workload | Value of Linearizability | Candidate Trade-Off |
|---|---|---|
| Claiming a unique seat | Very high for the claim operation | Accept conflicts/timeouts under contention |
| Conditional stock decrement | High at the inventory source | Hot-item / conditional write cost |
| Granting ownership/leases | High for ownership decisions, paired with fencing | Requires consensus/coordination |
| Displaying view counts | Usually unnecessary on every read | Counters can update asynchronously |
| Per-minute revenue dashboard | Can tolerate documented lag | Eventual read model scales more easily |
| Product recommendations | Usually needs no real-time order of every update | Caches/indexes/search may lag |
| Payment confirmation | Needs authoritative state and idempotency | Must reconcile with provider; no global transaction |

Never pick a consistency mode by intuition (“strongest is always best”). Choose based on **invariants**, **stale-read risk**, and **per-operation latency/availability SLOs**.

## 30. One API Can Expose Two Different Consistency Promises

Ticketing example:

~~~text
GET /shows/07/seats
  uses cache / read model
  state may lag up to SLO

POST /shows/07/seats/A12/claim
  uses conditional write at authoritative source
  at most one valid claim succeeds

GET /reservations/res-9001/authoritative-status
  uses strong read path per contract
~~~

A screen showing **AVAILABLE** while the seat is already held can be acceptable UI lag if the product documents it. Yet **POST claim** must reject the second request once the seat is no longer available. Never use cached data as the final decision basis.

This is a common pattern: **fast, potentially stale read models**, paired with **strictly enforced business decisions at the authoritative source**.

Distinguish “the whole application is linearizable” from “the claim API is protected by linearizable conditional writes on the source item.” The second statement is usually more realistic and verifiable.

## 31. A History Cannot Be Verified From the Final Value Alone

Both systems end with K = 2:

**System A:**

~~~text
write(K,1) -> OK
read(K)    -> 1
write(K,2) -> OK
read(K)    -> 2
~~~

**System B:**

~~~text
write(K,1) -> OK
read(K)    -> 0
write(K,2) -> OK
read(K)    -> 2
~~~

No write reverted K to 0 in this example. Both final values match, yet **System B violates linearizability** if `read(K)->0` began after `write(K,1)`'s response.

Therefore, testing by reading the database at the end and comparing final state **is insufficient**. You must record **invocations/responses, return values, errors, and unknown outcomes** for every operation.

## 32. How to Check a Short History by Hand

Suppose register K starts at 0:

| Operation | Invoke | Response | Result |
|---|---:|---:|---|
| W1 | 1 | 4 | write(1) OK |
| R1 | 2 | 3 | read() → 0 |
| W2 | 5 | 7 | write(2) OK |
| R2 | 8 | 9 | read() → 2 |

We can choose the order:

~~~text
R1 -> W1 -> W2 -> R2
~~~

**R1 and W1 overlap**, so R1 may precede W1. W1 finishes before W2 starts, and W2 finishes before R2 starts. That order is valid → the history can be linearizable.

Change R2 to return **1**:

| Operation | Invoke | Response | Result |
|---|---:|---:|---|
| R2 | 8 | 9 | read() → 1 |

W2 already finished at t=7, before R2 started at t=8; no subsequent write set K back to 1. R2 cannot precede W2 → **not linearizable**.

### Manual Checking Steps

1. Identify initial state and the object's **sequential specification**.
2. List all invocations, responses, errors, and pending operations.
3. Draw edge **A → B** whenever `response(A)` precedes `invoke(B)`.
4. Add constraints implied by read/return values and operation conditions.
5. Search for a sequential order **violating no edges** and valid under the specification.
6. If one exists, the history **can be linearizable**; if none exists, the history **violates** linearizability.
7. For pending/unknown operations, draw conclusions strictly within the checking model rather than arbitrarily assuming failure.

For histories with thousands of overlapping operations, finding a valid order becomes computationally hard. Automated checkers and model-reduction techniques are needed rather than manual sorting.

## 33. Testing Linearizability in Distributed Systems

A real test must **generate concurrency and failures**, not just sequential calls:

~~~text
Client A: CAS key from 0 -> 1
Client B: CAS key from 0 -> 2
Client C: read key
Client D: read key
Client E: update/read at overlapping times
~~~

During testing:

- Record **start/end timestamps** of every operation.
- Record **clientId, operationId, key, arguments, response/value**.
- Distinguish **OK**, **condition failed**, **definite error**, and **unknown timeout**.
- Run multiple clients contending on the same key to exercise conflicts.
- Inject network delays, partitions, leader restarts, or failovers in a controlled environment.
- Test **reads after ACK**, **overlapping reads**, and **request timeouts**.
- Do not strip awkward errors/timeouts out of the history in ways that skew results.
- Check the history against the **sequential model** of a register, set, or queue.

Jepsen/Knossos-style distributed testing tools and methodologies emphasize recording a **history** and running a checker to see whether it can be linearized. Tool names alone do not guarantee valid measurements; specifications, test configurations, and time/operation tracking must be tightly controlled.

### Sample Operation Log

~~~json
{
  "clientId": "client-B",
  "operationId": "op-203",
  "object": "seat:show-07:A12",
  "operation": "read",
  "invokedAtMonotonicNs": 1000000000,
  "respondedAtMonotonicNs": 1200000000,
  "outcome": "OK",
  "value": "HELD"
}
~~~

This is an illustrative log schema. Across multiple machines, monotonic clock values from separate hosts **cannot be directly compared as absolute global times** without synchronization or reliable event causality. Test harnesses must record histories in a way that permits valid timing inference rather than blindly merging timestamps from unsynchronized clocks.

## 34. Failure Scenarios Worth Testing

| Scenario | Critical Observation |
|---|---|
| Read immediately after write ACK on same key | Must not return stale state violating real-time order |
| Two competing CAS operations | Both must not succeed when only one claim is allowed |
| Write times out yet actually committed | Retry/verification must not create a second effect |
| Read from lagging replica | Does the API document stale reads or promise linearizability? |
| Leader crashes after commit | Does the previously ACKed write remain visible per durability/consistency contract? |
| Network partition | Does any node serve strong results without sufficient proof? |
| Old leader stays alive briefly | Does fencing/epoch block stale writers? |
| Two consecutive reads after one write | Must not regress to an older value without an intervening valid write |
| Multiple keys in one business flow | Is there a dedicated transaction/invariant or only per-key atomicity? |
| Cache is stale | Do display APIs and decision APIs stay separated? |
| TTL causes key expiration | Does the object spec include expiration as a valid transition? |
| Event replay / out-of-order delivery | Do versions/CAS prevent stale state from overwriting newer state? |

In testing, an error like **“no response returned due to lost quorum”** can represent safe behavior, whereas a read returning stale data **under a strong promise** is a defect requiring investigation.

## 35. Common Misconceptions

| Misconception | Why It Is Wrong | Accurate Understanding |
|---|---|---|
| “Linearizability means operations execute sequentially without overlap” | Real operations can overlap | It only requires a valid linear order exists |
| “Whoever invokes first must linearize first” | Two operations may overlap | Response-before-invocation only constrains non-overlapping operations |
| “An overlapping read returning an old value is a violation” | The read can linearize before the write | Evaluate the entire history and valid orderings |
| “A read starting after write ACK can still return old data” | Violates real-time order if no other valid write occurred | Strong reads must reflect completed writes |
| “Linearizability requires ultra-accurate UTC clocks” | Order comes from operations and protocols | Algorithms use quorums/consensus/epochs |
| “QUORUM + QUORUM is always linearizable” | Quorum intersection alone is insufficient | Inspect the full read/write/failover protocol |
| “Read-your-writes proves linearizability” | That can be just a session guarantee | Other clients' real-time order must also hold |
| “Sequential consistency is identical to linearizability” | It does not enforce cross-client real-time order | Distinguish program order from real-time precedence |
| “Serializability preserves real time by default” | Not necessarily | Strict serializability adds that constraint |
| “If each key is linearizable, updating two keys together is atomic” | Two operations are not one transaction | Use transactions/coordination for multi-key invariants |
| “Atomic SET prevents lost updates” | Read–modify–write can overwrite based on stale snapshot | Use CAS / conditional updates |
| “Strong reads work on DynamoDB GSIs” | GSIs use eventual read semantics | Query base table or LSI per supported APIs |
| “MongoDB majority read is a linearizable read” | Those two read concerns have distinct semantics | Pick the right read concern and conditions |
| “Redis primary ACK guarantees every replica/failover sees it” | Replication and persistence have limits | Evaluate topology and durability |
| “A timeout means the write never happened” | Response may be lost after commit | Handle UNKNOWN, stable IDs, verification |
| “Consensus makes every endpoint linearizable” | Stale-read modes, caches, and watches may exist | Check each API's mode |
| “Checking the final state at the end is enough” | Misses stale reads mid-run | Log invoke/response and verify histories |
| “One strong read acts as a multi-read snapshot” | Other operations can interleave between reads | Use transactions/snapshots when required |

## 36. Decision Flow for Whether Linearizability Is Needed

~~~mermaid
flowchart TD
    A["Identify business operation"] --> B["Which invariants must hold?"]
    B --> C{"Does stale read after ACK cause wrong behavior?"}
    C -->|"No, clear lag SLO exists"| D["Use eventual/session/causal reads per contract"]
    C -->|"Yes"| E["Identify authoritative key/object"]
    E --> F{"Does decision fit within one object?"}
    F -->|"Yes"| G["Conditional write/CAS + appropriate read mode"]
    F -->|"No"| H["Transaction/isolation or cross-object coordination"]
    G --> I["Review replicas, failover, quorum, durability"]
    H --> I
    D --> J["Set staleness SLO and reconciliation"]
    I --> K["Test histories, overlap, failover, UNKNOWN"]
    J --> K
    K --> L["Measure latency, conflicts, unavailability, correctness"]
~~~

### Practical Project Steps

1. **Write down concrete operations:** read, write, CAS, acquire, release, reserve, confirm.
2. **Define object scope:** single key/item/document vs. multiple entities.
3. **Write a forbidden history:** e.g., write HELD ACKs, then a newly invoked read returns AVAILABLE.
4. **Define the sequential specification** and which responses indicate success.
5. **Choose the authoritative source:** never use a cache as decision proof.
6. **Choose write primitives:** atomic/conditional writes, unique constraints, CAS, transactions, fencing.
7. **Choose read modes:** linearizable/strong per actual API when needed; eventual/session where staleness is acceptable.
8. **Specify durability, failures, and timeouts:** can failover lose an ACK, and how are UNKNOWN requests resolved?
9. **Design retries/idempotency:** never apply the same effect twice.
10. **Test real histories:** non-overlapping, overlapping, failover, partitions, reads across nodes.
11. **Track SLOs:** p95/p99 latency, conflict/timeout/unavailable counts, replica lag.
12. **Publish API contracts:** which endpoints enforce strong decisions and which may lag.

## 37. Practice Exercises

### Exercise 1 — Simple History

Register K is initially 0:

~~~text
W1 invoke t=1, response t=3: write(1) OK
R1 invoke t=4, response t=5: read() -> 0
~~~

Is this history linearizable if no other writes exist? Show the mandatory real-time precedence edge.

### Exercise 2 — Overlapping Read

~~~text
K initially 0
W1: invoke 1, response 5, write(1)
R1: invoke 2, response 3, read() -> 0
~~~

Find a valid sequential order. If R1 instead returns 1, can it be linearized? Explain what changes if another read is added after R1.

### Exercise 3 — Two Reads Creating a Contradiction

~~~text
K initially 0
W1: invoke 1, response 9, write(1)
R1: invoke 2, response 4, read() -> 1
R2: invoke 5, response 7, read() -> 0
~~~

There are no other writes. Prove or disprove linearizability via the chain of relations among W1, R1, and R2.

### Exercise 4 — Real Time vs. Program Order

Client A received OK for write(1) before Client B invoked read() and received 0. Explain why a history can satisfy **sequential consistency** while failing **linearizability**.

### Exercise 5 — Pending Operation

A client sends write(K,1) and times out. Another client reads K=1. Can we conclude the timed-out write definitely failed? Design a verification flow using `operationId` and show how to retry without incrementing a counter twice.

### Exercise 6 — CAS Seat Claim

Two customers try to claim seat A12 while it is AVAILABLE. Describe what CAS/conditional update is used, which outcomes are acceptable, and what the losing client must do. Why is **GET then SET** insufficient?

### Exercise 7 — Per-Key Linearizable, Broken Invariant

Given A=0, B=0 and rule `A+B<=1`. Two requests read the opposite key and CAS their own key from 0 to 1. Present a history where each key is linearizable yet the invariant is broken. Propose cross-key protection.

### Exercise 8 — MongoDB

Write a single-document conditional update to hold a seat using an appropriate `writeConcern`. Then write a `find` command with `readConcern: "linearizable"` under supported conditions. Explain why reading from a secondary in eventual mode may fail the same promise.

### Exercise 9 — DynamoDB

Design a **Seats** item with PK based on `showId`/`seatId` and `ConditionExpression` `state=AVAILABLE`. Describe `GetItem` with `ConsistentRead=true`. Why must a GSI Query by status not be used as final proof to authorize a claim?

### Exercise 10 — Cassandra LWT

Write `UPDATE ... IF state='AVAILABLE'` for seat A12. Compare with `SELECT` at `QUORUM` followed by a regular `UPDATE`. Which condition is evaluated atomically, and which response field must the application inspect?

### Exercise 11 — Redis Failover

A Redis primary returns OK for `SET K=1`; a replica has not received the write yet. Another client reads the replica and sees `K=0`. Evaluate the linearizability promise of **that specific read path**. If the primary crashes right after ACK, what further questions must be asked about persistence and failover?

### Exercise 12 — etcd/Coordination

Design `compare(createRevision == 0)` to acquire a lock key. When an old lease expires and a new worker takes ownership, explain why a fencing token is needed to block the stale worker from updating the target system.

### Exercise 13 — Quorum

A system has `N=3, W=2, R=2`. Compute `R+W` and explain what intersecting quorums mean. Why is this formula **not a proof of linearizability** under concurrent writes, pending writes, and failovers?

### Exercise 14 — API With Two Consistency Contracts

Design **GET seats** from eventual cache, **POST claim** using CAS at the source, and **GET authoritative reservation** using strong reads. State clearly on which endpoint users may observe stale data and which endpoint must enforce invariants.

### Exercise 15 — Transactions and Real Time

Distinguish a **serializable** transaction from a **strictly serializable** transaction using an example where T1 committed before T2 started yet T2 observed older state. Why are linearizable single-item reads insufficient for multi-item transactions with invariants?

### Exercise 16 — Analyzing a History With Two Writes

~~~text
K initially 0
W1: invoke 1, response 3, write(1)
W2: invoke 2, response 6, write(2)
R1: invoke 4, response 5, read() -> 1
R2: invoke 7, response 8, read() -> 2
~~~

Find a valid linear order or prove none exists. Note that W1 and W2 overlap, while R2 starts after W2 completes.

### Exercise 17 — Timestamp Counterexample

Two servers have a 500 ms clock skew. The system uses client timestamps for last-write-wins. Construct a timeline where a write finishing later has a smaller timestamp than an older write, and explain why timestamps do not automatically enforce real-time order.

### Exercise 18 — Jepsen-Style Testing

Write a test plan for a key–value register including concurrent clients, operation IDs, invoke/response logging, CAS, reads after ACK, node kills, network partitions, failovers, timeouts, and a history checker. State which conclusions **must not be drawn** when timing info or pending operations are incomplete.

### Exercise 19 — Latency Trade-Offs

A view-count dashboard tolerates 5 seconds of lag, whereas admin permission grants must never read stale state. Choose consistency modes and protection levels for each API, plus the p95/p99, replication lag, and conflict/timeout metrics to monitor.

### Exercise 20 — Writing a Linearizability Contract

Take the **ClaimSeat** API and write a short specification covering: **object/key identity, sequential specification, success response, real-time order guarantee, CAS predicate, read mode, write durability, retry/idempotency, UNKNOWN outcome, failover behavior, and typical violation tests**. Do not just write “the database guarantees strong consistency” without stating scope.

---

**Conclusion:** Linearizability is the promise that **every operation can be viewed as taking effect at a point between its invocation and response**, and the order of those points **never inverts real-time completed-before–started-after precedence**. **Overlapping** operations can be ordered in multiple ways, yet all outcomes must fit **one valid sequential history** for the object. Applying it in NoSQL requires identifying **the exact key/item/document and guaranteed APIs**, placing decisions in **conditional writes/CAS** when needed, understanding **replication, quorums, leaders, and failover**, distinguishing **sequential consistency, serializability, and strict serializability**, and verifying via **histories with invocations/responses, concurrency, and fault injection**. A trustworthy system does not merely store the right final value; it also **answers consistently with the order of actions users have actually seen complete**.
