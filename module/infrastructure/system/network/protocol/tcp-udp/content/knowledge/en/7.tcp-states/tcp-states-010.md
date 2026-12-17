# Correlating States at Both Ends Across a Connection Session

## Lesson Objectives

After this lesson, you will be able to:

- Explain why the same TCP connection can be represented by two different states at the two endpoints.
- Correlate client and server states during handshake, data transfer, and connection closing.
- Distinguish a LISTEN socket from a specific connection socket on the server.
- Reconstruct states at both ends from a sequence of SYN, SYN-ACK, ACK, data, FIN, and RST.
- Use socket tables and Wireshark to find where state progression on the two ends diverges from expectations.

## 1. One Connection, Two Local Perspectives

TCP stores state at each endpoint. Each host tracks its socket and local state based on the events it has processed: application calls, received segments, and timers. Therefore, a connection does not have a single shared state label across both machines.

For example, when the client sends FIN to end its sending direction, the client may transition to `FIN_WAIT_1`. When the server receives FIN and acknowledges it, the server transitions to `CLOSE_WAIT`. These two different states describe the same valid connection: the client is waiting for the server to end the remaining sending direction, while the server has received EOF yet the server application has not closed its sending direction.

When correlating, first identify the exact two endpoints and observation direction. A TCP connection is typically identified by the packet direction's 5-tuple: TCP protocol, source IP, source port, destination IP, and destination port. In the reverse direction, source and destination addresses/ports swap. Only by comparing sockets with the same endpoint pair do you avoid confusing two different connections.

~~~mermaid
flowchart LR
    A[Client A<br/>TCP local endpoint] <-->|One TCP connection<br/>two independent byte streams| B[Server B<br/>TCP remote endpoint]
    A --> SA[Local state A]
    B --> SB[Local state B]
~~~

The state displayed by tools like `ss` or `Get-NetTCPConnection` is the local socket state on the machine running the tool. A client cannot directly read the server's state table simply by viewing local sockets; it requires server access or inference from packet captures and logs.

## 2. Distinguishing a Listening Socket from Connection Sockets on the Server

A server typically has a listening socket on a service port, such as TCP/443. This socket is in the `LISTEN` state. When SYN arrives, TCP creates state for the new connection; the listening socket continues waiting for other connections.

For a connection request being processed, the server can have a separate socket/TCB in `SYN_RECEIVED`. After the handshake completes, the accepted socket is in `ESTABLISHED`. The listening socket remains in `LISTEN` until the application closes it.

~~~mermaid
flowchart TD
    L[Service socket TCP/443<br/>LISTEN]
    S1[Client A connection<br/>SYN_RECEIVED then ESTABLISHED]
    S2[Client B connection<br/>SYN_RECEIVED then ESTABLISHED]
    C1[Client A]
    C2[Client B]
    C1 --> S1
    C2 --> S2
    L --> S1
    L --> S2
~~~

Thus, on the same server you can simultaneously see one `LISTEN` socket and many `ESTABLISHED` sockets, each connection socket having its own address/port pair. You should not compare the `LISTEN` state of the service socket with the client-side connection state as if they were two ends of the same TCB.

## 3. Correlating States During the Handshake

Suppose client A actively connects to listening server B. The table below describes the state of the **specific connection** at each moment, not B's LISTEN socket.

| Event Just Occurred | State on Side A (Client) | State on Side B (Server Connection) | Explanation |
|---|---|---|---|
| Before opening connection | CLOSED | LISTEN on service socket | A has no connection; B waits for new connections. |
| A sends SYN | SYN_SENT | LISTEN; new connection not yet created on B if SYN has not arrived | A is waiting for a reply. |
| B receives SYN and sends SYN-ACK | SYN_SENT | SYN_RECEIVED | B created connection state and awaits final ACK. |
| A receives SYN-ACK, sends ACK | ESTABLISHED | SYN_RECEIVED until ACK arrives at B | A completed locally; B has not yet processed final ACK. |
| B receives final ACK | ESTABLISHED | ESTABLISHED | Both endpoints have completed the handshake. |

~~~mermaid
sequenceDiagram
    participant A as Client A
    participant B as Server B
    Note over A: CLOSED
    Note over B: LISTEN
    A->>B: SYN
    Note over A: SYN_SENT
    B->>A: SYN-ACK
    Note over B: SYN_RECEIVED
    A->>B: ACK
    Note over A: ESTABLISHED
    Note over B: ESTABLISHED after receiving ACK
~~~

An easy detail to miss is that after A sends the final ACK, A can already be in `ESTABLISHED` while B stays in `SYN_RECEIVED` until the ACK actually arrives and is processed. If the ACK is lost, B may retransmit SYN-ACK; A, already in `ESTABLISHED`, can reply with ACK again. That is why a capture on only one end sometimes fails to show the exact transition timing at the other end.

## 4. Correlating States During Data Transfer

After the handshake completes, both A and B are normally in `ESTABLISHED`. Each direction has its own sequence numbers and acknowledgment numbers. An ACK sent by A acknowledges data sent by B; an ACK sent by B acknowledges data sent by A.

For example, A sends 400 bytes of data to B. B receives them all and sends an ACK acknowledging the next byte. Both remain in `ESTABLISHED`; active data transmission in one direction does not create a new TCP state.

| Scenario | State A | State B | Interpretation |
|---|---|---|---|
| No data currently in flight | ESTABLISHED | ESTABLISHED | Connection is open and ready to exchange data. |
| A sends data, B receives and ACKs | ESTABLISHED | ESTABLISHED | ACKs advance in the byte stream; connection state does not change. |
| B sends data simultaneously | ESTABLISHED | ESTABLISHED | TCP supports independent bidirectional transfer. |
| One side is retransmitting segments | Usually still ESTABLISHED | Usually still ESTABLISHED | Retransmission recovers missing data without changing connection state on its own. |

If a tool shows `ESTABLISHED`, that only means TCP has established the connection. It does not prove the application is processing requests correctly, that data reached business logic, or that there are no retransmissions. Also check ACKs, receive windows, response times, and application logs.

## 5. Correlating States During One-Direction Closing

Suppose A actively ends its sending direction first, while B still needs to send the rest of the response. This is a half-close example:

1. A sends FIN and transitions to `FIN_WAIT_1`.
2. B receives FIN, sends ACK, and transitions to `CLOSE_WAIT`.
3. A receives the ACK for its own FIN and transitions to `FIN_WAIT_2`.
4. B can still send response data; A still receives that data even though sending direction A→B is closed.
5. When B finishes, B sends FIN and transitions to `LAST_ACK`.
6. A receives FIN, sends ACK, and transitions to `TIME_WAIT`.
7. B receives the final ACK and transitions to `CLOSED`; A stays in `TIME_WAIT` until the wait expires.

~~~mermaid
sequenceDiagram
    participant A as Client A
    participant B as Server B
    Note over A,B: ESTABLISHED / ESTABLISHED
    A->>B: FIN
    Note over A: FIN_WAIT_1
    Note over B: CLOSE_WAIT after receiving FIN
    B-->>A: ACK for FIN
    Note over A: FIN_WAIT_2
    B->>A: Final response data
    A-->>B: ACK data
    B->>A: FIN
    Note over B: LAST_ACK
    Note over A: TIME_WAIT after sending ACK
    A-->>B: Final ACK
    Note over B: CLOSED
~~~

| Milestone | State A | State B | Key Note |
|---|---|---|---|
| Active connection | ESTABLISHED | ESTABLISHED | Both directions are open. |
| A sends FIN, B receives FIN | FIN_WAIT_1 | CLOSE_WAIT | A closed send direction; B received EOF from A. |
| B acknowledges FIN | FIN_WAIT_2 | CLOSE_WAIT | A awaits B's FIN; B's application can still send data. |
| B sends FIN | TIME_WAIT after A receives FIN and ACKs | LAST_ACK | B closed send direction and awaits final ACK. |
| B receives final ACK | TIME_WAIT | CLOSED | A holds wait state; B has terminated. |
| 2 MSL expires on A | CLOSED | CLOSED | No active connection state remains on either end. |

These milestones describe a common sequence. ACKs can be combined with data or FIN; if packets are lost, retransmissions and wait intervals will keep states alive longer.

## 6. When Both Sides Close Nearly Simultaneously

If both A and B call close nearly at the same time, each side can send FIN while in `ESTABLISHED`. When each side receives the peer's FIN before receiving the ACK for its own FIN, both can transition to `CLOSING`. When the ACK for the local FIN arrives, each side transitions to `TIME_WAIT`.

In the case where the peer's FIN arrives in a segment that also ACKs the local FIN, the endpoint can transition directly from `FIN_WAIT_1` to `TIME_WAIT`. Therefore, not every connection has one side in `FIN_WAIT_2` and the other in `CLOSE_WAIT`.

~~~mermaid
sequenceDiagram
    participant A as Endpoint A
    participant B as Endpoint B
    A->>B: FIN (A: FIN_WAIT_1)
    B->>A: FIN (B: FIN_WAIT_1)
    Note over A,B: Each side receives FIN before ACK for its own FIN
    A-->>B: ACK (A: CLOSING)
    B-->>A: ACK (B: CLOSING)
    Note over A,B: Once local FIN ACK is processed, each side enters TIME_WAIT
~~~

Simultaneous close is not an error. When investigating, distinguish it from the case where one side sends FIN and the other waits for application processing in `CLOSE_WAIT`.

## 7. Correlating When RST Occurs or Handshake Is Incomplete

Not every connection passes through `ESTABLISHED`. Some connections are refused or aborted before the handshake finishes.

| Observation on Side A | Observation on Side B or on Path | Possible Interpretation |
|---|---|---|
| A in SYN_SENT and repeatedly resending SYN | B sees no SYN | Packets may be lost or filtered before reaching B; check routes and firewalls. |
| A in SYN_SENT | B receives SYN with no listening service and sends RST | A usually receives RST and connect fails; check port and bind address. |
| A in SYN_SENT | B sends SYN-ACK but A does not receive it | Return path or firewall may drop SYN-ACK; B may retransmit SYN-ACK. |
| A already ESTABLISHED | B still SYN_RECEIVED briefly | Final ACK was sent by A but has not yet arrived or been processed at B. |
| Both A and B ESTABLISHED then one side receives valid RST | RST emitted by peer or middlebox | Connection was reset; identify source and application context. |

RST does not have the same meaning as FIN. FIN performs an orderly close of one direction; RST aborts connection state. When seeing RST in a capture, verify the exact 5-tuple, packet direction, and sequence number validity. A firewall or load balancer can also emit RST, so the packet's source address should be checked against the topology.

## 8. Reconstructing States on Both Ends from a Packet Capture

Wireshark does not directly read the kernel state tables on the two hosts. It shows observed segments; the analyst infers states from event order. The following workflow helps avoid mixing up directions or conflating two different connections:

1. **Identify the stream:** record source/destination IPs, source/destination ports, and protocol. Use `tcp.stream` to keep segments of the same connection together.
2. **Pick one endpoint as A:** fix A as the client or a specific address. When reading reverse-direction packets, swap source/destination positions while keeping endpoint identities consistent.
3. **Build a timeline:** order SYN, SYN-ACK, ACK, data, FIN, and RST chronologically. Note that the capture may not contain every packet.
4. **Update each end's state independently:** only transition the endpoint that emitted or received the corresponding event. For instance, B receiving FIN puts B in CLOSE_WAIT; A only leaves FIN_WAIT_1 when the appropriate ACK/FIN event reaches A.
5. **Cross-check sequence and ACK numbers:** SYN and FIN each consume one sequence number; the ACK for FIN usually equals `Seq(FIN) + 1`. This helps determine whether an ACK actually acknowledges the right FIN.
6. **Check retransmissions and timeouts:** duplicate FINs or SYNs can lengthen the timeline; do not treat retransmitted segments as a new connection if the 5-tuple and sequence numbers show they belong to the old session.
7. **Compare with sockets on both hosts:** if you have access, pull state with `ss` or `Get-NetTCPConnection` on both A and B, and compare at matching timestamps and endpoints.

Useful display filters:

| Filter | Purpose |
|---|---|
| `tcp.stream == 0` | Filter a specific connection. |
| `tcp.flags.syn == 1` | Find SYN and SYN-ACK. |
| `tcp.flags.fin == 1` | Find segments closing one direction. |
| `tcp.flags.reset == 1` | Find connection-reset segments. |
| `tcp.analysis.retransmission` | Find retransmissions identified by Wireshark. |
| `tcp.analysis.duplicate_ack` | Find duplicate ACKs. |

On Linux, use `ss -tanp` to view endpoints, states, and processes if permitted. On Windows, use:

    Get-NetTCPConnection | Select-Object LocalAddress,LocalPort,RemoteAddress,RemotePort,State,OwningProcess

Run the tools on both machines close in time if you want a direct comparison. If you only have access to one machine, clearly note which states were directly observed and which were inferred from captures.

## 9. Timeline Reading Exercise

Suppose a capture has the following events in order:

| Order | Packet or Event |
|---:|---|
| 1 | A → B: SYN |
| 2 | B → A: SYN-ACK |
| 3 | A → B: ACK |
| 4 | A → B: application data |
| 5 | B → A: ACK acknowledging data |
| 6 | A → B: FIN |
| 7 | B → A: ACK acknowledging FIN |
| 8 | B → A: response data |
| 9 | B → A: FIN |
| 10 | A → B: final ACK |

Fill in the states of A and B after each event. Expected results:

| After Event | State of A | State of B |
|---:|---|---|
| 1 | SYN_SENT | LISTEN (service socket); specific connection has not received SYN yet |
| 2 | SYN_SENT | SYN_RECEIVED |
| 3 | ESTABLISHED after A sends ACK | SYN_RECEIVED until ACK reaches B; then ESTABLISHED |
| 4–5 | ESTABLISHED | ESTABLISHED |
| 6 | FIN_WAIT_1 | CLOSE_WAIT after B receives FIN |
| 7 | FIN_WAIT_2 | CLOSE_WAIT |
| 8 | FIN_WAIT_2 | CLOSE_WAIT |
| 9 | TIME_WAIT after A receives FIN and sends ACK | LAST_ACK |
| 10 | TIME_WAIT | CLOSED after B receives ACK |

B's LISTEN socket continues to exist independently of the connection socket in the example until the application closes the listening service. When the TIME_WAIT timer expires, A transitions back to CLOSED.

## 10. Common Misconceptions

- **"Both ends always have the same state."** Each endpoint transitions when it processes an event itself; network latency causes the two ends' states to differ.
- **"A server has only one state for a service port."** The LISTEN socket and each accepted connection socket have separate states.
- **"As soon as A sends the final ACK, B is immediately ESTABLISHED."** A can transition before the ACK arrives and is processed on B.
- **"CLOSE_WAIT on the client means the server is broken."** CLOSE_WAIT is a state on the host displaying it; you must determine which endpoint received FIN and which application has not closed its sending direction.
- **"FIN from one side removes the ability to send data in the reverse direction."** FIN only terminates the sender's sending direction; half-close allows the remaining direction to continue.
- **"One packet capture is enough to know both kernels' exact state tables."** A capture only shows packets at the observation point; socket tables or logs on each host are needed to confirm internal state.

## Key Takeaways

When reading a TCP session, track two separate state machines while placing them on a single timeline. The handshake typically takes A through SYN_SENT while B goes through SYN_RECEIVED; afterward both enter ESTABLISHED. When A sends FIN, A can be in FIN_WAIT_1/FIN_WAIT_2 while B is in CLOSE_WAIT; when B sends FIN, B enters LAST_ACK while A enters TIME_WAIT. Correlating exact endpoints, packet direction, sequence/ACK numbers, FIN/RST, and socket states on both hosts pinpoints precisely where a connection is stalling.
