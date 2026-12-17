# Encryption in Transit

> **Chapter:** Secure communication  
> **Module:** `SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES`  
> **Focus:** Designing secure transport channels with TLS, peer authentication, and key/certificate management to protect paths across trust boundaries. The module's goal is to apply **least privilege**, **secure defaults**, **defense in depth**, **fail-secure error handling**, identify **trust boundaries**, reduce the attack surface, and evaluate architectural decisions before deployment.

## 1. Opening scenario: HTTPS at the gateway, yet data travels in plaintext

A SaaS application allows staff to download customer reports. Initial diagram:

```text
Browser --HTTPS--> CDN/Load Balancer --HTTP--> Report API
                                                |
                                                +--TCP without TLS--> Database
                                                |
                                                +--HTTP--> Export Worker
                                                |
                                                +--HTTP--> Object Storage Proxy
```

The development team says, "The application already uses HTTPS." That statement is true for **one connection segment**: browser to CDN/load balancer. However, the backend, database, worker, and proxy each have separate communication paths. If any segment traverses an environment with observers or active tampering under the threat model, data can be read, altered, or leak credentials right after the first connection is decrypted.

Placing the system inside a VPC, private subnet, or cluster **does not automatically encrypt payloads on internal segments**. Even when those segments are currently shielded from unauthorized network access, the design must clearly document **where encryption starts and stops**, **who can see plaintext**, and **who has privileges to configure the path**.

Another issue: a service may enable TLS yet **fail to properly verify the peer's certificate or identity**. It could then establish an encrypted connection to a spoofed endpoint. Therefore, "having a padlock icon" or "having TLS" is not sufficient to conclude that the entire flow is secure.

**Key question:** Data travels **from which principal, through which points, to which assets**, and on each segment **who is allowed to view, modify, or route** that data?

### Learning outcomes

After this lesson, learners can:

1. Distinguish confidentiality, integrity, and peer authentication provided by a secure channel; explain what TLS **does not** solve.
2. Map all data paths in a system, identifying TLS termination, plaintext boundaries, and indirect call paths.
3. Select modern TLS, verify certificates/hostnames, and configure fail-secure behavior without using "skip verification" to fix deployment errors.
4. Design properly scoped mTLS and workload identity, separating service authentication from user authorization.
5. Handle HTTP/HTTPS, gRPC, queues, databases, caches, WebSockets, service meshes, and protocols with security upgrades.
6. Build plans for certificate issuance/rotation/revocation, assigning ownership, metrics, and dependency incident handling.
7. Conduct negative testing to detect plaintext hops, forged/mismatched certificates, downgrades, wrong endpoints, and unauthorized access.

## 2. What does encryption in transit protect, and what does it not?

**Encryption in transit** uses appropriate protocols/cryptography to protect data **during exchange between two points**. In web and service-to-service applications, the common mechanism is TLS or protocols built on TLS. A properly established and verified TLS channel can provide:

- **Confidentiality:** an observer on the wire cannot easily read protected application content.
- **Integrity:** unauthorized modification of protected records is detected by the protocol's integrity mechanisms.
- **Peer authentication:** the connecting party verifies the peer's identity against a trusted source and identity contract; TLS server authentication is standard, while client authentication depends on design.
- **Protection against certain injection, spoofing, and MITM attacks in transit:** when authentication and key management are implemented properly.

| Security question | What suitable TLS solves | Remaining issues |
|---|---|---|
| Can an eavesdropper in transit read the payload? | Encrypts application records | Legitimate endpoints can read plaintext; logs may record data |
| Can requests be modified in transit? | Protects integrity of transmitted channel data | Internal endpoints/services can still produce bad data or be compromised |
| Who are we talking to? | Verifies peer certificate/identity per config | Peer identity does not prove permission on specific reports, tenants, or APIs |
| Are URLs/client IPs hidden? | Protects much of the application-layer content | IP addresses, traffic sizes, timing, and some metadata may remain visible |
| Is the payload protected after TLS termination? | Not automatically; each connection has its own scope | Subsequent hops and data in memory/at rest still need protection |
| Can a valid user read document B? | TLS does not decide | Requires AuthN/AuthZ by subject–action–resource–context |
| Can an exploited process leak data? | Cannot stop it from exercising its read privileges post-decryption | Isolation, least privilege, secret hygiene, logging, and infra controls |

**Encryption does not equal authorization.** An attacker with a valid account can use HTTPS to call an unauthorized API; if the API lacks authorization, unauthorized content is returned over **a completely valid encrypted channel**.

### 2.1. Encryption, authentication, and authorization are three distinct layers

- **Encryption** protects data from parties lacking keys within the protocol's scope.
- **Authentication** verifies who a peer or principal is based on valid proof.
- **Authorization** decides which specific actions that principal can perform on which resources and under what conditions.

For example, mTLS authenticates `report-worker` as the workload calling `document-service`. The target service must still check whether the worker is allowed `document.export` on the requested tenant's data; a certificate must not become an "all-API access pass."

### 2.2. Who are we defending against?

A useful threat model:

| Adversary / failure | Capability | Consequence of insecure transit | Defense |
|---|---|---|---|
| Passive network observer | Sees packets crossing a segment | Reads credentials, personal data, business content | TLS on that segment, endpoint protection |
| Active path manipulator | Redirects, injects/modifies/replays traffic | Spoofs endpoints, alters operations, steals tokens | TLS + name/cert checks, integrity, required app controls |
| Misconfigured proxy or internal hop | Terminates TLS then forwards HTTP over an unsuitable path | Plaintext exposure at intermediate hop | Trust boundary mapping and re-encryption/network controls |
| Compromised service or proxy | Can read data right at the endpoint | Plaintext, tokens, and keys exposed at processing point | Privilege separation, hardening, data minimization, monitoring |
| Authenticated but unauthorized user | Calls API over HTTPS, modifies resource IDs | Cross-tenant reads if AuthZ is missing | PEP and object policies, never rely solely on TLS |
| Uncontrolled operator changing endpoint or CA | Edits trust config, certificates, or routes | Connects to wrong peer, opens MITM path | Trust store/CA governance, change policy, and auditing |

The threat model must cover **where plaintext appears**, **endpoints that could be compromised**, and **who can alter peer verification settings**, not just packets on the Internet.

## 3. How does TLS work architecturally?

**Transport Layer Security (TLS)** is a channel security protocol widely used in HTTPS and many other client–server protocols. At a high level:

1. The client connects to a server or an endpoint acting in the TLS role.
2. The parties negotiate protocol version and parameters supported by the protocol.
3. The client verifies the server's identity via its certificate/authentication mechanism and the expected target name.
4. Both sides establish session keys through the handshake.
5. Application data is sent as records/messages protected for confidentiality and integrity.
6. When the session ends, session keys and resumption policies are handled per protocol and configuration.

```mermaid
sequenceDiagram
    participant C as Client
    participant S as TLS Server
    C->>S: ClientHello: versions, cipher suites, key share,...
    S-->>C: ServerHello + handshake messages
    S-->>C: Certificate / proof of server identity
    C->>C: Validate chain, hostname, validity, policy
    C->>S: Key confirmation / handshake completion
    Note over C,S: Establish session keys and authenticated channel
    C->>S: Protected application request
    S-->>C: Protected application response
```

This diagram is a **logical description**, not the exact sequence of every message across all TLS versions. In particular, TLS 1.2 and TLS 1.3 differ in handshakes, cipher suites, and certificate handling.

### 3.1. Choosing versions and algorithms

In a modern application architecture:

- Prefer **TLS 1.3** when both ends support it; **TLS 1.2** with a modern configuration may be needed for compatibility.
- Eliminate deprecated protocol versions and algorithms/cipher suites deemed insecure; do not build new systems on SSL or older TLS versions.
- Use maintained TLS implementations and platform/vendor-recommended configurations instead of inventing algorithms, key storage, or handshakes.
- For TLS 1.2, restrict to appropriate cipher suites and key-exchange groups, avoiding choices that fail current security requirements.
- For TLS 1.3, cryptographic parameters and handshakes differ from TLS 1.2; do not blindly copy legacy cipher names/settings into newer version configs.
- Do not downgrade sensitive connections to plaintext to "support legacy clients" when policy requires a protected channel.

**Forward secrecy (FS/PFS)** reduces the risk that future compromise of a long-term key automatically decrypts previously captured sessions, provided the sessions genuinely used a key-exchange mechanism guaranteeing that property and session keys were not leaked. Do not assume absolute guarantees if endpoints are compromised, data is logged, or resumption/PSK configurations differ from requirements.

### 3.2. TLS does not conceal all metadata

A network observer can still see IP addresses and traffic characteristics; domain names may leak via DNS or parts of the handshake depending on protocol/implementation. Mechanisms that encrypt parts of ClientHello (when supported and configured) can reduce some metadata exposure, though not all connections use them.

Never claim "TLS hides everyone communicating, timing, size, and connection destination." If the threat model requires metadata protection, evaluate it separately.

## 4. Certificate verification: encrypting to the right endpoint

A client can establish a TLS channel to a server holding a key matching **any certificate the client accepts**. If the client disables certificate checks or name verification, confidentiality against a path impersonator is no longer guaranteed as intended.

### 4.1. What must be checked

| Check | Why it matters | Common mistake |
|---|---|---|
| **Trust chain** | Certificate is issued/endorsed by an approved trust anchor per policy | Accepting any self-signed certificate unchecked |
| **Endpoint name** | Certificate is bound to the target hostname/identity the client intends to reach | `skip hostname verification`; trusting any cert from the same CA |
| **Time validity** | Certificate has not expired and is currently valid | Skipping expiry checks to avoid deploy failures |
| **Purpose and usage constraints** | Certificate/key usage/policy matches server/client role | Using an unsuitable cert or over-broadening trust |
| **Status and revocation** | Handling certificates/keys that are no longer trusted per system needs | Having no revocation/rotation or failover plan |
| **Trust store/CA ownership** | Who can add CAs, issue certs, and edit trust policies? | Runtime able to add an attacker's CA |

A certificate valid in chain and name proves **the peer has the right to use the corresponding key** under TLS authentication semantics; it does not prove the peer has permission to read/modify any business object.

### 4.2. Why hostname validation matters

Suppose a client wants to connect to `api.example.com`, but DNS or routing is tampered with to point to another server. If the TLS client properly verifies the name and CA source, a typical spoofed server cannot simply present a certificate for a different name and be accepted. If the client only checks "has cert" and skips hostname validation, an attacker can use another trusted cert to trick the client into sending data to the wrong peer.

Some systems use workload identities in SANs or a non-DNS service identifier; the validation policy must then match **the exact expected identifier** per the protocol. Never replace the expected target name with an arbitrary caller-supplied value.

### 4.3. Anti-pattern: disabling peer verification in production

```text
# Illustrative options to avoid:
verifyServerCertificate = false
verifyHostname = false
insecureSkipVerify = true
trustAnyCertificate = true
```

These names are illustrative symbols, not standard configs for any single library. If a certificate is wrong or expired, **fix the issuance configuration, naming, CA, or certificate lifecycle** rather than turning the connection into "encrypted to anyone."

Some tools offer unverified modes for debugging in isolated environments; such modes must never be treated as an operational approach for production data.

## 5. TLS termination: where does plaintext appear?

In web deployments, TLS may terminate at a CDN, load balancer, API gateway, reverse proxy, or at the service itself. **Termination** means that endpoint decrypts the messages for processing or forwarding. After termination, each downstream connection is **a separate channel** that must be evaluated.

```mermaid
flowchart LR
    B["Browser"] -->|"TLS #1"| CDN["CDN / Edge"]
    CDN -->|"TLS #2"| LB["Load balancer"]
    LB -->|"TLS #3"| API["Business API"]
    API -->|"TLS #4"| DB[("Database")]
    API -->|"TLS #5"| W["Worker API"]
    CDN -. "Plaintext in edge processing zone" .-> E["Edge memory/config/logging"]
    LB -. "Plaintext in LB processing zone" .-> L["LB memory/config/logging"]
```

The labels TLS #1–#5 are **independent sessions/channels**, not a single TLS session stretching from browser to database. Every place capable of reading plaintext must be treated as a **trust boundary**, with corresponding identities/privileges, logging/secret hygiene, and administrative access controls.

### 5.1. Deployment models

| Model | When suitable | What to watch out for |
|---|---|---|
| **TLS terminated at the application** | Service needs to authenticate peer directly, fewer components see plaintext | Managing certs/keys on the service, load/scaling overhead |
| **TLS terminated at gateway, HTTP to service** | Only within evaluated scope approved by threat model | Plaintext segment can widen blast radius and fail encrypt-every-hop policies |
| **TLS termination + re-encryption** | Gateway needs L7 routing/WAF, yet backend still needs encryption | Gateway must verify backend, not just enable one-way TLS |
| **TLS passthrough** | Keep TLS to destination service, minimal gateway interference | Loses some gateway L7 features; backend must authenticate and operate TLS |
| **Service mesh mTLS** | Many services need workload identity and internal hop encryption | Bypassing mesh policies/sidecars, app-to-proxy plaintext if present, CA governance |

**Do not label a path "end-to-end HTTPS" if it terminates at a proxy that can read content.** Define precisely which endpoint "end" refers to: client → edge, client → service, or client → ultimate recipient.

### 5.2. Trust boundaries and privileges at a TLS terminator

A reverse proxy may need to read URLs/headers for routing. That does not give the proxy permission to store arbitrary bodies or ship content to an analytics endpoint. If a proxy has decryption privileges, you need:

- Access and operational policies for the proxy.
- Protection for private keys/certificates and route modification rights.
- Restrictions on body/header logging and sensitive data handling.
- Processes for updating TLS configs and testing upstream policies.
- Dedicated channel and identity when the proxy connects to the backend.

A CDN or WAF is an endpoint permitted to inspect/observe data by design, not a "blind pipe" if it performs TLS termination.

## 6. Hop-by-hop TLS differs from application-layer encryption

**Hop-by-hop transport encryption:** Each segment between components uses its own TLS. This protects data in transit between those two endpoints, but **each endpoint can decrypt** and forward processed content.

**Application-layer end-to-end encryption (E2EE):** Application data is encrypted so that only designated recipients can decrypt it under a key model; intermediate proxies can forward ciphertext without knowing plaintext. This is a different architecture with major trade-offs in search, content inspection, key recovery, and business processing.

| Question | Hop-by-hop TLS | Application E2EE |
|---|---|---|
| Are proxies aware of content? | Potentially, where TLS terminates | No, if proxies lack application decryption keys |
| Do business services process plaintext? | Yes, if the service is an endpoint | Depends on where keys reside and processing design |
| Easy integration with WAF, L7 routing, search? | Relatively convenient at termination points | Can be restricted if intermediaries cannot see content |
| Where must keys be managed? | Each TLS endpoint/channel | Application-data decrypting principals and key lifecycle |
| Prevents a compromised end server from reading content? | No | No, if that server is an entity holding keys to decrypt |
| Replaces API authorization? | No | No |

**Do not assume E2EE is a requirement for every system.** Many business workflows require servers to process content. Clearly state **which observers** data must be protected from and which endpoints need read access. Multi-hop TLS can be an appropriate solution if identities, authorization, and plaintext handling at each hop are controlled.

## 7. mTLS: authenticating both ends, yet still requiring authorization

In standard TLS, **the client primarily verifies the server**; the server can authenticate the user at the application layer using sessions/tokens. With **mutual TLS (mTLS)**, the server also requests and verifies the client's certificate, authenticating client identity at the channel layer.

```mermaid
sequenceDiagram
    participant A as Service A (client)
    participant B as Service B (server)
    A->>B: TLS handshake + connection request
    B-->>A: Server certificate / identity
    A->>A: Validate B: CA, name, validity, policy
    A->>B: Client certificate / proof of possession
    B->>B: Validate A: CA, identity, validity, policy
    Note over A,B: Encrypted authenticated service channel
    A->>B: request report.export for report D
    B->>B: Authorize workload + delegated subject + D
    B-->>A: Response if action/resource valid
```

The diagram shows two logical authentication roles; actual messages vary by TLS version. Successful mTLS is only **proof of the channel principal**, not a license to operate on all data.

### 7.1. Workload identity differs from user identity

A request from `report-api` to `report-worker` may have:

- `caller_workload=report-api`, authenticated via mTLS.
- `requested_by=user-A`, bound via a sourced assertion/delegation.
- `action=report.export`, which may differ from `report.read` permission.
- `resource=report-42`, having an authoritative tenant, owner, and state.

The worker must evaluate **the workload's permission to submit jobs**, **the user's or job authority's permission/delegation**, and **permission on that exact resource**. Never let an authenticated service principal pick an arbitrary `requested_by=admin` in JSON to escalate privileges.

### 7.2. Distinguishing a trusted CA from granted permissions

A CA issuing certificates for services can be trusted to authenticate **service identity**, yet service A and service B still have different business permissions. If the server only checks "cert has the right CA" and lets any client call admin endpoints, **a low-privilege workload holding a certificate can overreach**.

Specific policies are therefore needed: which identity may call which RPC, on which tenant/resource, under what conditions. When using a service mesh, network-level authorization is a useful layer; application policies must still handle object-level permissions unknown to the mesh.

### 7.3. Do not share private keys for "mTLS convenience"

Each workload's private key should be issued/stored and scoped appropriately. Do not mount a single broad-privilege certificate/key into every container and expect mTLS to distinguish workloads. Certificate identities must map to the right workload or designed group, with lifecycle, rotation, revocation, and auditing matching risk level.

## 8. Protocol inventory: not every connection is HTTPS

A system may have HTTPS on its web interface while using many protocols on the backend. Security architecture must inventory **every client library, connection URI, and channel**.

| Channel | Common protection | What to verify | Anti-pattern |
|---|---|---|---|
| **HTTP REST** | HTTPS (HTTP over TLS) | `https` URLs, TLS validation, redirects, backend hops | Gateway uses TLS, upstream uses HTTP outside permitted scope |
| **gRPC** | HTTP/2 over TLS, or compatible secure transport | Service identity/hostname, client credentials, RPC policy | `insecureChannel` in production without evaluation |
| **WebSocket** | `wss://` (WebSocket over TLS) | Handshake auth, origin/session, per-message permissions | Using `ws://` to transmit tokens or private data |
| **HTTP/3 / QUIC** | QUIC integrates TLS 1.3 and protects the transport channel | Server/client policy, certificates, routes, and fallbacks | Thinking QUIC handles authz or hides all metadata |
| **Database** | DB driver over TLS with peer verification | CA/name, driver config, DB identity, certificates | Enabling "SSL enabled" without checking certificates |
| **Redis/cache** | TLS when supported by product/deployment, plus ACLs | Certificates and command/key permissions, passwords/tokens | Plaintext `redis://` sending sessions/tokens over protected networks |
| **Message broker** | TLS, possibly combined with mTLS or client auth mechanisms | Broker identity, topic/queue ACLs, producer/consumer identity | Internal broker with cleartext connections + every producer publishing everywhere |
| **MQTT** | MQTT over TLS in supported deployments | Broker certificate, client identity, topic permissions | Using self-asserted device ID as publish authorization |
| **SMTP/IMAP** | Direct TLS or STARTTLS per protocol semantics | Policy requiring TLS, certificates, and peer support | Falling back silently to cleartext when STARTTLS is absent |
| **Object storage/API** | HTTPS/TLS from client to object endpoint | Hostname, signed requests/capabilities, bucket/object permissions | Private bucket accessed over HTTP via a proxy outside trust scope |
| **Custom TCP** | TLS or designed/vetted secure protocol | Peer identity, framing, error handling, and key lifecycle | Custom XOR/encoding called encryption |

Do not solve this by blindly adding TLS "everywhere there is TCP" without analyzing **endpoints able to read plaintext, peer identities, sensitive data, and failover policies**. However, for authentication data or secrets crossing trust boundaries, a properly protected channel and clear evidence are required.

### 8.1. PostgreSQL example: "TLS connection" differs from "verified the right server"

A PostgreSQL application can have different SSL modes; `sslmode=verify-full` is intended to require proper certificate and hostname verification, whereas merely "requiring encryption" **is not necessarily equivalent to endpoint verification**. Exact behavior depends on the driver and environment.

```text
# Conceptual configuration example for a PostgreSQL client supporting these parameters.
host=db.internal.example
port=5432
sslmode=verify-full
sslrootcert=/path/to/approved-ca.crt

# Database auth, least-privilege roles, and data permissions are still needed:
# TLS does not guarantee queries return only the right tenant.
```

If the server certificate uses a different name than the DNS name the client calls, **fix the SAN/DNS/identifier and trust configuration**. Do not switch to a mode that skips hostname checks to "solve" name errors in production.

When using a database proxy, check whether the client verifies **the proxy or the database**, which channel the proxy uses to connect to the database, and whether the proxy can read plaintext/credentials.

### 8.2. Brokers and queues: encryption does not prove a job is valid

An encrypted `producer → broker` connection can stop eavesdroppers from reading jobs in transit. Yet the broker still needs to authenticate producers, enforce topic permissions, constrain messages and consumers; and the worker must still validate job legitimacy.

```text
TLS: who can read/modify packets in transit?
Broker ACL: which producer/consumer can publish/subscribe to which topic?
Application AuthZ: does the job match the actor/action/resource/tenant/state?
Idempotency: can a valid job be executed repeatedly in violation of policy?
```

A message `{"authorized": true}` in an internal queue **does not become an immutable permission** simply because both connections to the broker use TLS.

### 8.3. STARTTLS and upgrading from plaintext

Some protocols allow starting an unencrypted connection and negotiating an upgrade to TLS (*STARTTLS*). If the initial channel can be intercepted and the application treats "STARTTLS not supported" as a reason to send credentials in plaintext, an on-path attacker can create downgrade risks depending on the protocol/implementation.

For paths that **must be encrypted**, configure **mandatory TLS**, verify certificates/peers, and fail when the upgrade cannot occur, rather than leaving the upgrade optional and unmonitored.

## 9. HTTPS in the browser: more than enabling port 443

In web applications, TLS must be paired with a **consistent HTTPS policy** across pages, APIs, media, logins, and sensitive actions.

### 9.1. HTTP redirects and HSTS

A web server can redirect `http://` to `https://`, but the initial HTTP request remains unprotected by TLS; under certain threat models, this redirect path can be intercepted. **HTTP Strict Transport Security (HSTS)** lets supporting browsers record a requirement to use HTTPS only for the host for the policy duration issued over a valid channel. Preloading, when properly applied, can help close part of the first-visit gap.

Review points:

- HSTS must be set over HTTPS and operated consistently across all relevant hostnames/subdomains.
- Choose `max-age` and `includeSubDomains` based on actual operational readiness; domain changes/migrations need a plan.
- HSTS only takes effect for clients supporting that policy; it does not replace TLS checks in mobile apps, backend libraries, or workers.
- Redirects must not leak sensitive data from URLs/queries, cookies, or referrers during an unprotected initial access.

### 9.2. Mixed content and subresources

An HTTPS page loading scripts, media, or other resources over HTTP URLs creates risks, especially if the content is executable or affects the DOM. Browsers handle mixed content differently by resource type; never rely on assuming the browser "will always fix it for you."

Check all links/subresources as well as **`ws://` WebSockets**, analytics endpoints, file uploads, redirects, and deep links. Client code must not silently downgrade for compatibility.

### 9.3. Cookies and tokens

TLS protects cookies/tokens **in transit**, but it does not stop XSS, CSRF, token exposure in logs, or improper server-side access controls. For session cookies, protective attributes such as `Secure`, `HttpOnly`, and `SameSite` should be configured to match business flows:

- `Secure` restricts cookies to secure connections per browser rules.
- `HttpOnly` prevents cookies from being directly accessed via standard JavaScript APIs, reducing certain script-based session theft paths.
- `SameSite` helps reduce certain cross-site request risks, though it does not replace CSRF verification when needed.

Do not place access tokens in query strings unless necessary: queries can end up in history, referrers, proxy logs, and analytics. HTTPS **does not prevent legitimate endpoints from logging the very data they received**.

## 10. A completed TLS handshake is not sufficient for sensitive requests

Suppose an API receives a TLS connection from user A. TLS can authenticate the server to the client; the API can authenticate user A via a token. Yet `POST /tenants/B/exports` still requires:

```text
principal: user-A, authenticated from a valid source
action: tenant.export
resource: tenant-B and the specific report set
context: current permissions, state, data-restriction policies
decision: VALID_ALLOW matching scope and time
```

Conversely, an mTLS channel with certificate `invoice-worker` does not let the worker modify IAM on its own. **Channel-authenticated identity is only one input to AuthZ.**

### 10.1. Do not blindly trust claims passed via proxies/headers

A gateway may pass `X-User-Id` or `X-Authenticated-Principal` down to the backend. Those headers are only meaningful if:

- The gateway actually verified the identity rather than copying client-asserted values.
- The gateway strips/overwrites same-named headers from outside.
- The backend verifies the assertion channel/source or blocks unauthorized direct calls.
- The backend still enforces authorization by **action/resource/context**.

Encrypting the connection from gateway to backend **does not authenticate client-supplied user claims** if the gateway fails to handle data provenance properly.

### 10.2. Confused deputy over an encrypted channel

```text
low-privilege-service --mTLS--> high-privilege-service
request: {"action":"export_all", "tenant":"B", "asUser":"admin"}
```

The channel can be completely safe from eavesdropping, yet the high-privilege service becomes a *confused deputy* if it trusts caller-asserted `asUser` or `tenant`. Workload policies, scoped delegation, and DB/storage privilege limits on the high-privilege service are required.

## 11. Downgrades and fail-secure: never use plaintext as an unconditional fallback

Some code has logic like:

```text
try:
    connectTls("report-service")
catch certificate_error:
    connectHttp("report-service")  # anti-pattern
```

This turns a security error into a **bypass path**. If a client is configured to verify the peer over TLS, a certificate error does not prove "the server is trustworthy just expired," and plaintext fallback can open the path to an attacker.

### 11.1. Error and handling matrix

| Error | Insecure fallback | Proper handling |
|---|---|---|
| Expired certificate | `verify=false` or HTTP | Rotate/renew, reject/place task in pending state |
| Hostname mismatch | Disable hostname validation | Fix SAN, DNS, service discovery, or identity expectation |
| Untrusted CA | Accept any arbitrary trust store | Distribute the right CA via an authoritative control plane |
| TLS version cannot be negotiated | Enable deprecated protocol or plaintext | Upgrade compatibility/policy config; do not self-downgrade |
| mTLS client cert error | Skip client authentication internally | Fix identity/cert lifecycle, reject if requirements unmet |
| PDP/IdP unavailable | "TLS exists so allow it" | TLS does not replace authz decisions; `UNKNOWN/ERROR` is not `ALLOW` |
| TLS-terminating gateway fails | Let clients call backend HTTP directly | Backup channel designed with equivalent protection |
| Upstream proxy error | Switch to unverified IP URL | Use authorized backup target and verify peer properly |
| Suspected key compromise on cert | Keep using indefinitely | Rotate/revoke runbook, investigate, and limit scope |
| Queue broker TLS unavailable | Publish sensitive jobs to an unvetted plaintext broker | Bounded backpressure/retries, pending state, or reject |

**Fail secure** ensures incidents do not silently become weaker permissions or weaker channels. For business systems, jobs can be moved to `PENDING`, controlled errors returned, or verified backup endpoints with equivalent permissions used.

### 11.2. Why "already inside the VPC" is not a default TLS fallback

Network segmentation reduces exposure and is a valuable defense layer. However, if policy requires encryption in transit, **being on a private network does not void that requirement**. Segmentation and TLS address different threat types; do not trade them off with `if isInternal: skipTls`.

## 12. Certificate/key lifecycle: channel security also depends on operations

A system may have sound TLS settings today yet lose availability or open bypasses when certs expire, trust roots are misconfigured, or workloads share private keys.

The lifecycle must be designed from the start:

1. **Issuance:** Who can request a cert, which identity is proven, and for what purpose?
2. **Distribution:** Through what controlled path do certificates, CA bundles, and private keys reach the right service?
3. **Storage:** Do keys end up in source code, images, logs, or unnecessary backups?
4. **Activation:** Can reloading/updating certs cause a service to read half-old/half-new files; how are live connections handled?
5. **Rotation:** Frequency, overlap window, and zero-downtime capability; who owns it?
6. **Revocation/compromise:** When a key is suspected exposed or a workload is decommissioned, how are trust and related sessions/capabilities removed?
7. **Observability:** Expiry alerts, handshake errors, certificate mismatches, and version drift?
8. **Decommission:** Revoking roles/certs, deleting unneeded keys, retiring old trust anchors and legacy connection paths.

### 12.1. Public CAs and private CAs

| Certificate issuer choice | Benefits | Risks to manage |
|---|---|---|
| **Public CA trusted by clients** | Convenient for HTTPS to browsers/common clients | Domain control, issuance/renewal, private keys, and CA trust |
| **Organization private CA** | Can authenticate internal workloads and custom issuance policies | Trust root distribution, CA ops, scoping, revocation, and segmentation |
| **Service mesh identity CA** | Dynamic workload identity and automatic rotation depending on product | Control plane/identity mapping, sidecar bypass, CA permissions, mesh config |
| **Pinning a set of keys/certs** | Can mitigate certain CA trust risks in suitable threat models | Prone to outages/hard rotation without backup pins and update flows |

**Pinning is not universally mandatory.** For browsers and distributed systems, improper pinning can create hard-to-recover outages; evaluate purpose, rotation capability, client control, and trust store policies. Never "hard-pin" a single cert without a way to replace it upon expiry.

### 12.2. Certificate revocation is not always instantaneous

Certificates can be revoked, but enforcement depends on the client, protocol, status source, configuration, and live sessions/connections. Never promise "once revoked, every request on every client stops immediately" without verifying.

For systems needing rapid revocation, consider short-lived certs, rotation, workload policies at the PEP, session limits, and identity/credential blocking mechanisms at the target service; evaluate still-valid application tokens and permissions separately.

### 12.3. Do not mount a single cluster-wide private key

Sharing one private key across multiple workloads blurs identity boundaries and widens blast radius if the key leaks. Certificate and secret issuance permissions must be scoped per workload/task. A compromised service must not be able to fetch the CA key or issue certificates for another principal.

**Note:** Automating certs is beneficial when issuer privileges, identity sources, and deployment paths are controlled; misprivileged automation can itself become a concentrated risk.

## 13. Service mesh and Kubernetes: east–west encryption must be proven

In many microservice architectures, **north–south** traffic runs from clients to gateways, while **east–west** traffic covers service-to-service connections inside the cluster. A service mesh can support mTLS, workload identity, policies, and automatic rotation, yet **merely having a mesh does not guarantee every path uses mTLS**.

### 13.1. Paths that can be missed

- The application container talks to a local proxy over loopback or a Unix socket via a separate mechanism; if the app and proxy are not in the same trust boundary, that segment must be evaluated.
- A pod/service may have connection paths bypassing the sidecar, or a workload/job type not enrolled in the mesh.
- The mesh may have a permissive mode allowing plaintext for migration; this config easily lingers longer than intended.
- Ingress/egress gateways terminate TLS, then forward to infrastructure outside the mesh over a different channel.
- Services may connect directly to databases, caches, brokers, or cloud APIs not managed by the mesh.
- A certificate/workload identity may be valid, yet mesh policies are overly broad—for example, allowing every service to call admin endpoints.
- Mesh/control-plane/CA administrative privileges may be abused to issue certificates or alter routes.

### 13.2. Configuring around verifiable properties

```text
Required properties:
  M1. Sensitive service-to-service links require authenticated encryption.
  M2. Both endpoints verify expected workload identities.
  M3. Non-mesh and legacy clients cannot silently use plaintext.
  M4. mTLS identity does not bypass application authorization.
  M5. Workload credentials do not grant control-plane authority.
  M6. Telemetry detects handshake errors, plaintext bypass and policy drift.
```

Do not treat `meshEnabled=true` as a guarantee. Use **live connection tests** between authorized and unauthorized workloads, verifying origin, certificates, identities, encryption, and permissions.

### 13.3. Relationship to network policy

Networks can block unneeded paths. TLS/mTLS protects the channel and peers where paths are allowed. Application/DB PEPs check actions and resources. **The three layers complement each other**:

| Layer | Condition | Does not replace |
|---|---|---|
| Network segmentation | Which sources can connect to which destinations/ports? | Peer authentication or business decisions |
| TLS/mTLS | Is the channel encrypted and peer verified? | Resource authorization or message content validation |
| Application/DB authorization | Can the actor perform the action on the specific resource? | Packet encryption in transit or network path limits |

A service that only reads job status does not need credentials capable of modifying broker policies. An admin endpoint sitting inside a private subnet still needs dedicated authentication and authorization.

## 14. Case study: customer reporting in a multi-tenant SaaS

Consider a platform managing reports for tenants A, B, and C:

```text
Browser -> Edge -> Gateway -> Report API -> Report DB
                           |
                           +-> Job Broker -> Export Worker -> Private Result Storage
                           |
                           +-> Metadata/Policy Service

Support Tool -> Internal Report API
CI/CD + IAM -> Gateways, certificates, network policies, key stores
```

### 14.1. Initial deployment assumptions

1. Browsers use HTTPS to Edge, but Edge forwards HTTP to Gateway because "both are on a private network."
2. Gateway calls Report API over TLS but disables hostname verification because internal DNS uses an alias differing from the SAN.
3. Report API uses an encrypted DB connection but does not verify the DB's certificate.
4. Export Worker connects to a plaintext broker on an internal subnet.
5. Support Tool uses mTLS with Internal Report API; the API treats any certificate issued by the company CA as `export_all` permission.
6. Object storage is private, yet exported results are downloaded through an HTTP proxy with long-lived URLs.
7. All pods share one client certificate/key and DB credential.
8. When the CA bundle is not yet updated, deployments temporarily turn off certificate checks to avoid downtime.

**Architectural invariants:**

```text
S1. Private data and credentials crossing trust boundaries use protected channels.
S2. Each channel verifies the right peer, not just any endpoint with a certificate.
S3. TLS termination and plaintext locations are completely documented.
S4. Workloads and users have no permission to read/export out-of-scope tenants.
S5. No fallback from failed TLS to plaintext or verify=false.
S6. TLS/cert rotation opens no bypass paths during failover or deployment.
S7. Runtime cannot modify the CA/IAM/network policies governing itself.
```

### 14.2. Redesigning by boundaries

```mermaid
flowchart TD
    U["Browser/user"] -->|"HTTPS: validate edge cert"| EDGE["Edge TLS endpoint"]
    EDGE -->|"TLS: validate gateway identity"| GW["Gateway/PEP"]
    GW -->|"mTLS/TLS: verify report API"| API["Report API: AuthN/AuthZ"]
    API -->|"TLS: verify DB identity"| DB[("Tenant-scoped DB")]
    API -->|"TLS + producer auth/ACL"| Q["Broker"]
    Q -->|"TLS + consumer auth/ACL"| W["Export Worker + job PEP"]
    W -->|"TLS: verify object endpoint"| S["Private Result Storage"]
    U -->|"HTTPS + download AuthZ"| DL["Download PEP"]
    DL -->|"TLS"| S
    IAM["Identity / CA / Policy control plane"] --> GW
    IAM --> API
    IAM --> W
```

**On each edge, document a contract:**

| Edge | Sensitive data | Peer authentication | Business permissions to uphold |
|---|---|---|---|
| Browser → Edge | Session cookies, tokens, report data | Browser verifies Edge hostname/certificate | User reads only authorized reports |
| Edge → Gateway | User context, headers, request body | Edge verifies right gateway identity | Do not trust client-supplied user headers |
| Gateway → API | Principal assertion, report ID | Right workload/channel peer | API PEP by user/action/report/tenant |
| API → DB | Queries, data rows, DB credentials | DB certificate/endpoint verified | DB roles, tenant conditions/RLS if appropriate |
| API → Broker | Job ID, actor/scope, metadata | Broker certificate and client auth when appropriate | Producer ACL, unforgeable job scope |
| Broker → Worker | Job payload and result refs | Worker verifies broker | Job PEP at execution time, idempotency |
| Worker → Storage | Report output and object metadata | Right storage endpoint | Scoped object-write credentials |
| Download PEP → Storage | Scoped/TTL URL/token, output data | TLS at download point and backend | Only authorized user/capability may download |
| Support → Internal API | Support session and reports | Right client/service identity | Scope/ticket/tenant, auditing |

### 14.3. Fixes needed beyond TLS

- **Gateway:** Do not forward self-asserted principal headers; only assert verified attributes over a trusted channel.
- **Report API:** Do not treat mTLS identity `support-tool` as permission to export all data; enforce policies per staff member, session, and resource.
- **Broker:** A TLS channel does not replace producer/consumer ACLs and replay protection.
- **DB:** A TLS channel does not replace least privilege; workers do not need DB owner/superuser roles.
- **Storage:** Private objects, download links issued/scoped properly with short lifetimes.
- **CA/IAM:** Control plane has owners, reviews, rotation, and cannot be accessed by workloads that only generate reports.

**Lesson:** "Encrypting every hop" is part of secure design, yet a fully encrypted system can still suffer data breaches if **permissions and identities** at each hop are inferred incorrectly.

## 15. TLS resumption, early data, and replay

TLS provides **resumption** mechanisms to reduce some connection setup overhead. Some TLS 1.3 implementations support sending **early data (0-RTT)** under certain conditions; early data carries security limitations, notably **replay** risks in supporting models/implementations.

### 15.1. Do not treat 0-RTT as equivalent to normal requests

If a `POST /payments/refund` API has financial side effects, the design should not blindly accept 0-RTT data without proper replay defenses and business controls. Systems can choose **not to use early data for operations with side effects**, or use it only when the operation's idempotency properties are proven.

| Operation type | What to evaluate with early data |
|---|---|
| Non-sensitive reads, idempotent by contract | Can be evaluated for use if protocol, state, and permissions fit |
| Order creation, refunds, privilege grants | Must prevent replay/duplicate side effects; usually avoid early processing without mitigation |
| Accessing session-authorized data | Must check permissions and context at actual request processing time |
| Writing events or queued messages | Needs operation IDs, idempotency, state transitions, and provenance verification |

**An idempotency key is not access permission.** It can help avoid duplicate effects of a valid request, but it does not replace AuthZ or replay safety requirements across both network and application layers.

### 15.2. Session keys and forward secrecy

TLS 1.3 with suitable key-exchange mechanisms can provide forward secrecy under specific conditions. Certain PSK/resumption modes and key-exchange choices have differing characteristics. Do not write in an ADR that **all** data in **all** TLS sessions has absolute PFS without checking actual configuration, key state, and handshake/early-data modes.

What is useful architecturally is specifying **requirements around long-term key exposure risks**, key lifetime policies, trust models, and deployed modes.

## 16. Encryption in transit differs from encryption at rest and data minimization

Some organizations check "encrypted" with a single checkbox. Separate them:

| Stage | Examples | Primary controls |
|---|---|---|
| **In transit** | Browser → Gateway; API → DB; Worker → Broker | TLS or equivalent protected transport, peer verification |
| **In use** | API processing reports in memory | Access control, process isolation, secret handling, limiting plaintext |
| **At rest** | Database files, object storage, backups | Storage/key encryption, ACLs, backups, and retention |
| **In logs/observability** | Headers, traces, error dumps | Data minimization, redaction at source, access control, and retention |
| **When exporting to recipients** | Signed URLs, file exports, partners | Recipient AuthZ, download TLS, scope/TTL limits |

TLS protects data **in the channel**, not content sitting in logs, heap dumps, temporary files, backup copies, or admin consoles. If a reverse proxy logs `Authorization` headers or full request bodies, data can leak even if every hop uses TLS.

### 16.1. Excess data crossing an encrypted channel is still a risk

A service that only needs a total document count should not receive every user's personal records. **Data minimization** reduces impact if a legitimate endpoint is compromised and shrinks the amount of sensitive data in motion.

In design:

```text
Better:
  analytics-service <- {tenant, period, aggregate_count}

Avoid if unnecessary:
  analytics-service <- full_user_records + session_tokens + raw_documents
```

**Transport encryption is not a license to share data beyond purpose.**

## 17. Governing TLS configuration as part of the control plane

Changing certificates, CA trust, upstream routes, and TLS verification levels alters **who can see plaintext** and **which peers are trusted**. Hence these configurations are control-plane assets, not mere "network tuning."

| Configuration privilege | Consequence of misuse | Control direction |
|---|---|---|
| Modify trust store or private CA | Opens trust to certs issued by unauthorized parties | Task-scoped roles, approvals, audit/versioning |
| Disable certificate verification | Allows connections to spoofed peers | Policy-as-code blocking this in production |
| Change backend URL | Routes data to inappropriate endpoints | Destination allowlists, identity checks, change review |
| Modify TLS minimum version | Opens weak protocols or breaks clients | Compatibility matrix and pre-deploy testing |
| Replace gateway cert/key | Outage or key exposure risk | Secret store, automation/rotation, validation |
| Enable HTTP debug listener | Can create unintended plaintext paths | Disabled in production or strictly scoped per threat model |
| Change mesh policy from STRICT to permissive | Can open mTLS bypass paths | Change control, drift detection, and invariant tests |
| Allow workload to write IAM/CA config | Compromised process can grant itself trust | Separate runtime privileges from administration |

### 17.1. Configuration validation

A pipeline can check properties such as:

```text
assert every sensitive connection has approved transport policy
assert peer identity verification is enabled
assert allowed protocol versions satisfy configured baseline
assert no production insecureSkipVerify or insecureChannel
assert TLS termination points are documented
assert privileged workloads cannot edit trust roots at runtime
assert test evidence exists for plaintext downgrade rejection
```

This is **pseudo-policy**; it does not replace verifying real connections, and you should not rely solely on config string grepping: infrastructure may alter routes via ingress/proxies or handshake with unexpected client configs. Runtime testing and network observation complement static checks.

## 18. Operational observability without leaking data

When a secure channel fails, teams need to know why: version incompatibility, wrong cert name, wrong CA, expiration, trust drift, or DNS failure. Telemetry must supply **useful signals** without collecting plaintext or secrets.

### 18.1. Metrics and events to consider

- Handshake success/failure rates by service pair and route.
- Error categorization: expired, unknown CA, hostname mismatch, protocol mismatch, client certificate rejected.
- Certificate/CA expiration dates, rotation status, and instances still serving old certs.
- Ratio of mTLS/TLS connections vs. non-policy paths, and count of remaining plaintext hops detected.
- Mesh/gateway/service discovery policy versions; unexpected changes in CA trust stores.
- Handshake latency, CPU and connection reuse, timeouts/retries/circuit-breakers relative to service goals.
- Blocked fail-open events, downgraded TLS configs, and usage of legacy routes.

**Never log private keys, raw access tokens, session cookies, full payloads, or full certificate chains containing unnecessary private info** just to get operational metrics. For certificate logs, restrict identifying fields and retention per policy.

### 18.2. Alerts, SLOs, and rollbacks

Expired certificates can cause major outages; place expiry/rotation under operational ownership and test before rollout. However, a rollback restoring an old cert/key **must not** automatically restore a configuration revoked due to key compromise.

Availability goals must never be met by changing `TLS required` to `plaintext accepted`. Instead, prepare backup provisioning, controlled cert overlaps, rotation procedures, and valid receivers.

## 19. Trade-offs: where to place TLS, and how far to authenticate peers?

The best solution is not necessarily "add one more TLS proxy" or "put all TLS inside the application." Choose based on trust boundaries, endpoint roles, and where plaintext risks arise.

### 19.1. Template for evaluating a link

For each connection, document:

```text
Link:             report-api -> postgres
Data:             query + customer rows + DB credentials
Source identity:  report-api workload
Expected peer:    approved-db-service-name
Network boundary: app network -> data network
Transport:        TLS with server identity validation
Authorization:    DB role scoped to report operations
Termination:      DB endpoint or approved DB proxy
Key owner:        PKI/DB platform teams
Failure:          reject connection, no plaintext fallback
Rotation:         certificate schedule, tested failover
Evidence:         runtime handshake tests + DB access test
```

This is a guiding example, not a universal config for every driver. Its core value is **never omitting identity, plaintext endpoints, data permissions, or failure behavior**.

### 19.2. Comparing approaches

| Approach | Risk reduction | Cost and challenges | When to consider |
|---|---|---|---|
| TLS at gateway, HTTP across all backend | Protects public → gateway segment | Internal plaintext; must prove network/host boundary suffices | Only when specific trust model and security requirements permit |
| TLS at gateway + TLS to service | Protects multiple hops; gateway still handles L7 | Upstream certs, name checks, observability, and rotation | Web systems with gateways/proxies |
| TLS passthrough to app | Reduces middleboxes seeing plaintext | Some WAF/routing features limited; app operates certs | When application endpoints must verify peers directly |
| Mesh mTLS for east–west | Workload identity and automated internal channels | Mesh policy drift, sidecar bypasses, CA/control plane | Microservices with mesh operational capability |
| App-to-app mTLS | Explicit peer auth at service | Client cert lifecycle, per-service config, coupling | Sensitive channels or mesh-less systems |
| App encryption on top of hop TLS | Protects payloads from certain middleboxes | Key management, search/content inspection, recovery | When middleboxes must not read plaintext and app supports it |

Never score security solely by counting "TLS layers." A channel with three proxies that each accept any certificate can be worse than one explicitly authenticated channel. Nor should you optimize by removing mTLS, skipping hostname validation, or sharing keys across all services.

### 19.3. Watch performance without guessing fixed numbers

TLS handshakes, asymmetric cryptography, record protection, and certificates incur compute overhead. Resumption, connection pooling, HTTP/2, and library optimizations can lower overhead in many workloads; actual impact depends on hardware, ciphers, payload sizes, network latency, and connection establishment frequency.

Measure in a representative environment:

- Throughput, CPU, and memory with TLS/mTLS enabled.
- Fresh handshake vs. connection-reuse latency (p95/p99).
- Failures from connection spikes or simultaneous rotations.
- Impact during proxy/mesh sidecar restarts, certificate rollovers, or key store timeouts.
- Retry rates and preventing load amplification when an upstream TLS dependency fails.

If throughput drops, **optimize connection reuse, configurations, and infrastructure before removing authentication or channel protection requirements**.

## 20. Architecture review process for encryption in transit

A review should examine both the **data plane** and the **control plane**.

1. **Identify assets:** Tokens, personal data, passwords, payment data, reports, job metadata, secrets, policies.
2. **List principals and destinations:** Browsers, mobile clients, gateways, workloads, brokers, DBs, object storage, partners, admin tools.
3. **Map every hop:** HTTPS, HTTP/2, gRPC, TCP, queues, caches, proxies, meshes, load balancers, CDNs, failovers, backups.
4. **Mark plaintext:** Where TLS termination/decryption occurs, who can read memory/logs and temporary storage.
5. **Attach channel policies:** Versions, cert/identity requirements, CA sources, client auth, cipher/key-exchange policies.
6. **Check peer identity:** Do target names match SANs/identities? Are `verify=false`, overly broad wildcard trusts, or unmanaged CAs used?
7. **Check AuthZ:** Can an authenticated channel call unauthorized actions, bypass PEPs, or read cross-tenant?
8. **Evaluate bypass paths:** Direct backends, debug ports, legacy clients, sidecar bypasses, HTTP proxies, admin endpoints, storage URLs, and NAT/peering links.
9. **Design key lifecycle:** Issuance, distribution, rotation, expiry, revocation, rollback, secret handling, and owners.
10. **Simulate failures:** Bad cert, missing CA, DNS change, IdP/PDP timeout, broker TLS down, proxy failover, stale client.
11. **Measure evidence:** Runtime handshakes, TLS validation, actual configs, authorized traffic/flow logs, authorization, and side effects.
12. **Write an ADR:** Solution, justified plaintext exceptions, trade-offs, tests, owners, remediation timelines, and residual risks.

### 20.1. Connection-by-connection review matrix

| Channel | What must be encrypted/authenticated | Permission boundaries to preserve | Failures or bypasses to test |
|---|---|---|---|
| Browser → CDN | HTTPS, matching host cert | User/resource AuthZ in app | HTTP, mixed content, tokens in URLs |
| CDN → Gateway | Upstream TLS if policy requires, verify peer | Do not trust caller-supplied identity headers | Upstream HTTP / spoofed routes |
| Gateway → Service | TLS/mTLS + service identity per config | API PEP by action/resource | Direct backend, valid cert but wrong action |
| Service → DB | TLS and endpoint verification | Appropriate DB roles/RLS/tenant scoping | Client skipping hostname check, overly broad role |
| Service → Cache | TLS with cache identity and client privileges | Only required keys/commands | Cache poisoning, plaintext, and exposed credentials |
| API → Broker | TLS + producer identity | Topic ACLs, job scope | Publishing forged jobs or downgrading |
| Broker → Worker | TLS + consumer identity | Execution permission per job | Replay, tenant-tampered messages, missing context |
| Worker → Object Store | HTTPS/TLS + right endpoint | Object IAM, private buckets | HTTP proxy, unscoped download URLs |
| Service → KMS/Secret Store | TLS/appropriate peer identity | Key usage per workload | Runtime reading other keys/secrets |
| Support → Internal API | HTTPS/mTLS per model | Ticket/session/action/tenant | Unauthorized VPN user, forged headers |
| CI/CD → Control plane | Protected auth channel and admin identity | Least-privilege IAM, audit, approvals | Pipeline altering CAs/routes/TLS verification |
| Backup/Restore → Storage | TLS on segments needing protection | Backup data scope, retention, restore rights | Plaintext copy paths and links |

The matrix should be filled out for **actual deployed paths**, not just target diagrams. Each row needs an owner and test or runtime configuration evidence.

### 20.2. Testing a sample connection

In an authorized environment, standard TLS clients can inspect handshakes and certificates:

```bash
# Example HTTPS check: tools verify certificates by default
# against the client's trust configuration.
curl --verbose --fail https://api.example.test/health

# Example OpenSSL client with SNI, hostname check, and verification errors.
# Select the appropriate CA/trust config and inspect actual exit/result codes.
openssl s_client -connect api.example.test:443 \
  -servername api.example.test \
  -verify_hostname api.example.test \
  -verify_return_error
```

`api.example.test` is only an illustrative hostname. Flags may vary by tool version. **This is not proof that the entire path is protected:** a test to the gateway says nothing about gateway → backend or backend → database. Separate tests must be run on each hop, inspecting actual client configurations, certificate identities, and access permissions at the target service.

Never use `curl --insecure` or equivalent verification-disabling flags as proof that TLS is deployed properly.

## 21. Negative test suite: verifying no plaintext/bypasses

Tests should separate **channel security**, **peer authentication**, **authorization**, and **final side effects**. Use controlled environments, endpoints, and synthetic data; never disrupt production certificates or networks just to demonstrate a principle.

| # | Scenario | What must be proven to PASS |
|---|---|---|
| 1 | Client connects via HTTP to a TLS-required API | No sensitive content/tokens returned over HTTP; HTTPS policy enforced |
| 2 | Server certificate has wrong hostname | Client rejects, sends no sensitive payload to wrong peer |
| 3 | Untrusted certificate chain | Client rejects per trust policy |
| 4 | Expired or not-yet-valid server certificate | Does not switch to `verify=false` or HTTP |
| 5 | TLS version fails policy | Handshake blocked; no automatic downgrade to banned protocols |
| 6 | Gateway → API upstream misconfigured to HTTP | Detected and blocked if segment requires TLS; no policy-violating secret forwarding |
| 7 | Client uses service A's cert to call service B's private RPC | AuthZ at B denies if A lacks permission |
| 8 | mTLS succeeds but tenant/action is wrong | No cross-tenant data or side effects |
| 9 | Missing client certificate on mTLS-required channel | Endpoint does not accept caller as a valid workload |
| 10 | Client cert from right CA but wrong identity for RPC | Not permitted to execute action |
| 11 | Service mesh route enforced yet plaintext bypass path exists | Bypass path blocked or unused for protected data |
| 12 | DB TLS certificate has wrong name | DB client fails to connect, does not skip verification |
| 13 | Broker plaintext listener still open | Sensitive data producer cannot use out-of-policy listener |
| 14 | Worker forges `authorized:true` message over valid TLS | Not executed without valid permissions/job scope |
| 15 | Client sends forged `X-User-Id: admin` header | Does not alter authoritative principal |
| 16 | HSTS and HTTPS assets/mixed content | No active subresources loaded over HTTP outside policy |
| 17 | Certificate rotation under load | No `verify=false` window appears; valid endpoints keep operating as planned |
| 18 | CA removed from trust store | Peers from unauthorized trust anchor no longer accepted per revocation model |
| 19 | Upstream TLS error during failover | Does not silently switch to an out-of-policy plaintext backend |
| 20 | Request replay/early data on operation with side effects | No duplicate transactions outside idempotency contract |
| 21 | Leaked or expired signed URL | Cannot download outside granted object/scope/validity |
| 22 | Proxy and app logs/traces | No raw bearer tokens, private keys, or unneeded payloads recorded |
| 23 | Runtime identity alters trust store/IAM | Blocked by control-plane permissions or separate governance |
| 24 | Backups or exports using secondary copy paths | Those paths also enforce channel protection and appropriate permissions |
| 25 | End-to-end legitimate flow | Client accesses authorized data, no cert errors, no false rejections from config |

### 21.1. Testing beyond cipher suites

An endpoint can negotiate TLS 1.3 successfully while the server still lets **any logged-in user** download another tenant's report, or another proxy forwards HTTP. Thus a passing version/cipher test **cannot** prove data invariants.

Cross-check multiple sources:

- TLS client connects to the right host and verifies the peer.
- Actual upstream configs of LB/proxy/mesh.
- IAM/DB/storage permissions and workload identity used.
- API responses, audits, and DB/queue/object state after the test case.
- Error/rotation metrics and failover paths.

An API returning `403` after writing an object or enqueueing an unauthorized job also fails the enforcement goal, even when the connection is encrypted.

### 21.2. Sample test specification

```text
TEST: backend-tls-authentication-is-mandatory
Initial:
  - Gateway is configured to connect to report-api over TLS.
  - Expected service identity: report-api.<approved-domain>.
  - Test request uses synthetic data and no real tokens.
Fault:
  - Swap test backend for an endpoint with a wrong-name certificate
    or one issued by a CA outside the trust policy.
Expected:
  - Gateway does not forward protected request body to the wrong peer.
  - No fallback to HTTP or disabling hostname verification.
  - Client receives a controlled error; logs categorize certificate mismatch.
  - No unauthorized jobs, objects, or DB changes occur.
Evidence:
  - Handshake outcome, routes/configs, test endpoint observations,
    sanitized service request logs, queue/DB/storage state.
PASS:
  - Policy-violating channel blocked, no sensitive side effects.
```

**Limitation:** One wrong-name certificate test does not prove every connection and process uses the right trust config. Combine static policy, integration tests, runtime inventory, and post-deploy observability.

### 21.3. Failure-behavior test matrix

```text
TLS_VALID + CORRECT_PEER + AUTHZ_ALLOW       -> Perform authorized action
TLS_VALID + CORRECT_PEER + AUTHZ_DENY        -> No protected side effect
TLS_VALID + WRONG_PEER_IDENTITY             -> No protected payload
TLS_INVALID_CERT / EXPIRED / UNKNOWN_CA     -> No plaintext fallback
PEER_NOT_AUTHENTICATED_WHEN_REQUIRED        -> No protected action
POLICY_UNKNOWN / ERROR                      -> No new ALLOW
CONNECTION_INTERRUPTED_AFTER_REQUEST_SEND   -> Reconcile outcome before retry
```

These states are **an expected summary**. An operation sent to a target service that times out may **have already executed**; retry handling must rely on state/idempotency rather than assuming failure simply because the TLS connection dropped.

## 22. Illustrative ADR: encryption between gateway, services, and database

**Context:** A reporting SaaS uses HTTPS from browser to edge, but HTTP for edge → API and some internal paths. APIs have inconsistent certificate validation, workers share identities, and database drivers only require encryption without verifying hostnames. A new requirement mandates protecting customer data across all critical channels and reducing impact if a workload is compromised.

| ADR Item | Content |
|---|---|
| **Title** | Protect report data transport channels and verify peers at every hop |
| **Assets** | Access tokens, private report data, DB/worker credentials, result objects |
| **Trust boundaries** | Internet–edge, edge–gateway, app–DB/broker, worker–storage, support–internal API, runtime–control plane |
| **Threat model** | Observer/active attacker on a segment, compromised service, misrouted proxy, modified CA trust, leaked token/cert |
| **Invariant C1** | Sensitive data/credentials never travel plaintext across segments requiring encryption |
| **Invariant C2** | Clients verify the right peer identity; no `verify=false`/HTTP fallback |
| **Invariant C3** | mTLS identity does not replace application authorization |
| **Invariant C4** | Certs/CAs/routes modified only by authorized principals, with traceability and safe rollback |
| **Option A** | HTTPS at edge only, keep internal HTTP and IP allowlists |
| **Option B** | Per-hop TLS with peer validation, mTLS for services needing workload auth, DB/broker/storage TLS, and scoped IAM |
| **Option C** | Application E2EE for all payloads on top of per-hop TLS |
| **Illustrative decision** | Choose B; do not impose C when business logic requires plaintext processing in designated services without a corresponding E2EE requirement |
| **Rationale** | B protects critical transit paths and authenticates endpoints while allowing gateway/API to perform needed L7/business logic |
| **Trade-offs** | Cost of cert issuance, CA, rotation, latency, version skew, error monitoring, and recovery |
| **Enforcement** | Client trust policies, server/mesh mTLS, application PEP, DB/broker IAM/ACLs, and control-plane reviews |
| **Fail secure** | Wrong cert/CA/TLS failure → do not send protected payloads, never downgrade the channel |
| **Evidence** | Hop inventory, runtime handshakes and verification, plaintext bypass, wrong peer, cross-tenant, failover, cert rollover |
| **Residual risks** | Plaintext at terminators, key leaks at endpoints, policy/role bugs, traffic metadata, CA admin, logs/backups |
| **Owners** | API/edge/platform, PKI/IAM, data/storage, security, and operations |
| **Re-review triggers** | Changing CDN/mesh, adding partners, changing data sensitivity, endpoint risk, revocation policy, or tenant model |

**The ADR must document exceptions explicitly.** If a small segment uses plaintext strictly inside the same host between an application and a proxy, carefully document the host boundary, access privileges, threat model, owner, verification method, and review deadline. Do not call the system "every hop encrypted" if exceptions remain or lack evidence.

### 22.1. Rollout sequence to reduce disruption risk

1. Inventory connections, client/server owners, and current certificate configurations.
2. Define endpoint/SAN identities, CAs, driver TLS capabilities, and legacy paths.
3. Issue certificates via an authoritative system; ensure secrets/keys are not written to images/logs.
4. Enable protected channels on a chosen path; ensure clients **truly verify peers**, not just "TLS enabled."
5. Verify error handling, identity, AuthZ, availability, failover, and latency.
6. Gradually shift traffic under monitoring; ensure **new paths reject out-of-policy plaintext**.
7. Remove unneeded listeners/routes; update inventory and rotation alerts.
8. Run periodic tests with invalid certificates, wrong hosts, policy drift, and bypass paths.

Never run a parallel deployment that lets "any client choose plaintext indefinitely" if data must be encrypted; transitions need deadlines and approved safeguards.

## 23. Case exercise: evaluating encryption in transit for an ordering system

An e-commerce system has the architecture:

```text
Customer browser -> CDN -> Public Gateway -> Order API -> Orders DB
                                          |
                                          +-> Payment API -> External Provider
                                          |
                                          +-> Queue -> Refund Worker -> Payment Provider

Employee VPN -> Internal Admin API -> Order API
Telemetry -> Centralized Logs
CI/CD -> Service Mesh Config / CA / Deployment
Backup Job -> Object Storage
```

Current conditions:

1. Browsers use HTTPS, but CDN forwards HTTP to the gateway over a private network.
2. Order API calls Payment API over TLS without verifying hostname because the certificate holds an old DNS name.
3. Payment API uses an application token spanning multiple tenants; the receiver checks only the mTLS client certificate.
4. Connection to Orders DB is encrypted, yet the driver does not prove server identity by hostname.
5. Refund Worker sends messages to a plaintext broker because the broker is "in the same VPC."
6. Internal Admin API relies solely on a VPN IP allowlist, with no per-order permissions.
7. Workers include access tokens in job payloads and logs for easy debugging.
8. The service mesh allows both plaintext and mTLS in some namespaces for migration.
9. When a client certificate expires, a deployment branch automatically switches to `insecureSkipVerify`.
10. When a payment connection times out, the worker resends `refund` without reconciling idempotency keys/state.
11. CI/CD has a single account able to change CAs, routes, IAM, and enable debug endpoints on any service.
12. Signed URLs returning order reports have long lifetimes and can leak via logs and emails.

### Tasks

1. Draw a diagram of **TLS termination points** and label every path **TLS, plaintext, mTLS, or unknown**.
2. Classify data on each path: tokens, order data, payment instructions, metadata, and object exports.
3. Select at least **five trust boundaries** requiring encryption/peer verification; explain why IP/VPC/VPN cannot replace them.
4. Specify how clients must verify server identity; resolve hostname and certificate SAN mismatches without disabling verification.
5. Design service-to-service mTLS distinguishing `order-api` and `refund-worker`; explain why a client certificate does not authorize refunding another tenant's order.
6. Choose appropriate connection policies for DB, queue, storage, and KMS; evaluate IAM/ACL privileges independently of TLS.
7. Plan the removal of the broker plaintext listener and permissive mesh mode, including rollout, metrics, and failover testing.
8. Design mechanisms to keep long-lived tokens out of logs/messages, protect secrets, and manage rotation/revocation.
9. For payment timeouts, explain why one cannot infer the refund did not happen; choose reconciliation and business idempotency mechanisms.
10. Write at least **eight negative tests** covering wrong hostname, unknown CA, expired cert, plaintext fallback, unauthorized service identity, wrong tenant, replay, and gateway bypass.
11. Build a matrix: `link → data → expected peer → TLS policy → AuthZ → failure → owner → evidence`.
12. Write a short ADR comparing **edge-only TLS**, **per-hop TLS/mTLS**, and **application E2EE** across risk, operations, performance, and business needs.

### Solution hints

- **Accurate diagram:** `CDN → Gateway` is currently plaintext; do not label the entire flow "end-to-end HTTPS."
- **Fixing certificates:** Update SANs, DNS, trust bundles, and rotation; do not use `verify=false` or switch to HTTP.
- **Service authorization:** mTLS authenticates the workload, while refunds must be restricted by actor/action/order/tenant and approvals if needed.
- **Database/broker:** TLS with peer validation; DB role permissions, producer/consumer ACLs, and job scoping remain essential.
- **Data minimization:** Job payloads carry only necessary data and job references; tokens/cookies must not go into logs/queues without protected justification.
- **Fail secure:** TLS/cert/PDP failures must never generate new privileges or fall back to weaker channels. A request with an unknown provider outcome must be reconciled before retrying.
- **Control plane:** Pipelines must not lower trust policies without review; protect CA, IAM, routes, secrets, and audits.
- **Evidence:** Configuration analysis combined with handshake/identity checks, effective permissions, and DB/queue/storage/provider state in a test environment.

**Discussion:** If every link in the diagram uses TLS 1.3 encryption, yet Refund Worker holds a DB superuser role and Payment API accepts `tenant_id` from messages without authorization checks, has the system protected its data? **Not sufficiently.** TLS protects the channel; an authorized caller or compromised service can still use a valid encrypted channel to perform unauthorized actions. Security design requires **encryption, peer identity, authorization, isolation, and fail-secure error handling**.

## 24. Pre-deployment checklist for encryption in transit

- [ ] Have all client, proxy, API, gRPC, queue, DB, cache, storage, KMS, admin, backup, and third-party paths been inventoried?
- [ ] Have data/credentials needing protection on each segment been classified and trust boundaries documented?
- [ ] Does the diagram accurately mark every TLS termination/decryption point and where plaintext appears?
- [ ] Are claims of "end-to-end" avoided when TLS actually terminates at a CDN/gateway?
- [ ] Does every sensitive connection require approved TLS versions and algorithms per baseline, with no deprecated protocols?
- [ ] Do clients verify certificate chains, hostnames/peer identities, validity periods, and appropriate policies?
- [ ] Are `verify=false`, `insecureSkipVerify`, trust-all, or HTTP fallbacks absent from sensitive production flows?
- [ ] Is mTLS used appropriately where workload authentication is needed, without being treated as application authorization?
- [ ] Are user identity, workload identity, delegated subject, action, and resource clearly separated?
- [ ] Do gateways/meshes avoid forwarding self-asserted user headers as authoritative identities?
- [ ] Do network segmentation/egress policies still block unnecessary paths despite TLS?
- [ ] Have gRPC, WebSocket, database, broker, cache, and custom TCP paths been evaluated individually rather than HTTP alone?
- [ ] Do database drivers verify actual server identity, not just check an "encrypted connection" box?
- [ ] Do producers/consumers and workers have ACLs, job scopes, replay defenses, and least-privilege data roles?
- [ ] Are CDN/gateway/upstream/backend/failover paths free of policy-violating plaintext hops?
- [ ] Has the service mesh blocked bypasses or permissive plaintext for workloads requiring mTLS?
- [ ] Have HSTS/HTTPS, mixed content, cookies/sessions, and redirects been evaluated under the browser threat model?
- [ ] Are signed URLs/capabilities issued with exact object, action, expiry, scope, and revocation requirements?
- [ ] Are TLS resumption/early data and retries prevented from causing unauthorized business replay side effects?
- [ ] Do CAs, certificates, private keys, and trust stores have clear owners and issuance/rotation/expiry/revocation/decommission plans?
- [ ] Are private keys/secrets kept from overly broad mounts, images, logs, queues, or unnecessary snapshots?
- [ ] Is the runtime prevented from modifying IAM/CAs, disabling verification, or altering routes out of scope?
- [ ] When a cert has the wrong name, is expired, has an untrusted CA, or fails handshake, are connections rejected per policy?
- [ ] Do failover and emergency procedures preserve encryption and authentication rather than relying on "it's internal so let it through"?
- [ ] Do endpoints hold minimal DB/storage/KMS permissions without confusing channel authentication with resource privileges?
- [ ] Do logs/metrics capture handshake signals, certificates, and TLS config drift without unneeded tokens/raw payloads?
- [ ] Have wrong peer, unknown CA, expired cert, downgrade, plaintext bypass, and direct backend paths been tested?
- [ ] Do tests confirm **no unauthorized side effects** in DB/queue/storage/providers, not just HTTP/TLS codes?
- [ ] Are there end-to-end valid tests and rotation/failover tests in an authorized environment?
- [ ] Does the ADR record protection goals, exceptions, choices, costs, owners, residual risks, and re-review conditions?

## 25. Summary: placing the right trust in a secure channel

Encryption in transit is a cornerstone of *secure communication*, yet "having TLS" only has value when it covers **the right channel, the right peer, and the right policy**.

A sound architecture:

1. Knows **which hops** data traverses, where plaintext is decrypted, and who controls those endpoints.
2. Uses appropriate TLS, verifies certificates/hostnames/workload identities, and never silently downgrades.
3. Never infers that a private subnet, VPN, mTLS certificate, or verified token equals **permission on every resource**.
4. Protects CA/secret lifecycles, policies, and failovers so today's valid config does not become tomorrow's bypass.
5. Maintains data minimization, least privilege, network segmentation, and PEPs at execution points.
6. Tests both handshakes **and business outcomes**: a valid TLS connection must still reject cross-tenant or unauthorized actions.

**Key takeaway:** *Encryption in transit* protects data **in transit between verified endpoints**; it does not automatically protect data after TLS termination or replace access control. Apply **secure defaults, defense in depth, least privilege, complete mediation, and fail secure**: reject out-of-policy plaintext, never skip verification on certificate errors, and never confuse workload identity with data permissions. Only when every trust boundary has an explicit channel, identity, authorization, and test evidence does a system have grounds to call its communication secure.
