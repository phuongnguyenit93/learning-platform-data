# Avoiding Blocking Callbacks or Mutual Wait Cycles in Java NIO.2

**Topic:** Java 7 — Asynchronous Network Channels  
**Lesson:** Avoiding Blocking Callbacks or Mutual Wait Cycles  
**Environment:** Java 17+ with `AsynchronousSocketChannel`, `AsynchronousServerSocketChannel`, `AsynchronousChannelGroup`, `CompletionHandler`, `Future`, `CompletableFuture`, and `java.util.concurrent`. These NIO.2 asynchronous APIs were introduced in Java 7 and **remain current Java APIs**. TCP examples use loopback with OS-assigned ports so they do not depend on external servers.

## 1. A Common Failure Mode: A Callback Stalls Because It Is Waiting on Itself

Suppose an application receives data over `AsynchronousSocketChannel`:

1. A `read` operation completes; the runtime invokes `CompletionHandler.completed`.
2. The callback begins reading a header, parsing a message, or initiating new I/O.
3. For convenience, the developer calls `future.get()`, `join()`, `CountDownLatch.await()`, or waits on another task **directly inside the callback**.
4. The task the callback is waiting on can only execute or signal completion via a thread from the **very same completion-handling group** that is currently occupied.
5. Once every thread capable of satisfying the condition is blocked, the system **has no path forward**: deadlock or thread-pool starvation; connections time out, backlogs grow, and the application stops responding.

**Theme of this lesson:** keep completion handlers **fast and non-blocking on dependencies that might rely on the same thread group**, offload long work to appropriate places, chain tasks with completion callbacks/`CompletionStage` instead of blocking synchronously inside callbacks, and structure state machines so **mutual wait cycles** cannot arise.

**Do not misread this as "every blocking call inside a callback definitely deadlocks."** A very short call that does not wait on resources needed by the completion group may finish; however, it still consumes a valuable thread and can create tail latency. Deadlock requires a **dependency cycle** or required resources having no threads left to make progress. Thread starvation can occur when enough callbacks block even if no direct cycle is obvious in the code.

### 1.1. Reviewing the Roles of Each API

| API | Purpose | Risk If Misused Inside a Callback |
| --- | --- | --- |
| `CompletionHandler.completed/failed` | Consumes I/O operation outcomes | Long blocking stalls completion-dispatch threads |
| `AsynchronousChannelGroup` | Groups channels sharing threads/resources for completions | Entire group occupied, leaving no threads for other I/O |
| `Future.get()` | Awaits completion of I/O or a task | Blocks callback thread; may wait on result needing the same group |
| `CompletableFuture.join()` | Awaits result or throws `CompletionException` | Still a blocking wait, not "automatically async" because of the name Future |
| `CompletableFuture.thenCompose` | Chains one async step to another async step | Avoids blocking `get` on dependencies; still choose the right executor |
| `ExecutorService.execute/submit` | Hands work off to another worker | Unbounded queue/pool causes backlog; unhandled rejection loses requests |
| `CountDownLatch.await` | Waits for a signal | Easy to create wait cycles if the signal comes from a callback in the same group |
| `Future.get(timeout)` | Bounded blocking wait | Does not fix dependency architecture; timeout does not auto-cancel I/O |
| `AsynchronousSocketChannel.read/write` | Starts I/O | Only one pending read and one pending write per channel |

**Short rule:** inside a handler, **record the result, perform brief state updates, start the next step or enqueue bounded work, and return**. Never synchronously wait on a step that may require the completion threads currently running the callback.

## 2. Which Threads Does AsynchronousChannelGroup Run Callbacks On?

Per the `AsynchronousChannelGroup` contract, completion handlers for channels associated with a group are executed by **threads belonging to that group**. For immediately completing I/O, a completion handler **may** be invoked directly on the initiating thread if that thread already belongs to the group. This matters because:

- A callback may **not run on the `main` thread**, and no new thread is spawned per operation.
- A group with a bounded number of threads is a **shared resource** across many connections.
- Long-blocking handlers reduce capacity to dispatch new completions.
- Developers must never assume callbacks always run "after the `read/write` call returns" or always on a separate thread.
- Repeatedly initiating immediately-completing operations from inside callbacks can cause implementations to chain handlers directly; avoid **unbounded recursion** or uncontrolled stack growth.

Providers/JDKs/OSes differ in dispatch details. **Never depend on thread names, thread counts, callback ordering, or millisecond timings** as part of your protocol.

### 2.1. A 1-Thread Group and a Callback Calling get()

```text
Group thread G (single thread)
  |
  |-- callback A receives read completion
  |       |
  |       +-- schedules completion of operation B on group G
  |       +-- calls futureB.get()   <------ blocks G
  |
  +-- callback B needs G to run ----> NO FREE THREAD LEFT
                                      |
                                      +-- B cannot proceed to wake A
```

In this scenario, **A waits on B, and B waits on the thread held by A**. Without another thread or completion mechanism capable of running B, this is a wait cycle.

**This is a potential failure model, not a guarantee that every use of `AsynchronousChannelGroup.withFixedThreadPool(1)` automatically deadlocks.** I/O/completion dispatch details can vary across providers; the deterministic test uses a single-thread executor to prove the exact dependency relationship rather than attempting to hang a real network program.

### 2.2. How Does Starvation Differ from Deadlock?

**Deadlock:** tasks hold or occupy required resources and wait on each other in a cycle; nobody can proceed without external intervention breaking the cycle.

**Thread-pool starvation:** many callbacks occupy threads with long work or blocking waits; new tasks sit in the queue for a very long time or indefinitely. It can become a deadlock **caused by thread-pool limits**, even when a wait cycle is not directly visible in code.

**High latency without deadlock yet:** a callback makes a 10 ms blocking API call, the group has 16 threads with spare headroom; the service still progresses, yet throughput/latency degrades. Do not wait until deadlock occurs to optimize.

Calling `get(timeout)` inside a handler lets the service *exit the wait after a deadline*, yet **does not fix the root cause**: it still ties up a group thread until the deadline and can trigger cascading timeouts.

## 3. Anti-Pattern: Blocking a Callback to Wait for Next I/O or Work

Illustrative code **to avoid**:

```java
channel.read(buffer, requestId,
        new CompletionHandler<Integer, String>() {
            public void completed(Integer n, String id) {
                Future<Integer> next = channel.read(nextBuffer);
                int bytes = next.get(); // Design flaw: waiting inside handler.
                process(bytes);
            }
            public void failed(Throwable error, String id) {
                reportFailure(error);
            }
        });
```

This is only **Java pseudocode illustrating an anti-pattern**, not a standalone compilable class: `channel`, `buffer`, `requestId`, `nextBuffer`, `process`, and `reportFailure` are application symbols, and `get()` would also require checked exception handling. The goal is to recognize the **wrong wait path**, not to recommend running this snippet.

If `next` also needs the completion group currently held by the callback, calling `get` contributes to a wait cycle. Even if `get` completes, the callback still blocks a group thread that other connections may need.

**Structural fix:** after the previous read **has completed**, the handler starts the new read and **returns**; the result is handled in the **new operation's completion handler**. Never call `Future.get` directly inside a callback.

### 3.1. What State Must Be Retained Across Callbacks?

A connection state object may contain:

- `requestId`, connection identifier, and current stage.
- Current `ByteBuffer`; clear ownership during each pending I/O.
- Bytes received so far, expected frame length, and maximum limits.
- Outbound queue and `writing` flag.
- Terminal state, deadline, and retry policy.
- `CompletableFuture<Response>` or business callback to signal success/failure.
- `closing/closed` flags so late callbacks do not initiate new I/O.

Mutable objects accessed across threads need proper synchronization/atomic state. **Fast-completing handlers do not automatically make mutable state thread-safe.**

## 4. Standard Pattern: Chain read → write via CompletionHandler, Do Not Wait Inside Callback

After receiving a request byte, the server can initiate writing a response directly in `completed` **without waiting for the write's result** there. The write has its own callback notifying completion.

```text
server.read(request, readHandler) -> return
                       |
                    completed
                       |
               server.write(reply, writeHandler) -> return
                                           |
                                        completed
                                           |
                                    mark request DONE
```

### 4.1. Runnable Example: Non-Blocking Echo Callback

Create `NonBlockingEchoCallbackDemo.java`:

```java
import java.io.IOException;
import java.net.InetAddress;
import java.net.InetSocketAddress;
import java.nio.ByteBuffer;
import java.nio.channels.*;
import java.util.concurrent.*;
public class NonBlockingEchoCallbackDemo {
  public static void main(String[] args) throws Exception {
    try (AsynchronousServerSocketChannel listener =
             AsynchronousServerSocketChannel.open().bind(
               new InetSocketAddress(InetAddress.getLoopbackAddress(), 0));
         AsynchronousSocketChannel client = AsynchronousSocketChannel.open()) {
      Future<AsynchronousSocketChannel> accepting = listener.accept();
      client.connect(listener.getLocalAddress()).get(5, TimeUnit.SECONDS);
      try (AsynchronousSocketChannel peer = accepting.get(5, TimeUnit.SECONDS)) {
        CompletableFuture<String> processed = new CompletableFuture<>();
        ByteBuffer request = ByteBuffer.allocate(1);
        peer.read(request, "job-7", new CompletionHandler<Integer,String>() {
          public void completed(Integer n, String tag) {
            if (n < 0) {
              processed.completeExceptionally(new IOException("Early EOF"));
              return;
            }
            if (n == 0) { peer.read(request, tag, this); return; }
            ByteBuffer reply = ByteBuffer.wrap(new byte[]{82});
            peer.write(reply, tag, new CompletionHandler<Integer,String>() {
              public void completed(Integer count, String label) {
                if (count < 0) {
                  processed.completeExceptionally(new IOException("Invalid write"));
                } else if (reply.hasRemaining()) {
                  peer.write(reply, label, this);
                } else {
                  processed.complete(label + ":sent");
                }
              }
              public void failed(Throwable error, String label) {
                processed.completeExceptionally(error);
              }
            });
          }
          public void failed(Throwable error, String tag) {
            processed.completeExceptionally(error);
          }
        });
        ByteBuffer outgoing = ByteBuffer.wrap(new byte[]{81});
        while(outgoing.hasRemaining()) {
          if(client.write(outgoing).get(5,TimeUnit.SECONDS)<=0) throw new IOException("No progress");
        }
        System.out.println("callback="+processed.get(5,TimeUnit.SECONDS));
        ByteBuffer inbound=ByteBuffer.allocate(1);
        while(inbound.hasRemaining()) {
          if(client.read(inbound).get(5,TimeUnit.SECONDS)<0) throw new IOException("EOF");
        }
        inbound.flip();
        System.out.println("response="+(char)inbound.get());
      }
    }
  }
}
```

Compile and run with Java 17+:

```bash
javac -encoding UTF-8 -Xlint:all NonBlockingEchoCallbackDemo.java
java NonBlockingEchoCallbackDemo
```

**Verified stdout over loopback:**

```text
callback=job-7:sent
response=R
```

**Analysis:**

1. The main thread creates listener and client, starting `accept` and `connect` on loopback port 0.
2. Server-side `peer` starts `read(request,...)` with a 1-byte buffer.
3. The client writes decimal byte 81 (`Q`).
4. `read.completed` **never calls `get`**; upon receiving one byte, it sends a 1-byte response decimal 82 (`R`) via `peer.write` and **returns**.
5. `write.completed` continues only if `reply.hasRemaining()`, otherwise completes `processed`. It never starts a second write before the first completes.
6. The main thread **in the test harness** awaits `processed.get(timeout)` and reads the response, **without blocking any completion handler**.

**Special note:** having `Future.get` in the program **does not mean the program violates this lesson**. What matters is **where** you wait, **what it waits on**, and whether the blocked thread is a resource needed by the completion to make progress. A coordinating thread in `main`/tests can wait with a deadline; group callbacks should avoid group-dependent waits.

**Limitation:** the demo processes a single byte for one request, suitable for visualizing callback structure. Production requires message framing, quotas, pending write queues, per-connection state, comprehensive error handling, and a shutdown policy.

## 5. Do Not Block Callbacks to Parse, Query Databases, or Perform Slow Logging

Even when a callback **does not wait on its own Future**, it can stall the group by:

- Parsing huge JSON/XML inside `completed`.
- Decompressing archives or hashing multi-GiB files.
- Waiting on JDBC queries/transactions or remote HTTP calls.
- Calling `Thread.sleep` or sleeping for retry backoff inside a callback.
- Waiting on a lock held by another thread, or calling `CountDownLatch.await`.
- Performing synchronous logging to slow filesystems/network storage.
- Performing synchronous DNS lookups or filesystem access inside a large critical section.

**Separating I/O completion from business processing:**

```text
AsynchronousChannelGroup threads
  read.completed(n)
     |
     +-- quick validation (n, bounds, state)
     +-- enqueue bounded worker job
     +-- return quickly
                    |
                    v
            Business worker pool
              parse / validate / DB
                    |
             enqueue response
                    |
            per-connection write scheduler
              write(..., handler)
```

**Never spawn an unbounded `new Thread` per callback.** That converts group deadlock into thread/memory exhaustion. Use an executor with configured capacity, quotas, and explicit rejection/backpressure policies.

### 5.1. Runnable Example: Offloading Processing from Group to Another Executor

Create `CallbackOffloadDemo.java`:

```java
import java.io.IOException;
import java.net.InetAddress;
import java.net.InetSocketAddress;
import java.nio.ByteBuffer;
import java.nio.channels.*;
import java.util.concurrent.*;
import java.util.concurrent.atomic.AtomicReference;
public class CallbackOffloadDemo {
  public static void main(String[] args) throws Exception {
    ThreadFactory groupThreads = task -> new Thread(task, "io-completion");
    AsynchronousChannelGroup group =
        AsynchronousChannelGroup.withFixedThreadPool(1, groupThreads);
    ExecutorService business = Executors.newSingleThreadExecutor(
        task -> new Thread(task, "business-worker"));
    try {
      try (AsynchronousServerSocketChannel listener =
               AsynchronousServerSocketChannel.open(group).bind(
                 new InetSocketAddress(InetAddress.getLoopbackAddress(),0));
           AsynchronousSocketChannel client = AsynchronousSocketChannel.open(group)) {
        var accepted = listener.accept();
        client.connect(listener.getLocalAddress()).get(5,TimeUnit.SECONDS);
        try(AsynchronousSocketChannel peer=accepted.get(5,TimeUnit.SECONDS)) {
          ByteBuffer incoming=ByteBuffer.allocate(1);
          CompletableFuture<String> done=new CompletableFuture<>();
          AtomicReference<Thread> ioThread = new AtomicReference<>();
          peer.read(incoming,"req",new CompletionHandler<Integer,String>(){
            public void completed(Integer n,String tag) {
              if(n != 1) {done.completeExceptionally(new IOException("Expected one byte"));return;}
              ioThread.set(Thread.currentThread());
              try {
                business.execute(()->{
                  incoming.flip();
                  boolean separate=Thread.currentThread()!=ioThread.get();
                  done.complete(tag+":"+(char)incoming.get()+":"+separate);
                });
              } catch(RejectedExecutionException ex) {done.completeExceptionally(ex);}
            }
            public void failed(Throwable error,String tag) {done.completeExceptionally(error);}
          });
          ByteBuffer one=ByteBuffer.wrap(new byte[]{65});
          while(one.hasRemaining()){
            if(client.write(one).get(5,TimeUnit.SECONDS)<=0)throw new IOException("No progress");
          }
          System.out.println("offloaded="+done.get(5,TimeUnit.SECONDS));
        }
      }
    } finally {
      business.shutdown();
      if(!business.awaitTermination(5,TimeUnit.SECONDS))business.shutdownNow();
      group.shutdown();
      if(!group.awaitTermination(5,TimeUnit.SECONDS))group.shutdownNow();
    }
  }
}
```

```bash
javac -encoding UTF-8 -Xlint:all CallbackOffloadDemo.java
java CallbackOffloadDemo
```

**Verified stdout:**

```text
offloaded=req:A:true
```

In the test:

- The channel group has only **one group thread**.
- The callback receives the read result, records the group thread, offloads byte processing to the **business worker**, and returns.
- The worker owns the buffer after the read **completed**, calls `flip()`, reads `A`, and observes two distinct threads.
- `CompletableFuture` delivers the outcome to the **main thread**. Main waits with a deadline purely for testing.
- Both the business pool and group are shut down after the associated channels close.

**This illustrates the ownership principle, not a complete production server:** `Executors.newSingleThreadExecutor` has an unbounded queue by default. Under heavy load, use a **bounded executor + rejection/backpressure** as shown separately in Section 10; do not copy the demo's unbounded executor to ingest unlimited messages.

### 5.2. How to Hand Off a ByteBuffer?

Once the read callback is invoked, the corresponding operation **has completed**. You may transfer byte-processing ownership to a worker, provided that:

1. No new read is started **into the same buffer** before the worker finishes or copies the contents.
2. The buffer stays alive and untouched on other threads while the worker parses it.
3. To re-arm reading immediately, use a **different buffer** or copy a bounded byte slice into a separate object.
4. Data ownership is unambiguous; never let callback A and worker B concurrently mutate `position/limit` on the buffer.
5. If the queue is full, never silently drop payloads while returning success; apply backpressure, close, or fail cleanly.

When parsing large data, copying adds overhead yet makes ownership easy to enforce. Benchmark and adopt buffer pooling/ref-counting only when truly warranted.

## 6. Wait Cycle on a Single-Thread Executor: Deterministic Demo Without Hanging Forever

Wrong pattern:

```text
Single-thread executor E (1 worker)
  Task A running:
    -> waits on Future B.get()
  Task B queued into E:
    -> can only run once A returns the thread to E

A needs B; B needs the thread held by A.
Without an external intervention, neither can progress.
```

A `ThreadPoolExecutor` with many workers can mask this bug under light load; once enough blocked callbacks fill all group threads, the failure reappears.

**The following example deliberately avoids an infinite deadlock.** It places a timeout on Task A's wait to break the cycle, proving via stdout that B progresses only after A yields the thread.

### 6.1. Runnable Example: Circular Dependency Bounded by Timeout

Create `SingleThreadWaitCycleDemo.java`:

```java
import java.util.concurrent.*;
public class SingleThreadWaitCycleDemo {
  public static void main(String[] args) throws Exception {
    ExecutorService one=Executors.newSingleThreadExecutor();
    CountDownLatch proceed=new CountDownLatch(1);
    CompletableFuture<String> continuation=new CompletableFuture<>();
    try {
      Future<String> waiting=one.submit(()->{
        proceed.await();
        try {
          return continuation.get(100,TimeUnit.MILLISECONDS);
        } catch (TimeoutException ex) {
          return "TIMEOUT";
        }
      });
      Future<?> queued=one.submit(()->continuation.complete("READY"));
      proceed.countDown();
      System.out.println("guarded-wait="+waiting.get(5,TimeUnit.SECONDS));
      queued.get(5,TimeUnit.SECONDS);
      System.out.println("continuation="+continuation.get(5,TimeUnit.SECONDS));
    }finally{
      proceed.countDown();
      one.shutdownNow();
    }
  }
}
```

```bash
javac -encoding UTF-8 -Xlint:all SingleThreadWaitCycleDemo.java
java SingleThreadWaitCycleDemo
```

**Verified stdout:**

```text
guarded-wait=TIMEOUT
continuation=READY
```

**Explanation:**

- The executor has only one worker. Task A is submitted first and awaits latch `proceed`.
- Task B is submitted to **the same executor** and queued behind A.
- Main releases the latch; A calls `continuation.get(100,...)`. B **cannot run** because A holds the worker.
- Once A's wait times out and yields the thread, B runs and completes `continuation` with `READY`.
- Removing the timeout from A's wait would leave the state stuck forever.

**This tests an executor wait-for dependency model, not claiming Java NIO.2 operates identically to this single-thread executor.** It clarifies the universal design rule: **never block a resource needed by the very operation you are waiting for**.

## 7. CompletableFuture.thenCompose: Chain Steps, Never Call get Inside Callbacks

`CompletableFuture` provides **composition** operations:

- `thenApply`: transforms an available result.
- `thenCompose`: chains a step returning another `CompletionStage`, **flattening** the result instead of nesting stages.
- `thenAccept`: consumes the result.
- `whenComplete`/`handle`: processes success/failure.
- `exceptionally`: recovers from errors per policy.
- `thenApplyAsync`/`thenComposeAsync`: schedules the processing step onto an executor (default or explicit).

**Important:** `thenApply`, `thenCompose`, and non-async continuations **may run directly on the thread that completed the upstream stage**. If upstream is an I/O callback thread, placing heavy CPU parsing inside `thenApply` can still occupy the completion group thread. When offloading is needed, pass a **dedicated executor** to the `Async` variants and manage queues/backpressure.

### 7.1. Runnable Example: Composing Without a Blocking Wait

Create `CompletionStageChainDemo.java`:

```java
import java.util.concurrent.*;
public class CompletionStageChainDemo {
  public static void main(String[] args) throws Exception {
    CompletableFuture<Integer> first=new CompletableFuture<>();
    CompletableFuture<String> composed=first.thenCompose(
      length->CompletableFuture.completedFuture("payload-"+length))
      .thenApply(String::toUpperCase);
    System.out.println("queued-not-blocking="+!composed.isDone());
    first.complete(4);
    System.out.println("composed="+composed.get(5,TimeUnit.SECONDS));
  }
}
```

```bash
javac -encoding UTF-8 -Xlint:all CompletionStageChainDemo.java
java CompletionStageChainDemo
```

**Verified stdout:**

```text
queued-not-blocking=true
composed=PAYLOAD-4
```

The program chains two stages **before** `first` completes without blocking any callback-acting thread. `composed.get` at the end runs on the main/test thread solely to observe the result.

**In a real application**, `length -> ...` can initiate another I/O operation and return a `CompletableFuture` bridged from a completion handler. Composition still requires no `get` inside callbacks.

### 7.2. Bridging from CompletionHandler to CompletableFuture

Illustrative snippet:

```java
CompletableFuture<Integer> result = new CompletableFuture<>();
socket.read(buffer, requestId,
    new CompletionHandler<Integer, String>() {
        public void completed(Integer count, String id) {
            result.complete(count);
        }
        public void failed(Throwable error, String id) {
            result.completeExceptionally(error);
        }
    });
```

This is a **snippet**, assuming `socket`, `buffer`, and `requestId` are prepared and the socket is connected. In real code, catch synchronous exceptions from the `read` call itself and manage timeouts/closure.

**Bridging does not magically give the result socket cancellation semantics.** If a caller cancels the `CompletableFuture`, that **does not automatically cancel** the underlying `AsynchronousSocketChannel.read`. A lifecycle coordinator and true cancellation policy are needed.

### 7.3. Do Not Confuse CompletionStage With a "Separate Thread Pool"

If `future.thenApply(this::parse)` is completed by a group callback thread, `parse` may execute **on that completing thread**. If `parse` makes a blocking DB call, you still risk occupying the group. Choose `thenApplyAsync(this::parse, boundedBusinessExecutor)` when appropriate and account for the executor's rejection policy.

**Never substitute `CompletableFuture.join()` for `get()` thinking it is non-blocking:** both perform a blocking wait, differing only in how exceptions are wrapped.

## 8. Chaining Multiple Reads: Start the Next Only When the Previous Finishes

`AsynchronousSocketChannel` supports **at most one pending read and one pending write** per channel. Starting a second read before the first completes throws `ReadPendingException`. Likewise for writes with `WritePendingException`.

This is a strong reason to use **continuation callbacks**: once a callback receives the first read's result, it can start the next read **without waiting for the new read inside the callback**.

### 8.1. Runnable Example: Reading Two Bytes Sequentially via Callbacks

Create `CallbackReadContinuationDemo.java`:

```java
import java.io.IOException;
import java.net.InetAddress;
import java.net.InetSocketAddress;
import java.nio.ByteBuffer;
import java.nio.channels.*;
import java.util.concurrent.*;
public class CallbackReadContinuationDemo {
  public static void main(String[] args) throws Exception {
    try(AsynchronousServerSocketChannel listener =
          AsynchronousServerSocketChannel.open().bind(
             new InetSocketAddress(InetAddress.getLoopbackAddress(),0));
        AsynchronousSocketChannel client=AsynchronousSocketChannel.open()) {
      var accepting=listener.accept();
      client.connect(listener.getLocalAddress()).get(5,TimeUnit.SECONDS);
      try(AsynchronousSocketChannel peer=accepting.get(5,TimeUnit.SECONDS)){
        CompletableFuture<String> done=new CompletableFuture<>();
        ByteBuffer single=ByteBuffer.allocate(1);
        StringBuilder result=new StringBuilder();
        class Reader implements CompletionHandler<Integer,Void> {
          public void completed(Integer n, Void unused) {
            if(n<0){done.completeExceptionally(new IOException("Early EOF"));return;}
            if(n==1){
              single.flip();
              result.append((char)single.get());
              single.clear();
            }
            if(result.length()==2)done.complete(result.toString());
            else peer.read(single,null,this);
          }
          public void failed(Throwable error,Void unused){done.completeExceptionally(error);}
        }
        peer.read(single,null,new Reader());
        ByteBuffer outbound=ByteBuffer.wrap(new byte[]{79,75});
        while(outbound.hasRemaining()){
          if(client.write(outbound).get(5,TimeUnit.SECONDS)<=0)throw new IOException("No progress");
        }
        System.out.println("assembled="+done.get(5,TimeUnit.SECONDS));
      }
    }
  }
}
```

```bash
javac -encoding UTF-8 -Xlint:all CallbackReadContinuationDemo.java
java CallbackReadContinuationDemo
```

**Verified stdout:**

```text
assembled=OK
```

Each read takes **one byte**; the callback stores it and **initiates the next read when needed**. There are never two concurrent pending reads and no `get` inside the callback. `StringBuilder` acts as state for the **sequential callback chain**; if handing off to multi-threaded processing or parallel reads outside this chain, proper synchronization is required.

**Limitation:** the demo uses 2 ASCII bytes for observability. A real network protocol requires bounded framing, partial reads, a stateful Unicode decoder, request deadlines, and buffer pooling.

### 8.2. Avoiding Infinite Callback Recursion

Some I/O operations can complete **immediately**. The Javadoc permits a completion handler to be invoked inline when the initiating thread is also a group thread. A callback that continuously re-issues operations can build a nested callback chain in some implementations.

Do not design an infinite loop where every `completed` issues a zero-length or immediately completing operation that synchronously recurses into `completed`. Instead:

- Only initiate a read when more data is needed and the buffer has `remaining > 0`.
- Handle `n == 0` carefully with retry limits/deadlines to prevent hot spinning.
- Yield control back to the event loop/scheduler when processing batches of operations rather than chaining everything synchronously on the same stack.
- Bound outstanding operations and apply backpressure.
- Avoid unbounded recursive parse/dispatch chains; offload lengthy work to an appropriate executor.

## 9. Timeouts Do Not Replace Resolving Dependencies

Two concepts must be separated:

**Timeout while WAITING on a Future:** `future.get(timeout,unit)` throws `TimeoutException` if the result is not ready by the deadline. This only caps **how long the caller waits**. There is no guarantee underlying I/O was cancelled.

**Timeout of the I/O operation:** `AsynchronousSocketChannel.read/write(...,timeout,...,handler)` overloads can report `InterruptedByTimeoutException`. The Javadoc warns this timeout can leave **the channel/connection or `ByteBuffer`** in a state unsafe for continued use; implementations may reject new reads/writes when unsure whether the previous operation transferred bytes.

Therefore:

- **Never put** `Future.get(5,SECONDS)` inside a callback just to "avoid deadlock with a deadline."
- For recoverable connections, define behavior after an I/O timeout—usually tearing down the session and opening a new channel when state is untrustworthy.
- Never immediately reuse a buffer after a wait times out; the operation may still be running.
- Distinguish a cancellation signal from confirmed I/O completion/cleanup.
- If a request has business side effects, retries require request IDs/idempotency to avoid duplicates.

### 9.1. Runnable Example: Wait Timeout Does Not Cancel the Operation

Create `WaitTimeoutVsOperationDemo.java`:

```java
import java.util.concurrent.*;
public class WaitTimeoutVsOperationDemo {
  public static void main(String[] args) throws Exception {
    CompletableFuture<String> pending=new CompletableFuture<>();
    boolean timedOut=false;
    try{pending.get(1,TimeUnit.MILLISECONDS);}
    catch(TimeoutException ex){timedOut=true;}
    System.out.println("wait-timed-out="+timedOut);
    System.out.println("future-cancelled="+pending.isCancelled());
    pending.complete("LATE");
    System.out.println("late-result="+pending.get(1,TimeUnit.SECONDS));
  }
}
```

```bash
javac -encoding UTF-8 -Xlint:all WaitTimeoutVsOperationDemo.java
java WaitTimeoutVsOperationDemo
```

**Verified stdout:**

```text
wait-timed-out=true
future-cancelled=false
late-result=LATE
```

This is a **deterministic `CompletableFuture` model** without opening sockets. Leaving `pending` incomplete during `get(1ms)` guarantees timeout; afterward we complete it normally. Similarly, timing out a **wait** on a socket Future is not proof the underlying I/O was cancelled.

**Difference from `orTimeout`:** `CompletableFuture.orTimeout` completes **only the `CompletableFuture` itself** upon timeout; it still **does not terminate** the underlying socket operation if you merely bridged a handler into the Future. Real programs need a coordinator to handle timeouts, cancel/close, and buffer ownership.

## 10. Backpressure: Offloading Can Still Overload if Queues Are Unbounded

A half-baked fix is dumping every callback into `Executors.newCachedThreadPool` or an unbounded `newSingleThreadExecutor`. When ingestion rate > processing rate, the system accumulates:

- Many unprocessed business tasks.
- `ByteBuffer`s pinned by closures/jobs.
- Active connections going unserved.
- Rapidly climbing RAM/thread usage.
- Rising latency for both old and new requests.

**Resource bounding is part of avoiding starvation.** A production pattern for blocking business work uses a `ThreadPoolExecutor` with an `ArrayBlockingQueue`, a fixed worker count, and an explicit policy when `RejectedExecutionException` occurs. When the queue fills, decide to:

- Pause/throttle further reads on overloaded connections (backpressure).
- Return a bounded BUSY message or protocol error code.
- Close connections when needed to protect the service.
- Route to a durable broker if the architecture includes one and authentication/quotas pass.
- Emit metrics and alerts on rejections.

**Never casually use `CallerRunsPolicy` when calling `execute` from a completion handler**: when the queue fills, that policy runs **blocking/CPU-heavy business work directly on the callback thread**, defeating offloading completely.

### 10.1. Runnable Example: Single-Slot Queue Rejecting the Third Task

Create `BoundedOffloadQueueDemo.java`:

```java
import java.util.concurrent.*;
import java.util.concurrent.atomic.AtomicInteger;
public class BoundedOffloadQueueDemo {
  public static void main(String[] args) throws Exception {
    ThreadPoolExecutor pool=new ThreadPoolExecutor(
        1,1,0L,TimeUnit.MILLISECONDS,
        new ArrayBlockingQueue<>(1),
        new ThreadPoolExecutor.AbortPolicy());
    CountDownLatch started=new CountDownLatch(1);
    CountDownLatch release=new CountDownLatch(1);
    AtomicInteger processed=new AtomicInteger();
    try {
      Future<?> first=pool.submit(()->{
        started.countDown();
        try{release.await();}catch(InterruptedException ex){Thread.currentThread().interrupt();return;}
        processed.incrementAndGet();
      });
      if(!started.await(5,TimeUnit.SECONDS))throw new IllegalStateException("Worker not started");
      Future<?> second=pool.submit(processed::incrementAndGet);
      boolean rejected=false;
      try{pool.submit(processed::incrementAndGet);}
      catch(RejectedExecutionException ex){rejected=true;}
      System.out.println("third-rejected="+rejected);
      release.countDown();
      first.get(5,TimeUnit.SECONDS);
      second.get(5,TimeUnit.SECONDS);
      System.out.println("processed="+processed.get());
    }finally{
      release.countDown();
      pool.shutdownNow();
      pool.awaitTermination(5,TimeUnit.SECONDS);
    }
  }
}
```

```bash
javac -encoding UTF-8 -Xlint:all BoundedOffloadQueueDemo.java
java BoundedOffloadQueueDemo
```

**Verified stdout:**

```text
third-rejected=true
processed=2
```

The demo **needs no sleep** and does not rely on thread-scheduling luck:

1. The first task starts and awaits `release`, holding the worker.
2. The second task is queued into the sole slot.
3. The third task is rejected by `AbortPolicy`.
4. Main releases the latch so the first task frees the worker; the second task then runs.
5. The outcome is **2 jobs processed** and **1 job cleanly rejected**.

**Do not copy `queue size = 1` as a universal production setting.** Production sizing depends on SLA, CPU, memory, payload size, and arrival/processing rates. Even when the queue is full, the handler must **transition the request to a terminal/backpressured state**; never log and leave a `CompletableFuture` pending forever.

## 11. Impact When a Callback Fails: Complete the Promise to Prevent Waiters from Hanging

A handler has **two termination paths**:

- `completed(result, attachment)`: the operation finished, including when `read` returns **`-1` (EOF)**. EOF is not a network exception, yet it can be a **protocol-level error** if waiting for an incomplete body.
- `failed(Throwable, attachment)`: the asynchronous operation failed (connection reset, channel closed, or other error).

**If a callback only logs a failure without completing its promise**, the thread/actor awaiting the response can hang indefinitely. Rules:

1. Every code path must drive the request to **success** or **failure** (or controlled cancellation).
2. Call `completeExceptionally(cause)` when the operation cannot proceed.
3. Use `whenComplete/handle` or a state coordinator to release resources even on errors.
4. Emit **only one terminal event**; use `CompletableFuture.complete`'s boolean return or atomic state to prevent double completion.
5. Never retry inside a handler using a blocking `Thread.sleep` loop.
6. Never clear buffers before the underlying I/O is terminal or before the lifecycle coordinator handles cancellation.

### 11.1. Runnable Example: Elevating EOF to a Protocol Error

Create `CallbackEofErrorDemo.java`:

```java
import java.io.EOFException;
import java.net.*;
import java.nio.ByteBuffer;
import java.nio.channels.*;
import java.util.concurrent.*;
public class CallbackEofErrorDemo {
  public static void main(String[] args) throws Exception {
    try(AsynchronousServerSocketChannel listener =
          AsynchronousServerSocketChannel.open().bind(
            new InetSocketAddress(InetAddress.getLoopbackAddress(),0));
        AsynchronousSocketChannel client=AsynchronousSocketChannel.open()){
      var accept=listener.accept();
      client.connect(listener.getLocalAddress()).get(5,TimeUnit.SECONDS);
      try(AsynchronousSocketChannel peer=accept.get(5,TimeUnit.SECONDS)){
        CompletableFuture<Integer> received=new CompletableFuture<>();
        client.read(ByteBuffer.allocate(1),"tag",
          new CompletionHandler<Integer,String>(){
            public void completed(Integer n,String tag) {
              if(n==-1)received.completeExceptionally(new EOFException("closed"));
              else received.complete(n);
            }
            public void failed(Throwable ex,String tag){received.completeExceptionally(ex);}
          });
        peer.shutdownOutput();
        try{received.get(5,TimeUnit.SECONDS);}
        catch(ExecutionException ex){System.out.println("error-type="+ex.getCause().getClass().getSimpleName());}
      }
    }
  }
}
```

```bash
javac -encoding UTF-8 -Xlint:all CallbackEofErrorDemo.java
java CallbackEofErrorDemo
```

**Verified stdout:**

```text
error-type=EOFException
```

The peer sends no payload and half-closes its output direction. The client read receives **`-1`**, and the callback converts it to **`EOFException`** per protocol expectations (expecting at least one byte). Main observes the exact cause via `ExecutionException`. There is no blocking wait in `completed` or `failed`.

**Remember:** EOF can be a **normal** signal in protocols that read until EOF. In this demo, it is an error because the message contract expects data. Never treat every `-1` unconditionally as an error.

## 12. Mutual Wait Cycles Are Not Only Caused by Future.get

Common dependency cycles in NIO.2 systems:

### 12.1. Callback A Waits on Callback B

```text
Callback A -> Future B.get()
Callback B -> waits for group thread held by A
```

**Fix:** A registers a continuation on B and yields the thread. If long business work is needed, offload it to a separate pool not sharing the same group, with backpressure.

### 12.2. Callback Holds a Lock While Calling Wait

```text
Thread A (completion handler):
  lock(state)
  wait(result)
  
Thread B (business worker):
  needs lock(state) to complete(result)
```

If A holds the lock while waiting on B, and B cannot acquire the lock to complete the result, that is a **lock/wait deadlock** regardless of thread count. Use **very short critical sections** solely to update state, release the lock before waiting, or better yet avoid blocking waits.

### 12.3. Two-Way Request/Response Cycle

```text
Client A sends message, waits for B's response
Server B waits for more bytes from A before producing response
Client A sends nothing because it is waiting for B
```

This is a **protocol deadlock**, not just an executor issue. For instance, one side uses `read-to-EOF` while the other waits for a response before calling `shutdownOutput()`. Fix with **explicit framing**: length-prefix/delimiter or half-close under an agreed contract.

### 12.4. Callback Waits on an Executor It Is Stalling

```text
I/O callback -> submits CPU job -> job needs shared lock
I/O callback -> holds lock while awaiting CPU job's Future
```

Moving tasks to a separate executor **does not resolve lock wait cycles** if the callback still holds a condition the job needs. Analyze the **wait-for graph**.

### 12.5. Server Accepts Without Re-Arming

An `AsynchronousServerSocketChannel` has only **one pending accept**. After accepting a connection, if the handler blocks while parsing without re-arming `accept`, the server stops accepting new connections smoothly. This is typically a **liveness/throughput bug**, even before deadlocking. Re-arm accept fast, hand off accepted channel work to a dedicated connection handler, and cap active connections.

### 12.6. Two Callbacks Competing for a ByteBuffer or Pending Read Slot

`AsynchronousSocketChannel` allows only one pending read and one pending write at a time; a second read call while the first has not completed throws `ReadPendingException`. This is a **concurrency contract** exception, not a waiting mechanism. Do not try to fix it by creating a latch to wait on the first read **inside a callback**. Build a single read coordinator and re-arm read only after the current read reaches a terminal state.

### 12.7. CompletableFuture Depending on Itself

A stage can accidentally be coded to `join` or wait on the very Future it is responsible for completing. That creates a logical cycle:

```text
completing F requires running callback C
callback C waits on F.join()
```

Choose composition via `thenCompose` or redesign the state machine; never make a stage wait for its own completion.

## 13. Shutdown Also Deadlocks Easily If Awaited Inside a Callback

Suppose a handler belonging to group `G` calls:

```java
group.shutdown();
group.awaitTermination(30, TimeUnit.SECONDS);
```

This is a **misplaced snippet** (not a runnable program). Per the `AsynchronousChannelGroup` lifecycle, termination requires all channels in the group to be closed and **all currently executing completion handlers to finish**. If an executing callback awaits group termination, it can wait on itself.

**Fix:** the callback only **signals shutdown** to a coordinator and returns. A management thread **outside group callbacks** closes the listener, stops accepting new jobs, drains/cancels pending sessions per SLA, closes accepted channels, calls `group.shutdown`, and awaits termination with a deadline.

### 13.1. Reasonable Graceful Shutdown Order

1. Set state to `STOPPING` to reject/prevent new requests.
2. Stop/restrict new `accept`s; close the listener per policy.
3. Stop reading new frames on active sessions; finish or cleanly fail in-flight requests.
4. If the protocol needs to send responses, drain write queues under a deadline without blocking group callbacks.
5. Close each client/accepted `AsynchronousSocketChannel`.
6. Complete/release remaining promises, buffers, and business jobs.
7. Call group `shutdown()` or `shutdownNow()` according to gracefulness policy.
8. **From a coordinator outside callbacks**, call `awaitTermination` with a deadline.
9. Shut down business executors once no jobs remain; log shutdown state/unfinished operations.

**`shutdownNow` does not mean "all callbacks vanish immediately."** It may request closing channels, yet running callbacks/errors must still finish and termination must be awaited per contract.

### 13.2. Why Not Hold Locks While Closing?

`close()` can cause pending I/O to fail, and the exception callback may need a state lock to clean up resources. If the coordinator holds a coarse lock while waiting for cleanup callbacks, it can self-deadlock. Update state under a brief lock, **release the lock before waiting** for completion/termination.

## 14. Should Virtual Threads or CompletableFuture Replace All of NIO.2?

Java 17 supports `CompletableFuture`/executors and NIO.2; all examples in this lesson run on Java 17+. Java 21+ adds **virtual threads**, allowing many tasks using blocking APIs to be written sequentially, yet that **does not eliminate wait-for cycles** if A waits on B and B waits on A, or if you hold a lock B needs to complete.

Distinguish:

- **Completion-based callbacks:** keep handlers short and combine operations via continuations.
- **Thread-per-request with blocking I/O:** can be more readable at high request concurrency when the runtime supports virtual threads; still requires bounding memory/I/O/connections/DB pools and avoiding circular waits.
- **`CompletableFuture` composition:** helps express dependency graphs; calling `join/get` inside continuations still blocks.
- **`AsyncChannelGroup`:** manages channels/completions across bounded threads; it does **not** automatically replace an executor meant for long business logic.

Never claim "virtual threads eliminate all deadlocks" or "NIO.2 is obsolete." Choose an architecture based on workload, operational requirements, TLS, frameworks, and acceptable complexity.

## 15. Measuring and Diagnosing Starvation/Deadlock

A service can show **no stack trace mentioning "deadlock"**, yet still stall because completion threads are waiting on Futures/latches/locks. Both metrics and thread diagnostics are required.

### 15.1. Useful Metrics to Collect

| Metric | Meaning |
| --- | --- |
| Active connection count | Scale of socket resources |
| Pending reads / writes | Outstanding I/O by direction |
| Completion handler duration (P50/P95/P99) | Are callbacks running too long? |
| Pending business jobs and queue age | Is the worker pool congested? |
| Executor rejected tasks | Is the bounded queue hitting capacity? |
| I/O timeouts | Stalled connections or slow peers |
| Frame decode/validation failures | Invalid incoming data |
| Group shutdown latency | Are callbacks failing to return? |
| Active threads by state | Counts in RUNNABLE/WAITING/BLOCKED |
| Stalled request age | Detects requests lacking a terminal state |
| Per-connection outbound queue bytes | Slow receivers/backpressure |
| Tail latency per operation | Cascading effects of starvation |

**Do not watch only CPU:** a deadlock often exhibits low CPU because threads are parked waiting. Heap/threads/queue depth, request age, and stack dumps reveal what is actually happening.

### 15.2. Using Thread Dumps Effectively

In authorized operational environments, use JDK diagnostic tooling such as `jcmd <pid> Thread.print` (or equivalent) to capture thread stacks. In the dump, look for:

- Group threads stuck in `CompletableFuture.join`, `FutureTask.get`, `CountDownLatch.await`, or `LockSupport.park`.
- Handlers holding a monitor/lock while waiting on another task.
- Worker pools with WAITING/BLOCKED threads and growing queue backlogs with no free workers.
- Callbacks executing blocking JDBC/HTTP/disk I/O.
- `Future/CompletionStage` chains that never complete on error paths.
- Lifecycle/`close`/`awaitTermination` invoked from a group handler itself.

**Note:** Java's deadlock detector finds certain monitor/lock cycles, yet **does not necessarily detect** starvation or cycles across `CompletableFuture`/application protocols. Diagnostics reporting no deadlock **do not prove** all dependencies are making progress.

### 15.3. Collecting Sufficient Logs

Logs should include correlation ID, connection ID, stage, actual bytes read/written, timeouts, queue status, and `ExecutionException` cause. Never log sensitive payloads/tokens/credentials, and never let a blocking log appender become a new bottleneck on completion threads.

## 16. Error Handling: Handlers Must Finish Quickly and Never Swallow Errors

In real-time systems, the error path is also part of liveness:

- `handler.failed` must clearly report the cause and settle promises.
- If `read.completed(-1)` is a protocol error, convert it to a failure and clean up.
- `RejectedExecutionException` from offloading must be handled: backpressure/close/fail, never swallowed.
- `ReadPendingException` or `WritePendingException` indicates a coordination bug; never retry with a blocking wait inside the callback.
- `ExecutionException.getCause()` holds the real Future error; do not log only the wrapper.
- `InterruptedException` when a waiting thread is cancelled must propagate or restore the interrupt flag at the right boundary.
- `TimeoutException` on a wait signals insufficient wait time, not proof that bytes stopped moving.
- `InterruptedByTimeoutException` on timed network operations can leave buffer/channel untrustworthy; do not reuse blindly.
- `AsynchronousCloseException` when closing a channel during pending I/O can indicate normal shutdown or unexpected failure depending on state.
- `ShutdownChannelGroupException` indicates the group no longer accepts operations/channels per contract.

**Never execute `throw new RuntimeException(...)` directly inside a callback hoping the `main` thread catches it.** Exceptions thrown out of a callback do not automatically propagate to application-created request Futures. Use `completeExceptionally` or an owned error channel.

### 16.1. Exception and Action Checklist

| Issue | Where It Occurs | Fix |
| --- | --- | --- |
| Blocking `get()` in handler | Callback logic | Chain continuations; remove wait |
| `CompletableFuture` waiting on itself | Dependency graph | Redesign graph to be acyclic |
| Two pending reads | Channel read coordinator | Re-arm only after completion |
| Callback parses too long | Handler CPU/blocking work | Bounded offload; no `CallerRuns` on callback |
| Executor rejects | Offload boundary | Backpressure/terminal state |
| EOF in incomplete frame | `completed(-1)` | Return protocol error, close |
| Future wait timeout | Waiting thread | Handle deadline/lifecycle; I/O may still be pending |
| Timed I/O operation timeout | `failed(InterruptedByTimeoutException)` | Teardown if state untrustworthy |
| Connection closed while pending | `AsynchronousCloseException` | Complete promises, clean up |
| Async group shutdown | Group management | Stop accept, close channels, await from coordinator |
| Unresponsive peer | Application protocol | Idle deadlines, max frame, heartbeats where needed |
| Missing TLS/auth | Network boundary | Use TLS stack, authorization, input validation |

## 17. Data Safety and Security in Callback Design

**Avoiding deadlocks does not automatically make a network service secure.** A fast callback can still process malformed data or respond to unauthenticated clients.

Defense layers:

1. **Length-prefix/valid framing**: every message has byte/frame bounds.
2. **Input validation**: reject invalid lengths, unsupported versions, and malformed encodings.
3. **TLS/authentication/authorization**: raw NIO.2 TCP neither encrypts nor verifies identity.
4. **Per-connection quotas**: request counts, in-flight bytes, queue sizes, and total connection caps.
5. **Buffer ownership**: never share mutable buffers with pending I/O or other workers.
6. **Deadlines/cancellation**: the service must clean up hung sessions even when peers send no bytes.
7. **Replay/idempotency**: write completion does not prove the peer committed a business operation.
8. **Bounded offloading**: prevent backpressure from turning into a memory leak.
9. **Non-blocking logging**: avoid slow I/O on group handlers; apply bounded logging and redaction.
10. **Shutdown discipline**: prevent late callbacks from mutating freed/closed state and synchronize terminal status.

## 18. Guidelines for Reliable Testing

### 18.1. Unit Tests and Dependency Models

You do not need a live TCP connection to prove a worker is waiting on a task queued **behind it** on the same single-thread executor. `SingleThreadWaitCycleDemo` demonstrates this deterministically and breaks the cycle with a deadline.

`CompletionStageChainDemo` tests composition without spawning threads, while `WaitTimeoutVsOperationDemo` separates wait timeouts from cancellation.

### 18.2. Loopback Integration Tests

`NonBlockingEchoCallbackDemo`, `CallbackOffloadDemo`, `CallbackReadContinuationDemo`, and `CallbackEofErrorDemo` use loopback, port 0, and `Future.get(timeout)` only on `main`/test threads to verify I/O.

**Never write tests relying on:**

- Callbacks arriving within 1–5 ms on every CI runner.
- Callbacks running on a hardcoded default-group thread name.
- One socket write always arriving on the peer as one socket read.
- Calling `sleep(10)` guaranteeing a callback has finished.
- A read returning 0 meaning the peer closed; EOF is `-1`.
- Queued completions executing in exact request submission order.
- A `ThreadPoolExecutor` queue staying at an expected length without latch coordination.
- A timed wait automatically closing the underlying socket.

### 18.3. Commands to Run All Programs

Save each program to a file matching its **`public class` name**. With JDK 17+, run:

```bash
javac -encoding UTF-8 -Xlint:all NonBlockingEchoCallbackDemo.java
javac -encoding UTF-8 -Xlint:all CallbackOffloadDemo.java
javac -encoding UTF-8 -Xlint:all SingleThreadWaitCycleDemo.java
javac -encoding UTF-8 -Xlint:all CompletionStageChainDemo.java
javac -encoding UTF-8 -Xlint:all CallbackReadContinuationDemo.java
javac -encoding UTF-8 -Xlint:all WaitTimeoutVsOperationDemo.java
javac -encoding UTF-8 -Xlint:all BoundedOffloadQueueDemo.java
javac -encoding UTF-8 -Xlint:all CallbackEofErrorDemo.java
```

Then run each `java <ClassName>` command. Programs use only standard JDK APIs, requiring no Maven/Gradle or third-party dependencies.

**QA environment:** complete examples were compiled with `javac -encoding UTF-8 -Xlint:all` and executed to verify stdout; short excerpts labeled "snippet" or "pseudocode" illustrate concepts only and are not standalone runnable programs.

### 18.4. Stress and Failure Testing

- Spawn many clients sending long/slow frames; monitor callback duration and queue age.
- Use a test double for a slow business worker; verify callbacks return quickly and the queue rejects/applies backpressure.
- Construct a cyclic wait-for graph in unit tests, always bounded by a deadline so CI never hangs.
- Have a peer half-close before sending a frame; verify the promise settles with a protocol error.
- Close connections while reads/writes are pending; verify pending requests fail/clean up.
- Shut down a group with many active channels; ensure the coordinator closes channels before awaiting.
- Test connect/read timeouts; never assert `ByteBuffer` remains intact after an I/O timeout.
- Simulate completion callback exceptions; verify requests do not lose terminal state.
- Ensure resource teardown never blocks a group thread waiting on itself.
- Profile to confirm no blocking parsing/DB calls run inside handlers.

## 19. Anti-Patterns and Fixes

| Anti-Pattern | Consequence | Appropriate Approach |
| --- | --- | --- |
| Callback calls `future.get()` to await next I/O | Blocks completion thread; risk of cycle | Chain handlers/`CompletionStage` |
| Callback uses `CompletableFuture.join()` | Still blocking | `thenCompose` and async stages |
| Callback uses `CountDownLatch.await()` | Waits on thread that may share the same pool | Async state transitions |
| Callback holds synchronized lock then waits | Other thread cannot acquire lock to complete | Release lock; avoid waiting under lock |
| 1-thread group, Task A awaits Task B queued on same group | Deadlock/starvation | Do not block group; offload/compose |
| Parsing huge JSON inside callback | Slows completion dispatching | Bounded offload |
| Blocking JDBC/HTTP calls inside callback | Pool stalls under load | Business executor / async client |
| Offloading to an unbounded queue | RAM/buffers/latency pile up | Bounded queue/backpressure |
| `CallerRunsPolicy` when caller is a handler | Runs business task on group thread | Explicit rejection/backpressure |
| Ignoring `RejectedExecutionException` | Request loses terminal state | Fail/close/retry per policy |
| `thenApply` containing blocking function | May run on completing thread | `thenApplyAsync(..., executor)` |
| Reading same `ByteBuffer` while worker processes it | Data race/corruption | Transfer ownership / copy buffer |
| Starting second read while read pending | `ReadPendingException` | Single read coordinator |
| Starting second write while write pending | `WritePendingException` | Single write queue |
| Calling `shutdownOutput` while write pending | Unpredictable state/bytes | Drain writes before half-close |
| Calling `group.awaitTermination` in callback of that group | Waits on current callback to exit | Coordinator outside group awaits |
| `failed` callback only logs without completing request | Promise hangs forever | `completeExceptionally` |
| Treating `Future.get(timeout)` as cancelling socket | Operation may still be running | Explicit lifecycle cancellation |
| Reusing buffer after timeout | I/O may still read/write buffer | Coordinate cleanup/teardown |
| Callback loops zero-length reads | Hot spin / recursion | Bound retries/deadlines |
| Using raw TCP without framing | Peer awaits bytes client never sends; protocol cycle | Length-prefix/delimiter |
| Treating closing listener as closing all accepted sockets | Session leaks | Close each accepted channel |
| Lacking request age/queue age metrics | Starvation goes unseen | Instrument group and business workers |

## 20. Code Review Checklist

1. Does every `CompletionHandler` return quickly after handling `n` and minimal state?
2. Are there any `Future.get`/`join`/`await`/`sleep`/blocking locks **inside callbacks**?
3. For any blocking wait, have you traced what dependency it awaits and which thread/lock that dependency needs?
4. Does the group have sufficient threads for I/O/completions without serving as a long-running business pool?
5. Is `awaitTermination` avoided **from inside** callbacks belonging to that group?
6. Is there at most one pending read and one pending write per channel?
7. Are there a write queue and coordinator when multiple business tasks send responses?
8. Is read re-armed after completion without blocking the callback to wait for the new read?
9. Is TCP treated as a byte stream with proper framing, partial transfers, and EOF per protocol?
10. Is UTF-8 encoded and measured in **bytes**, not `String.length()`?
11. Is `ByteBuffer` kept unmodified until I/O reaches a terminal state?
12. When offloading, is buffer ownership transferred or data safely copied?
13. Are business queues, workers, memory, active connections, and pending bytes bounded?
14. When queues are full, is rejection/backpressure handled rather than silently dropping?
15. Is `CallerRunsPolicy` avoided so blocking work cannot run on completion threads?
16. Is `thenApply` prevented from running blocking tasks on the completing thread?
17. Are `thenCompose`/`thenApplyAsync` with an appropriate executor used for lengthy steps?
18. Do all `completed/failed` paths drive requests to a terminal state?
19. Are errors delivered via `completeExceptionally` rather than thrown uncaught?
20. Are retries, deadlines, cancellations, and idempotency handled properly?
21. Are Future wait timeouts distinguished from I/O operation timeouts and undefined buffer states?
22. Are channels discarded rather than reused after connect failures?
23. Are channels/groups closed only by their owning component in graceful shutdown order?
24. Is group termination awaited outside callbacks?
25. Are long synchronized locks avoided, with no waiting inside critical sections?
26. Are metrics collected for handler duration, group thread states, business queue age, and rejection rates?
27. Are thread dumps captured when suspecting deadlock/starvation instead of checking CPU alone?
28. Are TLS, authentication, quotas, and input validation enforced?
29. Do tests use loopback port 0 and deadlines instead of arbitrary sleep timings?
30. Are indirect blocking calls in libraries such as JDBC, DNS, and log appenders checked?
31. Are deadlock, starvation, and merely slow operations distinguished?
32. Is the team aware adding threads does not resolve lock or protocol wait cycles?

## 21. Exercises

**Exercise 1 — Avoid `get` in Handlers.** Run `NonBlockingEchoCallbackDemo`. Trace the sequence `read.completed → write(...) → write.completed`. Why doesn't `processed.get` in `main`/tests create the same dangerous dependency as `get` inside a group callback?

**Exercise 2 — Dependency Graph.** Run `SingleThreadWaitCycleDemo`. Remove the timeout **in an analysis diagram** (never leave an infinitely hanging test in CI); draw `A→B→E` and state the condition required for B to run.

**Exercise 3 — Offloading.** Run `CallbackOffloadDemo`. Replace the business task with a simulated heavy-data parser. Design a bounded queue and a policy for when the worker falls behind.

**Exercise 4 — Continuations.** Run `CompletionStageChainDemo`. Add a `CompletableFuture` representing I/O after reading a header, chaining it with `thenCompose` instead of `join` inside a continuation.

**Exercise 5 — Direct Continuations.** Examine the case where a stage completes before you call `thenApply`. Why might the transformation execute on the thread registering the stage, and why is `thenApplyAsync` with a dedicated executor helpful for heavy parsing?

**Exercise 6 — Read Chaining.** Run `CallbackReadContinuationDemo` with 5 bytes. Have each callback initiate the next read **after** the current read completes; enforce a byte limit and deadline.

**Exercise 7 — Backpressure.** Run `BoundedOffloadQueueDemo`. Change queue capacity to 2 and test detecting rejected tasks. Propose an appropriate `BUSY`/close protocol response.

**Exercise 8 — Handler Errors.** Run `CallbackEofErrorDemo`. Convert `EOFException` into a terminal business error and ensure promises never hang pending when a peer closes early.

**Exercise 9 — Timeouts.** Run `WaitTimeoutVsOperationDemo`. Distinguish `get(timeout)` from `CompletableFuture.orTimeout` and timed socket read/write; never claim they share cancellation semantics.

**Exercise 10 — Lock Cycles.** Create a unit test with two tasks sharing a `ReentrantLock` and a `CompletableFuture`, bounded by a deadline so the test cannot hang. Redesign it to release the lock before waiting.

**Exercise 11 — Accept Loop.** Design `AsynchronousServerSocketChannel.accept` with fast callback re-arming and an active-connection cap. Never run DB work directly inside the accept handler.

**Exercise 12 — Write Queue.** Multiple business workers want to send 10 messages on one connection. Design a non-blocking per-connection write coordinator handling partial writes and preventing `WritePendingException`.

**Exercise 13 — Shutdown.** Design an independent coordinator that stops the listener, drains/closes accepted channels, shuts down the business executor, shuts down the group, and awaits termination. Explain the danger of a callback awaiting its own group.

**Exercise 14 — Logging.** Measure P99 callback duration when an appender logs synchronously to disk/network. Move logging to a bounded pipeline with safe fallback.

**Exercise 15 — Virtual Threads.** Compare Java 21+ virtual threads with blocking per-request code against NIO.2 completion handlers. Why is an `A↔B` wait cycle still a deadlock regardless of thread model?

**Exercise 16 — Security.** Build a gateway receiving length-prefixed frames with authentication, max frame size, per-client quotas, and timeouts; ensure callbacks never parse large payloads on group threads.

**Exercise 17 — Metrics.** Build a dashboard tracking active connections, handler duration, business queue depth, rejected submissions, and stalled request age. Choose alerts that catch starvation before the service stops responding.

## 22. Summary

- **NIO.2 completion handlers must stay short and never wait synchronously on a dependency that may require the same completion threads to progress.**
- **Deadlock** is a mutual wait cycle; **thread-pool starvation** is exhausting threads needed by pending tasks. Blocking callbacks can cause either, or severely spike tail latency.
- `Future.get` and `CompletableFuture.join` **both block when results are not ready**; placing them inside callbacks does not make code asynchronous.
- **Chain callbacks or use `thenCompose`** to express dependencies without holding group threads; offload heavy continuations to an appropriate executor.
- **Offloading must be bounded**, with rejection/backpressure and clear `ByteBuffer` ownership; unbounded queues or `CallerRunsPolicy` on callbacks are not solutions.
- A socket has **at most one pending read and one pending write**; initiate the next after completion, never waiting to "reserve a slot."
- **Every success/failure path must complete request state**; never let `failed` callbacks merely log and abandon promises.
- **A Future wait timeout does not mean underlying I/O was cancelled**; timed socket operations carry their own warnings about channel/buffer state.
- **Shutdown must never await group termination from a callback inside that group**; a coordinator outside the group manages channels and resource lifecycles.
- **TCP protocol, security, and backpressure** remain the application's responsibility; NIO.2 does not automatically provide framing, TLS, idempotency, or resource protection.
- The content uses **current Java 17+ APIs**, avoiding legacy tricks or reliance on accidental OS scheduling behavior.

## Official Documentation

- [AsynchronousChannelGroup — Java SE 21](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/nio/channels/AsynchronousChannelGroup.html): threading, completion dispatch, shutdown, and termination.
- [CompletionHandler — Java SE 21](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/nio/channels/CompletionHandler.html): `completed`/`failed` handlers and fast-completion requirement.
- [AsynchronousSocketChannel — Java SE 21](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/nio/channels/AsynchronousSocketChannel.html): pending read/write, buffers, timed I/O, shutdown/close.
- [AsynchronousServerSocketChannel — Java SE 21](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/nio/channels/AsynchronousServerSocketChannel.html): `accept` and `AcceptPendingException`.
- [Future — Java SE 21](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/Future.html): `get`, waiting timeouts, and cancellation.
- [CompletableFuture — Java SE 21](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/CompletableFuture.html): `thenApply`, `thenCompose`, async continuations, completion errors.
- [ThreadPoolExecutor — Java SE 21](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/ThreadPoolExecutor.html): bounded queues, rejection, worker management.
- [ByteBuffer — Java SE 21](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/nio/ByteBuffer.html): `position/limit` and buffer ownership.
- [AsynchronousCloseException — Java SE 21](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/nio/channels/AsynchronousCloseException.html): pending I/O when channel closes.