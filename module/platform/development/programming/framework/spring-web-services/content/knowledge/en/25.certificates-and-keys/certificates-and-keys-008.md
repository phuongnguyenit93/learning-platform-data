# Distinguishing Certificates Used for TLS from Certificates Protecting Messages

## 1. Opening Scenario: We Already Have HTTPS—Why Does the Partner Still Require a SOAP Signature?

A Spring Web Services (**Spring-WS**) system exposes a `SubmitPayment` operation. The client calls:

~~~text
https://api.example.test/ws/payments
~~~

The transport uses **HTTPS**, and the server holds a valid TLS certificate. The partner additionally requires the client to sign the SOAP Body with an X.509 certificate, along with `wsu:Timestamp` and signatures over critical headers. The development team asks: *"HTTPS already encrypts the connection—isn't adding WS-Security certificates redundant?"*

The answer depends on **trust boundaries and the security properties required**. HTTPS and WS-Security do not solve the same problem:

- **TLS** protects **a single transport connection** between two TLS peers, such as client ↔ API gateway. Depending on configuration, it authenticates the server and optionally authenticates the client via mTLS.
- **WS-Security** protects **designated parts of the SOAP message** via message-level signing and/or encryption. Integrity of signed parts remains verifiable even after the message traverses multiple hops.
- **mTLS** proves the client holds the TLS certificate's private key at connection setup. It does not produce an XML signature bound to the contents of `amount` or `paymentRequestId`.
- **A valid SOAP signature** does not verify that the HTTPS server is trustworthy or that the HTTP connection was encrypted.

If a gateway **terminates TLS** and forwards the SOAP message over another hop, the original TLS connection does not extend end-to-end to the backend. SOAP signatures allow the backend to detect tampering in signed parts, **provided proper verification policies and key management are in place**.

This lesson belongs to the **Certificates and Keys** chapter of the `SPRING_WEB_SERVICES` module, within the **contract-first** SOAP development path using XSD/WSDL, JAXB, endpoints, and SOAP clients—tied to SOAP Faults, interceptors, XML security, WS-Security, certificates, and enterprise integration testing.

### Learning Objectives

After this lesson, you will be able to:

1. Distinguish **transport certificates** from **message-signing/encryption certificates**, along with their respective private keys.
2. Understand TLS server authentication, mTLS client authentication, and WS-Security X.509 tokens/signatures/encryption.
3. Identify clearly who **owns each private key** and who needs only the **public certificate/trust anchor**.
4. Distinguish **keystores**, **truststores**, **certificate chains**, **certificate aliases**, and **key usages** per mechanism.
5. Configure HTTPS/mTLS on Spring Boot/JSSE and wire Spring-WS/WSS4J without conflating the two layers.
6. Design trust, rotation, logging, SOAP Faults, and testing across gateways, multiple partners, and multiple environments.
7. Avoid assuming a "valid certificate" automatically guarantees business authorization, replay protection, or idempotency.

## 2. Core Concepts: Keys, Certificates, and Identity

An **asymmetric key pair** has two parts:

- **Private key**: kept secret; used for cryptographic operations per algorithm, such as signing or decryption.
- **Public key**: distributable; used to verify signatures or encrypt/establish keys for the holder of the private key.

An **X.509 certificate** is a structure containing a public key and metadata such as subject, issuer, validity period, serial number, key usage, and the issuing CA's signature. A standard X.509 certificate **does not contain a private key**.

A certificate chain typically consists of:

~~~text
Trust anchor (root CA) -- trusted by truststore
          |
          v
Intermediate CA -- signs the subordinate certificate
          |
          v
Leaf certificate -- contains the service/client's public key
~~~

Having a CA signature on a certificate does not automatically make it trusted. The verifier must build a valid path to a **policy-trusted anchor**, verify validity dates, algorithms, name/purpose constraints, key usage, and other rules applicable to that specific mechanism.

### 2.1. Keep Four Questions Separate

| Question | What to Inspect? |
| --- | --- |
| Who holds the secret key? | Which keystore, HSM, or key manager stores the private key? |
| Which identity owns the public key? | Leaf certificate, subject/SAN, CA chain, and issuance process |
| Under what conditions does the verifier trust that identity? | Truststore/CA, pinning, policy, revocation, allowlist, and principal mapping |
| For what purposes may the key be used? | `KeyUsage`, `ExtendedKeyUsage` (EKU), algorithms, and policy/app constraints |

A certificate is created from a key pair, yet **you should never use the word "certificate" to mean the private key**. In operations, "send your certificate to the partner" usually means sending the **public certificate or chain**, *not* the private key.

### 2.2. Keystore and Truststore Do Not Require Two Different File Formats

**Keystore** in JSSE/Java terminology typically holds key material owned by the application, potentially including:

- Private key entries with certificate chains.
- Secret-key entries depending on purpose.
- Trusted certificate entries.

**Truststore** is a store of trusted certificates/CAs used to **verify peers**. Both can use the `PKCS12` format depending on Java/provider—there is no rule that truststores must be `.jks` and keystores must be `.p12`.

| Mechanism | Example Private Key Needed on Server | Example Trust Needed on Client |
| --- | --- | --- |
| HTTPS server TLS | Private key for the TLS server certificate | Trust anchor verifying TLS server and hostname |
| HTTPS mTLS | Server TLS private key; client also holds client TLS private key | Client verifies server; server verifies client cert |
| Client WS-Security XML Signature | Client uses private signing key to sign SOAP | Server must trust and verify the signing certificate |
| WS-Security message encryption to server | Server holds private decryption key | Client needs server's public encryption cert and recipient policy |

**A store containing multiple certificates does not define whether they are used for TLS or SOAP.** What matters is the key entry, purpose, provider setup, and the actual code path consuming the key.

## 3. Two Security Layers in an Architecture Diagram

~~~mermaid
flowchart LR
    C["SOAP client"] -->|"TLS connection A"| G["API gateway"]
    G -->|"TLS connection B or internal transport"| S["Spring-WS server"]
    C -.->|"WS-Security Signature/Encryption in SOAP message"| S
    G --> P["Policy: route, authentication, rate limits"]
    S --> V["WSS4J: verify signature / decrypt"]
    V --> E["@Endpoint + authorization"]
~~~

**TLS connection A** and **connection B** are two independent security contexts. When the gateway terminates TLS, the backend application cannot see the original client TLS certificate directly unless a **verified, tamper-proof identity forwarding mechanism** exists.

Conversely, a SOAP message passing through the gateway can preserve its signed XML elements intact. The backend verifies them with WS-Security; if the gateway alters a signed element, signature validation must fail.

### 3.1. What Does Each Mechanism Protect?

| Criterion | TLS / HTTPS | mTLS | WS-Security XML Signature | WS-Security XML Encryption |
| --- | --- | --- | --- | --- |
| Protection level | Transport connection | Transport connection | SOAP message / selected elements | SOAP message / selected elements |
| Server authentication | Yes when client validates server properly | Yes | Does not replace TLS server authentication | Does not replace TLS server authentication |
| Client authentication | Not necessarily | **Yes at TLS peer** | Proves signing key possession per trust/policy | Does not authenticate sender alone |
| Data confidentiality in transit | Yes per TLS hop | Yes per TLS hop | Provides no confidentiality | Yes for selected elements |
| Detect SOAP Body tampering behind gateway | No end-to-end protection across TLS termination | No automatic protection across TLS termination | Yes if Body is properly signed | Protects encrypted content; check integrity algorithms/policy |
| Protection persists when SOAP is stored/forwarded | Only during the active connection | Only during the active connection | Signature remains verifiable | Ciphertext remains protected |
| Message replay protection | Does not replace app replay policies | Does not replace app replay policies | Signature alone does not block replay | Encryption alone does not block replay |
| Business authorization | No | No | No, requires separate authorization | No |

A system may require **both HTTPS and SOAP Signatures**, or even SOAP Encryption if messages must stay confidential from intermediaries. Never pick one mechanism and declare the others "unnecessary" without evaluating your threat model.

### 3.2. Scenarios Without SOAP Signing Can Also Be Valid

An internal service with end-to-end mTLS, no third-party store-and-forward intermediaries, a threat model satisfied by transport protection, and no interoperable message-signature mandate may use TLS/mTLS alone **per organizational policy**.

That does not mean TLS is always sufficient: if partner contracts require WS-Security, messages cross trust domains, end-to-end non-repudiation/integrity is needed, or message-level auditability is required, implement WS-Security per profile.

## 4. TLS Server Certificates: Whom Is the Client Connecting To?

When a client connects to `https://api.example.test/ws/orders`, the TLS handshake lets the server prove control over the private key matching its presented certificate under the negotiated TLS protocol and cipher suite. The client validates the certificate per trust policy:

1. The certificate chain leads to a client-accepted CA/trust anchor.
2. The certificate is within its validity window and satisfies path/algorithm constraints.
3. The hostname `api.example.test` matches an appropriate Subject Alternative Name (**SAN**).
4. Key Usage / Extended Key Usage suits TLS server authentication.
5. Organizational revocation/pinning rules are enforced.

**SAN/hostname verification is critical.** Simply importing a certificate into a truststore without verifying the hostname can trick the client into trusting an unintended endpoint.

### 4.1. Illustrative HTTPS Request

~~~text
Client:
  DNS -> api.example.test
  TLS handshake -> verify server TLS cert / SAN
  HTTP POST /ws/orders -> SOAP Envelope

Server:
  TLS endpoint -> private key for TLS handshake
  HTTP/SOAP stack -> MessageDispatcherServlet
~~~

The TLS certificate does not sit inside `soap:Header` as an XML Signature merely because the client calls an HTTPS URL. It belongs to the **TLS layer outside SOAP**.

### 4.2. TLS Public Certificates and Private Keys

~~~text
Server TLS keystore:
  alias: api-server-tls
  private key: present, kept secret
  leaf certificate + chain: present

Client TLS truststore:
  appropriate trusted CA / pinset
  server private key: ABSENT
~~~

Clients never need the server's TLS private key. If someone asks you to send a keystore containing the server's private key to a partner just so they can verify HTTPS, push back: the partner only needs the appropriate CA/public certificate.

## 5. mTLS: The Client TLS Certificate Is a Connection Identity

**Mutual TLS (mTLS)** extends standard HTTPS: besides the client verifying the server, the **TLS server peer** requests and validates a client certificate.

~~~mermaid
sequenceDiagram
    participant C as SOAP client
    participant G as TLS server / gateway
    participant S as Spring-WS backend
    C->>G: TLS ClientHello
    G-->>C: Server certificate + certificate request
    C->>G: Client certificate + proof of private-key possession
    Note over G: Verify chain, purpose, allowed client identity
    G-->>C: TLS channel established
    C->>G: HTTPS SOAP POST
    G->>S: Forward SOAP + trusted identity context per policy
~~~

In topologies where a gateway terminates TLS:

- **The gateway** verifies the client certificate at the TLS layer.
- The `Spring-WS` backend does not automatically see the original client's TLS certificate on the new hop.
- If the gateway forwards principal identity in headers, enforce a secured backend channel, **strip/block client-spoofed headers**, and verify gateway-to-backend trust.
- If the **backend itself must validate the client certificate at TLS**, design TLS termination accordingly (e.g., TLS passthrough or mTLS to the backend using appropriate role identities).

### 5.1. An mTLS Certificate Is Not Automatically a SOAP Signing Certificate

A customer might hold:

~~~text
tls-client.p12:
  alias partner-client-tls
  purpose: client authentication at gateway

soap-signing.p12:
  alias partner-soap-signing
  purpose: sign SOAP Body and Timestamp
~~~

**Two certificates may belong to the same legal entity yet use two distinct keys.** Never use the TLS client certificate to verify SOAP XML Signatures unless it is **genuinely** the signing certificate used in SOAP and permitted by policy.

Conversely, an XML Signature key may live in a separate HSM/service; holding it does not prove the client completed an mTLS handshake.

### 5.2. "mTLS Authenticated" Differs from "Authorized for Operation"

A valid client certificate for `partner-A` does not automatically grant permission to call `DeleteInvoice` or modify `partner-B`'s accounts. You still need:

- Mapping the TLS certificate to an organization-trusted principal.
- Authorization by operation, tenant, resource, and business rules.
- Controls for revoked, expired, or decommissioned certificates.
- Auditing tying SOAP requests to the verified identity.

A certificate is an **authentication input**, not a blanket license for every operation.

## 6. WS-Security X.509: Signatures Protect Message Content

In SOAP, XML Signature uses the signer's private key to sign policy-designated message parts. The receiver uses an accepted public key/certificate to verify the signature.

~~~mermaid
flowchart LR
    D["SOAP Body + Timestamp"] --> C["XML canonicalization/digest"]
    C --> P["Client private signing key"]
    P --> S["ds:Signature in wsse:Security"]
    S --> R["Server receives SOAP message"]
    R --> T["Trust signer + verify ds:Signature + references"]
    T --> V["Validate timestamp, replay, authorization"]
~~~

**Only the XML elements explicitly referenced and signed are protected by that signature.** A valid signature on `wsu:Timestamp` does not prove `amount` is intact if the Body was omitted from signed parts.

### 6.1. What Does a SOAP Signature Sign?

Depending on WS-SecurityPolicy, a system may require signing:

- SOAP Body, especially `paymentRequestId` and `amount`.
- `wsu:Timestamp`, preventing an attacker from altering `Created/Expires` while keeping the signature valid.
- WS-Addressing `Action`/`To` when those headers drive routing and authorization.
- Critical business SOAP Headers.
- MIME attachments under an attachment-signing profile if applicable—never assume signing the Body covers binary MIME parts.

A contract may specify **sign-before-encrypt or encrypt-before-sign** per profile. Never alter protection order without running interoperability tests with the partner.

### 6.2. SOAP Header Containing `BinarySecurityToken` and `Signature`

A **diagrammatic fragment**, intentionally lacking a valid signature value:

~~~xml
<wsse:Security
    xmlns:wsse="http://docs.oasis-open.org/wss/2004/01/oasis-200401-wss-wssecurity-secext-1.0.xsd"
    xmlns:ds="http://www.w3.org/2000/09/xmldsig#"
    xmlns:wsu="http://docs.oasis-open.org/wss/2004/01/oasis-200401-wss-wssecurity-utility-1.0.xsd">

    <wsu:Timestamp wsu:Id="TS-1001">
        <wsu:Created>2026-11-27T02:00:00Z</wsu:Created>
        <wsu:Expires>2026-11-27T02:05:00Z</wsu:Expires>
    </wsu:Timestamp>

    <wsse:BinarySecurityToken
        wsu:Id="X509-1"
        ValueType="http://docs.oasis-open.org/wss/2004/01/oasis-200401-wss-x509-token-profile-1.0#X509v3"
        EncodingType="http://docs.oasis-open.org/wss/2004/01/oasis-200401-wss-soap-message-security-1.0#Base64Binary">BASE64_CERT_EXAMPLE</wsse:BinarySecurityToken>

    <ds:Signature>
        <!-- SignedInfo, SignatureValue, and KeyInfo must
             be generated by WSS4J per profile; never copy from examples. -->
    </ds:Signature>
</wsse:Security>
~~~

**This is not a complete transmittable SOAP security header.** `BASE64_CERT_EXAMPLE` is a placeholder, and there is no real `ds:SignedInfo`/`SignatureValue`. In production, WSS4J/crypto providers handle canonicalization, digests, XML signature references, and security tokens.

**Important:** a certificate appearing inside `BinarySecurityToken` is **not automatically trusted**. An attacker can embed their own self-signed certificate paired with a signature created by their own private key. The server must enforce **trust/allowlist/chain and authorized identity**, not merely check whether "the signature verifies against the embedded public key".

### 6.3. XML Signature Wrapping

A dangerous class of XML attacks is **signature wrapping**: a request contains one validly signed element while the endpoint processes a different element due to XML structure, ID, or QName manipulation.

Defenses:

1. Use a maintained WSS4J/XML security library; never hand-roll signature verification.
2. Verify that the signed elements are **the exact** SOAP Body/Headers consumed by business logic.
3. Reject duplicate IDs, unexpected namespaces, suspicious references, or structurally invalid XML.
4. Combine schema validation with XML resource limits.
5. Test with a valid signer where an attacker injects a duplicate Body or same-named element.

Merely seeing `ds:Signature` does not guarantee the elements consumed by the app were protected.

## 7. WS-Security XML Encryption: Recipient's Key, Not Sender's Key

If a SOAP Body carries data that must stay confidential even across a gateway or inside a message queue, use **XML Encryption** under WS-Security.

Simple model:

~~~mermaid
sequenceDiagram
    participant C as SOAP client
    participant G as Gateway / intermediary
    participant S as Spring-WS backend
    C->>C: Retrieve S's public encryption certificate
    C->>C: Encrypt selected SOAP content
    C->>G: SOAP containing xenc:EncryptedData
    G->>S: Forward SOAP message
    S->>S: Decrypt with private decryption key
    S->>S: Validate signature / schema / permissions
~~~

In standard hybrid encryption:

1. The sender generates a symmetric session key for the payload.
2. The sender uses the **intended recipient's** public key under a supported key-transport/wrapping algorithm to protect the session key.
3. The SOAP message carries the corresponding XML Encryption elements.
4. Only the holder of the matching private decryption key can decrypt the protected parts, unless the key is compromised or policy shares access with additional recipients.

**The public encryption certificate may be distributed to clients; the private decryption key must remain on the recipient side.** Never send the server's private key to clients so they can encrypt data.

### 7.1. How Do Signing and Encryption Differ?

| Task | Sender Key | Receiver Key | Goal |
| --- | --- | --- | --- |
| Client signs SOAP Body | **Client private signing key** | Client public signing cert so server verifies | Integrity / signer authentication |
| Client encrypts SOAP Body to server | Server **public encryption cert** | **Server private decryption key** | Confidentiality for intended recipient |
| Server signs SOAP response | **Server private signing key** | Server public signing cert so client verifies | Integrity / response authenticity |
| Server encrypts SOAP response for client | Client **public encryption cert** | **Client private decryption key** | Response confidentiality for client |

A design *can* share one identity across TLS and SOAP security, yet that **does not mean** sharing one private key is a good choice. Governance typically recommends separating keys by purpose, owner, access permissions, lifecycle, and policy.

### 7.2. Why SOAP Encryption Does Not Replace Signing

Encryption protects confidentiality of encrypted parts, yet does not prove who sent the message, does not prevent replay, and may not provide all integrity/authenticity properties required by contract. Use authenticated encryption algorithms where appropriate alongside signatures/signed-parts per **WS-SecurityPolicy**.

When securing SOAP:

- Specify explicitly **which parts to sign**, **which parts to encrypt**, their order, and algorithms.
- Identify **which certificate/key** is for encryption vs signing.
- Protect WS-Addressing `To`/`Action`, Timestamp, or other headers relied upon for routing/security.
- Never assume encrypting `Body` keeps outer headers confidential or tamper-proof.
- For attachments/MTOM, verify WS-Security attachment-protection profiles rather than assuming encrypting the XML Body encrypts binary MIME parts.

### 7.3. Can a Gateway Route When the Body Is Encrypted?

If a gateway must inspect business fields inside the Body to route, end-to-end Body encryption prevents it from doing so. Design routing around:

- HTTP host/path.
- `SOAPAction` or WS-Addressing `Action`/`To` per policy.
- Integrity-protected non-sensitive metadata.
- WSDL-aligned operation identification.

**Never decrypt at the gateway just to route** while claiming the backend has end-to-end confidentiality, unless the gateway intentionally resides inside the payload-reading trust boundary.

## 8. Key Ownership Matrix: Four Easily Confused Roles

Suppose organization **Acme** is the client calling **Payments** server via a gateway. A key-separated architecture looks like:

| Purpose | Private Key Owner | Which Party Needs the Certificate? | Where Configured |
| --- | --- | --- | --- |
| Gateway TLS server | Gateway operator | Acme client must trust gateway cert/CA | TLS listener and HTTP client trust |
| Acme mTLS client | Acme client | Gateway verifies Acme cert/CA | Client TLS key manager; gateway trust policy |
| Acme SOAP signing | Acme signer/HSM | Payments server verifies Acme signing cert | WSS4J client sign; server signature validation |
| Payments SOAP decryption | Payments backend/HSM | Acme client holds Payments public encryption cert | WSS4J client encrypt; backend decrypt |

These rows do not necessarily mean **four legal entities** or four independent CAs; they represent **four cryptographic roles**. Signing or encrypting SOAP responses uses the mirror pairs in the reverse direction.

### 8.1. Secure Key-Exchange Workflow

~~~text
1. Payments provides:
   - public server TLS certificate/CA via valid PKI
   - public SOAP encryption certificate with verified fingerprint

2. Acme provides:
   - public client TLS certificate or CA via onboarding workflow
   - public SOAP signing certificate approved by Payments

3. Acme retains:
   - private TLS client key
   - private SOAP signing key

4. Payments / gateway retains:
   - private server TLS key at the TLS terminator
   - private SOAP decryption key at the authorized backend

5. Neither party sends a private key to a partner just so the partner can verify.
~~~

Sending **public certificates via unverified email** can trick a partner into trusting an attacker's public key. For enterprise onboarding, verify certificate fingerprints, chains, and ownership over an independent trusted channel.

### 8.2. What If One Certificate Serves Multiple Purposes?

An X.509 certificate can carry KeyUsage/EKU and provider support for multiple purposes, yet **reusing a TLS key for SOAP signing/decryption** widens compromise blast radius and prevents independent rotation.

Before deciding to reuse:

1. Verify the certificate permits the respective cryptographic operations per policy.
2. Check which purpose the CA issued the certificate for.
3. Evaluate where the private key must reside: gateway, backend, client, HSM.
4. Evaluate backups, auditing, access separation, and rotation schedules.
5. Confirm partners support the selected certificate/key profile and algorithms.

**Sharing the same key pair is not a prerequisite for TLS and WS-Security to work together.**

## 9. KeyUsage, ExtendedKeyUsage, SAN, and Algorithms

X.509 certificates use extensions to constrain purpose:

| Attribute | Example | Meaning Across the Two Layers |
| --- | --- | --- |
| `keyUsage.digitalSignature` | Bit permitting digital signatures | Applies to TLS handshake signing or SOAP signing per profile |
| `keyUsage.keyEncipherment` | Applies to encipherment in some RSA schemes | Do not apply mechanically to all modern TLS algorithms |
| `keyUsage.keyAgreement` | Used for key-agreement schemes | Depends on algorithm and profile |
| `extendedKeyUsage.serverAuth` | TLS Web Server Authentication | Typically required for TLS server certs |
| `extendedKeyUsage.clientAuth` | TLS Web Client Authentication | Typically required for mTLS client certs |
| `subjectAltName (SAN)` | `DNS:api.example.test` | TLS server hostname verification |
| `basicConstraints` | `CA=true` on CA certificates | Distinguishes CA from end-entity certificates |
| `notBefore` / `notAfter` | Validity window | Enforced by both trust policies |
| Certificate policy OID | Per enterprise PKI | Can constrain identity/issuance type |

**Do not assume a SOAP signing cert must have `serverAuth` or a SAN matching an HTTP hostname.** A SOAP signer may be an enterprise business principal rather than a web server; WS-Security trust mapping must be defined separately.

Conversely, a TLS server cert carrying `DNS:api.example.test` is not authorized to decrypt SOAP messages simply because the hostname matches.

### 9.1. Consequences of Using the Wrong EKU

Suppose a partner hands you a certificate with only `clientAuth` and says "just use it as the TLS server cert". TLS clients can reject it for invalid purpose. Instead of disabling checks, request a certificate issued for the right purpose and policy.

A SOAP signing validator may enforce different EKU/identity rules than JSSE's TLS trust manager; **never assume that because JSSE accepted a cert, WSS4J will too—or vice versa**.

### 9.2. Algorithms and Crypto Agility

Profiles may use RSA, ECDSA, RSA-PSS, SHA-256, or other algorithms depending on Java, XML Signature, and WSS4J stack support. Do not pick an algorithm just because "`keytool` can generate it":

- TLS 1.2/1.3 has its own cipher suites and signature algorithms.
- XML Signature has its own algorithm identifiers and canonicalization rules.
- XML Encryption has its own content and key-encryption mechanisms.
- FIPS or organizational security baselines may disallow certain algorithms.
- Java/.NET partners may differ in algorithm support.

Never use SHA-1/MD5 or weak algorithms for new signatures merely for convenience unless governed by a strict exception process; upgrade profiles wherever possible. **Interoperability must never be achieved by disabling signature verification or trusting all certificates.**

## 10. Truststores: "Signed by a CA" Does Not Equal "Authorized to Transact"

A TLS client may trust a public CA to verify `api.example.test`. A SOAP receiver may be allowed to accept **only a registered set of signing partners** per contract.

### 10.1. Two Trust Policy Layers

~~~text
TLS trust:
  - Valid CA chain?
  - Hostname matches SAN?
  - Right EKU and validity?
  - Certificate revocation/pinning policy?

SOAP signing trust:
  - Signature verifies right signed parts?
  - Certificate chain/trust anchor accepted?
  - Fingerprint/issuer/subject/partner mapping matches policy?
  - Principal authorized for operation/resource?
  - Timestamp and replay policy satisfied?
~~~

Never treat importing a broad root CA into the WS-Security crypto truststore as authorizing **every certificate ever issued by that CA**. Depending on your threat model, enforce fingerprint allowlists, subject/issuer/serial constraints, certificate policies, or trusted identity mappings **alongside** business-layer authorization.

### 10.2. Partner Self-Signed Certificates

In some enterprise integrations, a partner uses a self-signed certificate and delivers its public cert via onboarding. You can configure **explicit trust/pinning** within the contract scope, provided you:

- Verify the fingerprint over an independent channel.
- Track expiration and rotation.
- Never unconditionally import certificates carried inside SOAP messages.
- Keep staging trust separate from production trust.
- Enforce signer identity mapping and operation authorization.

A self-signed certificate is **not automatically trusted** just because its own signature verifies.

### 10.3. Certificate Revocation

A certificate can be revoked before `notAfter` due to key compromise, partner offboarding, or PKI changes. Revocation checking via CRL/OCSP or enterprise controls is part of policy; **never assume every JSSE/WSS4J setup enables revocation checks by default**.

When choosing fail-open vs fail-closed if OCSP/CRL is unreachable, evaluate impacts on:

- System availability.
- Risk of accepting a revoked certificate.
- Latency/timeouts and caching of revocation responses.
- Audit/compliance and partner SLAs.

Never write a "check certificate expiry date" check and call trust validation complete.

## 11. TLS Server with Spring Boot: Keystores and HTTPS Listeners

In Spring Boot, when the embedded server directly terminates HTTPS, TLS can be configured via properties such as:

~~~properties
# application.properties - illustrative, never store real secrets in source
server.port=8443
server.ssl.enabled=true
server.ssl.key-store=classpath:tls/server-tls.p12
server.ssl.key-store-type=PKCS12
server.ssl.key-alias=server-tls
server.ssl.key-store-password=INJECT_FROM_SECRET_MANAGER
~~~

**This is an explanatory configuration sample.** Replace `INJECT_FROM_SECRET_MANAGER` with an appropriate external secrets mechanism; never commit passwords to Git. In container environments, mount private key files from a secret volume or protected PKI/key manager rather than packaging them into a JAR.

`server.ssl.*` properties configure the **transport server** when Spring Boot owns the TLS listener. They **do not** cause `Wss4jSecurityInterceptor` to automatically use that keystore to sign or decrypt SOAP messages.

### 11.1. mTLS on a Spring Boot Server

If the application server itself requires client certificates:

~~~properties
server.ssl.client-auth=need
server.ssl.trust-store=classpath:tls/allowed-client-ca.p12
server.ssl.trust-store-type=PKCS12
server.ssl.trust-store-password=INJECT_FROM_SECRET_MANAGER
~~~

`client-auth=need` mandates a client certificate during the TLS handshake per servlet container/SSL stack behavior. If TLS terminates at a gateway rather than Spring Boot, setting these properties on the backend **will not make the gateway demand a client certificate**. Configure mTLS at the actual **TLS-terminating peer**.

Setting `client-auth=want` (optional) is not equivalent to `need` (mandatory) and does not replace application enforcement if the endpoint is restricted to authenticated clients.

### 11.2. Separating Server TLS Keys from SOAP Server Private Keys

~~~text
TLS:
  server.ssl.key-store -> tls/server-tls.p12
  alias -> server-tls

SOAP message security:
  WSS4J decryption/signature crypto -> wssec/server-message.p12
  alias -> soap-server-decryption / soap-server-signing
~~~

Both files may use PKCS12 yet serve two **independent mechanisms**. Some enterprise environments use HSMs with no local `.p12` files; the role-separation principle still holds.

## 12. TLS on a Spring-WS Client: Configure the Message Sender

When `WebServiceTemplate` calls an HTTPS endpoint, the **HTTP message sender** opens the TLS connection. Never assume Spring Boot server `server.ssl.key-store` properties automatically configure outbound SOAP clients.

Components:

~~~text
WebServiceTemplate
   |
   +-- JAXB Marshaller / Unmarshaller
   |
   +-- ClientInterceptor(s)
   |      +-- WSS4J: sign / encrypt / verify responses
   |
   +-- WebServiceMessageSender
          +-- HTTP client / TLS provider
                +-- Trust managers: verify remote TLS server
                +-- Key managers: select mTLS client certificate
                +-- Hostname verification / timeouts
~~~

### 12.1. Example Building an `SSLContext` with JSSE

Java snippet illustrating the distinct roles of the two stores:

~~~java
package example.integration.tls;

import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.KeyStore;
import java.security.SecureRandom;
import javax.net.ssl.KeyManagerFactory;
import javax.net.ssl.SSLContext;
import javax.net.ssl.TrustManagerFactory;

public final class ClientTlsContextFactory {

    public static SSLContext create(
            Path clientKeyStoreFile,
            char[] clientKeyStorePassword,
            Path serverTrustStoreFile,
            char[] serverTrustStorePassword)
            throws Exception {

        KeyStore clientKeys = KeyStore.getInstance("PKCS12");
        try (InputStream in =
                     Files.newInputStream(clientKeyStoreFile)) {
            clientKeys.load(in, clientKeyStorePassword);
        }

        KeyManagerFactory kmf = KeyManagerFactory.getInstance(
                KeyManagerFactory.getDefaultAlgorithm());
        kmf.init(clientKeys, clientKeyStorePassword);

        KeyStore serverTrust = KeyStore.getInstance("PKCS12");
        try (InputStream in =
                     Files.newInputStream(serverTrustStoreFile)) {
            serverTrust.load(in, serverTrustStorePassword);
        }

        TrustManagerFactory tmf = TrustManagerFactory.getInstance(
                TrustManagerFactory.getDefaultAlgorithm());
        tmf.init(serverTrust);

        SSLContext context = SSLContext.getInstance("TLS");
        context.init(
                kmf.getKeyManagers(),
                tmf.getTrustManagers(),
                new SecureRandom());
        return context;
    }
}
~~~

This is an **SSLContext factory**, not a complete message sender setup, and it **does not automatically attach the context to `WebServiceTemplate`**. Exceptions and imports are simplified; password chars must come from an external secret source, never hard-coded.

To finish wiring:

1. Pick an HTTP client implementation compatible with your Spring-WS version (e.g., HttpComponents-based or JDK HTTP sender).
2. Configure that exact `SSLContext` on the sender's **connection manager / SSL socket factory** per the implementation's API/version.
3. Keep **hostname verification enabled**.
4. Configure connect/read/request timeouts and redirect policies.
5. Attach the sender to `WebServiceTemplate` via the appropriate setter/auto-configuration.
6. Test against a real TLS endpoint with valid/mismatched-SAN server certs and with/without mTLS client certs.

**Never use global `setDefaultSSLSocketFactory(...)` or a trust-all manager as a quick fix**: JVM-wide settings affect unrelated HTTP clients and destroy trust boundaries.

### 12.2. Clients Needing Only HTTPS Without mTLS

If the server **does not require a client certificate**, the outbound client typically needs only **trust managers** to verify the server certificate. You do not need to supply a `KeyManagerFactory` with a private key.

In the snippet above, `clientKeys` is needed only for **mTLS client authentication** or TLS modes requiring a key manager. For server-auth HTTPS only, pass `null` for key managers and configure trust managers per policy.

### 12.3. TLS Client Aliases

A single keystore can hold multiple private-key entries:

~~~text
client-tls.p12
  alias: partner-a-mtls
  alias: partner-b-mtls
~~~

The TLS provider picks a certificate based on key type, CA hints, and algorithms. If the client must present a specific alias per partner, configure an explicit key manager / certificate selection mechanism rather than assuming "first alias" is always picked. Verify the certificate **actually sent** in the TLS handshake.

## 13. Spring-WS/WSS4J: Crypto for SOAP Messages Is a Separate Configuration

For message signing and encryption, Spring-WS typically integrates Apache WSS4J via:

~~~java
org.springframework.ws.soap.security.wss4j2.Wss4jSecurityInterceptor
~~~

**WSS4J `Crypto`** is an abstraction accessing key/certificate and trust material for WS-Security; it is **not** Java's `SSLContext` or HTTP TLS trust manager.

| WSS4J Operation | Material Needed | Goal |
| --- | --- | --- |
| `Signature` securement | Private signing key + certificate chain | Sign SOAP request/response |
| `Signature` validation | Trusted signer public certificate/chain | Verify signature and signer identity |
| `Encrypt` securement | Recipient's public encryption certificate | Encrypt selected SOAP elements |
| `Encrypt` validation/decryption | Recipient's private decryption key | Decrypt received message |
| `Timestamp` validation | Time and policy; no TLS cert needed | Verify freshness |
| `UsernameToken` validation | Shared secret/callback per profile | Authenticate token, nonce/replay |

### 13.1. Example WSS4J Server Configuration for Signature Verification

A Spring-WS app can define an inbound interceptor:

~~~java
package example.payments.ws;

import org.apache.wss4j.common.crypto.Crypto;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.ws.soap.security.wss4j2.Wss4jSecurityInterceptor;

@Configuration
public class InboundMessageSecurityConfig {

    @Bean("inboundSignatureValidator")
    public Wss4jSecurityInterceptor inboundSignatureValidator(
            Crypto approvedPartnerSigningTrust) {

        Wss4jSecurityInterceptor interceptor =
                new Wss4jSecurityInterceptor();

        interceptor.setValidationActions(
                "Signature Timestamp");
        interceptor.setValidationSignatureCrypto(
                approvedPartnerSigningTrust);

        return interceptor;
    }
}
~~~

**Meaning:** `Crypto approvedPartnerSigningTrust` is an application-created trust/crypto implementation registered in the Spring context, **not the default TLS truststore**. Configure it to validate signer certificates against the partner's PKI/allowlist.

This snippet specifies only two validation actions. For production, also:

- Register the interceptor in the **Spring-WS `EndpointInterceptor` chain**.
- Configure signature parts, time bounds, and other WS-SecurityPolicy requirements.
- Enforce that the principal/certificate identity is authorized for the operation.
- Enforce nonce/replay policy if tokens, MessageIDs, or signature replay rules apply.
- Configure WS-Security Fault responses, safe logging, and secret protection.
- Test both valid signed messages and signed messages with untrusted certificates.

**Important:** `setValidationActions("Signature Timestamp")` does not guarantee `Body`/`Timestamp` were signed per policy; verify **exact signed references/parts**. APIs vary across Spring-WS/WSS4J versions—confirm at compile time.

### 13.2. Registering the Interceptor on the SOAP Server

~~~java
import java.util.List;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Configuration;
import org.springframework.ws.config.annotation.EnableWs;
import org.springframework.ws.config.annotation.WsConfigurer;
import org.springframework.ws.server.EndpointInterceptor;
import org.springframework.ws.soap.security.wss4j2.Wss4jSecurityInterceptor;

@Configuration
@EnableWs
public class SoapServerConfigurer implements WsConfigurer {

    private final Wss4jSecurityInterceptor security;

    public SoapServerConfigurer(
            @Qualifier("inboundSignatureValidator")
            Wss4jSecurityInterceptor security) {
        this.security = security;
    }

    @Override
    public void addInterceptors(
            List<EndpointInterceptor> interceptors) {
        interceptors.add(security);
    }
}
~~~

A WSS4J bean defined in Spring yet **absent from the active endpoint mapping's interceptor chain** provides zero protection to those requests. If the application defines multiple `EndpointMapping` beans, SOAP servlets, or contexts, test every entry path.

### 13.3. SOAP Client Side: Signing Requests

**Skeleton configuration**, assuming `Crypto ownSigningCrypto` accesses the client's private key and chain:

~~~java
import org.apache.wss4j.common.crypto.Crypto;
import org.springframework.ws.soap.security.wss4j2.Wss4jSecurityInterceptor;

Wss4jSecurityInterceptor outboundSigner =
        new Wss4jSecurityInterceptor();

outboundSigner.setSecurementActions(
        "Timestamp Signature");
outboundSigner.setSecurementUsername(
        "partner-soap-signing");
outboundSigner.setSecurementSignatureCrypto(
        ownSigningCrypto);

// Also configure a private-key password/key callback,
// signature parts, algorithms, and policies per WSS4J version.
~~~

`setSecurementUsername` in a `Signature` context selects the **key alias**, not an HTTP username or `wsse:UsernameToken` unless `UsernameToken` is in `securementActions`.

The client must configure a **private-key password callback** or key source so WSS4J can unlock the private key. Never embed private key passwords in source code or SOAP Headers.

### 13.4. SOAP Client Side: Encrypting for the Server's Certificate

~~~java
// Sketch of WS-Security properties, not complete code.
outboundSecurity.setSecurementActions(
        "Timestamp Signature Encrypt");
outboundSecurity.setSecurementSignatureCrypto(
        ownSigningCrypto);
outboundSecurity.setSecurementEncryptionCrypto(
        recipientPublicCrypto);
outboundSecurity.setSecurementEncryptionUser(
        "payments-soap-encryption");
~~~

`recipientPublicCrypto` supplies the server's public encryption certificate; alias `payments-soap-encryption` resolves inside WSS4J's cert store. The client never needs—and must never hold—Payments' private decryption key just to encrypt outbound messages to Payments.

In production code, `outboundSecurity` must include full signing alias/password callbacks, XML parts, encryption algorithms, key-transport methods, and policy settings. **Never change `Signature`/`Encrypt` order arbitrarily**; profiles often require a fixed order and interoperability testing.

### 13.5. Outbound SOAP Security Does Not Automatically Apply to `WebServiceTemplate`

~~~java
import org.springframework.ws.client.core.WebServiceTemplate;
import org.springframework.ws.client.support.interceptor.ClientInterceptor;

WebServiceTemplate client = new WebServiceTemplate();
client.setMarshaller(jaxbMarshaller);
client.setUnmarshaller(jaxbMarshaller);
client.setInterceptors(new ClientInterceptor[] {
        outboundSigner
});
~~~

`jaxbMarshaller` and `outboundSigner` are application-configured beans. **Server-side `WsConfigurer.addInterceptors(...)` does not register interceptors on SOAP clients.** Conversely, outbound WSS4J settings do not configure HTTPS transport unless the message sender holds an appropriate `SSLContext`.

When both client request signing/encryption and response validation/decryption are required, configure the client security interceptor for **both outbound and inbound directions** per WSDL/WS-SecurityPolicy.

## 14. WSS4J Merlin and Keystores: Roles by Path

Apache WSS4J provides `Crypto` implementations like Merlin to access key/certificate material via Java keystores/truststores. A Merlin configuration might define properties like:

~~~properties
# Configuration pattern only; contains NO real secrets.
org.apache.wss4j.crypto.provider=org.apache.wss4j.common.crypto.Merlin
org.apache.wss4j.crypto.merlin.keystore.type=pkcs12
org.apache.wss4j.crypto.merlin.keystore.file=/run/secrets/soap-signing.p12
org.apache.wss4j.crypto.merlin.keystore.alias=partner-soap-signing
org.apache.wss4j.crypto.merlin.keystore.password=SECRET_INJECTED_AT_RUNTIME
~~~

This illustrates **WSS4J Merlin property patterns**, not advice to commit passwords into files. In production, use **runtime injection, `KeyStore` loading, or crypto providers** suited to your version. With HSM/PKCS#11, provider and key-access setup differ completely from file-based PKCS12.

A signer trust configuration can use a dedicated truststore:

~~~properties
org.apache.wss4j.crypto.provider=org.apache.wss4j.common.crypto.Merlin
org.apache.wss4j.crypto.merlin.truststore.type=pkcs12
org.apache.wss4j.crypto.merlin.truststore.file=/run/secrets/approved-soap-signers.p12
org.apache.wss4j.crypto.merlin.truststore.password=SECRET_INJECTED_AT_RUNTIME
~~~

**The keystore holding your private signing key** and **the truststore holding signer trust anchors/public certs** can be two distinct stores because they serve opposite parties and purposes.

### 14.1. With a Public Cert in the SOAP Header, Do We Still Need a Separate Truststore?

Yes. A signature verifier may extract the signer certificate directly from `BinarySecurityToken`, yet it must still verify whether that certificate/chain **is accepted by the organization**. If the server only verifies math against the public key sent inside the message without checking trust and identity, an attacker can generate their own key pair and sign forged requests.

Trust material can be a CA, a certificate pin, or a partner-specific trust policy. **Never trust any public certificate merely because it arrived in the message.**

### 14.2. One Store Holding Multiple Private Keys

~~~text
soap-keys.p12
  alias client-soap-sign
    private key + certificate chain
  alias client-soap-decrypt
    private key + certificate chain
  alias partner-soap-encrypt
    trusted public certificate only
~~~

One physical store can contain these entries, yet **never treat all aliases as sharing the same permissions**. Signing code must never accidentally pick a decryption key; separate crypto/trust policies and access controls whenever feasible.

### 14.3. Keys Stored in an HSM or Cloud KMS

With an HSM, private keys may **never be exported to a file**. WSS4J `Crypto`/Java providers must invoke signing and decryption through the provider, while public certificates can still be distributed for verification and encryption.

Never assume an arbitrary cloud KMS directly supports XML Signature/Encryption out of the box. Verify:

- Signing algorithms, padding, and hashes supported by the provider.
- Compatibility with JCA/JCE and your WSS4J version.
- Latency, concurrency, and key selection.
- Quotas, auditing, HA/failover, and rotation.
- Behavior when the HSM/KMS is unavailable.

Without verifying these, swapping `.p12` for an "HSM key" can break SOAP Signatures even while TLS keeps working normally.

## 15. XSD, WSDL, and WS-SecurityPolicy: The Business Contract Does Not Automatically Declare Keys

In a **contract-first** architecture:

1. **XSD** defines the SOAP Body structure and business types such as `SubmitPaymentRequest`, `amount`, and `currency`.
2. **WSDL** describes operations, messages, SOAP bindings, and the transport endpoint (`soap:address`).
3. **WS-SecurityPolicy** or a security integration spec defines signature/encryption requirements, token types, algorithm suites, signed/encrypted parts, timestamps, certificate trust, and related rules.

A valid XSD does not automatically tell clients to sign XML. A WSDL advertising `soap:address location="https://..."` does not imply messages must carry `wsse:Security`.

### 15.1. Example Contract-First SOAP Body

~~~xml
<p:SubmitPaymentRequest
    xmlns:p="urn:example:payments:v1">
    <p:paymentRequestId>PAY-1001</p:paymentRequestId>
    <p:amount>250000</p:amount>
    <p:currency>VND</p:currency>
</p:SubmitPaymentRequest>
~~~

This element undergoes schema validation. A valid SOAP Signature must protect the **exact SOAP Body processed by the application**, not a decoy XML copy tucked inside a Header.

### 15.2. Example Policy in Integration Prose

A contract spec might state:

~~~text
Transport:
  - HTTPS TLS per enterprise baseline
  - mTLS at gateway for registered partners

SOAP request:
  - WS-Security X.509 Signature
  - Sign SOAP Body and wsu:Timestamp
  - Timestamp TTL = 300 seconds, bounded future skew
  - Signature must verify against allowed partner certificates/CAs

SOAP response:
  - Server signs SOAP Body/Fault when required by policy
  - Client verifies response signing identity

Optional confidentiality:
  - Encrypt selected SOAP Body with recipient encryption cert

Business:
  - paymentRequestId prevents duplicate transaction posting
~~~

This is an **illustrative profile** for discussion, not Spring-WS defaults. Both parties must align on **algorithms, identity mapping, acceptance/failure behavior, rotation, and environments** before going live.

### 15.3. Why Does JAXB Not Care About TLS Private Keys?

A JAXB marshaller converts Java objects into XML payloads. It does not control TLS handshakes, select truststores, create SOAP Signatures, or protect certificate chains.

A client pipeline:

~~~mermaid
flowchart LR
    O["JAXB object"] --> M["Jaxb2Marshaller -> XML Body"]
    M --> W["WSS4J -> Signature/Encryption"]
    W --> H["HTTP message sender"]
    H --> T["TLS / mTLS"]
    T --> R["Remote SOAP service"]
~~~

This is a diagram of responsibility layers, not a guarantee that every provider serializes steps in this exact order. **Marshaller, WS-Security interceptor, and HTTP TLS sender are three separately configured components.**

## 16. Which Certificate Is Presented When the SOAP Server Returns a Response?

If the server signs responses, it needs the **server-side private SOAP signing key**, and the client must validate the server's public signing certificate per trust policy.

If the response is encrypted for the client, the server needs the **client-side public SOAP encryption certificate**; the client decrypts using the **client-side private decryption key**.

~~~text
Client -> server request:
  SIGN: client private signing key
  VERIFY: server trusts client signing certificate

  ENCRYPT: server public encryption certificate
  DECRYPT: server private decryption key

Server -> client response:
  SIGN: server private signing key
  VERIFY: client trusts server signing certificate

  ENCRYPT: client public encryption certificate
  DECRYPT: client private decryption key
~~~

**Never infer the response SOAP signing identity from `soap:address` or the server TLS certificate.** Some deployments terminate TLS at a gateway while the backend signs SOAP responses with its own separate certificate.

### 16.1. SOAP Faults May Also Require Signatures

If the contract mandates signed SOAP responses, examine the **SOAP Fault** path too:

- A Fault generated by the backend before returning through the gateway.
- A Fault generated by the security interceptor when request validation fails.
- A Fault/error generated by an HTTP gateway outside the SOAP stack.
- Not every HTTP error carries a valid SOAP Envelope capable of being signed.

A client must not treat any HTTP 500 as a signed SOAP Fault just because the status is 500. Parse the SOAP Envelope, inspect `wsse:Security`, and validate signatures/Faults per policy.

### 16.2. Never Assume the Response Signing Cert Matches the Server TLS Cert

Suppose:

~~~text
HTTPS host = api.example.test
TLS server cert = gateway-tls.example.test
SOAP response signing cert = payments-soap-signer
~~~

This is a completely valid design. The client needs **two distinct checks**:

1. TLS: endpoint URL, chain, SAN, EKU, and trust policy.
2. WS-Security: valid SOAP signature, authorized signer certificate/identity, right signed parts, and freshness/replay policy.

Never check only that a certificate subject matches `CN=...` and trust both mechanisms from that alone.

## 17. When a Gateway Modifies SOAP, Where Can Signatures Break?

After terminating TLS, a gateway may:

- Add or strip SOAP Headers.
- Rewrite `wsa:To` or `wsa:Action` for routing.
- Alter prefixes, canonicalization-sensitive structures, or XML namespaces.
- Inject a correlation ID.
- Re-serialize XML through another SOAP stack.
- Compress/decompress MIME/MTOM payloads.

Some XML changes are purely representational and survive canonicalization; others **alter signed elements** and break signature verification.

### 17.1. Distinguish Three Regions

| Region | Who Owns Protection? | Risk |
| --- | --- | --- |
| TLS framing / HTTP headers | TLS peer, gateway, HTTP stack | TLS termination ends original channel protection |
| Signed SOAP Header/Body | XML Signature and WS-Security validator | Modifying signed elements breaks the signature |
| **Unsigned** SOAP Header/Body | Application policy; may need signing | Can be altered while the signature still validates |

Never fix signature failures by **removing the SOAP Body from signed parts** so a gateway can freely rewrite it. Instead, configure the gateway to leave protected parts untouched, or explicitly adjust trust boundaries and contracts with the partner.

### 17.2. Should the Gateway Terminate and Re-Sign?

In some architectures, a gateway is authorized to:

1. Verify the client's inbound signature.
2. Apply policies and transform the message.
3. Apply a **new signature using the gateway's identity** for downstream.

Here, the backend verifies the **gateway's signing identity** rather than the client's original signature on the transformed message, unless an explicit origin-attestation mechanism is preserved.

This is a distinct **trust model change**. Audit it, forward the authenticated client identity downstream in a tamper-proof way, and never describe re-signing as an "intact end-to-end signature".

## 18. Managing Certificate and Key Lifecycles

Certificates expire; private keys can leak; algorithms get deprecated; partners rotate certificates when switching CAs or organizations.

If a system collapses every role onto a single key pair, **every certificate change** risks disrupting TLS, SOAP signing, and decryption all at once.

### 18.1. Build a Role-Based Inventory

| Attribute to Track | Example |
| --- | --- |
| Service/partner | `orders-soap-prod` / `partner-A` |
| Role | `tls-server`, `mtls-client`, `soap-sign`, `soap-decrypt` |
| Alias or key ID | `soap-signing-2026-11` |
| Certificate fingerprint (SHA-256) | Public certificate hash string, not a password |
| Issuer/subject/SAN | For identity mapping and diagnostics |
| `NotBefore` / `NotAfter` | Expiration tracking |
| EKU/KeyUsage/algorithm | Policy compliance check |
| Private key store | HSM, secret manager, keystore volume |
| Trust distribution | Which partners/gateways/backends/clients updated? |
| Rotation owner/runbook | Who executes and how to roll back? |
| Revocation process | Compromise response procedure |

Never record private keys or passwords in an inventory. **Public certificate fingerprints** are convenient for cross-checking, yet still require a trusted distribution channel.

### 18.2. Two-Phase Rotation Workflow

Example rotating a SOAP signing certificate from `sign-v1` to `sign-v2`:

~~~mermaid
flowchart TD
    A["Issue v2 key/cert"] --> B["Distribute v2 public cert to verifiers"]
    B --> C["Accept both v1 and v2 during overlap"]
    C --> D["Switch signer to v2 private key"]
    D --> E["Monitor signature success/failure"]
    E --> F["Stop accepting v1 after safe window"]
    F --> G["Revoke/destroy v1 key per policy"]
~~~

For **SOAP encryption certificates**, senders may still encrypt to `v1` public cert while the backend switches to `v2` private key. Dropping `v1` private key too early leaves queued or retried messages unreadable.

Account for:

- Queue message retention times.
- Client retry windows.
- Timing when both sides switch to the new public encryption cert.
- Backend ability to retain the **old decryption key** during a controlled transition.
- Cutoffs for retiring, destroying, and revoking old keys.

**Signing key rotation** and **encryption key rotation** have different overlap needs: signing verifiers temporarily trust both old and new certs, whereas encryption receivers retain old private keys to decrypt legitimate older payloads.

### 18.3. TLS Rotation and SOAP Key Rotation Need Separate Schedules

An organization might rotate TLS certs every 60–90 days while SOAP signing certs follow an enterprise PKI schedule. **Never couple the two schedules** merely because both use X.509.

During rotation:

1. Monitor each certificate's expiry per role.
2. Check verifier truststores and distribution lead times.
3. Test TLS handshakes and SOAP verification/decryption independently.
4. Verify aliases and secret access after rollout.
5. Plan rollbacks that never resurrect a key revoked for compromise.

### 18.4. Private Key Compromise Incidents

If a client's private SOAP signing key is compromised:

- An attacker can forge SOAP Signatures under that identity within trust/authorization bounds.
- Rotating the **TLS server certificate** does not fix a compromised SOAP signing key.
- Revoke/disable the signer identity, update trust, audit logs, review transactions, and issue a fresh key.

If a private TLS server key is compromised:

- Prioritize rotating the TLS cert/key, check all services sharing that key, revoke per policy, and investigate impersonation risk.
- A separate SOAP Signature key may remain intact, yet assess whether broader host compromise occurred.

**Separating keys shrinks blast radius**, though it does not replace auditing HSM permissions, backups, logs, and infrastructure access.

## 19. Multi-Partner and Multi-Environment Systems

An enterprise integrates three banks via SOAP:

~~~text
bank-a-prod:
  tls-endpoint = https://a.bank.example/ws
  tls-CA = CA-A
  soap-signer = BANK-A-SIGN-2026

bank-b-prod:
  tls-endpoint = https://b.bank.example/ws
  tls-CA = CA-B
  soap-signer = BANK-B-SIGN-2026

bank-c-staging:
  tls-endpoint = https://test.c.bank.example/ws
  tls-CA = STAGING-CA-C
  soap-signer = C-STAGING-SIGN
~~~

Boundaries to preserve:

- **Staging truststores** must never accidentally be used in production.
- WSS4J signer trust for Bank A must never authorize calls on behalf of Bank B.
- One partner's private keys must never be exposed to flows targeting another partner.
- HTTP client pools/`SSLContext`s are selected per endpoint—never use global trust-all.
- Cert/alias/key rotations are versioned per partner and environment.
- Monitoring metadata must distinguish TLS connection errors from message-level security errors.

### 19.1. Trust Is More Than a Certificate Chain

Bank A's signing cert may be issued by a CA shared across many banks. The server must still **match the signer identity to Bank A** and its registered operations/tenants. A valid CA chain does not permit a signer to call `SubmitPayment` for every tenant.

### 19.2. Can Partner Configuration Be Selected Dynamically?

Yes, provided crypto/trust policy selection happens **before or inside controlled security validation**. Never pick a truststore from an unauthenticated `partnerId` string inside the SOAP Body, as an attacker can claim another partner's identity.

A sound design:

- Determine trusted entrypoint/context from transport/client identity where available.
- Validate the signer certificate against an approved trust set.
- Map certificate identity to an authenticated partner principal.
- Match the partner principal against the payload, operation, and tenant.

Never use `issuer CN contains "Bank"` or keystore filenames for authorization.

## 20. Classifying TLS, WS-Security, and Business Errors

An error described as "certificate invalid" can arise in **three completely different layers**:

1. **TLS handshake**: client untrusts server TLS cert, server rejects mTLS client cert, private key/certificate mismatch, or unsupported algorithm.
2. **SOAP WS-Security validation**: bad XML signature, untrusted signer cert, wrong recipient decryption key, missing signed parts, or invalid timestamp.
3. **Authorization / business logic**: valid cert and valid signature, yet principal lacks permission for the operation or transaction.

### 20.1. Error Table and Where to Handle Each

| Symptom | Affected Layer | SOAP Fault from Endpoint? | First Checks |
| --- | --- | --- | --- |
| `PKIX path building failed` on HTTPS call | Client TLS trust path | Usually **no** | Client truststore, server chain |
| `No subject alternative DNS name matching` | TLS server identity | No | TLS cert SAN, target URL |
| `bad_certificate` / client cert rejected | TLS/mTLS handshake | No | Gateway trust, EKU, client alias |
| Server cannot select TLS private key | TLS listener/keystore | No | `KeyStore` alias, password, private key entry |
| SOAP `wsse:FailedCheck` or signature validation error | WS-Security | Possibly a security-layer SOAP Fault | Signed parts, cert trust, algorithms |
| SOAP decryption failure | WS-Security | Possibly a SOAP Fault | Recipient cert/alias, private decryption key |
| SOAP signer cert expired | WS-Security trust/cert policy | Possibly a SOAP Fault | SOAP cert validity and policy |
| Timestamp expired | WS-Security freshness | Possibly a SOAP Fault | UTC/TTL/skew, signed Timestamp |
| SOAP request rejected for reused nonce | Replay validation | Possibly a SOAP Fault | Replay cache, key, cluster sync |
| JAXB unmarshalling failure | XML/schema/data binding | May generate SOAP Fault per handler | Root QName, XSD, JAXB classes |
| Principal unauthorized for `orderId` | Authorization / business | Possible contract business Fault | Authenticated identity, domain rules |
| HTTP 502 + HTML from gateway | HTTP transport / gateway | **Not** necessarily a SOAP Envelope | Gateway logs, upstream health |
| HTTP 404 before SOAP servlet | HTTP routing | No | URL, servlet mapping |

**Never catch every exception and throw "certificate invalid".** That masks JAXB errors, timeouts, and security misconfigurations, triggers pointless retries, and can leak infrastructure details.

### 20.2. Security SOAP Faults Differ from Handshake Exceptions

An **illustrative** SOAP 1.1 Fault:

~~~xml
<soap:Envelope
    xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/">
    <soap:Body>
        <soap:Fault>
            <faultcode>soap:Client</faultcode>
            <faultstring>Security validation failed</faultstring>
        </soap:Fault>
    </soap:Body>
</soap:Envelope>
~~~

This is not fixed Spring-WS output. WS-Security defines specific fault codes/profiles; SOAP 1.2 uses `Code`/`Reason`/`Detail` and a different HTTP binding. A security interceptor can emit a Fault **before the endpoint runs**, bypassing `SoapFaultMappingExceptionResolver` configured for business exceptions.

If the TLS handshake fails, the SOAP server **never receives or parses** the request, so do not expect a SOAP Fault explaining the client's SAN or EKU.

### 20.3. Which Errors Are Retryable?

- Expired TLS cert, SAN mismatch, or missing CA in truststore: **never** fixed by retrying the exact request.
- Invalid SOAP signature or untrusted signer: **never** retry indefinitely; fix the certificate, policy, clock, or signed payload.
- HTTP 503/timeout: may warrant bounded retries **only after evaluating operation idempotency**.
- Business rejection (insufficient funds, unauthorized): never retry blindly.

For payment operations, **never treat TLS/WS-Security success as proof the transaction committed**. Transport + message authentication are prerequisites, not confirmation of business completion.

## 21. Diagnosing "TLS Works Yet SOAP Signature Fails"

A frequent enterprise integration scenario:

~~~text
HTTPS connection: success
HTTP status: 500
Response: SOAP Fault "Security validation failed"
~~~

Because HTTPS succeeded, engineers often keep inspecting TLS keystores when the fault actually lies in **SOAP signing certificates, aliases, or signed parts**.

### 21.1. Layered Diagnostic Checklist

1. **HTTP transport:** what is the target URL? Does TLS terminate at a gateway or the backend?
2. **TLS server:** are server cert chain, SAN, EKU, and client truststore right?
3. **mTLS:** which client cert was presented, and did the gateway/backend verify it?
4. **SOAP Envelope:** SOAP 1.1 or 1.2? Do `Content-Type`, `SOAPAction`, and WSDL binding match?
5. **WS-Security Header:** are Signature, Timestamp, and tokens/certificates present per profile?
6. **Signer cert:** does the leaf public cert in token/`KeyInfo` match the partner, validity, and chain/trust?
7. **Signature references:** do signed parts cover the actual Body and Timestamp consumed by the app?
8. **Canonicalization:** did an intermediary or interceptor alter signed elements after signing?
9. **Encryption recipient:** was the right backend public cert, alias, algorithm, and key-transport policy used?
10. **Replay/timestamp:** is the message fresh, or was a nonce/MessageID replayed?
11. **Authorization:** was the signer mapped to the right principal/partner and authorized for the operation?
12. **Response:** does the client verify SOAP Faults, response signatures, and transport errors per contract?

If editing the TLS truststore leaves the SOAP Signature broken, that is not a WSS4J bug—re-check **certificate roles** at the right layer.

### 21.2. A Very Common Misconfigured Trio

~~~text
Spring Boot:
  server.ssl.key-store=/keys/gateway-tls.p12

WSS4J inbound:
  validationSignatureCrypto=/keys/partner-soap-trust.p12

WSS4J outbound:
  securementSignatureCrypto=/keys/backend-soap-sign.p12
~~~

**All three paths can be completely different** and completely right. If a developer swaps `validationSignatureCrypto` to `gateway-tls.p12` thinking "that's the server cert", partner signatures fail because that store does not trust the partner signer.

### 21.3. Certificate Imported Yet Signature Still Rejected

Common causes:

- Imported the **TLS server certificate** instead of the SOAP signer certificate.
- Right public cert yet missing CA chain or trust mapping.
- Private signing key mismatches the certificate embedded in the SOAP token.
- Signer certificate rotated while the verifier still lacks the new cert.
- Signature uses a disallowed or provider-unsupported algorithm.
- An intermediary altered the signed Body or headers.
- Signed-parts policy requires Body/Timestamp while the client signed a different element.
- Valid cert yet principal is unauthorized for the operation.
- WSS4J version/provider mismatch on WS-Security profiles.

## 22. Safely Inspecting Certificates and Keystores via CLI Tools

The commands below are **examples for engineers in authorized environments**; this lesson does not run commands or create/read private keys in the project. Never commit real keystore/secret files to repositories or attach them to public tickets.

### 22.1. Viewing Certificate Metadata Without Exporting Private Keys

~~~bash
openssl x509 -in public-cert.pem -noout -subject -issuer -dates -serial -fingerprint -sha256
~~~

Inspect SAN/KeyUsage/EKU via:

~~~bash
openssl x509 -in public-cert.pem -noout -text
~~~

When reading `-text`, inspect actual extensions rather than just the subject `CN`.

### 22.2. Listing Aliases in PKCS12 with Java `keytool`

~~~bash
keytool -list -v \
  -keystore /run/secrets/soap-signing.p12 \
  -storetype PKCS12
~~~

The command prompts interactively for the password. **Never pass `-storepass actual-password` where it enters shell history or CI logs.** Use the output to verify:

- Whether the alias referenced by WSS4J/JSSE exists.
- Whether the entry is `PrivateKeyEntry` or `trustedCertEntry`.
- Certificate chain and fingerprint.
- Validity, Issuer, Subject, and extensions.

### 22.3. Why Exporting Private Keys Is Never Needed for Verification

A partner checking your server or client public certificate needs only the **public cert/chain** or fingerprint over a trusted channel. Never:

- Export unencrypted private keys.
- Screenshot keystore passwords.
- Upload a `.p12` containing a private key into email or chat.
- Disable `hostnameVerifier` or `trustManager`.

If a private key must be transferred between HSMs/services under controlled custody, that is a **dedicated key-management ceremony**, not routine SOAP debugging.

### 22.4. Inspecting TLS Differs from Inspecting SOAP Signatures

~~~bash
# Inspect an endpoint's TLS server certificate chain when testing:
openssl s_client -connect api.example.test:443 -servername api.example.test -showcerts
~~~

This inspects the **TLS connection**, not `ds:Signature` inside the SOAP Envelope. Nor does it validate the application's full PKIX policy without the matching trust and hostname options.

To test SOAP Signatures, send/receive SOAP messages with WSS4J configured with proper trust and signed-part policies, alongside negative tests (bad signature, untrusted cert, tampered signed element).

## 23. Testing TLS and WS-Security: Two Independent Test Suites

### 23.1. Test Matrix

| Test Case | Expected | Layer Proven |
| --- | --- | --- |
| Valid TLS server cert chain, matching SAN | Client connects over HTTPS | TLS server trust |
| TLS server cert from untrusted CA | Handshake rejected | TLS truststore |
| TLS server cert SAN mismatches hostname | Handshake rejected | Hostname verification |
| Expired TLS server cert | Handshake rejected | TLS certificate validity |
| mTLS requires client cert, client omits it | Handshake rejected | mTLS |
| mTLS client cert has wrong EKU/CA | Rejected per TLS policy | mTLS client trust |
| Valid TLS, SOAP lacks required Signature | WS-Security rejects | Message policy |
| Valid TLS, SOAP signed by untrusted cert | WS-Security rejects | SOAP signer trust |
| Valid SOAP cert, Body tampered | XML Signature verification fails | Signed Body integrity |
| Valid SOAP cert, Timestamp tampered | Signature/freshness fails per policy | Signed Timestamp |
| Valid SOAP Signature, `amount` missing | XSD validation rejects | Schema contract |
| Valid SOAP Signature, unauthorized principal | Authorization rejects | Business access control |
| Properly signed request, wrong recipient encryption cert | Backend cannot decrypt | Message encryption |
| Old client still encrypts to v1 cert during rotation | Backend supports grace period if policy permits | Key rotation |
| Gateway TLS cert rotated | HTTPS stays connected via updated trust | TLS rotation |
| SOAP signer cert rotated | Verifier accepts v2, rejects v1 post-cutoff | SOAP rotation |
| Valid SOAP Body, attachment unsigned | Policy test catches missing coverage | Attachment security |
| Identical SOAP request replayed | Replay detector rejects if profile requires | Freshness/replay |
| HTTP 502 + HTML | Client handles transport failure | HTTP/gateway |
| Backend SOAP Fault requires signature | Client verifies Fault per policy | Response security |

### 23.2. Spring-WS Mocks vs HTTP Integration Tests

**`MockWebServiceClient`** tests endpoints and WS-Security interceptors inside the Spring application context; **`MockWebServiceServer`** tests `WebServiceTemplate` clients and generated/received SOAP messages. However:

- Mocks do not exercise real TLS handshakes or SAN checks.
- Mocks do not prove the gateway forwards mTLS identity securely.
- A single XML Signature test does not prove key rotation or multi-instance replay caches.
- A mock SOAP Fault does not replace checking real HTTP `Content-Type`/status codes.

Add **real HTTPS tests** (test containers/gateways or governed staging environments) and **interop tests** against the partner's SOAP stack.

### 23.3. "Change Exactly One Factor" Testing

When debugging, start from a working baseline:

~~~text
Baseline:
  TLS handshake valid
  SOAP Body valid XSD
  Signature valid with approved cert
  Timestamp current
  Principal authorized
~~~

Then change one variable at a time:

1. Swap **TLS server certificate** to a mismatched SAN; leave SOAP message unchanged.
2. Restore TLS; swap **SOAP signer certificate** to an untrusted cert.
3. Restore cert; tamper with **`amount`** inside the signed SOAP Body.
4. Restore Body; tamper with **`Timestamp`** after signing.
5. Restore Signature; use a valid signer lacking operation permission.
6. Restore permissions; replay the exact request to verify replay defense.

Each step must fail at the **expected layer** without relying on arbitrary Java exception text as sole proof.

## 24. Case Study: Transactions Through a Gateway and Bank

An enterprise calls a bank's SOAP API via:

~~~text
HTTP destination:
  https://gateway.bank.example/payments

Gateway TLS certificate:
  tls-gateway-bank-2026

Mutual TLS client certificate:
  company-tls-client-2026

Enterprise SOAP signer certificate:
  company-soap-sign-2026

Bank SOAP encryption certificate:
  bank-soap-encrypt-2026
~~~

The client has the following **intentionally WRONG config** (certificates placed in the wrong roles):

~~~text
server SSL truststore   = company-soap-sign.p12
SOAP signature crypto   = company-tls-client.p12
SOAP encryption user    = tls-gateway-bank-2026
~~~

After deployment, HTTPS succeeds when SOAP security is off, yet once signing/encryption is enabled, the bank returns a SOAP Fault. A developer suggests disabling signature checks because "mTLS is already enough".

### 24.1. Questions

1. Which certificate must the client trust for HTTPS?
2. Which private key does the client need for mTLS?
3. Which private key must the client use to sign the SOAP Body?
4. Which public cert does the client need to encrypt messages for the bank?
5. Which public cert must the bank server trust to verify the SOAP signer?
6. Which private key does the bank server need to decrypt the Body?
7. Why can't you fix SOAP Signatures just by changing the TLS truststore?
8. If the gateway terminates TLS, does the backend automatically see the mTLS client cert?
9. Does a valid SOAP signer certificate automatically authorize the enterprise to call `SubmitPayment`?
10. When the bank rotates its SOAP encryption cert, what must be considered for in-flight messages?
11. Does a valid signature over Timestamp alone protect `amount`?
12. Should you disable Signature validation to clear the error, or fix the configuration?

### 24.2. Answers

1. Client TLS must trust the **gateway's TLS server certificate/CA** and verify SAN matches `gateway.bank.example`.
2. Client needs the **private mTLS client key** matching `company-tls-client-2026`.
3. Client needs the **private SOAP signing key** matching `company-soap-sign-2026`.
4. Client needs the **bank's public SOAP encryption certificate**, `bank-soap-encrypt-2026`.
5. Bank server must trust the **enterprise's public SOAP signing certificate/chain** and check the signer principal per policy.
6. Bank backend needs the **private SOAP decryption key** matching the public cert used to encrypt.
7. The TLS truststore governs the handshake; WSS4J SOAP signing crypto/trust is **configured separately**. Changing one store does not fix the other.
8. **Not automatically.** The gateway can forward identity over a secured channel, yet the backend must verify the source and semantics of that identity.
9. **No.** Authentication mapping and authorization per operation, tenant, and payment account are still required.
10. Senders must adopt the new public cert; the receiver may need to keep decrypting older messages with the old private key during overlap per policy.
11. **No.** `amount` is protected only if the Body or relevant nodes appear in signed references and validation verifies those business elements.
12. **Fix the configuration and trust model.** Disabling Signature breaks the contract and lets messages be tampered with undetected by the backend.

### 24.3. Extended Exercise

Design a Spring-WS `PaymentClient` and `PaymentEndpoint` featuring:

- XSD/WSDL defining `SubmitPaymentRequest` and `SubmitPaymentResponse`.
- Spring Boot HTTPS endpoint or test gateway with a server TLS certificate.
- TLS client truststore verifying the right SAN.
- mTLS client identity when required by contract.
- WSS4J client signing SOAP Body/Timestamp with a dedicated SOAP signing key.
- WSS4J server verifying the signer against a dedicated trust/allowlist.
- WS-Security encryption to recipient's public encryption cert, with backend decryption via its own private key when required.
- Replay cache and business idempotency for write operations.
- Safe SOAP Faults, with client distinguishing HTTP/TLS failures.
- Tests for truststore errors, wrong aliases, expired certificates, missing signed parts, and key rotation.

**Acceptance criteria:** every cert/key is bound to its exact role; tests prove TLS/mTLS and WS-Security are **independent yet complementary**, with zero signature bypasses and zero private-key leaks.

## 25. Pre-Production Checklist for Spring-WS Services

### 25.1. Transport TLS/mTLS Checks

1. **Right URL:** client connects to the host/path published in the WSDL and contract.
2. **TLS server cert:** SAN matches public hostname, chain/trust valid, right EKU.
3. **TLS client cert:** if mTLS is required, identify which peer requests and validates it.
4. **TLS private keys:** reside strictly at the TLS terminator/client, never distributed to verifiers.
5. **`SSLContext`:** trust/key managers wired into the real HTTP message sender; no trust-all.
6. **Timeouts/pools:** connect/read timeouts, connection reuse, redirects, and resource limits set.
7. **Gateway:** know where TLS terminates; identity forwarding authenticated and spoof-proof.
8. **Revocation/rotation:** procedures ready for expired/compromised certs with advance monitoring.

### 25.2. WS-Security Message-Level Checks

9. **Signer private key:** SOAP signing uses the right alias/key, never confused with mTLS certs.
10. **Signer trust:** verifier accepts only policy-authorized certificates/identities.
11. **Signed parts:** SOAP Body, Timestamp, and critical WS-Addressing headers signed per contract.
12. **Encryption recipient:** uses the right partner's public cert; decryption private key stays on receiver.
13. **Message crypto:** WSS4J `Crypto`/keystores/truststores configured **independently** of JSSE TLS truststores.
14. **Security actions:** outbound `Signature`/`Encrypt` and inbound validation/decryption match SOAP binding/profile.
15. **Algorithms:** use organization-approved algorithms/providers compatible with partner clients.
16. **Freshness:** timestamps, clock skew, and nonce/replay caches configured and tested.
17. **Replay/idempotency:** never equate a valid signature with a unique message or transaction.
18. **Authorization:** signer principal authorized for specific operations, tenants, and resources.
19. **SOAP Faults:** security failure paths leak no secrets; client separates transport errors from SOAP Faults.
20. **MTOM/attachments:** if present, verify whether MIME attachments require protection per profile.

### 25.3. Operational and Interoperability Checks

21. **Key inventory:** every key/cert documents role, alias, owner, fingerprint, expiry, environment, and runbook.
22. **Secret handling:** zero keystore passwords or private keys committed or logged; least privilege and HSM/vault where appropriate.
23. **Rotation overlap:** new public certs distributed before signer cutover; old decryption keys retained only per policy.
24. **Fail-closed:** trust/certificate validation failures never silently bypass to "clear errors".
25. **Regression tests:** TLS handshakes, mTLS, SOAP sign/verify/encrypt/decrypt, signed parts, Faults, and key rotation.
26. **Interoperability:** Java/Spring-WS and external SOAP clients (e.g., .NET) tested against the same XSD/WSDL/WS-SecurityPolicy.
27. **Observability:** log TLS/message validation outcomes, verified identities, and correlation IDs—**never** private keys, digests, or sensitive raw SOAP payloads.
28. **Disaster recovery:** ready to revoke a compromised signer and recover decryption keys needed for existing messages.
29. **Environment isolation:** staging and production isolate trust, secrets, tenant identities, and endpoints.
30. **Change control:** re-test actual behavior whenever upgrading Spring Boot, Spring-WS, WSS4J, Java, or HTTP providers.

## 26. Summary

- **TLS certificates** operate at the **transport layer**: the server proves HTTPS identity, and under mTLS the client also presents a certificate for TLS peer verification.
- **WS-Security certificates** operate at the **message layer**: public certificates verify XML Signatures or encrypt for recipients; matching private keys sign or decrypt.
- **The signer's private key stays with the signer**, and **the decryption private key stays with the receiver**. Partners need only appropriate public certificates/chains and trust policies to verify or encrypt.
- **TLS certificates, mTLS client certificates, SOAP signing certificates, and SOAP encryption certificates are distinct roles.** They may belong to the same organization without needing to share a single key pair.
- **Spring Boot's `server.ssl.*`** does not configure WSS4J, and **`Wss4jSecurityInterceptor`** does not configure `WebServiceTemplate`'s outbound HTTPS `SSLContext`/truststore.
- **A valid certificate chain does not grant business permissions.** Enforce trust, right signer identity, signed parts, principal authorization, and the XSD/WSDL contract.
- **A SOAP signature protects only the elements actually signed**; a gateway can terminate TLS without breaking message signatures, yet can break signatures if it alters signed content.
- **XML Encryption** uses the receiver's public encryption cert, while the receiver uses its own private decryption key. Never send the server's private key to clients.
- **Timestamps, nonces, replay caches, and idempotency** complement TLS and signatures; a validly signed request can still be replayed.
- **Rotation** of TLS, signer, and decryption keys requires separate plans with overlap windows, trust testing, and management of in-flight messages.
- **Layered testing** across TLS/mTLS, SOAP Signature/Encryption, SOAP Faults, JAXB/XSD, gateways, and business logic is how you prove an enterprise Spring-WS integration is secure and reliable.
