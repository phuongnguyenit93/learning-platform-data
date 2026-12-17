# Small Packets, Batching, and Latency–Throughput Trade-offs

Sending many very small pieces of data can increase processing overhead across the application, kernel, and network devices. Each socket call incurs user/kernel mode transition overhead; each packet carries headers and must be classified, scheduled, checked, and processed. Consequently, grouping data into batches typically improves throughput and lowers CPU per byte. In return, the application may have to wait for more data before sending, which increases latency.

There is no single optimal batch size for every workload. Interactive applications requiring fast responses may prioritize sending small messages immediately; telemetry or log shipping can group many records; high-load systems must balance packet rate, syscall rate, CPU, queuing delay, and MTU limits. TCP and UDP also have different semantics: TCP is a byte stream so bytes can be coalesced without preserving write boundaries; UDP preserves datagram boundaries so packing multiple messages into one datagram requires application-layer framing.

After this lesson, you will be able to:

- Explain the cost of small packets and frequent socket calls.
- Distinguish application-layer batching, syscall batching, and kernel/NIC packet coalescing.
- Analyze Nagle's algorithm, Delayed ACK, and `TCP_NODELAY` in interactive workloads.
- Choose batch size and flush policy based on both latency and throughput.
- Design batching for TCP byte streams and UDP datagrams without breaking semantics.
- Understand the roles of MTU, MSS, GSO/GRO, and fragmentation limits.
- Set bounded queues and backpressure when batches await transmission.
- Measure goodput, packet rate, syscall rate, CPU, and latency percentiles to evaluate changes.

## 1. Why Are Many Small Packets Expensive?

Every packet goes through multiple steps: the application creates data, calls the socket API, the kernel processes protocols, schedules transmission, the driver passes the packet to the NIC, and the device transmits onto the wire. On the receiving side, the NIC/driver and kernel process the packet before data reaches the socket and application.

For the same total payload, many small packets typically require:

- More calls to `send()`, `sendto()`, or equivalents.
- More user/kernel boundary crossings if the application does not use a batching API.
- More IP/transport headers and packet metadata.
- More routing, firewall, queuing, and packet bookkeeping operations.
- More ACKs or state management work depending on transport.
- More thread or event loop wakeups if the application processes each packet individually.

For example, sending 100 20-byte records as 100 socket calls can generate many small packets. If the application batches 100 records into one 2,000-byte frame and sends over TCP, call count drops and TCP can segment the data efficiently according to MSS and path conditions.

However, overhead is not only in headers. A small packet can consume nearly the same per-packet unit of work in the kernel/NIC as a larger packet. Thus packet rate (packets/second) can become the bottleneck before byte/second bandwidth is saturated.

## 2. Distinguishing Types of Batching and Coalescing

The word "batching" is often used for several distinct mechanisms. Identify the exact layer where data is grouped:

| Mechanism | What It Groups | Example | Primary Impact |
|---|---|---|---|
| Application batching | Multiple records/messages into a larger frame or datagram | Grouping 50 telemetry samples before sending | Reduces application send calls; may raise wait time and change framing |
| Gather I/O | Multiple memory buffers in one write call | `writev()` or Java gathering write | Reduces syscalls/copies; does not create new message boundaries |
| Multi-message syscall | Multiple datagrams in one system call | Linux `sendmmsg()` / `recvmmsg()` | Reduces syscalls per datagram; datagram count remains unchanged |
| TCP coalescing | Kernel combines bytes before forming segments | Nagle, `TCP_CORK`, or buffering | Reduces tiny segments; can delay data |
| NIC/kernel offload | Combines or segments at lower layers | GSO, TSO, GRO, LRO | Reduces CPU cost; packet shapes in captures may differ from the wire |

These mechanisms do not replace one another. For instance, `writev()` sends multiple buffers in one syscall, yet TCP still transmits a byte stream; it does not guarantee the receiver gets a matching single read. `sendmmsg()` sends multiple UDP datagrams in one syscall, yet each datagram keeps its own boundary.

## 3. Throughput, Goodput, and Latency

When optimizing performance, distinguish these quantities:

- **Throughput:** the amount of data transmitted or processed per unit time, typically measured in bits/s or bytes/s.
- **Goodput:** the amount of useful application payload reaching the destination per unit time, excluding headers, retransmissions, and unusable data.
- **Latency:** the time from a send event until a reply is received or data reaches the measured destination point.
- **Packet rate:** packets per second.
- **Syscall rate:** socket/system calls per second.
- **Queueing delay:** time data waits in application, kernel, or device buffers.

Batching can raise throughput and goodput by cutting overhead, yet can also raise latency because the first item must wait for the batch to fill or a flush timer to fire. A system achieving higher throughput while p99 latency spikes may be unsuitable for interactive applications.

Never look only at averages. Measure p50, p95, p99, and p99.9 if needed, because large batches, queue bursts, or worker pauses may affect only a small share of requests while dramatically raising tail latency.

## 4. Packet Size, MTU, and MSS

MTU is the maximum network-layer packet size a link can carry. MSS is the maximum TCP payload in a single segment, excluding basic IP/TCP headers. Application payload size must leave room for headers and protocol overhead.

With a typical 1500-byte IP Ethernet MTU, TCP/IPv4 without IP/TCP options commonly has an MSS of 1460 bytes (1500 - 20-byte IPv4 - 20-byte TCP). With a base IPv6 header and basic TCP header, MSS is typically 1440 bytes (1500 - 40 - 20). TCP options, tunnels, VPNs, and smaller Path MTUs reduce the actual data per segment.

UDP has no MSS. A UDP datagram is carried in an IP packet; if the datagram exceeds Path MTU, IP may fragment it or the packet may be dropped per network policy. With IPv6, routers do not fragment packets on behalf of the sender. Therefore, do not pack UDP messages into huge datagrams just to lower packet rate.

Guidelines:

- For TCP, let the TCP stack segment the byte stream per MSS/Path MTU; application batching can group records without trying to craft TCP segments manually.
- For UDP, keep datagrams within Path MTU and avoid IP fragmentation.
- If sending many UDP messages, you can batch syscalls while keeping each datagram separate.
- When using tunnels or overlays, measure/estimate the effective MTU because encapsulation shrinks usable payload.

## 5. Application-Layer Batching

Application batching groups multiple work units into one send operation. For example, a sensor produces a sample every 10 ms. Instead of sending each sample individually, the application can group 5 samples and send every 50 ms.

Advantages:

- Fewer socket calls and messages.
- Lower header overhead per useful record.
- Can increase throughput and lower CPU when packet rate is the bottleneck.
- Enables more efficient compression or encryption across a group of records if the protocol supports it.

Trade-offs:

- The first record in a batch must wait for subsequent records.
- Large batches increase processing time and memory awaiting transmission.
- If a batch is lost or fails, multiple records can be affected together.
- A large batch may exceed MTU if sent over UDP.
- Packing multiple requests into one TCP frame requires clear framing and response correlation.

### 5.1. Choosing Batching via Three Flush Conditions

A practical policy usually flushes when whichever condition occurs first:

1. Maximum record count is reached.
2. Maximum byte limit is reached.
3. Maximum wait time since the first record in the batch expires.

For example, flush at 32 records, or 16 KiB, or 5 ms elapsed. These numbers are illustrative only. Batch policy must be driven by latency budget, record size, arrival rate, and processing capacity.

```text
Record arrives
    |
    v
Append to batch
    |
    +--> enough records? --------+
    |                            |
    +--> enough bytes? ----------+--> Flush batch
    |                            |
    +--> max-wait expired? ------+
    |
    +--> not ready: keep waiting
```

Do not reset the timer after each incoming record if the goal is to bound wait time for the first record. Continuously resetting the timer during steady trickle traffic can delay a batch indefinitely.

## 6. TCP: Batching Bytes While Preserving Application Framing

TCP carries a byte stream. If an application generates multiple records, it can encode them into a shared buffer and call `sendall()` once. The receiver still needs to know individual record boundaries via length prefixes, delimiters, or another framing scheme.

Python example packing records into length-prefixed frames:

```python
import struct

MAX_RECORD = 64 * 1024


def encode_record(payload: bytes) -> bytes:
    if not 1 <= len(payload) <= MAX_RECORD:
        raise ValueError("record size outside protocol limits")
    return struct.pack("!I", len(payload)) + payload


def send_batch(sock, records):
    batch = bytearray()
    for record in records:
        batch.extend(encode_record(record))
    if batch:
        sock.sendall(batch)
```

Calling `sendall()` reduces application-level calls, yet does not guarantee one TCP segment or one `recv()` on the receiving side. TCP may split or coalesce data based on buffers, MSS, congestion window, and path state.

If the protocol expects separate replies per request, include request IDs and response correlation. Batching multiple requests into one stream does not automatically turn them into an atomic transaction.

## 7. TCP writev / Gathering Write

If data already resides in multiple buffers, gather I/O can send multiple memory regions in a single syscall without copying everything into a new combined buffer.

On POSIX, `writev()` takes an `iovec` array. Java NIO supports gathering writes via `SocketChannel.write(ByteBuffer[])`:

```java
ByteBuffer[] parts = {
    ByteBuffer.wrap(headerBytes),
    ByteBuffer.wrap(metadataBytes),
    ByteBuffer.wrap(payloadBytes)
};

long written = socketChannel.write(parts);
```

A gathering write can perform a partial write. Each buffer tracks its own position; the application must retain buffers that still have `hasRemaining()` and continue writing when the channel is writable. Never discard unwritten bytes just because the call returned a positive byte count.

Gather I/O reduces syscall count and can avoid an application-level copy, though it does not guarantee end-to-end zero-copy. The kernel and NIC may still copy, coalesce, or segment data depending on the platform.

## 8. Nagle, Delayed ACK, and TCP_NODELAY

TCP can curb consecutive small segments using Nagle's algorithm. While previously sent data remains unacknowledged, the sender may buffer new small writes until an ACK returns or enough data accumulates to form a larger segment.

The receiver may use Delayed ACK to briefly defer sending ACKs, aiming to acknowledge multiple segments at once or piggyback ACKs onto reverse-direction data. In certain small request/response patterns, the sender waits on an ACK due to Nagle while the receiver waits for more data before ACKing; this interaction can introduce noticeable delays.

`TCP_NODELAY` disables Nagle on a socket, allowing small writes to be transmitted sooner if other TCP limits allow. It can lower latency for interactive applications at the expense of more small segments, higher packet rate, header overhead, and CPU.

| Option | Benefit | Trade-off |
|---|---|---|
| Keep Nagle enabled | Can reduce small segments and packet rate | Some small-write ACK-dependent patterns may stall briefly |
| Enable `TCP_NODELAY` | Eliminates Nagle wait for small writes | Can increase packet rate and overhead |
| Application batching | Intentionally groups records before writing | First record must wait for batch or timer |
| `TCP_CORK` on Linux | Intentionally groups headers/payload | Must uncork promptly; holding too long increases latency |

Do not enable `TCP_NODELAY` on every socket by default. Measure real workloads and change it only where latency matters more than the cost of extra packets.

## 9. UDP: Message Batching vs. Syscall Batching

UDP preserves datagram boundaries. Two grouping approaches are often confused:

- **Application-level message batching:** packing multiple records into the payload of a single datagram. The receiver gets one large datagram and must parse the inner records. This lowers datagram count, but alters framing and increases blast radius if a datagram is lost.
- **Syscall batching:** sending multiple independent datagrams in one API call such as Linux `sendmmsg()`. Each datagram retains its own UDP header and boundary, while the application reduces user/kernel mode switches.

For records that must be processed independently, syscall batching generally preserves cleaner semantics. For telemetry where samples can be grouped per message, application batching can reduce packet rate while requiring care around datagram size and latency.

### 9.1. sendmmsg and recvmmsg on Linux

Linux provides `sendmmsg()` and `recvmmsg()` to send/receive multiple UDP messages in one syscall. Each message entry remains an independent datagram. These APIs are not portable POSIX and are not exposed as standard APIs in Python's `socket` module on all platforms.

Pseudo-code illustrating sending a batch of datagrams:

```c
struct mmsghdr messages[BATCH_SIZE];
struct iovec payloads[BATCH_SIZE];

/* Initialize each messages[i] with its iovec, destination address, and length. */
int sent = sendmmsg(fd, messages, BATCH_SIZE, 0);

/* sent is the number of datagrams sent; if less than BATCH_SIZE,
   handle the remaining elements per retry/error policy. */
```

This is an illustrative skeleton, not a complete program: zero-initialize structures, properly allocate and attach `msg_name`, `msg_namelen`, `msg_iov`, `msg_iovlen`, and `msg_len`, and handle `errno` and partial batches. `sendmmsg()` may send fewer datagrams than requested; the application must retain unsent entries.

`recvmmsg()` can receive multiple datagrams into a message array, cutting syscalls at high packet rates. Cap messages per batch and check per-datagram buffers to avoid truncation. Do not let an overly large batch starve other sockets or tasks.

## 10. GSO, GRO, TSO, and LRO

The kernel and NIC can support offloading to reduce packet processing overhead:

- **TSO (TCP Segmentation Offload):** the NIC segments a large TCP buffer into MTU-sized segments.
- **GSO (Generic Segmentation Offload):** the kernel keeps a large packet in generic form and segments it at an appropriate point.
- **GRO (Generic Receive Offload):** the kernel merges consecutive received packets into larger units to reduce stack processing cost.
- **LRO (Large Receive Offload):** receive-side packet aggregation, typically performed by the NIC/driver.
- **UDP GSO/GRO:** some kernels/NICs support similar offloads for UDP, with platform-dependent limits and configuration.

Offloads can cause host packet captures to display units larger than actual wire packets or report incomplete checksums at the capture point. When analyzing packet sizes, check whether capture occurs before or after offload and compare with an off-host capture if needed.

Offloads reduce processing overhead without changing application semantics. UDP datagrams still require proper framing, TCP remains a byte stream, and the application still needs framing/size limits.

## 11. Flush Policy: Bounding Both Bytes and Time

A batch bounded only by record count may behave poorly when record sizes vary. Conversely, bounding only by bytes can force the first record to wait too long when traffic is sparse. A balanced policy should define at least:

- `max_items`: maximum number of records.
- `max_bytes`: maximum total bytes in a batch.
- `max_wait`: maximum wait time allowed for the first record.
- `max_queue_bytes`: total pending outbound data in the application.
- `deadline`: latest timestamp at which data remains useful to send.

Flush immediately when any of the first three batch thresholds is reached. If the queue exceeds its limit, apply backpressure or policy-based dropping instead of allocating unbounded memory.

### 11.1. Simple Python Batcher Example

```python
import time


class Batcher:
    def __init__(self, max_items, max_bytes, max_wait):
        self.max_items = max_items
        self.max_bytes = max_bytes
        self.max_wait = max_wait
        self.items = []
        self.byte_count = 0
        self.started_at = None

    def add(self, payload):
        now = time.monotonic()
        if self.started_at is None:
            self.started_at = now

        if len(payload) > self.max_bytes:
            raise ValueError("single item exceeds batch byte limit")

        ready = self.items and (
            len(self.items) >= self.max_items
            or self.byte_count + len(payload) > self.max_bytes
        )
        flushed = self.take() if ready else None

        if not self.items:
            self.started_at = now
        self.items.append(payload)
        self.byte_count += len(payload)

        if len(self.items) >= self.max_items or self.byte_count >= self.max_bytes:
            current = self.take()
            return [flushed, current] if flushed else [current]
        return [flushed] if flushed else []

    def due(self, now=None):
        now = time.monotonic() if now is None else now
        return bool(self.items) and now - self.started_at >= self.max_wait

    def take(self):
        if not self.items:
            return None
        batch = self.items
        self.items = []
        self.byte_count = 0
        self.started_at = None
        return batch
```

This is minimal batching logic. An event loop or scheduler must periodically call `due()` and `take()` when the timer expires; if no new records arrive, there are no `add()` calls to trigger a time-based flush automatically. Production systems must bound total queue size, synchronize if multiple threads add records, and define how expired records are handled.

## 12. Queuing Delay and Backpressure

Batching keeps data in queues longer. If average arrival rate exceeds send/consumption rate, queues will grow until memory runs out or latency becomes extreme.

A simple model:

```text
Producer --> bounded queue --> batcher --> socket send --> network
                 |                |
                 |                +--> flush on max_items/max_bytes/max_wait
                 |
                 +--> full: block with deadline, reject, or drop per policy
```

Measures to apply:

- Bound queues by bytes, not only item count.
- Set high/low watermarks so producers slow down or pause.
- Avoid making multiple copies of payloads as they move through queues.
- Drop stale or lower-priority data if semantics permit.
- Do not retry endlessly when a socket is congested.
- Emit metrics for queue depth, oldest-item age, and dropped items.

For TCP, if the application fails to read or send quickly enough, socket buffers and TCP flow/congestion control throttle transmission speed. For UDP, a full receiver queue can drop datagrams; UDP has no receive window to tell the sender to stop. Hence UDP workloads need application-level rate control or feedback for stable operation.

## 13. Latency–Throughput Trade-offs by Workload Type

| Workload | Typical Batching Approach | Risks to Monitor |
|---|---|---|
| Interactive RPC | Small batches, very short max-wait or immediate send; consider `TCP_NODELAY` | Tail latency from batch wait or Nagle/Delayed ACK |
| Periodic telemetry | Pack multiple samples by byte/count on short intervals | Stale samples, oversized datagrams, losing an entire group when one datagram drops |
| Log/metrics pipeline | Larger batches, per-batch compression, timer flush | Queue growth, memory, and flush duration |
| Bulk transfer | Large buffers, gather I/O, TCP segmentation/offload | Throughput, CPU, retransmissions, and fairness |
| Gaming/real-time media | Small deadline-driven datagrams, controlled syscall batching | Jitter, packet loss, and data arriving past deadline |
| Database protocol | Batch per transaction/protocol semantics | Altered latency and atomicity if combined improperly |

Do not apply a single global batch size to all messages. One application may require multiple policies: a control path prioritizing latency, a telemetry path prioritizing throughput, and a bulk transfer path prioritizing byte efficiency.

## 14. Benchmarking Properly

To evaluate batching, compare configurations under identical conditions:

1. **Define useful payload:** specify the application bytes actually needing transfer and each message's semantics.
2. **Establish a baseline:** send each message immediately without batching.
3. **Test multiple batch sizes:** adjust max items, max bytes, and max wait incrementally.
4. **Hold input load constant:** packet/record rate, payload size distribution, and concurrency.
5. **Warm up:** let JVM/runtime, connection pools, and caches stabilize before measuring.
6. **Repeat runs:** run multiple times and compare medians/percentiles rather than picking one lucky run.
7. **Measure both ends:** record enqueue, flush, send, receive, and processing completion timestamps.
8. **Track CPU and packet rate:** higher throughput may trade off against CPU or packet overhead.
9. **Check loss/retransmissions:** UDP drops, TCP retransmissions, socket drops, and queue overflows.
10. **Check tail latency:** p95/p99/p99.9 and deadline misses.

Metrics to collect:

| Metric | Question Answered |
|---|---|
| Goodput | How many useful payload bytes reach the peer per second? |
| p50/p95/p99 latency | How do typical and tail latencies change? |
| Packet/s | Did batching reduce packet rate or only shift packet size? |
| Syscall/s | Did socket call count decrease? |
| CPU/user/kernel | Did processing cost drop or did the bottleneck move elsewhere? |
| Queue depth/oldest age | Is outbound data piling up? |
| Retransmission/drop | Is the link or receiver dropping more data? |
| Deadline misses | Are messages arriving after they are no longer useful? |

Do not rely on loopback as your sole proxy for a real network. Loopback lacks the MTU, NIC, switch, latency, loss, and offloads of a real path. Measure both in production-like environments and in a lab with controlled network conditions.

## 15. Example: Measuring Batching Latency

For a batcher, record the timestamp when the first record enters a batch and when the batch is flushed. Batching wait time is:

\[
T_{batch\ wait} = T_{flush} - T_{first\ enqueue}
\]

End-to-end latency should be measured separately:

\[
T_{e2e} = T_{receiver\ processed} - T_{producer\ created}
\]

Do not treat the return of `send()` as the moment the peer received the data. For TCP, `send()`/`sendall()` only indicates local acceptance per the API; transport ACKs or application responses are needed to measure farther downstream. For UDP, there is no built-in ACK, so sequence IDs/timestamps and application replies are needed to confirm delivery.

Clocks on two hosts can drift apart. Accurate one-way latency measurement requires proper clock synchronization or dedicated tooling. Otherwise, measuring round-trip time using timestamps on a single host avoids cross-host clock skew.

## 16. Tools for Observing Packets and Syscalls

Wireshark shows packet sizes, segment counts, retransmissions, ACKs, and arrival timestamps. Reference filters:

```text
tcp.stream == 0
tcp.len > 0
tcp.analysis.retransmission
udp.port == 9000
udp.length > 8
```

On Linux, `tcpdump` can save captures:

```bash
sudo tcpdump -nn -i any '(tcp port 9000 or udp port 9000)' -s 0 -w batching.pcap
```

To inspect syscall rate and kernel time, use `strace -c` in a test environment or suitable tracing such as eBPF/perf. To inspect TCP state:

```bash
ss -tin
nstat -az
```

Note: TSO/GSO/GRO and checksum offload can make host packet captures differ from actual packets on the wire. If packet counts in a capture do not match expectations, check capture location and offload state before concluding batching is not working.

## 17. Design Mistakes When Optimizing Batching

- **Batches without max-wait:** sparse records can be held indefinitely or past the latency budget.
- **Limiting only item count:** variable-sized records can push a batch over its byte budget.
- **Limiting only bytes:** a batch may hold too many tiny items, raising parse and object allocation costs.
- **Unbounded queues:** a faster producer than consumer causes unbounded RAM growth.
- **Oversized UDP batching:** can trigger IP fragmentation and drop an entire datagram if one fragment is lost.
- **Ignoring unwritten TCP bytes:** partial writes lose the trailing bytes of a frame.
- **Assuming TCP preserves message boundaries:** the receiver may read a partial frame or multiple frames at once.
- **Enabling `TCP_NODELAY` globally:** packet rate can surge without improving latency if the bottleneck is in the application.
- **Leaving `OP_WRITE` always enabled:** an event loop can busy-loop because sockets are usually writable.
- **Measuring throughput while ignoring latency:** large batches can push p99 out of SLA.
- **Testing only on one machine:** loopback does not reflect real MTU, NIC, switch, congestion, or packet loss.

## 18. Controlled Optimization Workflow

When packet rate or CPU is too high:

1. Measure a baseline: goodput, p50/p95/p99 latency, packets/s, syscalls/s, and CPU.
2. Identify whether the bottleneck is syscalls, packet processing, application logic, network bandwidth, or downstream.
3. For TCP with many small writes, try application batching or gather writes.
4. For latency-sensitive interactive workloads, inspect Nagle/Delayed ACK and benchmark `TCP_NODELAY` on specific sockets.
5. For high UDP packet rates, consider `sendmmsg()`/`recvmmsg()` to batch syscalls while keeping datagrams separate.
6. Enforce max-items, max-bytes, max-wait, and queue quotas.
7. Check Path MTU to avoid UDP datagram fragmentation.
8. Re-run benchmarks repeatedly under identical load.
9. Compare latency percentiles, goodput, CPU, packet rate, drops, and retransmissions.
10. Keep the change only if it improves the target metric without violating remaining bounds.

## 19. Common Misconceptions

- **"Bigger batches are always faster."** Large batches can boost throughput while increasing latency, memory, and tail delay.
- **"One UDP syscall batch creates one datagram."** `sendmmsg()` sends multiple separate datagrams in one syscall.
- **"writev() creates multiple TCP messages."** It gathers multiple memory regions into a byte stream; the application still needs framing.
- **"TCP_NODELAY disables all buffering."** It disables Nagle; application, kernel, TLS, and NIC buffers can still exist.
- **"Larger UDP datagrams are always more efficient."** Oversized datagrams can undergo IP fragmentation or be dropped.
- **"send() returning means the peer received it."** The return value is not an acknowledgment from the peer or application.
- **"High throughput proves the application is faster."** Goodput and latency percentiles can degrade even as throughput rises.
- **"Host packet captures always show exact wire packets."** Offloads can make packet shapes at the capture point differ from the physical link.
- **"Flush timeout can reset after each record."** Continuous resets can make the first record wait longer than intended max-wait.
- **"Unbounded queues keep batchers from losing data."** They can exhaust process RAM; use quotas and backpressure.

## 20. Key Takeaways

Small packets and frequent socket calls can drive up syscall rate, packet rate, header overhead, and CPU. Batching reduces per-record cost at the expense of queuing delay. For TCP, coalescing bytes or using gather writes does not change its byte-stream nature; framing and partial-write handling remain required. Nagle, Delayed ACK, `TCP_NODELAY`, and `TCP_CORK` affect when small segments are emitted. For UDP, packing multiple records into one datagram differs from syscall batching like `sendmmsg()`; datagrams must still fit within Path MTU to prevent fragmentation.

Define batch policies using max-items, max-bytes, and max-wait, bound queues, and apply backpressure. Evaluate with goodput, p50/p95/p99 latency, packets/s, syscalls/s, CPU, queue age, retransmissions, and drops. Tune for the real workload: optimizing throughput must never break the latency budget or let resource usage grow unchecked.
