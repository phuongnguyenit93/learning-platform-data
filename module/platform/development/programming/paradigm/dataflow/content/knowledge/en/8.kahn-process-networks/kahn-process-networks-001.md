# Sequential Processes and FIFO Channels in the KPN Model

**Kahn Process Networks (KPN)** is a dataflow computation model in which a system is composed of multiple sequential processes communicating via FIFO channels. Each process reads data from its inputs, performs a computation, and writes results to its outputs. A read operation waits when the channel has no items yet; in the ideal model, a write operation places an item into the channel without waiting for the receiving process to consume it.

This model separates **each process's processing logic** from **the network-wide execution schedule**. Processes can run concurrently and at different speeds, yet if they are deterministic functions and obey KPN rules, the scheduling order does not change the sequence of results observed on the output channels.

This lesson belongs to the **Kahn Process Networks** chapter of the **DATAFLOW_PROGRAMMING** module, focusing on sequential processes, FIFO channels, read/write operations, determinism, deadlock, and how to simulate the model in Java.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Describe KPN in terms of sequential processes and unidirectional FIFO channels.
2. Explain the difference between **blocking read** and **non-blocking write** in the unbounded-channel model.
3. Read a KPN graph and identify producers, consumers, data streams, and boundaries between processes.
4. Explain why KPN can yield deterministic results even when processes run asynchronously.
5. Analyze deadlocks in cycles, the role of initial tokens/data, and the limitations of finite buffers.
6. Distinguish ideal KPN from implementations using queues/threads in real-world systems.
7. Identify trade-offs among sequential process simplicity, memory, backpressure, and scalability.

## 2. Basic Structure of KPN

### 2.1. Processes and Channels

A KPN network consists of two main components:

- **Process:** a sequential unit of computation. It reads one or more input streams, executes logic, and writes values to one or more output streams.
- **Channel:** a unidirectional data stream connecting the output of a sending process to the input of a receiving process. A channel stores items in FIFO order.

A process is a logical component in the model; in an implementation, it may be mapped to a thread, actor, task, or loop in a runtime. You should not equate the KPN concept of a process with an operating system process.

~~~mermaid
flowchart LR
    P1["Process A"] -->|"FIFO channel"| P2["Process B"]
    P2 -->|"FIFO channel"| P3["Process C"]
~~~

Each edge represents a directed channel. Data written at the sending end becomes readable data at the receiving end. In classical KPN, a channel typically has **one writer and one reader**; if multiple sources need to be merged, we represent this with a merge process or use a network variant with explicit multi-writer rules.

### 2.2. Processes Execute Sequentially

Inside a process, statements are executed in program order. For example:

~~~text
process Double:
    while true:
        x = read(input)
        y = x * 2
        write(output, y)
~~~

This process executes in sequence:

1. Read an item from **input**.
2. Multiply that item by 2.
3. Write the result to **output**.
4. Loop back to read the next item.

It does not process a second item before completing the statements of the current loop iteration. However, another process in the network can run concurrently while **Double** is waiting for data or computing.

**Sequential execution inside a process does not mean sequential execution across the entire network.** Multiple independent processes can make progress in parallel.

## 3. Read and Write Semantics on FIFO Channels

### 3.1. Blocking Read

The read operation has the following semantics:

- If the channel contains items, remove the first item and return it to the process.
- If the channel is empty, the process blocks until an item is available to read.

For example:

~~~text
x = read(channel)
~~~

If the producer has not written data yet, the consumer cannot invent a value on its own. It waits for data to appear. When an item arrives, the read operation retrieves the item in FIFO order.

This is a **blocking read**, as opposed to a non-blocking check like **tryRead()** that returns "no data yet." In classical KPN, a process is not allowed to ask a channel "are you currently empty?" and branch based on the answer. Allowing a process to observe emptiness or choose to read from whichever channel happens to be ready can alter the deterministic semantics of the model.

### 3.2. Non-Blocking Write

In ideal KPN, the write operation:

~~~text
write(channel, value)
~~~

appends the value to the tail of the queue and completes without waiting for the consumer to read that value. Channels are assumed to have unbounded capacity, so the writer never blocks because a channel is full.

This **does not mean** the data has been processed immediately by the consumer or persisted durably. It only means the item has been appended to the FIFO stream in the model.

### 3.3. FIFO Preserves Order Per Channel

If process A writes **x1**, **x2**, **x3** sequentially into a channel, process B reading from that channel will receive them in order:

~~~text
write: x1 → x2 → x3
read:  x1 → x2 → x3
~~~

FIFO preserves order **on a single channel**. If a process receives data from two different channels, KPN does not by itself define a global order between items across the two channels. Execution order depends on the schedule, yet results remain deterministic if the process's logic relies only on defined sequential reads and does not test which channel becomes ready first.

| Property | Meaning |
| --- | --- |
| Direction | Channel transmits data from writer to reader |
| FIFO | Preserves write order on the same channel |
| Read | Blocks if the channel does not yet have data |
| Write | Does not block due to capacity in the unbounded-channel model |
| Consumption | Reading removes the item from the queue |
| Observing emptiness | Not a standard read operation in classical KPN |

## 4. Example: Three-Process Pipeline

Consider an integer-doubling pipeline:

- **Source** emits numbers.
- **Double** reads a number and doubles it.
- **Sink** reads the results and displays them.

~~~mermaid
flowchart LR
    S["Source"] -->|"x: FIFO"| D["Double"]
    D -->|"2x: FIFO"| K["Sink"]
~~~

If the source emits **1, 2, 3, 4**, the **Double** process produces **2, 4, 6, 8**. **Sink** receives the result sequence in exact channel order.

~~~text
Source:
    write(input, 1)
    write(input, 2)
    write(input, 3)
    write(input, 4)

Double:
    while true:
        x = read(input)
        write(output, x * 2)

Sink:
    while true:
        y = read(output)
        print(y)
~~~

The three processes can run on three separate threads. **Source** may finish emitting all four numbers before **Sink** finishes displaying them; unconsumed items remain in the channel. **Double** may wait temporarily if **Source** has not emitted the next number yet, or continue writing as its output has unbounded capacity under the ideal model.

### 4.1. Illustrative Progression

| Time | Source | Double | Sink |
| --- | --- | --- | --- |
| t1 | Write 1 | Waiting to read | Waiting to read |
| t2 | Write 2 | Read 1, compute 2 | Waiting to read |
| t3 | Write 3 | Write 2, read 2 | Read 2 |
| t4 | Write 4 | Write 4, read 3 | Read 4 |
| t5 | Done emitting | Write 6, read 4 | Read 6 |
| t6 | — | Write 8 | Read 8 |

This table is only one illustrative execution schedule. Another schedule could let **Source** emit many items upfront, or let **Sink** start early and wait. With the same input sequence and deterministic processes, the output sequence on the **Double → Sink** channel is still **2, 4, 6, 8**.

## 5. Determinism of KPN Networks

### 5.1. Different Schedules, Same Output Sequence

A key characteristic of KPN is **data determinism** (*deterministic dataflow*). If every process is a deterministic computation, FIFO channels obey the rules, and there is no operation observing channel readiness, then the scheduling order of processes does not change the logical output sequence.

For example, both of the following schedules are valid:

~~~text
Schedule A:
Source writes 1
Double reads 1, writes 2
Sink reads 2
Source writes 2
Double reads 2, writes 4
Sink reads 4

Schedule B:
Source writes 1, writes 2
Double reads 1, reads 2, writes 2, writes 4
Sink reads 2, reads 4
~~~

Both produce the result sequence **[2, 4]**.

### 5.2. Why Doesn't the Entire Network Need to Synchronize After Every Item?

Processes do not need to wait for the entire network to finish a step together. FIFO channels hold data, and blocking reads automatically synchronize producer/consumer when data is not yet ready. Each process can make independent progress as long as it has the required inputs.

This is an advantage of the model: each process's logic remains relatively simple, while communication and synchronization are expressed through channels.

### 5.3. Conditions That Break Determinism

Determinism does not hold automatically if a process uses non-deterministic sources or uncontrolled side effects. For example:

- Reading system time or random numbers without making them explicit inputs.
- Choosing to read from "whichever channel has data first" via a select/race mechanism.
- Using shared state variables updated concurrently outside the channel model.
- Multiple writers writing to the same channel without deterministic ordering rules.
- Calling external APIs that return different results depending on time or external state.

When these factors exist, the same logical input sequence can still produce different outputs. To preserve reproducibility, sources of variation must be passed in as input data or governed by explicit ordering/synchronization rules.

## 6. Reading Multiple Channels in One Process

A KPN process can read from multiple channels. What matters is that **the read order is dictated by the program**, not by the process choosing whichever channel happens to be ready.

For example:

~~~text
process Add:
    while true:
        a = read(channelA)
        b = read(channelB)
        write(output, a + b)
~~~

The process always reads a value from A first, then reads a value from B, and then adds them. If B does not have data yet, the process waits at **read(channelB)**, even if A already has many more values queued up.

~~~mermaid
flowchart LR
    A["Channel A"] --> R["Process Add"]
    B["Channel B"] --> R
    R --> O["Output: a + b"]
~~~

With A = **[1, 2, 3]** and B = **[10, 20, 30]**, the program produces **[11, 22, 33]**, provided the two streams follow the same positional pairing convention.

If A emits faster than B, the process may accumulate many items from A in the queue while waiting for B. If pairing by timestamp or key is needed, that data rule must be designed into the processes; FIFO only guarantees ordering per individual channel.

**Classical KPN has no non-blocking read operation to pick whichever channel is currently ready.** This is a crucial difference from actor/channel models that provide **select**, **receiveAny**, or rendezvous.

## 7. Cycles, Initial Data, and Deadlock

### 7.1. Feedback Loops Need Data to Start Progressing

KPN allows graphs with cycles. For example, a process increments a value and sends it back to itself:

~~~mermaid
flowchart LR
    P["Process P"] -->|"next value"| Q["FIFO channel"]
    Q -->|"feedback"| P
~~~

If **P** starts with a **read(channel)** operation while the channel has no items yet, it will wait. If no other process writes to the channel, the network cannot make progress.

One way to initialize a feedback loop is to place an **initial token** into the channel, or design a seed process that emits the first value. The initial token gives the loop data to get started.

### 7.2. Deadlock Caused by Processes Waiting to Read from Each Other

Example of two processes:

~~~text
P:
    x = read(channelQP)
    write(channelPQ, x + 1)

Q:
    y = read(channelPQ)
    write(channelQP, y + 1)
~~~

If both channels are initially empty, P waits for Q to write to **channelQP**; Q waits for P to write to **channelPQ**. Neither process reaches its write statement.

~~~mermaid
flowchart LR
    P["P: read QP, then write PQ"] -->|"channelPQ (empty)"| Q["Q: read PQ, then write QP"]
    Q -->|"channelQP (empty)"| P
~~~

This is a deadlock caused by a read dependency cycle. It can be fixed by:

- Supplying an initial token on one channel if appropriate for the algorithm.
- Changing the protocol order so that one process can emit initial data.
- Designing an explicit source/seed process.
- Checking the dependency graph and startup conditions of every feedback loop.

Not every process waiting to read is in a deadlock. A consumer waiting on an external data source may simply be legitimately idle. Deadlock occurs when processes in the network wait on each other or no longer have any way to produce the data needed to continue.

### 7.3. Deadlock and Starvation Are Two Different Problems

- **Deadlock:** a group of processes cannot make progress because their wait conditions depend mutually on one another.
- **Starvation:** a process that is able to continue is starved of resources or not scheduled for long enough even though the network is making progress elsewhere.
- **Waiting for input:** a process legitimately waiting for data from a source that has not emitted yet; not necessarily a deadlock.

A runtime needs observability into wait states, queues, and processes to distinguish among these cases.

## 8. Unbounded Channels and Memory Issues

### 8.1. The Ideal Assumption of KPN

In the classical model, channels have **unbounded** capacity. Writers never block because a queue is full; only readers block when a queue is empty.

This assumption keeps network semantics independent of execution scheduling: a producer can run ahead of a consumer without changing the result simply because of a buffer limit.

### 8.2. Real Implementations Have Finite Memory

If a producer emits faster than a consumer over a sustained period, the queue will grow:

\[
\text{queue growth}
\approx
(\text{producer rate}-\text{consumer rate})\times\text{time}
\]

when the producer rate exceeds the consumer rate and both rates are treated as steady over that interval.

For example, if a producer emits 10,000 items/second and a consumer processes only 2,000 items/second, the queue grows by about 8,000 items per second. If each item averages 1 KB, pending memory can grow by roughly 8 MB/second, excluding object and queue overhead.

### 8.3. Bounded Channels and Semantic Changes

An implementation may cap a queue at 1,000 items. When full, **write** either waits or returns a signal that it cannot write. This creates **backpressure** and bounds memory, but it no longer satisfies ideal KPN's non-blocking write assumption.

In particular, bounded buffers can expose new deadlocks in a cycle where unbounded queues could still progress. Therefore, when translating ideal KPN to a real system, you must re-verify:

- Buffer capacity on each edge.
- Read/write order of processes within cycles.
- Possibility of writers blocking when queues are full.
- Possibility of consumers blocking when queues are empty.
- Overflow, timeout, drop, or retry policies.

Backpressure is necessary to protect resources in real systems, but it must be designed consistently with the structure of feedback loops.

## 9. Simulating KPN in Java 17

Java does not have a dedicated KPN API in the JDK, but sequential processes can be simulated with tasks/threads and channels with FIFO queues. The following example uses **LinkedBlockingQueue** without specifying a capacity—meaning an effectively very large capacity (**Integer.MAX_VALUE**)—to approximate the model's unbounded-channel assumption.

~~~java
import java.util.concurrent.BlockingQueue;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionException;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.LinkedBlockingQueue;

public class KpnPipeline {
    record Item<T>(T value, boolean end) {
        static <T> Item<T> data(T value) {
            return new Item<>(value, false);
        }

        static <T> Item<T> endOfStream() {
            return new Item<>(null, true);
        }
    }

    static void put(
            BlockingQueue<Item<Integer>> channel,
            Item<Integer> item) {
        try {
            channel.put(item);
        } catch (InterruptedException ex) {
            Thread.currentThread().interrupt();
            throw new CompletionException(ex);
        }
    }

    static Item<Integer> take(
            BlockingQueue<Item<Integer>> channel) {
        try {
            return channel.take();
        } catch (InterruptedException ex) {
            Thread.currentThread().interrupt();
            throw new CompletionException(ex);
        }
    }

    public static void main(String[] args) {
        BlockingQueue<Item<Integer>> input = new LinkedBlockingQueue<>();
        BlockingQueue<Item<Integer>> output = new LinkedBlockingQueue<>();

        ExecutorService executor = Executors.newFixedThreadPool(3);

        CompletableFuture<Void> source = CompletableFuture.runAsync(() -> {
            for (int value = 1; value <= 5; value++) {
                put(input, Item.data(value));
            }
            put(input, Item.endOfStream());
        }, executor);

        CompletableFuture<Void> doubleProcess =
            CompletableFuture.runAsync(() -> {
                while (true) {
                    Item<Integer> item = take(input);
                    if (item.end()) {
                        put(output, Item.endOfStream());
                        return;
                    }
                    put(output, Item.data(item.value() * 2));
                }
            }, executor);

        CompletableFuture<Void> sink = CompletableFuture.runAsync(() -> {
            while (true) {
                Item<Integer> item = take(output);
                if (item.end()) {
                    return;
                }
                System.out.println(item.value());
            }
        }, executor);

        try {
            CompletableFuture.allOf(source, doubleProcess, sink).join();
        } catch (CompletionException ex) {
            executor.shutdownNow();
            throw ex;
        } finally {
            executor.shutdownNow();
        }
    }
}
~~~

Output when run successfully:

~~~text
2
4
6
8
10
~~~

### 9.1. Mapping the Code to KPN Components

| Java Component | Role in KPN |
| --- | --- |
| **source** future | Source process emitting data |
| **doubleProcess** future | Sequential process reading, computing, and writing |
| **sink** future | Process consuming results |
| **input** | FIFO channel from source to double |
| **output** | FIFO channel from double to sink |
| **take()** | Blocking read |
| **put()** | Writes to queue; does not wait for consumer to read if queue is not full |

**Item.endOfStream()** is a termination convention added by the example, not a mandatory concept in classical KPN. It lets the consumer know that a finite source has finished emitting. In a continuously running network, a source might never emit an end signal.

**Implementation limitations:** LinkedBlockingQueue still has a very large capacity limit and the JVM has finite memory; when the queue fills up or memory runs out, behavior is no longer equivalent to an ideal unbounded channel. The example also assumes processes encounter no business errors; real systems must propagate errors, cancel tasks, close channels, and handle shutdown to prevent consumers from waiting forever when a producer fails.

## 10. KPN and Other Communication Models

| Model | Read | Write/Send | Coordination Approach |
| --- | --- | --- | --- |
| **Classical KPN** | Blocks when FIFO is empty | Non-blocking under the unbounded FIFO assumption | Data and schedule are independent |
| **CSP/rendezvous** | May wait for sender | Send may wait for receiver to participate together | Synchronous communication via rendezvous |
| **Actor model** | Receives messages via mailbox/runtime | Sending messages is typically asynchronous | Actors have private state and communicate via messages |
| **Bounded channel** | May block when empty | May block when full | Finite buffer creates backpressure |
| **Reactive Streams** | Subscriber receives based on demand | Publisher obeys request/cancel | Backpressure is part of the protocol |

This is a high-level comparison; individual libraries/runtimes may add many other rules. The core distinguishing feature of KPN is **sequential processes + blocking read + unbounded FIFO + model-assumed non-blocking write**.

KPN also differs from an ordinary **CompletableFuture** pipeline: a future typically represents a single completed result, whereas a KPN channel represents a sequence of items read sequentially. KPN can be built on threads/queues or stream libraries, but you must check whether queue, demand, error, and cancellation semantics still fit.

## 11. When Is KPN Suitable?

KPN is useful when a problem can be decomposed into independent processing steps communicating via data streams:

- Signal processing pipelines: reading samples, filtering noise, transforming, and outputting results.
- Image/video processing: decoding frames, transforming frames, encoding output.
- Compilers: tokenization, parsing, type checking, and code generation.
- ETL pipelines: reading data, normalizing, transforming, and writing.
- Event processing systems: receiving, transforming, classifying, and forwarding data.

KPN is especially helpful when you want to keep each process's logic simple and sequential while exploiting concurrency across processes.

KPN may not be the best direct choice when:

- Business logic needs to pick whichever channel happens to be ready (**select/non-blocking read**).
- Load regulation via finite buffers and explicit demand protocols is required.
- Multiple writers need to compete on the same channel without merge rules.
- The system requires transactions, durable storage, retries, and exactly-once semantics for side effects; these mechanisms must be added at the implementation layer.
- Data needs to be joined by key/time rather than positional FIFO order.

## 12. Practice Exercise

**Scenario:** Build a KPN network that reads sensor measurements, converts Celsius to Fahrenheit, and writes the results. Formula:

\[
F=C\times\frac{9}{5}+32
\]

Requirements:

1. Draw the network consisting of **Source**, **Convert**, and **Sink**; name the two FIFO channels.
2. Describe the sequential code of the **Convert** process with read, conversion, and write operations.
3. If the source emits **20, 25, 30**, determine the output sequence.
4. If the source emits 5 times faster than the sink, describe how the queue changes in ideal KPN.
5. If the unbounded queue is replaced by a buffer of capacity 2, what happens when the buffer is full? Why is this a semantic change?
6. Draw a feedback cycle where both processes read before writing. Explain the deadlock and propose an appropriate initial token.
7. If **Convert** could read from two channels, why should it not pick "whichever channel has data first" in classical KPN?

### Reference Hints

- The network has **Source → Convert** and **Convert → Sink**.
- **Convert** runs sequentially: read input, compute **y = x × 9 / 5 + 32**, write output.
- The corresponding outputs are **68°F, 77°F, 86°F**.
- With ideal unbounded channels, the queue grows when the producer is faster than the consumer; on real machines, memory is finite, making this an operational risk.
- With a buffer of capacity 2, the writer blocks when full; this creates backpressure but can cause a cycle to deadlock.
- If both processes wait to read from an empty channel before writing, neither creates the first token. One channel must be seeded or the protocol changed.
- Picking whichever channel is ready makes logic depend on arrival schedules and can break determinism; KPN specifies an explicit read order in the program.

## 13. Key Takeaways

- **KPN** consists of sequential processes connected by directed FIFO channels.
- **Blocking read** waits when a channel is empty; **non-blocking write** does not wait for the consumer in the unbounded-channel model.
- FIFO preserves order per channel; it does not automatically create a global order across multiple channels.
- Processes can execute asynchronously; the network remains deterministic if processes are deterministic and obey communication rules.
- Cycles require initial data and a progression protocol; processes waiting on each other can deadlock.
- Unbounded channels are an ideal assumption; finite queues introduce backpressure and can alter liveness/progress.
- Real-world implementations must manage memory, errors, cancellation, stream termination, retries, and side effects.

When designing a KPN network, clearly specify **what each process reads, writes, and in what order; who writes to/reads from each channel; and how cycles start, progress, and terminate**. That is the foundation for evaluating determinism, deadlock, and feasibility on a real runtime.
