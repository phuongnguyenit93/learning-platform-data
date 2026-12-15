# TLS Handshake and Negotiation Process

**TLS (Transport Layer Security)** is a transport channel security protocol that enables two connection endpoints to negotiate parameters, establish session keys, authenticate the peer according to a trust model, and protect data in transit over a network. The most critical part of understanding TLS is the **handshake**: the exchange that takes place before both parties transmit application data protected by the agreed-upon keys.

In the **SECURITY_NETWORK_SECURITY** module, understanding the TLS handshake is foundational for securing HTTPS, API, VPN, or administrative channel access, alongside firewalls/NGFWs, network segmentation, IDS/IPS, WAFs, DNS security, cloud architecture, and intrusion monitoring. A service can “use HTTPS” yet still fail security requirements if the client **does not properly verify server identity**, trusts the wrong certificate, accepts weak versions, or leaves an unprotected data segment behind a reverse proxy.

This lesson focuses on **TLS 1.3** — the generally preferred modern handshake model — and contrasts it with **TLS 1.2** to explain legacy systems, compatibility, monitoring, and troubleshooting. Diagrams are conceptual models; they do not replace the protocol specification and do not necessarily depict every record, packet, or extension in every session.

## 1. Learning Objectives

After this lesson, learners should be able to:

1. Explain why the TLS handshake must perform **version negotiation, peer authentication, shared secret agreement, and session key generation**.
2. Read the primary sequence of a **TLS 1.3 full handshake** from ClientHello through Finished and application data.
3. Distinguish **cipher suite, key exchange group, signature algorithm, certificate, SNI, and ALPN**.
4. Understand how **ECDHE and HKDF** derive keys, along with the meaning of transcript integrity and Perfect Forward Secrecy (PFS).
5. Compare TLS 1.3 and TLS 1.2 handshakes, particularly in round-trips, authentication mechanisms, and cryptographic choices.
6. Explain **session resumption, PSK, 0-RTT early data**, and replay risks.
7. Distinguish server authentication from **mutual TLS (mTLS)** and application-level authorization.
8. Diagnose errors involving versions, certificates, SNI, ALPN, clocks, CA trust, proxies, and firewalls.
9. Inspect paths with multiple **TLS termination/re-encryption** points and build a defensive testing matrix.

## 2. What Does TLS Protect, and What Does It Not?

TLS operates atop a supported transport; traditional HTTPS uses **HTTP over TLS over TCP**, whereas **HTTP/3 over QUIC** integrates the TLS 1.3 handshake mechanism differently from the TLS record layer over TCP.

Three commonly desired security properties:

- **Confidentiality:** application data is encrypted so wire observers cannot read the content.
- **Integrity:** an on-path actor cannot modify protected content without detection, up to the security level of the algorithm.
- **Authentication:** the client verifies it is talking to a server matching the expected identity; in **mTLS**, the server also verifies the client certificate when configured.

TLS **does not by itself** protect against:

- Compromised client or server machines where malware reads data before/after encryption.
- Broken authorization inside an API, application data leaks, or SQL injection.
- Data decrypted at a load balancer/proxy and forwarded over an insecure hop.
- All metadata: IP addresses, timestamps, sizes, traffic volume, and certain handshake details may still be observable depending on protocol/mechanism.
- Denial of service from saturated links, cryptographic CPU exhaustion, connection floods, or quota limits.
- Wrong DNS/routing if the application **skips** verifying names and certificate chains.

**An encrypted connection is different from a properly identity-authenticated connection.** A client accepting any certificate forfeits a critical part of TLS's security objective.

## 3. Overall Picture: From TCP to HTTPS Data

```mermaid
flowchart LR
    D["Client has hostname\nand HTTPS URL"]
    DNS["DNS resolution\nget destination IP"]
    TCP["Create TCP connection"]
    HELLO["TLS handshake\nversion, key share,\ncert, Finished"]
    APP["HTTP data\nprotected by TLS"]
    PROXY["Load balancer / WAF /\nreverse proxy"]
    BACK["Backend service"]
    D --> DNS --> TCP --> HELLO --> APP --> PROXY
    PROXY -->|"separate channel by design"| BACK
```

In a typical HTTPS-over-TCP connection, the sequence is:

1. The client knows the target hostname and determines the endpoint via DNS/configuration.
2. The client and endpoint establish a **TCP connection** if using HTTPS over TCP.
3. Both parties perform the **TLS handshake**, select parameters, and verify identity.
4. Once conditions succeed, the application exchanges HTTP **encrypted over TLS**.
5. If a proxy terminates TLS, the proxy decrypts traffic, applies policies, and may **open another TLS connection to the backend**.

In **QUIC/HTTP/3**, the TCP step does not exist and the TLS handshake is carried inside QUIC structures; do not apply the TCP/TLS record diagram directly to QUIC.

### 3.1. Concepts to Distinguish

| Concept | Role |
| --- | --- |
| **TLS version** | Protocol rule set, e.g., TLS 1.3 or 1.2 |
| **Cipher suite** | In TLS 1.3, mainly selects the AEAD algorithm and associated hash |
| **Key exchange group** | Group used to establish a shared secret, typically (EC)DHE |
| **Signature algorithm** | Mechanism to sign/verify identity via certificate |
| **Certificate chain** | Proves identity per the PKI model and configured trust |
| **SNI** | Client indicates desired hostname so server selects matching virtual host/certificate |
| **ALPN** | Negotiates application protocol such as HTTP/1.1 or HTTP/2 |
| **Session keys** | Symmetric keys protecting data/records after derivation from handshake |
| **TLS record** | Unit of data protection in TLS over a transport like TCP |
| **Finished** | Message confirming the handshake transcript and corresponding keys |

## 4. TLS 1.3 Full Handshake: Standard Sequence at Conceptual Level

This is the typical full handshake flow when the client authenticates the server via certificate and both parties use an appropriate key exchange.

```mermaid
sequenceDiagram
    participant C as TLS Client
    participant S as TLS Server
    C->>S: ClientHello (versions, cipher suites, key_share, SNI, ALPN)
    S-->>C: ServerHello (version, suite, key_share)
    Note over C,S: Both parties compute shared secret and handshake traffic keys
    S-->>C: EncryptedExtensions
    opt If server requires mTLS
        S-->>C: CertificateRequest
    end
    S-->>C: Certificate
    S-->>C: CertificateVerify
    S-->>C: Finished
    Note over C: Verify cert/hostname, signature, and Finished
    opt If mTLS
        C->>S: Certificate
        C->>S: CertificateVerify
    end
    C->>S: Finished
    Note over C,S: Application traffic uses derived keys
    C->>S: Protected application data
    S-->>C: Protected application data
```

A key difference in TLS 1.3: after **ServerHello**, messages such as **EncryptedExtensions, Certificate, and Finished** are normally protected by **handshake traffic keys**. ClientHello/ServerHello themselves still have fields that must be sent before keys are derived. If the client rejects the certificate or Finished, **the connection must not be considered successfully authenticated**, even if some handshake messages were received.

### 4.1. Breakdown into Three Phases

| Phase | Main Messages | Security Question |
| --- | --- | --- |
| **Negotiation** | ClientHello and ServerHello | Are version, group, cipher, and options compatible? |
| **Authentication/key setup** | EncryptedExtensions, Certificate, CertificateVerify, Finished | Is server identity trusted? Do both sides share the same transcript and keys? |
| **Data transfer** | Application Data | With which session keys is data protected, and to which endpoint? |

**A TLS handshake is not equivalent to a TCP three-way handshake.** TCP establishes a transport session; TLS adds security setup. A TCP connection can exist while the TLS handshake fails, and a TLS handshake can succeed while an HTTP request is rejected by the application.

## 5. ClientHello: What Capabilities Does the Client Propose?

**ClientHello** is a critical message informing the server which choices the client supports. It may contain:

- **supported_versions:** TLS versions the client allows negotiating, e.g., TLS 1.3 and sometimes TLS 1.2.
- **cipher_suites:** list of supported cipher suites.
- **supported_groups:** key exchange groups supported by the client.
- **key_share:** initial key agreement data for one or more appropriate groups.
- **signature_algorithms:** signature algorithms the client can accept in the relevant context.
- **server_name (SNI):** hostname the client wishes to connect to, when used.
- **application_layer_protocol_negotiation (ALPN):** application protocols proposed by the client.
- **pre_shared_key / psk_key_exchange_modes:** when the client wants session resumption/PSK.
- Other extensions related to policy, compatibility, and deployment capabilities.

**Not every ClientHello contains all fields**: client, protocol version, and use case dictate the actual list. Unsupported extensions do not necessarily imply a dangerous connection.

### 5.1. Example Negotiation List

```text
ClientHello (illustrative, not wire format):
  supported_versions:
    - TLS 1.3
    - TLS 1.2
  cipher_suites:
    - TLS_AES_128_GCM_SHA256
    - TLS_AES_256_GCM_SHA384
    - TLS_CHACHA20_POLY1305_SHA256
  supported_groups:
    - x25519
    - secp256r1
  key_share:
    - x25519: <public key share>
  signature_algorithms:
    - rsa_pss_rsae_sha256
    - ecdsa_secp256r1_sha256
  server_name:
    - api.example.net
  alpn_protocols:
    - h2
    - http/1.1
```

The names are merely valid illustrative choices for their respective mechanisms, not claiming every client/OS must send the same order or exact algorithm set. **Public key share** data is not a private key and does not mean session keys are exposed over the network.

### 5.2. Version in Legacy Fields

TLS 1.3 retains some fields and structures keeping legacy-compatible names/values. For instance, the **legacy_version** field may hold a value that misleads an observer into thinking it is TLS 1.2, while the TLS 1.3 version is determined via **supported_versions**.

Therefore:

- Do not infer session version from just a byte in **ClientHello legacy_version**.
- Read **ServerHello supported_versions** and the actual negotiated result.
- With TLS 1.3, some **ChangeCipherSpec** records may appear for middlebox compatibility and do not carry the same state-transition meaning as in TLS 1.2.

### 5.3. GREASE and Parser Resilience

Some TLS implementations use **GREASE** to inject values reserved for extensibility into lists, helping detect overly rigid intermediaries/parsers. WAFs, IDS/IPS, or middleboxes should not treat an unfamiliar extension value as definitely malicious or drop the entire handshake when the standard requires ignoring it.

When logging TLS negotiation errors after a client/browser update, examine **middlebox compatibility**, not just the server certificate.

## 6. ServerHello: Which Parameters Do Both Sides Lock In?

If the server accepts the proposal, it sends **ServerHello** with the negotiated choices, including:

- Selected protocol version (in TLS 1.3 via **supported_versions**).
- Selected **cipher suite** from the compatible list.
- Corresponding **key share** when using (EC)DHE.
- Handshake data needed for both parties to derive shared secrets.
- PSK selection info if the session follows an appropriate PSK/resumption branch.

Do not assume a server may pick **any arbitrary algorithm**: values must be valid per protocol and compatible policy with the client. If no common configuration is found, the process may fail and emit a **TLS alert**.

### 6.1. HelloRetryRequest

If the server needs the client to supply a key share from another supported group, TLS 1.3 has the **HelloRetryRequest (HRR)** mechanism. Although represented using a ServerHello-related structure, it signals the client to **send a matching second ClientHello**.

```mermaid
sequenceDiagram
    participant C as Client
    participant S as Server
    C->>S: ClientHello with initial key_share
    S-->>C: HelloRetryRequest (requests different group)
    C->>S: Second ClientHello matching HRR
    S-->>C: ServerHello
    Note over C,S: Continue key schedule and protected handshake
```

HRR **is not necessarily an attack**: it can occur due to differing key exchange groups or policies. However, an abnormal spike in HRRs after a configuration change warrants investigation because it impacts latency and compatibility.

### 6.2. Downgrade and Fallback

Client/server should prefer versions meeting policy. A middlebox or buggy client can cause a lower-than-desired version to be selected. TLS includes **version downgrade** defenses; in some compatibility scenarios one also encounters legacy **TLS_FALLBACK_SCSV**.

In operations, do not log only “connection succeeded”: log **the actual version selected**. If policy requires at least TLS 1.2 but the actual session uses TLS 1.0, that indicates a severe misconfiguration, regardless of whether users saw the page open.

## 7. Cipher Suite, Key Exchange Group, and Signature Are Three Separate Choices

In TLS 1.3, a cipher suite name such as **TLS_AES_128_GCM_SHA256** mainly specifies:

- **AEAD algorithm**, e.g., AES-128-GCM.
- **Hash** used in key schedule/transcript, e.g., SHA-256.

The **x25519/secp256r1** group for (EC)DHE and **RSA-PSS/ECDSA** algorithms for signing certificates or CertificateVerify are negotiated/determined **separately**. Do not read a TLS 1.3 cipher suite name and infer that it confirmed RSA, ECDSA, or a specific ECDHE group.

| Component | Example | Purpose |
| --- | --- | --- |
| TLS version | TLS 1.3 | Protocol rules |
| AEAD / cipher suite | TLS_AES_128_GCM_SHA256 | Data protection and associated hash |
| Group / key share | x25519, secp256r1 | Compute shared secret via ECDHE |
| Signature scheme | rsa_pss_rsae_sha256, ecdsa_secp256r1_sha256 | Verify identity-related signature |
| Certificate identity | api.example.net in SAN | Match server against expected hostname |
| ALPN | h2 | Application protocol running over TLS |

### 7.1. Why Are AEAD Algorithms Needed?

**AEAD (Authenticated Encryption with Associated Data)** provides both encryption and message integrity verification when used properly with key/nonce and context. TLS 1.3 uses standardized AEAD-style cipher suites; this is a major difference from many legacy TLS 1.2 options, such as CBC modes with separate MACs.

Do not design custom AES modes or stitch algorithms together in an application to “make TLS better.” Let a **maintained TLS stack** execute the key schedule, nonces, record sequences, and integrity checks.

## 8. ECDHE, Shared Secret, and Perfect Forward Secrecy

**Ephemeral Diffie–Hellman (DHE/ECDHE)** lets two parties compute a **shared secret** without sending that secret directly over the network. Each party uses an ephemeral private key and corresponding public key share. An observer only sees public values and cannot easily derive the shared secret if cryptographic assumptions hold.

Conceptual diagram:

```mermaid
flowchart LR
    CA["Client ephemeral\nprivate key a"]
    CP["Client public share A"]
    SP["Server public share B"]
    SA["Server ephemeral\nprivate key b"]
    CS["Client computes shared secret\nfrom a and B"]
    SS["Server computes shared secret\nfrom b and A"]
    KEY["Compatible shared secret\nas key schedule input"]
    CA --> CP
    SA --> SP
    CA --> CS
    SP --> CS
    SA --> SS
    CP --> SS
    CS --> KEY
    SS --> KEY
```

This is only a logic diagram, not depicting ECDH math formulas or PSK cases. The ECDHE output is **input secret material**, not used directly as all traffic keys.

### 8.1. What Is Forward Secrecy?

With a TLS 1.3 full handshake using **ephemeral (EC)DHE** and proper configuration, an attacker obtaining the **long-term private key of the server certificate in the future** cannot automatically decrypt previously recorded TLS sessions. That is the idea behind **forward secrecy**.

Distinguish clearly:

- Certificate private keys serve **identity authentication**, not typically direct decryption of every record.
- Ephemeral private keys serve shared secret agreement.
- Traffic keys are generated per session or stage, and can be updated when needed.
- If an **endpoint is compromised while the session is active** or traffic keys leak, forward secrecy does not prevent data from being read.
- For some **PSK-only modes without (EC)DHE**, forward secrecy properties may differ from an (EC)DHE handshake.

## 9. TLS 1.3 Key Schedule: Multiple Keys, Multiple Purposes

TLS 1.3 uses **HKDF** to extract/expand secrets into staged traffic secrets and keys. It does not take a single “TLS password” value directly and use it for both handshake and application data.

A simplified view:

```text
PSK (if present) / appropriate initial input
        |
     Early Secret
        |
(EC)DHE shared secret when used
        |
    Handshake Secret
        |
   Client/Server Handshake Traffic Secrets
        |
     Master Secret
        |
Client/Server Application Traffic Secrets
        |
     Keys and IVs for TLS record encryption
```

This is a high-level overview **omitting branches, HKDF labels, transcript hashes, zero values, and derive-secret details**. Refer to the standard algorithm when implementing a TLS stack; do not use this diagram to write a custom key schedule.

### 9.1. Why Do Client and Server Have Directional Secrets?

Traffic in the client → server and server → client directions is protected by **per-direction traffic keys**, derived from handshake data and the key schedule. This separates encryption/decryption contexts. When TLS 1.3 uses **KeyUpdate**, traffic keys can be updated per protocol mechanics without renegotiating an entire handshake from scratch.

### 9.2. Transcript Hash and Finished

The **handshake transcript** represents the sequence of relevant handshake messages. CertificateVerify and Finished mechanisms bind authentication proofs and key agreement to **the negotiation content that occurred**.

**Finished** uses a verification value derived from the relevant secret and transcript. If the transcript is altered improperly, Finished verification or signature verification will fail. That is a vital part of **protecting the integrity of the negotiation process**, not only application data.

## 10. EncryptedExtensions, Certificate, and CertificateVerify

After TLS 1.3 ServerHello, the server normally sends subsequent messages under handshake keys.

### 10.1. EncryptedExtensions

The **EncryptedExtensions** message carries extensions related to the handshake result/session context, such as the **ALPN** selection in applicable models. This is not a certificate and **does not itself prove server identity**.

### 10.2. Certificate

When authenticating via certificate, the server sends **Certificate** containing the appropriate certificate chain. The client must verify it against **trust policy**, rather than just reading the CN string or seeing that a certificate exists.

### 10.3. CertificateVerify

**CertificateVerify** contains a signature proving the sender has authority to use the private key associated with the corresponding certificate over the handshake transcript, per TLS rules. This prevents someone from merely **copying a public certificate** and posing as the private key holder.

### 10.4. Finished

After the necessary steps, **Finished** provides handshake integrity confirmation. The client verifies this alongside the certificate/hostname and policy. If any step fails, the session does not proceed as authenticated.

| Message | Question Answered | Should Not Be Confused With |
| --- | --- | --- |
| **EncryptedExtensions** | Which handshake extensions apply? | Not server authentication |
| **Certificate** | Which certificate chain is presented? | Not standalone proof of private key possession |
| **CertificateVerify** | Did the peer prove authority to use the matching private key? | Does not replace hostname/CA checks |
| **Finished** | Do both parties agree on the transcript and handshake secrets? | Not an application authorization check |
| **Application Data** | How is post-handshake data transmitted? | Does not prove business payload safety |

## 11. Server Certificate Validation: Right Name, Right Chain, Right Time

**Certificate validation** determines whether a client can trust the peer identity it is connecting to. With HTTPS, clients must typically verify:

1. **Hostname / service identity:** does the requested name match an allowed identifier in the certificate's **Subject Alternative Name (SAN)**?
2. **Trust chain:** does the signature chain lead back to an appropriate trust anchor/CA trusted by the system?
3. **Validity period:** is the current time within the certificate's validity window?
4. **Key usage / Extended Key Usage:** is the certificate suitable for TLS server authentication when required by policy?
5. **Algorithm/key constraints:** do signatures/keys meet the client's security standards?
6. **Revocation policy:** does the client apply revocation status checks per application/platform?
7. **Name constraints and other PKI policies** when in effect.

A valid signature on a certificate **is insufficient** if the hostname is wrong or the chain leads to an untrusted CA. Nor should you assume a certificate signed by “some CA” is valid: the client must hold the corresponding **trust anchor**.

### 11.1. Hostname and SAN

Suppose a client accesses:

```text
https://api.example.net/v1/orders
```

A certificate with SAN **DNS:api.example.net** is a valid candidate for that name if all other checks succeed. A certificate with only SAN **DNS:admin.example.net** does not become valid for api.example.net simply because both hostnames share the same server IP.

Wildcard certificates like **DNS:\*.example.net** follow specific name-matching rules and **do not automatically cover arbitrary subdomain depths** or the apex name example.net. To stay safe, let a **standard TLS library/HTTP client** perform hostname validation instead of writing manual string-search functions.

### 11.2. Self-Signed Certificates and Internal CAs

In internal or lab environments, a **private PKI** can be used with a root CA installed into managed devices' trust stores. This is different from enabling **“trust all certificates”**.

- Internal CA: there is an **approved trust anchor** and issuance policy.
- Untrusted self-signed leaf certificate: clients normally reject by default.
- Trust-all: bypasses identity authentication; **never use as a production fix**.

### 11.3. Revocation, OCSP, and CRL

Certificates can be revoked if a private key is exposed or ownership changes. Some environments use **OCSP, CRL, or OCSP stapling**, but how browsers/apps handle revocation differs by product and policy; do not treat **absence of OCSP stapling** as definitive proof that TLS is insecure, nor assume every client always fails closed when an OCSP responder is unreachable.

Infrastructure needs **renewal, revocation, expiry monitoring, and key rotation**, particularly for short-lived certificates, internal certificates, and mTLS.

## 12. SNI and ALPN: Selecting the Right Website and Application Protocol

### 12.1. Server Name Indication (SNI)

One public IP can serve multiple hostnames:

```text
203.0.113.10:
  api.example.net     -> API Certificate
  admin.example.net   -> Admin Certificate
  www.example.net     -> Web Certificate
```

**203.0.113.0/24** is a range reserved for documentation. The client uses **SNI** to specify the desired name, helping a reverse proxy choose a virtual host/certificate. If the client omits SNI or sends the wrong name, the server may return a default certificate or reject the connection depending on configuration.

Traditional SNI in ClientHello **is typically observable** in transit; TLS 1.3 encrypts many post-ServerHello messages **but does not automatically hide SNI**.

**Encrypted ClientHello (ECH)** can hide part of ClientHello information in properly supported deployments, though this depends on client, server, DNS bootstrap, and configuration. Do not assume ECH is present in every TLS 1.3 session.

### 12.2. Application-Layer Protocol Negotiation (ALPN)

ALPN helps client/server select the application protocol inside the secure channel.

For example:

- Client proposes **h2** and **http/1.1**.
- Server chooses **h2** if supported and allowed by policy.
- The ALPN outcome affects how the application interprets post-handshake data.

**ALPN does not decide the TLS version**, does not authenticate the hostname, and does not prove an HTTP request is authorized. A successful TLS 1.3 connection with an unexpected ALPN can cause the client to use a different application protocol or fail.

### 12.3. SNI Differs from HTTP Host/:authority

SNI resides in the **TLS handshake** and typically assists certificate/virtual host selection. **HTTP Host** (or **:authority** in HTTP/2/HTTP/3) is HTTP-layer data.

They are related **but are not the same field**. Reverse proxies/API gateways must configure consistent policies to avoid misrouting or unexpected behavior when the TLS name and HTTP name do not match by design.

## 13. TLS 1.2 Handshake: Essential for Operating Legacy Systems

**TLS 1.2** still appears in environments maintaining compatibility, yet its negotiation differs from TLS 1.3. TLS 1.2 cipher suites usually bundle **key exchange/authentication, bulk encryption, and MAC/hash** inside the suite name, whereas TLS 1.3 separates group and signature scheme outside the cipher suite name.

### 13.1. Common TLS 1.2 Flow with ECDHE and Server Certificate

```mermaid
sequenceDiagram
    participant C as TLS 1.2 Client
    participant S as TLS 1.2 Server
    C->>S: ClientHello
    S-->>C: ServerHello
    S-->>C: Certificate
    S-->>C: ServerKeyExchange (for ECDHE cipher suites)
    opt If client certificate requested
        S-->>C: CertificateRequest
    end
    S-->>C: ServerHelloDone
    opt If client certificate was requested
        C->>S: Certificate
    end
    C->>S: ClientKeyExchange
    opt If client certificate requires private key proof
        C->>S: CertificateVerify
    end
    C->>S: ChangeCipherSpec
    C->>S: Finished
    S-->>C: ChangeCipherSpec
    S-->>C: Finished
    C->>S: Application Data
    S-->>C: Application Data
```

This is a representative case; TLS 1.2 has many key exchange and extension options, so actual branches may differ. Client **CertificateVerify** is conditional; it does not mean the server always sends this message as in TLS 1.3.

### 13.2. Key Differences

| Topic | TLS 1.2 | TLS 1.3 |
| --- | --- | --- |
| Traditional full handshake | More exchanges before completion | Can complete full handshake in **1-RTT** in typical cases |
| Cipher suite | Often bundles key exchange/auth/cipher/MAC | Mainly selects AEAD/hash; group and signature separate |
| Session cryptography | Includes legacy options depending on stack | Modern AEAD choices |
| Server certificate | Sent before record protection after ServerHello in typical full handshake | Usually inside encrypted handshake portion |
| RSA key transport | Could be used in some cipher suites | **Lacks** TLS 1.2-style RSA key transport |
| Forward secrecy | Depends on cipher suite like ECDHE/DHE | Typical full handshake uses (EC)DHE; assess PSK modes separately |
| Renegotiation | Has legacy mechanism | Does not support TLS 1.2-style renegotiation |
| Resumption | Session ID/ticket per TLS 1.2 mechanism | PSK/session ticket and TLS 1.3 key schedule |
| 0-RTT early data | Not per TLS 1.3 mechanism | Available when resumption configured and supported by client/server |

### 13.3. Do Not Re-Enable Weak Versions to Fix Client Errors

If a legacy device only supports **TLS 1.0/1.1** or weak ciphers, do not re-enable them system-wide just to make the device work. Instead **upgrade, replace, or isolate**, assess true need, restrict endpoints/access paths, and set an exception retirement plan.

TLS security is a **policy and lifecycle decision**, not picking one fixed cipher set and never updating it.

## 14. Session Resumption, PSK, and 0-RTT

**Session resumption** lets client/server reuse information established in a prior session to reduce handshake cost or latency, per each TLS version's mechanism.

In TLS 1.3, the server may send **NewSessionTicket** post-handshake for the client to use as the basis for resumption with an appropriate **PSK**. Whether resumption succeeds depends on tickets, lifetimes, server configuration, policy, key rotation, and both parties' capabilities.

### 14.1. Resumption Does Not Mean Bypassing Security

- The client must still trust the original session and protect related session tickets/PSKs.
- The server must validate tickets and resumption conditions.
- New traffic keys are derived via the **TLS 1.3 key schedule**.
- **PSK and (EC)DHE** can be combined; forward secrecy level depends on the specific mode.
- Whether mTLS or client identity is inherited/re-evaluated depends on implementation policy; do not assume resumption automatically repeats all authentication checks.
- Managing ticket encryption keys and invalidating old sessions during incidents is part of operations.

### 14.2. 0-RTT Early Data Carries Replay Risk

**0-RTT** lets a client with resumption info send some data early while initiating a new connection, reducing latency in certain cases. However, early data **does not have the same anti-replay guarantee as post-handshake data**.

Example: if a payment or privilege-granting request is processed via early data without appropriate replay protection, replaying the data can cause unintended behavior.

Therefore:

- **Do not enable 0-RTT by default for state-changing endpoints** or sensitive operations.
- For HTTP apps, consider early data only for operations **business-safe under replay**, paired with clear server/proxy policies.
- **Idempotency** does not always mean completely harmless on replay; account for side effects like logs, quotas, email sending, and transactions.
- Servers/gateways can **reject early data** and require clients to resend after a normal handshake, per protocol and application.
- Multi-node anti-replay mechanisms must consider synchronization, ticket lifetimes, and traffic distribution.

### 14.3. Comparing Three Connection Types

| Scenario | Objective | Key Risk |
| --- | --- | --- |
| **Full TLS 1.3 handshake** | Authenticate and derive fresh secrets per standard process | CPU, certificate/CA, policy mismatch |
| **PSK resumption** | Shortcut work already done in a previous session | Ticket/key lifecycle, stale session auth assumptions |
| **0-RTT early data** | Send data early before handshake finishes | **Replay** and business processing prior to full new-session authentication |

## 15. Mutual TLS (mTLS): Both Sides Use Certificates

In common HTTPS, **the client authenticates the server via certificate**; users may log in with cookies/OIDC/tokens at the application layer. **Mutual TLS (mTLS)** adds **the server requesting and verifying a client certificate**, commonly used in service-to-service, admin machines, B2B APIs, or service meshes.

In TLS 1.3, the server can send **CertificateRequest** during the handshake to request a client certificate. The client sends **Certificate** and **CertificateVerify** when applicable, followed by Finished per protocol sequence.

### 15.1. What mTLS Verifies

- The peer presents a client certificate and proves authority to use the matching private key.
- The server verifies CA/trust store, validity, EKU/key usage, matching identity, and revocation policy when applied.
- Certificate identity can map to a service account, workload, device, or partner organization.

**mTLS does not automatically grant business permissions.** An authenticated service must still be checked for **the right resource, action, tenant, or API scope**. A valid certificate for service A does not mean service A can read all data of service B.

### 15.2. mTLS in a Service Mesh

A service mesh can automate deployment and rotation of workload certificates through proxies/sidecars or equivalent components. This provides **identity and encrypted channels between workloads**, but you must verify:

- Which control plane/CA issues identities.
- Proxy policies governing which service can talk to which service.
- Any endpoints with **bypass paths** going directly to backends outside the proxy.
- Certificate/key rotation, clock skew, and trust bundle incidents.
- Traffic traveling **outside the mesh**, legacy systems, or batch jobs.
- Encrypted traffic between proxies does not replace application-level AuthZ.

## 16. TLS Termination, Re-Encryption, and WAF/IDS/IPS

In enterprises, TLS is often terminated at a **CDN, WAF, load balancer, reverse proxy, or API gateway**. The termination point can read and inspect HTTP after decryption, then forward to the backend over a separate path.

```mermaid
flowchart LR
    Client["HTTPS Client"]
    Edge["CDN/WAF/TLS terminator\nPublic certificate"]
    LB["Internal gateway/proxy"]
    App["Application server"]
    Logs["SIEM / metrics"]
    Client -->|"TLS session A"| Edge
    Edge -->|"TLS session B if re-encrypted"| LB
    LB -->|"TLS session C or other policy"| App
    Edge -. "TLS/HTTP metadata" .-> Logs
    LB -. "upstream connection" .-> Logs
    App -. "application authorization" .-> Logs
```

### 16.1. External Internet HTTPS Does Not Guarantee Every Hop Is Encrypted

- **Client → Edge:** TLS authenticated with public/enterprise policy certificate.
- **Edge → Backend:** may use independent TLS with its own certificate trust and identity.
- **Backend → DB/queue/service:** yet another set of channels needing corresponding policies.

If the edge decrypts and sends **plaintext HTTP** to the backend, that segment is no longer protected by TLS. In some isolated zones with risk assessment, internal plaintext may be an accepted design choice; do not describe it as end-to-end TLS from client to app.

### 16.2. TLS Inspection and IDS/IPS Visibility Limits

A firewall/WAF cannot read full HTTP bodies simply because it sees TCP/443. **TLS termination or authorized TLS inspection at a point with decryption rights** and proper protocol handling is required.

- Passive NDR/IDS devices can see **IPs, ports, timing, packet sizes, and partial handshake metadata**.
- **TLS 1.3** encrypts many handshake messages after ServerHello; some classifiers relying on certificates in TLS 1.2 handshakes no longer apply verbatim.
- **ECH** can reduce exposure of the real hostname in supported traffic.
- HTTPS interception proxies usually establish a **separate TLS connection with the client**, requiring properly governed trust models/CAs and carrying major privacy/security implications.
- **Certificate pinning** or end-to-end mTLS can make TLS interception incompatible unless designed upfront.

**Do not disable certificate validation on clients to solve compatibility with inspection appliances.** Traffic inspection designs must respect trust policies and boundaries.

## 17. TLS 1.3 in QUIC and HTTP/3

**QUIC** uses **TLS 1.3** handshake and authentication components **but does not use the TCP-style TLS record layer**. TLS handshake messages are carried in **QUIC CRYPTO frames**, and QUIC incorporates key schedule outputs into its own packet protection.

Comparison:

| Part | HTTPS/TCP with TLS | HTTP/3 with QUIC |
| --- | --- | --- |
| Transport | TCP | Usually UDP |
| TLS handshake | TLS handshake messages via record layer | TLS handshake messages inside QUIC CRYPTO frames |
| Application data protection | TLS record encryption | QUIC packet protection |
| ALPN | E.g., h2, http/1.1 | E.g., h3 and supported variants |
| Domain/certificate | SNI and certificate validation | Also requires appropriate identity/certificate validation |
| Packet observation | TCP/443 common | UDP/443 common |
| Sessions with blocked UDP | Does not directly affect TCP TLS, app-dependent | Client may use fallback if designed |

**Do not use only TCP SYN metrics or TLS record captures to conclude whether HTTP/3 handshakes are working.** Telemetry from QUIC endpoints, UDP firewalls, transport errors, packet loss, and connection states is required.

### 17.1. 0-RTT in QUIC

QUIC also has a 0-RTT mechanism tied to TLS 1.3 and resumption data. **Replay risks and business security requirements** still need handling; do not enable 0-RTT for all APIs just because HTTP/3 supports it.

## 18. Common Handshake Errors and How to Reason About Them

A TLS connection can fail at multiple steps. Distinguish **network failures** from **cryptographic/policy failures**.

| Symptom | Hypothesis | Data to Inspect |
| --- | --- | --- |
| TCP connection cannot open | DNS, routing, firewall, server port, proxy | IP/port, routes, SYN/SYN-ACK, firewall logs |
| TCP opens but very early TLS alert | No common TLS version, cipher/group, extension | ClientHello/ServerHello and server policy |
| Certificate verify failed | Untrusted CA, missing intermediate, expired, wrong hostname | Chain, SAN, trust anchor, clock |
| Certificate belongs to another hostname | Missing/wrong SNI or proxy chose default virtual host | SNI, proxy virtual host, certificate SAN |
| Client reports unknown_ca | Receiver does not trust CA, especially in mTLS | CA chain/trust bundle, EKU/client cert |
| mTLS handshake fails | Client lacks cert, wrong cert, mismatched key, or policy reject | CertificateRequest, client store, gateway logs |
| TLS connects but HTTP/2 fails | Incompatible ALPN or HTTP/2/proxy configuration | Negotiated ALPN, server/app logs |
| TLS 1.3 fails, TLS 1.2 works | Version/extension/middlebox/algorithm compatibility | Version policy, TLS alerts, network path |
| Connects, but large data transfer hangs | MTU/PMTUD, buffering, app timeout, packet loss | Packet sizes, TCP retransmissions, proxy/app logs |
| Resumption suddenly drops | Ticket key rotation/config mismatch, load balancer changes | Full/resumed handshake metrics |
| Handshake breaks after certificate change | Wrong chain, wrong SAN, key/cert mismatch, renewal bug | Deployment diff, expiry, cert inspection |
| Only one device fails | Clock/trust store, OS TLS stack, proxy/client config | Client logs, version support, endpoint posture |
| Fails only behind load balancer | Backend TLS trust/SNI, health checks, mTLS | Upstream SNI/cert validation, proxy logs |

**A single TLS alert code does not always point to one single cause.** Some servers intentionally return generic errors, and two stack versions logging differently is normal. Conclusions must rely on **timing, alert direction, actual extensions/certificates, and config changes**.

## 19. Safe Observation Tools: Checking from the Client

Perform only on **assets/endpoints you own or are authorized to test**. The commands below verify connection configuration, without attempting exploitation or modifying the server.

### 19.1. OpenSSL s_client

```bash
# Connect to authorized host, send right SNI, observe handshake/cert
openssl s_client -connect api.example.net:443 \
  -servername api.example.net \
  -verify_hostname api.example.net \
  -verify_return_error

# Require TLS 1.3 for compatibility testing
openssl s_client -connect api.example.net:443 \
  -servername api.example.net \
  -tls1_3 \
  -verify_hostname api.example.net \
  -verify_return_error

# Require TLS 1.2 if policy allows supporting that version
openssl s_client -connect api.example.net:443 \
  -servername api.example.net \
  -tls1_2 \
  -verify_hostname api.example.net \
  -verify_return_error

# Observe ALPN result with a supported protocol list
openssl s_client -connect api.example.net:443 \
  -servername api.example.net \
  -alpn h2,http/1.1 \
  -verify_hostname api.example.net \
  -verify_return_error
```

**Notes:**

- Options may differ by **OpenSSL version/build**; check tool capabilities before use.
- **verify_return_error** combined with hostname verification makes the command exit with a verification error when appropriate; use the **right trust store/CAfile** for internal PKI.
- Use the right SNI to avoid receiving the default virtual host certificate.
- **Never** use certificate-skipping flags to claim TLS is secure.
- A successful TLS 1.2 test does not mean policy should enable TLS 1.2 on all services; it only indicates compatibility at the tested endpoint.
- Behind a proxy, WAF, or load balancer, the tool may only observe **the client-facing TLS endpoint**, not the backend certificate.

### 19.2. curl for Checking HTTPS and ALPN

```bash
# View only connection info and HTTP headers
curl -I -v https://api.example.net/

# Require minimum TLS 1.3 on supported curl/builds
curl -I -v --tlsv1.3 https://api.example.net/

# Pin both min and max TLS 1.2 to check legacy support
curl -I -v --tlsv1.2 --tls-max 1.2 https://api.example.net/

# Force HTTP/1.1 to compare HTTP/2 behavior
curl -I -v --http1.1 https://api.example.net/
```

**Do not mistake --tlsv1.2 for “TLS 1.2 only”** across all curl builds: typically the flag sets the minimum version, requiring **--tls-max** to cap the maximum. ALPN, certificate, and TLS version details appear according to curl/TLS backend capabilities.

Some APIs do not support **HEAD**, so **-I** may return an HTTP error even though the TLS handshake succeeded. Separate **TLS handshake** checks from HTTP method outcomes.

### 19.3. Certificates at Deployment Time

Certificates can be inspected via info from approved TLS/PKI governance tools:

- Subject/SAN, issuer, and chain.
- NotBefore/NotAfter validity; system time.
- Key type, key length/curve, and signature algorithm.
- Trust anchors of corporate clients and public clients.
- Whether edge and backend use the same or different certificates by design.
- Key owner, issuance/renewal/revocation processes, and expiry alerts.
- mTLS client certificate outcomes where required.

**Do not copy private keys, PSKs, or session secrets into logs or tickets.** Public “key share” strings in handshakes do not mean private keys are safe if key files from endpoints are stored carelessly.

## 20. Reading TLS Packet Captures Correctly

Wireshark or packet analyzers can help identify:

- Whether a TCP session was established before TLS.
- ClientHello with SNI, supported_versions, supported_groups, and observable extensions.
- ServerHello, cipher suite, and selected version info.
- Alerts or at which stage the connection closed.
- Packet loss/retransmissions, resets, and timeout timing.
- Handshake latency and application data send delay.

**TLS 1.3 encrypts most of the handshake after ServerHello**. Not seeing certificates in cleartext in a passive TLS 1.3 capture is **normal behavior**, not proof that a certificate is missing.

### 20.1. When Can Traffic Be Decrypted for Debugging?

Some lab environments allow capturing **session secrets** under strict controls for Wireshark analysis. This is **highly sensitive data** that enables decrypting session content; do so only within approved testing scopes, under data protection policies, and never share key logs or production pcaps broadly.

Prefer **application telemetry, structured logs, and trace IDs** to investigate without capturing full HTTPS contents.

### 20.2. Do Not Over-Read TLS Metadata

| Observation | Can Conclude | Cannot Conclude |
| --- | --- | --- |
| ClientHello states SNI | Client intends that hostname per SNI field | Application accessed right resource or user is authorized |
| ServerHello selects TLS 1.3 | Both sides negotiated that version | Certificate was successfully verified by the client |
| ALPN selects h2 | HTTP/2 protocol was negotiated | Specific request was processed successfully |
| TLS alert | Protocol/policy/execution error occurred | Exact root cause from alert code alone |
| Encrypted TLS application data | Protected traffic carried over TLS session | Backend has no bugs or data cannot leak at endpoint |
| Client omits SNI | Hostname absent in that field | Client is definitely attacking or lacks a hostname |
| TLS resumption succeeds | Some prior session info validly reused | Application identity and permissions were fully re-checked |
| HTTP 403 after TLS | Server/app denied request | TLS handshake failed |

## 21. Principles of Hardening TLS in Real Systems

**Hardening** means selecting a secure baseline suited to the service, data sensitivity, and client capabilities. A controlled rollout includes:

1. Prefer **TLS 1.3** where clients and infrastructure support it.
2. Maintain **TLS 1.2** only for compatibility needs with approved strong cipher suites.
3. Disallow **SSLv2/SSLv3, TLS 1.0/1.1**, or legacy cipher suites no longer suitable for new systems.
4. Ensure server certificate chains, **SAN/hostname**, and trust anchors are configured properly.
5. Automate certificate **renewal**, expiration notifications, and rollback.
6. Scope client certificate trust per system/group; avoid overly broad root CAs in mTLS.
7. Control **SNI/ALPN and virtual hosts** to avoid serving the wrong certificate or misrouting.
8. If terminating at the edge, apply **backend TLS/mTLS** when data classification requires it; never assume subsequent hops are protected.
9. Restrict resumption/0-RTT features according to **business risk and replay policy**.
10. Monitor handshake failures, unexpected versions, weak crypto, cert expiration, and CPU/connection pressure.
11. Test both **valid clients** and **clients that must be rejected** against the baseline.
12. Verify each specific product/version; never paste nginx config snippets into Java, Envoy, cloud LBs, or firewalls without translating accurately.

### 21.1. Vendor-Neutral Pseudopolicy

```yaml
# Policy expressing intent; NOT an executable TLS server config.
policy_id: TLS-PUBLIC-API
asset: api.example.net
transport_profile: https
tls:
  preferred_version: "1.3"
  allowed_legacy_version_if_approved: "1.2"
  disallow_legacy: ["SSLv2", "SSLv3", "TLS1.0", "TLS1.1"]
  cipher_policy: "modern-aead"
  certificate:
    source: "managed-pki"
    name_validation: required
    renew_before_expiry: true
    chain_monitoring: true
  sni:
    expected_names: ["api.example.net"]
  alpn:
    expected: ["h2", "http/1.1"]
  zero_rtt:
    enabled: false
backend:
  reencrypt: true
  validate_upstream_certificate: true
identity:
  require_mtls: false
observability:
  log_version_cipher_alpn: true
  log_certificate_errors_without_secrets: true
  alert_on_expiry_and_handshake_spike: true
change_control:
  owner: "Platform + Security"
  require_positive_and_negative_tests: true
  rollback: documented
```

The fields are **arbitrary descriptive names**, not an official product configuration. For TLS 1.2, a production policy requires an actual cipher list matching security guidance and the TLS stack in use.

## 22. Performance, Session Setup, and DoS Protection

**TLS handshakes** incur CPU and memory costs due to cryptographic operations, certificate validation, and session state management. A surge of new connections can saturate a **TLS terminator, WAF, reverse proxy, or load balancer** even when the backend application receives few requests.

Valuable metrics:

| Metric | Meaning |
| --- | --- |
| **New connections/s** | Socket creation and connection-state pressure |
| **Full TLS handshakes/s** | Cryptographic processing and authentication load |
| **Resumed handshakes/s** | Effectiveness of resumption and ticket policy |
| **Handshake latency p95/p99** | How long users wait for a secure connection |
| **Handshake success/error rate** | Connectivity and compatibility issues |
| **TLS version/cipher distribution** | Whether legacy clients/weak crypto are present |
| **CPU / crypto acceleration** | Saturation point on servers/proxies |
| **Connection concurrency / FD count** | Session state resources |
| **Backend success/latency** | Whether TLS is healthy while the app still fails |
| **Network Bps/Pps and drops** | Distinguishing handshake pressure from volumetric overload |

### 22.1. Legitimate Pressure-Reduction Measures

- Use **load balancers/CDNs/WAFs** with adequate TLS capacity and origin protection.
- Optimize **connection reuse**, keep-alive, and HTTP/2/HTTP/3 per application model.
- Use **resumption** with managed keys/tickets, without bypassing mandatory authentication.
- Apply **connection admission/rate policies** based on baselines and impact on valid users.
- Separate public TLS terminators from private management interfaces.
- Deploy upstream DDoS protection to absorb excessive traffic before bandwidth saturates.
- Curb excessive logging during incident spikes while retaining critical investigation data.
- Measure **false-positive blocking impact** when many clients share CGNAT/proxies.

**Never use “many handshakes rejected” as the sole measure of success.** Demonstrate that legitimate clients still complete TLS and access the application within acceptable SLOs.

## 23. Four Operational Scenarios

### 23.1. Case A — Valid Certificate, Client Reports Hostname Mismatch

**Context:** application at **api.example.net** behind a load balancer. A client receives a certificate meant for **admin.example.net**.

**Hypothesis:** client omitted SNI, proxy chose the default certificate, or virtual host config is wrong. The certificate may be CA-valid and unexpired **but does not match the service name**.

**Evidence:** ClientHello SNI, certificate SAN returned by the real endpoint, load balancer config, requested URL, and virtual host mapping logs.

**Remediation:** fix SNI/virtual host/certificate mapping per policy and re-test with hostname validation enabled. Do not accept a “close” certificate by skipping checks.

### 23.2. Case B — Legacy Client Fails to Connect After Raising TLS Baseline

**Context:** service just disabled TLS 1.0/1.1. An old device reports handshake errors while modern browsers work.

**Hypothesis:** client's TLS version/cipher/group is no longer compatible; or an old middlebox mishandles TLS 1.3 extensions.

**Evidence:** observable supported_versions/cipher/group in ClientHello, server policy, TLS alerts, per-device logs, and recent releases.

**Remediation:** plan client upgrade/replacement; if a short-term exception is unavoidable, isolate a dedicated endpoint/segment with an owner, expiration date, and approved risk. Never re-enable weak versions across all public APIs.

### 23.3. Case C — Client → WAF TLS Healthy, Backend TLS Fails

**Context:** WAF returns 502/503 after client completes TLS 1.3 with a valid certificate. Users think system-wide TLS is fine.

**Hypothesis:** WAF fails to verify backend certificate, wrong upstream SNI, backend requires mTLS but proxy lacks client cert, or incompatible upstream cipher/version.

**Evidence:** separate the two sessions **TLS A: client ↔ WAF** and **TLS B: WAF ↔ backend**, examining each session's distinct cert, SNI, ALPN, identity, and policy. Pair with firewall/route/backend logs.

**Remediation:** fix upstream TLS policy/trust/SNI/client credentials and verify with authorized health checks/app requests. **Never replace upstream with plaintext HTTP just to stop 502s** if security policy mandates encryption.

### 23.4. Case D — Payment API Triggers Duplicate Actions When 0-RTT Enabled

**Context:** a latency-optimization team enables TLS 1.3 0-RTT on a proxy serving an API that performs state-changing actions.

**Risk:** early data can be **replayed**, so applications require explicit allow/deny policies and appropriate idempotency/anti-replay controls. Payment, privilege change, email sending, or transaction creation operations should not accept unprotected early data.

**Remediation:** disable early data on sensitive endpoints, enforce idempotency/transaction safeguards, and test in the lab. Re-evaluate cache/safe methods; do not assume every GET is completely free of side effects.

## 24. TLS Handshake and Negotiation Testing Matrix

Tests must be approved and non-disruptive to production. Separate **tests proving what is allowed** from **tests proving what must be rejected**.

| ID | Test Case | Expected Result |
| --- | --- | --- |
| **T01** | TLS 1.3-capable client connects to valid HTTPS | Version negotiated, cert verified, Finished OK, app access succeeds |
| **T02** | TLS 1.2 client on endpoint allowing legacy per policy | Uses only approved strong cipher suites |
| **T03** | TLS 1.0/1.1 client hits modern endpoint | Rejected per baseline, appropriate telemetry recorded |
| **T04** | Hostname matches SAN | Client certificate validation succeeds |
| **T05** | Hostname mismatches SAN in lab | Client does not proceed as successfully authenticated |
| **T06** | Untrusted CA chain | Client rejects; trust-all is not enabled |
| **T07** | Expired certificate or clock skew in lab | Proper error reported, detected via monitoring |
| **T08** | Multi-vhost server with different SNIs | Selects right cert/route; does not leak wrong default |
| **T09** | Client proposes h2 and http/1.1 | ALPN negotiates proper app protocol |
| **T10** | Client proposes group lacking suitable key share | HRR or controlled error per stack |
| **T11** | Client and server share no common cipher/group | Clear handshake failure, no weak fallback |
| **T12** | mTLS client with valid certificate | Server authenticates peer and enforces separate resource AuthZ |
| **T13** | mTLS client missing or invalid certificate | Rejected per policy |
| **T14** | Full handshake vs. resumed handshake | Ticket/PSK and secure lifecycle tracked |
| **T15** | Sensitive API receives early data in lab | 0-RTT not processed outside policy |
| **T16** | TLS through WAF then TLS to backend | Both hops verify certificates/hostnames properly |
| **T17** | Backend uses internal CA | Proxy trusts approved CA, does not skip verification |
| **T18** | HTTP/3 over QUIC when enabled | Handshake/ALPN/UDP policies operate properly |
| **T19** | IPv6 and IPv4 service parity | Certificate, SNI, ALPN, and TLS policy consistent per destination |
| **T20** | Controlled certificate renewal/rotation | Zero outage, clients adopt valid new chain |
| **T21** | Legitimate traffic spike and many new handshakes | SLOs maintained, alert rates/CPU accurate |
| **T22** | Policy rollback of an incompatible change | Restores approved config without reopening old vulnerabilities |
| **T23** | HTTP returns 401/403 despite successful TLS | Clearly separates application AuthN/AuthZ failure |
| **T24** | Client switches network/proxy and uses DoH/IPv6 | TLS/identity path still verifies properly, rejects rogue hosts |

Use only hostnames, assets, and test accounts within authorized scope. Never send destructive traffic or enable risky features in production without a test/rollback plan.

## 25. Misconceptions to Avoid

| Misconception | Why It Is Wrong | Accurate Understanding |
| --- | --- | --- |
| “Using HTTPS guarantees the right server” | Client might skip cert/hostname verification | Verify SAN, CA, validity, and trust policy |
| “TLS handshake is the TCP handshake” | TCP and TLS operate at different layers | TCP connection can live while TLS fails |
| “TLS 1.3 cipher suite names both RSA/ECDHE group” | Group and signature scheme are chosen separately | Inspect all negotiated parameters |
| “Certificate contains public key so that's enough auth” | Proof-of-possession and chain/name validation needed | CertificateVerify, Finished, and certificate checks |
| “Key share sent in ClientHello is secret” | Public key share is not a private key | (EC)DHE + key schedule derive traffic keys |
| “TLS 1.3 hides all metadata” | IP, packet timing, parts of ClientHello remain visible | Understand visibility limits and ECH |
| “SNI is the HTTP Host header” | Different layers and phases | Control both TLS and HTTP routing |
| “ALPN decides CA trust” | ALPN selects app protocol | Certificate validation is independent |
| “Seeing TLS 1.3 means the app grants access” | TLS does not check business rules | Enforce authorization at the application/API |
| “TLS 1.2 always lacks forward secrecy” | TLS 1.2 supports ECDHE/DHE cipher suites | Evaluate actual cipher suite/key exchange |
| “TLS 1.3 0-RTT is as safe as post-Finished data” | Early data has replay risk | Restrict to replay-safe requests |
| “Resumption completely skips security” | PSK/tickets remain bound to policy/key schedule | Manage ticket/auth lifecycle properly |
| “mTLS grants access to all APIs” | mTLS authenticates peer, doesn't replace AuthZ | Enforce role/resource-level policies |
| “WAF reads content because it sees port 443” | Traffic stays encrypted if WAF doesn't terminate/inspect | Verify TLS placement |
| “Public TLS works so backend is secure too” | Downstream hop might be plaintext/wrong cert | Verify every hop |
| “HTTP/3 uses TLS records over TCP” | QUIC uses TLS handshake but its own record/packet layer | Monitor QUIC UDP and packet protection |
| “Disabling verify to clear cert errors is fine” | Breaks identity protection, enables MITM | Fix real trust/cert/SNI/hostname issues |
| “Any TLS alert proves an attack” | Often caused by config/clock/client/network | Correlate logs, protocols, and changes |
| “Blocking all new sessions stops DDoS” | Can drop legitimate clients too | Measure handshake success/SLOs, filter by risk |

## 26. Secure TLS Handshake Operations Checklist

- [ ] Inventory of HTTPS/API/VPN/proxy endpoints has clear owners and security goals.
- [ ] Diagram covers TLS termination, reverse proxies, backend encryption, and all sensitive hops.
- [ ] Minimum/maximum TLS versions match baseline, with no unapproved legacy versions enabled.
- [ ] Cipher suites, key exchange groups, and signature algorithms match policy per version.
- [ ] Certificates have hostname-matching SANs, trusted chains, proper EKU/usage, and are unexpired.
- [ ] Certificates and keys managed via PKI/secret stores with renewal and revocation procedures.
- [ ] No trust-all certificates or skipped hostname validation in clients, proxies, or backends.
- [ ] ClientHello/ServerHello negotiation inspected accurately accounting for legacy_version/supported_versions.
- [ ] SNI and ALPN defined per virtual host/application protocol.
- [ ] ECH, GREASE, and new extensions are not mistakenly blocked by middleboxes/parsers when supported.
- [ ] TLS 1.3 full handshakes distinguished from TLS 1.2 and session resumption.
- [ ] 0-RTT early data restricted solely to operations assessed safe against replay.
- [ ] mTLS trust and client identity separated from application resource authorization.
- [ ] If using a service mesh, workload CA and potential proxy bypass paths are understood.
- [ ] Independent testing exists for client → WAF/CDN/LB TLS and WAF/LB → backend TLS.
- [ ] Never assume public HTTP/TLS protection means DBs, queues, and internal APIs are encrypted.
- [ ] IPv4/IPv6, TCP/QUIC/HTTP3, and DNS tested according to actually enabled protocols.
- [ ] Metrics exist for full/resumed handshakes, versions/ciphers, cert errors, CPU, and connection success.
- [ ] TLS alerts correlated with network/firewall/proxy/app logs, never jumping to conclusions from one alert.
- [ ] Commands/pcaps used in labs or authorized systems collect only required metadata.
- [ ] Never store private keys, PSKs, bearer tokens, session secrets, or unnecessary user data.
- [ ] Legacy exceptions have owners, scopes, expiry dates, and retirement plans.
- [ ] Change approvals, positive/negative tests, post-deploy checks, and rollbacks in place.
- [ ] Runbooks exist for hostname mismatch, CA trust, expired certs, ALPN, mTLS, and backend 502s.
- [ ] Effectiveness measured by **successful valid clients + right identity + application SLOs**, not handshake counts alone.

## 27. Summary

The **TLS handshake** is the process by which two parties **negotiate protocol and algorithms, derive shared secrets/traffic keys, verify peer identity, and confirm transcript integrity** before exchanging application data under established protections. In **TLS 1.3**, ClientHello/ServerHello, (EC)DHE, the HKDF key schedule, EncryptedExtensions, Certificate, CertificateVerify, and Finished form the core links. **TLS 1.2** has a different sequence and cipher scope, requiring familiarity to operate legacy compatibility environments.

Real-world deployment demands far more than a line reading “Enable TLS”: it requires managing **SNI, ALPN, PKI/CA trust, hostname validation, mTLS, session resumption, 0-RTT replay risk, cipher policies, IPv6/QUIC, proxy termination, and backend TLS**. An encrypted session is only trustworthy when client/server **authenticate the right peer and enforce proper application-layer permissions**.

In enterprise networks, **TLS + firewalls/NGFWs + DNS security + WAFs + VPNs + segmentation + identity controls + monitoring** form defense in depth. Success criteria are not merely **TLS negotiated**, but **right identity, right protocol, right encrypted segments, intact data, and reliable service operation**.
