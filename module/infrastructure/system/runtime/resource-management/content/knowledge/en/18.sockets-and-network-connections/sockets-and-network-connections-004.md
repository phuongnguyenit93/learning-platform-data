# Half-Close, EOF, and the Difference Between Ending Reads and Closing the Whole Socket

## 1. A TCP Socket Has Two Independent Data Directions

TCP provides a full-duplex byte stream: both ends of a connection can send and receive data simultaneously. Each transfer direction has its own closing state. Therefore, one end can signal that it will send no more data while continuing to receive data from the other end.

This capability to close one direction is called **half-close**. In Java, `Socket.shutdownOutput()` closes the send direction of the local socket; `Socket.shutdownInput()` ends the receive direction on the local side. `Socket.close()` closes the entire socket and releases connection resources on the process side.

Distinguishing these operations is important for request-response protocols. For example, a client finishes sending a request and uses `shutdownOutput()` to tell the server the request has ended. The server reads until EOF, processes the request, and can still send a response back to the client. If the client called `close()` immediately after sending the request, it would also close the receive direction and might be unable to read the response.

## 2. Half-Close at the TCP Level

TCP maintains separate send and receive states for each direction. When an endpoint sends a FIN, it announces that no further application bytes will be sent in that direction. Bytes sent prior to the FIN are still delivered in order before the peer observes the end of the stream.

Example:

```text
Client                                      Server
  | -------- request bytes ----------------> |
  | -------- FIN (shutdownOutput) ----------> |
  |                                          | reads entire request
  | <------- response bytes ---------------- |
  | <------- FIN ---------------------------- |
  | reads response until EOF                 |
  |                                          |
  | close()                                  | close()
```

After the client sends FIN, the client → server direction ends. The server → client direction can still transmit the response. When the server sends FIN, the client reads all response bytes sent prior to FIN and then observes EOF. Each side must still close its local socket to release descriptors/handles and complete the lifecycle.

FIN is not an application message with a payload. It is a TCP control signal indicating the send direction has ended. TCP guarantees data sent before FIN is delivered in order or the connection reports an error; FIN does not replace business confirmation that the server processed the request.

## 3. What Does EOF Mean When Reading a Socket?

In Java, when reading from `InputStream`, a return value of `-1` indicates the input stream has ended. With `BufferedReader.readLine()`, a return value of `null` indicates EOF has been reached.

EOF is the state of the read direction observed by the code. It does not by itself prove the entire socket is closed. Possible causes include:

- The peer sent FIN and all bytes prior to FIN have been read.
- Local code called `socket.shutdownInput()`; subsequent reads observe end-of-stream.
- An upper abstraction or wrapper terminated the input stream.

Therefore, when reading `-1`, understand that no more bytes can be read from that stream. To determine the cause, correlate protocol state, socket state, and logs from both ends of the connection.

### 3.1. EOF Differs from Empty Data

Reading a buffer of length 0 is not EOF. With `InputStream.read(byte[])`, `-1` is EOF; a positive number is the number of bytes read. With `SocketChannel` in non-blocking mode, `read()` can return `0` when no data is currently available; `-1` is end-of-stream.

With `BufferedReader.readLine()`:

- `""` is an empty line terminated by a newline.
- `null` is EOF.
- A final line without a trailing newline can still be returned before the next read returns `null`.

Do not use an empty string or a length-0 buffer as an indicator of connection termination unless the protocol explicitly defines it.

### 3.2. EOF Is Not Always a Message Boundary

TCP is a byte stream and does not preserve boundaries between the sender's `write()` calls. A single `read()` can return part of a message, multiple messages, or combined fragments depending on buffers and timing.

EOF can only be used as a message delimiter if the protocol specifies the sender will half-close its send direction after sending exactly one message/request. For persistent connections or multiple requests over the same socket, EOF cannot be used to separate individual messages; framing is required, such as:

- Length prefix: send the length before the payload.
- Delimiter: terminate records with a specified character/byte with proper escaping.
- Fixed-size frame: every record has a fixed size.
- Dedicated protocol framing such as HTTP message boundaries.

## 4. Differences Between shutdownInput, shutdownOutput, and close

| API | Effect on Local Side | Remaining Direction Usable? | Common Purpose |
|---|---|---|---|
| `shutdownOutput()` | Stops sending further bytes; TCP sends FIN for the send direction after written data | Input can still be read | Signal to peer that request sending is finished while waiting for response |
| `shutdownInput()` | Places local read direction into end-of-stream; later arriving data is discarded per socket semantics | Output can still be written | No longer want to receive data, yet still need to send final info |
| `close()` | Closes the entire socket and associated streams locally | No | End connection lifecycle and release resources |

`shutdownInput()` is not a way to ask the peer to stop sending with application-level acknowledgement. The peer may keep sending data unaware that the local application discarded the receive direction. To communicate business state, send a control message before shutting down or closing.

`shutdownOutput()` does not close the socket completely. After calling it, subsequent writes fail; the read direction can still operate. `close()` closes the socket and streams obtained from that socket. You cannot continue reading a response after closing the socket.

## 5. Example: Client Sends Request Then Half-Closes Output

In the following example, the client sends the entire request, calls `shutdownOutput()` to signal end of request, then reads the response until EOF. The socket is closed via try-with-resources upon completion.

```java
byte[] exchange(InetSocketAddress address, byte[] request)
        throws IOException {
    try (Socket socket = new Socket()) {
        socket.connect(address, 2_000);
        socket.setSoTimeout(5_000);

        InputStream input = socket.getInputStream();
        OutputStream output = socket.getOutputStream();

        output.write(request);
        output.flush();
        socket.shutdownOutput();

        ByteArrayOutputStream response = new ByteArrayOutputStream();
        byte[] buffer = new byte[8 * 1024];
        int count;
        while ((count = input.read(buffer)) != -1) {
            response.write(buffer, 0, count);
        }
        return response.toByteArray();
    }
}
```

Do not close `input` or `output` individually before finishing reading the response: closing a stream obtained from `Socket` closes the associated socket. To half-close one direction, use `shutdownOutput()` or `shutdownInput()` on the socket.

This example assumes the protocol defines EOF from the client as the end of the request and the server will close its output direction after sending the response. It also collects the response onto the heap, so it fits only bounded response sizes. For large payloads, stream to a file or bounded consumer while enforcing maximum response bytes to avoid heap exhaustion.

`flush()` pushes data through application buffer layers down to the socket stream; it does not prove the peer received or processed the data. `shutdownOutput()` signals the end of the send direction in TCP. If business confirmation is needed, the protocol must include an acknowledgement from the server.

## 6. Example: Server Reads EOF Then Sends Response

The server can read a request until EOF and then write the response on the reverse direction:

```java
void handle(Socket socket) throws IOException {
    try (Socket connection = socket) {
        InputStream input = connection.getInputStream();
        OutputStream output = connection.getOutputStream();

        byte[] request = readRequestWithLimit(input, 1_048_576);
        byte[] response = processRequest(request);

        output.write(response);
        output.flush();
        connection.shutdownOutput();
    }
}
```

`readRequestWithLimit()` is an application helper that must read until `-1` and reject if the request exceeds the limit. Do not use unbounded `readAllBytes()` on a client-controlled socket: a client could send infinitely or never send FIN, causing the server to hold the socket, thread, and buffers indefinitely.

The server can still write the response after reading EOF because EOF only ends the client → server direction. After the response is sent, `shutdownOutput()` sends FIN along the server → client direction. Finally, try-with-resources closes the entire socket.

If the server needs to handle multiple requests on one connection, the protocol should define explicit framing rather than waiting for EOF per request. Waiting for EOF on a persistent connection can cause the server to wait forever while the client waits for a response.

## 7. Avoiding Deadlocks Caused by Waiting for EOF in the Wrong Protocol

A common deadlock occurs when both sides wait for EOF before sending a response:

```text
Client: sends request -> waits for EOF to read response
Server: waits for EOF to know request ended -> only then sends response
```

If the client does not call `shutdownOutput()`, the server never receives FIN and keeps waiting. The client receives no response because the server has not sent one. Both sides wait on each other.

To avoid this:

- Clearly define how requests end: EOF/half-close, length prefix, or delimiter.
- If using EOF, the sender must call `shutdownOutput()` after sending the request.
- Set read timeouts and overall deadlines to detect peers that fail to complete framing.
- Do not use EOF for individual messages on persistent connections.
- Log protocol phases to know whether code is waiting for request body, response, or FIN.

## 8. Socket.close() and Releasing Resources

`Socket.close()` closes the local socket and associated streams, releasing file descriptors/handles and process-owned network resources. Closing the socket is also a way to cancel pending I/O on another thread; a reading/writing thread may receive `SocketException` or a corresponding I/O error.

`close()` terminates the socket's lifecycle. Once closed, do not reuse the socket for new requests. A half-closed connection is also generally unsuitable to return to a connection pool because one direction has ended and the protocol state is no longer a normal full-duplex connection.

A few notes:

- Close sockets in `finally` or try-with-resources.
- Ensure only the socket's owner decides to close the entire connection.
- If multiple tasks share a socket, coordinate so one task does not close the socket while another still needs to read/write.
- Do not leave sockets open after a request completes just waiting for GC.
- Monitor open sockets/FDs, connection pools, and connection hold durations.

### 8.1. SO_LINGER Affects close

`SO_LINGER` can alter `close()` behavior when unsent data remains. With a positive linger, `close()` may wait a bounded time for data to be sent; with linger set to 0, some operating systems perform an abortive close, often causing the peer to see a reset instead of a normal FIN.

Do not enable `SO_LINGER` arbitrarily to "guarantee all data is sent." It can block the thread closing the socket and impact shutdown latency. If the protocol needs confirmation that a response was processed, use application-level acknowledgements rather than relying on `close()` or TCP FIN.

## 9. Distinguishing FIN, RST, and EOF

| Event | Common Meaning | Application-Side Symptom |
|---|---|---|
| FIN | Peer orderly terminated its send direction | Reads all data prior to FIN then receives EOF (`-1`) |
| RST | Connection was reset/aborted | Usually receives `SocketException` or I/O error instead of normal EOF |
| Local `shutdownInput()` | Local application ended read direction | Subsequent reads return EOF; later arriving data is dropped per socket semantics |
| Local `close()` | Process closed entire socket | Subsequent I/O fails; socket resources are released |
| Read timeout | No data within configured wait period | `SocketTimeoutException`; socket is not necessarily closed |

FIN is an orderly end of one direction of a byte stream. RST is an abnormal reset. However, exception details and observed timing depend on OS, timing, buffers, and the API in use. Do not classify root causes from a single exception message alone; cross-check packet captures, logs from both ends, and connection state.

## 10. Timeouts: Read Timeout Is Neither EOF Nor Close

With `Socket`, `setSoTimeout(milliseconds)` bounds the wait time of a single blocking read operation. If time expires without data, read throws `SocketTimeoutException`. This timeout does not send FIN, does not close the socket, and does not mean the peer ended the stream.

After `SocketTimeoutException`, the socket can usually still be used for further reads if the protocol and connection state permit. The application must decide:

- Continue waiting if the overall deadline still has budget and the protocol allows it.
- Send a cancel or request-timeout message if supported by the protocol.
- Close the socket if the operation is no longer useful or the connection is no longer safe to reuse.

`Socket.connect(endpoint, timeout)` bounds connection establishment time. `SO_TIMEOUT` is not a write timeout for classic blocking sockets. To enforce an overall send/receive deadline, compute remaining budget using `System.nanoTime()` and use APIs/clients with suitable timeout support; if an operation expires without a dedicated cancellation path, close the socket per ownership.

Do not set a very large timeout and treat it as lifecycle management. A peer could send one byte periodically to prevent read timeouts while the overall operation exceeds its deadline. Overall deadlines must be checked independently.

## 11. SocketChannel Also Supports Half-Close

`SocketChannel` provides `shutdownInput()` and `shutdownOutput()` similarly to `Socket`. `read()` returns `-1` when the read direction has ended. In non-blocking mode, `read()` can return `0` when no bytes are currently available; never treat `0` as EOF.

```java
try (SocketChannel channel = SocketChannel.open()) {
    channel.configureBlocking(false);
    channel.connect(address);

    // Pseudocode: wait for OP_CONNECT and call finishConnect() when ready.
    // Once connected, write the entire request via OP_WRITE;
    // write() may write partially or return 0.
    // Only after the request buffer is completely written:
    channel.shutdownOutput();

    // Read response via OP_READ until read() returns -1.
}
```

This is illustrative pseudocode/skeleton, not a complete non-blocking loop; real code must manage `Selector`, connect/write/read states, unwritten buffers, and deadlines. `shutdownOutput()` should only be called after the entire request buffer has been written to the channel. If bytes remain in an application buffer, they will not be sent automatically after output has been shut down.

With `SocketChannel`, closing the channel closes the corresponding socket. Do not close the channel simply because one `read()` returns 0; that merely indicates no data is available at that moment.

## 12. Half-Close in Connection Pools and Persistent Protocols

Connection pools typically manage sockets for reuse across multiple requests. Half-close renders a connection unable to operate normally in full duplex:

- If output is shut down, the connection cannot send new requests.
- If input is shut down, the connection cannot receive new responses.
- If the peer sent FIN, the pool must mark the connection unsuitable for reuse after reading remaining valid data.
- If RST or an I/O error occurs, remove the connection from the pool and do not return it to a healthy idle state.

A pool must distinguish active, idle, half-closed, invalid, and closed connections. A health check that only checks `Socket.isConnected()` is insufficient; that method tells whether the socket was ever connected, not whether the connection is currently usable. Checking `isClosed()`, `isInputShutdown()`, and `isOutputShutdown()` reveals local state, but only actual I/O or a protocol health check verifies real exchange capability.

With HTTP keep-alive or other persistent protocols, closing the send direction can end connection reusability. Follow the protocol's framing and lifecycle rather than applying EOF per request.

## 13. Cancellation: When to Use shutdownInput/Output, When to Close?

Cancellation should reflect the specific goal:

| Goal | Potentially Appropriate Action | Note |
|---|---|---|
| Finished sending request, still awaiting response | `shutdownOutput()` | Do not close input; wait for response per deadline |
| Want to stop sending further data while still receiving final notice | `shutdownOutput()` | Protocol must define send-end state |
| No longer need incoming data while still sending final data | `shutdownInput()` | Peer may not know receive direction was dropped |
| Cancel entire operation and release socket | `close()` | Pending I/O may throw exceptions; owner must clean up |
| Single read wait timed out | Handle `SocketTimeoutException` | Does not automatically mean close; decide per deadline/protocol |

If a task is canceled while reading a socket, `Thread.interrupt()` is not always enough to release classic blocking socket I/O. The socket-owning component may need to close the socket to unblock the read, while ensuring it does not disrupt other tasks sharing the connection.

## 14. Monitoring Sockets and Connection States

In long-running services, observe both socket counts and protocol stages:

| Metric | Meaning |
|---|---|
| `open_sockets` | Number of open sockets |
| `active_connections` | Connections currently processing requests |
| `idle_connections` | Pooled connections waiting for reuse |
| `half_closed_connections` | Connections with one direction shut down / EOF |
| `connection_close_total` | Total closed connections |
| `connection_reset_total` | Recognized reset errors |
| `read_eof_total` | Reads ending with EOF |
| `read_timeout_total` | Read timeout occurrences |
| `socket_open_duration` | Socket hold duration |
| `bytes_read` / `bytes_written` | Traffic per connection or service |
| `connection_pool_pending` | Borrowers waiting for a connection |

Do not use remote IP, user ID, or connection ID as high-cardinality metric labels. Put IDs into sampled traces/logs for per-connection investigation.

When diagnosing, correlate:

- Thread dumps to find threads blocked in read/write.
- Process FD/socket counts.
- Connection pool active/idle/pending.
- FIN/RST and retransmissions in packet captures where permitted.
- Protocol phase logs: reading headers, body, waiting for EOF, or sending response.
- Request timeouts and deadlines.

## 15. Common Design Mistakes

- **Calling `close()` after sending a request before reading the response:** closes both directions. Use `shutdownOutput()` if the protocol needs half-close.
- **Assuming EOF means the socket is completely closed:** EOF only shows the read direction ended. The local socket may still be able to send.
- **Waiting for EOF in persistent protocols:** the peer does not send FIN because the connection is reused for other requests. Use message framing.
- **Both sides waiting for EOF:** neither sends a response. Explicitly define which side half-closes and when.
- **Closing InputStream/OutputStream separately to half-close:** closing streams obtained from Socket closes the associated socket. Use `shutdownInput/Output()`.
- **Treating read timeout as EOF:** timeout means no data arrived during the wait; the socket is not necessarily closed.
- **Treating `flush()` as peer acknowledgement:** flush is not an acknowledgement. Use application-layer responses/acks.
- **Returning half-closed sockets to the pool:** the connection lacks both directions for new requests. Mark invalid/closed per protocol.
- **Relying on `isConnected()` for health checks:** the socket may have once connected but now be closed or peer lost. Check state and protocol.
- **Using EOF as a message delimiter without payload bounds:** a peer can send endlessly. Set maximum bytes and deadlines.
- **Not closing sockets on cancellation:** threads and FDs can be held long-term. Owners must cancel I/O and close per lifecycle.

## 16. Implementation Checklist

- Does the protocol explicitly define framing and request termination conditions?
- Is EOF actually used as a delimiter or merely stream termination state?
- If using half-close, does the sender call `shutdownOutput()` after finishing sending?
- Can the receiver send a response after receiving EOF?
- Does code distinguish `shutdownInput()`, `shutdownOutput()`, and `close()`?
- Does closing a stream obtained from Socket accidentally close the entire connection?
- Are request/response size limits and overall deadlines enforced?
- Are EOF, RST, `SocketTimeoutException`, and local close distinguished?
- Does cancellation close the socket when needed to unblock I/O with a clear owner?
- Are half-closed connections excluded from pools?
- Are socket/FD counts, read timeouts, EOFs, resets, and connection durations monitored?
- Have tests covered peer sending FIN, RST, omitting FIN, slow sending, and mid-stream disconnects?

## 17. Conclusion

Half-close allows ending one direction of TCP while keeping the opposite direction operational. In Java, `shutdownOutput()` is commonly used to signal that sending a request is complete while continuing to read the response; EOF (`-1` from `InputStream`) indicates the read direction ended, not that the entire socket is closed. `shutdownInput()` ends local reception, whereas `close()` closes the whole socket and frees resources.

Use EOF as a message boundary only when the protocol defines that the sender half-closes after exactly one request; for persistent connections, dedicated framing is needed. Enforce timeouts/deadlines, bound payloads, manage ownership during cancellation, and exclude half-closed connections from reuse pools. Distinguishing FIN, RST, EOF, and read timeouts enables applications to manage socket lifecycles correctly, avoid EOF deadlocks, and prevent holding useless file descriptors or connections.
