# Representing Networks with Feedback

In a dataflow graph, edges are typically drawn in the direction from a task producing data to a task consuming data. If all edges flow in one direction from inputs to outputs, the graph can be a DAG (directed acyclic graph). However, many computations need **the result of the previous iteration as input for the next iteration**: counters, stateful filters, controllers, iterative algorithms, accumulators, and time-series processing.

In such cases, we need a **feedback network**: the output of one part of the network is connected back to the input of that part. In Kahn Process Networks (KPN), feedback is represented by sequential processes communicating through FIFO channels. A cycle can operate when appropriate initial data is present so that the first process in the cycle can start.

The core point is: **a feedback edge represents a dependency across execution iterations**. It does not mean two tasks must wait on each other forever within the same turn. For the network to start and continue making progress, you must clearly define initial tokens, state update rules, read/write order, and termination conditions.

This lesson belongs to the **Kahn Process Networks** chapter of the `DATAFLOW_PROGRAMMING` module. It focuses on representing cycles, initialization, FIFO semantics, determinism, deadlocks, buffer limits, and implementing a feedback loop in Java.

## 1. Acyclic Graphs and Feedback Graphs

A DAG represents dependencies in a single direction:

```mermaid
flowchart LR
    A["Read data"] --> B["Transform"]
    B --> C["Aggregate"]
    C --> D["Write results"]
```

Nodes can run when their dependent inputs are ready. No edge feeds results back to an earlier node.

For an iterative algorithm, the current result can become an input to the next computation:

```mermaid
flowchart LR
    I["New input x(k)"] --> P["Process P"]
    P --> O["Output y(k)"]
    P --> D["Delay / State"]
    D -->|"Iteration k+1 state"| P
```

The edge from P through Delay back to P forms a cycle. We can describe the computation as:

\[
y_k = f(x_k, y_{k-1})
\]

Where:

- \(x_k\) is the new data at iteration \(k\).
- \(y_{k-1}\) is the state or result from the previous iteration.
- \(y_k\) is the current result, which also becomes the state for the next iteration.
- \(y_{-1}\) or \(y_0\) is the initial value, depending on indexing convention.

Without an initial state, the process does not know which value to use for the first computation. That is why a feedback cycle needs to be **initialized with an initial token or initial state**.

## 2. Representing Feedback with FIFO Channels in KPN

In classical KPN, each process is a deterministic sequential program, and processes communicate via directed FIFO channels. Reading from an empty channel blocks; writing to a channel is non-blocking under the assumption that channels have unbounded capacity.

One clear representation uses a Delay process to emit the initial token first, and then forward values produced by the previous iteration:

```mermaid
flowchart LR
    S["Source<br/>x(0), x(1), ..."] --> P["Process P<br/>y(k) = f(x(k), s(k))"]
    D["Delay<br/>seed = s(0)"] -->|"State channel"| P
    P --> O["Output<br/>y(0), y(1), ..."]
    P -->|"Feedback channel"| D
```

The network has four logical edges:

1. Source → P: supplies new data.
2. Delay → P: supplies the state used for the current iteration.
3. P → Output: emits results for downstream consumption.
4. P → Delay: sends the new state to be used in the next iteration.

The Delay process can be described as:

```text
process Delay(seed, feedback, state):
    write(state, seed)       # Emit initial token first

    loop:
        nextState = read(feedback)
        write(state, nextState)
```

Process P:

```text
process P(input, state, feedback, output):
    loop:
        x = read(input)
        previous = read(state)
        current = f(x, previous)
        write(output, current)
        write(feedback, current)
```

In each iteration, P takes one new input and one state provided by Delay. After computing, P emits the result and sends it back to Delay. Delay forwards that result as the state for the next iteration.

**Key point:** Delay emits the seed before waiting for feedback. If Delay also waited to read feedback before writing the seed, P would wait for state while Delay waited for feedback; neither would produce the first token and the network would deadlock immediately at startup.

## 3. How Does an Initial Token Break the Wait Cycle?

Consider a simple cycle consisting of P and Delay:

```mermaid
flowchart LR
    D["Delay"] -->|"State channel"| P["Process P"]
    P -->|"Feedback channel"| D
```

If both channels are empty and each process's program reads before writing:

```text
P: state = read(stateChannel)
   write(feedbackChannel, transform(state))

Delay: value = read(feedbackChannel)
       write(stateChannel, value)
```

We have:

- P waits for a token on `stateChannel`.
- Delay waits for a token on `feedbackChannel`.
- Neither process can execute its first write statement.

This is a deadlock caused by missing initial tokens.

When Delay is initialized with a seed:

```text
stateChannel = [seed]
feedbackChannel = []
```

P can read the seed, compute the first iteration, and write feedback. Delay receives the feedback and turns it into the next state. The cycle begins operating.

### Is One Token Always Enough?

No. One initial token suffices for **a model where one state is consumed per iteration** in the example above. If a process needs to read two tokens before producing output, or a cycle has multiple edges with different consumption rules, the number and placement of initial tokens must match the number of reads required.

For example, a process needing two state values:

```text
a = read(channelA)
b = read(channelA)
write(output, combine(a, b))
```

If `channelA` only has one token and no other process can write the second token before this process proceeds, it will wait. Therefore, when designing feedback, you must inspect **the full read/write ordering and required token counts**, not merely spot a token somewhere on the graph.

## 4. Example: Accumulator with Feedback

An accumulator adds each new value to the previous sum:

\[
s_k = s_{k-1} + x_k
\]

With seed \(s_0 = 0\) and input:

\[
x = [3, 2, 5, 1]
\]

We obtain:

| Iteration | Input (\(x_k\)) | Previous State (\(s_{k-1}\)) | New Output/State (\(s_k\)) |
|---:|---:|---:|---:|
| 1 | 3 | 0 | 3 |
| 2 | 2 | 3 | 5 |
| 3 | 5 | 5 | 10 |
| 4 | 1 | 10 | 11 |

The output is \([3, 5, 10, 11]\). Each result becomes the state for the next iteration.

```mermaid
flowchart TD
    X["Input: 3, 2, 5, 1"] --> P["Accumulator"]
    S["Seed: 0"] --> P
    P --> O["Output: 3, 5, 10, 11"]
    P --> F["Feedback state"]
    F -->|"Previous iteration sum"| P
```

A sequential process can hold state inside a local variable:

```text
process Accumulator(input, output):
    total = 0
    loop:
        x = read(input)
        total = total + x
        write(output, total)
```

This is an **internal state** implementation. When we want to make feedback explicit in the graph, we extract state into a channel and a Delay process as shown earlier. Both approaches can yield the exact same result sequence; the choice depends on modeling goals and runtime capabilities.

## 5. Example: Moving Average and Initial Token Count

Not every state requires just a single value. A three-element moving average needs to keep two previous values along with the new value:

\[
m_k = \frac{x_k + x_{k-1} + x_{k-2}}{3}
\]

To compute from the very beginning, an initialization policy must be defined:

- **Repeated seed:** treat the first two prior values as equal to an initial value.
- **Wait for enough data:** only emit results after receiving three elements.
- **Partial window:** compute the average over available elements, e.g., divide by 1 on the first iteration and by 2 on the second.

These are different semantics. The number of initial tokens and when the process is allowed to emit output must match the chosen policy.

For example, under the wait-for-three-elements policy, the process can read the first three tokens before emitting the first average. If the feedback model maintains history via two state tokens, it needs two initial seed tokens or an equivalent state-initializing process.

## 6. Multiple Feedback Loops and Forms of State

Feedback can express many types of computation:

| Pattern | Illustrative Formula | State to Retain |
|---|---|---|
| Counter | \(c_k = c_{k-1} + 1\) | One integer |
| Accumulator | \(s_k = s_{k-1} + x_k\) | Current sum |
| EMA smoothing | \(e_k = \alpha x_k + (1-\alpha)e_{k-1}\) | Previous average value |
| Controller | \(u_k = g(r_k, y_{k-1})\) | Observed result or controller state |
| Iterative algorithm | \(z_{k+1} = F(z_k)\) | Previous iteration vector/state |
| Protocol parser | \(state_k = transition(state_{k-1}, byte_k)\) | Finite state machine state |

A network can have multiple feedback cycles. Each cycle must have clear initialization and token exchange rules. If two loops depend on each other, they must be analyzed as a whole system: loop A's initial token might depend on loop B's output, causing the entire network to still fail to start.

### Conditional Feedback

A process might emit feedback only when a condition is met. In that case, you must specify what happens when no new token is produced:

- Is the next iteration allowed to continue?
- Is a token emitted that retains the current state?
- Is a termination signal emitted?
- Or must downstream wait until another event arrives?

If a process consumes one token per iteration while a feedback branch only emits tokens on some iterations, other processes can fall out of sync or wait forever. An explicit token protocol often needs to represent **a value**, **no update**, and **termination** if these three states differ semantically.

## 7. Determinism of Networks with Feedback

KPN can preserve determinism in the presence of cycles if processes obey KPN semantics: deterministic sequential processes, FIFO channels, blocking reads, and non-blocking writes in the ideal model. Given the same input streams and initial tokens, output streams are determined by process logic and token order, not by which process the scheduler runs first.

For example, the accumulator always yields \([3,5,10,11]\) for the same input and seed, whether Source runs faster or slower than Delay.

However, distinguish among:

- **Determinism:** same inputs and seed yield the same result streams.
- **Liveness/progress:** whether the network keeps producing results or waits forever.
- **Termination:** whether the network terminates or keeps running indefinitely.
- **Performance:** what throughput/latency the network achieves.

A network can be deterministic yet deadlock; a network can make progress yet process slowly; a streaming network can be correct and run forever without a natural stopping point.

Determinism can also be broken if a process branches based on token arrival timing, reads the system clock, uses uncontrolled randomness, or accesses shared state with thread-dependent ordering.

## 8. Analyzing Deadlock and Progress in Cycles

### 8.1. Deadlock from Missing Initial Tokens

As shown above, if all processes in a cycle wait to read before writing and there are no initial tokens, none can start. The fix is to specify a seed or an initializer process that emits the first token.

### 8.2. Deadlock from Read Ordering

A process may read channel A first and then read channel B. If A never receives data, the process cannot proceed to consume data in B. Data in B may keep piling up.

In KPN, sequential read order is part of a process's semantics. If you want to select whichever input is ready, that is a different communication model and requires evaluating its impact on determinism.

### 8.3. Deadlock from Finite Buffers

Ideal KPN assumes unbounded channel capacity, so writes never block. When implemented with bounded queues, two processes in a cycle may both write to full channels and wait, never reaching the read statements that would free space.

Example:

```text
P:
    write(c, a)
    write(c, b)
    x = read(d)

Q:
    write(d, p)
    write(d, q)
    y = read(c)
```

If `c` and `d` can each hold only one token, P and Q can both block on their second writes. This is a deadlock caused by changing the buffer assumption, not necessarily a deadlock of the ideal KPN network.

### 8.4. Unfair Scheduler

A process may always be runnable yet the scheduler never grants it CPU time. The network then fails to progress even without a direct data-wait cycle. Distinguish logic errors from scheduling policies and resource limits.

## 9. Terminating a Network with Feedback

A feedback network is often designed to run indefinitely, such as a controller or telemetry pipeline. When the source is finite, however, termination must be defined.

A simple approach is using an end-of-stream token in the protocol:

```text
Data(3), Data(2), Data(5), End
```

When a process receives `End`, it can:

1. Emit `End` to output so downstream knows the stream has ended.
2. Forward `End` along the feedback edge if the Delay process is waiting for another state.
3. Exit loops in order so no process remains waiting for a token that will never arrive.
4. Flush any final batch or summary result if business logic requires it.

Be careful with cycles: if a process has terminated while another process is still waiting for a feedback token, the thread can hang. The `End` signal must be propagated along the right edges, and every process must have rules to handle it.

In real systems, cancellation, timeouts, and errors must also propagate through the network. If one process fails, upstream/downstream processes must be woken up or canceled; stopping only a single thread can leave other threads waiting forever.

## 10. Java 17 Example: Feedback Network with a Delay Process

The following example simulates the accumulator:

\[
s_k = s_{k-1} + x_k,\quad s_{-1}=0
\]

Processes run on separate threads and communicate via FIFOs. The Delay process emits the seed first and then forwards the new state for the next iteration.

```java
import java.util.concurrent.BlockingQueue;
import java.util.concurrent.LinkedBlockingQueue;

public class FeedbackNetworkDemo {
    record Token(long value, boolean end) {
        static Token data(long value) {
            return new Token(value, false);
        }

        static Token stop() {
            return new Token(0, true);
        }
    }

    public static void main(String[] args) throws InterruptedException {
        BlockingQueue<Token> sourceToProcess =
                new LinkedBlockingQueue<>();
        BlockingQueue<Token> stateToProcess =
                new LinkedBlockingQueue<>();
        BlockingQueue<Token> processToDelay =
                new LinkedBlockingQueue<>();
        BlockingQueue<Token> processToSink =
                new LinkedBlockingQueue<>();

        // Source: emits new values then emits termination signal.
        Thread source = new Thread(() -> {
            try {
                for (long value : new long[]{3, 2, 5, 1}) {
                    sourceToProcess.put(Token.data(value));
                }
                sourceToProcess.put(Token.stop());
            } catch (InterruptedException ex) {
                Thread.currentThread().interrupt();
            }
        }, "source");

        // Delay: emits seed before waiting for feedback from Process.
        Thread delay = new Thread(() -> {
            try {
                stateToProcess.put(Token.data(0)); // Initial token.

                while (true) {
                    Token nextState = processToDelay.take();
                    stateToProcess.put(nextState);

                    if (nextState.end()) {
                        return;
                    }
                }
            } catch (InterruptedException ex) {
                Thread.currentThread().interrupt();
            }
        }, "delay");

        // Process: each iteration reads input and previous state.
        Thread process = new Thread(() -> {
            try {
                while (true) {
                    Token input = sourceToProcess.take();

                    if (input.end()) {
                        processToSink.put(Token.stop());
                        processToDelay.put(Token.stop());
                        return;
                    }

                    Token previous = stateToProcess.take();
                    long current = previous.value() + input.value();

                    processToSink.put(Token.data(current));
                    processToDelay.put(Token.data(current));
                }
            } catch (InterruptedException ex) {
                Thread.currentThread().interrupt();
            }
        }, "accumulator");

        source.start();
        delay.start();
        process.start();

        // Sink: reads results in FIFO order.
        while (true) {
            Token result = processToSink.take();
            if (result.end()) {
                break;
            }
            System.out.println(result.value());
        }

        source.join();
        process.join();
        delay.join();
    }
}
```

Save as `FeedbackNetworkDemo.java`, then run `javac FeedbackNetworkDemo.java` and `java FeedbackNetworkDemo` (Java 17 or higher).

Expected output:

```text
3
5
10
11
```

**Reading the execution flow:**

- Source emits inputs 3, 2, 5, 1, then End.
- Delay writes seed 0 to `stateToProcess` immediately at startup.
- Process reads input 3 and state 0, computes 3, sends the result to Sink, and sends feedback 3.
- Delay reads feedback 3 and forwards it as the state for the next iteration.
- Subsequent iterations compute 5, 10, and 11 respectively.
- When Process receives End, it emits End to Sink and Delay; Delay forwards End to state and terminates.

The queues use `LinkedBlockingQueue` without an explicit capacity, approximating KPN's non-blocking write assumption in a small example. They still use finite JVM memory, so they are **not true infinite channels**. The example also assumes processes encounter no errors other than interrupts; production systems need error propagation, cancellation, timeouts, and thread supervision to prevent hangs when a process stops abnormally.

## 11. Buffers and Throughput in Feedback Networks

In ideal KPN, writes do not block, so a process can keep writing state or output. In real implementations, bounded queues can create backpressure. With cycles, backpressure can propagate around the loop and affect the entire network.

Consider:

- **Initial token count:** sufficient for processes to start in their read order.
- **Tokens circulating in the cycle:** affects concurrency level and progress capability.
- **Capacity per channel:** avoids unbounded memory growth without blocking in the wrong places.
- **Speed of the slowest process:** caps the loop's throughput.
- **Batching:** grouping multiple iterations can increase throughput but increases latency and pending state volume.
- **Observability points:** queue depth, token age, read/write wait times, and completed iterations.

In a feedback loop with sequential dependency of \(s_k\) on \(s_{k-1}\), iterations cannot run fully in parallel if each iteration needs the immediately preceding result. However, other independent branches within the same iteration can still run in parallel. If the algorithm permits computing multiple independent iterations in blocks or using other parallelization techniques, you must prove the transformation preserves semantics.

**Do not blindly increase capacity indefinitely to dodge deadlocks.** Analyze read/write ordering, initial token counts, and the maximum tokens needed for a cycle to keep moving. If buffers must be bounded, you may need to adjust topology, split loops, add storage stages, or design an intentional throttling protocol.

## 12. Distinguishing Feedback State from Cache and Replay

These three concepts may all store data, yet serve different purposes:

| Concept | Purpose | Example |
|---|---|---|
| **Feedback state** | Previous iteration result used as next iteration input | Current running total |
| **Cache** | Reuse already-computed results to avoid recomputing | Customer info cache |
| **Replay log** | Re-emit events for recovery or reprocessing | Broker topic or event log |

Feedback state is part of **computation semantics**: changing the seed or state can change the entire output sequence. A cache is usually a regenerable optimization; a replay log is a historical source that can be replayed. You should not use an expiring cache as the sole source of truth for feedback state that requires accuracy.

In distributed systems, feedback state may require checkpointing or durable storage. Upon recovery, you must restore state alongside the corresponding offset/input progress to avoid pairing iteration \(k\) state with iteration \(k+1\) input, or duplicating side effects.

## 13. Testing Networks with Feedback

A feedback network must be tested for both output values and progress capability.

1. **Test seeds:** run with different initial states to verify outputs match the formula.
2. **Test ordering:** slow down or speed up individual processes, ensuring FIFO and outputs remain unchanged.
3. **Test missing tokens:** intentionally omit the seed in a timeout test to verify deadlock detection.
4. **Test multiple initial tokens:** verify the right policy when an algorithm needs multiple initial state values.
5. **Test termination:** finite inputs must propagate End across waiting processes.
6. **Test failures:** terminate one process and verify others are canceled or notified of errors instead of hanging forever.
7. **Test finite buffers:** shrink capacities to uncover artificial deadlocks from put/take ordering.
8. **Test recovery:** if checkpoints exist, restart at different points and compare final results.

For the accumulator, a basic test verifies that input \([3,2,5,1]\) with seed 0 yields \([3,5,10,11]\). Then vary thread speeds and verify the result sequence remains unchanged.

## 14. Practice Exercise

A KPN network has Source emitting the sequence \(x=[2,4,1,3]\), and Process P computing:

\[
y_k = 2x_k + y_{k-1}
\]

with seed \(y_{-1}=1\). P sends \(y_k\) to output and back via feedback for the next iteration.

**Questions:**

1. Compute the output sequence.
2. Without a seed token, what happens if P reads state before writing feedback?
3. If Delay emits the seed twice while P consumes only one state per iteration, what can happen?
4. If the feedback queue has capacity 1 and the Delay process is slow, where can P block?
5. Why can replacing `read(state)` with "take whichever token is ready" alter determinism?
6. If the input ends after four items, which processes need to receive the End signal?

**Suggested Answers:**

1. \(y_0=2(2)+1=5\); \(y_1=2(4)+5=13\); \(y_2=2(1)+13=15\); \(y_3=2(3)+15=21\). Output is \([5,13,15,21]\).
2. P waits for state, Delay waits for feedback; neither emits the first token so the network deadlocks.
3. The extra token can be consumed out of iteration alignment, causing state to stop matching inputs; the number of initial tokens must match the protocol.
4. P can block on the feedback write if the queue is full; it then cannot proceed to the next iteration. This differs from ideal KPN's non-blocking write.
5. Selecting by readiness timing makes consumption order depend on execution schedules and arrival times rather than the process's fixed read order.
6. Source termination must be sent to P; P must emit End to Sink and notify Delay so Delay does not keep waiting on feedback forever.

### Key Takeaways

**A KPN network with feedback uses the previous iteration's result as data for the next iteration.** Represent cycles using FIFO edges, specify the token-initializing process and state update rules. Initial tokens help break the startup wait cycle, yet do not automatically guarantee the entire network always progresses. In implementation, check read/write ordering, finite buffers, deadlocks, termination signals, errors, and checkpoints to preserve feedback loop semantics.
