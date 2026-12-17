# TCP Does Not Guarantee Data Delivery Deadlines

TCP is designed to provide a reliable, ordered byte stream. When data is lost, TCP can retransmit it; when bytes arrive out of order, TCP reorders them before delivering them to the application. These mechanisms ensure the application receives complete data while the connection remains viable, yet they do not guarantee data will arrive before a specific deadline.

If an application needs a response within 100 ms, TCP cannot commit that a request will be delivered or processed within 100 ms. Packet loss, retransmissions, congestion control, a zero receive window, network queues, and OS scheduling can all increase latency. TCP may keep trying to deliver data long after the application's deadline has expired.

This lesson explains why TCP reliability does not equal timing guarantees, how to identify sources of delay, and how to design application-layer deadlines. It also compares TCP with UDP to choose an appropriate transport for real-time interactive data.

## Objectives

After this lesson, you will be able to:

- Distinguish TCP's ordered data delivery guarantee from meeting a data delivery deadline.
- Explain how retransmissions, head-of-line blocking, flow control, and congestion control impact latency.
- Understand why a successful `send()` or receiving a TCP ACK does not prove the remote application processed the request.
- Design application-layer deadlines instead of relying on a single TCP timer.
- Choose TCP, UDP, or an upper-layer protocol based on data criticality and allowable latency.
- Use `tcpdump` and Wireshark to spot signs of retransmissions, zero windows, and stalled ACKs.

## 1. Reliability and Deadlines Are Different Requirements

TCP provides an ordered byte stream. TCP numbers bytes using sequence numbers, acknowledges data with ACKs, and retransmits unacknowledged segments when necessary. If a segment is lost while the connection remains alive, TCP tries to recover the data so the application keeps receiving a continuous byte stream.

However, this mechanism imposes no universal time bound by which all data must arrive. TCP may have to wait for ACKs, retransmit multiple times, throttle its sending rate, or wait for the receiving application to read data. If the path cannot recover, TCP may eventually report an error or close the connection; it cannot turn a broken path into one that always meets deadlines.

Distinguish these questions:

| Requirement | How Does TCP Handle It? |
|---|---|
| Can data be silently lost without detection? | Sequence numbers, ACKs, and retransmissions detect and recover lost data while the connection remains viable. |
| Are bytes delivered to the application in the right order? | Yes. TCP provides an ordered byte stream. |
| Will the application receive data within 100 ms? | There is no general deadline guarantee. |
| Has the server processed the business request? | A TCP ACK does not confirm business processing. |
| Does the connection stay alive if the network breaks indefinitely? | No. TCP may retry and then report an error or close the connection. |

For example, a client sends a control command to a server. If the command arrives after 2 seconds while the application only accepts data fresher than 100 ms, TCP may have delivered the data successfully, yet it is no longer useful. For real-time data, a late message is sometimes worth less than dropping that message and moving on to the latest state.

## 2. Why Can TCP Data Arrive Late?

Several TCP mechanisms exist to preserve reliability and share network resources. They can increase wait times in certain scenarios.

### Retransmission and RTO

When TCP sends data without receiving an ACK, it tracks elapsed time. Retransmission Timeout (RTO) is calculated dynamically from RTT estimates and RTT variance. When RTO expires, TCP retransmits unacknowledged data. After repeated timeouts, wait intervals typically grow via backoff to avoid adding load to a struggling network.

Fast retransmit can trigger early retransmission when TCP receives enough duplicate ACKs, though sufficient signals are not always present. If both the ACK and segment are lost or the path stops responding, TCP may have to wait for RTO.

Example:

~~~text
Client                               Server
  |                                    |
  |------ Segment bytes 1-100 -------->|
  |                                    | segment lost
  |                                    |
  |        no ACK yet                  |
  |                                    |
  |------ retransmission ------------->|
  |<------------- ACK -----------------|
  |                                    |
  | app resumes receiving bytes        |
~~~

Loss detection and retransmission times depend on RTT, the TCP algorithm, connection state, and received signals. Thus, you cannot rely on a fixed RTO value to infer that every request will finish within a fixed deadline.

### Head-of-Line Blocking in a Byte Stream

TCP delivers bytes to the application strictly in order. Suppose bytes 1–100 are lost while bytes 101–200 arrive at the receiver. TCP can buffer the later bytes, but the application cannot yet read a contiguous stream starting from byte 1.

This is **head-of-line blocking**: subsequent data must wait for earlier data to be recovered. Retransmitting one byte range can stall later information on the same TCP stream, even if segments carrying that later data have already reached the receiver.

~~~text
Byte order:      [1 ... 100] [101 ... 200] [201 ... 300]
At receiver:     [ missing ] [  arrived  ] [  arrived  ]
App read:        cannot read byte 101 onward in order yet
                         |
                         v
               waiting for bytes 1 ... 100 to recover
~~~

If a protocol multiplexes multiple message types onto a single TCP connection, one lost chunk can delay subsequent messages on that stream. HTTP/2 running over a single TCP connection still suffers from TCP-level head-of-line blocking across streams.

### Flow Control and Zero Receive Window

TCP uses the receive window so the receiver advertises remaining buffer capacity. If the receiving application reads data slowly, the buffer can fill up and the receiver advertises a zero window. The sender must stop sending regular data until it receives a window update.

The persist timer lets the sender probe when the window is zero, but it does not force the receiving application to read faster. If the receiving process hangs or stops consuming data, the wait can drag on.

### Congestion Control and Network Queues

TCP adjusts its sending rate according to congestion state. Upon detecting congestion signals, TCP can shrink its congestion window and slow transmission. This protects the network from senders overwhelming links, yet it can make application data arrive later.

Latency can also grow due to:

- Queues at routers, switches, modems, access points, or servers.
- Channel contention and Wi-Fi retransmissions.
- Path changes, rerouting, or slow packet processing in middleboxes.
- Busy CPUs, process scheduling, and socket buffers at either endpoint.
- TLS, proxies, load balancers, and application middleware layers.

Not every delay is caused by TCP. Measure timings at each layer to pinpoint where waiting occurs.

## 3. `send()` and ACK Do Not Mean Business Completion

When an application calls `send()`, the OS typically only confirms that some bytes were accepted into the local send buffer. The call may return before the data is transmitted over the wire, before the peer receives it, and before the remote application processes it.

A TCP ACK confirms that bytes were received by the remote TCP stack by sequence number. An ACK does not prove:

- The server process called `recv()` and read the data.
- The application parsed the message.
- The database committed the change.
- A control command was executed by a device.
- The server generated and sent a business response.

For example, a client sends a funds-transfer command and receives TCP ACKs for all request bytes. The server could still be queued, fail before committing, or fail to send the reply. If the application needs to know the transaction completed, it needs a business-layer response and its own deadline for that operation.

Nor should an application treat closing a socket after a timeout as proof that the request was never processed. The data may have reached the server before the client closed the connection. For operations with side effects, use request IDs, idempotency keys, or state-lookup mechanisms to retry safely.

## 4. Deadlines Must Be Managed at the Application Layer

A deadline is an absolute point in time after which a result is no longer acceptable for the current operation. A deadline differs from a timeout for a single read or write call.

For instance, an application has a total budget of 500 ms for a request. If it has spent 300 ms connecting and sending the request, only 200 ms remain to wait for the response and process it. You must not start a fresh 500 ms timeout after each partial read, or total elapsed time can far exceed the original budget.

One implementation pattern establishes a deadline using a monotonic clock and computes remaining time before each blocking operation:

~~~python
import socket
import time

deadline = time.monotonic() + 0.5  # total budget 500 ms

def remaining_time():
    remaining = deadline - time.monotonic()
    if remaining <= 0:
        raise TimeoutError("Request deadline exceeded")
    return remaining

sock = socket.create_connection(("192.0.2.10", 9000),
                                timeout=remaining_time())

try:
    sock.settimeout(remaining_time())
    sock.sendall(b"STATUS?")

    sock.settimeout(remaining_time())
    response = sock.recv(4096)

    print("Response:", response)
finally:
    sock.close()
~~~

This example illustrates a single send and single receive. A real protocol must handle framing, partial reads, response validation, and recomputing remaining time before every I/O call. If an operation spans multiple steps or multiple services, propagate the same deadline or remaining time budget downstream.

Design principles:

1. Set an overall deadline for the request or business operation.
2. Share the budget across connect, send, receive, and processing; avoid overly long independent per-step timeouts.
3. Use a monotonic clock to measure elapsed time rather than wall-clock time, which can jump.
4. Once the deadline expires, cancel pending application-layer work if possible and stop accepting stale results.
5. Record an unknown outcome state if the request might have reached the server.
6. Retry only under a bounded policy with backoff and jitter; non-idempotent operations require deduplication keys.

An application deadline does not instantly halt underlying TCP retransmissions. Instead, it tells the application when to stop waiting or reject late results.

## 5. `TCP_USER_TIMEOUT` and Other Timers

Some operating systems provide options to limit how long TCP retains sent, unacknowledged data. On Linux, the **`TCP_USER_TIMEOUT`** socket option lets an application specify the maximum duration (in milliseconds) that transmitted data may remain unacknowledged before TCP forcibly closes the connection. This option also applies in certain cases where data is held due to a zero receive window.

`TCP_USER_TIMEOUT` is useful for bounding how long a stalled connection is kept alive, but it is not an end-to-end request deadline:

- It tracks unacknowledged TCP data, not server business processing time.
- If the server ACKed the request bytes yet has not sent a response, the User Timeout may not trigger.
- It does not guarantee delivery before the configured value; exceeding the limit closes the connection.
- It is platform-dependent; behavior and APIs must be verified on the target OS.

Distinguishing mechanisms:

| Mechanism | Purpose | Does Not Guarantee |
|---|---|---|
| RTO | Decides when TCP retransmits unacknowledged data. | Does not set a request completion deadline. |
| `TCP_USER_TIMEOUT` | Limits how long unacknowledged data stays in TCP. | Does not confirm the remote application processed the request. |
| Keepalive | Checks peer liveness on idle connections with probes. | Not a timeout for an in-flight request's response. |
| Persist timer | Probes when the peer advertises a zero receive window. | Does not force the receiving app to drain its buffer. |
| Application deadline | Limits total time the application is willing to wait for a result. | Does not force the network to deliver data on time. |

## 6. Does UDP Solve Deadlines?

UDP does not automatically retransmit datagrams and does not block the application waiting for an earlier lost byte like TCP. Consequently, for replaceable real-time data, UDP lets the application skip stale messages and keep processing fresh ones.

For example, a remote-control application sends pointer coordinates 60 times per second. If one update is lost, waiting to retransmit the old update adds little value; the next update already holds newer coordinates. UDP allows receiving independent datagrams and choosing to discard expired data.

However, UDP **does not guarantee datagrams arrive before a deadline**. Datagrams can still be delayed by network queues, packet loss, routing, congestion, Wi-Fi contention, or host scheduling. UDP simply avoids adding TCP's automatic retransmission and reordering.

If an application builds retries on top of UDP, it can recreate the same retransmission wait delays. If it sends too fast, it can worsen congestion and harm other flows. Protocols running over UDP must still control send rates and react to congestion.

### Choosing by Data Type

| Data Type | Typically Suitable Choice | Reason |
|---|---|---|
| Files, configs, records requiring completeness | TCP or suitable reliable protocol | Missing bytes usually render the result unusable. |
| Business commands requiring confirmation | TCP is often convenient; needs business ACK and separate deadline | TCP does not replace application processing confirmation. |
| Position, telemetry, or newer state superseding older state | UDP may fit | Old updates can be dropped and processing continues with new ones. |
| Real-time audio/video | Usually RTP/UDP or suitable protocol | Can prioritize fresh data, use jitter buffers, and conceal loss. |
| Reliable data transfer over UDP | Upper-layer protocol such as QUIC | Adds reliable streams, ACKs, and congestion control over UDP. |

Choice does not rest on speed alone. Determine whether data may be dropped, maximum tolerable delay, impact of packet loss, and whether the app can recover or reconstruct latest state.

## 7. Real-Time Data: Drop Stale Data, Keep Fresh Data

For continuously updating data, an application can attach a sequence number or timestamp to each datagram. The receiver compares incoming values against current state and discards older or expired messages.

Example:

~~~text
Datagram #101: position = (10, 20), timestamp = t1
Datagram #102: position = (12, 21), timestamp = t2
Datagram #103: position = (14, 23), timestamp = t3

If #101 arrives after #103:
    drop #101 because newer state has already been applied
~~~

This pattern works when each message represents the latest state, such as position, current temperature, or sensor readings. It does not fit events where every item must be processed, such as balance increments, transactions, or dependent action sequences.

For audio and video, applications can use a jitter buffer to balance in-order playback against latency. A buffer that is too large increases end-to-end delay; a buffer too small causes audio glitches or dropped frames under jitter. Forward Error Correction (FEC), concealment, or bounded retransmissions can recover some lost data, though every recovery mechanism must be weighed against playback deadlines.

## 8. QUIC and Protocols Running Over UDP

Not every protocol using UDP is pure best-effort at the application layer. QUIC runs over UDP yet implements ACKs, retransmissions, congestion control, and reliable streams itself.

QUIC avoids transport-level head-of-line blocking across independent streams: packet loss on one stream does not necessarily prevent completely received data on another stream from being delivered to the application. Still, data within a single reliable stream remains ordered; missing earlier bytes still stall later bytes on that stream.

Hence, QUIC does not turn the network into a guaranteed-deadline system. It changes how streams are organized and how loss is handled, yet still faces congestion, RTT, retransmissions, and processing delays. Applications still need deadlines and policies to cancel or drop stale data.

## 9. Diagnosing Latency with `tcpdump` and Wireshark

When a TCP request misses its deadline, identify where time was spent: connection setup, sending data, waiting for ACKs, waiting for the response, or application processing.

Capture traffic on the client host:

~~~bash
sudo tcpdump -i eth0 -nn -s 0 -w deadline-debug.pcap \
  'host 192.0.2.10 and tcp port 9000'
~~~

In Wireshark, use these filters to spot indicators:

| Display Filter | Meaning |
|---|---|
| **`tcp.stream == 0`** | Restrict to one specific TCP stream; replace 0 with the target stream index. |
| **`tcp.analysis.retransmission`** | Segment flagged by Wireshark as a retransmission. |
| **`tcp.analysis.fast_retransmission`** | Fast retransmission detected. |
| **`tcp.analysis.duplicate_ack`** | Duplicate ACK; may indicate lost or out-of-order segments. |
| **`tcp.analysis.zero_window`** | Peer advertised a zero receive window. |
| **`tcp.analysis.window_update`** | Peer announced a receive window update. |
| **`tcp.flags.reset == 1`** | Segment with the RST flag set. |

Investigation workflow:

1. Select the right TCP stream by matching both endpoints' IP addresses and ports.
2. Identify timestamps for connection start, handshake completion, and request transmission.
3. Track sequence and ACK numbers to see how far data has been acknowledged.
4. Look for gaps between initial transmission and retransmission; compare against RTT and deadline budgets.
5. Inspect zero windows and window updates to detect a slow-reading receiver.
6. Identify timestamps for the first response byte and last response byte; distinguish time-to-first-byte from full response download time.
7. Correlate captures with application logs, server processing times, and database commit timestamps.
8. If possible, capture at both endpoints to determine where packets or ACKs were dropped.

Wireshark infers retransmissions from the packets present in the capture. If the capture drops packets or starts mid-connection, some analysis flags may be inaccurate. A segment marked as a retransmission does not prove the link caused it; correlate dual-endpoint captures with interface counters.

Do not measure RTT alone and conclude requests will complete within that RTT. RTT measures packet round-trip time at the network layer; requests also wait on application processing, database queries, queues, and responses.

## 10. Designing Timeout and Retry Policies

A solid timeout policy aligns with business semantics:

- **Overall deadline:** the final point at which a result remains useful.
- **Connect timeout:** limit on waiting to establish a TCP connection.
- **Read/write timeout:** limit on a single blocking I/O call.
- **Server processing deadline:** time budget the server allocates to handle a request.
- **Retry budget:** cap on retry attempts or total time spent retrying.

When a deadline expires, the client must decide explicitly:

- Stop waiting and surface a timeout status.
- Cancel client-side work or send a cancellation signal if the protocol supports it.
- Record an unknown outcome if the request could already have been processed.
- Query status or retry with the same request ID if the operation is idempotent.
- Discard late responses if they no longer match current state.

Do not retry all errors uniformly. Authentication failures or invalid payloads rarely succeed on retry. Transient errors can be retried with backoff and jitter while respecting the deadline and rate limits. For non-idempotent actions, retries require deduplication keys or status lookup to avoid duplicate side effects.

## 11. Common Misconceptions

- **TCP is reliable, so data always arrives on time.** False; TCP prioritizes a complete, ordered byte stream, not delivery timing.
- **A successful `send()` means the server received and processed the data.** False; bytes may only have been accepted into the local send buffer.
- **A TCP ACK confirms the business transaction is complete.** False; ACKs confirm bytes at the TCP layer.
- **RTO is the maximum request deadline.** False; RTO governs retransmission and varies with network conditions.
- **UDP guarantees low latency.** False; UDP does not auto-retransmit, yet datagrams can still be delayed or lost.
- **Using UDP means no congestion control is needed.** False; the application or upper protocol must still react to congestion.
- **Closing a TCP socket on timeout proves the server never ran the request.** False; the server may have processed it before the connection closed.
- **QUIC runs over UDP, so it has no retransmissions.** False; QUIC implements its own reliable delivery for reliable streams.

## Conclusion

TCP provides a reliable, ordered byte stream, yet retransmissions, head-of-line blocking, flow control, and congestion control can delay data past an application's deadline. Nor does a TCP ACK confirm business completion. Set overall deadlines at the application layer, measure timings per phase, and design safe retries. UDP suits replaceable real-time data, though UDP itself does not guarantee deadlines either; applications must still manage packet loss, send rates, and latency according to real requirements.
