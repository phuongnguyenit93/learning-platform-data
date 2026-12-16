# Token Rates and How They Differ from Time-Based Rates

In **Synchronous Dataflow (SDF)**, actors exchange data via tokens on the edges of a graph. Each time an actor executes (*firing*), it consumes and produces a predetermined number of tokens. Numbers such as "produce 2 tokens" or "consume 3 tokens" describe **the amount of data per firing**; they do not directly state how many times an actor runs in one second.

This is a crucial point to grasp when designing synchronous dataflow graphs in the **DATAFLOW_PROGRAMMING** module. We must separate **token ratios per firing** from **execution rates over time**. Token ratios determine dependency relationships, actor iteration counts, and repeatable execution schedules. Time-based rates also depend on processing duration, resources, execution schedules, data transfer, and system limits.

## 1. Two Different Meanings of the Word "Rate"

In an SDF graph, an edge connecting actor A to actor B might state:

- A produces **2 tokens per firing**;
- B consumes **3 tokens per firing**.

Those are the edge's **production rate** and **consumption rate**. They are fixed integer token quantities for each actor execution under the SDF model.

Conversely, when measuring the system over time, we might say A performs 100 firings per second, emitting 200 tokens per second; B performs roughly 66.7 firings per second and consumes 200 tokens per second. These are **firing frequency** and **throughput**. They carry time units, such as `firings/s` or `tokens/s`.

| Quantity | Meaning | Typical unit | Determined by |
| --- | --- | --- | --- |
| Production rate | Number of tokens an actor produces per firing | token/firing | SDF contract of the edge |
| Consumption rate | Number of tokens an actor takes from each edge per firing | token/firing | SDF contract of the edge |
| Firing count | Number of times an actor runs in one schedule cycle | firing/iteration | Balance equations and repetition vector |
| Firing frequency | Number of times an actor runs per unit time | firings/s | Execution schedule and execution duration |
| Throughput | Number of tokens or completed results per unit time | tokens/s, results/s | Execution capacity of the whole pipeline |
| Latency | Time from an input to its corresponding result | ms, s | Dependency path, processing time, and queues |

**A production rate of 2 tokens/firing does not mean 2 tokens/second.** To convert to tokens/second, one must know how many firings the actor performs in one second.

The term **synchronous** in SDF refers to the fact that the numbers of tokens consumed and produced per firing are determined in advance. It does not mean all actors fire simultaneously on the same clock tick or that every firing is separated by a fixed time interval. The scheduler may execute firings sequentially or in parallel; actual timing is a separate scheduling and performance concern.

## 2. Token Ratios on an SDF Edge

In the basic SDF model, each actor has input and output ports. Each firing consumes/produces fixed numbers of tokens on each edge. For example:

```mermaid
flowchart LR
    A["Actor A<br/>produce 2 tokens/firing"] -->|"FIFO: 2 tokens per A firing"| B["Actor B<br/>consume 3 tokens/firing"]
```

Here, `p = 2` is A's production rate and `c = 3` is B's consumption rate on the same edge.

A single firing of A only adds 2 tokens to the FIFO. B needs at least 3 tokens before it can fire. Therefore, after one firing of A, B does not yet have enough data; after two firings of A, the FIFO has 4 tokens and B can run once, removing 3 tokens.

This is a rule about **token counts**, not wait time. Actor A could run twice within a few microseconds or a few seconds, depending on the schedule and resources.

### Balance Equations

For a periodic schedule not to cause the token count on an edge to grow or shrink indefinitely, the total number of tokens A produces in one iteration must equal the total number of tokens B consumes:

\[
q_A \times p = q_B \times c
\]

Where:

- `q_A` is the number of times A fires in one schedule cycle;
- `q_B` is the number of times B fires in that cycle;
- `p` is the number of tokens A produces per firing;
- `c` is the number of tokens B consumes per firing.

With `p=2` and `c=3`:

\[
2q_A=3q_B
\]

The smallest positive integer solution is:

\[
q_A=3,\qquad q_B=2
\]

Thus, in one basic repeating cycle, A fires 3 times and B fires 2 times. A total of 6 tokens are produced and 6 tokens are consumed. **The ratio of firing counts is 3:2**; the equation does not yet say how many milliseconds this cycle takes.

For a graph with multiple actors, each edge yields one balance equation. The system of equations is solved to find the **repetition vector**. If no suitable positive integer solution exists, the graph is inconsistent under the declared production/consumption rates.

## 3. The Repetition Vector Is Not a Time-Based Rate

The repetition vector tells how many times each actor must fire in one iteration of the graph. It is useful for:

1. Determining the relative execution counts among actors;
2. Constructing static schedules, such as periodically repeatable schedules;
3. Verifying total tokens produced and consumed on each edge;
4. Estimating required buffers when choosing a firing order;
5. Preparing partitioning and mapping actors onto execution resources.

However, the repetition vector **contains no execution time information**. Two graphs with the same topology and the same repetition vector can have vastly different throughputs if the actors of the first graph run in microseconds while the actors of the second graph run in hundreds of milliseconds.

### Example of a Valid Periodic Schedule

Still using A producing 2 tokens/firing and B consuming 3 tokens/firing. One valid schedule is:

```text
A, A, B, A, B
```

Assume the FIFO is initially empty:

| Step | Actor firing | Tokens produced | Tokens consumed | Tokens remaining in FIFO |
| ---: | --- | ---: | ---: | ---: |
| 1 | A | 2 | 0 | 2 |
| 2 | A | 2 | 0 | 4 |
| 3 | B | 0 | 3 | 1 |
| 4 | A | 2 | 0 | 3 |
| 5 | B | 0 | 3 | 0 |

This schedule performs exact 3 firings of A and 2 firings of B. The FIFO peaks at 4 tokens and returns to 0 at the end of the cycle. Another valid schedule might have a different peak buffer; hence **production/consumption rates determine exchange quantities**, while firing order affects the amount of temporary tokens that must be stored.

The repetition vector is a quantity balance condition. To obtain a concrete execution schedule, we must also ensure that at every firing an actor has enough input tokens and can write output tokens within buffer limits. Graphs with cycles must also account for *initial tokens* and potential deadlocks.

## 4. From Tokens per Firing to Tokens per Second

Suppose actor A produces `p_A` tokens per firing and performs `f_A` firings per second. The time-based token emission rate is:

\[
R_A=p_A\times f_A
\]

Similarly, for actor B consuming `c_B` tokens per firing with firing frequency `f_B`:

\[
R_B=c_B\times f_B
\]

The units check out as follows:

\[
\frac{\text{token}}{\text{firing}}
\times
\frac{\text{firing}}{\text{second}}
=
\frac{\text{token}}{\text{second}}
\]

If the flow operates steadily, without unbounded buffer growth and without dropping tokens, the long-term token rate on an edge must balance between both sides:

\[
p_A f_A=c_B f_B
\]

With `p_A=2` and `c_B=3`, if A runs at 100 firings/s then A produces:

\[
R_A=2\times100=200\ \text{tokens/s}
\]

For B to consume at the same rate, B needs:

\[
f_B=\frac{200}{3}\approx66.67\ \text{firings/s}
\]

This is how we convert between **tokens per firing** and **token rate over time**. Without knowing the firing frequency, throughput cannot be derived solely from production/consumption rates.

### Example with Time Periods

If A fires once every 10 ms, A has a firing frequency of 100/s and produces 200 tokens/s. If B fires once every 15 ms, B has a firing frequency of about 66.67/s and consumes about 200 tokens/s. Both sides balance in the long run, assuming actual timing and execution schedules meet these periods.

If B can only fire once every 20 ms, B consumes 3 × 50 = 150 tokens/s. Meanwhile A still emits 200 tokens/s, so the FIFO grows by 50 tokens/s on average. The system will need a growing buffer, slow A down via backpressure/throttling, or change processing capacity. The firing-based token balance equation still holds; **the actual time-based rates are what do not balance**.

## 5. Throughput Depends on Execution Time and Schedule

To compute throughput, timing information must be added. Suppose the periodic schedule `A, A, B, A, B` runs sequentially on one processor:

- Each firing of A takes 2 ms;
- Each firing of B takes 3 ms.

One schedule cycle has duration:

\[
T=3\times2+2\times3=12\ \text{ms}
\]

During that cycle, 6 tokens are produced and consumed on the edge. The long-term throughput in this example is:

\[
\frac{6\ \text{tokens}}{0.012\ \text{s}}=500\ \text{tokens/s}
\]

This is a simple example with **one processor and a sequential schedule**. If actors run on multiple processors, some firings may overlap; the schedule period then depends on dependencies, resource contention, data transfer, and how scheduling is performed.

### Java 17 Example Simulating Token Schedule and Timing

The following code simulates the sequential schedule above. It tracks the number of tokens in the FIFO, total tokens produced/consumed, peak buffer, and assumed duration of each firing.

```java
import java.util.List;

public class SdfRateDemo {
    public static void main(String[] args) {
        List<String> schedule = List.of("A", "A", "B", "A", "B");

        int tokens = 0;
        int produced = 0;
        int consumed = 0;
        int peakBuffer = 0;
        double elapsedMs = 0.0;

        for (String actor : schedule) {
            if (actor.equals("A")) {
                tokens += 2;
                produced += 2;
                elapsedMs += 2.0;
                System.out.println("A fires; FIFO = " + tokens);
            } else if (actor.equals("B")) {
                if (tokens < 3) {
                    throw new IllegalStateException(
                        "B needs 3 tokens, available: " + tokens
                    );
                }
                tokens -= 3;
                consumed += 3;
                elapsedMs += 3.0;
                System.out.println("B fires; FIFO = " + tokens);
            }
            peakBuffer = Math.max(peakBuffer, tokens);
        }

        double seconds = elapsedMs / 1000.0;
        System.out.println("Produced = " + produced);
        System.out.println("Consumed = " + consumed);
        System.out.println("Remaining = " + tokens);
        System.out.println("Peak buffer = " + peakBuffer);
        System.out.printf(
            "Throughput = %.1f tokens/s%n",
            produced / seconds
        );
    }
}
```

Output:

```text
A fires; FIFO = 2
A fires; FIFO = 4
B fires; FIFO = 1
A fires; FIFO = 3
B fires; FIFO = 0
Produced = 6
Consumed = 6
Remaining = 0
Peak buffer = 4
Throughput = 500.0 tokens/s
```

The snippet simulates a known SDF schedule, not a general-purpose scheduler. The times 2 ms and 3 ms are illustrative assumptions; the code sums durations sequentially and does not model concurrency, scheduling overhead, I/O, or network transfer.

## 6. Distinguishing Throughput, Firing Frequency, Latency, and Sample Rate

Time-based metrics are often confused with one another:

| Metric | Answers the question | Example |
| --- | --- | --- |
| Firing frequency | How many times does an actor run per second? | 100 firing/s |
| Token throughput | How many tokens cross an edge per second? | 200 token/s |
| Output throughput | How many business results complete per second? | 50 orders/s |
| Latency | How long does one piece of data take from input to output? | 12 ms |
| Sample rate | How many signal samples does a system process per second? | 48,000 samples/s |
| Period | How long does one schedule cycle or repeating pattern take? | 12 ms/iteration |

In digital signal processing, the sample rate can be dictated by the external environment. For example, an audio pipeline must process 48,000 samples per second. If actor A produces 2 samples per firing, then to keep up with the input rate, A needs 24,000 firings/s. If B consumes 3 samples per firing, then B needs 16,000 firings/s. The firing count ratio is still 3:2 as in the balance equation; actual timing must be fast enough to sustain 48 kHz.

A pipeline with high throughput does not necessarily have low latency. It might process many batches in parallel while each item waits a long time in queues. Conversely, a pipeline with low latency at light load might not sustain throughput as load increases.

## 7. SDF, Static Schedules, and Limits of the Model

The strength of SDF is that production/consumption rates are known in advance. From the graph and repetition vector, tools can construct a **static schedule**: a predetermined, repeatable sequence of firings. This supports consistency analysis, buffer estimation, reduced dynamic scheduling overhead, mapping actors onto processors/hardware, and timing analysis when an execution-time model is available.

However, two types of conclusions must be separated:

**Structural conclusions:** the graph is token-balanced according to the repetition vector; a schedule can be constructed if firing conditions and initial tokens permit.

**Timing conclusions:** whether the schedule meets throughput, deadline, or sample-rate requirements. This requires execution times, resources, communication costs, scheduling policies, and operational limits.

A graph can be perfectly balanced in token counts yet still fail real-time requirements because actors process too slowly. Conversely, very fast actors cannot fix a graph with inconsistent production/consumption rates.

### When Token Rates Are Not Fixed

Basic SDF requires each firing to consume and produce a fixed number of tokens. If token counts vary with data, the model may require a different form of dataflow:

- **Cyclo-static dataflow (CSDF):** production/consumption rate patterns vary according to a deterministic cycle.
- **Dynamic dataflow:** numbers of tokens consumed/produced depend on data or runtime state.
- **Scenario-aware/static variants:** select one of several known rate scenarios to schedule accordingly.

One should not assign a fixed production rate to an actor whose behavior varies with data if doing so violates the model contract.

## 8. Buffers and Backpressure: Where the Two Kinds of Rates Meet

If the producer creates tokens faster than the consumer consumes them, the number of tokens waiting in the FIFO grows. If the consumer is faster than the producer, the consumer may block due to lack of tokens. Therefore, in addition to the firing-based balance equations, the system needs a suitable timing schedule and clear buffer bounds.

| Situation | FIFO behavior | Consequence |
| --- | --- | --- |
| Producer and consumer balanced long-term | Inventory level can stabilize cyclically | Throughput can be sustained |
| Producer faster than consumer | Buffer grows | Increases memory and latency; may eventually overflow |
| Consumer faster than producer | Consumer waits for tokens | CPU may sit idle; throughput is source-limited |
| Bounded buffer is full | Producer is blocked or firing is infeasible | Backpressure/throttling may propagate upstream |
| Buffer empty while consumer needs tokens | Consumer cannot fire yet | Waits for input data |

In SDF, a valid static schedule helps precompute the buffer needed for one cycle. However, if execution time fluctuates, network transfer slows down, or an actor shares resources with other tasks, the actual buffer still needs to be controlled and monitored.

Backpressure regulates emission/receipt when downstream cannot keep up. It prevents unbounded accumulation, but it does not increase the consumer's processing capacity. If the average input rate exceeds long-term capacity, the system must slow down, buffer/store, drop by policy, or scale out resources.

## 9. How to Analyze a Real SDF Graph

When reading a graph, follow this sequence:

1. **Read edge labels:** how many tokens does the source actor produce per firing? How many does the destination actor consume?
2. **Write balance equations:** for each edge, set `q_source × production = q_destination × consumption`.
3. **Find the repetition vector:** solve the equations for the minimal positive integer firing counts.
4. **Construct a schedule:** choose a firing order so each actor has enough input tokens and does not exceed buffer limits.
5. **Compute token counts in FIFOs:** track tokens after each firing to estimate peak buffers.
6. **Add execution times:** determine actor execution times, overhead, and data transfer times.
7. **Estimate throughput and latency:** examine schedule period, critical path, resources, and degree of overlap.
8. **Compare against system requirements:** e.g., 48 kHz, 100,000 events/s, or a 20 ms deadline.
9. **Check under changing load:** observe buffers, backpressure, wait times, and drop/error rates.

### Analysis Example

A graph has actor A producing 4 tokens/firing and actor B consuming 2 tokens/firing. A has an execution time of 5 ms and B has an execution time of 3 ms. We can deduce:

- Balance equation: `4q_A=2q_B`;
- Minimal repetition vector: `q_A=1, q_B=2`;
- Each iteration produces and consumes 4 tokens.

However, exact throughput cannot yet be concluded without knowing whether the schedule runs on one or multiple processors, whether there is overhead, and whether the two firings of B can run in parallel. Assuming one processor and the sequential schedule A, B, B, the minimum computation time of the cycle is `5+2×3=11 ms`; in that case, edge throughput is roughly `4/0.011 ≈ 363.6 tokens/s`. This is an estimate under assumptions, not a consequence of the repetition vector alone.

## 10. Common Misconceptions

| Misconception | Why it is wrong | Correct interpretation |
| --- | --- | --- |
| A produces 2 tokens/firing, so A produces 2 tokens/s | Ignores firing frequency | Multiply production rate by firings/s |
| Repetition vector 3:2 means A runs faster than B in time | Vector only states firing counts in one iteration | Actor durations and schedule are needed to compute frequency |
| Balance equations guarantee deadlines | Balance only checks token counts | Must analyze execution time and scheduling |
| Larger buffers always yield higher throughput | Buffers only absorb bursts; they do not raise consumer capacity | Measure bottlenecks and regulate rates |
| Consumer not running means the actor failed | It may simply lack tokens | Distinguish blocked waiting for data from failed |
| Same production/consumption rates mean two systems have the same performance | Processing times and resources can differ widely | Compare throughput, latency, and buffers together |
| SDF allows an actor to arbitrarily change tokens per firing | Violates fixed-rate assumption of basic SDF | Choose an appropriate model if rates are data-dependent |

## 11. Self-Check Exercises

**Question 1.** Actor A produces 5 tokens/firing and actor B consumes 2 tokens/firing. What is the balance equation and what is the smallest positive integer repetition vector?

*Answer:* `5q_A=2q_B`. The minimal solution is `q_A=2`, `q_B=5`. In one iteration, two firings of A produce 10 tokens and five firings of B consume 10 tokens.

**Question 2.** An actor produces 4 tokens per firing and runs at 25 firings/s. What is the token throughput?

*Answer:* `4 × 25 = 100 tokens/s`.

**Question 3.** Actor A produces 2 tokens/firing, B consumes 3 tokens/firing. A runs at 90 firings/s. If the system is stable and drops no tokens, how many firings/s must B run on average?

*Answer:* A produces `2 × 90 = 180 tokens/s`. B needs `180 / 3 = 60 firings/s`.

**Question 4.** Two actors have the same production/consumption rates and repetition vector, but actor B's execution time doubles. Does throughput necessarily stay the same?

*Answer:* No. If B lies on the critical path or is the bottleneck, throughput decreases. The repetition vector does not contain execution times.

**Question 5.** A graph is token-balanced, yet the FIFO grows continuously during execution. How can this be explained?

*Answer:* The actual firing rate over time may be unbalanced—for example, the producer runs faster than the consumer. One should also check the schedule, retries/duplicates, blocked actors, and whether the timing model is appropriate.

## Key Takeaways

In SDF, **production rate and consumption rate** are the numbers of tokens produced/consumed **per firing**. Balance equations and the repetition vector determine the relative firing counts of actors in a cycle. They do not by themselves tell how many times an actor runs per second or what throughput the pipeline achieves.

To move from token counts to time-based performance, one must know **firing frequency**, execution times, schedule, resources, data transfer costs, and buffer limits. Keep the two layers separate: **token balance for structural correctness of the graph** and **timing analysis for meeting operational requirements**. This is the foundation for designing SDF pipelines with predictable execution schedules and throughput.
