# Pre-Production Readiness Review Checklist

A TCP/UDP application working on a developer's laptop does not mean it is ready for production. Real environments bring variable latency, packet loss, NAT/firewalls, slow clients, overloaded servers, flaky dependencies, and process restarts while connections remain active. A pre-production checklist helps engineering teams verify these conditions systematically, from protocol design through monitoring and incident recovery.

TCP provides a reliable, ordered, connection-oriented byte stream. UDP delivers individual datagrams without built-in delivery, ordering, or duplicate-suppression guarantees. These differences directly shape timeouts, retries, framing, resource limits, and how reliability is measured. Applications can use TCP, UDP, or both; every flow needs an explicit purpose, bounds, and observability.

This lesson provides a checklist usable in design reviews, staging sign-offs, and pre-release go/no-go gates. Every item should have verifiable evidence such as configurations, test reports, dashboards, packet captures, runbooks, or game-day results. Mark an item complete only when backed by evidence and an accountable owner.

## Objectives

After this lesson, you will be able to:

- Review TCP/UDP choices against data semantics and service requirements.
- Verify framing, socket lifecycles, timeouts, and error handling.
- Define limits for connections, queues, buffers, file descriptors, and dependencies.
- Evaluate flow control, congestion control, and UDP reliability policies.
- Verify TLS/DTLS/QUIC, authentication, authorization, and key management.
- Validate NAT, firewalls, DNS, IPv4/IPv6, and return paths.
- Establish dashboards, alerts, and packet-capture troubleshooting procedures.
- Prepare capacity tests, graceful shutdown, rollouts, and rollbacks.
- Make go/no-go release decisions backed by concrete criteria and evidence.

## 1. Define the Protocol and Application Contract

Before auditing configurations, document the data flows the application truly requires. Never pick TCP or UDP merely because one looked faster in a trivial benchmark.

### Transport Selection Checklist

- [ ] Every flow is explicitly classified as TCP, UDP, or a QUIC-based protocol.
- [ ] Documentation explains why the chosen transport fits data requirements.
- [ ] It is defined whether data must arrive completely, in order, and be delivered to the application.
- [ ] It is defined whether messages have deadlines or become useless after an age threshold.
- [ ] Behavior for lost, delayed, duplicate, or out-of-order messages is specified.
- [ ] Message size limits and send rates are defined.
- [ ] Which side (client/server) initiates connections or sends datagrams is specified.
- [ ] Protocol versions, ports, bind addresses, and network dependencies are documented.

| Need | Common design direction | Questions to answer |
|---|---|---|
| Complete, ordered data | TCP or reliable QUIC streams | Does the application have proper framing and deadlines? |
| Independent messages with tight deadlines | UDP or QUIC DATAGRAM | Is message loss acceptable? |
| Datagrams requiring security | DTLS or an appropriate UDP security protocol | Who authenticates peers and prevents replays? |
| Modern HTTP with multiple streams | TLS/TCP or HTTP/3 over QUIC | Does the target network permit UDP? |
| Commands needing business confirmation | Either TCP or UDP can work, with application ACKs | Does the ACK confirm processing or just receipt? |

A TCP ACK only confirms byte receipt progress at the transport layer. It does not prove the server parsed the request, wrote to a database, or completed business logic. If the client needs to know the operation outcome, the application protocol must return a response carrying a correlation ID and explicit status.

With UDP, if detecting lost or duplicate messages is required, the application needs sequence/message IDs, timeouts, and a retry or drop policy. Not every UDP workload should retransmit: for real-time audio/video, late data may no longer have value.

### Message Contract

- [ ] Message formats are versioned or have explicit compatibility rules.
- [ ] TCP uses explicit framing: length prefix, escaped delimiters, or fixed-size frames.
- [ ] Parsers handle headers/bodies split across multiple reads and multiple messages within one read.
- [ ] Parsers reject negative lengths, oversized lengths, missing fields, and malformed payloads.
- [ ] UDP validates minimum/maximum datagram sizes before parsing.
- [ ] Message IDs, sequence numbers, and correlation IDs have appropriate uniqueness scopes.
- [ ] Rules for duplicates, replays, out-of-order arrivals, and version mismatches are documented.
- [ ] Client and server agree on encoding, byte order, time units, and field semantics.

TCP is a byte stream, so one `send()` does not correspond to one `recv()`. If the sender writes header and body separately, the receiver might read a partial header, or read the header together with part of the body. Never rely on TCP packet boundaries instead of application-layer framing.

## 2. Socket Lifecycle and Error Handling

Sockets need an explicit lifecycle from creation through teardown. Every error path, timeout, cancellation, and shutdown must release resources.

### TCP Checklist

- [ ] Server binds to the intended address/interface without accidentally exposing all interfaces.
- [ ] Listener has an appropriate backlog and monitoring for queued connections awaiting `accept()`.
- [ ] Accept loop handles transient errors and closed-listener errors.
- [ ] Every connection has a clear owner and a single close policy.
- [ ] EOF from `recv`/`read` is interpreted as the peer closing its send direction.
- [ ] Half-close is handled if the protocol allows one direction to keep sending after the other finishes.
- [ ] Reset, broken pipe, timeout, and peer disconnect errors are categorized.
- [ ] Sockets are never reused after close or after errors leaving state untrustworthy.
- [ ] Connections close cleanly inside `finally`/context managers or equivalent constructs.

### UDP Checklist

- [ ] Socket binds to the intended address and port.
- [ ] Application distinguishes local send errors from unobservable datagram loss on the wire.
- [ ] Receiver handles datagrams independently without assuming arrival order.
- [ ] Datagram size limits and malformed-packet policies are enforced.
- [ ] ICMP or socket errors are handled as supported by the platform.
- [ ] Rules distinguish legitimate peers from unsolicited/unwanted sources.
- [ ] Application does not assume UDP `connect()` runs a handshake or verifies peer liveness.

UDP socket `connect()` typically only sets a default peer for sends and filters incoming source addresses per OS rules. It does not establish a transport connection like TCP and does not prove the peer is listening.

## 3. Timeouts, Deadlines, and Retries

Timeouts must reflect business goals. A single timeout across an entire request is rarely enough because connecting, reading, writing, and waiting on dependencies have distinct characteristics.

### Timeout Checklist

- [ ] Connection establishment timeout is configured.
- [ ] Read timeout and slow-sender handling policy are configured.
- [ ] Write timeout or outbound queue/socket wait limit is configured.
- [ ] End-to-end deadline exists for the full request or business operation.
- [ ] Dependency timeouts fit within the request's remaining deadline.
- [ ] Idle timeouts and max connection lifetimes exist for long-lived connections.
- [ ] Timeouts are centrally configured, observable, and safely adjustable.
- [ ] Timeout tests cover silent peers, trickle senders, and mid-message disconnects.

Distinguish:

| Timing type | What does it bound? | Example bug to avoid |
|---|---|---|
| Connect timeout | Time to establish a TCP connection | Threads hanging indefinitely on connect |
| Read timeout | Time waiting for progress on a single read | Client holding connections open by trickling bytes slowly |
| Write timeout | Time waiting for send progress | Non-reading client filling send queues |
| Request deadline | Total request processing time | Multiple sub-calls each using full long timeouts |
| Idle timeout | Period with no valid activity | Idle sockets leaking resources forever |
| UDP response timeout | Time waiting for an application reply | Client waiting forever for an echo |

A read timeout is usually not an overall deadline. A client can send one byte right before each timeout and keep a connection pinned indefinitely. Use an absolute deadline for the entire message or request when bounding total duration.

### Retry Checklist

- [ ] Only errors classified as transient are retried.
- [ ] Retries are bounded by attempt count and total duration.
- [ ] Exponential backoff and jitter prevent synchronized client retries.
- [ ] Non-idempotent operations are never retried without an idempotency key.
- [ ] Every retry carries a stable request ID so the server recognizes the same operation.
- [ ] A circuit breaker or backoff gate stops calling persistently failing dependencies.
- [ ] Global retry budgets prevent retry storms.
- [ ] Logs distinguish initial attempts from retries.

If a client loses connectivity after sending a command but before receiving the response, the business outcome is indeterminate: the server may not have received it, may have received it without processing, or may have completed it while the response was lost. Never blindly resend side-effecting commands unless the server supports idempotency or status lookup by request ID.

## 4. Flow Control, Congestion Control, and Backpressure

TCP enforces two key bounds: the receive window (`rwnd`) advertised by the receiver to protect its receive buffer, and the congestion window (`cwnd`) maintained by the sender to avoid overloading the network. Outstanding data is generally limited by the smaller of the two windows.

UDP has no built-in receive window or congestion control equivalent to TCP. UDP-sending applications must implement workload-appropriate rate control and congestion response; never assume UDP can send unboundedly without harming the network.

### TCP Checklist

- [ ] Application handles shrinking receive windows and zero-window conditions.
- [ ] Internal queues are bounded and exert backpressure when full.
- [ ] Producers cannot grow queues unboundedly when consumers slow down.
- [ ] Active connections and in-flight requests are capped.
- [ ] Send queues, receive queues, RTT, and retransmissions are measured.
- [ ] Shared locks are never held across network I/O waits.
- [ ] Server drains requests rapidly enough or explicitly pauses/resumes reading per capacity.

### UDP Checklist

- [ ] Sender applies rate limiting or pacing.
- [ ] Incoming datagrams/bytes per unit time are bounded.
- [ ] Queues are bounded with a defined drop policy under receiver overload.
- [ ] Receive queue overflows and kernel drop counters are monitored where supported.
- [ ] Rules exist to signal overload or throttle sending rates.
- [ ] Retries do not amplify load while the receiver is overloaded.
- [ ] Datagrams carry deadlines; stale data is dropped rather than wastedly processed where appropriate.

### Resource Limits

- [ ] Active connections, concurrent requests, and concurrent outbound calls are capped separately.
- [ ] Frame, datagram, buffer, and queue sizes are bounded.
- [ ] File descriptors are capped and usage is monitored.
- [ ] Database pools have finite capacity and acquisition timeouts.
- [ ] CPU-bound work uses bounded pools or semaphores.
- [ ] Per-client, per-tenant, or per-source quotas exist where needed.
- [ ] Load shedding behaves deterministically under overload.

Virtual threads or asynchronous I/O lower waiting overhead, yet they do not create more sockets, file descriptors, heap, CPU, database connections, or bandwidth. Capacity must be enforced where real resources are consumed.

## 5. Transport Security and Peer Identity

TCP and UDP do not encrypt payloads on their own. When data crosses untrusted networks, apply security suited to the transport and application requirements.

### TLS/DTLS/QUIC Checklist

- [ ] TLS is enabled on TCP whenever data or identity requires protection.
- [ ] DTLS or appropriate datagram security is used when UDP requires encryption/authentication.
- [ ] QUIC uses a maintained implementation with TLS 1.3 configured properly.
- [ ] Protocol versions and cipher suites comply with current security policy.
- [ ] Certificate chains are verified up to a trusted root anchor.
- [ ] Hostname/SAN verification is enabled; certificate checks are never bypassed to silence errors.
- [ ] Certificates have issuance, renewal, and revocation workflows.
- [ ] Private keys and PSKs reside in a secret manager or properly protected store.
- [ ] Key rotation and key-compromise response plans exist.
- [ ] mTLS is used when transport-layer client/service authentication is required.
- [ ] Authorization is still enforced separately after authentication.
- [ ] 0-RTT is enabled only for replay-safe operations; non-idempotent operations never use early data.
- [ ] Logs exclude private keys, tokens, session secrets, and sensitive payloads.

A valid certificate proves the peer has an identity accepted by trust policy and possesses the matching private key. It does not automatically grant access to every API. Authorization must still check roles, tenants, scopes, and actions.

### UDP Protection Checklist

- [ ] Server authenticates sources or peer identities per protocol design.
- [ ] Handshakes and new requests are rate-limited.
- [ ] Large responses are never sent to unauthenticated small requests where amplification risks exist.
- [ ] Datagram sizes and structures are bounded.
- [ ] Replay protection or sequence validation is enforced when required by the protocol.
- [ ] Session/peer counts and state lifetimes are bounded.
- [ ] Policies exist for source-address spoofing and anomalous traffic.

## 6. DNS, Addressing, NAT, and Firewalls

A service can pass staging yet fail in production due to differences in DNS, routing, NAT, or firewalls. Verify both forward and return paths.

### DNS and Addressing Checklist

- [ ] Service names resolve accurately in the production environment.
- [ ] TTLs and caching behavior are understood for address changes.
- [ ] Both IPv4 and IPv6 are tested if the service publishes both.
- [ ] Bind addresses match design: loopback, private interface, or public interface.
- [ ] No test/documentation addresses remain in live configurations.
- [ ] Routes and source addresses are verified from the exact host/container/network namespace.
- [ ] DNS failures, stale records, and resolver timeouts are tested.

### NAT/Firewall Checklist

- [ ] Firewalls permit only required protocols and ports.
- [ ] Inbound access is restricted by source where appropriate.
- [ ] SNAT/DNAT and port forwarding are verified bidirectionally.
- [ ] NAT idle timeouts for TCP and UDP are understood.
- [ ] UDP keepalives run on a sensible cadence if mappings must stay alive.
- [ ] Double NAT or CGNAT is checked if the service relies on inbound connectivity.
- [ ] Return paths traverse devices capable of performing reverse translation.
- [ ] Conntrack tables, port pools, and firewall counters are monitored.
- [ ] MTU/path MTU and fragmentation behavior are verified.

NAT does not replace firewalls or application authentication. Having a mapping does not mean arbitrary external sources should be allowed through. For UDP, mappings can expire during idle periods; exact timeouts vary by device and state.

## 7. MTU, Message Sizes, and Fragmentation

Oversized datagrams can trigger IP fragmentation or get dropped if the path does not support their size. Losing a fragment drops the entire datagram when reassembly fails. With TCP, MSS and path MTU affect segment sizes; with UDP, the application must actively size datagrams to fit the path.

- [ ] Application enforces maximum message sizes.
- [ ] TCP parsers validate lengths before allocating buffers.
- [ ] UDP payloads stay within path MTU whenever possible.
- [ ] ICMP Packet Too Big / Fragmentation Needed handling is verified per platform.
- [ ] Large messages do not depend on IP fragmentation where application chunking can be used.
- [ ] Tested across VPNs, tunnels, overlays, and low-MTU paths.
- [ ] PMTUD black holes and abnormal retransmissions are monitored.

No single UDP payload size fits every network. Measure and pick sizes suited to real MTU, encapsulation overhead, and protocol requirements.

## 8. Observability and Diagnostics

A production application must answer: how many connections exist, how many requests are queued, which layer is failing, where latency is climbing, and whether packets traverse the expected path.

### Metrics Checklist

- [ ] Active TCP connections and UDP datagrams/requests per second.
- [ ] Connection attempts, accept failures, and connection rejections.
- [ ] Request rates, success/error rates, and timeout counts.
- [ ] Latency p50, p95, and p99 by endpoint/operation.
- [ ] TCP retransmissions, RTT, resets, and zero-window events where observable.
- [ ] UDP missing responses, sequence gaps, duplicates, and out-of-order counts if sequence IDs exist.
- [ ] Queue depth, queue wait time, and dropped work.
- [ ] File descriptors, socket memory, heap, and CPU.
- [ ] Database pool utilization and dependency latency.
- [ ] DNS lookup latency and failures.
- [ ] TLS handshake failures, certificate expiry, and negotiated protocols.
- [ ] Firewall/conntrack drops and interface error/drop counters.

### Logs and Tracing Checklist

- [ ] Every request carries a correlation ID or trace ID.
- [ ] Logs record protocol, peer identity, endpoint, and outcome without leaking secrets.
- [ ] Errors are classified: connect, read, write, parse, timeout, reset, authentication, dependency.
- [ ] Retries, backoff, circuit breakers, and load shedding are logged.
- [ ] Traces span proxies and dependencies where supported by architecture.
- [ ] Timestamps include timezones and clocks are synchronized across hosts.
- [ ] Sampling and retention suit production load.

### Packet Capture Checklist

- [ ] On-call engineers know how to pick the right interface and capture direction.
- [ ] Narrow capture commands scoped by host/port/protocol are documented.
- [ ] Captures can be taken at both ends or both sides of middleboxes when needed.
- [ ] Capture drops and NIC offloads are accounted for.
- [ ] Procedures exist to secure, share, and delete PCAP files.
- [ ] Responders can recognize TCP handshakes, ACKs, retransmissions, and FIN/RST.
- [ ] Responders can correlate UDP requests/responses by tuple or message ID.
- [ ] Runbooks exist for `tcpdump`, Wireshark, and socket tools such as `ss`.

Example read-only socket inspection commands on Linux:

~~~bash
ss -s
ss -lntup
ss -tin
~~~

Example targeted capture for an endpoint:

~~~bash
sudo tcpdump -ni eth0 -nn -s 0 -w service-check.pcap \
  'host 198.51.100.20 and (tcp port 443 or udp port 443)'
~~~

Replace interface, address, and port with real environment values. Packet captures may hold sensitive data; store them in access-restricted locations under retention policies.

## 9. Capacity, Load Testing, and Failure Testing

Passing a test with a single client tells you nothing about behavior when thousands of clients connect concurrently or a dependency slows down.

### Capacity Checklist

- [ ] Throughput, concurrent connection, and latency SLO targets are defined.
- [ ] Load tests cover normal, peak, and burst traffic profiles.
- [ ] Large numbers of idle connections are tested.
- [ ] Slow senders and slow readers are tested.
- [ ] Maximum-size messages and malformed messages are tested.
- [ ] Full queues, exhausted database pools, and slow dependencies are tested.
- [ ] Connection churn and ephemeral port/file descriptor exhaustion are tested.
- [ ] UDP bursts and receive queue overflows are tested.
- [ ] CPU, memory, sockets, queues, network, and dependencies are monitored throughout tests.
- [ ] Headroom and load-shedding thresholds are established.

### Failure Injection Checklist

- [ ] Packet loss and elevated latency.
- [ ] TCP resets or abrupt peer disconnects.
- [ ] Dropped, duplicated, or reordered UDP requests/responses.
- [ ] Temporary DNS resolution failures.
- [ ] Mid-session NAT mapping expiration.
- [ ] Expired certificates or invalid trust chains in a test environment.
- [ ] Server restarts while connections remain open.
- [ ] Dependency timeouts and post-incident recovery.
- [ ] Synchronized client retries after server recovery.

Failure tests must run in authorized environments with clear scope and duration. Document expected behavior beforehand; without expected outcomes, test results cannot drive release decisions.

## 10. Deployment, Graceful Shutdown, and Rollback

Network applications often hold connections longer than a single request. Rolling deployments can sever active sessions without a drain policy.

### Shutdown Checklist

- [ ] On receiving a shutdown signal, the server stops accepting new connections.
- [ ] Listeners/sockets close to wake blocked `accept()` calls.
- [ ] Existing connections drain within a configured timeout.
- [ ] In-flight requests complete or cancel per deadline.
- [ ] Clients implement reconnect rules with backoff and jitter.
- [ ] UDP servers stop reading new datagrams and process/drain queues per policy.
- [ ] Background tasks and timers stop cleanly.
- [ ] Sockets, file descriptors, and executors are released.
- [ ] Shutdown timeout is bounded; never waits forever.

For TCP, closing the listener does not automatically finish in-flight requests. Active connections and drain policies must be managed explicitly. For UDP, there are no TCP-style connections to drain, yet applications may still have peer sessions, queues, or state requiring cleanup.

### Release Checklist

- [ ] Production configuration is reviewed and versioned.
- [ ] Secrets are injected from a secret manager.
- [ ] Health checks distinguish process liveness from readiness to serve traffic.
- [ ] Readiness succeeds only when essential dependencies are ready per policy.
- [ ] Canary or progressive rollout is configured where supported.
- [ ] Automated rollout halt criteria exist if error rates or latencies breach thresholds.
- [ ] Prior build/configuration is ready for rollback.
- [ ] Protocol/message changes are backward-compatible or have a migration plan.
- [ ] On-call owner and escalation channels are assigned.
- [ ] Runbooks and dashboards have been verified by on-call responders.

## 11. Initial Incident Runbook

Runbooks should help responders isolate the failing layer before changing configuration.

| Symptom | First checks | Evidence to collect |
|---|---|---|
| Clients cannot TCP connect | DNS, route, listener, firewall, SYN/SYN-ACK | Socket state and captures at both ends |
| TCP connects but requests hang | Framing, read/write timeouts, dependencies, zero window | Application traces, queues, and TCP windows |
| TCP retransmissions spike | Loss, congestion, Wi-Fi, path MTU, capture drops | Sequence/ACK, RTT, interface counters |
| UDP clients receive no replies | Server bind, firewall, NAT timeout, request/response path | Message IDs, server logs, bidirectional captures |
| UDP loss spikes under bursts | Receiver queues, CPU, rate, packet sizes | Kernel drop counters, queue depth, app metrics |
| Only specific clients fail | IPv4/IPv6, NAT, source filtering, MTU, DNS cache | Client network context and routes |
| TLS handshake fails | Certificate, hostname, clock, trust store, protocol version | TLS alerts, certificate chain, and logs |
| Failures after idle periods | NAT timeout, idle timeout, keepalives, stale sessions | Conntrack, socket states, and packet captures |

Investigation principles:

1. Record timestamps, client, endpoint, protocol, and correlation IDs.
2. Determine whether failure sits in DNS, routing, transport, security handshake, or application.
3. Inspect socket states and metrics before altering configuration.
4. Capture packets at appropriate points, noting interface and direction.
5. Compare both ends when pinpointing where packets are dropped.
6. Check dependencies and queues for backpressure.
7. Apply scoped mitigations, document changes, and define rollback triggers.
8. Post-incident, add tests or alerts to catch regressions earlier next time.

## 12. Go/No-Go Checklist Table

Use this table during pre-release reviews. The Evidence column must point to real test reports, dashboards, reviewed configs, or runbooks.

| Area | GO criteria | Evidence |
|---|---|---|
| Transport | TCP/UDP chosen appropriately for semantics and deadlines | Design note, protocol contract |
| Messages | Framing, size limits, versioning, and parser errors are explicit | Parser tests, compatibility tests |
| Sockets | Lifecycle, EOF, resets, closes, and shutdown are handled | Integration tests, shutdown test |
| Timeouts | Connect/read/write/request/idle timeouts are bounded | Config review, timeout tests |
| Retries | Bounded retries, backoff, jitter, and idempotency | Retry tests, request ID design |
| Capacity | Connections, queues, buffers, FDs, and dependencies are bounded | Load test, resource dashboard |
| Flow/congestion | TCP backpressure and UDP rate control are designed | Slow-receiver/burst tests |
| Security | TLS/DTLS/QUIC, identity, authorization, and secrets are secure | Security review, handshake tests |
| Network path | DNS, routes, NAT, firewalls, MTU, and return paths verified | Network test, rule review |
| Observability | Metrics, logs, traces, alerts, and packet-capture runbooks exist | Dashboards, alert tests, runbooks |
| Resilience | Dependency failures, packet loss, and restarts are tested | Failure test report |
| Operations | Rollout, draining, rollback, and on-call owners are ready | Release checklist, rollback rehearsal |

**Decision rules:**

- **GO:** all mandatory items pass with verifiable evidence, and no unmitigated high-severity risks remain.
- **CONDITIONAL GO:** used only when remaining risks are explicitly accepted with an owner, due date, and mitigation plan.
- **NO-GO:** critical security flaws remain, timeouts/resource bounds are missing, major failures are unobservable, rollback is missing, or unacceptable data loss can occur.

Never mark GO just because the app works on a developer workstation. Every exception requires an approver and a review date.

## 13. Pre-Production Review Record Template

Copy this template into a release ticket or document:

~~~text
Service:
Release/version:
Environment:
Review date:
Owner:
Transport(s): TCP / UDP / QUIC

Traffic profile:
- Expected concurrent connections:
- Expected datagrams/requests per second:
- Peak/burst profile:
- Maximum message size:
- Latency and availability SLO:

Evidence:
- Protocol and message contract:
- Timeout/retry configuration:
- Capacity/load test:
- Security/certificate review:
- DNS/NAT/firewall/MTU validation:
- Metrics/dashboard/alerts:
- Packet capture/runbook:
- Shutdown/rollback rehearsal:

Open risks:
- Risk:
- Impact:
- Mitigation:
- Owner:
- Due date:

Decision: GO / CONDITIONAL GO / NO-GO
Approver:
Next review:
~~~

Fill this template with real service data. Never substitute example values or staging limits for production capacity and SLOs.

## 14. Common Mistakes

- **TCP ACK means business work finished.** False; ACK confirms transport-layer bytes, not business commits or processing.
- **UDP is fast so it needs no congestion control.** False; UDP apps still need rate control and congestion response to avoid harming networks.
- **One timeout suffices for everything.** False; connect, read, write, request, idle, and dependency deadlines serve different purposes.
- **More retries always boost reliability.** False; unbounded retries trigger retry storms and duplicate business effects.
- **Virtual threads eliminate connection limits.** False; sockets, descriptors, heap, CPU, and dependencies remain finite.
- **NAT replaces firewalls.** False; NAT translates addresses/ports while firewalls enforce allow/deny policies.
- **Missing packets in a capture prove they were never sent.** False; you may have chosen the wrong interface, namespace, direction, or filter.
- **A live-process health check means readiness.** False; readiness must reflect ability to accept and process traffic per policy.
- **Closing the listener equals full graceful shutdown.** False; in-flight connections and requests still need controlled draining or cancellation.
- **GO can rely on team gut feel.** False; decisions need criteria, evidence, owners, and explicit risk sign-off.

## Self-Check

1. Why is a TCP ACK insufficient to confirm a transaction completed?
2. When does UDP need sequence numbers and application-layer ACKs?
3. Distinguish the receive window from the congestion window.
4. Why does a read timeout not replace a request deadline?
5. What mechanism prevents duplicate execution when retrying a payment request?
6. Why do virtual threads still require connection and database concurrency limits?
7. If a UDP response is lost after the server processed the request, how should the client safely query the result?
8. Why must NAT idle timeouts be tested for UDP?
9. Which metrics help detect backpressure and queue saturation?
10. Why must graceful shutdown drain connections before the process exits?
11. When is a single packet capture insufficient to pinpoint packet loss?
12. Which conditions force a release decision to be NO-GO?

**Answer Hints:** (1) TCP ACK only confirms bytes received at transport; an application response or status query is needed for business confirmation. (2) Whenever detecting loss, duplicates, reordering, or correlating responses is needed; the application must define the semantics. (3) `rwnd` protects the peer's receive buffer; `cwnd` bounds in-flight data to avoid network congestion. (4) Read timeouts can reset on every chunk read; request deadlines bound total time. (5) Idempotency keys/request IDs, deduplication, and status queries. (6) Sockets, FDs, heap, CPU, and databases remain finite. (7) Query status using the request ID or perform an idempotent retry rather than blindly resending a new command. (8) Idle UDP NAT mappings can expire, preventing responses from returning to the endpoint. (9) Queue depth, queue wait, active connections, receive drops, latency, FDs, and dependency pools. (10) To let active requests finish or cancel cleanly per deadline instead of severing sessions abruptly. (11) When capturing on the wrong interface/direction, suffering capture drops, or observing only one side of a middlebox. (12) Critical vulnerabilities, unbounded resources, missing observability, missing rollback, or unacceptable data-loss behavior.
