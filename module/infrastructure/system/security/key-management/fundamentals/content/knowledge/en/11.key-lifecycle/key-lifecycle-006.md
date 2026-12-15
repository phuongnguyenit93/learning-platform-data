# Destroyed state

## 1. What is the Destroyed state?

**Destroyed state** is the state of a cryptographic key or **key version** indicating that **key material within the management scope has been destroyed**, and can no longer be used to execute corresponding cryptographic operations inside that protected boundary. In a typical key lifecycle, this is the terminal state and **cannot be reversed by re-enabling the key**.

For example, a system stores invoices encrypted with AES-GCM. Each invoice's DEK is wrapped with KEK `invoice-kek:v3` in KMS. If v3's material is destroyed before every DEK that still needs to be read is migrated to a new KEK, stored data may **no longer be decryptable**. Conversely, if a copy of KEK v3 was exported or stolen, destroying the KMS copy does not make that external copy vanish.

**Destroyed does not mean every copy of key material everywhere has been erased.** This term must always be paired with a **confirmed scope**: a key version in KMS, an HSM slot, a copy on a device, or the entire governed key set and copies.

This lesson belongs to the **Key lifecycle** chapter of module `SECURITY_KEY_MANAGEMENT_FUNDAMENTALS`. The Destroyed state is the endpoint of a cycle **create → provision → protect/store → use → rotate → retire/revoke → destroy**, connecting symmetric cryptography, asymmetric cryptography, digital signatures, KMS/HSM, envelope encryption, IAM, and auditing.

After this lesson, you can:

- Distinguish **destroy, disable, retire, revoke, schedule deletion**, and deleting metadata.
- Explain the consequences of destroying a **DEK, KEK, private signing key, HMAC secret, and private decapsulation key**.
- State the preconditions required for **cryptographic erasure / crypto-shredding** to genuinely take effect.
- Inventory live data, wrapped DEKs, backups, snapshots, DR, archives, and key copies prior to an irreversible operation.
- Design **approvals, waiting windows, IAM permissions, provider verification, and audit trails**.
- Apply checklists and a Java 17 example to block key destruction requests targeting the wrong scope or while dependencies remain.

## 2. Comparing Destroyed with other states

Many terms look similar yet differ markedly in **recoverability** and **impact on key material**.

| State | Does key material still exist? | Permitted for use? | Can it return to active operation? |
| --- | --- | --- | --- |
| **Created / Prepared** | Yes | Not yet or restricted | Can be activated |
| **Active / Enabled** | Yes | Yes, per IAM and key policy | Currently active |
| **Disabled / Suspended** | Usually yes | No, under current policy | Can be re-enabled if authorized |
| **Retired / Deactivated** | Usually yes | May allow decrypt/verify for old data only | Depends on policy |
| **Revoked / Distrusted** | May or may not | No longer *trusted* or usable within revocation scope | Not synonymous with erasing key material |
| **Pending deletion** | Provider-dependent, usually still inside management boundary | Usually restricted or unusable | Can be canceled before completion if supported |
| **Destroyed** | Material inside the **destruction scope** is no longer usable | **No** | Cannot re-enable the destroyed material itself |
| **Deleted alias/record** | **Unknown** | Depends on actual key | Deleting a name/metadata does not prove secret destruction |

Some services permit **destroying individual key versions**, whereas others delete the entire key resource. State names and transitions **are not uniform across KMS/HSMs**; always read the API/contract of the deployed platform.

### 2.1. Key ID, alias, version, and key material

- **Key ID:** logical resource identifier.
- **Alias:** name that can point to a key or version and can be repointed.
- **Key version:** generation of cryptographic material, e.g., `v3`; historical ciphertexts may still depend on it.
- **Key material:** secret bytes or cryptographic state enabling decrypt, unwrap, sign, decapsulate, or MAC generation.

Deleting `alias/customer-data-current` does not make the underlying key versions disappear. Conversely, keeping names, logs, and metadata for `v3` for auditing does not mean usable `v3` material still exists.

**Do not use a `NotFound` or `PermissionDenied` response as sole proof of Destroyed.** Errors can result from IAM permissions, networking, disabled state, or a wrong resource reference.

### 2.2. Illustrative state machine

```mermaid
stateDiagram-v2
    [*] --> Created
    Created --> Active: Create and approve
    Active --> Retired: Shift new usage to another version
    Active --> Disabled: Temporarily block
    Disabled --> Active: Enable with approval
    Retired --> PendingDeletion: Preflight and destruction approval
    Disabled --> PendingDeletion: Decision to destroy
    PendingDeletion --> Disabled: Cancel while still permitted
    PendingDeletion --> Destroyed: Complete material destruction
    Destroyed --> [*]
```

This is an **academic policy model**. Waiting windows, cancellation capability, and target return states depend on the provider; some systems have no `PendingDeletion` state. There is no `Destroyed → Active` transition for the **exact material that was destroyed**.

## 3. What does "Destroy" mean at the cryptographic material level?

### 3.1. Destruction scope in KMS/HSM

KMS/HSM platforms may offer key-version deletion, key-object deletion, permanent invalidation of imported material, or **zeroization** within a published protection boundary. Physical execution may involve internal encrypted storage, service-managed replicas, or hardware devices.

Upon receiving a success response, answer:

1. Did the API destroy a **version** or the **entire key**?
2. Was the material **generated inside the service** or **imported** externally?
3. Are there exports/copies or replicas outside the service boundary?
4. Are service replicas, regions, clusters, or DR zones covered by the commitment?
5. Is destruction **completed** or merely **scheduled**?
6. Are there event logs, an operation ID, and authoritative state to prove it?

A provider may confirm **material inside the service** has been destroyed; that evidence **is insufficient** to claim all prior copies in applications, backups, or partners were destroyed too.

### 3.2. Deleting a file does not guarantee key material destruction

Deleting `signing-private.pem` normally only removes the directory entry. Material can persist in snapshots, backups, filesystem journals, un-overwritten storage blocks, wear-leveled SSDs, temp files, or exported copies.

Apply **media sanitization** and secret management per hardware/OS policy. Do not claim a single file overwrite on an SSD or cloud block storage guarantees unrecoverability.

Prefer **non-exportable private keys**, centralized governance, minimal caching, and controlled backups from the outset; avoiding creating secret copies is easier than proving deletion of every copy later.

### 3.3. Zeroization in Java memory

Clearing data from a `byte[]` with `Arrays.fill(...)` can reduce secret lifetime in an application-managed array, yet Java/JVM and libraries can hold copies in `String`, JIT/GC, native memory, providers, thread stacks, or crash dumps.

**A single `Arrays.fill(secret, (byte) 0)` call is not proof of system-wide Destroyed state.** It is merely an exposure-reduction measure. For sensitive keys, use KMS/HSM, minimize process memory lifetime, limit logging/debugging, and protect memory dumps.

## 4. Cryptographic erasure (crypto-shredding)

**Cryptographic erasure** is a method of rendering encrypted data **infeasibly decryptable** by destroying the necessary key material, instead of having to overwrite every ciphertext on every disk.

Example: a random DEK encrypts a data batch with AEAD; if the DEK and **all DEK recovery paths** are properly destroyed, ciphertexts may physically remain while no valid decryption means with that secret exists.

```mermaid
flowchart LR
    P["Plaintext"] --> E["AEAD encrypt with DEK"]
    D["Secret DEK"] --> E
    E --> C["Ciphertext may reside on storage/backup"]
    D --> X["Destroy DEK + copies per scope"]
    X --> U["No DEK left to decrypt"]
    C --> U
```

### 4.1. Preconditions for crypto-erasure to work

1. **Data is genuinely encrypted** with an approved algorithm and mode, with appropriate integrity protection.
2. **Keys have strong enough entropy**, not derivable from timestamps, identifiers, or weak passwords.
3. **No additional DEK/KEK/wrapped-key path exists** that can recover the secret from another version.
4. **All key copies** are identified: application caches, HSM replicas, backups, exports, offline media, secret managers, and partners.
5. **No plaintext copies remain elsewhere**: logs, search indexes, analytics, exports, object copies, thumbnails, or temp files.
6. **Destruction procedure completed** within the trusted scope, not just flipping a state label.
7. The action aligns with **retention, legal hold, and preservation obligations**; the system has evidence of scope and outcome.

**Destroying a key cannot recall plaintext previously copied by another party.** If an adversary already obtained the key, DEK, or plaintext data, later crypto-erasure does not take away copies they hold.

### 4.2. Limits of claiming "data deleted"

- Ciphertexts and metadata may remain on disk; crypto-erasure **is not physical overwrite**.
- A decrypted snapshot or plaintext CSV export may still exist.
- If the system misused AES-GCM nonces severely or used low-entropy keys, destroying the official key copy does not restore lost security guarantees.
- If the key was exported, copies must be handled or destruction claims scoped accurately.

**Do not describe cryptographic erasure as "erased everywhere" without verifying the entire system and applicable policies.**

## 5. How does destroying a DEK differ from destroying a KEK?

In **envelope encryption**:

- **DEK (Data Encryption Key)** directly encrypts/decrypts data.
- **KEK (Key Encryption Key)** wraps/unwraps DEKs, typically managed by KMS/HSM.

```mermaid
flowchart TB
    K["KEK version v3"] --> W1["Wrapped DEK A"]
    K --> W2["Wrapped DEK B"]
    K --> W3["Wrapped DEK C"]
    W1 --> C1["Ciphertext A"]
    W2 --> C2["Ciphertext B"]
    W3 --> C3["Ciphertext C"]
```

| Operation | Consequence |
| --- | --- |
| Destroy DEK A and all copies | Data under DEK A becomes unreadable if no other valid recovery path exists. |
| Destroy KEK v3 when A/B/C are only wrapped by v3 | May lose ability to open **all three DEKs**, widening impact scope. |
| Rotate KEK, use v4 for new writes only | Old wrapped DEKs may still depend on v3. |
| Rewrap DEKs from v3 to v4 | Changes DEK protection layer; usually avoids re-encrypting data ciphertexts. |
| Re-encrypt data with a new DEK | Changes the direct encryption key and ciphertexts/tags; needed on DEK compromise or policy requirement. |

### 5.1. Rewrapping the live database may not suffice to destroy

Suppose the live database has migrated 100% of DEKs to KEK v4, yet last month's snapshot still holds wrapped DEKs under v3. If that snapshot must be restored, destroying v3 **can make the backup unusable**.

Conversely, if the goal is **intentional crypto-erasure**, a backup still holding recoverable DEKs can **defeat the deletion goal**. Thus, inventory must include backups, retention, and recovery key rings—not just scanning live data.

### 5.2. When a KEK was previously compromised

If an attacker obtained the KEK and old wrapped DEKs, they can decrypt collected data within the scheme's scope. **Rewrapping under a new KEK and destroying the old KEK in KMS does not erase the stolen KEK copy.** You must evaluate affected data scope, exposure timeframe, re-encryption with new DEKs, access permissions, and incident notification.

## 6. Destroyed state by key type

| Material type | Impact of destroy | What may still need to be kept |
| --- | --- | --- |
| **Symmetric DEK** | Can no longer decrypt data if no copies/other paths remain. | Ciphertexts, nonces, tags are just stored data; cannot recover DEK alone. |
| **Symmetric KEK** | Cannot unwrap DEKs wrapped exclusively by that KEK. | Metadata, audits, and data already rewrapped to another key. |
| **HMAC/MAC secret** | Cannot create or verify MACs with the old secret once gone. | Historical records, though not independently verifiable via a public key. |
| **Private signing key** | Cannot create new signatures with the destroyed material. | **Public verification key, certificates, historical signatures, trusted timestamps.** |
| **Private KEM decapsulation key** | Cannot decapsulate encapsulations requiring the old private key. | Public encapsulations may remain but cannot recover shared secret alone. |
| **Asymmetric decryption private key** | Cannot decrypt ciphertexts sent to the corresponding public key. | Public key cannot substitute for the lost private key. |
| **Password pepper** | Password verifiers depending on the pepper may stop working. | Salts/hashes and metadata, though migration/reset may be required. |
| **Root/master key** | Can affect an entire tree of child keys and multiple applications. | Verification evidence, hierarchy diagrams, controlled recovery plans. |

### 6.1. Digital signatures: destroying the private key does not invalidate old signatures

With Ed25519, ECDSA, or RSA-PSS, the **private key** creates signatures, while the **public key** verifies them. Destroying the private key does not make `Verify(publicKey, message, signature)` automatically return false for existing valid signatures.

For long-lived documents, retain the public key and potentially X.509 certificates, CRL/OCSP, trusted timestamps, and signing workflow evidence per standards. **Do not eliminate historical verification capability merely because the signing private key was destroyed.**

If the signing private key was copied before destruction, adversaries can still forge signatures; **revocation/trust policy** must be handled rather than just deleting the key in HSM.

### 6.2. JWT/JWS and token revocation

Destroying a JWT-issuing private key stops legitimate issuers from signing more tokens with that key. However, resource servers may still **trust the old public key** from JWKS and accept unexpired signed tokens.

If tokens must be revoked, handle **JWKS/`kid`, verifier caches, issuer, expiration, denylists/introspection, or session revocation** per protocol. Destroying the private key **does not automatically revoke** tokens still accepted by verifiers.

### 6.3. HMAC differs from digital signatures

HMAC uses a **shared secret** for both tag creation and verification. There is no independent public verification key, so after completely destroying an HMAC secret, historical MAC verification can no longer be performed. Clearly define retention and alternative evidence before destroying.

### 6.4. KEM and key establishment

A **private decapsulation key** may be required for historical ciphertexts/encapsulations. Destroying the key prematurely can render shared secrets unrecoverable. With static-key KEMs, subsequent private key compromise can also affect recorded data; destroying the primary copy does not recall stolen copies.

## 7. Dependency inventory before destroy

A key version may still be used in many places beyond the live database:

```mermaid
flowchart TD
    K["Key/version slated for destroy"] --> A["Live database and object storage"]
    K --> B["Snapshots, backups, DR"]
    K --> C["Archives and offline storage"]
    K --> D["Wrapped DEKs and child keys"]
    K --> E["Jobs, queues, retries"]
    K --> F["Regions, tenants, partners"]
    K --> G["Exports, caches, secret copies"]
    K --> H["Public signature evidence and retention"]
```

### 7.1. Inventory questions to answer

1. Which records/files are encrypted or wrapped by this **exact key version**?
2. Which backups/snapshots still require that version on restore?
3. Are scheduled jobs, retry messages, queues, archives, or cold data still dependent?
4. Do other applications/tenants/regions/clusters share the key object or copies?
5. Are there plaintext DEKs/caches or exported copies of key material outside KMS/HSM?
6. Do external partners hold the old public key or old ciphertexts?
7. Are there **retention, legal hold, investigation**, or historical signature verification obligations?
8. Does envelope metadata carry sufficient key ID/version to identify dependent data accurately?
9. Which **root/master key hierarchy** did the key belong to, and how are remaining child keys protected?
10. Do surviving copies prevent achieving a crypto-erasure objective?

### 7.2. Illustrative dependency graph

```text
KEK v3
 ├── wrapped DEK A
 │    ├── live invoice database
 │    └── backup 2026-10
 ├── wrapped DEK B
 │    └── cold archive 2025
 └── wrapped DEK C
      ├── queued export
      └── disaster-recovery replica
```

Even if the live invoice database has completely moved to v4, **backups, cold archives, and queues** may still require v3. Never conclude a key has no dependencies simply because recent `Encrypt` call counts are zero.

### 7.3. Backup recovery must be tested

A backup full of ciphertexts without **a path to decryption keys** can be useless. Before destroying a key:

- Select snapshots/backups that policy requires keeping.
- Restore ciphertexts, wrapped DEKs, and metadata/algorithms.
- Use the key ring/version that **will remain after destruction**.
- Unwrap DEKs, AEAD decrypt, and verify tags/AAD.
- Reconcile record counts and business integrity.
- Store restore evidence, approvers, and outcomes.

**A successful restore test on live data does not substitute for a restore test from backups that must be kept.**

## 8. Safe workflow to transition to Destroyed

A controlled workflow should proceed through **proposal → evaluation → approval → waiting period → destruction completion → verification → evidence storage**.

```mermaid
flowchart TD
    A["Request destroy for exact key/version"] --> B["Identify owner, purpose, and environment"]
    B --> C["Inventory live data, backups, exports"]
    C --> D{"Dependencies to retain remain?"}
    D -- Yes --> M["Migrate/rewrap/re-encrypt and restore-test"]
    M --> C
    D -- No --> E["Check retention/legal hold"]
    E --> F{"Permitted to destroy?"}
    F -- No --> X["Stop and record reason"]
    F -- Yes --> G["Dual approval + IAM"]
    G --> H["Disable or schedule deletion"]
    H --> I["Waiting window, monitor usage"]
    I --> J{"New dependencies found?"}
    J -- Yes --> Y["Cancel if still possible; investigate"]
    J -- No --> K["Provider completes destruction"]
    K --> L["Re-read authoritative state + audit"]
```

### 8.1. Identify the exact resource and target

Minimum request details should record:

- **Exact Resource ID and version**, not just the current alias.
- Environment, region, tenant, owner, key type, and purpose.
- Destruction reason: end of retention, crypto-erasure, decommission, or incident remediation.
- Documentation describing **blast radius** and remaining dependencies.
- Evidence that data to be retained is rewrapped/re-encrypted or no longer permitted to be kept.
- Approvals from data owner, security owner, backup/DR, and compliance where applicable.

### 8.2. Separation of responsibilities

| Role | Duties |
| --- | --- |
| **Data/service owner** | Confirm data retention/read obligations and impact scope. |
| **Key administrator** | Identify exact key/version; execute KMS operations per permissions and policy. |
| **Security owner** | Assess risk, compromise, and separation-of-duties conditions. |
| **Backup/DR owner** | Verify restores and backups still depending on the key. |
| **Compliance/legal** | Assess retention or legal holds when applicable. |
| **Auditor** | Track approvals, change tickets, events, and post-verification evidence. |

A single individual **should not** both decide unilaterally and hold full permission to delete critical production material. Apply **dual control/four-eyes**, MFA, temporary elevated permissions, and risk-appropriate auditing.

### 8.3. Pending deletion and cancellation capability

Some KMS platforms have a **waiting window** to catch operational errors; during this period, the key may be disabled from serving requests. **Cancellation** is only feasible if the provider supports it and destruction **has not yet completed**.

Do not assume every provider uses the same waiting days or transitions. Verify:

- Whether the schedule-deletion API targets a **key object** or a **key version**.
- State immediately after scheduling.
- Who can cancel and the final deadline.
- Handling of DR regions, replicas, and imported material.
- How to read the **final state** and confirmation events.

### 8.4. Execution and confirmation

Once the waiting window finishes, collect results from an **authoritative API/procedure**; do not declare success just because an HTTP request returned `202 Accepted` or the UI stopped listing the key.

An accurate conclusion should read like:

> KMS confirmed key version v3 was destroyed within the service scope at time T; external exports/copies outside KMS were inventoried per record E.

Do not write "all data and all key copies are gone" without evidence matching that scope.

## 9. When must destruction be blocked?

**Do not proceed** whenever any unaddressed risk remains:

- Live ciphertexts or wrapped DEKs still depend on the key/version.
- Backups, snapshots, DR, or offline archives **still need to restore** using that key.
- Missing retention, legal hold, or data-owner clearance.
- Migrations just ran without verification and restore tests.
- Unclear whether the key belongs to production, staging, or which tenant.
- Signs the key is still being used for encrypt/unwrap/decrypt.
- Unknown whether copies exist outside KMS/HSM or destruction scope is unbounded.
- Missing proper IAM separation and approvals.
- Public key/certificate is needed to verify long-term documents and the procedure would delete that evidence too.
- The goal is only to **block new usage**, not permanently delete material.

If you only need to stop new writes, choose **retire** or **disable** per policy, allowing the old version to keep decrypting valid data until migration/retention finishes.

### 9.1. Separating new encryption from historical decryption permissions

```text
new-encryption-key-version: v5
versions-allowed-for-historical-decryption: [v2, v3, v4, v5]
versions-approved-for-destruction: []
```

This is a **conceptual policy example**, not an official KMS schema. Key v4 may no longer be used for new records yet remain the only key able to read backups containing old wrapped DEKs.

## 10. Java 17 example: preflight before destruction

The following Java code **does not delete keys**; rather, it illustrates checking preconditions before calling a destructive KMS API. Developers must learn to **fail closed** if approvals are insufficient, dependencies remain, or restore tests have not run.

```java
import java.time.Instant;
import java.util.ArrayList;
import java.util.List;
import java.util.Set;

public final class DestroyedStatePreflightDemo {

    enum State {
        ACTIVE, DISABLED, RETIRED,
        PENDING_DESTRUCTION, DESTROYED
    }

    record KeyVersion(
        String resourceId,
        String version,
        State state
    ) {}

    record Dependency(
        String location,
        boolean stillNeedsKey
    ) {}

    record Request(
        String exactResourceId,
        String exactVersion,
        String changeTicket,
        Set<String> approvedActors,
        boolean retentionCleared,
        boolean backupRestorePassed,
        Instant requestedAt
    ) {}

    record Result(boolean eligible, List<String> blockers) {}

    static Result preflight(
        KeyVersion key, Request request, List<Dependency> deps
    ) {
        if (key == null || request == null || deps == null) {
            return new Result(false, List.of("Missing input"));
        }

        List<String> problems = new ArrayList<>();

        if (!java.util.Objects.equals(
                    key.resourceId(), request.exactResourceId())
                || !java.util.Objects.equals(
                    key.version(), request.exactVersion())) {
            problems.add("Wrong resource/version");
        }

        if (key.state() != State.RETIRED
                && key.state() != State.DISABLED) {
            problems.add("Key must be retired/disabled first");
        }

        if (request.changeTicket() == null
                || request.changeTicket().isBlank()) {
            problems.add("No change ticket");
        }

        if (request.approvedActors() == null
                || request.approvedActors().size() < 2) {
            problems.add("Need independent approvals");
        }

        if (!request.retentionCleared()) {
            problems.add("Retention/legal hold unresolved");
        }

        if (!request.backupRestorePassed()) {
            problems.add("Restore test missing or failed");
        }

        long remaining = deps.stream()
                .filter(Dependency::stillNeedsKey)
                .count();
        if (remaining > 0) {
            problems.add(
                remaining + " unresolved dependencies"
            );
        }

        return new Result(
            problems.isEmpty(), List.copyOf(problems)
        );
    }

    public static void main(String[] args) {
        KeyVersion v3 = new KeyVersion(
            "invoice-kek/prod", "v3", State.RETIRED
        );

        Request request = new Request(
            "invoice-kek/prod",
            "v3",
            "CHG-2026-1148",
            Set.of("security-owner", "data-owner"),
            true,
            false, // Backup restore has not been verified yet.
            Instant.now()
        );

        List<Dependency> dependencies = List.of(
            new Dependency("live-db migrated", false),
            new Dependency("backup-2026-10", true)
        );

        Result result = preflight(v3, request, dependencies);
        System.out.println("Eligible: " + result.eligible());
        result.blockers().forEach(System.out::println);

        // Eligible: false
        // Restore test missing or failed
        // 1 unresolved dependencies
        // No real destroy API is called in this example.
    }
}
```

### 10.1. Meaning and limitations of the example

The request is rejected because **a backup still depends on it** and **the restore test failed/is missing**, even though the live database was migrated. This aligns with preserving data recoverability before destroying a key.

The example **is insufficient for production** because:

- Booleans `retentionCleared` and `backupRestorePassed` must come from trusted records/evidence, **never trusting user requests**.
- A `Set` of approvers merely counts IDs without proving permissions, identity, or independence.
- The inventory must be **complete and up to date**, not client-declared.
- A **TOCTOU race** can occur: a new DEK depending on v3 may be created after preflight yet before destruction. New usage must be frozen and re-checked close to the final operation.
- Scheduling deletion and confirming destruction are provider-specific APIs; you cannot just mutate a Java enum state.
- All destructive actions must be protected by IAM, dual control, and auditing at the key management layer.

## 11. Pseudocode for KMS operations

```text
requestDestroy(exactResourceId, exactVersion, changeTicket):
    authenticateOperator()
    authorizeDestructiveKeyOperation()
    verifyDualApprovalBoundToExactTargetAndTicket()

    freezeNewCryptoUse(exactResourceId, exactVersion)
    inventory = loadTrustedDependencyInventory()
    requireNoUnresolvedRequiredData(inventory)
    requireRetentionAndLegalHoldClearance()
    requireRestoreEvidenceForRetainedBackups()

    response = kms.scheduleDestruction(
        exactResourceId, exactVersion, approvedWaitingPeriod
    )
    audit(response.operationId, changeTicket, inventory.snapshotId)

    monitorScheduledOperation()
    finalState = kms.describeAuthoritativeState(
        exactResourceId, exactVersion
    )
    requireConfirmedMaterialDestruction(finalState)
    recordAttestationWithScopeAndTime()
```

**This is pseudocode for learning decision structure**, not standard API calls you can copy into any cloud KMS. One platform may delete the whole key resource while another destroys individual versions. Some support scheduling and canceling while others do not. Behavior for imported keys, replicas, and exports must be checked against the relevant service contract.

## 12. Destroyed state when handling key compromise

### 12.1. If only API permissions were hijacked

The private key may remain **non-exportable** in the HSM while an attacker controls a service account permitted to call `Sign` or `Decrypt`. The attacker can exploit the system's **cryptographic capability** without exporting the key.

Priorities are typically:

1. Isolate the identity/credentials, revoke grants, and block abuse immediately.
2. Preserve request logs, key usage, audit trails, approvals, and timestamps.
3. Determine signs of whether private material was actually copied.
4. Rotate, revoke trust, disable, or destroy per policy after scoping impact.
5. Restore safe operations and review validity of signatures/transactions during the suspected window.

**Do not permanently destroy a key protecting required retention data just to stop one account**, if less destructive permission isolation measures exist and a full decision has not been made.

### 12.2. If key material was copied

If an adversary holds a copy of the KEK or private signing key:

- Destroying the managed KMS copy **does not erase** the stolen copy.
- Rotating/rewrapping **does not recall** plaintext or DEKs previously copied by the adversary.
- Destroying a private signing key **does not make already-forged signatures mathematically invalid**.
- Assess affected data, re-encrypt where appropriate, update trust/revocation, check all verification systems, and fulfill notification obligations.

### 12.3. Do not lose forensic evidence

Do not delete logs and evidence merely to "clean up after an incident." Destruction actions must coordinate with **forensics, retention, and legal holds**. Public keys, certificates, key IDs, operation logs, timestamps, and approval records may need to be retained, **without necessarily keeping a usable private key**.

## 13. Auditing and verifying destruction

A `destroyed=true` flag in an application database **is not enough**. Evidence from authoritative layers is required.

| Evidence | Meaning |
| --- | --- |
| Resource ID, exact version, environment | Proves the exact target material for destruction was identified. |
| Owner, purpose, reason, change ticket | Explains the objective and accountable party. |
| Retention/legal-hold clearance | Confirms business/regulatory eligibility. |
| Dependency inventory and migration results | Proves risk of data loss was reviewed. |
| Backup/DR restore tests | Proves data that must be retained remains recoverable post-destruction. |
| IAM/approvals/dual control | Proves the operation was authorized. |
| KMS/HSM operation ID + audit | Proves the destructive command was processed. |
| Authoritative final state + timestamp | Confirms material within scope is destroyed. |
| External copies/replicas assessment | Bounds accurately the verified extent of destruction. |

Sample academic audit record:

```yaml
event: key.material.destroyed
resource_id: invoice-kek/prod
key_version: v3
environment: production
timestamp: "2026-11-28T03:00:00Z"
request_id: CHG-2026-1148
approval_refs:
  - security-approval
  - data-owner-approval
dependency_inventory_ref: inventory-1148
restore_test_ref: dr-restore-1148
provider_operation_ref: kms-operation-1148
result: provider-confirmed
scope: managed-key-version
```

The `scope` field matters: `managed-key-version` confirms **the KMS version**, without asserting that every external export, cache, or copy has been destroyed.

### 13.1. Failed Decrypt does not prove Destroyed

A failing `Decrypt` test can stem from `Disabled`, `PermissionDenied`, `NotFound`, network failure, or `Destroyed`. Verification must combine:

1. Describing state via an **authoritative management API**.
2. Operation/audit events confirming destruction **completed**, not merely scheduled.
3. Checking supported usage paths per policy.
4. Evidence and scope bounds for providers, replicas, and exports.

Do not rely on a decryption error as sole proof or create unnecessary secret key copies just to "test destruction."

## 14. Case study: destroying an old KEK after rotation

### 14.1. Context

System `invoice-archive-prod` encrypts invoices with AES-GCM. Each invoice has a random DEK wrapped by a KEK in KMS.

```text
invoice record:
  ciphertext
  nonce
  authentication_tag
  encrypted_dek
  kek_id = invoice-archive/prod
  kek_version = v3
```

Operations switched new records to KEK v4 and wants to destroy v3 to reduce retained old keys.

Inventory findings:

- **Live DB:** 100% of wrapped DEKs have been rewrapped to v4.
- **Last month's backup:** still contains wrapped DEKs openable only with v3.
- **Offline DR:** restore has not been verified against the new key ring.
- **KMS usage:** a few v3 Unwrap calls occurred during a recovery drill.

### 14.2. Correct decision

**Not yet eligible to destroy v3.** Successful live migration is only one condition; backups and DR still depend on it.

Remediation steps:

1. Rewrap/migrate backups if formats and policies permit, then test restore capability.
2. Keep v3 strictly for legacy decrypt/unwrap on old archives under narrow IAM scope.
3. Wait until v3 backup retention ends and confirm no recovery need remains.
4. Reconcile all systems using the old key version, including rarely run jobs and archives.
5. Once eligible, approve scheduled destruction, monitor the waiting window, verify final state, and archive audit records.

### 14.3. What if v3 was a compromised key?

When KEK v3 is compromised, evaluate whether the attacker already obtained wrapped DEKs/ciphertexts or plaintext DEKs. **Destroying KMS v3 does not make exposed data secret again.** Response may require re-encrypting with new DEKs, rotation, investigation, and notification—not just cleaning up the old key version.

## 15. Common misconceptions

| Misconception | Truth to remember |
| --- | --- |
| "Disabled means Destroyed." | Disabled usually preserves material and can be re-enabled. |
| "Deleting an alias deletes the key." | An alias is metadata/a pointer, not key material. |
| "Once rotated to v4, v3 can be deleted immediately." | Ciphertexts/backups may still depend on v3. |
| "Destroying a KEK affects only one record." | A single KEK can protect many DEKs and huge numbers of records. |
| "Once the key is destroyed, plaintext in logs/backups vanishes automatically." | Plaintext and out-of-scope key copies do not vanish on their own. |
| "Destroying a key after compromise restores confidentiality." | Stolen copies retain matching decryption capability. |
| "KMS Decrypt error = material destroyed." | Can be caused by IAM, disablement, or service failures. |
| "Crypto-erasure physically erases ciphertexts." | Ciphertexts usually remain, lacking the key to read them. |
| "AES-256 means deleting the key is always secure enough." | Still requires entropy, proper nonces, copy control, and sound cryptographic design. |
| "Destroying a signing private key invalidates old signatures." | Public keys can still verify historical signatures. |
| "HMAC has a public key so keeping the old secret isn't needed." | HMAC has no independent public verification key. |
| "Backups only hold ciphertexts so they don't need checking." | Older KEK/DEK versions may be required on restore. |
| "`Arrays.fill` on one array wipes the secret from the JVM." | Runtime/providers may hold other copies. |
| "Destroyed can be rolled back like Disabled." | Truly destroyed material cannot be turned back on. |
| "A single state flag suffices for auditing." | Approvals, inventory, provider operations, and scope are required. |

## 16. Safety testing matrix

| Group | Test | Expected result |
| --- | --- | --- |
| Targeting | Ticket targets wrong key/version | Blocked prior to destructive operation. |
| Environment | Staging request points to production | Denied. |
| Active key | Key actively writing new data, dependencies remain | Scheduling disallowed. |
| Authorization | Missing independent approval | Denied. |
| Inventory | Dependent live ciphertexts remain | Blocked. |
| Backup | Backups still need v3 to restore | Clear block/migration/retention handling. |
| Legal hold | Missing clearance | No destruction. |
| Migration | Rewrap finished on live and retained backups | Eligible for final approval review. |
| Race | New DEK uses v3 after inventory | Block new use, revalidate. |
| Pending | Waiting for provider completion | Monitor state and alert. |
| Cancel | Dependency discovered before deadline | Cancel schedule if API supports and investigate. |
| Post-check | Provider confirms Destroyed | Full audit, do not treat IAM errors as proof. |
| External export | Unmanaged copies exist | Do not claim comprehensive crypto-erasure. |
| Signing key | Private key destroyed, historical signed records remain | Preserve needed public verification evidence. |
| Compromise | Adversary obtained KEK or DEK | Incident response does not conclude secrecy restored. |
| Cross-region | DR replica shows differing state | Assess and confirm scope per region. |
| Recovery | Restore after destroying old key | Data required to be retained remains recoverable with remaining keys. |

## 17. Checklist before transitioning a key to Destroyed

1. **Purpose:** is permanent deletion truly required, or is retire/disable/revoke sufficient?
2. **Target:** are key resource, version, algorithm, owner, environment, region, and tenant exact?
3. **Key type:** what distinct consequences apply to DEK/KEK/HMAC/private signing/KEM/root keys?
4. **Dependencies:** inventoried live ciphertexts, wrapped DEKs, archives, backups, DR, queues, consumers, and external copies?
5. **Retention:** handled retention obligations, legal holds, and historical signature evidence?
6. **Migration:** rewrapped/re-encrypted the right scope and verified counts/AEAD tags/AAD?
7. **Restore:** successfully restored retained backups using only keys that will survive?
8. **Copies:** any exported/cached/replicated key material outside KMS/HSM not yet inventoried?
9. **IAM:** do destroy, cancel, and schedule permissions enforce least privilege, MFA, and dual control?
10. **Waiting window:** does the provider support schedule/cancel, what is the deadline, and is usage monitored during the wait?
11. **Compromise:** confusing destroying a managed key with recalling stolen copies?
12. **Trust:** for signing keys, preserved public keys, certificates/timestamps, and proper revocation status?
13. **Provider contract:** does the API destroy a key version or the whole resource; how are replicas/imported material handled?
14. **Audit:** recorded approvals, dependency inventory, restore evidence, operation ID, and authoritative final state?
15. **Runbook:** if the wrong key is targeted or data exposed, are recovery, blast-radius containment, and notification obligations defined?
16. **Reporting:** is the Destroyed scope conclusion written **strictly for what was verified**, without overclaiming about all copies?

**Key takeaway:** **Destroyed state means key material within the managed scope has been destroyed**, not merely disabled, revoked, or alias-deleted. It can terminate a key lifecycle or implement **cryptographic erasure**, yet is safe only after assessing **data dependencies, DEKs/KEKs, backups, secret copies, retention obligations, IAM, and audit evidence**. Destroying a key copy in KMS/HSM does not automatically erase previously decrypted data or leaked key copies; therefore, destruction scope and incident procedures must always be defined precisely.
