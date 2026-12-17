# Blocking, Non-Blocking, and Error Codes to Handle

The Socket API can operate in **blocking** or **non-blocking** mode. In blocking mode, a call such as `accept()`, `recv()`, or `connect()` can wait until the operation makes progress, completes, or fails. In non-blocking mode, the call returns immediately if it cannot proceed right now; the application must monitor readiness and retry when the socket becomes readable, writable, or finishes connecting.

Choosing the right mode helps an application manage many concurrent connections without dedicating a thread solely to waiting on I/O. However, non-blocking mode requires handling partial reads/writes, in-progress connection states, and temporary errors like `EAGAIN`/`EWOULDBLOCK`. A correct program must distinguish temporary errors, connection errors, and EOF according to TCP or UDP semantics.

## 1. How Does a Blocking Socket Work?

Sockets are typically created in blocking mode by default. When an operation cannot complete immediately, the calling thread waits.

| Call | Typical blocking behavior |
|---|---|
| `accept()` | Waits until a new TCP connection arrives or an error occurs |
| `connect()` on TCP | Waits for connection establishment to succeed or fail |
| `recv()` on TCP | Waits until at least some data is available, the peer closes its sending side, or an error occurs |
| `send()` on TCP | May wait for send buffer space; can still send only part of the data |
| `recvfrom()` on UDP | Waits until a datagram arrives or an error occurs |
| `sendto()` on UDP | May wait for send resources to become ready; datagram is usually sent whole or returns an error |

Blocking does not mean every call waits until the entire request is fulfilled. For example, `recv(4096)` may return 300 bytes if only 300 bytes are currently ready. `send()` can also return fewer bytes than the input buffer size. The application must check return values.

```mermaid
flowchart TD
    A[Application calls socket API] --> B{Can operation proceed immediately?}
    B -->|Yes| C[Return result or byte count]
    B -->|No, blocking| D[Thread waits]
    D --> E[I/O condition changes]
    E --> C
    B -->|No, non-blocking| F[Return EAGAIN / EWOULDBLOCK or in-progress status]
    F --> G[Application waits for readiness]
    G --> A
```

## 2. How Does a Non-Blocking Socket Work?

In non-blocking mode, an operation that cannot proceed immediately returns instead of blocking the thread. With POSIX-style socket APIs, common cases are:

- `recv()` has no data ready: returns `-1` and sets `errno` to `EAGAIN` or `EWOULDBLOCK`.
- `accept()` has no pending connection: returns `-1` with `EAGAIN`/`EWOULDBLOCK`.
- `send()` cannot write more bytes yet: may return a partial byte count sent; if zero bytes can be written, returns `EAGAIN`/`EWOULDBLOCK`.
- TCP `connect()` is in progress: typically returns `EINPROGRESS` on POSIX; on Windows `WSAEWOULDBLOCK` is common.

`EAGAIN` and `EWOULDBLOCK` usually have the same numeric value on Linux, but do not assume that on every platform. Portable code should check both names when using POSIX APIs.

Non-blocking mode does not provide a waiting mechanism on its own. Applications typically combine sockets with `select()`, `poll()`, `epoll`, `kqueue`, or abstractions like Python's `selectors` to receive notifications when a socket is readable/writable.

## 3. Readiness Is Not a Promise That the Operation Will Succeed

A readiness notification indicates that an operation is likely to make progress without waiting long at the time the system checks. It does not guarantee that the entire buffer will be read/written, nor does it eliminate race conditions between receiving the notification and calling the API.

Examples:

- A socket reports readable, but another thread reads all the data before the current thread calls `recv()`.
- A socket reports writable, but the buffer only has room for part of the data.
- A TCP socket reports writable after a non-blocking `connect()`, yet the connection may have failed; `SO_ERROR` must be read.
- A UDP socket reports readable, but the datagram may be larger than the receive buffer and get truncated.

Therefore, the application must still check the return values of `recv()`, `send()`, `accept()`, and `getsockopt(SO_ERROR)`. If `EAGAIN` is returned after readiness, return to the event loop and wait for the next notification.

## 4. Partial Read and EOF on TCP

TCP is a byte stream. A single `recv(n)` returns at most `n` currently available bytes; there is no guarantee of returning all `n` bytes. The application must loop when a known length is needed or use a framing parser to recognize complete messages.

```python
def recv_exact(sock, size):
    chunks = []
    remaining = size

    while remaining > 0:
        chunk = sock.recv(remaining)
        if chunk == b"":
            raise EOFError("Peer closed before all expected bytes arrived")
        chunks.append(chunk)
        remaining -= len(chunk)

    return b"".join(chunks)
```

This example is for a blocking socket. With a non-blocking socket, `recv()` may raise `EAGAIN` before all bytes arrive; the application must store the received portion, wait for the socket to become readable, and continue.

With TCP, `recv()` returning `b""` (or `0` in the C API) means the peer closed its sending direction in an orderly way and the byte stream has reached EOF. This is not a temporary error. The application may still send data in the reverse direction if the connection is half-closed.

## 5. UDP Datagrams and Empty Receive Results

UDP preserves datagram boundaries. A single `recvfrom()` retrieves at most one datagram. If the datagram is larger than the buffer, the payload may be truncated; the remaining portion cannot be read in a subsequent call. With APIs supporting `recvmsg()`, the `MSG_TRUNC` flag can report datagram truncation.

A UDP datagram with a 0-byte payload is valid. Thus, `recvfrom()` returning `b""` on UDP does not mean the peer closed a connection or reached EOF like TCP. The application must handle it as an empty datagram if the protocol permits.

```python
data, peer = udp_socket.recvfrom(2048)
if data == b"":
    # This can be a valid empty UDP datagram.
    handle_empty_datagram(peer)
else:
    process_datagram(data, peer)
```

## 6. Partial Write and Backpressure

With TCP, `send()` may write fewer bytes than requested. Sending the remaining bytes remains the application's responsibility. In blocking mode, the call may wait for send buffer space; in non-blocking mode, the application typically tracks an offset and resumes sending when the socket becomes writable.

```text
offset = 0
while offset < payload_length:
    n = send(socket, payload[offset:])
    if n > 0:
        offset += n
    else if would_block:
        wait_until_writable(socket)
    else:
        handle_error()
```

With UDP, each send is one datagram. Datagram APIs generally send the entire datagram or return an error; applications should not treat a partial result as the rest of the same datagram to be sent next time. If the datagram is too large, `EMSGSIZE` may occur. If large messages must be split, design application-layer fragmentation with message IDs, fragment indices, and a reassembly policy.

## 7. Non-Blocking TCP connect and SO_ERROR

A non-blocking `connect()` can return before the TCP handshake finishes. On POSIX, the result is typically `EINPROGRESS`; on Windows, it is typically `WSAEWOULDBLOCK`. That means the connection is in progress, not that it has succeeded.

The application must wait for the socket to become writable or signal connection completion. Afterward, it must read `SO_ERROR`:

1. Create the socket and enable non-blocking mode.
2. Call `connect()`.
3. If it returns success immediately, the connection is established.
4. If it returns `EINPROGRESS` (or equivalent), register interest in writable.
5. When the event fires, call `getsockopt(SOL_SOCKET, SO_ERROR)`.
6. `SO_ERROR == 0` means the connection succeeded; a non-zero value is the connection error.

A writable socket only indicates that the connection attempt now has a result to inspect. Writability alone must not be treated as proof that the connection succeeded.

## 8. Common Socket Error Codes

The error names below are common POSIX names. Windows uses the `WSA...` error family; Python generally maps system errors to `OSError` or subclasses such as `BlockingIOError`, `TimeoutError`, and `ConnectionResetError`.

| Error code | Common meaning | How to handle |
|---|---|---|
| `EAGAIN` / `EWOULDBLOCK` | Non-blocking socket cannot currently read/write/accept | Preserve needed state and wait for readiness; do not treat as a connection failure |
| `EINTR` | System call interrupted by a signal before completion | Can retry if operation had no side effects; respect signal/cancellation |
| `EINPROGRESS` | Non-blocking TCP connect is in progress | Wait for writable, then check `SO_ERROR` |
| `EALREADY` | A previous non-blocking connect is still in progress | Continue tracking current socket; do not arbitrarily start a new connect |
| `ECONNREFUSED` | Connection refused, usually no listener or device actively rejected | Check address/port, service, and firewall policy |
| `ETIMEDOUT` | Connection or operation timed out | Check routing, firewall, peer, and timeout policy; bounded retry if appropriate |
| `ECONNRESET` | Peer or intermediate device reset the connection | Mark connection broken; handle in-flight requests per application semantics |
| `EPIPE` | Writing to a stream closed on the remote end | Stop writing on that socket; handle error and reconnect if appropriate |
| `ENOTCONN` | Operation requires a connected socket, but socket is not connected | Check connect state and socket lifecycle |
| `EADDRINUSE` | Local address/port already in use or cannot bind under policy | Check listeners, port allocation, and socket options |
| `EADDRNOTAVAIL` | Requested local address is unavailable | Check interfaces, bind address, and network configuration |
| `EMSGSIZE` | Datagram/message too large for path or socket limit | Reduce payload, check MTU/PMTU, or split at application layer |
| `ENETUNREACH` / `EHOSTUNREACH` | No route to network/host or destination unreachable | Check routes, gateway, firewall, and peer status |
| `ENOBUFS` | Insufficient local network buffer resources | Reduce rate/bursts, check load and system limits |

Exact meanings can depend on the operating system and call context. Read the error code immediately after the API fails; do not use a stale error from an earlier call to explain the current operation.

## 9. Distinguishing Temporary Errors from Connection-Ending Errors

Not every error requires closing the socket. An event loop typically classifies errors into groups:

| Category | Examples | Typical action |
|---|---|---|
| Not ready yet | `EAGAIN`, `EWOULDBLOCK` | Wait for readiness and retry |
| Interrupted by signal | `EINTR` | Retry or handle cancellation per design |
| Connection in progress | `EINPROGRESS`, `EALREADY` | Track completion and check `SO_ERROR` |
| Connection broken/refused | `ECONNRESET`, `ECONNREFUSED`, `EPIPE`, `ENOTCONN` | Stop I/O on that socket; close and establish a new connection if appropriate |
| Parameter/resource error | `EMSGSIZE`, `EADDRINUSE`, `ENOBUFS` | Fix size/configuration or reduce load; do not retry blindly |
| Network path/timeout error | `ETIMEDOUT`, `ENETUNREACH`, `EHOSTUNREACH` | Diagnose network; retry with budget and backoff if operation is safe |

With UDP, certain network ICMP errors can be converted into asynchronous errors on the socket, especially with a `connect()`ed UDP socket. UDP `connect()` only sets/filters a default peer per OS API; it performs no handshake and does not prove a peer is listening. Do not interpret `ECONNREFUSED` on UDP as a failed TCP handshake.

## 10. EINTR, EAGAIN, and the I/O Loop

In C/POSIX code, `EINTR` indicates a system call was interrupted by a signal. If the API has not yet performed the operation, the application can usually call it again. However, avoid infinite loops if signals are used to request shutdown or cancellation. Some runtimes, including modern Python, automatically retry certain interrupted system calls according to runtime rules; do not mechanically copy C retry loops into every language.

`EAGAIN`/`EWOULDBLOCK` means the operation cannot proceed right now on a non-blocking socket. The standard approach is to retain data/offsets, return to the event loop, and wait for readiness. Do not busy-loop calling `recv()` or `send()` repeatedly, as this wastes CPU.

## 11. Python Example with selectors

The `selectors` module provides an abstraction over OS readiness mechanisms. The following example shows a non-blocking TCP server accepting connections, reading data, and logging it. Real applications need framing, buffer limits, timeouts, and complete connection teardown handling.

```python
import selectors
import socket

selector = selectors.DefaultSelector()

listener = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
listener.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
listener.bind(("127.0.0.1", 9000))
listener.listen()
listener.setblocking(False)
selector.register(listener, selectors.EVENT_READ, data=None)

try:
    while True:
        for key, mask in selector.select(timeout=1):
            if key.data is None:
                try:
                    conn, address = listener.accept()
                except BlockingIOError:
                    continue
                conn.setblocking(False)
                selector.register(conn, selectors.EVENT_READ, data=address)
                continue

            conn = key.fileobj
            try:
                data = conn.recv(4096)
            except BlockingIOError:
                # Readiness can change; wait for the next event.
                continue

            if data == b"":
                selector.unregister(conn)
                conn.close()
                continue

            print("Received from", key.data, len(data), "bytes")
finally:
    selector.close()
    listener.close()
```

This example focuses on accept/read readiness and EOF. A complete event loop must manage its own output buffers, update the selector to include `EVENT_WRITE` when unsent bytes remain, and remove `EVENT_WRITE` when the buffer is empty. Always keeping writable registered can cause unnecessary loop wakeups since sockets are frequently ready for writing.

## 12. Pattern for Managing Partial Writes in an Event Loop

With non-blocking TCP, keep unsent data in an output buffer:

```text
on_writable(socket):
    while output_buffer is not empty:
        try:
            n = send(socket, output_buffer)
        except EAGAIN or EWOULDBLOCK:
            wait for next writable event
            return
        except EINTR:
            retry according to signal policy
            continue
        except other_error:
            close or fail this connection
            return

        remove first n bytes from output_buffer

    unregister writable interest
```

If `send()` returns `n > 0`, remove only the exact `n` bytes accepted by the socket. If it returns `EAGAIN`, keep the remainder and wait for the next event. This is especially important when a connection has multiple responses queued to send.

## 13. Socket Timeouts vs. Application Deadlines

A socket timeout is a per-operation I/O time limit enforced by the API or runtime. An application deadline is an overall time budget for an entire task, which may span multiple reads/writes, retries, and business processing.

For example, a 5-second timeout on each `recv()` does not necessarily bound an entire message to 5 seconds: if the peer drips one byte before each timeout expires, a read loop can stretch much longer. To bound a complete message to 5 seconds, use an absolute deadline based on a monotonic clock and compute the remaining time before each wait.

A timeout expiring does not prove the peer is dead. It only indicates the operation or deadline did not finish on time. The application must decide whether retrying is safe, whether the request might already have been processed, and whether the socket is still usable.

## 14. Tools to Observe States and Errors

On Linux:

```bash
# View sockets, states, and owning processes
ss -tanp

# Include TCP timers
ss -tino

# Capture TCP packets on test port
sudo tcpdump -nn -i any 'tcp port 9000'

# Capture UDP packets on test port
sudo tcpdump -nn -i any 'udp port 9001'
```

In Wireshark, you can filter with:

```text
tcp.port == 9000
udp.port == 9001
tcp.flags.reset == 1
tcp.analysis.retransmission
```

A packet capture shows network events such as SYN, FIN, RST, retransmissions, and datagrams. It does not directly show whether a socket call returned `EAGAIN` or `EINTR`; application logs or syscall tracing are needed to correlate error codes with packet timestamps.

## 15. Socket Error-Handling Checklist

1. Determine whether the socket is in blocking or non-blocking mode.
2. Log the failed API, error code, and timestamp; read the error immediately after the failing call.
3. Classify the error: not ready yet, interrupted by signal, connect in progress, broken connection, or parameter/resource error.
4. For non-blocking connect, wait for readiness and check `SO_ERROR`.
5. For TCP, handle partial read/write, EOF, RST, and unsent data.
6. For UDP, preserve datagram boundaries, check truncation, and handle valid empty datagrams.
7. Avoid busy-looping on `EAGAIN`; use readiness notifications.
8. Enforce timeouts, deadlines, and retry budgets; never retry infinitely or blindly retry non-idempotent operations.
9. Correlate application logs with `ss`, packet captures, and network state.

## 16. Key Points to Remember

- Blocking calls may wait; non-blocking calls return immediately when an operation cannot proceed.
- Readiness only indicates an operation can likely progress; partial I/O and `EAGAIN` must still be handled.
- TCP `recv()` returning 0 is EOF; an empty UDP datagram is not EOF.
- TCP `send()` can write partially; UDP datagrams are typically sent whole or fail with an error.
- Non-blocking TCP `connect()` usually returns `EINPROGRESS` on POSIX; wait for writable and check `SO_ERROR`.
- `EAGAIN`/`EWOULDBLOCK` is a temporary state; `EINTR` is a syscall interrupted by a signal.
- `ECONNRESET`, `EPIPE`, `ECONNREFUSED`, and `ETIMEDOUT` must be handled according to connection lifecycle and application semantics.
- `EMSGSIZE`, `EADDRINUSE`, and `ENOBUFS` generally require fixing sizes/configuration or reducing load rather than blind retries.
- UDP `connect()` performs no handshake and does not prove the peer is active.
- Combine socket errors, readiness, application logs, and packet captures to find root causes instead of inferring from a single symptom.
