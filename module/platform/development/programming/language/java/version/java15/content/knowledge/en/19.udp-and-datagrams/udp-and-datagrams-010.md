# Relying on Public APIs Instead of Internal Implementation Details for UDP and Datagrams (Java 15+)

## Lesson Objectives

Java has long supported UDP via `java.net.DatagramSocket` and `java.net.DatagramPacket`, alongside the NIO API `java.nio.channels.DatagramChannel`. Notably, **Java 15 (JEP 373)** changed much of how the JDK **internally implements** the traditional datagram APIs. This illustrates a vital principle:

**Your program must depend on the public API contract—not on internal class names, underlying OS socket objects, hidden buffers, or incidental behavior of a specific JDK release.**

This lesson belongs to the **UDP and Datagrams** group and helps you:

1. Distinguish standard `DatagramSocket`, `DatagramPacket`, and `DatagramChannel` APIs from unguaranteed implementation details.
2. Understand what JEP 373 in Java 15 means: **replacing the underlying implementation** does not require well-written applications to rewrite their UDP logic.
3. Send and receive datagrams via public APIs while managing addresses/ports, timeouts, data lengths, UDP connection state, and resources.
4. Understand `DatagramSocket.getChannel()` accurately when a socket is created directly vs via `DatagramChannel.socket()`: **never infer implementation from public objects**.
5. Avoid implementation assumptions about packet arrival order, packet reuse, buffer sizes, ICMP errors, IPv4/IPv6, OS sockets, and multicast.
6. Run a complete **JDK 17+** example exercising both the classic datagram API and NIO channels, with **13 checks producing clear expected output**.

**Scope:** `DatagramSocket` is a supported public API; the phrase "legacy DatagramSocket API" in JEP 373 refers to **the title of the implementation area being modernized**, not that every application using `DatagramSocket` is legacy code that must be abandoned immediately. This lesson prioritizes current APIs and avoids obsolete JVM internal access techniques.

## 1. The Public Contract Matters More Than How the JDK Is Implemented

Public APIs give applications a contract documented in the Java API specification:

- `DatagramSocket.send(DatagramPacket)` sends a datagram to a specified address/port.
- `DatagramSocket.receive(DatagramPacket)` receives a datagram into the provided buffer; upon completion, the packet reports the **source** and **actual length**.
- `DatagramPacket.getData()`, `getOffset()`, and `getLength()` identify the valid byte region.
- `setSoTimeout(int)` bounds the blocking duration of `DatagramSocket.receive(...)`.
- `close()` releases socket-related resources; use `try-with-resources` to guarantee closing on scope exit.
- `DatagramChannel` provides an NIO API over `ByteBuffer`, supporting blocking/non-blocking modes and optional selector integration.

Conversely, **things that are not part of the application contract** include:

- Which implementation class the JDK uses inside internal packages like `sun.nio.ch` or another implementation package.
- How many threads, file descriptors, or OS syscalls a UDP call uses behind the scenes.
- Which concrete delegate object the JDK instantiates for `DatagramSocket`.
- Whether a system property toggling between implementations in one JDK release will exist forever.
- Internal header sizes, object layouts, or implementation bytecode.
- Whether an arbitrary network/ICMP error raises the exact same exception across Windows, Linux, and every JVM.

**Right approach:** programs use public methods, verify public outcomes, and test across supported JDKs and OSes. Never use reflection or `--add-opens` to reach into fields or private constructors of implementation classes just because one JDK release happened to have them.

## 2. Java 15 and JEP 373: Why Does It Matter?

**JEP 373 — Reimplement the Legacy DatagramSocket API**, integrated in Java 15, modernized the underlying implementation of `java.net.DatagramSocket` and `java.net.MulticastSocket`. Its goals focused on maintainability, stability, and JDK evolution. It continues the trend of modernizing the network stack beneath familiar user-facing APIs.

Practical implications:

- If code follows the **public contract** (open socket, bind, send/receive datagrams, handle errors, and close), business logic does not depend on which internal machinery the JDK uses.
- If code **casts** an object to a concrete implementation class or accesses private internal fields, upgrading the JDK can break the code even though the public API did not change.
- If tests rely on unguaranteed ordering, ICMP behavior, or buffering quirks, another JVM or OS can cause tests to fail; that is not necessarily an API regression.
- Do not rely on flags or internal properties that once switched back to the old implementation as a "long-term fix". They are not standard application APIs, can be removed, and are not guaranteed to exist in future JDKs.

Also remember: changing the JDK implementation **does not turn UDP into TCP**. Datagrams still have no guarantees of delivery, ordering, or deduplication. These transport rules hold regardless of how the code beneath the socket is written.

### Anti-Pattern Example

Code **never to use**:

```java
// Illustrates an anti-pattern only; NOT code to compile.
// Class<?> impl = Class.forName("sun.nio.ch.SomeInternalDatagramClass");
// Field f = impl.getDeclaredField("privateSocketState");
// f.setAccessible(true);
// Object internalSocket = f.get(socket);
```

Do not try to hunt down the exact internal class name to plug into this snippet. **No Java SE contract** promises such structures exist, remain accessible, or keep the same semantics.

Replace it with public APIs—for instance, reading the endpoint:

```java
int port = socket.getLocalPort();
java.net.SocketAddress bound = socket.getLocalSocketAddress();
boolean connected = socket.isConnected();
```

This snippet assumes `DatagramSocket socket` has already been created. There is no need to inspect internal fields for port or connection state that the public API already exposes.

## 3. Current APIs to Know for UDP

| API | What Is It Used For? | What to Check |
| --- | --- | --- |
| `DatagramSocket` | Blocking UDP send/receive with `DatagramPacket` | Bind, timeout, address/port, close |
| `DatagramPacket` | Wrapper for byte buffer and source/destination metadata | `getData/getOffset/getLength/getAddress/getPort` |
| `InetAddress` | Peer/local IP address | Use explicit addresses; do not assume hostnames resolve only to IPv4 |
| `InetSocketAddress` | Pairs IP/host with port | Distinguish local bind from destination |
| `DatagramChannel` | NIO-based UDP, `ByteBuffer`, and selectable channel | Blocking/non-blocking, byte order, `flip`, address |
| `StandardProtocolFamily.INET/INET6` | Selects protocol family when opening a channel | IPv4/IPv6 compatibility, environment |
| `StandardSocketOptions` | Public option names, e.g., `SO_RCVBUF`, `SO_SNDBUF`, `SO_REUSEADDR`, `IP_MULTICAST_IF` | Whether option is supported or merely a hint |
| `NetworkInterface` | Associates multicast with a network interface | Pick a valid, permitted interface |
| `SocketTimeoutException` | Expiration of configured blocking-operation timeout | Timeout does not prove the peer is dead |
| `PortUnreachableException` | May be thrown when remote is unreachable | **Not guaranteed** to always appear |

Choose APIs based on requirements:

- Small services needing packet-by-packet send/receive and simple timeouts: `DatagramSocket` is usually clear enough.
- Many sockets, selectors, non-blocking I/O, or existing `ByteBuffer` pipelines: `DatagramChannel` usually fits better.
- Modern multicast needing any-source/source-specific membership or NIO integration: consider `DatagramChannel` / `MulticastChannel` rather than depending on implementation quirks of `MulticastSocket`.

There is no requirement to migrate a clean `DatagramSocket` codebase to `DatagramChannel` solely because Java 15 changed the implementation. Both public APIs have distinct contracts and are worth knowing.

## 4. Sending a Datagram: Always Specify Exact Bytes and Address

Snippet example (inside a method with `DatagramSocket socket` and `InetAddress remoteAddress`):

```java
byte[] payload = "PING".getBytes(java.nio.charset.StandardCharsets.UTF_8);
DatagramPacket outgoing = new DatagramPacket(
        payload, payload.length, remoteAddress, remotePort);
socket.send(outgoing);
```

Behavior:

- `payload` holds the **actual bytes** sent over UDP, not a Java `String` object.
- `payload.length` is the **byte count** the packet will send.
- `remoteAddress` and `remotePort` identify the destination endpoint.
- Completing `send(...)` **does not prove the receiver got the packet**. UDP can lose, delay, duplicate, or reorder packets.

For Unicode text such as Vietnamese, the UTF-8 byte count can be **greater than** the UTF-16 character count from `String.length()`. Never pass `text.length()` as the `DatagramPacket` length once converted to UTF-8.

Example:

```java
String greeting = "Xin chào";
byte[] utf8 = greeting.getBytes(java.nio.charset.StandardCharsets.UTF_8);
System.out.println(utf8.length > greeting.length()); // true
```

Datagram length must be measured from the **byte array**, not visible character counts.

### Port 0 for Local Tests

When binding to `new InetSocketAddress(loopback, 0)`, the OS picks an available port. Inspect it via `getLocalPort()` instead of hardcoding a port into expected output. This prevents port collisions when multiple tests run on the same host.

IPv4 loopback example:

```java
InetAddress loopback = InetAddress.getByName("127.0.0.1");
try (DatagramSocket socket =
        new DatagramSocket(new InetSocketAddress(loopback, 0))) {
    System.out.println(socket.getLocalPort() > 0); // true if bind succeeds
}
```

The complete examples below use loopback so no external network is needed, though the test environment must still permit creating and using UDP sockets.

## 5. Receiving a Datagram: `getLength` Is Not the Array Length

`DatagramSocket.receive(DatagramPacket)` receives a packet into a caller-supplied byte array. Upon return:

- `packet.getData()` is the **entire buffer**, which can be larger than the newly received data.
- `packet.getOffset()` is the start index of the valid region.
- `packet.getLength()` is the **number of data bytes received**.
- `packet.getAddress()` and `packet.getPort()` identify the **sender endpoint**.

Example:

```java
byte[] buffer = new byte[2048];
DatagramPacket received = new DatagramPacket(buffer, buffer.length);
socket.receive(received);

String content = new String(
        received.getData(),
        received.getOffset(),
        received.getLength(),
        StandardCharsets.UTF_8);
```

This is a **snippet** assuming `socket` and the relevant imports exist. Decoding only the received buffer slice avoids reading empty or stale bytes.

**Do not do this:**

```java
// Wrong when buffer is larger than message or when buffer is reused.
String wrong = new String(received.getData(), StandardCharsets.UTF_8);
```

The wrong snippet can introduce `\0` bytes or leftover bytes from an earlier message into the `String`. Length must come from the public API, not by guessing up to the first zero byte or inspecting private JDK buffer positions.

### 5.1. Datagrams Longer Than Receive Capacity Are Truncated

A datagram is a **message unit**, not a TCP byte stream. If the receive buffer is too small, excess data may suffer **truncation**; no subsequent `receive` call automatically returns the remainder of that same datagram.

Therefore, applications must:

- Specify a maximum datagram size at the protocol layer.
- Allocate buffers sufficient for valid data and enforce sender limits.
- Include a length field or payload version in the protocol when needed to detect truncated data.
- Never assume increasing `SO_RCVBUF` automatically enlarges the allocated `DatagramPacket` **`byte[]`**.
- Avoid very large UDP payloads prone to IP fragmentation; if large transfers are needed, consider application-layer chunking with a protocol or using a transport with appropriate reliability/stream semantics.

In the complete program below, a 4-byte buffer receives `"HELLO-WORLD"` and retains only `"HELL"`.

### 5.2. Reusing `DatagramPacket`: The Safe Operation Is Resetting Capacity

A `DatagramPacket` uses **`length`** both as the receive limit before `receive` and as the received message length afterward. When reusing a packet with a larger buffer, reset its length explicitly:

```java
byte[] buffer = new byte[2048];
DatagramPacket packet = new DatagramPacket(buffer, buffer.length);

while (running) {
    packet.setLength(buffer.length);  // Reset receive capacity.
    socket.receive(packet);
    handle(packet.getData(), packet.getOffset(), packet.getLength());
}
```

This is an **illustrative snippet inside a method**, assuming `running`, `socket`, and `handle` are already defined.

Do not write tests relying on an **implementation detail** that a packet always resets capacity automatically on reuse, or conversely always keeps the old length. Stick to what you control via the API: **set length before every receive**, and read `getLength()` after every receive.

This is especially relevant in Java 15+: swapping the JDK's `DatagramSocket` implementation can expose tests that accidentally depended on undocumented behavior.

### 5.3. Byte Buffers with Offsets

`DatagramPacket(byte[] buf, int offset, int length)` allows receiving into a sub-array slice. When creating a `String`, you must pass both `getOffset()` and `getLength()`.

Do not confuse `length` with the **ending index**; it is the number of valid bytes starting from offset. With reused buffers, never use `buffer.length` instead of actual received bytes when parsing JSON/protobuf or saving files.

## 6. UDP `connect()` Is Not a TCP Handshake

`DatagramSocket.connect(InetAddress,int)` sets a **default peer** for the UDP socket. The socket only sends/receives datagrams with that peer per API rules; this is **not a handshake establishing a reliable session**.

```java
sender.connect(remoteAddress, remotePort);
System.out.println(sender.isConnected());
```

A `true` from `isConnected()` only indicates peer state was configured on the socket—**it does not confirm the remote server is running, received packets, agrees on the protocol, or authenticated its identity**.

A UDP connection also does not guarantee:

- Successful data delivery.
- Packets arriving in order.
- Absence of duplicates.
- Encryption, content integrity, or anti-spoofing.
- That the remote uses the same application protocol.

UDP has no TCP-style reliable byte stream. If an application needs reliability, retransmission/ACKs, sequence numbers, application checksums, timeouts, congestion control, or authentication, those mechanisms must be designed at a higher layer or a transport that already supports them must be chosen.

### Note on ICMP Errors

On a `connect`ed UDP socket, some operations may throw `PortUnreachableException` if the system learns the remote is unreachable. Yet Java documentation states **there is no guarantee an exception will be thrown**. Never treat the absence of `PortUnreachableException` as proof that the target service is alive.

If peer liveness checks are needed, use an application-layer protocol heartbeat/ACK or request/response with appropriate timeouts and authentication.

## 7. Timeouts and Resource Management via Official APIs

A `receive` call on a blocking socket can wait forever if no datagram arrives. To prevent tests and production services from hanging indefinitely:

```java
socket.setSoTimeout(5000);
DatagramPacket packet = new DatagramPacket(new byte[1024], 1024);
try {
    socket.receive(packet);
} catch (java.net.SocketTimeoutException timeout) {
    // No datagram received within configured wait window.
}
```

`setSoTimeout(5000)` sets a receive wait limit of **5,000 ms**. A timeout does not mean the remote is definitely dead or that sending definitely failed. The socket remains valid to continue using if no other error occurred.

**Do not apply** one constant timeout across all environments without considering latency, system load, packet loss, and application requirements. Loopback tests can use relatively short timeouts; production needs a different policy.

Closing sockets:

```java
try (DatagramSocket socket = new DatagramSocket()) {
    // send/receive...
} // socket.close() is called.
```

With `DatagramChannel`, also use `try-with-resources`. Closing the channel affects any socket created from that channel per the public contract—there is no need to call internal implementation code to close file descriptors directly.

## 8. `DatagramSocket.getChannel()` and `DatagramChannel.socket()`

Another trap when looking at JDK internals: even if a JDK release implements `DatagramSocket` internally using NIO mechanisms, **that does not mean public `DatagramSocket.getChannel()` must always return a `DatagramChannel`**.

Documentation states `DatagramSocket.getChannel()` returns a channel associated with the socket **only if the socket was actually created via `DatagramChannel.open(...)`**. For a socket constructed directly via `new DatagramSocket(...)`, the public API returns `null`.

Example:

```java
try (DatagramSocket direct = new DatagramSocket()) {
    System.out.println(direct.getChannel() == null); // true
}
```

Conversely, when you explicitly create a channel:

```java
try (DatagramChannel channel = DatagramChannel.open()) {
    DatagramSocket socket = channel.socket();
    System.out.println(socket.getChannel() == channel); // true
}
```

This is a **contractual relationship between two public APIs**. Do not try to extract a "hidden NIO implementation" from a socket via reflection just to invoke capabilities the public API does not promise.

If you want `DatagramChannel`, **create and hold `DatagramChannel` from the start**. Do not take a pre-existing `DatagramSocket` and assume a channel is attached.

## 9. `DatagramChannel`: The Public NIO Option for UDP

`DatagramChannel` uses `ByteBuffer` and `SocketAddress` instead of `DatagramPacket`:

```java
InetAddress loopback = InetAddress.getByName("127.0.0.1");
try (DatagramChannel receiver =
        DatagramChannel.open(StandardProtocolFamily.INET);
     DatagramChannel sender =
        DatagramChannel.open(StandardProtocolFamily.INET)) {

    receiver.bind(new InetSocketAddress(loopback, 0));
    sender.bind(new InetSocketAddress(loopback, 0));

    ByteBuffer data = StandardCharsets.UTF_8.encode("NIO");
    sender.send(data, receiver.getLocalAddress());

    ByteBuffer destination = ByteBuffer.allocate(64);
    SocketAddress from = receiver.receive(destination);
    destination.flip();
    String message = StandardCharsets.UTF_8.decode(destination).toString();
}
```

This is an **illustrative snippet needing imports**, whereas the complete program later includes all imports and assertions.

Key points to understand:

- `DatagramChannel.open(StandardProtocolFamily.INET)` creates an IPv4 channel; `INET6` is the choice when IPv6 is needed and supported.
- `send(ByteBuffer, SocketAddress)` sends the remaining bytes between the source buffer's `position` and `limit`.
- `receive(ByteBuffer)` writes bytes into the destination buffer starting at its current `position`, returning the source address if a datagram was received.
- `ByteBuffer.flip()` switches the buffer from writing mode to reading mode.
- In **blocking mode** (default), `receive` can wait for a datagram; in **non-blocking mode**, `receive` can return `null` when no data is ready. Use a `Selector` if your architecture needs to multiplex multiple channels.
- Do not carry `DatagramSocket`'s `SO_TIMEOUT` assumptions into a non-blocking `DatagramChannel.receive` loop; manage timeouts/selectors using the appropriate NIO APIs.

**Portability note:** configuring non-blocking mode, joining multicast, or setting socket options are the very reasons to use NIO—never reference any `sun.nio.ch` class to obtain these features.

## 10. Socket Options: Public, Yet Not Every Effect Is Strictly Guaranteed

Java exposes public option names via `StandardSocketOptions`, for instance:

```java
socket.setOption(StandardSocketOptions.SO_RCVBUF, 64 * 1024);
int actual = socket.getOption(StandardSocketOptions.SO_RCVBUF);
```

Options like `SO_RCVBUF` or `SO_SNDBUF` are **hints/configurations for the network stack's buffers**; the OS and provider can apply, clamp, or adjust the value. Never assume a successful set proves the actual buffer has the exact requested size.

Verify by:

- Calling `socket.supportedOptions()` to see whether a public option is supported.
- Calling `getOption(...)` or specific accessors to see the effective value.
- Benchmarking and testing in the real deployment environment instead of inferring from implementation.

Socket buffer adjustments **do not guarantee datagrams won't be dropped** when the application processes slowly. UDP can still drop packets due to buffer overflow, routing, or network conditions.

### Modern Multicast

For multicast, pay attention to `NetworkInterface`, `IP_MULTICAST_IF`, `SO_REUSEADDR`, and OS/network conditions. Per API documentation, `DatagramChannel`/`MulticastChannel` are the right options to consider when fine-grained multicast control is needed, including source-specific multicast where supported.

Do not assume every interface/stack supports the same multicast groups, or that a socket bound to a specific address will always receive multicast across all OSes. Test multicast on real deployment networks, not solely on loopback.

Avoid the old system-wide socket implementation factory methods; they are not the recommended way to customize modern UDP applications.

## 11. Complete Java Program: Testing the Public API

Create the file **`PublicUdpApiDemo.java`** with UTF-8. The program uses strictly the public APIs `DatagramSocket`, `DatagramPacket`, and `DatagramChannel`. It operates on **loopback 127.0.0.1**, lets the OS assign ports, and needs no Internet access.

Test objectives:

- Control timeout and ephemeral ports via public accessors.
- Configure a UDP peer with `connect` without inferring a remote handshake.
- Send PING and receive PONG, checking source address and received length.
- Intentionally receive a long datagram into a 4-byte buffer to observe truncation.
- Restore capacity with `DatagramPacket.setLength(buffer.length)` before another receive.
- Verify UTF-8 byte length and communication via `DatagramChannel`.
- Demonstrate the `getChannel()` contract: a directly created socket **does not** expose a public channel, whereas an NIO-created channel has an associated socket.

### 11.1. Complete Source Code

```java
import java.net.DatagramPacket;
import java.net.DatagramSocket;
import java.net.InetAddress;
import java.net.InetSocketAddress;
import java.net.SocketAddress;
import java.net.StandardProtocolFamily;
import java.nio.ByteBuffer;
import java.nio.channels.DatagramChannel;
import java.nio.charset.StandardCharsets;

public final class PublicUdpApiDemo {
    private static void check(String label, boolean ok) {
        if (!ok) {
            throw new AssertionError(label + " FAILED");
        }
        System.out.println(label + "=PASS");
    }

    private static String text(DatagramPacket packet) {
        return new String(packet.getData(), packet.getOffset(),
                packet.getLength(), StandardCharsets.UTF_8);
    }

    public static void main(String[] args) throws Exception {
        InetAddress loopback = InetAddress.getByName("127.0.0.1");

        try (DatagramSocket receiver =
                     new DatagramSocket(new InetSocketAddress(loopback, 0));
             DatagramSocket sender =
                     new DatagramSocket(new InetSocketAddress(loopback, 0))) {
            receiver.setSoTimeout(5000);
            sender.setSoTimeout(5000);

            check("timeoutConfigured", receiver.getSoTimeout() == 5000);
            check("ephemeralPorts",
                    receiver.getLocalPort() > 0 && sender.getLocalPort() > 0);

            sender.connect(loopback, receiver.getLocalPort());
            check("peerConfigured", sender.isConnected()
                    && sender.getPort() == receiver.getLocalPort());
            check("channelContract", sender.getChannel() == null);

            byte[] ping = "PING".getBytes(StandardCharsets.UTF_8);
            sender.send(new DatagramPacket(
                    ping, ping.length, loopback, receiver.getLocalPort()));

            byte[] buffer = new byte[64];
            DatagramPacket incoming = new DatagramPacket(buffer, buffer.length);
            receiver.receive(incoming);
            check("receivedPayload", text(incoming).equals("PING"));
            check("receivedSource", incoming.getPort() == sender.getLocalPort());
            check("receivedLength", incoming.getLength() == ping.length);

            byte[] pong = "PONG".getBytes(StandardCharsets.UTF_8);
            receiver.send(new DatagramPacket(
                    pong, pong.length, incoming.getAddress(), incoming.getPort()));
            DatagramPacket reply = new DatagramPacket(new byte[64], 64);
            sender.receive(reply);
            check("replyPayload", text(reply).equals("PONG"));

            byte[] longer = "HELLO-WORLD".getBytes(StandardCharsets.UTF_8);
            DatagramPacket small = new DatagramPacket(new byte[4], 4);
            sender.send(new DatagramPacket(
                    longer, longer.length, loopback, receiver.getLocalPort()));
            receiver.receive(small);
            check("shortBufferTruncates", small.getLength() == 4
                    && text(small).equals("HELL"));

            // Explicitly restore the full receive capacity before reuse.
            incoming.setLength(buffer.length);
            sender.send(new DatagramPacket(
                    longer, longer.length, loopback, receiver.getLocalPort()));
            receiver.receive(incoming);
            check("resetCapacity", text(incoming).equals("HELLO-WORLD"));

            String international = "Xin chào";
            byte[] utf8 = international.getBytes(StandardCharsets.UTF_8);
            check("utf8ByteLength", utf8.length > international.length());
        }

        try (DatagramChannel channelReceiver =
                     DatagramChannel.open(StandardProtocolFamily.INET);
             DatagramChannel channelSender =
                     DatagramChannel.open(StandardProtocolFamily.INET)) {
            channelReceiver.bind(new InetSocketAddress(loopback, 0));
            channelSender.bind(new InetSocketAddress(loopback, 0));

            ByteBuffer source = StandardCharsets.UTF_8.encode("NIO");
            int sent = channelSender.send(source, channelReceiver.getLocalAddress());
            ByteBuffer target = ByteBuffer.allocate(64);
            SocketAddress from = channelReceiver.receive(target);
            target.flip();

            check("nioDatagram", sent == 3 && from != null
                    && StandardCharsets.UTF_8.decode(target).toString()
                            .equals("NIO"));
            check("publicChannelLink",
                    channelReceiver.socket().getChannel() == channelReceiver);
        }
    }
}
```

### 11.2. Compiling and Running

With JDK 17 or newer, from the directory containing `PublicUdpApiDemo.java`:

```bash
javac --release 17 -encoding UTF-8 PublicUdpApiDemo.java
java PublicUdpApiDemo
```

**Exact stdout in an environment permitting UDP loopback:**

```text
timeoutConfigured=PASS
ephemeralPorts=PASS
peerConfigured=PASS
channelContract=PASS
receivedPayload=PASS
receivedSource=PASS
receivedLength=PASS
replyPayload=PASS
shortBufferTruncates=PASS
resetCapacity=PASS
utf8ByteLength=PASS
nioDatagram=PASS
publicChannelLink=PASS
```

The program uses timeouts to avoid `DatagramSocket.receive` blocking indefinitely if the network environment forbids UDP; the NIO channel section at the end uses blocking receive after sending a packet in the same process. Sandboxed/CI environments that block sockets or UDP may prevent the test from **running** even though the code compiles cleanly. In that case, distinguish environment restrictions from Java bugs rather than "fixing" it by reaching into internal implementations.

### 11.3. Interpreting the 13 Results

| Result | Public API Contract Verified |
| --- | --- |
| `timeoutConfigured=PASS` | Public `setSoTimeout/getSoTimeout` works |
| `ephemeralPorts=PASS` | Binding port 0 and `getLocalPort` return OS-selected ports |
| `peerConfigured=PASS` | `connect/isConnected/getPort` reflect configured peer |
| `channelContract=PASS` | Directly created socket has `getChannel() == null`, which does not mean the JDK avoids NIO internally |
| `receivedPayload=PASS` | `getData/getOffset/getLength` decode PING accurately |
| `receivedSource=PASS` | `getPort` after receive reflects sender source |
| `receivedLength=PASS` | Received packet length equals PING's four bytes |
| `replyPayload=PASS` | Using received address/port to send reply, reading PONG |
| `shortBufferTruncates=PASS` | Four-byte buffer receives only the first four bytes of a longer message |
| `resetCapacity=PASS` | `setLength(buffer.length)` before reusing packet restores full capacity |
| `utf8ByteLength=PASS` | UTF-8 byte count can differ from `String.length()` |
| `nioDatagram=PASS` | NIO uses `send/receive` with `ByteBuffer` and source address |
| `publicChannelLink=PASS` | Socket obtained from `DatagramChannel.socket()` has the public channel link per contract |

**Why doesn't the test print port numbers or implementation class names?** Ephemeral ports are OS-chosen; internal class/stack names are JDK-determined. The test asserts only what the public API guarantees. That is the core lesson.

## 12. Error Handling and Environmental Differences

### 12.1. Timeout Is Not Proof of a "Dead Server"

`SocketTimeoutException` on receive means within the configured wait window, the socket **did not receive a matching datagram**. Possible causes include packet loss, firewall, network issues, peer not running, wrong address, filtered packets, or scheduler delay.

Applications can retry per protocol, but must account for **idempotency**, retry limits, backoff, and anti-duplicate/replay policies. Never assume every UDP request can be retried indefinitely.

### 12.2. `PortUnreachableException` Is Not a Guaranteed Error Notification

Even when a remote UDP port is closed, the OS may not send or deliver an ICMP error in a way Java receives. Therefore **not seeing an exception** does not prove the remote is genuinely listening. Implement application-layer health checks/ACKs when required.

### 12.3. IPv4 and IPv6

An application may run on an IPv6-only or dual-stack machine. Which address family "default socket open" picks depends on the environment. In the test, we **explicitly specified IPv4 loopback `127.0.0.1`** and `StandardProtocolFamily.INET` for NIO to avoid relying on defaults.

In production code, handle DNS returning both IPv4/IPv6, verify routes, and inspect real network interfaces. Never compare internal host names or cast implementations to infer network family; use public APIs like `InetAddress` and `StandardProtocolFamily` where appropriate.

### 12.4. Socket Buffer vs Message Buffer

`SO_RCVBUF` is a configuration/hint for the network stack; `DatagramPacket.getData()` is the application-allocated Java byte array. Increasing `SO_RCVBUF` does not mean a `new byte[64]` can hold a full 1,000-byte datagram.

To avoid truncation, make the **application's buffer large enough** and define sensible protocol message limits. To reduce drops under slow processing, consider tuning socket buffers, processing architecture, and load testing; no single parameter guarantees zero UDP packet loss.

## 13. Checklist When Upgrading JDKs or Switching Implementations

| Check | Public-API Focus |
| --- | --- |
| Does the project only import standard `java.net` / `java.nio` / `java.nio.channels` for UDP? | No dependency on `sun.*` or internal class names |
| Is reflection used on private socket fields? | Remove it; look for public accessors/methods |
| Does it rely on a system property to enable the "old" datagram implementation? | Avoid; never treat it as a long-term contract |
| Does it decode strictly `getOffset/getLength`? | Never use full `getData().length` when data is shorter |
| Does it reset `packet.setLength(capacity)` before reuse? | Explicit and independent of implementation quirks |
| Are max protocol buffer rules defined? | Prevents truncation, avoids oversized UDP payloads |
| Are appropriate `setSoTimeout` or selectors configured? | Prevents infinite blocking in servers/tests |
| Is `try-with-resources` used to close sockets/channels? | Prevents resource leaks |
| Is it understood that UDP `connect` does not prove peer existence? | Reliability requires application-layer ACKs |
| Tested on target IPv4/IPv6 and OSes? | Avoids default-stack assumptions |
| Tested multicast on real interfaces? | Do not rely on unguaranteed loopback/wildcard behavior |
| Are conclusions about `getChannel()` faithful to the public contract? | Do not guess internal delegates |
| Assumed `PortUnreachableException` always fires? | No; this exception is not guaranteed |
| Distinguished byte length from Java String length? | Use UTF-8 and `byte[].length` |
| Evaluated application-layer security/anti-replay? | UDP provides neither encryption nor authentication |

## 14. Typical Mistakes

| Mistake | Risk | Replacement |
| --- | --- | --- |
| Importing or reflecting `sun.nio.ch.*` for UDP | JDK upgrades can rename/remove classes, fields, or methods | Use public `DatagramSocket`/`DatagramChannel` |
| Depending on legacy JDK implementation flags | Flags may be removed or change meaning | Verify contracts and test on target JDKs |
| Inferring `getChannel() != null` because JDK uses NIO internally | Public `getChannel` is only non-null when socket was created from a channel | Open `DatagramChannel.open` when NIO is needed |
| Decoding all of `packet.getData()` | Reads empty/stale bytes | Use `getOffset/getLength` |
| Keeping previous receive's `getLength()` as capacity | Unpredictable/capped next receive | Reset `setLength(buffer.length - offset)` |
| Using `String.length()` as UTF-8 UDP payload length | Truncates trailing bytes of accented/multi-byte text | Use `bytes.length` |
| Trusting successful `send()` means delivered | UDP has no mandatory ACK | Design protocol ACK/timeout/retry |
| Trusting `isConnected()` as a TCP handshake | UDP only configures a peer | Verify at application layer if needed |
| Thinking increasing `SO_RCVBUF` enlarges `byte[]` | Two separate buffer layers | Allocate a properly sized receive buffer |
| Using `PortUnreachableException` for remote health checks | Exception is not guaranteed to be thrown | Dedicated health check/ACK |
| Calling non-blocking `DatagramChannel.receive` expecting it to block | Non-blocking may return `null` immediately | Selector/poll per NIO API |
| Assuming large packets split across multiple `receive` calls | UDP keeps message boundaries; excess is dropped | Use chunking protocol or suitable transport |
| Failing to close sockets on errors | Exhausts ports/file descriptors | `try-with-resources` |
| Hardcoding ephemeral ports or JDK class names in tests | Tests become flaky across hosts and releases | Assert public values and invariants |
| Relying on arrival order of UDP packets | UDP makes no ordering guarantees | Sequence numbers and reorder logic if needed |

## 15. Self-Check Exercises

**Exercise 1.** A newer JDK replaces `DatagramSocket`'s implementation, yet `send/receive/getLength` continue working properly. Does the application need to reflect on the old implementation class for "Java 15 compatibility"?

**Answer:** No. JEP 373 emphasized changing things **beneath the API**; applications must depend on the public contract.

**Exercise 2.** You create `DatagramSocket socket = new DatagramSocket();`, call `socket.getChannel()`, and see `null`. Can you conclude the JDK definitely uses no internal NIO mechanism?

**Answer:** No. `getChannel()` describes the **public channel associated with a socket created from `DatagramChannel.open`**; it is not an API exposing the JDK's internal delegate.

**Exercise 3.** Receiver creates `new DatagramPacket(new byte[4],4)` and receives a datagram containing `"HELLO-WORLD"`. Can it read `"O-WORLD"` in the next `receive`?

**Answer:** No. The datagram is truncated to four bytes. UDP provides no byte stream to read "the rest" of the same packet on a later receive.

**Exercise 4.** After receiving a four-byte PING into a 64-byte buffer, you want to reuse the packet to receive a longer message. What should you do before `receive`?

**Answer:** Explicitly set `packet.setLength(buffer.length - packet.getOffset())` or the appropriate capacity. Do not rely on how a specific JDK handles implicit reuse.

**Exercise 5.** `socket.connect(remote,port)` succeeds and `isConnected() == true`. Can you conclude the remote received a packet or authenticated its identity?

**Answer:** No. UDP connect only configures the peer; it performs no reliable TCP-style handshake and does not authenticate identity.

**Exercise 6.** A UDP socket receives no reply and `receive` throws `SocketTimeoutException`. Is the remote service definitely dead?

**Answer:** No. Network/firewalls/packet loss/scheduling can also cause timeouts; you may retry per policy, with bounds and duplicate protection.

**Exercise 7.** When using `DatagramChannel.receive(ByteBuffer)`, why is calling `buffer.flip()` usually necessary before decoding?

**Answer:** Bytes are received into the buffer starting at the current write position. `flip()` sets limit to the end of written bytes and resets position to the start so **only the received bytes** are decoded.

**Exercise 8.** A program uses `StandardSocketOptions.SO_RCVBUF` set to 64 KiB, yet the Java receive array is `new byte[32]`. Will a 200-byte datagram automatically fit in full into this array?

**Answer:** No. The OS socket receive buffer is distinct from the application-supplied message buffer. A 32-byte array cannot hold a 200-byte datagram; allocate a proper buffer and protocol limit.

## Takeaway

**Relying on public APIs means testing what Java guarantees, not guessing how the JDK is implemented.** With UDP, use `DatagramSocket`/`DatagramPacket` or `DatagramChannel` as requirements dictate; read data via `getData/getOffset/getLength`, configure timeouts via public APIs, manage buffers, close sockets, and handle UDP packet loss/truncation properly. Java 15 modernized `DatagramSocket`'s implementation via **JEP 373**, yet that is no invitation for applications to access internal implementations or depend on internal flags. These practices apply across modern JDKs and make code easier to upgrade, test, and operate.

### Official Documentation Still Applicable

- [OpenJDK JEP 373 — Reimplement the Legacy DatagramSocket API (Java 15)](https://openjdk.org/jeps/373)
- [Java SE 17 — DatagramSocket: send, receive, connect, timeout, getChannel](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/net/DatagramSocket.html)
- [Java SE 17 — DatagramPacket: getData, getOffset, getLength, setLength](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/net/DatagramPacket.html)
- [Java SE 17 — DatagramChannel, send/receive, blocking mode](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/channels/DatagramChannel.html)
- [Java SE 17 — StandardSocketOptions](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/net/StandardSocketOptions.html)
- [Java SE 17 — ByteBuffer](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/ByteBuffer.html)