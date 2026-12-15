# ALPN and Negotiating HTTP/2 or HTTP/3 in TLS and QUIC

## 1. Why Does an HTTPS Connection Need Application-Protocol Negotiation?

When a user opens `https://portal.example.com`, establishing a successful TLS connection **does not by itself dictate** whether both parties will speak **HTTP/1.1, HTTP/2, or HTTP/3**. Each HTTP version represents and transports messages differently. If a client sends binary HTTP/2 frames while the server expects HTTP/1.1 syntax, the two peers will not understand each other, even when TLS is set up properly and the certificate is valid.

**Application-Layer Protocol Negotiation (ALPN)** is a TLS extension standardized in **RFC 7301**. It lets the client advertise the application protocols it supports so the server can select one shared protocol during the secure handshake. Examples:

- `http/1.1`: HTTP/1.1 over a TLS connection on TCP.
- `h2`: HTTP/2 over a TLS connection on TCP.
- `h3`: HTTP/3 over QUIC, with the TLS 1.3 handshake integrated into QUIC.

ALPN **is not an HTTP header**, does not encrypt HTTP data in place of TLS, and is not a mechanism to auto-detect whether every network path supports QUIC. It is an **application-protocol negotiation signal** bound to a specific secure connection.

In the **Security Network Security** module, understanding ALPN helps operations teams design **firewalls, WAFs, reverse proxies, CDNs, TLS termination, IDS/IPS, and monitoring systems** accurately. A service may accept HTTP/3 from the Internet yet connect to its origin over HTTP/2 or HTTP/1.1; inspecting one hop is insufficient to conclude the entire path uses the same protocol.

### Learning Objectives

After this lesson, learners can:

1. Explain how ALPN operates in **TLS 1.2, TLS 1.3, and QUIC**.
2. Distinguish **HTTP/2 over TCP/TLS** from **HTTP/3 over UDP/QUIC/TLS 1.3**.
3. Understand the interplay of **ALPN, SNI, DNS HTTPS/SVCB records, Alt-Svc, and certificate validation**.
4. Analyze fallback behavior, visibility limits, and risks at **CDNs, WAFs, load balancers, and origins**.
5. Test clients/servers, design telemetry, and respond when HTTP/3 fails or TLS/ALPN diverges from policy.

## 2. Placing ALPN in the Right Protocol Stack

A web connection typically travels one of two common paths:

```text
HTTP/2:
  HTTP/2 frames
       ↓
  TLS 1.2 or TLS 1.3 (configured compatibly)
       ↓
  TCP
       ↓
  IP / Ethernet / Wi-Fi / ...

HTTP/3:
  HTTP/3 frames and QPACK
       ↓
  QUIC streams + QUIC connection management
       ↓
  TLS 1.3 handshake/key derivation integrated into QUIC
       ↓
  UDP
       ↓
  IP / Ethernet / Wi-Fi / ...
```

**Do not think of HTTP/3 as “HTTP/2 changing ports from TCP to UDP.”** HTTP/3 has its own frame/stream mapping and header compression mechanism, built atop **QUIC** rather than TCP. QUIC uses **TLS 1.3** mechanisms for handshaking, authentication, and key derivation, rather than wrapping standard TLS records over UDP like a TCP connection.

| Component | Problem Solved? | Selects HTTP Version? |
|---|---|---|
| **DNS A/AAAA** | Finds destination address | No |
| **DNS HTTPS/SVCB** | Advertises service info and available parameters per design | Assists protocol discovery; **does not replace final ALPN decision** |
| **TCP** | Ordered byte-stream transport | No |
| **UDP** | Datagram transport | No |
| **TLS** | Handshake, peer authentication, and encryption/integrity | Carries ALPN when used |
| **ALPN** | Selects shared application protocol | Yes: `h2`, `http/1.1`, or `h3` depending on transport |
| **QUIC** | Transports multiplexed streams, manages connections, packet loss recovery, and integrates TLS 1.3 | Uses ALPN to select applications such as HTTP/3 |
| **HTTP/1.1, HTTP/2, HTTP/3** | Request/response model, headers, and body | Is the selected protocol |

A client may support all three protocols yet **cannot send HTTP/3 over a TCP socket** after ALPN selects `h2`. The connection transport and selected protocol must **align simultaneously**.

## 3. How Does ALPN Work?

### 3.1. Client Proposes, Server Selects

The client sends a list of **ALPN protocol identifiers** it supports inside **ClientHello**. An HTTP client over TCP might offer:

```text
ClientHello:
  ALPN protocols offered:
    - h2
    - http/1.1
```

Based on its capabilities and policy, the server selects **one protocol** present in the client's list. If `h2` is chosen, the application connection behind TLS must genuinely speak HTTP/2. If `http/1.1` is chosen, both sides speak HTTP/1.1.

**The client's listing order does not force the server to pick the first entry.** The server makes its choice according to configuration, capability, and common protocols; implementations may differ in precedence.

### 3.2. Where ALPN Responses Appear in TLS 1.2 and TLS 1.3

| TLS Version | Client Offers | Server Announces Selection |
|---|---|---|
| **TLS 1.2** | ALPN extension in ClientHello | ALPN extension in **ServerHello** |
| **TLS 1.3** | ALPN extension in ClientHello | ALPN extension in **EncryptedExtensions** |
| **QUIC with TLS 1.3** | TLS 1.3 handshake carried in QUIC CRYPTO frames, with ALPN | Server selects via TLS 1.3 **EncryptedExtensions** inside QUIC |

The ALPN selection is part of the **TLS handshake authenticated upon handshake completion**, not the outcome of an HTTP header or arbitrary DNS packet.

**Observation difference:** in TLS 1.3, the selection sits inside protected EncryptedExtensions. A passive on-path IDS may see what the client *offered* under certain conditions, **but will not necessarily see the final choice** without telemetry at the endpoint/TLS termination point. ECH or proxy/tunnel setups can further limit externally visible fields.

### 3.3. What Happens When There Is No Common Protocol?

Per the ALPN model, the server may terminate the handshake with a fatal **`no_application_protocol`** alert if no matching protocol exists for a connection requiring negotiation. Some implementations/configs may **omit ALPN**, leaving applications to rely on separately defined protocol rules or perform connection fallback per product capability.

Therefore distinguish:

- **No common protocol:** can result in negotiation failure.
- **Server lacks support or does not advertise ALPN:** no ALPN selection occurs; behavior depends on the application protocol and client.
- **Server selects HTTP/1.1 even though client offered `h2`:** not necessarily a security flaw if policy permits it.
- **Client requests `h3` yet QUIC cannot reach the server:** this is a *connectivity/transport* issue before QUIC ALPN even applies.

In systems strictly requiring HTTP/2 or HTTP/3, avoid silently falling back to another protocol without **acceptance rules and testing**. In systems serving general browsers, well-designed fallback preserves availability.

## 4. ALPN Is Not SNI, TLS Version, Cipher Suite, or HTTP Host

These fields appear close together during connection setup yet serve distinct roles:

| Mechanism | Primary Question | Example |
|---|---|---|
| **SNI (Server Name Indication)** | Which server hostname does the client want so the server picks the right config/certificate? | `portal.example.com` |
| **ALPN** | Which application protocol will both sides speak on this connection? | `h2` |
| **TLS version** | Which TLS features and rules apply? | TLS 1.3 |
| **Cipher suite / key agreement** | Algorithms used to protect data/derive keys in TLS | Appropriate AEAD suite |
| **Certificate validation** | Did the endpoint verify the identity/trust chain for the target host? | SAN, issuer, trust chain |
| **HTTP `:authority` / `Host`** | Which HTTP origin is the request targeting? | `portal.example.com` |
| **Alt-Svc / HTTPS RR** | Which alternative endpoint or transport can the client discover? | Advertising `h3` on port 443 |

**SNI does not prove a certificate is valid**; clients must still validate the certificate against hostname and trust policy. **ALPN does not authenticate a domain**; it chooses the protocol alongside/during secure channel setup.

With CDNs and reverse proxies, note also that **SNI on client→edge** can differ from **SNI on edge→origin**, and ALPN selections on the two connections are independent. Never treat self-declared client HTTP headers as the source of truth replacing TLS results and proxy routing checks.

## 5. How Is HTTP/2 Negotiated via ALPN?

When connecting via **HTTPS over TCP**, a client may propose `h2` and `http/1.1`. If the server selects `h2`, both sides behind TLS communicate using the **HTTP/2 connection preface, SETTINGS, and HTTP/2 frames**.

```mermaid
sequenceDiagram
    participant C as HTTPS client
    participant S as TLS + HTTP server
    C->>S: TCP handshake
    C->>S: TLS ClientHello + ALPN [h2, http/1.1]
    S-->>C: TLS handshake selects h2
    Note over C,S: Verify certificate and complete TLS
    C->>S: HTTP/2 connection preface + SETTINGS
    S-->>C: HTTP/2 SETTINGS and response frames
    C->>S: HTTP/2 requests over multiplexed streams
```

In TLS 1.3, the ALPN selection message sits inside **EncryptedExtensions**; the diagram condenses the handshake for readability.

### 5.1. Why Is HTTP/2 Not Simply Compressed HTTP/1.1?

HTTP/2 features:

- **Binary framing** instead of traditional HTTP/1.1 text request lines and headers.
- **Multiplexing** multiple logical streams over **a single TCP connection**.
- **HPACK** for HTTP header field compression.
- Stream prioritization/flow control with capabilities and limits depending on version/implementation.

These differences require client and server to **agree on the protocol right before exchanging HTTP messages**. If the server picks `http/1.1`, the client must send valid HTTP/1.1 requests instead of HTTP/2 frames.

### 5.2. Does HTTP/2 Require TLS 1.3?

**No.** HTTP/2 over TLS can be deployed with **TLS 1.2** meeting HTTP/2's TLS/cipher suite requirements, or TLS 1.3 when both peers support it. Never equate “HTTP/2 = TLS 1.3.”

At the same time, the HTTP/2 standard imposes TLS 1.2 rules and restrictions, so do not assume **any legacy cipher suite works with `h2`**. In operations, select modern TLS profiles matching organizational policy and client capabilities; never re-enable weak protocols/ciphers simply because a legacy client cannot speak HTTP/2.

### 5.3. Cleartext HTTP/2: `h2c`

`h2c` is the identifier for **HTTP/2 over TCP without TLS** in architectures/mechanisms that support it, not an ALPN identifier for HTTP/2 over HTTPS. Some internal apps may use cleartext HTTP/2 via **prior knowledge** or relevant upgrades, depending on implementation.

**Do not confuse `h2` with `h2c`.** For Internet-facing services and sensitive data, never expose `h2c` publicly just because HTTP/2 is supported. If cleartext is genuinely used internally, assess **trust boundaries, network isolation, service mesh/mTLS, and compliance requirements**.

## 6. HTTP/3: QUIC + TLS 1.3 + ALPN `h3`

**HTTP/3 (RFC 9114)** maps HTTP semantics onto **QUIC**, a transport usually running over **UDP**. QUIC delivers multiple independent logical streams within a connection, integrating TLS 1.3 security features plus packet loss/flow control mechanisms.

For **standard HTTP/3**, the endpoint needs a **valid QUIC connection** and negotiates application **`h3`** via ALPN inside the TLS 1.3 handshake carried by QUIC.

```text
Client                    Edge HTTP/3 server
  |                             |
  |---- UDP / QUIC Initial ---->|
  |    TLS ClientHello          |
  |    ALPN: h3                 |
  |<--- QUIC handshake ---------|
  |    TLS 1.3 selects h3       |
  |                             |
  |==== QUIC 1-RTT traffic =====|
  |    HTTP/3 streams, frames  |
  |    QPACK header fields     |
```

**QUIC does not run over TCP.** HTTPS port `443` may require **TCP/443** for HTTP/1.1/HTTP/2 and **UDP/443** for HTTP/3. A firewall allowing TCP/443 while blocking UDP/443 can let web traffic run smoothly over `h2` while **`h3` fails to establish**.

### 6.1. How Is TLS 1.3 Integrated?

QUIC uses the **TLS 1.3 handshake and key schedule**, yet QUIC itself handles packet protection and transports handshake messages in **CRYPTO frames**. Saying “QUIC = TLS records sent over UDP” is inaccurate.

QUIC uses the handshake to:

1. Negotiate cryptographic parameters and authenticate peers.
2. Negotiate the application via ALPN, typically `h3` for HTTP/3.
3. Derive keys to protect QUIC packets.
4. Negotiate transport parameters needed by QUIC.

**TLS 1.3 is a mandatory foundation of QUIC under current QUIC standards**; there is no standard HTTP/3 path built by putting TLS 1.2 onto UDP.

### 6.2. Why Not Just Change ALPN `h2` to `h3`?

Because:

- `h2` uses framing, HPACK, and multiplexing over **TCP**.
- `h3` uses **QUIC streams**, control streams, and **QPACK** with HTTP/3 framing.
- Connection lifecycle, retransmission, packet ordering, and flow control belong to different transport layers.
- Session counts, termination points, and firewall/IDS visibility also change.

A server supporting both must have **receivers for TCP/TLS and UDP/QUIC** (possibly in the same edge product), not merely add the string `h3` to the TCP/TLS ALPN list.

## 7. How Does a Client Know a Server Supports HTTP/3?

**ALPN selects the protocol on an active connection**, yet to initiate QUIC the client must learn it can try an **HTTP/3-capable endpoint**. Common mechanisms:

### 7.1. HTTP Alternative Services (Alt-Svc)

A server serving HTTPS over HTTP/1.1 or HTTP/2 can announce that the origin also offers an **alternative service** via HTTP/3:

```http
HTTP/2 200
alt-svc: h3=":443"; ma=86400
content-type: text/html
```

Meaning:

- `h3` identifies the advertised **protocol identifier**.
- `":443"` states the alternative service endpoint uses port 443 per `Alt-Svc` syntax.
- `ma=86400` indicates a **max-age of 86,400 seconds (one day)** in this example; not a mandate forcing every client onto `h3`.

Supporting clients may **cache this info** and attempt a QUIC connection to the alternative service on a subsequent connection. Clients are **not forced** to switch immediately or succeed if UDP is blocked, the server lacks support, certificates are invalid, or client policy disallows it.

**Alt-Svc does not unconditionally alter the HTTP origin.** Using an alternative service must obey origin models, server/certificate validation, and standard/implementation safety conditions, preventing arbitrary headers from redirecting resources to unrelated entities.

### 7.2. DNS HTTPS/SVCB Resource Records

The **HTTPS resource record (RFC 9460)** based on SVCB can advertise connection parameters for an HTTPS service, including **ALPN protocol support** and endpoint details per record rules.

Syntax illustration (**not a real enterprise DNS zone**):

```dns
example.com.  300  IN  HTTPS  1  .  alpn="h3,h2"
```

When clients and resolvers support the relevant mechanism, the record helps clients **discover `h3` early** without waiting for an HTTP response containing `Alt-Svc`. However:

- The record must be resolved and parsed properly by type/parameters.
- The client still needs to establish **QUIC/TLS 1.3 and negotiate `h3` cleanly**.
- Some clients, OSes, resolvers, enterprises, or DNS policies may not use the record.
- Absence of an HTTPS RR **does not prove** the server lacks HTTP/3 support.
- HTTPS RRs do not replace **certificate validation**, ALPN handshakes, or origin authentication.

### 7.3. Client Caching and Fallback Capability

A client that previously visited an origin might have cached `Alt-Svc`, an HTTPS RR, or prior knowledge of HTTP/3 support; a fresh client on another network may start on HTTP/2 first. Thus two machines hitting the same URL may **use different protocols** without conflicting server configs.

**Takeaway:** `Alt-Svc` and HTTPS RRs are **discovery signals**, whereas ALPN is the **negotiated protocol outcome of a specific session**.

## 8. Flow: HTTP/2 → Advertising HTTP/3 → Using QUIC

```mermaid
sequenceDiagram
    participant C as Browser / HTTPS client
    participant E as CDN / Edge
    participant D as DNS resolver
    C->>D: Resolve origin (A/AAAA, possibly HTTPS RR)
    D-->>C: Addresses and metadata if present
    C->>E: TCP + TLS ClientHello (h2, http/1.1)
    E-->>C: ALPN selects h2
    C->>E: GET / over HTTP/2
    E-->>C: Response + Alt-Svc: h3=":443"
    Note over C: Client may cache alternative service
    C->>E: UDP + QUIC/TLS 1.3, ALPN h3
    E-->>C: Authenticate QUIC/TLS, select h3
    C->>E: Request over HTTP/3 stream
    E-->>C: Response over HTTP/3
```

This is **one illustrative flow**, not a mandatory path for every client. Clients supporting DNS HTTPS RRs can try `h3` earlier; clients lacking `h3` support or behind blocked UDP can **stay on `h2`**. Browsers and CDNs apply their own parallel-racing algorithms, caches, and timeouts.

### 8.1. Distinguishing Three Decision Points

1. **Discover:** client learns the endpoint may support `h3` from `Alt-Svc`, DNS HTTPS RR, or cached metadata.
2. **Connect:** client tries UDP/QUIC and TLS 1.3; network permits or drops it.
3. **Negotiate:** both endpoints on the QUIC connection pick ALPN `h3`; only then do they speak HTTP/3.

A successful `Alt-Svc` header proves only the **advertisement** step. It does not prove client devices actually used HTTP/3.

## 9. Comparing HTTP/1.1, HTTP/2, and HTTP/3 Operationally

| Criterion | HTTP/1.1 | HTTP/2 | HTTP/3 |
|---|---|---|---|
| Common transport with HTTPS | TCP | TCP | QUIC over UDP |
| Web channel security | TLS when using HTTPS | TLS when using HTTPS; separate cleartext modes outside HTTPS ALPN scope | TLS 1.3 integrated inside QUIC |
| ALPN identifier | `http/1.1` | `h2` | `h3` |
| Transmission unit | Requests/responses in text-oriented syntax | Binary frames and streams | HTTP/3 frames over QUIC streams |
| Header compression | None per HPACK/QPACK | **HPACK** | **QPACK** |
| Multiplexing requests | Limited by connection model and client | Yes, over a single TCP connection | Yes, over QUIC streams |
| Packet-loss impact | Per TCP and connection | **TCP-level HOL blocking** affects multiple streams in same connection | Reduces cross-stream ordering dependency on packet loss; flow control/dependencies still exist |
| Ports required | TCP HTTPS port | TCP HTTPS port | UDP QUIC port, usually UDP/443 |
| Monitoring/packet parsing | HTTP/1.1 after TLS termination | HTTP/2 framing after TLS termination | QUIC/HTTP/3-aware tooling or termination logs |
| Legacy device support | Broad | Fairly broad | Requires QUIC/HTTP/3 and compatible networks |

### 9.1. Head-of-Line Blocking Does Not Disappear Completely

HTTP/2 multiplexes many streams yet remains bound to an **ordered TCP byte stream**. A lost TCP packet can stall subsequent data for the entire connection, delaying delivery to other HTTP/2 streams.

QUIC carries data across **independent streams**, so losing data on one stream typically does not force other streams to wait the same way TCP does. Still, QUIC/HTTP/3 remains subject to **congestion control, flow control, application dependencies, and QPACK dynamic table references**; never advertise HTTP/3 as “never experiencing HOL blocking or latency.”

### 9.2. Faster Is Not Always True

HTTP/3 can deliver significant gains on networks with **latency/loss/mobility** or frequent reconnects, yet HTTP/2 can outperform it when:

- UDP is throttled or blocked.
- The QUIC stack, CPU, or network path is not tuned.
- Middleboxes, NATs, or PMTU cause packet drops.
- A page loads assets across many origins with differing dependencies.
- CDN/ISP performance varies across regions and devices.

**Protocol negotiation is part of performance tuning, not an SLO guarantee.** Measure against real traffic.

## 10. ALPN and Integrity of Protocol Negotiation

Once a TLS handshake completes validly, the ALPN negotiation is bound into the handshake's authentication process. This differs substantially from a client reading an unauthenticated HTTP header and trusting whatever protocol the server claims.

Still, limits apply:

- **The chosen protocol is only as secure as its configuration and implementation.** Picking `h2` does not eliminate parser bugs, HTTP request smuggling across proxy chains, or application flaws.
- **Certificate validation remains mandatory.** A matching `h3` ALPN does not verify the endpoint belongs to the intended domain.
- **Legitimate client fallback** may yield a different runtime protocol than preferred, especially when UDP is blocked.
- **Proxies/TLS interception** may split TLS sessions; each session enforces its own ALPN and certificate policy.
- **ALPN is not authorization.** Choosing HTTP/3 never determines which principal may read data.

### 10.1. Is Downgrading to HTTP/2 Always an Attack?

**No.** If UDP/443 is blocked by a firewall, a client may fall back to HTTP/2 over TCP/443 to keep the service working. That can be **intentional fallback**.

However, an unexpected drop in `h3→h2` ratio can be an **operational/security signal** warranting investigation: a new firewall rule, provider issue, misconfigured `Alt-Svc`, WAF lacking `h3` support, TLS/QUIC errors, or on-path interference. Never diagnose a **downgrade attack** merely from seeing `h2`.

When policy strictly **mandates a protocol version**, server/client must enforce it at the endpoint and verify via tests—not rely on `Alt-Svc` advertisement headers.

## 11. 0-RTT in TLS 1.3/QUIC: Performance vs. Replay Risk

**0-RTT (early data)** lets a client holding valid resumption context send application data earlier on a subsequent connection. In QUIC, this is often discussed alongside HTTP/3 for lowering latency on repeat connections.

**Critical security point:** early data has **different anti-replay properties than post-handshake data**. Some 0-RTT data may be replayed under conditions the application must evaluate, depending on implementation and anti-replay controls.

### 11.1. Operations Requiring Caution

| HTTP Action | Risk if Replayed | Policy Recommendation |
|---|---|---|
| Public GET resource with zero side effects | Usually easier to control | Can consider per server/client policy and data sensitivity |
| Poorly designed GET with side effects | Can trigger duplicate actions | Fix application semantics; never permit early data |
| Payment or order-creation POST | Risk of duplicate transactions | Never process unchecked over 0-RTT; use idempotency keys and app protections |
| Changing passwords, roles, sensitive data | State/authorization risks if replayed | Wait for full handshake completion and full authn/authz |
| Protected idempotent write API | Depends on business logic and replay window | Consider only with explicit policy and thorough testing |

**HTTP status `425 Too Early`** can be used by servers to tell clients to retry via normal mechanisms when declining to process early data for replay concerns. Do not emit 425 arbitrarily or assume every client retries identically; test per SDK/browser.

### 11.2. 0-RTT Does Not Speed Up Every Request

A brand-new client connecting for the first time lacks resumption state for 0-RTT. Cache/resumption policies, key rotation, server config, replay defenses, QUIC versions, and client support all affect real-world usage.

A safe default for sensitive APIs is **rejecting early data for state-changing actions lacking vetted anti-replay**. Never enable 0-RTT solely because synthetic connection benchmarks show lower latency.

## 12. QUIC, Anti-Amplification, and DoS Resilience

HTTP/3 uses UDP as transport. This alters how **rate limits, connection tracking, anti-spoofing, and DDoS mitigation** must be designed.

### 12.1. QUIC Address Validation and Amplification Limits

QUIC incorporates **address validation** mechanisms, such as tokens/Retry where used, to curb servers being abused to blast large responses toward spoofed source addresses. Prior to address validation, QUIC caps data a server may send at **at most three times the bytes received** under QUIC's anti-amplification rule where applicable.

This is a **reflection/amplification mitigation before validation**, not immunity against all DDoS:

- Servers still consume CPU/memory/pps processing new connections.
- Traffic from real sources or botnets can still saturate bandwidth.
- Retry/address validation can affect user experience and latency.
- WAF/edge still requires capacity, rate controls, bot defenses, and upstream DDoS providers.

### 12.2. Managing QUIC at Firewalls and IDS/IPS

Appliances analyzing only TCP/HTTP/2 may not understand **QUIC packets and HTTP/3 streams**. For enterprise networks:

- Review edge and egress UDP/443 policies intentionally.
- Do not blindly label “UDP/443 is malicious” for every network, yet restrict per policy and approved egress paths.
- Place telemetry at **QUIC termination/CDN/WAF** when HTTP request context is needed.
- Track drops, pps, connection attempts, retry rates, TLS errors, stream errors, and SLOs.
- Avoid blocking solely based on ALPN strings in ClientHello when data is untrusted or incomplete.

A firewall allowing HTTP/2 on TCP/443 while blocking browsers from HTTP/3 must be understood as a **policy choice**, not automatically a bug.

## 13. HTTP/3 Across NAT, Roaming, and Load Balancers

**QUIC connection IDs (CIDs)** help manage connections across changing IP/port tuples and map packets to connections per protocol rules. Some QUIC setups support **connection migration** and recovery when clients switch network paths.

However:

- Not all clients/servers implement migration identically, and policy may restrict it.
- QUIC load balancers need strategies routing a connection's packets consistently to the right backend.
- Overly short NAT/firewall UDP idle timeouts can break paths or trigger reconnect storms.
- CID is QUIC routing/state metadata, **not user identity**, and never an authorization token.
- If backends share cryptographic state/keys for retry/reset or routing, key management must follow solution design.

### 13.1. Anycast and UDP Connections

CDNs/edges may use **Anycast**. If routing shifts PoPs or paths mid-connection, CID management and backend state determine continuity. Never assume “using Anycast” guarantees seamless session migration.

In monitoring, distinguish:

1. **New QUIC connection**, as the browser elects to try `h3`.
2. **QUIC migration/path validation**, when the same connection shifts paths where supported.
3. **Fallback to TCP `h2`**, when HTTP/3 is unavailable.

They leave different telemetry footprints and user experiences, even when a user simply opens a webpage once.

## 14. CDNs, Reverse Proxies, and ALPN per TLS Hop

Common architecture:

```mermaid
flowchart LR
  B[Browser] -->|"UDP/443 QUIC + h3"| E[CDN / WAF edge]
  E -->|"TCP/443 TLS + h2"| P[Reverse proxy / LB]
  P -->|"TLS + http/1.1"| A[Application server]
  A -->|"mTLS + h2 if supported"| S[Internal service]
```

**These four arrows are examples only.** No rule dictates the edge must speak `h2` to the proxy or the origin must use `h1`; each hop depends on configuration and capability.

### 14.1. ALPN Is a Per-Connection Property

Suppose:

- Browser ↔ CDN: QUIC/TLS 1.3, **ALPN `h3`**.
- CDN ↔ load balancer: TCP/TLS 1.3, **ALPN `h2`**.
- Load balancer ↔ origin: TCP/TLS 1.2/1.3, **ALPN `http/1.1`** or fixed protocol setting.

This is **not one end-to-end connection carrying three ALPNs**, but **three separate connections** with distinct security boundaries. Therefore:

- Client logs showing `h3` do not prove the origin processes HTTP/3.
- An NIDS behind the edge only sees `h2`/`h1` once the edge terminates QUIC.
- Certificates at each hop carry different verification requirements.
- WAF HTTP inspection operates **where TLS/QUIC terminates and its parser runs**, not on encrypted traffic outside that point.

### 14.2. Reverse Proxies and Request Semantics

When translating HTTP/3 → HTTP/2 → HTTP/1.1, proxies must **normalize requests**, enforce header/body limits, and produce faithful representations. Risks arise if:

- Frontend and backend interpret `Content-Length`, `Transfer-Encoding`, or related control fields inconsistently.
- HTTP/2/3 pseudo-headers, `:authority`, and `Host` are mishandled.
- WAF/parsers skip unsupported frame/stream/control patterns.
- Proxies trust client-supplied **client IP** headers.
- Request body streaming, trailers, upgrade/CONNECT, or gRPC undergo flawed semantic translation.

This connects to **HTTP request desynchronization/smuggling** and protocol-translation risks. Defenses include **updated proxies/HTTP stacks, consistent parsers, integration tests, header normalization, and auditing at ingress**.

### 14.3. mTLS at the Origin

If a CDN and origin communicate via **mTLS**, that connection authenticates both peers per certificate policy, yet **mTLS does not choose `h2` or `h3`**. ALPN is still negotiated per supported transport, while mTLS verifies peer identity on that hop.

Never downgrade origin TLS to cleartext just so an IDS can read HTTP. When visibility is needed, prefer **access logs, tracing, WAF at termination, and endpoint telemetry**; if authorized inspection is deployed, strictly protect data and access privileges.

## 15. HTTP/2, HTTP/3, and Security of APIs, gRPC, and WebSockets

### 15.1. REST/JSON APIs

APIs retain HTTP semantics regardless of `h1`/`h2`/`h3` transport. These requirements **do not vanish**:

- Authentication/authorization per endpoint, tenant, and object.
- Input validation, SQLi/XSS/SSRF defenses where applicable.
- Rate limiting, bot/credential-stuffing defenses, and payload caps.
- Logging request ID, status, principal, and investigative fields.
- Idempotency/replay protections on state-changing actions, especially if 0-RTT is enabled.

**WAFs/HTTP gateways** must understand whichever protocol actually terminates on them. Enabling `h3` at the CDN does not prove the backend API supports `h3` or remains equally protected by rules after translation.

### 15.2. gRPC

**Traditional gRPC commonly uses HTTP/2**, including its stream and metadata semantics; some environments now add HTTP/3 support/integration, yet **never assume every gRPC library/proxy supports HTTP/3**.

Operationally, if a service mesh/gRPC workload mandates `h2` or HTTP/2 prior knowledge along a controlled path, verify configs separately for **edge and backend**. Avoid flipping the entire origin to `h3` just because external browsers speak HTTP/3.

### 15.3. WebSockets and Extended CONNECT

Traditional WebSockets use an HTTP/1.1 upgrade handshake. HTTP/2 and HTTP/3 define **extended CONNECT or related mechanisms** per specs/implementations to carry protocols like WebSockets, **but not all gateways, WAFs, and SDKs handle them uniformly**.

Testing must verify:

- Does the proxy properly support WebSocket mechanics on the negotiated protocol?
- Are headers and flow control altered improperly across `h3↔h2↔h1` hops?
- Do idle timeouts, keepalives, disconnects, and backpressure behave properly?
- Does the WAF inspect initial requests, subsequent frames, and sensitive data as supported?

A passing HTTP GET over `h3` **is insufficient to prove** streaming/WebSocket workloads work too.

## 16. HTTPS DNS Records, Alt-Svc, and Synchronized Config Management

Three configuration sources typically interact:

```text
DNS:
  A/AAAA, HTTPS/SVCB records

Edge:
  TCP/443 TLS ALPN: h2, http/1.1
  UDP/443 QUIC/TLS ALPN: h3

HTTP response:
  Alt-Svc: h3=":443"; ma=86400
```

This models desired state, not copy-pasteable config syntax for Nginx/Envoy/CDNs.

### 16.1. Common Configuration Drift

| Drift | Symptom | Verification Direction |
|---|---|---|
| `Alt-Svc h3` advertised while UDP/443 blocked | Client tries then falls back to `h2`, stalls or errors per implementation | Check UDP path, firewall, QUIC edge listener |
| DNS HTTPS RR advertises `h3` before edge is ready | Some clients attempt QUIC early and fail | Inspect zone, readiness, and rollout policy |
| Gateway accepts `h3` while WAF rules only inspect `h2` | Inspection or logging gaps depending on product | Check termination point and WAF rule parity |
| Edge accepts `h3`, origin supports only `h1` | Website normally still works | Verify protocol translation; don't assume a bug |
| ALPN picks `h2` yet backend sends HTTP/1.1 | Protocol framing/connection error | Check negotiated ALPN and backend listener |
| Invalid TLS certificate | Client blocks/distrusts endpoint | Check chain, SAN, SNI, and clock |
| Endpoint supports TCP without QUIC | `h1`/`h2` work, `h3` fails | Check product capability and edge listener |
| Stale cached HTTPS RR/`Alt-Svc` | Some clients keep probing old endpoint | Manage TTL/max-age and rollback timing |

### 16.2. Safe Rollback

If a newly enabled HTTP/3 rollout causes widespread failures, consider **halting fresh `h3` advertisement** and adjusting listeners per change plan. However, clients that cached `Alt-Svc` or HTTPS RRs may keep attempting `h3`; hence **track max-age/TTLs, QUIC errors, and fallback**, rather than expecting removing the header to stop UDP traffic immediately everywhere.

Rollbacks must preserve both **legitimate availability** and TLS/WAF policies—never temporarily drop to weak TLS or disable authentication.

## 17. Analyzing Visibility Limits in TLS/QUIC

### 17.1. What Does the Network Outside TLS Termination See?

A passive external monitor can observe:

- Source/destination IPs, ports, TCP/UDP protocol, timing, packet sizes, and rates.
- Certain handshake metadata depending on protocol/version and protections.
- QUIC packet indicators according to decoder capabilities.

It **cannot read encrypted HTTP paths, queries, bodies, or response content**. With TLS 1.3, the selected ALPN sits inside protected EncryptedExtensions. Reading the client's **offered** ALPN list does not prove which protocol was **selected** for the session.

### 17.2. TLS 1.3 and QUIC in Packet Captures

A capture tool may parse **QUIC Initial** packets and some protocol fields due to well-known Initial keys in certain QUIC versions, yet this **does not permit arbitrarily decrypting HTTP/3 payloads**. Subsequent cryptographic phases and 1-RTT data are protected by session keys.

To confirm protocol/HTTP events, prefer:

1. **Client developer tools or client logs** (actual protocol used per request).
2. **CDN/edge/gateway logs** where TLS/QUIC terminates.
3. **HTTP server logs/tracing** carrying request IDs and TLS/ALPN metadata where supported.
4. **Flow/packet counters** to track UDP drops, TCP fallback, and packet loss.

### 17.3. SNI, ECH, and Metadata Protection

Some deployments use **Encrypted ClientHello (ECH)** to shield additional ClientHello components from intermediate observers. Visibility into SNI or proposed handshake fields can change depending on how client and server support ECH.

Therefore never design IDS/egress rules assuming **every HTTPS connection exposes the exact app hostname and ALPN**. When making identity/authorization decisions, rely on **trusted logs and enforcement points**, rather than packet-metadata guesswork alone.

## 18. Authorized Commands to Test ALPN and Protocols

The commands below merely **probe valid endpoints** without altering servers or generating heavy load. Replace domains with **services you own or are authorized to test**.

### 18.1. Checking HTTP/2/HTTP/1.1 over TLS

```bash
# Observe TLS certificate and ALPN on the HTTPS port
openssl s_client -connect example.com:443 \
  -servername example.com \
  -alpn h2,http/1.1

# Prefer HTTP/2 if curl build supports it; observe actual protocol
curl -I -v --http2 https://example.com/

# Request HTTP/1.1 to compare TCP/TLS connection behavior
curl -I -v --http1.1 https://example.com/
```

**Reading results:**

- `openssl s_client` can show `ALPN protocol: h2` or `http/1.1` if negotiated; it **does not test HTTP/2 request semantics itself**.
- Verify certificates/hostnames per policy. Handshake observation commands alone do not prove the entire application is secure.
- `curl --http2` means the client **attempts HTTP/2**, yet the session can fall back to HTTP/1.1 depending on server/build; check the protocol line in output, not just the exit code.
- `-I` uses `HEAD`; some apps return an error specifically for `HEAD` even when `GET` works.
- `-v` can print request headers; avoid running with real tokens/cookies in public logs.

### 18.2. Checking HTTP/3 When curl Supports It

```bash
# Check whether curl was built with HTTP/3 support
curl --version

# Try HTTP/3 strictly; errors if build or network path lacks support
curl -I -v --http3-only https://example.com/

# Allow trying HTTP/3 with fallback per curl/build
curl -I -v --http3 https://example.com/
```

Not all `curl` distributions include identical QUIC flags/builds. If `--http3-only` is unsupported, that is a **client limitation**, not proof the server lacks HTTP/3. If supported and the request fails, check DNS, UDP/443, TLS, edge listeners, and certificates before assigning root cause.

### 18.3. Checking HTTPS DNS Resource Records and Alt-Svc

```bash
# Query DNS HTTPS RR for an authorized domain
dig example.com HTTPS

# Standard A / AAAA lookups
dig example.com A
dig example.com AAAA

# View response headers, including Alt-Svc if advertised by server
curl -I -v --http2 https://example.com/
```

Absence of `Alt-Svc` in a single `HEAD` response **does not prove** HTTP/3 is unavailable; CDNs may advertise it selectively or rely on HTTPS RRs. Never infer an HTTPS RR's contents represent a completed ALPN handshake.

### 18.4. Observing TCP/UDP Ports on Organization-Managed Servers

```bash
# On an authorized Linux server, inspect TCP listeners
ss -lnt

# Inspect UDP listeners, potentially showing QUIC/443
ss -lnu
```

An active UDP/443 listener **does not prove** HTTP/3 handshakes complete or WAF/edge rules handle it properly. Conversely, the listener may sit on an upstream CDN/load balancer, so seeing no UDP/443 on the backend origin is normal. Check at **the exact hop** dictated by architecture.

## 19. Troubleshooting: Where to Start When HTTP/3 Does Not Work?

Use a layered process instead of immediately altering the whole TLS config:

### Step 1 — Identify Client and Actual Behavior

- Does the client/browser/curl version support `h3`?
- Does the request go direct, or through a forward proxy, corporate firewall, or VPN?
- Do developer tools/edge logs show `h3`, `h2`, or `http/1.1`?
- Does the issue hit **one client, one ISP, one region, or globally**?

### Step 2 — Check Discovery

- Is `Alt-Svc h3` properly formatted with the right port?
- Does the DNS HTTPS RR have valid values, and is the client reading it?
- Are stale `Alt-Svc`/HTTPS RR caches pointing to an old endpoint?
- Do DNS A/AAAA/HTTPS records disagree between authoritative and recursive resolvers?

### Step 3 — Check QUIC/UDP Path

- Is UDP/443 from client to edge routed and allowed?
- Do firewalls/NATs enforce short UDP timeouts, packet-size limits, or QUIC-blocking policies?
- Is the edge listener accepting QUIC traffic and supporting the client's QUIC version?
- Are there pps saturation, packet loss, MTU/PMTU, or fragmentation issues?

### Step 4 — Check TLS/ALPN and Certificates

- Does the TLS 1.3 handshake inside QUIC complete?
- Does the server select ALPN `h3` when the client offers `h3`?
- Are certificate chain, hostname/SNI, and trust validation valid?
- Do edge/CDN PoPs and nodes share consistent configs?

### Step 5 — Check HTTP/3 at the Application Layer

- Did QUIC succeed while HTTP/3 SETTINGS, QPACK, or streams failed?
- Do WAF/API gateway/parsers support the actual request payloads?
- Are POST/streaming/WebSocket/gRPC requests failing while GET works?
- Is the origin backend overloaded by `h3→h2/h1` translation?

### Step 6 — Assess Fallback and Impact Scope

- When `h3` fails, do clients fall back to `h2` cleanly?
- How long does fallback take, and does it trigger application timeouts?
- Do logs distinguish unsupported `h3`, blocked UDP, TLS failure, and HTTP app errors?

**Do not conclude:** “`h2` still works, so HTTP/3 definitely has no issues” — `h2` can mask a widespread UDP/QUIC outage. Yet if users meet SLOs and policy permits fallback, the issue may be triaged as **suboptimal performance** rather than a total outage.

## 20. Performance Monitoring and Security Signals

| KPI / Event | Meaning | When to Alert? |
|---|---|---|
| **ALPN selected share** | `h1`/`h2`/`h3` ratios by client, PoP, service | Unexpected unscheduled shifts |
| **HTTP/3 success rate** | Successful requests over QUIC/`h3` | Drops by region/client or post-change |
| **QUIC handshake failure** | Failures prior to HTTP requests | Rises alongside UDP drops/TLS errors |
| **UDP/443 allow/drop** | Edge/firewall path health | Blocks or throttling outside policy |
| **TCP fallback rate** | Share of clients failing `h3` and using `h2`/`h1` | Sudden spikes impacting user experience |
| **Handshake/connection latency** | Cost of connection setup | p95/p99 spikes, unstable network |
| **0-RTT accept/reject** | Early data per policy | 0-RTT processed improperly on sensitive APIs |
| **Certificate/TLS errors** | Endpoint identity or channel security | Spikes after rotation/edge rollout |
| **WAF rule parity** | Inspection coverage across `h1`/`h2`/`h3` at termination | `h3` shows policy/logging gaps vs. `h2` |
| **Origin 4xx/5xx** | Backend/application health | Spikes when edge enables `h3` or translates protocols |
| **QPACK/stream errors** | `h3` protocol failures | Concentrated in one SDK/region/edge node |
| **Request SLO** | End-user impact | Latency/availability breaches target |

### 20.1. Sample Correlated Event

```json
{
  "time_utc": "2026-11-28T02:10:00Z",
  "request_id": "request-demo-001",
  "host": "portal.example.com",
  "edge_pop": "example-pop",
  "client_transport": "udp-quic",
  "client_alpn_selected": "h3",
  "client_tls_version": "TLSv1.3",
  "origin_transport": "tcp-tls",
  "origin_alpn_selected": "h2",
  "http_status": 200,
  "quic_handshake_result": "success",
  "waf_action": "allow",
  "latency_ms": 45,
  "source": "illustrative-edge-log"
}
```

Values are **illustrative only**. Actual CDN/reverse proxy fields vary and not every vendor logs both client-side and origin-side selected ALPN. When missing, mark **unknown** rather than inferring `h3` from `Alt-Svc`.

### 20.2. Protecting Telemetry Data

HTTP/edge logs can capture URLs, query parameters, IPs, user agents, or tokens if misconfigured. Retain only required fields; **mask secrets/cookies, govern retention, encrypt transport, and restrict query permissions**. Never enable full packet decryption/capture in production without justification, authorization, and data safeguards.

## 21. Designing a Phased HTTP/3 Rollout

### Phase A — Inventory and Preparation

Inventory:

1. Which origins need browser `h3` support at the CDN or directly.
2. Which **edges** and software versions support QUIC and HTTP/3 across CDN/LB/WAF.
3. Current DNS HTTPS RRs, `Alt-Svc`, and TTL/max-age values.
4. Whether firewalls/ISPs/SD-WAN/VPNs permit UDP/443 per policy.
5. Whether HTTP/2/`h1` backends use gRPC, streaming, WebSockets, or large request bodies.
6. TLS certificates, hostname validation, mTLS, and origin authentication.
7. Baseline request latency, errors, WAF actions, and fallback rates.

### Phase B — Small-Scope Pilot

Enable the QUIC listener on a pilot edge/small PoP or staging hostname; verify `h3` handshakes and certificates. Publish `Alt-Svc`/HTTPS RRs only for the approved scope with a rollback plan ready.

**Never test just one tiny GET**; test APIs with POSTs, large headers, file uploads, concurrent requests, auth cookies, redirects, caching, streaming, IPv6, and real networks.

### Phase C — Canary and Measurement

Compare:

- Request success, handshake failures, `h3` share, and fallback latency.
- p95/p99 TTFB/total latency by device/region/network.
- WAF/bot rules, rate limits, request normalization, and logs.
- Origin CPU/load, TLS connection counts, memory/QUIC state, and UDP packet drops.
- User/partner SDK compatibility; enterprise proxy clients forced over TCP.

### Phase D — Policy Enforcement and Operations

Codify results into **runbooks, alerts, dashboards, and change control**. Tune TTL/`Alt-Svc` lifetimes accounting for caching, keeping `h1`/`h2` fallback secure if policy allows it. Re-evaluate after firmware/browser/CDN upgrades.

**Successfully enabling HTTP/3 is not a reason to turn off HTTP/2 immediately.** Weigh legacy clients, API/partner support, and SLOs before making changes.

## 22. Acceptance Testing Matrix

| Test Case | Expectation | Evidence |
|---|---|---|
| `h2`-capable client, TCP/TLS server permits `h2` | `h2` selected, request succeeds | `openssl s_client` + curl/edge log |
| Client proposes HTTP/1.1 only | `h1` works if policy permits | Client/server negotiated ALPN |
| `h3`-capable client, UDP/443 open | QUIC handshake completes, `h3` selected | `curl --http3-only` or browser + edge log |
| Client lacks `h3` support | Continues on `h2`/`h1` per policy | Client version + access log |
| UDP/443 blocked in authorized lab | `h3` unavailable; falls back to `h2` if designed | Firewall counter + request SLO |
| `Alt-Svc h3` advertised while `h3` listener disabled | Drift caught; do not claim `h3` is live | Edge config + `h3`-only test |
| HTTPS RR advertises `h3` | Supporting client discovers and connects cleanly | DNS lookup + client log |
| TLS certificate hostname mismatch | Client rejects connection | TLS verification result |
| HTTP/3 edge → HTTP/2 origin | HTTP semantics and authorization unchanged | Correlated edge/origin request IDs |
| HTTP/3 edge → HTTP/1.1 origin | Clean proxy translation, headers/bodies not misinterpreted | Integration tests, WAF and app logs |
| HTTP/3 large headers/bodies | Flow control, limits, and WAF policies work properly | Test result + limit counters |
| State-changing transactional API | 0-RTT creates no unapproved replay side effects | Negative tests + business audit |
| Supported roaming/network switch | Connection/recovery meets SLO | QUIC path/session logs |
| WAF/bot rules parity across `h2`/`h3` | Equivalent rule actions on equivalent requests | WAF policy and event comparisons |
| CDN node failover/other region | `h3` or clean fallback, valid TLS | Multi-region synthetic checks |
| `Alt-Svc`/HTTPS RR config change | Caching and rollback match plan | DNS TTL/max-age, client logs |

**Testing principle:** use organization-authorized domains, systems, and traffic. Never send dangerous payloads or DoS traffic to public services to check ALPN/HTTP versions.

## 23. Typical Scenario: Browser Uses `h3` While Backend Sees Only `h2`

### 23.1. Context

An organization deploys:

```text
Browser
  -- UDP/443 QUIC, ALPN h3 -->
CDN + WAF
  -- TCP/443 TLS, ALPN h2 -->
Internal load balancer
  -- mTLS/TCP, ALPN h2 or http/1.1 -->
Backend API
```

Frontend reports Chrome DevTools shows HTTP/3, while backend reports the service sees only HTTP/2 and suspects the CDN is “blocking” HTTP/3.

**Analysis:** both observations can be **simultaneously true**. The browser speaks HTTP/3 to the **client-facing edge**, where the CDN terminates QUIC and opens a separate origin connection over HTTP/2; that is standard design, not an ALPN bug.

### 23.2. Verification Questions

1. Did the client request **actually** use `h3`, or only receive an `Alt-Svc` header?
2. Which **client protocol** do CDN/edge logs record?
3. Which **origin protocol** does the CDN open, with mTLS and certificate validation?
4. Where does the WAF inspect requests, and does HTTP/3 policy match `h2` parity?
5. Does the backend actually need `h3`, or merely faithful HTTP semantics?
6. Are there WebSocket, gRPC, streaming, or 0-RTT specifics failing?
7. What do p95/p99 latency, HTTP errors, and packet drops show?

### 23.3. A More Practical Anomaly

Suppose after a firewall change, `h3` ratio at one branch office drops sharply while browsers still load the site via `h2`. The SOC sees rising UDP drops.

Plausible explanations to check:

- New egress firewall rule blocks UDP/443.
- SD-WAN/VPN policy changed routing for QUIC traffic.
- Specific edge listeners/PoPs failed.
- Clients disabled `h3` after errors or switched to an HTTP proxy forcing TCP.

**Do not infer a downgrade attack solely from declining `h3` metrics.** Network/SRE teams must correlate change windows, client logs, edge telemetry, and network paths to find root cause.

### 23.4. Remediation Decisions

- If **`h2` fallback is allowed and SLOs hold**: fix the QUIC path/config via change control rather than opening UDP broadly unreviewed.
- If **latency/SLOs degrade**: consider rolling back edge/`Alt-Svc` policies, coordinating with ISPs, and monitoring caches.
- If **WAF fails to inspect `h3` to required depth**: restrict/stop advertising `h3` until parity or proven compensating controls exist.
- If **origin does not require HTTP/3**: do not force backend protocol changes just to mirror the browser protocol.

## 24. Threat Modeling ALPN, TLS, and QUIC with STRIDE

| Category | Hypothetical Scenario | Appropriate Mitigation |
|---|---|---|
| **Spoofing** | Client reaches rogue endpoint yet negotiates `h3` | Certificate/hostname validation, DNS security, and origin controls |
| **Tampering** | Unauthorized modification of DNS HTTPS RR/`Alt-Svc`/edge config | Protect DNS provider/IaC, RBAC, audit, endpoint verification |
| **Repudiation** | Investigation lacks client/origin ALPN and request ID | Correlated logs across edge, WAF, proxy, application |
| **Information Disclosure** | Cleartext origin or misplaced TLS termination boundary | Proper TLS/mTLS per hop, secret/log protections |
| **Denial of Service** | QUIC handshake flood, saturated UDP link, or oversized requests | Capacity, upstream mitigation, QUIC address validation, WAF/rate limits |
| **Elevation of Privilege** | WAF `h3` parser differs from `h2`; backend misparses headers | Patch proxies/parsers, test request semantics, enforce app AuthZ |

### 24.1. Trust Boundaries

At each step identify **ownership and control**:

1. Client/browser ↔ Internet and recursive DNS.
2. Internet ↔ CDN/WAF edge, terminating QUIC/TLS.
3. CDN ↔ origin load balancer, potentially re-encrypting.
4. Load balancer ↔ application, parsing HTTP and enforcing authorization.
5. Application ↔ DB/internal services, typically with separate TLS/mTLS and network policies.

ALPN helps two peers agree on **protocol language**, without resolving downstream **identity, authorization, and data governance** boundaries.

## 25. Common Misconceptions

1. **“ALPN is an HTTP header.”** ALPN is a TLS extension exchanged during the handshake.
2. **“TLS 1.3 guarantees HTTP/3.”** TLS 1.3 over TCP can carry HTTP/2 or HTTP/1.1.
3. **“HTTP/2 requires TLS 1.3.”** HTTP/2 over TLS can run on TLS 1.2 with compliant configuration.
4. **“HTTP/3 runs on TCP/443.”** Standard HTTP/3 uses QUIC, typically on UDP/443.
5. **“Just adding ALPN `h3` to TLS/TCP enables HTTP/3.”** You need a QUIC listener, TLS 1.3 integration, and an HTTP/3 implementation.
6. **“`Alt-Svc` proves the client used HTTP/3.”** `Alt-Svc` only advertises an alternative service.
7. **“HTTPS RR replaces ALPN.”** HTTPS RR assists discovery; ALPN is still negotiated per connection.
8. **“If the client lists `h2` first, the server must choose `h2`.”** Selection depends on shared protocols and server policy.
9. **“TLS handshake success means the app protocol is always valid.”** Post-handshake parser/config errors can still occur.
10. **“Client doesn't see `h3`, so the server lacks support.”** Could be firewalls, proxies, client builds, caches, or DNS.
11. **“HTTP/3 is always faster than HTTP/2.”** Depends on network, client/server, and workload.
12. **“QUIC eliminates all head-of-line blocking.”** Reduces cross-stream ordering waits but not all dependencies/flow-control limits.
13. **“CDN speaks `h3` so the backend speaks `h3` too.”** Each hop has independent TLS/ALPN.
14. **“ALPN `h3` proves the server is trustworthy.”** Certificate and hostname validation remain mandatory.
15. **“TLS 1.3 `EncryptedExtensions` is visible in every packet capture.”** Selected ALPN is normally unreadable passively without session keys/context/termination.
16. **“0-RTT is safe for any POST.”** Early data carries replay risks requiring policy and anti-replay app logic.
17. **“UDP/443 open guarantees `h3` runs.”** Listeners, QUIC/TLS, certificates, and HTTP/3 must all work properly.
18. **“`h3→h2` fallback is always a downgrade attack.”** Often normal reaction to networks blocking QUIC.
19. **“Blocking `h3` doesn't affect the WAF.”** If edges lack `h3` parsers/rules, inspection gaps or blind spots can appear.
20. **“Protocol version dictates access permissions.”** Application AuthN/AuthZ must always be enforced independently.

## 26. Self-Check Questions and Exercises

**Q1.** What problem does ALPN solve during the TLS handshake? When might client and server fail to find a common protocol?

**Q2.** Where does ALPN sit in TLS 1.2 compared to TLS 1.3? Why can't a passive IDS always see the **selected ALPN** in TLS 1.3?

**Q3.** How do SNI, ALPN, certificate validation, and HTTP `:authority` differ in function?

**Q4.** Why does a client using TLS 1.3 over TCP not imply it is speaking HTTP/3?

**Q5.** Compare `h2`, `http/1.1`, `h3`, and `h2c`. Which identifier is for HTTP/3 over QUIC?

**Q6.** A CDN sends `Alt-Svc: h3=":443"`, yet a client keeps using `h2`. List at least five plausible causes.

**Q7.** How can an HTTPS RR help a client use HTTP/3 sooner, and why is ALPN still necessary?

**Q8.** Distinguish HTTP/2's TCP-level HOL blocking from QUIC's stream independence.

**Q9.** Why might HTTP/3 hit issues with firewalls, NAT idle timeouts, PMTU, or middleboxes while HTTP/2 succeeds?

**Q10.** A payment API has `POST /charge`. How should 0-RTT replay risk and idempotency be controlled?

**Q11.** Browser reports `h3` while origin logs `h1`. When is this normal, and at which points should logs exist?

**Q12.** How must you test WAF/HTTP semantics after enabling `h3` at the edge? Why is a simple HTTP GET insufficient?

**Q13.** `h3` share drops after a branch updates SD-WAN configs. Why shouldn't you automatically conclude an attack occurred?

**Q14.** When `curl --http3-only` fails, how do you distinguish lack of `curl` support, blocked UDP, TLS/ALPN error, and HTTP/3 application error?

**Exercise A — Protocol diagram:** sketch **Browser → CDN/WAF → LB → API**, noting transport, TLS version, ALPN, and where certificates are verified on each hop. Add the fallback path from `h3` to `h2` and list telemetry sources to inspect.

**Exercise B — Rollout plan:** build a checklist for an `h2`-only site adopting `h3` at the edge. Include UDP/443 listeners, DNS HTTPS RR/`Alt-Svc`, caching, certificates, WAF rule parity, 0-RTT policy, canary, and rollback.

**Exercise C — Troubleshooting:** a lab permits TCP/443 only and drops UDP/443. Predict outputs of `curl --http2` and `curl --http3-only`, how to verify in firewall/edge logs, and user impact.

**Exercise D — Threat model:** apply STRIDE to a gateway accepting `h3` from the Internet, translating to `h1` toward the origin, with a separate `h2` gRPC service. Identify risks across trust boundaries, parser translation, TLS certificates, AuthZ, DoS, and logging.

**Exercise E — KPI design:** build a dashboard covering `h3` adoption, QUIC handshake failures, `h2` fallback rate, latency, WAF policy parity, and 0-RTT rejections. Identify which metrics reveal **user impact** rather than just selected protocol.

## 27. Summary

**ALPN** is the application-protocol negotiation mechanism inside the TLS handshake: clients propose identifiers and servers pick a suitable protocol. Over **TCP/TLS**, `http/1.1` and `h2` select HTTP/1.1 or HTTP/2; with **QUIC integrating TLS 1.3**, `h3` selects HTTP/3. **`Alt-Svc` and DNS HTTPS/SVCB records** help clients discover HTTP/3 prior to connecting, without replacing actual ALPN negotiation.

HTTP/2 and HTTP/3 differ in **transport, framing, header compression, and packet-loss behavior**. HTTP/3 can improve experience on certain networks yet requires UDP/443, QUIC-aware edges, certificate validation, safe 0-RTT policies, and matching telemetry. Across **CDNs/WAFs/reverse proxies**, each hop carries **its own TLS/ALPN and trust boundary**; a client speaking `h3` does not mean the origin speaks `h3`.

For network security, protocol choice is just one layer in the architecture: combine **DNS security, firewalls, WAFs, IDS/IPS, TLS/mTLS, segmentation, authentication/authorization, monitoring, and incident response**. Success must be proven by **actual handshakes and protocols, request success/SLOs, WAF coverage, per-hop logs, and fallback tests**, not merely configuring an ALPN value.

**References for deeper study:** RFC 7301 (*Transport Layer Security (TLS) Application-Layer Protocol Negotiation Extension*); RFC 8446 (*TLS 1.3*); RFC 9113 (*HTTP/2*); RFC 9114 (*HTTP/3*); RFC 9000 (*QUIC Transport*); RFC 9001 (*Using TLS to Secure QUIC*); RFC 9002 (*QUIC Loss Detection and Congestion Control*); RFC 7838 (*HTTP Alternative Services*); RFC 9460 (*Service Binding and Parameter Specification via DNS (SVCB and HTTPS RRs)*); RFC 8470 (*Using Early Data in HTTP*); RFC 9204 (*QPACK: Field Compression for HTTP/3*); official documentation of your deployed CDN, load balancer, reverse proxy, TLS library, WAF, and clients.
