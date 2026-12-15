# Archive key — Long-term cryptographic key archival in the key lifecycle

In the **Key lifecycle** chapter of the **SECURITY_KEY_MANAGEMENT_FUNDAMENTALS** module, **archive key** is the activity of **placing cryptographic key material along with required metadata and evidence into controlled retention** after the key is no longer used for routine operations, while a valid reason to retain it persists. The most common reason is preserving the ability to **decrypt old data, unwrap DEKs, restore backups, or verify historical evidence**.

Archiving a key is not simply copying a file containing secret bytes into a `backup/` directory. An archived key must carry **retention purpose, retention period, state, owner, recovery permissions, protection mechanism, wrapping key info, integrity evidence, and destruction procedure**. If a decryption key is lost before data retention expires, the system may fail to recover data. If keys are retained too long with overly broad access, exposure or abuse risk rises over time.

This lesson connects **symmetric and asymmetric cryptography, digital signatures, KMS/HSM, envelope encryption, access control, and auditing**, while distinguishing key archival from other states in the lifecycle of generation, provisioning, storage, usage, rotation, revocation, and destruction.

## 1. Learning objectives

After this lesson, you can:

- Explain how **archive key** differs from **backup**, **deactivated**, **suspended**, **compromised**, **retired**, and **destroyed**.
- Determine **which keys must be kept as secret material**, which need only **public keys/certificates/evidence**, and when retaining private keys creates more risk than benefit.
- Design an **archive envelope** containing wrapped key material, key ID/version, algorithm, purpose, trusted metadata, and retention lifetime.
- Propose how to use **KMS/HSM, KEKs, IAM, dual control, audit logs, and offline/immutable storage** for long-term key archival.
- Design an approved key recovery workflow without automatically reactivating `Encrypt`, `Sign`, or new data-protection operations.
- Distinguish **rewrap** from **re-encrypt**, assessing dependencies of backups, long-lived data, and key-compromise scenarios.
- Read a Java 17 example illustrating wrapping a DEK with AES-GCM and authenticated metadata, while understanding real-world deployment limitations.

## 2. Concept and reasons to archive keys

A system can generate multiple key versions:

```text
2025: billing-dek-v1 -> encrypts old invoices
2026: billing-dek-v2 -> encrypts new invoices

The system stops using v1 for new encryption.
Yet 2025 invoices must remain readable throughout their retention period.
=> Must retain a valid way to recover/decrypt with v1,
   or migrate old data to the new key before destroying v1.
```

**Archiving** serves **recovery or inspection of historical information per policy**, not an excuse for the old key to keep full active permissions.

In real architectures, an archive may be:

1. **Stored encrypted/wrapped key material** in an isolated vault alongside metadata and recovery policies.
2. **A provider-supported backup or HSM replica** for non-exportable keys; applications lack permission to export plaintext private keys.
3. **A retention zone inside KMS/keystore** reachable only by a dedicated recovery workflow; a separate archive file need not exist.
4. **Historical verification evidence** such as public keys, certificates, timestamps, and audit data, **without private signing keys**, when only old signature verification is needed.

Hence, there is no requirement that **every archived key be exported to a file**. What must be governed are **required capabilities, access rights, and data dependencies**, not one fixed storage medium.

### 2.1. Two distinct timeframes

- **Protection cryptoperiod**: the timeframe during which a key may be used to **create new protections** like `Encrypt`, `Sign`, `GenerateMac`, or `WrapKey`.
- **Historical processing/verification lifetime**: the timeframe during which previously protected objects still need **decryption, unwrapping, or verification**.

A signing key may stop signing after a few months, while signatures on vouchers need verification for years. A KEK may stop wrapping new DEKs while still needing to open old wrapped DEKs. These two needs do not share the same requirement for **retaining secret keys**: verifying asymmetric signatures usually only requires trusted public keys and relevant evidence, whereas opening historical AES data or HMACs may still require secrets.

## 3. Archive is not synonymous with backup, deactivate, or destroy

| Concept | Goal | Can create new protections? | Path for old data |
| --- | --- | --- | --- |
| **Active key** | Create and process data within permitted cryptoperiod. | Yes, per permissions and algorithm. | Yes, per policy. |
| **Deactivated key** | Stop **new protections** using that key. | No. | May still permit `Decrypt`/`Unwrap`/`Verify` in restricted mode. |
| **Archived key** | Retain key/evidence for recovery or historical needs; normally removed from routine flows. | **No** under archive policy. | Via approved workflow; may require restore or isolated environment. |
| **Backup key material** | Create redundancy to recover from system loss/corruption. | Depends on **origin key** state; does not grant new rights alone. | May require restoring entire key store; must protect like original key. |
| **Suspended/disabled** | Temporarily halt operations due to incident or policy. | Normally no. | Depending on API/provider, may be completely blocked. |
| **Compromised** | Record that key is suspected or confirmed exposed/abused. | Forbidden from normal continued use. | Must follow incident response; archiving does not recover leaked secrets. |
| **Destroyed** | Eliminate key material within defined scope. | No. | Cannot rely on destroyed private/secret key; public evidence may remain. |

**Archive and backup can overlap yet are not identical:** backup targets availability against data/infra loss; archive targets **time-bound, purpose-bound, policy-governed** retention and recovery. A daily backup holding an active key does not turn that key into an archived key.

**Archive is also not a universal `DisableKey` API**: many KMS platforms block both `Decrypt` and `Unwrap` when disabled. Verify product capabilities and design recovery paths before changing provider state.

### 3.1. Conceptual lifecycle model

```mermaid
flowchart TD
    A["Planned / Generated"] --> B["Active"]
    B --> C["Deactivated: stop new protections"]
    B --> X["Compromised: incident workflow"]
    C --> D{"Historical dependencies?"}
    D -->|"Yes"| E["Archived: secure storage, restricted access"]
    D -->|"No"| G["Destroy with approval"]
    E --> R["Temporary restore for legacy processing"]
    R --> E
    E --> F{"Retention and legal hold ended?"}
    F -->|"Not yet"| E
    F -->|"Yes, dependencies resolved"| G
    X --> H["Investigate, replace key, assess data"]
    H --> G
```

The diagram **does not prescribe** that an exposed key must be archived or can return to active. If a secret key was exposed, even a strongly encrypted archive cannot erase the copy an attacker already possesses.

## 4. Which key types should be archived?

Not every key type requires keeping **secret material** after retirement.

| Key type | What must be kept for history? | Should secret be archived? | Risks or conditions |
| --- | --- | --- | --- |
| **AES DEK** | DEK, wrapped DEK, and metadata if old ciphertexts still need decryption. | **May be needed** if dependent data is not re-encrypted/deleted. | Exposing DEK allows decrypting related ciphertexts. |
| **Symmetric KEK** | Capability to unwrap old DEKs or new wrappers post-migration. | **May be needed** until rewrap completes. | Destroying KEK too early makes wrapped DEKs in backups unopenable. |
| **RSA/KEM recipient private key** | Private key to open ciphertexts sent to old public key, if data persists. | **May be needed** under strict controls. | Private key leak can impact collected historical ciphertexts. |
| **ECDH ephemeral private key** | Normally no need to keep after session ends. | **Do not archive by default.** | Retaining too long widens impact if ephemeral key leaks. |
| **Private signing key (RSA-PSS/ECDSA/Ed25519)** | Usually **no private key needed** to verify old signatures. | Typically **do not archive secret just for verify**; exceptions per separate policy. | Keeping private key risks forged signatures later. |
| **Public verification key/X.509 certificate** | Public key, certificate, trust chain, and timestamp/revocation evidence as needed. | Not secret, yet must preserve **authenticity and integrity**. | Unauthenticated public key does not prove signer. |
| **HMAC key** | Secret to verify old tags if genuinely still needed. | Keep only within bounded verification window or protected storage workflow. | Anyone with secret can forge MACs; long retention increases forgery risk. |
| **Root/KDF master key** | Ability to re-derive child keys from root secret and KDF parameters. | Must tightly analyze blast radius and recovery model. | One root key can impact multiple tenants/versions, huge blast radius. |
| **Password pepper** | Secret if historical verifiers still need verification by design. | May be needed, yet rotation/rehash/password reset should be planned ahead. | Losing pepper blocks logins; leaking pepper weakens database defense. |

### 4.1. Signing keys: archive evidence, do not hoard private keys

A signed document can be verified with the matching **public key**. Depending on the trust model, long-term verification also requires:

- original signed data bytes or canonicalized format;
- signature, algorithm, **actual key ID**, version, purpose;
- matching public verification key or certificate chain and trust anchor;
- trusted signing-time evidence, certificate status at the relevant time, and audit/provenance metadata;
- rules for handling expired certificates, revocations, or weakened algorithms.

**Keeping the private signing key is not a prerequisite for historical verification**. Archive a private signing key only for explicit legal/business reasons with concrete risk assessment; by default, **stop `Sign` permissions**, then destroy the private key once all legitimate signing needs end rather than keeping it "just in case we need to re-sign."

### 4.2. Decryption keys: live dependencies are the deciding factor

For AES DEKs/KEKs or asymmetric encryption private keys, if ciphertexts remain accessible, reading old data can depend directly on the secret. Hence maintain a **dependency graph**:

```text
Invoice ciphertext (AES-GCM)
   |
   +--> DEK id = dek-invoices-v2
               |
               +--> wrapped under KEK id = kek-prod-v3
                            |
                            +--> KMS key version + recovery policy

Do older years' backups still store wrapped DEKs under kek-prod-v2?
   -> If yes, must plan unwrap/rewrap or keep v2 recovery capability.
```

An old DEK does not necessarily need archiving **in plaintext**. Usually keeping the **wrapped DEK** bound to exact metadata and a controlled KEK recovery path suffices.

## 5. Questions to settle before archiving

1. **Why retain?** Legal/policy data retention, backup restore, reading old ciphertexts, verifying vouchers, or legal hold?
2. **Who is the owner?** Service, organization, tenant, security team, and approver?
3. **Is the source key truly deactivated?** Are `Encrypt`, `Sign`, `Wrap`, and new MAC generation stopped for this version?
4. **Where do dependent assets reside?** Databases, object stores, cold storage, DR regions, immutable backups, offline clients?
5. **What is the recovery model?** Does KMS/HSM continue hosting the key or must an inactive archive be used?
6. **How long is retention?** Start date, expiry date, legal holds, renewal process, and destruction approver?
7. **Security constraints?** Is the archival KEK protecting archived keys independently protected, backed up, rotated, recoverable, and audited?
8. **Compromise scenarios?** If the original material was compromised, is the archive strictly forensic or still allowed for historical decryption?
9. **Exit path?** Once data expires or is re-encrypted, how do you prove zero remaining dependencies before destruction?

Never establish a "keep forever" archive without policy: the more secrets persist long-term, the larger the blast radius of any leak.

## 6. Secure key archival architecture

A typical architecture using a **symmetric wrapping key/KEK**:

```mermaid
flowchart TB
    APP["Key owner / application"] --> REG["Key registry: state, purpose, owner"]
    APP --> REQ["Archive request + approval"]
    REQ --> ARCH["Controlled archive service"]
    REG --> ARCH
    ARCH --> KMS["KMS/HSM: archival KEK, IAM, audit"]
    ARCH --> WRAP["Wrapped key material + authenticated metadata"]
    WRAP --> STORE["Protected archive storage: replicas, retention"]
    STORE --> REST["Recovery workflow: explicit approval"]
    REST --> KMS
    REST --> READ["Isolated historical decrypt / unwrap"]
    READ --> LOG["Tamper-evident audit"]
    ARCH --> LOG
```

Separating layers:

- **Key registry**: source of truth for key ID, algorithm, owner, purpose, key state, cryptoperiod, archive status, and data references. Registry **never stores plaintext private/secret keys**.
- **Archive service**: validates conditions, packages and/or asks KMS/HSM to wrap keys, records metadata, checks outcomes, and minimizes plaintext lifetime.
- **Archival KEK**: key protecting exportable archived material. Must separate purpose; never share arbitrarily with data DEKs or signing keys.
- **Archive storage**: access controls, integrity, versioning, policy-driven retention; can use immutable/append-only stores for manifests and audits.
- **Recovery service**: very narrow `Unwrap`/`Decrypt` rights with approvals, time bounds, and monitoring; never automatically re-allows writing/registering new data with archived keys.

**Warning:** not every private key/KEK is exportable. If a key is **non-exportable in HSM/KMS**, never attempt to create an archive file via `getEncoded()`. Rely on backup/replication/restore features **supported by the provider and permitted by policy**, or migrate data to new keys before decommissioning old services/devices.

### 6.1. Common archival patterns

| Pattern | Advantages | Dependencies and limitations |
| --- | --- | --- |
| **Wrapped key in object storage** | Separates archived material from running services; easy versioning and retention control. | KEK must stay alive, backed up, and restorable; must prevent metadata tampering. |
| **KMS key held in restricted state** | Avoids exporting secrets to applications. | Ongoing KMS cost; depends on account/region/provider; policies must block new protections. |
| **Dedicated HSM backup/replica** | Preserves hardware-boundary protection per supported features. | Backup/restore workflows may require dual control, compatible hardware, and backup-wrapping keys. |
| **Offline archive, restore on demand** | Reduces continuous attack surface. | High RTO, operational complexity, physical risk, and requires periodic testing. |
| **Rewrap/re-encrypt then destroy old key** | Minimizes long-lived secrets. | Migration cost; must prove all data/backups migrated and verified cleanly. |

**No single pattern is always best.** Design according to threat model, availability, recovery time, data volume, compliance, and real KMS/HSM capabilities.

## 7. Archive envelope and minimum metadata

An archive envelope should not be merely `base64(keyBytes)`. It must tell operators **what the key is, what protects it, and how to recover safely**.

Example **illustrative metadata** for a wrapped DEK:

```json
{
  "schemaVersion": 2,
  "archiveRecordId": "arc-2026-00172",
  "originalKeyId": "billing/dek-v1",
  "keyPurpose": "decrypt-legacy-invoices",
  "algorithm": "AES-256",
  "origin": "approved-key-generator",
  "originalState": "DEACTIVATED",
  "archiveState": "ARCHIVED",
  "tenantId": "tenant-17",
  "createdAt": "2025-04-10T10:00:00Z",
  "archivedAt": "2026-11-28T02:00:00Z",
  "retentionReviewAt": "2030-11-28T00:00:00Z",
  "wrappingKekRef": "archive/kek-v4",
  "wrappingSuite": "AES-256-GCM",
  "wrapNonce": "<base64url>",
  "wrappedKeyAndTag": "<base64url>",
  "dependenciesRef": "invoices/archive-manifest-v2",
  "policyVersion": 12
}
```

This **is not a complete standard format**. Production must define serialization, encoding, null/unknown-field handling, metadata-to-ciphertext binding, versioning, and key usage under a vetted protocol.

Critical fields:

| Metadata group | Role | Notes |
| --- | --- | --- |
| `originalKeyId`, version, key type | Identify exact key material on recovery. | Never use mutable alias `current` as sole reference. |
| `algorithm`, parameters, encoding | Know how to re-import/use key; distinguish AES, RSA, Ed25519, EC. | Never "guess" key type from string length. |
| Owner, tenant, purpose | Bound access domain and recovery behavior. | Never let clients edit metadata driving permissions. |
| Cryptoperiod and archive times | Separate active lifetime, archival, and retention review. | Use trusted time sources; never trust self-declared timestamps alone. |
| `wrappingKekRef`, suite, nonce | Identify wrapping key and algorithm to unwrap accurately. | KEK must exist, be permitted, and have its own rotation plan. |
| Dependency manifest | Link ciphertexts/backups to secrets that must be kept. | Must inventory cold storage and disaster recovery too. |
| Approval, policy version, legal hold | Proof of retain, restore, and destroy decisions. | Edits must be audited and tamper-protected. |
| Integrity/authentication data | Detect tampering, record swapping, or metadata alteration. | Use AEAD AAD/MAC/signatures per protocol; plain checksums fail against active attackers. |

**Never store a secret key as an unencrypted base64 string** and think it is protected. Base64 is only encoding.

### 7.1. Binding metadata with AEAD/AAD

If an attacker can alter `tenantId`, `originalKeyId`, `wrappingKekRef`, or `keyPurpose` in a record without making restore fail, the system risks **key substitution, cross-tenant access, or key confusion**.

When using **AES-GCM for wrapping**, include a canonicalized set of fields in **AAD** so the tag authenticates both key material and associated metadata. On restore, reconstruct the **exact same AAD byte sequence** from controlled metadata and reject if the tag fails.

A matching AAD **does not prove access rights on its own**: IAM, ownership, approval, and validity checks remain mandatory. Never put solely untrusted client data into AAD and treat policy as enforced.

## 8. Protecting secret key archives: wrapping, IAM, and auditing

### 8.1. Archival KEKs must have their own lifecycle

Archived key material can be encrypted by an **archival KEK**. That KEK also requires:

- generation from a CSPRNG or inside HSM/KMS;
- key ID, version, purpose, owner, and `Wrap/Unwrap` policy management;
- least-privilege access controls, ideally non-exportable if supported;
- tested replicas or disaster recovery plans;
- rotation and rewrapping of still-live archive envelopes;
- a destruction plan **after** no dependent archives remain.

This is a **dependency chain**: a perfect backup of wrapped DEKs is useless if the sole KEK capable of opening them was destroyed or the KMS account/region is unrecoverable.

### 8.2. Separation of roles

| Role | Appropriate permissions | Not granted by default |
| --- | --- | --- |
| **Key owner** | Propose archival with reason, retention, and dependency manifest. | Bypass approvals or export all secrets. |
| **Archive operator** | Execute approved workflows, record archive entries. | Sign/encrypt new business data with old keys. |
| **Security approver** | Approve archive/restore/destruction per policy. | Read business plaintext unless separately authorized. |
| **KMS/HSM admin** | Manage key policies, KEKs, backup/restore under dual control when required. | Unilaterally decrypt arbitrary customer data bypassing business flows. |
| **Recovery workload** | Unwrap/decrypt **for exact granted key ref, tenant, object, and time**. | Unlimited `Unwrap` across the entire archive. |
| **Auditor** | View metadata, approvals, attempts, outcomes, and evidence. | Read private keys, plaintext DEKs, peppers, or shared secrets. |

**Dual control / quorum approval** adds control when key value or blast radius is high. It must not exist solely on paper: workflows must prevent one account from proposing, approving, and executing recovery without leaving evidence.

### 8.3. What audits should and should not store

An archive/restore event may include:

```json
{
  "eventType": "KEY_ARCHIVE_RESTORE",
  "archiveRecordId": "arc-2026-00172",
  "originalKeyId": "billing/dek-v1",
  "wrappingKekRef": "archive/kek-v4",
  "actor": "approved-recovery-service",
  "approvalRef": "approval-00831",
  "purpose": "legacy-invoice-read",
  "tenantId": "tenant-17",
  "result": "SUCCESS",
  "policyVersion": 12,
  "requestId": "req-9382"
}
```

Never log **plaintext keys, private keys, shared secrets, unwrapped DEKs, passwords/peppers, sensitive payloads, or active tokens**. Logs with key IDs/tenants can still reveal business metadata, so appropriate access and retention policies apply.

## 9. Key archival workflow: from request to verification

```mermaid
sequenceDiagram
    participant Owner as Key owner
    participant Sec as Security approval
    participant KMS as KMS/HSM
    participant Arc as Archive service
    participant Store as Protected archive storage
    participant Audit as Audit store
    Owner->>Sec: Archive request + purpose + dependency inventory
    Sec->>Sec: Check state, cryptoperiod, retention, legal hold
    Sec-->>Arc: Scoped approval
    Arc->>KMS: Wrap/backup key via permitted API
    KMS-->>Arc: Wrapped key or backup reference
    Arc->>Store: Write envelope + metadata + integrity evidence
    Store-->>Arc: Confirm durable write/version
    Arc->>Audit: Record actor, approval, key IDs, result
    Arc->>Arc: Verify restore per approved runbook
    Arc->>Owner: Archive reference and status
```

A practical workflow should include:

1. **Inventory:** identify actual key version, algorithm, where key material resides, state, and all dependent objects/backups.
2. **Eligibility check:** has the key stopped creating new protections? If not, schedule safe cutover; archiving does not mean skipping rotation.
3. **Retention decision:** calculate retention from dependent data, preservation obligations, and legal holds with an accountable owner.
4. **Authorization:** approval from authorized roles, scoping purpose, region, tenant, key ref, and timeframe.
5. **Protect:** use wrapping/encryption or official HSM/KMS backup features; keep plaintext secrets out of logs and minimize RAM lifetime.
6. **Commit:** persist archive envelope/backup reference and authenticated metadata; verify durability, versioning, and replication.
7. **Verify:** check integrity/checksums and run **controlled restore drills**. Mere existence of an archive file does not prove the key will open in 5 years.
8. **Reduce access:** post-archive, remove routine usage paths and legacy workload grants; prove new `Encrypt`/`Sign` fails with archived keys.
9. **Audit and review:** record event, approver, policy version; schedule reviews for retention, migration, backup health, and recoverability.

**Order matters:** never destroy or lose readability of the source key **before** the archive/restore path is verified and policy permits.

## 10. Restore workflow: restoring is not reactivating

When someone needs to read old data, the workflow may look like:

```mermaid
flowchart TD
    R["Historical data access request"] --> A["Authenticate actor, tenant, purpose, approval"]
    A --> V{"Archive valid and no hold blocks restore?"}
    V -->|"No"| D["Deny + audit"]
    V -->|"Yes"| L["Load authenticated envelope/backup ref"]
    L --> K["KMS/HSM unwrap/restore under narrow policy"]
    K --> T{"Tag/metadata/context valid?"}
    T -->|"No"| D
    T -->|"Yes"| S["Grant temporary use for Decrypt/Unwrap"]
    S --> P["Process exact historical ciphertext"]
    P --> C["Clear secret/cache, revoke grant"]
    C --> E["Audit + review + return key to archive"]
```

**Restore should grant minimum capability**: when reading an old invoice, permission to `Decrypt`/unwrap that exact old data suffices. Never default to re-enabling `Encrypt`, `Sign`, `GenerateMac`, or `GenerateDataKey` on an archived version.

Required conditions:

- **Trusted request source:** actor, business approval, tenant, object reference, and purpose must not come from a client-asserted `isHistorical=true` flag.
- **Archive authentication:** validate wrapped material, metadata, key version, AAD/tag, and archive source; reject discrepancies.
- **Scope limits:** time-bounded grants and object/tenant allowlists; avoid restoring a KEK to every workload just because one record needs reading.
- **Avoid long-lived unnecessary secrets:** prefer HSM/KMS APIs, isolated environments, or in-place processing; minimize plaintext key caching.
- **Full auditing:** record every restore attempt, both successes and failures; alert on anomalous access.
- **Re-archive:** revoke grants, scrub runtime secrets within platform capabilities, and never flip key state permanently to `ACTIVE`.

Do not assume Java's `Arrays.fill` guarantees **every copy of the key vanished**. JVMs, crypto providers, native memory, and logs impose limits; design from the start to minimize exporting and duplicating secrets.

### 10.1. Restoring in non-exportable KMS/HSM

If a key cannot be exported, there may be **no operation to "reload raw key into Java."** Suitable workflows include restoring an HSM backup via administrative mechanisms, reconnecting to a live KMS key, running decrypt/unwrap through authorized APIs, or migrating keys/material across trusted boundaries supported by the provider.

Verify this **before choosing multi-year retention**. A plan saying "archive private key" when the provider forbids export and offers no supported backup is incomplete.

## 11. Java 17: illustrating wrapping a DEK for archival

The code below demonstrates **AES key material wrapped under an archival KEK using AES-GCM**, binding `tenantId`, `originalKeyId`, and `wrappingKekRef` into **AAD**. On readback, if metadata is tampered with, decryption fails due to an invalid authentication tag.

**Demo scope:** both KEK and DEK are generated inside the same process to show mechanics. In real systems, the archival KEK must be managed independently in KMS/HSM or a protected keystore, and restore workflows require IAM, approvals, retention, and auditing. This code is not a complete production design.

```java
import java.io.ByteArrayOutputStream;
import java.io.DataOutputStream;
import java.nio.charset.StandardCharsets;
import java.security.SecureRandom;
import java.util.Arrays;
import javax.crypto.Cipher;
import javax.crypto.KeyGenerator;
import javax.crypto.SecretKey;
import javax.crypto.spec.GCMParameterSpec;
import javax.crypto.spec.SecretKeySpec;

public final class ArchivedDekDemo {
    record ArchiveEnvelope(
            String tenantId,
            String originalKeyId,
            String wrappingKekRef,
            byte[] nonce,
            byte[] wrappedDekAndTag) {}

    // Use length-prefixing; never concatenate with ambiguous delimiters.
    static byte[] archiveAad(
            String tenantId, String originalKeyId, String wrappingKekRef)
            throws Exception {
        ByteArrayOutputStream buffer = new ByteArrayOutputStream();
        try (DataOutputStream out = new DataOutputStream(buffer)) {
            for (String value : new String[] {
                    "archived-dek:v1", tenantId, originalKeyId, wrappingKekRef
            }) {
                byte[] bytes = value.getBytes(StandardCharsets.UTF_8);
                out.writeInt(bytes.length);
                out.write(bytes);
            }
        }
        return buffer.toByteArray();
    }

    static ArchiveEnvelope archive(
            SecretKey dek, SecretKey archivalKek, SecureRandom rng,
            String tenantId, String originalKeyId, String wrappingKekRef)
            throws Exception {
        byte[] rawDek = dek.getEncoded(); // Demo: exportable DEK
        if (rawDek == null || rawDek.length != 32) {
            throw new IllegalArgumentException("Expected exportable AES-256 DEK");
        }
        try {
            byte[] nonce = new byte[12];
            rng.nextBytes(nonce);

            Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
            cipher.init(Cipher.ENCRYPT_MODE, archivalKek,
                    new GCMParameterSpec(128, nonce));
            cipher.updateAAD(archiveAad(tenantId, originalKeyId, wrappingKekRef));
            byte[] wrapped = cipher.doFinal(rawDek);
            return new ArchiveEnvelope(
                    tenantId, originalKeyId, wrappingKekRef, nonce, wrapped);
        } finally {
            Arrays.fill(rawDek, (byte) 0);
        }
    }

    static SecretKey restore(
            ArchiveEnvelope envelope, SecretKey archivalKek)
            throws Exception {
        if (envelope.nonce().length != 12) {
            throw new SecurityException("Invalid archive envelope");
        }

        Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
        cipher.init(Cipher.DECRYPT_MODE, archivalKek,
                new GCMParameterSpec(128, envelope.nonce()));
        cipher.updateAAD(archiveAad(
                envelope.tenantId(),
                envelope.originalKeyId(),
                envelope.wrappingKekRef()));

        byte[] rawDek = cipher.doFinal(envelope.wrappedDekAndTag());
        if (rawDek.length != 32) {
            Arrays.fill(rawDek, (byte) 0);
            throw new SecurityException("Invalid archived key");
        }
        try {
            // Issue only to approved historical Decrypt/Unwrap workflows.
            return new SecretKeySpec(rawDek, "AES");
        } finally {
            Arrays.fill(rawDek, (byte) 0);
        }
    }

    public static void main(String[] args) throws Exception {
        SecureRandom rng = new SecureRandom();
        KeyGenerator gen = KeyGenerator.getInstance("AES");
        gen.init(256, rng);

        SecretKey archivalKek = gen.generateKey();
        SecretKey historicalDek = gen.generateKey();

        ArchiveEnvelope saved = archive(
                historicalDek, archivalKek, rng,
                "tenant-17", "billing/dek-v1", "archive/kek-v4");
        SecretKey restored = restore(saved, archivalKek);

        // Demo check; never log raw key material.
        System.out.println("Restored key type: " + restored.getAlgorithm());

        ArchiveEnvelope tampered = new ArchiveEnvelope(
                "tenant-99", saved.originalKeyId(), saved.wrappingKekRef(),
                saved.nonce(), saved.wrappedDekAndTag());
        try {
            restore(tampered, archivalKek);
            throw new AssertionError("Tampered metadata accepted");
        } catch (javax.crypto.AEADBadTagException expected) {
            System.out.println("Tampered metadata rejected");
        }
    }
}
```

**Correct security interpretation:**

1. `KeyGenerator` with a cryptographic RNG generates DEK and KEK independently. **Never** use `Random`, timestamps, or guessable passwords to generate keys.
2. `archiveAad` uses **length-prefix encoding** and domain label `archived-dek:v1` to avoid ambiguous metadata concatenation.
3. GCM encrypts the DEK under the KEK, producing ciphertext and tag; if metadata changes, the tag no longer matches.
4. A 12-byte nonce is freshly generated **for a single wrap**. In production, when using the same archival KEK to wrap millions of keys, design rules ensuring **nonces are never reused with the same KEK**, considering volume limits or provider-side allocation.
5. The code **does not verify IAM, approvals, retention, tenant ownership, source of truth, or anti-rollback**. AAD detects metadata tampering, without replacing those controls.
6. `record ArchiveEnvelope` holds mutable byte arrays without defensive copies; production should use controlled immutable formats/serialization.
7. `SecretKeySpec` may retain a copy of the secret in memory. `Arrays.fill` wipes the intermediate array yet **cannot** guarantee erasing every runtime copy.
8. The demo's KEK is not persisted long-term, so the archive cannot be restored after the process exits. Real products need **KEK persistence, replicas/backups, and restore drills**; prefer KMS/HSM when required.
9. The snippet illustrates **AEAD-style symmetric key wrapping**, not a universal cross-provider archive format.

### 11.1. Pre-restore policy example

Before calling `restore`, a real service needs an **authorization decision** produced by a trusted system. Pseudocode example:

```text
requestRestore(archiveRecordId, objectRef, actor):
  require authenticate(actor)
  metadata = trustedRegistry.lookup(archiveRecordId)
  require metadata.state == ARCHIVED
  require businessAuthorization(actor, metadata.tenantId, objectRef)
  require approvedPurpose == "legacy-decrypt"
  require objectRef belongs to valid dependency manifest of key
  require not blockedByIncidentPolicy(metadata)
  grant = issueShortLivedRestoreGrant(metadata, objectRef)
  audit("RESTORE_REQUESTED", actor, metadata.keyId, objectRef)

  decryptByApprovedPath(grant, archivedKeyRef, objectRef)
  revoke(grant)
  audit("RESTORE_COMPLETED", ...)
```

Never directly use client-supplied `objectRef` or an `isOld` flag as proof that restoration is permitted. Policy must bind key ID, tenant, purpose, state, and verified data-access paths.

## 12. Archival in envelope encryption: DEK and KEK are two tiers

Consider data encrypted with AES-GCM using a **DEK**, where the DEK is wrapped under a KMS **KEK**:

```text
Document ciphertext + tag + nonce
         ^
         | AES-GCM under DEK-v3
         |
Wrapped DEK-v3  --unwrap-->  DEK-v3
        ^
        | wrapped under KEK-v2
        |
KMS/HSM KEK-v2
```

For long-term storage, exporting plaintext DEKs is not always necessary:

- Store **wrapped DEKs** with ciphertexts and trusted metadata.
- Retain unwrap capability on the matching **KEK** or rewrap under a new KEK.
- Protect `Decrypt/Unwrap` rights by purpose/tenant/object and historical policy.
- Maintain a dependency graph to know which ciphertexts or backups still depend on it.

### 12.1. KEK rotation: rewrap vs. re-encrypt

**Rewrap** a DEK under a new KEK:

```text
Before:
    WrappedDEK_v3 = Wrap(KEK_v2, DEK_v3)
    Ciphertext    = AEAD_Encrypt(DEK_v3, data)

After rewrap:
    WrappedDEK_v3 = Wrap(KEK_v3, DEK_v3)
    Ciphertext    = unchanged if design allows
```

**Re-encrypt** data with a new DEK:

```text
Before:
    Ciphertext_old = AEAD_Encrypt(DEK_v3, data)

After:
    Ciphertext_new = AEAD_Encrypt(DEK_v4, data, fresh nonce)
    WrappedDEK_v4  = Wrap(current KEK, DEK_v4)
```

For routine KEK rotation with no signs of secret leakage, **rewrapping** may suffice to move dependencies and retire the old KEK. If the **DEK was compromised**, rewrapping the same DEK does not restore data confidentiality; evaluate **re-encrypting** and scoping accessed data.

If the **KEK was compromised**, the attacker may have already opened stored old wrapped DEKs; replacing only the KEK **does not guarantee recovering historical confidentiality**. Incident response and evaluation of affected keys/data are required.

### 12.2. Archiving non-exportable keys and vendor dependency

A KEK or private key marked **non-exportable** cannot be archived by extracting raw bytes when APIs forbid it. If a KMS/HSM is being replaced or an account closed, plan:

1. Inventory dependent data, wrapped DEKs, archives, and backups.
2. Check whether the provider supports **backup/replication or migration within a trusted boundary**.
3. If raw keys cannot transfer, use the old key via valid APIs to **unwrap/rewrap data to a new key** before disabling the service.
4. Test restoring a data sample from backup through the **new path**.
5. Delete the old key, account, or HSM only after proving zero valid dependencies remain.

Saving a file named `kek-v2-backup.json` does not mean you backed up **actual key material** or decryption capability.

## 13. Retention, legal hold, key destruction, and recoverability

**Retention** of an archived key must be driven by real needs and policy, not necessarily file retention alone.

Examples:

| Scenario | Key retention decision | Conditions before destruction |
| --- | --- | --- |
| Encrypted invoices kept for years | Retain DEK/unwrap path or complete re-encryption. | No dependent ciphertexts/backups remain, or properly migrated. |
| 15-minute JWT tokens | Keep public verification key for valid verification window; normally do not archive private signing key for verification. | Old tokens expired, caches and evidence retention policies addressed. |
| Signed documents needing long-term verification | Keep signatures, public keys/certs, trust/timestamp evidence per policy. | Does not rely on keeping private signing key; evaluate evidence retention separately. |
| Webhook HMAC key rotation | May need to retain old secret during short verification window. | Window expired, no valid requests remain, anti-replay handled. |
| Immutable backups still holding wrapped DEKs under old KEK | May need to keep old KEK/unwrap path longer than online data. | Backups lawfully expired or tested restorable with new keys. |
| Active legal hold | May need to pause destruction even when retention review arrives. | Hold release decision from authorized party with audit. |

**Legal hold** is a requirement to preserve data/evidence for a matter or policy. Avoid automatically assuming a legal hold grants every employee access to use the key; a **preservation** duty does not equal permission to **use**.

### 13.1. Destroying archived keys under proper conditions

Destruction workflow should cover:

1. Verify no online data, cold storage, backups, DR, or records within scope still **depend** on the key.
2. Confirm no legal hold or active retention obligation remains.
3. Obtain owner/security approvals respecting separation of duties.
4. Delete/invalidate secret material per mechanisms supported by storage/HSM/KMS, covering copies, backups, and key caches.
5. Record destruction evidence, key ID, timestamp, actor, outcome, and known exceptions.
6. Retain **appropriate metadata and audit proof** where policy requires, without retaining plaintext keys.

**Crypto-shredding** (rendering data undecryptable by destroying key material) can be useful yet is safe only when no DEK/KEK copies, backups, caches, or alternate paths remain. Never claim data is undecryptable while the key sits on an HSM replica or backup file.

### 13.2. Reliable recovery tests

Do not just check that the archive object exists. A **restore drill** should verify:

- authorized recovery actors can retrieve archive metadata and process approvals;
- archival KEK or HSM backup remains usable in the recovery region;
- a test DEK/key restores and **decrypts a sample ciphertext with a valid tag**;
- restoring with wrong key ID, wrong tenant, wrong AAD/metadata, and wrong permissions all **fail**;
- grants expire, with no permission to create new protections using the archived key;
- auditing, alerts, mid-failure recovery, and scrubbing of ephemeral secrets work as designed.

The goal is proving **controlled recoverability**, not turning the archive into an online secret store with broad permissions.

## 14. Scenario: customer record archival system

A Java system uses **AES-256-GCM** for records, a **KMS KEK** to wrap DEKs, and **Ed25519** to sign release manifests. The organization must keep records for years and occasionally restore from backups.

**Active phase:**

- Writers generate random DEKs, encrypt new records, store `ciphertext`, nonce/tag, `wrappedDEK`, and actual `kekKeyRef`.
- KMS manages the KEK and logs `GenerateDataKey`/`Decrypt` per IAM.
- Signing service uses the current Ed25519 private key; verifiers hold trusted public keys.

**Rotation phase:**

- Writers switch to the new KEK and new signing key.
- Old wrapped DEKs gradually rewrap to the new KEK; immutable backups are noted as potentially still depending on the old KEK.
- Old private signing key stops signing; public verification key and related evidence remain to verify old signatures.

**Archival phase:**

- Old KEK is barred from new wraps. If HSM/KMS cannot export KEKs, the organization keeps a **provider-supported restore/replica path** or migrates all dependent wrapped DEKs before destruction.
- Registry tracks key ID, algorithm, owner, dependency manifest, retention rationale, retention review date, and approvals.
- Recovery team may open authorized historical data only briefly, audited and tenant-scoped.
- Do not archive the private signing key solely because Ed25519 signatures still need verification.

**Destruction phase:**

- Once data/backups have zero dependencies and no legal hold applies, the organization decides to destroy the old KEK per policy.
- Retain completion evidence for migrations/restore drills and destruction actions; retain no raw secrets in logs.

If the HSM is replaced before retention ends, never simply decommission the old HSM assuming archives remain readable. **Migrating or proving the recovery path** is a mandatory part of the plan.

## 15. Common design errors

| Mistake | Consequence | Remediation |
| --- | --- | --- |
| Storing base64 raw DEKs/private keys in object storage. | Anyone reading the object gets the secret. | Wrap/encrypt properly, IAM, and storage controls. |
| Treating daily backups as complete secure archives. | Unclear retention, restore rights, dependencies, and key state. | Dedicated archive records with policy/approvals/restore drills. |
| Destroying KEK post-rotation without inventorying backups. | Old backups cannot open wrapped DEKs. | Dependency inventory and rewrap/migration before deletion. |
| Archiving every private signing key because "old signatures need verification." | Retains signing secret long-term, raising forgery risk. | Store public keys/certs/evidence; destroy private key when eligible. |
| Recording only alias `current` in the archive. | Alias repoints, losing which KEK version unwraps it. | Store **actual key ID/version** and suite. |
| Trusting unauthenticated archive metadata. | Key ID, tenant, purpose, wrapping ref can be swapped. | AEAD AAD/signatures on critical metadata, trusted source of truth. |
| Restoring an archive and auto-marking the key `ACTIVE`. | Expired-cryptoperiod key creates new data/signatures. | Restore grants only required historical permissions, short TTL. |
| Letting one account propose, approve, restore, and delete audits. | Easy abuse of long-lived secrets. | Separation of duties, dual control, tamper-evident logs. |
| Checking only that archive files exist without decrypting test data. | Outages reveal KEK/provider cannot recover. | Periodic restore drills and negative tests. |
| Rotating archival KEK while leaving un-rewrapped wrapped keys behind. | Old archives become unopenable once KEK is destroyed. | Rewrap all dependents or maintain old key version on schedule. |
| Marking a compromised key archived and treating it as safe. | Secret may remain in attacker's hands. | Incident response, assess exposure, replace DEKs and re-encrypt if needed. |
| Sharing an archival KEK broadly across unrelated purposes. | One permission/key leak impacts a wide domain. | Separate purposes, tenants, IAM, and key hierarchy. |
| Keeping keys in a non-exportable HSM while planning "download raw key to file." | Cannot perform promised backup/restore. | Use provider mechanisms or migrate ciphertexts/wrapped data in time. |
| Forgetting legal holds or retention of immutable backups. | Premature destruction or unlawful secret retention. | Link registry, data retention, legal review, and destruction prerequisites. |
| Logging secrets when debugging restore. | Key leaked to monitoring or tickets. | Log metadata, status, and request ID—never raw keys. |

## 16. Checklist before confirming archival succeeded

1. **Right purpose:** defined why the key must be kept and which historical data depends on it?
2. **State:** has the key stopped creating new protections, with no writers/signers mistakenly using the old version?
3. **Classification:** is keeping the private/secret key truly required, or do public keys/verification evidence suffice?
4. **Key ID/algorithm:** stored actual ID, version, type, parameters, tenant, owner, and compatible suite?
5. **Protection mechanism:** is key material wrapped/backed up per KMS/HSM-allowed mechanisms with no raw keys in objects/logs?
6. **KEK lifecycle:** does the wrapping key have its own owner, backup/replica, IAM, rotation, and recovery plan?
7. **Integrity:** is critical metadata protected with AEAD/MAC/signatures, preventing tampering and rollback per policy?
8. **Access:** do archive/restore require approvals, least privilege, time limits, and separation of duties?
9. **Dependency inventory:** know every ciphertext, wrapped DEK, backup/DR, and system still needing the key?
10. **Retention:** defined review dates, legal holds, renewal workflow, and approved destruction criteria?
11. **Restore drill:** successfully restored and decrypted sample data via the permitted path while failing wrong permissions/tenants/tags?
12. **After restore:** new `Encrypt`/`Sign` not re-enabled; grants revoked and secret memory presence minimized?
13. **Monitoring:** stored metadata and audited archive creation, access, restore, rewrap, and destruction; alerting on anomalies?
14. **Incident response:** when a key is exposed, assessed collected data and planned re-encryption, not merely rewrapping?
15. **Crypto agility:** if an algorithm or KMS provider reaches end-of-life before data retention ends, is there a tested migration plan?

## 17. Self-check questions

1. How does archive key differ from backup and deactivated state? Must a key be exported to a file to count as archived?
2. Why does a private signing key usually **not need to be kept** to verify historical Ed25519/ECDSA signatures?
3. An old KEK still protects wrapped DEKs in cold backups. What happens if the KEK is deleted merely because writers moved to a new KEK?
4. If data must be retained ten years while the KMS provider retires support in two years, what must you plan before closing the account?
5. An archive envelope holds `wrappedDek` without storing the actual `wrappingKekRef`. Why might restore fail?
6. Why must `tenantId`, `purpose`, `keyId`, and `wrappingKekRef` be integrity-protected in metadata/AAD?
7. When restoring an old key, why should `Encrypt` or `Sign` permissions not be granted automatically again?
8. If a DEK is compromised, does rewrapping the DEK with a new KEK restore confidentiality of old data? What else must be considered?
9. A system stores base64 private key strings in object storage with default encryption-at-rest. Which controls are missing for a secure archive?
10. Why is a **restore drill** required instead of just an archive file checksum? Which negative checks should be included?
11. For a retired HMAC key, why does keeping the secret to verify historical tags extend forgery risk, and how does anti-replay relate?
12. Before destroying an archived key, which dependencies must you inventory and what must happen if a legal hold is active?
13. With a non-exportable HSM, how do you build archival/recovery capability without permission to extract raw private key bytes?
14. Why does a technically successful archive operation not prove the entire key lifecycle complies with IAM, auditing, and retention?

**Key takeaway:** **Archive key is not stashing a secret file "just in case," but maintaining controlled capability to process historical data and evidence.** A secure archive selects the right key types to keep, protects secret material via KMS/HSM and proper wrapping, authenticates metadata, limits recovery permissions, rehearses restores, tracks dependencies, and destroys keys only when no valid obligations or dependent data remain.
