# Data Balance Equations on Each Edge

In **Synchronous Dataflow (SDF)**, a program is represented by actors (tasks) connected via token-carrying edges. Each time an actor executes (*firing*), it consumes and produces a **predetermined, fixed** number of tokens on each corresponding edge.

Because the number of tokens per firing is fixed, we can write an equation for each edge to determine how many times each actor must fire in a processing cycle so that the amount of tokens produced balances the amount of tokens consumed. This system of equations shows whether the network is **consistent in data quantities** and provides the basis for static scheduling, buffer analysis, and executability checks.

This lesson belongs to the **Synchronous Dataflow** chapter of the `DATAFLOW_PROGRAMMING` module. The focus is on how to formulate balance equations, find the repetition vector, interpret the solution, and distinguish token consistency from network progress conditions.

## 1. Actors, Firings, Tokens, and Edges in SDF

An SDF graph can be represented by `G = (V, E)`:

- **Actor** (`v ∈ V`): a data-processing task. An actor can read from a source, filter, transform, aggregate, or write results.
- **Firing**: a single execution of an actor. Each firing adheres to the declared numbers of tokens consumed/emitted.
- **Token**: a unit of data transmitted across an edge; for example, a sensor sample, an integer, or a record.
- **Edge** (`e ∈ E`): a directed channel connecting a producer to a consumer.
- **Production rate** (`p_e`): the number of tokens the source actor produces on edge e in one firing.
- **Consumption rate** (`c_e`): the number of tokens the destination actor takes from edge e in one firing.

Example of a pipeline:

```mermaid
flowchart LR
    A["Actor A<br/>Source"] -->|"2 tokens / firing"| B["Actor B<br/>Transform"]
    B -->|"2 tokens / firing"| C["Actor C<br/>Sink"]
```

If A fires once, it writes exactly 2 tokens onto edge A → B. If B fires once, it must consume the exact specified number of tokens on each input edge and produce the exact specified number of tokens on each output edge.

**Synchronous** here refers to the fixed, predetermined nature of token production/consumption rates for each firing. It **does not mean all actors must run simultaneously on the same clock tick**. Actors can still be executed by the scheduler at different times, provided input tokens are sufficient and buffer constraints are satisfied.

## 2. Balance Equation on an Edge

Consider a directed edge from actor A to actor B:

- A produces `p` tokens per firing.
- B consumes `c` tokens per firing.
- In one repeating cycle of the whole network, A fires `q_A` times and B fires `q_B` times.

Total number of tokens A produces in the cycle:

~~~text
produced = qA * p
~~~

Total number of tokens B consumes in the cycle:

~~~text
consumed = qB * c
~~~

For the token count not to have a net increase or decrease after a steady cycle:

~~~text
qA * p = qB * c
~~~

This is the **data balance equation** on edge A → B.

It can be rewritten as:

~~~text
qA / qB = c / p
~~~

The ratio of firing counts of the two actors is determined by the ratio of tokens the consumer needs to the tokens the producer emits. If A produces few tokens per firing while B consumes many tokens, A must fire more times in a cycle.

### Simple Example

A produces 2 tokens per firing; B consumes 3 tokens per firing:

~~~text
2qA = 3qB
~~~

A smallest positive integer solution is:

~~~text
qA = 3, qB = 2
~~~

After one cycle:

- A fires 3 times, producing 3 x 2 = 6 tokens.
- B fires 2 times, consuming 2 x 3 = 6 tokens.

The amounts of tokens produced and consumed are equal. If A fires only once while B fires once, A produces 2 tokens whereas B needs 3; B does not have enough data to fire and is short by one token relative to the balance ratio.

## 3. What Is a Repetition Vector?

In a graph with multiple actors, we form one equation for **each edge**. The firing counts of all actors are collected into a vector:

~~~text
q = [q1, q2, ..., qn]^T
~~~

A vector q satisfying all balance equations is called a **repetition vector**. Each component q_i tells how many times actor i needs to fire in one repeating cycle of the graph.

Usually we find the **smallest positive integer** solution to obtain the fundamental repeating cycle. Multiplying the entire vector by the same positive integer yields a larger cycle that still preserves the balance ratio.

A finite, positive repetition vector for all actors is an important condition for an SDF graph to be periodically schedulable with finite firing counts. If the system of equations has no suitable non-zero positive solution, the graph is inconsistent under the declared rates.

### Matrix Form for Larger Graphs

With m edges and n actors, the equations can be arranged into an m x n balance matrix Gamma. In the row corresponding to edge e from u to v, place coefficient +p_e in column u and -c_e in column v; columns for unrelated actors receive 0. Then:

~~~text
Gamma * q = 0
~~~

Each row remains an individual equation for one edge. If there are multiple parallel edges between the same two actors, each edge creates a row and all rows must be satisfied. In practice, one can solve the system over rational numbers and multiply by the least common multiple to obtain the minimal positive integer vector; finally divide the components by their greatest common divisor if normalization is needed.

## 4. Solving the Balance System on a Graph

Consider three actors A, B, and C:

- A produces **2 tokens** on edge A → B per firing.
- B consumes **3 tokens** on edge A → B per firing.
- B produces **2 tokens** on edge B → C per firing.
- C consumes **1 token** on edge B → C per firing.

```mermaid
flowchart LR
    A["A"] -->|"A produces 2 / B consumes 3"| B["B"]
    B -->|"B produces 2 / C consumes 1"| C["C"]
```

Two edges yield two equations:

**Edge A → B**

~~~text
2qA = 3qB
~~~

**Edge B → C**

~~~text
2qB = qC
~~~

From the first equation:

~~~text
qA = (3 / 2) * qB
~~~

For qA to be an integer, we can choose qB = 2, giving qA = 3. Substituting into the second equation:

~~~text
qC = 2 * qB = 4
~~~

Thus the minimal positive integer repetition vector is:

~~~text
q = [3, 2, 4]^T
~~~

| Actor | Firing count | Total tokens produced/consumed involved |
|---|---:|---|
| A | 3 | Produces (3 × 2 = 6) tokens on A → B |
| B | 2 | Consumes (2 × 3 = 6) tokens from A → B; produces (2 × 2 = 4) tokens on B → C |
| C | 4 | Consumes (4 × 1 = 4) tokens from B → C |

Both edges are balanced after one cycle.

### Quick Verification Method

After finding the vector, substitute directly into **each edge**:

~~~text
q_source * p_e == q_sink * c_e
~~~

Do not check only one edge or one pair of actors. If two actors have multiple parallel edges, each edge may have different rates and creates a separate constraint. All constraints must be satisfied simultaneously.

## 5. Scheduling Firings from the Repetition Vector

The repetition vector tells **how many times** each actor must run in a cycle, but does not specify the execution order. The scheduler must select a valid schedule so that each actor fires only when it has enough input tokens.

For the A → B → C graph above, suppose both edges are initially empty. One valid schedule is:

```text
A, A, B, A, C, C, B, C, C
```

Count the firings:

- A: 3 times.
- B: 2 times.
- C: 4 times.

Check tokens on edge A → B:

1. A firing 1: 2 tokens available.
2. A firing 2: 4 tokens available.
3. B firing 1: consumes 3, 1 remains.
4. A firing 3: adds 2, total 3.
5. B firing 2: consumes 3, 0 remains.

Check edge B → C:

1. B firing 1: produces 2 tokens.
2. C fires twice: consumes all 2 tokens.
3. B firing 2: produces 2 tokens.
4. C fires twice: consumes all 2 tokens.

After the cycle, both edges return to the empty state. The schedule has executed the full repetition vector without any actor reading when short on tokens.

Another schedule may also be valid as long as readiness conditions are preserved. The repetition vector fixes firing counts, but does not necessarily fix a single order.

In the abstract model, a firing is activated only when **every input edge has enough tokens for the actor to consume**. The firing consumes those exact tokens and produces the declared numbers of tokens on the output edges. When simulating bounded buffers, one must also check whether output edges have enough space; this capacity condition can make a firing wait in a real implementation.

## 6. General Equation with Initial Tokens

In a cyclic graph, an edge can contain initial tokens (or delay tokens). Let:

- d_e: number of initial tokens on edge e.
- q_u: number of firings of producer u.
- p_e: number of tokens u produces per firing.
- q_v: number of firings of consumer v.
- c_e: number of tokens v consumes per firing.
- d'_e: number of tokens remaining after the cycle.

We have the quantity equation:

~~~text
d'_e = d_e + q_u * p_e - q_v * c_e
~~~

If the repeating cycle must return to the same marking, then:

~~~text
d'_e = d_e
~~~

Hence:

~~~text
q_u * p_e = q_v * c_e
~~~

Therefore, initial tokens affect **the ability to start firing and buffer states**, but do not change the repetition vector ratios of a periodic cycle returning to the same marking.

If designing a finite run where final outputs are allowed to leave remaining tokens, one must clearly define termination conditions and residual token counts; the periodic marking condition should not be applied mechanically.

## 7. Inconsistent Graphs: When Equations Contradict

A network can declare incompatible rates on its edges. For example, three actors forming a cycle:

- A produces 2 tokens for B; B consumes 3 tokens.
- B produces 1 token for C; C consumes 1 token.
- C produces 1 token for A; A consumes 1 token.

The equations:

~~~text
2qA = 3qB
~~~

~~~text
qB = qC
~~~

~~~text
qC = qA
~~~

From the latter two equations, qA = qB = qC. Substituting into the first equation:

~~~text
2qA = 3qA
~~~

Only the solution qA = 0 exists, with no positive repetition vector. The network is **inconsistent** with the declared rates.

This cannot be fixed by choosing a different scheduler, because any schedule seeking a balanced cycle must satisfy the equations. One must review production/consumption rates, token schemas, or how actors are partitioned.

### Signs to Check

- An actor produces too many tokens compared to what the consumer can consume in the cycle.
- Two edges connecting the same pair of actors have incompatible rates.
- A rate on an edge was declared in the wrong direction.
- An actor was split into smaller nodes, causing token rules to no longer balance.

## 8. Consistency Does Not Mean Deadlock-Free

Having a positive repetition vector means token counts can balance over a cycle. It **does not guarantee** the network can start or always has a valid firing schedule.

For example, two actors A and B forming a loop:

```mermaid
flowchart LR
    A["A<br/>read(B→A), then write(A→B)"] -->|"1 token"| B["B<br/>read(A→B), then write(B→A)"]
    B -->|"1 token"| A
```

Each actor consumes 1 token and produces 1 token. The balance equation is:

~~~text
qA = qB
~~~

The minimal repetition vector is [1, 1]^T. But if both edges are initially empty and each actor reads before writing, A waits for B and B waits for A. The network deadlocks as soon as it starts.

If an initial token is added to one edge and the read/write order is appropriate, one actor can fire first and start the cycle. Therefore, two separate conditions must be checked:

- **Consistency:** a positive repetition vector exists satisfying token balance.
- **Liveness/schedulability:** a valid firing schedule can be found from the initial marking and continue making required progress.

## 9. Buffer Capacity Analysis

Once we have the repetition vector and a firing schedule, we can simulate token counts on each edge to determine the capacity needed for that schedule.

For edge e, after each firing:

- Producer firing: token count increases by p_e.
- Consumer firing: token count decreases by c_e.
- Token count must never be negative.
- Minimum capacity for the chosen schedule equals the highest token count ever reached on the edge.

With schedule `A, A, B, A, C, C, B, C, C`:

| Step | Action | A → B | B → C |
|---|---|---:|---:|
| Initial | — | 0 | 0 |
| 1 | A | 2 | 0 |
| 2 | A | 4 | 0 |
| 3 | B | 1 | 2 |
| 4 | A | 3 | 2 |
| 5 | C | 3 | 1 |
| 6 | C | 3 | 0 |
| 7 | B | 0 | 2 |
| 8 | C | 0 | 1 |
| 9 | C | 0 | 0 |

Thus, for this schedule:

- A → B needs a capacity of at least 4 tokens.
- B → C needs a capacity of at least 2 tokens.

Another schedule can produce different peak buffer levels. Hence **buffer capacity depends on the schedule**, not just the repetition vector. In large graphs, optimizing a schedule to minimize total buffers is a separate scheduling problem.

If the runtime uses bounded buffers, an actor may only fire when it has enough input tokens **and** enough room for output tokens. The second condition can force an actor to wait even when input data is ready.

## 10. How Does SDF Differ from KPN and Dynamic Flows?

| Aspect | SDF | KPN | General Dynamic Dataflow |
|---|---|---|---|
| Token rate per firing | Fixed, known in advance | Depends on process data/logic | Can vary by data or state |
| Balance | Linear equations can be set per edge | Token count per step not necessarily known in advance | Requires runtime mechanisms or different analysis |
| Scheduling | Can be analyzed and statically scheduled | Typically based on token readiness | Often more flexible, decided at runtime |
| Buffers | Capacity can be analyzed per schedule | Ideal unbounded channels in classical model | Depends on framework and backpressure policy |
| Examples | DSP, block-based signal processing | FIFO-communicating process pipelines | Data-dependent stream joins, event-driven graphs |

In KPN, a process can read a number of tokens depending on logic or received values; this makes token counts not necessarily known at design time. SDF simplifies the problem by requiring fixed production/consumption rates for every firing.

Variants such as **Cyclo-Static Dataflow (CSDF)** allow rates to vary across a predetermined cycle of firings. Dynamic Dataflow can choose rates based on runtime data. One should not directly apply a fixed SDF repetition vector to models where rates change without a static cycle.

## 11. Java Example: Simulating an SDF Cycle

The example below simulates three actors A, B, and C:

- A produces 2 tokens per firing.
- B consumes 3 tokens and produces 2 tokens per firing.
- C consumes 1 token per firing.
- The repetition vector is [3, 2, 4].

```java
import java.util.ArrayDeque;
import java.util.Deque;

public class SdfBalanceDemo {
    private static final Deque<Integer> aToB = new ArrayDeque<>();
    private static final Deque<Integer> bToC = new ArrayDeque<>();
    private static int nextToken = 1;

    static void fireA() {
        // A produces exactly 2 tokens per firing.
        aToB.addLast(nextToken++);
        aToB.addLast(nextToken++);
        System.out.println("A fires; A->B tokens = " + aToB.size());
    }

    static void fireB() {
        // B fires only when at least 3 tokens are available.
        if (aToB.size() < 3) {
            throw new IllegalStateException("B does not have 3 input tokens");
        }

        int sum = 0;
        for (int i = 0; i < 3; i++) {
            sum += aToB.removeFirst();
        }

        // B produces exactly 2 tokens per firing.
        bToC.addLast(sum);
        bToC.addLast(sum);
        System.out.println("B fires; A->B = " + aToB.size()
                + ", B->C = " + bToC.size());
    }

    static void fireC() {
        // C consumes exactly 1 token per firing.
        if (bToC.isEmpty()) {
            throw new IllegalStateException("C has no input token");
        }
        int value = bToC.removeFirst();
        System.out.println("C consumes " + value
                + "; B->C tokens = " + bToC.size());
    }

    public static void main(String[] args) {
        // One valid schedule: A=3, B=2, C=4.
        fireA();
        fireA();
        fireB();
        fireA();
        fireC();
        fireC();
        fireB();
        fireC();
        fireC();

        if (!aToB.isEmpty() || !bToC.isEmpty()) {
            throw new IllegalStateException("Cycle is not balanced");
        }

        System.out.println("SDF iteration completed.");
    }
}
```

Save as `SdfBalanceDemo.java`, then run:

```bash
javac SdfBalanceDemo.java
java SdfBalanceDemo
```

The example uses `ArrayDeque` as a FIFO on a single thread to illustrate token marking and firing schedules. It is not a parallel SDF runtime; actors are invoked sequentially according to the chosen schedule. The important result is that after 3 runs of A, 2 runs of B, and 4 runs of C, both queues are empty, matching the balance equations.

In a real system, each actor may run on its own thread; the scheduler needs to manage readiness, capacity, errors, and cancellation. Yet the repetition vector still provides a useful quantity plan before choosing the execution mechanism.

## 12. Process for Formulating Equations and Checking an SDF Graph

When given a graph, you can follow these steps:

1. **List actors and edges.** Each edge identifies a producer, a consumer, and data direction.
2. **Record rates at both ends of each edge.** For each edge e, note p_e of the producer and c_e of the consumer.
3. **Write equations.** Form q_u * p_e = q_v * c_e for each edge.
4. **Solve the system.** Find positive solutions; normalize to the minimal positive integer vector.
5. **Check each edge.** Substitute the vector into every equation, including parallel edges.
6. **Find a firing schedule.** Only fire an actor when input tokens are sufficient; if buffers are bounded, also check output space.
7. **Simulate marking.** Track tokens on each edge after each firing to compute required capacity.
8. **Check deadlock/liveness.** Examine initial tokens, cycles, read ordering, and the scheduler's ability to allocate CPU.
9. **Evaluate cost.** Fixed rates give token counts, but execution time and throughput require processing times and resources.

A valid repetition vector is the basis for a schedule, not the schedule itself. A valid schedule is the basis for buffer analysis, not a guarantee of optimal latency or throughput.

## 13. Practice Exercises

An SDF graph has three actors P, Q, and R:

- P produces 3 tokens on edge P → Q per firing.
- Q consumes 2 tokens on P → Q per firing.
- Q produces 1 token on edge Q → R per firing.
- R consumes 2 tokens on Q → R per firing.

**Questions:**

1. Write the two balance equations.
2. Find the minimal positive integer repetition vector [qP, qQ, qR].
3. After one cycle, what is the total number of tokens P produces and Q consumes on edge P → Q?
4. If Q → R is initially empty, can R fire immediately after the first firing of Q?
5. If the rates on Q → R are changed to Q producing 2 tokens and R consuming 1 token, does the repetition vector change?
6. If the system of equations has a positive solution, is that enough to conclude that every execution schedule is deadlock-free?

**Suggested Answers:**

1. 3qP = 2qQ and qQ = 2qR.
2. Choose qQ = 3 so qP = 2; from 3 = 2qR we get qR = 1.5, not yet an integer. Multiply all by 2: [qP, qQ, qR] = [4, 6, 3].
3. P produces 4 x 3 = 12 tokens; Q consumes 6 x 2 = 12 tokens.
4. No. Q produces 1 token per firing while R needs 2, so R must wait for Q to fire twice (unless there is an initial token).
5. Yes. The second equation becomes 2qQ = qR, changing the q ratio between Q and R; the entire system must be re-solved.
6. No. A positive solution only confirms quantity consistency; initial tokens and firing schedules can still lead to deadlock or lack of progress.

### Key Takeaways

**Balance equations are written individually for each edge: the producer's firing count times its production rate must equal the consumer's firing count times its consumption rate.** Solving the equations simultaneously gives the repetition vector, i.e., how many times each actor must run in a cycle. This vector helps verify consistency and serves as a basis for scheduling, but one must continue checking initial tokens, firing order, deadlocks, and buffer capacities to ensure the network is executable.
