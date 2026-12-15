# Session Resumption and Tickets in TLS: Performance, Security, and Operations

**Session resumption** lets a client and server leverage **cryptographic state established during a prior TLS connection** to set up a new TLS connection more efficiently, rather than running the full handshake from scratch as a brand-new visitor. A **session ticket** is a common mechanism whereby a server issues the client information it can present upon resuming. In **TLS 1.3**, tickets normally tie to a **resumption pre-shared key (PSK)**; in TLS 1.2, there is a server-cache-backed session ID mechanism and a differently designed session ticket mechanism.

Resumption reduces CPU cost and handshake duration, especially across high-latency networks, repeat traffic, edge/CDNs, and services handling many short-lived connections. Yet reusing state brings fresh security mandates: **ticket/key lifecycle governance, anti-replay for 0-RTT, scoping identity and policy, protecting privacy, handling rotation, and multi-node sync issues**.

This lesson belongs to the **TLS and Transport Security** chapter of the **SECURITY_NETWORK_SECURITY** module. In a defense-in-depth architecture spanning firewalls, VPNs, IDS/IPS, NAC, DNS, Wi-Fi, and cloud, TLS protects data **on each configured connection**; TLS resumption **never** replaces proper routing, network filtering, user authentication, or application authorization checks.

> **Scope:** exercises use localhost, simulated data, and test services owned by the learner only. Never collect other people's session tickets, test request replay on unauthorized services, or disable certificate validation just to prove a resumption “succeeded.” Snippets labeled pseudo are intent models, **not** universal deployment syntax across every load balancer, reverse proxy, or TLS library.

## 1. Learning Objectives

After this lesson, you can:

1. Distinguish **TLS connection**, **TLS session**, **HTTP keep-alive**, **HTTP/2 multiplexing**, **application session cookies**, and **TLS session resumption**.
2. Describe **session ID/session cache and session tickets in TLS 1.2**; describe **NewSessionTicket and resumption PSKs in TLS 1.3**.
3. Understand the design-level roles of **PSK binders, nonces, ticket identity, ticket lifetime, `ticket_age_add`, and `psk_key_exchange_modes`**.
4. Distinguish **1-RTT resumed handshakes** from **0-RTT early data**; explain replay impacts, forward secrecy, and application operation restrictions.
5. Design **ticket key rotation, cross-node key sharing scope, key material protection, expiration criteria, and full-handshake fallback**.
6. Assess resumption risks in **mTLS, certificate rotation, SNI/ALPN, reverse proxies, CDNs, multi-tenancy, and cloud services**.
7. Build telemetry, alerts, performance/security tests, and troubleshooting playbooks for session cache/ticket failures.
8. Interpret OpenSSL/Java observations in an **authorized lab**, without confusing TCP reuse or HTTP sessions with real TLS resumption.

## 2. What Does TLS Protect, and Why Resume Sessions?

### 2.1. What Does a Fresh TLS Connection Require?

TLS protects **confidentiality and integrity** of application messages over a connection while letting the client **authenticate the server** when certificate/hostname validation is properly configured. **mTLS** adds client authentication via certificates or suitable mechanisms within the handshake. TLS does not authenticate web-login users or resolve API authorization.

In a typical **TLS 1.3 full handshake**:

1. Client sends **ClientHello**, proposing versions, algorithms, and key-share material.
2. Server replies with **ServerHello** and subsequent TLS 1.3 messages, including certificate authentication when using certificate-based auth.
3. Both derive traffic keys, verify Finished messages, and proceed to exchanging protected application data.

Without special cases like **HelloRetryRequest**, a full TLS 1.3 handshake usually needs roughly **one RTT before the client sends normal application data**. TCP or QUIC setup may precede it depending on transport, yet **never equate TLS handshake RTT with total application connection setup time**, since DNS, TCP, congestion, proxies, and app auth also add latency.

In TLS 1.2, a traditional full handshake can take more round trips than TLS 1.3. Resumption mechanisms existed prior to TLS 1.3 to trim this repeated overhead.

### 2.2. Do Not Confuse “Session” Concepts

| Concept | Layer | What Is Actually Reused | Not Equivalent To |
| --- | --- | --- | --- |
| **TCP keep-alive / reused TCP connection** | Transport and application | Keeps an open socket/connection alive | Creating a fresh TLS connection or TLS resumption |
| **HTTP keep-alive, HTTP/2 multiplexing** | HTTP | Multiple requests over one retained connection | Performing resumption per HTTP request |
| **HTTP/3 connection over QUIC** | QUIC + HTTP/3 | Multiple streams inside a connection; supports migration mechanisms | TLS resumption is a new connection |
| **Full TLS handshake** | TLS | Establishes fresh cryptographic context without prior resumption state | Keeping the previous connection open |
| **TLS session resumption** | TLS | Uses state/PSK from an earlier TLS session when opening a new connection | Application user login |
| **HTTP session cookie** | HTTP/application | Maintains login session identifier or app context | TLS session ticket |
| **OAuth access/refresh token** | App authn/authz | API access per scope, expiry, and policy | Permission to reuse TLS traffic keys |
| **Load-balancer affinity cookie** | Application infra | Hints backend routing for requests | Proof of TLS resumption |

A browser can send **100 HTTP/2 requests over one TLS connection** without a single new resumption. Conversely, when opening a fresh TLS connection to the same server, a client might present a ticket **even without any login cookie**.

### 2.3. What Does Resumption Save?

Typical benefits:

- **Latency:** cuts handshake size and round trips compared to the full path, depending on TLS version and config.
- **CPU:** reduces or avoids certain certificate/crypto computations in new handshakes.
- **Bandwidth:** shrinks message exchanges, notably when full certificate chains are large.
- **Scalability:** eases load on edges handling high connection churn.
- **User experience:** helps when clients reconnect after network switches, timeouts, or load balancer redirects.

Still, **resumption does not always yield huge gains**: if HTTP/2 already pools long-lived connections, the app is database-bound, or DNS/network RTT dwarfs TLS handshakes, overall impact may be modest. Measure **full vs. resumed handshakes** on real workloads rather than blindly flipping a server switch.

## 3. TLS 1.2 and TLS 1.3 Overview

| Aspect | TLS 1.2 | TLS 1.3 |
| --- | --- | --- |
| Resumption mechanism | Session ID/cache or session ticket (often tied to RFC 5077) | **PSK resumption** via `NewSessionTicket`; legacy session ID is not an equivalent key-reuse mechanism |
| Client-held data | Session ID or ticket holding protected state | PSK identity/ticket, corresponding resumption secret, and metadata |
| Server-held state | Cache indexed by session ID or ability to decrypt ticket | Ability to validate/decrypt ticket or look up PSK per implementation |
| Resumed handshake | TLS 1.2 abbreviated handshake | PSK-based resumed handshake, with or without DHE per mode |
| 0-RTT early data | No matching TLS 1.3 0-RTT mechanism | Supported conditionally per server/client/policy with **replay risk** |
| Re-sending cert on resume | Usually skips full cert exchange in abbreviated handshake | Usually omits cert under PSK resumption path |
| Secret freshness | Depends on session mechanism and root key; understand TLS 1.2 PFS limits | **PSK + (EC)DHE** gives fresh key agreement for 1-RTT resumed traffic in that mode |
| Ticket-key management | Protect ticket encryption/auth keys or cache | Protect ticket keys/PSK state, rotation, and reuse limits |
| Compatibility | Limited on legacy gear or when TLS 1.2 is off | Depends on OpenSSL/JSSE/proxy versions and TLS 1.3 policy |

**Seeing a `NewSessionTicket` never guarantees the next TLS connection will resume.** The client may discard tickets, the server may reject them, scope or policy may change, tickets may expire, another node may lack decryption keys, or the client may omit PSK offers.

## 4. TLS 1.2 Resumption via Session IDs and Server Cache

### 4.1. Session ID Model (Stateful)

A TLS 1.2 server can store **session state** in a cache and issue a **session ID** to the client. On the next connection, the client sends that session ID in ClientHello. If the server finds the entry, state is still valid, and policy permits, both perform an abbreviated handshake.

~~~mermaid
sequenceDiagram
    participant C as TLS 1.2 client
    participant S as TLS 1.2 server
    participant K as Server session cache
    C->>S: Full ClientHello
    S->>K: Store session state
    S-->>C: Full handshake + session ID
    Note over C,S: Initial session established cleanly
    C->>S: ClientHello + saved session ID
    S->>K: Look up session ID and policy
    alt Cache hit and session valid
        S-->>C: Abbreviated handshake
        Note over C,S: New connection uses resumed state
    else Cache miss / expired / policy denied
        S-->>C: Fresh full handshake
    end
~~~

**Operational characteristics:**

- The server must size, expire, and scope the **session cache**.
- Cache misses occur on server restarts, cache eviction, or load-balancer failover to another node.
- In clusters, sharing session state raises hit rates **while expanding secret access scope and cache-compromise blast radius**.
- A session ID is not an API authorization token. Servers still verify certificates, hostnames, mTLS/identities, policies, and business permissions per context.

### 4.2. Cache Hits and Failover

Suppose node A holds the session cache and node B does not:

~~~text
Connection 1: client -> Load balancer -> TLS node A
              Full TLS 1.2 handshake; A caches session X.

Connection 2: client -> Load balancer -> TLS node B
              Client presents session ID X.
              B does not recognize X -> full handshake if config allows.
~~~

**A cache miss is not inherently a security failure or outage.** Proper implementations must execute a **full-handshake fallback** on cache misses rather than accepting invalid session state or skipping certificate checks.

### 4.3. Security Limits of Old Sessions

TLS 1.2 session resumption reuses secret state tied to the original session. Never claim **every abbreviated handshake creates independent fresh (EC)DHE**. Forward secrecy and state-leak fallout depend on the initial full handshake, algorithms, how master secrets/caches/tickets are stored, and how long secrets stay usable—another reason to cap lifetimes and retire obsolete protocols/ciphers when standardizing TLS.

## 5. Session Tickets in TLS 1.2

### 5.1. From Central Cache to Client-Held Tickets

In the **TLS 1.2 session ticket** model, the server generates an **opaque ticket** for the client, typically holding session state **encrypted and integrity-protected** using server-managed keys. The client stores the ticket and presents it on a future connection. The server inspects/decrypts it with the matching key and decides whether to resume.

~~~mermaid
sequenceDiagram
    participant C as TLS 1.2 client
    participant A as TLS server A
    participant B as TLS server B
    participant K as Ticket protection keys
    C->>A: Full ClientHello
    A->>K: Use ticket protection key
    A-->>C: Full handshake + NewSessionTicket
    Note over C,A: Client stores opaque ticket and matching session state
    C->>B: New ClientHello + received ticket
    B->>K: Look up/decrypt ticket using key provisioned to B
    alt Ticket valid and policy permits
        B-->>C: Abbreviated handshake
    else Cannot decrypt / expired / policy changed
        B-->>C: Normal full handshake
    end
~~~

**Pros:** any node handling the connection can restore session state without central cache lookups if it holds the matching key/context. **Trade-off:** protecting and rotating **ticket encryption/protection keys** becomes a core security duty; sharing one ticket key across too many services for convenience expands blast radius.

### 5.2. What Does a Ticket Contain?

A ticket is an **opaque blob to the client**. Never assume it is JSON/JWT, and applications **never need to read or decrypt tickets** to use TLS. Depending on library or product, the server side protects session parameters, secrets, and resumption metadata; exact layouts vary across stacks.

Three items to distinguish:

| Item | Role | Who May Handle It? |
| --- | --- | --- |
| **Session ID** | Cache lookup key in TLS 1.2 stateful mode | Client holds ID; server owns cache entry |
| **Opaque TLS ticket** | Server-protected resumption state representation | Client stores/presents; server TLS stack validates/decrypts |
| **Ticket protection key** | Key encrypting/authenticating tickets or protected state | **Authorized TLS termination systems only**; never send to clients or logs |

A session ticket **is not a login cookie**, not an HTTP access token, and must never be stored verbatim in SIEMs or ops tickets. Clients and servers still maintain separate application cookies **inside encrypted TLS traffic**.

### 5.3. Expiration and Key Rotation

Tickets may carry a **lifetime hint** or cap governed by server/client policy. A hint **is not a guarantee** the server will honor the ticket until that timestamp. If the server rotates keys, updates policies, invalidates state, upgrades TLS versions, or routes to a node lacking the key, it can reject the ticket and force a full handshake.

**A full handshake after rotation is normal, acceptable behavior**, never a reason to extend ticket key lifetimes forever. Avoid dangerous bugs like: **cannot decrypt ticket → accept unverified or skip certificate checks**.

### 5.4. Impact When a TLS 1.2 Ticket Key Leaks

Depending on implementation and encrypted contents, **compromising a ticket protection key** alongside captured tickets can allow recovering session secrets, endangering traffic tied to that state. Hence TLS 1.2 session tickets carry **forward-secrecy implications requiring separate analysis**, even when the initial full handshake used (EC)DHE. Never assume ECDHE in full handshakes lets you ignore long-term ticket key governance.

Defenses include least-privilege key access, periodic rotation, tight ticket lifetimes, auditing key reads/exports, and disabling tickets if a platform cannot protect or rotate keys safely. How disabling, sharing, and rotation work varies by library/edge provider.

## 6. TLS 1.3: `NewSessionTicket` and Resumption PSKs

### 6.1. Foundational Differences

In **TLS 1.3**, resumption relies on **PSKs (pre-shared keys)** rather than TLS 1.2 master-secret/session-ID semantics. After the initial handshake, the server can send **one or more `NewSessionTicket` messages** protected inside the established TLS channel. The client stores the ticket and state, then presents a **ticket identity and linked PSK** on a later connection.

**PSKs are not transmitted verbatim across the wire.** In TLS 1.3 resumption, peers derive PSKs via protocol rules from resumption state—specifically the resumption master secret and a unique per-ticket nonce. The client retains its secret state; the server must reconstruct or look up the PSK from the ticket identity.

### 6.2. Sequence: Full Handshake Followed by Resumed Handshake

~~~mermaid
sequenceDiagram
    participant C as TLS 1.3 client
    participant S as TLS 1.3 edge server
    participant K as Ticket / PSK state
    Note over C,S: First connection
    C->>S: ClientHello + key_share
    S-->>C: ServerHello + key_share
    S-->>C: EncryptedExtensions, Certificate, Verify, Finished
    C->>S: Finished
    Note over C,S: Application traffic protected by TLS
    S->>K: Generate resumption info
    S-->>C: Encrypted NewSessionTicket
    Note over C,S: Client stores ticket identity and PSK state
    Note over C,S: New connection, possibly to another node
    C->>S: ClientHello + pre_shared_key + binder + key_share
    S->>K: Verify ticket, PSK, age, and policy
    alt PSK valid and psk_dhe_ke selected
        S-->>C: ServerHello + key_share + PSK selected
        S-->>C: EncryptedExtensions + Finished
        C->>S: Finished
        Note over C,S: Resumed 1-RTT traffic with fresh DHE
    else Resumption rejected
        S-->>C: Full TLS handshake if conditions permit
    end
~~~

This diagram is a **conceptual flow**, omitting extensions, key schedules, and cases like HelloRetryRequest, certificate requests, or multiple tickets. `NewSessionTicket` messages **arrive after** the initial connection is established and encrypted; never expect to see plaintext tickets in passive TLS 1.3 packet captures without decryption keys.

### 6.3. Relevant TLS 1.3 Fields

| Component | Meaning | Design Notes |
| --- | --- | --- |
| **`NewSessionTicket.ticket`** | Opaque identity client can re-present | Never place tickets in URLs, cookies, logs, or app headers |
| **`ticket_lifetime`** | Max lifetime advertised by server guiding client retries | TLS 1.3 caps valid values at **7 days** max; deployments may choose far shorter |
| **`ticket_age_add`** | Value obscuring ticket age in ClientHello metadata | Not a complete anti-replay defense |
| **`ticket_nonce`** | Nonce deriving a unique PSK per ticket in the key schedule | Not equivalent to an anti-replay database |
| **ticket identity / obfuscated age** | Presented by client alongside offered PSK later | Never treat as user identity proof |
| **`pre_shared_key` extension** | Carries offered identities and binders in ClientHello | TLS stack verifies binder when selecting a PSK |
| **`psk_key_exchange_modes`** | Signals which PSK modes the client supports | Understand **`psk_dhe_ke`** vs. **`psk_ke`** |
| **`early_data` extension** | Signals capability or attempts 0-RTT where supported | Enable only with vetted app anti-replay policy |
| **`NewSessionTicket` extensions** | May advertise **`early_data max_early_data_size`** when allowed | Ticket presence does not guarantee server accepts 0-RTT |

**Never equate session ticket TTL with certificate, cookie, JWT, or login session lifetimes.** Each has an independent lifecycle requiring its own policy.

### 6.4. What Does the PSK Binder Confirm?

When a client offers a resumption PSK, the **PSK binder** is computed from PSK-related secret material and ClientHello contents per protocol rules. It lets the server catch a client **lacking the real PSK** or an improperly modified ClientHello within binder-protected bounds.

Yet a binder **does not turn a ticket into a resource access pass**. It does not replace:

- Checking that the ticket remains valid and belongs to the expected context.
- Hostname/peer/certificate verification per the client model and valid cache.
- Enforcing TLS version, cipher/hash, SNI/ALPN, network policies, and mTLS state where needed.
- User login/authorization at the HTTP/API layer.

**Leaked raw ticket bytes** alone are not always enough to resume a TLS 1.3 session without the matching PSK, yet **compromising the PSK or secret state** is severe. Protect both ticket identities and session secrets in TLS client caches and server keys.

### 6.5. A Server May Issue Multiple Tickets

TLS 1.3 can issue **multiple `NewSessionTicket` messages** after one handshake. This lets clients open parallel connections or follow single-use/short-lived ticket policies where supported. Never assume:

- Every product enforces strict single-use per ticket.
- Every client keeps only one ticket per hostname.
- Multiple tickets mean every ticket allows 0-RTT.
- Clients must attempt resumption on every connection.

Ticket reuse, eviction, replay tracking, and parallel-connection limits are **TLS stack and deployment behaviors** requiring test verification.

## 7. PSK-Only vs. PSK + (EC)DHE: Forward Secrecy

### 7.1. Two Crucial Modes

**TLS 1.3** supports two PSK key-exchange modes:

- **`psk_ke`:** uses PSK without a fresh (EC)DHE exchange during the resumed handshake. Keys protecting the new session depend solely on PSK and the key schedule, **lacking fresh-DHE forward secrecy** for resumed 1-RTT data.
- **`psk_dhe_ke`:** pairs PSK **with fresh (EC)DHE**, giving 1-RTT traffic of the resumed connection **forward secrecy from the new DHE** when properly implemented.

| Characteristic | PSK-only (`psk_ke`) | PSK + DHE (`psk_dhe_ke`) |
| --- | --- | --- |
| Requires fresh key share on resume | No | Yes |
| Adds forward secrecy from fresh ephemeral DHE | No | Yes, for 1-RTT resumed traffic per TLS 1.3 model |
| Resilience if PSK leaks **later** against recorded 1-RTT data | Weaker | Stronger via DHE if ephemeral secrets handled cleanly |
| Compute cost | Potentially lower | Adds DHE computation |
| General recommendation | Use only with explicit rationale and risk review | **Preferred where supported** for security-sensitive resumed connections |

Do not confuse forward secrecy of **resumed 1-RTT traffic** with **0-RTT early data**. 0-RTT data is derived from the PSK before any new handshake DHE completes and **lacks fresh-DHE forward secrecy**.

### 7.2. When Is Resumption Rejected?

Even with a client ticket and server PSK support, the server may reject resumption when:

1. The ticket expired, was revoked, or cannot be decrypted/found.
2. A new node lacks the ticket key or matching cache state.
3. TLS version, hash/cipher constraints, PSK mode, or handshake policy mismatches.
4. SNI, ALPN application protocol, tenant, or purpose changed disallowing reuse.
5. Authentication policy, client certificate state, or permissions changed requiring fresh authentication.
6. The ticket/PSK was flagged unusable, failed anti-replay policy, or was denied by server config.
7. The client omitted PSK identity, didn't store tickets, or dropped tickets for privacy/session handling.

**Falling back to a full handshake is normal behavior** when compatibility criteria hold. Never downgrade TLS versions, skip certificate checks, or widen resumption scope just to inflate “hit rate.”

## 8. 0-RTT Early Data: Faster, Yet Replay Must Be Accounted For

### 8.1. 1-RTT and 0-RTT Are Not Two Names for the Same Resumption

TLS 1.3 allows resuming with a **1-RTT** handshake; client and server still finish verifying fresh handshake messages before processing application data normally. **Both a full TLS 1.3 handshake and a resumed 1-RTT handshake typically take about one RTT**, so the clear gain of 1-RTT resumption is **reduced computation and handshake bytes**, not always saving an entire RTT over full TLS 1.3.

**0-RTT (early data)** lets a **client send some application data in its very first flight** of a resumed connection using an existing PSK. The client does not wait for ServerHello before sending early data, yet **the server has full discretion to accept or reject** that data. Many resumed handshakes **do not use 0-RTT**.

~~~mermaid
sequenceDiagram
    participant C as Client holding TLS 1.3 PSK
    participant S as Server / TLS terminator
    C->>S: ClientHello + PSK identity + binder + early_data
    C->>S: Encrypted early application data (0-RTT)
    Note over C,S: Early data arrives prior to fresh handshake confirmation
    alt Server permits and anti-replay checks pass
        S-->>C: ServerHello + PSK selection, handshake data
        S-->>C: Confirms early_data accepted per protocol
        C->>S: Complete handshake (as appropriate)
        Note over C,S: Subsequent application data uses 1-RTT keys
    else Server rejects early data
        S-->>C: Handshake continues, early_data rejected
        Note over C,S: Client resends if appropriate post-handshake
    end
~~~

The diagram omits detailed messages and `EndOfEarlyData`/Finished handling. **Never blindly replay a side-effecting operation if early data is rejected**; retry logic must understand request semantics, server state, and application idempotency requirements.

### 8.2. Replay Risk

An actor able to record and resend a valid early-data flight under certain conditions can cause the system to **reprocess the exact same data**. Protection levels, replay windows, and cross-node coordination vary by implementation. TLS 1.3 **does not promise 0-RTT matches post-handshake application data in replay resistance**.

Bad example:

~~~text
POST /v1/payments/transfer
Body: {"amount":100,"to":"recipient-xyz"}

If the system processes this in 0-RTT without idempotency/replay controls,
a replayed request risks triggering a duplicate transfer or double side effects.
~~~

Even HTTP methods normally labeled “safe,” like GET, **can trigger side effects in poorly designed apps** (incrementing audit counters, creating resources, firing emails, mutating state indirectly). Thus 0-RTT eligibility must rest on **evaluated and tested business semantics**, not mechanically checking HTTP method names.

### 8.3. Operations That Should Disallow 0-RTT by Default

| Business Category | Examples | Replay Risk |
| --- | --- | --- |
| Payments, transfers | Payment creation, transfers, refunds | Duplicate transactions or corrupted state |
| Identity and privileges | Login, logout, token issuance, password/MFA updates | Out-of-context actions, overwritten/flipped state |
| Data mutations | Creating orders, updating profiles, deleting resources | Repeated creation or mutation |
| System control | Deploys, restarts, scaling, cache purges, opening access | Impacts availability or security |
| Webhooks and event handling | Partner event ingestion, sending emails, opening tickets | Duplicate event execution, race conditions |
| Sensitive queries | Fetching PII or paid datasets | Authorization/session state and processing semantics risks |
| Nonce/time-sensitive APIs | Time-bound triggers, OTPs, or replay windows | Auth logic easily misread across resumption/retries |

**Default recommendation:** leave 0-RTT **disabled** for stateful or sensitive applications unless an explicit application-layer anti-replay design exists. TLS 1.3 resumption **does not require 0-RTT** to function.

### 8.4. Replay-Reduction Layers If 0-RTT Is Genuinely Needed

When an endpoint is authorized to handle early data, consider:

1. **Accept only genuinely read-only actions** per business definition, auditing indirect side effects.
2. **Scope 0-RTT by route, method, identity, and auth state**, rather than enabling every API at the edge.
3. **Replay cache / anti-replay state** with bounded keys, TTLs, and scope; across multi-region clusters, understand sync limits and race conditions.
4. **Application-layer idempotency keys** for retryable actions where design permits, persisting results before allowing re-execution. This supplements 0-RTT—it **does not make 0-RTT immune to replay on its own**.
5. **Tag requests as early data** at a trusted component, ensuring reverse proxies/backends reject or isolate them per policy (e.g., HTTP `425 Too Early` where appropriate).
6. **Evaluate TLS terminator and backend together**: if a proxy accepts early data and forwards to an unaware backend, the backend may execute side-effecting logic.
7. **Monitor** `early_data` accepted/rejected counts, replay suspicions, idempotency conflicts, duplicate transactions, and ticket key rotations.

**`425 Too Early`** lets a server signal it declines to process an early-data request. However, clients/proxies do not always retry cleanly; systems must test against **double execution** when retries occur.

### 8.5. Anti-Replay Across Multiple Edge Nodes Is Harder Than on One Server

Suppose the same ticket hits two edge nodes nearly simultaneously:

~~~text
Client / duplicated early request
        |                          |
        v                          v
Edge A (region A)            Edge B (region B)
        |                          |
Anti-replay state A          Anti-replay state B
        |                          |
Backend payment/order service (shared)
~~~

If A and B hold **unsynchronized** anti-replay state, each treats the request as first-seen. Global anti-replay requires evaluating **consistency, sync overhead, and network partitions**; setting a local cache timeout never proves “0-RTT is completely replay-safe.”

### 8.6. Privacy, Forward Secrecy, and Initial Data

TLS 1.3 early data **is encrypted**, yet its key schedule relies on **the prior session's PSK** and **lacks fresh forward secrecy from the new connection's (EC)DHE**. If PSK state leaks under relevant conditions, exposure of recorded early data must be assessed. Even when subsequent resumed 1-RTT uses `psk_dhe_ke`, **it never retroactively gives forward secrecy to already-sent 0-RTT**.

Resumption identifiers can correlate multiple connections if reused/observed. Ticket rotation, session scoping, and client behavior impact privacy alongside latency goals.

## 9. Ticket-Key Management and PSK Lifecycles

### 9.1. Separate Secret Types

In real deployments, distinguish:

1. **Ticket protection keys / server-side resumption secrets:** keys protecting tickets or looking up PSKs; governed by TLS termination infrastructure.
2. **Client resumption PSK/session state:** secrets held by the TLS client stack for resumption; never logged or exposed to HTTP.
3. **Ephemeral (EC)DHE secrets:** used solely during matching handshakes and erased promptly for forward secrecy.
4. **Application access tokens/cookies:** HTTP-layer app privileges with independent lifecycles and policies, never shared with TLS secrets.

**Rotating ticket keys** does not rotate certificate private keys or wipe user login sessions. Maintain distinct plans for each key/secret class while tracking dependencies during incidents.

### 9.2. Rotation Cycle with Overlap Window

Recommended model:

~~~text
Phase A:
  Key K1 = current, creates new tickets and validates old tickets.

Phase B:
  Key K2 = current, creates new tickets.
  Key K1 = previous, only validates unexpired tickets.

Phase C:
  Key K2 = current, continues serving.
  K1 expires/is purged per policy.

When neither K1 nor K2 can resume:
  Server rejects ticket and performs secure full handshake.
~~~

No single rotation interval **fits every organization**. Base schedules on ticket lifetime, service sensitivity, operational tooling, key-sharing scope, cluster topology, and incident policies. Advertising a long ticket lifetime does not obligate the server to keep old decryption keys equally long if cache misses are acceptable.

### 9.3. Key Distribution Across Multiple Nodes

| Design | Benefits | Risks / Trade-offs |
| --- | --- | --- |
| Unique key per TLS node | Limits blast radius between nodes | Resumption drops when LB switches nodes; rotation causes misses |
| Shared key across nodes of one service | Smooth resumption across nodes | Single-node compromise hits all sharing nodes; needs strict authz & synced rotation |
| Separate key per tenant/hostname | Reduces cross-context ticket misuse | Operational complexity; must prevent routing/config mixups |
| Cluster with protected key distributor | Centralized versioning and rollout | Key distributor becomes a high-value secret asset & dependency |
| Server-side state / cache where supported | Fine-grained state invalidation | Cache needs HA, memory bounds, access control, and data lifecycle |

**Load balancing does not strictly require sticky sessions for TLS resumption**, provided receiving nodes share valid ticket keys. Conversely, sticky sessions do not guarantee 100% resumption because tickets can still expire or be rejected per policy.

### 9.4. Protecting Key Material

- Store/read keys via **secret managers/KMS/HSM** or platform equivalents where supported, with least privilege and auditing.
- Never commit ticket keys, PSKs, TLS key logs, session cache dumps, or real session files into source repositories.
- Never write **raw tickets, binder secrets, or session PSKs** into SIEMs, request logs, or issue trackers.
- Distribute keys over authenticated/encrypted channels scoped strictly to authorized nodes/tenants.
- Track **key version, activation/retirement timestamps, and affected service nodes** without exposing key bytes.
- Upon suspected key leak, evaluate issued tickets, PSK/client state, impact on full/resumed sessions, and trigger rotation/fallback.
- Purge retired keys per policy; never hoard all historical keys indefinitely just to maximize hit rates.

**Prioritize security over performance:** if ticket keys cannot be protected safely across a node group, accepting lower resumption hit rates or disabling tickets beats sharing keys with untrusted workloads.

### 9.5. Ticket Lifetimes and Resumption Scope

Tickets should be bound or validated against:

- Approved TLS versions and algorithms.
- Hostname/SNI and **matching service or security context**.
- Permitted ALPN or application protocol.
- Tenant, environment (dev/staging/prod), and administrative boundary.
- Client authentication/mTLS/credential policy state when used.
- Ticket issue time, effective expiry, key version, and 0-RTT vs. 1-RTT intent.

**Never assume every field above lives in one universal ticket format**: several are metadata/constraints checked by the TLS stack or app, requiring implementation verification. Never allow resuming from **staging into production** or across tenants simply because endpoints share a key behind one reverse proxy.

### 9.6. Emergency Revocation Capability

A security incident may demand:

1. Halting new ticket issuance or bumping key versions per system capability.
2. Rejecting tickets/PSKs tied to the affected scope.
3. Enforcing full handshakes against active certificate/mTLS policies.
4. Revoking/rotating **separate** application credentials if identity/access tokens appear involved.
5. Confirming all nodes/regions loaded new config and retired old keys.
6. Monitoring CPU, latency, and handshake failures during the surge of full handshakes.

**Stateless** tickets cannot easily be revoked individually without auxiliary denylists/state; key rotation invalidates **an entire batch of tickets**, triggering mass cache misses. This security trade-off must be planned into large systems.

## 10. mTLS, Certificate Changes, and Authorization Context

### 10.1. Server Authentication on Resumption

In a certificate-based full TLS handshake, the client checks **trust chain, validity, hostname (SAN), certificate purpose, and active validation policies** per library/platform. In TLS 1.3 PSK resumption, the resumed handshake usually **omits resending the full server certificate**, relying on previously established context.

Two consequences follow:

1. **Never generate resumption state from an unverified connection.** If a client previously disabled certificate/hostname checks, reusing a PSK never fixes that original validation hole.
2. **Never treat successful resumption as re-evaluating the server's current certificate.** When server certificates, hostnames, trust anchors, tenants, or policies change, the TLS stack/app needs mechanisms forcing a full handshake or rejecting stale tickets.

Rotating a server certificate **does not automatically invalidate all tickets across every product**; behavior depends on policy and TLS implementation. Test explicitly across certificate rotations, CA switches, cipher/protocol removals, and service moves.

### 10.2. mTLS and Resuming Authenticated Clients

**Mutual TLS** uses both server and client certificates per policy. When resumption is permitted, some stacks may **reuse prior client authentication context** without requiring the client to re-present its certificate on the resumed handshake.

Evaluate these scenarios:

| Change Event | Risk If Relying Blindly on Old Resumption | Control |
| --- | --- | --- |
| Client certificate revoked | Issued ticket might still be accepted under stale state | Shorten resumption lifetime, bind auth context, support invalidation |
| Client loses service access | TLS connects yet user/service account is unauthorized | Re-evaluate authorization at app, API gateway, or policy engine |
| Server rotates trusted client CA | Stale sessions might skip checks against new trust set | Force full handshake or encode policy version in resumption context |
| Workload shifts tenant/namespace | Resumption crosses into wrong context if keys shared broadly | Isolate key scopes, enforce tenant/SNI/identity checks |
| Certificate expires between connections | Resumed handshake might not resend certificate | Cap session lifetimes and check status per policy |
| Client auth requirement raised | Old ticket from weaker session becomes inadequate | Reject old sessions on endpoints needing step-up auth |

**Never treat “previous mTLS was OK” as an excuse to skip per-request authorization.** Resumption optimizes handshakes; IAM/roles/revocation and business permissions must remain enforced independently.

### 10.3. Step-Up Authentication and Forcing Fresh Handshakes

Actions like reading secrets, controlling infrastructure, changing firewall policies, or touching production privileges require **fresh authentication** or application MFA. Where policy mandates re-checking client certificates/attestations, the architecture must **restrict resumption/evict matching tickets** or enforce genuinely verifiable fresh authentication.

**TLS 1.3 post-handshake authentication** exists in the specification under specific support criteria, yet **not all products or languages implement or support it uniformly**. Never rely on it as a default defense without verifying your platform.

### 10.4. Resumption, Hostnames, and HTTP Origins

One TLS connection can serve HTTP requests for multiple authorities/origins under HTTP, certificate, connection reuse, and client/proxy rules. That **never allows a TLS ticket from hostname/tenant A to authenticate login into hostname/tenant B**.

With SNI-based virtual hosts:

- Ensure tickets are accepted only within the **intended resumption scope** permitted by the service.
- Never treat ClientHello SNI as trusted user identity.
- Never let a **staging service** ticket resume on production merely because both live under one load balancer.
- Check **ALPN, TLS cipher/hash, and application protocol** during resumption and especially 0-RTT.
- Enforce HTTP Host/authority checks and authorization at the application gateway; TLS and HTTP govern separate identity layers.

## 11. Multi-Termination Architectures: Proxies, CDNs, Service Meshes, and QUIC

### 11.1. A Single Request Can Cross Multiple Independent TLS Connections

~~~mermaid
flowchart LR
    U["Browser / mobile client"] -->|"TLS A\nTicket/PSK set A"| E["CDN / WAF / edge"]
    E -->|"TLS B\nResumption state B"| P["Reverse proxy / gateway"]
    P -->|"TLS C or mTLS\nResumption state C"| S["App service"]
    S -->|"TLS D if designed"| DB[("Database")]
    E -. "Edge event" .-> SIEM[("SIEM")]
    P -. "Proxy event" .-> SIEM
    S -. "App / auth event" .-> SIEM
~~~

Here, **TLS A, B, C, and D are separate connections** with their own peers, keys, certificates, policies, and ticket contexts. A TLS A ticket issued by the edge **does not resume TLS B** between edge and reverse proxy. Turning on edge resumption never proves origin traffic is encrypted or backend peer verification is sound.

When terminating TLS at a CDN/WAF, monitor independently:

- Client → CDN/WAF TLS: public certificate, resumption hit rate, and 0-RTT policy.
- CDN/WAF → origin TLS: certificate/SNI checks, mTLS/origin access controls, and resumption if enabled.
- Internal proxy → backend TLS: service identity, TLS policy, and east–west network segmentation.

**Origin bypass** stays a separate risk: if origin public IPs remain reachable directly, clients can skip the CDN/WAF even while the primary path uses session tickets. Configure firewalls/ACLs, identity, and trusted headers around real trust boundaries.

### 11.2. Edge Resumption and Multi-Region Behavior

Edges handle many short mobile/browser connections, yet resumption state is not automatically shared worldwide:

| Scenario | Behavior | Design Guidance |
| --- | --- | --- |
| Client returns to same edge node | Ticket accepted if unexpired and within policy | Measure hit rate and security controls |
| Client hits another node in same cluster | Full handshake unless matching key/PSK cache exists | Scope key sharing based on risk review |
| Client moves to another geographic region | Resumption hit rate may drop | Never share ticket keys globally solely to boost hit rate |
| New TLS server version deployed | Some old tickets rejected | Keep full-handshake fallback and watch errors |
| Unsynchronized key rotation | Some nodes resume while others run full handshakes | Track key versions, rollout order, and cache misses |
| Origin failover | TLS B/C may open fresh connections | Verify origin certs, mTLS, and ticket state independently |

Sharing ticket keys across regions widens compromise blast radius; keeping them isolated raises handshake load on failover. **The right balance** depends on risk tolerance, SLOs, scaling headroom, and secret-governance maturity.

### 11.3. HTTP/2, Connection Pooling, and Resumption

HTTP/2 multiplexing runs many streams over one TLS connection. Backend connection pools keep connections open long-term. Thus:

**Fewer handshakes do not automatically mean better resumption.** The system might simply be reusing existing open TCP/TLS connections. When measuring, separate:

- **New TCP/QUIC connections**.
- **Full TLS handshakes**.
- **Resumed TLS handshakes**.
- **Early-data attempts/accepts/rejections**.
- **HTTP requests or streams**.
- Connection setup latency, request latency, and CPU/memory costs.

Over HTTP/1.1, sequential requests reuse a persistent connection; over HTTP/2, concurrent requests share one TLS connection. Never assume high requests/sec means the server must constantly mint session tickets.

### 11.4. HTTP/3 and QUIC

**HTTP/3** runs on **QUIC**, integrating the **TLS 1.3 handshake** to derive protection keys. TLS handshake messages travel in **CRYPTO frames**, not the TCP TLS record layer of HTTP/1.1 or HTTP/2.

QUIC also supports **session resumption and 0-RTT** per its rules, yet distinguish:

- **QUIC connection migration:** an established connection shifts network paths under supported conditions—**this is not TLS resumption**.
- **QUIC 0-RTT:** uses resumption state constrained by QUIC parameters, app semantics, and replay risks; never assume all old-session transport parameters remain valid.
- **UDP/443:** firewalls/IDS/IPS/sensors must monitor UDP when HTTP/3 is active.
- **TLS logs:** do not hunt for TCP-style TLS records inside QUIC packet captures.
- **Load balancers/edges:** design ticket-key sharing and 0-RTT policies specifically for QUIC endpoints rather than assuming parity with TCP/443.

**TLS resumption grants zero automatic DNS, routing, or client identity protection.** For both QUIC and TCP, applications still need hostname validation, access control, and defenses against network path changes.

### 11.5. Service Meshes and Internal TLS

In service meshes or sidecar/mTLS setups:

- **Sidecars or mesh gateways** may terminate and initiate **workload-to-workload mTLS** on the app's behalf; apps don't always handle certs directly.
- Resumption between proxies/sidecars depends on **TLS library, mesh policy, workload identity, and certificate lifecycles**.
- Pod IP changes, sidecar restarts, or workload cert rotation can trigger ticket/cache misses—not every miss is an outage.
- Session reuse **never lets a workload bypass mTLS or service-identity authorization policies**.
- Kubernetes still needs NetworkPolicies/CNI/segmentation restricting east–west traffic, never relying on issued TLS tickets alone.

### 11.6. Cloud Services and Serverless

With managed load balancers, API gateways, CDNs, serverless front doors, or WAF-as-a-service, settings like ticket-key rotation and resumption scope are **provider-managed**. Operators must verify:

1. Can TLS 1.2 tickets, TLS 1.3 PSK, and 0-RTT be toggled on/off?
2. Is **0-RTT configurable per route/hostname** or only endpoint-wide?
3. How do nodes/regions/tenants share ticket-key scopes?
4. Do logs distinguish full/resumed/early-data without leaking secrets?
5. What happens to old tickets upon cert, TLS policy, domain, or mTLS changes?
6. What are rollback options and provider coordination workflows if a ticket-key exposure occurs?

Never assume providers share identical option names or security defaults. Where a platform omits implementation specifics, document **verification limits**, rely on observable metrics, and engage provider support.

## 12. Observing and Measuring Resumption

### 12.1. Metrics per TLS Termination Point

| Metric | Purpose | What Not to Misread |
| --- | --- | --- |
| **Full handshakes / second** | Measures full-authentication handshake load | Spikes aren't automatically attacks; could be deploys, new clients, or key rotation |
| **Resumed handshakes / second** | Measures resumption volume | High resumption never replaces app permissions |
| **Resumption hit rate** | Tracks share of handshakes resumed | Keep denominator consistent; don't divide by total HTTP requests |
| **Tickets issued / accepted / rejected** | Reveals key-scope and lifecycle behavior | Issued does not guarantee accepted next time |
| **Rejected ticket reasons** (when logged) | Expired, unknown key, scope mismatch, policy | Vendors may omit detail; never invent causes |
| **TLS full/resumed handshake latency p50/p95/p99** | Measures handshake savings | Does not equal end-to-end request latency |
| **TLS termination CPU/memory** | Spots compute and cache pressure | CPU could stem from WAF parsing, bulk encryption, or backends |
| **0-RTT attempts/accepted/rejected** | Tracks early-data usage | Accepted does not prove replay prevention works |
| **Possible replay / duplicate requests** | Monitors business duplication risk | Similar requests aren't automatically attacks |
| **Ticket key version / rollout lag** | Verifies rotation across nodes | Log key metadata only, never key bytes |
| **TLS version, ALPN, SNI scope** | Tracks policy compliance and compatibility | Never use SNI as user identity |
| **Certificate/mTLS auth state** | Tracks initial vs. resumed auth context | Resumption rarely resends certificates |
| **Fallback/full handshake success** | Confirms clean handling of ticket misses | Never fix misses by dropping certificate validation |

### 12.2. Calculating Hit Rate Accurately

A common operational formula:

~~~text
Resumption hit rate =
    successful_resumed_handshakes
    / (successful_resumed_handshakes + successful_full_handshakes)
~~~

However, this ratio covers **observed completed handshakes**, not necessarily **acceptance rate across all resumption attempts**. If your TLS stack logs **PSK attempts**, also track:

~~~text
Ticket acceptance rate =
    resumption_attempts_accepted
    / resumption_attempts_observed
~~~

Measure separately by TLS 1.2/1.3, edge/origin, TCP/QUIC, hostname, region, and deployment version. Avoid treating a high overall percentage as proof the entire system is safer; a server seeing mostly first-time clients may have low resumption completely within policy.

### 12.3. Sample Alerts

| Alert | Signal | Possibilities to Rule Out |
| --- | --- | --- |
| Resumption hit rate drops post-deploy | Accepted drops, full climbs, key version shifts | Planned rotation, LB node shift, incompatible tickets |
| Full-handshake CPU spike | CPU + new connections jump | Legitimate burst, DDoS, LB health checks, client bug, key rotation |
| Rising 0-RTT rejections | `early_data` rejected and 425s rise | Tightened policy, unsynced anti-replay state, ALPN/tenant mismatch |
| Wide multi-region divergence | Region A high acceptance, B low | Key distribution, cert/policy version, routing |
| Revoked mTLS keeps resuming | Tickets honored with stale auth context | Broken revocation/invalidation policy |
| Handshake failures after cert swap | TLS errors + fallback failures | Trust chain, SNI, hostname, client pinning—not just tickets |
| Tickets accepted across unintended scopes | Ticket identity reused across endpoints | Cross-tenant key sharing, bad policy; audit provenance |
| Session telemetry abruptly drops to zero | Edge exporter/collector missed heartbeats | **Telemetry outage**, not falling error rates |

### 12.4. Protecting Logs and Identifier Privacy

Log aggregated/metadata fields safely: **timestamp, edge ID, TLS version, cipher suite, ALPN, full/resumed status, 0-RTT accepted/rejected, ticket key version (not the key), TLS errors, duration, and correlation ID**.

Never log:

- **PSK bytes, ticket protection keys, key log files, or secret-bearing `SSL_SESSION` blobs** into shared logs.
- Raw ClientHello/session tickets without authorized forensic justification and strict protections.
- Access tokens, Authorization headers, session cookies, passwords, or sensitive early-data bodies into general WAF/SIEM logs.
- Personally identifiable client data beyond security/retention policy limits.

**Ticket identities can act as connection-tracking identifiers** in certain setups. Even when they cannot be decrypted into session secrets, treat raw tickets as sensitive data to curb cross-session user/device correlation.

### 12.5. Correlating with Application SLOs

Track side by side:

1. TLS handshake latency and error rates.
2. First-byte/request latency, 4xx/5xx, and business transaction success.
3. TLS terminator CPU, connection concurrency, and handshake queues.
4. Ticket acceptance, full fallbacks, and key rollouts.
5. Identity/mTLS health and WAF/reverse proxy rules.
6. 0-RTT duplicate/replay indicators if enabled.

A change raising resumption hit rate while **dropping API transaction success** is not a successful optimization. Security, availability, and user experience must be evaluated together.

## 13. TLS Resumption Lab in an Authorized Environment

**Objective:** spin up a **localhost** TLS server, run a full handshake, receive a session ticket, resume the session on a **new TLS connection**, observe resumed vs. full fallback, and verify lifetime/rotation lessons. Never send replay tests against any production system.

### 13.1. Prerequisites

- Lab host has OpenSSL supporting TLS 1.3 (e.g., OpenSSL 1.1.1+ depending on build/policy) and permission to run a localhost server.
- Bash shell on Unix/Linux or equivalent; Windows PowerShell syntax differs and paths must be adjusted.
- Bind strictly to localhost where supported; if your tool lacks bind-address syntax, use host firewalls so **test ports are never exposed to the Internet**.
- Ensure port 8443 is unused; generate a **lab-only** self-signed cert with SAN `localhost`.
- Never use real keys/sessions, real cookies, or PII. Never commit **`server.key`, `session.pem`**, or TLS key logs to repositories.

**Note:** flags and how OpenSSL stores TLS 1.3 tickets vary across versions. This workflow is a sample test procedure; if your OpenSSL build lacks a flag, check its help output rather than disabling certificate verification.

### 13.2. Creating the Local Lab Environment

In an isolated test shell:

~~~bash
# Use a learner-owned directory; never use production keys.
umask 077
mkdir -p "$HOME/tls-resume-lab"
cd "$HOME/tls-resume-lab"
chmod 700 .

# Self-signed cert specifically for localhost (lab only).
openssl req -x509 -newkey rsa:2048 -nodes \
  -keyout server.key -out server.crt -days 1 \
  -subj "/CN=localhost" \
  -addext "subjectAltName=DNS:localhost"
~~~

For this lab, **`server.crt`** acts as the client-trusted cert via **`-CAfile`**; this does not mean arbitrary self-signed certs should be trusted in production. Production clients must validate chains and hostnames against an approved PKI.

### 13.3. Starting the TLS 1.3 Server

Terminal A:

~~~bash
cd "$HOME/tls-resume-lab"

# Bind loopback only where network endpoint syntax is supported.
openssl s_server -accept 127.0.0.1:8443 \
  -cert server.crt -key server.key -tls1_3 -www
~~~

If your OpenSSL build rejects `127.0.0.1:8443` for `-accept`, check its `s_server` docs and restrict the port to lab access only. **Never bind all interfaces exposed to the Internet for testing.**

### 13.4. Full Handshake and Saving the Ticket

Terminal B:

~~~bash
cd "$HOME/tls-resume-lab"

openssl s_client \
  -connect 127.0.0.1:8443 \
  -servername localhost \
  -verify_hostname localhost \
  -verify_return_error \
  -CAfile server.crt \
  -tls1_3 \
  -sess_out session.pem \
  -ign_eof
~~~

Once connected, type a sample HTTP request so the server responds with lab info:

~~~text
GET / HTTP/1.1
Host: localhost
Connection: close

~~~

Watch the handshake output and **`NewSessionTicket`** after issuance. In TLS 1.3, tickets typically arrive **post-handshake**, so closing the socket immediately may save a session file without a ticket. Wait until the tool receives the ticket before exiting; confirm the session file saved. Never paste this file into chat, SIEMs, or issue trackers since it holds sensitive session state.

### 13.5. Resuming on a New TLS 1.3 Connection

After confirming **`session.pem`** exists from the prior connection (with **the server still running**), in Terminal B:

~~~bash
cd "$HOME/tls-resume-lab"
chmod 600 session.pem

openssl s_client \
  -connect 127.0.0.1:8443 \
  -servername localhost \
  -verify_hostname localhost \
  -verify_return_error \
  -CAfile server.crt \
  -tls1_3 \
  -sess_in session.pem
~~~

Some OpenSSL builds print **`Reused, TLSv1.3`** when resumption succeeds or **`New, TLSv1.3`** on a full handshake. That line is **observational output of your specific tool version**, not a universal log standard. If the server rejects the ticket, the client falls back to a full handshake—normal if the ticket wasn't saved, expired, or wasn't honored as expected.

**Testing fallback:** stop the lab server, restart it with a fresh ticket key/config if supported under authorized parameters, and present the old `session.pem`. You should see a full handshake instead of resumption. Never force a server to honor expired sessions.

### 13.6. Testing TLS 1.2 with Session ID/Ticket

To compare, start **a separate** lab server on another port if needed:

~~~bash
# Terminal A - inside the lab directory with existing cert/key.
openssl s_server -accept 127.0.0.1:8444 \
  -cert server.crt -key server.key -tls1_2 -www
~~~

~~~bash
# Terminal B - capture TLS 1.2 session from the same server.
openssl s_client -connect 127.0.0.1:8444 \
  -servername localhost -verify_hostname localhost \
  -verify_return_error -CAfile server.crt \
  -tls1_2 -sess_out session12.pem

# New TLS 1.2 connection, trying saved session state.
openssl s_client -connect 127.0.0.1:8444 \
  -servername localhost -verify_hostname localhost \
  -verify_return_error -CAfile server.crt \
  -tls1_2 -sess_in session12.pem
~~~

Never feed a TLS 1.2 session file into TLS 1.3 tests or vice versa. Seeing **`TLS session ticket`** in TLS 1.2 output merely shows capability was negotiated; to prove reuse, verify actual handshake state and server processing.

### 13.7. Java JSSE: Session Cache Management

In Java, **JSSE** manages TLS through `SSLContext`, `SSLSocket`/`SSLEngine`, and `SSLSessionContext`. HTTP client libraries may maintain connection pools and internal sessions. An example inspecting session context settings:

~~~java
import javax.net.ssl.SSLContext;
import javax.net.ssl.SSLSessionContext;

public class TlsSessionCacheInfo {
    public static void main(String[] args) throws Exception {
        SSLContext context = SSLContext.getDefault();
        SSLSessionContext clientSessions = context.getClientSessionContext();

        System.out.println("Cache size setting: "
                + clientSessions.getSessionCacheSize());
        System.out.println("Session timeout (seconds): "
                + clientSessions.getSessionTimeout());
    }
}
~~~

**Notes:**

- Returned values show **session cache context settings**, **not proof** that any HTTP request used TLS resumption.
- TLS 1.3 ticket/cache management and session reuse depend on **JDK version, TLS provider, HTTP client library, and connection pooling**.
- **`javax.net.debug=ssl,handshake,session`** can be used in an authorized lab to inspect handshakes, yet **never leave verbose TLS debug logging enabled long-term in production** or share raw logs containing sensitive metadata.
- Never build a trust-all `TrustManager` to “make resumption easier.” Always enforce hostname verification and valid CAs/trust anchors.
- If an app keeps an open TLS socket or HTTP/2 connection, you may **trigger zero new handshakes**, observing no resumption even while traffic runs cleanly.

Example debug flag when running the class in a lab:

~~~bash
java -Djavax.net.debug=ssl,handshake,session TlsSessionCacheInfo
~~~

This command only reads cache settings and **makes no TLS handshake**, because the sample opens no HTTPS socket. To observe JSSE resumption, run **a lab app opening two distinct TLS connections to the same endpoint** and analyze logs per your JDK version. Never read a bare “session” line in debug output as definitive proof of resumed handshakes.

### 13.8. Proper Packet Capture Observation

In an authorized lab, packet analyzers like Wireshark can show:

- New TCP or UDP/QUIC connections.
- **`ClientHello`/`ServerHello`** and unencrypted extensions in applicable contexts.
- **`pre_shared_key` extension** inside TLS 1.3 ClientHello over TCP where inspectable.
- Differences in handshake message counts/sizes between full and resumed handshakes.

However, **TLS 1.3 `NewSessionTicket` is encrypted post-handshake**, so passive captures **cannot decrypt it from packets alone**. Some clients also use ECH for ClientHello where supported, altering visible metadata. When decrypted inspection is needed, use session secrets strictly from **a lab client under your control** and guard keylog files as traffic-decrypting secrets; never harvest customer session secrets.

**Never send PCAPs holding sensitive payloads** into public logs or issue trackers just to measure resumption. In production, rely on metrics from TLS termination software, aggregated events, and redacted traces.

### 13.9. Lab Verification Matrix

| ID | Test | Expected Outcome | Evidence |
| --- | --- | --- | --- |
| T01 | Initial TLS 1.3 connection, valid cert | Full handshake succeeds | Version, cert verification, handshake summary |
| T02 | Client receives and saves `NewSessionTicket` | Session state usable if stack supports | Tool logs and protected session file |
| T03 | New TLS connection presents matching ticket | Resumes if supported, else safe full handshake | New/Reused output, server counters |
| T04 | Client lacks ticket | Full handshake | Full log, cert validation |
| T05 | Ticket expired or server lacks old key | Full fallback, never skips verification | Server rejection reason if logged |
| T06 | Server cert swapped to untrusted cert in lab | Client rejects untrusted full handshake; resumption respects context policy | TLS errors/policy evidence |
| T07 | Change SNI/ALPN or tenant in lab | Ticket rejected outside allowed scope | TLS logs + host/tenant policy |
| T08 | Route to node not sharing ticket key | Full fallback without matching state | Per-node logs/counters |
| T09 | Test resumed PSK+DHE where supported | PSK selected alongside fresh key share | Handshake telemetry, negotiated mode |
| T10 | 0-RTT disabled | Early-data requests not processed | Server policy, `early_data` counters |
| T11 | 0-RTT sent to sensitive route | No pre-handshake side effects; controlled retry | 425/logs/backend transaction IDs if applicable |
| T12 | Client uses HTTP/2 connection pooling | New requests spawn no extra handshakes | Connection ID, TLS handshake count |
| T13 | TLS 1.2 new/resumed | Contrast full vs. abbreviated where supported | TLS 1.2 session state, mode/counters |
| T14 | Two-hop TLS termination | Each hop maintains separate cert and resumption state | Edge/origin logs, session scope |

**Never test 0-RTT replay against services holding live data.** T14 can run via lab proxies without touching production cloud or unauthorized internal networks.

## 14. Threat Modeling Session Resumption and Tickets

### 14.1. Assets to Protect

- **Certificates/private keys** and trust systems verifying TLS peers.
- **Ticket protection keys and resumption PSKs**, including storage, distributors, and decrypting nodes.
- **Ticket issuance/acceptance policies**: lifetimes, SNI/ALPN, TLS modes, early data, and tenants.
- **mTLS identity and authorization context** tied to prior connections.
- **Early-data request payloads**, especially side-effecting operations and sensitive data.
- **TLS termination availability**, CPU, caches, and full-handshake fallback capacity.
- **Observability** across full/resumed/0-RTT and policy-change audits.

### 14.2. Threats and Controls Table

| ID | Threat / Flaw | Precondition | Consequence | Mitigation |
| --- | --- | --- | --- | --- |
| TLS-R01 | Ticket protection key leaked | Node, secret store, or distribution breached | Risk of recovering state/session secrets, scope varies by TLS version & stack | Least privilege, key rotation, short lifetimes, auditing, tight key scope |
| TLS-R02 | PSK/client session state leaked | Unprotected client cache/file/log | Unauthorized use or analysis of resumption state | Secure session storage, never log raw secrets, endpoint security |
| TLS-R03 | 0-RTT replayed | Server runs side-effecting early data with weak anti-replay | Duplicate transactions or state corruption | Disable by default, route policies, app idempotency, anti-replay |
| TLS-R04 | Unsynced anti-replay across edges | Multi-node/region handles same ticket | Identical early data processed in multiple places | Coordinate where feasible; disallow stateful ops on 0-RTT |
| TLS-R05 | Cross-tenant ticket acceptance | Broadly shared keys/scopes | Resumption into wrong security context | Tenant/SNI/ALPN bindings, key isolation, negative tests |
| TLS-R06 | Revoked mTLS identity still resumes | Resumption reuses stale auth context too long | Authenticated channel persists past revocation | Context expiry/invalidation, fresh auth, app authorization |
| TLS-R07 | Rotation causes mass cache misses | Out-of-order rollout or broken compatibility | CPU/latency spikes, handshake drops under overload | Graceful rotation, capacity headroom, fallback, staged rollout |
| TLS-R08 | Excessively long ticket lifetime | Unbounded key/session lifespans | Extends stale state use and leak blast radius | Risk-based lifetimes, key retirement, traffic reviews |
| TLS-R09 | Session cache overflow or crash | High load, missing memory/HA limits | Degraded performance, errors if fallback brittle | Cache caps, metrics, scaling, resilient full-handshake path |
| TLS-R10 | 0-RTT enabled on admin/payment APIs | Edge accepts early data while backend is unaware | Side effects, races, duplicate transactions | Narrow route allowlist or disable; enforce backend app policy |
| TLS-R11 | Cert validation bypassed for resumption | Client/SDK runs insecure config | Connection accepts rogue peer | Enforce PKI/SAN checks, test full/fallback |
| TLS-R12 | Session ticket confused with HTTP session | App authorizes from TLS resume flag | Authorization bypass or wrong identity | Strictly separate TLS layer from app authn/authz |
| TLS-R13 | Blind spot on alternate edges | SIEM ingests only one region/node | Misses cluster-wide 0-RTT or key drift | Per-node telemetry, heartbeats, rollout audits |
| TLS-R14 | Raw ticket/PSK written to logs | Long-lived TLS debug or PCAP/keylog export | Session secrets and privacy metadata exposed | Redaction, RBAC, retention, incident playbooks |
| TLS-R15 | Unverified origin TLS behind proxy | Only client–edge TLS audited | Internal traffic risks rogue peer despite edge resumption | Origin TLS validation, mTLS, firewalls, origin restrictions |
| TLS-R16 | Resumption uses deprecated algorithms | Old state reused ignoring new policy | Violates internal security baseline | Policy versioning, reject/fallback, cipher/protocol checks |

### 14.3. STRIDE at the TLS Resumption Layer

- **Spoofing:** unauthorized actor holding state/PSK or credentials tries to resume; verify PSK binders and auth context.
- **Tampering:** modifying tickets/ClientHello or key distribution/policies; TLS protects transcript/ticket integrity when implemented cleanly, yet admin controls remain vital.
- **Repudiation:** missing audits when toggling 0-RTT, changing lifetimes, or accepting out-of-scope tickets; enforce approved changes and trace IDs.
- **Information disclosure:** leaking PSKs/ticket protection keys, TLS key logs, or tracking users across sessions via ticket identities.
- **Denial of Service:** rotation storms, cache failures, or full-handshake floods exhausting TLS terminator CPU.
- **Elevation of privilege:** stale resumed auth context honored after app permissions or mTLS client identities were revoked.

Never lump every case under “stolen ticket equals instant login.” Holding **opaque ticket bytes** differs from holding **the secret PSK**, and opening a TLS channel differs from holding application permissions. Assess exploitability using TLS version, key exposure, binders, identity policies, and app behavior.

### 14.4. Defensive Attack Tree

~~~mermaid
flowchart TD
    G["Risk objective: abusing resumption"] --> A{"Attack surface"}
    A --> K["Keys / ticket state"]
    A --> E["0-RTT early data"]
    A --> I["Identity and session scope"]
    A --> P["Availability and policy"]
    K --> K1["Secret manager, rotation,\nkey isolation, audit"]
    E --> E1["Disable/route policy,\nanti-replay, idempotency"]
    I --> I1["mTLS revocation, tenant/SNI/ALPN,\napplication authorization"]
    P --> P1["Full-handshake fallback,\ncapacity, staged rollout"]
    K1 --> R["SOC/NOC review and testing"]
    E1 --> R
    I1 --> R
    P1 --> R
~~~

This diagram outlines **defensive coverage**, not exploitation steps. Capabilities of an insider holding secrets differ radically from a passive wire observer or holder of opaque ticket identities.

## 15. Troubleshooting Session Resumption

### 15.1. Start by Classifying Symptoms

| Symptom | Potential Causes | Proper Checks |
| --- | --- | --- |
| No “Reused” seen on fresh TLS connects | Client drops tickets, server doesn't issue, mismatched key scope, timeout | Check ticket issuance, ClientHello PSK offer, server acceptance, TLS version |
| Tickets issued yet low hit rate | Mostly first-time clients, LB switches nodes, frequent key rotation | Break down by client/edge/region; verify hit-rate denominator |
| TLS 1.3 resumption doesn't cut RTT much | Both full and 1-RTT resumed take ~1 RTT | Measure CPU, handshake bytes, TLS latency; fix RTT expectations |
| Full handshakes spike after restart | Cache wiped, ticket protection keys rotated | Check fallback, CPU, rollout order, secret lifecycle |
| Resumption works in one region, fails in another | Region keys/policies/ALPN differ or ticket state unshared | Per-region key IDs, config versions, TLS logs |
| 0-RTT requests receive 425 | Server/gateway declines early data | Route policy, backend support, client retry logic |
| 0-RTT creates duplicate transactions | Replay or broken retry/idempotency logic | Request IDs, idempotency store, edge logs, backend side effects |
| Revoked mTLS identity keeps connecting | Ticket reuses stale auth context, un-invalidated role cache | Revocation policy, session lifetimes, request authorization |
| Client throws cert error after rotation | CA/SAN/hostname/trust mismatch | Full handshake cert chain, SNI, client trust store; never disable verify |
| SSL session file lacks TLS 1.3 ticket | Client closed before `NewSessionTicket` arrived | Wait for post-handshake ticket and inspect tool behavior |
| QUIC 0-RTT behaves unlike TCP/TLS | Different transport params, UDP path, QUIC policies | QUIC-specific logs, handshake/early-data counters |
| Cache hit yet app returns 401/403 | TLS succeeded while app identity/authorization denied | App auth logs, token expiry, session cookies |
| Resumption hit yet origin 502/504 | Failure on another TLS/proxy/backend hop | Inspect every hop, health checks, origin cert |
| TLS CPU rises when blocking old tickets | Full handshakes increased | Autoscaling/capacity, verify safe failover |
| Missing session events on one node | Broken telemetry exporter/collector | Heartbeats, event lag, log pipelines |

### 15.2. Diagnostic Flowchart

~~~mermaid
flowchart TD
    A["Resumption misses expectations"] --> B{"Truly a new TLS connection?"}
    B -- "No" --> B1["Existing connection reused\n(HTTP pooling / multiplexing)"]
    B -- "Yes" --> C{"Client holds ticket/PSK state?"}
    C -- "No" --> C1["Check NewSessionTicket,\nclient cache, close timing"]
    C -- "Yes" --> D{"Client sends valid PSK offer?"}
    D -- "No" --> D1["Check TLS version,\nSNI/ALPN, session expiry"]
    D -- "Yes" --> E{"Server accepts PSK?"}
    E -- "No" --> E1["Check ticket keys, node,\npolicy, auth context, fallback"]
    E -- "Yes" --> F{"Application errors?"}
    F -- "Yes" --> F1["Separate 0-RTT, HTTP auth,\norigin routing, backend"]
    F -- "No" --> G["Measure performance, privacy,\nand replay bounds"]
~~~

**The top branch is critical:** if clients reuse an active TLS connection, seeing zero new resumptions is completely normal. Never turn on risky features just to make dashboards display higher ticket counts.

### 15.3. When TLS 1.2 and TLS 1.3 Behave Differently

If tests show TLS 1.2 “Reused” while TLS 1.3 always shows “New,” verify:

1. Does the server actually support/send **TLS 1.3 `NewSessionTicket`**?
2. Does the client wait for **post-handshake** tickets before saving state?
3. Do OpenSSL/JDK/providers support TLS 1.3 resumption and your state export/import flow?
4. Did TLS 1.3 policy, `psk_key_exchange_modes`, or ALPN/SNI shift?
5. Do test connections hit **the exact same endpoint/context**, or did an LB switch nodes?

Never downgrade to TLS 1.2 to “restore resumption.” Prioritize **TLS 1.3 with strong auth and policies**; if an old library lacks TLS 1.3 resumption, plan upgrades rather than weakening security settings.

### 15.4. Ticket Rotation vs. Revocation

**Rotation** proactively introduces a new key and issues fresh tickets under it. **Revocation** rejects untrusted state/identities, potentially requiring invalidating active tickets and session caches per platform mechanics.

When an mTLS client credential is revoked:

- Do not merely rotate the server certificate.
- Do not merely wait for application cookies to expire.
- Check whether issued resumption tickets **remain accepted** and how open TLS sessions behave.
- Enforce API authorization/revocation independently of TLS.
- Where necessary, enforce fresh handshakes or invalidate scoped tickets.

### 15.5. Measure Before Editing Configs

A test might show **+8% CPU** after shortening ticket lifetimes, yet TLS itself may not be the culprit: connection rates, request volumes, or WAF rules may have shifted simultaneously. Compare **matching traffic volume, TLS versions, ALPN, edge groups, session attempts, and time windows**, then correlate against key rollouts.

Never extrapolate production CPU or RTT from a single localhost laptop test. Labs prove **mechanics**; real benchmarks require realistic load models governed by performance and security policies.

## 16. Practical Resumption Security Rollout Plan

### 16.1. Step 1 — Map TLS Termination and Trust Scopes

Document:

- Hostnames/SNI, ALPN, TLS versions, and certificates/CAs used.
- TLS termination points: CDN/WAF, load balancers, reverse proxies, service mesh sidecars, and backends.
- Ticket-key or PSK state scopes per TLS termination cluster, tenant, and region.
- Client populations: browsers, mobile, machine-to-machine, IoT, mTLS clients.
- Whether 0-RTT is supported, enabled anywhere, and whether backends see early-data markers.
- Full-handshake fallback paths on node restarts, rotations, or validator outages.
- Firewall/IDS/IPS, VPN, and segmentation boundaries per hop.

Deliver a **connection and ownership diagram**: who owns TLS policy/ticket keys and who enforces application authorization.

### 16.2. Step 2 — Security Baseline

Before optimizing:

1. Prefer **TLS 1.3** with approved ciphers/groups/certificates; disable obsolete protocols/ciphers per organizational policy.
2. Never skip **certificate chain/hostname verification** on any hop.
3. Bound ticket lifetimes, govern key scopes, and protect resumption state.
4. **Keep 0-RTT disabled by default** unless a clear use case and vetted anti-replay policy exist.
5. Define handling for **mTLS revocation, role changes, and step-up auth** across resumed sessions.
6. Ensure full-handshake fallback preserves proper authentication and policies.

### 16.3. Step 3 — Telemetry and Performance Baseline

Collect pre-change numbers: **full/resumed handshakes, ticket acceptance, 0-RTT state, p50/p95/p99 latency, CPU, memory, session caches, TLS errors, HTTP success/latency, and failover results**.

Break down metrics by **TLS termination hop, region/node, version, ALPN, and application group**. If SIEM receives events from only one edge region, log that **visibility limit** rather than reporting the whole fleet healthy.

### 16.4. Step 4 — Controlled Rollout

Sequence:

1. Enable TLS 1.3 resumption per product defaults/capabilities in lab, **keeping 0-RTT off**.
2. Verify full/resumed handshakes and fallback after ticket expiration.
3. Design key rotation with sensible overlap windows, versioning, and protected secret distribution.
4. Test routing across nodes/regions; confirm unshared keys fall back cleanly to secure full handshakes.
5. Test certificate swaps, mTLS policy changes, SNI/ALPN shifts, and tenant isolation against unauthorized cross-scope reuse.
6. Canary by region/hostname where supported; watch CPU, handshake errors, and app metrics.
7. Consider 0-RTT only for narrow vetted use cases with sound anti-replay, app policy, and capacity headroom.
8. Record policy version, owner, approvals, and rollback steps.

### 16.5. Step 5 — Test the Rollback Plan

A sound rollback can:

- Restore prior key distribution/policy within approved bounds.
- Temporarily **stop accepting faulty tickets** while serving **valid full TLS handshakes**.
- Disable 0-RTT independently without disabling TLS 1.3.
- Scale standby TLS terminator capacity to absorb extra full handshakes.
- Verify client mTLS and application authorization remain unrelaxed.
- Check APIs, DNS/TCP/QUIC, origin TLS, firewall routes, and live edge states.

**Never roll back by disabling certificate validation, exposing origins straight to the Internet, or accepting unchecked early-data writes.** Restore availability without breaking trust boundaries.

### 16.6. Step 6 — Lifecycle Operations

Whenever changes hit **TLS software, JDK/OpenSSL versions, HSM/secret providers, LB topology, CDNs, hostnames/ALPN, certificates, mTLS CAs, or authorization policies**, re-run tests for resumption, key rotation, fallback, and 0-RTT.

Schedule periodic reviews ensuring:

- Ticket lifetimes/rotations stay within risk targets.
- Out-of-scope tenants/regions receive no shared ticket keys.
- Sensitive APIs do not accidentally accept early data.
- mTLS revocation and authorization remain enforced.
- Logs contain zero secrets.
- SOC/NOC receive alerts on key-rollout or telemetry failures.

## 17. Real-World Scenarios and Design Decisions

### 17.1. Case A — Resumption Rate Drops When Shifting Load to Another Region

An API in edge region A shows a 70% hit rate among measured handshakes. After shifting 30% of traffic to region B, overall hit rate drops sharply while TLS stays healthy and HTTP transaction success holds steady.

**Assessment:** region B may not share ticket-key state with region A, fresh clients lack matching tickets, or region B uses a different TLS policy. This **is not automatically a security incident**, nor necessarily a reason to share keys globally.

**Actions:**

1. Inspect per-region TLS versions, full/resumed counters, and key versions.
2. Check ticket issuance/acceptance and LB routing pre/post shift.
3. Assess CPU/TLS latency and app SLOs; optimize only if impact warrants.
4. If weighing key sharing, assess **blast radius**, access controls, and synchronized rotation.
5. Maintain full-handshake fallback and verify zero cert/auth errors.

**Sample takeaway:** a lower hit rate can be an acceptable price for **per-region key isolation**, especially when full handshakes meet SLAs.

### 17.2. Case B — Duplicate Transactions After Enabling 0-RTT

A team enables 0-RTT across an entire API host to cut mobile latency. Several order-creation requests begin executing twice. The system uses client auto-retries, multi-region LBs, and lacks backend idempotency keys.

**Hypotheses:** duplicates could stem from **early-data replay**, client retries after 0-RTT rejection, queue/job retries, or app bugs. Seeing two close order IDs alone **does not prove TLS caused it**.

**Verification steps:**

| Data | What to Inspect |
| --- | --- |
| Edge TLS logs | Which connections used early data, accepted/rejected, ticket identity or safe correlation |
| HTTP gateway logs | Request ID, trusted `Early-Data` marker if any, route, method, status, retries |
| Backend logs | Transaction IDs, idempotency keys, side effects, storage commit timestamps |
| Multi-region gateway | Anti-replay stores, state sync, and request arrival timestamps |
| Client telemetry | Retry behavior, `425`/timeout errors, and user transactions |

**Safe response:** disable early-data processing on **state-writing routes** while keeping TLS 1.3 and 1-RTT resumption active; fix application idempotency and retry semantics. Never wipe transaction history or turn off TLS just to silence duplicate alerts.

### 17.3. Case C — Client Certificate Revoked Yet API Still Accepts Connections

A service enforces mTLS. Workload X's certificate is revoked at 11:00, yet a new client connection logs as **resumed** at 11:02, and the backend returns HTTP 200 for a protected API.

This warrants **serious investigation**, as resumption may be relying on stale auth context or backend authorization may lack revocation checks. Still, verify whether the client truly used the revoked credential, TLS terminator state, session caches, and revocation policy before declaring a confirmed bypass.

**Workflow:**

1. Confirm effective revocation time, certificate identity, and CRL/OCSP/policy state.
2. Inspect full/resumed handshake evidence and ticket acceptance.
3. Identify the mTLS peer identity attached to the request and resumption lifetime/context.
4. Verify whether the backend can **re-evaluate permissions** and bind identities cleanly.
5. Force fresh authentication or invalidate related tickets per TLS stack capability.
6. Enforce authorization stripping workload X's privileges; audit other TLS termination paths.
7. Monitor post-change and retain case evidence without logging raw PSKs/tickets.

**Key lesson:** TLS resumption and credential/role revocation **do not automatically share the same lifecycle**.

### 17.4. Case D — Origin Still Runs Legacy TLS 1.2 Ticket Keys

The CDN/WAF runs TLS 1.3 client-side with policy-compliant ticket rotation. Yet the origin reverse proxy runs TLS 1.2 with unrotated ticket keys shared across nodes via an overly permissive secret store.

**Issue:** the system holds at least **two security contexts**. Strong client-facing TLS A does not neutralize key-lifetime and access-control risks on TLS B.

**Actions:**

- Inventory TLS versions/ciphers across both client–edge and edge–origin.
- Audit origin cert validation, mTLS, and allowed peer lists.
- Audit TLS 1.2 ticket key lifecycles or upgrade to supported TLS 1.3 models.
- Tighten secret distribution access, establish rotation, and verify full fallback.
- Never extrapolate “client sees TLS 1.3” to mean the entire path uses TLS 1.3.

### 17.5. Case E — Resumption Drops After Switching SNI and ALPN

A team migrates an API from `api-a.example.test` to `api-b.example.test`, and from HTTP/1.1 to HTTP/2. Clients intermittently perform full handshakes despite saved tickets.

**Proper explanation:** tickets may bind to the old hostname/protocol context, TLS libraries partition caches by endpoint, server policy changed, or another node lacks the key. **Do not force cross-host resumption state sharing just to eliminate full handshakes** without an approved scope design.

**Expected result:** full handshakes perform proper certificate/hostname validation for the new host; resumption subsequently builds **within the new context**.

### 17.6. Case F — CPU Spikes After Emergency Ticket Invalidation

The SOC suspects a ticket protection key leaked and mandates purging the old key. Post-emergency rotation, surging full handshakes spike TLS terminator CPU and p95 handshake latency.

**Assessment:** this is a **predictable availability trade-off** when invalidating a batch of tickets. The right response is never re-enabling the suspect key; instead:

1. Scope the leaked key and which nodes/tenants held access.
2. Maintain full authentication and certificate validation requirements.
3. Scale capacity, rate-limit invalid traffic, or pace rollout per procedure.
4. Watch p95 handshakes, TLS errors, and transaction SLOs.
5. Distribute the fresh key cleanly, confirming every node retired the old key.
6. Audit secret store permissions, export trails, and future key lifetimes.

### 17.7. Case G — Java HTTP Client Shows Zero Resumptions

A Java team uses a pooled HTTP client, fires 1,000 API calls, and expects 1,000 session resumptions. Logs show only one full TLS handshake.

**Analysis:** all requests likely reused **one or a few open HTTPS connections**, especially over HTTP/2. Zero new handshakes occurred to resume. Measure **connection counts** and open **two independent TLS connections** in a lab to test resumption mechanics; never disable pooling in production just to inflate resumption metrics.

### 17.8. Case H — Wi-Fi Roaming Causes Mobile App to Reconnect

A device roams from corporate WLAN to cellular and opens a fresh QUIC connection. It may try session resumption with an old ticket, or QUIC connection migration may keep the old connection alive if conditions allow. These two behaviors **differ**; the mobile app may still need to re-authenticate at the API if app tokens expired despite clean TLS resumption.

**Verification:** separate **new QUIC handshake/resumption** from **migration of an existing connection ID**, then inspect DNS, network policy, tokens/authz, and client latency.

## 18. Production Verification Checklist

### 18.1. Protocols and Clients

- [ ] Inventory TLS termination points, hostnames/SNI, ALPN, TLS versions, cipher policies, and owners.
- [ ] Clients/servers prefer TLS 1.3 where approved; never retain legacy versions/ciphers just for resumption.
- [ ] Certificate chains, SAN/hostnames, and trust roots properly verified on every hop.
- [ ] Resumption state protected; tickets/PSKs never leaked into HTTP layers or application cookies.
- [ ] Teams understand when HTTP/2 pooling or QUIC migration avoids **creating new handshakes**.
- [ ] Tests cover new connections lacking tickets or holding expired tickets.

### 18.2. Ticket Keys, Policies, and Identity

- [ ] Keys/lifetimes/rotation reviewed per risk classification.
- [ ] Key distribution enforces least privilege, auditing, and region/tenant/service isolation.
- [ ] Supports key versioning, graceful rotation, and full-handshake fallback once old keys retire.
- [ ] Tickets from one context cannot arbitrarily resume in another tenant/environment.
- [ ] Tested certificate rotation, SNI/ALPN changes, key loss, and multi-node failover.
- [ ] TLS 1.3 uses PSK+DHE where forward secrecy is required and supported.
- [ ] mTLS client identity/role revocation handled even when valid tickets exist.
- [ ] Application authorization runs independently on every request.

### 18.3. 0-RTT Early Data

- [ ] 0-RTT **disabled** unless backed by clear use cases, risk review, and app policy.
- [ ] Payment/admin/data-mutating routes excluded from 0-RTT outside strictly verified designs.
- [ ] Never treat GET as safe purely by method name.
- [ ] Multi-node/region anti-replay policy engineered if 0-RTT is active.
- [ ] Backends recognize or are shielded from rejected early-data requests.
- [ ] Retry semantics, idempotency, and `425 Too Early` tested with synthetic data.
- [ ] Monitor `early_data` accepted/rejected, duplicate effects, and privacy impacts.
- [ ] Early data can be toggled off independently without disabling TLS 1.3.

### 18.4. Observability, Response, and Data Protection

- [ ] Counters track full/resumed handshakes, ticket issuance/acceptance, and rejection reasons where available.
- [ ] Track p50/p95/p99 handshake latency, CPU, and app availability per TLS hop.
- [ ] Health checks monitor edge exporters, key distribution, and session caches.
- [ ] Never store raw tickets, PSKs, session key logs, or Authorization tokens in shared SIEMs.
- [ ] RBAC and retention govern TLS debug traces, key audits, and forensic artifacts.
- [ ] Canary/rollback plans and capacity headroom exist for full handshakes post-rotation.
- [ ] SOC/NOC contacts, change tickets, policy versions, and key-exposure playbooks in place.
- [ ] Cross-tested across TCP/HTTP2, UDP/HTTP3 where enabled, and key regions/tenants.

### 18.5. Sample Acceptance Criteria

| Criterion | PASS When | FAIL / Investigate When |
| --- | --- | --- |
| Full handshake | Proper cert validation and valid app connection | Accepts wrong certs or falls back insecurely |
| Resumption | Valid context ticket accepted; clean full fallback on miss | Accepts expired/cross-tenant/out-of-policy tickets |
| PSK+DHE | Negotiated mode verified when mandated | Server falls back to `psk_ke` outside policy |
| mTLS authorization | Active identity/roles work; revoked rejected per policy | Stale ticket bypasses revocation/authorization |
| Ticket rotation | Nodes adopt new key, old key retires smoothly, SLOs hold | Key distribution leaks or mass handshake errors |
| 0-RTT disabled | Zero early-data writes; policy logs accurate | Edge processes state-changing requests pre-handshake |
| 0-RTT conditionally enabled | Approved routes only; duplicate/replay controls proven | Uncontrolled retries or duplicate side effects |
| Multi-tenant/region | Tickets rejected outside authorized scope | Cross-scope acceptance occurs undesigned |
| Telemetry | Full/resumed/early-data and health metrics complete | Missing logs or PSKs/key material exposed |
| Origin security | Every TLS hop verifies peer and network policies | Client–edge TLS healthy yet origin TLS skips checks |

## 19. Design Exercise and Review Questions

### 19.1. System Design Exercise

An enterprise deploys:

~~~text
Web/mobile client
      |
      | TLS 1.3 / HTTP/2 or HTTP/3
      v
CDN + WAF + Load balancer (multi-region)
      |
      | TLS to origin
      v
Reverse proxy / API gateway
      |
      | mTLS in service mesh
      v
Orders API / Payment API / Identity API
      |
      v
Database / event bus
~~~

The system handles many short connections and needs lower TLS termination CPU. Two regions can fail over traffic to each other. The site runs read-only, payment, account, and partner webhook APIs. Several services require mTLS client certificates.

**Deliverables**:

1. **Diagram each TLS termination point**, naming peers/certificates, owners, and differences across TLS A/B/C.
2. **Resumption decisions** per hop: TLS versions, session caches/tickets, PSK+DHE, ticket lifetimes/key scopes, and fallbacks.
3. **Partition routes** eligible for 0-RTT from routes strictly rejecting early data, justified by **side-effect semantics** rather than HTTP methods alone.
4. **Ticket-key rotation plan** across both regions, covering current/previous keys, tenant spaces, and events that lower hit rates.
5. **Handling revoked mTLS clients**: rotating certificates, revoking identities, and checking authorization while tickets remain alive.
6. **12 tests**: full handshake, resumed, expired ticket, wrong SNI/ALPN, cert error, cross-tenant, region failover, key rotation, 0-RTT deny, backend retry, origin TLS, and fallback capacity.
7. **Metrics and alerts** per hop: full/resumed, accepted/rejected early data, p95 latency, CPU, key rollout, SIEM telemetry gaps.
8. **Response plan** for suspected ticket-key leak without dropping certificate validation or opening origin bypass.

**Pass criterion:** design preserves proper TLS 1.3/peer checks; never conflates TLS sessions with app logins; blocks side-effecting 0-RTT; scopes ticket keys tightly; maintains full fallback without weakening security.

### 19.2. Self-Check Questions

**Q1.** How does session resumption differ from reusing an open TCP/TLS connection?

*Hint:* Resumption establishes **a new TLS connection** using state/PSK from an earlier session; connection reuse sends more requests over an existing connection without a new handshake.

**Q2.** How does a TLS 1.2 session ID differ from a TLS 1.2 session ticket?

*Hint:* Session IDs normally index server-cached state; tickets let clients hold server-protected blobs so servers restore state without central cache lookups.

**Q3.** In TLS 1.3, when can the server send `NewSessionTicket`?

*Hint:* Normally after the initial handshake inside the protected TLS channel. Clients closing too early may miss saving it.

**Q4.** Does holding a ticket guarantee the next connection resumes?

*Hint:* No. Tickets can expire, be unknown to another server/node, mismatch SNI/ALPN/context, or be declined by policy.

**Q5.** What does a PSK binder do, and what does it not do?

*Hint:* Verifies the client knows the right PSK during resumption offers; never grants business permissions or replaces mTLS/app authorization.

**Q6.** Compared to a full TLS 1.3 handshake, does TLS 1.3 1-RTT resumption always save an RTT?

*Hint:* No. Both typically take about one RTT; 1-RTT resumption clearly saves handshake compute/bytes. Only **0-RTT** sends early app data prior to the handshake reply.

**Q7.** Why prefer `psk_dhe_ke` over `psk_ke` in many systems?

*Hint:* PSK+DHE adds fresh (EC)DHE and forward secrecy for resumed 1-RTT traffic; PSK-only adds no fresh ephemeral exchange.

**Q8.** If a resumed handshake uses PSK+DHE, does 0-RTT early data get the same forward secrecy?

*Hint:* No. Early data is encrypted before the new DHE contributes to traffic secrets, so it lacks fresh-DHE forward secrecy.

**Q9.** Are ticket lifetimes equal to login JWT/cookie expirations?

*Hint:* No. TLS session state and app authn/authz lifecycles are independent.

**Q10.** Why does a TLS 1.2 session ticket pose a major risk if its encryption key leaks?

*Hint:* Session secrets may be recovered depending on implementation, exposing resumed sessions; full-handshake ECDHE does not excuse ignoring long-term ticket key protection.

**Q11.** Why might a TLS 1.3 ticket fail across two edge nodes?

*Hint:* Different key scopes, key versions, cache state, policies, or tenant/SNI/ALPN. Secure full fallback remains a safe result.

**Q12.** Why keep 0-RTT off for payment APIs?

*Hint:* Replay/retries can trigger duplicate side effects; 0-RTT lacks post-handshake replay guarantees. Keep off or enforce strict controls.

**Q13.** Is an HTTP GET always safe under 0-RTT?

*Hint:* No. Poorly designed apps may trigger indirect state changes or enforce strict identity, sensitivity, and replay rules.

**Q14.** Is a per-region local anti-replay cache enough if two regions can receive identical early data?

*Hint:* Not reliably. Cross-node sync races and app-layer guards must be assessed; ideally never run side-effecting requests on 0-RTT.

**Q15.** A user logs out yet TLS resumption still works: is that always a bug?

*Hint:* Not necessarily. TLS sessions and user logins are separate; the app must reject auth-gated requests once tokens/sessions revoke. It's a bug only if resumption replaces app auth.

**Q16.** An mTLS certificate is revoked yet a resumed connection is accepted. What must be inspected?

*Hint:* Ticket auth context, revocation/invalidation policy, fresh-handshake rules, ticket issuance timing, and backend authorization.

**Q17.** Why doesn't enabling TLS 1.3 tickets on a CDN prove the origin is encrypted?

*Hint:* Client–CDN and CDN–origin are independent TLS connections; inspect origin TLS and network policies separately.

**Q18.** After rotating a server certificate, can a successful resumed handshake verify the new certificate?

*Hint:* Insufficient. Resumed handshakes typically omit sending the full certificate; verify with a fresh full handshake using matching hostname/SNI and trust store.

**Q19.** Why shouldn't seeing one full handshake across hundreds of HTTP/2 requests be flagged as an error?

*Hint:* HTTP/2 multiplexing serves many requests over one open TLS connection without new handshakes per request.

**Q20.** If SIEM sees full-handshake CPU rise after rotating keys, should you re-enable the suspect old key?

*Hint:* No. Assess impact, scale capacity, and keep full fallback; handle compromised secrets and rotation safely.

### 19.3. Simulated Log Evaluation Exercise

Suppose a system reports:

~~~text
Time: 09:00Z
Edge A, TLS 1.3: full=700, resumed=300, 0rtt_accepted=0
Edge B, TLS 1.3: full=800, resumed=200, 0rtt_accepted=0

Time: 09:15Z (after key rotation)
Edge A, TLS 1.3: full=950, resumed=50, 0rtt_accepted=0
Edge B, TLS 1.3: full=990, resumed=10, 0rtt_accepted=0

Other signals:
  TLS handshake errors: no significant increase
  API transaction success: stable
  Edge CPU: +12%
  TLS p95 latency: slight increase
  Key distribution logs: Edge B received new key later than A
~~~

**Questions:**

1. Compute resumption hit rates per Section 12.2's formula for A and B at both timestamps.
2. Is there evidence user sessions broke? Why or why not?
3. What explains Edge B being lower than A?
4. Which logs verify ticket-key rollout rather than guessing load-balancer issues?
5. What is a safe fix if the old key still must retire?

**Reference answers:**

| Measurement Point | Pre-Rotation | Post-Rotation |
| --- | --- | --- |
| Edge A | 300 / (700+300) = **30%** | 50 / (950+50) = **5%** |
| Edge B | 200 / (800+200) = **20%** | 10 / (990+10) = **1%** |

These ratios reflect **completed handshakes observed**, not total HTTP requests. Check node key versions, secret distribution, and ticket rejection reasons if logged; do not claim users logged out or data leaked. Keep full fallback, size capacity, and synchronize rollouts **without restoring suspect keys**.

## 20. Summary

- **Session resumption** builds **a fresh TLS connection** using state from a prior session—not keeping an old TCP socket open, not HTTP cookies, and not granting API permissions.
- **TLS 1.2** uses session IDs/caches and session tickets; **TLS 1.3** uses PSK resumption via **`NewSessionTicket`**, PSK identities, and binders.
- **Full TLS 1.3 and resumed 1-RTT** typically both take one RTT; 1-RTT resumption saves handshake work. **0-RTT** sends early data sooner yet carries **replay risk** and should stay off by default for sensitive apps.
- **PSK + (EC)DHE** adds forward secrecy to resumed 1-RTT traffic; **PSK-only** lacks fresh DHE, and **0-RTT early data** gets no fresh-DHE forward secrecy.
- **Ticket protection keys and resumption PSKs are secrets** requiring protection, rotation, bounded lifetimes, tight scopes, and auditing. Never write raw tickets/PSKs to logs or source code.
- **No ticket is guaranteed to resume**: expiry, node shifts, key rotation, TLS policy, SNI/ALPN, or mTLS context changes trigger safe **full-handshake fallbacks**.
- **Certificates, mTLS identity, and application authorization** have separate lifecycles. Resumption never replaces initial certificate validation and never authorizes revoked API privileges.
- Across **CDNs/WAFs, reverse proxies, service meshes, and cloud**, each TLS hop holds its own tickets/certs/policies; edge resumption never proves origin protection.
- **HTTP/2 pooling, HTTP/3/QUIC, and QUIC migration** must be separated from TLS resumption; base decisions on live handshakes and telemetry at each termination point.
- Sound operations need **full/resumed/0-RTT metrics, key-rollout health, CPU/latency/SLO tracking, fallback tests, canary/rollback, and key-exposure response**.
- Resumption efficiency must never trade away **certificate verification, privacy, app authorization, or business safety**. The goal is cutting connection overhead **while keeping all trust boundaries intact**.
