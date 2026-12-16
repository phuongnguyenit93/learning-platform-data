# Extending from SDF to Periodically Varying Rates in CSDF

In **Synchronous Dataflow (SDF)**, every actor consumes and produces a fixed number of tokens on every activation. This assumption enables building balance equations and finding a repetition vector to know how many times each actor must run in a cycle. However, some algorithms still have a deterministic repeating structure while their data rates **vary by stage**: one step emits multiple samples, and the next step emits fewer samples or none at all.

**Cyclo-Static Dataflow (CSDF)** extends SDF for that case. Each actor has a periodic sequence of phases; in each phase, the numbers of tokens consumed and produced are known constants. The phase sequence repeats in a fixed order. Thus CSDF describes periodically varying rates while still allowing token balance analysis and static scheduling.

This lesson focuses on how to represent phases, compute the repetition vector from total rates across the full cycle, verify firing conditions in each phase, and distinguish CSDF from SDF or Dynamic Dataflow.

## 1. Why Is CSDF Needed?

Suppose an actor reads data frame by frame. In the first phase, it emits two tokens describing a header; in the next phase, it emits zero tokens because it is doing internal processing. A downstream actor consumes one token per phase successively. Average production might look like SDF, yet the way tokens appear over time differs.

SDF can describe only one fixed rate per firing. Replacing the sequence `2, 0, 2, 0, ...` with the average `1, 1, 1, 1, ...` may preserve total tokens over many phases, but loses **the burst pattern**, token sufficiency conditions, and buffer requirements at each step.

```mermaid
flowchart LR
    A["Actor A<br/>P = [2, 0]"] --> Q["FIFO channel"]
    Q --> B["Actor B<br/>C = [1, 1]"]
```

The diagram illustrates a phase-varying rate sequence. In real CSDF, an actor can have multiple input/output channels; each phase specifies its own rate on each channel.

CSDF is often useful in:

- Digital signal processing (DSP) with block-based sampling or transformation stages.
- Audio/video pipelines, where each frame or block has a phase-repeating processing structure.
- Decoders, packetizers, or packet parsers having a header-reading step and a payload-processing step.
- Streaming hardware with repeating data-transfer schedules and known per-step token counts.

## 2. Actors and Phase Sequences

In CSDF, an actor has a finite sequence of phases and executes them in cyclic order:

\[
\phi_0 \rightarrow \phi_1 \rightarrow \cdots
\rightarrow \phi_{L-1} \rightarrow \phi_0 \rightarrow \cdots
\]

\(L\) is the number of phases in one cycle of the actor. Each time the actor fires, it executes **the current phase**, consumes/produces tokens according to that phase's rates, and advances to the next phase.

Example of actor A having two phases on its outgoing edge:

| Phase | Tokens emitted per firing |
| --- | ---: |
| \(\phi_0\) | 2 |
| \(\phi_1\) | 0 |
| Repeating cycle | 2 firings, 2 tokens total |

Actor B having two phases on its input edge:

| Phase | Tokens consumed per firing |
| --- | ---: |
| \(\phi_0\) | 1 |
| \(\phi_1\) | 1 |
| Repeating cycle | 2 firings, 2 tokens total |

**Phase is part of an actor's state.** If actor A has run phase \(\phi_0\), the next firing must be \(\phi_1\); it cannot arbitrarily jump back to \(\phi_0\) just because the scheduler finds the buffer more convenient. After the last phase, the actor returns to the first phase.

### Rates on Each Edge

For edge \(e\) from actor A to actor B, denote:

- \(p_{A,e}(k)\): number of tokens A produces on edge \(e\) in phase \(k\).
- \(c_{B,e}(j)\): number of tokens B consumes on edge \(e\) in phase \(j\).
- \(L_A\), \(L_B\): number of phases in the respective cycles of A and B.

These rates are predetermined non-negative integers. A value can be 0 in a phase; that means the actor neither emits nor consumes tokens on that edge during that firing.

An actor can have different rates on different edges. For example, a header-reading phase might consume one token from a control channel while not yet consuming tokens from a payload channel.

## 3. From SDF to CSDF: What Changes?

| Characteristic | SDF | CSDF |
| --- | --- | --- |
| Rate per firing | Fixed across all firings | Fixed per phase, can differ across phases |
| Behavior sequence | One repeating rate configuration | A phase sequence repeating in deterministic order |
| Phase state | No separate phase cycle needed | Must track each actor's current phase |
| Token balance | Fixed rates on edges | Total rates across the full phase cycle |
| Scheduling | Actor fires when enough tokens per fixed rate | Actor fires when enough tokens per current phase's rate |
| Buffer analysis | Per firing with fixed rates | Must consider per-phase rate patterns and schedule order |
| Flexibility | Fits steady rates | Describes periodic bursts/idles |

CSDF still remains **synchronous in the sense that rates and phase order are known in advance**. That does not mean every actor must run simultaneously on a global clock. The scheduler can run firings sequentially or in parallel as long as dependencies, phase order, and token conditions are preserved.

SDF is a special case of CSDF where every actor has only one phase, or all phases share the same rates and can be collapsed into one constant configuration.

## 4. Balance Equations Across the Full Phase Cycle

In SDF, balance on edge A→B is:

\[
q_A p = q_B c
\]

In CSDF, rates vary by phase. We sum the total tokens produced and consumed over **one complete phase cycle**:

\[
P_{A,e} = \sum_{k=0}^{L_A-1} p_{A,e}(k)
\]

\[
C_{B,e} = \sum_{j=0}^{L_B-1} c_{B,e}(j)
\]

When \(q_A\) is the number of complete cycles of A and \(q_B\) is the number of complete cycles of B in one network iteration, the balance equation becomes:

\[
q_A P_{A,e} = q_B C_{B,e}
\]

or:

\[
q_A \sum_{k=0}^{L_A-1} p_{A,e}(k)
=
q_B \sum_{j=0}^{L_B-1} c_{B,e}(j)
\]

**Important convention:** in this lesson, the repetition vector counts **complete phase cycles** of each actor. Therefore, if actor A has \(L_A=3\) phases and \(q_A=2\), A performs a total of \(2\times3=6\) phase firings in one global repeating cycle of the network.

Balance equations guarantee total tokens on edges return to initial levels after all actors complete their corresponding numbers of cycles. They do not yet prove that a valid step-by-step firing order exists.

### 4.1. Single-Edge Example

Actor A produces on cycle \([2,0]\), while actor B consumes on cycle \([1,1]\):

\[
P_A = 2+0=2,\qquad C_B=1+1=2
\]

Thus:

\[
2q_A=2q_B \Rightarrow q_A=q_B
\]

The minimal positive integer repetition vector is:

\[
\boxed{\mathbf q=(q_A,q_B)^T=(1,1)^T}
\]

Each actor runs one phase cycle; because both have two phases, the phase firing counts are 2 and 2 respectively. Total production and total consumption are both 2 tokens.

### 4.2. General Balance Matrix

With multiple actors and multiple edges, construct matrix \(\Gamma_{CSDF}\) from each cycle's total rates:

- Positive entry in the source actor column is total production rate on the edge.
- Negative entry in the destination actor column is negative total consumption rate on the edge.
- Unrelated actors have coefficient 0.

System of equations:

\[
\Gamma_{CSDF}\mathbf q=\mathbf 0
\]

The minimal positive integer solution is the repetition vector in **actor cycles**. The construction mirrors SDF, except each coefficient comes from summing rates across all phases in the corresponding cycle.

If no positive integer solution exists, the rate sequences cannot balance over the defined actor cycles. If a solution exists, we still need to check the phase sequence and initial tokens to find a feasible schedule.

## 5. Full Example: Bursty Producer, Steady Phase Consumer

Consider two actors A and B connected by a FIFO channel, initially with no tokens:

```mermaid
flowchart LR
    A["Actor A<br/>P = [2, 0]"] -->|"FIFO"| B["Actor B<br/>C = [1, 1]"]
```

Rates by phase:

| Actor | Phase 0 | Phase 1 | Total per cycle |
| --- | ---: | ---: | ---: |
| A: production | 2 | 0 | 2 |
| B: consumption | 1 | 1 | 2 |

The repetition vector is \((1,1)\). One valid phase-level schedule:

\[
A_0,\ B_0,\ A_1,\ B_1
\]

Tracking token counts:

| Step | Phase firing | Tokens emitted/consumed | Tokens left in channel |
| ---: | --- | ---: | ---: |
| 0 | Initial | — | 0 |
| 1 | A phase 0 | +2 | 2 |
| 2 | B phase 0 | −1 | 1 |
| 3 | A phase 1 | +0 | 1 |
| 4 | B phase 1 | −1 | 0 |

After one cycle, both A and B return to phase 0, and the channel returns to its initial token count. The peak buffer of this schedule is 2 tokens.

If replaced with SDF using an average rate of 1 token per firing, we can no longer represent A emitting two tokens in phase 0 and zero in phase 1. Total token counts stay equal, yet firing feasibility and buffers at each moment differ. This is why CSDF preserves phase sequences rather than just using average rates.

## 6. Firing Conditions and Phase Order

A phase firing is valid when:

1. The actor is at phase \(k\) in cyclic order.
2. Each input edge has at least as many tokens as phase \(k\) needs to consume.
3. The firing consumes the exact input token counts of the phase.
4. The firing produces the exact output token counts of the phase.
5. The actor advances to the next phase (wrapping back to phase 0 after the final phase).

If actor B is in phase 1 and that phase needs to take 1 token, yet the channel is empty, B must wait. B cannot jump back to phase 0 on its own to pick another rate configuration. Skipping phases breaks the declared periodic behavior.

### Zero-Rate Phases

A rate of 0 is valid. A phase can:

- Consume without producing on an edge.
- Produce without consuming on an edge.
- Not communicate on a particular edge.
- Not communicate on any data edge while still doing internal work.

A phase consuming zero tokens can be eligible even when input channels are empty. That does not mean the actor is allowed to skip phase order.

## 7. Repetition Vector Is Not Yet a CSDF Schedule

The repetition vector states **how many phase cycles** of each actor must execute. A CSDF schedule must also satisfy these conditions:

- Preserve phase order within each actor.
- At every phase firing, have enough tokens on every input edge.
- Not exceed buffer limits if the deployment is bounded.
- After completing the actor cycle counts in the vector, every actor's phase returns to its starting state and token marking returns as before.

A vector satisfying the summed equations does not guarantee every firing order is valid. If an actor needs a token in its first phase without initial tokens or the producer cannot emit yet, the schedule can deadlock.

### Initial Tokens and Cycles

For cyclic graphs, **initial tokens** may be needed to start the process. Consider A and B cyclically dependent: A needs one token from B before emitting to B; B also needs one token from A before emitting to A. If both channels are initially empty, neither actor can fire, even though total production and consumption can balance.

CSDF does not eliminate this issue. Each actor's first phase and the initial marking must be examined when finding a schedule.

## 8. Buffer Sizing and Impact of Phase Sequences

Total production/consumption in a cycle only indicates net tokens equal 0; it does not give **peak buffer**. Buffers depend on:

- Production/consumption patterns within each phase.
- Selected firing order.
- Initial tokens on edges.
- Dependency constraints among actors.
- Parallel execution capability and resource limits.

In the A:[2,0], B:[1,1] example, schedule A0→B0→A1→B1 needs a peak buffer of 2. If B cannot run right after A0 because it depends on another input, tokens may wait longer; when multiple actors simultaneously emit onto other edges, memory demand can increase.

When optimizing CSDF schedules, one typically balances:

| Goal | Impact |
| --- | --- |
| Reduce peak buffer | Limit how many tokens wait concurrently |
| Increase parallelism | May need larger buffers so actors do not wait on each other |
| Reduce context switches | Can chain multiple phases on the same worker |
| Reduce latency | Prioritize firings producing data for waiting branches |
| Avoid deadlock | Choose firing order compatible with available tokens and cycles |

If implemented with bounded buffers, writing to a full channel can block or trigger backpressure. In that case, check the schedule against actual capacities, not only theoretical balance equations.

## 9. Simulating CSDF in Java

The Java 17 example below simulates actor A with production rate \([2,0]\) and actor B with consumption rate \([1,1]\). Each actor maintains its own phase index; the schedule is written explicitly to show phase order and FIFO token counts.

```java
import java.util.ArrayDeque;
import java.util.Deque;

public class CsdfPhaseDemo {
    static final class Producer {
        private final Deque<String> channel;
        private int phase;
        private int nextToken = 1;

        Producer(Deque<String> channel) {
            this.channel = channel;
        }

        void fire() {
            if (phase == 0) {
                String first = "x" + nextToken++;
                String second = "x" + nextToken++;
                channel.addLast(first);
                channel.addLast(second);
                System.out.println("A phase 0 produced "
                        + first + ", " + second);
            } else {
                System.out.println("A phase 1 produced 0 tokens");
            }
            phase = (phase + 1) % 2;
        }
    }

    static final class Consumer {
        private final Deque<String> channel;
        private int phase;

        Consumer(Deque<String> channel) {
            this.channel = channel;
        }

        void fire() {
            if (channel.isEmpty()) {
                throw new IllegalStateException(
                        "Not enough tokens for current phase");
            }
            String value = channel.removeFirst();
            System.out.println("B phase " + phase
                    + " consumed " + value);
            phase = (phase + 1) % 2;
        }
    }

    public static void main(String[] args) {
        Deque<String> channel = new ArrayDeque<>();
        Producer a = new Producer(channel);
        Consumer b = new Consumer(channel);

        // One periodic schedule: A0, B0, A1, B1.
        a.fire();
        System.out.println("buffer=" + channel.size());

        b.fire();
        System.out.println("buffer=" + channel.size());

        a.fire();
        System.out.println("buffer=" + channel.size());

        b.fire();
        System.out.println("buffer=" + channel.size());

        System.out.println("one CSDF cycle completed");
    }
}
```

Save as `CsdfPhaseDemo.java`, compile and run with JDK 17 or later:

```text
javac CsdfPhaseDemo.java
java CsdfPhaseDemo
```

Output:

```text
A phase 0 produced x1, x2
buffer=2
B phase 0 consumed x1
buffer=1
A phase 1 produced 0 tokens
buffer=1
B phase 1 consumed x2
buffer=0
one CSDF cycle completed
```

The example simulates one valid sequential schedule, not a general scheduler. `ArrayDeque` does not block when empty; the code checks token conditions before consumer firing. A real runtime must manage enablement state, phases, buffers, concurrency, and deadlocks.

## 10. How Does CSDF Differ from Dynamic Dataflow?

The main distinction is **the source of rate variation**:

| Model | Rates vary according to | Can cycles be pre-analyzed? |
| --- | --- | --- |
| SDF | Does not vary across firings | Yes; a single fixed rate |
| CSDF | Current phase in a known periodic sequence | Yes; total rates and phase sequence are known |
| Dynamic Dataflow | Data values, conditional branches, or runtime state | Not necessarily; scheduler must react to actual data |

For example:

- An actor emitting \([2,0,2,0,\ldots]\) in a known cycle is CSDF.
- An actor emitting a number of tokens equal to the `length` field of each packet is dynamic if `length` is unknown in advance.
- An actor emitting one token on every firing is SDF.

CSDF strikes a balance between expressiveness and analyzability: more flexible than SDF while keeping a deterministic rate cycle to support static scheduling.

## 11. Common Mistakes

| Mistake | Why is it wrong? | How to fix |
| --- | --- | --- |
| Using average rates instead of phase sequences | Loses burst/idle info and per-step token conditions | Keep per-phase production/consumption rates |
| Reordering phases for convenience | Breaks defined periodic behavior | Store phase index and advance only after valid firing |
| Balancing only one phase | Actors can have different cycle lengths; must check full cycle | Sum rates across all phases before formulating equations |
| Thinking the repetition vector is a schedule | Vector contains no phase firing order | Build a schedule and verify token availability |
| Ignoring initial tokens | Cycles can deadlock right at the start | Check initial marking and first firings |
| Ignoring peak buffer | Total balance does not bound concurrently stored tokens | Track occupancy after each phase firing |
| Using CSDF for arbitrary data-dependent rates | No fixed rate cycle remains | Choose Dynamic Dataflow or an appropriate model |

## 12. Process for Analyzing a CSDF Graph

1. List actors, edges, and token transfer directions.
2. For each actor, determine the number of phases and repeating phase order.
3. Record production/consumption rates on each edge in each phase.
4. Sum rates across the entire cycle of each actor.
5. Write balance equations using cycle totals and find the minimal positive integer repetition vector.
6. Convert the cycle vector into phase firing counts by multiplying by each actor's phase count.
7. Identify initial tokens and check firing conditions at each phase.
8. Construct a valid schedule, preserving phase order and tracking buffer occupancy.
9. Evaluate deadlocks, peak buffers, parallelism, and resource constraints.
10. If rates do not repeat along fixed phases, reassess whether CSDF still fits or a dynamic model is needed.

### Self-Check

**Question 1:** Actor A has production sequence \([3,0]\), actor B has consumption sequence \([1,2]\). What is the minimal repetition vector of the two actors?

*Answer:* Total production of A is 3, total consumption of B is 3. Equation \(3q_A=3q_B\), so \((q_A,q_B)=(1,1)\).

**Question 2:** Does repetition vector \((1,1)\) mean each actor fires only once?

*Answer:* No. In this lesson the vector counts complete phase cycles. If each actor has two phases, each actor fires twice in one actor cycle.

**Question 3:** Can production sequence \([2,0]\) be replaced by an average SDF rate of 1?

*Answer:* Only if requirements do not depend on burst patterns and per-phase token conditions. If emission timing, firing feasibility, or buffers must be preserved, replacing with the average loses semantics.

**Question 4:** Do balance equations guarantee a deadlock-free schedule?

*Answer:* No. One must check initial tokens, phase order, and that every firing has enough input tokens.

## 13. Summary

CSDF extends SDF by allowing each actor to have a **periodic sequence of phases**, in which production and consumption rates can vary by phase while remaining known in advance. We compute the repetition vector by balancing **total tokens across the complete phase cycle**:

\[
q_A\sum_k p_{A,e}(k)
=
q_B\sum_j c_{B,e}(j).
\]

The vector gives the number of actor cycles that must run; the execution schedule must still preserve phase order, initial marking, and input token sufficiency at each firing. Hence, consistency alone does not prove a valid or deadlock-free schedule, and average rates cannot replace phase sequences when burst patterns matter.

Use SDF when rates are constant, CSDF when rates vary in a known periodic cycle, and dynamic models when token counts depend on data or runtime conditions. Choosing the right model keeps repetition analysis, scheduling, and buffers faithful to the pipeline's actual behavior.
