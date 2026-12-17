# Write Queues, Backpressure, and Slow Receivers

When an application sends data over TCP, a successful `send()` call does not mean all data has arrived or been processed by the peer application. Bytes may be sitting in the application's queue, the kernel's send buffer, or the peer's receive buffer. If the receiver reads slowly, buffers gradually fill; the sender eventually has to wait, write partially, or pause generating more data.

That is **backpressure**: a signal or limit causing the data producer to slow down when downstream components cannot keep up. Proper design requires bounding queues, handling partial writes, and explicitly deciding on overload whether to wait, reject, drop, or coalesce data. Simply continuing to append bytes to a queue lets a slow peer drive memory usage until the process or host runs out of resources.

## 1. Three queues to distinguish

A TCP connection typically involves buffering across different layers:

| Location | Contents | Who manages it? | What happens when full? |
| --- | --- | --- | --- |
| Application output queue | Messages created but not yet fully written to the socket by the app | Application | Application must stop generating more, wait, reject, or drop data by policy |
| TCP send buffer | Bytes handed to the kernel by the app but not yet fully acknowledged/freed by TCP | Kernel | `send()` may block, or non-blocking `send()` returns `EAGAIN`; writable readiness drops |
| Peer TCP receive buffer | Bytes arrived at the peer's TCP stack but not yet read by the peer application | Receiving kernel | Receive window shrinks or hits 0, causing the sender to slow or stop sending new data |

These queues are related, yet they are not a single buffer. An application can hold megabytes in its output queue even when the kernel send buffer is not full. Conversely, the kernel may have accepted many bytes from the application while the peer has not read them yet.

```mermaid
flowchart LR
    A[Producer / application] --> B[Application output queue]
    B -->|send / partial write| C[TCP send buffer]
    C --> D[Network]
    D --> E[Peer TCP receive buffer]
    E --> F[Peer application reads data]
    F -. reads slowly .-> E
    E -. receive window shrinks .-> D
    D -. TCP backpressure .-> C
```

## 2. Why does a slow receiver make the sender wait?

TCP has flow control so a receiver does not overflow its receive buffer. The receiver advertises a **receive window (rwnd)** in the TCP header to tell the sender how many bytes it can still send without exceeding what the receiver is ready to accept.

If the peer application reads slowly, the receive buffer accumulates data. The peer kernel advertises a shrinking window. When the buffer fills, the peer can advertise a zero window (`rwnd = 0`). The sender must stop transmitting new data until it receives a window update indicating the receiver has space again. TCP includes a persist mechanism to probe when the window is zero and prevent both ends from waiting forever if a window update is lost.

This creates backpressure at the TCP layer, yet it does not necessarily stop the producer immediately. Data can still be appended to the application output queue before the kernel send buffer fills and the receive window reflects the peer's slowdown.

## 3. Flow control vs. congestion control

Both mechanisms can limit how much data a sender puts on the network, but they protect different things:

| Mechanism | Protects | Primary signal/limit |
| --- | --- | --- |
| Flow control | Peer's receive buffer | Receive window (`rwnd`) advertised by the receiver |
| Congestion control | Network and routers along the path | Congestion window (`cwnd`), loss/ECN, and path estimation |

In TCP, outstanding data is typically bounded by the smaller of `rwnd` and `cwnd` (along with other sender limits). A slow-reading receiver lowers `rwnd`; a congested network lowers `cwnd`. Both can occur at the same time.

Increasing the send buffer does not make the receiver read faster, nor does it increase network capacity. It only lets the kernel hold more bytes before the application feels backpressure; if increased unchecked, memory stays occupied longer and wait times can lengthen.

## 4. Partial writes and writable readiness

With TCP, `send()` may accept only part of a buffer. For example, the application asks to send 8,000 bytes and the call returns `2,500`; the remaining 5,500 bytes are still the application's responsibility.

In blocking mode, `send()` may block when the send buffer has no space left. In non-blocking mode, it can return the partially written byte count; if zero bytes can currently be written, the API typically reports `EAGAIN`/`EWOULDBLOCK`.

The event loop must retain the unsent portion in the output queue and register writable interest while data remains. When the socket reports writable, the application calls `send()` again and removes only the exact number of bytes accepted by the API.

```text
output = [A B C D E F G H]

send(output) -> 3 bytes accepted
queue after write: [D E F G H]

send(remaining) -> EAGAIN
keep [D E F G H] in queue and wait for writable event

next writable event:
send(remaining) -> 5 bytes accepted
queue becomes empty
```

Writable readiness does not guarantee the entire queue can be written at once. It only signals that the socket is likely able to accept some data at the moment of inspection. The event loop must continue handling partial writes and may encounter `EAGAIN` again.

## 5. Do not register writable when there is nothing to send

Many TCP sockets are writable almost all the time whenever the send buffer has room. If the event loop always registers `EVENT_WRITE`, the selector can keep waking the application even when the output queue is empty, causing a busy loop and burning CPU.

Common rules:

- Empty output queue: monitor only `EVENT_READ` (and other required events).
- Non-empty output queue: monitor `EVENT_WRITE` to flush the remainder.
- Queue drained: remove `EVENT_WRITE` until new data arrives.
- Encounter `EAGAIN`: keep the queue and wait for the next writable event.

If a connection both reads and writes, the event mask must preserve both interests as needed. Pausing reads due to an oversized output queue must also coordinate with selector registration state.

## 6. Bounding the application queue with high/low watermarks

An output queue must not grow unboundedly. Applications typically configure two thresholds:

- **High watermark:** when the queue reaches this threshold, pause the producer or temporarily stop reading new requests from the peer.
- **Low watermark:** when the queue drops below this threshold, allow the producer to resume or re-enable reading.

For example, the high watermark is 1 MiB and the low watermark is 512 KiB. When the queue exceeds 1 MiB, the server stops accepting more work for that connection. After draining below 512 KiB, the server resumes reading/accepting work.

The gap between the two thresholds creates hysteresis, preventing rapid toggling when the queue fluctuates around a single value.

```mermaid
stateDiagram-v2
    [*] --> Normal
    Normal --> Paused: queue >= high watermark
    Paused --> Normal: queue <= low watermark
    Normal: Producer / read interest enabled
    Paused: Pause producer or socket reads
```

Watermarks are an application policy, not a TCP option. They regulate the rate of new work generation before memory grows excessively.

## 7. Bounded queues and overload policies

High/low watermarks help throttle, yet the application still needs a hard limit. If producers cannot pause or the queue keeps rising due to concurrent requests, define what happens when the limit is hit.

| Policy | Behavior | Suitable for |
| --- | --- | --- |
| Block producer | Producer waits for queue space | Internal pipelines that can propagate backpressure upstream |
| Reject | Return an error or refuse new work | APIs that can signal overload for clients to retry later |
| Drop newest | Discard incoming message when queue is full | Auxiliary data that cannot be held longer |
| Drop oldest | Discard old data to keep new data | Latest-wins telemetry/state updates |
| Coalesce | Merge multiple updates into the newest state | Frequent state updates such as position or progress |
| Disconnect slow peer | Close connections exceeding limits or deadlines | Peers holding resources too long or no longer meeting SLAs |

No single policy fits every data type. Never arbitrarily drop bytes already belonging to an in-progress TCP stream, as doing so breaks message framing and protocol content. If data must be dropped, remove complete messages from the application queue before serialization/transmission, or close the connection under a clear rule.

## 8. Calculating memory limits by connection count

A per-connection queue limit can still produce high aggregate memory if a server handles thousands of connections. Calculate both per-connection limits and a process-wide budget.

Example:

- 2,000 active connections.
- Each connection is allowed up to 256 KiB in its output queue.
- Theoretical aggregate if all fill simultaneously: `2,000 × 256 KiB = 500 MiB`.

This accounts only for the application output queue; it excludes kernel socket buffers, object overhead, input buffers, TLS buffers, and business state. Therefore, practical limits must stay below the service's memory budget and include a global cap.

A sound design typically includes:

1. Per-connection high/low watermarks.
2. Per-connection hard queue limit.
3. Global queued-bytes limit.
4. Limits on pending message count and maximum message size.
5. Timeouts on queue age or lack of peer progress.

## 9. Event loop example managing an output queue

The Python example below illustrates core principles for a connection registered with `selectors`: keeping an output queue, writing partially, waiting for writable readiness, and enabling `EVENT_WRITE` only when bytes remain to be sent. Listener management, framing, and cleanup are omitted to focus on backpressure.

```python
import selectors
import socket

selector = selectors.DefaultSelector()
HIGH_WATER = 1 * 1024 * 1024
LOW_WATER = 512 * 1024
MAX_QUEUE = 2 * 1024 * 1024

class Client:
    def __init__(self, sock):
        self.sock = sock
        self.outgoing = bytearray()
        self.read_paused = False
        self.registered = False

def update_interest(client):
    events = 0
    if not client.read_paused:
        events |= selectors.EVENT_READ
    if client.outgoing:
        events |= selectors.EVENT_WRITE

    if events and client.registered:
        selector.modify(client.sock, events, data=client)
    elif events:
        selector.register(client.sock, events, data=client)
        client.registered = True
    elif client.registered:
        selector.unregister(client.sock)
        client.registered = False

def register_client(sock):
    client = Client(sock)
    selector.register(sock, selectors.EVENT_READ, data=client)
    client.registered = True
    return client

def queue_bytes(client, payload):
    if len(client.outgoing) + len(payload) > MAX_QUEUE:
        raise BufferError("connection output queue is full")

    client.outgoing.extend(payload)
    if len(client.outgoing) >= HIGH_WATER:
        client.read_paused = True
    update_interest(client)

def on_writable(client):
    if not client.outgoing:
        update_interest(client)
        return

    try:
        sent = client.sock.send(client.outgoing)
    except BlockingIOError:
        return  # Keep queue, wait for next writable event.

    if sent <= 0:
        raise ConnectionError("socket closed while sending")

    del client.outgoing[:sent]

    if client.read_paused and len(client.outgoing) <= LOW_WATER:
        client.read_paused = False

    update_interest(client)
```

This illustrative snippet needs integration into a full event loop: sockets must be non-blocking, `register_client()` performs initial registration, and `OSError` must be handled to unregister/close connections. `update_interest()` tracks registration state so it can temporarily unregister when both read and write are paused, then re-register when the queue gets data or reading resumes. `queue_bytes()` demonstrates a hard limit by rejecting excess data; callers must catch `BufferError` and apply an overload policy.

An event handler typically calls `on_writable()` on `EVENT_WRITE`, and calls `queue_bytes()` after processing a request requiring a response. Once the output queue drops below the low watermark, the server can re-enable reading and continue handling new requests.

## 10. Slow receivers and zero window

When the peer application stops reading the socket, the receive buffer gradually fills. The receiver advertises smaller receive windows and may eventually advertise a zero window. The sender cannot transmit new bytes beyond the flow-control limit.

In Wireshark, common indicators include:

- TCP Window Size Value shrinking steadily.
- Window Size equal to 0, or Wireshark labeling `TCP ZeroWindow`.
- Subsequent `TCP ZeroWindowProbe` or `TCP ZeroWindowProbeAck` packets as the sender checks the window.
- When the peer application reads data, the receiver sends a window update with a value greater than 0.

A zero window indicates the receiver has no room for more bytes at that moment; it does not by itself prove network congestion. Inspect whether the peer application is hung, slow, blocked on other work, or failing to read from the socket.

## 11. Why increasing socket buffers is not a complete fix

Increasing `SO_SNDBUF` or `SO_RCVBUF` can absorb larger data bursts, yet it does not increase the receiver's sustained processing rate. If production rate exceeds consumption rate over an extended period, any finite buffer eventually fills up.

For instance, a producer generates 10 MiB/s while the peer reads only 4 MiB/s. The 6 MiB/s gap keeps accumulating. Adding 60 MiB of buffer only delays hitting the limit by roughly 10 seconds; backpressure still happens afterward.

Sustainable solutions typically include:

- Slowing down the producer or throttling request reads.
- Scaling receiver processing capacity if the bottleneck is in the application.
- Using bounded queues and overload policies.
- Coalescing/dropping replaceable messages if semantics permit.
- Bounding data retention times and disconnecting slow peers when necessary.

## 12. Backpressure in UDP vs. TCP

UDP has no receive window, transport ACK, or end-to-end flow control equivalent to TCP. If a receiver reads a UDP socket slowly, the kernel receive queue can fill and incoming datagrams get dropped. Senders do not automatically know the receiver is overloaded unless the application protocol provides explicit feedback or telemetry.

UDP applications must manage on their own:

- Send rate limiting (pacing/rate limits).
- Queue sizing and drop/coalesce policies.
- Feedback from receivers if rate adaptation is needed.
- Appropriate congestion control when sending over shared networks.
- Tracking datagram drops, queue overflows, and missed deadlines.

For UDP state updates, dropping stale entries and retaining the newest state can make sense. For telemetry requiring completeness, applications can batch and acknowledge in batches. For critical data, a bounded ACK/retry protocol with congestion responsiveness is needed.

## 13. Observing queues and backpressure

To pinpoint whether a bottleneck lies at the producer, socket, or receiver, combine application metrics with OS tools and packet captures.

**Application metrics to record:**

- Bytes and messages in the output queue per connection.
- Longest queue duration and age of the oldest queued message.
- Counts of hitting the high watermark, hard limit, and rejected/dropped/coalesced requests.
- Counts of partial `send()` calls or `EAGAIN` returns.
- Time from enqueuing a message to completing transmission.
- Number of connections with non-reading or stalled peers.

On Linux:

```bash
# View TCP sockets and owning processes
ss -tnp

# View TCP timers and socket details
ss -tino

# Capture traffic for a connection by port
sudo tcpdump -nn -i any 'tcp port 9000' -w slow-receiver.pcap
```

Useful Wireshark filters:

```text
# Zero window from receiver
tcp.analysis.zero_window

# Window update
tcp.analysis.window_update

# TCP retransmissions
tcp.analysis.retransmission

# A specific TCP stream
tcp.stream eq 0
```

Filter names depend on the Wireshark version. You can select a packet and inspect the TCP Window Size Value in the TCP header. To confirm whether an application is actually reading the socket, packet captures alone are insufficient; inspect logs, thread/event loop behavior, CPU profiles, and syscall tracing on the peer.

## 14. Symptoms and remediation guide

| Symptom | Possible cause | Remediation |
| --- | --- | --- |
| Application output queue grows continuously | Producer faster than sender/peer; unbounded queue | Set hard caps, high/low watermarks, and overload policies |
| `send()` frequently partial or returns `EAGAIN` | Kernel send buffer full or peer/network slow | Wait for writable, keep remainder, and check rwnd/cwnd |
| Receiver advertises zero window | Peer application not reading or receive buffer full | Check read loop, worker pool, and request handling on the peer |
| TCP retransmissions rise while receive window is large | Likely network congestion or packet loss along path | Check RTT, loss, ECN, routing, and congestion control |
| High CPU with no data to send | Event loop always registers writable | Enable writable interest only when the output queue is non-empty |
| Memory grows with slow connection count | Unbounded queues or missing global cap | Enforce per-connection limits and total queued-bytes caps |
| Client times out even though server sent | Data stuck in buffers or delayed ACK/response | Distinguish TCP ACK from application response; measure queue and processing times |
| UDP receiver drops datagrams | Receive queue full or app reading too slowly | Track drop counters, reduce rate, pace sends, and coalesce |

## 15. Key points to remember

- Separate the application output queue, TCP send buffer, and TCP receive buffer; they live at different layers.
- Slow-reading receivers shrink the receive window; zero window halts new sender bytes until a window update arrives.
- Flow control protects the receiver; congestion control protects the network.
- TCP `send()` can write partially; retain remaining bytes and delete only the exact count accepted.
- Non-blocking `EAGAIN` is a signal to wait for writable readiness, not a reason to busy-loop.
- Register writable interest only while data remains in the output queue.
- Use high/low watermarks, per-connection hard limits, and global memory caps.
- Pick block, reject, drop, coalesce, or disconnect based on message semantics; never arbitrarily discard bytes mid-TCP stream.
- Increasing socket buffers only absorbs bursts; it does not fix a producer that outpaces its consumer long-term.
- UDP lacks end-to-end flow control; applications must self-regulate, signal overload, and monitor datagram drops.
- Combine queue metrics, `ss`, Wireshark, and peer logs to locate where backpressure starts.
