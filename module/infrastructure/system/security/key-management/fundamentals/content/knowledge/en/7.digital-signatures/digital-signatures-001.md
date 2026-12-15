# Digital signature – Digital signatures and data authenticity verification

A **digital signature** is an asymmetric cryptographic mechanism that allows the party holding the **private key** to create a signature over a message. The receiving party uses the corresponding **public key** to check the signature. When the algorithm is used properly, a valid signature is cryptographic evidence that the verified data matches the signed data and that the signature was created using the private key corresponding to the public key used for verification.

In the **Digital signatures** chapter of the **SECURITY_KEY_MANAGEMENT_FUNDAMENTALS** module, this topic connects to **asymmetric key pairs, hash functions, symmetric cryptography, KMS/HSM, envelope encryption, access control, and auditing**. For a digital signature to be meaningful in a real system, the entire key lifecycle must be managed: **generation, provisioning, storage, usage, rotation, revocation, and destruction**, while authenticating the public key source and the identity of the signing person or service.

> **Remember immediately:** A digital signature protects **integrity** and provides evidence about the **signing key**. It **does not encrypt content by itself, does not prove real-world identity by itself, does not grant business authorization by itself, and does not prevent replay by itself**.

## 1. How does a digital signature work?

A digital signature workflow has two sides: the **signer** and the **verifier**.

1. **Generate or provision a key pair** using the chosen algorithm, such as Ed25519, ECDSA, or RSA-PSS. The private key is protected; the public key is provided through a trusted source.
2. **Prepare the exact bytes to sign**: the message, data format, protocol version, and necessary context information must have a consistent representation.
3. **Sign**: the signer uses the private key and the specified signature algorithm to produce a **signature**.
4. **Send or store**: the recipient receives the message, signature, algorithm information, and necessary key identifier.
5. **Verify**: the verifier retrieves the public key from an authenticated source, checks algorithm policy, and verifies the signature over the **exact bytes** of the message.
6. **Business checks**: if the signature is valid, the system still must verify the signer's authorization, expiration, recipient, event identifier, and anti-replay rules before performing the action.

~~~mermaid
flowchart LR
    M["Normalized message and context"] --> S["Sign with private key"]
    SK["Private key: controlled only by signing subject"] --> S
    S --> ENV["Message + signature + key ID"]
    ENV --> V["Verify with trusted public key"]
    PK["Public key: authenticated source"] --> V
    V --> R{"Signature valid?"}
    R -->|No| NO["Reject"]
    R -->|Yes| POLICY["Check expiration, authorization, and anti-replay"]
    POLICY --> ACCEPT["Accept per policy"]
~~~

**Example:** Payment Service signs a payment event; Ledger Service uses Payment Service's public key to check the signature before posting to the ledger. If the amount in the event is altered without regenerating the signature using the valid private key, verification must fail.

### 1.1. What exactly is signed?

At a conceptual level, this can be thought of as:

~~~text
signature = Sign(privateKey, bytesToSign)
valid     = Verify(publicKey, bytesToSign, signature)
~~~

However, **not every algorithm requires the application to hash `bytesToSign` itself before calling `Sign`**:

- **RSA-PSS** and **ECDSA** pair the signature algorithm with a hash function according to parameters or library interfaces.
- **Ed25519** under common interfaces signs over the message bytes; the algorithm performs the required hashing steps internally.
- **Ed25519ph** is a separate prehash variant with different rules from pure Ed25519 and must not be substituted with arbitrary hashing operations.

Therefore, the application must use the **exact API and parameters of the algorithm/protocol**, avoiding duplicate hashing, using the wrong hash function, or signing a different representation than what the recipient will verify.

## 2. Properties a digital signature can and cannot provide

| Property | How does a digital signature help? | Conditions or limitations |
| --- | --- | --- |
| **Integrity** | Detects when verified data differs from signed data. | Must sign all critical fields and verify exact bytes. |
| **Signing source authenticity** | Proves the signature matches the corresponding public key. | Public key must be bound to the right identity/subject via a trusted mechanism. |
| **Signing evidence / non-repudiation** | Can serve as a piece of evidence of the signing action. | Also depends on key control, timestamp, certificates, audit, and legal framework; no absolute guarantee from the algorithm alone. |
| **Content confidentiality** | **Not provided.** | Requires separate encryption, e.g., AES-GCM or envelope encryption. |
| **Authorization** | **Not provided automatically.** | Verifier must check whether the signer is authorized to perform the requested action. |
| **Anti-replay** | **Not provided automatically.** | Requires event ID, business nonce, expiration, sequence number, or deduplication state. |
| **Signing time guarantee** | **Not provided automatically.** | Self-declared timestamps can be forged; a trusted time source or timestamping mechanism is needed when required. |

A signature only verifies **the relationship between data, signature, and public key**. If an attacker replaces the trusted public key with a public key they generated themselves, they can sign forged data and make the verifier return valid. Therefore, verifying the **public key source** is just as important as the `Verify` operation.

### 2.1. Distinguishing digital signatures, MACs, and encryption

| Mechanism | Keys used | Verifying party | Primary effect |
| --- | --- | --- | --- |
| **Digital signature** | Private key to sign, public key to verify. | Any party with an authenticated public key and verification rights. | Integrity and authenticity tied to the private key holder. |
| **HMAC/KMAC** | A shared symmetric secret key. | Parties sharing the secret key. | Integrity and authenticity among parties sharing the key. |
| **AES-GCM** | A symmetric AES key. | Parties holding the AES key to decrypt and verify the tag. | Confidentiality and integrity of ciphertext. |
| **Envelope encryption** | DEK encrypts data; KEK/another mechanism protects the DEK. | Components authorized to unwrap and decrypt. | Protecting data confidentiality and data key lifecycle. |

A MAC does not produce public evidence distinguishing two parties who share the same secret key: technically, either party can generate a valid MAC. A digital signature separates **signing authority** from **verification capability**, making it suitable for software updates, documents, inter-service events, and multi-verifier systems.

## 3. Common digital signature algorithms

| Algorithm | Characteristics | Operational notes |
| --- | --- | --- |
| **RSA-PSS** | RSA-based signature with PSS probabilistic padding; standardized in respective protocols. | Must choose consistent hash, MGF1, salt length, and key size; do not use raw RSA. |
| **RSA PKCS#1 v1.5 signature** | Legacy RSA signature mechanism, still encountered in compatibility systems. | For new designs, RSA-PSS is generally preferred if supported by the protocol; do not mix signature formats with RSA-PSS. |
| **ECDSA**, e.g., P-256 | Elliptic-curve signature, typically with smaller signatures and public keys than RSA. | The nonce for **each signature** must be generated properly; nonce reuse or leakage can expose the private key. |
| **Ed25519** | EdDSA signature algorithm with deterministic parameters and a simple signing interface. | Used for **signing/verifying**, not directly for encryption or key agreement. |
| **Ed448** | EdDSA algorithm on another curve with its own constraints. | Check support across libraries, KMS/HSM, and protocols. |
| **ML-DSA** | Post-quantum digital signature algorithm standardized by NIST in FIPS 204. | Use only when the system supports its format, parameters, and protocol; not available by default in Java 17 APIs. |

**Choosing a signature algorithm is distinct from choosing an encryption key algorithm.** X25519 is a key agreement algorithm, **not** a signing algorithm. RSA-OAEP is for asymmetric encryption, whereas RSA-PSS is for signing. Belonging to the same mathematical family does not mean APIs or signature formats are interchangeable.

### 3.1. Hashing in digital signatures

Hash functions such as **SHA-256, SHA-384, or SHA-3** commonly participate in signature algorithms. Hashing allows the algorithm to process arbitrary-length messages without feeding every byte directly into the mathematical public-key operation.

**A public digest is not a signature.** If an application sends a message along with `SHA-256(message)`, an attacker can alter the message and recompute the digest. Only a signature generated with a valid private key provides authenticity of the signing operation under the chosen public key.

When choosing a hash, follow the **allowed algorithm/hash pair per protocol**. Do not arbitrarily assign SHA3-256 to a pure Ed25519 API or change algorithms without updating signing/verification rules on both ends.

### 3.2. ECDSA nonces and critical failures

ECDSA requires a secret value for **each signing operation**. If two signatures use an unsafe nonce, especially reusing a nonce under attack conditions, the private key can be derived. Standardized deterministic nonce generation such as RFC 6979 can be used when supported by the protocol/provider; this does not mean using an arbitrary fixed seed or rolling your own algorithm.

Ed25519 uses deterministic signature generation by standard design for the same private key and message, yet still requires protecting the private key and avoiding improper variants or protocol misuse.

## 4. Data canonicalization and context binding before signing

A signature can be cryptographically valid yet meaningless to the business logic if the **signed bytes do not include all conditions that need confirmation**. For example, signing an amount without signing the currency, tenant ID, or transaction ID can open the door to transplanting the signature into another context.

A signed message typically needs these fields:

- **Protocol/version:** identifies data format and semantics.
- **Purpose/domain:** distinguishes payment events, login confirmations, authorization requests, or software updates.
- **Actor/issuer:** authenticated issuing entity.
- **Audience:** intended system/recipient.
- **Object ID/transaction ID:** signed object or transaction.
- **Issued-at/expiry and event ID:** supports expiration checks and anti-replay.
- **Business-significant payload:** includes fields the verifier will use to make decisions.

The signature must be computed over a **clear, unambiguous byte representation**. With JSON, field order, string encoding, decimal numbers, Unicode, null values, and whitespace can differ between two systems even when the meaning looks identical. Use a standard protocol with explicit canonicalization/encoding rules, or sign the transmitted bytes directly under a consistent convention.

~~~text
signatureInput = canonicalEncode(
    protocolVersion,
    purpose,
    issuer,
    audience,
    issuedAt,
    expiresAt,
    eventId,
    payload
)

signature = Sign(privateKey, signatureInput)
~~~

This is only **pseudocode illustrating the data to sign**; the actual format must be defined by the protocol and interoperability-tested. Do not concatenate fields with arbitrary delimiters if field values might also contain that delimiter.

**Preventing cross-protocol replay (reusing a signature for another purpose):** include clearly defined purpose and version information in the signed data; the verifier accepts the signature only in the right protocol and context. Similarly, a key ID helps select a key rather than proving who owns the key.

## 5. Production signature verification workflow

A secure verifier must perform **more steps than calling `verify()`**:

1. **Identify allowed protocols** and configure algorithms server-side. Do not automatically trust the algorithm value claimed by input data, especially in JWT/JWS.
2. **Fetch the public key from a trusted source**: a valid certificate, JWKS at a configured address, registered key store, or verified fingerprint. Use key ID only to select within trusted keys.
3. **Check key metadata**: algorithm, key usage, version, tenant, issuer, expiration, or revocation status depending on system type.
4. **Reconstruct the exact signed bytes** per the agreed format. Being off by a single byte can invalidate the signature.
5. **Verify the cryptographic signature** with the appropriate algorithm and public key. Reject format errors, invalid signatures, or unsupported algorithms.
6. **Check business authorization**: is the issuer allowed to sign this action type, does the audience match the recipient, and does the caller have permissions on that object/tenant?
7. **Check expiration and replay**: limits on issued-at, expiry, event ID/nonce/sequence number, and processed state per the data model.
8. **Log audit records and handle errors safely**: log key ID, outcome, and rejection reason at an appropriate level; never log private keys or unnecessary sensitive data.

### 5.1. Public keys, X.509 certificates, and JWKS

**A public key is public data; the relationship between a public key and an identity is not automatically guaranteed.** Ways to bind a key to an identity include:

- **X.509/PKI certificates:** the verifier checks the certificate chain, subject/name, validity period, key usage, trust anchor, and revocation status per policy and application.
- **JWKS:** an identity service publishes a set of public keys for JWT/JWS verification; the recipient must pin **issuer, trusted JWKS source, allowed algorithms, and audience**.
- **Fingerprint:** comparing the hash of the key encoding against a value received over an independent trusted channel.
- **Internal registry:** records binding key ID and public key to a workload, environment, and tenant after a registration, authentication, and audit process.

**`kid` is only a key selection identifier.** If a token provides its own key download URL, the verifier must not blindly follow it and bypass trust boundaries. An unauthorized substituted public key can still verify a signature forged by the attacker.

### 5.2. Trust windows and historical signatures

Whether a certificate has expired or been revoked can affect how a system evaluates the **timing and validity** of a signature. For workflows requiring **long-term validation**, it may be necessary to store certificates, revocation status, time evidence, and other validation artifacts per applicable standards/policies.

Do not assume that destroying a private key causes all signatures ever created by it to automatically become mathematically invalid. Old signatures can still verify with the public key, but **whether they are accepted from a business/legal standpoint** depends on policy, key status at signing time, and accompanying evidence.

## 6. Java 17+ example: signing and verifying with Ed25519

The example below uses **Java Cryptography Architecture (JCA)** with **Ed25519**, a digital signature algorithm with a relatively clean API. The snippet demonstrates generating an in-memory key pair, signing UTF-8 bytes, verifying, and detecting a modified message. Do not print or export the private key.

~~~java
import java.nio.charset.StandardCharsets;
import java.security.KeyPair;
import java.security.KeyPairGenerator;
import java.security.Signature;
import java.util.Base64;

public class DigitalSignatureDemo {
    public static void main(String[] args) throws Exception {
        // Demo: generate an Ed25519 signing key pair in memory.
        KeyPairGenerator generator = KeyPairGenerator.getInstance("Ed25519");
        KeyPair pair = generator.generateKeyPair();

        // In production, use an explicitly specified format/canonicalization.
        byte[] signedMessage = (
                "v1|payment-event|issuer=payment-service|" +
                "event=evt-123|amount=4200|currency=VND"
        ).getBytes(StandardCharsets.UTF_8);

        Signature signer = Signature.getInstance("Ed25519");
        signer.initSign(pair.getPrivate());
        signer.update(signedMessage);
        byte[] signature = signer.sign();

        // The public key must be registered and distributed via a trusted source.
        Signature verifier = Signature.getInstance("Ed25519");
        verifier.initVerify(pair.getPublic());
        verifier.update(signedMessage);
        boolean valid = verifier.verify(signature);

        byte[] tamperedMessage = (
                "v1|payment-event|issuer=payment-service|" +
                "event=evt-123|amount=9900|currency=VND"
        ).getBytes(StandardCharsets.UTF_8);

        Signature changedVerifier = Signature.getInstance("Ed25519");
        changedVerifier.initVerify(pair.getPublic());
        changedVerifier.update(tamperedMessage);
        boolean tamperedValid = changedVerifier.verify(signature);

        System.out.println("Signature (Base64): " +
                Base64.getEncoder().encodeToString(signature));
        System.out.println("Original valid: " + valid);        // true
        System.out.println("Modified valid: " + tamperedValid); // false
    }
}
~~~

**Significance:** The signature verifies that the **exact signed bytes** validate under the corresponding public key. Changing the amount while reusing the old signature makes verification fail. However, this example **does not yet verify payment-service's identity, payment-signing authorization, event expiration, or anti-replay**: those are the responsibilities of the real protocol and application.

**Note on formatting:** delimiter-joined strings in the demo are strictly educational because the values are controlled. Do not use raw concatenation when fields may contain delimiter characters; use canonical serialization or a length-prefixed format with type checking.

In production systems, private keys should reside in **KMS/HSM** if security requirements and algorithms are supported; the application calls the **Sign** API by key ID and granted permissions, then publishes the authenticated public key. Never log private keys, key generation seeds, or sensitive content.

## 7. How do KMS/HSM protect signing keys?

A **KMS (Key Management Service)** manages key creation, identification, authorization, usage, and lifecycle transitions. An **HSM (Hardware Security Module)** is dedicated hardware that protects key material inside a secure boundary and can perform signing operations; some KMS services are backed by HSMs.

A common architecture:

~~~mermaid
flowchart TD
    APP["Payment Service: authenticated workload"] --> POLICY["Check Sign permission for key ID S1"]
    POLICY --> KMS["KMS/HSM signs with private key S1"]
    KMS --> SIG["Return signature, never export private key"]
    PUB["Public key S1 distributed via trusted channel"] --> VERIFIER["Ledger Service verifies signature"]
    SIG --> VERIFIER
    EVENT["Full signed message"] --> VERIFIER
    VERIFIER --> GATE["Check authorization, expiration, replay, and business rules"]
~~~

The advantage is reducing the need to copy private keys into containers, configuration files, and application memory. When supported by the provider, private keys can be marked **non-exportable**. However, **non-exportable keys do not mean unabusable keys**: a compromised service authorized to call `Sign` can still generate unauthorized signatures without ever seeing the key bytes.

Apply:

- **Least privilege:** each workload may sign only with the needed key ID, in the right environment and function.
- **Separation of duties:** separate permissions to create/delete/grant keys from permission to call `Sign` when policy requires.
- **Key usage:** explicitly set SIGN/VERIFY; never assume a signing key can be used for decryption or key exchange.
- **Auditing:** record actor, key ID, version, algorithm, `Sign` count, timestamp, outcome, and anomaly alerts.
- **Rate and approval policies:** for sensitive functions, rate limits, transaction limits, and business controls may be needed before sending data to be signed.

Do not assume every KMS/HSM supports the same set of algorithms such as Ed25519, ECDSA, RSA-PSS, or ML-DSA. API capabilities, key material types, signature formats, and export policies vary by product.

## 8. Digital signing key lifecycle

| Phase | Required activities | Risks if mismanaged |
| --- | --- | --- |
| **Generation** | Generate key pair via trusted CSPRNG/provider; choose algorithm, parameters, purpose, policy. | Weak private key or wrong purpose. |
| **Provisioning / publication** | Attach owner, key ID, version, certificate, or trusted public key distribution channel. | Verifier uses wrong key or forged public key. |
| **Storage** | Protect private key via HSM/KMS/secret store; restrict export, backups, and copies. | Private key leaked from Git, files, logs, dumps, or backups. |
| **Usage** | Allow only valid actors to call `Sign`; recipient checks signature, trust, and business authorization. | Unauthorized signing or accepting invalid messages. |
| **Rotation** | Generate new pair, publish new public key, switch signer to new version, support time-bounded historical verification. | New signatures rejected or old key trusted too long. |
| **Revocation / disabling** | Stop signing with compromised private key; update trusted public key set, certificate status, and policy. | Leaked key still used to sign/accept forged signatures. |
| **Destruction** | Destroy private key and copies after checking retention needs, evidence, and recovery plans. | Residual keys remain or inability to fulfill obligations still needing the private key. |

### 8.1. Rotating key pair S1 to S2

A safe transition sequence may include:

1. Create **S2** in KMS/HSM, assign a new key ID, and verify `Sign` permissions.
2. Publish **public key S2** first to all verifiers via a trusted source.
3. Switch the application to sign new messages with **private key S2**; record key ID/version metadata in signed messages.
4. Allow verifying **S1** signatures within the required policy window, e.g., for unexpired events or historical records.
5. Reconcile consumers, JWKS/certificate caches, event backlogs, and backup copies.
6. Revoke new signing permissions for **S1**, then revoke/destroy the private key according to retention conditions and incident response plans.

**When private key S1 is compromised**, prioritize disabling signing permissions, investigating potentially forged signatures, updating trust status, and controlling old events. The acceptance window for the old key may need to be shortened even if it causes disruption; merely switching the signer to S2 while trusting S1 indefinitely is insufficient.

**Historical signatures:** For use cases requiring long-term evidence retention, do not simply delete all information related to S1. You may need to retain the public key, certificates, timestamps, and revocation evidence; **keeping the private key is not required to mathematically verify old signatures**.

### 8.2. Relationship to envelope encryption and decryption keys

**Signing** keys and **decryption** keys have different lifecycle requirements. With envelope encryption, data is encrypted with a **symmetric DEK** (e.g., AES-GCM) and the DEK is protected by a **KEK**, which may be managed in KMS/HSM. Digital signatures can sign a package's manifest or metadata to verify the publisher, but **signatures do not replace encryption**.

If a private key used for decryption is destroyed too early, old ciphertexts may become unrecoverable. For signing keys, a trusted public key is usually sufficient to verify historical signatures. Therefore, **do not apply the same destruction policy to every key pair** while ignoring usage and dependent data.

## 9. Example design: signed payment event

Suppose Payment Service publishes events to Ledger Service, where each event contains **transaction ID, tenant ID, amount, currency, timestamp, and event ID**.

**Publisher side:**

1. Payment Service constructs the event in a defined format, validates business fields, and canonicalizes the bytes.
2. Selects the active **key ID S2**; KMS/HSM checks that the workload has `Sign` permission.
3. Signs over both the **payload and protocol context** (event type, issuer, audience, version, expiry).
4. Sends the message, signature, key ID, and metadata in the agreed interoperable format.

**Recipient side:**

1. Ledger Service validates the connection/caller identity per policy and retrieves public key S2 from a trusted source.
2. Checks the pinned algorithm for S2, data format, signature, and key usage.
3. Checks **tenant**, transaction-issuing authorization, transaction ID, amount/currency, expiration, and unprocessed event ID.
4. Only after all conditions pass does it post to the ledger; event ID ensures consistent **idempotency/replay** handling.
5. Logs audit records: key ID, issuer, event type, time, verification outcome, and business outcome; never logs the private key.

**Attack scenario A:** An attacker obtains public key S2 without the private key and changes the amount. The old signature is no longer valid on the modified message.

**Attack scenario B:** An attacker replays an entire valid signed event. `Verify` may still return true; checking the event ID and deduplication rules prevents posting to the ledger a second time.

**Attack scenario C:** An attacker gains permission to call the `Sign` API even though they cannot export the private key from the HSM. They can still sign unauthorized transactions if pre-signing authorization rules are insufficiently strict. Workload controls, business approvals, anomaly monitoring, and identity compromise response are required.

## 10. Common mistakes and mitigations

| Mistake | Consequence | Mitigation |
| --- | --- | --- |
| Hashing the message and calling it a signature | Attackers can alter the message and compute a new digest. | Use standard digital signature algorithms with private/public keys. |
| Using a public key from an arbitrary source | Accepts signatures forged by an attacker under a fake key. | Validate CA/certificates, pinned JWKS, or trusted fingerprints. |
| Trusting the algorithm inside a token without policy enforcement | May lead to algorithm confusion or accepting disallowed mechanisms. | Pin algorithms by issuer, key ID, and token type. |
| Signing only part of the payload | Unsigned fields can be altered to change business outcomes. | Sign all decision-making fields and relevant context. |
| Concatenating data without a canonical format | Two systems sign and verify different bytes or have ambiguous representations. | Use a standard format, version, and interoperability test vectors. |
| Ignoring replay | Old validly signed events get reprocessed. | Check expiration, nonce/event ID, and idempotency. |
| Storing private keys in source code, images, or logs | Loss of control over who can sign. | Use KMS/HSM or permissioned secret stores, and monitor for leaks. |
| Granting broad `Sign` access even if private key is non-exportable | Compromised workloads can still generate forged signatures. | Least privilege, separation of duties, auditing, and alerts. |
| Reusing or leaking ECDSA nonces | Can expose the private key. | Use compliant providers, secure nonces, or standard deterministic ECDSA. |
| Rotating keys and removing the old public key too early | Verifiers cannot validate still-valid messages. | Manage versioning and controlled transition windows. |
| Trusting a compromised signing key for too long | Forged signatures may be accepted. | Incident response, revocation/disabling, and assessing signatures in the affected window. |
| Treating a valid signature as authorization for every action | Bypasses tenant isolation or business limits. | Separate `Verify` from `Authorization` and perform business checks. |
| Treating digital signatures as data encryption | Sensitive data remains readable. | Combine with authenticated encryption or envelope encryption when confidentiality is needed. |
| Failing to store time/certificate status evidence when needed | Difficult to evaluate historical signatures per policy. | Plan evidence retention, certificates, and revocation/timestamp checks. |

## 11. Self-check questions

1. When an Ed25519 signature is valid, what does it prove about the **bytes** and the **public key**? What still must be verified regarding identity?
2. Why does a digital signature **not hide** message content?
3. How does a digital signature differ from HMAC regarding public verifiability and shared secrets?
4. Why must `Verify` not select the algorithm directly from an untrusted value inside a token?
5. If two systems serialize the same JSON with different field ordering, can signature verification fail even though the business values are identical?
6. Why is **key ID/`kid`** not enough to prove a public key is trusted?
7. Should a validly signed event replayed one hour later always be allowed to execute again?
8. Why can a **non-exportable private key** still be abused if `Sign` permissions are overly broad?
9. When rotating signing key S1 to S2, what should the order of publishing the public key and switching the signer be?
10. Does destroying a signing private key make verifying historical signatures with the public key impossible?
11. How do digital signatures and envelope encryption work together when both **source authenticity** and **content confidentiality** are needed?

**Key takeaway:** A digital signature is a mechanism for creating and verifying signatures using a **private key/public key**, supporting **integrity and signing source authenticity** provided the public key is trusted and the algorithm is used properly. For a signature to genuinely protect a system, it must be tied to **canonicalized data, purpose, identity, business authorization, expiration, anti-replay, and auditing**, while managing the signing key throughout its lifecycle with **KMS/HSM and rotation, revocation, and destruction policies**.
