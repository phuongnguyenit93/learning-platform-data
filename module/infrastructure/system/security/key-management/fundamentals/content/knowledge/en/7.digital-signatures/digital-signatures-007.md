# Non-repudiation: Non-repudiation in digital signature systems

> **Chapter:** Digital signatures  
> **Lesson:** Non-repudiation  
> **Module scope:** `SECURITY_KEY_MANAGEMENT_FUNDAMENTALS` — understanding the cryptographic key lifecycle from generation, provisioning, storage, usage, and rotation to revocation and destruction; connecting asymmetric cryptography, digital signatures, KMS/HSM, envelope encryption, access control, and auditing to protect keys securely.

## 1. What is non-repudiation?

**Non-repudiation** is a security objective in which a system generates and maintains **sufficiently trustworthy evidence** so a party cannot easily deny having performed an action—such as creating/sending a message, signing a document, or receiving a message.

Example: a supplier sends a digitally signed electronic invoice to a partner. Later, a dispute arises: "I never approved this invoice." The system needs to supply evidence of the **signed content**, **signing key**, **subject bound to the key**, **timing**, **permissions and approval workflow**, as well as the **integrity** of that evidence from creation to inspection.

Digital signatures are the **core cryptographic tool** for building origin non-repudiation evidence. However:

> **A validly verified signature does not automatically prove with certainty that a specific human voluntarily signed, nor does it automatically establish legal effect.** Strong evidence requires combining private key custody, identity verification, approval workflows, certificates/PKI where appropriate, trusted timestamps, auditing, and retention policies.

In engineering, "non-repudiable" does not mean a party is **prevented from uttering a denial**. It means the system can provide evidence that verifying parties can evaluate independently under an agreed trust model and rules.

### Learning objectives

After this lesson, you can:

1. Distinguish non-repudiation from **authentication**, **integrity**, **confidentiality**, and **authorization**.
2. Explain why asymmetric signatures support non-repudiation better than HMAC in many scenarios.
3. Analyze the roles of the **private signing key**, **public key**, certificates, trust chains, revocation status, and timestamps.
4. Build an **evidence chain** for a document signing event.
5. Write a Java 17 example with Ed25519 to sign/verify **the exact bytes and context** of a message.
6. Establish policies for KMS/HSM, authorization, rotation, revocation, evidence archiving, and dispute response.
7. Identify cases where a signature is cryptographically valid yet insufficient to prove a business action.

---

## 2. Four security questions often confused

| Property | Question | Typical mechanisms | What it does not guarantee alone? |
|---|---|---|---|
| **Integrity** | Has the content been modified without detection? | MAC, digital signature, AEAD. | Who consented or was authorized to act. |
| **Authentication** | Does the communicating entity, or the key producing evidence, match the expected identity? | Challenge–response, certificates, mTLS, digital signatures. | Whether a specific action was business-approved. |
| **Authorization** | Is the subject permitted to perform the action on the resource? | IAM, RBAC/ABAC, business policies. | Whether the action actually occurred and was preserved as durable evidence. |
| **Non-repudiation** | Later, is there sufficient trusted evidence to corroborate signing/sending/receiving or a specific action? | Digital signatures, identification, trusted time, audit, and evidence chain. | That evidence always holds legal force under all circumstances. |
| **Confidentiality** | Can unauthorized parties read the data? | AES-GCM, TLS, envelope encryption. | Who signed or approved the document. |

A digitally signed document **can still be publicly readable** because signing is not encryption. If confidentiality is needed, encrypt separately with an appropriate mechanism. Conversely, a properly AES-GCM encrypted file still does not prove a specific organization signed it.

### Example of three distinct claims

```text
1. "The invoice bytes have not changed since signing."
   -> Check the signature over the signed document itself.

2. "The signature is valid under a public key bound to Company A."
   -> Verify signature + trusted public key/certificate source.

3. "An authorized representative of Company A actively approved."
   -> Requires extra evidence: signer identification, representative authority,
      confirmation of intent, signing workflow, device/key, and operational evidence.
```

These three claims are not identical. A common error is jumping straight from (1) to (3).

## 3. Types of non-repudiation evidence

Non-repudiation comes in more than one form. In document delivery, transaction, or interoperable exchange systems, you may care about:

| Evidence type | Event to prove | Example |
|---|---|---|
| **Non-repudiation of origin** | A message/document has an issuing origin bound to a specific entity. | Issuer signs an invoice using an authenticated signing key. |
| **Non-repudiation of submission** | A message was submitted to an intake system. | Intake gateway signs/records a filing submission receipt. |
| **Non-repudiation of delivery** | The message reached the designated delivery point. | Delivery service creates document delivery evidence. |
| **Non-repudiation of receipt** | The recipient received or acknowledged receiving the message per protocol. | Recipient signs a receipt containing document hash and transaction ID. |

**Do not infer proof of receipt from the sender's signature.** A's signature on a document is only a component of evidence regarding origin. Proving B received it usually requires a **trusted receipt from B** or a trusted delivery service under an agreed workflow.

### Example: two-signature transaction

```mermaid
sequenceDiagram
    participant A as Party A: sender
    participant B as Party B: recipient
    participant Store as Evidence Store
    A->>A: Create document D and sign SigA(D, context)
    A->>B: D + SigA + metadata
    B->>B: Check SigA and context
    B->>B: Create receipt R with hash(D), transactionId, time
    B->>A: R + SigB(R)
    A->>Store: Store D, SigA, R, SigB, and verification evidence
    B->>Store: Store receipt record and corresponding evidence
```

In this design:

- A's signature supports evidence of document origin.
- B's signature on the receipt supports evidence of receipt.
- That B **read, understood, or agreed to all terms** does not follow automatically from sending a receipt; the legal/business meaning of the acknowledgment action must be explicitly specified.

---

## 4. How do digital signatures create evidence?

Digital signatures use an **asymmetric key pair**:

- **Private signing key:** signer's private key; must be kept secret and access-controlled.
- **Public verification key:** corresponding public key; verifiers can use it to validate.
- **Signature:** output of the signing algorithm over precisely defined bytes.
- **Signed message/document:** data bound by the signature; modifying the data usually causes verification to fail.

```mermaid
flowchart LR
    D["Document and signing context"] --> S["Sign with private key"]
    P["Signer's private key"] --> S
    S --> Sig["Signature"]
    D --> V["Verify with public key"]
    Sig --> V
    Pub["Authenticated public key"] --> V
    V --> R{"Valid?"}
    R -->|Yes| E["Assess identity, permissions, time, and evidence"]
    R -->|No| Reject["Reject"]
```

A conceptual formula:

\[
\sigma \leftarrow \operatorname{Sign}(sk,m)
\]
\[
\operatorname{Verify}(pk,m,\sigma)\in\{\mathrm{true},\mathrm{false}\}
\]

`m` must be the **exact byte sequence** of the data and context per protocol. It is insufficient for one party to sign "the meaning of JSON" while the other verifies JSON re-serialized in another order, or to sign a file before software modifies that file's metadata.

### 4.1. Why does asymmetry help non-repudiation?

Unlike HMAC, knowing the **public verification key** does not let the verifier create valid signatures under the corresponding private key, assuming the algorithm is secure and the key has not leaked. Thus, multiple parties can verify without sharing a secret capable of signing.

However, **not every signature evidence points to an individual human**:

- If an entire department shares permission to call `Sign` with one key, the signature alone cannot tell which employee triggered it.
- If a private key is stolen, someone else can create valid signatures.
- If a server signs automatically on requests with overly broad access, a signature can be valid without a representative ever seeing the document.
- If the public key is substituted, the verifier might check signatures created by an attacker.
- If signing time is untrusted, it is hard to conclude the signature existed before key revocation or certificate expiration.

### 4.2. Does HMAC provide non-repudiation?

A MAC with shared secret `K` authenticates a message **to parties knowing `K`**, yet both sides knowing `K` can normally **both generate valid MACs**. Hence HMAC alone **cannot provide independently verifiable proof that only party A created the tag** if party B also holds the key.

For internal communications sharing a trust boundary, HMAC may suffice to authenticate requests and check integrity; stronger non-repudiation may require per-subject signatures and an evidence chain. Do not use HMAC as a "digital signature" in records requiring third-party verification without another evidence system and agreement as a basis.

### 4.3. Digital signatures vs. electronic signatures

"Electronic signature" is a broad concept in many systems/laws; it may be an approval action, authentication workflow, or other electronic method. "Digital signature" typically refers to the asymmetric cryptographic mechanism that creates and verifies signatures.

A pasted signature image in a PDF, an "I agree" checkbox, or an OTP **does not automatically become a cryptographic digital signature**. Conversely, an algorithmically verifiable digital signature **does not guarantee all recognition conditions under applicable law**. Consult relevant legal regulations, contracts, and trust standards when deploying in production.

## 5. Conditions for persuasive signature evidence

Ask: if a dispute arises **5 years later**, what must the system be able to produce?

### 5.1. Original content and signed scope

- Which exact bytes were signed?
- Did the signer see the rendered version and content?
- Were appendices, attachments, form fields, and critical metadata included?
- Can certain fields change **after signing** per the document format?
- Can the exact visual presentation viewed by the signer be reconstructed?

With PDF, format signature standards provide byte-range selection mechanisms; arbitrarily editing a file after signing can break or alter signature meaning. For long-term verification, use libraries supporting standard document signature profiles rather than inventing an incompatible PDF structure.

### 5.2. Verification key and subject identity

A `PublicKey` contains only mathematical parameters. To assert a signature ties to an organization/signer, mapping evidence is needed:

- Digital certificate linking the public key to an identity under the certificate issuer's policy.
- Certificate chain to an accepted **trust anchor**.
- Certificate validity period, key usage purpose, and relevant extensions.
- Certificate verification info and revocation status.
- Evidence of provisioning, registration, and private key usage permissions.

**A valid certificate is only one link.** Evaluate the issuing CA, trust policy, and identity assurance level matching the business need.

### 5.3. Private key custody

An exportable private key shared across multiple machines generally yields weaker evidence than a key controlled inside **KMS/HSM**, where other parties could use the same key.

Questions to ask:

- Who generated the private key and where?
- Can the private key be exported as raw bytes?
- Who can request signing, and under what permissions?
- Is strong authentication or per-signing approval required?
- What data is displayed for the signer to approve?
- Does the system record request, identity, outcome, timestamp, and document hash?
- If a workload or employee with signing rights is compromised, how is it detected and revoked?

**Non-exportable keys** reduce secret-copying risk yet do not stop `Sign` API abuse when an attacker gains permissions. An HSM cannot verify on its own that the signer read and consented to the content.

### 5.4. Time evidence

Signatures often include a time field declared by the application or sender. That field can be signed against tampering, yet **it does not prove the clock was accurate**.

Example:

```text
claimedSigningTime = 2026-11-28T08:30:00Z
```

If the signer controls the clock, they can sign a false time. When timing is critical, use a **trusted timestamp** (timestamp from a trusted authority) with appropriate policy and verification mechanisms, such as RFC 3161. A timestamp binds to the hash of the signature or evidence data per specified format, proving a value existed **no later than** a certified point in time.

Never confuse a trusted timestamp with a timestamp sitting inside client-supplied JSON/headers.

### 5.5. Evidence verifiable over the long term

A signature created today may need verification years later. By then:

- Certificates may have expired.
- CAs may have changed or ceased operations.
- OCSP/CRL URLs may no longer be reachable.
- Algorithms may have weakened over time.
- Keys may have been revoked or suspected of compromise.
- Evidence storage services may have suffered tampering/deletion.

The solution is **collecting evidence at the right time**, with verification/archival/renewal workflows and formats suited for long-term validation. You cannot merely store `(document, signature)` and assume full context will still be verifiable 10 years later.

---

## 6. PKI and certificates: from valid signature to trusted identity

### 6.1. Certificate trust chain

An X.509 certificate can hold a public key, subject, issuer, serial number, validity period, algorithm info, key usage, and extensions. To trust a certificate, the application must construct and validate an appropriate trust chain:

```mermaid
flowchart TB
    Root["Configured trusted trust anchor"] --> Intermediate["Intermediate CA certificate"]
    Intermediate --> End["Signer person/organization certificate"]
    End --> Pub["Public key used for Verify"]
    Evidence["Signature + document"] --> Verify["Verify signature"]
    Pub --> Verify
    Verify --> Decision["Evaluate policy and evidence"]
```

**Conceptual verification order:**

1. Select a policy-trusted trust anchor; never blindly trust any root certificate bundled in the packet.
2. Validate the certificate chain and certificate signatures.
3. Check validity period against the **evaluation timestamp**, along with policy conditions.
4. Check key usage, e.g., `digitalSignature`, and `extendedKeyUsage` requirements if specified by policy/certificate type.
5. Check revocation status via CRL/OCSP or trusted historical evidence, per policy.
6. Check that algorithm/key length is sufficiently strong.
7. Match the identity in the certificate with the **exact business subject** the system needs to verify.
8. Verify the signature over the **exact content** with the trusted public key.

**Note:** Java `Signature.verify(...)` **does not automatically run** these PKI steps.

### 6.2. Do expired and revoked certificates differ?

Yes. An expired certificate means its published validity period has ended; a revoked certificate is a status indicating the key or certification relationship is no longer accepted under policy.

To evaluate a past signature, one cannot simply say: "The certificate expired today, so all prior signatures are invalid." Trusted evidence of signing time and a historical validation policy are required.

Conversely, one **also cannot** rely solely on a signer's self-declared time field to claim a signature was definitely created before revocation. Understand the revocation reason, trust anchors, revocation evidence, and applicable rules.

### 6.3. OCSP/CRL and long-term validation

- **CRL (Certificate Revocation List):** list of revoked certificates issued by a CA per specified mechanism.
- **OCSP (Online Certificate Status Protocol):** protocol for querying certificate status.
- **LTV (Long-Term Validation):** method for storing/evaluating signatures alongside necessary evidence for later verification, per document standard and policy.

For PDF, there are long-term validation profiles/structures such as **PAdES**; for XML, **XAdES**; for CMS, **CAdES**. Use appropriate libraries/standards when producing documents for independent multi-party verification. A plain Java example calling `Signature` does not produce PAdES/XAdES/CAdES automatically.

### 6.4. Never trust a certificate merely because the packet carries it

An attacker can generate a key pair and self-signed certificate and attach it to the signature. If the verifier simply calls:

```text
verify(publicKeyFromUntrustedPacket, message, signature)
```

the result can be `true`—yet it only proves the message was signed by the key **supplied by that packet itself**. That does not prove the key belongs to the organization the packet claims.

Public keys/certificates must be authenticated against a trusted source **outside the untrusted packet** or via a properly validated trust chain.

---

## 7. Evidence chain for non-repudiation

Persuasive evidence is typically a **collection of artifacts and events**, not just a signature byte array.

| Component | What to store? | Evidentiary value |
|---|---|---|
| **Exact document/message** | Original bytes, format, version, and hash for indexing. | Establishes what content was signed. |
| **Signature** | Signature bytes, algorithm, key ID, parameters, version. | Verifies cryptographic binding to content. |
| **Public key/certificate and chain** | Certificates, trusted source metadata, and related chain. | Links key to recognized identity in the model. |
| **Time evidence** | Timestamp token/attestation from trusted service, transaction ID. | Evaluates order and existence time of signature/evidence. |
| **Revocation evidence** | OCSP/CRL or verifiable snapshot per policy. | Verifies certificate status at relevant time. |
| **Approval evidence** | Identity session, strong auth step, approval, rendered content version. | Supports proving intentional act by subject. |
| **Operational audit** | Who called `Sign`, when, from where, outcome, related policy/grant. | Supports investigating events and potential key abuse. |
| **Preservation evidence** | Tamper-evident logs, hash chains/seals if applied, storage migration history. | Evaluates integrity from creation to dispute. |

A **document hash** aids content comparison, yet a hash alone cannot prove identity or time. A free-text audit log likewise does not prove tamper resistance if system administrators can edit/delete logs without a trace.

### 7.1. From action to evidence package

```mermaid
sequenceDiagram
    participant U as Signer
    participant App as Signing app
    participant HSM as KMS/HSM
    participant TSA as Timestamp service
    participant Store as Evidence Store
    U->>App: Review document and confirm intent to sign
    App->>App: Strong auth, check permissions, and freeze content
    App->>HSM: Sign(hash/canonical bytes) with authorized key
    HSM-->>App: Signature + event ID
    App->>TSA: Request timestamp for evidence per profile
    TSA-->>App: Signed timestamp token
    App->>Store: Store content, signature, cert, timestamp, audit metadata
    Note over Store: Durable storage, tamper/delete resistant per policy
```

In some remote signing services, the **signing service** enforces user authentication directly with the signer while the application never handles the private key. Every architecture must specify clear boundaries: the application identifies the document, IdP authenticates the user, KMS/HSM holds the key, TSA certifies time, and the evidence store retains artifacts.

### 7.2. Evidence verification workflow

```mermaid
flowchart TD
    A["Receive document and evidence package"] --> B["Check format/version, do not trust self-declared metadata"]
    B --> C["Compare document bytes, signed attributes, and signature"]
    C --> D["Build trust chain and check certificate policy"]
    D --> E["Evaluate trusted time, revocation, and algorithm"]
    E --> F["Cross-check identity/authorization/approval workflow"]
    F --> G["Check audit chain and evidence integrity"]
    G --> H["Bounded conclusion, recording evidence level"]
```

Results should clearly distinguish:

- **Cryptographic signature verification:** pass/fail.
- **Certificate/path validation:** pass/fail/unknown relative to time and policy.
- **Evidence completeness:** complete/incomplete, e.g., missing trusted timestamp or OCSP/CRL data.
- **Business authorization and consent evidence:** present/missing/conflicting.
- **Legal assessment:** separate assessment under applicable statutes/contracts and concrete evidence.

Never return a single boolean `nonRepudiation=true` simply because the first step succeeded.

## 8. Java 17 example: signing exact document and context with Ed25519

The snippet below demonstrates a **cryptographic signature**, not an identity-certification service or complete production non-repudiation solution.

Sample design:

- Generates an **Ed25519** key pair using Java 17 JCA.
- Signs an **unambiguous** byte sequence containing protocol version, purpose, `documentId`, `signerId`, `keyId`, claimed timestamp, nonce, and **all document bytes**.
- Verifies using a **public key from a trusted source**, not a self-declared public key inside the package.
- Rejects metadata differing from expectations before verification.
- Explicitly notes `claimedSigningTime` is only application-declared time; proving time requires a separate trusted timestamp.

```java
import java.io.ByteArrayOutputStream;
import java.io.DataOutputStream;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.KeyPair;
import java.security.KeyPairGenerator;
import java.security.PrivateKey;
import java.security.PublicKey;
import java.security.SecureRandom;
import java.security.Signature;
import java.time.Instant;
import java.util.Arrays;

public final class NonRepudiationSignatureDemo {
    private static final String SIGNATURE_ALGORITHM = "Ed25519";
    private static final String CONTEXT = "invoice-approval/v1";
    private static final SecureRandom RANDOM = new SecureRandom();

    private NonRepudiationSignatureDemo() {}

    public record SignedEvidence(
            String keyId,
            String signerId,
            String documentId,
            long claimedSigningTime,
            byte[] nonce,
            byte[] signature) {

        public SignedEvidence {
            nonce = nonce.clone();
            signature = signature.clone();
        }

        @Override public byte[] nonce() {
            return nonce.clone();
        }

        @Override public byte[] signature() {
            return signature.clone();
        }
    }

    public static SignedEvidence sign(
            PrivateKey signingKey,
            String keyId,
            String signerId,
            String documentId,
            byte[] documentBytes)
            throws GeneralSecurityException, IOException {

        long now = Instant.now().getEpochSecond();
        byte[] nonce = new byte[16];
        RANDOM.nextBytes(nonce);

        byte[] input = signingInput(
                keyId, signerId, documentId, now, nonce, documentBytes);

        Signature signer = Signature.getInstance(SIGNATURE_ALGORITHM);
        signer.initSign(signingKey);
        signer.update(input);
        byte[] signature = signer.sign();

        return new SignedEvidence(
                keyId, signerId, documentId, now, nonce, signature);
    }

    public static boolean verify(
            PublicKey trustedSignerPublicKey,
            SignedEvidence evidence,
            String expectedKeyId,
            String expectedSignerId,
            String expectedDocumentId,
            byte[] documentBytes)
            throws GeneralSecurityException, IOException {

        // Expected values come from trusted identity mappings and policies.
        if (!expectedKeyId.equals(evidence.keyId())
                || !expectedSignerId.equals(evidence.signerId())
                || !expectedDocumentId.equals(evidence.documentId())) {
            return false;
        }
        if (evidence.nonce().length != 16) {
            return false;
        }

        byte[] input = signingInput(
                evidence.keyId(),
                evidence.signerId(),
                evidence.documentId(),
                evidence.claimedSigningTime(),
                evidence.nonce(),
                documentBytes);

        Signature verifier = Signature.getInstance(SIGNATURE_ALGORITHM);
        verifier.initVerify(trustedSignerPublicKey);
        verifier.update(input);
        return verifier.verify(evidence.signature());
    }

    private static byte[] signingInput(
            String keyId,
            String signerId,
            String documentId,
            long claimedSigningTime,
            byte[] nonce,
            byte[] documentBytes) throws IOException {

        // Length-prefix avoids ambiguity across fields.
        ByteArrayOutputStream buffer = new ByteArrayOutputStream();
        DataOutputStream out = new DataOutputStream(buffer);
        writeText(out, CONTEXT);
        writeText(out, SIGNATURE_ALGORITHM);
        writeText(out, keyId);
        writeText(out, signerId);
        writeText(out, documentId);
        out.writeLong(claimedSigningTime);
        writeBytes(out, nonce);
        writeBytes(out, documentBytes);
        out.flush();
        return buffer.toByteArray();
    }

    private static void writeText(
            DataOutputStream out, String text) throws IOException {
        writeBytes(out, text.getBytes(StandardCharsets.UTF_8));
    }

    private static void writeBytes(
            DataOutputStream out, byte[] value) throws IOException {
        out.writeInt(value.length);
        out.write(value);
    }

    public static void main(String[] args) throws Exception {
        // Demo: local key generation. Production: KMS/HSM and trust chain.
        KeyPairGenerator generator =
                KeyPairGenerator.getInstance(SIGNATURE_ALGORITHM);
        KeyPair pair = generator.generateKeyPair();

        byte[] document = "Invoice INV-1007;amount=250000"
                .getBytes(StandardCharsets.UTF_8);

        SignedEvidence evidence = sign(
                pair.getPrivate(),
                "invoice-signing-v3",
                "company-a-signer",
                "INV-1007",
                document);

        boolean ok = verify(
                pair.getPublic(),
                evidence,
                "invoice-signing-v3",
                "company-a-signer",
                "INV-1007",
                document);
        System.out.println("Signature valid: " + ok);

        byte[] modified = "Invoice INV-1007;amount=950000"
                .getBytes(StandardCharsets.UTF_8);
        System.out.println(
                "Modified document valid: "
                + verify(pair.getPublic(), evidence,
                        "invoice-signing-v3",
                        "company-a-signer",
                        "INV-1007",
                        modified));

        Arrays.fill(document, (byte) 0);
        Arrays.fill(modified, (byte) 0);
    }
}
```

### 8.1. Expected output

When run with an Ed25519-capable provider:

```text
Signature valid: true
Modified document valid: false
```

Changing `documentBytes` causes verification to fail. Likewise, using a mismatched public key, different `documentId`, or tampered signature will not yield valid evidence in normal testing.

### 8.2. Why sign the context as well?

If only the bytes `"APPROVED"` were signed, an attacker could attempt to transplant the same signature onto another invoice or action type. In the example, the signature binds:

| Field | Reason |
|---|---|
| `invoice-approval/v1` | **Domain separation:** prevents a signature from another protocol being used in invoice approval. |
| `Ed25519` | Explicitly specifies the expected evidence type under the sample format. |
| `keyId` | Ties evidence to the specified key version. |
| `signerId` | Binds to the identity **expected by the system**, which must be checked against an out-of-package source. |
| `documentId` | Prevents reusing one document's signature for another document. |
| `claimedSigningTime` | Prevents tampering with the declared time, **does not prove clock accuracy**. |
| `nonce` | Distinguishes individual signing operations and aids correlation; **does not prevent replay by itself**. |
| `documentBytes` | Binds the signature to the exact signed content bytes. |

This method illustrates the concept. For PDF/XML/JSON documents exchanged across organizations, use a **standardized signature format and profile** so multiple systems interpret and check the same byte range.

### 8.3. Intentional security limitations of the example

- **No human authentication:** `signerId` is a string. Code lacks login, MFA, intent confirmation, or signer authority checks.
- **No PKI:** the public key in `main` is freshly generated with no certificate, chain, revocation, or trust anchor. In practice, `trustedSignerPublicKey` must be authenticated from a trusted source.
- **No trusted timestamp:** time is read from the application clock. An attacker with signing access can supply a falsified declared timestamp.
- **No KMS/HSM workflow:** the private key in the JVM may be exportable depending on provider. HSMs may require calling SDK/API `Sign` without an equivalent `PrivateKey` interface.
- **No anti-replay:** a valid `SignedEvidence` can be re-sent; applications need a ledger or processed state.
- **No evidence storage:** neither document, signature, certificate status, logs, nor long-term audit evidence are persisted.
- **No streaming for large files:** code allocates a byte array for the entire document; production should use streaming signature APIs and reasonable resource limits.
- **Not a legal conclusion:** `verify()==true` only proves the signature is valid under the public key passed to the verifier.

### 8.4. Anti-patterns to avoid

```java
// Trust bug: take an unauthenticated public key from the same packet
// and claim the signer was verified.
// verifier.initVerify(packet.getPublicKey());

// Context bug: sign only the single word "APPROVED"
// without binding document, action, identity, version.
// signature.update("APPROVED".getBytes(StandardCharsets.UTF_8));

// Time bug: treat a client-sent timestamp as third-party
// certified proof of signing time.
// boolean provedAtTime = (packet.claimedTime() < deadline);

// Authority bug: valid signature without checking signing permissions.
// if (verify(signature)) approveContract();
```

A properly generated key pair and a secure Ed25519 algorithm **cannot rescue a protocol lacking context, permissions, and evidence**.

---

## 9. Signature algorithms and choices in Java/KMS

| Algorithm | Characteristics | Things to watch |
|---|---|---|
| **Ed25519** | EdDSA signature, supported by JCA on Java 17. | Use only when provider, KMS/HSM, and verifiers all support it; does not replace PKI checks. |
| **ECDSA** | Elliptic-curve signature, common in certificates and protocols. | Requires secure nonce generation or standard implementation, never roll your own; mind signature encoding. |
| **RSA-PSS** | RSA signature with standardized PSS padding. | Hash, MGF1, salt length, and modulus configs must align across parties. |
| **RSA PKCS#1 v1.5 signature** | Legacy mechanism still present in many systems. | For new designs, evaluate modern/policy-aligned mechanisms; never silently swap algorithms and break compatibility. |
| **HMAC-SHA-256** | MAC with shared symmetric key, **not an asymmetric signature**. | Verifier holding the secret can also create tags; no public verifiability under this model. |

In Java, `Signature.getInstance("RSASSA-PSS")` requires configuring a matching `PSSParameterSpec` to avoid parameter mismatch; `Signature.getInstance("SHA256withECDSA")` varies signature encoding by provider/protocol. Never change the algorithm name in a payload without changing signing/verification logic.

**Larger key sizes do not fix a leaked private key or overly broad `Sign` permissions.** Algorithm selection is part of the design, not a substitute for key governance and evidence.

## 10. How do KMS/HSM help non-repudiation?

### 10.1. Protecting private key material

An HSM can keep a private signing key inside the device's security boundary. KMS manages key identifiers, policies, versions, usage permissions, and audits; some KMS offerings are backed by HSMs underneath.

```mermaid
flowchart LR
    U["Authenticated signer"] --> App["Signing Service"]
    App --> Authz["Check authorization/signing intent"]
    Authz --> KMS["KMS/HSM - private signing key"]
    KMS --> Sig["Signature"]
    Sig --> Store["Evidence Store"]
    KMS --> Log["Audit Sign event"]
    Authz --> Log
```

A **non-exportable** private key reduces the risk of copying into Git, files, or heap, yet an application authorized to call `Sign` can still produce valid signatures on data it submits to the device. **Key usage rights** and **business approval rights** must be designed together.

### 10.2. Role-based authorization

| Role | Appropriate permissions | Avoid granting by default |
|---|---|---|
| **Signing Service** | Call `Sign` for a specific key/purpose after workflow checks. | Export private key, delete key, modify IAM/policy. |
| **Verification Service** | Fetch public keys/certificates and `Verify`. | `Sign` permissions if unnecessary. |
| **Key Custodian** | Create, rotate, disable per authorization/approval. | Ability to sign business documents directly if unassigned. |
| **Security Auditor** | Read metadata, logs, permission history, and policy changes. | Read raw private keys, edit/delete evidence. |
| **Evidence Archivist** | Store and verify integrity of evidence packages. | Modify signed documents or sign on behalf of others. |
| **Emergency Operator** | Temporary supervised permissions per procedure. | Broad and long-lived privileges. |

For high-risk operations, you may require **multi-party approval**, suitably strong authentication, presenting the document to the signer before signing, transaction limits, and separation between command creation and approval. Yet no single configuration fits every organization.

### 10.3. Does a KMS signature prove a human performed the action?

**Not automatically.** If a service with `Sign` rights automatically signs every invoice when a queue emits events, the signature only proves the corporate key was used under current policy. One cannot infer from the signature alone that an employee clicked "Approve."

If individual human action must be proven, also capture and store evidence of **that person's authentication, permissions at signing time, displayed content, confirmation-of-intent action, and linkage between that action and the `Sign` request**.

### 10.4. HMAC, DEK/KEK, and signing keys serve distinct roles

In a key management system:

- **Private signing key** creates digital signatures verifiable with a public key.
- **HMAC key** creates symmetric MACs for messages among parties holding a shared secret.
- **DEK** encrypts data with AES-GCM.
- **KEK** protects DEKs in envelope encryption.

Never reuse a signing private key for decryption merely because both are RSA keys, and never use a database AES DEK as an HMAC key to "save management overhead." Purpose, permissions, lifetime, and blast radius of each key type must stay separated.

## 11. Signing key lifecycle directly impacts evidence

### 11.1. Key generation and identity registration

- Generate key pairs using a provider/device with a suitable randomness source.
- Select algorithm, security level, and `Sign` purpose per policy.
- Keep the private key secret and restrict exports; protect copies if any.
- Verify the subject's identity before binding the public key/certificate to that identity.
- Record key ID, algorithm, owner, cryptoperiod, activation date, and permissions.

**Registering a client-submitted public key does not prove the sender possesses the private key**, unless the workflow includes identity verification and/or appropriate *proof of possession*. Yet even proof of possession does not prove the sender has legal authority or consented to a specific contract.

### 11.2. Provisioning and usage

For remote signing keys:

1. User/workload authenticates via an appropriate mechanism.
2. Application confirms authorization to perform the signable action type.
3. Content and context are frozen at a specific version.
4. Signer is given the opportunity to confirm the exact document version, if required by business.
5. Service calls KMS/HSM `Sign` per policy.
6. Store evidence, including signature and data needed for future verification.
7. Log audit records without leaking keys or unnecessary info.

### 11.3. Rotation and key versioning

When generating a new key pair `v4` to replace `v3`:

- Publish the new public key/certificate over a trusted channel.
- Shift **new signing** operations to `v4`.
- Stop or restrict `Sign` under `v3` per plan.
- Maintain capability to **verify historical `v3` signatures** using matching public keys/certificates/evidence.
- Store the signing key version with each signature; verify key caches and partner systems.
- Ensure evidence metadata does not silently mutate when an alias flips from `v3` to `v4`.

**Old private keys are not needed to verify old signatures** in standard asymmetric schemes. What must be retained are trusted public keys, identity/status evidence, and signature data. Still, before deleting an old private key, confirm it is not used for anything else, such as decryption; ideally never share keys across signing and decryption.

### 11.4. Revocation and key compromise incidents

If a private key is suspected of compromise:

1. Revoke/manage `Sign` permissions immediately per incident severity; halt new signing if needed.
2. Inspect signing requests, IAM audits, active sessions, approval systems, and published data.
3. Notify and update certificate/key status per the appropriate revocation mechanism.
4. Generate a replacement key and issue a new certificate if required.
5. Evaluate signatures created before/during/after the suspected exposure window; **never assume all signatures are trusted or all are forged**.
6. Preserve time evidence, revocation status, and logs for investigation.
7. Coordinate with verifying parties and legal/compliance teams if disputes arise.

**Hard reality:** a compromised private key lets an attacker create cryptographically valid signatures. The system must then rely much more heavily on **time evidence, access controls, signing intent, and trusted logs** to distinguish legitimate activity from forgery.

### 11.5. Key destruction and evidence retention

Destroying an old private key may be appropriate after its cryptoperiod ends and business processes signing with it have stopped. However, **never destroy verification evidence** while retention obligations remain active.

Example:

```text
Private key v3: can be retired and destroyed per policy.
Public key/certificate v3: must be kept for historical verify.
Signature from v3: must be stored intact.
Original signed document: must store exact bytes.
Timestamp/revocation evidence: must be retained or renewed appropriately.
Audit/approval evidence: must be stored per regulations.
```

When the signer needs long-term evidence, the **signing key** lifecycle and the **evidence** lifecycle are two related yet distinct schedules.

---

## 12. Evidence lifecycle from signing to dispute

| Stage | What to do | Risk if skipped |
|---|---|---|
| **Content preparation** | Fix document, version, signer, scope, and action. | Signing wrong content or unable to prove what signer saw. |
| **Authentication/approval** | Validate identity, authority, intent, and permissions. | Signing key used validly yet action lacked approval. |
| **Digital signing** | Invoke right algorithm/key per policy, save signature. | Wrong key, wrong algorithm, lost accountability boundary. |
| **Time recording** | Obtain trusted time source/timestamp as needed. | Unable to prove timing during a dispute. |
| **Evidence collection** | Certificates, chains, revocation info, audits, and metadata. | Years later, full verification becomes impossible. |
| **Storage** | Tamper/delete protection, hash verification, backups, and DR. | Evidence lost or no longer trustworthy. |
| **Renewal/conversion** | Evaluate algorithms, archival standards, and timestamp renewal needs. | Old algorithms/trust chains lose acceptance. |
| **Verification in dispute** | Reconstruct trust chain, timing, permissions, and signing process. | Left with only a verify boolean, unable to explain context. |
| **End of retention** | Destroy evidence per policy and applicable legal requirements. | Over-retaining sensitive data or deleting prematurely. |

### 12.1. Tamper-resistant evidence storage

Helpful techniques:

- **Append-only/WORM storage:** reduces ability to modify written data; permissions and retention locks must be configured properly.
- **Hash chaining/Merkle structures:** detects edits across a log sequence if anchor/root hashes are protected reliably.
- **Signed audit events:** signs events or checkpoints using a dedicated key of the audit system.
- **Object versioning:** preserves prior versions and edit history.
- **Tested backup/DR:** ensures evidence can still be restored and verified.

Never claim "we use hash chains so logs cannot be deleted" if operators can wipe the entire chain and its checkpoints. You need **trust anchors outside an attacker's control domain**, separated permissions, or storage solutions providing corresponding tamper resistance.

### 12.2. Evidence does not mean retaining data forever

Evidence bundles can contain personal data, business content, and identity logs. Designs must balance investigability with privacy, retention mandates, and deletion requirements under applicable laws/policies. Encrypting evidence at rest with DEK/KEK and KMS is appropriate when confidentiality is needed, yet **key recoverability must be protected** across the entire evidence retention period.

## 13. When is a valid signature still not enough?

### Scenario A — service automatically signs invoices

A service has `Sign` permission under the corporate key. It automatically signs invoices upon receiving queue events. The Ed25519 signature is valid.

**Assessment:** There is evidence the corporate key signed the content. Yet there is no evidence a specific employee reviewed and approved each invoice unless the business flow logged that step.

**Controls:** explicit auto-signing policies, input conditions, threshold approvals, source event audits, separated IAM, and issuance conditions.

### Scenario B — document altered before signing

The signer sees "transfer 10 million VND," yet the UI submits bytes representing "transfer 100 million VND" to the HSM.

**Assessment:** The cryptographic signature on 100 million can be valid, yet this is a **failure to bind intent to the displayed document**.

**Controls:** appropriate trusted display/transaction confirmation mechanisms, confirmed document hashes, matching on-screen content with signed bytes, and data-path reviews.

### Scenario C — private key stolen

An attacker holds the private key and creates new validly formatted signatures.

**Assessment:** `Verify=true` does not automatically distinguish signatures created by the owner from those created by the attacker. Evidence of key leakage timing, revocation, audits, and actual activity becomes decisive.

**Controls:** non-exportable HSM, MFA/action approvals, `Sign` monitoring, origin authentication, and emergency procedures.

### Scenario D — attacker-supplied public key

The verifier receives `(document, signature, publicKey)` directly from an untrusted package and verifies successfully.

**Assessment:** The signature matches the public key in the package, yet **the subject has not been verified**.

**Controls:** trust anchors, certificate path validation, or trusted public-key mappings.

### Scenario E — expired certificate with no timestamp

A document was allegedly signed years ago; today the certificate is expired and historical revocation data is gone.

**Assessment:** It may still verify mathematically, yet evidence of certificate validity at signing time may be insufficient.

**Controls:** trusted timestamps, OCSP/CRL data at relevant times, long-term validation profiles, and renewal mechanisms.

### Scenario F — signature replayed in another transaction

An `"APPROVE"` signing command without binding `transactionId`, `amount`, or `recipient` is copied into a different transaction.

**Assessment:** A valid signature does not ensure right semantics if the signing protocol omits impactful fields.

**Controls:** sign bytes with domain separation, transaction ID, version, audience, nonce, and verify full messages.

### Scenario G — recipient denies receiving the document

Party A holds A's signature on the file and a `"sent"` log, yet no receipt from B.

**Assessment:** Unlikely enough to prove B actually received it; A's logs primarily reflect A's own side.

**Controls:** B-signed receipt or trusted delivery service mechanism per agreed workflow, linked with timestamps and content.

---

## 14. Case study: signing and archiving electronic invoices in a Java system

### 14.1. Context

An enterprise operates:

- `Invoice Service` generating invoice content.
- `Signing Service` orchestrating digital signing.
- KMS/HSM holding the private signing key.
- PKI/certificate service supporting public key–identity binding.
- Evidence Store saving signatures, certificate statuses, and audits.
- Partner systems reading/verifying invoices.

Requirements: invoices are unaltered after signing, partners verify issuing origin, evidence can be inspected during disputes, and not every employee can sign arbitrarily.

### 14.2. Business flow design

```mermaid
flowchart TD
    A["Invoice Service: create fixed-version invoice"] --> B["Check permissions/issuance conditions"]
    B --> C["Authenticate authorized person or workflow"]
    C --> D["Store hash and document bytes intended for signing"]
    D --> E["KMS/HSM: Sign with corporate key"]
    E --> F["Collect signature + key ID + certificate"]
    F --> G["Trusted timestamp and revocation evidence as needed"]
    G --> H["Tamper-resistant Evidence Store"]
    H --> I["Partner verifies and cross-checks evidence"]
```

**Separate three identities:**

1. **Identity of the organization owning the signing key** in certificates/key registries.
2. **Workload identity** calling KMS/HSM `Sign` APIs.
3. **Human or workflow identity** approving the content.

The three identities may differ. The system must preserve evidence linking them per policy rather than treating one key ID as sufficient for every question.

### 14.3. Recommended minimum evidence bundle

Illustrative logical record:

```json
{
  "evidenceVersion": 1,
  "documentId": "INV-1007",
  "documentVersion": "v1",
  "documentDigestAlgorithm": "SHA-256",
  "documentDigest": "<base64-digest>",
  "signatureAlgorithm": "Ed25519",
  "signature": "<base64-signature>",
  "signingKeyId": "invoice-signing-prod-v3",
  "signerIdentity": "organization-A",
  "approvalEventId": "approval-8f29",
  "claimedSigningTime": "2026-11-28T08:30:00Z",
  "trustedTimestampToken": "<encoded-token-if-used>",
  "certificateAndRevocationEvidence": "<refs-or-encoded-evidence>",
  "auditCorrelationId": "trace-5512"
}
```

**This is only an illustrative schema**, not an evidence bundle compliant with PAdES/XAdES/CAdES standards or legal mandates. An implementation must store exact bytes, official formats, certificate data, and timestamps per chosen profile.

`documentDigest` helps identify the document yet does not replace preserving/recovering the **original document** or byte range actually protected by the signature.

### 14.4. Who can do what?

| Actor | Permissions | Should not have |
|---|---|---|
| Invoice Service | Create drafts, request signing via workflow. | `Sign` permission across keys bypassing approval. |
| Signing Service | Execute `Sign` under designated key after policy checks. | Export private key, alter document after approval. |
| Approver | Approve content within role scope. | Edit IAM/KMS policies or swap keys/certificates. |
| Key Custodian | Manage key and certificate lifecycles. | Issue invoices directly bypassing workflow. |
| Evidence Store | Write and retain evidence under controls. | Edit finalized evidence or sign on signer's behalf. |
| Auditor | View events, evidence, and verification results. | Use private keys to sign if unnecessary. |

### 14.5. Verification upon receiving documents

Partners must:

1. Obtain exact document, signature, and evidence.
2. Verify integrity using the algorithm and signed byte range.
3. Verify the signature with an authenticated public key, not merely self-declared payload data.
4. Check chain, validity period, and certificate purpose per policy.
5. Evaluate timestamp/revocation against a trusted point in time.
6. Confirm issuing organization identity matches partner/contract context.
7. Decide acceptance per recipient permissions and business workflows.
8. Save verification results and evidence sources for later lookup.

Never let `signatureValid=true` automatically become `invoiceApproved=true` if business conditions remain unmet.

## 15. Auditing and monitoring non-repudiation evidence

### 15.1. Audits must suffice to reconstruct events

Include:

- `eventId`, `documentId`, version, digest, signing key ID.
- Approver principal, authentication method, role/permissions, and timestamp.
- Workload calling KMS/HSM, `Sign` result, and correlation ID.
- Applied key/cert policy version.
- Collected timestamp/trust evidence.
- Workflow state transition evidence.
- Key rotation, disable, revocation, or signing-permission changes.
- Evidence verification events, data loss, or sync errors.

**Never write private keys, raw DEKs, passwords, OTPs, login tokens, or sensitive content solely for debugging.** Hashes/document IDs can still be sensitive metadata requiring log permissions and protection.

### 15.2. Detecting signing key abuse

Signals to alert on:

- Sudden surge in `Sign` volume from a workload.
- Signing requests outside expected hours or policies.
- Signing events lacking a valid `approvalEventId`.
- `documentDigest` differing from approved data.
- Anomalous IAM/grant changes or certificate mapping edits.
- Multiple signings of the same `documentId` with conflicting versions/approval sources.
- Signing operations from staging environments under production keys.
- Inconsistent timestamps, missing OCSP/CRL evidence, or Evidence Store write failures.

Auditing is strong only if those with signing rights **cannot easily delete/modify audits**. Separate log administration from key operations when the threat model demands it.

## 16. Non-repudiation and encrypting evidence data

Evidence sometimes requires confidentiality: contracts, invoices, signer identities, and audit logs can contain sensitive data. You can combine:

```text
Document + Signature + Evidence
              |
        AES-GCM(DEK, AAD)
              |
     Encrypted evidence object
              |
      Wrapped DEK by KMS KEK
```

This creates two layers of responsibility:

- **Digital signatures and evidence chain:** support integrity, origin, and non-repudiation.
- **AEAD + KMS envelope encryption:** protect evidence confidentiality and access permissions.

Never confuse encrypting evidence with "making the signature more trustworthy" in terms of identity. Encryption cannot fix a wrong-source public key or an approval flow lacking evidence.

### Long-term recovery risk

If evidence must be kept 10 years yet the KEK is deleted after 2 years, the evidence object may become undecryptable even while the signature stays mathematically valid. Retention policies must synchronize **evidence data, DEK/KEK, backups, recoverability, and statutory periods**. Recovery testing should include both decrypting and re-verifying signatures after restoration.

## 17. Common design mistakes

| Mistake | Consequence | Prevention |
|---|---|---|
| Using HMAC and calling it public non-repudiation evidence. | Recipient holding shared key can also create valid MAC. | Asymmetric signatures + proper trust model when individual accountability is needed. |
| Checking only `Signature.verify()` and concluding signer consented. | No evidence of identity, permissions, or signing intent. | Collect identity/consent/workflow evidence. |
| Trusting a public key provided inside the same payload. | Attacker self-signs with their key and supplies the key. | Authenticated certificate path or key–identity mapping. |
| Signing data without binding `documentId`/purpose/version. | Signature can be reused in another context. | Canonical bytes with domain separation and full identifiers. |
| Granting every service `Sign` access to a critical key. | Any compromised workload can sign. | Least-privilege IAM, approvals, and action-level scoping. |
| Assuming non-exportable private keys guarantee signer intent. | `Sign` API can still be called illegitimately. | Strong auth, approvals, auditing, and content policies. |
| Taking signer's machine timestamp as trusted time. | Anyone able to sign can declare arbitrary times. | Trusted timestamp or independent time evidence when needed. |
| Omitting certificates, chains, and revocation status. | Historical verification may lack basis. | Collect appropriate evidence at signing/checking time. |
| Losing original or re-serializing JSON/PDF. | Signature no longer matches document bytes. | Store exact signed bytes and format, versioned. |
| Deleting public keys/evidence upon private key rotation. | No data left to verify old signatures. | Separate private key lifecycle from evidence lifecycle. |
| Allowing audit logs to be easily edited/deleted. | Unable to reconstruct events in disputes. | Append-only/WORM, access controls, trusted checkpoints. |
| Using digital signatures instead of encryption. | Content remains readable. | AES-GCM/TLS/envelope encryption when secrecy is needed. |
| Treating a valid signature as authorization across all tenants. | Cross-tenant/business access bypass. | Check principal, audience, tenant, and separate policies. |
| Storing encrypted evidence yet destroying KEK too early. | Unable to recover long-term evidence. | Manage retention, key backups, and tested DR. |
| Promising "legally indisputable" solely from one signature. | Claims exceed actual evidence. | State assurance levels, standards, and applicable law clearly. |

---

## 18. Checklist for taking non-repudiation to production

### Signatures and identity

- [ ] Evidence goal defined: origin, submission, dispatch, delivery, or receipt.
- [ ] Signature algorithm and security level appropriate, with vetted provider.
- [ ] Private key protected by KMS/HSM or commensurate controls per risk.
- [ ] Key owner organization/unit, key-using workload, and approver clearly distinguished.
- [ ] Public key authenticated from a trusted source; certificate and trust anchor policies exist.
- [ ] Certificate, expiration, key usage, and revocation checked when required by PKI model.
- [ ] Signature binds exact document, version, purpose, transaction ID, and context.
- [ ] Workflow proves the signer was shown the content and consented if business requires.

### Timing and evidence

- [ ] Determined whether a trusted timestamp is needed instead of application clocks.
- [ ] Exact document bytes and signature stored in published format.
- [ ] Certificate chain, revocation evidence, and timestamps collected per required profile.
- [ ] Tamper/delete-resistant evidence store and separated permissions where appropriate.
- [ ] Retention/archival/renewal plan exists for long-lived signatures.
- [ ] Process exists to validate evidence at historical points in time, not only today.
- [ ] Clearly distinguished "mathematical verification," "trusted identity," "sufficient evidence," and "legal effect."

### Key management and operations

- [ ] Permissions for `Sign`, `Verify`, key administration, grant issuance, and key deletion are separated.
- [ ] Monitoring exists for `Sign` abuse and anomalous permission changes.
- [ ] After rotation, historical signatures remain verifiable via old public keys/evidence.
- [ ] Incident plan exists for private key compromise or `Sign` workload hijack.
- [ ] Audits record needed metadata without leaking private keys, tokens, or sensitive plaintext.
- [ ] Digital signatures are not confused with encryption; sensitive evidence is encrypted at rest if needed.
- [ ] Backup/DR tested for both decrypting evidence plaintext and verifying signatures.
- [ ] Dispute-resolution process and assessment of applicable legal/contractual requirements are in place.

## 19. Self-check questions

**Q1.** Does a validly verified Ed25519 signature prove for certain that a specific user clicked "Approve"?

**Hint:** No. It only verifies the signature was created under the corresponding private key for the signed bytes. Identity, authorization, and consent-action evidence are needed.

**Q2.** Why is using HMAC for a record between two parties usually insufficient as independent origin evidence?

**Hint:** Both sender and receiver know the secret and can both generate valid MACs.

**Q3.** A signing certificate expired today. Are signatures created during the certificate's validity period automatically invalid?

**Hint:** One cannot conclude solely from today's expiration date. Evaluate trusted signing time, revocation status, verification policies, and applicable law.

**Q4.** Does an HSM disallowing private key export eliminate signature forgery risk?

**Hint:** It reduces key-copying risk, yet an attacker authorized to call the `Sign` API can still produce valid signatures.

**Q5.** To prove party B received a document sent by A, is A's signature enough?

**Hint:** Usually no. A receipt or delivery/acknowledgment evidence tied to B under a trusted protocol is needed.

**Q6.** Why can storing only `(document, signature)` be insufficient in a dispute 10 years later?

**Hint:** It may lack certificates and trust chains, revocation history, timestamps, signing-intent evidence, and integrity guarantees over evidence preservation.

**Q7.** If a production signing service lets employees read signatures in audits, must the signature itself be hidden?

**Hint:** The signature itself is not a private key, yet audits and related documents may be sensitive. Protect content and access controls appropriately without confusing signatures with key secrets.

**Q8.** Why doesn't re-encrypting the evidence store with a new DEK automatically make old signatures more trustworthy?

**Hint:** Encryption improves confidentiality at rest; it does not fix flaws in signing workflows, identity, timestamps, or trust chains.

## 20. Key takeaway

**Non-repudiation** is the ability to generate and preserve **trustworthy evidence** of an action such as signing, sending, or receiving data. Asymmetric digital signatures are a vital foundation because verifiers can check using public keys without holding the private key. Yet **`Signature.verify()==true` is only the cryptographic check**, not an automatic conclusion regarding identity, intent, authority, or legal validity.

A secure key-protection system must connect **signed content bytes → properly managed private key → trusted public key/certificate → timing and revocation status → approval workflow → auditing and long-term evidence store**. KMS/HSM help protect and control key operations; IAM, business policies, timestamps, and auditing give evidence real-world utility.

### Foundational references

- **NIST SP 800-57 Part 1**, *Recommendation for Key Management* — key purpose, lifecycle, cryptoperiod, and management.
- **NIST FIPS 186-5**, *Digital Signature Standard (DSS)* — standardized digital signature algorithm families.
- **RFC 8032**, *Edwards-Curve Digital Signature Algorithm (EdDSA)* — Ed25519/Ed448.
- **RFC 5280**, *Internet X.509 Public Key Infrastructure Certificate and Certificate Revocation List (CRL) Profile* — certificates, trust chains, and CRLs.
- **RFC 6960**, *X.509 Internet Public Key Infrastructure Online Certificate Status Protocol – OCSP* — certificate status querying.
- **RFC 3161**, *Internet X.509 Public Key Infrastructure Time-Stamp Protocol (TSP)* — certified timestamps.
- **OWASP Key Management Cheat Sheet** — protecting and governing cryptographic keys.
