# Cryptographic key lifecycle

## 1. Key management is managing the entire lifecycle

A sound cryptographic algorithm only delivers its protection when keys are generated, authorized, used, replaced, and destroyed properly.

A system may encrypt data with an appropriate algorithm yet still be insecure if:

- Keys reside in source code or logs.
- Every workload has permission to decrypt every tenant.
- Old keys continue generating new data past their expiration.
- Backups lack the keys required for recovery.
- Rotation only changes a reference name without changing key material.
- Keys are deleted while data or backups still depend on them.
- A suspected compromised key continues to be used like a normal key.

The cryptographic key lifecycle is the set of states, operations, and controls applied from the time a key is planned until the key material can no longer be used or recovered within a defined scope.

[NIST SP 800-57 Part 1 Revision 5](https://nvlpubs.nist.gov/nistpubs/SpecialPublications/NIST.SP.800-57pt1r5.pdf) provides a framework of guidance on states, functions, and protection of keying material across the lifecycle.

In security requirements design, the goal is to answer:

> Which key is permitted to perform which operations, for whom, during what time window, and what evidence demonstrates that state transitions have taken effect?

### 1.1. Three goals to balance

| Goal | Question |
|---|---|
| Key confidentiality and integrity | Who can read, replace, or use the key material? |
| Proper intended use | Can the key be misused for the wrong algorithm, tenant, or action? |
| Data recoverability | When an incident or rotation occurs, is the data that must be retained still usable? |

Key protection is not only about preventing exposure. Deleting a key too early can render valid data unrecoverable. Keeping an unnecessary key for too long increases the impact scope if compromised.

### 1.2. There is no single lifecycle for all key types

Long-lived data encryption keys, signing keys, HMAC keys, and session keys have different needs.

For example:

- An encryption key may stop new encryption while still being needed to decrypt old data.
- A private signing key may stop signing, while the public key and old verification evidence still need to be retained.
- Normal HMAC verification still requires the secret or permission to call the appropriate verification service.
- Short-lived session keys typically do not have the same long-term storage needs as data keys.

Do not copy a single generic rotate/delete schedule across every key merely because they are all called secrets.

## 2. Concepts that must be distinguished

### 2.1. Logical key, version, and key material

| Concept | Meaning |
|---|---|
| Logical key | A managed object representing a key purpose or group |
| Key version | A specific version with an identity, metadata, and lifecycle |
| Key material | The actual cryptographic values used in the algorithm |
| Alias or primary pointer | A reference that can point to a different version |
| Key handle/reference | A way to request operations without necessarily retrieving the raw key |

Naming and level of separation depend on the platform. For instance, [Cloud KMS describes states at the key version level](https://docs.cloud.google.com/kms/docs/key-states), whereas other services have different models of logical resources and material.

What must be specified is the exact level at which the system tracks state.

### 2.2. Changing an alias is not the same as changing a key

If the alias `document-key` is renamed while still referencing the same material, guarantees tied to key age, usage volume, or nonce domain are not automatically refreshed.

Conversely, a logical key keeping the same ID may have its underlying material replaced by the platform according to its rotation mechanism.

Therefore, audits must distinguish between renaming, changing pointers, creating versions, and replacing material. Do not conclude rotation succeeded solely because a configuration string changed.

### 2.3. Public keys are not secret, yet still require protection

If a public key used for verification is replaced by another party's key, the system may accept forged evidence under a wrong trust relationship.

Requirements for public keys focus on provenance, integrity, identity binding, and verification policy. Do not omit lifecycle management simply because the key does not need to be kept confidential.

### 2.4. Key metadata also matters

Metadata may include:

- Key type and cryptographic profile.
- Intended purpose.
- Owner and authorized workloads.
- Tenant or data domain.
- State and effective timestamps.
- Generation or import source.
- Key version and wrapping relationships.
- Usage budget.
- Backup, archive, and destruction policies.

Key material does not need to be placed in the inventory. The inventory manages necessary references and attributes without becoming a second store of raw keys.

## 3. Start from assets, purpose, and dependencies

### 3.1. A key needs a reason to exist

Before generating a key, define:

```text
Asset: internal document content
Purpose: application-layer encryption
Owner: document engineering team
Workload: document-service
Scope: production environment and designated data domain
Operations: new encryption, authorized decryption
Dependencies: ciphertext, wrapped DEK, backups, and version configuration
```

Without identifying the asset or owner, later rotation, revocation, and destruction will rely on guesswork.

### 3.2. Dependencies can span multiple layers

In envelope encryption:

```text
KEK protects DEK
DEK protects data
Metadata binds ciphertext to the right key and profile
```

One KEK may protect many DEKs; one DEK may protect data according to a defined profile. Destroying a KEK can affect far more than a single record.

The inventory needs to record enough relationships to answer:

- Which data still depends on this version?
- Which wrapped keys need to be rewrapped?
- Which backups still require the old key?
- Are there any exports or replicas using the corresponding material?
- Which workloads still call that version?

A KMS does not automatically know about every ciphertext inside an application. The application must manage dependencies at the necessary level.

### 3.3. Separate environments and purposes

Production, staging/testing, and development should not share key material by default.

Similarly, a signing key is not automatically permitted for encryption; a key for tenant A does not automatically grant access to tenant B's data.

Separation must be enforced through key structure, permission policies, and context checks, rather than merely through naming conventions.

## 4. Verifiable state model

The table below is an illustrative application policy model. It is not a literal copy of the state names or APIs of every KMS.

| State | Meaning in the example model | Normal usage |
|---|---|---|
| PREPARED | Created but not yet activated for business operations | Does not create real data protection |
| ACTIVE | Permitted according to purpose, permissions, and validity period | Operations within policy |
| RETIRED | Stopped from creating new protected data | Only processes old data within scope |
| DISABLED | Operations temporarily suspended by the management system | Rejected per policy |
| COMPROMISED | Exposed or suspected of exposure | Not used as a normally trusted key |
| DESTROY_PENDING | Waiting for destruction conditions to complete | Does not operate as an ACTIVE key |
| DESTROYED | Material removed according to scope and destruction mechanism | Destroyed material cannot be used |

### 4.1. State is not the sole condition

An ACTIVE key is still subject to:

- Workload permissions.
- Permitted purpose and algorithm.
- Tenant or data scope.
- Validity period.
- Usage count or data volume limits.
- Required encryption/decryption context.
- Incident decisions and infrastructure constraints.

Do not let a single boolean `enabled` substitute for the entire policy.

### 4.2. State transitions require conditions

For example:

```text
PREPARED → ACTIVE:
    material ready
    correct profile
    permissions verified
    compatible workload and metadata
    owner approved per process

ACTIVE → RETIRED:
    new version ready for new creation
    stop issuing new data with old version
    permissions for processing old data restricted

RETIRED → DESTROY_PENDING:
    dependencies inventoried
    data and backups handled per retention
    approval and verification plan in place

DESTROY_PENDING → DESTROYED:
    destruction mechanism complete
    corresponding readback or evidence exists
    in-scope copies handled
```

Do not transition directly from "in use" to "destroyed" just because a housekeeping job notices the key has no recent logs.

### 4.3. Disabled does not mean destroyed

A disabled key usually still retains its material and may be re-enabled depending on the platform. Destruction is a different operation with different recovery consequences.

The [Cloud KMS key version states documentation](https://docs.cloud.google.com/kms/docs/key-states) illustrates the distinction among enabled, disabled, scheduled for destruction, and destroyed. During implementation, map the application policy model to the actual states of the chosen service, including its limits and recovery mechanisms.

### 4.4. Compromised is not a routine expiration

A key whose period for creating new protection has expired may still be appropriate for processing old data under policy.

A compromised key raises a different question: an unauthorized party may have read data, or forged valid ciphertexts, tags, or signatures during the exposure window.

Do not merely rotate and assert all old data remains trustworthy. An appropriate process is needed to assess scope, timeline, and independent evidence.

## 5. Planning and key generation

### 5.1. The profile must exist before or at creation time

Define:

- Baseline-compliant algorithm and key size.
- Intended purpose.
- Managed entropy source or generation mechanism.
- Whether the material is exportable.
- Module, provider, or service performing the operation.
- Administrative and usage permissions.
- Activation time and expiration.
- Storage, backup, and deployment region requirements.

Do not let callers create a key with an arbitrary algorithm and then require the application to accept it simply because the key already exists.

### 5.2. Generate keys within the appropriate boundary

Keys can be generated inside a cryptographic module or key management service, or via a mechanism designed according to deployment requirements.

What must be achieved:

- Key material is generated matching the profile.
- It does not appear in unnecessary places.
- It is not written into logs or build artifacts.
- Authorization is bound to actual workloads.
- Provenance and creator/task metadata exist.

Simply calling a random number generator function does not solve key distribution, storage, and usage authorization.

### 5.3. Import is a separate flow requiring controls

Imported keys may already have copies outside the KMS. Those copies affect claims of "destroyed" or "non-exportable."

Import requirements must specify:

- Origin and ownership of the material.
- Protection during transport/import.
- Verification of profile and metadata.
- Where the original copy is kept or how it is destroyed.
- Who can re-import.
- Behavior when imported material expires or becomes unavailable.

Do not treat importing into an HSM as proof that the raw key never existed outside the HSM.

## 6. Distribution, storage, and activation

### 6.1. Prefer invocation rights over broad raw key distribution

A workload may be granted encrypt/decrypt or sign/verify permissions via a handle or API without being able to read the raw key.

This reduces the number of places holding material, yet still requires limiting:

- Workload identity.
- Key reference.
- Operation.
- Context and data domain.
- Environment and access path.
- Permission duration.

Having permission to call decrypt remains sensitive even when the key cannot be exported. Application APIs must enforce data authorization rather than relying solely on the KMS allowing the workload to use the key.

### 6.2. Protected key distribution

If the architecture requires transferring material or wrapped keys, authenticate the recipient and protect confidentiality, integrity, and bound metadata.

Do not send raw keys over email, issue trackers, shared clipboards, or unmanaged temporary files.

Every new copy creates another location requiring access control, backup, logging, and destruction. That must be reflected in the inventory and threat model.

### 6.3. Bootstrap identity

An application needs a way to authenticate to the key system. If bootstrap credentials are hardcoded alongside source code, the risk may simply shift from the data key to another secret.

Requirements should specify the workload identity mechanism, permission scope, and replacement method. Avoid creating an unrecoverable circular dependency where every credential needed for decryption requires the very service that cannot yet be accessed.

### 6.4. Activation must be consistent with the envelope

An encryption request must use the matching key material and key reference.

Avoid:

```text
Read alias pointing to version A
    → encrypt with A
    → alias switches to B
    → save envelope recording version B
```

The design must snapshot or receive authoritative metadata for the exact operation so that ciphertext and decryption information are stored together consistently.

In some services, the ciphertext already carries sufficient information for the platform to select the material. In other models, the application must store the version reference. The contract must follow the actual mechanism, without assuming all KMS offerings behave identically.

## 7. Key usage and cryptoperiod

### 7.1. Creating new protection vs. processing old data

Separate two periods:

- The period during which the key may be used to create newly protected data.
- The period during which previously protected data may still be processed.

NIST SP 800-57 distinguishes usage purposes by originator and recipient sides, explaining why stopping new creation does not necessarily imply immediate destruction of material.

In product design, express this through specific operations: encrypt/decrypt, sign/verify, or wrap/unwrap. Do not use a single `expiresAt` field for all operations if they have different lifetimes.

### 7.2. Choose cryptoperiod based on risk and usage

Factors to consider:

- Sensitivity and required protection duration of the data.
- Algorithm and profile.
- Data volume or operation count under one key.
- Number of parties authorized to use the material.
- Environmental protection strength.
- Limits on nonces, counters, or other parameters.
- Cost of key replacement and migration.
- Detection, revocation, and recovery capabilities.

There is no single day count suitable for every key type. A policy needs specific values and rationale for each group, not just the phrase "rotate periodically."

### 7.3. Time limits do not replace usage budgets

A key still within its time window may hit limits on operation count or data volume. A lightly used key may still require replacement due to an incident or baseline change.

The system should support triggers based on time, usage volume, and events, depending on the profile.

For AEAD schemes with nonce requirements, nonce allocation state also belongs to the key lifecycle domain. Restoring or changing an alias must not break guarantees tied to the same material.

### 7.4. Key caching and revocation latency

If an application retains key material or unwrapped results in memory, disabling a key in the KMS does not necessarily cause all cached copies to lose usability immediately.

Requirements must define:

- What is cached and where.
- TTL or usage limits.
- How revocation signals are propagated.
- Maximum time for permissions to stop taking effect.
- Behavior when connectivity to the key service is lost.
- How memory dumps and memory read permissions are restricted per the threat model.

Do not promise "immediate revocation" if the architecture lacks controls over active copies.

## 8. Java example: time policy for an encryption key

The following Java 17+ example models only part of a policy for an illustrative application's symmetric encryption key. It does not map verbatim to all states of a KMS provider.

```java
import java.time.Instant;
import java.util.Objects;

public final class EncryptionKeyLifecycle {
    public enum State {
        PREPARED,
        ACTIVE,
        RETIRED,
        DISABLED,
        COMPROMISED,
        DESTROY_PENDING,
        DESTROYED
    }

    public record Policy(
            String versionReference,
            State state,
            Instant validFrom,
            Instant encryptUntil,
            Instant decryptUntil
    ) {
        public Policy {
            Objects.requireNonNull(versionReference);
            Objects.requireNonNull(state);
            Objects.requireNonNull(validFrom);
            Objects.requireNonNull(encryptUntil);
            Objects.requireNonNull(decryptUntil);

            if (versionReference.isBlank()) {
                throw new IllegalArgumentException(
                        "Missing key version reference"
                );
            }

            if (!validFrom.isBefore(encryptUntil)
                    || decryptUntil.isBefore(encryptUntil)) {
                throw new IllegalArgumentException(
                        "Invalid key usage periods"
                );
            }
        }
    }

    private EncryptionKeyLifecycle() {
    }

    public static boolean mayEncrypt(Policy policy, Instant now) {
        Objects.requireNonNull(policy);
        Objects.requireNonNull(now);

        return policy.state() == State.ACTIVE
                && !now.isBefore(policy.validFrom())
                && now.isBefore(policy.encryptUntil());
    }

    public static boolean mayDecrypt(Policy policy, Instant now) {
        Objects.requireNonNull(policy);
        Objects.requireNonNull(now);

        boolean allowedState =
                policy.state() == State.ACTIVE
                || policy.state() == State.RETIRED;

        return allowedState
                && !now.isBefore(policy.validFrom())
                && now.isBefore(policy.decryptUntil());
    }
}
```

Key points of the example contract:

- `validFrom` is inclusive of the start time.
- `encryptUntil` and `decryptUntil` are exclusive upper bounds.
- `RETIRED` does not allow new encryption.
- `DISABLED`, `COMPROMISED`, and destruction states do not allow normal usage.
- Metadata and timestamps must come from an authoritative source.
- Missing or unevaluated policy does not default to permission.

### 8.1. Code is not the entirety of authorization

A result of `mayDecrypt=true` still requires:

- Workload permission to invoke the operation.
- Tenant and object within scope.
- Key reference permitted by the resolver.
- Actual provider still allowing material usage.
- Valid usage budget and profile.
- Verified data constraints.

The application must not accept a `Policy` from user-supplied JSON and treat it as the source of truth for key state.

### 8.2. State must be accurate at the point of use

If policy is cached too long, code may grant access based on a stale snapshot.

The design must specify when state changes take effect and how they coordinate with in-flight operations. Do not assume a pure function provides atomicity across the policy database, KMS, and storage.

In real systems, enforcement at the key service and cache boundaries must coordinate with application checks.

## 9. Rotation, rewrap, and re-encryption

### 9.1. Rotation has multiple meanings

Distinguish:

| Operation | What changes | Does old data change automatically? |
|---|---|---|
| Switch alias/primary | Key selection point for new operations | Not by default |
| Rotate material | Material used according to platform mechanism | Per platform contract |
| Rewrap DEK | Protection layer of the data key | Data ciphertext may remain unchanged |
| Re-encrypt data | Data is encrypted anew | Yes, via migration process |
| Change profile | Applied algorithm or format | Requires compatibility/migration design |

For example, [AWS KMS rotation documentation](https://docs.aws.amazon.com/kms/latest/developerguide/rotate-keys.html) states that rotating KMS key material does not automatically rotate data keys or re-encrypt data protected by them.

This illustrates why the exact service contract must be read rather than inferring that "enabling auto-rotation" means all data has moved to the new key.

### 9.2. Controlled rotation flow

A plan may include:

1. Create or prepare the new version.
2. Verify profile, permissions, and required recoverability.
3. Verify the operation using appropriate synthetic data.
4. Direct new operations to select the new version.
5. Maintain old data processing paths within scope.
6. Rewrap or re-encrypt when required by the goal.
7. Inventory remaining dependencies.
8. Phase out old permissions in stages.
9. Destroy only when dedicated conditions are met.

This list does not imply every key type must undergo the same migration. What is required is that each relevant step is defined or explicitly documented as non-applicable.

### 9.3. Migration requires resumability and readback verification

A data migration job may be interrupted midway. Requirements should specify:

- How already-migrated records are identified.
- How to avoid writing new key metadata alongside old ciphertext.
- Idempotency.
- Data verification after writing.
- Partial failure handling.
- Rollback or resumption without violating nonce/profile rules.
- Copies residing outside the primary database.

Do not use the count of "scanned" records as proof that data migrated accurately.

### 9.4. Rotation upon compromise

Scheduled rotation and key compromise response are two different situations.

If an old key is exposed, moving current data to a new key does not restore confidentiality to old ciphertexts already captured by another party.

If a key used for MAC or signatures is exposed, data accepted during the exposure window must be re-evaluated. A valid tag or signature no longer settles who created it once the key is untrusted.

## 10. Backup, archive, and recovery

### 10.1. Data backups alone are insufficient

A ciphertext backup must simultaneously be able to recover:

- Necessary key material or key access permissions.
- Version and profile metadata.
- Corresponding wrapped DEKs and KEKs.
- Context such as AAD if needed for decryption.
- Policies and identities for the recovery workload.

Do not check only that the backup file exists or passes a checksum.

### 10.2. Do not back up every key type the same way

Long-lived encryption keys may require a recovery strategy to prevent data loss.

For private signing keys or short-lived keys, deciding whether to retain copies must weigh the purpose against the risk of forging evidence. Public verification material, certificate chains, and verification-supporting data also have distinct retention needs.

A rule to "back up all secrets" can expand exposure scope or contradict the goals of certain key types.

### 10.3. Recovery requires dedicated privileges

Key recovery privileges can bypass restrictions active in normal environments.

Define:

- Who may initiate recovery.
- Approval conditions.
- Where material is restored.
- Which identities are permitted to use it.
- Whether raw key export is permitted.
- Duration and post-recovery cleanup.
- Audit and readback.

The recovery procedure must not become an API for retrieving secrets more easily than the normal usage path.

### 10.4. Controlled recovery drills

Evidence must demonstrate that synthetic data is recovered within the committed timeframe and scope, using the intended key/metadata mechanisms.

Do not create a plaintext key copy to "make sure we can restore" and forget to manage it. Test copies also require a lifecycle and destruction per policy.

## 11. Revocation, retirement, and key destruction

### 11.1. Three distinct actions

- Stop new creation: block new encrypt, sign, or generate-MAC operations per purpose.
- Revoke or disable: prevent defined usage permissions.
- Destroy material: eliminate the ability to use or recover material within scope.

Do not use these three terms interchangeably in operational tickets.

For distributed public keys, disabling a central service does not automatically remove public key copies on clients. Appropriate trust update or revocation mechanisms are required.

### 11.2. Pre-destruction conditions

A destruction gate may require:

- No remaining data requiring retention depends on the key.
- Backups and replicas reviewed.
- No incomplete migrations.
- Required public verification material addressed.
- Export/import copies and caches evaluated.
- Owner and risk-appropriate approval obtained.
- Post-retirement observation period completed per policy.
- Completion timeline and verification mechanism defined.

The absence of recent usage logs does not prove that cold backups or infrequently accessed data no longer need the key.

### 11.3. Disabling to test impact does not replace inventory

A disable window can help detect active dependencies. However, archive data read only during incidents may not generate errors during that window.

Thus, observation is one source of evidence, not a replacement for inventory and recovery checks.

[AWS KMS key deletion documentation](https://docs.aws.amazon.com/kms/latest/developerguide/deleting-keys.html) emphasizes the consequence of losing decryption capability and the fact that the service does not maintain an inventory of all application ciphertexts. The application itself must understand its dependency scope prior to destruction.

### 11.4. Destruction and cryptographic erasure

Cryptographic erasure only meets the threat model goal if the keys needed to recover the data are genuinely no longer usable across in-scope copies.

Consider:

- Material in the primary service.
- Replicas and standby systems.
- External imports or exports.
- Key module backups.
- Caches or unwrapped material.
- Higher-level wrapping keys and alternative copies.
- Metadata that still allows recovery through another path.

Deleting a `keyId` row in a database does not constitute cryptographic destruction. An API status displaying `destroyed` must also be understood against the provider's contract regarding active systems, backups, and re-import capability.

Do not make absolute promises about every physical copy if the actual mechanism and evidence do not support that conclusion.

### 11.5. Post-destruction metadata

Evidence without material may need to be retained:

- Key reference or internal identifier.
- Type and purpose.
- Owner.
- State transition history.
- Destruction approval.
- Verification timestamp and outcome.
- Handled dependencies.

Retaining audit records does not mean retaining secrets. Read permissions for metadata must also follow system classification.

## 12. Authorization, responsibilities, and audit

### 12.1. Separate key administration from key usage

A role with permission to create keys or change policies does not necessarily need permission to decrypt data. A workload needing to encrypt does not necessarily need permission to destroy keys.

Roles can be separated into:

| Role | Illustrative responsibility |
|---|---|
| Data owner | Defines assets, retention, and access needs |
| Key owner | Owns key policy and lifecycle |
| Key administrator | Executes administration per granted permissions |
| Workload | Invokes operations within scope |
| Security/approver | Reviews exceptions or high-risk operations |
| Recovery operator | Restores within a controlled procedure |
| Auditor | Reads evidence under dedicated permissions |

Separation must match scale and risk; not every routine task requires multiple people. High-impact operations require appropriate approvals or controls.

### 12.2. Audit must describe decisions and outcomes

An event may include:

```text
actor
workload
operation
key reference/version
purpose
environment
decision
previous state
new state
approval reference
request/correlation ID
result
```

Do not log raw keys, private keys, plaintext data, or key service invocation credentials.

Key references can be sensitive metadata; logs still require appropriate access control and retention.

### 12.3. API success is insufficient for all state transitions

State readback and relevant effectiveness checks are required:

- Is the new version genuinely used for new operations?
- Is a disabled key still being used by caches beyond the allowed window?
- Has destruction completed or was it only scheduled?
- Have other nodes received the new policy?

Evidence must distinguish between "command sent," "platform reports state," and "system behavior meets requirements."

## 13. Writing verifiable requirements

### 13.1. Vague requirement

> All keys must be managed and rotated regularly.

This statement lacks scope, purpose, timeframes, and completion criteria.

### 13.2. Inventory requirement

> Every key version used to protect production data must have an owner, purpose, profile, material origin, permitted operations, usage timeframe, and dependency references needed for recovery. The inventory contains no raw material and is reconciled against keys actually in use.

### 13.3. Usage requirement

> Only verified workloads may invoke operations on keys within their granted scope. The ACTIVE state alone does not grant permission. Stopping new creation and continuing to process old data have separate policies; caches must not exceed the published revocation window.

### 13.4. Rotation requirement

> Rotation must clearly specify the material or version being changed, the selection point for new operations, and how processing of old data is preserved. If the goal requires rewrap or re-encryption, inventory, readback, and partial failure handling must exist. Enabling an automated setting is not itself evidence that data has migrated.

### 13.5. Destruction requirement

> A key may only be destroyed after dependencies across data, backups, replicas, and in-scope material copies have been evaluated per policy. The operation requires approval, follows platform-defined waiting periods, and produces completion evidence. No raw material is retained outside the inventory to avoid unrecoverable loss in an uncontrolled manner.

### 13.6. Incident requirement

> When key compromise is suspected, the system can halt relevant operations within a defined timeframe, transition to an appropriate key, and evaluate data within the impact scope. Trust is not restored merely by switching an alias or clearing alerts.

### 13.7. Traceability template

```text
ID: KEY-LIFE-01
Asset:
    key material and dependent data
Scope:
    production key versions in inventory
Rules:
    owner + purpose + state + operation + timeframe
Enforcement points:
    key service, workload policy, and application adapter
Rotation:
    new version for new operations, planned path for old data
Recovery:
    backups paired with necessary keys/context
Destruction:
    dependency gate and approval
Evidence:
    state readback, behavior, and synthetic data recovery
```

## 14. Evidence matrix and acceptance scenarios

The scenarios below are implementation criteria, not executed test results for a specific system.

| Risk | Control | Acceptance evidence |
|---|---|---|
| Unowned key | Mandatory inventory | No production version lacks identified purpose/owner |
| Material appears out of scope | Export restrictions and copy management | No secrets in source, logs, or artifacts outside policy |
| Workload uses wrong key | Scope by operation and data | Out-of-scope requests rejected |
| Expired key still creates new data | Operation/time policy | After cutoff, no new encryption uses the old key |
| Rotation only changes name | Track version/material | Evidence that new operations use actual material per contract |
| Loss of old data after rotation | Preserve recipient use capability | Sample old data remains processable within timeframe |
| Restore causes nonce reuse | State and key recovery management | No nonce issuance continues within already-used domain |
| Disable does not revoke cache | TTL limits and invalidation | Effect takes hold within committed timeframe |
| Destroyed while backups still need key | Dependency gate | Recovery or retention resolved prior to destruction |
| Key compromise handled as expiration | Dedicated runbook | Operations blocked and affected data assessed |

### 14.1. Operation and time checks

Cover:

- `PREPARED` performs no real business operations.
- `ACTIVE` allows only granted operations.
- `RETIRED` disallows new encryption while processing old data per policy.
- `DISABLED` is rejected within the committed effective window.
- Behavior at exact start and end boundary timestamps.
- Unrecognized states do not fall into an allow branch.
- Missing or unloadable metadata does not grant default permission.

Do not check state solely on a console. Use identities and call paths representative of real workloads.

### 14.2. Rotation and concurrency checks

Observe:

- In-flight requests while primary switches.
- Ciphertext and key reference always remain consistent.
- Nodes holding stale configuration caches.
- Migration jobs re-running after failure.
- Old versions not selected for new operations outside the defined window.
- No automatic fallback to material with an incompatible profile.

Do not attempt decryption with every key to mask envelope/version errors.

### 14.3. Recovery checks

Use synthetic data to confirm:

- Data backups together with required key dependencies.
- Recovery identities possess only procedure-defined permissions.
- Keys and context restored accurately.
- Data read back within published recovery objectives.
- Temporary copies managed after testing.
- Restores do not roll back safety states such as a nonce allocator.

A "backup success" message alone is insufficient evidence.

### 14.4. Destruction checks in an appropriate environment

Destruction scenarios must use properly scoped test resources without impacting keys protecting real data.

Evidence may include:

- Command accepted.
- Destruction-pending state.
- Recoverability during the allowed grace window, if applicable.
- Completion state.
- Operations no longer usable per mechanism.
- Audit metadata preserved without key material.
- In-scope copies properly handled.

Do not infer deletion timing for backups or all physical copies solely from one API state if the provider contract states otherwise.

### 14.5. Dependency failure checks

Cover key service unavailability, permission errors, region loss, unsynchronized new policy, and unavailable keys.

Results must ensure:

- Never write plaintext instead of ciphertext to proceed.
- Never use test keys or default keys.
- Never skip tag or signature verification.
- Bounded retries without unintended side effects.
- Errors sufficient for operational diagnosis without exposing secrets.

## 15. Operations and pitfalls to avoid

### 15.1. Useful metrics

- Keys/versions without an owner or purpose.
- Versions nearing the end of their creation window.
- Keys approaching usage budgets.
- Old keys still receiving new operations.
- Incomplete dependency migrations.
- Effective propagation time of disable or revoke.
- Decrypt/verify errors by version.
- Unverified backup/recovery paths.
- Pending or overdue destructions.
- Unusual expansion of administrative or usage permissions.

Do not turn dashboards into a material store. Metrics should rely on appropriately classified and aggregated metadata.

### 15.2. Common mistakes

- Treating an alias name as key material.
- Using one `enabled` state for all operations and timeframes.
- Enabling auto-rotation and assuming data has been re-encrypted.
- Separating keys by name while sharing material.
- Backing up every key without considering purpose.
- Deleting a key solely due to lack of recent requests.
- Promising instant revocation while caches keep operating.
- Protecting only raw keys while neglecting decrypt invocation permissions.
- Restoring data while forgetting key references or AAD.
- Destroying a key in KMS while overlooking imported/exported copies.
- Treating a suspected compromised key like a routinely retired key.
- Creating an unmanaged backup plaintext copy.

### 15.3. Changes requiring re-evaluation

- Adding a new workload or tenant.
- Changing cryptographic providers or modules.
- Enabling export or import.
- Adding regions or replicas.
- Changing key caching.
- Changing profile, key size, or nonce allocator.
- Changing retention and backup policies.
- Changing recovery or destruction permissions.
- Integrating a new archive data source.

The key lifecycle must evolve alongside the data lifecycle and architecture, rather than being a one-time task performed at application creation.

## 16. Key takeaways

The cryptographic key lifecycle encompasses far more than generation and rotation. It binds together material, versions, purposes, usage permissions, time windows, dependent data, and state transition evidence.

Designs must separate halting new creation from processing old data, distinguish rotation from rewrap/re-encryption, and maintain recoverability within necessary bounds. Key destruction is only considered complete when data and copy conditions have been resolved per policy.

Verifiable requirements must state who may do what, in which state, until when, and what evidence is observed. A key stored in a KMS still requires those decisions to become part of a sound security system.
