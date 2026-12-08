# Blocking I/O and the Thread-per-Connection Model

In the **Java I/O and Reactor** chapter of the **RUNTIME_NETWORK_ENGINE_NETTY** module, before using Netty's `EventLoop`, `Channel`, and `ChannelPipeline`, it is essential to understand the traditional TCP server model in Java: **Blocking I/O with one thread handling each connection** (*thread per connection*). This is an intuitive approach to building network clients/servers, and at the same time explains why systems serving many concurrent connections often transition to non-blocking I/O or the Reactor model.

**Blocking I/O** describes the behavior of read/write calls: when an operation does not yet have a result, the executing thread may have to wait. **Thread per connection** describes how concurrency is structured: each accepted socket has its own dedicated thread responsible for handling it. The two concepts often go together, but they are not the same thing: you can use blocking I/O with a thread pool, and you can also use one thread per connection with virtual threads in modern Java.

After this lesson, you should be able to:

1. Explain why `ServerSocket.accept()`, `InputStream.read()`, and certain write operations can make a thread wait.
2. Draw the TCP connection lifecycle and point out the role of the connection-accepting thread versus the client-serving threads.
3. Write a Java TCP server using blocking I/O with framing, timeouts, resource cleanup, and connection limits.
4. Analyze bottlenecks in thread count, memory, latency, and context switching as the number of connections grows.
5. Correctly explain the motivation for Reactor/Netty and distinguish it from virtual threads.

## 1. What Does Blocking I/O Mean?

With `java.net.ServerSocket`, `java.net.Socket`, and traditional read/write streams from `java.io`, applications typically write sequential statements in order: accept connection → read data → process → write response. If data has not arrived yet, the read call **does not return for the subsequent code to continue running**.

| Call | Condition that may cause waiting | Result / notes |
| --- | --- | --- |
| `ServerSocket.accept()` | No new connection has been accepted yet | Returns a `Socket` when a connection arrives; may fail if the server socket closes or encounters an error |
| `Socket.getInputStream().read()` | No bytes have arrived yet and the stream has not reached EOF | Returns the number of bytes read, or `-1` at end of stream; may throw an exception |
| `DataInputStream.readFully(bytes)` | Not enough requested bytes have been received yet | Reads until enough bytes are obtained, or throws `EOFException`/exception if it cannot complete |
| `OutputStream.write(...)` | The send buffer experiences backpressure, the peer reads slowly, or I/O resources are not ready | May wait or throw an exception; the call returning does not prove the peer has processed the data |
| `Socket.connect(...)` | The connection establishment process has not completed yet | May wait; `connect(endpoint, timeout)` sets a dedicated timeout for connecting |

The term *blocking* refers to **the observable contract from the call site**. How the JVM and operating system execute it underneath may vary across versions, but to a developer using a platform thread, code calling `read()` typically has to wait for a result before continuing.

Example:

```java
InputStream input = socket.getInputStream();
int firstByte = input.read();   // May wait a long time if the peer has not sent anything yet
if (firstByte == -1) {
    // Peer has closed its send side; EOF has been reached.
} else {
    // Can process the first byte.
}
```

`read()` does **not** mean it always waits: if data is already in the receive buffer, it can return immediately. Conversely, an established TCP connection **does not mean** the application on the other side will send data right away.

### 1.1. A TCP Socket Is a Byte Stream, Not a Message Queue

TCP guarantees delivery of an **ordered stream of bytes** according to the TCP contract; TCP does not preserve the message boundaries of application `write()` calls.

Suppose a client performs two sends of 5 bytes each. The server might read 10 bytes in one pass, or split them into passes of 3, 4, and 3 bytes depending on arrival timing and buffer length. Therefore:

- Do not assume **one `write()` on the client corresponds to one `read()` on the server**.
- **Framing** is required: for example, a length prefix, a delimiter character, or a codec that defines frame boundaries.
- If using `BufferedReader.readLine()`, the protocol must define newline as the message terminator, and line length must be bounded to avoid unbounded memory usage.
- If using `DataInputStream.readFully()`, the requested byte count must be validated before allocating a buffer.

Netty also uses TCP streams; even with asynchronous `ChannelHandler`s, the framing problem still exists and is solved by a decoder.

## 2. The Thread-per-Connection Model

A traditional blocking server has an **acceptor** thread looping on `accept()`. Each time a new connection arrives, the server creates a **platform thread** to read, process, and write on that socket:

```mermaid
flowchart TD
    A["Acceptor thread"] --> B["ServerSocket.accept()"]
    B --> C{"New connection?"}
    C -->|Yes| D["Create dedicated thread for socket"]
    D --> E["Client A: thread A<br/>read → process → write"]
    D --> F["Client B: thread B<br/>read → process → write"]
    D --> G["Client C: thread C<br/>read → process → write"]
    D --> H["Client N: thread N<br/>read → process → write"]
    D --> B
```

The diagram above illustrates **architectural relationships**, not that each `accept()` spawns multiple threads at once. Each loop iteration receives one connection and may spawn one handler thread, while the acceptor returns to wait for the next connection.

Suppose three clients have connected:

| Time | Thread A | Thread B | Thread C |
| --- | --- | --- | --- |
| T0 | Waiting on `read()` | Waiting on `read()` | Just received a request |
| T1 | Still waiting for data | Just received data and processing | Sending response |
| T2 | Receives data and processes | Sending response | Waiting for next request |

Each connection has a sequence of operations that looks as if it executes **sequentially** inside its handler. Connections can still make progress concurrently because the OS/JVM schedules across multiple threads.

Key point: a connection that stays open for 30 seconds while only transferring data for a few milliseconds can still **hold a platform thread for the entire 30 seconds** if the server is organized in this model. While waiting on `read()`, that thread is not immediately reused to serve another connection.

### 2.1. Distinguishing “Thread per Connection” and “Thread per Request”

- **Thread per connection:** one thread is tied to the socket's lifecycle. If HTTP keep-alive or the application protocol allows multiple requests on the same socket, that thread can handle multiple sequential requests.
- **Thread per request:** the system allocates processing resources per request; one connection may participate in multiple requests over time. This arrangement is not equivalent to thread per connection.
- **Thread pool + blocking socket:** the number of worker threads is bounded and receives processing tasks. When a worker is waiting on blocking I/O, it still occupies that worker; if too many connections are waiting, the pool/queue must have a bounding and rejection policy.

The concepts above describe **how work is assigned to threads**, and do not by themselves dictate whether TCP uses blocking or non-blocking I/O.

## 3. Java Example: TCP Echo Server with One Platform Thread per Connection

The following example uses standard Java APIs without Netty. The application protocol uses **length-prefix framing**:

```text
+------------------------+----------------------+
| 4-byte length (big-endian) | N-byte payload   |
+------------------------+----------------------+
                 0 <= N <= 64 KiB
```

The server reads one frame, sends back **the exact same payload**, and continues waiting for the next frame on the same socket. To avoid creating an unbounded number of threads, the example allows at most **128 connections being served concurrently** and sets a **15-second read timeout**. This is still the *one platform thread per accepted, served connection* model, simply with added resource-protection bounds.

The example is compatible with Java 8+:

```java
import java.io.BufferedInputStream;
import java.io.BufferedOutputStream;
import java.io.DataInputStream;
import java.io.DataOutputStream;
import java.io.EOFException;
import java.io.IOException;
import java.net.InetAddress;
import java.net.ServerSocket;
import java.net.Socket;
import java.net.SocketTimeoutException;
import java.util.concurrent.Semaphore;

public final class BlockingEchoServer {
    private static final int PORT = 9000;
    private static final int MAX_FRAME_BYTES = 64 * 1024;
    private static final int MAX_CLIENTS = 128;
    private static final Semaphore SLOTS = new Semaphore(MAX_CLIENTS);

    public static void main(String[] args) throws IOException {
        // Bind only on loopback for local machine testing.
        try (ServerSocket server = new ServerSocket(
                PORT, 50, InetAddress.getByName("127.0.0.1"))) {
            System.out.println("Listening at 127.0.0.1:" + PORT);

            while (true) {
                Socket client = server.accept(); // Acceptor may wait.
                if (!SLOTS.tryAcquire()) {
                    client.close();              // Out of slots: reject.
                    continue;
                }

                try {
                    Thread worker = new Thread(() -> {
                        try {
                            handle(client);
                        } finally {
                            SLOTS.release();
                        }
                    }, "blocking-client-" + client.getPort());
                    worker.start();             // One platform thread/client.
                } catch (RuntimeException | Error startFailure) {
                    // Do not leak socket/slot if thread creation fails.
                    SLOTS.release();
                    try {
                        client.close();
                    } catch (IOException closeFailure) {
                        startFailure.addSuppressed(closeFailure);
                    }
                    throw startFailure;
                }
            }
        }
    }

    private static void handle(Socket client) {
        try (Socket socket = client;
             DataInputStream in = new DataInputStream(
                 new BufferedInputStream(socket.getInputStream()));
             DataOutputStream out = new DataOutputStream(
                 new BufferedOutputStream(socket.getOutputStream()))) {

            socket.setSoTimeout(15_000); // Only bounds each read operation.

            while (true) {
                // Only EOF at the START of a frame is a normal connection close.
                int firstByte = in.read();
                if (firstByte == -1) {
                    return;
                }

                // Remaining header bytes: missing bytes => frame error.
                int length = (firstByte << 24)
                    | (in.readUnsignedByte() << 16)
                    | (in.readUnsignedByte() << 8)
                    | in.readUnsignedByte();

                if (length < 0 || length > MAX_FRAME_BYTES) {
                    throw new IOException("Frame length invalid: " + length);
                }

                byte[] payload = new byte[length];
                in.readFully(payload);    // Wait for N bytes or throw error.

                out.writeInt(length);     // 4-byte header, big-endian.
                out.write(payload);
                out.flush();             // Push data out to the OutputStream layer.
            }
        } catch (SocketTimeoutException timeout) {
            System.err.println("Client idle/read timeout: " + timeout);
        } catch (EOFException incompleteFrame) {
            System.err.println("Client sent truncated frame: "
                + incompleteFrame);
        } catch (IOException ioError) {
            System.err.println("Client I/O error: " + ioError);
        }
    }
}
```

**Reading the code along the execution flow:**

1. `server.accept()` waits for a connection and returns a `Socket` for the new client. The acceptor thread continues looping to serve subsequent clients.
2. `Semaphore.tryAcquire()` allows at most 128 concurrent handler sessions. When slots are exhausted, the server closes the newly accepted connection.
3. Each `Thread` is created with a single `Socket` and calls `handle(client)`. If the client does not send a frame, that thread waits at `in.read()`.
4. The start of a frame consists of four network big-endian length bytes. `readUnsignedByte()` and `readFully()` wait for enough data or throw an exception if the frame is truncated.
5. The server allocates `byte[]` only after confirming `0 <= length <= 65536`. This is a **per-frame limit**, not yet a limit on the total data a connection sends over a long period.
6. `DataOutputStream.writeInt` and `write` send the frame back; `flush` pushes the application buffer down to the I/O layer. `flush` does not guarantee that the client has received or processed the data.
7. `try-with-resources` closes the streams/socket on completion or error. `finally` returns the slot to the semaphore even if the handler fails.

**Example scope:** The server uses one thread per connection being served, with concurrency limits and timeouts, to illustrate blocking behavior. A production server also needs controlled shutdown, logs/metrics with connection identifiers, total session lifetime limits, send/receive rate control, protection against clients sending too many frames, resource quotas, and TLS if traversing an untrusted network.

### 3.1. Java Client Sending One Frame

Run the server first, then run the separate client program:

```java
import java.io.DataInputStream;
import java.io.DataOutputStream;
import java.net.Socket;
import java.nio.charset.StandardCharsets;

public final class BlockingEchoClient {
    public static void main(String[] args) throws Exception {
        try (Socket socket = new Socket("127.0.0.1", 9000);
             DataInputStream in =
                 new DataInputStream(socket.getInputStream());
             DataOutputStream out =
                 new DataOutputStream(socket.getOutputStream())) {

            socket.setSoTimeout(5_000);
            byte[] message = "Xin chào Java TCP".getBytes(
                StandardCharsets.UTF_8);

            out.writeInt(message.length);
            out.write(message);
            out.flush();

            int responseLength = in.readInt();
            if (responseLength < 0 || responseLength > 64 * 1024) {
                throw new IllegalStateException("Invalid response size");
            }

            byte[] response = new byte[responseLength];
            in.readFully(response);
            System.out.println(new String(
                response, StandardCharsets.UTF_8));
        }
    }
}
```

Expected output:

```text
Xin chào Java TCP
```

Note: this example uses a **custom TCP frame**, not HTTP. Do not use `curl http://...` to test port `9000`, because `curl` sends an HTTP request whereas the server expects four length bytes.

### 3.2. Blocking I/O Points Appearing in the Example

| Location | What is it waiting for? | Which thread is held? |
| --- | --- | --- |
| `server.accept()` | A new connection | Acceptor thread |
| `in.read()` | First byte of the frame | Client handler thread |
| `in.readUnsignedByte()` | Subsequent header bytes | Client handler thread |
| `in.readFully(payload)` | All declared payload bytes | Client handler thread |
| `out.write(...)` or `flush()` | Send path accepting data, may be slow if peer reads slowly | Client handler thread |

`socket.setSoTimeout(15_000)` sets a **read timeout**, not a timeout for all operations or a total deadline for the connection's lifetime. A client that keeps sending tiny chunks of bytes before the read timeout expires can prolong the session; therefore, production applications typically add an idle policy, per-request deadlines, and other limits.

A malicious client can send a valid header very slowly, or many continuous frames to consume resources. Bounding frame size and connection count is necessary but **not sufficient** to defend against all forms of resource exhaustion.

## 4. Why Is This Model Easy to Understand and Useful?

Each handler is written like a sequential program:

```text
accept connection
       |
       v
create platform thread ─────>  read frame
                                   |
                                   v
                                process
                                   |
                                   v
                             write response
                                   |
                                   v
                             read next frame
                                   |
                                   v
                               close socket
```

**Advantages:**

- Code closely matches the business flow: read, then process, then write; easy to follow stack traces and set breakpoints.
- Each connection has its own state in the handler's stack/variables; little need to organize a state machine for simple I/O operations.
- Can use existing blocking APIs and process streams in order.
- Good for small services, moderate connection counts, learning programs, internal tools, or systems already relying on blocking libraries.

**Fundamental limitation:** When a platform thread waits for I/O, the thread still exists and occupies JVM/OS resources, even though the CPU is not processing a request. As connection count rises, the number of threads grows accordingly and operational cost becomes hard to control.

## 5. Limits as Connection Count Grows

### 5.1. Thread Count Cannot Be Treated as Free

A platform thread needs an execution context and stack region, and incurs creation/destruction and scheduling costs. A large number of threads brings memory pressure, CPU scheduling overhead, resource reclamation load, and operational observability burden. Stack size and thread limits depend on the JVM, OS, and configuration, so **there is no single “how many connections is too many” threshold valid for every system**.

For example, consider a server holding 8,000 long-lived TCP connections, most of them waiting for data:

- The classic model may need around **8,000 handler platform threads** alongside the acceptor and other threads.
- Even when CPU usage is low, the system still has to retain resources for all threads, sockets, network buffers, and connection state.
- If the pool is capped at 200 threads, at most around 200 handlers can wait/read concurrently under a simple blocking design; other connections must queue, be rejected, or use another architecture.

An **estimation** example using Little's Law:

```math
L \approx \lambda \times W
```

Where `L` is the average number of active connections, `λ` is the average new connection arrival rate per second, and `W` is the average lifetime of each connection (seconds), assuming the system is in a relatively steady state.

If there are on average **200 new connections/second** and each connection lasts **30 seconds**, the average number of concurrent connections is approximately:

```text
L ≈ 200 × 30 = 6,000 connections
```

A one-platform-thread-per-connection model may have to maintain nearly 6,000 handler threads, even though each connection only processes data during a small fraction of those 30 seconds. This is a key motivation for multiplexing via non-blocking I/O.

### 5.2. Context Switching and Thread Scheduling

When the number of runnable threads exceeds CPU capacity, the operating system must switch execution turns among them. **Context switching** has state save/restore overhead and can reduce cache effectiveness. However, not every thread waiting on I/O continuously consumes CPU; many blocked threads can sleep most of the time. Measure in practice rather than asserting that a blocked thread always causes high CPU load.

CPU-bound handlers are a different case: if each message requires heavy computation, adding excessive threads can increase CPU contention instead of raising throughput. Switching to Reactor also **does not make heavy CPU tasks free**; concurrency must be bounded or tasks offloaded from the EventLoop.

### 5.3. Thread Pools Only Solve Part of the Problem

Replacing `new Thread(...)` with `ExecutorService` can bound the number of running workers, reuse threads, and control task count. Yet if each task holds a connection and waits long on `read()`, workers still remain occupied. Long queues also increase latency, while accepted sockets that have not yet been processed still consume file descriptors and buffers.

An appropriate strategy requires explicit decisions on:

1. **Limiting accepted connections** to serve (e.g., semaphore, connection quota).
2. **Timeouts** and deadlines for sessions/requests.
3. **Buffer, frame size**, and per-client traffic limits.
4. **Rejection/retry policies** when capacity is exceeded, avoiding unbounded queues.
5. **Measuring under real load** before increasing worker count or changing architecture.

### 5.4. Slowness on One Connection vs. Server-Wide Slowness

In thread-per-connection, a client sending slowly usually makes **that client's own thread** wait, without necessarily blocking other clients directly. However, many slow clients together can exhaust threads, slots, or memory and affect the entire server. This is why it is important to distinguish slowness **within a single connection** from **resource exhaustion across many connections**.

## 6. From Blocking I/O to NIO and Reactor/Netty

Java NIO allows socket channels to run in non-blocking mode and uses `Selector` to monitor **ready** events across many channels. Instead of keeping a dedicated waiting platform thread per socket, a small number of threads can inspect many connections and process only when an I/O event is ready.

```mermaid
flowchart LR
    subgraph BLOCK["Blocking I/O — thread per connection"]
      A1["Socket A"] --> T1["Thread A<br/>read() waiting for data"]
      A2["Socket B"] --> T2["Thread B<br/>read() waiting for data"]
      A3["Socket C"] --> T3["Thread C<br/>read() waiting for data"]
    end
    subgraph REACTOR["NIO / Reactor — EventLoop"]
      N1["Channel A"] --> SEL["Selector / EventLoop"]
      N2["Channel B"] --> SEL
      N3["Channel C"] --> SEL
      SEL --> H["Dispatch handler when I/O ready"]
    end
```

Comparison table:

| Aspect | Blocking I/O + platform thread/connection | NIO + Reactor/Netty |
| --- | --- | --- |
| How data is awaited | `read()` calls can wait on each handler thread | Selector/EventLoop monitors many Channels and dispatches events |
| I/O threads as connections grow | Typically scales nearly with connection count | Typically uses a bounded number of EventLoop threads for many connections |
| Code organization style | Sequential control flow per connection | Handlers, callbacks, Future/Promise, and state across events |
| Handling idle clients | One handler thread typically remains waiting | Channel stays open without requiring its own EventLoop thread |
| Application-side cost | Easy to write linear handlers, resource-heavy with many platform threads | Must manage lifecycle, buffer ownership, framing, flow control, and callbacks |
| Risk of blocking operations | Slows the connection's thread, and can exhaust shared resources | Blocking directly on an EventLoop can slow **many Channels** sharing that EventLoop |

**Netty is built on the Reactor/EventLoop model** to handle asynchronous I/O across many Channels. `ChannelPipeline` receives events, `ChannelHandler` decodes/processes data, `ByteBuf` represents byte memory regions, and `ChannelFuture` notifies the result of asynchronous operations such as `writeAndFlush()`.

Do not interpret `Channel.writeAndFlush(...)` as a guarantee that data has reached the peer the moment the method returns: the write operation may be scheduled/buffered and complete later; completion/failure must be observed via the future.

The most important rule when moving from blocking code to Netty: **do not place `Socket.read()`, `Thread.sleep()`, blocking JDBC operations, or long-running CPU work directly inside `channelRead()` on the EventLoop**. They can block the progress of other Channels sharing the same EventLoop. If you must use a blocking library, design a clear boundary to offload work to an appropriate executor with explicit resource limits.

### 6.1. Reactor Processes “Ready Events,” It Does Not Create Message Boundaries

When a selector reports that a channel is readable, a non-blocking read operation may receive part of a frame, multiple frames, or return a result depending on socket state. The application/codec must still maintain state for incomplete data.

A Netty TCP server using a length-prefix codec can arrange its pipeline like this:

```text
TCP byte stream
    ↓
LengthFieldBasedFrameDecoder (reads a complete frame)
    ↓
BusinessInboundHandler (processes one message)
    ↓
LengthFieldPrepender / encoder (frames the response)
    ↓
Channel.writeAndFlush(...)
```

This is a structural illustration; decoder/encoder parameters must agree concretely on header length, byte order, offset, and whether the length field includes the header itself. The earlier blocking code performed these steps manually so learners can see why Netty provides built-in codecs.

## 7. Do Virtual Threads Make This Model Obsolete?

Starting with Java 21, **virtual threads** allow writing sequential blocking code with a large number of logical threads without pinning a virtual thread to a fixed platform thread for the entire duration of I/O waits that support this mechanism.

For example, replacing platform thread creation with:

```java
// Java 21+: illustration of replacement in the accept loop.
Thread.startVirtualThread(() -> handle(client));
```

Virtual threads and Netty solve concurrency problems via **different mechanisms**:

- **Virtual threads:** preserve the sequential function-call style; the runtime can yield the platform thread when a virtual thread waits on a compatible blocking operation.
- **Netty/EventLoop:** programs non-blocking I/O operations via events, handlers, Futures, and pipelines.
- **Same ultimate limits:** connections still consume file descriptors, kernel/socket buffers, memory for data, CPU capacity, and downstream resources. Virtual threads do not eliminate the need for timeouts, framing, quotas, backpressure, or memory protection.

Do not assume that every blocking call yields its carrier thread as expected, or that virtual threads are always faster than Netty. Results depend on the JDK version, libraries, synchronization usage, connection count, and workload. The choice should be based on library compatibility, operational complexity, and real load measurements.

## 8. Common Mistakes When Writing a Blocking TCP Server

| Mistake | Consequence | Remedy |
| --- | --- | --- |
| Spawning unbounded `new Thread` on every `accept()` | Exhausts threads, memory, or OS limits | Limit active sessions/workers, enforce quotas, and reject under control |
| No timeouts/lifecycle limits | A silent client holds a connection and thread too long | `setSoTimeout` for reads, total deadlines, and idle policy |
| Treating one `read()` as one message | Data loss, broken frame parsing, protocol errors | Use length-prefix/delimiter and a stateful decoder |
| Trusting the length sent by the client without validation | Huge memory allocations or hung reads | Bound frame size and total bytes per session |
| Not closing sockets/streams on error | Leaks file descriptors, connections, threads | `try-with-resources` and release in `finally` |
| Assuming `flush()` means the peer finished processing | False business success recording | Design an application ACK if processing confirmation is needed |
| Treating `SO_TIMEOUT` as a deadline for the entire connection | Can be held open by a client trickling bytes or writing slowly | Separate deadlines/timeouts per phase |
| Using a small thread pool for thousands of read-waiting sockets | Worker exhaustion, growing queues, and high latency | Apply admission control or move to NIO/EventLoop/virtual threads |
| Moving blocking logic as-is into a Netty handler | Blocks the EventLoop and slows down many Channels | Use non-blocking APIs or bounded offloading |

For systems targeting Netty learning goals — **TCP/UDP transport, pipeline handlers, codecs, ByteBuf, reference counting, backpressure, TLS, EmbeddedChannel, and avoiding blocking the EventLoop** — understanding these mistakes provides the foundation to appreciate Netty's benefits and write handlers correctly from the start.

## 9. Hands-on Practice Exercises

**Exercise 1 — Observe threads:** Run the echo server, open three clients, and delay sending frames from two of them. Use a debugger or thread dump (`jcmd <pid> Thread.print` on supported JDKs) to observe the acceptor thread and handler threads. Explain why a thread waiting on `read()` still holds the connection even when CPU activity is low.

**Exercise 2 — Fragmentation:** Modify the client to send the 4 length bytes across multiple separate `write()` calls, then send the payload in parts. The echo result must still be correct. Explain the role of `readUnsignedByte()` and `readFully()`.

**Exercise 3 — Resource limits:** Connect more than 128 clients simultaneously without sending data. Observe rejected/closed connections and handlers timing out on read after 15 seconds. Answer: “After limiting threads, have we limited all resources?” Include socket, buffer, and logging costs.

**Exercise 4 — Choosing an architecture:** A system has 20,000 mostly idle TCP connections, each sending a few bytes per minute. Compare three approaches: platform thread per connection, virtual thread per connection, and Netty EventLoop. State the impact on memory, code simplicity, ability to use blocking libraries, and how to measure performance.

**Exercise 5 — Moving to Netty:** Sketch a `ChannelPipeline` receiving length-prefixed frames equivalent to the Java example, indicating which handler decodes, which processes, and which encodes. Explain why an idle connection does not need its own EventLoop thread.

## 10. Knowledge Self-Check

1. When `Socket.getInputStream().read()` is waiting, what happens to the handler thread in the classic model?
2. Why does TCP not allow assuming each `write()` call corresponds to one message received on the server?
3. Which thread does `ServerSocket.accept()` run on, and does it block the handler threads of already established connections?
4. Why does increasing the thread pool size not necessarily solve 10,000 idle connections?
5. Which operation does `socket.setSoTimeout()` protect, and what limits are still missing?
6. By what mechanism does Reactor/EventLoop reduce the number of I/O threads?
7. What happens when inserting a long blocking call inside `ChannelHandler.channelRead()`?
8. Do virtual threads completely eliminate socket, frame size, and network buffer limits?

You have grasped the core concept when you can answer that **blocking is waiting behavior in an I/O call**, while **thread per connection is a thread-allocation model for sockets**. Netty shifts waiting on I/O into EventLoop event management; processing flows must still be designed to avoid blocking the EventLoop, manage byte buffers, and regulate load.

## References

- [Java SE 21 — ServerSocket](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/net/ServerSocket.html)
- [Java SE 21 — Socket](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/net/Socket.html)
- [Java SE 21 — DataInputStream](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/io/DataInputStream.html)
- [Java SE 21 — Virtual Threads](https://docs.oracle.com/en/java/javase/21/core/virtual-threads.html)
- [Netty 4.x — User Guide](https://netty.io/wiki/user-guide-for-4.x.html)
