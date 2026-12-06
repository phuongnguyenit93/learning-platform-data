# WS-Security Headers, Tokens, Timestamps, Signatures, and Encryption

## 1. What Problem Does WS-Security Solve?

A SOAP service may use **HTTPS** and even **mutual TLS (mTLS)**, but when messages traverse multiple intermediary systems (gateways, ESBs, message brokers, or SOAP intermediaries), protecting only the connection **is not enough** for every final party to verify the origin and integrity of **the SOAP message itself**.

**WS-Security** (*Web Services Security*, often written WS-Security or WSS) is a set of standards that extend the **SOAP Header** to carry security tokens, timestamps, XML signatures, and encrypted data. It enables two systems to agree on policies such as:

- The sender must authenticate using a UsernameToken, X.509 certificate, or recognized token.
- Requests must be digitally signed; the receiver verifies the right key and signed parts.
- Messages must carry a valid timestamp and prevent replay via nonces/message IDs.
- Sensitive data inside the SOAP Body must be encrypted at the message level.
- Certain SOAP headers carrying routing/identity information also need to be signed.
- The receiver executes business logic only when **security policy checks succeed**.

In **Spring Web Services (Spring-WS)**, contract-first applications continue to rely on XSD/WSDL to define SOAP operations and payloads; security is typically integrated via **`Wss4jSecurityInterceptor`** (Apache WSS4J), keystores/truststores, and a policy agreed upon with the partner.

This lesson uses the example `OrderService` with the SOAP operation `CancelOrder` in the XML namespace `https://example.org/orders/v1`. This is a contract namespace, **not a real HTTP URL**.

### Learning Objectives

After completing this lesson, you will be able to:

1. Distinguish **TLS/mTLS** from **message-level WS-Security**.
2. Read and explain `wsse:Security`, `UsernameToken`, `BinarySecurityToken`, and `wsu:Timestamp`.
3. Understand how `ds:Signature` and `xenc:EncryptedData/EncryptedKey` protect individual SOAP message parts.
4. Distinguish **identity authentication**, **signature verification**, **certificate chain validation**, **authorization**, and **replay protection**.
5. Understand the role of `Wss4jSecurityInterceptor` on both the SOAP server and SOAP client in Spring-WS.
6. Avoid common pitfalls: choosing wrong signed parts, accepting an unsigned Body, XML Signature Wrapping, weak keys, nonce replay, or "trust any certificate" truststores.
7. Design negative tests for tokens, timestamps, signatures, encryption, certificates, and SOAP Faults.
8. Verify interoperability across SOAP stacks without arbitrarily changing XSD/WSDL.

**Scope:** This lesson explains concepts and controlled configuration guidance. Production setups must follow an **approved WS-SecurityPolicy/security profile**, your Spring-WS/WSS4J version, certificate requirements, and interoperability tests. Tokens, IDs, and addresses in examples are illustrative only; never use them as real credentials.

## 2. Map of Protection Layers in a SOAP System

```mermaid
flowchart LR
    C["SOAP client"] -->|HTTPS / mTLS| G["Gateway / ESB"]
    G -->|HTTPS / mTLS| S["Spring-WS SOAP provider"]
    C -.->|WS-Security protects message/parts| S
    S --> V["WSS4J validation"]
    V --> M["SOAP endpoint mapping"]
    M --> A["Authorization + domain service"]
    A --> D["Database / partners"]
```

### 2.1. TLS/mTLS Does Not Equal XML Signature

| Mechanism | Protects or verifies | Scope | What it does NOT do automatically |
|---|---|---|---|
| HTTPS/TLS | Confidentiality/integrity of data over one connection | Transport between two hops | Does not sign SOAP messages across intermediaries |
| mTLS | Authenticates client/server at TLS layer per cert/trust policy | Single connection | Does not place verified identity into a SOAP token |
| WS-Security UsernameToken | Credentials in SOAP Header | SOAP message | Does not prove permission to execute an operation |
| WS-Security X.509 Signature | Integrity and signing origin of **signed XML parts** | Message/parts | Does not encrypt data; does not authorize |
| WS-Security encryption | Confidentiality of encrypted XML parts | Message/parts | Does not guarantee sender authentication |
| `wsu:Timestamp` + replay controls | Time-bounding, supports anti-replay | Message | Timestamp alone does not block reuse within the valid window |
| XSD validation | XML conforms to contract structure | Logical SOAP payload | Does not verify identity, signature, or permissions |

**Digital signatures and encryption solve two different problems.** Signatures protect the integrity/authenticity of signed parts; encryption protects the confidentiality of encrypted parts. Both may be required, in an explicit order and profile.

### 2.2. Security Properties to Agree Upon Before Writing Code

For example, a `CancelOrder` profile might require:

| Requirement | Illustrative policy |
|---|---|
| Transport | HTTPS, hostname/CA verification, optionally mTLS |
| Authenticator | X.509 certificate used for XML signing |
| Signed parts | SOAP Body and `wsu:Timestamp`, plus relevant headers if any |
| Timestamp | Created + Expires, bounded lifetime of a few minutes |
| Replay | Unique message ID/nonce cache or nonce/token cache per profile |
| Encryption | Encrypt SOAP Body for the provider's public key |
| Key validation | PKIX trust/path/key usage and certificate policy |
| Authorization | Verified identity is permitted to invoke `CancelOrder` |
| Logging | Only correlation ID, security outcome, and safe error code |

This is **not** a universal standard profile for every SOAP service. Real systems may use UsernameToken or SAML tokens, sign without encrypting, or follow a dedicated security token profile. Follow a mutually approved security contract instead of inventing actions by guesswork.

## 3. Reading the `wsse:Security` SOAP Header

An illustrative SOAP 1.1 Envelope:

```xml
<soap:Envelope
    xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:wsse="http://docs.oasis-open.org/wss/2004/01/oasis-200401-wss-wssecurity-secext-1.0.xsd"
    xmlns:wsu="http://docs.oasis-open.org/wss/2004/01/oasis-200401-wss-wssecurity-utility-1.0.xsd"
    xmlns:ord="https://example.org/orders/v1">

  <soap:Header>
    <wsse:Security soap:mustUnderstand="1">
      <!-- Timestamp, token, Signature, EncryptedKey ... -->
    </wsse:Security>
  </soap:Header>

  <soap:Body wsu:Id="body-1">
    <ord:CancelOrderRequest>
      <ord:orderId>ORD-000123</ord:orderId>
    </ord:CancelOrderRequest>
  </soap:Body>
</soap:Envelope>
```

Both `wsse` and `wsu` namespaces use **complete URIs with no whitespace**. The example above only shows Header/Body layout; it has no real token, timestamp, signature, or encryption and therefore **is not a complete secure SOAP message**.

### 3.1. Role of `soap:Header` and `wsse:Security`

- `soap:Header` holds SOAP header blocks outside the business payload.
- `wsse:Security` is the security header block defined by **OASIS WS-Security**.
- This header may contain credentials/tokens, `wsu:Timestamp`, `ds:Signature`, `xenc:EncryptedKey`, or profile-specific structures.
- `soap:mustUnderstand="1"` (SOAP 1.1) requires the target node of the header to understand/process the header per SOAP semantics; it is not a claim that all signatures/attributes inside were verified successfully.
- SOAP 1.2 uses a different Envelope namespace, `mustUnderstand` values can be `true`/`1`, and role semantics follow SOAP 1.2.

### 3.2. `actor` and `role` Control Who Must Process

SOAP supports intermediaries. In SOAP 1.1, `soap:actor` targets a header at a SOAP node; SOAP 1.2 uses `soap:role`. The security interceptor must process the security header intended for its node.

Never silently ignore a `mustUnderstand` header when the application is the intended target node. Likewise, do not arbitrarily process a security header targeted at another node and assume you have satisfied the entire security policy.

### 3.3. `wsu:Id` Is a Security Reference, Not Business Data

`wsu:Id="body-1"` is an XML ID enabling `ds:Reference URI="#body-1"` to point to the SOAP Body. If an attacker injects duplicate IDs or relocates XML elements, an unprotected implementation may verify the signature on **one element** while the endpoint processes **a different element** (*XML Signature Wrapping*).

Therefore, use WSS4J/an XML security parser that enforces ID uniqueness and binds signed parts to the **actual Body/Headers processed by the application**. Never locate elements via ad-hoc XPath or regex.

## 4. Tokens in WS-Security: Identity, Credentials, and Certificates

A **security token** is data used to authenticate or identify a principal in a security profile. A token does not equate to "authorized for access."

### 4.1. UsernameToken with Plaintext Password

Abbreviated sample:

```xml
<wsse:UsernameToken
    wsu:Id="ut-1"
    xmlns:wsse="http://docs.oasis-open.org/wss/2004/01/oasis-200401-wss-wssecurity-secext-1.0.xsd"
    xmlns:wsu="http://docs.oasis-open.org/wss/2004/01/oasis-200401-wss-wssecurity-utility-1.0.xsd">
  <wsse:Username>partner-a</wsse:Username>
  <wsse:Password
      Type="http://docs.oasis-open.org/wss/2004/01/oasis-200401-wss-username-token-profile-1.0#PasswordText">REDACTED</wsse:Password>
</wsse:UsernameToken>
```

**`PasswordText` does not mean the content is encrypted.** Any observer able to read the SOAP Header at a hop can see the password. When using this token type:

- Properly configured TLS is mandatory, along with access controls and log redaction.
- Prefer short-lived credentials or stronger authentication mechanisms per enterprise policy.
- Never log passwords/tokens in logs, traces, SOAP audits, or fault details.
- Verify username/password against a controlled server identity store; never trust `Username` simply because it contains valid text.
- Enforce a **timestamp/nonce/replay policy** when required by profile; TLS alone does not eliminate all business replay risks.

The illustrative XML **contains no real password** and is not a production-secure request.

### 4.2. UsernameToken PasswordDigest

The WS-Security UsernameToken Profile includes a legacy `PasswordDigest` mechanism. The profile computes a digest using a nonce, timestamp, and secret:

```text
PasswordDigest = Base64(
    SHA-1( nonceBytes || createdUtf8 || passwordUtf8 )
)
```

This is a **description of the profile's algorithm**, not advice to use SHA-1 when designing new authentication protocols. `Nonce` in XML is typically Base64-encoded; when computing the digest, use the **decoded bytes**, not the raw Base64 text string.

Structural example:

```xml
<wsse:UsernameToken
    xmlns:wsse="http://docs.oasis-open.org/wss/2004/01/oasis-200401-wss-wssecurity-secext-1.0.xsd"
    xmlns:wsu="http://docs.oasis-open.org/wss/2004/01/oasis-200401-wss-wssecurity-utility-1.0.xsd">
  <wsse:Username>partner-a</wsse:Username>
  <wsse:Password
      Type="http://docs.oasis-open.org/wss/2004/01/oasis-200401-wss-username-token-profile-1.0#PasswordDigest">EXAMPLE_ONLY</wsse:Password>
  <wsse:Nonce
      EncodingType="http://docs.oasis-open.org/wss/2004/01/oasis-200401-wss-soap-message-security-1.0#Base64Binary">EXAMPLE_NONCE</wsse:Nonce>
  <wsu:Created>2026-11-27T02:00:00Z</wsu:Created>
</wsse:UsernameToken>
```

**Do not treat placeholder strings as a valid token.** WSS4J requires a genuinely random nonce, a valid creation time, and a matching digest per profile. Verifying PasswordDigest typically requires retrieving the **password-equivalent secret** (it cannot always be verified solely from a salted one-way password hash like standard login systems). Evaluate credential storage and technical risks before adopting it.

Although PasswordDigest avoids sending the plaintext password directly, it **does not replace HTTPS, secret protection, replay defense, or password-guessing protections**. For new designs, prefer stronger mutually agreed token/certificate profiles and avoid hand-rolling digest generation or verification.

### 4.3. `BinarySecurityToken` Carrying an X.509 Certificate

Example:

```xml
<wsse:BinarySecurityToken
    xmlns:wsse="http://docs.oasis-open.org/wss/2004/01/oasis-200401-wss-wssecurity-secext-1.0.xsd"
    xmlns:wsu="http://docs.oasis-open.org/wss/2004/01/oasis-200401-wss-wssecurity-utility-1.0.xsd"
    wsu:Id="cert-1"
    EncodingType="http://docs.oasis-open.org/wss/2004/01/oasis-200401-wss-soap-message-security-1.0#Base64Binary"
    ValueType="http://docs.oasis-open.org/wss/2004/01/oasis-200401-wss-x509-token-profile-1.0#X509v3">
  BASE64_DER_CERTIFICATE_EXAMPLE
</wsse:BinarySecurityToken>
```

The certificate here is normally a **public X.509 certificate**, used to retrieve the public key or identity metadata. **Merely attaching a certificate does not prove the sender possesses the private key.** Cryptographic proof such as an XML Signature is required, and the receiver must verify certificate trust, key usage, validity period, trust chain, and matching identity/policy.

Never put a private key inside `BinarySecurityToken`. Private keys belong in a keystore/HSM/KMS or governed secrets platform.

### 4.4. Other Tokens

The WS-Security ecosystem also includes SAML Assertions, Kerberos Tokens, and other profiles. A `wsse:Security` header can reference a token via `wsse:SecurityTokenReference` instead of embedding the full data.

**Never trust a token** merely because its XML is structurally valid. Tokens must be validated for issuer, audience, signature, expiration, binding, replay, and profile-specific identity mapping.

## 5. `wsu:Timestamp`, Clock Skew, and Replay Protection

A typical timestamp:

```xml
<wsu:Timestamp
    xmlns:wsu="http://docs.oasis-open.org/wss/2004/01/oasis-200401-wss-wssecurity-utility-1.0.xsd"
    wsu:Id="ts-1">
  <wsu:Created>2026-11-27T02:00:00Z</wsu:Created>
  <wsu:Expires>2026-11-27T02:05:00Z</wsu:Expires>
</wsu:Timestamp>
```

`Created` and `Expires` define a **time window**. Validators should enforce:

- Reject expired `Expires` values or `Created` timestamps too far in the future.
- Apply a reasonable clock-skew allowance between client and server, typically relying on NTP synchronization.
- Reject overly long lifetimes outside the approved profile.
- Require the Timestamp to be inside **signature-protected parts** if attackers must be prevented from altering timestamps.
- Never trust a client-supplied timestamp before verifying the signature/token.
- If the profile requires replay protection, maintain a cache storing `Nonce`, message ID, or signature identifiers across the relevant window.

### 5.1. A Timestamp Alone Does Not Stop Replay

If a request is valid for 5 minutes, an attacker who captures a valid SOAP message can replay it **within those same 5 minutes** unless the receiver detects duplicates or the business operation is idempotent.

Thus, replay protection can combine:

1. Signed Timestamp: prevents altering timestamps without breaking the signature.
2. Unique nonce/message ID: prevents token/request reuse.
3. Replay cache with sufficient TTL: remembers processed identifiers.
4. Synchronized clocks and skew limits.
5. Domain idempotency keys for state-changing operations.

The replay cache may need to be **shared across server replicas** or backed by strong coordination. A local per-instance cache can be bypassed if the same request is round-robined across replicas.

### 5.2. Testing Timeouts and Windows

A good test suite includes requests for:

| Timestamp case | Expected behavior |
|---|---|
| `Created` and `Expires` within valid window | Passes timestamp validation |
| `Expires` in the past | Rejected |
| `Created` too far in the future | Rejected |
| `Expires` too far after `Created` per policy | Rejected if TTL is capped |
| Missing Timestamp when required by policy | Rejected |
| Single-byte modification in a signed Timestamp | Signature validation fails |
| Exact replay of a signed request | Handled properly by replay policy/domain idempotency |

Do not copy static timestamps from documentation into "happy path" tests against the live clock without adjusting time. Examples illustrate **structure**, not active tokens.

## 6. XML Digital Signature: Which Parts Are Actually Signed?

`ds:Signature` usually resides in `wsse:Security` and references SOAP elements by ID:

```xml
<ds:Signature
    xmlns:ds="http://www.w3.org/2000/09/xmldsig#">
  <ds:SignedInfo>
    <ds:CanonicalizationMethod
        Algorithm="http://www.w3.org/2001/10/xml-exc-c14n#"/>
    <ds:SignatureMethod
        Algorithm="http://www.w3.org/2001/04/xmldsig-more#rsa-sha256"/>
    <ds:Reference URI="#body-1">
      <ds:Transforms>
        <ds:Transform
          Algorithm="http://www.w3.org/2001/10/xml-exc-c14n#"/>
      </ds:Transforms>
      <ds:DigestMethod
          Algorithm="http://www.w3.org/2001/04/xmlenc#sha256"/>
      <ds:DigestValue>EXAMPLE_DIGEST</ds:DigestValue>
    </ds:Reference>
    <ds:Reference URI="#ts-1">
      <ds:DigestMethod
          Algorithm="http://www.w3.org/2001/04/xmlenc#sha256"/>
      <ds:DigestValue>EXAMPLE_TIMESTAMP_DIGEST</ds:DigestValue>
    </ds:Reference>
  </ds:SignedInfo>
  <ds:SignatureValue>EXAMPLE_SIGNATURE</ds:SignatureValue>
  <ds:KeyInfo>
    <!-- wsse:SecurityTokenReference to cert-1 -->
  </ds:KeyInfo>
</ds:Signature>
```

This is an **illustrative schema shape**, not a real signature or complete XML Signature: Digest/Signature values are placeholders, KeyInfo lacks a reference, and timestamp reference transforms are omitted for brevity. Never send this verbatim as a signed message.

### 6.1. Analyzing Signature Structure

| Component | Meaning |
|---|---|
| `ds:SignedInfo` | List of references and applied algorithms |
| `ds:CanonicalizationMethod` | Normalizes XML prior to signing/verification |
| `ds:SignatureMethod` | Signature algorithm using the signer's private key |
| `ds:Reference URI="#body-1"` | Points to the element with matching ID |
| `ds:DigestMethod`/`DigestValue` | Hash of referenced content after transforms |
| `ds:SignatureValue` | Signature over canonicalized SignedInfo |
| `ds:KeyInfo`/`SecurityTokenReference` | Hint for locating the key/certificate to verify |

Having `ds:SignatureValue` does not mean everything in the Envelope was signed. Only the bytes/XML nodes covered by references and transforms receive signature integrity protection.

### 6.2. Why Does Canonicalization Matter?

XML allows multiple representations in attribute ordering, prefixes, and whitespace that may be equivalent in certain respects. **XML canonicalization (C14N)** produces a standard form for signing/verifying based on the XML data model. In SOAP, **exclusive canonicalization** is commonly used to reduce namespace-context interference from intermediaries.

However, canonicalization is not an excuse for applications to arbitrarily modify SOAP XML after signing. Changing element values, IDs, references, digests, or whitespace inside signed content can invalidate the signature. The SOAP server must verify according to agreed policy and restrict intermediate transformations.

### 6.3. Sign the SOAP Body *Actually Used*

A critical flaw occurs when the validator verifies a signature on element ID `body-1`, yet the endpoint adapter processes a different SOAP Body due to XML Signature Wrapping. To defend against this:

- Use WSS4J and an XML parser that enforce duplicate-ID checks, signed-part policies, and valid SOAP structure.
- Guarantee that the actual SOAP Body dispatched by Spring-WS **is the exact signed Body**.
- If headers influence routing, tenant, recipient, or authorization, include them in **mandatory signed parts** per security profile.
- Reject references pointing to disallowed resources or exhibiting ambiguity.
- Never evaluate validity merely by checking that a `ds:Signature` element is "present."

### 6.4. A Certificate in KeyInfo Is Not Enough to Be Trusted

Even if the mathematical signature matches the public key extracted from a `BinarySecurityToken`, the server must still confirm:

1. The certificate path leads to an approved trust anchor.
2. The certificate is not expired and not revoked per revocation policy (CRL/OCSP when required).
3. Key usage/EKU and certificate policies align with the partner's signing role.
4. The certificate identity maps to the right partner/service account/tenant.
5. Signature algorithms and key strengths are on the allowlist.
6. The token is intended for the right system/audience per profile; never trust arbitrary attached self-signed certs.

**A truststore is a trust policy**, not a dumping ground for every certificate a client sends. A self-signed cert submitted by an attacker in a token **is not** a trusted signer.

## 7. XML Encryption: Protecting Sensitive Content Inside SOAP

When intermediaries must forward a SOAP message **without being able to read certain data**, WS-Security can use XML Encryption.

Two common structures:

- `xenc:EncryptedData`: replaces the encrypted element or element content.
- `xenc:EncryptedKey`: carries a symmetric key protected by a public key or another key-encryption mechanism.

Example **for structural illustration only**, not real ciphertext:

```xml
<xenc:EncryptedData
    xmlns:xenc="http://www.w3.org/2001/04/xmlenc#"
    Id="enc-body-1"
    Type="http://www.w3.org/2001/04/xmlenc#Content">
  <xenc:EncryptionMethod
      Algorithm="http://www.w3.org/2009/xmlenc11#aes256-gcm"/>
  <ds:KeyInfo xmlns:ds="http://www.w3.org/2000/09/xmldsig#">
    <!-- Reference to xenc:EncryptedKey -->
  </ds:KeyInfo>
  <xenc:CipherData>
    <xenc:CipherValue>BASE64_CIPHERTEXT_PLACEHOLDER</xenc:CipherValue>
  </xenc:CipherData>
</xenc:EncryptedData>
```

**Never** fake ciphertext by Base64-encoding plaintext; real encryption requires proper algorithms, IVs/nonces, authentication tags, and key management. WSS4J/the XML Encryption library must perform and verify these steps.

### 7.1. Hybrid Encryption Model

```mermaid
sequenceDiagram
    participant C as SOAP client
    participant K as Certificate / key store
    participant S as SOAP server
    C->>K: Fetch receiver's public cert
    C->>C: Generate symmetric content-encryption key
    C->>C: Encrypt SOAP part with symmetric key
    C->>C: Wrap symmetric key for receiver's public key
    C->>S: EncryptedData + EncryptedKey + metadata
    S->>K: Fetch receiver's private key
    S->>S: Decrypt/unwrap symmetric key
    S->>S: Decrypt part, verify policy/integrity
    S->>S: Only then process SOAP operation
```

In the typical model:

- SOAP Body content is encrypted using a symmetric algorithm, such as AES-GCM when supported by both sides.
- The symmetric key is protected via key transport such as RSA-OAEP or an approved mechanism.
- Only the holder of the corresponding private key can decrypt the key.
- Encryption can target element **content** or the whole **element**; this affects SOAP parsing/dispatch and interoperability and must follow security policy.
- Do not mix cipher algorithms or use RSA PKCS#1 v1.5 key transport if policy mandates OAEP.

### 7.2. Signatures and Encryption Do Not Replace Each Other

| With only | What is protected | Remaining risk |
|---|---|---|
| TLS | Channel between hops | SOAP message lacks signature integrity across intermediaries |
| XML Signature | Integrity/authenticity of signed parts | Plaintext remains readable if unencrypted |
| XML Encryption | Confidentiality of encrypted parts | Signer/origin is unverified without authentication |
| Signature + Encryption | Integrity/authenticity and confidentiality per profile | Still requires trust, replay, signed parts, and authorization management |
| Timestamp + token | Freshness and identity claims per validation | Insufficient without protection, verification, and anti-replay |

## 8. Sign-Encrypt Ordering and Partner Security Policy

There are two conceptual strategies:

1. **Sign then encrypt:** sign the XML parts per profile first, then encrypt the selected parts.
2. **Encrypt then sign:** encrypt first, then sign the appropriate representation; the signature may cover ciphertext.

They differ in what gets signed, how the receiver recovers/verifies content, and interoperability. Never swap the action order assuming equivalence. In Spring-WS/WSS4J, configure **securement/validation actions and parts** according to a profile tested against the partner's client.

### 8.1. Items to Align in WS-SecurityPolicy or Integration Contracts

| Item | Questions |
|---|---|
| SOAP version | 1.1 or 1.2? Is WS-Addressing used? |
| Token | UsernameToken, X.509, SAML, or another token? |
| Timestamp | Required or not, what TTL/skew, and is the timestamp signed? |
| Signed parts | Body, `wsa:To`, `wsa:Action`, transaction headers, which tokens? |
| Encryption targets | SOAP Body content, Body element, or headers/attachments? |
| Algorithms | Signature digest, C14N, asymmetric key transport, symmetric cipher |
| Certificate trust | CA, pinning, EKU, revocation, identity mapping |
| Replay detection | Nonce/cache/message ID, retention, distributed replicas |
| Signature order | Sign-before-encrypt or encrypt-before-sign, transforms/profile? |
| Fault policy | Client/Sender vs Server/Receiver, no sensitive data leaks |
| Rotation | Overlap window for old/new certs, rollover, and auditing |
| MTOM | Are attachments used, which XOP/signature transforms are supported? |

For enterprise SOAP clients, **valid WSDL/XSD with a mismatched WS-SecurityPolicy** still results in partner rejection. Never use a wildcard "accept whatever WSS4J can parse" approach for compatibility.

## 9. Authentication, Trust, and Authorization Are Three Separate Steps

Suppose a SOAP client sends a valid X.509 certificate and XML Signature:

1. **Integrity:** verify the signature over signed parts.
2. **Trust:** verify the signer certificate/chain/identity belongs to an approved partner.
3. **Freshness:** verify timestamp and nonce/replay per policy.
4. **Authentication:** bind the verified identity to an appropriate principal/security context.
5. **Authorization:** check whether that principal is permitted to cancel **that specific order**.
6. **Business validation:** check order existence, state, concurrency, and cancellation deadline.
7. **Processing:** execute the transaction and return a SOAP response/Fault.

A trusted signer **is not necessarily** authorized to act on every order. A security interceptor cannot replace tenant ownership checks, user permissions, DB state checks, or atomic transactions.

### 9.1. Do Not Trust Client Payloads for Authorization

Fields like `tenantId`, `userId`, or `partnerId` in the SOAP Body or Header are client-supplied data. To use them in authorization:

- Confirm whether they are included in **signed parts**.
- Cross-check against the authenticated identity and authorization policy.
- Do not rely solely on unverified username text, `wsse:BinarySecurityToken`, or `SOAPAction`.
- If traversing a gateway, clarify whether there is a formal delegation/trust assertion.

### 9.2. When a Client Uses Both mTLS and XML Signing

The two identities can differ: the TLS client certificate identifies the connection peer, while the XML Signature uses a different key/certificate. If policy requires them to match or belong to the same partner, enforce that binding check explicitly. Never assume they are identical just because the HTTP call runs over HTTPS.

### 9.3. Authorize Only After Validation Succeeds

A sensitive SOAP operation like `CancelOrder` must never execute its domain service if UsernameToken, signature, timestamp, certificate, or decryption checks have not fully succeeded. The security interceptor should be registered in **the right SOAP endpoint mapping/interceptor chain** and configured **fail-closed**. Test that adding a new operation without special annotations **does not bypass** mandatory security policies.

## 10. Configuring Certificates, Truststores, and Key Lifecycles

An application that signs and decrypts SOAP messages typically manages two key roles:

- **Local private key:** signs outbound messages or decrypts messages addressed to itself.
- **Trusted partner public certificate/CA:** verifies inbound signatures or encrypts outbound payloads for a receiver.

| Store | Typical contents | Usage |
|---|---|---|
| Keystore (PKCS#12/JKS/HSM) | Local private key + public certificate chain | Sign requests/responses; decrypt inbound |
| Truststore/PKIX policy | Trusted CA certs, pinned partner certs (if used) | Verify signer/certificate path |
| Partner encryption certificate | Approved public cert for encryption | Encrypt symmetric key for receiver |
| Secret manager/HSM | Passwords, private key access, credentials | Secret management and rotation |
| Replay cache | Nonces, message IDs/token identifiers | Prevent message/token reuse |

### 10.1. Keystores and Truststores Are Not Interchangeably Dynamic

Never extract a certificate from a SOAP request and **add it to the truststore when missing**. That is unacceptable "trust on first use" behavior that exposes the service to attackers. Trust anchors and partner identities must be provisioned through governed workflows, never learned from untrusted wire data.

### 10.2. Keys/Certificates Must Have a Lifecycle

- Algorithms and key lengths must meet current standards and agreements.
- Keep private keys in HSM/KMS or well-protected keystores; never commit them to source control.
- Load keystore/private key passwords only from a controlled secret manager/environment; never print them to logs.
- Check `notBefore/notAfter`, certificate chains, key usage, and EKU.
- Enforce revocation/CRL/OCSP policies when required, and test failure modes when revocation services are unavailable.
- Plan certificate rotation with a reasonable overlap window so client and server deployments need not happen simultaneously.
- When rotating, update signing keystores, verification trust, encryption target certs, and dedicated integration tests.
- Protect backups, keystore read/write permissions, and audit private key usage.

### 10.3. Encrypt for the Receiver's Exact Certificate

Outbound encryption uses **the receiver's public certificate**, whereas outbound signing uses **the sender's private key**. These are two opposite directions; do not encrypt with your own public key expecting the receiver to decrypt it.

```mermaid
flowchart LR
    A["Sender private key"] -->|XML Signature| M["SOAP message"]
    B["Receiver public certificate"] -->|XML Encryption| M
    M -->|Send| R["Receiver"]
    R --> C["Trust sender public certificate"]
    R --> D["Receiver private key decrypts"]
```

When serving multiple partners/tenants, key alias/certificate selection must come from trusted configuration, never from an arbitrary `encryptionUser` in an untrusted request.

## 11. WS-Security and Spring-WS: Where the WSS4J Interceptor Fits

Spring-WS typically integrates Apache WSS4J via **`org.springframework.ws.soap.security.wss4j2.Wss4jSecurityInterceptor`** (package name depends on Spring-WS major/version). It sits in the SOAP pipeline to perform:

- **Outbound securement:** generates UsernameToken, Timestamp, XML Signature, and/or encryption per configured actions/crypto.
- **Inbound validation:** verifies incoming requests carry tokens, signatures, encryption/timestamps matching policy.
- **Client-side:** registered as an interceptor on `WebServiceTemplate`.
- **Server-side:** registered as an `EndpointInterceptor` in the mapping chain.

### 11.1. Two Directions of a SOAP Application

```text
SOAP client outbound:
  JAXB marshal → client interceptors (WS-Security securement)
  → HTTP message sender → partner

SOAP server inbound:
  HTTP message / SOAP factory → endpoint mapping
  → server interceptors (WS-Security validation)
  → JAXB binding → domain service
```

On the response path, if policy requires, the server may sign/encrypt responses and the client must validate/decrypt responses. Never secure only the request and assume SOAP responses are automatically protected per profile.

### 11.2. Notes on Spring-WS Versions

Security configuration in Spring-WS varies across major/minor versions and WSS4J versions. The examples below are **configuration skeletons aligned with Spring-WS 4.x/Jakarta stack `Wss4jSecurityInterceptor` APIs**; Crypto beans, password callbacks, and trust provisioning must be supplied by your application. Before going to production, verify **the exact Javadocs for the version pinned in your dependency BOM**, action names, and crypto property APIs. Do not copy WSS4J 1.x configuration into 2.x or mix `javax`/`jakarta`.

### 11.3. Server Interceptors Are Only One Layer in Defense in Depth

You may also need:

- Gateway TLS/mTLS and HTTP size/rate limits.
- XML parser hardening against XXE, entity expansion, and oversized XML.
- XSD validation against the contract.
- Authorization inside domain services.
- Security logs that never expose tokens, secrets, or sensitive data.
- Safe SOAP Fault mapping and metrics for security failures.

**Successful WS-Security validation proves only the security policies actually configured and enforced.** If configuration only requires Timestamp without Signature, the server cannot assume the request Body was signed.

## 12. Configuring WS-Security Validation on the SOAP Server

In annotation-driven Spring-WS, a WSS4J interceptor can be registered on endpoint mappings via `WsConfigurerAdapter.addInterceptors(...)`. The example below requires requests to include **Timestamp** and **Signature**; X.509 trust/signature verification uses a `Crypto` supplied by the application's trust configuration.

### 12.1. Illustrative Spring Java Configuration

```java
package org.example.orders.soap.security;

import java.util.List;
import org.apache.wss4j.common.crypto.Crypto;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.ws.config.annotation.EnableWs;
import org.springframework.ws.config.annotation.WsConfigurerAdapter;
import org.springframework.ws.server.EndpointInterceptor;
import org.springframework.ws.soap.security.wss4j2.Wss4jSecurityInterceptor;

@Configuration
@EnableWs
public class OrdersSoapSecurityConfiguration
        extends WsConfigurerAdapter {

    private final Crypto trustedPartnerCrypto;

    public OrdersSoapSecurityConfiguration(
            Crypto trustedPartnerCrypto) {
        this.trustedPartnerCrypto = trustedPartnerCrypto;
    }

    @Bean
    public Wss4jSecurityInterceptor inboundWss4j() {
        Wss4jSecurityInterceptor interceptor =
            new Wss4jSecurityInterceptor();

        interceptor.setValidationActions("Timestamp Signature");
        interceptor.setValidationSignatureCrypto(trustedPartnerCrypto);

        return interceptor;
    }

    @Override
    public void addInterceptors(
            List<EndpointInterceptor> interceptors) {

        // Run WSS checks before business interceptors.
        interceptors.add(inboundWss4j());
    }
}
```

**Requirement:** `trustedPartnerCrypto` is an `org.apache.wss4j.common.crypto.Crypto` bean built from an application-provisioned truststore/PKIX policy. The example omits crypto/password initialization because secret/certificate governance is separate. If multiple `Crypto` beans exist, use `@Qualifier` accordingly.

Key takeaways:

- `setValidationActions("Timestamp Signature")` tells WSS4J to look for and verify those **WS-Security action types**.
- `setValidationSignatureCrypto(...)` supplies the trust/verification material for the signer.
- **Not yet sufficient to declare the entire security policy safe**: you still need signed-part constraints, certificate-to-partner identity binding, timestamp bounds/replay policies, algorithm restrictions, and authorization.
- `@EnableWs` provides annotation-driven Spring-WS infrastructure; `addInterceptors(...)` adds the security interceptor to the mapping chain.
- Having a `Wss4jSecurityInterceptor` bean in the ApplicationContext **without registering it in the mapping** means it may never execute on live requests.
- If a WAR uses root + child servlet contexts, the bean/configuration must reside in the context used by the **SOAP `MessageDispatcherServlet`**.

### 12.2. What Must Be Verified Beyond the Action List?

WSS4J can verify cryptographic signatures, yet the system must still confirm **exactly which parts must be signed**. An explicit policy is needed:

```text
Required inbound signed parts:
  Actual SOAP Body processed by the endpoint
  wsu:Timestamp (to prevent timestamp tampering)
  wsa:To and wsa:Action (if WS-Addressing/routing is critical)
  tenant/account headers if used for authorization decisions

Required trust:
  signer certificate chain + purpose + partner identity

Required freshness:
  timestamp TTL/skew + replay-cache policy
```

Never assume `setValidationActions("Timestamp Signature")` **automatically guarantees** that all critical headers are signed, that the signer is an authorized partner, that replay is blocked, or that the caller is authorized to cancel orders.

For action/part policies, rely on the security configuration and result validation capabilities of your Spring-WS/WSS4J version, or a supported policy-check step after cryptographic verification. When writing custom post-checks, **read only results verified by WSS4J**; never trust raw XPath/ID lookups from unverified SOAP XML.

### 12.3. Adding Decryption When the Contract Requires Encryption

If inbound requests have an encrypted SOAP Body, you may need the `Encrypt` action and a local private-key crypto for decryption:

```java
interceptor.setValidationActions(
    "Timestamp Signature Encrypt");

// Crypto holding the server's own private key for decryption,
// separate from the Crypto used to trust partner signers.
interceptor.setValidationDecryptionCrypto(serverPrivateKeyCrypto);
```

This is a **configuration fragment**, assuming `serverPrivateKeyCrypto` is properly provisioned and unlocked via an appropriate callback/password mechanism. Do not add `Encrypt` to `validationActions` when a partner only sends signed plaintext SOAP; doing so will reject valid requests under the existing profile.

**Action ordering and verification behavior for sign-then-encrypt vs. encrypt-then-sign must match the security profile.** In some configurations, WSS4J processes actions in a pipeline order different from an intuitive text order; test with real messages generated by the partner rather than guessing by reordering the action string.

### 12.4. Never Disable Security Validation Just to Test an Endpoint

An anti-pattern:

```java
// Anti-pattern: disabling validation on a production server to let requests pass.
interceptor.setValidateRequest(false);
```

Disabling validation on a critical endpoint lets requests lacking Signature/Timestamp reach the domain service. Never configure "fail-open" just because a partner has not installed certificates yet. Use a dedicated **test profile** with dummy certificates/keys strictly for local integration tests, and keep security-negative tests running in CI before production.

### 12.5. Be Careful with Interceptor Scope

If WSS4J is registered only for endpoints carrying a specific annotation, a newly added operation missing that annotation could bypass security. For **mandatory** security, apply it by default across the entire protected SOAP surface and carve out explicit public exceptions through reviewed policy. Authorization remains a separate step after authentication/verification succeeds.

## 13. Configuring WS-Security Securement on the SOAP Client

A SOAP client can generate a Timestamp, sign the SOAP request with the sender's private key, and send it over HTTPS. The same interceptor class handles the **securement** direction.

### 13.1. Java Configuration Skeleton for Outbound Requests

```java
package org.example.orders.soap.client;

import org.apache.wss4j.common.crypto.Crypto;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.ws.client.core.WebServiceTemplate;
import org.springframework.ws.client.support.interceptor.ClientInterceptor;
import org.springframework.ws.soap.security.wss4j2.Wss4jSecurityInterceptor;

@Configuration
public class PartnerSoapClientSecurityConfig {

    @Bean
    public Wss4jSecurityInterceptor outboundWss4j(
            Crypto senderPrivateKeyCrypto) {

        Wss4jSecurityInterceptor interceptor =
            new Wss4jSecurityInterceptor();

        interceptor.setSecurementActions("Timestamp Signature");
        interceptor.setSecurementSignatureCrypto(senderPrivateKeyCrypto);

        // Alias is controlled configuration from the keystore.
        interceptor.setSecurementSignatureUser("sender-signing-key");

        // Private-key password/unlock supplied via secret config
        // and an appropriate callback mechanism (not hard-coded here).
        return interceptor;
    }

    @Bean
    public WebServiceTemplate securePartnerTemplate(
            Wss4jSecurityInterceptor outboundWss4j) {

        WebServiceTemplate template = new WebServiceTemplate();

        template.setInterceptors(
            new ClientInterceptor[] { outboundWss4j });

        // Also configure SOAP message factory, JAXB/OXM,
        // HTTPS/mTLS message sender, URI, timeouts, and if required,
        // inbound response security validation.
        return template;
    }
}
```

**Intentional skeleton:** the code only demonstrates **WSS4J wiring**, not a runnable production client. To sign, WSS4J needs access to the private key in a keystore/HSM via a configured password/callback mechanism; `WebServiceTemplate` needs a marshaller, unmarshaller, message factory, HTTP sender, URI, and response security policy. The `Crypto` bean must also be constructed from securely provisioned trust/key configuration.

Never hard-code `setSecurementPassword("example")` in source repositories and deploy it to production. Where your API version supports callbacks or secret injection, load secrets from a secret manager and never log them. When separating `ClientInterceptor` and `EndpointInterceptor`, confirm the WSS4J interceptor is wired on the right outgoing/incoming path.

### 13.2. Encrypting for the Partner's Public Certificate

When a partner requires Body encryption, the client may need the `Encrypt` action and configuration such as:

```java
interceptor.setSecurementActions(
    "Timestamp Signature Encrypt");

interceptor.setSecurementEncryptionCrypto(
    partnerEncryptionCrypto);

// Provisioned alias pointing to the receiver's public cert.
interceptor.setSecurementEncryptionUser("partner-encryption-cert");
```

`partnerEncryptionCrypto` and the alias represent verified configuration data. Do not confuse the four roles:

- **`securementSignatureCrypto`** must access the **client's private signing key**.
- **`securementEncryptionCrypto`** needs the **trusted public certificate of the receiver** to encrypt the key.
- **`validationSignatureCrypto`** trusts/verifies signatures on inbound messages.
- **`validationDecryptionCrypto`** needs the **local receiver's private key** to decrypt inbound messages.

Exact property names and how `Crypto` is supplied can vary across Spring-WS/WSS4J versions; compile and integration-test against your real dependency BOM.

### 13.3. Clients Must Validate SOAP Responses If Required by Contract

Many examples sign requests but forget to verify responses. If your application relies on `CancelOrderResponse` content to update state or trigger payments, define:

- Does the server response require a signature?
- Who is allowed to sign responses (certificate identity)?
- Does the response timestamp have an age limit?
- Must the response be encrypted so only the client can read it?
- Are SOAP Faults signed/encrypted per profile?
- Is verification enforced **before** the domain client consumes the response?

If a response is tampered with on a hop or the server certificate is no longer trusted, the client must reject it when required by policy. TLS protects only single hops; if cross-intermediary message protection is required, validate WS-Security on responses too.

## 14. UsernameToken in WSS4J: Enable Only What Was Agreed

A legacy integration may use UsernameToken instead of XML Signature/X.509. On the server, a conceptual configuration fragment:

```java
interceptor.setValidationActions("UsernameToken Timestamp");

// Callback/validator verifies credentials against an identity store,
// never allowing an arbitrary request to grant itself permissions.
interceptor.setValidationCallbackHandler(usernameTokenCallback);
```

On the client, depending on the UsernameToken Profile mode:

```java
interceptor.setSecurementActions("UsernameToken Timestamp");
interceptor.setSecurementUsername("partner-a");

// Password injected securely, never literal in code.
// PasswordType/nonce/created must match the partner security profile.
```

**Warning:** WSS4J callback handlers have multiple usage modes (private-key password, UsernameToken password, decryption). Never write a static callback returning **the same password for every identifier**. Credential lookup must resolve valid identities, tenant scopes, and secret stores, then verify the exact token/profile type.

### 14.1. UsernameToken Does Not Equal a Signed SOAP Body

Even if UsernameToken authenticates successfully, if the Body or business-critical headers **are not signed**, an untrusted SOAP intermediary could modify the payload after authentication under your threat model. When end-to-end integrity is required, use XML Signature per policy or a mutually approved mechanism—not just Timestamp and UsernameToken.

### 14.2. PasswordDigest Does Not Automatically Guarantee Anti-Replay in Every Setup

Nonce + Created support anti-replay, but **the server must actively enforce freshness and uniqueness**. Check WSS4J's replay cache, size/TTL, clock skew, and multi-instance behavior; do not assume a valid PasswordDigest cannot be reused.

Furthermore, legacy UsernameToken PasswordDigest uses SHA-1 per profile; that is no reason to turn off TLS or use low-entropy secrets. For new systems, evaluate stronger token/certificate-based policies and modern interoperability agreements.

## 15. Mandatory Checks Beyond XML Signature Cryptography

A mathematically valid signature does not guarantee the entire SOAP message is safe.

### 15.1. Signed Parts and XML Signature Wrapping

Controls to enforce:

- The **actual Body** read by the application must be the signed Body.
- Unique `wsu:Id` values with no duplicate IDs causing ambiguity.
- Signed `wsa:Action`/`wsa:To` or transaction headers if they influence routing, tenant, or authorization.
- Disallow unsigned elements substituting for signed elements inside the SOAP Body.
- Disallow arbitrary external references or dangerous XPath/transforms.
- Cap reference/transform counts to prevent CPU/memory exhaustion.
- Never implement verification yourself with regex or raw XPath text matching.
- Consume only data verified by WSS4J according to policy.

**Write a test that signs Body A and tricks the endpoint into reading Body B**, verifying the request is rejected. That is how XML Signature Wrapping vulnerabilities are caught—not merely by flipping one character in the payload.

### 15.2. Approved Algorithms and Legacy Compatibility

- Prefer modern digest/signature schemes such as SHA-256 and RSA-SHA256 or an approved contract algorithm suite.
- Never silently downgrade to SHA-1 signatures or weak encryption just because a partner sent an unverified message.
- Use AES-GCM or a cipher mode evaluated as suitable and supported by the profile/implementation.
- Use approved key transport such as RSA-OAEP when using RSA.
- Enforce minimum key lengths, allowed algorithms, and C14N transforms per security policy.
- A legacy partner may force older algorithms; if immediate upgrade is impossible, document formal risk acceptance, isolation, compensating controls, and an upgrade roadmap—never open a wildcard for the entire service.

**Note:** compatibility with modern algorithms must be verified across your WSS4J version, JCE/JCA providers, certificate/key types, and the partner's SOAP toolkit. Never assume every algorithm suite works across all stacks.

### 15.3. XML Parsers and External Entities

WS-Security operates on XML, so defend against:

- XXE/DTD external entities and internal file/network access via the parser.
- Billion Laughs / entity expansion resource exhaustion.
- Oversized SOAP Headers, excessive references, deeply nested XML.
- XML Signature Wrapping / duplicate `wsu:Id`.
- Attacker-controlled custom XPath transforms.
- Malformed UTF-8, namespace confusion, and SOAP version mismatches.

Use SOAP message factory/WSS4J parser hardening, gateway/container resource limits, and negative tests. Never disable XML secure processing when WSS4J throws an exception; adjust configuration cleanly within the implementation instead of stripping parser protections.

### 15.4. Do Not Treat SOAPAction as Authorization Proof

SOAP 1.1 `SOAPAction` or SOAP 1.2 action parameters help express/route operations, yet they are client-supplied metadata. When permissions depend on operation/recipient, bind policy to the actual endpoint/QName and signed WS-Addressing headers (when used), then enforce principal permissions inside the application service.

### 15.5. Security Must Fail Closed by Default

If middleware "allows an endpoint to run without a signature because WS-Security is disabled in a local profile," prove that profile **cannot exist in production**. Mandatory security configurations must be tested whenever new operations are added or servlet mappings/contexts change.

## 16. Ordering WS-Security, Schema Validation, and Endpoint Processing

A conceptual order for sensitive requests:

```mermaid
flowchart TD
    A["HTTPS/mTLS + HTTP size limits"] --> B["Hardened SOAP parser"]
    B --> C["EndpointMapping selects endpoint"]
    C --> D["WSS4J: token, timestamp, signature, decrypt"]
    D --> E{"Security policy valid?"}
    E -->|No| F["SOAP security fault / rejection"]
    E -->|Yes| V["XSD logical payload validation"]
    V --> R{"Schema valid?"}
    R -->|No| G["Validation SOAP Fault"]
    R -->|Yes| U["Bind JAXB/endpoint method"]
    U --> Z["Authorization + domain business rules"]
    Z --> H["SOAP response / business fault"]
```

The diagram illustrates **intended responsibilities and ordering**. XML parsing and endpoint mapping may run internal steps before interceptors; exact WS-Security decryption/validation ordering depends on the WSS4J pipeline and message factory. Do not assume every exception passes through the endpoint exception resolver.

### 16.1. Why Should Security Typically Precede Domain Processing?

- Domain services must not execute when signatures, timestamps, or certificates are invalid.
- The SOAP Body may need decryption **before JAXB/XSD can understand the logical payload**.
- Avoid logging or performing business logic on unverified data.
- Reject oversized XML/DTDs/transport sizes **before** WSS4J parses huge messages.
- XSD validation still needs to run on the decrypted/recovered logical payload.

### 16.2. Register in Order and Verify Behavior in Practice

Configuration fragment example:

```java
@Override
public void addInterceptors(
        List<EndpointInterceptor> interceptors) {

    interceptors.add(inboundWss4j());
    interceptors.add(payloadValidatingInterceptor);
    interceptors.add(auditInterceptor);
}
```

`payloadValidatingInterceptor` and `auditInterceptor` must be initialized beans registered in the proper context; this is a **fragment** illustrating ordering. Check response/fault callbacks and reverse execution order in interceptor chains as well.

Do not assume `PayloadValidatingInterceptor` can validate an encrypted Body **before** WSS4J processes encryption; write integration tests matching your SOAP version and real partner messages.

### 16.3. Response Security Cannot Be Ignored

If the WSDL/security profile requires SOAP responses or SOAP Faults to be signed/encrypted:

- The server must configure appropriate securement actions.
- The client must validate/decrypt before accepting.
- Fault resolvers may build SOAP Faults before or after interceptor callbacks; test both success and fault paths.
- A WS-Security failure before an endpoint is selected may not produce a domain fault; responses may differ between SOAP 1.1 and 1.2.
- Never log raw security headers or decrypted sensitive Bodies on error.

## 17. SOAP Faults When WS-Security Fails

A SOAP service may reject a request because:

- Missing `wsse:Security` when required by policy.
- Invalid `wsse:UsernameToken`.
- Expired timestamp or timestamp too far in the future.
- Duplicate nonce or message ID.
- Signature hash/cryptographic verification failure.
- Untrusted, expired, or unauthorized partner certificate.
- `xenc:EncryptedData` fails decryption or uses a disallowed encryption algorithm.
- Invalid security header target/mustUnderstand.
- Insufficient signed parts per policy.

### 17.1. Do Not Confuse Security Faults with Business Faults

| Error type | Example | Handling layer |
|---|---|---|
| Security | Signature validation failed | WSS4J/security pipeline |
| XML syntax | Malformed SOAP Envelope | Parser/message factory/transport |
| XSD validation | Missing required `orderId` | Schema validation interceptor |
| Authorization | Signer lacks permission to cancel order | Security/application domain |
| Business | Order already cancelled | Domain exception → SOAP fault resolver |
| Transport | TLS handshake failed | HTTP/TLS; **may have no SOAP Fault** |

Never map a signature failure to `ORDER_NOT_FOUND`. When rejected at the security layer, the provider must **not execute the business endpoint**.

### 17.2. Public Fault Reasons Must Be Safe

Illustrative SOAP 1.1 fault fragment:

```xml
<soap:Fault xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/">
  <faultcode>soap:Client</faultcode>
  <faultstring>Security validation failed</faultstring>
</soap:Fault>
```

This is a **generic illustrative reason**; specific WS-Security Fault codes such as invalid token/security fault may use distinct QNames/profiles, and SOAP 1.2 uses Sender/Receiver. Do not hand-craft Fault strings when Spring-WS/WSS4J provides version-aware Fault generation.

Never expose keystore aliases, truststore URLs, stack traces, raw tokens, private key paths, or decrypted plaintext inside SOAP Faults. Return only public codes/reasons aligned with security policy and client compatibility.

### 17.3. HTTP 500 or TLS Failures Do Not Prove a SOAP Fault

In SOAP over HTTP, WS-Security failures may return a SOAP Fault with a binding-specific HTTP status. However, TLS errors occur **before HTTP**, so there is no SOAP Envelope to return. Gateways can also return HTML errors instead of SOAP XML.

A SOAP client must distinguish a received SOAP Fault from `IOException`, TLS trust exceptions, HTTP errors lacking a SOAP Body, and JAXB unmarshalling errors.

## 18. WS-Security and MTOM/XOP Attachments

A SOAP service may transmit `multipart/related` MTOM to optimize large PDFs/images. In that case, requiring "sign the SOAP Body" may **not be enough** to protect binary MIME attachments under your threat model.

### 18.1. Avoid Misunderstandings About XOP

- Logical XML uses `xs:base64Binary`.
- The wire XML root part may use `xop:Include href="cid:..."`.
- Actual bytes reside in a separate MIME part.
- SOAP XML signatures, XOP transforms, and WS-Security attachment protection must align per profile.
- Signing a Content-ID reference **does not automatically prove** the binary bytes of the MIME part were signed.

If end-to-end integrity is required, check the attachment security profile and WSS4J support, and test **modifying a single byte in the MIME part** after signing: the receiver must reject if attachment protection is required.

### 18.2. MTOM Security Checks

1. Multipart messages match MIME Content-ID to `xop:Include`.
2. Binary parts maintain checksum integrity.
3. Body/header/attachments are signed/encrypted per agreed policy.
4. Altering MIME bytes, duplicating Content-IDs, or changing `href` → rejected when integrity policy requires.
5. XML/XOP reconstruction does not bypass schema validation.
6. Content length and attachment size/count limits are enforced before buffering.
7. Memory/CPU remain within bounds during signature verification and encryption of large files.
8. Clients on other stacks can read MIME parts and verify signatures.

**Do not treat `Jaxb2Marshaller#setMtomEnabled(true)` as a security setting.** It enables binary optimization on the OXM path; WS-Security has separate configuration and tests.

## 19. Testing WS-Security: Cover Both Happy Paths and Negative Paths

A test showing only that a properly signed request passes WSS4J **does not prove** the server rejects attacked requests. Your test suite must cover **presence, validity, and scope** of protection.

### 19.1. Core Test Matrix

| # | Scenario | Expected outcome |
|---|---|---|
| 1 | Signed Timestamp + signed Body + trusted cert | Proceeds if policy/authorization passes |
| 2 | Missing `wsse:Security` | Rejected if required by profile |
| 3 | Header present but missing Signature | Rejected |
| 4 | Single byte modified in signed Body | Rejected |
| 5 | Signature covers only a secondary element, not the real Body | Rejected |
| 6 | Duplicate `wsu:Id` / XML Signature Wrapping | Rejected |
| 7 | Valid signature from untrusted self-signed cert | Rejected |
| 8 | Expired / not-yet-valid cert | Rejected |
| 9 | Certificate with wrong key usage/EKU | Rejected per PKIX policy |
| 10 | Signer cert trusted but not mapped to an authorized partner | Rejected by authorization/identity mapping |
| 11 | Expired Timestamp | Rejected |
| 12 | `Created` too far in the future | Rejected |
| 13 | Tampered signed Timestamp | Rejected |
| 14 | Exact replay of a signed message | Rejected or handled idempotently per replay policy |
| 15 | PasswordText with wrong password | Rejected |
| 16 | PasswordDigest with wrong nonce/created | Rejected |
| 17 | Duplicate nonce within validity window | Rejected if required by replay policy |
| 18 | Mismatched SOAP Header `mustUnderstand`/role | Rejected per SOAP policy |
| 19 | Tampered EncryptedData / invalid authentication tag | Rejected |
| 20 | Ciphertext using disallowed algorithm | Rejected |
| 21 | EncryptedKey using wrong recipient cert | Fails decryption / rejected |
| 22 | Sign-then-encrypt vs encrypt-then-sign profile mismatch | Rejected or handled strictly per profile, no silent downgrade |
| 23 | Signed `wsa:To`/`Action` tampered | Rejected when policy requires signing |
| 24 | Schema-valid SOAP Body from unauthorized principal | Rejected at authorization |
| 25 | Invalid WS-Security + domain endpoint writes DB | Endpoint **is never invoked** |
| 26 | SOAP 1.1 client calling SOAP 1.2 binding | Version/binding error without bypassing security |
| 27 | Unsigned response when policy requires signing | SOAP client rejects |
| 28 | Untrusted response signer | SOAP client rejects |
| 29 | XML containing DTD/XXE payload | Parser/security rejects per hardening |
| 30 | XOP MIME bytes altered after signing | Rejected if attachment integrity is required |
| 31 | Keystore rotated with new cert properly provisioned | Happy path works after rollout |
| 32 | Old cert revoked per policy | Rejected after effective cutoff |

### 19.2. `MockWebServiceClient` and Integration Testing

`MockWebServiceClient` lets you test Spring-WS endpoint mappings/interceptors inside the ApplicationContext, but you must supply **a validly signed SOAP message** to pass WSS4J. Without a test private key/certificate, a plain payload cannot "magically" pass signature validation.

Useful workflow:

1. Use **dedicated test keystores/truststores**, never production keys.
2. Build SOAP requests using a real WSS4J test client or valid signed XML fixtures.
3. Send via `MockWebServiceClient` when the framework test path genuinely executes security interceptors.
4. Spy on domain services to prove they **do not run** on unsigned/invalid messages.
5. Run real HTTP tests for TLS/mTLS, proxies, Content-Type, SOAPAction, WS-Security, and client interoperability.

Do not just assert `clientOrSenderFault()` and assume validation works: malformed XML or mapping failures can produce similar Faults. Tests must assert the **security-policy cause**, failure conditions, and that domain methods were never called.

### 19.3. Two-Sided WSS4J Integration Test

To generate validly signed requests, configure a `WebServiceTemplate` test client with an outbound `Wss4jSecurityInterceptor` using a **test private key** and send to a Spring-WS test server running inbound validation with a **test truststore**.

Sequence diagram:

```mermaid
sequenceDiagram
    participant C as Test SOAP client
    participant W as Client WSS4J
    participant S as Spring-WS server
    participant V as Server WSS4J
    participant E as Endpoint
    C->>W: JAXB CancelOrderRequest
    W->>W: Timestamp + XML Signature
    W->>S: SOAP Envelope (signed)
    S->>V: Validate actions and trust
    alt Invalid signature / timestamp / signer
        V-->>C: SOAP security fault
        Note over E: Domain endpoint does not run
    else Security valid
        V->>E: Invoke with verified message
        E-->>C: SOAP response / business fault
    end
```

This test exercises the **real message security path** much better than a unit test merely serializing `ds:Signature`. Still, TLS/HTTP-specific behavior requires testing over a real servlet/network with certificates and proxy profiles.

### 19.4. Interoperability Must Be Tested Against Other SOAP Toolkits

When integrating with .NET WCF, Apache CXF, IBM/WebSphere, or other SOAP gateways, verify:

- SOAP version and WS-Addressing/WS-SecurityPolicy compatibility.
- UsernameToken password type, nonce encoding, timestamp format.
- X.509 BinarySecurityToken reference style and Certificate Subject Key Identifier/IssuerSerial if used by profile.
- XML canonicalization and signed-part references/transforms.
- Signature/digest/encryption algorithms and key-transport profiles.
- Timestamp skew, replay behavior, and time synchronization.
- Client/server certificate chains and rotation.
- SOAP Fault shape for security errors.
- MTOM/XOP attachment signatures where applicable.
- Never silently "loosen" policy after an interoperability error; require explicit testing and approval.

### 19.5. Test Fail-Closed Behavior When Adding a New Endpoint

Add a new `@PayloadRoot` method without any special security annotations and send an unsigned request. If security is mandatory across the entire SOAP surface, the request **must be rejected**. This catches registration/scope gaps that a `CancelOrder` happy-path test would miss.

## 20. Diagnosing WS-Security and Operational Observability

| Symptom | Likely cause | What to check |
|---|---|---|
| Missing signature despite Security Header | Only UsernameToken/Timestamp present, Signature action missing | SOAP wire payload, validation actions |
| Signature validation failed | Altered XML, canonicalization, digest, different key | Signed references, certificate, transforms |
| Certificate not trusted | Trust chain/CA or identity mismatch | PKIX/truststore, signer identity |
| Cert trusted yet still rejected | Identity lacks business permission | Principal/tenant/resource authorization |
| Timestamp expired or Created in future | Clock skew/TTL mismatch | NTP, UTC, Created/Expires |
| UsernameToken digest mismatch | Nonce bytes, Created string, different secret | Token profile and WSS4J callback |
| Message replayed | Replay cache disabled or not shared across replicas | Nonce/message ID TTL and domain idempotency |
| Signature valid yet Body altered | Signed wrong XML part or Signature Wrapping | Actual signed Body and unique `wsu:Id` |
| Decryption failed | Wrong receiver cert/private key/algorithm | EncryptionUser, decrypt Crypto, OAEP/AES |
| SOAP 1.2 mustUnderstand fault | Mismatched SOAP version/role/header target | Envelope namespace, role, mustUnderstand |
| WSS4J never executes | Bean not attached to right chain | Server addInterceptors/client setInterceptors |
| SOAP Fault never reaches business resolver | Security rejects before endpoint | WSS4J/interceptor fault handling |
| Errors spike after certificate rotation | Stale alias/trust chain, missing overlap | Keystore/truststore rollout |
| Tampered MTOM attachment accepted | Attachment bytes outside security protection | Attachment transforms/profile |
| CPU/heap spikes during verification | Oversized SOAP, many references, slow crypto provider | XML limits, WSS4J metrics, HSM latency |

### 20.1. Error Investigation Sequence

1. Confirm the request reached the right SOAP servlet/URL over HTTPS/mTLS with the right SOAP version and binding.
2. Verify WSS4J validation is registered in the proper context and runs before domain logic.
3. Inspect **security outcome metadata**: missing token, invalid signature, expired timestamp, untrusted cert, decryption error, replay.
4. Check UTC/NTP, timestamp/clock skew, and replay-cache status.
5. Check signer certificate trust, key usage, and identity-to-partner mapping.
6. Verify the Body and headers **actually processed by the application** are in the mandatory signed parts.
7. If encrypted, confirm receiver private key, algorithm suite, and decrypted XML QName.
8. Separate XSD/JAXB errors from security errors and domain authorization errors.
9. Re-run a reproducing negative test: invalid requests must be rejected and domain methods must not run.

### 20.2. Never Log Plaintext Tokens or Full SOAP Envelopes

An internal log event may include metadata such as:

```text
event=soap_security_rejected
correlationId=REQ-2026-0001
endpoint=CancelOrder
contractVersion=orders-v1
reasonCategory=INVALID_SIGNATURE
partnerProfile=partner-a
time=2026-11-27T02:00:00Z
```

Never log raw UsernameTokens, PasswordText/Digest, full `BinarySecurityToken`, private keys, WS-Security Headers, decrypted Bodies, or truststore passwords. Public SOAP Faults must not reveal key aliases, stack traces, truststore paths, or exploitable user details.

For client-supplied correlation IDs, bound length and allowed characters before logging and restrict access to logs/traces.

### 20.3. Distinguish Contract Errors from Security Errors

- SOAP Body QName does not match `@PayloadRoot` → likely endpoint mapping/XSD.
- JAXB missing `ObjectFactory`/wrong namespace → OXM error.
- Valid signature yet missing `orderId` → XML Schema error.
- Schema-valid yet partner cannot cancel order → authorization.
- Business error code like `ORDER_ALREADY_CANCELLED` → domain fault.
- WSS4J rejects before endpoint → security fault.

Do not weaken security policies to work around JAXB, XSD, or routing bugs at other layers.

## 21. Practice: SOAP `CancelOrder` with X.509 Signature and Timestamp

Use **dedicated test CA/keystores/truststores**—never production credentials.

### Phase A — Preparation

1. Choose SOAP 1.1 or SOAP 1.2, WSDL/XSD, and SOAPAction per contract.
2. Generate JAXB classes from XSD; verify `@PayloadRoot`/namespace and method signatures.
3. Create a test client signing keypair and separate keystore for the private key.
4. Create a test server truststore containing the approved trust anchor.
5. Create an **untrusted** signer certificate to test trust failures.
6. Finalize the security profile: Timestamp + Signature, signing Body and Timestamp.
7. Choose strong algorithms supported by both SOAP stacks, e.g., RSA-SHA256 per policy.
8. Set TTL, clock skew, nonce/message ID, and replay-cache policies.

### Phase B — Spring-WS Provider

9. Register inbound `Wss4jSecurityInterceptor` in the endpoint mapping chain.
10. Configure validation actions and signature Crypto from the trusted keystore/truststore setup.
11. Verify the **actual Body and Timestamp** belong to signed parts.
12. Add schema validation for logical payloads and domain authorization.
13. Use a spy to confirm the domain method **is not called** when WSS4J rejects.
14. Confirm SOAP Faults do not leak tokens, secrets, or internal paths.

### Phase C — Client and Interoperability

15. Create `WebServiceTemplate` with JAXB marshaller, SOAP message factory, and HTTPS message sender.
16. Register outbound WSS4J to sign Body and timestamp with the test private key.
17. Send a signed request; server verifies and executes the operation when authorized.
18. If responses must be signed, add server securement and client-side validation.
19. If the contract requires encryption, use the receiver's public cert and receiver's decryption private key.
20. Verify sign-then-encrypt / encrypt-then-sign per **agreed policy**.
21. Call the same service from another SOAP toolkit to validate canonicalization, token references, and algorithms.

### Phase D — Security-Negative Tests

22. Send a request missing `wsse:Security` → rejected.
23. Strip the signature or alter one byte in the signed Body → rejected.
24. Use an untrusted/expired signer certificate → rejected.
25. Send an expired or far-future Timestamp → rejected.
26. Replay an identical signed request → handled by replay policy.
27. Use duplicate `wsu:Id` or wrapped alternative payloads → rejected.
28. Use a verified principal lacking cancel permission → rejected.
29. Test UsernameToken with wrong password/nonce if the service supports this token type.
30. Test wrong encryption cert, tampered ciphertext, or disallowed algorithm → rejected.
31. For MTOM, alter binary MIME attachment after signing → rejected when policy protects attachments.
32. Add a new endpoint and send an unsigned request → rejected if security is mandatory across the SOAP surface.

### Phase E — Operations

33. Rehearse certificate rotation with overlap windows and revocation handling.
34. Verify TLS/mTLS chains, hostname verification, and proxies.
35. Measure latency/CPU/heap when signing, verifying, and decrypting large SOAP payloads.
36. Set up metrics for security failure classes without logging raw secrets.
37. Test the replay cache across multiple server replicas.
38. Document WS-SecurityPolicy/profile, signed parts, trust identities, and tests in integration docs.
39. Run positive/negative-path tests in CI and HTTP interoperability tests in staging.

### Self-Check Questions

1. What capabilities does WS-Security add beyond HTTPS?
2. Does the presence of a `wsse:Security` Header mean the token has been verified?
3. Is a UsernameToken PasswordText encrypted simply by being inside the SOAP Header?
4. What do Nonce/Created and PasswordDigest solve, and why is TLS still necessary?
5. Does embedding an X.509 BinarySecurityToken alone prove possession of the private key?
6. Why must both signature correctness and the trust chain be verified?
7. Is a signed Timestamp without a replay cache enough to prevent replay?
8. What discrepancy between the signed element and processed element does XML Signature Wrapping exploit?
9. Which keys and data do `EncryptedKey` and `EncryptedData` protect?
10. Are sign-then-encrypt and encrypt-then-sign inherently equivalent?
11. Why can TLS identity and XML signer identity differ?
12. Does `setValidationActions("Timestamp Signature")` automatically guarantee the actual Body was signed?
13. Where must a WSS4J interceptor be registered so it executes on incoming SOAP requests?
14. Why must `setValidateRequest(false)` never be disabled in production?
15. Why can a signer with a valid signature still be rejected by authorization?
16. Is a WSS4J error guaranteed to pass through a business `EndpointExceptionResolver`?
17. With MTOM, does signing `xop:Include` automatically protect binary attachment bytes?
18. Which test proves an untrusted signed request **does not invoke the domain endpoint**?

## 22. Definition of Done: WS-Security in Spring-WS

A SOAP integration with WS-Security must prove **correct wire configuration and non-bypassability**, rather than merely claiming the application has a WSS4J bean.

### 22.1. Contract and Policy

- [ ] XSD/WSDL, SOAP 1.1/1.2 bindings, and SOAPAction/WS-Addressing are consistent between provider and consumer.
- [ ] WS-SecurityPolicy or security profile document is approved, specifying token types, roles, mustUnderstand, and action ordering.
- [ ] Required SOAP Header blocks, Body, Timestamp, and transaction headers are properly signed/encrypted.
- [ ] Security profile distinguishes HTTP TLS/mTLS, XML Signature/Encryption, trust, and replay without conflating them.
- [ ] Security error structures and SOAP Faults are safely defined without leaking sensitive information.
- [ ] No arbitrary XSD/WSDL edits were made just "to make it run" after adding WS-Security.

### 22.2. Tokens, Timestamps, and Replay

- [ ] UsernameToken or X.509 tokens are verified via real credential/trust policies, not merely valid XML syntax.
- [ ] If using PasswordText, transport security and log redaction are enforced; credentials are never hard-coded.
- [ ] If using PasswordDigest, nonce/created/secret/replay-cache match profile and legacy SHA-1 is not chosen for new designs.
- [ ] Timestamps have bounded TTL/skew using accurate UTC/NTP clocks; expired/future timestamps are rejected.
- [ ] Timestamps are signed if required by profile; verified not to be altered.
- [ ] Replay cache has appropriate retention/uniqueness and cannot be bypassed across multiple replicas.
- [ ] State-changing operations have idempotency/transaction policies independent of the replay cache.

### 22.3. Signatures, Certificates, and Encryption

- [ ] XML Signatures use allowlisted digest/signature algorithms and sign the exact SOAP Body processed by the endpoint.
- [ ] Headers affecting recipient, routing, tenant, or authorization are signed when required by policy.
- [ ] Duplicate IDs, XML Signature Wrapping, transforms, and external references are checked/blocked.
- [ ] Signer certificates are verified for chain, trust anchor, validity, revocation, key usage/EKU, and partner identity mapping.
- [ ] Private keys never appear in code/logs or SOAP Headers; protected via keystore/HSM/secret manager.
- [ ] Encryption uses the right receiver public certificate and local receiver private key; cipher/key-transport suites are approved.
- [ ] Sign-encrypt order and protected-part scope are verified with the partner's SOAP toolkit.
- [ ] If MTOM is used, attachment bytes are protected per policy rather than assuming a signed XOP reference suffices.

### 22.4. Spring-WS Pipeline, Testing, and Operations

- [ ] Server WSS4J interceptor is wired into the right SOAP endpoint mapping chain; client WSS4J is wired into the right `WebServiceTemplate`.
- [ ] Request validation and, where contracted, response/SOAP Fault validation are implemented.
- [ ] Security validation runs **before** sensitive domain operations execute.
- [ ] XSD/JAXB validation and domain authorization operate independently after security checks.
- [ ] XML parsing restricts DTD/XXE, entity expansion, XML depth/size, and excessive signature references.
- [ ] Positive paths exist for valid tokens/signatures/crypto, and negative paths exist for missing/tampered/untrusted/expired/replay/wrapping cases.
- [ ] Tests prove domain services are never invoked for security-invalid requests.
- [ ] HTTP/TLS/mTLS integration, proper SOAP 1.1/1.2 bindings, and client interoperability tests exist.
- [ ] Certificate rotation, revocation, and expiration alerts are rehearsed in staging.
- [ ] Security error metrics/logs use safe correlation IDs and never store plaintext tokens, signature secrets, private keys, or decrypted payloads.

**Remember:** WS-Security is more than adding `<wsse:Security>` to a SOAP Header. A secure integration requires **verified tokens, Timestamps with replay protection, signatures covering the right XML parts, trusted certificates, recipient-specific encryption, business authorization, and fail-closed testing**. TLS/mTLS, XSD/JAXB, SOAP Faults, and WS-Security complement each other; none replaces the others.

## 23. References

- [OASIS — WS-Security SOAP Message Security 1.1.1](https://docs.oasis-open.org/wss-m/wss/v1.1.1/os/wss-SOAPMessageSecurity-v1.1.1-os.html): `wsse:Security` standard, token references, signatures, encryption, and SOAP security semantics.
- [OASIS — UsernameToken Profile 1.1.1](https://docs.oasis-open.org/wss-m/wss/v1.1.1/os/wss-UsernameTokenProfile-v1.1.1-os.html): Username, PasswordText, PasswordDigest, Nonce, and Created.
- [OASIS — X.509 Token Profile 1.1.1](https://docs.oasis-open.org/wss-m/wss/v1.1.1/os/wss-x509TokenProfile-v1.1.1-os.html): BinarySecurityToken, certificates, and token reference forms.
- [OASIS — WS-SecurityPolicy 1.3](https://docs.oasis-open.org/ws-sx/ws-securitypolicy/200702/ws-securitypolicy-1.3-spec-os.html): signed/encrypted parts, security bindings, tokens, and algorithm suites.
- [W3C — XML Signature Syntax and Processing 1.1](https://www.w3.org/TR/xmldsig-core1/): SignedInfo, Reference, canonicalization, and signature verification.
- [W3C — XML Encryption Syntax and Processing 1.1](https://www.w3.org/TR/xmlenc-core1/): EncryptedData, EncryptedKey, and content encryption.
- [W3C — SOAP 1.1](https://www.w3.org/TR/2000/NOTE-SOAP-20000508/): SOAP Envelope/Header/Fault and actor/mustUnderstand.
- [W3C — SOAP 1.2 Part 1](https://www.w3.org/TR/soap12-part1/): SOAP Header role/mustUnderstand, Envelope, and Fault semantics.
- [Spring Web Services — Reference Documentation](https://docs.spring.io/spring-ws/docs/current/reference/html/): WS-Security integration, WSS4J interceptor, client/server configuration, and contract-first SOAP.
- [Spring Web Services — Wss4jSecurityInterceptor API](https://docs.spring.io/spring-ws/docs/current/api/org/springframework/ws/soap/security/wss4j2/Wss4jSecurityInterceptor.html): validation/securement actions and crypto properties.
- [Apache WSS4J — Official Project](https://ws.apache.org/wss4j/): WSS4J engine, crypto/trust, UsernameToken, and security actions.
- [Apache WSS4J — Configuration](https://ws.apache.org/wss4j/config.html): configuration properties, actions, signature/encryption, and callbacks.
- [OASIS — WS-Security SOAP Messages with Attachments Profile 1.1.1](https://docs.oasis-open.org/wss-m/wss/v1.1.1/os/wss-SwAProfile-v1.1.1-os.html): signing/encrypting SOAP attachments.
- [W3C — XML-binary Optimized Packaging](https://www.w3.org/TR/xop10/): XOP Include and binary MIME packaging.
- [OWASP — XML Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/XML_Security_Cheat_Sheet.html): XXE, DTD, entity expansion, and XML parser hardening.
- [OWASP — Web Service Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Web_Service_Security_Cheat_Sheet.html): SOAP security, TLS, authentication, and validation controls.
