# Total Order, Causal Order, and Concurrent Events

In a distributed system, multiple machines can process events simultaneously without sharing a perfect clock. A machine receiving a message later does not necessarily mean the send event happened later in real time; two events on two machines may also have no before-and-after relationship deducible from system information. Therefore, when describing the history of a distributed system, one must distinguish **causal order**, **concurrent events**, and **total order**.

This lesson belongs to the **Time and Consistency** chapter of the **COMPUTER_SCIENCE_SYSTEM_FOUNDATIONS** module. The topic connects logical clocks, message passing, data replication, and how nodes coordinate to observe a common history. It lays the groundwork for understanding causal consistency, total-order broadcast, write ordering in distributed databases, and the difference between a valid order and an order reflecting real time.

After this lesson, you can:

- Define the *happens-before* relation and determine when two events are concurrent.
- Distinguish per-process order, causal order, total order, and real-time order.
- Compute and interpret Lamport logical clocks.
- Use vector clocks to detect causal relationships or concurrency.
- Explain causal consistency and why concurrent writes can be observed in different orders.
- Describe how systems establish a total order using a sequencer, consensus, or total-order broadcast.
- Distinguish total order, sequential consistency, and linearizability.
- Analyze examples of data replication, event logs, and conflict resolution.

## 1. Why Is Event Ordering Hard in Distributed Systems?

In a program running on a single machine, the CPU and operating system provide an observable execution order within a thread or process, even though optimizations and parallelism complicate internal ordering. In a distributed system, each node has its own clock, network latency varies, and messages can arrive late, duplicate, or drop before retransmission.

Consider two nodes A and B:

- A updates an order value and sends a notification to B.
- B receives the notification and creates a delivery record.
- Node C concurrently updates a customer profile without exchanging messages with A or B.

We have grounds to say the order update on A happened before the action on B because a message connects the two events. However, if C has no communication path linking it to those two events, we cannot determine whether C happened before or after them solely from local order on C.

### 1.1. Physical Clocks Do Not Create an Absolute Order

Each machine has its own physical clock. Clocks can diverge due to oscillator tolerances, drift, NTP/PTP sync, manual time adjustments, or differences in when timestamps are recorded. If machine A records timestamp 10:00:00.100 and machine B records 10:00:00.090, one cannot automatically conclude that B's event occurred before A's; clock skew can exceed the 10 ms difference.

Time synchronization reduces errors and aids operations, but does not turn independent clocks into a single perfect global clock. To represent causality, distributed systems typically use **logical clocks** and message-passing metadata rather than relying purely on physical timestamps.

### 1.2. What Is an Event?

In this lesson, an *event* is an identifiable action in the system model, such as:

- A process writing data to local memory.
- A node sending a message.
- A node receiving a message.
- A replica applying an update.
- A service confirming a transaction.

Conclusions about ordering depend on how we define events and the communication model. An event may be treated as atomic in an abstract model even if the real implementation consists of multiple operations.

## 2. The Happens-Before Relation

Lamport defined the **happens-before** relation, commonly denoted `a → b`, to describe when event `a` causally precedes event `b`.

This relation is built from three rules:

1. **Same process:** if two events occur in the same process and `a` precedes `b` in local order, then `a → b`.
2. **Message send–receive:** if `a` is the sending of a message and `b` is the receipt of that same message, then `a → b`.
3. **Transitivity:** if `a → b` and `b → c`, then `a → c`.

If neither `a → b` nor `b → a` holds, the two events are called **concurrent**, denoted `a || b`.

### 2.1. Single-Process Example

```text
Process A:
  a1: read config
  a2: compute new value
  a3: write value to memory

Local order:
  a1 -> a2 -> a3
```

Because these events are in the same process in program order, we have `a1 → a2`, `a2 → a3`, and by transitivity `a1 → a3`.

### 2.2. Cross-Message Example

```text
Process A                         Process B
  a1: update order
  a2: send notification ---------> b1: receive notification
                                   b2: create delivery task

Relations:
  a1 -> a2 -> b1 -> b2
```

Sending a message happens before receiving that message. Therefore, any event causally preceding the send also precedes the receive and events following the receive.

### 2.3. No Causal Link Means Concurrent in the Model

```text
Process A                         Process B
  a1: update counter               b1: update profile
  a2: write local log              b2: write local log

No message or dependency chain connects the two processes:
  a1 || b1
```

"Concurrent" here does not necessarily mean the two operations took place during the exact same nanosecond. It means the model lacks sufficient causal links to determine which operation preceded the other. Two events can occur on two machines at different physical times and still be concurrent under happens-before.

## 3. Partial Order and Total Order

The relation `→` defined above is a **strict partial order**: it is transitive and irreflexive (no event happens before itself). Including equality yields the non-strict relation `a ≤ b` when `a = b` or `a → b`, which is reflexive, antisymmetric, and transitive.

The key point is that not every pair of events is comparable. For two concurrent events, neither `a → b` nor `b → a` holds.

A **total order** orders every pair of distinct events: for any two events `a` and `b`, exactly one of `a < b` or `b < a` holds. A total order thus adds a before–after choice even for pairs that are causally concurrent.

### 3.1. Illustrating a Partial Order

```text
          a1
          |
          v
          a2 ---------> b1
                         |
                         v
                         b2

          c1 ---------> c2

Branch c1-c2 has no causal relationship with chain a1-a2-b1-b2.
```

We know the order within each chain and along connected edges. However, there is no basis to conclude whether c1 happened before or after b1. This relation is a partial order because some pairs are incomparable.

### 3.2. Constructing a Total Order

We can choose an order consistent with known relationships:

```text
a1 < a2 < b1 < b2 < c1 < c2
```

Or, as long as causal edges are not violated:

```text
c1 < a1 < a2 < b1 < c2 < b2
```

Both orders are valid if `c1` and `c2` are independent of the A/B chain. Choosing an order between concurrent events is an extra convention; it does not prove the earlier-placed event actually happened earlier in physical time.

### 3.3. Total Order Must Respect Causality When Causality Is Required

In many systems, a desired total order must **extend** causal order: if `a → b`, then the total order must also place `a` before `b`. Concurrent events are then ordered by an auxiliary rule, such as logical timestamps paired with node IDs or an order decided by a sequencer.

Not every arbitrary total order automatically preserves causality. A sorter relying solely on physical timestamps can invert order if clocks are skewed. Mechanisms that construct a total order must guarantee the constraints required by the application.

## 4. Lamport Logical Clocks

A **Lamport clock** is an integer-based logical clock used to assign timestamps such that causal relationships are reflected in timestamp ordering. It does not measure real time and does not reveal the exact time distance between two events.

Each process maintains a logical counter `L`. Update rules:

1. Initialize the process counter to 0.
2. Before each internal event or message send, increment the counter by 1; the event's timestamp is the new value.
3. When sending a message, attach the current Lamport clock value.
4. When receiving a message carrying timestamp `t`, update `L = max(L, t) + 1` and assign that value to the receive event.

Under these rules, if `a → b` then `L(a) < L(b)`.

### 4.1. Example of Computing Lamport Clocks

Suppose A and B start with clocks at 0:

```text
Process A                         Process B
  a1: local event, L=1
  a2: send m, L=2 -------------> b1: receive m, L=max(0,2)+1=3
                                  b2: local event, L=4
```

We have `L(a2)=2` and `L(b1)=3`, matching the send–receive relation `a2 → b1`. The logical clock on B jumps to 3 because the message carries evidence that an event with timestamp 2 occurred prior to the receive event.

### 4.2. Lamport Clocks Do Not Detect All Causal Relationships Exactly

The valid direction of Lamport's property is:

```text
a -> b  implies  L(a) < L(b)
```

The converse does not hold in general:

```text
L(a) < L(b)  does not imply  a -> b
```

Two unrelated events can receive timestamps 1 and 4 simply because one process had more local events. A smaller timestamp does not prove there was a message path or causal dependency.

### 4.3. Using Lamport Timestamps to Create a Total Order

So that all nodes sort events consistently, one can use the sort key:

```text
(Lamport timestamp, process ID)
```

Compare lexicographically: compare timestamps first; if equal, compare process IDs by a fixed rule. If `a → b`, a's Lamport timestamp is smaller than b's, so the key pair also puts a before b. For two concurrent events with equal timestamps, the process ID breaks the tie.

Example:

| Event | Lamport time | Node ID | Key |
| --- | ---: | --- | --- |
| a1 | 5 | A | (5, A) |
| b1 | 5 | B | (5, B) |
| c1 | 6 | C | (6, C) |

If the identifier rule orders A before B, the total order is `a1 < b1 < c1`. The ordering between a1 and b1 is merely a tie-breaker; it does not assert a causal link between the two events.

An important caveat: all nodes must have the same set of events and the same sorting rule. Merely sorting locally received messages on each node does not guarantee that all nodes see the same set of events at the same time or deliver the same order. Achieving total-order broadcast also requires a delivery protocol, fault handling, and consistent delivery conditions.

## 5. Vector Clocks

Lamport clocks preserve causal order in one direction, yet cannot accurately distinguish every pair of concurrent events. A **vector clock** stores a vector of counters, each component tracking the logical progress of one process. With a fixed set of `N` processes, the vector has `N` components.

Each process maintains vector `V`:

1. Initialize all components to 0.
2. Before an internal event or send, increment the process's own component by 1.
3. On send, attach the entire current vector.
4. When receiving vector `W`, take the element-wise max between the local vector and `W`, then increment the receiving process's component by 1.

### 5.1. Comparing Two Vectors

Given two vectors `V(a)` and `V(b)`:

- `V(a) < V(b)` if every component of V(a) is less than or equal to the corresponding component of V(b), and at least one component is strictly smaller.
- If `V(a) < V(b)`, event a causally precedes b in the vector clock model.
- If neither `V(a) < V(b)` nor `V(b) < V(a)` holds, the two events are concurrent.

### 5.2. Example with Two Independent Processes

Suppose there are two nodes A and B, with vectors ordered [A, B]:

```text
A performs an event:
  a1: [1, 0]

B performs an independent event:
  b1: [0, 1]
```

Comparing [1, 0] with [0, 1]:

- Component A: 1 is greater than 0.
- Component B: 0 is less than 1.

Neither vector is component-wise smaller than the other. Therefore a1 and b1 are concurrent.

### 5.3. Example After Message Exchange

Node A sends a message to B:

```text
A: event a1 -> vector [1, 0]
A: send m  -> vector [2, 0]
B: receive m
   max([0, 0], [2, 0]) = [2, 0]
   increment B component -> [2, 1]
```

The receive event at B has vector [2, 1], which is greater than the send event's vector [2, 0]. The vector shows that B knows about A's prior events plus B's own new receive event.

### 5.4. Comparing Lamport Clocks and Vector Clocks

| Feature | Lamport clock | Vector clock |
| --- | --- | --- |
| Form | One integer per process | Vector with one component per process |
| Preserves causal direction | Yes: a → b implies L(a) < L(b) | Yes: a → b corresponds to V(a) < V(b) in the standard model |
| Exact concurrency detection | No | Yes, when vectors are fully maintained per the model |
| Metadata size | Small, O(1) per event | O(N) components for N processes |
| Well-suited for | Sorting, tie-breaking, recording logical order | Detecting concurrent updates and causal relationships |

Vector clocks incur metadata overhead that scales with node count. Systems with dynamic membership, ephemeral nodes, or thousands of replicas may use dotted version vectors, compact version vectors, causal contexts, or other specialized mechanisms.

## 6. Concurrent Events and Update Conflicts

Two concurrent updates can originate from two clients working independently on the same record. There is no causal relationship between them if no message or dependency connects the two operations. The system must decide how to merge or arbitrate them.

Example of two replicas storing a profile:

```text
Replica A                         Replica B
  name = "Lan"                      name = "Lan"
  update city = "Hà Nội"            update phone = "090..."
  vector [2,0]                      vector [1,1]
```

If two independent changes affect different fields, the system can merge both. If both change the `city` field to different values, a conflict-handling policy is needed.

### 6.1. Ways to Handle Concurrent Updates

Common strategies include:

- **Last-write-wins (LWW):** pick the update with the larger timestamp or version according to a rule. Easy to implement, but can lose a valid update; skewed physical timestamps can affect outcomes.
- **Application merge:** apply business rules, such as merging independent fields, summing counters, or keeping both values for a user to decide.
- **Conflict record:** store both versions for the application or user to resolve later.
- **CRDT:** use data types and merge operations designed so replicas converge once all updates arrive, subject to the CRDT type's conditions.

No single policy fits all data. For example, a view counter can use a counter CRDT; contract content or account balances typically require stricter business rules and transactional control.

### 6.2. Concurrent Does Not Mean Occurring at the Exact Same Time

Two operations can be several seconds apart on physical clocks and still be concurrent under happens-before if no causal path connects them. Conversely, two operations with very close physical timestamps can still be causally ordered if one sends a message leading to the other.

Thus, "concurrent" in distributed systems is a relational concept, not a measure of clock timestamp overlap.

## 7. Causal Consistency

**Causal consistency** requires all replicas to observe causally related operations in the same order. If operation B is performed based on the result of operation A, no replica may show B as if A had never happened.

Example:

1. Alice creates a post.
2. Bob reads that post.
3. Bob writes a comment based on what he just read.

Bob's comment is causally linked to the post. A replica serving another user should not display the comment before the original post.

### 7.1. What Does Causal Consistency Allow?

Concurrent operations with no causal relationship can be observed in different orders across replicas, provided causal constraints are respected. This differs from total-order consistency, where the system picks a single shared order for all ordered operations.

```text
Replica 1 can see:  A, B
Replica 2 can see:  B, A

This can be valid if A and B are concurrent.

But if A -> C:
every replica must preserve A before C.
```

### 7.2. Why Is Causal Consistency Useful?

- Preserves dependency orders users expect, such as a post before its comments.
- Can reduce global coordination overhead compared to forcing every operation into a total order.
- Suits collaborative systems, social networks, distributed storage, and multi-region applications.

In return, the system must carry or infer causal context, track dependencies, and potentially delay surfacing an update until its causal predecessors are present.

## 8. Total-Order Broadcast

Within a replica group, **total-order broadcast** (often called atomic broadcast in the literature) is a message-delivery abstraction with specific delivery properties. Exact formulations vary by fault model, though commonly one considers:

- **Validity:** if a correct process broadcasts a message, it is eventually delivered under the model's liveness conditions.
- **Agreement:** if one correct process delivers a message, other correct processes eventually deliver that message.
- **Integrity:** no un-broadcast messages are delivered, and no duplicates violate the rules.
- **Total order:** all correct processes deliver messages in the same order.

When an application needs all replicas to apply the exact same sequence of updates, total-order broadcast helps build a unified history.

### 8.1. Sequencer

An intuitive implementation uses a sequencer:

1. Nodes send update requests to the sequencer.
2. The sequencer assigns monotonically increasing sequence numbers.
3. Messages with sequence numbers are broadcast to replicas.
4. Replicas apply them in the order of assigned numbers.

```text
Node A ----\
            \
Node B ------> Sequencer: 101, 102, 103
            /       |
Node C ----/        v
               Replica group
         all nodes apply 101 -> 102 -> 103
```

A sequencer provides a clear decision point, yet can become a bottleneck or single point of failure. Systems need redundancy, new sequencer election, and guarantees against issuing two conflicting order histories.

### 8.2. Consensus and Total Order

Consensus protocols like Raft or Paxos enable a group of nodes to agree on the next value/entry in a log. Once entries are committed in a shared log order, state machine replication can apply them in that same order to produce consistent state.

Consensus is not simply "picking the largest timestamp." Protocols must handle node failures, network partitions, leader changes, and quorum conditions. Safety properties are prioritized to prevent two conflicting commit histories; liveness depends on assumptions about the network and surviving nodes.

### 8.3. Total Order Does Not Automatically Guarantee Causal Order Unless Enforced

A total-order protocol can pick an order among concurrent messages, yet unless designed to preserve causality, one cannot assume it always does. In many systems, the total order is required to be compatible with causal order; the protocol must ensure causally preceding messages are delivered before dependent ones.

## 9. Total Order, Sequential Consistency, and Linearizability

These three concepts are often conflated, yet they impose distinct constraints.

### 9.1. Total Order

Total order is a relation ordering every pair of elements in the set under consideration. When applied to distributed events, a total order can be chosen so all replicas process the same sequence. By itself, the concept of total order does not specify whether that order reflects real time or merely respects causality.

### 9.2. Sequential Consistency

A system is **sequentially consistent** if execution results are equivalent to a single sequential order of all operations, and that order preserves each process's individual program order. However, the shared sequential order need not preserve real-time order between operations on different processes.

For example, process P's operation might complete before process Q's operation starts on a real clock, yet sequential consistency does not necessarily force the total order to place P before Q if no corresponding program-order constraint ties them.

### 9.3. Linearizability

**Linearizability** requires each operation to appear to take effect at an instantaneous point between its invocation and response, and the chosen sequential order must respect **real-time order**: if operation A completes before operation B begins, A must precede B in the linear order.

Therefore:

- Sequential consistency preserves each process's program order.
- Linearizability preserves program order and real-time constraints between operations.
- A linearizable system is also sequentially consistent under standard models, though the converse is false.

### 9.4. Comparison Table

| Property | Causal consistency | Sequential consistency | Linearizability |
| --- | --- | --- | --- |
| Preserves causal order | Yes | Not necessarily beyond program order | Yes, when causality is reflected in execution order |
| Preserves per-process program order | Yes | Yes | Yes |
| Preserves real-time order across non-overlapping operations | Not required | Not required | Yes |
| Forces a single shared total order on all operations | No; concurrent ops may differ in order | Has a shared sequential order | Has a shared linear order |
| Coordination typically required | System-dependent; can be lower | Implementation-dependent | Typically requires stronger coordination in distributed systems |

Note: "total order" is a property of an ordering relation; sequential consistency and linearizability are memory/operation consistency models with additional conditions. Do not treat the three terms as three names for the same thing.

## 10. Example: Two Users Updating the Same Account

Suppose two nodes read an initial balance of 100:

- Node A processes a deposit of 20.
- Node B processes a withdrawal of 30.

If two independent operations run concurrently on two replicas and both write values computed from the old balance, LWW might keep only one update. The system could end up at 120 or 70 instead of 90.

```text
Initial: balance = 100

Replica A: read 100 -> add 20 -> write 120
Replica B: read 100 -> subtract 30 -> write 70

If overwritten by last-write-wins:
  result could be 120 or 70

If both transactions are applied properly:
  100 + 20 - 30 = 90
```

For account balances, merely picking a newer timestamp is usually insufficient. The system needs transactions/consensus or a controlled update model to preserve business invariants. This example shows that total order helps replicas apply the same sequence of transactions, yet ordering alone does not replace balance checks, atomicity, and business rules.

### 10.1. Same Order Does Not Mean Same Result If Operations Are Non-Deterministic

For state machine replication to yield identical states, replicas must apply the same order and operations must be deterministic given the same input state. If commands depend on local time, node-local random numbers, or unsynchronized environment state, the same order can still produce diverging results.

Systems typically place non-deterministic values into the log as part of the agreed input data, or design operations to be deterministic across all replicas.

## 11. Choosing Mechanisms Based on Application Requirements

Not every system needs total order or linearizability. Choose a model based on data characteristics, operation dependencies, and coordination cost:

| Need | Suitable mechanism | Reason |
| --- | --- | --- |
| See a post before comments based on it | Causal consistency | Preserves causal order of content and replies |
| Detect two replicas editing the same object | Vector clock/version vector | Identifies ordered vs. concurrent versions |
| All replicas apply the same command sequence | Total-order broadcast or replicated log | Agrees on application order |
| Read/write a balance with strict transactional semantics | Transactions/consensus with an appropriate strong model | Preserves invariants and operation order |
| Record independent telemetry accepting approximate order | Timestamps, Lamport clocks, or partitioned ordering | Avoids global coordination overhead when unnecessary |

A single system may use different models in different parts. For instance, configuration metadata may require strong ordering, while telemetry can be collected per partition and processed asynchronously.

## 12. Limitations and Implementation Considerations

### 12.1. Lamport Timestamps Are Not Physical Timestamps

A Lamport value of 100 does not mean an event happened at second 100 or exactly 10 time units after an event at Lamport 90. It only encodes logical order via counter-increment and message-passing rules.

### 12.2. Vector Clocks Require Process Identity Management

Standard vector clocks assume knowing which component corresponds to which process. When nodes join/leave, membership changes, or IDs are reused, epoch and causal-context management rules are needed to avoid invalid comparisons.

### 12.3. Message Loss and Node Failures Affect Liveness

An ordering algorithm can be safe in ordering yet fail to deliver messages if the node deciding order crashes or the network violates assumptions. Total-order broadcast and consensus need recovery mechanisms, timeouts, quorums, or leader election depending on the model.

### 12.4. Physical Timestamps Remain Useful

Physical clocks are useful for operational logs, expirations, schedules, and approximate analysis. Yet when proving causal dependencies or agreeing on update order, you must supplement them with causal metadata or suitable consistency protocols. Hybrid Logical Clocks combine physical time with logical counters in some systems, though they also do not replace all requirements of consensus or linearizability.

## 13. Common Misconceptions

| Common misconception | Accurate understanding |
| --- | --- |
| "A smaller timestamp always means the event happened earlier." | Physical clocks can be skewed; Lamport timestamps only preserve causal direction and do not measure real time. |
| "Concurrent means two events happened at the exact same moment." | Concurrent means there is no happens-before relation in the model. |
| "If L(a) < L(b), then a definitely caused b." | Lamport clocks lack the reverse implication; two independent events can still have different timestamps. |
| "A vector clock is just a more accurate timestamp." | Vector clocks represent causal context and detect concurrency; they do not measure physical time. |
| "Total order automatically reflects real time." | Total order merely orders all events; respecting real-time order requires a stronger condition like linearizability. |
| "Having the same order on all replicas guarantees identical state." | Operations must also be deterministic and applied to the same starting state; unsynchronized local side effects can diverge results. |
| "Causal consistency forces all concurrent updates into the same order." | It preserves causal order; concurrent updates can be observed in different orders. |
| "Picking the largest timestamp always resolves conflicts safely." | LWW can drop updates and depends on timestamp quality; policies must fit the data. |
| "Consensus is just sorting messages by ID." | Consensus must agree on decisions under faults and asynchronous networks, with specific safety/liveness properties. |

## 14. Self-Check Questions

**Q1.** Two events occur in the same process, with event a preceding b in program order. What is their happens-before relation?

**Answer:** `a → b`. A process's local order is one of the foundational rules of happens-before.

**Q2.** Node A sends message m and node B receives that exact message. What relation holds between send and receive?

**Answer:** The send event happens before the receive event: `send(m) → receive(m)`.

**Q3.** If neither `a → b` nor `b → a` holds, what do we conclude?

**Answer:** a and b are concurrent under the happens-before relation, denoted `a || b`. This does not assert they happened at the exact same physical instant.

**Q4.** What does a Lamport clock guarantee when a → b? Does the converse hold?

**Answer:** It guarantees `L(a) < L(b)`. The converse does not hold in general; an increasing timestamp does not prove causality.

**Q5.** What ordering relation holds between two vectors [2, 0] and [0, 3]?

**Answer:** Neither vector is component-wise smaller than the other, so the corresponding events are concurrent in the vector clock model.

**Q6.** Why do systems use total-order broadcast?

**Answer:** So that correct processes/replicas deliver messages in the same order, typically to apply the same sequence of updates or commands.

**Q7.** How is linearizability stronger than sequential consistency?

**Answer:** Linearizability also preserves real-time order: if operation A completes before B starts, A must precede B in the linear order.

**Q8.** Two replicas edit a record without exchanging messages beforehand. What can be used to detect that the two versions are concurrent?

**Answer:** Vector clocks or version vectors, provided the system maintains complete causal metadata for the relevant replicas.

## Key Takeaways

**Happens-before** represents causal relationships: same-process order, send–receive message relationships, and transitivity. When neither direction holds, two events are **concurrent**. This is a partial order because not all pairs of events are comparable.

**Lamport clocks** generate logical timestamps preserving causal direction without directly detecting concurrency. **Vector clocks** store causal context to distinguish related events from concurrent events. **Total order** adds an ordering between every pair of events; when used in distributed systems, the protocol must ensure replicas receive the same order and respect required causal constraints.

Finally, distinguish total order from **sequential consistency** and **linearizability**. A shared total order does not automatically reflect real time; linearizability requires that. Choosing a model that matches the data and business rules helps a system balance correctness, latency, fault tolerance, and coordination cost.
