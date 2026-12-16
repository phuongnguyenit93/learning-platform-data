# Distinguishing Data Waiting, Deadlock, and Nontermination in Kahn Process Networks

In dataflow programming, a process often can proceed only when the required data is ready. Thus, a worker pausing to wait for data is not automatically an error. However, if all processes wait on each other and there is no remaining way to produce the needed data, the network can fall into a **deadlock**. Another situation is a system that keeps executing yet never reaches the desired terminal state; that is **nontermination**, which can result from infinite processing, non-progressing loops, or a process continuously generating new work.

This lesson belongs to the **Kahn Process Networks** chapter of the **DATAFLOW_PROGRAMMING** module. We use the Kahn Process Network (KPN) model to analyze read/write conditions on FIFO channels, pipeline liveness, scheduling, and buffer effects. These principles are also useful when implementing with Java, **CompletableFuture**, queues, and Reactive Streams.

## 1. How Does a Kahn Process Network Operate?

A Kahn Process Network consists of independent **processes** communicating over **directed FIFO channels**. Each process performs a sequential computation; it reads data from input channels and writes data to output channels.

~~~mermaid
flowchart LR
    S["Source process"] -->|"FIFO channel"| T["Transform process"]
    T -->|"FIFO channel"| F["Filter / route process"]
    F -->|"FIFO channel"| K["Sink process"]
~~~

Key characteristics of the classical KPN model:

- **FIFO-ordered channels:** tokens are read in the order they were written.
- **Blocking read:** if a channel is empty, a process calling read must wait until a token arrives.
- **Non-blocking write in the ideal model:** channels have unbounded capacity, so writing a token does not wait for the consumer to read.
- **Deterministic processes:** given identical input sequences, a process produces identical output sequences; observable network results do not depend on valid execution schedules in the standard model.
- **Concurrent execution:** multiple processes can run in parallel, while channel reads/writes dictate when they can advance.

Ideal KPN uses unbounded channels to model semantics. In real implementations, buffers are typically finite due to finite memory. That introduces the possibility of producers blocking when buffers fill up and can create capacity-induced deadlocks. These two semantics must be kept separate during analysis.

### 1.1. Processes Read Data Sequentially

A process can be described in pseudocode:

~~~text
process Double:
    while true:
        x = input.read()       // blocks if channel is empty
        output.write(2 * x)    // does not block in ideal KPN
~~~

If `input` is empty, `Double` has no data to compute and enters a waiting state. When the producer writes the next token, the process can continue. This waiting state is normal behavior, not a deadlock.

## 2. Three Concepts to Distinguish

| Concept | What Happens? | Can It Recover Automatically on New Input? | Is It Definitely an Error? |
| --- | --- | --- | --- |
| **Data waiting (waiting/blocking)** | A process cannot read yet because its input channel is empty | Yes, if the producer can still write | No |
| **Deadlock** | Processes need data to advance yet no process can generate that data; the network has no valid forward step left | No, without external intervention to break the wait state | Yes, relative to the network's progress goal |
| **Nontermination** | The network continues executing or waiting forever without reaching the expected termination condition | Depends on cause; may still emit outputs | Not necessarily; infinite streams can be the intended design |

The distinction lies in **the possibility of future forward steps** and **the termination condition expected of the system**.

- Data waiting is a local state: this process does not yet have a token.
- Deadlock is a global state: no process can execute a next step to break the current dependency.
- Nontermination is a property of long-term behavior: the system does not reach a terminal state. It may be deadlocked, stuck in an infinite loop, or continuously producing outputs.

Hence, deadlock is often a cause of nontermination, yet **not every nontermination is a deadlock**.

## 3. Data Waiting: Normal State of a Pipeline

Suppose a source emits one token per second, while transform consumes immediately when a token arrives:

~~~mermaid
sequenceDiagram
    participant S as Source
    participant Q as FIFO channel
    participant T as Transform
    S->>Q: token A
    Q->>T: read A
    Note over T: Process A
    Note over Q,T: Channel empty; T waits for next token
    S->>Q: token B
    Q->>T: read B
    Note over T: Continue processing B
~~~

In the interval between token A and token B, Transform blocks on the read operation. This is an **idle wait**: it has nothing to do until the source emits more data.

### 3.1. Conditions for Legitimate Waiting

A waiting state is generally normal if:

1. The channel is empty because the producer has not created the next token yet.
2. The producer is still running, waiting on an external event, or following an explicit emission schedule.
3. The system can advance once the input condition occurs.
4. Wait durations align with application SLAs or timeouts.
5. Other processes can still operate, or the entire network is intentionally idle awaiting external sources.

For example, a sensor-reading pipeline may wait for a sensor to emit the next sample. If the sensor emits every 10 seconds, a process waiting 9 seconds is normal behavior.

### 3.2. Waiting on One Channel Does Not Prove the Entire Network Is Deadlocked

One process may wait on `inputA` while another process handles `inputB`, a source emits heartbeats, or a timer generates data. To conclude deadlock, you must examine all dependencies and whether any external source can change state.

Distinguish among:
- **Waiting:** a single process is blocked.
- **Idle network:** all processes are temporarily inactive, yet an external source can still send data.
- **Deadlocked network:** no forward step can occur under the current model and conditions.

A system with no input data for a long time may be legitimately idle or experiencing a lost source. Timeouts/health checks help differentiate operational status, though a timeout itself is not the mathematical definition of deadlock.

## 4. Deadlock: Every Process Waits for Something That Cannot Appear

Consider two processes A and B:

- A must read a token from channel `B_to_A` before writing a token to `A_to_B`.
- B must read a token from channel `A_to_B` before writing a token to `B_to_A`.
- Initially both channels are empty.

~~~mermaid
flowchart LR
    A["Process A"] -->|"A_to_B: empty"| B["Process B"]
    B -->|"B_to_A: empty"| A
    A -.->|"waiting to read B_to_A"| A
    B -.->|"waiting to read A_to_B"| B
~~~

A waits for a token from B; B waits for a token from A. Neither can execute its first write statement. Without an external source or manual intervention injecting a token into one of the channels, this state is a deadlock.

### 4.1. Wait-Dependency Chains Causing Deadlock

Wait relationships can be represented as a graph:

~~~mermaid
flowchart LR
    A["A waits for token from B"] --> B["B waits for token from C"]
    B --> C["C waits for token from A"]
    C --> A
~~~

A cycle in the wait graph is a signal to investigate. However, **merely seeing a structural cycle in a dataflow graph is not enough to conclude deadlock**. If one channel already holds a token, a process can advance and break the cycle. You must inspect token state, read operation ordering, and data emission capability.

### 4.2. Common Causes

- **Dependency cycle missing initial tokens:** processes in a cycle each wait for data produced by the next process.
- **Wrong read order:** a process reads one channel first while the needed token sits in another channel that the process reads later.
- **Branch that never emits:** a consumer awaits output from a branch that terminated or was skipped.
- **Failure eliminating data emission:** a producer failed yet the consumer keeps waiting for a token.
- **Full finite buffer:** a producer blocks on write while the consumer waits for data from another channel.
- **Resources or locks:** a process has tokens yet cannot acquire a thread, lock, or connection; this is an implementation-layer deadlock, not solely at KPN channels.

### 4.3. Finite-Buffer Deadlock Differs from Ideal KPN Deadlock

Classical KPN assumes unbounded channels, so writes never block due to full buffers. When implemented with finite queues, the following can happen:

~~~mermaid
flowchart LR
    A["A"] -->|"queue X full"| QX["Bounded X"]
    QX --> B["B"]
    B -->|"waiting on queue Y"| QY["Bounded Y"]
    QY --> A
~~~

Suppose both X and Y are full. A tries to write more to X and will only read Y after finishing the write; B tries to write more to Y and will only read X after finishing the write. A cannot write because B has not read X; B cannot write because A has not read Y. Both block on writes, so neither frees any space. This is a **capacity/backpressure deadlock** introduced when realizing finite KPN.

When transitioning from an unbounded to a bounded model, re-verify progress. A schedule valid in the ideal model is not guaranteed to remain valid when buffers are finite.

## 5. Nontermination: The System Never Reaches a Stopping Point

**Nontermination** means a process or network does not reach a desired terminal state. There are several distinct kinds.

### 5.1. Infinite Productive Stream

A source emits data continuously, processes transform it, and a sink keeps receiving:

~~~mermaid
flowchart LR
    S["Sensor source"] --> T["Transform"]
    T --> A["Aggregate"]
    A --> O["Dashboard"]
    O -.->|"continuously updates"| O
~~~

The network does not terminate because the stream is designed to run continuously. Yet it **makes progress** and produces output. This is valid nontermination for a real-time monitoring system.

### 5.2. Livelock: Running Without Advancing Toward the Goal

Livelock is a form of non-progress where components remain active. For example, two processes continuously send "retry" signals to each other, or a router circulates a token around a loop without ever producing final output.

~~~mermaid
flowchart LR
    A["A: retry"] --> B["B: reject and return"]
    B --> A
    B -.-> O["Never reaches desired output"]
~~~

Differences from deadlock:
- Deadlock: processes are blocked, with no runnable actions left.
- Livelock: processes keep running and generating activity, yet achieve no useful progress.
- Infinite productive stream: processes keep running and continuously produce useful output; this may be the intended goal.

### 5.3. Silent Divergence

A process may compute infinitely internally without reading or writing tokens:

~~~text
process Compute:
    x = 0
    while true:
        x = expensiveFunction(x)
        // Reads no input, emits no output, never terminates
~~~

If a process does not block on channels yet burns CPU continuously, it is not a data-waiting deadlock. It is **divergence** or computational nontermination. If the loop makes no useful state change, it may be called livelock or an infinite loop depending on behavior.

### 5.4. Nontermination Due to Missing Stop Condition

A finite-processing pipeline that fails to emit a completion signal, close channels, or terminate workers may wait forever at the sink. This can be a termination protocol bug, distinct from a data-cycle deadlock.

For example, a source finishes reading a file yet forgets to emit `EndOfInput`; downstream keeps waiting for new tokens. If the system uses an end marker or completion signal, it must be propagated and handled consistently on every branch.

## 6. Diagnostic Table: Waiting, Deadlock, or Nontermination?

| Observation | Legitimate Data Waiting | Deadlock | Nontermination / Livelock |
| --- | --- | --- | --- |
| Process blocked on read? | Possibly | Typically yes for all involved processes | Not necessarily |
| Will a process produce future tokens/inputs? | Possibly | None in the current state | Possibly |
| Next action available? | Yes, when tokens arrive | No | Possibly continuously |
| CPU usage | Usually low | Usually low | May be high or low |
| Useful output | May be temporarily paused | No progressing output left | May or may not exist |
| Action to take | Wait, check source and timeouts | Find wait cycles, missing tokens, producer failures | Find loops, stop conditions, progress, and outputs |
| Could this be correct behavior? | Yes | Usually no for the current goal | Yes, if an infinite stream is intended |

Do not conclude solely from CPU usage:
- Low CPU can be idle waiting for data, deadlock, or I/O waiting.
- High CPU can be valid computation, livelock, or an infinite loop.
- A lock-based deadlock can happen even while channels still hold tokens.

### 6.1. Diagnostic Decision Tree

~~~mermaid
flowchart TD
    A["Pipeline not producing expected output"] --> B{"Are processes running or emitting tokens?"}
    B -->|"Yes"| C{"Is there useful progress?"}
    C -->|"Yes"| D["Processing / stream continuing"]
    C -->|"No"| E["Investigate livelock or infinite loop"]
    B -->|"No"| F{"Are processes blocked waiting for input?"}
    F -->|"No"| G["Check completion, scheduler, errors, or resources"]
    F -->|"Yes"| H{"Can producers still generate tokens?"}
    H -->|"Yes"| I["Legitimate waiting / idle or slow source"]
    H -->|"No"| J["Investigate deadlock or terminated producer"]
~~~

This decision tree guides investigation, not an automated prover. In particular, determining "can producers still generate tokens" requires checking source states, timers, message brokers, external inputs, and operational failures.

## 7. KPN Example: Normal Data Waiting

Consider a source and transform:

~~~text
Source:
    write(10)
    wait 1 second
    write(20)
    wait 1 second
    write(30)
    close output

Double:
    while input has next token:
        x = input.read()
        output.write(2 * x)

Sink:
    while output has next token:
        print(output.read())
~~~

While the source waits one second between emissions, `Double` may block on `input.read()`. This is normal waiting. When the source writes the next token, `Double` resumes and `Sink` receives the output.

If the source closes the channel properly and downstream receives the termination signal, processes can finish cleanly. In a real KPN, how channel closure is represented depends on the runtime; the classical token model does not mandate a specific sentinel value.

## 8. KPN Example: Deadlock from Missing Initial Tokens

Consider two sequential processes:

~~~text
Process A:
    x = read(B_to_A)
    write(A_to_B, x + 1)

Process B:
    y = read(A_to_B)
    write(B_to_A, y + 1)
~~~

Initially both channels are empty. A blocks at `read(B_to_A)`. B blocks at `read(A_to_B)`. Neither process can reach its `write` statement. No external source injects tokens. This is a deadlock.

### 8.1. How to Fix

One approach is supplying an initial token to one channel:

~~~text
Initial state:
    B_to_A = [0]
    A_to_B = []

A reads 0 -> writes 1 to A_to_B
B reads 1 -> writes 2 to B_to_A
A reads 2 -> writes 3 to A_to_B
...
~~~

The network can now progress indefinitely and generate tokens. Still, it remains **nonterminating** without a stop condition; that may be the desired behavior of a feedback loop. If finite processing is the goal, add a stop condition or termination signal.

Another solution is changing operation order or designing an initializer process so one side emits a token before reading. Any fix must match business semantics; never add dummy tokens arbitrarily if they do not represent valid state.

## 9. Java Example: `BlockingQueue` Simulating a KPN Channel

Java's `BlockingQueue` illustrates processes blocking on read when a queue is empty. To stay close to ideal KPN, the example uses `LinkedBlockingQueue` without setting a capacity, so writes do not block from a full buffer (though process memory limits or resource errors can still occur).

~~~java
import java.util.concurrent.BlockingQueue;
import java.util.concurrent.LinkedBlockingQueue;

public class KpnWaitingExample {
    private static final int END = Integer.MIN_VALUE;

    public static void main(String[] args) throws InterruptedException {
        BlockingQueue<Integer> input = new LinkedBlockingQueue<>();
        BlockingQueue<Integer> output = new LinkedBlockingQueue<>();

        Thread transform = new Thread(() -> {
            try {
                while (true) {
                    int value = input.take(); // blocks if input is empty
                    if (value == END) {
                        output.put(END);
                        return;
                    }
                    output.put(value * 2);
                }
            } catch (InterruptedException e) {
                Thread.currentThread().interrupt();
            }
        });

        Thread sink = new Thread(() -> {
            try {
                while (true) {
                    int value = output.take();
                    if (value == END) {
                        return;
                    }
                    System.out.println("Output: " + value);
                }
            } catch (InterruptedException e) {
                Thread.currentThread().interrupt();
            }
        });

        transform.start();
        sink.start();

        // Transform may currently be waiting at input.take().
        input.put(10);
        input.put(20);
        input.put(30);
        input.put(END);

        transform.join();
        sink.join();
    }
}
~~~

Output:

~~~text
Output: 20
Output: 40
Output: 60
~~~

`input.take()` blocks when no token is available, while the producer can still write subsequent tokens. The `END` marker is only this example's termination convention; in real applications, use a message type distinguishing data from completion to avoid sentinel collisions with business values.

### 9.1. Illustrating Deadlock with Two Processes

The following example intentionally creates two empty queues and two threads that both read before writing:

~~~java
import java.util.concurrent.BlockingQueue;
import java.util.concurrent.LinkedBlockingQueue;

public class KpnDeadlockExample {
    public static void main(String[] args) throws InterruptedException {
        BlockingQueue<Integer> aToB = new LinkedBlockingQueue<>();
        BlockingQueue<Integer> bToA = new LinkedBlockingQueue<>();

        Thread a = new Thread(() -> {
            try {
                int value = bToA.take(); // no initial token
                aToB.put(value + 1);
            } catch (InterruptedException e) {
                Thread.currentThread().interrupt();
            }
        });

        Thread b = new Thread(() -> {
            try {
                int value = aToB.take(); // no initial token
                bToA.put(value + 1);
            } catch (InterruptedException e) {
                Thread.currentThread().interrupt();
            }
        });

        a.start();
        b.start();

        a.join();
        b.join(); // main also waits forever without intervention
    }
}
~~~

Both threads remain waiting because of `take()` on empty queues. Neither thread can write the first token. The program only exits upon external intervention such as an interrupt, or by fixing the protocol to supply an initial token. This example intentionally omits timeouts to demonstrate deadlock; **do not run it directly inside a critical process**.

## 10. Nontermination and Liveness in Real Systems

To analyze a system, distinguish two properties:

- **Safety:** bad things never happen, e.g., never mispairing tokens or emitting results violating the contract.
- **Liveness:** good things eventually happen, e.g., every valid order is eventually processed or every task finishes within bounds.

A pipeline can preserve safety yet lose liveness: it produces no wrong data, yet some events wait forever. Conversely, a pipeline can always emit output yet violate safety if it joins on the wrong keys.

### 10.1. Forms of Nontermination

| Form | Behavior | Example |
| --- | --- | --- |
| Infinite productive execution | Keeps processing and emitting useful output | Sensor stream running indefinitely |
| Livelock | Activity occurs without advancing toward the goal | Two nodes retrying/bouncing a token back and forth |
| Silent divergence | A process computes forever without reading/writing | Infinite CPU loop |
| Waiting forever | Process waits for a condition that never arrives | Waiting on a lost completion marker |
| Deadlock | All needed steps are locked by wait dependencies | A waits for B, B waits for A |
| Resource starvation | A process is repeatedly denied resources | Scheduler always prioritizes other tasks |

Deadlock is one case of non-progress; starvation can also prevent part of a network from ever advancing even while other parts remain active. They require different diagnostic approaches.

### 10.2. Liveness Requires Environmental Assumptions

A process waiting for a token can only be guaranteed to resume if the producer is guaranteed to emit a token, the scheduler is guaranteed to grant CPU, and required resources remain available. These are commonly called fairness assumptions or environmental assumptions.

For example:
- Scheduler never picks process A even though A is always ready: starvation.
- Producer disconnects while the system keeps waiting for a token: waiting forever.
- Two processes mutually wait for each other's tokens: deadlock.
- Source emits continuously, sink processes continuously: productive nontermination.

Therefore, graph structure alone cannot always prove liveness. Process rules, data sources, and the scheduler must all be considered.

## 11. Distinguishing Data Deadlocks from Resource Deadlocks

In implementations, a process can block for many reasons. Identify the exact object it is waiting on:

| Waiting On | Example | Investigation Direction |
| --- | --- | --- |
| Token on input channel | `take()` on empty queue | Producer, initial tokens, read ordering |
| Space on output channel | `put()` on full bounded queue | Consumer, buffer, backpressure |
| Lock / monitor | Waiting for mutex held by another process | Lock ownership, lock ordering |
| Future / task | Uncompleted `future.join()` | Dependency graph, executor starvation |
| Thread / worker | Task ready yet unscheduled | Pool size, queue, fairness |
| I/O or external response | Waiting on database/API | Timeouts, connection pool, retries |

A deadlock via `Future.join()` in a small executor can happen even without a logical cycle in the dependency graph: all worker threads block waiting for child futures queued in the same pool with no free threads left to run them. This is a **thread-pool starvation deadlock**.

### 11.1. Example of Executor Starvation

Suppose a single thread runs a parent task. The parent task submits a child task to the same executor and calls `join()`:

~~~java
ExecutorService pool = Executors.newSingleThreadExecutor();

CompletableFuture<Integer> parent = CompletableFuture.supplyAsync(() -> {
    CompletableFuture<Integer> child =
        CompletableFuture.supplyAsync(() -> 42, pool);
    return child.join(); // parent holds the only thread and waits for child
}, pool);
~~~

The parent task occupies the sole worker while waiting for the child. The child sits in the queue unable to run because no worker is free. This is a classic example of starvation from blocking waits inside an executor. It can be fixed using asynchronous composition instead of blocking:

~~~java
CompletableFuture<Integer> parent =
    CompletableFuture.supplyAsync(() -> "start", pool)
        .thenCompose(ignored ->
            CompletableFuture.supplyAsync(() -> 42, pool)
        );
~~~

The fix does not force the parent worker to hold a thread while waiting for the child's result. In real applications, executor management, exceptions, and cancellation still need proper handling.

## 12. Finite Buffers, Backpressure, and Progress

Ideal KPN uses unbounded FIFOs. Real systems must bound memory. When a buffer is full, producers can block on writes; when a buffer is empty, consumers block on reads.

~~~mermaid
flowchart LR
    P["Producer"] --> Q["Bounded queue"]
    Q --> C["Consumer"]
    Q -.->|"full: producer waits"| P
    C -.->|"empty: consumer waits"| Q
~~~

Backpressure is a throttling mechanism preventing producers from outrunning downstream consumption capacity. It helps avoid unbounded memory growth, yet requires careful design:

- Bound capacities and define who blocks when full.
- Avoid cycles where each process holds one resource/buffer while waiting for another.
- Do not block coordinator threads while waiting on dependent futures in the same pool.
- Set timeouts and cancellation for external I/O.
- Monitor queue depth, read/write block durations, in-flight tasks, and token progress.
- Choose drop/reject/coalesce only when business semantics permit data loss.

**A large buffer does not fix a logical deadlock.** It may delay when the buffer fills, yet if a read cycle lacks an initial token, increasing capacity will not conjure the token processes are waiting for.

### 12.1. Read-Order Deadlocks and Design Approaches

Suppose a process needs tokens from A and B. If the API forces reading A first, it may block even when B already has tokens. If token A can only be generated after the process consumes B, a circular dependency from read ordering can arise.

Several design approaches:
- Restructure processes to avoid circular dependencies.
- Ensure initial tokens for feedback loops.
- Use synchronization/merge primitives matching semantics rather than arbitrarily choosing streams via non-blocking polling.
- Split processes into smaller actors with explicit input/output contracts.
- If using finite buffers, verify required capacities for the execution schedule.

In standard KPN, a process reads sequentially per program order; you cannot arbitrarily use a "try reading whichever channel has data" operation without changing the semantic model.

## 13. Diagnosing from Telemetry and Traces

When a pipeline stops producing output, gather data before drawing conclusions:

1. **Process state:** which processes are running, blocked-read, blocked-write, failed, or canceled?
2. **Channel state:** which queues are empty/full, token counts in/out, age of oldest pending token?
3. **Dependencies:** which channel is each process waiting on, and is the corresponding producer alive?
4. **Scheduler:** are workers idle, or is some task monopolizing the pool?
5. **Progress:** are output counters increasing over time?
6. **Time:** do read/write block durations exceed SLAs?
7. **Errors:** did a producer or consumer fail while downstream kept waiting?
8. **Resources:** are locks, connection pools, memory, CPU, or threads exhausted?

A simple observability table:

| Metric | Meaning |
| --- | --- |
| `process_blocked_read_total` | Number of times a process had to wait for input |
| `process_blocked_write_total` | Number of times a process had to wait for output capacity |
| `channel_queue_depth` | Number of tokens currently waiting |
| `channel_oldest_token_age` | Age of the oldest token in the buffer |
| `process_last_progress_timestamp` | Timestamp of the last useful read/write by the process |
| `task_in_flight` | Number of tasks executing or awaiting results |
| `output_rate` | Data emission rate |
| `dead_letter_total` | Number of quarantined events |

Metric names are suggestions only. Avoid attaching `orderId` or very high-cardinality keys as metric labels; use structured logs or traces to track individual events.

### 13.1. Investigation Questions in Order

- Is any process still producing tokens?
- Which channel is the waiting process reading from?
- Is that channel's producer running, completed, or failed?
- Is there a wait cycle among processes?
- Is a buffer full, blocking a producer?
- Does a worker pool contain tasks waiting on their own subtasks?
- Is there useful output, or only retries/loops?
- Does the system have an explicit termination condition, and is the completion signal propagated to the sink?

## 14. Practice: Classifying Scenarios

| Scenario | Appropriate Classification | Reason |
| --- | --- | --- |
| Consumer waits 1 second; source emits a token every second | Normal waiting | Producer will generate the next input |
| A waits for B, B waits for A, both channels empty with no external source | Deadlock | Neither process can create the first token |
| Sensor stream emits samples continuously; dashboard updates continuously | Productive nontermination | Does not terminate yet makes useful progress |
| Two workers keep resending the same message without completing work | Livelock | Activity occurs without reaching the goal |
| A `while(true)` loop computes without reading/writing | Silent divergence | Process runs forever without advancing dataflow |
| Source finished without sending completion marker; sink waits forever | Waiting forever / termination protocol bug | Downstream does not know input ended |
| All pool workers block in `join()`; child futures wait in queue | Thread-pool starvation deadlock | No workers left to run child tasks |
| Producer blocks on full bounded queue; consumer waits for a token on another cyclic queue | Bounded-buffer deadlock | Circular wait on resources/buffers |

## 15. Self-Practice Exercises

**Exercise 1 — Waiting or Deadlock?**

Process `Normalize` waits for input from `Source`. `Source` is reading a slow network file, remains active, and has a 30-second timeout. Can you conclude deadlock?

*Hint:* Not yet. This may be legitimate waiting. Monitor source progress, wait time, and timeout; if source fails without reporting an error/closing the channel, downstream may wait indefinitely.

**Exercise 2 — Missing Initial Tokens**

A reads `B_to_A` then writes `A_to_B`. B reads `A_to_B` then writes `B_to_A`. Both queues are empty. What condition makes this a deadlock?

*Hint:* No process or external actor can write a token to either queue; both A and B block on reads and have no remaining forward step.

**Exercise 3 — Is Nontermination a Bug?**

A KPN reads sensor events and emits alerts for as long as the device operates. The program never terminates on its own. Is this a bug?

*Hint:* Not necessarily. This is an infinite stream with useful output; a controlled stop mechanism is needed upon shutdown or when the source ends.

**Exercise 4 — Livelock or Productive Stream?**

Two processes keep passing a `RETRY` token back and forth without changing payload or producing results. How should this be classified?

*Hint:* Livelock: there is activity and token movement, yet no business progress is achieved.

**Exercise 5 — Can Buffers Resolve an Empty-Read Cycle?**

Increasing the capacity of both queues in the "A waits for B, B waits for A" example from 10 to 10,000. Does that resolve the initial deadlock?

*Hint:* No. Both queues remain empty and neither side can write the first token. Initial tokens or a dependency change is required.

**Exercise 6 — Executor Starvation**

A thread pool has one worker. A parent task runs on the worker, submits a child task to the same pool, and calls `join()`. Why can't the child task run?

*Hint:* The parent task holds the sole worker while waiting; the child task just sits in the queue. Use asynchronous composition like `thenCompose` instead of blocking `join()` inside a worker.

**Exercise 7 — Choosing Metrics**

A pipeline's output stops growing. Name at least four pieces of information to observe before concluding deadlock.

*Hint:* Process state, channel queue depth, blocked read/write durations, producer health, worker availability, last progress timestamp, errors, and output rate.

## Conclusion

**Data waiting** is a normal state when a process does not yet have tokens and the producer can still generate data. **Deadlock** occurs when wait dependencies create a state with no available forward step; cycles in a graph are merely a sign to inspect tokens and read order. **Nontermination** is failing to reach a termination condition, which can be a useful infinite stream, livelock, silent divergence, starvation, or deadlock.

When building a Kahn Process Network, define initial tokens, read/write rules, source lifecycles, termination signals, buffer capacities, and scheduler fairness. When implementing with queues, futures, or Reactive Streams, observe accurately whether a process is waiting for **data, space, a resource, or another task**. Accurate classification prevents mistaking valid waiting for a bug, while catching deadlocks and nontermination before they stall the pipeline.
