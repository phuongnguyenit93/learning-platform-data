# State Diagram and How to Read State Transitions

## Lesson Objectives

After this lesson, you will be able to:

- Explain why TCP maintains separate state at each endpoint.
- Identify the main states from CLOSED to LISTEN, SYN_SENT, SYN_RECEIVED, ESTABLISHED, and the connection-closing states.
- Read the state transition diagram based on events such as receiving SYN, ACK, FIN, RST, or timeouts.
- Distinguish normal states from signs that may require investigation, such as prolonged SYN_SENT, CLOSE_WAIT, or FIN_WAIT_2.
- Combine socket states with packet captures to diagnose TCP connections.

## 1. What Does TCP State Describe?

TCP is a connection-oriented protocol. Both endpoints must track the progress of connection establishment, data transfer, and connection termination to properly handle sequence numbers, acknowledgments, retransmissions, and control flags. The TCP state machine describes how an endpoint changes state when the application or the network generates an event.

An important point: **state is stored separately at each end of the connection**. The client's state is not always the same as the server's state. For example, after the client sends a FIN and the server receives that FIN, the client may be in FIN_WAIT_1 while the server is in CLOSE_WAIT. Both states are valid because each side views the connection from its own local perspective.

State tells TCP how to respond when it receives a segment. For instance, a SYN arriving at a socket in LISTEN can create a new connection; a FIN arriving at an ESTABLISHED socket signals that the peer has ended its sending direction; a valid RST can abort the connection state.

## 2. Main TCP States

| State | Meaning at the Local Endpoint | Common Scenario |
|---|---|---|
| CLOSED | No active TCP control block exists for this connection. | The connection socket has not been opened yet or the connection has ended. |
| LISTEN | Server socket is waiting for incoming connections on an address/port. | A service is listening for TCP connections. |
| SYN_SENT | The endpoint has actively sent a SYN and is waiting for a response. | The client initiates opening a connection. |
| SYN_RECEIVED (SYN_RCVD) | Received SYN and sent SYN-ACK; waiting for the ACK to complete the handshake. | Server side receiving a connection request, or one side in a simultaneous open. |
| ESTABLISHED | Handshake is complete; both byte-stream directions can exchange data. | The connection is active. |
| FIN_WAIT_1 | The endpoint has sent a FIN and is waiting for an ACK for the FIN or a FIN from the peer. | Initiating an active close. |
| FIN_WAIT_2 | The local FIN has been ACKed; the endpoint is waiting for the peer to finish the remaining sending direction. | One half of the connection is closed. |
| CLOSE_WAIT | The endpoint has received FIN and sent ACK; the local application has not yet requested closing its sending direction. | The peer sent EOF; the application needs to handle the remainder. |
| CLOSING | The endpoint sent a FIN and received the peer's FIN before receiving the ACK for its own FIN. | Both sides close almost simultaneously. |
| LAST_ACK | The endpoint received FIN, then sent its own FIN, and is waiting for the final ACK. | The passive-closing side completes closing. |
| TIME_WAIT | The endpoint waits to handle retransmitted FINs and let old segments expire. | Usually the active-closing side after sending the final ACK. |

State names in tools may be uppercase, lowercase, or abbreviated. For example, `SYN_RECEIVED` and `SYN_RECV` usually refer to the same state.

## 3. General State Diagram

The diagram below focuses on common state transition paths. Labels on the arrows indicate events at the endpoint being described; some responses, such as sending SYN-ACK or ACK, occur simultaneously with the state transition.

~~~mermaid
flowchart TD
    C[CLOSED]
    L[LISTEN]
    SS[SYN_SENT]
    SR[SYN_RECEIVED]
    E[ESTABLISHED]
    F1[FIN_WAIT_1]
    F2[FIN_WAIT_2]
    CW[CLOSE_WAIT]
    CL[CLOSING]
    LA[LAST_ACK]
    TW[TIME_WAIT]
    C -->|Application passive open| L
    C -->|Application active open, send SYN| SS
    L -->|Receive SYN, send SYN-ACK| SR
    L -->|Application close| C
    SS -->|Receive valid SYN-ACK, send ACK| E
    SS -->|Receive SYN in simultaneous open, send SYN-ACK| SR
    SR -->|Receive valid ACK| E
    SR -->|Application close, send FIN| F1
    E -->|Application close, send FIN| F1
    E -->|Receive FIN, send ACK| CW
    F1 -->|Receive ACK for local FIN| F2
    F1 -->|Receive FIN before ACK of local FIN| CL
    F1 -->|Receive FIN with ACK for local FIN| TW
    F2 -->|Receive FIN, send ACK| TW
    CW -->|Application close, send FIN| LA
    CL -->|Receive ACK for local FIN| TW
    LA -->|Receive ACK for local FIN| C
    TW -->|2 MSL expires| C
~~~

A valid RST can terminate a connection in many states, but accepting an RST depends on TCP's sequence/acknowledgment validation rules and the current state. For example, an RST received in LISTEN is usually ignored; in SYN_SENT, an RST is accepted only when its ACK acknowledges the sent SYN. You should not treat every packet with the RST flag as proof that a valid connection was closed; you must identify the exact stream and verify whether the segment is valid for that connection.

## 4. Reading the Connection Opening Process

TCP has two common ways to start:

- **Active open:** the application calls connect; the endpoint sends SYN and transitions from CLOSED to SYN_SENT.
- **Passive open:** the server application binds and listens; the socket transitions to LISTEN to wait for incoming SYNs.

### Normal Handshake

Suppose a client actively opens a connection to a server that is in LISTEN:

1. The client sends SYN and transitions to SYN_SENT.
2. The server receives SYN, creates state for the new connection, sends SYN-ACK, and transitions to SYN_RECEIVED. The listening socket can still accept other connections.
3. The client receives a valid SYN-ACK, sends ACK, and transitions to ESTABLISHED.
4. The server receives a valid ACK and transitions from SYN_RECEIVED to ESTABLISHED.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant S as Server
    Note over C: CLOSED
    Note over S: LISTEN
    C->>S: SYN
    Note over C: SYN_SENT
    Note over S: SYN_RECEIVED, send SYN-ACK
    S-->>C: SYN-ACK
    C->>S: ACK
    Note over C,S: ESTABLISHED
~~~

The SYN_RECEIVED state is usually short-lived. If the final ACK does not arrive, the server may retransmit SYN-ACK according to timers. If there are too many connections in SYN_RECEIVED, check packet captures, connection load, and the system's backlog/SYN flood protection mechanisms.

### Simultaneous Open

In a less common case, two endpoints both actively open a connection and send SYNs nearly simultaneously. Each side is in SYN_SENT, receives SYN from the peer, sends SYN-ACK, and transitions to SYN_RECEIVED. Upon receiving a valid ACK, each side transitions to ESTABLISHED. Therefore, not every connection starts with a model of one side in LISTEN and one side in SYN_SENT.

## 5. Reading the Connection Closing Process

When an application requests to close its sending direction, TCP sends a FIN. The subsequent states depend on whether the endpoint is the side that sends FIN first or the side that receives FIN first.

### Active Close

The endpoint that sends FIN first transitions from ESTABLISHED to FIN_WAIT_1. After the FIN is ACKed, it transitions to FIN_WAIT_2 and waits for the peer to send FIN. Upon receiving the peer's FIN and sending ACK, the endpoint enters TIME_WAIT.

### Passive Close

The endpoint that receives FIN in ESTABLISHED sends ACK and transitions to CLOSE_WAIT. The application can finish reading received data, handle EOF, and continue sending responses if needed. When the application closes its sending direction, TCP sends FIN and transitions to LAST_ACK. Receiving an ACK for that FIN brings the endpoint back to CLOSED.

### Simultaneous Close

If both sides send FIN almost at the same time, an endpoint may receive FIN while still in FIN_WAIT_1 and before receiving an ACK for its own FIN. It sends ACK and transitions to CLOSING. When it receives the ACK for its local FIN, it transitions to TIME_WAIT. If the FIN arrives in the same segment that carries an ACK acknowledging the local FIN, the endpoint can transition directly from FIN_WAIT_1 to TIME_WAIT.

## 6. Events, States, and Actions to Understand

| Current State | Received Event or Application Action | Typical Outcome |
|---|---|---|
| CLOSED | Application calls listen | Create a listening socket, enter LISTEN. |
| CLOSED | Application calls connect | Send SYN, enter SYN_SENT. |
| LISTEN | Application closes listening socket | Enter CLOSED; there is no established connection to close. |
| LISTEN | Receive valid SYN | Send SYN-ACK, create a new connection in SYN_RECEIVED. |
| SYN_SENT | Receive SYN-ACK with ACK acknowledging local SYN | Send ACK, enter ESTABLISHED. |
| SYN_SENT | Receive SYN in simultaneous open | Send SYN-ACK, enter SYN_RECEIVED. |
| SYN_RECEIVED | Receive ACK acknowledging SYN-ACK | Enter ESTABLISHED. |
| SYN_RECEIVED | Application requests close before handshake completes | Send FIN, enter FIN_WAIT_1. |
| ESTABLISHED | Application requests closing sending direction | Send FIN, enter FIN_WAIT_1. |
| ESTABLISHED | Receive FIN from peer | Send ACK, enter CLOSE_WAIT. |
| FIN_WAIT_1 | Receive ACK acknowledging local FIN | Enter FIN_WAIT_2. |
| FIN_WAIT_1 | Receive FIN before ACK for local FIN | Send ACK, enter CLOSING. |
| FIN_WAIT_1 | Receive FIN that simultaneously acknowledges local FIN | Send ACK, enter TIME_WAIT. |
| FIN_WAIT_2 | Receive FIN from peer | Send ACK, enter TIME_WAIT. |
| CLOSE_WAIT | Application requests closing sending direction | Send FIN, enter LAST_ACK. |
| CLOSING | Receive ACK acknowledging local FIN | Enter TIME_WAIT. |
| LAST_ACK | Receive ACK acknowledging local FIN | Enter CLOSED. |
| TIME_WAIT | 2 MSL timeout expires | Enter CLOSED. |

The table describes the core state transitions; it does not list every error case or every rule for handling invalid segments. When a packet does not match the current state, TCP may ignore it or respond according to protocol rules instead of transitioning as expected.

## 7. Using States to Narrow Down Issues

A state is a clue for asking the next question, not a single root-cause conclusion.

| Symptom | Interpretation | What to Check |
|---|---|---|
| No LISTEN socket on destination port | No process is listening at that endpoint, or the service is bound to a different address. | Check bind address, port, protocol, and service process. |
| Client stays in SYN_SENT for a long time | SYN was sent, but no response completing the handshake has arrived. | Check routing, firewall, server, packet captures on both ends, and SYN retransmissions. |
| Server has many SYN_RECEIVED | Received SYN and sent SYN-ACK, but the handshake has not completed. | Check whether the final ACK returns, backlog, load, and potential SYN flood. |
| Connection is in ESTABLISHED | The handshake is complete. | If the application still fails, check data, ACKs, receive window, retransmissions, and application logs. |
| Many prolonged CLOSE_WAIT | Peer has sent FIN, but the local application has not closed its socket/sending direction. | Check EOF reading logic, socket closing, error handling, and connection lifecycle in the application. |
| Prolonged FIN_WAIT_2 | Local FIN was ACKed, but peer has not sent FIN in the reverse direction. | Check peer application, intentional half-close, and OS timeouts. |
| Many TIME_WAIT | Host is holding wait state after active close. | Evaluate short-lived connection rate, which side actively closes, connection reuse, and ephemeral ports. |
| Unexpected RST appears | An endpoint or middlebox reset the connection. | Identify RST source, sequence number validity, application logs, and firewall/load balancer. |

For example, if the client stays in SYN_SENT repeatedly, do not assume the server is down. SYN may be dropped by a firewall, the return path may be broken, the server may not be responding, or the capture may be placed where it cannot see the SYN-ACK. Comparing captures on the client and server helps determine where segments stop.

## 8. Observing States with Tools

### Linux

The `ss` command displays sockets and TCP states:

    ss -tan
    ss -tan state listening
    ss -tan state syn-sent
    ss -tan state close-wait

Add `-p` when you need to see the owning process of the socket and have sufficient privileges:

    sudo ss -tanp

### Windows PowerShell

`Get-NetTCPConnection` lists endpoints, ports, states, and possibly PIDs:

    Get-NetTCPConnection | Select-Object LocalAddress,LocalPort,RemoteAddress,RemotePort,State,OwningProcess

Filter for a specific state, for example:

    Get-NetTCPConnection -State CloseWait

State names and display formats may differ across operating systems. A LISTEN socket may also appear as an endpoint without a specific remote address because it does not yet represent an established TCP connection.

### Wireshark

Wireshark does not directly read the operating system's internal state table. It shows segments on the wire; the analyst infers state by following the handshake, flags, ACKs, and FIN/RST within the same stream.

Useful display filters:

| Filter | Purpose |
|---|---|
| `tcp.flags.syn == 1 && tcp.flags.ack == 0` | Find initial connection-opening SYNs. |
| `tcp.flags.syn == 1 && tcp.flags.ack == 1` | Find SYN-ACKs. |
| `tcp.flags.fin == 1` | Find FIN segments. |
| `tcp.flags.reset == 1` | Find RST segments. |
| `tcp.analysis.retransmission` | Find retransmissions identified by Wireshark. |
| `tcp.stream == 0` | Follow a specific TCP stream. |

To read a connection, select a packet and use Follow TCP Stream. Look for the first SYN, SYN-ACK, final ACK, data segments, and FIN/RST. Combine chronological order with addresses/ports and packet direction to infer the state at each end.

## 9. Common Misconceptions

- **"A connection has only one shared state."** Each endpoint has its own state; the two sides can be in different states during closing.
- **"LISTEN is an established connection."** LISTEN is a socket waiting for connections; each accepted connection has its own state and endpoint.
- **"SYN_SENT always means the server is not running."** It only indicates that the local endpoint has not completed the handshake; the cause may be in the network, firewall, or server.
- **"CLOSE_WAIT is the peer's state."** CLOSE_WAIT is the local state after the endpoint receives FIN and sends ACK; the local application is still responsible for closing its sending direction.
- **"TIME_WAIT is an error."** TIME_WAIT is a normal part of TCP that helps handle duplicate FINs and old segments.
- **"Wireshark shows the kernel's exact state table."** Wireshark infers behavior from packet captures; internal state must be checked with OS tools.

## Key Takeaways

The TCP state machine describes how each endpoint reacts to application calls, control segments, and timers. Opening a connection typically goes through SYN_SENT, SYN_RECEIVED, and then ESTABLISHED; closing goes through FIN_WAIT, CLOSE_WAIT, LAST_ACK, and TIME_WAIT depending on each side's role. Read the state together with the event causing the transition and cross-check against packet captures. When diagnosing, use states to narrow down questions, then verify with endpoints, flags, sequence/ACK numbers, retransmissions, and application logs.
