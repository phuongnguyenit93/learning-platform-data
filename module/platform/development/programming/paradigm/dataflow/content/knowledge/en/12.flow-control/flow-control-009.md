# Queue Cycles and Deadlock Risks from Bounded Capacity

## Learning objectives

After this lesson, you will be able to:

- Explain why a **bounded queue** can create a reverse dependency from producer to consumer when full.
- Model **wait-for cycles** across actors, channels, and held resources.
- Distinguish deadlock due to missing input tokens from deadlock due to full output buffer space.
- Analyze the role of **initial tokens**, read/write ordering, atomic firing, and channel capacity in cyclic dataflow networks.
- Compute peak token counts along a firing schedule and choose sufficient capacity for that schedule to progress.
- Design backpressure, output-space reservation, static schedules, timeouts, cancellation, and recovery policies appropriately.
- Understand why increasing queue capacity only absorbs bursts for a finite period and cannot solve sustained rate mismatches.
- Implement Java examples with `ArrayBlockingQueue`, spot deadlock hazards, and test writes with timeouts.

In **Dataflow Programming**, producers emit tokens and consumers take tokens to process. When channels are unbounded queues, theoretical writes can proceed without waiting for space. Real systems, however, use **bounded buffers** to control memory. When a queue is full, the producer must wait for the consumer to drain items. If the consumer is also waiting on another producer, dependencies can form a cycle and stall the entire network.

This is a key source of deadlock in pipelines with feedback loops, multiple channels, or actors holding tokens/resources while waiting to write. Avoiding it requires looking simultaneously at **input tokens, output space, operation ordering, and capacity across the entire cycle**.

## 1. From infinite queues to bounded buffers

A FIFO channel can be modeled by the count of waiting tokens:

```mermaid
flowchart LR
    P["Producer"] --> Q["FIFO buffer"]
    Q --> C["Consumer"]
    P -.->|"write token"| Q
    C -.->|"read token"| Q
```

With a queue of capacity `K`, current token count `n` must satisfy:

\[
0 \le n \le K
\]

Two fundamental conditions:

- **Read:** succeeds only when `n > 0`; reading one token decrements `n` by 1.
- **Write:** succeeds only when `n < K`; writing one token increments `n` by 1.

When the queue is empty, the consumer may block waiting for data. When the queue is full, the producer may block waiting for space. With bounded buffers, **both reads and writes can block**.

### 1.1. Two different kinds of waiting

| State | What is the task waiting for? | Who can unblock it? |
| --- | --- | --- |
| Blocked on read | Not enough input tokens | The channel's producer must write more tokens |
| Blocked on write | No free space in output channel | The channel's consumer must read tokens |
| Waiting for resource | Cannot acquire lock, permit, or connection | Task holding the resource must release it or scheduler grants a slot |
| Waiting for dependency | Upstream task result not ready | Dependent task must finish |

When debugging, explicitly log whether a task is waiting on **read**, **write**, or a **resource**. A vague message like "queue wait" does not reveal dependency direction.

### 1.2. Why does a full queue create a reverse dependency?

In a data graph, we normally see the edge `Producer → Consumer`: data flows from producer to consumer. Yet when the queue is full, the producer can proceed only if the consumer reads data. Thus a reverse control dependency appears:

```mermaid
flowchart LR
    P["Producer"] -->|"data"| Q["Full queue"]
    Q -->|"data"| C["Consumer"]
    C -.->|"must read to free space"| P
```

This reverse dependency underpins **backpressure**. Backpressure can work cleanly and stabilize a network; it becomes problematic when actors block in a cycle where no remaining actor can free a buffer.

## 2. Wait-for cycles and wait-for graphs

A dataflow network has a cycle when channels and actors form a loop. A data cycle does not automatically mean deadlock: with initial tokens and proper consumption/production, data can circulate continuously.

Deadlock occurs when the current state creates a wait-for cycle in which no operation can complete to break the cycle.

### 2.1. Example: two actors and two full queues

Consider two channels:

- `A_to_B`: from actor A to B, capacity 1.
- `B_to_A`: from actor B to A, capacity 1.

Suppose each channel already holds one token. Both actors execute in this order:

```text
A: write new token to A_to_B, then read B_to_A
B: write new token to B_to_A, then read A_to_B
```

Because both queues are full:

- A blocks writing to `A_to_B`; A never reaches its read of `B_to_A`.
- B blocks writing to `B_to_A`; B never reaches its read of `A_to_B`.
- Only B can read `A_to_B`, yet B is waiting on A.
- Only A can read `B_to_A`, yet A is waiting on B.

```mermaid
flowchart LR
    A["Actor A\nblocked writing A_to_B"] -->|"needs B to read"| BQ["A_to_B full"]
    B["Actor B\nblocked writing B_to_A"] -->|"needs A to read"| AQ["B_to_A full"]
    BQ --> B
    AQ --> A
```

This forms a wait-for cycle:

\[
A \rightarrow B \rightarrow A
\]

Neither actor can proceed to read its queue and free space. This is a deadlock caused by **full buffers combined with write-before-read ordering**.

### 2.2. General wait-for graph

A wait-for graph shows which task is waiting on which task or resource:

- Nodes are actors/tasks or resources.
- Edge `T1 → T2` means T1 needs T2 to perform an action or release a resource to proceed.
- A wait-for cycle indicates deadlock if every edge in the cycle is a necessary condition and no mechanism breaks the wait.

Three-actor example:

```mermaid
flowchart LR
    A["A waits on channel X"] --> B["B must read X"]
    B --> C["C must free Y"]
    C --> A["A must read Y"]
```

In practice, distinguish a **true wait-for cycle** from a cycle in the data graph. A data loop can progress via initial tokens; a wait-for cycle means subsequent operations are currently blocked on each other.

## 3. Distinguishing missing-token deadlock from full-buffer deadlock

Both states prevent actors from running, yet their causes and fixes differ.

| Situation | Blocking condition | Common ways to break the wait |
| --- | --- | --- |
| Missing input tokens | Actor needs `c` tokens but queue holds fewer than `c` | Producer emits tokens, initialize delay tokens, fix logic, or detect EOS |
| Full output buffer | Actor needs to write `p` tokens but queue lacks space | Consumer drains tokens, increase capacity, change schedule, or reserve space |
| Holding tokens while waiting to write | Actor consumed partial input then blocked on write | Adjust firing/atomicity, pre-reserve space, or design safe rollback |
| Waiting on external resource | Actor holds queue/tokens while waiting for lock, permit, or connection | Enforce acquire order, shorten hold time, split stages |

### 3.1. Missing input tokens

In a feedback loop, A waits for a token from B and B waits for a token from A. If both channels start empty and both actors read before writing, neither can start. **Initial tokens** may be needed to prime the loop.

```mermaid
flowchart LR
    A["A: read B_to_A"] --> B["B: read A_to_B"]
    B --> A
    NOTE["Both channels empty"] -.-> A
```

### 3.2. Full output buffer

Conversely, when channels are already full, an actor cannot write even if inputs are ready. Adding initial tokens can worsen the situation if those tokens occupy buffer slots and actors must write before reading. Never apply a blanket rule like "add tokens to break every deadlock." Determine whether the actor is blocked on reading or writing.

### 3.3. Deadlock is not normal backpressure

Normal backpressure slows the producer when the consumer falls behind, yet the consumer continues reading when scheduled. Deadlock occurs when every operation capable of freeing resources is blocked by another operation in the same cycle.

A full queue alone does not prove deadlock. If the consumer is still running and draining tokens, the producer is merely being throttled temporarily. Check **progress across the whole network**, not just a single queue snapshot.

## 4. Read/write ordering and atomic firing

Operation ordering within an actor affects liveness under bounded buffers.

### 4.1. Write first, then read

```text
produce output token(s)
consume input token(s)
```

If an output channel is full, the actor blocks before reading its input. If the input holds tokens needed by another actor to progress, writing first can induce a wait cycle.

### 4.2. Read first, then write

```text
consume input token(s)
produce output token(s)
```

This frees input channels early, letting upstream proceed. However, if the actor takes tokens from input and then blocks writing output, it holds data in internal state. If it cannot roll back or checkpoint state safely, retries/cancellations can lose or duplicate tokens.

### 4.3. Atomic firing and reservation

A runtime model can treat firing as atomic: starting only when sufficient input tokens exist and space for all outputs is guaranteed. The scheduler checks:

\[
InputTokens_e \ge c_e \quad \text{for every input } e
\]

and

\[
FreeSlots_e \ge p_e \quad \text{for every output } e
\]

before dispatching a firing. With multiple output channels, reservation must be consistent; never hold space on one channel indefinitely while waiting on another.

Atomic reservation avoids half-completed firings, but requires scheduler or channel support for reservations. Nor does it guarantee deadlock freedom if the graph has cycles whose initial marking permits no firing.

### 4.4. "Read first" is not always a fix

Reading first relieves input queues, yet increases internal state and risks breaking rollback. If an actor reads a token and waits indefinitely on output, the token has left the queue without producing downstream results. Design a **transaction boundary** for firing: when inputs are marked consumed, when outputs commit, and what happens if the task fails mid-way.

## 5. Queue capacity and schedule analysis

Given a known firing schedule, you can compute token counts on each channel after every step. Capacity must be large enough to hold the peak token count along that schedule.

Let:

- `M_e(0)`: initial token count on channel `e`.
- `p_e`: tokens produced per producer firing.
- `c_e`: tokens consumed per consumer firing.
- `M_e(k)`: token count after firing step `k`.

If step `k` is a producer firing:

\[
M_e(k+1)=M_e(k)+p_e
\]

If step `k` is a consumer firing:

\[
M_e(k+1)=M_e(k)-c_e
\]

Minimum capacity to execute the schedule:

\[
K_e \ge \max_k M_e(k)
\]

This condition is **schedule-specific**. Another schedule can yield a different peak even though total tokens produced/consumed per cycle match.

### 5.1. Example: one producer and one consumer

Actor A produces 2 tokens per firing; B consumes 3 tokens per firing. The minimal repetition vector is:

\[
q_A=3,\quad q_B=2
\]

Starting from initial marking 0, the schedule:

```text
A, A, B, A, B
```

yields this progression:

| Step | Firing | Tokens after step |
| ---: | --- | ---: |
| 0 | Initial | 0 |
| 1 | A: +2 | 2 |
| 2 | A: +2 | 4 |
| 3 | B: -3 | 1 |
| 4 | A: +2 | 3 |
| 5 | B: -3 | 0 |

Peak buffer occupancy is 4 tokens. If capacity were only 3, this schedule could not execute atomically because the second A firing needs to write 2 tokens while only 1 slot remains. Could we change the schedule? From marking 0, B lacks 3 tokens after the first A, so A must fire a second time; with production of 2 tokens and capacity 3, the actor may block unless firing can split or the consumer reads partially. With atomic firing requiring 2 free slots before A fires, capacity 3 fails on the second A firing when marking is 2 (only 1 free slot, not 2). Thus the schedule requires capacity 4 for A to complete its second firing before B runs.

### 5.2. Capacity depends on write atomicity

If the producer writes tokens one by one, with capacity 3 and 2 tokens present, it could write one token, wait for the consumer to read one, and then write the second. However, actor firing then interleaves with the consumer and ceases to be atomic at the channel level.

If the runtime requires **a firing to reserve all 2 output slots before starting**, capacity 4 is required for the schedule above. When sizing buffers, state explicitly whether actors emit token by token or reserve space for an entire firing's output batch.

### 5.3. Buffer sizing is not just token counts

If token sizes vary, token-count capacity does not bound memory. A queue of capacity 1,000 tokens where each token ranges from 1 KiB to 20 MiB has wildly different memory footprints. You may need to bound simultaneously:

- Token count.
- Total retained bytes.
- In-flight requests/records.
- Maximum token age.
- Borrowed native/GPU buffers.

## 6. Java example: bounded queues and a wait-for cycle

The following example simulates two actors that write before reading. Each channel has capacity 1 and starts full. Timed `offer` calls show that neither actor can write; an implementation using untimed `put()` would leave both threads waiting forever without external intervention.

```java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.BlockingQueue;
import java.util.concurrent.TimeUnit;

public class BoundedCycleDemo {
    public static void main(String[] args) throws InterruptedException {
        BlockingQueue<Integer> aToB = new ArrayBlockingQueue<>(1);
        BlockingQueue<Integer> bToA = new ArrayBlockingQueue<>(1);

        // Initial marking: both channels are full.
        aToB.put(100);
        bToA.put(200);

        Thread actorA = new Thread(() -> {
            try {
                boolean written = bToA.offer(201, 200, TimeUnit.MILLISECONDS);
                System.out.println("A write to B->A channel: " + written);
                if (written) {
                    int input = aToB.take();
                    System.out.println("A consumed " + input);
                }
            } catch (InterruptedException e) {
                Thread.currentThread().interrupt();
            }
        });

        Thread actorB = new Thread(() -> {
            try {
                boolean written = aToB.offer(101, 200, TimeUnit.MILLISECONDS);
                System.out.println("B write to A->B channel: " + written);
                if (written) {
                    int input = bToA.take();
                    System.out.println("B consumed " + input);
                }
            } catch (InterruptedException e) {
                Thread.currentThread().interrupt();
            }
        });

        actorA.start();
        actorB.start();
        actorA.join();
        actorB.join();

        System.out.println("aToB size=" + aToB.size());
        System.out.println("bToA size=" + bToA.size());
    }
}
```

Run with JDK 17 or later:

```bash
javac BoundedCycleDemo.java
java BoundedCycleDemo
```

Both `offer` calls return `false` because the target queues are full. Log order may vary, yet both queues retain their initial tokens. The example uses timeouts so the program terminates and surfaces the block; replacing `offer(..., timeout, ...)` with `put(...)` causes both actors to wait forever in this scenario.

**Limitation:** this is a deliberate simulation of write-before-read ordering with full initial markings. It illustrates one specific wait cycle rather than proving all `ArrayBlockingQueue` networks deadlock. If actors read first, follow another schedule, or have a third consumer, the network can progress.

## 7. Preventing deadlocks from bounded buffers

No single technique fits every topology. You typically combine schedule analysis, capacity sizing, and acquire/consume rules.

### 7.1. Analyze schedules before choosing capacity

For SDF or fixed-rate graphs:

1. Compute the repetition vector.
2. Find an admissible schedule from the initial marking.
3. Simulate token counts after each firing.
4. Determine peak occupancy on each channel.
5. Verify every firing has sufficient input tokens and output capacity under the chosen atomicity.
6. Verify one full cycle returns the marking to the desired state.

With a static schedule, set capacities from analyzed peaks. With dynamic schedulers, ensure all reachable runtime schedules remain safe, or check output capacity before each firing.

### 7.2. Output-space reservation

Before an actor fires, the scheduler can reserve space for all outputs it will produce. Only when both input tokens and output slots are available is the firing dispatched.

Pros:

- Prevents actors from consuming inputs and stalling mid-way on output writes.
- Enforces atomic firing contracts.
- Makes readiness conditions explicit.

Trade-offs:

- Reservations hold slots idle while the actor has not finished, lowering utilization.
- Multiple actors reserving partial resources can cause hold-and-wait if reservations are non-atomic.
- Schedulers need production rates upfront; with dynamic rates, use upper bounds or expandable reservations.

### 7.3. Changing firing order

Running consumers earlier frees buffer space for producers. In the A-B example above, `A, A, B, A, B` lets consumer B drain tokens before A fires its final time, lowering peak occupancy compared to running all producer firings first.

However, a schedule can only select actors that already have enough input tokens. A consumer cannot run before its queue holds the tokens it needs. Firing order must be analyzed alongside production/consumption rates.

### 7.4. Initial tokens and delays

In feedback cycles, initial tokens kick-start actors waiting to read. Yet adding tokens also raises initial occupancy and shrinks free slots. Check both conditions:

- Are there enough initial tokens for at least one actor to fire?
- Is there enough output capacity for that actor to finish firing?

Initial tokens resolve certain missing-data deadlocks; they do not automatically solve full-buffer deadlocks.

### 7.5. Avoid holding inputs while waiting on outputs

An actor can:

- Reserve output space before consuming inputs.
- Consume inputs into bounded temporary state, then retry output writes while ensuring zero data loss.
- Use transactions or commit protocols so inputs are marked consumed only when outputs commit.
- Split actors into smaller stages so fewer tokens are held while waiting.

Each option has trade-offs: pre-reservation requires capacity management; temporary state requires memory bounds and recovery; transactions require commit/rollback guarantees; splitting adds queues and overhead.

## 8. Backpressure, overflow, and deadlock

Backpressure throttles producers when downstream lags. It prevents unbounded queue growth, yet must be distinguished from deadlock.

| Mechanism | When queue is full | Data impact | Hazards to evaluate |
| --- | --- | --- | --- |
| Blocking write | Producer waits for consumer to read | Preserves all data if wait succeeds | Blocking cycles can deadlock |
| Reject | Refuses new token | Caller must retry or handle error | Coordinated retries can cause thundering herds |
| Drop latest | Discards new token | Loses newest updates | Can drop mandatory events |
| Drop oldest | Evicts oldest token | Preserves fresher data | Can break ordering/history |
| Coalesce | Merges multiple tokens into a snapshot | Individual events are lost | Only suited for mergeable state |
| Durable spill | Writes backlog to log/disk | Retains data longer | Needs disk capacity, retention, and replay management |

### 8.1. Larger queues are not a long-term cure

If a producer emits `λ` tokens/second and a consumer processes `μ` tokens/second with `λ > μ`, backlog grows approximately as:

\[
Backlog(t)=Backlog(0)+(\lambda-\mu)t
\]

Suppose the producer emits 1,000 tokens/second and the consumer handles 700 tokens/second—a 300 tokens/second mismatch. A 6,000-slot buffer absorbs only about 20 seconds of imbalance when initially empty without other bursts. Afterward, the producer must still block, data must be persisted durably, consumer capacity must increase, or drop/merge policies must apply.

### 8.2. Backpressure in cycles

In an acyclic DAG, backpressure typically propagates backward from sink to source and slows the pipeline. In a cyclic graph with feedback, backpressure can wrap around to the very actor needing that channel to advance. Therefore, analyze **the whole cycle**, not just a single full queue in isolation.

## 9. Deadlock prevention, avoidance, and detection

Three families of techniques address deadlocks at different times:

| Family | Timing | Approach |
| --- | --- | --- |
| **Prevention** | Design time | Break a necessary condition of deadlock, such as enforcing acquire order or never holding inputs while waiting on outputs |
| **Avoidance** | Before granting firing/resources | Permit transitions only if the resulting state remains safe under a known model |
| **Detection and recovery** | Runtime | Detect wait-for cycles or lack of progress, then cancel/retry/roll back or reschedule |

### 9.1. Prevention

- Enforce a consistent resource-acquisition and channel-access order.
- Avoid hold-and-wait: never hold one resource while waiting on another when avoidable.
- Bound temporary state and tokens held by an actor.
- Design feedback cycles with valid initial markings and firing orders.
- Partition queues when isolation breaks circular dependencies.

### 9.2. Avoidance

If a scheduler knows resource demands and queue states, it can grant firings only when a completable sequence of steps still exists afterward—similar to safe-state checks in resource allocation. For small SDF graphs, marking simulation and output-capacity checks are practical. For large dynamic graphs, proving safe states can be costly or infeasible if rates are unknown upfront.

### 9.3. Detection and recovery

Detect lack of progress by monitoring:

- Which tasks are blocked on read, blocked on write, or blocked on resources.
- Which channels are full/empty and which actors are their producers/consumers.
- Whether the wait-for graph contains a cycle.
- Time since the last token was consumed/produced.
- Queue depths staying constant for long periods despite pending work.
- Tasks holding tokens or reservations unusually long.

Upon detection, the system can cancel a firing, release reservations, recover from a checkpoint, change schedules, or spill data to a durable queue. **Do not automatically drop tokens** without understanding business impact.

## 10. Timeouts and cancellation: escaping waits while preserving correctness

Timeouts keep threads from waiting forever, yet do not safely resolve every deadlock on their own. If an actor consumed input and then timed out writing output, you must know where that token lives and whether it can be retried.

A safe processing contract must specify:

1. Is input considered consumed upon reading from the queue or upon output commit?
2. If output fails, does the actor keep the input in temporary state or return it to the queue?
3. On retry, how are duplicate outputs prevented?
4. On cancellation, how are held reservations and resources released?
5. If the process crashes, do checkpoints hold enough information to recover firing state?

For side effects like database writes or payment calls, use transactions, idempotency keys, outboxes, or compensation. A timeout only reports that an operation did not finish within its deadline; it does not prove side effects did not occur.

## 11. Java: bounded queues, timeouts, and pressure handling

The following example shows a producer writing to a capacity-2 queue and a slow consumer reading from it. The producer uses timed `offer` to detect full queues within a deadline instead of waiting forever. In real pipelines, timeouts must trigger explicit policies such as retries with backoff, spilling to durable storage, or failing upstream.

```java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.BlockingQueue;
import java.util.concurrent.TimeUnit;

public class BoundedBackpressureDemo {
    private static final int STOP = -1;

    public static void main(String[] args) throws InterruptedException {
        BlockingQueue<Integer> queue = new ArrayBlockingQueue<>(2);

        Thread consumer = new Thread(() -> {
            try {
                while (true) {
                    int value = queue.take();
                    if (value == STOP) {
                        break;
                    }
                    System.out.println("Consumed " + value);
                    Thread.sleep(700);
                }
            } catch (InterruptedException e) {
                Thread.currentThread().interrupt();
            }
        });

        Thread producer = new Thread(() -> {
            try {
                for (int value = 1; value <= 8; value++) {
                    boolean accepted = queue.offer(
                        value, 500, TimeUnit.MILLISECONDS);
                    if (!accepted) {
                        System.out.println("Timed out; apply overload policy for " + value);
                        // Demo: stop emitting; real systems need explicit retry/spill/reject.
                        break;
                    }
                    System.out.println("Produced " + value
                        + ", queue size=" + queue.size());
                }

                // Put end signal into queue after consumer frees space.
                queue.put(STOP);
            } catch (InterruptedException e) {
                Thread.currentThread().interrupt();
            }
        });

        consumer.start();
        producer.start();
        producer.join();
        consumer.join();
    }
}
```

Run with JDK 17 or later:

```bash
javac BoundedBackpressureDemo.java
java BoundedBackpressureDemo
```

The consumer processes slower than the producer, so the queue quickly fills. `offer` waits up to 500 ms for space; on expiration, the program logs overload. This illustrates backpressure/timeout on a single queue, not a general deadlock-resolution algorithm.

**Note on the example:** the `STOP` sentinel is sent after the loop. If the producer is interrupted or the consumer dies abnormally, `queue.put(STOP)` could wait forever; production systems need dedicated shutdown/cancellation protocols ensuring producers never wait on dead consumers.

## 12. Observing and diagnosing queue cycles

To detect bounded-buffer deadlocks, monitor per channel and per actor:

| Metric / state | Question |
| --- | --- |
| `queue_capacity` | What is the configured capacity? |
| `queue_depth` | How many tokens are currently queued? |
| `queue_utilization` | Does buffer utilization frequently stay near 100%? |
| `blocked_write_total` | How often did actors wait for write space? |
| `blocked_read_total` | How often did actors wait for input tokens? |
| `blocked_duration` | How long has an actor waited and on what condition? |
| `last_progress_timestamp` | When was the last token consumed/produced? |
| `in_flight_tokens` | How many tokens sit in queues or actor state? |
| `reservation_count` | How many output slots are currently reserved? |
| `wait_for_cycle_detected` | Is there a wait cycle in the wait-for graph? |

A frequently full queue does not prove deadlock; it may simply reflect a slow downstream. Stronger warning signs are **multiple actors blocked simultaneously, zero queue movement, zero tokens consumed/produced, and a cycle in the wait-for graph**.

### 12.1. Investigation workflow

1. Identify which actors are blocked and whether the blocked operation is read, write, or resource acquisition.
2. Record input/output channels, token counts, and capacities.
3. Identify which actor could drain a full channel or produce tokens for an empty channel.
4. Build the wait-for graph from those relationships.
5. Check for cycles and inspect initial token state.
6. Compare firing order against production/consumption rates.
7. Check whether any actor holds tokens or output reservations while waiting on another channel.
8. Pick a fix and re-test under the same capacity, load, and schedule.

## 13. Safe bounded-buffer design workflow

1. **Map the topology:** mark DAGs, feedback cycles, producers/consumers, and shared channels.
2. **Record rates:** tokens per firing and initial tokens on every channel.
3. **Define atomicity:** do actors emit token by token or reserve full output space per firing?
4. **Compute the repetition vector** if rates are fixed and SDF applies.
5. **Find an admissible schedule:** verify sufficient input tokens and output space.
6. **Compute peak occupancy:** simulate markings for candidate schedules.
7. **Analyze wait-for cycles:** especially in feedback loops and multi-output actors.
8. **Set capacities and policies:** block, reject, durable spill, or drop/coalesce if business rules permit.
9. **Design recovery:** timeouts, cancellation, checkpoints, idempotency, and cleanup.
10. **Measure under load:** queue depth, blocked duration, throughput, latency, and stall duration.

Do not size capacity solely from average token counts. Account for bursts, consumer pause durations, payload sizes, and tokens held outside queues by actors.

## 14. Practice exercises

### Exercise 1: identifying a wait-for cycle

Two actors A and B connect via two capacity-1 queues. Both queues currently hold one token. A executes `write(A_to_B)` then `read(B_to_A)`; B executes `write(B_to_A)` then `read(A_to_B)`.

1. Which actors are blocked on which operations?
2. Why can neither actor drain a queue?
3. Write the wait-for cycle.

### Exercise 2: missing tokens or full buffer?

An actor needs 2 input tokens and wants to emit 1 output token. The input queue has 1 token; the output queue has 3 free slots.

1. Can the actor fire?
2. Is this blocked-on-read or blocked-on-write?
3. Would increasing output capacity help?

### Exercise 3: schedule-based capacity calculation

Actor A produces 2 tokens per firing; B consumes 3 tokens per firing. Initial marking is 0 and repetition vector is `(qA=3, qB=2)`.

1. For schedule `A, A, B, A, B`, compute token count after each step and peak occupancy.
2. If actor A must reserve all 2 output slots per firing, is capacity 3 sufficient for this schedule?
3. Why does the result differ when the producer writes token by token?

### Exercise 4: initial tokens in a feedback cycle

Both actors P and Q read input before writing output. Two channels form a loop and start empty.

1. Why can the network not start?
2. How can one initial token help?
3. Why should tokens not be added arbitrarily when channels are nearly full?

### Exercise 5: choosing an overload policy

A pipeline has two branches:

- A ledger branch must preserve every transaction.
- A dashboard branch only needs the latest state per account.

Choose a buffer-full policy for each branch and explain why a shared drop policy is unsuitable.

### Exercise 6: diagnosing deadlock

An operational log shows queues X and Y are both full, actor A is blocked writing X, actor B is blocked writing Y, and zero tokens have been consumed for 15 seconds.

1. What additional information is needed to construct the wait-for graph?
2. How do you distinguish deadlock from a temporarily slow consumer?
3. Name two preventive measures applicable at the scheduler or actor-design level.

### Reference answers

- **Exercise 1:** A is blocked writing A→B because the queue is full; B is blocked writing B→A. A needs B to read A→B, and B needs A to read B→A, forming cycle `A → B → A`. Neither reaches its read operation, so no space is freed.
- **Exercise 2:** Cannot fire because input has only 1 token when 2 are needed. This is blocked-on-read; output has free slots, so raising output capacity does not help.
- **Exercise 3:** Token counts are `0 → 2 → 4 → 1 → 3 → 0`; peak is 4. If A must reserve 2 slots, capacity 3 fails on the second A firing when the queue holds 2 tokens (only 1 free slot). Writing token by token with interleaved consumer reads can free space between writes, yet that is different execution semantics requiring non-atomic firing handling.
- **Exercise 4:** Both P and Q block reading empty channels, so neither emits the first token. One initial token allows one actor to start and trigger the other. Yet tokens occupy capacity; output space and initial value semantics must be checked.
- **Exercise 5:** Ledger should block/backpressure or spill to a durable log, never drop transactions. Dashboard can coalesce/latest-value per account or drop-oldest if each snapshot fully supersedes the previous one. Policies depend on branch semantics.
- **Exercise 6:** Identify the consumers of X/Y, their read/write state, tokens held in actor state, output capacities, held locks/resources, and whether actors are runnable. Deadlock exhibits a wait-for cycle with zero progress; a slow consumer still reads eventually and queue depths change. Preventive measures include output reservation / admissible static schedules, reordering reads/writes, or avoiding holding inputs while waiting on outputs.

## Summary

Bounded queues limit memory yet turn write operations into potential blocking points. In cyclic graphs, actors may hold tokens or resources while waiting for write space in another channel, creating a **wait-for cycle** and deadlock. Distinguish waiting on missing inputs from waiting on full outputs, define firing atomicity, and size capacities to execution schedules. Initial tokens can start feedback cycles yet also consume buffer space; larger queues absorb bursts rather than fixing sustained overload. Safe designs combine schedule analysis, output-space reservation, backpressure, timeouts/cancellations with cleanup, business-aligned overflow policies, and observability over blocked actors and queue states.
