# SYN-SENT and SYN-RECEIVED

When TCP initiates a connection, the two ends do not immediately enter `ESTABLISHED`. Each side passes through intermediate states to send SYN, acknowledge initial sequence numbers, and wait for responses. Two important states during this phase are **`SYN-SENT`** and **`SYN-RECEIVED`**.

`SYN-SENT` typically appears on the host actively opening the connection after sending SYN and waiting for a reply. `SYN-RECEIVED` typically appears on the side that received SYN, sent SYN-ACK, and is waiting for the final ACK. Understanding which state appears on which end helps you read `ss`, `Get-NetTCPConnection`, and Wireshark captures to determine which step a connection has stalled on.

## 1. Where the Two States Sit in the TCP Handshake

TCP uses a three-way handshake so both sides confirm their ability to exchange data and synchronize their *Initial Sequence Numbers* (ISN). Suppose the client chooses ISN `x` and the server chooses ISN `y`:

```mermaid
sequenceDiagram
    participant C as Client
    participant S as Server
    C->>S: SYN, Seq = x
    Note over C: SYN-SENT
    S-->>C: SYN-ACK, Seq = y, Ack = x + 1
    Note over S: SYN-RECEIVED
    C->>S: ACK, Seq = x + 1, Ack = y + 1
    Note over C,S: ESTABLISHED
```

Meaning of the three steps:

1. The client sends `SYN` with `Sequence Number = x`. After sending SYN, the client transitions to `SYN-SENT`.
2. The server receives SYN and replies with `SYN-ACK` with `Sequence Number = y` and `Acknowledgment Number = x + 1`. The server transitions to `SYN-RECEIVED` to wait for the final ACK.
3. The client receives a valid SYN-ACK and sends ACK with `Acknowledgment Number = y + 1`. When the server receives a valid ACK, the connection completes the handshake and enters `ESTABLISHED`.

SYN consumes one position in the sequence number space, even though the SYN segment carries no application data bytes. Therefore, the ACK acknowledging SYN uses ISN plus one. Once the connection is established, TCP continues numbering by bytes in the data stream.

## 2. `SYN-SENT`: SYN Sent and Waiting for a Reply

A TCP endpoint typically enters `SYN-SENT` when the application performs an **active open**, such as calling `connect()` to a server's IP address and port. TCP creates connection state, chooses a source port if not specified by the application, selects an ISN, and sends SYN.

In `SYN-SENT`, TCP waits for an appropriate reply to complete synchronization. Common responses include:

- **Valid SYN-ACK:** acknowledges the client's SYN and provides the server's ISN. The client sends the final ACK and transitions to `ESTABLISHED`.
- **Valid RST:** refuses or aborts the connection request. The application typically receives a connection refused error or equivalent.
- **No reply:** TCP waits for the retransmission timeout (RTO), after which it may retransmit SYN according to OS policy. If the retry count or allowed time is exhausted, the connect operation fails.

```mermaid
stateDiagram-v2
    [*] --> SYN_SENT: Active open / send SYN
    SYN_SENT --> ESTABLISHED: Receive SYN-ACK / send ACK
    SYN_SENT --> CLOSED: Receive valid RST or retry timeout
    SYN_SENT --> SYN_SENT: Timeout / retransmit SYN
    SYN_SENT --> SYN_RECEIVED: Receive simultaneous SYN
```

The `SYN-SENT` state indicates that the local host has initiated a connection request and has not yet completed the handshake. It **does not prove** that SYN reached the server. The packet could be lost outbound, dropped by a firewall, or the server could be unresponsive for another reason.

### Example with `connect()`

With POSIX-style sockets, calling `connect()` on a blocking socket normally waits until the connection succeeds or fails. On a non-blocking socket, the call may return `EINPROGRESS` while TCP continues the handshake in the background. The application must wait for the socket to become writable and then check `SO_ERROR` to learn the final outcome; the socket reporting writable alone is not enough to confirm the connection succeeded.

Example commands to check state on Linux:

```bash
# List TCP connections currently in SYN-SENT
ss -tn state syn-sent

# Display owning process and TCP info if permitted
ss -tnp
```

If a client has many connections in `SYN-SENT`, correlate destination address/port, duration, and packet capture results. Some short-lived connections may leave this state before the check command runs.

## 3. `SYN-RECEIVED`: SYN Received and Waiting for Final ACK

A server typically enters `SYN-RECEIVED` when the application has called `listen()` and TCP receives a SYN for a listening port. TCP records the request details, selects the server-side ISN, sends SYN-ACK, and waits for the final ACK from the client.

When the final ACK acknowledges the exact sequence number expected by the server, TCP transitions the connection to `ESTABLISHED`. If the ACK has not arrived, the server may stay in `SYN-RECEIVED` and retransmit SYN-ACK according to timers. If the request is aborted, times out, or receives a valid reset segment, the pending state may be released.

```mermaid
stateDiagram-v2
    [*] --> LISTEN: Passive open / listen()
    LISTEN --> SYN_RECEIVED: Receive SYN / send SYN-ACK
    SYN_RECEIVED --> ESTABLISHED: Receive valid final ACK
    SYN_RECEIVED --> SYN_RECEIVED: Timeout or duplicate SYN / resend SYN-ACK
    SYN_RECEIVED --> CLOSED: Valid RST or timeout
```

An easy point of confusion: the server's listening socket usually remains in `LISTEN` to accept new connections. The handshaking connection request has its own state of `SYN-RECEIVED`. Once completed, the child connection can be queued for the application to retrieve via `accept()`; the listener continues listening.

### Roles of `listen()` and `accept()`

- `socket()` creates a socket.
- `bind()` associates the socket with a local address and port.
- `listen()` marks the TCP socket as waiting for connections.
- When SYN arrives, TCP handles the handshake and maintains state for the pending request.
- After the handshake completes, the connection is ready for the application to dequeue with `accept()`.

In common implementations, the application does not need to call `accept()` first before TCP can start replying to SYN. TCP can handle the handshake in the kernel before the application retrieves the established connection socket. Therefore, `SYN-RECEIVED` does not mean the application has already called or is synchronously waiting inside `accept()`.

## 4. Distinguishing State on Client and Server

In a normal active connection attempt, the two sides typically have the following states:

| Point in Time | Client | Server |
|---|---|---|
| Before connecting | `CLOSED` | `LISTEN` |
| Client sends SYN | `SYN-SENT` | `LISTEN` if SYN has not arrived |
| Server receives SYN and sends SYN-ACK | `SYN-SENT` until SYN-ACK arrives | `SYN-RECEIVED` |
| Client sends final ACK | Usually transitions to `ESTABLISHED` | May remain `SYN-RECEIVED` until ACK arrives |
| Server receives final ACK | `ESTABLISHED` | `ESTABLISHED` |

The two sides do not necessarily change state at the same instant. For example, the client may have sent the final ACK and transitioned to `ESTABLISHED`, while the ACK was lost on its way to the server. In that case, the server remains in `SYN-RECEIVED` and may retransmit SYN-ACK.

## 5. Retransmission When the Handshake Is Incomplete

SYN or SYN-ACK can be lost in transit. TCP uses timers to retry while applying exponential backoff to avoid sending continuously when the network does not respond.

### Lost SYN

If SYN is lost, the server sees no request and remains in `LISTEN`. The client stays in `SYN-SENT`, waits for a reply, and resends SYN when RTO expires. If a later attempt reaches the server, the handshake can proceed.

### Lost SYN-ACK

If SYN reaches the server but SYN-ACK is lost, the server is in `SYN-RECEIVED` while the client remains in `SYN-SENT`. The server may retransmit SYN-ACK when the final ACK does not arrive. The client may also retransmit SYN; receiving a duplicate SYN for the pending request, the server may resend SYN-ACK.

### Lost Final ACK

If the client sends the final ACK but the ACK is lost, the client is usually already in `ESTABLISHED` while the server remains in `SYN-RECEIVED`. The server retransmits SYN-ACK; the client recognizes the duplicate SYN-ACK and resends ACK. When the ACK arrives, the server transitions to `ESTABLISHED`.

| Failure | Typical Client State | Typical Server State |
|---|---|---|
| SYN lost | `SYN-SENT` | `LISTEN` |
| SYN-ACK lost | `SYN-SENT` | `SYN-RECEIVED` |
| Final ACK lost | `ESTABLISHED` after sending ACK | `SYN-RECEIVED` |

The states in the table are typical scenarios. Capture timing, late retransmissions, RST, NAT, and firewall policies can alter observed outcomes.

## 6. Simultaneous Open: Both Sides Send SYN

It is not always the case that one side is an active client and the other is a passive server. In a **simultaneous open**, two TCP endpoints both perform an active open and send SYNs to each other nearly simultaneously.

When an endpoint in `SYN-SENT` receives a matching SYN from the other side, it can send SYN-ACK and transition to `SYN-RECEIVED`. After receiving SYN-ACK and completing the ACK exchange, both sides transition to `ESTABLISHED`.

```mermaid
sequenceDiagram
    participant A as Endpoint A
    participant B as Endpoint B
    A->>B: SYN, Seq = x
    B->>A: SYN, Seq = y
    Note over A,B: Both receive SYN while in SYN-SENT
    A->>B: SYN-ACK, Seq = x, Ack = y + 1
    B->>A: SYN-ACK, Seq = y, Ack = x + 1
    A->>B: ACK, Ack = y + 1
    B->>A: ACK, Ack = x + 1
    Note over A,B: ESTABLISHED
```

Simultaneous open is rare in typical client-server applications, but it demonstrates that `SYN-SENT` does not only transition to `ESTABLISHED` after receiving SYN-ACK; it can also receive SYN and advance to `SYN-RECEIVED`.

## 7. Reading States with System Tools

### Linux

```bash
# Connections waiting for SYN-ACK
ss -tn state syn-sent

# Connections that received SYN and are waiting for final ACK
ss -tn state syn-recv

# View listeners and owning processes
ss -ltnp

# View extended TCP information for sockets
ss -ti
```

`ss` shows state at the moment of the query. On a server receiving many incoming connections, `SYN-RECV` can appear briefly as a normal part of traffic. Only when the count spikes, persists for a long time, or is accompanied by connection failures should it be treated as a sign warranting investigation.

### Windows

```powershell
# Host waiting for SYN reply
Get-NetTCPConnection -State SynSent

# Host that received SYN and is waiting for final ACK
Get-NetTCPConnection -State SynReceived

# Listening sockets
Get-NetTCPConnection -State Listen
```

To find the process owning a connection, check the `OwningProcess` field in the output and look up the PID with `Get-Process -Id <PID>`. Appropriate privileges may be required to inspect full socket information of other processes.

## 8. Analyzing the Handshake in Wireshark

The following display filters help locate each step of the handshake:

```text
# SYN without ACK: connection open request
tcp.flags.syn == 1 && tcp.flags.ack == 0

# SYN-ACK: reply to SYN
tcp.flags.syn == 1 && tcp.flags.ack == 1

# ACK without SYN: typically the final acknowledgment step
tcp.flags.ack == 1 && tcp.flags.syn == 0

# SYN or SYN-ACK identified by Wireshark as retransmission
tcp.analysis.retransmission

# RST: connection reset
tcp.flags.reset == 1
```

When analyzing a connection, cross-check:

- Source/destination IP addresses and ports to make sure packets belong to the same connection.
- `Sequence Number` and `Acknowledgment Number` to determine which SYN is being acknowledged.
- SYN, ACK, and RST flags to identify handshake steps or rejection responses.
- Timestamps to inspect wait intervals between retransmissions.
- Packets in both directions if possible, because a capture on the client alone does not definitively tell whether the server received the SYN.

A repeated sequence of SYNs without SYN-ACK on the client can result from lost SYN, lost SYN-ACK, a firewall dropping packets, or an unresponsive server. Capturing on the server helps distinguish: if the server does not see SYN, investigate the outbound path; if the server emits SYN-ACK but the client does not see it, investigate the return path.

## 9. Distinguishing Network Errors from a Non-Listening Service

These two states are often used to narrow down problems, though they do not point to a single cause on their own:

| Observation | Possible Interpretation | Next Check |
|---|---|---|
| Client in `SYN-SENT`, only retransmitted SYNs seen | No reply received; SYN or SYN-ACK may be lost or filtered | Capture on server and check firewall and bidirectional routing |
| Client receives RST after SYN | Port may have no listener or the system actively refused it | Check listener, bind address, and firewall policy |
| Server has many `SYN-RECV` | Many incomplete handshakes; could be normal connection load or backlog pressure | Check SYN rate, final ACK, server resources, and TCP statistics |
| Server sees SYN but emits no SYN-ACK | May be due to filter policy, resources, or listener state | Check listen socket, local firewall, backlog, and system logs |
| Server emits SYN-ACK but receives no final ACK | ACK may be lost or filtered on the return path | Compare captures on both sides and check NAT/ACL/firewall |

A server in `SYN-RECEIVED` does not mean the application has accepted the connection via `accept()`. TCP may be completing the handshake in the kernel. If the backlog is under pressure, the OS may limit or handle new requests differently; some systems also support SYN cookies to reduce the state retained for incomplete requests.

## 10. Diagnostic Scenario

A client cannot connect to a TCP service at `198.51.100.20:443`. Inspection commands on the client show the connection sitting in `SYN-SENT`.

1. Capture packets on the client and confirm SYN is sent to the right address/port.
2. Capture packets on the server. If SYN is not seen, check routes, ACLs, security groups, and firewalls along the path.
3. If the server sees SYN but does not send SYN-ACK, check the listener on the exact address and port, local filtering policies, and resource availability.
4. If the server sends SYN-ACK but the client does not receive it, check the return path, NAT, and stateful firewalls.
5. If the client receives RST, verify whether the service is actually listening on the exact TCP address/port.

For example, `ss -ltnp` on the server shows the service bound only to `127.0.0.1:443`, while the client connects via the network address `198.51.100.20`. The listener only accepts on loopback, so it does not serve connections from the network interface. This is a service bind-address error, not evidence that the TCP handshake or network is broken.

## 11. Common Misconceptions

| Misconception | Accurate Understanding |
|---|---|
| `SYN-SENT` means the server received the SYN | It only shows the local host sent SYN and is waiting for a reply. |
| `SYN-RECEIVED` means the application called `accept()` | It is a TCP state during the handshake; the kernel can handle it before the application retrieves the socket. |
| The listener leaves `LISTEN` upon receiving a SYN | The listening socket usually remains in `LISTEN`; the connection request has its own state. |
| Receiving SYN-ACK means the handshake is complete on both ends | The client may send the final ACK, but the server only completes once a valid ACK arrives. |
| Many `SYN-RECV` is always an attack | They may be normal traffic; examine count, lifetime, and actual load. |
| No SYN-ACK on the client proves the server did not reply | SYN-ACK may have left the server but was lost or filtered on the return path. |

## 12. Self-Check

1. **Application calls `connect()` and TCP sends SYN.** The socket is usually in `SYN-SENT` while waiting for a reply.
2. **Server receives SYN and sends SYN-ACK.** The connection request transitions to `SYN-RECEIVED` to wait for the final ACK.
3. **Client receives SYN-ACK with `Seq = y`.** The final ACK must acknowledge the next byte with `Ack = y + 1`.
4. **Server stays in `SYN-RECEIVED` for a long time and repeatedly sends SYN-ACK.** Check whether the final ACK reaches the server and whether the return path is filtered.
5. **Both endpoints send SYN while in `SYN-SENT`.** This can be a simultaneous open; each side may transition to `SYN-RECEIVED` after receiving SYN from the other.
6. **Client receives RST instead of SYN-ACK.** Check the listener and connection refusal policy; this differs from silent packet loss.

When reading TCP states, identify who actively opened the connection, the last segment each side sent or received, and which sequence number the ACK is acknowledging. `SYN-SENT` indicates the side waiting for a reply to SYN; `SYN-RECEIVED` indicates the side that received SYN and is waiting for the final acknowledgment. Combining state with captures from both sides helps pinpoint issues accurately instead of guessing from a single symptom.
