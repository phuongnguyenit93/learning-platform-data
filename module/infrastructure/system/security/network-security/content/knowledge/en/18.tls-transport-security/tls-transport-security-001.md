# Objectives of TLS in Transport Security

## 1. What does TLS protect?

**Transport Layer Security (TLS)** is a family of cryptographic protocols used to establish a protected communication channel between two communicating endpoints. On the Internet, the most familiar example is **HTTPS**: HTTP application traffic is transmitted over a connection with TLS to prevent outsiders from reading or modifying data while it is in transit between a browser and an authenticated server.

The three **core security objectives** of TLS are:

1. **Confidentiality:** protecting exchanged content from being read by a wire observer who does not possess the appropriate session keys.
2. **Integrity:** detecting unauthorized modifications to protected data during transmission.
3. **Peer authentication:** enabling one or both parties to verify the cryptographic identity of the other party according to the selected authentication mechanism, such as verifying the server certificate and domain name in PKI-based TLS.

These three objectives form the foundation for **protection against eavesdropping and man-in-the-middle (MITM) attacks** under proper deployment conditions. TLS **does not by itself guarantee availability** during a DDoS attack, does not guarantee that an endpoint has not been compromised, does not handle user authorization for an application, and does not encrypt all network information at every layer.

In the **SECURITY_NETWORK_SECURITY** module, understanding TLS helps connect defensive layers: firewalls and segmentation determine permitted paths; DNS locates service addresses; VPNs protect a scope of connections; IDS/IPS monitor traffic within visibility limits; Wi-Fi protects the wireless hop; and TLS helps protect **the content and the identities at both ends of the transmission channel** between designed application components.

### Learning Objectives

After this lesson, learners can:

- Interpret confidentiality, integrity, and authentication using network scenarios and distinguish them from authorization and availability.
- Describe **TLS endpoint** boundaries, handshakes, X.509 certificates, trust chains, and session keys.
- Understand the role of TLS 1.3, AEAD, ephemeral key exchange, and forward secrecy; distinguish key differences from TLS 1.2.
- Explain the difference between **one-way TLS (server-authenticated)** and **mutual TLS (mTLS)**.
- Analyze risks of spoofed DNS, MITM, wrong certificates, downgrade, TLS termination, and encrypted traffic with respect to IDS/IPS.
- Produce a configuration checklist, observe connections with read-only commands, and build a safe test suite.

> **Lab scope limitation:** examples use lab/documentation domain names and IP addresses such as `api.lab.example.test` and `192.0.2.20`. Do not access, scan, or test TLS on assets outside your administrative authority. Command examples are only for **observing or making an authorized test connection**, without disabling certificate verification.

## 2. The Problem: What Happens If the Transmission Channel Is Unprotected?

Suppose an employee logs into an internal application over a path consisting of Wi-Fi, a gateway, a corporate network, an ISP, and a server. If content is **unencrypted**, a device capable of observing packets on a relevant hop can read application fields and data sent in cleartext. Without an integrity verification mechanism, an adversary controlling a forwarding point can also **modify messages**. If the application does not verify server identity, the client may be directed to a fake server.

~~~mermaid
flowchart LR
    C["Client"] --> W["Wi-Fi / Switch"]
    W --> R["Router / ISP"]
    R --> S["Application server"]
    X["Party observing or controlling a hop"] -. "Can read/modify unprotected traffic" .-> R
~~~

TLS is designed to make **reading/modifying channel content or impersonating the destination party** difficult when an attacker only controls the transmission path, lacks the required cryptographic secrets, and cannot bypass the endpoint authentication policy.

### 2.1. Three Scenarios Corresponding to the Three Objectives

| Risk | Example | TLS Mechanism Addressed |
|---|---|---|
| **Eavesdropping** | Observing API request and response content at an intermediate router | Encrypting data with session keys |
| **Tampering** | Modifying the transfer amount in a response or body content in transit | Authentication/integrity tag bound to encrypted records |
| **Endpoint impersonation** | Directing users to a fake server bearing the application's name | Authenticating server identity, certificate, and service name |

**Distinction required:** TLS verifying a certificate and key bound to an intended identity **does not mean** that content returned by the server is always business-valid, or that JavaScript code from the server is free of security bugs.

## 3. Where Does TLS Sit Compared to TCP, HTTP, Wi-Fi, and VPN?

A common model for HTTPS over TCP is:

~~~text
Application           HTTP request / response
TLS                   Handshake + protected application records
Transport             TCP
Network               IP (IPv4 / IPv6)
Link                  Ethernet / Wi-Fi / other networks
~~~

This model is useful for learning but does not describe every product:

- **HTTPS over HTTP/1.1 or HTTP/2** typically uses TLS over TCP.
- **HTTP/3** uses **QUIC over UDP**; QUIC integrates TLS 1.3 for handshaking and key establishment, but **does not transmit QUIC data through the conventional TLS record layer**.
- **DTLS** is a related protocol family for datagram contexts like UDP, handled differently from TLS over a TCP stream.
- **Wi-Fi WPA2/WPA3** encrypts the client–AP radio hop; beyond the AP, data may traverse other networks.
- **IPsec VPN** protects one or more IP traffic segments per tunnel policy, and is not identical to TLS for an application.

~~~mermaid
flowchart LR
    C["Browser"] <-->|"WPA2/WPA3: Wi-Fi hop"| AP["Access Point"]
    AP --> FW["Firewall / Router"]
    FW --> LB["Load Balancer / TLS endpoint"]
    LB --> APP["Application"]
    C -. "TLS/HTTPS: to authenticated TLS endpoint" .-> LB
    LB -. "May need another TLS to APP" .-> APP
~~~

**Protection boundary:** if a load balancer terminates TLS, data **is decrypted at the load balancer**. The subsequent segment from the LB to the application **is only protected by TLS if there is another TLS connection**, or another security mechanism specifically designed for that segment. Never infer that the entire client → database path is encrypted simply because the browser displays an HTTPS padlock icon.

## 4. First Objective: Confidentiality — Keeping Content Secret

### 4.1. Symmetric Encryption After Key Establishment

TLS typically uses **symmetric** cryptography to protect application data after the handshake. Both sides establish/derive session keys and use them to transform plaintext into ciphertext according to the appropriate cryptographic mode. Anyone merely observing packets on the wire sees **ciphertext**, and cannot recover the plaintext without the keys and the ability to break the cryptographic assumptions.

Modern cipher suites use **AEAD (Authenticated Encryption with Associated Data)**, such as AES-GCM or ChaCha20-Poly1305 in supported cipher suites. AEAD combines encryption with integrity authentication and helps detect tampering with protected content.

~~~text
Client TLS endpoint                       Server TLS endpoint
-------------------                       -------------------
Plaintext: "GET /account"                  (not yet received)
      |                                      ^
      v                                      |
AEAD encrypt (key, nonce, data)         AEAD decrypt / verify
      |                                      ^
      +---- ciphertext + authentication tag -+
                  over TCP/IP / network
~~~

This is a conceptual model. Fragmentation, record metadata, nonces, and the key schedule must follow the TLS specification exactly; **do not invent a custom encryption protocol** based on the diagram.

### 4.2. How Far Does Confidentiality Apply?

When TLS terminates at a reverse proxy, that system is **a party that sees plaintext**. In architectures with authorized TLS inspection, an intermediary device intentionally acts as an endpoint of one or more TLS connections and can observe decrypted content; this is not something an arbitrary passive router can do.

Those with access on **the client, server, reverse proxy, logging system, or application memory** can still see plaintext at the corresponding processing points. TLS does not prevent an application from writing tokens to logs itself or sending secret data to a malicious endpoint **mistakenly trusted by the user**.

### 4.3. What Data May Still Be Exposed?

| Component | Observable from the network? | Notes |
|---|---|---|
| Source/destination IP, routing info | Usually yes | TLS does not encrypt packet IP headers |
| TCP/UDP ports, sizes, timing | Usually yes | Can be used for traffic pattern analysis |
| SNI in a typical ClientHello | Usually visible if ECH is not used | **Encrypted ClientHello (ECH)** can protect part of ClientHello info when supported |
| DNS query | Depends on plaintext DNS vs. DoT/DoH/DoQ | HTTPS TLS **does not automatically encrypt separate DNS** |
| HTTP path, cookie, Authorization, and body | Protected in a proper HTTPS connection | Must not be logged in cleartext without controls |
| Application/user identity | Inferable via metadata or non-TLS services | Payload encryption does not guarantee anonymity |
| Content after the TLS termination point | Depends on the next hop | Must check whether TLS is re-established |

TLS protects **the content of the established channel**, not as a complete anonymity protocol, and does not eliminate inference from packet lengths/frequencies.

## 5. Second Objective: Integrity — Preventing Unauthorized Modification

### 5.1. Why Encryption Alone Is Not Enough

If content is merely hidden without verifying integrity, an intermediary can still alter ciphertext in a way that causes errors or, in weak systems, influences the plaintext after decryption. Modern TLS uses **authenticated encryption** and handshake message authentication mechanisms to verify validity.

When a protected data record fails authentication verification, the TLS endpoint must handle the error per the protocol; it **must not treat modified data as a valid response from the peer**.

### 5.2. Record and Handshake Integrity

TLS protects two aspects:

1. **Application data:** TLS records with AEAD bind content to the key, record state, and associated data.
2. **Negotiation process:** verification messages (such as **Finished**) bind the handshake state and help detect modification of parameters agreed upon by both parties.

This matters because a MITM may not only want to alter application content, but may also want to **downgrade the session to a weak protocol/cipher**. The client/server must verify version, cipher suite, certificate validation, and negotiation conditions.

### 5.3. Integrity Does Not Replace Authentication and Business Checks

A cryptographically intact message means it was received intact within the TLS session context, **not that the transaction is authorized**. For example, TLS protects a money transfer request from being altered in transit; **authorization, CSRF protection, user authentication, and business limits** must still be enforced by the application.

Furthermore, if the application server itself is compromised and generates a malicious response, TLS will deliver that response intact to the client. Transport cryptography does not detect an authenticated endpoint that is misbehaving.

## 6. Third Objective: Authentication — Knowing Who You Are Talking To

### 6.1. Server Authentication in HTTPS

When a client connects to `api.lab.example.test` over HTTPS, a typical TLS deployment using X.509 certificates must verify:

1. **Certificate chain:** the server certificate links back to a trust anchor/CA trusted by the client per policy.
2. **Service identity:** the certificate matches the **expected DNS name** of the service, typically via `subjectAltName` (SAN), not merely matching the IP address returned by DNS.
3. **Validity period:** the certificate is not expired and is not before its validity start time.
4. **Intended usage and algorithms:** certificate/key usage, server authentication policy, and appropriate algorithms.
5. **Revocation and trust policy:** applying status/revocation checks per platform capabilities and enterprise requirements.
6. **Proof of private key possession:** in a certificate-based handshake, the server proves possession of the corresponding private key via protocol signing/authentication operations.

~~~mermaid
flowchart TD
    A["Client wants to connect to api.lab.example.test"] --> B["Receive certificate and handshake info"]
    B --> C{"Chain to trusted CA?"}
    C -- "No" --> X["Reject"]
    C -- "Yes" --> D{"SAN matches name + time + policy?"}
    D -- "No" --> X
    D -- "Yes" --> E{"Handshake proves valid key?"}
    E -- "No" --> X
    E -- "Yes" --> F["Establish TLS channel per policy"]
~~~

The diagram illustrates only one **certificate-based HTTPS authentication** scenario. TLS also has **PSK/resumption** modes with different authentication semantics and separate policy requirements.

### 6.2. Correct DNS Address Is Not Enough; Certificates Bind Identity

Suppose a resolver returns a wrong IP for a service hostname. The client may attempt to connect to that IP, but an impersonator **cannot easily complete a valid TLS session for that exact hostname** without a matching certificate/key and if the client system enforces standard identity checks.

**Mandatory conditions:** the client **does not ignore certificate errors or arbitrarily accept an untrusted CA**, the system trust store has not been abused, and the endpoint is not compromised. DNSSEC, DNS filtering, and DNS configuration protection add layers of trust, but **do not replace TLS certificate verification**.

### 6.3. Dangerous Misconceptions About Certificates

| Misconception | Accurate Understanding |
|---|---|
| “Having an HTTPS padlock means the website is always safe.” | TLS authenticates the channel/identity by name; it does not confirm the service isn't phishing or bug-free |
| “A certificate signed by any CA is enough.” | The CA/trust anchor must be accepted by the client per policy and the SAN identity must match |
| “Connecting to the right IP authenticates the server.” | Must verify the certificate and requested service name |
| “Having a valid certificate authorizes data access.” | Application authorization is a separate decision |
| “Skipping certificate checks only affects UI warnings.” | It can remove a critical anti-MITM defense |

Do not troubleshoot issues by disabling certificate verification on production applications. Instead, fix the trust store, certificate chain, domain name, or TLS termination configuration through proper change control.

## 7. One-Way TLS and Mutual TLS (mTLS)

### 7.1. Default Model for Most HTTPS Connections

In common HTTPS, the client authenticates the **server**, while users are typically authenticated at the application layer via sessions, OAuth/OIDC, tokens, or other methods. This is commonly called **server-authenticated TLS**.

### 7.2. When mTLS Is Needed

**Mutual TLS** requires both the client and server to participate in **certificate/key-based authentication** per policy. The server must verify the client's certificate chain, identity, and authorization; the client must also authenticate the server.

~~~mermaid
sequenceDiagram
    participant C as Service A / Client
    participant S as Service B / Server
    C->>S: ClientHello
    S-->>C: ServerHello, server certificate, CertificateRequest
    C->>S: Client certificate / CertificateVerify
    Note over C,S: Both parties complete authentication and establish keys
    C->>S: Encrypted application request
    S-->>C: Encrypted application response
~~~

**Note:** the exact order and encryption of messages depend on the TLS version; the diagram only illustrates the concept. In TLS 1.3, handshake messages after ServerHello are protected with the appropriate handshake traffic keys.

### 7.3. When Is mTLS Useful?

- **Service-to-service traffic** between microservices, especially across trust boundaries.
- **Internal APIs** or partner communications requiring machine/application identity authentication at the channel layer.
- **Administrative connections or sensitive services** with per-entity managed certificates.
- **Service meshes** supporting workload encryption/authentication when appropriate identity policies and rotation are applied.

mTLS **does not automatically grant authorization** at the API level. A valid client certificate still needs to be mapped to a **service identity, roles, permission scopes, and access policies**.

### 7.4. Certificate Lifecycle and Key Management

When adopting mTLS, pay particular attention to:

- **Issuance, enrollment, renewal, revocation** processes and identity binding.
- Protecting private keys (OS secret store, TPM/HSM where appropriate, file permissions, and workload policies).
- Automated certificate rotation with monitoring and rollback.
- Time synchronization to evaluate certificate validity accurately.
- Scenarios where the CA/RADIUS/identity service is unavailable, avoiding automatic fallback to “accept any certificate.”
- Interaction with **service discovery, DNS, proxies, and load balancers** to authenticate the right endpoint at each hop.

**Section takeaway:** TLS provides a channel-layer authentication mechanism; operational reliability still depends on PKI, authorization management, and application configuration.

## 8. TLS Handshake: Establishing the Channel and Secret Keys

### 8.1. Distinguishing Handshake and Record Protection

TLS has two major responsibilities:

- **Handshake:** the parties select compatible capabilities, generate/derive key material, authenticate peers per the appropriate mechanism, and verify the negotiation process.
- **Record protection:** using the established keys to protect application data during the session with encryption/integrity algorithms.

In a **typical TLS 1.3 flow with certificate-based server authentication**, a simplified sequence is:

~~~mermaid
sequenceDiagram
    participant C as TLS Client
    participant S as TLS Server
    C->>S: ClientHello (versions, suites, key_share)
    S-->>C: ServerHello (chosen parameters, key_share)
    Note over C,S: Derive handshake traffic secrets; protect subsequent messages
    S-->>C: EncryptedExtensions
    S-->>C: Certificate + CertificateVerify
    S-->>C: Finished
    C->>C: Verify certificate, server name, signature, Finished
    C->>S: Finished
    Note over C,S: Application traffic keys established
    C->>S: Protected application data
    S-->>C: Protected application data
~~~

This is **a representative flow**, not covering every handshake type. TLS 1.3 can use **pre-shared keys (PSK)**, resumption, and optional client certificates; in those cases, message types and ordering may differ. Some initial data such as ClientHello and ServerHello typically remain observable on the wire, while later handshake parts are encrypted accordingly.

### 8.2. What Security Meaning Do the Steps Carry?

| Step | Meaning | If Misconfigured/Misimplemented |
|---|---|---|
| ClientHello | Client advertises supported versions, cipher suites, and parameters | Risk of accepting mechanisms that do not meet security policy |
| ServerHello | Server selects parameters and participates in key setup | Client must verify valid selection and prevent unwanted negotiation/downgrade |
| Key agreement | Forms shared secret material used to derive traffic keys | Weak algorithms or leaked secrets can degrade confidentiality |
| Certificate | Provides server's cryptographic identity under PKI | Cert with wrong SAN, expired, or untrusted must be rejected |
| CertificateVerify | Proves right to use matching private key in certificate-based handshake | Without verification, identity is not properly bound |
| Finished | Authenticates handshake transcript state | Handshake parameter tampering will be detected under proper verification |
| Protected records | Transmits application data with AEAD | Key/nonce/record validation bugs can impact confidentiality/integrity |

**TLS does not transmit session secret keys directly in cleartext over the network** in a way readable from packet capture alone. Both ends use protocol-defined key exchange and derivation procedures.

### 8.3. Ephemeral Keys and Forward Secrecy

**Forward secrecy** is an important property of sessions using appropriate **ephemeral** key exchange, such as (EC)DHE. Goal: if the server certificate's private key is compromised *after* a session has ended, an adversary who recorded packets of the old session **cannot automatically decrypt the session content** solely from that private key.

This relies on several assumptions: session secrets were not leaked, crypto implementation is sound, key material is properly managed and erased, and endpoints were not compromised at transmission time. **Forward secrecy does not protect data if an attacker already read plaintext on the endpoint or captured session keys while the session was active.**

In TLS 1.3, certificate-based sessions use ephemeral key exchange per specification. With **PSK-only** or certain resumption modes, forward secrecy properties must be evaluated by **the actual key exchange mode**, rather than labeling every TLS 1.3 connection unconditionally safe.

### 8.4. Session Resumption and 0-RTT

**Session resumption** can reduce handshake overhead by using previously established information. In TLS 1.3, some implementations support **0-RTT early data** to send data very early when resuming a session.

**Trade-off:** 0-RTT carries a **replay risk**. Therefore, do not automatically allow **non-idempotent** operations such as order creation, money transfers, or sensitive state changes over 0-RTT merely to reduce latency. Applications and proxies must have explicit policies to reject/restrict early data when replay cannot be safely handled.

## 9. TLS 1.2 and TLS 1.3: Differences Serving Security Objectives

| Aspect | TLS 1.2 | TLS 1.3 |
|---|---|---|
| Usage status | Still usable with verified secure configuration | Preferred for modern services and clients |
| Cipher suites | Includes many legacy forms; must restrict weak choices | Modern suite list, AEAD-focused |
| Key exchange | Can use ECDHE for forward secrecy; some older modes lack this property | Cleaner process, supports (EC)DHE and PSK as appropriate |
| Legacy algorithms/handshakes | Contains options that must be removed per policy | Removes many legacy mechanisms |
| Typical handshake | May require more round-trips | Designed to reduce round-trips in some cases |
| 0-RTT early data | Not per TLS 1.3 mechanism | Optionally supported on resumption, must control replay |
| Governance | Requires valid cipher/key exchange profile; avoid arbitrary old defaults | Requires managing certificates, PSK/resumption, early data, and firmware/libraries |

**TLS 1.0 and TLS 1.1 are deprecated** and unsuitable for new deployments. Disabling legacy versions/ciphers must be accompanied by **client inventory and compatibility testing**, rather than assuming every legacy system can be switched immediately without affecting applications.

### 9.1. A Higher Version Does Not Guarantee Correct Configuration

A server with TLS 1.3 enabled that serves an expired certificate, mismatched hostname, or uses plaintext HTTP to a backend proxy still has issues. Conversely, TLS 1.2 with ECDHE, strong ciphers, and proper certificate validation can serve a managed legacy scope.

**Do not build a cipher policy by picking algorithms with the “strongest-sounding” names without checking library compatibility and specifications.** Use standardized modern security profiles, keep libraries updated, and observe actual negotiation results.

### 9.2. Downgrade and Version Negotiation

A **downgrade attack** occurs when an adversary attempts to force two parties to use a weaker version or algorithm than intended by capabilities/policy. TLS includes protocol-level defenses, but **minimum TLS version, cipher allowlist, and validation capabilities** must still be configured properly.

If an application “self-heals” by falling back to TLS 1.0, skipping certificate verification, or allowing weak ciphers, confidentiality/authentication goals can be broken. Distinguish **compatibility** errors from **security downgrade**: the right solution is usually upgrading the client, server, or library.

## 10. TLS Termination: Understanding Which Data Segments Are Protected

### 10.1. Client-to-Origin Is Not Always a Single TLS Channel

In modern systems, clients often connect to a **CDN, ingress proxy, API gateway, or load balancer** before requests reach the application. An example chain:

~~~mermaid
flowchart LR
    C["Browser"] <-->|"TLS #1"| E["CDN / Edge"]
    E <-->|"TLS #2 if configured"| L["Load Balancer"]
    L <-->|"TLS #3 or HTTP"| A["Application service"]
    A <-->|"TLS #4 or other connection"| D["Database"]
    S["SOC / SIEM"] -. "Authorized logs" .-> E
    S -. "Logs" .-> A
~~~

**Each TLS connection is a separate security scope** with its own endpoints, verified identity, certificate, cipher, traffic keys, and trust boundary. TLS #1 working properly does not prove TLS #2, #3, or #4 exists or is securely configured.

### 10.2. Questions to Ask During Design

1. **Who is the TLS endpoint?** Browser → CDN or Browser → origin directly?
2. **Where is plaintext visible?** WAF, reverse proxy, sidecar, API gateway, service mesh?
3. **Which segments are re-encrypted?** If traffic enters an internal network in cleartext, is TLS/mTLS needed?
4. **How does the proxy authenticate the origin?** Does it verify the certificate chain and hostname, or just encrypt without authenticating?
5. **Who manages the certificates?** Rotation procedures, expiration alerts, private key isolation?
6. **Do logging and observability** record tokens, cookies, or sensitive data after decryption?

### 10.3. TLS Pass-Through and TLS Termination

| Model | Handling | Trade-offs |
|---|---|---|
| **TLS pass-through** | Intermediary forwards TLS data without decrypting application content | Preserves ciphertext across the hop, but an intermediate HTTP WAF cannot inspect path/body |
| **TLS termination** | Proxy/CDN terminates TLS and sees plaintext for HTTP processing | Enables HTTP-based routing/WAF/caching, but the proxy holds sensitive plaintext |
| **TLS re-encryption** | After decrypting, proxy opens a new TLS connection to the backend | Protects the next hop if certificate verification is proper; adds cert/CPU management |
| **End-to-end mTLS** | Service endpoints authenticate each other via TLS/mTLS per architecture | Improves service identity but increases complexity in PKI, rotation, and policy |

**Do not call a setup “encrypted end-to-end” if an intermediate hop transmits plaintext.** Also note that mTLS in a service mesh may only protect **proxy-to-proxy**, while traffic between an application and its local sidecar has its own characteristics; operational documentation must describe boundaries accurately.

### 10.4. IDS/IPS and TLS Content Inspection

IDS/IPS devices observing packets **outside the TLS termination point** generally see only ciphertext and metadata, and cannot read HTTP URL paths/bodies on their own. A WAF integrated at the termination point can analyze decrypted requests, but access to content must be protected and logging restricted.

Enterprise **TLS inspection** can be deployed under legitimate policy, but it creates a plaintext processing point, requires CA/key management, application compatibility, and introduces privacy and governance risks. Do not treat decrypting all traffic as the best default choice.

## 11. Threat Modeling: What Does TLS Prevent and Not Prevent?

| Threat / Incident | How TLS Helps | Additional Controls to Consider |
|---|---|---|
| Intermediary reading content | Encrypts data across a proper session | Key management, endpoint and log protection |
| Modifying packets in transit | AEAD and handshake verification detect tampering | Proper error handling, never skip record checks |
| Server impersonation when DNS is altered | Cert chain + hostname validation prevent spoofing if trust is intact | DNS security, CA management, preventing users from bypassing warnings |
| Fake server with wrong-name cert | Client must reject under standard validation | Do not enable insecure mode; fix SAN/certificate |
| App credentials/secrets exposed in logs | TLS does not protect data logged in cleartext | Redaction, secret management, RBAC for logs |
| Compromised server or client | TLS does not stop an endpoint from reading its own plaintext | Patching, EDR, sandboxing, IAM, access controls |
| Phishing on attacker-controlled domain | TLS can operate validly for the phishing domain itself | Anti-phishing defenses, identity-aware controls |
| Legitimate user performing unauthorized actions | Not a TLS objective | Application authentication + authorization + audit |
| 0-RTT replay | Subject to specific limitations; early data can be replayed | Disallow dangerous state-changing actions over 0-RTT |
| DDoS / volumetric flood | TLS does not guarantee availability | CDN, rate limiting, load shedding, DDoS mitigation |
| IP/SNI/traffic pattern metadata | TLS does not hide all metadata | ECH where supported, DNS privacy, and tailored threat modeling |
| Misrouting through untrusted zones | TLS helps protect channel content and endpoint identity | Segmentation, firewalls, routing security, monitoring |
| Expired certificate | May cause clients to deny access | Rotation, expiry alerts, PKI lifecycle, and canaries |
| Compromised private key | Can undermine authentication and certain secrets | Key isolation, revoke/replace, incident response |

**An HTTPS site can still be fraudulent or malicious.** TLS provides cryptographic assurance about the channel and verified identity, not an assessment of a page's ethics or accuracy.

### 11.1. MITM Analysis Example

Suppose an attacker controls a Wi-Fi hotspot and returns forged DNS for `api.lab.example.test`:

- If the client verifies the certificate chain and SAN accurately, the fake server **lacks a matching certificate/key** and normally fails authentication.
- If the client uses an HTTP library configured to **skip certificate verification**, the attacker can establish a TLS channel with **the attacker themselves** and read/modify content at that point.
- If the attacker compromises the client's CA/trust store, or obtains valid server credentials/keys, the risk escalates to a more severe model.

Therefore, **enabling encryption while skipping authentication does not achieve the anti-MITM objective**.

## 12. Key Secure Configuration Decisions

### 12.1. Service Policy

A well-governed TLS profile typically considers:

- **Minimum protocol version:** prefer TLS 1.3, keep TLS 1.2 only when needed and securely configured; disallow TLS 1.0/1.1.
- **Cipher suite/key exchange/signature algorithms:** choose supported algorithms; do not enable legacy ciphers just to pass legacy tests.
- **Certificate chain and SAN:** valid server identity, complete chain, and policy-approved trust anchors.
- **Private key storage:** least-privilege access, rotation, HSM/secret manager if appropriate.
- **Client-side verification:** enable chain validation and hostname verification; never configure `insecure` or accept all certificates.
- **mTLS if required:** authenticate client certs, map identities and authorization at the right point.
- **Session tickets/resumption and 0-RTT:** key rotation, replay risks, and session policy.
- **TLS termination topology:** hops between gateway/origin/services are encrypted and authenticated per the threat model.
- **Observability:** expiry alerts, handshake failures, protocol versions, reject reasons, without logging secrets.

### 12.2. Illustrative Nginx Profile Example

~~~nginx
# Illustrative lab configuration example only; do not copy straight to production.
# Cert/key paths must exist and be securely managed.
server {
    listen 443 ssl;
    server_name api.lab.example.test;

    ssl_certificate     /etc/tls-lab/server-chain.pem;
    ssl_certificate_key /etc/tls-lab/server-key.pem;

    # Only evaluated and supported TLS versions.
    ssl_protocols TLSv1.2 TLSv1.3;

    location / {
        proxy_pass http://127.0.0.1:8080;
    }
}
~~~

**Educational intent:** this is an Nginx TLS endpoint, yet the `proxy_pass http://...` line shows that **the Nginx → backend hop is plaintext HTTP**, even though the frontend uses HTTPS. If the backend sits across a trust boundary requiring TLS protection, design **TLS to upstream with proper upstream certificate verification** instead of merely changing the URL to `https://` without verification.

The example does not fully configure ciphers, upstream trust, HSTS, mTLS, session tickets, logging, OCSP, or rate limiting. Those settings depend on **Nginx version, OpenSSL build, certificate PKI, and security policy**; do not treat a short config snippet as a hardened production template.

### 12.3. HSTS and HTTPS Redirects

**HTTP Strict Transport Security (HSTS)** is a web application mechanism instructing browsers to use HTTPS when accessing a hostname within the remembered policy scope. HSTS helps reduce accidental HTTP access risks once the policy is set, but:

- HSTS **does not issue valid certificates**.
- HTTPS and relevant subdomains must be properly configured before enabling broad rules.
- **Preload**, `includeSubDomains`, and long `max-age` values have major operational impact and are hard to reverse immediately.
- The very first visit may behave differently depending on preload mechanisms and client policy state.

HTTP → HTTPS redirects are useful but **do not replace HSTS**, because the initial HTTP step itself may fall within the protected scope. Both must be designed for the production environment.

## 13. TLS with DNS, VPN, Wi-Fi, and Cloud

### 13.1. DNS Protects a Different Part of the Chain

DNS resolves service name → address; TLS authenticates the endpoint matching **the name the client intends to connect to** per the certificate. **DNSSEC** can add DNS data authentication on validating resolvers, while DoT/DoH/DoQ protect DNS query transport across various scopes. An HTTPS connection using TLS **does not automatically make DNS queries private or DNSSEC-validated**.

### 13.2. VPN and Wi-Fi

A **VPN** can protect a set of IP flows between tunnel endpoints, while **WPA2/WPA3** protects a wireless hop. TLS typically serves the **application channel**, so these multiple layers can complement each other. Do not treat the presence of a VPN or WPA3 as a reason to disable HTTPS/TLS on sensitive applications.

### 13.3. IDS/IPS, Segmentation, and Cloud Services

In cloud or Kubernetes environments, traffic between service pods may pass through **sidecars, ingress controllers, internal LBs, service meshes, overlays, or virtual switches**. You must pinpoint where TLS is established/terminated and **which identity each proxy verifies**. A security group or network policy can restrict network access, but does not by itself authenticate server identity at the TLS layer.

### 13.4. Availability Is a Separate Objective

TLS can increase CPU/latency during handshakes/decryption; proper capacity planning, session reuse, connection pooling, caching, HA, and DDoS mitigation are needed. Upgrading to TLS 1.3 can reduce handshake latency in some cases, **but does not turn an overloaded server into a DDoS-resilient system**.

## 14. Safely Observing TLS in the Lab

### 14.1. Checking Certificates and Hostnames via OpenSSL

The following commands assume an authorized test service at `api.lab.example.test`; this name **has no default public DNS**. Do not use options that disable verification. Exact syntax may vary by OpenSSL version.

~~~bash
# Read TLS info from the lab server and require hostname verification.
# Requires a suitable trust store and network connectivity to the right service.
openssl s_client \
  -connect api.lab.example.test:443 \
  -servername api.lab.example.test \
  -verify_hostname api.lab.example.test \
  -verify_return_error \
  -brief < /dev/null

# Read a public certificate already exported to a file in the lab; DO NOT read private keys.
openssl x509 -in lab-server-certificate.pem \
  -noout -subject -issuer -dates -ext subjectAltName
~~~

**Observations:** certificate verification result, TLS version, cipher, server identity, issuer, and validity period. For certificate verification, read both **error status and exit code**, not just a single line containing “CONNECTED.” If the server uses an internal CA, provide the policy-trusted CA via the trust store or appropriate CA option—**never use `-k` or `-verify 0` as a workaround**.

### 14.2. Checking an HTTPS Connection via curl

~~~bash
# HEAD request to the health endpoint of an authorized lab system.
curl --head --verbose --connect-timeout 3 --max-time 10 \
  https://api.lab.example.test/health

# Target a specific lab IP while preserving the hostname for SNI and hostname validation.
curl --head --verbose --connect-timeout 3 --max-time 10 \
  --resolve api.lab.example.test:443:192.0.2.20 \
  https://api.lab.example.test/health
~~~

The `--resolve` option lets you separate **DNS/routing** from **TLS identity** when testing a specific backend. It does not guarantee the example IP is reachable outside a lab environment. **Do not add `-k` / `--insecure`** when testing authentication goals, as doing so invalidates the test's ability to prove proper server identity verification.

### 14.3. Scenarios to Distinguish When Reading Logs

| Symptom | Hypothesis | What Else to Read? |
|---|---|---|
| TCP connect succeeds but TLS handshake fails | Protocol/cipher, CA, or SNI incompatibility | TLS alert, negotiated version, cert chain |
| TLS succeeds but HTTP 403 | Authorization or WAF policy from the application | Access logs, roles, WAF rule ID |
| TLS succeeds but HTTP 502 | Backend/upstream error or faulty upstream TLS validation | Reverse proxy logs, upstream health |
| Valid certificate but hostname mismatch | Wrong Host/SNI used, missing SAN, routed via wrong endpoint | Expected URL, SAN, SNI, LB routing |
| Only one device fails to connect | Client trust store, clock, TLS library, proxy | OS/runtime version, CA, local logs |
| Users see errors after certificate rotation | Missing chain, untrusted CA, key/cert mismatch | Certificate diff, chain, reload status |
| IDS does not see HTTP paths | TLS is not decrypted at the IDS point | TLS termination topology, app/WAF logs |

**A single successful `curl` does not prove the entire system is secure.** It only confirms one case with a specific hostname, timestamp, network path, and TLS client. Compare multiple clients/paths and policies per environment.

## 15. Testing Matrix for the Three Protection Objectives

A TLS connection can **succeed technically** yet violate policy if hostname checks are skipped, client certificates are not enforced on an mTLS API, or a backend hop still sends plaintext HTTP. Therefore, test suites must link objectives to **observable outcomes and evidence**.

| Test ID | Objective | Authorized Lab Test | PASS Criteria |
|---|---|---|---|
| **CONF-01** | Application data encrypted on designated hop | Passive capture on lab network path, cross-check TLS topology | No cleartext HTTP/sensitive body visible on protected hop |
| **CONF-02** | Proxy → backend hop protected when required by policy | Cross-check Nginx/LB config and backend telemetry | Backend connection uses authenticated TLS, not relying solely on frontend TLS |
| **INT-01** | Record integrity enforced | Inspect config and standard TLS session behavior; use approved protocol test harness if needed | Endpoint rejects unauthenticated records per spec, ignores forged data |
| **AUTH-01** | Valid server is trusted | Use normal client with right CA and hostname | Valid cert chain/SAN/time; connection succeeds |
| **AUTH-02** | Wrong hostname is rejected | Connect to test server presenting cert for another name | Client rejects without enabling insecure mode |
| **AUTH-03** | Untrusted CA is rejected | Use lab cert signed by an untrusted CA | Client rejects with clear reason logged |
| **AUTH-04** | Expired certificate is rejected | Use synthetic expired cert set in isolated lab | Time verification fails properly per policy |
| **MTLS-01** | Only approved client certs can connect | Connect to mTLS endpoint with valid lab client cert | Peer identity matches and app grants proper permissions |
| **MTLS-02** | Client missing/wrong cert is rejected | Lab connection without required credential | Fails at TLS/client-auth or relevant policy, logged |
| **VERS-01** | Only approved protocol versions | Check config and bounded compatibility tests | TLS 1.2/1.3 per policy; disallowed versions rejected |
| **CIPHER-01** | Appropriate cipher/key exchange suites | Check negotiated suite, key exchange, and library config | No weak algorithms outside policy |
| **EARLY-01** | Protect sensitive operations from 0-RTT replay | Review proxy/app policy and test request idempotency in lab | Early data cannot execute unsafe operations |
| **HSTS-01** | HTTPS properly prioritized | Check redirect/HSTS on test name | Does not break valid hosts/subdomains; appropriate policy |
| **OBS-01** | Logs do not leak post-decryption data | Review redaction at proxy/app | Passwords, tokens, private keys, sensitive cookies not logged |
| **REG-01** | Security preserved after rotation/upgrade | Re-run tests before/after cert or TLS library change | Valid clients work; wrong-identity clients still rejected |

### 15.1. PASS, FAIL, INCONCLUSIVE

- **PASS:** evidence matches the objective on the right hop. E.g., browser verifies `api.lab.example.test` cert, cipher complies with policy, request succeeds, proxy verifies certificate when connecting to backend.
- **FAIL:** evidence contradicts policy, e.g., client accepts wrong-hostname cert, mandatory internal TLS hop sends cleartext HTTP, or mTLS service grants access to a client without a cert.
- **INCONCLUSIVE:** test lacks prerequisites, e.g., lab DNS lacks record, server isn't running, only TCP timeout without TLS logs, or unknown which endpoint actually decrypts the request.

**Evaluate carefully:** a failed connection **does not prove certificate validation blocked a MITM**. It could fail due to routing, firewall, DNS, or a stopped server. Include a **positive control** and capture specific certificate verification errors.

### 15.2. Evidence to Retain

~~~yaml
test_id: TLS-SERVER-AUTH-LAB-01
environment: authorized-isolated-lab
target_hostname: api.lab.example.test
target_ip: 192.0.2.20
tls_endpoint: edge-proxy
security_goals:
  - confidentiality
  - integrity
  - server-authentication
expected:
  certificate_chain: valid
  hostname_matches_san: true
  minimum_tls_version: policy-defined
  backend_hop: separately-verified
evidence:
  - timestamp-utc
  - client-validation-result
  - negotiated-protocol-and-cipher
  - certificate-subject-issuer-san-expiry
  - reverse-proxy-upstream-configuration
  - allowed-and-denied-app-tests
result: pending-execution
~~~

The template **does not claim tests were executed**. Do not store session secrets, private keys, passwords, auth tokens, or user data in evidence.

## 16. Case Study: External HTTPS, Unprotected Backend Path

### 16.1. Context

A company exposes an API via `api.lab.example.test`. Browsers and mobile apps connect to a load balancer over TLS 1.3; the public certificate is valid. The LB forwards requests to the **API origin over HTTP** inside the application subnet. The API talks to a database in another subnet. Operations marked the system “end-to-end encrypted” because the LB admin panel shows TLS enabled.

A threat model review points out that the network between the LB and API is shared with other workloads, while requests carry **access tokens and sensitive data**. Having TLS solely on the client side is insufficient to assert **confidentiality and integrity on the LB → origin segment**.

### 16.2. Diagram Before Changes

~~~mermaid
flowchart LR
    C["Client"] <-->|"TLS 1.3: protected"| L["Load Balancer"]
    L -->|"Plaintext HTTP on internal network"| A["API origin"]
    A --> D["Database"]
    N["Internal network traffic observer"] -. "Can see plaintext if on-path access exists" .-> A
~~~

**Analysis of the three objectives:**

| Objective | Client → LB | LB → API |
|---|---|---|
| Confidentiality | Protected by TLS if session is proper | Not protected by TLS per assumptions |
| Integrity | Protected by TLS record protection | Depends on other-layer controls; no TLS guarantee |
| Authentication | Client verifies LB's certificate | No TLS identity verification on this hop |

An HTTP segment inside a private network **is not automatically secure** merely because IPs are non-public. Firewalls and segmentation reduce reachability, but do not provide TLS cryptographic properties for requests on that hop.

### 16.3. Improvement Plan

1. **Define actual policy:** which service-to-service flows require encryption, and which service identities must be verified?
2. **Enable TLS to upstream** with proper certificate and hostname validation. For sensitive services, consider **mTLS** for LB/sidecar → API.
3. **Manage PKI:** CA, SAN, client identity, private key rotation, expiry alerts, standardized trust stores.
4. **Minimize plaintext** at termination points by restricting access, avoiding logging tokens/bodies, and encrypting remaining hops.
5. **Maintain segmentation:** only approved LBs or identities may reach the API; do not open the entire subnet just because mTLS is enabled.
6. **Regression testing:** valid clients still connect, wrong-cert clients are rejected, API is healthy, latency/SLO stays within limits, IDS/WAF understand observation points.

### 16.4. Target Diagram

~~~mermaid
flowchart LR
    C["Client"] <-->|"TLS #1 and server identity"| L["Load Balancer"]
    L <-->|"Authenticated TLS #2 / mTLS"| A["API origin"]
    A <-->|"TLS #3 if policy requires"| D["Database"]
    LB["Firewall + allowlist"] -. "Restricts LB → API traffic" .-> A
    M["Monitoring/SIEM"] -. "Audit and alerts" .-> L
    M -. "Audit" .-> A
~~~

### 16.5. Expected Outcome (Hypothetical, Not Executed)

~~~text
Scenario: LAB-TLS-ENDPOINT-01
Before:
  Browser -> LB: TLS validated
  LB -> API: plaintext HTTP
  Backend server identity: not cryptographically verified on that hop

After (target):
  Browser -> LB: authenticated TLS
  LB -> API: authenticated TLS or mTLS
  API -> DB: reviewed per application security policy
  Firewall: allowlist only
  Sensitive payload in logs: no
  Positive test: approved application transaction succeeds
  Negative test: invalid cert/identity is rejected

Status: proposed design; validation not executed
~~~

**Lesson:** claiming “HTTPS is enabled” only speaks to **one or some points in the architecture**. To prove transport protection goals, enumerate **all trust boundaries and TLS endpoints**.

## 17. Troubleshooting by TLS Objective

### 17.1. Confidentiality

**Symptom:** packet capture on the subnet between gateway and backend reveals cleartext HTTP bodies, even though the browser uses HTTPS.

**Hypothesis:** TLS terminated at the gateway and upstream uses HTTP. **Verification:** check proxy routing, upstream protocol, capture point, and live sessions. **Remediation:** re-enable TLS on protected hops with proper certificate validation, and review segmentation.

### 17.2. Integrity

**Symptom:** application suffers handshake/record verification errors after an intermediary network device changes.

**Hypothesis:** a TLS inspection device, proxy, or middlebox is misconfigured, or there is a session/record error. **Verification:** TLS alerts, version/cipher, certificate path, LB logs, firmware changes, and termination points. **Remediation:** fix compatibility and authentication mechanisms, **never disable record/certificate checks**.

### 17.3. Authentication

**Symptom:** `certificate verify failed`, `hostname mismatch`, or browser cert warnings.

**Hypothesis:** expired cert, SAN mismatch, missing intermediate, untrusted CA, clock skew, or server/LB picked wrong certificate via SNI. **Verification:** actual URL hostname, chain, SAN, issuer, expiry, trust store, and server logs. **Remediation:** issue/fix cert or trust configuration properly; never tell clients to ignore warnings.

### 17.4. TLS Succeeds but Application Still Fails

**Symptom:** TLS verifies cleanly, yet HTTP 401/403/404/5xx or business timeouts occur.

**Interpretation:** these HTTP codes occur **after or inside the TLS channel**, and do not indicate TLS failure. Check identity tokens, authorization, WAF, routes, backend, DNS, database, or dependencies. Separate **TLS handshake success** dashboards from **HTTP/application success**.

### 17.5. Standard Investigation Order

1. Record **hostname/port/SNI, UTC time, client source, route, TLS endpoint**, and error status.
2. Check **DNS, TCP/QUIC reachability, firewall, and listening endpoint**.
3. Check **protocol version, cipher, key exchange, and TLS alerts**.
4. For certificate-based authentication, check **CA, chain, SAN/hostname, expiry, key possession, and client-cert if using mTLS**.
5. If handshake succeeds, move to **HTTP status, application authn/authz, proxy/upstream, and dependencies**.
6. Match against **the exact hop** needing protection and ensure security is not downgraded during remediation.

## 18. Self-Check Exercises

### Exercise 1 — Three Objectives

An API sends user information over HTTPS. Give one distinct example each for **confidentiality**, **integrity**, and **authentication**.

*Hint:* encrypting the body against eavesdropping; AEAD verification detecting data tampering; client verifying chain and SAN to avoid sending credentials to a fake server.

### Exercise 2 — TLS and Wi-Fi

An employee accesses HTTPS over WPA3 Wi-Fi. If the AP forwards data after decrypting Wi-Fi, what protects application content from the AP to the server?

*Hint:* a proper HTTPS/TLS session protects content up to the **TLS endpoint**; WPA3 only protects the radio hop. Intermediate proxies/termination points must be checked.

### Exercise 3 — Spoofed DNS

DNS directs `api.lab.example.test` to an incorrect IP. When does TLS help the client reject the fake server?

*Hint:* the client checks the certificate chain, SAN/hostname, and proof of the right private key; certificate errors are not bypassed and the trust store is trustworthy.

### Exercise 4 — Valid Certificate, Broken Authorization

A server has a valid TLS certificate, yet a user shouldn't be allowed to download someone else's report. Does TLS solve this bug?

*Answer:* no. **Authorization** flaws must be controlled at the application/API per user/role, with auditing.

### Exercise 5 — Forward Secrecy

An adversary recorded ciphertext from past sessions, then later obtained the server certificate's private key. When does forward secrecy limit the damage?

*Hint:* when past sessions used proper ephemeral key exchange, session secrets were not leaked, and cryptographic assumptions still hold. It does not protect if plaintext/session keys were already stolen.

### Exercise 6 — 0-RTT

A payment app wants to enable TLS 1.3 0-RTT for all requests. What risk must be controlled?

*Hint:* early data can be **replayed**; non-idempotent write operations must not be processed repeatedly unintentionally.

### Exercise 7 — Backend Certificate

A CDN connects via HTTPS to an origin but is configured **not to verify the origin certificate**. Can it claim MITM resistance on the CDN → origin hop equivalent to full certificate validation?

*Answer:* no. Encrypting without authenticating peer identity weakens protection against destination spoofing. Configure proper CA/hostname checks.

### Exercise 8 — mTLS and Access Control

Service A has a valid client certificate but is not permitted to call Service B's admin API. Does mTLS automatically block the admin endpoint?

*Hint:* mTLS authenticates identity. Service B or a policy engine must still **authorize by identity and API scope**.

### Exercise 9 — IDS Visibility

An NIDS positioned before a reverse proxy does not see HTTP paths of HTTPS requests. Does this prove the sensor is broken?

*Hint:* no. A sensor before TLS termination typically sees ciphertext; verify where TLS terminates and use WAF/app logs when analyzing HTTP.

### Exercise 10 — Version Transition

A legacy system only supports TLS 1.0 and fails to connect after the server raises its minimum version. What should be done?

*Hint:* inventory it, upgrade the client/runtime, plan migration, or isolate the controlled legacy service. Do not lower the baseline across the entire system just for one legacy client.

### Exercise 11 — Explaining the Handshake

Why do **Finished** and **CertificateVerify** serve two different roles?

*Hint:* in certificate authentication, CertificateVerify binds private key usage to the handshake; Finished confirms the transcript state and matching handshake keys.

### Exercise 12 — Negative Testing

Design a test proving a client rejects a wrong-hostname certificate. Why is a positive control also needed?

*Hint:* if the server is down or the network fails, a failed connection doesn't prove certificate validation is active. A live lab server is needed where the right cert succeeds and the wrong cert fails with a specific error.

## 19. TLS Control Checklist in Transport Security

- Identify **sensitive assets and data**, along with the trust boundaries requiring protection.
- Map **all TLS endpoints and plaintext hops**; do not confuse frontend HTTPS with end-to-end encryption.
- Enable **TLS 1.3** where possible; TLS 1.2 under a secure policy, **disallow TLS 1.0/1.1**.
- Use **AEAD/cipher/key exchange/signature suites** appropriate for libraries and requirements.
- Clients **verify certificate chain, SAN/hostname, validity time, and policy**; no `--insecure`/skip validation in production.
- Maintain **processes for certificate issuance, key storage, auto-renewal, rotation, revocation, and expiry alerts**.
- If using **mTLS**, both sides authenticate and **authorization** policy remains separate.
- Proxies/LBs/CDNs **verify upstream certificates** if re-encrypting, with proper TLS settings per hop.
- Base **HSTS, resumption, ticket keys, and 0-RTT** decisions on risk; do not enable by default for sensitive transactions.
- Protect **DNS, firewalls, segmentation, VPN/Wi-Fi, and service identity** as supporting layers.
- Logs/TLS inspection must not expose **passwords, private keys, tokens, session secrets, or customer data** beyond authorized scope.
- Include **positive/negative tests** for certificate mismatch, expiry, CA trust, mTLS client identity, protocol versions, and post-upgrade regressions.
- Evaluate availability and TLS load via **SLOs/latency/errors**, as TLS does not replace DDoS protection or high availability.

**Remember:** TLS establishes a foundation of **confidentiality, integrity, and authentication for a transmission channel**, thereby reducing eavesdropping, tampering, and endpoint impersonation on the network path. Those guarantees only hold **between the two TLS endpoints, under the authentication policy actually enforced**. For comprehensive network service protection, combine TLS with certificate/key management, application authorization, segmentation, DNS security, firewalls, monitoring, and resilience.

### References

- [RFC 8446 — The Transport Layer Security (TLS) Protocol Version 1.3](https://www.rfc-editor.org/rfc/rfc8446): TLS 1.3 handshake, key schedule, record protection, and properties.
- [RFC 9325 — Recommendations for Secure Use of TLS and DTLS](https://www.rfc-editor.org/rfc/rfc9325): guidance on selecting versions, cipher suites, and secure configurations.
- [RFC 8996 — Deprecating TLS 1.0 and TLS 1.1](https://www.rfc-editor.org/rfc/rfc8996): status of legacy TLS versions.
- [RFC 5280 — Internet X.509 Public Key Infrastructure Certificate and CRL Profile](https://www.rfc-editor.org/rfc/rfc5280): foundation of certificate chains and PKIX.
- [RFC 6066 — Transport Layer Security Extensions](https://www.rfc-editor.org/rfc/rfc6066): TLS extensions, including SNI.
- [RFC 7301 — Transport Layer Security Application-Layer Protocol Negotiation Extension](https://www.rfc-editor.org/rfc/rfc7301): ALPN and application protocol selection.
- [RFC 6797 — HTTP Strict Transport Security (HSTS)](https://www.rfc-editor.org/rfc/rfc6797): mechanism forcing HTTPS access from browsers.
- [RFC 9001 — Using TLS to Secure QUIC](https://www.rfc-editor.org/rfc/rfc9001): how QUIC integrates TLS 1.3.
- [RFC 8470 — Using Early Data in HTTP](https://www.rfc-editor.org/rfc/rfc8470): replay considerations when handling early data.
- [NIST SP 800-52 Rev. 2 — Guidelines for the Selection, Configuration, and Use of TLS Implementations](https://csrc.nist.gov/pubs/sp/800/52/r2/final): guidance for building TLS policies.
