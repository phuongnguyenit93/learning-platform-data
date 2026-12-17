# Three-Way Handshake: SYN, SYN-ACK, and ACK

Before two applications exchange data over TCP, the two endpoints need to establish connection state and synchronize their initial sequence numbers. TCP accomplishes this using the three-way handshake: the client sends `SYN`, the server replies with `SYN-ACK`, and the client confirms with `ACK`.

The handshake allows both sides to verify that the bidirectional path can exchange TCP segments, agree on initial sequence numbers, and negotiate options such as MSS, Window Scale, and SACK Permitted. Upon completion, both endpoints transition to the `ESTABLISHED` state and can transfer data over the TCP byte stream.

After this lesson, you will be able to:

- Present the three messages SYN, SYN-ACK, and ACK in the correct order.
- Explain the Initial Sequence Number (ISN) and why ACK confirms with ISN plus one.
- Describe the TCP states on the client and server during the handshake.
- Identify the options commonly negotiated in SYN.
- Distinguish the TCP handshake from the TLS handshake and application-layer authentication.
- Read packet captures to distinguish a successful connection, timeout, refusal, and SYN flood.

## 1. Why Does TCP Need a Handshake?

TCP is a connection-oriented protocol. Each endpoint maintains state regarding sequence numbers, acknowledged data, receive windows, and connection parameters. Before transferring normal data, both sides must agree on an initial state so they can correctly interpret incoming bytes and ACKs.

The three-way handshake solves three tasks:

1. The client announces its intent to open a connection and provides its initial sequence number.
2. The server acknowledges that request while providing the server's initial sequence number.
3. The client acknowledges the server's sequence number so both sides know initialization information has been exchanged in both directions.

This process also helps detect certain cases of stale packets or duplicate connection requests. It does not authenticate user identity, encrypt data, or prove that the server-side application can process business logic.

## 2. The Three Steps: SYN, SYN-ACK, and ACK

Suppose a client at `192.0.2.25:51000` wants to connect to a server at `198.51.100.10:443`. These addresses belong to ranges reserved for documentation examples.

```mermaid
sequenceDiagram
    participant C as Client
    participant S as Server
    C->>S: SYN, Seq = x
    Note over C: SYN-SENT
    S->>C: SYN + ACK, Seq = y, Ack = x + 1
    Note over S: SYN-RECEIVED
    C->>S: ACK, Seq = x + 1, Ack = y + 1
    Note over C,S: ESTABLISHED
```

### Step 1: Client Sends SYN

The client creates a TCP socket and calls `connect()` to the server's address and port. The client's TCP stack emits a segment with the `SYN` flag set. This segment contains:

- The client's initial sequence number, denoted `x` (Initial Sequence Number — ISN).
- The client's source IP address and source port.
- The server's destination IP address and destination port.
- TCP options the client wishes to negotiate, if any.

After sending SYN, the client transitions to the `SYN-SENT` state and waits for a response. SYN consumes one position in the sequence number space, so the client's next sequence number is `x + 1` even though the SYN segment carries no application data.

### Step 2: Server Replies with SYN-ACK

If the server is listening on the destination address and port, TCP receives the SYN and creates state for the opening connection. The server replies with a segment having both `SYN` and `ACK` flags set:

- `Seq = y`: the server's initial sequence number.
- `Ack = x + 1`: acknowledges the client's SYN and indicates the next sequence number byte the server expects from the client.
- TCP options advertised by the server for the corresponding transmission direction.

The server transitions to the `SYN-RECEIVED` state and waits for the final ACK. The server's SYN also consumes one sequence number position, so the client must acknowledge `y + 1`.

### Step 3: Client Sends ACK

Upon receiving a valid SYN-ACK, the client checks whether the ACK acknowledges its own SYN. The client then sends an `ACK` segment with:

- `Seq = x + 1`.
- `Ack = y + 1`.

The client transitions to `ESTABLISHED`. When the server receives the valid final ACK, the server also transitions to `ESTABLISHED`. The TCP connection is established and both sides can exchange application data.

## 3. ISN and the ACK-Plus-One Rule

TCP numbers every byte in the stream, not individual application messages. Each transmission direction has its own sequence number space. The ISN is the starting point chosen for each direction when opening a connection.

SYN and FIN each consume one position in the sequence number space. Therefore, even though SYN carries no application data bytes, ACK increments by one to confirm the SYN. This is why during the handshake, the client acknowledges `y + 1` and the server acknowledges `x + 1`.

Example with illustrative sequence numbers:

| Segment | Sequence Number | Acknowledgment Number | Meaning |
|---|---:|---:|---|
| Client → Server: SYN | 1000 | — | Client starts at ISN 1000 |
| Server → Client: SYN-ACK | 7000 | 1001 | Server acknowledges client SYN; server starts at ISN 7000 |
| Client → Server: ACK | 1001 | 7001 | Client acknowledges server SYN |
| Client → Server: 200 bytes data | 1001 | 7001 | First data byte starts at 1001 |

The values above are illustrative only. In practice, an ISN does not necessarily start at 0 or a fixed number. ISN selection needs to avoid easy predictability and reduce the risk of confusing old segments with data from a new connection.

ACK is cumulative: an ACK value of N typically indicates that the receiver is expecting the next byte N. During the handshake, ACK confirms SYN; afterward, ACK confirms reception progress of data bytes in the stream.

## 4. TCP States at Both Endpoints

TCP maintains a state machine to control opening, data transfer, and closing of connections. Key states in active and passive handshakes include:

| State | Meaning During Connection Establishment |
|---|---|
| `CLOSED` | No corresponding active TCP connection |
| `LISTEN` | Server waiting for incoming SYN on a listening socket |
| `SYN-SENT` | Client has sent SYN and is waiting for a response |
| `SYN-RECEIVED` | Server has received SYN, sent SYN-ACK, and is waiting for final ACK |
| `ESTABLISHED` | Handshake complete; both sides can exchange data |

Basic state flow:

```mermaid
flowchart TD
    A[Client: CLOSED] -->|connect / send SYN| B[Client: SYN-SENT]
    B -->|receive SYN-ACK / send ACK| C[Client: ESTABLISHED]
    D[Server: LISTEN] -->|receive SYN / send SYN-ACK| E[Server: SYN-RECEIVED]
    E -->|receive final ACK| F[Server: ESTABLISHED]
```

The listening socket on the server remains in the `LISTEN` state to accept new connections. An accepted connection has its own state, such as `ESTABLISHED`. Therefore, the listening socket's state does not change to `ESTABLISHED` simply because one client connects successfully.

## 5. TCP Options Negotiated in SYN

SYN and SYN-ACK can carry TCP options so both ends agree on ways to transfer data more efficiently. Several common options:

| Option | Purpose |
|---|---|
| MSS (Maximum Segment Size) | Indicates the maximum TCP data size an endpoint is willing to receive in one segment, excluding base IP/TCP headers |
| Window Scale | Expands the receive window beyond the 16-bit limit of the base Window field |
| SACK Permitted | Indicates the endpoint supports Selective Acknowledgment to report received data blocks outside the contiguous range |
| Timestamps | Provides timestamps to support RTT measurement and certain sequence-number protection mechanisms |

Options exchanged in SYN have their own rules. For example, Window Scale is negotiated in SYN and SYN-ACK; each endpoint advertises the scaling factor applied to the receive window it sends after the handshake. MSS is advertised for the data-receiving direction. Not every connection includes all options; that depends on operating system capabilities and configuration policies.

SYN also has limits on header size and TCP option space. If the two sides do not support an option, the connection can still be established using compatible basic functionality.

## 6. TCP Handshake Is Not the TLS Handshake

TCP operates at the transport layer and establishes a byte stream between two endpoints. TLS typically runs above TCP in traditional HTTP versions to authenticate the server, negotiate cryptographic algorithms, and establish session keys.

For HTTPS running over TCP, the general sequence is typically:

```text
Client                         Server
   |                              |
   |------ TCP SYN -------------->|
   |<----- TCP SYN-ACK -----------|
   |------ TCP ACK -------------->|
   |                              |
   |<==== TLS handshake =========>|
   |                              |
   |<==== HTTP application data ==>|
```

Completion of the TCP handshake only indicates that the transport connection is established. The TLS handshake can still fail afterward due to certificates, hostname, TLS version, cipher suite, or security configuration. Similarly, TLS success does not guarantee that the HTTP request or server-side business logic will succeed.

With HTTP/3, QUIC runs over UDP and integrates QUIC's connection and security establishment. Therefore, the TCP handshake diagram above should not be applied to HTTP/3.

## 7. When the Handshake Does Not Complete

Not every SYN receives a SYN-ACK. Observing the response helps narrow down the cause.

### 7.1. No Response to SYN

The client sends SYN but sees neither SYN-ACK nor RST. The client may continue retransmitting SYN after increasing wait intervals. Possible causes include:

- The server or destination address is unreachable.
- A firewall or ACL silently drops SYN or SYN-ACK.
- Misrouting or a broken return path.
- The server is overloaded or connection-handling resources are exhausted.
- The response packet is lost in transit.

If there is no response, the client typically stays in `SYN-SENT` until the connection succeeds or times out. A single timeout does not pinpoint the exact location of packet loss; captures at both client and server or intermediate network points are needed.

### 7.2. Server Returns RST

If the server receives a SYN on a TCP port with no matching listening socket, the operating system typically returns an RST to refuse the connection. A client receiving RST usually reports a connection refused error rather than waiting for a timeout.

RST can also appear when a connection is reset due to invalid state or an intermediate device actively rejecting it. Therefore, check the source address of the RST and capture near the server to determine which device emitted the packet.

### 7.3. SYN-ACK Sent, Final ACK Does Not Arrive

The server receives SYN, sends SYN-ACK, and transitions to `SYN-RECEIVED`, but does not receive the final ACK. SYN-ACK may have been lost on the return path, the client did not receive it, the final ACK was filtered, or the client abandoned the connection. The server may retransmit SYN-ACK according to its timer.

If this occurs in large numbers, check the return path, firewall/NAT, server load, and the possibility of an attack exhausting connection state resources.

## 8. SYN Flood and SYN Cookies

In a normal TCP handshake, the server must maintain state for connections in `SYN-RECEIVED` while waiting for the final ACK. An attacker can send many SYNs without completing the handshake, increasing the number of half-open connections and consuming queue resources. This type of attack is called a **SYN flood**.

One mitigation is **SYN cookies**. When queue pressure rises, the server can encode part of the necessary information into the sequence number value in the SYN-ACK instead of immediately allocating full state for each SYN. When the final ACK returns with a valid value, the server verifies the cookie and creates the connection state.

SYN cookies reduce the need to hold state for incomplete requests, but they are not the only solution and do not eliminate all costs of attack traffic. Real-world operations may still require traffic filtering, rate limiting, increased network capacity, and queue monitoring.

## 9. Special Case: Simultaneous Open

The common model has a client actively sending SYN and a server in `LISTEN`. TCP also supports a rarer situation called **simultaneous open**, when two endpoints actively send SYNs to each other at nearly the same time. Each side can receive the SYN while in `SYN-SENT`, send SYN-ACK, and continue to complete the handshake.

This case does not alter the meaning of exchanging sequence numbers and confirming SYN in both directions, but the state sequence differs from the usual client/server model. Most web applications do not need to implement simultaneous open directly; knowing about it helps explain why a capture may contain SYNs from both sides.

## 10. Analyzing the Handshake with Tools

### 10.1. Using Wireshark

Open the capture and filter segments with the SYN flag:

```text
tcp.flags.syn == 1
```

Other filters:

```text
tcp.flags.syn == 1 && tcp.flags.ack == 0
tcp.flags.syn == 1 && tcp.flags.ack == 1
tcp.flags.reset == 1
tcp.analysis.retransmission
tcp.stream == 0
```

Meanings:

- `SYN=1, ACK=0`: typically the initial SYN from the active side.
- `SYN=1, ACK=1`: typically the responding SYN-ACK.
- `RST=1`: segment resetting or refusing a connection.
- `tcp.analysis.retransmission`: Wireshark flags a segment showing signs of retransmission.
- `tcp.stream == 0`: limits display to a specific TCP stream; stream number depends on the capture.

In Packet Details, expand Transmission Control Protocol to view Sequence Number, Acknowledgment Number, flags, and TCP options. If relative sequence numbers are enabled, Wireshark may display relative numbers instead of the absolute ISN; this is convenient when reading a stream, though it should be noted when cross-referencing logs or other tools.

### 10.2. Using tcpdump

On Linux, you can capture the handshake by address and port:

```bash
# Observe handshakes to TCP port 443
sudo tcpdump -nn -i any 'tcp port 443 and (tcp[tcpflags] & (tcp-syn|tcp-ack) != 0)'

# Save all traffic for a destination host for later analysis
sudo tcpdump -nn -i any 'host 198.51.100.10 and tcp port 443' -w tcp-handshake.pcap
```

In the capture, correlate segments by the address/port four-tuple and timestamps. Do not look only at a lone SYN packet: look for the SYN-ACK and final ACK to determine whether the handshake completed.

### 10.3. Checking Sockets on the Operating System

On Linux:

```bash
# View TCP sockets and states
ss -tan

# View listening sockets
ss -ltnp

# Filter connections in SYN-SENT or SYN-RECV
ss -tan state syn-sent
ss -tan state syn-recv
```

On Windows:

```powershell
# View current TCP connections and PID
Get-NetTCPConnection |
    Format-Table LocalAddress, LocalPort, RemoteAddress, RemotePort, State, OwningProcess

# Or use netstat
netstat -ano -p tcp
```

`SYN-SENT` on the client indicates the connection-opening request has not completed. `SYN-RECV` on the server indicates the server received SYN and is waiting for the next step. These states are only snapshots at the time of observation; correlate them with captures and logs to see how long they persist.

## 11. Connection Error Isolation Workflow

When a client cannot connect to a TCP service, proceed in order:

1. **Verify the target:** check hostname, resolved IP, port, and TCP protocol.
2. **Check the listener:** on the server, verify a process is in `LISTEN` on the right address and port.
3. **Test connection from the client:** record whether the error is timeout, connection refused, or connected but application unresponsive.
4. **Capture packets on the client:** determine whether SYN is sent and whether SYN-ACK returns.
5. **Capture packets on the server:** determine whether SYN arrives at the server, whether the server emits SYN-ACK, and whether it receives the final ACK.
6. **Check path and policies:** review firewalls, NAT, ACLs, routes, and system load.
7. **Check upper layers:** if the handshake completes, proceed to inspect TLS handshake, application protocol, and service logs.

| Symptom | First Investigation Direction |
|---|---|
| Repeated SYN, no SYN-ACK seen at client | Check listener, firewall, routes, and server-side capture |
| Server emits RST immediately after SYN | Check if service is listening on the right IP/port; verify RST source |
| Server emits SYN-ACK but no final ACK seen | Check return path, NAT/firewall, and client-side capture |
| Handshake completes but application does not reply | Check TLS, application protocol, timeouts, and logs |
| Many prolonged SYN-RECV entries | Check load, backlog, return path, and signs of SYN flood |

## 12. Common Misconceptions

- **“SYN is a request to send application data.”** SYN initializes TCP state and synchronizes sequence numbers; it is not a login message or HTTP request.
- **“SYN carries no data so it does not consume a sequence number.”** SYN consumes one position in the sequence number space, so ACK confirms ISN plus one.
- **“The server sent SYN-ACK, meaning the client is already connected.”** The server is still waiting for the final ACK; the handshake only completes when this step is validly received.
- **“The TCP handshake is also the TLS handshake.”** TCP establishes the transport connection; TLS performs authentication and encryption at the layer above.
- **“Connection refused and timeout are the same error.”** RST usually leads to a fast refusal; timeout usually indicates no suitable response was received within the wait period.
- **“A successful handshake means the application is working fine.”** It only confirms TCP is established; the service can still fail afterward.
- **“The three steps must always come from a fixed client and server.”** TCP also supports simultaneous open, though it is rare in normal applications.

## 13. Key Points to Remember

The TCP three-way handshake consists of SYN from the client, SYN-ACK from the server, and the final ACK from the client. Both sides exchange separate ISNs; SYN consumes one sequence number, so ACK confirms with ISN plus one. The client goes through `SYN-SENT`, the server goes through `SYN-RECEIVED`, and both reach `ESTABLISHED` when the handshake completes.

MSS, Window Scale, SACK Permitted, and Timestamps can be negotiated in SYN. If the handshake fails, distinguish no response, RST, and unacknowledged SYN-ACK. Use packet captures alongside socket states to pinpoint where packets are lost; if TCP is already `ESTABLISHED`, continue checking TLS and the application layer.
