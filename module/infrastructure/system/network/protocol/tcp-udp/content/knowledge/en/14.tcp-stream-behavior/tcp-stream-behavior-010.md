# TCP Keepalive Differs from Application Heartbeats

A TCP connection can stay in the `ESTABLISHED` state for a long time without exchanging data. If the peer powers off abruptly, loses network connectivity, or disappears behind a NAT, the remaining endpoint can still keep the socket in `ESTABLISHED` because no packet has forced TCP to detect the failure. Two mechanisms commonly used to check connections are **TCP keepalive** and **application heartbeats**.

TCP keepalive operates inside the operating system's TCP stack: after an idle period, the kernel sends probes and waits for the peer TCP stack to reply. An application heartbeat is a message defined by the application itself, such as `PING`/`PONG`, to check the peer at the application layer. Both help detect certain kinds of disconnections, yet they verify different things.

## 1. The two mechanisms operate at different layers

| Criterion | TCP keepalive | Application heartbeat |
| --- | --- | --- |
| Operating layer | TCP inside the kernel/OS | Application protocol and logic |
| Data sent | TCP probe, not a business message | Application messages such as `PING` and `PONG` |
| Who responds? | The peer's TCP stack usually replies with ACK automatically | The peer application process must process and reply |
| Good at detecting | Peer/network path no longer responding at the TCP layer | Application failing to respond to heartbeats per protocol |
| Cannot prove | That the peer application is healthy or able to serve requests | That all downstream dependencies are healthy, unless the heartbeat actively checks them |
| Configuration | `SO_KEEPALIVE` and OS timers | Send interval, timeout, payload, and retry policy designed by the application |

Key distinction: TCP keepalive can receive an ACK from the peer machine's kernel even when the application process on that machine is hung or not reading its socket. An application heartbeat only meaningfully checks application health if the message is processed along the actual execution path you intend to monitor.

## 2. How does TCP keepalive work?

TCP keepalive is an optional mechanism. Applications typically enable it using `SO_KEEPALIVE`. When a connection sees no activity for the configured idle duration, the TCP stack sends a probe to determine whether the peer still responds at the TCP layer.

General flow:

1. A TCP socket is connected and no data is exchanged for the configured time.
2. When the idle timer expires, the kernel sends a keepalive probe.
3. If the peer TCP stack still receives the probe, it normally replies with an ACK.
4. If no reply arrives, the sender waits for the `keepalive interval` and retries.
5. After the configured number of unacknowledged probes, the kernel considers the peer unresponsive and notifies the socket/application of an error.

```mermaid
sequenceDiagram
    participant A as Application A / TCP stack
    participant B as TCP stack B
    Note over A,B: Connection ESTABLISHED but idle
    A->>B: TCP keepalive probe
    B-->>A: TCP ACK
    Note over A,B: Peer still responds at TCP layer
    Note over A,B: If no ACK arrives, A waits interval and probes again
```

A keepalive probe does not carry an application message like an HTTP request or business command. In common TCP implementations, the probe can be an empty segment with a sequence number chosen to elicit an ACK from the peer; it is handled by the TCP stack without the application needing to read a message.

If the connection is actively exchanging data, the idle timer is normally reset by TCP activity. Therefore, keepalive is primarily useful for idle connections. It is not a per-request check mechanism and does not replace timeouts for transmitted data waiting on an ACK.

## 3. TCP keepalive timers

Three parameters are commonly involved:

| Parameter | Meaning |
| --- | --- |
| Idle time (`TCP_KEEPIDLE`) | Duration the connection must be inactive before sending the first probe |
| Probe interval (`TCP_KEEPINTVL`) | Wait interval between probes when no reply has arrived |
| Probe count (`TCP_KEEPCNT`) | Number of unacknowledged probes before TCP concludes the peer is unresponsive |

Illustrative example: idle `60 seconds`, interval `10 seconds`, count `5`. After the connection stays idle for 60 seconds, the kernel starts sending probes; if there is no reply, it keeps retrying at the interval and eventually reports an error once the retry limit is exceeded. Exact error-reporting timing also depends on kernel timer scheduling and how probe counts are accounted for.

Default values vary by operating system and version. Never assume Linux, Windows, macOS, and network appliances use the same idle time, interval, or count. Inspect the actual configuration on the host and socket.

### Enabling keepalive on a socket

In Python, TCP keepalive can be enabled with `SO_KEEPALIVE`:

```python
import socket

sock = socket.create_connection(("service.example", 9000), timeout=5)
sock.setsockopt(socket.SOL_SOCKET, socket.SO_KEEPALIVE, 1)
```

This snippet enables keepalive on the socket. It does not set identical probe intervals across all platforms. To configure custom timers, you must use socket options supported by the operating system.

Example on Linux setting per-socket parameters:

```python
import socket

sock = socket.create_connection(("service.example", 9000), timeout=5)
sock.setsockopt(socket.SOL_SOCKET, socket.SO_KEEPALIVE, 1)
sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_KEEPIDLE, 60)
sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_KEEPINTVL, 10)
sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_KEEPCNT, 5)
```

The constants `TCP_KEEPIDLE`, `TCP_KEEPINTVL`, and `TCP_KEEPCNT` in the example are common options on Linux; availability and option names can differ on other platforms. Check OS documentation before using them in cross-platform applications.

## 4. How does an application heartbeat work?

An application heartbeat is a message belonging to the application protocol. One side periodically sends `PING` or an equivalent message; the peer must process the message and reply with `PONG` or a corresponding meaningful response.

A typical cycle has these steps:

1. The application sends a heartbeat carrying an ID or timestamp.
2. The peer receives and processes the heartbeat in application logic.
3. The peer sends back a response containing the matching ID.
4. The sender measures the response time and resets its deadline.
5. If the timeout expires without a valid reply, the application marks the peer as suspect/unhealthy and applies its retry, reconnect, or failover policy.

```mermaid
sequenceDiagram
    participant A as Application A
    participant B as Application B
    A->>B: PING id=42
    Note over B: Application receives and processes PING
    B-->>A: PONG id=42
    Note over A: Confirm heartbeat and set new deadline
    A->>B: PING id=43
    B--xA: No PONG before deadline
    Note over A: Mark peer as suspect unresponsive
```

A heartbeat can verify the processing ability of part of an application, depending on how the handler is designed. If heartbeats are answered by a separate thread while the main request-processing workers are deadlocked, heartbeats still succeed even though the business service is down. To check deeper health, heartbeats must pass through the components being monitored, such as the event loop, work queues, or critical dependencies.

### Heartbeat message example

A text protocol might define:

```json
{"type":"ping","id":"42","sent_at":"2026-12-11T10:00:00Z"}
{"type":"pong","id":"42"}
```

This is only a format example. A real protocol must specify TCP framing, encoding, unique IDs, timeouts, handling of duplicate heartbeats, and how to respond when the peer is busy.

## 5. How do heartbeats differ from TCP keepalive?

Both mechanisms can coexist on the same TCP socket:

| Scenario | TCP keepalive | Application heartbeat |
| --- | --- | --- |
| Peer machine powers off or link breaks | Can detect after unacknowledged probes | Can detect when PING receives no PONG |
| Peer kernel runs yet application hangs | May still receive successful ACKs | Can time out if heartbeat handler hangs with the app |
| Application stops serving requests while heartbeat handler still runs | Still succeeds | Also succeeds; requires deeper health checks |
| Idle connection through NAT/firewall | Probes may preserve mapping state if device allows | Periodic messages also generate traffic and may preserve mapping |
| Need to measure business processing time | Unsuitable | Can work if heartbeat traverses the target processing path |
| Need to check an idle TCP connection | Suitable | Usable, though adds extra protocol logic |

TCP keepalive answers a question close to: "Is the TCP peer still responding on this connection path?" An application heartbeat answers a question defined by the application, such as: "Is the service still receiving and processing protocol ping messages?"

## 6. Keepalive is not ICMP ping, persist probes, or TCP_USER_TIMEOUT

The mechanisms below have similar names or goals, but differ in function:

| Mechanism | Purpose |
| --- | --- |
| ICMP Echo (`ping`) | Checks ICMP reachability of an IP address; does not directly test TCP sockets or applications |
| TCP keepalive | Checks whether the peer still responds at the TCP layer on an idle connection |
| Application heartbeat | Checks responsiveness according to application protocol and logic |
| Zero-window/persist probe | Checks when a receiver advertising a zero TCP window allows the sender to resume sending |
| `TCP_USER_TIMEOUT` | Limits how long sent-but-unACKed data or zero-window-blocked data can persist before closing the connection; not an idle peer probe |

Do not treat these mechanisms as interchangeable. For instance, successful ICMP ping does not prove a TCP port is listening; a successful TCP keepalive ACK does not prove the application process is handling requests; and a successful application heartbeat does not necessarily prove all backend dependencies are healthy.

## 7. Choosing heartbeat intervals and timeouts

Heartbeat frequency is a trade-off between failure-detection speed and traffic/resource cost. Sending too often creates unnecessary load; sending too rarely slows down failure detection.

When designing, specify:

- **Interval:** time between two heartbeats during normal connection operation.
- **Response timeout:** maximum wait time for a PONG to a specific heartbeat.
- **Miss threshold:** number of consecutive missed replies before marking a peer unhealthy.
- **Jitter:** intentional randomization between sends so many clients do not generate synchronized load spikes.
- **Reconnect/backoff:** how to retry connecting after failure detection, avoiding reconnect storms.
- **Clock/deadline:** use a monotonic clock to measure wait durations so system clock adjustments do not skew timeouts.

Illustrative example: send a heartbeat every 20 seconds, wait up to 5 seconds for PONG, and mark the peer suspect after 3 consecutive missed replies. This is not a universal default for every application. Tune according to RTT, processing latency, SLAs, and false-positive costs.

A timeout does not prove the peer is definitely dead. It only shows the application did not receive a reply within the configured deadline. The network might be temporarily slow, the server overloaded, or a response lost. Distributed systems commonly use a "suspect" state before evicting a node from a cluster to avoid prematurely dropping a merely slow peer.

## 8. NAT, firewalls, and idle connections

Stateful NATs and firewalls can purge connection state if they see no traffic within an idle timeout. When the application resumes sending data after a long pause, packets may be dropped because the mapping or state expired, even though both endpoints still display the local socket as `ESTABLISHED`.

TCP keepalive or application heartbeats can generate periodic traffic to keep state alive, provided the send interval is shorter than the middlebox idle timeout and the device permits that traffic. However:

- Idle timeouts vary across NATs, firewalls, load balancers, and network providers.
- Some devices do not count keepalive probes as state-refreshing traffic or apply custom filtering policies.
- Overly frequent heartbeats increase traffic and drain battery on mobile devices.
- Do not rely on keepalive as a substitute for reconnect/resilience logic; connections can still be reset when routes or devices change.

When designing, pick intervals based on actual path timeouts and still handle socket errors, EOF, RST, or application timeouts.

## 9. Failure detection and post-timeout handling

When keepalive fails, the kernel typically reports an error to the application on the next I/O operation or via socket notification mechanisms. When an application heartbeat fails, application logic itself decides the next step.

A cautious handling sequence:

1. Record the timestamp of the last successful heartbeat and the ID of the pending heartbeat.
2. On timeout, transition the peer to a `suspect` state rather than immediately declaring the peer dead.
3. Optionally retry under a bounded policy and inspect additional connection state.
4. If failures continue, stop sending new requests over that connection and reconnect using exponential backoff with jitter.
5. If a business request was in flight, determine whether the peer already processed it before resending; use request IDs or idempotency keys if duplicate operations must be avoided.
6. Log the cause, timeout, RTT, socket error, and endpoint to aid diagnostics.

Do not treat a successful reconnect as proof that the previous request was not processed. The connection may have dropped after the server executed the business logic but before the client received the response.

## 10. Observing TCP keepalive and heartbeats during diagnostics

On Linux, `ss` can display sockets and several TCP timers:

```bash
# View TCP connections and timers
ss -tino

# View connected sockets along with owning processes
ss -tnp

# Capture traffic of the connection under inspection
sudo tcpdump -nn -i any 'tcp port 9000' -w keepalive-check.pcap
```

In Wireshark, filter by stream and inspect packets while the connection is idle:

```text
# Select a TCP stream
tcp.stream eq 0

# View ACK-only packets; usually needs sequence number inspection alongside
tcp.len == 0 && tcp.flags.ack == 1
```

Not every ACK-only segment is a keepalive probe. Inspect sequence numbers, the idle gap preceding the packet, peer replies, and socket configuration. Some Wireshark versions may label packets `TCP Keep-Alive` or `TCP Keep-Alive ACK`; these labels are tool heuristics based on packet characteristics.

For application heartbeats, packet captures can show `PING`/`PONG` payloads if unencrypted. When TLS is used, heartbeat payloads are encrypted; you will need application logs or telemetry to see IDs, send times, and response times.

## 11. Common symptoms

| Symptom | Possibility | Investigation direction |
| --- | --- | --- |
| TCP keepalive ACK succeeds yet requests get no response | Peer kernel is alive, but application or workers are not processing requests | Application logs, threads/event loop, queues, and dependencies |
| Keepalive probes receive no ACK | Peer, route, NAT, or firewall is unresponsive | Dual-sided captures, socket errors, and network state |
| Heartbeat times out while socket remains `ESTABLISHED` | TCP has not detected a fault; application did not receive PONG on time | RTT, server load, event loop, heartbeat handler, and timeout policy |
| Heartbeat succeeds yet business requests hang | Heartbeat handler does not traverse the same processing path or dependencies | Design deeper health checks and trace real requests |
| Idle connections drop after a fixed duration | NAT/firewall/load balancer enforces an idle timeout | Compare idle time, device policy, and keepalive interval |
| Many clients reconnect simultaneously | Synchronized timeouts or reconnect storm | Add jitter, exponential backoff, and reconnect rate limits |

## 12. Key takeaways

- TCP keepalive is a TCP-layer probe managed by the kernel; an application heartbeat is an application-defined message.
- Keepalive usually begins only after an idle period; probes are ACKed by the peer TCP stack without the application processing a message.
- Keepalive can detect some half-open connections, yet does not prove the peer application is healthy.
- Application heartbeats can verify application-layer processing if the handler traverses the components being monitored.
- `SO_KEEPALIVE` enables the feature; idle time, interval, and probe count depend on the operating system and configuration.
- ICMP ping, TCP keepalive, zero-window probes, and `TCP_USER_TIMEOUT` solve different problems.
- Keepalives/heartbeats can help maintain NAT/firewall mappings, yet do not replace reconnects and error handling.
- A timeout only indicates no reply arrived within the deadline; weigh latency, load, and false positives before evicting a peer.
- During diagnosis, combine socket timers, packet captures, heartbeat logs, RTT, and application state.
