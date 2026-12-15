# AsynchronousServerSocketChannel and Accepting Connections in Java

## 1. What Problem Does AsynchronousServerSocketChannel Solve?

A TCP server needs to **listen** for new connections, **accept** each connection, and then hand off the accepted connection to the data-processing layer. With blocking programming, a thread may pause at `ServerSocket.accept()` or `ServerSocketChannel.accept()` in blocking mode to wait for a client to arrive.

Java NIO.2 provides `java.nio.channels.AsynchronousServerSocketChannel`, an **asynchronous** server socket channel. You initiate an `accept()` operation and receive the result via a **`Future<AsynchronousSocketChannel>`** or a **`CompletionHandler<AsynchronousSocketChannel,A>`**. The calling thread does not necessarily have to block waiting on the `accept` call itself.

~~~text
Server (loopback or permitted network address)
    |
    +-- AsynchronousServerSocketChannel.open()
    |
    +-- bind(localAddress, backlog)
    |
    +-- accept() / accept(attachment, handler)
              |
              | Client establishes TCP connection
              v
        AsynchronousSocketChannel (accepted)
              |
              +-- read(ByteBuffer) / write(ByteBuffer)
              +-- handle protocol, limits, authentication
              +-- close() when the session ends

Server continues accepting the next connection.
~~~

**Key point:** `AsynchronousServerSocketChannel` is only a **listener**; after a successful accept, you receive a **separate `AsynchronousSocketChannel` for the client**. It is the client's channel that actually performs TCP data read/write operations. The listener can continue listening while accepted connections remain active.

### Learning Objectives

1. Understand the lifecycle `open → bind → accept → handle → accept again → close`.
2. Open a listener using `AsynchronousServerSocketChannel.open()` and `bind(SocketAddress)`.
3. Retrieve the actual port from `getLocalAddress()` when binding to port `0`.
4. Accept a client using `Future<AsynchronousSocketChannel>` and `get(timeout, unit)`.
5. Accept multiple clients using `CompletionHandler` and re-register `accept`.
6. Understand that **only one accept can be pending on a listener at a time**, while **multiple accepted connections can still be processed concurrently**.
7. Distinguish between `NotYetBoundException`, `AcceptPendingException`, `AlreadyBoundException`, close errors, wait timeouts, and I/O errors.
8. Know why `Future.get(timeout)` is not a dedicated TCP accept timeout.
9. Communicate with `AsynchronousSocketChannel` via `ByteBuffer`, handling partial reads/writes and TCP EOF.
10. Organize `AsynchronousChannelGroup`, completion threads, shutdown, and channel ownership.
11. Understand `backlog`, bind addresses, socket options, security, and resource limits.
12. Run real integration examples on **loopback** without hardcoding ports or exposing a listener to the Internet.

**Version:** `AsynchronousServerSocketChannel` has existed since **Java 7** and remains supported in modern Java. The complete examples compile with **Java 17+**; API knowledge/contracts have been verified against the **Oracle Java SE 26** documentation. Legacy concepts are not used as the primary implementation approach.

**Example safety scope:** All servers in the standalone runnable code bind only to `InetAddress.getLoopbackAddress()` and an OS-assigned **port 0**, and close their channels via try-with-resources. Therefore, they establish **local machine connections** and do not expose public services. Stdout outputs have been verified on JDK 17, though environments that disallow socket creation may cause integration tests to fail; that is an environment restriction, not a reason to fabricate results.

## 2. Five Objects/Concepts to Distinguish

| Component | Role | Key Methods |
| --- | --- | --- |
| `AsynchronousServerSocketChannel` | TCP listener receiving new connections | `open`, `bind`, `accept`, `getLocalAddress`, `close` |
| `AsynchronousSocketChannel` | A TCP connection to a client | `connect`, `read`, `write`, `shutdownInput`, `shutdownOutput`, `close` |
| `Future<AsynchronousSocketChannel>` | Pending result of an accept operation | `get`, `isDone`, `cancel` |
| `CompletionHandler<V,A>` | Callback when an operation completes or fails | `completed(V,A)`, `failed(Throwable,A)` |
| `AsynchronousChannelGroup` | Mechanism for sharing resources and thread pools for async channels | `withFixedThreadPool`, `shutdown`, `awaitTermination` |

Common confusion: trying to call `read` on the listener or thinking the result of `accept()` is a boolean. In reality, a server channel is **not a data connection**; `accept` returns a connected **client channel** upon success.

### 2.1. Two Styles of accept

**Future-based:**

~~~java
Future<AsynchronousSocketChannel> pending = server.accept();
AsynchronousSocketChannel client =
        pending.get(5, TimeUnit.SECONDS);
~~~

**Handler-based:**

~~~java
server.accept(null,
        new CompletionHandler<AsynchronousSocketChannel, Void>() {
    @Override
    public void completed(AsynchronousSocketChannel client, Void att) {
        // New connection arrived; manage closing the client.
    }

    @Override
    public void failed(Throwable error, Void att) {
        // Handle accept error.
    }
});
~~~

Both snippets are **in-method illustrations** assuming a bound `server` and appropriate imports. They are not standalone classes. With Future, `get()` may **block the calling thread**. With a handler, the callback is dispatched according to the channel group's mechanism; the thread calling `accept` does not have to wait to read the result.

**There is no overloaded `accept(timeout, unit)` acting as a dedicated I/O timeout** in this API. `future.get(timeout,unit)` only limits how long **the thread waits on the Future**; it does not stop accepting connections on its own.

## 3. Server Lifecycle: open First, bind Later

A newly opened server channel has the following states:

~~~text
open()  -> isOpen()==true, not yet bound
bind()  -> TCP listener bound to local address/port
accept()-> begins waiting for a client to connect
close() -> closes listener, stops accepting
~~~

Opening pattern:

~~~java
try (AsynchronousServerSocketChannel server =
             AsynchronousServerSocketChannel.open()) {
    server.bind(new InetSocketAddress(
            InetAddress.getLoopbackAddress(), 0));

    InetSocketAddress local =
            (InetSocketAddress) server.getLocalAddress();

    System.out.println(local.getPort());
}
~~~

This is an in-method snippet with `java.net.*` and `java.nio.channels.*` imported; the actual port number differs on each run. Do not hardcode stdout containing the port. In complete test code, this lesson prints booleans like `port>0` to keep output deterministic.

### 3.1. Why Port 0?

`new InetSocketAddress(loopbackAddress, 0)` asks the operating system to choose a **free TCP port** for the listener. Use `server.getLocalAddress()` to obtain the assigned port, and then have the client connect to that exact address.

This is the appropriate approach for local integration tests because it avoids conflicts with fixed ports such as 8080 or 5000. For production services, ports typically come from configuration and the deployment system.

### 3.2. Loopback and Wildcard Bind Are Not the Same

- `new InetSocketAddress(InetAddress.getLoopbackAddress(), 0)`: the listener only accepts connections on the machine's appropriate loopback interface.
- `new InetSocketAddress(0)` or `bind(null)`: may bind a wildcard address per socket semantics, causing the listener to accept connections on **more network interfaces** than intended.
- If you do not intend to expose a service publicly, **do not use wildcard binds out of habit**; control bind addresses, firewalls, and network permissions.

A real server must explicitly decide whether it only serves local processes, an internal network, or the public network. `accept` only confirms that a TCP connection has been established; it does **not** authenticate users or ensure data encryption.

### 3.3. Binding Is Required Before accept

Calling `accept()` before `bind` throws `NotYetBoundException`. This is a state error that must be fixed in server initialization, not an indication that "no client is connected yet."

Source: [AsynchronousServerSocketChannel Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/channels/AsynchronousServerSocketChannel.html).

## 4. Example 1 — Future accept and Receiving PING from Client

Create the file `FutureAcceptDemo.java`:

~~~java
import java.net.*;
import java.nio.*;
import java.nio.channels.*;
import java.nio.charset.*;
import java.util.concurrent.*;

public class FutureAcceptDemo {
    public static void main(String[] args) throws Exception {
        try (AsynchronousServerSocketChannel server =
                     AsynchronousServerSocketChannel.open().bind(
                             new InetSocketAddress(
                                     InetAddress.getLoopbackAddress(), 0));
             AsynchronousSocketChannel client =
                     AsynchronousSocketChannel.open()) {

            InetSocketAddress address =
                    (InetSocketAddress) server.getLocalAddress();

            Future<AsynchronousSocketChannel> pending =
                    server.accept();

            client.connect(address).get(5, TimeUnit.SECONDS);

            try (AsynchronousSocketChannel accepted =
                         pending.get(5, TimeUnit.SECONDS)) {
                ByteBuffer message = ByteBuffer.wrap(
                        "PING".getBytes(StandardCharsets.US_ASCII));

                while (message.hasRemaining()) {
                    int n = client.write(message)
                            .get(5, TimeUnit.SECONDS);
                    if (n <= 0) {
                        throw new AssertionError("No write progress");
                    }
                }

                ByteBuffer received = ByteBuffer.allocate(4);
                while (received.hasRemaining()) {
                    int n = accepted.read(received)
                            .get(5, TimeUnit.SECONDS);
                    if (n <= 0) {
                        throw new AssertionError("No read progress");
                    }
                }
                received.flip();

                System.out.println("ephemeralPort=" +
                        (address.getPort() > 0));
                System.out.println("serverIsLoopback=" +
                        address.getAddress().isLoopbackAddress());
                System.out.println("acceptedIsOpen=" +
                        accepted.isOpen());
                System.out.println("message=" +
                        StandardCharsets.US_ASCII.decode(received));
            }
        }
    }
}
~~~

Compile and run:

~~~bash
javac -encoding UTF-8 --release 17 FutureAcceptDemo.java
java FutureAcceptDemo
~~~

Verified stdout:

~~~text
ephemeralPort=true
serverIsLoopback=true
acceptedIsOpen=true
message=PING
~~~

### Step-by-Step Explanation

1. The listener opens and binds to **loopback, port 0**.
2. `server.getLocalAddress()` returns the OS-assigned address/port.
3. `server.accept()` initiates an accept operation and returns `Future<AsynchronousSocketChannel>`; the code does not call `get` immediately.
4. The client opens `AsynchronousSocketChannel`, initiates `connect(address)`, and waits for the connection to succeed.
5. `pending.get(...)` returns **an accepted `AsynchronousSocketChannel`**, distinct from both the listener and the client-side channel.
6. The client uses `write(ByteBuffer)` to send the four ASCII bytes `PING`; the loop does not assume a single write always transfers all bytes.
7. The server-side channel uses `read(ByteBuffer)` to receive four bytes and calls `flip()` to decode the content.
8. The read/write loops have wait timeouts and no-progress checks; the small fixture keeps output deterministic.
9. `accepted`, `client`, and `server` are all closed in the proper order via try-with-resources.

**Do not confuse:** `server.accept()` does not read the `PING` data; **`accepted.read()`** does. The listener is only responsible for accepting a new connection.

## 5. Each accept Is One New Connection, Not an Implicit Loop

Once the server accepts client A, it **does not automatically create another pending accept** for client B. To keep accepting connections, you must call `accept` **again** when no accept is currently pending.

~~~text
server.accept() -> pending #1
   |
   +-- Client A connects
   |
   v
acceptedA = Future.get()   (accept #1 completes)
   |
   +-- server.accept() -> pending #2
            |
            +-- Client B connects
            |
            v
        acceptedB = Future.get()
~~~

**A listener is allowed to have multiple accepted client channels open at the same time**, but **cannot have two accept operations pending simultaneously**. This is different from "serving only one client at a time."

### 5.1. Why Not Call server.accept() Twice Immediately?

According to the Javadoc, if an accept is still pending and a thread calls accept again, `AcceptPendingException` is thrown. The server channel object itself is safe for concurrent access by multiple threads, but the **one pending accept** limit still applies.

Once the previous accept operation has completed, you can re-arm the next accept so the listener stays ready for new clients. With multiple active clients, their processing occurs through separate `AsynchronousSocketChannel` instances.

## 6. Example 2 — CompletionHandler and Re-arming accept

The handler style is well suited for a long-running listener: upon completing an accept, **register the next accept**, then process or hand off the newly accepted client to a session handler.

Notably, the Javadoc uses the exact pattern `listener.accept(null, this)` at the start of `completed` before calling the client handling method.

Create `HandlerAcceptDemo.java`:

~~~java
import java.net.*;
import java.nio.channels.*;
import java.util.concurrent.*;
import java.util.concurrent.atomic.*;

public class HandlerAcceptDemo {
    public static void main(String[] args) throws Exception {
        try (AsynchronousServerSocketChannel server =
                     AsynchronousServerSocketChannel.open().bind(
                             new InetSocketAddress(
                                     InetAddress.getLoopbackAddress(), 0));
             AsynchronousSocketChannel one =
                     AsynchronousSocketChannel.open();
             AsynchronousSocketChannel two =
                     AsynchronousSocketChannel.open()) {

            InetSocketAddress address =
                    (InetSocketAddress) server.getLocalAddress();
            CompletableFuture<Integer> done =
                    new CompletableFuture<>();
            AtomicInteger count = new AtomicInteger();
            AtomicBoolean attachmentMatches =
                    new AtomicBoolean(true);

            CompletionHandler<AsynchronousSocketChannel, String>
                    handler = new CompletionHandler<>() {
                @Override
                public void completed(
                        AsynchronousSocketChannel accepted,
                        String att) {
                    try {
                        attachmentMatches.compareAndSet(
                                true, "connections".equals(att));
                        int n = count.incrementAndGet();

                        if (n < 2) {
                            server.accept(att, this);
                        }
                        accepted.close();

                        if (n == 2) {
                            done.complete(n);
                        }
                    } catch (Throwable ex) {
                        done.completeExceptionally(ex);
                    }
                }

                @Override
                public void failed(Throwable ex, String att) {
                    done.completeExceptionally(ex);
                }
            };

            server.accept("connections", handler);

            one.connect(address).get(5, TimeUnit.SECONDS);
            two.connect(address).get(5, TimeUnit.SECONDS);

            System.out.println("acceptedCount=" +
                    done.get(5, TimeUnit.SECONDS));
            System.out.println("attachmentPreserved=" +
                    attachmentMatches.get());
        }
    }
}
~~~

~~~bash
javac -encoding UTF-8 --release 17 HandlerAcceptDemo.java
java HandlerAcceptDemo
~~~

Stdout:

~~~text
acceptedCount=2
attachmentPreserved=true
~~~

### Key Details to Read Carefully

- `server.accept("connections",handler)` starts waiting for the first client.
- Each `completed(accepted,att)` invocation receives **a new channel** along with the attachment.
- `count` tracks the number of successful accepts using `AtomicInteger` for the callback thread.
- When only the first client has been accepted, the handler calls `server.accept(att,this)` to register the **next accept**.
- Once two clients have been accepted, the demo **stops re-arming** and completes `done`.
- `attachmentMatches` verifies that the `"connections"` attachment is properly passed across both turns rather than arbitrarily printing true.
- The demo closes the client channel immediately because its goal is to **test accept**, not to build a long-lived communication application.
- If the callback fails, `failed` propagates the error to `done`; `main` receives the failure instead of hanging.

**Difference in production:** When handling real clients, you should re-arm accept and then **hand off the accepted channel to another handler**, rather than keeping the accept callback occupied with heavy work. Be sure to clearly define **who owns and closes** the client channel if re-arming, client handling, or the executor fails.

### 6.1. Why Not Block Directly Inside the Callback?

Completion handlers execute via the thread pool associated with the async channel group. If the accept callback reads data for several minutes, executes a slow database query, or waits on a contended lock, it can tie up a group worker and degrade the dispatching of other completions. Therefore:

1. Check the policy for whether the server is still running.
2. Register the next accept when appropriate.
3. Hand off the accepted client to a session handler/queue.
4. Ensure the client is closed on error or when the session ends.
5. In the `failed` branch, decide on controlled stop/retry; **do not retry infinitely without backoff** if the server is already closed or the group has shut down.

## 7. Example 3 — NotYetBoundException and AcceptPendingException

Create the file `AcceptErrorsDemo.java`:

~~~java
import java.net.*;
import java.nio.channels.*;
import java.util.concurrent.*;

public class AcceptErrorsDemo {
    public static void main(String[] args) throws Exception {
        try (AsynchronousServerSocketChannel server =
                     AsynchronousServerSocketChannel.open();
             AsynchronousSocketChannel client =
                     AsynchronousSocketChannel.open()) {

            boolean unbound = false;
            try {
                server.accept();
            } catch (NotYetBoundException e) {
                unbound = true;
            }

            server.bind(new InetSocketAddress(
                    InetAddress.getLoopbackAddress(), 0));
            Future<AsynchronousSocketChannel> first =
                    server.accept();

            boolean pendingRejected = false;
            try {
                server.accept();
            } catch (AcceptPendingException e) {
                pendingRejected = true;
            }

            client.connect(server.getLocalAddress())
                    .get(5, TimeUnit.SECONDS);

            try (AsynchronousSocketChannel accepted =
                         first.get(5, TimeUnit.SECONDS)) {
                System.out.println("unboundRejected=" + unbound);
                System.out.println("secondPendingRejected=" +
                        pendingRejected);
                System.out.println("acceptedAfterConnect=" +
                        accepted.isOpen());
            }
        }
    }
}
~~~

~~~bash
javac -encoding UTF-8 --release 17 AcceptErrorsDemo.java
java AcceptErrorsDemo
~~~

Stdout:

~~~text
unboundRejected=true
secondPendingRejected=true
acceptedAfterConnect=true
~~~

**Explanation:**

- `accept()` when the listener is not yet bound: `NotYetBoundException`.
- After binding, `first=server.accept()` creates a pending accept.
- With no client connecting between the two calls, the second `server.accept()` is rejected with `AcceptPendingException`.
- The client then connects; the Future from the first call returns the accepted channel normally.
- These exceptions are **API usage state errors**, not signals that "TCP ports are exhausted" or "the listener can only serve one client."

If another thread manages the accept loop, avoid having multiple threads call `accept` without coordination. Designing **a single owner accept loop** is usually much less error-prone.

## 8. Example 4 — Two Clients Accepted Sequentially, Independent Channels

Create `SequentialAcceptDemo.java`:

~~~java
import java.net.*;
import java.nio.channels.*;
import java.util.concurrent.*;

public class SequentialAcceptDemo {
    public static void main(String[] args) throws Exception {
        try (AsynchronousServerSocketChannel server =
                     AsynchronousServerSocketChannel.open().bind(
                             new InetSocketAddress(
                                     InetAddress.getLoopbackAddress(), 0));
             AsynchronousSocketChannel firstClient =
                     AsynchronousSocketChannel.open();
             AsynchronousSocketChannel secondClient =
                     AsynchronousSocketChannel.open()) {

            SocketAddress address = server.getLocalAddress();

            Future<AsynchronousSocketChannel> first =
                    server.accept();
            firstClient.connect(address)
                    .get(5, TimeUnit.SECONDS);

            try (AsynchronousSocketChannel firstAccepted =
                         first.get(5, TimeUnit.SECONDS)) {

                Future<AsynchronousSocketChannel> second =
                        server.accept();
                secondClient.connect(address)
                        .get(5, TimeUnit.SECONDS);

                try (AsynchronousSocketChannel secondAccepted =
                             second.get(5, TimeUnit.SECONDS)) {
                    System.out.println("firstOpen=" +
                            firstAccepted.isOpen());
                    System.out.println("secondOpen=" +
                            secondAccepted.isOpen());
                    System.out.println("separateChannels=" +
                            (firstAccepted != secondAccepted));
                }
            }
        }
    }
}
~~~

~~~bash
javac -encoding UTF-8 --release 17 SequentialAcceptDemo.java
java SequentialAcceptDemo
~~~

Stdout:

~~~text
firstOpen=true
secondOpen=true
separateChannels=true
~~~

**Important point:** When accepting client B, the server **does not have to close client A's accepted channel**. Two accepted connections can remain open and be processed independently. The single pending accept limit applies to the **listener**, not to the number of open client channels after accept.

In the example, both are opened and later closed automatically via try-with-resources. In production, each session typically has its own timeout, quota, backpressure, and cleanup.

## 9. Future.get(timeout) Is Not an accept Timeout

A common misconception:

~~~java
Future<AsynchronousSocketChannel> future =
        server.accept();

AsynchronousSocketChannel client =
        future.get(100, TimeUnit.MILLISECONDS);
~~~

If no client connects within 100 ms, `get(...)` may throw `TimeoutException`. **The Future is not automatically cancelled** just because the waiting thread timed out. The accept operation **may still be pending** and complete when a client arrives later.

If the code catches `TimeoutException` and immediately calls `server.accept()` again without checking the pending Future, you can hit **`AcceptPendingException`**.

### 9.1. Example 5 — Wait Times Out, Yet accept Succeeds Later

Create `AcceptFutureTimeoutDemo.java`:

~~~java
import java.net.*;
import java.nio.channels.*;
import java.util.concurrent.*;

public class AcceptFutureTimeoutDemo {
    public static void main(String[] args) throws Exception {
        try (AsynchronousServerSocketChannel server =
                     AsynchronousServerSocketChannel.open().bind(
                             new InetSocketAddress(
                                     InetAddress.getLoopbackAddress(), 0));
             AsynchronousSocketChannel client =
                     AsynchronousSocketChannel.open()) {

            Future<AsynchronousSocketChannel> pending =
                    server.accept();

            boolean timedOut = false;
            try {
                pending.get(100, TimeUnit.MILLISECONDS);
            } catch (TimeoutException e) {
                timedOut = true;
            }

            System.out.println("waitTimedOut=" + timedOut);
            System.out.println("futureStillPending=" +
                    !pending.isDone());

            client.connect(server.getLocalAddress())
                    .get(5, TimeUnit.SECONDS);

            try (AsynchronousSocketChannel accepted =
                         pending.get(5, TimeUnit.SECONDS)) {
                System.out.println("acceptLaterSucceeded=" +
                        accepted.isOpen());
            }
        }
    }
}
~~~

~~~bash
javac -encoding UTF-8 --release 17 AcceptFutureTimeoutDemo.java
java AcceptFutureTimeoutDemo
~~~

Stdout:

~~~text
waitTimedOut=true
futureStillPending=true
acceptLaterSucceeded=true
~~~

At the time of printing, no client had initiated a connection yet. After the **wait timeout** occurs, the program reuses **the original Future** to receive the new client. It does not submit a second accept while the first is still pending.

**Production note:** If you need a deadline for waiting on a client, define a policy for cancelling/closing the listener or controlling the accept loop; do not assume `Future.get(timeout)` is a TCP connection timeout or that accepting has stopped. A wait timeout and an I/O error are two different situations.

## 10. Server.close() During an Active accept

The listener may be closed while an accept operation is still incomplete: for example, during application shutdown or service cancellation. In that case, the accept Future may fail with `AsynchronousCloseException` as its cause according to the asynchronous channel contract.

### 10.1. Example 6 — Closing the Listener Fails the Pending accept Future

Create `ClosePendingAcceptDemo.java`:

~~~java
import java.net.*;
import java.nio.channels.*;
import java.util.concurrent.*;

public class ClosePendingAcceptDemo {
    public static void main(String[] args) throws Exception {
        AsynchronousServerSocketChannel server =
                AsynchronousServerSocketChannel.open();

        try {
            server.bind(new InetSocketAddress(
                    InetAddress.getLoopbackAddress(), 0));

            Future<AsynchronousSocketChannel> pending =
                    server.accept();

            server.close();

            boolean closedFailure = false;
            try {
                AsynchronousSocketChannel unexpected =
                        pending.get(5, TimeUnit.SECONDS);
                unexpected.close();
            } catch (ExecutionException e) {
                closedFailure =
                        (e.getCause()
                                instanceof AsynchronousCloseException);
            }

            System.out.println("pendingAcceptClosed=" +
                    closedFailure);
            System.out.println("serverOpen=" +
                    server.isOpen());
        } finally {
            server.close();
        }
    }
}
~~~

~~~bash
javac -encoding UTF-8 --release 17 ClosePendingAcceptDemo.java
java ClosePendingAcceptDemo
~~~

Stdout on the test environment:

~~~text
pendingAcceptClosed=true
serverOpen=false
~~~

**Explanation:** No client connected before closing; the accept remained pending and was terminated by closing the listener. `pending.get()` reports the error via `ExecutionException` with an `AsynchronousCloseException` cause.

**Avoid:** Calling `close` and continuing to call `accept` expecting the listener to stay active. Shutdown should prevent new accepts, terminate clients according to policy, and close resources.

**Important:** Closing the listener **does not automatically close all existing accepted client channels**. Those channels are separate resources and may need to be stopped/closed in a session manager.

## 11. Accepting Connections Is Different from Reading/Writing on a Socket

Once the server successfully accepts a connection, you have an `AsynchronousSocketChannel`. It operates on a **TCP byte stream**, not discrete packets with preserved message boundaries. A single `client.write("HELLO")` **does not guarantee** the server will receive all five bytes in a single `read`.

### 11.1. Partial Read/Write and ByteBuffer

- `AsynchronousSocketChannel.read(ByteBuffer)` returns `Future<Integer>`; the actual number of bytes read may be smaller than `remaining()`.
- `write(ByteBuffer)` may also transfer fewer bytes than the payload size.
- After a successful read, call `ByteBuffer.flip()` to switch the buffer to reading mode.
- When a read is pending on **the same socket**, do not initiate another read: doing so may throw `ReadPendingException`.
- Similarly, another pending write can lead to `WritePendingException`.
- **One read and one write may be outstanding at the same time** on a single `AsynchronousSocketChannel` per the contract; they are two different data directions.
- A buffer used in a pending I/O operation is not safe for concurrent modification/reading; do not reuse it before completion.
- When the peer cleanly closes its sending direction and no bytes remain, `read` can return `-1`, indicating EOF.

### 11.2. TCP Does Not Preserve Message Boundaries

The bytes `HELLO` may be split across multiple reads, or multiple writes may be coalesced into a single read. When building a protocol requiring multiple messages, **framing** is needed, such as:

- A header with payload length (length prefix).
- A delimiter (newline) with defined escaping/encoding rules.
- A properly implemented formatted protocol like HTTP, or a battle-tested protocol library.

Do not treat each read callback as "one complete message."

## 12. Example 7 — Mini Echo: Client Sends HELLO, Server Replies ACK:HELLO

Create `AsyncEchoDemo.java`:

~~~java
import java.net.*;
import java.nio.*;
import java.nio.channels.*;
import java.nio.charset.*;
import java.util.concurrent.*;

public class AsyncEchoDemo {
    static void sendFully(
            AsynchronousSocketChannel ch,
            ByteBuffer src) throws Exception {
        while (src.hasRemaining()) {
            int n = ch.write(src).get(5, TimeUnit.SECONDS);
            if (n <= 0) {
                throw new IllegalStateException(
                        "No write progress");
            }
        }
    }

    static void readFully(
            AsynchronousSocketChannel ch,
            ByteBuffer dst) throws Exception {
        while (dst.hasRemaining()) {
            int n = ch.read(dst).get(5, TimeUnit.SECONDS);
            if (n <= 0) {
                throw new IllegalStateException(
                        "Stream closed or no progress");
            }
        }
    }

    public static void main(String[] args) throws Exception {
        try (AsynchronousServerSocketChannel server =
                     AsynchronousServerSocketChannel.open().bind(
                             new InetSocketAddress(
                                     InetAddress.getLoopbackAddress(), 0));
             AsynchronousSocketChannel client =
                     AsynchronousSocketChannel.open()) {

            Future<AsynchronousSocketChannel> f =
                    server.accept();
            client.connect(server.getLocalAddress())
                    .get(5, TimeUnit.SECONDS);

            try (AsynchronousSocketChannel accepted =
                         f.get(5, TimeUnit.SECONDS)) {

                sendFully(client, ByteBuffer.wrap(
                        "HELLO".getBytes(StandardCharsets.US_ASCII)));

                ByteBuffer buf = ByteBuffer.allocate(5);
                readFully(accepted, buf);
                buf.flip();
                String incoming =
                        StandardCharsets.US_ASCII.decode(buf).toString();

                sendFully(accepted, ByteBuffer.wrap(
                        ("ACK:" + incoming).getBytes(
                                StandardCharsets.US_ASCII)));

                ByteBuffer reply = ByteBuffer.allocate(9);
                readFully(client, reply);
                reply.flip();

                System.out.println("serverReceived=" + incoming);
                System.out.println("clientReceived=" +
                        StandardCharsets.US_ASCII.decode(reply));
            }
        }
    }
}
~~~

~~~bash
javac -encoding UTF-8 --release 17 AsyncEchoDemo.java
java AsyncEchoDemo
~~~

Stdout:

~~~text
serverReceived=HELLO
clientReceived=ACK:HELLO
~~~

### Why Are There Loops?

Reading/writing a TCP stream may transfer only **part** of a `ByteBuffer`. Here `sendFully/readFully` loop until the exact fixture size is completed and stop on EOF/no-progress. In a real protocol, you need **framing**, frame length limits, timeouts, cancellation, quotas, and proper EOF handling rather than assuming fixed sizes of 5/9.

The example uses `Future.get` to verify I/O and avoid output racing when printing; thus this is **not an end-to-end non-blocking event-driven production server**. The I/O operations are still initiated using asynchronous channels, while the waiting strategy is chosen for testing.

**Security:** The TCP socket in this example **does not use TLS** and only runs on loopback. If exposing a server to an untrusted network, encryption/authentication, request limits, and origin controls are required—simply changing the bind address is not enough.

## 13. AsynchronousChannelGroup: Thread Pool and Lifecycle

Async channels are bound to an `AsynchronousChannelGroup`. If `open()` is called without passing a group, the channel uses the **default group**. A group owns a thread pool to process completion events/callbacks and provider resources.

Commonly used APIs:

~~~java
AsynchronousChannelGroup group =
        AsynchronousChannelGroup.withFixedThreadPool(
                2,
                runnable -> new Thread(runnable, "aio-worker"));

AsynchronousServerSocketChannel server =
        AsynchronousServerSocketChannel.open(group);

AsynchronousSocketChannel client =
        AsynchronousSocketChannel.open(group);
~~~

This is an illustrative snippet. Creating a thread factory does not automatically enforce a shutdown policy; close the channels and then call `group.shutdown()`/`awaitTermination()` at the right time. Not all clients of a server must belong to the same group if created by other programs; however, an **accepted client channel** from a listener belongs to **the same group as the server** per the Javadoc.

### 13.1. Which Thread Executes Callbacks?

The `AsynchronousChannelGroup` Javadoc specifies that I/O handlers are invoked by threads in the group's pool. For some immediately completing I/O operations, the implementation may dispatch on the initiating thread if it is already a pooled thread, though specifically for accept there is a note ensuring the handler **is not invoked directly by the initiating thread when a connection is accepted immediately**, to support concurrent handling.

Do not assume callbacks always run on the main thread or in FIFO order. Keep callbacks short, do not perform long blocking operations, do not hold deadlock-prone locks, and do not access thread-confined UI state directly.

### 13.2. When Shutting Down a Group

- `group.shutdown()` initiates an orderly shutdown; the group terminates once its bound channels are closed, active handlers complete, and resources are released.
- `group.awaitTermination(timeout,unit)` waits for the group to terminate, helping prevent thread leaks in applications/tests.
- `group.shutdownNow()` forces bound channels to close as if via `close`, which may cause pending I/O to fail.
- Do not start new channels on a shut-down group expecting them to work.
- The server listener, accepted clients, and client-side channels need clear ownership; the group does not replace session management.

Source: [AsynchronousChannelGroup Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/channels/AsynchronousChannelGroup.html).

## 14. Example 8 — Server and Client Using a Custom Group

Create `ChannelGroupDemo.java`:

~~~java
import java.net.*;
import java.nio.channels.*;
import java.util.concurrent.*;

public class ChannelGroupDemo {
    public static void main(String[] args) throws Exception {
        AsynchronousChannelGroup group =
                AsynchronousChannelGroup.withFixedThreadPool(
                        2,
                        r -> {
                            Thread t =
                                    new Thread(r, "asio-demo");
                            t.setDaemon(true);
                            return t;
                        });

        try {
            try (AsynchronousServerSocketChannel server =
                         AsynchronousServerSocketChannel.open(group)
                                 .bind(new InetSocketAddress(
                                         InetAddress.getLoopbackAddress(),
                                         0));
                 AsynchronousSocketChannel client =
                         AsynchronousSocketChannel.open(group)) {

                Future<AsynchronousSocketChannel> future =
                        server.accept();
                client.connect(server.getLocalAddress())
                        .get(5, TimeUnit.SECONDS);

                try (AsynchronousSocketChannel accepted =
                             future.get(5, TimeUnit.SECONDS)) {
                    System.out.println("acceptedWithGroup=" +
                            accepted.isOpen());
                    System.out.println("clientConnected=" +
                            (client.getRemoteAddress() != null));
                }
            }
        } finally {
            group.shutdown();
            if (!group.awaitTermination(5, TimeUnit.SECONDS)) {
                group.shutdownNow();
            }
        }

        System.out.println("groupShutdown=" +
                group.isShutdown());
        System.out.println("groupTerminated=" +
                group.isTerminated());
    }
}
~~~

~~~bash
javac -encoding UTF-8 --release 17 ChannelGroupDemo.java
java ChannelGroupDemo
~~~

Stdout:

~~~text
acceptedWithGroup=true
clientConnected=true
groupShutdown=true
groupTerminated=true
~~~

This is a small fixture that closes accepted/client/server before shutting down the group. It demonstrates how to **manage the lifetime of a custom group** rather than leaving the thread pool unmanaged. Two threads is just a test configuration, not an optimal number for every server.

## 15. Bind Backlog, Address, and Socket Options

`AsynchronousServerSocketChannel.bind(SocketAddress local,int backlog)` lets you specify a suggested maximum length for the queue of pending incoming connection indications. Understand that:

- `backlog` is **not** "the maximum number of clients the server is allowed to serve."
- The value may be adjusted by the provider/OS; when `backlog<=0`, the implementation uses a default value.
- Backlog pertains to connections **not yet accepted by the application**, not the number of already accepted sessions.
- Under heavy load, you also need policies limiting active sessions, CPU, memory, retries, client timeouts, and network protection.
- If clients connect faster than processing capacity, TCP connections may slow down or fail depending on the OS; there is no guarantee that backlog creates an unbounded queue.

### 15.1. Socket Options on the Listener

Per the Javadoc, a server channel supports at least `StandardSocketOptions.SO_RCVBUF` and `SO_REUSEADDR`; providers may support additional options.

~~~java
server.setOption(StandardSocketOptions.SO_REUSEADDR, true);
server.bind(new InetSocketAddress(loopback, 0), 16);
~~~

This is an in-method illustration. `SO_REUSEADDR` does **not** mean "arbitrary different listeners are allowed to bind the same IP:port"; semantics depend on the OS and do not replace bind conflict control.

**`TCP_NODELAY`** is an option commonly used on **`AsynchronousSocketChannel`** (data connections), not a standard option listed for server listeners. When unsure whether an option is supported, check `supportedOptions()`.

## 16. Example 9 — Dynamic Port Bind, Backlog, and AlreadyBoundException

Create `BoundOptionsDemo.java`:

~~~java
import java.net.*;
import java.nio.channels.*;
import java.net.StandardSocketOptions;

public class BoundOptionsDemo {
    public static void main(String[] args) throws Exception {
        try (AsynchronousServerSocketChannel server =
                     AsynchronousServerSocketChannel.open()) {

            boolean initiallyUnbound =
                    server.getLocalAddress() == null;

            server.setOption(
                    StandardSocketOptions.SO_REUSEADDR, true);

            server.bind(new InetSocketAddress(
                    InetAddress.getLoopbackAddress(), 0), 16);

            InetSocketAddress bound =
                    (InetSocketAddress) server.getLocalAddress();

            boolean alreadyBound = false;
            try {
                server.bind(new InetSocketAddress(
                        InetAddress.getLoopbackAddress(), 0));
            } catch (AlreadyBoundException e) {
                alreadyBound = true;
            }

            System.out.println("initiallyUnbound=" +
                    initiallyUnbound);
            System.out.println("boundPortAssigned=" +
                    (bound.getPort() > 0));
            System.out.println("boundLoopback=" +
                    bound.getAddress().isLoopbackAddress());
            System.out.println("alreadyBoundRejected=" +
                    alreadyBound);
            System.out.println("supportsReuseAddr=" +
                    server.supportedOptions().contains(
                            StandardSocketOptions.SO_REUSEADDR));
        }
    }
}
~~~

~~~bash
javac -encoding UTF-8 --release 17 BoundOptionsDemo.java
java BoundOptionsDemo
~~~

Stdout:

~~~text
initiallyUnbound=true
boundPortAssigned=true
boundLoopback=true
alreadyBoundRejected=true
supportsReuseAddr=true
~~~

**Explanation:**

1. The channel is open but not yet bound, so `getLocalAddress()==null`.
2. Configure `SO_REUSEADDR` before binding.
3. Bind loopback/port 0 with a requested backlog of 16 and retrieve the actual port.
4. The second bind attempt on the same already-bound channel throws `AlreadyBoundException`.
5. Checking supported options helps avoid applying unsupported options on other providers.

Do not test backlog by trying to flood thousands of clients into the listener, as results are OS-dependent and cause unnecessary load.

## 17. TCP EOF and shutdownOutput Are Not server.close

TCP allows closing the sending or receiving direction of a connection independently, depending on state. `AsynchronousSocketChannel.shutdownOutput()` notifies that the local side will send no more bytes; once the peer has read all preceding data, `read` on the peer can return `-1`.

This differs from closing the **listener**. `server.close()` stops accepting new connections; `client.shutdownOutput()` affects the sending direction of **one specific connection**.

### 17.1. Example 10 — Client Sends BYE Then Ends Its Output Direction

Create `ClientHalfCloseDemo.java`:

~~~java
import java.net.*;
import java.nio.*;
import java.nio.channels.*;
import java.nio.charset.*;
import java.util.concurrent.*;

public class ClientHalfCloseDemo {
    public static void main(String[] args) throws Exception {
        try (AsynchronousServerSocketChannel server =
                     AsynchronousServerSocketChannel.open().bind(
                             new InetSocketAddress(
                                     InetAddress.getLoopbackAddress(), 0));
             AsynchronousSocketChannel client =
                     AsynchronousSocketChannel.open()) {

            Future<AsynchronousSocketChannel> future =
                    server.accept();
            client.connect(server.getLocalAddress())
                    .get(5, TimeUnit.SECONDS);

            try (AsynchronousSocketChannel accepted =
                         future.get(5, TimeUnit.SECONDS)) {

                ByteBuffer req = ByteBuffer.wrap(
                        "BYE".getBytes(StandardCharsets.US_ASCII));
                while (req.hasRemaining()) {
                    client.write(req).get(5, TimeUnit.SECONDS);
                }

                client.shutdownOutput();

                ByteBuffer result = ByteBuffer.allocate(3);
                while (result.hasRemaining()) {
                    int n = accepted.read(result)
                            .get(5, TimeUnit.SECONDS);
                    if (n < 0) {
                        throw new AssertionError("EOF too early");
                    }
                    if (n == 0) {
                        throw new AssertionError("no progress");
                    }
                }

                result.flip();
                int eof = accepted.read(
                        ByteBuffer.allocate(1))
                        .get(5, TimeUnit.SECONDS);

                System.out.println("payload=" +
                        StandardCharsets.US_ASCII.decode(result));
                System.out.println("eofAfterShutdownOutput=" +
                        eof);
            }
        }
    }
}
~~~

~~~bash
javac -encoding UTF-8 --release 17 ClientHalfCloseDemo.java
java ClientHalfCloseDemo
~~~

Stdout:

~~~text
payload=BYE
eofAfterShutdownOutput=-1
~~~

The client sends three bytes, then shuts down its **output direction**; the server-side socket reads all three bytes and then observes EOF. This is TCP stream semantics, not the server listener disconnecting all clients.

**Production:** When a peer sends EOF, decide whether any response data remains to be sent, check whether half-close is allowed by the protocol, and then close the session at the appropriate time. Do not treat EOF as an application-level "BYE" message unless the protocol defines it that way.

## 18. One Pending accept Yet Multiple Concurrent Sessions: Deployment Model

A simple server might use:

~~~text
Listener (1 AsynchronousServerSocketChannel)
    |
    +-- pending accept: at most 1 for this listener
    |
    +-- accepted client #1 --> session #1 --> async read/write
    |
    +-- accepted client #2 --> session #2 --> async read/write
    |
    +-- accepted client #3 --> session #3 --> async read/write
    |
    +-- re-arm accept to receive connection #4
~~~

The single pending accept limit does not prevent multiple **accepted channels** from operating. Maintain a **session registry** (such as an appropriately synchronized `Set<AsynchronousSocketChannel>`) to stop/close active connections during shutdown.

### 18.1. Handler Skeleton in a Long-Running Server

This is **illustrative code**, not a standalone program. The `running` and `server` variables along with `handleSession`/`logError` are application-defined components.

~~~java
server.accept(null,
        new CompletionHandler<AsynchronousSocketChannel, Void>() {
    @Override
    public void completed(
            AsynchronousSocketChannel client, Void att) {
        if (running.get() && server.isOpen()) {
            try {
                server.accept(null, this);
            } catch (RuntimeException error) {
                logError(error);
            }
        }

        try {
            handleSession(client);
        } catch (Throwable error) {
            logError(error);
            try {
                client.close();
            } catch (IOException ignored) {
                // Log if needed; do not mask original error.
            }
        }
    }

    @Override
    public void failed(Throwable error, Void att) {
        if (running.get() && server.isOpen()) {
            logError(error);
            // Decide on backoff/recover/stop; do not retry infinitely.
        }
    }
});
~~~

**Ownership warning:** The snippet above illustrates the idea of re-arming and handing off the client. In real code, if re-arming fails, decide whether to continue serving the current client or close the entire listener, and who is responsible for closing `client`. If `handleSession` runs blocking operations, dispatch it to an appropriate executor/handler to avoid blocking the completion pool.

### 18.2. Accept Callback Is Not the Place for All Business Logic

Work that should be separated from the accept callback:

- Long protocol decoding, slow database queries, or CPU-intensive tasks.
- Reading unbounded data into RAM.
- Authenticating and processing the entire session before re-arming accept.
- Heavy blocking logging on the completion thread.
- Immediately retrying accept infinitely after repeated failures.

Typical steps for a session are: limiting connection count, performing protocol handshake, reading frames within size limits, processing requests, sending responses, handling idle timeouts, and closing.

## 19. Common Errors and Exceptions

| Situation | Symptom | How to Handle |
| --- | --- | --- |
| Calling accept before bind | `NotYetBoundException` | Bind properly first |
| Calling accept a second time while first is pending | `AcceptPendingException` | Re-arm after completion, use a single owner |
| Binding listener twice | `AlreadyBoundException` | Bind only once per channel |
| Binding invalid address or port | `IllegalArgumentException`/`UnsupportedAddressTypeException` or provider error | Check configuration |
| Binding a port already in use | `BindException`/`IOException` depending on OS | Reconfigure port or investigate running service |
| Insufficient permissions / firewall / OS restriction | IOException or client connect failure | Check OS/firewall/permissions |
| Future.get wait expires | `TimeoutException` | Do not assume accept is cancelled |
| Client fails to connect | `ExecutionException` from client connect/get | Inspect `getCause()` |
| Server closed while accept is pending | `AsynchronousCloseException` via Future/handler | Intentional shutdown |
| Group already shut down | `ShutdownChannelGroupException` per API | Do not open channels on a stopped group |
| Another read pending on same accepted socket | `ReadPendingException` | At most one pending read per socket |
| Another write pending on same socket | `WritePendingException` | At most one pending write per socket |
| Client shuts down output | `read` may return `-1` | Handle EOF/half-close |
| Not handling partial read/write | Data loss or broken framing | Loop/handler based on remaining bytes |
| Not closing accepted channel | Socket/file descriptor leaks | Session owner is responsible for closing |
| Long blocking callback | Completion pool stalls | Offload business work, apply backpressure |
| Unintentionally opening wildcard address | Server exposed over network | Bind appropriate address, firewall/auth/TLS |

Exceptions and error ordering may depend on the provider/OS. Do not assert exact error message strings in tests; catch exception types and inspect `cause` when a Future fails.

## 20. Security When Exposing a Real TCP Listener

A TCP listener does not automatically guarantee security. When binding to network interfaces beyond loopback, consider:

1. **Bind address:** Open only the required interfaces; do not use wildcard addresses out of habit.
2. **Firewall/ACL:** Restrict which sources can connect to the port.
3. **Authentication:** A successful accept only proves a TCP handshake completed, not user identity.
4. **Encryption:** `AsynchronousSocketChannel` is a raw TCP byte stream; it **does not provide TLS automatically**. If TLS is needed, use an appropriate stack (e.g., `SSLEngine` with a proper state machine, or a network/TLS library with async support).
5. **DoS protection:** Limit active clients, outstanding bytes, frame sizes, idle time, request rates, and queued work.
6. **Protocol framing:** Do not assume every read returns one complete request; validate payload limits before allocating memory.
7. **Backpressure:** If application processing slows down, do not read/accept work unboundedly.
8. **Timeouts and shutdown:** Design connection termination and socket/pool release properly.
9. **Logging:** Avoid logging credentials, raw tokens, or sensitive client contents.
10. **Testing:** Use loopback for automated tests; if external integration testing is required, manage ports and firewalls separately.

**Avoid assuming:** That `SO_REUSEADDR`, backlog, or a large thread pool alone prevents flooding/DoS. Each addresses only one part of the TCP server lifecycle.

## 21. Performance and Choosing the Right API

| Need | Consideration |
| --- | --- |
| High-concurrency server with async callbacks | `AsynchronousServerSocketChannel` + `AsynchronousSocketChannel` |
| Very small, simple TCP service | Blocking `ServerSocket` may be less complex |
| Multiplexing I/O based on readiness | Non-blocking `ServerSocketChannel` + `Selector` |
| Server using virtual threads (modern Java) | Blocking I/O on virtual threads may be a better choice depending on workload/JDK |
| UDP/datagram | Do not use `AsynchronousServerSocketChannel`: this class is for stream-oriented TCP |
| Standard HTTP/TLS protocols | Prefer proven libraries/servers over writing your own protocol stack |
| Cross-platform | Test Windows/Linux/macOS against the target provider and production network stack |

**Asynchronous does not automatically mean faster.** A provider may use thread pools to dispatch I/O; worker count, OS scheduling, latency, client count, CPU workload, and protocol determine performance. Benchmark realistically—measure throughput, P95/P99 latency, accepted sessions, callback queue depth, memory, and error rates.

**Virtual threads:** This is a contemporary option when considering new Java server architectures, not a Java 7 API. There is no need to add virtual-thread code to a lesson focused on `AsynchronousServerSocketChannel`; simply note that not every modern server has to use NIO.2 async callbacks.

## 22. Checklist for Building an Asynchronous Server

1. Did you open `AsynchronousServerSocketChannel` and bind it properly before calling accept?
2. Did you choose loopback or an appropriate production interface without unintended wildcard binds?
3. Did you retrieve the actual port from `getLocalAddress()` when binding port 0?
4. Did you distinguish between the listener and accepted `AsynchronousSocketChannel` instances?
5. Did you use Future or CompletionHandler with the proper signatures?
6. Do you understand that `Future.get` timeout is only a **wait** timeout and does not cancel accept?
7. Did you ensure **at most one pending accept per listener**?
8. Did you re-arm accept after completion while the server is still running?
9. Do you have a `failed` branch and a stop/retry/backoff policy?
10. Did you avoid slow business logic directly inside the accept callback?
11. Did you manage ownership and closing of accepted client channels?
12. Did you handle partial reads/writes on the TCP byte stream?
13. Do you have message framing and size limits?
14. Did you handle EOF/half-close and client disconnects?
15. Did you avoid multiple pending reads or writes in the same direction on a socket?
16. Did you protect `ByteBuffer` while I/O is still pending?
17. Do you have policies limiting clients, request rates, queued work, and idle timeouts?
18. Did you close the listener, accepted sessions, and group in the right order?
19. If using a custom group, did you call `shutdown`/`awaitTermination`?
20. Did you test `NotYetBoundException`, `AcceptPendingException`, and `AlreadyBoundException`?
21. Did you test closing the listener while an accept Future is pending?
22. Did you test two sequential clients and callbacks?
23. Did you test over loopback with dynamic ports without relying on hardcoded port stdout?
24. Did you use TLS/authentication/firewalls when exposing over a network?
25. Did you benchmark async against `Selector`/blocking/virtual threads for your workload?

## 23. Self-Check Questions

**1.** Can a newly opened server channel accept clients right away?  
**Answer:** No; it must be `bind`-ed before calling `accept`.

**2.** What does `accept()` return?  
**Answer:** `Future<AsynchronousSocketChannel>`, not a boolean.

**3.** How does `accept(attachment,handler)` signal success?  
**Answer:** Via `completed(AsynchronousSocketChannel,A)`.

**4.** Can there be two pending accepts on the same listener?  
**Answer:** No; the second call can throw `AcceptPendingException`.

**5.** Does that mean only one client can be served at a time?  
**Answer:** No. Multiple accepted channels can be processed concurrently.

**6.** When should accept be re-armed?  
**Answer:** After the previous pending accept completes and while the listener is still active.

**7.** Why re-arm before doing lengthy client processing?  
**Answer:** So the listener continues accepting new clients without being delayed by a heavy callback.

**8.** When does `NotYetBoundException` occur?  
**Answer:** Calling accept before binding.

**9.** When does `AlreadyBoundException` occur?  
**Answer:** Calling bind again on an already-bound listener.

**10.** What is the purpose of port 0?  
**Answer:** To let the OS allocate an available port; retrieve the real port via `getLocalAddress`.

**11.** Are loopback bind and wildcard bind the same?  
**Answer:** No; wildcard binds can listen across multiple network interfaces.

**12.** Does `Future.get(timeout)` timing out cancel accept?  
**Answer:** No, the pending accept may still remain active.

**13.** What happens when closing the listener while accept is pending?  
**Answer:** The accept may fail with `AsynchronousCloseException`.

**14.** Is an accepted channel closed automatically when the listener closes?  
**Answer:** Do not assume so; manage it as an independent session resource.

**15.** Does the server listener directly read/write TCP payloads?  
**Answer:** No; the accepted `AsynchronousSocketChannel` performs those operations.

**16.** Does one `read` correspond to one TCP message?  
**Answer:** No. TCP is a byte stream; framing is required.

**17.** Why loop on read/write?  
**Answer:** A single I/O operation may transfer only part of a `ByteBuffer`.

**18.** What can `read` return when the peer shuts down output?  
**Answer:** `-1` after all incoming data has been read.

**19.** Can a socket have two outstanding reads?  
**Answer:** No; `ReadPendingException` may occur.

**20.** Can a socket have a pending read and a pending write simultaneously?  
**Answer:** Yes, the two I/O directions are independent per the API.

**21.** Which thread executes `CompletionHandler`?  
**Answer:** A thread from `AsynchronousChannelGroup`'s thread pool; do not assume it is the main thread.

**22.** Is backlog the total number of online clients?  
**Answer:** No; it relates to the queue of pending connection indications not yet accepted.

**23.** Does `SO_REUSEADDR` guarantee unlimited binding on the same port?  
**Answer:** No; semantics are OS/provider-dependent.

**24.** Does TCP accept encrypt data?  
**Answer:** No. If needed, TLS and proper authentication must be added.

**25.** What is the single most important takeaway?  
**Answer:** The listener initiates **one pending accept**, completion returns an **`AsynchronousSocketChannel`** for the client, and the server **re-arms** to keep accepting connections while active.

## 24. Official Documentation

- [Oracle Java SE 26 — AsynchronousServerSocketChannel](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/channels/AsynchronousServerSocketChannel.html): open/bind/accept, single pending accept limit, Future/CompletionHandler, backlog, options, addresses.
- [Oracle Java SE 26 — AsynchronousSocketChannel](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/channels/AsynchronousSocketChannel.html): connect/read/write, stream, ReadPending/WritePending, half-close, and timeouts.
- [Oracle Java SE 26 — AsynchronousChannelGroup](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/channels/AsynchronousChannelGroup.html): channel groups, threads, shutdown, termination.
- [Oracle Java SE 26 — CompletionHandler](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/channels/CompletionHandler.html): completed/failed and attachment.
- [Oracle Java SE 26 — AsynchronousByteChannel](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/channels/AsynchronousByteChannel.html): ByteBuffer semantics, partial I/O, buffer ownership.
- [Oracle Java SE 26 — Future](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/Future.html): get/timeout/cancellation.
- [Oracle Java SE 26 — CompletableFuture](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/CompletableFuture.html): coordinating callbacks with test results.
- [Oracle Java SE 26 — InetSocketAddress](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/net/InetSocketAddress.html): local address/port.
- [Oracle Java SE 26 — InetAddress](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/net/InetAddress.html): getLoopbackAddress.
- [Oracle Java SE 26 — StandardSocketOptions](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/net/StandardSocketOptions.html): SO_RCVBUF, SO_REUSEADDR, and TCP_NODELAY.
- [Oracle Java SE 26 — AcceptPendingException](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/channels/AcceptPendingException.html): error when an accept is already pending.
- [Oracle Java SE 26 — NotYetBoundException](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/channels/NotYetBoundException.html): accept before bind.
- [Oracle Java SE 26 — AsynchronousCloseException](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/channels/AsynchronousCloseException.html): close error while I/O is pending.
- [Oracle Java SE 26 — ByteBuffer](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/ByteBuffer.html): flip/position/remaining.
- [Oracle Java SE 26 — SSLEngine](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/javax/net/ssl/SSLEngine.html): when non-blocking application TLS is needed.
- [Oracle Java SE 17 — AsynchronousServerSocketChannel](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/channels/AsynchronousServerSocketChannel.html): cross-checked with JDK 17 for the examples.
- [Oracle Java SE 7 — AsynchronousServerSocketChannel](https://docs.oracle.com/javase/7/docs/api/java.base/java/nio/channels/AsynchronousServerSocketChannel.html): confirms the API has existed since Java 7; current behavior prioritizes recent Java docs.

**Summary:** `AsynchronousServerSocketChannel` is an **asynchronous TCP listener**. You must `bind` first, then use `accept()` or `accept(attachment,handler)` to receive a new `AsynchronousSocketChannel`. **A listener can have at most one pending accept at a time**, but multiple accepted connections can coexist and be handled independently. Re-arm accept after completion, manage client channel lifecycles, understand the difference between wait timeouts and I/O timeouts, and build framing protocols, limits, and TLS/authentication when actually serving a network.