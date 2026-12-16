# Local Order, Per-Key Order, and Global Order Limits

In a dataflow pipeline, nodes can execute concurrently across multiple threads, processes, or machines. Parallelization increases throughput, yet raises a critical question: when multiple events update the same data, which ordering must be preserved?

A system may preserve order within one worker without preserving order across workers. It may also ensure events for the same account follow the exact order while events for different accounts run in parallel. If business logic demands a single unique order for every event across the entire system, stronger coordination is required—usually at the cost of latency, throughput, or availability.

Three scopes must be distinguished:

- **Local order:** order preserved within a specific thread, process, queue, or partition.
- **Per-key order:** events with the same key are processed in a deterministic order; different keys can run in parallel.
- **Global order:** every event within a defined scope has a single total order, even when arriving from multiple sources and nodes.

This lesson belongs to the **Distributed Execution** chapter of the `DATAFLOW_PROGRAMMING` module. It focuses on understanding ordering guarantee scopes, modeling causality, choosing partition keys, handling sequences/retries/rebalances, and determining when a sequencer or globally ordered log is needed.

## 1. Why Does Ordering Matter in Dataflow?

Suppose an account has an initial balance of 100,000 VND. Two events arrive at the pipeline: E1 adds 50,000 VND, E2 subtracts 30,000 VND. With simple addition/subtraction, the final balance is 120,000 VND regardless of which order is applied.

However, many business rules depend on state preconditions:
- E1 freezes the account.
- E2 transfers money out of the account.
- E3 unfreezes the account.

If E2 runs before E1, the transfer might be approved even though business order dictated the account was already frozen. If E1 runs after E2, the system has already produced a side effect that cannot be fixed merely by sorting the output.

| Business Domain | Why Ordering Matters? |
|---|---|
| Account balance | Debits/credits must follow transaction rules and balance checks |
| Order status | Must not transition from SHIPPED back to PAID due to a late old event |
| Inventory | Reservations and restocks must coordinate per SKU or warehouse |
| User session | Login, logout, and token refresh have before/after relationships |
| Database CDC | Changes to the same row must be applied in exact commit order |
| State machine | State transitions are only valid from specific prior states |

Not every event requires global order. You must identify the exact data scope where order affects correctness.

## 2. Three Ordering Scopes

~~~mermaid
flowchart TD
    I["Incoming events"] --> L["Local queue / worker"]
    I --> P["Partition by key"]
    P --> K1["Key A: ordered"]
    P --> K2["Key B: ordered"]
    K1 --> G["Global sequencer / ordered log"]
    K2 --> G
    G --> O["One total order"]
~~~

| Scope | Guarantee | Where Can Parallelism Happen? |
|---|---|---|
| **Local** | One execution context processes in arrival order | Across independent queues/processes |
| **Per-key** | Same key is ordered; different keys are independent | Across keys or partitions |
| **Global** | Every event in scope has a single total order | Some steps can run in parallel, but commits/visibility must be coordinated |

A FIFO queue in a single process only guarantees the order items are dequeued from that queue. It does not automatically guarantee order across two queues, two processes, or two broker partitions. A partitioned log can guarantee order within each partition without inherently creating a total order across all partitions.

## 3. Arrival, Processing, and Completion Order

Three milestones must be distinguished:

1. **Arrival/ingestion order:** the order events are received at a specific boundary.
2. **Processing/start order:** the order workers begin processing.
3. **Completion/commit order:** the order processing finishes or results are committed.

~~~mermaid
sequenceDiagram
    participant Q as Queue
    participant W1 as Worker 1
    participant W2 as Worker 2
    Q->>W1: E1
    Q->>W2: E2
    W2-->>Q: E2 completes first
    W1-->>Q: E1 completes later
~~~

A queue may hand out E1 before E2, yet if two workers process concurrently, E2 can still finish before E1. If downstream only observes outputs after completion, it sees the reversed order.

If completion order must be preserved, FIFO at the input is not enough. You may need a single sequential worker, sequence numbers with a reorder buffer, a commit coordinator waiting for prior sequences, or an ordered commit log.

A system can permit parallel processing while only publishing results in sequence order; or it can enforce sequential execution and commits. Determine what order business logic actually requires.

## 4. Event Time Does Not Automatically Produce Correct Processing Order

Timestamps in events typically mark when an incident occurred, not necessarily the order events are received or committed.

For example, E1 has event time 10:00:01 but hits network delay; E2 has event time 10:00:02 and arrives first. Workers receive E2 before E1. If the pipeline processes immediately in arrival order, E2 gets applied first. If business logic requires event-time ordering, the system must buffer and sort within a scope/window, wait for watermarks, or apply a late-event policy.

Timestamps also have limitations:
- Clocks across machines can drift.
- Two events can share the same timestamp.
- Source timestamps may be recorded before an event actually commits.
- Sources can retry an old event after a newer event.
- System clocks can jump or be adjusted.

A standalone timestamp is not sufficient proof to establish causal order or global commit order.

## 5. Causality and Partial Order

In distributed systems, not every pair of events has a before/after relationship. If E2 was produced because of E1, we say E1 causally precedes E2 (happens-before).

Common rules:
- Two operations on the same thread have program order.
- Sending a message happens-before receiving that message.
- The happens-before relation is transitive.
- Two independent events may be causally incomparable.

~~~mermaid
flowchart LR
    A["E1: order created"] --> B["E2: order confirmed"]
    A --> C["E3: email sent"]
    B --> D["E4: inventory shipped"]
    C -.->|"No mandatory relation"| D
~~~

Both E2 and E3 depend on E1, yet they can be independent of each other. E4 depends on E2. The system can run E2 and E3 in parallel, provided E1 runs before both and E4 runs only after E2.

This is a **partial order**: only certain pairs of events are constrained. A **total order** places every pair of events into a single order, even if they are causally independent. Adding total order can simplify consumers, at the expense of unnecessary coordination.

## 6. Local Order: FIFO and Single-Thread Execution

A straightforward way to preserve order within a scope is pushing events into a FIFO queue with a single sequential consumer.

~~~mermaid
flowchart LR
    P["Producer"] --> Q["FIFO queue"]
    Q --> W["Single worker"]
    W --> O["Ordered output"]
~~~

Advantages:
- Easy to understand and test.
- Processing order matches queue delivery order.
- No locks needed around state if only that worker owns it.
- Fits state machines or a small partition.

Limitations:
- Queue throughput is capped by one sequential consumer.
- One slow event blocks subsequent events (head-of-line blocking).
- Multiple independent queues share no common order.
- With concurrent producers, enqueue order across producers must be established at the synchronization point; it cannot be inferred from call timestamps across threads.

FIFO only has meaning when the order-recording point is clearly defined. A queue guarantees the order of successful enqueues; it cannot know which of two producers "truly sent first" without a shared sequence or coordinator.

## 7. Per-Key Order: Parallel Across Keys, Sequential Within a Key

In many dataflows, keys are accounts, orders, devices, users, or SKUs. We route events by key so every event for the same key reaches the same owner.

~~~mermaid
flowchart TD
    I["Events"] --> K["Extract key"]
    K --> H["Partition / route"]
    H --> P0["Partition 0<br/>Keys A, C"]
    H --> P1["Partition 1<br/>Keys B, D"]
    P0 --> W0["Sequential worker"]
    P1 --> W1["Sequential worker"]
~~~

If all events for key A enter the same partition and that partition processes sequentially, A's order is preserved. Key B can run in another partition concurrently.

Example:
- AC-7: E1, E2, E3.
- AC-8: F1, F2.

The system must keep E1 → E2 → E3 and F1 → F2. It does not necessarily need to decide whether E1 happened before F1 if the two accounts are independent.

### 7.1. Choosing the Partition Key

The key must represent the state scope or invariant needing protection:

| Data | Commonly Used Key |
|---|---|
| Balance | `accountId` |
| Order status | `orderId` |
| Inventory | `(warehouseId, sku)` |
| Session | `sessionId`/`userId` depending on model |
| IoT device | `deviceId` |
| Tenant counter | `tenantId` |

Choosing too broad a key reduces parallelism. Using a constant key for all transactions serializes the entire system. Choosing too narrow a key can split an invariant across multiple owners and fail to protect it.

### 7.2. Hash Partitioning and Order

A routing rule:

~~~text
partition = hash(key) mod partitionCount
~~~

All events with the same key must use identical canonicalization, hashing, and partition mapping rules. If one producer version normalizes keys differently from another, the same entity can land on two partitions.

Changing partition counts can also shift a key to a new owner. A rebalance/handoff procedure is then needed so two owners never update state simultaneously and new events do not overtake older ones.

## 8. Per-Key Order Needs Sequences with Multiple Producers

Routing the same key to one partition may still be insufficient if multiple producers send events concurrently or retry over multiple paths.

A contract can attach monotonically increasing sequences per key:

~~~text
(accountId=AC-7, sequence=41, event=Debit)
(accountId=AC-7, sequence=42, event=Credit)
(accountId=AC-7, sequence=43, event=Freeze)
~~~

The consumer tracks `nextExpectedSequence`:
- Sequence equals expected: process and increment expected.
- Sequence less than expected: duplicate or replay; deduplicate per contract.
- Sequence greater than expected: gap detected; buffer or request replay of missing sequences.

Sequences must be issued by a single authority for the key scope or an equivalent coordination mechanism. If two producers increment local counters independently, both could emit sequence 42.

Define whether the sequence represents producer creation order, server acceptance order, log commit order, or coordinator business order. These are distinct milestones; pick one as the contract.

## 9. Reorder Buffers and Handling Sequence Gaps

If messages arrive out of order, the consumer can temporarily hold messages whose sequence exceeds the expected sequence.

For example, expected = 10:
- Receive 11: buffer, do not apply yet.
- Receive 10: process 10, then drain and process 11.
- Receive 12: process immediately if expected is now 12.

~~~mermaid
flowchart TD
    M["Receive message(seq)"] --> C{"seq == expected?"}
    C -->|Yes| A["Apply message"]
    A --> I["expected = expected + 1"]
    I --> B["Drain buffered next sequence"]
    C -->|seq > expected| Q["Buffer / request missing"]
    C -->|seq < expected| D["Duplicate / stale"]
~~~

Reorder buffers need bounds:
- Max message count and max bytes.
- Max gap size or wait time.
- Timeout for missing sequences.
- Policy when a gap cannot be filled.
- How to recover from a durable log or source.

Do not buffer indefinitely waiting for a lost sequence. If a gap persists, the system needs retries, replays, partition error reporting, or transition to a reconciliation state.

## 10. Ordering in Brokers and Partitioned Logs

Many brokers distribute messages across partitions. Order is typically guaranteed within a single partition per broker rules, while separate partitions process independently.

When producers send with the same key, partitioners typically map them to the same partition. Consumer groups assign each partition to one consumer at a time in standard models; however, an application can still break ordering if it dispatches messages from a partition to multiple async workers and commits offsets improperly.

Check:
- Do producer retries preserve idempotence and ordering under broker configuration?
- Are keys partitioned stably?
- Can multiple in-flight requests reorder transmissions?
- Does the consumer process sequentially per partition?
- Are offsets committed after processing finishes or immediately upon receipt?
- Do rebalances drain/commit state before transferring ownership?

**Offsets across two partitions do not form a global sequence.** Offset 100 in partition 0 and offset 100 in partition 1 do not indicate which event occurred earlier system-wide.

## 11. Global Order: When Is It Truly Needed?

Global order means every event within a scope has a single unique total order. For example, a single ledger might need commit order to form an auditable sequence of transactions. However, many business workflows only need per-account or per-order ordering.

A global order usually requires:
- A sequencer receiving all events and issuing global sequence numbers.
- A single leader writing to a single ordered log.
- A replicated log using consensus to agree on commit order.
- A transaction coordinator serializing conflicting transactions.
- A central service acting as the authority on business order.

~~~mermaid
flowchart LR
    A["Producer A"] --> S["Global sequencer"]
    B["Producer B"] --> S
    C["Producer C"] --> S
    S --> L["Ordered log<br/>seq 1, 2, 3..."]
    L --> W["Consumers"]
~~~

Advantages:
- A single total order for replay and auditing.
- Consumers do not have to reconcile order across multiple partitions.
- Easy to determine a single commit order within the managed scope.

Trade-offs:
- The sequencer or log can become a bottleneck.
- Every event must coordinate through the same ordering point.
- Replication/consensus adds network round trips.
- When a leader fails, leader election and fencing of the old leader are required.
- Network partitions/failures can affect availability depending on the consistency model.

Global order does not automatically make all side effects exactly-once. Transactions, idempotency, offset/commit protocols, and retry handling are still required.

## 12. Total Order Differs from Causal Order and Linearizability

These three concepts are related but not synonymous:

- **Causal order:** preserves cause-and-effect relationships; independent events may have no mandatory relative order.
- **Total order:** all events in scope are arranged into a single sequence, including independent events.
- **Linearizability:** each operation appears to take effect at a single point in time between invocation and response, respecting real-time order of non-overlapping operations.

An ordered log provides total order for records committed into the log. That does not automatically make an external state read/write API linearizable. Execution and result publication must follow the same ordering/transaction semantics.

If the requirement is merely that causally related operations are never inverted, causal ordering can suffice with less coordination than global total order.

## 13. Lamport Clocks and Vector Clocks

### 13.1. Lamport Clocks

A Lamport logical clock attaches a counter to events. When a process creates an internal event, it increments its counter. When sending a message, it includes its timestamp. When receiving a message with timestamp T, the process updates:

~~~text
L = max(localClock, receivedTimestamp) + 1
~~~

If A happens-before B, then L(A) < L(B). However, the converse is false: L(A) < L(B) does not prove A caused B.

If a deterministic total order is needed from Lamport timestamps, process IDs can be appended as tie-breakers. That order is a deterministic total extension, though it does not replace consensus or confirm business commit order.

### 13.2. Vector Clocks

A vector clock stores one counter per participating process/actor. Comparing two vectors reveals:
- A precedes B if every component of A is less than or equal to B and at least one component is strictly smaller.
- B precedes A by the symmetric rule.
- Two vectors are incomparable: events are concurrent given observed causal information.

Vector clocks are useful for detecting concurrent updates and conflicts. However, vector size grows with actor count, membership changes complicate handling, and they do not automatically establish a single global order.

| Mechanism | What It Represents | Automatically Creates Global Total Order? |
|---|---|---|
| Wall-clock timestamp | Time according to a physical clock | No |
| Lamport clock | An order consistent with happens-before | No; requires tie-breaking and still does not decide commits |
| Vector clock | Causality and concurrency | No |
| Partition offset | Order within a single partition | No |
| Consensus-backed ordered log | Commit order within log scope | Yes, within log scope |

## 14. Ordering and Throughput: Serializing at the Right Scope

A sequential processing node has a maximum throughput bounded by average per-event processing time. If a worker takes 2 ms/event, a simple theoretical ceiling is roughly 500 events/second before overhead.

If there are 100 independent keys and each key runs sequentially on its own owner, the system scales across keys in parallel. Still, a single hot key receiving 20,000 events/second can bottleneck even when the cluster has spare CPU.

Strategies:
- Partition by key to preserve order and scale across keys.
- Separate stateless steps before/after stateful sections.
- Batch same-key events when semantics permit.
- Use internal sharding for associative operations via associative aggregation.
- Reduce fan-out and avoid global locks.
- Require global ordering only at commit boundaries that truly need it.

Do not split a hot key across partitions if an invariant demands a single order for that key, unless the business model can change or two-stage aggregation with explicit semantics is used.

## 15. Fan-In: How to Merge Multiple Ordered Branches?

A downstream node may receive events from multiple upstream partitions. Each partition has its own order, so upon merging, the system must decide how to interleave events.

Options:
- **Arrival order:** process in the order messages reach the merge node; simple, yet depends on networking/scheduling.
- **Timestamp order:** sort by event time; must handle clock skew, duplicate timestamps, and late data.
- **Per-key sequence:** preserve per-key order after merging; requires a sequence authority and reorder buffer.
- **Global sequence:** merge by a shared sequencer/log.
- **Causal merge:** enforce only causality, allowing concurrent events in any valid order.

If downstream only computes sums with commutative and associative addition, interleaving order may not affect the final result. If downstream is a state machine, checks preconditions, or emits side effects, ordering can alter outcomes.

When timestamp tie-breaking is needed, pick a deterministic rule like `(eventTime, sourceId, sourceSequence)`. This produces a deterministic order for replays; it does not prove that order reflects real-world occurrence order.

## 16. Retries, Duplicates, and Idempotency Under Ordering Requirements

Ordering does not eliminate duplicates. An event may be processed while its ACK is lost; the producer or broker resends it.

A per-key consumer can maintain:
- `lastAppliedSequence`.
- Processed event IDs within a retry horizon.
- Committed state version.
- Confirmed offset/sequence.

Upon receiving an event:
- Sequence less than or equal to last applied may be duplicate/stale; verify event ID and contract.
- Exact next sequence can be applied.
- Sequence higher than expected indicates a gap.
- Same sequence with a different payload is a conflict that must raise an error rather than being silently ignored.

Idempotency should be protected in the same transaction as the state update or via an equivalent commit mechanism. Storing a dedup marker separately from updating business state can still leave inconsistencies if a crash occurs in between.

## 17. Rebalancing, Failover, and Owner Fencing

Per-key ordering typically assumes only one owner writes a key's state at a time. When a worker dies or partitions move, both old and new owners might briefly be active at once.

A fencing mechanism can attach an epoch/generation to ownership:
- Each time a partition is granted to a new owner, the epoch increments.
- Writes must carry the current epoch.
- Storage or the coordinator rejects writes from older epochs.
- The new owner restores state and input progress before resuming.

Without fencing, an old owner partitioned from the coordinator could keep writing to storage while the new owner also writes, causing split-brain and breaking order.

Handoff procedures must specify:
1. Point to stop accepting new input.
2. Draining or checkpointing in-flight events.
3. Committing offsets/state consistently.
4. Incrementing ownership epoch.
5. Restoring on the new owner.
6. Resuming event processing.
7. Rejecting writes from the old owner.

## 18. Java 17 Example: Preserving Per-Key Order While Running Partitions in Parallel

The example below routes events by key into one of two single-thread executors. Events for the same key always route to the same partition and execute sequentially. The two partitions can run in parallel.

~~~java
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

public class PerKeyOrderingDemo {
    record Event(String key, int sequence, String action) {}

    public static void main(String[] args) throws InterruptedException {
        int partitionCount = 2;
        ExecutorService[] partitions = new ExecutorService[partitionCount];

        for (int i = 0; i < partitionCount; i++) {
            partitions[i] = Executors.newSingleThreadExecutor();
        }

        Event[] events = {
                new Event("A", 1, "create"),
                new Event("B", 1, "create"),
                new Event("A", 2, "update"),
                new Event("B", 2, "update"),
                new Event("A", 3, "close")
        };

        CountDownLatch completed = new CountDownLatch(events.length);

        try {
            for (Event event : events) {
                int partition = Math.floorMod(
                        event.key().hashCode(), partitionCount);

                partitions[partition].submit(() -> {
                    try {
                        System.out.printf(
                                "key=%s seq=%d action=%s thread=%s%n",
                                event.key(),
                                event.sequence(),
                                event.action(),
                                Thread.currentThread().getName()
                        );
                    } finally {
                        completed.countDown();
                    }
                });
            }

            completed.await();
        } finally {
            for (ExecutorService partition : partitions) {
                partition.shutdown();
            }
        }
    }
}
~~~

Save as **PerKeyOrderingDemo.java**, compile with **javac PerKeyOrderingDemo.java**, and run **java PerKeyOrderingDemo** (Java 17 or higher). Log lines between keys A and B can interleave differently, but within each key, sequences execute in submission order: A runs 1 → 2 → 3; B runs 1 → 2.

**What the example guarantees:**
- Each key always routes via the same partition function.
- A single-thread executor processes tasks submitted to a partition sequentially.
- Keys in two different partitions can run concurrently.
- One partition may hold multiple keys; those keys are also serialized with respect to one another.

**Important limitations:**
- The guaranteed order is submission order into the executor from this single producer loop. If multiple producers submit concurrently, order across them must be established by sequences or a coordinator.
- This is a single JVM, not a distributed ordering mechanism.
- The example does not handle duplicates, sequence gaps, persistence, rebalancing, or fencing.
- Changing partition counts can remap keys; real systems need safe state and ownership handoff.

## 19. Testing Ordering

Tests should verify the guarantee scope, not just check a final output.

Scenarios to test:
1. **Local FIFO:** one producer sends E1, E2, E3; verify consumer processes in queue order.
2. **Concurrent producers:** multiple producers send for the same key; verify the sequence authority decides order.
3. **Per-key isolation:** key A preserves order regardless of key B running slow or fast.
4. **Completion reordering:** task E2 finishes before E1; verify publishing/committing still follows the contract if required.
5. **Sequence gap:** receiving 12 before 11; buffering and timeouts behave correctly.
6. **Duplicates:** resending an already-committed sequence; state is not applied twice.
7. **Conflicting duplicates:** same sequence with different payload must be detected.
8. **Partition rebalance:** moving a key to a new owner without two simultaneous valid writers.
9. **Stale owner:** writes carrying an old epoch are fenced.
10. **Cross-partition merge:** verify arrival, timestamp, causal, or global ordering rules.
11. **Clock skew/late events:** timestamps are never treated as absolute causal order.
12. **Recovery:** restarting from offsets/checkpoints drops no events and reorders none.

## 20. Common Design Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Assuming FIFO in one queue is global order | Other queues/partitions still run independently | Explicitly specify ordering scope |
| Assuming arrival order equals completion order | Parallel workers complete out of order | Reorder buffer or ordered commits |
| Using timestamps as the sole sequence | Clock skew and equal timestamps cause inversions/conflicts | Authority-issued sequences/offsets |
| Unstable key partitioning | Same entity goes to multiple owners | Canonical keys and consistent partitioners |
| Multiple producers minting sequences independently | Sequence collisions or conflicts | Per-key sequence authority |
| Dispatching one partition to multiple workers uncontrolled | Outputs for the same key complete out of order | Serial executor or ordered commits |
| Committing offsets before finishing processing | Crashes can drop events | Commit according to processed progress |
| Unbounded sequence-gap buffers | Unbounded memory growth | Limit bytes/count and enforce timeouts |
| Rebalancing without draining/fencing old owners | Two workers write the same state | Epochs/fencing and handoff |
| Enforcing global order for all data | Bottlenecks and needless coordination | Serialize only the invariant scope |
| Treating Lamport/vector clocks as consensus | Confuses causality with commit order | Use logs/consensus when total commit order is needed |
| Non-idempotent retries | Events are ordered yet side effects repeat | Event IDs, deduplication, and transactions |

## 21. Workflow for Choosing Ordering Guarantees

Before deploying a distributed pipeline, answer:

1. **Which invariant needs protection?** Account, order, SKU, tenant, or entire system?
2. **Which order must be preserved?** Arrival, start, completion, commit, event time, or causal order?
3. **What is the smallest scope that is still correct?** A queue, key, partition, tenant, or global log?
4. **Who issues sequences?** Producer, partition leader, broker, or coordinator?
5. **Is the partition key stable?** What are canonicalization, hashing, and partition mapping?
6. **What if multiple producers write the same key?** What are the sequence authority and conflict resolution?
7. **How are gaps and duplicates handled?** Buffering, replay, timeouts, and idempotency?
8. **What rule governs fan-in merges?** Arrival, timestamp, causal, or global sequence?
9. **Do failover/rebalance include fencing?** Can an old owner still write?
10. **Is global total order truly necessary?** Does sequencer/consensus cost fit the SLA?
11. **How are state and offsets committed?** Does recovery preserve order without out-of-contract duplicates?
12. **Which metrics prove ordering?** Sequence gaps, reorder depth, stale owner writes, duplicates, and commit lag.

A solid design enforces order strictly where invariants exist while allowing independent parts to run in parallel.

## 22. Practice Exercise

A transaction processing system has two accounts `AC-1` and `AC-2`. Events come from three producers and enter two broker partitions. Business requirements:

- Events for the same account must be applied in sequence order.
- The two accounts can be processed in parallel.
- A dashboard only needs the latest balance.
- An audit ledger needs a single unique commit order across all transactions.
- Producers can retry when an ACK is lost.

**Questions:**

1. Which key should be used to partition to preserve per-account order?
2. Why do offsets of the two partitions not create a global order?
3. Which mechanism detects events for the same account arriving out of order?
4. If sequence 12 arrives before 11, what should the consumer do?
5. Does the dashboard strictly need global order?
6. If the ledger mandates a single unique commit order, what mechanism must be added?
7. Why is a Lamport clock paired with producer ID insufficient to guarantee global commit order?
8. If a partition changes owners, how do you protect against the old owner continuing to write?
9. How should producer retries of an already-committed sequence be handled?

**Suggested Answers:**

1. Use `accountId` as the partition key so events for the same account reach the same partition/owner.
2. Offsets are only ordered within each individual partition; there is no total ordering across offsets in different partitions.
3. Attach monotonically increasing sequences per `accountId` and store next expected / last applied at the consumer.
4. Buffer sequence 12 within bounds; wait for 11, request replay, or raise an error upon gap timeout.
5. No. The dashboard can materialize the latest balance per account; two independent accounts do not need a global interleaved order if the contract allows.
6. Use a global sequencer or a replicated ordered log/consensus-backed commit order for the ledger scope.
7. Lamport clocks express happens-before; tie-breaking yields a deterministic order but does not coordinate commits, handle leader failures, or guarantee linearizability.
8. Use ownership epochs/fencing tokens, draining/checkpointing, and reject writes from old owners.
9. Deduplicate by event ID/sequence and ensure state updates along with dedup markers are committed consistently.

### Takeaways

**Local order, per-key order, and global order are three distinct guarantee scopes.** FIFO only preserves order within a queue/worker; key partitioning preserves order per entity while letting other keys run in parallel; global order requires a coordinated sequencer or ordered log. Timestamps do not replace sequences or causality. Choose the smallest scope satisfying invariants, then add sequences, reorder buffers, idempotency, fencing, and recovery to maintain order across retries and failovers.
