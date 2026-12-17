# Every Datagram Is an Independent Message

UDP is a message-oriented transport protocol. Every time an application sends data through a UDP socket, it creates a distinct **datagram**. On the receiving side, each read retrieves at most one datagram; separate sends are not coalesced TCP-style into a continuous byte stream.

This characteristic makes UDP well suited for short, independent messages such as DNS queries, telemetry data, game state, or real-time voice packets. However, preserving datagram boundaries does not mean a datagram is guaranteed to arrive, arrive in order, or arrive only once. UDP does not automatically retransmit, reorder, or deduplicate for the application.

## 1. Datagrams Are the Data Unit of UDP

When an application calls `sendto()` on a UDP socket, the operating system builds a UDP datagram containing the payload provided by the application. The UDP header contains source port, destination port, length, and checksum. IP encapsulates the datagram to deliver it to the destination address.

On the receiving side, UDP delivers each datagram to the matching socket based on protocol, address, and port. The application uses `recvfrom()` or `recvmsg()` to retrieve a single datagram along with sender information.

```mermaid
flowchart LR
    A[Sending application] -->|sendto: message A| B[UDP datagram A]
    A -->|sendto: message B| C[UDP datagram B]
    B --> D[IP and network]
    C --> D
    D --> E[UDP on receiving host]
    E -->|recvfrom call 1| F[Message A or B]
    E -->|recvfrom call 2| G[Remaining datagram]
```

Each datagram is independent of every other datagram. If the sender sends `A` and then `B`, the receiver might receive `A` then `B`, but it could also receive `B` then `A`, only one of the two, or neither. UDP has no sequence number for the transport layer to reorder messages automatically.

## 2. How Does UDP Preserve Datagram Boundaries?

Suppose the sender calls:

```python
sock.sendto(b"HELLO", peer)
sock.sendto(b"WORLD", peer)
sock.sendto(b"!", peer)
```

These are three independent datagrams. If the receiver has a large enough buffer, valid reads will be:

```text
recvfrom(...) -> b"HELLO"
recvfrom(...) -> b"WORLD"
recvfrom(...) -> b"!"
```

If the datagrams arrive in a different order, the receiver might read `WORLD`, `HELLO`, then `!`. Each read still returns a single distinct datagram; UDP does not concatenate them into `b"HELLOWORLD!"` like a TCP byte stream.

| At the Sender | At the Receiver |
| --- | --- |
| One send creates one datagram | One receive retrieves at most one datagram |
| Multiple sends create multiple separate datagrams | Datagrams can arrive in a different order |
| Payload can be empty | An empty datagram is still a valid datagram |
| No UDP-defined message boundaries inside the payload | If one datagram contains multiple application records, the application parses those records itself |

Datagram boundaries do not equal business message boundaries in every protocol. An application can pack multiple small records inside a single datagram, or split a large message across multiple datagrams carrying an ID and part index. In those cases, rules inside the payload remain defined by the application.

## 3. One `recvfrom` Retrieves Only One Datagram

Unlike TCP, a `recvfrom()` call on UDP does not continue reading the remainder of the same datagram on the next call. It dequeues at most one datagram from the receive queue.

If the receive buffer is smaller than the incoming datagram, the data exceeding the buffer is typically truncated and cannot be retrieved by a subsequent `recvfrom()` call. The next read retrieves the next waiting datagram (if any), not the remainder of the previous datagram.

Example:

```text
Incoming datagram:  1,200 bytes
recvfrom(512): returns first 512 bytes; remainder is discarded
recvfrom(512): reads the next datagram, if any
```

Therefore, the application needs to choose a receive buffer large enough for the datagram sizes permitted by the protocol. With APIs supporting `recvmsg()`, the `MSG_TRUNC` flag can help detect when a datagram was truncated; details and support depend on the OS/API.

Python example on systems supporting `recvmsg()`:

```python
import socket

data, ancillary, flags, peer = sock.recvmsg(2048)
if flags & socket.MSG_TRUNC:
    print("Datagram was truncated")
else:
    process_datagram(data, peer)
```

If the application uses `recvfrom()`, standard Python APIs return the payload and peer address without providing the same `MSG_TRUNC` check as `recvmsg()`. Use an appropriately sized buffer and select an API capable of reporting truncation when accurate detection is required.

## 4. Empty Datagrams Differ from TCP EOF

UDP permits sending datagrams with a 0-byte payload. When an application receives an empty datagram, `recvfrom()` can return `b""` along with the sender's address. This is a valid UDP message, not a signal that the peer closed the connection.

In TCP, `recv()` returning `b""` typically indicates the peer performed an orderly close of its sending direction and the byte stream reached EOF. UDP has no transport connection to close in that manner, so an empty payload cannot be treated as an EOF signal by default.

If a UDP protocol needs a termination message, the application must define a dedicated message type or control field, such as `type=END`.

## 5. Python UDP Client and Server Example

Server binds to UDP port `9001`, receives each datagram, and replies to the exact peer that sent it:

```python
import socket

with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as server:
    server.bind(("0.0.0.0", 9001))
    print("UDP server listening on port 9001")

    while True:
        data, peer = server.recvfrom(65535)
        print("Received", len(data), "bytes from", peer)
        server.sendto(b"ACK: " + data, peer)
```

Client sends two separate datagrams:

```python
import socket

server = ("127.0.0.1", 9001)

with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as client:
    client.settimeout(2)
    client.sendto(b"first message", server)
    client.sendto(b"second message", server)

    for _ in range(2):
        reply, peer = client.recvfrom(65535)
        print("Reply from", peer, ":", reply)
```

Each `sendto()` in the example creates one datagram. The server processes each datagram inside a `recvfrom()` loop. The client receives two replies, though in real applications you should not assume reply order always matches send order if multiple requests are processed concurrently. To correlate replies with requests, include a request ID in the payload.

## 6. UDP Does Not Guarantee Delivery, Ordering, or Deduplication

UDP provides a minimal datagram service. The following properties are not guaranteed by basic UDP:

- **Delivery:** datagrams can be lost due to full queues, link errors, firewalls, or intermediate devices.
- **Ordering:** a datagram sent later can be received before one sent earlier.
- **Duplicate suppression:** the receiver can receive the same content or message multiple times, such as from sender retries or network packet duplication.
- **Retransmission:** UDP does not automatically resend lost datagrams.
- **Flow control and congestion control:** basic UDP has no rate-control mechanisms equivalent to TCP.

The application must decide whether acknowledgment, retries, reordering, or deduplication are needed. For real-time voice, dropping some packets may be acceptable to keep latency low. For a transaction requiring reliable delivery, the application must design ACKs, timeouts, retries, and duplicate-execution prevention, or choose a higher-layer protocol that provides those features.

## 7. When an Application Needs Multiple Datagrams to Form a Large Message

A UDP datagram is an independent unit, yet an application can still split a large message across multiple datagrams. When doing so, the application protocol must add metadata so the receiver knows how to reassemble and detect missing parts.

An application header may include:

| Field | Purpose |
| --- | --- |
| Message ID | Identifies the large message |
| Fragment index | Position of the datagram within the message |
| Fragment count or total length | Total number of parts or expected total length |
| Sequence number | Orders datagrams at the application level |
| Application checksum/hash | Detects misassembled or incomplete data |

For example, message `M42` split into three datagrams:

```text
M42, part=0/3, payload="A..."
M42, part=1/3, payload="B..."
M42, part=2/3, payload="C..."
```

The receiver might receive part 2 before part 0. It needs a temporary buffer, sorting by index, and reassembly only once all parts have arrived. If a part does not arrive before a deadline, the application must decide whether to discard the entire message, request retransmission of the missing part, or accept incomplete data.

Splitting datagrams at the application layer gives control over size and per-part recovery. You should not send very large datagrams and rely on IP fragmentation as an application-layer fragmentation mechanism.

## 8. Datagram Size, MTU, and IP Fragmentation

The UDP header is 8 bytes long. A UDP datagram is encapsulated inside an IP packet; UDP payload size must account for both the UDP header and the IP header when compared against the path MTU.

With a 1500-byte Ethernet MTU, assuming an IPv4 header without options:

\[
\text{Max unfragmented UDP payload} = 1500 - 20 - 8 = 1472\text{ bytes}
\]

With IPv6 without extension headers:

\[
\text{Max UDP payload in a 1500-byte packet} = 1500 - 40 - 8 = 1452\text{ bytes}
\]

These are examples based on a 1500-byte MTU, not universal limits for every path. If a VPN or tunnel adds headers, PMTU can be smaller. If a datagram exceeds PMTU, IPv4 may fragment depending on the DF flag and PMTUD; IPv6 routers do not fragment packets, so the source must adjust size based on ICMPv6 Packet Too Big.

If IP has to fragment a UDP datagram, the receiver only delivers the datagram to UDP after all fragments are fully reassembled. Losing one fragment prevents the entire datagram from being reassembled and causes it to be discarded. Therefore, fragmentation increases the risk of losing the whole message and should generally be avoided.

For standard IPv6, the minimum link MTU is 1280 bytes. Without extension headers, the UDP payload corresponding to a 1280-byte packet is `1280 - 40 - 8 = 1232` bytes. This is the calculation for a packet of that size; applications should still use PMTUD/PLPMTUD or choose size limits suited to the actual path.

## 9. Oversized Datagram Send Errors and PMTU

If a datagram cannot be sent over an interface or exceeds allowed limits, `sendto()` can fail with an error such as `EMSGSIZE`. If the datagram is sent but exceeds the MTU at an intermediate hop, the packet may be fragmented or dropped depending on IPv4/IPv6 and configuration.

Common symptoms:

- Small datagrams work while large datagrams are lost.
- The application sees timeouts whenever payloads exceed a certain size.
- The issue only appears when a VPN is enabled or traffic traverses a tunnel.
- Packet captures show IPv4 fragments or ICMP Fragmentation Needed / IPv6 Packet Too Big.

Troubleshooting steps:

1. Check the MTU of local interfaces and virtual interfaces.
2. Determine the PMTU of the path to the peer, especially over VPNs/tunnels.
3. Reduce UDP payload size to avoid IP fragmentation.
4. For large messages, split them into application datagrams with IDs/indices and a recovery policy.
5. Allow necessary ICMP messages so PMTUD can function.

## 10. Connected UDP Sockets Still Preserve Datagram Boundaries

An application can call `connect()` on a UDP socket to set a default peer. This allows using `send()`/`recv()` instead of `sendto()`/`recvfrom()` in some APIs and typically restricts received packets to the selected peer.

However, `connect()` on UDP does not perform a TCP three-way handshake, does not add reliability, and does not turn UDP into a byte stream. Each send still creates one datagram; each receive still retrieves one datagram. The OS may filter datagrams from other peers and surface some asynchronous errors depending on the platform, but there is no default delivery acknowledgment.

## 11. Observing Datagram Boundaries with Wireshark and `tcpdump`

In a packet capture, each UDP datagram is typically displayed as a separate UDP packet. Useful fields include IP addresses, source/destination ports, UDP length, and payload.

Wireshark display filters:

```text
# All UDP packets
udp

# A specific UDP port
udp.port == 9001

# Datagrams with payload longer than 100 bytes
udp.length > 108

# IPv4 fragments
ip.flags.mf == 1 || ip.frag_offset > 0
```

`udp.length` includes the 8-byte UDP header, so `udp.length > 108` corresponds to payloads larger than 100 bytes when headers are valid. IPv4 fragments do not always carry the UDP header; typically only the first fragment contains the header for Wireshark to identify UDP ports.

On Linux:

```bash
# Capture UDP traffic on port 9001
sudo tcpdump -nn -i any 'udp port 9001'

# Save capture to inspect payload and datagram boundaries in Wireshark
sudo tcpdump -nn -i any 'udp port 9001' -w udp-messages.pcap
```

Packet captures show which capture point a datagram passed through. If a datagram is not seen at the receiver, check captures on the sender, receiver, and intermediate network hops to determine where it was lost. Counting packets at a single point does not prove the application read all datagrams from the socket.

## 12. Common Application Bugs

| Bug | Consequence | Fix |
| --- | --- | --- |
| Receive buffer smaller than datagram | Payload truncated, excess lost | Choose a large enough buffer or use an API reporting truncation |
| Treating empty datagram as EOF | Application prematurely stops receiving | Handle empty payload as a valid message if the protocol allows |
| Assuming datagrams arrive in order | Corrupted state assembly on packet reordering | Add sequence numbers and a reorder buffer if needed |
| Not handling duplicates | A request may be executed multiple times | Use message IDs, deduplication window, or idempotency keys |
| Unbounded retries | Generates load and network congestion | Configure timeouts, retry budgets, backoff, and rate limits |
| Sending oversized datagrams | Fragmentation or packet loss | Bound to PMTU and fragment at the application layer |
| Assuming UDP has flow/congestion control | Can overload receiver or network | Design pacing, rate control, and congestion response in the application/higher protocol |

## 13. When Are Independent Datagrams an Advantage?

UDP fits when each message can be handled individually and the application controls the impact of loss or reordering:

- DNS queries are typically single independent datagrams; clients can retry or fall back to TCP per DNS rules when needed.
- Game state or telemetry can prioritize the freshest update over waiting for an old lost packet.
- Real-time audio/video can skip late packets to keep latency low, depending on codecs and loss-concealment mechanisms.
- Protocols like QUIC build reliable streams, security, and congestion control above UDP when those capabilities are needed.

If an application needs every message delivered in order, exactly once, with acknowledgments, basic UDP does not provide those properties out of the box. You must design an application-layer protocol or choose a more suitable transport/protocol.

## 14. Key Takeaways

- Each UDP send produces one independent datagram; each receive retrieves at most one datagram.
- UDP preserves datagram boundaries but does not guarantee delivery, ordering, or deduplication.
- A receive buffer smaller than the datagram can truncate the payload; the remainder is not readable in the next `recvfrom()` call.
- A 0-byte payload datagram is valid and is not equivalent to TCP EOF.
- If a large message is split into multiple datagrams, the application needs IDs, sequence/indices, timeouts, and reassembly/recovery policies.
- Datagrams exceeding PMTU can be fragmented or dropped; losing one fragment loses the entire datagram.
- A UDP socket calling `connect()` remains a datagram socket and does not perform a TCP handshake.
- When diagnosing issues, combine application `sendto()`/`recvfrom()`, UDP length, packet captures, PMTU, and message-processing logs.
