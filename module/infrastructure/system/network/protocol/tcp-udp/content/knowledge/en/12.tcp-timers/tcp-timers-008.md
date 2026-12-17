# Distinguishing Application Connect, Read, and Write Timeouts

TCP applications often need to bound wait times across several different stages. **Connect timeout** limits connection establishment time; **read timeout** limits how long to wait for data when reading; **write timeout** limits how long to wait when writing data. These three timeouts protect different operations and do not replace one another.

A connection can be established successfully and then receive no response, causing a read timeout even though the connect timeout already passed. Conversely, an application may write data into the kernel buffer quickly while the server fails to process or acknowledge the business operation. Therefore, socket call results must be distinguished from TCP state and application-layer processing outcomes.

After this lesson, you can:

- Explain the scope of connect, read, and write timeouts.
- Distinguish application timeouts from TCP retransmission timeout and other TCP timers.
- Recognize why a read operation can return partial data before timing out.
- Explain why a write timeout does not reliably indicate how much data the peer received.
- Use an overall deadline to bound an entire operation or request.
- Design safe retries when the outcome of a write or request is uncertain.
- Diagnose timeouts using application logs, socket states, Wireshark, and OS tools.

## 1. Which stages have timeouts?

A TCP request may pass through several steps before the application receives a result:

```text
Name resolution
    |
    v
Wait for connection from pool (if any)
    |
    v
TCP establishment ---------------- connect timeout
    |
    v
TLS / proxy tunnel setup --------- handshake timeout
    |
    v
Send request --------------------- write timeout
    |
    v
Wait for response ---------------- read timeout
    |
    v
Read full response & process ----- request deadline
```

This is a conceptual breakdown. An HTTP library, database driver, or framework may combine several steps, use an overall timeout, or configure separate timeouts per operation. DNS resolution, connection pool waiting, TLS handshake, and business processing may fall outside the timeout scope of a `connect()` or `recv()` call.

| Timeout type | Bounded operation | Example on expiration |
|---|---|---|
| Connect timeout | Establishing a TCP connection to target IP/port | No handshake reply received or connection incomplete within time limit |
| Read timeout | Waiting for data from socket | Server sends no additional data within allowed time |
| Write timeout | Waiting to write data to socket or waiting for writability | Send buffer lacks free space for too long or write remains blocked |
| Request deadline | Entire request from start to result | Combined time for DNS, connect, TLS, write, read, and processing exceeds budget |

An API may name timeouts differently, so in operations you must determine exactly which interval it measures, when it starts, and whether it resets on each I/O event.

## 2. Connect timeout: limiting connection establishment time

When an application calls `connect()` on TCP, the kernel sends SYN and performs the handshake with the peer. Connect timeout is the limit the application or library sets for waiting for the connection to complete.

Connect can fail or be slow because:

- The destination address is unreachable or routing is invalid.
- SYN or SYN-ACK is lost, filtered by a firewall, or fails to return.
- The server does not respond due to overload or network failure.
- Connecting to the wrong address or an unavailable service.
- Slow DNS resolution before the socket starts connecting, if the library includes that step in the same budget.

If the server receives a SYN on a port with no listener, it usually returns RST and the client receives a connection refused error quickly. If SYN receives no response, the client may wait through SYN retransmissions until the application's connect timeout or the OS retry limit expires.

### 2.1. Connect timeout is not TCP RTO

TCP RTO is the kernel's internal timer for unacknowledged data. During connection setup, TCP may also retransmit SYN under the stack's own timers and policies. Connect timeout is typically an external limit set by the application or library for the entire connection setup operation.

For example, an application sets a 3-second connect timeout. Even if TCP still plans to retransmit SYN afterward, the library can abort the socket and return a timeout before TCP finishes all attempts. Conversely, without an application connect timeout, the operation may wait according to OS policy much longer than business expectations.

### 2.2. DNS and connection pools

DNS lookup usually happens before TCP connects to an IP address. Some libraries apply an overall timeout that includes DNS; some socket APIs only bound the connect phase once an address is resolved. Thus, a "connect timeout" log does not always prove a SYN was sent.

If an application uses a connection pool, a request may wait for an idle connection before ever needing to call `connect()`. Pool wait time is a pool-acquisition timeout, not a connect timeout. When a pool is exhausted, increasing connect timeout will not solve the inability to acquire a connection.

TLS handshake and proxy tunnel setup typically occur after TCP connect succeeds. They need their own timeouts or must fall under the request deadline.

## 3. Read timeout: limiting time spent waiting for data

Read timeout bounds how long a socket read operation is allowed to wait for data. If no data arrives within that time, the API may return a timeout error or throw an exception.

Read timeouts can occur when:

- The server has not finished processing the request or is waiting on a dependency.
- The server sent part of the response, but the rest is delayed.
- Network packet loss, retransmissions, or higher RTT delay data arrival.
- The server is no longer alive, yet the connection has not received FIN/RST.
- The application protocol needs more bytes to complete a frame, but the peer has not sent them yet.
- The client application reads data at a slow pace and the deadline is exceeded.

A read timeout does not by itself prove the TCP connection has closed. The socket may still be `ESTABLISHED`; the application can continue reading after a timeout if policy and API allow. Some libraries or frameworks close the socket upon timeout or request cancellation.

### 3.1. One recv does not equal one message

TCP is a byte stream. A single `recv()` call can return fewer bytes than the application requested, even without any error. It can also return data as soon as only part of a message has arrived.

For example, an application needs to read a 1000-byte frame:

1. The first `recv()` returns 400 bytes.
2. The next returns 300 bytes.
3. The third waits for more data and hits the read timeout.

The application already received 700 bytes before timing out. It must preserve parser state or abort the request per protocol rules; it cannot assume a timeout means zero bytes were received.

```python
data = sock.recv(1000)
```

The code above does not guarantee returning all 1000 bytes. If a complete frame of known length must be read, the application must loop until enough bytes are received, EOF occurs, an error happens, or the deadline expires.

### 3.2. Per-call read timeout vs. overall deadline

Some APIs apply a read timeout per read call. If the application receives a small amount of data before each timeout and keeps reading, total duration can stretch far beyond the initial timeout value.

For example, if each read has a 5-second timeout and the peer sends one byte every 4 seconds, the loop can continue for a very long time even though the application has waited many minutes in total. This is why an idle/read timeout must be distinguished from an overall deadline.

## 4. Write timeout: limiting time spent waiting to send data

Write timeout limits how long an application waits for a write operation to make progress. With TCP, `send()` typically writes data into the kernel's send buffer. If buffer space is available, the call can return quickly even though data has not reached the peer. If the buffer is full, a blocking call may wait for ACKs to free space or wait for writability.

Causes of blocked writes include:

- Receiver reads slowly and advertises a small or zero receive window.
- Network congestion slows ACK return so the send buffer is not freed.
- Peer stops reading or becomes unresponsive.
- Application sends bursts faster than the path can drain.
- Socket is in an error state or closing.

### 4.1. Write success does not mean the peer processed the data

If `send()` returns a positive byte count, that generally only indicates how many bytes were accepted into the local send buffer. It does not prove:

- Bytes have left the sending machine.
- The peer has received the bytes.
- The peer's TCP has delivered the bytes to the application.
- The peer application has processed the request or committed the transaction.

Confirming that the peer received data at the TCP layer requires appropriate ACKs; confirming that the application processed it requires an application/protocol-layer response.

### 4.2. Partial writes and timeouts

A write call may accept only part of the data. For example, an application wants to send 64 KB, but `send()` returns only 16 KB. The remainder must be sent in subsequent calls.

If a write timeout occurs after part of the data has been accepted, the application cannot assume zero bytes were sent. With some APIs such as `sendall()`, when an exception is raised, the application does not receive the exact byte count sent before the error. The connection and protocol state may become ambiguous.

Therefore, do not automatically resend the entire payload on the same or a new connection without verifying framing and operation repeatability. For state-changing requests, use a request ID/idempotency key and a result-lookup mechanism to avoid executing twice.

## 5. Application timeouts vs. TCP timers are different

TCP has internal timers to maintain correctness and reliability. Application timeouts are time budgets for operations or requests. They can interact, but they are not the same timer.

| Mechanism | Purpose | Who manages it? |
|---|---|---|
| Connect timeout | Limit wait time for connection establishment | Application/library or OS API |
| Read timeout | Limit wait time for reading data | Application/library or socket API |
| Write timeout | Limit wait time for writing progress | Application/library or socket API |
| Request deadline | Limit total request processing time | Application/framework |
| TCP RTO | Retransmit unacknowledged data | TCP stack in kernel |
| Persist timer | Check whether receiver reopened a zero window | TCP stack in kernel |
| Keepalive timer | Check peer on an idle connection | TCP stack in kernel |
| TIME-WAIT timer | Hold state after TCP closure | TCP stack in kernel |

For example, the server advertises a zero window because its application reads slowly. The sender may send persist probes while the sending application simultaneously hits a write timeout. A write timeout does not mean the persist timer expired; the two mechanisms are handling two different tasks.

## 6. Overall deadlines and monotonic clocks

A request usually needs an overall deadline spanning multiple reads, writes, and processing steps. A deadline is the final point in time by which the request must finish. Before each operation, the application computes remaining time:

\[
remaining = deadline - now
\]

If `remaining` is less than or equal to 0, the request has exhausted its time budget. If time remains, the application sets the next operation's timeout to the remaining value rather than resetting to the full initial timeout.

Use a monotonic clock to measure elapsed durations. System wall clocks can be synchronized or adjusted, causing calendar time to jump forward or backward; monotonic clocks are designed to measure elapsed intervals reliably within a process.

Python example illustrating a deadline spanning multiple reads:

```python
import socket
import time


def recv_exact(sock, size, deadline):
    chunks = []
    received = 0

    while received < size:
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            raise TimeoutError("request deadline exceeded")

        sock.settimeout(remaining)
        chunk = sock.recv(size - received)
        if not chunk:
            raise ConnectionError("peer closed before frame completed")

        chunks.append(chunk)
        received += len(chunk)

    return b"".join(chunks)
```

This function reads an exact known byte count and applies the same deadline across all `recv()` calls. If a fixed timeout were simply re-applied before each read, a peer could extend total duration by trickling data very slowly.

In production systems, deadlines must propagate across call layers, including connection pools, connect, TLS, write, read, and dependencies. Each layer may consume only the remaining budget.

## 7. Python example: setting timeouts for connect, write, and read

Python sockets support timeouts for blocking operations via `settimeout()`. The following example illustrates separating stages:

```python
import socket

host = "198.51.100.70"
port = 8080

# Limit the TCP connection operation.
sock = socket.create_connection((host, port), timeout=3.0)

try:
    # Timeout for subsequent blocking I/O operations.
    sock.settimeout(2.0)

    request = b"STATUS?\n"
    sock.sendall(request)

    response = sock.recv(4096)
    if not response:
        raise ConnectionError("server closed the connection")
finally:
    sock.close()
```

This example sets separate timeouts for connect and I/O, but does not yet implement an overall deadline for the entire request. `sendall()` attempts to send all data; if a timeout or error occurs, the application does not know exactly how many bytes were accepted before the exception. Do not retry side-effecting operations merely because `sendall()` reported a timeout.

Additionally, name resolution via `getaddrinfo()` can occur before the connect operation and does not necessarily share the socket's timeout. If you need to bound DNS + connect + I/O together, use a deadline or a higher-level library timeout mechanism covering those steps.

## 8. API differences across languages

Timeout names and semantics are platform-dependent. Do not assume a socket option has the same scope in every language.

| Platform/API | Connect | Read | Write |
|---|---|---|---|
| Python `socket` | `create_connection(..., timeout=...)` or socket timeout before `connect()` | `settimeout()` bounds blocking read operations | `settimeout()` bounds blocking write operations; `sendall()` has its own total-send semantics |
| Java `Socket` | `connect(address, timeout)` | `setSoTimeout()` bounds read wait | Classic `Socket` API has no direct equivalent write timeout; usually requires NIO/non-blocking or custom deadlines |
| Go `net` | `net.Dialer{Timeout: ...}` or `DialContext` | `SetReadDeadline()` | `SetWriteDeadline()` |
| POSIX sockets | Non-blocking `connect()` combined with `poll/select/epoll` and `SO_ERROR` | `SO_RCVTIMEO` or application poll/deadline | `SO_SNDTIMEO` or application poll/deadline |

On POSIX, `SO_RCVTIMEO` and `SO_SNDTIMEO` generally bound the duration of a single blocking system call. If part of the data has already been read or written, the call may return the processed byte count instead of waiting for the entire request. Exact errors and timeout timing depend on the operating system.

With non-blocking I/O, `connect()` may return `EINPROGRESS` rather than blocking. The application monitors the socket with `poll`, `select`, or `epoll`, then checks `SO_ERROR` to learn whether the connection succeeded or failed. Deadlines are managed by the application.

## 9. Safe retries after timeouts

A timeout means the application did not receive a result within the allowed time; it does not always mean the operation never happened.

For example, a client sends a payment creation request. The server receives and processes the request, but the response is lost or arrives after the read timeout. The client does not know whether the transaction completed. Sending a new request may cause the server to create a second transaction.

Principles:

- **Reading:** if timing out mid-frame, preserve parser state when continuing on an intact connection, or close the connection if the protocol cannot resynchronize.
- **Writing:** check whether the API may have sent partial data; avoid blindly resending the whole payload.
- **Side-effecting requests:** use an idempotency key/request ID so the server recognizes retries of the same logical operation.
- **Deadlines:** cap total time and retry attempts; do not grant each retry a fresh unbounded timeout.
- **Backoff and jitter:** when retrying transient errors, space out attempts and avoid synchronized client retries.
- **Tear down connection:** if stream state is no longer clear, close the socket and open a new connection per application policy.

Not every timeout error should be retried. Authentication failures, invalid payloads, or permission errors usually require returning an error immediately. Retries are appropriate only when the operation can be repeated safely and the failure is likely transient.

## 10. Diagnosing connect timeouts

When a connect timeout occurs:

1. Verify which IP address the hostname resolved to and how long DNS took.
2. Determine whether the application is waiting on a connection pool or opening a new socket.
3. Capture packets on the client to see whether SYN is transmitted.
4. If SYN is sent, check whether SYN-ACK returns; if RST is received, identify which device sent the reset.
5. Capture packets on the server to verify whether SYN arrives and whether the server responds.
6. Inspect routes, firewall, NAT, listener, backlog, and server load.
7. Compare connect timeout timing against TCP SYN retransmission timestamps.

On Linux:

```bash
# View sockets and TCP states
ss -tan

# Check listening services
ss -ltnp

# Capture SYN/SYN-ACK/RST to an example service
sudo tcpdump -nn -i any 'host 198.51.100.70 and tcp port 8080'
```

On Windows:

```powershell
Get-NetTCPConnection |
    Format-Table LocalAddress, LocalPort, RemoteAddress, RemotePort, State, OwningProcess

netstat -ano -p tcp
```

`SYN-SENT` on the client shows the handshake is incomplete; it does not prove the server received the SYN. `LISTEN` on the server confirms a socket is listening at that address/port, though the network path and firewall still need checking.

## 11. Diagnosing read timeouts

When a read timeout occurs:

1. Identify which bytes or frame the application is waiting for.
2. Check whether partial data was already received; avoid confusing partial reads with EOF.
3. Check the capture for incoming data from the peer, retransmissions, duplicate ACKs, or zero window.
4. Check whether the peer is still processing the request, waiting on a dependency, or blocked.
5. Distinguish an idle timeout between reads from an overall request deadline.
6. Determine whether the socket remains usable or the framework closed/aborted it after timing out.

Useful Wireshark filters:

```text
tcp.analysis.retransmission
tcp.analysis.duplicate_ack
tcp.analysis.zero_window
tcp.flags.fin == 1
tcp.flags.reset == 1
```

If no new data segments arrive while TCP remains `ESTABLISHED`, the peer may be taking a long time to process or the application sent no response. If retransmissions appear, investigate packet loss or ACKs. If the peer sends FIN, the application may observe EOF rather than a timeout; if RST, reads typically report a reset error.

## 12. Diagnosing write timeouts

When a write timeout occurs, identify where the sender is blocked:

- Local send buffer is full because data has not been ACKed.
- Receiver advertises a small or zero window because its application reads slowly.
- Small congestion window or network packet loss/high RTT.
- Peer closed or reset the connection.
- Application sends data faster than the peer can process it.

In a capture, inspect ACKs and the advertised window sent by the receiver. Useful filters:

```text
tcp.analysis.zero_window
tcp.analysis.window_update
tcp.analysis.retransmission
tcp.analysis.rto
```

On Linux:

```bash
# TCP info and socket memory
ss -tinm

# Aggregate retransmission counters
nstat -az | grep -E 'TcpRetransSegs|TcpExtTCPTimeouts'
```

If the receiver advertises a zero window, check whether the receiving application is reading the socket. If `rwnd` is still large yet the sender cannot write, inspect congestion, RTT, retransmissions, and send buffer state. If write timeout happens right as the peer resets, identify which endpoint generated the RST.

## 13. Observing timeouts in Wireshark

Wireshark analyzes packets and does not directly know the timeouts configured inside an application. Correlate capture timestamps with application logs to pinpoint which operation timed out.

Useful display filters:

```text
tcp.flags.syn == 1
tcp.flags.reset == 1
tcp.analysis.retransmission
tcp.analysis.rto
tcp.analysis.zero_window
tcp.analysis.window_update
```

In a TCP stream, inspect:

- Timestamps of the first SYN and SYN-ACK.
- When the handshake completed.
- When the application began sending the request (if payload is visible).
- How long the peer remained silent before sending a response.
- Retransmissions and corresponding ACKs.
- FIN/RST before or after the application logged the timeout.

If the application times out at second 3 while TCP SYN retransmissions continue afterward, this shows the application timeout expired before TCP's retry policy finished. If the capture shows no new packets during a read timeout, combine it with server logs to tell whether the peer is still processing or never received the request.

## 14. Designing a timeout budget for a request

A request can be bounded by an overall deadline and then budgeted across stages. Example for a request with a 5-second deadline:

| Stage | Example budget | Notes |
|---|---:|---|
| DNS + acquire connection | 500 ms | Pool may reuse an already-open connection |
| TCP connect | 1 second | Applies only if a new connection is needed |
| TLS handshake | 1 second | After TCP connect succeeds |
| Send request | 500 ms | Includes write backpressure |
| Wait for / read response | Remaining time | Must not exceed overall deadline |

This is only an illustrative budget split. Systems should base budgets on actual latency distributions, service goals, and server processing time. Stages may overlap or be combined by libraries; what matters is that the total request does not exceed the deadline unexpectedly.

If connect already consumed 2 seconds out of a 5-second deadline, only 3 seconds remain for TLS, write, read, and processing. Do not reset read timeout to 5 seconds after connect has already spent nearly half the budget.

## 15. Common misconceptions

- **"Connect timeout expiring means the server is down."** Firewalls, routes, NAT, DNS, backlog, or the return path can also cause timeouts.
- **"Read timeout means TCP is closed."** The socket may still be `ESTABLISHED`; there simply was no data within the wait interval.
- **"A single recv returning fewer bytes is a timeout."** TCP is a byte stream; partial reads are normal behavior.
- **"Write succeeding means the server processed the request."** It usually only means data was accepted into the local send buffer.
- **"Write timeout means zero bytes were sent."** Part of the data may have been accepted or transmitted before timing out.
- **"If each read has a 5-second timeout, the request takes at most 5 seconds."** If the timeout resets after each read, total time can be much longer.
- **"TCP RTO and read timeout are the same."** RTO is managed by the TCP stack; read timeout is set by the application/API.
- **"Retrying after a write/read timeout is always safe."** The peer may have received and processed part or all of the operation; idempotency and request IDs are required.

## 16. Key takeaways

Connect timeout limits connection establishment time; read timeout limits time waiting for data; write timeout limits time waiting to continue writing. All three differ from TCP RTO, persist timers, and keepalive. A read operation can return partial data; a write operation can transmit partial data before timing out. Socket call success does not prove the peer application processed the data.

Use an overall deadline based on a monotonic clock to bound the entire request rather than resetting full timeouts on every I/O call. When timing out, combine application logs with socket state and packet captures to pinpoint where the operation stalled. Retries require appropriate caps, backoff, and idempotency, especially when write or business-processing outcomes are unclear.
