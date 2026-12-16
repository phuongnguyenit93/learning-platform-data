# Cyclo-Static Dataflow (CSDF)

## Lesson objectives

In **Dataflow Programming**, a graph represents tasks as nodes and data communication paths as edges. Some applications process data volumes that **vary from one firing to the next**, yet that variation repeats in a **fixed, predetermined cycle**. **Cyclo-Static Dataflow (CSDF)** is the model designed to express this behavior.

After this lesson, learners will be able to:

- Explain CSDF and distinguish it from **Synchronous Dataflow (SDF)** and dataflow with data-dependent rates.
- Represent an actor by its **phases**, along with the number of tokens consumed/produced on each port in each phase.
- Compute cyclic total rates, formulate **token balance equations**, and find repeating firing counts for each actor.
- Construct and simulate a **periodic execution schedule** satisfying token availability and buffer capacity constraints.
- Recognize the differences between **rate balance**, **deadlock-free executability**, and **bounded memory**.
- Implement a minimal CSDF simulation in Java and identify how to integrate it with pipelines, executors, Reactive Streams, or distributed processing systems.

## 1. Why is CSDF needed?

In **SDF**, each time an actor fires, the number of tokens it reads on each input port and writes on each output port is a **constant**. This allows precomputing data rates, firing counts, and buffer needs.

However, certain processing steps behave periodically:

- A signal processor produces **2 samples** on one step, then **1 sample** on the next, repeating 2–1–2–1…
- A data packetizer consumes **1 packet**, then **2 packets** in a fixed cycle.
- A multi-rate pipeline has stages that consume/produce according to repeating cadences known at design time.

If we try to model the first actor in SDF with "1.5 tokens/firing", we use a **non-integer rate** that cannot describe individual firings accurately. If we merge two steps into one SDF task producing 3 tokens, we may lose information about **when intermediate tokens become ready**.

CSDF solves this by declaring **a finite, periodic sequence of integer rates** for each actor:

~~~text
SDF:    A produces [2], [2], [2], [2], ...
CSDF:   A produces [2], [1], [2], [1], ...
                        ^ repeats ^
~~~

In CSDF, rates are not constant across every firing, but **the variation pattern is fixed by phase**. Therefore, many important static dataflow analyses can still be performed.

> **Main idea:** CSDF models variation **along a predetermined cycle**. If token counts change depending on record content, comparison results, or a dynamic processing branch, that is typically a problem for a dynamic dataflow model or another extension mechanism.

## 2. Core concepts

### Actor, token, edge, and FIFO

A CSDF graph has the following components:

| Component | Meaning | Example |
|---|---|---|
| **Actor** | Processing unit that can fire multiple times | Reader, filter, aggregator, writer |
| **Firing** | One execution of an actor at its current phase | Filter reads 2 tokens, writes 1 token |
| **Phase** | Position within the actor's rate cycle | Phase 0, phase 1, phase 2 |
| **Token** | Logical data unit transmitted over an edge | Audio sample, record, data block |
| **Channel/FIFO** | Directed edge storing tokens in arrival order | Queue from A to B |
| **Initial token/delay** | Tokens present on an edge before the first firing | Initial state of a feedback loop |
| **Periodic schedule** | Sequence of firings that can repeat while restoring matching phase/buffer states | A₀, B₀, A₁, B₁, C₀, then repeat |

A token is a **logical unit** of the model: it may contain a number, an object, a batch, or metadata. Hence "producing 2 tokens" does not necessarily mean producing two bytes. Byte size per token must be considered separately when calculating actual memory.

### Phase cycle

Each actor `v` has a fixed phase count `θ_v` (theta). If phases are indexed from 0, on the `k`-th firing of that actor:

~~~text
phase(v, k) = k mod θ_v
~~~

For example, actor A has two phases:

~~~text
           Firing #0  #1  #2  #3  #4  #5
A's phase          0   1   0   1   0   1
Tokens produced    2   1   2   1   2   1
~~~

A's phase only advances when **A actually fires**. If actor B runs between two firings of A, that does not alter A's phase position. Different actors may have different cycle lengths.

At each phase, an actor specifies **non-negative integer token counts on each port**:

- `c_{v,e}[i]`: number of tokens actor `v` consumes on input edge `e` at phase `i`.
- `p_{v,e}[i]`: number of tokens actor `v` produces on output edge `e` at phase `i`.
- `i ∈ {0, 1, ..., θ_v − 1}`.

An actor with multiple inputs/outputs has **separate rate sequences for each port**, indexed by the same firing phase of the actor. A rate can be **0** in a given phase; for instance, a phase may update internal state without emitting data to any port.

### When can an actor fire?

Under standard FIFO simulation semantics, firing at the current phase is permitted when:

1. All input edges have **enough tokens** for the consumption amount of that phase.
2. If the system enforces bounded FIFOs, output edges have **enough space** for the tokens to be produced, or the runtime provides an equivalent reservation/throttling mechanism.
3. The task is granted execution resources by the scheduler.

In the abstract model, a firing consumes the exact phase token counts, performs the computation, and then produces the exact output token counts. A real runtime may overlap computation or I/O, provided it preserves dependencies, phase ordering, and observable token counts.

**Note:** FIFO capacity bounds are a constraint of finite-memory implementations; many initial theoretical analyses assume arbitrarily large FIFOs first and then determine safe bounds.

## 3. Running example: three actors A → B → C

Consider a pipeline processing input tokens on a periodic cadence:

~~~mermaid
flowchart LR
    A["A · Source<br/>produces 2, then 1 token"] -->|FIFO e1| B["B · Transform<br/>reads 1, then 2<br/>produces 1 per phase"]
    B -->|FIFO e2| C["C · Sink<br/>reads 2 tokens each firing"]
~~~

Node meanings:

- **A** is a source with two phases. Phase A₀ emits 2 tokens; phase A₁ emits 1 token.
- **B** has two phases. B₀ consumes 1 token and produces 1 result token; B₁ consumes 2 tokens and produces 1 result token.
- **C** is a single-phase sink, consuming 2 tokens from B each time.

This is purely a mathematical example for rate analysis. A token emitted by B can be a **grouped result** containing data aggregated from one or two input tokens. Token count is not synonymous with business-item count inside each token.

| Actor | Cycle length `θ` | Consumed from upstream by phase | Produced downstream by phase | Total in one cycle |
|---|---:|---|---|---|
| A | 2 | No input | `e1: [2, 1]` | e1: 3 |
| B | 2 | `e1: [1, 2]` | `e2: [1, 1]` | e1 reads 3; e2 writes 2 |
| C | 1 | `e2: [2]` | No output | e2 reads 2 |

### Progression of one cycle

Initially both FIFOs are empty. One valid execution schedule:

~~~text
A₀  →  B₀  →  A₁  →  B₁  →  C₀
~~~

Table tracking token counts **after each firing**:

| Step | Firing | FIFO A→B delta | FIFO B→C delta | Tokens in A→B | Tokens in B→C |
|---:|---|---|---|---:|---:|
| 0 | Initial | — | — | 0 | 0 |
| 1 | A₀ | +2 | 0 | 2 | 0 |
| 2 | B₀ | −1 | +1 | 1 | 1 |
| 3 | A₁ | +1 | 0 | 2 | 1 |
| 4 | B₁ | −2 | +1 | 0 | 2 |
| 5 | C₀ | 0 | −2 | 0 | 0 |

Results:

- A has run **both phases** and produced 3 tokens total.
- B has run **both phases**, reading 3 tokens and producing 2 tokens.
- C has run **once**, consuming 2 tokens.
- Both FIFOs return to their initial **0 tokens**; the phases of A, B, and C also return to the start of their cycles.
- **Peak occupancy** in this schedule is 2 tokens in FIFO A→B and 2 tokens in FIFO B→C.

We can repeat the schedule `A₀, B₀, A₁, B₁, C₀` on subsequent tokens to process continuously without growing FIFO backlogs across cycles, execution time/resources permitting.

A schedule attempting to invoke `B₁` immediately after `A₀, B₀` would be **invalid**: at that point FIFO A→B holds only 1 token whereas B₁ needs 2.

## 4. Token balance equations

An infinitely repeating pipeline must avoid any edge having a **backlog that grows forever across cycles**. For each edge `e: u → v`, total tokens produced in one whole-graph iteration must balance total tokens consumed.

Let:

- `θ_u`, `θ_v`: phase counts of source actor `u` and destination actor `v`.
- `P_{u,e} = Σ_{i=0}^{θ_u−1} p_{u,e}[i]`: tokens `u` produces on edge `e` in **one full cycle of u**.
- `C_{v,e} = Σ_{j=0}^{θ_v−1} c_{v,e}[j]`: tokens `v` consumes on edge `e` in **one full cycle of v**.
- `m_u`, `m_v`: number of **full cycles** of the two actors in one iteration of the whole-graph schedule.

Balance condition on each edge:

~~~text
m_u × P_(u,e) = m_v × C_(v,e)
~~~

Because `m` counts **actor cycles**, the number of firings of actor `v` in one iteration is:

~~~text
q_v = m_v × θ_v
~~~

This is a common pitfall: never treat `m_v` (cycle count) and `q_v` (firing count) as the same quantity when an actor has multiple phases.

### Calculating for graph A → B → C

On edge e1 (A→B):

~~~text
m_A × (2 + 1) = m_B × (1 + 2)
3 m_A = 3 m_B
=> m_A = m_B
~~~

On edge e2 (B→C):

~~~text
m_B × (1 + 1) = m_C × 2
2 m_B = 2 m_C
=> m_B = m_C
~~~

Smallest positive integer solution for cycle counts:

~~~text
m_A = m_B = m_C = 1
~~~

Therefore firing counts in one iteration are:

~~~text
q_A = 1 × 2 = 2
q_B = 1 × 2 = 2
q_C = 1 × 1 = 1

Repetition vector by firing count: q = (2, 2, 1)
~~~

Firing count and firing order are **two separate questions**. Vector `q` tells how many times each actor must run to balance; it **does not guarantee** that every permutation of those firings is valid.

### Can average rates be used?

The average production rate of A is `(2+1)/2 = 1.5 tokens/firing`. The average consumption rate of B on e1 is also `1.5 tokens/firing`. These averages can be used to check **long-term balance**, but **must not be rounded to 1 or 2 tokens** for a single firing.

For exact computation, using **integer cycle totals** and integer solutions for `m`/`q` avoids turning token relationships into fractional quantities.

### Balance does not mean executable

The balance equations are a **necessary condition** for a periodic schedule to keep edge backlogs unchanged, but **insufficient** to conclude that:

- There exists a **deadlock-free** firing order.
- It can execute within **specific finite FIFO capacities**.
- The pipeline meets **throughput/latency** requirements.
- Actors return business-correct results.

To answer those, one must examine **initial tokens**, phase sequencing, token sufficiency, capacities, and execution resources.

## 5. CSDF execution schedules and buffer capacity

### Definition of a periodic schedule

A **periodic schedule** is a valid, repeatable sequence of firings such that after every iteration:

1. Each actor's phase returns to its corresponding starting state.
2. Token counts on each FIFO return to their starting state (which may be **non-zero** if the graph has initial tokens).
3. No firing consumes when tokens are lacking or exceeds applicable FIFO capacity bounds.

In the section 3 example, the sequence:

~~~text
S = [A₀, B₀, A₁, B₁, C₀]
~~~

is a feasible periodic schedule for two FIFOs with a minimum capacity of 2 tokens each under this schedule.

### Token occupancy formula

For an edge `e`, after `t` firings in a schedule:

~~~text
occupancy_e(t)
  = initial_e
  + total tokens produced onto e in firings 1..t
  - total tokens consumed from e in firings 1..t
~~~

A valid schedule must satisfy:

~~~text
0 ≤ occupancy_e(t) ≤ capacity_e
~~~

for **every prefix** of the schedule, if the FIFO has finite capacity. At the end of the periodic cycle:

~~~text
occupancy_e(end) = occupancy_e(start)
~~~

In the example:

- `max occupancy_(A→B) = 2`.
- `max occupancy_(B→C) = 2`.
- A capacity of **2 tokens per FIFO** suffices for the chosen schedule.

The number 2 is the **peak occupancy of this specific schedule**, not a guarantee that any scheduler executing the same graph uses at most 2 tokens. If a runtime runs both phases of A consecutively, FIFO A→B can reach **3 tokens** before B reads, requiring larger capacity or blocking via backpressure.

### Distinguishing logical buffer from actual memory

"Capacity of 2 tokens" is only in **token units**. If each token holds a 4 MiB image, two tokens already take at least roughly 8 MiB of payload, excluding object overhead, headers, queue structures, and intermediate data inside actors. Both maximum token size and actual size distribution must be evaluated.

### A basic scheduling approach

Pseudocode for a simulation scheduler, after determining firing counts per actor:

~~~text
remaining[v] = q[v] for every actor v
phase[v] = predetermined starting phase

while there exists an actor with remaining[v] > 0:
    find actor v with remaining[v] > 0 and enough input tokens
                  and enough space in output FIFOs
    if none found:
        report no valid firing in current state
    execute v at phase[v]
    remaining[v] -= 1
    phase[v] = (phase[v] + 1) mod θ_v

verify occupancy and phase have returned to initial state
~~~

This is a **greedy simulation algorithm**, not a complete algorithm proving no other schedule exists: picking an actor at one step may lead to a stuck state while another choice remains runnable. More general analysis can use state-space models and constraint-solving scheduling algorithms.

### Deadlock in feedback cycles

Consider two actors X and Y:

~~~mermaid
flowchart LR
    X["X: consume 1, produce 1"] -->|eXY| Y["Y: consume 1, produce 1"]
    Y -->|eYX| X
~~~

Each actor consumes 1 token from upstream and produces 1 token downstream on every firing. The balance equations have solution `m_X = m_Y = 1`, yet **if both FIFOs start empty**, neither actor can fire: the system deadlocks immediately.

If **one initial token is placed on eXY**, Y can fire first, emitting a token onto eYX, after which X fires and restores the initial token on eXY. Thus, the same rate system with a different **initial marking** leads to different executability.

In systems with bounded FIFOs, deadlock can also appear when a producer cannot write because a FIFO is full, while the actors needed to drain that FIFO are waiting for data on another edge. Hence deadlock analysis must consider both data dependencies and resource limits.

## 6. Representing rates and phases in real-world design

### Analyze by port, not just by actor

An actor can have two input ports and one output port, for example:

~~~text
                +------------+
Events -------->| in1        |
Metadata ------>| in2  Join  |------> Enriched
                +------------+
~~~

Actor Join has three phases:

| Phase | Read Events | Read Metadata | Write Enriched |
|---:|---:|---:|---:|
| 0 | 2 | 1 | 2 |
| 1 | 1 | 0 | 1 |
| 2 | 2 | 1 | 2 |
| **Cycle total** | **5** | **2** | **5** |

The rate sequences are:

~~~text
consumeEvents   = [2, 1, 2]
consumeMetadata = [1, 0, 1]
produceEnriched = [2, 1, 2]
~~~

In phase 1, the actor requires no new token from Metadata; it can reuse **metadata stored in state**, if business semantics are designed that way. CSDF only specifies **how many tokens must pass through ports**; it does not define which metadata values are used or how the business join operates.

If phase 1 in reality may require 0 or 1 Metadata token depending on incoming records, `[1,0,1]` is no longer accurate for all cases. You must then adjust the design, add a fixed-token protocol, or choose an appropriate dynamic processing model.

### A phase is not a time window

A CSDF **phase** is a position in the firing cycle; it **does not necessarily** correspond to one second, one frame, or a fixed time window. If an actor runs slowly, the next phase arrives later too. Conversely, event-time data windows are a stream processing concept that may require watermarks and separate late-event policies.

### Phases can have different computation durations

Suppose A₀ emits 2 tokens and takes 5 ms, while A₁ emits 1 token and takes 1 ms. CSDF token rates are fixed, yet different per-phase durations affect throughput and latency. If timing analysis is needed, **execution time per phase**, scheduler details, and resource constraints must be attached.

If runtime durations vary unpredictably due to network, caching, or CPU load, static timing analysis only yields **bounds or estimates under assumptions**, not a substitute for runtime measurement.

## 7. Implementing a CSDF simulation in Java 17+

The following example uses in-memory FIFOs and the **static schedule** from section 3. The goal is to observe phase indices, input/output token counts, and buffer bounds. This is an easily testable simulator; a production system may use thread pools, an actor runtime, or a more sophisticated scheduler.

~~~java
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.Deque;
import java.util.List;

public class CsdfDemo {
    // A has 2 phases: producing 2 and 1 token respectively.
    static final int[] A_PRODUCE = {2, 1};

    // B has 2 phases: consuming 1 and 2 tokens respectively; producing 1 each time.
    static final int[] B_CONSUME = {1, 2};

    static final int CAP_AB = 2;
    static final int CAP_BC = 2;

    static int phaseA = 0;
    static int phaseB = 0;
    static int nextId = 1;

    static final Deque<Integer> ab = new ArrayDeque<>();
    // Each element of bc is ONE token containing a list of data items.
    static final Deque<List<Integer>> bc = new ArrayDeque<>();

    static void requireSpace(Deque<?> fifo, int willAdd,
                             int capacity, String edge) {
        if (fifo.size() + willAdd > capacity) {
            throw new IllegalStateException(
                "FIFO " + edge + " lacks capacity");
        }
    }

    static void fireA() {
        int produce = A_PRODUCE[phaseA];
        requireSpace(ab, produce, CAP_AB, "A->B");

        for (int i = 0; i < produce; i++) {
            ab.addLast(nextId++);
        }
        phaseA = (phaseA + 1) % A_PRODUCE.length;
    }

    static void fireB() {
        int consume = B_CONSUME[phaseB];
        if (ab.size() < consume) {
            throw new IllegalStateException("B lacks input tokens");
        }
        requireSpace(bc, 1, CAP_BC, "B->C");

        List<Integer> group = new ArrayList<>();
        for (int i = 0; i < consume; i++) {
            group.add(ab.removeFirst());
        }
        bc.addLast(List.copyOf(group)); // Exactly 1 output token.
        phaseB = (phaseB + 1) % B_CONSUME.length;
    }

    static void fireC() {
        if (bc.size() < 2) {
            throw new IllegalStateException("C needs 2 tokens");
        }
        List<List<Integer>> result =
            List.of(bc.removeFirst(), bc.removeFirst());
        System.out.println("C stored: " + result);
    }

    public static void main(String[] args) {
        // One iteration = 2 A firings + 2 B firings + 1 C firing.
        for (int cycle = 0; cycle < 2; cycle++) {
            fireA(); // A0: +2 to AB
            fireB(); // B0: -1 AB, +1 BC
            fireA(); // A1: +1 AB
            fireB(); // B1: -2 AB, +1 BC
            fireC(); // C0: -2 BC

            if (!ab.isEmpty() || !bc.isEmpty()
                    || phaseA != 0 || phaseB != 0) {
                throw new IllegalStateException(
                    "Did not return to start-of-cycle state");
            }
        }
    }
}
~~~

Run with Java 17+:

~~~text
javac CsdfDemo.java
java CsdfDemo
~~~

Output:

~~~text
C stored: [[1], [2, 3]]
C stored: [[4], [5, 6]]
~~~

**Result explanation:** In each cycle, B₀ consumes 1 integer and emits a token containing a 1-number list; B₁ consumes 2 numbers and emits a token containing a 2-number list. C reads **2 tokens** from FIFO B→C, so it prints a list containing two sublists. The data inside each token differs in size, while the token rate of B→C remains fixed at **1 token per phase of B**.

The simulation above intentionally uses a fixed schedule to avoid scheduler non-determinism while explaining the problem. To convert this into a concurrent engine, FIFO and phase updates must be synchronized to prevent races when multiple firings of the same actor touch state, and execution permission policies must preserve phase order.

### Relationship with CompletableFuture

`CompletableFuture` represents an asynchronous computation and dependencies between results. It can help execute actors or independent branches, but **does not itself understand** which phase a CSDF actor is in, how many tokens it must read, or how to prove a deadlock-free schedule.

To use `CompletableFuture` for CSDF, a coordination layer must track **phase indices, FIFO token counts, firing schedules, error states, and concurrency limits**. If each future corresponds to a batch while ignoring tokens still queued in FIFOs, producer/consumer pacing easily drifts out of sync across cycles.

### Relationship with Reactive Streams

With Reactive Streams, `Publisher` emits tokens, `Processor` can transform them, and `Subscriber` consumes at the sink. The `request(n)` mechanism lets downstream declare **demand**, enabling backpressure.

However:

- **CSDF** specifies exact **token counts per firing phase** and enables static schedule/buffer analysis.
- **Reactive Streams** specifies an **asynchronous protocol** between senders and receivers, including subscription, demand, data signals, and error/completion.
- `request(2)` is a request to receive two items from a publisher per protocol; it **does not mean** the subscriber is in "phase 0" of a CSDF actor.

A CSDF actor can be built atop a Reactive Streams library, provided **cyclic logic** and exact token-rate handling are implemented. Operators such as `buffer(2)` or `window` do not by themselves prove that the entire graph satisfies CSDF balance equations.

## 8. Designing throughput, backpressure, and distributed systems

### Data paths must stay paced

Suppose A runs cycles faster than B. Even though total tokens over each cycle of A and B match in **balance ratio**, if A fires continuously while B gets no CPU, FIFO A→B will still swell or hit its capacity limit.

Therefore distinguish:

1. **Rate consistency:** is there a cycle-count vector that balances tokens on all edges?
2. **Liveness:** is there a feasible firing schedule with the chosen initial tokens and bounds?
3. **Boundedness:** can token backlogs remain finite during long-running execution?
4. **Throughput:** can actors process fast enough to meet real-world demand?
5. **Latency:** how long does it take from a token entering A to the related result leaving C?

A balanced periodic schedule helps analyze (1)–(3); (4)–(5) require additional information about processing times and resources.

### Backpressure in bounded-FIFO implementations

When B cannot accept more because output FIFO B→C lacks space, B can block; then A can also block because FIFO A→B becomes full. This is pressure propagating upstream from the sink. Implementation mechanisms include:

- Bounded-capacity FIFOs with conditional write access.
- Semaphores/credits for the number of tokens allowed to be produced.
- Reactive Streams demand if all components support the appropriate protocol.
- Durable queues when bursts must be absorbed, paired with backlog control policies.

Never assume an "unbounded" queue is always safe: a speeding source or degraded sink can exhaust RAM, even though CSDF rate equations balance per cycle.

### When an actor is distributed

Across multiple workers, you must manage:

- **Logical per-actor phase order:** phase 0 and phase 1 must not be reordered by retries or early completions if semantics require sequential phases.
- **Keys/partitions:** when replicating an actor, each replica may need independent phase state per key, or a shared coordinator if token rates are defined globally for the actor.
- **Data transport:** tokens can be delayed over the network; a schedule valid in token counts does not guarantee token arrival times.
- **Identifiers and retries:** attach sequence/batch/phase IDs to detect duplicate sends, recover from checkpoints, and avoid applying side effects twice.
- **Sink durability:** acknowledging that a firing finished processing does not automatically mean results were committed in the target system.

CSDF is most useful when **rate patterns are known and stay stable**. If an actor arbitrarily changes token counts based on data conditions or modifies operational configuration while the graph is running, the balance and static-schedule proofs must be re-evaluated.

## 9. CSDF compared with other dataflow models

| Model | Token count rule per firing | Strengths | Caveats |
|---|---|---|---|
| **SDF** (Synchronous Dataflow) | Constant per port on every firing | Simple static analysis, easy scheduling | Hard to describe firing-level periodic rate variations |
| **CSDF** (Cyclo-Static Dataflow) | Integer sequence across a **phase cycle** | Expresses periodic cadences while remaining statically analyzable | Does not naturally describe branches with data-dependent token rates |
| **Parameterized dataflow** | Depends on configuration parameters under controlled rules | Supports changing modes/rates between iterations | Parameter update conditions and analyzability need separate modeling |
| **Dynamic dataflow** | Can depend on token values or runtime state | Flexible for conditional branches and uneven load | Hard to prove static schedules and buffers for all inputs |
| **Reactive Streams** | Emit/receive protocol via `request(n)`; operators govern rates | Coordinates async streams and backpressure | Does not inherently provide CSDF phase equations |

SDF can be viewed as a **special case of CSDF** with one phase per actor. Conversely, a multi-phase CSDF actor can sometimes be represented by a composition of SDF actors or by **coalescing one cycle** into a larger task for analysis; however, the transformation must preserve token dependencies, FIFO behavior, and state. Coarsely merging phases can lose mid-cycle pipelining opportunities.

## 10. Common misconceptions

1. **Confusing CSDF with "any looping stream".** The defining property is **fixed phase-based token rate sequences**, not merely a continuously emitting source.
2. **Treating one actor cycle as one firing.** Actor A having two phases means **2 firings** are needed to complete one cycle; variables `m` and `q` must be kept distinct.
3. **Averaging and rounding token counts.** An average of 1.5 tokens/firing does not let a real firing read 1.5 tokens.
4. **Assuming total token balance makes every schedule valid.** B₁ can still starve for tokens even when the full cycle balances.
5. **Checking only end-of-cycle token counts.** A schedule can drive a FIFO negative mid-cycle or exceed capacity before returning to its initial level.
6. **Ignoring initial tokens on loops.** A cycle with balanced equations can still deadlock because no actor can fire first.
7. **Letting concurrent firings of the same actor swap phases freely.** Two concurrent tasks sharing phase state can produce wrong token rates even if each handles its data properly.
8. **Equating CSDF with CompletableFuture/Reactive Streams.** They can be used for implementation, but their contracts and analysis scopes differ.
9. **Confusing token count with byte count.** A single token can hold a large batch; buffer sizing must factor in actual payload size.
10. **Assuming static schedules solve all reliability concerns.** Checkpointing, retries, idempotency, and sink commits still require separate design.

## 11. Practice exercises

### Exercise 1 — Balancing on a single edge

Actor P has production cycle `[1, 2, 3]` tokens; actor Q has consumption cycle `[2, 2]` tokens. Find the smallest positive integer cycle counts `m_P, m_Q` that balance both sides. Deduce the firing counts `q_P, q_Q`.

**Suggested solution:**

~~~text
P produces 1+2+3 = 6 tokens/cycle.
Q consumes 2+2 = 4 tokens/cycle.
6 m_P = 4 m_Q -> m_P = 2, m_Q = 3.
q_P = 2×3 = 6 firings; q_Q = 3×2 = 6 firings.
~~~

Note: both actors have **6 firings** in one joint iteration, yet each actor completes **a different number of cycles**.

### Exercise 2 — Checking schedules and FIFOs

Reusing the A→B→C graph from section 3, evaluate two schedules:

~~~text
Schedule 1: A₀, B₀, A₁, B₁, C₀
Schedule 2: A₀, A₁, B₀, B₁, C₀
~~~

Answer:

- Does each schedule satisfy **sufficient input tokens** if FIFOs are unbounded?
- If FIFO A→B is given capacity **2 tokens**, which schedule can run?
- What is the peak occupancy of FIFO A→B in each schedule?

**Hint:** Schedule 1 has peak 2. Schedule 2 must hold 3 tokens simultaneously after A₁; if FIFO A→B has capacity 2, A₁ cannot fire at that position.

### Exercise 3 — Balanced yet deadlocked

Two actors X and Y form a loop X→Y→X. Both have one phase, consuming 1 token and producing 1 token per firing. Initially both FIFOs are empty. Check the balance equations and explain why the runtime cannot make progress. Propose an initial token state allowing the two actors to alternate.

**Hint:** The balance solution is one X firing and one Y firing. Adding **one initial token** on edge X→Y lets Y run first, then X.

### Exercise 4 — Distinguishing CSDF from dynamic dataflow

Actor R reads 1, 2, 1, 2, ... tokens in turn according to a fixed configuration. Actor S reads 1 token if a record has `type="simple"`, and reads 3 tokens if `type="complex"`. Determine which actor fits CSDF better, and why a simple static phase pattern cannot be assigned to S if record types arrive in arbitrary order.

### Exercise 5 — Adding a real-world sink

In the Java example, replace `System.out.println` with a batch write to a database. State:

- When is a firing of C considered successful: when calling the API, receiving the response, or durably committing?
- If the commit succeeds but the response is lost, which key should retries use to avoid duplicate writes?
- If the sink is slow, how many tokens/bytes should be bounded in FIFO B→C before throttling the source?

### CSDF design checklist

Before finalizing a CSDF graph, confirm:

- Each actor has its phase cycle and token rates **on every port** completely defined.
- Token rates **do not vary with data content** across the described phases.
- Balance equations have positive integer solutions for cycle counts; firing counts are derived properly from cycle lengths.
- Test schedules only fire when inputs and output capacity are sufficient.
- Phase states and FIFO token counts return to corresponding states after one joint schedule cycle.
- For graphs with cycles, initial tokens and liveness have been analyzed.
- Buffers are measured in both **token counts** and actual data sizes.
- The runtime enforces backpressure, error handling, retries, and strict phase ordering.
- Assumptions about speed, resources, and execution time are kept separate from balance equation correctness.

Once you master these points, you can use CSDF to design pipelines with periodically varying production/consumption cadences while keeping **token balance, execution schedules, and buffer needs predictable**. This is a valuable foundation before optimizing schedulers, moving to distributed processing, or integrating those actors with `CompletableFuture` and `Reactive Streams`.
