# Unbounded Channels and Storage Assumptions

## 1. Why Do Kahn Process Networks Assume Unbounded Channels?

In **DATAFLOW_PROGRAMMING**, a program can be modeled as a network of processes exchanging data over directed channels. Each process reads input data, performs computations, and writes results to output channels. **Kahn Process Networks (KPN)** is a classic model using deterministic processes and unbounded FIFO channels to describe how computation is coordinated through data streams.

The **unbounded channel** assumption carries an important meaning: when a process writes a value, the write operation does not have to wait for the receiver to consume previous data. A process only waits when reading from a channel that does not yet have data. Consequently, producer and consumer speeds do not have to match at every instant; data can accumulate in the channel awaiting processing.

```mermaid
flowchart LR
    P["Producer\nemits tokens"] -->|"Unbounded FIFO"| C["Consumer\nreads tokens"]
    C --> O["Result"]
```

In the theoretical model, this assumption separates computational semantics from memory allocation strategies and prevents a write operation from blocking merely because a temporary buffer is full. Real computers, however, have finite RAM and storage capacity. In implementation, we must understand KPN's assumptions accurately in order to choose appropriate queues, backpressure, spill-to-disk, and rate-control mechanisms.

This lesson belongs to the **Kahn Process Networks** chapter in the **DATAFLOW_PROGRAMMING** module. After this lesson, you will be able to:

- Describe KPN assumptions regarding processes, FIFO channels, and read/write operations.
- Explain why unbounded channels help preserve deterministic network semantics.
- Analyze pending data volume in channels and the risk of unbounded memory growth.
- Distinguish deadlocks caused by missing data from processes blocking when a finite buffer is full.
- Evaluate ways to approximate KPN using bounded queues, backpressure, or out-of-memory storage.

## 2. The Kahn Process Network Model

A KPN consists of the following main components:

- **Process:** a sequential computation with private internal state that communicates with other processes via channels.
- **Channel:** a unidirectional transmission link holding a sequence of tokens in FIFO order.
- **Token:** a value written into a channel by a process and retrieved by a receiving process.
- **Network:** a set of processes and channels connecting them into a directed graph; the graph may contain feedback cycles.

In the classical KPN model, a channel typically has **one writer and one reader**. If multiple sources must be combined, an explicit merge process must be modeled; if one piece of data must be sent to multiple destinations, use a split/broadcast process or separate output channels. This rule ensures that token ordering on each individual channel has deterministic meaning.

```mermaid
flowchart LR
    A["Process A"] -->|"channel a"| B["Process B"]
    B -->|"channel b"| C["Process C"]
    C -->|"channel c"| B
    B -->|"result"| D["Output"]
```

Channel `c` forms a feedback loop from `C` back to `B`. Thus KPN is not limited to DAGs; networks can represent iterative computations and state circulating across cycles. For a cycle to operate, initial data is required, or a process must be able to emit tokens without waiting for tokens trapped in that very cycle.

### 2.1. Read and Write Behavior

The two basic operations have distinct semantics:

| Operation | Behavior in KPN | When Must a Process Wait? |
|---|---|---|
| `read(channel)` | Takes the first token in FIFO order and removes it from the channel | When the channel has no tokens yet |
| `write(channel, token)` | Appends the token to the tail of the channel | Never waits because the channel is assumed unbounded |

A process normally executes in its own statement order. For example:

```text
process Double:
    while true:
        value = input.read()       // waits if input has no tokens yet
        output.write(value * 2)    // never waits in the KPN model
```

When `input` is empty, process `Double` blocks at `read`. When a token appears, it reads that token, computes, and writes the result. Even if `output` has no consumer reading it yet, the `write` operation still completes in the theoretical model.

If the end of a finite stream needs to be represented, an explicit end signal such as `EndOfStream` or a sum token type `Data | End` must be defined. You must never implicitly treat "channel temporarily empty" as "stream has ended": those are two different states.

## 3. Channel and Storage Assumptions

Classical KPN semantics generally rest on the following assumptions. These are **model assumptions**, not guarantees provided by every library queue.

| Assumption | Meaning | Consequence |
|---|---|---|
| **Unbounded capacity** | A channel can hold arbitrarily many tokens | Writers never block due to a full queue |
| **FIFO** | Tokens are read in the exact order written | Consumers observe the producer's emission order |
| **No data loss** | Written tokens do not vanish on their own | Every token is retained until read |
| **No duplication** | One write creates one token on the channel | One read consumes one corresponding token |
| **Unidirectional transfer** | A channel connects writer to reader | No reverse reading on the same channel |
| **Blocking read** | Reader waits when no token is present | Processes do not guess unarrived values |
| **Non-blocking write** | Writer appends tokens even when reader is slow | Speed differences are absorbed by storage |
| **Deterministic processes** | Same state and same input sequences yield same behavior/outputs | Execution schedule does not dictate result content |

Channels are typically initially empty unless the model or problem declares an initial sequence of tokens. Read/write operations take effect atomically per token: the reader takes the first token; the writer appends to the tail. Data inside a token should be treated as passed by value; if multiple processes mutate the same mutable object through a shared reference, that constitutes a shared-memory mechanism outside the simple FIFO contract and can break determinism.

### 3.1. Unbounded Channels Do Not Mean Unbounded Memory for the Whole Program

The unbounded assumption applies to **channel capacity** in the model. A process can still hold internal state, variables, lookup tables, or other storage regions. KPN does not automatically prove those structures are bounded in size. If a process accumulates all input data in a list, its memory can still grow without bound even if channels are drained steadily.

Therefore, we should distinguish:

- **Unbounded channel:** models a channel capable of storing arbitrarily many tokens.
- **Unbounded process state:** a process may hold state that grows without bound.
- **Unbounded computation:** a network may continue computing indefinitely or emitting infinitely many tokens.

These three concepts are related but not interchangeable.

## 4. Why Does the Unbounded Assumption Support Determinism?

In KPN, a deterministic process handles data in its own order. When reading a channel, it takes only the first available token; if none exists, it waits. When writing, it does not observe whether the consumer is idle. Consequently, a process cannot change its result simply because a queue happened to be full when the writer ran.

For example, a producer emits `1, 2, 3` and a consumer doubles them:

```mermaid
flowchart LR
    P["Producer: 1, 2, 3"] --> Q["FIFO: 1 → 2 → 3"]
    Q --> C["Consumer: x * 2"]
    C --> R["2, 4, 6"]
```

The producer might run fast and write all three tokens before the consumer is scheduled. It might also interleave with the consumer. In both cases, the consumer still reads `1`, `2`, `3` in order and emits `2`, `4`, `6`. Execution timing differs, yet **the result sequence is identical**.

### 4.1. Interpretation via Input Sequences

A process can be viewed as a function that takes input token sequences and produces output token sequences. If processes are deterministic functions and channels preserve FIFO order, the network's output does not depend on a particular interleaving schedule, provided processes continue getting opportunities to run.

An important intuition is **prefix monotonicity**: once a process has enough of an input prefix to produce an output prefix, supplying additional future data must not alter the output tokens already determined. Classical KPN semantics are often described via continuous functions over stream domains, and a network can be interpreted through a *least fixed point* solution.

You do not need fixed-point computations to program a simple pipeline, but this concept explains why processes can execute incrementally as data arrives while preserving a consistent global semantics.

### 4.2. Why Can't You Pick an Input Simply by Which Channel Currently Has Data?

Suppose a process has two inputs `A` and `B`. If it reads from whichever channel happens to have a token first, the result can depend on scheduling and arrival timing. Given the same two input sequences, one schedule reading `A` first and another reading `B` first can produce different output orders.

Classical KPN uses **blocking reads on channels selected by deterministic logic**; it does not provide a check for "which channel is ready with data" so that a process branches on arrival speed. If two streams must be combined, the process must define a read order, a key-based join rule, or an explicit token protocol. Using `select` based on whichever event arrives first can introduce non-determinism into the network.

## 5. Backlog and Memory Growth on Channels

Unbounded channels do not block writers, yet unread data still consumes memory or storage space. Let:

- \(B(t)\): number of tokens waiting in the channel at time \(t\);
- \(P(t)\): total tokens written to the channel up to time \(t\);
- \(C(t)\): total tokens read from the channel up to time \(t\);
- \(B(0)\): initial number of tokens.

When no tokens are lost or duplicated:

\[
B(t)=B(0)+P(t)-C(t).
\]

If the average producer rate is \(\lambda\) tokens/second and the consumer rate is \(\mu\) tokens/second, during a steady phase:

\[
\frac{dB}{dt}\approx\lambda-\mu.
\]

If \(\lambda>\mu\) over a sustained period, the backlog grows roughly linearly over time. For example, if a producer emits 1,200 tokens/second while the consumer processes 1,000 tokens/second, the backlog grows by about 200 tokens/second. After 10 minutes, there can be roughly 120,000 pending tokens if rates or policies do not change.

<caption>Example of backlog growth when producer rate exceeds consumer rate.</caption>

| Time | Cumulative Producer | Cumulative Consumer | Backlog |
|---:|---:|---:|---:|
| 0 s | 0 | 0 | 0 |
| 10 s | 12,000 | 10,000 | 2,000 |
| 60 s | 72,000 | 60,000 | 12,000 |
| 600 s | 720,000 | 600,000 | 120,000 |

Even when \(\lambda\le\mu\) on average, backlogs can still grow large due to bursts, GC pauses, network latency, or batch-oriented consumer processing. Average rates alone are not sufficient to prove required peak capacity; burst distributions and latency bounds must be examined.

### 5.1. When Can Backlog Be Bounded?

Backlog can remain bounded if producer and consumer have suitable rate relationships, incoming data has bounded bursts, the consumer does not stall for too long, and no branch retains tokens indefinitely. However, **unbounded channels do not automatically guarantee bounded backlog**. To establish a bound, you must analyze the accumulated bound of `P(t)-C(t)` or employ rate/volume control mechanisms.

## 6. Deadlock in KPN and Limits of the Storage Assumption

Unbounded channels eliminate writers blocking because a channel is full. They do **not eliminate all deadlocks**, however. A network can deadlock when every process is waiting to read a token and no process can produce the required token.

```mermaid
flowchart LR
    A["Process A\nwaits for token from B"] -->|"channel AB"| B["Process B\nwaits for token from A"]
    B -->|"channel BA"| A
```

If both channels are initially empty, `A` waits to read from `B`, and `B` waits to read from `A`. Neither can emit the first token. This is a **deadlock due to missing initial tokens**, unrelated to channel capacity.

One way to avoid it is to initialize a control or state token on an edge, if that fits the problem. For example, an accumulation loop needs an initial state value of `0`; this token enables the first process to operate.

### 6.1. Deadlock from Finite Buffers Is a Different Issue

If unbounded channels are replaced by finite queues, writes can block when queues are full. In a cyclic network, one process might block trying to write to a full channel while the consumer of that channel is waiting for data from another channel. If the dependency chain forms a cycle, the entire network can halt even though unbounded KPN could continue.

Therefore, we must distinguish:

| Phenomenon | Cause | Can It Happen in Ideal KPN? |
|---|---|---|
| Reader waiting | Channel has no tokens yet | Yes; this is normal behavior, not necessarily deadlock |
| Deadlock from missing tokens | Processes wait on each other; none can emit needed token | Yes |
| Writer waiting on full queue | Finite channel out of space | No, because ideal KPN has unbounded channels |
| Starvation | Scheduler repeatedly denies CPU to a runnable process | Can happen without fairness assumptions |
| Out of memory | Backlog or process state exceeds real machine capacity | Outside ideal storage model, but can occur in implementation |

A process blocked on read does not mean the network is deadlocked. Another process might be running and about to produce the token. When diagnosing deadlock, you must examine **the entire state of processes and channels**, not just look at one empty queue.

## 7. From Theoretical Channels to Finite Buffers

Real machines do not have infinite memory. Common implementation approaches include:

| Implementation Approach | Characteristics | Trade-Offs |
|---|---|---|
| Unbounded RAM queue at API level | Easy to implement close to KPN; writes do not wait under normal conditions | Memory is still finite; backlog can cause OOM |
| Bounded RAM queue | Capacity is controlled; writes can wait or be rejected | Introduces backpressure or overflow errors; can alter liveness |
| Spill-to-disk | Offloads part of backlog to non-RAM storage | Increases I/O and latency; requires capacity and recovery management |
| Credit/demand protocol | Consumer grants permission to send tokens | Controls in-flight data; requires building control protocol into design |
| Drop/sample/coalesce | Discards, samples, or merges data under overload | Alters observed data; only suitable if business logic permits |

### 7.1. Finite Queues May Preserve Results Yet Change Progress

In an acyclic linear pipeline, a finite queue usually just slows the producer down when the consumer falls behind. Without data loss and as long as processes continue to be scheduled, the final output sequence can match the KPN model, differing only in completion time.

In a network with cycles or multiple outputs, however, a blocked writer can prevent a process from emitting data needed on another edge. Thus, one cannot conclude that replacing unbounded queues with finite queues only affects performance. It can introduce new deadlocks or change network liveness. Topology, write order, buffer sizes, and read rules must all be analyzed.

### 7.2. Calculating Capacity from Backlog Bounds

If a system has known burst limits and minimum consumption rates, required capacity can be estimated. A simple model:

\[
capacity\ge B_{initial}+B_{burst}+B_{inflight},
\]

where:

- \(B_{initial}\): tokens already present at startup;
- \(B_{burst}\): tokens that can arrive in excess of consumption during a burst window;
- \(B_{inflight}\): tokens held by producers/workers not yet accounted for in the queue.

This is only a budgeting breakdown, not a formula proven valid for every topology. With multiple edges, each buffer and network-wide dependency relationship must be analyzed. Without bounds on bursts or on how long a consumer can pause, no finite capacity can be proven sufficient in all cases.

## 8. Java Example: A Finite Queue Is Not an Ideal KPN Channel

Java's `BlockingQueue` can illustrate blocking reads and blocking writes when full. The example below intentionally uses `ArrayBlockingQueue` to demonstrate **a finite channel**:

```java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.BlockingQueue;

public class BoundedChannelDemo {
    public static void main(String[] args) throws InterruptedException {
        BlockingQueue<Integer> channel = new ArrayBlockingQueue<>(2);

        channel.put(10); // queue: [10]
        channel.put(20); // queue: [10, 20]

        // Now the queue is full. put(30) would wait until space becomes available.
        // In ideal KPN, write(30) never waits because queues are unbounded.

        int first = channel.take(); // removes 10, freeing one slot
        channel.put(30);            // now 30 can be written

        System.out.println(first);  // 10
        System.out.println(channel.take()); // 20
        System.out.println(channel.take()); // 30
    }
}
```

Save as `BoundedChannelDemo.java`, compile, and run on JDK 17 or higher:

```bash
javac BoundedChannelDemo.java
java BoundedChannelDemo
```

In Java:

- `take()` waits when the queue is empty, close to blocking-read semantics.
- `put()` waits when the queue is full, differing from KPN's non-blocking write assumption.
- `ArrayBlockingQueue<>(2)` has a capacity of exactly 2 tokens; it is not an unbounded channel.
- `offer()` can return `false` when full; if that result is ignored, data can be lost at the application layer.

`LinkedBlockingQueue` without a capacity argument is also **not truly unbounded**: its internal limit is `Integer.MAX_VALUE`, and physical memory remains finite. Switching to a larger queue only postpones running out of memory; it does not replace backlog analysis.

## 9. Backpressure and KPN: Semantic Differences to Understand

Backpressure is a mechanism where downstream notifies upstream of its capacity to accept data. In Reactive Streams, `Subscription.request(n)` grants permission to emit at most `n` additional items by contract. Ideal KPN instead assumes a writer can write without waiting for the consumer.

Both approaches address the same practical problem—a producer faster than a consumer—but via different mechanisms:

| Ideal KPN | Pipeline with Backpressure |
|---|---|
| Writer writes to channel without waiting on capacity | Producer is constrained by demand/capacity |
| Backlog can grow arbitrarily | Number of in-flight items is controlled by protocol |
| Model decouples process speed from writing | Emission rate depends on signals from downstream |
| Requires unbounded storage assumption | Requires defining buffers, demand, cancel, and overflow |

You should not call backpressure "an exact faithful implementation of an unbounded KPN channel." When a producer stops because it ran out of credits, the process has observed a control condition that does not exist in ideal KPN. Nonetheless, a system can use backpressure as an implementation mechanism to control resources, provided you understand its impact on liveness and preserve ordering/data per contract.

If you want to stay closer to KPN behavior, you can:

- Use spill-to-disk to absorb large backlogs without holding everything in RAM.
- Design finite buffers sized and proven sufficient for the topology and committed bursts.
- Break cycles using credit protocols designed not to form wait loops.
- Explicitly define overload behavior: pause, retry, reject, persist durably, or intentionally drop.

## 10. Unbounded Channels in Multi-Process Networks

Suppose an analytics process receives data from two channels `A` and `B`, then writes to `C`:

```mermaid
flowchart LR
    PA["Producer A"] --> QA["FIFO A"]
    PB["Producer B"] --> QB["FIFO B"]
    QA --> M["Process Merge"]
    QB --> M
    M --> QC["FIFO C"]
    QC --> S["Sink"]
```

Because each channel has its own order, KPN does not automatically define a global order between tokens from A and B. The order in which the process reads the two channels depends on **Process Merge's deterministic logic**. If it always reads one token from A then one token from B, it may wait on A even when B already has data. If it reads from "whichever channel arrives first," results can depend on timing and execution schedules, no longer guaranteeing classical determinism.

Another design is for producers to attach keys/sequence numbers and for the merge process to join by key. In that case, unbounded channels can store early-arriving tokens until their counterparts arrive; in return, keyed state can grow without bound if one side is missing data.

### 10.1. Unbounded Channels and Feedback Loops

In a cyclic network, channels can hold tokens across multiple iterations. Initial tokens affect which process can run first. Unbounded channel size prevents writers from blocking due to fullness, but **does not create initial tokens** and does not solve deadlocks where all processes are waiting to read.

When implementing with finite buffers, you must consider initial token counts, tokens produced per iteration, and read/write ordering. A capacity sufficient for one iteration may not suffice when multiple processes run concurrently or burst across multiple iterations.

## 11. Storage Design and Real-World Operations

When moving from the theoretical model to a production system, the following decisions must be made:

| Question | Design Direction |
|---|---|
| How long can the producer emit faster than the consumer? | Measure bursts and determine maximum backlog to tolerate |
| How large are tokens? | Calculate capacity in bytes, not just token count |
| Can data be persisted durably? | Choose RAM, disk log, or message broker and retention policy |
| What happens when a buffer is full? | Block, backpressure, spill, reject, or drop per contract |
| If a process fails, what happens to pending tokens? | Define durability, checkpointing, replay, and deduplication |
| Can multiple edges cause deadlock? | Analyze cycles, write order, and required capacities |
| How do you detect a slow consumer? | Monitor queue depth, oldest-token age, throughput, and wait time |

Useful observability metrics include:

- **Queue depth:** number of tokens currently waiting on each channel.
- **Queue bytes:** memory or disk space currently used.
- **Oldest token age:** age of the oldest unconsumed token.
- **Producer/consumer rate:** write and read rates over time intervals.
- **Blocked read/write time:** time processes spend blocked in read/write operations.
- **Drop/retry/spill count:** number of tokens dropped, retried, or spilled to disk.

Looking only at average throughput can miss a slowly but steadily growing backlog. Alert when queue depth or token age rises over sustained periods, even when CPU usage is not yet high.

## 12. Self-Practice Exercises

**Exercise 1 — Calculate Backlog.** A producer writes 800 tokens/second and a consumer reads 650 tokens/second. Assume constant rates, initially empty channel, and no lost tokens. After 2 minutes, how many tokens are waiting? If each token occupies 2 KiB on average, approximately how much storage is needed?

**Exercise 2 — Distinguish Deadlock.** Two processes A and B both wait to read from each other's channel; both channels are initially empty. Why does the network deadlock despite unbounded channels? Propose a reasonable initialization.

**Exercise 3 — Effect of Finite Buffers.** A process reads `inputA`, then writes `outputX`, then reads `inputB`. `outputX` has a finite buffer that is currently full. Explain why the process may fail to read `inputB` even though `inputB` already has tokens, and how this situation could affect other processes in the network.

**Exercise 4 — Check Determinism.** A process has two inputs. If it always reads A then B, results can be deterministic yet it sometimes waits even when B has tokens. If it reads whichever channel is ready first, what can make results schedule-dependent? Propose a clearer way to express the merge logic.

**Exercise 5 — Choose a Storage Strategy.** A log-processing pipeline may receive 5-minute bursts before the consumer catches up. Compare a large RAM queue, spill-to-disk, and backpressure; list the parameters you need to know before choosing.

### Suggested Answers

- **Exercise 1:** Difference is `800 - 650 = 150` tokens/second. After 120 seconds, backlog is `18,000` tokens. At 2 KiB/token, approximate size is `36,000 KiB`, roughly `35.2 MiB` (excluding object/queue overhead).
- **Exercise 2:** Both processes wait for tokens yet neither can emit the first token; unbounded capacity only eliminates waiting on full channels, not waiting on empty channels. You can add an initial token or a source process that emits initial data according to the business model.
- **Exercise 3:** Writing to `outputX` blocks because the buffer is full; since the process runs sequentially, it has not reached the `inputB` read statement. If another process needs tokens from `inputB` or an edge in a cycle, this block can trigger a cascading deadlock.
- **Exercise 4:** Selecting by availability can make merge order and output depend on token arrival times or scheduler decisions. You should define a fixed read order, join by key/sequence number, or use a deterministic coordinator process.
- **Exercise 5:** RAM queues are simple but require accounting for bursts, token size, and overhead; spill-to-disk increases capacity but adds I/O, retention, and recovery requirements; backpressure reduces backlog but can slow upstream and affect liveness. You need incoming/read rates, burst duration, RAM/disk limits, latency SLAs, and whether the topology contains cycles.

## 13. Summary

KPN assumes deterministic processes communicating over **unbounded FIFO channels**: reads block when no token is available, while writes never block because channels are treated as always having space. This assumption keeps network outputs independent of process interleaving schedules, provided processes obey deterministic semantics and get opportunities to run.

An unbounded channel is a mathematical assumption, not infinite RAM on a real machine. When implementing DATAFLOW_PROGRAMMING, you must analyze backlogs, producer/consumer rates, process state, and network cycles; then select finite buffers, spill-to-disk, or backpressure with full awareness of their impact on deadlock and liveness. **Do not confuse deadlock caused by missing tokens with a writer blocking because a buffer is full**: they have different causes and remedies.
