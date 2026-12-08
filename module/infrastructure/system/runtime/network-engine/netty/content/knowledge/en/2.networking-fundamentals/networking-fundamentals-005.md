# UDP and Datagram Boundaries

## 1. Why Understand Datagram Boundaries?

An IoT device sends two messages in sequence: **TEMP=25** and **HUM=80**. Over TCP, the receiver only sees **a continuous byte stream**: both sends may be read together, or a single message may be split across multiple reads. A TCP application therefore has to figure out on its own where each message ends.

With **UDP (User Datagram Protocol)**, each datagram send produces **an independent message unit** at the transport layer. If the datagram arrives and the buffer is large enough to hold it, the application receives **one datagram with the exact payload of that send**. Two datagrams are never merged into one message just because they arrive back-to-back; nor does UDP intentionally split one datagram into two messages at the receive API.

However, preserved boundaries **do not mean data is guaranteed to arrive**. Datagrams can be lost, arrive out of order, be duplicated, or be dropped when too large. This is a critical characteristic when building asynchronous network clients/servers with **Netty**, specifically when working with **DatagramPacket**, **Channel**, **EventLoop**, handlers, and **ByteBuf**.

> **Main point:** UDP preserves the boundaries of **datagrams that actually arrive intact**; UDP does not guarantee how many datagrams will arrive, when they will arrive, or in what order.

### Learning Objectives

After this lesson in the **Networking Fundamentals** chapter of module **RUNTIME_NETWORK_ENGINE_NETTY**, learners can:

1. Distinguish TCP's byte stream from UDP's message boundaries and describe the semantics of a single send/receive.
2. Explain the relationship between **datagram, IP packet, MTU, fragmentation, receive buffer**, and potential data loss.
3. Handle **DatagramPacket** in Netty, understanding sender/recipient addresses and **ByteBuf** ownership.
4. Write and test a simple UDP echo server with **NioDatagramChannel** and **EmbeddedChannel**.
5. Identify requirements that must be added at the application layer: timeouts, idempotency, payload limits, rate limiting, backpressure, and security.

## 2. What Does UDP Provide?

UDP is a transport-layer protocol running over IP. A standard UDP header is **8 bytes** long, consisting of:

~~~text
  0                  15 16                 31
  +--------------------+--------------------+
  | Source Port        | Destination Port   |
  +--------------------+--------------------+
  | Length             | Checksum           |
  +--------------------+--------------------+
  |                                          |
  |       Payload (application data)         |
  |                                          |
  +------------------------------------------+
~~~

- **Source port**: sending port, helping the receiver identify the endpoint to reply to (with protocol/implementation-specific exceptions).
- **Destination port**: target port used by the OS to dispatch the datagram to the appropriate socket.
- **Length**: length of the UDP header and payload in standard UDP format.
- **Checksum**: integrity check over covered fields; **not** identity authentication or protection against intentional tampering.

UDP **does not require establishing a connection via a TCP-style handshake** before sending. A UDP socket can still be called a **connected UDP socket** in OS APIs: here, **connect** typically sets a default peer and filters incoming addresses, **without creating a reliable session like TCP**.

UDP inherently provides no mechanism for:

- Guaranteed delivery, automatic retransmission, or application-level receiver acknowledgments.
- Ordering across datagrams or duplicate elimination.
- TCP-style congestion and flow control; the application must regulate rates when needed.
- Content confidentiality, sender authentication, or replay protection.

These properties can be built in an application protocol or provided by a protocol layered on top of UDP. For example, **QUIC** runs over UDP yet adds logical connections, encryption, and reliability mechanisms tailored to its protocol. Thus, you must not assume every protocol running over UDP lacks reliable delivery.

## 3. Message Boundaries: How Does UDP Differ from TCP?

Suppose the sender performs two operations:

~~~text
send("ABC")
send("DEFG")
~~~

### With TCP

TCP preserves **byte order** within a connection, not the positions where the application called **send**. The receiver may read:

~~~text
"ABCDEFG"
or "A" + "BCDE" + "FG"
or many other splits.
~~~

A TCP application needs a framing convention, such as **4-byte length + payload**, a delimiter, or an existing protocol format. One **read** call is not one message.

### With UDP

Each datagram send normally corresponds to a single message. If both datagrams arrive and the buffer is large enough, the receiver performs two datagram-level reads:

~~~text
Datagram 1: "ABC"
Datagram 2: "DEFG"
~~~

Other valid outcomes still include receiving only **DEFG**, only **ABC**, **DEFG** before **ABC**, or nothing at all. The network may also duplicate packets in some scenarios. A receive API typically returns **one datagram per receive call**, even when the datagram has a 0-byte payload.

| Property | TCP | UDP |
| --- | --- | --- |
| Data unit seen by application | Byte stream | Datagram (message) |
| Preserves boundary of each send? | No | Yes, for datagrams received intact |
| Guarantees ordering? | Yes, within the same TCP connection | No |
| Automatic retransmission on loss? | Yes, within TCP's operating limits | No |
| Built-in flow/congestion control | Yes | No TCP-style equivalent |
| How receiver identifies peer? | Connection and endpoint | Source IP address + port of each datagram |
| Common use cases | Traditional HTTP, databases, streams | DNS, telemetry, real-time games, discovery, certain multimedia protocols |

**There is no "TCP sticky packet" caused by TCP malfunctioning**: merging/splitting data across reads is a normal consequence of a byte stream. Likewise, **UDP does not need length-field framing just to separate two independent datagrams**, though each datagram's payload may still need formatting, versioning, an application checksum, a message ID, or a decoder for multiple records packed into a single datagram.

## 4. From a `send` Call to a `DatagramPacket`

~~~mermaid
flowchart TD
    A["Application sends a payload"] --> B["UDP adds header and destination port"]
    B --> C["IP encapsulates; may fragment along the path"]
    C --> D{"All receive conditions met?"}
    D -->|No| E["Datagram is lost / dropped"]
    D -->|Yes| F["IP reassembles if needed"]
    F --> G["UDP socket receives one datagram"]
    G --> H["Netty: DatagramPacket(sender, recipient, content)"]
~~~

Explaining three commonly confused cases:

1. **Two datagrams arrive back-to-back:** the UDP layer keeps the two boundaries separate. The Netty handler receives each **DatagramPacket** individually rather than merging two payloads into one.
2. **One large datagram is fragmented at IP:** IP fragments **are not multiple UDP messages**. The receiving IP layer must reassemble them before passing one complete datagram up to UDP. If a required fragment is missing, the datagram can be dropped.
3. **Receive buffer is too small:** the application may receive truncated data or the datagram may be dropped, depending on the API, OS, and transport. You cannot treat the remainder as another datagram arriving on the next receive call.

The last point is especially dangerous: if **HELLO-WORLD** is truncated to **HELLO** on receive, the application cannot "read the rest" (**-WORLD**) as it could on a TCP stream. Truncation must be detected or prevented using proper payload sizes, buffers, and protocol rules.

## 5. Datagram Size, MTU, and IP Fragmentation

**MTU (Maximum Transmission Unit)** is the maximum IP packet size transmitted over a link without requiring fragmentation on that link. On standard Ethernet, MTU is typically **1500 bytes**, though the actual path may be smaller due to VPNs, tunnels, encapsulation, or middleboxes.

With IPv4 without options, if MTU is 1500, the theoretical UDP payload budget is:

~~~text
1500 bytes (IP packet)
 - 20 bytes IPv4 header
 -  8 bytes UDP header
----------------------
= 1472 bytes UDP payload
~~~

With IPv6 and its 40-byte base header, at the same 1500 MTU, the theoretical budget is **1452 bytes**. These numbers are **not guaranteed safe limits on the Internet**: paths, extension headers, tunnels, and fragmentation policies change the effective limit.

A standard UDP datagram over IPv4 has a theoretical payload limit of **65,507 bytes** (65,535 - 20 - 8, excluding IPv4 options). That **does not mean you should send payloads near 64 KiB**. IP fragmentation increases the risk of losing the entire datagram if one fragment is lost, and many networks/middleboxes handle large fragments poorly. In IPv6, intermediate routers do not perform fragmentation as in IPv4; sizing and Path MTU handling follow different rules.

In this lesson's examples, we use an **application limit of 1,200 bytes for payload** to reduce fragmentation risk across common paths. This is **an illustrative choice**, not a guarantee that 1,200-byte datagrams will always succeed on every path. When larger transfers are needed, study **Path MTU Discovery / Datagram PLPMTUD**, or chunk messages at the application layer with IDs, part numbers, timeouts, memory limits, and safe reassembly.

### Distinguishing Two Kinds of Buffers

| Component | Role | Misconception to avoid |
| --- | --- | --- |
| Socket **SO_RCVBUF** | OS-managed receive queue space | Increasing SO_RCVBUF does not guarantee arbitrarily large datagrams will not be truncated |
| **ByteBuf used for a single receive** | Netty/transport space holding the read payload | A buffer that is too small can cause datagram truncation/drops depending on transport |
| **Application processing queue** | Holds datagrams awaiting processing after read | Without a limit, memory grows when processing slows down |
| **Application payload limit** | Protocol limit actively enforced | Not identical to MTU or OS packet limits |

Real designs must align payload limits between client and server, choose an appropriate receive allocator, and test on the target transport. If your protocol relies on detecting truncation, verify the exact behavior of the JDK/Netty, OS, and native transport; never assume every platform reports errors identically.

## 6. How Netty Represents UDP with `Channel` and `DatagramPacket`

In Netty 4.1.x, a typical UDP server uses:

- **Bootstrap**: creates/configures the UDP Channel.
- **NioDatagramChannel**: Java NIO-based Channel for UDP; native transports have corresponding Channel types where supported by the platform.
- **NioEventLoopGroup**: provides EventLoops to handle socket events and execute handlers.
- **ChannelPipeline**: chains handlers to validate, decode, and process each datagram.
- **io.netty.channel.socket.DatagramPacket**: message carrying **ByteBuf content()**, **sender()**, and **recipient()** addresses.

A single **DatagramChannel** can serve many devices from different addresses. Each **DatagramPacket** carries its own source address, so **never assume one Channel corresponds to one client** like accepted TCP server socket Channels.

~~~text
Device A: 10.0.0.2:51001 ---- datagram A --->|
                                             | UDP socket :9000
Device B: 10.0.0.3:51002 ---- datagram B --->|     |
                                                   v
                                            NioDatagramChannel
                                                   |
                                                EventLoop
                                                   |
                                           ChannelPipeline
                                                   |
                                           Datagram handler
~~~

**ChannelRead** in Netty receives an object pushed into the pipeline by the transport. For UDP, that object is usually a **DatagramPacket**. For TCP, it is usually a **ByteBuf** representing a slice of the byte stream; a decoder is needed to extract application-level messages.

### `ByteBuf` Ownership in `DatagramPacket`

Netty's **DatagramPacket** is a **ByteBufHolder**: it holds its content in a **ByteBuf** and participates in buffer reference counting. **SimpleChannelInboundHandler<DatagramPacket>** by default **automatically releases the inbound packet** after **channelRead0** returns.

Therefore:

- If you only read the payload and return, the handler needs no manual release while using default auto-release.
- If you pass the content to an asynchronous write, you must **retain** or create an appropriate **retainedDuplicate/copy** before the inbound packet is released.
- If you keep the packet beyond the callback, explicitly define who releases it and on which error branches.
- Never call **release** twice, and never hold a reference to a ByteBuf whose **refCnt = 0**.

**retainedDuplicate()** creates a view with independent reader/writer indices and increments the shared memory's reference count. It does not copy the payload; the new payload view must be treated as shared data and protected from uncontrolled mutation.

## 7. Complete Example: A UDP Echo Server in Netty

The server receives **one datagram**, checks its size, and sends **one reply datagram** containing the exact same payload back to the source address. To run the example, add the appropriate Netty 4.1.x dependency (**io.netty:netty-all** can be used in small learning projects); use a compatible Java version managed by your project.

**UdpEchoServer.java**

~~~java
import io.netty.bootstrap.Bootstrap;
import io.netty.buffer.ByteBuf;
import io.netty.channel.Channel;
import io.netty.channel.ChannelFuture;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.DatagramPacket;
import io.netty.channel.socket.nio.NioDatagramChannel;
import java.net.InetSocketAddress;

public final class UdpEchoServer {
    // Limit chosen by the example protocol, not UDP MTU.
    static final int MAX_APP_PAYLOAD = 1200;

    static final class EchoHandler
            extends SimpleChannelInboundHandler<DatagramPacket> {

        @Override
        protected void channelRead0(
                ChannelHandlerContext ctx, DatagramPacket packet) {
            ByteBuf received = packet.content();

            if (received.readableBytes() > MAX_APP_PAYLOAD) {
                // Drop oversized datagram. Handler auto-releases packet.
                return;
            }

            // Increment reference count before handler auto-releases inbound.
            // New view has independent reader/writer indices, no data copy.
            ByteBuf replyPayload = received.retainedDuplicate();
            DatagramPacket reply =
                new DatagramPacket(replyPayload, packet.sender());

            ctx.writeAndFlush(reply).addListener((ChannelFutureListener) future -> {
                if (!future.isSuccess()) {
                    System.err.println("UDP send failed: " + future.cause());
                }
            });
        }

        @Override
        public void exceptionCaught(ChannelHandlerContext ctx, Throwable cause) {
            cause.printStackTrace();
            // Policy for closing Channel on error depends on the situation.
        }
    }

    public static void main(String[] args) throws InterruptedException {
        EventLoopGroup group = new NioEventLoopGroup(1);
        try {
            Bootstrap bootstrap = new Bootstrap()
                .group(group)
                .channel(NioDatagramChannel.class)
                .handler(new EchoHandler());

            // Listen locally only in this exercise.
            ChannelFuture bound =
                bootstrap.bind(new InetSocketAddress("127.0.0.1", 9000)).sync();
            Channel serverChannel = bound.channel();
            System.out.println("UDP echo listening on 127.0.0.1:9000");

            // Wait on main thread; never block EventLoop in a handler.
            serverChannel.closeFuture().sync();
        } finally {
            group.shutdownGracefully().sync();
        }
    }
}
~~~

**Notable points:**

1. The server uses **Bootstrap** and **NioDatagramChannel**, unlike **ServerBootstrap + NioServerSocketChannel** for TCP listen/accept.
2. **There is no connection accept step** or separate SocketChannel per UDP client; one DatagramChannel reads datagrams from many senders.
3. From **packet.sender()**, the server gets the destination address/port for the reply. When creating the outbound DatagramPacket, the constructor takes **recipient**, which is the request's sender.
4. **retainedDuplicate()** lets the reply outlive **SimpleChannelInboundHandler** releasing the inbound packet. Netty takes over outbound packet management after the write; do not release `replyPayload` right after **writeAndFlush**.
5. The handler checks **readableBytes()**, rather than treating the ByteBuf's entire capacity as valid payload.
6. UDP writes are also asynchronous and can fail. **ChannelFutureListener** reports the transport-level write result, not proof that the receiver received or processed the packet.

### Small Client Using Java `DatagramSocket` for Testing

This client uses the standard Java API to demonstrate that the Netty server interoperates with another UDP client. Start the server first, then run the client on the same machine.

**UdpEchoClient.java**

~~~java
import java.net.DatagramPacket;
import java.net.DatagramSocket;
import java.net.InetAddress;
import java.nio.charset.StandardCharsets;

public final class UdpEchoClient {
    public static void main(String[] args) throws Exception {
        InetAddress server = InetAddress.getByName("127.0.0.1");
        try (DatagramSocket socket = new DatagramSocket()) {
            socket.setSoTimeout(2000);

            for (String message : new String[] {"ABC", "DEFG"}) {
                byte[] bytes = message.getBytes(StandardCharsets.UTF_8);
                DatagramPacket request =
                    new DatagramPacket(bytes, bytes.length, server, 9000);
                socket.send(request);

                byte[] buffer = new byte[2048];
                DatagramPacket response =
                    new DatagramPacket(buffer, buffer.length);
                socket.receive(response);

                String echoed = new String(
                    response.getData(),
                    response.getOffset(),
                    response.getLength(),
                    StandardCharsets.UTF_8);
                System.out.println("Received datagram " +
                    response.getLength() + " bytes: " + echoed);
            }
        }
    }
}
~~~

When no packets are lost, typical output:

~~~text
Received datagram 3 bytes: ABC
Received datagram 4 bytes: DEFG
~~~

Each **receive** returns one arrived datagram, not part of a byte string waiting to be stitched together. **getLength()** is the number of bytes actually received, not the size of the **buffer** array. The example sends sequentially and waits for each reply for clarity; real programs need a **message ID**, response correlation, and timeout policies since datagrams can be lost, reordered, or delayed.

**Note:** A UDP **DatagramSocket.receive()** with **SoTimeout** blocks up to 2 seconds and throws **SocketTimeoutException** if no data arrives; that is blocking behavior in the sample client and must never be done inside a Netty EventLoop.

## 8. Testing Individual Datagrams with `EmbeddedChannel`

**EmbeddedChannel** lets you push DatagramPackets into the handler and inspect outbound reply packets without opening a real UDP port. The JUnit 5 example below sits next to **UdpEchoServer** in the same package to access the package-private nested handler.

**UdpEchoServerTest.java**

~~~java
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.channel.socket.DatagramPacket;
import org.junit.jupiter.api.Test;
import java.net.InetSocketAddress;
import java.nio.charset.StandardCharsets;

import static org.junit.jupiter.api.Assertions.*;

class UdpEchoServerTest {
    @Test
    void echoKeepsDatagramBoundariesAndSenderAddress() {
        EmbeddedChannel channel =
            new EmbeddedChannel(new UdpEchoServer.EchoHandler());
        InetSocketAddress local =
            new InetSocketAddress("127.0.0.1", 9000);
        InetSocketAddress firstSender =
            new InetSocketAddress("127.0.0.1", 50101);
        InetSocketAddress secondSender =
            new InetSocketAddress("127.0.0.1", 50102);

        DatagramPacket first = new DatagramPacket(
            Unpooled.copiedBuffer("ABC", StandardCharsets.UTF_8),
            local, firstSender);
        DatagramPacket second = new DatagramPacket(
            Unpooled.copiedBuffer("DEFG", StandardCharsets.UTF_8),
            local, secondSender);

        DatagramPacket reply1 = null;
        DatagramPacket reply2 = null;
        try {
            channel.writeInbound(first);
            channel.writeInbound(second);
            reply1 = channel.readOutbound();
            reply2 = channel.readOutbound();

            assertNotNull(reply1);
            assertNotNull(reply2);
            assertEquals(firstSender, reply1.recipient());
            assertEquals(secondSender, reply2.recipient());
            assertEquals("ABC",
                reply1.content().toString(StandardCharsets.UTF_8));
            assertEquals("DEFG",
                reply2.content().toString(StandardCharsets.UTF_8));
            assertNull(channel.readOutbound());
        } finally {
            if (reply1 != null) {
                reply1.release();
            }
            if (reply2 != null) {
                reply2.release();
            }
            channel.finishAndReleaseAll();
        }

        // Inbound auto-release and outbound release balanced retain.
        assertEquals(0, first.refCnt());
        assertEquals(0, second.refCnt());
    }

    @Test
    void oversizedDatagramIsDropped() {
        EmbeddedChannel channel =
            new EmbeddedChannel(new UdpEchoServer.EchoHandler());
        DatagramPacket oversized = new DatagramPacket(
            Unpooled.wrappedBuffer(
                new byte[UdpEchoServer.MAX_APP_PAYLOAD + 1]),
            new InetSocketAddress("127.0.0.1", 9000),
            new InetSocketAddress("127.0.0.1", 50101));
        try {
            channel.writeInbound(oversized);
            assertNull(channel.readOutbound());
        } finally {
            channel.finishAndReleaseAll();
        }
        assertEquals(0, oversized.refCnt());
    }
}
~~~

This test verifies that each inbound datagram yields **a separate outbound datagram**, preserving payload and sender while leaving no leaked ByteBuf references after cleanup. It **cannot simulate network packet loss or reordering**, path MTU, or real socket events. Those require integration tests, potentially using fault-injection tools to introduce packet loss or latency in a test environment.

## 9. Designing Application Protocols Over UDP

Datagram boundaries only give us the **outer envelope**. The application must decide what structure the payload carries and how to react when data does not arrive.

Example small telemetry protocol:

~~~text
+----------+----------------+---------------+------------------+
| version  | messageId      | timestamp     | encoded payload  |
| 1 byte   | 4 bytes        | 8 bytes       | max N bytes      |
+----------+----------------+---------------+------------------+
  One UDP datagram = one telemetry message
~~~

With this layout, the client can attach a **messageId** so the server detects duplicates or the sender matches replies to requests. **Timestamp** is only meaningful when units/clock semantics and trust assumptions are agreed upon; it does not inherently prevent replay. Both sides must agree on **network byte order**, version, lengths, and invalid-field handling.

### Reliability: Add Only What You Actually Need

| Need | Application technique available | Cost / Risk |
| --- | --- | --- |
| Only need latest sensor reading | Discard stale messages; update by sequence number | No need to retransmit every message |
| Need confirmation of a control command | Request ID, ACK, timeout, bounded retries | Must handle duplicates / idempotency |
| Need in-order processing | Sequence numbers and reorder/buffer policy | Increases latency/memory; can stall if waiting forever |
| Need payloads larger than datagram limit | Application-layer chunking and reassembly with timeouts | Losing one piece can render the entire message useless |
| Need complex reliable transport | Consider TCP or a protocol like QUIC | Avoid reinventing a complex transport |

**Especially with retries:** A client sends a command "deduct 100,000 VND", receives no ACK, and resends; the server may have already executed the first attempt. Without idempotency keyed by request ID, the retry can trigger a second side effect. This is an **application transaction semantics** problem that cannot be solved by datagram boundaries alone.

### Rate Limiting, Backpressure, and Avoiding EventLoop Blocking

UDP has no TCP-style flow control; clients can keep sending fast even when the server is overloaded. If the kernel queue fills up, datagrams can be dropped **before reaching the handler**. In Netty:

- Keep **channelRead0** short: validate quickly, parse with bounds, update state, or offload heavy work to a bounded executor.
- Never run synchronous database calls, blocking HTTP calls, or long sleeps on the **EventLoop**; one EventLoop can serve many Channel events.
- Enforce limits on **payload**, in-flight work, per-peer rates, and total traffic; define explicit **drop** policies under overload.
- Avoid creating unbounded outbound queues. Monitor **ChannelFuture**, writable state, memory, and errors, while remembering that Channel-level writability **does not turn UDP into a protocol with end-to-end backpressure**.
- Measure datagrams received, datagrams rejected, processing latency, timeouts, and sequence gaps. You cannot always directly measure every packet dropped outside the application.

### Minimum Security Considerations

UDP source addresses can be spoofed in some network environments. An echo server replying arbitrarily to the Internet can be abused for **reflection/amplification**, especially when replies are larger than requests. That is why the example binds only to **127.0.0.1**. When building real services, apply appropriate protocol authentication, payload validation, rate limiting, size limits, and network policies; when end-to-end security is needed, consider DTLS or security mechanisms specified by the application protocol.

## 10. Common Mistakes When Moving from TCP to UDP in Netty

**Mistake 1 — Writing a TCP-style length-field decoder that reads across packets for remaining bytes.** UDP already has message boundaries. If a datagram fails the application format, treat it as invalid or use a defined application fragmentation mechanism—do not wait for remaining bytes in the next datagram.

**Mistake 2 — Treating each UDP `DatagramChannel` as a connection to one client.** One Channel can receive from many senders. Use **packet.sender()** or protocol-specific peer rules to route replies.

**Mistake 3 — Assuming a successful send means the peer received it.** **ChannelFuture** is not an application ACK. Use timeouts and message IDs when reliable responses are required.

**Mistake 4 — Sending datagrams near 64 KiB because the theoretical limit allows it.** Fragmentation, Path MTU, and receive buffers make that unreliable in practice. Choose a well-justified small limit and test in the target environment.

**Mistake 5 — Keeping a packet past the callback without retaining it.** **SimpleChannelInboundHandler** releases inbound packets by default. Use **retain/retainedDuplicate/copy** properly per ownership rules, and clean up after use.

**Mistake 6 — Choosing UDP because "connectionless is always faster."** UDP has low header overhead, but DIY retransmission, reordering, security, congestion control, and operations add complexity. Decisions must be grounded in latency, reliability, protocol needs, and real benchmarks.

## 11. Practice Exercises and Self-Assessment Questions

### Exercise A — Observe Boundaries

Run the server and client from Section 7. Send three datagrams containing **A**, **BC**, and **DEF**, and observe the byte counts of each reply. Then send a single datagram containing **ABCDEF**. Explain why the second case returns one 6-byte datagram while the first returns three separate datagrams.

### Exercise B — Oversized Packets

Create a datagram of **1,201 bytes** and verify `EchoHandler` drops it; adjust the threshold or payload in tests to check the **1,200-byte** boundary. Distinguish this **application limit** from **Path MTU** and **receive buffer size**.

### Exercise C — Design a Command with ACK

Design a payload containing **version**, **request ID**, **command**, and **CRC or an appropriate data-integrity check**. Describe how the client times out and retries, how the server detects duplicate requests, and how to prevent executing side effects twice. For authentication/anti-spoofing needs, explain why CRC cannot replace a MAC or authenticated encryption.

### Short Questions

1. Why aren't two UDP sends merged into one `DatagramPacket` at the receive API when both datagrams arrive intact?
2. How does IP fragmentation differ from an application splitting a message into multiple UDP datagrams?
3. What can happen when a datagram is larger than the receive buffer? Why can't the remainder be read on the next receive call?
4. In Netty, how do you send a reply back to the right sender when one `DatagramChannel` serves multiple peers?
5. When using **SimpleChannelInboundHandler<DatagramPacket>**, why must you use **retainedDuplicate()** or an equivalent ownership-preserving mechanism if re-sending the payload?
6. What three properties must you add yourself if a UDP application requires reliable, in-order delivery?
7. Why is a successful **writeAndFlush** insufficient to claim the business command was executed by the receiver?

**Completion criteria:** You can accurately explain that **one datagram is one message boundary at the UDP layer**, the conditions under which datagrams are lost or truncated, how Netty represents datagrams with sender/recipient, and how to implement/test a UDP handler without leaking `ByteBuf`s or blocking the `EventLoop`.

### Further Reading

- **RFC 768 — User Datagram Protocol**: UDP header layout and core semantics.
- **RFC 8085 — UDP Usage Guidelines**: principles for designing application protocols over UDP.
- **RFC 8899 — Packetization Layer Path MTU Discovery for Datagram Transports**: understanding packet sizing on network paths.
- **Netty 4.1 API**: **NioDatagramChannel**, **DatagramPacket**, **SimpleChannelInboundHandler**, **EmbeddedChannel**, and **ByteBuf**.
