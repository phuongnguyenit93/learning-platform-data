# Building a Periodic Execution Schedule

## Learning Objectives

After this lesson, learners can:

- Explain the **Synchronous Dataflow (SDF)** model: each activation of an actor consumes and produces fixed numbers of tokens on each edge.
- Formulate rate balance equations (*balance equations*) and compute the **repetition vector** to know how many times each actor must run in a cycle.
- Distinguish an admissible schedule (*admissible schedule*) from a periodic schedule (*periodic schedule*) that can repeat without altering token states at cycle boundaries.
- Simulate token counts on each channel as actors fire, thereby calculating maximum buffer capacity and comparing different schedules.
- Detect infeasible schedules, missing initial tokens, deadlocks, and the difference between rate consistency and progress capability.
- Design static execution schedules, repeating schedules, and ways to bring schedules into runtimes with bounded buffers.
- Recognize the limits of SDF when rates depend on data, conditional branches, or asynchronous tasks with varying durations.

In **Dataflow Programming**, a graph describes actors and data-transfer channels. An important question when operating the graph is: **how many times and in what order must each actor run so the network processes a complete data cycle?** The **Synchronous Dataflow (SDF)** model helps answer this question when each actor's consumed and produced token counts are fixed per activation. From those rates, we compute the required firing counts of each actor, build an execution schedule, and analyze buffer usage.

The word "synchronous" in SDF refers to **the known numbers of tokens consumed/produced at each firing**, not that all actors must run at the same time or on a global clock pulse. Actors can execute asynchronously; the schedule merely specifies a valid ordering among firings.

## 1. Actors, Channels, and Fixed Token Rates

An SDF graph consists of:

- **Actor:** a processing unit; each firing performs a deterministic transformation.
- **Channel:** a unidirectional FIFO connecting the output of one actor to the input of another.
- **Production rate (p):** number of tokens an actor emits onto a channel in one firing.
- **Consumption rate (c):** number of tokens an actor takes from a channel in one firing.
- **Initial tokens (d):** number of tokens present on a channel before the schedule starts; often important for graphs with feedback cycles.

For example, actor `A` produces 2 tokens each time, while actor `B` consumes 3 tokens each time on the channel connecting A to B:

```mermaid
flowchart LR
    A["Actor A\nproduce 2"] -->|"FIFO channel"| B["Actor B\nconsume 3"]
```

`B` can fire only when the channel has at least 3 tokens. After `B` runs, the token count decreases by 3. `A` can fire independently of `B` when it has no input dependencies, though the remaining token count in the channel will vary with the schedule.

### 1.1. A Firing Is an Atomic Step at the Model Level

To analyze schedules, we treat a firing as one logical step:

1. Check that every input channel has enough tokens according to the consumption rate.
2. Consume the required number of tokens from the inputs.
3. Perform the actor's processing.
4. Produce the fixed numbers of tokens onto the output channels.

In the classical SDF model, token counts at each input/output do not vary with payload values. An actor may compute complex values, but **the numbers of tokens consumed and emitted** per firing are known in advance.

### 1.2. Firing Schedules and Markings

A **Schedule** is a sequence of actor names, where each name denotes one firing. A **Marking** is the number of tokens currently present on all channels at a point in time.

Example:

```text
Initial marking: A-B = 0
Schedule: A, A, B

After A run 1: A-B = 2
After A run 2: A-B = 4
After B:       A-B = 1
```

An actor can only be placed into the schedule at a point where all input channels have enough tokens. A schedule violating this condition is **inadmissible**.

## 2. Rate Balance Equations

In a complete processing cycle, the number of tokens an actor writes to a channel must equal the number of tokens the actor receives from that channel, if we want the marking at cycle boundaries to return to its starting state.

Consider channel `e` from actor `A` to actor `B`:

- `A` produces `p` tokens per firing.
- `B` consumes `c` tokens per firing.
- `q_A`, `q_B` are the numbers of times `A` and `B` must fire in a cycle, respectively.

Balance equation:

\[
q_A p = q_B c
\]

In general, for each channel `e` connecting `u` to `v`:

\[
q_u p_e = q_v c_e
\]

The vector of firing counts:

\[
q = (q_1,q_2,\ldots,q_n)
\]

is called the **repetition vector**. We need to find a positive integer vector satisfying all balance equations. Typically we choose the smallest positive integer vector, meaning the elements have a greatest common divisor of 1.

### 2.1. Two-Actor Example

Actor `A` produces 2 tokens, actor `B` consumes 3 tokens on channel `A → B`:

\[
2q_A = 3q_B
\]

Smallest positive integer solution:

\[
q_A=3,\quad q_B=2
\]

Thus, in one complete cycle, `A` fires 3 times and `B` fires 2 times. Total tokens produced is `3 × 2 = 6`, equal to tokens consumed `2 × 3 = 6`.

The schedule `A, A, A, B, B` is feasible from an initial marking of 0: after three runs of A, the channel has 6 tokens; two runs of B successively consume 3 tokens and finish with 0 tokens.

### 2.2. Three-Actor Example and Repetition Vector

Consider the graph:

```mermaid
flowchart LR
    A["A"] -->|"produce 2"| AB["A-B"]
    AB -->|"consume 3"| B["B"]
    B -->|"produce 2"| BC["B-C"]
    BC -->|"consume 1"| C["C"]
```

Balance equations:

\[
2q_A = 3q_B
\]

\[
2q_B = q_C
\]

From the first equation, choose `q_A = 3`, `q_B = 2`. Substituting into the second equation, `q_C = 4`. The smallest repetition vector is:

\[
q=(q_A,q_B,q_C)=(3,2,4)
\]

One cycle requires 3 firings of A, 2 firings of B, and 4 firings of C. Total number of firings is `3 + 2 + 4 = 9`.

### 2.3. Finding the Repetition Vector for Many Channels

All equations can be represented by the topology/incidence matrix:

\[
\Gamma q = 0
\]

Each column corresponds to an actor; each row corresponds to a channel. For a channel from `u` to `v`, the row has coefficient `+p_e` in column `u`, `-c_e` in column `v`, and 0 elsewhere. Then the row equation is `q_u p_e - q_v c_e = 0`.

Computation procedure:

1. List actors, channels, production rates, and consumption rates.
2. Write one balance equation per channel.
3. Solve the linear system over rational numbers or ratios.
4. If a positive solution exists, multiply by the least common multiple to obtain integers.
5. Divide elements by the greatest common divisor to normalize the repetition vector.
6. If constraints contradict, no common positive repetition vector exists for the network under the declared rates.

**Note:** Having a balanced solution is a condition for token count consistency, but **does not prove the network can make progress from the initial marking**. Graphs with cycles can deadlock if initial tokens are missing or if every actor is waiting for data.

## 3. From Repetition Vector to Execution Schedule

The repetition vector only tells **how many times each actor must fire** in a cycle. It does not specify the firing order. A valid schedule must satisfy two conditions:

- The total number of occurrences of actor `i` equals `q_i` in the cycle.
- Each time an actor fires, every input channel has enough tokens to consume.

For the three-actor graph above, one valid schedule is:

```text
A, A, A, B, B, C, C, C, C
```

But this is not the only valid schedule. We can interleave actors to reduce the number of tokens stored in buffers.

### 3.1. First Schedule: Producer Runs First

| Step | Actor firing | A-B tokens after step | B-C tokens after step |
| ---: | --- | ---: | ---: |
| 0 | Initial | 0 | 0 |
| 1 | A | 2 | 0 |
| 2 | A | 4 | 0 |
| 3 | A | 6 | 0 |
| 4 | B | 3 | 2 |
| 5 | B | 0 | 4 |
| 6 | C | 0 | 3 |
| 7 | C | 0 | 2 |
| 8 | C | 0 | 1 |
| 9 | C | 0 | 0 |

This schedule is feasible and completes the exact repetition vector. Peak capacity of channel A-B is 6 tokens, and channel B-C is 4 tokens.

### 3.2. Second Schedule: Interleaving Producer and Consumer

Another schedule:

```text
A, A, B, C, C, A, B, C, C
```

| Step | Actor firing | A-B tokens after step | B-C tokens after step |
| ---: | --- | ---: | ---: |
| 0 | Initial | 0 | 0 |
| 1 | A | 2 | 0 |
| 2 | A | 4 | 0 |
| 3 | B | 1 | 2 |
| 4 | C | 1 | 1 |
| 5 | C | 1 | 0 |
| 6 | A | 3 | 0 |
| 7 | B | 0 | 2 |
| 8 | C | 0 | 1 |
| 9 | C | 0 | 0 |

The second schedule also has 3 runs of A, 2 runs of B, and 4 runs of C, yet peak capacity drops to 4 tokens on A-B and 2 tokens on B-C.

**The logical results of the actors do not change** if the actors are deterministic and receive the same token sequence in the right order. Firing order can change the number of temporary tokens in buffers and therefore change memory requirements.

### 3.3. Admissible Schedule and Periodic Schedule

- **Admissible schedule:** every firing in the sequence has enough input tokens and obeys production/consumption rates.
- **Periodic schedule:** an admissible schedule executing the exact repetition vector and returning the network marking to its initial state at the end of the cycle, so the firing sequence can repeat.

For the DAG example above, both schedules start and end with marking `(A-B=0, B-C=0)`. Therefore the schedules can repeat. For networks with cycles, the initial marking may contain delay tokens; a periodic schedule must return the network to **the exact initial marking**, not necessarily all channels empty.

The word "periodic" here refers to **the firing cycle of the graph**. It does not guarantee that the cycle takes exactly 10 ms, 1 second, or a fixed duration. Actual duration also depends on actor execution times, I/O, scheduler, and resources.

## 4. Static Scheduling and Buffer Optimization

Once the repetition vector and firing schedule are determined in advance, the runtime can use a **static schedule**: execute the compiled/verified actor sequence, then repeat that sequence for each data cycle.

Benefits:

- No need to re-decide which actor is ready at each step if the schedule is already proven valid.
- Firing counts and token quantities on each channel can be predicted.
- Buffers can be pre-allocated, reducing dynamic allocation overhead.
- Easier analysis of real-time timing, memory, and workload distribution in systems with stable rates.

Trade-offs:

- Static schedules are less flexible when conditional branches or token rates vary by payload.
- Slow-running actors or fluctuating I/O can force subsequent steps to wait.
- A buffer-optimal schedule is not necessarily optimal for throughput or latency.
- When rate or topology configuration changes, the repetition vector and schedule must be recomputed/re-verified.

### 4.1. Computing Peak Capacity of a Channel

For a channel `e`, let `M_e(k)` be the token count after `k` firings in the schedule. Starting with `d_e` initial tokens, when the producer actor fires we add `p_e`, and when the consumer fires we subtract `c_e`:

\[
M_e(k+1)=M_e(k)+\Delta_e(k)
\]

Where `Δ` is the tokens produced minus tokens consumed at the corresponding step. The minimum capacity to execute a schedule without buffer overflow is:

\[
B_e=\max_k M_e(k)
\]

With the first schedule, `B_AB=6`, `B_BC=4`. With the second schedule, `B_AB=4`, `B_BC=2`. Thus **the same repetition vector can have multiple schedules with different buffer requirements**.

In real systems, one must add metadata overhead, variable-sized token payloads, alignment, actor scratch memory, and I/O buffers. The formula above only computes **logical token counts** of SDF channels.

### 4.2. Choosing a Schedule by Objective

| Objective | Scheduling criterion |
| --- | --- |
| Reduce memory | Minimize total or peak tokens waiting on channels |
| Increase throughput | Keep necessary actors busy, avoid needless waiting, and utilize resources |
| Reduce latency | Run critical consumers early as soon as enough tokens exist |
| Load balancing | Distribute actors across available CPUs, I/O, and workers |
| Real-time | Guarantee deadlines, firing durations, and buffer bounds |

A schedule with the smallest buffers might force actors to run nearly sequentially; a schedule exploiting maximum parallelism might hold many tokens simultaneously. Therefore, schedule optimization is typically a multi-objective constrained problem, with no single best firing sequence for all cases.

## 5. Cyclic Graphs: Initial Tokens and Deadlock

In a DAG, sources can emit tokens to activate downstream actors. In a cyclic graph, every actor might be waiting for tokens from another actor. **Initial tokens** create delays or initial states for cycles.

```mermaid
flowchart LR
    A["Actor A\nconsume 1, produce 1"] --> B["Actor B\nconsume 1, produce 1"]
    B --> A
    D["Initial token"] -.-> A
```

If both actors need a token from their input channel before emitting a token onto the remaining channel, and both channels are initially empty, the network deadlocks right at the start. Adding an initial token can allow one actor to fire, opening the way for the next actor.

### 5.1. Balance Does Not Guarantee Deadlock-Freedom

Balance equations only consider the numbers of tokens produced and consumed over a cycle. They do not answer:

- Can any actor fire from the initial marking?
- Can firings be ordered to execute the full repetition vector?
- After running some actors, does a state occur where all remaining actors lack tokens?
- Are initial tokens enough to start and sustain the cycle?

Therefore, one must check for an **admissible schedule** given the specific initial marking. If no valid schedule can be found, the network may need additional initial tokens or changes to structure/production-consumption rates.

### 5.2. Example of a Schedule with Delay

A channel in a feedback loop can start with `d=1` token. When an actor fires, it consumes that token and then emits a new token to maintain state for the next iteration. If a cycle consumes and produces equal amounts on every channel, the marking can return to its initial value after one repetition vector.

Initial tokens can represent:

- Initial state values of an iterative algorithm.
- A data sample already present before the pipeline starts.
- A delay of one or more steps in a digital/signal filter.
- A condition breaking a wait cycle so the first actor can run.

One should not add tokens merely to "make deadlock go away" without considering data semantics: an initial token with the wrong value can let a schedule run yet yield wrong business results.

## 6. Algorithm for Constructing a Periodic Schedule

For small SDF graphs, a schedule can be constructed by simulating marking:

1. Compute the repetition vector `q`.
2. Initialize token counts on each channel according to the initial marking.
3. Track the remaining firing counts needed for each actor in the cycle.
4. Pick an actor with remaining firings and sufficient tokens on all inputs.
5. Subtract consumption rates on inputs, add production rates on outputs.
6. Append the actor to the schedule and decrement its remaining count.
7. Repeat until every actor has fired the exact number of times in `q`.
8. Verify the final marking equals the initial marking if a periodic schedule is required.

If at some step no actor is eligible while remaining firings still exist, the algorithm has hit a dead end from an earlier choice or the initial marking permits no schedule. One can try another actor choice, use search/backtracking algorithms, or analyze initial tokens.

### 6.1. Pseudocode

```text
remaining[actor] = repetitionVector[actor]
tokens[channel] = initialTokens[channel]
schedule = []

while exists actor with remaining[actor] > 0:
    candidates = actors where:
        remaining[actor] > 0
        and every input channel has enough tokens

    if candidates is empty:
        report "no admissible firing from this marking"

    choose actor from candidates
    consume required tokens from input channels
    produce fixed-rate tokens on output channels
    remaining[actor] -= 1
    schedule.append(actor)

verify final marking == initial marking
verify each actor fired exactly repetitionVector[actor] times
```

Choosing an actor from `candidates` can rely on heuristics: minimizing buffers, prioritizing actors on the critical path, prioritizing consumers to free channels, or balancing resources. Each choice can produce a different valid schedule and different buffer capacity.

### 6.2. Java 17: Simulating Two Schedules and Token Counts

The example below simulates the A-B-C graph from section 2. Actor A emits 2 tokens, B takes 3 tokens and emits 2 tokens, and C takes 1 token. The goal is to check schedule feasibility and compute peak buffers, not to simulate payloads.

```java
import java.util.List;

public class SdfScheduleDemo {
    record Result(int peakAB, int peakBC, int finalAB, int finalBC) {}

    static Result simulate(List<String> schedule) {
        int ab = 0;
        int bc = 0;
        int peakAB = 0;
        int peakBC = 0;

        for (String actor : schedule) {
            switch (actor) {
                case "A" -> {
                    ab += 2;
                    peakAB = Math.max(peakAB, ab);
                }
                case "B" -> {
                    if (ab < 3) {
                        throw new IllegalStateException("B needs 3 tokens on A-B");
                    }
                    ab -= 3;
                    bc += 2;
                    peakBC = Math.max(peakBC, bc);
                }
                case "C" -> {
                    if (bc < 1) {
                        throw new IllegalStateException("C needs 1 token on B-C");
                    }
                    bc -= 1;
                }
                default -> throw new IllegalArgumentException("Unknown actor: " + actor);
            }
        }

        return new Result(peakAB, peakBC, ab, bc);
    }

    static void print(String name, List<String> schedule) {
        Result result = simulate(schedule);
        System.out.printf(
            "%s: peak A-B=%d, peak B-C=%d, final=(%d,%d)%n",
            name, result.peakAB(), result.peakBC(),
            result.finalAB(), result.finalBC()
        );
        if (result.finalAB() != 0 || result.finalBC() != 0) {
            throw new IllegalStateException("Schedule did not restore initial marking");
        }
    }

    public static void main(String[] args) {
        List<String> producerFirst = List.of(
            "A", "A", "A", "B", "B", "C", "C", "C", "C"
        );
        List<String> interleaved = List.of(
            "A", "A", "B", "C", "C", "A", "B", "C", "C"
        );

        print("producer-first", producerFirst);
        print("interleaved", interleaved);
    }
}
```

Run with JDK 17 or later:

```bash
javac SdfScheduleDemo.java
java SdfScheduleDemo
```

Output:

```text
producer-first: peak A-B=6, peak B-C=4, final=(0,0)
interleaved: peak A-B=4, peak B-C=2, final=(0,0)
```

Both schedules have the same firing counts `(3,2,4)` and the same final marking, but the interleaved schedule needs smaller buffers. In a real runtime, choosing a schedule must also consider actor times, CPU, I/O, parallel execution capability, and payload sizes.

## 7. From Periodic Schedule to Runtime Deployment

Once a schedule exists, the runtime can execute along two directions:

- **Static/sequential schedule:** a single thread runs the exact computed actor sequence; this approach makes buffers predictable and does not require coordinating ready actors at each step.
- **Parallel schedule:** the runtime concurrently runs firings without conflicting dependencies while preserving token conditions and firing counts. Channels and state must be managed safely across workers.

A periodic schedule usually describes a **logical** cycle. The runtime can repeat the cycle many times for continuously arriving data. If actors have varying execution times, actual cycles are not necessarily separated by the same duration.

### 7.1. Firing Counts Are Not Thread Counts

Repetition vector `(3,2,4)` means A fires 3 times, B 2 times, and C 4 times in one cycle. It does **not** mean creating 3 threads for A, 2 threads for B, and 4 threads for C. One actor instance can fire multiple times on the same thread; multiple different actors can be scheduled onto a shared worker pool.

### 7.2. Parallel Scheduling and Resource Limits

If two actors simultaneously have enough tokens and do not contend over state, the runtime can run them concurrently. However, one must guarantee:

- A token is not consumed by two firings outside the contract.
- Emitted tokens appear only when the corresponding firing completes according to actor semantics.
- Buffers have enough space or a wait/backpressure mechanism exists.
- Actors do not concurrently mutate shared payloads causing data races.
- The schedule still executes the full repetition vector and keeps the marking right at cycle boundaries.

In the A-B-C example, A and C have no direct dependency edge, yet C needs tokens from B. Thus one cannot simply look at actor names to conclude they always run concurrently; one must inspect the marking at that moment.

### 7.3. Cycle Time and Throughput

If actor `i` has firing time `t_i`, the total work of an ideal sequential cycle is:

\[
T_{seq}=\sum_i q_i t_i
\]

If firings can run in parallel, cycle time may be lower, but is constrained by dependency paths, resources, and contention. The repetition vector indicates firing workload per cycle, and does not by itself determine an optimal parallel schedule.

With continuous sources and sinks, long-term throughput also depends on the fastest completable cycle, wait times, backpressure, and instance counts. One should not infer throughput solely from actor counts or the repetition vector.

## 8. When SDF Is No Longer Enough: Dynamic Rates and Extended Models

SDF fits when production/consumption rates are fixed per firing. Some applications have token counts depending on payload or state:

- Actor `Filter` may emit 0 or 1 token depending on a condition.
- Actor `Parser` may produce varying numbers of records depending on content size.
- Actor `Batch` may wait until enough elements arrive or a batch-close signal is received.
- An `if/else` branch activates only one of multiple paths.

In these cases, a static repetition vector may fail to describe firing counts and token amounts across every cycle. Extended models commonly used include:

| Model | Characteristics | When appropriate |
| --- | --- | --- |
| **SDF** | Fixed rate for every actor firing | DSP, pipelines with deterministic data cadence |
| **Cyclo-static Dataflow (CSDF)** | Rates vary along a fixed phase cycle of the actor | Consumption/production patterns repeating by phase |
| **Parameterized/Scenario-aware SDF** | Schedule or rates depend on chosen parameters/scenarios | Operational configurations with a set of known modes |
| **Dynamic Dataflow** | Token counts depend on data or runtime conditions | Parsers, filters, unpredictable data-driven branches |

One should not force a payload-dependent-rate pipeline into SDF merely by taking average rates. Doing so can produce infeasible schedules when encountering edge cases.

## 9. Common Design Mistakes

| Mistake | Consequence | How to check/fix |
| --- | --- | --- |
| Not writing balance equations | Token counts grow/shrink across each cycle | Compute repetition vector for every channel |
| Having a balanced solution without checking marking | Schedule can deadlock right at startup | Simulate admissible firings from initial tokens |
| Selecting an actor without enough tokens | Invalid schedule | Check consumption rates on all inputs before firing |
| Not computing peak buffers | Memory overflow or blocked queues | Simulate marking through schedule and take per-channel max |
| Confusing logical cycle with fixed duration | Wrong deadline/throughput estimates | Measure actor times and analyze critical path/resources |
| Using SDF for payload-dependent rates | Static schedule does not reflect actual data | Choose CSDF, scenario-aware, or dynamic dataflow |
| Assuming the lowest-buffer schedule is also the fastest | Saves memory but increases waiting/reduces parallelism | Evaluate multiple objectives together |
| Ignoring mid-cycle failures | State/checkpoints can become inconsistent | Define checkpointing, replay, and marking recovery points |

## 10. Process for Building a Periodic Schedule

When designing an SDF network, follow this sequence:

1. **Draw the graph:** identify actors, channels, data directions, and where cycles exist.
2. **Assign rates:** for each edge, record tokens produced by the producer and taken by the consumer in one firing.
3. **Compute the repetition vector:** solve the balance equations, normalizing to the smallest positive integer vector.
4. **Determine initial marking:** record initial token counts on each channel, especially for feedback cycles.
5. **Build an admissible schedule:** at each step choose an actor with remaining turns and enough tokens on all inputs.
6. **Verify the cycle:** ensure every actor fires the full number of times and the final marking equals the initial marking.
7. **Measure buffers:** calculate peak tokens on each channel; compare schedules to balance memory and parallelism.
8. **Deploy and observe:** monitor firing counts, queue depths, blocked actors, throughput, and cycle time.
9. **Re-check on changes:** any change in rates, topology, or initial tokens can invalidate the old repetition vector/schedule.

## 11. Practice Exercises

### Exercise 1: Computing the Repetition Vector

A graph has two actors:

- A produces 4 tokens per firing onto channel A-B.
- B consumes 6 tokens per firing from channel A-B.

Write the balance equation and find the smallest positive integer repetition vector. In one cycle, what is the total number of tokens produced and consumed?

### Exercise 2: Checking Schedule and Peak Buffer

Given the A-B-C graph in Section 2 with repetition vector `(3,2,4)`:

- A produces 2 tokens onto A-B.
- B consumes 3 tokens from A-B and produces 2 tokens onto B-C.
- C consumes 1 token from B-C.

1. Check whether the schedule `A, B, A, C, A, B, C, C, C` is admissible.
2. Calculate the peak buffers of A-B and B-C if the schedule is valid.
3. Compare with the schedule `A, A, B, C, C, A, B, C, C`.

### Exercise 3: Initial Tokens and Deadlock

A cycle consists of P and Q; P reads one token from Q then emits one token to Q, and Q does the same. Initially both channels are empty.

1. Can any actor fire?
2. How can adding one initial token to channel Q→P help?
3. Why is a balanced repetition vector not enough to prove the cycle is deadlock-free?

### Exercise 4: Choosing a Model

An event-filtering actor only emits a token when `temperature > 80`; otherwise, it emits no token. Production rate depends on payload value. Can basic SDF accurately describe this actor with a single fixed rate? Propose a more suitable model.

### Reference Answers

- **Exercise 1:** `4q_A = 6q_B`, simplified to `2q_A = 3q_B`, smallest repetition vector `(q_A,q_B)=(3,2)`. Total tokens produced/consumed in the cycle are `3×4 = 2×6 = 12`.
- **Exercise 2:** The schedule is inadmissible: after the first `A`, A-B has 2 tokens, whereas `B` needs 3 tokens so the second firing in the schedule is blocked. The reference schedule `A,A,B,C,C,A,B,C,C` is admissible and has peaks A-B=4, B-C=2. To check another schedule, simulate token counts after each firing and reject immediately at any step where an actor lacks inputs.
- **Exercise 3:** Initially P and Q are both waiting to read, so neither actor can fire. An initial token on Q→P allows P to start, emit a token to Q, and open progress. The repetition vector only balances total tokens over a cycle; it does not prove a firing path can begin from the current marking.
- **Exercise 4:** No. The output rate varies by payload (0 or 1), which is not a fixed production rate of basic SDF. One can use dynamic dataflow or a conditional/parameterized model if scenarios are finitely and clearly described.

## Summary

In SDF, **fixed production/consumption rates** enable formulating balance equations and computing the repetition vector: how many times each actor must fire in a cycle. From that vector, we build an admissible schedule, verify the final marking returns to the initial marking, and compute peak buffers. Multiple schedules can execute the same firing counts while requiring different buffer capacities, so schedule selection must balance memory, throughput, latency, and parallelism. For cyclic graphs, initial tokens and deadlock checks are essential conditions; for data-dependent rates, consider extended models instead of mechanically applying static SDF schedules.
