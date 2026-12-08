# Thread Safety and Slow Receiver Throttling

WebSocket lets Java web applications on Apache Tomcat hold long-lived bidirectional connections with browsers or other clients. After HTTP Upgrade, the server can proactively push events without clients continuously polling. However, this design exposes two issues that short-lived HTTP endpoints rarely encounter: **multiple threads can concurrently act on a single connection's state**, and **a slow-reading client can cause server memory or send resources to grow uncontrollably**.

A market-price endpoint might receive 100 updates/second while a user's device can only consume 20 updates/second. If the application keeps pushing the remaining 80 updates into an unbounded queue, the queue grows even while Tomcat has plenty of CPU. If multiple producers call `session.getBasicRemote().sendText(...)` on the same connection concurrently, sending can throw state errors or block threads. If `getAsyncRemote()` is used while ignoring `SendHandler`, the application merely shifts the problem from blocking to an uncontrolled sequence of send operations.

This lesson belongs to the **WebSocket** chapter in the Apache Tomcat operations module. It explains Jakarta WebSocket's thread-safety contract, isolating per-connection state, serial sending, backpressure models, slow-receiver policies, Tomcat timeout configurations, a bounded-queue Java example, monitoring, load testing, and production incident handling.

Examples use the `jakarta.websocket.*` namespace appropriate for modern Tomcat (such as Tomcat 11). Do not copy directly to Tomcat 9 because that branch uses the `javax.websocket.*` namespace; check your actual API and container versions.

## 1. Differences between WebSocket and short-lived HTTP requests

In regular HTTP, a Servlet request ends once the server finishes writing the response. WebSocket begins with an HTTP Upgrade; after the handshake succeeds, Tomcat retains a `jakarta.websocket.Session` representing the conversation with the client.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant T as Tomcat WebSocket Container
    participant E as Endpoint
    participant P as External producer

    C->>T: HTTP GET + Upgrade: websocket
    T-->>C: 101 Switching Protocols
    T->>E: @OnOpen(Session)
    C->>T: Text/Binary message
    T->>E: @OnMessage(...)
    P->>E: New data to send
    E->>T: RemoteEndpoint.Async.sendText(...)
    T-->>C: WebSocket frame
    T->>E: SendHandler completion
    C->>T: Close frame or disconnect
    T->>E: @OnClose / @OnError
~~~

WebSocket Session differs from `jakarta.servlet.http.HttpSession`:

- WebSocket `Session` represents **one open WebSocket connection**.
- `HttpSession` holds HTTP state such as login/session cookies and can span multiple requests.
- One user can open multiple WebSocket connections across multiple tabs; each connection needs its own outbound queue and state.
- Once WebSocket closes, that `Session` must no longer be used as a valid sending channel.

Many concurrent connections mean the server holds sockets, buffers, connection metadata, and application state for each peer. Costs are no longer confined to the lifespan of a single HTTP request.

## 2. Thread-safety contract of Jakarta WebSocket

Reading the API contract carefully avoids two equally wrong claims: “each WebSocket always runs on one fixed thread” and “Session is thread-safe so everything related is also thread-safe.”

### 2.1 Endpoint instances and callbacks

With standard endpoint instantiation, each client connection gets its own endpoint instance. Jakarta WebSocket guarantees an endpoint instance **will not be invoked concurrently by more than one container callback thread for the same active connection**. A session's `MessageHandler` is also called by the container on at most one thread at a time.

That does **not** mean callbacks always run on the same Java thread, nor does it protect when:

- A `Configurator.getEndpointInstance(...)` returns a singleton shared across connections.
- An external scheduler or message broker callback accesses the endpoint/state.
- An async send's `SendHandler` runs on a different thread from the initiating thread.
- A static field/Map/counter is mutated by multiple endpoint instances.
- `@OnClose`, timeouts, application cleanup, and external producers contend with one another.

Therefore, per-connection state still needs explicit synchronization at boundaries with **other asynchronous sources**.

### 2.2 A thread-safe Session does not make attribute objects thread-safe

The `Session` Javadoc allows multiple threads to call its methods; the implementation must maintain the integrity of the session's mutable properties. However, if the application puts an `ArrayList` or mutable DTO into `session.getUserProperties()` and multiple threads mutate that object, the container **does not automatically lock** that business logic.

~~~java
// Unsafe if multiple producers mutate the same ArrayList concurrently.
List<String> history =
        (List<String>) session.getUserProperties().get("history");
history.add(newEvent);
~~~

Replace with one of: updating only from one owner thread, properly scoped synchronization, concurrent structures, immutable snapshots, or message passing. Choose based on business consistency and ordering; merely switching every collection to `ConcurrentHashMap` does not solve composite race conditions.

### 2.3 Shared registries must have an explicit lifecycle

Example tracking connections for broadcasting:

~~~java
import jakarta.websocket.Session;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ConcurrentMap;

final class LivePeers {
    private final ConcurrentMap<String, PeerOutbox> peers =
            new ConcurrentHashMap<>();

    void add(Session session, PeerOutbox outbox) {
        peers.put(session.getId(), outbox);
    }

    void remove(Session session) {
        PeerOutbox removed = peers.remove(session.getId());
        if (removed != null) {
            removed.stop();
        }
    }

    void broadcast(String event) {
        for (PeerOutbox peer : peers.values()) {
            peer.offer(event);  // Never perform blocking sends inside the loop.
        }
    }
}
~~~

`PeerOutbox` will be defined concretely later. This example assumes the registry has **application-instance scope**, managed via the web application's lifecycle. Do not keep static registries alive across redeploys; old sessions, executors, and classloaders can be retained and cause memory leaks. Additionally, `ConcurrentHashMap.values()` allows iteration amid concurrent adds/removes; it is not an atomic broadcast snapshot. If strict “all subscribers at time T” consistency is required, define a dedicated contract.

## 3. Concurrent sends: Basic and Async are not the same

Jakarta WebSocket provides two sending paths:

| API | Characteristics | Concurrency concerns |
|---|---|---|
| `session.getBasicRemote().sendText(text)` | Synchronous send; may block until written to underlying connection | Concurrent calls while a send is in progress can throw `IllegalStateException` |
| `session.getAsyncRemote().sendText(text)` | Asynchronous initiation returning `Future<Void>` | Must observe completion/failure; never fire-and-forget indefinitely |
| `session.getAsyncRemote().sendText(text, handler)` | Asynchronous initiation receiving `SendResult` via callback | Callback may run on another thread; synchronize state and bound outstanding sends |
| `sendBinary(ByteBuffer)` | Binary send, synchronous or async | Never modify/reuse `ByteBuffer` until send completes |

Per the Javadoc, `RemoteEndpoint.Basic` can throw `IllegalStateException` if the connection is busy sending another message. Even if an implementation serializes certain operations internally, applications should not rely on that to design an entire system.

### Anti-pattern: multiple threads sending directly to the same Session

~~~java
// DO NOT: multiple producers may invoke concurrently.
void notifyClient(Session session, String event) throws IOException {
    session.getBasicRemote().sendText(event);
}
~~~

If multiple schedulers, Kafka consumers, or HTTP callbacks call `notifyClient` simultaneously, they contend on the remote endpoint. Even if serialized with `synchronized(session)`, all producers end up waiting at the speed of the client's network; thread queues turn into a bottleneck and exhaust thread pools.

### Async does not mean the peer processed the message

`RemoteEndpoint.Async.sendText` initiates sending, while `SendHandler`/`Future` reflects the container finishing writing per the API contract. **There is no guarantee** the peer read, business-processed, or persisted the data just because the callback reported success. Application-layer guarantees require sequence IDs, ACKs, timeouts, and separate replay/resume mechanisms.

Ignoring `SendResult` loses signals of broken connections or send timeouts. Starting new sends too rapidly without capping outstanding operations builds pressure in buffers, callbacks, and internal container state.

### Practical recommendation

For each WebSocket connection, establish a **serialization boundary**:

1. Producers may only **enqueue** a size-bounded message.
2. A single coordinator initiates the next message.
3. At most **one application data send awaiting completion** per connection.
4. Only after successful completion is the next send initiated.
5. On send error, timeout, or full queue: stop sending and enforce the slow-client policy.

This makes behavior easier to test, preserves FIFO order matching application enqueue order, and prevents multiple application threads from competing directly on the remote endpoint. Ping/pong, close, WebSocket control frames, and internal container behaviors remain managed by the WebSocket stack; do not treat this queue as a global lock on all control frames.

## 4. What does “slow receiver” mean?

A slow receiver (slow consumer) is a peer consuming data **slower than the server produces data destined for that peer** over a sustained period. Causes include:

- Low client bandwidth, high latency, packet loss, or small TCP windows.
- Client moved to a background tab, weak CPU, or blocked JavaScript event loop.
- Client intentionally not reading or reading minimally to tie up server resources.
- Oversized frames/JSON, heavy codecs, or compression increasing CPU/memory cost.
- A topic emitting data faster than the UI actually needs.
- Proxy/TLS buffers and idle timeouts altering effective throughput sharply.

Tomcat cannot force a browser to process messages faster by growing its thread pool. If the TCP socket cannot write fast enough, blocking sends wait; async sends stay pending; if the application keeps generating payloads, memory grows in application queues or other buffer layers.

### Distinguishing three backlog stages

~~~text
Message producer
      |
      v
[Application outbound queue]  -- A: send not yet initiated
      |
      v
[Async send in progress]      -- B: Tomcat/transport has not finished writing
      |
      v
[Network / proxy / TCP]       -- C: data in transit
      |
      v
[Browser WebSocket handler]   -- D: received, not necessarily processed yet
~~~

Capping queue A does not automatically bound all memory inside B/C. Conversely, configuring a send timeout does not limit **the number of messages waiting in A**. Effective throttling must address producer rate, queue capacity, send duration, and data priority.

## 5. Capacity model for queues and heap

Over a short interval, pending bytes for one peer can be approximated as:

\[
Q(t+\Delta t) \approx \max\left(0,\ Q(t) + (\lambda-\mu)\,\overline{s}\,\Delta t\right)
\]

Where:

- `Q`: pending bytes awaiting send.
- `lambda`: messages/second the server enqueues for the peer.
- `mu`: messages/second the peer/transport actually drains, assuming similar message sizes.
- `s-bar`: average message size in bytes.

This is an approximate model: TCP buffers, compression, message size variance, batching, and multi-layer queues can skew measurements. Still, it shows the queue **cannot stabilize** while `lambda` exceeds `mu` for too long.

### Numerical example

Suppose the server emits 100 messages/second, averaging 2 KiB each, while the client consumes only 20 messages/second:

~~~text
Queue buildup rate = (100 - 20) × 2 KiB/s = 160 KiB/s
After 60 seconds   = 9.375 MiB payload alone
After 10 minutes   = 93.75 MiB for one peer
500 similar peers  = ~45.8 GiB payload alone after 10 minutes
~~~

In reality there is also object/String overhead, buffers, thread state, connection metadata, and copying costs. Even a modest fraction of slow clients is enough to trigger abnormal heap growth on a Tomcat instance.

### Queues must be bounded along multiple dimensions

| Limit | Purpose |
|---|---|
| `maxQueuedMessages` | Prevent millions of small objects accumulating |
| `maxQueuedBytes` | Prevent a few large messages dominating heap |
| `maxMessageBytes` | Block oversized individual payloads |
| `maxQueueAgeMillis` | Avoid sending stale, meaningless data |
| `maxInFlight` | Cap outstanding sends, typically 1/peer |
| `sendTimeoutMillis` | Terminate excessively slow sends |
| `globalQueueBudget` | Prevent aggregate peers exhausting process resources |

Exact numbers must be chosen based on SLAs, actual payloads, heap headroom, and concurrent connections. `maxQueuedBytes` usually measures payload bytes only; leave safety margin for JVM metadata and overhead.

## 6. Policies when a client cannot keep up

No single policy fits all event types. Ask: **can messages be dropped or coalesced?** and **how much staleness is acceptable?**

| Data type | Candidate policy | Example |
|---|---|---|
| Latest state value | Coalesce/replace by key, keeping newest | Stock prices, GPS coordinates, CPU %, progress |
| Sampleable telemetry | Drop oldest or sample; include counters/sequences | Real-time charts |
| Events needing full order | Bounded queue; disconnect on overload and resume from event log | Order status change notifications |
| Zero-loss business commands | ACK + durable broker/store, retry/idempotency | Financial transactions or inventory updates |
| Real-time audio/video | Drop stale frames, adapt bitrate/quality | Latency-targeted media streams |
| Confidential/critical data | Never automatically redirect to another client; require re-auth, audit, and dedicated delivery | Sensitive security events |

### Option A — Close connection when threshold exceeded

If the queue exceeds message/byte counts or send timeout fires, the application closes the connection with an appropriate `CloseReason`, such as WebSocket code `1013` (Try Again Later) when the server is temporarily unable to continue serving. The client can reconnect after randomized backoff and, if business requires, resume from the latest sequence.

Strength: keeps memory bounded and stabilizes the system. Weakness: clients may miss events without replay/ACK. Never assume the close frame always reaches the peer when the link is congested.

### Option B — Coalesce or drop stale data

If messages only reflect a latest snapshot, sending every intermediate change is wasteful. Keep at most one pending entry per key and take only the final value when ready to write. However, coalescing changes semantics: message count drops and cross-key ordering is not automatically preserved. Do not use for transactions requiring every event.

### Option C — Throttle producers

Where brokers/clients support flow control, lower publish rates or request snapshots less frequently. With multiple subscribers, separate **system-wide** rate from **single-subscriber** rate: one slow device should not stall all other clients. If a broker uses a durable log, pausing reads/acks per consumer group can affect other streams; place backpressure policies at the right layer.

### Option D — Use durable delivery outside WebSocket

If messages must not be lost, never treat a connection's RAM queue as the sole data source. Use a database/log/broker with retention, emit events with sequences, and let clients request missed slices after reconnecting. WebSocket then serves as the **online transport**, not a durable queue.

## 7. Anti-patterns causing thread and memory bugs

### 7.1 Unbounded fire-and-forget

~~~java
// DO NOT: no limits on outstanding sends or queue policy.
for (String event : events) {
    session.getAsyncRemote().sendText(event);
}
~~~

There is no reliable way to tell which messages succeeded/failed, or how many bytes are queued across layers. Route through a bounded queue and completion handler.

### 7.2 Blocking send inside a broadcast loop

~~~java
// DO NOT: one slow peer blocks the thread and delays every subsequent peer.
for (Session session : allOpenSessions) {
    session.getBasicRemote().sendText(payload);
}
~~~

A for-loop on a producer thread can take many seconds if one receiver stalls. If sending from `@OnMessage`, the handler thread is tied up, increasing latency and exhausting container threads.

### 7.3 Calling Future.get() without a deadline

~~~java
// DO NOT: turns async into indefinite blocking.
session.getAsyncRemote().sendText(payload).get();
~~~

`Future.get()` blocks until completion; without a timeout, many threads can hang. Also never call `get()` inside a callback or on the same executor needed to complete the send.

### 7.4 Using a system-wide synchronized lock

~~~java
// DO NOT: locks all connections just because one peer is sending.
synchronized (globalSendLock) {
    slowSession.getBasicRemote().sendText(payload);
}
~~~

This lock couples every peer to the slowest client's speed. If ordering is needed, design a **per-session single writer**, never a global lock around I/O.

## 8. One-writer-per-session outbound queue algorithm

Reference architecture:

~~~mermaid
flowchart LR
    P1["Broker consumer"] --> O["PeerOutbox.offer()"]
    P2["Scheduler"] --> O
    P3["HTTP callback"] --> O
    O --> Q{"Within queue limits?"}
    Q -->|"Yes"| B["Bounded FIFO per Session"]
    Q -->|"No"| C["Close peer / signal backpressure"]
    B --> W["Only one send in progress"]
    W --> A["AsyncRemote.sendText"]
    A --> H{"SendHandler result"}
    H -->|"OK"| W
    H -->|"Failure/timeout"| C
~~~

Sequence:

1. Every producer calls `offer(String)`; this method performs only fast memory operations without waiting on the network.
2. Under a per-peer lock, check whether the connection is still usable and within budgets.
3. If valid, append the immutable payload to the FIFO. Only the first producer transitions the peer from idle to sending.
4. The coordinator dequeues one message, decrements **queued byte count**, then calls `AsyncRemote.sendText(message, handler)`.
5. Only when the handler succeeds is the next message scheduled. There are never two concurrent data sends for a peer.
6. On error, timeout, queue overflow, or close, mark stopped, clear pending queue, and close/terminate the connection per policy.

This is a **bounded per-peer memory** model. To keep total process memory bounded as well, executors/schedulers must use bounded task queues and rejection policies; never create a thread or an unbounded executor queue per connection.

## 9. Sample code: PeerOutbox with bounded queue and serial sending

This is an illustrative Java 17+ implementation using the `jakarta.websocket` namespace. Each connection owns one `PeerOutbox`; producers may call `offer` concurrently. A shared application-managed `Executor` only executes tasks to **initiate** the next send. Actual I/O uses `AsyncRemote` and a completion handler.

~~~java
import jakarta.websocket.CloseReason;
import jakarta.websocket.Session;

import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.util.ArrayDeque;
import java.util.Objects;
import java.util.concurrent.Executor;
import java.util.concurrent.RejectedExecutionException;

public final class PeerOutbox {
    private static final int MAX_QUEUED_MESSAGES = 128;
    private static final int MAX_QUEUED_BYTES = 256 * 1024;
    private static final int MAX_MESSAGE_BYTES = 32 * 1024;

    private record Message(String text, int bytes) {}

    private final Object lock = new Object();
    private final ArrayDeque<Message> queue = new ArrayDeque<>();
    private final Session session;
    private final Executor coordinator;

    // All state below is accessed only under lock.
    private int queuedBytes;
    private boolean sending;
    private boolean stopped;

    public PeerOutbox(Session session, Executor coordinator) {
        this.session = Objects.requireNonNull(session);
        this.coordinator = Objects.requireNonNull(coordinator);
        this.session.getAsyncRemote().setSendTimeout(5_000L);
    }

    public boolean offer(String text) {
        Objects.requireNonNull(text);

        // Reject oversized messages before allocating UTF-8 arrays.
        if (text.length() > MAX_MESSAGE_BYTES) {
            stopAndClose(CloseReason.CloseCodes.TOO_BIG,
                    "Message too large");
            return false;
        }

        int bytes = text.getBytes(StandardCharsets.UTF_8).length;
        if (bytes > MAX_MESSAGE_BYTES) {
            stopAndClose(CloseReason.CloseCodes.TOO_BIG,
                    "Message too large");
            return false;
        }

        boolean start = false;
        boolean overflow = false;

        synchronized (lock) {
            if (stopped || !session.isOpen()) {
                return false;
            }

            if (queue.size() >= MAX_QUEUED_MESSAGES
                    || queuedBytes + bytes > MAX_QUEUED_BYTES) {
                overflow = true;
            } else {
                queue.addLast(new Message(text, bytes));
                queuedBytes += bytes;

                if (!sending) {
                    sending = true;
                    start = true;
                }
            }
        }

        // Never invoke network I/O while holding lock.
        if (overflow) {
            stopAndClose(CloseReason.CloseCodes.TRY_AGAIN_LATER,
                    "Slow receiver");
            return false;
        }
        if (start) {
            scheduleNext();
        }
        return true;
    }

    private void scheduleNext() {
        try {
            coordinator.execute(this::sendNext);
        } catch (RejectedExecutionException rejected) {
            stopAndClose(CloseReason.CloseCodes.TRY_AGAIN_LATER,
                    "Server overloaded");
        }
    }

    private void sendNext() {
        Message next;

        synchronized (lock) {
            if (stopped) {
                sending = false;
                return;
            }
            next = queue.pollFirst();
            if (next == null) {
                sending = false;
                return;
            }
            queuedBytes -= next.bytes();
        }

        if (!session.isOpen()) {
            stop();
            return;
        }

        try {
            session.getAsyncRemote().sendText(next.text(), result -> {
                if (result.isOK()) {
                    // Schedule the next message only after completion.
                    scheduleNext();
                } else {
                    stopAndClose(
                            CloseReason.CloseCodes.UNEXPECTED_CONDITION,
                            "Send failed");
                }
            });
        } catch (RuntimeException failedToInitiate) {
            stopAndClose(CloseReason.CloseCodes.UNEXPECTED_CONDITION,
                    "Send failed");
        }
    }

    public int queuedMessages() {
        synchronized (lock) {
            return queue.size();
        }
    }

    public int queuedBytes() {
        synchronized (lock) {
            return queuedBytes;
        }
    }

    public void stop() {
        synchronized (lock) {
            stopped = true;
            queue.clear();
            queuedBytes = 0;
            sending = false;
        }
    }

    private void stopAndClose(CloseReason.CloseCode code, String reason) {
        stop();
        try {
            if (session.isOpen()) {
                session.close(new CloseReason(code, reason));
            }
        } catch (IOException | IllegalStateException ignored) {
            // Connection may already be lost; record sanitized metrics/logs.
        }
    }
}
~~~

### Invariants protected by the example

- `queue`, `queuedBytes`, `sending`, and `stopped` are all guarded by a **per-peer** lock, with no global lock.
- At most one data send is initiated per peer before its completion callback is handled.
- The queue holds at most 128 messages and 256 KiB of payload. The in-flight message sits outside the queue and is further capped at 32 KiB. This is not an exact total heap cap, as Java objects and Tomcat buffers add overhead.
- On successful enqueue, producers do not wait on the socket: `offer` merely appends data and schedules. **On the overload branch specifically**, the sample calls `session.close(...)` directly, which may wait on transport/container; if tight producer latency is needed, a production implementation should offload closing to a bounded cleanup executor while preserving fail-closed behavior when overloaded.
- Callbacks may execute on a different thread; they do not read/mutate `queue` directly and instead schedule via the coordinator.
- `sendText` is never called inside `synchronized`, avoiding holding locks across I/O.
- When the executor is overloaded and rejects tasks, the connection closes per policy rather than spilling into another unbounded queue.
- `@OnClose` or subscription cancellation must call `stop()` to release the queue.

### Limitations of the sample code

This is an architectural sample for learning and testing, **not a complete production library**. A real application also needs:

- Metrics/counters for queue overflows, send latency, timeouts, close reasons, and dropped messages.
- An **application-wide** total outbound bytes cap so thousands of peers cannot all reach max budget together.
- Age/deadline policies for messages waiting too long.
- Close procedures that do not block critical event-loops/callbacks; a separate cleanup executor may be needed.
- Clear paths for reconnect/replay and `@OnError` arriving concurrently with send callbacks.
- Overflow choices tailored to each event's semantics; in the example all overflows close the connection.
- Circuit breakers and rate limits at upstream/broker sources to stop producers generating futile payloads.
- Integration tests against your deployed Tomcat/JDK/Connector/proxy.

Calling `text.getBytes(UTF_8)` to measure size allocates a temporary array; at very high throughput, optimize with a pre-encoded envelope or sizing formula while measuring CPU/GC. Never drop byte budgets just to avoid one allocation.

## 10. Managing executors and endpoint lifecycle

**Do not create a Thread or ExecutorService per WebSocket session.** With 50,000 connections, creating 50,000 threads wastes memory, scheduler overhead, and complicates shutdown.

To illustrate, a shared coordinator for a web application can be created following this pattern:

~~~java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;

final class OutboundRuntime {
    static final ThreadPoolExecutor COORDINATOR =
            new ThreadPoolExecutor(
                    1, 1,
                    0L, TimeUnit.MILLISECONDS,
                    new ArrayBlockingQueue<>(1024),
                    task -> {
                        Thread thread =
                                new Thread(task, "ws-send-coordinator");
                        thread.setDaemon(true);
                        return thread;
                    },
                    new ThreadPoolExecutor.AbortPolicy());

    private OutboundRuntime() {}
}
~~~

The single-threaded coordinator in the example only **initiates async sends** rather than waiting for clients to read sockets. It uses a bounded task queue so millions of drain tasks cannot accumulate. For high throughput, multiple coordinators can be used with **session affinity/striping**, while preserving the invariant of at most one in-flight send per peer.

### Sample integrated endpoint

~~~java
import jakarta.websocket.CloseReason;
import jakarta.websocket.OnClose;
import jakarta.websocket.OnError;
import jakarta.websocket.OnMessage;
import jakarta.websocket.OnOpen;
import jakarta.websocket.Session;
import jakarta.websocket.server.ServerEndpoint;

@ServerEndpoint("/events")
public class EventsEndpoint {
    private volatile PeerOutbox outbox;

    @OnOpen
    public void onOpen(Session session) {
        session.setMaxTextMessageBufferSize(8 * 1024);
        outbox = new PeerOutbox(session, OutboundRuntime.COORDINATOR);
    }

    @OnMessage
    public void onMessage(String text) {
        PeerOutbox current = outbox;
        if (current != null) {
            current.offer("echo: " + text);
        }
    }

    @OnClose
    public void onClose(CloseReason reason) {
        PeerOutbox current = outbox;
        if (current != null) {
            current.stop();
        }
    }

    @OnError
    public void onError(Throwable error) {
        PeerOutbox current = outbox;
        if (current != null) {
            current.stop();
        }
        // Log filtered cause; never log payloads/tokens.
    }
}
~~~

The echo example illustrates the path; broadcasting from a broker can fetch peers' `PeerOutbox` instances from an application-managed registry. For an endpoint returned as a singleton by a custom `Configurator`, an instance field `outbox` no longer uniquely represents one peer; in that case design differently, such as a Map keyed by session ID.

### Shutdown on WAR undeploy/redeploy

A static executor can retain the old classloader after redeploy if not stopped. Have a `ServletContextListener` manage its lifecycle:

~~~java
import jakarta.servlet.ServletContextEvent;
import jakarta.servlet.ServletContextListener;
import jakarta.servlet.annotation.WebListener;

@WebListener
public class OutboundShutdown implements ServletContextListener {
    @Override
    public void contextDestroyed(ServletContextEvent event) {
        // Prior to this, the app should mark all PeerOutbox stopped,
        // unsubscribe from brokers, close WebSockets if needed, and clear registries.
        OutboundRuntime.COORDINATOR.shutdownNow();
    }
}
~~~

An application with a peer registry must clear everything when the Context stops; shutting down the executor alone while external producers keep session/object references is insufficient. In dependency-injection systems, managing executors via bean lifecycle/ServletContext rather than static fields makes startup and shutdown easier to control.

One edge case to test is **callbacks during connection close**: a send callback may run after `@OnClose` or after `stop` is called. `PeerOutbox.scheduleNext()` may still be invoked then, yet `sendNext` checks `stopped` and sends nothing further. If the executor has already shut down, scheduling gets rejected and cleanup must be safe. Write tests for these races rather than relying solely on happy paths.

## 11. Timeout configuration on Tomcat: each solves a distinct problem

Tomcat supports specific WebSocket configurations alongside standard APIs. Distinguish:

| Mechanism | Scope | Relationship to slow receivers |
|---|---|---|
| `AsyncRemote.setSendTimeout(ms)` | Deadline of one async message send | Particularly useful to detect stalled writes |
| `org.apache.tomcat.websocket.BLOCKING_SEND_TIMEOUT` | Deadline for blocking sends; Tomcat 11 default is 20 seconds | Prevents holding blocking threads too long |
| `Session.setMaxIdleTimeout(ms)` | General inactivity when no messages sent/received | Does not directly bound pending message count |
| `READ_IDLE_TIMEOUT_MS` | Period without receiving WebSocket messages; Tomcat-specific | Detects lack of inbound activity |
| `WRITE_IDLE_TIMEOUT_MS` | Period without sending WebSocket messages; Tomcat-specific | Monitors output, but does not replace byte budgets |
| `SESSION_CLOSE_TIMEOUT` | Wait for peer close during close handshake; default 30 seconds | Manages close lifecycle, not flow control |
| `ABNORMAL_SESSION_CLOSE_SEND_TIMEOUT` | Deadline to write close frame on abnormal close; default 50 ms on current Tomcat 11 | Caps wait on abnormal-close path |

### Configuring async send timeout

~~~java
@OnOpen
public void onOpen(Session session) {
    session.getAsyncRemote().setSendTimeout(5_000L);
}
~~~

Units are milliseconds. A value of `0` or negative means **unlimited async send timeout** per the `RemoteEndpoint.Async` Javadoc, so never set `0` when protecting against slow receivers. The illustrative 5-second value should be tuned to your network, payloads, and SLA.

### Configuring blocking send timeout

~~~java
session.getUserProperties().put(
    "org.apache.tomcat.websocket.BLOCKING_SEND_TIMEOUT",
    5_000L);
~~~

This Tomcat-specific property must receive a `Long` per documentation. The default for blocking sends is 20,000 ms. Per current Tomcat docs, `-1L` allows an infinite blocking timeout, though production should generally avoid infinite timeouts without clear justification.

**Blocking timeout does not automatically apply to async sends.** If code uses `AsyncRemote`, set `AsyncRemote`'s timeout or default async send timeout on `WebSocketContainer` as needed.

### Idle timeout is not queue timeout

~~~java
session.setMaxIdleTimeout(60_000L);
session.getUserProperties().put(
    "org.apache.tomcat.websocket.READ_IDLE_TIMEOUT_MS",
    120_000L);
session.getUserProperties().put(
    "org.apache.tomcat.websocket.WRITE_IDLE_TIMEOUT_MS",
    30_000L);
~~~

Tomcat supports separate read/write idle timeouts. Yet a connection regularly receiving pings or pushing data may not be deemed idle even while the application queue grows. Therefore **never use idle timeouts instead of per-peer queue budgets**.

`WRITE_IDLE_TIMEOUT_MS` can also close healthy connections that simply **have nothing to send** if set too low. Distinguish “no messages to send” from “pending messages exist yet the socket cannot write”; measuring queue age and in-flight send latency in the application provides clearer signals.

### Incoming buffers are not outgoing queues

When not using `MessageHandler.Partial`, Tomcat may have to buffer entire incoming text/binary messages. Tomcat 11 docs state a default input buffer of 8192 for text and binary, tunable via ServletContext initialization parameters:

~~~xml
<context-param>
    <param-name>org.apache.tomcat.websocket.textBufferSize</param-name>
    <param-value>16384</param-value>
</context-param>

<context-param>
    <param-name>org.apache.tomcat.websocket.binaryBufferSize</param-name>
    <param-value>16384</param-value>
</context-param>
~~~

And per Session:

~~~java
session.setMaxTextMessageBufferSize(16 * 1024);
session.setMaxBinaryMessageBufferSize(16 * 1024);
~~~

These limits control **input buffering** when receiving messages; they **do not limit bytes in application-created outbound queues**. In the Jakarta API, max text message buffer is interpreted in characters in the `Session` Javadoc; when tuning, use the right units per property/API rather than treating all text limits as UTF-8 bytes.

## 12. Batching, compression, and binary frames

### Batching

`RemoteEndpoint.setBatchingAllowed(true)` allows the implementation to coalesce data before writing. It can reduce syscall/frame overhead for many small messages, but also increases latency and pending data without a flush policy. Per Jakarta WebSocket, with batching enabled, send completion **may only mean the message entered a local batch, not yet sent onto the network**. Therefore, the one-writer queue above assumes batching is **disabled**; if enabling batching, design explicit `flushBatch()`, batch buffer limits, and matching completion semantics.

~~~java
// Illustrates the API only; requires IOException handling and explicit flush cadence.
try {
    session.getAsyncRemote().setBatchingAllowed(true);
    // After sending batchable messages, call flushBatch()
    // per the application's cadence/byte budget.
} catch (java.io.IOException batchingError) {
    // Log with sensitive data masked and transition to connection error handling.
}
~~~

When using batching, observe client-facing latency, memory footprint, timeouts, `flushBatch()`, and callback semantics. Never turn it on simply to “fix” slow clients; batching more data does not make peers process faster.

### Compression

WebSocket permessage-deflate can reduce wire bytes for suitable payloads, at the cost of higher CPU, memory, and resource exhaustion risks on pathological payloads. Compression does not replace queue capacity: a small compressed payload on the wire can still occupy substantial heap as objects/Strings before sending.

### Binary data

For `sendBinary(ByteBuffer)`, the Javadoc warns **not to let another thread use or modify the ByteBuffer until the send completes**. If a producer recycles a buffer pool right after an async call, frame contents can be corrupted or buffer positions altered.

Use immutable payloads/owned buffers per in-flight send, or copy data in a controlled manner. Cap max frame/message sizes, account for buffer pool memory, and release leases after completion. Never retain a huge direct ByteBuffer per connection indefinitely.

## 13. ACK, replay, and delivery semantics

WebSocket provides bidirectional connections and frame/message ordering on a single connection, yet `RemoteEndpoint.Async` itself does not provide a protocol stating “the user processed and persisted the event.” A completed TCP write does not mean the JavaScript callback ran or a record was persisted.

If data must not be lost, add an application-layer protocol:

~~~json
{
  "type": "order_status",
  "sequence": 1842,
  "event_id": "evt-1842",
  "order_id": "order-007",
  "status": "SHIPPED"
}
~~~

Client sends ACK after processing per policy:

~~~json
{
  "type": "ack",
  "last_applied_sequence": 1842
}
~~~

Upon reconnect, the client sends last applied sequence; the server replays missing events from a **durable event log** or generates a new snapshot if the log passed retention. Never put the entire durable backlog into WebSocket session RAM.

### Conditions that must be defined

1. Scope of sequence increments: system-wide, per room, per tenant, or per user?
2. If a client receives a message but disconnects before ACKing, will replay produce a duplicate? Consumers must be idempotent.
3. If a client ACKs before finishing processing, could events be lost on crash?
4. If events are missed and replay is unavailable, should the client request a snapshot or report an error?
5. When disconnected due to backpressure, do clients use backoff/jitter and retry limits to prevent reconnect storms?
6. Does replay enforce byte/time/concurrency limits so it does not recreate the slow-receiver issue?

An ACK window itself is a form of backpressure: the server only emits more when un-ACKed events stay below a threshold. However, it differs from transport send completion and only works when both server/client speak the same protocol.

### Do not turn heartbeats into business ACKs

WebSocket Ping/Pong verifies transport liveness, not that an event like `order_status` was processed. A client can answer Pongs steadily while its JavaScript main thread or business logic falls behind. Transport liveness and application progress are separate measurements.

## 14. Broadcasting in clusters and load balancers

In a Tomcat cluster, a WebSocket connection is a network connection pinned to **one node** for its lifetime. Tomcat's `HttpSession` replication does not turn a WebSocket connection into an object that continuously migrates across nodes.

Example:

~~~text
                     Event broker / event log
                        /        |       \
                       v         v        v
                   Tomcat A  Tomcat B  Tomcat C
                       |         |        |
                    Peers A   Peers B  Peers C
                       \         |        /
                         Load balancer
                               |
                       WebSocket clients
~~~

Design points:

- The event broker distributes events to nodes hosting relevant subscribers.
- Each node maintains its own registry and bounded outbound queues for its local connections.
- Critical subscription state can live in a registry/broker, never by sharing live `jakarta.websocket.Session` objects across JVMs.
- When a node fails/redeploys, old connections close. Clients reconnect via the load balancer, re-authenticate, and resume from sequence if needed.
- Load balancers and reverse proxies must support Upgrade, appropriate timeouts, and secure WSS/HTTPS paths.
- Sticky sessions may help certain HTTP session models, but do not automatically migrate WebSocket connections when a node is lost.

### Prevent one slow subscriber from stalling the entire fan-out

If a broker callback receives an event and broadcasts to 10,000 peers, it must never call `getBasicRemote().sendText` sequentially. Simply enqueue quickly into each per-peer queue or use a bounded fan-out executor. If one peer's queue fills, handle that peer individually without holding a global lock or blocking broker consumers for all topics.

At very high workloads, looping over 10,000 peers and re-encoding the same JSON per peer wastes CPU. You can pre-encode immutable payloads, group subscribers, cache valid snapshots, and partition fan-outs — while strictly enforcing access boundaries and never reusing one user's private data for another user.

## 15. Security against slow clients and resource exhaustion

A long-lived WebSocket connection means an attacker can try holding many connections, sending large frames, or intentionally refusing to read output to pressure the server. Backpressure is part of availability security.

Measures to combine:

- Authenticate and authorize at handshake/subscribe; verify user/tenant/room before every subscription.
- Define Origin allowlists per threat model for browsers; Origin is not identity proof for non-browser clients.
- Limit connections per user/IP/tenant and total connections per node.
- Limit incoming message sizes, subscription counts, and inbound event rates.
- Limit outbound queued messages, queued bytes, and in-flight send timeouts.
- Never enqueue unnecessary messages indefinitely to disconnected clients.
- Enforce rate limits and concurrency budgets for reconnect/replay.
- Use WSS/TLS matching topology; protect credentials/tokens during handshakes.
- Never store tokens/session IDs or sensitive data in logs or close reasons.
- Monitor heap, direct memory, threads, file descriptors, TLS/network buffers, and GC.
- Regularly patch Tomcat and Jakarta WebSocket, codec, and compression dependencies.

**Never return close reasons containing payloads or user information.** Close reasons have protocol limits and may be recorded by clients/logs. Short strings like `Slow receiver` or `Server overloaded` suffice; internal details belong in server-side structured logs.

## 16. Monitoring: measure application queues, not just socket counts

Tomcat exposes JMX and Connector/JVM statistics, yet an application-written `ArrayDeque` queue will not appear automatically as a built-in Tomcat metric. Application-level instrumentation is required.

| Metric | Meaning | Interpretation |
|---|---|---|
| `websocket_connections_active` | Open connections | Trends and distribution by node/tenant |
| `websocket_outbound_queue_messages` | Queued messages/peer | Detects peers starting to fall behind |
| `websocket_outbound_queue_bytes` | Queued payload bytes/peer | Signal of heap pressure |
| `websocket_outbound_queue_age_ms` | Age of oldest unsent message | Is data going stale? |
| `websocket_send_inflight_ms` | Duration from send to completion | Sensitive to slow receivers, network/proxies |
| `websocket_send_failures_total` | SendHandler failures | Network errors, timeouts, closed sessions |
| `websocket_slow_receiver_closes_total` | Peers closed due to queue/timeout | Backpressure indicator |
| `websocket_messages_dropped_total` | Intentionally dropped/coalesced messages | Loss rate of valid/invalid samples |
| `websocket_publish_rate` | Event producer rate | Compare against send completion rate |
| `websocket_reconnects_total` | Reconnects/second | Detects reconnect storms |
| `websocket_replay_backlog` | Events still awaiting replay | Checks recovery capability |
| `jvm_memory_used_bytes` | Corresponding heap/direct memory | Correlate with queue bytes and GC |
| `tomcat_threads_busy` / connector throughput | Container request resources | Detects blocking inside callbacks |

### Never label metrics by individual session ID

If using Prometheus or a metrics backend with cardinality costs, **never** create a separate time series per WebSocket session ID or user ID. Use histograms/summaries for queue depth and send duration, plus counters over a few stable labels like application, node, topic class, or close reason.

Incident logs can use truncated/hashed correlation IDs or session IDs per policy, while avoiding bearer tokens, URL queries containing secrets, or full message bodies. User data must be protected even inside observability systems.

### Actionable alerts

Reference conditions:

1. Queue p95/p99 exceeds a substantial share of the per-peer budget for several minutes.
2. Send completion p99 climbs sharply while producer rate stays steady.
3. Connections closed as slow receivers spike.
4. Node-wide outbound queue bytes and heap-after-GC rise together.
5. Coordinator executor rejected tasks begin appearing.
6. Reconnect rate spikes and durable replay backlog fails to drain.
7. Connection counts diverge abnormally from auth/traffic baselines.

Tune alert thresholds to payloads, heap, peer counts, weak-network scenarios, and SLAs. Do not page simply because a queue briefly holds 1–2 messages during normal sends.

## 17. Load testing: deliberately creating slow receivers

A load test using only fast localhost clients misses backpressure bugs. Simulate bandwidth-limited clients, high RTT, packet loss, uneven reading, and mid-stream disconnects.

### Test scenarios

| Scenario | How to simulate | Expectation |
|---|---|---|
| One slow client | Network shaping or test client intentionally reading slowly | Only that peer's queue grows, then caps/closes |
| Many slow clients | 10% of connections throttled | Heap stays within global budget |
| Two producers, one session | Two tasks call `offer` concurrently | No concurrent-send exceptions, queue intact |
| Very slow send completion | Simulated transport delay/error | At most one in-flight send/peer |
| Client disconnects mid-send | Close socket during send | Callback/`@OnClose` cleans up safely |
| Executor queue full | Flood drain tasks | Rejections handled cleanly, no OOM |
| Oversized incoming frame | Send text/binary above limit | Session rejected/closed per policy |
| Normal Ping/Pong yet app stops ACKing | Client replies Pong, ignores events | Business backlog/ACK timeout detected |
| Reconnect storm | Many clients reconnect with jitter/fault injection | Backoff/rate limits hold; cluster stays up |
| WAR deploy/reload | Swap Context while many peers exist | Sessions/workers/broker subscriptions cleaned up |

### Tools and simulation methods

Use a test client that can actively throttle reads, a network proxy with bandwidth/latency shaping, or chaos-testing tools in a lab. On Linux, `tc netem` can inject delay/loss, but only inside isolated test interfaces/network namespaces; avoid altering production host networking.

Note: simply delaying `onmessage` in JavaScript does not always accurately reproduce a TCP receiver failing to read from the socket, since browsers may buffer WebSocket messages in another layer. If testing transport backpressure, use a client/socket/proxy that controls **actual receive rate**.

### Invariants to assert automatically

- No two `AsyncRemote.sendText` calls are outstanding on the same peer in the single-writer pattern.
- Queue depth ≤ `MAX_QUEUED_MESSAGES` and queued payload bytes ≤ `MAX_QUEUED_BYTES`.
- Per peer, at most one additional size-bounded in-flight message.
- `offer` is never blocked by network send duration.
- One slow peer never creates unbounded backlog for healthy peers.
- Each successful completion initiates at most one next drain task.
- Send failure/timeout/overflow stops the peer from accepting further messages.
- All `@OnClose`, `@OnError`, and redeploy paths clean up queues and registries.
- Session IDs are never reused as authorization/user identity without verification.
- Zero classloader/thread leaks across repeated redeploys.

If dropping/coalescing is used, also test sequence/gap handling and business correctness: sometimes a server shows “stable heap” while client UIs display wrong data because a critical event was dropped.

## 18. Production incident: slow clients causing heap growth

Example: a dashboard application with 8,000 WebSocket connections. After adding a new chart, the server publishes 50 events/second/peer averaging 4 KiB each. On some phones in background tabs, consumption drops to roughly 10 events/second.

With unbounded queues, each slow peer accumulates:

~~~text
(50 - 10) × 4 KiB/s = 160 KiB/s
160 KiB/s × 60 = 9.375 MiB/minute
200 slow peers = ~1.83 GiB/minute, excluding object overhead
~~~

Within minutes, old-generation heap rises, GC pauses lengthen, and unrelated HTTP endpoints slow down too even though they do not use WebSocket.

### Ordered remediation steps

1. **Protect the service:** throttle publish rates, pause non-essential topics, reduce fan-out, or shed overloaded connections per runbook. Do not mass-kill every connection if only a subset of peers are slow.
2. **Collect metrics:** connection count, queue bytes/age, send completion latency, timeouts, heap after GC, direct memory, error rate, reconnect rate.
3. **Identify the choke point:** producer emitting too fast, oversized JSON payloads, congested executor, or network/proxy genuinely unable to write.
4. **Hunt anti-patterns:** `getBasicRemote` inside broadcast loops, unbounded `Future.get()`, unbounded `LinkedBlockingQueue`, callbacks ignoring failures.
5. **Isolate peers:** enforce bounded queues + disconnect/coalesce/drop matching semantics; never use global locks slowing all subscribers.
6. **Tune timeouts:** pair `AsyncRemote.setSendTimeout` with queue budgets; do not only lower `setMaxIdleTimeout`.
7. **Fix root design:** shrink payload sizes, send deltas/snapshots, use durable brokers + replay where needed, rate-limit, and enforce client ACKs.
8. **Re-load-test:** simulate 1%, 10%, 50% slow clients to prove bounded memory and state correctness.

Do not assume raising `-Xmx` fixes the root cause. While `lambda > mu` persists, unbounded queues will fill even a larger heap.

### Troubleshooting table

| Symptom | Possible cause | How to inspect |
|---|---|---|
| `IllegalStateException` calling `sendText` | Concurrent sends on busy remote endpoint | Audit all call sites; verify one-writer invariant |
| `getBasicRemote().sendText` takes seconds | Slow receiver or congested network | Thread dump, send timeout, proxy/TCP stats |
| Heap grows with WebSocket connections | Per-peer queues or large session/userProperties | Heap dump, queue metrics, retained object graph |
| Async send returns immediately yet memory grows | Unbounded outbound queue/outstanding buffering | SendHandler completions, queue bytes, executor queue |
| Messages appear minutes late | FIFO queue retaining stale data | Queue age, drop/coalesce policy |
| SendHandler callback reports failure | Closed socket, network error, or timeout | Result exception, close code, proxy logs |
| One slow peer slows every peer | Blocking broadcast loop or global lock | Thread dump, flame graph, lock contention |
| Raising maxMessageBuffer gives no relief | Tuned incoming buffer instead of outbound queue | Check where data is actually accumulating |
| WebSocket closes despite online user | Idle timeout, proxy timeout, send timeout, or transport error | Distinguish close reason, reverse proxy, and heartbeat |
| Continuous reconnects during overload | Missing exponential backoff/jitter and replay limits | Client reconnect metrics, auth/handshake rate |
| Old threads remain after WAR redeploy | Executor/broker subscriptions not shut down | Thread dump, classloader leak logs |
| Lost business events after drops | Used lossy policy for reliable stream | Sequence/ACK/replay and SLA |

## 19. Design and operations checklist

- [ ] Distinguish WebSocket `Session` from HTTP `HttpSession` and their lifecycles.
- [ ] Understand container callback threading; never assume endpoints run on one fixed Java thread.
- [ ] Synchronize shared mutable state or use immutable/message-passing designs.
- [ ] Never share an endpoint instance as a singleton without protecting per-connection state.
- [ ] Never call `BasicRemote.sendText` concurrently on one peer or block inside broadcast loops.
- [ ] Each connection has a serialization boundary and at most one outstanding application data send.
- [ ] Use `SendHandler`/`Future` to track completions and errors; never ignore results.
- [ ] Bound `maxMessageBytes`, `maxQueuedMessages`, and `maxQueuedBytes`.
- [ ] Enforce a node-wide total budget and handle full executor queues cleanly.
- [ ] Maintain distinct policies for lossless, lossy, coalesced, and stale messages.
- [ ] Never use WebSocket RAM queues as a durable event store.
- [ ] Configure async send timeouts; understand differences from blocking/idle timeouts.
- [ ] Never confuse incoming text/binary buffer limits with outbound backpressure.
- [ ] Never reuse async `ByteBuffer` instances before send completion.
- [ ] Track queue age, in-flight latency, send failures, and slow-close metrics.
- [ ] Use reconnect backoff/jitter; define ACK/idempotency/replay when required.
- [ ] In clusters, each node owns its connections and receives events via a suitable broker.
- [ ] Enforce auth/permissions at handshake/subscribe and connection/rate limits.
- [ ] Clean up executors, peer registries, and broker subscriptions on close/redeploy.
- [ ] Load-test with weak-network clients, mid-send disconnects, callback failures, and multi-producer races.
- [ ] Maintain runbooks to throttle publish rates, shed slow peers, and monitor heap/GC.

## Conclusion

Thread safety in WebSocket goes beyond choosing `ConcurrentHashMap` or adding `synchronized`. Jakarta WebSocket coordinates container invocations and internal `Session` state, **but the application owns shared state, asynchronous publish sources, and send ordering to a remote endpoint**. `RemoteEndpoint.Basic` can block or throw `IllegalStateException` on overlapping sends; `RemoteEndpoint.Async` avoids tying up producer threads yet works only when completions are handled and outstanding sends are bounded.

For slow receivers, the paramount rule is **never create unbounded queues**. Every peer needs byte/count/time budgets, a one-writer send queue, send timeouts, and explicit overload policies: coalesce/drop for droppable data, disconnect/replay for ordered event streams, or durable store/ACK for critical data. Monitoring queue age, completion latency, and real heap proves your system enforces genuine backpressure rather than surviving only while all clients are fast.

## References

- [Apache Tomcat 11 — WebSocket How-To and timeout/buffer configuration](https://tomcat.apache.org/tomcat-11.0-doc/web-socket-howto.html)
- [Apache Tomcat 11 — WebSocket API Javadocs](https://tomcat.apache.org/tomcat-11.0-doc/websocketapi/index.html)
- [Jakarta WebSocket API — Session](https://jakarta.ee/specifications/websocket/2.2/apidocs/server/jakarta/websocket/Session.html)
- [Jakarta WebSocket API — RemoteEndpoint.Basic](https://jakarta.ee/specifications/websocket/2.2/apidocs/server/jakarta/websocket/RemoteEndpoint.Basic.html)
- [Jakarta WebSocket API — RemoteEndpoint.Async](https://jakarta.ee/specifications/websocket/2.2/apidocs/server/jakarta/websocket/RemoteEndpoint.Async.html)
- [Jakarta WebSocket API — MessageHandler](https://jakarta.ee/specifications/websocket/2.2/apidocs/server/jakarta/websocket/MessageHandler.html)
- [Jakarta WebSocket API — Endpoint](https://jakarta.ee/specifications/websocket/2.2/apidocs/server/jakarta/websocket/Endpoint.html)
- [RFC 6455 — The WebSocket Protocol](https://www.rfc-editor.org/rfc/rfc6455.html)
- [Apache Tomcat 11 — Monitoring and Managing Tomcat](https://tomcat.apache.org/tomcat-11.0-doc/monitoring.html)
- [Apache Tomcat 11 — Security Considerations](https://tomcat.apache.org/tomcat-11.0-doc/security-howto.html)
