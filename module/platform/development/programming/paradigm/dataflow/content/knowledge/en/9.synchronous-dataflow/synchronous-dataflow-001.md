# Single Firing and Fixed Production and Consumption Rates in SDF

## 1. What Is a Firing in Synchronous Dataflow?

In **DATAFLOW_PROGRAMMING**, a program can be represented as a graph consisting of actors (processing nodes) and token-passing channels. An actor performs work when the required input data is available, then emits data onto its output channels. For a system with stable data rules, we can describe in advance how many tokens an actor will read and how many tokens it will produce each time it runs. That is the central idea of **Synchronous Dataflow (SDF)**.

In SDF, a single execution of an actor is called **a firing**. Each firing has a **predetermined, fixed, and token-value-independent** number of tokens consumed on each input edge and produced on each output edge. For example, the actor `Normalize` can always read 4 samples from its input edge and emit 4 normalized samples onto its output edge in each firing.

Key point to remember: **one firing does not necessarily correspond to one token**. A single firing can consume multiple tokens, produce multiple tokens, or have multiple input/output ports with their own rates. The word "synchronous" also does not mean all actors must run at the same time on the same clock tick. It refers to the predetermined, synchronized token rate rules, so the system can analyze and schedule execution.

```mermaid
flowchart LR
    A["Actor A\nPer firing: +2 tokens"] -->|"FIFO"| B["Actor B\nPer firing: −3 tokens"]
```

This lesson belongs to the **Synchronous Dataflow** chapter of the **DATAFLOW_PROGRAMMING** module, focusing on the meaning of a firing, fixed production/consumption rates, firing enablement conditions, and how to use balance equations to find an execution schedule.

After this lesson, you can:

- Read the token rate contract of each actor on each edge.
- Determine when a firing is eligible to execute.
- Formulate balance equations and find the repetition vector for an SDF graph.
- Check a firing schedule, remaining tokens on edges, and required buffer capacity.
- Recognize the limits of SDF when token rates are data-dependent or execution branches vary.

## 2. Actors, Edges, and Token Rate Contracts

An SDF graph has actors and directed edges. Each edge is typically a FIFO channel carrying tokens from a producing actor to a consuming actor. On an edge \(e:u\rightarrow v\), we declare:

- \(p_e\): the number of tokens the source actor \(u\) **produces** on edge `e` in one firing.
- \(c_e\): the number of tokens the destination actor \(v\) **consumes** on edge `e` in one firing.
- \(d_e\): the number of **initial** tokens already present on the edge before the network starts running.

The values \(p_e\) and \(c_e\) are predetermined non-negative integers; for edges participating in ordinary data transfer, the rates are usually positive integers. An actor can have multiple incoming and outgoing edges; each edge carries its own rate.

| Component | Example | Meaning |
|---|---|---|
| Actor `A` | Read samples and extract features | A processing unit that can be fired multiple times |
| Edge `A → B` | FIFO holding samples | Preserves the order in which tokens are written |
| Production rate | `A` generates 2 tokens per firing | Each time A runs, exactly 2 tokens are added to the edge |
| Consumption rate | `B` takes 3 tokens per firing | B can run only when the edge has at least 3 tokens |
| Initial tokens | Edge starts with 1 token | Can allow a cycle to begin operating |

Example of a block-processing actor:

```text
actor WindowFilter:
    input.samples:  consume 8 tokens per firing
    output.filtered: produce 8 tokens per firing

    fire():
        read 8 samples
        filter the samples
        write 8 filtered samples
```

This actor can run when the edge `input.samples` contains at least 8 tokens. After firing, it takes 8 input tokens and emits 8 output tokens. The number of output tokens is fixed even when sample values change; if an actor can drop individual samples based on content, it is no longer a simple SDF contract with an output rate of 8.

### 2.1. A Firing Is a Logical Action

In the model, a firing is treated as an action with deterministic effect: it consumes the exact declared number of tokens and produces the exact number of output tokens. When analyzing schedules, we usually view reading/writing tokens in a firing as one logical step. When implemented on real hardware, the computation takes runtime, and may be preempted by a scheduler or run in parallel with other actors as long as dependencies are not violated.

Therefore, the number of tokens per firing is a property of **data semantics**; the runtime of each firing is an execution/performance property. Two actors with fixed token rates can still have varying processing times across firings if computation cost is data-dependent, provided that does not alter the committed number of read/written tokens.

## 3. Conditions for a Firing to Be Allowed to Run

An actor can be activated only when **every required input edge has enough tokens according to that actor's consumption rate**. For actor \(v\) with input edge set \(In(v)\), the readiness condition can be written as:

\[
enabled(v)\iff \forall e\in In(v): tokens(e)\ge c_e.
\]

When a firing occurs:

1. Remove the first \(c_e\) tokens from each input edge `e`.
2. Perform the actor's computation.
3. Write \(p_f\) tokens onto each output edge `f`.

These steps describe a firing at the model level; the scheduling order among different actors can still vary as long as dependencies are satisfied. A source actor with no input edges can be activated according to the source's own rules. A sink actor with no output edges only consumes tokens and produces effects elsewhere.

Example of actor `B` consuming 3 tokens from `A → B`:

| Available tokens | Can B fire? | Reason |
|---:|---|---|
| 0 | No | No tokens available |
| 1 | No | Missing 2 tokens |
| 2 | No | Missing 1 token |
| 3 | Yes | Exact number of required tokens available |
| 5 | Yes | Can take 3 tokens; 2 remain |

If an actor has two input edges—for instance, `inputA` requires 2 tokens and `inputB` requires 1 token—if even one of the two edges lacks tokens, the firing is not yet allowed. Extra data from one edge cannot compensate for the other edge.

## 4. Multi-Actor, Multi-Rate SDF Example

Consider a linear network of three actors:

```mermaid
flowchart LR
    A["Actor A\nproduce 2"] -->|"e1: FIFO"| B["Actor B\nconsume 3\nproduce 1"]
    B -->|"e2: FIFO"| C["Actor C\nconsume 2"]
```

Rate contract:

| Actor | Input edge | Output edge |
|---|---|---|
| `A` | None | `e1`: produce 2 tokens/firing |
| `B` | `e1`: consume 3 tokens/firing | `e2`: produce 1 token/firing |
| `C` | `e2`: consume 2 tokens/firing | None |

Suppose both edges are initially empty. At first, only `A` can run. After one firing of `A`, edge `e1` has 2 tokens; `B` still cannot run because it needs 3. After a second firing of `A`, `e1` has 4 tokens, at which point `B` is eligible.

One valid firing schedule is:

```text
A, A, B, A, B, C
```

Tracking token counts after each firing:

| Step | Actor just fired | Tokens on `e1` after firing | Tokens on `e2` after firing |
|---:|---|---:|---:|
| 0 | Initial | 0 | 0 |
| 1 | A | 2 | 0 |
| 2 | A | 4 | 0 |
| 3 | B | 1 | 1 |
| 4 | A | 3 | 1 |
| 5 | B | 0 | 2 |
| 6 | C | 0 | 0 |

After this cycle, both edges return to their initial token count of 0. We ran `A` three times, `B` two times, and `C` one time. These execution counts form the basis for constructing the repetition vector in the next section.

## 5. Balance Equations and the Repetition Vector

In a steady repeating cycle, the number of tokens produced on each edge must equal the number of tokens consumed on that edge so that the token count at the end of the cycle returns to its initial level. For edge \(e:u\rightarrow v\):

\[
q_u\,p_e=q_v\,c_e,
\]

where:

- \(q_u\): the number of firings of source actor `u` in one cycle.
- \(q_v\): the number of firings of destination actor `v` in the cycle.
- \(p_e\): the number of tokens `u` produces on the edge in one firing.
- \(c_e\): the number of tokens `v` takes from the edge in one firing.

The system of equations for all edges is called the **balance equations**. The minimal positive integer solution (after normalization) is the **repetition vector**: it tells how many times each actor must fire in one repeating cycle.

### 5.1. Computing the Repetition Vector for the Example

For edge `e1: A → B`, actor A produces 2 tokens, actor B takes 3 tokens:

\[
2q_A=3q_B.
\]

For edge `e2: B → C`, actor B produces 1 token, actor C takes 2 tokens:

\[
q_B=2q_C.
\]

Choose the smallest positive integer solution:

\[
q_A=3,\qquad q_B=2,\qquad q_C=1.
\]

Therefore, the repetition vector in the order `(A, B, C)` is:

\[
q=(3,2,1).
\]

This matches the schedule in the previous section: in one cycle, A runs 3 times, B runs 2 times, and C runs 1 time. The total tokens on `e1` are `3 × 2 = 6` produced and `2 × 3 = 6` consumed. On `e2`, B produces `2 × 1 = 2` tokens and C consumes `1 × 2 = 2` tokens.

### 5.2. What the Repetition Vector Tells Us and What It Does Not

The repetition vector tells us the **ratio of firing counts** needed to balance token counts on edges after one cycle. By itself, it does not specify firing order, completion time, or minimum buffer capacity. A positive balance vector is a necessary condition for a consistent periodic schedule in the corresponding graph component, but we must still find a valid firing order given the initial token counts and readiness conditions.

If the system of equations has no suitable positive solution, the graph has no balanced repetition vector for the desired cycle. In that case, if a fixed set of firings is repeated, the token count on at least one edge will grow or shrink across cycles instead of returning to its initial level.

## 6. Static Firing Schedules and Buffer Usage

After finding the repetition vector, we need to choose a firing order such that each actor runs only when it has enough tokens. A cycle containing the exact firing counts in the vector is called a **periodic schedule**. The schedule can be computed in advance and repeated if the SDF assumptions do not change.

For the example above, both of the following schedules are valid:

```text
Schedule 1: A, A, B, A, B, C
Schedule 2: A, A, A, B, B, C
```

Tracking token counts shows that different orders lead to different buffer requirements:

| Schedule | Max tokens on `e1` | Max tokens on `e2` | Notes |
|---|---:|---:|---|
| `A A B A B C` | 4 | 2 | Can keep buffer `e1` smaller |
| `A A A B B C` | 6 | 2 | A finishes all runs before B consumes, so `e1` backlog is larger |

If buffer `e1` can hold only 4 tokens, Schedule 1 fits, whereas Schedule 2 requires more space. In the ideal SDF model, channels are not bounded by capacity; when implemented in RAM, choosing a good schedule reduces the memory that must be allocated.

### 6.1. Computing Token Count for Each Schedule Prefix

For an edge `e` with `d_e` initial tokens, after a schedule prefix containing `n_u` firings of producer `u` and `n_v` firings of consumer `v`, the remaining token count is:

\[
B_e=d_e+n_u p_e-n_v c_e.
\]

For the schedule to be valid, the token count after each step must be non-negative, and an actor can fire only when it already has enough tokens to consume. The capacity required for a specific schedule is the maximum value of \(B_e\) over all prefixes:

\[
Capacity_e\ge\max_{prefix} B_e.
\]

This is the capacity for **a specific schedule and implementation**. Another schedule may require a larger or smaller buffer. If multiple actors run concurrently, reserved tokens, tokens in transit, or tokens held inside workers must also be accounted for depending on how the runtime defines buffers.

### 6.2. Simulating a Firing Schedule in Java

The Java 17 snippet below simulates the exact schedule `A, A, B, A, B, C`. Each actor updates token counts on edges according to its declared rates; the `consume` method rejects a firing if the edge does not yet have enough tokens.

```java
public class SdfScheduleDemo {
    static final class Channel {
        int tokens;

        void produce(int count) {
            tokens += count;
        }

        void consume(int count) {
            if (tokens < count) {
                throw new IllegalStateException("Not enough input tokens");
            }
            tokens -= count;
        }
    }

    public static void main(String[] args) {
        Channel e1 = new Channel();
        Channel e2 = new Channel();
        int maxE1 = 0;
        int maxE2 = 0;
        String[] schedule = {"A", "A", "B", "A", "B", "C"};

        for (int i = 0; i < schedule.length; i++) {
            switch (schedule[i]) {
                case "A" -> e1.produce(2);          // A: produce 2 on e1
                case "B" -> {
                    e1.consume(3);                  // B: consume 3 from e1
                    e2.produce(1);                  // B: produce 1 on e2
                }
                case "C" -> e2.consume(2);          // C: consume 2 from e2
                default -> throw new IllegalArgumentException(schedule[i]);
            }

            maxE1 = Math.max(maxE1, e1.tokens);
            maxE2 = Math.max(maxE2, e2.tokens);
            System.out.printf("%d: %s -> e1=%d, e2=%d%n",
                    i + 1, schedule[i], e1.tokens, e2.tokens);
        }

        if (e1.tokens != 0 || e2.tokens != 0) {
            throw new IllegalStateException("Cycle did not restore initial marking");
        }
        System.out.printf("Peak buffers: e1=%d, e2=%d%n", maxE1, maxE2);
    }
}
```

Save as `SdfScheduleDemo.java`, then run:

```bash
javac SdfScheduleDemo.java
java SdfScheduleDemo
```

The final output confirms both edges return to 0 tokens and the peak buffer levels are `e1=4`, `e2=2`. This is a small simulator for **one chosen schedule**; it does not automatically find the repetition vector, generate schedules, or simulate multiple actors running in parallel.

## 7. Initial Tokens and Cyclic Graphs

SDF graphs can contain cycles. With cycles, the number of initial tokens on edges (also called **delay/initial marking** in many models) affects which actor can run first.

```mermaid
flowchart LR
    A["Actor A"] -->|"e1: produce 1 / consume 1"| B["Actor B"]
    B -->|"e2: produce 1 / consume 1; 1 initial token"| A
```

In the two-actor example, if `A` runs only when it has a token from `B`, and `B` runs only when it has a token from `A`, and both edges are initially empty, neither actor is eligible to fire. The network deadlocks before it can produce the first piece of data. If edge `e2` already has one initial token, `A` can run, emit a token to `B`, and then B continues producing a token for the next iteration.

Initial tokens can represent the starting state of a loop, such as an accumulator value of `0` or a delay sample in a signal filter. They do not change the production/consumption rate per firing, but they change the **initial marking** and the executable schedules.

A balanced repetition vector does not prove that the network can run from every marking. We must check whether a valid schedule exists starting from the initial token counts and whether deadlock occurs before completing the cycle.

## 8. Does SDF Determine Timing and Output Order?

SDF fixes the number of tokens read/written, but does not assume every actor has the same processing time. Estimated execution times can be attached to each actor to analyze throughput and schedule according to resources. If runtime varies while the actor still obeys the token count per firing, the SDF data contract is preserved.

In a deterministic graph with sequential processes and FIFO channels, token order on each edge is preserved. However, **global ordering across independent branches** can vary depending on the execution schedule. If branches merge, there must be a deterministic data-merging contract; one must not rely on arrival time to pair tokens if doing so makes the result depend on the scheduler.

### 8.1. Distinguishing Synchronicity from Lockstep Execution

A static schedule such as `A A B A B C` does not require A, B, and C to run simultaneously. The runtime can execute actors sequentially, or group independent firings to run in parallel. What is mandatory is not violating token conditions or FIFO order. The word "synchronous" in SDF describes **predetermined token rates**, not a shared hardware clock or a barrier after every firing.

## 9. SDF vs. Dynamic Dataflow and Reactive Streams

SDF is suitable when each actor can declare the number of tokens it will read/write for each firing before processing data. If token counts depend on input values, a different model or an extended representation is needed.

| Characteristic | SDF | Dynamic Dataflow / Reactive Streams |
|---|---|---|
| Tokens per firing | Fixed and known in advance | Can depend on data or demand |
| Firing condition | Enough tokens per declared rate | Can depend on predicates, locks, windows, or runtime signals |
| Scheduling | Can find repetition vector and static schedule | Often requires deciding as data arrives |
| Buffers | Can be analyzed from schedule and rates | Depend on load, demand, and actual runtime state |
| Suitable use cases | DSP, sample-block processing, fixed-rate pipelines | Filter/flatMap changing element counts, event streams, async sources |

For example, a `Filter` actor receives 1 token and may emit 0 or 1 token depending on its value. The output rate is not fixed per firing, so it is not pure SDF. It can be modeled using an actor whose output is tagged `Keep/Drop` to maintain a fixed token count, or using a dynamic dataflow model. The choice depends on how the system wishes to represent control tokens and processing overhead.

Reactive Streams has `Subscription.request(n)` for downstream to regulate how many elements are emitted. Demand is a runtime signal, not a fixed SDF production rate. Fixed-rate SDF stages can be combined inside a larger pipeline, but the boundary between fixed-rate sections and dynamic stream sections must be clearly specified.

## 10. Extensions When Rates Change Periodically

Not every model with varying rates needs to switch to full dynamic dataflow. **Cyclo-Static Dataflow (CSDF)** allows an actor to have a repeating sequence of phases, each with its own production/consumption rate, where the rate sequence is known in advance. For example, an actor reads 1, 2, 1, 2 tokens across four phases and then repeats. Because the rate pattern is periodic, extended schedule analysis is still possible by treating phases as actor states.

Conversely, if an actor reads a number of tokens depending on the content of the token just received or makes unpredictable branching decisions, an appropriate dynamic model is required. The difference lies in whether **the rate pattern is known in advance and repeatable**, not simply whether rates are identical across every firing.

## 11. Designing SDF Actors and Checking Contracts

When defining an SDF actor, explicitly document:

1. Names and token types on each port.
2. Production rate on each output edge per firing.
3. Consumption rate on each input edge per firing.
4. Token initialization rules and initial state.
5. Whether the computation is deterministic and whether it changes token counts.
6. Estimated execution time, resources, and side effects if performance scheduling is needed.

A sample contract:

```text
Actor: BlockAverage
Input:  samples (int), consume 4 tokens / firing
Output: averages (double), produce 1 token / firing
State:  none
Function: emit arithmetic mean of the 4 consumed samples
```

With this contract, every firing always consumes 4 samples and produces 1 average value. If we want to handle a final block with fewer than 4 samples, we must define a policy: hold back and wait for more samples, emit a padded block, or emit an end-of-stream signal with explicit semantics. An actor cannot arbitrarily consume 1, 2, 3, or 4 tokens while keeping the same declared SDF contract.

### 11.1. Pre-Execution Checks

A graph-building tool or schedule-preparation pass can:

- validate that every edge has exact production and consumption rates;
- build the system of balance equations;
- find the smallest positive integer solution for the repetition vector;
- verify that firings in the schedule have enough tokens at each step;
- compute the maximum token count on each edge for the chosen schedule;
- inspect initial tokens, cycles, and potential deadlocks.

If an actor changes its rate after reading token values, the tool cannot rely on that fixed SDF contract for pre-scheduling. One must switch to an extended model or split the actor so the fixed-rate portion can be described separately.

## 12. Practice Exercises

**Exercise 1 — Firing Check.** Actor `A` produces 3 tokens per firing. Actor `B` takes 4 tokens per firing. If the edge is initially empty, can `B` run after one firing of `A`? After how many firings of `A` is `B` eligible? After `B` runs, how many tokens remain?

**Exercise 2 — Finding the Repetition Vector.** On edge `A → B`, A produces 2 tokens and B takes 3 tokens per firing. On edge `B → C`, B produces 1 token and C takes 2 tokens per firing. Write the balance equations and find the minimal repetition vector.

**Exercise 3 — Schedule Check.** With the network in Exercise 2 and both edges initially empty, check the schedule `A, A, B, A, B, C`. Calculate the maximum number of tokens on each edge. How much larger an `A → B` buffer does the schedule `A, A, A, B, B, C` require?

**Exercise 4 — Identifying SDF.** Actor `Filter` receives one token and emits a token only if the value is greater than 0. Is this pure SDF? Propose a representation so that the number of output tokens per firing is fixed.

**Exercise 5 — Cycles and Initial Tokens.** Two actors A and B both require one input token before running; A emits to B and B emits to A. If both edges are initially empty, what happens? How does one initial token on one edge change the execution condition?

### Suggested Answers

- **Exercise 1:** After one firing of A there are 3 tokens, so B cannot run yet. After two firings of A there are 6 tokens; B takes 4 and 2 tokens remain.
- **Exercise 2:** `2qA = 3qB`, `qB = 2qC`; the smallest positive integer solution is `q = (3, 2, 1)`.
- **Exercise 3:** The schedule is valid. Token counts on `A → B` are `2, 4, 1, 3, 0` respectively, so the buffer needs at least 4 tokens; on `B → C` they are `1, 2`, needing 2 tokens. The schedule `A,A,A,B,B,C` causes the first edge to reach 6 tokens, 2 more tokens.
- **Exercise 4:** Not pure SDF because the output token count depends on the value. One can always emit a `Result<Kept, Dropped>` token or a control token indicating keep/drop to keep the output rate at 1; if truly emitting no token, a dynamic model is required.
- **Exercise 5:** The network deadlocks because neither actor has a token to start. An initial token allows the actor at the receiving end to run, emit a token to the other actor, and start the cycle.

## 13. Summary

In SDF, **a firing** is one activation of an actor with fixed numbers of consumed and produced tokens on each edge. An actor can fire only when every input edge has enough tokens according to its consumption rate. The balance equations \(q_u p_e=q_v c_e\) help find the repetition vector, thereby determining how many times each actor must run in a cycle. A valid firing order determines the required buffers and can affect the network's ability to make progress.

When applying SDF in **DATAFLOW_PROGRAMMING**, keep token rates separate from runtime duration, specify initial tokens for cycles, verify schedules from the initial marking, and use a fixed-rate model only when actors do not change token counts based on data. For pipelines with variable rates or runtime demand, a dynamic model or an extended model such as CSDF is needed where appropriate.
