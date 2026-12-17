# How UDP Preserves Message Boundaries

UDP (User Datagram Protocol) is a message-oriented transport protocol. Each time an application sends a datagram over a UDP socket, the operating system treats it as a distinct data unit. On the receiving side, a single receive operation retrieves at most one datagram; the data of one datagram is not concatenated into a byte stream with the next datagram.

This characteristic makes UDP suitable for applications that exchange independent messages, such as DNS queries, game state updates, or certain real-time audio and video streams. However, preserving message boundaries does not mean a datagram is guaranteed to arrive, arrive in order, or be processed exactly once. UDP does not provide built-in acknowledgments, retransmissions, or reordering.

After this lesson, you will be able to:

- Explain a datagram as UDP's independent data unit and distinguish it from TCP's byte stream.
- Describe the relationship between one send operation, one UDP datagram, and one receive operation.
- Identify cases of datagram loss, out-of-order delivery, duplication, empty datagrams, and truncated data.
- Explain why datagram sizing needs to account for MTU and Path MTU.
- Design application-layer message encapsulation and diagnose issues using socket APIs and Wireshark.

## 1. A Datagram Is a Distinct Data Unit

UDP does not establish a connection stream before sending data. An application creates a datagram and sends it to a destination IP address and port. The UDP header is 8 bytes long and consists of four fields:

| Field | Size | Role |
|---|---:|---|
| Source Port | 16 bits | Source port; can be 0 if the application does not need to specify a reply port |
| Destination Port | 16 bits | Destination port so the OS can demultiplex the datagram to the appropriate socket |
| Length | 16 bits | Length of the entire UDP datagram, including the UDP header and data |
| Checksum | 16 bits | Error detection over the UDP header and data plus IP pseudo-header information |

Everything after the header is the application-defined payload. UDP does not understand whether that payload is a command, a record, an image, or an audio sample; it simply transports a sequence of bytes inside the datagram.

```text
One application send
        │
        ▼
+----------------------+----------------------------+
| UDP header (8 bytes) | Application payload        |
+----------------------+----------------------------+
               One UDP datagram
```

If an application sends three datagrams, they remain three separate units:

```text
sendto("A")  ──►  [Datagram A]  ──►
sendto("B")  ──►  [Datagram B]  ──►  IP Network
sendto("C")  ──►  [Datagram C]  ──►
```

Each datagram carries its own length information. The receiver knows where the current datagram ends without needing a delimiter character, newline marker, or stream-close command. This is the core meaning of UDP preserving message boundaries.

One datagram does not necessarily correspond to one complete business message. An application can define a payload containing multiple fields, multiple records, or a slice of larger data. Yet at the UDP layer, that entire payload still belongs to the same datagram.

## 2. How One Send and One Receive Work

With a datagram socket, such as `SOCK_DGRAM`, a successful send operation produces one datagram. An application can use `sendto()` to specify the destination address on each send. If a UDP socket has called `connect()`, the application typically uses `send()` and the OS uses the selected peer as the default destination. Calling `connect()` on UDP does not perform a TCP three-way handshake; it only configures the peer for the socket and generally restricts incoming datagrams to that peer.

On the receiving side, each `recvfrom()` or equivalent receive operation pulls at most one datagram from the socket queue. If a datagram is 100 bytes and the receive buffer has capacity for 1,000 bytes, the application receives 100 bytes. The next datagram remains separate in the queue for the subsequent receive call.

For example, suppose the sender executes:

```text
sendto("Xin ")
sendto("chào")
sendto("bạn")
```

If all three datagrams arrive and the application receives them one by one, the receiver obtains three independent payloads: `Xin `, `chào`, and `bạn`. It does not automatically receive a byte stream `Xin chàobạn` as a TCP read might observe when multiple writes are merged into a stream.

### Python UDP Socket Example

A receiver can bind a socket to port 9999 and process each datagram:

```python
import socket

server = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
server.bind(("0.0.0.0", 9999))

while True:
    payload, peer = server.recvfrom(2048)
    print(f"Nhận {len(payload)} byte từ {peer}: {payload!r}")
```

Sender:

```python
import socket

client = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
destination = ("127.0.0.1", 9999)

client.sendto(b"Xin ", destination)
client.sendto(b"chao", destination)
client.sendto(b"ban", destination)
```

Three `sendto()` calls create three datagrams. If all arrive and are read, the receive loop processes each datagram separately. The example uses loopback for easy testing on one machine; when running between two machines, replace the destination address with a reachable IP address of the receiver and ensure firewall policies allow UDP to that port.

A successful send operation only indicates that the local operating system accepted the data for transmission. It is not an ACK from the destination host and does not prove the target application received or processed the datagram.

## 3. Comparing Data Boundaries in UDP and TCP

The most important difference between the two protocols is how they represent data to the application:

| Characteristic | UDP | TCP |
|---|---|---|
| Data model | Independent datagrams | Continuous byte stream |
| Boundary per send | Preserved as datagram boundary | Not preserved for the receiving application |
| One receive call | Receives at most one datagram | Receives currently available bytes, which may be fewer or more than one sender write |
| Ordering | Not guaranteed | Delivers bytes in order |
| Retransmission | Application decides if needed | TCP retransmits unacknowledged data via its own mechanisms |
| Transport-layer connection setup | No UDP handshake | TCP handshake before normal data transfer |

With TCP, if an application sends `Xin ` and then `chào`, the receiving side might read `X`, then `in chào`, or receive the entire `Xin chào` in a single `recv()`. TCP only guarantees byte order in the stream; it does not store boundaries between `send()` calls.

With UDP, those two sends create two separate datagrams. If the second datagram arrives before the first, the application can receive `chào` before `Xin `. UDP preserves boundaries but does not guarantee delivery order. The application needs its own sequence numbers or message IDs if ordering matters.

Therefore, distinguish between two concepts:

- **Data boundary:** where one data unit ends and the next begins. UDP preserves datagram boundaries.
- **Delivery reliability:** whether data arrives, arrives in order, and is not missing. UDP does not guarantee these properties on its own.

Preserving boundaries is not synonymous with guaranteeing delivery. A lost datagram was still a complete datagram at the sender, but the receiving application will never see it.

## 4. Scenarios Applications Must Handle

### 4.1. Datagram Loss

An IP packet carrying a UDP datagram can be dropped by the network, routers, firewalls, or because the receive queue on the destination host is full. UDP does not send ACKs and does not retransmit on its own. An application cannot rely solely on `sendto()` returning success to conclude the data arrived.

If data loss is acceptable, the application can continue with the latest information. For example, a newer position update packet may render an older position packet unnecessary. If every message matters, the application must design acknowledgments, timeouts, and retries, or choose a protocol that provides appropriate reliability.

### 4.2. Out-of-Order or Duplicate Datagrams

UDP makes no ordering promises. Datagrams may take different routes or experience different delays; an application may receive a newer datagram before an older one. The network or application-layer retry logic can also cause the same message to appear multiple times.

If ordering matters, the payload can include a sequence number or timestamp. If the application must deduplicate messages, it needs a message identifier and a retention window for processed IDs. A timestamp alone is not always sufficient to detect duplicates, especially when the two machines' clocks are not synchronized.

### 4.3. Datagram Truncation Due to Too-Small Receive Buffer

A single UDP receive call uses a single buffer. If the datagram is larger than the buffer, the excess data may be discarded; the next `recvfrom()` receives the next datagram, rather than reading the remainder of the previous one.

For example, a host sends a 1,400-byte datagram, but the receiving application only allocates a 512-byte buffer. The application may see only 512 bytes and lose the rest. How the API signals truncation depends on the OS and receive function: some APIs provide specific flags or error codes, while others return the length of the copied portion. Read the documentation for the API you are using and size the buffer to fit the maximum datagram the application accepts.

Do not process the received portion as a complete message if the API reports that the datagram was truncated. Discard that datagram or handle it according to a format that detects missing data.

### 4.4. Empty Datagrams

UDP allows a payload of length 0. An empty datagram still has a UDP header and is a valid message at the transport layer. If a receive API returns length 0 for a UDP socket, it may represent an empty datagram.

This differs from TCP: on a TCP socket, `recv()` returning 0 typically indicates the peer performed an orderly stream close and no more bytes remain to read. Do not apply the same interpretation to UDP. A UDP application must decide what an empty datagram means in its own protocol.

### 4.5. Full Receive Queue

If datagrams arrive faster than the application reads them, the socket queue can fill up. The kernel may then drop newly arriving datagrams. Increasing the receive buffer size can help absorb short bursts of traffic, but it does not solve persistent slow processing by the application.

When necessary, the application should read data promptly, avoid heavy processing directly on the receive thread, measure dropped datagrams, and regulate the sending rate. You must distinguish datagram loss on the network path from drops caused by the receive queue on the destination host.

## 5. Datagram Size, MTU, and IP Fragmentation

UDP boundaries are preserved across the IP layer, yet datagrams must still be transmitted over links with size limits. **MTU** is the maximum IP packet size that can traverse a link according to that link's configuration. If a UDP datagram is too large for the path's MTU, the IP packet may need to be fragmented or be dropped.

UDP does not split a payload into smaller numbered pieces and reassemble them at the UDP layer. If IP fragments a packet containing a UDP datagram, splitting and reassembly are IP's responsibility. The receiver passes the datagram up to UDP only after receiving and fully reassembling the IP packet. If one fragment is missing, the entire IP packet cannot be reassembled and that UDP datagram is not delivered to the application.

### Example with a 1500-Byte Ethernet MTU

Suppose the path has a 1500-byte MTU, no IPv6 extension headers or IPv4 options, and we want the IP packet not to be fragmented:

| Component | IPv4 | IPv6 |
|---|---:|---:|
| Link MTU | 1500 bytes | 1500 bytes |
| Basic IP header | 20 bytes | 40 bytes |
| UDP header | 8 bytes | 8 bytes |
| Maximum UDP payload per example | 1472 bytes | 1452 bytes |

This is an illustrative calculation for a simple path. VPNs, tunnels, extension headers, IP options, or links with lower MTUs can reduce the safe payload size. The maximum datagram size an OS accepts also does not mean that datagram is suitable for every network path.

### Path MTU Discovery

The MTU of individual links along a path can vary. **Path MTU** is the smallest MTU along the path from source to destination. Path MTU Discovery helps the sender find an appropriate packet size. For IPv4, packets with the DF (Don't Fragment) flag may be dropped by a router if they exceed the MTU, and the source may receive an ICMP message indicating a size reduction is needed. For IPv6, routers do not fragment packets; the source node must adjust the size or perform fragmentation per IPv6 rules.

In practice, a UDP application should prefer sending datagrams small enough to avoid IP fragmentation along the path. If an application must transfer a large block of data, it can split the data into small application datagrams, each carrying a message ID, part sequence number, total part count, and integrity check. The receiver reassembles after verifying all parts are present. This approach still requires timeouts, memory limits, and an eviction policy for incomplete messages.

Do not assume that splitting a large payload into multiple datagrams is enough to provide reliability. Pieces can still be lost, arrive out of order, or be duplicated. If the problem requires reliable data transfer and congestion control, consider TCP or an appropriate protocol like QUIC instead of building an entire transport mechanism yourself.

## 6. Designing Message Formats at the Application Layer

UDP provides datagram boundaries; the application decides the meaning of the payload. A message format might start with a small application header, for example:

```text
+----------------+----------------+----------------+------------------+
| Message ID     | Sequence       | Payload length | Payload          |
| 32 bits        | 32 bits        | 16 bits        | N bytes          |
+----------------+----------------+----------------+------------------+
```

This is only an illustrative example. A production protocol needs to define byte order, format version, size limits, invalid-field handling, and authentication mechanisms if needed.

Some common design decisions:

- **Identification:** use a message ID to identify messages and detect duplicates when necessary.
- **Ordering:** use a sequence number if datagrams need to be ordered; specify how to handle missing sequence numbers.
- **Expiration:** set timeouts to discard stale data or incomplete reassembled messages.
- **Size:** set a payload limit smaller than what would trigger fragmentation in the target environment.
- **Acknowledgment:** add ACKs and retries only when business requirements demand them; define retry counts, wait intervals, and stop conditions.
- **Rate control:** avoid sending faster than the network or receiver can handle; UDP does not provide built-in congestion control.
- **Security:** the UDP checksum does not replace cryptographic authentication or encryption. Use designed and verified security mechanisms when data requires integrity against intentional tampering or confidentiality.

If an application adds ACKs, retransmissions, sequence numbers, flow control, and congestion control, it is rebuilding many functions normally found in a transport protocol. This should be weighed carefully because timeouts, duplicates, congestion, and security are very easy to get wrong. Prefer standard protocols already suited to the problem whenever possible.

## 7. Observing Datagrams with Wireshark

Wireshark helps verify what kind of packets an application is sending, their sizes, and whether there are signs of fragmentation. Capture on the right interface, then use the following display filters:

| Display filter | Purpose |
|---|---|
| `udp` | Display packets containing UDP |
| `udp.port == 9999` | Filter datagrams with source or destination port 9999 |
| `udp.srcport == 9999` | Filter by UDP source port |
| `udp.dstport == 9999` | Filter by UDP destination port |
| `udp.length > 1200` | Find UDP datagrams with a Length field greater than 1200 bytes |
| `ip.flags.mf == 1` | Find IPv4 fragments with the More Fragments flag set |
| `ip.frag_offset > 0` | Find IPv4 fragments with an offset greater than 0 |

When inspecting a UDP packet's details, check:

1. Whether the source and destination IP addresses match the test hosts.
2. Whether the source and destination ports match the expected sockets.
3. Whether the UDP Length field matches the 8-byte header plus payload.
4. Whether the payload matches the expected application format and size.
5. Whether there are signs of IPv4 fragments or MTU-related ICMP messages.

A capture at the sending host only proves the packet appeared at that capture point. To determine whether the datagram reached the receiving host, capture at both ends if possible. If the datagram appears at the sender but not the receiver, check the network path, ACLs/firewalls, NAT, routes, and capture point. If the datagram appears at the receiver but the application does not process it, check the bind address, port, buffer size, socket queue, and application logic.

## 8. Hands-On Exercises

### Exercise 1: Confirm Datagram Boundaries

Run the Python example in Section 2 on your local machine. Send three separate payloads and observe three receives. Then send a single payload containing the string `Xin chào bạn`; compare the number of receives and payload contents. Explain why the number of send calls determines the number of datagrams created in the example.

### Exercise 2: Observe an Empty Datagram

Try sending `b""` with `sendto()` and see what the receiver returns. Confirm that the application still receives a datagram even though the payload length is 0. Note how your program distinguishes an empty datagram from the case where no data has arrived.

### Exercise 3: Test a Small Buffer

Modify the receiver to use a buffer smaller than the sent payload, such as receiving 64 bytes while the sender transmits a 200-byte datagram. Observe the API behavior on your operating system and find how to detect that a datagram was truncated. Do not try to read the remainder on the next receive call because it does not exist as a continuation of the old datagram.

### Exercise 4: Inspect Size and Fragmentation

Send datagrams of increasing size in a lab environment you control. Use Wireshark to observe UDP Length, IP packet size, and fragment indicators. If you have a VPN or tunnel, compare results with the tunnel enabled and disabled in an authorized environment. Do not send high traffic volumes to servers or networks you do not manage.

### Exercise 5: Distinguish Packet Loss from Application Errors

Capture the same UDP flow on both hosts. If a datagram is present at the sender but missing at the receiver, check the network and firewall. If the datagram arrives at the receiver but the application fails to read it, check whether the socket is bound to the right IP/port, whether the buffer is large enough, and whether the application drains the queue in time.

## 9. Common Misconceptions

- **"UDP preserves boundaries so it does not lose data."** Datagram boundaries are preserved when a datagram is delivered, but UDP does not guarantee delivery.
- **"Another `recvfrom()` call can read the remainder of a datagram next time."** With standard datagram sockets, a receive reads at most one datagram; the truncated portion does not become a continuation for the next receive.
- **"UDP always receives in the exact order sent."** UDP does not guarantee order. The application must sort data itself if needed.
- **"`sendto()` succeeding means the destination received it."** It only indicates the send operation was accepted by the local OS; UDP has no built-in ACK.
- **"An empty datagram means the connection closed."** An empty UDP datagram is a valid message. A return value of 0 on a TCP socket typically indicates EOF, but that interpretation should not be applied to UDP.
- **"UDP automatically splits large messages into pieces for the application to reassemble."** UDP has no application-layer message fragmentation mechanism. IP can fragment packets, while splitting/reassembling large messages requires the application to design its own protocol or use a suitable protocol.
- **"The UDP checksum protects data from all tampering."** The checksum primarily detects transmission errors; it provides no cryptographic authentication or protection against intentional modification.

## 10. Mastery Check

Before moving on to more advanced topics, answer these yourself:

- [ ] Why is UDP called a datagram-oriented protocol?
- [ ] What data unit does one successful `sendto()` call typically produce?
- [ ] Why do three UDP sends not automatically become one byte stream at the receiver?
- [ ] What happens if a datagram is larger than the receive buffer?
- [ ] Why is a UDP datagram with an empty payload still valid?
- [ ] Does UDP guarantee ordering, delivery, or deduplication?
- [ ] Why can IP fragmentation cause the loss of an entire UDP datagram?
- [ ] Which fields in an application payload can help with ordering, duplicate detection, and reassembling parts?
- [ ] How do you distinguish a packet not reaching the receiving host from an application failing to read the socket?

You have mastered this topic when you can clearly explain two things: UDP preserves the boundaries of each datagram for the application, whereas whether datagrams arrive, arrive in order, and are processed successfully depends on the network and application logic.

## Key Terms

| Term | Meaning |
|---|---|
| Datagram | Independent data unit transported by UDP |
| Payload | Application data following the UDP header |
| Message boundary | Boundary separating one message from the next |
| Datagram truncation | Situation where a payload is cut off because the receive buffer is too small |
| Receive buffer | Buffer provided by the application to receive data |
| Path MTU | Smallest MTU along the path from source to destination |
| IP fragmentation | Splitting an IP packet into fragments for transmission across a link with a size limit |
| Sequence number | Application-level sequence number used to order or detect missing datagrams |
| Message ID | Identifier for a message to detect duplicates or reassemble parts |
