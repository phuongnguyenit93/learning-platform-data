# Resource Analysis Limits and Behavior of General Networks

> **Main Takeaway:** A Kahn Process Network (KPN) has deterministic dataflow semantics in the ideal model, yet that **does not mean** we can always predict execution time, buffer capacity, termination capability, or resource consumption. In general networks, processes can perform arbitrary computations and read data conditionally; many questions about resources and progress cannot be solved accurately by a general static analysis.

This lesson belongs to the **Kahn Process Networks** chapter of the **DATAFLOW_PROGRAMMING** module. It focuses on the limits of resource and behavior analysis as KPN becomes general: FIFO semantics, determinism, buffering, deadlock, fairness, throughput, memory bounds, and how to design systems operable on finite hardware.

## 1. Why Are General KPNs Hard to Analyze?

A KPN consists of multiple sequential processes exchanging data through directed FIFO channels. Each process can read tokens from one or more channels, compute, and write tokens to other channels.

~~~mermaid
flowchart LR
    I["Data source"] --> P["Process P"]
    P -->|"FIFO A"| Q["Process Q"]
    Q -->|"FIFO B"| R["Process R"]
    R --> O["Output"]
    Q --> S["Process S"]
    S -->|"FIFO C"| P
~~~

The diagram shows topology and dependency flow, yet does not reveal:

- How long each process runs or how much CPU it consumes.
- Whether a read takes one token or loops until a stop condition.
- How many tokens a process emits per input token.
- At most how many tokens a FIFO channel needs to hold.
- Whether the network terminates or keeps running indefinitely.
- Whether a process might wait forever due to missing tokens.
- Which execution schedule achieves target throughput or latency.

In models with fixed consumption/production rates, we can set up token balance equations and find a schedule before running. In general KPN, however, the number of tokens read or emitted can depend on **data values**, internal state, and computation results. A visually simple graph can still express very complex behavior.

### Learning Objectives

After this lesson, you will be able to:

1. Distinguish result determinism from predictability of timing and resources.
2. Explain why unbounded FIFOs in the ideal KPN model are not equivalent to finite queues in practice.
3. Identify questions concerning boundedness, termination, deadlock, liveness, and throughput.
4. Understand why certain general analysis problems are undecidable.
5. Choose design assumptions or constraints to analyze, test, and operate KPN on finite systems.

## 2. Basic Semantics of Kahn Process Networks

### 2.1. Processes and FIFO Channels

A standard KPN has the following properties:

- **Sequential processes:** each process executes a deterministic sequence of statements and maintains private state.
- **Directed channels:** data flows from one process's output to another process's input.
- **FIFO:** tokens are read in the order written to the channel.
- **Blocking read:** if a process tries to read a token from an empty channel, it must wait.
- **Non-blocking write in the ideal model:** writing a token to a channel does not wait for space, because theoretical channels have unbounded capacity.

Pseudocode example:

~~~text
Process Producer:
    while hasMoreData():
        x = createNextToken()
        write(channel, x)

Process Consumer:
    while true:
        x = read(channel)       // waits if channel is empty
        process(x)
~~~

If the producer generates data faster than the consumer, unread tokens accumulate in the channel. The ideal KPN model still lets the producer keep writing; real computers do not have infinite memory.

**Keep the boundary clear:** FIFO and blocking reads are part of KPN semantics. Unbounded channels are an ideal-model assumption. Finite queues, blocking writes, drops, or spill-to-disk are additional implementation decisions.

### 2.2. Stream-Function and Fixed-Point Perspective

Semantically, each process can be viewed as a function mapping input streams to output streams. With deterministic processes that are **continuous** under stream prefix ordering, networks with feedback can be interpreted via the **least fixed point** of stream equations.

Intuition:

1. Initially, process output tokens are unknown.
2. Given more input data prefixes, each process can determine a further output prefix.
3. Those new prefixes become input data for other processes.
4. Repeat until no further prefixes can be deduced, or the network keeps generating data.

This perspective explains why standard KPN can yield **deterministic stream results** even when the scheduler picks different process execution orders. It does not automatically provide a timing schedule, memory bounds, or completion time.

### 2.3. Determinism Does Not Mean Everything Is Predictable

With deterministic processes, FIFO channels, and standard KPN semantics, output streams are determined by input streams and the network. Changing how the scheduler interleaves execution steps does not change stream results in the model.

That **does not guarantee**:

- Results will appear within a specific deadline.
- Every channel has a finite maximum capacity.
- Every process is guaranteed to terminate.
- The network always progresses if the scheduler is unfair.
- Every implementation using finite queues preserves semantics.
- External side effects (database writes, HTTP calls, system time) become deterministic.

Determinism concerns **token values and ordering under network semantics**; timing and resources are separate properties.

## 3. Properties Requiring Analysis

Do not lump every issue into a vague notion like "the network works." Separate the questions:

| Property | Question | Example |
| --- | --- | --- |
| **Termination** | Does a process or the entire network finish? | Job finishes reading a file and stops |
| **Deadlock** | Is there a state where processes all wait on each other and cannot advance? | Two processes wait on initial tokens from each other |
| **Liveness** | Does a waiting piece of work eventually get served? | Is a process starved by the scheduler? |
| **Boundedness** | Is the number of pending tokens in each channel bounded? | Does a queue grow infinitely when producer outpaces consumer? |
| **Internal memory** | Is each process's private memory bounded? | Process retains entire event history |
| **Throughput** | How many tokens does the network process per unit time? | Orders per second |
| **Latency** | How long does a token take from source to output? | Time from receiving an event to emitting an alert |
| **Schedulability** | Is there a schedule meeting deadlines/resources? | Control task must finish before deadline |
| **Determinism** | Do results depend on scheduler interleaving? | Do identical inputs yield identical output streams? |

A network can be **deterministic yet nonterminating**. A network can be deadlock-free yet still have queues growing without bound. A network can be bounded yet have throughput too low for requirements. Thus, each property needs its own criterion.

## 4. Buffer and Memory Limits

### 4.1. Producer Faster Than Consumer

Consider a FIFO channel connecting producer to consumer:

~~~mermaid
flowchart LR
    P["Producer: 1,000 tokens/s"] --> Q["FIFO queue"]
    Q --> C["Consumer: 700 tokens/s"]
~~~

Assume steady rates, no bursts, and continuous consumer operation. The accumulation rate is approximately:

\[
r_{\text{backlog}} = r_p - r_c
\]

With `r_p = 1000` tokens/s and `r_c = 700` tokens/s:

\[
r_{\text{backlog}} = 300\ \text{tokens/s}.
\]

After 10 seconds, the queue grows by about 3,000 tokens if initially empty. This is only a simple traffic model; reality also includes bursts, latency, overhead, and process idle intervals.

If the producer stays faster than the consumer over the long term, an ideal KPN channel needs capacity that grows over time. Unbounded KPN preserves semantics, yet implementations with finite memory cannot hold infinite data.

### 4.2. What Is Boundedness?

A channel is **bounded** if the number of pending tokens on the channel has a finite upper limit across all considered executions. Specify clearly whether that bound applies to:

- One specific input or all valid inputs?
- One time window or the entire network lifecycle?
- One specific schedule or all fair schedules?
- Channel queues alone or also process internal memory?

Measuring that a queue never exceeded 500 tokens in one run **does not prove** the queue is always bounded. It is merely an observation of the tested workload and configuration.

### 4.3. Why Is General Memory Analysis Hard?

In general KPN, a process can execute arbitrary computations before reading or writing tokens. The number of emitted tokens can depend on a complex computation over all inputs read so far.

For instance, a process could do:

~~~text
n = read(input)
if complexCondition(n):
    repeat manyTimes(n):
        write(output, token)
else:
    write(output, oneToken)
~~~

Without a bound on `n`, output token counts can also lack a simple static bound. In general, determining accurately whether every channel stays bounded is **undecidable**; no general static analysis algorithm exists that always answers correctly for every arbitrary KPN.

This does not mean no KPN can be analyzed. Networks with restricted structure, fixed token rates, finite states, or bounded input domains can still be analyzed with appropriate methods.

## 5. Unbounded Channels vs. Finite Queues: Two Different Semantics

Theoretical KPN assumes channel writes do not block on capacity. In implementations, finite queues are commonly used to protect memory.

~~~text
Ideal KPN:
    write(token) -> append token to FIFO, never wait for space

Finite queue:
    write(token) -> if full, may have to wait,
                    reject, drop, or apply another policy
~~~

Implementation choices have different consequences:

| Policy When Queue Is Full | Behavior | Semantic Impact |
| --- | --- | --- |
| **Blocking write** | Writing process must wait for consumer to free space | Can create new deadlocks; progress schedule changes |
| **Drop newest** | Discard newly arriving token | Output data loss |
| **Drop oldest** | Discard oldest token to retain recent data | Alters observed history |
| **Fail fast** | Raise error or stop process | Network terminates per error policy |
| **Spill-to-disk** | Move backlog to external storage | Reduces RAM pressure yet increases I/O and latency |
| **Backpressure** | Throttle upstream when possible | Changes emission rate, requires cooperative sources |

**Blocking writes do not belong to standard ideal KPN semantics.** They typically appear when turning unbounded channels into finite queues in implementation. Consequently, a program that runs cleanly under ideal KPN is not guaranteed to run under every finite queue capacity.

### 5.1. Example of Finite-Buffer Deadlock

Suppose two channels have capacity 1 and both already contain one token. Next, both processes want to write to their own outgoing channels before reading the other channel:

~~~mermaid
flowchart LR
    P["Process P"] -->|"write A: full"| A["Channel A"]
    A --> Q["Process Q"]
    Q -->|"write B: full"| B["Channel B"]
    B --> P
~~~

If both writes are blocking, P waits for Q to read A, and Q waits for P to read B. Yet both processes are stuck on their write statements and cannot execute their reads. Neither process frees any space.

In the unbounded KPN model, neither write blocks on a full queue; this particular deadlock never occurs for that reason. This example shows **buffer bounds can change behavior**, not merely act as a harmless memory optimization.

## 6. Deadlock, Quiescence, and Progress

### 6.1. Blocking Reads Can Make Processes Wait

A KPN process blocks at a read if the channel has no tokens. Example feedback loop:

~~~mermaid
flowchart LR
    P["P: read B then write A"] -->|"A"| Q["Q: read A then write B"]
    Q -->|"B"| P
~~~

If both A and B are initially empty, P waits for B and Q waits for A. Neither process can produce the first token. This is a deadlock due to missing initial tokens.

One fix is supplying an initial token to the feedback loop, or designing a source process that emits initial data. Initial tokens must have valid meaning in the business model; adding tokens arbitrarily can corrupt results.

### 6.2. Not Every Waiting State Is Deadlock

Distinguish:

- **Valid quiescence:** sources have finished, no pending tokens remain, and processes have completed.
- **Waiting for input:** a process is waiting on a source that can still emit tokens later.
- **Deadlock:** necessary processes cannot continue because each waits on a condition no process can still produce.
- **Starvation:** a process is repeatedly denied CPU or service even though other system activity continues.

A snapshot showing many blocked processes is insufficient to declare deadlock. You need to know which sources are still alive, read/write conditions, pending tokens, and whether the scheduler still has runnable work.

### 6.3. Deadlock Is Not the Same as Termination

A network terminates properly when all processes have consumed all data and emitted completion signals per contract. Conversely, if processes wait for tokens that never arrive, the network may stop progressing without completing business logic.

When designing, clearly define stream-end signals, how end-of-stream is represented, and whether a process receiving end-of-data may terminate or must still wait on other channels.

## 7. Execution Schedules, Fairness, and Determinism

In standard KPN, processes can be interleaved by the scheduler in many ways. If the scheduler is fair and eligible processes eventually run, interleaving order does not change deterministic output stream semantics.

However, the schedule still impacts resources:

- A long-running process can delay serving other processes.
- Running producers far ahead of consumers can inflate queue depths.
- One schedule can produce higher peak memory than another despite identical token outputs.
- An unfair scheduler can starve processes, preventing the network from achieving desired progress.

**Fairness** usually means a continuously eligible process will eventually get a chance to run. Fairness does not automatically guarantee deadlines or maximum latency; a process may eventually run yet wait too long for real-time requirements.

### 7.1. Example: Two Schedules, Same Results, Different Peak Buffers

Suppose A emits 2 tokens per firing and B consumes 3 tokens per firing; initial channel state is 0. One balanced cycle requires A to fire 3 times and B to fire 2 times.

Schedule 1:

~~~text
A → A → B → A → B
tokens in queue: 2 → 4 → 1 → 3 → 0
peak = 4
~~~

Schedule 2:

~~~text
A → A → A → B → B
tokens in queue: 2 → 4 → 6 → 3 → 0
peak = 6
~~~

Both schedules consume all 6 emitted tokens and have the same total firings. Yet Schedule 2 needs a larger buffer. This is why resource analysis must consider **execution schedules**, not just token balance equations.

## 8. Why Are Many General Questions Undecidable?

General KPN allows processes to perform arbitrary sequential computations and control reads/writes based on computed results. With this power, a process can simulate a general-purpose computation program.

If there were an algorithm that always answered accurately for every KPN "does this network terminate?" or "does this channel remain bounded for all inputs?", we could use it to solve general decision problems that have no algorithm for all programs, such as the halting problem.

Therefore, for **general networks without additional restrictions**, no static analyzer can always accurately prove all properties such as:

- Whether a process will ever terminate.
- Whether a channel's tokens can grow without bound.
- Whether a network will always progress for all valid inputs.
- Whether a specific memory limit suffices for every run.
- Whether a deadline will always be met for all data.

State this precisely: **undecidable in the general case** does not mean every instance is intractable. Many concrete instances can be proven via analysis, input constraints, or testing. Restricted subclasses can have efficient analysis algorithms.

### 8.1. Bounding Inputs and Bounding Behavior

If an application guarantees:

- Each file has at most 1 million records.
- Each record produces at most 5 tokens.
- Processes retain no history beyond a 10-minute window.
- Process and channel counts are fixed.

then the analysis space has been narrowed. You can compute a coarse bound on generated tokens and needed memory, then verify processing schedules and internal state.

Without bounds on input size or outputs per token, any memory estimate from a small workload is only an **operational estimate**, not a proof of boundedness.

## 9. More Precise Analysis by Restricting the Model

A full general KPN is not always needed. When business requirements allow, imposing restrictions makes analysis easier:

| Design Constraint | Analysis Benefit |
| --- | --- |
| Fixed consumption/production rates per firing | Enables SDF-style balance equations and repetition vectors |
| Rates varying in a known cycle | Enables CSDF and phase-based analysis |
| Bounded maximum output tokens | Enables worst-case backlog estimation from inputs and schedules |
| Finite process state count | Enables state models/model checking within suitable scope |
| Acyclic graph | Eliminates certain feedback deadlocks, though sources and termination still need checking |
| Defined queue capacities | Enables testing/verifying behavior with specific queue-full policies |
| Bounded input size and processing time | Basis for calculating memory, throughput, and deadlines |

### 9.1. SDF Analysis When Rates Are Fixed

For an edge connecting A and B, if A emits `p` tokens per run and B consumes `c` tokens per run, firing counts `q_A, q_B` in a balanced cycle must satisfy:

\[
p q_A = c q_B.
\]

For example, A emits 2 and B takes 3:

\[
2q_A = 3q_B
\]

the smallest positive integer solution is `q_A=3` and `q_B=2`. Once a valid schedule is chosen, you can simulate token counts on the edge step by step to find peak buffer usage for **that schedule**.

This helps when actors truly obey fixed rates. If output token counts depend arbitrarily on data, you cannot pick a fixed repetition vector and treat it as a proof for all runs.

### 9.2. Worst-Case Analysis Instead of Exact Prediction

In systems with bounded inputs and rates, exact per-schedule predictions are sometimes unnecessary. You can compute a **conservative upper bound**:

- Maximum producer emission rate.
- Minimum consumer consumption rate.
- Maximum burst size.
- Maximum consumer interruption duration.
- Maximum tokens retained internally by each process.

An upper bound may exceed actual needs, yet helps pick safe capacities. If the upper bound is too large, optimize algorithms or change graph structure.

## 10. Executing on Finite Resources

When turning theoretical KPN into a real program, decide how each channel and process is mapped.

### 10.1. Queue Limits

Setting a capacity for each queue controls RAM, yet requires defining what happens when full:

- Producer waits for consumer.
- Producer receives an error.
- Tokens are dropped per policy.
- Data is moved to external storage.

Never just set a small capacity and assume original KPN semantics stay intact. Check cycles and progress when blocking writes exist.

### 10.2. Backpressure and Data Sources

Backpressure helps if sources can cooperate by slowing down. With devices or external systems that only push data, the application may be unable to stop emission. In that case, choose finite buffers, durable queues, sampling, load shedding, or rejecting data.

In Reactive Streams, `Subscription.request(n)` expresses demand in item counts the subscriber is ready to accept, not a per-second rate limit. A KPN FIFO queue and a demand-driven Publisher do not automatically share identical semantics; adapters between the two must define translation rules clearly.

### 10.3. Bounding Internal State

Even when channels have finite capacity, a process can retain an unbounded collection in memory. For instance, a process reads all tokens before processing:

~~~text
all = []
while token = read(input):
    all.add(token)

sort(all)
write(output, all)
~~~

The input queue may stay small because the process reads quickly, yet the `all` list still grows with input size. Thus, bounded channels do not guarantee bounded memory across the whole network.

You can switch to batch/window processing, streaming aggregation, or cap retained items. Check whether this change preserves accurate business results.

## 11. Measuring and Testing Resource Behavior

Static analysis and runtime measurement complement each other. Metrics to track:

| Metric | Meaning | Alert When |
| --- | --- | --- |
| **Queue depth** | Pending tokens on each channel | Sustained growth or hitting thresholds |
| **High-water mark** | Peak observed queue depth | Approaching allocated capacity |
| **Producer/consumer rate** | Emission and consumption rates | Producer exceeds consumer long-term |
| **Process utilization** | CPU/I/O and blocked time | A process is bottlenecked or starved |
| **End-to-end latency** | Time a token takes from source to sink | Exceeding SLA |
| **Blocked-read duration** | Time process waits for input | Possibly slow source or missing tokens |
| **Blocked-write duration** | Time waiting for queue space | Possibly slow consumer or undersized buffer |
| **Memory per process** | Internal state memory | Grows with input or fails to release |
| **Retry/error count** | Errors and retry counts | Can create duplicate tokens or backlogs |

Test scenarios should include:

1. Empty input, small input, and maximum supported input.
2. Producer faster than consumer over extended periods.
3. Large bursts following quiet intervals.
4. A process running slow, failing, or stopping abruptly.
5. Queues hitting capacity in finite-implementation models.
6. Feedback cycles with and without initial tokens.
7. High scheduler load to observe starvation and latency.
8. Replays/retries regenerating tokens to verify idempotency.

Long-running **soak tests** help detect slowly growing backlogs, state leaks, or unreleased resources. However, a few hours of stable runs do not prove boundedness for all inputs; they only add empirical evidence.

## 12. Example: Backlog Analysis and Capacity Selection

In a telemetry pipeline, a producer emits at most 1,200 samples/s, and a consumer processes at least 900 samples/s under normal conditions. Each normalized sample occupies 200 bytes on average in the queue. Suppose a burst lasts 5 seconds with no dropped data.

Rate difference:

\[
1200 - 900 = 300\ \text{samples/s}.
\]

Additional backlog over 5 seconds:

\[
300 \times 5 = 1500\ \text{samples}.
\]

Corresponding data volume:

\[
1500 \times 200 = 300\,000\ \text{bytes}.
\]

This is **an estimate of the incremental backlog**, excluding object overhead, queue nodes, metadata, alignment, downstream buffers, and processing-time variance. If the system must withstand longer bursts, capacity must be sized for the burst envelope and backlog recovery time, not just the 5-second growth.

If the producer keeps emitting 1,200 samples/s while the consumer processes only 900 samples/s indefinitely, no finite capacity will ever suffice forever. You must then:
- Speed up the consumer or scale processing capacity.
- Throttle the producer if the source supports it.
- Accept dropping/sampling per business policy.
- Offload data to queues/storage with capacity and retention plans.
- Change architecture or rate contracts.

## 13. Process for Evaluating a General KPN

You can use the following process during a design review:

1. **List processes and channels.** Which channels does each process read/write? Are there feedback loops?
2. **Document process semantics.** Read conditions, tokens consumed/emitted, internal state, and side effects.
3. **Define the input domain.** Max size, rates, bursts, malformed data, and termination conditions.
4. **Identify properties to prove.** Boundedness, deadlock freedom, termination, throughput, latency, or deadlines?
5. **Find analyzable structure.** Fixed rates, phase cycles, finite states, DAGs, or token bounds.
6. **Define implementation resources.** Queue capacities, blocking/drop/spill policies, threads, memory, and I/O.
7. **Analyze cycles and fairness.** Initial tokens, progress paths, schedulers, and starvation risks.
8. **Load-test and observe runtime.** Bursts, overload, slow consumers, failures, retries, and soak tests.
9. **Set operational thresholds.** Queue high-water marks, latency, timeouts, alerts, and breach actions.

Design review outcomes should clearly mark which properties are **proven**, which are merely **estimated**, and which have only been **tested under specific workloads**.

## 14. Practice Exercise: Unbounded Producer and Finite Consumer

**Prompt:** A process P reads each event from a source and writes one token to channel K. Process C reads K and calls a processing service. The source can emit 2,000 tokens/s; C processes 1,500 tokens/s on average.

Answer:

1. Using ideal KPN with unbounded channels, what happens to the backlog if both rates hold steady?
2. If the implementation queue has capacity 5,000 tokens and the producer cannot be throttled, roughly how long until the queue fills from empty?
3. If switching to blocking writes, why does behavior no longer match an ideal KPN channel?
4. If C slows down due to an external service, state three measures to reduce overload risk and their trade-offs.
5. Why does measuring the queue during a single 10-minute run not prove the channel is always bounded?

<details>
<summary>Suggested Solution</summary>

The rate difference is:

\[
2000 - 1500 = 500\ \text{tokens/s}.
\]

With queue capacity 5,000 tokens, if rates are constant and initially empty:

\[
t = \frac{5000}{500} = 10\ \text{seconds}.
\]

In ideal KPN, writes never block because channels are unbounded, so the backlog continues growing. A finite queue with blocking writes will block the producer when full; if cycles exist, blocking writes can create deadlocks. Other measures include backpressure if the source cooperates, bounded queues with overflow policies, spill-to-disk, sampling/dropping, and scaling consumer capacity. Each option alters latency, cost, completeness, or data semantics in its own way.

A 10-minute observation only shows behavior for the tested workload and schedule; it does not prove every input or run has a finite backlog bound.

</details>

### Self-Check Questions

1. **Does standard KPN have blocking writes when a channel is full?** No; the ideal model assumes unbounded channel capacity.
2. **Does determinism prove a queue is bounded?** No; stream results can be deterministic while pending tokens grow without bound.
3. **Can finite queues create new deadlocks?** Yes, if blocking writes make processes wait for space while no process can read to free it.
4. **Does a fair scheduler guarantee deadlines?** No; fairness places no upper bound on waiting time.
5. **Do bounded queues guarantee network-wide bounded memory?** No; processes can hold internal state that grows without bound.
6. **When is SDF analysis useful?** When token consumption/production rates are fixed and model assumptions are satisfied.
7. **Does load testing prove general boundedness?** No; it only provides evidence for the tested workload and duration.

## 15. Terms to Remember

| Term | Meaning |
| --- | --- |
| **Kahn Process Network (KPN)** | Network of sequential processes communicating via FIFO channels |
| **Blocking read** | Read that waits when the channel has no tokens yet |
| **Unbounded FIFO** | Ideal channel without a capacity limit |
| **Boundedness** | Property that token counts/memory remain finitely bounded |
| **Least fixed point** | Smallest fixed-point solution describing streams in the network |
| **Determinism** | Stream results independent of scheduler interleaving under KPN assumptions |
| **Termination** | Process or network completion |
| **Deadlock** | Needed processes cannot progress due to mutual waiting |
| **Liveness** | Property that the system eventually makes progress/needed events occur |
| **Fairness** | Policy preventing starvation of continuously eligible processes |
| **Backlog** | Tokens emitted yet not yet consumed |
| **High-water mark** | Highest observed backlog level |
| **Backpressure** | Regulating data emission according to acceptance capacity |
| **Worst-case bound** | Proven upper bound under a specific set of assumptions |

## 16. Conclusion

General KPNs can express very flexible process networks and provide deterministic stream semantics under standard assumptions. However, **determinism does not mean predictable bounded memory, termination, deadlock freedom, throughput, or deadlines**. Ideal unbounded FIFO channels also differ from finite queues in implementations.

To operate safely, define input domains, rate and token bounds, and analyze cycles, schedules, fairness, buffers, and internal state. For general networks, some resource properties cannot be statically decided for all cases; the practical solution is constraining the model, proving bounds within assumptions, combining measurement/testing, and explicitly defining policies when resources hit limits.
