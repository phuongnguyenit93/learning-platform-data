# Connection Closing, Half-Close, TIME_WAIT, and Reset

## 1. Why Does TCP Need a Connection Closing Procedure?

TCP provides a reliable, ordered byte stream between two endpoints. A TCP connection supports data transmission in both directions independently. When an application finishes exchanging data, both sides need to announce that they will send no more data, while handling data still sitting in buffers and segments still in transit on the network.

TCP has an orderly closing procedure. Each transmission direction can terminate separately using the **FIN** flag. The receiving side acknowledges FIN with **ACK**; afterward, the other side can still continue sending data in the reverse direction. Once both directions finish, the connection proceeds toward the closed state. One endpoint also retains the **TIME_WAIT** state for a period to handle delayed old segments and FIN retransmissions.

TCP can also be terminated abruptly using **RST (reset)**. RST signals that the connection is aborted immediately without performing a normal FIN/ACK exchange. The application may receive an error instead of a normal EOF.

Understanding these mechanisms helps explain common situations: a client has finished sending a request yet still needs to read the response; a server holds many sockets in CLOSE_WAIT; a client sees many TIME_WAIT entries; or an application reports Connection reset by peer.

In **Computer Science System Foundations**, this topic connects the TCP state machine, socket APIs, processes, kernel buffers, reliable data transfer, and operating network services.

## 2. TCP Is Two Independent Bidirectional Channels

A TCP connection is identified by a four-tuple of addresses and ports:

- Source IP address.
- Source port.
- Destination IP address.
- Destination port.

Both endpoints can send data simultaneously. TCP does not mandate that one side is always the sending client and the other is always the receiving server once the connection is established.

You can picture the connection as two byte streams:

~~~text
Endpoint A                         Endpoint B
    |                                  |
    |---------- byte stream A -> B --->|
    |<--------- byte stream B -> A ----|
    |                                  |
    +----- two independent paths ------+
~~~

When A sends FIN, A only declares that A will send no more bytes in direction A → B. B can continue sending data in direction B → A until B also closes its own sending direction.

This is the basis of **half-close**. Closing one direction does not mean the entire connection has vanished.

## 3. What Does FIN Mean?

FIN is a TCP flag indicating that the sender has finished its byte stream in that direction. FIN is ordered after all data bytes previously sent in the same stream.

When TCP receives a valid FIN:

1. Data bytes preceding FIN are delivered to the application in order.
2. TCP acknowledges FIN with ACK.
3. Once the application has read all received data, a recv() call can return 0 to signal EOF on that receiving direction.
4. The application can still send data in the reverse direction if it has not closed its own sending direction.

FIN also consumes one sequence number in TCP's sequence space, just like SYN. Therefore, the ACK confirming FIN normally has an acknowledgment number equal to the FIN's sequence number plus one.

FIN can accompany a segment containing the final data bytes. Thus, FIN is not necessarily a separate packet carrying only control flags.

## 4. What Does the ACK of a FIN Confirm?

An ACK for FIN confirms that TCP on the receiving side has received the FIN position in the sequence stream. It does not prove that the remote application has finished business processing or written data to disk.

Distinguish the levels of confirmation:

- send() returns success: data has been accepted into the local send buffer per API semantics.
- TCP ACK: the peer's TCP layer has received the corresponding bytes at the transport layer.
- Peer application reads data: the process has retrieved data from the socket receive buffer.
- Peer application commits business logic: the operation has been executed per application logic.
- Data is durably stored: the storage system has fulfilled the corresponding durability contract.

A TCP ACK does not replace an application-layer acknowledgment. If a client needs to know an order was created, the server must return a business response or provide a status query API.

## 5. Standard TCP Closing Procedure: Four-Way Close

In the common case, A initiates closing first:

1. A sends FIN to terminate direction A → B.
2. B acknowledges FIN with ACK.
3. When B finishes sending data, B sends FIN.
4. A acknowledges B's FIN with ACK.

~~~mermaid
sequenceDiagram
    participant A as Endpoint A
    participant B as Endpoint B

    A->>B: FIN
    B-->>A: ACK
    Note over A: A has closed its sending direction
    Note over B: B can continue sending data
    B->>A: FIN
    A-->>B: ACK
    Note over A: A enters TIME_WAIT
    Note over B: B can close completely
~~~

This is commonly called the four-way handshake or four-way close because there are two FINs and two ACKs. In some cases an ACK may be piggybacked with data or another FIN, so the number of observed segments is not always four separate packets.

TCP does not require both applications to call close() at the same time. One side can close its sending direction first and wait for the other side to finish.

## 6. Sequence Number Example During Closing

Suppose A sent its last byte with sequence number 999. The following FIN uses sequence number 1000. When B receives FIN, the next ACK is 1001 because FIN consumes one sequence number.

~~~text
A -> B: FIN, seq=1000
B -> A: ACK, ack=1001

B -> A: FIN, seq=5000
A -> B: ACK, ack=5001
~~~

These numbers are purely illustrative. Actual sequence numbers are initialized per TCP rules and advance by the number of data bytes transmitted. FIN is ordered in the same byte stream, so B cannot see EOF before bytes preceding FIN have been delivered to the stream by TCP.

## 7. TCP States Related to Connection Closing

TCP uses a state machine to manage the connection lifecycle. Key states during closing:

| State | Meaning |
|---|---|
| ESTABLISHED | Both data transmission directions are active |
| FIN_WAIT_1 | Endpoint has sent FIN and is waiting for ACK of FIN or a FIN from the peer |
| FIN_WAIT_2 | Endpoint's FIN has been ACKed; waiting for the peer to send FIN |
| CLOSE_WAIT | Received FIN from peer and ACKed it; local application has not yet closed its sending direction |
| CLOSING | Both sides closed nearly simultaneously; endpoint received FIN before its own FIN was ACKed |
| LAST_ACK | Endpoint in CLOSE_WAIT has sent FIN and is waiting for the final ACK |
| TIME_WAIT | Completed FIN/ACK exchange and holding state for 2MSL |
| CLOSED | No TCP connection remains at that endpoint |

Additionally, LISTEN, SYN_SENT, and SYN_RECEIVED belong to connection establishment. Do not memorize states merely by name; track the FIN, ACK, and RST events driving state transitions.

## 8. State Path When A Actively Closes

When A is in ESTABLISHED and calls close() or shutdown(SHUT_WR) to close its sending direction orderly, TCP normally transitions to FIN_WAIT_1 after sending FIN.

~~~mermaid
stateDiagram-v2
    [*] --> ESTABLISHED
    ESTABLISHED --> FIN_WAIT_1: Send FIN
    FIN_WAIT_1 --> FIN_WAIT_2: Receive ACK of FIN
    FIN_WAIT_2 --> TIME_WAIT: Receive peer FIN, send ACK
    TIME_WAIT --> CLOSED: 2MSL expires
~~~

If the peer sends FIN before the ACK for the local FIN arrives, the endpoint may transition through CLOSING. If FIN and ACK arrive in a different order, the state machine processes them according to the actual TCP events.

TIME_WAIT occurs after the endpoint has sent the final ACK for the peer's FIN. It does not mean the application is still reading or writing data.

## 9. State Path When B Receives FIN First

B receives FIN from A while in ESTABLISHED:

1. B sends an ACK confirming FIN.
2. B's TCP transitions to CLOSE_WAIT.
3. Application B receives EOF after reading all received data.
4. Application B can continue sending a response or remaining data.
5. When application B closes its sending direction, TCP sends FIN and transitions to LAST_ACK.
6. When the ACK for FIN is received, B transitions to CLOSED.

~~~mermaid
stateDiagram-v2
    [*] --> ESTABLISHED
    ESTABLISHED --> CLOSE_WAIT: Receive FIN, send ACK
    CLOSE_WAIT --> LAST_ACK: Application closes sending direction
    LAST_ACK --> CLOSED: Receive ACK of FIN
    CLOSED --> [*]
~~~

CLOSE_WAIT can legitimately exist while an application is processing a request or sending a response. However, if many sockets remain in CLOSE_WAIT abnormally long, inspect whether the application is forgetting to call close().

## 10. What Is Half-Close?

**Half-close** is the state where one endpoint has terminated its sending direction while keeping its receiving direction active.

For example, a client sends a request whose length was not declared upfront. After sending the full request, the client calls shutdown(SHUT_WR). The server reads until EOF and knows the client will send no more bytes in the request. The server can still process the received data and send the response back to the client.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant S as Server

    C->>S: Request bytes
    C->>S: FIN (shutdown write)
    Note over S: recv() reads all data then returns 0
    S->>C: Response bytes
    S->>C: FIN
    C-->>S: ACK
    Note over C: Client receives response and EOF
~~~

Half-close is useful when an application protocol uses EOF to mark end of input. However, if the protocol needs to keep a connection open for multiple requests/responses, use framing such as length prefixes, delimiters, or structured message formats instead of closing the write direction after every request.

## 11. How Do shutdown() and close() Differ?

The socket API provides two operations with different purposes.

| API | Meaning |
|---|---|
| shutdown(fd, SHUT_RD) | Disables receiving at the local application side per platform semantics |
| shutdown(fd, SHUT_WR) | Terminates sending direction; TCP may send FIN after queued data |
| shutdown(fd, SHUT_RDWR) | Disables both communication directions |
| close(fd) | Closes file descriptor; socket is released when no descriptor references remain |

shutdown() changes the socket's communication state without closing the file descriptor. The application still needs close() to release the descriptor.

close() is not a promise that the peer has received or processed every byte. Exact behavior depends on queued data, other descriptor references, SO_LINGER, and the operating system. When half-close is needed, call shutdown(SHUT_WR) explicitly rather than relying on implicit close() details.

If a socket is shared via dup() or fork(), one descriptor can be closed while another descriptor still holds a reference to the same socket. In that case, closing one descriptor does not necessarily terminate the TCP connection.

## 12. C Example: Send Request Completely, Then Read Response

The following example assumes fd is an already-connected TCP socket. The client sends the entire request, calls shutdown(SHUT_WR) to signal end of sending, and then continues reading the response until EOF.

~~~c
#include <sys/types.h>
#include <sys/socket.h>
#include <unistd.h>
#include <errno.h>
#include <stdio.h>

int send_all(int fd, const char *data, size_t length) {
    size_t sent = 0;

    while (sent < length) {
        ssize_t n = send(fd, data + sent, length - sent, 0);

        if (n < 0) {
            if (errno == EINTR) {
                continue;
            }
            return -1;
        }

        if (n == 0) {
            return -1;
        }

        sent += (size_t)n;
    }

    return 0;
}

int exchange(int fd) {
    /* fd is a connected TCP socket; example assumes blocking socket. */
    const char request[] = "QUERY report\n";

    if (send_all(fd, request, sizeof(request) - 1) < 0) {
        perror("send");
        close(fd);
        return 1;
    }

    if (shutdown(fd, SHUT_WR) < 0) {
        perror("shutdown");
        close(fd);
        return 1;
    }

    char buffer[1024];
    for (;;) {
        ssize_t n = recv(fd, buffer, sizeof(buffer), 0);

        if (n > 0) {
            (void)fwrite(buffer, 1, (size_t)n, stdout);
            continue;
        }

        if (n == 0) {
            /* Peer closed its sending direction: EOF received. */
            break;
        }

        if (errno == EINTR) {
            continue;
        }

        perror("recv");
        close(fd);
        return 1;
    }

    close(fd);
    return 0;
}
~~~

In a real program, handle socket creation, connect(), timeouts, task cancellation, and stdout errors. With nonblocking sockets, send() and recv() can also return EAGAIN/EWOULDBLOCK and require poll/epoll or equivalent mechanisms.

On POSIX systems, send() can also raise SIGPIPE if the peer has closed/reset the receiving end; if unhandled, the process may terminate before checking the return value. Production applications must configure SIGPIPE handling or use platform equivalents such as MSG_NOSIGNAL on Linux.

Key point: shutdown(SHUT_WR) does not prevent the client from reading the response. The client only closes the descriptor after finishing reading or deciding to abort the connection.

## 13. What Does EOF from recv() Mean?

For a TCP stream socket, recv() returns 0 when the peer has closed its sending direction and all data prior to the FIN has been read.

That means:

- No new bytes will arrive from the peer in that direction.
- Data already received before FIN may still sit in the receive buffer and must be read completely before recv() returns 0.
- The local endpoint can still send data if its own sending direction has not been shut down or closed.
- EOF does not mean the entire connection is closed on both sides.
- EOF does not prove the peer application has committed or durably saved data.

recv() returning 0 differs from recv() returning -1. A return value of -1 with errno indicates an error; a return value of 0 on a stream indicates normal end of stream.

## 14. In What Order Should Applications Close?

An application-layer graceful shutdown sequence typically includes:

1. Stop accepting new work on the connection.
2. Complete or cancel in-flight requests according to policy.
3. Send the final response or data.
4. Call shutdown(SHUT_WR) if needed to signal no more data will be sent.
5. Continue reading until EOF or a configured close deadline.
6. Call close() to release the descriptor.
7. Log the close outcome and any errors.

Not every application must wait for EOF from the peer. If the protocol allows closing immediately after sending a response, the application can follow a shorter sequence. What matters is that the closing rules fit the protocol and avoid losing responses still needing delivery.

A server can stop calling accept() on new connections first, then drain active connections for a grace period. When the graceful shutdown deadline expires, it can terminate remaining connections per policy.

## 15. What Is TIME_WAIT?

**TIME_WAIT** is the TCP state held after an endpoint has sent the final ACK for the peer's FIN during normal closing. The waiting duration in the classic TCP model is **2MSL** (two Maximum Segment Lifetimes).

MSL is the maximum time a segment can exist in the network according to the protocol model. The exact timer duration is an OS implementation decision and varies; do not assume every operating system uses the same number of seconds.

TIME_WAIT is a kernel TCP-layer state. The application has usually already closed the descriptor and is no longer processing data on that socket.

## 16. Why Does TCP Need TIME_WAIT?

TIME_WAIT solves two primary problems.

### 16.1. Resending the Final ACK If FIN Is Retransmitted

Suppose A sends the final ACK for B's FIN, but that ACK is lost. B does not know its FIN was acknowledged and may retransmit FIN. If A had completely deleted connection state, A could fail to handle that duplicate segment properly.

In TIME_WAIT, A retains enough state to reply with an ACK again when a valid FIN retransmission arrives.

### 16.2. Preventing Old Segments from Affecting a New Connection

Old segments can be delayed or duplicated in the network. Holding TIME_WAIT lets them expire before the same address/port four-tuple is reused in a way that could cause confusion.

~~~mermaid
sequenceDiagram
    participant A as Endpoint A (TIME_WAIT)
    participant B as Endpoint B

    A->>B: Final ACK for FIN
    Note over A: ACK lost
    B->>A: Retransmit FIN
    A-->>B: Resend ACK
    Note over A: Continue holding TIME_WAIT
    Note over B: Receive ACK and close
~~~

TIME_WAIT is therefore a mechanism protecting TCP correctness, not a default sign of a bug or socket leak.

## 17. Which Side Enters TIME_WAIT?

In a normal close procedure, the endpoint that actively closes and sends FIN first usually enters TIME_WAIT after receiving the peer's final FIN and sending ACK.

However, do not assume "the client is always in TIME_WAIT" or "the server is always in TIME_WAIT." Application-layer client/server roles do not decide who actively closes. A server can actively close a connection first; a client can also wait for the server to close.

In a simultaneous close, both endpoints actively send FIN and both can enter TIME_WAIT per the state machine.

## 18. Does TIME_WAIT Consume Resources?

Each TIME_WAIT connection retains a small amount of state in the kernel, even though the application has closed the descriptor. If a service opens and closes a very large number of connections in a short time, the number of TIME_WAIT entries can grow significantly.

This can contribute pressure on:

- Kernel memory used for TCP state.
- Ephemeral source port space when opening many outbound connections to the same destination.
- Ability to bind or reuse an address/port tuple per TCP and OS rules.

TIME_WAIT does not keep an application process or file descriptor open. The kernel holds transport state for the necessary duration.

Before tuning timers or socket options, measure connection counts, connection creation rate, destination targets, and port ranges. Connection pooling, application-level keep-alive, and connection reuse often reduce churn better than trying to eliminate TIME_WAIT.

## 19. TIME_WAIT, SO_REUSEADDR, and SO_REUSEPORT

Two commonly confused socket options:

- **SO_REUSEADDR:** modifies address/port bind rules depending on the operating system. It is commonly helpful when restarting a server and rebinding a listening address, but it is not a command to clear all TIME_WAIT sockets or guarantee arbitrary reuse of the same TCP 4-tuple.
- **SO_REUSEPORT:** on supporting operating systems, allows multiple sockets to bind the same address/port under certain conditions, typically used to distribute connections across multiple listeners. Its purpose differs from SO_REUSEADDR.

Exact bind and reuse details differ across Linux, BSD, macOS, and Windows. Do not copy a socket option configuration without verifying platform semantics.

TIME_WAIT protects TCP from old segments. Disabling or arbitrarily shortening this mechanism can cause hard-to-reproduce bugs.

## 20. How Does CLOSE_WAIT Differ from TIME_WAIT?

These two states are often confused because both contain WAIT in their names.

| State | What Has Each Side Done? | What Is Still Pending? |
|---|---|---|
| CLOSE_WAIT | Peer sent FIN; local kernel ACKed it | Local application has not yet closed its sending direction |
| TIME_WAIT | Endpoint sent final ACK for peer's FIN | Kernel waits for 2MSL to handle retransmissions and old segments |

Many long-lived CLOSE_WAIT sockets usually suggest the application failed to close sockets after the peer finished sending. Inspect code paths handling EOF, error handling, and resource cleanup.

Many TIME_WAIT sockets can be normal behavior when an endpoint actively closes many short-lived connections. Check connection churn rate and port pressure before concluding there is a bug.

## 21. FIN_WAIT_1, FIN_WAIT_2, CLOSING, and LAST_ACK

These states help pinpoint which closing step has not completed:

- **FIN_WAIT_1:** endpoint sent FIN but has not received FIN's ACK; peer may not have received FIN or the ACK was lost.
- **FIN_WAIT_2:** local FIN was ACKed; endpoint is waiting for peer to close its sending direction. This is a valid state during half-close.
- **CLOSING:** both sides closed actively; endpoint received peer's FIN while its own FIN was not yet ACKed.
- **LAST_ACK:** endpoint received FIN from peer, local application closed its sending direction, and endpoint sent final FIN; waiting for ACK.

A long-lived FIN_WAIT_2 socket may result from a peer holding the connection in half-close without sending the remaining FIN. If the application intentionally waits for further data from the peer, that can be valid; otherwise, examine timeouts and protocol logic.

## 22. What Is RST?

**RST (Reset)** is a TCP flag used to abort or reject a connection abruptly. RST does not perform the graceful FIN/ACK close procedure.

Situations where RST may appear:

- A client connects to a port with no listening application; the destination system may return RST.
- An endpoint receives a segment incompatible with connection state and responds with a reset per TCP rules.
- An application closes a socket using abortive close.
- A network device or middlebox actively resets a connection per its policy or state.

Applications typically receive errors such as ECONNRESET or equivalent when reading/writing a reset socket. Exact error codes depend on the API and operating system.

## 23. How Do FIN, RST, and Timeouts Differ?

| Event | Meaning at TCP Layer | Typical Symptom |
|---|---|---|
| FIN | Orderly end of one byte stream direction | Peer reads remaining data then receives EOF |
| RST | Abrupt connection abort or rejection | Application receives a reset error |
| Timeout | Expected response not received within wait interval | Retransmissions followed by timeout error or app deadline expiration |

If a port is closed and the host returns RST, the client can quickly learn the connection was refused. If a firewall silently drops SYN, the client usually waits through retransmission timeouts. Absence of RST does not mean the server is healthy; the network may be dropping packets or blackholing the path.

RST is not a "faster FIN." It changes termination semantics and can discard data waiting to be processed.

## 24. Abortive Close and SO_LINGER

An application can request an abortive close on a socket by configuring SO_LINGER with a linger time of 0 on platforms supporting those semantics. In the common case, close emits an RST instead of waiting for orderly TCP closing.

This can be useful when the application wants to abort a connection without preserving unsent or unread data. However, it carries risks:

- Pending data may be discarded.
- The peer sees a reset instead of a normal EOF.
- The peer application may not be able to tell which operations committed before the reset.
- Exact behavior varies across operating systems and socket states.

Do not use abortive close merely to avoid TIME_WAIT. TIME_WAIT is a TCP state serving correctness; resets can make application protocols harder to handle safely.

## 25. Does RST Prove a Business Operation Did Not Happen?

No. Suppose a client sends a payment command, the server processes and commits the transaction, and the connection is reset before the response reaches the client. The client sees ECONNRESET, yet the transaction may have succeeded.

From the client's perspective, this is an indeterminate outcome. Applications need:

- Idempotency keys for operations with side effects.
- Status query APIs using transaction IDs.
- Safe retry mechanisms.
- Server-side logs/audits for reconciliation.
- Reconciliation processes when external provider outcomes remain unclear.

TCP protects ordered byte delivery and detects certain transmission errors. TCP does not provide application-level transaction semantics.

## 26. Simultaneous Close

Both endpoints can call shutdown(SHUT_WR) or close nearly simultaneously. In that case, each side sends FIN before receiving the other's FIN.

~~~mermaid
sequenceDiagram
    participant A as Endpoint A
    participant B as Endpoint B

    A->>B: FIN
    B->>A: FIN
    A-->>B: ACK
    B-->>A: ACK
    Note over A,B: Both sides may pass through CLOSING then TIME_WAIT
~~~

In this situation, both endpoints typically transition from FIN_WAIT_1 to CLOSING when receiving the peer's FIN before their local FIN is ACKed. After receiving the ACK for the local FIN, each transitions to TIME_WAIT.

This is a valid branch of the TCP state machine. Do not assume there is always a single active closer.

## 27. Closing TCP at the Application Layer and TLS close_notify

When TLS runs over TCP, there are two termination layers:

- **TLS close_notify:** a TLS-layer alert signaling that the sender has orderly ended TLS data.
- **TCP FIN:** terminates a byte stream direction at the TCP layer.

A TLS application typically needs to send close_notify before closing TCP in a graceful shutdown. If TCP FIN or RST arrives before TLS receives close_notify, TLS libraries may report an unexpected EOF or truncation error depending on version and API.

TCP FIN does not replace TLS close_notify. Conversely, TLS close_notify does not automatically close the TCP socket; once the TLS exchange ends, the application must still release the socket using the appropriate API.

## 28. Does UDP Have FIN, TIME_WAIT, or TCP Reset State?

UDP is a connectionless datagram protocol with respect to TCP's state machine. UDP does not establish a byte stream, has no FIN/ACK close handshake, and has no TIME_WAIT like TCP.

When an application calls close() on a UDP socket, it closes the local descriptor. No standard UDP message is sent to tell the peer the socket closed.

If a UDP application needs lifecycle sessions, it must define them itself:

- Session open/close messages.
- Timeouts and leases.
- Heartbeats or keepalives.
- Sequence numbers and replay protection if needed.
- Acknowledgments, retries, and packet loss handling.
- Mechanisms to detect an unresponsive peer.

ICMP Port Unreachable may be sent when a datagram arrives at a UDP port with no listener, yet that is not a TCP RST and creates no TCP state transitions.

## 29. Diagnosing Socket States on Linux

Commonly used tools:

~~~sh
ss -tan
ss -tan state time-wait
ss -tan state close-wait
ss -tan state fin-wait-1
ss -tan state fin-wait-2
ss -tan state last-ack
~~~

Useful fields in the output:

- Local Address:Port and Peer Address:Port.
- State.
- Recv-Q and Send-Q.
- Process or PID if permissions permit viewing.
- Timer and retransmission information in detailed display modes.

Inspect sockets belonging to a process with:

~~~sh
ss -tanp
~~~

The netstat tool can also show TCP states on systems where it is still installed. On Windows, Get-NetTCPConnection or netstat -ano can inspect states and PIDs.

When diagnosing, capture state snapshots over time rather than just once. A brief spike in TIME_WAIT can be normal; continuously growing CLOSE_WAIT is usually far more concerning.

## 30. Procedure for Investigating Abnormal Socket Closures

When a service encounters connection-closing errors, check in order:

1. Identify the 4-tuple and the process owning the socket.
2. Record the current state and how long the socket has been in that state.
3. Check application logs to see which side actively called close or shutdown.
4. Use packet capture to inspect FIN, ACK, RST, and retransmissions.
5. Check whether FIN was ACKed and whether the peer sent a FIN back.
6. Check whether the application protocol expects half-close or waits for EOF.
7. Check timeouts, retries, and deadlines on both sides.
8. Check whether socket descriptors are held open via dup(), fork(), or other tasks.
9. For RST, check application errors, port listeners, middleboxes, and SO_LINGER.
10. For prolonged CLOSE_WAIT, locate code paths failing to call close after EOF or error.
11. For high TIME_WAIT, inspect connection churn, active close direction, and ephemeral port usage.
12. Modify socket options or kernel tuning only after understanding root cause and platform semantics.

Packet capture may require elevated privileges and can contain sensitive data. Limit capture scope and protect trace files per organizational policy.

## 31. Common Mistakes When Closing TCP

- **Treating FIN as closing both directions:** FIN only ends the sending direction of the FIN sender.
- **Treating recv() returning 0 as the whole connection closing:** the peer only closed its sending direction; the local side can still send.
- **Closing the socket immediately after send():** data may have been accepted locally while the app has no knowledge of peer processing.
- **Confusing TCP ACK with business commit:** ACK does not prove the app processed or durably stored data.
- **Treating CLOSE_WAIT as a kernel bug:** this state usually indicates the peer sent FIN and the local application still needs to close.
- **Treating TIME_WAIT as a leak:** TIME_WAIT is usually intentional and correct behavior.
- **Assuming the server always gets TIME_WAIT:** the active closer typically enters TIME_WAIT; simultaneous close can put both sides into it.
- **Using SO_REUSEADDR as a TIME_WAIT eraser:** bind/reuse semantics depend on the operating system.
- **Using RST to avoid TIME_WAIT:** can discard data and cause abrupt errors on the peer.
- **Assuming RST proves a request was never processed:** the server may have committed before the reset.
- **Failing to handle simultaneous close:** both sides can send FIN together.
- **Confusing TCP FIN with TLS close_notify:** they belong to two different protocol layers.
- **Applying FIN/TIME_WAIT to UDP:** UDP has no connection-closing state machine like TCP.

## 32. Graceful Shutdown Design Checklist

Before releasing a network service, verify:

1. Which side actively closes in each scenario?
2. Does the application use FIN/EOF to mark end of request, or use explicit framing?
3. Is half-close needed to read responses after finishing sending?
4. How is pending data in the send buffer handled?
5. How long does the app wait for peer FIN and what is the graceful shutdown deadline?
6. Are recv() returning 0 and reset errors handled separately?
7. Are non-idempotent operations protected when outcomes are indeterminate?
8. Are all duplicated or shared descriptors closed properly?
9. Are CLOSE_WAIT, FIN_WAIT_2, TIME_WAIT, and RST rates monitored?
10. Is there a connection draining policy during deployments or service shutdowns?
11. Is TLS close_notify handled before TCP close?
12. Do UDP sessions, if any, have their own timeouts and termination messages?

## 33. Key Takeaways

- TCP is a bidirectional byte stream; both directions can terminate independently.
- FIN announces the sender will send no more bytes in that direction; FIN consumes one sequence number.
- The ACK for FIN confirms receipt at the TCP layer, not business commit by the application.
- Graceful close normally involves two FINs and two ACKs, though segments can be coalesced.
- Half-close allows one side to stop sending while continuing to receive data.
- shutdown(SHUT_WR) ends the sending direction; close() frees the descriptor once no references remain.
- recv() returns 0 when the peer has sent FIN and all data prior to FIN has been read.
- CLOSE_WAIT means the local application still needs to close its sending direction; TIME_WAIT is kernel state after the final ACK.
- TIME_WAIT lasts 2MSL to handle retransmissions and prevent old segments from affecting new connections.
- The active closer usually enters TIME_WAIT; simultaneous close can place both sides into it.
- RST aborts a connection abruptly; timeout means an expected reply did not arrive on time.
- RST does not prove a business operation did not happen; use idempotency and status queries.
- SO_REUSEADDR and SO_REUSEPORT have different semantics depending on the operating system.
- TLS close_notify terminates the TLS layer; TCP FIN terminates a byte stream direction.
- UDP close only closes the local socket; UDP has no FIN, TIME_WAIT, or TCP close state machine.
