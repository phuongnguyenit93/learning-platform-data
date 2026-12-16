# Optimizing Schedule, Memory, and Parallelism

In **Synchronous Dataflow (SDF)**, each actor consumes and produces a fixed number of tokens on each port during each activation (*firing*). Because these rates are known in advance, we can compute how many times each actor must run in a cycle, build a repeating execution schedule, simulate remaining token counts on each edge, and allocate appropriate buffers. When multiple processing resources exist, we can also schedule independent firings in parallel to increase throughput.

The three goals—**execution schedule**, **buffer memory**, and **parallelism**—are tightly linked. A sequential schedule can use little memory because tokens are consumed early; a schedule grouping multiple producer firings can cut coordination overhead while growing buffers; a parallel schedule can shorten duration yet require extra buffers, synchronization, and resources. Thus, SDF optimization must always start from the **token rate contract**, then balance throughput, buffer capacity, and deployment cost.

This lesson belongs to the **Synchronous Dataflow** chapter of the `DATAFLOW_PROGRAMMING` module. We will explore balance equations, repetition vectors, sequential and parallel schedules, how to compute peak buffer occupancy, static memory allocation, along with a Java example simulating an SDF cycle.

## Learning Objectives

After this lesson, you can:

1. Compute the repetition vector from token consumption/production rates on SDF edges.
2. Construct a valid sequential schedule and verify firing counts in a cycle.
3. Simulate the occupancy of each buffer to determine minimum capacity for a schedule.
4. Compare memory-optimal schedules with single-appearance schedules or coordination-overhead-reducing schedules.
5. Distinguish data dependencies from resource constraints when scheduling in parallel.
6. Estimate throughput, memory footprint, and trade-offs when implementing SDF on multiple processors or with Java APIs.

## 1. From Token Rates to Repetition Vector

In SDF, each actor has fixed numbers of tokens consumed/produced per firing. For an edge `e` connecting actor `A` to actor `B`, let:

- `p_e`: number of tokens `A` emits onto edge `e` in one firing.
- `c_e`: number of tokens `B` consumes from edge `e` in one firing.
- `q_A`, `q_B`: corresponding firing counts of the two actors in one graph cycle.

For the token count on the edge to return to its initial level after one cycle, the **balance equation** must hold:

\[
q_A p_e = q_B c_e
\]

This equation must hold on **every edge**. The set of equations forms the balance system of the SDF graph. If a positive integer solution exists, we can pick the minimal solution reduced by greatest common divisor; that vector is called the **repetition vector**.

### Two-Actor Example

Actor `A` emits 2 tokens per firing; actor `B` consumes 3 tokens per firing:

```mermaid
flowchart LR
    A["A: produce 2"] -->|"FIFO channel"| B["B: consume 3"]
```

Balance equation:

\[
2q_A = 3q_B
\]

Minimal positive integer solution:

\[
q_A = 3,\qquad q_B = 2
\]

Thus, a valid cycle needs 3 firings of `A` and 2 firings of `B`. During that cycle, `A` emits 6 tokens total and `B` consumes 6 tokens total. This is a **quantity balance** condition; it does not yet fix firing order and does not prove the network is deadlock-free.

### Repetition Vector of a Multi-Edge Graph

For each edge `e: A → B`, we form one equation `q_A p_e = q_B c_e`. If an actor has multiple inputs/outputs, all equations must be consistent with the same vector `q`.

Example:

```mermaid
flowchart LR
    A["A"] -->|"2 / firing"| B["B"]
    B -->|"3 / firing"| C["C"]
    C -->|"1 / firing"| A
```

Suppose `B` consumes 2 tokens from `A` and emits 3 tokens to `C`; `C` consumes 3 tokens and emits 1 token back to `A`; `A` consumes 1 token on the feedback edge. The balance system is:

\[
2q_A = 2q_B,\qquad 3q_B = 3q_C,\qquad q_C = q_A
\]

The minimal vector is `q_A = q_B = q_C = 1`. In a cyclic graph, this vector only says each actor must run once in a cycle; to be able to start, the feedback edge may need an **initial token/delay**. Balance alone does not guarantee every firing has enough tokens at the moment needed.

If the system of equations has no consistent positive integer solution, the graph is not a consistent SDF graph under the declared rates. Review the rates, connections, or choose another model if rates actually depend on data.

## 2. Valid Sequential Schedules

The repetition vector tells **how many times** each actor must run in a cycle; the scheduler must also decide **in what order** to run them. An admissible sequential schedule only activates an actor when every input port has enough tokens according to that actor's consumption rate.

Returning to the example where `A` emits 2 tokens and `B` consumes 3 tokens, with the buffer initially empty. We can use the schedule:

```text
A, A, B, A, B
```

Track token counts after each firing:

| Step | Firing | Occupancy before | Change | Occupancy after |
| ---: | --- | ---: | ---: | ---: |
| 1 | `A₁` | 0 | `+2` | 2 |
| 2 | `A₂` | 2 | `+2` | 4 |
| 3 | `B₁` | 4 | `-3` | 1 |
| 4 | `A₃` | 1 | `+2` | 3 |
| 5 | `B₂` | 3 | `-3` | 0 |

At every point, `B` runs only when the buffer has at least 3 tokens; `A` can run because it needs no input tokens. After the cycle, occupancy returns to 0 as at the start. **Peak occupancy is 4 tokens**, so a buffer with capacity 4 suffices for this schedule.

### Different Schedule, Different Memory

Another valid schedule is:

```text
A, A, A, B, B
```

This schedule also executes all 3 runs of `A` and 2 runs of `B`, but `A` produces all 6 tokens before `B` starts consuming. Peak occupancy is 6 tokens.

| Schedule | Occupancy after each firing | Peak buffer |
| --- | --- | ---: |
| `A A B A B` | `2, 4, 1, 3, 0` | 4 |
| `A A A B B` | `2, 4, 6, 3, 0` | 6 |

The two schedules are equivalent in firing counts and end-of-cycle token counts, yet **not equivalent in the amount of memory that must be allocated**. That is why simulating buffer occupancy is necessary when selecting a schedule.

### How to Find a Schedule

A basic way to construct a sequential schedule:

1. Compute the repetition vector.
2. Initialize each edge's occupancy with its initial tokens (if any).
3. Select an actor with remaining uncompleted firings that has enough tokens on all input ports.
4. Subtract consumed tokens and add emitted tokens along the edges.
5. Repeat until every actor has run the number of times in the repetition vector.
6. If no actor is admissible before completing the cycle, the current schedule is stuck; inspect initial tokens, firing order, and graph feasibility.

A valid schedule must satisfy **token conditions at every step**, not only the balance equation at the end of the cycle.

## 3. Computing Buffer Capacity and Memory Footprint

For a sequential schedule, let `b_e(t)` be the token count on edge `e` after the `t`-th firing. The minimum capacity for that edge under the schedule is:

\[
K_e = \max_t b_e(t)
\]

If there are `d_e` initial tokens, initial occupancy is `b_e(0)=d_e`. When simulating a cycle, initial tokens must be kept in the calculation; do not assume every edge starts empty.

With fixed-size tokens of `s_e` bytes, the estimated data size needed for buffers is:

\[
M_{buffers} \approx \sum_{e\in E} K_e \times s_e
\]

This is the memory for token payloads; total actual footprint also includes metadata, pointers, alignment, object headers, scheduler structures, actor state, and spare headroom. If tokens have variable sizes, use a bounded maximum size or a dynamic allocation policy with an explicit budget.

### Circular Buffer Allocation

Once capacity `K_e` is known, the buffer can be pre-allocated as a ring array. The writer writes at `(head + size) mod K_e`; the reader reads at `head` and increments `head` modulo `K_e`. This avoids allocating new queue objects for every token and allows reusing memory across repeating cycles.

```text
capacity = K
head = 0
size = 0

write(token):
    assert size < K
    tail = (head + size) mod K
    buffer[tail] = token
    size = size + 1

read():
    assert size > 0
    token = buffer[head]
    head = (head + 1) mod K
    size = size - 1
    return token
```

The pseudocode above describes a sequential buffer. If producer and consumer run in parallel, synchronization or a properly guaranteed lock-free structure must be added; using plain `head` and `size` from multiple threads will create race conditions.

### Optimizing Peak Buffer Differs from Optimizing Total Memory

A schedule might make peak occupancy on one edge very low while increasing occupancy on another edge. Thus we must distinguish:

- **Per-edge peak:** `K_e` to allocate capacity for each channel.
- **Total payload buffers:** sum of `K_e × s_e`.
- **System-wide peak memory:** total memory actually live simultaneously, including both buffers and temporary actor workspaces.

If tokens on different edges differ greatly in size, minimizing total token count does not mean minimizing bytes. An edge holding 4 small tokens can be far cheaper than an edge holding 2 large tokens.

## 4. Trade-Offs Between Low-Memory Schedules and Easy-to-Implement Schedules

Schedule `A A B A B` in the example uses a 4-token buffer, whereas schedule `A A A B B` needs 6 tokens. However, the second schedule groups `A`'s firings into one cluster, which can reduce context switches between actors or be easily expressed as a loop block. This is a trade-off between **memory** and **schedule/code complexity**.

### Single-Appearance Schedule

A **single-appearance** schedule typically represents each actor once in the schedule structure, folding firing counts into loops or repetition counts. For instance, a schedule of the form `A(3), B(2)` explicitly gives each actor one loop segment. It can reduce schedule code size and coordination overhead, though it does not necessarily achieve the smallest peak buffer.

| Criterion | Interleaved schedule | Actor-grouped schedule |
| --- | --- | --- |
| Example | `A A B A B` | `A A A B B` |
| Example peak buffer | 4 tokens | 6 tokens |
| Actor switches | More frequent | Fewer |
| Schedule representation | Detailed firing list | Can be wrapped as per-actor loops |
| Potential | Reduces buffers, increases producer-consumer interaction | Reduces overhead/code size, easy to batch |

No single schedule is simultaneously optimal across all criteria. A scheduler can optimize a weighted objective, such as:

\[
Cost = \alpha M_{buffers} + \beta T_{iteration} + \gamma C_{schedule}
\]

Where `M_buffers` is buffer memory, `T_iteration` is iteration duration, `C_schedule` is schedule representation/coordination cost, and `α`, `β`, `γ` reflect system priorities. The formula is merely an objective-modeling framework, not a single optimization algorithm.

## 5. Parallel Scheduling

A sequential schedule runs each firing one after another. When multiple processors/cores are available, firings that have **no data dependencies and no resource conflicts** can run concurrently.

Example of a graph with a source emitting data to two independent branches:

```mermaid
flowchart TD
    S["Source"] --> A["A: normalize"]
    S --> B["B: enrich metadata"]
    A --> J["Join"]
    B --> J
```

After `Source` produces suitable input tokens, firings of `A` and `B` can run in parallel. `Join` can fire only when it has enough tokens from both branches according to the join contract. The parallel schedule must preserve those data dependencies even when the two branches finish in different orders.

### Forms of Parallelism

| Form | How it works | Condition |
| --- | --- | --- |
| **Task parallelism** | Different actors run at the same time | No data dependency forces one actor to wait for another. |
| **Pipeline parallelism** | Actors at different stages process different tokens/iterations | Inter-stage buffers have enough capacity and data order is preserved per contract. |
| **Data parallelism** | Multiple firings of the same actor process independent data items | Actor must be reentrant or have properly partitioned/synchronized state. |

One must never assume every firing of the same actor can run in parallel. If an actor maintains state such as a counter, accumulator, or sequential filter state, update order can affect results. One must prove firings are independent or use per-partition state copies.

### Data Dependencies vs. Resource Dependencies

A firing may already have enough input tokens yet still not run because:

- The processor is assigned to another firing.
- The output buffer has no remaining slots within allocated capacity.
- A shared device needed by the actor (GPU, disk, network connection) is busy.
- The runtime is reserving memory or synchronizing with another firing.

Therefore, **token-enabled does not mean immediately executed**. A parallel scheduler must consider the dependency graph, processor assignment, buffer capacities, and resource constraints.

### Critical Path Length and Throughput

If a cycle consists of multiple stages, the longest dependency path imposes a lower bound on cycle completion time. When feedback cycles exist, the number of initial tokens/delays on the cycle also limits pipeline overlap and throughput. In addition, an overloaded processor or a slow actor can become a bottleneck.

For a periodic schedule with iteration time `T`, if the sink emits `r` tokens in each iteration, average throughput is:

\[
Throughput = \frac{r}{T}\quad\text{tokens/second}
\]

This is steady-state throughput when the schedule repeats and timing/resource assumptions hold. Adding processors helps only if there are enough independent firings and the bottleneck is not an actor, buffer, memory bandwidth, or data transfer.

## 6. Memory in Parallel Schedules

When two actors run in parallel, buffers can grow larger than in a sequential schedule because the producer may emit multiple tokens before the consumer runs. Moreover, the runtime may have to reserve output slots before a firing starts to guarantee it does not write past capacity.

For example, `A` emits 2, `B` consumes 3. In the sequential schedule `A A B A B`, peak is 4. If the runtime lets `A` run ahead multiple times or concurrently with `B` using conservative buffer reservation, the peak must be recomputed for **that specific parallel schedule**, rather than taking capacity 4 from the sequential schedule and assuming it is safe.

### How to Compute Buffers for a Parallel Schedule

A practical method is to simulate `reserve`, `consume`, `produce`, and `release` events over time:

1. Determine which firings are allowed to start together based on input tokens and dependencies.
2. Determine when output capacity is reserved.
3. Track produced tokens, consumed tokens, and memory held by in-flight firings.
4. Calculate peak occupancy / peak reserved capacity on each edge.
5. Repeat with different processor assignments and priority orders.

If the runtime writes tokens directly to the queue when a firing finishes, peak occupancy differs from reserving output space before running. The buffer model must match **actual runtime semantics**.

### Memory-Reduction Strategies

- Choose a sequential schedule or concurrency level matching the memory budget.
- Use circular buffers with precomputed schedule capacities.
- Reuse memory/token objects when data lifecycles permit.
- Avoid copying large payloads between stages; consider passing immutable references or clear ownership.
- Cap token and batch sizes.
- Offload large data buffers to off-heap/disk when needed, while accounting for I/O and cleanup costs.

## 7. Java Example: Simulating an SDF Schedule and Peak Occupancy

The Java 17 snippet below simulates two actors across a FIFO edge. `A` emits two tokens per firing; `B` takes three tokens per firing. Schedule `AABAB` executes the exact repetition vector `(q_A=3, q_B=2)` and needs capacity 4.

```java
public class SdfScheduleDemo {
    static final class IntFifo {
        private final int[] data;
        private int head;
        private int size;

        IntFifo(int capacity) {
            if (capacity <= 0) throw new IllegalArgumentException("capacity");
            data = new int[capacity];
        }

        void write(int value) {
            if (size == data.length) {
                throw new IllegalStateException("buffer full");
            }
            data[(head + size) % data.length] = value;
            size++;
        }

        int read() {
            if (size == 0) throw new IllegalStateException("not enough tokens");
            int value = data[head];
            head = (head + 1) % data.length;
            size--;
            return value;
        }

        int size() { return size; }
    }

    public static void main(String[] args) {
        IntFifo channel = new IntFifo(4); // Capacity for the chosen schedule.
        int nextToken = 1;
        int peak = 0;

        for (char actor : "AABAB".toCharArray()) {
            if (actor == 'A') {
                // A: production rate = 2.
                channel.write(nextToken++);
                channel.write(nextToken++);
            } else {
                // B: consumption rate = 3.
                int result = channel.read() + channel.read() + channel.read();
                System.out.println("B output=" + result);
            }

            peak = Math.max(peak, channel.size());
            System.out.printf("after %c: occupancy=%d%n", actor, channel.size());
        }

        if (channel.size() != 0) {
            throw new IllegalStateException("cycle is not balanced");
        }
        System.out.println("peak=" + peak); // peak=4
    }
}
```

Sample output:

```text
after A: occupancy=2
after A: occupancy=4
B output=6
after B: occupancy=1
after A: occupancy=3
B output=15
after B: occupancy=0
peak=4
```

`IntFifo` uses a fixed circular array with no allocations during the cycle. If the schedule is changed to `AAABB`, capacity 4 will be insufficient because after three firings of `A`, the buffer must hold 6 tokens. The example simulates a sequential schedule; it does not spawn parallel threads and does not replace a full SDF scheduler.

## 8. Connection to `CompletableFuture` and Reactive Streams

### `CompletableFuture`: Combining Independent Firings

For a finite DAG, `CompletableFuture` can express independent firings and dependencies between them:

```java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.Executor;

public class FutureBranchesDemo {
    record Partial(int value) {}
    record Combined(int left, int right) {}

    static CompletableFuture<Combined> runBranches(int input, Executor executor) {
        CompletableFuture<Partial> left = CompletableFuture.supplyAsync(
                () -> new Partial(input * 2), executor);
        CompletableFuture<Partial> right = CompletableFuture.supplyAsync(
                () -> new Partial(input + 10), executor);

        return left.thenCombineAsync(right,
                (a, b) -> new Combined(a.value(), b.value()), executor);
    }
}
```

The two branches can run concurrently; the combining stage waits for both results. However, `CompletableFuture` does not automatically compute repetition vectors, allocate FIFO buffers by peak occupancy, or provide periodic SDF schedules. If those guarantees are required, the application must build its own scheduler/buffers or use a dedicated dataflow runtime.

### Reactive Streams: Dynamic Demand Instead of Static Schedules

Reactive Streams represents multi-element streams with `Publisher`, `Subscriber`, and `Subscription.request(n)`. Demand lets downstream regulate how many elements are delivered; operators may buffer or prefetch. This is a useful mechanism for streaming and backpressure, but it does not automatically produce a static firing schedule by repetition vector like SDF.

The two perspectives can be combined: use SDF analysis to determine rates and schedules for fixed-rate pipeline segments; use Reactive Streams at boundaries with variable sources or consumers whose demand fluctuates. When combining them, clearly specify where the transition from **static schedule** to **dynamic demand** occurs, along with buffer limits at that boundary.

## 9. Process for Optimizing an SDF Graph

A workflow that can be applied during design:

1. **Declare rates:** for each edge, record production rate and consumption rate; record token size/type if known.
2. **Solve the repetition vector:** formulate balance equations and find the minimal positive integer vector.
3. **Check feasibility:** examine initial tokens, cycles, firing conditions, and whether an admissible schedule exists.
4. **Generate an initial sequential schedule:** simulate firings and occupancy across every edge.
5. **Optimize buffers:** test different firing orders; weigh peak occupancy, total bytes, and single-appearance/code size.
6. **Schedule in parallel:** identify independent firings, assign processors, and recompute buffers/reservations for the parallel schedule.
7. **Evaluate throughput:** inspect firing times, critical path, resource bottlenecks, communication, and feedback loops.
8. **Verify implementation:** measure actual occupancy/throughput, verify capacity is not exceeded, no tokens are lost, and errors/cancellations are handled.

### Metrics Worth Tracking

| Metric | Meaning |
| --- | --- |
| `firings_per_iteration{actor}` | Actor firing count in the repetition vector/schedule. |
| `buffer_occupancy{edge}` | Current number of tokens on each edge. |
| `buffer_capacity{edge}` | Allocated capacity for the edge. |
| `buffer_peak{edge}` | Observed peak occupancy. |
| `iteration_duration_seconds` | Duration of one schedule cycle. |
| `actor_busy_seconds{actor}` | Time an actor actively consumes resources. |
| `scheduler_idle_seconds` | Time resources sit idle due to lack of firings or dependencies. |

When putting metrics into monitoring systems, avoid attaching `eventId` or user data as labels because cardinality can grow unboundedly. Use bounded actor/edge names and standardized status codes.

## 10. Self-Check Exercises

**Question 1.** Actor `A` emits 4 tokens per firing; actor `B` consumes 6 tokens per firing. What is the minimal repetition vector?

**Answer:** We need `4q_A = 6q_B`; dividing both sides by 2 gives `2q_A = 3q_B`. Minimal positive integer solution is `q_A=3`, `q_B=2`.

**Question 2.** With `A` emitting 2 and `B` consuming 3, what is the peak occupancy of schedule `AABAB`?

**Answer:** Occupancies are `2, 4, 1, 3, 0` respectively; the peak is **4 tokens**.

**Question 3.** For the same repetition vector, what minimum capacity does schedule `AAABB` need?

**Answer:** After three firings of `A`, the buffer holds `6` tokens before `B` runs; the peak is **6 tokens**.

**Question 4.** Token balance equations hold. Can we conclude the graph is deadlock-free?

**Answer:** **No.** Balance only guarantees total production/consumption across a cycle. Cyclic graphs still need initial tokens and an admissible schedule to start and progress.

**Question 5.** Two independent branches can run in parallel. Can we assume peak buffer remains equal to the optimal sequential schedule?

**Answer:** **No.** Concurrent firings, output reservations, and scheduler order can increase occupancy/reserved capacity. One must simulate or analyze the exact intended parallel schedule.

**Question 6.** Does `CompletableFuture.thenCombine` automatically provide repetition vectors and FIFO buffers for SDF?

**Answer:** **No.** It combines two asynchronous results. Rates, periodic schedules, buffer capacities, and firing rules must be managed separately if SDF semantics are needed.

## Key Takeaways

- The **repetition vector** is computed from the balance equation `q_A × production = q_B × consumption` on every edge.
- A **valid schedule** must ensure enough tokens before each firing; the repetition vector only sets run counts in a cycle.
- **Peak buffer occupancy depends on the schedule.** The same repetition vector can need different capacities depending on firing order.
- **Static memory** can be allocated by peak occupancy and reused with circular buffers; token sizes and overhead must also be counted.
- **Parallel schedules** exploit independent firings but must consider dependencies, resource constraints, output reservations, and actor state.
- **Adding processors does not automatically increase throughput.** Critical paths, slow actors, cycles, memory bandwidth, and communication can be bottlenecks.
- `CompletableFuture` helps compose single-result dependencies; Reactive Streams provides dynamic demand. Neither API automatically replaces SDF repetition-vector and buffer analysis.

When optimizing an SDF graph, follow the order **balance rates → find repetition vector → generate schedule → simulate buffers → exploit parallelism → measure throughput**. This approach keeps all speed and memory optimizations grounded in the same token contract while helping detect invalid schedules or over-capacity implementations early.
