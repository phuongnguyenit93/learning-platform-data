# Signing key (Key used for digital signing)

## 1. What is a signing key?

A **signing key** is a cryptographic key used to create a **digital signature** over a message or data object. In asymmetric digital signature systems, the signing key is usually the **private key** of a key pair; the recipient uses the corresponding **public key** to verify the signature.

~~~text
Signer                                     Verifier
------                                     --------
Message M                                  Receives M + signature
   |                                              |
   v                                              v
Sign(private signing key, M)               Verify(public key, M, signature)
   |                                              |
   v                                              v
Signature S -----------------------------> Valid / Invalid
~~~

Digital signatures are designed to support:

- **Integrity:** modifying signed content causes the signature check to fail, provided the algorithm and verification process are used properly.
- **Key-based origin authenticity:** a valid signature indicates that the signature creator had access to the corresponding private key or authorization to request a system protecting that key to sign on its behalf.
- **Accountability evidence:** when combined with identity, authorization, auditing, trusted timestamps, and relevant policies, a signature can contribute to evidence of issuance/approval. This **does not automatically establish legal effect** merely because `Verify` returns true.

**A signing key does not encrypt the message.** Both the message and signature remain readable without a separate encryption layer. Protecting data confidentiality requires a mechanism such as AES-GCM with a data encryption key (DEK).

Example: a payment service uses a private signing key to sign transaction vouchers; an accounting system uses an authenticated public key to determine whether a voucher truly originated from an authorized service and whether it was modified.

In the **Digital signatures** chapter of the **SECURITY_KEY_MANAGEMENT_FUNDAMENTALS** module, signing keys connect the full lifecycle **generation → provisioning → storage → usage → rotation → revocation → destruction** with asymmetric cryptography, KMS/HSM, access control, auditing, and key-protection system design. They can work alongside symmetric cryptography and envelope encryption within the same architecture.

## 2. Private signing key and public verification key

A key pair used for digital signatures includes:

| Component | Role | Who may hold it? | Protection measures |
|---|---|---|---|
| **Private signing key** | Generates signatures over messages | Signing subject or trust boundary such as KMS/HSM | Key material secrecy, `Sign` permission management, and usage logs |
| **Public verification key** | Verifies signatures | May be published | Authenticate key owner and purpose |
| **Key ID / version** | Points to the exact key for signing/verifying | Metadata may be public | Do not confuse ID with proof of identity |
| **Certificate** (if any) | Binds public key to identity via PKI | Distributed to verifiers | Validate trust chain, expiration, and revocation status |
| **Signature** | Output attached to the message | Transmitted/stored with artifact | Verify exact message, format, algorithm, and context |

**The private signing key must be protected even when it is never exported from an HSM.** A compromised service with overly broad `Sign` permissions can generate unauthorized signatures via API even though the private key is never copied.

**The public key does not need to be secret**, but it must come from a trusted source. If an attacker replaces a service's public key with a key they control, a verifier lacking a key validation policy may accept forged signatures.

### 2.1. Can a signing key be just an HMAC secret?

Some platforms refer to the secret used for **HMAC-SHA-256** or JWT **HS256** as a signing key. This product terminology can be confused with asymmetric digital signatures:

| Mechanism | Tag/signature created with | Verified with | Difference |
|---|---|---|---|
| **Digital signature (ECDSA, Ed25519, RSA-PSS)** | **Private key** | **Public key** | Verifier does not need the secret capable of signing |
| **HMAC-SHA-256** | **Shared secret** | **Same shared secret** | Any party knowing the secret can generate a valid tag |
| **SHA-256 hash** | No key used | Recompute digest | Does not authenticate sender or owner by itself |

In this lesson, **signing key** primarily means the **private key used for digital signing**. When reading API documentation, always check the actual algorithm rather than inferring from a field name like `signingSecret`.

## 3. Algorithms that use a signing key

Not every private key can be used to sign under every standard:

| Algorithm/scheme | Signing key | Verification key | Key points to note |
|---|---|---|---|
| **ECDSA P-256 + SHA-256** | EC private key on P-256 curve | Corresponding EC public key | Protect per-signature nonce `k`; distinguish DER and raw signatures |
| **Ed25519 (EdDSA)** | Ed25519 private key | Ed25519 public key | Algorithm and encoding differ from ECDSA |
| **RSA-PSS + SHA-256** | RSA private key | RSA public key | Adhere to hash, MGF, and salt-length parameters |
| **RSA PKCS#1 v1.5 signing** | RSA private key | RSA public key | Still found in legacy systems; requires clear algorithm policy |
| **HMAC-SHA-256** | Symmetric shared secret | Same shared secret | Is a MAC, not a publicly verifiable digital signature |
| **AES-GCM** | Symmetric DEK | DEK to decrypt/verify tag | Authenticated encryption, not digital signing |
| **X25519 / ECDH** | Key-agreement private key | Key-agreement public key | Used to establish a shared secret, not as a private signing key |

When creating a signing key, fix its **algorithm, curve or key size, purpose/key usage, environment, and cryptoperiod**. An Ed25519 private key cannot be turned into ECDSA simply by changing the algorithm name in metadata.

Avoid arbitrarily reusing the same key material for signing, encryption, and session secret derivation. These purposes have different usage patterns, security bounds, and lifecycle requirements.

## 4. How does a signing key participate in signing?

~~~text
message bytes (M)
        |
        v
Sign algorithm + private signing key
        |
        v
signature bytes (S)

Verify(public key, M, S) -> true / false
~~~

For example, **SHA256withECDSA** typically hashes the message with SHA-256 as part of the signing operation. Some KMS/HSM `Sign` APIs take the **full message** and hash internally; others take only a **precomputed digest**. Applications must understand the input contract to avoid **double hashing** or signing the wrong data.

### 4.1. Sign bytes, not the "meaning" of JSON

Two JSON documents can be equivalent at the business level yet have different byte sequences:

~~~json
{"amount":15000,"currency":"VND"}
~~~

~~~json
{ "currency": "VND", "amount": 15000 }
~~~

If the bytes of the first string are signed while verification runs on the bytes of the second string, the signature may fail. Protocol design must specify:

1. Encoding (such as **UTF-8**) and Unicode handling rules.
2. Required fields, ordering, number formatting, delimiters, and escaping rules, or an explicit **canonicalization** scheme.
3. Context: **version, purpose/domain, issuer, tenant, transaction ID**.
4. Timestamp, expiration, or request ID if anti-replay is needed.
5. Key reference, algorithm, and accepted signature encoding.

**Do not pass arbitrary client-supplied payloads directly into a signing service** without determining whether the data has been validly approved.

### 4.2. Domain separation and preventing context swapping

Suppose the same signing key is permitted to sign two object types. If the signed message omits its purpose, a signature for document type A could be reused as evidence for type B if bytes collide.

A structured business message can be designed clearly:

~~~text
protocolVersion = "v1"
purpose = "payment-approval"
tenant = "tenant-42"
transactionId = "tx-901"
amountMinor = 150000
currency = "VND"
issuedAt = "2026-11-28T02:00:00Z"
~~~

This is only a **data sample**. The application must define exact canonicalized bytes, length limits, and field validation. The verifier must check purpose, tenant, amount, authorization, and transaction state—not just `Verify`.

### 4.3. Does a valid signature prevent replay?

**Not automatically.** A valid signature can still be re-sent with the same message. Payment systems, tokens, or software updates require **unique request ID/transaction ID, sequence numbers, anti-rollback versions, timestamps, validity windows, or processed-state tracking** depending on the model.

## 5. Public key trust and digital certificates

Mathematical signature validity and **transaction acceptance decisions** are two distinct layers:

~~~mermaid
flowchart TD
    A["Receive message + signature + key reference"] --> B["Select algorithm/key per allowlist"]
    B --> C["Retrieve public key from authenticated source"]
    C --> D["Check certificate, usage, expiry, revocation"]
    D --> E["Verify exact message bytes"]
    E --> F{"Signature valid?"}
    F -->|No| X["Reject"]
    F -->|Yes| G["Check issuer, audience, purpose, and authorization"]
    G --> H["Check timestamp, transaction ID, anti-replay"]
    H --> I["Accept per policy"]
~~~

### 5.1. PKI and X.509

An X.509 digital certificate can bind a public key to an identity via PKI. The checking party must verify:

- Certificate chain up to an accepted **trust anchor**.
- **Identity** matching the purpose: hostname, organization, service, or application.
- Validity period, **key usage / extended key usage** fields, and policies.
- Revocation status via the applied mechanism, such as **CRL/OCSP**.
- Algorithm, curve parameters, signature encoding, and trust constraints.

An expired or revoked certificate **does not break the signature equation mathematically**. However, the verifier must enforce policy on timing and trust conditions.

### 5.2. Key ID, alias, JWKS, and trust store

A Key ID or **kid** field in JWT/JWS is only a **key lookup hint**. It does not prove the key belongs to the right issuer. The verifier must not allow a sender-controlled header to freely dictate trusted URLs or public keys.

With **JWKS (JSON Web Key Set)**, public keys must come from a configured, trusted issuer and source. During rotation or revocation, account for **cache TTLs, offline clients, gateways, and un-updated deployments**; all verifiers must be tested rather than just swapping JWKS at the origin.

## 6. Generating a signing key securely

A strong private signing key must be created using an appropriate **algorithm, parameters, and entropy source**, then stored and permissioned per policy:

| Requirement | Implementation |
|---|---|
| **Appropriate algorithm** | Choose ECDSA/EdDSA/RSA-PSS per allowed protocol and provider |
| **Entropy** | Generate key via trusted CSPRNG or HSM/KMS |
| **Correct parameters** | Select curve, RSA size, and signing mode complying with standards |
| **Key generation domain** | Prefer generating directly inside KMS/HSM with non-exportable attribute when appropriate |
| **Identification** | Record key ID/version, owner, `key usage=sign`, environment, cryptoperiod |
| **Public key distribution** | Publish via PKI, trust store, or JWKS from a trusted source |
| **Least privilege** | Grant `Sign` only to the right workloads and tasks |

Never derive private keys from short passwords, timestamps, sequential numbers, UUIDs, or a single hash round of predictable strings. SHA-256 does not turn low-entropy input into high-quality random key material.

### 6.1. ECDSA nonce `k`

ECDSA uses a per-signature secret **`k`**. If `k` leaks in a single signature, the private key can be derived. If the same `k` is reused to sign **two different messages** with the same private key, the private key also risks being recovered from the signature equations.

- Use vetted libraries/providers, suitable CSPRNGs, or **deterministic `k` per RFC 6979** when supported.
- Never generate `k` yourself using timestamps, fixed seeds, or predictable counters.
- Never log `k` or export intermediate cryptographic values, and mind side channels.
- Do not assume every Java ECDSA provider uses RFC 6979; check provider documentation.

**ECDSA nonce `k` differs from an AES-GCM nonce**: ECDSA `k` must remain **secret**; an AES-GCM nonce is normally stored publicly alongside ciphertext but must be **unique under the same encryption key**. Ed25519 and RSA-PSS have their own mechanisms; do not mechanically apply ECDSA `k`-generation rules to them.

## 7. Storing signing keys: KMS, HSM, and keystores

| Storage option | Benefits | Limitations |
|---|---|---|
| **HSM with non-exportable keys** | Private key is retained and signing runs inside hardware boundary | Callers with `Sign` access can still abuse it |
| **Managed KMS** | Centralized key lifecycle, IAM, audit, and rotation APIs | Algorithms, payload limits, export, and versioning depend on provider |
| **Host keystore / PKCS#11** | Suits certain integration needs or local environments | Depends on host hardening, passwords, backups, and providers |
| **Secret store or encrypted file** | Supports specialized environments | May require loading plaintext private key into app RAM |
| **Hard-coded in source/image** | Provides no commensurate security | Leaks via repositories, artifacts, logs, CI, and image layers |

**KMS/HSM does not replace authorization and business logic.** If service A can sign arbitrary bytes using an organizational key, an attacker compromising service A can request valid signatures without extracting the private key.

**Backing up private keys** must be deliberate. Some systems require recovering a signing identity; others can replace the private key and retain the public key plus evidence to verify old documents. Backups expand the leakage surface, so they must be inventoried, access-controlled, encrypted, and destroyed per policy.

## 8. Signing architecture through KMS/HSM

~~~mermaid
flowchart LR
    U["Business application"] --> A["Authenticate caller & check signing rights"]
    A --> M["Build canonicalized message bytes"]
    M --> K["KMS/HSM Sign(key ID, algorithm, message or digest)"]
    K --> S["Signature + key reference"]
    S --> V["Verification service"]
    P["Trusted public key / certificate"] --> V
    V --> F["Verify + trust + business checks"]
~~~

A practical flow:

1. The workload authenticates with IAM to request use of a signing key.
2. The application checks **requester, tenant, approval status, limits, and purpose**.
3. The application builds the exact message bytes and picks only an allowed algorithm.
4. KMS/HSM checks the key policy and performs `Sign`.
5. The application returns the signature and metadata sufficient for the verifier to identify the right public key.
6. The verifier verifies the signature, then checks **identity, trust status, authorization, and anti-replay**.

### 8.1. Message or digest?

Some `Sign` APIs take the **full message** and hash internally; others take a **precomputed digest**. If a caller feeds `SHA-256(message)` into an API that hashes with SHA-256 internally, the system may sign a double-hashed value, violating the contract and breaking interoperability with verifiers.

Verify the provider's exact **input format, algorithm, curve/hash, signature format, maximum payload, and error handling**. Do not pre-hash before calling an API just because you think an extra hash is safer.

### 8.2. IAM and signing controls

Separate permissions for **Sign**, **Verify/GetPublicKey**, **Rotate**, **Disable**, **Delete**, **ChangePolicy**, and **AuditRead**. A service that only needs to sign vouchers should not inherently be allowed to modify key policies or destroy keys.

Apply **least privilege**, separation of duties, rate limits, and monitoring. A staging service must never be permitted to sign production documents. If business rules require dual approval, enforce it at the application layer or authoritative workflow rather than relying solely on the private key residing in an HSM.

## 9. Java JCA: generating, signing, and verifying with ECDSA P-256

This example uses **Java Cryptography Architecture (JCA)** with ECDSA P-256 and SHA-256. The key is generated in memory purely for educational purposes, without KMS/HSM storage or certificates.

~~~java
import java.nio.charset.StandardCharsets;
import java.security.KeyPair;
import java.security.KeyPairGenerator;
import java.security.SecureRandom;
import java.security.Signature;
import java.security.spec.ECGenParameterSpec;

public final class SigningKeyExample {
    public static void main(String[] args) throws Exception {
        KeyPairGenerator generator = KeyPairGenerator.getInstance("EC");
        generator.initialize(
            new ECGenParameterSpec("secp256r1"), new SecureRandom()
        );
        KeyPair pair = generator.generateKeyPair();

        byte[] message = (
            "purpose=payment-approval;tenant=42;"
          + "order=901;amountMinor=150000;currency=VND"
        ).getBytes(StandardCharsets.UTF_8);

        // Only the signer is authorized to use the private key.
        Signature signer = Signature.getInstance("SHA256withECDSA");
        signer.initSign(pair.getPrivate(), new SecureRandom());
        signer.update(message);
        byte[] signature = signer.sign();

        // The recipient must have a public key authenticated to the right owner.
        Signature verifier = Signature.getInstance("SHA256withECDSA");
        verifier.initVerify(pair.getPublic());
        verifier.update(message);

        if (!verifier.verify(signature)) {
            throw new IllegalStateException("Invalid signature");
        }

        byte[] modified = (
            "purpose=payment-approval;tenant=42;"
          + "order=901;amountMinor=250000;currency=VND"
        ).getBytes(StandardCharsets.UTF_8);

        Signature modifiedVerifier =
            Signature.getInstance("SHA256withECDSA");
        modifiedVerifier.initVerify(pair.getPublic());
        modifiedVerifier.update(modified);

        if (modifiedVerifier.verify(signature)) {
            throw new IllegalStateException("Modified data was accepted");
        }
        System.out.println("ECDSA sign/verify OK");
    }
}
~~~

Explanation:

- **Private key** is used with **`initSign`**, **public key** with **`initVerify`**. The verifier does not need and should not receive the private key.
- **SHA256withECDSA** typically hashes the message automatically per the `Signature` algorithm. Do not pre-hash when the API expects the message.
- **SecureRandom** does not mean the application chooses nonce `k` directly. The provider handles internal operations; evaluate production providers and HSMs.
- Changing one byte of content invalidates the old signature.
- Many JCA providers return ECDSA signatures in **ASN.1 DER** format, whereas **JWS ES256** specifies raw **`r ∥ s`** format (64 bytes). Use an API or convert encodings properly before embedding in JWTs.
- The example demonstrates bytes from a string; real applications must define canonical bytes, check public key trust, certificates, business authorization, and anti-replay.

## 10. Deployment scenario: transaction voucher signing service

Suppose a platform has **Approval Service** signing payment orders, **Ledger Service** posting to the ledger, and **Audit Service** storing evidence.

~~~mermaid
flowchart TD
    R["Approval request"] --> A["Approval Service: check authorization"]
    A --> B["Canonical payment manifest"]
    B --> K["KMS/HSM: signing key v5"]
    K --> S["Manifest + signature + key version"]
    S --> L["Ledger: Verify + policy"]
    S --> Q["Audit: store evidence"]
    P["Public key / trust store"] --> L
    P --> Q
~~~

Only **Approval Service** needs `Sign` permission. **Ledger** and **Audit** only need the public verification key and trust policy; never copy the private key to those two services merely for verification.

An illustrative manifest:

~~~json
{
  "version": "v1",
  "purpose": "payment-approval",
  "tenantId": "tenant-42",
  "transactionId": "tx-901",
  "amountMinor": 150000,
  "currency": "VND",
  "issuedAt": "2026-11-28T02:00:00Z",
  "keyId": "payment-signing-key",
  "keyVersion": "v5"
}
~~~

You must specify the **exact bytes of the manifest being signed**. Metadata such as algorithm, issuer, version, and key reference must be bound to the object per protocol design to prevent context tampering. Ledger still must verify **tenant, transactionId, unprocessed status, limits, and issuing authorization** even when the signature is valid.

## 11. Signing key lifecycle: from generation to destruction

A signing key must have a clear **owner, purpose, version, usage window, and trust policy**. Lifecycle management aims both to protect the authority to create new signatures and to preserve the ability to check valid evidence.

~~~mermaid
flowchart LR
    A["Generate / import signing key"] --> B["Provision Sign rights and public key"]
    B --> C["Store private key in trust boundary"]
    C --> D["Sign, monitor, and audit"]
    D --> E["Rotation: create new key version"]
    E --> F["Stop signing with old version"]
    F --> G["Revoke / Disable per policy"]
    G --> H["Retain evidence / destroy private key"]
~~~

| Stage | What to do | Risk if done wrong |
|---|---|---|
| **Generation** | Select proper algorithm and parameters, generate with CSPRNG/HSM | Weak private key or exposed at generation |
| **Provisioning** | Grant `Sign` rights, publish authenticated public key/certificate | Verifier trusts wrong key or wrong caller can sign |
| **Storage** | Protect private key, inventory exports and backups | Key leaked from files, images, logs, or copies |
| **Usage** | Restrict signable message types, key usage, and rate | Unauthorized signing or `Sign` API abuse |
| **Rotation** | Generate new key, update verifiers, and shift `Sign` traffic | Verification outage or keeping weak keys too long |
| **Revocation** | Block `Sign`, update trust, investigate affected keys and signatures | Forged signatures continue to be accepted |
| **Retention/Destruction** | Preserve necessary evidence; destroy private key at the right time | Loss of historical evidence or uncontrolled secret copies left behind |

**Cryptoperiod** is the time span during which a key is permitted for a defined purpose. Distinguish the **period for using the private key to create new signatures** from the **period for continuing to use the public key to check historical signatures**. The two intervals need not be equal.

For signing keys, **reaching the end of new signing** does not mean deleting the public verification key immediately. A historical signature may need to be verified years later, depending on retention policies, trusted timestamps, and PKI evidence.

## 12. Key rotation: rotating keys while still verifying old signatures

A periodic rotation workflow can follow this order:

1. Generate a new **private/public signing key v2** and verify usage permissions in KMS/HSM.
2. Publish **public key/certificate v2** over a trusted channel so verifiers are ready.
3. Switch the **Sign** flow from v1 to v2; attach the key version to new artifacts.
4. Monitor `Verify` success rates across all services, regions, and deployments.
5. Stop using v1 for new signatures; establish conditions for continuing historical verification with v1.
6. Disable/revoke and destroy private key v1 per policy after handling dependencies and evidence.

~~~text
Before rotation:
  Sign v1 -> Signature(key=v1) -> Verify with public key v1

During transition:
  Publish public key v2
  Sign v2 -> Signature(key=v2) -> Verify with public key v2
  Old v1 signatures -> checked per timing and trust policy

After rotation:
  No new signing with v1; sign new items with v2.
  Public key v1 may continue to be kept for historical checks.
~~~

**Changing a key ID/alias without changing key material is not meaningful rotation for remediating a compromised key.** You must verify that new cryptographic material or a new version was actually generated.

### 12.1. Routine rotation vs. emergency revocation

**Planned rotation** can have an overlap window where verifiers accept both old and new public keys under defined conditions.

**When a private key is compromised**, it may be necessary to **immediately stop accepting new signatures under the old key**, even if switching causes disruption. Verifiers must enforce revocation information; an un-updated JWKS/trust store cache is a real vulnerability.

Historical signatures are evaluated using evidence of **signing time**, key state at that time, PKI rules, and business requirements. Never automatically assert all old signatures are forged, nor automatically accept all old signatures simply because `Verify` still passes mathematically.

## 13. Key revocation: why disabling in KMS is not enough

Suppose private key v1 was exported from KMS due to misconfiguration. The organization changes v1's state to **DISABLED**.

- The `Sign` API via **KMS** will reject calls if key policies apply properly.
- Someone who copied the **plaintext private key** can still generate signatures elsewhere.
- Verifiers using public key v1 may still accept new signatures if unaware that v1 was revoked.
- Signatures and tokens created during the incident window require investigation; simply deleting the private key in KMS does not erase already-issued signatures.

Incident response workflow:

1. **Scope** the key ID/version, algorithm type, subject, where the private key existed, and suspected exposure window.
2. **Isolate** the abused identity or system holding `Sign` access; block operations in KMS/HSM.
3. **Generate and activate a new key**, apply least-privilege permissions, and publish the new public key/certificate.
4. **Distrust** the old public key or certificate via CA, trust store, or JWKS workflows; handle caches and offline clients.
5. **Investigate signed artifacts**, circulating tokens, anomalous signing requests, and replay possibilities.
6. **Verify in practice** that verification points reject invalid signatures per policy, then plan retention/destruction.
7. **Record incident evidence**, approvals, actions, timestamps, and inspected systems.

### 13.1. Destroying a private signing key differs from destroying a decryption key

When a private signing key is destroyed, the custodian loses the ability to create new signatures with it, but verifying old signatures can still proceed using the **public key** and trust evidence.

Conversely, destroying a **DEK** can make ciphertexts depending on it permanently undecryptable. A **KEK** in envelope encryption has dependencies across many DEKs. Therefore, never impose the same destruction schedule on signing keys, DEKs, and KEKs.

## 14. Signing keys in JWT/JWS and distributed systems

An asymmetric JWT issuing system may use:

| JWS algorithm | Signing key | Verification key | Notes |
|---|---|---|---|
| **ES256** | ECDSA P-256 private key | ECDSA P-256 public key | SHA-256; raw `r ∥ s` signature 64 bytes long before base64url |
| **EdDSA / Ed25519** | Ed25519 private key | Ed25519 public key | Per protocol EdDSA rules |
| **PS256** | RSA private key using RSA-PSS | RSA public key | SHA-256 and PSS parameters per standard |
| **HS256** | HMAC shared secret | Same shared secret | Symmetric MAC, distinct from private/public signing keys |

A JWT/JWS verifier must:

- Accept only **allowlisted algorithms** appropriate for the issuer. A sender-controlled `alg` header must never dictate policy.
- Use **`kid`** to look up the public key from a trusted source bound to the issuer; never fetch keys from untrusted URLs.
- Verify the signature over the **exact JWS signing input** with the standard signature format.
- Validate **issuer, audience, expiration, not-before, scope/claims**, and business conditions.
- When rotating/revoking, update JWKS, caches, active sessions, and token revocation mechanisms if needed.

**Scenario:** Signing has switched to v2, yet one service still caches public key v1. An attacker holding the leaked private key v1 can forge tokens whose signatures the stale service still verifies successfully. Thus, completing rotation/revocation requires **verifying across every verifier**, not merely updating the JWKS endpoint.

A **signed JWT is not an encrypted JWT**. A JWS payload is readable; avoid placing confidential data in a token just because it has a signature.

## 15. Signing keys and envelope encryption: roles in architecture

~~~mermaid
flowchart TD
    P["Data / manifest"] --> S["Sign: private signing key"]
    S --> SI["Signature"]
    P --> E["Encrypt: AES-GCM with DEK"]
    E --> CT["Ciphertext + nonce + tag"]
    K["KMS/HSM protects KEK"] --> W["Wrap DEK"]
    W --> ED["Encrypted DEK"]
    SI --> STORE["Data store / distribution package"]
    CT --> STORE
    ED --> STORE
~~~

| Component | Purpose |
|---|---|
| **Private signing key** | Signs manifests, transaction vouchers, releases, or messages per authorization |
| **Public verification key** | Checks signatures and publisher identity |
| **DEK** | Encrypts content with AES-GCM; requires unique nonce management per encryption |
| **KEK** | Protects DEKs in envelope encryption; can be rotated and rewrapped |
| **HMAC key** | Authenticates messages between parties holding a shared secret; not a public digital signature |
| **SHA-256** | Produces digests, building block of signatures/MACs/KDFs; a digest alone does not authenticate origin |

In a document storage system, a **signed manifest** may contain ciphertext or file hashes, version, subject, purpose, encryption algorithm, key reference, and issuance time. Signing the exact manifest bytes helps protect metadata integrity and origin, provided the verifier trusts the right public key and validates content.

**Replacing a signing key does not automatically require rewrapping DEKs or re-encrypting data.** That is only needed if the system design binds data or manifests in a way requiring migration. Signing key, DEK, and KEK lifecycles should be managed independently with clear metadata links.

## 16. Auditing and monitoring signing keys

A secure system must answer: **who used the signing key, for what, when, and under what authorization decision?**

| Information to log | Audit value |
|---|---|
| **Workload principal / caller identity** | Traces the service invoking `Sign` |
| **Key ID/version, algorithm, purpose** | Distinguishes keys and usage scopes |
| **Timestamp, correlation ID, transaction ID** | Links KMS calls to business operations |
| **Allow/deny result and error codes** | Detects privilege escalation and operational errors |
| **Rotation, disable, revoke, policy change, delete** | Records administrative actions and approvals |
| **`Sign` call frequency and distribution** | Detects anomalous operations by user, region, environment |

**Never log private keys, ECDSA nonces `k`, HMAC secrets, active access tokens, or unnecessary sensitive payloads.** If logging message hashes, evaluate whether content can be inferred from a small value space and restrict log read permissions.

**A KMS audit log does not prove a transaction was approved by an authorized person.** Correlate application logs, approval status, and requester identity with KMS events.

Warning signals include: sudden spikes in `Sign` volume, signing outside expected hours/regions/tenants, anomalous policy changes, high denied-request rates, or verifiers continuing to accept revoked keys.

## 17. Common mistakes with signing keys

| Mistake | Consequence | Prevention |
|---|---|---|
| Copying private keys to services that only verify | Expands theft and forgery surface | Distribute only authenticated public keys |
| Hard-coding private keys in Git or images | Leaks via source, build, CI, logs, and backups | Use KMS/HSM or protected keystores |
| Using one signing key for too many purposes/tenants | Incident blasts across multiple scopes | Separate keys and permissions by risk |
| Signing arbitrary client-supplied payloads | Legitimizes unauthorized content | Enforce business checks before `Sign` API |
| Not authenticating public keys/certificates | May trust signatures from a key-swapping attacker | PKI, trust stores, issuer policies |
| Confusing ECDSA, HMAC, and AES-GCM | Wrong cryptographic purpose and permissions | Distinguish Sign/Verify, MAC, Encrypt/Decrypt |
| Using weak ECDSA nonces `k` | Risks deriving the private signing key | Vetted providers/HSMs, secure entropy |
| Mismatched DER/P1363/JWS formats | Incompatibility or verification errors | Select proper algorithm and encoding |
| Signing JSON without canonical bytes | Two systems cannot verify the same data | Clear canonicalization and schema |
| Checking only `Verify=true` | Accepts expired tokens or unauthorized transactions | Trust, authorization, timing, anti-replay |
| Changing key alias instead of key material | Fails to remediate key compromise | Generate and migrate to new private key |
| Ignoring JWKS/trust caches during revocation | Verifiers still trust compromised key | Verify propagation across all clients |
| Deleting old public keys after rotation | Loses ability to verify historical records | Retain needed public keys and trust evidence |
| Not inventorying private key backups | Key thought destroyed still has copies | Protected backups and controlled destruction |
| Assuming HSM prevents all forgery | Compromised service with `Sign` access can still sign | Least privilege, approvals, rate limits, audit |

## 18. Practical scenario: abused document signing key

An organization uses **KMS signing key v7** to sign electronic invoices. Each invoice includes a signature and key ID/version; customers store the public key/certificate for verification.

**Incident:** signs indicate the service account authorized to call `Sign` was compromised. There is no evidence the private key left the HSM.

Response approach:

1. **Isolate affected identity**: revoke credentials/sessions, strip `Sign` permissions, and block insecure call paths.
2. **Inventory impact**: inspect KMS logs, application logs, and invoices signed during the suspected window; distinguish **signing-permission abuse** from **private key material leakage**.
3. **Generate key v8**, grant least-privilege permissions, and prepare new trust metadata.
4. **Switch signing to v8**; disable/revoke v7 per incident decision.
5. **Update verifiers** at partners and clients, addressing public key/certificate caches and revocation info.
6. **Investigate historical artifacts** using time evidence, approval states, and trusted logs; handle suspicious documents.
7. **Remediate root causes** in IAM, approval policies, workload credentials, rate limits, and auditing.

Signatures produced by an HSM while an account is compromised **can be mathematically valid yet unauthorized in business terms**. Protecting a signing key must therefore include protecting the **signing decision**, not merely keeping key bytes secret.

## 19. System-level testing for signing keys

| Test scenario | Expected result |
|---|---|
| Authorized private key signs, right public key verifies | Succeeds |
| Modify one byte of signed message | `Verify` fails |
| Non-matching public key | `Verify` fails |
| Curve/algorithm outside allowlist | Rejected |
| Truncated signature or wrong DER/P1363 format | Rejected |
| Mathematically valid signature but untrusted certificate | Rejected per policy |
| Principal lacks permission to call KMS `Sign` | Denied and logged |
| User has not approved transaction | App must not call `Sign` |
| Disabled key version but caller attempts `Sign` | KMS denies |
| Verifier still caches revoked public key | Must detect risk of false acceptance |
| JWT has valid signature but wrong issuer/audience/expiry | Rejected |
| Replay already-processed request with valid signature | Anti-replay/business layer rejects |
| Historical signature needing verification after rotation | Follows timing and trust policy, not just `Verify` |
| Destroying private key past cryptoperiod | Only after clearing dependencies; retain appropriate evidence |

Testing is required at **every critical verification point**, including multi-region, restarts, failovers, and caches. Never mark revocation complete merely because a metadata table shows `REVOKED` in one place.

## 20. Self-check questions

**Q1. In asymmetric digital signatures, is the signing key the public key or the private key?**

**Answer:** It is the **private key** used for signing. The corresponding public key is used to verify signatures.

**Q2. Why shouldn't the private key be copied to a service that only needs to `Verify`?**

**Answer:** A verifier only needs a trusted public key. Having the private key confers the ability to create signatures, increasing forgery risk if that service is compromised.

**Q3. Does a digital signature protect payload confidentiality?**

**Answer:** No. A separate encryption mechanism is required if content must be kept secret.

**Q4. Why is the ECDSA nonce `k` especially critical?**

**Answer:** Leakage or improper reuse of `k` can allow the private key to be derived from signatures.

**Q5. Is `Verify=true` enough to accept an invoice or JWT?**

**Answer:** No. You must check trust, identity, expiration, authorization, key usage, context, and anti-replay.

**Q6. Why should a new public key be published before switching signing to the new key?**

**Answer:** So verifiers are ready to verify signatures from the new private key and avoid disruption.

**Q7. Does disabling a private key in KMS stop someone who already copied the signing key elsewhere?**

**Answer:** No. Verifier trust in the compromised key must be revoked and incident response executed.

**Q8. Do old public keys need to be deleted immediately after rotation?**

**Answer:** Not necessarily. They may be needed to verify historical signatures, per policy and time evidence.

**Q9. Is HMAC-SHA-256 the same as SHA256withECDSA?**

**Answer:** No. HMAC uses a symmetric shared secret; ECDSA signs with a private key and verifies with a public key.

**Q10. Can a non-exportable private key in an HSM be abused?**

**Answer:** Yes. A compromised principal with `Sign` permissions can still ask the HSM to sign unauthorized messages.

**Q11. Should signing keys, DEKs, and KEKs share the same destruction policy?**

**Answer:** No. Each type has different purposes and dependencies; destroying a DEK can permanently lose encrypted data, whereas a signing key's public key may still be needed for history.

**Q12. Does a JWT `kid` header prove the public key is trusted?**

**Answer:** No. `kid` is a reference identifier; the key must be fetched from a trusted source and bound to the right issuer/algorithm/policy.

## 21. Signing key design checklist

Before operating a digital signature system, you should be able to answer:

- **Purpose:** Is the key used for invoices, tokens, transaction vouchers, software, or manifests? Are purposes and environments separated?
- **Algorithm:** ECDSA, Ed25519, or RSA-PSS? Do curve/hash, signature encoding, and provider match the protocol?
- **Generation & storage:** Is the private key generated with a secure random source and stored in KMS/HSM/protected keystore? Are exported/backup copies managed?
- **Access:** Who can `Sign`, who can `Verify`, who can change policies or rotate/revoke/delete? Are business permissions separated?
- **Message binding:** Which bytes are signed? Are canonicalization, domain, version, tenant, timestamp, and transaction ID included as needed?
- **Verification:** Does the public key come from a trusted source? Does the verifier check certificates, expiration, revocation status, authorization, and replay?
- **Lifecycle:** Is there a process for transitioning key versions, updating JWKS/trust stores, verifying historical signatures, and emergency revocation?
- **Auditing:** Are identity, key ID/version, business decision, timestamp, and result logged without exposing private keys or sensitive data?
- **Incident response:** If the private key leaks or the `Sign` API is abused, can you isolate, rotate keys, handle caches, and identify affected artifacts?

**Remember:** A **signing key** in asymmetric digital signatures is the **private key used to generate signatures**; the **public verification key** is used to check them. Signing key security must go beyond protecting key material: you must control **who may sign, the signed bytes/context, public key trust sources, rotation, revocation, historical evidence, and auditing**. These requirements link digital signatures to KMS/HSM, symmetric/asymmetric key management, envelope encryption, and the entire secure key lifecycle.
