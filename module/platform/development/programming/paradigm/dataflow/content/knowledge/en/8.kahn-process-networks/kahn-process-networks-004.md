# Determinism When All Processes Are Deterministic

**Kahn Process Networks (KPN)** is a dataflow model in which independent processes exchange data via FIFO channels. A key property of the model is: **if every process exhibits deterministic behavior and obeys KPN communication rules, the output streams of the network are uniquely determined by the input streams, regardless of the interleaving order in which the scheduler runs the processes**.

This allows processes to run in parallel or on different machines while preserving the same data semantics. However, determinism does not imply that a program is guaranteed to terminate, never deadlocks, always runs fast, or has identical response times. To understand this properly, we need to examine assumptions about channels, read/write operations, process behavior, and scheduler fairness.

## 1. Recap of the Kahn Process Networks Model

A KPN consists of **processes** connected by directed **channels**. Each channel in the classical model is a single-writer, single-reader FIFO queue. A process executes sequentially internally, while different processes can execute concurrently.

```mermaid
flowchart LR
    A["Process A"] -->|"FIFO channel"| B["Process B"]
    A -->|"FIFO channel"| C["Process C"]
    B -->|"FIFO channel"| D["Process D"]
    C -->|"FIFO channel"| D
```

Core communication rules:

- **Blocking read:** if a channel has no token yet, the reading process must wait until data arrives.
- **Non-blocking write:** writing a token to a channel does not wait for the consumer to retrieve a token.
- **FIFO:** tokens are read in the exact order they were written on the channel.
- **Unbounded buffers in the theoretical model:** writes never block due to channel capacity.
- **Deterministic process:** given the same input streams, a process produces the same output streams and does not branch based on data arrival timing or scheduler state.

Each standard channel has one writer and one reader. If multiple sources must converge, we model an explicit merge process; we do not assume that multiple writers writing to the same channel will yield a deterministic global order.

## 2. What Does "Determinism" Mean?

Let us distinguish two levels:

**Process determinism:** given the same input streams, a process produces the same output streams. Computation rules, read ordering, and token emission conditions must be deterministic.

**Network determinism:** when all processes in a network obey the model, given the same input data, the output streams observed on each output channel are identical, even if the scheduler interleaves processes in different ways.

For example, the pipeline:

```mermaid
flowchart LR
    S["Source: 1, 2, 3"] --> M["Multiply by 2"]
    M --> O["Output"]
```

produces `2, 4, 6` whether the scheduler runs the source quickly followed by the transform, or interleaves source and transform step by step. The timing when each token appears may differ, yet **the sequence of values and token order on the output channel** remain identical.

An example with two inputs: a process always reads a token from A first, then a token from B, computes their sum, and writes to C:

```text
while true:
    a = read(A)
    b = read(B)
    write(C, a + b)
```

If A already has many tokens while B does not have its first token yet, the process waits at `read(B)`. It does not switch to reading A again merely because A has data available. This fixed read rule helps ensure determinism; it can also cause head-of-line blocking on a slow input.

## 3. Assumptions Behind KPN Determinism

| Assumption | Meaning | If Violated |
| --- | --- | --- |
| Deterministic process | Behavior depends only on data read and deterministic internal state | Same inputs can produce different results |
| Blocking read | Process only reads when a token is available; otherwise waits | Checking "is data available?" can make branches depend on schedule |
| Non-blocking write | Process does not wait for consumer to complete a write | Finite buffers can make processes block and create new deadlocks |
| FIFO channel | Preserves token order per channel | Reordering can change pairing and results |
| Unbounded buffer (in model) | Writes never block on channel capacity | Bounded buffers can affect progress |
| No input selection by readiness timing | Processes do not use select/peek to decide which branch to read first | Scheduler interleaving can alter consumption order |
| No non-deterministic sources outside contract | Does not rely on clocks, random numbers, unsynchronized shared mutable state, or non-deterministic side effects | Same data can still produce different results |

### 3.1. Do Not Probe Whether a Channel Has Data Yet

In standard KPN, a process does not use operations like:

```text
if A.isAvailable():
    x = read(A)
else:
    x = read(B)
```

If both A and B will emit tokens, yet A's token arrives earlier or later depending on the scheduler, the process may take different branches. The result then depends on **arrival timing**, not solely on the input streams.

Instead, a process reads according to a deterministic rule—for instance, always reading A then B. If streams need to be merged by event order, merge semantics with explicit rules (such as timestamps and watermarks) are required; you cannot read "whichever stream arrives first" and still claim schedule-independent results.

### 3.2. Do Not Branch Randomly or Based on Wall-Clock Time

The following behaviors undermine the determinism assumption if they affect outputs:

- Using `random()` to decide whether to emit or drop tokens.
- Using current wall-clock time to choose a branch without passing that timestamp as a process input.
- Reading shared variables updated by multiple processes without synchronization rules.
- Calling external services whose responses vary over time without treating those responses as recorded input data.
- Using timeouts to conclude an input is "absent" and taking an alternative branch.

If random values, timestamps, or external responses are passed in as **explicit inputs** fixed for the run, the process can still be deterministic with respect to that extended input set. The key is not letting the scheduler accidentally become an implicit source of decisions.

## 4. Why Do Different Execution Orders Produce the Same Result?

Each KPN process is a deterministic transformation from input streams to output streams. When a process writes a token, the token is appended to the tail of the FIFO. When a process reads an empty channel, it pauses; another process running and writing a token merely allows the waiting process **to resume**, without changing token order on the channel.

For example, suppose source A produces `1, 2, 3` and process B doubles each value:

**First Schedule**

```text
A: write(1), write(2), write(3)
B: read(1), write(2), read(2), write(4), read(3), write(6)
Output: 2, 4, 6
```

**Second Schedule**

```text
A: write(1)
B: read(1), write(2)
A: write(2)
B: read(2), write(4)
A: write(3)
B: read(3), write(6)
Output: 2, 4, 6
```

The two schedules have different interleavings yet do not alter B's input token stream. Because B is deterministic and reads FIFO, the output remains identical. The scheduler affects **when** processes run, not **the computation rules**.

### 4.1. Mathematical Perspective: Streams and Fixed Points

Each process can be viewed as a function over streams:

\[
F : (S_1, S_2, \ldots, S_n) \mapsto (T_1, T_2, \ldots, T_m)
\]

Where \(S_i\) are input streams and \(T_j\) are output streams. KPN uses a stream domain ordered by the **prefix** relation: \(s \sqsubseteq t\) means \(s\) is a prefix of \(t\). A longer stream appends tokens without modifying existing tokens.

In the model, a process function must be **monotonic and continuous** under this information ordering:

- **Monotonic:** supplying more input data does not cause the process to retract an already determined output prefix.
- **Continuous:** every finite output prefix can be determined from a suitable finite amount of input information.

Connecting processes forms a system of stream equations. The semantics of the network are described by the **least fixed point** of those equations. Intuitively, starting from unknown/empty information and accumulating tokens that processes can determine, we do not need to know which process the scheduler picked first to define the result.

You do not need to solve these equations in everyday applications, yet this perspective explains why determinism is a property of **process functions and channel contracts**, not thread execution order.

## 5. Determinism Differs from Fairness, Liveness, and Termination

This is a very common point of confusion:

| Concept | Question | Does KPN Guarantee It Automatically? |
| --- | --- | --- |
| Determinism | Do the same inputs yield the same output streams? | Yes, if processes and network satisfy the assumptions |
| Fairness | Does an eligible process eventually get scheduled to run? | No; requires fair scheduler assumptions or design |
| Liveness | Does the system continue making progress instead of getting stuck? | Not in every network; deadlock can occur |
| Termination | Does the whole network finish in finite time? | No; sources may be infinite or processes may wait forever |
| Performance | How soon are tokens emitted? | No; depends on resources, load, and scheduler |

**Determinism concerns the values and order of result streams; it is not a promise about timing.** A scheduler might starve a process indefinitely. In that case, outputs are never produced even though the semantics of the output, if produced, remain deterministic.

### 5.1. Fair Scheduling

A fair scheduler is generally understood to mean that a process continuously eligible to run will not be starved forever. Fairness supports **liveness**: operations capable of making progress will get a chance to execute. However, fairness cannot fix deadlocks caused by circular dependencies or a process waiting for data that will never be generated.

For instance, if process P is always ready yet the scheduler only runs Q and R, P makes no progress. If the scheduler switches to a fair schedule, P can run; outputs may appear sooner, while the content of the output under KPN remains unchanged.

### 5.2. A Deterministic Network Can Still Deadlock

Consider a two-process cycle:

```mermaid
flowchart LR
    A["Process A"] -->|"channel AB"| B["Process B"]
    B -->|"channel BA"| A
```

If A begins with `read(BA)` and B begins with `read(AB)` while both channels are empty, both wait. Neither process can emit a token to unblock the other.

This system does not have non-deterministic output; it **fails to progress**. Adding an initial token or changing the operation order so one process can write first allows the network to progress. Initial tokens and read/write conventions must belong to the network contract.

## 6. Role of FIFO and Ordering Within Each Channel

FIFO ensures a process receives tokens in the order the producer wrote them:

```text
Producer: write(A), write(B), write(C)
Consumer: read() -> A
          read() -> B
          read() -> C
```

FIFO **does not establish a global order across channels**. If P1 writes to A and P2 writes to B, KPN does not inherently define whether A or B must be observed first. When a process needs both, the process's own read rules determine how they are paired.

With a process:

```text
x = read(A)
y = read(B)
write(C, combine(x, y))
```

the pairing order is the first token of A with the first token of B, followed by the second pair, and so on. This is a deterministic rule, though not necessarily the right rule for every business case. If data must be joined by `orderId`, the process must buffer and join by key rather than assuming two streams stay synchronized by position.

### Multiple Sources of the Same Kind

In classical KPN, a channel has one writer. If there are two sources A and B, we typically use a merge process M:

```mermaid
flowchart LR
    A["Source A"] --> M["Merge process"]
    B["Source B"] --> M
    M --> O["Output channel"]
```

This diagram depicts one process M with two inputs and one output; not two independent processes MA/MB concurrently writing to one channel. If M uses the rule "read whichever input has data first," it can exhibit schedule-dependent behavior. To preserve determinism, M needs a deterministic rule—such as alternating round-robin between A and B, or joining by key/timestamp with a complete contract.

## 7. Bounded Buffers Can Alter Progress

Theoretical KPN assumes unbounded channels. On real hardware, RAM is finite, so implementations often use bounded buffers. When a buffer is full, write operations may block. This changes KPN's "non-blocking write" assumption.

Example:

```text
P1 --bounded channel A--> P2
P2 --bounded channel B--> P1

P1: write(A) then read(B)
P2: write(B) then read(A)
```

If both A and B are full, P1 and P2 can both block on their write operations, never reaching their reads to drain the buffers. With unbounded channels, this buffer-full blocking scenario does not arise.

**Bounded buffers do not automatically make data random**, yet they can alter the set of schedules capable of progressing and cause deadlocks absent from the unbounded model. Adding drop, overwrite, or reorder policies when full can directly alter data semantics.

In real systems, you need to:

- Estimate producer/consumer rates and buffer capacities.
- Choose a full-buffer policy: block, backpressure, spill to disk, reject, or drop per contract.
- Inspect dependency cycles and read/write operation ordering.
- Monitor queue depth, write wait time, and read wait time.
- Test with skewed load, bursts, and slow consumers.

This is where **the ideal KPN model** must be balanced against **physical resource limits**.

## 8. Java Example: Simulating FIFO Channels with Blocking Read and Non-Blocking Write

Java does not provide a class named KPN. We can simulate the basic idea using `LinkedBlockingQueue` without a capacity argument: `take()` blocks when the queue is empty, while `offer()` does not wait for the consumer to take data. This queue has a very large technical bound (`Integer.MAX_VALUE`), making it a **pragmatic approximation** of theoretical unbounded channels; physical memory remains finite.

The example uses three processes:

1. Source emits numbers 1, 2, 3 then sends an end token.
2. Transform reads each token, doubles it, and forwards it.
3. Sink reads and prints results.

```java
import java.util.concurrent.BlockingQueue;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.LinkedBlockingQueue;

public class KpnDeterminismDemo {
    sealed interface Message permits Data, End {}
    record Data(int value) implements Message {}
    enum End implements Message { INSTANCE }

    static void source(BlockingQueue<Message> output) {
        for (int value : new int[] {1, 2, 3}) {
            output.offer(new Data(value)); // Does not wait for consumer.
        }
        output.offer(End.INSTANCE);
    }

    static void transform(
            BlockingQueue<Message> input,
            BlockingQueue<Message> output) throws InterruptedException {
        while (true) {
            Message message = input.take(); // Waits when channel is empty.
            if (message == End.INSTANCE) {
                output.offer(End.INSTANCE);
                return;
            }
            Data data = (Data) message;
            output.offer(new Data(data.value() * 2));
        }
    }

    static void sink(BlockingQueue<Message> input)
            throws InterruptedException {
        while (true) {
            Message message = input.take();
            if (message == End.INSTANCE) {
                return;
            }
            Data data = (Data) message;
            System.out.println(data.value());
        }
    }

    public static void main(String[] args) throws Exception {
        BlockingQueue<Message> input = new LinkedBlockingQueue<>();
        BlockingQueue<Message> output = new LinkedBlockingQueue<>();
        ExecutorService pool = Executors.newFixedThreadPool(3);

        try {
            Future<?> sinkTask = pool.submit(() -> {
                sink(output);
                return null;
            });
            Future<?> transformTask = pool.submit(() -> {
                transform(input, output);
                return null;
            });
            Future<?> sourceTask = pool.submit(() -> {
                source(input);
                return null;
            });

            sourceTask.get();
            transformTask.get();
            sinkTask.get();
        } finally {
            pool.shutdownNow();
        }
    }
}
```

Save as `KpnDeterminismDemo.java`, compile, and run on JDK 17+:

```text
javac KpnDeterminismDemo.java
java KpnDeterminismDemo
```

Output:

```text
2
4
6
```

### What Makes This Example Produce a Deterministic Result?

- Source always emits `1, 2, 3` in a fixed order.
- Transform always takes the first FIFO token, doubles it, and emits one corresponding token.
- Sink always takes tokens in FIFO order and prints values.
- Processes do not probe queues to choose branches, nor use clocks or randomness to alter computations.
- The scheduler may run source first, transform first, or interleave them; token sequences on the channels preserve their order.

The `End` token is a convention of this example to represent a finite source; it is a control message placed on the same channel. The basic KPN model is typically described over token streams; how termination is represented specifically depends on the application/runtime.

**Limitations:** `LinkedBlockingQueue` here only simulates FIFO and blocking reads / non-waiting writes while capacity remains available. It is not a formal KPN implementation: memory is finite, the JVM scheduler does not guarantee absolute fairness, and the program lacks distributed protocols or checkpointing. You should not swap the constructor to a bounded queue and assume all progress guarantees still hold.

## 9. Determinism in Networks with Multiple Processes

Suppose a source emits numbers, two branches process them differently, and a process merges the results:

```mermaid
flowchart TD
    S["Source"] --> A["Process A: x * 2"]
    S --> B["Process B: x + 10"]
    A --> J["Process Join"]
    B --> J
    J --> O["Output"]
```

This diagram is conceptual; in classical KPN, if the source needs to send a copy to both branches, it must perform two write operations on two channels. The join process must define how it reads both inputs. For example, join always reads one token from A then one token from B and emits the pair:

```text
while true:
    a = read(channelA)
    b = read(channelB)
    write(output, (a, b))
```

If A and B both process each input deterministically and preserve one corresponding token per item, positional pairing produces a deterministic result. If one branch can drop tokens, join may wait indefinitely or pair mismatched business items. In that case, a different rule is needed, such as attaching an ID to tokens and joining by ID.

Network determinism rests on **the entire process/channel contract**, not merely on whether individual functions appear pure.

## 10. Common Design Mistakes

| Mistake | Why Is It Problematic? | How to Fix |
| --- | --- | --- |
| Using `select` to read whichever channel is ready first | Results can depend on interleaving | Specify a fixed read order or merge deterministically by key/time |
| Calling `isEmpty()` before deciding | Queue state changes over time | Use blocking reads per contract or pass state explicitly as input |
| Using random/clock inside a process | Same inputs can produce different outputs | Pass seed/timestamp as fixed inputs if reproducibility is needed |
| Using unsynchronized shared mutable state | Race conditions alter results | State ownership, synchronization, or channelizing updates |
| Replacing unbounded channels with bounded queues without analysis | Writes can block, causing deadlock | Check capacities, cycles, and backpressure policies |
| Allowing multiple writers to write to one channel | Cross-source order is not inherently deterministic | Add a merge process with an explicit contract |
| Assuming deterministic means deadlock-free | Determinism does not guarantee progress | Analyze initial tokens, read/write conditions, and fairness |
| Relying on thread ordering to correlate events | Thread scheduling is not a business key | Attach keys/sequences and join semantically |

## 11. Testing Determinism

A practical check is to run the same inputs multiple times under different scheduling configurations, then compare **output sequences per channel**. Do not compare emission timestamps or interleaved logs across multiple processes as if they were data results.

Testing checklist:

1. Fix input streams, seeds, and external responses if any.
2. Run with varying concurrency levels.
3. Inject varying delays in individual processes to alter interleaving.
4. Compare token values and order on each output channel.
5. Verify processes do not choose branches by availability or timeout.
6. Test for deadlocks with empty channels, dependency cycles, and initial tokens.
7. If using bounded buffers, test multiple capacities and measure read/write wait times.
8. Test retries or restarts to verify state and side effects.

You can add property-based tests: generate multiple finite input streams, execute the network under multiple simulated schedules, and assert that output streams match. This is a good way to test **schedule independence**, though you still need contract and failure-state analysis; a finite number of runs cannot prove every network correct.

### Distinguishing Logs from Output Data

If process A logs "started" before B on the first run, yet B logs before A on a later run, that is not evidence that dataflow outputs lack determinism. Logs reflect execution schedules; determinism concerns token streams along channels and defined semantics.

## 12. Applied Exercises

### Exercise 1 — Reading Two Channels

A process reads in the order `A` then `B`. A already has 10 tokens; B has none yet. Is the process allowed to read more from A because A has data ready?

**Hint:** Not in standard KPN. The process waits at the read of B; it does not use availability to change order. This can cause waiting, but it preserves a deterministic rule.

### Exercise 2 — Different Schedules

Source emits `1, 2, 3`; transform doubles them. Compare a schedule where source finishes first against an interleaved source/transform schedule. Does the output stream change?

**Hint:** No, given FIFO channels, standard read/write operations, and a deterministic transform. Both yield `2, 4, 6`; only output timing differs.

### Exercise 3 — Bounded Buffers

Two processes in a loop both write to bounded channels before reading the other channel. Both channels are full. What problem occurs?

**Hint:** Both processes can block while writing and fail to reach their reads to free space. This is a deadlock caused by bounded buffers, not non-deterministic computation results.

### Exercise 4 — Non-Deterministic Source

A process picks a branch using `currentTimeMillis() % 2`. Given the same input token stream, two runs produce different outputs. Does it still satisfy the deterministic-process assumption?

**Hint:** No, unless the clock is treated as an explicit fixed input. Pass timestamps/seeds as inputs or remove time dependence from logic.

### Exercise 5 — Fairness

A process is always runnable, yet the scheduler never gives it CPU time. Does this break network determinism?

**Hint:** It does not alter the definition of the output stream, but it breaks liveness. The network may fail to produce tokens that would have been emitted had the process run.

## 13. Summary

KPN achieves determinism through a strict contract: **deterministic processes**, **FIFO channels**, **blocking reads when no token is present**, **non-blocking writes**, and **unbounded buffers in the theoretical model**. Processes must not choose inputs based on readiness timing or rely on the scheduler to decide results.

When the assumptions hold, identical input streams produce identical output streams on each channel, even when process execution schedules differ. The scheduler can change when and how fast tokens are emitted; fairness governs progress; dependency structure and initial tokens affect deadlock; sources and stopping conditions govern termination.

In real-world implementations, bounded buffers, backpressure, shared state, retries, and network failures can change operational behavior. Therefore, clearly distinguish **determinism**, **liveness**, **termination**, and **performance**, and check every KPN assumption before applying theoretical guarantees to a production system.
