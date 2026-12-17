# ESTABLISHED

`ESTABLISHED` is the TCP state indicating that the handshake is complete and the two endpoints can exchange data. In this state, TCP maintains sequence numbers, acknowledgment numbers, send/receive buffers, and the control mechanisms required to provide a reliable, ordered byte stream in both directions.

This is the state in which a TCP connection spends most of its active lifetime. However, seeing `ESTABLISHED` does not guarantee that the application is actively processing requests, that the peer is still healthy, or that data has been read by the remote application. This state only reflects the state of the connection in the TCP stack at the moment of observation.

## 1. When Does a Connection Enter ESTABLISHED?

In a normal handshake, one endpoint performs an active open and sends SYN; the other endpoint is in a passive open in the `LISTEN` state.

```mermaid
sequenceDiagram
    participant C as Client
    participant S as Server
    C->>S: SYN, Seq=x
    S->>C: SYN-ACK, Seq=y, Ack=x+1
    C->>S: ACK, Seq=x+1, Ack=y+1
    Note over C,S: Both transition to ESTABLISHED
```

- The active opener is typically in `SYN-SENT`. Upon receiving a valid SYN-ACK, it sends an ACK acknowledging the peer's SYN and transitions to `ESTABLISHED`.
- The passive opener is typically in `SYN-RECEIVED`. Upon receiving the final ACK of the handshake, it transitions to `ESTABLISHED`.

After the handshake completes, both sides have synchronized their initial sequence numbers and acknowledged each other's SYN. A TCP connection is identified by the TCP protocol along with the 4-tuple of source and destination IP addresses and ports. Thus, a server can hold many `ESTABLISHED` connections sharing the same service port, as long as their remote endpoints differ.

`ESTABLISHED` is a per-endpoint state. For a very brief period, due to packet propagation and processing delays, the two ends might not observe the same state simultaneously. Once the handshake finishes on both sides, each side can send and receive data.

## 2. How Does TCP Operate in ESTABLISHED?

TCP provides a full-duplex byte stream. Each transmission direction has its own sequence numbers. Sequence numbers count bytes in the stream, not individual `send()` calls or IP packets.

Suppose the client sends 500 bytes starting at sequence number `1001`. Segments may be split or coalesced during transmission; if the server receives all those bytes contiguously, it can acknowledge with `ACK=1501`, meaning the next byte the server expects is `1501`.

```text
Client -> Server: Seq=1001, Len=500
Server -> Client: ACK=1501

ACK=1501 acknowledges that contiguous bytes before 1501 have been received by TCP.
```

Key mechanisms in this state:

- **Sequence numbers** identify byte positions in the stream and help TCP detect missing, duplicate, or out-of-order data.
- **ACK (Acknowledgment)** confirms contiguous received data. TCP typically uses cumulative ACKs; SACK can additionally report out-of-order blocks of data received.
- **Retransmission** resends unacknowledged data when TCP detects packet loss via timeout or other appropriate signals.
- **Flow control** uses the receive window (rwnd) so the receiver advertises the amount of data it can accept.
- **Congestion control** adjusts the sending rate according to network conditions to limit congestion.

An ACK is not a business-logic acknowledgment. If a client sends a payment command, a TCP ACK only indicates that the data was received by the server's TCP stack according to protocol rules; it does not prove that the server application processed the payment successfully. To know the outcome, the client needs an application-layer response.

## 3. Two Independent Transmission Directions

Because TCP is full-duplex, the client and server can send data simultaneously. Each side maintains sequence numbers for bytes it sends and ACKs for bytes received from the peer.

```mermaid
sequenceDiagram
    participant C as Client
    participant S as Server
    C->>S: Byte stream A (Seq in C → S direction)
    S->>C: Byte stream B (Seq in S → C direction)
    S-->>C: ACK acknowledging bytes from C
    C-->>S: ACK acknowledging bytes from S
    Note over C,S: Two byte streams operate independently
```

This means one side sending data does not remove the other side's ability to send. An application protocol may impose request/response rules, but TCP does not require one side to wait until the other finishes sending.

TCP also does not preserve message boundaries. If an application calls `send()` three times, the receiving side may read the data in one or several `recv()` calls of different sizes. The application must define framing, such as a length prefix, delimiter, or structured message format.

## 4. Flow Control: Protecting the Peer's Receiving Capacity

The receive window (rwnd) is the amount of data the receiver advertises it can accept without requiring the application to drain existing data from the buffer. The sender must respect this window so it does not overflow the receive buffer.

For example, a server advertises a receive window of `32,768` bytes. That indicates the server can currently accept a corresponding amount of data under the negotiated TCP window interpretation. As the server application reads data from the buffer, the window can be updated to allow the client to send more.

If the receiving application processes slowly, the receive buffer can fill up and the server advertises a **zero window** (`rwnd=0`). The client must pause sending new data beyond the permitted limit. TCP may use a persist timer and window probes to check when the window reopens, avoiding an indefinite stall if a window update is lost.

Flow control protects the receiver. It is distinct from congestion control, which protects the network from excessive load.

## 5. Congestion Control and In-Flight Data

Congestion control regulates how much data TCP can put onto the network before needing acknowledgments. A TCP sender maintains a congestion window (cwnd), which typically changes according to the algorithm and congestion signals.

In a simplified model, the limit on unacknowledged data a sender can transmit is bounded by the smaller of the receive window and the congestion window:

\[
\text{Send Window} \approx \min(\text{rwnd},\text{cwnd})
\]

This is a general model; details such as window scaling, in-flight data, SACK, and congestion control algorithms affect the actual calculation.

If packets are lost, TCP can retransmit. Depending on the loss signal and algorithm in use, congestion control may reduce cwnd to lower network load. Thus, a connection still in `ESTABLISHED` with low throughput may be caused by packet loss, high RTT, a small receive window, or a reduced congestion window.

## 6. Sockets and Applications in the ESTABLISHED State

Applications interact with TCP through the socket API. After `connect()` completes on the client or `accept()` returns on the server, the application uses the connected socket to read and write data.

| API | Role in an Established Connection |
| --- | --- |
| `send()` / `sendall()` | Enqueues bytes into the socket's send stream |
| `recv()` | Reads a portion of currently available bytes from the receive stream |
| `shutdown(SHUT_WR)` | Closes the socket's sending direction; TCP initiates sending FIN once previously sent data is processed in order |
| `close()` | Closes the socket on the application side; how TCP terminates depends on state and socket configuration |
| `getsockname()` | Inspects the local address/port of the socket |
| `getpeername()` | Inspects the peer address/port of the socket |

A successful `send()` call usually only indicates that data was accepted into the local send buffer. It does not mean all bytes have reached the other host or been read by the peer application. TCP continues transmission and ACK processing in the background.

For example, a client sends data and then reads a reply:

```python
import socket

with socket.create_connection(("example.com", 9000), timeout=5) as sock:
    sock.sendall(b"STATUS\n")
    response = sock.recv(4096)
    print(response.decode("utf-8", errors="replace"))
```

The example illustrates an established socket stream. A real application protocol must define the request/response format and how to read a complete message; a single `recv()` is not guaranteed to return the entire response.

## 7. ESTABLISHED Does Not Equal a Healthy Application

The `ESTABLISHED` state indicates that TCP still maintains the connection state. It is not an application health-monitoring mechanism. Common scenarios include:

- The peer process is hung or not reading from the socket, while the peer's OS still holds the TCP connection.
- A network device or host powers off abruptly; the other side has not detected it yet because it has not sent data or hit a timeout.
- A firewall silently drops state or packets; the endpoint may still display `ESTABLISHED` until activity triggers failure detection.
- The application keeps a connection open for a long time without exchanging data; this can be normal design for a connection pool or persistent-connection protocol.

TCP keepalive can send probes when a connection is idle to detect an unresponsive peer, though it usually needs to be enabled/configured and default timers can be long. Keepalive does not replace application-layer health checks. Systems that need to detect a service failing to process requests should implement application-layer timeouts and check messages.

## 8. Causes for a Connection Leaving ESTABLISHED

A connection can leave `ESTABLISHED` in several ways:

| Event | Typical Progression |
| --- | --- |
| One side calls orderly shutdown/close | FIN is sent; the connection goes through states such as `FIN-WAIT-1`, `CLOSE-WAIT`, `FIN-WAIT-2`, `LAST-ACK`, and `TIME-WAIT` depending on role |
| Application or OS aborts the connection | An RST may be emitted and the peer receives a reset error |
| Prolonged packet loss | TCP retransmits per timers; eventually it may abandon the connection per OS policy |
| Peer reboots or disappears | May receive RST if there is a response; if silent, failure detection may take time |
| Application-layer timeout | The application may actively close the socket; timeout itself is not automatically a TCP state |

FIN closes one sending direction. When a side receives FIN, its application may read EOF while still sending data in the reverse direction until it closes as well. Therefore, seeing one FIN does not necessarily mean the connection is completely closed.

## 9. Observing ESTABLISHED with System Tools

On Linux, `ss` can filter TCP sockets currently in `ESTABLISHED`:

```bash
# List established TCP connections
ss -tn state established

# Display process owning the socket (may require appropriate privileges)
ss -tnp state established

# Also display TCP timers
ss -tino state established
```

On Windows, use:

```powershell
netstat -ano | findstr ESTABLISHED
```

The PID in the output helps associate a socket with its owning process. Cross-check local address, foreign address, and ports to identify the exact flow. A server can have many `ESTABLISHED` lines with the same local port because each line represents a different peer.

In Wireshark, the following filter helps find packets belonging to one TCP connection:

```text
tcp.stream eq 0
```

Stream number `0` is just an example; select the relevant stream in your capture. You can use Follow TCP Stream to view the reassembled bidirectional data while inspecting individual packets for sequence numbers, ACKs, windows, retransmissions, and FIN/RST.

## 10. Troubleshooting When a Socket Is ESTABLISHED

| Symptom | Possible Cause | Direction to Check |
| --- | --- | --- |
| Connection `ESTABLISHED` but requests get no reply | Peer application hung, application protocol waiting for more data, or response errored | Logs on both sides, framing, timeouts, and Follow TCP Stream |
| Many TCP retransmissions | Packet loss, faulty link, or congestion | Sequence/ACK, RTT, packet captures at both ends, interface stats |
| Receive window drops to 0 | Receiving application not reading fast enough or buffer full | `tcp.window_size`, application read rate, receive buffer, and window probes |
| Low throughput without zero window | High RTT, small congestion window, packet loss, or application bottleneck | Retransmissions, RTT, SACK, cwnd if exposed by tools, and application logs |
| Connection vanishes after an idle period | Keepalive, firewall/NAT idle timeout, or peer lost | Keepalive timers, network device timeouts, and captures at both ends |
| Connection receives unexpected RST | Peer or middlebox reset the stream | Identify RST source, socket state, and system logs |

Practical checklist:

1. Identify the exact socket by IP, local port, remote port, and PID.
2. Check current state at both ends; confirm whether the connection is still `ESTABLISHED` or one side has transitioned.
3. Capture packets in both directions and inspect ACKs, sequence numbers, receive windows, retransmissions, FIN, or RST.
4. If packets are ACKed but the application does not respond, check the application protocol, processing queues, and process logs.
5. If packets do not arrive or are not ACKed, check routing, firewalls, NAT, and link quality.

## 11. Points to Remember

- `ESTABLISHED` appears after the TCP handshake completes; both endpoints can send and receive data.
- TCP maintains an ordered byte stream per direction; boundaries of `send()` calls are not preserved on the receiving side.
- ACK confirms bytes were received by TCP, not that the application processed business logic.
- Flow control uses the receive window to protect the receive buffer; congestion control regulates sending rate to protect the network.
- A successful `send()` does not prove the peer received or read all data.
- An `ESTABLISHED` connection may be idle or the peer may no longer be processing requests; keepalive and application-layer health checks address different goals.
- When diagnosing, combine socket state, PID, sequence/ACK, windows, retransmissions, FIN/RST, and application logs.
