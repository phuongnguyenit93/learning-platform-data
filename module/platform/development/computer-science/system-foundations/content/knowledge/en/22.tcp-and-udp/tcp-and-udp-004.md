# TCP Connection Setup, Three-Way Handshake, and Connection States

In the **Computer Science System Foundations** module, computer networking enables processes to exchange data across multiple machines and intermediate networks. TCP (*Transmission Control Protocol*) provides a reliable, ordered byte stream between two communicating endpoints. Before exchanging ordinary data, both endpoints need to establish connection state and synchronize initial sequence numbers. This process is called the **three-way handshake**.

The TCP handshake is not merely three packets following a fixed template. It is part of a protocol state machine: the client actively opens the connection, the server listens and accepts the request, and both sides exchange sequence numbers and confirm that both directions can communicate. Understanding SYN/ACK flags, sequence numbers, the `SYN-SENT`, `SYN-RECEIVED`, and `ESTABLISHED` states, and how packet loss is handled helps in reading packet captures and diagnosing connection failures.

## Learning Objectives

After this lesson, learners can:

- Explain why TCP needs to establish a connection before exchanging ordinary data.
- Distinguish active open on the client from passive open on the server.
- Describe the three steps SYN, SYN-ACK, and ACK along with the meaning of each packet.
- Calculate ACK numbers based on the Initial Sequence Number (ISN) and explain why SYN consumes one sequence number.
- Read basic TCP states during connection establishment.
- Explain the roles of MSS, window scaling, SACK, and timestamps during option negotiation.
- Describe how TCP handles a lost SYN or SYN-ACK and how servers mitigate SYN floods.
- Distinguish the TCP handshake from the TLS handshake and from the application accepting requests.
- Use `ss` and `tcpdump` to observe TCP setup states and packets.

## 1. What Is a TCP Connection?

TCP is a *connection-oriented* transport-layer protocol. It provides applications with a bidirectional **byte stream**: data sent at one end is delivered to the other end in order, without requiring the application to handle fragmentation, reassembly, and per-chunk retransmission as with UDP.

TCP maintains state at both ends of a connection. That state includes information about sequence numbers, acknowledged data, receive windows, timers, negotiated options, and open/close states. Therefore, before sending ordinary data, both sides must create compatible state.

A TCP connection is typically identified by a *four-tuple*:

- Source IP address.
- Source TCP port.
- Destination IP address.
- Destination TCP port.

For example, a client `192.0.2.10:53000` connects to server `198.51.100.20:443`. Another connection from the same client to the same server using a different source port is a separate TCP connection. NAT may alter the observed addresses or ports along each segment of the path.

### The Connection Is Bidirectional

TCP is full-duplex: once established, both endpoints can send data simultaneously in both directions. Each direction has its own sequence and acknowledgment number space. The three-way handshake lets both sides synchronize initial sequence numbers for both directions before the data stream proceeds.

TCP provides a byte stream and does not preserve application message boundaries. If an application calls `send()` twice, the receiving side may read the data in one call or multiple calls; framing remains the responsibility of the application protocol.

## 2. Roles of Client and Server

Connection opening involves two roles:

- **Active open:** one endpoint actively initiates a connection request. In the typical client-server model, the client calls `connect()` and begins the handshake.
- **Passive open:** one endpoint waits in a listening state for incoming requests. The server creates a socket, binds an address/port, calls `listen()`, and waits for connections.

The server usually has a *listening socket* bound to a service port, such as TCP port 443. When the handshake completes, the operating system creates or places an established connected socket into a queue for the application to retrieve via `accept()`. The listening socket continues serving new connections; the socket returned by `accept()` represents one specific connection.

`listen()` does not mean the server has established a TCP connection with a specific client. It places the socket into a state waiting for incoming connections. Nor does `accept()` send a SYN itself; it retrieves a connection that the kernel has already established and queued for the application to process.

## 3. TCP Header Fields Related to the Handshake

The TCP header contains many fields; the following are especially important during connection establishment:

| Field | Role |
|---|---|
| Source Port | Port of the sending process at the current endpoint |
| Destination Port | Target service or application port |
| Sequence Number | Sequence number of the first byte in the segment's data; when SYN is set, carries the ISN |
| Acknowledgment Number | Next sequence number the ACK sender expects to receive |
| Data Offset | Length of the TCP header, used to locate the start of the payload |
| Flags | Control flags such as SYN, ACK, FIN, RST, PSH, URG, ECE, and CWR |
| Window | Receive window advertised in the header |
| Options | Options such as MSS, window scale, SACK permitted, and timestamp |

### SYN and ACK

- **SYN (Synchronize):** requests synchronization of initial sequence numbers; SYN typically appears in the first segments of connection establishment.
- **ACK (Acknowledgment):** indicates that the Acknowledgment Number field is valid and acknowledges received data or sequence numbers.

A single segment can carry multiple flags simultaneously. The second segment of the handshake normally carries both SYN and ACK because the server simultaneously sends its own ISN and acknowledges the client's SYN.

### Sequence Numbers Count Bytes

TCP uses byte-level sequence numbers in the stream, not packet-level sequence numbers. The Sequence Number field in a normal data segment indicates the position of the first payload byte. SYN and FIN each consume one position in the sequence number space even though they carry no application data bytes.

Because SYN consumes one position, if the client sends a SYN with ISN `x`, the server acknowledges with `ACK = x + 1`. If the server sends a SYN with ISN `y`, the client acknowledges with `ACK = y + 1`. Sequence numbers are 32-bit integers that wrap modulo \(2^{32}\); the examples below use small numbers for readability. ISNs are chosen using a randomized mechanism to reduce the chance that an old or spoofed segment is accepted as data belonging to a new connection.

## 4. The TCP Three-Way Handshake

The standard handshake consists of three segments. Suppose the client chooses ISN `1000` and the server chooses ISN `7000`.

```mermaid
sequenceDiagram
    participant C as Client
    participant S as Server
    Note over C: CLOSED
    Note over S: LISTEN
    C->>S: SYN, Seq=1000
    Note over C: SYN-SENT
    Note over S: SYN-RECEIVED
    S-->>C: SYN-ACK, Seq=7000, Ack=1001
    C->>S: ACK, Seq=1001, Ack=7001
    Note over C,S: ESTABLISHED
```

### Step 1: Client Sends SYN

The client chooses an ISN, say `1000`, and sends a segment with:

```text
Flags: SYN
Sequence Number: 1000
Acknowledgment Number: invalid because ACK=0
```

The client transitions from `CLOSED` to `SYN-SENT`. The SYN segment announces that the client wants to open a connection and proposes the initial sequence number for the client-to-server direction.

SYN may also carry TCP options the client wishes to negotiate, such as MSS, window scaling, SACK permitted, and timestamps.

### Step 2: Server Replies with SYN-ACK

If the server is listening on the destination port and accepts the request at the TCP layer, it chooses its own ISN, say `7000`, and sends:

```text
Flags: SYN, ACK
Sequence Number: 7000
Acknowledgment Number: 1001
```

`ACK = 1001` acknowledges the client's SYN with `Seq = 1000`; because SYN occupies one sequence number, the next expected sequence number is `1001`. At the same time, `SYN = 1` and `Seq = 7000` initialize the sequence number for the server-to-client direction.

The server transitions from `LISTEN` to `SYN-RECEIVED` and waits for the final ACK. The SYN-ACK segment may carry options that the server accepts or advertises according to negotiation rules. If there is no listening socket on the destination port and the packet is not dropped by a firewall, the destination machine normally responds with an RST (often RST-ACK) instead of SYN-ACK.

### Step 3: Client Sends ACK

The client receives SYN-ACK, verifies the server's ACK, and sends the final segment:

```text
Flags: ACK
Sequence Number: 1001
Acknowledgment Number: 7001
```

`ACK = 7001` acknowledges the server's SYN with `Seq = 7000`. The client transitions to `ESTABLISHED` after sending the final ACK. When the server receives a valid ACK, it also transitions from `SYN-RECEIVED` to `ESTABLISHED`.

After this step, the TCP connection is established at both endpoints. Applications can send data over the byte stream. In some implementations, the final ACK can be combined with the first application data, while retaining its acknowledgment of the server's SYN.

### Sequence Number Summary

| Segment | Sequence Number | Acknowledgment Number | Meaning |
|---|---:|---:|---|
| Client → Server: SYN | 1000 | — | Client proposes ISN 1000 |
| Server → Client: SYN-ACK | 7000 | 1001 | Server proposes ISN 7000 and acknowledges client SYN |
| Client → Server: ACK | 1001 | 7001 | Client acknowledges server SYN |

After the handshake, the client's first data byte can carry sequence number `1001`; the server's first data byte can carry sequence number `7001`, assuming nothing else has consumed sequence numbers.

## 5. Why Are Three Steps Needed?

Two steps only allow the client to send SYN and the server to reply with SYN-ACK. After two steps, the server knows the client sent SYN and the client knows the server received SYN, but the server does not yet know for sure that the client received its SYN-ACK.

The third ACK completes bidirectional confirmation:

- The client proves it received SYN-ACK and acknowledges the server's ISN.
- The server receives the final ACK and knows the client received the server's response.
- Both sides have the opportunity to confirm the initial sequence numbers for both sending and receiving directions.

This confirmation helps TCP avoid treating an old or delayed SYN as a valid new connection in complex network situations. The handshake does not prove that the server-side application has processed a business request; it only establishes TCP state in the kernel.

## 6. TCP State Machine During Connection Setup

TCP defines a state machine to manage connections. Key states during setup include:

| State | Meaning |
|---|---|
| `CLOSED` | No active TCP connection |
| `LISTEN` | Server waiting for incoming connection requests on a listening socket |
| `SYN-SENT` | Client has sent SYN and is waiting for a response |
| `SYN-RECEIVED` | Server has received SYN, sent SYN-ACK, and is waiting for the final ACK |
| `ESTABLISHED` | Connection established; both endpoints can exchange data streams |

Typical state flow:

```mermaid
stateDiagram-v2
    [*] --> CLOSED
    CLOSED --> SYN_SENT: Active open / send SYN
    CLOSED --> LISTEN: Passive open / listen()
    LISTEN --> SYN_RECEIVED: Receive SYN, send SYN-ACK
    SYN_SENT --> ESTABLISHED: Receive SYN-ACK, send ACK
    SYN_RECEIVED --> ESTABLISHED: Receive valid ACK
    LISTEN --> CLOSED: Close listening socket
```

The diagram focuses on the normal setup path. TCP also has connection-closing states such as `FIN-WAIT-1`, `FIN-WAIT-2`, `CLOSE-WAIT`, `LAST-ACK`, `CLOSING`, and `TIME-WAIT`. Those states belong to connection termination and are analyzed separately when needed.

### Client and Server Do Not Transition at the Exact Same Time

After sending the final ACK, the client may enter `ESTABLISHED` before the server receives that ACK. During this brief window, the client considers the connection established while the server may still be in `SYN-RECEIVED`. If the final ACK is lost, the server may retransmit SYN-ACK; the client, already in `ESTABLISHED`, will respond with an appropriate ACK.

Thus, states at the two ends do not necessarily change simultaneously. Network latency, packet loss, and retransmission cause state transitions to occur at different moments.

## 7. TCP Options Negotiated During the Handshake

SYN and SYN-ACK can carry TCP options so both endpoints agree on data transmission parameters. Common options include:

### Maximum Segment Size (MSS)

MSS indicates the maximum amount of TCP data the advertising side is willing to receive in one segment, excluding TCP and IP headers. MSS is typically calculated from the MTU and base header sizes. For example, with an Ethernet MTU of 1500 bytes, a 20-byte IPv4 header, and a 20-byte base TCP header, a common MSS is 1460 bytes.

Advertised MSS excludes TCP/IP headers; when an actual segment carries TCP options, the data portion in that segment may be smaller so the total packet still fits within the MTU.

MSS applies per receive direction: the client advertises the MSS for data the server sends to the client; the server advertises the MSS for data the client sends to the server. MSS is not the maximum IP packet size for every path; PMTU and tunnels may require smaller segment limits.

### Window Scale

The base Window field in the TCP header is 16 bits. **Window Scale** lets both sides expand the effective receive window to support high bandwidth and high latency. The scale factor is exchanged in SYN; each side advertises the factor applied to its own receive window.

This option is only negotiated during the handshake. It allows TCP to advertise a receive window larger than 65,535 bytes, but it does not independently determine sending speed; congestion control and the receive window jointly constrain in-flight data.

### Selective Acknowledgment (SACK Permitted)

SACK allows the receiver to report blocks of bytes received beyond the first contiguous region. During the handshake, both endpoints can advertise `SACK Permitted` to indicate support for this option. When packet loss occurs, SACK helps the sender retransmit missing segments without resending all data after the loss point.

### Timestamp

TCP timestamps can help calculate RTT and support protection against mistaking old segments in certain cases. When used, this option is negotiated during the handshake and appears in subsequent segments according to TCP rules.

### Negotiated Options Are Not Always Identical

Each direction can advertise its own values. MSS, window scale, and other options have different exchange rules; you should not assume both sides always choose the same numbers. Some options may also be unsupported or stripped by intermediate devices.

## 8. What Happens If a Handshake Packet Is Lost?

TCP uses timers and retransmissions to handle lost setup segments. Detailed behavior depends on state, timers, kernel policies, and network conditions.

### First SYN Lost

If the client's SYN is lost on the way to the server, the server never receives the request and sends no SYN-ACK. The client remains in `SYN-SENT`, waits until the retransmission timeout (RTO) expires, and retransmits SYN. If retries are exhausted or the connection timeout is exceeded, `connect()` can fail.

### SYN-ACK Lost

If the server receives SYN and sends SYN-ACK, but that segment is lost, the client receives no reply and remains in `SYN-SENT`. The server in `SYN-RECEIVED` can retransmit SYN-ACK after a timeout. Once the client receives SYN-ACK, it sends the final ACK and the setup can complete.

### Final ACK Lost

The client has sent the final ACK and may already be in `ESTABLISHED`, while the server has not received the ACK and remains in `SYN-RECEIVED`. The server can retransmit SYN-ACK. Upon receiving the repeated SYN-ACK, the client resends the ACK, allowing the server to complete its state transition.

### Scenario Table

| Lost Segment | Typical State | Recovery Mechanism |
|---|---|---|
| SYN | Client in `SYN-SENT`; server has not seen request | Client retransmits SYN |
| SYN-ACK | Client has not received reply; server awaits ACK | Server retransmits SYN-ACK; client sends ACK upon receipt |
| Final ACK | Client may be `ESTABLISHED`; server remains `SYN-RECEIVED` | Server retransmits SYN-ACK; client resends ACK |

TCP does not retransmit on a single fixed interval in every case. RTO adapts based on RTT observations and system algorithms; retransmissions typically use backoff to avoid adding load when the network is experiencing problems.

## 9. SYN Backlog, Accept Queue, and SYN Flood

A server must maintain state for connection requests being established. Conceptually, distinguish:

- **Half-open handshake queue:** holds connections that have received SYN but have not finished the handshake.
- **Completed connection queue:** holds established connections waiting for the application to retrieve them via `accept()`.

Queue names and details depend on the operating system. On Linux, these concepts are commonly associated with the SYN backlog and accept queue; limits and handling are affected by the `listen()` backlog, kernel settings, and runtime behavior.

### SYN Flood

In a **SYN flood** attack, an attacker sends many SYNs without completing the final ACK. The server must hold state for numerous `SYN-RECEIVED` requests, exhausting resources or queues and making it difficult for legitimate clients to establish connections.

Several defenses include:

- **SYN cookies:** the server encodes validation information in the SYN-ACK sequence number, reducing the need to store per-SYN state before receiving a valid final ACK.
- Sizing backlogs and resource limits appropriately for expected load.
- Filtering, rate-limiting, or absorbing abnormal traffic at firewalls/load balancers.
- Monitoring `SYN-RECV` connection counts, incoming SYN rates, and handshake completion rates.
- Using DDoS mitigation infrastructure when public services require large traffic absorption capacity.

SYN cookies involve trade-offs and kernel-specific behavior. They may limit certain options or state preserved during the handshake; modern implementations may support more options than the original design. This is a state-pressure mitigation mechanism, not a complete replacement for all DDoS protections.

## 10. Simultaneous Open

In the common client-server model, one side is in `LISTEN` and the other actively sends SYN. TCP also allows **simultaneous open**: both endpoints actively send SYN nearly at the same time instead of one waiting in `LISTEN`.

When an endpoint in `SYN-SENT` receives a SYN from the peer, it can send SYN-ACK and transition to `SYN-RECEIVED`. Both sides then exchange ACKs to complete setup. This case is uncommon in typical web applications, but it demonstrates that the TCP handshake is a symmetric two-ended state machine rather than strictly a client-calls-server script.

## 11. The TCP Handshake and Other Protocol Layers

The TCP handshake only establishes a transport-layer connection. It does not authenticate users, encrypt application data, or fully negotiate the application protocol.

For example, when accessing HTTPS:

1. DNS may resolve the domain name to an IP address.
2. TCP performs the three-way handshake to establish a connection to the service port.
3. TLS performs its own handshake to negotiate version, cipher suites, and certificate authentication according to configuration.
4. HTTP then exchanges requests and responses over the TLS/TCP channel.

In HTTP/3, QUIC uses UDP as the underlying transport and implements its own setup, encryption, streams, and congestion control. Therefore, not all web connections use a TCP handshake.

## 12. TCP Socket Usage Example

Socket APIs hide segment details and protocol states. When an application calls `connect()`, the kernel executes the TCP handshake. On the server, `listen()` places the socket in waiting mode, and `accept()` retrieves a completed connection.

Python server example:

```python
import socket

HOST = "0.0.0.0"
PORT = 8080

with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as listener:
    listener.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    listener.bind((HOST, PORT))
    listener.listen(128)
    print(f"Listening on {HOST}:{PORT}")

    conn, peer = listener.accept()
    with conn:
        print("Accepted:", peer)
        data = conn.recv(1024)
        if data:
            conn.sendall(b"ACK: " + data)
```

Client example:

```python
import socket

SERVER = ("127.0.0.1", 8080)

with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as client:
    client.connect(SERVER)
    client.sendall(b"Hello TCP")
    reply = client.recv(1024)
    print(reply.decode("utf-8", errors="replace"))
```

`SOCK_STREAM` selects a stream socket. `connect()` performs an active open and usually returns only after the handshake completes or the connection fails. `accept()` normally blocks until a completed connection is queued. A single `recv()` can return fewer bytes than sent; this example uses a small message for illustration, whereas real protocols need framing and read/write loops.

## 13. Observing the Handshake with Linux Tools

### Inspecting Socket States

`ss` displays sockets and TCP states:

```bash
ss -ltn
ss -tan state syn-sent
ss -tan state syn-recv
ss -tan state established
```

- `ss -ltn`: lists listening TCP sockets.
- `SYN-SENT`: client has sent SYN and awaits a reply.
- `SYN-RECV`: server has received SYN and awaits the final ACK.
- `ESTABLISHED`: connection established.

Depending on permissions and network namespaces, output may only show sockets visible to the user. Containers have separate network namespaces, so tools must be run inside the appropriate namespace or with appropriate privileges.

### Capturing Handshake Packets

`tcpdump` can observe SYN and ACK segments:

```bash
sudo tcpdump -nn -i any 'tcp port 8080'
```

In the output, you can see flags `[S]` for SYN, `[S.]` for SYN-ACK, and `[.]` for ACK. Values such as `seq`, `ack`, `win`, and `options` help inspect sequence numbers, acknowledgments, and negotiated options. Replace `8080` with the service port under investigation; this filter captures all three handshake steps plus other segments of the connection.

A packet capture at one point along the path may not show all three segments due to NAT, firewalls, hardware offloads, or capture placement. When diagnosing issues, compare captures at both client and server if possible.

## 14. Diagnosing Connection Establishment Failures

Observing states and the last segment seen helps narrow down the cause:

| Observation | Possibilities to Check |
|---|---|
| Client does not send SYN | Application never called `connect()`, socket config error, or DNS unresolved |
| Client sends SYN but sees no SYN-ACK | Server not listening, route/firewall/NAT blocking, server overloaded, or reply lost |
| Server receives SYN but does not send SYN-ACK | Firewall policy, backlog/resources, kernel settings, or service configuration |
| Client receives SYN-ACK but server does not see final ACK | ACK lost, return path blocked, NAT/firewall, or client closed connection |
| Handshake completes but application does not respond | Issue may be in accept loop, app processing, TLS, or upper-layer protocol |
| Many connections in `SYN-RECV` | May be high connection load, lost ACKs, or signs of SYN flood; check sources and completion ratio |

Do not conclude a firewall is the cause solely from a client timeout. Check DNS, routing, destination port, listener, two-sided packet captures, and server logs.

### Distinguishing Slow Handshakes from Slow Applications

`connect()` duration covers TCP establishment time and path-related delays. After `connect()` succeeds, the application may still need a TLS handshake, authentication, database queries, or business logic processing. Measuring only from request start to response receipt cannot reveal whether latency lies in the TCP step or the application layer.

Record DNS time, TCP connect time, TLS handshake time, and time to first byte separately when locating bottlenecks.

## 15. Common Misconceptions

**Thinking SYN-ACK means the connection is complete at both ends.** After SYN-ACK, the server still waits for the final ACK and is typically in `SYN-RECEIVED`.

**Thinking ACK acknowledges a packet rather than a position in the byte stream.** The Acknowledgment Number indicates the next sequence number expected by the receiver; it confirms a contiguous range of sequence numbers.

**Forgetting that SYN consumes one sequence number.** If SYN has `Seq=x`, the corresponding ACK is `x+1` even though SYN carries no application data bytes.

**Thinking the TCP handshake authenticates the application or encrypts data.** The handshake only establishes TCP state; TLS or an application-layer protocol handles authentication and encryption if needed.

**Thinking `listen()` already creates a connection with a client.** `listen()` puts a socket into listening mode; each specific connection is only created after a handshake.

**Thinking `accept()` performs the handshake.** The kernel performs the handshake; `accept()` retrieves an already-completed connection from the queue.

**Thinking every TCP connection follows the exact client-server script.** TCP also supports simultaneous open and other special handling scenarios.

**Thinking a TCP handshake always takes exactly one RTT.** Under no-loss conditions, the process typically takes one round-trip before the connection is established on the client; retransmissions, path conditions, and kernel processing can extend the time.

## 16. Procedure for Reading a TCP Handshake

When inspecting a packet capture or investigating a connection, trace these steps:

1. **Identify the four-tuple:** IP addresses and ports of both endpoints to distinguish connections.
2. **Find the first SYN:** record the ISN, flags, and TCP options advertised by the client.
3. **Find SYN-ACK:** check whether ACK equals the client ISN plus one; record the server's ISN and options.
4. **Find the final ACK:** verify that ACK acknowledges the server ISN plus one.
5. **Cross-check states:** did client/server transition to `ESTABLISHED` or remain in `SYN-SENT`/`SYN-RECEIVED`?
6. **Check retransmissions:** which segments were resent, at what intervals, and whether responses arrived?
7. **Assess server queues:** if many `SYN-RECV` exist, inspect backlog, resources, and signs of SYN flood.
8. **Separate layers:** confirm whether TCP completed before investigating TLS or the application.

A normal handshake is only the first step of a communication session. Once the connection is established, TCP continues managing sequence numbers, ACKs, receive windows, congestion control, retransmissions, and connection teardown throughout the data stream's lifecycle.

## Key Takeaways

TCP establishes a connection via the three-way handshake: the client sends SYN with its ISN; the server replies with SYN-ACK acknowledging the client's ISN and advertising the server's ISN; the client sends the final ACK acknowledging the server's ISN. SYN consumes one position in the sequence number space, so ACK normally equals ISN plus one. The client passes through `SYN-SENT`, the server passes through `SYN-RECEIVED`, and both enter `ESTABLISHED`. The handshake is also where TCP options such as MSS, window scale, SACK, and timestamps are negotiated. Losing SYN, SYN-ACK, or the final ACK triggers retransmission; servers can use SYN cookies and backlog management to reduce SYN flood impact. The TCP handshake only establishes transport-layer state; TLS and the application perform their own steps afterward.
