# Distinguishing Closing the Sending Direction from Closing the Entire Socket

TCP is a bidirectional byte-stream transport protocol. After a connection is established, each end can send and receive data independently. Therefore, "stopping sending data" and "terminating the socket" are two distinct operations. A program can close only its sending direction to signal that it has finished sending, while still continuing to receive responses from the peer. This approach is called **half-close**.

Understanding the difference between `shutdown()` and `close()` helps design application protocols properly, prevent end-of-stream data loss, avoid deadlocks when both sides wait for each other, and accurately analyze FIN/RST in packet captures.

After this lesson, you can:

- Distinguish between the sending direction and the receiving direction in a full-duplex TCP connection.
- Explain the meaning of FIN, EOF, `shutdown()`, and `close()`.
- Use half-close to signal the end of outgoing data while still receiving responses.
- Recognize when the application has closed its descriptor/socket and when TCP has completely terminated.
- Analyze FIN, ACK, RST, and connection close states in Wireshark.

## 1. TCP Is a Connection with Two Independent Directions

### 1.1. Full-Duplex in TCP

A TCP connection has two logical data streams:

- Stream from A to B: A sends bytes, B receives bytes.
- Stream from B to A: B sends bytes, A receives bytes.

These two streams operate independently. A can stop sending while B continues sending data to A. Similarly, B can stop sending while still receiving data from A.

For example, a client sends a request to a server. After sending the entire request, the client can signal "I will not send any more bytes," while keeping the receiving direction open to receive results from the server. The server reads until EOF on the request direction, processes the data, and then sends the response back to the client.

### 1.2. FIN Closes One Direction

In TCP, FIN is a signal indicating that the sender will send no more data in that direction. FIN consumes one sequence number, so it is acknowledged with an ACK just like TCP data.

When A sends FIN to B:

- B knows A has ended the A → B sending direction.
- B can still send data in the B → A direction.
- B can continue reading bytes sent by A before FIN; TCP preserves byte order.
- The application at B typically receives EOF once it has read all data prior to FIN.

FIN does not mean "the entire connection disappears immediately." It only terminates one transmission direction. To close both directions normally, the two ends typically end their respective sending directions in turn and exchange FIN/ACK.

## 2. How Do `shutdown()` and `close()` Differ?

### 2.1. `shutdown()` Changes the Socket's Communication State

`shutdown()` instructs the operating system to stop one or both communication directions on an open socket. In Berkeley/POSIX-style socket APIs, common parameters are:

| Value | Meaning |
|---|---|
| `SHUT_RD` | Disables the receiving direction on the local socket. |
| `SHUT_WR` | Disables the sending direction on the local socket; TCP sends FIN after queued data. |
| `SHUT_RDWR` | Disables both sending and receiving directions on the local socket. |

Constant names and equivalent APIs may vary by language or platform. On Windows Winsock, the corresponding values are typically `SD_RECEIVE`, `SD_SEND`, and `SD_BOTH`.

The key point is that `shutdown(SHUT_WR)` does not release the socket descriptor. The application can still call `recv()` to read data from the peer after stopping sending.

### 2.2. `close()` Releases the Reference to the Socket

`close()` closes the file descriptor on POSIX-style systems. Once the last descriptor referencing the socket is closed, the application can no longer use that descriptor to send or receive data. The TCP stack continues handling connection termination according to protocol state and socket configuration.

On other operating systems, the API name may be `closesocket()` (Winsock). The application-level meaning is similar: release the socket handle, after which the operating system manages the remaining teardown.

`close()` should not be viewed as a command to "send FIN and immediately delete the connection." Releasing the handle on the application side and the TCP FIN/ACK exchange on the network are related actions, but they do not finish simultaneously in a single step. With normal defaults and properly handled data, the operating system typically performs an orderly close; exact behavior also depends on pending outgoing data, socket state, and linger options.

### 2.3. Quick Comparison

| Operation | Sending Direction | Receiving Direction | Socket/Descriptor |
|---|---|---|---|
| `shutdown(SHUT_WR)` | Stops sending; TCP terminates sending direction with FIN | Can still receive | Remains open for reading and socket management |
| `shutdown(SHUT_RD)` | Can still send | Application disables local receiving direction | Remains open |
| `shutdown(SHUT_RDWR)` | Stops sending | Disables local receiving | Handle still exists until closed |
| `close()` / `closesocket()` | Application cannot continue sending via closed handle | Application cannot continue receiving via closed handle | Releases handle/descriptor; TCP teardown proceeds per OS rules |

`shutdown(SHUT_RD)` and `shutdown(SHUT_RDWR)` are not equivalent to sending FIN from both sides. FIN is a TCP signal about the sending direction; disabling reading in the application is a local decision. To terminate the protocol in an orderly way, applications typically combine `shutdown(SHUT_WR)`, reading the response/EOF, and then `close()`.

## 3. How Does Half-Close Work?

### 3.1. Common Sequence

Suppose client A sends a request to server B. A does not need to send any more data after the request but still needs to receive the response.

```text
Client A                                      Server B
   |                                             |
   |------------- Request bytes ---------------->|  A sends request
   |                                             |
   |------------- FIN -------------------------->|  A calls shutdown(SHUT_WR)
   |<------------ ACK ---------------------------|  B acknowledges FIN
   |                                             |
   |                               B reads full request, receives EOF
   |                                             |
   |<------------ Response bytes ---------------|  B sends response
   |<------------ FIN --------------------------|  B ends sending direction
   |------------- ACK -------------------------->|  A acknowledges FIN
   |                                             |
   |  A reads full response and receives EOF     |
   |                                             |
```

In this example, the client sent FIN in the A → B direction right after the request. The server still sends the response in the B → A direction. When the server sends FIN, the client receives EOF after reading the entire response. Both directions have ended, though the FIN/ACK steps may occur close together and the exact TCP states depend on event ordering.

### 3.2. What Does EOF Mean?

In many stream-based socket APIs, when the peer sends FIN and the application has read all bytes preceding FIN, `recv()`/`read()` returns 0 bytes. This is the EOF signal on that receiving direction.

EOF is not a special data byte transmitted over the network. It is the API's way of reporting that the peer has ended its sending direction and no more bytes remain on that stream.

If `recv()` returns data, the application must process the actual number of bytes received. A single `recv()` call is not guaranteed to return the entire request or the entire response. TCP is a byte stream, so the application must determine message boundaries itself using length, delimiters, or explicit framing rules.

### 3.3. When Is Half-Close Useful?

- **Sending variable-length requests:** the client sends until the end of the request, then half-closes so the server knows no more request bytes remain.
- **Producer/consumer-style protocols:** one side ends the input data stream while still needing to receive the processing result.
- **Proxy or gateway:** one data direction has ended, while the other direction still needs to forward incoming data.
- **Transmitting data and waiting for final confirmation:** the sender signals end-of-content while keeping the socket to receive completion status.

Half-close is useful when an application needs a clear EOF signal while still maintaining the response direction.

## 4. Python Example: Finishing a Request While Still Receiving a Response

The following example uses TCP loopback to illustrate this. The server reads the request until EOF, then sends the response. The client sends the request, calls `shutdown(socket.SHUT_WR)`, and continues reading until the server closes its sending direction.

```python
import socket
import threading

HOST = "127.0.0.1"
PORT = 50007
server_ready = threading.Event()

def run_server():
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as listener:
        listener.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        listener.bind((HOST, PORT))
        listener.listen(1)
        server_ready.set()

        conn, peer = listener.accept()
        with conn:
            request_parts = []
            while True:
                chunk = conn.recv(4096)
                if chunk == b"":       # EOF: client has sent FIN
                    break
                request_parts.append(chunk)

            request = b"".join(request_parts)
            response = b"Da nhan: " + request
            conn.sendall(response)
            # Exiting the with block closes the socket and ends the server's sending direction.

def run_client():
    with socket.create_connection((HOST, PORT)) as sock:
        sock.sendall(b"hello server")
        sock.shutdown(socket.SHUT_WR)  # No more sending; can still recv()

        response_parts = []
        while True:
            chunk = sock.recv(4096)
            if chunk == b"":           # EOF from server's sending direction
                break
            response_parts.append(chunk)

        print(b"".join(response_parts).decode("utf-8"))

thread = threading.Thread(target=run_server, daemon=True)
thread.start()
server_ready.wait()
run_client()
thread.join()
```

Expected output:

```text
Da nhan: hello server
```

Points to observe:

1. `sendall()` sends all request bytes that the socket can accept; applications must not assume a single `send()` always sends everything.
2. `shutdown(SHUT_WR)` ends the client's sending direction with FIN after previously sent data.
3. The server reads until `recv()` returns `b""`, meaning it has received the entire request.
4. The server sends the response in the opposite direction; the client still receives normally despite having shut down its sending direction.
5. When the server closes the socket after sending the response, the client reads all data and then receives EOF.

The example uses `with` to close the socket automatically upon exiting the block. In a real program, exception handling, timeouts, connection cancellation, and request size limits are needed to avoid holding resources indefinitely.

## 5. What Happens If `close()` Is Called Immediately After Sending?

### 5.1. No Handle Left to Read the Response

If the client sends a request and immediately calls `close()`, the application no longer has a handle to call `recv()` and read the response on that socket. The TCP stack may proceed with closing according to OS rules, but the program has given up the ability to receive data through the closed handle.

This is the key practical difference: `shutdown(SHUT_WR)` keeps the socket for the receiving direction; `close()` releases the handle and the application cannot use that handle to receive a response.

### 5.2. Closing a Descriptor Does Not Necessarily End the Socket Immediately

On POSIX, a socket can be referenced by multiple descriptors after `dup()`, or shared across processes after `fork()`. Closing one descriptor only decrements the reference count; the socket remains open if another descriptor still holds a reference to it.

Some libraries also create wrappers or file objects that hold references to the socket. For example, Python's `socket.makefile()` creates a file object sharing the socket; closing one object may not release the socket until all related references are closed.

Therefore, when checking why a connection still persists after a `close()` call, verify whether any other descriptor or wrapper still holds the socket.

### 5.3. Pending Outgoing Data and Linger

TCP may still have data placed into the send buffer by the application that has not yet been acknowledged by the peer. When the application closes the socket, how pending data is handled depends on TCP state, the operating system, and the `SO_LINGER` option.

- With normal graceful close behavior, the TCP stack attempts to finish sending queued data and then executes FIN per protocol rules.
- If linger is enabled with a finite timeout, the close operation may wait for a period for data to be sent/acknowledged; wait behavior and timeout outcome depend on the platform.
- Configuring linger with a timeout of 0 typically requests an abortive close, which can cause the connection to be reset (RST) and undelivered data to be lost.

`SO_LINGER` with a value of 0 should not be used as a default fast close if the application needs to ensure the peer receives all data. This option alters connection close semantics and must be tested on the deployment platform.

## 6. Graceful Close and Abnormal Close

### 6.1. FIN and RST Are Not the Same

| TCP Flag | Meaning | Peer Behavior |
|---|---|---|
| FIN | Sender ends its sending direction in an orderly manner | Peer acknowledges FIN; data sent before FIN is still delivered in order if no other connection error occurs. |
| RST | Resets the connection, usually due to an error or abortive close | Peer is notified the connection was aborted; unread/undelivered data may be lost. |

FIN is part of the normal TCP procedure. RST usually indicates abnormal termination or connection rejection, though context must be examined before concluding the cause. For example, an application may intentionally perform an abortive close; the OS may also send RST upon receiving a segment inconsistent with the socket state.

### 6.2. FIN/ACK Does Not Always Appear as Four Separate Packets

The common description of TCP closing has four steps: FIN, ACK, FIN, ACK. This is an easy-to-learn model when each end terminates its sending direction at different times.

In real-world captures:

- ACK may be combined with the FIN of the opposite direction.
- One end may have sent FIN earlier due to half-close.
- FIN may be sent after the final data within the same segment.
- Retransmission may cause FIN to appear multiple times if ACK is lost.
- A packet capture may start mid-connection and miss the complete handshake or teardown.

Therefore, read sequence numbers, acknowledgment numbers, transmission direction, and TCP state rather than just counting packets with the FIN flag.

### 6.3. TIME_WAIT

After an orderly close, a TCP endpoint can enter the TIME_WAIT state to ensure the final ACK has a chance to be retransmitted if the preceding FIN is resent, while preventing old segments from being confused with a new connection sharing the same address/port four-tuple.

In the common active close model, the side that sends the final FIN (i.e., the active closer completing the close) usually enters TIME_WAIT. However, applications should not rely on the assumption that a fixed client/server role always holds this state; whichever side completes the closing sequence in the corresponding order can be the side entering TIME_WAIT.

TIME_WAIT is a TCP state managed by the operating system after the application has closed the socket. It does not mean the application can still read or write data through the closed descriptor.

## 7. Common Design Mistakes

### 7.1. Both Sides Wait for EOF Before Sending

Suppose the client only sends FIN after receiving EOF from the server, while the server only sends FIN after receiving EOF from the client. Both wait for the other to end its sending direction first, so neither side sends FIN. The connection can wait indefinitely.

To avoid deadlocks, the application protocol must clearly specify which side ends its sending direction first, or use request/response end messages with explicit framing. Timeouts and connection cancellation must also be designed.

### 7.2. Treating a Single `recv()` as the Whole Message

TCP does not preserve boundaries between `send()` calls. One request may be split across multiple `recv()` calls, or multiple requests may arrive in a single read. EOF only signals that the peer will send no more bytes in that direction; it does not replace framing if a connection carries multiple messages.

### 7.3. Calling `shutdown(SHUT_RDWR)` Too Early

If the client calls `shutdown(SHUT_RDWR)` right after sending a request, the application can no longer use the receiving direction to read the response. If the goal is to finish sending the request while still needing the result, shut down only the sending direction with `SHUT_WR`/`SD_SEND`.

### 7.4. Assuming `close()` Always Sends RST

Closing a socket is not synonymous with resetting it. Under normal configuration, TCP usually terminates gracefully with FIN. RST can appear due to invalid state, unread data in certain situations, or abortive linger settings. Inspect packet captures and socket options rather than inferring from function names.

## 8. Analyzing Half-Close in Wireshark

When analyzing a TCP session:

1. Filter by stream with `tcp.stream eq N` (replace `N` with the stream number to inspect).
2. Identify which endpoint sends FIN first and the direction of FIN.
3. Check the ACK acknowledging FIN; FIN consumes one sequence number.
4. After the first FIN, check whether the peer continues sending data in the opposite direction.
5. Find the point where the receiving application can observe EOF after reading all data preceding FIN.
6. Inspect the second FIN, the final ACK, and the TIME_WAIT state if shown by capture/telemetry.
7. If RST appears, check preceding packets, application state, and linger options to determine whether the connection was reset intentionally or due to an error.

Some useful filters:

```text
tcp.flags.fin == 1
tcp.flags.reset == 1
tcp.flags.ack == 1
tcp.stream eq 0
```

These filters find packets by flags or stream. To distinguish half-close from full close, observe both directions and any data appearing after the first FIN.

## 9. Practical Guidelines

- Use `shutdown(SHUT_WR)` when the application needs to signal the end of outgoing data while still needing to receive a response.
- Read until EOF if the application protocol uses the end of the sending direction to mark the end of a request.
- Use `close()`/`closesocket()` when the application has finished using the socket and wants to release the handle.
- Ensure every descriptor, wrapper, or file object holding the socket is managed and closed promptly.
- Do not assume `close()` has completed FIN/ACK before the function returns; TCP teardown may continue in the kernel.
- Use abortive close/RST only when the application truly intends to abort the connection and accepts losing undelivered data.
- Design protocols so both sides do not wait for EOF in a way that causes a deadlock.
- Use explicit framing, timeouts, and error handling; TCP EOF does not replace message boundaries in all protocols.

## 10. Self-Check

**Scenario 1:** The client finishes sending a request and needs to wait for the server's response. Should it call `shutdown(SHUT_WR)` or `close()`? Why?

**Hint:** Use `shutdown(SHUT_WR)` to send FIN on the client → server direction while keeping the socket open to receive data in the server → client direction.

**Scenario 2:** The server receives FIN from the client. Must the server close the socket immediately?

**Hint:** No. FIN only ends the client's sending direction. The server can read all remaining data, process the request, and continue sending the response.

**Scenario 3:** A packet capture shows the client sending FIN, the server ACKing, and then sending more data. Is this a TCP protocol error?

**Hint:** No. This is valid half-close behavior: the client has ended its sending direction, while the server can still transmit data in the opposite direction.

**Scenario 4:** The application calls `close()`, but the packet capture does not show FIN immediately. What should be checked?

**Hint:** Check whether any other descriptors or wrappers reference the socket, the socket state, pending outgoing data, and `SO_LINGER` settings. Also confirm the capture is placed on the right interface at the right time.

## Conclusion

Full-duplex TCP has two independent send/receive directions. `shutdown(SHUT_WR)` terminates only the sending direction with FIN while keeping the socket so the application can continue receiving data; the peer can read until EOF and still send a response. `close()` releases the handle/descriptor so the application can no longer use that handle, while the TCP stack continues teardown according to state and configuration. Properly distinguishing these two operations—along with FIN, RST, EOF, and TIME_WAIT—helps build safe request/response protocols and read packet captures accurately.