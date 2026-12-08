# Linearizability and Sequential Consistency

## 1. Why Do Systems Need Consistency Models?

In concurrent and distributed systems, multiple processes can read or write the same data. Operations interleave, messages travel across networks with varying latencies, and data replicas can be updated at different times. Therefore, the question "what is the current value?" does not always have a simple answer.

A **consistency model** describes the outcomes a system permits when multiple reads and writes occur concurrently. This model is a contract between the storage system and the application: what ordering guarantees the application can rely on, and under what circumstances the system is allowed to return stale results.

Two important models are:

- **Sequential consistency**: results are equivalent to a single sequential order of all operations, in which each process's operation order is preserved.
- **Linearizability**: in addition to the requirements above, the sequential order must also respect the real-time order between non-overlapping operations.

Linearizability imposes a stronger requirement than sequential consistency. The core difference is that linearizability cares whether one operation completed before another operation began. Sequential consistency only requires preserving program order within each process; it can reorder operations across different processes even when they do not overlap in real time.

In Computer Science System Foundations, this topic connects synchronization, shared memory, replication, network communication, and distributed systems. Understanding both models accurately helps choose read/write strategies, design APIs, and evaluate trade-offs among correctness, latency, and availability during failures.

## 2. From Individual Operations to Execution Histories

To specify consistency, we first record the history of operations on a shared object, such as a readable and writable register.

An operation typically has two events:

- **Invocation**: the process invokes the operation.
- **Response**: the operation returns a result or completes.

For example, `read(x)` has an invocation when the client sends the read request and a response when the client receives the value. `write(x, 5)` has an invocation when the write starts and a response when the system acknowledges that the write completed.

A **history** is a sequence of invocations and responses across multiple processes, potentially interleaved. The history shows which operations overlap, which finish before others begin, and what result each operation returns.

### 2.1. Real-Time Order

We say operation A precedes operation B in real-time order if A's response appears before B's invocation. We can write:

~~~text
response(A) < invocation(B)
~~~

This means A completed before B began. Such two operations are **non-overlapping**.

If B's invocation occurs before A's response, the two operations may overlap. In that case, merely looking at start or end instants is insufficient to conclude which operation must come first in a valid sequential order.

~~~mermaid
sequenceDiagram
    participant P1 as Process P1
    participant P2 as Process P2
    P1->>P1: Invocation A
    P1->>P1: Response A
    P2->>P2: Invocation B
    P2->>P2: Response B
    Note over P1,P2: A completes before B starts
~~~

In this example, every sequential order respecting real time must place A before B.

### 2.2. Program Order

Each process has its own order of operations. If P1 invokes A and then invokes B, a consistency model must preserve A before B in P1's observed order.

~~~text
P1: write(x, 1) -> read(x)
P2: read(x) -> write(y, 1)
~~~

Sequential consistency preserves operation order within each process, but does not necessarily preserve time order between two different processes.

### 2.3. Sequential Specification

An object typically has a **sequential specification** describing its behavior when operations execute one after another without overlapping. For example, for a register initially at 0:

| Operation | Behavior per specification |
|---|---|
| `write(x, v)` | Sets the value of x to v |
| `read(x)` | Returns the current value of x |

A valid concurrent history must be explainable by a sequential order in which each operation obeys this specification. The two models under study differ in the constraints placed on that sequential order.

## 3. Sequential Consistency

Sequential consistency requires that the result of a concurrent execution be equivalent to executing all operations in some single sequential order, while keeping each individual process's operation order intact.

There are two main conditions:

1. All operations can be arranged into a total order.
2. That order preserves each process's program order and conforms to the object's sequential specification.

Sequential consistency **does not require** the total order to preserve real-time order across different processes. A read operation can be placed before a write operation in the sequential order, even if on a real clock the write completed before the read began.

### 3.1. Single-Register Example

Initially `x = 0`.

~~~text
P1: write(x, 1)   // completes
P2: read(x)       // begins afterward, returns 0
~~~

Returning 0 can satisfy sequential consistency if the chosen sequential order is:

~~~text
read_P2(x) -> write_P1(x, 1)
~~~

Each process's program order is preserved because each process has only one operation. Sequential consistency imposes no constraint that P1's write must precede P2's read simply because it finished earlier in real time.

This surprises many people: sequential consistency does not mean "every client always sees the latest data written before they started reading."

### 3.2. Two-Variable Example: Results Unexplainable by Any Sequential Order

Initially `x = 0`, `y = 0`. Two processes execute:

~~~text
P1: write(x, 1)
    write(y, 1)

P2: read(y) -> 1
    read(x) -> 0
~~~

No sequential order can both preserve P1's and P2's program orders and produce the two read results above:

- P1 requires `write(x, 1)` before `write(y, 1)`.
- P2 reads `y = 1`, so `write(y, 1)` must precede the read of y.
- P2 reads `x = 0`, so the read of x must precede `write(x, 1)` assuming no other writes.
- P2 requires the read of y before the read of x.

Combining the constraints:

~~~text
write(x, 1)
    < write(y, 1)
    < read(y) -> 1
    < read(x) -> 0
    < write(x, 1)
~~~

We get an ordering cycle, so no valid total order exists. This history violates sequential consistency.

This example shows that sequential consistency still prevents outcomes that contradict program order, even though it allows certain stale reads across processes.

## 4. Linearizability

Linearizability requires that each operation appear to take effect at an instantaneous point between its own invocation and response. This abstract point is called a **linearization point**.

Operations can overlap in reality, yet the system must explain results as if they occurred in a single sequential order. That order must:

- Conform to the object's sequential specification.
- Preserve each process's program order.
- Preserve real-time order: if A completes before B begins, A must precede B.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant S as Shared Object
    C->>S: Invocation write(x, 7)
    Note over S: Linearization point
    S-->>C: Response OK
    Note over C,S: Effect is treated as occurring at a point between invocation and response
~~~

A linearization point is an abstract concept. It does not have to be a specific machine instruction or a recorded timestamp; it merely needs to exist within the interval while the operation is active and help prove correctness.

### 4.1. Read-After-Write Example

Initially `x = 0`.

~~~text
P1: write(x, 1) -> completes
P2: read(x)     -> starts after P1 completes
~~~

Because the write completed before the read began, linearizability forces the write to precede the read in the linear order. Thus `read(x)` must return 1, assuming no other writes intervene.

Returning 0 violates linearizability, even though it could be explained under sequential consistency.

### 4.2. Two Overlapping Operations

Initially `x = 0`:

~~~text
P1: invoke write(x, 1) ---------------- response
P2:       invoke write(x, 2) -- response
~~~

The two writes overlap because P2 starts before P1 finishes. Linearizability can choose either order as long as each order fits the invocation/response intervals and specification:

- P1 before P2: final value is 2.
- P2 before P1: final value is 1.

A read starting after both writes complete must observe the value of whichever operation is placed later in the linear order. The system cannot arbitrarily pick an outcome unexplainable by either valid order.

### 4.3. Linearization Points in Data Structures

Some intuitive examples:

| Structure or operation | Where the linearization point might lie |
|---|---|
| Atomic register | The instant the atomic load/store takes effect |
| Compare-and-swap (CAS) | The instant the CAS success or failure is atomically decided |
| Atomic counter | The instant fetch-add updates the value |
| Concurrent queue | The point an item is enqueued or dequeued per the algorithm |
| Mutex lock | The point a thread acquires ownership or releases the lock per its contract |

In lock-free data structures, the linearization point is sometimes a CAS on an internal pointer or state. Finding this point helps prove concurrent operations are equivalent to a sequential history.

## 5. Direct Comparison of the Two Models

| Property | Sequential consistency | Linearizability |
|---|---|---|
| Has a total order of operations | Yes | Yes |
| Preserves program order within each process | Yes | Yes |
| Matches the object's sequential specification | Yes | Yes |
| Preserves real-time order across non-overlapping operations | Not required | Required |
| Can return a stale value after a write completed before the read started | Possible | No, unless a newer write exists in a valid order |
| Stronger constraint | Weaker | Stronger |

Relationship:

~~~text
Linearizability  =>  Sequential consistency
Sequential consistency  -X->  Linearizability
~~~

Every linearizable history satisfies sequential consistency because it already preserves program order and additionally preserves real-time order. The converse does not hold: the stale-read example in Section 3.1 can be sequentially consistent without being linearizable.

### 5.1. A Total Order Does Not Mean All Operations Actually Run Sequentially

Both models allow operations to execute concurrently and overlap. "Sequential" here refers to explaining outcomes via an abstract order, not forcing the system to lock everything and run one operation at a time.

A concurrent algorithm can process many operations simultaneously and still be linearizable if each operation has a linearization point and they can be arranged into a valid order. Linearizability is a property of observable results, not an implementation requirement to execute serially.

### 5.2. A Read Outcome Table

Suppose a register starts at 0, with only one write `write(x, 1)` and one read `read(x)`:

| Timing relationship | Read result | Sequential consistency | Linearizability |
|---|---:|---|---|
| Write completes before read starts | 1 | Valid | Valid |
| Write completes before read starts | 0 | Possibly valid | Invalid |
| Write and read overlap | 0 | Possibly valid | Possibly valid |
| Write and read overlap | 1 | Possibly valid | Possibly valid |

When operations overlap, linearizability can place the read's linearization point before or after the write's, provided that point lies inside each operation's invocation–response interval and the resulting order is valid.

## 6. Formal Description via Histories

A precise way to check consistency is to see whether a history can be arranged into a valid sequential history.

Let:

- `H` be the observed history of the system.
- `S` be a sequential history in which operations do not overlap.
- `po` be the per-process program order.
- `rt` be the real-time relation between non-overlapping operations.

For sequential consistency, we must find an ordering S that:

1. Contains the completed operations in H.
2. Preserves program order `po`.
3. Obeys the object's sequential specification.

For linearizability, S must satisfy those conditions plus:

4. Preserves real-time order `rt`.

In other words, linearizability seeks a sequential order consistent with the intervals during which operations actually occurred, while sequential consistency only needs a total order preserving each individual process's order.

### 6.1. Pending Operations When a History Ends

A history may end while some operations have been invoked but have not yet received a response. For example, a client sends a write request and loses connectivity before receiving the outcome. We do not know whether the operation took effect.

In the formal definition, checking can consider completing or dropping pending operations, provided the resulting history still satisfies the model's constraints. In real systems, this uncertain outcome state is crucial: a client should not assume an operation failed merely because the response was lost.

### 6.2. Checking via Ordering Constraints

For small histories, one can construct a constraint graph:

- Add an edge from A to B if program order requires A before B.
- For linearizability, add an edge from A to B if A's response precedes B's invocation.
- Add constraints from the sequential specification—for example, in a history with only one write from initial value 0 to 1, a read returning 0 must precede that write.

If the graph has a cycle, no total order satisfies all constraints. If acyclic, find a topological order and verify each operation's output step by step against the object specification.

For large histories with many concurrent operations, checkers typically use search/backtracking or specialized algorithms; merely counting stale reads is not enough to prove or refute every model.

## 7. Linearizability Is Compositional

A useful property of linearizability is that it is **compositional** (composable per object). If each individual object in a system is linearizable, the union of histories over those objects can also be checked per object without needing to find a new global order across all independent operations.

For example, a service has two independent registers `account_name` and `last_login`. If operations on each register are linearizable, each object can be verified independently.

However, this does not automatically create multi-object atomic transactions. Suppose a transfer operation must debit account A and credit account B. Even if both individual updates are linearizable, another client can still observe the intermediate state after A has been debited but before B is credited.

To make a transfer an atomic operation, the system needs a transaction or primitive spanning both accounts, such as a transaction with proper isolation and commit semantics. Per-object linearizability does not replace multi-object atomic transactions.

## 8. Implementing Linearizability in Distributed Systems

A common implementation uses a leader to coordinate write ordering. Clients send operations to the leader; the leader appends operations to a log, replicates them to followers per the protocol, and acknowledges only after the operation reaches the system's commit point.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant L as Leader
    participant F1 as Follower 1
    participant F2 as Follower 2
    C->>L: write(x, 9)
    L->>F1: Replicate log entry
    L->>F2: Replicate log entry
    F1-->>L: Acknowledge
    F2-->>L: Acknowledge
    Note over L,F2: Entry reaches commit condition
    L-->>C: Success
~~~

If the system uses consensus such as Raft or Paxos, replicas can agree on log order and commit points. To guarantee linearizability for writes, clients must receive success only after the write has committed under the protocol's safety rules.

### 8.1. Why Do Leader Reads Still Need Rules?

A newly elected leader might not yet know all entries committed in an earlier term or might not know whether it is still a valid leader. If it serves reads from local state too early, the result can be stale relative to an earlier completed operation.

Consensus systems typically provide linearizable read mechanisms such as:

- **Read index / quorum read barrier**: the leader confirms current leadership with a quorum and serves the read only after its state catches up to the required commit index.
- **Lease-based read**: the leader serves reads during a lease window when clock assumptions, renewal, and leadership guarantees hold.
- **Reads through the log**: routing read operations through log order when a simpler proof is preferred, at extra cost.

Merely sending requests to a node labeled "leader" does not automatically guarantee linearizable reads. You must know how the protocol handles leader transitions, commit index advancement, read barriers, and clock assumptions.

### 8.2. Sequential Consistency and Reading from Nearby Replicas

Sequential consistency can allow a system to serve reads from a non-leader replica if the replica and protocol coordinate to maintain a total order consistent with each client's program order. However, simply reading locally does not automatically yield sequential consistency.

For example, a client writes and then reads from a replica that has not yet received the write, seeing stale data. If the same client's program order requires write before read, that outcome violates sequential consistency. The system needs session ordering, replica synchronization, or an equivalent mechanism to preserve that order.

## 9. Sequential Consistency in Multiprocessor Systems

Sequential consistency does not appear only in distributed databases. It is also a memory model in computer architecture.

In multithreaded programs, multiple CPU cores can read and write shared memory locations. Processors and compilers optimize by reordering operations or buffering them in store buffers. Consequently, the operation order observed by one core is not necessarily identical to that observed by another.

A sequentially consistent memory model requires that execution results be explainable by a single total order of memory operations preserving each thread's program order.

### 9.1. Store Buffering Example

Initially both x and y equal 0:

~~~text
Thread 1:                 Thread 2:
write(x, 1)               write(y, 1)
r1 = read(y)              r2 = read(x)
~~~

If both threads read 0, we have:

- Thread 1 writes x before reading y.
- Thread 2 writes y before reading x.
- Both reads see the initial value, so in any sequential order, each read must precede the corresponding write.

The constraints form a cycle:

~~~text
write(x, 1) < read(y, 0)
            < write(y, 1)
            < read(x, 0)
            < write(x, 1)
~~~

Therefore, both threads reading 0 is incompatible with sequential consistency. Some architectures or weak memory models allow this outcome unless a fence or atomic operations with sufficiently strong memory ordering are used.

### 9.2. Memory Fences and Atomic Operations

A **memory fence** restricts reordering of memory operations across a boundary according to architecture or language rules. Atomic operations with `sequentially consistent` ordering can provide a consistent global order for atomic operations within the specified scope.

Do not assume ordinary variables in multithreaded programs automatically have sequential consistency. Programming languages define their own memory models; use mutexes, atomics, and memory orderings properly to avoid data races and undefined behavior.

### 9.3. Distinguishing Memory Models from Distributed Service Models

The sequential-ordering idea is similar, but the scope differs:

- In memory models, operations are typically loads/stores/atomics on memory locations.
- In distributed systems, operations can be object reads/writes over a network, RPCs, or database calls.
- In both, sequential consistency preserves program order without necessarily preserving real-time order across different processes/threads.

## 10. Linearizability, Serializability, and Strict Serializability

These concepts all use sequential ordering to define correctness, yet they apply to different units.

| Concept | Unit ordered | Key constraint |
|---|---|---|
| Sequential consistency | Operations of multiple processes | A total order preserving program order |
| Linearizability | Operations on concurrent objects | A sequential order preserving real-time order |
| Serializability | Database transactions | Results equivalent to some serial schedule of transactions |
| Strict serializability | Database transactions | Serializability plus real-time order between non-overlapping transactions |

**Serializability** does not by itself guarantee that a transaction finishing earlier must precede a transaction starting later. Strict serializability adds that real-time constraint.

Linearizability is typically formulated for operations on a single object such as a register, queue, or counter. Strict serializability is typically used for transactions that may read/write multiple records. The two are closely related in their real-time requirement, though atomic units and transaction boundaries must be clearly specified before comparing.

A database with serializable transactions may still allow a client to read from a stale replica after a prior transaction was acknowledged. If application requirements demand that reads reflect all operations completed before the read began, an appropriate real-time guarantee is needed, such as strict serializability or a linearizable API.

## 11. Comparison with Eventual Consistency and Causal Consistency

Sequential consistency and linearizability are relatively strong models. Distributed systems may also offer weaker models to reduce coordination across replicas.

### 11.1. Eventual Consistency

**Eventual consistency** generally promises that if no new updates arrive and synchronization continues, replicas will eventually converge to the same value. This model does not necessarily specify that all reads observe updates in the same order while converging.

For example, a user changes their profile picture. For a period, one server returns the new image while another still returns the old one. After replication completes, both servers hold the new version.

Eventual consistency fits data where convergence lag is acceptable, such as view counts, certain feeds, or read replicas. It is insufficient when business logic requires reading the latest confirmed result immediately.

### 11.2. Causal Consistency

**Causal consistency** preserves causal order between dependent operations. If operation B is performed based on the result of A, any process observing B must also observe A before B.

Independent operations with no causal link can be observed in different orders across replicas. Causal consistency therefore preserves essential ordering without forcing a single global total order like sequential consistency.

For instance, a user publishes a post and another user comments on it. The system should ensure readers see the post before the comment that depends on it, even if other independent updates arrive in different orders.

### 11.3. Guidance Table

| Model | Key guarantee | What is not necessarily guaranteed |
|---|---|---|
| Linearizability | Sequential order and real-time order | Does not make multi-object operations a single transaction |
| Sequential consistency | A single total order preserving program order | Does not require preserving real-time order across processes |
| Causal consistency | Preserves order among causally related operations | Does not create a total order for all independent operations |
| Eventual consistency | Replicas converge if updates stop and sync continues | Does not guarantee current reads see the latest value or the same order |

Exact names and guarantees vary across products. When selecting a database or storage service, read the API's consistency contract rather than relying generically on labels like "strong" or "eventual".

## 12. Costs and Trade-offs of Choosing Linearizability

Linearizability simplifies application reasoning: once an operation returns success, any read starting afterward must observe state consistent with that completed operation. This is valuable for data requiring a single current state.

To guarantee real-time ordering across multiple replicas, systems usually must coordinate across nodes:

- Writes may require a leader and quorum or a consensus protocol.
- Reads may require confirming the leader is still valid, waiting for a commit index, or using a read barrier.
- During a network partition, some sides may have to reject or wait rather than return potentially stale results.
- Each network coordination round can add latency, especially when replicas are geographically distant.

Sequential consistency drops the real-time requirement across different processes, giving the system more freedom in ordering and serving operations. Still, it requires a total order preserving program order. Do not assume sequential consistency is always cheap or can always serve local reads; actual cost depends on the protocol, object scope, and how the system manages ordering.

### 12.1. CAP and Network Partitions

In the CAP theorem, C is typically understood as **linearizability** (atomic/linearizable consistency), A as availability under the theoretical definition, and P as the ability to continue operating under network partitions. Availability here means every request sent to a non-failing node must receive a response in finite time, not merely a general uptime metric.

When a partition occurs, nodes on the two sides cannot communicate. If both sides succeed on all read/write requests, they can produce a history unexplainable by a single linear order. To preserve linearizability, the system must restrict some operations, such as allowing only the quorum side to proceed while returning errors or waiting on the other side.

This does not mean every system must permanently pick a fixed CP or AP label. Behavior depends on operation type, quorum state, configuration, and how availability is defined in each scenario. Nor does CAP say a system can only pick two properties during normal operation; the sharp trade-off arises when a network partition occurs.

### 12.2. When Is Linearizability Worth the Cost?

Linearizability is generally worthwhile when stale results cause business errors:

- Checking and decrementing inventory when stock is low.
- Issuing sequence numbers or IDs that must be unique.
- Coordinating resource ownership or leadership.
- Updating balances, payment states, or quotas.
- Checking state before performing an irreversible action.

For data that can tolerate convergence delay, weaker models can reduce cost and improve availability under unstable network conditions.

## 13. Scenarios to Distinguish

### 13.1. Reading Immediately After Writing in the Same Process

~~~text
P1:
    write(x, 10) -> success
    read(x)      -> 10
~~~

Program order requires write before read. Both sequential consistency and linearizability must preserve this order. Returning an older value violates both models.

### 13.2. Another Process Reads After the Write Completes

~~~text
P1: write(x, 10) -> success
P2:                    read(x) -> 0
~~~

The read starts after the write completes. Sequential consistency can order the read before the write because there is no shared program order between P1 and P2. Linearizability cannot do that; it must order the write before the read.

### 13.3. Two Overlapping Operations

~~~text
P1: invoke write(x, 10) ---------------- response
P2:          invoke read(x) -> 0 -- response
~~~

If the read overlaps the write, linearizability can place the read before the write's linearization point and return 0. If the read started after the write's response, 0 is no longer valid unless a newer write occurred.

### 13.4. Client Switches Replicas Between Two Reads

A client reads from replica A and sees a new value, then switches to a lagging replica B and sees an old value. This can violate the client's program order if both reads belong to the same process/session and the model requires preserving observed order.

A system aiming to provide sequential consistency must ensure the global history is compatible with each client's order. Keeping each individual replica locally consistent is not enough.

### 13.5. Two Objects Updated Separately

An operation updating object A and then object B can expose an intermediate state to another client if each object is handled independently. Per-object linearizability does not automatically turn two operations into one transaction. If the application requires both changes to appear together, use a transactional API or a composite object with atomic operations.

## 14. Testing and Verifying Consistency

You cannot conclude a system is linearizable merely because a few test reads always return fresh values. You must collect a history and check whether that history can be explained by a valid ordering.

### 14.1. Recording Histories

A test can record:

- Process or client identifier.
- Operation type and arguments.
- Invocation timestamp.
- Response timestamp.
- Return value or error.
- Request ID to link events across logs and traces.

Use a reliable clock in the test environment to determine response-before-invocation relationships. If a distributed test records timestamps from multiple machines, clock skew can distort observed timing order; it is better to log events in a coordinating harness or synchronize time sources and allow appropriate error margins.

### 14.2. Linearizability Checkers

A checker takes a history and a sequential specification and searches for a valid placement of linearization points within each operation's invocation–response interval:

1. Preserve real-time constraints between non-overlapping operations.
2. Try candidate orders for overlapping operations.
3. After each choice, simulate object state per the sequential specification.
4. Prune any order whose output mismatches the actual response.
5. If a complete valid order remains, the history is linearizable; otherwise, it violates linearizability.

A sequential consistency checker drops cross-process real-time constraints, while still enforcing program order and the sequential specification.

### 14.3. Fault Testing

For replicated services, test:

- Stopping or restarting the leader during writes.
- Slowing, disconnecting, or partitioning some replicas.
- Dropping responses after the server may have committed.
- Changing leaders while clients are reading and writing.
- Sending concurrent operations to multiple replicas.
- Reading from multiple different clients after an operation returns success.

Tests must verify both return values and history ordering. A system may behave fine without faults yet violate linearizability during leader transitions or network recovery.

### 14.4. Testing Does Not Replace Proofs

A checker can uncover a violating history, yet finding no errors in a finite test suite does not prove all histories are valid. For concurrent data structures, combine testing with reasoning about linearization points, invariants, and execution path analysis.

## 15. Common Misconceptions and Design Errors

| Misconception or mistake | Why it is wrong | Correct understanding or fix |
|---|---|---|
| Thinking sequential consistency preserves real-time order | SC only preserves per-process program order | Add response-before-invocation constraints when linearizability is required |
| Thinking linearizability forces serial execution | Operations can still overlap and run concurrently | Find a linearization point inside each invocation–response interval |
| Treating every stale read as a linearizability violation | If a read overlaps a write, it can be linearized before the write | Check real-time relationships before concluding |
| Checking each replica in isolation | Locally consistent replicas do not ensure a valid global history | Check histories across multiple clients and replicas |
| Assuming a leader always serves linearizable reads | A leader may not have confirmed leadership or caught up on commits | Use read barriers, safe leases, or route reads through the log |
| Equating per-object linearizability with multi-object transactions | Separate operations can still expose intermediate states | Use transactions or atomic primitives spanning multiple objects |
| Using timestamps to order everything while ignoring clock skew | Machine clocks can diverge | Use invocation/response intervals, sequences, or proper causal metadata |
| Thinking serializability equals linearizability | Serializability does not automatically preserve real-time order | Determine whether strict serializability is needed |
| Assuming local reads always achieve sequential consistency | A client can switch replicas and see state go backward | Preserve session/program order across replicas |

## 16. Process for Choosing a Consistency Model

When designing an API or storage service, answer these questions:

1. Which objects require a single current state?
2. Must a client see a completed write when starting a subsequent read?
3. Are stale reads acceptable across different processes?
4. Across what scope must a client/session's program order be preserved?
5. Do operations updating multiple objects require atomic transactions?
6. What should the system do if the leader loses connectivity or the network partitions?
7. Must reads go through a quorum, read barrier, or lease, or can they be served from a nearby replica?
8. What extra latency is acceptable to achieve the chosen consistency level?
9. How will histories be recorded and checked in tests?
10. Does the API clearly document what is guaranteed after returning success?

A sound choice starts from business requirements. If an application requires "once a write finishes, any read starting afterward sees that write," linearizability is the direct contract. If it only needs a shared order preserving each client's order while tolerating real-time differences across clients, sequential consistency may suffice. If data can converge later, causal or eventual consistency may be more suitable.

## 17. Self-Check

1. Which ordering relations must sequential consistency preserve?
2. What extra condition does linearizability add?
3. Why is linearizability stronger than sequential consistency?
4. Where must a linearization point lie in an operation's lifecycle?
5. When two operations overlap, how can the system choose their ordering?
6. Why does a stale read after a previously completed write violate linearizability?
7. Why can that exact same stale read still satisfy sequential consistency?
8. How do you prove the two-variable history violates sequential consistency?
9. Does linearizability automatically guarantee atomic transactions across multiple objects?
10. Why might reading from a leader still require a read barrier?
11. What does sequential consistency describe in multicore memory models?
12. How does serializability differ from strict serializability?
13. What do eventual consistency and causal consistency guarantee?
14. What information does a linearizability checker need from a history?

**Answer hints:** SC requires a total order preserving each process's program order and the sequential specification; linearizability adds real-time order for non-overlapping operations; linearizability is stronger because every linearizable history is SC while the converse is false; the linearization point lies between invocation and response; overlapping operations can be ordered in any valid way; a read starting after a write's response must follow that write in linear order; SC can order the read before the write since it does not enforce cross-process real-time order; an ordering cycle proves no total order exists; per-object linearizability does not create multi-object transactions; a leader must confirm leadership and commit state before reading; the memory model enforces a total order of loads/stores preserving each thread's order; strict serializability adds real-time order to serializability; eventual requires convergence while causal preserves causal order; a checker needs invocations, responses, return values, process IDs, and the sequential specification.

## 18. Conclusion

Sequential consistency requires that all operations can be arranged into a total order preserving each process's program order and obeying the sequential specification. Linearizability adds a real-time constraint: if one operation completes before another begins, it must precede it in the linear order. Consequently, linearizability lets applications reason more directly about current state, though it often requires leader coordination, quorums, or read barriers and can increase latency or limit availability during partitions. Sequential consistency still maintains a global order while permitting reordering across different processes when unconstrained by program order. When designing systems, clearly define atomic units, ordering scopes, read-after-write behavior, and failure contracts.
