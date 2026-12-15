# Ping, Pong, and Monitoring WebSocket Connections (Java 11)

In an application using WebSocket, successfully establishing a connection does not guarantee it will stay alive forever. A server can restart, a mobile network can change routes, a router/NAT can drop an idle connection, or the link can break without the client receiving a close event. To **check whether the peer is still responsive**, the WebSocket protocol provides two **control frames**: **Ping** and **Pong**.

Since **Java 11**, `java.net.http.WebSocket` is the standard WebSocket client API in Java SE, offering:

```java
CompletableFuture<WebSocket> sendPing(ByteBuffer message);
CompletableFuture<WebSocket> sendPong(ByteBuffer message);
```

and on the listener:

```java
CompletionStage<?> onPing(WebSocket webSocket, ByteBuffer message);
CompletionStage<?> onPong(WebSocket webSocket, ByteBuffer message);
```

**Critical distinction:** `sendPing(...).get()` proves only that **sending the Ping** completed; it **does not prove** the peer received it and replied. To monitor connection health with a heartbeat, you must observe **`onPong`**, match the payload/nonce, and enforce a dedicated response deadline.

This lesson belongs to the **WebSocket** topic for Java 11, focusing on knowledge still applicable to maintained JDK releases. Examples use APIs available since Java 11 and run on current JDKs supporting `javac --release 11`. Never use deprecated incubator HTTP/WebSocket APIs.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **WebSocket protocol-level Ping/Pong** from application-level JSON/text heartbeats.
2. Call `WebSocket.sendPing(ByteBuffer)` and understand its `CompletableFuture<WebSocket>` return type.
3. Implement `WebSocket.Listener.onPing`/`onPong` and manage `WebSocket.request(long n)` properly.
4. Know that Java HTTP Client **automatically replies with Pong** upon receiving Ping; do not manually send a second Pong without a specific reason.
5. Understand the **125-byte** limit on Ping/Pong payloads, the `position`-to-`limit` range, and `ByteBuffer` lifetimes.
6. Design a heartbeat with a nonce, send timestamp, deadline, mismatched Pong detection, RTT measurement, and one in-flight probe.
7. Distinguish send completion, Pong receipt, timeout, `onError`, `onClose`, and bidirectional `isInputClosed`/`isOutputClosed` states.
8. Know how to close, abort, reconnect with backoff, and avoid false positives on slow networks.
9. Run a loopback example verifying both **automatic Pong from Java** and **server-sent Pong**, without Internet access.
10. Unit-test heartbeat logic using a simulated clock, independent of wall-clock real time.

## 2. Ping and Pong Are Control Frames, Not Text Messages

Per **RFC 6455**, WebSocket uses these opcodes:

| Control Frame | Opcode | Meaning |
| --- | ---: | --- |
| `Close` | `0x8` | Initiates/completes connection closure |
| **Ping** | **`0x9`** | Probes whether peer is responsive; may carry identifying data |
| **Pong** | **`0xA`** | Replies to Ping or sends an unsolicited one-way heartbeat |

Control frames:

- **Must not be fragmented** across multiple frames.
- Have a **maximum payload of 125 bytes**, for both Ping and Pong.
- May appear interleaved between frames of a fragmented data message.
- Must not be confused with application-level messages like a `"ping"` string in `sendText`.

A Ping can carry a payload, such as an 8-byte ID or nonce. When replying to a Ping, **the matching Pong must echo the exact same payload bytes**. Per the standard, **unsolicited Pongs** may also arrive; never automatically assume every received Pong is the reply to the current probe.

### Example Exchange Sequence

```text
Client                                 Server
   | -------- Ping(nonce = 41) --------> |
   |                                      |
   | <------- Pong(nonce = 41) --------- |
   |                                      |
   |  onPong checks nonce == 41           |
   |  updates liveness and RTT            |
   |                                      |
   | <-- Ping("server-check") ----------- |
   |                                      |
   | -- Pong("server-check") [auto] ----> |
```

This is a **protocol diagram**, not direct calls between two Java objects. `sendPing` emits a Ping from the client. An RFC-compliant server replies with the matching Pong. Conversely, when the server sends a Ping to the Java client, the `java.net.http.WebSocket` implementation **automatically sends a Pong**, while the listener can still receive `onPing` to observe the event.

**Do not manually call `sendPong` to reply a second time** inside `onPing` by default. Java SE 11 documentation explicitly states WebSocket automatically replies to Ping with Pong, so sending a manual Pong for the same Ping is redundant and creates extra traffic.

## 3. Creating a WebSocket Client in Java 11

Standard API:

```java
HttpClient client = HttpClient.newHttpClient();

WebSocket socket = client.newWebSocketBuilder()
        .connectTimeout(Duration.ofSeconds(5))
        .buildAsync(
                URI.create("wss://ws.example.invalid/events"),
                listener)
        .join();
```

This is a **code snippet inside a method**, requiring `HttpClient`, `WebSocket`, `Duration`, `URI`, and an initialized `WebSocket.Listener listener`. The URI uses an illustrative domain, **not a live connectable endpoint**. `buildAsync` returns a `CompletableFuture<WebSocket>`; `join()` may throw `CompletionException` if the handshake fails.

Key points:

- Use **`wss://`** (TLS) for connections carrying real/sensitive data in production; `ws://` can be used for loopback tests.
- `connectTimeout` limits WebSocket establishment, **not the heartbeat interval** or Pong timeout.
- When the handshake succeeds, the listener receives `onOpen` before any other data-receiving callbacks.
- Frames can be sent using `sendText`, `sendBinary`, `sendPing`, `sendPong`, `sendClose`.
- WebSocket has **two independent input/output sides**; output closing does not always mean input has closed.
- `isInputClosed()` and `isOutputClosed()` report each side's status; they **are not an instantaneous liveness check**.

This is the standard Java SE 11 WebSocket client. Do not confuse it with `javax.websocket`/`jakarta.websocket` from server or other client frameworks: those libraries configure Ping/Pong differently.

## 4. Sending Ping: Payload, Future, and Pending State

Snippet inside a method with `WebSocket socket`:

```java
byte[] nonce = "probe-42".getBytes(StandardCharsets.US_ASCII);
ByteBuffer payload = ByteBuffer.wrap(nonce);

CompletableFuture<WebSocket> sendFuture =
        socket.sendPing(payload);

sendFuture.whenComplete((webSocket, failure) -> {
    if (failure != null) {
        // Sending Ping failed; classify error and stop probe.
    } else {
        // Ping WAS SENT, but Pong receipt is NOT guaranteed yet.
    }
});
```

Requires importing `ByteBuffer`, `StandardCharsets`, `CompletableFuture`. This is a snippet; it creates no connection and has no `main`.

### Important Conditions

1. **Limit `message.remaining() <= 125`**. Measured from `position` to `limit`, not by `capacity()`. Payloads over 125 bytes cause the `CompletableFuture` to complete exceptionally with `IllegalArgumentException`.
2. **Do not modify or read the outbound `ByteBuffer`** until the future completes. After a successful send, the buffer has no bytes left in `remaining()`; create a new buffer or view if sending again.
3. **No concurrent pending Ping/Pong send operation** on the same WebSocket. If a Ping/Pong send operation is already pending, `sendPing`/`sendPong` may complete exceptionally with `IllegalStateException`. This is a **pending-send restriction**, distinct from an application's "one unacknowledged probe" policy—two different things.
4. If I/O fails or output is closed, the future may fail with `IOException`.
5. `sendPing(...)` returns `CompletableFuture<WebSocket>` for the **send operation**, not `CompletableFuture<Pong>`. Java does not automatically correlate a specific `onPong` onto this future for RTT calculation.
6. Do not send Pings after the application has started closing or aborting the connection; check lifecycle via dedicated session state and handle races.

### Why Must `ByteBuffer` Be Handled Carefully?

Suppose:

```java
ByteBuffer payload = ByteBuffer.allocate(130);
payload.position(10);
payload.limit(120);
```

This snippet creates a buffer where `remaining() == 110`, so it does **not** exceed 125 bytes even though `capacity() == 130`. Conversely, a buffer with `capacity() == 200` and `remaining() == 126` is too long for a Ping.

For payloads provided to `onPing` or `onPong`, read bytes from **`position` to `limit`**, avoiding `array()` because the buffer may be read-only or direct. Use `duplicate()` if you want to read without advancing the original buffer's cursor. In particular, the listener must **never access the received buffer after the returned `CompletionStage` completes**, as Java WebSocket may reclaim it.

## 5. Receiving Ping and Pong via `WebSocket.Listener`

Java 11 provides two callbacks:

```java
@Override
public CompletionStage<?> onPing(
        WebSocket socket, ByteBuffer payload) {
    // HTTP Client automatically sends matching Pong.
    // Can read payload for metrics, no need for sendPong().
    socket.request(1);
    return CompletableFuture.completedFuture(null);
}

@Override
public CompletionStage<?> onPong(
        WebSocket socket, ByteBuffer payload) {
    // Read nonce and match against awaiting probe.
    socket.request(1);
    return CompletableFuture.completedFuture(null);
}
```

These are **illustrative methods placed inside a class implementing `WebSocket.Listener`**, with imports `CompletionStage`, `CompletableFuture`, `ByteBuffer`, `WebSocket`; not a standalone program.

### Why Is `request(1)` Required?

Java 11's `WebSocket` uses **receive demand**. Each `request(n)` call increases the number of times Java is permitted to invoke receive callbacks (`onText`, `onBinary`, `onPing`, `onPong`, `onClose`). When demand reaches 0, Java stops invoking receive callbacks.

- `request(1)` permits **one more receive callback invocation**, **not** one byte or one Ping.
- `onOpen` and `onError` do **not** count toward receive demand.
- Java 11's default listener `onOpen` is equivalent to `socket.request(1)`, and default `onPing`/`onPong` also call `request(1)`.
- When **overriding `onOpen` or `onPong`**, you must manage demand according to your design. Forgetting `request(1)` can prevent subsequent callbacks from appearing even when network data arrives.
- Never call `request(n)` with `n <= 0`; that is invalid input.
- A `CompletionStage` returned from a callback signals the **callback data's lifetime**, not a replacement for requesting more demand.

### `CompletionStage` and Data Ownership

The listener receives a `ByteBuffer` and may return a `CompletionStage<?>`. Java WebSocket uses stage completion to know when it may **reclaim the buffer**. Therefore:

```java
ByteBuffer view = message.duplicate();
byte[] owned = new byte[view.remaining()];
view.get(owned);
// Store owned in state/future if needed after the callback.
```

This is a snippet inside a callback, where `message` is the delivered `ByteBuffer`. `owned` is an independent byte copy; `duplicate()` copies only the **cursor/view**, not the underlying bytes. Never keep `message` and decode it arbitrarily after the callback has completed.

### `onError` and `onClose`

- `onError(WebSocket socket, Throwable error)` is called when WebSocket encounters an error. Record the failed session state, stop heartbeats, fail/cancel pending probes, and schedule a reconnect if policy permits.
- `onClose(WebSocket socket, int code, String reason)` receives a Close frame; it is the final callback per the listener contract. Stop timers and release state. Do not continue calling `request` or sending Pings in the closed state.
- When closing proactively, call `socket.sendClose(WebSocket.NORMAL_CLOSURE, "done")` and wait for the close handshake per policy; `socket.abort()` closes abruptly when immediate termination is required.

**Do not confuse a close frame with a silent network failure.** If TCP drops without a Close frame, you may only see `onError` or a heartbeat timeout, with no normal `onClose`.

## 6. Automatic Pong vs. Manual `sendPong`

Per the Java 11 specification:

- When receiving a Ping, `java.net.http.WebSocket` **automatically sends a Pong** with the matching payload, unless the protocol is already closing where replying is no longer appropriate.
- `onPing` is for observing, collecting metrics, or notifying the application; **calling `sendPong` is not required**.
- `WebSocket.sendPong(ByteBuffer)` still exists for sending an **intentional Pong** (such as an unsolicited Pong if required by an application protocol).
- **An unsolicited Pong does not require the peer to reply with another Pong.** Never create a Pong ↔ Pong loop.

Comparison:

| Action | Who Is Responsible? | Does Application Need to Write It? |
| --- | --- | --- |
| Client sends a Ping to probe peer | `WebSocket.sendPing(payload)` | Yes, when heartbeat policy decides |
| Server sends Ping to client | Server | Client does not initiate |
| Client replies Pong to server's Ping | Java WebSocket implementation | **No manual `sendPong` needed** |
| Client receives Pong replying to its Ping | `Listener.onPong` | Yes, if tracking heartbeat/RTT |
| Client sends unsolicited Pong | `WebSocket.sendPong(payload)` | Only when required by a protocol contract |
| Client detects missing Pong by deadline | Application's heartbeat state/timer | **Yes** |

**Do not confuse two kinds of "auto":** Java automatically **replies to incoming Pings**, which does not mean the application automatically gets a configured **Ping interval** and **Pong timeout**. Heartbeat policy is the responsibility of your application or framework.

## 7. Example 1 — Loopback WebSocket Verifying Both Directions

The following complete program starts a **minimal** WebSocket server right on `127.0.0.1`, requiring no external services or accounts. The server completes the HTTP Upgrade handshake and then sends a Ping with payload `"server-probe"`. The Java WebSocket client automatically replies with Pong; the server verifies the **matching payload**. Afterward, the client sends Ping `"client-probe"`, the server replies with Pong carrying the matching payload, and the listener receives `onPong`.

**Scope note:** the server in this lesson accepts only one connection and handles small control frames. It is not a production WebSocket server and omits full validation, TLS, data frames, extensions, fragmentation, concurrency, and security.

Create **`WebSocketPingLoopbackDemo.java`**:

```java
import java.io.BufferedReader;
import java.io.DataInputStream;
import java.io.IOException;
import java.io.InputStreamReader;
import java.io.OutputStream;
import java.net.InetAddress;
import java.net.ServerSocket;
import java.net.Socket;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.WebSocket;
import java.nio.ByteBuffer;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.time.Duration;
import java.util.Arrays;
import java.util.Base64;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionStage;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;

public class WebSocketPingLoopbackDemo {
    static final class Seen implements WebSocket.Listener {
        final CompletableFuture<String> ping = new CompletableFuture<>();
        final CompletableFuture<String> pong = new CompletableFuture<>();

        @Override
        public void onOpen(WebSocket socket) {
            socket.request(1);
        }

        @Override
        public CompletionStage<?> onPing(
                WebSocket socket, ByteBuffer payload) {
            ping.complete(readAscii(payload));
            socket.request(1);
            return CompletableFuture.completedFuture(null);
        }

        @Override
        public CompletionStage<?> onPong(
                WebSocket socket, ByteBuffer payload) {
            pong.complete(readAscii(payload));
            socket.request(1);
            return CompletableFuture.completedFuture(null);
        }

        @Override
        public void onError(WebSocket socket, Throwable error) {
            ping.completeExceptionally(error);
            pong.completeExceptionally(error);
        }
    }

    static String readAscii(ByteBuffer original) {
        ByteBuffer view = original.duplicate();
        byte[] bytes = new byte[view.remaining()];
        view.get(bytes);
        return new String(bytes, StandardCharsets.US_ASCII);
    }

    static final class Frame {
        final int opcode;
        final byte[] payload;
        Frame(int opcode, byte[] payload) {
            this.opcode = opcode;
            this.payload = payload;
        }
    }

    static Frame readClientControlFrame(DataInputStream in)
            throws IOException {
        int first = in.readUnsignedByte();
        int second = in.readUnsignedByte();
        int opcode = first & 0x0F;
        int length = second & 0x7F;
        if ((first & 0x80) == 0 || (second & 0x80) == 0
                || length > 125 || length == 126 || length == 127) {
            throw new IOException("Invalid client control frame");
        }
        byte[] mask = new byte[4];
        in.readFully(mask);
        byte[] bytes = new byte[length];
        in.readFully(bytes);
        for (int i = 0; i < length; i++) {
            bytes[i] ^= mask[i % mask.length];
        }
        return new Frame(opcode, bytes);
    }

    static void sendControl(OutputStream out,
                            int opcode, byte[] body) throws IOException {
        if (body.length > 125) {
            throw new IllegalArgumentException("Control payload too large");
        }
        out.write(0x80 | opcode);
        out.write(body.length);
        out.write(body);
        out.flush();
    }

    static void handleOneClient(
            ServerSocket server, CompletableFuture<Boolean> gotAutoPong)
            throws Exception {
        try (Socket socket = server.accept()) {
            socket.setSoTimeout(5000);
            BufferedReader reader = new BufferedReader(
                    new InputStreamReader(socket.getInputStream(),
                            StandardCharsets.US_ASCII));
            String firstLine = reader.readLine();
            if (firstLine == null
                    || !firstLine.startsWith("GET ")) {
                throw new IOException("Bad handshake request");
            }
            String webSocketKey = null;
            String line;
            while ((line = reader.readLine()) != null
                    && !line.isEmpty()) {
                int colon = line.indexOf(':');
                if (colon > 0 && line.substring(0, colon)
                        .equalsIgnoreCase("Sec-WebSocket-Key")) {
                    webSocketKey = line.substring(colon + 1).trim();
                }
            }
            if (webSocketKey == null) {
                throw new IOException("Missing WebSocket key");
            }

            String magic =
                    "258EAFA5-E914-47DA-95CA-C5AB0DC85B11";
            byte[] digest = MessageDigest.getInstance("SHA-1")
                    .digest((webSocketKey + magic).getBytes(
                            StandardCharsets.US_ASCII));
            String accept = Base64.getEncoder().encodeToString(digest);
            String reply = "HTTP/1.1 101 Switching Protocols\r\n"
                    + "Upgrade: websocket\r\n"
                    + "Connection: Upgrade\r\n"
                    + "Sec-WebSocket-Accept: " + accept + "\r\n\r\n";
            OutputStream out = socket.getOutputStream();
            out.write(reply.getBytes(StandardCharsets.US_ASCII));
            out.flush();

            byte[] peerPayload =
                    "server-probe".getBytes(StandardCharsets.US_ASCII);
            sendControl(out, 0x9, peerPayload);

            DataInputStream in =
                    new DataInputStream(socket.getInputStream());
            Frame autoPong = readClientControlFrame(in);
            boolean matched = autoPong.opcode == 0xA
                    && Arrays.equals(autoPong.payload, peerPayload);
            gotAutoPong.complete(matched);
            if (!matched) {
                throw new IOException("Automatic pong mismatch");
            }

            Frame clientPing = readClientControlFrame(in);
            if (clientPing.opcode != 0x9) {
                throw new IOException("Expected client ping");
            }
            sendControl(out, 0xA, clientPing.payload);

            Frame close = readClientControlFrame(in);
            if (close.opcode == 0x8) {
                sendControl(out, 0x8,
                        new byte[] {3, (byte) 232});
            }
        }
    }

    public static void main(String[] args) throws Exception {
        InetAddress loopback =
                InetAddress.getByName("127.0.0.1");
        try (ServerSocket server = new ServerSocket(0, 1, loopback)) {
            ExecutorService worker = Executors.newSingleThreadExecutor();
            CompletableFuture<Boolean> autoPong =
                    new CompletableFuture<>();
            try {
                Future<?> serverTask = worker.submit(() -> {
                    try {
                        handleOneClient(server, autoPong);
                    } catch (Exception ex) {
                        autoPong.completeExceptionally(ex);
                        throw new RuntimeException(ex);
                    }
                });

                HttpClient http = HttpClient.newBuilder()
                        .connectTimeout(Duration.ofSeconds(2))
                        .build();
                URI uri = URI.create("ws://127.0.0.1:"
                        + server.getLocalPort() + "/echo");
                Seen listener = new Seen();
                WebSocket socket = http.newWebSocketBuilder()
                        .connectTimeout(Duration.ofSeconds(3))
                        .buildAsync(uri, listener)
                        .get(5, TimeUnit.SECONDS);

                boolean repliedAutomatically =
                        autoPong.get(5, TimeUnit.SECONDS);
                String serverPing =
                        listener.ping.get(5, TimeUnit.SECONDS);

                ByteBuffer clientProbe = ByteBuffer.wrap(
                        "client-probe".getBytes(
                                StandardCharsets.US_ASCII));
                socket.sendPing(clientProbe)
                        .get(5, TimeUnit.SECONDS);
                String echoedPong =
                        listener.pong.get(5, TimeUnit.SECONDS);

                socket.sendClose(WebSocket.NORMAL_CLOSURE, "done")
                        .get(5, TimeUnit.SECONDS);
                serverTask.get(5, TimeUnit.SECONDS);

                System.out.println("Automatic pong matched: " +
                        repliedAutomatically);
                System.out.println("Client saw ping: " + serverPing);
                System.out.println("Client saw pong: " + echoedPong);
                System.out.println("Pong payload matched: " +
                        "client-probe".equals(echoedPong));
            } finally {
                worker.shutdownNow();
            }
        }
    }
}
```

### Compiling, Running, and Stdout

Use a compiler supporting Java 11:

```sh
javac --release 11 -encoding UTF-8 WebSocketPingLoopbackDemo.java
java WebSocketPingLoopbackDemo
```

**Exact stdout in environments allowing loopback:**

```text
Automatic pong matched: true
Client saw ping: server-probe
Client saw pong: client-probe
Pong payload matched: true
```

### Analysis of What Was Verified

1. The internal server performed `101 Switching Protocols` with `Sec-WebSocket-Accept` matching the WebSocket handshake; no Internet connection made.
2. The server sent a Ping with opcode `0x9` and payload `server-probe`.
3. Java HTTP Client **automatically** sent a Pong with opcode `0xA` and matching payload. The server read the client frame (masked per protocol) and compared; the first result is `true`.
4. Listener `onPing` received payload `server-probe`. It **did not call `sendPong`**, yet the automatic Pong still went out; that is the key behavior to learn.
5. The client called `sendPing` with payload `client-probe`. The server received the Ping and returned a Pong with the exact payload. Listener `onPong` received `client-probe`; the final line checks `true`.
6. `onOpen`, `onPing`, and `onPong` call `request(1)` so receive demand is never starved.
7. The file uses `try-with-resources` and `ExecutorService.shutdownNow` to shut down the socket/server; the client calls `sendClose` and the server replies with a Close frame.

**No claims about fixed latency.** The 2–5 second timeouts are simply wait limits for the exercise. If the environment blocks loopback sockets or the machine is overloaded, the example may throw an exception instead of printing four passing lines; that is not evidence that the Ping/Pong API is broken.

**Do not build a production server following this code.** The parser handles only the demo's handshake and control frames. A real server needs a maintained WebSocket library handling protocol extensions, limits, masking, origins, TLS, authentication, fragmentation, control frame invariants, security, and multi-client management.

## 8. A Heartbeat Is More Than Scheduled `sendPing` Calls

A **proper heartbeat** needs minimal state:

```text
CONNECTED (no pending probe)
      |
      | idle/heartbeat interval elapsed
      v
SENDING_PING(nonce, sentAt)
      |
      | sendPing future completes normally
      v
AWAITING_PONG(nonce, deadline)
      |
      +--> onPong with matching nonce
      |        -> compute RTT, record alive, clear pending
      |
      +--> mismatched/unsolicited onPong
      |        -> do not clear pending, optionally record metric
      |
      +--> sendPing error / onError / onClose
      |        -> failed/closed, stop timer
      |
      +--> deadline exceeded
               -> mark suspect/unhealthy,
                  close/abort connection per policy,
                  reconnect with backoff if needed
```

A **single-outstanding-probe policy** is a simple choice that avoids confusing an older probe's Pong with a newer one. Do not confuse it with Java's limit on **pending Ping/Pong send operations**: a send operation can complete while the Pong has not yet arrived; the application is still awaiting the response.

### Fields to Track

| Heartbeat Field | Role |
| --- | --- |
| `connectionId` / generation | Distinguishes an old WebSocket from a new connection after reconnect |
| `nonce` or sequence ID | Matches Pong with the sent Ping; should be unique within a session |
| `sentAtNanos` | Measures RTT and determines timeouts using a monotonic clock |
| `deadlineNanos` | Deadline for receiving Pong |
| `awaitingPong` | Prevents issuing overlapping probes while one probe is outstanding |
| `lastPongAtNanos` | Timestamp of the most recent successful heartbeat |
| `lastActivityAtNanos` | Can be used to skip pinging when recent trusted data traffic occurred |
| `closed` or `stopping` | Prevents scheduling new Pings/reconnects after explicit user closure |

**Do not use `System.currentTimeMillis()` to measure RTT** when resilience to system clock adjustments is required. Use `System.nanoTime()` for **relative elapsed durations**, comparing start and end timestamps within the same process. It is not a Unix timestamp for storage or cross-machine synchronization.

### RTT Is Not Pure Network Latency

`RTT = pongReceivedAt - pingSentAt` includes thread wait time, queuing, proxy overhead, server scheduling, and network transit. It is an operational signal, **not a guarantee of raw IP/ICMP ping** or end-to-end business performance.

## 9. Example 2 — Tracker with Nonce and Timeout, Tested Using a Simulated Clock

To test liveness without sleeping real seconds or opening sockets, we extract probe-tracking logic into a plain Java class. This simulates **sending a Ping successfully and receiving the matching Pong**; it **does not send real WebSocket frames**, so in production it must be paired with a listener and scheduler.

Create **`HeartbeatLogicDemo.java`**:

```java
import java.nio.ByteBuffer;
import java.util.concurrent.TimeUnit;

public class HeartbeatLogicDemo {
    static final class Tracker {
        private long lastIssued;
        private long pendingNonce;
        private long sentAtNanos;
        private long lastRttNanos = -1;
        private boolean awaiting;

        ByteBuffer issueProbe(long nowNanos) {
            if (awaiting) {
                throw new IllegalStateException("Pong still pending");
            }
            pendingNonce = ++lastIssued;
            sentAtNanos = nowNanos;
            awaiting = true;
            ByteBuffer payload = ByteBuffer.allocate(Long.BYTES);
            payload.putLong(pendingNonce);
            payload.flip();
            return payload;
        }

        boolean onPong(ByteBuffer payload, long nowNanos) {
            if (!awaiting || payload.remaining() != Long.BYTES) {
                return false;
            }
            if (payload.duplicate().getLong() != pendingNonce) {
                return false;
            }
            awaiting = false;
            lastRttNanos = nowNanos - sentAtNanos;
            return true;
        }

        boolean expired(long nowNanos, long timeoutNanos) {
            return awaiting
                    && nowNanos - sentAtNanos >= timeoutNanos;
        }

        long lastRttMillis() {
            return TimeUnit.NANOSECONDS.toMillis(lastRttNanos);
        }
    }

    public static void main(String[] args) {
        Tracker tracker = new Tracker();
        long second = TimeUnit.SECONDS.toNanos(1);

        ByteBuffer probe1 = tracker.issueProbe(0);
        System.out.println("Probe #1 bytes: " + probe1.remaining());

        ByteBuffer wrong = ByteBuffer.allocate(Long.BYTES);
        wrong.putLong(999L);
        wrong.flip();
        System.out.println("Wrong pong accepted: " +
                tracker.onPong(wrong, second / 100));

        System.out.println("Correct pong accepted: " +
                tracker.onPong(probe1.asReadOnlyBuffer(), second / 40));
        System.out.println("RTT ms: " + tracker.lastRttMillis());

        tracker.issueProbe(5 * second);
        System.out.println("Probe #2 expired at 2s: " +
                tracker.expired(7 * second, 3 * second));
        System.out.println("Probe #2 expired at 4s: " +
                tracker.expired(9 * second, 3 * second));
    }
}
```

Run:

```sh
javac --release 11 -encoding UTF-8 HeartbeatLogicDemo.java
java HeartbeatLogicDemo
```

**Exact stdout:**

```text
Probe #1 bytes: 8
Wrong pong accepted: false
Correct pong accepted: true
RTT ms: 25
Probe #2 expired at 2s: false
Probe #2 expired at 4s: true
```

### Explanation

1. `issueProbe(0)` creates an **8-byte** `long` nonce, well under the 125-byte limit.
2. A fake Pong with nonce `999` does not match the active probe, so it returns `false` and does **not** clear `awaiting`.
3. The matching Pong arrives at simulated timestamp `25 ms`, returning `true`, clearing pending, and recording RTT `25 ms`.
4. `issueProbe(5 * second)` opens the second probe. After 2 seconds with a 3-second timeout, `expired == false`; after 4 seconds, `true`.
5. `ByteBuffer.duplicate()` reads the nonce without mutating the original buffer's position; in a real callback, read/copy before the callback stage completes.
6. `TimeUnit.NANOSECONDS.toMillis` displays RTT in milliseconds; internal values stay in nanoseconds for comparison.

**Intentional limitations of the tracker:** simulated time is passed from outside for easy unit testing; it does not yet integrate thread scheduling, `sendPing` failures, connection generations, close/reconnect, or random nonce sources. In systems with callbacks and timers on different threads, you must **synchronize state access** or serialize state transitions onto a single event loop. Never use this unsynchronized class directly from multiple threads.

## 10. Combining the Tracker with `WebSocket.Listener` and a Scheduler

After understanding both examples, a production design typically comprises:

1. **Listener** receiving `onPong`, copying payload, and forwarding events to a heartbeat controller.
2. **Heartbeat controller** tracking `pendingNonce`, `sentAt`, `deadline`, `connectionGeneration`, and state.
3. **Scheduler** periodically evaluating connection idleness and deciding whether to send Ping or signal timeout.
4. **WebSocket transport** executing `sendPing`, observing completion, and calling `sendClose`/`abort`.
5. **Reconnect manager** active only when the use case still wants a connection; applying backoff, attempt limits, and re-authentication as needed.

Illustrating sending a probe in a service with `WebSocket socket` and `HeartbeatTracker tracker`:

```java
ByteBuffer pingPayload = tracker.createProbe(System.nanoTime());

socket.sendPing(pingPayload).whenComplete((ws, failure) -> {
    if (failure != null) {
        // Cancel current probe and record send failure;
        // do not treat it as an ordinary Pong timeout.
        tracker.onSendFailure(failure);
    }
});
```

**This is solely integration-oriented pseudocode**, because `HeartbeatTracker`, `createProbe`, and `onSendFailure` are **application-defined** methods, not built-in Java SE APIs. The class is named differently from `Tracker` in the demo to avoid implying you can copy the snippet without writing a controller. Production code requires state synchronization and error callback handling.

Corresponding listener receiving Pong:

```java
@Override
public CompletionStage<?> onPong(
        WebSocket socket, ByteBuffer message) {
    ByteBuffer view = message.duplicate();
    byte[] payload = new byte[view.remaining()];
    view.get(payload);

    // Hand independent payload to a thread-safe controller;
    // the controller verifies nonce and updates receipt timestamp.
    heartbeatEvents.offer(payload);

    socket.request(1);
    return CompletableFuture.completedFuture(null);
}
```

**These are methods inside a listener class with an application-declared `heartbeatEvents`**, not a standalone program; when using a queue, it must be **bounded with a full-queue policy**. In real callbacks, if `offer` fails, never silently drop Pongs repeatedly while still treating the connection as healthy. Very fast processing can alternatively run directly inside the callback if state is properly synchronized.

### A Sensible Ping Schedule Must Account for the Environment

There is no **30-second** or **5-second** interval that is universally "right" for every WebSocket. Choose based on:

- Idle timeouts of servers, reverse proxies, load balancers, NATs, and cellular networks.
- Typical RTT latency, jitter, and system/GC pauses.
- Application message frequency: if data is already flowing regularly, frequent Pings may be unnecessary.
- Power/bandwidth budgets on mobile or IoT devices.
- Concurrent connection count: every client pinging once per second can create substantial load.
- Reconnect quotas, cost of false-positive liveness failures, and business SLAs.

Example **illustrative policy**, not a Java default:

```text
heartbeatInterval = 30s
pongTimeout       = 10s
maxOutstanding    = 1 probe
onTimeout         = mark suspect, close/abort, reconnect with jitter
reconnectDelay    = exponential backoff, bounded attempts
```

If a timer wakes late due to OS suspend or a GC pause, use a **monotonic clock** and consider a buffer/grace period to reduce false positives. Never continuously close and reconnect solely because a timer fired slightly late once.

## 11. Liveness, Socket State, and Business Readiness Differ

| Signal | What Can You Conclude? | What Can You NOT Conclude? |
| --- | --- | --- |
| `buildAsync` completes | WebSocket handshake succeeded at that time | That the connection will remain alive minutes later |
| `socket.isInputClosed() == false` | Input side has not been marked closed | That the peer is currently online right now |
| `socket.isOutputClosed() == false` | Output side has not been marked closed | That the network can definitely deliver bytes |
| `sendPing` future completes normally | Send Ping operation finished per API | That Pong was received |
| `onPong` with matching nonce | Peer response observed for that probe | That peer will stay alive or business services are healthy |
| `onPong` with non-matching payload | A different/unrelated Pong arrived | That the current probe succeeded |
| `onClose` | Close frame was received | That all business processes completed |
| `onError` | An error occurred in WebSocket | That the error can recover without reconnecting |
| Heartbeat timeout | No Pong arrived by deadline | That peer definitely crashed; network could be slow or scheduling delayed |
| New application message | Data stream was recently active | That all backend dependencies are healthy |

**Separate three health layers:**

1. **TCP/network connectivity:** the path can still carry bytes.
2. **WebSocket liveness:** the peer replies to control frames.
3. **Application/business readiness:** the backend service can accept/process commands, sync data, and fulfill contracts.

A successful Pong is **insufficient** to confirm a database, message queue, or business operation permissions are healthy. When domain readiness is needed, design dedicated application-level heartbeat/health messages with proper authentication and schemas.

## 12. Ping/Pong Differs Across Servers, Browsers, and Java Clients

- **Java 11 WebSocket client:** provides `sendPing`, `sendPong`, and listener `onPing`/`onPong`.
- **Server frameworks:** depending on the library, may auto-reply to Ping or require callbacks for monitoring; consult actual implementation docs.
- **JavaScript WebSocket in browsers:** standard browser APIs **do not directly expose `sendPing` or `onPong` at the WebSocket protocol level** to application JavaScript. Browsers typically handle control frames in the background. If a browser app needs active heartbeat measurement, it commonly defines application-level messages such as JSON `{"type":"ping","id":"..."}` and response `{"type":"pong","id":"..."}`; the server must understand that schema.

**Do not confuse application ping with control Ping.** A JSON string `{"type":"ping"}` sent via `sendText` is a **data frame**, not opcode `0x9`. Java `Listener.onPing` will **not automatically receive** this application message; it arrives via `onText` if sent as text by the server.

Both heartbeat layers can coexist if distinct monitoring is needed, but avoid redundant cost or duplicate behaviors.

## 13. Handling Ping/Pong During Closure and Errors

### Normal Closure

When the user navigates away or the app no longer needs the connection:

1. Mark state `stopping` so the scheduler stops issuing new Pings.
2. Cancel pending timeout tasks and clear pending nonces.
3. Call `socket.sendClose(WebSocket.NORMAL_CLOSURE, "done")` to initiate an orderly close if the connection is still usable.
4. Observe the Close send future and `onClose` within an appropriate deadline; never wait infinitely.
5. Release application resources and do not auto-reconnect when closure was intentional.

### Abrupt Abort After Heartbeat Timeout

`WebSocket.abort()` abruptly closes input and output. It may be necessary when a connection is unresponsive, yet it **does not guarantee the server knows exactly why** or rolled back in-flight work. After abort, any business requests "sent without an observed result" may be in an **indeterminate** state.

### Avoiding Repeated-Close Races

A connection controller should use a **state machine** or atomic transitions:

```text
NEW -> CONNECTING -> OPEN -> SUSPECT -> CLOSING -> CLOSED
                        |          |
                        +-> FAILED +-> CLOSED
                                 |
                              reconnect?
```

This prevents races between `onPong` arriving right at timeout, `onError`, and user-initiated close. Once an old generation is closed, a late `onPong` event from that generation must **never** mutate the state of a newly reconnected WebSocket.

## 14. Concurrency Design and Safe Callbacks

Java 11 `WebSocket.Listener` guarantees callbacks for the **same WebSocket** run sequentially by design, yet that **does not guarantee your timer threads, UI threads, or controller threads** access state sequentially. A listener shared across multiple WebSockets can also receive callbacks from different sockets on different threads.

Two valid strategies:

- **Single event loop/thread owning state:** listener and scheduler push events into a bounded queue; the state machine processes them sequentially without needing heavy locking in core logic.
- **Explicitly synchronized state:** use `synchronized`, `AtomicReference`, concurrent collections, or suitable primitives to guard `awaitingPong`, nonce, and close state. All transitions must prevent lost updates.

**Never hold an application lock while blocking on a WebSocket future.** That can cause deadlock or starvation when a callback needs to update state under the same lock. Use completion callbacks and concise dispatch, or process asynchronously on a managed executor.

**Do not spawn a new scheduler per Ping.** Instead of each connection creating too many threads, share a bounded `ScheduledExecutorService` with clear task cancellation. When the application shuts down, shut down the executor cleanly with its lifecycle.

### Timeout Is Not "Java Errors Automatically After X Seconds Without Pong"

Java's `sendPing` does not provide a built-in business `Pong timeout`. `CompletableFuture.orTimeout(...)` on `sendPing`'s future bounds only the **send operation**, not the corresponding `onPong`. The Pong deadline must be tracked by the **heartbeat tracker** and matched against the proper nonce.

## 15. Useful Monitoring and Metrics

A WebSocket system can record the following metrics:

| Metric | Unit | Meaning |
| --- | --- | --- |
| `websocket_connections_open` | count | Number of connections currently considered open |
| `websocket_ping_sent_total` | count | Total Pings initiated |
| `websocket_pong_matched_total` | count | Pongs whose nonce matched a probe |
| `websocket_pong_unmatched_total` | count | Mismatched or unsolicited Pongs |
| `websocket_heartbeat_timeout_total` | count | Probes that exceeded their deadline |
| `websocket_rtt_ms` | histogram | Distribution of measured RTT |
| `websocket_close_total{reason}` | count | Closure count grouped by reason |
| `websocket_reconnect_attempt_total` | count | Number of reconnect attempts |
| `websocket_send_failure_total` | count | Ping/text/binary send futures completing with failure |

These are **illustrative metric names**, not mandatory Java API names. If using labels like `reason` or `endpoint`, keep label cardinality bounded to avoid time-series explosion. Never log raw ping payloads if they carry sensitive identifiers; ideally the nonce is a business-meaningless number.

For solid operations, monitor **RTT, timeout ratio, reconnect rate, and business error rate** together. Pings succeeding while business errors spike may point to downstream backend issues rather than the WebSocket connection itself.

## 16. Common Failure Scenarios Table

| Symptom | Cause | Resolution |
| --- | --- | --- |
| Calling `sendPing` and immediately assuming connection is healthy | Send future does not wait for Pong | Wait for `onPong` with matching nonce |
| Calling `sendPong` in every `onPing` | Unaware Java WebSocket replies Pong automatically | Let the implementation auto-reply; avoid redundant traffic |
| Listener receives only first Pong then goes silent | Forgot `request(1)` after overriding callback | Manage receive demand properly |
| Pong with different nonce still clears timeout | Did not match payload | Clear pending only when nonce matches |
| Sending Pings continuously while one probe awaits reply | Missing awaiting state | Allow at most one outstanding probe per policy |
| `sendPing` fails with `IllegalStateException` | Another Ping/Pong send operation is pending | Wait for prior send future to finish; avoid overlapping sends |
| 126+ byte payload | Control frames are capped at 125 bytes | Use an 8–16 byte nonce or small payload |
| Checking `capacity()` instead of `remaining()` | Buffer has non-default `position`/`limit` | Check `remaining()` |
| Modifying `ByteBuffer` right after `sendPing` | Send not finished yet | Do not access/modify buffer before future completes |
| Retaining `onPong` buffer after callback completes | Java may reclaim buffer | Copy bytes inside the callback |
| Using wall clock for RTT | System clock can jump | Use `System.nanoTime()` |
| Checking `isInputClosed()==false` and concluding peer is alive | Local state does not detect every silent disconnect | Use heartbeat or application traffic |
| Timeout set too low | Slow network, GC pause, scheduler delay | Tune intervals/grace periods from real metrics |
| Canceling WebSocket yet reconnecting infinitely | Missing user-requested close flag | Distinguish intentional stop from connection failure |
| Heartbeat of old connection updates new connection | Missing generation ID | Scope state per connection instance/generation |
| Sending Ping when output is closed | WebSocket cannot send | Check lifecycle and handle future failure |
| Seeing Pong and assuming backend is ready | Pong measures protocol liveness | Add application-level health signals if needed |
| Browser JS calls `sendPing` and errors | Browser WebSocket API has no such method | Use text/application-level heartbeats |
| Unit tests depend on real elapsed ms | Scheduler and OS timing are non-deterministic | Use a fake clock; use loopback tests for protocol behavior |

## 17. Practice Exercises

### Exercise 1 — Understanding Both Ping/Pong Directions

Run `WebSocketPingLoopbackDemo.java`. State clearly:
- Which Ping does the server send, and which Pong does the client send automatically?
- Which Ping does the client send, and which Pong does the server return?
- Why does the server still receive `Pong` even though `Seen.onPing` does not call `socket.sendPong`?

### Exercise 2 — Testing Payload Limits

Create `ByteBuffer`s containing 125 bytes and 126 bytes; call `sendPing` over a loopback connection. Observe future success/failure. Explain why length is measured from `position` to `limit` and why `sendPing` can fail with `IllegalArgumentException`.

### Exercise 3 — Forgetting `request(1)`

In the loopback example's listener, try removing `socket.request(1)` in `onPong`. Predict what breaks if the server sends multiple Pongs/Pings; why are callbacks not necessarily invoked even when network data arrives? Restore demand so the code keeps running continuously.

### Exercise 4 — Heartbeat with Nonce

Run `HeartbeatLogicDemo.java`. Change the wrong Pong nonce to the matching nonce and check `onPong`. Try issuing two consecutive probes before Pong returns: the tracker should throw `IllegalStateException` under the single-outstanding-probe policy.

### Exercise 5 — Clock and Timeout

Given a 30-second heartbeat interval and 10-second Pong timeout, write unit tests using a fake clock for three scenarios: matching Pong after 5 seconds, mismatched Pong after 5 seconds, and no Pong by 11 seconds. Do not use `Thread.sleep` in the unit tests.

### Exercise 6 — User Closes While Scheduler Prepares a Ping

Design an atomic transition from `OPEN` to `CLOSING`; a waiting scheduler task must skip issuing a new Ping. Explain how you prevent a late `onPong` from an old connection from updating a newly recreated connection.

### Exercise 7 — When Is an Application Heartbeat Needed?

A WebSocket receives Pongs properly, yet the application backend cannot process commands. Propose an application-level message with a request ID, status, and dedicated deadline, avoiding confusion with Ping frame `0x9`. Explain how browser JavaScript monitors application-level liveness.

### Completion Checklist

- [ ] Distinguish WebSocket control Ping (`0x9`), Pong (`0xA`), and Close (`0x8`).
- [ ] Know control payloads are capped at 125 bytes and replying Pongs must echo identical bytes.
- [ ] Know Java 11 automatically replies with Pong on receiving Ping; manual `sendPong` is normally unnecessary.
- [ ] Distinguish `sendPing` future completion from `onPong` response receipt.
- [ ] Understand `request(1)` maintains receive demand.
- [ ] Know how to handle `ByteBuffer` with `remaining()` and callback lifetimes.
- [ ] Design a heartbeat with nonce, one pending probe, RTT, and deadline using `System.nanoTime()`.
- [ ] Classify `onError`, `onClose`, timeout, and intentional close/abort actions.
- [ ] Never infer business health solely from Pong or `isInputClosed() == false`.
- [ ] Have run both Java 11 programs and verified stdout.

## 18. Official Documentation Still Applicable

1. [Java SE 11 — WebSocket](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/WebSocket.html): `sendPing`, `sendPong`, `sendClose`, `abort`, `request`, input/output states, and automatic Ping reply.
2. [Java SE 11 — WebSocket.Listener](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/WebSocket.Listener.html): `onOpen`, `onPing`, `onPong`, `onError`, `onClose`, and `ByteBuffer` usage rules.
3. [Java SE 11 — WebSocket.Builder](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/WebSocket.Builder.html): connecting via `buildAsync`, `connectTimeout`, and handshake configuration.
4. [Java SE 11 — ByteBuffer](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/nio/ByteBuffer.html): `remaining`, `position`, `limit`, `duplicate`.
5. [Java SE 11 — CompletableFuture](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/util/concurrent/CompletableFuture.html): tracking send completion, timeouts, and async errors.
6. [Java SE 11 — ScheduledExecutorService](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/util/concurrent/ScheduledExecutorService.html): running periodic heartbeats, canceling timers, and managing executors.
7. [RFC 6455 — WebSocket Protocol, Section 5.5](https://www.rfc-editor.org/rfc/rfc6455#section-5.5): Ping/Pong/Close control frames, 125-byte length limit, echoed payloads, unsolicited Pongs.
8. [Java SE 25 — WebSocket](https://docs.oracle.com/en/java/javase/25/docs/api/java.net.http/java/net/http/WebSocket.html): confirming the standard Java WebSocket client remains available on modern LTS JDKs.

**Practical rule:** use `sendPing` to **send a probe**, but confirm probe success only when **`onPong` returns the matching nonce within the deadline**. Java 11 sends Pong automatically upon receiving Ping; the application must manage receive demand, buffers, timers, errors, and connection lifecycles. A successful Pong signals WebSocket liveness at the time of the check — it does **not** guarantee the backend application is working properly or that the connection will stay alive forever.
