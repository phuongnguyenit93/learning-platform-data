# Signing Keys, Encryption Keys, and the Sender–Receiver Relationship

## 1. Why Must Signing and Encryption Use the Right Key from the Right Party?

In the **SPRING_WEB_SERVICES** module, SOAP services are built **contract-first**: XSD/WSDL defines the messages, JAXB/OXM maps XML–Java, Spring Web Services implements `@Endpoint` and `WebServiceTemplate`, while SOAP Faults, interceptors, XML security, WS-Security, certificates, and interoperability tests ensure reliable enterprise integrations.

When a SOAP client sends order data to a partner, it usually needs two guarantees:

- **Integrity and sender authenticity:** the receiver verifies that the signed parts have not been tampered with and authenticates the signer.
- **Content confidentiality:** only the designated recipient can decrypt sensitive XML parts.

These two goals drive **two opposite key-usage directions**:

**Signing:** the **sender** signs using **its own private signing key**; the **receiver** verifies the signature using the **sender's public signing key/certificate**.

**Encryption:** the **sender** encrypts using the **receiver's public encryption key/certificate**; the **receiver** decrypts using **its own private decryption key**.

Mixing up these roles leads to failures to sign, failures to decrypt, checking the wrong certificate, or mistakenly asking one organization to share its private key with another. In a proper design, **a partner never needs your private key just to verify your signatures or encrypt messages to you**.

### Learning Objectives

After this lesson, you will be able to:

1. Distinguish public keys, private keys, X.509 certificates, keystores, truststores, and key aliases.
2. Identify the right key for **signing, signature verification, encryption, and decryption** on each side.
3. Apply the rules to **client → server** SOAP requests and **server → client** SOAP responses.
4. Understand how XML Encryption uses hybrid encryption: a symmetric key protects the content, and an asymmetric key protects the symmetric key.
5. Distinguish **SOAP message-level** keys from **HTTPS/TLS and mTLS** certificates.
6. Explain the `Crypto` properties on `Wss4jSecurityInterceptor`.
7. Manage certificate trust, signer identity, authorization, key aliases, and key lifecycles.
8. Design signed/encrypted parts properly for SOAP Body, Timestamp, and WS-Addressing Headers.
9. Explain what changes between sign-before-encrypt and encrypt-before-sign.
10. Write positive and negative tests for wrong keys, untrusted certs, and tampered XML.

## 2. Two Questions That Determine Key Direction

Before assigning any `Crypto` or `KeyStore` in Spring-WS, ask:

**Who needs to prove they sent the message?** That is the **holder of the private signing key**. The receiver holds the public signing certificate and trust policy to verify it.

**Who needs to read the encrypted content?** That is the **holder of the private decryption key**. The sender needs the receiver's public encryption certificate to encrypt for the right target.

~~~mermaid
flowchart LR
    subgraph A["Sender A"]
        A1["Private signing key A"] --> A4["Sign XML parts"]
        A2["Public encryption certificate B"] --> A5["Encrypt XML parts"]
        A3["SOAP plaintext"] --> A4
        A4 --> A5
    end
    subgraph B["Receiver B"]
        B1["Private decryption key B"] --> B4["Decrypt"]
        B2["Trusted signing certificate A"] --> B5["Verify signature"]
        B3["Encrypted and signed SOAP"] --> B4
        B4 --> B5
    end
    A5 -->|"SOAP on wire"| B3
~~~

The diagram shows a **sign-before-encrypt** profile. The reverse profile also exists; regardless of protection order, **key ownership never changes**.

### 2.1. Four-Operation Table

| Operation | Actor | Key/Certificate Required | Purpose |
|---|---|---|---|
| **Sign** | Sender | **Sender's** private signing key | Create digital signature over XML parts |
| **Verify** | Receiver | **Sender's** public signing certificate and trust | Verify signature and signer identity |
| **Encrypt** | Sender | **Receiver's** public encryption certificate | Encrypt so only receiver can read |
| **Decrypt** | Receiver | **Receiver's** private decryption key | Recover XML plaintext |

A mathematically valid signature is **not enough**. The receiver must also verify the signer's certificate/trust, the signed XML parts, and the signer's authorization for the operation.

### 2.2. Why "Encrypting with a Private Key to Sign" Is Wrong Terminology

**Digital Signature** schemes use dedicated signing/verification algorithms; they are not "private-key encryption" applied to arbitrary payloads. With RSA-PSS, ECDSA, or EdDSA, signing is not equivalent to encrypting plaintext with a private key.

Conversely, **encryption for confidentiality** uses the recipient's public encryption key (typically to wrap a symmetric content key), and the recipient decrypts with its own private decryption key.

### 2.3. Public Keys Are Not Secret, Yet Must Be Authenticated

An attacker can publish their own public key and claim it belongs to a partner. If the client accidentally encrypts for that key, the attacker can decrypt the payload.

Therefore, onboarding a partner's public certificate requires an **onboarding/trust workflow**: verifying fingerprints/chains/pins per policy, trusted distribution channels, partner identity, and rotation handling.

## 3. Public Keys, Private Keys, and Key Pairs

An **asymmetric key pair** consists of:

- **Private key**: kept secret by the owner or authorized service; used to sign or decrypt depending on algorithm and key usage.
- **Public key**: distributed to parties needing to verify or encrypt; typically packaged in an X.509 certificate.

~~~text
Partner A:
  privateSignA  <---->  publicSignA

Partner B:
  privateDecryptB  <---->  publicEncryptB

A signs request with privateSignA.
B verifies with publicSignA.

A encrypts request with publicEncryptB.
B decrypts with privateDecryptB.
~~~

These names denote **logical roles**. An organization may hold one or more key pairs; if policy permits, one key pair may serve multiple roles, though **separating signing and encryption keys** is often preferable for key usage, rotation, and compromise blast radius.

### 3.1. What Does a Signature Protect?

When WS-Security XML Signature is properly implemented and verified:

- The XML nodes covered by `ds:Reference` cannot be altered outside permitted transforms/canonicalization.
- The receiver verifies the signature with the matching public signing key.
- If the signer identity is trusted and authorized, the receiver authenticates the sender.

Signing **does not keep content confidential**. A signed SOAP Body remains readable unless encrypted or protected on the transport channel.

### 3.2. Encryption Does Not Authenticate the Sender

If server B decrypts a SOAP Body with private key B, that proves only that the ciphertext was created so B could open it. Anyone else could also use **B's public encryption certificate** to create ciphertext addressed to B. Authenticating the sender therefore requires a signature, mTLS identity, or another contract-accepted authentication mechanism.

### 3.3. Should Signing and Encryption Keys Be Shared?

Legacy deployments may use one X.509 key pair for both signing and key transport if algorithms, certificate KeyUsage, policy, and key management allow. However, using separate key pairs usually helps:

- Rotate or revoke a signing key without affecting archived encrypted data needing decryption.
- Avoid broadening the permitted usage of a single private key.
- Enforce finer-grained access control on private keys.
- Maintain clearer audit logs: which key signs vs which key decrypts.
- Limit impact if one key pair is compromised.

Never claim every SOAP integration *must* have two pairs; verify the profile and interoperability contract.

## 4. X.509 Certificates and Trust Chains

An X.509 certificate typically contains:

- Public key.
- Subject, Subject Alternative Name, or identity metadata.
- Issuer and serial number.
- `notBefore` and `notAfter` timestamps.
- Signature algorithm and the issuer's signature.
- Key Usage, Extended Key Usage, and Basic Constraints.
- Policy or revocation extensions, when present.

**A certificate does not contain the subject's private key.** A `.cer`/`.crt` file holding only a public certificate cannot sign or decrypt.

### 4.1. Certificate Chain

~~~text
Root CA (trust anchor)
      |
      +-- Intermediate CA
               |
               +-- Partner B certificate
~~~

The receiver must evaluate the chain/anchor per trust policy; never trust a certificate merely because its Subject contains "Partner B". A system may also use certificate pinning or explicit partner trust per agreement, paired with a rotation plan.

### 4.2. A Valid Signature Does Not Mean the Signer Is Trusted

Separate questions:

1. Is `ds:SignatureValue` mathematically valid?
2. Does the verification public key match the private key that signed?
3. Is the signer's certificate trusted?
4. Does the certificate meet validity dates, usage purpose, and policies?
5. Is the signer authorized for this operation and tenant?
6. Are the critical XML Body/Header elements actually inside signed references?

Never "trust all certificates" just to make signature verification pass.

### 4.3. Certificate Expiry and Signing Time

Certificates have their own validity windows; WS-Security Timestamps and message signatures follow distinct timing policies. For real-time SOAP request–response, verify certificate validity and revocation per policy. Never ignore expiration simply because the signature is mathematically valid.

Long-term archival signature systems may have separate requirements for trusted time-stamping, archival validation, and audit; those are not automatic defaults for every SOAP service.

## 5. Keystores, Truststores, and Key Aliases

A `KeyStore` or PKCS#12 store is a **container** that can hold:

- Private key entries with certificate chains.
- Trusted certificate entries.
- Secret key entries if supported by the store type and API.
- Aliases identifying entries.

**Keystore and truststore usually name usage roles**, not necessarily two different file formats.

| Concept | Meaning |
|---|---|
| `PKCS12` / `JKS` | File/store format |
| Keystore | Store typically holding your own private keys and certificate chains |
| Truststore | Store holding partner certificates/CA trust anchors |
| Alias | Logical name of an entry inside a store |
| Store password | Credential unlocking the store |
| Key password | Credential unlocking a private key entry when required |
| Certificate alias | Name used to locate a partner's public certificate |

### 5.1. Client A's Stores

~~~text
client-a-identity.p12
    alias: client-a-signing
        - private signing key A
        - certificate chain A
    alias: client-a-decryption
        - private decryption key A
        - certificate chain A

client-a-trust.p12
    alias: partner-b-signing
        - B's trusted signing certificate/CA
    alias: partner-b-encryption
        - B's public encryption certificate
~~~

You can separate `Crypto`/stores for public encryption certificates from the truststore if policy dictates. What matters is that the certificate used to **encrypt for B** is verified to belong to B.

### 5.2. Server B's Stores

~~~text
server-b-identity.p12
    alias: server-b-signing
        - private signing key B
        - certificate chain B
    alias: server-b-decryption
        - private decryption key B
        - certificate chain B

server-b-trust.p12
    alias: client-a-signing
        - A's trusted signing certificate/CA
    alias: client-a-encryption
        - A's public encryption certificate
~~~

B does not need A's private signing key to verify, and A does not need B's private decryption key to encrypt.

### 5.3. An Alias Is Not a Global Identifier

Two stores can both have an alias named `signing` pointing to completely different keys. In WSS4J, an alias must be interpreted **together with its `Crypto` instance/store**. If `securementUsername` points to an alias in the wrong store, signing can fail or assert the wrong identity.

### 5.4. A File Named "truststore" Is Not Automatically Trustworthy

Verify entry types, file permissions, certificate provenance, and identity mapping. A file named `partner-trust.p12` can still contain mistakenly imported entries. Never base trust decisions on a filename or alias existence.

## 6. SOAP Request A → B: Exact Key Mapping

Suppose A is the SOAP client and B is the SOAP server. `SubmitOrderRequest` must be signed and encrypted.

~~~mermaid
sequenceDiagram
    participant A as Client A
    participant B as Server B
    Note over A: Own private signing key A
    Note over A: Trusted public encryption cert B
    A->>A: Marshal request, create Timestamp
    A->>A: Sign Body/headers with private signing key A
    A->>A: Encrypt Body for public cert B
    A->>B: SOAP request over HTTPS
    Note over B: Own private decryption key B
    B->>B: Decrypt with private decryption key B
    B->>B: Verify with public signing cert A
    B->>B: Validate trust, XSD, and authorization
~~~

### 6.1. Request Table

| Task | Client A (sending request) | Server B (receiving request) |
|---|---|---|
| Signature | Uses `privateSignA` | Verifies with `publicSignA` + trust |
| Encryption | Uses `publicEncryptB` | Decrypts with `privateDecryptB` |
| Timestamp | Creates `Created`/`Expires` | Checks TTL/skew/replay |
| SOAP payload | Marshals, signs/encrypts parts | Verifies/decrypts, validates XSD, processes |
| Transport TLS | Verifies B's TLS identity | Presents TLS certificate B; optionally mTLS |

### 6.2. Mistake #1: A Uses Public Cert A to Encrypt the Request

If A encrypts the request using A's public cert, server B lacks the matching private key to decrypt it. Fix this by using **B's** public encryption certificate verified during onboarding.

### 6.3. Mistake #2: B Demands Private Key A to Verify Signatures

B needs only A's public signing cert and trust policy. Asking A to transfer its private signing key to B violates key ownership and destroys the security meaning of a signature.

### 6.4. Mistake #3: Valid Signature Means Authorized for SubmitOrder

Signer A may be trusted yet unauthorized to place orders for a particular tenant. Even after message security passes, authorization must still check partner, operation, and business resource.

## 7. SOAP Response B → A: Sender and Receiver Swap Roles

Server B sends `SubmitOrderResponse` back to Client A:

~~~mermaid
sequenceDiagram
    participant B as Server B
    participant A as Client A
    Note over B: Own private signing key B
    Note over B: Public encryption cert A
    B->>B: Marshal response, create Timestamp
    B->>B: Sign with private signing key B
    B->>B: Encrypt for public encryption cert A
    B->>A: SOAP response
    Note over A: Own private decryption key A
    A->>A: Decrypt with private decryption key A
    A->>A: Verify with public signing cert B
    A->>A: Trust, policy, XSD, and business mapping
~~~

### 7.1. Response Table

| Task | Server B (sending response) | Client A (receiving response) |
|---|---|---|
| Signature | `privateSignB` | Verifies with `publicSignB` + trust |
| Encryption | Encrypts with `publicEncryptA` | Decrypts with `privateDecryptA` |
| Timestamp | Creates response timestamp | Checks TTL/skew |
| SOAP Fault | Applies separate Fault policy if specified | Identifies error and verifies per policy |
| TLS | Uses B's TLS server identity | Verifies B's TLS cert |

### 7.2. One Full SOAP Round-Trip Covers Four Task Pairs

~~~text
REQUEST  A -> B:
  Sign:       privateSignA
  Verify:     publicSignA
  Encrypt:    publicEncryptB
  Decrypt:    privateDecryptB

RESPONSE B -> A:
  Sign:       privateSignB
  Verify:     publicSignB
  Encrypt:    publicEncryptA
  Decrypt:    privateDecryptA
~~~

These key names represent roles, not a strict requirement for eight separate key pairs. Each pair's public/private keys match; policy may allow reusing a pair for signing and encryption, subject to key usage, algorithms, and rotation considerations.

### 7.3. One-Way SOAP and HTTP 202

An operation may have no synchronous SOAP business response. In that case, do not apply a response securement profile if the binding/policy expects only an acknowledgment. If the server sends an out-of-band callback, that callback becomes **a new SOAP message** where sender and receiver roles follow the same rules above.

## 8. WS-Security XML Signature and XML Encryption in the SOAP Header

WS-Security places security metadata inside the `wsse:Security` SOAP Header. Tokens may include `wsu:Timestamp`, `ds:Signature`, `xenc:EncryptedKey`, and `wsse:BinarySecurityToken`. The SOAP Body or child elements may become `xenc:EncryptedData`.

Illustrative XML skeleton:

~~~xml
<soap:Envelope
    xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:wsse="http://docs.oasis-open.org/wss/2004/01/oasis-200401-wss-wssecurity-secext-1.0.xsd"
    xmlns:ds="http://www.w3.org/2000/09/xmldsig#"
    xmlns:xenc="http://www.w3.org/2001/04/xmlenc#">
    <soap:Header>
        <wsse:Security soap:mustUnderstand="1">
            <!-- Security tokens, signature, wrapped key... -->
            <ds:Signature>
                <!-- SignedInfo, SignatureValue, KeyInfo -->
            </ds:Signature>
            <xenc:EncryptedKey>
                <!-- Wrapped content key -->
            </xenc:EncryptedKey>
        </wsse:Security>
    </soap:Header>
    <soap:Body>
        <xenc:EncryptedData>
            <!-- Encrypted XML content -->
        </xenc:EncryptedData>
    </soap:Body>
</soap:Envelope>
~~~

This is **conceptual XML, not a valid secured SOAP message**; WSS4J must generate the XML Signature References, digests, signature values, encryption algorithms, and key transports per profile.

### 8.1. `BinarySecurityToken` Is Not a Private Key

`wsse:BinarySecurityToken` can hold the signer's public X.509 certificate, never its private key. The receiver must verify both the signature and certificate trust/identity, never trusting an embedded certificate merely because it parses.

### 8.2. `EncryptedKey` Is a Wrapped Content Key

`xenc:EncryptedKey` typically carries a symmetric **content-encryption key (CEK)** protected via key transport/wrapping. It is **not the recipient's private decryption key**.

~~~text
xenc:EncryptedKey = wrapped CEK inside SOAP
privateDecryptB   = B's private secret inside B's keystore/HSM
~~~

Recipient B uses `privateDecryptB` to unwrap the CEK and then uses the CEK to decrypt `xenc:EncryptedData`.

### 8.3. A `Signature` in the Header Does Not Guarantee the SOAP Body Is Signed

An XML signature signs only nodes referenced by `ds:Reference`. Seeing `ds:Signature` does not guarantee the SOAP Body, Timestamp, WS-Addressing headers, or attachments are covered.

Inspect signed references and `securementSignatureParts` against the contract rather than merely checking for a `Signature` element name.

## 9. Hybrid Encryption: Recipient's Public Key Protects the Symmetric Content Key

Directly encrypting a large SOAP Body with RSA is usually unsuitable. A typical XML Encryption flow:

1. Generate a random symmetric content key (CEK).
2. Encrypt selected XML parts with the CEK.
3. Use the **receiver's public encryption certificate** to wrap the CEK via a key-transport algorithm.
4. Send `EncryptedData` and `EncryptedKey` inside the SOAP message.
5. Receiver uses **its own private decryption key** to recover the CEK.
6. Receiver uses the CEK to decrypt the XML ciphertext.

~~~mermaid
flowchart TD
    A["Plaintext XML"] --> B["Symmetric encryption with CEK"]
    C["Random CEK"] --> B
    C --> D["Wrap CEK for recipient"]
    E["Recipient public key"] --> D
    B --> F["EncryptedData"]
    D --> G["EncryptedKey"]
    F --> H["SOAP message"]
    G --> H
    H --> I["Recipient receives"]
    I --> J["Recipient private key unwraps CEK"]
    J --> K["Decrypt XML"]
    K --> L["Plaintext XML"]
~~~

### 9.1. Public Certificates Do Not Contain a Pre-Shared CEK

Public certificate B carries B's public key; it does not hold an AES key. The CEK is generated per session/message profile, and B unwraps it using B's private key.

### 9.2. Independent Algorithm Choices

| Decision | Example | What to Evaluate |
|---|---|---|
| Content encryption | Approved AES mode and key length | Confidentiality and ciphertext integrity/authentication per profile |
| Key transport | RSA-OAEP per compatible profile | Key type, OAEP digest/MGF, algorithm support |
| Key identification | Issuer/serial, SKI, direct reference | Enables receiver to pick the right private key |
| Encryption target | SOAP Body Content vs Element | QName and WS-Policy |
| XML Encryption version | Algorithm URIs and `KeyInfo` structure | Interoperability |

Never enable weak algorithms just because a legacy partner requests them without an exception/security review process. Modern WSS4J/Spring-WS versions may reject RSA PKCS#1 v1.5 key transport by baseline; verify your version and write negative tests.

### 9.3. Symmetric-Key Profiles Differ from Certificate-Based Models

Some WS-Security profiles use shared symmetric keys, derived keys, or security context tokens. This lesson focuses on the X.509/asymmetric model to clarify key ownership. With shared secrets, both sides share the secret, so certificate-based rules must be adapted per contract.

## 10. Sign-Before-Encrypt vs Encrypt-Before-Sign

Two common protection orders:

**Sign-before-encrypt:**

~~~text
Plaintext XML
  -> create Timestamp/Headers
  -> sign selected XML parts
  -> encrypt selected XML parts
  -> send SOAP
~~~

**Encrypt-before-sign:**

~~~text
Plaintext XML
  -> create Timestamp/Headers
  -> encrypt XML parts
  -> sign ciphertext/selected representation
  -> send SOAP
~~~

No single order fits every WSDL/WS-Policy. The order changes signed references, encrypted targets, header layout, and inbound verification steps.

### 10.1. Key Ownership Does Not Change with Protection Order

Regardless of order, the sender always signs with the **sender's** private signing key and encrypts with the **receiver's** public encryption key. The receiver always decrypts with the **receiver's** private decryption key and verifies with the **sender's** public signing cert.

### 10.2. `securementActions` Is Not the Entire Security Contract

~~~java
security.setSecurementActions(
    "Timestamp Signature Encrypt"
);
~~~

The action string alone does not specify:

- `SignatureParts`/`EncryptionParts`.
- Sender signer identity and certificate trust.
- Recipient certificate/alias.
- Algorithms and XML canonicalization.
- Protection order expected by the receiver.
- Action result order expected by your WSS4J version.

Never mechanically reverse `validationActions` relative to `securementActions` assuming it "undoes" the steps; test with real WSS4J sender/receiver instances and the official policy.

## 11. TLS Certificates and WS-Security Certificates Are Two Separate Layers

| Layer | Key/Certificate | Goal |
|---|---|---|
| HTTPS/TLS | TLS server cert/private key, CA trust; optional TLS client cert | Authenticate network peers, protect transport channel |
| WS-Security Signature | Sender private signing key, receiver trusts sender public cert | Message-level integrity and authentication |
| WS-Security Encryption | Recipient public encryption cert, recipient private decrypt key | Confidentiality of XML parts |
| Domain authorization | Verified identity, tenant, operation permissions | Control resource/operation access |

A certificate may be reused if KeyUsage/EKU, algorithms, policy, and lifecycles allow; however, many organizations separate TLS keys from SOAP message keys.

### 11.1. TLS Through a Gateway

~~~text
Client A --HTTPS--> Gateway --HTTPS--> SOAP Server B
~~~

TLS may terminate at the gateway. WS-Security signatures keep signed XML parts verifiable across multiple hops as long as they are unaltered. XML Encryption keeps selected payload parts confidential from intermediaries when only the final recipient holds the private key.

However, WS-Security **does not replace TLS**: transport peer identity, HTTP metadata, and unprotected elements still rely on properly configured HTTPS.

### 11.2. mTLS Does Not Produce a `ds:Signature`

In mTLS, the TLS client certificate authenticates the transport hop. A SOAP contract requiring XML Signature still needs a dedicated `Signature` action and its associated key material.

### 11.3. TLS Client Identity Differs from SOAP Signer Identity

If A uses certificate A1 for TLS and A2 for SOAP Signature, B must validate both per policy and correlate identity/authorization as needed. Never assume SOAP signer A2 is the same principal as TLS caller A1 without an approved mapping.

### 11.4. Key Usage / Extended Key Usage

X.509 certificates carry extension constraints. A certificate issued solely for TLS server authentication is not automatically appropriate for XML Signature or key transport. Verify certificate purpose before reuse.

## 12. Standard Key Matrix for Parties A and B

| Direction | Task | Client A Holds/Uses | Server B Holds/Uses |
|---|---|---|---|
| A → B | A signs request | **Private signing key A** | **Public signing cert A** + trust |
| A → B | A encrypts request | **Public encryption cert B** | **Private decrypt key B** |
| B → A | B signs response | **Public signing cert B** + trust | **Private signing key B** |
| B → A | B encrypts response | **Private decrypt key A** | **Public encryption cert A** |

Always check message direction before wiring any `Crypto` into Spring-WS. The same certificate A might participate in two logical roles if key usage and policy permit, yet **private keys always stay with their respective owners**, never handed to a partner "to make integration work".

### 12.1. When Only Signature Is Required

A SOAP contract may specify:

~~~text
A -> B: Timestamp + Signature
B -> A: Timestamp + Signature
Transport: HTTPS
~~~

Here `Encrypt` is unnecessary in either direction. Message confidentiality must still be protected via HTTPS and controls appropriate for the data classification.

### 12.2. When Only Encryption Is Required

With encryption alone, B decrypting a request does not tell B who sent it. B's public certificate may be known to many parties. Authentication must come from a signature, TLS/mTLS, `UsernameToken`, or another contract-approved identity mechanism.

## 13. Spring-WS `Wss4jSecurityInterceptor`: Mapping Crypto Properties

Spring-WS uses the WSS4J interceptor for message-level security. On lines supporting WSS4J 2, the typical import is:

~~~java
import org.springframework.ws.soap.security.wss4j2.Wss4jSecurityInterceptor;
~~~

API names can vary across Spring-WS releases. Always verify packages and properties against your active dependency.

| Property | Direction | Key Material Required |
|---|---|---|
| `securementActions` | Outbound | Actions to apply |
| `validationActions` | Inbound | Actions to validate |
| `securementSignatureCrypto` | Outbound Signature | **Own private signing key** |
| `validationSignatureCrypto` | Inbound Signature | **Signer public certificate/trust** |
| `securementEncryptionCrypto` | Outbound Encrypt | **Recipient public encryption certificate** |
| `validationDecryptionCrypto` | Inbound Decrypt | **Own private decryption key** |
| `securementUsername` | Outbound Signature key selection | Own signing key alias |
| `securementEncryptionUser` | Outbound Encrypt recipient selection | Recipient encryption alias |
| `CallbackHandler` | Credential/key access | Secret provider or key password |

### 13.1. Why Two Signature `Crypto` Beans Differ

Client A may declare:

~~~text
ownSigningCrypto:
  client-a-identity.p12 / client-a-signing / privateSignA

partnerSigningTrustCrypto:
  partner-b-trust.p12 / partner-b-signing / publicSignB
~~~

When **sending a request**, A needs `privateSignA`. When **receiving a response**, A needs `publicSignB` to verify. Never reuse a single catch-all `Crypto` arbitrarily if it blurs trust and identity boundaries.

### 13.2. Why Two Encryption `Crypto` Beans Differ

~~~text
recipientEncryptionCrypto:
  partner-b-encryption-public.p12 / publicEncryptB

ownDecryptionCrypto:
  client-a-identity.p12 / privateDecryptA
~~~

A uses B's public cert when encrypting requests and A's private key when decrypting responses. There is never a reason for A to receive `privateDecryptB`.

### 13.3. Aliases Belong to Entries Inside Stores

~~~java
security.setSecurementUsername("client-a-signing");
security.setSecurementEncryptionUser("partner-b-encryption");
~~~

These two strings are selectors for **two distinct targets**. An alias has meaning only relative to a `Crypto`/store; identical alias strings in different stores can point to completely different keys.

## 14. SOAP Client A: Secure Request, Validate Response

Suppose the A ↔ B contract requires Timestamp, Signature, and Encryption on both requests and responses. Client A can configure:

~~~java
import org.springframework.ws.soap.security.wss4j2.Wss4jSecurityInterceptor;

Wss4jSecurityInterceptor clientSecurity =
    new Wss4jSecurityInterceptor();

clientSecurity.setSecurementActions(
    "Timestamp Signature Encrypt"
);
clientSecurity.setValidationActions(
    "Timestamp Signature Encrypt"
);

// Outbound request A -> B:
clientSecurity.setSecurementSignatureCrypto(
    clientOwnSigningCrypto
);
clientSecurity.setSecurementUsername(
    "client-a-signing"
);
clientSecurity.setSecurementEncryptionCrypto(
    partnerBPublicEncryptionCrypto
);
clientSecurity.setSecurementEncryptionUser(
    "partner-b-encryption"
);

// Inbound response B -> A:
clientSecurity.setValidationSignatureCrypto(
    trustedPartnerBSigningCrypto
);
clientSecurity.setValidationDecryptionCrypto(
    clientOwnDecryptionCrypto
);

// Also needs key-password callbacks, signature/encryption parts,
// algorithms, trust, timestamp/replay, and SOAP/TLS configuration.
~~~

This is a **skeleton**: the `Crypto` variables must be configured as beans with stores, password callbacks, and trusted certs. `Encrypt` is documented in some Spring-WS versions while newer WSS4J layers may use `Encryption`. Use only the action tokens recognized and tested in your exact adapter version.

### 14.1. Registering the Client Interceptor

~~~java
import org.springframework.ws.client.core.WebServiceTemplate;
import org.springframework.ws.client.support.interceptor.ClientInterceptor;

WebServiceTemplate template = new WebServiceTemplate();

template.setInterceptors(new ClientInterceptor[] {
    clientSecurity
});

// Also requires marshaller/unmarshaller, SOAP factory,
// HTTPS WebServiceMessageSender, and WSDL/XSD matching the contract.
~~~

A security bean not wired into the `WebServiceTemplate` calling the partner will never process outbound requests.

### 14.2. Requests and Responses May Have Different Policies

Example:

~~~text
Request:
  UsernameToken Timestamp Signature Encrypt

Response:
  Timestamp Signature
~~~

In that case `securementActions` (outbound request) and `validationActions` (inbound response) require **two different action strings**. Do not demand the server encrypt responses just because the client encrypts requests unless the contract specifies it.

### 14.3. Out-of-Band Callbacks

If `wsa:ReplyTo` points to a callback listener, server B sends the response via a new HTTP POST. B is now the **sender** and A is the **receiver**, just like any B → A message. A's callback listener needs inbound signature validation/decryption and `RelatesTo` correlation, rather than expecting `marshalSendAndReceive` to return a business response after the initial HTTP 202.

## 15. SOAP Server B: Validate Request, Secure Response

Server B uses the exact same property types with key ownership flipped:

~~~java
Wss4jSecurityInterceptor serverSecurity =
    new Wss4jSecurityInterceptor();

serverSecurity.setValidationActions(
    "Timestamp Signature Encrypt"
);
serverSecurity.setSecurementActions(
    "Timestamp Signature Encrypt"
);

// Inbound request A -> B:
serverSecurity.setValidationSignatureCrypto(
    trustedClientASigningCrypto
);
serverSecurity.setValidationDecryptionCrypto(
    serverOwnDecryptionCrypto
);

// Outbound response B -> A:
serverSecurity.setSecurementSignatureCrypto(
    serverOwnSigningCrypto
);
serverSecurity.setSecurementUsername(
    "server-b-signing"
);
serverSecurity.setSecurementEncryptionCrypto(
    clientAPublicEncryptionCrypto
);
serverSecurity.setSecurementEncryptionUser(
    "client-a-encryption"
);

// Also requires private-key callbacks, Crypto beans, and policy.
~~~

### 15.1. Side-by-Side Comparison for the Same Request

| Request A → B | Client A | Server B |
|---|---|---|
| Signing | `securementSignatureCrypto` = private A | `validationSignatureCrypto` = public A + trust |
| Encryption | `securementEncryptionCrypto` = public B | `validationDecryptionCrypto` = private B |

For response B → A, it reverses: B signs with private B and encrypts for public A; A verifies with public B and decrypts with private A.

### 15.2. Registering Security in the Endpoint Interceptor Chain

On Spring-WS versions providing `WsConfigurer`:

~~~java
import java.util.List;

import org.springframework.context.annotation.Configuration;
import org.springframework.ws.config.annotation.EnableWs;
import org.springframework.ws.config.annotation.WsConfigurer;
import org.springframework.ws.server.EndpointInterceptor;

@Configuration
@EnableWs
public class SoapSecurityConfig implements WsConfigurer {

    private final Wss4jSecurityInterceptor serverSecurity;

    public SoapSecurityConfig(
            Wss4jSecurityInterceptor serverSecurity) {
        this.serverSecurity = serverSecurity;
    }

    @Override
    public void addInterceptors(
            List<EndpointInterceptor> interceptors) {
        interceptors.add(serverSecurity);
    }
}
~~~

This skeleton must align with your SOAP servlet, endpoint mappings, and version-specific providers. **Defining the bean yet forgetting to register it** leaves requests processed without security validation.

### 15.3. Missing Signature Must Not Turn into Success

If B requires `validationActions="Timestamp Signature Encrypt"` and A sends only `Timestamp`, B must reject the message before business side effects. Never drop `Signature` or switch to `NoSecurity` just to make integration errors vanish.

## 16. `CryptoFactoryBean` and Trusted Key Sources

Spring-WS provides ways to build WSS4J `Crypto` instances from keystore/trust resources, such as `CryptoFactoryBean` in supported releases. Check **actual API signatures and packages** before copying code, especially across Spring-WS 3.x, 4.x, and WSS4J versions.

~~~text
Secret manager / HSM / KMS
     |
     +-- Own private signing key / callback
     +-- Own private decryption key / callback

Trusted certificate onboarding
     |
     +-- Partner public signing certificate / CA trust
     +-- Partner public encryption certificate

Spring Crypto beans
     |
     +-- Wss4jSecurityInterceptor
              |
              +-- WebServiceTemplate or SOAP @Endpoint
~~~

### 16.1. Never Hard-Code Key Passwords

Never write keystore passwords, private keys, token credentials, or recovery secrets in source code, READMEs, or lesson materials. Use a secret manager or strict keystore permissions, restrict user/process access, and enforce a rotation policy.

### 16.2. PKCS12, JKS, and HSM

PKCS#12/JKS are storage formats—they do not establish trust. A private key may sit in PKCS#12 or in an HSM/PKCS#11/KMS as a non-exportable key handle. A WSS4J `Crypto` provider must be able to execute **signing** and/or **decryption** with the actual key. Never assume signing support guarantees support for every key-transport/decryption operation.

### 16.3. Restrict Which Accounts Can Read Private Keys

Service A accesses A's private key; service B accesses B's private key. A shared filesystem volume holding private keys for multiple partners invites cross-tenant exposure. Isolate secrets per service identity and audit key usage.

## 17. Signed Parts and Encrypted Parts Matter Just as Much as Choosing the Right Key

Suppose a response contains:

~~~xml
<ord:GetOrderResponse xmlns:ord="urn:example:orders:v1">
    <ord:orderId>ORD-2048</ord:orderId>
    <ord:bankAccount>masked-example</ord:bankAccount>
</ord:GetOrderResponse>
~~~

If `bankAccount` is sensitive, the encryption policy must cover the right region. If `orderId` drives authorization or idempotency, the signature policy must cover the right region. **Having the right key yet signing/encrypting the wrong XML parts is still a broken design.**

### 17.1. SOAP Version Determines the Body QName

~~~text
SOAP 1.1 Body:
  {http://schemas.xmlsoap.org/soap/envelope/}Body

SOAP 1.2 Body:
  {http://www.w3.org/2003/05/soap-envelope}Body
~~~

`securementSignatureParts` targeting the SOAP 1.1 Body QName will not match a SOAP 1.2 Body. When upgrading bindings, inspect part selectors before blaming the certificate.

### 17.2. Timestamp and WS-Addressing Headers

A signature profile may require signing:

- SOAP Body.
- `wsu:Timestamp`.
- `wsa:To`, `wsa:Action`, `wsa:MessageID`, `wsa:ReplyTo`.
- Business correlation/routing Headers.

Do not assume `securementActions="Timestamp Signature"` automatically signs the Timestamp. **Which XML parts are signed** is a separate configuration choice.

### 17.3. Content Encryption vs Element Encryption

XML Encryption can encrypt **Content** (inside the element) or **Element** (the entire element). Choose per SOAP contract, QName, and partner agreement; verify JAXB unmarshalling after decryption. Never assume every partner accepts the same XML Encryption target mode.

## 18. Certificate Onboarding: Obtaining the Right Partner Public Key

Before placing a partner certificate into Spring-WS `Crypto`, an onboarding workflow should confirm:

1. Partner/service identity and usage scope.
2. Whether the certificate is for signing, encryption, or TLS/mTLS.
3. Certificate subject, issuer, serial, fingerprint, and public key.
4. Trust chain/pinning via an independent authenticated channel.
5. Validity window, key usage, algorithm, and revocation policy.
6. Exact key alias, `Crypto` store, and deployment target.
7. Testing with real messages, a real partner, or an authorized test endpoint.
8. Rotation owner and advance notification process before certificate changes.

**Never trust a certificate attached inside `BinarySecurityToken` simply because it arrived in the SOAP Envelope.** Verifying a signature against an untrusted public key never proves the signer is trustworthy.

### 18.1. Public Encryption Cert B Used by A Must Be Verified

If A imports a spoofed or wrong public certificate and encrypts requests for it, A still produces valid-looking ciphertext; the failure surfaces only when B cannot decrypt it—or worse, if the certificate belongs to an attacker, the payload is encrypted for the attacker.

Verify B's certificate from a trusted onboarding source and run an **encryption round-trip** proving B decrypts with `privateDecryptB`.

### 18.2. Public Signing Cert A Used by B Requires Identity Mapping

B may receive A's public cert via `BinarySecurityToken` or a trust repository. B must validate the certificate chain/authorized identity and map that signer to A's allowed operations/tenants. A sender-supplied certificate never adds itself to a trust list.

### 18.3. CA Trust vs Pinning

- **CA-based trust:** certificate chain leads to an approved trust anchor, paired with identity matching.
- **Certificate/public-key pinning:** accepts only the exact registered cert/key.
- **Hybrid:** combines CA validation with pinning/expected identity checks.

Pinning can cause outages if cert updates are forgotten during rotation. Choose based on governance and test the transition window.

## 19. Private Key Management and Least Privilege

| Question | Policy |
|---|---|
| Who holds private signing key A? | A or an HSM/KMS authorized by A |
| Who holds private decrypt key B? | B or an HSM/KMS authorized by B |
| Who can use a key? | Only the least-privilege service identity |
| How is key compromise handled? | Revoke, rotate, audit, assess impact |
| Is the key exportable? | Per HSM/key policy; avoid export wherever possible |
| Who monitors usage? | Audit key operations, signer identities, and certificate lifecycles |

### 19.1. Compromised Signing Key vs Compromised Decryption Key

If `privateSignA` is leaked, an attacker can forge A's signatures within partners' trust scopes. Revoke the signer identity, replace the signing key pair, and audit potentially forged messages/transactions.

If `privateDecryptB` is leaked, an attacker can decrypt ciphertexts encrypted for the matching `publicEncryptB`, depending on captured traffic and encryption scheme. Replace the encryption key pair, distribute the new public cert to partners, and assess exposed historical data.

Rotating a signing cert does not remediate a leaked decrypt key, and vice versa.

### 19.2. An HSM Does Not Replace Certificate Trust

An HSM keeps private keys non-exportable and performs signing/decryption, yet it does not decide which partner public signing cert is trusted. Trust and authorization remain application/policy responsibilities.

### 19.3. Avoid Sharing One Keystore Across All Partners

A single keystore holding private keys for multiple tenants and mounted across all application instances widens blast radius. Separate permissions and key aliases by service identity, environment, tenant, and function; audit key usage without logging private material.

## 20. Signing Cert Rotation and Encryption Cert Rotation Follow Different Workflows

### 20.1. Rotating Signing Key A

~~~mermaid
flowchart TD
    A["A creates privateSignA-v2 and public cert A-v2"] --> B["B updates signer trust to accept v2"]
    B --> C["Both sides test v2 signatures"]
    C --> D["A switches signing alias to v2"]
    D --> E["Monitor verification failures"]
    E --> F["End transition window"]
    F --> G["B removes trust for v1 signer"]
~~~

A does not send `privateSignA-v2` to B; B needs only public cert/trust `A-v2`.

### 20.2. Rotating Encryption Key B

~~~mermaid
flowchart TD
    A["B creates privateDecryptB-v2 / publicEncryptB-v2"] --> B["B enables v2 decryption capability"]
    B --> C["A verifies public cert B-v2"]
    C --> D["A switches encryption recipient to B-v2"]
    D --> E["Verify decryption of in-flight messages"]
    E --> F["Retain private v1 across transition if policy allows"]
    F --> G["No v1 ciphertext remaining: retire v1 per policy"]
~~~

Crucial detail: if B destroys `privateDecryptB-v1` while requests or queued messages encrypted to `publicEncryptB-v1` remain, B cannot decrypt those messages.

### 20.3. Certificate Renewal Does Not Always Mean Key Rotation

A certificate can be renewed with the same key pair, or re-issued with a new key pair. Security policy must distinguish certificate validity, key lifetime, and true key rotation. Never rely on filenames or aliases to assume a key pair changed.

### 20.4. Track Expirations Independently

TLS server cert, SOAP signing cert, SOAP encryption cert, and mTLS client cert can all expire on different dates. Monitor `notAfter`, revocation, and rotation per role, with controlled rollback plans ready.

## 21. Revocation, Trust, and Authorization

An unexpired certificate can still be revoked or lose authorization to represent a partner.

### 21.1. Revocation Checking Must Be Configured and Tested

CRL/OCSP or deny-list/pinning policies may apply depending on the WSS4J `Crypto` provider and operations. Do not assume `validationSignatureCrypto` performs every CRL/OCSP check by default. Define behavior when a revocation responder is unreachable, avoiding silent fail-open outside policy.

### 21.2. A Certificate Chain Can Trust Many Entities

If a truststore trusts a broad CA, many certificates can present valid chains. You must still map signer identity/subject/issuer or pinned keys to the right partner account and allowed operations.

Example:

~~~text
Signer identity: partner-A
Allowed:
  GetOrder
  CancelOrder (partner-A tenant)
Denied:
  SubmitPayment (partner-B tenant)
~~~

### 21.3. Identity in the Body Must Match the Signer

A SOAP request carrying signer cert A yet containing `partnerId=B` in the Body must undergo authorization checks—never trust payload data merely because the signature and XSD pass. Protect routing/authorization fields in signed parts and enforce business authorization.

## 22. Wrong-Key Scenarios and Consequences

| Mistake | Can Sender Build Message? | What Does Receiver Observe? |
|---|---|---|
| A encrypts request with public cert A | Yes | B lacks private A to decrypt |
| A encrypts request with cert B-v1, B holds only key v2 | Yes | B cannot unwrap CEK |
| A signs with missing alias | Usually fails at sender | No valid request sent |
| A signs with identity C's key | Yes | B does not trust C as expected signer A |
| B verifies with public cert C | Can receive XML | Signature/trust mismatch |
| A signs Body yet omits Timestamp when policy requires | Yes | Signed-parts policy fails |
| Certificate A expired | Can send | B rejects per validity policy |
| B's response altered after signing | Response arrives | A signature verification fails |
| A uses B's public cert for encryption yet B lacks private key | Can send | B cannot decrypt |
| A uses a key-transport algorithm unsupported by B | Can send | Decryption/interoperability error |

### 22.1. Distinguishing Outbound Securement from Inbound Validation

- **Outbound securement failure:** missing private signing key, wrong alias, missing recipient encryption cert, password callback error.
- **Inbound validation failure:** untrusted certificate, invalid signature, mismatched decrypt key, expired Timestamp, WS-Security policy violation.

These two failure groups require debugging on different sides. Do not edit `validationSignatureCrypto` when the real issue is a missing recipient encryption certificate on the sender.

## 23. SOAP Faults and Safe Error Handling

When a server cannot decrypt or verify a request signature, it may not yet know the business sender or payload. Handle the failure via SOAP Fault/HTTP/security policy without invoking the domain endpoint.

- Invalid signature → reject.
- Untrusted certificate → reject.
- No matching decrypt key → reject.
- Expired Timestamp → reject per policy.
- Outbound SOAP Faults may follow a separate security policy; never assume Faults are always signed/encrypted identically to normal responses.

In Spring-WS, security securement/validation failures and SOAP Fault/transport exceptions follow distinct flows. Never convert a security exception into a successful JAXB response or retry infinitely.

### 23.1. Never Expose Key/Keystore Internals

Public SOAP Faults must never contain private key passwords, store paths, aliases, raw stack traces, or token secrets. Record root causes in secured internal logs for investigation, yet never log raw SOAP Headers or decrypted plaintext.

### 23.2. Trust Failures Differ from Mathematically Invalid Signatures

A signature can pass cryptographic math checks while the signer certificate falls outside trust policy. Classify failures clearly so nobody tries to "fix" a trust failure by enabling trust-all.

## 24. Even with the Right Keys, XML Processing Still Needs Hardening

WS-Security Signature/Encryption does not replace these layers:

| Layer | Goal |
|---|---|
| XSD validation | SOAP business payload conforms to contract |
| XXE prevention | Disallow DTDs/external entities from untrusted XML |
| Signature Wrapping defense | Business logic uses the exact verified XML nodes |
| TLS/mTLS | Authenticates and protects network peers |
| Authorization | Signer is permitted for the operation/tenant |
| Resource limits | Cap SOAP/XML size, nesting, CPU/memory |

### 24.1. XML Signature Wrapping

If a Signature validates one SOAP element while the endpoint processes another element with the same local name, the receiver can be tricked. Verify references/`wsu:Id`, enforce strict SOAP structure and business QNames, and keep the WSS4J provider updated.

### 24.2. Never Modify XML After Signing

A logging or tracing interceptor that alters SOAP namespaces, IDs, Body, or headers after signing invalidates the signature. Never deserialize and re-serialize XML merely for pretty-printing once signed.

### 24.3. Signing Only the Body May Leave Addressing Headers Unprotected

If `wsa:To`/`wsa:Action`/`wsa:ReplyTo` drive routing, policy may require signing them. Put the version-accurate QNames into signature parts and test them; never assume they are signed merely because they live inside the same SOAP Envelope.

## 25. Generating Test Certificates Without Sharing Private Keys

To practice the A → B flow, you can generate test key pairs with `keytool` in an isolated environment. These commands are for **local testing only**—never use this material in production, and never commit `.p12` files or passwords to Git.

### 25.1. Client A Generates a Signing Key Pair

~~~bash
keytool -genkeypair \
  -alias client-a-signing \
  -keyalg RSA \
  -keysize 3072 \
  -sigalg SHA256withRSA \
  -validity 30 \
  -storetype PKCS12 \
  -keystore client-a-test-signing.p12 \
  -dname "CN=Client A Test, OU=Training, O=Example, C=VN"
~~~

The tool prompts for passwords per provider/JDK. Never put production passwords on the command line or into shell history.

### 25.2. Export Public Signing Certificate A for B

~~~bash
keytool -exportcert \
  -alias client-a-signing \
  -storetype PKCS12 \
  -keystore client-a-test-signing.p12 \
  -rfc \
  -file client-a-signing-public.pem
~~~

B receives the public certificate file, verifies its fingerprint/trust, and uses it to verify A's signatures. B **does not** need the file holding A's private key.

### 25.3. Server B Generates a Decryption Key Pair

~~~bash
keytool -genkeypair \
  -alias server-b-decryption \
  -keyalg RSA \
  -keysize 3072 \
  -sigalg SHA256withRSA \
  -validity 30 \
  -storetype PKCS12 \
  -keystore server-b-test-decryption.p12 \
  -dname "CN=Server B Test, OU=Training, O=Example, C=VN"
~~~

A self-signed `keytool` demo is only for learning key direction. In production, certificates need encryption-appropriate KeyUsage/EKU/profiles and approved issuance workflows.

### 25.4. Export Public Encryption Certificate B for A

~~~bash
keytool -exportcert \
  -alias server-b-decryption \
  -storetype PKCS12 \
  -keystore server-b-test-decryption.p12 \
  -rfc \
  -file server-b-encryption-public.pem
~~~

A receives B's public cert after onboarding and uses it to encrypt requests. B keeps `privateDecryptB` inside its own store/HSM. Inspect certificate details via:

~~~bash
keytool -list -v \
  -storetype PKCS12 \
  -keystore server-b-test-decryption.p12
~~~

Never export B's private key to A. To test B → A responses as well, generate B's signing key pair and A's decryption key pair correspondingly.

## 26. Real Cryptographic Testing with Spring-WS/WSS4J

`MockWebServiceClient` helps test SOAP servers; `MockWebServiceServer` helps test `WebServiceTemplate` clients. However, **checking only for the presence of `ds:Signature` or `xenc:EncryptedKey` is insufficient**: actually verify signatures with the public cert/trust and decrypt using the receiver's private key.

### 26.1. Happy-Path A → B

1. A marshals `SubmitOrderRequest` per XSD global element.
2. A creates Timestamp.
3. A signs Body/Timestamp with `privateSignA-test`.
4. A encrypts Body for `publicEncryptB-test`.
5. B decrypts with `privateDecryptB-test`.
6. B verifies signature with `publicSignA-test` and trust policy.
7. B checks authorization that A may `SubmitOrder`.
8. B validates XSD and only then runs business logic.

### 26.2. Happy-Path B → A

1. B marshals `SubmitOrderResponse`.
2. B signs response with `privateSignB-test`.
3. B encrypts response for `publicEncryptA-test`.
4. A decrypts with `privateDecryptA-test`.
5. A verifies with `publicSignB-test` and trust policy.
6. A validates response QName/XSD and handles result.

### 26.3. Mandatory Negative Tests

| Case | Deviation from Contract | Expected |
|---|---|---|
| N1 | A uses `publicEncryptA` instead of `publicEncryptB` | B cannot decrypt |
| N2 | B uses `publicEncryptB` instead of `publicEncryptA` on response | A cannot decrypt |
| N3 | A signs with `privateSignC` | B rejects signer C |
| N4 | B signs response with `privateSignC` | A rejects signer C |
| N5 | `orderId` altered after signing | Signature verification fails |
| N6 | B holds only `privateDecryptB-v1`, message uses `publicB-v2` | Decryption fails |
| N7 | Signer certificate expired or untrusted | Trust/validity fails |
| N8 | Valid Signature yet Body omitted from signed references | Rejected per policy |
| N9 | `wsa:Action` header unsigned when required | Rejected per policy |
| N10 | Disallowed key-transport algorithm used | Rejected |
| N11 | Sender signature alias missing | Securement fails before sending |
| N12 | Recipient private decrypt key cannot be unlocked | Inbound decryption fails |
| N13 | Tampered SOAP Ciphertext | Decryption/integrity check fails |
| N14 | Valid signature yet signer lacks permission | Domain authorization fails |
| N15 | XML contains DOCTYPE/external entity | Parser rejects without external I/O |
| N16 | Duplicate signed `SubmitOrder` request | Replay/idempotency policy handles |
| N17 | SOAP 1.2 response yet signature parts target SOAP 1.1 Body | Contract/security fails |

Never share a "trust all" `Crypto` helper between both sides and treat passing tests as proof of security. Test with **independent** key pairs and truststores, including untrusted signer cases.

### 26.4. Positive JAXB Fixtures Do Not Replace Security Fixtures

A JAXB marshal/unmarshal round-trip can pass even when the client picked the wrong recipient encryption cert. Conversely, a SOAP message passing signature verification can still violate the XSD. Combine:

~~~text
XSD/WSDL/JAXB contract tests
    +
WS-Security sign/verify/decrypt tests
    +
HTTPS/mTLS integration tests
    +
Partner interoperability tests
~~~

### 26.5. Test Faults and Transport Separately

When an inbound signature fails, you may get a SOAP security Fault or a pre-endpoint error. When the HTTP/TLS handshake fails, there is no SOAP message to verify. Tests must separate security validation, SOAP Faults, XML parsing, and HTTP transport rather than lumping everything together as a "JAXB error".

## 27. Reading Errors Without Confusing Key Direction

| Symptom | Likely Cause Layer | First Inspection Step |
|---|---|---|
| Cannot find signing key | Outbound sender's own key/alias | `securementSignatureCrypto`, alias, callback |
| Cannot find encryption certificate | Outbound sender lacks recipient public cert | `securementEncryptionCrypto`, alias |
| Cannot decrypt `EncryptedKey` | Inbound recipient key mismatch | `validationDecryptionCrypto`, private key, key ID |
| Signature invalid | Wrong signer cert, tampered XML, algorithms | `validationSignatureCrypto`, signed refs |
| Signature mathematically valid yet untrusted | Trust/identity mapping | Truststore, expected partner |
| Response B → A decrypt fail | B encrypted for wrong recipient A | B's recipient cert, A's private decrypt key |
| Request A → B decrypt fail | A used wrong public cert B | A's encryption `Crypto`, B's own decrypt key |
| Fails only after rotation | Public/private key versions out of sync | Transition window, alias/fingerprint |
| TLS handshake failure | TLS/mTLS trust, not SOAP encryption | JSSE, TLS cert/hostname |
| Timestamp expiry | Message timing policy | Clock skew, TTL, replay |
| XML signature invalidated after logging | XML altered after signing | Interceptor order, canonicalization |
| SOAP Body signed yet business header unprotected | Missing signature parts | Signed references, WSDL policy |

### 27.1. Debugging "B Cannot Decrypt A's Request"

1. Did B actually receive a SOAP message with `EncryptedData`/`EncryptedKey`?
2. Which **public encryption certificate of B** did A encrypt with?
3. Does the key identifier point to the right certificate/version?
4. Does B hold the **private decryption key matching that public key**?
5. Does B's `validationDecryptionCrypto` point to the right store/alias?
6. Are OAEP/key-transport and symmetric ciphers aligned on both sides?
7. During transition, does B still retain the private key for v1 ciphertexts?
8. Did an XML parser/`MessageFactory` error occur before decryption?
9. Reproduce with benign fixtures without logging plaintext or private keys.
10. Never "fix" it by sending B's private key to A.

### 27.2. Debugging "A Cannot Verify B's Response"

1. Which private signing key did B use to sign the response?
2. Which public signing certificate of B is A using to verify?
3. Are the cert chain/trust and signer authorization valid?
4. Are SOAP Body/Timestamp/Headers included in signed parts?
5. Was the XML altered after signing, or did the SOAP version change?
6. Did a certificate rotate before A updated trust?
7. Was A's `validationSignatureCrypto` confused with A's own signing `Crypto`?

## 28. Production Deployment and Monitoring

A deployment checklist:

1. Finalize WSDL/XSD and SOAP 1.1/1.2 bindings.
2. Finalize WS-Security policy: actions, protection order, signed/encrypted parts, and algorithms.
3. Build an **ownership table** for signing/private, encryption/public, trust, and decryption/private on both sides.
4. Onboard public certificates through authenticated channels.
5. Provision own private keys in a secrets manager/HSM/keystores with least privilege.
6. Register `Wss4jSecurityInterceptor` properly in client/server chains.
7. Verify TLS/mTLS separately from SOAP message-level keys.
8. Run real cryptographic test fixtures, including negative tests.
9. Run interoperability tests with the partner's stack when available.
10. Monitor certificate expiry, rotation state, and signature/decryption failure rates.
11. Perform controlled rollouts, keeping rollback keys/trust across the transition window.
12. Post-cutover, retire old keys/aliases and audit permissions per policy.

### 28.1. Safe Metrics

Track metrics such as:

~~~text
partner=orders-service
operation=SubmitOrder
direction=inbound
security_phase=decrypt
result=failure
key_version=v2
~~~

Never log private key contents, passwords, raw SOAP security tokens, or decrypted business payloads. Avoid high-cardinality raw request `MessageID` or transaction IDs as metric labels.

### 28.2. Monitor Rotation Separately for All Four Roles

- Client A signing cert A expiry.
- Client A decryption cert A expiry.
- Server B signing cert B expiry.
- Server B decryption cert B expiry.
- Issued and active partner public certs/trust anchors.

If one key pair serves multiple roles per policy, still document its impact on each function during rotation.

## 29. Lab Exercise: Bidirectional SOAP with Four Key Roles

A `GetOrder`/`SubmitOrder` SOAP integration runs over HTTPS using XSD namespace `urn:example:orders:v1`.

Requirements:

~~~text
Request A -> B:
  Timestamp + Signature + Encrypt
  Signed: SOAP Body + Timestamp
  Encrypted: SOAP Body content

Response B -> A:
  Timestamp + Signature + Encrypt
  Signed: SOAP Body + Timestamp
  Encrypted: SOAP Body content
~~~

Tasks:

1. Generate JAXB classes from XSD/WSDL and verify global element QNames.
2. Create an independent A signing key pair and A decryption key pair.
3. Create an independent B signing key pair and B decryption key pair.
4. Exchange only public certificates through an onboarding process.
5. Configure A's `securementSignatureCrypto` from A's private signer.
6. Configure A's `securementEncryptionCrypto` from B's public encrypt cert.
7. Configure A's `validationSignatureCrypto` from B's public signer/trust.
8. Configure A's `validationDecryptionCrypto` from A's private decrypt key.
9. Configure B's mirror setup: verify A, decrypt with B, sign with B, encrypt for A.
10. Specify explicit signing and recipient encryption aliases.
11. Protect SOAP Body and WSU Timestamp in signed references.
12. Verify protection order and algorithms against WSDL/WS-Policy.
13. Test both requests and responses with a real WSS4J crypto verifier.
14. Test using the wrong recipient public cert in each direction.
15. Test untrusted signer, tampered Body, and wrong decryption key.
16. Test certificate expiry and rotation version mismatches.
17. Verify signer authorization separately from signature validity.
18. Verify SOAP Faults, TLS errors, and XML parser policy separately.
19. Document the key ownership/trust/aliases and expiry table for operations handoff.

**Success criteria:** A signs only with private A and decrypts only with private A; B signs only with private B and decrypts only with private B; each sender encrypts for the **recipient's public cert**; both receivers verify signer/trust and reject policy-violating messages.

### 29.1. Self-Solved Scenarios

**Scenario A:** A configures `securementEncryptionCrypto` with A's own public certificate and sends a request to B. B reports it cannot decrypt. Explain why without requesting A's private key be sent to B.

**Scenario B:** B signs the response with private B, and A sets `validationSignatureCrypto` holding only A's public certificate. Why does A reject the response even though B signed properly?

**Scenario C:** B rotates its encryption cert to v2 while A clients still send ciphertexts encrypted for v1. Should B delete `privateDecryptB-v1` immediately? Outline a rotation order that preserves decryption for in-flight messages.

## 30. Pre-Deployment Checklist for Certificate-Based WS-Security

- [ ] Distinguished public key, private key, certificate, keystore, truststore, and alias.
- [ ] **Sender signs with own private signing key; receiver verifies with signer public certificate.**
- [ ] **Sender encrypts with recipient public encryption certificate; recipient decrypts with own private key.**
- [ ] Key matrices for request A → B and response B → A verified independently.
- [ ] Never share private keys with a partner just to verify or encrypt.
- [ ] Signing `Crypto` and encryption `Crypto` point to the right aliases and stores.
- [ ] Validation Signature `Crypto` and own Decryption `Crypto` roles are not swapped.
- [ ] Certificate onboarding validates fingerprint, trust, identity, and key usage.
- [ ] CA/pinning/revocation and signer authorization are verified.
- [ ] Private keys managed in keystore/HSM/KMS under least privilege.
- [ ] Password callbacks contain no secret literals in source code or logs.
- [ ] Signature parts cover Body, Timestamp, and required Headers.
- [ ] Encryption parts, algorithms, and protection order match the contract.
- [ ] SOAP 1.1/1.2 namespaces and JAXB/XSD compatibility verified.
- [ ] TLS/mTLS certificates managed separately from SOAP message keys.
- [ ] Signing rotation, encryption rotation, transition, and rollback plans documented.
- [ ] Old decryption keys are not retired while valid ciphertexts still need processing.
- [ ] Crypto-enabled positive/negative tests run in both directions.
- [ ] Tests cover untrusted certs, unauthorized signers, wrong recipients, and tampering.
- [ ] XML parser hardening/XXE, XSD validation, replay protection, and business authorization enforced.
- [ ] SOAP Faults and logs never expose keys, passwords, or sensitive raw SOAP data.
- [ ] Monitoring tracks certificate expirations and failure codes per phase.
- [ ] Interoperability tested with the partner or approved test fixtures.

## 31. Summary and Self-Check Question

- **Signing:** sender uses its own private signing key; receiver uses sender's public cert and trust to verify.
- **Encryption:** sender uses recipient's public encryption cert; receiver uses its own private decryption key.
- **Request A → B:** A signs with private A, encrypts for public B; B verifies with public A, decrypts with private B.
- **Response B → A:** B signs with private B, encrypts for public A; A verifies with public B, decrypts with private A.
- **Never give private keys to a partner just so they can verify your signature or encrypt for you.**
- **XML Encryption usually uses a hybrid scheme:** CEK encrypts XML; recipient's public key wraps the CEK.
- **TLS/mTLS differs from WS-Security message-level keys**, and certificate trust differs from authorization.
- **Having the right keys still requires the right signed/encrypted parts, SOAP binding, certificate identity, algorithms, and protection order.**
- **Signing rotation and encryption rotation carry different risks**, especially in-flight ciphertexts still needing old private keys to decrypt.
- **Real tests must verify cryptography** and actively reject wrong keys, wrong certs, and altered XML rather than checking element names alone.

**Self-check question:** Client A signs a request with `privateSignA` and encrypts for `publicEncryptB`. Server B decrypts with `privateDecryptB` and verifies with `publicSignA`. When B returns a signed and encrypted response to A, which keys must A and B use? Walk through all four operations, explain why B does not need `privateSignA`, and propose three negative tests covering wrong recipient certificate, wrong signer trust, and key version mismatch during rotation.





