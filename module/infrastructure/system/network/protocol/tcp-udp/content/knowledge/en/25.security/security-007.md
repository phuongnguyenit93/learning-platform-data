# RST Spoofing, Data Injection, and Sequence Number Semantics

TCP uses sequence numbers and acknowledgment numbers to order the byte stream, detect duplicate data, and identify which portions of data have been received. These fields enable reliable data delivery, yet by themselves are not peer authentication mechanisms. If an attacker can observe traffic or guess enough details about a connection, they can try to spoof TCP segments, such as sending RST to disrupt a connection or injecting data into a stream left unprotected at the application layer.

Risk depends on the attacker's position, ability to observe sequence numbers, randomness quality of initial sequence numbers, receive windows, and OS protections. An on-path attacker holds a major advantage because they can observe and modify packets; an off-path attacker must guess harder-to-know values. TLS protects application data integrity and confidentiality, yet does not prevent all forms of TCP connection disruption.

This lesson explains the meaning of sequence/acknowledgment numbers, how TCP validates incoming segments, the difference between RST spoofing and payload injection, the role of RFC 5961, TLS and TCP authentication mechanisms, and how to observe attack indicators using packet captures and logs.

## 1. Sequence Numbers and Acknowledgment Numbers

TCP provides an ordered byte stream. Each byte in the stream is assigned a position in a 32-bit sequence number space. The sequence number in a segment's header indicates the position of the first data byte in that segment. If a segment carries no payload, the meaning of its sequence number also depends on control flags such as SYN or FIN, since those flags also consume one sequence space position.

The acknowledgment number typically indicates the next byte the ACK sender expects to receive. For example, if a receiver has contiguously received every byte up to position 1049, it may send ACK 1050 to signal that the next byte needed is 1050.

~~~text
Sender                                      Receiver
  |                                            |
  |--- SEQ=1000, payload 100 bytes ----------->|
  |                                            |
  |<---------------- ACK=1100 -----------------|
  |                                            |
  |--- SEQ=1100, payload 50 bytes ------------>|
  |                                            |
  |<---------------- ACK=1150 -----------------|
  |                                            |
~~~

Sequence numbers advance by byte count, not by one per packet. If a segment carries 1,000 bytes starting at SEQ 5,000, the next byte in the stream has sequence 6,000. When the sequence number exceeds the 32-bit limit, it wraps around modulo \(2^{32}\); TCP uses wrap-around rules to compare sequences in this circular space.

### Initial Sequence Number

When starting a connection, each side selects its own Initial Sequence Number (ISN). SYN carries the initiator's ISN; SYN-ACK carries the responder's ISN and an ACK confirming the first ISN plus one. Choosing unpredictable ISNs reduces the chance an outsider can spoof segments matching an existing connection tuple.

An ISN is not a password or cryptographic key. It is solely part of flow management and mitigation against certain sequence-guessing attacks. When an attacker can observe traffic on the path, prior unpredictability of sequence numbers is no longer a strong barrier.

### Four Components Identifying a TCP Connection

A standard TCP connection is identified by a four-tuple:

- Source IP address.
- Source port.
- Destination IP address.
- Destination port.

The TCP protocol specifies the transport type. A spoofed segment must match the exact connection tuple and pass state, sequence, acknowledgment, checksum, and window checks of the receiving stack. Knowing only the service port is insufficient to craft a valid segment for a specific connection.

## 2. How Does TCP Validate Incoming Segments?

Upon receiving a segment, the TCP stack checks several conditions before passing payload to the application or altering connection state:

1. Are the header and checksum valid?
2. Does the segment belong to an existing connection tuple?
3. Does the sequence number fall within the acceptable range per state and receive window?
4. Is the acknowledgment number valid relative to sent data?
5. Are the control flags valid in the current state?
6. Does the segment contain new bytes, duplicate bytes, out-of-order bytes, or out-of-window data?

The receive window bounds the portion of sequence space the receiver is ready to accept. Segments arriving outside the accepted range may be dropped or trigger responses per TCP rules. Out-of-order segments within the window may be buffered until gaps are filled.

These checks reduce the chance of random segments corrupting a connection. However, they are not cryptographic authentication. If an attacker knows or guesses the tuple, sequence number, acknowledgment number, and related state, a spoofed segment can look valid to the receiving stack.

### Sequence Numbers Are Not Signatures

Sequence numbers answer "where does this byte belong in the stream?", not "who created this segment?". The TCP checksum detects some random transit errors, yet is not a message authentication code. An active attacker crafting packets can recompute the checksum.

To authenticate peers or protect content from tampering, cryptographic mechanisms at the appropriate layer are required, such as TLS for application protocols, IPsec for IP traffic, or TCP-AO in supported TCP environments.

## 3. TCP RST Spoofing

RST (reset) is a TCP flag used to reject or abort a connection under defined protocol conditions. When a stack receives a valid RST for an existing connection, it can transition the connection to a closed/reset state and report an error to the application. Applications typically see errors like "connection reset" or equivalent I/O failures.

RST spoofing occurs when a party other than a legitimate endpoint sends a segment with the RST flag impersonating one of the connection endpoints. If the segment passes the TCP stack's checks, it can tear down the connection abruptly.

~~~text
Client                Network                Server
  |                      |                     |
  |<========== Open TCP connection ==========>|
  |                      |                     |
  |               Spoofed RST                  |
  |<-------------------------------------------|
  |                      |                     |
  |  Stack may reset connection if RST passes  |
  |  state/sequence validation checks          |
  |                      |                     |
  |  Application receives connection error     |
~~~

The typical consequence is loss of connection availability:

- In-flight requests may fail.
- Unread response data may be lost at the application layer.
- Connection pools may evict the socket.
- The client must open a new connection.
- If the server already processed the request before the response was lost, the client may not know whether the business action completed.

TCP cannot decide whether an application request can be safely retried. For operations with side effects, applications need request IDs or idempotency keys to avoid executing twice.

## 4. Why Do Sequence Numbers Matter for RST?

An RST is not accepted merely because it carries the right source address and port. The TCP stack also validates its sequence number against connection state and implementation rules.

Older TCP stacks often handled RSTs based on whether the sequence number fell anywhere inside the receive window. Certain in-window conditions allowed an RST to be accepted even if the sequence did not exactly match the next byte expected by the receiver. This created opportunities for blind/off-path attacks when attackers could guess enough info.

RFC 5961 hardens handling of state-changing segments, including RST. Under the handling described in this RFC, an RST whose sequence number exactly matches RCV.NXT may be accepted; an RST inside the window that does not match exactly can trigger a challenge ACK instead of an immediate reset. Out-of-window RSTs are handled per corresponding rules.

~~~text
Incoming RST for a connection
          |
          v
Check tuple and TCP state
          |
          v
Check sequence number
          |
    +-----+------------------+
    |                        |
Matches stack-accepted   In-window but not
condition                an exact match
    |                        |
    v                        v
Reset per RFC and        Challenge ACK / reject
state rules              per implementation
~~~

A challenge ACK is a state-verification response, not a complete encryption or authentication mechanism. It raises the bar against certain off-path spoofing by forcing attackers to guess more precisely, yet does not stop an attacker observing or controlling the network path. Implementation specifics and challenge ACK rate limits depend on the OS.

## 5. Off-Path vs. On-Path Attackers

### Off-Path Attacker

The attacker does not directly observe packets between the two endpoints. They must guess or infer information about:

- Addresses and ports of both ends.
- Current sequence number.
- Acknowledgment number and receive window.
- Connection state when sending the forged segment.

Unpredictable ISNs, stricter sequence checks, and challenge ACKs reduce the success rate of blind attacks. Even so, side-channel leaks, weak configurations, or legacy implementations can reduce difficulty.

### On-Path Attacker

The attacker can observe or modify packets in transit, such as through a compromised network or malicious intermediary. They can read actual sequence/acknowledgment numbers and intervene in packets far more easily than an off-path attacker.

In this case, ISN unpredictability is insufficient to protect the connection. Cryptographic authentication and integrity protection, along with securing network infrastructure and paths, are required.

### Comparison

| Aspect | Off-Path | On-Path |
|---|---|---|
| Observing legitimate packets | Not directly | Possible |
| Knowing current sequence/ACK | Must guess or infer | Can read from packets |
| RST spoofing | Harder, depends on predictability | Easier if able to intervene on path |
| Payload injection | Must pass sequence/window checks and stack protections | Can intervene in stream, though TLS still protects payload integrity |
| Key mitigations | Unpredictable ISN, RFC 5961, anti-spoofing, cryptographic auth | TLS/IPsec/TCP-AO, securing networks and endpoints |

## 6. Data Injection into a TCP Stream

Data injection attempts to insert attacker-crafted bytes into the stream received by an application. TCP only provides a byte stream; it does not know whether bytes represent commands, web content, or transaction records. If a segment has suitable sequence/acknowledgment values and is accepted by the stack, its payload can enter the stream per TCP rules.

Impact depends on the application:

- With unauthenticated plaintext protocols, injected bytes may be interpreted by the application as genuine data.
- With framed protocols, injected bytes can corrupt message boundaries or crash parsers.
- With cryptographically authenticated protocols like TLS, forged payloads lacking valid keys cannot produce valid records; the TLS application can raise an integrity error and close the session.
- An on-path attacker can still modify, drop, or reorder packets to cause disruption, even if unable to forge valid TLS content.

### Why Doesn't TCP Checksum Prevent Deliberate Injection?

The TCP checksum is designed to detect random transmission errors, not authenticate sources. Anyone crafting a packet can compute a valid checksum for their own header and payload. Therefore, checksums do not replace MACs or cryptographic signatures.

### TCP Streams Do Not Preserve Message Boundaries

When an application reads a TCP stream using `read`/`recv`, a single read may yield part of a message, multiple messages, or data merged from multiple writes. If bytes are injected into a plaintext stream, the parser can misinterpret them if the protocol lacks explicit framing and authentication.

Application design should include:

- Explicit framing: lengths, escaped delimiters, or record formats.
- Message authentication or full-stream protection using TLS.
- Validation of length, message type, and session state.
- Size limits to prevent parser and buffer exhaustion.
- Never executing commands or updating state based solely on unauthenticated data.

## 7. What TLS Protects and Does Not Protect

TLS provides encryption, peer authentication per certificate/key settings, and application record integrity. When configured properly, a party without session keys cannot craft valid TLS payloads for the application to accept as genuine data.

TLS does not turn TCP into a disruption-proof protocol:

- Attackers can still drop packets or increase latency.
- Spoofed RSTs can reset connections if accepted by the TCP stack.
- Attackers can sever connections or break handshakes.
- TLS does not protect against a compromised endpoint or an application validating certificates improperly.

Therefore, TLS primarily secures content and peer identity at the security layer. Availability still requires timeouts, safe retries, redundancy, network filtering, and monitoring.

### Never Disable Certificate Verification

If a client accepts all certificates or skips hostname verification, TLS loses server authentication. Encryption alone will not stop an intermediary from impersonating the endpoint. Use proper trust stores, verify hostnames, and manage certificate rotation.

### Protection at the TCP Layer: TCP-AO and TCP MD5

In environments needing protection for TCP segments themselves, authentication mechanisms exist:

- **TCP-AO (TCP Authentication Option, RFC 5925):** Provides authentication for TCP segments between peers configured with keys; includes key management and rotation mechanisms by design.
- **TCP MD5 Signature (RFC 2385):** An older mechanism once widely used for certain BGP sessions; now considered legacy where systems have not migrated to newer options.

These mechanisms are not ubiquitous across general application connections and require support plus matching key configurations at both endpoints. They do not replace TLS when application data encryption is needed.

## 8. IPsec and Path Protection

IPsec can protect traffic at the IP layer. ESP can provide encryption and integrity authentication depending on configured modes and algorithms; AH focuses on IP header and payload authentication/integrity without encrypting content. Proper IPsec configurations can protect TCP/UDP between hosts or gateways.

IPsec is especially useful when protecting multiple applications without modifying individual protocols. However, deployment requires managing keys, policy selectors, routes, NAT traversal, and compatibility. An IPsec tunnel does not fix application bugs, eliminate DoS, or replace endpoint authentication.

## 9. Anti-Spoofing and Network Filtering

Some off-path attacks rely on the ability to emit packets with spoofed source addresses. Networks can curb this opportunity using ingress/egress filtering:

- Routers or access networks only permit valid source prefixes to exit.
- Networks disallow packets bearing source addresses outside allowed ranges.
- Firewalls restrict connections per real policies rather than relying solely on predictable source ports.
- Monitoring detects abnormal RSTs or bursts of connection resets over short windows.

BCP 38 and source-address filtering guidelines encourage dropping packets with forged source addresses at the network edge. Effectiveness depends on adoption across relevant networks; a single organization cannot secure the entire Internet via configuration on one router alone.

Do not block all TCP RSTs blindly. RST is a legitimate part of TCP required to signal certain errors. Overly broad RST filtering can leave broken connections lingering until timeout, leak resources, or hinder troubleshooting. Apply policies grounded in topology and connection state awareness.

## 10. Operational Risks When RST or Data Injection Occurs

An abnormal reset can trigger a cascade of application errors:

1. An in-flight request or one awaiting a response fails.
2. The connection pool marks the socket unusable.
3. The application opens a new connection.
4. If failures repeat, new connections and handshakes spike.
5. Unbounded retries can amplify server load.

If a request was already processed before an RST dropped the response, the client cannot infer the business action never happened. For payments, order creation, or configuration changes, retries require idempotency keys or request IDs so the server returns the prior result instead of executing twice.

A well-designed system distinguishes:

- Connection failure before sending the request.
- Failure while sending the request.
- Failure after sending completes but before receiving a response.
- Partial response received followed by a connection reset.

These states carry different levels of uncertainty regarding whether the server executed the request.

## 11. Identifying Abnormal RSTs in Packet Captures

Wireshark can filter segments with the RST flag:

~~~text
tcp.flags.reset == 1
~~~

Filter a connection by address and port:

~~~text
ip.addr == 192.0.2.10 && tcp.port == 443 && tcp.flags.reset == 1
~~~

`192.0.2.10` is a documentation address; replace it with your test environment endpoint.

In packet details, verify:

- Whether source/destination IPs and ports belong to the connection tuple.
- Whether the RST originates from client, server, or an intermediary device.
- Whether sequence and acknowledgment numbers align with the stream state at that moment.
- Whether the RST follows a legitimate FIN, timeout, or application error.
- Whether many anomalous RSTs arrive from varied sources.
- Whether both ends observe the RST segment in captures or only one vantage point.

Wireshark displays relative sequence numbers by default. To compare raw values across multiple captures or correlate with logs, note whether relative sequence numbering is enabled or disabled. Never conclude spoofing solely because sequence numbers look odd while relative numbering is active.

### tcpdump

On Linux, capture RSTs on an interface:

~~~bash
sudo tcpdump -nn -i any 'tcp[tcpflags] & tcp-rst != 0'
~~~

Scope to a single host:

~~~bash
sudo tcpdump -nn -i any 'host 192.0.2.10 and tcp[tcpflags] & tcp-rst != 0'
~~~

A capture on one host may miss packets dropped before reaching it. When suspecting intermediary intervention, compare two-sided captures or captures from an appropriate mirror port.

### Application Logs and Metrics

Track:

- Connection reset error counts per peer and service.
- Request failure rates broken down by send/receive phase.
- Connections evicted from pools.
- Reconnect and retry rates.
- Request IDs, idempotency keys, and business outcomes.
- RST timestamps relative to deployments, firewall changes, or network incidents.

Never log sensitive payloads when investigating injection signs. Use request IDs, error codes, connection metadata, and controlled captures.

## 12. Distinguishing Legitimate RSTs from Suspicious RSTs

An RST is not automatically an attack sign. It occurs legitimately when:

- An application aborts a socket or closes abnormally.
- A host receives a segment for a port with no matching socket.
- An endpoint refuses a connection or lacks state.
- A firewall or load balancer actively resets per policy.
- A server process restarts or crashes.

An RST merits closer investigation when:

- It originates from an address outside permitted endpoints or devices.
- It arrives unexpectedly on an active connection without operational/deployment causes.
- Sequence/ACK values conflict with the observed stream.
- Multiple resets follow a timing pattern or hit many connections simultaneously.
- Client and server record conflicting causes.

Cross-check packet captures with logs at both ends, firewall/load balancer state tables, and configuration change history. An intermediary device can emit legitimate RSTs per its policy even though the application only sees a connection reset.

## 13. Layered Defense Measures

| Layer | Mitigation | Protection Scope |
|---|---|---|
| TCP stack | Unpredictable ISNs, strict sequence validation, RFC 5961/challenge ACK | Reduces certain off-path spoofing vectors |
| Network | Ingress/egress filtering, stateful firewalls, network segmentation | Reduces spoofing and limits reachable sources |
| Transport/network security | TCP-AO or IPsec where appropriate | Authenticates segments or protects IP traffic |
| Application | TLS with proper cert verification, message auth, framing | Protects content and peer identity at app layer |
| Operations | Timeouts, bounded retries, idempotency, redundancy | Reduces reset impact and avoids duplicate business actions |
| Observability | Packet captures, reset counters, connection logs | Detects and investigates anomalous behavior |

No single control solves all risks. For example, TLS protects payloads yet cannot stop packet drops; firewalls restrict access sources yet do not authenticate contents; RFC 5961 raises the difficulty of some spoofed RSTs yet cannot defeat on-path attackers.

## 14. Common Misconceptions

| Misconception | Accurate Understanding |
|---|---|
| Sequence numbers are TCP's authentication secret. | They mark byte positions in the stream; not keys or signatures. |
| TCP checksums stop attackers from forging packets. | Checksums detect random transmission errors; packet crafters can recompute them. |
| Knowing the server port suffices to spoof RSTs. | Must match the connection tuple and pass state/sequence checks; stack defenses also apply. |
| RFC 5961 makes TCP immune to spoofed resets. | It reduces certain blind/off-path attacks; does not stop attackers observing or altering the path. |
| TLS prevents all RSTs. | TLS protects content and record integrity; TCP connections can still be disrupted. |
| Every RST is an attack. | RST is a valid TCP flag; verify source, state, and context. |
| Blocking all RSTs is good protection. | Can prolong failed connections and break normal TCP behavior. |
| Retrying after connection reset is always safe. | The server may have already executed the request; side-effect actions need idempotency. |

## 15. Response Workflow When Suspecting RST Spoofing or Data Injection

1. **Preserve evidence:** Save packet captures at relevant endpoints, application logs, and incident timestamps.
2. **Identify the connection tuple:** Record endpoint IPs/ports, protocol, open time, and connection state.
3. **Analyze the RST:** Identify packet source, flags, sequence/ACK, and packets immediately preceding/following it.
4. **Compare both ends:** Check whether both client and server saw the RST or only one side; check firewalls/load balancers.
5. **Evaluate on-path possibility:** Determine whether segments could be observed/modified on intermediate networks.
6. **Protect content:** Verify TLS, certificates, hostnames, and application authentication work properly.
7. **Mitigate impact:** Bound retries, enforce idempotency keys, and fail over traffic to healthy endpoints if available.
8. **Audit stack and network:** Confirm OS patches, RFC 5961 RST handling, and appropriate source filtering.
9. **Restore service:** Change firewall rules or TCP options only after understanding impacts on legitimate connections.
10. **Write a report:** Document affected connections, impacted requests, confirmed root causes, and remaining uncertainties.

If application data could have been injected into a plaintext protocol, identify which business operations executed and verify stored data integrity. Do not simply close the connection and consider the incident resolved.

## 16. Takeaways

- TCP sequence numbers mark byte positions in the stream; acknowledgment numbers typically confirm the next byte the receiver expects.
- 32-bit sequence numbers and receive windows help TCP order, deduplicate, and validate incoming data; they do not authenticate peer identity.
- Valid RSTs abort connections. Spoofed RSTs attempt to trick the receiving stack into believing an endpoint requested a reset.
- RFC 5961 hardens RST validation; in-window non-exact RSTs may trigger challenge ACKs. This is not cryptographic authentication.
- Off-path attackers must guess state; on-path attackers can observe sequence/ACK values and hold major advantages.
- TCP checksums do not protect against intentionally crafted packets; TLS, IPsec, or TCP-AO provide integrity/authentication at appropriate layers.
- TLS protects application payloads yet does not guarantee a TCP connection cannot be reset or dropped.
- RSTs can be legitimate from apps, servers, firewalls, or load balancers; cross-check both ends and context.
- Retrying after a reset can repeat side effects; use request IDs or idempotency keys.
- Investigate using Wireshark/tcpdump, reset logs, connection pool metrics, and two-sided packet captures.

### Self-Check

1. What do sequence numbers and acknowledgment numbers represent in a TCP stream?
2. Why are unpredictable sequence numbers not a peer authentication mechanism?
3. How can a spoofed RST affect a request waiting for a response?
4. How does RFC 5961 alter handling of an in-window RST that does not match exactly?
5. Why does an on-path attacker have an advantage over an off-path attacker when spoofing TCP segments?
6. How does a TCP checksum differ from a message authentication code?
7. TLS prevents forged payloads from being accepted as valid records, so why does it not prevent reset-based DoS?
8. When Wireshark shows an RST, what factors should be checked before concluding it is an attack?
9. If a client receives a connection reset after sending a transaction-creation command, why is an idempotency key needed before retrying?
