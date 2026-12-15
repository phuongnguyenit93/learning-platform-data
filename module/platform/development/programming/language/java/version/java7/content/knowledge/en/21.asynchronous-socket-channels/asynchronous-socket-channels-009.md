# Organizing Server Shutdown and Resource Reclamation with Asynchronous Network Channels in Java

## 1. Why Must Shutdown Be Designed Properly?

A server using `AsynchronousServerSocketChannel` accepts connections via `accept()`; each accepted connection is its own `AsynchronousSocketChannel`. Pending `read()`/`write()` operations may complete after a delay, and `CompletionHandler`s may execute on threads belonging to an `AsynchronousChannelGroup`.

If the application simply calls `System.exit(...)` or closes all sockets immediately upon receiving a stop signal, it can drop partially written responses, leave pending buffers/I/O abandoned, or leak thread pools and sessions. Conversely, waiting forever for every client to close on its own lets a single idle client keep the server alive indefinitely.

Therefore, this lesson **"Organizing Server Shutdown and Resource Reclamation"** in the **"Asynchronous Network Channels"** unit focuses on a verifiable sequence:

~~~text
RUNNING: accepting and processing connections
     |
     | stop requested
     v
STOPPING_ACCEPT: stop accepting new connections, close listener
     |
     v
DRAINING: stop accepting new requests, wait for in-flight work
     |
     +-- finished within deadline --> close sessions normally
     |
     +-- deadline exceeded ---------> force-close remaining sessions
     |
     v
SHUTTING_DOWN_GROUP: shut down owned group
     |
     v
TERMINATED: awaitTermination, report outcome, reclaim resources
~~~

This is a **suggested application-layer state machine**, not built-in constants in a Java enum. The goal is **graceful shutdown** (prioritizing completion of running work) backed by **deadlines and a forced fallback** when needed.

**Versions:** `AsynchronousServerSocketChannel`, `AsynchronousSocketChannel`, `AsynchronousChannelGroup`, `Future`, and `CompletionHandler` are Java NIO.2 APIs introduced in Java 7 and **remain supported on Java 17, Java 21, and modern JDKs**. Hands-on examples run on **JDK 21**. Per the scope guidelines, the lesson uses only current APIs/practices and no obsolete or legacy knowledge.

After this lesson, you should know how to:

- Distinguish **closing the listener** from **closing accepted sockets**.
- Distinguish `group.shutdown()`, `group.shutdownNow()`, and `group.awaitTermination(...)`.
- Understand `AsynchronousCloseException` when closing a channel with pending operations.
- Prevent races between `accept` callbacks and the stop flag.
- Manage a session registry, buffer ownership, in-flight requests, and callbacks.
- Shut down a channel group/thread pool **with proper ownership**, without accidentally stopping a group shared by another service.
- Handle timeouts/cancellation/force-close without assuming data was rolled back.
- Run an example featuring loopback connections, pending accept, graceful drain, EOF, and group termination.

## 2. Types of Resources to Reclaim

| Resource | Example | Who Is Responsible for Cleanup? |
| --- | --- | --- |
| Listener | `AsynchronousServerSocketChannel` | Server; `close()` stops accepting connections |
| Accepted peer | `AsynchronousSocketChannel` returned by `accept()` | Session manager; must be closed **separately** |
| Client socket | `AsynchronousSocketChannel` created by client | Client or owning component |
| Pending operation | `Future` of `accept/read/write` or handler | Request owner: record completion, errors, cancellation |
| I/O buffer | `ByteBuffer` used in async read/write | Operation owner; never reuse while I/O unresolved |
| Custom channel group | `AsynchronousChannelGroup` | Component that created the group; shut down and await termination |
| Group-owned pool | Pool created by `withFixedThreadPool` or passed to group | **Group** manages pool shutdown at termination |
| Business executor | Independent executor, database worker, timer | Service that created/owns it, with its own lifecycle |
| Registry and queues | Session map, outbound queues | Server/session; drain and clear per policy |
| Protocol resources | Files, transactions, locks, streams, TLS state | Owning request/session component |

**Ownership is the core principle.** One listener does not own the JVM's entire default group. Closing a listener does not automatically close accepted peers. And stopping `AsynchronousChannelGroup` does not automatically release external business executors or DB pools.

### 2.1. Default Group Differs from a Custom Group

When calling:

~~~java
AsynchronousServerSocketChannel listener =
        AsynchronousServerSocketChannel.open();
~~~

the listener attaches to the JVM's default asynchronous channel group. The default group may be shared by multiple components; **never attempt to shut it down to stop a single server**. Close only the channels the service owns.

When created explicitly:

~~~java
AsynchronousChannelGroup group =
        AsynchronousChannelGroup.withFixedThreadPool(
                4, task -> new Thread(task, "my-server-io"));

AsynchronousServerSocketChannel listener =
        AsynchronousServerSocketChannel.open(group);
~~~

This is an **illustrative** snippet; production code must manage closing the listener and shutting down/awaiting termination of the group in `finally`/lifecycle hooks, even if `bind` or startup fails. Because the service created and owns its custom group, it can shut down the group **after its own channels close**. The group manages its own pool.

## 3. Phase A — Stop Accepting New Connections

Normally a server has one `accept` outstanding:

~~~java
Future<AsynchronousSocketChannel> pending = listener.accept();
~~~

Or with a callback:

~~~java
listener.accept(attachment,
        new CompletionHandler<AsynchronousSocketChannel, Context>() {
            @Override
            public void completed(AsynchronousSocketChannel peer,
                                  Context context) {
                // Received a connected peer; decide on session registration.
            }

            @Override
            public void failed(Throwable error, Context context) {
                // Report error; during stopping, listener closure may be expected.
            }
        });
~~~

These are **signature templates** where `Context`/`attachment` are application-defined types/variables; not a standalone program. A server channel allows only **one pending accept** at a time. Calling accept a second time before the previous one finishes throws `AcceptPendingException`.

Upon receiving a stop signal:

1. Set `stopping=true` in shared lifecycle state.
2. Stop issuing new accepts (do not re-arm).
3. Call `listener.close()` to stop accepting connections.
4. Handle the pending `accept` outcome: it may fail due to closure, **or it may have succeeded before stop won the race**.
5. For an already-accepted peer, either register it in the session registry to drain or close it immediately if policy forbids new sessions.

### 3.1. Closing the Listener While accept Is Pending

Per the `AsynchronousChannel` Javadoc, closing a channel while an operation is pending causes that operation to fail with `AsynchronousCloseException`. With a `Future`, the error is inside `ExecutionException.getCause()`; with a `CompletionHandler`, the callback receives it in `failed(...)`.

~~~java
Future<AsynchronousSocketChannel> waiting = listener.accept();
listener.close();

try {
    AsynchronousSocketChannel unexpected = waiting.get();
    unexpected.close(); // Accept might win the race: do not leak peer.
} catch (ExecutionException ex) {
    if (ex.getCause() instanceof AsynchronousCloseException) {
        // Expected when shutdown intentionally closes listener.
    } else {
        throw ex;
    }
}
~~~

This is an **illustrative pattern**; `listener` is bound and has no other pending `accept`. In a real server, `accept()` might already have completed with a peer **before** close, so never assert close "always" causes failure. The critical part is **handling the success branch too so accepted sockets never leak**.

### 3.2. Why Must the stopping Flag Be Synchronized?

Suppose the shutdown thread sets `stopping` while an accept callback runs concurrently:

~~~text
Callback: completes accepting a peer
Shutdown: stopping=true
Callback: checks stopping or registers peer
Shutdown: snapshots session registry and closes
~~~

If the callback adds a peer to the registry **after** shutdown has already scanned the registry without synchronization, that peer can be missed and outlive server shutdown. An `AtomicBoolean stopping` communicates state, yet a lone boolean does not create an atomic handoff between stopping and registry insertion.

Valid strategies include: guarding lifecycle + registry under a lock, using a single-threaded event loop handling start/accept/stop sequentially, or using generation-checked registration/recheck. The invariant must be that **every newly accepted peer is deterministically either registered for management or closed**.

## 4. Phase B — Drain Sessions and Reject New Requests on Existing Connections

Closing the listener **does not stop** an already-connected client from sending further requests over a long-lived (keep-alive) socket. The server needs protocol-level rules:

- Refuse new business requests after entering `QUIESCING`, or return a rejection/redirect notice per protocol.
- Finish requests already **accepted** before stop, bounded by a deadline.
- Wait for in-flight outbound responses/buffers to flush, or handle failure cleanly.
- For long-lived streams, signal end-of-stream or drain per policy.
- Close connections cleanly once sessions complete.
- If an idle client refuses to close, terminate it when the deadline expires.

**Never wait indefinitely just to be "graceful."** A good stop operation must return within predictable operational bounds and record how many requests had to be force-closed.

### 4.1. TCP Is a Byte Stream

A `write` completing with `count=100` only tells you the I/O operation wrote 100 bytes per the API; **it does not prove the client read/processed the response**. TCP has no default logical message boundaries; the client may read the response across multiple reads.

The protocol layer must define **framing** (fixed-length, length-prefix, delimiter) and ACKs/idempotency where business logic requires it. If the server committed a DB change yet the response was truncated by shutdown, the client does not know the outcome and may retry. Never equate a successful `write` with a confirmed transaction on the peer.

### 4.2. One Pending Read and One Pending Write

On `AsynchronousSocketChannel`, one pending read and one pending write may coexist on the same socket; however, **never have two outstanding reads** or two outstanding writes. Violating this triggers `ReadPendingException` and `WritePendingException`. Thus each session typically maintains an inbound buffer and a **bounded outbound queue**, submitting the next write **after completion** of the prior write.

`ByteBuffer` carries mutable state: never modify `position/limit`, `flip()`, `clear()`, or mutate bytes of a buffer while I/O is pending. After cancel/close, the Javadoc warns underlying I/O and buffer state may be unclear. If uncertain, discard the buffer per policy instead of blindly resending.

### 4.3. Half-Close Differs from Full Close

~~~java
peer.shutdownOutput();
~~~

This call closes the peer's **sending** direction; the client can read remaining bytes and then observe `-1` (EOF). The peer's receiving direction can stay active if not shut down. This is *half-close*, distinct from `peer.close()`.

Use half-close only when it matches the protocol. With keep-alive, TLS, or multiplexed streams, follow protocol-defined closure procedures; never treat TCP EOF as a business ACK or "transaction committed" signal.

## 5. Phase C — Close Channels and Resolve Pending Operations

Calling `AsynchronousSocketChannel.close()` closes the corresponding connection; uncompleted asynchronous operations on that channel fail with `AsynchronousCloseException`. New operations initiated after close cannot proceed normally; handle `ClosedChannelException` or the corresponding provider error.

| Case | During Shutdown Path | Required Action |
| --- | --- | --- |
| `AsynchronousCloseException` | Often an intentional outcome when closing an active I/O channel | Transition state as terminated; do not unconditionally log as a `RUNNING` error |
| `ClosedChannelException` | New operation after close | Prevent new submissions; fix lifecycle bug if unexpected |
| `AcceptPendingException` | Two concurrent accepts | Re-arm only after previous completes |
| `ReadPendingException` / `WritePendingException` | Two pending ops in same direction | Per-connection state machine and queue |
| `ExecutionException` | Future completed with error | Inspect `getCause()` instead of swallowing |
| `InterruptedException` | Waiting thread interrupted | Restore interrupt or propagate, then clean up |
| `TimeoutException` | `Future.get(timeout)` expired | I/O may still be pending; apply force-close policy |
| `CancellationException` | Future cancelled | Do not infer bytes were not transferred |
| `IOException` | Network/provider error | Settle request outcome and close/clean up |

**Settling callbacks** is essential: if closing turns a pending read/write into `failed`, the handler must report failure to the promise/request and remove the session when appropriate. Never merely log and leave a caller waiting forever on an unsettled `CompletableFuture`.

### 5.1. `Future.cancel(true)` Is Not a Rollback

The `AsynchronousChannel` Javadoc states cancellation may fail to abort underlying I/O. `cancel(true)` may close the channel depending on the implementation, failing other operations; buffers in use may already have been partially modified.

During shutdown, avoid a strategy of "cancel all Futures, then reuse buffers and resend everything." For critical protocols, rely on request IDs, deduplication, transaction states, and policy-driven client retries to avoid duplicate side effects.

### 5.2. Idempotent Close and Ownership of Accepted Sockets

A session must implement an **application-state idempotent** `close` (no duplicate callback/outcome emission) and always remove itself from the registry even if I/O fails. Calling `close` repeatedly on an already-closed channel does not start a new I/O session, though cleanup code must still handle potential `IOException`s.

Accepted peers **do not automatically close when the listener closes**. Ensure listener ownership and session ownership neither overlap destructively nor leave gaps.

## 6. Phase D — `AsynchronousChannelGroup.shutdown()`, `shutdownNow()`, and `awaitTermination()`

`AsynchronousChannelGroup` owns a thread pool to process asynchronous I/O completions and dispatch `CompletionHandler`s. Java SE 21 clearly distinguishes:

| API | Meaning |
| --- | --- |
| `group.shutdown()` | Starts orderly shutdown; forbids creating **new** channels bound to the group |
| `group.isShutdown()` | Whether the group has been marked shut down |
| `group.isTerminated()` | Group has released channels/handlers/resources and its associated pool has terminated |
| `group.awaitTermination(timeout,unit)` | Waits up to a duration for termination; returns true/false |
| `group.shutdownNow()` | Force-closes all open channels in the group; **does not** attempt to interrupt currently executing callback threads |
| `withFixedThreadPool(n, factory)` | Group with a fixed number of pool threads |
| `withThreadPool(executor)` | Group using a supplied executor; group manages shutting down the pool on termination |
| `withCachedThreadPool(executor, initialSize)` | Group using a pool that can spawn additional threads on demand |

### 6.1. `shutdown()` Does Not Automatically Close Sessions

During orderly group shutdown, **existing** channels can continue processing requests/responses. The group terminates only once:

1. All asynchronous channels bound to the group have closed.
2. All currently running completion handlers have finished.
3. Other group resources have been released.
4. The associated pool has terminated.

Calling `group.shutdown()` and expecting `awaitTermination` to return `true` while a listener or peer remains open is wrong. You must close server-owned channels. The complete example below proves **`group.isShutdown()==true` while `peer.isOpen()==true` and TCP I/O still succeeds**.

### 6.2. `shutdownNow()` Force-Closes Channels, Not "Kills All Handlers"

Per the Javadoc, `group.shutdownNow()` effectively force-closes all open channels in the group. However, it **makes no attempt to interrupt** threads actively executing `CompletionHandler`s. Therefore a long synchronous or deadlocked handler can still block termination.

Never block for long using `Future.get()` or `awaitTermination()` inside pool callbacks themselves; let a dedicated coordinator thread orchestrate shutdown.

### 6.3. Do Not Arbitrarily Shut Down a Group's External Executor

If code creates:

~~~java
ExecutorService executor = Executors.newFixedThreadPool(4);
AsynchronousChannelGroup group =
        AsynchronousChannelGroup.withThreadPool(executor);
~~~

This is an illustrative snippet, not a full program. The Javadoc specifies this executor **should be dedicated exclusively to the group**; calling `executor.shutdown()` or `shutdownNow()` externally while the group uses it yields **unspecified** results. The group orderly shuts down the executor upon group termination. If another service shares that executor, ownership was broken from the start.

Never stop the JVM default group to stop one listener; never stop a shared group while another service still needs it.

### 6.4. Sequence for a Server-Owned Group

~~~java
// Illustrative; variables and session registry are defined externally.
listener.close();
// Stop accepting new jobs; drain and close all accepted sockets.
group.shutdown();

boolean terminated = group.awaitTermination(5, TimeUnit.SECONDS);
if (!terminated) {
    group.shutdownNow();
    terminated = group.awaitTermination(5, TimeUnit.SECONDS);
}
// Report outcome; never assume true after timeout.
~~~

Do not blindly copy 5 seconds into every production server: deadlines must reflect operational requirements, session counts, and protocol semantics. When `awaitTermination` returns `false`, the server **is not confirmed fully stopped**.

### 6.5. Group Shut Down While Listener Remains Open?

The `AsynchronousServerSocketChannel` Javadoc states that if the group has shut down and an accept completes with a new connection, that connection is closed and the operation may fail with an `IOException` caused by `ShutdownChannelGroupException`. This reinforces the sequence **stop and close the listener first; do not keep accepting in a shut-down group**.

## 7. Runnable Java 21 Program: Graceful Shutdown Over Loopback

This test creates server and client **in the same JVM** using the loopback address and port `0` (OS assigns port), with no Internet calls.

It follows this exact sequence:

1. Create **a custom `AsynchronousChannelGroup`** with `withFixedThreadPool(4,...)`.
2. Open listener and client in the group; server initiates an `accept`, client connects to it.
3. Obtain the accepted peer.
4. Start a second accept, **create no second client**, then call `listener.close()`.
5. Verify the pending accept Future fails with `AsynchronousCloseException`.
6. Call `group.shutdown()` and confirm the peer stays open.
7. Exchange request `ping` and response `ok` inside the **already `isShutdown` group**.
8. Peer calls `shutdownOutput()`, client reads `-1` EOF.
9. Close peer/client/listener, call `group.awaitTermination`, and confirm `true`.
10. In `finally`, if the group is not terminated, call `shutdownNow()` to prevent leaks and wait boundedly.

The program uses two helpers to read exact `N` bytes and write until `ByteBuffer` drains so it **never assumes one TCP read/write handles a whole logical message**. The 5-second timeout in the demo bounds test execution, not an application SLA.

Create the file `src/main/java/demo/GracefulAsyncShutdownExample.java`:

~~~java
package demo;

import java.io.IOException;
import java.net.InetAddress;
import java.net.InetSocketAddress;
import java.nio.ByteBuffer;
import java.nio.channels.AsynchronousChannelGroup;
import java.nio.channels.AsynchronousCloseException;
import java.nio.channels.AsynchronousServerSocketChannel;
import java.nio.channels.AsynchronousSocketChannel;
import java.nio.charset.StandardCharsets;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;

public final class GracefulAsyncShutdownExample {
    private GracefulAsyncShutdownExample() {}

    static int writeAll(AsynchronousSocketChannel channel, String message)
            throws Exception {
        ByteBuffer buffer = ByteBuffer.wrap(
                message.getBytes(StandardCharsets.UTF_8));
        int total = 0;
        while (buffer.hasRemaining()) {
            int n = channel.write(buffer).get(5, TimeUnit.SECONDS);
            if (n <= 0) {
                throw new IOException("Write made no progress");
            }
            total += n;
        }
        return total;
    }

    static String readExactly(AsynchronousSocketChannel channel, int bytes)
            throws Exception {
        ByteBuffer buffer = ByteBuffer.allocate(bytes);
        while (buffer.hasRemaining()) {
            int n = channel.read(buffer).get(5, TimeUnit.SECONDS);
            if (n == -1) {
                throw new IOException("EOF before message complete");
            }
            if (n == 0) {
                throw new IOException("Read made no progress");
            }
        }
        buffer.flip();
        return StandardCharsets.UTF_8.decode(buffer).toString();
    }

    public static void main(String[] args) throws Exception {
        AsynchronousChannelGroup group =
                AsynchronousChannelGroup.withFixedThreadPool(
                        4, task -> new Thread(task, "graceful-demo-io"));
        try {
            AsynchronousServerSocketChannel listener =
                    AsynchronousServerSocketChannel.open(group);
            try {
                listener.bind(new InetSocketAddress(
                        InetAddress.getLoopbackAddress(), 0));
                try (AsynchronousSocketChannel client =
                        AsynchronousSocketChannel.open(group)) {
                    Future<AsynchronousSocketChannel> accepted = listener.accept();
                    client.connect(listener.getLocalAddress())
                            .get(5, TimeUnit.SECONDS);

                    try (AsynchronousSocketChannel peer =
                            accepted.get(5, TimeUnit.SECONDS)) {
                        System.out.println("client-connected=true");
                        System.out.println("accepted-peer-open=" + peer.isOpen());

                        Future<AsynchronousSocketChannel> waiting = listener.accept();
                        listener.close(); // Stop accepting; keep peers alive.

                        try {
                            AsynchronousSocketChannel unexpected =
                                    waiting.get(5, TimeUnit.SECONDS);
                            unexpected.close();
                            throw new AssertionError("Unexpected connection");
                        } catch (ExecutionException error) {
                            if (!(error.getCause() instanceof AsynchronousCloseException)) {
                                throw error;
                            }
                            System.out.println("pending-accept-closed=true");
                        }
                        System.out.println("listener-open=" + listener.isOpen());

                        group.shutdown(); // Does not close existing peers.
                        System.out.println("group-is-shutdown=" + group.isShutdown());
                        System.out.println("peer-still-open=" + peer.isOpen());

                        System.out.println("client-written=" + writeAll(client, "ping"));
                        System.out.println("peer-received=" + readExactly(peer, 4));

                        System.out.println("peer-written=" + writeAll(peer, "ok"));
                        System.out.println("client-received=" + readExactly(client, 2));

                        peer.shutdownOutput();
                        System.out.println("client-eof=" + client.read(
                                ByteBuffer.allocate(1)).get(5, TimeUnit.SECONDS));
                    }
                }
            } finally {
                listener.close(); // Idempotent, even after normal stop.
            }

            boolean terminated = group.awaitTermination(5, TimeUnit.SECONDS);
            System.out.println("group-terminated=" + terminated);
            if (!terminated) {
                throw new IOException("Group did not terminate in time");
            }
        } finally {
            if (!group.isTerminated()) {
                group.shutdownNow();
                group.awaitTermination(5, TimeUnit.SECONDS);
            }
        }
    }
}
~~~

**Compile and run with JDK 21** from the directory containing `src/`:

~~~sh
javac --release 21 -encoding UTF-8 -Xlint:all -d out src/main/java/demo/GracefulAsyncShutdownExample.java
java -cp out demo.GracefulAsyncShutdownExample
~~~

**Exact stdout observed on Windows loopback:**

~~~text
client-connected=true
accepted-peer-open=true
pending-accept-closed=true
listener-open=false
group-is-shutdown=true
peer-still-open=true
client-written=4
peer-received=ping
peer-written=2
client-received=ok
client-eof=-1
group-terminated=true
~~~

### 7.1. Milestone Analysis

**`client-connected=true`:** `client.connect(...).get(...)` completed successfully. The client channel is connected; no data is sent before connect finishes.

**`accepted-peer-open=true`:** `server.accept()` completed and returned a separate, open peer.

**`pending-accept-closed=true`:** no second client was created, so the pending accept was terminated by `listener.close()`; `Future.get` throws `ExecutionException` wrapping `AsynchronousCloseException`. If another client raced in just before close, the accepted socket could succeed; production programs need a cleanup branch for that case.

**`listener-open=false`:** the listener is closed and no longer accepts new connections. Already-accepted peers were **not** closed automatically.

**`group-is-shutdown=true`:** `group.shutdown()` marked the group for orderly shutdown. It neither kills handler threads nor closes existing peers attached to the group.

**`peer-still-open=true`:** the peer remains open after `group.shutdown`, showing sockets require separate lifecycle management.

**`client-written=4`, `peer-received=ping`:** sending/reading four bytes of `ping` over the existing connection after `group.shutdown`; helpers handle partial I/O.

**`peer-written=2`, `client-received=ok`:** the reverse direction still works. Closing the listener does not break the old peer's stream.

**`client-eof=-1`:** after `peer.shutdownOutput()` and consuming data, an extra client read sees EOF. This is TCP half-close, not an application guarantee that a transaction was ACKed.

**`group-terminated=true`:** once every channel closes, the group finishes and returns true before the test deadline. The group's associated thread pool also terminates per contract.

### 7.2. Why Is the Group Shut Down Before Sending the Request?

The program **deliberately does so to verify an important property**: `group.shutdown()` does not close accepted peers. In production, the usual order is **stop listener → drain requests → close peers → shut down group**. Still, marking the group shut down early is valid if existing channels need not open new peers and lifecycles are controlled. Never turn this test ordering into advice to always shut down the group first if the server's protocol still opens new channels.

### 7.3. Role of `finally` and Try-With-Resources

- The listener uses `try/finally` because it needs to `close()` **early** to stop accepting before the method ends.
- Client and accepted peer use try-with-resources to close automatically when their blocks exit.
- The group is finalized via `shutdown/awaitTermination`; it does not need or implement try-with-resources like channels in the example.
- On unexpected errors, the group's `finally` calls `shutdownNow()` to force-close live channels and waits boundedly. Never assume a forced close means the response reached the client.

The code was checked with `javac --release 21 -Xlint:all` to avoid even compiler warnings about calling explicit `close()` on a resource declared directly inside try-with-resources.

## 8. Designing for a Server With Many Sessions

The test has only one accepted peer. A production server needs a **session registry** and a lifecycle coordinator; it cannot hold just a single `peer` variable.

A typical state machine:

~~~text
RUNNING
  accept callback -> register peer -> start session
  read callback   -> parse frame -> submit bounded job
  write callback  -> update outbound queue

QUIESCING
  stopping=true
  close listener
  accept callback: newly accepted peer must be registered or closed
  reject new business requests on old sessions

DRAINING
  existing in-flight requests finish
  outbound responses flush under deadline
  sessions close and leave registry

FORCING
  deadline exceeded
  force-close remaining peers and cancel/settle promises
  group.shutdownNow() if group is exclusively owned

TERMINATED
  group.awaitTermination completed or explicit failure recorded
  no unowned sessions, no pending business tasks silently orphaned
~~~

### 8.1. Session Lifecycle Ownership

A session may hold:

- `AsynchronousSocketChannel`.
- Inbound/outbound buffers and frame parser.
- Bounded outbound queue.
- Request IDs, in-flight counters, and promises.
- Deadline/timeout and `closing` flag.
- Close-once connection handling and callback cleanup.
- A `beginDrain()` method and an application-level idempotent `close()`.

**Never keep the session registry using only weak references** expecting the garbage collector to close sockets before shutdown. Once a peer is accepted, maintain strong ownership, explicit cleanup, and outcome verification.

### 8.2. Race With the Accept Callback

Example where the listener accepts a new peer right during stop:

~~~text
Thread A: accept completed(peer)
Thread B: stopping=true; snapshot(registry)
Thread B: close all peers in snapshot
Thread A: registry.add(peer) -> if unsynchronized, peer leaks
~~~

The fix is synchronizing the **peer-acceptance decision** with taking the shutdown snapshot/state transition, or serializing lifecycle operations. `AtomicBoolean stopping` is useful yet **insufficient on its own** to ensure no accepted peer is missed if registration is unsynchronized.

### 8.3. Callbacks Must Not Block for Long

Completion handlers run on the group's pool; if a callback calls `awaitTermination` or waits indefinitely on another Future on the same pool, the group may fail to complete needed callbacks. Keep handlers short: record bytes/results/errors, advance one valid I/O step, or offload heavy work to a separate business executor with backpressure.

Never submit new I/O once a session enters `closing`, except allowed protocol-termination steps. Never re-arm `listener.accept(...)` after `stopping/close`.

### 8.4. Handling Indeterminate Business Outcomes

For example, the server committed a transaction yet had not finished sending the response when forceful shutdown occurred. The client does not know whether the request succeeded. **Business outcomes cannot be inferred** from `AsynchronousCloseException` or `Future.cancel(true)`.

Where business accuracy matters, use request IDs, idempotency/deduplication, transaction records, status-check endpoints, and application-layer ACKs. Graceful shutdown reduces dropped responses, yet does not replace crash/power-loss recovery.

## 9. Timeouts, Interrupted Shutdown, and Forced Fallback

A shutdown coordinator should use **one overall deadline**, e.g., computed via `System.nanoTime()` for remaining intervals, rather than calling `awaitTermination(30s)` repeatedly and exceeding the intended total wait.

When calling `awaitTermination(timeout,unit)`:

- Returns `true`: the group terminated.
- Returns `false`: wait expired, **not** that the group terminated.
- Throws `InterruptedException`: the coordinating thread was interrupted; restore the flag or propagate while still ensuring safe cleanup.

On forced shutdown, log active peer counts, unfinished requests, elapsed wait time, and close errors. After `shutdownNow()`, running callbacks may still be executing; wait boundedly again and report if termination still did not complete.

**Never treat `System.exit(0)` as a reliable cleanup mechanism while pools still have work.** Process kills or power loss bypass graceful shutdown altogether; persistence/recovery must be designed independently.

### 9.1. Is a JVM Shutdown Hook Enough?

`Runtime.addShutdownHook(Thread)` can ask the app to stop during normal JVM shutdown, yet it does not run in all situations (e.g., forceful process kill or power loss). A hook should **trigger stop and wait boundedly**, avoid hanging forever, and never assume loggers/networks/DBs remain healthy. Avoid scattering overlapping shutdown logic across multiple hooks without clear ordering.

### 9.2. When to Use `shutdownInput()` / `shutdownOutput()`?

Half-close should only be used when matching the protocol's send/receive sequence. If the server sends "shutting down" over a TCP connection, never call `shutdownOutput()` **before** the outbound queue flushes successfully; otherwise the response gets truncated. Conversely, never hold a connection forever if the client stops reading and the deadline expires.

## 10. Common Shutdown Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Calling only `group.shutdown()` | Existing channels stay open; `awaitTermination` may time out | Close listener/sessions separately |
| Calling `shutdownNow()` right at the start | Cuts off I/O before responses finish | Drain first, force when needed |
| Closing listener assuming all peers closed | Accepted sockets leak | Session registry and explicit close |
| Not stopping `accept` re-arming | Continues accepting connections during stop | `stopping` flag + `listener.close` |
| Ignoring successful accept branch near shutdown | New socket has no owner | Cleanup/registry in all branches |
| Waiting for drain forever | Deploy hangs due to idle client | Global deadline |
| Calling group shutdown on another service's group | Disrupts other channels | Clear group ownership |
| Shutting down pool passed to group while active | Undefined API behavior | Let group manage pool termination |
| Treating `isShutdown()` as `isTerminated()` | Reports stopped while resources remain | `awaitTermination()` and status checks |
| Blocking inside completion callbacks | Starves pool, prevents shutdown completion | Separate coordinator, fast handlers |
| Swallowing `failed(...)` | Request promise hangs | Propagate outcome/cleanup |
| Reusing `ByteBuffer` after cancel/timeouts | Races / indeterminate bytes | Discard or reuse only when proven safe |
| Treating socket close as response received | Missing application ACK | Use protocol/transaction |
| Two outstanding accepts | `AcceptPendingException` | One accept at a time |
| Two pending writes on one peer | `WritePendingException` | Outbound queue |
| Not handling `InterruptedException` | Coordinator thread resists stopping | Restore/propagate and clean up |
| No handling when `awaitTermination` returns `false` | Leaking group/threads | Force fallback, report accurately |
| Testing solely with `Thread.sleep` | Non-deterministic | Await specific Futures/conditions |
| Assuming graceful shutdown always runs on process death | False | Separate persistence/recovery |

## 11. Exercises With Answers

**Question 1.** Does closing the listener close all already-accepted `AsynchronousSocketChannel`s?  
**Answer:** No. Accepted peers are separate channels requiring a session manager to own and close them individually.

**Question 2.** When `accept()` is pending and the listener is closed, what can the Future produce?  
**Answer:** If accept had not succeeded yet, the operation fails with `AsynchronousCloseException` (via `ExecutionException.getCause()`). If accept completed before close, the Future may return the peer; close or register that peer.

**Question 3.** Does `group.shutdown()` close all channels?  
**Answer:** No. It prevents creating new channels bound to the group; existing channels can continue operating.

**Question 4.** Does `group.shutdownNow()` interrupt running handlers?  
**Answer:** No. The API closes channels; it makes no attempt to interrupt threads executing `CompletionHandler`s.

**Question 5.** When is a group truly terminated?  
**Answer:** When all bound channels close, running handlers finish, and resources/pools are released; verify via `awaitTermination`/`isTerminated`.

**Question 6.** If an idle client holds a connection open with no requests, should the server wait forever to be graceful?  
**Answer:** No. Define a shutdown deadline and close the connection per policy once expired.

**Question 7.** If `group.awaitTermination(5,SECONDS)` returns `false`, can you report "all threads stopped"?  
**Answer:** No. The group has not terminated within the wait; use a fallback and report the true status.

**Question 8.** Why could the demo still write/read `ping`/`ok` after the group was shut down?  
**Answer:** Existing channels can still perform I/O after orderly `shutdown()`; group shutdown does not close sockets.

**Question 9.** When an accept callback arrives after stopping, what should you do with the peer?  
**Answer:** Never abandon the peer; if new connections are rejected, close it immediately, or register it with synchronization to be drained.

**Question 10.** Does `AtomicBoolean stopping` alone guarantee no race with the session registry?  
**Answer:** Not by itself. Synchronize the accept/register decision with the shutdown snapshot or serialize lifecycle transitions.

**Question 11.** Why not call `awaitTermination` directly inside a `CompletionHandler`?  
**Answer:** The handler occupies a completion pool thread; blocking there can prevent other handlers from running and delay termination.

**Question 12.** Is `peer.shutdownOutput()` a full close or a half-close?  
**Answer:** A sending-direction half-close. The peer can read EOF after leftover bytes; the socket is not necessarily closed completely.

**Question 13.** Does `Future.cancel(true)` guarantee sent bytes are rolled back?  
**Answer:** No. I/O may already have had partial effects and cancellation is provider-dependent; rely on protocols/idempotency.

**Question 14.** After a group terminates, what happens to a dedicated executor passed via `withThreadPool`?  
**Answer:** The group owns its lifecycle and orderly shuts down that executor upon termination. Closing the executor early while the group is active is unspecified.

**Question 15.** Why doesn't a successful response write prove the client processed the transaction?  
**Answer:** Write only reflects local I/O outcome; transaction/application ACKs require an explicit protocol exchange.

**Question 16.** Why test closing a pending accept?  
**Answer:** To ensure the server settles waiting operations and leaves no stranded handlers/Futures or leaked resources after shutdown.

## 12. Code Review Checklist

- [ ] Are `RUNNING`/`QUIESCING`/`DRAINING`/`FORCING`/`TERMINATED` states present, with idempotent stop?
- [ ] Is the stop flag set before stopping accept, and is the listener closed by the right owner?
- [ ] Does the accept callback cover both success and failure branches and resolve races with `stopping`?
- [ ] Are accepted peers registered or closed, leaving zero orphan sockets?
- [ ] Are new business requests rejected on existing connections?
- [ ] Is there a deadline rather than waiting indefinitely on idle clients?
- [ ] Are in-flight requests/outbound buffers drained or reported as forced failures?
- [ ] Does session cleanup remove entries from the registry on both success and error?
- [ ] Are long blocks avoided inside `CompletionHandler`s?
- [ ] Are two pending accepts avoided, as well as two pending reads/writes in the same direction?
- [ ] Is `ByteBuffer` left untouched while I/O is pending?
- [ ] Are listener close, peer close, `shutdownOutput`, and group shutdown clearly distinguished?
- [ ] For custom owned groups: orderly `shutdown`, `awaitTermination`, and forced fallback when needed?
- [ ] Do you avoid stopping the default group or an external executor while in use by the group?
- [ ] Is `isTerminated` checked before reporting the group released?
- [ ] Are pending I/O outcomes settled when a channel closes without swallowing `failed`?
- [ ] Do you avoid treating I/O cancellation as rollback, using idempotency/ACKs for business integrity?
- [ ] Are loopback, callback races, slow clients, half-close, pending accept, and forced stop tested?
- [ ] Do tests avoid relying on `Thread.sleep` to infer all tasks have finished?
- [ ] Are only supported Java NIO.2 APIs used, avoiding obsolete/legacy knowledge?

## 13. Official Documentation

- [Java SE 21 — AsynchronousChannelGroup](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/nio/channels/AsynchronousChannelGroup.html): group/pool ownership, `shutdown`, `shutdownNow`, and `awaitTermination`.
- [Java SE 21 — AsynchronousServerSocketChannel](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/nio/channels/AsynchronousServerSocketChannel.html): `bind`, `accept`, pending accepts, close, group shutdown interactions.
- [Java SE 21 — AsynchronousSocketChannel](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/nio/channels/AsynchronousSocketChannel.html): connected channels, `read/write`, `shutdownOutput`, pending limits.
- [Java SE 21 — AsynchronousChannel](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/nio/channels/AsynchronousChannel.html): pending I/O on close, cancellation, and buffers.
- [Java SE 21 — CompletionHandler](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/nio/channels/CompletionHandler.html): `completed`/`failed` callbacks.
- [Java SE 21 — AsynchronousCloseException](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/nio/channels/AsynchronousCloseException.html): I/O affected by close.
- [Java SE 21 — ShutdownChannelGroupException](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/nio/channels/ShutdownChannelGroupException.html): creating channel when group is shut down.
- [Java SE 21 — ExecutorService](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/ExecutorService.html): lifecycle of application-owned executors.
- [Java SE 21 — Future](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/Future.html): `get`, `cancel`, and outcomes.
- [Java SE 21 — ByteBuffer](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/nio/ByteBuffer.html): `position`, `remaining`, `flip`, and buffer state.

**Conclusion:** Shutdown of an asynchronous Java server must be organized in the order **stop accepting → block new requests → drain/close accepted peers → shut down owned group → await termination → force fallback on timeout**. `listener.close()`, `group.shutdown()`, and `group.shutdownNow()` have **different contracts** and are not interchangeable. Having lifecycle states, deadlines, a registry, and proper error/callback handling minimizes resource leaks and prevents falsely claiming responses were delivered when the application stops.