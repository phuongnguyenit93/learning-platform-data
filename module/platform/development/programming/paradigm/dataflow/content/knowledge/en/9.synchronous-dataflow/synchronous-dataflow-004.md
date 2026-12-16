# Repetition Vector in a Cycle

In **Synchronous Dataflow (SDF)**, each process (actor) consumes and emits a **fixed, predetermined** number of tokens on each firing. Because these production and consumption rates are known in advance, we can compute how many times each actor must run in a cycle so that the entire graph achieves data balance.

The vector representing those firing counts is called the **repetition vector**. It is the foundation for static scheduling, buffer capacity estimation, and checking graph consistency. However, the repetition vector only answers **how many times each actor must run in one cycle**; by itself it does not specify execution order, prove every schedule is deadlock-free, or determine execution time.

## 1. Reviewing Synchronous Dataflow Assumptions

An SDF graph has actors connected by FIFO channels. For each edge, the number of tokens produced and consumed in one firing is constant:

- **Production rate \(p\):** number of tokens the source actor writes to the edge per firing.
- **Consumption rate \(c\):** number of tokens the destination actor takes from the edge per firing.
- **Initial tokens \(d\):** number of tokens present on the edge before the schedule begins (if any).

A valid firing must have enough input tokens according to the consumption rate. In the basic model, a firing consumes and produces tokens according to the declared rules; an actor does not arbitrarily change token counts based on data values.

```mermaid
flowchart LR
    A["Actor A"] -->|"p = 2 tokens / firing"| Q["FIFO channel"]
    Q -->|"c = 3 tokens / firing"| B["Actor B"]
```

The example above means: each time A runs, it adds 2 tokens to the channel; each time B runs, it removes 3 tokens. Considering only this edge with no initial tokens, the run counts of A and B must be coordinated so that token counts do not grow or shrink forever across cycles.

SDF fits well when communication rates can be determined in advance, such as signal decoders, block-based image processing, DSP pipelines, or computation graphs where each step always consumes/emits a fixed number of samples. If token counts depend on data values or conditional branches, a dynamic model or another variant such as CSDF/parameterized dataflow is needed.

## 2. Balance Equation on an Edge

Suppose edge \(e\) connects actor \(A\) to actor \(B\):

- A runs \(q_A\) times, emitting \(p\) tokens each time, totaling \(q_Ap\) tokens.
- B runs \(q_B\) times, taking \(c\) tokens each time, totaling \(q_Bc\) tokens.

For the token count on the edge to return to its starting level after one cycle, we require:

\[
q_A p = q_B c
\]

Or:

\[
\frac{q_A}{q_B} = \frac{c}{p}
\]

This is the edge's **balance equation**. Note that the ratio of firing counts is consumption/production, not production/consumption.

For example, A emits 2 tokens per firing and B consumes 3 tokens per firing:

\[
2q_A = 3q_B
\]

The minimal positive integer solution is \(q_A=3,\ q_B=2\). In one balanced cycle, A runs 3 times and B runs 2 times; both total production and total consumption equal 6 tokens.

If there are \(d\) initial tokens on the edge, the token count after one cycle is:

\[
d + q_Ap - q_Bc
\]

The balance equation makes the token count at the end of the cycle equal \(d\). Initial tokens affect **the ability to start and firing order**, but do not change the overall balance equation once the cycle completes.

## 3. Repetition Vector of the Whole Graph

With \(n\) actors, the repetition vector is:

\[
\mathbf{q} =
\begin{bmatrix}
q_1 & q_2 & \cdots & q_n
\end{bmatrix}^{T}
\]

Where \(q_i\) is the number of times actor \(i\) needs to fire in one repeating cycle. Each edge generates one balance equation. The system of equations can be written as:

\[
\Gamma\mathbf{q} = \mathbf{0}
\]

\(\Gamma\) is the **topology matrix** with the convention that each row corresponds to an edge: the coefficient at the source actor is the production rate, at the destination actor is the negative consumption rate, and unrelated actors have coefficient 0.

If a positive integer solution exists, we can multiply or divide by common factors to find the **minimal positive integer solution**. This vector gives the required ratio of actor firing counts in one cycle.

### Three-Actor Graph Example

Consider three actors A, B, C and three edges:

| Edge | Production rate | Consumption rate | Balance equation |
| --- | ---: | ---: | --- |
| A → B | A emits 2 | B takes 3 | \(2q_A=3q_B\) |
| A → C | A emits 1 | C takes 3 | \(q_A=3q_C\) |
| B → C | B emits 1 | C takes 2 | \(q_B=2q_C\) |

Diagram:

```mermaid
flowchart LR
    A["A"] -->|"2"| B["B"]
    A -->|"1"| C["C"]
    B -->|"1"| C
```

Solving the system:

\[
\begin{aligned}
2q_A &= 3q_B\\
q_A &= 3q_C\\
q_B &= 2q_C
\end{aligned}
\]

Choosing \(q_C=1\), we get \(q_B=2\) and \(q_A=3\). Thus:

\[
\boxed{\mathbf{q}=(q_A,q_B,q_C)^T=(3,2,1)^T}
\]

Checking token counts in one cycle:

- A runs 3 times, emitting \(3\times2=6\) tokens onto A→B and \(3\times1=3\) tokens onto A→C.
- B runs 2 times, consuming \(2\times3=6\) tokens from A→B and emitting \(2\times1=2\) tokens onto B→C.
- C runs 1 time, consuming \(1\times3=3\) tokens from A→C and \(1\times2=2\) tokens from B→C.

Each edge has tokens produced equal to tokens consumed. After the cycle, the remaining token count on every edge returns to its initial level.

### Topology Matrix

With column order A, B, C and row order A→B, A→C, B→C:

\[
\Gamma =
\begin{bmatrix}
2 & -3 & 0\\
1 & 0 & -3\\
0 & 1 & -2
\end{bmatrix}
\]

Substituting \(\mathbf q=(3,2,1)^T\):

\[
\Gamma\mathbf q =
\begin{bmatrix}
2(3)-3(2)\\
1(3)-3(1)\\
1(2)-2(1)
\end{bmatrix}
=
\begin{bmatrix}
0\\0\\0
\end{bmatrix}
\]

Hence the vector satisfies all balance equations. If an equation is incompatible with the others, the graph has no positive repetition vector satisfying all edges under the declared rates.

## 4. From Repetition Vector to Periodic Schedule

The repetition vector gives **firing counts**, not firing order. A periodic schedule is a sequence of actors such that:

1. Each actor appears the exact number of times specified in the repetition vector.
2. At the moment an actor runs, every input edge has enough tokens to consume.
3. Firings obey the production/consumption rules on each edge.
4. After completing the cycle, token counts on edges return to the initial marking.

With \(\mathbf q=(3,2,1)\), one valid schedule for the example graph is:

\[
\boxed{A,\ A,\ B,\ A,\ B,\ C}
\]

Tracking token counts:

| Step | Firing | A→B after step | A→C after step | B→C after step |
| ---: | --- | ---: | ---: | ---: |
| 0 | Initial | 0 | 0 | 0 |
| 1 | A | 2 | 1 | 0 |
| 2 | A | 4 | 2 | 0 |
| 3 | B | 1 | 2 | 1 |
| 4 | A | 3 | 3 | 1 |
| 5 | B | 0 | 3 | 2 |
| 6 | C | 0 | 0 | 0 |

Each time B runs it needs 3 tokens on A→B; the schedule waited until step 3 to fire B for the first time. C simultaneously needs 3 tokens on A→C and 2 tokens on B→C; thus C runs only at the final step.

Other schedules can also be valid. For instance, \(A,A,A,B,B,C\) is still balanced and has enough data, but A→B temporarily holds 6 tokens instead of a maximum of 4 tokens in the schedule above. **Schedule order affects peak buffers**, even though the repetition vector does not change.

## 5. A Repetition Vector Does Not Automatically Prove a Valid Schedule

A positive vector satisfying \(\Gamma\mathbf q=0\) proves **token count balance after one cycle**, but does not prove:

- Whether firing can begin from the initial token state.
- Whether any firing order avoids deadlock.
- How much buffer capacity is needed.
- Whether every actor can make progress under a real scheduler.
- Whether a cycle finishes in terms of time.

Example of two actors A and B forming a loop:

```mermaid
flowchart LR
    A["A: consume 1, produce 1"] -->|"FIFO"| B["B: consume 1, produce 1"]
    B -->|"FIFO"| A
```

The balance equation gives \(q_A=q_B\), so \((1,1)\) is a repetition vector. But if both edges are initially empty and both A and B need to read before writing, both will block right at the start. The balance vector does not create initial tokens.

If there is at least one initial token on an edge and appropriate firing rules, the loop can make progress. Initial tokens are part of the **initial marking** and affect schedulability, deadlocks, and buffer capacity.

## 6. Consistency, Repetition Vector, and Topology Matrix

In SDF, **consistency** is typically used to denote the existence of a positive repetition vector satisfying the balance equations across the entire graph. If no such vector exists, the token count on at least one edge will increase or decrease with each cycle iteration, unless semantics change elsewhere.

Several cases:

| Situation | Meaning |
| --- | --- |
| Positive integer solution exists | Firing counts can balance across all edges |
| Only trivial solution \(\mathbf q=0\) exists | No positive firing cycle exists |
| Contradictory equations | Rates are incompatible; no positive balance vector |
| Graph disconnected into multiple components | Each component can have its own repetition ratio; global ratio requires choosing how to combine them |
| Solution exists but schedule deadlocks from initial marking | Consistency is not enough to guarantee starting or completing a schedule |

For a suitable connected graph with consistent constraints, a positive solution usually determines firing ratios uniquely up to a scalar multiplier. When finding the minimal integer vector, we choose the factor so all components are positive integers and divide by the greatest common divisor.

If a graph has multiple independent components, each component can have its own ratio. One should not assert a single unique vector for the whole graph without specifying how the cycles of the components are combined.

## 7. Buffer Capacity and Schedule Selection

The repetition vector tells total tokens over a cycle, but **does not tell the maximum buffer at every point in time**. Peak buffer depends on the order of actors in the schedule.

In the A/B/C example:

- Schedule \(A,A,B,A,B,C\) needs at most 4 tokens on A→B, 3 tokens on A→C, and 2 tokens on B→C.
- Schedule \(A,A,A,B,B,C\) needs at most 6 tokens on A→B, 3 tokens on A→C, and 2 tokens on B→C.

If the goal is to reduce memory, we can select a schedule that lowers the number of tokens stored concurrently, provided the schedule remains valid. In some graphs, finding a minimum-buffer schedule is a separate optimization problem; the repetition vector is only the first step.

### Objectives in Static Scheduling

| Objective | Consideration |
| --- | --- |
| Reduce peak buffer | Arrange firings so consumers take tokens early while still having enough input |
| Reduce completion time | Exploit parallelism among independent actors |
| Reduce context switching | Chain suitable firings on the same worker |
| Respect memory limits | Do not exceed buffer or RAM capacity |
| Respect resources | Do not run too many actors competing for the same CPU/I/O |
| Avoid deadlock | Ensure eligible actors exist to start and make progress |

A valid sequential schedule may require little buffer but fail to utilize parallelism. A parallel schedule may increase throughput but demand larger buffers. Therefore, the scheduler/optimizer must balance objectives according to system requirements.

## 8. Simulating a Periodic Schedule in Java

The Java 17 snippet below simulates the three-actor graph. Each firing obeys fixed rates:

- A: emits 2 tokens onto A→B and 1 token onto A→C.
- B: consumes 3 tokens from A→B, emits 1 token onto B→C.
- C: consumes 3 tokens from A→C and 2 tokens from B→C.

The chosen schedule is \(A,A,B,A,B,C\), corresponding to repetition vector \((3,2,1)\).

```java
import java.util.ArrayDeque;
import java.util.Deque;

public class SdfRepetitionVectorDemo {
    private static int nextToken = 1;
    private static int aFirings = 0;

    // A: produce 2 tokens on AB and 1 token on AC.
    static void fireA(Deque<Integer> ab, Deque<Integer> ac) {
        ab.addLast(nextToken++);
        ab.addLast(nextToken++);
        ac.addLast(100 + aFirings++);
    }

    // B: consume 3 tokens from AB and produce 1 token on BC.
    static void fireB(Deque<Integer> ab, Deque<Integer> bc) {
        int x = ab.removeFirst();
        int y = ab.removeFirst();
        int z = ab.removeFirst();
        bc.addLast(x + y + z);
    }

    // C: consume 3 tokens from AC and 2 tokens from BC.
    static void fireC(
            Deque<Integer> ac,
            Deque<Integer> bc,
            Deque<Integer> output) {
        int c1 = ac.removeFirst();
        int c2 = ac.removeFirst();
        int c3 = ac.removeFirst();
        int b1 = bc.removeFirst();
        int b2 = bc.removeFirst();
        output.addLast(c1 + c2 + c3 + b1 + b2);
    }

    public static void main(String[] args) {
        Deque<Integer> ab = new ArrayDeque<>();
        Deque<Integer> ac = new ArrayDeque<>();
        Deque<Integer> bc = new ArrayDeque<>();
        Deque<Integer> output = new ArrayDeque<>();

        // Static schedule: A, A, B, A, B, C.
        fireA(ab, ac);
        fireA(ab, ac);
        fireB(ab, bc);
        fireA(ab, ac);
        fireB(ab, bc);
        fireC(ac, bc, output);

        System.out.println("repetition=(A:3, B:2, C:1)");
        System.out.println("output=" + output.removeFirst());
        System.out.println("remaining tokens: AB=" + ab.size()
                + ", AC=" + ac.size() + ", BC=" + bc.size());
    }
}
```

Save the code as `SdfRepetitionVectorDemo.java`, compile and run on JDK 17+:

```text
javac SdfRepetitionVectorDemo.java
java SdfRepetitionVectorDemo
```

Output:

```text
repetition=(A:3, B:2, C:1)
output=324
remaining tokens: AB=0, AC=0, BC=0
```

The code uses `ArrayDeque` to simulate FIFO channels in a sequential scheduler. It illustrates rates and periodic schedules; **it is not a parallel SDF runtime**, nor does it model blocking, buffer bounds, or deadlock analysis. Firing calls are written in the chosen schedule to clarify the relationship between vector and schedule.

## 9. When SDF Assumptions No Longer Fit

SDF requires the number of tokens per firing to be fixed. Some applications have communication rates that change based on state or data values:

### Conditional SDF (CSDF)

An actor can have a cycle of behaviors with phases; each phase has its own production/consumption rate, and the rate sequence repeats deterministically. For example, an actor reads a header in phase 1 and payloads in subsequent phases. In this case, repetition must be analyzed by **phase cycle**, rather than a single rate alone.

### Dynamic Dataflow

Numbers of tokens emitted/consumed can depend on runtime data, conditional branches, or packet sizes. A fixed repetition vector cannot always be determined from topology alone. The scheduler needs to make dynamic decisions based on data and readiness conditions.

### Parameterized / Scenario-Aware Dataflow

Some systems have multiple configurations or scenarios; each configuration can produce a different set of rates. Vectors can be computed per scenario, then the appropriate schedule is selected when parameters are known.

One should not force every pipeline into SDF if rates vary with data. Assuming fixed rates when they are not fixed in reality can cause token shortages, excess tokens, infinite waiting, or incorrect results.

## 10. Common Mistakes

| Mistake | Why is it wrong? | How to fix |
| --- | --- | --- |
| Inverting the ratio \(p/c\) when writing equations | Must balance \(q_Ap=q_Bc\) | Write total production and consumption before taking ratios |
| Choosing fractional or zero solutions | Repetition vector requires positive integer firing counts | Clear denominators and divide by greatest common divisor |
| Thinking the vector is already a schedule | The vector does not determine firing order | Build a schedule and verify token availability |
| Thinking consistency means deadlock-free | Initial marking and cycles can cause all actors to wait | Analyze initial tokens and firing sequence |
| Ignoring peak buffer | Schedules with the same vector can have different peak memory | Track tokens after each firing |
| Using SDF for data-dependent rates | Rates are no longer constant | Choose CSDF or a dynamic dataflow model |
| Assuming a sequential schedule maximizes throughput | May miss parallelism among independent actors | Analyze parallel schedules and resource limits |

## 11. Process for Finding the Repetition Vector

When given an SDF graph, you can follow these steps:

1. List all actors and edge directions.
2. Record production rate \(p_e\) on the source side and consumption rate \(c_e\) on the destination side for each edge.
3. Write the equation \(q_{\text{src}}p_e=q_{\text{dst}}c_e\).
4. Solve the entire system of equations simultaneously, rather than solving each edge independently and ignoring other constraints.
5. Check whether the system has a positive solution.
6. Clear denominators to get positive integers and divide by the greatest common divisor to find the minimal vector.
7. Build a firing schedule starting from initial tokens, checking that each firing has enough inputs.
8. Track token counts after each step to compute peak buffers and verify the marking returns after the cycle.
9. If the graph has cycles or a schedule cannot start, review initial tokens and dependency structure.

### Quick Self-Check

**Question 1:** Actor A emits 4 tokens per firing, B consumes 6 tokens per firing. What is the minimal repetition ratio A:B?

*Answer:* \(4q_A=6q_B\), so \(q_A:q_B=3:2\).

**Question 2:** Does the vector \((3,2,1)\) indicate that actor A runs before B?

*Answer:* No. It only tells firing counts in one cycle; order must be determined by a valid schedule.

**Question 3:** Is a graph with a positive repetition vector guaranteed to be deadlock-free?

*Answer:* No. One must examine the initial marking, cycle structure, and firing order.

**Question 4:** Can two schedules with the same repetition vector require different buffers?

*Answer:* Yes. Firing order determines the number of concurrently buffered tokens and peak buffers.

## 12. Summary

The **repetition vector** is the core tool for analyzing an SDF graph. It is found by balancing total tokens produced and consumed on each edge:

\[
\Gamma\mathbf q=\mathbf 0.
\]

The minimal positive integer solution tells how many times each actor must run in one cycle. From there, we construct a valid firing schedule, analyze initial tokens, buffer capacity, and progress capability.

Always distinguish three tasks: **finding the balance vector**, **constructing an execution schedule**, and **verifying schedule feasibility**. A vector does not replace the scheduler; consistency does not automatically guarantee deadlock-freedom; and a valid schedule is not necessarily optimal in time or memory. Understanding these boundaries helps apply SDF accurately in pipelines with fixed production/consumption rates.
