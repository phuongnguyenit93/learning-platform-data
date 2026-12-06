# Running getDelegatedTask Work with Non-Blocking I/O

## 1. Context and objectives

`SSLEngine` processes TLS in an application-driven model. The application calls `wrap()` to generate outbound TLS bytes, calls `unwrap()` to decrypt inbound TLS bytes, and manages sockets, buffers, and handshake progress itself.

During certain handshake steps, the engine needs to perform work that should not run on the I/O thread, such as checking certificate chains, calling a trust manager or key manager, or provider cryptography and policy processing. `SSLEngine.getDelegatedTask()` provides `Runnable`s that the application must execute when the handshake status is `NEED_TASK`.

If the application runs delegated tasks directly on the thread driving the `Selector`, a slow task can stall processing for all other connections on the event loop. A non-blocking model typically dispatches tasks to a worker executor, pauses `wrap()/unwrap()` operations on that engine, and wakes up the selector when tasks complete.

This lesson focuses on the `SSLEngine` API available since Java 5 and how to coordinate it with `SocketChannel`, `Selector`, and `ExecutorService`. The principle of separating TLS work from the event loop remains useful in modern Java; production systems need to run on maintained JDKs and configure TLS per current policy.

After this lesson, you can:

- Recognize `NEED_TASK` and retrieve tasks with `getDelegatedTask()`.
- Execute tasks on worker threads instead of blocking the selector thread.
- Wait for all delegated tasks to finish before calling `wrap()/unwrap()` again.
- Use a completion queue and `Selector.wakeup()` to return control to the event loop.
- Coordinate `NEED_WRAP`, `NEED_UNWRAP`, `NEED_TASK`, and non-blocking I/O.
- Retain unsent network bytes while tasks are running.
- Manage bounded executors, task failures, timeouts, and backpressure.
- Ensure a single connection never has multiple threads operating on the engine concurrently.

## 2. HandshakeStatus and delegated tasks

After each call to `wrap()` or `unwrap()`, the `SSLEngineResult` provides:

- `getStatus()`: buffer processing status, such as `OK`, `BUFFER_UNDERFLOW`, `BUFFER_OVERFLOW`, or `CLOSED`.
- `getHandshakeStatus()`: next handshake step needing application coordination.
- `bytesConsumed()`: number of source bytes consumed.
- `bytesProduced()`: number of destination bytes produced.

Handshake statuses present in the Java 5 API:

| Status | Meaning and action |
| --- | --- |
| `NEED_WRAP` | Call `wrap()` to generate TLS handshake bytes then send over socket. |
| `NEED_UNWRAP` | Wait for network input and call `unwrap()` when data arrives. |
| `NEED_TASK` | Retrieve and execute delegated tasks before calling `wrap()/unwrap()` again. |
| `FINISHED` | Handshake just completed; this status is reported in the wrap/unwrap result. |
| `NOT_HANDSHAKING` | Engine is not currently in a handshake step; can process application data per connection state. |

`FINISHED` is a transient status observed in `SSLEngineResult` when an operation just completed the handshake; you should not expect `engine.getHandshakeStatus()` to always return FINISHED. After completion, calling the engine status getter typically indicates `NOT_HANDSHAKING`.

`NEED_TASK` means the application must retrieve the tasks delegated by the engine and run them. Do not make further `wrap()` or `unwrap()` calls on the same engine until the required tasks have finished running. Simply retrieving tasks without running them will prevent the handshake from progressing.

## 3. What does getDelegatedTask return?

Signature:

~~~java
public abstract Runnable getDelegatedTask()
~~~

Each call may return one task or `null` when no more tasks are provided at that moment. When the engine reports `NEED_TASK`, the application typically fetches sequentially until receiving `null`:

~~~java
List<Runnable> tasks = new ArrayList<Runnable>();
Runnable task;

while ((task = engine.getDelegatedTask()) != null) {
    tasks.add(task);
}
~~~

Tasks are work created by the TLS provider; the application does not need to know internal details. They may perform certificate checks, trust decisions, or key-related operations. Do not replace tasks with custom logic and do not skip them.

If the status is `NEED_TASK` yet no tasks can be retrieved, do not loop infinitely or keep calling wrap/unwrap to try your luck. Record the abnormal state, inspect the provider/runtime, and terminate the connection per security policy.

## 4. Why not run delegated tasks on the selector thread?

A selector thread is usually responsible for many connections. If that thread runs a task that may wait on I/O, access a slow certificate store, or perform time-consuming computations, all other keys on the event loop are delayed.

~~~text
Không nên:

Selector thread
  ├─ xử lý connection A
  ├─ chạy delegated task A (chậm)
  │      |
  │      +-- event loop bị chặn
  ├─ không xử lý connection B
  └─ không xử lý connection C

Nên:

Selector thread                 Worker executor
  ├─ lấy delegated task A  ----> chạy task A
  ├─ tiếp tục connection B       |
  ├─ tiếp tục connection C       |
  └─ nhận completion <---------- task A hoàn tất
      và tiếp tục engine A
~~~

The coordinating thread should perform short operations: fetching tasks, updating connection state, managing interest ops, and processing completions. Worker threads run delegated tasks; then notify the result back to the selector thread.

Do not call `Future.get()` or `Thread.join()` on the selector thread to wait for tasks. Synchronous waiting turns non-blocking I/O into a blocking flow.

## 5. Per-connection state model

A non-blocking TLS connection typically holds:

| State | Meaning |
| --- | --- |
| `engine` | The connection's dedicated SSLEngine. |
| `netIn` | TLS bytes read from socket, awaiting unwrap or remaining after underflow. |
| `netOut` | Generated TLS bytes, awaiting socket send completion. |
| `appIn` / `appOut` | Inbound and outbound plaintext. |
| `delegatedTaskPending` | A worker is currently executing tasks; wrap/unwrap must not be called yet. |
| `closed` | Connection has ended or been removed from the event loop. |
| `SelectionKey` | Current interest ops of the channel. |

Each engine and set of buffers belongs to one connection. Typically the selector thread is the sole owner of the engine and buffers; workers only execute the delegated Runnables provided by the engine. While a worker executes tasks, the selector thread does not invoke further engine methods for that connection.

## 6. Fetching all tasks and handing off to a worker executor

The example below illustrates the coordination part. `Connection`, `failConnection()`, and selector management methods are application components:

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.RejectedExecutionException;

public void dispatchDelegatedTasks(final Connection connection) {
    final List<Runnable> tasks = new ArrayList<Runnable>();
    Runnable task;

    while ((task = connection.engine.getDelegatedTask()) != null) {
        tasks.add(task);
    }

    if (tasks.isEmpty()) {
        failConnection(connection,
                new IllegalStateException("NEED_TASK without delegated task"));
        return;
    }

    connection.delegatedTaskPending = true;
    updateInterestOps(connection);

    try {
        taskExecutor.execute(new Runnable() {
            public void run() {
                Throwable failure = null;
                try {
                    for (int i = 0; i < tasks.size(); i++) {
                        tasks.get(i).run();
                    }
                } catch (RuntimeException e) {
                    failure = e;
                } catch (Error e) {
                    failure = e;
                } finally {
                    completions.offer(
                            new TaskCompletion(connection, failure));
                    selector.wakeup();
                }

                if (failure instanceof Error) {
                    throw (Error) failure;
                }
            }
        });
    } catch (RejectedExecutionException e) {
        connection.delegatedTaskPending = false;
        failConnection(connection, e);
    }
}
~~~

Meaning:

1. The selector thread fetches all currently available tasks using `getDelegatedTask()`.
2. Marks the connection as awaiting tasks so the event loop does not make further wrap/unwrap calls.
3. One worker job runs the tasks sequentially in the order retrieved; each connection has only one task job processing at this time.
4. In `finally`, the worker places a completion into the queue and calls `selector.wakeup()`.
5. If the executor rejects the work, the connection enters the error branch immediately on the selector thread.

Running tasks from the same dispatch batch sequentially is a conservative choice that keeps order and lifecycle easy to control. Other connections can still use other workers in parallel.

The snippet assumes the following classes and fields are declared by the application: `Connection.engine`, `Connection.delegatedTaskPending`, `taskExecutor`, `completions`, `selector`, `updateInterestOps()`, and `failConnection()`. Workers do not modify the connection's `SelectionKey` or buffers.

## 7. Completion queue and Selector.wakeup()

Workers should not drive the event loop themselves or call subsequent TLS operations. They only send results back to a thread-safe queue:

~~~java
import java.util.concurrent.ConcurrentLinkedQueue;

private final ConcurrentLinkedQueue<TaskCompletion> completions =
        new ConcurrentLinkedQueue<TaskCompletion>();

private static final class TaskCompletion {
    final Connection connection;
    final Throwable failure;

    TaskCompletion(Connection connection, Throwable failure) {
        this.connection = connection;
        this.failure = failure;
    }
}
~~~

The selector thread polls completions and resumes processing:

~~~java
private void processTaskCompletions() {
    TaskCompletion completion;
    while ((completion = completions.poll()) != null) {
        Connection connection = completion.connection;

        if (connection.closed) {
            continue;
        }

        connection.delegatedTaskPending = false;

        if (completion.failure != null) {
            failConnection(connection, completion.failure);
            continue;
        }

        // Chỉ selector thread tiếp tục gọi engine và cập nhật key.
        driveConnection(connection);
    }
}
~~~

`ConcurrentLinkedQueue` and `Selector.wakeup()` have existed since Java 5. The queue passes results from worker to selector; `wakeup()` causes a waiting selector to wake up so the queue is processed promptly.

Workers only push completions to the queue. Do not modify `SelectionKey.interestOps()`, do not call `wrap()/unwrap()`, and do not directly touch connection buffers. This approach keeps connection state ownership on one thread.

In an application, a connection might close while tasks are still running. Completion processing needs to check whether the connection is closed or verify a connection session generation/token to discard stale results; never resurrect a connection that has already been torn down.

## 8. Coordinating interest ops while tasks are running

With non-blocking `SocketChannel`:

- `OP_READ` indicates the channel can read network data.
- `OP_WRITE` indicates the channel can write pending data.

While delegated tasks are running, the engine must not be called further. `OP_READ` can be temporarily removed so the selector does not continuously report data the application cannot yet unwrap. However, if `netOut` already holds TLS bytes produced from a prior operation, sending those bytes can still continue; socket write operations do not invoke the engine.

Interest ops rules:

| Condition | Interest ops to maintain |
| --- | --- |
| Waiting for delegated task, `netOut` has bytes | Keep `OP_WRITE`; remove `OP_READ` while waiting for task. |
| Waiting for delegated task, `netOut` empty | Temporarily remove both `OP_READ` and `OP_WRITE`; worker will wake selector when done. |
| Engine needs `NEED_UNWRAP` | Enable `OP_READ`. |
| TLS bytes waiting to be sent in `netOut` | Enable `OP_WRITE`. |
| No data waiting to be sent | Disable `OP_WRITE` to avoid busy loops. |
| Handshake complete and connection receiving application data | Enable `OP_READ` per application read state. |

Do not keep `OP_WRITE` enabled continuously just because the channel is usually writable. If no bytes are waiting to be sent, the selector can return immediately over and over and burn CPU.

### 8.1. Event loop skeleton

The snippet below shows where completions and selected keys are processed. `readNetIn()`, `flushNetOut()`, `driveConnection()`, and `processTaskCompletions()` are the steps described in other sections:

~~~java
while (running) {
    selector.select();
    processTaskCompletions();

    Iterator<SelectionKey> iterator =
            selector.selectedKeys().iterator();
    while (iterator.hasNext()) {
        SelectionKey key = iterator.next();
        iterator.remove();

        if (!key.isValid()) {
            continue;
        }

        Connection connection = (Connection) key.attachment();
        if (connection.closed) {
            continue;
        }

        if (connection.delegatedTaskPending) {
            // Chỉ flush TLS bytes đã tạo trước đó; không gọi engine.
            if (key.isWritable()) {
                flushNetOut(connection);
            }
            continue;
        }

        if (key.isReadable()) {
            readNetIn(connection);
        }

        if (!connection.closed && key.isValid()
                && key.isWritable()) {
            flushNetOut(connection);
        }

        if (!connection.closed && !connection.delegatedTaskPending) {
            driveConnection(connection);
        }
    }
}
~~~

When `readNetIn()` or `driveConnection()` encounters `NEED_TASK`, they call `dispatchDelegatedTasks()` and set the pending flag. The end of the loop therefore refrains from continuing to call the engine. When the worker finishes, `Selector.wakeup()` causes `select()` to return; completions are processed before subsequent keys.

This snippet is a coordination skeleton, not a complete TLS server. The application still must handle channel registration, connect/accept, EOF, close_notify, buffer underflow/overflow, handshake deadlines, and the application protocol parser.

## 9. Non-blocking handshake lifecycle

The application typically calls `engine.beginHandshake()` when initiating an active handshake, then drives based on `engine.getHandshakeStatus()` and the status returned by each operation.

| Handshake status | Event loop action |
| --- | --- |
| `NEED_WRAP` | If `netOut` currently has data, send it first. When buffer is empty, call wrap with an empty plaintext buffer to generate handshake bytes. |
| `NEED_UNWRAP` | If `netIn` has data, call unwrap; if data is lacking, register `OP_READ` and wait on socket. |
| `NEED_TASK` | Retrieve delegated tasks, offload to executor, and pause wrap/unwrap for that engine. |
| `NOT_HANDSHAKING` | Handshake currently requires no control steps; handle application data per protocol. |

`FINISHED` is recognized through `SSLEngineResult.getHandshakeStatus()` of the operation that just completed the handshake. Afterward, the event loop updates connection state and can transition to application data.

### 9.1. NEED_WRAP: generating TLS bytes then sending

The handshake may need the engine to send data even when the application has no plaintext:

~~~java
ByteBuffer empty = ByteBuffer.allocate(0);
SSLEngineResult result = engine.wrap(empty, netOut);
~~~

`netOut` receives TLS bytes. Flip the buffer so the socket can read and register `OP_WRITE` if not yet fully sent. If the result reports `NEED_TASK`, tasks can be dispatched right after recording the output; while the worker runs, the event loop is still allowed to flush previously generated TLS bytes without calling wrap/unwrap again.

### 9.2. NEED_UNWRAP: waiting for TLS bytes from peer

If `netIn` currently has data, flip and call unwrap. When the result is `BUFFER_UNDERFLOW`, compact to retain incomplete record bytes and wait for `OP_READ`. When the socket reads more, append new data into the free space and unwrap again.

If unwrap produces plaintext, pass the data to the application parser; if the result transitions to `NEED_TASK`, pause engine operations and dispatch tasks. Do not assume every unwrap call produces application data; handshake messages and alerts also travel through network buffers.

### 9.3. NEED_TASK: pausing engine until completion

When status or result reports `NEED_TASK`:

1. Fetch tasks until `getDelegatedTask()` returns null.
2. Mark `delegatedTaskPending`.
3. Do not invoke further `wrap()/unwrap()` on this engine.
4. Worker runs tasks and sends completion back to queue.
5. Selector wakes up, receives completion, checks errors, and clears pending flag.
6. Re-read `engine.getHandshakeStatus()` and resume the state machine.

Do not assume tasks complete immediately or always succeed. Completing delegated tasks only allows the engine to continue; the handshake may still require additional network I/O or further tasks.

## 10. Not losing netOut when tasks are dispatched

A wrap/unwrap result may have already produced TLS bytes before the event loop sees the status requiring delegated tasks. Those already produced bytes still must be sent in exact order.

While tasks are running:

- Do not call wrap again to write into `netOut`.
- Do not clear or overwrite the buffer containing unsent TLS bytes.
- Can continue flushing `netOut` via socket write.
- If the socket writes only partially, keep the remainder and maintain `OP_WRITE`.
- After tasks finish, only resume the engine once previous output data has been properly managed.

Non-blocking flush example:

~~~java
private void flushNetOut(Connection connection) throws IOException {
    ByteBuffer netOut = connection.netOut;

    while (netOut.hasRemaining()) {
        int written = connection.channel.write(netOut);
        if (written == 0) {
            break;
        }
    }

    if (netOut.hasRemaining()) {
        enableWriteInterest(connection);
    } else {
        netOut.clear();
        disableWriteInterest(connection);
    }
}
~~~

The snippet assumes `netOut` is in read mode after having been flipped. When completely sent, clear puts the buffer back into write mode for the next wrap call. If bytes remain, stay in read mode and wait for a writable event; do not clear the buffer.

If a design uses `compact()` after flush instead of `clear()`, ensure the buffer is in the right mode and no unsent bytes remain. Choose one consistent convention across the entire event loop.

## 11. Bounded executor and backpressure

Do not use an unbounded executor for delegated tasks from untrusted connections. An attacker could open many concurrent handshakes, causing the queue to bloat or exhausting all workers.

Java 5 already includes `ThreadPoolExecutor` and `ArrayBlockingQueue`:

~~~java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;

ThreadPoolExecutor taskExecutor = new ThreadPoolExecutor(
        2,                  // core pool size
        8,                  // maximum pool size
        60L,
        TimeUnit.SECONDS,
        new ArrayBlockingQueue<Runnable>(128));
~~~

A bounded queue gives the application a load-control point. Real configuration should be based on connection count, certificate validation time, CPU, trust/key manager I/O, and resource budget.

With the default `AbortPolicy`, the executor throws `RejectedExecutionException` when it cannot accept more work. Do not run rejected tasks immediately on the selector thread as a fallback because doing so recreates the blocking problem. You can reject the handshake/terminate the connection or apply admission control before accepting new connections.

Do not assume `Executors.newFixedThreadPool()` is always appropriate for untrusted loads; that factory uses an unbounded queue. Choose an executor with a bounded queue and monitor running tasks, queue depth, rejections, and completion duration.

## 12. Delegated task failures and handshake timeouts

Errors that need handling:

| Situation | Handling direction |
| --- | --- |
| Task throws RuntimeException | Pass error back to selector via completion and close connection per policy. |
| Task throws Error | Record completion in finally; do not continue using an engine in an uncertain state. |
| Executor rejects task | Do not block selector; fail connection or reject new handshake. |
| Task runs too long | Apply handshake deadline and worker limits; on expiration, close connection and retire engine from use. |
| Connection closes before task finishes | Discard stale completion; do not continue I/O or reuse state. |
| Task finishes yet handshake still needs data | Return to state machine and wait for OP_READ/NEED_WRAP per new status. |

Set a timeout for the entire handshake, not only for a single socket read. A peer can send data slowly or hold a connection in handshake state for a long time to tie up resources.

If a timeout occurs while a delegated task is still running, close the channel and mark the connection retired. Do not continue invoking engine methods from the selector while the task is still operating internally; the worker may finish late and its completion must be ignored. Do not reuse the same engine for another connection.

## 13. Thread ownership and connection state

A manageable rule:

- The selector thread owns the `SSLEngine`, `SelectionKey`, and four buffers of the connection.
- Workers only execute the delegated task `Runnable`s.
- Workers send completions via queue then call `Selector.wakeup()`.
- The selector thread is the sole place updating interest ops and advancing the state machine.
- While delegated tasks are running, the selector does not call wrap/unwrap or other engine operations on that connection.

Do not share one `SSLEngine` across multiple connections. Do not call wrap/unwrap from both the selector thread and workers depending on timing without a clear ownership mechanism. Running delegated tasks on a worker is part of the API contract; the application must ensure no engine operations compete with those tasks.

If multiple threads can close a connection, forward close requests to the event loop via a queue or use a synchronization mechanism with clear rules. Do not let worker callbacks and the selector arbitrarily mutate connection fields/buffers together.

## 14. Additional statuses on newer JDKs

The examples and basic status names above follow the Java 5 API. Newer JDKs may add handshake statuses or behaviors for newer TLS versions; for example `NEED_UNWRAP_AGAIN` appeared in runtimes newer than Java 5.

When running on modern JDKs:

- Read the `SSLEngineResult.HandshakeStatus` documentation for the exact target runtime.
- Properly handle all statuses supported by the runtime; do not assume the enum only has the Java 5 values.
- Do not directly reference newer constants if source/binary must remain Java 5 compatible.
- Test the state machine against the actual TLS version and provider being deployed.

The `SSLEngine` API dating back to Java 5 does not mean an old Java 5 runtime is a suitable platform for production TLS today. Use a maintained JDK and configure protocols/ciphers per current system security standards; do not enable obsolete protocols or cipher suites just to match old examples.

## 15. Common mistakes

| Wrong assumption | Reality |
| --- | --- |
| `NEED_TASK` is merely informational. | The application must execute delegated tasks before continuing wrap/unwrap. |
| `getDelegatedTask()` returns a single task for every handshake. | There may be multiple tasks; keep fetching until it returns null. |
| Running tasks on the selector thread is fastest. | Slow tasks can block all connections managed by the selector. |
| wrap/unwrap can be called while tasks are running. | Must wait for delegated tasks to finish before the next engine operation. |
| Worker should modify SelectionKey itself. | Completions should return to the selector; the event loop manages interest ops. |
| Task completion means the handshake is complete. | The engine may still need NEED_WRAP, NEED_UNWRAP, or another NEED_TASK. |
| When tasks are pending, netOut must be discarded. | Already generated TLS bytes still must be sent in order; keep the buffer and continue flushing. |
| Can wait on Future.get() on the selector. | Waiting blocks the event loop; use a completion queue and wakeup. |
| Delegated task queue does not need a limit. | Handshakes from many peers can exhaust workers/heap; need bounded queue and admission control. |
| If executor rejects, run task immediately on selector. | That fallback blocks the selector; handle rejection via reject/close connection policy. |
| After task timeout, engine can be reused. | Tasks might still be running; retire engine and ignore late completions. |
| Java 5 and modern JDKs have the exact same HandshakeStatus set. | Newer runtimes can add statuses; test against the target JDK/provider. |

## 16. Self-check exercises

**Question 1.** When `SSLEngine` reports `NEED_TASK`, what must the application do?

**Answer:** Retrieve delegated tasks with getDelegatedTask(), execute all tasks, and wait for them to complete before calling wrap/unwrap again.

**Question 2.** Why not run tasks on the selector thread?

**Answer:** Tasks may take time or wait on resources; they will block the event loop and stall other connections.

**Question 3.** How should a worker notify the selector of completion?

**Answer:** Place the result into a concurrent completion queue then call Selector.wakeup().

**Question 4.** While tasks are running, can TLS bytes already in netOut be sent?

**Answer:** Socket writes of already generated bytes can continue; no further wrap/unwrap calls may be made on that engine until tasks finish.

**Question 5.** Why does the executor need a bounded queue?

**Answer:** To control resources and backpressure when many concurrent handshakes require delegated tasks.

**Question 6.** When the executor rejects a task, should it run on the selector as a fallback?

**Answer:** No. Connections should be rejected or closed per policy to avoid blocking the selector.

**Question 7.** After tasks complete, can we assume the handshake is done?

**Answer:** No. Must re-read handshake status and continue NEED_WRAP/NEED_UNWRAP/NEED_TASK if needed.

**Question 8.** Why must completions be ignored if the connection is already closed?

**Answer:** Tasks may complete late; stale completions must not revive a retired engine or state.

## Key takeaways

`NEED_TASK` requires the application to retrieve Runnables via `getDelegatedTask()` and execute them before continuing engine operations. With non-blocking I/O, offload tasks to a bounded executor, mark the connection pending, and use a completion queue and `Selector.wakeup()` to return control to the event loop. While tasks are running, do not call wrap/unwrap on that engine; keep and optionally continue flushing TLS bytes already produced in netOut. The selector thread manages the engine, buffers, and interest ops; workers only run tasks and deliver results. Handle rejections, errors, timeouts, and late completions by retiring the connection safely. On modern JDKs, verify all handshake statuses of the actual runtime.

### References

- [Java SE API — SSLEngine](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/javax/net/ssl/SSLEngine.html): delegated tasks, handshake status, wrap, and unwrap.
- [Java SE API — SSLEngineResult](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/javax/net/ssl/SSLEngineResult.html): status, handshake status, bytes consumed and produced.
- [Java SE API — Selector](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/nio/channels/Selector.html): select, wakeup, and managing selection keys.
- [Java SE API — ThreadPoolExecutor](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ThreadPoolExecutor.html): worker pool, bounded queue, and rejection policy.
