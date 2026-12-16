# Blocking Read and Non-Blocking Write in the Theoretical Model

**Kahn Process Networks (KPN)** is a dataflow computation model in which deterministic processes exchange data through FIFO channels. Two key communication rules define the model's semantics: **blocking read** when a channel has no tokens yet and **non-blocking write** because theoretical channels have unbounded capacity.

These two rules determine how a process waits for data, how data is queued, and why the result of a KPN network is deterministic even though processes can be interleaved in many ways. They also explain why a theoretical KPN model cannot be equated directly with a system using finite queues: finite queues can force write operations to wait, introduce extra operational dependencies, and alter the network's ability to make progress.

This lesson belongs to the **Kahn Process Networks** chapter of the `DATAFLOW_PROGRAMMING` module. We will cover FIFO channels, `read`/`write` rules, waiting and resuming processes, determinism, cycles/deadlock, limitations when implementing with finite buffers, and an illustrative Java example.

## Learning Objectives

After this lesson, you will be able to:

1. Explain why `read()` waits when a channel is empty and `write(token)` does not wait for the consumer in the theoretical KPN model.
2. Trace the state of a FIFO queue after each read/write operation.
3. Distinguish a process waiting for data from a terminated process or a deadlocked network.
4. Explain the intuition behind KPN determinism when execution schedules vary while processes remain deterministic.
5. Identify differences between the model's unbounded channels and finite queues in real systems.
6. Evaluate implications for memory, backpressure, data ordering, and error handling.

## 1. KPN Consists of Processes and FIFO Channels

A KPN network consists of **processes** that perform computations and **directed channels** connecting the output of one process to the input of another. Processes can execute concurrently in the model, communicating by reading and writing tokens on channels.

```mermaid
flowchart LR
    S["Process S: produce data"] -->|"FIFO channel a"| T["Process T: transform"]
    T -->|"FIFO channel b"| U["Process U: consume"]
```

In the classical KPN model, a channel is a unidirectional FIFO stream: tokens are read in the exact order they were written. We usually assume each channel has one writer and one reader to describe a clear producer-consumer relationship. If a value needs to reach multiple destinations, duplication can be modeled using a distributor process and separate channels.

### A Channel Is a Sequence of Tokens

A channel can be visualized as a queue:

```text
writer  --write(4)-->  [4]
writer  --write(7)-->  [4, 7]
reader  --read()---->  receives 4, remaining [7]
reader  --read()---->  receives 7, remaining []
```

FIFO means tokens are retrieved in the order they were written to the channel. A process cannot arbitrarily read the second token before the first token on the same channel. In the abstract model, a channel can accumulate arbitrarily many tokens because no finite capacity limit is imposed.

## 2. Blocking Read: `read()` Waits for a Token to Appear

The KPN read rule is straightforward:

- If the channel has at least one token, `read()` removes the first token and returns it to the process.
- If the channel is empty, the process **blocks at the read operation** until a token is written.
- A successful read consumes the exact token retrieved from the head of the channel.

For example, suppose process `Transform` needs to read a number from channel `input`:

```text
input = []
Transform calls read(input)
    => input is empty, Transform waits

Producer calls write(input, 6)
    => input = [6], Transform can continue

Transform receives 6, input = []
    => Transform executes the next computation
```

The key point is that the process does not receive a dummy value like `0` just because the channel is empty. It **cannot complete that read** until an actual token appears. This avoids having to continuously check the queue in a polling loop.

### Blocking Read Does Not Stop the Entire Network

When `Transform` waits on `input`, other processes can still run. `Producer` can continue generating tokens and writing to other channels; `Sink` can continue consuming data that is already available. Only the process executing a read on an empty channel is blocked under the communication semantics.

```mermaid
flowchart TD
    P["Producer: write(6)"] -->|"token 6"| Q["Channel input"]
    Q --> T["Transform: read(input)"]
    T -->|"when token is available"| R["Continue computing"]
    Q -.->|"when empty"| W["Transform waits at read"]
```

In a real implementation, the thread executing the process can be parked or the scheduler can switch to other work. The model only specifies that **the process cannot proceed yet**; it does not require the operating system to keep a thread burning CPU while waiting.

### No `poll()` or Non-Blocking Try-Read in Basic KPN

Basic KPN does not rely on an operation that "checks whether a token is available before deciding to read" like a non-blocking `poll()`. A process specifies an explicit read sequence; if it calls `read()` on an empty channel, it waits. Choosing arbitrarily whichever channel currently has data (*select whichever channel is ready*) is not part of this basic communication model and can introduce schedule/arrival-dependent non-determinism into the program.

For a process with multiple inputs, the read order is dictated by the process's logic. For example:

```text
x = read(channelA)   // if A is empty, the process waits here
y = read(channelB)   // only reads B after receiving x
write(output, x + y)
```

Even if `channelB` already has tokens while `channelA` is empty, the process still waits at `read(channelA)`. This may reduce utilization of data ready on another port, but it keeps the processing sequence deterministic according to the program.

## 3. Non-Blocking Write: `write(token)` Appends to the Channel

In theoretical KPN, channels have **unbounded capacity**. Therefore, a write operation:

- Appends the new token to the tail of the FIFO channel.
- Does not need to wait for the reader to consume older tokens.
- Never blocks on a "buffer full" condition, because the model has no finite capacity limit.

For example:

```text
Initially:            output = []
Producer write(10):   output = [10]       // write completes
Producer write(20):   output = [10, 20]   // write completes
Producer write(30):   output = [10, 20, 30]
Consumer read():      receives 10, remaining [20, 30]
```

The producer can write `20` and `30` even if the consumer has not read `10` yet. This is what **non-blocking write** means in KPN.

### Non-Blocking Does Not Mean Zero Cost

`write()` still has to perform the work of writing the token into the channel. An implementation may need memory synchronization, queue pointer updates, object allocation, or waking up a waiting process. These steps have overhead. "Non-blocking" here only means **not having to wait for the consumer to read or wait for space in a finite buffer**.

It is also not a promise that a write statement in every language runs in zero time, cannot throw an out-of-memory allocation error, or can never be delayed by the operating system. It is an abstract semantics regarding data dependencies and channel capacity.

## 4. How Do Blocking Read and Non-Blocking Write Work Together?

These two rules establish a simple producer-consumer rhythm:

| Channel State | `read()` | `write(token)` |
| --- | --- | --- |
| Channel empty | Blocks until a token arrives | Writes token to channel and completes |
| Channel has tokens | Removes first token and continues | Appends token to tail of channel |
| Slow reader | Tokens continue accumulating | Does not wait for reader in the theoretical model |
| Writer has not produced data | Reader continues waiting | No write has occurred yet |

Consider the chain `Producer → Transform → Sink`:

```mermaid
sequenceDiagram
    participant P as Producer
    participant A as Channel A
    participant T as Transform
    participant B as Channel B
    participant S as Sink
    T->>A: read()
    Note over T,A: A is empty, T blocks
    P->>A: write(3)
    A-->>T: read returns 3
    T->>B: write(9)
    Note over T,B: Write does not wait for Sink to read
    T->>A: read()
    Note over T,A: T waits for next token if A is empty
    S->>B: read()
    B-->>S: receives 9
```

Here `Transform` can write `9` to `B` before `Sink` reads it. `Transform` can then go back to waiting for new data on `A`, while `Sink` independently retrieves `9` from `B`.

## 5. Why Is KPN Deterministic?

A defining property of KPN is that with **deterministic processes** and the same input sequences, the output sequences of the network are uniquely determined, independent of how the scheduler interleaves execution time across processes.

Intuition:

1. Each process executes a deterministic program: given the same tokens read, it performs the same read/write actions and produces the same output tokens.
2. FIFO channels preserve token order.
3. Blocking reads only make a process wait when a token is unavailable; they never choose a different value or skip a token.
4. Non-blocking writes append tokens to the end of the sequence; they do not depend on how far the reader has progressed.

The scheduler may run `Producer` first, `Transform` first, or `Sink` first. That changes **when** tokens appear, but it does not change the order of tokens each process reads on a channel or its deterministic computation.

### Example of Two Execution Schedules

Suppose `Producer` writes `[2, 4]`, `Transform` squares each number, and `Sink` reads the results:

```text
Schedule A:
  Producer: write(2), write(4)
  Transform: read(2), write(4), read(4), write(16)
  Sink:     read(4), read(16)

Schedule B:
  Transform: read() -> waits
  Sink:      read() -> waits
  Producer:  write(2), write(4)
  Transform: read(2), write(4), read(4), write(16)
  Sink:      read(4), read(16)
```

Both schedules have different timing orders yet produce the exact same output sequence `[4, 16]`. One schedule may cause a process to wait longer; if a schedule is unfair or a process never gets to run, another process may fail to progress even though the network's semantics remain deterministic.

### Formal Perspective

At a theoretical level, each process can be viewed as a deterministic function mapping input sequences to output sequences. FIFO channels connect those functions into a system of equations over sequences. Under appropriate KPN conditions, monotonicity and continuity over **finite prefixes** allow determining the **least fixed point** solution of the network.

You do not need fixed-point calculus to program a simple pipeline, but this idea explains why KPN can have **deterministic data semantics** even when the actual execution schedule is non-deterministic. Effects outside the model—such as reading clocks, random numbers, querying mutable state, or selecting channels based on readiness timing—can violate the deterministic-process assumption.

## 6. Legitimate Waiting vs. Deadlock

A `read()` waiting on an empty channel **is not yet a deadlock**. The producer may be running and will write a token shortly. Deadlock arises when processes cannot make any further progress due to circular dependencies or because no source can supply the needed tokens.

### Cycle Without Initial Tokens

```mermaid
flowchart LR
    A["Process A: read(B→A), write(A→B)"] -->|"channel A→B: empty"| B["Process B: read(A→B), write(B→A)"]
    B -->|"channel B→A: empty"| A
```

If `A` begins with `read(B→A)` and `B` begins with `read(A→B)`, both are blocked. Neither process reaches its `write()` statement to produce a token that unblocks the other. This is a deadlock in the described scenario.

If one edge is initialized with an initial token, the cycle can progress:

```text
Initially: B→A = [seed], A→B = []

A: read(B→A) receives seed; write(A→B, next)
B: read(A→B) receives next; write(B→A, updated)
A: read(B→A) receives updated; ...
```

An *initial token* can help kickstart a feedback loop, though it does not automatically guarantee that every cyclic network progresses forever. Conditional logic, stopped sources, errors, and read ordering can still leave processes waiting.

### Distinguishing Three States

| State | Symptom | How to Evaluate |
| --- | --- | --- |
| **Waiting for data** | A process reads an empty channel, while upstream can still write | Waiting is normal KPN behavior. |
| **Deadlock** | No process can execute its next step; involved processes are all waiting and no source can produce the needed tokens | Analyze the dependency graph and initial tokens. |
| **Starvation** | A process is runnable but repeatedly denied CPU/resources by the scheduler | Examine scheduler fairness and priorities. |

Observing all threads waiting in a point-in-time snapshot is not enough to conclude deadlock. You need to know whether producers are still active, whether external sources can emit data, whether timeouts or stop conditions exist, and what tokens channels currently hold.

## 7. Why Does the Unbounded-Channel Assumption Matter?

Unbounded channels ensure `write()` never waits for the reader to free up space. As a result, a writer's rate of progress is not directly constrained by the downstream reading speed. This is an important part of KPN's determinism argument.

However, this assumption has an obvious operational consequence: if a producer continuously writes faster than a consumer reads, the number of pending tokens can grow without bound.

Suppose:

\[
\lambda_{producer}=200\ \text{tokens/s},\qquad
\mu_{consumer}=150\ \text{tokens/s}
\]

If both rates remain steady with no throttling, the backlog grows by nearly:

\[
\Delta q=(200-150)\times 60=3000\ \text{tokens after 60 seconds}
\]

In the theoretical model, the channel can hold that many tokens. On a real computer, RAM and resources are finite; the system can run out of memory before completing.

### Theoretical KPN vs. Finite Queues

| Property | Theoretical KPN | Common Finite Channel/Queue |
| --- | --- | --- |
| Capacity | Unbounded | Has capacity `K` |
| Read when empty | Blocks | Typically blocks, returns empty, or times out depending on API |
| Write when full | No full state exists | May block, reject, drop, or time out |
| Writer faster than reader | Tokens accumulate without blocking on capacity | Backpressure or backlog capped per policy |
| Liveness semantics | No deadlock solely from buffer full | Deadlock can occur due to circular waits on capacity |

**You cannot replace a KPN channel with a bounded queue and claim all properties remain intact.** If `write()` blocks when a queue is full, a process might fail to reach a read statement needed to drain another queue. Buffer sizing and read/write operation order then become part of the progress conditions.

### Bounded Buffers Can Create New Deadlocks

Suppose two processes `A` and `B` each write a token to the other's channel before reading. If both finite queues are already full, both `write()` calls can block; neither process reaches its read statement to free space. In theoretical KPN, writes never block on capacity, so this queue-full deadlock does not occur.

This does not mean bounded channels are always wrong. It simply means that when moving to finite queues, you must **re-analyze operation ordering, capacity, scheduling, and backpressure** rather than relying verbatim on KPN arguments.

## 8. Non-Blocking Write Does Not Automatically Create Backpressure

In theoretical KPN, a writer does not know how slow the consumer is merely from its write operation; the writer keeps appending tokens to the channel. Thus **basic KPN has no backpressure from channel capacity**. If rate control is needed, the model must be extended with control signals, semaphores/credits, acknowledgment channels, emission limits, or another protocol.

For example, a credit-based protocol may require the consumer to grant a number of credits upfront; the producer only emits while credits remain. But then the producer has gained an extra input/control condition governing when it can write. That is a **protocol extension**, not the pure non-blocking write rule of basic KPN.

| Mechanism | Why Might the Writer Wait? | Relation to Basic KPN |
| --- | --- | --- |
| Unbounded KPN channel | Does not wait for reader/capacity | Original rule: write never blocks because channels never fill up. |
| Bounded blocking queue | Queue is full | Differs from the theoretical KPN model. |
| Credit-based flow control | Out of credits from consumer | Extended protocol with control signals. |
| Reactive Streams `request(n)` | No demand yet for next item | Demand-regulated streaming model, not identical to basic KPN. |

## 9. Java Example: FIFO Channel with Blocking Read and Consumer-Independent Write

The following Java 17 example simulates a channel without a finite capacity cap using `ArrayDeque`. `read()` waits when the queue is empty; `write()` appends the token to the tail of the queue and wakes up the reader. The code uses `synchronized` to protect shared state.

```java
import java.util.ArrayDeque;
import java.util.List;
import java.util.Objects;
import java.util.Queue;

record Signal<T>(T value, boolean end) {
    static <T> Signal<T> data(T value) {
        return new Signal<>(Objects.requireNonNull(value), false);
    }

    static <T> Signal<T> endOfStream() {
        return new Signal<>(null, true);
    }
}

final class KpnChannel<T> {
    private final Queue<T> tokens = new ArrayDeque<>();

    // Does not wait for reader to consume token and checks no finite capacity.
    public synchronized void write(T token) {
        tokens.add(Objects.requireNonNull(token));
        notifyAll();
    }

    // Proceeds only when a token is present; remove() preserves FIFO order.
    public synchronized T read() throws InterruptedException {
        while (tokens.isEmpty()) {
            wait();
        }
        return tokens.remove();
    }
}

public class KpnReadWriteDemo {
    public static void main(String[] args) throws InterruptedException {
        KpnChannel<Signal<Integer>> input = new KpnChannel<>();
        KpnChannel<Signal<Integer>> output = new KpnChannel<>();

        Thread transform = new Thread(() -> {
            try {
                while (true) {
                    Signal<Integer> signal = input.read();
                    if (signal.end()) {
                        output.write(Signal.endOfStream());
                        return;
                    }
                    output.write(Signal.data(signal.value() * signal.value()));
                }
            } catch (InterruptedException ex) {
                Thread.currentThread().interrupt();
            }
        }, "transform");

        Thread sink = new Thread(() -> {
            try {
                while (true) {
                    Signal<Integer> signal = output.read();
                    if (signal.end()) return;
                    System.out.println(signal.value());
                }
            } catch (InterruptedException ex) {
                Thread.currentThread().interrupt();
            }
        }, "sink");

        transform.start();
        sink.start();

        // Main thread acts as the producer.
        for (int value : List.of(2, 5, 7)) {
            input.write(Signal.data(value));
        }
        input.write(Signal.endOfStream());

        transform.join();
        sink.join();
    }
}
```

Output:

```text
4
25
49
```

In this example:

- `input` and `output` are FIFO channels; each `Signal.data(...)` is a data token.
- `read()` uses a `while` loop because a thread can wake up while the queue is still empty; it only removes a token after the condition holds.
- `write()` appends the token to the queue and calls `notifyAll()`. It does not wait for `sink` to read the previous token.
- `Signal.endOfStream()` is an **application-defined termination convention**. A KPN channel does not automatically turn an empty state into EOS; if the reader calls `read()` again after the last token, it will wait.
- `synchronized` may cause a thread to wait briefly to acquire the monitor. This does not contradict KPN semantics: `write()` does not wait for capacity or downstream consumption.

This is an **educational simulation**, not a full-featured KPN library. `ArrayDeque` grows with the number of tokens and remains bounded by machine memory; the code lacks a cancellation protocol, process failure monitoring, resource limits, or backpressure. If you add capacity and make `write()` wait when full, you must re-analyze the network under bounded-channel semantics.

## 10. Comparison with Familiar Mechanisms

| Mechanism | Read | Write/Send | Key Difference |
| --- | --- | --- | --- |
| **Theoretical KPN** | Blocks when no token | Non-blocking due to unbounded capacity | FIFO model and deterministic processes; no finite capacity. |
| **Java bounded `BlockingQueue`** | `take()` blocks when empty | `put()` blocks when full | Both directions can wait; capacity is part of the behavior. |
| **Java `LinkedBlockingQueue` without capacity arg** | `take()` blocks when empty | `put()` can still block when reaching the queue's practical capacity | Default capacity is very large yet still finite, not a mathematical unbounded channel. |
| **CSP rendezvous channel** | Receiver waits for sender | Sender typically waits for receiver to meet at exchange point | Synchronous communication at a rendezvous point, unlike KPN's non-blocking write. |
| **Reactive Streams** | Subscriber receives based on signals and emission schedule | Publisher obeys `request(n)` | Demand/backpressure is part of the streaming protocol. |

Do not pick an API just because its name contains "blocking" or "async." Ask specifically: **does read wait when empty, does write wait when full, what is the queue capacity, and what signals end-of-stream?**

## 11. Limitations and Assumptions to Remember

Basic KPN relies on several assumptions that directly affect its conclusions:

- **Deterministic processes:** behavior depends on tokens read, not on random timing or execution schedules.
- **FIFO channels:** tokens are read in write order.
- **Blocking read:** cannot retrieve a token when a channel is empty.
- **Non-blocking write:** channels are unbounded, with no full state in the model.
- **No input selection by readiness timing:** read order belongs to process logic; do not use an arbitrary `select` that breaks the assumption.
- **Abstract resources:** the model does not inherently capture finite RAM, network failures, full disks, or scheduler timing.

When implementing on real hardware, real-world constraints must be brought back into the design: queue capacity, memory budget, process supervision, timeouts, serialization errors, retries, EOS, cancellation, and backpressure. An implementation may preserve **token ordering** like KPN while still changing **progress/liveness** due to finite queues.

## 12. Self-Check Exercises

**Question 1.** Channel `A` is currently empty. A process calls `read(A)`. What happens?

**Answer:** The process blocks at the read operation until a writer writes a token to `A`. It does not receive a default value and does not skip the read.

**Question 2.** Channel `B` currently holds `[4, 7]`. A writer calls `write(B, 9)` in theoretical KPN. Must the writer wait for the reader to take `4` first?

**Answer:** **No.** The channel is unbounded, so token `9` is appended to the tail, becoming `[4, 7, 9]`. The reader still retrieves `4`, `7`, `9` in order.

**Question 3.** Process `P` reads `A` then reads `B`. `A` is empty while `B` has tokens. Can `P` read `B` first?

**Answer:** **Not under the stated program order.** `P` waits at `read(A)` and has not reached the `read(B)` statement. Basic KPN does not automatically pick whichever port has data ready.

**Question 4.** Two processes `A` and `B` both start by reading from the channel written by the other; both channels are initially empty and there are no other producers. What can happen?

**Answer:** Both block simultaneously, and neither process reaches its write statement to produce an opening token. This is a deadlock in the described network. An initial token or a change in communication order may be required.

**Question 5.** A producer writes 200 tokens/second and a consumer reads 150 tokens/second. In one minute, approximately how much does the number of pending tokens grow if rates are steady?

**Answer:** `(200 - 150) × 60 = 3000` tokens. Theoretical KPN allows the channel to grow like this; real systems need memory limits or throttling mechanisms.

**Question 6.** Can you replace unbounded KPN channels with finite queues and assume all deadlock/liveness arguments stay unchanged?

**Answer:** **No.** Writes can block when queues are full, introducing capacity dependencies and new wait cycles. You must re-analyze schedules, read/write ordering, and backpressure.

## Key Takeaways

- **Blocking read:** `read()` only returns a token when the channel has data; if empty, the process waits.
- **Non-blocking write:** `write(token)` appends a token to the tail of the channel and does not wait for the reader or capacity in the theoretical model.
- **FIFO:** the reader retrieves tokens in the exact order the writer wrote them.
- **Determinism:** with deterministic processes and FIFO channels, interleaving schedules may change execution timing without changing the network's output sequences under KPN assumptions.
- **Waiting does not mean deadlock:** deadlock requires analyzing whether any process/source can still produce the needed tokens.
- **Unbounded channels do not mean infinite real-world memory:** a producer faster than a consumer can cause backlogs to grow without bound.
- **Finite queues alter operational semantics:** writes can block, introducing backpressure or deadlocks from full buffers.

When reading a KPN network, trace two operations at each process: **which token it is waiting to read, and whether it can write the next token without waiting for anyone to consume it**. Those two questions are usually enough to trace execution progress, spot waiting points, and understand the limits when translating the theoretical model to a real system.
