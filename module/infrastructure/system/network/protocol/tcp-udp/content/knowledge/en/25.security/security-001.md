# Threat Modeling for TCP and UDP Transport

TCP and UDP only provide data transport functionality over IP. They do not authenticate users on their own, do not encrypt application data, and do not decide whether a request is authorized to execute. TCP has connections, sequence numbers, ACKs, retransmission, and flow/congestion control; UDP sends independent datagrams and does not provide those reliability mechanisms. These differences create different risk surfaces, but both need to be protected at the network, transport, and application layers.

**Threat modeling** helps identify assets to protect, trust boundaries, actors that can send data, attack paths, and mitigations. Instead of assuming TCP is safe because it has a handshake or UDP is dangerous because it is connectionless, examine each property the application actually needs: peer authentication, content confidentiality, anti-replay, resource limits, availability, and business integrity.

This lesson belongs to the **NETWORK_PROTOCOL_TCP_UDP** module, **Security** chapter. The content helps analyze TCP and UDP risks, choose appropriate protection mechanisms, and build a verification workflow for a network service.

## Objectives

After this lesson, you can:

- Identify assets, actors, trust boundaries, and attack surfaces of a TCP/UDP service.
- Explain why TCP handshake, UDP checksum, and IP addresses do not replace authentication.
- Recognize SYN flood, connection exhaustion, reset/injection, and parser risks over TCP.
- Recognize source spoofing, reflection/amplification, replay, and datagram flood over UDP.
- Assess risks caused by fragmentation, timeouts, queues, and session state.
- Choose TLS, DTLS, QUIC, IPsec, or application-layer authentication according to requirements.
- Design rate limits, timeouts, bounded buffers, backpressure, and safe logging.
- Build a threat model and test defense measures against realistic scenarios.

## 1. TCP and UDP Are Not Security Mechanisms

TCP and UDP are transport-layer protocols. Their job is to deliver data between endpoints according to their respective semantics, but they cannot independently answer critical security questions:

- Is the sender truly who the application expects?
- Does the sender have permission to access the requested resource?
- Can data be read or modified by an intermediary?
- Will an old replayed message be accepted?
- How much CPU, memory, sockets, or bandwidth can a peer consume?
- Is a request processed once, or can it be executed repeatedly?

### What TCP Provides

TCP provides an ordered byte stream within a connection. It uses a handshake to synchronize connection state, sequence numbers and ACKs to track data, retransmission to recover lost segments, flow control to protect the receiver, and congestion control to regulate load on the network.

Those mechanisms do not authenticate application identity. An established TCP connection can still come from an unauthorized client. The TCP handshake does not encrypt data, does not verify certificates, and does not guarantee a valid request.

### What UDP Provides

UDP provides datagrams with source/destination ports and a checksum according to IP version rules. It has no built-in transport handshake, ACK, retransmission, ordering, or congestion control.

The UDP checksum helps detect some data errors, not a cryptographic MAC or signature. A source IP address is also not proof of identity because in some environments packets can be spoofed.

### Security Must Be Built at the Appropriate Layer

| Need | Commonly Used Mechanism |
|---|---|
| Server authentication and encryption of TCP application data | TLS |
| Mutual authentication | Mutual TLS or an appropriate identity mechanism |
| Securing UDP datagrams | DTLS or a protocol with built-in security |
| Secure transport, reliable streams over UDP | QUIC |
| Protecting traffic at the IP layer | IPsec |
| User access rights and identity | Application-layer authentication/authorization |
| Preventing duplicate requests | Request ID, nonce, replay window, idempotency |
| Resource limits | Rate limit, concurrency limit, timeout, bounded queue |

Do not design custom cryptographic algorithms or authentication protocols when proven standards and libraries exist.

## 2. Building a Threat Model

A useful threat model starts from the actual architecture and data flow. For a TCP/UDP service, document the clients, servers, listening ports, load balancers, firewalls, NATs, tunnels, internal services, and data stores.

### Assets to Protect

Examples of assets in a network service:

- Data in transit: login credentials, business payloads, telemetry, or control commands.
- Identities and credentials: tokens, session keys, certificates, and secrets.
- Business integrity: transactions are not tampered with or executed repeatedly.
- Availability: CPU, RAM, sockets, worker pools, bandwidth, and databases.
- Session state: session tables, receive windows, request caches, and connection state.
- Metadata: addresses, ports, timestamps, sizes, and exchange frequency.

### Actors and Capabilities

Do not assume every attacker has the same privileges. Describe capabilities suited to the system:

| Actor | Possible Capabilities | Risks to Consider |
|---|---|---|
| Unauthenticated Internet client | Send TCP connect or UDP datagrams | Parser abuse, flood, resource exhaustion |
| Compromised legitimate client | Possesses credentials or session tokens | API abuse, privilege escalation/unauthorized access, abnormal traffic |
| User on the same LAN | Observe or send traffic within the segment | Spoofing, sniffing if unencrypted, accessing internal services |
| On-path attacker | Observe, delay, drop, or modify traffic depending on position | Eavesdropping, tampering, replay, or reset |
| Misconfigured/faulty intermediary infrastructure | NAT, proxy, firewall, tunnel altering packets | Misrouting, data exposure, checksum/MTU errors |
| Botnet or multiple distributed sources | Send traffic from many endpoints | DDoS, global quota exhaustion |

An attacker's capabilities depend on the network, ingress filtering controls, encryption, topology, and observation position. Never treat a scenario as feasible in every environment without verification.

### Trust Boundaries

A trust boundary is where data crosses from one control zone to another, for example:

- Internet to load balancer.
- Load balancer to service.
- Unauthenticated client to authenticated session.
- Guest VM to host or virtual switch.
- Service receiving data to database.
- Internal network to partner network over VPN.

At each boundary, identify which data has been verified, which data remains untrusted, and which component is responsible for validation.

## 3. TCP Attack Surface

TCP maintains state for each connection. This state helps provide a reliable byte stream, but also consumes resources and creates points that must be defended.

### SYN Flood and Connection State Exhaustion

During the TCP handshake, the server receives a SYN and may hold state waiting for the handshake to complete. If there is a large volume of SYNs without valid final ACKs, pending connection queue resources can be exhausted.

Common defense measures include:

- SYN cookies or appropriate SYN flood protection mechanisms from the OS/load balancer.
- Tuning backlog and connection limits according to real capacity.
- Firewalls or DDoS protection at the network layer.
- Monitoring the number of connections in the SYN-RECEIVED state and failed handshake rates.
- Limiting new connections per source when appropriate, combined with global protection.

SYN cookies reduce the need to hold state for some incomplete connections. They do not replace capacity planning, traffic filtering, resource limits, or application protection after a connection is established.

### Connection Exhaustion

A client can open many connections, hold them open for a long time, or send requests slowly, forcing the server to maintain sockets, buffers, and state. Even when handshakes complete legitimately, an excessive number of connections can exhaust file descriptors, memory, or workers.

Mitigations:

- Limit total connections and connections per client/account.
- Set idle timeouts and request deadlines.
- Use event-driven I/O or bounded thread pools.
- Limit the number of concurrent requests per connection.
- Apply backpressure when the application or downstream is slow.
- Close inactive connections according to a published policy.

Do not set timeouts too short if the service must support high-RTT networks or mobile clients. Choose timeouts based on SLAs and real-world measurements.

### TCP Reset and Injection

TCP uses sequence numbers to order the byte stream. A spoofed packet can disrupt connection state if it passes the endpoint's checks. Blind injection is harder when sequence numbers are generated properly and the stack performs strict validation checks, but sequence numbers must never be treated as an authentication mechanism.

Mitigations:

- Use TLS to protect content and authenticate peers at the application layer.
- Keep the OS and TCP stack updated to receive packet validation improvements.
- Do not rely solely on IP address/port to determine identity.
- Use firewalls/stateful filtering appropriate for the topology.
- Investigate anomalous RSTs using two-sided captures and connection logs.

TLS protects application content against modification or eavesdropping in transit; it does not prevent all forms of DoS or an intermediary device from tearing down the connection.

### Parser Risks on TCP Streams

Because TCP is a byte stream, the parser must handle message framing itself. Parsers are prone to errors when:

- A length prefix exceeds limits.
- A message is split in the middle of a header or payload.
- A client sends data one byte at a time slowly to hold resources.
- One buffer contains multiple frames, but the parser only processes one frame.
- Encoding or delimiters are invalid.
- The server allocates memory based on an unvalidated length.

Mitigations:

- Validate length before allocating memory.
- Limit frame size, per-connection buffer, and total buffer.
- Set header timeouts, frame completion timeouts, and idle timeouts.
- Handle EOF mid-frame as incomplete data.
- Validate version, message type, schema, and permissions before performing operations.
- Use parsers tested against partial reads, coalescing, and malformed inputs.

## 4. UDP Attack Surface

UDP does not require a transport handshake and does not maintain connection state the way TCP does. That reduces some overhead, but forces the server to be careful about the sender source, responses, and application-created state.

### Source IP Spoofing

A datagram can carry a spoofed source IP address if the network permits packet spoofing. A server cannot verify the source simply by reading the IP header or UDP header.

Mitigations:

- Implement application authentication using MAC, AEAD, DTLS, or QUIC as appropriate.
- Use a small cookie/challenge before allocating state or sending a large response.
- Apply ingress/egress filtering on networks managed by the organization.
- Do not treat source IP, source port, or an unauthenticated session ID as identity.
- Bind sessions to credentials with a clear endpoint migration policy.

Ingress filtering such as BCP 38 helps reduce the ability to emit packets with invalid source addresses from participating networks. A single application server cannot fix all spoofing problems on the Internet by itself.

### Reflection and Amplification

If a server answers a small request with a large response, an attacker can spoof the source IP to direct the response toward a victim. Public UDP services must pay special attention to response size prior to verification.

Mitigations:

- Keep pre-verification responses small and fixed.
- Use stateless cookies/challenge-response.
- Set amplification budgets and response caps.
- Limit egress bytes per source, session, and globally across the service.
- Do not return detailed errors or large data for invalid unauthenticated requests.
- Deploy rate limiting and DDoS protection at the edge.

Verifying the ability to receive a challenge does not replace authentication. After the challenge, the application still needs to verify identity and authorization before returning private data.

### UDP Flood and Resource Exhaustion

A large volume of datagrams can exhaust bandwidth, parsing CPU, socket receive queues, and workers. Small but expensive requests can also overload the server without requiring many bytes.

Mitigations:

- Rate limit by source/prefix, session, account, operation, and globally.
- Limit datagram size, concurrency, and queues.
- Parse minimal headers before doing expensive work.
- Use bounded buffers and avoid allocating based on unvalidated lengths.
- Apply load shedding when queues are full.
- Monitor socket drops, CPU, packet rates, and response bytes.

Rate limiting by a single IP alone can mistakenly block many users behind NAT or be bypassed by multiple sources. Combine multiple quota layers to protect different resources.

### Replay and Duplicates

UDP does not deduplicate datagrams at the transport layer. An old packet can be replayed or arrive delayed. If the payload is a state-changing command, reprocessing it can cause business consequences.

Mitigations:

- Per-session nonces or sequence numbers.
- Bounded replay windows in size and lifetime.
- Integrity verification before updating state.
- Request IDs/idempotency keys for business operations.
- Message and session expirations.
- Bounded result caches to return responses for valid retry requests.

A sequence number is not an authentication mechanism. Without MAC/AEAD or an equivalent verification mechanism, an attacker can forge sequence values.

## 5. Fragmentation and Packet Parsers

IP fragmentation can increase reassembly costs and create discrepancies in how endpoints, firewalls, and analysis tools process packets. If one fragment is lost, the entire IP datagram may fail to reassemble.

Risks include:

- Consuming memory and time for reassembly.
- Firewalls or NATs handling fragments inconsistently.
- Fragments arriving incomplete or out of order.
- UDP applications receiving truncated datagrams due to insufficient buffers.
- Parsers mishandling length or offset from abnormal inputs.

Mitigations:

- Prefer UDP datagrams smaller than the PMTU to avoid fragmentation.
- Use PMTUD/PLPMTUD according to the protocol and permit necessary ICMP messages.
- Limit fragment counts, reassembly timeouts, and related resources on configurable systems.
- Check received datagram size and detect truncation.
- Validate all lengths, offsets, counts, and versions before accessing buffers.
- Do not build custom reassembly if standard mechanisms or proven protocols can be used.

With IPv6, routers do not fragment packets on the path; the source must handle Packet Too Big and may generate fragments according to IPv6 rules when needed. Application design should still avoid relying on fragmentation.

## 6. Common Threats and Defense Measures

| Risk | TCP | UDP | Primary Controls |
|---|---|---|---|
| Bandwidth-exhausting flood | Yes | Yes | DDoS protection, filtering, capacity, rate control |
| Transport state exhaustion | SYN/backlog, many connections | Application-created state | SYN cookies, connection limits, stateless challenges, quotas |
| Source spoofing | Harder on established connections, still not identity | Especially noteworthy | Authentication, ingress filtering, cookies |
| Reflection/amplification | Possible in some responsive services | Common risk in request-response | Response cap, anti-amplification budget |
| Replay | Possible at application layer | Possible at application layer | Nonces, replay window, idempotency |
| Injection/tampering | TLS protects content | DTLS/QUIC/AEAD protects datagrams/transport | Cryptographic authentication |
| Parser abuse | Stream framing, length, slow sender | Datagram length, schema, fragments | Bounded parser, timeouts, validation |
| Resource exhaustion | Sockets, buffers, workers, TLS CPU | Receive queue, parser, session table, egress | Quotas, concurrency, queue bounds |
| Data loss/reordering | TCP recovers within connection; app still needs transaction semantics | UDP does not self-recover | Protocol design, ACK/retry if needed |
| Metadata exposure | IP/port/timing still exposed despite TLS | IP/port/timing still exposed despite DTLS | Minimize metadata, tunnels/VPN when needed |

No single measure solves every row in the table. Define the threat model and place controls at the right boundaries.

## 7. Encryption and Authentication: Choosing the Right Tool

### TLS for TCP

TLS creates a secure channel over TCP. When configured properly, TLS provides:

- Server authentication via certificates and hostname verification.
- Encryption of application data in transit.
- Integrity to detect data tampering.
- Mutual TLS if the server needs to authenticate clients via certificates.

Applications must validate certificates and hostnames properly. Disabling certificate verification to "fix connection errors" eliminates server authentication and creates a man-in-the-middle risk.

TLS does not prevent TCP-layer DoS or all forms of traffic analysis. The server still needs connection limits, timeouts, rate limiting, and handshake cost controls.

### DTLS for UDP

DTLS provides TLS-style security for datagram transport. It handles datagram characteristics such as loss, reordering, and duplicates according to the protocol design.

DTLS does not automatically turn UDP into a reliable byte stream. The application must still decide appropriate delivery, ordering, and retry semantics. Use a maintained DTLS library and configure certificates/identities properly.

### QUIC

QUIC runs over UDP but provides transport with built-in security, congestion control, loss recovery, and reliable streams. It uses connection IDs and includes mechanisms to support migration according to protocol rules.

QUIC is not raw UDP. Applications using QUIC require standard libraries, proper certificate validation configuration, and monitoring of the implementation's resource/anti-amplification limits.

### IPsec and VPN

IPsec can protect traffic at the IP layer between two hosts or gateways. A VPN helps protect traffic across untrusted networks, but does not replace application authentication/authorization. When traffic enters an internal network via VPN, network segmentation and access controls are still required.

## 8. Authentication, Authorization, and Peer Identity

Do not use IP addresses or ports as sole proof of identity. Endpoints can change due to NAT, DHCP, roaming, proxies, or load balancers.

A sound design separates three concepts:

- **Network endpoint:** IP and port from which the packet arrives.
- **Authenticated identity:** User, device, or service that has proven its identity.
- **Authorization context:** Permissions of that identity for specific operations and resources.

A client may be authenticated yet still lack permission to invoke an operation. An endpoint allowlisted at the firewall does not automatically become an authenticated user either.

### Principles

- Authenticate the server before sending credentials or sensitive data.
- Use mutual TLS or dedicated credentials for service-to-service communication when appropriate.
- Bind sessions to an authenticated identity, expiration, and specific permissions.
- Revoke or rotate credentials upon signs of compromise.
- Never log tokens, private keys, or secrets.
- Check authorization for every operation, not only when opening a connection.
- Scope credentials so a compromised service cannot expand across the entire system.

## 9. State Management and Resource Limits

A secure service must assume peers can be slow, disconnect, or send incomplete data.

### Timeouts

Timeouts may include:

- Connect/handshake timeout.
- Idle connection timeout.
- Header completion timeout.
- Message/frame completion timeout.
- Request processing deadline.
- Session idle expiry.
- Application-protocol-managed retransmission/ACK deadlines.

Timeouts must reflect the service type and target network. Infinite timeouts hold resources; overly short timeouts break legitimate clients.

### Bounded Resources

Explicitly cap:

- Total TCP connections.
- Connections or sessions per identity.
- UDP datagram size.
- Buffers per connection/session.
- Total process buffers.
- In-flight requests.
- Queue length.
- Unauthenticated sessions.
- Pending retry requests.
- Response size and egress bytes.

When limits are reached, reject early or shed load according to policy. Never allow unbounded queues because they turn bursts into latency and unbounded memory growth.

### Backpressure

If the database or downstream is slow, the service needs to reduce new incoming requests or temporarily reject them. Backpressure can propagate upstream from worker pools to socket readers, concurrency limits, or queues.

With UDP, senders do not automatically receive transport-layer flow-control signals. If the application needs to throttle senders, the protocol must define feedback or senders must use appropriate congestion control mechanisms.

## 10. Secure Message Design

### For TCP

- Use explicit framing: fixed-length, escaped delimiters, or length-prefixing.
- Bound length before allocating memory.
- Validate version, type, and schema.
- Authenticate and authorize before sensitive operations.
- Handle partial reads/writes and EOF mid-frame.
- Use TLS instead of rolling custom payload encryption.
- Use request IDs/idempotency keys for retryable operations.

### For UDP

- Cap datagrams to the PMTU and avoid fragmentation.
- Validate headers and payload lengths before deep parsing.
- Authenticate datagrams using DTLS, QUIC, or standard MAC/AEAD designs.
- Use nonces/sequences and replay windows if anti-replay is required.
- Use stateless cookies before allocating significant state or sending large responses.
- Set amplification budgets, response caps, and rate limits.
- Implement congestion control/pacing for Internet unicast.
- Bound reassembly and duplicate caches.

### Do Not Invent Custom Crypto Protocols

Manually combining encryption, nonces, MACs, key exchange, and replay protection is highly error-prone. Choose TLS, DTLS, QUIC, or vetted cryptographic libraries. If a custom protocol is unavoidable, require independent expert review and a clear threat model specification.

## 11. Example: A UDP Telemetry Service

Suppose devices periodically send telemetry to a server. A newer sample can supersede an older one, yet the server must neither accept forged data nor allow one device to exhaust all resources.

A design might include:

1. The device establishes identity through an appropriate authentication workflow.
2. The server issues a session ID bound to the identity and an expiration.
3. Each datagram contains version, session ID, sequence, timestamp, and authentication tag.
4. The server validates size and structure before processing.
5. The server verifies the authentication tag and replay window.
6. Stale or duplicate sequences are discarded.
7. Newer data is processed within the device's quota.
8. Oversized datagrams or those exceeding rate limits are dropped.
9. The server tracks packet loss, sequence gaps, queue drops, and response bytes.
10. When a session expires, credentials/sessions are re-verified before continuing.

~~~text
Device
  |
  | UDP datagram + session + sequence + auth tag
  v
Server socket
  |
  v
Length / version / size validation
  |
  v
Identity + integrity + replay checks
  |
  v
Per-device quota + global limit
  |
  v
Telemetry handler
  |
  v
Bounded storage queue
  |
  v
Database / monitoring
~~~

If telemetry consists of mandatory audit data that cannot be lost, best-effort UDP may be unsuitable without durable queues, ACKs, retries, deduplication, and recovery mechanisms. In that case, consider TCP or a standard reliable protocol.

## 12. Example: A TCP API with TLS

A TCP API can use TLS to protect the channel, then apply authentication and authorization at the application layer.

~~~text
Client
  |
  | TCP connect
  v
Server TCP listener
  |
  | TLS handshake + certificate validation
  v
Authenticated secure channel
  |
  | Application frame + access token
  v
Authentication / authorization
  |
  | Bounded parser + request deadline
  v
Business handler
  |
  | Rate limit + idempotency
  v
Database / downstream
~~~

A successful TLS handshake only indicates that the channel is established and configured certificate checks passed. It does not mean every request inside is valid or authorized. The server must still validate inputs, check permissions, rate-limit requests, and protect the database.

## 13. Monitoring and Anomaly Detection

Do not track only packet counts. Measure state across the network, transport, and application layers.

| Metric | TCP | UDP |
|---|---|---|
| Packet/byte rate | SYN, established traffic, retransmission | Datagram rate and byte rate |
| State | Backlog, connection count, state distribution | Session table, cookie/challenge state |
| Loss/recovery | Retransmission, duplicate ACK, RTO | Sequence gap, app retry, timeout |
| Resource | Sockets, file descriptors, send/receive buffers | Receive queue, session cache, worker queue |
| Latency | Connect time, RTT, request p95/p99 | Request RTT, jitter, deadline miss |
| Abuse signals | SYN rate, reset rate, connection churn | Spoof-like patterns, amplification ratio, malformed datagrams |
| Application | Auth failures, authorization failures, request cost | Auth failures, replay drops, rate-limit drops |

Avoid putting unbounded source IPs into metric labels because this can create massive cardinality. Use aggregation, sampling, or controlled logging; never log secrets or sensitive payloads.

### Diagnostic Tools

- **Wireshark:** Inspect TCP handshakes, RSTs, retransmissions, UDP datagrams, ICMP, and fragmentation.
- **tcpdump:** Filtered captures to cross-check packets at different points.
- **ss:** Observe sockets and TCP states on Linux.
- **ethtool:** Inspect NIC statistics and offloads when investigating packet issues.
- **Firewall/load balancer logs:** Inspect policy drops, connection rates, and upstream health.
- **Application metrics:** Inspect auth failures, quotas, request latency, and queue depth.

Packet captures can contain credentials or personal data if traffic is unencrypted. Protect capture files like sensitive data, restricting access permissions and retention times.

## 14. Threat Modeling Process for a Service

Use the following checklist when designing or reviewing a TCP/UDP service:

1. **Diagram data flows:** Clients, servers, proxies, firewalls, NATs, tunnels, and downstreams.
2. **Enumerate assets:** Data, credentials, session state, CPU, RAM, sockets, and bandwidth.
3. **Identify trust boundaries:** Internet/LAN, unauthenticated/authenticated, service/database.
4. **Profile attackers:** Traffic sources, positions, credentials, and spoofing/observation capabilities.
5. **List abuse cases:** Floods, spoofing, replay, injection, parser abuse, resource exhaustion.
6. **Assess impact:** Confidentiality, integrity, availability, and business consequences.
7. **Select controls:** TLS/DTLS/QUIC, authentication, authorization, rate limits, timeouts, and bounded resources.
8. **Define telemetry:** Required logs, metrics, alerts, and packet captures.
9. **Test failure modes:** Packet loss, reordering, duplicates, malformed input, overload, and restarts.
10. **Review regularly:** Check configurations, dependencies, credential rotation, and incident response.

### Risk Assessment Matrix

Risks can be scored by likelihood and impact:

| Likelihood | Impact | Priority |
|---|---|---|
| Low | Low | Monitor |
| Low | High | Consider preventive controls |
| High | Low | Reduce likelihood and monitor |
| High | High | Prioritize remediation and testing |

This is a simple classification. Critical systems may require finer scales, blast radius analysis, and recovery requirements.

## 15. Real-World Scenarios

### Scenario A: TCP Listener Receives Many New Connections

Symptoms: SYN counts and pending connections spike rapidly, backlog frequently fills, legitimate clients struggle to connect.

Investigation steps:

- Check SYN rate and connection states.
- Check SYN cookies/backlog and firewall counters.
- Compare traffic at the edge with traffic reaching the host.
- Determine whether load is legitimate traffic, misconfiguration, or a flood.
- Enable appropriate DDoS protection/rate policies and verify capacity.

Do not merely increase backlog indefinitely; that can increase held resources and does not solve an upstream flood.

### Scenario B: TCP Connection Opens but Requests Hang

Symptoms: Handshake succeeds, but clients send headers slowly or servers hold connections open for a long time.

Investigation steps:

- Check header/frame completion timeouts.
- Cap buffers and concurrent requests.
- Inspect worker pools and downstream latency.
- Check if the parser waits on an oversized length or a missing delimiter.
- Add deadlines and backpressure.

### Scenario C: UDP Server Sends Large Responses to Many Unknown Endpoints

Symptoms: Egress bytes surge, ingress requests are small, many destinations have no valid sessions.

Investigation steps:

- Compare the response/request byte ratio.
- Check source validation and cookie challenges.
- Check whether the service sends oversized responses to unauthenticated requests.
- Enforce response caps, amplification budgets, and egress rate limits.
- Coordinate with network edge/providers if a DDoS is underway.

### Scenario D: UDP Command Executes Repeatedly

Symptoms: The same command appears multiple times after timeouts or retries.

Investigation steps:

- Check request IDs, sequences, and replay windows.
- Authenticate messages before updating state.
- Use idempotency keys and cache processing results with an appropriate TTL.
- Distinguish legitimate retries from replays originating from unauthenticated sources.
- Ensure sensitive operations have dedicated authorization.

### Scenario E: Internal Service Only Allowed from One Subnet

A firewall subnet allowlist reduces the exposure surface, but does not authenticate individual services or users within that subnet. If one host is compromised, an attacker can call services within the permitted scope.

Add service identities, mutual TLS or dedicated credentials, per-operation authorization, and network segmentation. Network location is a control layer, not a sole identity.

## 16. Common Misconceptions

- **"TCP has a handshake so the peer is authenticated."** False. The TCP handshake synchronizes transport state; it does not authenticate users or service identities.
- **"A valid UDP checksum means the packet is trustworthy."** False. Checksums are not MACs and do not prevent spoofing.
- **"An IP allowlist replaces authentication."** False. IPs can change, be shared, or be spoofed in some environments.
- **"TLS solves all TCP issues."** False. TLS protects the channel, but does not prevent all DoS, parser bugs, bad permissions, or business abuse.
- **"UDP is stateless so it cannot suffer resource exhaustion."** False. Applications, kernels, and network edges still have queues, buffers, session tables, and CPU.
- **"Sequence numbers prevent replay."** Only when the sequence is authenticated and paired with an appropriate replay window; sequence numbers alone are not proof of trust.
- **"Rate limiting by IP is enough."** False. NATs and distributed traffic make single-dimensional limits prone to false positives or bypass.
- **"Every unknown packet should receive an error response."** False. Responses can be reflected or amplified; silence can be safer.
- **"Increasing timeouts keeps clients stable."** False. Infinite timeouts hold resources; deadlines and buffer bounds are required.
- **"The internal network is a trusted zone."** False. Lateral movement and compromised hosts can still occur inside a LAN.

## 17. Self-Check

**Question 1:** Does the TCP three-way handshake authenticate user identity?

**Answer:** No. It establishes TCP state and synchronizes sequences; identity authentication requires TLS or an appropriate application mechanism.

**Question 2:** Why does a UDP server need a cookie/challenge before sending a large response?

**Answer:** A small challenge verifies packet reception capability at the claimed endpoint, reducing the risk of the server being abused as a reflector when source IPs are spoofed.

**Question 3:** Do SYN cookies completely solve DDoS?

**Answer:** No. They reduce state held for some incomplete handshakes, but do not eliminate bandwidth floods, CPU exhaustion, or post-connection abuse.

**Question 4:** Why is a UDP sequence number insufficient against replay?

**Answer:** An attacker can forge sequences if messages are unauthenticated. MAC/AEAD or an equivalent authentication mechanism plus a replay window is required.

**Question 5:** What different problems do TLS and rate limiting solve?

**Answer:** TLS protects channel confidentiality, integrity, and peer authentication; rate limiting caps rates or workloads to protect resources.

**Question 6:** When should fragmentation be examined in a threat model?

**Answer:** When a service sends/receives large datagrams or traverses tunnels/paths with low PMTU. Fragmentation can drop datagrams, increase reassembly costs, and create processing discrepancies between endpoints and middleboxes.

## Takeaways

TCP and UDP provide transport semantics; they do not establish identity or protect application content by themselves. For TCP, watch out for SYN/state exhaustion, connection limits, stream parsers, resets/injection, and timeouts. For UDP, watch out for source spoofing, reflection/amplification, replay, datagram floods, and resource exhaustion. Use TLS, DTLS, QUIC, or IPsec according to the architecture; enforce authentication and authorization at the application layer; bound frames/datagrams, buffers, queues, concurrency, and processing times. Build threat models from assets, actors, and trust boundaries, then test using captures, metrics, and failure scenarios. Never treat handshakes, checksums, sequence numbers, or IP allowlists as comprehensive security controls.
