# Active Close, Passive Close, and Simultaneous Close

TCP is a bidirectional connection. When an application finishes sending data, it needs to notify the other end that it will not send any more bytes in that direction. TCP uses the **FIN** flag to close each direction of the byte stream; because the two directions are independent, a connection typically requires two FINs to close completely. How the two ends send FIN determines whether it is an **active close**, **passive close**, or **simultaneous close**.

Understanding connection closing patterns helps interpret TCP states such as `FIN_WAIT_1`, `CLOSE_WAIT`, `LAST_ACK`, and `TIME_WAIT`, distinguish normal closing from a `RST` reset, and identify causes when applications hold sockets too long or encounter connection closing errors.

## 1. FIN Closes One Direction of a TCP Stream

TCP provides two independent byte streams: one direction from A to B and one direction from B to A. When A sends `FIN`, A signals that it has finished sending data in the A → B direction. B can still send data in the B → A direction until B also sends FIN.

FIN is a flag in the TCP header and consumes one sequence number, just like one byte in the sequence number space. If FIN is sent in a segment with no data at sequence number `x`, the ACK confirming FIN will have the value `x + 1` (modulo $2^{32}$). If the segment carries `n` bytes of data starting at `x` followed by FIN, the ACK will confirm up to `x + n + 1`. Data can be sent in the same segment as FIN if the application wrote the final data before closing its sending direction.

FIN does not mean the entire application on the other end has finished processing the data. The ACK confirms that the TCP stack received FIN; the application must define its own business-level response if confirmation of completed work is needed.

## 2. Active Close

The first side to send FIN is called the active closer. This can be the client or the server; the role depends on which side finishes sending first. The active closer typically goes through the `FIN_WAIT_1`, `FIN_WAIT_2`, and then `TIME_WAIT` states.

Suppose the client finishes sending data first:

1. The client sends `FIN` and transitions from `ESTABLISHED` to `FIN_WAIT_1`.
2. The server receives FIN and acknowledges it with `ACK`. The client receives the ACK and transitions to `FIN_WAIT_2`.
3. The server can continue sending data in the remaining direction. When the server finishes, it sends FIN.
4. The client receives FIN, sends the final ACK, and transitions to `TIME_WAIT`.
5. After the `TIME_WAIT` duration expires, the client transitions to `CLOSED`.

```mermaid
sequenceDiagram
    participant C as Client (Active Close)
    participant S as Server (Passive Close)
    C->>S: FIN (C: ESTABLISHED → FIN_WAIT_1)
    S->>C: ACK (C: FIN_WAIT_1 → FIN_WAIT_2)
    Note over S: CLOSE_WAIT; application can still send data
    S->>C: Remaining data (if any)
    S->>C: FIN (S: CLOSE_WAIT → LAST_ACK)
    C->>S: ACK (C: FIN_WAIT_2 → TIME_WAIT)
    Note over C: Wait 2MSL then CLOSED
    Note over S: Receive final ACK → CLOSED
```

This is the common conceptual sequence. In practice, the ACK segment can be combined with data or the FIN in the opposite direction. Therefore, TCP closing is often described as a four-step exchange, though the number of observed packets may be fewer or more depending on when applications send data and how TCP coalesces flags.

### States of the Active Closer

| State | Meaning |
|---|---|
| `ESTABLISHED` | Connection is exchanging data bidirectionally |
| `FIN_WAIT_1` | Sent FIN, waiting for FIN to be ACKed or to receive FIN from the peer |
| `FIN_WAIT_2` | Own FIN has been ACKed; waiting for peer to send FIN to close the remaining direction |
| `TIME_WAIT` | Received peer's FIN and sent final ACK; waiting for 2MSL to expire |
| `CLOSED` | No TCP connection state remains |

`FIN_WAIT_2` is not necessarily an error. The peer may still need time to send a response or finish processing. However, if the peer application never sends FIN, the connection can remain in `FIN_WAIT_2` for a long time; the operating system may apply a specific timeout to this state.

## 3. Passive Close

The side that receives FIN first is the passive closer. While in `ESTABLISHED`, it receives FIN and sends an ACK. TCP transitions to `CLOSE_WAIT`, indicating that the peer's sending direction is closed, while its own sending direction remains open.

The application on the passive close side can read all data received by TCP before FIN. Once processing is complete and there is no more data to send, the application closes its sending direction; TCP sends FIN and transitions to `LAST_ACK`. Upon receiving the ACK for this FIN, TCP transitions to `CLOSED`.

```mermaid
stateDiagram-v2
    [*] --> ESTABLISHED
    ESTABLISHED --> CLOSE_WAIT: Receive FIN / send ACK
    CLOSE_WAIT --> LAST_ACK: Application closes sending direction / send FIN
    LAST_ACK --> CLOSED: Receive ACK for FIN
    CLOSED --> [*]
```

### Why Is Prolonged CLOSE_WAIT Notable?

`CLOSE_WAIT` typically indicates that the TCP stack has received FIN and notified the application that the peer will send no more data. The application is still holding the socket open because it has not called the close-sending operation or released the socket.

A few `CLOSE_WAIT` connections for a short time is normal. If the count rises continuously and does not drop, check whether the application forgot `close()`/`shutdown()` in error-handling paths, is waiting on a non-terminating task, or is holding socket references too long. This is usually a sign of application socket lifecycle management issues.

## 4. Simultaneous Close

Simultaneous close occurs when both ends send FIN before receiving FIN from the other end. This case is less common than active/passive close, but TCP still handles it.

For example, A and B both finish sending at nearly the same time:

1. A sends FIN and enters `FIN_WAIT_1`.
2. B also sends FIN and enters `FIN_WAIT_1`.
3. A receives B's FIN, sends ACK, and transitions to `CLOSING` because A's FIN has not yet been ACKed.
4. B receives A's FIN, sends ACK, and also transitions to `CLOSING`.
5. When each side receives the ACK acknowledging its own FIN, it transitions to `TIME_WAIT`.
6. After 2MSL, each side leaves `TIME_WAIT` and transitions to `CLOSED`.

```mermaid
sequenceDiagram
    participant A as Endpoint A
    participant B as Endpoint B
    A->>B: FIN (A: FIN_WAIT_1)
    B->>A: FIN (B: FIN_WAIT_1)
    A->>B: ACK (A: CLOSING)
    B->>A: ACK (B: CLOSING)
    Note over A,B: Upon receiving ACK for own FIN, each endpoint enters TIME_WAIT
    Note over A,B: After 2MSL, transition to CLOSED
```

In some cases, FIN and ACK may arrive in a different order or be combined in the same segment. It is important to distinguish two events: receiving the peer's FIN and receiving the ACK for one's own FIN. When both ends have sent FIN before receiving the opposite FIN, the `CLOSING` state can appear.

## 5. Half-Close: Closing One Direction While Still Receiving Data

Because TCP is full-duplex, an application can stop sending while continuing to receive. This is called **half-close**.

For example, a client finishes sending a request to a server and calls `shutdown(socket, SHUT_WR)` on a POSIX system. The operating system sends FIN in the client → server direction. The client can still call `recv()` to read the response from the server. After the server finishes sending the response and closes its sending direction, the client receives FIN and completes closing the connection.

```text
Client                            Server
Send request --------------------> Receive request
FIN (no more sending) -----------> ACK
Read response <------------------- Send response
Receive FIN <--------------------- FIN
ACK -----------------------------> Receive ACK
```

Half-close is useful when the application protocol uses the end of the sending stream as a signal meaning "entire request sent," while still needing to receive results. For example, a client sends the entire input content and then half-closes the write direction so the server knows no more request bytes remain, then waits for the response.

Socket APIs may represent this behavior differently. On POSIX, `shutdown(fd, SHUT_WR)` closes the sending direction while keeping the receiving direction; `SHUT_RD` disables receiving at the API level; `SHUT_RDWR` disables both directions. Calling `close()` releases the file descriptor; final TCP behavior also depends on descriptor references, pending data, and options like `SO_LINGER`.

## 6. TIME_WAIT and the Role of 2MSL

`TIME_WAIT` normally appears on the side sending the final ACK in an active close. In a simultaneous close, both ends can enter TIME_WAIT. This state is a normal part of TCP, not an automatic sign of a connection leak.

TCP holds the TIME_WAIT state for approximately **2MSL** (twice the Maximum Segment Lifetime) in the protocol model. The main purposes include:

1. **Ensuring the final ACK has a chance to be resent:** if the final ACK is lost, the peer can retransmit FIN. The end in TIME_WAIT still has state to receive the repeated FIN and send the ACK again.
2. **Preventing old segments from causing confusion with a new connection:** delayed segments from the old connection have time to disappear before the same address/port tuple is reused in a way that could cause confusion.

MSL is the time limit a segment can exist in the network in the TCP model; actual timeout values and implementations can differ across operating systems. You should not assume TIME_WAIT is always the same fixed number of seconds on every platform.

A server with many short-lived connections can have many TIME_WAIT sockets. This is usually normal because each closed connection still needs to retain state during the wait period. If pressure needs to be reduced, first consider connection reuse, connection pooling, and connection lifecycle design. Do not arbitrarily disable TIME_WAIT or tweak system parameters without understanding the impact on delayed segments and endpoint reuse.

## 7. Normal Closing with FIN vs. Aborting with RST

FIN indicates that one end has finished sending data in one direction. TCP can still acknowledge received data and allow the remaining direction to continue operating. This is a graceful close.

`RST` (Reset) has a different meaning: it resets the connection immediately. RST can appear when a port has no listening service, when an application or OS aborts a connection, or when a network device actively rejects it. Upon receiving RST, an application usually receives an error like `ECONNRESET` (error name depends on the OS) rather than receiving a FIN to end the stream gracefully.

| Characteristic | FIN | RST |
|---|---|---|
| Meaning | Closes one sending direction | Resets/aborts connection state |
| Can continue receiving data in the other direction? | Yes, until the other direction closes | Usually no; connection is aborted |
| Normal termination | Has ACK and FIN from both directions | Reset, no bidirectional FIN sequence |
| Pending data | TCP completes transmission/ACK per state before closing | May be discarded or not fully received by the application |

RST is not necessarily evidence of an attack. When diagnosing, identify who sent the RST, when it was sent, the socket state, and application logs. An RST from a server upon receiving SYN on a port with no listening service is different from an RST appearing mid-session during data transfer.

## 8. TCP States During Connection Closing

The table below summarizes common states during the closing process:

| State | Typical Event | Role |
|---|---|---|
| `FIN_WAIT_1` | Sent FIN, waiting for ACK or FIN from peer | Active closer |
| `FIN_WAIT_2` | Own FIN has been ACKed, waiting for peer's FIN | Active closer |
| `CLOSE_WAIT` | Received FIN and sent ACK; application has not closed sending direction yet | Passive closer |
| `LAST_ACK` | Passive closer sent final FIN, waiting for ACK | Passive closer |
| `CLOSING` | Both sent FIN; received peer's FIN but own FIN not yet ACKed | Simultaneous close |
| `TIME_WAIT` | Sent final ACK after receiving peer's FIN | Usually active closer; can be both sides in simultaneous close |
| `CLOSED` | No connection state remaining | Completed |

Overview diagram for active close and passive close:

```mermaid
stateDiagram-v2
    state "Active Close" as Active {
        [*] --> A_EST: ESTABLISHED
        A_EST --> FIN_WAIT_1: Send FIN
        FIN_WAIT_1 --> FIN_WAIT_2: Receive ACK for FIN
        FIN_WAIT_1 --> CLOSING: Receive FIN before ACK for own FIN
        CLOSING --> TIME_WAIT: Receive ACK for own FIN
        FIN_WAIT_2 --> TIME_WAIT: Receive FIN / send ACK
        TIME_WAIT --> [*]: 2MSL expires
    }
    state "Passive Close" as Passive {
        [*] --> P_EST: ESTABLISHED
        P_EST --> CLOSE_WAIT: Receive FIN / send ACK
        CLOSE_WAIT --> LAST_ACK: Application closes sending direction / send FIN
        LAST_ACK --> [*]: Receive ACK for FIN
    }
```

Actual state transitions also include branches for retransmission, FIN arriving before or after ACK, timeouts, and resets. The table and diagram focus on the normal closing flow for readability; when analyzing packet captures, correlate each segment with the specific state of each endpoint.

## 9. Diagnosing Connection Closing Issues

When an application or server has many sockets in closing states, check both kernel state and packet sequence. Some useful commands:

```bash
# View TCP connections and states
ss -tan

# Count connections by state
ss -tan | awk 'NR > 1 {count[$1]++} END {for (state in count) print state, count[state]}'

# Capture FIN, RST, and related segments on service port
sudo tcpdump -nn -i any 'tcp port 443 and (tcp[tcpflags] & (tcp-fin|tcp-rst) != 0)'
```

On Windows PowerShell:

```powershell
Get-NetTCPConnection |
    Group-Object State |
    Sort-Object Count -Descending |
    Select-Object Name, Count

Get-NetTCPConnection -State CloseWait
Get-NetTCPConnection -State TimeWait
```

In Wireshark, the following display filters help observation:

| Filter | Purpose |
|---|---|
| `tcp.flags.fin == 1` | Find segments with FIN |
| `tcp.flags.reset == 1` | Find segments with RST |
| `tcp.flags.ack == 1 && tcp.flags.fin == 1` | Find FIN sent with ACK |
| `tcp.analysis.retransmission` | Find TCP segments identified as retransmissions |
| `tcp.stream eq 0` | Limit to a specific TCP stream (change number to the stream to inspect) |

### Interpreting Common Symptoms

- **Many `CLOSE_WAIT` sockets:** the peer sent FIN, but the local application has not closed the socket/sending direction. Check code paths, pending tasks, and exception handling to find where `close()` or `shutdown()` is missing.
- **Many `FIN_WAIT_2` sockets:** the local machine sent FIN and received ACK, but the peer has not sent FIN. Check whether the peer application finishes the protocol and closes its sending direction; also check OS timeouts.
- **Many `TIME_WAIT` sockets:** usually a result of many short-lived connections that this machine actively closed. Determine connection creation rate, the endpoint responsible for active close, and whether connection pooling can be used.
- **Seeing retransmitted FINs:** the ACK for FIN may have been lost or the peer has not responded. Check packet captures at both ends and the ACK path.
- **Seeing mid-session RST:** determine which side sent RST, whether the application aborted the socket, the process terminated abnormally, or an intermediate device reset the connection.
- **Application reports error after sending FIN:** the application may have closed the sending direction while still needing to read a response; check whether it accidentally closed the entire socket instead of half-closing.

A capture on one side only shows what that interface observed. If FIN leaves machine A but is not seen at machine B, capture on both ends or inspect intermediate devices to locate packet loss. Also remember that FIN/ACK belong to the TCP layer; application transaction completion must be confirmed by the application protocol.

## 10. Application Design Principles

Applications should clearly define which side is responsible for ending the exchange, when data transmission is complete, and when half-close is needed. For request/response protocols, you can finish sending the request, half-close the write direction, and continue reading the response if the server protocol supports this approach. For reused connections, only close when no more work remains or when lifecycle policy requires it.

Always handle cases where the peer closes first, the peer resets, timeouts occur, data remains in buffers, and errors occur during closing. Ensure sockets are released on both success and error paths. When seeing `CLOSE_WAIT`, check for unclosed sockets in the application; when seeing `TIME_WAIT`, determine whether this is a normal result of active close; when seeing `RST`, investigate the cause of connection abort.

FIN closes one direction in an orderly manner, RST aborts connection state, and active/passive/simultaneous close describe the order in which both ends exchange FIN. Distinguishing these concepts helps manage sockets properly, avoid resource leaks, and read TCP states accurately when troubleshooting.