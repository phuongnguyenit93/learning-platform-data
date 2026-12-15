# Key Rotation

## Learning Objectives

After this lesson, you will be able to:

- Explain **key rotation**, cryptoperiods, and key lifecycles; distinguish rotation from key renewal, rekeying, rollover, revocation, and destruction.
- Determine **which keys need rotation, why, when, and by which triggers** based on purpose, data sensitivity, threat models, protected data volumes, and applicable requirements.
- Distinguish rotating a **DEK (Data Encryption Key)** vs. a **KEK (Key Encryption Key)** in envelope encryption; decide between rewrapping and re-encrypting and assess impacts on data, backups, replicas, and recoverability.
- Design phased rotation workflows with versioning, compatibility checks, monitoring, rollback plans, and emergency handling when key compromise is suspected.
- Govern keys via KMS/HSM, IAM, separation of duties, audit trails, backup/recovery, and crypto agility.
- Apply rotation to data encryption keys, JWT/JWKS signing keys, TLS certificates, and secrets/credentials in Java/Spring Boot systems.
- Write control statements, test cases, and **Claim – Argument – Evidence** proving rotation completed across the defined scope.

## 1. What Is Key Rotation?

**Key rotation** is the process of transitioning cryptographic operations from an active key to a new key under explicit version and lifecycle management. The old key moves into a state suited to any remaining purpose: it may remain restricted to decrypting legacy data for a defined window, be revoked immediately during an incident, or be safely destroyed once no valid dependencies persist.

For example, a learning platform stores student transcripts and materials using envelope encryption. Data is encrypted with **DEKs**, while a **KEK** in KMS protects those DEKs. When rotating the KEK, the organization can instruct KMS to **rewrap the DEKs** under the new KEK version without decrypting and re-encrypting every transcript. When a DEK is exposed or an algorithm/key is no longer fit, a new DEK may need to be generated and **data re-encrypted**.

Rotation shrinks the window a key bears risk, bounds the volume of data or signatures tied to a single key, and supports algorithm transitions. However, **rotating a key does not make already-compromised data confidential again**. If an attacker captured both ciphertext and the old key, creating a new key does not revoke copies they already hold. If a signing key was leaked, previously issued tokens/signatures must be evaluated separately.

Within **SECURITY_SECURITY_ASSURANCE**, rotation is a verifiable security control: **keys are identified, owned, assigned cryptoperiods/triggers, replaced properly, adopted by consumers, legacy data handled safely, old keys restricted/revoked on time, and evidence remains auditable**.

### 1.1. Why Rotate Keys?

- **Reduce exposure windows:** long-lived keys face higher chances of copying, misuse, or leakage.
- **Limit blast radius:** bound the data, workloads, or timespan tied to a single key.
- **Incident response:** replace keys when credentials, key material, or access permissions are suspected compromised.
- **Cryptographic transitions:** switch algorithms, key sizes, curves, protocols, or configurations no longer meeting requirements.
- **Personnel/system governance:** change keys when owners, vendors, service accounts, HSM/KMS instances, or trust boundaries change.
- **Meet policies and obligations:** satisfy cryptoperiods, review schedules, or context-specific mandates.

Never treat rotation as simply renaming a key ID in configuration. A rotation concludes only once **key usage paths, data, consumers, permissions, and old-key states** have all been addressed per plan.

## 2. Concepts to Distinguish

| Concept | Meaning | Example |
| --- | --- | --- |
| **Key rotation** | Transitioning to a new key and governing continued use of the old key. | KMS creates new KEK version; service begins wrapping DEKs with the new version. |
| **Key renewal** | Extending validity or issuing a new certificate/credential per process. | Issuing a new TLS certificate before the old one expires. |
| **Rekeying** | Generating a new key and migrating data/cryptographic operations to it. | A new DEK re-encrypts a dataset. |
| **Key rollover** | Shifting the active role between old and new keys, often with an overlap window for compatibility. | JWT issuer begins signing with a new `kid`; verifiers still accept the old public key for unexpired tokens. |
| **Key revocation** | Declaring a key/certificate no longer trusted or authorized for use. | Revoking a certificate or blocking a leaked signing key. |
| **Key retirement** | Stopping new operations with a key while potentially retaining legacy read/decrypt capabilities. | Old KEK placed in decrypt-only mode during transition. |
| **Key destruction** | Destroying key material under a controlled workflow. | Deleting a key version after data, backups, and dependencies are handled. |
| **Credential rotation** | Replacing authentication secrets such as API keys, DB passwords, or client secrets. | Updating secrets and consumers to use new credentials. |

These actions may happen inside the same program yet **are not synonymous**. Renewing a TLS certificate does not automatically prove the private key changed; changing a database password does not rotate data encryption DEKs; disabling a key ID does not prove every copy of key material was destroyed.

### 2.1. Rotation and Cryptoperiods

A **cryptoperiod** is the policy-defined window during which a key is authorized for a specific cryptographic purpose. Suitable cryptoperiods depend on:

- Key purpose: data encryption, signing, authentication, key exchange, wrapping, or TLS.
- Sensitivity and volume of protected data/signatures.
- Algorithm, key length, protocol, and resistance against current attacks.
- KMS/HSM capabilities and operational impact of swapping keys.
- Unauthorized-access detection, admin privileges, and exposure level.
- Applicable contractual, standard, or regulatory mandates.

**No fixed cycle like 30, 90, or 365 days fits every key.** Organizations must define cryptoperiods in policy by key type and risk assessment; incident triggers may demand immediate rotation long before scheduled expiration.

## 3. Classifying Keys Before Planning Rotation

A single process cannot apply universally to all key material. Data encryption keys, JWT signing keys, TLS private keys, and API secrets carry **different consumers, dependencies, transition mechanics, and revocation impacts**.

| Key Type | Purpose | Rotation Questions |
| --- | --- | --- |
| **DEK** | Encrypts data contents or an object. | How many records/files use it? Is re-encryption needed? |
| **KEK / wrapping key** | Encrypts or protects DEKs/other keys. | Can DEKs be rewrapped? Are backups of wrapped keys readable post-change? |
| **JWT signing key** | Signs tokens and assertions. | Have verifiers fetched the new public key? How long do old tokens remain valid? |
| **JWT encryption/decryption key** | Encrypts/decrypts tokens if JWE is used. | Which consumers still need to decrypt with the old key? |
| **TLS private key/certificate** | Authenticates endpoints and establishes TLS channels. | Are cert chain, SAN, trust stores, clients, and reloads compatible? |
| **Asymmetric key pair** | Signs, verifies, or encrypts/decrypts per role. | Is the public key distributed? Which private key do legacy ciphertexts need? |
| **Database/service credentials** | Authenticates workloads to DBs or services. | Which consumers must update together? Is a safe overlap window supported? |
| **Code-signing key** | Verifies artifact/software origin. | How are previously signed artifacts verified? Does compromise break trust chains? |
| **Backup/recovery key** | Protects data or key recoverability. | If rotated/destroyed, can legacy backups still restore? |

### 3.1. Key Inventory Is the Foundation

A rotation program must know at least:

- **Key ID/version**, key type, algorithm/parameters, and usage purpose.
- KMS/HSM or management source; custody location, region, account/project, and owner.
- Dependent consumers/services, data, or artifacts; environment and trust boundaries.
- Creation date, activation date, cryptoperiod, review/expiry dates, and triggers.
- Current state and encrypt/decrypt/sign/verify/wrap/unwrap permissions.
- Backup/recovery procedures, backup dependencies, and destruction policies.
- Admin permissions, approvers, audit events, findings, and active exceptions.

Inventories must reconcile against **KMS/HSM, code/configs, cloud IAM, certificate inventories, secrets managers, deployment manifests, and runtime telemetry**. A self-reported spreadsheet is helpful yet insufficient without checking completeness.

## 4. Envelope Encryption: DEKs and KEKs

### 4.1. Basic Structure

In **envelope encryption**, an application uses a **DEK** to encrypt data; the DEK is protected by a **KEK** in KMS/HSM. Apps typically store ciphertext alongside metadata and the wrapped DEK, never storing plaintext KEKs in the database.

```mermaid
flowchart TD
    A["Application requests data key"]
    B["KMS/HSM creates or releases a DEK"]
    C["Plaintext DEK used in memory"]
    D["KMS wraps DEK with KEK version"]
    E["Application encrypts data with DEK"]
    F[("Ciphertext + wrapped DEK + key metadata")]
    A --> B
    B --> C
    B --> D
    C --> E
    D --> F
    E --> F
    C -.->|"Clear from memory as soon as practical"| G["Process lifecycle"]
```

KMS/HSM governs KEKs and usage rights; DEKs may be generated per object, per batch, or per scope by design. **Never store plaintext DEKs/KEKs in source code, application properties, databases, or logs.**

An encrypted record typically needs metadata for accurate decryption:

```text
algorithm / suite
key identifier and version
wrapped DEK (if envelope encryption)
nonce / IV and authentication tag
ciphertext
associated data context (or stable references to reconstruct it)
schema / format version
```

Metadata does not necessarily need secrecy, yet requires integrity and binding to the exact data. **Never repeat nonces/IVs with the same key in modes requiring unique nonces**, such as AES-GCM.

### 4.2. Rotating a KEK: Rewrap

When only the KEK needs replacement while DEKs and data encryption algorithms remain sound:

1. Create or activate a new KEK version in KMS/HSM.
2. Verify services/workers hold scoped rights to use the new version.
3. Call the KMS rewrap/re-encrypt-key operation to **re-wrap DEKs** under the new KEK.
4. Atomically update version metadata and store the new wrapped DEK.
5. Verify decryption across new records and relevant backups/replicas.
6. After confirming sufficient coverage, stop wrapping under the old KEK; retain old unwrap capability for the required transition window.
7. Retire/destroy the old KEK only once zero wrapped DEKs or backups require it and recovery procedures are verified.

In this flow, **data ciphertext can stay intact** because the DEK doesn't change; only the wrapped DEK updates. Rewrapping generally lowers cost and time compared to decrypting/re-encrypting all data, yet **does not replace DEKs** and does not remediate a compromised DEK.

### 4.3. Rotating a DEK: Re-encrypt

When a DEK is suspected exposed, algorithms/parameters must change, or policies mandate rotating content-protecting keys:

1. Generate a new DEK and new version metadata.
2. Read old ciphertext using the old key under controlled permissions.
3. Authenticate decrypted data and verify context/AAD.
4. Encrypt plaintext with the new DEK and fresh nonces per algorithm rules.
5. Persist the new ciphertext and wrapped DEK using recoverable transactions/checkpoints.
6. Verify read-back via real consumers and reconcile integrity.
7. Monitor objects still using old versions; handle copies, caches, backups, and derived data.
8. Retire/destroy the old key only once dependency and retention criteria are met.

**Re-encryption cannot restore confidentiality to plaintext previously stolen by an attacker.** If the old key was compromised, investigate exposed data and exposure timelines rather than merely running a batch re-encrypt and declaring the incident fully resolved.

### 4.4. Comparing Rewrap vs. Re-encrypt

| Criterion | Rewrap DEK with New KEK | Re-encrypt Data with New DEK |
| --- | --- | --- |
| What changes | Wrapped DEK / DEK-protecting key metadata. | Data ciphertext, DEK, and related metadata. |
| Ciphertext content | Typically unchanged. | Changes. |
| Suitable when | KEK needs rotation while DEK/data cipher remain trusted. | DEK exposed, replacing data keys, changing algorithms, or content rekey mandates. |
| Cost | Typically lower; processes wrapped DEKs only. | Potentially high due to reading/writing data and integrity checks. |
| Risks | Missing copies/backups of wrapped DEKs; KMS permission or version mapping errors. | Outages, data corruption, partial migrations, missed coverage, write races. |
| Does not solve | Exposed DEKs or previously stolen ciphertext/plaintext. | Plaintext/ciphertext copies already exfiltrated; unmigrated backups. |

**Select the operation by key type and threat**, rather than calling everything "rotate encryption key."

## 5. Phased Rotation and State Management

### 5.1. Reference State Model

| State | Meaning | Rule |
| --- | --- | --- |
| `PENDING` | Created but not yet approved/activated. | Not used by workloads outside authorized testing. |
| `ACTIVE` | New key used for new cryptographic operations per approved purpose. | Only one active version per purpose/scope unless policy designs otherwise. |
| `DECRYPT_ONLY` / `VERIFY_ONLY` | Not used for new encrypt/sign, yet needed to read/verify legacy artifacts. | Constrain consumers and retention duration. |
| `RETIRING` | Removing dependencies or migrating data. | Monitor coverage, copies, and unmigrated consumers. |
| `REVOKED` | No longer trusted or permitted for use. | Block per purpose; address affected data/tokens/certificates. |
| `DESTROY_PENDING` | Past active usage, awaiting final checks and destruction approval. | Do not auto-destroy while dependencies/backups need recovery. |
| `DESTROYED` | Key material destroyed under evidenced procedure. | Retain audit metadata; never retain material. |

Not every system uses these exact state names. What matters is **controlled, conditional state transitions without coverage gaps**. For instance, an old signing key may need its public key in verify-only status; an old decryption key may need to outlive its encryption cryptoperiod.

### 5.2. Standard Rotation Workflow

1. **Discover:** pull key inventory, consumers, data, versions, and dependencies.
2. **Plan:** specify reason, rotation type, scope, timeline, owner, cryptoperiod, compatibility, backups, and recovery.
3. **Approve:** verify separation of duties, risk assessment, maintenance window, and halt conditions.
4. **Create:** generate new key version in KMS/HSM; verify algorithm, usage, policy, and permissions.
5. **Distribute/prepare:** update verifiers, trust stores, workloads, or metadata before issuing/encrypting under the new key.
6. **Activate:** route new encrypt/sign operations to the new version; watch errors and latency.
7. **Migrate:** rewrap or re-encrypt target objects via batched checkpoints.
8. **Verify:** check consumers, data, backups, replicas, tokens/certificates, and legacy read paths.
9. **Retire/revoke:** restrict the old key per purpose; destroy once zero dependencies remain and approvals exist.
10. **Close:** store evidence, update inventory, findings, metrics, and lessons learned.

```mermaid
flowchart TD
    A["Inventory + rotation trigger"]
    B["Risk, dependency, backup and recovery plan"]
    C["Approval / dual control"]
    D["Create new key version"]
    E["Prepare consumers and metadata"]
    F["Activate new key for new operations"]
    G["Migrate old dependencies: rewrap / re-encrypt"]
    H["Verify coverage, reads, backups and runtime"]
    I{"No required dependency remains?"}
    J["Keep old key restricted / investigate"]
    K["Retire or revoke old key"]
    L["Destroy only after final approval and recovery check"]
    M["Evidence, inventory and assurance closure"]
    A --> B --> C --> D --> E --> F --> G --> H --> I
    I -->|No| J --> G
    I -->|Yes| K --> L --> M
```

### 5.3. Overlap and Compatibility

Some rotations require an overlap window:

- Consumers must learn the **new public key** before issuers begin signing with the new private key.
- Services reading ciphertext must support both old and new key versions during migration.
- Database migrations may write the new format while reading the legacy format.
- Credential rotation may require updating multiple consumers; bound overlap strictly and never leave two secrets active indefinitely.

Overlap requires **purpose, scope, duration, and exit conditions**. If the old key was compromised, keeping it active solely for convenience is dangerous; emergency rotation may require rapid revocation and accepting disruption per incident/risk owner decisions.

## 6. Triggers: Scheduled Cycles and Emergency Rotation

### 6.1. Scheduled Rotation

Scheduled rotation relies on cryptoperiods and policies:

- Reaching review dates or cryptoperiod expiration.
- Key exceeding defined data/signature/operation thresholds.
- Algorithm, parameter, or cryptographic baseline updates.
- Changes to owner, vendor, KMS/HSM, account/project, or trust boundary.
- Environment, region, tenant, or workload model transitions.
- Customer, contractual, or applicable regulatory mandates.

Schedules should feature **automated reminders and completion evidence**, yet never auto-destroy old keys solely on a calendar date. Systems must track which consumers, backups, ciphertexts, and retention obligations still rely on the key.

### 6.2. Emergency Rotation on Suspected Compromise

Emergency triggers may include:

- Discovering key material, private keys, API secrets, or plaintext DEKs in repos/logs/tickets.
- KMS/HSM audits showing anomalous exports, unwraps, signatures, or policy edits.
- Compromise of a key-admin account or overly privileged workload.
- Vendor or employee reporting a lost device, credential leak, or unauthorized access.
- Exposed certificates/private keys, copied token signing keys, or broken algorithms.
- Compromised key generation/backup sources or loss of key inventory integrity.

An emergency response requires **containment and impact scoping**, not merely creating a new key:

1. Trigger incident workflows and preserve audit logs, metadata, timestamps, identities, and access traces.
2. Identify dependent purposes/consumers/data/tokens/certificates tied to the suspected key.
3. Block creating new data/signatures with that key; revoke/disable per incident-commander-approved plans.
4. Generate and deploy a new key via KMS/HSM and update trusted consumers.
5. Re-encrypt/rewrap/revoke tokens/certificates or credentials by type; assess stolen copies.
6. Hunt for signs of abuse, data reads/tampering, and attacker possession of ciphertext/plaintext.
7. Verify backups, replicas, caches, external processors, and recovery readiness.
8. Retest, confirm old keys are rejected for blocked purposes, and close findings with evidence.

**No single revocation sequence fits all key types.** Revoking a signing key, disabling a KEK, changing a DB password, and rotating a TLS cert carry vastly different impacts. Maintain separate runbooks, authorities, and drills to avoid locking out decryption or causing uncontrolled outages.

## 7. KMS/HSM, IAM, and Key Governance

### 7.1. Role of KMS and HSM

A **Key Management Service (KMS)** manages key IDs/versions, policies, cryptographic operations, audits, and rotation workflows. A **Hardware Security Module (HSM)** protects key operations/material inside a controlled hardware boundary. Organizations may adopt HSM-backed KMS or dedicated HSMs; evaluate actual architecture.

KMS/HSM reduces raw key handling yet **does not automatically ensure**:

- IAM grants access strictly to authorized workloads and operations.
- Applications select the right key version and never fall back to old keys.
- Administrators cannot unilaterally alter policies, export, or destroy keys out-of-process.
- Backups/replicas and regions satisfy conditions.
- Audit logs are retained, protected, and monitored.
- All consumers switched to the new key before retiring the old key.

### 7.2. Separation of Duties and Least Privilege

| Role | Appropriate Privileges / Responsibilities |
| --- | --- |
| **Key owner / service owner** | Defines purpose, consumers, cryptoperiod, and availability/recovery needs. |
| **Key administrator** | Administers lifecycle and policies per process; does not implicitly read app data. |
| **Security/Risk** | Evaluates threats, algorithms/parameters, cryptoperiods, and residual risk. |
| **Operator** | Deploys configs/rollouts and verifies runtime per approval. |
| **Application workload** | Calls only scoped encrypt/decrypt/sign/verify/wrap/unwrap operations. |
| **Auditor/assurance reviewer** | Inspects permissions, approvals, operation logs, coverage, and destruction evidence. |
| **Incident commander** | Coordinates emergency actions per authority and runbook. |

High-risk actions like **exporting key material, editing policies, disabling/revoking, and destroying** may demand dual control, independent approval, or quorum based on risk. Never grant `kms:*` across services merely for convenience.

### 7.3. Audit Trail of Key Operations

Log and monitor relevant events:

- Key create/import/enable/disable/destroy and version promotions.
- Encrypt/decrypt/sign/verify/wrap/unwrap by principal, key ID, timestamp, and outcome.
- Policy/IAM/role edits, grants/revocations, and break-glass actions.
- Rotation jobs, migrated/unmigrated object counts, and errors.
- Exports/backups/restores or HSM/KMS administrative logins.
- Region/replication changes, key aliases, or key version mappings.

Never log raw key material, plaintext DEKs, private keys, or tokens. Audit events also require **integrity, access control, and retention**; if key admins can delete audit evidence, assurance collapses.

## 8. Java/Spring Boot: Integrating Rotation Without Managing Raw Keys

### 8.1. Design Principles

Applications should depend on a **key management abstraction** rather than reading static keys from properties files. Specific provider names depend on the organization's KMS/HSM platform; this lesson uses interfaces to clarify boundaries:

```java
public record KeyReference(
        String keyId,
        String version,
        String purpose
) {}

public interface KeyManagementPort {
    KeyReference activeKey(String purpose);

    WrappedDataKey generateDataKey(String keyId);

    WrappedDataKey rewrap(
            WrappedDataKey oldWrappedKey,
            String newKeyId
    );

    byte[] decryptDataKey(WrappedDataKey wrappedKey);
}

public record WrappedDataKey(
        String keyId,
        String version,
        byte[] encryptedKey
) {}
```

This is an **illustrative interface**, not a standard KMS API. In real implementations, methods returning plaintext DEKs exist only when needed and stay confined to appropriate adapters/memory scopes; never expose DEKs to controllers, DTOs, logs, or persistent stores. Use KMS APIs supporting direct encrypt/decrypt or data-key generation to shrink plaintext key exposure in app memory.

### 8.2. Storing Versioned Metadata

For example, an encrypted record may carry:

```java
public record EncryptedRecord(
        String algorithm,
        String kekId,
        String kekVersion,
        byte[] wrappedDek,
        byte[] nonce,
        byte[] ciphertext,
        int formatVersion
) {}
```

This metadata enables choosing proper decryption and rotation operations. **Never store plaintext KEKs/DEKs** inside the record. Protect metadata integrity and bind it to the exact record; if an attacker alters `keyVersion`, `recordId`, or context, decryption may fail or behave unexpectedly.

### 8.3. AES-GCM Illustration with KMS-Managed DEK

The snippet below illustrates only **Java Cryptography Architecture (JCA) usage** once a DEK is safely supplied by an adapter. In production, use vetted libraries/SDKs and integration patterns; never invent cryptographic protocols or manage key lifecycles inside controllers.

```java
public final class AesGcmDataCipher {
    private static final int TAG_BITS = 128;

    public byte[] encrypt(
            SecretKey dataKey,
            byte[] nonce,
            byte[] plaintext,
            byte[] associatedData
    ) throws GeneralSecurityException {
        if (nonce == null || nonce.length != 12) {
            throw new IllegalArgumentException("Expected a 96-bit nonce");
        }

        Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
        cipher.init(
                Cipher.ENCRYPT_MODE,
                dataKey,
                new GCMParameterSpec(TAG_BITS, nonce)
        );
        cipher.updateAAD(associatedData);
        return cipher.doFinal(plaintext);
    }

    public byte[] decrypt(
            SecretKey dataKey,
            byte[] nonce,
            byte[] ciphertext,
            byte[] associatedData
    ) throws GeneralSecurityException {
        Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
        cipher.init(
                Cipher.DECRYPT_MODE,
                dataKey,
                new GCMParameterSpec(TAG_BITS, nonce)
        );
        cipher.updateAAD(associatedData);
        return cipher.doFinal(ciphertext);
    }
}
```

**Critical security conditions:**

- The 96-bit nonce must be generated via CSPRNG or a uniqueness-guaranteeing mechanism; **never reuse a nonce with the same DEK in AES-GCM**.
- `associatedData` must come from stable, authenticated context (e.g., record ref, tenant, schema version), never blindly from clients.
- The authentication tag must be verified; verification errors must fail the operation without returning partial plaintext.
- `SecretKey` must originate from trusted KMS/adapter mechanisms with bounded memory lifespan; Java garbage collection does not guarantee immediate physical erasure.
- The snippet above does not generate nonces, wrap DEKs, call KMS, store ciphertexts, or handle concurrency/rotation; it is **not a complete encryption layer**.

### 8.4. Rewrapping DEKs via an Adapter

A worker can update wrapped DEKs without decrypting underlying content:

```java
public class DekRewrapWorker {
    private final KeyManagementPort keyManagement;
    private final EncryptedRecordRepository records;

    public DekRewrapWorker(KeyManagementPort keyManagement,
                           EncryptedRecordRepository records) {
        this.keyManagement = keyManagement;
        this.records = records;
    }

    public void rewrapRecord(
            String recordId,
            String newKekId
    ) {
        EncryptedRecord current = records.getRequired(recordId);

        WrappedDataKey oldDek = new WrappedDataKey(
                current.kekId(),
                current.kekVersion(),
                current.wrappedDek()
        );

        WrappedDataKey newDek = keyManagement.rewrap(oldDek, newKekId);

        records.replaceWrappedKeyIfVersionMatches(
                recordId,
                current.kekVersion(),
                newDek.keyId(),
                newDek.version(),
                newDek.encryptedKey()
        );
    }
}
```

Repository and method names are **hypothetical examples**. `replaceWrappedKeyIfVersionMatches` represents a version-checked update preventing concurrent overwrite races. Production implementations require:

- Idempotency/checkpoints so job reruns never corrupt records.
- Checks that records haven't been deleted, altered, or rewrapped by another job.
- Bounded retries, throttling/KMS error handling, and dead-letter/quarantine queues.
- Audit events carrying record references and versions without plaintext DEKs.
- Record-count reconciliation by key version and detection of skipped records.
- Metadata rollback handling if KMS succeeds yet DB update fails; old wrapped DEKs must remain usable until commit.
- Restore tests on backups containing old wrapped DEKs.

### 8.5. JWT Signing Key Rotation with `kid` and JWKS

For asymmetrically signed JWTs, issuers sign with private keys while verifiers fetch trusted public keys via config/JWKS. Rollovers generally require:

1. Generate a new key pair in KMS/HSM or an appropriate key management system.
2. Publish the new public key in JWKS prior to signing tokens with it.
3. Wait for verifiers to refresh/cache public keys per defined mechanisms and confirm they see the new `kid`.
4. Switch the issuer to sign new tokens with the new private key, setting `kid` cleanly in headers per protocol.
5. Keep the old public key available to verify valid unexpired tokens during an overlap calculated from **token lifetime, clock skew, and cache behavior**.
6. Once old tokens expire and no valid dependencies remain, remove the old public key per policy.

If the old private signing key was compromised, normal overlap may be unsafe: evaluate revoking/invalidating tokens, forcing re-authentication, or following incident playbooks. **Never simply drop the old public key from JWKS** while ignoring active issued tokens and verifier caches.

### 8.6. TLS Certificate and Credential Rotation

For TLS, consider **private key, certificate, chain, SAN, trust stores, expiry, and consumers**. Issuing a new certificate while reusing an old private key does not always satisfy rekeying goals. Verify which certificate live endpoints actually serve, whether reloads/rollouts finished, and whether clients hold matching trust chains.

For DB passwords/API secrets, execute consumer-by-consumer plans: create new credentials, grant scoped rights, switch workloads, verify connectivity, revoke old credentials. If a service permits only one password at a time, plan coordinated cutovers or bounded credential overlap mechanisms. **Never write secrets into logs or shell histories** to verify rotation.

## 9. Backups, Disaster Recovery, and Reading Legacy Data

Rotation can break recoverability if organizations retire keys before verifying **all backups and replicas**. An encrypted backup from six months ago may still need an older KEK/DEK version to restore; deleting old keys can cause permanent data loss.

### 9.1. Questions to Answer

- Which ciphertext and wrapped DEK versions do backups hold?
- Does KMS/HSM replicate key versions into appropriate DR regions? Does that replication satisfy data and key residency mandates?
- Who is authorized to restore or use keys in DR; are dual control and audits enforced?
- Can restore procedures read old data while rotation is in flight?
- After restoring an old snapshot, can the system migrate key metadata up to current versions?
- Does key destruction jeopardize restoring backups under valid retention?
- Are restore drills exercised against **both old and new key versions**, rather than testing database restore alone?

### 9.2. Rotation Must Not Break Restores

A safe procedure should test:

1. Creating a snapshot containing data protected by the old key version.
2. Rotating KEK/DEK and migrating data per plan.
3. Restoring the old snapshot inside a controlled DR environment.
4. Verifying scoped permission to use the old key, data readability, and integrity.
5. If post-restore migration exists, verifying records transition to the new key version.
6. Recording evidence of recovery duration, errors, and key dependencies.

**Never destroy a key solely because production databases show zero old-version records** if backups, archives, replicas, exports, or legal retention still require it. Conversely, never retain keys indefinitely without owners, justification, and restricted access.

## 10. Rollbacks, Mid-Run Failures, and Consistency

### 10.1. Design Rollback Before Activation

A rotation may encounter:

- Workload A adopted the new key while Workload B hasn't received it yet.
- KMS produced a new wrapped DEK yet the DB failed to commit metadata.
- A re-encryption batch partially succeeded before the worker crashed.
- JWKS published the new public key yet verifier caches haven't refreshed.
- A new certificate proves incompatible with certain legacy clients.
- A new credential wasn't deployed across every consumer.

Rollbacks must identify **which prior state remains safe to revert to**. For scheduled rotations without compromise, rollout can pause and safely keep using the old key temporarily if policy allows. For key compromises, **never roll back to using a compromised key merely for convenience**; choose alternative recovery/availability paths.

### 10.2. Re-encryption Batches Must Checkpoint

Every batch should persist:

- Job ID, record range, source/target key versions, and schema/algorithm.
- Checkpoints or cursors; counts of successes, failures, retries, and pending items.
- Compare-and-swap/version checks to avoid overwriting concurrent updates.
- Read-back and integrity verification states.
- Idempotent rerun safety without generating duplicate nonces or misusing DEKs.
- Handling for undecryptable records, corrupt data, or unavailable KMS.

Never delete old ciphertext before new ciphertext commits and passes verification. When temporarily retaining both, protect the old copy per classification and retention rules.

### 10.3. Controllable Transition Sequence

```text
PREPARE:
  create new version; validate permissions and consumers
ACTIVATE:
  route new encrypt/sign operations to new version
MIGRATE:
  process old records in bounded, checkpointed batches
VERIFY:
  sample and reconcile all objects, backup and replicas
RETIRE:
  restrict old key to required decrypt/verify operations
DESTROY:
  only after dependency, recovery, retention and approval checks
```

This is a **sequence template**, not a replacement for purpose-specific key runbooks.

## 11. Crypto Agility and Algorithm Transitions

**Crypto agility** is the ability to switch algorithms, parameters, key sizes, protocols, or providers without rewriting entire applications or losing access to legacy data.

Recommendations:

- Store **algorithm/suite and format version** alongside required metadata; avoid assuming all ciphertexts share one permanent algorithm.
- Separate **key IDs/versions** from business logic and never hardcode key material.
- Maintain adapter/provider boundaries enabling KMS/HSM swaps within assessed scope.
- Keep historical test fixtures/ciphertexts to verify read compatibility during migrations.
- Inventory every place using algorithms, including TLS, JWT, databases, backups, and file exports.
- Assess algorithm migration plans upon new cryptographic advisories or applicable post-quantum mandates.

**Never pick weak algorithms or custom ciphers** to ease migration. Stick to approved algorithms, modes, and libraries; transitions must pass security reviews and compatibility tests.

## 12. Control Statements and Assurance Tests

### 12.1. Sample Control Statements

| Control ID | Control Statement | Verification |
| --- | --- | --- |
| `KEY-LIFE-01` | All production keys have an owner, purpose, type, version, cryptoperiod, consumers, and managed lifecycle state in the inventory. | Reconcile KMS/HSM, code/configs, certificates, and runtime consumers against inventory. |
| `KEY-ROT-02` | Keys rotate per approved cryptoperiod or risk triggers; rotations require plans, owners, and fitting approvals. | Review schedules/triggers, approvals, key versions, and job evidence. |
| `KEY-USE-03` | Workloads hold cryptographic privileges strictly needed for purpose; raw key material never enters configs/logs. | IAM reviews, KMS audits, secret scanning, and log tests. |
| `KEY-MIG-04` | All data/consumers relying on old keys are migrated or kept in controlled decrypt/verify-only states. | Version coverage, decrypt/re-encrypt tests, consumer inventory. |
| `KEY-DR-05` | Backup/DR can restore data relying on both old and new key versions within retention scope. | Restore drills and key dependency evidence. |
| `KEY-REV-06` | When key compromise is confirmed/suspected above thresholds, incident/revocation workflows trigger and affected consumers are handled. | Tabletop/live exercises, audit events, post-revocation negative tests. |
| `KEY-DEST-07` | Keys are destroyed only after confirming zero dependencies, retention, backup, or recovery needs plus formal approvals. | Destruction checklists, dependency scans, approvals, KMS destruction evidence. |

### 12.2. Testing Critical Conditions

| Test Group | Cases to Test | Expected Outcome |
| --- | --- | --- |
| **New key activation** | Authorized workload uses new key version; out-of-scope workload attempts access. | Authorized workload succeeds; unauthorized principal denied and audited. |
| **Old-key handling** | Attempt new encrypt/sign with old key post-retirement; read legacy data per policy. | New operations blocked; decrypt/verify confined to approved scope. |
| **Data migration** | Sample rewrap/re-encrypt, batch retries, partial failures, and concurrent writes. | Integrity preserved, job idempotent, accurate checkpoints/reconciliation. |
| **JWT rollover** | New token carries new `kid`; old token inside overlap; revoked token. | Verifier selects right public key; revoked tokens untrusted per policy. |
| **TLS rotation** | New certificate, chain, hostname, and legacy consumers/clients. | Endpoints serve valid cert; no nodes retain old certs outside plan. |
| **Credential rotation** | Consumers move one by one to new secret; test old secret post-revocation. | Valid consumers work; old secret rejected once expired/revoked. |
| **Backup/DR** | Restore snapshot encrypted with prior key version. | Data restores cleanly with key access logs; no privilege expansion. |
| **KMS outage** | KMS timeouts, throttling, or unreachable policy store. | Never falls back to hardcoded keys or plaintext; errors handled/monitored safely. |
| **Destruction** | Attempt destruction while dependent records/backups still exist. | Workflow blocks destruction and reports incomplete dependencies. |

### 12.3. Evidence Quality

A log showing `CreateKeyVersion` succeeded proves only that a new key was created. It **does not prove** applications use the new key. A dashboard stating "rotation completed" is credible only alongside independent reconciliation of **population, consumers, data, and runtime versions**.

Evidence should include:

- KMS/HSM events and key version metadata.
- Approvals, owners, cryptoperiods, risk assessments, and change tickets.
- CI/security tests and adapter/workload build IDs.
- Effective IAM permissions, runtime configs, and consumer discovery.
- Counts of rewrapped or re-encrypted objects/records, legacy-version remainder, errors, and checkpoints.
- Decrypt/verify/read tests and integrity reconciliation.
- Backup/restore tests, DR key availability, and destruction reviews.
- Negative tests proving old keys can no longer perform new operations or were revoked.

## 13. Claim – Argument – Evidence for Key Rotation

### 13.1. Clearly Scoped Claim

**Claim:** "For production student grade data in `learning-platform`, the new KEK version has been activated for DEK protection; wrapped DEKs within the inventoried population transitioned to the new version, data remains decryptable with verified integrity, while the old KEK retains only permissions needed for documented dependencies/backups."

**Argument:**

1. Inventory covers datasets, wrapped DEKs, consumers, replicas, and backups in scope.
2. New KEK was created, approved, and granted with least privilege to workloads.
3. Rotation worker rewrapped DEKs by version with checkpoints, leaving ciphertext intact.
4. Reconciliation confirms every population item holds an appropriate version or is documented as pending/exception.
5. Decrypt and integrity tests confirm readability; backup/DR restores were tested.
6. Old KEK is restricted to remaining valid purposes; destruction waits until dependencies resolve.

**Evidence:**

| What Needs Proof | Evidence | Limitations |
| --- | --- | --- |
| Complete population | KMS inventory, DB/object catalogs, backup/replica lists, key-version scans. | Offline exports or unintegrated systems may remain outside inventory. |
| Valid new key | KMS/HSM metadata, approvals, policies, key usage tests. | Creating a key does not prove consumers use it. |
| Actual rotation | Worker runs, checkpoints, record counts by version, operation audits. | Counts must reconcile against an independent population. |
| Intact data | Decrypt/read tests, authentication tag/integrity checks, reconciliation. | Sampling doesn't prove entirety without a coverage strategy. |
| Restorable backups | Restore drills using old/new snapshots, key access evidence. | Covers only tested backups/versions. |
| Restricted old key | Effective IAM permissions, state, negative encrypt tests, audits. | Does not prove key material vanished from all copies absent destruction evidence. |

**Claim limits:** If backups in another region remain uninventoried, you cannot claim all data migrated. If a few consumers still require the old KEK, the accurate state is **controlled retired/decrypt-only**, not destroyed.

### 13.2. Sample Rotation Record

```yaml
rotation_id: "ROT-EXAMPLE-001"
key:
  key_id: "learning-data-kek"
  purpose: "Wrap data encryption keys"
  key_type: "KEK"
  old_version: "<previous-version>"
  new_version: "<new-version>"
  algorithm: "<approved-key-wrapping-suite>"
scope:
  system: "learning-platform"
  environment: "production"
  datasets: ["academic-grades", "learner-progress"]
  replicas_and_backups: ["<verified-scope-reference>"]
trigger:
  type: "SCHEDULED"
  policy_ref: "<approved-cryptoperiod-policy>"
owners:
  key_owner_role: "key-owner"
  operator_role: "kms-operator"
  approver_role: "independent-approver"
plan:
  method: "REWRAP_DEK"
  compatibility_window: "<approved-window>"
  rollback_ref: "<tested-runbook>"
execution:
  job_ref: "<actual-rotation-job>"
  total_population: "<reconciled-count>"
  migrated_count: "<verified-count>"
  remaining_old_version_count: "<verified-count>"
  failed_count: "<verified-count>"
verification:
  decrypt_test_ref: "<actual-test-artifact>"
  integrity_check_ref: "<actual-reconciliation>"
  backup_restore_ref: "<actual-restore-evidence>"
old_key:
  state: "DECRYPT_ONLY"
  remaining_dependencies: ["<documented-backup-reference>"]
  destruction_approval_ref: null
assurance:
  status: "INSUFFICIENT_EVIDENCE"
  residual_risk: "UNDER_REVIEW"
  findings: []
reassess_on:
  - "Key compromise or cryptographic guidance change"
  - "New consumer, data store, backup or region"
```

This is an **illustrative data template**, not an actual rotation outcome. Never fill in `PASS` without real artifacts, population reconciliation, and restore evidence. Records must enforce read/write access controls and never contain key material, plaintext DEKs, private keys, or secrets.

## 14. Metrics, Auditing, and Continuous Assurance

### 14.1. Metrics to Monitor

| KPI/KRI | Question | Avoiding Misinterpretation |
| --- | --- | --- |
| % of key inventory with owner, purpose, cryptoperiod, and consumers | Do we know which key protects which assets? | 100% metadata doesn't prove full inventory if KMS/runtime holds uncatalogued keys. |
| Count of key versions past cryptoperiod | Are keys overdue for review/rotation? | Weigh key type, risk, and triggers; don't just count days. |
| % of workloads using active key version | Have consumers switched? | Observe runtime operations, not just declarative configs. |
| % of data/DEKs still on old versions | Did migration cover the population? | Must include backups, replicas, exports, and archives. |
| Operations using old key post-retirement | Are unexpected consumers or fallbacks active? | Valid legacy decrypts may occur; separate new encrypt/sign from old read/verify. |
| Time from compromise signal to containment/revocation | Emergency response agility? | Consider compromise severity and key purpose. |
| Backup restore drill pass rate | Did rotation break recovery? | One test doesn't cover all regions/backup versions. |
| Overbroad KMS/HSM privileges and policy drift | Who can export/disable/destroy keys? | Reconcile effective permissions and audit events. |
| % of rotations with approvals and independent verification | Is separation of duties enforced? | Rubber-stamp approvals don't prove verification quality. |
| Key destructions blocked by dependencies | Are dependency checks gating destruction? | Never game metrics down by ignoring backups/retention. |

### 14.2. Continuous Assurance Triggers

Reassess whenever:

- Adding services, workers, microservices, or databases using keys.
- Changing KMS/HSM, IAM, regions, backups/replication, or providers.
- Changing algorithms, crypto libraries, TLS profiles, JWT issuers/verifiers, or data formats.
- Experiencing key compromises, access anomalies, secret leaks, cert incidents, or audit findings.
- Updating cryptoperiod policies, contracts, or regulatory mandates.
- Restoring legacy backups or migrating data across environments.
- Destroying keys or modifying retention affecting historical data.

One successful rotation **is not a permanent guarantee**. If new code hardcodes old keys, deployments drift, or a cron job keeps signing with an old version, assurance must catch it.

## 15. Common Mistakes

| Mistake | Consequence | Right Practice |
| --- | --- | --- |
| "Changing the alias rotated the key." | Alias points to new key while consumers or ciphertexts still rely on old key. | Check versions and runtime ops, migrate dependencies, reconcile population. |
| "Rotating KEK requires re-encrypting every ciphertext." | Unnecessary cost and downtime if rewrapping DEKs suffices. | Distinguish rewrap vs. re-encrypt per threat. |
| "Rewrapping suffices when a DEK leaked." | Old DEK still decrypts ciphertext and may have been copied by attackers. | Evaluate DEK rotation/re-encryption and incident response. |
| "Delete old key right after activating new key." | Legacy backups/replicas/ciphertexts become undecryptable. | Inventory dependencies, restore drills, and destruction approvals. |
| "Keep all old keys forever to stay safe." | Accumulates abusable keys lacking clear owners. | Time-bound decrypt/verify-only, review, and destroy once eligible. |
| "Scheduled rotation always handles compromises." | Attackers exploit leaked keys before the scheduled date. | Emergency triggers, containment, and revocation per runbook. |
| "New JWKS automatically invalidates old JWTs." | Verifiers may accept unexpired tokens or cache old keys. | Define overlap, token lifetimes, and revoke/invalidate as needed. |
| "New certificate means private key changed." | Cert may renew while reusing the old private key. | Verify key pair/version and rekey objectives. |
| "Managed KMS means IAM needs no review." | Workloads/admins can still misuse keys or hold overbroad rights. | Least privilege, dual control, audits, and effective permission tests. |
| "Job completed means all records migrated." | May miss backups, failed retries, replicas, or concurrent writes. | Independent population and key-version coverage reconciliation. |
| "AES-GCM doesn't require worrying about nonces." | Reusing nonces with the same key breaks security guarantees. | CSPRNG/unique nonces, tests, and metadata integrity. |
| "On key leak, just rotate; skip investigation." | Unknown which data/tokens were read, forged, or copied. | Incident triage, scoping, revocation, re-encrypt/reissue, access audits. |
| "Staging passed means prod uses the new key." | Configs, IAM, KMS regions, and runtimes can differ. | Post-deploy verification tied to real builds/regions/consumers. |

## 16. Practical Scenario: Rotating KEK for Transcript Data

**Context:** a Java/Spring Boot learning platform encrypts transcripts using envelope encryption. One KMS KEK protects DEKs. Operations is tasked with rotating the KEK per cryptoperiod:

1. KMS created the new KEK version and the dashboard shows `ACTIVE`.
2. The main API begins creating wrapped DEKs with the new version; an export worker keeps using a stale cached alias.
3. The rotation job rewrapped 95% of DEKs in the main database, omitting object storage exports, snapshots, and some backups.
4. A worker crashed after KMS rewrap succeeded while DB update timed out; some records have unclear wrapped DEK states.
5. Operations wants to disable the old key right away to "finish rotation."
6. A restore test from last month's backup failed because unwrap rights on the old version were revoked.
7. Rotation logs record only `completed=true`, missing population, failure counts, source/target versions, or reconciliation.
8. Later, a service account is found holding `Decrypt` rights across all KEKs in the project without purpose limits.

### 16.1. Tasks

1. Identify **at least six issues** across coverage, states, IAM, recovery, and evidence in the current process.
2. Distinguish what needs **rewrapping** vs. **re-encryption**; what facts are required to decide?
3. Design handling for unknown-state records after timeouts, ensuring idempotency without losing data readability.
4. Build a population covering DB, object storage, snapshots, backups, exports, workers, and other consumers. Propose independent reconciliation.
5. Write control statements for KEK rotation, effective permissions, and backup recovery.
6. Propose a plan restoring readability to legacy backups while constraining old KEK permissions; who approves and what evidence must be kept?
7. Design negative tests: out-of-scope workload using KEK, new encryption using old KEK post-retirement, destroying key with remaining backup dependencies, and KMS unavailable.
8. Write **Claim – Argument – Evidence** for "The new KEK has been applied to all in-scope data," showing why the current dashboard fails to prove it.
9. When may the old KEK be retired, revoked, and destroyed? Distinguish states and prerequisites for each.
10. If a key administrator/service account is found holding overbroad permissions, how should this finding be classified, which logs must be checked, and is emergency rotation required?

### 16.2. Self-Check Guidance

- Dashboard `ACTIVE` states only that the new key version was activated; it does not prove all consumers use it.
- **95% of database records** is not 95% of all data if population excludes exports, backups, snapshots, and replicas.
- After timeouts, inspect record/KMS operation states by ID and version; never blindly call rewrap again or overwrite a newer wrapped DEK.
- Old backups require the old key version until handled per retention/restore policies; premature disabling breaks recovery.
- Project-wide decrypt rights create a wide blast radius. Inspect principals, timestamps, key IDs, operations, and export/unwrap signs; narrow rights by scope.
- If DEKs weren't exposed and only the KEK changed, rewrap may fit. If DEKs were compromised or the data cipher must change, assess re-encryption.
- Accurate status prior to population and restore evidence is **`INSUFFICIENT_EVIDENCE`**, not `PASS`.
- Destroy only after proving zero ciphertexts, wrapped keys, backups, archives, legal retention, or DR dependencies remain and securing proper approvals.

## Summary

**Key rotation** is the process of transitioning cryptographic operations to a **new versioned, lifecycle-governed key**, while handling data, consumers, tokens, certificates, backups, and systems still relying on the old key in a controlled manner. Distinguish **rewrapping KEKs**, **re-encrypting with new DEKs**, signing key rollovers, cert/credential rotations, revocation, and destruction because each carries distinct impacts.

In **security assurance**, credible conclusions connect **key inventory and risk triggers → plans/approvals → creating and activating new versions → migration and consumer rollouts → decrypt/verify/backup checks → restricting or destroying old keys → evidence, findings, and continuous monitoring**. A dashboard reporting rotation complete or an active new key version does not prove safe system-wide migration; reconcile populations, effective permissions, recoverability, and runtime states within declared scopes.
