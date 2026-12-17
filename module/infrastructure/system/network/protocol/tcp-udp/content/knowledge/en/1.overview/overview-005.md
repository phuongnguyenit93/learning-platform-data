# Connections, Reliability, Ordering, and Message Boundaries

Both TCP and UDP are transport-layer protocols in the IP suite. They enable applications to send data between processes on different hosts using IP addresses and port numbers, yet they provide two different communication models. TCP establishes a logical connection and delivers a reliable, ordered byte stream. UDP sends independent datagrams, preserves each datagram's boundary, and minimizes the work the transport layer has to do.

Understanding these differences helps select the right protocol, design data formats, and identify root causes when connections are slow, drop data, or fail to receive responses.

After this lesson, you will be able to:

- Describe how TCP establishes, maintains, and closes a connection.
- Explain ACKs, sequence numbers, retransmission, flow control, and congestion control.
- Distinguish a TCP byte stream from UDP datagrams and understand the implications of message boundaries.
- Describe how applications use TCP and UDP sockets.
- Choose TCP or UDP based on requirements for reliability, ordering, latency, and packet loss tolerance.
- Read basic signs in `ss`, `netstat`, `tcpdump`, and Wireshark output to isolate issues.

## 1. Where Do TCP and UDP Sit in the Data Path?

Applications typically interact with sockets provided by the operating system. A socket allows an application to send or receive data over a transport protocol. TCP and UDP use port numbers to deliver data to the right process on the destination host; IP addresses route packets to the right host.

A simple mental model:

```text
Application A                      Application B
    |                                  ^
  socket                             socket
    |                                  ^
   TCP or UDP  ------------------>  TCP or UDP
    |                                  ^
    +------------- IP -----------------+
```

An IP address together with a port number identifies a communication endpoint. For a TCP connection, the OS distinguishes connections using a 4-tuple: source IP, source port, destination IP, and destination port. This allows a server to serve many simultaneous connections on a single listening port, such as HTTPS port 443.

## 2. TCP: Connections and Reliable Byte Streams

TCP (Transmission Control Protocol) provides a bidirectional byte stream between two endpoints. Before exchanging normal data, both sides establish connection state. During transmission, TCP numbers bytes, acknowledges received data, and retransmits lost portions when needed.

### 2.1. Three-Way Handshake

A TCP connection typically starts with a three-way handshake:

```mermaid
sequenceDiagram
    participant C as Client
    participant S as Server
    C->>S: SYN (request to open connection, initial sequence number)
    S->>C: SYN + ACK (accept and acknowledge SYN)
    C->>S: ACK (acknowledge server's SYN)
    Note over C,S: TCP connection established
    C->>S: Application data
```

1. The client sends `SYN` to request opening a connection and advertise its initial sequence number.
2. The server replies with `SYN-ACK`: accepting the request while acknowledging the client's SYN and sending the server's initial sequence number.
3. The client sends `ACK` to acknowledge the server's SYN. Both sides can begin exchanging data.

The handshake synchronizes state and sequence numbers between the two endpoints. It does not confirm that the server-side application is functioning properly, that a user is logged in, or that a TLS session has completed. Those belong to other layers or processing steps.

If the server does not respond to SYN, the client may retransmit SYN after a waiting interval. Causes could be that the server is not listening on that port, a firewall is blocking packets, the network path has an issue, or the destination host is unreachable. An `RST` packet usually indicates the connection was refused or reset; context and packet origin must be examined to draw conclusions.

### 2.2. Sequence Numbers, ACKs, and Retransmission

TCP numbers the bytes in the stream. The receiver sends ACKs to inform the sender how far data has been received contiguously. Standard ACKs are cumulative: an ACK carrying value N means the receiver is waiting for byte N next. Options like Selective Acknowledgment (SACK) can inform the sender of additional segments that arrived beyond that contiguous portion.

For example, the sender transmits bytes 1000–1499 and then 1500–1999. If the second segment arrives first or the first is lost, the receiver cannot yet pass the bytes past the gap to the application as a contiguous stream. ACKs and SACK info help the sender track progress; TCP can retransmit the missing segment. The receiver discards duplicates and reorders bytes before delivering the stream to the application.

TCP can detect bit errors using its checksum. If data is invalid or lost in transit, acknowledgment and retransmission recover the byte stream. Retransmission can be triggered by an expired timer or packet loss signals such as duplicate ACKs. Exact recovery behavior depends on the OS's TCP implementation.

Reliability here has a clear scope: TCP strives to deliver a complete, ordered byte stream to the application for as long as the connection remains active. A TCP ACK confirms that data reached the peer's TCP stack; it does not prove the application has read, processed, persisted to a database, or executed a transaction. If a connection drops after the client sends a request, the client may not know whether the server processed the request. For operations with side effects such as creating an order or charging payment, applications still need request identifiers, status checks, and safe retry handling (idempotency).

### 2.3. TCP Is a Byte Stream, Not a Message Stream

This is a crucial distinction in socket programming. TCP only guarantees byte order, not boundaries between application `send` calls. A single send can be read by the receiver across multiple calls; multiple sends can also be read together in one call.

Suppose an application sends two messages `HELLO` and `WORLD`. The receiver might read `HELLOWORLD`, or read `HE`, then `LLOW`, then `ORLD`. All these reads are valid because TCP only provides a continuous sequence of bytes.

Applications must define how to separate messages, commonly called framing. Common techniques:

- **Fixed length:** every record has the same byte count; the receiver reads that exact number of bytes.
- **Delimiter:** messages end with a special character or sequence, such as a trailing newline `\n`. Escaping rules are required if the payload can contain the delimiter.
- **Length prefix:** the start of the record contains the byte count of the following payload. The receiver reads the length field, then reads the declared number of bytes.

Example with a 4-byte length prefix:

```text
+----------------------+-----------------------------+
| Length: 00 00 00 05  | Payload: H E L L O          |
+----------------------+-----------------------------+
```

A socket read call can return fewer bytes than the application wants. Therefore, receiving code must keep reading until it has sufficient data, encounters an error, or the connection closes. Ignoring framing or assuming each read corresponds to one send can cause the application to merge messages erroneously, process incomplete data, or wait indefinitely.

### 2.4. Flow Control and Congestion Control

TCP has two sending-rate control mechanisms with distinct goals:

**Flow control** protects the receiver from buffer overflow. The receiver advertises a receive window (often written `rwnd`) indicating how many bytes it can still accept. If the receiving application reads slowly, the window can shrink; when the buffer is full, the receiver may advertise a window of 0. The sender must reduce or pause sending new data until it can resume.

**Congestion control** protects the network from overload. The sender maintains a congestion window (`cwnd`) and regulates the amount of unacknowledged data in flight on the network. When the path shows signs of congestion, such as packet loss or ECN signals, the TCP algorithm can reduce the sending rate; when the network runs smoothly, it gradually increases the sending rate according to the algorithm.

The amount of in-flight data TCP allows is typically bounded by the smaller of the receive window and the congestion window. Therefore:

- A small `rwnd` usually suggests the receiver or receiving application is not keeping up.
- A reduced `cwnd` is usually related to congestion conditions on the network path.
- Both can reduce throughput, so their causes must be distinguished before changing configuration.

Retransmissions recover lost data, but also consume time and bandwidth. A TCP connection may remain alive and eventually deliver all data while the application experiences increased latency due to waiting for ACKs or retransmissions.

### 2.5. Closing a Connection

TCP closes connections via a state-exchanging mechanism. One side sends `FIN` to indicate it has no more data to send in that direction; the other side acknowledges with `ACK`. When the other side also finishes its sending direction, it sends `FIN` and receives `ACK`. Because TCP is bidirectional, the two directions can close at different times.

`FIN` indicates an orderly shutdown. `RST` resets the connection abruptly, typically occurring when an endpoint refuses or cannot continue maintaining connection state. After closing, one side may remain in the `TIME_WAIT` state for a period to handle stale segments still on the network and assist with retransmitting the final ACK for FIN.

## 3. UDP: Lightweight, Connectionless Datagrams

UDP (User Datagram Protocol) sends data as independent datagrams. Each datagram has a UDP header and payload; the OS delivers individual datagrams to the receiving application. Datagram boundaries are preserved: one receive retrieves one datagram (or part of one if the receive buffer is too small, causing the remainder to be truncated depending on the API).

UDP performs no handshake before sending and does not inherently provide ACKs, retransmission, reordering, or duplicate suppression at the transport layer. A datagram may arrive, arrive late, arrive out of order, or not arrive at all. The application must decide whether to accept data loss or add acknowledgments, numbering, retransmission, or error correction.

UDP includes a checksum to detect corrupted data. However, the checksum is not a recovery mechanism: detecting a corrupted datagram does not mean UDP will request a resend. UDP also has no built-in flow control or congestion control like TCP. High-rate sending applications must design behavior suited to the receiver's capacity and network conditions.

### 3.1. UDP Preserves Message Boundaries

If an application sends two separate datagrams, the receiver processes them as two distinct units when both arrive. This is convenient for data naturally structured into discrete messages, such as a DNS query or a game state packet.

However, datagram boundaries do not mean datagrams are guaranteed to arrive. If a datagram is lost, UDP does not automatically resend it. If an application sends multiple datagrams consecutively, the receiver might observe a later datagram before an earlier one. The application protocol must decide whether sequence numbers, expiration times, acknowledgments, or stale-data discarding are needed.

### 3.2. Datagram Size and Fragmentation

UDP datagrams are encapsulated inside IP packets. If a datagram is too large for the path MTU, the IP packet may require fragmentation or be dropped depending on IP version, fragmentation flags, and network devices. Losing one fragment can prevent reassembling the entire datagram. Fragmentation also increases the risk of data loss and processing overhead.

Therefore, UDP applications should generally keep datagrams moderately sized, accounting for path MTU and buffer limits. One should not assume a large datagram will traverse every network. For protocols needing to transfer large data, it can be split into smaller units with mechanisms defined to detect missing pieces, reassemble, and expire stale data.

### 3.3. What Does Calling `connect` on a UDP Socket Mean?

Some socket APIs allow calling `connect` on a UDP socket. This operation typically sets a default destination address and port, while restricting received datagrams to the selected peer according to OS behavior. It makes send/receive APIs more convenient, but does not perform a TCP handshake and provides no delivery, ordering, or reliability guarantees.

## 4. Comparing TCP and UDP

| Criterion | TCP | UDP |
|---|---|---|
| Model | Logical, bidirectional connection | Independent datagram delivery |
| Setup before exchange | TCP handshake | No handshake at the UDP layer |
| Data unit for application | Byte stream | Datagrams with boundaries |
| Ordering | Delivers bytes in order | No ordering guarantee |
| Data loss | ACKs and retransmission | Application handles as needed |
| Duplicates | TCP eliminates duplicate data in the stream | Application should not assume no duplicates |
| Flow control | Yes | Not built in |
| Congestion control | Yes | Not built into UDP |
| Transport-layer overhead | More state and mechanisms | Small header, minimal state |
| Suitable when | Complete, ordered byte stream is needed | Independent messages, low latency, or application-controlled reliability is needed |

TCP has a larger base header than UDP (20 bytes vs. 8 bytes, excluding TCP options), but performance differences do not stem solely from header byte count. Handshakes, ACKs, retransmissions, flow control, and congestion control all affect transfer behavior. Conversely, using UDP does not automatically make an application faster: if the application must implement acknowledgments and retransmissions itself, total complexity and latency can increase.

## 5. TCP and UDP Sockets in Applications

A socket is the interface an application uses to communicate over the network. Specific steps depend on language and OS, but the lifecycle typically follows this pattern.

### 5.1. TCP Server and TCP Client

A TCP server typically:

1. Creates a TCP socket.
2. Binds the socket to an address and port using `bind`.
3. Calls `listen` to wait for connection requests.
4. Calls `accept` to obtain a socket representing one client's connection.
5. Reads and writes the byte stream; performs framing at the application layer.
6. Closes the socket when the communication session ends.

A TCP client creates a socket and calls `connect` to the server's address and port. The OS executes the TCP handshake. Once connected, both sides can send and receive data concurrently.

### 5.2. UDP Sockets

A UDP server typically creates a socket, `bind`s to the port where it expects datagrams, and repeats receiving datagrams. Each received datagram can include the source address and port so the server knows where to reply. A UDP client can send datagrams using `sendto` to the destination address without establishing a TCP connection.

Because UDP does not establish connections, a server typically uses a single socket to receive datagrams from many clients. The application must define how to group datagrams into logical sessions if its protocol has a session concept.

### 5.3. Source Ports and Destination Ports

Servers typically listen on a well-known port, such as TCP 443 for HTTPS. Clients are typically assigned an ephemeral source port by the OS. Reply packets use the address and port information to return to the right client socket.

Firewalls, NAT, and network policies may allow or block TCP and UDP differently. Thus, a service may be reachable over TCP while failing to receive UDP datagrams, or vice versa. When troubleshooting, verify the exact protocol and port rather than checking only the hostname.

## 6. Choosing a Protocol Based on Application Requirements

Start from the behavior the application needs, rather than assuming one protocol is always better.

**Prefer TCP when** data must arrive completely and in order, the application wants a continuous byte stream, and latency from handshakes or retransmissions is acceptable. Login sessions, file transfers, database connections, and many traditional web APIs commonly use TCP.

**Consider UDP when** data is divided into independent messages, newer information can supersede older information, or the application needs to control packet loss handling and latency itself. Real-time voice, interactive video, game state updates, and traditional DNS queries are common examples. In a voice call, an audio packet arriving too late may be less valuable than skipping it to play the latest packet.

Some protocols build reliability at a layer above UDP. QUIC is an important example: it runs over UDP but implements reliable delivery, encryption, and multiple logical streams itself. HTTP/3 uses QUIC; HTTP/1.1 and HTTP/2 typically run over TCP. Therefore, seeing UDP in a packet capture does not imply the application above lacks reliability.

| Scenario | Common Choice | Primary Reason |
|---|---|---|
| File transfer or data requiring completeness | TCP | Needs complete bytes in exact order |
| Web API using HTTP/1.1 or HTTP/2 | TCP | Traditional model for these versions |
| HTTP/3 | QUIC over UDP | QUIC provides reliability and security above UDP |
| Interactive voice/video | Typically UDP | Can prioritize fresh data and low latency |
| Traditional DNS | Typically UDP; can use TCP | Queries are usually compact; TCP is used when required |
| Multiplayer games | Typically UDP for real-time updates | Can discard stale state and handle ordering at the application layer |

These are common patterns, not absolute rules. One application can use both TCP and UDP for different types of data. Firewalls, NAT, MTU, deployability on real networks, and the cost of building application protocols must also be considered.

## 7. Analyzing and Troubleshooting with Tools

When a connection has issues, first identify the protocol, addresses, ports, and failure timestamp. Then inspect socket state, test reachability, and examine packets on the wire.

### 7.1. Checking Open Sockets

On Linux, `ss` shows sockets and TCP states:

```bash
# List TCP sockets, along with owning processes if permitted
ss -tanp

# List UDP sockets
ss -uapn

# View only ESTABLISHED TCP connections
ss -tan state established
```

On Windows, you can use:

```powershell
# List TCP connections and owning process PIDs
netstat -ano

# View TCP connections using PowerShell
Get-NetTCPConnection
```

States such as `LISTEN`, `ESTABLISHED`, `SYN-SENT`, `CLOSE-WAIT`, and `TIME-WAIT` indicate what stage the socket is in. For example, many `SYN-SENT` connections may suggest the client has not received handshake replies; many long-lived `CLOSE-WAIT` sockets may indicate the application has not closed the socket after the peer closed its sending direction. Check application logs and network traffic to confirm.

### 7.2. Testing a TCP Port

On systems with Netcat:

```bash
nc -vz example.com 443
```

On Windows:

```powershell
Test-NetConnection example.com -Port 443
```

These commands test the ability to establish a TCP connection to the destination port. A successful result only indicates the TCP handshake completed; it does not prove the application service responds correctly or authenticates successfully.

### 7.3. Capturing Packets with tcpdump or Wireshark

On Linux, you can capture TCP or UDP traffic by port:

```bash
# Capture TCP packets arriving at or passing through port 443
sudo tcpdump -nn -i any 'tcp port 443'

# Capture traditional DNS packets over UDP
sudo tcpdump -nn -i any 'udp port 53'

# Save TCP port 443 packets to a file for later analysis
sudo tcpdump -nn -i any 'tcp port 443' -w https-trace.pcap
```

In Wireshark, useful display filters include:

```text
tcp.flags.syn == 1
tcp.flags.reset == 1
tcp.analysis.retransmission
tcp.analysis.duplicate_ack
tcp.analysis.zero_window
udp.port == 53
```

These filters help locate SYN packets, reset packets, retransmission indicators, duplicate ACKs, zero receive windows, and UDP DNS traffic. Capture files can be opened in Wireshark or filtered from the command line using `tshark`. If traffic is encrypted with TLS, application payload may be unreadable, but information about addresses, ports, timing, sizes, TCP handshakes, and retransmissions remains valuable.

### 7.4. Interpreting Common Symptoms

| Symptom in Capture | Possibilities to Check |
|---|---|
| Repeated SYN sent without SYN-ACK | Server not responding, firewall filtering, wrong address/port, or network path issue |
| RST received immediately on connect | Port may have no listening service or connection was actively refused |
| Many TCP retransmissions | Packet loss, unstable path, congestion, or lost ACKs |
| TCP zero window | Receiving application or receive buffer not keeping up with data |
| TCP handshake succeeds but application hangs | Check TLS, application protocol, framing, timeouts, and logs on both sides |
| Client sends UDP without seeing replies | Check destination port, firewall/NAT, server, datagram format, and return path |

A packet capture only reflects what was observed at the capture point. If a reply packet is missing, it may not have been sent, may have been blocked before the capture point, or may have traversed a different interface. Comparing captures at both ends and correlating with application logs helps isolate the issue more accurately.

## 8. Issue Isolation Workflow

When users report a service is unreachable or slow, proceed in order:

1. **Verify the target:** check which IP the hostname resolves to, which protocol is used, and whether the destination port is accurate.
2. **Check the server:** verify the process is running and a socket is `LISTEN`ing on the right address/port.
3. **Check the TCP or UDP path:** for TCP, test the handshake to the right port; for UDP, send a valid datagram and verify the server receives, processes, and responds. UDP has no handshake to verify with a simple connection test.
4. **Inspect packets:** look for SYN/SYN-ACK/ACK, RST, FIN, retransmissions, zero windows, or missing datagrams.
5. **Correlate with the application:** inspect logs, timeouts, message formats, framing, read/write rates, and request processing state.
6. **Change one factor at a time:** only adjust firewalls, MTU, timeouts, or socket settings with supporting evidence; re-measure to confirm the impact.

Example: a client reports "TCP connected, but the API isn't responding." If the capture shows the handshake completed and data was ACKed, the basic TCP path is working. The next steps are to verify whether the client sent valid framing, whether the server read the full message, whether TLS completed, and whether the application stalled while processing the request. Increasing timeouts can mask symptoms without fixing formatting or processing bugs.

## 9. Common Misconceptions

- **"TCP sends one message per send."** TCP sends a byte stream; applications must frame messages themselves.
- **"An ACK means the application finished processing."** A TCP ACK only confirms data at the receiver's TCP layer.
- **"UDP is always faster than TCP."** UDP reduces transport-layer mechanisms, but packet loss, application-level recovery, and network conditions still determine actual latency.
- **"UDP cannot be reliable."** UDP lacks built-in reliability; applications or protocols on top can add acknowledgments, retransmission, and data ordering.
- **"Calling `connect` on UDP creates a connection like TCP."** For UDP, this mainly configures a default peer for the socket; there is no TCP handshake.
- **"A successful TCP handshake means the service works."** It only confirms the transport-layer connection was established. The service can still fail at TLS or the application layer.

## 10. Key Takeaways

TCP suits byte streams needing completeness and exact ordering. It uses handshakes, sequence numbers, ACKs, retransmission, flow control, and congestion control to manage connections. Because TCP does not preserve message boundaries, applications must implement clear framing and still handle connection drops when business outcomes are uncertain.

UDP suits independent datagrams when applications need to decide how to handle packet loss, ordering, and data expiration themselves. UDP preserves datagram boundaries and has fewer transport mechanisms, but applications must account for datagram size, loss probability, and behavior during network congestion.

When troubleshooting, distinguish three layers of questions: is the socket open properly, does the transport protocol exchange data properly, and does the application understand and process that data? Socket status tools and packet captures show how far packets get; application logs explain what happens after data is received.
