# Signature key lifecycle

In the **Digital signatures** chapter of the **SECURITY_KEY_MANAGEMENT_FUNDAMENTALS** module, the *signature key lifecycle* is the process of managing a **digital signature key pair** from defining its purpose, generating keys, distributing the public key, activating and using the private key, through rotation, stopping signing, revocation, and destruction. The lifecycle also encompasses the ability to **verify signatures issued in the past**, even after the private key has been retired.

Digital signatures help detect changes to signed data and verify that a signature matches a **trusted public key**. They do not encrypt data by themselves, do not prove the signer is authorized to execute the transaction, and do not guarantee legal standing or non-repudiation without mechanisms managing identity, signing time, key usage rights, and audit evidence. In system design, a private signing key is a sensitive asset: leaking the private key or abusing signing API permissions can produce forged signatures that appear completely valid cryptographically.

This lesson links asymmetric signatures with symmetric cryptography, **KMS/HSM**, authorization, digital certificates and **PKI**, `kid`/JWKS, auditing, incident recovery, and algorithm upgradability. **Envelope encryption** is referenced to contrast signing key lifecycles with encryption key lifecycles.

## 1. Learning objectives

After this lesson, you can:

- Distinguish **private signing key**, **public verification key**, key ID, digital certificate, trust anchor, and lifecycle states.
- Design signing authorization, issuance, and verification flows, including keys in **KMS/HSM**, signed-content protection, and audit logging.
- Plan **rotation** without breaking verification of tokens, documents, and artifacts signed with old keys.
- Explain differences among **retire/disable**, **revoke certificate**, **compromise**, and **destroy private key**.
- Assess risks when a private key leaks, a workload with `Sign` access is compromised, or `kid`/public key info is unauthenticated.
- Identify metadata and evidence required to verify historical signatures, respond to incidents, and destroy keys at the right time.

## 2. Where do signing keys sit in a cryptographic system?

A digital signature key pair consists of a **private key used to create signatures** and a **public key used to verify**. The private key must stay secret; the public key can be published, yet verifiers must be certain that public key is bound to the **right identity or issuer**.

| Object | Function | Lifecycle rules |
| --- | --- | --- |
| **Private signing key** | Creates new signatures. | Generate securely, keep secret, strictly restrict `Sign` access, stop signing at end of term, destroy per policy. |
| **Public verification key** | Verifies signatures per algorithm. | Publish via trusted channel; may need longer retention than the private key for historical verification. |
| **Key ID / `kid`** | Selects candidate key/version. | Must be scoped to namespace/issuer; does not prove key trustworthiness or grant usage rights. |
| **X.509 Certificate** | Binds public key to identity under PKI mechanisms. | Manage validity, key usage, certificate chain, and revocation status separately from key material. |
| **Signature** | Result of signing data bytes per protocol. | Must be stored or transmitted with appropriate algorithm/key identifier/format for verification. |
| **Audit record** | Logs key creation, usage, rotation, policy changes, and destruction. | Protect integrity and retention period; never include private keys or sensitive secrets. |

Comparison with other key types:

- **Encryption keys** (AES DEK, RSA/EC recipient keys in appropriate encryption schemes) protect **content confidentiality**, serving a different purpose from signing keys.
- **KEKs** in **envelope encryption** protect DEKs used to encrypt data; KEK/DEK lifecycles may require **rewrapping** or **re-encrypting** data. Rotating a signing key normally requires **switching new signing operations and managing historical verification keys**, not re-encrypting every signed document.
- **HMAC keys** are shared symmetric secrets for generating/checking MACs. Anyone holding the secret can produce a MAC, so HMAC does not separate signer from verifier the way asymmetric digital signatures do.

Never reuse a private key for incompatible purposes. For example, an Ed25519 key generated for signing must not be used directly as an AES key or an X25519 key merely because the algorithm names look related.

## 3. Lifecycle model and logical states

A practical lifecycle can be modeled as follows:

```mermaid
flowchart TD
    A["Define policy and owner"] --> B["Generate key pair, register key ID"]
    B --> C["Distribute authenticated public key"]
    C --> D["Activate private key for new signing"]
    D --> E["Sign per permissions and audit"]
    E --> F{"Rotation due / risk change?"}
    F -->|"Not yet"| E
    F -->|"Scheduled rotation"| G["Generate and publish new key"]
    G --> H["Switch new signing to new key"]
    H --> I["Old key: historical verification only"]
    I --> J["Private key no longer needed"]
    J --> K["Destroy private key, keep needed evidence"]
    F -->|"Suspected leak or abuse"| L["Lock signing rights / incident response"]
    L --> M["Revoke trust/certificate per scope"]
    M --> G
```

Not every service names or supports the same state transitions. The table below is a **logical model** for policy design, not a universal KMS API standard.

| Logical state | New signing allowed? | Old signatures verified? | Explanation |
| --- | --- | --- | --- |
| `PENDING` | No | Possibly no signatures yet | Key generated but not activated; public key may be pre-published. |
| `ACTIVE` | Yes, if authorized | Yes | Used for intended purpose, scope, and validity period. |
| `VERIFY_ONLY` / `RETIRED` | No | Possibly yes | Stopped creating new signatures; retains public key/trust needed for historical signatures. |
| `SUSPENDED` / `DISABLED` | No | Policy-dependent | Key paused for investigation or incident handling; does not automatically mean all old signatures are wrong. |
| `COMPROMISED` | No | Requires evidence evaluation | Signs of private key leakage/abuse; may be unable to tell which signatures are genuine. |
| `REVOKED` | No | Depends on system type, time, and evidence | Certificate/trust/rights revoked per appropriate mechanism; not equivalent to deleting key material. |
| `DESTROYED` | No | Possibly yes via public key | Private key eliminated within controlled scope; public key and evidence may still need retention. |

**Two distinct lifetimes:** *the period allowed to create new signatures* (*signing/usage cryptoperiod*) typically ends earlier than *the period needing to verify historical signatures*. Never use the new-signing expiration date as the date to wipe all related public keys or certificates.

## 4. Phase 1 — Policy and signing key classification

Before generating a key pair, determine precisely **what object the signature protects** and who is authorized to request signing.

1. **Purpose:** JWT/JWS, artifact signing, document signatures, transaction signatures, audit events, CA certificates, or internal signing keys. Each carries a different trust model.
2. **Owner and scope:** which application owns it, dev/test/prod environment, tenant, workload identity, privilege domain, and approvers.
3. **Algorithm/profile:** e.g., Ed25519, ECDSA P-256, RSA-PSS, or another protocol/standard-permitted algorithm; specify signature format and how signing input is built.
4. **Cryptoperiod:** activation time, rotation schedule, end-of-signing time, public key/certificate retention period, and evidence archival workflow.
5. **Incident lifecycle:** how to immediately lock `Sign` upon suspected leak, propagate notices to verifiers, evaluate signed tokens/documents, and update trust stores.
6. **Availability and recovery:** if HSM/KMS fails, must the system reject signing? Are multi-region availability, backup mechanisms, or approved standby keys needed?

For example, a key signing **short-lived access JWTs** has a different verification window from a key signing **records archived for decades**. Never force one rigid rotation schedule or destruction policy across all of them.

### 4.1. Algorithm policy and signing input format

Signing protects **a specific byte sequence**, not directly the "meaning" of JSON/XML or a document. If two parties serialize differently, verification can fail.

- Specify exact signed data, UTF-8 encoding, canonicalization, field ordering, version, and domain separation.
- Include context like `purpose`, `issuer`, `tenant`, `documentType`, `protocolVersion` in the signed content if allowed by the protocol.
- For `Sign` APIs, clarify whether input is the **message** or a **digest**, avoiding double hashing or signing something different from what the verifier checks.
- Fix **accepted algorithms** at the verifier; never let adversary-sent headers unilaterally dictate key types/algorithms.

For instance, JWS `ES256` uses fixed-width ECDSA signature format `R || S`, whereas some Java JCA APIs return ECDSA ASN.1 DER. Use a JOSE library or convert formats precisely; the two byte representations are not interchangeable.

## 5. Phase 2 — Key generation and identity registration

**Generation** determines whether the private key is strong from the start. Private keys must be created via a CSPRNG, vetted key-generation mechanism, or appropriate HSM/KMS; never construct private keys from timestamps, predictable UUIDs, reused seeds, or `java.util.Random`.

| Action required | Purpose |
| --- | --- |
| Generate key pair with standard algorithm, length, and parameters. | Avoid weak keys or keys mismatched to the signature profile. |
| Prefer generating the private key inside KMS/HSM if non-exportable is required. | Reduce places where private key material exists. |
| Assign an immutable/namespaced key ID and, if supported, version. | Trace signatures to exact key and version; avoid tenant/environment mix-ups. |
| Attach `purpose`, owner, state, creation timestamp, activation/retirement times. | Support policy, rotation, reporting, and auditing. |
| Test the key pair with a trial sign/verify within allowed scope. | Verify operational readiness before release. |

A key ID is normally a **reference label**. It must not contain the private key or grant access rights. A **dynamic alias** can point to the active signing key, yet issued signatures should carry an identifier or trace mechanism for the **actual physical key**, because the alias may shift to another key after rotation.

Do not equate a **certificate serial number** with a key ID: a single key pair can receive a new certificate or multiple certificates depending on policy; during certificate renewal, the key pair may also be replaced, yet those are two distinct governance decisions.

## 6. Phase 3 — Storing private keys, publishing public keys, and granting permissions

### 6.1. Private key storage

A private signing key is confidential and often high-privilege. Appropriate protection depends on sensitivity:

- **HSM/KMS:** use non-exportable private keys when supported; workloads invoke `Sign` via authenticated identities. A KMS may be backed by HSMs, though hardware guarantees, backup capabilities, and APIs vary by product.
- **Keystores and secret stores:** if forced to place keys application-side, enforce least-privilege access, encryption at rest, runtime provisioning, backup controls, and memory exposure limits.
- **Never embed private keys** in source code, Git history, container images, public configs, logs, telemetry, crash dumps, or support tickets.
- **Backup/recovery:** for non-exportable private keys, rely on provider redundancy or a key-replacement strategy rather than assuming normal backup files can restore them. Rehearse recovery before an incident.

Holding private keys in an HSM prevents many **key-material extraction** risks, yet does not stop a compromised workload from using its existing `Sign` permissions to issue real signatures. Hence **controlling signable content** and API permissions is just as critical as where the key is stored.

### 6.2. Distributing public keys within the right trust domain

Three common models exist:

| Model | How verifiers receive keys | Mandatory checks |
| --- | --- | --- |
| **JWKS** for JWT/JWS issuers | Fetch public key set from trusted configured endpoint; pick candidates by `kid`. | Bind issuer, algorithm, purpose, `aud`/`exp`/`nbf`, cache policy; never trust URLs/keys supplied by tokens themselves. |
| **X.509 PKI** | Use signer certificate and CA chain/trust anchor. | Certificate signatures, trust path, name/identity, key usage/EKU, validity period, and proper revocation. |
| **Pinning / internal trust store** | Public key/fingerprint distributed via protected configuration or deployment channels. | Version management, synchronized updates, anti-rollback, and access control over trust store changes. |

**Public keys do not need secrecy, yet authentication is mandatory.** If an application carelessly trusts a public key sent alongside a signature, an attacker can generate their own key pair, self-sign, and attach their public key.

## 7. Phase 4 — Activating and using the signing key

A secure signing operation requires both **business authorization** and **cryptographic key usage permission**. Reference flow:

```mermaid
sequenceDiagram
    participant Client as Requesting subject
    participant App as Signing service
    participant Policy as Business policy/IAM
    participant KMS as KMS/HSM
    participant Audit as Audit log
    Client->>App: Request signing of object and context
    App->>Policy: Authenticate requester, purpose, permissions
    Policy-->>App: Allow / deny
    App->>App: Canonicalize exact data to sign
    App->>KMS: Sign(keyId, message/digest, algorithm)
    KMS->>KMS: Check workload identity and key policy
    KMS-->>App: Signature or error
    App->>Audit: actor, keyId, requestId, purpose, outcome
    App-->>Client: Signature + keyRef + protocol metadata
```

Enforce separation of permissions:

| Role | Appropriate permissions | Do not grant by default |
| --- | --- | --- |
| Signing workload | `Sign` with specific key and purpose. | Export private key, edit IAM/policy, delete key. |
| Verification service | Read trusted public keys and verify signatures. | `Sign` or read private keys. |
| Security/key admin | Create, rotate, disable, schedule deletion with approval. | Arbitrarily sign business transactions. |
| Business approver | Approve signable objects and limits. | Read or export private keys if unnecessary. |
| Auditor | View logs, metadata, policies, and permission changes. | Sign, modify policies, or delete audit evidence. |

**Signing logs** can include `keyId`, `algorithm`, `actor`, `requestId`, `operation`, timestamp, and outcome; when content traceability is needed, a digest of the **canonicalized data** or a transaction reference can be stored per policy. Never log private keys, API credentials, or unnecessary sensitive plaintext.

**Curbing API abuse:** constrain signable data types, validate transactions, apply rate limits, require approvals for high-value actions, and alert on anomalous signing spikes. Each signature must match the business subject's authorization, not merely the service's IAM role.

### 7.1. Java 17 example: signing and verifying Ed25519

This snippet uses JCA to illustrate **two distinct capabilities**: creating signatures needs the private key, verifying uses the public key. This is a single-process example with an ephemeral in-memory key pair, **not** a production private-key storage solution.

```java
import java.nio.charset.StandardCharsets;
import java.security.KeyPair;
import java.security.KeyPairGenerator;
import java.security.Signature;

public class SigningLifecycleDemo {
    static byte[] sign(KeyPair pair, byte[] message) throws Exception {
        Signature signer = Signature.getInstance("Ed25519");
        signer.initSign(pair.getPrivate());
        signer.update(message);
        return signer.sign();
    }

    static boolean verify(
            java.security.PublicKey publicKey, byte[] message, byte[] signature)
            throws Exception {
        Signature verifier = Signature.getInstance("Ed25519");
        verifier.initVerify(publicKey);
        verifier.update(message);
        return verifier.verify(signature);
    }

    public static void main(String[] args) throws Exception {
        KeyPair pair = KeyPairGenerator.getInstance("Ed25519").generateKeyPair();
        byte[] original = "type=release;version=4;artifact=app.jar"
                .getBytes(StandardCharsets.UTF_8);
        byte[] signature = sign(pair, original);

        System.out.println("Original valid: "
                + verify(pair.getPublic(), original, signature));

        byte[] changed = "type=release;version=5;artifact=app.jar"
                .getBytes(StandardCharsets.UTF_8);
        System.out.println("Changed valid: "
                + verify(pair.getPublic(), changed, signature));
    }
}
```

With Java/providers supporting Ed25519, expected output is `true` and `false`. Production use also requires **verifying the public key belongs to an authorized signer**, managing key ID/versions, enforcing policies per message type, preventing replay where protocol requires, and logging. Never infer that successful signature generation automatically makes the transaction valid.

When moving to KMS/HSM, application code may **not receive an exportable private key object**. Instead, the application invokes the `Sign` API with key ID, algorithm, and message/digest per service contract; the public key is exported/published via an appropriate API for recipients to check.

## 8. Phase 5 — Rotation and zero-downtime rollout

Rotation creates a new signing key pair and **shifts new signing** to the new key. Scheduled rotation differs from handling a **compromised key**: when leakage is suspected, waiting until the normal cycle ends allows attackers to keep issuing forged signatures.

A safe rotation workflow:

1. **Prepare:** create a new private/public key, register a new `keyId` (or KMS version), validate policy, and distribute the public key to trusted sources.
2. **Publish-before-use:** ensure verifiers can retrieve the new public key before the signer starts using it. Account for caches, propagation, and deployment regions.
3. **Switch signing:** switch the signer to the new key for all new objects; record the cutover point and key ID in signature metadata.
4. **Verification overlap:** verifiers can accept both old and new public keys during a bounded window while old signatures remain valid.
5. **Retire old signing key:** revoke `Sign` permissions on the old private key; remove the old signing path from dynamic aliases, pipelines, and fallback permissions.
6. **Retain evidence:** continue retaining old public keys/certificates, metadata, trust info, and evidence needed for historical verification.
7. **Dispose:** destroy the old private key only after addressing redundancy, incident investigation, backups, and retention policies.

```mermaid
sequenceDiagram
    participant KMS as KMS/HSM
    participant Issuer as Issuer/Signer
    participant JWKS as JWKS/trust store
    participant API as Token verifier
    Note over Issuer,API: Phase 1: tokens use kid=v1
    Issuer->>KMS: Create signing key v2, verify Sign
    KMS-->>Issuer: keyId v2 + public key v2
    Issuer->>JWKS: Publish v2 alongside v1
    API->>JWKS: Refresh public key list
    JWKS-->>API: v1, v2
    Issuer->>Issuer: Switch signer to v2
    Issuer-->>API: New token kid=v2
    API->>API: Verify using public key v2
    Note over Issuer,API: v1 remains only to verify old tokens
    Issuer->>KMS: Disable Sign permission on v1
    Note over API: Wait out v1 token TTL + cache/skew per policy
    Issuer->>JWKS: Stop publishing v1 when safe
```

### 8.1. Example: JWT and JWKS lifecycle

Suppose issuer `https://id.example.test/` issues JWTs with `kid=auth-2026-a`. When rotating to `kid=auth-2026-b`, the signer must publish public key `b` **before** issuing tokens with `kid=b`.

Verifiers must pin the **trusted issuer** and JWKS source; use `kid` only to find keys **within the trusted set**, validate the signature, allowed `alg`, `aud`, `iss`, `exp`, `nbf`, and application conditions. Never load public keys from arbitrary token-supplied URLs via `kid`, `jku`, or `x5u` unconstrained by policy.

There is no single formula for the overlap window. Calculate it from **maximum token lifetime**, clock skew, propagation time, JWKS caching, and offline verifier cases; the issuer may also need to enforce a cutoff for stopping old-key signing. Avoid leaving old public keys in token trust sets indefinitely without a business reason.

### 8.2. Example: artifacts or documents with long-lived signatures

A release file `app.jar` can be signed via a manifest containing the artifact's SHA-256, version, publisher, and policy. Years later, the original private signing key has been destroyed, yet audit systems may still need:

- the signed manifest bytes and original signature;
- the matching public key/certificate, algorithm, key ID, and signature format;
- trust-path evidence at the relevant point in time;
- trusted signing-time info (if required), certificate status, CRL/OCSP/evidence archived per procedure;
- audit records linking the signature to an approved release workflow.

A timestamp **self-declared by the signer** does not prove signing time by itself; where proof of time is needed, use a trusted timestamping service or an appropriate independent recording process.

## 9. Phase 6 — Retire, revoke, and destroy the private key

Concepts often confused:

| Action | What does it actually do? | What does it not do by itself? |
| --- | --- | --- |
| **Retire / disable signing key** | Stops creating new signatures with the old private key. | Does not erase issued signatures or automatically notify every verifier. |
| **Revoke certificate** | Announces the certificate is no longer trusted under PKI policy. | Does not destroy every private key copy or erase signed data. |
| **Remove public key from JWKS** | Verifiers reading current JWKS may stop picking that key. | Does not destroy the private key or clear every verifier caching the old key. |
| **Destroy private key** | Eliminates key material within controlled scope (and handles related copies). | Does not erase forged signatures or data an attacker previously extracted. |
| **Retain verification evidence** | Keeps public keys/certificates and evidence needed for historical checks. | Does not allow using the old private key for additional signing. |

When using PKI, evaluating historical signatures may depend on signing time, revocation time, verification policy, and confidence in time evidence. **Do not assume all old signatures become invalid after a certificate is revoked**, nor assume all old signatures remain trustworthy when the private key leaked. Analyze forgery risk across the relevant timeframe.

Destroying a private key too early can eliminate signing system recovery options or hinder investigations; destroying it too late preserves an attack surface. Inventory key replicas, standby regions, backups, accounts authorized to use the key, test/prod environments, and retention constraints. With KMS/HSM, destruction operations and waiting periods depend on the provider.

## 10. Phase 7 — Responding to key compromise or signing-permission abuse

Two distinct scenarios exist:

**Scenario A: private signing key was exported/leaked.** Adversaries can sign outside the system; KMS audits may **not see** those signatures. Locking the KMS `Sign` API alone is insufficient if the adversary already holds a copy of the private key.

**Scenario B: private key stays non-exportable in HSM, yet a workload with signing rights is hijacked.** The adversary lacks the raw private key yet can invoke legitimate `Sign` calls. Audits, signed-content approvals, and quotas become critical investigation sources.

A minimum response workflow:

1. **Isolate:** block compromised workload identities, revoke tokens/credentials, and disable signing with the suspect key as appropriate to incident severity.
2. **Scope:** identify `keyId`/version, systems, issuers, tenants, certificates, signed objects, suspected exposure window, and scope of issued signatures; correlate application and KMS audits.
3. **Issue new key:** generate a new key pair, protect the private key, publish the public key via a trusted channel; switch new signing.
4. **Revoke trust:** for PKI, use certificate revocation mechanisms; for JWT/JWKS, plan trust updates, token invalidation, or shortened acceptance windows; for artifacts, publish advisories and replace with trusted releases.
5. **Assess history:** locate suspicious signatures, cross-check independent timestamps, logs, business requests, and object data; never treat every signature matching the old key as sufficient proof of the signer.
6. **Recover and prevent recurrence:** fix the entry point, tighten permissions, add monitoring, verify systems, and document investigation findings.

**You cannot "revoke a signature" that was copied merely by changing a key ID.** What you can do is adjust **acceptance policies**, revoke certificates, update trust anchors, execute incident response, and remediate illegitimately signed objects.

### 10.1. Does an incident affect historical signatures?

The answer depends on timing and evidence. If the private key leaked at an unknown time, an attacker could forge signatures and embed arbitrary timestamps inside the content. Signing-time evidence from a trusted source, tamper-evident logs, release records, and long-term validation mechanisms help assess whether a signature was created **before** or **after** the exposure.

Avoid simplistic rules like "a signature dated before revocation is definitely valid": dates inside a document can be self-declared by the signer; PKI and business logic apply different verification rules. Also never equate a trusted timestamp with verification of business authorization.

## 11. Design example: signing payment vouchers

An application comprises `transaction-service`, `signing-service`, KMS/HSM, and `verification-service`.

Once a payment request is approved, `transaction-service` submits a signable object containing fields such as:

```json
{
  "schemaVersion": 2,
  "purpose": "approved-payment",
  "transactionId": "tx-7821",
  "amountMinor": 250000,
  "currency": "VND",
  "tenantId": "t-17",
  "approvedAt": "2026-11-28T02:00:00Z"
}
```

This is **illustrative business data**, not a standard signature format. The system requires a single serialization rule (canonical JSON or a specified binary format), and `approvedAt` here is only a business field—it does not prove trusted signing time by itself.

Implementation flow:

```text
1. transaction-service authenticates requester, approval rights, and limits.
2. signing-service checks purpose, tenant, schema version, and approval state.
3. signing-service canonicalizes signing bytes and selects current alias per policy.
4. KMS checks Sign permission and creates signature with non-exportable private key.
5. System stores signature, actualKeyId, alg, schemaVersion,
   canonical payload reference, requestId, and audit record.
6. verifier retrieves public key from controlled trust store, verifies signature.
7. verifier confirms transaction is unexpired, not replayed,
   not canceled at business level, and within allowed tenant scope.
```

When rotating `key-a` to `key-b`, old objects continue carrying `actualKeyId=key-a` or an equivalent identifier so they remain verifiable. Do not store **only** the alias `current-signing-key` as the sole reference because the alias target changes after rotation.

A signing key registry might track metadata as follows:

| Field | Example | Role |
| --- | --- | --- |
| `keyId` | `payments-sign-v2` | Identifies the concrete key in a defined namespace. |
| `purpose` | `approved-payment` | Prevents using the key to sign other object types. |
| `algorithm` | `Ed25519` | Pins the algorithm and format the verifier must use. |
| `state` | `ACTIVE` or `VERIFY_ONLY` | Determines whether new signing rights remain active. |
| `activeFrom` / `signUntil` | Policy-defined timestamps | Controls the window for using the private key for new signatures. |
| `publicKeyRef` | URI in trust store | Helps verifiers locate the authenticated public key. |
| `certificateRef` | Certificate reference if using PKI | Tracks trust chain, validity period, revocation status. |
| `owner` / `tenantScope` | `payments-prod` / `t-17` | Separates accountability and permission scope. |

Metadata varies across products and protocols; the goal is **interpreting historical signatures and tracing permissions**, not forcing the exact same schema onto every platform.

## 12. Distinguishing lifecycle strategies by signature type

| Context | Historical verification window | Public key distribution mechanism | Key considerations |
| --- | --- | --- | --- |
| **Short-lived access JWT** | Typically tied to token TTL + cache/skew. | JWKS bound to issuer. | Publish before use, check `iss`, `aud`, `exp`, `alg`; respond to key leaks via token policy. |
| **Artifact/software release** | Can be long, spanning many deployments. | Public key/trust store, code-signing certificate. | Sign manifest and artifact hash, prevent rollback, retain provenance and time evidence. |
| **Long-term archived documents** | May outlive certificate or algorithm lifetimes. | Archived PKI/certificate chains and trust evidence. | Trusted timestamps, revocation info at relevant time, algorithm migration over time. |
| **Application transactions** | Matches record retention and business obligations. | Trust registry per tenant/issuer. | Transaction rights, canonical payload, anti-replay, audit per signing request. |
| **Inter-service messages** | Matches message TTL and protocol policy. | Service identity, certificates/trust store. | Workload authentication, signature purpose, synchronized rotation, and clock skew. |

The same Ed25519 or ECDSA algorithm can serve multiple contexts, yet **not necessarily the same key pair**. Separating keys by purpose and environment limits blast radius if one application is compromised.

## 13. Typical mistakes

| Mistake | Consequence | Prevention |
| --- | --- | --- |
| Storing private signing key in Git, images, or logs. | Anyone with a copy can sign outside KMS. | Non-exportable where suitable; secret management, leak scanning, and key replacement on leak. |
| One workload holding `Sign`, `Disable`, `Delete`, and `UpdatePolicy`. | Privilege abuse and hard traceability. | Separation of duties, least-privilege IAM, approvals for dangerous ops. |
| Trusting a public key sent alongside a signature without source checks. | May accept forged signatures under adversary's key. | Trusted trust store/issuer/cert chain; `kid` only selects candidate keys. |
| Not publishing new public key before switching the signer. | New tokens/signatures rejected by verifiers. | Prepare JWKS/trust/certs, account for caches, and test rollout. |
| Deleting old public keys immediately upon rotation. | Unexpired signatures/tokens fail verification. | Define verification overlap and retain history as needed. |
| Letting old private keys keep signing indefinitely. | Expands attack surface and blurs key epochs. | Cut over and retire old private keys per policy. |
| Changing alias or key name without replacing key material. | Suspected compromised key material stays in use. | Generate a genuinely new key pair; update trust and signing rights. |
| Assuming KMS/HSM alone stops unauthorized signing. | Hijacked workload still makes valid `Sign` calls. | Input validation, business authorization, quotas, and auditing. |
| Confusing `Sign(message)` with `Sign(digest)`. | Double hashing or incompatible signed data. | Follow API contract, pin algorithm and signing input. |
| Sharing one key for JWTs, payments, and artifact signing. | Compromise in one domain spreads across apps. | Separate keys by purpose/tenant/issuer where appropriate. |
| Treating self-declared date fields as evidentiary timestamps. | Cannot prove true signing time in disputes. | Collect trusted timestamps and logs when long-term verification is needed. |
| Revoking a certificate and assuming all private key copies are gone. | Key can still be abused wherever copies remain. | Combine trust revocation with scoped material disabling/deletion. |
| Destroying decryption private keys and signing private keys under one policy. | May lose ability to decrypt old data or keep signing private keys too long. | Classify by purpose: signing needs public keys to verify; encryption may need private keys to decrypt. |

## 14. Operational checklist for a signature key lifecycle

1. **Identification:** does each signing key have clear owner, purpose, issuer/tenant, environment, key ID/version, and algorithm?
2. **Key generation:** is the private key created with proper CSPRNG/KMS/HSM, export/backup rules, and key-pair verification tests?
3. **Authorization:** who can `Sign`, who administers/deletes, who verifies? Are there approval policies for signed content?
4. **Trust:** are public keys/JWKS/certificates distributed via authenticated sources, never accepted arbitrarily from untrusted input?
5. **Signing input:** are byte format, version, hashing, encoding, algorithm, and domain separation defined?
6. **Auditing:** are signing calls, admin actions, key ID, actor, request ID logged, with anomaly alerts and no secret leakage?
7. **Rotation:** are new keys pre-published, new signing switched, old keys stopped from signing, and verifiers able to validate valid old signatures?
8. **Revocation:** is there a response plan for private key leaks, revoking certificates/trust, and invalidating tokens or artifacts per protocol?
9. **Historical verification:** are public keys, cert chains, time/revocation evidence, and business records retained per policy?
10. **Destruction:** are key copies, backups, dependencies, and approvals inventoried before destroying a private key?
11. **Recoverability:** have KMS/HSM outages and mechanisms to fail over to a new key during signing disruptions been rehearsed?
12. **Upgradability:** is there a plan to change algorithms and formats as security standards or retention requirements evolve?

## 15. Self-check questions

1. Why can a private signing key be destroyed while its public verification key still needs to be kept?
2. What is the difference between rotating a signing key and rewrapping DEKs when rotating a KEK in envelope encryption?
3. A JWT has a `kid` matching a key in JWKS. What steps are still required to decide whether the token is valid?
4. Why should a new public key be published before the signer starts signing with the new private key?
5. When an HSM disallows exporting the private key, why can a compromised workload still create unauthorized signatures?
6. How do revoking a certificate, revoking `Sign` permissions, removing a key from JWKS, and destroying a private key differ?
7. If a document-signing private key leaks at an unknown time, can all old signatures be assumed trustworthy by default? What evidence is needed?
8. Why can storing only the alias `current` with old signatures fail after rotation?
9. For long-retained documents, why is a signer-declared `signedAt` insufficient as evidence of signing time?
10. How can transaction signing rights, KMS admin rights, and audit rights be separated to reduce impact if one identity is compromised?

**Key takeaway:** Protecting digital signatures means protecting **the entire lifecycle of signing authority and verification key trustworthiness**. Generating strong keys is only the start; the system must govern who signs and what content is signed, store private keys securely, publish authenticated public keys, rotate keys with transition windows, handle key compromise, retain historical evidence, and destroy private keys at the proper time.
