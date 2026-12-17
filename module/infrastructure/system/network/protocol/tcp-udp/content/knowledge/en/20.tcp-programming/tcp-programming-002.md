# The Accept Loop and Per-Connection Handling

In the `NETWORK_PROTOCOL_TCP_UDP` module, we learn that TCP transmits a connection-oriented byte stream while UDP transfers independent datagrams. With TCP, a server typically creates a socket, binds it to an address/port with `bind()`, calls `listen()`, and then loops on `accept()` to receive new connections. Each time `accept()` succeeds, the operating system returns a separate connected socket for the application to exchange data with that client.

A server can handle each connection sequentially or serve multiple connections concurrently using threads, processes, or an event loop. How the loop is structured directly affects responsiveness, resource usage, and error handling. This lesson walks through the basic accept loop, managing the connected socket lifecycle, reading the byte stream properly, and options for serving multiple clients.

## 1. Listening Socket and Connected Socket

A TCP server typically maintains one **listening socket** to wait for clients. This socket is created with `socket()`, bound to an address/port with `bind()`, and placed in the connection-waiting state with `listen()`.

When a client connects, `accept()` pops a pending connection and returns:

- **Connected socket:** a new socket used to send and receive data with the newly accepted client.
- **Peer address:** the client's IP address and source port.

The listening socket remains open and continues waiting for subsequent clients. It does not turn into a connected socket, nor is it used for normal data exchange with already accepted clients.

```text
                         TCP server
                 +------------------------+
Client A ------->| listening socket       |
Client B ------->| bind :8080, listen()    |
Client C ------->|          |             |
                 +----------|-------------+
                            | accept()
              +-------------+-------------+
              |             |             |
          socket A      socket B      socket C
          data A        data B        data C
```

A TCP connection is identified by the IP addresses and ports at both ends together with the TCP protocol. Therefore, a server can listen on a single port like TCP `8080` and simultaneously maintain multiple connected sockets to different clients.

## 2. Basic Accept Loop

A typical accept loop consists of these steps:

1. Create a TCP socket.
2. Bind to a local IP address and port.
3. Call `listen()` to accept incoming connections.
4. Loop calling `accept()`.
5. For each connected socket, read requests, process them, and send responses.
6. Close the connected socket when finished with that client; keep the listening socket to accept the next client.

Minimal Python example:

```python
import socket

HOST = "0.0.0.0"
PORT = 8080

def handle_client(conn, peer):
    print("Client connected:", peer)
    try:
        data = conn.recv(4096)
        if data:
            print("Received:", data)
            conn.sendall(b"OK: " + data)
    finally:
        conn.close()
        print("Client closed:", peer)

with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as listener:
    listener.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    listener.bind((HOST, PORT))
    listener.listen(64)
    print(f"Listening on {HOST}:{PORT}")

    while True:
        conn, peer = listener.accept()
        handle_client(conn, peer)
```

`accept()` is usually a blocking call: if no connection is ready, the execution thread waits. When a connection arrives, it returns the new socket and peer address. The program then calls `handle_client()` to serve that client.

This is a **sequential** server. While `handle_client()` is reading or processing one client, the loop does not call `accept()` again. Other clients may complete the TCP handshake and wait in the OS queue, but the application has not pulled those connections out to handle them yet. If the current client holds the connection for a long time or sends no data, other clients may have to wait.

The example above also reads only once using `recv(4096)`. With TCP, a single `recv()` call can return fewer bytes than requested; a real application needs framing and a read loop suited to its protocol.

## 3. Handling Data on a TCP Connection

TCP provides a byte stream and does not preserve boundaries between client `send()` calls. A single write may be split into multiple segments; multiple writes may be coalesced; a single `recv()` may return part of a message or data from multiple messages.

Therefore, the client handler must know how the application protocol defines message boundaries. The following example uses a line-based text protocol: each message ends with a newline byte (`\n`). The function retains incomplete data in a buffer and processes all complete lines received.

```python
import socket

MAX_LINE_SIZE = 8192

def handle_client(conn, peer):
    buffer = bytearray()
    conn.settimeout(30)
    print("Client connected:", peer)

    try:
        while True:
            chunk = conn.recv(4096)

            # Empty bytes from recv() on TCP means the peer closed its send side.
            if not chunk:
                if buffer:
                    print("Incomplete final line from", peer)
                break

            buffer.extend(chunk)

            while True:
                newline = buffer.find(b"\n")
                if newline < 0:
                    break

                line = bytes(buffer[:newline])
                del buffer[:newline + 1]

                response = b"OK: " + line + b"\n"
                conn.sendall(response)

            if len(buffer) > MAX_LINE_SIZE:
                raise ValueError("Line exceeds protocol limit")

    except socket.timeout:
        print("Client timed out:", peer)
    except (ConnectionResetError, BrokenPipeError, OSError) as exc:
        print("Connection error from", peer, exc)
    except ValueError as exc:
        print("Protocol error from", peer, exc)
    finally:
        conn.close()
        print("Client closed:", peer)
```

`sendall()` attempts to send the entire provided buffer or raises an error. It does not guarantee the entire response travels in a single TCP segment. Similarly, the receiving side must still accumulate bytes and parse framing.

`settimeout(30)` limits the wait time for each individual blocking socket operation in this example. This is not an overall deadline for the entire session; if a total processing time limit is needed, the application must track the deadline itself. Timeouts prevent a silent client from holding resources indefinitely.

## 4. Why Do Sequential Servers Have Limitations?

In a sequential server, the loop does not call `accept()` again until the current client is finished. This is easy to write and debug, but one slow connection can block all other clients.

Suppose client A connects and sends one byte per minute. If the handler waits to read a complete message without a timeout or deadline, clients B and C may have connected but must wait a long time before the server handles them.

Common limitations:

- **One client monopolizes the processing thread:** reading data, running business logic, or writing responses can block accepting other clients.
- **Low throughput:** connections are served serially, even when some connections are merely waiting on I/O.
- **Vulnerable to resource holding:** clients that do not send enough data or fail to close connections can hold sockets and memory.
- **Limited scalability:** wait times increase as the number of concurrent clients grows.

Sequential servers remain suitable for internal tools, test services, protocols with only one client at a time, or simple tasks with short processing times. For multi-client services, choose a concurrency model and set explicit resource limits.

## 5. Serving Multiple Connections with Threads

A straightforward approach is to spawn one thread per connected socket. The main loop continues accepting new clients; separate threads handle data for each client.

```python
import socket
from threading import Thread

HOST = "0.0.0.0"
PORT = 8080

def handle_client(conn, peer):
    with conn:
        conn.settimeout(30)
        print("Client connected:", peer)
        try:
            while True:
                data = conn.recv(4096)
                if not data:
                    break
                conn.sendall(b"OK: " + data)
        except (socket.timeout, ConnectionResetError, OSError) as exc:
            print("Client error:", peer, exc)
        print("Client finished:", peer)

with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as listener:
    listener.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    listener.bind((HOST, PORT))
    listener.listen(64)

    while True:
        conn, peer = listener.accept()
        worker = Thread(target=handle_client, args=(conn, peer), daemon=True)
        worker.start()
```

The advantage of this model is that a client waiting for data does not prevent the main thread from accepting new clients. The handler structure is also similar to a sequential server, making it easy to convert.

However, spawning unbounded threads can exhaust memory, file descriptors, or scheduling resources when there are too many connections. `daemon=True` prevents threads from keeping the process alive on exit; this is convenient for examples, but does not replace an orderly shutdown procedure. A real server needs connection/thread limits, timeouts, buffer limits, and a policy to reject or delay new clients under overload.

## 6. Using a Thread Pool and Limiting Active Connections

A thread pool reuses a group of workers instead of creating a new thread per connection. You can combine it with a semaphore to cap the number of connected sockets that have been accepted but not yet finished. When all slots are full, the accept thread waits before accepting more connections; new connections wait in the OS queue up to the backlog limit.

Illustrative example capping at 32 active connections:

```python
import socket
from concurrent.futures import ThreadPoolExecutor
from threading import BoundedSemaphore

HOST = "0.0.0.0"
PORT = 8080
MAX_CLIENTS = 32

def handle_client(conn, peer, slots):
    try:
        with conn:
            conn.settimeout(30)
            print("Client:", peer)
            while True:
                data = conn.recv(4096)
                if not data:
                    break
                conn.sendall(b"OK: " + data)
    except (socket.timeout, ConnectionResetError, OSError) as exc:
        print("Client error:", peer, exc)
    finally:
        slots.release()

slots = BoundedSemaphore(MAX_CLIENTS)

with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as listener:
    listener.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    listener.bind((HOST, PORT))
    listener.listen(64)

    with ThreadPoolExecutor(max_workers=MAX_CLIENTS) as pool:
        while True:
            slots.acquire()
            try:
                conn, peer = listener.accept()
            except BaseException:
                slots.release()
                raise

            try:
                pool.submit(handle_client, conn, peer, slots)
            except BaseException:
                conn.close()
                slots.release()
                raise
```

The semaphore is acquired before `accept()`, so the server does not accept more connections when 32 clients are already running or queued for handling. If `accept()` or `submit()` fails, the code releases the slot; when the handler finishes, the `finally` block releases the slot. This is an illustrative example of connection count control; a production server also needs mechanisms to stop accepting, close the listener, wait for workers within a deadline, and handle system errors according to its own policy.

One distinction to note: `MAX_CLIENTS` in the example limits the number of connected sockets handed to the pool; `listen(64)` sets a backlog hint for the queue of connections waiting to be accepted. The two values serve different purposes.

## 7. Event Loops and Asynchronous I/O

For many connections that mostly wait on I/O, creating a thread per client can be resource-intensive. An event loop uses non-blocking sockets and the OS I/O multiplexing mechanism to monitor many sockets in one or a few threads.

An event loop typically:

1. Monitors the listening socket to know when a new connection arrives.
2. When the socket is ready, calls `accept()` to obtain a connected socket.
3. Registers the new socket with the read/write event monitor.
4. When data arrives, reads available bytes and updates that connection's buffer/parser.
5. When writable, sends remaining data; if send writes only part of it, keeps the remainder for next time.
6. When the peer closes or an error occurs, unregisters and frees the socket along with its associated state.

In Python, you can use `selectors` or `asyncio`. With `asyncio`, `asyncio.start_server()` manages the listening socket and invokes a handler coroutine per connection:

```python
import asyncio

async def handle_client(reader, writer):
    peer = writer.get_extra_info("peername")
    print("Client connected:", peer)

    try:
        while True:
            # Example protocol: each message ends with a newline.
            line = await asyncio.wait_for(reader.readline(), timeout=30)
            if not line:
                break
            writer.write(b"OK: " + line)
            await writer.drain()
    except asyncio.TimeoutError:
        print("Client timed out:", peer)
    finally:
        writer.close()
        await writer.wait_closed()
        print("Client closed:", peer)

async def main():
    server = await asyncio.start_server(handle_client, "0.0.0.0", 8080)
    async with server:
        await server.serve_forever()

asyncio.run(main())
```

`reader.readline()` performs line-based framing; `wait_for()` sets a timeout on the read operation; `writer.drain()` provides a suspension point when the write buffer needs to flush according to asyncio's flow control mechanism. When using `asyncio`, avoid calling long-blocking functions inside a coroutine because it blocks the event loop and stalls every connection managed by that loop.

An event loop does not automatically make CPU-bound code run in parallel. Heavy computation tasks must be offloaded to a process pool, an appropriate thread, or a separate processing system so they do not block the loop.

## 8. Backlog, the Accept Queue, and Resource Limits

The backlog parameter passed to `listen()` hints at the queue size of connections waiting for the application to accept. The OS may apply its own limits or interpret the backlog according to its implementation. Backlog is not the maximum number of clients allowed to exist in the application.

Distinguish three concepts:

| Component | Role |
|---|---|
| SYN queue | Tracks connection requests currently in the TCP handshake, per the OS implementation. |
| Accept queue / backlog | Holds connections that have completed the handshake and are waiting for the application to call `accept()`. |
| Active connected sockets | The number of clients the application has accepted and is holding sockets to serve. |

If a server processes sequentially and one client holds a connection for a long time, the accept queue can fill up. New connections may be delayed, rejected, or fail depending on the OS and configuration. Increasing the backlog can absorb a brief connection burst, but it cannot fix a slow handler or a sustained shortage of workers.

Other resource limits to monitor:

- Number of file descriptors / socket handles the process is allowed to open.
- Memory for socket buffers, parser buffers, and application data.
- Number of threads/processes and context-switching overhead.
- Number of concurrent connections and how long each connection holds resources.
- CPU, database connection pools, and downstream services that handlers must call.

Set message size limits, read/write timeouts, overall deadlines, and concurrent connection caps. Under overload, the server must reject or delay in a controlled manner rather than continuing to accept work beyond capacity.

## 9. Error Handling in the Accept Loop

An `accept()` call can fail for many reasons: the listener was closed, a transient system error occurred, file descriptors were exhausted, or a pending connection was aborted before being accepted. Not every error should trigger an immediate infinite retry loop.

A basic error-handling structure:

```python
while running:
    try:
        conn, peer = listener.accept()
    except InterruptedError:
        continue
    except OSError as exc:
        if not running:
            break
        print("accept failed:", exc)
        # Depending on error type: log, backoff, free resources,
        # or terminate server if the error is unrecoverable.
        break

    try:
        handle_client(conn, peer)
    except Exception as exc:
        print("handler failed:", peer, exc)
        conn.close()
```

This is an illustrative skeleton; real code should avoid closing a socket twice along inconsistent paths. Using a context manager (`with conn:`) inside the handler usually ensures the socket is released even if processing raises an exception.

Common handler errors:

- `socket.timeout`: client did not send or receive data within the allotted time.
- `ConnectionResetError`: peer or network device reset the connection.
- `BrokenPipeError`: writing data when the peer has already closed or reset its receive side.
- `OSError`: other socket/system errors.
- Parser error: malformed message, exceeds limits, or unsupported.

Do not let one failing client bring down the entire server. Catch and handle errors at the per-connection boundary, log sufficient peer and state information, and then release the connected socket.

## 10. Closing Connections and Orderly Server Shutdown

When a client sends FIN, `recv()` on TCP eventually returns `b""` once all data has been read. This is EOF on the peer's send side; the server can still send a response if the protocol allows it. When the handler finishes, close the connected socket to free resources and complete TCP closure.

When stopping a server, the procedure typically includes:

1. Stop accepting new work and stop accepting new connections.
2. Close the listening socket to release the port and cause the accept loop to exit.
3. Allow running handlers to complete within a bounded deadline.
4. Close or abort remaining connections according to shutdown policy.
5. Wait for threads/processes/event loop to terminate and release shared resources.

If the server needs to guarantee that the peer has processed the final message, it must have an application-layer ACK before closing. TCP ACK only confirms bytes at the transport layer; it does not prove business logic on the peer side has completed.

## 11. Observing the Accept Loop with Network Tools

On Linux, view listening TCP sockets and established connections:

```bash
# Listening sockets
sudo ss -lntp

# Established TCP connections
sudo ss -ntp state established

# Watch sockets and states over time
watch -n 1 'ss -lntp; ss -ntp state established'
```

On Windows PowerShell:

```powershell
# Listening TCP sockets
Get-NetTCPConnection -State Listen

# Established TCP connections
Get-NetTCPConnection -State Established

# View PID owning connections
Get-NetTCPConnection -State Established |
  Select-Object LocalAddress, LocalPort, RemoteAddress, RemotePort, OwningProcess
```

In Wireshark, useful filters:

```text
tcp.flags.syn == 1
tcp.flags.fin == 1
tcp.flags.reset == 1
tcp.stream == 0
```

Select a connection and use **Follow → TCP Stream** to view the reassembled byte stream. You can correlate SYN/SYN-ACK/ACK timestamps with when the application accepted and FIN/RST timestamps with when the handler closed or errored. Packet captures do not directly show which thread is handling a connection; combine timestamps, application logs, and PID/socket states.

## 12. Diagnosing When Clients Connect but Receive No Response

Suppose a client completes the TCP handshake to the server, but requests receive no response. Trace layer by layer:

1. **Check the listening socket:** verify the server is bound to the right address/port and listening on the interface the client accesses.
2. **Check the accept loop:** see if the server calls `accept()` and obtains a connected socket. If the backlog grows or clients wait long, a sequential handler may be blocking the loop.
3. **Check the handler:** log when accepting the peer, when reading data, when starting processing, and when sending the response. Determine whether the handler is blocked on `recv()`, waiting on a downstream service, or threw an exception.
4. **Check framing:** did the client send a complete delimiter/length prefix? Is the server waiting for the rest of an incomplete message?
5. **Check response writing:** did `sendall()` complete or error? Is the client still reading data and does it have an appropriate deadline?
6. **Check resources:** have socket counts, threads, file descriptors, buffers, or database connections hit limits?
7. **Cross-reference packet captures:** did the handshake complete, did data reach the server, did the server send response data, and are there retransmissions or resets?

A successful handshake only proves TCP established a connection. It does not prove the application accepted, read the full request, or finished processing. You must correlate socket states, handler logs, and bidirectional packet data to locate where execution stalled.

## 13. Choosing a Connection-Serving Model

| Model | Strengths | Limits and suitable cases |
|---|---|---|
| Sequential (one accept/handler at a time) | Simple, easy to debug, minimal synchronization. | One slow client blocks others; suitable for low load or short tasks. |
| Thread per connection | Clients can wait on I/O independently; easy to adapt from sequential handlers. | Threads and memory grow with client count; requires connection caps and timeouts. |
| Thread/process pool | Caps workers, reuses resources, and provides better load control. | Requires queue management, backpressure, and worker lifecycle handling. |
| Event loop / async I/O | Serves many I/O-waiting connections with few threads. | Code must be asynchronous; one blocking task can stall the entire event loop. |

No single model is best for every service. Measure concurrent connection counts, processing time, I/O wait ratio, CPU, and memory. For I/O-bound loads, thread pools or async I/O usually fit well; for CPU-bound work, separate compute tasks from the connection-accepting thread.

## 14. Common Misconceptions

| Misconception | Correct understanding |
|---|---|
| `accept()` returns the listening socket. | `accept()` returns a separate connected socket; the listening socket continues accepting new clients. |
| `listen(64)` means the server can serve at most 64 clients. | Backlog is a hint for the queue of connections waiting to be accepted; active clients are a separate limit. |
| Calling `accept()` once is enough for a server. | A typical server needs an accept loop to keep accepting new connections. |
| One server port can only have one TCP connection. | Many connections can share the same server port with different peer addresses/ports. |
| One `recv()` receives exactly one message. | TCP is a byte stream; the application must handle framing and accumulate data. |
| Threads per client can be spawned without limit. | Threads, sockets, and buffers all consume resources; concurrency limits are required. |
| Increasing backlog solves all overload problems. | Backlog only absorbs pending connections up to a limit; it does not increase handler processing capacity. |
| A successful TCP handshake means the application processed the request. | The handshake only establishes the connection; accepting, reading, processing, and responding are separate steps. |

## 15. Key Takeaways

- A TCP server creates a listening socket using `socket()`, `bind()`, and `listen()`.
- The `accept()` loop receives each connection; each success returns a connected socket and peer address.
- The listening socket continues waiting for new clients; the connected socket serves one specific client.
- Sequential servers are simple to implement, but one slow client can block accepting and handling others.
- Threads, thread pools, or event loops allow handling multiple connections; concurrency limits and resource management are required.
- TCP is a byte stream; handlers must use framing, buffers, and read/write loops instead of assuming one `recv()` corresponds to one message.
- Backlog, worker count, and active connection count are distinct limits.
- Timeouts, exception handling, per-peer logging, and closing sockets along every path keep a server stable.
- When diagnosing issues, correlate the listening socket, accept loop, handler, socket states, and packet captures.

A reliable TCP server keeps its listening socket separate, accepts continuously, hands each connected socket to a resource-bounded handler, and closes sockets when finished. Choose a sequential, thread-pool, or event-loop model based on real workload characteristics, and always treat TCP as a byte stream with application-layer framing.
