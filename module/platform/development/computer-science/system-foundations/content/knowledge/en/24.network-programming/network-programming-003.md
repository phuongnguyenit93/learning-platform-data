# EOF, Half-Close, Reset, and Detecting Channel Termination

## 1. Ending a Network Channel Is More Than Just Closing a Socket

When two programs communicate over a network, they need to know when data has ended, when the other side will send no more data, and when a connection has been aborted abnormally. Misinterpreting termination signals can cause an application to wait forever, miss trailing data, treat an incomplete response as complete, or attempt to send more data over an unusable connection.

In network programming, especially with TCP, four concepts must be distinguished:

- **EOF (End Of File):** the state where the read interface indicates no more bytes will come from the stream in the direction being read. With TCP sockets, `recv()` returns 0 when the sender has closed its sending direction in an orderly manner and all previously sent data has been read.
- **Half-close:** one endpoint stops sending data while keeping the ability to receive data in the reverse direction.
- **FIN:** a TCP flag indicating that the sender will transmit no more bytes in that direction. FIN is an orderly termination of one direction of a TCP stream.
- **RST (Reset):** a TCP signal that aborts a connection abnormally. Applications usually receive an error rather than an orderly EOF.

A TCP connection is a bidirectional byte stream. The two directions can terminate at different times. Therefore, receiving EOF when reading does not necessarily mean the socket is completely unable to send data.

This lesson focuses on TCP and stream socket APIs. Other protocols such as UDP, QUIC, or application-layer protocols have their own termination rules, which must be clearly distinguished.

## 2. EOF in TCP and the Socket API

### 2.1. EOF Is a Result of a Read Operation

TCP provides an ordered, reliable byte stream within the scope of a connection. TCP does not mark boundaries between `send()` calls or between application messages. A single 100-byte send may be received across multiple reads; multiple small sends may also be returned in a single read.

When the peer calls an operation to close its sending direction in an orderly way, TCP transmits FIN. Once all data received prior to the FIN has been read by the application, a read operation on the receiving side reports end-of-stream with a return value of 0.

In POSIX-style socket APIs:

- `recv(fd, buf, size, 0) > 0`: that many bytes were received.
- `recv(fd, buf, size, 0) == 0`: the sender has terminated the TCP stream in the reading direction and no data remains pending.
- `recv(fd, buf, size, 0) == -1`: the read operation encountered an error; check `errno`.

The value 0 has a special meaning for TCP stream sockets. It is not a byte with value 0, nor does it mean "no data is available right now." For non-blocking sockets, no data currently available is usually indicated by `EAGAIN` or `EWOULDBLOCK`, depending on the API and platform.

### 2.2. EOF Is Not a Special Byte

EOF is not transmitted as a character or byte inside the stream. FIN is a TCP-layer signal, not application data. Only after TCP has processed FIN and earlier data has been completely read does the socket API represent the end state via a read return value of 0.

Consequently, an application cannot scan for an EOF byte inside TCP data. If an application protocol needs to distinguish multiple messages over the same connection, it must define its own framing, such as:

- A length field at the start of the message.
- A delimiter such as a CRLF-terminated line.
- Chunked syntax or a structure with an end marker.
- Closing the sending direction or closing the connection to mark the end of content.

Using EOF as a content delimiter is only suitable when the protocol specifies that each send stream ends after a single piece of data. If multiple messages must be sent over the same connection, closing the sending direction after each message is generally inappropriate.

### 2.3. Reading Data in a Loop

Applications must handle the case where a single read returns fewer bytes than requested. For example, if a protocol specifies a fixed 8-byte header, the application must loop until it receives 8 bytes, encounters EOF, or hits an error.

Simple C example with a blocking socket:

```c
#include <sys/socket.h>
#include <errno.h>
#include <stddef.h>
#include <unistd.h>

ssize_t read_exact(int fd, void *buffer, size_t length) {
    size_t received = 0;
    unsigned char *p = buffer;

    while (received < length) {
        ssize_t n = recv(fd, p + received, length - received, 0);

        if (n > 0) {
            received += (size_t)n;
            continue;
        }

        if (n == 0) {
            // EOF before receiving all length bytes
            return (ssize_t)received;
        }

        if (errno == EINTR) {
            continue;
        }

        return -1; // other error
    }

    return (ssize_t)received;
}
```

The function above illustrates accumulating data and handling early EOF. In production code, you must clearly distinguish return values for complete read, partial EOF, and error; also validate size limits and handle non-blocking sockets separately.

If `read_exact()` returns fewer bytes than required, the application must not automatically treat that partial data as a complete message. It must apply protocol rules: report a truncated message, process valid received parts, or abort the operation.

## 3. FIN: Orderly Termination of One TCP Direction

### 3.1. What Does FIN Mean?

TCP supports data transmission in two independent directions. Each direction has its own byte sequence numbers and close state. When one side sends FIN, it announces that no further application bytes will be sent in that direction.

FIN is acknowledged with ACK. FIN also occupies one position in the TCP sequence number space, even though FIN itself carries no application payload bytes. Data sent before FIN is still delivered to the receiving application in order before EOF is reported.

Closing a connection completely typically requires each side to terminate its own sending direction. Because the two sides may send FIN at different times, the closing process is commonly described as a four-way handshake, though some ACK/FIN packets may be combined under suitable conditions.

### 3.2. Normal Connection Teardown Sequence

Suppose A initiates closure first:

1. A sends FIN to indicate it will send no more data.
2. B acknowledges the FIN with ACK. B may continue sending data to A.
3. When B finishes its sending direction, B sends FIN.
4. A acknowledges B's FIN with ACK.
5. TCP at both ends transitions through the corresponding closing states; the active closer may remain in TIME_WAIT for a period of time.

Conceptual diagram:

    A (active closer)                         B
          |                                   |
          |-------------- FIN --------------->|
          |<------------- ACK ----------------|
          |                                   |
          |        B can still send           |
          |<------------ data ----------------|
          |                                   |
          |<------------- FIN ----------------|
          |-------------- ACK --------------->|
          |                                   |
          v                                   v
        closed                              closed

FIN only terminates the sending direction of the FIN sender. The recipient of FIN can still send data in the opposite direction until it closes its own sending direction.

### 3.3. When Does EOF Appear on the Receiving Side?

When TCP receives FIN, it knows the sender will transmit no more bytes. However, if data arrived prior to FIN and remains in the receive buffer, the application must read all of that data first. Only after that data has been consumed does the next read return 0.

This matters when using block-oriented read APIs. An application may receive data across multiple `recv()` calls and only receive 0 on the final call. Bytes received before EOF must not be ignored.

### 3.4. FIN vs. RST

FIN represents an orderly closure of one direction: previously sent data is processed in TCP order, and the receiver can read all of it before seeing EOF.

RST represents a connection reset. It typically occurs when one endpoint has no matching connection state, an application performs an abortive close, or the system encounters a condition requiring connection teardown. The receiving side usually sees an error such as `ECONNRESET` rather than a normal EOF.

## 4. Half-Close: Closing One Direction While Keeping the Other

### 4.1. What Is Half-Close?

**Half-close** occurs when one end of a TCP connection finishes its sending direction while continuing to receive data from the other side. This is a natural property of bidirectional TCP, not a new connection or a different socket type.

On POSIX, `shutdown(fd, SHUT_WR)` instructs the system to stop sending data over the socket and perform an orderly close of the sending direction. The peer will receive FIN after any previously queued data is processed per TCP rules. The local socket can still receive data.

Conversely, `shutdown(fd, SHUT_RD)` disables local receiving according to platform semantics; it is not a way to tell the peer that we have finished sending data. `shutdown(fd, SHUT_RDWR)` requests shutting down both directions locally.

### 4.2. Example: Sending a Request and Reading Response Until EOF

A simple protocol might specify that the client sends the entire request body and then half-closes its sending direction. The server reads until EOF to know the request is complete, processes it, and sends back the response. The client keeps its receiving direction open to read the response.

Client:

```c
send_all(fd, request, request_length);
shutdown(fd, SHUT_WR);  // send no more; can still receive
read_response_until_eof(fd);
```

Server:

```c
read_request_until_eof(fd);  // FIN from client produces EOF after data
process_request();
send_all(fd, response, response_length);
shutdown(fd, SHUT_WR);      // finish response direction
close(fd);
```

This is a conceptual example; full error checking, timeouts, size limits, and complete send/receive loops must be implemented. If the server needs to keep the connection open to exchange multiple requests, the protocol should use explicit framing instead of relying on EOF to terminate each request.

### 4.3. Why Is Half-Close Useful?

Half-close fits protocols where one side needs to signal "I have sent all input data" while still needing to receive a result. Benefits include:

- The receiver knows input content is complete without guessing based on idle silence.
- The sender does not have to close the socket completely, so it can still read the response.
- Both directions can finish independently, letting the protocol clearly express data lifecycles.
- It can avoid special end markers in protocols where EOF is already defined as the terminator.

Half-close does not replace framing if a connection carries multiple messages or multiple request-response cycles. It only indicates that one direction of the byte stream has ended.

### 4.4. close() vs. shutdown()

`close(fd)` releases a file descriptor in the process. For a socket, when the last reference to the socket is closed, the system typically begins the TCP teardown sequence as configured. If the descriptor was duplicated via `dup()` or inherited across `fork()`, a single `close()` may only decrement the reference count while the socket remains open.

`shutdown(fd, SHUT_WR)` acts directly on the socket's sending direction, even if other descriptors referencing the socket still exist. It is the right tool when half-close is needed.

Comparison table:

| Operation | Primary Effect | Can Data Still Be Received? |
|---|---|---|
| `shutdown(SHUT_WR)` | Terminates local sending direction | Yes, receiving direction still works |
| `shutdown(SHUT_RD)` | Disables local receiving per API | Should not be used to tell peer sending is done |
| `shutdown(SHUT_RDWR)` | Disables both directions locally | No |
| `close(fd)` | Closes descriptor; socket only loses all references when no descriptors remain | Depends on remaining references and socket state |

Exact socket closing and linger details vary by operating system and configuration. You should not infer the entire TCP state solely from one descriptor having been closed.

## 5. RST: Abnormal Termination and Connection Errors

### 5.1. What Does RST Indicate?

**RST (Reset)** is a TCP flag used to reject or abort a connection. It does not mean "all data sent normally" like FIN. Situations that can generate RST include:

- A packet arrives at a port with no listening process.
- A packet arrives for a connection for which the system no longer has matching state.
- An application or operating system aborts a connection.
- Certain protocol errors or TCP state conditions force a connection reset.

When a valid RST is received for a connection, TCP reports a connection reset to the application. Subsequent reads or writes may return an error such as `ECONNRESET`, depending on timing and buffered data state.

### 5.2. How Do FIN and RST Differ?

| Criterion | FIN | RST |
|---|---|---|
| Meaning | Orderly termination of one direction | Abnormal connection abort |
| Previously sent data | Processed in TCP order; application can read all before EOF | No guarantee of normal stream-ordered application completion |
| Common read outcome | Remaining data, then returns 0 | Reset error such as ECONNRESET; details depend on state |
| Half-close | Reverse direction can continue | Connection is reset; not usable as half-close |
| Protocol role | Signals no more bytes in one direction | Signals connection is no longer valid |

RST must not be treated as another form of EOF. If an application needs to distinguish valid completion from communication failure, it must handle a read return of 0 separately from error codes.

### 5.3. Abortive Close and Unread Data

If an application closes a socket while unread data remains, or configures linger in abortive mode on some platforms, the connection may be reset instead of going through normal teardown. Exact `SO_LINGER` semantics, timeouts, and behavior with pending data depend on the operating system.

Do not rely on closing a socket to guarantee that application data was processed by the peer. A successful `send()` usually only means the data was accepted into the operating system's send buffer; it does not prove the remote application read, validated, or durably stored the data.

If application-layer processing confirmation is needed, the protocol should include an explicit response or acknowledgment, such as a transaction ID and completion status.

## 6. Detecting Termination via the Socket API

### 6.1. Blocking Sockets

With a blocking socket, `recv()` waits until data, EOF, or an error arrives. Applications typically read in a loop:

```c
for (;;) {
    ssize_t n = recv(fd, buffer, sizeof buffer, 0);

    if (n > 0) {
        consume_bytes(buffer, (size_t)n);
    } else if (n == 0) {
        // Orderly EOF in peer -> local direction
        finish_input_stream();
        break;
    } else if (errno == EINTR) {
        continue;
    } else {
        handle_socket_error(errno);
        break;
    }
}
```

The loop must process data before handling EOF. If the application is reading a fixed-length message, it must compare the number of bytes received against the expected length. EOF arriving before enough bytes are read indicates a truncated message, unless the protocol permits shorter content.

### 6.2. Non-Blocking Sockets

With a non-blocking socket, `recv()` may return `EAGAIN` or `EWOULDBLOCK` when no data is currently available. That is not EOF. The application must wait for the next event via `poll`, `select`, `epoll`, kqueue, or an equivalent API.

When `recv()` returns 0 on a TCP stream socket, the receiving direction has reached EOF. That state is distinct from "no data right now."

### 6.3. Readiness Events and Hangup Events

Multiplexing APIs can report events such as readable, hangup, or peer half-close. For example, on Linux:

- `EPOLLIN`: reading can proceed without blocking under current conditions; still must call `recv()` to fetch data and check the result.
- `EPOLLRDHUP`: peer closed or is closing its sending direction; previously sent data may still remain in the receive buffer.
- `EPOLLHUP`: hangup on the object; still need to read any remaining data if the API allows.
- `EPOLLERR`: an error condition requiring inspection, typically by reading the error status or attempting appropriate I/O.

Do not close the socket immediately upon seeing HUP or RDHUP without reading all pending data first. A hangup event can appear alongside readable remaining data. Only the final result of `recv()` and protocol state tell you the stream has finished.

Exact event names and semantics differ among Linux epoll, BSD kqueue, Windows select/IOCP, and various runtimes. Follow the documentation of the API you are using.

## 7. EOF at the Application Layer: Framing and Protocols

### 7.1. TCP Does Not Preserve Message Boundaries

TCP provides a byte stream. If an application calls:

```c
send(fd, "HELLO", 5, 0);
send(fd, "WORLD", 5, 0);
```

The receiver must not assume it will receive exactly two reads of 5 bytes each. It may receive 10 bytes in one call, 5 bytes then 5 bytes, or other splits. Therefore, the protocol must define message boundaries itself.

### 7.2. Three Common Framing Approaches

**Fixed length or length field.** Each message starts with a header containing the payload length. The receiver reads the full header, parses the length, checks limits, and reads the full payload. EOF before receiving all data indicates an incomplete message.

**Delimiter.** Messages end with a special sequence such as CRLF. The receiver accumulates data until the delimiter is found. If data can contain that sequence, the protocol needs appropriate escaping or encoding.

**EOF/closing the sending direction.** The protocol defines the remainder of the sending stream as a single payload. The sender uses FIN to signal end of data; the receiver reads until 0. This is simple for a single request or body, but does not support multiple independent messages in the same direction without additional framing.

### 7.3. HTTP Example

HTTP/1.1 has several ways to determine response body length, such as `Content-Length`, chunked transfer coding, or connection-close termination rules in certain cases. If `Content-Length` is known, the client must read the exact number of announced bytes. If chunked encoding is used, the client must read and parse chunks up to the terminating chunk. If a response is defined as ending at connection close, EOF can signal body completion.

Do not treat TCP EOF as the default terminator for every HTTP response. A persistent HTTP connection can stay open to send multiple requests and responses.

### 7.4. TLS close_notify vs. TCP FIN

With TLS, the security layer has its own close message: the `close_notify` alert. It informs the peer that the sender has ended TLS data in an orderly way. TCP FIN only signals the end of the TCP byte stream; it does not replace the TLS close message.

If a TLS connection ends with TCP FIN without `close_notify`, the TLS library may treat it as an unclean close or truncation, because it cannot be sure whether the application data was intentionally ended or cut off. API behavior depends on the TLS version and library, but applications must distinguish an orderly TLS close from an unexpected TCP EOF.

## 8. Safe Channel Termination Handling in Applications

A reliable network application should predefine its behavior when encountering EOF, FIN, RST, timeouts, and I/O errors.

### 8.1. Build a Clear State Machine

Connection states can be modeled at the application level:

| State | Meaning | Typical Action |
|---|---|---|
| OPEN | Can send and receive | Exchange data per protocol |
| LOCAL_SEND_CLOSED | Half-closed sending direction | Send no more; keep reading response |
| PEER_SEND_CLOSED | Received EOF from peer | Read remaining data, finish input; may still send |
| BOTH_SEND_CLOSED | Both sending directions ended | Complete protocol and release socket |
| RESET / FAILED | Connection reset or errored | Abort incomplete work, record error |
| CLOSED | Application released socket | Perform no further I/O |

State names are conceptual. An application may need finer-grained states, such as waiting for acknowledgment, draining data, or timing out.

### 8.2. Time and Size Limits

If an application reads until EOF, a peer might hold the connection open indefinitely without sending more bytes. Therefore, appropriate timeouts or deadlines must be set. At the same time, total data size must be bounded so a peer cannot send unbounded content and exhaust memory.

For protocols requiring fixed lengths, reject lengths exceeding the threshold before allocating memory. For delimiter-based framing, bound the maximum length before the delimiter appears.

### 8.3. Do Not Confuse EOF with Timeouts or Errors

| Result | Meaning | Handling |
|---|---|---|
| `recv() > 0` | Data available | Consume received bytes |
| `recv() == 0` on TCP stream | Orderly EOF in receive direction | Finish input stream after processing remaining data |
| `EAGAIN` / `EWOULDBLOCK` | No data right now on non-blocking socket | Wait for event or retry later |
| Timeout | Wait deadline exceeded per application policy | Cancel, retry, or transition state per protocol |
| `ECONNRESET` | Connection reset | Handle error; do not treat as normal completion |
| `EPIPE` / SIGPIPE on send | Peer no longer receiving or socket closed per related state | Stop sending and handle error |

Exact error codes depend on the operating system, timing, and socket state. Applications must distinguish transient conditions from broken connections.

### 8.4. Sending Everything Does Not Mean the Peer Finished Processing

A successful `send()` only shows that data was accepted into the operating system's send path at the API level. It does not prove the data reached the peer application or was durably written.

If processing confirmation is required, the protocol needs an application-layer response, for example:

- An ACK confirming a complete message was received.
- A response containing a transaction ID and processing result.
- A commit acknowledgment confirming data was durably stored as promised by the service.

FIN is not a business ACK. It only signals the end of one direction of the byte stream.

## 9. Synthesis Example: Client Uploads a File and Receives a Result

Suppose a client uploads a file to a server over a dedicated TCP connection. The protocol specifies that the client sends the entire content and then half-closes its sending direction; the server reads until EOF to know the file transfer is complete.

Flow:

1. The client connects to the server and sends metadata such as filename, expected size, and transaction ID.
2. The client sends data in chunks; each `send()` may transmit fewer bytes than requested, so a send loop is required.
3. Once all bytes are sent, the client calls `shutdown(SHUT_WR)`.
4. The server continues reading data remaining in the TCP buffer, after which `recv()` returns 0 once the entire stream is read.
5. The server verifies size, checksum, or signature per protocol; if valid, the server saves the file and generates a result.
6. The server sends the response over its still-open sending direction, then calls `shutdown(SHUT_WR)` or closes the socket per protocol.
7. The client reads the response until completion, checks the status, and releases the socket.

If the client receives RST instead of EOF, it must treat the connection as abnormally aborted and determine the upload status via the transaction ID or a separate status query. It should not automatically resend the entire file as a new transaction if the server may already have saved it.

If the server fails to receive the expected size before EOF, it can mark the upload as truncated and refrain from publishing the file as complete.

## 10. Common Misconceptions

**"EOF is a special byte sent over the network."** No. With TCP, EOF is the outcome of a read operation after the peer's sending direction has ended and all remaining data has been read.

**"Receiving EOF means no more data can be sent."** No. The peer may have only closed its sending direction. The local application can still send responses if the reverse direction remains open.

**"FIN and RST are both just ways to close a socket."** FIN is an orderly closure of one direction; RST is an abnormal reset. Applications must handle these two outcomes differently.

**"close() and shutdown(SHUT_WR) are the same."** close releases a descriptor and only closes the socket when no applicable references remain; shutdown acts on the socket's communication direction, supporting half-close.

**"recv() returning EAGAIN means the peer has finished."** EAGAIN on a non-blocking socket means no data is currently available to read. EOF on a TCP stream is represented by a return value of 0.

**"TCP preserves the boundaries of send() calls."** No. TCP is a byte stream; applications must define their own framing.

**"A successful send() means the server processed the data."** No. It usually only confirms data was accepted on the sending side. An application-layer acknowledgment is needed to confirm processing.

**"Closing TCP is enough to terminate TLS safely."** No. TLS has `close_notify` to signal orderly TLS-layer termination; a bare TCP FIN may be treated by the library as truncation.

## 11. Connection to Computer Systems Foundations

EOF, half-close, and connection reset sit at the intersection of multiple layers:

- **Computer networking:** FIN, ACK, and RST are TCP flags governing the byte-stream lifecycle.
- **Operating systems:** the socket API surfaces EOF, errors, timeouts, and readiness states; the kernel manages send/receive buffers.
- **Processes and threads:** applications can block, use non-blocking I/O, or use an event loop to process data and termination events.
- **Devices and I/O:** NICs, DMA, interrupts, and receive queues move data into memory before the application reads it.
- **Cryptography and secure channels:** TLS uses `close_notify` to distinguish orderly TLS closure from unexpected TCP termination.
- **Distributed systems:** timeouts or resets do not prove server-side operations did not happen; transaction IDs and idempotency enable reconciliation and prevent duplicate side effects.

When designing a protocol, clearly define who can close each sending direction, how the receiver detects EOF, how messages are framed, how RST and timeouts are handled, and what acknowledgments the application requires to know work truly completed. Those rules ensure network channels terminate cleanly and truncated data is never mistaken for complete.
