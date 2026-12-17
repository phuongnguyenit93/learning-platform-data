# Per-Connection TCP Metrics via TCP_INFO

On Linux, `TCP_INFO` is a socket option that allows an application to read a snapshot of TCP metrics for a specific socket using `getsockopt()`. The data can reveal estimated RTT, RTT variation, retransmissions, unacknowledged segments, congestion window, MSS, and delivery/pacing rates depending on the kernel version.

`TCP_INFO` is useful when you need to observe individual connections directly inside an application or collect per-socket metrics. It complements `ss -ti`, packet capture, and system-wide counters. Values represent state at the moment of reading and can change immediately afterward; they do not by themselves explain why the network is slow and do not indicate whether the application has finished processing messages.

After this lesson, you will be able to:

- Read `TCP_INFO` using `getsockopt()` on a Linux TCP socket.
- Interpret RTT, RTT variation, RTO, MSS, unacked, and retransmissions.
- Distinguish the congestion window from the receive window.
- Understand delivery rate, pacing rate, and bytes acknowledged fields on supported kernels.
- Check struct length for compatibility across kernel/header versions.
- Collect metrics in C and inspect the equivalent via `ss -ti`.
- Combine `TCP_INFO` with packet capture, application metrics, and system counters.
- Avoid drawing wrong conclusions from a single snapshot or a single counter.

## 1. What is TCP_INFO?

`TCP_INFO` is a Linux TCP socket option. An application calls `getsockopt()` with:

- `level`: `IPPROTO_TCP`.
- `optname`: `TCP_INFO`.
- `optval`: buffer receiving `struct tcp_info`.
- `optlen`: buffer size; the kernel updates it to the length of data returned.

Examples of what it means:

- A client showing a sudden RTT jump may be traversing a higher-latency path or experiencing increased queuing.
- `tcpi_total_retrans` increasing over an observation window shows TCP retransmitted segments; packet capture is needed to find exact timing and patterns.
- A low `tcpi_snd_cwnd` may reflect congestion control limiting in-flight data.
- A high `tcpi_unacked` indicates many segments awaiting acknowledgment at that snapshot.

This is information for a single TCP socket, not a host-wide counter. If a server handles thousands of connections, read selected sockets or sample per policy; you cannot call it once on a listening socket to represent all accepted connections.

`TCP_INFO` is a Linux-specific API. Some other operating systems expose an option with a similar name, but the struct layout, fields, and units can differ. Never copy `struct tcp_info` layouts across Linux, BSD, and macOS assuming compatibility.

## 2. Reading TCP_INFO with getsockopt()

The C snippet below illustrates how to retrieve common fields. The function takes the file descriptor of a TCP socket, typically a connected socket on the client or an `accept()`ed socket on the server.

```c
#define _GNU_SOURCE
#include <errno.h>
#include <netinet/in.h>
#include <netinet/tcp.h>
#include <stddef.h>
#include <stdio.h>
#include <string.h>
#include <sys/socket.h>

static void print_tcp_info(int fd) {
    struct tcp_info info;
    memset(&info, 0, sizeof(info));

    socklen_t len = sizeof(info);
    if (getsockopt(fd, IPPROTO_TCP, TCP_INFO, &info, &len) == -1) {
        perror("getsockopt(TCP_INFO)");
        return;
    }

    printf("TCP_INFO returned %u bytes\n", (unsigned)len);

    if (len >= offsetof(struct tcp_info, tcpi_rtt) + sizeof(info.tcpi_rtt)) {
        printf("rtt_us=%u\n", info.tcpi_rtt);
    }
    if (len >= offsetof(struct tcp_info, tcpi_rttvar) + sizeof(info.tcpi_rttvar)) {
        printf("rttvar_us=%u\n", info.tcpi_rttvar);
    }
    if (len >= offsetof(struct tcp_info, tcpi_rto) + sizeof(info.tcpi_rto)) {
        printf("rto_us=%u\n", info.tcpi_rto);
    }
    if (len >= offsetof(struct tcp_info, tcpi_snd_cwnd) + sizeof(info.tcpi_snd_cwnd)) {
        printf("snd_cwnd_segments=%u\n", info.tcpi_snd_cwnd);
    }
    if (len >= offsetof(struct tcp_info, tcpi_unacked) + sizeof(info.tcpi_unacked)) {
        printf("unacked_segments=%u\n", info.tcpi_unacked);
    }
    if (len >= offsetof(struct tcp_info, tcpi_total_retrans) + sizeof(info.tcpi_total_retrans)) {
        printf("total_retrans_segments=%u\n", info.tcpi_total_retrans);
    }
}
```

The example uses `offsetof()` to read each field only if the kernel returned enough bytes for that field. The fields in the example exist in common Linux headers; when compiling on older systems, the field names must also exist in the headers in use. `TCP_INFO` requires a valid TCP socket; calling it on a non-TCP socket or in an invalid state may cause `getsockopt()` to fail.

In real programs, call this after the connection is established and at points where observation is needed. Periodic snapshots can be taken, but do not poll so frequently that it introduces significant overhead or logs every single read.

## 3. Struct length and version compatibility

The Linux kernel adds fields to `struct tcp_info` over time. The headers used at compile time and the running kernel may differ in version. Therefore, never assume the kernel always populates the entire struct known at compile time.

Principles:

- Zero-initialize the struct before calling `getsockopt()` so unwritten trailing portions do not contain garbage.
- Pass `sizeof(info)` via `optlen` as the maximum receive buffer size.
- Read `optlen` back after the call; the kernel reports the actual byte length returned.
- Only access fields that lie completely within the returned byte length.
- Never parse raw bytes using hardcoded offsets or hardcoded struct sizes.
- When relying on newer fields, verify Linux UAPI headers and the minimum kernel version your application supports.

Checking `len` guards the program against reading unpopulated fields. It does not make source code compile if older headers do not define the field name at all; to support older headers, use conditional compilation tied to headers/build configuration or stick to the common subset of fields.

Never send the raw struct over the network or store its binary layout as a stable telemetry format. Convert needed fields into an application schema with explicit versioning, names, and units.

## 4. Common fields and units

Available fields depend on the kernel and headers. The table below describes common Linux fields; check your target platform's headers before relying on them.

| Field | Meaning | Unit / Interpretation |
|---|---|---|
| `tcpi_state` | Current TCP state | Linux TCP state enum value |
| `tcpi_rto` | Current retransmission timeout | Microseconds |
| `tcpi_rtt` | Smoothed RTT estimate | Microseconds |
| `tcpi_rttvar` | Estimated RTT variation | Microseconds |
| `tcpi_snd_mss` | MSS used for the send direction | Payload bytes per segment per TCP state |
| `tcpi_rcv_mss` | Received/estimated MSS for the receive direction | Bytes |
| `tcpi_unacked` | Number of segments currently unacknowledged | Segments, not bytes |
| `tcpi_sacked` | Number of segments marked by SACK in TCP state | Segments |
| `tcpi_lost` | Number of segments currently considered lost by TCP | Segments at snapshot |
| `tcpi_total_retrans` | Total retransmitted segments recorded for the connection | Cumulative per-connection counter |
| `tcpi_snd_ssthresh` | Slow-start threshold | Segments per Linux representation |
| `tcpi_snd_cwnd` | Congestion window | Segments; multiply approximately by MSS to estimate bytes |
| `tcpi_bytes_acked` | Bytes acknowledged per connection counter | Bytes; available on newer kernels |
| `tcpi_bytes_received` | Bytes received per connection counter | Bytes; available on newer kernels |
| `tcpi_delivery_rate` | Estimated data delivery rate | Bytes/second; available on newer kernels |
| `tcpi_pacing_rate` | Pacing rate set by the TCP stack | Bytes/second; available on newer kernels |
| `tcpi_min_rtt` | Minimum RTT recorded in state | Microseconds; available on newer kernels |

Not every field exists on every kernel. Some newer fields also depend on the congestion control algorithm or connection state. If a field is unsupported, do not interpret a 0 value as an actual measured 0.

## 5. RTT, RTT variation, and RTO

Three metrics are commonly examined together:

- **RTT (`tcpi_rtt`):** round-trip time estimate maintained by TCP, typically expressed in microseconds.
- **RTT variation (`tcpi_rttvar`):** variation across RTT samples; large values indicate jittery RTT.
- **RTO (`tcpi_rto`):** wait duration before TCP retransmits due to timeout if no suitable acknowledgment arrives.

Example snapshot:

```text
rtt_us=24000
rttvar_us=5000
rto_us=200000
```

Interpretation: estimated RTT is roughly 24 ms, variation is roughly 5 ms, and current RTO is roughly 200 ms. This is an illustrative example, not a universal good/bad threshold. TCP computes and backs off RTO per standards and implementation; RTO is not simply `RTT + a constant`.

When RTT climbs, compare against baselines for the same path, time of day, and workload. RTT can rise due to route changes, queuing, lower-layer wireless retransmissions, congestion, or delayed receiver ACKs. `TCP_INFO` shows the TCP stack's estimate; packet captures and network telemetry establish context.

## 6. Congestion window and receive window

Two limits are frequently confused:

- **Congestion window (`cwnd`):** sender-managed limit on how much unacknowledged data the sender can put into the network, controlled by sender congestion control.
- **Receive window (`rwnd`):** receiver-advertised limit indicating how much data its buffer can accept.

In-flight data is typically bounded by the smaller of the congestion window and receive window, alongside other protocol limits.

`tcpi_snd_cwnd` is the congestion window, usually expressed in segments. It is not the receive buffer capacity and not the exact byte count immediately sendable. To approximate bytes in `cwnd`, multiply segment count by current MSS, keeping in mind this is only an estimate since actual segmentation, options, and send state vary.

Example:

```text
snd_cwnd = 20 segments
snd_mss  = 1448 bytes
estimated cwnd bytes ≈ 20 * 1448 = 28,960 bytes
```

If `cwnd` is small, the sender may be in slow start, congestion avoidance, or may have shrunk its window after congestion/loss signals. Inspect `ssthresh`, RTT, retransmissions, and delivery rate over time; a single snapshot does not show which states the congestion control algorithm transitioned through.

Do not use `tcpi_snd_cwnd` to conclude the receiver is out of buffer space. When investigating receive-window limits, check the advertised window in packet captures or the corresponding window fields exposed by your kernel and tools.

## 7. Unacked, lost, and retransmissions

Loss-related fields show how the TCP stack tracks unacknowledged or resent segments:

- `tcpi_unacked`: number of outstanding segments not yet ACKed.
- `tcpi_lost`: number of segments TCP currently considers lost at the snapshot.
- `tcpi_retrans`: current retransmission info as defined by the kernel.
- `tcpi_total_retrans`: cumulative count of retransmitted segments on the connection.

If `tcpi_total_retrans` grows between two samples, the connection retransmitted more segments. However, retransmission does not always prove packets were dropped on the path. Reordering, lost ACKs, incomplete captures, or spurious retransmissions can affect interpretation.

To compute counter deltas:

\[
\Delta retrans = retrans_{sample\ 2} - retrans_{sample\ 1}
\]

Record the elapsed time between the two samples and the bytes/segments transferred during that window. A connection transferring 10 GB with a few retransmissions means something very different from a connection transferring 1 KB with the same retransmission count.

Do not sum `tcpi_total_retrans` across multiple snapshots as though each snapshot were a new event; it is a cumulative counter. Take differences between consecutive snapshots of the same connection and handle new connections or counter resets.

## 8. Delivery rate, pacing rate, and bytes acknowledged

Some newer kernels expose fields for observing TCP throughput:

- `tcpi_bytes_acked`: bytes acknowledged per connection counter.
- `tcpi_bytes_received`: bytes received per connection counter.
- `tcpi_delivery_rate`: estimated rate at which TCP is delivering data.
- `tcpi_pacing_rate`: pacing rate the TCP stack intends to use to pace outgoing packets.
- `tcpi_min_rtt`: minimum RTT recorded.

`delivery_rate` and `pacing_rate` are typically in bytes/second. They are transport-stack estimates, not necessarily equal to application goodput. Payloads may include application headers, compression, framing, or resent data; the application may also not have read all bytes already delivered to the kernel.

Some congestion control algorithms such as BBR use delivery rate and RTT to model path characteristics. When comparing connections running different algorithms, note which congestion control algorithm is active and do not assume every field has identical operational semantics across versions.

If `tcpi_delivery_rate_app_limited` is supported and set by the kernel, it indicates the delivery rate sample may be application-limited because the sender did not have enough data queued to send. In that case, a low delivery rate does not necessarily indicate a network bottleneck.

## 9. Fetching metrics with ss -ti

On Linux, `ss` is a quick tool for viewing TCP sockets and internal information mirroring part of `TCP_INFO`.

```bash
# List TCP sockets with internal info
ss -tin

# View TCP sockets to a specific endpoint
ss -tin dst 198.51.100.20

# View listening sockets
ss -ltn
```

Depending on `iproute2` and kernel version, `ss -ti` may display fields like:

```text
rtt:24.0/5.0
rto:200
mss:1448
cwnd:20
bytes_acked:123456
delivery_rate:8.5Mbps
retrans:1/4
```

This is an illustrative format example; actual fields, display units, and notation vary by version. Consult `man 8 ss` and `iproute2` documentation on your system.

`ss -ti` is convenient for manual troubleshooting. `TCP_INFO` is better suited when an application needs to collect per-connection snapshots, correlate them with request/session IDs, or emit structured metrics.

## 10. Reading TCP_INFO over time instead of a single snapshot

TCP fields change rapidly. A single snapshot might catch the exact moment the sender retransmitted, shrank `cwnd`, or received an ACK. To understand trends, sample at an appropriate interval and store monotonic timestamps alongside connection identity.

Example observation table:

| Time | RTT | cwnd | unacked | total retrans | delivery rate |
|---|---:|---:|---:|---:|---:|
| t0 | 18 ms | 32 | 4 | 0 | 12 MB/s |
| t1 | 21 ms | 32 | 7 | 0 | 11 MB/s |
| t2 | 85 ms | 12 | 10 | 2 | 3 MB/s |
| t3 | 72 ms | 14 | 6 | 2 | 4 MB/s |

The example shows RTT jumping, `cwnd` dropping, `unacked` rising, and the retransmission counter incrementing in the same window; this is a signal to investigate congestion/loss or a path change. You cannot determine solely from this table exactly where packets were dropped or what the root cause is.

Metrics worth recording:

- Timestamp and connection lifetime.
- Local/remote IP, port, and address family (per data protection policies).
- RTT, RTT variation, and RTO.
- MSS, `cwnd`, `ssthresh`, and `unacked`.
- Delta retransmission counter.
- Delivery/pacing rate if available.
- Application bytes/messages and request latency for correlation.

Avoid labeling metrics with the full 5-tuple for every connection at large scale because cardinality can explode rapidly. Sample per connection, aggregate by service/route, or use short-lived internal connection IDs.

## 11. Combining TCP_INFO with packet capture

`TCP_INFO` shows how the kernel estimates and manages the connection. Packet capture shows the packets observed at the capture point. The two sources complement each other:

| TCP_INFO observation | What to look for in capture? | Investigation direction |
|---|---|---|
| RTT increases | Time delta between data and ACK; retransmissions; packets taking another path | Queuing, routing, loss, or delayed receiver ACKs |
| `total_retrans` rises | Retransmitted sequence ranges, duplicate ACKs, SACKs, and RTOs | Packet loss, reordering, or ACK loss |
| `cwnd` drops | Loss indications, ECN if present, ACK patterns | Congestion control reacting to network signals |
| `unacked` rises | Sent data without returning ACKs | Return path, receiver, packet drops, or one-way capture |
| Low delivery rate | Payload/ACK rate and whether app supplies data continuously | Network-limited vs. app-limited |
| High RTO | Wait gaps before retransmissions and RTT variation | Jittery path or missing ACKs |

Packet captures can be affected by TSO/GSO/GRO, checksum offload, and capture drops. If `TCP_INFO` reports retransmissions that do not appear in a capture, the capture may be on the wrong interface/direction or the tool may have dropped packets.

## 12. Distinguishing per-connection counters from system-wide counters

`TCP_INFO` applies to one socket. Linux also maintains aggregate TCP counters, commonly viewed via `nstat`, `/proc/net/snmp`, or monitoring agents.

Examples:

```bash
# Host-wide TCP counters
nstat -az | grep '^Tcp'

# TCP socket summary
ss -s

# Per-socket TCP details
ss -tin
```

System-wide counters reveal overall trends such as rising retransmissions, failed connections, or increasing resets. However, they do not identify which specific connection caused the events. `TCP_INFO` isolates individual connections; packet captures and application logs pinpoint root causes.

Do not add system-wide counters to per-socket counters as if they share the same scope. Likewise, do not compare raw counters across two hosts if uptime, traffic volume, and sampling intervals differ.

## 13. UDP has no TCP_INFO

`TCP_INFO` is strictly for TCP. UDP has no congestion window, sequence-based ACKs, or transport-layer retransmission state like TCP, so you cannot use the same struct to evaluate a UDP socket.

For UDP, typical observation sources include:

- `ss -u -a -m` to inspect UDP sockets, receive/send queues, and memory.
- `nstat -az` or `/proc/net/snmp` to inspect UDP datagram, error, and receive-buffer drop counters.
- `SO_RXQ_OVFL` on Linux to receive ancillary data counting packets dropped due to socket receive queue overflow, if the application uses `recvmsg()` and parses cmsgs properly.
- Packet captures to inspect datagrams arriving at the interface, sizes, fragmentation, and inter-arrival timing.
- Application sequence numbers, request IDs, timeouts, and custom ACKs when the protocol needs to track loss/reordering.

Do not infer UDP packet loss solely from a timeout. Correlate sender counters, captures at multiple vantage points, socket drop counters, and application sequence numbers.

## 14. Diagnosing by symptom pattern

| Symptom | Fields/tools to check | Possible interpretation |
|---|---|---|
| Slow app, high RTT | `tcpi_rtt`, `tcpi_rttvar`, `tcpi_rto`, data/ACK capture | Network path or queuing increasing latency |
| Rising retransmissions | `tcpi_total_retrans`, `tcpi_lost`, duplicate ACK/SACK | Loss, reordering, or lost ACKs |
| Low throughput, small `cwnd` | `tcpi_snd_cwnd`, `tcpi_snd_ssthresh`, MSS, delivery rate | Congestion window limiting sender or recently cut after congestion |
| Persistently high `unacked` | `tcpi_unacked`, receive window in capture, ACK timeline | Slow receiver/return path or sender keeping lots of data in flight |
| Low delivery rate, zero retransmissions | `tcpi_delivery_rate`, app-limited flag, application queues | Application may not be supplying enough data to send |
| High RTO and fluctuating RTT | `tcpi_rto`, `tcpi_rttvar`, packet timeline | RTT variation or missing ACKs driving up TCP timeouts |
| `TCP_INFO` missing newer fields | `optlen`, kernel/header version | Field unsupported by kernel or old headers/struct |
| UDP app timeout | UDP socket queues, `UdpRcvbufErrors`, captures, and sequence IDs | Datagrams never arrived, were dropped, or app is slow to process |

A single abnormal field only forms a hypothesis. Verify with at least one independent source: packet capture, application timing, socket queues, route/firewall counters, or peer-side measurements.

## 15. Safe collection workflow in production

1. Select connections to investigate by service, time window, or request/session ID.
2. Read `TCP_INFO` after the socket is established; do not assume a listener represents child connections.
3. Sample at a cadence sufficient to reveal trends; avoid polling every few microseconds.
4. Record both monotonic and wall-clock timestamps to correlate with logs and captures.
5. Attach explicit units to each field: microseconds, bytes, bytes/second, or segments.
6. Compute deltas for cumulative counters such as total retrans and bytes acked.
7. Protect IP/port and connection metadata according to data policies.
8. Bound metric cardinality, sampling, and retention.
9. When anomalies appear, take a short capture with a narrow filter, and capture at both ends if needed.
10. Compare before and after changes under the same workload and time window.

Do not turn on debug logging or broad payload capture across all traffic just to obtain `TCP_INFO`. `TCP_INFO` snapshots do not require storing application payloads; keeping telemetry minimal reduces sensitive data risk and overhead.

## 16. Common misconceptions

- **"TCP_INFO is a host-wide counter."** It describes a single specific TCP socket.
- **"RTT equals application processing latency."** RTT is a TCP round-trip estimate; application latency also includes queuing, parsing, database calls, and processing.
- **"RTO is RTT."** RTO is the retransmission timeout computed from RTT and RTT variation via TCP's algorithm.
- **"cwnd is the receive window."** `cwnd` is managed by sender congestion control; the receive window is advertised by the receiver.
- **"unacked counts bytes."** `tcpi_unacked` counts outstanding segments in Linux's representation.
- **"Rising total_retrans proves packets were dropped."** Reordering, ACK loss, or spurious retransmissions can also occur; verify with capture.
- **"delivery_rate is application goodput."** It is a TCP-stack estimate and can differ from useful payload processed by the application.
- **"A missing field means the value is 0."** Older kernels may not populate the field; always check `optlen` and support.
- **"You can store the raw struct as a telemetry format."** Layout changes across kernels/headers; export a versioned schema with explicit units.
- **"TCP_INFO works for UDP."** UDP requires its own socket counters, packet captures, and application telemetry.

## 17. Key takeaways

On Linux, `getsockopt(fd, IPPROTO_TCP, TCP_INFO, ...)` returns a per-socket TCP state snapshot. Useful fields include RTT/RTT variation/RTO (microseconds), MSS (bytes), unacked (segments), congestion window (segments), and total retransmissions (counter). Newer kernels may also expose bytes acknowledged, delivery rate, pacing rate, and minimum RTT.

Always check the returned data length and kernel/header support; never hardcode layouts or persist the raw struct as a stable schema. Read trends across multiple snapshots, compute deltas for cumulative counters, and distinguish `cwnd` from the receive window. Combine `TCP_INFO` with `ss -ti`, packet captures, application latency, and system counters to pinpoint bottlenecks. UDP has no `TCP_INFO`; rely on UDP socket queue/drop counters, packet captures, and application-layer sequence/ACK tracking when needed.
