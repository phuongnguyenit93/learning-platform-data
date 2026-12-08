# TLS: Handshake, Peer Authentication, and Application Data Protection

When a browser sends a password or payment details to a server, the data traverses many network components outside the application's direct control. If data travels in plaintext, anyone able to observe or tamper with traffic can read contents, alter messages, or impersonate the server. **TLS (Transport Layer Security)** establishes an encrypted and authenticated channel between two connection endpoints to mitigate those risks.

TLS is used in HTTPS, APIs, email, databases, TLS-based VPNs, and many other application protocols. It provides a handshake for both parties to agree on algorithms and session keys, authenticates identities with certificates when configured, and protects application data with authenticated encryption. Understanding TLS explains why a connection can be encrypted yet fail authentication, why a valid certificate does not mean a user is logged in, and why TLS misconfiguration can undermine both security and system reliability.

## 1. What Does TLS Protect?

TLS is designed to protect data over a connection between established channel endpoints. Three core properties are:

- **Confidentiality:** network observers cannot read application data without session keys.
- **Integrity:** in-transit modifications to data are detected.
- **Peer authentication:** each party can verify the peer's identity according to configured mechanisms. In typical HTTPS, the client authenticates the server; client certificate authentication is optional.

TLS does not authenticate application users by itself. A server certificate binds a public key to a domain name and a trust chain accepted by the client; the `CertificateVerify` signature during the handshake proves the remote endpoint holds the corresponding private key. The application still needs login, authorization, and per-resource permission checks.

TLS also does not hide all communication metadata. IP addresses, ports, timing, packet sizes, and traffic cadence generally remain observable. Server hostnames can appear in ClientHello SNI unless a protection mechanism such as Encrypted ClientHello is used. TLS protects channel contents; it does not ensure endpoint servers cannot be compromised, does not stop applications from logging sensitive data, and does not validate business semantics.

## 2. TLS's Position in the Network Stack

TLS sits between the application protocol and transport. With HTTPS, HTTP runs inside TLS; TLS typically runs over TCP. TLS 1.3 also serves as the cryptographic foundation for QUIC, though QUIC integrates the TLS handshake into its own transport protocol rather than layering the TLS record layer directly over TCP.

```mermaid
flowchart TD
    A[Application: HTTP, APIs, database protocols] --> B[TLS: handshake, session keys, records]
    B --> C[TCP: reliable byte stream]
    C --> D[IP and network]
    D --> E[Physical or wireless link]
```

The sending application passes plaintext to the TLS library. The library packages data into TLS records, encrypts and authenticates each record, and passes protected bytes down to TCP. On the receiving side, TLS verifies record authenticity, decrypts, and delivers plaintext back to the application.

Trust boundaries typically end where TLS is decrypted. If a load balancer or reverse proxy terminates TLS, traffic from the proxy to backend servers requires separate protection if the internal network does not lie within the same trust boundary. Encrypting from browser to proxy does not automatically protect the hop from proxy to application service.

## 3. Cryptographic Components Inside TLS

TLS combines multiple cryptographic mechanisms because each solves a different part of the problem:

| Component | Role in TLS |
|---|---|
| Public-key cryptography | Proves private key possession via digital signatures; certificates publish verified keys |
| (EC)DHE key exchange | Enables both parties to establish a shared secret over a public channel without transmitting that secret directly |
| Cryptographic hash function | Produces handshake transcript digests and serves as input for key derivation |
| HKDF | Derives multiple independent keys from the shared secret and handshake context |
| AEAD | Encrypts data and authenticates both content and associated data in one operation |
| X.509 certificates and PKI | Binds public keys to identities like DNS names via issuer signatures |

TLS 1.3 typically uses Elliptic Curve Diffie-Hellman Ephemeral (ECDHE) or finite-field DHE for key exchange, HKDF for key derivation, and AEAD algorithms such as AES-GCM or ChaCha20-Poly1305 to protect data. Digital signatures such as RSA-PSS or ECDSA authenticate the handshake; specific signature algorithms are negotiated separately.

Never confuse **key exchange** with **authentication**. ECDHE produces a shared secret yet does not by itself prove who the peer is. Signatures using the certificate's private key authenticate the server in a certificate-authenticated TLS handshake. Both functions combine to defeat an intermediary establishing two separate keys with the two endpoints.

## 4. The TLS 1.3 Handshake

The handshake is the phase where both sides negotiate parameters, establish keys, and authenticate peers before transmitting normal application data. TLS 1.3 streamlined the handshake compared to legacy versions and encrypts most handshake messages after ServerHello.

```mermaid
sequenceDiagram
    participant C as Client
    participant S as Server
    C->>S: ClientHello (versions, cipher suites, SNI, ALPN, key share)
    S->>C: ServerHello (selection and key share)
    Note over C,S: Both derive handshake traffic keys
    S->>C: EncryptedExtensions
    S->>C: Certificate (if using certificate auth)
    S->>C: CertificateVerify (if using certificate auth)
    S->>C: Finished
    Note over C,S: Client verifies certificate chain, signature, and Finished
    C->>S: Finished
    Note over C,S: Channel ready for application data
    C->>S: Application Data (encrypted and authenticated)
    S->>C: Application Data (encrypted and authenticated)
```

The diagram depicts a full TLS 1.3 handshake with certificate-based server authentication and no client authentication. Certain messages may appear or be omitted depending on configuration, such as `CertificateRequest` when the server requests a client certificate. A `NewSessionTicket` message may follow handshake completion to support future session resumption.

### 4.1. ClientHello

The client sends `ClientHello` to advertise its capabilities and parameters. Important fields or extensions include:

- `supported_versions`: TLS versions supported by the client.
- `cipher_suites`: supported cipher suites.
- `supported_groups` and `key_share`: key exchange groups and ephemeral public values offered by the client.
- `signature_algorithms`: signature algorithms the client can verify.
- `server_name` (SNI): hostname the client intends to reach, helping the server pick the right certificate and config when sharing an IP address.
- `application_layer_protocol_negotiation` (ALPN): application protocols supported by the client, such as HTTP/2 or HTTP/1.1.

`ClientHello` is sent before both sides have session keys. Consequently, in standard TLS 1.3, `ClientHello` contents are unencrypted. Traditional SNI is therefore visible on the wire unless ECH is used.

### 4.2. ServerHello and Handshake Key Derivation

The server selects a compatible version, cipher suite, group, and key share, then replies with `ServerHello`. With ECDHE/DHE key exchange, each side combines its ephemeral private key with the peer's public value to compute the same shared secret. Ephemeral private keys are never sent over the network.

The shared secret is not used directly as a record encryption key. TLS 1.3 feeds the secret and handshake transcript through HKDF to derive separate secrets and traffic keys per direction and stage. Key separation prevents reusing a single key across multiple purposes.

After `ServerHello`, both sides have enough input to derive handshake traffic keys. Thus, subsequent messages in the server flight, including the certificate and verification signature, are protected by handshake keys.

### 4.3. EncryptedExtensions and Server Certificate

`EncryptedExtensions` carries server-selected extensions, such as the ALPN-negotiated application protocol. When using certificate authentication, the server sends `Certificate` containing the certificate chain needed by the client.

The client must validate the certificate before trusting the server's identity. Checks typically include:

1. A signature chain reaching a trust anchor present in the client's trust store.
2. Certificates are within their validity window and permit the appropriate usage.
3. The requested hostname matches a Subject Alternative Name (SAN) in the certificate.
4. Algorithms, key sizes, and signatures satisfy security policies.
5. Revocation policies or certificate status are checked per configuration and deployment environment.

A server certificate for a DNS name must list that name in SAN. If connecting via IP address, the certificate needs a matching IP SAN. Presence of a name in a legacy Common Name must not substitute for modern SAN verification.

### 4.4. CertificateVerify and Finished

`CertificateVerify` is a digital signature created with the private key corresponding to the certificate. The signature covers the TLS 1.3 context and handshake transcript. The client verifies it with the public key in the certificate. This proves the peer possesses the private key and binds that key to the active handshake session.

`Finished` contains an authentication value derived from handshake keys and the transcript. The receiver verifies it to confirm handshake messages were not altered and that the sender holds the required secret. Only after verifying these steps does the client consider the server authenticated and complete channel setup.

### 4.5. Client Completes the Handshake

When client authentication is required, the server sends `CertificateRequest` in its flight. The client can respond with `Certificate` and `CertificateVerify` to prove possession of its client certificate's private key. If client certificates are not requested or used, the client omits those messages and sends `Finished`.

Once both sides validate `Finished`, the handshake is complete. Normal application data can now flow under application traffic keys. The server may send session tickets for the client to use in subsequent session resumptions.

## 5. Server Authentication with Digital Certificates

### 5.1. X.509 Certificates and Trust Chains

An X.509 certificate contains a public key, identity, validity period, issuer info, permitted uses, and the CA's digital signature. The PKI model typically forms a chain:

```mermaid
flowchart TD
    R[Root CA: trust anchor in trust store]
    I[Intermediate CA]
    L[Leaf certificate: api.example.com]
    R -->|signs| I
    I -->|signs| L
    C[Client] -->|builds and validates chain| R
    C -->|verifies SAN and validity| L
```

The server typically sends the leaf certificate and required intermediates. Root CAs are normally pre-installed in the OS, browser, or application trust store, so servers generally do not need to send the root. The client verifies signatures up the chain to a trust anchor it trusts.

A mathematically valid signature does not guarantee acceptance. The client must still check names, validity periods, permitted usage, algorithm policies, and other constraints. Self-signed certificates can be used in test environments or private PKIs when trust anchors are explicitly installed; they are not automatically trusted by the public.

### 5.2. SNI, SAN, and ALPN

SNI lets a server hosting multiple domains on one IP address know which name was requested before sending a certificate. SNI is a client-declared name, not proof of identity. Identity proof comes from verifying the certificate and handshake signature.

SAN specifies the names or addresses for which a certificate is valid. Clients must match the target identity against SAN per proper matching rules. If an application connects to `api.example.com` while the certificate only lists `www.example.com`, the handshake must fail identity verification even if the certificate is unexpired and signed by a trusted CA.

ALPN negotiates the application protocol during the TLS handshake. For example, a client may offer `h2` and `http/1.1`; both sides pick a common protocol. ALPN does not replace certificate validation and does not encrypt data independently of TLS.

### 5.3. Certificate Revocation

Certificates may need revocation before expiration if private keys leak, domain ownership changes, or a CA detects misissuance. PKI can use Certificate Revocation Lists (CRLs), Online Certificate Status Protocol (OCSP), or OCSP stapling to convey revocation status.

In practice, revocation handling differs across browsers, OSes, and libraries. Some environments perform online checks, caching, or soft-fail when status services are unreachable. Thus, certificate operations must combine private key protection, automated renewal, expiry monitoring, revocation procedures, and trust store audits.

## 6. Mutual Authentication with mTLS

In typical HTTPS, the client authenticates the server via certificates, while users or client services authenticate at the application layer using passwords, tokens, or other mechanisms. **Mutual TLS (mTLS)** requires both server and client to present certificates to authenticate identities at the TLS layer.

mTLS is common in service-to-service communication, internal APIs, administrative systems, and zero-trust environments. The server sends `CertificateRequest`; the client replies with its certificate and `CertificateVerify`. The server validates the client certificate chain, intended purpose, and identity against its own policies.

For example, a payment service may only accept connections from an invoicing service holding a certificate issued by an internal CA. Even after TLS authenticates the client certificate, the application still maps certificate identity to business permissions: a certificate may identify a workload without automatically granting access to every API.

| Criterion | Server-Authenticated TLS | mTLS |
|---|---|---|
| Client verifies server | Yes | Yes |
| Server verifies client via certificate | Not required | Yes |
| How client is identified | Usually at application layer | Client certificate, often mapped to workload identity |
| Operations | Manage server certs and client trust store | Also manage issuance, rotation, revocation, and trust policies for client certs |

mTLS does not eliminate the need for authorization. If a client certificate is copied or over-privileged, an attacker can abuse that identity until the certificate or key is revoked and access is blocked.

## 7. Protecting Application Data with TLS Records

After the handshake, TLS splits the data stream into records. Each record carries a content type, length, and payload protected by the appropriate traffic key. In TLS 1.3, application data is encrypted using an AEAD algorithm.

AEAD simultaneously performs two jobs:

- Encrypts plaintext so anyone without the key cannot read contents.
- Produces an authentication tag to detect tampered data or associated metadata.

TLS uses an implicit record sequence number combined with the traffic key's IV to construct the AEAD nonce. The receiver tracks matching state and verifies the tag before accepting plaintext. When verification fails, the record must not be delivered to the application as valid data.

The TLS record layer also manages record sizing and key updates. In TLS 1.3, `KeyUpdate` allows either side to rotate application traffic keys without a full re-handshake. New keys are derived from the current secret per protocol rules.

Because TLS runs over TCP, TCP handles ordering and retransmission of lost bytes. TLS does not replace TCP's reliable delivery. Over QUIC, TLS 1.3 supplies the handshake and encryption keys, while QUIC handles transport, packet numbering, and packet loss using its own mechanisms.

## 8. Versions, Cipher Suites, and Forward Secrecy

### 8.1. TLS 1.2 and TLS 1.3

TLS 1.3 simplifies cryptographic choices, removes many legacy mechanisms, and shortens the handshake. In TLS 1.3, a cipher suite primarily specifies the AEAD algorithm and the hash function for HKDF; key exchange groups and signature algorithms are negotiated via separate extensions.

TLS 1.2 cipher suites bundle more components together, including key exchange, authentication, encryption, and hash function. When supporting TLS 1.2 for compatibility, use modern configurations based on ECDHE/DHE and AEAD, and disable obsolete options following deployment platform guidance.

TLS 1.0 and TLS 1.1 are deprecated and should not be enabled for new systems. Specific version support depends on the TLS library, OS, and client compatibility requirements.

### 8.2. Example TLS 1.3 Cipher Suites

Common TLS 1.3 cipher suites:

- `TLS_AES_128_GCM_SHA256`
- `TLS_AES_256_GCM_SHA384`
- `TLS_CHACHA20_POLY1305_SHA256`

A cipher suite name does not describe the entire handshake. For example, `TLS_AES_128_GCM_SHA256` specifies AES-128-GCM for records and SHA-256 for key derivation/transcript operations. ECDHE groups and signature algorithms remain separately negotiated.

### 8.3. Forward Secrecy

Forward secrecy ensures that future compromise of the server's long-term private key does not allow decrypting previously recorded sessions, provided ephemeral keys were erased and sessions used appropriate ephemeral key exchange. ECDHE/DHE establishes fresh session secrets for every handshake.

TLS 1.3 removed static RSA key transport. However, for PSK-based session resumption, PSK-only mode creates no fresh DH secret for that connection; PSK combined with (EC)DHE can provide forward secrecy for new session data. Resumption modes and ticket key protection still require careful evaluation.

## 9. Session Resumption and 0-RTT Data

Full handshakes incur latency and CPU costs. TLS supports session resumption to reduce work when clients reconnect. In TLS 1.3, servers can issue session tickets; clients use this material as a pre-shared key (PSK) in subsequent handshakes.

Session resumption reduces round trips and repeated certificate validation overhead. Servers must protect ticket encryption keys, bound ticket lifetimes, rotate keys, and handle compromised or revoked tickets per design.

### 9.1. 0-RTT Early Data

TLS 1.3 allows clients to send some application data immediately during resumption before the new handshake completes. This is called early data or 0-RTT. It reduces latency, yet early data can be replayed under certain attack models.

Because of replay risk, never allow 0-RTT for non-idempotent operations such as money transfers, order creation, permission grants, or state changes where repeated execution causes harm. If enabling early data, servers must enforce architecture-appropriate anti-replay policies and only accept replay-safe operations. Applications can reject early data on sensitive endpoints or require clients to resend after handshake completion.

0-RTT also has different security properties than post-handshake application data: it is protected by keys derived from the PSK without a fresh ephemeral DH exchange inside the early data itself. Evaluate both replay and forward secrecy before enabling it.

## 10. Examples of Inspecting a TLS Connection

### 10.1. Observing a Handshake with OpenSSL

This command connects to an HTTPS server, sends SNI, requests TLS 1.3, and prints certificates:

```bash
openssl s_client \
  -connect example.com:443 \
  -servername example.com \
  -tls1_3 \
  -alpn h2 \
  -verify_hostname example.com \
  -verify_return_error \
  -showcerts
```

When inspecting output, examine:

- Negotiated protocol version and cipher suite.
- Leaf certificate, issuer, and intermediate chain.
- Trust chain and hostname verification status.
- Selected ALPN protocol, if any.
- Session and handshake details printed by the library.

To inspect SAN and validity dates of a saved certificate:

```bash
openssl x509 -in server.crt -noout \
  -subject -issuer -dates -ext subjectAltName -ext extendedKeyUsage
```

`openssl s_client` results depend on the local trust store and OpenSSL version. A successful connection from a developer machine does not prove every client in production shares the same trust store or validation policy.

### 10.2. Verifying a Server in Python

Python's `ssl` module can create a context using the OS or Python environment's default certificate verification configuration:

```python
import socket
import ssl

hostname = "example.com"
context = ssl.create_default_context()

with socket.create_connection((hostname, 443), timeout=5) as raw_socket:
    with context.wrap_socket(raw_socket, server_hostname=hostname) as tls_socket:
        print("TLS version:", tls_socket.version())
        print("Cipher:", tls_socket.cipher())
        print("Peer certificate:", tls_socket.getpeercert())
```

`create_default_context()` enables certificate verification and hostname checking by default. Passing `server_hostname` supplies both the SNI hostname and the target DNS identity for certificate verification. In production code, handle timeouts, certificate errors, connection failures, and socket lifecycles properly.

Never disable `CERT_REQUIRED` or `check_hostname` to make failing connections “succeed”. Doing so removes identity verification and allows the application to encrypt a connection to the wrong server.

## 11. Secure TLS Configuration and Operations

Sound TLS deployment requires consistent policy from certificate issuance to connection monitoring. Common practices include:

1. Prefer TLS 1.3; enable TLS 1.2 only when compatibility requires it, configured with modern cipher suites.
2. Disable legacy SSL, TLS 1.0/1.1, and weak or deprecated algorithms.
3. Enable certificate and hostname verification on all clients; manage trust stores explicitly.
4. Protect private keys with least privilege, secret managers, HSMs, or mechanisms matching sensitivity.
5. Automate certificate renewal ahead of expiration and monitor renewal failures.
6. Serve complete intermediate certificate chains so clients can construct trust paths.
7. Use SNI and ALPN properly when serving multiple domains or protocols.
8. Consider mTLS for workload-to-workload traffic and manage client certificate lifecycles.
9. Evaluate 0-RTT against the replay risk of each application operation.
10. Audit both segments whenever TLS terminates at a load balancer or reverse proxy.

Never write custom cryptographic algorithms or invent custom handshakes. Use maintained TLS libraries, apply security patches, and configure according to vendor, OS, and platform guidance.

### 11.1. Performance and Latency

TLS adds encryption/decryption work and handshake round trips. Factors include round-trip count, key computation cost, certificate chain size, CPU AES acceleration, new connection rate, connection lifetime, and session resumption.

Common optimizations include connection reuse, keep-alive, appropriate session resumption, trimming redundant certificates from chains, and choosing algorithms accelerated by libraries and hardware. Never turn off certificate verification or weaken security to save a few milliseconds without risk assessment.

A TLS 1.3 full handshake typically adds one TLS round trip after TCP connection setup. Resumption and 0-RTT reduce latency further, subject to the replay caveats noted above. Measure real-world performance under representative network, CPU, and traffic conditions.

### 11.2. Certificate Renewal and Rotation

Server certificates have finite lifetimes. Operations must monitor expiration dates, automate certificate requests, verify SANs and intermediate chains, deploy new certificates, and test connections after updates. Private keys may be kept or rotated per policy; if a key shows signs of compromise, generate a new key, issue a new certificate, and revoke the old certificate per incident response procedures.

With mTLS, rotation also involves per-workload certificates, trust bundles, and overlap periods so services transition without outages. Certificate identities should map to explicit workload identities with least privilege.

## 12. Diagnosing TLS Errors

Handshakes can fail for many reasons. Distinguish negotiation errors, certificate verification errors, and application-layer errors.

| Symptom | Common Causes | How to Check |
|---|---|---|
| No common version | Client and server have no overlapping TLS versions | Inspect version settings on both sides |
| No common cipher suite | Incompatible cipher policies or libraries | Inspect cipher suites and TLS library versions |
| Certificate expired | Certificate past `notAfter` or wrong system clock | Inspect `notBefore`, `notAfter`, and system time |
| Hostname mismatch | SAN lacks the hostname the client accesses | Inspect hostname, SNI, and SAN |
| Unknown CA / unable to get issuer | Missing intermediate or untrusted trust anchor | Inspect certificate chain and trust store |
| Certificate required | Server requires client cert but client omitted or sent invalid one | Inspect mTLS configuration and client certificate |
| Handshake failure | Incompatible parameters, signature algorithms, key groups, or policy | Collect logs from both ends and check negotiated extensions |
| TLS succeeds but HTTP fails | Application, routing, permission, or protocol selection bug | Check ALPN, HTTP status, proxy logs, and app logs |

A practical investigation workflow:

1. Confirm the exact hostname and IP address the application actually connects to.
2. Check system clocks, DNS, SNI, and the server certificate.
3. Check negotiated TLS version, cipher suite, group, and ALPN.
4. Check the trust store, intermediate certificates, and SAN.
5. For mTLS, verify the client certificate, trust chain, and identity mapping.
6. Correlate logs from both ends at matching timestamps; avoid logging private keys, tokens, or sensitive payloads.
7. After fixing, re-test from representative clients and deployment environments.

## 13. Common Limitations and Misconceptions

| Misconception | Accurate Understanding |
|---|---|
| An HTTPS icon means the website is completely safe | TLS protects the channel and verifies hostname; the app can still contain bugs or phishing |
| A valid certificate means the user is authenticated | Server certificates authenticate the endpoint; user login is a separate mechanism |
| Using HTTPS means every hop is encrypted | TLS only protects up to the TLS termination point; backend hops need separate protection |
| ECDHE authenticates the server by itself | ECDHE creates a shared secret; certificates and signatures bind the secret to an identity |
| A CA signature on a certificate is enough | You must still check chain, SAN, validity, purpose, and trust policy |
| 0-RTT is always safe because it is encrypted | Early data can be replayed; non-idempotent operations must avoid it |
| mTLS replaces authorization | mTLS authenticates workload identity; the app must still enforce access control |
| TLS hides all metadata | IPs, timing, sizes, and some protocol names can still be observed |

TLS also does not protect data once decrypted inside an endpoint process. If a server is compromised, private keys are stolen, memory is dumped, or an application logs sensitive data, in-transit encryption cannot solve those issues.

## 14. End-to-End Scenario: Protecting APIs Between Services

A system consists of a gateway, an order service, and a payment service. Users connect over HTTPS to the gateway. The gateway calls the order service, which then calls the payment service.

A sound design can include:

- Browsers authenticate the gateway using a server certificate whose SAN matches the public domain.
- The gateway and order service use mTLS to authenticate internal workload identities.
- The order service and payment service likewise use mTLS with dedicated trust policies.
- Applications map certificate identities to specific API permissions; the payment service accepts calls only from authorized workloads.
- Each hop logs connection metadata, TLS version, verification outcomes, and error codes without logging secrets.
- Certificates and trust bundles rotate automatically; alerts trigger ahead of certificate expiration.
- 0-RTT is disabled on endpoints creating transactions or mutating payment state.

```mermaid
flowchart LR
    U[Browser] -->|HTTPS: server auth| G[API Gateway]
    G -->|mTLS: workload identity| O[Order Service]
    O -->|mTLS: workload identity| P[Payment Service]
    G -.->|Certificate & trust policy| T[PKI / Trust Store]
    O -.-> T
    P -.-> T
```

This design protects each hop and lets every service verify its direct peer's identity. It still requires application-layer authorization, secret management, host hardening, monitoring, and network access controls. If the gateway terminates public TLS and calls backend services over plaintext HTTP, contents can be exposed on the internal hop even though the browser used HTTPS.

## 15. Key Takeaways

- TLS establishes a confidential and integrity-protected channel; server authentication typically relies on certificates and handshake signatures.
- TLS 1.3 uses `ClientHello` and `ServerHello` to negotiate parameters, derives handshake keys, verifies certificates and `Finished`, and then transmits normal application data.
- ECDHE/DHE produces a shared secret; HKDF derives keys; AEAD protects each record.
- Clients must validate certificate trust chains, SAN, validity windows, intended purpose, and algorithm policies.
- mTLS authenticates both endpoints via certificates, yet does not replace application authorization.
- Session resumption reduces handshake overhead; 0-RTT introduces replay risk and must be restricted based on operation semantics.
- TLS only protects up to the TLS termination point; subsequent hops and post-decryption data require separate protections.
- Operating TLS requires managing private keys, certificate renewals, trust stores, protocol versions, and error monitoring.

When investigating a secure connection, trace three questions: how both sides negotiated keys, how each side verified peer identity, and how far application data remains protected. Answering those three questions separates cryptographic bugs, certificate errors, configuration mistakes, and application-layer defects.
