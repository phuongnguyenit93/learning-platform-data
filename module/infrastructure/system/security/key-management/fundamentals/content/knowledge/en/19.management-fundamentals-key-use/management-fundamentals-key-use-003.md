# Signing key used only to sign — Constraining digital signing key purpose

## 1. Why should a signing key only be used to sign?

A **signing key** is a key provisioned to perform **digital signatures**, allowing recipients to verify that a message has not been altered and that the signature was produced by an entity authorized to use the corresponding signing key. In asymmetric cryptography, one must clearly distinguish the **private signing key**—the secret used to generate signatures—from the **public verification key**—which is public yet must come from a trusted source, used to verify signatures.

The principle **"signing key used only to sign"** means: **a private key issued for digital signatures must be restricted to the Sign operation of the approved algorithm and protocol**, never reusing that material as a decryption key, key-agreement secret, DEK-wrapping key, HMAC secret, or data encryption key. The corresponding public key is used for **Verify**, not as a "secret" to replay signing operations.

For example, a **Billing Service** uses **Ed25519** to sign invoice events sent to a partner. The private signing key resides in an HSM; the service is permitted to **Sign** after checking business permissions. The partner retrieves the public verification key from PKI or an authenticated registry and invokes **Verify**. There is no reason for the Billing Service to use that private key as a database DEK, or ask the HSM to **Decrypt** with the same key.

In the **SECURITY_KEY_MANAGEMENT_FUNDAMENTALS** module, this lesson belongs to the **Key use** chapter and connects directly to the lifecycle **generation → provisioning → storage → usage → rotation → revocation → destruction**. Proper key usage is not just an algorithm property; it must be reflected in **key inventory, API design, IAM/KMS/HSM policies, certificates/JWKS, auditing, incident response, and historical data**.

> **Architectural principle:** **One key — one defined cryptographic purpose; one operation — one distinct permission; one trust boundary — one verification method.** A private signing key should be **non-exportable** when the risk model requires it, though non-exportability does not replace authorization over what is signed.

### 1.1. Signing is not encryption

| Primitive | Purpose | What is the secret used for? | What is the public part used for? |
| --- | --- | --- | --- |
| **Digital signature** | Authenticates origin/integrity per trust policy | Private signing key creates signature | Public verification key verifies |
| **Public-key encryption** | Keeps a message or key confidential for a recipient | Private decryption key decrypts | Public encryption key encrypts |
| **Key agreement** | Establishes a shared secret between parties | Private DH/ECDH key contributes to agreement | Public DH/ECDH key exchanged per protocol |
| **MAC/HMAC** | Authenticates data among parties sharing a secret | Same MAC secret generates and verifies tags | **No public verification key** |
| **Symmetric AEAD** | Encrypts and authenticates payload | AES/AEAD DEK encrypts and decrypts | No public key |

A digital signature is **signature bytes**, not "ciphertext to be decrypted with the public key." Conversely, **RSA-OAEP ciphertext** is confidential data for the recipient and cannot act as a valid signature.

### 1.2. Who does "sign-only" apply to?

- **Private signing key:** performs only **Sign** under its issued purpose and algorithm; no export, raw reuse, or other operations.
- **Public verification key:** permitted to **Verify** within the exact **issuer/tenant/application/purpose and trust window**; never treat an arbitrary public key as approved.
- **KMS/HSM administrator:** authorized to administer per duties, not implicitly permitted to sign on behalf of applications or export key material.
- **Application/workload:** may invoke Sign only after completing **caller authentication, data authorization, and key-status checks**.
- **Verifier/relying party:** verifies signatures using keys from a **trusted source**, then separately checks payload contents, validity period, and business permissions.

## 2. Separating Sign, Verify, Encrypt, Decrypt, and DeriveKey

A system typically hosts multiple key types side by side; a filename like "private.key" or an algorithm name like "RSA" **is not enough to determine usage**.

### 2.1. Distinguishing key usage from key algorithm

| Key type / algorithm | Intended operations by design | Operations not to combine merely because a library supports them |
| --- | --- | --- |
| **Ed25519 private/public pair** | Private **Sign**, public **Verify** | Do not use as X25519/ECDH, AES/HMAC, or RSA-OAEP |
| **ECDSA P-256/P-384 pair** | Private **Sign**, public **Verify** | Do not reuse the same EC private scalar for ECDH if key purpose is signing |
| **RSA-PSS signing pair** | Private **Sign**, public **Verify** with proper PSS parameters | Do not use the same RSA private key as an RSA-OAEP decryption key |
| **RSA-OAEP encryption pair** | Public **Encrypt/Wrap**, private **Decrypt/Unwrap** | Do not use the private decryption key to Sign |
| **ECDH/X25519 pair** | **Key agreement** within an authenticated protocol | Do not use for Ed25519/ECDSA signing or directly as payload encryption keys |
| **AES DEK / AES KEK** | **AEAD Encrypt/Decrypt** or **Wrap/Unwrap** per key purpose | Do not treat as a private signing key |
| **HMAC key** | **MAC generation/verification** | Do not publish as a public verification key or treat as a private signing key |

**Notable detail about RSA:** An RSA key pair has mathematical structure related to both signature and encryption families. A provider might permit using RSA material across multiple mechanisms if unconstrained. **That does not mean an application may reuse the same RSA key for both RSA-PSS and RSA-OAEP.** Provision **two separate key pairs** and lock down operations via policy, HSM attributes, or key services.

### 2.2. Domain separation does not replace key separation

Even when two messages both use digital signatures, the application must bind **purpose**. For instance, a private key signing **JWT access tokens** should not implicitly sign **money-transfer orders**.

Apply all of:

1. **Key separation:** separate signing keys for JWTs, invoices, release artifacts, webhooks, or other risk domains.
2. **Context/domain separation:** signed content must include or bind **message type, issuer, audience, schema version, and business domain** in an unambiguous encoding.
3. **Authorization:** only authorized issuers/workloads or users may generate the corresponding signature type.

Prepending "invoice:" to a message **does not turn an overly privileged single key into a secure architecture**. Key separation and domain separation mitigate different risks and usually work together.

### 2.3. Distinguishing key usage from credentials/identity

A private key can be associated with:

- An **X.509 certificate** carrying the public key and identity.
- A **Key resource ID** in KMS/HSM.
- A **JWK/JWKS key ID** helping verifiers pick the public key.
- A **workload principal** permitted to call the Sign API.

Such metadata **is not the private key itself**. A certificate with a valid KeyUsage field cannot stop someone holding the raw RSA private key from using it in another library; protect **both key material and execution APIs**.

## 3. Threat model of signing key misuse

Restricting key usage reduces **blast radius**, avoids unanalyzed primitive combinations, and narrows permission abuse opportunities.

| Scenario | Risk | Control |
| --- | --- | --- |
| **RSA key both Signs and Decrypts** | Different protocols expose distinct oracles/formats, raising cross-protocol risk and complicating rotation | Separate key pairs, restrict Sign and Decrypt per resource |
| **Ed25519 key used as X25519 seed** | Cross-protocol secret reuse breaks security/ownership assumptions | Generate Ed25519 and X25519 independently; never convert secrets manually |
| **Single key signs both JWTs and payments** | Valid signatures misinterpreted across domains, or Sign service becomes an oracle | Separate keys, context binding, content authorization |
| **Signing workload compromised** | Attacker produces forged signatures even with private key in HSM | IAM, signing authorization, rate/operation audit, containment |
| **Raw private key exported** | Attacker signs outside KMS/HSM, bypassing IAM | Non-exportable where required, protect backups/logs, rotate/revoke |
| **Verifier trusts request-supplied public key** | Attacker supplies own public key and signs arbitrarily | Trusted issuer/PKI/JWKS and algorithm allowlist |
| **Only verifying signature, skipping claims** | Data signed validly yet unauthorized or wrong audience | Authorization and semantic validation after Verify |
| **Mixing HMAC and asymmetric keys** | Key confusion, treating public key as MAC secret in buggy verifiers | Separate JWT algorithm families, fixed alg policy, and key types |
| **Signing key destroyed too soon** | Loss of signing path; may lose needed verification evidence depending on design | Rotation runbook, retain public verification evidence per retention |

### 3.1. Cross-protocol misuse

A private key reused across multiple primitives can become a **target across multiple oracles**. Even if RSA-PSS and RSA-OAEP are individually configured to standard, sharing the raw private RSA key:

- Violates **key-purpose separation** once policy mandates it.
- Complicates permissions and monitoring: which app has Sign, which has Decrypt?
- Means a private key compromise affects **both signatures and encrypted secrets**.
- Means rotating one function can break the other.
- Makes proving system-wide protocol assumptions difficult.

**Do not wait for a specific cross-protocol exploit before banning signing key reuse.** It is a verifiable preventative rule at the key policy layer.

### 3.2. Signing oracle: private key safe in HSM, yet signing is unsafe

An HSM with a non-exportable private key prevents or restricts **raw key extraction** per device assurances. However, if an attacker compromises a workload authorized to Sign, they can submit arbitrary forged messages for the HSM to sign.

Therefore, enforce:

1. **Request authentication** via a trusted identity.
2. **Authorization checks** by user, tenant, resource, and document type.
3. **Signing content validation** against schema and business invariants.
4. **Blocking uncanonicalized or oversized inputs**.
5. **Restricting Sign permission** by key ID, environment, and purpose.
6. **Auditing** principal, key version, operation, outcome, and appropriate message digest/correlation ID.
7. **Monitoring anomalies** such as sudden signing spikes or unapproved signers.

**A successful Sign operation only proves a key signed those exact bytes.** It does not prove the requester had authority to approve a funds transfer, that an invoice is legitimate, or that claims inside the payload are true.

### 3.3. When a private signing key has been exposed

If a raw private key leaks, an attacker can generate signatures outside the HSM. **Revoking an IAM grant does not erase the bytes they hold.** You must:

- Halt new Signing with the old key.
- Generate a new signing key inside a trusted boundary.
- Distribute the new public verification key and revocation status of the old key.
- Investigate tokens, documents, or events signed during the exposure window.
- Apply policies for historical signature verification, trusted timestamps, retention, and residual risk.

Destroying the private key in KMS only removes KMS's ability to use it; **it does not delete copies extracted by an attacker**.

## 4. Designing signing key purpose before creating the key

A **key design record** should specify:

| Field | Example | Why needed? |
| --- | --- | --- |
| **keyId / version** | billing-signer-prod-v3 | Select and audit exact key material |
| **keyType / algorithm** | asymmetric / Ed25519 | Prevent confusion with RSA-OAEP/ECDH/HMAC |
| **purpose** | sign-invoice-event | Block use for JWTs or other commands |
| **allowedPrivateOperations** | [Sign] | Restrict at key service/HSM where supported |
| **allowedPublicOperations** | [Verify] | Verifiers use exact public key only |
| **owner / environment / tenant** | billing / production / tenant-a | Isolate scope and accountability |
| **storage boundary** | managed HSM, non-exportable | Define where private material lives |
| **issuer / trust source** | billing trusted key registry | Public keys must be authenticated |
| **algorithm parameters** | Ed25519 or RSA-PSS SHA-256/MGF1-SHA256/salt32 | Both Sign and Verify share one profile |
| **activation / retirement** | Timestamps and key state | Rotation, Verify, and cache control |
| **rotation / incident policy** | signing-rotation-v2 | Plan ready for key compromise |
| **audit owner / data retention** | billing security on-call / signed records policy | Traceability and historical verification |

### 4.1. Sample key usage policy

~~~yaml
# Internal policy example; not a standard API YAML for any specific KMS.
keyId: billing-sign-prod-v3
version: 3
owner: billing-platform
environment: production
type: asymmetric-signing
algorithm: Ed25519
purpose: sign-invoice-event
privateKeyStorage: managed-hsm
privateKeyExportAllowed: false
allowedPrivateOperations: [Sign]
allowedPublicOperations: [Verify]
allowedWorkloads:
  - billing-sign-service
messagePolicy:
  schema: invoice-event-v2
  requireAuthorizedTenant: true
  requireCanonicalEncoding: true
  maxMessageBytes: 65536
lifecycle:
  state: ACTIVE
  rotationPolicy: billing-sign-key-rotation
  emergencyRevokeEnabled: true
audit:
  recordKeyIdVersionPrincipalResult: true
  prohibitPrivateKeyAndPlaintextLogs: true
~~~

**Critical condition:** fields like `allowedPrivateOperations`, `privateKeyExportAllowed`, and `maxMessageBytes` are **policy requirements**, not proof that the real hardware enforces them. Map them to **KMS/HSM key attributes, IAM policies, code validation, API gateway controls, and tests**.

### 4.2. "Sign-only" must also restrict what data may be signed

A private key restricted to the Sign operation can still be misused against **business purpose**:

- An invoice-signing service allowing signing of **arbitrary JSON payloads**.
- A JWT signer accepting any caller-specified `audience`, `issuer`, or `subject`.
- A certificate-issuing service signing a CSR without proving identity.
- A release-signing service signing hashes of artifacts lacking build/provenance verification.

Hence, **cryptographic key usage** and **application-layer data/message authorization** must be checked independently.

## 5. Enforcing Sign-only limits with KMS/HSM and IAM

**Do not rely solely on a source-code comment** claiming a private key is for signing only. Strong designs use **defense in depth**:

~~~mermaid
flowchart TD
    AO["Application owner + Security<br/>Key purpose and policy"] --> INV["Key inventory<br/>Sign-only, key ID/version, owner"]
    INV --> ID["Workload identity and IAM<br/>Permit Sign on exact key only"]
    ID --> API["Signing service<br/>AuthN, AuthZ, schema, canonical bytes"]
    API --> HSM["KMS/HSM<br/>Non-exportable private signing key<br/>Sign allowed; Decrypt/Derive/Export blocked"]
    HSM --> SIG["Signature + key ID/version"]
    SIG --> V["Verifier<br/>Trusted public key + Verify + policy"]
    API --> AUDIT["Audit<br/>Principal, purpose, key, result"]
    HSM --> AUDIT
    V --> AUDIT
~~~

### 5.1. Key attributes / operation permissions

Some KMS/HSM platforms define **algorithm family**, **key usage**, or **operations** at key creation. Conceptual examples:

| Control tier | What to configure | What to test |
| --- | --- | --- |
| **KMS asymmetric signing key** | Key resource in sign/verify family; approved algorithm | No Decrypt/Unwrap/Derive API works on the same key |
| **HSM / PKCS#11 object** | `CKA_SIGN=true`, `CKA_DECRYPT=false`, `CKA_DERIVE=false`; forbid export as needed | Attempting wrong operation fails with recorded evidence |
| **IAM grant/role** | Workload may only Sign the specific key in its environment/purpose | Denied CreateKey, DeleteKey, Export, ChangePolicy |
| **Signing API** | Accepts only requests with proper authz, schema, and context | Raw arbitrary bytes and disallowed message types blocked |
| **Verifier** | Verifies only with trusted public keys and exact algorithm/purpose | Rejects self-declared keys or algorithm downgrades |
| **Audit** | Logs key ID, operation, actor, request outcome, and change ID | Can detect anomalous Sign without exposing secrets |

**PKCS#11 example illustrates attributes conceptually:** object creation syntax, attribute mutability, and backup mechanics vary by token/HSM/provider. Beyond `CKA_SIGN`, you may need **`CKA_SENSITIVE`, `CKA_EXTRACTABLE=false`**, key type, and permitted `CKM_...` mechanisms per policy. Never treat calling an attribute setter in Java as proof the HSM actually blocked every usage path.

### 5.2. Sign-only operation is insufficient if the HSM supports multiple signing algorithms

An RSA private key might execute **RSA-PSS** or other signature mechanisms depending on the provider. Even when a key is limited to `Sign`, the application should **pin the algorithm, hash, padding, salt length, MGF1, and encoding** per an approved profile.

For **Ed25519**, the algorithm is clearer, yet you still must enforce **message domain, key ID, issuer, signing context, and business policy**. Never assume an Ed25519 key works as an X25519 key.

### 5.3. Non-exportable reduces material leakage, not forged signatures

A **non-exportable** private signing key helps because applications do not need and usually cannot retrieve raw private bytes through normal APIs. Still:

- A compromised workload **can still call Sign** while IAM allows it.
- Administrators can alter policies or grant improper access if separation of duties is lacking.
- If a key was **generated outside the HSM and imported**, an external private key copy existed previously; toggling non-exportable later cannot erase that history.
- HSM key backups/replication follow their own mechanisms; never deduce from a non-exportable label that no managed copy exists elsewhere.

Restrict **who can Sign**, **what can be signed**, **which key and algorithm**, **how many operations**, and **when operations are allowed**.

### 5.4. Never grant Sign permissions to verifiers

A microservice that only needs to validate JWTs or invoices needs only the **public verification key** and local **Verify** capability. There is no reason to give it **Sign/Export** in KMS or let it download the private signing key.

If multiple services must Sign different message types, usually either:

1. Provision **separate signing keys** per domain or service, or
2. Authorize a **centralized signing service** that enforces content and tenant checks.

Choose between them based on blast radius, policy, latency, and auditability. Never share one organization-wide signing key resource with broad Sign permissions just to save provisioning effort.

## 6. X.509 certificates: KeyUsage and Extended Key Usage

In PKI, an **X.509 certificate** binds a public key to a subject and CA-attested constraints. Key extensions include:

| Field | General meaning | When relevant? |
| --- | --- | --- |
| **KeyUsage: digitalSignature** | Public key is intended to verify compatible digital signatures | TLS handshake signatures, message authentication per policy |
| **KeyUsage: contentCommitment** (formerly nonRepudiation) | Indicates signature purpose tied to content commitment | Certain document/transaction signing regimes with specific rules |
| **KeyUsage: keyEncipherment** | Used for key transport under an issued public-key scheme | Key-encrypting cryptography, commonly seen in legacy TLS |
| **KeyUsage: dataEncipherment** | Indicates data encryption intent per profile | Not a default substitute for digitalSignature |
| **KeyUsage: keyAgreement** | Indicates use for key agreement | ECDH/agreement schemes per suitable certificates |
| **Extended Key Usage (EKU)** | Restricts usage contexts such as serverAuth, clientAuth, codeSigning | Required by certificate profile/protocol |

**There is no universal EKU for arbitrary application signatures.** A certificate carrying only `serverAuth` does not automatically become valid for invoice signing. For TLS, mTLS, or code signing, check the **context-appropriate certificate profile** and KeyUsage/EKU per protocol.

### 6.1. KeyUsage field is not an HSM permission

A CA can issue a certificate with **digitalSignature** while the RSA private key sits as a raw key file that a library could use for decryption if it accesses those bytes.

Thus two layers are needed:

- **Trust/verifier layer:** validates certificate chain, identity, KeyUsage/EKU, validity, and revocation status where required.
- **Private key custody layer:** HSM/key provider/IAM allows only Sign under approved algorithms, forbidding Export/Decrypt/Derive where inappropriate.

Concluding "the private key cannot Decrypt" merely from inspecting a certificate is a boundary error.

### 6.2. Verify trust before Verify

A public key can be encoded as **SubjectPublicKeyInfo**, an X.509 certificate, or a JWK. Successful parsing only proves valid encoding; verify:

1. **Trust source:** verified CA/trust anchor, issuer registry, or key enrollment.
2. **Identity:** which Subject/SAN/issuer/application truly owns the key?
3. **Purpose:** is this the key for verifying the current signature type, not another tenant's or service's key?
4. **Algorithm:** do key type, algorithm, parameters, and crypto policy match?
5. **Validity:** is the certificate/key version active or permitted for historical Verify?
6. **Trust state:** are revocation, trust epochs, and caches sufficiently up to date?

Never pick a public key solely by `kid` across all issuers. A `kid` value can collide across different issuers or environments.

## 7. JWK/JWKS: `use=sig`, `key_ops`, and algorithm policy

In JWT/JWS systems, public verification keys may be published via an issuer's **JSON Web Key Set (JWKS)**. A JWK contains purpose-describing fields such as:

~~~json
{
  "kty": "OKP",
  "crv": "Ed25519",
  "kid": "billing-sig-v3",
  "use": "sig",
  "key_ops": ["verify"],
  "alg": "EdDSA",
  "x": "<base64url-public-key-bytes>"
}
~~~

**This is a public JWK example with no private key `d`.** `use: "sig"` expresses signing/verification intent, while `key_ops: ["verify"]` describes operations for the distributed **public key**. Metadata fields **offer no security guarantee if the JWKS endpoint itself is untrusted**.

### 7.1. Public JWKs must not contain private signing material

A public JWKS for JWT verification **must never expose** private key members like `d` for OKP/EC/RSA (or corresponding RSA private components). Those belong to the private signing key and are not for public verifiers.

If a private key is accidentally published, changing JWK fields from `key_ops: ["sign"]` to `["verify"]` **does not revoke the exposed key**. Rotate the key and update all relying parties.

### 7.2. Algorithm confusion in JWT

A dangerous bug occurs when a verifier takes the algorithm from an unauthenticated token header and:

- Accepts `alg=none` when a signature is required.
- Uses an **RSA public key** as an **HMAC secret** on the HS256 branch in misconfigured libraries.
- Uses another issuer's public key simply because `kid` matches.
- Fetches a public key from a URL specified in an unauthenticated token (e.g., via an unallowlisted header).

Safe designs **pin allowable algorithms per issuer and key type**, reject switches between asymmetric and HMAC families, distrust arbitrary token-supplied key sources, and validate **issuer/audience/expiry/nbf/claims + authorization** per application.

### 7.3. Do not reuse a JWT signing key across all token types

An issuer may emit multiple token kinds: **access, ID, refresh, service-to-service assertions**. Do not assume all token kinds share one signing key, especially with differing **audiences, issuers, scopes, and lifetimes**.

Depending on the threat model, separate keys or enforce **type/domain-specific validation** so a token meant for endpoint A is never accepted by endpoint B. A valid signature is necessary to trust origin, **not the complete token-acceptance policy**.

## 8. Data being signed: canonicalization, schema, and domain separation

The signing service must know **the exact bytes being signed** and **their business meaning**.

### 8.1. Avoid signing ambiguous concatenated strings

Consider two field pairs:

~~~text
tenant="ab", invoice="c"
tenant="a",  invoice="bc"
~~~

If the app signs **`tenant + invoice`**, both yield identical bytes `abc`. A verifier may parse them differently despite a valid signature.

Solution: use **canonical encoding** with explicit **schema version, field names or lengths, content type, and purpose**. Use binary length-prefixing, specified canonical JSON, or standardized formats with test vectors. Both signer and verifier must operate on **identical bytes**, never signing an object and letting the other side serialize ad hoc.

### 8.2. Domain-bound content template

~~~text
domain = "com.example.billing.invoice-signature.v2"
issuer = "billing-prod"
audience = "partner-accounts"
tenantId = "tenant-a"
invoiceId = "inv-42"
schemaVersion = 2
issuedAt = 2026-11-28T00:00:00Z
payloadHash = SHA-256(canonical_invoice_bytes)
~~~

This is an **illustrative template**, without a formal encoding yet. In real systems, fields must be encoded under an unambiguous **canonical** specification and included inside the signed range. If the signature covers only `payloadHash` while excluding `issuer`, `audience`, `tenant`, or `purpose`, an attacker may try reattaching the same signature to a different context.

### 8.3. Signatures do not conceal data

Digital signatures authenticate **content and origin under a trusted key**, yet **do not keep plaintext confidential**. An invoice holding PII still requires **TLS/AEAD/envelope encryption and access controls**. Never "reuse" the private signing key to encrypt that data; if confidentiality is needed, use a separate **DEK/KEK or recipient encryption key**.

### 8.4. Protocol-layer anti-replay

An attacker can resend **the exact same message and completely valid signature**. Signatures **do not stop replay on their own**. For monetary actions or sensitive commands, include:

- **Request ID/transaction ID** tracked for prior processing.
- **Timestamp and expiry window** checked by a capable verifier.
- **Sequence/version** when updating state.
- **Idempotency and business state validation**.
- **Recipient/audience/tenant/purpose** bound within signed bytes.

**Adding a timestamp without signing that timestamp field** fails to stop an attacker from changing the time.

## 9. Java 17: Ed25519 signing with Sign-only policy

This code illustrates **two control layers**:

1. **Cryptographic operation:** uses `Signature.getInstance("Ed25519")`, passing the private key strictly to `initSign` and the public key strictly to `initVerify`.
2. **Application authorization:** before Signing, validates **key state, purpose, environment, workload, and tenant**. Signed bytes are constructed server-side under a fixed encoding.

The code generates a private key in the JVM **solely for learning the API**. In production, where non-exportability is required, replace signing with a **KMS/HSM Sign API using a key handle/resource ID**, preserving the exact same authorization and schema checks.

~~~java
import java.nio.ByteBuffer;
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.KeyPair;
import java.security.KeyPairGenerator;
import java.security.PrivateKey;
import java.security.PublicKey;
import java.security.Signature;
import java.util.Set;

public final class SigningKeyOnlyDemo {
    private SigningKeyOnlyDemo() {}

    enum KeyState { PRE_ACTIVE, ACTIVE, RETIRED, REVOKED }

    record Workload(
            String principal,
            String environment,
            Set<String> authorizedTenants
    ) {}

    record SigningPolicy(
            String keyId,
            String environment,
            String purpose,
            KeyState state,
            Set<String> allowedSigningPrincipals
    ) {}

    record SignedInvoice(String keyId, byte[] signature) {}

    private static byte[] canonicalInvoiceBytes(
            String tenantId,
            String invoiceId,
            byte[] invoicePayload
    ) {
        // Educational encoding: marker "SIG1", length-prefixed fields.
        // Production needs bounds checks and a mutually agreed format.
        byte[] domain = "billing.invoice.v1"
                .getBytes(StandardCharsets.UTF_8);
        byte[] tenant = tenantId.getBytes(StandardCharsets.UTF_8);
        byte[] invoice = invoiceId.getBytes(StandardCharsets.UTF_8);

        return ByteBuffer.allocate(
                4 + 4 * 4 + domain.length + tenant.length
                        + invoice.length + invoicePayload.length)
                .putInt(0x53494731)
                .putInt(domain.length).put(domain)
                .putInt(tenant.length).put(tenant)
                .putInt(invoice.length).put(invoice)
                .putInt(invoicePayload.length).put(invoicePayload)
                .array();
    }

    static SignedInvoice signInvoice(
            Workload caller,
            SigningPolicy policy,
            String tenantId,
            String invoiceId,
            byte[] invoicePayload,
            PrivateKey privateSigningKey
    ) throws GeneralSecurityException {
        if (caller == null || policy == null ||
                tenantId == null || invoiceId == null ||
                invoicePayload == null || privateSigningKey == null ||
                policy.state() != KeyState.ACTIVE ||
                !"sign-invoice".equals(policy.purpose()) ||
                !"production".equals(policy.environment()) ||
                !policy.environment().equals(caller.environment()) ||
                caller.principal() == null ||
                policy.allowedSigningPrincipals() == null ||
                !policy.allowedSigningPrincipals().contains(caller.principal()) ||
                caller.authorizedTenants() == null ||
                !caller.authorizedTenants().contains(tenantId)) {
            throw new SecurityException("Signing policy denied");
        }

        byte[] toSign = canonicalInvoiceBytes(
                tenantId, invoiceId, invoicePayload);
        Signature signer = Signature.getInstance("Ed25519");
        signer.initSign(privateSigningKey);
        signer.update(toSign);
        return new SignedInvoice(policy.keyId(), signer.sign());
    }

    static boolean verifyInvoice(
            String expectedTenant,
            String expectedInvoice,
            byte[] expectedPayload,
            byte[] signatureBytes,
            PublicKey trustedVerificationKey
    ) throws GeneralSecurityException {
        byte[] toVerify = canonicalInvoiceBytes(
                expectedTenant, expectedInvoice, expectedPayload);
        Signature verifier = Signature.getInstance("Ed25519");
        verifier.initVerify(trustedVerificationKey);
        verifier.update(toVerify);
        return verifier.verify(signatureBytes);
    }

    public static void main(String[] args) throws Exception {
        KeyPair pair = KeyPairGenerator.getInstance("Ed25519")
                .generateKeyPair(); // DEMO: production prefers HSM per policy.

        Workload billing = new Workload(
                "billing-sign-prod", "production", Set.of("tenant-a"));
        SigningPolicy active = new SigningPolicy(
                "billing-sign-v3", "production",
                "sign-invoice", KeyState.ACTIVE,
                Set.of("billing-sign-prod"));

        byte[] invoice = "Invoice 42: amount=100"
                .getBytes(StandardCharsets.UTF_8);
        SignedInvoice signed = signInvoice(
                billing, active, "tenant-a", "inv-42",
                invoice, pair.getPrivate());

        System.out.println("Correct context: " +
                verifyInvoice("tenant-a", "inv-42", invoice,
                        signed.signature(), pair.getPublic()));
        System.out.println("Wrong tenant: " +
                verifyInvoice("tenant-b", "inv-42", invoice,
                        signed.signature(), pair.getPublic()));

        SigningPolicy revoked = new SigningPolicy(
                "billing-sign-v3", "production",
                "sign-invoice", KeyState.REVOKED,
                Set.of("billing-sign-prod"));
        try {
            signInvoice(
                    billing, revoked, "tenant-a", "inv-42",
                    invoice, pair.getPrivate());
            System.out.println("Unexpected success");
        } catch (SecurityException expected) {
            System.out.println("Revoked key cannot sign: true");
        }
    }
}
~~~

Expected output:

~~~text
Correct context: true
Wrong tenant: false
Revoked key cannot sign: true
~~~

### 9.1. Why doesn't the code invoke `Cipher` with the private signing key?

In this example, **Sign and Verify** are the two operations of a signature scheme. `Cipher` with RSA-OAEP/AES-GCM serves **encryption/decryption** and does not belong to an Ed25519 private signing key's operations.

**Do not test the Sign-only principle by trying to extract key bytes or wrap a private key into a SecretKeySpec.** Instead, enforce a **key policy** and test that inappropriate APIs are denied where the key is held.

### 9.2. Limitations of the example

1. **The Workload object must come from an authenticated source** like IAM/STS/mTLS context. If a client constructs `Workload("billing-sign-prod")`, every check becomes meaningless.
2. **An `authorizedTenants` list alone does not prove authority to sign a specific invoice.** Production must verify invoice ownership, approval status, requester, and business limits.
3. **Policy objects need integrity and freshness.** Races can occur between checking and HSM Sign; HSM/IAM should enforce state/purpose independently.
4. **Demo code signs with a raw private key inside the JVM.** For non-exportable HSM private keys, replace `PrivateKey` with a key handle and appropriate Sign API.
5. **Byte arrays inside records are not deeply immutable.** Production needs defensive copies, size-bounded parsers, and published canonical encodings.
6. **Ed25519 signature verification does not authenticate the public key.** `trustedVerificationKey` must come from PKI/trust registry matching the issuer/key version.
7. **Verify policy differs from Sign.** A RETIRED key may still Verify historical signatures per policy; do not blindly copy Sign's `ACTIVE` condition onto all Verify paths.
8. **There is no anti-replay** in the demo. If a signature authorizes execution, the receiver needs proper idempotency/request ID/expiry checks.
9. **No rate limiting or persistent auditing.** Those layers must be built around JCA operations.

### 9.3. Canonical signing and versioned schemas

In the code, fields are joined as **marker + length + bytes** to keep `"ab"+"c"` distinct from `"a"+"bc"`. Still, signing conditions and parsing must be **defined at the protocol level**: encoding, Unicode normalization (if needed), timezones, number types, field order, and schema version.

If a system signs JSON, choose a **canonical JSON profile** or standardized byte serialization; never serialize a Java object using arbitrary map ordering.

## 10. Java 17: RSA-PSS signing key with explicit parameters

RSA supports multiple operations and paddings; therefore, **an RSA key intended for signing must be locked to RSA-PSS** (or an approved signing profile) and **never shared for RSA-OAEP decryption**.

The following example generates an **RSA-3072 signing pair** and signs/verifies under **RSASSA-PSS, SHA-256, MGF1-SHA-256, 32-byte salt length**. Configuration is explicit to avoid relying on unclear provider defaults.

~~~java
import java.nio.charset.StandardCharsets;
import java.security.KeyPair;
import java.security.KeyPairGenerator;
import java.security.Signature;
import java.security.spec.MGF1ParameterSpec;
import java.security.spec.PSSParameterSpec;
import java.security.spec.RSAKeyGenParameterSpec;

public final class RsaPssSignOnlyDemo {
    private RsaPssSignOnlyDemo() {}

    static final PSSParameterSpec PSS_SHA256 =
            new PSSParameterSpec(
                    "SHA-256",
                    "MGF1",
                    MGF1ParameterSpec.SHA256,
                    32,
                    PSSParameterSpec.TRAILER_FIELD_BC);

    public static void main(String[] args) throws Exception {
        KeyPairGenerator generator =
                KeyPairGenerator.getInstance("RSA");
        generator.initialize(new RSAKeyGenParameterSpec(
                3072, RSAKeyGenParameterSpec.F4));
        KeyPair signingKeyPair = generator.generateKeyPair();

        byte[] canonicalDocument = "billing.invoice.v2|invoice=42"
                .getBytes(StandardCharsets.UTF_8);

        Signature signer = Signature.getInstance("RSASSA-PSS");
        signer.initSign(signingKeyPair.getPrivate());
        signer.setParameter(PSS_SHA256);
        signer.update(canonicalDocument);
        byte[] signature = signer.sign();

        Signature verifier = Signature.getInstance("RSASSA-PSS");
        verifier.initVerify(signingKeyPair.getPublic());
        verifier.setParameter(PSS_SHA256);
        verifier.update(canonicalDocument);
        System.out.println("PSS verifies: " +
                verifier.verify(signature));

        Signature tamperedVerifier =
                Signature.getInstance("RSASSA-PSS");
        tamperedVerifier.initVerify(signingKeyPair.getPublic());
        tamperedVerifier.setParameter(PSS_SHA256);
        tamperedVerifier.update(
                "billing.invoice.v2|invoice=43"
                        .getBytes(StandardCharsets.UTF_8));
        System.out.println("Tampered message verifies: " +
                tamperedVerifier.verify(signature));
    }
}
~~~

Result:

~~~text
PSS verifies: true
Tampered message verifies: false
~~~

### 10.1. An RSA signing key must not become an RSA decryption key

A system may contain:

~~~text
billing-rsa-pss-sign-v3     -> Sign/Verify document (RSA-PSS)
billing-rsa-oaep-decrypt-v4 -> Encrypt/Decrypt wrapped DEK (RSA-OAEP)
~~~

These two names must correspond to **two independent key pairs**, not two aliases pointing to **the same private RSA modulus/exponent**. If the backend supports distinct key usage attributes at the HSM/KMS, configure the purpose at key creation time.

### 10.2. Right algorithm alone is insufficient for business signatures

Working RSA-PSS Sign/Verify does not answer:

- Was the document approved by an authorized person before signing?
- Is the signed payload missing critical fields?
- Is the verifier using **the exact public key of the right issuer/purpose**?
- Is this signature still trusted today or as of a historical timestamp?
- Are trusted timestamps, countersignatures, audit trails, or legal records needed?

A mathematically valid digital signature **does not guarantee legal non-repudiation on its own**. Identity policies, private-key controls, approvals, and time evidence are essential components.

### 10.3. Security notes when using ECDSA

For **ECDSA**, signatures depend on an internal value often called **nonce `k`**. A randomness failure or reusing `k` across messages can expose the private signing key. Use a **vetted provider** and standard/protocol-compliant `k` generation; never roll your own signing implementation.

**Ed25519** features deterministic signing by scheme design and does not require applications to manage ECDSA nonces. However, that **never allows reusing an Ed25519 secret as an X25519 key**, nor protects against exporting the raw private key into an untrusted environment.

## 11. Signing keys in TLS, JWT, documents, and software supply chain

Even where digital signatures are used, **trust domains and signed payloads differ**. Therefore, "sign-only key" also means **never taking a private signing key issued for one domain to sign data for another domain**.

### 11.1. TLS 1.3: certificate private key signs the handshake, never encrypts traffic directly

In a TLS 1.3 handshake using certificate authentication, the private key bound to the server's certificate is typically used to **sign handshake authentication messages** per protocol. **Traffic encryption keys** come from the **key schedule** tied to key agreement and transcript, never from using the certificate's private signing key as an AES DEK.

~~~mermaid
sequenceDiagram
    participant C as TLS client
    participant S as TLS server
    participant K as HSM / private TLS signing key
    C->>S: ClientHello + key share
    S-->>C: ServerHello + key share
    Note over C,S: Handshake secret via TLS key schedule
    S-->>C: Server certificate chain
    S->>K: Sign CertificateVerify context
    K-->>S: Handshake signature
    S-->>C: CertificateVerify + Finished
    C->>C: Verify chain, hostname, KeyUsage/EKU, signature
    Note over C,S: Traffic AEAD keys from key schedule, not from private signing key
~~~

Three requirements follow:

1. TLS certificates/software must use **the right key pair and KeyUsage/EKU** for the handshake.
2. Never reuse a TLS private signing key to sign **invoices, JWTs, or release artifacts**.
3. When rotating TLS certificates/private keys, check **SSLContext reload, session/connection lifecycle, and client trust**; swapping keystore files is insufficient.

**Historical protocol exception:** Some older TLS versions/cipher suites used RSA key transport. Never extrapolate from that design to assume **TLS 1.3 also decrypts traffic using the RSA certificate key**. Distinguish protocol versions and key usage during upgrades.

### 11.2. JWT signing

In JWS/JWT, the signing key signs **the standard protected header and payload**, while verifiers use trusted public keys to validate signatures and claims.

Key safeguards:

- Private signing keys are reserved strictly for permitted **issuers and token classes**.
- Never let clients dictate `alg`, `kid`, `iss`, `aud`, or `scope` without server-side policy.
- Verifiers **pin allowed algorithms and issuer trust sources**; never treat `kid` as an arbitrary file path or URL.
- Beyond Verify, validate expiration, not-before, audience, token type, and revocation/session state if required.
- Never publish private signing keys via JWKS; expose **public verification keys** only.

### 11.3. Document and invoice signing

An invoice signing system must establish authority:

- **Drafting and submission:** the document creator is not implicitly authorized to sign.
- **Approval:** business conditions must hold true prior to signing.
- **Canonical bytes:** critical fields are covered under an unambiguous format.
- **Key usage:** invoice private signing keys may Sign only approved document types.
- **Verification:** partners fetch the exact public key/certificate and verify signature plus business rules.
- **Long-term evidence:** preserve signature, key/certificate metadata, timestamps, and revocation evidence when required by policy.

A signature does not verify **invoice accuracy**: a document with wrong amounts can still be validly signed if the control plane skips business checks.

### 11.4. Code signing and artifact attestation

A private signing key for **software releases/container artifacts** must not simultaneously sign JWTs. A valid release signature proves an artifact was signed by a trusted key, yet if the signing pipeline is compromised, attackers can sign malicious artifacts.

Therefore, require **build provenance, approved CI identities, protected branches/reviews, artifact-signing policy, and auditing**. A non-exportable HSM signing key prevents raw key extraction; it does not evaluate whether an artifact passed review.

## 12. Secure signing service architecture

A common architecture separates:

- **Business application:** authenticates the requester and establishes business data/intent.
- **Signing service:** enforces signing policies by purpose, key, schema, principal, tenant, and idempotency.
- **KMS/HSM:** holds the private signing key and executes Sign per permissions.
- **Verifier:** uses public keys from a registry/PKI/JWKS to verify and enforce business rules.
- **Audit/Key inventory:** tracks lifecycle, signers, key versions, states, and incidents.

~~~mermaid
flowchart TD
    REQ["User / service request"] --> AUTH["AuthN + business authorization<br/>tenant, document, action"]
    AUTH --> VALID["Signing service<br/>schema, purpose, canonical bytes, key status"]
    VALID --> POLICY["IAM + KMS policy<br/>principal allowed to Sign key ID"]
    POLICY --> HSM["KMS/HSM private signing key<br/>Sign only; no Export/Decrypt/Derive"]
    HSM --> RESULT["Signature + key version + manifest"]
    RESULT --> RECIPIENT["Relying party / verifier"]
    TRUST["Trusted PKI / JWKS / key registry"] --> RECIPIENT
    RECIPIENT --> VERIFY["Verify signature + issuer + purpose<br/>claims/business policy"]
    VALID --> AUDIT["Audit, alerts, key inventory"]
    HSM --> AUDIT
    VERIFY --> AUDIT
~~~

### 12.1. Business-oriented APIs, not arbitrary `byte[]` endpoints

An overly broad Sign API might look like:

~~~text
POST /sign
body = { "keyId": "...", "message": "arbitrary bytes" }
~~~

If an application principal holds Sign permission, an attacker compromising that principal can turn this endpoint into a **signing oracle** for any content. A safer API should:

- Accept a **business action type** and resource ID, not contextless raw bytes.
- Fetch data from a trusted source itself or verify schema/provenance.
- Derive **key ID/version and signing purpose** from policy instead of trusting arbitrary client-chosen keys.
- Verify **requester permissions** on the specific resource.
- Construct **canonical message bytes** internally.
- Enforce rate limits, expiry, and nonce/idempotency per protocol.
- Return **signature + authenticated metadata**, never raw private keys.

### 12.2. Sign message vs. sign digest?

KMS/HSM APIs vary:

| API style | How it works | Watchouts |
| --- | --- | --- |
| **Sign message** | Provider handles hashing/encoding/signing per scheme | Do not pre-hash and pass as raw message if the API hashes again |
| **Sign precomputed digest** | App hashes, provider signs digest under allowed algorithm | Verify `messageType=DIGEST`, hash algorithm, digest length, and scheme |
| **Streaming/local Signature API** | `Signature.update` then `sign` | Provider performs exact encoding/algorithm; key usage must be constrained |
| **Sign structured object** | Service builds canonical representation per schema before signing | Standardize fields and business permissions |

**Never confuse a payload digest with a private signing key.** An API saying "Sign a digest" still uses the private key to sign; the digest is just the scheme input. Double-hashing erroneously breaks interoperability or profile compliance, causing Verifiers to check different bytes.

For **Ed25519**, use the **standard Ed25519 API**; do not manually compute SHA-256(message) and call it Ed25519ph or standard Ed25519 signing. Ed25519, Ed25519ctx, and Ed25519ph have distinct rules and are not interchangeable.

### 12.3. Prevent confused deputy when signing on behalf of other services

If a Signing Service accesses multiple key IDs, a client may try asking it to sign with another tenant's key. Enforce **server-side routing**:

~~~text
principal billing-A -> purpose invoice -> tenant A -> approved signer A
principal billing-B -> purpose invoice -> tenant B -> approved signer B
principal report-X  -> purpose report  -> approved report signer
~~~

Never choose the signer solely from a `keyId` in an HTTP request. Key lookup must validate **principal, environment, tenant, purpose, key state, and key version**, along with content authorization.

### 12.4. Right-sized auditing

The signing service should log:

- Correlation/request ID, principal/role, tenant/operation, key ID/version.
- Algorithm and signing profile (a reference can avoid repeating parameters).
- Document type, content hash, or document reference per data policy.
- Policy decision, timestamp, Sign API result, error category, and incident reference.

**Never log raw private keys, HSM PINs, secret tokens, or sensitive document contents just to prove signing occurred.** Content hashes can also leak information via dictionary attacks on simple messages; apply appropriate log classification and retention.

## 13. Distributing and verifying public keys after signing

"Private signing key used only to Sign" implies **Verify needs no private key**. Thus, public keys can be distributed to many relying parties without multiplying secret copies.

### 13.1. Workflow for a new signing key

1. Generate the key pair within an **approved risk/trust boundary**.
2. Declare **purpose=sign-only**, algorithm, allowed operations, issuer, environment, and owner.
3. Keep the **private key** inside KMS/HSM/protected keystore; restrict Export/Decrypt/Derive.
4. Register the **public verification key** via PKI/JWKS/trusted registry.
5. Verifiers check **issuer, KeyUsage/EKU or JWK use/key_ops where applicable**, plus trust source.
6. Enable new signing only once relying parties can Verify per rollout plan.
7. Track key ID/version and timestamps, preparing for rotation/revocation.

### 13.2. Key ID is not proof of trust

`kid="sign-v3"` is selection metadata, not authentication of the key or issuer. If an attacker controls the JWKS source, they can publish their own public key under that same `kid`. Verifiers must **bind `kid` to a trusted issuer and policy version**, protect fetch/cache paths, and enforce allowed algorithms.

### 13.3. Retaining public verification evidence for historical signatures

If a private signing key is **destroyed** after its signing period ends, **the public verification key may still suffice mathematically to Verify signatures**, provided signature, message, and algorithm details remain stored. Yet whether a signature was valid at issuance still depends on **certificate chain, revocation evidence, timestamps, policy, compromise events, and legal factors**.

Therefore:

- Do not delete public trust/cert history simply because the private key was destroyed.
- Do not assume a key RETIRED from Sign requires rejecting all previously created signatures.
- When a key is COMPROMISED, apply policies distinguishing signatures before/after the compromise window using **trusted time evidence** when required.
- Never trust a self-reported `signedAt` field inside the payload as independent proof the signature predated compromise.

## 14. Lifecycle of a signing key: generation, provisioning, usage, rotation, revocation, and destruction

Key usage is a property that must be protected **across the entire lifecycle**. A signing key may be created correctly as `Sign-only`, only for a later IAM or backup change to break the boundary.

| Stage | What must be ensured | Appropriate evidence |
| --- | --- | --- |
| **Generation** | Trusted CSPRNG/HSM/provider, approved algorithm and signing key usage | Key creation approval, algorithm, key ID/version |
| **Provisioning** | Distribute **public key** to verifiers; private key via protected handle/Sign grant only | IAM policy, HSM attributes, trusted registry |
| **Storage** | Private material never exported/logged improperly; backup/DR controlled | Key inventory, HSM/keystore policy, secret scans |
| **Usage** | Sign only per purpose, schema, principal/tenant, and message authorization | KMS Sign logs, business approvals, tests |
| **Rotation** | Create **new signing key pair**, update public trust and cutover milestones | Key versions, JWKS/certificate updates, rollout outcomes |
| **Suspension/revocation** | Block old Sign, propagate trust change, investigate trusted signatures | Disable/grant revocation, cache invalidation, negative tests |
| **Destruction** | Destroy private material when eligible, retain verification evidence as needed | Owner approval, destruction status, archive plan |
| **Review/audit** | No Decrypt/Export/Derive privileges crept in; check for drift | Periodic IAM/HSM audit and key inventory |

### 14.1. Key-pair generation: separate purposes from the start

**Do not generate one general RSA key pair and hand it to every app** reasoning "RSA works for both signing and encryption." If an environment concurrently needs:

- Invoice signing: **invoice-signing-key** (Ed25519 or RSA-PSS/ECDSA per policy).
- Recipient DEK encryption: **recipient-encryption-key** or KMS KEK.
- TLS session agreement: **ephemeral key shares** managed by TLS.
- DB encryption: separate **AES DEK**, possibly wrapped by KMS KEK.

Generate appropriate key materials, separated by **environment/tenant/purpose** as the threat model demands. **Key separation is not merely putting different labels on the same raw material**.

### 14.2. Provisioning: verifiers get public keys, signers get permissions

- **Signer:** granted **Sign** via private key handle, constrained by workload identity, environment, algorithm, and business API.
- **Verifier:** receives **public key/certificate/JWKS** from a trusted source, requiring no KMS Sign permission.
- **Key administrator:** manages lifecycle/infrastructure under separation of duties, without deciding which business payloads to sign.
- **Auditor:** reads metadata and evidence, needing neither raw private keys nor Sign permissions.

Never email private keys or share them through unapproved channels because a verifier claims it needs "the same key to verify." **Verifiers need the public key, not the private key**, for asymmetric signatures.

### 14.3. Usage: constrain scope and time

Every Sign request should carry **principal, tenant, document/transaction ID, schema, key ID/version, purpose, and policy decision**. If a signed message expires, the application protocol must include **issuedAt/expiry** in the signed bytes and enforce them on the receiving side.

For a long-lived signing key, **do not confuse the key resource's lifetime with the lifetime of individual signatures or JWTs**. A token may expire in minutes while the signing key serves longer; conversely, retiring a signer does not invalidate all previously signed tokens automatically.

### 14.4. Rotation: prepare the Verify path before switching Sign

In a **planned rotation**:

1. Generate a **new v2 key pair** inside HSM/KMS per policy.
2. Register/publish **public verification key v2** to the trust source.
3. Allow verifiers to accept signatures from v2 according to approved rollout timelines.
4. Switch **new Signing** to private v2; services stop Signing with v1.
5. Monitor issuer, key ID/alg, caches, and recipient Verify failure rates.
6. Retain v1 public verification material per policy for historical signatures or unexpired tokens if v1 remains uncompromised.
7. Retire/destroy private v1 once Signing is no longer needed and approvals are complete.

If **v1 is compromised**, cut short or drop the planned acceptance overlap immediately, notifying and protecting relying parties. Never keep a compromised key active merely because legacy clients have not upgraded.

### 14.5. Destroying a private key differs from retiring a public verification key

Destroying a private signing key stops the organization from **creating new signatures with that key** via the destroyed system. Recipients can still **Verify prior signatures** with the public key if sufficient data exists.

For signatures needing long-term verification, plan for **certificate chains, revocation status, timestamps, algorithm policies, and verification software**. Destroying a private key **does not provide crypto-erasure of signed data**, because signing is not a confidentiality encryption mechanism.

## 15. Rotation, revocation, and handling signing key compromise

### 15.1. Distinguishing planned rotation from emergency revocation

| Situation | Focus | Response direction |
| --- | --- | --- |
| **Scheduled rotation** | Crypto agility, key lifetime, operational hygiene | Publish v2 first, cut over Sign cleanly, retain historical Verify as appropriate |
| **Suspected private key leak** | Rapid containment, assessing trust in recent signatures | Temporarily pause Sign, restrict grants, investigate, prepare new key |
| **Confirmed raw key leak** | Forged signatures possible outside HSM | Block trust/signing, rotate, investigate signatures and recipients |
| **Sign workload compromised, key unexported** | Abuse of HSM Sign API | Revoke IAM principal, inspect requests/logs, verify content authorization |
| **Public registry/JWKS tampered** | Verifiers may trust attacker public key | Restore trust source, invalidate caches, audit tokens/signatures |
| **Certificate expired** | Verifiers may reject certificate per profile | Reissue/rotate per policy, never skip validation |
| **Signature algorithm change** | Security policy, compatibility, migration | New key pair/algorithm, issuer/verifier rollout, versioned profiles |

### 15.2. Incident response workflow

~~~mermaid
flowchart TD
    ALARM["Anomalous signing / key leak / JWKS altered"] --> TRIAGE["IR classifies incident<br/>raw key, API abuse, trust substitution"]
    TRIAGE --> SCOPE["App owner supplies<br/>key ID/version, issuer, consumers, signed assets"]
    SCOPE --> BLOCK["HSM/IAM/Issuer blocks old Sign<br/>updates trust/revocation"]
    BLOCK --> NEW["Generate new private/public signing key<br/>with approved purpose + policy"]
    NEW --> ROLL["Distribute trusted public key<br/>switch signers and verifiers"]
    ROLL --> TEST{"Negative tests: old Sign blocked?<br/>Verify policy/caches & artifacts checked?"}
    TEST -->|"No"| SCOPE
    TEST -->|"Pass"| CLOSE["Assess historical signatures,<br/>incident evidence, and residual risk"]
~~~

### 15.3. Questions Incident Response must answer

- **Which key:** key ID/version, algorithm, purpose, provider, environment, owner, and state?
- **What scope was signed:** JWTs, invoices, release artifacts, certificates, webhooks, timeframe, tenants, issuers, and partners?
- Could the attacker hold the **raw private key** or only **KMS Sign permissions**?
- Which **public key caches, unexpired tokens, offline verifiers, or stale truststores** remain un-updated?
- Is there independent proof of **signing time**, or could payload timestamps be forged?
- What exit criteria **close the incident**: HSM denies old Sign, verifiers reject revoked key, rotation complete, data audited?
- Must **public verification evidence** or signed artifacts be kept for retention/legal hold?

### 15.4. Post-revocation negative tests

Checking `status=REVOKED` in a registry is not enough. Test that:

1. Legacy workloads attempting **Sign** with key v1 → denied.
2. Verify-only workloads attempting **Sign/Export/Decrypt/Derive** → denied.
3. JWT verifiers receiving new tokens signed with compromised v1 → rejected per revocation policy without falling back to stale cache.
4. Document verification products receiving new signatures with wrong issuer/key → rejected.
5. DR restoring an old backup → must not resurrect revoked grants or trust.

### 15.5. Historical signatures cannot be "rotated" like ciphertexts

When moving from v1 to v2, historical signatures **do not automatically re-sign** and signed payloads should not be silently rewritten. When documents need long-term verification:

- Preserve **original signed bytes**, signature bytes, certificate/public key, and required metadata.
- Store **trusted timestamps and revocation evidence** when required by system/law.
- Assess the risk if private key v1 leaks: a signature forged afterward can look mathematically identical to an earlier valid one without independent timestamp proof.
- Never treat an admin-editable DB `createdAt` column as independent time evidence.

**A compromised v1 key can undermine trust in signatures lacking timestamp proof**, even when public verification algorithms still pass.

## 16. Backup, DR, and avoiding private signing key duplication

### 16.1. Backup goals differ between signers and decryption keys

Losing a **private decryption key** can permanently lock old ciphertexts. Losing a **private signing key** primarily removes the ability to **produce new signatures under that identity/version**; prior signatures remain verifiable with the public key if evidence and policies were preserved.

This does not mean a private signer can be discarded casually: continuity requirements or un-updated clients may forbid sudden key replacement. Yet **do not scatter raw private signers broadly just for easy recovery**.

### 16.2. Approved HSM backups

HSMs can support secure backup/replication via **key domains, wrapping, or quorum**, with product-specific non-exportability semantics. Never turn a private signing key into a PKCS#12 file to haul across to DR if policy requires **key material never leaves the HSM**.

Verify:

- Does the backup keep private material within a protected domain?
- Who is authorized to restore and activate Sign after failover?
- Does DR restrict Sign to the production workload rather than opening test/staging access?
- Are **REVOKED/disabled** states preserved upon restore?
- Are the new signer's key version/public trust accessible to verifiers?

### 16.3. KMS outage: fail closed on signing

When KMS/HSM is unavailable, a signing service should:

- Fail in a controlled manner; never skip signing or fall back to a test key.
- Use retry/backoff, circuit breakers, and approved DR.
- Never fall back to a **hardcoded private key** or sign with an out-of-policy HMAC secret.
- Never fall back to a REVOKED v1 key to push transactions through.
- Audit failures and alert owners/on-call without logging payloads or private material.

If business continuity requires high availability, engineer **HA, failover runbooks, key routing, and key trust propagation** upfront rather than weakening signature rules during an outage.

## 17. Case study: Payments platform using three separate signing keys

A Java platform comprises:

- **Identity Service:** issues JWT access tokens using private signing key **identity-sign-v3**.
- **Payments Service:** approves payment orders and issues signed payment receipts using private key **payments-receipt-sign-v2**.
- **Artifact Service:** signs container/release manifests using private key **release-sign-v4**.
- **KMS/HSM:** manages all three private keys under separate resources/roles; no raw material exported.
- **Verifiers:** API Gateway verifies JWTs, partners verify payment receipts, deployment pipeline verifies release signatures.
- **Security/IAM/SRE/Audit:** define policies, workload identities, incident response, backups, and audits.

### 17.1. Risks of sharing one private key

Suppose all three services share Sign permissions on one RSA private key:

1. If the JWT issuer is compromised, an attacker can request signatures under a key **partners also trust for payment receipts**.
2. A **cross-protocol validation or canonical encoding bug** lets a signature be misconstrued across purposes.
3. Revoking the JWT signing key may force revoking **payment receipt** and **software release trust** simultaneously.
4. Tracing blast radius from a single Sign API call becomes unclear: token, receipt, or artifact?
5. IAM permissions exceed least privilege and separation of duties becomes hard to audit.

Separating key pairs narrows blast radius, yet **is not enough alone**: if a single signing service accepts arbitrary bytes and can sign across all purposes, a signing oracle still exists at the orchestration layer.

### 17.2. Designing key inventory and grants

| Key resource | Purpose | Workload allowed to Sign | Public verifier | Forbidden uses |
| --- | --- | --- | --- | --- |
| `identity-sign-v3` | JWT access token | identity-issuer-prod | API Gateway/Auth services via trusted issuer JWKS | Receipt, release, RSA-OAEP Decrypt |
| `payments-receipt-sign-v2` | Signed payment receipt | payments-approval-prod | Partners/finance verifier with trusted certificate | JWT, release, DEK Unwrap |
| `release-sign-v4` | Artifact provenance | approved-release-pipeline | Deployment policy controller | JWT, payment, DB encryption |

Each key maintains its own **owner, environment, algorithm/profile, state, rotation policy, incident contact, and audit scope**. A verifier never gets Sign access merely because it uses the public key.

### 17.3. Flow for signing a payment receipt

~~~mermaid
sequenceDiagram
    participant User as Authenticated user
    participant API as Payments API
    participant Signer as Receipt signing service
    participant KMS as KMS/HSM
    participant Registry as Trusted verification registry
    participant Partner as Partner verifier
    User->>API: Confirm payment payment-42
    API->>API: Check balance, permissions, payment status
    API->>Signer: Request sign receipt by payment ID
    Signer->>Signer: Verify workload, purpose, tenant, schema
    Signer->>Signer: Build canonical receipt v2
    Signer->>KMS: Sign with payments-receipt-sign-v2
    KMS-->>Signer: Signature bytes
    Signer-->>API: Receipt + signature + key ID/version
    API-->>Partner: Signed receipt package
    Partner->>Registry: Fetch trusted public key for issuer/purpose
    Registry-->>Partner: Public verification material
    Partner->>Partner: Verify signature + payment semantics + anti-replay
~~~

**Key takeaway:** Signing happens only after payment authorization and receipt schema checks. Key ID is routed server-side by purpose, **never taken directly from user-chosen key names**.

### 17.4. Scenario: JWT issuer is compromised

Suppose the Identity Service principal is stolen and the attacker issues forged JWTs via the Sign API:

1. **IR** revokes Sign credentials/grants of the identity workload.
2. **KMS/HSM** blocks new Sign calls from the compromised principal; if the raw key remained unexported, treat it as API abuse rather than assuming private bytes leaked.
3. **Identity owner** rotates `identity-sign-v3` to v4 per risk level; updates trusted JWKS/issuer policies and caches.
4. **Gateway/verifiers** handle v3-signed tokens per revocation policy and validate active sessions.
5. **Payments receipt** and **release signatures** do not need rotation merely for sharing an HSM provider, provided key materials and permissions were truly isolated and unaffected.
6. Audit inspects JWT issuer Sign records and evaluates tokens issued during the incident window.

Separating key purposes contains the blast radius, yet **does not replace cross-account IAM analysis or HSM admin compromise assessment**. If the attacker gained admin rights capable of granting Sign across all keys, expand the investigation scope.

### 17.5. What if the receipt also needs encryption?

**Do not use the payments receipt signing key for encryption.** Choose:

- **AES-GCM DEK** to encrypt receipt content for confidentiality.
- **KMS/HSM KEK** to wrap the DEK, or a recipient-appropriate key-establishment/hybrid scheme.
- **Signing key** to sign the canonical receipt or cryptographic manifest per protocol.

**Sign-then-encrypt vs. encrypt-then-sign** carry different security implications; follow a **vetted protocol** rather than ad-hoc composition. Under all circumstances, **never share raw key material between signing and encryption purposes**.

## 18. RACI and governance of signing key permissions

"Sign-only" is a cross-functional requirement, not solely the job of a developer writing `Signature.initSign`.

### 18.1. Sample responsibility assignment matrix

| Activity | Application owner | Security/PKI | KMS/HSM admin | Developer/SRE | Data/Business owner |
| --- | :---: | :---: | :---: | :---: | :---: |
| Define domain and signed content | **A** | C | I | R | C |
| Select signing algorithm/KeyUsage profile | R | **A** | C | C | I |
| Generate private signing key in approved boundary | C | C | **A/R** | I | I |
| Grant/revoke IAM Sign permissions | **A** | C | R | R | I |
| Implement canonicalization and Sign/Verify | **A** | C | C | R | C |
| Distribute public verification key | **A** | C | R | R | I |
| Review business content prior to signing | C | I | I | R | **A** |
| Planned key rotation & consumer rollout | **A** | C | R | R | C |
| Cross-service incident response | R | **A** | R | R | C |
| Destroy private key after approval | R | C | **A/R** | C | C |

**RACI is a governance example, not an automated IAM policy.** Within specific organizations, the `A` role may vary; assign clear accountability per activity and **additional approvals** for security/legal where needed.

### 18.2. Separation of duties

- **Signing requesters** must not self-approve high-value transactions when policy demands independent approval.
- **KMS/HSM admins** create/rotate keys but must not invoke the Sign API to sign business data.
- **Developers** must not hold rights to export private keys or alter production key policies just because they write integrations.
- **Verifiers/Auditors** read public keys and audits, needing no Sign permissions.
- **Break-glass** requires defined scope, time limits, approvals/post-review, and separate auditing.

A **non-exportable** private signing key paired with tight Sign permissions limits an attack to abusing one bounded operation instead of stealing secrets to sign infinitely outside control. Achieving this requires **real testing of both key attributes and IAM**.

### 18.3. Managing exceptions

If a legacy system already shares one RSA private key for signing and decryption:

1. Inventory **all current uses** and ciphertext/signature dependencies.
2. Assess the threat model and obtain formal authority for a temporary exception.
3. Design a **new signing pair** and a **new decryption pair** with distinct key IDs/versions and policies.
4. Roll out Sign/Verify routing first per plan and migrate data encrypted under the old key if needed.
5. Block cross-use at HSM/IAM/app layers and remove old grants/export paths.
6. Confirm ciphertexts/backups remain readable and historical signatures retain valid evidence.
7. Close the exception only with test evidence, not merely renaming aliases.

**Do not copy the same RSA private key into two differently named files.** Key separation requires **independent key material**.

## 19. Testing Sign-only across algorithm, policy, and business layers

A **unit test that signs and verifies successfully** proves only that the primitive works on those test inputs. It **does not prove** the HSM blocks Decrypt/Export, other workloads cannot Sign, JWT verifiers block forged keys, or revocation holds across DR.

### 19.1. Cryptographic functional tests

| Test case | Expected result |
| --- | --- |
| Private Ed25519 Sign, public Ed25519 Verify on identical bytes | Verify succeeds |
| Flip 1 byte of message or signature | Verify fails |
| Verify with a different public key | Verify fails |
| RSA-PSS with exact SHA-256/MGF1-SHA256/salt32 | Verify succeeds under exact profile |
| RSA-PSS wrong message or verify profile | Signature rejected |
| ECDSA Sign via approved provider | Verifies; never manage nonce `k` with weak RNG |
| Data with Unicode/JSON and varied formatting | Canonical bytes stay consistent with zero ambiguity |
| Invalid schema version/meaning | Rejected before signing or rejected as valid business message |

### 19.2. Key usage and authorization tests

| Test case | Expected result |
| --- | --- |
| Authorized signing workload signs with exact key | Sign succeeds after business authorization |
| Verify-only workload attempts Sign | Blocked by IAM/KMS/HSM |
| Signing key requested for RSA-OAEP Decrypt/Unwrap | Rejected by HSM/KMS/provider policy |
| Signing key requested for DeriveKey/ECDH | Rejected |
| Signing key requested to Export raw material | Rejected per key attributes and permissions |
| PRE_ACTIVE/REVOKED key used for new Sign | Rejected |
| Sign service requests another tenant's key | Rejected by routing, IAM, and business policy |
| Sign service receives disallowed message type | Rejected before calling HSM |
| Client supplies `keyId` of another private key | Denied without permission and matching purpose |
| Repeated Sign requests for same transaction | Enforces idempotency/replay policy per design |
| Private keystore file leaked to Verify-only consumer | No export path via public API; exposure detected |
| Build/test environment tries Signing with prod signer | Denied by IAM/HSM policy |

### 19.3. Public key / trust verification tests

| Test case | Expected result |
| --- | --- |
| Real `kid` from wrong issuer | Never use another issuer's key |
| Verifier receives public key in untrusted payload | Rejects arbitrary key source |
| JWT uses `alg=none` or HS256 instead of RS256/EdDSA | Rejected if issuer policy permits asymmetric only |
| Valid chain certificate with wrong SAN/EKU/KeyUsage | Rejected per applicable protocol/profile |
| Public signing key altered in registry without approval | Blocked/detected by integrity controls and audit |
| Public key v2 published prior to Sign v2 cutover | Verifier ready per rollout |
| Signing key v1 REVOKED while verifier still caches | Revocation/invalidation policy handles properly |
| Valid signature token with wrong `aud`/`iss`/expiry | Rejected per validation policy |
| Signature from invoice A attached to invoice B | Rejected by Verify or domain/business authorization |

### 19.4. Operational and incident tests

1. **KMS outage:** Signing service fails closed without signing using test/hardcoded keys.
2. **HSM API abuse:** sudden Sign spike from an unexpected principal triggers alerts with correlation IDs.
3. **Disable key:** new Signs with old key fail once state takes effect.
4. **Rotation:** Sign v2/Verify v2 work; historical Verify v1 follows policy.
5. **Emergency compromise:** verifiers distrust new signatures from revoked v1 even with old caches.
6. **DR restore:** never resurrects revoked grants, key aliases, trust anchors, or signer v1.
7. **Audit:** logs key ID/version, principal, purpose, operation, and outcome without leaking private keys or secrets.
8. **Concurrency:** multiple signer instances share consistent policy versions; none keep using retired keys post-cutover.
9. **Key destruction:** private material disposed of per process while retained public verification evidence stays intact.
10. **Tampered content:** alterations to signed schema, canonical bytes, timestamps, domains, or recipients are all caught properly.

### 19.5. Avoid dangerous negative tests on production keys

When verifying that **Export/Decrypt/Derive are denied**, use **test keys under identical policies** or proper permission/metadata introspection APIs rather than trying to pull production private material into application environments.

Production validation can rely on **KMS/HSM policy introspection, approved restricted-operation dry runs/negative calls, and audit evidence**. Never build a new raw-key leakage path "just to test if it's protected."

## 20. Anti-patterns: practices violating sign-only principles

| Mistake | Risk | Proper control |
| --- | --- | --- |
| **Using same RSA private key for Sign and Decrypt** | Cross-protocol misuse, blast radius, complex rotation | Separate key pairs; enforce key usage |
| **Using Ed25519 secret as X25519 key** | Cross-protocol secret reuse | Generate signing and agreement material independently |
| **Using signing key as AES/HMAC key** | Wrong primitive and secret exposure risk | Generate separate DEK/MAC keys via KMS/CSPRNG |
| **Giving private signing key to verifiers** | Verifiers can forge signatures | Publish trusted public verification keys only |
| **One private key signing JWTs, invoices, and releases** | One domain compromise hits all | Separate keys by purpose/domain |
| **Different aliases pointing to identical raw private key** | False sense of key separation | Generate independent material, compare fingerprints/public keys |
| **HSM key non-exportable so Sign API allows any request** | Signing oracle signs fraudulent payloads | Business authz, canonical schemas, approval |
| **Client chooses `keyId` and `purpose`** | Confused deputy, tenant/issuer bypass | Server-side key routing and allowlist |
| **Signing unseparated concatenated strings** | Different field pairs map to identical input | Canonical encoding with lengths/tags/versions |
| **Omitting `audience`/`purpose` from signed bytes** | Valid signature replayed in wrong context | Domain separation, schema, semantic checks |
| **Letting JWT header dictate key/algorithm freely** | HS/RS confusion, `alg=none`, SSRF/key injection | Pinned alg/key type and trusted issuer/JWKS |
| **Trusting payload-supplied public keys** | Attacker signs and verifies arbitrarily | PKI/trusted registry, issuer validation |
| **Treating digital signatures as confidentiality encryption** | Plaintext remains readable | AEAD/TLS/envelope encryption with separate keys |
| **Treating HMAC as asymmetric signatures** | Verify-side holding secret can also forge | Use digital signatures for public Verify |
| **Deriving ECDSA nonces from timestamps/weak RNG** | Private key leakage via nonce | Vetted provider, standard nonce strategy |
| **Leaving RSA-PSS parameters unpinned** | Interoperability bugs or weak profiles | Fixed hash/MGF1/salt/trailer profile |
| **Double-hashing or mixing RAW/DIGEST APIs** | Malformed signatures fail verification | Follow API contract, test vectors, canonical source |
| **Verifying signature only, ignoring claims/permissions** | Validly signed tokens/docs abused | Semantic validation and authorization |
| **Assuming `KeyUsage=digitalSignature` blocks Decrypt** | Raw private keys usable outside PKI | Enforce at HSM/provider/IAM and protect bytes |
| **Skipping certificate hostname/EKU on TLS Verify** | Trusts rogue endpoints | Full chain, identity, and profile validation |
| **Keeping compromised v1 signer for compatibility** | Attacker continues forging signatures | Emergency revocation and trust propagation |
| **Only disabling HSM key without updating verifiers** | Relying parties still trust v1 or attacker holds raw key | Rotate/trust update, cache invalidation, incident response |
| **Sharing one ACTIVE policy across Sign and historical Verify** | Breaks historical doc verification or permits illicit signing | Separate signing state from verification trust policy |
| **Destroying public trust/certs when destroying private key** | Loses proof for historical signature checks | Retain public verification evidence |
| **Logging raw private keys or sensitive request tokens** | Key leak widens blast radius | Minimal metadata logs, redaction, access control |
| **Failing over to test signing keys during KMS outage** | Breaks trust, creates falsely trusted signatures | Approved HA/DR, fail closed |
| **Backup restore reverting revoked signer to ACTIVE** | Resurrects revoked key | Revocation epoch/tombstone and reconciliation |

## 21. Design and operations checklist for Sign-only keys

Before signing off on an application using digital signatures, verify:

1. **Purpose defined:** is the signing key for JWT, invoices, TLS handshakes, webhook signatures, or release artifacts, with separate keys for unrelated purposes?
2. **Primitive separation:** does the private signing key only **Sign** and public key only **Verify**, with separate keys/APIs for encryption/KEK/DEK/MAC/ECDH?
3. **Key generation:** are Ed25519/ECDSA/RSA-PSS, curve/key size, CSPRNG, and provider selected per policy?
4. **Key material separation:** do distinct aliases/key resources actually hold **independent material** rather than copies of one private key?
5. **Key inventory:** are key ID/version, owner, issuer, environment, tenant, algorithm, purpose, operations, and state tracked?
6. **Non-exportability:** must the private signer be generated inside KMS/HSM with Export-blocking attributes and provenance records?
7. **HSM/KMS operations:** can you prove the private signing key cannot Decrypt/Unwrap/Derive/Export within scope?
8. **IAM least privilege:** do workloads hold Sign rights only for needed keys, and do Verify-only services lack Sign access?
9. **Key admin separation:** are Create/Rotate/Disable/Delete/ChangePolicy denied to signing-only services?
10. **Algorithm profile:** are RSA-PSS hash/MGF1/salt/trailer, ECDSA curve, and Ed25519 mode explicitly specified?
11. **Public key trust:** do verifiers obtain public keys from trusted issuer PKI/JWKS/registries rather than arbitrary request data?
12. **X.509 profile:** if certificates are used, are KeyUsage/EKU/chain/SAN/validity validated per protocol?
13. **JWT policy:** are fixed algorithms, issuer/audience checks, HS/RS confusion defenses, and key-source injection blocks active?
14. **Message schema:** do signed bytes use stable encoding/canonicalization with version, type, purpose, and domain?
15. **Business authorization:** prior to Sign, are user/workload tenant, resource, approval, and transaction status checked?
16. **Signing API:** does the API refuse arbitrary raw bytes and self-declared key IDs when unvalidated?
17. **Replay:** do requests/documents include idempotency, nonce/sequence/expiry inside signed bytes where needed?
18. **Monitoring:** are rate limits and alerts active for Sign spikes, anomalous principals/tenants, policy drift, and post-cutover signing?
19. **Audit:** do logs capture key ID/version, principal, purpose, doc reference/hash, result, and timestamp without private keys?
20. **Rotation:** is there a runbook to generate v2, publish public v2, prepare verifiers, cut over Sign, and retire v1?
21. **Historical verification:** do policies cover old signature verification, certificate/timestamp/revocation evidence, and retention?
22. **Emergency compromise:** can you block the Sign API, revoke grants, push trust updates, and clear relying-party caches?
23. **Public key registry:** do changes to JWKS/certificates/fingerprints require approval, auditing, and safe rollback?
24. **Environment:** are test/staging denied production Sign rights, with DR cleanly engineered?
25. **Backup:** do HSM backups/replication keep non-exportable boundaries without creating uncontrolled key files?
26. **Fail closed:** on KMS/HSM outage, does the system avoid weak/test signing keys or disabling Verify?
27. **Negative tests:** are wrong operations, wrong tenant, wrong purpose, revoked key, wrong key source, and algorithm downgrades tested?
28. **Incident evidence:** can you distinguish raw key compromise, HSM Sign API abuse, and public trust tampering?
29. **Destruction:** before destroying a private signer, have continuity needs and public verification retention plans been reviewed?
30. **Review:** do Application Owner/Security/KMS/IR periodically reconcile permissions, key purposes, grants, algorithms, and exceptions?

### 21.1. Five quick code-review check questions

**Question 1 — Why does this service need a private key?** If it only verifies, provide neither a private key nor Sign permission.

**Question 2 — Could this code pass the same RSA private key to `Cipher`?** If yes, revisit resource separation and enforce operations at the provider/HSM.

**Question 3 — Who decides what gets signed?** Clients should never submit arbitrary raw bytes and pick arbitrary signers without schema/authorization checks.

**Question 4 — Once a key is revoked, where are new requests actually blocked?** Do not inspect only a status flag; verify IAM/HSM, application caches, and verifier trust.

**Question 5 — If the same signing key signs JWTs and payment receipts, how far does a compromise spread?** If across independent business domains, separate signing keys and policies.

## 22. Key takeaways

- **Signing key used only to Sign** is a **key-purpose separation** principle. A private signing key must never encrypt data, unwrap DEKs, perform ECDH, or act as an HMAC secret.
- **Private signing keys create signatures; public verification keys Verify.** Public keys may be shared openly, yet must come from authenticated PKI/JWKS/trusted registries with proper key usage.
- **RSA supports multiple primitives mathematically, yet the same raw RSA private key must never be reused for RSA-PSS and RSA-OAEP.** With Ed25519/X25519, distinguish signing and key-agreement schemes even more strictly.
- **Non-exportable HSM/KMS custody reduces raw private key extraction**, yet a compromised workload holding Sign permissions can still abuse a signing oracle. Control **who may sign and what may be signed**.
- **IAM/KMS key attributes, X.509 KeyUsage/EKU, and JWK `use`/`key_ops`** offer distinct descriptive or enforcement layers; no single metadata layer replaces full end-to-end enforcement.
- **Valid signatures do not prove business authority or data truthfulness.** Signers need domain separation, canonical bytes, and authorization; verifiers must validate issuer/audience/purpose, expiry, anti-replay, and semantics.
- **TLS 1.3 uses certificate private keys to sign handshake authentication**, never as AES traffic keys; envelope encryption DEKs/KEKs form a separate key domain.
- **Rotation/revocation separates new signing rights from historical Verify.** On private signer compromise, simultaneously block Sign, update trusted public keys/caches, and audit issued signatures.
- **Audits, separation of duties, backup/DR, and negative tests** prove a signing key cannot be misused—far beyond a "sign only" code comment.

The three vital questions for any system using signing keys are: **"Where is this private key generated and held, and who can truly request Sign?", "Which messages/purposes may be signed, and how do recipients authenticate the public key?", and "If the private key is compromised or revoked, can we halt forged signing and assess historical signatures?"** Only when answered by **architecture, KMS/HSM policies, key inventory, application permissions, and test evidence** is the **"signing key used only to sign"** principle truly upheld.
