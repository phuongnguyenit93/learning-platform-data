# UDP: Datagrams, Boundary Preservation, and Application Responsibilities

In the **Computer Science System Foundations** module, computer networking enables programs to exchange data across independent machines. At the transport layer, TCP and UDP provide two different ways to communicate. TCP provides a reliable, ordered byte stream; UDP sends independent messages in the form of **datagrams**. UDP has a compact structure and preserves individual message boundaries, but it does not automatically guarantee that messages will arrive, arrive in order, or arrive only once.

Therefore, understanding UDP requires looking clearly at both sides: what the protocol provides and what the application must take responsibility for itself. This lesson focuses on datagrams, message boundaries, the UDP header, size limits, socket usage, and the mechanisms an application must add when reliability is required.

## Learning Objectives

After this lesson, learners can:

- Explain UDP as a connectionless and message-oriented transport protocol.
- Describe the UDP header structure and the roles of source port, destination port, length, and checksum.
- Explain how UDP preserves datagram boundaries across the socket interface.
- Distinguish message boundary preservation from reliable delivery guarantees.
- Recognize scenarios of packet loss, reordering, duplication, buffer overflow, and IP fragmentation.
- Identify application responsibilities for acknowledgments, retransmission, ordering, congestion control, and security.
- Write a simple program to send and receive UDP datagrams.
- Evaluate when UDP is appropriate and when TCP or a higher-level protocol such as QUIC should be used.

## 1. What Is UDP?

**UDP** (*User Datagram Protocol*) is a transport-layer protocol that provides a mechanism for sending independent messages between applications. UDP operates on top of IP and uses port numbers to deliver datagrams to the appropriate destination socket or process on the receiving machine.

UDP is called a **connectionless** protocol because the two endpoints do not need to perform a handshake to establish a connection before sending data. Each datagram is sent independently and carries the information needed for IP to deliver it to the destination address. Sending a datagram does not mean the receiver has received it or that the receiving application has processed it.

UDP provides several basic functions:

- Distinguishing applications using source and destination port numbers.
- Encapsulating application data into datagrams with their own header.
- Preserving boundaries between messages sent by the application.
- Providing a checksum to detect errors in the header and data, according to IPv4 or IPv6 rules.

UDP does not natively provide delivery acknowledgments, retransmission, message reordering, duplicate elimination, flow control, or congestion control. This is a crucial difference between UDP and TCP.

### Connectionless Does Not Mean the Application Has No Session

An application can still maintain session state, login state, key exchange, or track multiple UDP messages belonging to the same communication session. The *connectionless* concept only states that UDP itself does not establish and manage a transport connection the way TCP does.

Some socket APIs allow calling `connect()` on a UDP socket. With UDP, this operation typically only binds the socket to a default peer address and port for convenient sending/receiving or filtering datagrams from that peer. It does not perform a TCP handshake and creates no reliable delivery guarantee.

## 2. Datagrams and Message Boundaries

A **datagram** is an independent message unit sent over UDP. When an application sends a message using a datagram socket, the operating system creates one UDP datagram for that message. On the receiving side, a typical receive call retrieves one datagram; datagram data is not merged into a continuous byte stream like in TCP.

For example, an application sends three messages:

```text
Send 1: "HELLO"
Send 2: "WORLD"
Send 3: "BYE"
```

With UDP, the receiving side observes separate datagrams:

```text
Datagram A: HELLO
Datagram B: WORLD
Datagram C: BYE
```

If all three datagrams arrive, the receiving application can read each message individually. If the second datagram is lost, the application might receive `HELLO` and then `BYE`; UDP does not automatically resend `WORLD`. If the datagrams arrive in a different order, the application might receive `WORLD`, `HELLO`, `BYE`. Message boundaries are still preserved, but transmission order is not guaranteed.

### UDP and TCP Differ in How They Represent Data

| Characteristic | UDP | TCP |
|---|---|---|
| Data model | Datagrams, message-oriented | Continuous byte stream |
| Message boundaries | Preserved at the UDP layer | Application must determine boundaries itself |
| Transport connection setup | No handshake needed | Connection establishment process required |
| Reliable delivery | Not guaranteed natively | Acknowledgments and retransmission provided |
| Data ordering | Datagram order not guaranteed | Provides an ordered byte stream |
| Flow and congestion control | Application or higher-level protocol must handle | Provided by TCP |

With TCP, if an application sends `HELLO` and then `WORLD`, the receiving side might read `HELLOWORLD` in a single read or read it in pieces such as `HE`, `LLOW`, `ORLD`. The application must use lengths, delimiters, or its own framing to identify messages. UDP preserves datagram boundaries, but in return the application must handle reliability requirements itself if needed.

### What Happens When the Receive Buffer Is Too Small?

A datagram is received as a single unit. If the application's buffer is smaller than the incoming datagram, the excess data may be truncated; the remaining portion cannot be fetched in a subsequent `recvfrom()` call like reading a TCP stream. How the API reports truncation depends on the platform, such as the `MSG_TRUNC` flag or a corresponding error.

Therefore, the application must choose a buffer size suitable for the expected message size and check the receive result. If the application protocol allows large messages, there must be a way to detect and handle truncated datagrams.

## 3. UDP Header Structure

The UDP header has a fixed size of **8 bytes**. It consists of four fields, each 16 bits long:

```text
  0               15 16              31
 +-----------------+-----------------+
 | Source Port     | Destination Port|
 +-----------------+-----------------+
 | Length          | Checksum        |
 +-----------------+-----------------+
 |                 Payload           |
 |                (if any)           |
 +-----------------------------------+
```

| Field | Size | Meaning |
|---|---:|---|
| Source Port | 16 bits | Port of the sending application; may be 0 when the application does not use a source port |
| Destination Port | 16 bits | Destination application port the datagram is addressed to |
| Length | 16 bits | Length of the entire UDP datagram, including header and data; minimum value is 8 bytes |
| Checksum | 16 bits | Error-checking value for the UDP header and data along with the IP pseudo-header as specified by the protocol |

### Source Port and Destination Port

An IP address identifies the destination machine or network interface at the IP layer; port numbers deliver data to the appropriate application or socket on that machine. For example, a DNS server typically receives UDP queries on port 53. The source port lets the receiving application know where to send replies, although socket management details and NAT can alter the addresses/ports observed along the path.

UDP port numbers range from 0 to 65535. Ports are divided into system ports, registered ports, and dynamic/private ports by IANA convention. An application typically asks the operating system to bind a socket to a local port; the operating system can assign an *ephemeral port* if the application does not specify one.

### Length

The `Length` field counts both the 8-byte UDP header and the payload. Thus, a datagram with no payload still has a length of 8 bytes. This length allows the receiver to determine the size of the UDP message inside the IP packet.

### Checksum

The UDP checksum helps detect certain transmission errors. The calculation includes the UDP header, payload, and a **pseudo-header** drawn from certain IP header information, such as source IP address, destination IP address, protocol number, and UDP length. The pseudo-header helps detect cases where data was misdelivered between addresses or protocols.

For UDP over IPv4, the checksum can be omitted; a checksum field value of 0 indicates no checksum is used. For UDP over IPv6, the checksum is required in normal protocol operation. The checksum only assists in detecting accidental errors; it is not a cryptographic authentication code and does not prove the sender is trustworthy.

## 4. How Does UDP Work Together with IP?

UDP does not route datagrams across the network itself. UDP creates the transport header and passes the datagram down to IP. IP is responsible for forwarding the packet across networks to the destination IP address. On the receiving machine, IP delivers the UDP protocol payload to the UDP stack; UDP uses the destination port to deliver the data to the appropriate socket.

```mermaid
flowchart LR
    A[Sending application] --> U1[UDP: add header]
    U1 --> I1[IP: add IP addresses]
    I1 --> N[Network and routers]
    N --> I2[IP at receiver]
    I2 --> U2[UDP: verify and deliver by port]
    U2 --> B[Socket / receiving application]
```

A UDP datagram is placed inside an IP packet. At the receiving machine, IP processes the packet first, then UDP checks its information and delivers the data to the application. If the checksum is invalid, the datagram is typically discarded. UDP does not send an acknowledgment back to the sender when a datagram is discarded.

### Addressing and Sockets

A UDP socket is usually identified by protocol, local IP address, and local port; when applicable, it also has bound peer information. A server can listen on a UDP port and receive datagrams from many different source addresses. Each datagram carries a source address and port so the application can reply to the corresponding peer.

For example, a server may receive a query from `192.0.2.10:53000` and send a reply to that source address/port. The next datagram from the same machine might use a different source port, and UDP does not treat them as an established connection.

## 5. UDP Does Not Guarantee Delivery, Order, or Deduplication

UDP is often described as a **best-effort** protocol. It attempts to deliver datagrams over IP, but makes no commitment that a datagram will reach the destination application. Several situations can prevent a datagram from arriving:

- A router or switch drops the packet when its queue is full.
- A wireless link suffers interference or signal loss.
- A firewall or NAT blocks the datagram according to policy.
- The datagram fails checksum verification and is discarded.
- The destination machine's receive buffer is full so the OS cannot keep additional datagrams.
- The receiving process is not running or there is no socket matching the destination port.

UDP also does not automatically order datagrams in sending sequence. If an application sends messages numbered 1, 2, 3, the receiver may receive 1, 3, 2. The network can also produce duplicate datagrams in certain scenarios; UDP provides no sequence numbers or duplicate elimination at the protocol layer.

Therefore, an application must not infer that "calling `sendto()` succeeded" means "the receiver processed the message." A successful send result usually only indicates that the operating system accepted the data for transmission.

## 6. Size Limits, MTU, and IP Fragmentation

The UDP length field is 16 bits, but practical datagram size is further constrained by IP and the path **MTU** (*Maximum Transmission Unit*). An overly large datagram can cause the IP packet to be fragmented or dropped if fragmentation is disallowed by network configuration.

For example, with a typical Ethernet IP MTU of 1500 bytes:

- IPv4 without options: the maximum UDP payload to avoid fragmentation is about `1500 - 20 - 8 = 1472` bytes.
- IPv6 without extension headers: the maximum UDP payload to fit within the MTU is about `1500 - 40 - 8 = 1452` bytes.

These are illustrative examples for a 1500-byte MTU; actual MTUs may be smaller due to VPNs, tunnels, PPPoE, or other networking technologies. Both the IP and UDP headers occupy space within the packet.

### Consequences of Fragmentation

IP can split a large packet into multiple fragments to traverse a link with an MTU limit. The receiver must receive all fragments to reassemble the original IP packet before passing the UDP payload up to the transport layer. If a single fragment is missing, the entire IP packet cannot be reassembled and the corresponding UDP datagram is lost.

In IPv4, routers can fragment packets if flags and policies permit. In IPv6, routers along the path do not fragment packets; fragmentation, if needed, is performed by the source node. Because fragmentation adds overhead and losing one fragment loses the entire datagram, Internet applications should generally avoid sending datagrams larger than a safe size according to path MTU.

When designing an application protocol:

- Keep datagrams small enough to fit the expected path MTU.
- Consider Path MTU Discovery or platform-equivalent mechanisms.
- Include a way to detect errors when messages are truncated or too large.
- If a message must be split across multiple datagrams, add sequence numbers, message IDs, and reassembly mechanisms at the application layer.

You should not assume a single UDP datagram can carry an arbitrarily large file simply because the `Length` field is 16 bits.

## 7. Application Responsibilities When Using UDP

UDP provides datagrams and port-based demultiplexing. The application must determine what additional guarantees are needed for the problem at hand.

### Acknowledgments and Retransmission

If a message must reach its destination, the application can use acknowledgment messages (*acknowledgment*, ACK). The sender starts a timer; if no ACK arrives before the deadline, the application can resend. Timeouts should be designed based on actual network latency and adapted to observations, rather than using an inappropriate fixed value.

Retransmission introduces the possibility of the receiver seeing the same request multiple times: an ACK response might be lost even though the original operation was already processed. Consequently, application protocols often need request identifiers and duplicate handling or safe processing (*duplicate suppression*). For operations with side effects, design idempotency or store processing state to avoid repeated execution.

### Sequence Numbers and Reordering

If the application needs in-order processing, each message can carry a sequence number or version number. The receiver can:

- Process immediately if messages are independent and order does not matter.
- Temporarily buffer messages arriving earlier than expected.
- Request retransmission of missing messages.
- Discard messages that are too old or already processed.

Waiting for complete ordering can increase latency. For real-time audio, video, or gaming, the application may choose to skip expired data rather than wait for retransmission.

### Flow and Congestion Control

UDP has no built-in flow control or congestion control like TCP. An application sending too fast can fill queues on the receiving machine or routers, causing packet loss and affecting other traffic flows.

Applications running over the Internet need rate-limiting policies, reactions to packet loss or rising latency, and send-rate adjustments based on network conditions. UDP should not be viewed as a way to bypass congestion control. If an application protocol needs continuous transmission, it must design a suitable congestion control algorithm or use a higher-level protocol that already provides this functionality.

### Security and Authentication

UDP does not encrypt data and does not authenticate peer identities. Source IP addresses can be spoofed in some environments. The UDP checksum only detects accidental transmission errors, not intentional spoofing or tampering.

Sensitive applications need appropriate authentication and encryption mechanisms, such as DTLS or a secure higher-level protocol. UDP servers must also enforce rate limiting, check message sizes, and avoid sending large responses to small unauthenticated requests, reducing the risk of being exploited in *amplification attacks*.

## 8. Python Example of Sending and Receiving UDP

`SOCK_DGRAM` sockets provide a datagram interface. A server binds the socket to a port and then receives individual messages with `recvfrom()`. This function returns the data and the peer address that sent the datagram.

Server example:

```python
import socket

HOST = "0.0.0.0"
PORT = 9999
BUFFER_SIZE = 2048

with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as server:
    server.bind((HOST, PORT))
    print(f"UDP server listening on {HOST}:{PORT}")

    while True:
        data, peer = server.recvfrom(BUFFER_SIZE)
        print(f"Received {len(data)} bytes from {peer}: {data!r}")
        server.sendto(b"ACK", peer)
```

Client example:

```python
import socket

SERVER = ("127.0.0.1", 9999)

with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as client:
    client.settimeout(2.0)
    client.sendto(b"Hello over UDP", SERVER)

    try:
        reply, peer = client.recvfrom(2048)
        print(f"Reply from {peer}: {reply!r}")
    except socket.timeout:
        print("No reply before timeout")
```

Each `sendto()` sends one datagram. The server receives one datagram per `recvfrom()` call and can reply to the source address. The timeout in the example only prevents the client from waiting indefinitely; it does not yet implement retransmission or ensure a request is processed only once. If the client resends on timeout, the server may have already processed the earlier request whose ACK was lost.

`BUFFER_SIZE` must match the application protocol. If a datagram is larger than the receive buffer, data may be truncated depending on the API and platform; the example above is only meant to illustrate small messages.

## 9. Applications That Commonly Use UDP

UDP suits many applications that need short message exchanges, low latency, or custom application-layer mechanisms:

| Application / Protocol | Why UDP Is Used | Possible Additional Responsibilities |
|---|---|---|
| DNS | Queries and responses are usually small, message-by-message exchanges | Timeouts, retries, response validation; some cases fall back to TCP |
| DHCP | Exchanges configuration messages before a machine has a complete IP address | Protocol-level state machines, retries, and timeouts |
| VoIP and real-time media | Late data may be less valuable than newer data | Jitter buffers, sequence numbers, loss handling, encryption, and rate control |
| Online gaming | Frequent state updates, often prioritizing the latest state | Sequence numbers, filtering stale updates, prediction, and state sync |
| NTP | Small time-synchronization message exchanges | Calculating offsets, delays, and selecting time sources |
| QUIC | Uses UDP as the underlying datagram transport layer | QUIC provides reliability, congestion control, encryption, and streams at a higher layer |

QUIC is an important example: an application uses UDP underneath yet can still have reliable data streams and congestion control implemented by QUIC. One should not conclude that an application using UDP necessarily has completely unreliable communication.

## 10. When Should You Choose UDP?

UDP is generally suitable when:

- The application needs to preserve individual message boundaries.
- Each message is independent and can be processed separately.
- The application can tolerate losing or reordering some messages.
- The application needs direct control over how acknowledgments, retransmissions, or stale data are handled.
- A higher-level protocol will supply the required reliability features.

TCP is usually more appropriate when an application needs a reliable, ordered byte stream and does not want to build its own retransmission, reordering, and flow control mechanisms. If you need both message semantics and reliability, consider an appropriate higher-level protocol rather than piecing together ad-hoc mechanisms without thorough analysis.

UDP is not inherently faster than TCP in every situation. UDP has a smaller transport header and does not maintain TCP connection state, but end-to-end performance also depends on message size, packet loss, application processing, congestion, and link quality. If the application has to implement its own retransmission, ordering, and congestion control, that overhead must also be factored in.

## 11. Checklist for Designing an Application Protocol over UDP

Before choosing UDP for a feature, answer these questions:

1. **Message boundaries:** Does one datagram represent a request, an update, or part of a larger message?
2. **Size:** Do datagrams fit safely within the path MTU? If splitting is necessary, how does the application reassemble them?
3. **Packet loss:** Can messages be lost while the system still operates correctly? If not, how are ACKs and retransmissions designed?
4. **Duplicates:** If a request is resent, how does the server recognize an already-processed request?
5. **Ordering:** Do messages depend on order? Are sequence numbers or stale-data filtering needed?
6. **Congestion:** How does the application adjust its send rate when the network is congested or packet loss rises?
7. **Timeouts:** How are deadlines and retries calculated using a monotonic clock?
8. **Security:** How are peers authenticated, how is data encrypted, and how does the server defend against spoofing/amplification?
9. **Observability:** Which logs and metrics reveal packet loss, duplicates, latency, truncation, and processing errors?

A good UDP protocol clearly defines what may be lost, what must be recovered, and who is responsible for each guarantee. That forms the basis for balancing latency, reliability, bandwidth, and complexity.

## Key Takeaways

UDP sends independent messages as datagrams and preserves message boundaries at the transport layer. The UDP header is only 8 bytes, containing source port, destination port, length, and checksum. UDP does not natively guarantee delivery, ordering, deduplication, flow control, or congestion control. Datagram size is further limited by MTU and IP fragmentation. Applications must decide whether they need ACKs, retransmission, sequence numbers, duplicate suppression, rate pacing, authentication, and encryption. Choose UDP when the datagram model fits the application's requirements and the additional responsibilities are clearly designed.
