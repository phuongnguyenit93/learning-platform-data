# UDP payload limits, MTU, and IP fragmentation in Java

> **Scope:** This lesson belongs to the **UDP Controls** topic of Java 15. It focuses on choosing a UDP datagram's size, distinguishing **theoretical UDP protocol limits** from actual **Maximum Transmission Unit (MTU)**, how IP fragmentation impacts reliability, and how to handle payloads in `DatagramSocket`/`DatagramChannel`. The APIs and recommendations below still apply on JDK 17+ and modern Java environments. No obsolete techniques are used, and no single Ethernet MTU is assumed as a universal Internet limit.

## 1. The problem: being able to send 60 KiB does not mean sending it well

Suppose a Java program wants to send an array:

~~~java
// Illustrative snippet: socket, address, and port are valid.
byte[] data = new byte[60_000];
DatagramPacket packet =
        new DatagramPacket(data, data.length, address, port);
socket.send(packet);
~~~

This snippet may **succeed** on some operating systems and paths, but it does not prove that:

- This packet avoids **IP fragmentation**;
- All fragments traversed routers/NAT/firewalls;
- The receiver had large enough buffers in the OS and Java;
- The data arrived **exactly once, in order**, or at all;
- The path to another host shares the same MTU as loopback;
- A successful `send()` call confirms the receiver processed it.

UDP is a **datagram-oriented** protocol: each send is an independent UDP message. However, that message must still be encapsulated in IP and traverse a path with a finite MTU. When a datagram exceeds the path MTU, the network may fragment, signal an error, drop the packet, or fail to deliver it.

**Initial takeaway:** choose payload sizes based on **path MTU and application protocol**, not "how many elements fit in a Java `byte[]`".

## 2. Three sizes to distinguish

### 2.1. Application payload

The bytes that the Java application passes to `DatagramPacket` or `DatagramChannel.send`, such as a UTF-8 JSON message or an audio frame.

~~~text
UDP application payload: bytes the application wants to send
~~~

### 2.2. UDP datagram

UDP adds an **8-byte header** containing source port, destination port, length, and checksum. Therefore:

~~~text
UDP datagram size = 8-byte UDP header + application payload size
~~~

There is no concept of "UDP automatically splitting one datagram into multiple smaller datagrams and reassembling them at the receiver". Splitting packets at the IP layer (if performed) is a separate mechanism.

### 2.3. IP packet and MTU

IP prepends a header around the UDP datagram:

~~~text
IPv4 without options:
[20-byte IPv4 header][8-byte UDP header][application payload]

IPv6 without extension headers:
[40-byte IPv6 header][8-byte UDP header][application payload]
~~~

**MTU** normally refers to the maximum size of an **IP packet** that a link can carry **without IP fragmentation**. On typical Ethernet, IP MTU is commonly **1500 bytes**, excluding the Ethernet MAC header/trailer in IP MTU calculation. Actual MTU can differ: VPNs, tunnels, PPPoE, overlay networks, jumbo frames, radio links, and path policies.

**Path MTU (PMTU)** is the effective MTU along the path from sender to receiver; looking only at the sender's NIC MTU is **not enough** to know the PMTU across all hops.

## 3. Theoretical limit of a UDP payload

### 3.1. IPv4: 65,507 bytes is the common theoretical ceiling

In standard IPv4:

- The IPv4 `Total Length` field is 16 bits wide, so an IP datagram is at most **65,535 bytes**.
- The minimum IPv4 header is **20 bytes**.
- The UDP header is **8 bytes**.

Thus:

~~~text
IPv4 max UDP application payload (without IP options)
= 65,535 - 20 - 8
= 65,507 bytes
~~~

If an IPv4 packet includes **IP options** making its header larger than 20 bytes, the actual payload ceiling drops accordingly.

Note that UDP also has a 16-bit `Length` field, yet in standard IPv4 it is the **IP Total Length** limit (which includes the IPv4 header) that caps the maximum payload at **65,507**, not 65,527 bytes.

### 3.2. IPv6: 65,527 bytes in the standard case

In standard IPv6:

- The `Payload Length` field is 16 bits wide, at most **65,535 bytes**, **excluding the 40-byte IPv6 base header**.
- The UDP header is **8 bytes**.
- Without additional IPv6 extension headers:

~~~text
IPv6 max UDP application payload (without extension headers)
= 65,535 - 8
= 65,527 bytes
~~~

Any **extension headers** reduce the space remaining for UDP within this limit. IPv6 has a special **jumbogram** mechanism (RFC 2675), but that is a conditional exception, **not a standard capability a portable Java application may assume**.

### 3.3. These two limits are not target send sizes

| Concept | IPv4 | IPv6 |
| --- | ---: | ---: |
| UDP header | 8 bytes | 8 bytes |
| IP base header | Minimum 20 bytes | 40 bytes |
| Max standard app UDP payload, no options/extensions | 65,507 bytes | 65,527 bytes |
| Guaranteed that max datagram crosses every network? | **No** | **No** |
| Guaranteed that max datagram travels in one unfragmented IP packet? | **No** | **No** |

**65,507/65,527 are protocol representation limits**, not a recommendation to "just send at this size".

## 4. Computing unfragmented UDP payload from path MTU

Common formula:

~~~text
maxUdpApplicationPayloadWithoutIpFragmentation =
    pathMtu
    - IP header size (including options/extensions if any)
    - 8 bytes UDP header
~~~

Example calculations for **MTU=1500**, with no extra IP headers:

| Protocol | PMTU | IP header | UDP header | Max UDP app payload |
| --- | ---: | ---: | ---: | ---: |
| IPv4 | 1500 | 20 | 8 | **1472 bytes** |
| IPv6 | 1500 | 40 | 8 | **1452 bytes** |
| IPv4 | 1400 | 20 | 8 | **1372 bytes** |
| IPv6 | 1400 | 40 | 8 | **1352 bytes** |
| IPv6 | 1280 | 40 | 8 | **1232 bytes** |
| IPv4, assumed MTU 576 | 576 | 20 | 8 | **548 bytes** |

These numbers are **conditional calculations**, not universal constants:

- IPv4 options and IPv6 extension headers can enlarge the header.
- Tunnels/overlays/VPNs can make the **effective path MTU smaller**.
- The first link's MTU does not prove the entire path's PMTU.
- If the application has its **own header inside the UDP payload** (message ID, sequence, checksum, encryption tag…), business data capacity must **further subtract application protocol overhead**.
- The number 576 for IPv4 is a benchmark in guidance for unknown PMTU; it is **not a guarantee that every modern IPv4 link supports at least MTU 576**.

### Example of application-layer overhead

Suppose your computed UDP payload budget is **1200 bytes**. Your protocol adds:

- 4-byte message ID;
- 2-byte sequence;
- 2-byte total fragments;
- 8-byte timestamp;
- 16-byte authentication tag (if using a proper authentication mechanism).

Total overhead is **32 bytes**, so actual data per application datagram should be at most:

~~~text
1200 - (4+2+2+8+16) = 1168 bytes
~~~

This is a **budgeting example**, not a ready-to-use security protocol. An authentication tag must be produced with a sound cryptographic design, and sender/receiver formats must match.

## 5. 1200 bytes, 1232 bytes, and "Internet safety"

Many modern datagram protocols choose a relatively small initial size, such as **around 1200 bytes of UDP payload**, to reduce fragmentation risk on typical paths. However:

- **1200 is not a guaranteed UDP size** that travels unfragmented on every IPv4/IPv6 path.
- **1232** is `1280 - 40 - 8` for IPv6 at PMTU 1280 with **no extension headers**; with extra overhead, the payload budget shrinks.
- For IPv4, paths with PMTU below 1228 bytes still cannot carry a 1200-byte UDP payload unfragmented.
- Some protocols, like QUIC, have **their own rules** for minimum datagram size / initial packet and PMTU discovery; do not treat one QUIC-specific constant as a general Java UDP limit.
- To achieve high throughput on large-MTU paths, a protocol can **discover PMTU and then increase size in a controlled manner**.

**Practical choice:** choose an initial budget based on threat model, environment, and compatibility requirements; over the Internet with unknown PMTU, **do not send near 65 KB** merely because the OS permits it. When larger packets are needed, consider **DPLPMTUD per RFC 8899** or protocol-appropriate PMTU mechanisms.

## 6. IP fragmentation: one UDP datagram can become multiple IP packets

Suppose IPv4 header is 20 bytes, UDP header is 8 bytes, MTU=1500; the app sends **1600 bytes of UDP payload**.

~~~text
Application data = 1600 bytes
UDP datagram     = 8 + 1600 = 1608 bytes
Original IPv4    = 20 + 1608 = 1628 bytes
PMTU             = 1500 bytes
~~~

If IPv4 fragmentation is permitted and the path fragments it, a simple example (without IPv4 options) could be:

~~~text
IP Fragment #1: IPv4 header 20 + IP payload 1480
                IP payload holds UDP header 8 + app data 1472

IP Fragment #2: IPv4 header 20 + IP payload 128
                holds remaining 128 bytes of app data

Receiver:
  IP reassembles all fragments
      -> UDP delivers one datagram with 1600-byte payload
      -> Java receive() returns ONE datagram, NOT 2 messages
~~~

Fragment offset in IPv4 is measured in **8-byte** units; splitting 1480 bytes of IP payload in the first fragment is a multiple of 8, which is valid in this simple model.

**Important:** this diagram applies only when **fragmentation is allowed and occurs**. If IPv4 DF (Don't Fragment) is set or devices/networks forbid fragmentation, an IP packet exceeding PMTU may be **dropped and trigger an error signal**. There is no guarantee Java `send()` always throws a specific fixed-name exception: error reporting via OS/socket/ICMP depends on configuration and OS.

### IPv4 and IPv6 differ

- **IPv4:** the sender and some intermediate routers can fragment an IP packet when allowed; DF tells routers not to fragment that packet.
- **IPv6:** routers **do not fragment** packets while forwarding. A router unable to forward a packet exceeding MTU drops it and may send **ICMPv6 Packet Too Big** so the sender adjusts. An IPv6 **source** may create fragments using the Fragment extension header in appropriate cases.
- Both versions carry high risk when fragmented traffic passes through NAT/firewalls or loses a fragment.

If a UDP datagram travels as **N IP fragments**, losing or dropping **even a single fragment** typically prevents IP from reassembling the full datagram. The UDP receiver therefore **receives no complete message at all**. IP reassembly timeouts or resource limits can also drop the datagram.

## 7. Why avoid IP fragmentation?

The reasons remain valid per **RFC 8085 — UDP Usage Guidelines** and **RFC 8900 — IP Fragmentation Considered Fragile**:

1. **Reliability:** losing one fragment loses the entire datagram.
2. **Reassembly complexity:** the receiver must buffer fragments, manage identifiers, offsets, and timeouts.
3. **NAT/firewalls:** many devices block or mishandle fragmented traffic.
4. **Bandwidth:** each fragment carries an extra IP header, increasing overhead.
5. **Performance and DoS:** fragment buffers consume resources, risking memory/reassembly attacks.
6. **Harder troubleshooting:** the app only sees timeouts/lost datagrams while the root cause lies on the IP path.
7. **Path changes:** a previously working PMTU can shrink when routing or tunnels change.

Consequence: **do not design a protocol relying on IP always fragmenting and successfully reassembling**. Fragmentation may exist in the network, but its fragility means UDP applications must pick sensible sizes.

### Distinguishing IP fragmentation from application chunking

| Property | IP fragmentation | Splitting a message into multiple UDP datagrams at the app layer |
| --- | --- | --- |
| Who performs it? | IP stack / network path, per IP version and policy | The application protocol itself |
| Does Java see individual pieces? | Normally **no**; IP reassembles before delivering to UDP | **Yes**, each datagram is a separate UDP message |
| If one piece is lost? | Entire original IP datagram fails to reach UDP | App can detect the missing piece and **selectively retransmit**, if designed to |
| Built-in business sequence and reassembly? | IP has its own mechanism without delivery guarantees to the app | **Must be self-designed**: IDs, ordering, timeouts, bounds, validation |
| Default reliability? | **No** | **No**, unless added by the application |
| Recommendation for large messages? | Avoid relying on fragmentation | Design chunking/reassembly protocol or use another protocol |

Chunking at the application layer does not automatically solve everything: sending too many large UDP datagrams uncontrollably still risks congestion, packet loss, reordering, and DoS. Proper **flow/congestion control, bounds, retransmission, and authentication** are needed.

## 8. PMTU and Path MTU Discovery: why can the number change?

**PMTU** is the largest IP packet size able to traverse the path to the destination without fragmentation (by definition and network conditions). Each hop can have a different MTU; tunnels also reduce effective capacity.

~~~text
Sender --(MTU 1500)--> Router --(MTU 1400)--> VPN --(effective MTU 1360)--> Receiver
                                          |
                                      Path MTU ≈ 1360
~~~

This is a hypothetical illustration, not a measurement of a real route. Looking only at the sender's 1500 MTU and sending a 1472-byte IPv4 UDP payload may fail unfragmented delivery across the 1360 segment.

### 8.1. Classical PMTUD

- IPv4 uses **ICMP Fragmentation Needed** when DF is set and a packet exceeds next-hop MTU (RFC 1191).
- IPv6 uses **ICMPv6 Packet Too Big** per RFC 8200/8201.
- The sender or IP stack adjusts packet size based on feedback received.

However, **ICMP may be filtered** by firewalls/middleboxes, causing a PMTU black hole: small packets succeed while large packets vanish or time out, and the app sees no useful error.

### 8.2. Datagram Packetization Layer PMTU Discovery (DPLPMTUD)

**RFC 8899** defines how a datagram transport/protocol uses **probe packets** and packetization-layer feedback to discover suitable sizes without relying solely on ICMP.

Conceptual model:

~~~text
1. Start with a conservative datagram size.
2. Send probes with specific sizes and protocol IDs/acks.
3. Receive matching probe acknowledgments from the peer.
4. Increase size only with evidence the path supports it.
5. On suspected black holes, shrink size and re-probe.
6. Monitor path changes and maintain congestion control policies.
~~~

**Do not** simply try sending a 1472-byte datagram and treat `DatagramSocket.send()` not throwing an exception as a successful probe. `send()` may only prove the kernel accepted the input, not that the peer received it.

A probe needs **application-layer feedback**, ID/size binding, timeouts, and safety/anti-abuse rules. An application does not necessarily have to implement DPLPMTUD from scratch if an existing protocol/library already does it properly; prefer standard implementations where suitable.

## 9. Java DatagramSocket: send/receive packet sizes

### 9.1. Sending datagrams with DatagramPacket

~~~java
// Illustrative snippet: socket and destination are valid.
byte[] message = "hello".getBytes(StandardCharsets.UTF_8);
DatagramPacket packet = new DatagramPacket(
        message,
        message.length,
        destinationAddress,
        destinationPort
);
socket.send(packet);
~~~

`DatagramPacket.getLength()` is the **number of UDP payload bytes** requested to send, excluding UDP or IP headers. If offset/length are set, the socket sends that corresponding slice of the array.

`DatagramSocket.send()` may throw `IOException`/`SocketException` depending on OS/network issues, yet success **does not guarantee delivery, timing, order, or absence of fragmentation**.

### 9.2. Receiver side: the receive buffer can truncate messages

~~~java
byte[] buffer = new byte[1024];
DatagramPacket incoming =
        new DatagramPacket(buffer, buffer.length);
socket.receive(incoming);

int actualLength = incoming.getLength();
~~~

The `DatagramSocket.receive(DatagramPacket)` Javadoc specifies: if a message is longer than the **packet's supplied length/buffer**, the message **is truncated**.

**This is completely different from IP fragmentation:**

- IP fragmentation: multiple IP packets, reassembled before delivering one UDP datagram to the socket.
- Java truncation: the UDP datagram reached the socket, but **the application supplied too small a buffer**, receiving only the prefix while the remainder cannot be read by a subsequent `receive`.

Do not think reading the first 1024 bytes and calling `receive` again will fetch the remaining 200 bytes of the same UDP message. UDP **preserves datagram boundaries** and does not act like a TCP byte stream.

### 9.3. Reusing a DatagramPacket requires resetting length

After `receive(packet)` succeeds, `packet.getLength()` reflects the size of the **just-received message**. When reusing the same packet, reset the maximum length for the next receive:

~~~java
// Illustrative snippet:
DatagramPacket packet =
        new DatagramPacket(new byte[2048], 2048);

socket.receive(packet);
int firstLength = packet.getLength();

// Reuse packet to receive up to 2048 bytes.
packet.setLength(packet.getData().length);
socket.receive(packet);
int secondLength = packet.getLength();
~~~

Without resetting, Java can continue enforcing `length` as the previous receive's value; a larger subsequent datagram would be truncated even though the backing array has room.

**Additional note:** `DatagramPacket.getOffset()` and `getLength()` describe the valid data slice; never treat the entire buffer as freshly received data.

### 9.4. SO_SNDBUF/SO_RCVBUF are not PMTU

Two APIs:

~~~java
socket.setSendBufferSize(256 * 1024);
socket.setReceiveBufferSize(256 * 1024);
~~~

only pass a **hint** for OS socket buffer sizes (`SO_SNDBUF`, `SO_RCVBUF`). Per Javadoc, the actual size is decided by the OS; whether datagrams larger than SO_SNDBUF/SO_RCVBUF can be sent/received is implementation-dependent.

**Increasing these two buffers does not increase link MTU or path PMTU.** Nor does it automatically let `DatagramPacket` hold more bytes: the receiver must still allocate a sufficiently large `byte[]` and pass the proper length.

In high-rate systems, too small a socket receive buffer can cause **queue-full drops**; that is a different cause of datagram loss from exceeding PMTU.

## 10. Runnable Java 17+ program: budget calculation, UDP loopback, and truncation

The following program intentionally **does not measure fragmentation**: loopback has OS-dependent MTU and network behavior, so sending UDP over loopback does not prove Internet PMTU. The example only verifies **budget arithmetic** and **Java API behavior when the receiver buffer is too small**.

Save the file **`UdpMtuDemo.java`**:

~~~java
import java.net.DatagramPacket;
import java.net.DatagramSocket;
import java.net.InetAddress;
import java.net.InetSocketAddress;
import java.util.Arrays;

public final class UdpMtuDemo {
    private static int budget(int pathMtu, int ipHeaderBytes) {
        return pathMtu - ipHeaderBytes - 8;
    }

    private static void send(
            DatagramSocket sender,
            InetSocketAddress destination,
            byte[] bytes) throws Exception {
        DatagramPacket packet =
                new DatagramPacket(bytes, bytes.length, destination);
        sender.send(packet);
    }

    public static void main(String[] args) throws Exception {
        System.out.println("IPv4 at MTU 1500: " + budget(1500, 20));
        System.out.println("IPv6 at MTU 1500: " + budget(1500, 40));
        System.out.println("IPv6 at MTU 1280: " + budget(1280, 40));

        InetAddress loopback = InetAddress.getByName("127.0.0.1");
        try (DatagramSocket receiver =
                     new DatagramSocket(new InetSocketAddress(
                             loopback, 0));
             DatagramSocket sender =
                     new DatagramSocket(new InetSocketAddress(
                             loopback, 0))) {

            receiver.setSoTimeout(3000);
            InetSocketAddress destination =
                    new InetSocketAddress(loopback,
                            receiver.getLocalPort());

            byte[] original = new byte[1200];
            for (int i = 0; i < original.length; i++) {
                original[i] = (byte) (i % 251);
            }

            // Send 1200 bytes, receive with a sufficiently large array.
            send(sender, destination, original);
            DatagramPacket full =
                    new DatagramPacket(new byte[1500], 1500);
            receiver.receive(full);

            byte[] received = Arrays.copyOfRange(
                    full.getData(),
                    full.getOffset(),
                    full.getOffset() + full.getLength());

            System.out.println(
                    "loopback received length: " + full.getLength());
            System.out.println(
                    "loopback bytes match: "
                            + Arrays.equals(original, received));

            // Send 64 bytes, but caller supplies only 32 bytes.
            send(sender, destination, new byte[64]);
            DatagramPacket tooSmall =
                    new DatagramPacket(new byte[32], 32);
            receiver.receive(tooSmall);
            System.out.println(
                    "truncated receive length: "
                            + tooSmall.getLength());

            // Reuse: first 5 bytes, then 64 bytes.
            DatagramPacket reused =
                    new DatagramPacket(new byte[128], 128);
            send(sender, destination, new byte[5]);
            receiver.receive(reused);
            System.out.println(
                    "reuse first length: " + reused.getLength());

            reused.setLength(reused.getData().length);
            send(sender, destination, new byte[64]);
            receiver.receive(reused);
            System.out.println(
                    "reuse second length: " + reused.getLength());
        }
    }
}
~~~

### Compile and run

Using JDK 17+:

~~~bash
javac UdpMtuDemo.java
java UdpMtuDemo
~~~

**Expected stdout in a normally working IPv4 loopback environment:**

~~~text
IPv4 at MTU 1500: 1472
IPv6 at MTU 1500: 1452
IPv6 at MTU 1280: 1232
loopback received length: 1200
loopback bytes match: true
truncated receive length: 32
reuse first length: 5
reuse second length: 64
~~~

Result explanation:

1. `budget(1500,20)` returns **1472** and `budget(1500,40)` returns **1452**; these are **calculations assuming standard headers**, not route measurements.
2. `127.0.0.1` forces the demo to use IPv4 loopback; the receiver socket binds an OS-chosen ephemeral port (`0`).
3. The first datagram sends **1200 bytes** and the receiver has a **1500**-byte buffer, so `getLength()` is 1200 and bytes match.
4. The second datagram carries **64 bytes**, but the receiving `DatagramPacket` only gives up to **32 bytes**, so the message is truncated at the receiver. This is an application error, not an observation of IP fragmentation.
5. `reused` first receives 5 bytes; before the second receive, `setLength(128)` restores the maximum length. Thus the subsequent 64-byte datagram is received in full.

The program uses `setSoTimeout(3000)` to avoid hanging indefinitely if the environment disallows loopback UDP. If a firewall/sandbox blocks local UDP or the scheduler delays too long, the demo may throw `SocketTimeoutException` — that is an operational condition, not a change to MTU math.

**Do not** swap the address to an Internet host and expect the same stdout: UDP does not guarantee delivery, and path MTU/firewall/port reachability will differ.

If your compiler supports targeting Java 15, you can compile with:

~~~bash
javac --release 15 UdpMtuDemo.java
~~~

All used APIs are supported Java APIs, requiring no preview features.

## 11. DatagramChannel and ByteBuffer: excess can also be discarded

Java NIO provides `java.nio.channels.DatagramChannel`. Example:

~~~java
// Illustrative snippet: channel is bound and in blocking mode.
ByteBuffer dst = ByteBuffer.allocate(1200);
SocketAddress peer = channel.receive(dst);

if (peer != null) {
    dst.flip();
    int receivedBytes = dst.remaining();
    // Read exact receivedBytes bytes from dst.
}
~~~

In **non-blocking** mode, `receive(dst)` can return `null` if no datagram is available yet. When a datagram arrives, it writes into the buffer starting at the current `position`.

Per the Javadoc, if the datagram is longer than `dst.remaining()`, **the excess is discarded**. Therefore:

- A large `ByteBuffer.capacity()` does not help if `position/limit` leaves `remaining()` small.
- `flip()` is called **after receive** to switch to reading the newly received bytes, not before receiving into a fresh buffer.
- A **read-only ByteBuffer** is not a valid receive target for `receive(dst)`.
- `DatagramChannel.receive` does not perform PMTU discovery or split large messages into smaller ones.

### Target ByteBuffer behavior

~~~text
Before receive:
  capacity=1500, position=0, limit=1500 -> remaining=1500

Suppose a 1200-byte datagram arrives:
  position=1200, limit=1500

After flip():
  position=0, limit=1200 -> read exact 1200 bytes
~~~

If you forget `clear()`/`compact()` and reuse a buffer with too little `remaining()`, the application can accidentally truncate messages. **ByteBuffer size and MTU are two separate issues.**

## 12. If a business message is larger than the UDP payload budget

Suppose you need to send an 80 KiB document while keeping each UDP datagram's payload under a conservative budget, e.g., 1200 bytes. You cannot send 80 KiB as **one ordinary UDP datagram** (it exceeds protocol ceilings and typical MTUs). There are architectural options.

### 12.1. Pick a reliable protocol if the problem requires it

If data must arrive **complete, in order, and reliably** (file transfers, critical config updates), consider an existing protocol like TCP or an appropriate QUIC implementation rather than reinventing reliability and congestion control over UDP.

Do not assume UDP is "faster" than TCP in every case. Packet loss, retransmission, and flow control determine real-world performance.

### 12.2. Application-layer chunking if UDP is truly required

If still using UDP, you can split a message into **multiple independent datagrams** with an application header:

~~~text
messageId | chunkIndex | totalChunks | payloadLength | chunkBytes
~~~

The receiver needs to:

1. Group datagrams belonging to one message by **messageId**.
2. Validate `chunkIndex` is in range and `totalChunks` does not exceed limits.
3. Handle datagrams arriving **out of order**.
4. Deduplicate duplicates and track missing chunks.
5. Bound **total bytes and in-flight messages awaiting reassembly** to prevent DoS.
6. Expire state after a timeout and clean up / GC.
7. Verify integrity/authenticity of messages/chunks if the threat model requires it.
8. Include ACK/NACK, retransmission, and flow/congestion control if reliability is needed.
9. Deliver the complete message to business logic only once all checks pass.

RFC 8085 recommends that if an app splits a message into multiple UDP datagrams, it should design each datagram to be **independently receivable** and, if implementing reliability, **independently retransmittable**.

**Subtract the application header from the budget**. If 1200 bytes is the UDP payload budget and your custom header is 20 bytes, max chunk data is 1180 bytes, not 1200.

### 12.3. Do not confuse chunking with IP fragmentation

Each application chunk is **a new UDP datagram**, with its own UDP header and able to be received/ACKed independently. Conversely, IP fragments are slices of **one original IP packet**; Java UDP usually receives a datagram only after IP reassembly completes.

Application chunking does not automatically prevent IP fragmentation: **each UDP chunk datagram must still stay small enough relative to PMTU**.

## 13. Congestion control and send rate

UDP itself has no TCP-style congestion control, retransmission, or flow control. An application cannot simply send at maximum speed just because packets are smaller than MTU.

Risks:

- Bursts of datagrams fill OS send/receive queues;
- Routers/links drop due to congestion;
- Receivers fall behind on processing;
- Retrying too fast makes congestion worse;
- Amplification when a server returns large responses to unverified source addresses.

Mitigations:

- Rate-limit per peer or session;
- Pace sends instead of uncontrolled bursts;
- Cap outstanding messages and reassembly buffers;
- Proper backpressure/ACKs;
- Retransmissions with timeout/backoff and retry caps;
- Congestion control fair to other traffic flows;
- Peer authentication and anti-reflection/amplification protections if exposed to the Internet.

**Choosing small datagrams lowers IP fragmentation risk, but does not turn UDP into a reliable protocol.**

## 14. Diagnostics: distinguishing different kinds of lost/truncated datagrams

| Symptom | Possible cause | What to inspect |
| --- | --- | --- |
| `send()` succeeds yet receiver sees nothing | UDP loss, firewall, filtered ICMP, path MTU, wrong port/IP | Packet capture, reachability, PMTU, server logs, app-level ACK |
| Small packets pass, large packets time out | PMTU black hole, fragments dropped | Probe sizes, ICMP Packet Too Big, firewall/VPN/tunnel |
| Receiver gets only 512 bytes when sender sent 1000 | `DatagramPacket` length 512 or `ByteBuffer.remaining()==512` | User-space receive buffer / truncation |
| Receiver gets multiple packets of 1000 bytes each | Sender chunked at the app layer into multiple UDP datagrams | Message IDs, ordering, reassembly protocol |
| Receiver sees no IP fragments at all | Driver, OS, capture point / offload, middlebox | Capture on the right interface; distinguish reassembly vs capture |
| Receiver queue drops datagrams during bursts | Insufficient `SO_RCVBUF`, slow CPU/app processing | OS drops, receive queue, rate/pacing |
| Large datagram throws exception on sender | OS/protocol limit, PMTU/socket buffers | Exact exception, byte size, IP family, options |
| Increasing `SO_SNDBUF` does not fix it | PMTU is independent of socket queue | IP header sizes, route, transport |
| Loopback sends 60 KiB fine but Internet drops | Different loopback MTU/path | Do not infer WAN capability from loopback |
| IPv4 works, IPv6 fails | Different IPv6 headers/PMTU/ICMPv6 behavior | Address family, extension headers, PMTU, firewall |
| Only one very large datagram is lost | One IP fragment lost or policy blocks fragments | Reduce size; DPLPMTUD; capture |
| App expects "the rest" on the second receive | Confused UDP with TCP stream | Truncation discards the datagram remainder |

### Why must packet captures be interpreted carefully?

Tools like Wireshark/tcpdump may display:

- Multiple IPv4 fragments on one segment of the path;
- One UDP datagram after the OS has reassembled it;
- Large packets due to NIC/OS offload features that differ from wire sizes;
- Independent UDP datagrams chunked by the application.

Therefore, **identify the capture point** (sender host, NIC, router, receiver) and understand checksum/segmentation offload rather than concluding from one screenshot that packets literally went on the wire that way.

### Guidelines for grounded measurements

- Record **application bytes** size and IP version (IPv4/IPv6).
- Record path/network interface, VPN/tunnel, and known PMTU.
- Track delivered/acked ratios by datagram size, not just `send()` success.
- Observe ICMP Fragmentation Needed / ICMPv6 Packet Too Big when available.
- Test multiple sizes in a controlled way; do not flood/DoS.
- Monitor OS socket drops and actual received bytes via `getLength()`/`ByteBuffer.position()`.
- Test on the **same kind of real path**; localhost does not substitute for WAN.

## 15. Misconceptions to avoid

| Misconception | Why it is wrong | Right mental model |
| --- | --- | --- |
| "Max UDP payload is always 65,535 bytes" | 16-bit length includes headers and IP imposes limits | Standard IPv4 max 65,507; IPv6 65,527 without extensions |
| "MTU is a Java `byte[]` limit" | MTU belongs to the IP path, not Java arrays | Calculate from path MTU and header overhead |
| "Ethernet MTU 1500 means 1500 UDP payload" | Must subtract IP and UDP headers | IPv4 1472, IPv6 1452 under standard assumptions |
| "IPv4 and IPv6 have the same header size" | Base headers 20 vs 40 | Calculate per exact IP version |
| "IPv4 payload 1472 never fragments" | Path MTU can be under 1500 | PMTU or conservative budget + probing |
| "IPv6 routers fragment automatically" | IPv6 routers do not fragment | Sender handles PMTU; IPv6 source can fragment |
| "IP fragmentation creates multiple UDP receive events" | Reassembly happens at the IP layer | One datagram or total loss |
| "Losing one fragment still delivers the rest" | Incomplete UDP datagram | Nothing is delivered up to UDP |
| "Big enough socket buffers bypass MTU" | `SO_SNDBUF`/`SO_RCVBUF` differ from PMTU | Queue buffers and path constraints are independent |
| "`receive` returned 512 bytes so sender sent 512" | Possible app truncation | Check received DatagramPacket length/capacity |
| "Calling `receive` a second time gets the rest of the previous datagram" | UDP is not a byte stream | Remainder of the datagram was discarded |
| "Increasing timeout helps an over-PMTU packet arrive" | Does not fix path transmission | Fix packet size and PMTU handling |
| "Loopback send success proves Internet works" | Loopback and WAN paths differ | Test on real paths |
| "1200 bytes is guaranteed safe on every network" | Extra overhead / special paths exist | It is a conditional baseline, not a guarantee |
| "`send()` success guarantees the receiver got it" | UDP has no delivery ack | Application-level ACK/probing if needed |
| "Application chunking is automatically reliable" | Lacks ACK/retransmit/order/congestion | Design a full protocol if needed |

## 16. Practice exercises and answers

**Exercise 1.** With a 20-byte IPv4 header, 8-byte UDP header, and PMTU 1500, how many bytes can the app put in the UDP payload without exceeding MTU?

**Answer:** `1500 - 20 - 8 = 1472 bytes`, assuming no IP options or extra tunnel overhead.

**Exercise 2.** With a 40-byte IPv6 base header, 8-byte UDP header, and PMTU 1280, what is the payload budget?

**Answer:** `1280 - 40 - 8 = 1232 bytes` if there are no IPv6 extension headers or other overhead.

**Exercise 3.** Why is "65,535 bytes" not the max UDP payload for IPv4?

**Answer:** IPv4 Total Length caps the entire IP packet at 65,535; subtracting the minimum 20-byte IPv4 header and 8-byte UDP header leaves **65,507 bytes**.

**Exercise 4.** A 1600-byte UDP payload needs to cross an IPv4 PMTU of 1500. If IP fragmentation is allowed, what can happen?

**Answer:** IP can split it into multiple fragments, and the receiver reassembles them before delivering **one UDP datagram** to the app; if a fragment is lost, the datagram is typically lost. If DF or policy forbids fragmentation, the packet may be dropped with a PMTU error.

**Exercise 5.** A Java receiver allocates `DatagramPacket(new byte[512],512)`, and the sender sends 900 bytes. Can you call receive next to get the remaining 388 bytes?

**Answer:** No. The datagram is **truncated** at the receiver, and the remainder does not become a subsequent datagram.

**Exercise 6.** Why is `DatagramPacket.setLength(buffer.length)` useful when reusing a packet?

**Answer:** After receive, `getLength()` reflects the size of the datagram just received. Resetting ensures the next receive has enough length allowance for larger datagrams, provided the backing array has room.

**Exercise 7.** Does `socket.setSendBufferSize(1_000_000)` ensure sending a 65 KB UDP datagram over a PMTU 1400 path without fragmentation?

**Answer:** No. `SO_SNDBUF` is a hint for the OS socket queue, not a path MTU setting. Large datagrams can still fragment or fail to arrive.

**Exercise 8.** When an IPv6 router encounters a packet larger than the outgoing link MTU, may it split it into IP fragments and forward them?

**Answer:** No. IPv6 routers do not perform fragmentation; they drop unforwardable packets and may send ICMPv6 Packet Too Big. The source can adjust/fragment under IPv6 rules.

**Exercise 9.** How does application chunking differ from IP fragmentation when one piece is lost?

**Answer:** IP fragments belong to **one** original UDP datagram; a missing fragment loses the datagram. Application chunks are independent UDP datagrams, so the app can receive the other parts and selectively request retransmission of the missing chunk if the protocol supports it.

**Exercise 10.** A 100 KiB file must be transferred accurately, in order, and with congestion control. Should you use a single 100 KiB UDP datagram?

**Answer:** Impossible within standard UDP limits, and unreasonable for PMTU. Consider properly implemented TCP/QUIC or an explicitly designed chunking + reliability/congestion-control protocol.

**Exercise 11.** An app sends a 1200-byte UDP payload. Is it guaranteed not to fragment on any IPv4 path?

**Answer:** No. If PMTU is under 1228 bytes (20-byte IPv4 + 8-byte UDP + 1200 bytes) or IP options/extra overhead exist, the datagram can still exceed PMTU.

**Exercise 12.** Why can `DatagramChannel.receive(buffer)` truncate a datagram even when `buffer.capacity()==4096`?

**Answer:** The API uses **`buffer.remaining()`**. If `position/limit` leaves only 100 bytes remaining, the excess is discarded. Manage buffer state properly.

**Exercise 13.** When `send()` alone throws no exception, is that enough to conclude a PMTU probe succeeded?

**Answer:** No. You need an application-layer reply/ACK proving the peer received the corresponding probe, following a reliable probing mechanism.

**Exercise 14.** Why does packet loss rise when sending datagrams split into many IP fragments?

**Answer:** Losing any single fragment can prevent the entire datagram from being reassembled. NATs/firewalls/reassembly timeouts increase the risk further.

## 17. Production UDP design checklist

1. Measure **application payload in bytes**, never confusing byte count with Java `String` character count.
2. Know whether you run **IPv4, IPv6, or dual-stack** and compute IP/UDP headers accurately.
3. Check the MTU/PMTU of the **actual path**, not just the local NIC.
4. Subtract IP options / IPv6 extensions, tunnel overhead, and application framing.
5. Pick a conservative **baseline datagram size**; do not treat 1200 or 1472 as universal limits.
6. If optimizing size, consider **DPLPMTUD (RFC 8899)** with proper probes/ACKs.
7. Avoid designs relying on IP fragmentation, especially across the Internet/NAT/firewalls.
8. Ensure receive `DatagramPacket`/`ByteBuffer` is large enough for the maximum expected message.
9. When reusing `DatagramPacket`, reset `setLength` before the next receive.
10. Do not treat `SO_SNDBUF`/`SO_RCVBUF` as an MTU booster.
11. If chunking at the app level, include message ID, sequence, length, dedup, and reassembly bounds/timeouts.
12. If reliable delivery/ordering is needed, design ACK/retransmit/congestion control or choose TCP/QUIC.
13. Cap in-flight messages/chunks awaiting reassembly to prevent DoS and memory exhaustion.
14. Consider appropriate authentication/integrity; UDP checksum is insufficient for business source authentication.
15. Test timeouts, packet loss, reordering, duplicates, IPv4/IPv6, and network tunnels.
16. Measure sends/receives, packet captures, and OS drops instead of inferring from `send()` success.
17. Do not use localhost to prove Internet MTU or WAN reliability.
18. Monitor PMTU when routing/networks change and have a safe size-fallback strategy.

## 18. Official sources and currently applicable knowledge

- **RFC 768 — User Datagram Protocol:** https://www.rfc-editor.org/rfc/rfc768
- **RFC 8085 — UDP Usage Guidelines (Best Current Practice):** https://www.rfc-editor.org/rfc/rfc8085
- **RFC 8899 — Datagram Packetization Layer Path MTU Discovery (DPLPMTUD):** https://www.rfc-editor.org/rfc/rfc8899
- **RFC 8900 — IP Fragmentation Considered Fragile:** https://www.rfc-editor.org/rfc/rfc8900
- **RFC 8200 — Internet Protocol, Version 6 (IPv6):** https://www.rfc-editor.org/rfc/rfc8200
- **RFC 8201 — Path MTU Discovery for IPv6:** https://www.rfc-editor.org/rfc/rfc8201
- **RFC 1191 — IPv4 Path MTU Discovery:** https://www.rfc-editor.org/rfc/rfc1191
- **Oracle Java SE 17 — `DatagramSocket`:** https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/net/DatagramSocket.html
- **Oracle Java SE 17 — `DatagramPacket`:** https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/net/DatagramPacket.html
- **Oracle Java SE 17 — `DatagramChannel`:** https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/channels/DatagramChannel.html

**Conclusion:** UDP payloads have a **protocol ceiling** (standard IPv4 **65,507 bytes**, IPv6 **65,527 bytes**), yet the size you should send depends on **PMTU and total overhead** from IP, UDP, extensions/tunnels, and application framing. A 1500-MTU path typically allows a **1472-byte IPv4 payload** or **1452-byte IPv6 payload** when no extra headers exist. Packets exceeding PMTU risk **IP fragmentation**, which is fragile and drops the entire datagram if a single fragment is lost. In Java, distinguish IP fragmentation from **truncation** caused by too small a receiving `DatagramPacket`/`ByteBuffer`. Design sensibly bounded datagrams, probe PMTU when needed, avoid relying on IP fragmentation, and add reliability/congestion control when business requirements demand it.