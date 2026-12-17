# EOF on Read and Remaining Data in the Buffer

TCP provides an ordered byte stream to the application. When a peer ends its sending direction by sending FIN, TCP records that no more new bytes will arrive from that direction. However, the application may still have data received before FIN waiting in the receive buffer. Therefore, a `recv()` call does not necessarily return EOF immediately as soon as FIN arrives.

The application reads the previously queued bytes first. Only after all data before FIN has been consumed does the next read operation report the end of the stream via the API's special return value: `recv()` returns 0 bytes in TCP sockets; Python returns `b""`. This is EOF on the receiving direction. The TCP connection can still have the opposite direction active if the application only performed a half-close.

After this lesson, you can:

- Explain the relationship between TCP's FIN and the EOF observed by an application when reading a socket.
- Distinguish between FIN having arrived and the application having read all data remaining in the receive buffer.
- Write TCP read loops that handle partial reads and EOF properly.
- Explain half-close and why one direction can end while the other still sends data.
- Distinguish TCP EOF from empty UDP datagrams, timeouts, and connection reset errors.
- Diagnose situations where an application reads incomplete data or waits forever because it does not handle EOF.

## 1. EOF Signals the End of One Direction of a TCP Stream

TCP is a *full-duplex* protocol: both ends can send data independently in both directions. Each direction has its own sequence number space and can terminate independently.

When an application has no more data to send, it can ask TCP to close the sending direction. TCP sends a segment with the **FIN** flag. FIN consumes one position in the sequence space, just like SYN; the peer acknowledges FIN with an ACK. After TCP receives FIN in order, it knows the peer will send no more bytes in that direction.

In stream-oriented socket APIs, this termination state is represented as EOF when the application reads. EOF is not a special byte embedded in the payload. It is a read result provided by the TCP stack when the receiving direction has ended and no previously received data remains in the read queue.

```text
Sending peer                     Receiving application
   |                                  |
   |  DATA: "Hello"                   |
   |--------------------------------->|  data is queued in receive buffer
   |                                  |
   |  FIN                             |
   |--------------------------------->|  TCP records end of sending direction
   |                                  |
   |                         recv() -> "Hello"
   |                         recv() -> b"" / 0 bytes (EOF)
```

The diagram depicts the simple case where all data has arrived and been read. In practice, data may arrive across multiple segments, be read across multiple calls, and FIN may arrive while the application still has unread data.

## 2. FIN Arriving Does Not Mean the Receive Buffer Is Empty

TCP preserves byte order. If the peer sends data and then sends FIN, FIN comes after the sent bytes in that direction's sequence space. The TCP stack only delivers the data stream up to the application in order. Data before FIN may already have been received and sit in the receive buffer without the application having read it yet.

For example, the peer sends 10,000 bytes and then sends FIN. The application calls `recv(4096)` multiple times. One possible breakdown of results is:

| Read Call | Result | Meaning |
|---:|---:|---|
| 1 | 4096 bytes | Data available in receive buffer |
| 2 | 4096 bytes | More received data waiting |
| 3 | 1808 bytes | Finished reading all 10,000 bytes before FIN |
| 4 | 0 bytes | No data remains before FIN; peer's sending direction has ended |

Actual returned sizes may vary. `recv(n)` can return fewer than `n` bytes even when the peer has not closed the connection, because TCP is a byte stream and the API returns currently available bytes based on OS conditions. Applications must not assume a single `recv(4096)` call always returns all 4096 bytes.

The crucial point is that **received data is read before EOF**. If an application stops reading as soon as it knows the peer sent FIN or when a socket-readable event occurs, it can miss data sitting in the buffer.

### Receive Buffer and In-Order Delivery to the Application

The receive buffer is a buffer area managed by the TCP stack for the socket. When segments arrive, TCP checks sequence numbers, handles duplicate or out-of-order data, and provides a contiguous byte stream to the application. Bytes not yet eligible for in-order delivery may be held in TCP's buffer.

When FIN is accepted after all bytes preceding it in the stream, TCP records the end-of-receive-direction state. If the application has not yet read all queued bytes, those bytes are still returned before the API reports EOF. Consequently, the time when FIN arrives on the network and the time when the application observes EOF can be significantly apart if the application reads slowly.

## 3. Reading TCP Properly: Partial Reads and EOF

A TCP read loop must handle three main cases:

1. The API returns more than 0 bytes: process the exact number of bytes just received and continue reading.
2. The API returns 0 bytes for a read request with length greater than 0: the peer has ended its sending direction in an orderly manner and all data before FIN has been read.
3. The API reports an error: handle according to the error type, such as connection reset or locally closed socket.

### Python Example

```python
def read_until_eof(sock):
    chunks = []

    while True:
        data = sock.recv(4096)

        if data == b"":
            # TCP peer ended sending direction and buffer has been completely read.
            break

        chunks.append(data)

    return b"".join(chunks)
```

This example reads until EOF and joins the parts into one data block. For large data, do not keep the entire content in RAM; process or write each chunk immediately as it is received.

```python
def copy_until_eof(sock, output_file):
    total = 0

    while True:
        data = sock.recv(4096)
        if data == b"":
            return total

        output_file.write(data)
        total += len(data)
```

Both examples assume the socket is in blocking mode with no timeout configured. If the socket is non-blocking, a read operation may raise `BlockingIOError`/`EAGAIN` when no data is currently available; that is not EOF. If a timeout is set, a timeout is also a different state from EOF.

Do not call `recv(0)` to check for EOF: a 0-byte read request may return an empty string even when the connection is still open. Use a read size greater than 0 and interpret the result according to the socket type.

## 4. Half-Close: Closing One Direction, Keeping the Other

TCP supports *half-close*. An application can signal that it is sending no more data while still continuing to receive data from the peer.

For example, a client sends a request and then signals the end of its sending direction with `shutdown(SHUT_WR)`. The server reads until EOF, knows the request has ended, and then sends a response back to the client. The client continues reading the response until the server also closes its sending direction.

```text
Client                                      Server
  |                                           |
  |  Request bytes                            |
  |------------------------------------------>|
  |                                           |
  |  FIN (client shuts down sending direction)|
  |------------------------------------------>|
  |                                           |  reads full request
  |                                           |  recv() -> EOF
  |                                           |
  |  Response bytes                           |
  |<------------------------------------------|
  |                                           |
  |  FIN (server ends sending direction)      |
  |<------------------------------------------|
  |                                           |
  |  recv() -> EOF                             |
  |                                           |
```

In Python, the client can do the following:

```python
import socket

with socket.create_connection(("127.0.0.1", 9000)) as sock:
    sock.sendall(b"request body")
    sock.shutdown(socket.SHUT_WR)

    response_parts = []
    while True:
        part = sock.recv(4096)
        if part == b"":
            break
        response_parts.append(part)

    response = b"".join(response_parts)
    print(response)
```

`shutdown(SHUT_WR)` tells TCP there is no more data to send in the client direction. It does not close the receiving direction, so the client can still receive the response. In the example, `with` closes the socket when exiting the block; at that point the local socket lifecycle ends.

On the server side, a receive loop up to EOF can determine that the request has ended:

```python
def handle_client(conn):
    request_parts = []

    while True:
        part = conn.recv(4096)
        if part == b"":
            break
        request_parts.append(part)

    request = b"".join(request_parts)
    response = process_request(request)
    conn.sendall(response)
    conn.shutdown(socket.SHUT_WR)
```

This is an illustrative example. In a real server, exception handling, request size limits, data validation, and avoiding unbounded buffering of chunks in RAM are required.

### How Does `shutdown()` Differ from `close()`?

- `shutdown(SHUT_WR)` ends the socket's sending direction, typically causing TCP to send FIN after data queued for sending. The socket remains readable.
- `shutdown(SHUT_RD)` disables receiving on the local side according to OS behavior; it is not a way to ask the peer to send EOF.
- `shutdown(SHUT_RDWR)` disables both directions at the socket level.
- `close()` releases a reference to the socket/file descriptor. When the TCP stack actually closes the connection depends on socket state, remaining references, and settings such as linger; `close()` should not be viewed as an exact synonym for `shutdown(SHUT_WR)`.

In application protocols, half-close is useful when one side needs to use EOF to mark the end of the request part while still expecting results in the opposite direction.

## 5. How Does EOF Differ from Timeout and Reset?

Applications need to distinguish an orderly termination from temporarily having no data or encountering a connection error.

| Situation | What the Application Observes | Meaning |
|---|---|---|
| TCP peer sends FIN and data before FIN has been read | `recv(n)` with `n > 0` returns 0; Python returns `b""` | EOF: peer ended sending direction in an orderly way |
| No new bytes yet, peer has not sent FIN | Blocking `recv()` keeps waiting; non-blocking may report `EAGAIN`/`BlockingIOError` | No data yet; stream may still be open |
| Configured timeout expires | API reports timeout or corresponding error | Wait time expired; does not prove peer closed |
| Peer sends RST or connection is reset | Usually receives error like `ECONNRESET`/`ConnectionResetError`; details depend on state and OS | Connection aborted abnormally |
| Application closes local socket | Subsequent operations on that socket are invalid or report error | Local resource has been closed |

FIN indicates an orderly end of a TCP direction. RST indicates aborting/resetting the connection state. When RST occurs, applications should not treat the reset error as a normal EOF or assume business data completed.

### Why Can `recv()` Report Readable When No Payload Remains?

In multiplexing APIs such as `select()`, `poll()`, or `epoll()`, a TCP socket can be reported ready for reading when:

- Data is waiting in the receive buffer.
- The peer has closed its sending direction and the application can read EOF.
- Certain error states exist that the application needs to observe.

Therefore, a readable event only means a read operation will not block in the same way as when the socket has nothing at all to report. It does not guarantee the next read returns payload with length greater than 0. The application must call `recv()` and check the result.

With event loops using edge-triggered I/O, follow the rule of reading until no data remains ready or `EAGAIN` is received, while also recording EOF to avoid waiting for a new event that will not arrive. Exact implementation details depend on the API and operating system.

## 6. TCP EOF Is Not Like an Empty UDP Datagram

Both APIs can return a value representing zero payload bytes, but the protocol semantics differ:

| Property | TCP Stream Socket | UDP Datagram Socket |
|---|---|---|
| Data unit | Continuous byte stream | Independent datagram |
| `recv()`/`recvfrom()` returns 0 bytes | EOF if read request length > 0 and data before FIN is exhausted | Can be a valid datagram with an empty payload |
| Peer termination | FIN closes one direction of the stream | UDP has no FIN or EOF at the transport layer |
| Subsequent receive | After orderly EOF, no new bytes from that direction | Can receive subsequent datagrams, including empty ones |

Therefore, you should not use the same loop or the same interpretation for TCP and UDP based solely on returned data length. With UDP, you must know whether a datagram was received and how long its payload is; an empty payload does not mean the peer closed the socket.

## 7. Using EOF for Application Message Framing

Because TCP is a byte stream, applications need a rule to determine when a message or payload is complete. Some protocols can use EOF to mark the end of content if each connection carries only one payload in that direction. This approach is simple, though usually unsuitable when multiple consecutive messages must be sent over the same connection.

Common framing methods include:

- **Fixed length:** each message has a known size.
- **Length field:** an application header declares the byte count of the body; the receiver reads that exact number of bytes.
- **Delimiter:** a special byte sequence marks the end, with escaping rules if that sequence can appear in the content.
- **EOF:** the sender ends its sending direction to signal no more bytes remain for the current content.

If using EOF for framing, the application must ensure the peer will actually half-close after sending content. If the peer keeps its sending direction open waiting for a response or another message, the receiver may wait forever. If using a length field or delimiter, EOF is usually treated as premature termination or truncated data if the full content per the rule has not been received.

For example, a server reading a request until EOF fits a one-request-per-connection protocol. With HTTP/1.1, determining body length typically relies on HTTP framing such as Content-Length or chunked transfer coding; you cannot assume every HTTP response ends with a TCP FIN. EOF is just one termination indicator an application protocol can use under defined conditions.

## 8. Diagnosing Remaining Data in the Buffer

When an application appears to receive incomplete data or fails to recognize termination, check from TCP up to application logic:

1. **Confirm FIN in capture:** find the segment with the FIN flag in the right data direction. Determine whether FIN was ACKed.
2. **Check data preceding FIN:** compare Sequence Number, payload length, and ACK to see if bytes before FIN were received contiguously.
3. **Check the read loop:** verify the application keeps reading after each partial read and only stops when `recv()` returns 0 with buffer size greater than 0.
4. **Check application bounds:** check whether the code stops after a single `recv()`, assumes one read returns the entire request, or discards data after detecting FIN.
5. **Distinguish FIN from RST:** FIN is an orderly one-way close; RST usually causes socket operations to error.
6. **Check timeouts and event loops:** timeouts, `EAGAIN`, and readable events are not EOF. Ensure the code handles each state separately.

### Useful Wireshark Filters

| Display filter | Purpose |
|---|---|
| `tcp.flags.fin == 1` | Find TCP segments with the FIN flag |
| `tcp.flags.reset == 1` | Find TCP segments with the RST flag |
| `tcp.len > 0` | Find segments carrying TCP payload |
| `tcp.stream == 0` | View a specific TCP stream; replace `0` with the stream number to inspect |
| `tcp.analysis.retransmission` | Find segments identified by Wireshark as retransmissions |

In a specific stream, choose Follow TCP Stream to view bidirectional data in Wireshark's reassembled order. Then cross-reference the packet list to find FIN, RST, and the final data segments. Follow TCP Stream is a reassembled view, so inspect the original packets when investigating packet loss, retransmissions, or out-of-order segments.

## 9. Practice Exercises

### Exercise 1: Observe Data Before EOF

Run a local TCP server that receives data using a `recv(4)` loop and prints the length of each chunk. From the client, send a string longer than 4 bytes and call `shutdown(SHUT_WR)`. Observe the server reading multiple chunks before `recv()` returns 0. Explain why FIN does not erase received data in the buffer.

### Exercise 2: Half-Close and Response

Create a server that reads until EOF and then sends a response. The client sends a request, calls `shutdown(SHUT_WR)`, and continues reading the response until EOF. Verify that both directions can end at different times.

### Exercise 3: Distinguish EOF from Timeout

Run a client with a socket timeout. Test two cases: the server keeps the connection open without sending data; the server sends FIN after sending some bytes. Record the difference between a timeout and `recv()` returning data followed by `b""`.

### Exercise 4: Compare FIN and RST

In a lab environment you control, observe an orderly closed connection and a reset connection. Compare the FIN/RST flags in Wireshark and how the application observes the result. Exact behavior on reset may depend on socket state and operating system.

### Exercise 5: Distinguish TCP EOF from an Empty UDP Datagram

Send a UDP datagram with an empty payload and receive it with `recvfrom()`. Compare with a TCP peer sending FIN after data. Explain why UDP's empty result is a datagram, whereas a TCP stream's empty result indicates EOF under valid read conditions.

## 10. Common Misconceptions

- **"Receiving FIN means discarding data left in the buffer."** False. TCP delivers bytes before FIN in order; the application reads them before seeing EOF.
- **"A single `recv(4096)` always returns all 4096 bytes."** False. TCP is a byte stream; a single read may return fewer bytes than requested.
- **"`recv()` returning 0 means timeout."** False for a TCP stream when the read request length is greater than 0. Timeouts are reported in an API-specific manner.
- **"EOF closes both TCP directions."** False. FIN ends the peer's sending direction; the opposite direction can still operate.
- **"FIN and RST are both normal closes."** False. FIN closes one direction in an orderly manner; RST resets the connection abnormally.
- **"A readable socket means payload is definitely present."** False. Readable can also indicate that reading will return EOF or an error state.
- **"UDP returning an empty payload means the peer closed."** False. UDP has valid empty datagrams and has no FIN/EOF at the transport layer.
- **"EOF is always the best way to delimit messages."** False. It suits some unidirectional or one-payload-per-connection protocols; many protocols need length fields or delimiters.

## 11. Mastery Check

Before moving to the next lesson, answer for yourself:

- [ ] What does FIN signal regarding the peer's sending direction?
- [ ] Why can an application still read data after FIN has arrived?
- [ ] When does `recv(n)` on a TCP stream return 0 bytes?
- [ ] Why must partial reads be handled instead of assuming one read returns all data?
- [ ] How does `shutdown(SHUT_WR)` differ semantically from `close()`?
- [ ] What workflow does half-close enable for applications?
- [ ] How do you distinguish EOF, timeout, `EAGAIN`, and connection reset?
- [ ] Why does a readable event not necessarily mean payload is present?
- [ ] Why does `recvfrom()` returning an empty payload on UDP not mean EOF?
- [ ] When can EOF be used to mark the end of an application message?

You have mastered this topic when you can explain why TCP retains and delivers bytes preceding FIN to the application, write read-until-EOF loops properly, and handle half-close without confusing it with timeouts, resets, or empty UDP datagrams.

## Key Terms

| Term | Meaning |
|---|---|
| EOF (End of File) | Read result indicating the TCP receive direction has ended and data before FIN has been fully consumed |
| FIN | TCP flag signaling the sender has no more data to send in that direction |
| Receive buffer | Buffer holding received TCP bytes waiting to be read by the application |
| Partial read | A read call returning fewer bytes than requested by the application |
| Half-close | Closing one TCP direction while keeping the other direction usable |
| `shutdown(SHUT_WR)` | Terminates the sending direction of a socket |
| RST | TCP flag requesting connection reset |
| Blocking I/O | Read operation that can wait until data, EOF, or an error appears |
| EAGAIN / EWOULDBLOCK | Non-blocking state indicating no data is currently available to read |
| Framing | Application-layer rule determining message boundaries or length on a byte stream |