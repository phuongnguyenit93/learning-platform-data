# Comparing TCP, Raw UDP, and QUIC Requirements for a Scenario

TCP, UDP, and QUIC can all carry application data over IP networks, yet they provide very different guarantees and costs. TCP delivers a reliable, ordered byte stream. UDP transfers individual datagrams without built-in delivery guarantees, ordering, or deduplication. QUIC runs over UDP while implementing its own acknowledgments, retransmission, flow control, congestion control, TLS 1.3 security, and multiple independent streams.

This hands-on lab places all three options into the same scenario: a mobile collaboration application with control, messaging, and state-update data flows. Users may switch between Wi-Fi and cellular networks while a session is active. The team needs to select a transport that meets requirements for reliability, latency, multiplexing, and session continuity when network paths change.

The goal is not to find a protocol that is "fastest" in every situation. You will generate workloads, measure consistent metrics, inspect packets, and make a decision grounded in application requirements.

## 1. Scenario and Requirements

A real-time collaboration application has three types of data:

1. **Session control:** login, joining rooms, permission changes, and action confirmations. Data must be reliable, ordered per session, and never silently lost.
2. **Messages and small files:** require reliable delivery. Many independent exchanges occur concurrently.
3. **Live state:** cursor positions, presence status, or continuously updated telemetry. An older sample can be dropped once a newer sample arrives; low latency matters more than replaying stale samples.

The device can roam from Wi-Fi to cellular. Users do not want to log in again or restart their entire session just because an IP address or network path changed.

### Technical Requirements

| Requirement | Priority | Verification Method |
|---|---|---|
| Reliable control and messaging | Mandatory | No loss of application-acknowledged messages |
| Multiple independent streams | High | Packet loss on one stream does not block data on other streams at transport |
| Low interactive latency | High | Measure p50/p95/p99 and time to first byte |
| Roaming mid-session | High | Evaluate connection continuity after path/IP changes |
| State data can drop stale samples | Mandatory | Prevent queueing and replaying outdated state |
| Congestion control | Mandatory on shared networks | Sender adapts when loss or RTT rises |
| Peer security and authentication | Mandatory | Encryption and endpoint identity verification |

## 2. What Do the Three Transport Choices Provide?

### TCP: Reliable, Ordered Byte Stream

TCP provides a bidirectional byte stream. It acknowledges data, retransmits as needed, reorders bytes, and uses flow control and congestion control. Applications do not receive natural message boundaries: one `send()` does not necessarily correspond to one `recv()`.

Pros:

- Built-in transport reliability and byte ordering.
- Widely supported by operating systems, firewalls, load balancers, and libraries.
- Ubiquitous TLS ecosystem for protecting application data.
- Well-suited for APIs, file transfers, database protocols, and many client-server services.

Scenario-relevant limitations:

- If a segment is lost, subsequent bytes in the same TCP stream are withheld from the application until the gap is recovered. This is TCP-level head-of-line blocking.
- When multiplexing multiple requests over one TCP connection, the application or upper protocol must handle multiplexing. With HTTP/2, multiple streams share a single TCP connection, so TCP packet loss can stall all streams sharing that connection.
- Traditional TCP connections are bound to the two endpoints' IP/port tuples. When a device changes IP or network path, the connection typically must be re-established; the application must reconnect and restore session state.

### Raw UDP: Lightweight Datagrams

UDP preserves datagram boundaries: one send corresponds to one UDP datagram, provided the datagram arrives intact. UDP does not establish connections automatically, acknowledge delivery, retransmit, reorder, or deduplicate for the application.

Pros:

- Small transport header and simple datagram send/receive semantics.
- The application can decide to discard stale data, process out-of-order arrivals, or send only the latest sample.
- No transport-level retransmission forces stale data to be resent automatically.
- Well-suited for DNS, telemetry, real-time voice/video, and custom application protocols.

Limitations:

- If reliability is needed, the application must design ACKs, sequence numbers, timeouts, retries, deduplication, and reorder handling itself.
- If security is needed, the application requires an appropriate security protocol.
- UDP provides no built-in congestion control. Applications running over the Internet must pace traffic and react to congestion; sending unboundedly at a fixed rate can harm the network and competing flows.
- Large datagrams may undergo IP fragmentation or be dropped if they exceed PMTU; avoid unnecessarily large UDP payloads.

### QUIC: Reliable Transport Over UDP

QUIC is a transport protocol layered on UDP. It adds mechanisms that raw UDP lacks:

- ACKs and loss detection.
- Retransmission of lost stream data.
- Congestion control.
- Connection-level and stream-level flow control.
- TLS 1.3 integrated into the handshake for authentication and encryption.
- Multiple independent streams within one connection.
- Connection IDs and path validation supporting network path changes.

QUIC does not merely turn UDP into a simple reliable datagram. It defines a complete transport layer on top of UDP. QUIC stream data is ordered within each stream; other streams can continue making progress when one stream suffers packet loss, subject to congestion and connection limits.

QUIC also has the QUIC DATAGRAM extension in supporting implementations, allowing unreliable datagrams alongside reliable streams. Do not assume every library or server supports this extension.

## 3. Pre-Test Comparison Table

| Property | TCP | Raw UDP | QUIC |
|---|---|---|---|
| Data model | Byte stream | Datagram | Independent streams; optional DATAGRAM extension |
| Delivery guarantee | Yes, while connection is active | No | Yes for stream data |
| Ordering | Single byte order for entire stream | No | Per-stream ordering |
| Message boundaries | No | Yes | Streams do not preserve message boundaries; DATAGRAM preserves datagrams |
| ACK/retransmission | Yes | Not at transport | Yes for streams |
| Flow control | Connection-level receive window | Not at transport | Connection and stream flow control |
| Congestion control | Yes | Application-managed | Yes |
| Built-in encryption | No; typically separate TLS | No | Integrated TLS 1.3 |
| Stream multiplexing | Requires upper-layer protocol | Application-designed | Yes |
| Network address changes | Usually requires reconnect | Can send to new peer if app manages mapping | Connection ID and path validation support migration |
| Ecosystem | Very broad | Very broad | Depends on libraries, servers, clients, and middleboxes |

## 4. Setting Up the Lab

Perform tests in an environment you control. Use two machines, two VMs, or two containers that can exchange packets. Record:

- Client/server IP addresses and interfaces.
- Baseline MTU and RTT.
- Operating system versions.
- Versions of `iperf3`, `curl`, and Wireshark/tcpdump.
- Firewall rules and test ports.
- Start and end timestamps for each measurement run.

On Linux, check tools:

~~~bash
iperf3 --version
curl -V
tcpdump --version
~~~

In the `curl -V` output, check whether `Features` includes HTTP/3 support. `curl --http3-only` works only if the `curl` binary was built with an appropriate HTTP/3 backend and the target server supports HTTP/3.

### Selecting a QUIC Endpoint

To test HTTP/3, you need an HTTPS server with HTTP/3/QUIC enabled and a valid TLS certificate. Prefer a team-managed lab endpoint so captures can be collected on both client and server. Document:

- Hostname and UDP port of the HTTP/3 endpoint.
- Certificate and hostname verification details.
- Server and QUIC library versions.
- Whether HTTP/3 is enabled on the same hostname as HTTP/2/HTTP/1.1.

Never use `--insecure` to bypass certificate verification during measurements. If a certificate is invalid, fix the lab configuration before evaluating security.

## 5. Experiment A — Baseline TCP Measurement

`iperf3` creates repeatable TCP workloads. On the server:

~~~bash
iperf3 -s
~~~

On the client, run one TCP stream for 30 seconds:

~~~bash
iperf3 -c <SERVER_IP> -t 30 -P 1
~~~

Run again with multiple parallel streams:

~~~bash
iperf3 -c <SERVER_IP> -t 30 -P 4
~~~

Record sender/receiver throughput, reported retransmissions, CPU, and elapsed time. Multiple parallel `iperf3` streams create multiple TCP connections; they are not the same as multiplexed streams inside a single HTTP/2 or QUIC connection.

### What to Observe

- Did the TCP handshake complete?
- Is throughput steady or fluctuating?
- When loss occurs, how do retransmissions and RTT change?
- Within one TCP connection, how are bytes delivered in order?
- Do multiple connections share bandwidth fairly in the lab environment?

`iperf3` measures transfer capacity for its own workload. Results do not fully represent request/response latency, TLS handshakes, or application logic.

## 6. Experiment B — Raw UDP

Keep using the `iperf3` server from the previous step. On the client, send UDP at a target bitrate:

~~~bash
iperf3 -c <SERVER_IP> -u -b 10M -t 30
~~~

Re-run at lower and higher bitrates within safe lab limits. For instance, compare 2 Mbit/s, 10 Mbit/s, and 20 Mbit/s if the test path has sufficient capacity. Never ramp rates abruptly on shared networks.

Record:

- Requested sender bitrate.
- Measured receiver bitrate.
- Datagram loss and jitter reported by `iperf3`.
- CPU, packet rate, and interface drop counters.

UDP does not retransmit lost datagrams. If the sender requests 10 Mbit/s while the receiver receives only 8 Mbit/s, UDP does not resend the missing portion. The application must decide whether loss is acceptable or build its own recovery.

### Observing Datagram Boundaries

With a UDP send/receive tool, send multiple messages of varying sizes and inspect each individual datagram in a packet capture. A UDP datagram has its length defined in the UDP header; the receiver does not merge two datagrams into a byte stream as TCP does.

If using netcat for a quick check, UDP listening syntax can vary across implementations:

~~~bash
# Example for netcat versions supporting this syntax
nc -u -l 9001

# Client sends one line to the UDP server
echo "sample-datagram" | nc -u <SERVER_IP> 9001
~~~

Netcat does not add sequence numbers, ACKs, retries, or congestion control for the application. Thus, the server printing a line only proves that datagram arrived in that test; it does not prove UDP is reliable.

## 7. Experiment C — Observing QUIC/HTTP/3

QUIC cannot be measured by sending arbitrary UDP bytes to an HTTP/3 port. The client must perform a QUIC handshake and speak a compatible application protocol, such as HTTP/3.

Check if `curl` supports HTTP/3:

~~~bash
curl -V
~~~

If supported, send an HTTP/3-only request to the lab endpoint:

~~~bash
curl --http3-only --verbose https://<QUIC_HOST>/resource
~~~

Use `--http3-only` so it does not silently fall back to HTTP/2 or HTTP/1.1. Confirm in the verbose output that the connection actually used HTTP/3. If the command reports lack of HTTP/3 support, use a `curl` binary built with an HTTP/3 backend or another team-standardized QUIC client.

To compare against the same endpoint when the server also enables HTTP/2:

~~~bash
curl --http2 --verbose https://<QUIC_HOST>/resource
curl --http3-only --verbose https://<QUIC_HOST>/resource
~~~

Keep hostname, content, response size, client, and network conditions identical. Record connection setup time, time to first byte, total time, and negotiated protocol.

### What to Observe

- Did the QUIC handshake complete?
- Was TLS 1.3 negotiated and the certificate verified?
- Which UDP port carried QUIC packets?
- Did fallback occur? With `--http3-only`, the request must fail if HTTP/3 cannot be established.
- How did time to first byte differ from HTTP/2/TCP under identical conditions?
- Under packet loss, do QUIC streams behave differently from a single TCP stream?

Wireshark can recognize QUIC packets, though application payloads are normally encrypted. For deeper inspection, use an appropriate lab client key log or the QUIC implementation's qlog. Never disable TLS just to make packets readable.

## 8. Experiment D — Generating Controlled RTT and Loss

To compare transports, re-run the same workload across multiple conditions:

| Profile | Target RTT | Target Loss | Purpose |
|---|---:|---:|---|
| A — LAN | Low | 0% | Baseline |
| B — WAN | 80 ms | 0% | Observe RTT and handshake overhead |
| C — Light loss | 80 ms | 1% | Observe recovery |
| D — Higher loss | 80 ms | 3% | Observe behavior on unstable networks |
| E — Jitter | 80 ms, 20 ms jitter | 0% | Evaluate latency stability |

These are suggested test profiles, not performance predictions. Apply impairments only inside isolated network namespaces, VMs, or lab links. Never attach `netem` to production interfaces or interfaces carrying live traffic.

If your team already has a network emulator, use it to apply symmetric delay/loss/jitter or document explicitly if impairment is one-way. When using Linux `tc netem`, verify the exact test interface first, record any existing qdisc, and have a restoration plan ready immediately after testing. Attaching a qdisc to the wrong interface impacts all traffic traversing it.

Run each profile at least three times. Alternate protocol order between runs where possible to reduce bias from background load and environmental drift.

## 9. Experiment E — Testing Multiplexing and Head-of-Line Blocking

Design a workload with:

- Stream A downloading a large response.
- Stream B sending repeated small control messages.
- Stream C receiving small chat messages.

With single TCP, an application might logically multiplex message types over one byte stream. If a segment carrying bytes is lost, TCP withholds subsequent bytes from the application until the gap is recovered. This can stall control or chat messages queued behind bulk data.

With HTTP/2, requests are multiplexed into multiple streams at the HTTP layer while still sharing a single TCP connection. TCP packet loss can block delivery across all HTTP/2 streams until the lost bytes are recovered.

With QUIC, HTTP/3 maps requests onto independent QUIC streams. Data loss on Stream A forces Stream A to wait for retransmission, while Stream B or C can continue delivering data unless blocked by congestion, flow control, or other shared limits.

~~~text
TCP / HTTP/2 over one TCP connection
  byte stream: [A][A][A][B][C][A][A]
                    ^
                lost segment
  Data after the gap waits for TCP recovery

QUIC / HTTP/3
  Stream A: [A1] [A2 lost] [A3 awaits recovery]
  Stream B: [B1] [B2] [B3]  can continue
  Stream C: [C1] [C2]      can continue
~~~

QUIC does not eliminate all effects of loss. Streams still share connection-level congestion control; loss can lower the overall send rate. If frames from multiple streams sit inside the same lost packet, all affected streams require recovery. The difference is that byte ordering in one stream does not forcibly block delivery in another independent stream.

### Execution Steps

1. Set up one large response and multiple independent small requests.
2. Run HTTP/2 over TCP with multiple concurrent requests.
3. Run HTTP/3 over QUIC against the same endpoint and equivalent content.
4. Under a loss profile, measure p95/p99 latency of the small requests while the large response is in progress.
5. Compare completion time of the large response and latency of the small requests.
6. Repeat and record concurrency level, loss, RTT, and connection count.

Do not use multiple separate TCP connections to draw conclusions about head-of-line blocking within a single connection. Multiple connections isolate loss across connections and change the question under test.

## 10. Experiment F — Network Path Change Requirement

The final scenario simulates a device roaming from Wi-Fi to cellular while the application is active. In a lab, you can emulate this by changing routes or source addresses between two test networks, or using a mobile device with two interfaces.

Test each separately:

**TCP:** existing connections are typically bound to IP/port tuples. When the source IP changes, the old TCP connection generally cannot continue on the new tuple. The application reconnects, re-authenticates if needed, and restores session state at the application layer.

**Raw UDP:** each datagram is independent, so the app can transmit from the new address. However, the server may treat the new tuple as a different peer; the application must re-authenticate, update session mappings, and handle delayed datagrams from the old path. UDP does not automatically preserve application sessions.

**QUIC:** connection IDs allow QUIC to identify a connection across address/port changes under supported conditions. Endpoints perform path validation before trusting the new path. Migration is not an absolute guarantee: NATs, firewalls, load balancers, network policies, or implementations can block or restrict it.

Record:

- Was creating a new connection required?
- How long was the application interruption?
- Were session and login state preserved?
- Were any packets dropped during path transition?
- Did the server validate the new path?
- Did the application retry pending messages and avoid duplicate processing?

Do not assume QUIC migration works automatically on every network. Test with clients, servers, NATs, and middleboxes representative of your deployment environment.

## 11. Results Recording Table

Complete the table below for each network profile. Do not enter estimates; record actual measurements or `N/A` if unmeasured.

| Metric | TCP | Raw UDP | QUIC |
|---|---:|---:|---:|
| Session setup time | | | |
| Time to first byte | | | |
| Receiver throughput | | | |
| p50 latency | | | |
| p95 latency | | | |
| p99 latency | | | |
| Packet/datagram loss | | | |
| Retransmissions | | | |
| Client/server CPU | | | |
| Memory/queues | | | |
| Recovery time after network switch | | | |
| App session preserved after switch | | | |

Interpretation notes:

- Raw UDP may show low latency in a single datagram test, but you must account for lost messages and the engineering effort the app must build itself.
- TCP can deliver high, steady throughput on healthy networks; retransmissions and stream ordering carry costs when loss hits.
- QUIC has its own processing and transport state costs; performance depends on the library, server, hardware, configuration, and middleboxes.
- Comparing HTTP/2 against HTTP/3 also reflects application and server implementation differences. Hold as many variables constant as possible.

## 12. Selecting a Transport for the Scenario

For the mobile collaboration application described, the appropriate primary choice is **QUIC**, typically via HTTP/3 or an application protocol built over QUIC.

Reasons:

1. Control, messages, and content can run on independent streams.
2. Packet loss on one stream does not force all other streams to wait on a single TCP byte order.
3. QUIC provides reliability, flow control, and congestion control for streams.
4. TLS 1.3 is integrated into the handshake.
5. Connection IDs and path validation support continuing connections when devices change network addresses, provided both endpoints and the network permit it.

Raw UDP fits state streams where stale samples can be dropped when the application prioritizes latency and handles rate control itself. However, using raw UDP for reliable control and messaging would force the team to build complex transport mechanisms from scratch, including congestion control and security. That raises implementation risk.

TCP remains a sensible choice when broad compatibility is paramount, mid-connection migration is unnecessary, and head-of-line blocking does not materially affect the workload. A TCP-based solution can use multiple connections or protocol redesign, while weighing connection costs, session management, and multiplexing trade-offs.

### Decision by Data Type

| Data Type | Recommended Choice | Rationale |
|---|---|---|
| Session control | QUIC reliable stream | Needs reliability, authentication, and ordering |
| Messages / small files | QUIC reliable stream | Many independent exchanges; avoid cross-stream blocking |
| Continuous state, droppable stale samples | QUIC DATAGRAM if supported, or raw UDP with rate control | No need to retransmit outdated data |
| Simple APIs, maximum compatibility | TCP + TLS/HTTP/2 | Ubiquitous ecosystem, straightforward operations |

QUIC is not mandatory for every application. Choose it only when multiplexing, handshake, security, or migration benefits outweigh deployment and operational costs.

## 13. Design Questions to Answer Before Choosing QUIC

- Do both client and server have actively maintained, production-ready QUIC libraries?
- Do load balancers, firewalls, NATs, and the observability stack handle UDP/QUIC properly?
- Do you need HTTP/3 or a custom application protocol over QUIC?
- Is QUIC DATAGRAM required, and do libraries on both ends support that extension?
- Do network policies permit UDP on the required ports?
- How will certificates, TLS versions, key rotation, and logs/qlog be managed?
- Is connection migration enabled and tested against real NATs and middleboxes?
- Is 0-RTT actually needed? Which requests are safe against replay risk?
- Does the system have metrics for handshakes, loss recovery, congestion, stream resets, and migration?

0-RTT in QUIC resumption can reduce initial data latency, but 0-RTT data can be replayed. Use it only for replay-safe operations—typically idempotent or side-effect-free requests. Never enable 0-RTT for all requests merely to save one RTT.

## 14. Common Mistakes in This Lab

| Mistake | Why It Is Wrong | Fix |
|---|---|---|
| Comparing one TCP connection with UDP at a different bitrate | Offered load is not equivalent | Fix payload, duration, rate, and concurrency |
| Claiming UDP is faster because it does not retransmit | It may just be silently dropping data | Record receiver bitrate, loss, and jitter |
| Using multiple TCP connections to claim TCP HOL does not exist | Each connection has an independent sequence space | Test multiple streams inside one TCP connection |
| Hitting an HTTP/3 UDP port with netcat and calling QUIC broken | QUIC requires a valid handshake and frames | Use a compatible HTTP/3 or QUIC client |
| Letting `curl` fall back and reporting results as HTTP/3 | Request may have used HTTP/2 or HTTP/1.1 | Use `--http3-only` and verify verbose output |
| Skipping certificate verification | Results no longer test server authentication | Use valid certificates and matching hostnames |
| Assuming QUIC migration always succeeds | Middleboxes and path validation can block migration | Test on realistic networks and document conditions |
| Sending high UDP bitrates on shared networks | Can congest competing flows | Test only in isolated labs; ramp load gradually |
| Attributing every difference solely to the protocol | Server, runtime, TLS, CPU, and config also matter | Hold environment constant and repeat trials |

## 15. Reporting Lab Results

A concise report should include:

1. Client/server diagram and capture points.
2. Application requirements and transport selection criteria.
3. Tool, server, client, and library versions.
4. Workload configuration: payload, concurrency, duration, RTT, loss, and jitter.
5. Measurement table for TCP, raw UDP, and QUIC.
6. Packet captures or logs proving which protocol was actually used.
7. Observations on retransmissions, datagram loss, HOL blocking, and migration.
8. Transport choice per data type with justification.
9. Experiment limitations and items requiring production verification.

If a feature is unsupported by your tools or endpoints, record `NOT TESTED` instead of guessing results. For example, if a QUIC endpoint does not support connection migration, the lab cannot conclude that QUIC migration failed at the protocol level.

## 16. Key Takeaways

- TCP is a reliable, ordered byte stream; losing one segment can block later bytes in the same stream.
- Raw UDP preserves datagram boundaries but provides no built-in delivery, ordering, deduplication, or congestion control.
- QUIC runs over UDP and adds ACKs, loss recovery, congestion/flow control, TLS 1.3, and multiplexed streams.
- QUIC reliable streams are ordered per stream; loss on one stream does not necessarily stall others, though congestion control remains shared.
- The QUIC DATAGRAM extension can carry unreliable data if supported by the implementation.
- Connection IDs and path validation support migration across address/path changes; middleboxes can still interfere.
- Raw UDP fits workloads where the latest data matters more than stale data, provided the application paces rates and handles security.
- Measure identical workloads, RTT, loss, payload, and concurrency; never infer performance from protocol names alone.
- HTTP/3 requires a real QUIC client/server; verify the protocol via `--http3-only` and packets/logs.
- For the multi-stream mobile collaboration scenario, QUIC is the appropriate primary choice; raw UDP can serve unreliable telemetry, and TCP remains useful where broad compatibility is paramount.

### Self-Check

1. Why is TCP a stream while UDP is datagram-based? What are the consequences for application framing?
2. Which mechanisms must raw UDP add if an application needs reliability and network friendliness?
3. QUIC runs over UDP, so why can't it be treated as raw UDP?
4. How does TCP head-of-line blocking affect multiple HTTP/2 streams on one connection?
5. Which type of blocking do independent QUIC streams reduce, and what limits remain shared?
6. Why is QUIC connection migration helpful for devices switching from Wi-Fi to cellular?
7. Why does migration still require path validation, and why can it fail on some networks?
8. When is UDP/QUIC DATAGRAM more suitable than a reliable stream?
9. Why is `curl --http3-only` better for verifying HTTP/3 than a `curl` command with fallback?
10. For the lab's scenario, state the reasons for choosing QUIC for control/messaging and the option for droppable telemetry.
