# The SYN, ACK, FIN, and RST Flags

TCP is a connection-oriented protocol. In every TCP segment, the header contains control bits so both endpoints can establish a connection, acknowledge data, close a connection, or abort a connection experiencing issues. The four most frequently encountered flags when reading packet captures are **SYN, ACK, FIN, and RST**.

Reading these flags correctly helps you understand what stage a connection is in, distinguish normal connection teardown from a reset, and explain errors such as `connection refused`, timeouts, or abruptly dropped connections. Flags must be read together with sequence numbers, acknowledgment numbers, IP addresses, ports, and TCP state; a single bit is usually insufficient to conclude the root cause.

## 1. Position of the Flags in the TCP Header

The TCP header has a minimum length of 20 bytes and can be longer when options are present. In addition to source/destination ports, the header contains sequence number, acknowledgment number, header length, control flags, receive window, checksum, and urgent pointer.

```text
  0                   1                   2                   3
  0 1 2 3 4 5 6 7 8 9 0 1 2 3 4 5 6 7 8 9 0 1 2 3 4 5 6 7 8 9 0 1
 +-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+
 |          Source Port          |       Destination Port        |
 +-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+
 |                        Sequence Number                        |
 +-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+
 |                    Acknowledgment Number                      |
 +-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+
 | Data  | Reserved | Flags       |           Window              |
 | Offset|           |             |                               |
 +-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+
 |           Checksum            |         Urgent Pointer        |
 +-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+
 |                    Options (if present)                       |
 +-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+
```

The diagram above is conceptual and does not show the exact bit subdivision of every TCP specification revision. In the modern TCP header, the basic control flags include NS, CWR, ECE, URG, ACK, PSH, RST, SYN, and FIN. This lesson focuses on the four most critical flags during connection establishment and termination.

| Flag | Full name | Primary role |
| --- | --- | --- |
| SYN | Synchronize | Synchronizes sequence numbers when initiating a connection |
| ACK | Acknowledgment | Indicates that the acknowledgment number is valid and used to confirm received bytes |
| FIN | Finish | Signals that the sender has finished sending its data and wants to close the sending direction |
| RST | Reset | Aborts or rejects a connection/segment according to TCP state |

In Wireshark, a segment can carry multiple flags simultaneously. For example, `SYN, ACK` is a segment that both synchronizes the sender's sequence number and acknowledges the peer's SYN. Therefore, do not treat these four flags as four mutually exclusive states.

## 2. SYN: Starting a Connection and Synchronizing Sequence Numbers

When a client wants to open a TCP connection to a server, it sends a segment with the **SYN** flag. This segment carries the client's Initial Sequence Number (ISN). Both endpoints use sequence numbers to number bytes in the data stream, detect missing or duplicate data, and reassemble bytes in the proper order.

SYN consumes one sequence number position. Thus, if the client sends `SYN` with sequence number `1000`, the server typically acknowledges it with acknowledgment number `1001`. The ACK number indicates the next byte the sender is expecting to receive.

### Three-Way Handshake

Normal TCP connection establishment consists of three steps:

```mermaid
sequenceDiagram
    participant C as Client
    participant S as Server
    C->>S: SYN, Seq=x
    S->>C: SYN-ACK, Seq=y, Ack=x+1
    C->>S: ACK, Seq=x+1, Ack=y+1
    Note over C,S: Connection established
```

1. The client sends `SYN` with sequence number `x` to request opening a connection.
2. The server replies with `SYN-ACK`: `SYN` carries the server's initial sequence number `y`; `ACK` confirms receipt of the client's SYN with `Ack=x+1`.
3. The client sends `ACK` confirming the server's SYN with `Ack=y+1`. Once the handshake completes, both sides can exchange data.

Concrete numeric example:

| Direction | Flags | Sequence number | Acknowledgment number |
| --- | --- | ---: | ---: |
| Client → Server | SYN | 1000 | Not yet meaningful |
| Server → Client | SYN, ACK | 5000 | 1001 |
| Client → Server | ACK | 1001 | 5001 |

Real sequence numbers are normally initialized with unpredictable values and do not necessarily start from 0 or 1. The numbers above merely illustrate the rule of incrementing by one after SYN.

If the server has no service listening at the destination port, the operating system typically returns `RST` or `RST-ACK` instead of `SYN-ACK`. If the SYN or its reply is lost or filtered, the client may retransmit SYN and eventually time out. Therefore, the difference between an RST and receiving no response is an important diagnostic clue.

## 3. ACK: Confirming Received Bytes

**ACK** stands for Acknowledgment. When the ACK flag is set, the acknowledgment number field in the header is valid. This value normally indicates the sequence number of the next byte the ACK sender expects.

Suppose the client has sent bytes with sequence numbers from `1001` to `1100`. If the server returns `ACK=1101`, it means the server has contiguously received data up to byte `1100` and is expecting byte `1101` next.

```text
Client sends:  Seq=1001, Len=100  (bytes 1001..1100)
Server replies: ACK=1101
               ^ next expected byte
```

TCP normally uses **cumulative acknowledgment**: an ACK confirms a contiguous range of received bytes. If a piece of data is missing, the receiver may continue ACKing the first missing byte value even if subsequent bytes have arrived. Some systems also support Selective Acknowledgment (SACK) to report out-of-order data blocks that have been received.

ACK does not mean the remote application has read or processed the data. It confirms that the receiving TCP stack has accepted the data according to protocol rules. An application needing to know whether a business operation succeeded requires an application-layer response, such as an HTTP response or a separate confirmation message.

ACK can be sent in its own segment or piggybacked with data and other flags. After a connection is established, most TCP segments carry the ACK flag. A standalone ACK packet does not necessarily carry application data.

## 4. FIN: Closing One Direction of a Connection

**FIN** signals that the sender has no more data to send in that direction. FIN is part of an orderly TCP connection teardown. Like SYN, FIN consumes one sequence number position.

TCP is a full-duplex protocol: each direction of data transmission can be closed independently. When one side sends FIN, the other side can still continue sending data in the reverse direction. This is called a **half-close**.

### Normal Connection Teardown Process

A normal connection close typically involves a four-step FIN/ACK exchange:

```mermaid
sequenceDiagram
    participant A as Active closer
    participant B as Passive peer
    A->>B: FIN, ACK
    B->>A: ACK
    Note over B: Can continue sending data
    B->>A: FIN, ACK
    A->>B: ACK
    Note over A,B: Connection teardown complete
```

1. Side A sends `FIN` to indicate it has finished sending data in direction A → B.
2. Side B sends `ACK` confirming FIN. Side B can continue sending data in direction B → A.
3. When B also finishes sending data, B sends `FIN`.
4. A sends the final `ACK` to confirm B's FIN.

In practice, ACKs may be combined with data or the reverse direction's FIN, so packet captures do not always show four completely separate segments. What matters is that each direction is acknowledged and terminated according to TCP state.

After sending the final ACK in a normal active close, that side enters the `TIME_WAIT` state for a period of time. TIME_WAIT allows old segments lingering in the network to expire and enables retransmission of the final ACK if FIN is resent. Therefore, seeing sockets in TIME_WAIT does not automatically mean connections are leaking or the application is buggy.

## 5. RST: Resetting a Connection Immediately

**RST (Reset)** is used when TCP needs to abort a connection or reject a segment that does not fit the current state. Unlike FIN, RST does not perform an orderly close and does not guarantee that pending data is fully received by the application.

Some common scenarios:

- A client sends SYN to a TCP port with no listening process; the destination host may return `RST-ACK` to refuse the connection.
- An endpoint receives a segment belonging to a connection that no longer exists or does not match the TCP state; the operating system may respond with RST according to protocol rules.
- An application or operating system closes a socket abortively, which can cause the peer to receive RST.
- A firewall or middlebox may actively emit RST to reject or tear down a flow, depending on policy and configuration.

Upon receiving a valid RST, TCP tears down the connection state rather than continuing with a FIN close. The application typically receives a corresponding error, such as `Connection reset by peer` or `ECONNRESET`.

An RST does not by itself prove the server application actively closed the connection. RST can be generated by the kernel, by the application through socket behavior, or by an intermediate device. To locate the source, inspect the MAC address at the capture hop, TTL/Hop Limit, capture location, and socket states on both endpoints if you have access.

## 6. Distinguishing Common Flag Combinations

| Flag combination | Common meaning | Initial interpretation |
| --- | --- | --- |
| `SYN` | Request to start a connection | An endpoint is actively opening a connection |
| `SYN, ACK` | Agree to handshake and acknowledge peer's SYN | Normal server response to SYN |
| `ACK` | Acknowledge received data or control | Common in established connections |
| `FIN, ACK` | Close sending direction while acknowledging received data/control | One side starts or continues an orderly close |
| `RST` | Reset connection | Connection aborted or segment rejected |
| `RST, ACK` | Reset with contextual acknowledgment | Often seen when rejecting a SYN or unexpected segment |
| `PSH, ACK` | Data sent with Push flag | Not an application message boundary |

`PSH` and `URG` do not replace SYN, ACK, FIN, or RST. PSH relates to delivering received data to the application sooner depending on implementation; it does not mark message boundaries. URG indicates that the urgent pointer field is meaningful, though urgent data is rarely used in modern applications.

ECN flags such as `ECE` and `CWR` support explicit congestion notification. They may appear in SYN and other segments depending on how both endpoints negotiate ECN. When reading modern captures, do not assume every flag bit outside the main four flags is anomalous.

## 7. Reading a Connection in a Packet Capture

Suppose Wireshark displays a TCP session as follows:

```text
No.  Source             Destination        Flags       Seq      Ack
1    192.0.2.10:53000   198.51.100.20:443   SYN         1000     0
2    198.51.100.20:443  192.0.2.10:53000   SYN, ACK    5000     1001
3    192.0.2.10:53000   198.51.100.20:443   ACK         1001     5001
4    192.0.2.10:53000   198.51.100.20:443   ACK, PSH    1001     5001
5    198.51.100.20:443  192.0.2.10:53000   ACK         5001     1201
6    192.0.2.10:53000   198.51.100.20:443   FIN, ACK    1201     5001
7    198.51.100.20:443  192.0.2.10:53000   ACK         5001     1202
8    198.51.100.20:443  192.0.2.10:53000   FIN, ACK    5001     1202
9    192.0.2.10:53000   198.51.100.20:443   ACK         1202     5002
```

Interpretation:

1. Segment 1 initiates the handshake with the client's SYN.
2. Segment 2 is the server's SYN-ACK; ACK `1001` acknowledges the client's SYN.
3. Segment 3 completes the handshake.
4. Segment 4 carries data from the client; the example assumes a 200-byte payload.
5. Segment 5 acknowledges the next expected byte as `1201`.
6. The client sends FIN in segment 6. FIN consumes one sequence number, so the server acknowledges it with ACK `1202`.
7. The server sends FIN in segment 8 after finishing its data direction.
8. The client acknowledges FIN with ACK `5002`.

This is a simplified example for learning how to read flags and sequence/ACK numbers. A real capture may include additional data, piggybacked ACKs, retransmissions, window updates, or other interleaved segments.

## 8. Using Wireshark and tcpdump to Filter TCP Flags

In Wireshark, you can use the following display filters:

```text
# Connection-opening SYN only, excluding SYN-ACK
tcp.flags.syn == 1 && tcp.flags.ack == 0

# SYN-ACK
tcp.flags.syn == 1 && tcp.flags.ack == 1

# FIN
tcp.flags.fin == 1

# RST
tcp.flags.reset == 1

# ACK set
tcp.flags.ack == 1
```

On Linux, `tcpdump` can display flags using short symbols:

```bash
# Capture TCP traffic to or from port 443
sudo tcpdump -nn -i any 'tcp port 443'

# View initial SYNs only (without ACK)
sudo tcpdump -nn -i any 'tcp[tcpflags] & (tcp-syn|tcp-ack) == tcp-syn'

# View segments with FIN or RST
sudo tcpdump -nn -i any 'tcp[tcpflags] & (tcp-fin|tcp-rst) != 0'
```

When analyzing a session, filter by `ip.addr`, `tcp.port`, or use Follow TCP Stream to group segments belonging to the same flow. Read both directions to see who sent SYN, who acknowledged, which side sent FIN or RST, and which packets were lost.

## 9. Using TCP Flags to Diagnose Incidents

| Observation in capture | Possibilities to check |
| --- | --- |
| SYN retransmitted multiple times, no SYN-ACK or RST | Packet or response is lost/filtered; target host unresponsive; routing or firewall issue |
| SYN immediately followed by RST-ACK | Port may have no listening service, or an intermediate device actively rejected it |
| Handshake completes then RST arrives | Endpoint or middlebox reset the connection; check application, socket, and security appliances |
| FIN then ACK, followed by data in reverse direction | May be a valid half-close; one side stopped sending while still receiving |
| FIN from one side, but no reverse FIN seen | Peer may still have data to send or the closing process is incomplete |
| FIN retransmitted | ACK for FIN may have been lost or peer is no longer responding |
| Multiple duplicate ACKs with the same value | Segment may be lost or arrived out of order; inspect fast retransmission and SACK |

Do not draw conclusions from a single packet. For instance, RST may originate from a firewall rather than the application; an unanswered SYN may be caused by ICMP/TCP filtering or a capture missing the return path. Correlate timestamps, sequence/ACK numbers, retransmissions, endpoint addresses, and application logs.

A practical workflow:

1. Filter by IP and port pair to isolate the flow under inspection.
2. Locate the initial SYN and check whether SYN-ACK and the final ACK complete the handshake.
3. Track sequence numbers, acknowledgment numbers, and retransmissions while data is exchanged.
4. Determine whether termination used FIN/ACK or RST; identify which endpoint emitted that segment.
5. Compare with application logs and socket states on the sending/receiving hosts.

## 10. Key Takeaways

- SYN initiates a connection and synchronizes sequence numbers; SYN consumes one sequence number position.
- ACK indicates that the acknowledgment number is valid; the ACK number is normally the next byte the sender is expecting.
- FIN closes one sending direction in an orderly manner; TCP supports half-close so the reverse direction can continue operating.
- RST aborts or rejects a connection immediately according to TCP state; it is not a faster FIN.
- A normal handshake uses SYN, SYN-ACK, ACK. Normal teardown exchanges FIN and ACK for each direction.
- A TCP ACK confirms that data has been received at the TCP layer; it does not prove the application processed it successfully.
- When reading packet captures, always examine flags alongside sequence/ACK numbers, direction, connection state, and stream context.