# Event Loop and Non-blocking I/O

In the `NETWORK_PROTOCOL_TCP_UDP` module, we learned that TCP carries a connection-oriented byte stream and UDP transfers independent datagrams. A network server often has to hold many sockets waiting for data, waiting for new connections, or waiting to write responses. If every I/O operation blocks its own thread, the thread count can grow rapidly with the number of clients. An **event loop** combines **non-blocking** sockets and an I/O readiness-monitoring mechanism so a single thread can coordinate many sockets.

This model is especially useful for services with many concurrent connections where most time is spent waiting on the network. An event loop does not make data arrive faster on its own; it reduces the number of threads waiting on I/O and lets the application switch to servicing another socket while the current socket is not ready. Using it properly requires understanding readiness, partial reads/writes, buffering, backpressure, TCP framing, and how UDP datagrams are handled.

## 1. Blocking vs. non-blocking I/O

With a blocking socket, a call such as `accept()`, `recv()`, or `send()` can hold the current thread until the operation can proceed, partially completes, or encounters an error. This is simple when each connection has its own thread, yet a thread held while waiting cannot perform other work.

With a non-blocking socket, the I/O call returns immediately if it cannot proceed right now without waiting. In Python, that situation is typically represented by `BlockingIOError`:

```python
sock.setblocking(False)

try:
    data = sock.recv(4096)
except BlockingIOError:
    # No data available to read right now; come back when the socket is ready.
    pass
```

Non-blocking does not mean every operation always succeeds immediately. A single `recv()` can return fewer bytes than requested; `send()` can write only partially; `accept()` may have no waiting connection yet. The application must save incomplete state and continue when the OS reports the socket ready.

| Property | Blocking I/O | Non-blocking I/O |
|---|---|---|
| When not ready | The thread typically waits inside the I/O call. | The call returns immediately, typically with `BlockingIOError`/`EWOULDBLOCK`. |
| Coordinating many sockets | Usually uses separate threads/processes or a multiplexing mechanism. | Can use one event loop monitoring many sockets. |
| State management | The execution thread preserves state via its call stack. | The application must store buffers, protocol state, and remaining operations. |
| Complexity | Easier to write for small examples. | Requires careful handling of partial read/write, readiness, and backpressure. |

## 2. What is an event loop?

An event loop is a loop that continuously waits for events, dispatches each event to its corresponding handler, and then goes back to waiting. For networking, events typically include:

- A listening socket is ready to accept a new connection.
- A TCP socket is ready to read data.
- A socket can write more data without blocking.
- A socket closed, errored, or has a special condition to handle.
- A timer or task deadline has expired.

A simple loop:

```text
              +-------------------------+
              |       Event loop        |
              +------------+------------+
                           |
                   wait for I/O events
                           |
              +------------v------------+
              | OS reports socket       |
              | or timer is ready       |
              +------------+------------+
                           |
              +------------v------------+
              | Select handler by       |
              | socket and event type   |
              +------------+------------+
                           |
              +------------v------------+
              | Read/write what fits    |
              | update buffer/state     |
              +------------+------------+
                           |
                           +------> wait for next event
```

An event loop usually runs on a single thread. When socket A has no data yet, the loop can process socket B, C, or a timer. When A becomes ready, the loop returns to A's handler. Thus, many I/O-bound connections can be served without needing one thread per connection.

Handlers must run briefly and must not make long blocking calls. If a handler performs a blocking large file read, waits on a synchronous database query, or executes heavy CPU calculations, the entire event loop can stall and all other sockets must wait.

## 3. Readiness: a ready socket does not mean finished

APIs like `select()`, `poll()`, `epoll`, `kqueue`, and Python `selectors` primarily provide a **readiness** model. The OS reports that an operation on a socket is likely able to proceed without blocking for long:

- **Readable:** data is available to read, the peer has closed its send side, or an error condition needs inspection.
- **Writable:** the socket can accept more data into the OS send buffer.
- **Acceptable:** the listening socket has a connection waiting to be accepted.

Readiness does not guarantee a single read will return a complete message. Nor does it guarantee a single write will send an entire buffer. The application still has to call `recv()`/`send()` and handle the actual return value.

For example, when a socket reports writable, `send(data)` might only write 1,200 bytes out of a 5,000-byte buffer. The remainder must be kept in an application queue and sent on the next writable event. Similarly, when a socket is readable, `recv(4096)` might return only 300 bytes.

### Readiness vs. completion

Readiness reports that an operation can be attempted without blocking; completion-based I/O reports that an I/O operation has already been completed by the OS. `select`/`poll`/`epoll`/`kqueue` typically belong to the readiness model. Windows I/O Completion Ports (IOCP) are a prominent example of the completion model. Some runtimes like `asyncio` hide platform differences behind a coroutine API, though the underlying implementation can differ.

Do not treat every asynchronous I/O mechanism as the same kind. When choosing a library or designing a system, you need to know whether the API reports readiness or completion to manage buffers and operation lifecycles properly.

## 4. Multiplexing with `selectors` in Python

The standard `selectors` module provides a unified API for monitoring multiple sockets. `DefaultSelector` selects an appropriate backend for the platform, such as epoll on Linux or kqueue on some BSD/macOS systems; the exact backend depends on the environment.

Main primitives:

- `selector.register(fileobj, events, data)`: register a socket and the events to monitor.
- `selector.modify(fileobj, events, data)`: change monitored events or state attached to the socket.
- `selector.unregister(fileobj)`: stop monitoring the socket.
- `selector.select(timeout)`: wait until events arrive or timeout expires.
- `selectors.EVENT_READ` and `selectors.EVENT_WRITE`: commonly used readiness types.

Register `EVENT_WRITE` only when the application actually has data left to send. A TCP socket is usually writable whenever its send buffer has space; if you monitor writable continuously, the event loop can receive events back-to-back and burn CPU even with no work to do.

## 5. Non-blocking TCP: accept, partial read, and partial write

The following example is a TCP echo server using `selectors`. Both the listening socket and connected sockets are set non-blocking. Each client has its own outbound buffer. When the buffer has data, the server registers writable; when the buffer exceeds the high watermark, the server pauses reading to avoid unbounded accumulation.

```python
import selectors
import socket

HOST = "0.0.0.0"
PORT = 8080
HIGH_WATER = 256 * 1024
LOW_WATER = 64 * 1024
READ_SIZE = 64 * 1024

selector = selectors.DefaultSelector()

def close_client(conn):
    try:
        selector.unregister(conn)
    except (KeyError, ValueError):
        pass
    conn.close()

def update_interest(conn, state):
    # Peer closed its send direction and server has sent all pending data.
    if state["peer_eof"] and not state["out"]:
        close_client(conn)
        return

    events = 0
    if state["read_enabled"] and not state["peer_eof"]:
        events |= selectors.EVENT_READ
    if state["out"]:
        events |= selectors.EVENT_WRITE

    if events:
        selector.modify(conn, events, state)
    else:
        close_client(conn)

def accept_ready(listener):
    # Multiple connections may be waiting; accept until the socket is no longer ready.
    while True:
        try:
            conn, peer = listener.accept()
        except BlockingIOError:
            break

        conn.setblocking(False)
        state = {
            "peer": peer,
            "out": bytearray(),
            "peer_eof": False,
            "read_enabled": True,
        }
        selector.register(conn, selectors.EVENT_READ, state)
        print("accepted:", peer)

def service_client(conn, mask, state):
    if mask & selectors.EVENT_READ:
        try:
            chunk = conn.recv(READ_SIZE)
        except BlockingIOError:
            chunk = None
        except OSError as exc:
            print("read error:", state["peer"], exc)
            close_client(conn)
            return

        if chunk == b"":
            # EOF on peer's send direction; there may still be data to send back.
            state["peer_eof"] = True
            state["read_enabled"] = False
        elif chunk:
            state["out"].extend(chunk)
            if len(state["out"]) >= HIGH_WATER:
                state["read_enabled"] = False

    if mask & selectors.EVENT_WRITE and state["out"]:
        try:
            sent = conn.send(state["out"])
        except BlockingIOError:
            sent = None
        except OSError as exc:
            print("write error:", state["peer"], exc)
            close_client(conn)
            return

        if sent == 0:
            close_client(conn)
            return
        if sent:
            del state["out"][:sent]

    # Re-enable reading when the queue drops low enough to apply backpressure.
    if (not state["peer_eof"] and not state["read_enabled"]
            and len(state["out"]) <= LOW_WATER):
        state["read_enabled"] = True

    update_interest(conn, state)

try:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as listener:
        listener.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        listener.bind((HOST, PORT))
        listener.listen()
        listener.setblocking(False)
        selector.register(listener, selectors.EVENT_READ, None)
        print(f"Listening on {HOST}:{PORT}")

        while True:
            for key, mask in selector.select(timeout=1):
                if key.data is None:
                    accept_ready(key.fileobj)
                else:
                    service_client(key.fileobj, mask, key.data)
except KeyboardInterrupt:
    print("Stopping server")
finally:
    for key in list(selector.get_map().values()):
        try:
            selector.unregister(key.fileobj)
        except (KeyError, ValueError):
            pass
        key.fileobj.close()
    selector.close()
```

This is an echo server demonstrating the I/O mechanism, not a complete application protocol. It echoes back received bytes without parsing messages. Real services need framing, message limits, authentication, deadlines, and error-handling policies.

### Why must code retain an outbound buffer?

Suppose a handler needs to send 5,000 bytes but `send()` only accepts 1,800 bytes. If the remaining bytes are discarded, the application loses data. The example above keeps unsent bytes in `state["out"]`; the next time the socket is writable, the handler continues sending from the front of the buffer.

Once the buffer is empty, `update_interest()` removes `EVENT_WRITE`. This prevents the event loop from continuously receiving writable events when there is no data. If the peer sent EOF, the server finishes draining the buffer before closing the connected socket.

### Why is backpressure needed?

If a client sends faster than the server can write responses or process data, buffers can grow unboundedly and exhaust memory. Backpressure is how you cap the amount of pending work:

- When the queue reaches `HIGH_WATER`, temporarily stop registering `EVENT_READ` for that socket.
- Continue writing data when the socket is writable.
- When the queue drops below `LOW_WATER`, re-enable reading.
- Cap message sizes and connection counts to control total memory.

Two separate thresholds create hysteresis, avoiding rapid toggling of read interest when the buffer fluctuates around a single value. Application backpressure also cooperates with TCP flow control: when the application stops reading, the OS receive buffer can fill and TCP adjusts the receive window to slow down the sender.

## 6. TCP streams still require framing

An event loop only indicates whether a socket can read or write; it does not restore application message boundaries. TCP remains a byte stream:

- One readable event may yield part of a message.
- One `recv()` call may return multiple messages.
- One write on the client may be split across multiple segments.
- One response write may be sent over multiple `send()` calls.

Therefore, each TCP connection usually needs its own parser and input buffer. For example, with a length-prefixed protocol, the client state may hold input bytes, the pending message length, the outbound buffer, and closing state. The parser delivers a message to the application only once enough bytes have arrived according to the length header.

Do not rely on a PSH flag, a single segment, or a single `recv()` call to delimit a complete message. Boundaries must come from the application protocol, such as fixed length, delimiters, or length prefixes.

## 7. Non-blocking UDP in an event loop

UDP does not have `accept()` or separate connected sockets per client like the TCP model. A single UDP socket can bind to a port, receive datagrams from multiple peers with `recvfrom()`, and reply with `sendto()`. The event loop registers the UDP socket with `EVENT_READ`; when a datagram arrives, the handler reads one datagram unit along with the source address.

Minimal example:

```python
import selectors
import socket

selector = selectors.DefaultSelector()
udp = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
udp.bind(("0.0.0.0", 9000))
udp.setblocking(False)
selector.register(udp, selectors.EVENT_READ)

try:
    while True:
        for key, mask in selector.select(timeout=1):
            if mask & selectors.EVENT_READ:
                # Each recvfrom reads one datagram.
                while True:
                    try:
                        data, peer = udp.recvfrom(4096)
                    except BlockingIOError:
                        break

                    print("datagram from", peer, data)
                    udp.sendto(b"ACK", peer)
finally:
    selector.unregister(udp)
    udp.close()
    selector.close()
```

With UDP, each `recvfrom()` receives one datagram; if the buffer is too small, the payload can be truncated and the remainder of the datagram is not returned on the next read. The application must choose an appropriate buffer size and check for truncation if the protocol requires it.

The example sends the reply immediately for illustration. In a heavily loaded server, `sendto()` on a non-blocking socket can also raise `BlockingIOError` when outbound resources are temporarily unavailable. In that case, the application must decide whether to queue the datagram for later retry, cap the queue, or drop the datagram by policy. Never let a UDP queue grow unboundedly.

UDP has no built-in ACK, retransmission, ordering, or congestion control. The event loop does not add those features. If the application needs reliability, it must design message IDs, ACK/NACK, timeouts, deduplication, and rate control at the application layer.

## 8. `asyncio`: an event loop at the application API level

Python `asyncio` provides an event loop and coroutines for writing asynchronous I/O. Instead of manually registering sockets with a selector, applications can use stream APIs such as `asyncio.start_server()`, `StreamReader`, and `StreamWriter`.

```python
import asyncio

async def handle_client(reader, writer):
    peer = writer.get_extra_info("peername")
    print("connected:", peer)

    try:
        while True:
            # Example newline framing; readline can wait for data asynchronously.
            line = await asyncio.wait_for(reader.readline(), timeout=30)
            if not line:  # EOF
                break

            writer.write(b"OK: " + line)
            await writer.drain()
    except asyncio.TimeoutError:
        print("timeout:", peer)
    except (ConnectionError, OSError) as exc:
        print("connection error:", peer, exc)
    finally:
        writer.close()
        await writer.wait_closed()
        print("closed:", peer)

async def main():
    server = await asyncio.start_server(
        handle_client,
        host="0.0.0.0",
        port=8080,
        limit=64 * 1024,
    )
    async with server:
        await server.serve_forever()

asyncio.run(main())
```

Inside a coroutine, `await` yields control back to the event loop when the operation has not yet completed. The loop can run other coroutines while waiting on the socket. `writer.drain()` creates a backpressure point for the write buffer: the coroutine can pause if the buffer exceeds the high watermark until enough data is flushed.

`reader.readline()` uses newline framing. If the protocol uses length prefixes or binary frames, write an appropriate parser and check the length limit before allocating buffers. The `limit` parameter of the stream reader also helps bound internal buffers, yet the application must still enforce limits per message and on total connection state.

### `await` does not make every function asynchronous

A blocking synchronous function called inside a coroutine still blocks the event loop. For example, calling `time.sleep(5)`, querying a synchronous database driver, or performing a large synchronous file read will prevent other coroutines from running during that period.

For blocking operations that must be retained, offload them to a thread executor or use an equivalent asynchronous library. For heavy CPU-bound tasks, a process pool or separate workers are usually required. Do not treat `await` as decoration for synchronous functions.

## 9. Concurrency is not parallelism

An event loop enables multiple tasks to progress by interleaving execution while tasks wait on I/O. This is concurrency. If the event loop runs on one thread, ordinary Python code in the loop still executes sequentially on that thread.

| Concept | Meaning | Example |
|---|---|---|
| Concurrency | Multiple tasks make progress over the same period; CPU switches between them when a task waits. | One event loop coordinates thousands of I/O-bound sockets. |
| Parallelism | Multiple tasks genuinely execute simultaneously on different CPU cores or workers. | Multiple processes process images across different CPU cores. |
| Asynchronous I/O | API allowing I/O waits without keeping the coordinating thread blocked. | `await reader.read()` or non-blocking socket + selector. |

An event loop suits I/O-bound workloads such as network proxies, chat servers, or API servers with significant wait time. For image encoding, data compression, or extended CPU computation, offload the work to workers so the loop does not become unresponsive.

## 10. Fairness and preventing one connection from monopolizing the event loop

A socket can remain readable continuously when the peer sends data non-stop. If a handler drains data from that socket endlessly before returning to the selector, other sockets can suffer starvation.

Ways to preserve fairness:

- Read/write at most a bounded amount of bytes per turn and then return to the event loop.
- Limit the number of messages or CPU time per handler turn.
- Use bounded queues and backpressure so you do not accept more data than can be processed.
- Move CPU-bound or blocking tasks off the loop.
- Set deadlines for connections and requests, not just timeouts per individual read.

The TCP selector example above performs one `recv()` and one `send()` per event, then yields control back to the loop. The listening socket loops `accept()` until `BlockingIOError` to drain all pending connections. With edge-triggered backends, you must read/accept until `EAGAIN`/`EWOULDBLOCK`; handling just once without draining may prevent receiving another edge for remaining data.

## 11. Timers, timeouts, and deadlines

An event loop typically manages timers alongside socket events. Timers can be used to:

- Close idle connections after an inactivity period.
- Cap the time allowed to complete a request.
- Send application-layer heartbeats.
- Cancel tasks that have exceeded their deadline.
- Perform retries according to application policy.

Distinguish an operation timeout from an overall deadline. If each read has a 30-second timeout, a client can send one byte every 29 seconds and keep the connection alive far longer than 30 seconds. If a request must finish within at most 60 seconds, the application needs to record the start time/deadline and check it at each step.

Timer callbacks must also run briefly. A slow-computing callback blocks handling of other sockets. In `asyncio`, you can use `asyncio.timeout()` or `asyncio.wait_for()` to bound an operation/coroutine; choose timeout scopes matching your protocol.

## 12. Backpressure across layers

Backpressure is a signal or mechanism that slows down the sender when the receiver cannot process as fast as data arrives. Backpressure can exist at multiple layers:

| Layer | Mechanism | Effect |
|---|---|---|
| TCP | Receive window / flow control | Caps the bytes a sender can transmit that the receiving app has not consumed. |
| TCP | Congestion control | Adjusts send rate according to network congestion signals. |
| Socket/API | Kernel send/receive buffers | Buffers data within OS limits. |
| Event loop | Temporarily disable `EVENT_READ`, bound queues and buffers | Stops reading more data when the app already has too much pending work. |
| Application | Bounded queues, quotas, overload responses | Regulates work and protects downstream services. |

These mechanisms complement one another. TCP flow control does not replace application queue limits; a peer can still send valid data fast enough for the application to accumulate too much work. Conversely, disabling reads in the application does not resolve network congestion caused by excessive sending.

With UDP, there is no built-in receive window or congestion control equivalent to TCP. The application needs to rate-limit reception/processing, bound queue sizes, and react to loss/RTT if the protocol runs over shared networks.

## 13. Choosing the right I/O model

| Model | Suitable when | Considerations |
|---|---|---|
| Blocking socket + thread per connection | Moderate connection counts, simple code, sequential handlers. | Threads and stack memory scale with connections; must set timeouts and thread limits. |
| Thread pool | Want to cap workers and reuse threads. | Needs bounded queues; long-waiting tasks can occupy all workers. |
| Non-blocking socket + selector | Want direct control over readiness, buffers, and multi-socket state. | More complex code; must handle partial I/O and registration lifecycle. |
| Asyncio or similar async runtime | App has many I/O-bound tasks and compatible async libraries. | One blocking call can stall the loop; must manage cancellation and backpressure. |
| Completion-based I/O | System needs to leverage OS completion I/O APIs. | Programming model and buffer lifecycle differ from readiness; needs matching library/runtime. |

There is no fixed connection threshold that mandates using an event loop. Measure concurrent sockets, I/O wait time, CPU, memory, p95/p99 latency, and operational complexity your team can maintain. For small apps, blocking sockets may be easier to maintain; for many sockets waiting on I/O, an event loop can reduce thread overhead.

## 14. Observing event loops and socket readiness

On Linux, you can inspect listening sockets, connections, and socket queues with `ss`:

```bash
# Listening TCP sockets
sudo ss -lntp

# Established TCP connections
sudo ss -ntp state established

# Overall socket statistics
ss -s
```

To inspect traffic for a connection, use Wireshark or tcpdump:

```bash
sudo tcpdump -ni any 'tcp port 8080'
```

Wireshark filters:

```text
tcp.port == 8080
tcp.flags.syn == 1
tcp.analysis.retransmission
```

A packet capture shows when packets appeared on the capture interface; it does not show when the event loop executed a callback. Combine log timestamps, queue lengths, handler durations, and socket states to determine whether the loop is blocked.

Application metrics to monitor:

- Open connections and pending connections.
- Bytes in read/write buffers and queue lengths.
- Selector wait time and processing duration per handler.
- Counts of `BlockingIOError`, socket errors, timeouts, and closed connections.
- p50/p95/p99 latency, throughput, and error rates.
- Event loop CPU usage and longest callback duration.

## 15. Diagnosing a slow event loop or hung connections

Suppose multiple clients can connect, yet responses are slow; inspect in order:

1. **Find blocking callbacks:** audit handlers for `time.sleep()`, synchronous file/database operations, or blocking libraries.
2. **Measure handler duration:** log callback start/end times and identify abnormally slow callbacks.
3. **Check queues:** verify whether write buffers, task queues, and pending connections are growing continuously.
4. **Check interest masks:** is a socket continuously registered for `EVENT_WRITE` despite having no pending data? Did the app forget to re-enable `EVENT_READ` after backpressure?
5. **Check partial I/O:** does the app keep unsent bytes and continue sending when writable? Is `BlockingIOError` treated as a transient state?
6. **Check framing:** is a handler waiting for a full message that the peer has not finished sending? Are size limits and deadlines enforced?
7. **Check fairness:** is one socket sending continuously and consuming most loop time? Is there a per-turn processing quota?
8. **Cross-check the network:** inspect retransmissions, RTT, packet loss, and TCP windows to distinguish a slow loop from a slow network path.

If all sockets respond slowly at the same time, a blocking callback or heavy CPU task may be holding the event loop. If only one connection is slow, inspect that connection's buffer state, peer, framing, and network path quality.

## 16. Common misconceptions

| Misconception | Correct understanding |
|---|---|
| Non-blocking means read/write calls always complete immediately. | Calls may raise `BlockingIOError`, read fewer bytes, or write partially; retry when the socket is ready. |
| Readable means a full message has been received. | Readable only indicates data can be read; TCP is still a byte stream requiring framing. |
| Writable means all data can be sent at once. | `send()` can write partially; keep the remainder in an output buffer. |
| An event loop runs multiple CPU tasks in parallel automatically. | A single-threaded loop mainly provides concurrency; CPU-bound work needs separate workers. |
| Registering EVENT_WRITE once for every socket is fine. | Sockets are usually writable whenever buffers have room; register only when outbound data is pending. |
| Async functions cannot block the event loop. | Calling a blocking synchronous function inside a coroutine still blocks the loop. |
| A TCP event loop does not need per-client buffers. | Each connection needs its own parser state and read/write buffers. |
| UDP in an event loop gains ACK and retransmission automatically. | UDP still has no built-in reliability; the event loop only coordinates I/O. |
| Increasing the number of event loops always makes a server faster. | Measure bottlenecks first; multiple loops can increase synchronization and data-transfer costs. |

## 17. Key takeaways

- Blocking sockets can hold threads waiting on I/O; non-blocking sockets return immediately when unable to proceed.
- An event loop waits for readiness or completion depending on the API, then dispatches work to handlers.
- Readiness does not mean reading/writing finished; partial reads/writes and `BlockingIOError` are normal situations.
- TCP requires per-connection buffers and framing; one `recv()` does not correspond to one message.
- Monitor `EVENT_WRITE` only when data remains to be sent; keep output buffers until fully written.
- Backpressure, high/low watermarks, and bounded queues help prevent memory exhaustion.
- A UDP event loop receives one datagram per `recvfrom()`; UDP does not add ACKs, ordering, or retransmission.
- Event loops suit many I/O-bound tasks; blocking and CPU-bound work must be moved to appropriate workers.
- Monitor fairness, timers, deadlines, queues, callback durations, and socket states to diagnose a slow loop.

Event loops and non-blocking I/O enable a single thread to coordinate many sockets by working only when operations can make progress. To keep the system stable, the application must manage partial I/O, buffering, framing, backpressure, and deadlines, while keeping handlers short so one connection does not slow down all others.
