# Synchronous Dataflow (SDF) and the Meaning of Fixed Rates

## 1. What problem does Synchronous Dataflow solve?

**Synchronous Dataflow (SDF)** is a dataflow programming model in which **the number of tokens consumed and produced on each port of a processing node is known in advance and constant on every firing of that node**. By knowing these *rates* beforehand, the system can compute firing counts for each node, determine a repeating execution schedule, and estimate buffer capacities between nodes at design time.

SDF is particularly well-suited for computations with fixed structure, such as digital signal processing, audio block transforms, tile-based image processing, and periodic data processing pipelines. It is a specific model within **DATAFLOW_PROGRAMMING**: tasks are connected by a data dependency graph, and values flowing through the graph determine which steps have enough inputs to run.

In this lesson, we distinguish **fixed token rates** from real-time execution speed, set up balance equations, find static schedules, calculate buffer requirements, identify deadlocks, and apply SDF thinking to a simple Java program.

> The word **"synchronous"** in *Synchronous Dataflow* primarily refers to the determinism of **token counts per firing**; it **does not mean** all nodes must run on the same thread, at the exact same wall-clock instant, or on a physical clock tick. SDF does not by itself guarantee real-time deadlines.

## 2. Foundational components of SDF

An SDF graph consists of:

| Component | Meaning | Example |
| --- | --- | --- |
| **Actor (node)** | Computation executed when triggered (*fired*). | Sample decoder, filter, summer, output writer. |
| **Edge** | Connects an output port to an input port. | From sample reader to filter. |
| **Token** | Unit of data stored on an edge. | A float, a frame, a data structure. |
| **FIFO buffer** | Queue holding tokens not yet consumed by the downstream actor. | Queue between A and B. |
| **Consumption rate** | Number of tokens an actor takes from an input port **per firing**. | B takes 2 tokens from A. |
| **Production rate** | Number of tokens an actor places onto an output port **per firing**. | A outputs 3 tokens to B. |
| **Initial tokens / delays** | Tokens present before the execution schedule starts. | An initial state value on a feedback edge. |
| **Firing** | One execution of an actor's transform, consuming/producing the declared token counts. | B consumes 2 samples and creates 1 sum. |

An actor **is enabled** when all input ports have at least the required number of tokens. In the classical SDF model, each firing consumes exactly the specified number of tokens and produces exactly the specified number of tokens; the payload values inside tokens can vary between runs.

Example:

```mermaid
flowchart LR
    A["Actor A<br/>Produces 3 tokens/firing"] -->|"p=3; c=2"| B["Actor B<br/>Consumes 2, produces 1"]
    B -->|"p=1; c=3"| C["Actor C<br/>Consumes 3, produces 1"]
```

On edge `A → B`:

- Each time **A fires**, A **produces 3 tokens** onto this edge.
- Each time **B fires**, B **consumes 2 tokens** from this edge.

On edge `B → C`:

- Each time **B fires**, B **produces 1 token**.
- Each time **C fires**, C **consumes 3 tokens**.

The numbers 3, 2, 1, 3 are **tokens per firing**; they do not have units of "tokens/second". Processing speed in seconds also depends on actor execution time, the scheduler, resources, and data supply speed.

### 2.1. An actor can have multiple ports

For example, a `JoinSamples` node has two input ports: each run requires 2 tokens on the left and 1 token on the right, then outputs 1 result token. It only fires when **both ports have enough tokens**. Having thousands of tokens on one port cannot compensate for the other port being empty.

```mermaid
flowchart LR
    L["Left source"] -->|"c=2"| J["JoinSamples"]
    R["Right source"] -->|"c=1"| J
    J -->|"p=1"| O["Result"]
```

In large graphs, rates must be specified **per port/edge**, rather than assigning one uniform rate to the whole actor.

### 2.2. Fixed rates do not mean fixed values

An actor taking 2 audio samples and producing 1 average value still adheres to SDF even though the average value changes continuously. An actor taking 1 event and **sometimes outputting 0, sometimes outputting 1 event** has a data-dependent production rate, so it is no longer a pure SDF actor under that output contract.

One can still wrap the condition inside **one output token that always exists**, such as `Optional<Event>` or `{valid: boolean, event: ...}`. Thus token count stays fixed, though downstream must understand that a token may carry a "no useful value" state.

## 3. Why must production and consumption rates be balanced?

Reconsider the graph:

```text
A --(produce 3 / consume 2)--> B --(produce 1 / consume 3)--> C
```

If A runs once and B runs once, 1 token remains left over on edge A→B. If `A, B` repeats forever, the A→B queue grows by 1 token each round. The system may run temporarily, but **there is no periodic schedule with bounded backlog** if such a firing ratio continues.

For the token count on every edge to **return to its initial level** after a processing cycle, total production must equal total consumption on that edge. Let:

- `q_A, q_B, q_C`: number of times actors A, B, C fire in one cycle;
- `p_e`: number of tokens produced on edge `e` each time the producer fires;
- `c_e`: number of tokens taken from edge `e` each time the consumer fires.

The **balance equation for each edge** is:

\[
q_{\mathrm{source}(e)}\,p_e
=q_{\mathrm{target}(e)}\,c_e.
\]

Applying to both edges:

\[
\begin{aligned}
3q_A &= 2q_B,\\
1q_B &= 3q_C.
\end{aligned}
\]

The smallest positive integer solution is:

\[
\boxed{(q_A,q_B,q_C)=(2,3,1).}
\]

This means in **one minimal balanced cycle**:

- A must fire **2 times**, producing a total of `2 \times 3 = 6` tokens to B.
- B must fire **3 times**, consuming `3 \times 2 = 6` tokens from A and producing `3` tokens to C.
- C must fire **1 time**, consuming `3` tokens from B and producing 1 result.

The vector `q=(2,3,1)` is called the **repetition vector**. All components can be multiplied by the same positive integer for a larger cycle, such as `(4,6,2)`; however, the smallest vector is more convenient for scheduling a basic cycle.

**Key point:** the repetition vector answers "**how many times each actor runs**", not "**in what order they run**". To construct a valid schedule, one must still verify sufficient tokens at the moment each actor fires.

## 4. Static scheduling and calculating buffer capacities

Assume both FIFOs start empty. One **valid static schedule** for repetition vector `(2,3,1)` is:

```text
A → B → A → B → B → C
```

At each step, an actor only fires when its input edges have enough tokens. The occupancies of the two FIFOs evolve as follows:

| Step | Actor just fired | FIFO A→B left | FIFO B→C left | Explanation |
| ---: | --- | ---: | ---: | --- |
| 0 | Not yet run | 0 | 0 | Both FIFOs start empty. |
| 1 | A | 3 | 0 | A produces 3 tokens. |
| 2 | B | 1 | 1 | B consumes 2, produces 1. |
| 3 | A | 4 | 1 | A produces 3 more. |
| 4 | B | 2 | 2 | B consumes 2, produces 1. |
| 5 | B | 0 | 3 | B consumes 2, produces 1. |
| 6 | C | 0 | 0 | C consumes 3, produces 1 final result. |

After the cycle, both FIFOs return to their initial level of **0 tokens**. When repeating the schedule `A B A B B C`, token backlog does not grow across cycles.

With **this schedule** and both FIFOs initially empty:

- FIFO `A→B` requires a capacity of at least **4 tokens**.
- FIFO `B→C` requires a capacity of at least **3 tokens**.
- C produces **1 result token per cycle**.

Another schedule such as `A A B B B C` is also valid, but FIFO A→B must hold a peak of **6 tokens**. Choosing a suitable firing order can reduce memory needs without changing actors or the repetition vector.

### 4.1. What is a valid schedule?

For a firing to be valid, before running the actor, each input FIFO must hold at least the number of tokens the actor will consume. If the system uses bounded-capacity FIFOs, output FIFOs must also have enough space for the tokens about to be produced, or an equivalent synchronization mechanism must exist.

**Not every** ordering containing the right counts of A, B, and C is valid. For example, `B A A B B C` starts with B when FIFO A→B is empty; it cannot execute.

SDF allows determining schedules via static analysis because rates are known. However, whether the actual scheduler runs sequentially, runs multiple actors in parallel, or wraps actors as separate tasks remains an implementation decision.

### 4.2. Bounded buffer condition and processing pace

When a valid periodic schedule exists, net token change on every edge is 0 and intermediate token levels within a cycle are bounded, so **that schedule can repeat with finite buffer capacity**. Yet if the input is a physical device emitting continuously faster than the CPU can process, a queue at the external boundary outside SDF can still grow; backpressure, source control, or appropriate buffering/storage is needed.

Also distinguish:

- **Fixed rate:** how many tokens each firing consumes/produces.
- **Firing frequency:** how many times an actor actually fires per second.
- **Throughput:** number of completed tokens/results per second.
- **Latency:** time it takes a token to travel from input to its corresponding output.
- **Buffer capacity:** number of tokens that can be stored on an edge at one time.

SDF helps deduce relationships **in terms of token counts**; to commit to deadlines, execution times, schedulability, resource contention, and emission sources must still be analyzed.

## 5. From balance equations to the repetition vector

For a graph with many actors and edges, balance equations can be written in matrix form:

\[
\Gamma q = 0.
\]

Where `q` is the firing count vector of the actors; each row of the topology matrix `\Gamma` corresponds to an edge and has `+p_e` in the producing actor's column, `-c_e` in the consuming actor's column, and 0 elsewhere. We seek a **positive integer solution** so that every actor participates in a cycle.

In the A→B→C example:

\[
\Gamma=
\begin{bmatrix}
3 & -2 & 0\\
0 & 1 & -3
\end{bmatrix},
\qquad
\Gamma
\begin{bmatrix}
2\\3\\1
\end{bmatrix}
=
\begin{bmatrix}
0\\0
\end{bmatrix}.
\]

Typical practical steps:

1. Specify production and consumption rates on **each edge**.
2. Form equations `p_e q_{\mathrm{src}} = c_e q_{\mathrm{dst}}`.
3. Solve the system to find firing ratios between actors.
4. Clear denominators and take the positive integer vector with greatest common divisor equal to 1.
5. Check **whether an actually executable firing schedule exists** given initial tokens and buffers.
6. From that schedule, compute peak tokens on each edge and verify memory requirements.

### 5.1. What if no positive repetition vector exists?

Suppose two actors form a cycle:

```text
A --(p=2, c=3)--> B
B --(p=2, c=1)--> A
```

The equations require:

\[
2q_A=3q_B,\qquad 2q_B=q_A.
\]

Substituting `q_A=2q_B` into the first equation gives `4q_B=3q_B`, implying only `q_B=0`. No **positive integer** solution exists for both actors. Therefore **it is impossible** to repeat a cycle returning every edge to its initial token count: the production/consumption ratios are incompatible. Adding initial tokens cannot fix this long-term ratio inconsistency.

An SDF graph can be **rate-inconsistent** (*inconsistent*) even when every individual node follows fixed rates.

### 5.2. Having a repetition vector can still deadlock

Consider a dependency cycle:

```mermaid
flowchart LR
    A["A: takes 1, produces 1"] -->|"1:1; initially 0 tokens"| B["B: takes 1, produces 1"]
    B -->|"1:1; initially 0 tokens"| A
```

The system of equations has solution `q=(1,1)`. But if **both edges are empty**, A must wait for B and B must wait for A. Neither actor can fire: **deadlock right at the start**.

If there is **1 initial token** on edge B→A, A can run first, producing a token for B; B runs next and returns a token to B→A. We obtain the periodic schedule `A B`. Initial tokens act as state or delay in the feedback loop.

**Conclusion on conditions:** rate balance is an important condition for constructing a periodic schedule with stable token counts, but **not sufficient** to guarantee executability, deadlock-freedom, or buffer capacity compliance. Initial tokens, firing order, and storage capacity must also be considered.

## 6. Practical Java example: simulating an SDF schedule

The following example implements the exact A→B→C graph analyzed above:

- **A:** produces exactly **3 tokens** per firing; tokens are sequential integers 1, 2, 3, ...
- **B:** takes exactly **2 tokens** from FIFO A→B, sums the two values, and produces exactly **1 token** to FIFO B→C.
- **C:** takes exactly **3 tokens** from FIFO B→C and sums them into **1 final result**.

The program uses `ArrayDeque` to simulate the two FIFOs, then executes **one static cycle** `A B A B B C`. Save as `SdfScheduleDemo.java` and run with Java 11 or later.

```java
import java.util.ArrayDeque;
import java.util.Deque;

public final class SdfScheduleDemo {

    private static int fireA(Deque<Integer> ab, int next) {
        // Production rate on edge A -> B: 3 tokens/firing.
        for (int i = 0; i < 3; i++) {
            ab.addLast(next++);
        }
        return next;
    }

    private static void fireB(Deque<Integer> ab, Deque<Integer> bc) {
        // Consumption rate from A: 2; production rate to C: 1.
        if (ab.size() < 2) {
            throw new IllegalStateException("B lacks tokens");
        }
        int first = ab.removeFirst();
        int second = ab.removeFirst();
        bc.addLast(first + second);
    }

    private static int fireC(Deque<Integer> bc) {
        // Consumption rate from B: 3; output production rate: 1.
        if (bc.size() < 3) {
            throw new IllegalStateException("C lacks tokens");
        }
        return bc.removeFirst() + bc.removeFirst() + bc.removeFirst();
    }

    public static void main(String[] args) {
        Deque<Integer> ab = new ArrayDeque<>();
        Deque<Integer> bc = new ArrayDeque<>();

        int next = 1;
        int result = 0;
        int maxAB = 0;
        int maxBC = 0;

        // Repetition vector (A=2, B=3, C=1).
        // This is a valid schedule with both FIFOs initially empty.
        String schedule = "ABABBC";

        for (char actor : schedule.toCharArray()) {
            switch (actor) {
                case 'A':
                    next = fireA(ab, next);
                    break;
                case 'B':
                    fireB(ab, bc);
                    break;
                case 'C':
                    result = fireC(bc);
                    break;
                default:
                    throw new IllegalArgumentException("Unknown actor: " + actor);
            }

            maxAB = Math.max(maxAB, ab.size());
            maxBC = Math.max(maxBC, bc.size());
        }

        if (!ab.isEmpty() || !bc.isEmpty()) {
            throw new IllegalStateException("Cycle not balanced");
        }

        System.out.println("result=" + result);
        System.out.println("peak A->B=" + maxAB);
        System.out.println("peak B->C=" + maxBC);
    }
}
```

Expected output:

```text
result=21
peak A->B=4
peak B->C=3
```

Data trace: A creates 1,2,3; B adds 1+2 to get 3; A creates 4,5,6; B adds 3+4 to get 7 then 5+6 to get 11; C adds `3 + 7 + 11 = 21`. Both FIFOs end empty and can continue the cycle with the next six values.

**Intentional demo limitations:** `ArrayDeque` is an in-memory queue with no capacity limit or backpressure signals; the program manually selects a schedule and runs **sequentially**. It illustrates token accounting and static scheduling, not a full SDF runtime, nor does it provide multithreaded scheduling, deadlines, checkpointing, or fault tolerance. Moving to a distributed system requires designing state, data delivery, and recovery mechanisms.

## 7. What benefits do fixed rates bring?

### 7.1. Schedules can be computed before running

With known rates, an analysis tool can construct the **repetition vector** and thereby find a valid schedule before receiving real data. When laying out a periodic schedule, the runtime rarely has to re-decide dependency order per token.

In signal processing systems, this is a significant advantage: filter blocks, spectral transforms, decoders, and data sinks typically have predetermined sample/block sizes. A well-chosen static schedule eliminates unnecessary coordination overhead.

### 7.2. Easy prediction of internal buffer capacities

Once a schedule and initial token counts are known, we can simulate token levels on each FIFO and compute **peak occupancy**. If maximum token sizes are known in advance, we can further estimate memory bounds.

Note: a FIFO needing 4 **tokens** does not mean it needs 4 **bytes**. A token can be an image, an audio frame, or an object with variable-sized data. To guarantee memory limits, you must know the **maximum byte size** of tokens and the runtime's management overhead.

### 7.3. Catching modeling errors earlier

Balance equations detect inconsistent rate cycles before actual execution. Checking schedules and initial tokens exposes potential deadlocks. These analyses are especially helpful when pipelines are auto-generated or deployed to memory-constrained embedded systems.

### 7.4. Supporting order, parallelism, and resource mapping optimization

The schedules `A B A B B C` and `A A B B B C` have the same repetition vector yet different buffer requirements. On large graphs, one can jointly optimize for memory, context switches, latency, and throughput, or partition actors across multiple cores.

**A static schedule does not force sequential execution:** if two actors have sufficient inputs and no resource conflict, the scheduler can run them concurrently. However, choosing a parallel schedule must ensure data dependencies and required FIFO ordering are never broken.

## 8. Which data types suit and do not suit SDF?

| Problem type | Fit with SDF | Reason |
| --- | --- | --- |
| Fixed-block audio filtering | **High** | Input/output sample counts per processing step are known beforehand. |
| Fixed-ratio sample rate conversion | **High** | Port rates can be expressed as integer constants. |
| Fixed-size tile image processing chain | **High when token size stays stable** | FIFOs can be scheduled and pre-allocated; per-tile memory must be checked. |
| Content-dependent transform or compression | **Low or needs extended model** | Produced token counts can vary with data. |
| Event filter with 0 or 1 output | **Not pure SDF if using variable output** | Production rate is no longer fixed across firings. |
| Keyed event join with unpredictable arrivals | **Usually low** | Matched record counts and state retention vary with data. |
| ETL where post-transform row count varies wildly | **Needs careful evaluation** | Pipeline is still dataflow, but assigning fixed production rates is hard. |
| Graph with feedback loop and deterministic state | **Conditional** | Must have initial tokens and a deadlock-free schedule. |
| Receiving events from bursty sources | **Conditional** | Internal token rates can be fixed, but variability at the input boundary must be handled. |

### 8.1. Audio example: sample rate conversion

Suppose a `DecimateBy2` actor **consumes 2 samples** and **outputs 1 properly filtered sample** per firing. A `Source` actor produces **4 samples** per firing, and a `Sink` actor takes **2 samples** per firing:

```mermaid
flowchart LR
    S["Source: outputs 4"] -->|"4 : 2"| D["DecimateBy2: takes 2, outputs 1"]
    D -->|"1 : 2"| K["Sink: takes 2"]
```

Equations:

\[
4q_S = 2q_D,\qquad 1q_D = 2q_K.
\]

The smallest positive integer repetition vector is `(q_S,q_D,q_K)=(1,2,1)`. The schedule `S, D, D, K` forms a balanced cycle. Thanks to deterministic rates, we know how many samples arrive and leave in one processing block.

To make claims about **48 kHz → 24 kHz**, one must add assumptions about sampling time and actual firing frequency. The numbers 4, 2, 1 on the graph only reflect **tokens per firing**, which is insufficient by itself to state physical frequencies.

### 8.2. When output volume depends on content

Suppose a sentence splitter takes 1 paragraph and can produce 0, 1, or 20 sentences depending on content. Externally, if each sentence is represented as **a separate token**, the production rate varies, so pure SDF no longer holds. There are three options:

1. Package the **entire sentence list** into exactly **one token** of type `List<Sentence>`; the token rate stays 1, though byte size and internal processing time vary.
2. Use a dataflow model with dynamic or parameterized rates, if supported by the engine.
3. Split the pipeline into a fixed SDF domain and a dynamic event-processing domain, connected across a boundary with clear data contracts, buffers, and backpressure policies.

The choice depends on data size predictability, latency, and engine characteristics. Never distort semantics by pretending "output is always one token" merely to force a static schedule.

## 9. Distinguishing SDF from related models and APIs

| Model/tool | What it models | Key difference from SDF |
| --- | --- | --- |
| **SDF** | Graph with **fixed production/consumption rates per firing**. | Allows analyzing repetition vectors and periodic schedules. |
| **CSDF (Cyclo-Static Dataflow)** | Rates can vary across **fixed phases repeating periodically**. | Overall predictable, though per-firing rate can depend on phase. |
| **Dynamic Dataflow** | Rates/execution branches can depend on tokens or runtime state. | More flexible, but hard to schedule and bound buffers purely statically. |
| **Reactive Streams** | Publisher/subscriber protocol, `request(n)` demand, and completion/error signals. | Solves backpressure and stream exchange; does not require fixed rates per processing step. |
| **CompletableFuture** | Dependencies between asynchronous computations yielding a single result or error. | Useful for finite task DAGs; does not itself provide SDF analysis or FIFO streaming. |
| **Synchronous function-call pipeline** | Statement order and results flow through direct calls. | Executes sequentially without token protocols or declared rates. |

**CSDF** is useful when an actor has periodic phases, such as outputting 2 tokens on the first firing, 3 tokens on the second, and repeating `2,3,2,3,...`. That is not classical SDF on a per-firing basis, yet periodicity enables cycle-level analysis. Conversely, an actor outputting `0` or `N` depending on actual data has no fixed rate cycle from source code alone unless constrained further.

With **Reactive Streams**, the receiver requests data via `request(n)` so the sender does not push beyond committed demand. SDF is a model of **rates and computation schedules**; it does not prescribe a demand protocol, cancellation, or unbounded-buffer management across services. The two approaches can complement each other when implementing streaming pipelines.

In Java, actor `B` in our lesson could use a `Flow.Processor` or an operator from a Reactive Streams library to receive and emit data, but the library **does not automatically know** that "B always consumes 2 and produces 1" unless the application explicitly models or enforces that rule. Similarly, composing `CompletableFuture.thenCombine` expresses dependencies, but is insufficient to claim SDF and a repetition vector.

## 10. Do fixed rates automatically solve backpressure?

**No.** Fixed rates let you calculate token counts after each firing and maximum buffer levels **within a chosen periodic schedule**, but they do not force external systems to supply or accept data at execution speed.

Suppose a source emits **1,200 tokens/second** from an external device, while the entire pipeline can sustainably process at most **900 tokens/second**. If the source cannot slow down, backlog outside or at the pipeline boundary grows by approximately:

\[
\Delta Q(t)\approx (1200-900)t=300t\ \text{tokens}.
\]

After 60 seconds, backlog grows by roughly **18,000 tokens**, assuming the mismatch persists with no drop or diversion mechanism.

Practical options are:

- **Backpressure:** slow down the source when the protocol permits.
- **Bounded buffer + overflow policy:** explicitly specify blocking, dropping samples, keeping latest, or failing when full.
- **Durable queue:** persist data in a broker/disk if bursts must be absorbed, while controlling consumption speed.
- **Increase processing capacity:** optimize the critical path, batching, or parallelism if dependencies and state permit.
- **Design around quality targets:** in real-time audio/video, controlled quality degradation or frame dropping is sometimes better than unbounded latency growth.

Buffers between internal SDF actors can be pre-allocated according to the schedule, but **system boundary buffers** still need to account for uneven load and external services.

## 11. Designing SDF with cycles and timing requirements

A pipeline with feedback, such as filter state updates or iterative algorithms, can contain graph cycles. To make the model executable, you must specify:

- **Initial tokens:** on which edges, carrying what values, and representing what state.
- **Rates:** production and consumption on every edge around the entire loop.
- **Schedule:** ensuring no actor waits for a token that the cycle itself cannot yet produce.
- **State and error policy:** when recovery or restarts are required.

If the system has hard deadlines, having a repetition vector and bounded buffers only solves **the data-structure aspect**. You still need to analyze actor worst-case execution time, communication time, execution priorities, CPU contention, jitter, late-arriving data, and end-to-end deadlines.

For instance, an actor with a `2 tokens in, 1 token out` contract might take 1 ms on normal data but 100 ms on a complex conditional branch. It **still satisfies SDF rate rules**, yet the schedule alone cannot certify that the system reaches 1,000 firings/second.

## 12. Process for designing and verifying an SDF graph

### Step 1 — Define the token unit and actor boundaries

Is a token one sample, a 256-sample block, or one frame? This unit directly affects rates and memory footprint. Choose clear contracts for data types and maximum token sizes if memory guarantees are needed.

### Step 2 — Assign rates to every input/output port

Determine how many tokens each actor consumes/produces **per firing**. For operators with conditional branches, verify whether cardinality is truly fixed or requires another model. Never estimate rates from measured averages when actual outputs vary.

### Step 3 — Find the repetition vector

Set up `p_e q_{\mathrm{src}}=c_e q_{\mathrm{dst}}` for all edges. Find the smallest positive integer solution. If the equations conflict, revisit rate design or actor boundaries; do not try to schedule a rate-inconsistent graph.

### Step 4 — Determine initial tokens, schedule, and peak buffers

Attempt to schedule only actors with enough inputs and output space. For cyclic graphs, examine initial tokens to avoid deadlock. Simulate occupancy on every FIFO and confirm it returns to its initial level after each cycle.

### Step 5 — Measure timing and scalability

Measure per-firing duration, pipeline latency, actual throughput, memory contention, and the critical path. Determine whether running actors in parallel helps, or if scheduling/data-transfer overhead outweighs the gain.

### Step 6 — Design the interface with the outside world

Determine whether the source can be throttled, how much the sink can absorb, which buffers are allowed to fill, whether errors trigger retries or data loss, and how backlog is monitored. If distributed, address partitioning, checkpointing, fault recovery, and side-effect guarantees.

## 13. Self-check exercise

**Problem:** given three actors `Source`, `Transform`, and `Sink`:

- `Source` produces **4 tokens** per firing.
- `Transform` consumes **2 tokens** from Source and produces **3 tokens** to Sink per firing.
- `Sink` consumes **3 tokens** per firing.
- Initially both FIFOs are empty.

Find the smallest positive integer repetition vector, one valid static schedule, the peak token count on each FIFO in that schedule, and explain why token counts do not grow across cycles.

**Suggested solution:**

On edge `Source → Transform`:

\[
4q_S=2q_T \ \Rightarrow\ q_T=2q_S.
\]

On edge `Transform → Sink`:

\[
3q_T=3q_K \ \Rightarrow\ q_K=q_T.
\]

Thus the **smallest repetition vector** is:

\[
\boxed{(q_S,q_T,q_K)=(1,2,2).}
\]

One valid schedule: `Source → Transform → Sink → Transform → Sink`. After Source runs, the first FIFO holds 4 tokens; after the first Transform, 2 remain in the first FIFO and 3 appear in the second; Sink takes 3; the second Transform consumes the remaining 2 and creates 3; Sink takes 3. Peak occupancies are **4 tokens and 3 tokens**, respectively. Both FIFOs return to empty at the end of the cycle.

**Follow-up question:** if `Transform` sometimes produces only **1 token** instead of 3, does the repetition vector formula above still apply as-is? When an actor's output volume varies with content, consider a dynamic dataflow model or changing the token contract to keep token counts fixed.

## 14. Key takeaways

**SDF uses fixed token counts per firing to turn a dataflow graph into a model analyzable before execution.** Balance equations yield the **repetition vector**; checking token availability and initial tokens establishes a **valid schedule**; simulating the schedule calculates **buffer capacities**. These properties are highly valuable for pipelines with uniform data sizes and deterministic processing relationships.

**Fixed rates do not mean fixed real-time speed**, do not automatically guarantee deadlock-freedom in cycles, and do not replace backpressure, fault tolerance, or external source control. When output varies with data, choose a more flexible dataflow model or redesign token units and actor boundaries to preserve the SDF contract.
