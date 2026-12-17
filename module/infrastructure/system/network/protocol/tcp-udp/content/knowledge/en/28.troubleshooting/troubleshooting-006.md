# Persistent Growth of CLOSE-WAIT and Resource Lifecycle Inspection

`CLOSE-WAIT` is the TCP state at an endpoint after it receives a FIN from the peer and acknowledges that FIN with an ACK. The FIN indicates that the peer has closed its send direction; the local TCP stack has recognized EOF on the incoming data stream. The connection can still send data in the reverse direction, but the local application needs to finish its work and close its socket. When the application fails to close the socket, the connection stays in `CLOSE-WAIT` and continues holding a file descriptor, socket memory, and associated resources.

A few short-lived `CLOSE-WAIT` sockets can be completely normal. What warrants investigation is a continuously rising count, aging sockets, or counts failing to drop after the application finishes processing requests. This is usually a sign of an overlooked application connection lifecycle: unhandled EOF, cleanup skipped after exceptions/cancellations, retained socket references, or workers stuck before the close step.

## 1. How Does CLOSE-WAIT Form?

TCP is a full-duplex protocol: both sides can send data independently in either direction. Closing one send direction does not automatically close the other. When endpoint A calls `close()` or `shutdown(SHUT_WR)`, TCP can send a FIN to signal that A will send no more bytes. Endpoint B receives the FIN, sends an ACK, and transitions to `CLOSE-WAIT`.

```mermaid
sequenceDiagram
    participant A as Peer A
    participant B as Local endpoint B
    A->>B: FIN
    B-->>A: ACK
    Note over B: TCP state = CLOSE-WAIT
    Note over B: Application B reads until EOF and finishes work
    B->>A: FIN
    A-->>B: ACK
    Note over B: LAST-ACK then CLOSED
```

On B's side, the TCP stack ACKed the FIN as soon as it processed the segment. Yet application B remains responsible for deciding when to close its own send direction and release the socket. Thus, `CLOSE-WAIT` typically represents the interval between TCP receiving the FIN and the application invoking the appropriate close operation.

## 2. FIN Means the Peer Stopped Sending, Not Necessarily That the Whole Connection Is Dead

When TCP receives FIN, it guarantees that all bytes preceding the FIN in the same stream are delivered in order. Once the application reads all that data, the read call reports EOF:

- C/POSIX: `recv()` or `read()` returns `0`.
- Python socket: `recv()` returns `b""`.
- Java: `InputStream.read()` returns `-1`.
- Go: `Read()` returns `io.EOF`.

Here, EOF only indicates that the peer is sending no more bytes in that direction. The local endpoint can still send a response. This is TCP half-close.

A valid example is a client finishing its request, calling `shutdown(SHUT_WR)` to signal no more request bytes, and waiting for the server to send a response. The server reads until EOF, processes the request, and still sends the response back to the client before closing the server's send direction.

Therefore, an application should not blindly close every socket just upon receiving FIN if the protocol requires completing a response or final exchange. However, once the work is done, the application must close the socket so TCP leaves `CLOSE-WAIT`.

## 3. State Lifecycle During TCP Closure

Related states are normally seen on the two different endpoints:

| State | General meaning |
| --- | --- |
| `ESTABLISHED` | Connection is established; both directions can exchange data |
| `FIN-WAIT-1` | Local sent FIN and is waiting for ACK or FIN from the peer |
| `FIN-WAIT-2` | Local's FIN was ACKed; local waits for peer to send FIN |
| `CLOSE-WAIT` | Local received FIN from peer and waits for local application to close |
| `LAST-ACK` | Local sent FIN after receiving peer's FIN and is waiting for final ACK |
| `TIME-WAIT` | Active-close endpoint holds state for a period to handle delayed segments and protect new connections |
| `CLOSED` | No TCP connection remains at the endpoint |

An orderly two-way close typically moves through different states on each end. `CLOSE-WAIT` on B can coincide with `FIN-WAIT-2` on A: A has sent FIN and waits for B to close the remaining send direction, while B waits for its own application to clean up.

## 4. Distinguishing CLOSE-WAIT from TIME-WAIT

These two states are often confused but reflect different things:

| Criterion | `CLOSE-WAIT` | `TIME-WAIT` |
| --- | --- | --- |
| Why does it appear? | Local received FIN from peer | Local is usually the active-close endpoint after completing FIN/ACK exchange |
| Who must take the next step? | Local application needs to close the socket | TCP stack automatically holds state per timer |
| Abnormal persistence typically suggests | Application fails to clean up socket or holds half-close too long | Many short-lived connections, active closes, or connection churn |
| Application file descriptor | Socket is usually still held open by the application | Socket is usually already closed by the application; TCP stack holds TIME-WAIT state |
| Primary investigation | EOF code paths, close, exceptions, cancellation, and ownership | Connection churn, reuse, and active/passive close distribution |

`TIME-WAIT` does not normally mean the application is holding an open socket. `CLOSE-WAIT`, by contrast, usually has an existing file descriptor/socket object because the application has not completed closing. Consequently, persistent `CLOSE-WAIT` growth points to inspecting process resource lifecycles.

## 5. Signs of Accumulating CLOSE-WAIT

Notable indicators include:

- `CLOSE-WAIT` socket count climbs steadily over time.
- Sockets stay in `CLOSE-WAIT` longer than expected request processing duration.
- Process file descriptor count rises alongside `CLOSE-WAIT` count.
- RSS or kernel socket memory grows with the number of unclosed connections.
- Workers/threads or tasks tied to connections remain around without making progress.
- Client/peer closed its send direction, yet the server never emits FIN in the reverse direction.
- Process gradually hits `EMFILE` during `accept()` or opening new files/sockets.

Do not merely count total sockets on the host. Group by PID, local/remote address, port, connection age, and service instance. Another process might be generating most `CLOSE-WAIT` sockets while the process reporting errors is merely the victim.

## 6. Common Application Causes

| Cause | How it leads to lingering CLOSE-WAIT | Symptoms in application |
| --- | --- | --- |
| Unhandled EOF | Read loop exits or ignores `recv() == 0` without closing socket | Connection object remains in map/pool |
| Missing `finally`/defer/try-with-resources | Exception exits handler before close | CLOSE-WAIT grows when errors or timeouts occur |
| Cancellation without cleanup | Task is cancelled yet socket is not closed | Task cancelled while FD remains open |
| Blocked worker | Application received EOF but waits indefinitely on database, queue, or lock | Stack trace sits inside dependency or lock |
| Unintended retained reference | Socket stays inside collection, callback, or timer | Heap/reference graph still holds connection |
| Duplicated file descriptor | One descriptor closed, but a `dup()`/inherited descriptor still holds the socket | FD count drops less than expected; child/fork holds another handle |
| Broken connection pool lifecycle | Half-closed socket returned to pool as reusable connection | Write errors on EOF socket or pool entry not evicted |
| TLS/protocol handling bug | EOF/close alert is not propagated properly to lifecycle handler | TLS session or wrapper still holds underlying socket |

A classic bug is a loop that only handles data arrival and lacks an EOF branch. When `recv()` returns `b""`, code breaks out of the loop without calling `close()` or removing the connection from tracking structures.

## 7. Checking Sockets and Processes on Linux

Count `CLOSE-WAIT` sockets:

```bash
ss -tan state close-wait
ss -tan state close-wait | wc -l
```

View processes owning the sockets:

```bash
sudo ss -tanp state close-wait
```

View overall states and queues:

```bash
ss -s
ss -tanp
```

Count a process's file descriptors (replace `PID` with the actual process ID):

```bash
ls /proc/PID/fd | wc -l
```

Check the process FD limit:

```bash
cat /proc/PID/limits | grep -i 'open files'
```

`ss -p` may require appropriate privileges to show process/PID. If no process is shown, run with elevated privileges or check inside the exact network namespace/container where the socket exists.

## 8. Viewing Descriptor Details with lsof

`lsof` links sockets to processes and file descriptors:

```bash
# List TCP sockets in CLOSE_WAIT
sudo lsof -nP -iTCP -sTCP:CLOSE_WAIT

# View all FDs of a process
sudo lsof -nP -p PID
```

Correlate local/remote tuples in `lsof` with `ss` to find the specific connection. If one process holds many FDs to the same remote endpoint, inspect the connection-creation code path and how pools reuse sockets.

In containers, the PID visible from the host and the PID inside the namespace may differ. Identify the exact process/container and network namespace before concluding.

## 9. Tracing FIN, ACK, and When the Application Reads EOF

Packet captures confirm whether the peer sent FIN and whether the local TCP stack ACKed it. For example:

```bash
sudo tcpdump -nn -i any 'host 198.51.100.20 and tcp port 9000' -w close-wait.pcap
```

In Wireshark, filter by flow or FIN flag:

```text
tcp.flags.fin == 1
tcp.flags.reset == 1
tcp.stream eq 0
```

Read the packet sequence:

1. Peer sends FIN.
2. Local returns ACK for the FIN.
3. Local can continue sending data if the application still has a response.
4. When the local application closes its send direction, local emits FIN.
5. Peer ACKs the FIN and both sides complete closure per the state machine.

Seeing FIN from the peer and ACK from local with no reverse FIN for a long time aligns with `CLOSE-WAIT`. However, a packet capture alone cannot identify which code path forgot to close; correlate timestamps with logs, stack traces, and FD ownership.

## 10. Checking FD Limits and EMFILE Errors

Each socket held by a process typically consumes a file descriptor. If `CLOSE-WAIT` accumulates, the process may eventually hit `RLIMIT_NOFILE`. Once FDs are exhausted, calls like `accept()`, `socket()`, and `open()` can fail with `EMFILE`.

Check:

```bash
# Soft limit of current shell
ulimit -n

# Limit of a running process
cat /proc/PID/limits | grep -i 'open files'

# Number of open descriptors
find /proc/PID/fd -maxdepth 1 -type l | wc -l
```

Do not simply raise `ulimit -n` to mask the symptom. If code fails to close sockets, raising the limit only delays resource exhaustion and can make the process retain even more kernel memory. Fix the lifecycle first, then size FD limits according to legitimate load and system budgets.

## 11. Using strace to Find Code Paths Missing Close

`strace` can observe process system calls such as `recvfrom`, `read`, `shutdown`, `close`, `accept`, and `epoll_wait`:

```bash
sudo strace -ff -tt -p PID \
  -e trace=accept,accept4,recvfrom,recvmsg,read,shutdown,close,epoll_wait
```

During investigation, look for clues:

- `recv()`/`read()` returns `0` with no matching `close()`.
- Handler receives EOF and then blocks in another syscall.
- Descriptor is duplicated via `dup()` or inherited across another process.
- `close()` happens only after a long delay or is skipped on an error branch.

Attaching tracing in production incurs overhead and can generate large logs. Use short durations, filter PID/threads where appropriate, and follow operational procedures. For high-load services, eBPF or tracing frameworks can provide lower-overhead observability depending on the environment.

## 12. Writing Safe Cleanup on EOF

For a TCP connection handling one request and then closing, structure code so the socket is always closed in `finally`:

```python
def handle_connection(conn):
    try:
        chunks = []
        while True:
            data = conn.recv(65536)
            if data == b"":
                # Peer closed its send direction; all data before FIN has been read.
                break
            chunks.append(data)

        request = b"".join(chunks)
        response = process_request(request)
        conn.sendall(response)
    finally:
        conn.close()
```

This example assumes EOF marks the end of the request and each connection handles one request. For HTTP keep-alive or protocols carrying multiple messages over one TCP stream, use framing (length prefix, delimiter, or protocol rules) instead of waiting for EOF to determine message boundaries. If the peer half-closes after the request and the server needs to send a response, the server can read until EOF, send the response, and then close as shown.

In Python, `with conn:` also ensures closure when exiting the block:

```python
def handle_connection(conn):
    with conn:
        request = read_request_until_protocol_boundary(conn)
        response = process_request(request)
        conn.sendall(response)
```

`read_request_until_protocol_boundary()` must obey the application's framing and handle EOF/timeouts explicitly. The context manager guarantees closure when the block exits, including when exceptions unwind out.

## 13. Cleanup in Async/Event-Driven Applications

In async applications, EOF is typically represented by an empty read result or an exception depending on the framework. Cleanup must run on success, error, and cancellation paths.

Example with Python `asyncio`:

```python
async def handle_client(reader, writer):
    try:
        request = await reader.read()  # Returns b"" when peer closes send direction
        if request:
            response = process_request(request)
            writer.write(response)
            await writer.drain()
    finally:
        writer.close()
        await writer.wait_closed()
```

This is a simple example for a protocol ending requests with EOF. For framed protocols, read by length/delimiter and enforce size limits and timeouts. `finally` is the right place to start cleanup, though real systems must also ensure cancellation does not skip awaiting writer closure; framework-supported cleanup helpers can be used.

In event loops, handle the channel's EOF/half-close event and remove the connection from registries/pools after the final response is sent or when policy dictates closure. Do not merely disable read interest and forget to release the object.

## 14. How Do `close()` and `shutdown()` Differ?

The two APIs serve related purposes but are not identical:

| API | Meaning |
| --- | --- |
| `shutdown(SHUT_WR)` | Stops sending data locally; TCP sends FIN when appropriate, while the socket can still read data from the peer |
| `shutdown(SHUT_RD)` | Stops receiving locally per OS semantics; not the standard way to complete TCP closure |
| `shutdown(SHUT_RDWR)` | Disables both I/O directions on the socket |
| `close()` | Closes the current file descriptor; when the last reference to the socket closes, the kernel executes TCP closure per state and options |

`shutdown(SHUT_WR)` is useful for half-close when the application has sent the whole request and is waiting for a response. `close()` releases the current descriptor, but if the socket has other descriptors from `dup()`, `fork()`, or wrappers, the underlying socket can remain referenced. Check ownership and all descriptor copies when a socket persists after a close call.

## 15. Connection Pools and Half-Closed Sockets

A connection pool should not return a socket that has received EOF or entered half-closed state to the list of reusable connections. A TCP socket might still be able to send after the peer closed its send direction, but that capability only applies if both the protocol and pool are explicitly designed for half-close.

Principles:

- Mark the connection as no longer capable of receiving new requests upon reading EOF.
- Do not hand that connection out to new requests merely because the write path still works.
- Finish any in-flight response if required by the protocol, then close and remove from the pool.
- Delete entries from maps/registries and cancel timers/callbacks holding references.
- When pool health checks fail or EOF arrives, close and replace the connection per policy.
- Do not blindly retry requests with side effects just because a socket closed; require idempotency semantics or request IDs.

## 16. Procedure for Diagnosing Rising CLOSE-WAIT

1. **Scope the issue:** count `CLOSE-WAIT` by PID, local port, remote endpoint, and network namespace.
2. **Measure the trend:** record socket counts and ages periodically; determine whether new connections keep entering `CLOSE-WAIT` or old sockets fail to close.
3. **Correlate FDs:** compare `CLOSE-WAIT` count against FD count, `RLIMIT_NOFILE`, RSS, and kernel socket memory.
4. **Inspect packets:** confirm the peer sent FIN and local ACKed; check whether a reverse FIN exists.
5. **Find the owner:** use `ss -p`, `lsof`, and PID/threads to identify the process owning the sockets.
6. **Inspect code paths:** find where `recv() == 0`/EOF, exceptions, timeouts, cancellations, and cleanup are handled.
7. **Check for blocking:** take stack traces or syscall traces to see if workers are waiting on locks, databases, queues, or other I/O.
8. **Check descriptor ownership:** audit `dup()`, forks, wrappers, pools, callbacks, and references retaining sockets.
9. **Fix and verify:** ensure every exit branch closes, run load tests, and watch `CLOSE-WAIT`/FD return to baseline.

## 17. Symptoms and Remediation Directions

| Symptom | Possible cause | Remediation direction |
| --- | --- | --- |
| `CLOSE-WAIT` climbs steadily on one PID | Handler fails to close after EOF or retains reference | Inspect read loops, `finally`, registries, and pools |
| CLOSE-WAIT rises only when exceptions occur | Error branch skips cleanup | Move cleanup into `finally`/defer/RAII and check cancellation |
| CLOSE-WAIT rises alongside FD count | Socket descriptors are not being released | Use `lsof`, `/proc/PID/fd`, `ss -p` to find the owner |
| FD count rises without CLOSE-WAIT rising | Possible leak of files, pipes, other socket states, or duplicated descriptors | Classify FDs with `lsof` and audit overall lifecycle |
| Peer sends FIN, local ACKs, no local FIN | Application has not closed its send direction | Find task/worker holding connection and handle half-close |
| Process has many blocked threads | Workers never reach cleanup | Capture stack traces, check locks/dependency timeouts |
| Socket persists after `close()` in one code path | Another descriptor/reference still holds the socket | Audit `dup`, fork, wrappers, and ownership |
| CLOSE-WAIT drops after restart | Resources are freed with the process | Treat restart as temporary recovery; find and fix root leak |

## 18. Key Points to Remember

- `CLOSE-WAIT` occurs when local receives FIN from the peer, ACKs the FIN, and waits for the local application to close the socket.
- FIN only closes the peer's send direction; local can still send a response in a TCP half-close.
- `recv()` returning `0` (or `b""` in Python) signals EOF once all data preceding the FIN has been read.
- A few brief `CLOSE-WAIT` sockets are normal; persistently rising counts/ages typically indicate a lifecycle or cleanup issue.
- `CLOSE-WAIT` differs from `TIME-WAIT`: the application usually still holds the socket/FD in CLOSE-WAIT, whereas TIME-WAIT is maintained by the TCP stack after closure.
- Inspect `ss -tanp state close-wait`, `lsof`, `/proc/PID/fd`, process limits, and FIN/ACK packets.
- Every success, exception, timeout, and cancellation branch must perform proper cleanup.
- Connection pools must remove EOF/half-closed sockets from the reusable pool.
- `shutdown(SHUT_WR)` supports half-close; `close()` releases the current descriptor, though duplicate references can keep the socket alive.
- Fix the root cause in ownership/cleanup; restarts or raising FD limits only mask symptoms temporarily.
