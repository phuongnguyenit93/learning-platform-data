# Multi-Rate Signal Processing Network Example

## 1. Why Does Signal Processing Need Multi-Rate Networks?

In **DATAFLOW_PROGRAMMING**, we model computation as actors (processing nodes) and FIFO channels carrying tokens between them. With **Synchronous Dataflow (SDF)**, each actor has fixed numbers of tokens consumed and produced on each edge in a single activation (*firing*). Because these rates are known in advance, we can calculate the ratio of run counts among actors, construct firing schedules, and estimate buffer capacities.

A signal-processing pipeline often has stages running at different rates. For instance, an input audio signal has a 48 kHz sample rate. One branch needs to process every sample at 48 kHz to filter or detect fast features; another branch only needs the signal downsampled to 24 kHz. Finally, both branches can be joined to create one feature record for each pair of input samples.

If every actor were assumed to consume and produce one token per firing, we could not accurately describe multi-rate relationships. SDF solves this by attaching **production rates** and **consumption rates** to each edge. A single firing can read many tokens and emit fewer tokens, or vice versa.

```mermaid
flowchart LR
    S["48 kHz sample source"] --> D["Splitter"]
    D --> F["Per-sample filter\n48 kHz"]
    F --> H["Pairwise aggregation\n24 kHz"]
    D --> L["Low-pass filter + downsample\n24 kHz"]
    H --> J["Feature join\n24 kHz"]
    L --> J
```

This lesson belongs to the **Synchronous Dataflow** chapter of the **DATAFLOW_PROGRAMMING** module. We will construct a multi-rate signal-processing network, compute the repetition vector, find a valid firing schedule, track token counts on every edge, and inspect an illustrative Java implementation.

After this lesson, you can:

- Read production/consumption rates on the edges of a multi-rate SDF network.
- Translate rate relationships into a system of balance equations.
- Compute the repetition vector and explain its meaning with respect to sampling frequency.
- Build a firing schedule so every actor always has enough tokens.
- Estimate the buffer needed for a specific schedule and distinguish it from the capacity across all schedules.
- Recognize limits when signals have conditional branches, variable sample counts, or real-time processing requirements.

## 2. Sample Problem: Two Branches from a 48 kHz Signal

Suppose a source emits a sequence of digital signal samples:

\[
x[0],x[1],x[2],x[3],\ldots
\]

The input sampling frequency is 48,000 samples/second. Each token on the edge from the source holds one `double` sample (or a numeric type matching required precision).

We construct two branches:

1. **Fast branch:** filters each sample; one firing reads 1 sample and emits 1 sample. Then actor `PairFeature` groups 2 filtered samples to produce one feature per pair.
2. **Downsampled branch:** actor `Decimator` reads 2 input samples, applies simple low-pass filtering, and emits 1 sample. Thus this branch produces outputs at half the input rate.
3. **Join node:** `Join` receives one feature from the fast branch and one downsampled sample from the slow branch to produce a result corresponding to the same pair of source samples.

In the example, actor `Splitter` copies each input token to both branches. This does not mean both branches share a single queue; each edge is a separate FIFO channel.

### 2.1. Network Diagram and Edges

```mermaid
flowchart LR
    S["Source"] -->|"e0"| D["Splitter"]
    D -->|"e1"| F["Filter 1:1"]
    F -->|"e3"| H["PairFeature 2:1"]
    D -->|"e2"| L["Decimator 2:1"]
    H -->|"e4"| J["Join 1 + 1"]
    L -->|"e5"| J
    J --> O["Output"]
```

Meaning of the edges:

| Edge | From → to | What does the token carry? |
|---|---|---|
| `e0` | `Source → Splitter` | Source sample `x[n]` |
| `e1` | `Splitter → Filter` | Copy of sample on the fast branch |
| `e2` | `Splitter → Decimator` | Copy of sample on the downsampled branch |
| `e3` | `Filter → PairFeature` | Filtered sample at the input rate |
| `e4` | `PairFeature → Join` | Feature of a pair of samples |
| `e5` | `Decimator → Join` | Representative downsampled sample for the same pair |

To keep tracking straightforward, assume all edges are initially empty. In real networks, initial tokens may appear on feedback edges or stateful actors, though none are needed in this linear example.

## 3. Declaring Each Actor's Rates

Each firing has fixed token rates as follows:

| Actor | Consumption rate | Production rate | Meaning of one firing |
|---|---|---|---|
| `Source` | None | `e0: 1` | Emit one source sample |
| `Splitter` | `e0: 1` | `e1: 1`, `e2: 1` | Read one sample, copy to two branches |
| `Filter` | `e1: 1` | `e3: 1` | Filter one sample, emit one sample |
| `PairFeature` | `e3: 2` | `e4: 1` | Read two filtered samples, produce one feature |
| `Decimator` | `e2: 2` | `e5: 1` | Read two samples, low-pass filter, and emit one sample |
| `Join` | `e4: 1`, `e5: 1` | `output: 1` | Combine one feature with one downsampled sample |

The `2:1` ratio of `PairFeature` and `Decimator` is why both branches step down from 48 kHz to 24 kHz. `Filter` still runs once per input sample at 48 kHz.

**Note on decimation:** downsampling by a factor of 2 usually requires an anti-aliasing low-pass filter before discarding samples. In this illustrative example, a two-sample averaging filter can serve as a very simple low-pass filter; it is not sufficient for all high-fidelity audio applications. Real systems must design FIR/IIR filters according to passband, stopband, attenuation, and phase requirements.

## 4. Computing the Repetition Vector via Balance Equations

The repetition vector gives the firing count of each actor in a cycle where token counts on all edges return to their initial levels. For edge \(e:u\rightarrow v\):

\[
q_u p_e=q_v c_e,
\]

where \(p_e\) is the number of tokens the producer emits per firing, \(c_e\) is the number of tokens the consumer takes per firing, and \(q_u,q_v\) are the firing counts of the two actors in the cycle.

Define the variables:

\[
q_S,q_D,q_F,q_H,q_L,q_J
\]

corresponding to `Source`, `Splitter`, `Filter`, `PairFeature`, `Decimator`, and `Join`.

From each edge:

| Edge | Balance equation | Derived |
|---|---|---|
| `e0: Source → Splitter` | \(q_S\cdot1=q_D\cdot1\) | \(q_S=q_D\) |
| `e1: Splitter → Filter` | \(q_D\cdot1=q_F\cdot1\) | \(q_D=q_F\) |
| `e2: Splitter → Decimator` | \(q_D\cdot1=q_L\cdot2\) | \(q_D=2q_L\) |
| `e3: Filter → PairFeature` | \(q_F\cdot1=q_H\cdot2\) | \(q_F=2q_H\) |
| `e4: PairFeature → Join` | \(q_H\cdot1=q_J\cdot1\) | \(q_H=q_J\) |
| `e5: Decimator → Join` | \(q_L\cdot1=q_J\cdot1\) | \(q_L=q_J\) |

Choose the smallest positive integer solution by setting \(q_J=1\). Then:

\[
q_H=1,\qquad q_L=1,
\]

\[
q_F=2,\qquad q_D=2,\qquad q_S=2.
\]

Therefore, the repetition vector in order `(Source, Splitter, Filter, PairFeature, Decimator, Join)` is:

\[
\boxed{q=(2,2,2,1,1,1)}.
\]

Interpretation: to produce one output token at `Join`, the network needs two source samples; `Source`, `Splitter`, and `Filter` each run twice, while `PairFeature`, `Decimator`, and `Join` each run once.

### 4.1. Checking Rates in Samples/Second

If `Source` emits 48,000 tokens/second and each of its firings emits one token, then `Source` runs at 48,000 firings/second. By the repetition vector, every two firings of `Source` result in `Join` producing one token. The output rate is:

\[
f_{out}=\frac{48.000}{2}=24.000\text{ tokens/second}.
\]

The `Filter` branch processes 48,000 samples/second, while `PairFeature`, `Decimator`, and `Join` run at 24,000 firings/second. This is the **ratio of data rates**, not the execution time of each actor. To meet audio deadlines, one must also measure processing times, latency, scheduling overhead, and parallel execution capability.

## 5. Scheduling Firings for One Cycle

Having a repetition vector does not mean every firing order is valid. Each actor can run only when its input edges have enough tokens according to its consumption rates.

A valid schedule for the network above is:

```text
Source,
Splitter,
Filter,
Source,
Splitter,
Filter,
PairFeature,
Decimator,
Join
```

Verify step by step:

1. `Source` emits the first sample onto `e0`.
2. `Splitter` takes that sample and emits one token onto `e1`, one token onto `e2`.
3. `Filter` takes the token from `e1` and emits the filtered token onto `e3`.
4. `Source` emits the second sample; `Splitter` distributes it to both branches.
5. `Filter` processes the second sample.
6. `PairFeature` now has two tokens on `e3`, so it is allowed to run and emit one feature onto `e4`.
7. `Decimator` now has two tokens on `e2`, so it is allowed to run and emit one sample onto `e5`.
8. `Join` now has one token on each of `e4` and `e5`, so it emits one output token.

After the cycle, all intermediate edges return to 0 tokens. Each actor's run count matches the repetition vector `(2,2,2,1,1,1)`.

### 5.1. Tracking Occupancy of Each Edge

Let `B(e)` be the number of remaining tokens on edge `e` after each firing. The table below shows the main edges in the chosen schedule:

| Step | Actor just fired | `e0` | `e1` | `e2` | `e3` | `e4` | `e5` |
|---:|---|---:|---:|---:|---:|---:|---:|
| 0 | Initial | 0 | 0 | 0 | 0 | 0 | 0 |
| 1 | Source | 1 | 0 | 0 | 0 | 0 | 0 |
| 2 | Splitter | 0 | 1 | 1 | 0 | 0 | 0 |
| 3 | Filter | 0 | 0 | 1 | 1 | 0 | 0 |
| 4 | Source | 1 | 0 | 1 | 1 | 0 | 0 |
| 5 | Splitter | 0 | 1 | 2 | 1 | 0 | 0 |
| 6 | Filter | 0 | 0 | 2 | 2 | 0 | 0 |
| 7 | PairFeature | 0 | 0 | 2 | 0 | 1 | 0 |
| 8 | Decimator | 0 | 0 | 0 | 0 | 1 | 1 |
| 9 | Join | 0 | 0 | 0 | 0 | 0 | 0 |

Peak token counts for this schedule:

| Edge | Peak occupancy | Minimum capacity for this schedule |
|---|---:|---:|
| `e0` | 1 | 1 |
| `e1` | 1 | 1 |
| `e2` | 2 | 2 |
| `e3` | 2 | 2 |
| `e4` | 1 | 1 |
| `e5` | 1 | 1 |

These numbers are token counts, excluding byte sizes, metadata, object overhead, or tokens held inside workers. These are capacities needed for **this specific periodic schedule**; other schedules or parallel execution may require larger buffers.

## 6. Why Do Both Branches Join the Exact Same Pair of Samples?

`Splitter` emits each sample in the same order onto `e1` and `e2`. `Filter` preserves a one-to-one mapping: the `n`-th sample on the fast branch still corresponds to the `n`-th sample from the source. `PairFeature` takes two consecutive filtered samples, while `Decimator` takes two consecutive samples on the slow branch. Because both branches start from the very same first token and consume exact pairs of two tokens per firing, their first firings jointly represent `(x[0], x[1])`, their second firings jointly represent `(x[2], x[3])`, and so on.

This relies on **the same starting point and the same block boundaries**. If one branch drops a token, starts late at a different offset, or processes in parallel and emits results out of order, positional joining can go wrong even while rate equations remain balanced. In real systems, a `blockId` or sequence number can be attached to tokens:

```text
FastFeature(blockId=0, value=...)
DecimatedSample(blockId=0, value=...)
```

`Join` confirms both tokens carry the same `blockId` before combining. SDF governs token quantities per firing; block identifiers help preserve **correlation semantics** when multiple workers or paths with differing latencies exist.

### 6.1. Numeric Example of One Cycle

Suppose the first two source samples are:

\[
x[0]=0.2,\qquad x[1]=0.6.
\]

For illustration, actor `Filter` multiplies each sample by `0.8`:

\[
y[0]=0.16,\qquad y[1]=0.48.
\]

`PairFeature` computes the mean of the two filtered samples:

\[
feature_0=\frac{0.16+0.48}{2}=0.32.
\]

`Decimator` uses a simple two-sample averaging filter:

\[
z[0]=\frac{0.2+0.6}{2}=0.4.
\]

`Join` emits the record:

```text
JoinedBlock(blockId=0, feature=0.32, decimatedSample=0.40)
```

This numeric example merely illustrates both branches processing the same block. Filter coefficients and feature calculations in real applications must come from signal requirements, not arbitrary constants like in the example.

## 7. Implementing the Schedule in Java 17

The following code simulates one firing cycle according to the exact schedule above. Each `Deque` is a FIFO edge. Actor functions check token sufficiency before reading; the program runs sequentially to illustrate semantics, and is not yet a full parallel runtime.

```java
import java.util.ArrayDeque;
import java.util.Deque;

public class MultiRateSdfDemo {
    record JoinedBlock(int blockId, double feature, double decimatedSample) {}

    static void split(Deque<Double> input,
                      Deque<Double> fast,
                      Deque<Double> slow) {
        require(input, 1, "Splitter");
        double sample = input.removeFirst();
        fast.addLast(sample);
        slow.addLast(sample);
    }

    static void filterOne(Deque<Double> input, Deque<Double> output) {
        require(input, 1, "Filter");
        output.addLast(input.removeFirst() * 0.8);
    }

    static void pairFeature(Deque<Double> input, Deque<Double> output) {
        require(input, 2, "PairFeature");
        double first = input.removeFirst();
        double second = input.removeFirst();
        output.addLast((first + second) / 2.0);
    }

    static void decimatePair(Deque<Double> input, Deque<Double> output) {
        require(input, 2, "Decimator");
        double first = input.removeFirst();
        double second = input.removeFirst();
        // Simple 2-sample averaging filter, then downsample by factor 2.
        output.addLast((first + second) / 2.0);
    }

    static void join(Deque<Double> featureInput,
                     Deque<Double> decimatedInput,
                     Deque<JoinedBlock> output,
                     int blockId) {
        require(featureInput, 1, "Join feature input");
        require(decimatedInput, 1, "Join decimator input");
        output.addLast(new JoinedBlock(
                blockId, featureInput.removeFirst(), decimatedInput.removeFirst()));
    }

    static void require(Deque<?> queue, int count, String actor) {
        if (queue.size() < count) {
            throw new IllegalStateException(actor + " is not enabled");
        }
    }

    public static void main(String[] args) {
        Deque<Double> e0 = new ArrayDeque<>();
        Deque<Double> e1 = new ArrayDeque<>();
        Deque<Double> e2 = new ArrayDeque<>();
        Deque<Double> e3 = new ArrayDeque<>();
        Deque<Double> e4 = new ArrayDeque<>();
        Deque<Double> e5 = new ArrayDeque<>();
        Deque<JoinedBlock> output = new ArrayDeque<>();

        // Firing 1-3: Source, Splitter, Filter.
        e0.addLast(0.2);                  // Source produces one token.
        split(e0, e1, e2);               // Splitter consumes 1, produces 1 + 1.
        filterOne(e1, e3);               // Filter consumes 1, produces 1.

        // Firing 4-6: Source, Splitter, Filter for the second sample.
        e0.addLast(0.6);
        split(e0, e1, e2);
        filterOne(e1, e3);

        // Firing 7-9: PairFeature, Decimator, Join.
        pairFeature(e3, e4);             // 2 input tokens -> 1 feature.
        decimatePair(e2, e5);            // 2 input tokens -> 1 low-rate sample.
        join(e4, e5, output, 0);         // 1 + 1 -> 1 joined block.

        System.out.println(output.removeFirst());
        // JoinedBlock[blockId=0, feature=0.32, decimatedSample=0.4]

        if (!e0.isEmpty() || !e1.isEmpty() || !e2.isEmpty()
                || !e3.isEmpty() || !e4.isEmpty() || !e5.isEmpty()) {
            throw new IllegalStateException("Cycle did not restore empty channels");
        }
    }
}
```

Save as `MultiRateSdfDemo.java`, then compile and run using JDK 17 or later:

```bash
javac MultiRateSdfDemo.java
java MultiRateSdfDemo
```

In the example:

- `e0` through `e5` correspond to the six edges in the graph.
- `require(queue, n, actor)` checks firing conditions before the actor takes tokens.
- `split` broadcasts one sample onto two separate channels.
- `pairFeature` and `decimatePair` each consume two tokens and then produce one token.
- At the end of the cycle, all intermediate channels are empty; output contains exactly one `JoinedBlock`.

`ArrayDeque` is a dynamically allocated queue in Java, neither mathematically unbounded nor safe for multi-threaded sharing. The snippet runs sequentially to test the schedule. A multi-threaded runtime needs synchronization or suitable queues, while preserving FIFO order and protecting check-and-take token operations from race conditions.

## 8. Buffers and Schedule Selection in Multi-Rate Networks

The repetition vector only specifies firing counts in one cycle. Multiple schedules can satisfy the vector while requiring different buffer capacities. In the example, `Source, Splitter, Filter` is repeated twice before running the rate-reducing actors. Thus:

- `e2` accumulates 2 samples before `Decimator` runs.
- `e3` accumulates 2 filtered samples before `PairFeature` runs.
- `e4` and `e5` each only need to hold 1 token waiting for `Join`.

If `Source` and `Splitter` are run twice consecutively before running `Filter`, edge `e1` can hold 2 tokens. If `Filter` runs immediately after each `Splitter`, the maximum backlog on `e1` is only 1. Thus the schedule affects buffer capacity, even though the repetition vector stays unchanged.

### 8.1. Capacity by Schedule Prefix

For edge `e` initially holding \(d_e\) tokens, after a schedule prefix:

\[
B_e=d_e+N_u p_e-N_v c_e,
\]

where \(N_u,N_v\) are the completed firing counts of producer and consumer. A valid schedule must ensure that before each firing, all input edges of the actor have enough tokens; token counts are never negative. Buffer capacity for the schedule is the maximum value of \(B_e\) over all prefixes.

When multiple actors run in parallel, an actor having dequeued tokens from a queue while still processing can create **in-flight tokens**. A system measuring buffers solely by queue depth may miss this data; when calculating real memory, data inside workers, network buffers, and temporary copies must also be added.

## 9. Implications for Throughput and Real-Time Execution

With a 48 kHz input and repetition vector `(2,2,2,1,1,1)`, each cycle processes two source samples and produces one joined result. If input cycles arrive steadily, the output rate is 24 kHz. However, SDF does not automatically guarantee the system achieves that rate on CPU/GPU.

To meet real-time requirements, inspect:

- **Throughput:** number of network cycles completed per second.
- **Latency:** time from the first sample of a block until the joined result is emitted.
- **Execution time:** time each actor needs for one firing.
- **Scheduling overhead:** coordination, synchronization, and data-transfer costs.
- **Buffering:** capacity needed to absorb timing differences between fast and slow branches.
- **Deadline:** maximum time limit to finish processing one signal block.

For example, 48 kHz means a new sample arrives every ~20.83 microseconds on average; a 24 kHz result corresponds to one two-sample block every ~41.67 microseconds. This is the data arrival period, not the allowable latency of each actor. A pipeline can have a latency of multiple cycles yet sustain 24 kHz throughput if pipelined; conversely, low latency does not guarantee high enough throughput.

## 10. When Is a Network No Longer Pure SDF?

SDF requires the numbers of tokens consumed and produced per firing to be fixed, independent of token values. Several situations invalidate this assumption:

| Situation | Why it violates pure SDF | How to handle |
|---|---|---|
| Filter discards samples by threshold | May emit 0 or 1 token depending on sample | Emit fixed `Keep/Drop` control tokens or use dynamic dataflow |
| Codec produces variable byte counts | Output token count depends on content | Use framing actors with appropriate output rates or a dynamic model |
| Branch runs only when an event is detected | Firing count in branch depends on data | Control/tagged-token model or dynamic dataflow |
| Rates vary across known phases | Not every firing has the same rate, yet rate pattern repeats statically | Consider Cyclo-Static Dataflow (CSDF) |
| Source can stop or burst unboundedly | Token amounts over time are not guaranteed by a fixed cycle | Define source contract, buffers, and rate regulation |

A `Decimator` actor can still be SDF if it always reads 2 tokens and emits 1 token, even when output values change with samples. If an actor emits only when amplitude exceeds a threshold, the output rate becomes data-dependent; one must represent the `Detected/NotDetected` result as a fixed token or move to a dynamic model.

## 11. Testing Multi-Rate Signal-Processing Networks

When testing, verify both **token balance** and **signal semantics**:

1. Verify production/consumption rates on every edge match the contract.
2. Compute the repetition vector and confirm the schedule runs the exact firing counts.
3. Track token occupancy after every firing; no actor runs when short on tokens.
4. Confirm at cycle end that edge token counts return to the initial marking.
5. Check that both branches preserve the same `blockId` or sample boundaries.
6. Use test signals such as constants, unit impulses, sine waves, and noise to verify filtering/downsampling.
7. Check aliasing, frequency response, and distortion of the decimation filter against real requirements.
8. Measure throughput, latency, peak buffers, and behavior when an actor runs slowly.

With a decimator, a sine wave whose frequency exceeds the Nyquist limit of the output rate can alias if the anti-aliasing filter is inadequate. With a 48 kHz input and 2:1 downsampling, the new sampling frequency is 24 kHz, so the maximum representable frequency band under Nyquist is below 12 kHz. The anti-aliasing filter must attenuate unwanted components prior to downsampling.

## 12. Practice Exercises

**Exercise 1 — Computing the Repetition Vector.** A source produces 1 token per firing. Splitter reads 1 and emits 1 token to branch A and 1 token to branch B. Actor A reads 1, emits 1; actor A2 reads 3 tokens from A and emits 1. Actor B reads 3 tokens from B and emits 1. Join reads 1 token from A2 and 1 token from B, emitting 1. Find the minimal repetition vector for `(Source, Splitter, A, A2, B, Join)`.

**Exercise 2 — Finding a Valid Schedule.** For the main network in this lesson, explain why `PairFeature` cannot fire after only one filtered sample exists. Give another valid firing schedule and determine the maximum buffers on `e1` and `e3`.

**Exercise 3 — Computing Output Rate.** A source emits at 96 kHz, a downsampling branch has rate 2:1, and then a join combines one token from the downsampled branch with one feature token for every two input samples. What is the output rate of join? At what rate does the 1:1 `Filter` run?

**Exercise 4 — Checking Assumptions.** An actor receives one sample and emits a token only if amplitude is greater than 0.5. Is this actor pure SDF? State one representation that keeps the output token count fixed.

**Exercise 5 — Buffers and Real-Time Execution.** In the main network, how many slots does `e2` need at minimum under the presented schedule? If consumer `Decimator` is delayed by an extra 10 ms while the producer continues emitting at 48 kHz, by how many tokens can the backlog grow during that interval (ignoring other actors blocking)?

### Suggested Answers

- **Exercise 1:** Equations: `qSource=qSplitter`, `qSplitter=qA`, `qA=3qA2`, `qSplitter=3qB`, `qA2=qJoin`, `qB=qJoin`. Choosing `qJoin=1` yields `(3,3,3,1,1,1)`.
- **Exercise 2:** `PairFeature` consumes 2 tokens per firing so it needs two samples. Another schedule is `Source, Source, Splitter, Splitter, Filter, Filter, PairFeature, Decimator, Join`; this schedule is valid but `e0` needs 2 slots, `e1` needs 2 slots, and `e3` needs 2 slots.
- **Exercise 3:** Join output is 48 kHz because 96 kHz divided by 2; the 1:1 `Filter` still runs at 96 kHz.
- **Exercise 4:** Not pure SDF because output rate depends on value. One can always emit a `DetectionResult` token containing `detected=true/false`, keeping the production rate equal to 1.
- **Exercise 5:** Under the stated schedule, `e2` needs 2 slots. In 10 ms, a 48 kHz source emits 480 samples; if the decimator consumes none and all samples reach edge `e2`, backlog grows by at most 480 tokens on this branch. In a real network, the splitter/source may block or other buffers may fill earlier, so the full topology must be examined.

## 13. Summary

The multi-rate signal-processing network example shows that SDF can describe one branch processing sample-by-sample at 48 kHz and two branches grouping/downsampling at a 2:1 ratio to produce results at 24 kHz. From production/consumption rates on each edge, we formulate balance equations, find the repetition vector `(2,2,2,1,1,1)`, and build a firing schedule without violating token conditions.

When designing SDF networks in **DATAFLOW_PROGRAMMING**, clearly specify how many tokens one firing reads and writes, keep block boundaries aligned across branches, size buffers per concrete schedule, and check real-time performance via both throughput and latency. If token counts vary with signal content or execution branches depend on data, use appropriate representations such as control tokens, CSDF, or dynamic dataflow.
