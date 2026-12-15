# Testing Bidirectional WebSockets, Large Payloads, and Mid-Stream Closure (Java 11)

## 1. Goal

WebSocket maintains a **bidirectional (full-duplex)** connection once the opening handshake succeeds. Both client and server can proactively send text, binary, and control frames. In Java 11, the `java.net.http` module provides a **WebSocket client** via `HttpClient.newWebSocketBuilder()`, `WebSocket`, and `WebSocket.Listener`.

For genuinely reliable testing, merely connecting and sending `"hello"` is not enough. A test suite must verify:

1. **Bidirectional flow:** client→server, server→client, and server-initiated pushes.
2. **Message boundaries:** text/binary data can arrive in multiple parts; `last` determines when a logical message finishes.
3. **Large payloads:** data spanning multiple chunks/buffers preserves exact byte order without exhausting heap or hanging indefinitely.
4. **Mid-stream closure:** distinguishing a normal Close handshake, peer closing mid-transfer, client `abort()`, and transport disconnect without a Close frame.
5. **Asynchrony:** send future completion does not mean the server processed the message; callbacks can arrive at varying times.
6. **Operations:** backpressure, deadlines, size limits, cleanup, load testing, and race condition testing.

**Scope:** knowledge based on Java SE 11 and RFC 6455, remaining applicable on modern JDKs. JDK 11 provides a **WebSocket client**, not a general-purpose WebSocket server through `java.net.http`. Thus, **standalone unit tests** can verify fragment assembly without a network; testing real communication and mid-stream closure requires a **controllable test server**. The two levels are clearly separated below.

## 2. Java 11 API Knowledge You Must Get Right

### 2.1. Creating a Connection

```java
HttpClient client = HttpClient.newHttpClient();
WebSocket socket = client.newWebSocketBuilder()
        .connectTimeout(Duration.ofSeconds(5))
        .buildAsync(URI.create("ws://127.0.0.1:8787/echo"), listener)
        .get(10, TimeUnit.SECONDS);
```

This is an **excerpt placed inside a `throws Exception` method**; requires importing `java.net.URI`, `java.net.http.HttpClient`, `java.net.http.WebSocket`, `java.time.Duration`, and `java.util.concurrent.TimeUnit`; `listener` must be a `WebSocket.Listener`. The address is a **hypothetical endpoint for a test server you control**, not built into the JDK. In production, prefer `wss://` with trusted TLS configuration.

A `WebSocket` has independent **input** and **output** sides. When output closes, input does not necessarily close right away. `sendText`, `sendBinary`, `sendPing`, `sendPong`, and `sendClose` return `CompletableFuture<WebSocket>`. Future success means the **send operation completed per API**, not that the peer application saved the message.

### 2.2. Callbacks and Termination Conditions

| `WebSocket.Listener` Callback | Meaning | What Tests Must Verify |
| --- | --- | --- |
| `onOpen(socket)` | Connection open; called at most once | Start granting demand with `socket.request(1)` |
| `onText(socket, data, last)` | Receive part of a text message | Assemble parts; finalize message only when `last=true` |
| `onBinary(socket, data, last)` | Receive part of a binary message | Read strictly `position..limit`; track byte count/checksum |
| `onPing(socket, data)` | Receive Ping (≤125 bytes) | API automatically replies Pong; no need to send duplicate |
| `onPong(socket, data)` | Receive Pong | If testing heartbeats, correlate request/payload |
| `onClose(socket, code, reason)` | Receive Close frame; input closed; final callback | Verify status/reason and closed state |
| `onError(socket, error)` | Error; final callback; both sides closed | Test future must fail; do not wait for `onClose` |

`WebSocket.Listener` invokes callbacks sequentially for **one** socket, yet does not guarantee all callbacks run on the same thread. A listener shared across multiple sockets needs proper per-socket state and synchronization.

**`onClose` and `onError` are not two mandatory consecutive signals.** `onError` can arrive at any time after `onOpen`; when it occurs, do not expect a subsequent `onClose`. If the server **drops TCP without a Close frame**, the test must not assert that `onClose(1006)` is guaranteed to arrive.

### 2.3. `request(n)` Counts Callbacks, Not Bytes

Java 11's WebSocket maintains a **receive invocation counter**. `socket.request(n)` permits up to `n` additional calls among `onText`, `onBinary`, `onPing`, `onPong`, and `onClose`; `onOpen`/`onError` do not count in this group.

- `request(1)` permits **one receive callback**, not 1 byte and not 1 message.
- A message can span multiple `onText`/`onBinary` calls with `last=false`.
- `request(n <= 0)` is invalid: `WebSocket.request` throws `IllegalArgumentException`.
- Since `onClose` is also a receive callback, if the listener **fails to request more demand**, tests can hang waiting for Close.
- Default implementations of `onOpen` and receive data callbacks request one more invocation. When **overriding** those methods, manage `request` yourself.

Example of a listener processing synchronously:

```java
@Override
public CompletionStage<?> onBinary(
        WebSocket socket, ByteBuffer data, boolean last) {
    while (data.hasRemaining()) {
        int byteValue = data.get() & 0xff;
        processByte(byteValue);
    }
    socket.request(1);
    return null;
}
```

This is an **excerpt**, requiring an application-defined `processByte(int)` and importing `CompletionStage`, `ByteBuffer`, `WebSocket`. Returning `null` indicates callback data has been consumed and the JDK may reclaim the buffer; do not keep references for later processing.

### 2.4. Callback `CompletionStage` Does Not Replace Demand

For `onText`/`onBinary`/`onPing`/`onPong`, the returned `CompletionStage<?>` signals **when the JDK may reclaim the data**. It is independent of the `request(n)` counter: if demand already exists, the next callback can start **before** the previous callback's stage completes.

Therefore, for asynchronous processing:
- Either **copy the needed data** before returning from the callback into a bounded queue.
- Or keep the returned stage incomplete until downstream finishes, while granting demand in a controlled manner.
- Never keep `ByteBuffer`/`CharSequence` after the stage completes.
- Never treat `request(1)` as a heap ceiling; a single callback may carry a payload of many bytes.

## 3. Behavior-Based Testing Matrix

| Test Case | Setup / Trigger | Pass Criteria |
| --- | --- | --- |
| Connect and handshake | Real echo server, connect deadline | `buildAsync` completes, `onOpen` fires properly |
| Bidirectional text | Client sends text, server echoes | Unicode content matches, `last` completes |
| Server-initiated push | Server sends `SERVER_READY` before echo | Listener handles separately without confusing with echo |
| Bidirectional binary | Client sends bytes including `0x00`/`0xff` | Byte total, checksum, and message boundaries match |
| Fragmented text/binary | Send `last=false` then `true` | Assembles exact message regardless of callback count |
| Empty message | Empty text / empty binary | Message remains valid and completes |
| Large payload | 1 MiB+17 bytes or per memory budget | No lost/duplicate bytes; avoids needlessly holding full payload on heap |
| Ping/Pong | Client/server sends Ping mid-message | Valid Pong; does not corrupt message assembly state |
| Slow reader/writer | Server delays reads or writes | No deadlock; queues and memory stay bounded |
| Normal close | Client `sendClose(1000,"")` | Output closes; receives Close reply if server commits |
| Server Close mid-payload | Server sends Close after N-byte threshold | Test finishes or cleans up within deadline; never commits partial payload |
| Transport drop mid-payload | Server closes TCP without Close frame | Reports error or reasonable terminal state; never hangs |
| Client abort mid-send | Call `socket.abort()` while sends pending | Input/output close abruptly; pending sends fail per contract |
| Handshake failure | Server returns HTTP error / refuses upgrade | Build future fails; never sends data on non-existent socket |
| Shutdown races | Nearly simultaneous close from both sides | Never hard-assert timing-dependent order or chunk count |

**Tip:** clearly specify *input preconditions*, *what the server controls*, *deadlines*, *mandatory events*, and *events that can vary due to races*. For mid-stream closure tests, you must use a dedicated test server able to trigger Close or drop the connection at a precise point.

## 4. Testing True Bidirectionality

### 4.1. Send Completion Differs from Receive Completion

```text
Client: sendBinary(chunk, last)    → send future completes
Server: receives and processes     → logs/ACKs per test contract
Client: onBinary(..., last=true)   → receives complete echo
```

To conclude **round-trip PASS**, the test must wait for both the send future and a separate future completed inside `onText`/`onBinary` once the full message arrives. For side-effecting business operations, require an **application-level ACK** or server-side state check; merely seeing an echo does not guarantee a transaction committed.

The server may send proactive messages while the client is sending. A proper test routes messages by type, correlation ID, or envelope, never implicitly assuming the first incoming message is the reply to the first send.

### 4.2. Sending Fragments Sequentially

```java
socket.sendText("Xin ", false)
      .thenCompose(ws -> ws.sendText("chào Java 11", true));
```

The two calls above create **one text message** when both sends succeed: `false` means more fragments follow; `true` marks the final part. Never modify `CharSequence` before the send future completes. For binary:

```java
socket.sendBinary(ByteBuffer.wrap(new byte[]{1, 2}), false)
      .thenCompose(ws ->
              ws.sendBinary(ByteBuffer.wrap(new byte[]{3, 4}), true));
```

These examples are **excerpts** using a `WebSocket` variable `socket`. Never interleave text and binary within an unfinished message, and never overlap unfinished sends without coordination: `WebSocket` can throw `IllegalStateException`.

### 4.3. Do Not Assert Callback Count

The client may send 4 fragments while the server/client listener receives a callback count other than 4. Proper tests check:

- `last=true` arrives at message end.
- Length and checksum match.
- Byte order of the message is unchanged.
- No extra or missing messages per application protocol.

`onText` delivers valid `CharSequence`s under the Java 11 contract; if processing text as raw UTF-8 bytes manually, keep decoder state across chunk boundaries. Never compare UTF-16 character length with wire byte length as if they were always equal.

## 5. Large Payloads: Verifying Correctly Without Unbounded Heap

### 5.1. Generating Deterministic Chunks

A message of 1 MiB + 17 bytes contains 1,048,593 bytes: this total is **not divisible by 8192**, which helps catch trailing-remainder bugs. Use a deterministic byte pattern such as `(offset+i) % 251`, and a `CRC32` checksum for verification.

- **Send:** allocate `byte[]` ≤8192 bytes, wrap with `ByteBuffer.wrap`, call `sendBinary(chunk, last)`; **wait for the future** before mutating/reusing the buffer.
- **Receive:** read `ByteBuffer` in `onBinary` from `position` to `limit`, updating count and checksum.
- **Finish:** mark the message complete only when `last=true`, comparing byte count and checksum.
- **Memory:** do not blindly accumulate all chunks into `ByteArrayOutputStream` or `List<ByteBuffer>`.
- **Load testing:** test additional sizes 0, 1, 8191, 8192, 8193, and multiple MiB; measure peak memory across multiple concurrent sockets.

CRC32 is a tool for detecting data corruption in **tests**; it is not a cryptographic signature/HMAC protecting against intentional tampering.

### 5.2. `ByteBuffer` and Ownership

`sendBinary(ByteBuffer, boolean)` reads from `position` to `limit`. The Java 11 Javadoc requires **not accessing the buffer until the send future completes**; upon normal completion, the buffer has no unread bytes remaining.

On the receive side, `ByteBuffer` may be direct or read-only; never call `data.array()` assuming every buffer exposes an accessible backing array. Iterate with `hasRemaining()`/`get()`, or `duplicate()` when preserving cursor position.

```java
static long countAndHash(ByteBuffer data, CRC32 crc) {
    long n = 0;
    while (data.hasRemaining()) {
        crc.update(data.get() & 0xff);
        n++;
    }
    return n;
}
```

This is an **illustrative method** in a class importing `java.nio.ByteBuffer` and `java.util.zip.CRC32`.

**Do not confuse:** `capacity()` is the buffer's total capacity, while `remaining()` is the actual byte count in the readable region. Use `remaining()` for bounds and counting.

## 6. Standalone Java 11 Program: Unit Testing Fragment Assembly and CRC Verification

The program below **creates no network WebSockets**. It tests the **text and binary fragment processing** logic used by a real listener. This is a deterministic unit test and does not replace integration tests for handshake, backpressure, Close, or transport.

Create **`WebSocketFragmentUnitDemo.java`**:

```java
import java.nio.ByteBuffer;
import java.util.zip.CRC32;

public class WebSocketFragmentUnitDemo {

    static final class Collector {
        private final StringBuilder text = new StringBuilder();
        private String completeText;
        private int textParts;

        private final CRC32 crc = new CRC32();
        private long bytes;
        private long checksum;
        private boolean binaryComplete;

        void onTextPart(CharSequence fragment, boolean last) {
            text.append(fragment);
            textParts++;
            if (last) {
                completeText = text.toString();
                text.setLength(0);
            }
        }

        void onBinaryPart(ByteBuffer fragment, boolean last) {
            while (fragment.hasRemaining()) {
                crc.update(fragment.get() & 0xff);
                bytes++;
            }
            if (last) {
                checksum = crc.getValue();
                binaryComplete = true;
            }
        }
    }

    public static void main(String[] args) {
        Collector collector = new Collector();
        collector.onTextPart("Xin ", false);
        collector.onTextPart("chào Java 11", true);

        int total = 1024 * 1024 + 17;
        int blockSize = 8192;
        CRC32 expected = new CRC32();

        for (int offset = 0; offset < total; ) {
            int length = Math.min(blockSize, total - offset);
            byte[] chunk = new byte[length];

            for (int i = 0; i < length; i++) {
                chunk[i] = (byte) ((offset + i) % 251);
            }

            expected.update(chunk, 0, chunk.length);
            boolean last = offset + length == total;
            collector.onBinaryPart(
                    ByteBuffer.wrap(chunk), last);
            offset += length;
        }

        System.out.println("text=" + collector.completeText);
        System.out.println("text_parts=" + collector.textParts);
        System.out.println("binary_bytes=" + collector.bytes);
        System.out.println("checksum_match="
                + (expected.getValue() == collector.checksum));
        System.out.println("binary_completed="
                + collector.binaryComplete);
    }
}
```

Compile and run with **Java 11**:

```bash
javac --release 11 -encoding UTF-8 WebSocketFragmentUnitDemo.java
java WebSocketFragmentUnitDemo
```

Deterministic output:

```text
text=Xin chào Java 11
text_parts=2
binary_bytes=1048593
checksum_match=true
binary_completed=true
```

Explanation: the text message had two fragments; the binary message had 1,048,593 bytes across ≤8192 chunks, with only the final chunk having `last=true`. Both CRCs match due to identical byte generation and ordering. This unit test does not prove a WebSocket server works because it sends nothing over a network.

## 7. Java 11 Integration Test: Real Text and Binary Echo

Prepare a **test WebSocket echo server** matching this contract:

1. URL, e.g., `ws://127.0.0.1:8787/echo`, running in the test network.
2. Echoes a text or binary message **intact**, adding no prefix/suffix and altering no bytes.
3. Sends no unsolicited proactive messages on the `/echo` endpoint.
4. Accepts at least **1 MiB + 17 bytes** for a single binary message.
5. When the client sends Close code 1000, the server returns Close 1000 within a finite time.

**There is no built-in WebSocket server in Java 11's `java.net.http`**: you must start a separate server (library or test service). The code below is a **valid integration test client**, yet it cannot succeed unless an echo server fulfilling the contract is running.

Create **`WebSocketEchoIntegration.java`**:

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.WebSocket;
import java.nio.ByteBuffer;
import java.time.Duration;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionStage;
import java.util.concurrent.TimeUnit;
import java.util.zip.CRC32;

public class WebSocketEchoIntegration {

    static final class EchoListener implements WebSocket.Listener {
        final CompletableFuture<String> textDone =
                new CompletableFuture<>();
        final CompletableFuture<long[]> binaryDone =
                new CompletableFuture<>();
        final CompletableFuture<Integer> closeDone =
                new CompletableFuture<>();

        private final StringBuilder text = new StringBuilder();
        private final CRC32 receivedCrc = new CRC32();
        private long receivedBytes;

        @Override
        public void onOpen(WebSocket socket) {
            socket.request(1);
        }

        @Override
        public CompletionStage<?> onText(
                WebSocket socket, CharSequence part, boolean last) {
            text.append(part);
            if (last) {
                textDone.complete(text.toString());
            }
            socket.request(1);
            return null;
        }

        @Override
        public CompletionStage<?> onBinary(
                WebSocket socket, ByteBuffer part, boolean last) {
            while (part.hasRemaining()) {
                receivedCrc.update(part.get() & 0xff);
                receivedBytes++;
            }
            if (last) {
                binaryDone.complete(new long[]{
                        receivedBytes, receivedCrc.getValue()
                });
            }
            socket.request(1);
            return null;
        }

        @Override
        public CompletionStage<?> onClose(
                WebSocket socket, int code, String reason) {
            if (!textDone.isDone()) {
                textDone.completeExceptionally(
                        new IllegalStateException("closed before text"));
            }
            if (!binaryDone.isDone()) {
                binaryDone.completeExceptionally(
                        new IllegalStateException("closed before binary"));
            }
            closeDone.complete(code);
            return null;
        }

        @Override
        public void onError(WebSocket socket, Throwable error) {
            textDone.completeExceptionally(error);
            binaryDone.completeExceptionally(error);
            closeDone.completeExceptionally(error);
        }
    }

    public static void main(String[] args) throws Exception {
        if (args.length != 1) {
            throw new IllegalArgumentException(
                    "Usage: java WebSocketEchoIntegration <ws-echo-uri>");
        }

        HttpClient client = HttpClient.newHttpClient();
        EchoListener listener = new EchoListener();
        WebSocket socket = client.newWebSocketBuilder()
                .connectTimeout(Duration.ofSeconds(5))
                .buildAsync(URI.create(args[0]), listener)
                .get(10, TimeUnit.SECONDS);

        try {
            socket.sendText("Xin ", false)
                  .get(10, TimeUnit.SECONDS);
            socket.sendText("chào Java 11", true)
                  .get(10, TimeUnit.SECONDS);

            String text = listener.textDone
                    .get(10, TimeUnit.SECONDS);
            if (!"Xin chào Java 11".equals(text)) {
                throw new AssertionError("Text mismatch");
            }
            System.out.println("text_roundtrip=true");

            int total = 1024 * 1024 + 17;
            int blockSize = 8192;
            CRC32 expected = new CRC32();

            for (int offset = 0; offset < total; ) {
                int len = Math.min(blockSize, total - offset);
                byte[] chunk = new byte[len];
                for (int i = 0; i < len; i++) {
                    chunk[i] = (byte) ((offset + i) % 251);
                }
                expected.update(chunk, 0, len);
                boolean last = offset + len == total;
                socket.sendBinary(ByteBuffer.wrap(chunk), last)
                      .get(10, TimeUnit.SECONDS);
                offset += len;
            }

            long[] received = listener.binaryDone
                    .get(20, TimeUnit.SECONDS);
            if (received[0] != total ||
                    received[1] != expected.getValue()) {
                throw new AssertionError("Binary mismatch");
            }
            System.out.println("binary_roundtrip=true");
            System.out.println("binary_bytes=" + received[0]);

            socket.sendClose(WebSocket.NORMAL_CLOSURE, "")
                  .get(10, TimeUnit.SECONDS);
            int closeCode = listener.closeDone
                    .get(10, TimeUnit.SECONDS);
            if (closeCode != WebSocket.NORMAL_CLOSURE) {
                throw new AssertionError("Close status=" + closeCode);
            }
            System.out.println("normal_close=" + closeCode);
        } finally {
            if (!socket.isInputClosed() ||
                    !socket.isOutputClosed()) {
                socket.abort();
            }
        }
    }
}
```

Compile and run once the **test server has started**:

```bash
javac --release 11 -encoding UTF-8 WebSocketEchoIntegration.java
java WebSocketEchoIntegration ws://127.0.0.1:8787/echo
```

If the server honors the contract and does not time out, the output will be:

```text
text_roundtrip=true
binary_roundtrip=true
binary_bytes=1048593
normal_close=1000
```

**Note:** this is **conditional output**, not a claim that a live connection was already run. If the server is absent, sends different data, closes early, or exceeds the deadline, the test must fail. The code does not treat `sendBinary` future success as having received the echo; it waits for `onBinary(last=true)` and then verifies both byte count and CRC.

**Example limitations:** `EchoListener` expects only one text message and one binary message sequentially on one socket. When the server also pushes proactive messages or other message types, add a protocol envelope/correlation ID and state machine to route them. Never reuse this single-message listener across independent sessions.

## 8. Normal Close: `sendClose`, `onClose`, and Two Half-Connections

`socket.sendClose(WebSocket.NORMAL_CLOSURE, "")` sends a Close frame with code **1000**, requesting an orderly closure of **output**. Per the Java 11 Javadoc, input **may remain open** until a peer Close, `abort`, or error occurs.

```text
Client                                  Server
  |----------- data message ------------>|
  |<---------- echo/ack ------------------|
  |----------- Close(1000) ------------->|
  |<---------- Close(1000) --------------|
  | onClose(...,1000,...)                |
  | input/output closed                  |
```

Do not assert at the moment `sendClose`'s future completes that `isInputClosed()` is necessarily `true`. The Close-send future and Close-receive callback are **two independent milestones**. If the server does not reply within the deadline, the test must call `abort()` to release resources.

### 8.1. Close Codes and Reasons

- `1000`: normal closure.
- `1001`: endpoint going away / shutting down.
- `1009`: message too big for the peer to process.
- `1006`: solely for describing abnormal closure when no Close frame occurred; **must not be sent** via `sendClose(1006, ...)`.
- Java 11's `sendClose` accepts only API-valid codes (not every code in 1000–4999 is usable). UTF-8 `reason` must be **at most 123 bytes**, not merely 123 Java characters.
- Ping/Pong/Close are control frames; RFC 6455 caps their payload at **≤125 bytes** and forbids fragmenting them.

When testing an abrupt TCP drop, do not send a fake Close frame with code 1006 to "simulate" it. Close the test server's transport directly and observe the real error.

## 9. Mid-Stream Closure: Three Distinct Paths to Test

### 9.1. Server Proactively Closes Mid-Payload

Design a dedicated endpoint `ws://127.0.0.1:8787/close-mid`. The test server must:

1. Complete the opening handshake.
2. Receive a binary message from the client split into multiple fragments.
3. Once a threshold is reached—e.g., **64 KiB**—**proactively send a valid Close frame**, without waiting for the client to finish sending the message.
4. Log byte count, Close send timestamp, and socket state for test verification.
5. Close cleanly per protocol, or drop transport after a deadline and record that explicitly in the test result.

**Important point about races:** never assert "chunk 9 must fail" or "the client sends exactly 65,536 bytes". Schedulers, network buffers, and the JDK can cause some send futures to succeed before or after Close. Tests should verify:

- The client observes **Close or an error** within the deadline, or the test aborts at the deadline and fails clearly.
- Any message that never received `last=true` is **not** marked as complete.
- Partial business data is never committed unless the application protocol explicitly permits partial ingestion with separate verification.
- Hanging futures are resolved; cleanup runs on both client and server.
- Server-side logs confirm it genuinely initiated Close at the threshold.

```text
T0 client starts sending 8192-byte fragments
T1 server confirms >= 64 KiB
T2 server sends Close
T3 client sees sends succeed or fail, depending on race
T4 listener receives onClose or onError
T5 test cleans up, cross-checks server logs and business state
```

This is a **test scenario**, not an immutable ordering. You can use a barrier/out-of-band control channel on the test server to trigger Close right at the threshold, though the exact number of bytes in flight on the wire can still vary.

### 9.2. Client Proactively Stops While Receiving

If the client refuses to continue receiving an oversized payload, it can **send Close** per policy or call `abort()` to stop immediately. `sendClose` is the protocol-level path, whereas `abort` closes both input and output **abruptly**.

Illustrative size check:

```java
long incoming = data.remaining();
if (incoming > limitBytes - acceptedBytes) {
    socket.sendClose(1009, "message too big");
    // Mark message rejected; wait for Close with deadline.
    // If handshake does not finish, abort to clean up.
    return null;
}
acceptedBytes += incoming;
```

This is an **excerpt** inside `onBinary`, requiring valid `limitBytes`, `acceptedBytes`, `data`, and `socket`. Verify `acceptedBytes <= limitBytes` before subtraction, bounding **per message** or per connection according to policy. Do not treat `request(1)` as a byte limit. To reject **immediately** without waiting for a handshake, you may call `abort()`, accepting the loss of graceful close.

### 9.3. Peer Drops TCP or Network Disconnects Unexpectedly

This is not a Close handshake. The test server closes the socket/process while the client is sending or receiving.

- `onError` or failed send futures may appear; do **not** require `onClose`.
- Some data may have already reached the server; never deduce "nothing was processed" merely because the future failed.
- Do not assert exact OS/JDK exception classes or messages across all platforms.
- Never wait indefinitely; enforce deadlines and `finally`/`abort`.
- For side-effecting operations, use idempotency/correlation or server-side state lookup rather than unconditional retries.

Per Java 11's `WebSocket.abort()`, once it returns, both input and output are closed and pending sends fail with `IOException`. Do not assume `abort()` sends Close frame 1000 or that the peer detects it instantaneously.

## 10. Synchronizing Tests Properly: Do Not Rely on `sleep`

A test easily turns flaky if it uses:

```java
socket.sendText("hello", true);
Thread.sleep(100);
```

This is an **anti-pattern excerpt**: it awaits neither the send future nor message reception; 100 ms guarantees nothing for callbacks under CI load.

Replace with:

- **Send** future, awaited with a timeout.
- **Full-message receive** future, completed in the callback when `last=true`.
- Futures for **`onClose`** and **`onError`**, or an explicitly encoded completion outcome.
- A server-side audit channel proving bytes reached the server and Close was sent.
- **Per-step** timeouts and an **overall scenario** deadline; exceeding them fails and cleans up.
- `CompletableFuture.anyOf` when waiting on close *or* error, while still handling the remaining future without leaving orphan tasks.

### 10.1. State Machine to Observe

```text
CONNECTING
   ├── HANDSHAKE_FAILED
   └── OPEN
        ├── DATA_SENDING / DATA_RECEIVING
        │    ├── MESSAGE_COMPLETE (last=true)
        │    ├── CLOSE_SENT
        │    └── ERROR
        ├── CLOSE_RECEIVED
        ├── CLOSED
        └── ABORTED
```

This is a **business testing model**, not a public JDK enum. Ensure you never transition to `MESSAGE_COMPLETE` on a `last=false` fragment, never start new sends after output closes, and never wait for `onClose` after `onError`.

### 10.2. Cleanup When Deadline Is Exceeded

```java
try {
    // Run assertions with get(timeout, TimeUnit.SECONDS)
    // on key futures.
} finally {
    if (!socket.isInputClosed() ||
            !socket.isOutputClosed()) {
        socket.abort();
    }
}
```

This is an **excerpt** where `socket` was created successfully by the builder. Java 11 `HttpClient` lacks `close()`/`shutdown()` like JDK 21+; manage the client per application lifecycle, and in tests clean up opened sockets and test-owned executors.

## 11. Stress Testing, Backpressure, and Memory Budgets

After single-connection scenarios, test multiple connections and messages:

| Experiment | What to Observe |
| --- | --- |
| 1, 10, 100 concurrent sockets (per CI capacity) | Active connections, CPU, peak heap, latency |
| 0/1-byte, 8191/8192/8193-byte payloads | Buffer boundaries, empty payloads, and remainder bytes |
| Multi-MiB payloads | Peak heap, callback count, send/receive duration |
| Very slow server reader | Whether send futures/queues stall, whether timeouts trigger |
| Minimal client `request` demand | Whether callbacks pause per demand and Close still delivers |
| Server push during client upload | No deadlock and no message mixing |
| Ping/Pong mid-fragmented message | Does not drop message assembly state |
| Nearly simultaneous close from both sides | No assumptions on callback ordering; proper cleanup |
| Server aborts mid-binary | Partial message never committed; error callbacks handled |

Every test must bound **total bytes**, **connection count**, **duration**, **pending futures**, and **downstream queues**. In stress tests, avoid retaining hundreds of full payloads on the heap solely for comparison; verify with checksums/byte counts or stream to test files. CRC32 works well for testing lost/corrupted bytes, not as a security substitute.

Particularly with Unicode text, characters can span multiple UTF-8 bytes; if processing at the byte level, use a stateful decoder. `Listener.onText` receives valid `CharSequence`s; never equate "`String` length" with "wire bytes sent" as if they were the same unit.

## 12. Protocol Security During Testing

- **`wss://`:** use valid certificates or a scoped test truststore; never disable TLS verification to make tests pass.
- **Handshake:** server errors or non-upgrade responses must fail connection setup; never assume WebSocket opened.
- **Authorization:** if the handshake carries tokens/cookies, never log raw headers or URL queries; use synthetic test credentials.
- **Masking:** RFC 6455 requires client→server frames to be masked; use a compliant test server rather than altering protocol rules to pass tests.
- **Payload limits:** server and client both need business maximums; `1009` indicates message too big when closing per protocol.
- **Ping/Pong:** control payloads are capped at 125 bytes and unfragmented, unlike long text/binary messages.
- **Reserved close codes:** never send 1006/1005 as Close frames, and never simulate network drops with invalid close codes.
- **Side-effecting actions:** send-future success does not prove server commit; verify ACKs/deduplication/business state before retrying.
- **Logs:** log only event codes, safe correlation IDs, byte counts, and status; never log raw secrets or huge payloads.
- **Test server:** use dedicated ports, shut down at CI end, and never target production endpoints to provoke mid-stream Close/abort stress.

## 13. Common Mistakes to Avoid

| Mistake | Consequence | Correct Approach |
| --- | --- | --- |
| Asserting only `sendBinary` future | Does not prove round-trip | Wait for listener full message and verify checksum |
| Asserting `onBinary` count equals `sendBinary` count | Callbacks do not map 1:1 to frames | Rely on `last`, byte count, and ordering |
| Forgetting `request(1)` | May receive no further callbacks or Close | Grant demand properly across receive methods |
| Treating `request(1)` as 1 byte | Wrong unit; risks exceeding heap budget | Cap total bytes separately |
| Returning `null` then keeping callback `ByteBuffer` | Data may be reclaimed | Copy or hold stage incomplete per ownership contract |
| Using `capacity()` instead of `remaining()` | Wrong byte count | Count the `position..limit` region |
| Reusing/mutating buffer before send future finishes | Outbound payload can corrupt | Wait for future before reusing |
| Using `StringBuilder` for unbounded payloads | Risk of OOME | Stream/chunk/checksum with caps |
| Sending concurrent text/binary during unfinished fragments | Invalid state, exception | Chain send futures; finish each message properly |
| Assuming `sendClose` closes input too | Breaks half-close semantics | Wait for peer Close or abort on timeout |
| Expecting `onClose(1006)` on TCP reset | Not a valid Close frame | Observe `onError` and clean up |
| Calling `sendClose(1006, ...)` | Forbidden close code | Test real transport drops instead |
| Asserting exact sent chunk count when server closes early | Timing/race flakiness | Assert terminal state, deadlines, cleanup, and server audit |
| Using `Thread.sleep(100)` to wait for callbacks | Flaky tests under CI | Use timed futures and server barriers |
| Failing to clean up when tests fail | Leaked sockets/threads | `finally`, `abort`, and server teardown |
| Leaving large load tests unbounded | Exhausts heap/CI | Enforce byte/concurrency/deadline caps |
| Testing mid-stream Close against a public echo server | No control over timing or server logs | Use a dedicated test server with active scenarios |

## 14. Practice Exercises

**Exercise 1.** The client calls `sendBinary(data, true)` and the future completes. Is that enough to conclude the server received and saved all data?

**Answer:** No. The future represents the send operation; you need a server ACK/log or a complete echo with `last=true`, and for business logic, an independent state verification.

**Exercise 2.** The client sends 4 fragments and the listener receives 6 `onBinary` callbacks. Is that automatically an error?

**Answer:** No. Callback boundaries need not match send boundaries. Tests verify byte count, checksum, ordering, and `last`.

**Exercise 3.** How many bytes does `request(1)` allow receiving?

**Answer:** Unspecified. It permits **one more receive callback**, which can carry varying byte counts; cap total bytes separately.

**Exercise 4.** `sendClose(1000,"")` finishes, `isOutputClosed()==true` yet `isInputClosed()==false`. Is this an error?

**Answer:** No. Output and input are two independent sides. Wait for peer Close or apply timeout/`abort`.

**Exercise 5.** The server drops TCP mid-payload. Is `onClose(1006)` guaranteed?

**Answer:** No. There is no Close frame; `onError` or failed send futures may occur. `1006` is never sent in a Close frame.

**Exercise 6.** Why is `CRC32` combined with byte count better than byte count alone?

**Answer:** Two payloads can have identical sizes yet differ in byte contents. CRC32 catches corruption in tests, though it does not replace security against attackers.

**Exercise 7.** Why must `ByteBuffer` not be retained past completion of `onBinary`'s returned `CompletionStage`?

**Answer:** The JDK is allowed to reclaim the data. For deferred processing, copy the valid region or defer stage completion while managing demand.

**Exercise 8.** The server closes after a 64 KiB threshold, and the client succeeds in sending one extra chunk. Should the test fail immediately?

**Answer:** Not necessarily. Send operations and networking involve races; assert terminal state, deadlines, cleanup, and never committing incomplete messages, rather than hardcoding chunk counts.

## 15. Checklist and Current Documentation

Before accepting a WebSocket test suite:

1. Does it test **bidirectionality** and separate server pushes, not just send futures?
2. Does it handle text/binary fragmentation via `last`, independent of callback count?
3. Does it cover empty payloads, boundary buffers, 1 MiB+17, and Unicode data?
4. Does it check checksum/byte count without needlessly retaining huge payloads on heap?
5. Does the listener call `request(n>0)` in the right units and honor `CompletionStage` ownership?
6. Does it test `sendClose` separately from `abort()` and TCP drops?
7. Does it test server Close mid-payload, synchronized with barriers and server-side audit logs?
8. Does it enforce connect/send/receive/close deadlines and clean up even when assertions fail?
9. Does it account for races without asserting ordering or byte counts not guaranteed by the API?
10. Does it bound concurrency, sanitize logs, enforce TLS, and verify business policies?

**Remember:** Java 11 WebSocket supports full-duplex communication, yet **send completion ≠ receive completion ≠ server commit**; large payloads need streaming and checksums; `request(n)` counts callbacks; `sendClose` closes output while `abort` cuts both sides; mid-stream closure tests need a controllable server and must not hardcode race outcomes.

**Official Documentation, Still Applicable on Modern JDKs:**

- [Oracle Java SE 11 — `WebSocket`](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/WebSocket.html): sending messages/Close, `request`, `abort`, input/output states.
- [Oracle Java SE 11 — `WebSocket.Listener`](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/WebSocket.Listener.html): callbacks, `last`, returned stage, and lifecycle.
- [Oracle Java SE 11 — `WebSocket.Builder`](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/WebSocket.Builder.html): `connectTimeout`, `buildAsync`.
- [Oracle Java SE 11 — `HttpClient`](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpClient.html): WebSocket builder.
- [RFC 6455 — The WebSocket Protocol](https://www.rfc-editor.org/rfc/rfc6455): full-duplex, control frames, masking, and closing handshake.
- [Oracle Java SE 25 — `WebSocket`](https://docs.oracle.com/en/java/javase/25/docs/api/java.net.http/java/net/http/WebSocket.html): confirms the API remains present on modern JDKs.
