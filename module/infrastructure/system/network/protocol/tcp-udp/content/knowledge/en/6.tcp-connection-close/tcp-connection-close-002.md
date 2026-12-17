# Unidirectional Close and the Half-Close State

TCP is a *full-duplex* protocol: both endpoints of a connection can send data independently in both directions. Therefore, one endpoint stopping its transmission does not necessarily mean the entire connection has ended. TCP supports **half-close**: one endpoint signals that it will send no more bytes, while still being able to continue receiving data from the other endpoint.

Half-close is useful in protocols where the sender needs to signal "I have finished sending the request" so the receiver can begin processing or replying, while the result is still returned over the same connection. Understanding FIN, ACK, and TCP states helps avoid closing sockets prematurely or waiting forever for data because two applications do not agree on how to end the stream.

## 1. TCP's Two Transmission Directions Can End Independently

A TCP connection has two logical byte streams:

- The stream from client to server.
- The stream from server to client.

Each direction can transmit data and be terminated separately. When an endpoint sends a segment with the **FIN** flag, it announces that no more data bytes will be sent in that direction. FIN is numbered in the sequence number space and consumes one position, just like SYN.

The receiving endpoint acknowledges FIN with an ACK. After receiving FIN, the application at the receiving end reads all data that arrived before FIN; when no bytes remain, the read operation typically returns EOF (on a socket, `recv()` returns 0 bytes). EOF only means the other end has closed its sending direction. The receiving end can still send data in the opposite direction.

For example, a client sends a request to a server and signals the end of request data with FIN. The server receives the full request, processes it, and sends a response. While the server sends the response, the client-to-server sending direction has ended, but the TCP connection remains active in the server-to-client direction.

## 2. How Does Half-Close Work?

Suppose a client sends a request and wants the server to know the request is complete. The client shuts down the sending direction of the socket. TCP sends FIN after the data bytes previously queued. The server acknowledges FIN, reads until EOF, and then sends the response on the still-open direction.

```mermaid
sequenceDiagram
    participant C as Client
    participant S as Server
    C->>S: Request data
    C->>S: FIN (client has no more data to send)
    S-->>C: ACK for FIN
    Note over C: FIN_WAIT_2; can still receive
    Note over S: CLOSE_WAIT; can still send
    S-->>C: Response data
    S-->>C: FIN (server has no more data to send)
    C->>S: ACK for FIN
    Note over C: TIME_WAIT
    Note over S: CLOSED after receiving ACK
```

In this example:

1. The client sends the request bytes, then sends FIN to end its sending direction.
2. The server ACKs FIN. The client can transition to `FIN-WAIT-2`; the server transitions to `CLOSE-WAIT`.
3. The server still sends the response because the server-to-client sending direction has not ended.
4. When the response is complete, the server sends FIN and transitions to `LAST-ACK`.
5. The client ACKs the server's FIN and enters `TIME-WAIT`; the server receives the ACK and transitions to `CLOSED`.

FIN can be sent alone or accompanied by an ACK, and can even accompany the final data. The key point is that FIN marks the end position in the byte stream of the sending direction, not an application message with its own boundary.

## 3. States During Unidirectional Close

TCP manages connection closing with states at each endpoint. When the client actively closes its sending direction first, the common states are:

| Active Closer (Client) | Meaning |
|---|---|
| `ESTABLISHED` | Connection is transmitting data bidirectionally. |
| `FIN-WAIT-1` | Sent FIN and waiting for ACK for FIN or FIN from the other end. |
| `FIN-WAIT-2` | FIN has been ACKed; client has stopped sending but is still waiting for the other end to finish its sending direction. |
| `TIME-WAIT` | Received FIN from the other end and sent the final ACK; waiting for a period to handle old segments or retransmit the final ACK if needed. |
| `CLOSED` | Connection has no active TCP state remaining. |

At the passive end receiving FIN (server):

| State | Meaning |
|---|---|
| `ESTABLISHED` | Receiving and sending data normally. |
| `CLOSE-WAIT` | Received FIN and sent ACK; application is notified of EOF on the receive direction but can still send data. |
| `LAST-ACK` | Application has ended its sending direction and TCP has sent FIN; waiting for ACK for that FIN. |
| `CLOSED` | Received the final ACK and released connection state. |

The states above describe the normal closing sequence. If both sides send FIN almost simultaneously, TCP can go through the `CLOSING` state before entering `TIME-WAIT`. Thus, not every connection goes through only a single state sequence.

## 4. Using `shutdown()` to Close Only the Sending Direction

In BSD/POSIX-style socket APIs, `shutdown()` allows an application to disable one direction of a socket without immediately closing the entire socket:

| Parameter | Effect |
|---|---|
| `SHUT_RD` | Stops receiving data on the local application side. How subsequent incoming data is handled depends on the OS; this operation is not equivalent to sending FIN to tell the peer there is no more data to send. |
| `SHUT_WR` | Stops sending data. TCP sends FIN after queued data; the application can still receive data. |
| `SHUT_RDWR` | Disables both sending and receiving directions on the local socket. |

In this Python example, the client sends a request and then uses `shutdown(SHUT_WR)` to signal the end of data. Afterward, it continues reading the response until the server closes its sending direction:

```python
import socket

sock = socket.create_connection(("example.com", 9000), timeout=5)
sock.sendall(b"REQUEST\n")

# Signal that the client will not send any more bytes.
# The receiving direction remains open to read the response.
sock.shutdown(socket.SHUT_WR)

response = bytearray()
while True:
    chunk = sock.recv(4096)
    if not chunk:  # EOF: peer has ended its sending direction
        break
    response.extend(chunk)

print(response.decode("utf-8", errors="replace"))
sock.close()
```

This example illustrates an application protocol in which the server reads the request until EOF before sending the response and ending its sending direction. The server address, port, and request format must match the actual service. If the server does not send FIN or the protocol requires more data, the `recv()` loop can block indefinitely; real-world applications should have timeouts and clear termination rules.

`shutdown(SHUT_WR)` differs from `close()`. `shutdown(SHUT_WR)` keeps the socket in a readable state, whereas `close()` releases the application's descriptor. When no referencing descriptors remain and TCP performs a normal close, the TCP stack handles the connection termination process. Handling details when multiple descriptors share a socket depend on the API and operating system.

## 5. `close()` Does Not Mean the Application Exchange Is Finished

A common design mistake is an application calling `close()` right after `send()`, then assuming the data has been processed by the server. In practice, `send()` usually only indicates that the data has been accepted into the OS send buffer; it does not prove the peer has received or processed the data.

If the application needs the server to receive the entire request before replying, half-close can help clearly express the end-of-input condition: send the data, call `shutdown(SHUT_WR)`, then continue reading the response. If the application needs business-level confirmation such as "file saved successfully," the application protocol must still define its own acknowledgment response. TCP's FIN and ACK do not replace business confirmation.

Some operating systems provide the `SO_LINGER` option to adjust how `close()` waits for unsent data. Configuring linger with a timeout of 0 typically requests an abortive close and can cause the peer to receive RST instead of the normal FIN procedure. Exact behavior depends on the platform; this configuration should not be used if the goal is half-close or an orderly TCP close.

## 6. FIN, ACK, and Byte Sequence Numbers

FIN is a control flag, yet it still occupies one position in the sequence number space. Suppose the client has sent contiguous bytes numbered 1000 through 1499. If FIN is sent with `Sequence Number = 1500`, the server acknowledges with `ACK = 1501`.

```text
Client -> Server
  Data: Seq = 1000, Length = 500
  FIN:  Seq = 1500

Server -> Client
  ACK:  Ack = 1501
```

ACK `1501` acknowledges both the data bytes up to 1499 and the FIN at position 1500. If the server also sends a response in the opposite direction, the sequence numbers for the server-to-client direction are tracked independently.

FIN does not discard data already queued before it in the same TCP stream. TCP guarantees byte ordering: the receiving application reads the data first, and only then encounters EOF. If data prior to FIN is lost, TCP must handle retransmission before the receiving end can deliver a contiguous byte stream up to EOF.

## 7. Half-Close and Simultaneous Close

Half-close initiated by one endpoint normally has one endpoint sending FIN first and the other sending FIN after finishing its work. However, two applications can also decide to terminate their sending directions almost simultaneously. When both FINs arrive before either endpoint receives the ACK for its own FIN, the `CLOSING` state can occur.

```mermaid
sequenceDiagram
    participant A as Endpoint A
    participant B as Endpoint B
    A->>B: FIN
    B->>A: FIN
    A-->>B: ACK for B's FIN
    B-->>A: ACK for A's FIN
    Note over A,B: Both sides complete closing; TIME_WAIT may appear
```

In a simultaneous close, both sides may go through `CLOSING` and then `TIME-WAIT`. Which side holds `TIME-WAIT` in a specific case depends on the arrival order of FIN and ACK. This is one reason to analyze state and packet order rather than assuming only the client or only the server always enters `TIME-WAIT`.

## 8. Why Does the `TIME-WAIT` State Exist?

During a normal close, the side that actively completes the final FIN/ACK exchange usually enters `TIME-WAIT`. This state exists to:

- Allow retransmission of the final ACK if the peer's FIN is resent because the previous ACK was lost.
- Reduce the risk of old segments from a previous connection being mistaken for data of a new connection using the same address/port tuple.

The `TIME-WAIT` duration is determined by TCP rules and OS implementation; you should not assume an identical value across all platforms. `TIME-WAIT` is a state in the TCP stack; it does not mean the application process is still running or the socket is still listening.

Half-close can extend the duration a connection remains alive: one endpoint has stopped sending but keeps its receiving direction open while waiting for the peer to finish its response. If the peer does not send FIN or the application sets no timeout, the connection can remain open longer than expected. Application-layer timeouts must be designed to avoid holding resources indefinitely.

## 9. Common Application Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Closing the socket right after sending a request while still expecting to read a response | Application no longer has a descriptor to read the response | Use `shutdown(SHUT_WR)` then continue `recv()` if the protocol requires half-close |
| Server waits for EOF before processing, client waits for response before sending FIN | Both sides wait for each other, creating an application-layer deadlock | Clearly define which side ends the request stream and when FIN is sent |
| Thinking TCP ACK means business logic is complete | Application reports success too early | Define confirmation messages at the application layer |
| Waiting for `recv()` until EOF when the peer does not close its sending direction | Connection can wait indefinitely | Set timeouts, processing time limits, and clear closing rules |
| Treating FIN as a message boundary | Incorrectly merging or splitting application data | Use explicit framing such as length prefix, delimiter, or message format |
| Enabling zero linger when intending a graceful close | Can emit RST and bypass the orderly closing process | Use normal closing mechanisms and configure linger only when the purpose is clearly understood |

TCP is a byte stream, so applications must define message boundaries themselves. EOF can be used as an end-of-input marker in a specific protocol, but not every TCP protocol ends a request with FIN.

## 10. Observing Half-Close with Tools

### Wireshark

In Wireshark, filter FIN and ACK segments to examine the closing sequence:

```text
tcp.flags.fin == 1
tcp.flags.fin == 1 && tcp.flags.ack == 1
tcp.flags.reset == 1
tcp.stream == 0
```

Select a FIN and inspect `Sequence Number`, `Acknowledgment Number`, `Time`, and source/destination addresses and ports. Follow the corresponding ACK and the FIN from the opposite direction. If only one FIN is seen and the connection goes silent, check whether the peer continues sending data, sends FIN, or has the connection held by a firewall/application.

### Linux

```bash
# View active connections and TCP states
ss -tan

# Filter connections in states waiting to close sending direction or waiting for FIN
ss -tan state fin-wait-1
ss -tan state fin-wait-2
ss -tan state close-wait
ss -tan state last-ack
ss -tan state time-wait
```

Prolonged `CLOSE-WAIT` usually suggests the application has received FIN but has not closed its sending direction. This can be an intentional half-close design, but if the count grows continuously without being released, the application may have forgotten to finish closing the socket.

### Windows

```powershell
# View TCP connections and states
Get-NetTCPConnection | Sort-Object State, LocalPort

# View connections in a specific state
Get-NetTCPConnection -State CloseWait
Get-NetTCPConnection -State FinWait2
Get-NetTCPConnection -State TimeWait
```

You can use `OwningProcess` in the output to identify the process owning the connection. Commands and state names depend on the Windows version and permissions.

## 11. Real-World Scenario: Sending a Request Until EOF Then Receiving a Response

Suppose a file-processing tool sends file contents to a server. The server needs to know the entire content has been sent before starting processing. If the protocol uses EOF to mark the end of the upload, the sequence might be:

1. The client sends metadata and file contents.
2. The client calls `shutdown(SHUT_WR)`, causing TCP to send FIN after the last byte of the file.
3. The server reads data until `recv()` returns 0 bytes.
4. The server validates and processes the file, then sends the result over the still-open direction.
5. The server ends its sending direction with FIN.
6. The client reads the response until EOF and closes the socket.

This approach allows using the same TCP connection for both upload and response. However, the protocol needs to specify maximum size, timeouts, content validation, and error response handling. For systems needing multiple requests over the same connection, framing with a length or delimiter is usually more suitable than closing the sending direction after each request.

## 12. Self-Check

1. **The client calls `shutdown(SHUT_WR)` after sending a request.** TCP ends the client-to-server direction with FIN; the client can still read the response.
2. **The server receives FIN and `recv()` returns 0.** The server has read all bytes before FIN; it can still send data back to the client.
3. **The server is in `CLOSE-WAIT`.** The peer has closed its sending direction; the server application needs to decide when to end its own sending direction.
4. **The client is in `FIN-WAIT-2`.** The client's FIN has been ACKed; the client is waiting for the peer to send FIN in the opposite direction.
5. **The server is in `LAST-ACK`.** The server has sent FIN and is waiting for the final ACK to close the TCP state.
6. **A FIN has `Sequence Number = 1500`.** If the FIN is received in order, the ACK confirming the FIN will have the value 1501.
7. **The application needs confirmation that the server saved the data.** An application-layer confirmation message is required; TCP's ACK or FIN does not prove the save operation completed.

When designing or diagnosing TCP closing, view each transmission direction as an independently terminable stream. FIN signals the end of data in one direction, ACK confirms the FIN position, and `shutdown(SHUT_WR)` allows the application to keep receiving data after stopping transmission. Mastering these three points helps build deadlock-free protocols and accurately analyze half-close states.