# Building a UDP Echo Service with Timeouts and Resource Management in Java

**Context:** Java 15 -> Hands-on. This lesson uses the still-supported `java.net.DatagramSocket` and `DatagramPacket` networking APIs, written for **Java 17+**, applying only concepts and practices suited to modern systems.

## 1. Objectives and Hands-on Outcomes

Build a **UDP echo service**: the client sends a datagram to the server; the server reads the exact number of received bytes and sends the payload back verbatim to the source IP address and port. Beyond echoing, the program must implement:

1. **Server timeout:** `receive()` waits at most 300 ms per iteration to check for a shutdown request; on an idle timeout, **the server keeps serving** rather than exiting.
2. **Client timeout:** limits response wait time **per attempt**; if no matching response arrives, retries up to the configured limit and then throws `SocketTimeoutException`.
3. **Resource management:** `DatagramSocket` is closed via `try-with-resources`/`AutoCloseable`; when asked to stop, `close()` wakes up the thread blocked on receiving datagrams.
4. **Data limits and encoding:** uses UTF-8, enforces size limits in **bytes**, respects `getLength()`/`getOffset()`, and avoids reading trailing unused buffer bytes.
5. **Testing:** includes a standalone smoke test exercising Unicode echo, timeouts on both sides, oversized datagrams, and clean server shutdown.

The sample binds to **`127.0.0.1` (IPv4 loopback)** for convenient local testing. Exposing a service to a real network requires appropriate bind addresses, firewalling, rate limiting, and protocol hardening.

## 2. Understanding UDP and "Echo"

UDP transmits **independent datagrams**. It makes **no guarantee** that a datagram will arrive, arrive once, arrive in order, or arrive before a deadline. A successful `DatagramSocket.send(...)` call means the datagram was accepted for local transmission—it **does not prove** the peer received or processed it.

Unlike TCP, UDP **does not provide a reliable connection-oriented byte stream**. `DatagramSocket.connect(host, port)` in Java only associates a default remote endpoint / peer filter with the socket; it **performs no TCP-style handshake** and adds no delivery guarantees.

Processing flow in the example:

```text
Client [ephemeral UDP port chosen by OS]       Server [127.0.0.1:7070]
    |                                                  |
    |---- datagram: "<requestId>|hello UDP" ---------->|
    |                                                  | receive -> check byte count
    |<--- echo back identical datagram ----------------|
    |                                                  |
    | match full requestId + message bytes             |
    | return "hello UDP" if matched                    |
```

The client prepends a `UUID` to the payload to distinguish responses to the current call from stale or unrelated packets. The server acts as a **transparent echo**, needing no knowledge of payload structure; it simply returns the exact bytes received. A UUID is **not** an authentication mechanism and does not prevent datagram spoofing.

Parameters chosen for this lesson:

| Parameter | Sample Value | Rationale |
| --- | --- | --- |
| Bind address | `127.0.0.1` | Local machine access only; avoids exposing a demo to the network. |
| Default port | `7070` | Easy manual runs; overridable via command-line arguments. |
| Max payload | **1,024 bytes** | Caps memory/packet size; covers UUID, `|`, and UTF-8 body. |
| Server receive buffer | **1,025 bytes** | If a datagram exceeds 1,024 bytes, 1,025 bytes are read and the packet is **dropped**, avoiding echoing truncated payloads at the threshold. |
| Server poll timeout | **300 ms** | Allows the loop to re-check the running flag without blocking forever. |
| Default client timeout | **800 ms/attempt**, max **2 attempts** | Demonstrates lost-response handling; total wait around 1.6 s plus overhead. |

**Why measure limits in bytes?** UTF-8 uses variable bytes per character. `"á".getBytes(UTF_8)` is 2 bytes, not 1. `String.length()` does not reflect UDP payload size. Oversized datagrams risk IP fragmentation and lower reliability; the 1,024-byte cap here is an **application demo limit**, not a universal network UDP maximum.

## 3. Essential Java APIs

| API | Role | Notes |
| --- | --- | --- |
| `new DatagramSocket(new InetSocketAddress(host, port))` | Binds server to specific address/port. | Throws `BindException` if port is in use. Port `0` lets the OS pick a free port, ideal for smoke tests. |
| `new DatagramSocket()` | Creates a client socket on an ephemeral port. | Must be closed when finished. |
| `DatagramPacket` | Holds buffer, `length`, address, and port. | Always use `getLength()` rather than `buffer.length` when reading datagrams. |
| `socket.receive(packet)` | Waits for an incoming datagram. | Can block; if buffer is smaller than the datagram, data is truncated. |
| `socket.setSoTimeout(ms)` | Bounds **a single receive wait**, in milliseconds. | On expiry, throws `SocketTimeoutException` while **keeping the socket usable**. `0` means wait indefinitely. |
| `socket.send(packet)` | Sends a datagram. | No automatic retry or delivery acknowledgment. |
| `socket.connect(host, port)` | Constrains the client's UDP peer endpoint. | Performs **no** handshake or authentication. |
| `socket.close()` | Releases the socket. | Wakes any thread blocked in `receive` with `SocketException`. |
| `try-with-resources` | Guarantees `close()` on scope exit. | Runs on both normal return and exceptions. |
| `System.nanoTime()` | Computes relative elapsed deadlines. | Better for timeouts than `currentTimeMillis()`, which shifts on system clock updates. |

Do not treat `DatagramSocket.setSoTimeout` as a **send timeout**: it governs `receive`. Do not treat `SocketTimeoutException` on the server as a fatal error requiring socket closure; in the server loop it simply means **no packet arrived** within 300 ms.

## 4. Server: `UdpEchoServer.java`

Create **`UdpEchoServer.java`** with the following complete code:

```java
import java.io.IOException;
import java.net.DatagramPacket;
import java.net.DatagramSocket;
import java.net.InetAddress;
import java.net.InetSocketAddress;
import java.net.SocketException;
import java.net.SocketTimeoutException;

public final class UdpEchoServer implements AutoCloseable {
    public static final int MAX_BYTES = 1024;
    private static final int RECEIVE_POLL_MS = 300;

    private final DatagramSocket socket;
    private volatile boolean running = true;

    public UdpEchoServer(InetAddress bindAddress, int port) throws SocketException {
        socket = new DatagramSocket(new InetSocketAddress(bindAddress, port));
        socket.setSoTimeout(RECEIVE_POLL_MS);
    }

    public int port() {
        return socket.getLocalPort();
    }

    public void serve() throws IOException {
        while (running) {
            byte[] buffer = new byte[MAX_BYTES + 1];
            DatagramPacket request = new DatagramPacket(buffer, buffer.length);
            try {
                socket.receive(request);
            } catch (SocketTimeoutException idle) {
                continue;
            } catch (SocketException closed) {
                if (!running) {
                    break;
                }
                throw closed;
            }

            if (request.getLength() > MAX_BYTES) {
                continue;
            }
            DatagramPacket reply = new DatagramPacket(
                    request.getData(), request.getOffset(), request.getLength(),
                    request.getAddress(), request.getPort());
            try {
                socket.send(reply);
            } catch (SocketException closed) {
                if (!running) {
                    break;
                }
                throw closed;
            }
        }
    }

    @Override
    public void close() {
        running = false;
        socket.close();
    }

    public static void main(String[] args) throws Exception {
        int port = args.length == 0 ? 7070 : Integer.parseInt(args[0]);
        InetAddress loopback = InetAddress.getByName("127.0.0.1");
        try (UdpEchoServer server = new UdpEchoServer(loopback, port)) {
            Runtime.getRuntime().addShutdownHook(
                    new Thread(server::close, "udp-echo-shutdown"));
            System.out.println("UDP echo listening on 127.0.0.1:" + server.port());
            server.serve();
        }
    }
}
```

**Flow explanation:**

1. The constructor binds the socket to the IP/port and sets `SO_TIMEOUT=300`. Standalone runs bind `127.0.0.1:7070` or the specified port; tests pass `0` so the OS assigns an ephemeral port retrieved via `port()`.
2. `serve()` receives datagrams in a loop. Each iteration allocates a **fresh buffer** and `DatagramPacket`, preventing the previous packet's length from affecting the next receive. If reusing packets, reset the buffer length explicitly before every receive.
3. On `SocketTimeoutException` during idle periods, the loop `continue`s and re-checks `running`. Timeout **never closes** the socket.
4. Reading up to `MAX_BYTES+1` detects packets exceeding the application limit; the server drops them instead of echoing truncated data. Datagrams larger than the buffer can still be truncated upon receipt, so never infer exact original sizes beyond the cap.
5. For valid payloads, build the reply packet from the **exact received bytes**, using `request.getOffset()`, `request.getLength()`, `request.getAddress()`, and `request.getPort()`. The destination port must be the **client's source port**, never hardcoded `7070`.
6. `close()` sets `running=false` (`volatile` ensures cross-thread visibility) and closes the socket. Since `close()` causes `receive()` to throw `SocketException`, the server exits the loop only when shutdown was requested; genuine socket errors propagate to the caller.
7. `main` uses `try-with-resources` and a shutdown hook for clean Ctrl+C exit on the command line. In embedded apps, the lifecycle manager should call `close()` on service teardown. `close()` is safe to call repeatedly without opening new sockets.

**Proper resource management:** a single `DatagramSocket` lives for the server's lifetime. Never open a socket per datagram, never leak resources on `send`/`receive` exceptions, and never swallow real socket failures as "normal timeouts".

## 5. Client: `UdpEchoClient.java`

Create **`UdpEchoClient.java`**:

```java
import java.io.IOException;
import java.net.DatagramPacket;
import java.net.DatagramSocket;
import java.net.InetAddress;
import java.net.SocketTimeoutException;
import java.nio.charset.StandardCharsets;
import java.util.Arrays;
import java.util.UUID;
import java.util.concurrent.TimeUnit;

public final class UdpEchoClient {
    public static String exchange(
            InetAddress host, int port, String message, int timeoutMs, int attempts)
            throws IOException {
        if (message == null || timeoutMs <= 0 || attempts <= 0) {
            throw new IllegalArgumentException("Invalid request or timeout settings");
        }

        String requestId = UUID.randomUUID().toString();
        byte[] sent = (requestId + "|" + message).getBytes(StandardCharsets.UTF_8);
        if (sent.length > UdpEchoServer.MAX_BYTES) {
            throw new IllegalArgumentException("UDP payload exceeds demo limit");
        }

        try (DatagramSocket socket = new DatagramSocket()) {
            socket.connect(host, port);
            DatagramPacket request = new DatagramPacket(sent, sent.length, host, port);

            for (int attempt = 1; attempt <= attempts; attempt++) {
                socket.send(request);
                long deadline = System.nanoTime()
                        + TimeUnit.MILLISECONDS.toNanos(timeoutMs);

                while (true) {
                    long remainingNs = deadline - System.nanoTime();
                    if (remainingNs <= 0) {
                        break;
                    }
                    int waitMs = (int) Math.max(1,
                            TimeUnit.NANOSECONDS.toMillis(remainingNs));
                    socket.setSoTimeout(waitMs);
                    byte[] buffer = new byte[UdpEchoServer.MAX_BYTES + 1];
                    DatagramPacket response = new DatagramPacket(buffer, buffer.length);
                    try {
                        socket.receive(response);
                    } catch (SocketTimeoutException timeout) {
                        break;
                    }
                    byte[] received = Arrays.copyOfRange(
                            response.getData(),
                            response.getOffset(),
                            response.getOffset() + response.getLength());
                    if (Arrays.equals(sent, received)) {
                        return message;
                    }
                    // An unmatched or stale response does not extend the deadline.
                }
            }
            throw new SocketTimeoutException(
                    "No matching UDP echo after " + attempts + " attempt(s)");
        }
    }

    public static void main(String[] args) throws Exception {
        int port = args.length == 0 ? 7070 : Integer.parseInt(args[0]);
        String message = args.length < 2
                ? "xin chào UDP"
                : String.join(" ", Arrays.copyOfRange(args, 1, args.length));
        String echoed = exchange(
                InetAddress.getByName("127.0.0.1"), port,
                message, 800, 2);
        System.out.println("Echo: " + echoed);
    }
}
```

**Notable design points:**

- `UUID.randomUUID() + "|" + message` tags each call with a distinct request ID. Within a single call, retries reuse the **same request ID** since they retry the same request. This simple echo protocol is safe to retry because the server is side-effect-free.
- `getBytes(StandardCharsets.UTF_8)` encodes to bytes before checking size; 1,024 bytes covers request ID, delimiter, and body. Oversized requests throw `IllegalArgumentException` **before creating a socket or sending**.
- `socket.connect(host, port)` filters incoming peer endpoints via the UDP API; this is **not** sender authentication and does not make UDP reliable. Responses are also matched **byte-for-byte** against the sent payload using `Arrays.equals`.
- Each attempt tracks its own deadline via `System.nanoTime()`. If a stale or mismatched datagram arrives, the client ignores it without **extending the deadline**. Simply calling `setSoTimeout(800)` repeatedly after wrong packets could exceed the overall wait budget.
- When an attempt's deadline expires, the client retries up to `attempts` times, then throws `SocketTimeoutException` so the caller can alert, log, or handle it. **Never retry infinitely.**
- The socket is inside `try-with-resources`, ensuring closure on success, timeout, or `IOException`. `setSoTimeout` does not close sockets.
- A nonexistent UDP endpoint can trigger `PortUnreachableException` on some OSes/JDKs when the socket is `connect`ed and receives ICMP unreachable; this is **not guaranteed**. Never write tests that assume `SocketTimeoutException` always fires when no server listens on that port.

**Production note:** Retries can deliver duplicate requests. For **non-idempotent** operations like payments or state writes, design server-side request IDs and deduplication rather than copying echo retry logic directly.

## 6. Compiling and Running Across Two Terminals

Requires JDK 17+ (e.g., JDK 17, 21, 25) and `javac`/`java` on the command line. Place all three `.java` files in the same directory without a `package` declaration.

In that directory, compile:

```bash
javac --release 17 -encoding UTF-8 UdpEchoServer.java UdpEchoClient.java UdpEchoSmokeTest.java
```

**Terminal A — start the server:**

```bash
java UdpEchoServer 7070
```

Once bound, the server prints:

```text
UDP echo listening on 127.0.0.1:7070
```

Terminal A keeps running and waiting for datagrams; it prints no log lines while idle. Stop it with Ctrl+C.

**Terminal B — send an echo request:**

```bash
java UdpEchoClient 7070 "xin chào UDP"
```

If the server is running and replies in time, the client prints verbatim:

```text
Echo: xin chào UDP
```

You can switch `7070` to another port in **both commands**, e.g. `java UdpEchoServer 7071` and `java UdpEchoClient 7071 "hello"`. Loopback testing normally requires no firewall exceptions, though local firewall policies can still affect behavior.

**What happens when no reply arrives?** The client tries up to 2 times, waiting up to 800 ms each, then throws `SocketTimeoutException` with the example's message. Some OSes surface an unreachable error sooner. To test timeouts **deterministically** in automated tests, bind a "silent" socket that never replies, as shown below.

## 7. Automated Testing: `UdpEchoSmokeTest.java`

Create **`UdpEchoSmokeTest.java`**:

```java
import java.net.DatagramSocket;
import java.net.InetAddress;
import java.net.InetSocketAddress;
import java.net.SocketTimeoutException;
import java.util.concurrent.atomic.AtomicReference;

public final class UdpEchoSmokeTest {
    public static void main(String[] args) throws Exception {
        InetAddress loopback = InetAddress.getByName("127.0.0.1");
        try (UdpEchoServer server = new UdpEchoServer(loopback, 0)) {
            AtomicReference<Throwable> serverFailure = new AtomicReference<>();
            Thread worker = new Thread(() -> {
                try {
                    server.serve();
                } catch (Throwable error) {
                    serverFailure.set(error);
                }
            }, "udp-test-server");
            worker.start();

            try {
                String first = UdpEchoClient.exchange(
                        loopback, server.port(), "xin chào UDP", 800, 2);
                if (!first.equals("xin chào UDP")) {
                    throw new AssertionError("Echo content mismatch");
                }
                System.out.println("Echo UTF-8: PASS");

                Thread.sleep(700);
                String second = UdpEchoClient.exchange(
                        loopback, server.port(), "after idle", 800, 2);
                if (!second.equals("after idle")) {
                    throw new AssertionError("Server stopped after idle timeout");
                }
                System.out.println("Server after idle timeout: PASS");

                try (DatagramSocket silent = new DatagramSocket(
                        new InetSocketAddress(loopback, 0))) {
                    try {
                        UdpEchoClient.exchange(loopback, silent.getLocalPort(),
                                "no response", 150, 1);
                        throw new AssertionError("Expected a client timeout");
                    } catch (SocketTimeoutException expected) {
                        System.out.println("Client timeout: PASS");
                    }
                }

                try {
                    UdpEchoClient.exchange(loopback, server.port(),
                            "á".repeat(1024), 200, 1);
                    throw new AssertionError("Oversized UTF-8 payload was accepted");
                } catch (IllegalArgumentException expected) {
                    System.out.println("UTF-8 byte limit: PASS");
                }
            } finally {
                server.close();
                worker.join(2_000);
            }

            if (worker.isAlive()) {
                throw new AssertionError("Server thread failed to stop");
            }
            if (serverFailure.get() != null) {
                throw new AssertionError("Server thread failed", serverFailure.get());
            }
            System.out.println("Clean shutdown: PASS");
        }
    }
}
```

Run after compiling:

```bash
java UdpEchoSmokeTest
```

Output when all conditions are met:

```text
Echo UTF-8: PASS
Server after idle timeout: PASS
Client timeout: PASS
UTF-8 byte limit: PASS
Clean shutdown: PASS
```

**What does this test suite verify?**

1. **Echo UTF-8:** the client sends `xin chào UDP` containing Vietnamese diacritics. The test passes only if the exact matching string returns.
2. **Server after idle timeout:** `Thread.sleep(700)` exceeds two `300 ms` poll intervals. Afterward, the same server still answers `after idle`, proving receive timeouts **do not break or exit the service**.
3. **Client timeout:** the test binds an ephemeral `DatagramSocket` that **never reads or replies**. The client sends to a bound silent socket, waits 150 ms with 1 attempt, and `SocketTimeoutException` is the expected outcome.
4. **UTF-8 byte limit:** `"á".repeat(1024)` exceeds 1,024 bytes; the client must throw `IllegalArgumentException` before sending.
5. **Clean shutdown:** `server.close()` unblocks the server thread; `join(2_000)` asserts timely termination; `AtomicReference<Throwable>` propagates server-thread exceptions to `main` so **no false PASS** can slip through.

The test binds `port=0` so the OS allocates free ports, preventing conflicts with `7070` and enabling concurrent execution alongside manual runs. Only the client's controlled `SocketTimeoutException` counts as a negative pass; bind, packet-handling, or shutdown failures must **never** pass.

**Nature of the smoke test:** exercises real communication between two UDP sockets **on the same machine**. It is a minimal integration test and does not prove traversal across NAT/firewalls, load capacity, security, or reliability on lossy networks. Run additional tests in deployment environments when receiving traffic from remote hosts.

## 8. Handling Timeouts, Retries, and Resource Lifecycle

### Comparing Server vs. Client Timeouts

| Aspect | Server | Client |
| --- | --- | --- |
| Waiting in `receive` | 300 ms, then re-checks running flag. | Waits up to remaining attempt deadline. |
| On `SocketTimeoutException` | Normal when idle; continues loop. | Ends current attempt wait; may retry. |
| On completion | `close()` sets stop flag and closes socket. | Returns result or throws; `try-with-resources` closes socket. |
| Automatic retries? | No; echoes only received datagrams. | Capped at 2 attempts in CLI demo. |
| Delivery guarantee? | None. | None; timeout means **no matching reply received**, not that the server never received the request. |

### Why Compute Deadlines with `System.nanoTime()`?

If you only set `socket.setSoTimeout(800)` and receive a stream of mismatched datagrams, each `receive` call could wait another 800 ms. Heavy peer traffic could push total wait time far past budget. This example maintains a **fixed deadline per attempt** and recomputes `setSoTimeout(remainingMs)` before each receive. `nanoTime` measures elapsed intervals immune to system wall-clock adjustments.

### Should `close()` Swallow Every `SocketException`?

**No.** The server treats `SocketException` as normal shutdown only when `running=false` from `close()`. Otherwise, the exception is rethrown so callers see real failures. Swallowing all socket errors as "server stopped" hides networking, permission, and programming bugs.

### When to Use `DatagramChannel`?

`DatagramSocket` fits demos and simple single-threaded services using `SO_TIMEOUT`. When you need **non-blocking I/O**, selectors, event-loop integration, or high multi-socket throughput, build on `java.nio.channels.DatagramChannel`. Both APIs remain supported; this lesson picks `DatagramSocket` for straightforward timeout and lifecycle visibility.

## 9. Common Mistakes When Building a UDP Echo Service

| Symptom | Common Cause | How to Check / Fix |
| --- | --- | --- |
| `BindException: Address already in use` | Another process holds the server port | Change ports on both server/client; use `port=0` in automated tests. |
| Client times out despite running server | Wrong IP/port, firewall, packet loss, server dropped oversize packet, ID mismatch | Verify IP/port, packet sizes, datagram counts, loopback, or packet capture. |
| `PortUnreachableException` | ICMP indicates unreachable endpoint; OS/JVM dependent | Handle as a network/endpoint error; never assume it always fires. |
| Echo prints garbage or trailing null bytes | Decoding entire buffer, ignoring `getLength()` | Slice strictly by `offset` and `length`. |
| Client sends oversized Unicode message | `String.length()` differs from UTF-8 byte length | Measure size after `getBytes(StandardCharsets.UTF_8)`. |
| Only the first packet works on server | Reusing `DatagramPacket` without resetting length | Allocate a fresh packet or call `setLength(...)` before `receive`. |
| Server exits when idle | Treating `SocketTimeoutException` as fatal | In the server demo, timeout merely triggers a stop-flag check. |
| Server hangs on shutdown in `receive` | No poll timeout and lifecycle never calls `close()` | Use a poll timeout or close the socket to wake the thread. |
| Test passes despite server crash | Background thread swallowed exception | Propagate errors to main thread and verify thread `join`. |
| Retries cause duplicate side effects | UDP can duplicate delivery; retries resend | Real business ops need idempotency keys/deduplication. |
| Assuming `connect` authenticates peers | UDP has no authentication or handshake | Implement application-layer authentication or secure transport. |

## 10. Hardening for Real Applications

This demo intentionally restricts itself to loopback and 1,024-byte echoes. Before moving onto a real network, evaluate at minimum:

- **Bind address and access scope:** do not switch blindly to `0.0.0.0`. Decide which interfaces should listen, configure firewalls, access control, and logging; public UDP echo services can be abused for IP-spoofed amplification.
- **Load limits:** rate limiting/anti-spam, metrics for packets received/echoed/dropped oversize, error and timeout counters, and measured buffer/worker sizing. UDP echo sends replies back to potentially spoofed source addresses, so access and rate controls are essential.
- **Explicit protocol:** encode version, request ID, message type, and application-level checksums/authentication where needed; avoid ad-hoc string concatenation for production protocols requiring extensibility, signing, or security.
- **Packet size/MTU:** keep payloads small enough for path MTU to avoid IP fragmentation; the 1,024-byte cap here is an arbitrary demo limit, **not a guarantee** against fragmentation on every network path.
- **Reliability:** UDP packets can be dropped, delayed, duplicated, or reordered. Retries with deadlines/backoff, request IDs, and duplicate handling must fit business semantics. A timeout never proves the server did not execute the request.
- **Security:** `socket.connect` and UUIDs provide **no** integrity, identity, or confidentiality. Use an appropriate security protocol (such as DTLS or application-layer authentication) with replay and authorization checks.
- **Lifecycle:** have the lifecycle manager call `close()` on shutdown, prevent worker threads from continuing after shutdown, and handle startup, timeout, and serving errors distinctly.

## 11. Extended Exercises

1. Replace `"xin chào UDP"` with strings containing emoji, Vietnamese diacritics, and long text; verify **UTF-8 byte limits** and full round-trip echoes.
2. Change `RECEIVE_POLL_MS` to 100 ms and measure server shutdown latency; compare against calling `close()` directly to wake `receive`.
3. Test `attempts=1` and `attempts=3` against the silent socket, measure each attempt's deadline, and confirm bounded retries.
4. Modify a test to send a datagram exceeding `MAX_BYTES` **bypassing the client validator**; observe the server dropping it instead of echoing truncated data.
5. Add counters for received, echoed, and oversize-dropped packets using thread-safe counters matching your threading model. Assert that only valid datagrams increment the echo counter.
6. Add a test that sends a **wrong-ID response** before the matching response. The client must ignore the wrong packet without extending the attempt's deadline.

**Completion criteria:** Able to run server and client independently, explain `SO_TIMEOUT` accurately, demonstrate bounded timeouts and retries, preserve datagram and UTF-8 boundaries, handle errors and clean socket closure, and state UDP's reliability and security limits.

## Official Technical Sources

- [Java SE DatagramSocket API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/net/DatagramSocket.html): `send`, `receive`, `connect`, `setSoTimeout`, `close`, and exceptions.
- [Java SE DatagramPacket API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/net/DatagramPacket.html): datagram buffer, offset, length, source address/port.
- [Java SE SocketTimeoutException API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/net/SocketTimeoutException.html): identifying socket operation timeouts.
- [RFC 768 — User Datagram Protocol](https://www.rfc-editor.org/rfc/rfc768): UDP provides no delivery or duplicate protection guarantees.
- [RFC 8085 — UDP Usage Guidelines](https://www.rfc-editor.org/rfc/rfc8085): guidance on datagram sizing, timeouts, reliability, congestion, and safe UDP deployment.

All APIs above remain supported in current Java SE. In real deployments, re-verify behavior on your target JDK, OS, and network path.
