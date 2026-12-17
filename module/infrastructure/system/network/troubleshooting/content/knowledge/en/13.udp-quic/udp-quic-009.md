# Determining Observable Data and Analysis Limits for Encrypted QUIC

In **NETWORK_TROUBLESHOOTING**, many modern HTTPS connections use **HTTP/3 over QUIC**, typically via UDP/443, rather than HTTP/2 over TCP/443. When investigating “slow website,” “VPN causes HTTP/3 timeouts,” or “seeing UDP packets yet unable to read HTTP requests,” operators must separate **what is truly visible in a packet capture**, **what is conditionally inferred**, and **what only an endpoint can confirm**. QUIC encrypts most transport and application information, so applying TCP sequence/ACK methods verbatim or searching a pcap for HTTP Host/Status headers often leads to wrong conclusions.

This lesson belongs to the **UDP and QUIC** chapter and aligns with the module's objective: starting from symptoms, defining blast radius, inspecting DNS, IP, routing, UDP, TLS, and HTTP, and using measurements and logs to isolate causes. The focus is not breaking encryption, but **understanding observation limits and choosing the right measurement points and evidence types**, avoiding guesswork changes to firewalls, MTU, proxies, or routes.

> **Illustrative scope:** `api.demo.example` and the ranges `192.0.2.0/24`, `198.51.100.0/24`, `203.0.113.0/24`, and `2001:db8::/32` are documentation addresses. Do not treat them as live Internet endpoints. Test only authorized targets, and protect pcaps and logs because they may contain personal metadata or session secrets.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain that **UDP is a datagram service**, while QUIC provides connections, security, loss recovery, and stream multiplexing **above UDP**; HTTP/3 runs on QUIC rather than over a TCP connection.
2. Identify facts visible in a pcap such as IP/UDP 5-tuple, datagram length, timestamp, direction, ECN/DSCP (if present), QUIC version/long-header fields, and limits on observing Connection IDs.
3. Distinguish **Initial, Handshake, 0-RTT, and 1-RTT** encryption levels, knowing when Wireshark can decrypt QUIC v1 Initial from public data and when endpoint keys are required.
4. Explain why ordinary passive packet captures **cannot read HTTP/3 method/path/status, ACK ranges, packet numbers, or connection close reasons** on 1-RTT traffic without proper decryption material.
5. Explain the difference between a **UDP packet**, a **QUIC packet**, a **QUIC Connection ID**, and a “connection” when NAT rebinding or migration changes IP/port.
6. Combine multi-boundary pcaps, client/server metrics, **qlog**, TLS/QUIC logs, HTTP logs, and TCP/HTTP/2 controls to separate blocked UDP, handshake failures, loss recovery, MTU, and application errors.
7. Write conclusions with stated confidence levels: directly observed facts, supported hypotheses, encryption-imposed limits, and next measurements.

## 2. Layer Properly Before Inspecting Packets

| Layer | Role in an HTTP/3 Flow | Inspectable Evidence |
| --- | --- | --- |
| **DNS** | Returns A/AAAA and optionally HTTPS/SVCB for target, signaling endpoints/protocol capabilities | Resolver, name resolution results, cache, DNS policy/DoH |
| **IP/routing** | Selects source, path, next hop, VLAN/VPN, NAT, ACLs | Routes, interfaces, flow logs, TTL/Hop Limit, pre/post-NAT IPs |
| **UDP** | Sends datagrams without UDP-native handshakes, ACKs, or reliability | IP/UDP 5-tuple, ports, direction, payload size, timing |
| **QUIC transport** | Secured connection, streams, packets/ACKs/loss recovery, congestion control, path validation/migration | Limited header metadata, endpoint metrics, qlog, QUIC logs |
| **TLS 1.3 in QUIC** | Negotiates security, authenticates server, derives keying material | Partial Initial info, TLS/QUIC handshake logs, and endpoint errors |
| **HTTP/3** | HTTP semantics, headers/data, response status, application request ID | Browser/server/proxy HTTP logs, client HTTP version, qlog where appropriate |

```mermaid
flowchart LR
    C["Client / browser"] --> D["DNS A/AAAA + HTTPS/SVCB or Alt-Svc"]
    D --> Q["UDP datagrams"]
    Q --> T["QUIC: TLS 1.3, streams, ACKs/loss"]
    T --> H["HTTP/3 request/response"]
    H --> S["Server / reverse proxy / CDN"]
    P["Passive pcap"] -. "Reads IP/UDP metadata, partial QUIC header" .-> Q
    L["Endpoint qlog + app logs"] -. "Sees outcomes, streams, ACKs/loss, errors" .-> T
```

**UDP has no “Connected” state equivalent to TCP's three-way handshake.** A UDP socket may call `connect()` at the API level to pin a peer and simplify error delivery, yet that performs no TCP handshake and proves no peer response. QUIC constructs its own connection model over UDP using TLS 1.3 and protected frames.

### 2.1. TCP HTTPS and QUIC HTTPS Leave Different Traces

| Property | HTTP/1.1 or HTTP/2 Over TCP + TLS | HTTP/3 Over QUIC + TLS 1.3 |
| --- | --- | --- |
| Underlying transport layer | TCP | UDP |
| Transport setup | TCP SYN/SYN-ACK/ACK | QUIC Initial/Handshake over UDP |
| Security | TLS running over TCP | TLS handshake integrated inside QUIC |
| TCP SEQ/ACK in pcap | Readable in TCP headers when captured at right hop | **None** — no TCP SEQ/ACK to read |
| Loss recovery | TCP byte/segment retransmissions | QUIC-level packet/ACK/loss recovery |
| HTTP multiplexing | HTTP/2 streams on one TCP byte stream | HTTP/3 streams over QUIC |
| Application state in passive pcap | HTTP body/headers still TLS-encrypted | HTTP/3 frames and content QUIC-encrypted |
| Directly useful tools | TCP tcpdump + Wireshark TCP + app logs | UDP/QUIC pcap + qlog/client/server metrics |

**Never search for `tcp.analysis.retransmission` on an HTTP/3 connection and conclude “zero packet loss.”** QUIC runs over UDP with its own numbering, ACKs, and recovery; check QUIC endpoints or authorized decrypted data.

## 3. Data Visible in a Passive PCAP

A capture on a router, switch mirror, host, or edge appliance normally sees **the IP header, UDP header, and UDP payload bytes** unless hidden by outer encapsulation at the tap. For QUIC, the payload is structured yet mostly protected.

| Field | Usually Visible in UDP/QUIC PCAP? | Interpretation Limits |
| --- | --- | --- |
| Packet timestamp | Yes, per capture point clock/precision | Clock skew, buffering, or sampling misaligns timestamps |
| Source/destination IP | Yes on the captured IP leg | NAT, VPN, and proxies change IPs per hop |
| Source/destination UDP port | Yes | `443` is common for HTTP/3 yet not exclusive; QUIC can use other ports |
| IP version, TTL/Hop Limit | Usually yes | TTL/Hop Limit at one hop does not reveal the full route |
| DSCP/ECN | Yes if headers are captured | Values may be rewritten; ECN marks don't tell how QUIC reacted |
| IP total length / UDP length | Yes | A UDP datagram may hold multiple QUIC packets, padding, or reflect offload |
| UDP traffic direction & cadence | Yes when capturing both ways | Missing replies can be capture/routing issues rather than server silence |
| QUIC long-header form, version | For recognized QUIC packet formats not hidden by outer tunnels | Public header fields exist, yet payload remains protected |
| QUIC long-header Destination/Source Connection ID | Yes in matching packet formats | CID is not a user ID; CIDs can rotate and encode routing info |
| QUIC Retry/Version Negotiation | Classifiable during handshake phase | One passive trace does not prove handshake completion |
| QUIC short-header 1-RTT | Identifiable by context/heuristics | DCID length isn't self-describing without context; packet number is protected |
| HTTP method, URL path, status, cookies | **Not directly readable** in encrypted 1-RTT traffic | Must use endpoint logs or authorized decryption |
| QUIC ACK ranges, stream offsets, frame types | **Not directly readable** in encrypted 1-RTT | Requires endpoint qlog/keys, decoder, and session correlation |

**Separate “one UDP datagram” from “one QUIC packet.”** QUIC can *coalesce* multiple packets (e.g., Initial and Handshake) into **one UDP datagram**. Conversely, GSO/GRO offloading can cause host captures to show merged/split packets differing from the wire. Therefore, **counting UDP datagrams does not equal counting QUIC packets or HTTP requests**.

### 3.1. Two-Line PCAP Example

```text
10:10:00.001  192.0.2.10:53028 -> 198.51.100.20:443 UDP len 1200
10:10:00.033  198.51.100.20:443 -> 192.0.2.10:53028 UDP len 1200
```

With a valid full capture, you can state that **two-way UDP datagrams** occurred between those IPs/ports spaced 32 ms apart by the capture clock. **You cannot yet state**:

- Exact QUIC RTT is 32 ms; the reply datagram may pack multiple QUIC packets, ACK delays, and processing time.
- TLS completed, the server certificate is valid, or HTTP returned `200`.
- Two datagrams represent one request, one ACK, or one stream.
- Zero packet loss occurred simply because a trace shows two datagrams.

To link this to a handshake, decode/identify version-appropriate QUIC headers, analyze timing sequences, and consult endpoint logs when available.

## 4. QUIC Packet Headers: Public vs. Protected Parts

QUIC v1 (standardized in RFC 9000/9001) uses two primary header forms: **long header** mainly during setup and special packets, and **short header** typically for post-setup 1-RTT data. Never apply v1 layout details mechanically to other QUIC versions.

### 4.1. Long Header

In QUIC v1, observable basic fields in a long header include:

- Header form/packet type within recognized decoding rules.
- **Version** (e.g., QUIC v1 wire version code).
- **Destination Connection ID (DCID)** and **Source Connection ID (SCID)** with explicit lengths in the header.
- For **Initial**, token length/token field and packet length per spec; certain fields like packet number are guarded by **header protection**.
- For **Retry**, the packet carries a server-issued token for the client to echo in a new Initial; tokens are **opaque**—do not interpret token bytes without knowing the server's private format.
- **Version Negotiation** uses a special layout for version selection; never treat a passive VN packet alone as proof of authentication or application handshake success.

```mermaid
flowchart TD
    U[UDP payload] --> Q{Looks like QUIC?}
    Q -->|Long header| L[Inspect version, CID, packet type, size]
    Q -->|Short header| S[Tag connection context / CID and size / timing]
    L --> E{Can Initial be decrypted?}
    E -->|Supported QUIC version and tool| I[Partial TLS ClientHello/transport metadata]
    E -->|No| M[Keep at metadata level]
    S --> K{Valid endpoint key log/qlog?}
    K -->|Yes| D[Analyze ACKs / streams / errors with context and permission]
    K -->|No| M
```

**Long header does not mean “unencrypted.”** Some header fields are public, yet Initial/Handshake/0-RTT payloads/frames require proper decryption; packet numbers can be masked by header protection. Specifically, **never read packet numbers straight from raw bytes** without removing header protection.

### 4.2. Short Header and Conditional Signals

QUIC v1 **1-RTT** packets typically use short headers. To a passive observer:

- Certain fixed bits and the version-defined **spin bit** may appear; the rest of the header, notably the **packet number**, is protected.
- **Destination Connection ID** may be present, yet its length **is not self-describing** in short headers; decoders require connection context.
- CIDs can be **zero-length** where permitted, or rotated/changed for migration, load balancing, and privacy.
- Payloads contain encrypted frames (ACK, STREAM, CONNECTION_CLOSE, PING, etc.); **you cannot tell which frames are inside just by checking UDP datagram length**.
- Neither a single 5-tuple nor a single CID serves as an invariant identifier for every session.

**The spin bit is not a guaranteed RTT clock.** Endpoints may disable or randomize spin signaling for privacy; routing, reordering, ACK behavior, and capture sampling also skew RTT estimates. Never write “RTT = gap between two adjacent UDP packets” or “constant spin bit = zero latency.”

## 5. QUIC Encryption Levels and What Can Be Decrypted

QUIC integrates **TLS 1.3** without sending TLS records over TCP like HTTPS/2. TLS supplies secrets for distinct **encryption levels**; what is decryptable depends on version, packet type, and availability of valid session secrets.

| QUIC Packet Level/Type | Content Protection | Observability Without Endpoint Secrets |
| --- | --- | --- |
| **Initial** (QUIC v1) | Encrypted with keys **publicly derivable** from header info/QUIC v1 salt | Supporting tools can decrypt QUIC Initial to read parts of TLS ClientHello and initial parameters; **Initial lacks strong confidentiality** |
| **Handshake** | Keys derived from TLS handshake secrets | Cannot be decrypted from Initial/DCID alone; needs endpoint secrets for deep analysis |
| **0-RTT** | Protected by secrets tied to resumed session | Not publicly decryptable from passive UDP; applies only in valid session resumption |
| **1-RTT** | Application traffic keys, with possible key updates | Encrypts QUIC frames/HTTP/3; requires endpoint secrets/logs to read contents |
| **Retry** | Does not carry encrypted app frames like 1-RTT; uses dedicated Retry integrity tag | Shows Retry occurrence and opaque token; reveals no user auth info |
| **Version Negotiation** | Special control format during version selection | Shows version list/metadata per decoder; a single packet never proves authenticated session |

### 5.1. Why Can Initial Be Decrypted While HTTPS Stays Protected?

In **QUIC v1**, initial secrets are derived from the **client Initial's DCID** and the version's salt using a public specification algorithm. Thus a compatible Wireshark build, given sufficient Initial packets and context, **can** decrypt Initial without private keys or key logs. That exposes **TLS ClientHello fields** inside Initial CRYPTO frames, such as proposed ALPNs and SNI where not masked by ECH.

However:

- **Decrypting Initial does not decrypt Handshake, 0-RTT, or 1-RTT.**
- **ClientHello may be incomplete**; missing packets, late-started captures, another QUIC version, or unsupported dissectors prevent Wireshark from reconstructing it.
- **SNI does not always show the true target hostname.** TLS Encrypted ClientHello (**ECH**) can conceal the Inner ClientHello; visible data may only be the public name in the Outer ClientHello or partial metadata. Never equate visible SNI with the user's true requested domain.
- **Client proposing ALPN `h3` does not prove the server chose HTTP/3.** Server ALPN selection in EncryptedExtensions is protected at the handshake level.
- **QUIC Initial is not private data**, yet still contains metadata that must be handled under policy.

### 5.2. Where Do TLS Secrets/Keys Come From?

Keys to decrypt Handshake/1-RTT are session secrets from **an endpoint or authorized debugging environment**. You may use TLS key logs from a **client/server you are authorized to operate**, when the application supports a Wireshark-compatible key-log mechanism. Not every QUIC implementation supports the same format/flag, and no single environment variable applies universally.

**You cannot use only the server certificate's private key to automatically decrypt all QUIC traffic**: TLS 1.3 uses ephemeral session secrets from the handshake. **Never collect, export, or share production user traffic secrets just to inspect a request.** If key logs are needed, restrict them to isolated labs or approved debug workflows, limit access, log timestamps, and purge secrets per policy.

## 6. What Passive PCAPs Cannot Answer on Their Own

| Question | Answerable by PCAP Without Key Log/qlog? | More Reliable Source |
| --- | --- | --- |
| Did UDP datagrams reach the target IP/port? | **Yes**, if captured at the right hop/filter | Two-ended pcaps, cloud flow logs |
| Did QUIC v1 Initial/Retry/Handshake packets appear? | **Possibly**, if packet format is recognized | Wireshark/QUIC decoder, endpoint handshake logs |
| Did TLS ClientHello propose ALPN `h3`? | **Possibly** from decrypted v1 Initial | Client TLS logs, Wireshark when decrypted |
| Which ALPN did the server select? | **Cannot confirm** from passive plaintext UDP | Client/server TLS/QUIC logs, HTTP tool output |
| What are the HTTP method/path/query/headers/status? | **No** for encrypted 1-RTT traffic | Browser devtools, server/proxy/access logs |
| QUIC packet numbers or ACK ranges for 1-RTT? | **No**, they are protected/encrypted | Endpoint qlog or pcap with matching secrets |
| Was a specific QUIC packet lost? | **Cannot conclude with certainty** from UDP cadence alone | qlog sent/received/lost, two-ended pcaps with packet identity |
| Did a stream reset or HTTP/3 GOAWAY occur? | **Not directly visible** inside encrypted payload | Endpoint qlog and HTTP/3 logs |
| RTT/RTT variance, cwnd, bytes-in-flight? | Not directly; spin bit offers only limited hints | QUIC transport metrics and qlog |
| Why did the handshake/connection close? | Usually impossible from encrypted pcap alone | Endpoint close/error reasons, TLS logs, firewall logs |
| Actual NAT rebinding vs. connection migration? | Tuple/CID shifts visible, **suggestive only** | Endpoint path validation/migration logs and topology |
| Did the server return HTTP `200`? | **No** from encrypted UDP datagrams | Client HTTP result or server response logs |

**Minimum accurate interpretation:** “Two-way UDP datagrams observed at the gateway” is completely different from “QUIC handshake completed,” “HTTP/3 ran,” or “server lost no data.” Each claim requires additional evidence.

## 7. UDP/443 Alone Does Not Prove HTTP/3

QUIC commonly uses UDP/443, yet that port does not guarantee a datagram is QUIC/HTTP/3. It may be another UDP protocol, custom packets, VPN/proxy traffic, or non-HTTP/3 QUIC. Conversely, valid QUIC can run on **UDP ports other than 443**.

For stronger identification:

1. Confirm **IP and port** from live client session output; note DNS, proxy, and NAT.
2. Inspect packet contents with a version-aware QUIC dissector; check **long-header/version/CID** when present.
3. Correlate client/server protocol output, such as HTTP client confirming `HTTP/3` or server access logs recording protocol.
4. For 1-RTT short-header QUIC lacking context, phrase it as “UDP traffic likely belonging to the endpoint-verified QUIC session,” rather than asserting from initial bytes or port number alone.

In **HTTP/3**, HTTP headers use QPACK, and headers/bodies/HTTP/3 frames sit inside encrypted QUIC streams. Searching a normal pcap for `GET /path` or `HTTP/3 200` is pointless. When an endpoint reports an HTTP status, that comes from the application, not a public UDP field.

## 8. Connection IDs, NAT Rebinding, and Migration

TCP is typically tracked by 5-tuple (source/dest IP, source/dest port, protocol) per session at a given hop. **QUIC is designed so a connection can survive network address or UDP port changes**. QUIC Connection IDs (CIDs) help endpoints/edge devices associate multiple paths with one connection.

Simulated example:

```text
Before network switch: 192.0.2.10:51001 -> 198.51.100.20:443 UDP
After NAT change:      192.0.2.10:62044 -> 198.51.100.20:443 UDP
Or client switches Wi-Fi -> cellular, changing source IP too
```

If QUIC endpoints support and permit migration/path validation, both 5-tuples **may** belong to the same QUIC connection. Yet they could also be **two fresh connections**, or CIDs may rotate/hide to resist correlation. Hence:

- **Seeing IP/port change does not prove reconnect** or lost connection.
- **Seeing matching CIDs does not automatically confirm** the endpoint accepted the new path, given routing conditions, reuse, missing packets, or format/version differences.
- **Short-header CID length** is not self-describing; you need connection context and packet version before filtering on CID.
- QUIC can issue **`NEW_CONNECTION_ID`/`RETIRE_CONNECTION_ID`** inside encrypted 1-RTT frames; passive observers cannot read new CIDs from encrypted payloads.
- **NAT rebinding** differs from **active connection migration**: NAT mapping shifts can happen without the client intentionally switching networks; endpoints must still validate/handle the path.
- **Stateless reset** can terminate connections in some scenarios, yet externally the packet looks like random data without knowing reset tokens/keys; never claim “server stateless reset” from a mysterious short UDP packet alone.

### 8.1. Observing a Connection When Paths Shift

```mermaid
sequenceDiagram
    participant C as QUIC Client
    participant N as NAT / Network
    participant S as QUIC Server
    C->>N: UDP from IP:port A
    N->>S: QUIC packets over tuple A
    Note over C,N: NAT mapping or network path changes
    C->>N: UDP from IP:port B
    N->>S: QUIC packets over tuple B
    S-->>C: Response / QUIC path validation
    Note over C,S: Connection may persist or reset; check endpoint logs
```

**Connection IDs also have security/privacy implications.** Some deployments encode routing/load-balancing metadata in CIDs; do not assume CID bytes represent customer IDs or identities. Minimize long-term CID retention and never use them to track users beyond authorized diagnostics.

## 9. QUIC Loss Recovery Differs From TCP Retransmission

QUIC uses **packet number spaces** and ACK frames, yet 1-RTT ACK/packet numbers are protected. When data sent in a packet is lost, QUIC **does not retransmit the exact old packet number the way TCP can repeat a SEQ range**. Instead, QUIC resends **needed frames/information** inside a **new packet with a new packet number**.

Consequences:

- Do not look for identical “repeated UDP payloads” to count QUIC retransmissions like duplicate TCP SEQs.
- **Identical-size UDP datagrams** do not prove identical frames were resent; they could hold different stream data, padding, ACK/PING, or coalesced packets.
- Missing a packet at one tap does not automatically prove loss; captures may sample, drop records, or miss paths.
- QUIC **ACK ranges** and loss detection live inside encrypted payloads. With only an ordinary passive pcap, **never** write “server retransmitted QUIC packet #123” as a direct observation.
- Independent QUIC streams avoid **TCP byte-stream head-of-line blocking** across streams at transport; yet packet loss and congestion control can still slow requests, especially when streams share a congestion window/network path.

### 9.1. Which Sources Measure Loss and RTT More Accurately?

**Endpoint metrics/qlog** can expose:

- Packets sent/received/lost per packet number space and encryption level (as implemented).
- ACKs received, ACK ranges, loss detection, PTO (*Probe Timeout*), RTT estimates, RTT variance.
- Congestion window, bytes in flight, pacing, ECN validation/feedback.
- Stream data, stream resets, flow control, and transport/application errors.
- Path validation, migration, CID updates, handshake state, and close reasons.

Not every endpoint exposes all fields. **qlog is an event logging format**, not enabled automatically everywhere. Check version/implementation, collect needed fields, and avoid leaking secrets or sensitive request metadata.

### 9.2. PTO Differs From TCP RTO

QUIC uses loss recovery and **Probe Timeout (PTO)** to send probes when ACKs stall. QUIC calculates timers from RTT, RTT variance, and ACK delay rules per connection state rather than applying a TCP RTO timer to a single UDP datagram.

In an unkeyed pcap, a 300 ms gap followed by a new UDP datagram **is not enough** to conclude “PTO=300 ms.” It could be application idle, pacing, an ACK-eliciting packet, keepalive, or another probe. Check qlog/transport metrics and application timelines.

### 9.3. Spin Bit: Network-Based RTT Measurement With Clear Limits

In certain QUIC v1 short-header packets, the **spin bit** may reflect transitions so network observers can estimate RTT. Yet:

1. Endpoints may disable/obscure the signal for privacy or implementation reasons.
2. Spin tracks packet direction and connection state, not one-to-one with every packet.
3. ECMP, NAT rebinding, reordering, capture drops, proxies, or migration distort samples.
4. ACK delays/packet numbers inside encrypted 1-RTT remain invisible.
5. Never cite one or two packets to assert p99 RTT or retransmissions.

When RTT is needed for diagnostics, prefer **qlog/endpoint RTT metrics**, treating spin-bit estimates strictly as supplementary when valid.

## 10. QUIC Handshake: Isolating Each Boundary

For new connections, a trace may show client **Initial**, server Initial/Handshake, subsequent exchanges, and 1-RTT traffic. **QUIC v1 client Initials are padded so the enclosing UDP datagram is at least 1200 bytes** (per protocol conditions), verifying the path carries minimum datagrams. This makes measuring ~1200-byte UDP datagrams helpful when suspecting firewalls/MTU, though 1200 bytes alone **does not prove** a packet is a QUIC Initial.

### 10.1. Separating Commonly Conflated States

| Step | Passively Observable? | Confirming Evidence |
| --- | --- | --- |
| DNS and endpoint selection | DNS visible if not DoH/DoT-encrypted and tapped rightly | Client DNS logs, resolver output |
| Client emits UDP datagram | Yes at matching capture point | Client pcap, IP/port/timestamp |
| QUIC v1 Client Initial | Classifiable/decryptable if capture complete and dissector supports | Wireshark, endpoint initial logs |
| Server receives Initial | **Not** proven from client pcap | Server edge capture/QUIC logs |
| Server sends response/Retry | Returning UDP visible at tap; header may be identifiable | Server/client capture, Retry log, token handling |
| TLS handshake succeeds | Not merely from two-way datagrams | Client/server handshake completion logs |
| Client/Server confirm 1-RTT keys | Suggested only by short-header traffic | Endpoint QUIC/TLS state |
| HTTP/3 negotiated and returns response | Not from encrypted 1-RTT payload alone | Client HTTP version/status, server access log |

**Retry** is an optional mechanism allowing servers to verify source addresses before committing heavy resources. Tokens in Retry/Initial appear in wire format yet are **opaque**; never cite a token as proof a client logged in or passed app authentication.

### 10.2. Anti-Amplification and the Return Path

Before verifying a client's address, QUIC servers enforce **anti-amplification** limits: they cannot transmit beyond a multiple of bytes received on the unvalidated path, mitigating amplification risks. In QUIC v1, the standard limit is **3× received bytes** prior to address validation, subject to protocol rules.

This can slow handshakes if client packets drop, preventing the server from earning send budget, or if the return path drops replies. However, a capture showing “server stopped after a few datagrams” **is insufficient** to conclude anti-amplification: inspect server traces for **address validation state, bytes received/sent, QUIC errors**, and compare forward/return paths.

### 10.3. Do Not Confuse TLS 1.3 in QUIC With TLS/TCP

Standard `openssl s_client -connect host:443` tests **TLS over TCP**, not directly QUIC/HTTP/3. Success on TCP/443 proves that TCP/TLS endpoint, **not that UDP/443 is permitted or QUIC works**. Conversely, blocking UDP/443 does not break HTTP/2/TCP/443.

When clients report TLS errors on HTTP/3, inspect QUIC/TLS handshake logs, certificates/hostname/SNI, ALPN, TLS settings, and client error codes. **Never guess TLS error types** from UDP datagram lengths.

## 11. HTTP/3 Discovery, Fallback, and Controlled Comparisons

A browser or client may learn HTTP/3 support from server-advertised **Alt-Svc**, DNS **HTTPS/SVCB** records, or app/URL config. **Seeing `Alt-Svc`** does not mean the current request used HTTP/3: the client might use HTTP/2 first and upgrade later, or fall back per policy.

Checks to separate:

| Question | Appropriate Check |
| --- | --- |
| Which endpoint did client resolve? | DNS A/AAAA, HTTPS/SVCB if deployed, proxy/DoH/split DNS |
| Which HTTP version did client actually use? | `curl -w '%{http_version}'`, browser DevTools Protocol column, or server logs |
| Does strict HTTP/3 work? | HTTP/3-supporting `curl --http3-only` to authorized URL |
| Does HTTP/2 over TCP work? | `curl --http2` or equivalent HTTP/2 tool |
| Does UDP/443 traverse both directions? | Client/server pcaps on both sides of firewall/VPN/NAT |
| Did HTTP/3 fail due to TLS vs. routing/MTU? | Endpoint QUIC logs, boundary captures, size-sensitive results |

### 11.1. Linux/macOS curl Examples

```bash
# Confirm whether local curl supports HTTP/3
curl --version

# Check actual HTTP version of default session
curl -sS -o /dev/null --connect-timeout 3 --max-time 12 \
  -w 'peer=%{remote_ip} http=%{http_code} version=%{http_version} total=%{time_total}s\n' \
  'https://api.demo.example/health'

# When curl is built with HTTP/3 support: force HTTP/3 only; errors if unusable
curl --http3-only -v --connect-timeout 3 --max-time 12 \
  'https://api.demo.example/health'

# HTTP/2 over TCP control against same hostname/URL
curl --http2 -v --connect-timeout 3 --max-time 12 \
  'https://api.demo.example/health'
```

**Check `curl --version`**: not every curl binary is built with a QUIC/HTTP3 library; if absent, `--http3-only` errors before sending traffic. `--http3` (unlike `--http3-only`) may try/fall back depending on curl version; to know if HTTP/3 was truly used, **always log `http_version` and verbose output**. `--http2` also does not guarantee the server selects HTTP/2: log the actual ALPN/protocol.

**Do not equate timeouts:** `--connect-timeout` and `--max-time` are tool limits, not QUIC PTO timers. HTTP `200` shows the app replied on that URL; HTTP `403`/`5xx` shows the request reached a layer generating HTTP responses, not that the entire path is healthy.

### 11.2. Windows PowerShell

```powershell
# curl.exe avoids the curl alias in older PowerShell versions
curl.exe --version
curl.exe -sS -o NUL --connect-timeout 3 --max-time 12 -w 'peer=%{remote_ip} http=%{http_code} version=%{http_version} total=%{time_total}s\n' 'https://api.demo.example/health'

# Only if this curl.exe build supports HTTP/3
curl.exe --http3-only -v --connect-timeout 3 --max-time 12 'https://api.demo.example/health'
curl.exe --http2 -v --connect-timeout 3 --max-time 12 'https://api.demo.example/health'
```

If browsers use HTTP/3 while `curl.exe` lacks support, **never cite a missing-feature curl error as proof UDP/QUIC is blocked**. Use browser DevTools/NetLog or an authorized lab QUIC tool instead.

## 12. Capturing Packets and Reading Wireshark Within Its Capabilities

### 12.1. tcpdump Provides Bytes and Metadata Only at the Tap

On an authorized Linux host:

```bash
# Replace eth0 with real interface and IP as needed. Keep ICMP for MTU/errors.
sudo tcpdump -i eth0 -nn -s 0 -w quic-udp.pcap \
  '(udp port 443 or icmp or icmp6)'

# Narrow by actual peer IP to minimize sensitive data
sudo tcpdump -i eth0 -nn -s 0 -w quic-peer.pcap \
  'host 198.51.100.20 and (udp or icmp or icmp6)'
```

Stop with Ctrl+C after the reproduction window. Both are **BPF capture filters**; `host 198.51.100.20` stops matching past NAT or proxies, and may omit needed ICMP errors if quoted packets differ. If proving ICMP PTB reached the host, capture ICMP specifically at the right point.

Avoid leaving `-s 0` running broadly on production traffic: it saves full payloads (still containing sensitive metadata despite encryption) and fills disk; bound filters, duration, and retention per policy. Captures on `any` or NICs with **UDP GSO/GRO/offloads** may show coalesced/duplicated frames differing from the wire, so document the tap and limits before counting datagrams.

### 12.2. Wireshark Display Filters

```text
# Pick expressions individually depending on dissector version
udp.port == 443
udp && ip.addr == 198.51.100.20
quic
quic.version
quic.dcid
quic.scid
icmp
icmpv6
dns

# TCP control view if same endpoint supports it
tcp.port == 443
```

These are **display filters**, not `tcpdump` syntax. Specific QUIC fields and names (version/CID/packet type) **depend on Wireshark version**, and `quic.version` works only when the dissector recognizes QUIC. You may need **Decode As… QUIC** on non-standard ports; never force a QUIC decoder and treat every parsed frame as proof of valid packets.

### 12.3. Inspection Sequence for a QUIC Session

1. **Choose tap, interface, and time window**; sync timestamps with app logs and avoid capture drops.
2. Record **pre- and post-NAT IP/ports**, noting client UDP ports may change; verify target endpoint from DNS or client output.
3. Filter the UDP flow, examine **packet size/direction/rate/time gaps**; confirm both client→server and server→client appear.
4. Identify **Initial/version/Retry/Handshake**; for QUIC v1 with sufficient packets, let Wireshark run Initial decryption.
5. Record **what is actually displayed**: version, DCID/SCID, opaque token, decrypted ClientHello if available; never call encrypted bytes an “HTTP body.”
6. If only encrypted short-header packets appear, state clearly **ACKs/packet numbers/HTTP statuses are unobservable** from this pcap.
7. Combine **HTTP version and status from client**, qlog/server logs, flow logs, or peer captures to verify hops.
8. Conclude up to the last boundary seeing data, listing unverified variables; avoid inferring “QUIC is retransmitting” solely from UDP time gaps.

### 12.4. Example of One PCAP's Limits

```text
Client pcap:
  UDP 192.0.2.10:55010 -> 198.51.100.20:443, multiple 1200 B datagrams
  No returning UDP datagrams seen from server within 5 seconds

Missing information:
  Did the server receive those datagrams?
  Were the packets valid QUIC Initials or other UDP traffic?
  Did a server-side firewall silently drop them?
  Did the server reply to another IP/port?
  Did return NAT/routing shift?
  Did the capture point drop packets or use the wrong filter?
```

**Appropriate conclusion:** “At the client interface and measurement time, outbound UDP datagrams to the noted IP/port were observed; no inbound UDP from the peer was observed under the applied filter.” **Never write:** “QUIC server is broken” or “TLS failed due to cert” without endpoint logs.

## 13. qlog, Endpoint Logs, and Observing Without Decrypting PCAPs

**qlog** is a structured event-logging format QUIC implementations can emit to observe transport/HTTP3 behavior, depending on software and version. It is not “a decrypted pcap file”; qlog is generated by an **endpoint** or system with access to QUIC state.

### 13.1. Data Sources and Purpose

| Source | What It Helps Reveal | Limits |
| --- | --- | --- |
| **Client qlog/QUIC event log** | Connection state, packets sent/received, ACKs/loss, RTT/cwnd, path changes, close reasons | Varies by implementation, log level, and clock; not every event is logged |
| **Server qlog** | Received Initial/Handshake, packet loss, PTO, path validation, server close, stream state | May be missing if packets drop before reaching the process |
| **Server HTTP access log** | URL/path, HTTP status, duration, request ID, protocol | May omit requests if handshake never finished or failed at edge |
| **TLS/QUIC handshake log** | TLS errors, ALPN, certificates, SNI/ECH behavior within permitted scope | May redact details for security; avoid exposing credentials |
| **Firewall/cloud flow logs** | UDP 5-tuple, allow/drop action, byte counts per hop | ACCEPT does not prove QUIC decryption/HTTP success |
| **Network pcap** | Sizes, timing, header metadata, evidence UDP forwarded per boundary | Cannot read encrypted ACKs/streams/HTTP3 without secrets |
| **Browser DevTools/NetLog** | Protocol, timing, request status, some QUIC/net errors | Columns/fields vary by browser; may contain sensitive user data |

### 13.2. Aligning Timestamps Across Asymmetric Data

Suppose client qlog logs “sent QUIC Initial” at 09:10:00.100; edge pcap sees matching UDP at 09:10:00.102; server logs **show no handshake**. “Missing server log” does not prove packets never reached the server process: logging may start post-validation, be sampled, or an edge firewall may drop before the process.

Collect **server edge captures / firewall actions** over the same window and ask:

- Did the edge see the datagram?
- If yes, did firewall/policy pass it to the QUIC listener?
- Did the listener log parser/version mismatches or token validation errors?
- Did the server emit a reply to the right tuple, and did that reply reach the client?

On many systems, qlog timestamps are relative to a local epoch or use different units than pcaps. Check timestamp definitions and **estimate clock offset** before computing cross-host latency.

### 13.3. When Is Authorized Decryption Appropriate?

In an **isolated lab or authorized debug session**, supporting endpoints can export secrets so Wireshark decrypts Handshake/1-RTT. Conceptual workflow:

1. Confirm policy authorizes debugging that specific QUIC session and data scope.
2. Enable logging/secrets per **that QUIC implementation's docs**; never pull keys from live users or production servers automatically.
3. Capture the matching connection pcap; save mappings between session, IP/CID, key log file, and timestamps.
4. Load the key log via Wireshark's TLS secrets setting if format/version matches.
5. Decrypt/verify inside the authorized session; extract only necessary evidence, avoiding exporting unrelated headers/cookies/tokens/response bodies.
6. Disable key logging, restrict access, and destroy secrets per policy after investigation.

**Having a key log does not guarantee complete decryption**: QUIC version, key updates, missing packets, CID context, and parser compatibility still affect output. Never use forged key logs or attempt to “crack” third-party traffic.

## 14. Diagnosing Blocked UDP, QUIC Faults, and TCP Fallback

A website may load over HTTP/2/TCP while HTTP/3/UDP fails, or both may fail due to DNS, routing, or server outages. Work from **identical URL, peer IP, and observation points** while recording the actual protocol:

```mermaid
flowchart TD
    A["HTTP/3 slow or timing out"] --> B["Verify DNS, IP/port, proxy, HTTP version"]
    B --> C{"Did client actually try QUIC?"}
    C -->|Unconfirmed| D["Client HTTP/debug logs or curl --http3-only"]
    C -->|Yes| E["Capture UDP on both sides of boundary"]
    E --> F{"Did server edge receive UDP?"}
    F -->|Not seen| G["Routing, NAT, firewall, UDP policy, captures"]
    F -->|Yes| H["Server QUIC handshake/Retry/qlog"]
    H --> I{"Did 1-RTT and HTTP/3 succeed?"}
    I -->|Not yet| J["TLS/ALPN, MTU, PTO, path validation, app errors"]
    I -->|Yes| K["Compare latency, loss, backend, HTTP status"]
    D --> E
```

**Never enable “allow UDP/443 from everywhere” merely because HTTP/3 timed out.** Policy may intentionally block UDP or route HTTP/3 through a dedicated gateway. Any ACL change requires defining authorized flows and obtaining approval. Nor should you disable QUIC globally before preserving evidence, as browser fallback hides symptoms and masks root cause.

### 14.1. Controlled Evidence Comparison Examples

| Test | Simulated Result | What Can Be Stated | What Cannot Be Stated |
| --- | --- | --- | --- |
| `curl --http3-only` from site A | Timeout | One HTTP/3 probe from site A failed to complete | All Internet UDP/QUIC is broken |
| `curl --http2` from same site A | HTTP `200` | TCP/TLS/HTTP2 to tested endpoint works | Firewall definitely blocks UDP/443 |
| Client pcap shows outbound UDP Initial | Yes | Client emitted datagrams at observation point | Server received and decrypted successfully |
| Server edge pcap shows no inbound in same window | Not seen | Suspect drop before edge/capture point | ISP definitely blocked it before checking NAT/capture |
| Firewall log shows DROP matching tuple/time | Yes | Evidence of block policy on log-emitting device | Policy should be opened without checking access requirements |

When clients/browsers fall back to HTTP/2, users may **see no errors** yet face slower startup, or fast fallback hides issues so monitoring reports only HTTP 200. Always log **per-request HTTP version** plus retry/fallback rates rather than total error rate alone.

## 15. MTU, PMTUD, and QUIC Over VPN/Overlays

QUIC over UDP can be sensitive to **datagram sizes, path MTU, VPN/encapsulation overhead, and ICMP errors**. QUIC v1 initializes paths assuming minimum-size datagrams traverse the path per protocol rules; tunnels with small MTU, fragmentation, or blocked ICMP can disrupt handshakes.

### 15.1. Signals to Separate

| Observation | Testable Hypothesis |
| --- | --- |
| TCP/443 works, HTTP/3/UDP fails to initialize | UDP policy, QUIC listener, 1200-byte datagram/MTU, NAT idle/return |
| Client sends multiple Initials, server logs no receipt | UDP filter, route/NAT, tunnel encapsulation, edge capture |
| Server sends partial replies, handshake stalls | Loss, return routing, MTU, Retry/address validation, TLS/ALPN |
| Small HTTP/3 requests work, large responses hang | MTU/PMTUD, QUIC loss/congestion, flow control, server/backend |
| Only IPv6 fails with HTTP/3 | IPv6 route, ICMPv6 Packet Too Big, QUIC endpoint binding, UDP ACL |
| Fails only when roaming Wi-Fi → 4G | Path validation/migration, NAT rebinding, new UDP policy, new PMTU |

**QUIC v1 requires implementations to handle minimum 1200-byte UDP payloads initially**, yet never infer that all QUIC packets are 1200 bytes or every path has a 1200 PMTU. Subsequent datagrams vary in size; coalescing/padding/offloads alter pcap sizes.

### 15.2. IPv4 and IPv6 Report MTU Differently

- **IPv4:** routers can emit **ICMPv4 Destination Unreachable – Fragmentation Needed (Type 3/Code 4)** if packets exceed MTU with DF set. The source or QUIC stack must pick suitable sizes.
- **IPv6:** routers do not fragment packets in transit; notices use **ICMPv6 Packet Too Big (Type 2/Code 0)** and Path MTU Discovery is essential.
- With **VPNs**, inner IP MTU may be smaller than outer due to IPsec/UDP/GRE/WireGuard or other overlays; measure **exact paths and directions**.
- Never conclude “QUIC packet lost” solely from seeing an MTU ICMP message: match the error to the quoted packet, datagram size, and endpoint QUIC metrics.

### 15.3. Safe Passive Measurements

1. Inspect interface/tunnel MTUs on involved segments and effective routes **without lowering MTU unilaterally**.
2. Capture UDP/443 plus ICMP/ICMPv6 at client and gateway, noting large packets and MTU ICMP errors if present.
3. Compare both sides of the VPN: which datagrams appear at inner ingress yet vanish before outer/peer, and which vanish on the return leg?
4. Collect qlog/transport metrics for **probe timeouts, RTT, packet loss, and path MTU discovery**, if exposed.
5. Verify approved adjustments using **identical small/large HTTP/3 requests**, same endpoint, and same network path.

Never take a TCP MSS like “1360” to directly dictate QUIC UDP datagram size. TCP MSS and QUIC packetization/PMTUD operate differently. Any MTU/UDP filter change on live systems requires a rollback plan and comparable measurements.

## 16. Limitations That Commonly Skew PCAP Analysis

### 16.1. Encrypted Connections Are an Intentional Limitation

If you only have a switch-mirror pcap:

- You have no visibility into HTTP/3 paths/statuses or URL queries inside encrypted 1-RTT.
- You cannot clearly see 1-RTT QUIC ACK frames/packet numbers; you cannot verify data loss, retransmissions, or congestion windows.
- Connection close frames/error reasons sit inside protected payloads; a UDP stream going quiet does not automatically mean “quic transport error.”
- You cannot tell whether the client is waiting on the server or simply idle; **idle is not an error**.

This is a security feature, not “Wireshark captured it wrong” when dissectors withhold payload contents.

### 16.2. Incomplete Captures or Wrong Tap Placement

- Capture started **after handshake**, lacking Initial/CID context for the decoder to track short-header packets.
- Client 5-tuple changed via NAT/migration; static filters drop subsequent traffic.
- Switch mirror sees only one direction or drops packets under peak load.
- Host captures distorted by **UDP GSO/GRO**, checksum offloads, batching, or non-wire timestamps.
- Cloud flow logs use sampling/aggregation or see traffic only after partial policy checks.
- Counting **bytes** at one hop does not equal real application payload due to padding/coalescing and encryption overhead.
- NAT/LB/Proxies alter source/dest IP/port or terminate QUIC and open a new connection; separate each leg.

**No record does not prove a packet never existed.** Before claiming a drop location, inspect capture statistics/dropped packets, interfaces, filters, clocks, and expected tap placement.

### 16.3. Metadata Itself Carries Sensitivity

IPs, ports, timestamps, CIDs, DNS queries, and approximate request sizes can reveal browsing habits or internal architecture even when payloads are encrypted. Retain and share only within required scope. Never guess user identities, target endpoints, or request contents from traffic patterns without direct proof.

## 17. Boundary-by-Boundary Diagnosis: Client → Network → Server

```mermaid
flowchart LR
    C["Client<br/>DNS, HTTP3 result, qlog"] --> A["Client pcap<br/>UDP/ICMP"]
    A --> F["Wi-Fi / FW / VPN / NAT"]
    F --> E["Server edge pcap<br/>UDP/ICMP"]
    E --> Q["QUIC listener<br/>handshake/qlog"]
    Q --> H["HTTP/3 application<br/>status/logs"]
    R["Return path"] -. "Check both directions" .-> F
```

| Last Boundary With Evidence | What Can Be Concluded | Next Check |
| --- | --- | --- |
| Client HTTP logs report QUIC attempt, client pcap sees no UDP | Possible alternate interface, proxy, wrong capture, or client never emitted | Routes/source interface, browser netlog, VPN/proxy |
| Client pcap sees outbound UDP, site gateway sees none | Packets not observed reaching site | Wi-Fi/L2/VLAN, NAT, routing, firewall, filters |
| Site gateway sees UDP, server edge sees none | Suspect WAN/VPN/cloud ingress segment or edge capture | Firewall/flow logs, two-sided pcaps, pre/post-NAT |
| Server edge sees datagrams, QUIC listener logs nothing | Suspect service bind, L4 LB, policy, parser/version, logging gap | Server sockets/listeners, LB routing, parser/error logs |
| Server qlog logs Initial processed and reply sent; client sees none | Suspect return route/NAT/UDP policy or client capture | Server egress, firewall action, client ingress, 5-tuple |
| Client/server confirm QUIC 1-RTT, HTTP/3 returns error | Transport reached established level; app/policy/backend may be faulty | HTTP access logs, request IDs, endpoint qlog, TLS/HTTP status |
| Same request fast over HTTP/2, slow over HTTP/3 | Protocol/path/implementation difference | UDP loss, MTU, fallback, HTTP version, server edge |

When **server qlog sees a request** yet HTTP access logs do not, the request might not have reached HTTP processing: connection close, stream reset, flow control, endpoint logging policy, or app routing. Never blame the “HTTP/3 backend” without an HTTP request event.

## 18. Scenario A — UDP/443 Blocked by Firewall While TCP/443 Works

**Simulated data:** a laptop at site A reaches a URL via `curl --http2` getting HTTP 200. Running a `curl` build with `--http3-only` times out. Client pcap shows outbound QUIC v1 Initial over UDP/443, site firewall logs record `DROP UDP 443` matching source/dest/time, and no server reply appears.

**Grounded conclusion:** site firewall policy dropped UDP/443 for the tested flow; that sufficiently explains why strict HTTP/3 failed to complete. Available data indicates no TLS certificate error.

**Verification action:** policy owners check whether service policy permits QUIC. If an approved rule change is made, retest exact URL/IP/HTTP version, confirming two-way UDP, QUIC handshake, and HTTP response; document rollback. Never open all UDP from the Internet.

## 19. Scenario B — Two-Way UDP Observed, Unknown Whether HTTP/3 Works

**Simulated data:** switch pcap shows multiple two-way UDP/443 datagrams and some QUIC v1 packet headers; no key log or qlog exists. A dashboard logs HTTP 504 during the same hour.

**Known:** two-way UDP datagrams traversed the tap. Some packets match QUIC v1 dissectors. **Unknown:** whether they belong to the HTTP 504 request, whether the QUIC handshake completed, or which backend emitted the HTTP/3 504.

**Next steps:** collect client request ID/HTTP version and server access logs, check routes/proxies/NAT; if authorized, pull qlog matching the connection/timestamp. Never interpret large UDP packets as “HTTP response body downloading.”

## 20. Scenario C — Only HTTP/3 Over VPN Is Slow or Times Out

**Simulated data:** HTTP/2/TCP to the same hostname works; HTTP/3 over VPN is intermittent. Client emits ~1200-byte UDP Initial datagrams, yet the peer edge misses several datagrams; gateway logs show drops related to outer tunnel MTU. Off-VPN, HTTP/3 succeeds.

**Hypothesis:** tunnel encapsulation/MTU or VPN-path UDP policy may be the distinguishing factor. Check inner/outer MTU, ICMP errors, routing paths, UDP filters, and pre/post-tunnel captures.

**Insufficient to conclude:** seeing “slow UDP HTTP/3” alone doesn't prove a PMTU black hole. If ICMPv4 Frag Needed/ICMPv6 Packet Too Big quotes exact datagrams or qlog shows size-dependent loss, the hypothesis strengthens. After controlled adjustment, test both small and large requests with the same hostname/HTTP version.

## 21. Scenario D — Client Changes Network Yet QUIC Can Continue

**Simulated data:** a phone transfers HTTP/3 over Wi-Fi, then switches to cellular. Edge pcap shows the client UDP 5-tuple shift and QUIC CID may also change; the app reports no reconnect.

**Interpretation:** this may be QUIC connection migration or NAT rebinding, though passive pcap alone cannot confirm it. Check client/server path-validation logs, CID events, HTTP stream results, and timelines. If the server sends path-validation challenges/responses, they are **1-RTT encrypted frames**, unreadable in an unkeyed pcap.

**Conclusion to avoid:** “5-tuple changed, so the TCP/QUIC connection definitely reset.” TCP and QUIC identify sessions differently; QUIC can survive path changes when implementations and networks allow.

## 22. Scenario E — Initial Decrypts, Yet No HTTP Appears

**Simulated data:** Wireshark displays QUIC v1 Initial and TLS ClientHello showing client proposed ALPN `h3`; all 1-RTT packets remain encrypted payloads. An analyst says “there is no HTTP request, so the client never sent one.”

**Where is the error?** **Not seeing plaintext HTTP** is expected when 1-RTT is encrypted. Reading ClientHello from public Initial **does not unlock** 1-RTT. Client proposing `h3` also does not prove the server picked `h3`; check client HTTP version/server logs.

**Right step:** capture client protocol results, server handshake/HTTP logs, or endpoint qlog. If content inspection is needed and authorized, use a compatible key log in a lab rather than inferring from missing plaintext.

## 23. Scenario F — UDP Time Gap Mistaken for QUIC Retransmission

**Simulated data:** capture logs identical 1,250-byte UDP datagrams at 10:00:00.000 and 10:00:00.300; an operator claims “QUIC retransmitted after 300 ms.”

**Limits:** equal sizes and a 300 ms gap do not prove two QUIC packets carried identical data, nor reveal packet numbers, ACKs, PTO, or requests. They could be application pacing, keepalives, another response, coalescing, or data recovered in a new packet.

**Verification:** check qlog lost/acked/sent events, packet numbers, encryption levels, stream data, and RTT/PTO for that connection. If qlog confirms packet loss, pair with two-ended captures to find the boundary. Never treat the delta between two UDP timestamps as RTT or RTO.

## 24. Scenario G — IPv6/QUIC Fails While IPv4/QUIC Is Stable

**Simulated data:** hostname has both A and AAAA. IPv4 HTTP/3 completes; when the client picks IPv6, requests hang after a few UDP datagrams. The path traverses a low-MTU IPv6 tunnel with a policy filtering ICMPv6 Packet Too Big.

**Hypothesis:** IPv6 PMTUD is obstructed, or IPv6 routing/UDP policy differs from IPv4. Check v6 source/dest, routes, ICMPv6 Type 2/Code 0, inner/outer MTU, and qlog path metrics. Never conclude “QUIC server lacks IPv6 support” simply because one IPv6 path failed.

**Re-measurement:** pin each address family using a supporting client/curl, **verify actual peer IP and negotiated HTTP version**, using identical URL and payload before/after controlled changes.

## 25. Decision Matrix From Passive Traces

| Trace | Minimum Safe Statement | Unproven | Next Source/Point to Check |
| --- | --- | --- | --- |
| Outbound UDP/443 with no inbound | No UDP reply observed at tap | Whether server received it or where UDP dropped | Server edge pcap, firewall/NAT logs |
| Long-header QUIC v1 Initial | Initial seen per dissector; some metadata visible | Whether TLS handshake completed | Client/server handshake logs |
| Retry packet | Server/edge likely requesting token validation | Successful user authentication | QUIC Retry/connection logs |
| TLS ClientHello decrypted from Initial | Client proposed specific TLS/ALPN options | Whether server chose ALPN or HTTP request was sent | Endpoint TLS/HTTP logs |
| 1-RTT short-header traffic | Traffic recognized from later phase | HTTP status, ACK ranges, close codes | qlog / endpoint logs |
| Repeated identical-size UDP packets | Similar sizes and timings | Retransmission or packet loss | qlog sent/lost/ack events |
| 5-tuple/CID change | Tuple/header metadata changed | Successful migration vs. reconnect | Path validation/migration logs |
| Spin-bit pattern | Potential RTT signal present | Exact RTT or congestion | Endpoint RTT metrics |
| Flow log ACCEPT | Policy at logged hop allowed flow | QUIC decryption/HTTP3 request success | Listener/qlog/access logs |
| ICMP Packet Too Big | Path reported MTU limit for quoted packet | All UDP fails due to MTU | MTU/encap, qlog, 2-ended pcaps |
| HTTP/2 works, HTTP/3 fails | Empirical difference between protocol paths | Exclusively a UDP firewall issue | Flow/QUIC/TLS/MTU logs |
| No HTTP path visible in pcap | Payload encrypted, observation limited | Client never sent a request | Client/server HTTP logs |

## 26. Diagnostic and Handoff Report Template

```text
Incident ID / ISO 8601 timestamp with timezone:
Specific symptom (HTTP error, timeout, fallback, latency):
Client and server/edge IDs, OS, client/curl/browser versions:
Hostname / DNS A, AAAA, HTTPS/SVCB / proxy, VPN:
Actual protocol (HTTP/1.1, HTTP/2, HTTP/3) and confirmation method:
Source/dest IP, UDP port, interface, 5-tuple at each hop:
Pre/post-NAT; potential rebinding/migration:
QUIC version, long-header types, CID (only when permitted to store):
Initial decrypted? Proposed ClientHello/ALPN? ECH potentially active?
Endpoint Handshake/Retry/TLS/ALPN results:
Client HTTP status / curl exit / request ID:
Client pcap: datagram count, size, direction, timing, capture drops:
Site gateway/FW/VPN logs: rule/allow/drop, ICMP, MTU:
Server edge pcap: inbound/outbound UDP matching tuple:
Server qlog: handshake, packets sent/received/lost, PTO, RTT, migration:
HTTP access logs: path/status/duration if available and authorized:
Compared HTTP/2/TCP vs. HTTP/3/UDP on same hostname/IP?:
Last point with direct observation data:
Encrypted items unreadable from pcap:
Supported hypotheses / falsifying evidence:
Remaining limits (NAT, clocks, keys, captures, policy):
Authorized change, rollback, owner:
Retest results on identical URL/size/version/path:
```

### Writing a Standard-Meeting Conclusion

A quality conclusion never dresses inferences up as facts. Example:

> “From client C, `curl --http3-only` timed out on URL X, while HTTP/2/TCP to the same hostname succeeded. Client pcap recorded outbound QUIC v1 Initial over UDP/443 with no inbound datagrams during the window; site firewall logs show UDP/443 drops matching tuple and time. Server-side logs are not yet available. Primary hypothesis is site firewall policy blocking QUIC; there is no evidence of QUIC TLS or HTTP/3 backend faults.”

This is an actionable handoff for policy administrators, unlike “QUIC broke because of encryption” or “server is slow.”

## 27. Practice Labs and Self-Check Questions

Practice inside an **isolated lab** or authorized system. Never export user QUIC/TLS traffic secrets, expand capture scope beyond intent, or intentionally attack UDP/QUIC endpoints.

### Exercise 1 — Classifying Visible Data in a PCAP

A pcap shows only UDP datagrams, IP/ports, sizes, and timestamps; Wireshark recognizes several QUIC v1 long-header packets with no key log.

**Task:** list three pieces of information recordable directly and three that **cannot** be concluded.

**Suggested answer:** you can record IP/port/direction, sizes/timings, and recognized long-header versions/CIDs. You cannot confirm HTTP method/path/status, 1-RTT ACK ranges, or packet loss from the pcap alone.

### Exercise 2 — Why Can Initial Expose ClientHello?

**Task:** explain why Wireshark can decrypt QUIC v1 Initial without a key log, yet still cannot read HTTP/3 responses.

**Hint:** QUIC v1 Initial keys derive from DCID and the public version salt, letting decoders decrypt Initial given complete packets. Handshake/1-RTT application secrets do not derive publicly from Initial, and HTTP/3 runs inside encrypted QUIC streams.

### Exercise 3 — ALPN and ECH

Decrypting Initial shows ClientHello proposing ALPN `h3` and a server name. Is concluding “the client definitely called that exact domain over HTTP/3” solid?

**Answer:** not yet. The client only **proposed** ALPN; the server may not pick `h3`. ECH can mask the real hostname, and Initial does not prove an HTTP request arrived. Check endpoint protocol and TLS/HTTP logs.

### Exercise 4 — Is One UDP Datagram One QUIC Packet?

**Task:** state two reasons you cannot count UDP datagrams as the number of QUIC packets/requests.

**Answer:** QUIC can coalesce multiple packets into a single UDP datagram, and tap-level UDP GSO/GRO can alter how packets appear; furthermore, each QUIC packet can carry multiple frames/stream data or pure control info rather than matching HTTP requests 1:1.

### Exercise 5 — Diagnosing UDP Drops

HTTP/2/TCP returns `200`; `HTTP/3-only` times out; client pcap shows outbound Initial; site firewall logs `DROP UDP/443` matching tuple/time.

**Task:** state the minimal conclusion, supplementary checks, and actions to avoid.

**Answer:** evidence shows UDP/443 was blocked by that policy. Check server edge pcap and whether policy permits HTTP/3; if authorized to alter the rule, remeasure protocol/status. Never blindly open “allow all UDP” or alter DNS.

### Exercise 6 — Packet Loss or Application Pause?

Pcap shows two equal-size UDP datagrams 400 ms apart; no key log exists. Can you report “PTO 400 ms, 1 packet lost”?

**Answer:** no. Packet numbers, ACK/loss state, and encrypted frame contents are unknown; the gap could be app idle, pacing, or another event. You need qlog sent/received/lost, RTT/PTO, and application timelines.

### Exercise 7 — Migration or Reconnect?

A client switches from Wi-Fi to cellular, changing the UDP 5-tuple, yet the HTTP download finishes error-free. Does that prove one QUIC connection persisted?

**Answer:** not yet; the app result could be preserved via reconnect/retry. Inspect client/server connection IDs, path validation/migration logs, qlog, or reliable session IDs. CIDs can rotate for privacy and are not always self-describing on short headers.

### Exercise 8 — QUIC and VPN MTU

HTTP/3 over VPN fails on large datagrams while HTTP/2 works cleanly; gateway logs ICMPv4 Type 3/Code 4 for DF packets.

**Task:** what should you check before changing MTU?

**Answer:** log the quoted packet, reported MTU, ICMP emitter source, inner/outer tunnel MTUs, forward/return paths, whether the client received ICMP, and qlog size-dependent loss; verify it matches the QUIC flow. Adjust MTU/UDP policy only with a plan and retest.

### Exercise 9 — Does Technical Ability to Decrypt Mean Authorization?

In production, an investigator proposes enabling key logging for all customers so Wireshark can read HTTPS/3.

**Answer:** inappropriate by default. Secrets and decrypted payloads can be highly sensitive; this requires explicit authorization, narrow scope, approval, controlled storage, or choosing endpoint qlog/aggregate logs that expose no payload content.

### Exercise 10 — HTTP/3 Status Exists Yet Mirror Shows No QUIC?

Server logs show HTTP/3 `200`; a LAN switch pcap shows zero UDP/443.

**Answer:** do not immediately declare server logs wrong. The client might take another path, a proxy/CDN might terminate QUIC at the edge, the mirror might sit off-path, traffic might use another UDP port, or filters/NAT might hide it. Confirm actual topology/5-tuple and tap placement first.

### Quick Check Questions

1. **Does UDP have ACKs/retransmissions like TCP?** No; QUIC implements reliability/loss recovery above UDP.
2. **Is QUIC v1 Initial encrypted?** Yes, though Initial keys derive from public info tied to version and DCID.
3. **Does decrypting Initial let you read HTTP/3 URLs?** No; HTTP/3 runs inside encrypted 1-RTT streams.
4. **Are 1-RTT packet numbers plaintext on the wire?** No; QUIC header protection masks packet numbers.
5. **Can SACK and `tcp.analysis.retransmission` directly diagnose HTTP/3/QUIC?** No; those are TCP concepts/filters.
6. **Does QUIC retransmit the exact lost packet number?** No; data is resent inside a new packet with a new packet number.
7. **Does two-way UDP/443 prove HTTP `200`?** No; endpoint HTTP results/logs are required.
8. **Does a 5-tuple change definitely mean QUIC reconnected?** No; it could be NAT rebinding/migration.
9. **Does the spin bit always give exact RTT?** No; it is an optional/limited signal that may be disabled or noisy.
10. **Does HTTP/2/TCP success confirm HTTP/3/UDP works?** No; transport paths and policies may differ.
11. **Does a flow log ACCEPT mean the QUIC server received app data?** No; it only states the action at that log point.
12. **If Wireshark lacks a key log, can you conclude QUIC has no ACKs?** No; ACK frames can reside inside encrypted payloads.

## 28. Completion Criteria for an Encrypted QUIC Investigation

A quality report must specify:

1. **What did the app actually use?** HTTP/3/QUIC or HTTP/2/TCP, confirmed via client/server logs rather than guessed from UDP/443?
2. **What is direct data?** IP/ports, sizes, timestamps, directions, version/long headers/CIDs, and which Initial fields actually decrypted; record tap placement/NAT.
3. **What was encrypted?** Packet numbers, ACK ranges, stream contents, 1-RTT HTTP/3 headers/bodies/statuses, error frames; never fill in unseen values.
4. **Did the handshake succeed?** Confirmed by endpoint logs or HTTP output, or only Initial/Retry/two-way UDP seen?
5. **Are loss/RTT/latency measurable?** Without qlog/endpoint metrics, state clearly you have only UDP timings and limited inferences.
6. **Were TCP/HTTP2 and UDP/HTTP3 compared properly?** Record hostname/IP/version, proxies, VPN, request sizes, timing, and fallback.
7. **Were forward/return paths isolated at two points?** Client, site firewall/VPN/NAT, server edge, QUIC listener, and HTTP app cross-checked.
8. **Were security risks controlled?** Key logs/qlog/pcaps collected only within scope, exposing no unnecessary secrets or personal data.
9. **After remediation, did the originally failing request succeed?** Verify exact HTTP version/status, latency, same path/peer, or explain differences.

A solid conclusion may simply read: **“Client emitted QUIC v1 Initial over UDP/443 and the gateway forwarded it; the server-edge pcap did not observe a matching datagram. There is no proof the server QUIC listener received the packet, so inspect the WAN/cloud ingress leg and capture completeness; HTTP/3 status or ACKs/loss cannot be read from this encrypted pcap.”** Such a conclusion sets verifiable follow-up steps and avoids false guesses from encryption.

The spirit of **NETWORK_TROUBLESHOOTING** is **verifying each observation boundary and recognizing the limits of your tools**. QUIC makes content and many transport mechanics more private on the wire; therefore combine visible metadata, endpoint logs/qlog, DNS/IP/routing, UDP/TCP/TLS/HTTP probes, and multi-point packet captures before naming a root cause or changing configurations.
