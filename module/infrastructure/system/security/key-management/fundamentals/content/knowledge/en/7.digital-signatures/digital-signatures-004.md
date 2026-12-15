# Signature generation: Secure digital signature generation workflow

An electronic invoicing service needs recipients to verify that invoice content has not been modified and that the signature was created by the signing key assigned to the service. **Signature generation** is the operation of using a **private key** in an asymmetric signature algorithm to create a **signature** for a precisely defined message or message representation. The recipient uses the **corresponding public key** to check the signature without needing to know the private key.

In the **Digital signatures** chapter of the **SECURITY_KEY_MANAGEMENT_FUNDAMENTALS** module, signature generation is secure only when placed within a complete key management system: **generation → provisioning → storage → usage → rotation → disabling/revocation → destruction**. The service must control both **who can access key material** and **who can request the key to perform a signing operation**, even when the private key is kept non-exportable inside KMS/HSM. This lesson also connects digital signatures to hash functions, symmetric/asymmetric cryptography, envelope encryption, IAM, and auditing.

## 1. Learning objectives

After this lesson, you can:

1. Accurately explain the roles of the **private key**, **public key**, message, signature, and signing algorithm.
2. Distinguish **signature generation** from hashing, HMAC, public-key encryption, and AES-GCM.
3. Describe the sequence **request authentication → data canonicalization → policy check → signing → metadata/audit recording → verification**.
4. Understand differences among **Ed25519**, **ECDSA**, and **RSA-PSS**, especially hashing rules, nonces, and required parameters.
5. Write a Java 17 example that generates and verifies signatures with a stable byte format.
6. Design a signing service backed by KMS/HSM, managing versions, rotation, `Sign` permissions, and key compromise response.

## 2. How is a digital signature generated?

A signature algorithm conceptually provides three operations:

~~~text
  (privateKey, publicKey) = KeyGen(securityParameters)
  signature = Sign(privateKey, message, algorithmParameters)
  valid = Verify(publicKey, message, signature, algorithmParameters)
~~~

**`Sign`** and **`Verify`** are not an **`Encrypt`** and **`Decrypt`** pair. A digital signature does not hide the message; parties holding the message can still read it. A system needing both confidentiality and data origin verification can combine **AES-GCM/envelope encryption** with **digital signatures**, provided it specifies which fields are signed and the processing order per protocol.

### 2.1. Components of a signing operation

| Component | Nature | How should it be protected? |
|---|---|---|
| **Private signing key** | Secret key material that creates signatures | Keep secret, restrict export; control `Sign` permissions and audit |
| **Public verification key** | Public key material for verification | Authenticate source, bind to right subject, algorithm/purpose |
| **Message bytes** | The actual bytes being signed | Define explicit encoding/canonicalization; check business rules before signing |
| **Signature** | Output value of the signing algorithm | Can be public; must accompany the message and needed verification info |
| **Algorithm/parameters** | E.g., Ed25519, ECDSA-P256-SHA256, RSASSA-PSS SHA-256 | Allowlist; fully and consistently configured on both sides |
| **Key ID/version** | Metadata to select the right public/private key | Pick keys only from a trusted registry, never let requests control arbitrarily |
| **Signer/tenant/purpose/time** | Governance context and operational evidence | Authenticate, bind into signed data when security-relevant, audit |

**A valid signature** proves that the signature matches the message and **the public key used for verification** under the cryptographic scheme. It **does not prove the signer's name** unless the public key's trust origin is established; nor does it prove the rightful owner actively approved if an account with signing rights is abused.

### 2.2. Signing flow from application to verifier

~~~mermaid
sequenceDiagram
    participant C as Client / Business logic
    participant S as Signing Service
    participant K as KMS/HSM
    participant R as Recipient / Verifier
    C->>S: Request document signing + context
    S->>S: Authenticate, authorize, validate content/purpose
    S->>S: Build stable message bytes
    S->>K: Sign(keyRef, message or digest per contract)
    Note over K: Uses private key, never exports material
    K-->>S: Signature
    S->>S: Attach algorithm, keyId/version, audit
    S-->>C: Document + signature + metadata
    C->>R: Signed document package
    R->>R: Fetch public key from trusted source
    R->>R: Verify(public key, bytes, signature)
    R-->>C: Valid or rejected
~~~

**KMS/HSM does not replace business checks.** If Signing Service is permitted to sign any byte string sent by a client, an attacker can forge signatures on fake invoices without ever seeing the private key. Policies should restrict **signable objects, formats, tenants, owners, contexts, quotas, and principal permissions**.

## 3. Digital signatures differ from hashes, HMAC, and encryption

| Mechanism | Has secret key? | Output | Objective |
|---|---|---|---|
| **SHA-256** | No | Digest | Produces a fingerprint; does not authenticate creator by itself |
| **HMAC-SHA-256** | Yes, shared symmetric key | MAC tag | Integrity authentication based on parties sharing the secret |
| **Ed25519/ECDSA/RSA-PSS** | Private key signs, public key verifies | Digital signature | Anyone holding a trusted public key can verify independently |
| **RSA-OAEP** | Public key encrypts, private key decrypts | Ciphertext | Keeps small data/keys confidential for the recipient |
| **AES-GCM** | Secret symmetric key | Ciphertext + tag | Keeps ciphertext confidential and authenticates ciphertext/AAD with shared key |

**`Hash(message)` is not a signature** because anyone can compute the same digest. **HMAC** is not an asymmetric digital signature: both sender and receiver know the same secret, so neither can independently prove which party generated the tag based solely on HMAC. **`Sign(privateKey, message)`** does not mean "encrypt with the private key"; that misleading description does not apply to ECDSA or Ed25519 and easily leads to misusing raw RSA.

### 3.1. When must encryption accompany signing?

Suppose an invoice contains personal information; two requirements must be solved:

- **Integrity/origin authenticity:** the issuing service signs with its private signing key per workflow. The recipient verifies the public key and key identity.
- **Confidentiality:** data is encrypted using **AES-GCM with a DEK**, where the DEK can be protected by a KEK in KMS or a hybrid encryption mechanism using the recipient's public key.

Signing does not encrypt content; an AES-GCM tag does not provide public signature evidence. When combining them, explicitly define which data is signed (plaintext, ciphertext, or an envelope structure) and follow the chosen protocol rather than inventing an unreviewed combination of primitives.

## 4. What steps make up a signature generation workflow?

### Step 1. Authenticate the request and verify signing authority

Authenticate the workload or user via a trusted identity. Check roles/policies: is that principal allowed to sign the corresponding **document type, account, tenant, environment, and scope**? Do not pick a private key merely because the request sends a seemingly valid **`keyId`**.

Policy example: **`billing-service`** may only `Sign` invoices belonging to an authenticated tenant, in **`APPROVED`** state, under **`invoice-signing-key`** currently **`ENABLED`**. The service must not sign arbitrary byte streams for untrusted clients without a clear business purpose.

### Step 2. Choose the right algorithm, key reference, and version

Retrieve configuration from a trusted registry/policy: **`purpose=SIGN_VERIFY`**, algorithm, `keyId`, `keyVersion`, state, owner, and limits. Allow only algorithms on the allowlist matching the key type.

Do not let clients arbitrarily switch between **Ed25519**, **RSA-PSS**, **RSA v1.5**, or unsigned mode. Algorithm parameters directly affect the signed and verified data, so they must be validated and recorded completely.

### Step 3. Construct the exact message to be signed

Define **`bytesToSign`** rather than merely saying "sign the object." Systems frequently fail here when two sides serialize the same JSON object into different bytes.

A payload should bind all meaningful fields:

- **Domain/purpose:** e.g., **`INVOICE_SIGNATURE_V1`** to distinguish invoice signatures from wire transfers or system configurations.
- **Tenant/issuer/subject:** obtained from authenticated state rather than trusting self-declared request fields.
- **Document ID, amount, currency, hash, or document bytes:** fields whose alteration would affect business decisions.
- **Schema/format version:** helps the verifier interpret encoding and content properly.
- **Timestamp, request ID, expiry, or application nonce** when the protocol requires anti-replay/time controls.

When signing large files completely, use the provider's streaming API or digest workflow specified by **the signing scheme and API contract**. Do not pre-hash for every algorithm and feed the digest into a **`Sign(message)`** API, as that can cause double hashing or sign the wrong scope.

### Step 4. Perform the signing operation inside an authorized boundary

The application uses a protected local private key or calls **KMS/HSM `Sign`** via key reference. Return only the signature per policy; avoid exposing private keys, seeds, private RSA parameters, or raw secrets.

### Step 5. Package the signature and metadata

A package may contain the **message or reference hash**, **signature bytes**, **algorithm**, **`keyId`/`keyVersion`**, and certificate/time fields per protocol. Metadata helps the recipient choose how to verify, yet **does not create trust by itself**. Never accept a verification key from an arbitrary URL injected by an adversary into the package.

### Step 6. Log audit records and ensure proper verification by recipients

Log principal, operation, key reference/version, document type, request ID, policy decision, outcome, timestamp, and safe correlation info. Never log private keys, sensitive tokens, unencrypted confidential content, or entire documents if prohibited by policy.

During verification, the recipient must use the **exact signed bytes** and **a public key from a trusted channel**, validating algorithm/purpose, trust policy, and business context independently.

## 5. Three common algorithms for generating signatures

### 5.1. Ed25519

**Ed25519** is a signature scheme in the EdDSA family over the Edwards25519 curve. Typical signing APIs accept the message and perform internal hashing steps per the algorithm; do not manually turn every message into a SHA-256 digest just because other signing systems expose a **`signDigest`** method.

Common advantages: compact signatures and public keys, efficient signing/verification, simple API usage, and no need to generate an ECDSA nonce per signature. However, **Ed25519 is not a decryption key**, and not every HSM/KMS or industry standard supports it.

**Standard Ed25519** is deterministic given the key and message; distinguish it from variants with context/prehash when required by protocol. Not needing the application to generate a signing nonce does not mean weak randomness can be used when **generating the key pair**.

### 5.2. ECDSA

**ECDSA** generates a signature using a private key on an elliptic curve and a per-signature secret commonly called **nonce `k`**. If **`k` repeats or is predictable**, the private key can be derived from signatures. Therefore, never write your own nonce generator or ECDSA code ad hoc; use a vetted provider and proper nonce mechanism (e.g., standard deterministic ECDSA when supported).

ECDSA signature encoding can be **ASN.1 DER** or fixed concatenation **`r||s`** depending on the protocol. The byte representation must be explicitly specified. Do not conflate ECDSA-P256-SHA256 signatures with Ed25519 merely because both use elliptic-curve keys.

### 5.3. RSA-PSS

**RSA-PSS** is a modern RSA signature scheme, distinct from **RSA-OAEP** used for encryption. Both sides must agree on **hash**, **MGF/MGF1 digest**, **salt length**, **trailer field**, and corresponding parameters.

For example, **`RSASSA-PSS/SHA-256/MGF1-SHA256/saltLength=32`** uses SHA-256 and a 32-byte salt per policy. An RSA-PSS signature may vary across signings due to random salt; producing different signatures over the same message **does not by itself indicate an error**.

| Algorithm | Signing operation | Notes |
|---|---|---|
| **Ed25519** | Ed25519 private key produces EdDSA signature | Not for decryption; follow specified variant and encoding |
| **ECDSA P-256 + SHA-256** | EC private key signs under ECDSA | Nonce `k` quality is critical; mind DER/raw encoding |
| **RSA-PSS + SHA-256** | RSA private key creates PSS signature | Configure valid digest, MGF1, salt length, and key |
| **RSA-OAEP** | **Not for signing** | This is a public-key encryption scheme, often protecting DEKs |

### 5.4. Direct hash vs. prehash: do not mix APIs

~~~text
Message-style Signature API:
    Sign(privateKey, fullMessage)
    -> algorithm/provider performs required hashing internally

Digest-style KMS API:
    digest = Hash(message) per KMS-specified signing algorithm
    SignDigest(keyRef, digest, digestAlgorithm)
    -> KMS must not interpret digest as raw message unless contract says so
~~~

These two flows are **different API contracts**. Some services support signing raw messages, some accept only digests, and some offer both depending on algorithm. Accidental double hashing might still yield "Verify OK" in a closed system, yet break protocol compatibility and fail to protect the intended document accurately.

## 6. Canonicalizing signed data and preventing signature confusion

### 6.1. Same business meaning does not guarantee same bytes

These two JSON representations carry identical application meaning yet are **two different byte sequences**:

~~~json
{"invoiceId":"inv-123","amountMinor":250000}
~~~

~~~json
{ "amountMinor": 250000, "invoiceId": "inv-123" }
~~~

If the application signs the bytes of the first JSON and the recipient re-serializes into the second to verify, the signature may not match. Choose one of the following:

1. Sign the exact **raw bytes** transmitted and have the recipient verify those exact raw bytes; or
2. Use a **specified canonicalization** applied identically on both sides, covering field order, number formatting, Unicode, encoding, escaping, and null handling.

Never use **`String.toString()`** of an object, an unordered map, or unregulated string concatenation as a digital signing protocol.

### 6.2. Domain separation

Suppose the same private key signs messages of different types; a recipient might misinterpret a signature for a message in context A as authorization in context B if byte structures can collide or be parsed differently. The solution is to **separate keys by purpose** and/or sign a structure carrying explicit **domain/version**.

~~~text
version           = "invoice-signature-v1"
issuer            = "billing-service"
tenant            = "tenant-42"
invoiceId         = "inv-123"
amountMinor       = 250000
currency          = "VND"
documentDigest    = SHA256(canonicalInvoiceDocument)

bytesToSign = EncodeCanonical(
    version, issuer, tenant, invoiceId,
    amountMinor, currency, documentDigest
)
~~~

**`DocumentDigest`** is only a data-representing component inside a signed structure; SHA-256 alone is not a signature. If referencing a digest instead of full content, the recipient must obtain the actual document, recompute the digest, and match it per policy before accepting.

Placing **`algorithm`** and **`keyId`** in metadata outside the message should be evaluated against the threat model: significant values can be placed inside the signed structure (or protocol header protection) to prevent algorithm or key substitution. With standards like **JWS**, follow the exact format signing over protected header and payload rather than inventing a custom JSON wrapper.

### 6.3. Anti-replay is a separate responsibility

A valid signature on command **`transfer=1000`** yesterday can still verify OK today, because the message and signature have not changed. Preventing repeated execution requires **`requestId`/application nonce, timestamp, expiry, sequence, idempotency store**, and business-state checks. These fields must fall within the signed scope per protocol.

Do not call a signature algorithm "anti-replay" by default. A signature proves integrity and key possession; **it does not distinguish fresh data from stale data**.

## 7. Java 17 example: generating and verifying Ed25519 signatures

The code below uses **Java Cryptography Architecture (JCA)** built into JDK 17. The example generates a key pair strictly in memory for illustration. To avoid string concatenation flaws, the program signs a **versioned, length-prefixed** byte structure and uses **the exact same bytes** for `Verify`. Real applications obtain the private signing key from KMS/HSM or a policy-enforced signing provider.

~~~java
import java.io.ByteArrayOutputStream;
import java.io.DataOutputStream;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.security.KeyPair;
import java.security.KeyPairGenerator;
import java.security.Signature;
import java.util.Base64;

public final class SignatureGenerationExample {
    private static void writeField(DataOutputStream out, String value)
            throws IOException {
        byte[] bytes = value.getBytes(StandardCharsets.UTF_8);
        out.writeInt(bytes.length);
        out.write(bytes);
    }

    private static byte[] invoiceBytes(
            String tenantId, String invoiceId,
            long amountMinor, String currency) throws IOException {
        ByteArrayOutputStream buffer = new ByteArrayOutputStream();
        try (DataOutputStream out = new DataOutputStream(buffer)) {
            writeField(out, "INVOICE_SIGNATURE_V1");
            writeField(out, "billing-service");
            writeField(out, tenantId);
            writeField(out, invoiceId);
            out.writeLong(amountMinor);
            writeField(out, currency);
        }
        return buffer.toByteArray();
    }

    private static byte[] sign(
            java.security.PrivateKey privateKey, byte[] bytesToSign)
            throws Exception {
        Signature signer = Signature.getInstance("Ed25519");
        signer.initSign(privateKey);
        signer.update(bytesToSign);
        return signer.sign();
    }

    private static boolean verify(
            java.security.PublicKey trustedPublicKey,
            byte[] signedBytes, byte[] signatureBytes) throws Exception {
        Signature verifier = Signature.getInstance("Ed25519");
        verifier.initVerify(trustedPublicKey);
        verifier.update(signedBytes);
        return verifier.verify(signatureBytes);
    }

    public static void main(String[] args) throws Exception {
        KeyPairGenerator generator = KeyPairGenerator.getInstance("Ed25519");
        KeyPair keyPair = generator.generateKeyPair();

        byte[] original = invoiceBytes(
                "tenant-42", "inv-123", 250_000L, "VND");
        byte[] signature = sign(keyPair.getPrivate(), original);

        System.out.println("Signature (Base64): "
                + Base64.getEncoder().encodeToString(signature));
        System.out.println("Original valid: "
                + verify(keyPair.getPublic(), original, signature));

        byte[] alteredAmount = invoiceBytes(
                "tenant-42", "inv-123", 250_001L, "VND");
        System.out.println("Tampered valid: "
                + verify(keyPair.getPublic(), alteredAmount, signature));

        byte[] alteredTenant = invoiceBytes(
                "tenant-OTHER", "inv-123", 250_000L, "VND");
        System.out.println("Wrong tenant valid: "
                + verify(keyPair.getPublic(), alteredTenant, signature));

        // Never export privateKey.getEncoded() or log secret material.
    }
}
~~~

Save as **SignatureGenerationExample.java** and run with JDK 17+:

~~~bash
javac SignatureGenerationExample.java
java SignatureGenerationExample
~~~

Expected output:

~~~text
Signature (Base64): <a signature string>
Original valid: true
Tampered valid: false
Wrong tenant valid: false
~~~

An Ed25519 signature depends on the key pair and message. The demo generates a **new key pair on every run**, so the Base64 value varies across runs. The signature can be published; the **private key cannot**. The public key in the demo is trusted because it comes straight from the key pair in the same program. In real systems, distributing the public key from an authenticated source must not be skipped.

### 7.1. Java configuration example for RSA-PSS

When the system or industry standard requires RSA-PSS, the example below shows the parameters that must match between signing and verification. This is **supplementary** code, assuming an authorized RSA private/public key already exists.

~~~java
import java.security.PrivateKey;
import java.security.PublicKey;
import java.security.Signature;
import java.security.spec.MGF1ParameterSpec;
import java.security.spec.PSSParameterSpec;

public final class RsaPssSignUtil {
    private static final PSSParameterSpec PSS_SHA256 =
            new PSSParameterSpec(
                    "SHA-256", "MGF1", MGF1ParameterSpec.SHA256,
                    32, PSSParameterSpec.TRAILER_FIELD_BC);

    public static byte[] sign(PrivateKey key, byte[] message)
            throws Exception {
        Signature signer = Signature.getInstance("RSASSA-PSS");
        signer.initSign(key);
        signer.setParameter(PSS_SHA256);
        signer.update(message);
        return signer.sign();
    }

    public static boolean verify(PublicKey key, byte[] message, byte[] sig)
            throws Exception {
        Signature verifier = Signature.getInstance("RSASSA-PSS");
        verifier.initVerify(key);
        verifier.setParameter(PSS_SHA256);
        verifier.update(message);
        return verifier.verify(sig);
    }
}
~~~

**`PSS_SHA256`** in this example specifies SHA-256 hash, MGF1 using SHA-256, and a 32-byte salt length. Do not rely on implicit provider defaults when a contract requires specific parameters. Do not equate **`RSASSA-PSS`** (signature) with **`RSA/ECB/OAEPPadding`** (public-key encryption); the letters **ECB** in the RSA/JCA transformation name do not mean RSA-OAEP is AES-ECB block cipher mode.

## 8. Generating signatures with KMS/HSM in production

**KMS** typically provides APIs to manage key references, policies, lifecycles, and `Sign` operations; **HSM** protects keys inside a dedicated cryptographic boundary according to device capabilities. A signing service can use a **non-exportable** private key via a key handle without ever seeing the seed/private exponent.

~~~mermaid
flowchart TD
    C["Authenticated client"] --> S["Signing API"]
    S --> A{"Business policy and IAM valid?"}
    A -->|"No"| X["Reject and audit"]
    A -->|"Yes"| B["Canonicalize bytes and pick key version"]
    B --> K["KMS Sign / HSM sign operation"]
    K --> R["Signature + keyId + algorithm"]
    R --> L[("Audit: actor, keyRef, purpose, outcome")]
    R --> V["Recipient fetches trusted public key to Verify"]
~~~

### 8.1. Policies against signing oracles

A **signing oracle** occurs when an attacker can cause a service or device to sign bytes of their choosing without sufficiently strong checks. The private key may not be exportable, yet forged signatures can still be accepted by other systems.

Effective control layers:

1. **Authenticate caller:** use workload identity, mTLS, or another mechanism fit for the environment.
2. **Least privilege:** grant `Sign` per key ID, tenant, purpose, and environment; avoid carelessly granting `ManagePolicy`/`DeleteKey`/`ExportKey`.
3. **Business approval:** sign only documents meeting workflow rules, e.g., invoices in `APPROVED` status.
4. **Algorithm allowlist:** verify allowed algorithms, message formats, and matching key types; disallow client-driven downgrades.
5. **Canonicalization:** the server builds signable bytes from validated data or accepts only documents in an approved format.
6. **Replay/idempotency control:** decide whether re-signing the same request is allowed; avoid issuing multiple valid documents for one event.
7. **Rate limits, quotas, anomaly detection:** spot unusual signing volumes, new accounts, or out-of-context key usage.
8. **Separation of duties:** policy administrators and authorized signers do not automatically hold each other's full permissions.

**Non-exportable keys** solve only part of the problem. If an account authorized to call **`Sign`** is compromised, valid signatures can still be created inside the HSM.

### 8.2. `Sign(message)` or `Sign(digest)`?

Some KMS APIs take raw messages, some take **precomputed digests**, and some distinguish via input type. Applications must honor the exact contract:

| API | What the application must do | Risk if confused |
|---|---|---|
| **`Sign(message)`** | Supply exact message bytes within API limits | Hashing beforehand and signing the digest as a message can break protocol |
| **`Sign(digest)`** | Compute hash using exact required algorithm/format | Sending raw message or wrong-length digest causes failure or wrong signing |
| **`Sign` with Ed25519** | Use message handling/variant supported by provider | Never assume Ed25519 prehash works like ECDSA/RSA-PSS |

The signing contract includes input data length, key type, algorithm variant, signature encoding, public-key retrieval, version, and audit. Never guess from another vendor's API naming.

### 8.3. Digital signature audit logs

Audit logs should answer: **who requested it**, **what data type was signed**, **in which tenant**, **which key version**, **for what purpose**, **at what time**, **approved by which policy**, and **with what outcome**. Never write raw private keys, confidential documents, or access tokens into logs.

If you need to identify the exact document without storing its contents, you may log a **digest/fingerprint of the signed structure** per policy. However, digests of low-entropy data can reveal content via dictionary attacks; assess sensitivity before logging.

## 9. Managing the signing key lifecycle

~~~mermaid
flowchart TD
    A["Generate signing key with vetted CSPRNG/provider"] --> B["Attach owner, keyId, version, SIGN_VERIFY purpose"]
    B --> C["Keep private key in KMS/HSM/protected store"]
    C --> D["Distribute public key via trusted source"]
    D --> E["Enable Sign; restrict via IAM and policy"]
    E --> F["Monitor audits, expiration, and incidents"]
    F --> G["Create new key version and publish new public key"]
    G --> H["Shift new signatures to new private key"]
    H --> I["Stop Sign with old key; manage historical Verify"]
    I --> J["Revoke/disable/destroy per policy"]
~~~

| Stage | Recommended action | Common mistake |
|---|---|---|
| **Key generation** | CSPRNG, proper algorithm/size/curve; defined key purpose | Generating keys from passwords/timestamps or reusing decryption keys |
| **Provisioning** | Attach tenant/owner, key ID/version, and specific `Sign` rights | Sharing one private key across all services and environments |
| **Storage** | Non-exportable if suitable; backups, access policies, config protection | Unencrypted PEM private key in Git/CI/container images |
| **Signing** | Authenticate caller, policy, and bytes; per-request audit | Signing arbitrary bytes sent by clients |
| **Rotation** | Publish new public key, shift signing traffic to new version | Changing key alias without notifying verifiers |
| **Retirement** | Block new signing with old key; keep historical verify capability if needed | Deleting old public key, breaking old document checks |
| **Revocation/incident response** | Disable key, address certificate trust/revocation, scope signatures | Thinking key rotation alone invalidates mis-issued signatures |
| **Destruction** | Approve, verify legal/retention needs, handle backups | Destroying material while workflows still need it |

### 9.1. Old private keys and old public keys have different lifecycles

After transitioning **`sign-v3 → sign-v4`**, the system should stop calling `Sign` with v3 once retired, yet documents signed under v3 may still need **public key v3** for `Verify`. **Destroying private key v3 does not mathematically invalidate public key v3** and does not turn a v3 signature into a v4 signature.

Conversely, if private key v3 is compromised, distinguish **signatures prior to the suspected leak** from **potentially unauthorized signatures**. Trusting historical signatures depends on policy, signing-time evidence, certificate chains, revocation status, and business rules; mathematical verification alone does not settle everything.

### 9.2. Certificate revocation differs from disabling a KMS key

- **Disable key in KMS/HSM:** restricts `Sign` operations within that key management environment.
- **Certificate revocation:** notifies a PKI system of a trust status change for a certificate via an appropriate mechanism (such as CRL/OCSP).
- **Deleting a public key from JWKS:** can prevent recipients from verifying still-valid tokens; cached keys do not vanish automatically.

When a private key is suspected of compromise, **stop risky signing, replace the key, update public key/certificate sources, assess affected data and signatures, and handle permissions and backup copies**, while preserving evidence for investigation.

### 9.3. Long-term validation

Documents requiring verification for many years may require supplementary data such as **certificate chains, revocation status at the relevant time, trusted timestamps, and algorithm info** per domain standards/policies. Storing only **signature + public key** may fall short for long-term validation or legal compliance.

Never use **signing server clock time** or a client-supplied **`signedAt`** field as third-party trusted time evidence. If a **trusted timestamp** is needed, use the appropriate timestamping workflow and authority service with trust-source controls and auditing.

## 10. Signature generation in real-world scenarios

### 10.1. Issuing JWT/JWS

**Auth Service** signs tokens with a private key (e.g., EdDSA, RS256/PS256, ES256 per policy), while **API Gateway** verifies signatures using a trusted public key. **`kid`** in the header is a key-selection reference within the trusted set, not an independent key supply source.

Verification must validate **`iss`, `aud`, `exp`, `nbf`** and required claims while constraining allowed algorithms. A JWS-signed JWT **does not automatically encrypt the payload**; choose JWE or another encryption solution if confidentiality is needed.

During rotation, Auth Service must coordinate publishing the new public key and switching the signing key, maintaining a reasonable overlap for verifiers to handle older tokens. If the old key leaks, the decision to keep accepting v3 tokens must rest on risk assessment, not merely cache TTL.

### 10.2. Signing electronic invoices/records

The signing service validates **`APPROVED`** status, approver, tenant, and document type before calling `Sign`. The document must have **finalized byte formatting**; if signing a reference digest, verify the digest binds to the intended document.

The record retains **signature, algorithm, key/certificate reference, version, and supplementary evidence** if long-term retention is required. Legal conditions for electronic/digital signatures depend on sector and jurisdiction; a cryptographically valid signature does not automatically satisfy every legal requirement.

### 10.3. Software/firmware signing

The publisher signs the **artifact or manifest** with a private signing key. Installers/devices verify against a pinned public key or trust chain before accepting. **A SHA-256 digest published next to the artifact from the same compromised server** is no substitute for a release signature.

For firmware, you must also enforce **version downgrade/rollback protection**, key revocation, and recovery capability if the update key leaks. A validly signed yet older vulnerable firmware version remains dangerous without anti-rollback policy.

## 11. Threat model: Mistakes that render digital signatures meaningless

| Design flaw | Consequence | Mitigation |
|---|---|---|
| **Private key in Git, CI logs, or images** | Attackers generate valid signatures themselves | Never commit/log material, use KMS/HSM, rotate on leak |
| **Overly broad `Sign` permission** | Compromised account forges signatures via KMS/HSM | Least privilege, policy by tenant/purpose, business approval |
| **Fetching public key from untrusted request** | Verifies using attacker's key | PKI/trust store, allowlist issuers and key endpoints |
| **Signing a different JSON than what recipient verifies** | Signature fails or validates wrong data | Specify raw bytes/canonicalization and version |
| **Not binding purpose, issuer, amount, tenant** | Signature reused in another context | Domain separation, sign all security-critical fields |
| **Repeated/predictable ECDSA nonce `k`** | Can expose the private signing key | Standard provider, secure nonce, testing and monitoring |
| **Mismatched RSA-PSS MGF/salt** | Fails verification or uses wrong config | Explicit algorithm parameters and interoperability tests |
| **Calling `Hash(message)` a signature** | Anyone can fabricate "proof" | Sign with private key, verify with trusted public key |
| **Skipping `alg`/`kid`/purpose checks** | Algorithm confusion and wrong key selection | Allowlist, validate key type, issuer, purpose, version |
| **No anti-replay** | Valid signed command replayed to execute again | Message ID, expiry/sequence, idempotency and policy |
| **Ignoring certificate chain/revocation policy** | Trusts keys no longer approved | Validate trust path, status, and appropriate timestamps |
| **Deleting historical public keys without a plan** | Unable to verify old signatures | Retain verification material per retention rules |
| **Audit logs contain secrets or sensitive docs** | Leaks private data/credentials | Log sufficient metadata, redact, and control log access |
| **Confusing signature with encryption** | Signed content remains readable | Encrypt payload with AEAD/envelope when confidentiality needed |

## 12. Checklist for deploying a digital signature generation service

1. **Purpose:** Is the private key used strictly for **`SIGN`**, never reused as a decryption/unwrap key?
2. **Key generation:** Are the algorithm, curve/key size, and CSPRNG/provider appropriate?
3. **Key storage:** Where does the key reside; is it exportable; what are the backup/restore and memory protection policies?
4. **Public-key trust:** Where do verifiers obtain the public key; how is it bound to issuer, owner, and purpose?
5. **Message format:** Is `bytesToSign` precisely defined/canonicalized with domain and schema version?
6. **Policy:** Are caller, tenant, document state, amount, purpose, key state, and `Sign` rights checked before signing?
7. **Algorithm contract:** Are Ed25519/ECDSA/RSA-PSS configured accurately for message/digest input, hash, MGF, salt, and signature encoding?
8. **Signature package:** Are key ID/version, algorithm, and required verification info attached? Is metadata protected per protocol?
9. **Replay:** Do sensitive commands carry request ID/timestamp/expiry/sequence and duplicate checks?
10. **Rotation:** Is there a way to publish new public keys and verify historical signatures/tokens once the new signing key activates?
11. **Incident response:** If the private key or `Sign` permission is compromised, can you disable, rotate, revoke certificates, scope signatures, and inspect audits?
12. **Long-term validation:** Do long-retention documents require appropriate timestamps, certificates, and revocation evidence?

### Self-check questions

**Q1.** A service only needs to `Verify` invoice signatures. Does it need the private key?

**Answer:** **No.** It needs the message bytes, signature, and trusted public key along with algorithm parameters.

**Q2.** Does a valid signature over JSON prove the legitimate sender agreed to the entire transaction?

**Answer:** **Not yet.** You must validate the public key source, `Sign` authority, approval workflow, and ensure all critical business fields lie inside the signed message.

**Q3.** Why shouldn't you write **`SHA256(secret || message)`** instead of `Sign`?

**Answer:** That is neither an asymmetric signature scheme nor a standardized HMAC replacement. Digital signatures require `Sign`/`Verify` algorithms with private/public keys.

**Q4.** Should Ed25519 and RSA-PSS always receive a SHA-256 digest input from the application?

**Answer:** **No.** Follow the exact variant and API. Standard Ed25519 takes the message and hashes internally; RSA-PSS via KMS may accept message or digest depending on contract.

**Q5.** If a private signing key sits in a non-exportable HSM, can an attacker who compromises an account with `Sign` access still create signatures?

**Answer:** **Yes.** Key usage permissions are a separate attack surface; IAM, document policies, quotas, and auditing are required.

**Q6.** After rotating from `sign-v2` to `sign-v3`, can public key v2 be deleted immediately?

**Answer:** **Not by default.** Documents/tokens signed with v2 may still need `Verify`; follow retention policies, expirations, and key states.

**Q7.** Can an old signature with valid bytes and public key always be used to re-execute a wire transfer request?

**Answer:** **No.** `Verify` checks only the signature; the application must still check expiry, request ID, sequence number, permissions, and idempotency to block replay.

**Key takeaway:** **Signature generation** is the process of creating cryptographic evidence using a **private signing key over precisely defined bytes**, not hashing or encryption. Practical security requires **authenticating and authorizing signing requests, right algorithms, public-key trust, key management in KMS/HSM, auditing, and rotation/revocation lifecycles**; a mathematically valid signature alone cannot guarantee a secure business operation.
