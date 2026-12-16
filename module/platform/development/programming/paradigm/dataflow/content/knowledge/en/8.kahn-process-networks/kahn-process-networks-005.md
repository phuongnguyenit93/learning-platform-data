# Relationship Between Execution Schedule and Observed Results

## Learning Objectives

After this lesson, learners will be able to:

- Describe the **Kahn Process Network (KPN)** model with deterministic processes and FIFO channels carrying tokens.
- Explain why in classical KPN, changing the execution schedule or degree of interleaving between processes does not alter the sequence of values emitted on each output channel.
- Distinguish **logical results**, **per-channel ordering**, **inter-channel interleaving order**, and **when results appear**.
- Identify the assumptions that establish determinism: sequential processes, blocking reads, non-blocking writes on unbounded channels, and not observing channel emptiness.
- Analyze the roles of fairness, deadlock, feedback loops, finite buffers, and backpressure on network progress.
- Recognize when `select`, shared state, side effects, or external data make results depend on the execution schedule.
- Implement a small KPN example in Java with FIFO channels and explain limitations when moving to real streaming systems.

In **Dataflow Programming**, processes communicate through data rather than calling each other directly in a fixed control sequence. An important question is: **if the scheduler changes the order in which processes run, will the program still produce the same results?** The **Kahn Process Networks (KPN)** model gives a strong answer: under specific assumptions, the network can run asynchronously with processes interleaved across many schedules, yet the output data sequence on each channel remains the same.

This property is very useful when designing parallel and distributed systems. It decouples proving logical correctness from optimizing execution schedules. However, one must distinguish **final output values** from when values appear, log ordering across multiple processes, and side effects outside the graph.

## 1. The Kahn Process Network Model

A KPN consists of:

- **Process:** a sequential processing component that receives tokens from input channels, computes, and writes tokens to output channels.
- **Channel:** a unidirectional transmission link with FIFO (*first in, first out*) ordering. Tokens are read in the exact order written.
- **Network:** a collection of processes connected by channels, which may form a DAG or contain feedback cycles.
- **Scheduler:** the mechanism that decides which process runs at a given moment.

In the classical model, a channel is typically a **point-to-point** link from one writing process to one reading process. If multiple sources need to be merged, we represent the merge with a dedicated process rather than implicitly treating a channel as a place where multiple writers can write concurrently.

```mermaid
flowchart LR
    SRC_A["Process A"] -->|"FIFO channel"| JOIN["Process C"]
    SRC_B["Process B"] -->|"FIFO channel"| JOIN
    JOIN -->|"FIFO channel"| SINK["Process D"]
```

In the classical KPN model:

1. Each process has **deterministic** behavior: identical input token sequences yield identical output token sequences.
2. Processes read tokens in FIFO order; if a channel has no token yet, the read operation **blocks** until data arrives.
3. Writing a token to a channel does not block on channel capacity because the theoretical model assumes **unbounded buffers**.
4. A process must not inspect "how many tokens are currently in a channel" or choose which channel to read simply because that channel is ready. It executes reads on an input according to its defined sequential logic.
5. Processes can execute interleaved or concurrently; scheduling order is not part of the business data.

These assumptions form the basis of the **schedule independence** result. Changing an assumption—such as letting a process randomly pick whichever channel is ready—can make results non-deterministic.

### 1.1. A Process Is a Transformation Over Streams

A process can be viewed as a function mapping input streams to output streams:

\[
P : (S_1,S_2,\ldots,S_n) \rightarrow (T_1,T_2,\ldots,T_m)
\]

`S_i` and `T_j` are sequences of tokens, not just single scalar values. A process may read multiple tokens before emitting one token, or emit multiple tokens upon receiving one input, depending on the algorithm.

Example of a pairwise addition process:

```text
Read one token from A
Read one token from B
Emit sum to C
Repeat
```

This process pairs tokens by **position within each stream**. If A emits `1, 2, 3` and B emits `10, 20, 30`, the output is `11, 22, 33`. Whether A's or B's tokens arrive earlier or later does not alter the first, second, or third pair because each channel preserves FIFO order and the process always reads by the same rule.

### 1.2. Blocking Read and Non-Blocking Write

This is an important distinction between theoretical KPN and many pipelines using finite queues:

| Operation | Classical KPN | Meaning |
| --- | --- | --- |
| Read from channel with tokens | Returns head token of queue | Preserves FIFO order |
| Read from empty channel | Waits until a token arrives | Process does not switch to another channel just because the other has data |
| Write to channel | Appends token to tail of queue without waiting on capacity | Channel is assumed unbounded |
| Write to full finite channel | Outside classical KPN assumptions | Can cause the process to block on write |

A process may block because it **needs data that has not arrived yet**. This does not mean the scheduler made a mistake; the source process may not have run yet, or the network may have an uninitialized cyclic dependency.

## 2. Why Does Changing the Execution Schedule Not Change Output Sequences?

Consider three processes:

- `A` emits stream `[1, 2, 3]`.
- `B` emits stream `[10, 20, 30]`.
- `C` reads one token from A, one token from B, then emits their sum to O.

```mermaid
flowchart LR
    A["A: 1, 2, 3"] --> CA["Channel A"]
    B["B: 10, 20, 30"] --> CB["Channel B"]
    CA --> C["C: read A then B, add"]
    CB --> C
    C --> OUT["O: 11, 22, 33"]
```

Two schedules can look very different.

**Schedule 1 — A runs first:**

```text
1. A writes 1, 2, 3 to channel A.
2. C reads 1 from A then reads 10 from B; emits 11.
3. C reads 2 from A then reads 20 from B; emits 22.
4. C reads 3 from A then reads 30 from B; emits 33.
```

**Schedule 2 — C and B interleave before A finishes:**

```text
1. C starts reading A and waits because channel A is empty.
2. B writes 10 to channel B.
3. A writes 1 to channel A.
4. C receives 1 from A, receives 10 from B; emits 11.
5. A and B continue writing remaining tokens; C processes each pair.
```

When processes block and wake up differs, yet token ordering on each channel does not change. Process C still reads pairs `(1,10)`, `(2,20)`, `(3,30)`. Hence, the output sequence of O remains:

\[
[11,22,33]
\]

### 2.1. Argument via Prefix Sequences

Suppose process `C` has read `k` tokens from A and `k` tokens from B. Because both channels are FIFO, the tokens read are the exact first `k` elements of each stream. Since C's logic is deterministic, it has emitted the exact first `k` results.

The execution schedule only decides **when** C can read the `(k+1)`-th token; the schedule cannot change which token sits at position `k+1` on each channel. Therefore, every valid schedule produces the same output prefixes, provided processes receive opportunities to keep running and required inputs eventually appear.

For general networks, deterministic processes are modeled as stream transformations. Network semantics can be described using stream equations and their *least fixed point*. The core theoretical result is that **stream semantics do not depend on scheduling order** when KPN assumptions hold. Processes do not all have to run concurrently; running sequentially under a valid schedule can also yield the same sequence of values.

### 2.2. What Can Still Change?

Schedule independence refers to **the sequence of values on each output channel**. It does not claim every observable aspect is identical:

| Observable | Can It Change with Schedule? | Explanation |
| --- | --- | --- |
| Token sequence on one channel | No, under KPN assumptions | FIFO and deterministic processes preserve order/values |
| Logical output of downstream process | No, if depending only on those streams | Same input sequences yield same output sequences |
| Timing when tokens appear | Yes | Schedulers and process speeds vary |
| Number of pending tokens in buffer | Yes | One schedule may run producer ahead, another consumer ahead |
| Interleaving order of logs across multiple processes | Yes | Processes can write logs in different chronological orders |
| End-to-end latency and actual throughput | Yes | Depends on resources, queues, I/O, and schedule |
| Outcome of shared side effects | Not guaranteed by KPN | Depends on external resource contracts |

For example, if A logs `A1`, `A2` and B logs `B1`, `B2`, the combined log may be `A1, B1, A2, B2` or `B1, A1, B2, A2`. That does not contradict KPN determinism if logs are not a data channel defined in the network semantics.

## 3. Conditions for Preserving Determinism

You cannot simply see arrows on a diagram and conclude the network's output is schedule-independent. The following conditions must be checked.

### 3.1. Deterministic and Sequential Processes

Each process must have clear rules for:

- Which ports are read and in what order.
- How computation depends on tokens read.
- Which ports are written and in what order tokens are emitted.
- How internal state and termination conditions are handled.

If, given the same input stream, a process uses random numbers, current wall-clock time, or shared state changing across threads, it is no longer a deterministic transformation solely of its input streams.

A process can have internal state and remain deterministic: its initial state and state-transition rules must be fixed, and all updates must occur in the order prescribed by the process semantics.

### 3.2. FIFO Channels

FIFO ensures consumers receive tokens in the exact order producers wrote them. If transport reorders, drops, or duplicates tokens without a recovery layer, the channel assumption no longer holds.

In distributed systems, you need to know at what scope ordering is guaranteed:

- Per partition?
- Per key?
- Per producer?
- Or across an entire topic?

Do not infer global ordering if the platform only guarantees ordering within a single partition.

### 3.3. Do Not Observe Emptiness or Select Channels by Availability

In classical KPN, a process reads from a specific channel and waits if the channel has no tokens yet. Processes must not contain logic like:

```text
If A currently has data, read A
Else if B currently has data, read B
```

The condition "A currently has data" makes behavior depend on producer execution schedules and transient buffer states. A process using `select` to read whichever channel is ready first can produce different output sequences when the scheduler changes.

### 3.4. Do Not Introduce Non-Deterministic Side Effects Into Computation

Sources that make results depend on the environment include:

- `now()` or reading the system clock while a process runs.
- Random numbers not seeded/supplied via inputs.
- Reading a configuration or database record that changes between runs.
- Multiple processes writing to a shared variable without business ordering.
- Sending payments, emails, or control commands with side effects that get retried.

A generally better design is to turn environmental data into **versioned input tokens**, keep core computation deterministic, and place I/O operations at boundaries with explicit retry/idempotency policies.

## 4. An Example That Breaks Determinism: Merge by Ready Channel

Suppose A emits `[A1, A2]` and B emits `[B1, B2]`. Process M chooses to read whichever channel currently has data:

```text
while data remains:
    channel = select_channel_that_is_ready(A, B)
    output.write(channel.read())
```

If A runs first, one possible result is:

```text
A1, A2, B1, B2
```

If B runs first, a possible result is:

```text
B1, A1, B2, A2
```

Tokens on each individual channel remain FIFO, yet **the merged sequence M** depends on the schedule. This is a non-deterministic process under the classical KPN model because it observes which channel is ready.

```mermaid
flowchart LR
    A["A: A1, A2"] --> M["M: select ready channel"]
    B["B: B1, B2"] --> M
    M --> OUT["Interleaved sequence"]
```

### 4.1. Making Merge Follow a Deterministic Rule

If stable results are needed, choose a rule that does not rely on arrival time:

- **Fixed-order alternation:** read one token from A, then one token from B, repeat. The process may wait on A even if B has data; in return, the result sequence is deterministic.
- **Key-based join:** wait for `A(key)` and `B(key)`, then emit the pair with the same key.
- **Sort by sequence/event time:** buffer data temporarily and emit in defined order, requiring a condition for when it is safe to emit the next item.
- **Use watermarks or completion signals:** once no earlier items can arrive by contract, ordered results can be emitted.

Each approach has trade-offs. Fixed alternation lets a slow branch pace the entire merge; key-based join requires buffers and timeouts; time-based sorting requires state storage and accepting latency.

## 5. Execution Schedule, Fairness, and Progress

Schedule independence does not mean the scheduler is unimportant. The schedule still affects **progress (liveness)** and performance.

### 5.1. Fairness

A *fair scheduler* does not allow a process that is continuously eligible to run to be starved forever. If a process always has required data and can proceed, fairness ensures it eventually executes.

If the scheduler keeps running another process forever, a theoretically correct result may never be emitted in practice. This is the difference between:

- **Safety:** are emitted results semantically correct?
- **Liveness:** does the system continue making progress and eventually emit required results?

KPN focuses on deterministic stream semantics. A runtime still needs scheduling policies to ensure progress and reasonable resource usage.

### 5.2. Deadlock in Cyclic Networks

Consider two processes:

```text
P1: read A, then write B
P2: read B, then write A
```

If both channels A and B are initially empty, P1 waits to read A and P2 waits to read B. Neither process can create the first token:

```mermaid
flowchart LR
    P1["P1: read A"] -->|"write B"| B["Channel B"]
    B --> P2["P2: read B"]
    P2 -->|"write A"| A["Channel A"]
    A --> P1
```

The network deadlocks because there are no initial tokens and each process waits for input before emitting output. Adding an **initial token (seed)** or changing logic so one process can emit an initial token can break the wait cycle, if that matches the algorithm's meaning.

Deadlock does not prove results depend on the schedule. In this example, the network fails to progress under the given initial conditions. **Determinism does not imply guaranteed termination.**

### 5.3. Termination, Quiescence, and Waiting for Data

For finite streams, termination semantics or an expected token count are needed. If a process waits for a fourth token while the source only emits three tokens and stops without sending a close signal, the consumer may wait forever.

In real systems, distinguish among:

- Source has not emitted the next token yet, but is still active.
- Source finished normally.
- Source failed before emitting all data.
- A process is blocked waiting on another channel in a cycle.
- Network has no running work left, yet unmatched tokens remain.

A termination protocol can use end-of-stream markers, completion signals, expected item counts, or closed partition states. Never treat "the queue is empty at inspection time" as proof that a source has ended.

## 6. Unbounded Channels vs. Systems with Finite Buffers

Classical KPN assumes channels have unbounded capacity and non-blocking writes. Real implementations typically use finite queues to bound memory. This change has significant consequences.

```mermaid
flowchart LR
    P["Producer"] --> Q["Finite Buffer"]
    Q --> C["Consumer"]
    Q --> FULL{"Queue full?"}
    FULL -->|"Yes"| BLOCK["Producer blocks on write"]
    FULL -->|"No"| C
```

When a queue is full, the producer can block on the **write** operation, creating an inverse dependency from consumer back to producer. This does not exist in the KPN model with non-blocking writes.

### 6.1. Example of Altered Progress

A cyclic network may run with unbounded channels yet deadlock with finite channels:

1. P1 and P2 already have input data to continue.
2. P1 writes many tokens to channel B; P2 also writes many tokens to channel A.
3. If both channels have small capacities and fill up before processes return to their read operations, both can block on writes.
4. Neither process reads to free space; the network deadlocks.

This is why **you cannot blindly replace unbounded KPN channels with bounded queues and claim all progress properties still hold**.

With a finite DAG, bounded queues can generally be used more safely if consumers keep running and there are no cyclic dependencies. Still, capacities, bursts, consumer failures, and resource constraints must be considered.

### 6.2. Backpressure and Changes in Observed Semantics

Backpressure helps control memory and load, yet it forces producers to wait on acceptance capacity. If you only add write blocking while keeping processes deterministic, token order may still be preserved in some configurations; however, **emission timing, progress capability, and deadlocks** can differ. If overflow policies drop tokens or replace them with the latest value, output data sequences can certainly change.

| Mechanism | Primary Impact |
| --- | --- |
| Bounded FIFO + block | Bounds memory; can introduce write-blocking dependencies and deadlocks |
| Demand-based backpressure | Regulates emission rate; latency may increase |
| Drop latest / drop oldest | Alters the set or sequence of processed tokens |
| Coalesce / latest-value | Multiple updates are merged into a single value |
| Durable queue / log | Decouples producer-consumer pace, in exchange for retention and replay management |

Therefore, when stating "results do not change with schedule," you must specify whether **you mean theoretical KPN** or **a runtime with specific finite buffers and overflow policies**.

## 7. Java: Illustrating Deterministic Processes with FIFO Channels

The following example uses `LinkedBlockingQueue` without declaring a capacity, serving as a close approximation of unbounded FIFO within a single JVM. Two sources emit number streams; an adder process sequentially reads one element from each channel; the sink prints results.

```java
import java.util.concurrent.BlockingQueue;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.LinkedBlockingQueue;

public class KpnScheduleDemo {
    record Token(int value) {}

    static void source(BlockingQueue<Token> output, int... values) {
        for (int value : values) {
            output.offer(new Token(value)); // FIFO, unbounded queue
        }
    }

    static void addPairs(
        BlockingQueue<Token> left,
        BlockingQueue<Token> right,
        BlockingQueue<Token> output,
        int count
    ) throws InterruptedException {
        for (int i = 0; i < count; i++) {
            int a = left.take().value();   // Blocking read
            int b = right.take().value();  // Blocking read
            output.offer(new Token(a + b));
        }
    }

    public static void main(String[] args) throws Exception {
        BlockingQueue<Token> channelA = new LinkedBlockingQueue<>();
        BlockingQueue<Token> channelB = new LinkedBlockingQueue<>();
        BlockingQueue<Token> output = new LinkedBlockingQueue<>();

        ExecutorService pool = Executors.newFixedThreadPool(3);
        try {
            Future<?> sourceA = pool.submit(
                () -> source(channelA, 1, 2, 3));
            Future<?> sourceB = pool.submit(
                () -> source(channelB, 10, 20, 30));
            Future<?> adder = pool.submit(() -> {
                addPairs(channelA, channelB, output, 3);
                return null;
            });

            for (int i = 0; i < 3; i++) {
                System.out.println(output.take().value());
            }

            sourceA.get();
            sourceB.get();
            adder.get();
        } finally {
            pool.shutdown();
        }
    }
}
```

Run with JDK 17 or higher:

```bash
javac KpnScheduleDemo.java
java KpnScheduleDemo
```

Output:

```text
11
22
33
```

The thread scheduler may run source A first, source B first, or interleave them. Process `addPairs` always reads the next item from A then the next item from B, so the output remains `11, 22, 33`.

**Limitations of the example:**

- `LinkedBlockingQueue` without a capacity parameter has a very large practical capacity yet remains bounded by JVM memory resources; it is not a mathematical infinite channel.
- The element count `count` is known in advance, so the example needs no end-of-stream marker. Real finite streams require a termination protocol and handling for unequal stream lengths.
- The example only illustrates a process reading in a fixed order. It does not implement the full KPN model, particularly process semantics, distributed channels, and error handling.
- `offer` does not wait for capacity on this queue, yet that does not mean memory allocation cannot fail.

## 8. `CompletableFuture`, Reactive Streams, and KPN

KPN is a **semantic model** for process-and-channel networks. `CompletableFuture` and Reactive Streams are programming APIs/models that can express certain dataflow relationships, but they do not automatically become KPN.

| Aspect | Classical KPN | `CompletableFuture` | Reactive Streams |
| --- | --- | --- | --- |
| Data unit | Token stream on channel | Finite asynchronous result | Stream of items |
| Reading/waiting for data | Blocking read on FIFO | Combining future results | Subscriber receives by demand |
| Writing/emitting | Non-blocking under theoretical capacity | Completing future | Publisher emits per protocol and demand |
| Backpressure | None under unbounded-channel assumption | Not built-in for single futures | Has `request(n)` |
| Schedule independence | Semantic property when assumptions hold | Can hold with pure functions and proper composition | Depends on operators, order, demand, and contract |
| Cycles / infinite streams | Can be modeled with processes and channels | Not a natural infinite-stream model | Suited for continuous item streams |

### 8.1. `CompletableFuture`: Different Schedules, Pure Results Stay the Same

Two independent futures can complete in different orders:

```java
CompletableFuture<Integer> a =
    CompletableFuture.supplyAsync(() -> 5);
CompletableFuture<Integer> b =
    CompletableFuture.supplyAsync(() -> 6);

CompletableFuture<Integer> result =
    a.thenCombine(b, Integer::sum);
```

If both computations are pure and `thenCombine` properly combines the two futures, the result remains `11` regardless of which future completes first. However, `CompletableFuture` neither creates FIFO streams for infinite tokens nor bounds the number of pending tasks. If callbacks write to shared state or invoke APIs with side effects, execution order can still affect the system.

### 8.2. Reactive Streams: Demand Changes Emission Timing

Reactive Streams provides backpressure via `Subscription.request(n)`. Subscribers request items when able to receive them; publishers and intermediate operators must obey the protocol. This controls the amount of in-flight data, but **does not automatically guarantee schedule independence** for all operators:

- `map` with a pure function typically preserves per-item value relationships.
- `merge` across multiple sources can interleave items by arrival schedule.
- `zip` pairs by position, requiring rules when one source terminates.
- `combineLatest` uses the latest value; when one source updates affects emitted combinations.
- `flatMap` with async tasks can emit results in completion order unless an order-preserving variant is chosen.

For stable results, choose operators matching desired semantics, define keys/sequences/event times, and control side effects. Backpressure mainly addresses **rate and pending data volume**, not data-joining rules.

## 9. Determinism and Side Effects in Real Systems

A process in a network may compute the right output sequence while the system still observes different outcomes due to external side effects.

For example, two processes update the same account:

```text
Initial balance = 100

P1: add 20
P2: multiply by 2
```

If P1 runs before P2: `(100 + 20) × 2 = 240`. If P2 runs before P1: `100 × 2 + 20 = 220`. If both read and write without serialization, a lost update can occur. This is not a deterministic KPN computation over independent token streams; two processes are contending over state outside channels.

Common remedies:

1. **Turn state into tokens:** instead of reading/writing global variables, represent state values and events as ordered streams.
2. **Serialize by key:** updates for the same `accountId` are processed in deterministic sequence.
3. **Keep computation functions pure:** separate decision calculation from database writes or service calls.
4. **Use idempotency keys:** retrying the same task does not create unintended extra business effects.
5. **Snapshot input versions:** configuration, exchange rates, models, or timestamps are included in data with versions so replay is reproducible.

### 9.1. Timing and Observation Order

Even when processes are pure, token emission times can differ. If a downstream component decides by taking **whichever result arrives first**, it has baked timing into semantics. If downstream waits for all results and joins by key, timing affects only latency.

For example:

```text
Branch A: result R-1 after 10 ms
Branch B: result R-1 after 80 ms
```

A `first-completed-wins` operation can yield A or B depending on schedule and latency. A join waiting for both A and B and computing `f(A,B)` yields the same logical result if inputs are deterministic.

### 9.2. Retries and Exactly-Once Effects

Theoretical KPN does not fully model machine crashes, network drops, or irreversible side effects. In real systems, a process may succeed in writing to a database yet fail to acknowledge upstream in time. On replay, it might write again.

Thus, dataflow determinism does not automatically guarantee **exactly-once effects**. Checkpoints, transactions, idempotency, deduplication, or outbox patterns are needed depending on the system. You must define the guarantee scope: one channel, one partition, one database transaction, or an entire workflow.

## 10. Distinguishing Safety, Liveness, and Performance

| Aspect | Question | Example Check |
| --- | --- | --- |
| **Determinism / safety** | Are emitted tokens accurate and consistent with inputs? | Run multiple schedules, compare output sequences per channel |
| **Liveness / progress** | Do processes get scheduled and make progress when data arrives? | Detect starvation, deadlock, locked queues |
| **Termination** | Do finite streams complete? | Check end-of-stream and stop conditions |
| **Performance** | What are throughput, latency, and memory? | Measure wait times, queue depth, CPU, buffers |
| **Fault tolerance** | How does the system recover when a process crashes? | Kill/restart, replay, and verify side effects |

A network can be **deterministic yet slow**, or deterministic yet deadlocked. A schedule may produce right results in a small test run yet starve under high load. Never rely on a single output check to conclude an entire system is production-safe.

### 10.1. System Observability

Useful metrics:

- Token counts read/written per channel.
- Queue depth and age of waiting tokens.
- Time processes spend in running, ready, blocked-on-read, or blocked-on-write states.
- Counts of timeouts, retries, duplicates, and dead-letters.
- Throughput/latency per process and end-to-end.
- Scheduler wakeup counts and scheduling wait times.

If a runtime only has bounded queues, also measure **blocked write time**. This state does not belong to classical KPN's non-blocking write assumption, yet it is crucial for finding bottlenecks in real implementations.

## 11. Process for Designing and Verifying Schedule Independence

When building a process network, you can follow these steps:

1. **Define channels:** schema/tokens, FIFO order, correlation keys, termination conditions.
2. **Define processes:** which inputs are read and in what order, which computations are pure, how outputs are emitted.
3. **Isolate state:** all necessary state is represented explicitly or follows serialization rules.
4. **Check availability-based selection:** avoid `select` or empty-queue checks if deterministic KPN semantics are required.
5. **Analyze feedback loops:** initial tokens, stop conditions, and deadlock potential.
6. **Choose runtime channels:** if using bounded queues, analyze blocking writes, backpressure, and required buffers.
7. **Test multiple schedules:** vary delays or process startup orders; compare output sequences on each channel.
8. **Test fairness and failures:** verify processes do not starve; test replay, retries, and sink idempotency.

### 11.1. A Schedule Independence Test Suite

For a network with finite inputs:

- Run a baseline with a sequential execution schedule.
- Re-run with processes on thread pools and varied simulated delays.
- Run with source A finishing entirely before B, then B finishing entirely before A.
- Run with A/B interleaved in small batches.
- Collect token sequences separately for each output channel.
- Compare token contents and order per channel; do not compare combined log ordering unless it is part of the contract.

If output channels differ, check whether processes use external state, read by availability, join on the wrong keys, or have races. If outputs match while completion times differ, that is usually a performance/scheduling difference rather than a semantic discrepancy.

## 12. Practice Exercises

### Exercise 1: Determine Outputs Under Two Schedules

Given:

```text
A emits: 2, 4, 6
B emits: 1, 3, 5
C: reads one token from A, then one token from B, emits A + B
```

1. Write the output sequence of C.
2. If A runs completely before B starts, does the output sequence change?
3. If C changes to reading whichever channel is ready first, what can happen?

### Exercise 2: Identify KPN Assumptions

A process has two inputs `A` and `B`. It checks which queue is non-empty and reads from that queue. Explain why this process no longer obeys classical KPN assumptions. State one fix if stable results are desired.

### Exercise 3: Deadlock and Initial Tokens

Two processes:

```text
P1: read A, write B
P2: read B, write A
```

Initially both A and B are empty.

1. Does the network make progress? Why?
2. What happens if an initial token is placed in A?
3. Does adding a token always guarantee the algorithm terminates? Explain.

### Exercise 4: Bounded Buffers

A KPN network is implemented using two channels of capacity `1`. Producer P emits two consecutive tokens; consumer C reads the first token, then performs a long task before reading the next token.

1. At which operation can producer P block?
2. Which classical KPN assumption does this blocking differ from?
3. If the network has cycles and multiple full channels, what can happen?

### Exercise 5: Distinguish Results from Timing

Two independent processes emit results on two channels `X` and `Y`. Each channel retains the exact same token sequence across every execution schedule, yet a shared log shows order `X1,Y1,X2,Y2` in one run and `Y1,X1,Y2,X2` in another.

1. Does this violate KPN determinism?
2. If downstream picks the first result arriving between X and Y, is the business outcome still schedule-independent?
3. If a global order is needed, what information or rules must be added?

### Reference Answers

- **Exercise 1:** C emits `[3, 7, 11]`. If A finishes before B, C may wait for B yet still reads the right pairs by position, so output does not change. If C picks whichever channel is ready, A/B interleaving can change and outputs may differ.
- **Exercise 2:** Checking which queue is non-empty makes input choice depend on transient state and producer schedule. You can read A then B in fixed order, or join by key/sequence so results do not depend on arrival time.
- **Exercise 3:** Initially both processes wait to read empty channels, causing deadlock. A seed token in A allows P1 to read and emit to B, enabling P2 to run. A seed token enables startup but does not guarantee every algorithm terminates; loops can run infinitely or wait on another condition.
- **Exercise 4:** P can block when writing the second token to a full channel. Classical KPN assumes non-blocking writes on unbounded channels. In cyclic networks, processes can all block on writes with no process left reading to free buffer space.
- **Exercise 5:** No violation if the contract only specifies sequences per individual channel; combined log ordering is schedule interleaving. If downstream picks whichever arrives first, the outcome is schedule-dependent. Global ordering requires a shared sequence/epoch, timestamps with watermarks, or a deterministic coordinator rule and late-data handling.

## Summary

In a **Kahn Process Network**, the execution schedule determines which process runs first and when tokens appear, yet does not determine **the sequence of values on each channel** if processes are deterministic, perform blocking reads in fixed order, and FIFO channels have non-blocking writes under the unbounded assumption. This separates logical correctness from scheduling optimization. However, schedule independence does not guarantee fairness, progress, termination, or performance; deadlocks, finite buffers, availability-based `select`, and off-channel side effects can alter observable behavior. When implementing with `CompletableFuture`, Reactive Streams, or real queues, explicitly specify ordering contracts, demand, buffers, state, and errors instead of blindly applying all results of classical KPN.
