# Lost SYN, Lost SYN-ACK, and Handshake Retransmission

TCP uses the *three-way handshake* so both ends can synchronize their initial sequence numbers and verify that both transmission directions can exchange data. On real networks, one of the handshake segments can be lost due to full queues, link errors, firewall filtering, or intermediate device issues. TCP must retransmit to continue establishing the connection.

Understanding how **SYN**, **SYN-ACK**, or final ACK loss is handled helps analyze `SYN-SENT` and `SYN-RECEIVED` states, recognize retransmissions in Wireshark, and isolate faults by network direction.

## 1. Reviewing the Three-Way Handshake

Suppose a client actively opens a connection to a server. The client picks initial sequence number `x`; the server picks initial sequence number `y`.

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

The three steps have the following meanings:

1. **SYN:** the client proposes opening a connection and sends its Initial Sequence Number (ISN) `x`.
2. **SYN-ACK:** the server acknowledges the client's SYN with `Ack = x + 1`, while sending its own ISN `y`.
3. **ACK:** the client acknowledges the server's SYN with `Ack = y + 1`. When the server receives the valid ACK, both sides complete the handshake.

SYN and FIN each consume one position in the sequence number space, even when the segment carries no application data bytes. Therefore, the ACK for a SYN has an acknowledgment number equal to ISN plus one. Retransmissions of SYN or SYN-ACK within the same handshake attempt normally retain their respective initial sequence numbers.

TCP states commonly observed during this process:

| Connection End | After Sending/Receiving Segment | State |
|---|---|---|
| Client | Sends SYN and waits for response | `SYN-SENT` |
| Server | Receives SYN, sends SYN-ACK, and waits for final ACK | `SYN-RECEIVED` |
| Client | Receives SYN-ACK, sends final ACK | `ESTABLISHED` |
| Server | Receives valid final ACK | `ESTABLISHED` |

The client can transition to `ESTABLISHED` right after sending the final ACK; the server transitions to that state only when it receives the ACK. Therefore, for a brief moment, the two ends can observe different states.

## 2. When the First SYN Is Lost

The first SYN is the opening segment sent by the client. If it is dropped along the path, the server does not know about the new connection request and sends no SYN-ACK. The client remains in `SYN-SENT` because it has received no response.

TCP uses a *retransmission timer*. If no response arrives before the wait time expires, the client resends the SYN. The retransmitted segment typically uses the same ISN and original connection details.

```mermaid
sequenceDiagram
    participant C as Client
    participant N as Network
    participant S as Server
    C->>N: SYN, Seq = x
    Note over N: SYN lost
    Note over C: Waiting in SYN-SENT
    C->>N: Retransmitted SYN, Seq = x
    N->>S: SYN, Seq = x
    S-->>C: SYN-ACK, Seq = y, Ack = x + 1
    C->>S: ACK, Ack = y + 1
```

If the retransmitted SYN reaches the server and the server is listening, the server processes the request as a new connection, sends SYN-ACK, and continues the handshake. If all attempts receive no response, the application's connect call eventually fails according to the operating system's timeout policy and retry limit.

**Symptoms on the client:** multiple SYNs with the same address/port tuple and the same initial sequence number may appear, spaced by increasing wait intervals. There is no corresponding SYN-ACK in the client-side capture.

However, seeing repeated SYNs at the client alone does not prove the first SYN was lost. The server might not have received the SYN, the server might have no listening service, the returning SYN-ACK might be lost on the return path, or a firewall might silently drop one of the two directions. Both sides must be inspected to pinpoint the loss.

## 3. When SYN-ACK Is Lost

If SYN reaches the server but SYN-ACK is lost on the return path, the two ends remain in different waiting states:

- The server received SYN and sent SYN-ACK, so it enters `SYN-RECEIVED`.
- The client has not received SYN-ACK, so it remains in `SYN-SENT`.

The server has a timer to retransmit SYN-ACK if the final ACK does not arrive. The client may also retransmit SYN because it still has not received a response for its connection attempt. When the server receives a duplicate SYN belonging to a pending request, TCP can resend the corresponding SYN-ACK.

```mermaid
sequenceDiagram
    participant C as Client
    participant N as Network
    participant S as Server
    C->>S: SYN, Seq = x
    S-->>N: SYN-ACK, Seq = y, Ack = x + 1
    Note over N: SYN-ACK lost
    Note over C: Still in SYN-SENT
    Note over S: SYN-RECEIVED, waiting for ACK
    S-->>C: Retransmitted SYN-ACK
    C->>S: ACK, Ack = y + 1
    Note over C,S: Connection established
```

If the retransmitted SYN-ACK reaches the client, the client confirms with an ACK. The server receives the ACK and transitions to `ESTABLISHED`. If the client retransmits SYN before receiving SYN-ACK, the server can respond by retransmitting SYN-ACK; this lets the handshake proceed even when one of the earlier response segments was lost.

**Signs in captures:**

- On the server side, an incoming SYN and outgoing SYN-ACK are present, while the client side sees no corresponding SYN-ACK.
- SYN-ACK may be seen resent by timer or after the server receives a duplicate SYN.
- The client may resend SYN because it is still in `SYN-SENT`.

To determine that SYN-ACK was lost on the return path, compare captures on both server and client. If the server never emitted a SYN-ACK at all, check the listening service, backlog, local firewall, and TCP state instead of concluding the response segment was lost in the network.

## 4. When the Final ACK Is Lost

Another case is when the client receives SYN-ACK and sends the final ACK, but that ACK is lost before reaching the server. At this point:

- The client has sent the ACK and typically transitions to `ESTABLISHED`.
- The server remains in `SYN-RECEIVED` because it has not received the ACK confirming its SYN.

The server will retransmit SYN-ACK when its wait timer expires. The client, already in `ESTABLISHED`, can recognize this as a duplicate SYN-ACK for an existing handshake and resend the final ACK. When the ACK reaches the server, the server transitions to `ESTABLISHED`.

```mermaid
sequenceDiagram
    participant C as Client
    participant N as Network
    participant S as Server
    C->>S: SYN, Seq = x
    S-->>C: SYN-ACK, Seq = y, Ack = x + 1
    C->>N: ACK, Seq = x + 1, Ack = y + 1
    Note over N: Final ACK lost
    Note over C: ESTABLISHED
    Note over S: Still SYN-RECEIVED
    S-->>C: Retransmitted SYN-ACK
    C->>S: Retransmitted ACK
    Note over C,S: Server receives ACK and transitions to ESTABLISHED
```

This is why a client may be observed starting to send data while the server side is still waiting to finish the handshake. TCP handles duplicate segments according to sequence numbers and connection state; applications should not infer the peer's state solely from having sent the ACK.

## 5. Timers and Backoff Mechanism

TCP does not retransmit a segment at a fixed cadence indefinitely. The retransmission timer is based on round-trip time (RTT) estimation and protocol rules. When a timeout occurs, TCP typically increases the wait interval for the next attempt using **exponential backoff** to avoid continuing to place heavy load on a failing path.

A simple illustration:

```text
Send initial SYN
    |
    +-- RTO expires --> Retransmit SYN
                          |
                          +-- Backed-off RTO expires --> Retransmit SYN
                                                           |
                                                           +-- ...
```

Key points to remember:

- RTO is the wait duration before a retransmission timeout triggers; it is calculated from RTT estimates and TCP rules.
- After a timeout, the wait interval is typically multiplied according to backoff, subject to implementation limits.
- The number of attempts and total wait time depend on the operating system, configuration, and connection type.
- Do not rely on a fixed timing value to conclude every operating system will retransmit SYN on the exact same schedule.

Retransmission during the handshake relies mainly on timeouts or receiving duplicate opening segments. Fast retransmit is typically discussed in the context of data-loss recovery on an active connection and should not be confused with handling lost SYNs during the handshake.

## 6. Distinguishing the Three Types of Lost Segments

| Lost Segment | Typical Client State | Typical Server State | Observable Behavior |
|---|---|---|---|
| SYN | `SYN-SENT` | Unaware of connection request | Client retransmits SYN; server sends no response if it never received SYN |
| SYN-ACK | `SYN-SENT` | `SYN-RECEIVED` | Server retransmits SYN-ACK; client may retransmit SYN |
| Final ACK | `ESTABLISHED` after sending ACK | `SYN-RECEIVED` | Server retransmits SYN-ACK; client replies with ACK again |

The states in the table describe the typical active-open handshake scenario. Captures can vary due to overlapping retransmissions, delayed packets, firewalls, or NAT devices altering observations. Always inspect the packet sequence alongside sequence numbers, acknowledgment numbers, addresses/ports, and timestamps.

## 7. Distinguishing Packet Loss from Closed Ports and Firewall Filtering

Not every failed connection is caused by a lost SYN or SYN-ACK:

- **No process listening on the TCP port:** the destination host typically responds with RST, depending on system state and policy. The client usually receives a connection refused error rather than waiting for a long timeout.
- **Firewall silently dropping packets:** the client may only see retransmitted SYNs because no response arrives. Packets can be blocked in the outbound or inbound direction.
- **Firewall actively rejecting:** the device may send RST or ICMP depending on policy, causing the application to receive an error faster.
- **Broken return path:** SYN reaches the server and the server emits SYN-ACK, but the response packet does not reach the client. A one-sided capture can make this look like a lost SYN.
- **Overloaded server:** connection-handling resources or the handshake queue may be under pressure, causing responses to be delayed or dropped.

Therefore, a timeout message only indicates the application did not receive the expected response within the allowed time. It does not by itself identify which segment was lost or which device dropped the packet.

## 8. Backlog and SYN Cookies

When the server receives a SYN, it must store connection state waiting for the final ACK in a handshake queue (*SYN backlog* or equivalent OS structure). If too many incomplete requests accumulate simultaneously, waiting resources can come under pressure. A common attack is a SYN flood, in which an attacker generates many SYNs without completing handshakes.

Some operating systems support **SYN cookies**. Instead of allocating full state for each request immediately upon receiving SYN, the server encodes required information into the sequence number value in the SYN-ACK. When a valid ACK returns, the server can verify the cookie and create the connection state. This mechanism helps reduce pressure from incomplete handshake requests.

SYN cookies are a mitigation for backlog pressure, not a replacement for all network protections, and they do not eliminate all forms of attack or overload. Exact usage and behavior depend on the operating system, configuration, and supported TCP options.

## 9. Analyzing with Wireshark and System Tools

### Wireshark Filters

The following filters help locate packets related to handshakes and retransmissions:

```text
# Initial SYNs or retransmitted SYNs
tcp.flags.syn == 1 && tcp.flags.ack == 0

# SYN-ACK
tcp.flags.syn == 1 && tcp.flags.ack == 1

# ACK without SYN
tcp.flags.ack == 1 && tcp.flags.syn == 0

# Packets classified by Wireshark as retransmissions
tcp.analysis.retransmission

# RST to find closed ports or reset connections
tcp.flags.reset == 1
```

After filtering, select a packet and inspect `Time`, `Source`, `Destination`, `Source Port`, `Destination Port`, `Sequence Number`, `Acknowledgment Number`, and `Flags`. **Follow TCP Stream** can be used to view the exchange within the same connection, though you should return to the packet list to compare retransmissions and their timestamps.

### Observing Socket States on Linux

```bash
# Connections in SYN-SENT
ss -tn state syn-sent

# Server requests waiting for final ACK
ss -tn state syn-recv

# View TCP listeners
ss -ltnp
```

`SYN-SENT` typically indicates the local machine has sent SYN and is waiting for a response. `SYN-RECV` typically indicates the machine has received SYN, sent SYN-ACK, and is waiting for the final confirmation step. This is a snapshot at the moment the command runs; a short-lived connection may disappear before it can be observed.

### Observing on Windows

```powershell
# Connections waiting for SYN response
Get-NetTCPConnection -State SynSent

# Connections that received SYN and are waiting for final ACK
Get-NetTCPConnection -State SynReceived

# Listening TCP ports
Get-NetTCPConnection -State Listen
```

If you need a PID to identify a process, check the `OwningProcess` field in the output and look it up with `Get-Process -Id <PID>`. State names and query capabilities depend on the Windows version and account privileges.

## 10. Handshake Troubleshooting Workflow

When a client reports a timeout on TCP connect, follow these steps in order:

1. **Record connection identifiers:** source IP and port, destination IP and port, protocol, and attempt timestamp.
2. **Capture on the client:** determine whether the client sends SYN and whether SYN-ACK, RST, or ICMP returns.
3. **Capture on the server:** check whether SYN arrives at the server and whether the server emits SYN-ACK.
4. **Compare both sides:** if the server sees no SYN, check the path from client to server; if the server emits SYN-ACK but the client sees none, check the return path.
5. **Check socket states:** look for `SYN-SENT`, `SYN-RECV`, and listeners to see which end is waiting on which step.
6. **Check intermediate policies:** firewalls, NAT, security groups, ACLs, load balancers, and asymmetric routing.
7. **Compare retransmission timing:** compare timestamps of duplicate SYNs/SYN-ACKs to recognize timeouts and backoff.

Example: a client sends SYN to `198.51.100.20:443` multiple times. Capture at the server shows SYN arriving immediately after each attempt and the server emitting SYN-ACK, while capture at the client shows no SYN-ACK. This evidence directs investigation toward the return path or a filter between the two points. If the server sees no SYN at all, focus on the outbound path or capture placement.

Do not simply increase application timeouts before investigating the root cause. Increasing timeouts may make the application wait longer, but it will not fix a firewall blocking packets, misrouting, or a server not listening.

## 11. Self-Check

1. **First SYN is lost.** The client stays in `SYN-SENT` and retransmits SYN after timeout; the server has not yet created handshake state for that request.
2. **SYN reaches server but SYN-ACK is lost.** The server is in `SYN-RECEIVED`; the client remains in `SYN-SENT`. The server can retransmit SYN-ACK and the client can retransmit SYN.
3. **Final ACK is lost.** The client is typically already `ESTABLISHED`, while the server remains `SYN-RECEIVED`. The server retransmits SYN-ACK and the client can resend ACK.
4. **Client receives RST immediately after SYN.** Check whether the destination port has a listener and check firewall policy; this is unlike silent packet loss.
5. **Server sees outgoing SYN-ACK but client does not.** Check the return path, NAT, ACLs, and firewalls between the two capture points.

When reading a failed TCP handshake, follow the same address/port tuple and sequence numbers across each packet. Identify the last segment seen at each side, the waiting TCP state, and the retransmission timestamps. This evidence helps distinguish lost SYN, lost SYN-ACK, lost final ACK, and cases where a port or network policy refuses the connection.
