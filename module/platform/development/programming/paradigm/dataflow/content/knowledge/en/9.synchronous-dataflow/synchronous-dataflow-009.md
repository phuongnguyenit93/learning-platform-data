# Sizing Buffers According to the Execution Schedule

## Lesson Objectives

In **Synchronous Dataflow (SDF)**, each actor consumes and produces a fixed number of tokens on each port on every firing. Because token rates are known in advance, we can compute how many times each actor needs to run in a cycle and analyze the backlog of tokens on each FIFO channel.

Buffer capacity depends on **firing order**. Two schedules can execute the same number of runs per actor and produce the exact same data results, yet require different FIFO capacities. Therefore, SDF design must combine token balance equations with selecting and analyzing the execution schedule.

After this lesson, learners can:

- Determine token production/consumption rates on each SDF edge.
- Compute the repetition vector (vector of firing counts) from balance equations.
- Simulate the occupancy of each FIFO step by step in a schedule.
- Calculate minimum capacity for **a specific schedule** and compare different schedules.
- Distinguish token balance, feasible schedules, buffer limits, and progress capability.
- Understand the impact of sequential schedules, parallel schedules, initial tokens, and backpressure.
- Write a Java program to verify occupancy and capacity before deploying a pipeline.

## 1. Buffers in the SDF Model

An SDF graph consists of actors connected by FIFO channels. Each time an actor fires, it reads and writes predetermined numbers of tokens:

~~~mermaid
flowchart LR
    A["Actor A<br/>produce p tokens"] -->|"FIFO e"| B["Actor B<br/>consume c tokens"]
~~~

For example, if A produces 2 tokens on edge e in each firing and B consumes 3 tokens in each firing:

- Each time A runs, the occupancy of e increases by 2.
- Each time B runs, the occupancy of e decreases by 3.
- B can fire only when e has at least 3 tokens.
- If e has finite capacity, A can fire only when producing 2 tokens does not push occupancy beyond capacity.

A **buffer** is where tokens wait to be consumed. Buffer size is usually measured in token counts; if token payloads vary in size, one must also convert to bytes to estimate RAM.

### Quantities to Distinguish

| Quantity | Meaning |
|---|---|
| Production rate p | Number of tokens an actor writes onto an edge in one firing |
| Consumption rate c | Number of tokens an actor reads from an edge in one firing |
| Initial tokens d | Number of tokens present on an edge before the schedule begins |
| Occupancy q(t) | Number of tokens currently in the FIFO at time/step t |
| Capacity C | Maximum number of tokens the FIFO can hold |
| Repetition count r(v) | Number of times actor v fires in one iteration of the schedule |
| Schedule | Firing order of the actors |

Do not confuse production rate with token rate per second. Rates in SDF are **tokens per firing**; an actor's execution time is a separate property.

## 2. Balance Equations and Repetition Vector

Consider an edge e connecting actor u to actor v:

~~~text
u -- e --> v

u produces p_e tokens per firing
v consumes c_e tokens per firing
~~~

For the token count on the edge to return to its initial level after one cycle of the whole graph, total production must equal total consumption:

\[
r(u) \times p_e = r(v) \times c_e
\]

Where r(u) and r(v) are the firing counts of each actor in one schedule iteration. This equation is formulated for **each edge** in the graph.

### Example of a Three-Actor Pipeline

~~~mermaid
flowchart LR
    A["A<br/>produce 2"] -->|"e1"| B["B<br/>consume 3<br/>produce 1"]
    B -->|"e2"| C["C<br/>consume 2"]
~~~

Fixed rates:

| Actor | Port | Tokens per firing |
|---|---|---:|
| A | Produces onto e1 | 2 |
| B | Consumes from e1 | 3 |
| B | Produces onto e2 | 1 |
| C | Consumes from e2 | 2 |

On edge e1:

\[
2r(A) = 3r(B)
\]

On edge e2:

\[
r(B) = 2r(C)
\]

Smallest positive integer solution:

\[
r(A)=3,\quad r(B)=2,\quad r(C)=1
\]

Thus the repetition vector is:

~~~text
r = (3, 2, 1)

A fires 3 times
B fires 2 times
C fires 1 time
~~~

Verify token totals:

~~~text
e1: A produces 3 × 2 = 6
    B consumes 2 × 3 = 6

e2: B produces 2 × 1 = 2
    C consumes 1 × 2 = 2
~~~

Balance equations tell **how many firings are needed**, not which firing must occur first or how many tokens of buffer are required.

### When No Positive Integer Repetition Vector Exists

If equations around a cycle are incompatible, no positive repetition vector exists satisfying all edges. The graph then has no balanced repeating schedule under the declared rates. One must re-examine production/consumption rates, edge structure, or actor models.

In graphs with multiple independent components, each connected component can be analyzed separately. An actor with no edges to other actors must be reviewed under its own input/output contract.

## 3. Step-by-Step Occupancy in a Schedule

For edge e, occupancy after step k of the schedule is:

\[
q_e(k) = d_e + P_e(k) - C_e(k)
\]

Where:

- d_e: number of initial tokens on the edge.
- P_e(k): total tokens produced onto the edge during the first k steps.
- C_e(k): total tokens consumed from the edge during the first k steps.

If the queue has capacity C_e, every prefix of the schedule must satisfy:

\[
0 \leq q_e(k) \leq C_e
\]

The lower condition ensures an actor never reads nonexistent tokens. The upper condition ensures an actor never writes beyond buffer capacity.

For a specific schedule S, the minimum capacity in token count on the edge is:

\[
C_{\min}(e,S) = \max_{0 \leq k \leq |S|} q_e(k)
\]

Peak occupancy is computed across both the initial state and after every firing. If initial tokens exist, they also occupy capacity.

### Firing Conditions

An actor can fire only when:

1. Each input edge has at least the number of tokens the actor must consume.
2. Each output edge has enough free slots for the tokens the actor will produce, if bounded FIFOs are used.
3. The actor satisfies any other control/resource conditions of the runtime.

In basic SDF, firings are modeled with fixed token quantities. If an actor has multiple ports, all input and output ports must be checked before firing.

## 4. Example Computing Capacity for a Schedule

Using the A→B→C graph from Section 2:

- A produces 2 tokens onto e1 per firing.
- B consumes 3 tokens from e1 and produces 1 token onto e2.
- C consumes 2 tokens from e2.
- Initially both FIFOs are empty.
- Repetition vector is (3, 2, 1).

A valid firing schedule:

~~~text
S1 = [A, A, B, A, B, C]
~~~

### Tracking Each FIFO

| Step | Firing | Change e1 (A→B) | Occupancy e1 | Change e2 (B→C) | Occupancy e2 |
|---:|---|---:|---:|---:|---:|
| 0 | Initial | — | 0 | — | 0 |
| 1 | A₁ | +2 | 2 | 0 | 0 |
| 2 | A₂ | +2 | 4 | 0 | 0 |
| 3 | B₁ | −3 | 1 | +1 | 1 |
| 4 | A₃ | +2 | 3 | 0 | 1 |
| 5 | B₂ | −3 | 0 | +1 | 2 |
| 6 | C₁ | 0 | 0 | −2 | 0 |

From the table:

\[
C_{\min}(e1,S1)=4
\]

\[
C_{\min}(e2,S1)=2
\]

Therefore, for schedule S1, we can choose:

~~~text
capacity(e1) = 4 tokens
capacity(e2) = 2 tokens
~~~

At the end of the schedule:

- A has fired 3 times, B fired 2 times, C fired 1 time.
- Both e1 and e2 return to 0 tokens as in the initial state.
- The actors' phases/iterations have completed one graph cycle.

This is a repeatable schedule if input data continues to be supplied and actors keep up with processing rates.

### Same Repetition Vector, Different Schedule, Different Capacity

Another schedule is also valid:

~~~text
S2 = [A, A, A, B, B, C]
~~~

Occupancy on e1:

~~~text
Initial: 0
A₁:      2
A₂:      4
A₃:      6
B₁:      3
B₂:      0
~~~

Occupancy on e2:

~~~text
Initial: 0
B₁:      1
B₂:      2
C₁:      0
~~~

Thus:

| Schedule | Minimum e1 capacity | Minimum e2 capacity |
|---|---:|---:|
| S1 = A, A, B, A, B, C | 4 | 2 |
| S2 = A, A, A, B, B, C | 6 | 2 |

Both schedules have the exact same firing counts and token balance, yet S2 requires a larger e1 buffer. This is why **buffer capacity depends on the schedule**, not just the repetition vector.

In this example, B needs 3 tokens so it cannot fire after the first A (only 2 tokens exist). Two runs of A are mandatory before the first B, creating at least 4 tokens in e1. Schedule S1 hits a peak of exactly 4, so capacity 4 is minimal among valid schedules from the given initial state.

## 5. Scheduling to Reduce Memory

### Static Schedule vs. Dynamic Schedule

A **static schedule** determines firing order in advance, such as S1. The runtime can execute the schedule as a pre-analyzed sequence of operations, making capacity easy to calculate and reducing coordination cost.

A **dynamic schedule** selects ready actors at runtime. This approach is flexible with resources and state, but occupancy can depend on the order in which the scheduler picks actors. To guarantee a fixed capacity, one must:

- Restrict the set of schedules the scheduler is permitted to generate.
- Analyze worst-case occupancy within that set of schedules.
- Or use backpressure/blocking to stay within capacity, while checking for deadlock/liveness.

### Firing Selection Rule

For a simple SDF graph, one can simulate a schedule by choosing an actor with remaining firings that is currently **enabled**:

~~~text
remaining[v] = repetition count of actor v
occupancy[e] = initial token count of edge e

while there exists an actor with remaining > 0:
    find actor v such that:
      - every input e has occupancy[e] >= consume(v, e)
      - every output e has occupancy[e] + produce(v, e) <= capacity[e]

    if no actor is enabled:
      the current schedule cannot proceed further

    fire v:
      subtract tokens on inputs
      add tokens on outputs
      remaining[v] -= 1

verify all remaining == 0
verify final occupancy equals initial occupancy
~~~

This is a model for checking a feasible schedule, not proof that every actor choice is good. A greedy choice can lead into a state with no enabled actors left even when another schedule exists.

### Optimizing Capacity Is a Scheduling Problem

Objectives can include:

- Minimizing total slots: sum of capacities across all edges.
- Minimizing peak memory in bytes: accounting for per-edge token sizes.
- Maintaining minimum throughput.
- Reducing how often producers get blocked.
- Limiting latency and avoiding starvation.

Objectives can conflict. Sequential schedules often reduce buffers at the cost of less parallelism; schedules letting many actors run early can boost throughput while requiring more pending tokens.

There is no single "best" schedule independent of goals. For real-time systems, latency and deadlines may matter more than total capacity; for batch pipelines, total RAM may be the primary constraint.

## 6. Initial Tokens and Cycles

Initial tokens are tokens already on an edge before the schedule begins. They are commonly used to represent initial state or break wait cycles in graphs with feedback.

~~~mermaid
flowchart LR
    A["Actor A"] -->|"e1"| B["Actor B"]
    B -->|"e2: initial token"| A
~~~

For an edge with initial tokens:

\[
q_e(0)=d_e
\]

Capacity must be at least d_e. Through firings, occupancy may dip and rise again; the balance condition still requires total production to equal total consumption within one iteration.

### Feedback Loop Example

Two actors A and B each consume 1 token from input and produce 1 token to output. One initial token on edge B→A allows A to fire first, then B, and the token continues circulating.

If both edges are empty and both actors need one token before running, neither actor is enabled. No firing schedule can start. A balanced repetition vector does not create initial tokens on its own.

### Initial Tokens Are Not Free Slots

With capacity 2 and initial token count 2, the queue is already full at startup. A producer wanting to write another token must wait for the consumer to free a slot. If the consumer is also waiting on another action, deadlock may occur.

Therefore, one must account for:

- Initial marking: initial token count.
- Capacity: maximum total tokens.
- Actor consume/produce order.
- Enablement condition at each step.

## 7. From Token Counts to Actual Memory

Buffers in the SDF model are measured in tokens, whereas real systems consume bytes. If each token on edge e has fixed size s_e bytes:

\[
Memory(e) \approx capacity(e) \times s_e
\]

For example, capacity 4 tokens, 64 KiB each:

~~~text
4 × 64 KiB = 256 KiB
~~~

If tokens vary in size, one must consider payload distribution or maximum allowed size. A capacity of 1,000 tokens does not mean memory is always small; 1,000 large images are completely different from 1,000 integer IDs.

### Memory Components Outside the FIFO

Total pipeline memory may also include:

- Tokens already dequeued from the FIFO that an actor has not finished processing.
- Outputs being constructed by an actor prior to writing.
- Intermediate batches/collections inside an actor.
- Retry buffers and dead-letter queues.
- Serialization/network buffers.
- Metadata, object headers, and queue structures.

Thus, computing FIFO capacity is only part of sizing; do not treat it as the total RAM budget without adding other memory regions.

### Byte-Based Capacity

If limits are needed in bytes rather than token counts, a mechanism must estimate token size before enqueueing and reserve space accordingly. An element-count queue can still overflow RAM if payloads are too large. For large payloads, data can be placed in object storage while passing reference tokens, along with lifecycle and access policies.

## 8. Backpressure and Bounded FIFOs

In theoretical SDF, an analyzed schedule can assume sufficient buffers. When implemented with bounded FIFOs, a producing actor must wait if the output queue has no free slots; a consuming actor must wait if tokens are lacking.

~~~mermaid
flowchart LR
    P["Producer actor"] --> Q["FIFO<br/>capacity C"]
    Q --> T["Consumer actor"]
    T -.->|"Free slot"| Q
    Q -.->|"Queue full: block write"| P
~~~

This is queue-level backpressure: downstream speed affects upstream backwards. If a schedule is proven to have occupancy never exceeding capacity, the queue will not block for lack of slots when running that exact schedule. If the runtime picks a different schedule with a higher peak, the bounded queue can block the producer.

### Long-Term Rate Mismatches Cannot Be Fixed by Forever Increasing Buffers

If a producer creates 1,000 tokens/second while a consumer processes 800 tokens/second, the backlog grows by 200 tokens/second. A capacity of 20,000 tokens merely delays filling up by about 100 seconds starting from empty at steady rates.

For long-term stability, one must:

- Slow down the source or emit on demand.
- Increase consumer capacity or add workers if processing allows parallelism.
- Partition to balance load.
- Persist backlog to a broker/disk if latency and cost are acceptable.
- Use drop/reject only when the business allows data loss and has reconciliation.

### Is a Larger Buffer Always Better?

Large buffers help absorb bursts and reduce short-term blocking, but:

- Increase memory footprint.
- Can hide a slow consumer for a long time.
- Increase how long a token waits before being processed.
- When an incident occurs, the amount of data needing replay can be larger.
- Cannot fix logical deadlocks if processes wait on each other in a cycle.

Capacity should be based on latency goals, bursts, memory budget, and permitted schedules—not simply picking a large number "to be safe."

## 9. Java 17+: Simulating Occupancy and Capacity

The example below simulates schedule S1 of the A→B→C graph. It tracks token counts on both edges, verifies input conditions, and checks capacity limits.

~~~java
public class SdfBufferSizing {
    private static final int CAP_E1 = 4;
    private static final int CAP_E2 = 2;

    private int e1 = 0;
    private int e2 = 0;
    private int maxE1 = 0;
    private int maxE2 = 0;

    private void fireA() {
        if (e1 + 2 > CAP_E1) {
            throw new IllegalStateException("e1 buffer is full");
        }
        e1 += 2;
        maxE1 = Math.max(maxE1, e1);
        print("A", "produce 2 on e1");
    }

    private void fireB() {
        if (e1 < 3) {
            throw new IllegalStateException("B needs 3 tokens on e1");
        }
        if (e2 + 1 > CAP_E2) {
            throw new IllegalStateException("e2 buffer is full");
        }
        e1 -= 3;
        e2 += 1;
        maxE2 = Math.max(maxE2, e2);
        print("B", "consume 3 from e1, produce 1 on e2");
    }

    private void fireC() {
        if (e2 < 2) {
            throw new IllegalStateException("C needs 2 tokens on e2");
        }
        e2 -= 2;
        print("C", "consume 2 from e2");
    }

    private void print(String actor, String action) {
        System.out.printf(
            "%s: %s | e1=%d, e2=%d%n",
            actor, action, e1, e2
        );
    }

    public static void main(String[] args) {
        SdfBufferSizing simulation = new SdfBufferSizing();
        String[] schedule = {"A", "A", "B", "A", "B", "C"};

        for (String actor : schedule) {
            switch (actor) {
                case "A" -> simulation.fireA();
                case "B" -> simulation.fireB();
                case "C" -> simulation.fireC();
                default -> throw new IllegalArgumentException(actor);
            }
        }

        if (simulation.e1 != 0 || simulation.e2 != 0) {
            throw new IllegalStateException("Not at initial marking");
        }

        System.out.printf(
            "Required capacities: e1=%d, e2=%d%n",
            simulation.maxE1, simulation.maxE2
        );
    }
}
~~~

Key output:

~~~text
Required capacities: e1=4, e2=2
~~~

The example simulates a chosen schedule, not a scheduler automatically finding an optimal schedule. If e1 capacity is changed to 3, the second firing of A is rejected by the output capacity check; schedule S1 cannot run with that capacity. If the schedule is changed to A, A, A, B, B, C, e1 capacity of 4 is likewise insufficient.

In a real runtime, instead of throwing an exception when a queue is full, an actor can wait for a slot or the scheduler can select another actor. In that case, pending state must be managed without tying up workers while waiting.

## 10. Testing Schedules and Proving Bounds

### Invariants to Verify

For each edge:

- Occupancy is never negative.
- Occupancy never exceeds capacity.
- At the end of an iteration, occupancy equals initial occupancy.
- Total actor firings match the repetition vector.

For the entire graph:

- Every actor fires only when all required inputs are ready.
- Every output has enough slots before firing.
- No actor is skipped or fires extra times.
- If the schedule repeats, token/phase state at cycle end is compatible with the starting state.

### Edge Cases

1. Initial token count equal to 0 vs. non-zero.
2. Capacity exactly equal to peak occupancy vs. one token below peak.
3. Actors with multiple inputs/outputs.
4. Different schedules sharing the same repetition vector.
5. Actors running sequentially vs. concurrently.
6. Producer generating bursts while consumer is slow.
7. Queue full when an actor must write to multiple output channels.
8. Actor failing after consuming but before producing; transaction/rollback or recovery mechanisms must be defined.

### Testing with Multiple Schedules

For small graphs, one can enumerate firing orders satisfying enablement and the repetition vector to find:

- Minimum achievable capacity.
- Maximum capacity across the set of permitted schedules.
- States where no actor is enabled before completing the repetition vector.

For large graphs, the number of schedules can grow rapidly. In that case, use SDF scheduling algorithms or explicit scheduler constraints rather than trying every permutation.

### Do Not Confuse Minimum Schedule Capacity with Operational Capacity

`C_min` for a schedule is the lowest capacity needed to execute that schedule without blocking on a full queue. Production systems may need extra headroom for:

- Parallel firings or multiple actor instances.
- Tokens in transit across the network not yet written to the FIFO.
- Internal buffers of libraries/frameworks.
- Variable payloads and bursts beyond assumptions.
- Retries, checkpoints, and unacknowledged data.

If staying strictly within the static schedule model, one can fix both the analyzed firing order and capacity. If the runtime is allowed to run more flexibly, size buffers for the allowed schedule set and actual concurrency level.

## 11. Common Misconceptions

| Misconception | Why it is wrong | Correct understanding |
|---|---|---|
| The repetition vector gives the buffer size | It only gives balanced firing counts | Must simulate occupancy along the schedule |
| Same repetition vector means same capacity | Firing order can produce different peak occupancies | Analyze each schedule |
| Only check occupancy at cycle end | Buffers can fill up at intermediate steps | Check every prefix of the schedule |
| Capacity need not count initial tokens | Initial tokens already occupy slots | Start from q(0)=d |
| Balanced average producer/consumer rates mean small buffers | Bursts still create high peak occupancy | Consider bursts and scheduler |
| Increasing capacity always fixes deadlock | Logical deadlock or starvation can remain | Analyze data and resource wait cycles |
| Token count equals byte count | Tokens can hold huge payloads | Estimate payload sizes and overhead |
| One valid schedule proves all schedules are valid | Another schedule can exceed capacity or get stuck | Constrain scheduler or analyze schedule set |
| A full buffer is only a performance issue | Blocking can alter liveness | Treat capacity as part of deployment semantics |

## 12. Practice Exercises

### Exercise 1 — Repetition Vector

Graph A→B→C has rates:

~~~text
A produces 4 tokens per firing
B consumes 6 tokens from A, produces 2 tokens to C
C consumes 3 tokens from B
~~~

Write the balance equations and find the smallest positive integer repetition vector.

**Hint:** `4r(A)=6r(B)` gives ratio `r(A):r(B)=3:2`. Substitute into `2r(B)=3r(C)`, then scale all values together to get the smallest positive integer solution. The result is `r=(9, 6, 4)`.

### Exercise 2 — Computing Capacity by Schedule

Given the graph in Section 4 with repetition vector `(3, 2, 1)`, calculate occupancy of e1/e2 for the schedule:

~~~text
S3 = [A, B, A, A, B, C]
~~~

Is this schedule valid? If not, which firing is the first unable to run? Fix the schedule into a valid one and calculate the minimum capacity for each edge.

**Hint:** B cannot fire after the first A because e1 only has 2 tokens while B needs 3. Thus S3 is invalid right at the second step.

### Exercise 3 — Comparing Two Schedules

For S1 and S2 in Section 4, compute the total capacity C(e1)+C(e2) of each schedule. Which schedule is more buffer-efficient? Conversely, which schedule allows A to run more consecutive firings?

### Exercise 4 — Initial Tokens

An edge has 2 initial tokens and the actor consumes 1 token per firing. Capacity is 2. Can the actor read a token immediately? Can the producer write another token before the consumer reads? Explain the occupancy.

### Exercise 5 — Byte-Based Sizing

A graph requires a capacity of 12 tokens on an edge; average payload is 48 KiB but can reach 256 KiB maximum. Estimate payload RAM using the average size and using the maximum size, then explain why using only the average value may fail to guarantee memory bounds.

### Exercise 6 — Runtime Design

You have 4 producer actors and 2 consumer actors on a 4-worker fixed thread pool. Producers can block when the output queue is full. Describe the risk of thread starvation and propose separating executors, limiting concurrency, or using demand-based scheduling.

### Checklist Before Selecting Buffer Capacity

- Are production/consumption rates on every edge accurate?
- Does the repetition vector have a positive integer solution verified on every edge?
- Does the schedule execute the full vector counts with every firing enabled?
- Has occupancy been computed after **every step** including initial tokens?
- Is capacity sized for a specific schedule or worst-case across a schedule set?
- Are concurrent actors or multiple instances increasing in-flight tokens?
- Have payload sizes and memory outside FIFOs been counted?
- Can bounded queues cause deadlock, starvation, or higher latency?
- Does the scheduler stick to the analyzed schedule, or can it choose another order?
- Are there metrics and tests for queue full, slow consumer, and actor failure?

Buffer size in SDF is the outcome of **token rates, repetition vector, and firing schedule**. Balance equations determine how many times each actor must run; the schedule determines where tokens accumulate and how high they peak. Only by checking occupancy at every step, accounting for initial tokens and execution constraints, can we choose well-founded capacities for a pipeline.
