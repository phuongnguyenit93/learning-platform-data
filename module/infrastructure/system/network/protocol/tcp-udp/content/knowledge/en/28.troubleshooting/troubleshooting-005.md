# Broken Pipe, EOF, and Writing to a Closed Connection

In TCP programming, two symptoms are frequently confused: **EOF when reading** and **Broken Pipe when writing**. EOF usually means the peer has closed its send direction of the stream in an orderly manner: the receiving application reads all pending data and then receives an end-of-stream indicator. Broken Pipe is an error in the write direction: the program attempts to send data over a socket where the receiving side is no longer accepting data, or the connection was closed/reset in a way that causes the write operation to fail.

Both situations relate to the TCP connection lifecycle, but they are not synonymous. TCP supports **half-close**, so one side can stop sending while continuing to receive. An application can read EOF and still be permitted to send a final response if the protocol allows it. Conversely, a successful `send()` call only indicates that the data was accepted locally; an error caused by the peer closing the connection may surface on a subsequent write.

This lesson belongs to the **NETWORK_PROTOCOL_TCP_UDP** module, chapter **Troubleshooting**. It helps you understand FIN/RST, distinguish read and write errors, handle EPIPE/BrokenPipeError, use `shutdown()` and `close()` properly, and diagnose issues with logs and packet captures.

## Objectives

After this lesson, you will be able to:

- Distinguish EOF in the read direction from Broken Pipe in the write direction.
- Explain FIN, RST, and TCP's half-close state.
- Understand why a write call can succeed even if the peer has already begun closing the connection.
- Distinguish `shutdown()` from `close()` and the role of `SO_LINGER`.
- Handle EPIPE, SIGPIPE, BrokenPipeError, and EOF in applications.
- Design protocols for orderly connection closure, timeouts, and final responses.
- Use Wireshark, tcpdump, and application logs to pinpoint the root cause.
- Avoid blind retries or continuing to write data to a broken socket.

## 1. EOF and Broken Pipe Belong to Different Directions

TCP is a bidirectional byte stream. Each direction can be closed independently:

- **Read direction:** the application receives data from the peer.
- **Write direction:** the application sends data to the peer.

EOF is a state the application observes in the read direction. Broken Pipe is an error when the application writes to a connection whose receiving side is no longer accepting data.

| Symptom | Operation | Common meaning |
|---|---|---|
| EOF | `recv()` returns 0 bytes | The peer orderly ended its send direction and all data has been read |
| Broken Pipe / EPIPE | `send()` or `write()` fails | The send direction can no longer deliver data to the peer |
| Connection reset / ECONNRESET | Read or write fails | The TCP stack received an RST or the connection was reset |
| Would block / EAGAIN | Non-blocking socket | Temporarily unable to read/write; does not mean the peer closed |
| Timeout | I/O waits past deadline | No direct proof yet that the peer has closed |

Exact exception names and error codes depend on the operating system, runtime, and API. On Unix-like systems, the common write error is EPIPE; Python typically raises `BrokenPipeError`. Some scenarios may return ECONNRESET instead of EPIPE.

### EOF Is Not a Separate Packet

EOF is a result at the socket API, not a special byte sent over the network. TCP signals the end of a send direction using FIN. Once the receiving TCP stack has delivered all bytes preceding the FIN to the application, the next read returns 0 bytes (or an empty byte string in Python).

If the application calls `recv` with a buffer large enough and receives data prior to the FIN, it receives that data first; only the subsequent read observes EOF. If FIN arrives while unread data remains in the buffer, that data is still delivered before EOF in TCP stream order.

## 2. FIN: Closing One Direction of TCP

FIN is a TCP signal indicating that the sender has no more bytes to transmit in that direction. FIN consumes one sequence number in the TCP sequence space.

A TCP connection has two independent data streams. When the client sends FIN, the client declares that it has finished its send direction. The server can still send data back to the client until the server's send direction is also closed.

~~~text
Client                                      Server
  |                                           |
  |---- request bytes ----------------------->|
  |                                           |
  |---- FIN --------------------------------->|
  |                                           |
  |<--- ACK ----------------------------------|
  |                                           |
  |<--- response bytes -----------------------|
  |                                           |
  |<--- FIN ----------------------------------|
  |                                           |
  |---- ACK --------------------------------->|
  |                                           |
~~~

This is an example of orderly closure with half-close: the client stops sending request data yet continues reading the response. The server receives EOF on the request read direction, processes the received data, sends the response, and closes its send direction.

### Half-Close

Half-close is the state where one direction of a connection is closed while the other remains active.

A useful pattern:

1. The client sends the entire request.
2. The client calls `shutdown(SHUT_WR)` to signal no more data will be sent.
3. The server reads until EOF and knows the request is complete.
4. The server sends the response.
5. The client continues reading the response until EOF or according to protocol framing.

Half-close is useful when EOF marks the end of a request. However, it does not suit every protocol. If a connection must carry multiple independent request-response exchanges, use message framing and explicit session-termination rules rather than sending FIN after each request.

## 3. RST: Resetting a Connection

RST (Reset) signals that the TCP connection is aborted or that a packet does not match a valid connection state according to the TCP stack. Unlike FIN, RST does not signify an orderly completion after data has been fully exchanged.

Common causes include:

- An application closes the socket in a manner that aborts the connection.
- An endpoint receives a packet for a connection that no longer exists.
- An application or operating system rejects the connection.
- A firewall or middlebox actively sends a TCP reset.
- A socket still has unread data when closed under certain implementation conditions.
- An I/O operation detects that the connection has already been reset.

When a peer receives RST, bytes not yet delivered to the application may be lost. The application typically receives a reset error instead of a normal EOF.

### How Do FIN and RST Differ?

| Property | FIN | RST |
|---|---|---|
| Meaning | Orderly end of one send direction | Abort/reset of connection state |
| Previously sent data | Preserved in order and readable before EOF | Undelivered data may be discarded |
| Common read result | Read all data and then receive EOF | Reset error, such as ECONNRESET |
| Connection close | Other direction can continue | Connection is aborted |
| Capture indicator | TCP FIN flag | TCP RST flag |

Not every FIN is an error. FIN is a normal part of the TCP lifecycle. RST can be valid in certain scenarios, but an unexpected RST while an application is actively exchanging data warrants investigation.

## 4. Why Can `send()` Succeed After the Peer Has Closed?

TCP operates asynchronously. The local application and the peer do not see connection state at the exact same instant.

For example:

1. The peer sends FIN or closes its socket.
2. The FIN is in transit or has reached the NIC, but has not yet been processed for the local application.
3. The local application calls `send()`.
4. The local kernel may still accept the bytes into the send buffer and return the accepted byte count.
5. Later, the kernel processes the FIN/RST or receives a network error.
6. The next write may fail with EPIPE, ECONNRESET, or a related error.

Therefore, do not interpret a successful `send()` as meaning the peer received or processed the data. It only confirms a local step.

### Three Levels of Confirmation to Distinguish

| Level | What is confirmed |
|---|---|
| `send()` returns success | The local socket API accepted some number of bytes |
| TCP ACK | The peer's TCP stack received the data in sequence space |
| Application business ACK | The peer application confirmed a defined processing state |

Even a TCP ACK does not prove the application parsed the request, wrote to the database, or completed the transaction. If an operation is critical, use application-layer response/commit acknowledgments and idempotency mechanisms when retrying.

## 5. How Do `shutdown()` and `close()` Differ?

`shutdown()` controls one or both data transfer directions of a socket. `close()` releases a socket descriptor/handle in the current process and initiates socket closure according to OS semantics.

### `shutdown(SHUT_WR)`

Stops sending data on the socket. The kernel sends FIN once queued data in the send direction has been processed per TCP rules. The application can still read data from the peer.

Use when the application wants to signal "I am done sending" while still needing to receive a response.

### `shutdown(SHUT_RD)`

Stops receiving data locally. Handling of subsequent arriving data depends on the OS and API. This is not the standard way to tell a peer that a request has ended; to signal the end of the send direction, use `SHUT_WR`.

### `shutdown(SHUT_RDWR)`

Stops both send and receive directions. Afterward, the socket can no longer be used for normal data exchange.

### `close()`

Closes the current descriptor/handle. If the descriptor is shared or duplicated, closing one descriptor does not necessarily release the underlying socket immediately. When the last reference is closed, the kernel runs the close procedure according to socket configuration and TCP state.

`close()` is not an application message. If a protocol requires confirming that an operation completed, send a business response before closing.

## 6. `SO_LINGER` and Graceful vs. Abortive Close

`SO_LINGER` controls how `close()` handles pending outbound data under certain conditions. Details can vary across operating systems, so consult the documentation of the target deployment platform.

Two cases to recognize:

- **Graceful close:** queued data is processed per TCP and the send direction ends with FIN.
- **Abortive close:** the socket is immediately torn down and the peer may receive RST; undelivered data may be lost.

On many BSD/POSIX-style operating systems, enabling linger with a timeout of 0 typically requests an abortive close. This actively aborts the connection, not a way to guarantee delivery of final data.

If linger is enabled with a positive timeout, `close()` may wait for data to be sent/ACKed up to that timeout. Exact behavior, including returning an error on timeout, depends on the platform.

Do not use `SO_LINGER(0)` as a trick to fix Broken Pipe. It changes connection close semantics and can cause the peer to lose pending data.

## 7. Handling Broken Pipe in C

On Unix-like systems, writing to a socket whose peer is gone can return `EPIPE` and simultaneously raise the `SIGPIPE` signal. By default, `SIGPIPE` terminates the process if the application does not handle or ignore it.

Applications can choose among these approaches:

- Use `send()` with the `MSG_NOSIGNAL` flag on platforms that support it.
- Configure `SO_NOSIGPIPE` on certain operating systems such as macOS/BSD.
- Ignore or handle `SIGPIPE` at the process level where appropriate.
- Always check the return value of `send()`/`write()` and handle `EPIPE`, `ECONNRESET`, and other errors.

C example on Linux:

~~~c
#include <sys/types.h>
#include <sys/socket.h>
#include <errno.h>
#include <stdio.h>
#include <string.h>

int send_all_no_sigpipe(int fd, const void *buffer, size_t length) {
    const char *p = (const char *)buffer;
    size_t sent = 0;

    while (sent < length) {
        ssize_t n = send(fd, p + sent, length - sent, MSG_NOSIGNAL);

        if (n > 0) {
            sent += (size_t)n;
            continue;
        }

        if (n < 0 && errno == EINTR) {
            continue;
        }

        if (n < 0 && (errno == EAGAIN || errno == EWOULDBLOCK)) {
            /* Non-blocking socket: wait for writable via poll/epoll/select,
               with a deadline, then resume from offset sent. */
            return -2;
        }

        if (n < 0 && errno == EPIPE) {
            return -1;
        }

        if (n < 0 && errno == ECONNRESET) {
            return -3;
        }

        return -4;
    }

    return 0;
}
~~~

This is an illustrative example for Linux. `MSG_NOSIGNAL` is not available on every operating system. With non-blocking sockets, the function must integrate with `poll`, `epoll`, or an event loop and resume from the sent offset; do not treat `EAGAIN` as the peer having closed.

### Do Not Retry Infinitely on EPIPE

Once `EPIPE` is received, the current connection is no longer viable for further sending. Do not loop `send()` repeatedly on the same socket. Stop the write path, record the error, close/reclaim the connection, and let the connection management layer decide whether to establish a new connection.

## 8. Handling EOF and BrokenPipe in Python

In Python, `socket.recv()` returns an empty byte string when the peer has orderly closed its send direction and all preceding data has been read. When writing to a closed socket or a peer no longer accepting data, `send()` or `sendall()` can raise `BrokenPipeError`, `ConnectionResetError`, or another `OSError`.

Example reading until EOF:

~~~python
def read_until_eof(sock):
    chunks = []

    while True:
        data = sock.recv(4096)

        if data == b"":
            # Peer has ended its send direction.
            break

        chunks.append(data)

    return b"".join(chunks)
~~~

If the protocol has framing, reading until EOF is not necessarily required. You can read complete frames by length prefix or delimiter and continue exchanging data over the same connection.

Example handling write errors:

~~~python
import socket

def send_response(sock, payload):
    try:
        sock.sendall(payload)
    except BrokenPipeError:
        # Peer is no longer accepting data on this connection.
        return False
    except ConnectionResetError:
        # Connection was reset.
        return False
    except OSError:
        # Record and classify remaining OS-specific errors.
        raise

    return True
~~~

When the function returns `False`, the caller must stop using that connection. Do not automatically resend a business request on a new connection without knowing how far the server processed the previous request. For operations with state side effects, use a request ID or idempotency key to avoid executing twice.

## 9. Half-Close Pattern in Python

A client can send a request, signal end of data with `shutdown(SHUT_WR)`, and then read the response until EOF:

~~~python
import socket

def request_then_read_response(host, port, request):
    chunks = []

    with socket.create_connection((host, port), timeout=5) as sock:
        sock.settimeout(10)
        sock.sendall(request)

        # Inform the server that the client will send no more request bytes.
        sock.shutdown(socket.SHUT_WR)

        while True:
            data = sock.recv(4096)
            if data == b"":
                break
            chunks.append(data)

    return b"".join(chunks)
~~~

The server can read until EOF to know the request is complete, then send the response. This example is only appropriate for protocols defining EOF as the end-of-request marker. If the server needs to keep the connection open for multiple requests, do not half-close after each request.

In production code, set an overall timeout for the entire request/response cycle, bound data sizes, and handle errors on both read and write directions.

## 10. Common Causes of Broken Pipe

| Cause | Symptom | Investigation direction |
|---|---|---|
| Peer closes socket before server writes response | Client logs early close; server receives EPIPE | Correlate FIN order and send timestamp |
| Peer sends FIN on send direction yet waits for response | Server reads EOF and writes response successfully | This may be a valid half-close |
| Peer closes entire connection | FIN or RST; write may fail | Check lifecycle and protocol close behavior |
| Peer resets connection | ECONNRESET or similar error | Look for RST in capture |
| Client times out and closes socket | Error appears after client wait time | Compare client/server timeouts |
| Server processes too slowly | Client gives up waiting and closes before response | Measure latency and queue depth |
| Server writes after already closing local socket | Error on closed descriptor/socket | Check ownership and concurrency |
| Proxy/load balancer hits idle timeout | Connection is closed between both sides | Check middlebox timeouts and logs |
| Unsynchronized application retry/close | Race between worker and connection cleanup | Check state machine and synchronization |

### Client Timeout Does Not Mean Server Has Not Processed the Request

An important scenario:

1. Client sends a request.
2. Server receives and executes the operation.
3. Server generates a response, but the network or processing was slow.
4. Client times out and closes the socket.
5. Server calls `send()` and receives Broken Pipe.

The business operation may already have completed even though the response never reached the client. If the client automatically retries on a new connection, the server could execute the operation a second time. Therefore, retries require a request ID/idempotency key, and the server should store result state according to an appropriate policy.

## 11. Closing Connections Properly per Protocol

A typical graceful close procedure includes:

1. Stop accepting new requests on the connection.
2. Complete or reject in-flight requests according to a deadline.
3. Send the final response for accepted requests.
4. Send an application-layer close message if defined by the protocol.
5. Call `shutdown(SHUT_WR)` if signaling end of outbound data is needed.
6. Continue reading final data/ACK if required by the protocol.
7. Close the socket after the procedure completes or times out.

Not every protocol needs every step. A protocol using EOF as a delimiter may close its send direction after a request; a protocol multiplexing multiple requests usually relies on message-level close or idle timeouts.

### Distinguishing Three Types of Termination

| Type | How it is performed | Impact |
|---|---|---|
| End of message | Length/delimiter framing | Ends only one message; connection remains open |
| Half-close | `shutdown(SHUT_WR)` | Closes send direction; can still read |
| Socket close | `close()` | Releases handle and initiates OS connection closure |
| Abortive close | e.g., zero linger on supporting platforms | Aborts connection; peer may receive RST |

If you only want to end a single message, do not use FIN as a substitute for framing. FIN terminates the entire send direction of the TCP stream, not just the current message.

## 12. Diagnosing with Wireshark and tcpdump

When encountering unexpected Broken Pipe or EOF, determine which packet arrived first and which direction closed.

### Wireshark Display Filters

View only FIN:

~~~text
tcp.flags.fin == 1
~~~

View only RST:

~~~text
tcp.flags.reset == 1
~~~

View one TCP stream:

~~~text
tcp.stream == 0
~~~

View packets in a stream with FIN or RST:

~~~text
tcp.stream == 0 && (tcp.flags.fin == 1 || tcp.flags.reset == 1)
~~~

View retransmissions in a stream:

~~~text
tcp.stream == 0 && tcp.analysis.retransmission
~~~

Stream index 0 is only an example. Pick a packet from the connection under investigation and use Follow TCP Stream to inspect the reassembled byte stream.

### Capturing with tcpdump

Capture a host and service port:

~~~bash
sudo tcpdump -ni eth0 -s 0 -nn -w close-debug.pcap 'host 192.0.2.10 and tcp port 8443'
~~~

Capture FIN/RST of a flow with a capture filter checking TCP flags:

~~~bash
sudo tcpdump -ni eth0 -nn 'tcp port 8443 and (tcp[tcpflags] & (tcp-fin|tcp-rst) != 0)'
~~~

This TCP offset expression works for standard TCP packets. With IPv6 extension headers or fragments, do not assume it covers every case.

### Capturing at Both Sides Is Necessary

A capture at the server shows what packets the server saw on its interface. A capture at the client helps determine whether the client sent FIN/RST and when.

If a proxy or load balancer is present, client-proxy and proxy-server are two independent TCP connections. A FIN/RST on one side does not necessarily appear as the same packet on the other side. Correlate logs and captures on each leg.

## 13. Reading FIN/RST Sequences Over Time

Example of an orderly close:

~~~text
Client -> Server: FIN
Server -> Client: ACK
Server -> Client: response data
Server -> Client: FIN
Client -> Server: ACK
~~~

Example of server reset before response completes:

~~~text
Client -> Server: request data
Server -> Client: RST
Client application: read/write error
~~~

Example of client closing early:

~~~text
Client -> Server: request
Client -> Server: FIN
Server application: recv() -> EOF
Server -> Client: response attempt
Server application: may receive EPIPE later
~~~

Real packet sequences may interleave piggybacked ACKs, retransmissions, delayed ACKs, or other packets. Inspect sequence numbers, acknowledgment numbers, direction, timestamps, and TCP states rather than looking at a single FIN line.

### FIN Does Not Necessarily Mean the Process Exited

FIN is a state of the TCP send direction. The peer application may still be running and continuing to process the remaining direction. If the peer called `shutdown(SHUT_WR)`, the socket can still receive data.

Conversely, a process may exit and the OS closes the socket on its behalf. In that case, FIN/RST behavior depends on pending data, socket options, and connection state.

## 14. Useful Logging When Handling Errors

Good logs correlate socket errors with specific connections and requests. Log:

- Internal connection ID and request/correlation ID.
- Local/remote IP and port per data-protection policy.
- Timestamps for connect, first byte, request complete, and response write.
- Bytes read/written.
- Parser state: header, payload, frame complete, or EOF.
- Failing API and operation (`recv`, `send`, `shutdown`, `close`).
- Error code/name (`EPIPE`, `ECONNRESET`, `timeout`, `EOF`).
- Configured timeout and actual elapsed duration.
- Connection lifecycle state when the error occurred.
- Relevant FIN/RST or retransmissions if a capture exists.

Do not log tokens, passwords, private keys, or full sensitive payloads. If correlation is needed, use a random ID containing no secret data.

## 15. Common Implementation Mistakes

- **Treating EOF as a network error:** EOF can be a valid end of the send direction.
- **Treating EOF as closing both directions:** TCP supports half-close; the peer may still be able to receive a response.
- **Treating `send()` success as the peer having processed it:** success only confirms the local socket API accepted the bytes.
- **Retrying immediately after Broken Pipe:** may execute a business operation twice if the previous request was already processed.
- **Calling `close()` from multiple threads without ownership management:** creates races between workers and cleanup.
- **Using `SO_LINGER(0)` to avoid errors:** can emit RST and discard pending data.
- **Ignoring `SIGPIPE` handling in C:** the process may terminate unexpectedly.
- **Treating `EAGAIN` as Broken Pipe:** `EAGAIN` on a non-blocking socket only signals I/O cannot proceed right now.
- **Reading until EOF even though the protocol uses framing:** can keep connections open too long or break multi-request reuse.
- **Omitting timeouts:** the server holds resources for a peer no longer waiting for a response.
- **Closing the socket before writing the final response:** produces write errors and prevents the client from receiving the result.
- **Treating TCP FIN as a per-message delimiter:** FIN closes the stream's send direction, not just one frame.

## 16. Troubleshooting Procedure

When Broken Pipe or EOF appears in logs, proceed in order:

1. **Identify the API and I/O direction:** did the error occur on `recv`, `send`, `shutdown`, or `close`?
2. **Record the status:** EOF, EPIPE, ECONNRESET, EAGAIN, or timeout?
3. **Correlate the request:** identify the request ID and business processing status.
4. **Check the lifecycle:** did the client time out, cancel, or close the socket early?
5. **Inspect captures:** look for FIN, RST, retransmissions, and relevant timestamps.
6. **Check half-close:** does the protocol allow the peer to end its send direction while still receiving a response?
7. **Check middleboxes:** did a proxy/load balancer/NAT hit an idle timeout or reset?
8. **Evaluate retries:** was the old request processed already; is idempotency in place?
9. **Fix the root cause:** adjust timeouts, framing, cleanup, backpressure, or close sequence.
10. **Test edge cases:** peer closing early, sending FIN, resetting, timing out, slow reading, and interrupting mid-frame.

## 17. Self-Check

**Question 1:** What does `recv()` returning an empty byte string in Python usually mean?

**Answer:** The peer orderly closed its send direction and all bytes prior to the FIN have been read. This is EOF in the read direction and does not necessarily close the local send direction.

**Question 2:** Does EOF mean the peer closed the connection in both directions?

**Answer:** No. TCP supports half-close. The peer may have stopped sending while still continuing to receive data.

**Question 3:** Why can `sendall()` succeed even if the peer has already closed its socket?

**Answer:** The local kernel may not yet know the peer closed or may still accept bytes into the send buffer. The error may surface on a later write after FIN/RST or a network error is processed.

**Question 4:** How do FIN and RST differ?

**Answer:** FIN ends one send direction in an orderly way; RST aborts/resets connection state and can cause undelivered data to be lost.

**Question 5:** When is `shutdown(SHUT_WR)` useful?

**Answer:** When the application has finished sending a request and wants to signal EOF on the send direction to the peer while continuing to read the response.

**Question 6:** Why should you not immediately retry an operation after Broken Pipe?

**Answer:** The server may have already processed the request before the client closed the connection; retrying without a request ID/idempotency can execute the operation twice.

## Key Takeaways

EOF is a read-direction state when the peer ends its send direction with FIN and all preceding data has been read; Broken Pipe is a write-direction error when the send direction is no longer usable, commonly involving EPIPE/SIGPIPE. TCP supports half-close, so receiving EOF does not always prevent the local side from sending a response. A successful `send()` does not prove the peer received or processed the data; connection-close errors can surface asynchronously on a subsequent write. Use `shutdown(SHUT_WR)` when closing one direction while still reading, understand the effects of `close()` and `SO_LINGER`, handle SIGPIPE/EPIPE per platform, and design idempotent retries. When investigating, correlate request logs with FIN/RST, timeouts, and captures on both sides before concluding.
