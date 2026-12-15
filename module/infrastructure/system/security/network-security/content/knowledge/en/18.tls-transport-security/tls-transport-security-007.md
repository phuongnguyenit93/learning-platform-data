# TLS Versions and Deprecating Weak Protocols

> **Module:** `SECURITY_NETWORK_SECURITY`  
> **Chapter:** TLS and Transport Security  
> **Topic:** Selecting secure TLS versions, eliminating obsolete SSL/TLS and weak algorithm suites; ensuring changes are verified end-to-end across clients, load balancers, WAFs, API gateways, applications, internal services, and remote access systems.

## Learning Objectives

After this lesson, learners can:

1. Explain **what TLS does and does not do** in a network security architecture; distinguish protocol version from cipher suite and configuration quality.
2. Recognize why **SSL 2.0, SSL 3.0, TLS 1.0, and TLS 1.1** are no longer suitable for systems requiring modern security.
3. Explain core differences between **TLS 1.2** and **TLS 1.3** regarding handshakes, algorithms, key exchange, forward secrecy, certificates, and removed features.
4. Design policies that **prefer TLS 1.3 and retain TLS 1.2 only where secure compatibility is required**, without downgrading to weak protocols just to “make connections work.”
5. Distinguish issues involving protocol version, cipher suite, certificates, hostname verification, SNI, ALPN, session resumption, TLS 1.3 0-RTT, and QUIC.
6. Build plans for inventory, monitoring, canary rollout, negative testing, rollback, and legacy device handling.
7. Connect TLS policy with WAFs, IDS/IPS, VPNs, DNS, firewalls, segmentation, cloud, service meshes, and connection authentication.

## 1. Which Boundary Does TLS Protect?

**Transport Layer Security (TLS)** protects a communication channel between two TLS endpoints. When deployed and verified properly, TLS provides:

- **Confidentiality:** intermediaries cannot read plaintext of encrypted application content.
- **Integrity:** unauthorized modification of protected records/packets is detected.
- **Authentication:** clients normally verify server identity via certificates; **mTLS** allows servers to verify client certificates too.
- **Key establishment:** both sides establish session keys and cryptographic state for the connection.

TLS **does not by itself** grant resource access rights. A client completing a valid HTTPS connection still must not read another user's data; that is the job of **authorization** in the application/IAM. TLS also does not stop DDoS, costly SQL queries, malicious inputs from authenticated users, or application bugs.

### Visualizing a Flow

```mermaid
flowchart LR
    B["Browser / API client"]
    E["CDN / WAF / TLS edge"]
    P["Ingress / API gateway"]
    A["Application"]
    DB["Database"]
    S["SOC / Telemetry"]

    B <-->|"TLS #1"| E
    E <-->|"TLS #2 if re-encrypted"| P
    P <-->|"TLS #3 or mTLS"| A
    A <-->|"DB TLS per policy"| DB
    E -. "TLS version/cipher/errors" .-> S
    P -. "Negotiation logs" .-> S
    A -. "Client/DB TLS metrics" .-> S
```

This diagram illustrates that **a single request may traverse multiple distinct TLS connections**. TLS 1.3 between browser and CDN **does not prove** CDN-to-origin or app-to-database also uses TLS 1.3. Each hop is a trust boundary requiring independent policy and telemetry.

## 2. Distinguishing SSL and TLS Versions

TLS evolved from SSL, yet versions do not deliver equal protection.

| Version | Security / Operational Status | Approach for Modern Systems |
|---|---|---|
| **SSL 2.0** | Very old protocol, unsuitable for modern security | **Disallowed** |
| **SSL 3.0** | Obsolete, contains significant design/implementation weaknesses | **Disallowed** |
| **TLS 1.0** | Legacy design, cryptographic mechanisms/ecosystem do not meet modern baselines | **Disallowed** |
| **TLS 1.1** | Likewise: no longer recommended for systems needing modern security | **Disallowed** |
| **TLS 1.2** | Can still be secure **if** algorithms, authentication, and implementation are properly configured | Permitted when compatibility requires, with **strong cipher suites** |
| **TLS 1.3** | Modern version, eliminates many weak options and streamlines the handshake | **Preferred** |

**RFC 8996** formally deprecated TLS 1.0 and TLS 1.1 from standardized modern TLS; **RFC 7568** deprecated SSL 3.0. SSL 2.0 was prohibited even earlier. That does not mean legacy devices stop running instantly: many can still send legacy handshakes and must be addressed in an upgrade program.

### TLS 1.2 Is Not Automatically Strong

TLS 1.2 allows many cryptographic combinations, including **unsuitable choices** (such as static RSA key exchange, RC4, 3DES, or legacy CBC configs in baselines requiring removal). Simply seeing the label “TLS 1.2” is insufficient to confirm compliance.

### TLS 1.3 Does Not Automatically Solve Everything

TLS 1.3 shrinks the weak-configuration surface, yet if the client **skips hostname/certificate verification**, the server is compromised, or the app lacks authorization, overall security still fails. TLS 1.3 also introduces policy choices for **resumption PSK** and **0-RTT** that depend on application type.

### Naming Distinctions

- **“SSL certificate”** is a commercial term commonly applied to certificates used on TLS systems; it does not mean old SSL protocols are enabled.
- **HTTPS** is usually HTTP over TLS, yet **HTTP/3 uses QUIC with integrated TLS 1.3** under its own architecture—not simply “TLS record layer over TCP.”
- **DTLS** is a separate protocol family for datagrams; never equate DTLS version numbers with TLS by simple arithmetic.

## 3. Why Must SSL and TLS 1.0/1.1 Be Eliminated?

Deprecation stems not from a single bug alone, but from **protocol design, algorithms, downgrade exposure, and maintainability** across the ecosystem.

### Frequently Cited Issues

| Name / Issue | Context | Lesson |
|---|---|---|
| **POODLE** | Risks tied to SSL 3.0 padding and certain implementation error paths | Never retain SSL 3.0 for compatibility |
| **BEAST** | Tied to CBC usage in TLS 1.0 under specific historical conditions | Do not keep TLS 1.0 in new baselines |
| **RC4 biases** | RC4 exhibits statistical biases unsuitable for modern TLS | Remove RC4 across all versions |
| **SWEET32** | Risks with 64-bit block ciphers like 3DES under high volume/certain conditions | Remove 3DES and 64-bit block ciphers from policy |
| **FREAK/LOGJAM** | Exposed consequences of export-grade/weak DH groups and parameter selection bugs | Disallow EXPORT and weak DH groups |
| **RSA key-exchange attacks** | Oracle/implementation variants exposed risks with static RSA key exchange | Use (EC)DHE and proper authentication |
| **CRIME** | Risks from TLS-level compression under specific conditions | Keep TLS-level compression disabled |
| **Downgrade/fallback** | Peers pushed down to a weaker version/algorithm than supported | Completely remove old protocols and check anti-downgrade controls |

**Do not interpret this table as “every legacy TLS session is always actively exploited.”** Many vulnerabilities depend on cipher mode, plaintext patterns, app behavior, attacker capabilities, and patches. Nevertheless, **retaining weak protocols just for compatibility** creates unnecessary attack surface, audit friction, and fallback risks.

### Operational Risks of Legacy Protocols

- Supporting libraries and hardware may be end-of-life without security patches.
- Hard to unify cipher, certificate, and signature algorithm policies.
- Fails partner requirements, organizational standards, or audits.
- Breeds unmanaged **“permanent exception” paths**.
- A forgotten listener may continue offering TLS 1.0/1.1 even after the primary endpoint upgrades.

## 4. TLS 1.2 and TLS 1.3 Handshakes: Key Differences

The TLS handshake lets peers agree on protocol/algorithms, establish keys, and authenticate the server (and client if required).

### TLS 1.2 — Conceptual Path with ECDHE

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant S as Server
    C->>S: ClientHello (version/ciphers/extensions)
    S-->>C: ServerHello + Certificate + ECDHE parameters (suite-dependent)
    S-->>C: ServerHelloDone
    C->>S: ClientKeyExchange + Finished flow
    S-->>C: Finished flow
    Note over C,S: Both sides hold keys protecting application data
    C->>S: Encrypted application data
```

**Simplified diagram**, not a full wire transcript. TLS 1.2 has many handshake variants depending on key exchange, client authentication, session resumption, and extensions; `ChangeCipherSpec` and `Finished` messages follow the standard flow.

### TLS 1.3 — Conceptual Path

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant S as Server
    C->>S: ClientHello + supported_versions + key_share
    S-->>C: ServerHello + selected key_share/version
    Note over C,S: Handshake keys established
    S-->>C: EncryptedExtensions + Certificate + CertificateVerify + Finished
    C->>S: Finished
    Note over C,S: Application data protected by traffic keys
    C->>S: Encrypted HTTPS / API data
```

If the server requests **HelloRetryRequest**, the client may need to send a fresh ClientHello; with PSK/resumption, Certificate may not appear in the same handshake form. **TLS 1.3 is not “always strictly one round-trip under every condition.”**

### Notable Changes

| Feature | TLS 1.2 | TLS 1.3 |
|---|---|---|
| Key exchange | May use ECDHE/DHE or static RSA in legacy configs | (EC)DHE or PSK modes per spec; static RSA key exchange removed |
| Encryption | Allows legacy modes, including CBC | AEAD only for record protection |
| Cipher suite | Bundles key exchange/auth/encryption/MAC in suite name | Primarily specifies AEAD and associated hash/HKDF |
| Renegotiation | TLS 1.2 mechanism exists, must be controlled | Legacy renegotiation removed |
| Record compression | Legacy mechanism requiring disabling | Record compression unsupported |
| Handshake latency | Often more steps on fresh setup | Designed for fewer round-trips typically |
| Early data | No TLS 1.3-style 0-RTT | Offers 0-RTT under PSK/resumption and right policy |
| Legacy cipher suites | Can appear unless restricted | Legacy TLS 1.2 cipher suites unsupported |

### What Should Be Verified in Logs?

A “TLS handshake success” entry should accompany **selected protocol**, **selected cipher**, **server identity**, **SNI**, **ALPN**, and **resumption/early data status** where applicable. Seeing only TCP 443 connect cleanly does not confirm TLS authenticated properly.

## 5. TLS 1.3: The Modern Baseline

TLS 1.3 (RFC 8446) dramatically cuts hard-to-secure options and cleanly separates each stage's **key schedule**.

### 5.1 AEAD

**Authenticated Encryption with Associated Data (AEAD)** delivers encryption and integrity/authentication verification in a single defined mechanism. Common choices include:

- AES-128-GCM;
- AES-256-GCM;
- ChaCha20-Poly1305.

Choosing among them depends on **client/server support, hardware acceleration, compliance mandates**, and risk assessment; “256” in a cipher name does not automatically prove it outperforms or out-secures AES-128-GCM in every scenario.

### 5.2 Forward Secrecy and PSK Exceptions

A **full handshake using ephemeral (EC)DHE** gives application keys forward secrecy under sound algorithm and implementation assumptions. However, TLS 1.3 also supports **PSK-only key establishment** when appropriate. Never state **every** TLS 1.3 connection has forward secrecy without knowing the key exchange mode.

For PSK-based session resumption, **PSK + DHE** behaves differently from PSK-only. TLS policies should explicitly state the desired protection level and actual library support.

### 5.3 Stage-Separated Key Schedule

TLS 1.3 derives keys via HKDF over the transcript and relevant secrets. Stages include early, handshake, and application traffic keys; key updates may occur per implementation.

**Never implement custom KDFs or select keys randomly outside a TLS library.** Using a maintained library, checking certificates, validating hostnames, and setting sound policy matter far more than manually “optimizing” a cryptographic step.

### 5.4 What TLS 1.3 Does Not Completely Conceal

Certain network metadata remains observable: destination IPs, ports, timing, traffic volumes, and portions of handshake data. **Standard SNI may still appear in ClientHello**; **Encrypted ClientHello (ECH)** protects portions of ClientHello when supported/deployed, yet does not erase all metadata.

Thus WAF/IDS/NDR designs must track whether sensors observe **before or after TLS termination**, rather than assuming HTTP paths are readable off an encrypted TLS 1.3 wire.

## 6. TLS 1.2: How to Keep It Secure When Compatibility Demands It

Some clients, middleware, management appliances, or partner systems still lack TLS 1.3 support. **TLS 1.2 can remain supported under policy** if limited strictly to strong algorithm suites and modern authentication requirements.

### Conceptual Baseline for TLS 1.2

- Permit only cipher suites with **sufficiently strong ECDHE/DHE** and authenticated encryption such as **AES-GCM** or **ChaCha20-Poly1305** where compatible.
- Disallow **RC4, 3DES, NULL, EXPORT, anonymous authentication**, and legacy cipher suites failing policy.
- Avoid **static RSA key exchange** when forward secrecy is required.
- Disallow TLS-level compression.
- Verify server certificates, hostnames, chains, and signature policies.
- Disallow DH groups/elliptic curves below baseline.
- Track the share of clients still relying on TLS 1.2 to drive upgrade plans.

### What Do Cipher Suite Names Say?

TLS 1.2 examples:

```text
TLS_ECDHE_RSA_WITH_AES_128_GCM_SHA256
    ├─ ECDHE: ephemeral key exchange
    ├─ RSA: server authentication per suite
    ├─ AES_128_GCM: AEAD encryption
    └─ SHA256: PRF/suite property component

TLS_RSA_WITH_AES_128_GCM_SHA256
    └─ static RSA key exchange; lacks ECDHE-equivalent PFS
```

The second line shows why **two suites using AES-GCM can differ in security properties**: key exchange/authentication matter, not just the bulk cipher.

### Conditions for Sunsetting TLS 1.2

Establish a **long-term goal** to reduce TLS 1.2 dependency as the ecosystem allows, without setting arbitrary deadlines lacking data. Base retirement decisions per endpoint on client counts, vendor support, SLAs, compliance, risk, and test outcomes.

## 7. Cipher Suite, Certificate, and Protocol Version Are Three Separate Decisions

Secure TLS negotiation requires **all three**:

1. **Protocol version** is acceptable.
2. **Algorithms/cipher suite/key share** are strong enough and intersect.
3. **Identity/certificate policy** matches the right peer and is valid.

| Outcome | Example | Why Insufficient or Worth Checking |
|---|---|---|
| TLS 1.3 + unverified server cert | Client skips hostname validation | Channel vulnerable to MITM despite strong cipher |
| TLS 1.2 + ECDHE/AES-GCM + valid cert | Partner system lacks TLS 1.3 | Can satisfy compatibility baseline |
| TLS 1.2 + static RSA/3DES | Legacy suites left enabled | Fails goal of eliminating weak algorithms |
| TLS 1.0 + strongest available cipher | Legacy protocol | Unacceptable for production |
| TLS 1.3 + 0-RTT on money-transfer API | Early data processed without anti-replay | Needs anti-replay policy / disable 0-RTT |
| TLS 1.3 at edge, plaintext HTTP edge→origin | TLS terminated then sent unprotected internally | Must assess boundary and re-encryption/mTLS |
| TLS 1.3 + valid cert yet broken authz | API returns another user's data | TLS does not replace authorization |

**Every layer requires verification.** A scanner checking only protocol versions will miss an application client that disabled certificate verification in code.

## 8. Choosing the Protocol: Supported Versions vs. Actually Negotiated Version

The **client** advertises capabilities it supports, and the **server** selects the version/cipher per protocol and policy. In TLS 1.3, the **`supported_versions`** extension negotiates version; never inspect only the `legacy_version` field in a handshake structure and conclude the connection actually ran TLS 1.2.

### Practical Questions

- Server supports TLS 1.3 yet a subset of clients connect over TLS 1.2? **Normal** if the server allows both and those clients cannot/do not pick TLS 1.3.
- Server has TLS 1.3 enabled yet a scanner still connects with TLS 1.0? **Weak protocols have not been disabled.**
- Client shows “TLS 1.3 capable” yet backend selects TLS 1.2? Inspect **middleboxes, libraries, policies, SNI, TLS termination, and ALPN**.
- CDN-to-origin connects via TLS 1.2? Evaluate **TLS 1.2 ciphers/hostname validation** on that hop independently, never relying on browser→CDN version.

### Preventing Uncontrolled “Protocol Fallback”

If a handshake fails, **do not automatically retry TLS 1.3 → TLS 1.2 → TLS 1.1 → TLS 1.0** to maximize connections, especially when the server should support strong versions. Clients need an explicit **minimum version** policy and compatibility error logging.

## 9. Downgrade Attacks and Defensive Signals

A **downgrade attack** attempts to force peers into accepting lower security than they are capable of, such as forcing fallback to weak protocols/ciphers via handshake tampering or application bugs.

### Relevant Mechanisms

- **Disallowing weak protocols** on both server and client is the strongest defense.
- **`TLS_FALLBACK_SCSV`** helps detect certain improper fallbacks in pre-TLS 1.3 versions when used per specification.
- TLS 1.3 builds downgrade protection signals into handshake/compatibility, including sentinel values inside ServerHello when a TLS 1.3-capable server negotiates a lower version per spec.
- Validation of the handshake transcript, Finished, and certificate verification binds negotiated parameters.

**Never cite `TLS_FALLBACK_SCSV` as an excuse to retain SSL 3.0/TLS 1.0.** It is a secondary safeguard for proper fallback flows, not a substitute for minimum version policies.

### Triage Scenario

An app normally running mostly TLS 1.3 sees a spike in TLS 1.2. That **does not prove** MITM: it could be a CDN policy change, new client cohort, new load balancer, or misconfigured TLS 1.3 toggle. Correlate software changes, destinations/hostnames, certificates, SNI, ALPN, and network paths before labeling it a downgrade attack.

## 10. Server Certificates and Identity Checking

A TLS channel achieves server authentication only when the client validates **the right identity**.

### Minimum Verification Chain

1. Server certificate belongs to a **trusted chain** reaching an allowed client CA/trust anchor.
2. Certificate is within validity and meets key usage, extended key usage, and signature algorithm constraints.
3. **Target hostname** matches the server identity advertised by the certificate, typically in **Subject Alternative Name (SAN)**.
4. Revocation/expiry policies and system compliance rules are handled per platform capabilities.
5. Client disallows users/code from **ignoring all certificate errors**.
6. SNI maps to the matching virtual host and certificate.

### Example

```text
Client actually intends to reach:
  https://api.partner.example.test

Server presents certificate:
  SAN: DNS:api.partner.example.test

Checks that must pass:
  - chain to permitted trust anchor
  - validity period, usages, compliant signing algorithm
  - hostname matches target identifier exactly
  - trust/revocation policies applied per deployment
```

A certificate “signed by a public CA” **is insufficient** if the domain name mismatches. Using `TrustAllCertificates`, an always-true `HostnameVerifier`, or skipping cert validation in production **nullifies server authentication**.

### Certificate Expiration Differs from Protocol Deprecation

A TLS 1.3-only server still fails if its certificate expires. A server with an unexpired certificate might still have TLS 1.0 enabled. Alert on **these two distinct failure modes** separately, and never treat certificate renewal as upgrading TLS versions.

## 11. mTLS: Authenticating Both Server and Client

**Mutual TLS (mTLS)** adds client certificate verification per deployment policy. It is valuable for:

- Service-to-service/workload links;
- Internal APIs or B2B partner integrations with machine identities;
- Control planes, service meshes, and sensitive management flows.

```mermaid
sequenceDiagram
    autonumber
    participant C as Service client
    participant S as Service server
    C->>S: TLS handshake + supported versions
    S-->>C: Server certificate and certificate request if mTLS required
    C->>C: Verify server chain + SAN identity
    C->>S: Client certificate + proof of private key possession
    S->>S: Verify client trust/identity + authorization policy
    S-->>C: Handshake complete
    C->>S: Encrypted application request
    S-->>C: Application response / deny per business permissions
```

Conceptual diagram; message details vary between TLS 1.2 and 1.3; **mTLS does not grant blanket permissions** to every service. Systems must map certificate identity to principal/roles, validate the target service, and enforce access controls.

### Commonly Overlooked Points

- Client certificate **expired or revoked** yet endpoint keeps reusing old connections/resumption;
- Multiple workloads sharing a single private key, erasing distinct identity;
- Proxy/service mesh terminates mTLS while the app trusts client-supplied identity headers;
- Sidecars claim “mTLS enabled” while external-mesh hops stay plaintext;
- Certificate rotation lacking overlap causes simultaneous application outages.

**mTLS servers must trust identity validated by a trusted component**, never a client-settable header. Separate **TLS peer identity, caller identity, and application authorization**.

## 12. Session Resumption, Tickets, and TLS 1.3 0-RTT

### 12.1 Resumption

TLS offers mechanisms to cut handshake cost when clients reconnect. In TLS 1.3, **PSK resumption** uses key material from a prior session/ticket depending on setup. Large server fleets must govern ticket keys and lifetime/rotation policies carefully.

**Operational risks:** sharing ticket keys too broadly, never rotating them, logging tickets/secrets, or honoring resumed sessions after credentials were revoked against policy.

### 12.2 0-RTT Early Data

TLS 1.3 optionally supports **0-RTT**, allowing clients to send application data early during eligible resumption. 0-RTT data carries **replay risks** and different security assurances than post-handshake data.

**Do not enable 0-RTT for sensitive or state-changing operations without vetted anti-replay controls and explicit business sign-off**, such as:

- Payments, fund transfers, placing orders;
- Password/MFA changes, API key creation;
- IAM role updates, data deletion;
- Expensive jobs or non-idempotent tasks.

Even HTTP GET requests **are not automatically safe** if the backend triggers side effects or heavy resource use. APIs must evaluate idempotency, replay windows, and server/CDN policies.

### 12.3 Policy Guidance

| Connection Path | Resumption | 0-RTT |
|---|---|---|
| Public informational website | Permitted per policy | Only when replay evaluated and supported |
| Transactional API | Permitted with key/session governance | Normally disabled on state-changing paths |
| Administrative API | Strictly controlled sessions and client auth | Avoid by default |
| mTLS microservice | Per identity, rotation, and stack support | Enable only after risk review |
| Connection to legacy service | Per library/version | Never assume 0-RTT exists |

## 13. SNI, ALPN, ECH, and HTTP Layers

TLS negotiates version and cipher, while extensions help pick service name or application protocol.

| Feature | Purpose | What Not to Infer |
|---|---|---|
| **SNI** | Client indicates target hostname so server selects virtual host/cert | Not server authentication; SNI name may be exposed in normal TLS |
| **ALPN** | Negotiates application protocol, e.g., `h2` or `http/1.1` | Not proof cipher is strong enough |
| **ECH** | Protects sensitive ClientHello portions in supported architectures | Does not hide all IP/traffic metadata; not supported everywhere |
| **HSTS** | Instructs browsers to enforce HTTPS for sites in scope | Does not replace backend TLS or protect every API client |
| **HTTPS redirect** | Steers HTTP clients to HTTPS | Initial HTTP request may still leak/be tampered; review HSTS and closing HTTP |
| **HTTP/2** | Application protocol with TLS profile constraints when over TLS | Never equate HTTP/2 with TLS 1.3 |
| **HTTP/3** | HTTP over QUIC using integrated TLS 1.3 | Not identical to HTTP/1.1 HTTPS over TCP+TLS records |

### SNI and Multiple Virtual Hosts

One load balancer IP can host many hostnames, each with its own policy and certificate. If testing TLS without **SNI**, scanners may hit the **default certificate/vhost** and report false findings. Conversely, the default vhost also needs a secure policy because clients may connect without SNI.

### HSTS and Rollout Sequencing

Enabling HSTS affects rollback agility: browsers cache policies for a defined duration, and `includeSubDomains`/preload have sweeping impact. Enable aggressive options only after confirming all in-scope hostnames/subdomains serve valid HTTPS with solid certificate renewal.

## 14. QUIC, HTTP/3, and DTLS Are Not “Low TLS Versions”

### QUIC / HTTP/3

QUIC integrates the **TLS 1.3 handshake** with dedicated protection for QUIC packets. It typically runs over UDP 443 rather than the TCP TLS record layer.

Auditing only TCP 443/TLS 1.2 or 1.3 while ignoring UDP 443 leaves HTTP/3 telemetry blind spots. Test **policies, WAF inspection, logging, and firewalls** across both supported paths.

### DTLS

**Datagram Transport Layer Security (DTLS)** is a protocol family protecting datagram traffic. DTLS 1.2 and DTLS 1.3 have their own standards/properties; never copy TCP web server `ssl_protocols TLSv1.2 TLSv1.3` directives verbatim onto DTLS appliances.

### Other Protocols to Inventory

- TLS for SMTP/IMAP/POP, LDAP, databases, and message brokers;
- `STARTTLS` on applicable protocols, **enforcing** TLS where security mandates rather than allowing silent opportunistic downgrade;
- Vendor SSL/TLS VPNs, service meshes, and secure proxies;
- 802.1X/EAP-TLS for wired/Wi-Fi networks;
- DNS over TLS/HTTPS on managed resolvers.

**Having “TLS” in a protocol name does not mean identical config or ports.** Always define **protocol semantics, peer identity, and boundaries** explicitly.

## 15. Inventorying Every TLS Termination and Origination Point

You cannot eradicate weak protocols by tweaking one load balancer if multiple listeners and bypass routes exist.

### Inventory Matrix

| Connection Point | Who Is TLS Server? | Who Is TLS Client? | What to Check |
|---|---|---|---|
| Browser → CDN/WAF | Edge/CDN | Browser | Min/max protocol, cert, WAF HTTPS policy |
| CDN/WAF → origin | Origin/LB | CDN | **Origin policy**, certificate validation, ciphers |
| API Gateway → app | Application or sidecar | Gateway | Re-encryption/mTLS, right SAN, routes |
| App → DB/cache | DB/cache service | Application | Driver/JVM, TLS version, trust/hostname |
| App → SaaS | Third-party API | Application | TLS client library, partner compatibility |
| VPN/web portal | VPN gateway/portal | Remote client | Version/cipher, auth method, appliance patches |
| IoT → broker | Broker | IoT firmware | TLS capability, certificate lifecycle, hardware |
| Kubernetes ingress → service | App/sidecar | Ingress | Mesh policy and plaintext fallbacks |
| Admin tools/monitoring | Management endpoint | Script/agent | Legacy Java/Python/OpenSSL dependencies |

### Data to Track per Path

- Domain/IP/port, service owner, and environment;
- Whether traffic traverses CDN/WAF/proxy/LB or hits origin directly;
- Permitted min/max TLS versions and actually observed **selected versions**;
- Ciphers/key exchange, certificates/CAs, hostname/SNI;
- List of clients/SDKs potentially impacted by disabling weak protocols;
- mTLS vs. server-only TLS, and identity mapping;
- Logging, owner, change window, and rollback plan.

A **TLS policy source of truth** must span both inbound and outbound flows. Egress is frequently forgotten: an old Java app might still initiate TLS 1.0 to a partner unless explicit client policies exist.

## 16. Prioritizing Remediation by Risk

Not every endpoint carries equal impact when legacy protocols remain active.

| Cohort | Examples | Typical Priority |
|---|---|---|
| **Internet-facing & sensitive data** | Login, payment, account APIs, admin portals | Very high |
| **Remote access & management** | VPN gateways, control planes, bastions | Very high |
| **Partner integrations** | B2B APIs, payment networks, interconnects | High; coordinate plans with partners |
| **Internal microservices** | Service mesh, app↔DB | High for sensitive data or lateral-movement risk |
| **Legacy IoT/OT** | Old sensor firmware, industrial gear | Dedicated risk handling; prioritize operational safety |
| **Isolated lab/test** | Algorithm testbeds | Strictly scoped; never expose production |

### Avoiding Two Extremes

**Extreme 1:** Leaving TLS 1.0 permanently on an Internet LB for one outdated client. That exposes weak protocols to every user.

**Extreme 2:** Killing old versions across live OT gear unaware of dependencies, severing safety telemetry.

**Better path:** Inventory, measure client shares, coordinate with owners, segment/isolate legacy paths, upgrade software or deploy **risk-assessed** translation gateways with exception expiry dates and dedicated telemetry.

## 17. Recommended Standard Policy for TLS Versions

A baseline can be expressed conceptually as:

```yaml
policyId: TLS-BASELINE-007
scope: "managed-HTTPS-and-service-TLS"
allowedProtocolVersions:
  preferred: "TLS1.3"
  minimum: "TLS1.2"
  disallowed:
    - "SSLv2"
    - "SSLv3"
    - "TLS1.0"
    - "TLS1.1"
tls12:
  requireEphemeralKeyExchange: true
  requireAuthenticatedEncryption: true
  reject:
    - "EXPORT"
    - "NULL"
    - "RC4"
    - "3DES"
    - "anonymous-authentication"
    - "static-RSA-key-exchange"
tls13:
  requireApprovedAEAD: true
  earlyData0RTT:
    default: "disabled"
identity:
  verifyTrustedChain: true
  verifyPeerHostname: true
  mutualTls: "required-where-service-policy-demands"
operations:
  logSelectedProtocolAndCipher: true
  monitorHandshakeFailures: true
  testEachTlsHop: true
  preserveChangeAndExceptionApproval: true
exceptionPolicy:
  mustSpecifyOwner: true
  mustSpecifyExpiry: true
  mustProvideIsolationAndUpgradePlan: true
```

This is a **vendor-neutral policy description**, not directly valid config for a specific gateway, JDK, or TLS library. Products vary in cipher precedence, TLS 1.3 suite toggles, resumption, and mTLS; always test actual implementations.

### Every Exception Needs an End Date

Each legacy TLS exception should specify:

- Exact client/device and accountable owner;
- Why upgrading isn't feasible yet, plus impacted data/assets;
- Narrow connection/zone/allowlist scope;
- Compensating controls (gateway, firewall, certificate, monitoring);
- Review date, upgrade plan, and retirement conditions.

**Never re-open TLS 1.0/1.1 on primary public endpoints** for one legacy client when an isolated, approved alternative path can be built.

## 18. NGINX Deployment Example: TLS 1.2/1.3 Only

**Illustrative** example assuming NGINX/OpenSSL supports both TLS 1.2 and 1.3:

```nginx
upstream app_internal {
    # Sample backend address on a private network only.
    server 10.20.10.10:8080;
}

server {
    listen 443 ssl;
    server_name app.example.test;

    ssl_certificate     /etc/tls/app.example.test/fullchain.pem;
    ssl_certificate_key /etc/tls/app.example.test/privkey.pem;

    # Disallow SSLv2/SSLv3/TLSv1.0/TLSv1.1.
    ssl_protocols TLSv1.2 TLSv1.3;

    # Restrict cipher suites for TLS 1.2.
    # TLS 1.3 suites are controlled differently depending on NGINX/OpenSSL version.
    ssl_ciphers 'ECDHE-ECDSA-AES128-GCM-SHA256:ECDHE-RSA-AES128-GCM-SHA256:ECDHE-ECDSA-AES256-GCM-SHA384:ECDHE-RSA-AES256-GCM-SHA384';

    # Enable HSTS only after checking hostname scope.
    add_header Strict-Transport-Security "max-age=31536000" always;

    location / {
        proxy_pass http://app_internal;
        proxy_set_header Host $host;
    }
}
```

### Meaning and Details Not to Overlook

- `ssl_protocols TLSv1.2 TLSv1.3` restricts protocols on the **matching listener**, yet you must check all server blocks/default servers. In NGINX, protocol choices may be influenced by the **default TLS virtual server** prior to SNI vhost selection; never inspect just one config file.
- `ssl_ciphers` normally governs TLS 1.2 and older; **do not assume** it controls TLS 1.3 cipher suites identically. Some versions configure those via OpenSSL directives or library defaults.
- `proxy_pass http://app_internal` makes the **NGINX→app hop plaintext HTTP** in this example; whether acceptable depends on trust boundaries. If internal encryption/mTLS is needed, configure upstream HTTPS and **verify upstream certificates** properly.
- HSTS affects only supporting clients/browsers that receive the policy; it does not replace certificate management. Never add `includeSubDomains`/preload mechanically.
- TLS 1.3 requires sufficiently modern NGINX/OpenSSL compiled with TLS 1.3 support.

**Pre-deploy checks:** validate syntax, check supported versions, run staging tests, and verify directly via live handshakes. A clean config file on paper does not prove every edge node applied the new policy.

## 19. Client Configuration and Java JSSE: Don't Fix Only the Server

Java apps often act as **TLS clients** calling APIs, databases, LDAP, or message brokers. Securing the server while clients still accept bogus certificates leaves high risk.

### Java: Restricting Protocols in a Test TLS Server Socket

```java
import javax.net.ssl.SSLContext;
import javax.net.ssl.SSLServerSocket;

public final class TlsServerExample {
    public static SSLServerSocket create(
            SSLContext tlsContext,
            int port) throws Exception {

        // tlsContext MUST be initialized with proper key/trust managers.
        SSLServerSocket socket =
            (SSLServerSocket) tlsContext.getServerSocketFactory()
                                       .createServerSocket(port);

        // Allow only TLS 1.3 and TLS 1.2 per policy.
        socket.setEnabledProtocols(
            new String[] {"TLSv1.3", "TLSv1.2"}
        );

        // Enable only when server mandates mTLS client authentication.
        // socket.setNeedClientAuth(true);

        return socket;
    }
}
```

**This is a localized snippet**, not a full HTTPS server. Allowed ciphers, key managers, trust managers, certificate hostname/identity mapping, client auth, socket lifecycle, and error handling must follow production design. On JDKs lacking TLS 1.3, upgrade the runtime rather than just adding the string.

### Java TLS Clients

- Prefer standard client APIs with **default hostname verification** and proper trust stores.
- Enforce minimum versions via JDK/library or connection properties per policy.
- Inspect `jdk.tls.disabledAlgorithms` and `jdk.certpath.disabledAlgorithms`; global JDK policy changes can affect multiple apps and require testing.
- Distinguish **TrustStore** from **KeyStore**: TrustStore holds trusted CAs/certs; KeyStore holds client/server private key/certificate credentials when used.
- Never build a custom trust manager skipping chain or hostname validation to reach legacy TLS systems.
- On `handshake_failure`, examine protocol/cipher/certificate/ALPN/SNI before re-enabling weak TLS.

### Dependency Compatibility

A Java app on a modern JDK might still bundle an outdated database driver lacking TLS 1.3 or carrying quirks. Likewise, upgrading a reverse proxy doesn't upgrade client SDKs. Check **actual TLS paths and actual libraries** rather than guessing from OS versions.

## 20. Scoped Connection Testing with OpenSSL and curl

Run tests **only against endpoints owned by your organization or authorized for assessment**, throttling rate and recording outputs. Sample commands use the documentation hostname `app.example.test`, not a live production target.

### OpenSSL `s_client`

```bash
# Test connection with TLS 1.3, SNI, and hostname verification.
openssl s_client \
  -connect app.example.test:443 \
  -servername app.example.test \
  -tls1_3 \
  -verify_return_error \
  -verify_hostname app.example.test \
  -brief

# Test connection with TLS 1.2.
openssl s_client \
  -connect app.example.test:443 \
  -servername app.example.test \
  -tls1_2 \
  -verify_return_error \
  -verify_hostname app.example.test \
  -brief

# Negative test: must fail to negotiate TLS 1.0/1.1.
# Run only if local OpenSSL client still supports the flag/protocol.
openssl s_client -connect app.example.test:443 \
  -servername app.example.test -tls1

openssl s_client -connect app.example.test:443 \
  -servername app.example.test -tls1_1
```

**Reading note:** a failing negative test might happen because **local OpenSSL disabled TLS 1.0/1.1**, not proving the server rejected it. To conclude properly, verify the test client can actually emit the legacy handshake and observe the server's response. Use authorized TLS test tools reporting both client capability and path clearly.

### curl — Pinning Exact Versions

```bash
# --tlsv1.2 may act as minimum only; add --tls-max to cap it.
curl --tlsv1.2 --tls-max 1.2 \
  --verbose https://app.example.test/health

curl --tlsv1.3 --tls-max 1.3 \
  --verbose https://app.example.test/health
```

Depending on `curl` version, TLS backend, and OS policy, syntax/behavior varies. **Never add `-k`/`--insecure` to “make it pass”**; doing so skips certificate verification and masks server identity bugs.

### Recording Accurate Results

A successful test record should capture:

- Endpoint/hostname and SNI;
- Client/tool version and TLS backend;
- **Selected** protocol;
- Actual negotiated cipher and key exchange;
- Certificate chain and hostname verification outcome;
- ALPN if applicable;
- Whether a business-valid HTTP response returned;
- Timestamp and tested edge/origin node.

**Never treat `openssl ciphers -v` as the list of ciphers a server supports.** It reflects **local OpenSSL** capability/policy, not server negotiation.

## 21. Testing from Real Clients, Through CDNs, to Origins

A system may pair CDN/WAF TLS termination with origin HTTPS. To validate properly:

1. **Client→edge:** test the public hostname via real DNS/routes clients use; verify certificate/SNI/selected version.
2. **Edge→origin:** inspect CDN/LB “origin pull” policies, certificate validation, minimum version, and telemetry/config. Never infer from Step 1.
3. **Direct origin (when authorized):** test from an approved admin network; never open origin to the Internet just to scan it.
4. **Gateway→app:** check upstream TLS/mTLS, hostname identity, and routing policies.
5. **App→dependencies:** check integration tests/driver logs for databases/SaaS, not just homepages.
6. **Private/public listeners:** check default virtual hosts, IPv4, IPv6, regions, and failover paths.

### Preventing Bypasses

If policy mandates all Internet traffic traverse the WAF, the origin needs source allowlists/auth/tunnels. A forgotten origin IP or IPv6 listener could still serve weak TLS while bypassing the WAF.

**Observe instead of guessing:** TLS results for one hostname can differ by geo, LB node, IPv4/IPv6, SNI, or ALPN. When certainty matters, test representative paths safely.

## 22. Monitoring Protocol Versions and Handshake Errors

For safe migration, know **which clients still use legacy versions** and **at which layer failures occur**.

| Source | Observable Data | Limitations |
|---|---|---|
| **TLS edge/CDN/WAF** | Negotiated TLS version, cipher, SNI, error codes, client hints | Sees client→edge only; doesn't automatically show origin |
| **Load balancer/API gateway** | TLS listener config, upstream handshakes, error rates | Some fields may not be logged |
| **Application/JDK** | TLS handshake outcome, exceptions, protocol, peer name | Depends on driver/library and logging config |
| **DB / message broker** | Client connection TLS settings, failures | May not log detailed ciphers |
| **Flow/IDS/NDR** | TCP/UDP metadata, unencrypted handshake fields | Cannot read app plaintext when TLS isn't terminated |
| **Endpoint/MDM** | Browser/SDK/JDK versions, client compatibility | Doesn't represent all external clients |
| **PKI/CA** | Expiring certs, issuance/rotation | Doesn't confirm listeners reject TLS 1.0 |
| **SIEM** | TLS version trends, correlation, alerts | Needs normalized sources; avoid double-counting proxy hops |

### Key Metrics to Track

- Total TLS handshakes by version: 1.3, 1.2, legacy, unknown;
- `legacy_version_attempts` rate, measuring **attempts** separately from **successful legacy connections**;
- Handshake success/failure by SNI, client class, network region, and application;
- `protocol_version`/`handshake_failure`/certificate validation errors per tool;
- Actual versions/ciphers on **upstream connections**;
- HSTS coverage, mTLS auth failures, and cert expiry;
- Resumption/0-RTT usage where present;
- Share of users/business transactions impacted post-change;
- WAF/IDS visibility before/after changing TLS termination or HTTP/3.

### Synthetic Log Sample

```json
{
  "time": "2026-11-28T12:00:00Z",
  "edge": "lb-demo-01",
  "hostname": "app.example.test",
  "connection": "client-to-edge",
  "tlsVersion": "TLSv1.3",
  "cipher": "TLS_AES_128_GCM_SHA256",
  "alpn": "h2",
  "sni": "app.example.test",
  "certificateValidation": "client-side-not-observed",
  "handshakeResult": "success",
  "requestId": "tls-demo-007"
}
```

**Never log `certificateValidation=passed` on the server if the server cannot know whether the client actually verified the certificate.** Server-side handshake success does not prove client hostname verification worked. Report only what the sensor genuinely observes.

### Privacy

SNI, client IPs, certificate identities, and session metadata can be sensitive. Retain only what security requires, enforce access controls and retention limits, and never log **private keys, session keys, bearer tokens, or private content**.

## 23. Phased Plan for Eliminating Weak TLS

### Phase 1 — Inventory and Baseline

- List all endpoints, listeners, proxies, WAFs, CDNs, API gateways, DBs, mail, IoT, VPN portals, and outbound clients.
- Measure **actually negotiated** versions, not merely advertised capability.
- Segment traffic by **client identity/class, environment, service owner, and business criticality**.
- Check client library/JDK, OS, firmware, and third-party dependency versions.

### Phase 2 — Policy and Exception Definition

- Define allowed protocols: normally TLS 1.3/TLS 1.2 with strong TLS 1.2 cipher baselines.
- Catalog every incompatible client and its upgrade plan.
- Review certificate, mTLS, and HSTS policies.
- Scope narrow exceptions with expiry, owners, telemetry, and compensating controls.

### Phase 3 — Pre-Change Testing

- Staging/integration tests with real clients, real SNI/ALPN.
- Negative tests confirming SSL/TLS 1.0/1.1 fail to negotiate.
- Test TLS 1.2 cipher suites and TLS 1.3 AEAD.
- Check certificate hostname, chain, trust store, mTLS, resumption, and 0-RTT.
- Test CDN→origin, gateway→app, app→DB, plus IPv6/HTTP3 if enabled.

### Phase 4 — Canary Rollout

- Apply changes to planned subset of nodes/regions/routes.
- Watch handshake errors, 4xx/5xx, latency, business success, and partners.
- Distinguish **legacy client errors** in protocol distributions from unrelated certificate/ALPN bugs.
- Ensure no weak config lurks on default listeners/backup routes.

### Phase 5 — Enforcement and Monitoring

- Disable SSLv2/SSLv3/TLS1.0/TLS1.1 across approved scope.
- Lock down cipher suites and client libraries.
- Update hardening checklists/IaC, compliance scanners, and alerts for accepted legacy protocols.
- Observe across at least one full operational cycle including retries/rotations.
- Retire exceptions once dependencies are fixed; never leave them open indefinitely.

### Phase 6 — Controlled Rollback

Rollback **does not mean blindly re-enabling TLS 1.0 on public ingress**. On critical failure, pick the smallest surface expansion—e.g., rolling back app code while keeping minimum TLS, routing legacy clients through an isolated controlled proxy, or activating a vetted backup path. Every rollback requires approval and expiry.

## 24. Legacy Devices: Handle Safely Instead of Keeping “Weak TLS Islands”

### Common Scenario

An old IoT/OT unit or reporting box supports only TLS 1.0, unpatchable due to firmware or manufacturing workflows. Or a partner payment SDK is ancient. Three options exist:

1. **Upgrade/replace client or server:** the sustainable fix.
2. **Wrap in an isolated zone with a translation gateway:** if risk-assessed, a gateway accepts legacy connections **inside a narrow trust zone** and initiates modern TLS onward; note the legacy hop **remains weak** and never becomes “end-to-end TLS 1.3.”
3. **Restrict capabilities and privileges:** lock down IP/port/identity, minimize data sensitivity, increase monitoring, and set a retirement schedule.

### Decision Matrix

| Option | Pros | Cons |
|---|---|---|
| Upgrade firmware/runtime | Removes legacy dependency at root | Needs testing/maintenance; hardware might lack vendor support |
| Replace device/SDK | Standardizes long-term policy | Cost and timeline |
| Isolated compatibility gateway | Maintains service during migration | Legacy hop stays weak; gateway adds complexity/trust boundary |
| Re-enable TLS 1.0 on public LB | Quick compatibility | Raises risk for all users; **never default choice** |
| Decommission non-compliant integration | Protects data and compliance | Business impact; requires owner alignment |

Never run **TLS protocol translation** for sensitive traffic without evaluating **plaintext on the gateway, per-hop certificates/identities, segmentation, and logging**. If risks cannot be mitigated adequately, evaluate shutting down the integration.

## 25. Interactions with WAFs, IDS/IPS, VPNs, and Egress Controls

### WAF and HTTPS Inspection

A WAF inspects HTTP paths, headers, and bodies only when placed where it can **read plaintext HTTP** post-termination or via authorized inspection. If TLS 1.3 runs end-to-end to the app and the WAF is merely an un-decrypting network sensor, it cannot apply HTTP-content rules.

**TLS inspection brings trade-offs:** decryption at a proxy creates a new trust boundary handling credentials/PII/certificates and demands strict access governance. Never assume decrypting all traffic is always necessary or lawful; balance privacy/compliance against alternative telemetry.

### IDS/NDR

- Observes IPs, ports, timing, volumes, and unencrypted handshake metadata.
- Cannot reliably inspect HTTP payloads inside TLS 1.3.
- Sensors behind TLS termination or endpoint telemetry can supplement visibility when authorized.
- Monitor HTTP/3/QUIC if active to avoid UDP 443 blind spots.

### Firewalls and Segmentation

TLS **never** replaces firewalls/ACLs/VRFs/IAM. Open only necessary source/destination/protocol paths and lock down internal segments. When CDN→origin uses HTTPS, verify origin certificates properly and block direct-origin bypass.

### VPNs

IKEv2/IPsec protects traffic differently from TLS; a vendor “SSL VPN” may use TLS in vendor-specific ways. Never apply “TLS 1.3” directly to IKEv2 `IKE_SA_INIT`/ESP; evaluate **both stacks** against their own standards.

### DNS

DoH/DoT use TLS/HTTPS in their respective transport contexts. DNSSEC serves a different DNS data authentication goal. Turning off TLS 1.0 on a DoT resolver can break legacy DNS clients; account for them in inventory and protect resolvers/fallback paths.

### Cloud / Service Mesh

Meshes automate mTLS and certificate rotation, yet protocol/cipher settings between sidecars and external endpoints still require verification. Never assume “mesh has mTLS” means database/SaaS traffic is end-to-end encrypted.

## 26. Diagnostic Scenarios and Compatibility Errors

| Symptom | Likely Cause | What to Check |
|---|---|---|
| Old client breaks immediately after disabling TLS 1.0 | Runtime only supports legacy protocol | Client library/firmware version, replacement plan |
| `protocol_version` alert | No version intersection | ClientHello capabilities, server min version, proxy hops |
| `handshake_failure` | Cipher, key share, cert, client auth, or other policy | Phased trace/error logs; don't blame version blindly |
| Client reports “certificate unknown” | CA/trust store, hostname, chain, mTLS requirement | SAN, trust anchor, server/client auth |
| TLS 1.3 fails to negotiate despite both “supporting” it | Library policy, load balancer, SNI, extensions/middleboxes | Live TLS path, selected version |
| HTTP/2 fails despite TLS succeeding | ALPN/HTTP2 policy incompatibility | Negotiated ALPN, app/LB support |
| HTTP/3 fails while HTTP/2 works | UDP 443/QUIC path, edge policy | UDP allowlist, QUIC logs |
| TLS 1.2 works yet TLS 1.3 fails | Cipher/group/extension/library bug or server config | Key share, `supported_versions`, security policy |
| API server returns 403 after TLS 1.3 success | Application authorization denied | Identity, token, API role |
| Only one region fails cert post-rollout | Edge node missing chain/cert or SNI route | Per-node cert deployment, routes |
| Java outbound TLS fails | JDK `disabledAlgorithms`, truststore, hostname | Redacted JSSE logs, driver/CA |
| mTLS client cannot connect | Missing/expired client cert, EKU, identity mapping | PKI, trust store, authorization |
| 0-RTT request rejected | Server/edge disables early data or replay policy | Retry post-full-handshake, idempotency |
| HSTS breaks a subdomain | Subdomain lacks proper HTTPS/cert | HSTS scope, readiness, and migration |

### Ordered Triage Workflow

```text
1. Confirm exact endpoint, DNS, IP, port, and SNI.
2. Confirm TCP/QUIC reachability through firewalls/proxies.
3. Check which versions client and server genuinely support.
4. Inspect negotiated version, cipher, key-share, and ALPN.
5. Check certificate chain, hostname, trust, and client certificate.
6. Cross-check edge->origin or service->dependency hops.
7. Check HTTP/application auth, routes, and business metrics.
8. Check certificate rotation, deployment, rollback, and telemetry.
```

Never reflexively re-enable TLS 1.0/1.1 or disable certificate verification on handshake failures: that **masks root cause** and destroys defenses.

## 27. Regression Testing and Gherkin

Tests should prove **allowed configurations succeed** and **weak protocols are rejected**. Avoid concluding solely from exit codes of a local tool lacking support for the tested protocol.

```gherkin
Feature: TLS minimum-version and strong-identity enforcement

  Scenario: Modern client connects using TLS 1.3
    Given the server offers TLS 1.3 with an approved AEAD cipher suite
    And the client validates the server certificate and expected hostname
    When the client connects over TLS
    Then the handshake negotiates TLS 1.3
    And the application request succeeds under its authorization policy

  Scenario: Approved TLS 1.2 client remains compatible
    Given a client supports TLS 1.2 with approved ECDHE and AEAD
    And the server explicitly permits TLS 1.2 under the compatibility policy
    When the client connects
    Then the handshake can negotiate an approved TLS 1.2 suite
    And the selected protocol and cipher are recorded

  Scenario: Obsolete protocol is rejected by the server
    Given a test client is independently confirmed to support TLS 1.0
    When the client attempts a TLS 1.0-only handshake with the protected server
    Then the server does not negotiate TLS 1.0
    And the rejection is available in appropriate telemetry

  Scenario: Weak TLS 1.2 cipher suites cannot be selected
    Given a test client offers only deprecated TLS 1.2 cipher suites
    When it attempts a handshake
    Then no weak cipher suite is negotiated
    And the server does not silently enable a deprecated fallback

  Scenario: Certificate identity verification cannot be bypassed
    Given the client expects hostname api.example.test
    And the test server presents a certificate for another hostname
    When the client connects
    Then certificate hostname validation rejects the connection
    And the client does not ignore this mismatch

  Scenario: TLS termination must not hide an insecure origin
    Given the browser-to-edge connection uses TLS 1.3
    And the edge connects to a separate origin
    When security controls inspect the edge-to-origin configuration
    Then the origin hop has an independently verified TLS policy
    And plaintext or weak TLS is not accepted where end-to-end protection is required

  Scenario: Sensitive state changes reject unreviewed zero RTT
    Given a payment endpoint is classified as state-changing and replay-sensitive
    When a resumed TLS 1.3 connection offers early data
    Then the endpoint does not process the payment from unapproved early data
    And the request follows the authorized post-handshake path

  Scenario: A legacy exception cannot become global
    Given one isolated legacy endpoint has a documented temporary exception
    When a client tests the primary public ingress
    Then the primary ingress still rejects SSL and TLS 1.0 or 1.1
    And the exception scope, owner and expiration remain auditable
```

### PASS Criteria

- All target public/service endpoints reject SSL 2.0/3.0/TLS 1.0/1.1 per policy.
- TLS 1.2 selects only sufficiently strong algorithms where permitted.
- TLS 1.3 negotiation and certificate validation succeed.
- Clients never bypass server identity on handshake errors.
- Origin/upstream and egress enforce their own policies rather than relying on the edge.
- mTLS/role policies and API authorization continue working.
- 0-RTT is not enabled on unsafe operations.
- Valid post-migration transaction rates are monitored and acceptable.
- All exceptions are isolated with owners and expirations.

## 28. Case Study: TLS 1.3 at the CDN While Origin Remains on TLS 1.0

**Simulated context:** a payment website sits behind a CDN/WAF. Security tests from a browser show `TLS 1.3`, leading the team to believe the upgrade is complete.

### Hop-by-Hop Inspection

| Connection | Finding | Assessment |
|---|---|---|
| Browser → CDN | TLS 1.3, valid certificate | Good on public hop |
| CDN → origin LB | Policy lacks minimum version limit; occasionally uses TLS 1.0 | **Fails** origin protection |
| Origin LB → app | Plaintext HTTP on VLAN shared with unrelated workloads | Needs boundary check and re-encryption review |
| App → payment API | TLS 1.2 with ECDHE/AES-GCM and hostname validation | Acceptable per policy |
| Legacy Admin UI | TLS 1.1 on an alternate port | Requires dedicated fix; don't leave uninventoried |

### Remediation Plan

1. Assign owners per hop; update diagrams and asset inventory.
2. Enforce minimum TLS 1.2 and strong cipher policy on **origin**; enable TLS 1.3 where supported.
3. Ensure CDN **validates the origin certificate**, rather than encrypting while accepting any cert.
4. Consider LB→app TLS/mTLS if trust boundaries require it.
5. Isolate the legacy Admin UI inside a management zone and upgrade it, avoiding broad exceptions.
6. Re-test every ingress path (IPv4/IPv6, DR regions, direct-origin).
7. Track handshake errors and successful payments, with a controlled rollback plan.

**Lesson:** “Browser HTTPS shows TLS 1.3” is **one finding for one single connection**, not a clean bill of health for the end-to-end architecture.

## 29. Case Study: Legacy Java Client and Partner Migration

**Simulated context:** an internal API migrated to TLS 1.3 + secure TLS 1.2. A scheduled reporting system on an old JDK/driver fails after TLS 1.0 is turned off.

### Analysis

- Server logs show the client negotiated TLS 1.0 pre-migration.
- The application owner confirms the reporter runs only nightly, so daytime baselines missed the dependency.
- The old driver/JDK may lack support for desired secure settings.
- No evidence of attack; this is a post-hardening **compatibility failure**.

### Handling Plan

1. Upgrade JDK/driver or replace the reporting job per approved change schedule.
2. Test in staging, verifying hostname/certificate and actual negotiated protocol.
3. During transition, if the legacy path must stay alive, deploy a **restricted compatibility gateway** allowing only that client, governing secrets/data and logs.
4. Never restore TLS 1.0 on the shared public LB serving all users.
5. Monitor the job across at least one scheduled run; retire the exception once the upgraded client works.
6. Update dependency inventories and CI tests to prevent regression.

**Trade-off:** a compatibility gateway reduces blast radius yet cannot remove the weakness of the **legacy hop**. The owner must accept time-boxed risk or shut down the service if risk cannot be mitigated adequately.

## 30. Threat Modeling TLS Downgrade and Weak Configs with STRIDE

| STRIDE Category | Scenario | Control |
|---|---|---|
| **Spoofing** | Client accepts rogue server certificate, or trusts forged mTLS headers | Chain/hostname/identity validation, mTLS PKI |
| **Tampering** | Authorized actor alters TLS/cipher config or DNS/proxy to force weak policy | RBAC, IaC review, change audit, integrity monitoring |
| **Repudiation** | Unknown who re-enabled TLS 1.0 or added an exception | Policy owner, tickets, config versioning, SIEM |
| **Information Disclosure** | Legacy SSL/TLS, weak ciphers, disabled cert validation, plaintext origin hop | TLS min version, AEAD, re-encryption, key management |
| **Denial of Service** | Handshake floods, crypto CPU exhaustion, cert/ALPN bugs causing outage | Edge DDoS controls, rate limits, caching, controlled load testing |
| **Elevation of Privilege** | TLS/mTLS connection assumed to permit any API/admin action | Application authorization, identity mapping, segmentation |

### Sample Threat Statement

> A public load balancer serving login still accepts TLS 1.0 to support an un-upgraded SDK. Due to weak protocol and inconsistent cipher settings, users may be placed onto less-protected connections under relevant conditions. Mitigate by disabling TLS 1.0/1.1 on primary ingress, enforcing TLS 1.3 or strong TLS 1.2, standardizing certificate checks, upgrading the SDK, and if strictly necessary, isolating any temporary exception onto a monitored, time-bound path.

Assess threats based on **actual endpoints, traffic types, attacker capability, and handshake outcomes**, not merely a CVE or scanner finding title.

## 31. Common Misconceptions

**“Having HTTPS means it's secure.”** Insufficient. Check protocols, ciphers, certificates/identity, TLS termination, and application authorization.

**“TLS 1.2 is always weak and must be turned off immediately.”** False in many environments. TLS 1.2 with ECDHE/AEAD and proper authentication still meets baselines; prefer TLS 1.3 where feasible.

**“TLS 1.3 always has PFS in every mode.”** Not unconditionally. PSK-only cases differ from (EC)DHE; verify key exchange and resumption modes.

**“AES-256 always makes a system safer than AES-128-GCM.”** Bumping key length alone does not fix broken hostname validation, key management, endpoint security, or cipher modes.

**“`ssl_protocols` alone makes every cipher secure.”** No. TLS 1.2 still permits diverse algorithm and certificate combinations requiring separate config.

**“TLS 1.3 cipher suites are completely governed by TLS 1.2 directives.”** Not always true; configuration varies across TLS libraries and server versions.

**“Seeing a certificate from a trusted CA means the right server.”** Wrong if SAN/hostname fails to match the client's intended target identity.

**“SNI is how a website is authenticated.”** No. SNI primarily selects virtual hosts/certificates; clients must still verify the certificate.

**“Enabling HSTS protects CDN→origin.”** No. HSTS is primarily a browser policy for in-scope websites; origin hops require their own TLS.

**“TLS 1.3 0-RTT is safe by default for money-transfer APIs.”** False. Early data carries replay risks requiring dedicated policies; usually disable on non-idempotent operations.

**“HTTP/3 is TLS running over TCP 443.”** False. HTTP/3 uses QUIC over UDP with integrated TLS 1.3.

**“TLS encryption lets WAF/NDR read plaintext automatically.”** No. TLS is built to block intermediaries from reading contents outside authorized termination/inspection points.

**“Handshake OK means the application granted access.”** No. Application authentication/authorization can still deny access.

**“Turning off TLS 1.0 on one load balancer finishes the job.”** No. Check origins, DR sites, default virtual hosts, IPv6, outbound SDKs, and service-to-service links.

**“Connection fails? Add `--insecure` to keep going.”** That disables certificate validation and hides real errors; never use as a security fix.

**“Client TLS 1.0 handshake failing proves the server blocked it.”** Not if the test library itself disabled TLS 1.0 before sending ClientHello. Use negative tests verified from both sides.

## 32. Checklist for Controlling TLS Versions and Weak Protocols

- [ ] Inventory **all** TLS listeners and client hops: public, internal, CDN→origin, ingress→app, app→DB, egress, DR, IPv4/IPv6.
- [ ] Policy **prefers TLS 1.3**, minimum TLS 1.2 where compatibility requires with strong settings.
- [ ] **SSL 2.0, SSL 3.0, TLS 1.0, and TLS 1.1** disabled across standardized endpoints.
- [ ] TLS 1.2 disallows RC4, 3DES, EXPORT, NULL, anonymous, static RSA key exchange, and baseline-banned algorithms.
- [ ] TLS 1.3 uses approved AEAD; limits of PSK-only, resumption, and early data understood.
- [ ] Certificate chains, SAN/hostnames, expiry, key usage/signature policies, and revocation verified per implementation.
- [ ] Clients never bypass `HostnameVerifier`, `TrustManager`, certificate warnings, or pass `--insecure` in production.
- [ ] mTLS enforces identity-to-role mapping, trust store/key rotation, and rejects unverified identity headers.
- [ ] SNI/ALPN/default virtual hosts and HTTP/2/HTTP/3/QUIC tested along real paths.
- [ ] HSTS enabled only within HTTPS-ready scope; `includeSubDomains`/preload reviewed carefully.
- [ ] TLS 1.3 0-RTT disabled on sensitive APIs without vetted anti-replay policies.
- [ ] TLS termination at WAF/CDN/LB modeled; upstream/origin enforce TLS/mTLS and proper hostname validation.
- [ ] Firewalls, segmentation, IDS/IPS/NDR observe properly pre/post-decryption per authority and privacy rules.
- [ ] DNS/DoH/DoT, VPN, and service mesh protections evaluated at their specific protocols/hops.
- [ ] Telemetry tracks selected TLS protocol/ciphers and handshake errors by client, hostname, region, and owner.
- [ ] Legacy-version negative tests use tools verified capable of sending the tested protocol and confirm server rejection.
- [ ] Integration tests cover JDKs/drivers/SDKs, legacy gear, and batch jobs during actual execution windows.
- [ ] Every exception has an owner, scope, expiry, compensating controls, and retirement plan.
- [ ] IaC/TLS config changes undergo review, canary, business metrics checks, rollback testing, and auditing.
- [ ] Never globally re-open weak protocols just to fix one incompatible client.
- [ ] Triage runbook follows `network → TLS handshake → certificate → HTTP/application → downstream`.
- [ ] Monitor certificate expiry, key rotation, trust changes, resumption, and anomalous downgrade events.
- [ ] Security scans, compliance reports, and test outcomes retained per policy without logging private/session keys.
- [ ] Periodically review supported versions when upgrading TLS libraries, reverse proxies, cloud providers, and firmware.

## Conclusion

**TLS versioning and removing weak protocols** is an **end-to-end path** governance effort, not ticking one “TLS 1.3” checkbox on a website. SSL 2.0/3.0 and TLS 1.0/1.1 are unfit as modern protective protocols; **TLS 1.3 should be preferred**, while **TLS 1.2 may remain** when configured with strong key exchange, authenticated encryption, and rigorous identity validation.

An effective policy verifies **selected versions, cipher suites, certificate/hostname verification, mTLS identity, resumption/0-RTT, per-hop TLS termination, applications, and legacy systems**. Alongside firewalls, WAFs, IDS/IPS, VPNs, DNS, segmentation, cloud IAM, and telemetry, eradicating weak TLS lowers downgrade risk and underpins trustworthy, operable, and verifiable network connectivity.

**Further reading:** RFC 8446 (*TLS 1.3*); RFC 5246 (*TLS 1.2*); RFC 8996 (*Deprecating TLS 1.0 and TLS 1.1*); RFC 7568 (*Deprecating SSL 3.0*); RFC 6176 (*Prohibiting SSL 2.0*); RFC 9325 (*Recommendations for Secure Use of TLS and DTLS*); RFC 9001 (*Using TLS to Secure QUIC*); RFC 9147 (*DTLS 1.3*); RFC 6066 (TLS extensions, including `server_name`); RFC 7301 (*ALPN*); RFC 7905 (*ChaCha20-Poly1305 Cipher Suites for TLS*); OWASP *Transport Layer Security Cheat Sheet*; NIST SP 800-52 Rev. 2 (*Guidelines for the Selection, Configuration, and Use of TLS Implementations*). When deploying, verify configurations, APIs, cipher suites, and actual support of your specific running TLS libraries, clients, reverse proxies, CDNs, and cloud providers.
