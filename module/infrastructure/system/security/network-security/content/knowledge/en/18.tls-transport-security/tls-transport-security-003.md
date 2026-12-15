# Symmetric and Asymmetric Cryptography in TLS

When a browser opens a service over HTTPS, people often say “TLS encrypts using the server's public key.” That phrasing is **inaccurate for modern TLS in general**. In TLS 1.3, public/private keys can be used to **agree on a shared secret** and **authenticate identity**, whereas actual HTTP data is typically protected using **authenticated symmetric encryption (AEAD)**. Failing to understand this division of labor easily leads to flawed claims like “having a certificate is secure enough,” “RSA encrypts the whole session,” or “stealing the certificate's private key decrypts every previously captured TLS record.”

**Symmetric and asymmetric cryptography in TLS** describes how cryptographic primitives coordinate to protect the transport channel: establishing a shared key, proving peer identity, and protecting confidentiality/integrity of application data. This lesson belongs to the **TLS and Transport Security** chapter of the **SECURITY_NETWORK_SECURITY** module. This knowledge applies when designing firewalls, VPNs, IDS/IPS, secure DNS, Enterprise Wi-Fi, WAFs, load balancers, service meshes, and secure cloud infrastructure.

The goal of this lesson is to understand **the role of each algorithm, what data flows across handshake phases, the boundaries TLS can protect, and how to verify configurations** — not to invent encryption algorithms or implement a new TLS stack.

## 1. Security Properties Targeted by TLS

| Property | Question | Related Mechanism |
|---|---|---|
| **Confidentiality** | Can a network observer read application payloads? | AEAD and session traffic keys |
| **Integrity** | Can an intermediary modify content without client/server detection? | AEAD authentication tag, handshake transcript protection |
| **Peer authentication** | Is the client talking to the server it intended to reach? | Certificate chain, hostname validation, handshake signatures |
| **Forward secrecy** | Will future compromise of long-term auth keys decrypt previously recorded sessions? | Ephemeral (EC)DHE and proper erasure of session secrets |
| **Key separation** | Do opposite directions or different stages accidentally share the same key? | TLS key schedule, HKDF, and distinct traffic secrets |
| **Replay resistance** | Can old messages be replayed as fresh requests? | Transcript/record protections; 0-RTT specifically needs appropriate anti-replay |

TLS **does not** automatically guarantee that endpoint data is authorized for access, that the server hasn't been breached, or that the application lacks logic bugs. Nor does TLS hide IP addresses, ports, traffic lengths/timing, or all handshake metadata by default.

### 1.1. Three Terms to Distinguish

1. **Encryption:** transforms plaintext into ciphertext using a key and appropriate mode, serving confidentiality.
2. **Key agreement:** two parties compute a shared secret over a public channel without transmitting that secret directly; e.g., ECDHE.
3. **Digital signature:** the private key holder signs a message, and a party with the public key verifies the signature for authentication and integrity in the relevant context.

**ECDHE is not payload encryption**, and an **RSA/ECDSA signature is not a symmetric cipher**. TLS combines these building blocks according to standardized protocols.

## 2. Symmetric Encryption: The Layer Protecting Data in Transit

**Symmetric cryptography** uses a shared secret key for two related operations: encryption and decryption. TLS derives separate keys for each transmission direction and stage, so never picture “client and server sharing a single key for the entire session.”

In modern TLS, common options are:

| AEAD Cipher | Key Size | Meaning | Notes |
|---|---:|---|---|
| **AES-128-GCM** | 128-bit | AES in Galois/Counter Mode with authentication tag | Typically fast on CPUs with hardware AES acceleration |
| **AES-256-GCM** | 256-bit | AES-GCM with a longer key | Requires evaluating real system/device performance |
| **ChaCha20-Poly1305** | 256-bit | ChaCha20 encryption combined with Poly1305 authentication | Well suited to devices lacking dedicated AES acceleration |

The algorithms in this table are **AEAD (Authenticated Encryption with Associated Data)**: combining **encryption and integrity verification** of protected data. Do not conflate AES-GCM with AES-CBC or roll a custom “AES + a checksum” lacking authentication.

### 2.1. What Does an AEAD Operation Consist Of?

Conceptually:

~~~text
Inputs:
  K     = secret traffic key
  N     = unique nonce per algorithm/protocol rules
  P     = plaintext
  AAD   = associated data authenticated but not encrypted

Encrypt(K, N, P, AAD) -> ciphertext C and authentication tag T

DecryptAndVerify(K, N, C, AAD, T):
  If tag verification succeeds -> return P
  If verification fails        -> signal error, reject plaintext
~~~

This is an **academic model**, not a library API. In TLS, nonces, AAD, record headers, and sequence numbers are constructed strictly per **protocol version**, and applications must not choose them arbitrarily.

### 2.2. Why Must Nonces Never Be Reused?

For AEAD ciphers like AES-GCM and ChaCha20-Poly1305, reusing the same **(key, nonce)** pair under forbidden conditions can severely break security. TLS defines nonce-generation rules based on record state and traffic secrets to prevent records under the same key from repeating nonces.

In TLS 1.3, each record's nonce is formed by combining the traffic key's **static IV** with the **sequence number** (padded to appropriate length and XORed). Both directions use separate keys/IVs. Upon key updates, nonce state must adhere to protocol rules.

Do not copy this nonce construction into other protocols or cryptographic libraries yourself. When writing applications, use a **standard TLS library**, rather than replicating record cryptography logic.

### 2.3. Strong Symmetric Crypto Does Not Mean the Server Is Authenticated

A session can use very strong AES-GCM yet still fall to a man-in-the-middle attack if the client **skips peer identity checks** and agrees on keys with the wrong server. Encrypting a channel to **the right peer** depends on the full handshake and certificates, not just record-layer algorithms.

## 3. Asymmetric Cryptography: Two Different Jobs

**Public-key cryptography** uses mathematically linked key pairs:

- **Public key:** can be distributed to parties needing to verify signatures or participate in public-key mechanisms.
- **Private key:** must remain secret; used for signing or participating in cryptographic operations per algorithm.

In TLS, there are typically **multiple key pairs serving different purposes**, notably:

1. The server's **long-term** certificate key used to sign identity proofs during the handshake.
2. One-time/session-scoped **ephemeral** keys used to perform (EC)DHE and establish a shared secret.

Do not conflate a certificate key used for signing with a secret-exchange key just because both are called “public/private keys.”

### 3.1. ECDHE Is a Key Agreement Mechanism

**ECDHE (Elliptic-Curve Diffie–Hellman Ephemeral)** is a form of key exchange/agreement based on elliptic curves and ephemeral keys. Intuitively:

~~~text
Client:
  Generate ephemeral private a
  Compute ephemeral public A = a * G
  Send A

Server:
  Generate ephemeral private b
  Compute ephemeral public B = b * G
  Send B

Client computes Z = a * B
Server computes Z = b * A

Both reach the same Z mathematically:
    a * (b * G) = b * (a * G)
~~~

`G` is the generator point of the standardized group; `*` in the example represents **scalar multiplication over the group**, not ordinary integer multiplication. This is a conceptual illustration, **not instructions to implement ECDHE key math manually**.

Groups deployed in the TLS ecosystem can include **X25519** or other supported curves. Depending on version and policy, **DHE** over finite fields also exists. Client/server must validate peer key shares per group rules and protocol libraries.

**Z is not used directly as an AES key.** TLS feeds the shared secret and transcript context into the **key schedule** with HKDF to derive handshake/application traffic secrets and from there derive appropriate keys/IVs.

### 3.2. Digital Signatures Authenticate the Handshake

Suppose a server has a certificate containing a public key corresponding to a signing key. The server uses its private key to sign protocol-specified handshake data; the client verifies the signature using the public key from the certificate **after evaluating certificate trust and hostname**.

Common signature algorithm families:

| Algorithm | Common Role in TLS | Should Not Be Misunderstood As |
|---|---|---|
| **RSA-PSS / valid RSA signatures** | Verify server identity when cert key is RSA and mechanism is supported | RSA encrypting all HTTP data |
| **ECDSA** | Signatures from an elliptic-curve signing key | The same algorithm as ECDHE key agreement |
| **Ed25519 / EdDSA where supported** | Digital signatures for certain certificate/handshake profiles | A symmetric cipher suite |

Compatibility among **certificate key type**, certificate signature, handshake signature algorithm, TLS version, and TLS library must be checked explicitly. An RSA certificate can still be paired with **ECDHE for session key establishment**; an RSA certificate does not imply RSA key transport.

### 3.3. Computational Cost and Why Bulk Data Is Not Encrypted Asymmetrically

Asymmetric key agreement/signing operations carry different costs and constraints than block/stream ciphers. TLS only performs these relatively expensive operations during channel setup/authentication or protocol-defined steps; afterward it uses **symmetric AEAD** to protect large volumes of application records.

Remember the model:

~~~text
Asymmetric cryptography:
  - Prove identity (signatures + certificates)
  - Establish shared secret (ECDHE/DHE)

HKDF key schedule:
  - Extract, bind, and separate traffic secrets

Symmetric cryptography (AEAD):
  - Encrypt and authenticate data in every record
~~~

## 4. TLS 1.3 Handshake: Key Coordination Steps

TLS 1.3 is the central example for understanding how these mechanisms work together. A **certificate-authenticated server full handshake** without PSK/0-RTT in this example follows this conceptual flow:

~~~mermaid
sequenceDiagram
    participant C as TLS Client
    participant S as TLS Server
    C->>S: ClientHello + supported_versions + key_share A + algorithms
    S-->>C: ServerHello + selected key_share B + cipher suite
    Note over C,S: Both compute ECDHE shared secret, HKDF -> handshake traffic keys
    S-->>C: EncryptedExtensions [encrypted]
    S-->>C: Certificate [encrypted]
    S-->>C: CertificateVerify [signature, encrypted]
    S-->>C: Finished [transcript auth, encrypted]
    Note over C: Verify chain + SAN/hostname + signature + Finished
    C->>S: Finished [encrypted]
    Note over C,S: Derive application traffic secrets, keys, and IVs
    C->>S: Application Data [AEAD]
    S-->>C: Application Data [AEAD]
~~~

**Simplified diagram:** exact ordering and transitions of secrets across stages must follow the TLS 1.3 specification; client/server may send application data after certain milestones depending on the flow, and cases like **HelloRetryRequest, client authentication, resumption, and 0-RTT** are omitted. QUIC handshakes use TLS 1.3 **but do not send application data over the TLS-over-TCP record layer**.

### 4.1. ClientHello and ServerHello

**ClientHello** carries capabilities supported by the client: TLS versions, key exchange groups, signature algorithms, cipher suites, and usually a `key_share` for key agreement. A hostname may be included in **SNI (Server Name Indication)** when applicable.

**ServerHello** selects the agreed parameters and supplies the required `key_share`. From ECDHE and the key schedule, both parties derive **handshake traffic keys**.

TLS 1.3 `ClientHello` and `ServerHello` messages are normally **not encrypted by handshake traffic keys**. Much of what follows, including the **server Certificate**, is protected by handshake keys. Hence the statement “TLS certificates are always sent in plaintext” is **false for typical TLS 1.3**.

### 4.2. EncryptedExtensions, Certificate, CertificateVerify

- **EncryptedExtensions:** delivers extension parameters in the protected handshake phase.
- **Certificate:** the server sends the required certificate chain per configuration; trust anchors normally reside already in the client's trust store, not trusted merely because a server sends a self-signed certificate.
- **CertificateVerify:** the server proves possession of **the private key matching the certificate public key** via a signature over the appropriate transcript/context.
- **Finished:** uses a verification value derived from handshake secrets to confirm integrity and binding of the handshake transcript.

The client needs **both full certificate validation and cryptographic handshake checks**, not just verifying “the server sent a PEM certificate.” Cases authenticating peers via PSK or mTLS differ in flow, yet the principle of binding identity and keys remains central.

### 4.3. After Finished: Application Traffic

Once the handshake succeeds under required conditions, client/server use **separate per-direction application traffic keys** to protect HTTP, API requests/responses, or other application data.

For TLS 1.3, the cipher suite primarily specifies **AEAD and hash/HKDF hash**. Examples:

| TLS 1.3 Cipher Suite | AEAD | Associated Hash |
|---|---|---|
| `TLS_AES_128_GCM_SHA256` | AES-128-GCM | SHA-256 |
| `TLS_AES_256_GCM_SHA384` | AES-256-GCM | SHA-384 |
| `TLS_CHACHA20_POLY1305_SHA256` | ChaCha20-Poly1305 | SHA-256 |

**A TLS 1.3 cipher suite name does not encode the ECDHE group or certificate/signature algorithm.** Those are negotiated via other handshake fields. This is a critical distinction from how many TLS 1.2 cipher suites are named.

## 5. HKDF and the TLS Key Schedule

**HKDF (HMAC-based Key Derivation Function)** is a key derivation mechanism using `Extract` and `Expand` functions; TLS 1.3 also uses `HKDF-Expand-Label` to bind secret names/stages to context.

Conceptual flow:

~~~mermaid
flowchart TD
    E["(EC)DHE shared secret + inputs per TLS 1.3 key schedule"] --> K["HKDF Extract / Expand-Label"]
    H["Handshake transcript hash"] --> K
    K --> HS["Handshake traffic secrets: client/server"]
    K --> MS["Master/application secrets per key schedule"]
    HS --> HK["Handshake AEAD keys / IVs"]
    MS --> CA["Client application traffic key/IV"]
    MS --> SA["Server application traffic key/IV"]
    CA --> R1["Protect client -> server records"]
    SA --> R2["Protect server -> client records"]
~~~

This diagram aims to explain **separation**, and cannot replace the detailed specification. The TLS 1.3 key schedule has multiple states and labels (early secret, handshake secret, master secret, traffic secrets, exporter/resumption secrets); exact inputs used in each branch depend on full handshake/PSK and key exchange choice.

### 5.1. Why Does Each Direction Need Separate Keys?

Not sharing the same key/IV for both client-send and server-send reduces nonce-reuse risk across directions and enforces clean cryptographic separation. Each direction maintains its own sequence number and traffic secret per the protocol. Key transitions across handshake/application stages must ensure the wrong key is never applied to a record.

### 5.2. What Does Transcript Binding Prevent?

Negotiated parameters (version, key shares, cipher suite, and relevant handshake data) are fed into the transcript and authenticated by Finished/CertificateVerify. This prevents an intermediary from **arbitrarily tampering with handshake parameters** undetected, assuming algorithms and validation steps are properly implemented.

Simply “using a SHA-256 hash is secure” is false: **a hash does not by itself authenticate the sender**. Security stems from binding the transcript to session secrets and signatures/certificates, not from a standalone public hash value.

### 5.3. KeyUpdate and Key Lifecycle

TLS 1.3 defines the **KeyUpdate** message allowing application traffic keys to be refreshed per protocol procedure without executing a fresh full handshake. Each update must follow protocol state and sequence numbers. Products may enforce varying key-update thresholds/strategies.

Do not confuse **KeyUpdate** with issuing a new certificate, rotating the ECDHE shared secret, or initiating a new TLS session. In operational management, distinguish **certificate rotation**, **handshake key material lifecycle**, **resumption session tickets**, and **record key updates**.

## 6. Forward Secrecy and the Significance of Ephemeral Keys

**Forward secrecy** in an ephemeral (EC)DHE TLS model means: if the server's **long-term certificate signing key** is compromised later, an adversary who saved network captures from past sessions **cannot automatically** compute those sessions' ECDHE secrets and decrypt application data, provided ephemeral/session secrets were not exposed and cryptographic assumptions still hold.

Example:

~~~text
Day 1:
  Client/server execute a fresh ECDHE exchange.
  Server signs the handshake using its certificate key.
  Both sides use derived AEAD keys for the session.

Day 30:
  The server's certificate signing key is stolen.

Conclusion:
  From the long-term signing key and Day 1 PCAP alone,
  one cannot derive the AEAD keys of the past session that used secure ECDHE.
~~~

**Limitations of this conclusion:**

- If an attacker already captured **traffic secrets, ephemeral private keys, or plaintext** from an endpoint while the session was active, forward secrecy cannot protect that data.
- Compromise of the current long-term signing key still poses a **risk of future server impersonation** until the certificate/key is revoked/replaced and clients validate properly.
- If a **PSK-only** mode without (EC)DHE is used for a session, forward secrecy properties against PSK compromise differ from full (EC)DHE; examine the exact TLS 1.3 mode.
- If recording and decrypting with **SSLKEYLOGFILE/traffic secrets in a lab**, that is actively supplying session keys for analysis, not proving the protocol lacks security.
- Forward secrecy does not equal **post-compromise security** in all scenarios or prevent a compromised endpoint from reading data.

### 6.1. Legacy RSA Key Transport Is Not Like ECDHE

In certain **legacy TLS 1.2** modes, the client generated a premaster secret and encrypted it to the server's RSA public key; the server used its RSA private key to decrypt it. If an attacker captured the PCAP and later obtained the **matching RSA private key**, recovering secrets of prior sessions in that mode becomes possible.

**TLS 1.3 eliminated RSA key transport**, leaving no mechanism to use an RSA certificate public key to transport a premaster secret that way. **RSA signatures** can still exist as a server authentication method, completely distinct from RSA key transport.

## 7. TLS 1.2 vs. TLS 1.3: Role-Accurate Comparison Table

| Aspect | TLS 1.2 (depends on cipher suite/mode) | TLS 1.3 |
|---|---|---|
| Key agreement | Could use legacy RSA key transport or (EC)DHE | (EC)DHE and/or PSK per allowed mode; no RSA key transport |
| Record encryption | Historical options include CBC and AEAD; must choose securely | TLS 1.3 AEAD cipher suites |
| Server cert protection in handshake | Server certificate in typical full handshake sent before record encryption | Server certificate inside encrypted handshake messages after ServerHello |
| Forward secrecy | Depends on key exchange; ECDHE/DHE provide it, legacy RSA key transport does not | Full (EC)DHE supports it; evaluate PSK/0-RTT separately |
| Cipher suite naming | Typically includes key exchange/auth + cipher + hash | Primarily AEAD + hash; key exchange/signature chosen separately |
| Handshake complexity | Many legacy choices and misconfiguration risks | Removes many old algorithms/modes |
| Resumption | Session IDs/tickets per TLS 1.2 mechanism | PSK-based resumption, combinable with (EC)DHE |
| 0-RTT | Not per TLS 1.3 0-RTT model | Optional, carries replay risk requiring mitigation |

Examples of TLS 1.2 names:

~~~text
TLS_ECDHE_RSA_WITH_AES_128_GCM_SHA256
  ECDHE: session secret agreement
  RSA:   server authentication via matching signature
  AES_128_GCM: AEAD protecting data
  SHA256: hash/PRF component per suite

TLS_RSA_WITH_AES_128_GCM_SHA256   # Legacy key transport example
  RSA:   RSA key transport, lacks ECDHE-style forward secrecy

TLS_AES_128_GCM_SHA256           # TLS 1.3
  Does not state ECDHE group or certificate signature algorithm
~~~

When inspecting a server, do not record only `Cipher : AES256`. Record **TLS version, negotiated suite, key exchange group, signature algorithm, certificate validation, and session resumption usage** within what your tools can observe.

## 8. Digital Certificates and the PKI Trust Chain

An X.509 certificate normally contains a public key, subject identity/attributes, and a signature from a CA or authorized issuer. When a client connects to `api.corp.example.test`, verification must occur in the context of **the actual target name the user/application intends to reach**.

### 8.1. Client-Side Verification Steps

1. Build and verify the **certificate chain** up to an allowed trust anchor in the client's trust store.
2. Check **validity period**, signatures, CA/basic constraints, policies, and accepted algorithms.
3. Match hostname/IP against **Subject Alternative Name (SAN)** and corresponding identifier rules; never ignore mismatches just because CN looks close.
4. Verify **Extended Key Usage (EKU)**, key usage, and role requirements if mandated by profile.
5. Apply revocation/OCSP/CRL or equivalent policies per platform/threat model, understanding online/offline limitations.
6. Verify **CertificateVerify/Finished** and handshake steps to authenticate the peer and session keys.

Depending on the platform, some validation details are handled by the OS/browser/TLS library. **Never use “verify=false” or trust-all-certificates** as a long-term workaround.

### 8.2. Two Certificates Can Both Use AES-GCM Yet Differ in Trust

Suppose server A has a trusted certificate chain and SAN matching `api.corp.example.test`; server B uses a self-signed certificate untrusted by the client yet also proposes `TLS_AES_128_GCM_SHA256`.

- **AEAD encryption capability** does not answer which server the client is talking to.
- If the client **skips certificate validation**, it can complete a cryptographically sound encrypted session with the **wrong peer**.
- In enterprise networks, a private CA can serve as a valid trust anchor **when intentionally installed and governed**, which does not mean all self-signed certificates should be accepted.

### 8.3. Public-Key Pinning, CA Rotation, and mTLS

In tightly controlled endpoint systems, clients may enforce extra bindings to public keys or CAs via governed mechanisms. **Arbitrary pinning** can cause outages during rotation, so clear backup/rotation strategies are mandatory.

With **mutual TLS (mTLS)**, besides presenting/proving its own certificate, the server requires the client to prove identity via a client certificate/private key. mTLS is helpful in internal networks/service meshes/workload APIs, yet:

- Client certificate identity must map to specific **roles/authorizations**.
- Device loss or private key compromise requires revocation, rotation, and session handling.
- mTLS at a proxy only authenticates the connection **between client and proxy**, not proving the backend directly verified the client certificate.
- Applications must still check resource access rights and tenant boundaries.

## 9. TLS Record Layer: What Is Actually Encrypted?

In typical TLS-over-TCP, once traffic keys exist, application data is placed into **TLS records** and protected with AEAD. TLS 1.3 also encrypts applicable handshake messages after ServerHello. Metadata serving routing/protocols outside the TLS layer is not automatically encrypted.

~~~mermaid
flowchart LR
    P["Plaintext HTTP request/response at endpoint"] --> T["TLS record protection"]
    K["Application traffic key + IV, sequence number"] --> T
    T --> C["Ciphertext + authentication tag"]
    C --> N["TCP/IP packets traversing network"]
    N --> V["TLS peer verify + decrypt"]
    V --> A["Application receives authenticated plaintext"]
~~~

### 9.1. What Does AEAD Protect?

- **Encrypted data:** application data and handshake messages falling in the encrypted stage per TLS version.
- **Authenticated but unencrypted data:** certain record headers/metadata as defined by AAD and the protocol.
- **Outside the TLS payload:** outer IP headers, TCP/UDP ports, some hostname/ALPN/ClientHello metadata depending on version and ECH, plus packet sizes and transmission timing.

TLS is not a network VPN: it normally protects an application/transport channel between **two TLS endpoints**, not encrypting every packet leaving a host. HTTPS also does not automatically conceal DNS queries made prior to connection setup.

### 9.2. Sequence Numbers and Replay

In TLS 1.3-over-TCP, record sequence numbers help construct nonces and validate record stream order within the right state. The AEAD tag detects ciphertext tampering; the protocol/transport and session state handle accepting messages arriving in proper order.

Do not conclude “because TLS has AEAD, every application-level replay is prevented”: a business HTTP request sent **again within a valid session** by a user or attacker can still be processed by the server if proper idempotency/authorization controls are missing. **0-RTT** carries its own distinct risk described below.

### 9.3. TLS Termination Is a Trust Boundary

When a browser accesses a website via a CDN/WAF/reverse proxy:

~~~mermaid
flowchart LR
    B["Browser"] -->|"TLS session A"| E["CDN / WAF / LB: terminates TLS"]
    E -->|"TLS session B or internal path per policy"| O["Origin"]
    O -->|"Service mesh mTLS when designed"| S["Backend service"]
    E -.->|"Plaintext at termination point"| P["WAF/policy/logging"]
~~~

When TLS terminates at the edge, **plaintext can be processed at the edge**. If the edge opens another TLS connection to the origin, that is **a fresh session with different keys and certificates**; it is not one continuous encrypted channel from browser to backend. Therefore:

- Evaluate **who holds certificate keys, where TLS terminates, private-key permissions, and auditing**.
- Verify **edge → origin** has proper encryption/authentication, validating certificates and peer identity—not just “HTTPS is on.”
- Restrict direct origin access/bypass; firewalls/private links and authorization remain necessary.
- Treat client IPs, headers like `X-Forwarded-For`, or identity assertions carefully; trust them only from authenticated/authorized proxies.
- Limit logs containing sensitive payloads/tokens at decryption points, since in-transit TLS protection **does not protect plaintext stored in logs**.

## 10. TLS 1.3 Session Resumption and 0-RTT

### 10.1. Why Does PSK Exist?

To cut handshake overhead on reconnects, TLS 1.3 supports **pre-shared keys (PSK)** derived from prior session state/secrets or provisioned out-of-band in appropriate models. In resumption, both parties use the PSK to authenticate/initialize the key schedule per TLS rules.

Two modes to distinguish:

- **PSK with (EC)DHE:** combines PSK with ephemeral key agreement, providing forward secrecy for corresponding handshake/application data per the threat model.
- **PSK-only:** no fresh (EC)DHE contribution; security properties upon PSK exposure differ from modes with ephemeral key exchange.

Server certificates may **not be resent in every resumption handshake**. Hence observing a resumed connection without a certificate **does not mean TLS skipped authentication**; check the PSK/ticket mechanism and previously established trust source.

### 10.2. 0-RTT Early Data and Replay

TLS 1.3 can support **0-RTT early data** on resumed sessions, letting clients send application data early using keys derived from PSK info before a new handshake completes. This lowers latency yet incurs **replay risk**; early data lacks forward secrecy from a fresh (EC)DHE exchange.

Do not allow sensitive, **non-idempotent** actions (e.g., creating payments, transferring funds, changing passwords, sending emails) over 0-RTT without proper server/edge replay analysis and controls. Common safe practice is **rejecting 0-RTT on those endpoints**, or permitting only operations with sound anti-replay/idempotency designs.

Do not confuse TLS 0-RTT with an ordinary retried HTTP request: both need application protection, yet their security characteristics and handshake states differ.

### 10.3. Session Tickets Are Security Assets Too

Ticket protection/encryption keys, PSK lifecycles, session lifetimes, and revocation policies impact resumption. Operations teams must control secret access, rotation, backups, and key distribution across gateway clusters. **Protecting certificate private keys while leaking session ticket keys creates another risk** that must be assessed.

## 11. TLS, VPN, DNS, IDS/IPS, and Wi-Fi: Related Topics, Different Layers

| Layer / Technology | Path Protected | Relationship to Symmetric/Asymmetric TLS |
|---|---|---|
| **HTTPS / API TLS** | Client ↔ TLS endpoint (website/proxy/origin) | TLS typically uses ECDHE/signatures for setup/auth, AEAD for record protection |
| **mTLS service mesh** | Proxy/workload ↔ other proxy/workload | Mutual certificates and per-connection traffic keys |
| **IPsec VPN** | IP packets across tunnel per policy | Uses IPsec/IKE's own crypto/key exchange; not TLS records |
| **TLS-based remote-access VPN** | VPN path defined by product | May use TLS as a component while routes/ACLs are managed separately |
| **WPA2/WPA3 Wi-Fi** | STA ↔ AP over wireless link | Separate WLAN security mechanism; EAP-TLS may be used for Enterprise auth |
| **DNS over TLS (DoT)** | Client resolver ↔ DNS server over TLS | Protects DNS channel to endpoint; doesn't guarantee resolver answers are truthful |
| **DNS over HTTPS (DoH)** | DNS over HTTPS/TLS | Protects transport to resolver; doesn't block DNS phishing or malicious resolvers |
| **IDS/IPS** | Observes/blocks at sensor placement | May not see HTTP body when traffic is encrypted without decryption access |
| **WAF / CDN / LB** | TLS termination/proxy and HTTP defense | Can inspect plaintext at authorized point, creating a new trust boundary |

### 11.1. Where Does Encryption Make IDS/IPS “Blind”?

If an IDS sits before TLS termination, the sensor usually sees **connection metadata, partial handshake data, and ciphertext**, unable to read encrypted HTTP URIs, headers, and bodies. Detecting L7 attacks requires telemetry from **WAFs, reverse proxies, apps, or endpoints**, or an authorized decryption architecture with strict key governance and privacy controls.

Never conclude “HTTPS means traffic is benign.” A client authenticating to a malicious endpoint can also exchange data over valid encrypted TLS; encryption protects the channel to a **verified peer**, without guaranteeing the peer is business-trustworthy.

### 11.2. TLS 1.3 with QUIC/HTTP/3

QUIC uses TLS 1.3 for handshaking and key derivation yet performs **packet protection** within QUIC, rather than transmitting the standard TLS-over-TCP record layer. When testing an HTTP/3-enabled site, distinguish TCP/TLS from UDP/QUIC; findings from `openssl s_client` against a TCP port **do not automatically verify QUIC configuration**.

## 12. Threat Modeling for TLS: Critical Pitfalls

| ID | Risk | Common Misconception | Mitigation |
|---|---|---|---|
| T01 | **Skipping certificate verification** | Having AES-GCM means the server is authenticated | Enable chain/SAN/hostname validation and manage trust stores |
| T02 | **Leaked certificate private key** | PFS makes key compromise harmless | Rotate/revoke keys, restrict private key permissions, protect future connections |
| T03 | **Using legacy RSA key transport** | Any RSA cert means forward secrecy | Disallow legacy key transport; prefer TLS 1.3/(EC)DHE |
| T04 | **Allowing outdated versions/algorithms** | “TLS enabled” is enough | Configure versions/ciphers per current policy, test client compatibility |
| T05 | **Accepting any CA or wrong hostname** | Expired cert? Disable validation temporarily | Fix certificate/PKI properly; never use insecure bypass |
| T06 | **TLS terminates at edge then uses unguarded HTTP** | Internet HTTPS means backend is safe too | Re-encryption/mTLS/private networks, network ACLs, and auditing |
| T07 | **Exposing key logs / traffic secrets** | They are harmless debug logs | Ban capture outside labs, protect diagnostic artifacts |
| T08 | **Broken nonces or record state** | Custom AEAD implementation can replace TLS libraries | Use standard TLS libraries, apply security updates, run operational tests |
| T09 | **0-RTT replay** | Early data is encrypted so all POSTs are safe | Block 0-RTT on sensitive operations or design anti-replay |
| T10 | **Leaked PSK/ticket keys** | Only certificate private keys need protection | Govern PSK/session ticket keys, lifecycles, and HA |
| T11 | **Lost auth behind mTLS proxy** | Backend automatically knows client cert | Authenticate proxy-backend link, identity binding, and AuthZ |
| T12 | **TLS/QUIC config drift** | Checking TCP 443 covers HTTP/3 too | Test TCP/TLS and QUIC independently |
| T13 | **Sensitive info in logs post-decryption** | TLS protects logs at WAF/proxy too | Redaction, access controls, retention, and auditing |
| T14 | **No encryption post-termination** | Services in the same VPC are inherently trustworthy | Segmentation, mTLS where appropriate, peer identity checks |
| T15 | **Unclear revocation checking** | An unexpired cert cannot be revoked | Define PKI revocation/rotation and validation failure handling |
| T16 | **Confusing cipher suite with auth** | `TLS_AES_256_GCM_SHA384` proves ECDSA is used | Record key exchange, signature, chain/hostname, and app AuthZ |

## 13. Safe Observation with OpenSSL

The lab goal is **reading status/certificates of a TLS service you manage**, not harvesting secrets or packets of other systems. The examples below use `127.0.0.1:8443` as a hypothetical service: the host needs a **real running lab TLS server**, a certificate with SAN `tls-lab.example.test`, and a valid trust chain under a lab CA.

### 13.1. Checking OpenSSL Version and Local Capabilities

~~~bash
# Read-only version and build information of the tool.
openssl version -a

# List TLS 1.3 cipher suites supported/allowed by the current OpenSSL build.
# Flag compatibility depends on OpenSSL version.
openssl ciphers -s -tls1_3
~~~

**A local cipher list does not prove which cipher a server will pick.** It describes the testing client's library/config capabilities, not a live TLS handshake against the target.

### 13.2. Checking a Lab TLS Server with Hostname Verification

~~~bash
# Connect only to a TLS service you own or are authorized to test.
# /path/to/lab-root-ca.pem must be a properly prepared trust anchor.
openssl s_client \
  -connect 127.0.0.1:8443 \
  -servername tls-lab.example.test \
  -tls1_3 \
  -verify_hostname tls-lab.example.test \
  -verify_return_error \
  -CAfile /path/to/lab-root-ca.pem \
  -brief
~~~

On Windows/PowerShell, shell line-continuation syntax differs from Bash's `\`; you can put arguments on **one line**. `-servername` sends SNI, `-verify_hostname` checks the target name, and `-verify_return_error` exits on validation failure. `-CAfile` here uses only an **intentionally prepared trusted lab CA**; never grab an arbitrary file from the server and treat it as a trust anchor.

If OpenSSL reports certificate verification failed, do not fix it by dropping `-verify_return_error` to force “PASS.” Inspect the chain, SAN, expiry, proper CA, and system clock. Some OpenSSL versions/builds may lack all flags shown; check `openssl s_client -help` and tool docs in your authorized environment.

### 13.3. Reading Public Certificate Information

~~~bash
# Read only an existing lab certificate; do not open private keys.
openssl x509 -in /path/to/server-certificate.pem -noout -text
~~~

Inspect **Subject Alternative Name, Subject/Issuer, Validity, Public Key Algorithm, Signature Algorithm, Basic Constraints, and Key Usage/EKU** if present. A certificate showing RSA does not prove the TLS session uses RSA key transport; you need **negotiated handshake info** to identify the key exchange.

### 13.4. Interpreting Results Without Over-Inferring

**Hypothetical** output example, not from a live server:

~~~text
Protocol version: TLSv1.3
Ciphersuite: TLS_AES_128_GCM_SHA256
Peer certificate: CN = tls-lab.example.test
Hash used: SHA256
Signature type: RSA-PSS
Server Temp Key: X25519, 253 bits
Verification: OK
~~~

Implications:

- `TLSv1.3`: negotiated protocol version.
- `TLS_AES_128_GCM_SHA256`: AEAD protecting records is AES-128-GCM, associated hash is SHA-256.
- `RSA-PSS` may be the server's handshake signature, **not RSA encrypting HTTP data**.
- `X25519` is the group used for ephemeral key agreement, not the AEAD algorithm.
- `Verification: OK` is meaningful within **the scope of the trust/hostname policy configured for the tool**; it is not proof the app authorizes properly.

Exact formatting varies by OpenSSL version, server, and output flags; do not expect every line to look identical to the sample.

### 13.5. What Not to Do in the Lab

- Do not disable certificate verification just to make a connection succeed.
- Do not extract/share private keys or `SSLKEYLOGFILE` from production hosts.
- Do not test legacy cipher suites on other people's systems or alter production configs without authorization.
- Do not use Wireshark or packet captures containing customer data without permission.
- Do not use a single TCP/TLS connection test as proof for all nodes, SNI hostnames, IPv6, and QUIC.

## 14. TLS Testing Matrix by Security Property

| ID | Scenario | Expected Result | Evidence |
|---|---|---|---|
| P01 | TLS 1.3 lab server with valid cert | Handshake succeeds, AEAD negotiated, validation OK | OpenSSL client logs/cert chain |
| N01 | Accessed hostname does not match SAN | Client rejects | Per-host verify error |
| N02 | Certificate chain does not reach allowed trust anchor | Client rejects | Chain validation |
| N03 | Certificate expired/not yet valid | Client rejects per policy | Time validation |
| P02 | Server uses RSA signature certificate and ECDHE | Session still has ECDHE, AEAD protects data | Key exchange + signature + cipher fields |
| N04 | Server supports only legacy TLS mechanisms outside policy | Connection rejected or flagged non-compliant | TLS version/cipher policy logs |
| P03 | Client/server send application data over TLS 1.3 | No plaintext payload visible on passive wire capture | Lab packet capture, record info |
| N05 | Ciphertext/record tampered in controlled lab | AEAD verification fails, plaintext rejected | TLS alert/connection termination per engine |
| P04 | Resumption with (EC)DHE per profile | Mode identified accurately, not conflated with full cert handshake | Handshake/PSK mode evidence |
| N06 | 0-RTT to sensitive state-changing endpoint | Early data rejected or approved anti-replay/idempotency enforced | Edge/server policy and app logs |
| P05 | Valid mTLS client | Server authenticates client identity and app checks permissions | mTLS logs + application AuthZ |
| N07 | mTLS client lacking cert/unauthorized | Denied access per design | Handshake/app auth decision |
| P06 | Browser → WAF → origin with re-encryption | Both TLS connections authenticated per policy | Edge/origin peer validation, network policy |
| N08 | Direct public origin bypass | Blocked by firewall/identity policy | Ingress rule/action, app logs |
| P07 | HTTP/3/QUIC when supported | Dedicated QUIC/TLS 1.3 testing performed | QUIC-capable client/server telemetry |
| P08 | Certificate rotation during change window | New/open-session clients handled cleanly, no unexpected downtime | PKI, SLO, handshake failure stats |
| N09 | Legacy client/disallowed cipher | No unauthorized downgrade against policy | Config, TLS alerts, and test results |

**TLS security cannot be verified by a single “encryption strength” field.** A sound test suite covers **right peer, right keys, right policy, right TLS termination points, and right application permissions**, plus operational readiness.

## 15. Deploying Transport Security in the Enterprise

### Step 1 — Map TLS Endpoints and Trust Boundaries

Diagram the **client → DNS → edge/CDN/WAF → load balancer → origin → service mesh/backend** flow. At each hop document where TLS starts/terminates, certificate identity, who controls private keys, how client/server verify each other, and where plaintext appears.

### Step 2 — Choose Protocols and Algorithms per Policy

Prefer TLS 1.3 where feasible, allow TLS 1.2 with secure settings when compatibility requires it, and restrict legacy versions/modes outside policy. Ensure components support **(EC)DHE when forward secrecy is required** and proper AEAD, never picking cipher suites by guessing from a single algorithm name.

### Step 3 — Design PKI and Certificate Lifecycle

Establish appropriate client trust anchors, manage SAN/hostnames, key usage, private key permissions, lifetimes, rotation, revocation, and rollbacks. Protect certificate private keys and session ticket keys using least privilege or HSM/KMS where suited to the architecture.

### Step 4 — Enforce Verification at Every Hop

Browsers verify the edge certificate; the edge verifies the origin certificate when acting as a TLS client; service meshes verify workload identities when using mTLS. Do not trust client-supplied identity headers without an authenticated upstream proxy.

### Step 5 — Canary Testing and Failure Paths

Test wrong chains/SANs, expired certificates, untrusted peers, out-of-policy ciphers/versions, certificate swaps, QUIC separately from TCP, post-termination services, CA/OCSP/network outages, and legacy clients. Never disrupt production traffic outside change control.

### Step 6 — Monitoring and Incident Response

Monitor TLS versions, cipher suites, handshake failures, validation errors, cert expirations, mTLS authorization failures, session resumption metrics, and security logs. Upon private key compromise, trigger **key revocation/replacement, impact investigation, and log review**; never assume PFS eliminates the entire incident.

### Step 7 — Re-Review on Architecture Changes

CDNs, service meshes, HTTP/3, new IPs/hostnames, new cloud regions, or VPN changes can introduce new TLS termination points. Certificate automation needs owners, tests, and audits rather than setting `auto-renew=true` and ignoring failures.

## 16. Scenario Exercise: RSA Certificate Yet TLS 1.3 Uses AES-GCM

**Hypothetical context:** an enterprise runs an API at `api.corp.example.test` behind a WAF. Test output for an HTTPS connection to the edge:

~~~text
TLS version:           TLS 1.3
Cipher suite:          TLS_AES_128_GCM_SHA256
Server signature:      RSA-PSS
Ephemeral key share:   X25519
Peer certificate:      RSA public key, SAN contains api.corp.example.test
Certificate validation: OK (for the trust configuration used in this lab)
~~~

Architecture:

~~~mermaid
flowchart LR
    C["API client"] -->|"TLS A: AES-128-GCM"| W["WAF edge"]
    W -->|"TLS B: unverified policy"| O["Origin API"]
    O -->|"DB connection"| D[("Database")]
~~~

**Questions:**

1. Is RSA in the certificate encrypting the entire JSON payload? Why or why not?
2. Which three distinct jobs do X25519, RSA-PSS, and AES-128-GCM perform?
3. If the edge certificate's signing key is compromised three months later, can one conclude all previously captured TLS 1.3 PCAPs can be decrypted?
4. If the WAF terminates TLS and edge → origin uses HTTP, which boundaries expose plaintext? What extra controls are needed?
5. If the origin relies solely on an `X-Forwarded-Client-Cert` header that any client can set, what is the risk?
6. To use mTLS for partner APIs, how do you verify both client identity **and resource access rights**?
7. Why can't `openssl s_client` against TCP 443 verify that HTTP/3/QUIC is configured identically?
8. If the edge enables TLS 1.3 0-RTT for `POST /payments`, what must be assessed before turning it on?

**Solution Hints:**

- TLS 1.3 uses RSA-PSS to verify **the handshake authentication signature**, X25519 for ECDHE to create the shared secret, and AES-GCM to protect records. A TLS 1.3 cipher suite does not directly reveal the signing key type or group.
- For sessions that used secure ECDHE without leaking ephemeral/session secrets, compromising **only** the certificate signing key later is insufficient to decrypt past sessions. Still, rotate/revoke the key immediately to prevent future impersonation.
- The WAF sees plaintext at termination; restrict WAF/log access, enforce encryption and **origin certificate validation** from edge → origin, and block direct-origin bypass.
- Identity headers are trustworthy only when **generated/overwritten by an authenticated proxy, ingress paths are restricted, and the backend verifies source**; mTLS identity must also map to specific permissions/tenants.
- HTTP/3 uses QUIC/TLS 1.3 with a different packet protection model; test it independently. 0-RTT carries replay risks, so state-changing payment actions must be excluded or backed by sound idempotency/anti-replay designs.

## 17. Symmetric and Asymmetric Cryptography in TLS Checklist

- [ ] Distinguish **data encryption (AEAD)**, **key agreement ((EC)DHE)**, and **authentication (signatures/certificates)**.
- [ ] Understand TLS 1.3 never uses RSA key transport, even when the server certificate holds an RSA public key.
- [ ] Read TLS 1.3 cipher suite names accurately: AEAD + hash, without inferring ECDHE group or signing algorithm.
- [ ] Explain why traffic keys derive from shared secrets/HKDF rather than using raw ECDHE output directly as an AES key.
- [ ] Know that client and server hold separate traffic keys/IVs/sequence states across handshake and application stages.
- [ ] Use standard TLS libraries; never roll custom nonces, AEAD compositions, or certificate validation.
- [ ] Never reuse nonces under the same key; never log or share production key logs or session secrets.
- [ ] Clients verify chain, SAN/hostname, validity, trust anchor, and revocation/EKU policies when needed.
- [ ] Understand ephemeral (EC)DHE forward secrecy and limitations regarding PSK-only, leaked session keys, and future compromises.
- [ ] Control 0-RTT early data, excluding non-idempotent operations lacking proper replay defense.
- [ ] mTLS must pair client identity with application authorization, not just “client has a cert.”
- [ ] Pinpoint all TLS termination points at CDNs/WAFs/LBs, VPN gateways, service meshes, and inter-hop paths.
- [ ] Evaluate proxy-to-origin re-encryption/verification and restrict backend bypass routes.
- [ ] IDS/IPS/WAF rely on appropriate telemetry sources when TLS traffic is not decrypted at the sensor.
- [ ] DNS/SNI/IP/traffic timing and certain metadata may still leak; do not treat HTTPS as full anonymity.
- [ ] Test TCP/TLS and HTTP/3/QUIC independently, plus IPv4/IPv6 where applicable.
- [ ] Maintain procedures for certificate private keys, ticket keys, rotation, expiration, revocation, and incident response.
- [ ] Include positive/negative tests for wrong certs, untrusted peers, deprecated versions, and policy drift.
- [ ] Logs/packet captures comply with privacy, retention, and authorization rules.

**Remember:** **TLS does not rely on a single cryptographic algorithm to do everything.** In TLS 1.3, **(EC)DHE establishes session secrets**, **signatures and PKI prove identity**, **HKDF derives and separates keys**, while **symmetric AEAD protects data**. Practical security is achieved only when these steps are properly implemented, **peers are properly verified, TLS termination is governed, and application authorization never assumes an encrypted connection equals trusted access**.
