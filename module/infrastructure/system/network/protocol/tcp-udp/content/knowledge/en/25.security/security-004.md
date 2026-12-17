# Source Address Spoofing and Identity Trust Limits

A source IP address indicates where a packet claims to originate on the network. It is useful for routing, filtering, and diagnostics, yet by itself it does not prove who created the packet. A device can send a packet bearing a source address that does not belong to it if the network does not perform appropriate validation. This phenomenon is called **IP source spoofing**.

UDP warrants particular caution because there is no transport-layer handshake to verify the return path before the application processes a datagram. TCP has a three-way handshake, whereby a normal connection must complete a two-way exchange before being considered established; this makes blind off-path spoofing harder, but does not turn an IP address into an authenticated identity. Both TCP and UDP require appropriate authentication mechanisms if the application needs to know who the peer is.

After this lesson, you can:

- Distinguish a claimed source address from an authenticated identity.
- Explain why UDP is more susceptible to source spoofing on certain networks.
- Describe the protective limits of the TCP three-way handshake.
- Explain why the UDP checksum does not prevent spoofing.
- Recognize reflection/amplification risks and mitigation techniques.
- Describe ingress/egress filtering, BCP 38/84, and uRPF from a defense perspective.
- Design application authentication using MAC, DTLS, TLS, or IPsec suited to the context.
- Use firewalls, packet captures, logs, and telemetry to investigate spoofing indicators.

## 1. What Does the Source IP Address Tell Us?

In an IP header, the Source Address field holds the source address claimed by the packet. Routers typically forward based on the destination address; the source address aids responses, policy filtering, and diagnostics. However, the IP header has no default cryptographic signature proving the Source Address field was written by the owner of that address.

For example, a UDP server receives a datagram with source IP `198.51.100.25`. The server can log that address and send a response there. Still, from the source IP alone, the server cannot conclude the true sender controls host `198.51.100.25`.

A source address can be untrustworthy because:

- A packet can be crafted with a forged source address if the network permits it to egress.
- A host can use a valid address yet be compromised.
- NAT, proxies, VPNs, or relays can make the observed address differ from the original application's address.
- IP addresses are often dynamically assigned, shared, or change as devices switch networks.
- A valid address identifies a routing point or network interface, not necessarily a specific user or device.

Thus, a source IP is a property of the packet and network location. It can be a useful signal in policy, but should not be the sole authentication proof for sensitive operations.

## 2. What Is IP Source Spoofing?

IP source spoofing occurs when a packet is sent with a source address that does not reflect the true source's address. Imagine a packet claiming another host's address, an unrouted address, or an address belonging to a different network.

How far a spoofed packet can travel usually depends on access networks, edge routers, and filtering policies. Many ISPs and enterprise networks apply source filtering to stop packets with invalid source addresses from leaving the network. However, deployment is inconsistent; spoofed packets can still appear in certain environments.

Consequences can include:

- Logs and monitoring tools attributing traffic to the wrong source.
- Responsive systems sending data to an unrequested party.
- Firewall rules relying too heavily on IP being exploited.
- UDP services being abused to reflect traffic toward other victims.
- Incident investigation becoming harder if packet source IP is mistaken for true identity.

Not every packet with an unusual source address is an attack. Misconfigurations, asymmetric routing, NAT, tunnels, or captures at specific locations can also explain it. Verify the topology and observation point before concluding.

## 3. Why Is UDP More Vulnerable to Source Spoofing?

UDP is a connectionless datagram protocol. A sender can transmit datagrams without establishing connection state with the receiver. The UDP header contains a source port and destination port, without a mandatory handshake, sequence number, or ACK.

Upon receiving a UDP datagram, the server normally sees the source IP and source port carried by the packet. If the server sends a reply, it uses the observed source tuple as the destination address. If the source address is spoofed, the reply may go to a different host.

Key points to remember:

- UDP has no transport-level handshake mechanism proving the sender receives responses.
- UDP has no default ACK confirming the peer received the datagram.
- Source port is not a credential; port values can be chosen by the sender or NAT.
- UDP checksum checks for data errors, not source authentication.
- The application must authenticate requests itself if responses or actions carry security value.

This does not mean UDP is always insecure. UDP can be protected via DTLS, IPsec, or application-layer authentication. The issue is that UDP itself does not verify sender identity.

## 4. What the TCP Handshake Helps With and What It Does Not

TCP normally establishes a connection via a three-way handshake:

1. Client sends SYN to request a connection.
2. Server responds with SYN-ACK.
3. Client sends ACK to complete the handshake.

The server considers the connection established only after the handshake completes. An off-path source wishing to complete a connection must receive the reply and send the appropriate follow-up message. This provides a transport-level **return-routability** check: the return path to the claimed source address must function well enough to finish the handshake.

```mermaid
sequenceDiagram
    participant C as Client
    participant S as TCP server
    C->>S: SYN
    S-->>C: SYN-ACK
    C->>S: ACK
    Note over C,S: TCP connection established
    C->>S: Application data
    S-->>C: Response
```

However, the handshake is not cryptographic authentication:

- It does not prove who the user is.
- It does not prove the host has been authorized to access the service.
- It does not protect application content from parties able to observe or intervene on the path.
- An on-path party or an already compromised host can still interact with the connection.
- A valid TCP connection can still originate from a compromised machine or bot.

Therefore, the TCP handshake checks two-way exchange capability and manages transport state. Applications still require TLS or other authentication mechanisms to verify peers and protect data.

## 5. UDP Checksum Does Not Authenticate Source IP

The UDP checksum is computed over the UDP header, payload, and IP pseudo-header. The pseudo-header includes source/destination addresses, protocol, and length. This helps detect some data corruption or unintentional changes during transit.

Yet the checksum uses no secret key. A sender can craft a packet with a chosen source IP and compute the matching checksum for that packet. Thus:

- A valid checksum does not prove the source IP belongs to the sender.
- A valid checksum does not prove the payload was not intentionally altered.
- A checksum does not prevent replay.
- A checksum does not confirm the peer received or processed the datagram.

Checksums are error-detection mechanisms, not authentication mechanisms. To prevent forgery, use cryptographic proof tied to a key or credential possessed by the legitimate sender.

## 6. Reflection and Amplification

A service can become a source of **reflection** when it receives requests from a spoofed source and sends responses to the claimed source address. If the response is larger than the request, the ratio of response bytes to request bytes is called the amplification factor.

Risk arises when a service:

- Accepts UDP requests without verifying the requester's ability to receive responses.
- Returns large responses for small requests.
- Responds to queries that can generate substantial extra data.
- Exposes functions publicly that were meant only for internal networks.
- Lacks rate limits or total response caps.

Reflection can direct response traffic to a host that never sent a request. Amplification increases the traffic volume emitted by the responder compared to incoming requests. This is why public UDP services must carefully design response behavior.

Service-side defenses:

- Expose only necessary functions to public networks; restrict admin/internal queries.
- Keep responses small when the requester is unauthenticated.
- Use authenticated cookies or challenges before sending large responses.
- Rate limit by client, subnet, credential, and aggregate traffic.
- Apply quotas to response bytes and concurrent requests.
- Do not respond to malformed packets or invalid source addresses.
- Monitor response/request ratios and abnormal traffic.

Cookies/challenges must be constructed using proper cryptographic primitives, with expirations and binding to the necessary request/address fields. Never invent weak random tokens or use checksums as proof of authentication.

## 7. Ingress Filtering and Egress Filtering

Source address filtering at the network edge is one of the primary defenses to reduce spoofing.

- **Ingress filtering:** At the point packets enter a protected network domain (typically the customer-facing interface of an ISP/enterprise), verify whether the source prefix is permitted to appear from that interface.
- **Egress filtering:** At the point packets leave a managed network domain, verify whether the source address belongs to prefixes that the domain is allowed to emit.

BCP 38 recommends filtering packets with invalid source addresses at the network edge to reduce a network's ability to emit spoofed packets. BCP 84 expands filtering guidance for multihomed and complex routing environments.

For example, an enterprise network owns the prefix `203.0.113.0/24`. Its edge router can enforce a policy allowing outbound packets from that network to carry only source addresses belonging to the allocated prefix or other declared valid prefixes. Packets with unrelated source addresses are dropped.

Source filtering must reflect actual topology and prefix ownership. Overly strict policies can mistakenly drop legitimate traffic in multihoming or asymmetric routing environments. Deploy with testing and monitor drop counters.

## 8. uRPF and Reverse-Path Check Limits

Unicast Reverse Path Forwarding (uRPF) is a router technique that validates source address plausibility against the routing table. Depending on mode, the router may require the best return route to the source to exit via the same interface that received the packet, or merely require a valid route to the source.

General modes:

- **Strict mode:** The best reverse route to the source must match the receiving interface. Better suited for symmetric topologies.
- **Loose mode:** Simply requires a route to the source in the routing table; less strict and may suit certain asymmetric networks.
- **Feasible-path variants:** Some platforms support checking multiple feasible paths to reduce false positives in complex routing.

uRPF can reduce spoofed packets, yet is not sender authentication. A valid source IP can still be used by a compromised host. Strict uRPF can also cause false positives if paths are asymmetric or the router lacks full routes.

Mode selection must be based on routing design, multihoming, traffic engineering, and observability. Monitor counters and test before broad enforcement.

## 9. Stateful Firewalls Do Not Replace Application Authentication

A stateful firewall can track source/destination tuples, protocols, and flow state. For TCP, firewalls can track handshakes and connection states. For UDP, firewalls typically create temporary state upon seeing outbound datagrams or matching traffic.

Stateful filtering helps block packets outside permitted flows, yet does not prove user identity. A packet with a matching tuple can still come from an untrusted app, a compromised device, or a peer allowed at the network level that lacks permission for a specific operation.

Principles:

- Use firewalls to reduce exposure surface and restrict necessary sources/destinations.
- Do not treat IP allowlists as the sole authentication mechanism for sensitive APIs.
- Authenticate sessions and permissions at the application layer.
- Cap rates and response sizes for both TCP and UDP.
- Log authenticated connection/request IDs rather than only source IPs.

## 10. Application Authentication via MAC or Signatures

If two applications share a secret key, a Message Authentication Code (MAC), such as HMAC, can verify that the payload was created by a party holding the key and has not been modified since the MAC was computed.

A message might contain:

```text
version | key-id | session-id | sequence | payload | authentication-tag
```

The MAC must cover critical fields, including session ID, sequence number, and payload. If only the payload is MACed while skipping metadata, an attacker can shift the message's context while the tag remains valid for the protected portion.

For systems using public/private keys, digital signatures can verify that a message comes from the entity owning the private key. Digital signatures generally carry higher computational and size overhead than MACs, yet avoid sharing a single secret across all parties.

Never invent custom MAC, hash, or signature algorithms. Use maintained cryptographic libraries, standard formats, and clear key management processes.

## 11. Anti-Replay Using Sequence Numbers, Nonces, and Expiration

A message with a valid MAC can still be replayed if the application does not check freshness. Replay occurs when a previously valid message is resent in a context where it should no longer be accepted.

Common mechanisms:

- **Sequence number:** Receiver tracks the highest received number or a valid window; rejects stale/duplicate messages.
- **Nonce:** A one-time or unpredictable value bound to a challenge/response.
- **Timestamp and expiry:** Limits the validity window of a message, paired with clock checks and an allowed skew window.
- **Session ID:** Binds messages to an authenticated session to prevent cross-session replay.
- **Idempotency key:** Enables safe operation retries without applying business side effects multiple times.

Sequence numbers must handle wrap-around and restart state. Timestamps must account for clock skew. Nonces must be generated with sufficient randomness and checked for uniqueness within the applicable scope. These values must be protected by a MAC/signature or secure transport; otherwise, an attacker can modify them.

## 12. Protection via TLS, DTLS, and IPsec

Choose protection mechanisms based on transport and system requirements:

| Mechanism | Scope | Characteristics |
|---|---|---|
| TLS | Byte stream channel, typically over TCP | Encryption, integrity, and server auth; optional client auth via certificates |
| DTLS | Datagram channel, suited for UDP | Provides TLS-like protection for datagrams, handling loss/duplication/reordering per DTLS design |
| IPsec ESP | IP layer | Policy-based packet protection; can encrypt and authenticate traffic between hosts/gateways |
| Application-layer MAC | Single message or signed field set | Keyed authentication and integrity; application manages framing/replay |
| Digital signature | Message or artifact | Public-key verification; useful when parties do not share a secret |

TLS does not automatically authenticate the client if only server authentication is enabled. If the application needs to verify client identity, use client certificates or an appropriate application authentication mechanism.

DTLS does not turn UDP into TCP. Datagrams can still be lost or arrive out of order at the network layer; DTLS provides security and required protocol mechanisms, while the application must still design appropriate delivery semantics.

## 13. NAT, Proxies, and IP Allowlist Limits

In networks with NAT, the server typically sees the NAT's public address instead of an internal host's private address. Many users can share a single public IP. Therefore, allowlisting an IP address may permit an entire group of devices rather than one specific user.

Proxies, VPNs, and relays also shift what the server observes. The source IP may identify a gateway or proxy, while user identity must be conveyed via a separate authentication mechanism.

Do not:

- Treat a public IP as a unique user identifier.
- Trust `X-Forwarded-For` or similar headers unless requests arrive from a configured trusted proxy.
- Permit administrative actions merely because a packet comes from an internal subnet.
- Use source ports as credentials.
- Store source IPs as non-repudiable proof of who performed an action.

IPs/subnets can serve as an additional policy layer combined with mTLS, signed tokens, identity providers, or workload authentication.

## 14. Example: Verifying HMAC for a UDP Message

The example below illustrates message authentication using HMAC-SHA-256. Both sides must share a secret through a secure key management channel. This snippet is not a complete protocol; production requires key rotation, session binding, replay windows, size limits, and secret storage.

```python
import hashlib
import hmac
import struct

HEADER = struct.Struct("!IQ")  # session_id (32 bit), sequence (64 bit)
TAG_SIZE = hashlib.sha256().digest_size
MAX_PAYLOAD = 1200


def make_message(secret: bytes, session_id: int, sequence: int,
                 payload: bytes) -> bytes:
    if len(payload) > MAX_PAYLOAD:
        raise ValueError("payload too large")

    authenticated = HEADER.pack(session_id, sequence) + payload
    tag = hmac.new(secret, authenticated, hashlib.sha256).digest()
    return authenticated + tag


def verify_message(secret: bytes, packet: bytes):
    if not HEADER.size + TAG_SIZE <= len(packet) <= HEADER.size + MAX_PAYLOAD + TAG_SIZE:
        return None

    authenticated = packet[:-TAG_SIZE]
    received_tag = packet[-TAG_SIZE:]
    expected_tag = hmac.new(
        secret, authenticated, hashlib.sha256
    ).digest()

    if not hmac.compare_digest(received_tag, expected_tag):
        return None

    session_id, sequence = HEADER.unpack_from(authenticated)
    payload = authenticated[HEADER.size:]
    if len(payload) > MAX_PAYLOAD:
        return None

    return session_id, sequence, payload
```

Once the MAC is valid, the receiver must still verify that the session ID is active and the sequence number is fresh. Without a replay window, an attacker can record a valid packet and resend it. The snippet also does not encrypt the payload; HMAC provides integrity/authentication, not confidentiality.

Never embed a single fixed secret across all clients. If one device is compromised, a fleet-wide shared secret is exposed. Use per-device/per-session keys, secure storage, rotation, and revocation.

## 15. Preventing Reflection in UDP Services

A public UDP service should treat unauthenticated requests as risky input. Measures include:

1. **Minimize pre-verification responses:** Send short replies or none at all for invalid requests.
2. **Challenge/cookie:** Require the client to prove ability to receive responses before sending large data.
3. **Rate limiting:** Cap requests by source, subnet, credential, and globally.
4. **Response budget:** Track total response bytes against request bytes and enforce thresholds.
5. **Do not expose recursion or internal admin features publicly unnecessarily:** Scope services by role.
6. **Input validation:** Limit size, query types, record counts, and processing cost.
7. **Telemetry:** Alert on sharp spikes in response ratios, packet rates, or unusual sources.
8. **Egress filtering:** Prevent the organization's networks from emitting packets with source addresses outside permitted prefixes.

Rate limiting solely by source IP can suffer from NAT/shared IPs and spoofing. Combine signals such as credentials, tokens, sessions, subnets, and global budgets; avoid locking out all users behind one NAT.

## 16. Investigating Signs of Source Spoofing

A packet with an unfamiliar source IP is insufficient to conclude spoofing. Check:

- Does the source prefix belong to a directly connected network or authorized peer?
- On which interface and direction did the packet appear?
- Does the router have a valid route to the source via the receiving interface?
- Are NAT, VPN, tunnels, proxies, or asymmetric routing present in the topology?
- Are many packets carrying sources outside the interface's prefix?
- Did firewall/uRPF/ACL counters increase simultaneously?
- Does the application authenticate messages independently of source IP?

A safe investigation workflow:

1. Record timestamps, interfaces, source/destination tuples, protocols, and packet sizes.
2. Compare captures at the host, edge router, and firewall if authorized.
3. Check routes and prefixes assigned to each interface.
4. Cross-check NAT/conntrack to confirm valid translations.
5. Inspect ingress/egress filtering and uRPF counters.
6. Check application auth logs, MAC/TLS/DTLS failures, and replay counters.
7. Assess whether packets merely have unusual sources or triggered abnormal responses/reflection.
8. Block or rate-limit per verified policy; document changes and monitor false positives.

## 17. Observation Tools

### 17.1. tcpdump

On Linux, you can capture headers and partial payloads to investigate sources/destinations:

```bash
sudo tcpdump -nn -i any 'udp port 9000 or tcp port 9000' -s 128 -w source-audit.pcap
```

`-s 128` limits captured bytes per packet in this example to reduce payload storage. Choose a snap length matching the investigation objective and data policy; if full analysis of an application-layer protocol header is required, a larger value may be needed. Captures can contain sensitive data, so protect files and retention periods.

### 17.2. Wireshark

Useful display filters:

```text
ip.src == 198.51.100.25
udp.port == 9000
tcp.port == 9000
ip.src == 0.0.0.0
```

These filters help locate packets by address or port. They do not by themselves determine a packet is spoofed. Cross-reference addresses with topology, routing, NAT, and authentication logs.

### 17.3. Firewall and Router Counters

Check:

- Packets dropped by ingress/egress ACLs.
- uRPF failure counters.
- Conntrack invalid/drop counters.
- UDP request/response byte ratios.
- SYN backlog or abnormal connection attempts on TCP services.
- Rate-limit and authentication failure counters.

Command names and counters depend on the router/firewall vendor. Consult device documentation and record before/after deltas over a window rather than looking only at cumulative totals.

## 18. Layered Policy Design

A robust defense uses multiple layers with clear responsibilities:

| Layer | Mechanism | Goal | Limitation |
|---|---|---|---|
| Access network | Ingress/egress filtering, BCP 38/84 | Reduce packets with invalid source prefixes | Does not authenticate users or compromised hosts |
| Router | uRPF, ACLs | Verify source route plausibility and policy | Asymmetric routing can cause false positives |
| Firewall | Stateful filtering, rate limits | Curb off-flow/out-of-policy traffic | Valid tuples are not cryptographic identity |
| Transport | TCP handshake, UDP checksum | Manage connections or detect transit errors | Does not authenticate applications |
| Security protocol | TLS, DTLS, IPsec | Protect channels and authenticate peers per config | Requires certificate/key and policy management |
| Application | HMAC, signatures, nonces, authorization | Authenticate messages, prevent tampering/replay, check permissions | Requires proper protocol design and key management |

No single layer solves everything. Filtering reduces invalid packet sources; firewalls narrow exposure; cryptographic authentication verifies peers/messages; authorization decides what a peer may do.

## 19. Checklist for Public UDP Services

1. Bind and expose only necessary interfaces/ports.
2. Validate datagram length and structure before deep parsing.
3. Never use source IP or source port as sole authentication proof.
4. Use DTLS, IPsec, or appropriate MAC/signatures when messages require authentication.
5. Protect session IDs, sequence numbers, and nonces cryptographically.
6. Enforce multidimensional rate limits and cap response budgets.
7. Avoid large responses before verifying the requester or return-routability.
8. Restrict recursion/admin functions not intended for public clients.
9. Enable monitoring for packet rates, response ratios, auth failures, and replays.
10. Verify ingress/egress filtering at the network edge and topology-appropriate uRPF.
11. Test NAT/shared IP scenarios to avoid mistakenly throttling many users.
12. Maintain key rotation/revocation and compromised-device handling procedures.

## 20. Common Misconceptions

- **"Source IP tells us exactly who sent the packet."** It is only a claimed header address and can be spoofed or represent a NAT/proxy.
- **"UDP checksum prevents spoofing."** Checksums have no secret key; senders can compute valid checksums for crafted packets.
- **"TCP handshake authenticates the client."** The handshake verifies two-way exchange and establishes transport state, not cryptographic identity.
- **"TCP cannot be spoofed."** The handshake makes blind off-path spoofing harder, yet does not eliminate compromised hosts, on-path attackers, or other attack forms.
- **"Stateful firewalls prove a peer is trustworthy."** Firewalls track flows and enforce policies; they do not replace authentication/authorization.
- **"An IP allowlist is sufficient for admin APIs."** IPs can be shared, change, or be spoofed in some environments; independent authentication is required.
- **"uRPF is always safe in strict mode."** Strict mode can drop legitimate traffic when routing is asymmetric.
- **"A valid HMAC means a message cannot be replayed."** Authenticated sequence numbers, nonces, timestamps, or replay windows are required.
- **"Keepalives or ACKs prove identity."** They merely indicate forms of liveness/receipt; cryptographic credentials are needed to authenticate peers.
- **"Packets with weird source IPs are definitely spoofing."** NAT, VPN, proxies, asymmetric routing, and misconfigurations can also produce unusual observations.

## 21. Takeaways

Source IP addresses represent routing and policy information, not authenticated identity. UDP has no handshake and can receive datagrams with forged source addresses if the network permits them; the UDP checksum only detects certain errors, not the sender. The TCP three-way handshake performs a return-routability check for normal connections, yet is not cryptographic authentication and does not prove client authorization.

Reduce spoofing at the network level via ingress/egress filtering per BCP 38/84, ACLs, and topology-appropriate uRPF. Protect UDP services from reflection with response budgets, challenges/cookies, rate limits, and limits on public features. At the application layer, use TLS/DTLS, IPsec, HMAC, or digital signatures; protect sequences/nonces against replay and perform separate authorization checks. When investigating, cross-check packet captures across multiple points with routing, NAT, firewall counters, and authentication outcomes rather than concluding from a source IP alone.
