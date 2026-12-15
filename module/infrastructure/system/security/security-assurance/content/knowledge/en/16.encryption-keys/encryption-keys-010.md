# Cryptographic Evidence: Proving Cryptographic Controls Operate Properly

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Explain **cryptographic evidence** in security assurance: what evidence shows cryptographic mechanisms are selected, implemented, configured, and operated to meet objectives.
2. Distinguish **design evidence, source/configuration evidence, deployment evidence, runtime evidence, test evidence, and provider attestations**, and understand the inferential limits of each type.
3. Build a **cryptographic inventory** spanning protected data, algorithms, protocols, keys/certificates, usage sites, owners, and lifecycles.
4. Assess evidence for **encryption in transit, encryption at rest, application-level encryption, key management, digital signatures, MACs, hashing, and certificate lifecycles**.
5. Understand how KMS/HSM, envelope encryption, key rotation, access separation, revocation, and cryptographic erasure shape assurance.
6. Design positive, negative, and failure tests for TLS, data encryption, signature verification, key usage permissions, rotation/revocation, and recovery.
7. Evaluate **provenance, integrity, freshness, scope, completeness, confidentiality, and reproducibility** of evidence artifacts.
8. Apply these practices to a Java/Spring Boot system featuring APIs, databases, brokers, workers, payment providers, KMS, and backups; build risk-control-evidence mappings with clear conclusion bounds.

This lesson belongs to the **Encryption and Keys** chapter of the **SECURITY_SECURITY_ASSURANCE** module. The module's goal is **evidence-based assessment** confirming a system meets security objectives—from risks and security controls through testing, audits, finding remediation, and continuous assurance. For cryptography, the question is not merely "is encryption turned on?" but **"is the right data protected by appropriate mechanisms, are keys securely governed, do verifiers check properly, and what evidence proves this on the running version?"**

## 2. What Is Cryptographic Evidence?

**Cryptographic evidence** is verifiable information with clear provenance and scope supporting a claim about **the design, implementation, or operation of cryptographic controls**.

Examples of claims needing proof:

- Connections between clients and APIs accept only organization-permitted protocols/cipher suites.
- Sensitive data in databases/object storage is encrypted per policy with protected keys.
- Applications fetch keys from approved KMS/secret managers rather than hard-coding keys in source or images.
- Only authorized workloads/roles can invoke KMS encrypt/decrypt.
- Data undergoes integrity/authenticity checks prior to processing.
- Certificates are validated for exact hostnames, chains, validity, and trust policies.
- Key rotation/revocation are executed and verifiable.
- When a key is suspected exposed, the organization executes containment, re-encryption/rewrap, and impact assessment.
- Outdated cryptographic methods are identified and replaced under crypto agility plans.

**Having a crypto library in the dependency tree does not prove the system uses it properly. Having an encryption setting does not prove all data copies are encrypted. Having KMS does not prove KMS calling permissions are restricted.** Assurance must connect claims to scoped artifacts, tests, and runtime evidence.

### 2.1. Crypto Assurance Is More Than Checking Algorithms

A cryptographic mechanism can use strong algorithms yet fail because:

- Keys are committed to Git or written to logs.
- Nonces/IVs are improperly reused.
- Certificates skip hostname verification.
- JWTs are signed yet verifiers accept wrong issuers/audiences.
- Data is encrypted yet plaintext persists in caches, traces, or exports.
- Key rotation swaps only an alias while legacy data relies on unmanaged old keys.
- Decrypt permissions are granted to too many services.
- Recovery or backups resurrect previously revoked keys/credentials.

Therefore, cryptographic assessment must span **algorithms + protocols + implementations + key lifecycles + data flows + access controls + operations + evidence**.

## 3. From Claim to Verifiable Evidence

An assurance conclusion should follow a clear structure:

- **Claim:** what the organization seeks to prove.
- **Argument:** why the design and controls are expected to meet the objective.
- **Evidence:** artifacts, tests, configurations, runtime records, and assessment outcomes.
- **Assumptions:** assumptions regarding cloud providers, clients, HSMs, trust roots, clocks, or data.
- **Scope:** services, environments, regions, tenants, builds, key versions, and timeframe.
- **Limitations:** untested paths, indirectly verified copies, or out-of-scope dependencies.
- **Decision:** pass/fail/insufficient-evidence status and residual risk owner.

Example claim: "All Internet-to-Transfer-API connections in production authenticate the server and use TLS configurations matching the approved baseline."

Evidence must link the TLS baseline, load balancer/gateway configs, backend TLS termination, endpoint scan results, negative tests with wrong/expired/untrusted-chain certs, deployment revisions, and untested paths. A "TLS enabled" line on a checklist is insufficient to support this claim.

## 4. Distinguishing Evidence Types

| Evidence Type | What Does It Prove? | Example | Limitation |
| --- | --- | --- | --- |
| **Design evidence** | Can the intended mechanism meet the objective? | Crypto architecture, threat model, key hierarchy | Does not prove deployment |
| **Source/code evidence** | Which libraries and logic does code invoke? | Encryption/decryption, signature verification reviews | Does not prove production runs that build/config |
| **Configuration evidence** | How are policies/configs declared? | TLS policies, KMS key policies, storage encryption settings | May differ from runtime or have bypasses |
| **Deployment evidence** | Which artifacts/configs shipped, and where? | Release IDs, image digests, IaC revisions | Does not prove live runtime behavior |
| **Runtime evidence** | How is the system actually operating? | TLS handshakes, KMS audit logs, cert statuses | May cover only one point in time/path |
| **Test evidence** | What occurred in tested scenarios? | Wrong-key, tampered ciphertext, revoked cert | Does not prove untested cases |
| **Operational evidence** | Are controls executed continuously? | Rotation records, access reviews, expiry alerts | Requires checking sampling and completeness |
| **Independent assessment** | What did reviewers inspect and in what scope? | Audit reports, pentests, attestations | Doesn't auto-cover all services/keys/regions |
| **Provider assurance** | Which controls does the platform provider supply? | KMS docs, compliance reports | Must verify scope, shared responsibility, validity period |

### 4.1. Evidence Is Not an Arbitrary Screenshot

A cloud console screenshot can help check one setting at one moment, yet typically lacks collector identity, timestamp, account/project, region, resource ID, runtime mapping, policy exceptions, and post-collection integrity.

Store **sourced exports, API/config snapshots, contextualized command outputs, test reports, and deployment references** where fitting. Screenshots serve as supplements, never sole evidence for critical controls.

## 5. Cryptographic Inventory: Know Where Cryptography Runs

Coverage cannot be proven without knowing what cryptographic mechanisms exist across the system.

| Attribute | Details to Record |
| --- | --- |
| Asset/data class | Data, secrets, messages, credentials, or assets needing protection |
| Security objective | Confidentiality, integrity, authenticity, or related goals |
| Location/data flow | APIs, databases, brokers, object stores, backups, vendors |
| Algorithm/protocol | TLS, AES-GCM, RSA/ECDSA, HMAC, hash/KDF |
| Parameters | Key size, mode, tag, curve, protocol version, digest, salt/work factor per policy |
| Key/certificate ID | Reference identifier; never store secret/private keys |
| Key owner/provider | Team, KMS/HSM, or external provider |
| Usage/purpose | Encrypt, decrypt, sign, verify, wrap, derive |
| Access principals | Authorized workloads/roles |
| Lifecycle | Creation, activation, rotation, suspension, revocation, destruction |
| Environment | Dev/test/staging/prod, region, tenant, or boundary |
| Evidence refs | Configs, tests, audit logs, attestations, and reviews |
| Exception/deprecation | Legacy uses, expiries, compensating controls, and replacement plans |

### 5.1. Inventories Must Tie to Data Flows

An application may encrypt its database while simultaneously sending plaintext to a broker, logging payloads, saving CSVs in object storage, syncing analytics, creating backups under another policy, persisting caches, or calling payment providers.

Accordingly, inventories must link **data class → data flow → cryptographic boundary → key → consumer → evidence**. An isolated list of algorithms is insufficient. Every entry needs an owner and review date; whenever sensitive fields, broker topics, or vendor consumers are added, inventories must update under change control.

## 6. Policy-Aligned Algorithm and Configuration Selection

Assurance must demonstrate cryptographic choices **fit objectives and applicable standards/versions**, rather than compiling a static forever-list of algorithms.

Questions:

- Is the goal confidentiality, integrity, authenticity, or key establishment?
- How long must data stay protected and against what attacker capabilities?
- Are algorithms, modes, and parameters permitted by the baseline?
- Are libraries actively maintained and invoked via safe APIs?
- Are downgrades or fallbacks to weak algorithms possible?
- Are validated cryptographic modules/certifications mandated in this environment?
- Is there a replacement plan when algorithms/protocols deprecate?

| Group | Purpose | Example | Do Not Confuse |
| --- | --- | --- | --- |
| **Symmetric encryption** | Encrypt/decrypt with secret key | AES-GCM | Does not solve key distribution on its own |
| **Asymmetric cryptography** | Public/private key pairs | Signatures, protocol key establishment | Not always suited for directly encrypting huge payloads |
| **AEAD** | Confidentiality + integrity/authenticity of ciphertext and AAD | AES-GCM, ChaCha20-Poly1305 | Requires nonce management and tag verification |
| **Hash** | One-way digest | SHA-256 fingerprints | Plain hashes are not encryption |
| **MAC/HMAC** | Integrity/authentication via shared key | HMAC-SHA-256 | Lacks non-repudiation among parties sharing the key |
| **Digital signature** | Verify signatures via public key | Artifact/document signing | Does not keep data confidential on its own |
| **Password KDF** | Store password verifiers | Argon2id, scrypt, PBKDF2 per policy | Never substitute plain fast hashes for KDFs |

Examples show only common primitive families. Specific selections must come from **organizational baselines, exact standard editions, approved libraries, and threat models**.

## 7. Evidence for Encryption in Transit

**Encryption in transit** protects data crossing connections or trust boundaries. Examine every hop, not just public endpoints:

- Browser/mobile → CDN/load balancer.
- Load balancer → API Gateway.
- Gateway → Spring Boot service.
- Service → database.
- API → broker.
- Worker → payment provider.
- Service → KMS/secret manager.

| Claim | Evidence |
| --- | --- |
| Endpoints enforce baseline TLS | TLS handshake scans and listener configs |
| Server certs match hostnames and trust chains | Certificate chain/hostname tests |
| Clients reject untrusted certificates | Negative tests with wrong, expired, or untrusted-CA certs |
| Internal hops protected per policy | Service mesh/mTLS/gateway configs and connection tests |
| Zero out-of-policy plaintext fallbacks | Protocol reviews and downgrade tests |
| Certificate lifecycles governed | Inventories, expiry alerts, renewal/rotation logs |
| Private keys protected | KMS/HSM/secret manager settings, access policies, audits |

### 7.1. TLS Termination and Downstream Hops

If TLS terminates at a load balancer, inspect the **load balancer → application** hop. Never claim end-to-end encryption solely because browsers show HTTPS. If an internal segment uses plaintext inside a network boundary, explicitly state which legs are encrypted, which are not, the rationale, risk treatment, and scope.

### 7.2. Checking Client-Side Certificate Validation

An HTTPS client carrying a custom trust manager that accepts all certificates defeats server authentication, even if traffic remains encrypted.

Tests should cover valid/invalid hostnames, trusted/untrusted chains, expired/not-yet-valid certs, revocation behavior per selected mechanism, and banned protocols/ciphers. Never use `trust all` or disable hostname verification in production to "quick-fix" certificate errors.

## 8. Evidence for Encryption at Rest

**Encryption at rest** may operate across storage/media, database/tablespaces, file/object storage, application-level fields/records, backups/snapshots, and endpoints/devices. A system may combine layers yet must clearly state **which layer defends against which threat**.

Evidence should include:

- Encryption configs on database instances/clusters.
- Encryption settings and key references on buckets/objects.
- Policies blocking creation of unencrypted storage resources.
- KMS key policies and principals allowed to encrypt/decrypt.
- Live runtime metadata of real objects/snapshots.
- IaC plans/deployment states and negative tests with new resources.
- Audit logs tracking encryption or key-association edits.

Storage encryption does not protect against workloads allowed to read plaintext, admins with decrypt rights, SQL injection reading through the app, plaintext sitting in logs/exports/caches, exposed backup keys, or services holding overbroad KMS privileges. Combine **encryption + access control + key management + data minimization + monitoring**.

## 9. Envelope Encryption: DEKs and KEKs

A common model is **envelope encryption**:

- **DEK (Data Encryption Key):** key encrypting the actual data.
- **KEK (Key Encryption Key):** key protecting/wrapping DEKs.
- KMS/HSM holds or controls the KEK; apps obtain encrypt/decrypt results per policy.
- Ciphertext and encrypted DEKs can sit alongside required metadata; plaintext keys never enter logs or unprotected stores.

```mermaid
flowchart TD
    P["Plaintext"] --> E["AEAD encryption with DEK"]
    D["DEK"] --> W["KMS/KEK wraps DEK"]
    E --> C["Ciphertext + nonce + tag + AAD metadata"]
    W --> ED["Encrypted DEK"]
    C --> S["Database / Object Storage"]
    ED --> S
    S --> R["Authorized application"]
    R --> K["KMS unwrap/decrypt DEK"]
    K --> D2["DEK in protected process memory"]
    D2 --> DEC["AEAD decrypt + verify tag"]
    DEC --> OUT["Plaintext only after verification"]
```

### 9.1. Envelope Encryption Evidence

- Reviewed key hierarchy diagrams and data flows.
- KMS key IDs/aliases and policy revisions.
- App configs referencing exact key IDs.
- Audit logs covering encrypt/decrypt/unwrap, principals, contexts, and timestamps.
- Tests with wrong key IDs, tampered ciphertext, wrong AAD, and unauthorized callers.
- Evidence proving plaintext DEKs never reach logs or persistent stores.
- Tested procedures for rotating KEKs and handling DEKs.

### 9.2. AAD Binds Context

AEAD accepts **Additional Authenticated Data (AAD)**: unencrypted data whose integrity is verified alongside ciphertext. For example, AAD binds `tenantId`, `recordType`, or `schemaVersion` so ciphertext cannot be moved into another context and still verify.

AAD is neither secret nor a replacement for authorization. Use consistent **canonical encoding** across encrypt/decrypt; ambiguous string concatenation can create subtle mismatches or bypasses.

## 10. Key Management: Lifecycle Is Central to Evidence

A key lifecycle generally includes:

1. **Generation:** generating keys using approved random sources and mechanisms.
2. **Registration/activation:** recording metadata, purpose, owner, algorithm, and state.
3. **Distribution/binding:** granting key permissions to authorized principals.
4. **Storage/protection:** KMS/HSM/secret stores and access controls.
5. **Use/monitoring:** logging operation metadata and spotting anomalous calls.
6. **Rotation/rekey:** changing keys on schedules, risks, or events.
7. **Suspension/revocation:** halting usage on suspected leaks, misuse, or expiry.
8. **Archival/recovery:** preserving decryption rights for retention-bound data if policy mandates.
9. **Destruction:** destroying under authority and verifying exact scope.
10. **Retirement:** closing metadata, clearing old dependencies, and retaining scheduled evidence.

Key inventories should log Key ID/version, purpose, algorithm, creation/activation timestamps, owner, provider, environment/region, principals, state, rotation/review dates, dependencies, recovery needs, and evidence references.

**Never store raw keys, private keys, seeds, or secret values inside inventories/evidence.** Use reference IDs and protected repositories.

## 11. KMS/HSM: Evidence of Permissions, Config, and Operations

KMS/HSMs supply key creation, storage, execution, and management features, yet do not automatically ensure applications use them safely.

Assurance questions:

- Were keys created via proper mechanisms inside the right account/region/environment?
- Are key purposes/usages constrained?
- Do policies contain wildcard principals or overly broad admin/decrypt grants?
- Can services decrypt arbitrary ciphertexts or only valid contexts?
- Is separation of duties enforced between key admins and data operators?
- Are KMS audit logs enabled, protected, and monitored?
- Is rotation supported for the active key type, and does data actually move to new keys?
- Do disable/revoke actions affect workloads and recovery as intended?
- Are backups/replication/cross-region behaviors aligned?
- Do provider outages trigger weak fallbacks?

Practical evidence includes KMS key metadata, key/IAM policy exports, cloud audit events, IaC/deployment states, access reviews, positive/negative tests, rotation reports, and provider assurance reports.

### 11.1. Module Certification Is Not Full-System Certification

If an HSM/crypto module carries validation under a specific scheme, verify exact module/version/firmware/operational mode, validated configs, in-scope algorithms/services, and how the application handles keys/permissions/plaintext/lifecycles.

A component certification never proves **an entire application or crypto workflow** satisfies every requirement.

## 12. Key Access Control and Separation of Duties

Keys are privileged assets. Consider separating rights to create keys, edit policies/aliases/rotations, invoke encrypt/decrypt/sign/verify, disable/revoke/destroy, and administer audit logs.

Developers may need to deploy services without implicitly holding rights to decrypt all production data. SREs may operate KMS without needing to read business plaintext.

Evidence includes revisioned IAM/KMS policy exports, `principal → action → resource` mappings, access reviews, negative tests from unauthorized roles, audit events for policy edits, and break-glass records carrying scope/expiry/approvals.

**A policy JSON that looks tight on paper** still requires checking role inheritance, group memberships, resource policies, organization policies, service-linked roles, and live runtime identities.

## 13. Key Rotation: What Does Replacing a Key Mean?

"Rotating a key" can describe distinct operations:

- Switching key versions to encrypt new data.
- Rewrapping DEKs under a new KEK version.
- Re-encrypting data under a new DEK.
- Replacing endpoint certificates/private keys.
- Replacing API secrets or signing keys.
- Replacing trust roots or partner keys.

| Action | What Changes | Evidence Required |
| --- | --- | --- |
| **KEK rotation** | DEK-protecting key changes; encrypted DEKs may be rewrapped | Key versions, rewrap completion, decrypt tests, old-key retirement plan |
| **DEK rotation** | Data re-encrypted with new data key | Record coverage, re-encryption jobs, integrity/decrypt checks |
| **Certificate renewal** | Certificate/validity changes; private key may stay or rotate | Cert inventory, deployment, handshake, and expiry tests |
| **Signing-key rotation** | Verifiers trust new key and handle legacy signatures per policy | JWKS/trust updates, key overlap, old-key revocation/verify plans |

A "KMS rotation completed" log does not prove every ciphertext transitioned. Reports must state which key version protects new data, which key protects legacy data, when old keys retire, and which records remain unmigrated.

## 14. Revocation, Compromise, and Key Incidents

When keys/certificates are suspected exposed, organizations must **block unauthorized usage and assess dependent data/objects**.

Steps:

1. Confirm key ID/version, owner, purpose, scope, and compromise indicators.
2. Preserve audit evidence of key and workload operations.
3. Assess exposure window, principals that used the key, and potentially accessed data.
4. Disable/revoke per workflows and business safety constraints.
5. Rotate/rekey, update trust configurations and credential consumers.
6. Re-encrypt/rewrap data where required and feasible.
7. Check certificates, JWT signing keys, message signatures, and integrations.
8. Monitor errors, unauthorized calls, and fallbacks.
9. Test that old keys are rejected on blocked paths.
10. Decide residual risk and notify where obligations apply.

### 14.1. Disabling Does Not Equal Destroying

Disabling halts key usage while retaining metadata or policy-governed recoverability. Destroying can render data permanently undecryptable. Separate **containment, revocation, retirement, and destruction**.

### 14.2. Key Compromise Hits Signatures and Encryption Differently

- Exposing an **encryption key** can allow reading previously encrypted data.
- Exposing a **signing private key** can allow forging signatures trusted by verifiers.
- Exposing an **HMAC key** can allow forging valid MACs and messages.
- Exposing a **TLS private key** carries impacts depending on protocols, forward secrecy, timing, and past traffic capture.

Incident response must match **key purpose** and real dependencies, rather than treating everything generically as a "leaked key."

## 15. Certificate Lifecycle and PKI Evidence

A digital certificate is an object in a trust model, not merely a file with an expiration date.

Inventories should record Subject/SAN and service identities, Issuer/CA, chains/trust stores, serials/fingerprints, validity, public key types/parameters, key usage/extensions, private key storage/providers, principals, environments, endpoints, owners, renewal/rotation, and revocation evidence.

Common claims:

- Certificates were issued by CAs/issuers within trust policy.
- Hostname/service identities validate accurately.
- Certificates are neither expired nor not-yet-valid.
- Private keys are absent from repositories/images/logs.
- Renewals run ahead of expiry without creating weak fallbacks.
- Consumers update trust states post-revocation/replacement.
- Zero weak test/self-signed certs linger in production outside approved exceptions.

OCSP/CRL and revocation mechanisms vary; caches, network failures, and client support impact results. Never declare "instant global revocation" if architecture cannot guarantee it. Describe **selected mechanisms, failure behavior, and practical limits**.

## 16. Digital Signatures, MACs, and Hashes: Proving the Exact Objective

| Mechanism | Who Can Create? | Who Verifies? | Supporting Evidence |
| --- | --- | --- | --- |
| **Digital signature** | Holder of private signing key | Holder of public key and trust policy | Signature validation, cert/key provenance, signed content |
| **MAC/HMAC** | Holder of shared secret | Holder of identical secret | MAC verification, key access policy, replay/context tests |
| **Cryptographic hash** | Anyone computing the digest | Comparing digest against trusted source | Hash algorithm, source integrity, chain-of-custody |
| **AEAD tag** | Holder of encryption key on encrypt | Holder of key on decrypt | Tamper tests, nonce/AAD rules, tag verification |

A file paired with a SHA-256 checksum does not prove who produced the file. If an attacker alters both the file and checksum in the same place, checks still pass. To prove provenance, use **trusted channels, digital signatures, HMACs with protected keys, immutable evidence stores, or trusted signing/reconciliation workflows**.

Signatures verify integrity and origin under a trust model while leaving content readable. Confidentiality requires separate encryption. Password verifiers typically demand **salted password hashing/KDFs with fitting parameters**, requiring zero decryption capability—never replace KDFs with plain fast hashes.

## 17. Cryptographic Implementation Evidence in Java/Spring Boot

Java apps should use **JCA/JCE and maintained libraries/SDKs configured per policy**; never invent algorithms, padding, random generators, or protocols.

### 17.1. Authenticated AES-GCM Example

The sample below illustrates AEAD usage structure. In live systems, fetch keys from KMS or controlled providers; never hard-code static keys in source or reuse nonces with the same key.

```java
public final class FieldEncryption {
    private static final String TRANSFORMATION = "AES/GCM/NoPadding";
    private static final int TAG_BITS = 128;
    private static final int NONCE_BYTES = 12;

    private final SecureRandom secureRandom;
    private final DataKeyProvider keyProvider;

    public EncryptedValue encrypt(
            String keyReference,
            byte[] plaintext,
            byte[] canonicalAad) throws GeneralSecurityException {

        SecretKey dataKey = keyProvider.activeEncryptionKey(keyReference);
        byte[] nonce = new byte[NONCE_BYTES];
        secureRandom.nextBytes(nonce);

        Cipher cipher = Cipher.getInstance(TRANSFORMATION);
        cipher.init(
            Cipher.ENCRYPT_MODE,
            dataKey,
            new GCMParameterSpec(TAG_BITS, nonce),
            secureRandom
        );
        cipher.updateAAD(canonicalAad);

        byte[] ciphertextAndTag = cipher.doFinal(plaintext);
        return new EncryptedValue(
            keyReference, nonce, ciphertextAndTag, "AES-256-GCM", 1);
    }

    public byte[] decrypt(
            EncryptedValue value,
            byte[] canonicalAad) throws GeneralSecurityException {

        SecretKey dataKey = keyProvider.keyForDecryption(
            value.keyReference(), value.keyVersion());

        Cipher cipher = Cipher.getInstance(TRANSFORMATION);
        cipher.init(
            Cipher.DECRYPT_MODE,
            dataKey,
            new GCMParameterSpec(TAG_BITS, value.nonce())
        );
        cipher.updateAAD(canonicalAad);

        // AEAD tag is verified in doFinal.
        // Never use plaintext if verification fails.
        return cipher.doFinal(value.ciphertextAndTag());
    }
}
```

This is a **teaching sample**, not a production-ready class. `DataKeyProvider` and `EncryptedValue` are illustrative abstractions. You must add:

- Key version governance and migration.
- Nonce **non-repetition under the same key** per chosen model/usage limits.
- Validation of lengths, encodings, versions, and input bounds.
- Consistent canonical AAD binding tenant/record/schema where appropriate.
- Zero logging of keys/plaintext or sensitive context.
- Safe authentication tag error handling returning zero partial plaintext.
- Memory, concurrency, and key cache management per threat model.
- Tests for tampering, wrong AAD, wrong keys, nonce metadata, and rotation.

### 17.2. Implementation Evidence

- Code reviews confirming `AES/GCM/NoPadding` or policy-approved transformations.
- Reviews of `SecureRandom`/provider sources and key retrieval.
- Tests flipping one ciphertext bit, altering tags, and mismatching AAD.
- Runtime evidence of key IDs/versions and KMS-calling principals.
- Source/image/repository scans for hard-coded keys or secrets.
- Verification that plaintext never enters logs/traces/errors.
- Confirming deployed build digests match reviewed source/test reports.

### 17.3. Example Flaw to Detect

```java
// DANGEROUS CONFIGURATION ILLUSTRATION ONLY - DO NOT USE.
Cipher cipher = Cipher.getInstance("AES/ECB/PKCS5Padding");
cipher.init(Cipher.ENCRYPT_MODE, hardCodedKey);
byte[] encrypted = cipher.doFinal(plaintext);
```

Flaws: ECB fails to provide fitting integrity/authenticity protection; hard-coded keys extract easily from source/images; lacks key lifecycle, nonce/IV handling, AAD/context, and access/rotation evidence.

## 18. Cryptographic Testing: Positive, Negative, and Failure

A test plan must prove **valid paths work and invalid paths fail closed**.

| Test ID | Scenario | Expected Result |
| --- | --- | --- |
| CRYPTO-01 | Encrypt/decrypt with valid key and context | Plaintext recovered accurately |
| CRYPTO-02 | Ciphertext altered | AEAD/signature verification fails |
| CRYPTO-03 | AAD differs in tenant/record | Decryption fails |
| CRYPTO-04 | Non-existent or wrong-purpose key ID | Rejected, zero weak fallbacks |
| CRYPTO-05 | Principal lacks decrypt rights | KMS denies and audits |
| CRYPTO-06 | Invalid nonce metadata | Input safely rejected |
| CRYPTO-07 | TLS cert has wrong hostname | Client rejects |
| CRYPTO-08 | Expired cert or untrusted chain | Client rejects per policy |
| CRYPTO-09 | Banned protocol/cipher suite | Negotiation fails |
| CRYPTO-10 | Key rotation while legacy data persists | Data decrypts per plan; versions traceable |
| CRYPTO-11 | Old key disabled/revoked | Behavior matches policy; rights don't reopen |
| CRYPTO-12 | KMS timeout/outage | Zero hard-coded/plaintext fallbacks |
| CRYPTO-13 | Signed artifact tampered | Signature verification fails |
| CRYPTO-14 | Wrong issuer/public key | Signature/JWT verification fails |
| CRYPTO-15 | Replaying validly signed message | Anti-replay/business state checks block if needed |
| CRYPTO-16 | Restore from backup with old ciphertext | Recovery follows key lifecycle safely |
| CRYPTO-17 | Rotation/re-encryption job crashes mid-run | Safe retries, explicit partial states |
| CRYPTO-18 | Logs/exceptions on decrypt error | Zero keys or plaintext exposed |

One passing encrypt/decrypt test proves only that a single data/key/context tuple works; it does not prove all records/stores are protected, keys aren't overshared, backups/exports/logs share policies, or rotation/revocation work in production.

Negative tests must verify the exact cause. A decrypt request returning 403 because no user logged in does not prove KMS blocks unauthorized principals. Test with an **authenticated yet unauthorized principal** to probe the true boundary.

## 19. Failure Modes and Evaluating Failure Behavior

Cryptographic controls require defined behavior when dependencies or inputs fail:

- KMS/HSM unreachable or high latency.
- Expired certificates or failed renewals.
- Signing key rotated while verifiers hold stale trust.
- Secret caches retaining revoked keys.
- Clock skew breaking validity/expiry checks.
- Bad AEAD tags or truncated ciphertext.
- A cloud region missing the new key version.
- Failed key backups/replication.
- Partial rotation jobs halting mid-run.
- Providers altering default algorithms or dropping cipher suites.

If KMS is down, apps cannot decrypt sensitive data—yet may keep serving public or read-only operations that don't need that key per policy. Specify which operations proceed, which halt, retries, alerts, and emergency exception authority. **Never fall back to plaintext or hard-coded keys solely for availability.**

Test exponential backoff retries, circuit breakers, queue reconciliation, duplicate payment guards, post-crash rotation resumption, backup restores with historical key versions, and monitoring that distinguishes permission denies, corrupt ciphertexts, and provider outages.

## 20. Crypto Agility and Managing Obsolete Algorithms

**Crypto agility** is the ability to update algorithms, parameters, key formats, certificates, and protocols cleanly as security requirements shift.

Programs require inventorying algorithms/protocols/key versions; classifying legacy/approved/deprecated against versioned baselines; locating dependencies across source/runtime/certificates/data stores/vendors; prioritizing by exposure and protection lifespan; designing legacy data migrations; bounding overlaps; verifying rollbacks avoid weak configs; and retaining evidence of rollouts, tests, and exceptions.

If legacy ciphertext relies on old algorithms or keys, updating config for new writes does not migrate historical records. Define a **data-at-rest migration strategy**, post-migration verification, and disposition of unmigratable records.

## 21. Cryptographic Erasure: Evidence of Erasure via Keys

**Cryptographic erasure** renders data undecryptable by appropriately disposing of required keys, provided data was solidly encrypted and all related key copies are governed.

Claims require proving:

- All in-scope data was genuinely encrypted using the identified keys/DEKs.
- Zero plaintext copies linger outside defined scope.
- Zero recoverable key copies, key backups, escrows, or wrapped keys exist under the threat model.
- Key destruction executed under proper authority with provider confirmation in scope.
- Decryption capability is verifiably lost.
- Exports, logs, caches, and vendor copies were assessed separately.

Rotating a KEK usually preserves decryption of old data under another key version; it never proves data erasure. Disabling can be reversible; destruction can be irreversible. If keys are shared across tenants/records, destroying keys can wipe data that must stay retained. Inspect key hierarchies and dependency graphs before accepting erasure claims.

## 22. Third-Party, Cloud Providers, and Shared Responsibility

Parts of cryptography may run under cloud providers, payment processors, SaaS platforms, or service meshes.

| Control Area | What Provider May Manage | What Customer Must Still Own |
| --- | --- | --- |
| KMS/HSM infrastructure | Service infra protection, module ops per service | Key policies, principals, key purposes, lifecycles |
| Storage encryption | Underlying platform encryption mechanism | Enabling proper configs, picking keys, access control |
| TLS endpoints | Managed edge cert handling per service | TLS policies, origin/backend hops, trust |
| Certificate authorities | Issuing/maintaining CAs per contract | Checking hostnames, trust roots, renewals, usage |
| Backup encryption | Platform encryption | Scope, retention, restore access, key dependencies |
| Audit logging | Emitting event sources | Enabling, collecting, protecting, monitoring, retaining evidence |
| Payment provider crypto | Provider-controlled segments | Data minimization, integration security, contract reviews |

When relying on reports/attestations, check in-scope services/regions, audit periods, customer-configured controls, exceptions, complementary user entity controls, subprocessors, and alignment to exact keys/services/tenants. Never treat broad cloud certifications as proof that every tenant KMS policy is configured securely.

## 23. Cryptographic Evidence Package: Dossier Structure

An evidence package may organize into:

1. **Claim and scope:** control ID, service, data classes, environment, region, build.
2. **Crypto inventory:** algorithms, protocols, keys/certificates, owners, dependencies.
3. **Design:** architecture, threat model, key hierarchy, trust boundaries.
4. **Configuration:** TLS/KMS/storage/IAM settings, policy versions.
5. **Implementation:** source reviews, dependency versions, secure coding findings.
6. **Deployment:** artifact digests, IaC revisions, runtime mappings.
7. **Verification:** positive/negative/failure tests and independent assessments.
8. **Operations:** key rotations, access reviews, expiries, revocations, audit logs.
9. **Exceptions:** legacy algorithms, provider limits, approved risk decisions.
10. **Conclusion:** evidence coverage, limitations, residual risk, next review triggers.

Metadata should include Evidence ID, claim/control ID, system/build, environment/region, crypto object, policy version, method, collected-at UTC, collector/source, outcome, scope, limitations, integrity/provenance, and reviewer/owner.

Evidence can hold sensitive key IDs, certificate metadata, architectures, IAM principal names, or configurations. Store in access-controlled repositories; never put private keys/secrets/plaintext into artifacts; redact unneeded details; protect integrity/provenance; enforce evidence retention; and distinguish originals, extracts, and redacted copies.

## 24. Sample YAML: Cryptographic Control Evidence

The sample below serves strictly for learning and designing evidence records. Placeholders are not evaluated configs.

```yaml
cryptographic_assurance:
  service: "scheduled-transfer-platform"
  assessment_id: "CRYPTO-ASSURANCE-DEMO"
  build_id: "<release-or-image-digest>"
  environment: "<environment>"
  region: "<region>"
  scope:
    data_classes:
      - "transaction-record"
      - "customer-contact"
    flows:
      - "client-to-api"
      - "api-to-database"
      - "worker-to-payment-provider"
      - "backup-and-restore"

  crypto_inventory:
    - id: "CRYPTO-TLS-EDGE"
      purpose: "Protect client-to-api transport"
      protocol: "TLS"
      baseline_ref: "<approved-crypto-baseline-version>"
      endpoint: "<endpoint-reference>"
      owner: "<platform-owner>"
      evidence:
        - id: "EV-TLS-HANDSHAKE"
          type: "runtime-test"
          artifact: "<protected-link>"
          collected_at: "<UTC-time>"
          result: "pending"
          scope: ["<tested-hosts>"]
          limitations: ["<untested-internal-hops>"]

    - id: "CRYPTO-DB-AT-REST"
      purpose: "Protect database storage"
      mechanism: "<provider-or-application-encryption>"
      key_reference: "<non-secret-key-id>"
      owner: "<data-platform-owner>"
      evidence:
        - id: "EV-DB-ENCRYPTION-CONFIG"
          type: "configuration-and-runtime"
          artifact: "<protected-link>"
          result: "pending"

    - id: "CRYPTO-APP-FIELD"
      purpose: "Protect selected sensitive fields"
      algorithm: "AES-GCM"
      key_management: "KMS envelope encryption"
      aad_context: ["tenant-id", "record-type", "schema-version"]
      owner: "<application-owner>"
      evidence:
        - id: "EV-AEAD-TAMPER-TEST"
          type: "negative-test"
          artifact: "<protected-link>"
          result: "pending"

  key_management:
    provider: "<KMS-or-HSM>"
    key_policy_version: "<policy-revision>"
    principals_reviewed: false
    rotation:
      method: "<KEK-rewrap-or-DEK-reencrypt>"
      last_verified_at: null
      old_key_dependencies: "<inventory-reference>"
    revocation_test:
      result: "not_assessed"
      evidence_ref: null

  assurance:
    design_effectiveness: "not_assessed"
    operating_effectiveness: "not_assessed"
    findings: []
    exceptions: []
    limitations:
      - "<scope-or-provider-evidence-limit>"
    residual_risk_owner: "<authorized-risk-owner>"
    conclusion: "insufficient_evidence"
    next_review_trigger:
      - "New data flow, key purpose, provider or crypto baseline"
      - "Key compromise, rotation failure or certificate incident"
```

Key reference, certificate ID, and artifact fields are **identifiers or controlled paths**, never places to paste secret values. Never commit key material into Git, Markdown, tickets, or standard evidence manifests.

## 25. Risk–Control–Evidence Matrix

| Risk | Control Objective | Control | Evidence |
| --- | --- | --- | --- |
| R-CR-01: API traffic eavesdropping | Protect data in transit | TLS policies, hostname validation | Handshakes/configs, wrong-cert tests |
| R-CR-02: plaintext in storage | Protect data at rest per scope | DB/object/backup encryption | Runtime metadata, KMS key refs, access policies |
| R-CR-03: keys leaked in source | Keep secrets out of code/artifacts | KMS/secret providers, secret scanning | Repo/image scans, runtime identities |
| R-CR-04: unauthorized decrypt | Only authorized workloads use keys | KMS IAM/key policies, least privilege | Policy reviews, unauthorized principal tests, audits |
| R-CR-05: tampered ciphertext | Detect modification | AEAD or proper integrity mechanisms | Bit-flip/AAD mismatch tests |
| R-CR-06: expired certs | Maintain peer authentication | Inventory, renewals, monitoring | Expiry alerts, renewal tests, live endpoint checks |
| R-CR-07: old keys used post-rotation | Clean transitions and retirements | Key rotation/re-encryption plans | Key version maps, decrypt/rewrap tests |
| R-CR-08: signing key compromised | Stop forged signatures being trusted | Revocation/trust updates | Wrong-key/revoked-key verification tests |
| R-CR-09: backups undecryptable in DR | Maintain controlled recoverability | Backup key lifecycles, restore procedures | Restore drills, key access audits |
| R-CR-10: KMS outage triggers weak fallback | Prevent security downgrades on errors | Failure policies, circuit breakers, retries | Fault tests, runtime logs |
| R-CR-11: deleting keys leaves copies | Scoped crypto-erasure | Key dependency inventories, destruction workflows | Key lifecycle attestations, decryptability checks |
| R-CR-12: undetected legacy algorithms | Crypto agility | Inventories, deprecation reviews, migrations | Scans/reports, approved exceptions, retests |

One KMS key can protect multiple data classes; one data class can span TLS, application encryption, database encryption, and backups. Maintain canonical key/control IDs and many-to-many mappings—never extrapolate one flow's evidence across all flows.

## 26. Case Study: Cryptographic Assurance for a Money Transfer Platform

### 26.1. Hypothetical Architecture

- Mobile/web clients connect to an API Gateway.
- Transfer API runs on Java/Spring Boot.
- PostgreSQL stores accounts, transactions, and transfer schedules.
- Brokers and payment workers process transactions asynchronously.
- KMS manages KEKs; the app uses DEKs for selected sensitive fields.
- Object storage holds export files and backups.
- SIEM stores security events; payment provider is external.
- CI/CD manages artifacts and deployments.

### 26.2. Protection Objectives

1. **Confidentiality in transit:** data unreadable across defined trust boundaries.
2. **Confidentiality at rest:** in-scope stores encrypted per policy.
3. **Integrity/authenticity:** ciphertexts, messages, and artifacts verified before use.
4. **Key protection:** only authorized principals use keys per purpose.
5. **Availability/recoverability:** valid data recovers cleanly without exposing keys.
6. **Lifecycle:** rotation, revocation, backups, and destruction governed.
7. **Evidence:** claims backed by build-, region-, and period-specific tests/runtime evidence.

### 26.3. Evidence Plan

| Control | Verification | Artifact |
| --- | --- | --- |
| Edge TLS | Scan handshakes, invalid certs, hostnames | Endpoint tests + listener configs |
| Internal mTLS/TLS | Service-to-service tests and trust configs | Mesh/gateway policies + runtime events |
| DB encryption | Instance/storage metadata and key mappings | Cloud config exports + KMS policies |
| Field AEAD | Tamper, wrong AAD, wrong key | Integration test reports + code reviews |
| KMS access | Allowed/denied principals | Key policies + audit logs |
| Worker identity | Service impersonation and out-of-scope calls | Workload IAM/mTLS tests |
| Key rotation | KEK rewraps and old/new key verification | Rotation run reports + record coverage |
| Backup recovery | Restores using needed key versions | DR tests and access audits |
| Signing | Altered artifacts or wrong signing keys | Signature verification tests |
| Incident readiness | Key disable/revoke drills and responses | Tabletops/runbooks + evidence |

### 26.4. Hypothetical Finding: TLS Valid at Edge Yet Plaintext on Internal Hop

Testing reveals mobile → gateway uses TLS, yet gateway → Transfer API runs HTTP over an internal network. The organization previously reported "all application traffic encrypted in transit."

- **Finding:** claim exceeds evidence scope.
- **Risk:** attackers with a network foothold can observe traffic between gateway and API.
- **Root cause:** internal trust boundaries assumed safe without assessment/evidence.
- **Treatment:** enable TLS/mTLS per architecture, verify service identities and trust roots; any exception requires formal risk treatment.
- **Retest:** verify exact hop, invalid-cert tests, and service-to-service authentication.
- **Evidence:** config revisions, deployed builds, handshake reports, and negative tests.
- **Conclusion:** prior claim unsupported; publish only retested scope.

### 26.5. Hypothetical Finding: KMS Rotated Yet Old Ciphertexts Keep Old Key

Dashboards show automatic rotation enabled, yet record metadata indicates numerous DEKs remain wrapped under old versions.

- **Finding:** KEK rotation did not automatically rewrap all data keys.
- **Risk:** if the old key version is compromised, dependent data faces exposure.
- **Treatment:** inventory wrapped DEKs, rewrap per policy, verify backups/replicas, and retain old keys until dependencies resolve.
- **Retest:** decrypt old/new records under matching versions; check old key usage and coverage.
- **Evidence:** key version maps, job reports, decrypt tests, audits.
- **Conclusion:** report separately "new encryptions use current key" and "legacy wrapped keys pending"—never merge into "all keys rotated."

### 26.6. Release Decision

If TLS, KMS, and AEAD tests pass yet **backup restores remain untested**, the conclusion is not "cryptography fully assured." Reports must note verified controls, unassessed backup/restore, DR test owner/deadline, release gates or exceptions, and retest criteria ahead of broader claims.

## 27. Periodic Operational Evidence and Metrics

A control configured cleanly on launch day can degrade via drift, key access edits, or certificate expiration.

Periodic activities:

- Verify inventories and key/cert owners.
- Review principals and KMS permissions.
- Check certificate expiry/renewals and TLS policies.
- Monitor failed decrypt/sign/verify calls and KMS call anomalies.
- Verify rotation coverage and old-key dependencies.
- Audit deprecated algorithms/protocols.
- Reconcile storage/backup encryption states against baselines.
- Verify log redaction and plaintext exposure.
- Execute planned recovery/restore tests.
- Review exceptions, compensating controls, and expiries.
- Review vendor evidence per exact period and scope.

| Metric | Meaning | Limitation |
| --- | --- | --- |
| % of data flows with crypto inventories and owners | Inventory coverage | Does not prove proper configuration |
| % of endpoints passing TLS baseline | Transport check coverage | Must include internal hops and client validation |
| % of stores with verified encryption metadata | At-rest coverage | Does not prove plaintext copies don't exist |
| % of keys with owner/purpose/access reviews | Key governance | Metadata doesn't guarantee tight permissions |
| Deprecated keys/algorithms | Crypto agility backlog | Must analyze exposure and migration |
| Rotation coverage by key version/dependency | Transition tracking | Auto-rotation doesn't equal re-encryption |
| Principals with broad decrypt/sign rights | Blast radius visibility | Account for IAM conditions and actual usage |
| Expiring/overdue certificates | Outage/trust risk | Evaluate renewals and live endpoints |
| Failed integrity/decrypt events | Error/tamper detection | Includes ops errors; triage required |
| Evidence freshness | Does evidence match current build/config? | Freshness alone doesn't mean sufficient |
| Backup restore test coverage | Crypto recoverability | One test doesn't cover all regions/data classes |
| Open exceptions/old-key dependencies | Remaining risk | Never hide unexpired exceptions |

A metric of "100% storage encryption enabled" reveals nothing about **KMS key policies, app-level copies, logs, exports, backups, or plaintext access**. Dashboards must display both scope and every evidence dimension.

## 28. Roles, Common Mistakes, and Checklists

### 28.1. Roles and Responsibilities

| Role | Responsibility |
| --- | --- |
| **Data Owner** | Classifies data, defines purposes, protection lifetimes, and confidentiality/integrity needs |
| **Crypto/Security Architect** | Crypto baselines, protocol/key architectures, algorithm lifecycles, threat models |
| **KMS/HSM Owner** | Key creation, policies, lifecycles, audits, provider coordination |
| **Platform/SRE** | TLS, certificates, storage encryption, backups, runtime configs, monitoring |
| **Application Engineering** | Safe libraries, key references, AEAD/signature logic, zero plaintext leaks |
| **IAM Team** | Principal/role lifecycles and separation of duties |
| **QA/AppSec/Assessor** | Positive/negative/failure tests, evidence reviews, limitations |
| **Risk Owner** | Decides treatment/acceptance of residual risks |
| **Vendor/Contract Owner** | Shared responsibilities, provider evidence, remediation |
| **Internal Audit** | Independent checks within assigned scope |

Someone operating KMS does not implicitly hold rights to read business data; developers writing crypto code must never self-approve exceptions for their own implementations.

### 28.2. Common Mistakes

| Mistake | Consequence | Improvement |
| --- | --- | --- |
| "Has AES" equals encryption passed | Ignores modes, keys, nonces, integrity, and storage | Review design/implementation/lifecycle |
| "HTTPS" equals end-to-end encrypted | Misses TLS termination and internal hops | Map every trust boundary |
| "KMS present" equals safe keys | Policies may be overbroad or services pick wrong keys | Review principals/actions/resources and runtime audits |
| "Auto rotation enabled" equals all data rekeyed | Legacy ciphertexts/DEKs keep relying on old keys | Inspect key versions and rewrap/re-encryption |
| Storing keys beside ciphertext | Attackers steal data and keys together | Key separation and KMS/HSM |
| Using ECB or custom crypto | Risks pattern leakage/misuse | Use AEAD and maintained libraries |
| Reusing nonces improperly | Can break confidentiality/integrity | Reviewed and tested nonce strategies |
| Disabling cert checks to fix errors | Destroys peer authentication | Fix trust/hostnames/cert lifecycles |
| Treating hashes as signatures | Proves zero origin | Pick MACs/signatures and manage keys |
| Treating signing as encryption | Content stays public | Pair with separate confidentiality controls |
| Logging secrets in logs/evidence | Opens new key-leak paths | Redaction, metadata references, access controls |
| Relying solely on console screenshots | Lacks provenance, scope, runtime mappings | Config exports, deployments, tests, logs |
| Module cert = full system passes | Misses operational modes and app integrations | Check scope/validated configs/shared duties |
| Skipping wrong-key/AAD/tamper tests | Unknown if integrity is actually enforced | Intentional negative tests |
| Skipping backups and restores | Risk losing recovery or re-exposing data | Restore drills and key dependency inventories |
| Treating Disable as Destroy | Keys can re-enable or linger in backups | Distinguish key states and semantics |
| Rotation breaks legacy data reads | Missing decryption/migration plans | Versioned key maps and rollback/recovery |
| Ignoring legacy algorithms | Accumulates crypto debt | Inventories, exception expiries, crypto agility |
| Trusting generic provider reports | Misses exact region/key/tenant | Inspect scope and customer responsibilities |
| Failing to tie evidence to builds | Old tests misapplied to new releases | Build/config/version provenance |

### 28.3. Cryptographic Evidence Assessment Checklist

- [ ] Complete crypto inventory mapped by data class, data flow, key, certificate, protocol, and owner?
- [ ] Every claim has approved scope, objective, threat model, and criteria?
- [ ] Algorithms/modes/parameters align with a versioned baseline?
- [ ] TLS checked across all critical trust boundaries, including internal hops?
- [ ] Clients enforce hostname, chain, validity, and policy-compliant trust?
- [ ] Encryption at rest covers in-scope databases, object stores, snapshots, and backups?
- [ ] Plaintext copies in logs, caches, exports, queues, and analytics examined?
- [ ] Key hierarchy, DEKs/KEKs, and KMS/HSM responsibilities clear?
- [ ] Key policies constrain principals, purposes, and actions?
- [ ] Zero raw keys/private keys/seeds in source, images, logs, or evidence?
- [ ] Nonces/IVs, AAD, tags, and error handling properly designed/tested?
- [ ] Signatures/MACs/hashes applied accurately to intended purposes and trust models?
- [ ] Certificate/key lifecycles include inventories, renewals, rotations, revocations, and owners?
- [ ] Rotation evidence distinguishes key version swaps, rewraps, and re-encryption?
- [ ] Legacy-key dependencies and backups/recovery inventoried?
- [ ] Negative tests cover tampering, wrong keys, wrong AAD, invalid certs, wrong issuers/audiences, and unauthorized KMS calls?
- [ ] Failure tests cover KMS outages, partial rotations, clock skew, and provider dependencies?
- [ ] Crypto-erasure claims backed by key/data-copy dependency evidence?
- [ ] Provider assurance reports match exact scope, versions, regions, periods, and shared responsibilities?
- [ ] Evidence maintains provenance, integrity, freshness, completeness, confidentiality, and limitations?
- [ ] Findings/exceptions carry owners, deadlines, retests, and residual-risk decisions?
- [ ] Crypto inventories and evidence update whenever data flows, keys, services, or vendors change?

Checklists are assurance tools—not substitutes for cryptographic baselines, applicable standards, or expert environment-specific reviews.

## 29. Applied Exercises

**Exercise 1 — Claims and evidence.** A team states "all customer data is encrypted." Define the exact claim to clarify, data flows to inventory, and evidence required across databases, logs, caches, exports, brokers, analytics, and backups.

**Exercise 2 — TLS boundaries.** Browser → gateway runs HTTPS while gateway → Spring Boot runs HTTP. Write the finding, risk, remediation, negative tests, and post-remediation claim boundaries.

**Exercise 3 — KMS policies.** One KMS key grants every workload in the account decrypt rights. Analyze blast radius, least privilege, principal reviews, and tests proving unrelated workloads are denied.

**Exercise 4 — Envelope encryption.** Design a DEK/KEK key hierarchy for sensitive fields; specify AAD, metadata, rotation, and evidence without recording plaintext keys.

**Exercise 5 — Nonce reuse.** Review an AES-GCM implementation using a static nonce. Explain risks and design tests/nonce management aligned with libraries and usage patterns.

**Exercise 6 — Rotation.** KMS reports auto-rotation completed, yet 30% of records reference old key versions. Write an assurance report distinguishing new encryptions, rewraps, re-encryption, and legacy-key dependencies.

**Exercise 7 — Certificate lifecycle.** A service certificate expires without monitoring alerts. Design inventory, expiry alerts, renewal tests, wrong-hostname tests, and evidence.

**Exercise 8 — Hash vs. signature.** A team stores a SHA-256 hash beside a file and calls it proof of origin. Point out limitations and propose fitting integrity/authenticity mechanisms.

**Exercise 9 — Key compromise.** A service's private signing key is suspected leaked. Create a response plan covering revocation/trust updates, signed artifacts/tokens, evidence, consumer migration, and residual risk.

**Exercise 10 — Backup restore.** Restoring a database from an old snapshot requires a disabled key. Define decisions on key retention, access, recovery, risk, and pre-production restore tests.

**Exercise 11 — Cryptographic erasure.** An organization destroys a KEK while escrow/backup copies remain. Assess the erasure claim, key dependency graph, and missing evidence.

**Exercise 12 — Assurance package.** Create a YAML evidence record spanning TLS, DB encryption, application AEAD, and KMS; state scope, builds, policy versions, outcomes, limitations, and risk owners.

**Exercise 13 — Validated modules.** A vendor provides a cryptographic module certificate. List checks for versions, operational modes, algorithm scope, deployment configs, and customer duties before accepting it as evidence.

**Exercise 14 — Crypto agility.** An algorithm/protocol is deprecated in a new baseline. Design inventory queries, prioritization, migrations, exception expiries, and regression tests.

## 30. Conclusion

**Cryptographic evidence** must prove the links connecting **security objectives, data and trust boundaries, algorithms/protocols, implementations, key/certificate lifecycles, key usage rights, and operational behavior**. An isolated encryption setting, crypto library, vendor certificate, or single encrypt/decrypt test supports only a fraction of a claim; none proves all data copies are shielded or all principals invoke keys within bounds.

Within **SECURITY_SECURITY_ASSURANCE**, credible conclusions trace **risk → crypto requirement → control → inventory/config/build → positive/negative/failure tests → runtime and lifecycle evidence → limitations → residual risk and remediation**. Evidence must maintain provenance, integrity, exact scope, and freshness—never containing the very secrets it is meant to safeguard. Whenever keys, protocols, data flows, providers, or environments change, re-evaluate crypto inventories and evidence to sustain continuous assurance.
