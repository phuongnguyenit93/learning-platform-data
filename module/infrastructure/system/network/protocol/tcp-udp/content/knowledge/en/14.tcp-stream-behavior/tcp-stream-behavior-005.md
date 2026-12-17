# Nagle and TCP_NODELAY

## Lesson Objectives

After this lesson, you will be able to:

- Explain why TCP coalesces small writes into larger segments.
- Describe how Nagle's algorithm works and the conditions under which small data is sent.
- Distinguish Nagle from delayed ACK and understand why combining them can increase latency.
- Explain how `TCP_NODELAY` disables Nagle on a socket.
- Choose between application-level batching, Nagle, and `TCP_NODELAY` based on latency and efficiency requirements.
- Read packet captures to identify data being held, coalesced, or sent as multiple small segments.

## 1. The problem of small TCP writes

TCP provides a byte stream. An application can call `send()` or `write()` multiple times with small chunks of data, but each call does not necessarily create a separate TCP segment. TCP and the operating system may coalesce data, split data, or delay emitting segments depending on connection state, data size, and transmission policies.

If every write of a few bytes were emitted as its own segment, the TCP/IP headers and link-layer overhead could outweigh the useful payload. For instance, continuously sending 1–5 byte chunks creates many tiny packets, increasing packet processing load at both endpoints and on network devices.

**Nagle's algorithm** was designed to reduce the number of small segments. The idea is to send the first small chunk when possible, but if previously sent data is still unacknowledged, coalesce additional small writes into the buffer. When an ACK arrives or enough data has accumulated to form a large segment (typically one MSS), TCP can send the pending data.

Nagle is a sender-side TCP mechanism. It does not change application message boundaries and does not make TCP a message-oriented protocol.

## 2. How does Nagle's algorithm work?

Conceptually, Nagle's rule can be expressed as follows:

1. If there is no unacknowledged sent data in flight, TCP may send a small chunk immediately.
2. If unacknowledged data is still outstanding, new writes smaller than MSS may be held and coalesced in the send buffer.
3. When an ACK confirms the in-flight data, TCP can send the pending small data.
4. If the pending data accumulates enough to form an MSS-sized segment, TCP can send the full segment without waiting for ACKs of prior small chunks, provided window and congestion control limits allow it.

~~~mermaid
flowchart TD
    A[Application writes data] --> B{Unacknowledged data in flight?}
    B -->|No| C[Send small chunk]
    B -->|Yes| D{Pending data >= MSS?}
    D -->|Yes| E[Send full segment if window permits]
    D -->|No| F[Hold and coalesce data in send buffer]
    F --> G[ACK arrives or more data written]
    G --> D
    C --> H[Continue tracking ACKs]
    E --> H
~~~

MSS (Maximum Segment Size) is the maximum amount of TCP payload an endpoint is willing to receive in a single segment; it excludes the TCP and IP headers. Actual segment size also depends on PMTU, TCP options, congestion window, receive window, and queued data.

Nagle does not force every small write to wait. If no unacknowledged data is outstanding, the first chunk can typically be sent right away. If the application generates enough data to fill a segment, TCP can also emit that segment even while earlier data is in flight. The mechanism focuses on curbing back-to-back small segments while earlier small data remains unacknowledged.

## 3. Example: multiple small writes

Suppose an application writes three 20-byte chunks while MSS is 1460 bytes:

| Write | Data | Assumed state |
|---:|---:|---|
| 1 | 20 bytes | No data in flight; TCP sends the first chunk. |
| 2 | 20 bytes | First chunk not yet ACKed; Nagle can hold the second chunk in the buffer. |
| 3 | 20 bytes | ACK still hasn't arrived; the third chunk can be coalesced with the second. |
| ACK arrives | — | TCP can send the 40 pending bytes in a single segment. |

If the application keeps writing enough data to build an MSS-sized segment, TCP can transmit that full segment subject to current transmission limits. This reduces the number of small segments compared to sending each 20-byte chunk separately.

~~~mermaid
sequenceDiagram
    participant A as Application / TCP sender
    participant B as TCP receiver
    A->>B: Small segment #1 (20 bytes)
    Note over A: Segment #1 not yet ACKed
    A->>A: write #2 (20 bytes), held in buffer
    A->>A: write #3 (20 bytes), coalesced
    B-->>A: ACK for segment #1
    A->>B: Coalesced small segment (40 bytes)
~~~

This is an illustrative model. Actual send timing also depends on kernel scheduling, buffers, ACKs, MSS, receive windows, and congestion control. A single `write()` does not map deterministically to a single packet; only a packet capture reveals which segments actually appeared on the wire.

## 4. Delayed ACK is a different mechanism

**Delayed ACK** is a receiver-side policy: instead of sending an immediate ACK for every segment, the TCP receiver can delay an ACK briefly to gain an opportunity to acknowledge multiple segments at once or piggyback the ACK onto reverse-direction data. The goal is to reduce ACK count and control overhead.

Nagle and delayed ACK are often mentioned together, but they solve two different problems:

| Mechanism | Where it lives | What does it regulate? |
|---|---|---|
| Nagle | TCP sender | Holding/coalescing small writes while unacknowledged data is outstanding. |
| Delayed ACK | TCP receiver | Briefly delaying an ACK to allow combined ACKs or piggybacking. |

When the two mechanisms interact, latency can increase:

1. The sender emits a first small segment.
2. The application writes another small chunk; Nagle holds this chunk because the previous segment has not been ACKed.
3. The receiver may delay the ACK for the first segment while waiting for more incoming data or outgoing response data.
4. The second small chunk has not been sent yet, so the receiver receives no additional data to trigger a combined ACK.
5. The sender must wait for the ACK or another send condition; the application may observe an unexpected pause.

~~~mermaid
sequenceDiagram
    participant S as Sender (Nagle enabled)
    participant R as Receiver (delayed ACK)
    S->>R: First small segment
    Note over S: Application writes second small chunk
    Note over S: Nagle holds second chunk while first is unACKed
    Note over R: Receiver delays ACK briefly
    R-->>S: ACK sent when timer expires or ACK condition occurs
    S->>R: Pending small data chunk
~~~

This is a possible interaction, not something that stalls every connection this way. Delayed ACK rules and delay durations vary across operating systems, versions, and connection conditions. Never assume a fixed timer value across all platforms.

## 5. What does TCP_NODELAY do?

`TCP_NODELAY` is a TCP socket option used to disable Nagle's algorithm for that socket. When enabled, TCP does not hold small data solely because prior data is unacknowledged under Nagle's rule; data can be passed down to the transmission layer sooner.

`TCP_NODELAY` does not:

- Disable delayed ACK on the receiver side.
- Bypass congestion control or the receive window.
- Guarantee that each `send()` produces exactly one segment.
- Guarantee that packets hit the wire instantaneously; the kernel, qdisc, NIC, and transmit scheduler can still affect emission timing.
- Turn TCP from a byte stream into boundary-preserved messages.

The option name is `TCP_NODELAY`; in common socket APIs, it is set at the `IPPROTO_TCP` level.

### C example

~~~c
#include <sys/types.h>
#include <sys/socket.h>
#include <netinet/in.h>
#include <netinet/tcp.h>

int enabled = 1;
if (setsockopt(fd, IPPROTO_TCP, TCP_NODELAY,
               &enabled, sizeof(enabled)) == -1) {
    /* Handle error according to application logic */
}
~~~

This snippet assumes `fd` is an already-created TCP socket. On other platforms, headers or parameter types may differ; check the operating system's socket API documentation.

### Python example

~~~python
import socket

sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
sock.connect(("example.net", 443))
~~~

In this example, `TCP_NODELAY` is set on the socket before connecting. Applications can also set the option on an already-connected socket if the operating system supports it. Enabling the option should be based on measuring latency and packet rate, not on assuming that sending small packets is always better.

## 6. When should TCP_NODELAY be enabled?

`TCP_NODELAY` can be suitable for latency-sensitive applications that frequently send small chunks and need them pushed down to the transmit layer promptly:

- Interactive request/response protocols with short messages.
- Remote terminals or command-line interfaces requiring fast feedback per keystroke/action.
- Games or real-time control applications sending small updates.
- Certain RPC services needing to reduce wait time caused by coalescing.

However, `TCP_NODELAY` can increase the number of small segments. Every segment carries headers and processing overhead; on high-packet-rate systems, this can increase CPU usage, interrupts/softirqs, and network device load. If an application can group related fields into a single sensible write, application-layer batching generally yields better results than emitting many tiny packets back to back.

| Scenario | Consideration |
|---|---|
| Short transactions where every byte needs fast response | Benchmark `TCP_NODELAY`; inspect end-to-end latency and packet rate. |
| File transfers or large data streams | Nagle is usually not the primary bottleneck; TCP can already send full segments. |
| Application writes multiple consecutive small chunks that can be combined | Application-level batching or message-level buffering can be more efficient. |
| Very high-load server with many connections | Weigh small-packet overhead and CPU cost before enabling globally. |
| Protocol needing low latency while combining header/payload | Design intentional framing and batching; measure under realistic configuration. |

There is no universal rule that `TCP_NODELAY` must be enabled or disabled for every application. Choose based on your traffic pattern and measurements.

## 7. Application batching and related mechanisms

If an application knows that multiple pieces of data belong to the same message or update batch, it can combine them before calling `send()`/`write()`. This reduces small packets without relying entirely on Nagle.

Common techniques:

- **Application buffering:** write data into an application buffer and flush when a size threshold or flush deadline is reached.
- **`writev()`/gather I/O:** submit multiple memory buffers in one API call; the kernel can treat them as a continuous byte stream without creating TCP message boundaries.
- **`TCP_CORK` on Linux:** lets an application explicitly hold back incomplete chunks to coalesce into well-sized segments; the application must uncork/flush via the API and must not leave data corked indefinitely.
- **`MSG_MORE` on Linux:** hints that more data is about to be sent, giving the kernel an opportunity to coalesce data before emitting.

Mechanisms like `TCP_CORK` and `MSG_MORE` are platform-specific and differ from `TCP_NODELAY`. Read the operating system documentation before using them; do not assume identical behavior across Windows, Linux, and BSD.

### Do not confuse PSH with TCP_NODELAY

The **PSH (Push)** flag in the TCP header is neither a toggle for Nagle nor a message delimiter. PSH relates to delivering received data up to the application under TCP semantics; it does not guarantee one `send()` maps to one segment, and it does not force immediate packet transmission.

## 8. Experiment to compare both configurations

To evaluate Nagle and `TCP_NODELAY`, use the same test application and the same payload. You can structure the experiment as follows:

1. Build a TCP client/server in a controlled environment.
2. Send one small chunk, then send a second small chunk before the first ACK returns.
3. Run the first test with the operating system/socket default settings.
4. Run the second test with `TCP_NODELAY` enabled on the sender.
5. Capture packets at both ends to inspect when segments are emitted, when ACKs return, and packet counts.
6. Measure latency from when the application writes data to when the receiving application receives the response, not just the return time of `send()`.
7. Repeat across varying RTTs and loads; record packet rate, CPU, retransmissions, and throughput.

| Metric | Default Nagle configuration | `TCP_NODELAY` |
|---|---|---|
| Send timing of second small chunk | May wait for ACK or enough data for a full segment | Not held by Nagle; still subject to other TCP limits |
| Small segment count | Can be lower due to coalescing | Can be higher |
| Latency for small data | May increase in certain request/response patterns | May decrease if Nagle caused the wait |
| Overhead and packet rate | Can be lower | Can be higher |
| Large-data throughput | Usually not significantly different if full segments are already sent | Usually not significantly different from this option alone |

Do not use the return time of `send()` as the sole proxy for when a packet hits the wire. With socket buffering, `send()` may simply copy data into a local buffer. You need packet captures and receiver-side application measurements to evaluate end-to-end results.

## 9. Reading Nagle in Wireshark

Wireshark has no single TCP flag stating that Nagle is enabled. Analysts infer it from packet sequences, ACKs, and transmission timestamps:

1. Filter the target TCP stream using `tcp.stream == N`.
2. Inspect small segments and record sequence numbers, payload lengths, and timestamps.
3. Look for intervals where application data is pending yet no corresponding segment appears in the capture.
4. Check whether earlier data was still unacknowledged.
5. Observe when an ACK arrives: does the next small data chunk get transmitted right afterward?
6. Compare captures with `TCP_NODELAY` enabled and disabled under the same test conditions.

Useful display filters:

| Filter | Purpose |
|---|---|
| `tcp.len > 0` | Show only segments with a TCP payload. |
| `tcp.len < 100` | Find segments with payloads smaller than 100 bytes (adjust threshold to the test). |
| `tcp.analysis.ack_rtt` | Find packets with an ACK RTT value computed by Wireshark. |
| `tcp.stream == 0` | Restrict to one TCP stream. |
| `tcp.analysis.retransmission` | Distinguish certain retransmitted segments from new data. |

The `tcp.analysis.ack_rtt` label and analysis fields may vary across Wireshark versions. If a filter is unsupported, inspect timestamps, TCP sequence/ACK numbers, and payload lengths directly in the packet list or TCP stream graphs.

A single capture does not conclusively prove Nagle held the data. Application batching, scheduling delays, pacing, congestion window, receive window, or missed packets in the capture could be involved. To draw a conclusion, compare both configurations under identical conditions and combine them with application-level timestamps of API calls.

## 10. Common misconceptions

- **"Each `send()` creates one TCP segment."** TCP is a byte stream; the kernel may coalesce or split data across multiple segments.
- **"Nagle holds all small data until a full MSS is reached."** The first small chunk can usually be sent when no data is awaiting ACK; Nagle mainly coalesces subsequent small chunks while earlier data is outstanding.
- **"Nagle and delayed ACK are the same algorithm."** Nagle is at the sender; delayed ACK is at the receiver. They can interact to increase latency.
- **"TCP_NODELAY disables all packet delays."** It disables Nagle on the socket; pacing, windows, kernel buffers, qdisc, and NICs still affect transmit timing.
- **"TCP_NODELAY makes every write become one packet."** It does not preserve write boundaries and does not guarantee a one-to-one mapping.
- **"PSH is equivalent to TCP_NODELAY."** PSH is a TCP flag with its own semantics; it does not control Nagle's algorithm.
- **"Disabling Nagle always improves performance."** Latency may drop, but packet rate and overhead can rise; measure under your actual workload.

## Summary

Nagle reduces small packets by sending the first chunk when possible, then coalescing subsequent small chunks while prior data remains unacknowledged; queued data can be sent when an ACK arrives or when enough bytes accumulate for a full segment. Delayed ACK is a separate receiver-side mechanism, and its interaction with Nagle can introduce wait gaps in small exchanges. `TCP_NODELAY` disables Nagle for a socket, which is useful when small-chunk latency matters, though it can increase packet rate and overhead. Prefer intentional batching when the application knows data boundaries; always measure latency, throughput, and packet rate under realistic conditions.
