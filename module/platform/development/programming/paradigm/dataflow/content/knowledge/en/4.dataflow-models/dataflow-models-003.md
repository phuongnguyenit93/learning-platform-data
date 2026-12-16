# Kahn Process Networks (KPN)

**Kahn Process Networks (KPN)** is a dataflow programming model in which a program is organized into **sequential processes** communicating through **directed FIFO channels**. Each process can run independently and pass data sequences to other processes; execution is driven by the data a process needs to read, rather than a global statement order.

A hallmark of KPN is the **determinism of output streams**: given the same input streams, a network of deterministic processes produces the exact same output streams in both **value and order**, regardless of how the scheduler interleaves the processes, provided the model's rules are upheld. This is especially useful when designing pipelines and concurrent processing: we can change scheduling without redefining business outcomes.

This lesson is in the **Dataflow Models** chapter of the `DATAFLOW_PROGRAMMING` module. KPN is an important theoretical foundation when studying dependency graphs, pipelines, stream joining, scheduling, distributed processing, and comparing implementations with `CompletableFuture` or Reactive Streams.

## 1. Basic structure of a KPN

A KPN is typically described by a directed graph `G = (P, C)`, where:

- **`P`** is the set of *processes*: sequential programs that receive inputs, perform computations, and write outputs.
- **`C`** is the set of *channels*: each channel transmits an **ordered stream of tokens** from strictly one producer to strictly one consumer in the classical KPN model.
- **Token** is a value on a channel, such as an integer, record, message, or data structure.
- **Scheduler** decides when and where processes execute, but may not alter their read/write rules.

Example network processing a sequence of numbers:

```mermaid
flowchart LR
    S["Source<br/>1, 2, 3, …"] --> F["Fork"]
    F --> D["Double<br/>x × 2"]
    F --> Q["Square<br/>x × x"]
    D --> Z["Zip + Sum"]
    Q --> Z
    Z --> O["Sink<br/>3, 8, 15, …"]
```

**How to read the graph:**

1. `Source` emits integers in order.
2. `Fork` reads each number and **writes copies** to two independent channels. Because a classical channel has only one consumer, both branches receiving every number requires a replicating process.
3. `Double` and `Square` process the two streams without waiting for each other on individual computations.
4. `Zip + Sum` reads one token from the `Double` branch and one token from the `Square` branch to produce `2x + x²`.
5. `Sink` observes results in the order `3, 8, 15, 24, 35, …`.

If `Square` is slower than `Double`, tokens in the channel from `Double` to `Zip + Sum` can accumulate, yet **the first token always precedes the second token within the same channel**.

## 2. Three rules forming KPN semantics

### 2.1. Each process is a deterministic sequential program

Inside a process, `if`, `while`, computations, and local state may be used. Given the same sequences of data read from its inputs, the process must produce the same sequences of data written to its outputs. A process must not silently rely on randomness or scheduler timing to change emission order.

Processes can run concurrently, but do not share arbitrary mutable state outside the modeled channels. If state is needed, each process can hold **private state**, transform it according to received tokens, and send results over channels.

### 2.2. Reading an empty channel blocks

The `read(channel)` operation takes the token at the **head of the queue**. If the channel is empty, the process waits until a token arrives; it does not skip the read to run a subsequent dependent step.

```text
process Sum(a, b, out):
    loop:
        x = read(a)         # If a is empty: wait
        y = read(b)         # If b is empty: wait
        write(out, x + y)
```

In this example, the process **explicitly reads `a` before `b`** in the order written in the program. It does not choose "whichever channel arrives first, take that channel". Selecting based on readiness can make outcomes depend on timing and requires semantics different from classical deterministic KPN.

### 2.3. Writing to a channel is non-blocking in the ideal model

Each channel is a FIFO capable of holding an **unbounded number of tokens under theoretical assumptions**. Hence `write(channel, token)` does not have to wait for the consumer to read tokens. The process can continue computing immediately after writing.

```text
process Double(input, output):
    loop:
        x = read(input)      # May block
        write(output, 2*x)   # Ideal: non-blocking
```

One must distinguish **theoretical rules** from **implementation reality**: physical memory is always finite. A Java queue without an explicit capacity is still not an infinite FIFO in the strict mathematical sense. Once bounded buffers are introduced, part of the operational semantics changes and blocking on write can occur.

| Operation | Ideal KPN | Meaning |
|---|---|---|
| `read(c)` when token exists | Takes the oldest token in `c` | Preserves strict FIFO order |
| `read(c)` when `c` is empty | **Blocks** the reading process | Waits for data, never reads a dummy value |
| `write(c, x)` | Writes `x` and continues, **non-blocking** | Assumes channel has infinite capacity |
| Reading from multiple channels | Follows the process's **read statement order** | Does not pick the faster channel automatically |
| Process-to-process communication | Via point-to-point channels | No arbitrary shared memory needed |

## 3. Why is KPN deterministic despite parallel execution?

Consider two valid execution schedules of `Fork → Double/Square → Zip`:

```text
Schedule 1: Fork(1), Double(1), Square(1), Zip(1),
            Fork(2), Double(2), Square(2), Zip(2), ...

Schedule 2: Fork(1), Fork(2), Square(1), Square(2),
            Double(1), Double(2), Zip(1), Zip(2), ...
```

Both schedules, provided processes get execution opportunities and do not fail, produce:

```text
Double: 2, 4, 6, 8, 10, ...
Square: 1, 4, 9, 16, 25, ...
Zip:    3, 8, 15, 24, 35, ...
```

Reasons:

- Every process reads strictly in **FIFO order** from each channel.
- Every process has deterministic logic, so identical inputs yield identical outputs.
- Execution speed only changes **when** a token appears, not **which** token precedes which within a channel.
- Processes use the read order defined by the program; arrival timing is not used to decide branching.

This result is the intuitive form of **Kahn's determinism principle**. Mathematically, each process can be described as a function mapping input streams to output streams that is **monotonic and continuous under the stream prefix ordering**. When functions are wired into a network, the network's semantics is uniquely defined by the **least fixed point** of the system of stream equations.

"Prefix" can be understood simply: the stream `[1, 2]` is a prefix of `[1, 2, 3]`. A genuine KPN process must not use information about tokens **not yet present in the prefix** to alter already-emitted tokens. That preserves results when parts of the stream arrive at different times.

**Scope of the statement:** Determinism applies strictly to **the output streams**; it does not guarantee that the program always terminates, always has enough memory, or always achieves desired throughput. An unfair scheduler can starve a process indefinitely. External side effects (multi-threaded logging, external service calls, system clock) do not automatically become deterministic merely because the graph is drawn in KPN style.

## 4. Stream joining, read order, and determinism

A common task is combining two data sources. In KPN, a process can define the read rule programmatically:

```text
process Zip(a, b, out):
    loop:
        x = read(a)
        y = read(b)
        write(out, (x, y))
```

If the streams are:

```text
a: 10, 20, 30, ...
b:  1,  2,  3, ...
```

then the output is `(10,1), (20,2), (30,3), …`, regardless of whether one channel arrives faster than the other. If `b` is slow, `Zip` waits; it does not swap data pairs.

Contrast this with `merge whichever arrives first`:

```text
if a has data before b:
    output next token from a
else:
    output next token from b
```

If channels are chosen based on **token arrival time**, output order can depend on the execution schedule. This is a **non-deterministic merge** in the general case, breaking the deterministic-process assumption of classical KPN. To keep outputs deterministic, rules must be defined purely on data—such as joining by key, sequence number, or timestamp with an explicit tie-break policy and ensuring sufficient information before deciding.

### Branching and duplicating data

```mermaid
flowchart LR
    S["Source"] --> F["Fork"]
    F --> A["Process A"]
    F --> B["Process B"]
```

`Fork` is a process that reads each token and writes it to two separate channels. This differs from having two consumers compete via `take()` on the same queue: sharing one queue means each token may reach only **one of the two** consumers, changing the semantics to work distribution.

Classical KPN uses **single-writer, single-reader** channels to avoid ambiguity in read ownership and order; fan-out must be modeled with a `Fork` node, and fan-in with a merging node having explicit read rules.

## 5. KPN networks can have feedback loops

KPN does not require the entire graph to be a DAG. **Cycles** can be used to represent state or iterative computation.

```mermaid
flowchart LR
    I["Seed<br/>initial token"] --> A["Update"]
    A -->|"New value"| F["Delay / feedback"]
    F -->|"Next-round value"| A
    A --> O["Output"]
```

For example: a process updates a counter from its current value and sends the next value into a feedback channel. To start, the network needs **initial tokens** or a process generating an initial value. If every process in a cycle calls `read()` before any process calls `write()`, the network will wait forever.

```text
# Without initial tokens:
P: x = read(from_Q); write(to_Q, x + 1)
Q: y = read(from_P); write(to_P, y)

# P waits for Q; Q waits for P => deadlock.
```

A diagram with a cycle is **not automatically wrong**. What matters is whether initial tokens can be emitted, state update rules are sound, and a schedule can make progress. One must distinguish logical deadlock (no process can produce a required token) from normal waiting of a pipeline awaiting external data.

## 6. Two types of deadlock to distinguish

### 6.1. Deadlock due to genuine data starvation

In the example where both `P` and `Q` read before writing, both channels start empty. Even with infinite channel capacity, nobody writes the first token. This is a **data-dependency deadlock**.

### 6.2. Artificial deadlock due to buffer bounds

Consider the following two processes with channels `c` and `d` initially empty:

```text
P:
    write(c, 1)
    write(c, 2)
    x = read(d)

Q:
    write(d, 10)
    write(d, 20)
    y = read(c)
```

In **ideal KPN** (non-blocking writes), P and Q can write both tokens and then read from the other channel: there is no wait cycle caused by full buffers.

If `c` and `d` are implemented with queues of **capacity 1** and `write` uses a blocking `put`, the execution order can unfold as:

1. P writes `1` to `c`, Q writes `10` to `d`.
2. P tries to write the second token to `c` and blocks because `c` is full.
3. Q tries to write the second token to `d` and blocks because `d` is full.
4. Neither process reaches its `read` statement to free space.

The result is a **bounded-buffer deadlock**, even though the network under theoretical infinite-FIFO KPN assumptions can proceed. This is why a naive bounded-queue implementation **does not automatically preserve all progress properties of theoretical KPN**.

```mermaid
flowchart LR
    P["P"] -->|"c: full, P blocked writing"| Q["Q"]
    Q -->|"d: full, Q blocked writing"| P
```

In practice, execution schedule analysis, proper buffer sizing, deadlock detection, or network design rules may be needed to ensure progress. Never assume "just increasing buffer size" always solves every case.

## 7. How does KPN differ from Reactive Streams backpressure?

The core rule of theoretical KPN is **blocking read, non-blocking write**. Because channels have unbounded capacity in the model, there is no mandatory backpressure slowing down a producer when a consumer is slow. If a producer generates faster than a consumer over a long period, waiting tokens can grow unboundedly in the model.

Reactive Streams, by contrast, defines **demand**: the `Subscriber` grants receive permission via `Subscription.request(n)`; the `Publisher` may only emit `onNext` within the remaining demand. This is a downstream-driven rate coordination mechanism.

| Aspect | Classical KPN | Reactive Streams |
|---|---|---|
| Model goal | Express deterministic process networks over FIFO streams | Asynchronous element transmission protocol with backpressure |
| Channels | Point-to-point FIFO, ideally infinite capacity | Publisher–Subscriber relationship with demand |
| When no data is ready to read | `read` blocks the process | Publisher may not have emitted yet; subscriber receives signal later |
| When consumer is slow | Producer can keep writing, backlog grows | Demand can limit emissions to subscriber |
| Emission mechanism | Process calls `write` to channel | Publisher calls `onNext` per demand |
| Determinism | Guaranteed under KPN conditions | Protocol **does not automatically guarantee** deterministic results across multiple sources |
| Feedback loops | Can be modeled with state and proper initialization | Depends on operators and how demand/cycles are handled |

`CompletableFuture`, meanwhile, is a tool for representing **a single future result** and dependencies between tasks. It is convenient for finite task DAGs but **is not** a full KPN implementation: it lacks built-in infinite token FIFO channels, dedicated blocking reads, or KPN stream process rules.

Techniques can be combined: use KPN-like process logic, bounded queues to manage memory, and backpressure to stabilize the system. When doing so, explicitly document **which theoretical assumptions were changed**, especially regarding progress and deadlock conditions.

## 8. Java example: simulating a KPN using FIFOs

The example below implements **Source → Fork → Double/Square → Zip+Sum → Sink** in Java 17+. Each process runs on a thread, and channels use `LinkedBlockingQueue`.

**Important note:** `LinkedBlockingQueue` without a capacity argument defaults to a very large bound (`Integer.MAX_VALUE`), yet real memory remains finite. This is an **educational simulation**, not proof that Java has infinite FIFO channels or that the program can never hit resource limits.

```java
import java.util.concurrent.BlockingQueue;
import java.util.concurrent.LinkedBlockingQueue;
import java.util.function.IntUnaryOperator;

public class KahnNetworkDemo {
    // Use a dedicated token for end-of-stream to avoid colliding with numeric data.
    record Token(int value, boolean end) {
        static Token data(int value) { return new Token(value, false); }
        static Token done() { return new Token(0, true); }
    }

    @FunctionalInterface
    interface ProcessBody {
        void run() throws InterruptedException;
    }

    static Thread process(String name, ProcessBody body) {
        Thread thread = new Thread(() -> {
            try {
                body.run();
            } catch (InterruptedException ex) {
                Thread.currentThread().interrupt();
            }
        }, name);
        thread.start();
        return thread;
    }

    static Thread map(String name,
                      BlockingQueue<Token> input,
                      BlockingQueue<Token> output,
                      IntUnaryOperator operation) {
        return process(name, () -> {
            while (true) {
                Token token = input.take();       // Blocking read when channel is empty.
                if (token.end()) {
                    output.put(Token.done());     // Propagate end signal.
                    return;
                }
                output.put(Token.data(operation.applyAsInt(token.value())));
            }
        });
    }

    public static void main(String[] args) throws InterruptedException {
        BlockingQueue<Token> sourceToFork = new LinkedBlockingQueue<>();
        BlockingQueue<Token> forkToDouble = new LinkedBlockingQueue<>();
        BlockingQueue<Token> forkToSquare = new LinkedBlockingQueue<>();
        BlockingQueue<Token> doubleToZip = new LinkedBlockingQueue<>();
        BlockingQueue<Token> squareToZip = new LinkedBlockingQueue<>();
        BlockingQueue<Token> zipToSink = new LinkedBlockingQueue<>();

        Thread source = process("source", () -> {
            for (int i = 1; i <= 5; i++) {
                sourceToFork.put(Token.data(i));
            }
            sourceToFork.put(Token.done());
        });

        Thread fork = process("fork", () -> {
            while (true) {
                Token token = sourceToFork.take();
                forkToDouble.put(token); // Each branch has its own channel.
                forkToSquare.put(token);
                if (token.end()) return;
            }
        });

        Thread doubleWorker = map(
                "double", forkToDouble, doubleToZip, x -> x * 2);
        Thread squareWorker = map(
                "square", forkToSquare, squareToZip, x -> x * x);

        Thread zip = process("zip", () -> {
            while (true) {
                // Read in fixed order; do not pick whichever branch arrives earliest.
                Token a = doubleToZip.take();
                Token b = squareToZip.take();

                if (a.end() || b.end()) {
                    if (a.end() != b.end()) {
                        throw new IllegalStateException(
                                "The two streams have mismatched element counts");
                    }
                    zipToSink.put(Token.done());
                    return;
                }
                zipToSink.put(Token.data(a.value() + b.value()));
            }
        });

        // Main thread acts as Sink, reading sequentially from the final channel.
        while (true) {
            Token token = zipToSink.take();
            if (token.end()) break;
            System.out.println(token.value());
        }

        source.join();
        fork.join();
        doubleWorker.join();
        squareWorker.join();
        zip.join();
    }
}
```

Save as `KahnNetworkDemo.java`, then run:

```bash
javac KahnNetworkDemo.java
java KahnNetworkDemo
```

Expected output:

```text
3
8
15
24
35
```

**Component analysis:**

- Each `process(...)` is a sequential worker, independent of the order in which the scheduler runs other workers.
- `sourceToFork`, `forkToDouble`, `forkToSquare`, `doubleToZip`, `squareToZip`, `zipToSink` are all **single-producer, single-consumer** FIFO channels.
- `take()` blocks when the channel is empty and corresponds to KPN's **blocking read**.
- `put()` on an unbounded `LinkedBlockingQueue` approximates **non-blocking write** in this finite exercise, though it does not achieve the infinite capacity of mathematical KPN.
- `Fork` replicates tokens onto two channels. `Zip` reads in the program's fixed order, so pairing results do not depend on which branch is faster.
- `Token.done()` is an additional **termination convention** of the example. Theoretical KPN speaks of finite or infinite streams; channel closing and error signaling must be explicitly specified in real implementations.

In this educational example, errors are not fully propagated between threads and cancellation handling is incomplete. A production system needs error channels, timeout/cancellation, memory bounds, supervision policies, and a way to shut down the entire network if one process fails. Without those mechanisms, `Sink` could wait forever if a process dies before sending the end token.

## 9. Strengths and limitations of KPN

### 9.1. Strengths

**Decoupling logic from execution schedule.** Because outputs are deterministic under the assumptions, we can vary thread counts or process placement to optimize resources while keeping data logic intact.

**Easy pipeline structuring.** Each process focuses on a clear transformation, communicating only through FIFOs. The diagram reveals independent branches and fan-in/fan-out points.

**Natural for streaming and iterative computation.** A process can read, compute, and write incrementally without waiting for the entire stream to finish; networks can use properly initialized feedback.

**Formal basis for reasoning.** The concepts of stream functions and determinism help separate logic bugs from schedule-dependent variations.

### 9.2. Limitations

**Infinite memory is an abstract assumption.** In real deployments, a fast producer can grow the backlog until memory is exhausted. Bounding buffers can introduce artificial deadlock unless carefully designed.

**Determinism does not imply good performance.** A slow branch stalls downstream nodes. A process reading in an awkward order may block on an empty channel even while another channel already holds data.

**No automatic progress guarantee.** Loops without initial tokens, unfair schedulers, or process failures can still prevent the network from producing further results.

**Does not capture external side effects.** Reading clocks, querying mutable data, calling non-deterministic APIs, or updating shared resources from multiple processes can break the deterministic input/processing assumptions. Business dependencies and transactions must still be specified separately.

**Distribution adds operational concerns.** When channels cross networks, serialization, partitioning, transit latency, disconnects, retries, deduplication, and delivery guarantees come into play. KPN does not inherently provide exactly-once delivery or durable storage.

## 10. Comparing KPN with related models

| Model | Highlight | Key difference to remember |
|---|---|---|
| **KPN** | Deterministic sequential processes, FIFOs, blocking read, non-blocking write in theory | Easy to reason about determinism; ideal buffers are unbounded |
| **Synchronous Dataflow (SDF)** | Token consumption/production rates per firing are typically fixed and known beforehand | Can statically analyze schedules and buffer capacities in suitable graphs |
| **CSP / rendezvous channels** | Synchronous communication; sender and receiver coordinate at a rendezvous point | Send operations can block; some languages allow selecting among multiple events |
| **Actor model** | Actors receive messages, keep private state, send messages to other actors | Mailbox semantics, ordering, and determinism depend on the actor system |
| **Reactive Streams** | Publisher emits asynchronously according to `request(n)` demand | Focuses on backpressure protocol; does not default to guaranteeing deterministic results |
| **`CompletableFuture`** | Dependencies between one-time results | Suited for task DAGs; not continuous token FIFO channels by default |

SDF is useful for block-based computation with known token rates; KPN is suited for expressing process networks that read and write dynamic token counts according to logic. The two models are closely related in dataflow research, but their scheduling and buffering assumptions must not be conflated.

## 11. How to design a testable KPN

When applying KPN thinking to a real-world pipeline, follow these steps:

1. **Draw the process and channel graph.** For each edge, specify producer, consumer, token type, and FIFO ordering policy.
2. **Describe each process as a sequential program.** Specify `read` order across channels, `write` conditions, local state, and termination rules.
3. **Ensure each channel has one writer and one reader.** Use a `Fork` process to duplicate streams; use `Zip`, `Map`, or `Join` processes with explicit read rules to combine them.
4. **Verify determinism.** If outputs depend on "which token arrives first", current wall-clock time, randomness, or external side effects, clarify or revise the design.
5. **Analyze deadlock.** For cycles, determine initial tokens; for bounded queues, check cases where both sides block on `put`.
6. **Set operational bounds.** Define queue capacities, backlog monitoring, producer/consumer rates, source throttling, retries, and cancellation.
7. **Test multiple execution schedules.** Speed up or slow down different branches, verify outputs remain identical, and ensure the network never hangs indefinitely in defined cases.

**A useful test:** Make `Double` fast and `Square` slow, then reverse it. Given the same input sequence, output order must always be `3, 8, 15, 24, 35`. If changing speeds alters the values, look for arrival-time selection, mismatched channels, or unmodeled shared state.

## 12. Practice exercise

Consider the following network:

```mermaid
flowchart LR
    S["Source: 1, 2, 3"] --> F["Fork"]
    F --> A["A: x + 10"]
    F --> B["B: x × 3"]
    A --> Z["Zip: a - b"]
    B --> Z
    Z --> O["Output"]
```

Assume every process is deterministic, `Fork` sends every number to each branch in exact order, and `Zip` reads one token from A then one token from B. Both FIFO channels are unbounded and the scheduler is fair.

**Questions:**

1. What is the output of the network?
2. If A processes all three tokens before B starts processing the first token, does the output change?
3. If `Zip` is replaced with an operator that takes "whichever token arrives first" and emits it immediately, is determinism still guaranteed?
4. Why is having two consumers read directly from `Source`'s single output queue not equivalent to `Fork`?
5. If both A and B `put` two tokens before reading from each other over queues of capacity 1, what phenomenon can occur?

**Suggested answers:**

1. A emits `11, 12, 13`; B emits `3, 6, 9`; `Zip` emits `8, 6, 4`.
2. No. FIFOs guarantee the paired tokens do not change; only the timing of result production changes.
3. Not guaranteed. Output order can depend on the execution schedule and each branch's speed, unless another deterministic data-driven rule is used.
4. Two consumers competing on `take` split tokens based on execution schedule, whereas `Fork` actively duplicates so **both branches** receive every token.
5. Both can block trying to write the second token and never reach their read statements, causing an **artificial bounded-buffer deadlock**, even though non-blocking writes in ideal KPN avoid that wait cycle.

### Key takeaway

**KPN connects deterministic sequential processes with point-to-point FIFO channels: blocking read when empty, non-blocking write in the ideal model.** Thanks to these rules, values and ordering of output streams are independent of execution interleaving, provided processes and inputs remain deterministic. When translating KPN into real systems, pay special attention to **bounded buffers, deadlocks, producer/consumer speeds, feedback loops, and error handling**, since theoretical assumptions do not automatically become operational guarantees.
