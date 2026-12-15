# Key backup

## 1. The goal is restoring valid key usage capability

Key backup is creating and protecting the information needed to recover key usage capability when active copies or the current environment are no longer available. It is not merely copying a file of key bytes elsewhere.

A backup has value when the system can restore the right key version, purpose, and permitted state within the required time. Simultaneously, anyone authorized solely to read the backup must not automatically gain permission to decrypt data or sign documents unauthorizedly.

Example in the learning platform: the database backup still holds all encrypted reports, yet the KEK used to unwrap DEKs is lost. Successfully restoring the database does not make reports readable. Conversely, if the backup holds raw keys beside ciphertexts under identical access rights, availability may be achieved while the original security objective is defeated.

NIST describes key recovery as retrieving keying material when needed for recovery. In system design, that procedure must bind to key management policies and usage permissions rather than serving as a bypass around production controls. [NIST: key recovery](https://csrc.nist.gov/glossary/term/key_recovery).

This lesson focuses on security requirements and verification evidence for key backup/restore. Illustrative timelines, identifiers, and profiles are not executed backup, import, or restore operations on real infrastructure.

## 2. Distinguish backup, replication, archive, and escrow

| Concept | Primary goal | Key considerations |
| --- | --- | --- |
| Backup | Recover from a protected copy or snapshot | May carry separate lag, versioning, and restore conditions |
| Replication | Maintain copies for availability/failover | Erroneous changes or admin actions may propagate via replication |
| Archive | Retain keys/info needed for historical data within locked retention | Does not imply the key is permitted for new data |
| Escrow | A model retaining recovery capability under defined authority | Introduces an additional party/process able to access or use keys |
| Export/import | Transfer key material or provider representations across boundaries | Does not automatically provide backup history, integrity, or restore rights |

A multi-node KMS cluster is not automatically a backup against accidental deletion or compromised admin accounts. Likewise, a backup is not automatically an instant failover mechanism. Designs must match the specific failures to survive.

Archiving may retain historical decryption rights while prohibiting new encryption/signing. Escrow requires defining who holds recovery authority, approval evidence, access conditions, and auditing. Never add escrow across all use cases without assessing the impact of a party holding recovery rights.

## 3. Which keys need backups and why?

There is no sensible rule requiring saving every piece of key material in the system. Needs depend on key type and data lifetime:

| Key/information type | Recovery need to assess | Risk of keeping copies |
| --- | --- | --- |
| DEKs protecting long-lived reports | Needed to read ciphertexts within data retention | Exposed DEKs compromise confidentiality of that data scope |
| KEKs protecting many DEKs | Needed to unwrap dependent wrapped keys | Exposed KEKs can impact a large dataset |
| Signing private key | May be needed to continue issuance per DR plan | Copies can create new signatures under the same identity |
| Verification public keys and trust metadata | Needed to check historical documents per policy | Integrity and issuer/purpose binding matter more than secrecy |
| MAC keys | May be needed to verify old messages or continue integrations | Anyone holding the key can also generate MACs |
| Ephemeral/session keys | Typically have no archive need like long-lived keys | Retaining them can defeat lifetime limits/forward secrecy |

If a signing key does not need restoration for continued signing, you can issue with a new key while retaining public keys and status needed for historical verification. Never retain private keys indefinitely merely because old certificates still need checking.

In envelope encryption, wrapped DEKs usually accompany ciphertexts. Yet a wrapped DEK does not solve losing the KEK or trust/configuration needed to unwrap. Backup inventories must follow data dependencies, not merely active key lists.

## 4. Threat model of the backup store

Backups must maintain confidentiality, integrity, availability, and provenance. Scenarios to analyze:

| Adversary capability/incident | Requirement to establish |
| --- | --- |
| Reads backup store | Obtains neither raw secret/private keys nor key usage rights solely from that read |
| Alters or swaps a backup | Authenticate format, manifest, and material via trusted mechanisms |
| Deletes or encrypts operational store | Maintain failure domains/recovery copies suited to selected incidents |
| Compromises a backup operator account | Does not automatically hold full rights to export, restore, activate, and use keys out of scope |
| Loses a region/device/provider endpoint | Restores to a compatible target within committed RTO |
| Grabs an old snapshot predating revocation | Does not resurrect active state of restricted/compromised keys |
| Exposes recovery credential or wrapping key | Plan to scope impact, rotate protection mechanisms, and handle related copies |

OWASP requires managing the full lifecycle, recovery capability, and protection of key material copies; backups must never become a place bypassing key usage policies. [OWASP: Key Management](https://cheatsheetseries.owasp.org/cheatsheets/Key_Management_Cheat_Sheet.html).

"Isolated" must attach to a concrete assumption. Two buckets in two locations where one identity holds full delete rights over both may not survive compromise of that identity. An offline copy lacking ready recovery credentials may also fail RTO.

## 5. Map the dependency graph from ciphertext to recovery root

For learning reports, a recovery chain may look like:

```text
Data snapshot containing encrypted reports
└── Envelope: ciphertext, nonce/tag, context, and wrapped DEK
    └── Referenced KEK version
        └── Provider backup/security domain or approved recovery mechanism
            └── Required recovery identity/credential and authority

Accompanying: key registry, crypto profile, format version,
tenant/purpose mappings, and authoritative restriction/revocation states.
```

If one link is missing, data may be unrecoverable even when other pieces have copies. Protection needs also differ across components: raw private keys need secrecy; public keys need authenticity; manifests need integrity and binding to the right backup.

### 5.1. Avoid circular dependencies lacking a recovery root

For instance, backup key A is encrypted with B, while the only copy of B is encrypted with A. Without an independent opening path, two intact files provide zero recoverability.

Identify where the recovery root resides: a provider/HSM mechanism, a separately protected key, or another designed and approved mechanism. Never resolve circular dependencies by putting a master password inside the restore script itself.

Recovery credentials also need owners, accessibility when the primary identity provider or production region is down, and controlled procedures. Restore docs saying merely "log in with your active account" can fail right when that identity system is unavailable.

### 5.2. Retain needed key versions, not just current aliases

An alias `current-report-key` may have shifted many times. Historical data can still reference different key versions. Backups holding only the current alias do not guarantee reading all data snapshots within retention.

Inventories must link data snapshots to the exact versions needed, including metadata/profiles and suitable restore targets. Before retiring or destroying a key version, reconcile dependent ciphertexts, wrapped DEKs, archives, and backups.

If a provider manages rotation internally under one key resource, understand that provider's exact semantics. Never infer from a resource name that every material version was included in an independent export/backup the way the application assumes.

## 6. RPO/RTO must cover both data and keys

Recovery Point Objective (RPO) defines acceptable data/state loss per committed target; Recovery Time Objective (RTO) defines target time to restore required capability. Both targets must incorporate cryptographic dependencies.

Suppose a data backup was taken after key `v4` started protecting new reports, yet the key backup goes only up to `v3`. Restoring the latest data snapshot leaves a set of unreadable ciphertexts. You cannot report database RPO while ignoring key coverage gaps.

### 6.1. Version coverage matters more than raw timestamps

A newer backup by timestamp is not guaranteed to hold the right key version if the backup partially failed or missed the right objects. Verify the version set required by the data snapshot is a subset of verified recovery capability.

Conversely, an older key backup may still contain sufficient key material for a data snapshot if no new version was created. Acceptance still depends on backup age, current state, and policy; never replace full coverage checks with a date comparison.

For use cases requiring recoverability before writing new data, key activation gates must confirm the recovery mechanism is ready. This could be a verified backup, provider durability/replication accepted under the threat model, or another approved design.

### 6.2. Measure RTO to usability, not import completion

Recovery time may include obtaining approvals, accessing recovery credentials, preparing targets, restoring/importing, reconciling state, and testing data. An API returning `restore complete` does not prove the application can read valid reports under authorization.

Concrete RTO/RPO targets must be locked down by data owners and operations based on business impact. No single "daily backup" schedule suffices for every key type and rate of data change.

## 7. Backup mechanisms must fit provider and boundary

### 7.1. Non-exportable does not mean skipping a recovery plan

A private key disallowing plaintext export may have provider-supported backup or replication within its boundary. Never try calling `getEncoded()` or altering policies to extract raw material solely because a checklist reads "must have a backup file."

For instance, AWS CloudHSM describes backing up users, keys, and policies within a cluster, with data encrypted before leaving the HSM. This is a provider-native backup model, not arbitrary plaintext export to applications. [AWS CloudHSM: cluster backups](https://docs.aws.amazon.com/cloudhsm/latest/userguide/backups.html).

### 7.2. Backup blobs are not automatically portable

Azure Key Vault describes backing up individual objects into encrypted blobs with restore conditions tied to the same subscription and Azure geography. Having a blob file therefore does not mean it can be restored across arbitrary accounts, regions, or providers. [Microsoft Learn: Key Vault backup and restore](https://learn.microsoft.com/en-us/azure/key-vault/general/backup).

If a project requires a failure domain beyond a provider format's limits, choose an architecture satisfying recovery before putting keys into service. Never promise cross-provider restore solely because an artifact downloaded cleanly.

### 7.3. Service resilience and key deletion are separate cases

AWS KMS offers resilience properties and multi-Region key options for appropriate availability strategies. Distinguish those properties from recovery after a key is deleted or source material disappears. [AWS KMS: resilience](https://docs.aws.amazon.com/kms/latest/developerguide/disaster-recovery-resiliency.html).

AWS KMS documentation states key deletion is irreversible and can make data undecryptable, with specific exceptions/conditions documented per key type. Never treat a database backup or saved key ID as a way to recover permanently deleted KMS keys. [AWS KMS: deleting keys](https://docs.aws.amazon.com/kms/latest/developerguide/deleting-keys.html).

These provider examples highlight limits to verify rather than recommending infrastructure changes. Real implementations must match the exact key type, origin, API, and restore capability in use.

## 8. Protecting backup/restore artifacts and permissions

### 8.1. Protecting confidentiality and integrity

Exportable key material must be protected via an approved wrapping/backup mechanism before leaving its allowed boundary. Authenticate both material and critical metadata such as version, owner, purpose, and format to detect tampering or swapping.

A checksum stored next to a file does not stop anyone able to alter both file and checksum. Manifests require appropriate integrity/authenticity mechanisms or reconciliation via an independent trusted source. Unauthenticated metadata must never dictate target, key URL, or restore scope.

Wrapped backups can also leak metadata. Tenant names, data types, or key inventory structures should be minimized and protected per policy—never assume non-ciphertext fields are automatically public.

### 8.2. Separate permissions by operation

Backup operators do not automatically need rights to use keys for decrypt/sign. Restore operators do not automatically need rights to activate keys for production. Recovery approvers do not necessarily get to read recovered plaintext.

For critical keys, apply dual control/quorum per risk. Where secret sharing or recovery shares are used, use an approved scheme and protect each share accordingly; never invent ad-hoc file splitting or XOR and call it a threshold scheme.

A quorum loses its intended value if one person or account can read all shares, reset all credentials, and self-approve. Evaluate both technical permissions and identity recovery paths.

### 8.3. Separate failure domains and deletion limits

Designs must specify which failures a copy must survive: device loss, region loss, ransomware, accidental deletion, or admin account takeover. Select write/delete rights, retention protection, and copies aligned to that threat model.

Never call a backup immutable merely because the UI lacks a delete button. Verify who can alter retention, purge, swap backup protection keys, or disable the entire recovery path.

Sensitive backups should not be copied endlessly for a false sense of security. Each copy creates another place requiring control and remediation if keys or credentials are compromised.

## 9. Java example: preflight coverage checks prior to restore

The Java 17 example below checks select conditions of an approved recovery plan against an authenticated manifest. It does not export/import raw keys or perform provider restores itself.

```java
import java.time.Instant;
import java.util.Objects;
import java.util.Set;

public final class KeyBackupPreflight {
    public record ApprovedPlan(
            String sourceEnvironment,
            String recoveryScope,
            String targetReference,
            Set<String> requiredKeyVersions,
            Set<String> allowedBackupFormats,
            Instant minimumBackupTime
    ) {
        public ApprovedPlan {
            Objects.requireNonNull(sourceEnvironment);
            Objects.requireNonNull(recoveryScope);
            Objects.requireNonNull(targetReference);
            requiredKeyVersions = Set.copyOf(requiredKeyVersions);
            allowedBackupFormats = Set.copyOf(allowedBackupFormats);
            Objects.requireNonNull(minimumBackupTime);
            if (requiredKeyVersions.isEmpty() || allowedBackupFormats.isEmpty()) {
                throw new IllegalArgumentException("Incomplete recovery plan");
            }
        }
    }

    // Construct only after the backup mechanism has authenticated the artifact/manifest.
    // Never deserialize this type directly from a request and treat it as trusted.
    public record VerifiedManifest(
            String backupId,
            String sourceEnvironment,
            String recoveryScope,
            String format,
            Instant createdAt,
            Set<String> keyVersions
    ) {
        public VerifiedManifest {
            Objects.requireNonNull(backupId);
            Objects.requireNonNull(sourceEnvironment);
            Objects.requireNonNull(recoveryScope);
            Objects.requireNonNull(format);
            Objects.requireNonNull(createdAt);
            keyVersions = Set.copyOf(keyVersions);
        }
    }

    public record RestoreSelection(
            String backupId,
            String targetReference,
            Set<String> selectedKeyVersions
    ) {
        public RestoreSelection {
            selectedKeyVersions = Set.copyOf(selectedKeyVersions);
        }
    }

    public static RestoreSelection inspect(
            ApprovedPlan plan,
            VerifiedManifest manifest
    ) {
        Objects.requireNonNull(plan);
        Objects.requireNonNull(manifest);

        if (!plan.sourceEnvironment().equals(manifest.sourceEnvironment())
                || !plan.recoveryScope().equals(manifest.recoveryScope())) {
            throw new IllegalArgumentException("Backup outside approved scope");
        }
        if (!plan.allowedBackupFormats().contains(manifest.format())) {
            throw new IllegalArgumentException("Unsupported backup format");
        }
        if (manifest.createdAt().isBefore(plan.minimumBackupTime())) {
            throw new IllegalArgumentException("Backup outside age policy");
        }
        if (!manifest.keyVersions().containsAll(plan.requiredKeyVersions())) {
            throw new IllegalArgumentException("Missing required key versions");
        }

        return new RestoreSelection(
                manifest.backupId(),
                plan.targetReference(),
                plan.requiredKeyVersions()
        );
    }

    private KeyBackupPreflight() {}
}
```

`requiredKeyVersions` must be derived from data snapshots and authoritative inventories—not a client-suggested list to bypass policy. `targetReference` and allowed formats likewise come from a compatibility- and permission-verified recovery plan, never untrusted metadata.

`minimumBackupTime` is a sample policy age constraint, independent of coverage. Never skip coverage checks merely because the timestamp is recent. Likewise, a manifest claiming a version exists does not prove restored provider material will match; post-restore verification gates are still needed.

`RestoreSelection` is not an activation decision. It returns only the versions requested by the plan. If a provider restores an entire bundle at once, adapters must keep extra versions in appropriately restricted states and permissions or use another plan—never auto-activate everything simply because the manifest included additional versions.

The type name `VerifiedManifest` does not provide cryptography by itself. Backup-reading implementations must authenticate the artifact/manifest before instantiating this descriptor, and orchestration layers must still verify actor authority, targets, revocation state, and conditions outside this snippet.

## 10. Restore procedures with explicit gates

A runbook must be concrete enough to execute during incidents without becoming a bypass tool. It can be broken into the following steps:

### 10.1. Identify incident and authority

Lock down the recovery objective: reading historical data, restoring workloads, or continuing signing. Identify data snapshots, required key versions, source/target, and authorized participants. Check approval/quorum or break-glass per key-type policy.

Never use one generic restore command for every incident. Device loss differs from suspected private key compromise; in the latter case, restoring and resuming new signing can perpetuate use of an untrusted identity.

### 10.2. Prepare a constrained recovery target

Targets must satisfy permitted boundaries, capabilities, trust, and networks. A regular test machine does not automatically gain production plaintext keys merely because an exercise is called a drill.

Staging should restrict usage rights until verification completes. If a provider lacks matching disabled/import states, compensating isolation layers and policies meeting the goal must be designed prior to operations.

### 10.3. Authenticate artifacts and dependencies

Verify format/version, authenticity/integrity, scope, timestamps, and coverage. Confirm wrapping/recovery roots, credentials/quorum, and required resources genuinely exist at the target.

Never read an arbitrary path or URL from a backup manifest to load out-of-policy keys. Backup locations and provider references must resolve within resources of the approved plan.

### 10.4. Restore and verify accurate material and bindings

After provider restore/import, reconcile logical key versions, owners, purposes, algorithms/capabilities, and ability to open prepared canary data. For non-exportable symmetric keys, verify via controlled decryption/authentication rather than extracting raw bytes to compare.

Physical provider handles at the target may differ from original references. Maintain authoritative mappings from logical versions to target resources per format/architecture; creating a new key with the old name cannot recover ciphertexts encrypted with old material.

Where context or envelopes bind key references, migration/remapping must preserve exact authentication contracts. Never edit metadata fields until decryption succeeds and call that a safe recovery workflow.

### 10.5. Reconcile current security state

Consult authoritative state sources for restricted, revoked, or compromised keys. Never use an old registry snapshot as justification to re-enable a key prohibited after the snapshot timestamp.

When current state cannot be determined, runbooks must define explicit behavior. It may be necessary to keep restored keys in an isolated zone allowing only approved investigation operations, rather than reverting to active to cut downtime.

### 10.6. Test the application before opening required permissions

Attempt reading canary data and a controlled set of records per tenant/purpose permissions. Verify tags/context, reader versions, observability, and error flows. Open permissions strictly to the locked-down goal: e.g., historical decryption, not default new encryption/signing.

Measure elapsed time until the application restores required capability and reconcile unrecoverable data against RPO. Record gaps and action owners; never report DR PASS solely because an import API returned success.

## 11. Restores must not roll back the key lifecycle

### 11.1. Historical keys do not revert to active for writes

A key version stopped from new encryption may still be needed to read archives. Restores must preserve that purpose restriction even if the backup recorded `active` at snapshot time.

For signing keys, verifying old documents typically requires only public keys and appropriate trust/status. Never bring old private keys back into new signing flows merely because they restored cleanly.

### 11.2. Account for nonce/counter state if encryption resumes

If a scheme allocates nonces from a counter or state prone to rollback, restoring a key alongside an old snapshot can repeat nonces under the same key on new writes. Preserve authoritative uniqueness sources or transition to a new key/profile per plan.

A successful decryption does not prove safety to resume encryption. Post-restore usage gates must verify exact permitted operations and scheme invariants.

### 11.3. Recovery after compromise has a different scope

Backups can assist accessing valid data inside a controlled investigation workflow, yet never make an exposed key secret again. Assess impacted data, artifacts, and backups, and execute re-keying/migration or trust updates per use case.

If a wrapping/recovery key was exposed, backups protected under that key also fall inside the assessment scope. Rotating active production keys does not re-protect old backup files sitting outside the system.

## 12. Retention and destroying backup copies by dependency

Retain backups long enough to satisfy data and recovery policies, without holding every secret indefinitely. Before deleting a key backup or destroying its protecting key, reconcile dependent data snapshots/archives and locked-down data retention authorities.

| Condition | Decision required |
| --- | --- |
| Historical data still must be read | Maintain appropriate recovery paths for needed versions |
| Key stopped new writes while old data persists | Retain restricted read capability; do not blindly delete all copies |
| A backup was superseded | Verify coverage, retention, and restorability of the replacement before cleanup |
| Signing private key has no retention goal | Separate public verification retention from private material destruction policy |
| Recovery/wrapping key compromised | Scope affected backups and plan protection replacement |
| Policy retention period expires | Destroy exact scope, including in-scope replicas/shares/caches and matching evidence |

Key deletion/cryptographic erasure must consider backups, archives, escrow, and material in other boundaries. If any copy can still open the data, do not announce that deleting an active resource made all ciphertexts unreadable.

Conversely, never delete production keys to "test backups" without proper procedures and authority. Recovery drills must be isolated and designed to avoid data loss or creating unmanaged plaintext copies.

## 13. Auditing and observing recovery processes

A backup/restore event must link operation ID, actor/workload, backup reference, logical key version, source/target, approval reference, and gate outcomes. Never log raw keys, recovery shares, passwords, or unredacted provider responses.

States should be distinguished: backup artifact created, integrity verified, copy transferred, provider restore completed, application checks passed, and usage permissions opened. An ambiguous `SUCCESS` label easily hides the gap between saving a file and restoring service.

Monitor overdue backups, missing coverage, expiring credentials, denied operations, failed restores, and keys lacking recent drill results. Metrics use controlled groups/profiles/states—never place key material or full sensitive metadata into labels.

Audits and runbooks also need accessibility when production is down. If the sole approval evidence sits inside the lost system itself, workflows may fail RTO or create pressure to bypass controls during incidents.

## 14. Verifiable security requirements set

| ID | Sample requirement | Acceptance evidence |
| --- | --- | --- |
| SR-KB-01 | Each key type has a backup/archive/no-retention decision with purpose and owner | Inventory by purpose and data lifetime |
| SR-KB-02 | Each recoverable data snapshot has required key version coverage and dependencies | Reconciliation of snapshot–envelope–key–recovery root |
| SR-KB-03 | Backups protect material confidentiality and authenticate metadata/artifacts per approved format | Inspection of wrapping/integrity mechanisms plus tampering/swap cases |
| SR-KB-04 | RPO/RTO incorporate keys, credentials, registry, targets, and application checks | Drill reports with timelines and data scope |
| SR-KB-05 | Boundaries and restore capabilities match provider; no out-of-policy plaintext export to make backups | Capability/origin/format readback and rejected export cases |
| SR-KB-06 | Backup, restore, activate, and key usage have permissions/authorities separated by risk | IAM/quorum matrix and cases showing one operator cannot complete all steps alone |
| SR-KB-07 | Recovery roots have no unbreakable circular dependencies; credentials/quorum available in failure scenarios | Dependency graph and controlled bootstrap path tests |
| SR-KB-08 | Restores never auto-activate restricted, revoked, or compromised keys | Stale snapshot cases reconciled against current state |
| SR-KB-09 | Post-restore opens only approved operations and preserves nonce/counter invariants if new writes resume | Historical decrypt-only and post-restore resumed encryption cases |
| SR-KB-10 | Copies survive selected failure domains; delete/retention rights verified | Region/identity loss drills or corresponding scenarios |
| SR-KB-11 | Retries/partial restores track state and reconcile; never report application readiness solely from API success | Timeout, partial import, and registry/provider readback cases |
| SR-KB-12 | Backup/restore tested periodically and after impactful changes per project plan | Drill schedule/evidence, owners, and remediation actions |
| SR-KB-13 | Backups/keys destroyed only after checking dependencies and retention in exact scope | Reconciliation records, approvals, and result readbacks |
| SR-KB-14 | Audits sufficiently link operations and gates without containing material/recovery secrets | Log, middleware capture, and audit access control checks |

Specific backup frequencies, drill cadences, and RPO/RTO targets must be set by the project. Requirements above must add concrete metrics or gates rather than leaving "periodically" or "fast recovery" as sole criteria.

For keys without recovery goals, SR-KB-01 may specify no backup alongside a valid key-replacement strategy. Never create out-of-boundary copies merely so every inventory row has a backup file.

## 15. Verification evidence design

This section describes how to verify a product implementation; it does not assert the tests below were executed in this lesson.

### 15.1. Test case matrix

| Case | Scenario | Expectation |
| --- | --- | --- |
| B1 | Data snapshot needs v3/v4, backup holds only v3 | Preflight or coverage gate rejects; does not report full restore |
| B2 | Timestamp-recent backup missing one key version | Timestamp never masks coverage failure |
| B3 | Alter artifact or manifest, swap owner/purpose | Detected before accepting scope/material for use |
| B4 | Operator holds backup read rights only | Gains no unwrap/decrypt/sign or activation rights |
| B5 | Restore to incompatible or out-of-plan target | Rejected; never exports material to another boundary to bypass |
| B6 | Grab snapshot predating a key compromise | Does not restore active state from snapshot |
| B7 | Restore historical key solely to read old data | Decrypts per permissions; new encryption/signing stays restricted per policy |
| B8 | Lose one recovery credential/share or locked-down region | Behavior and RTO match design; never silently skips quorum |
| B9 | Provider timeout or partial restore | Clear pending/failed state and clean reconciliation; never reports app ready |
| B10 | Restore key alongside stale counter snapshot then prepare write | Gate prevents nonce reuse or follows approved new key/state plan |
| B11 | Attempt destroying a key backup with dependent ciphertexts | Blocked per dependency/retention policy |
| B12 | Restore with complete dependencies and valid policy | Application reads canary data under permissions; RPO/RTO measured |

### 15.2. Canaries must test both context and permissions

Use non-sensitive canary data protected with the drill environment's exact profile, context, and versions. Verify recovered content, integrity tags, tenant/purpose, and logical key version selection paths.

One lone canary does not represent all key versions or formats. Sample according to required coverage and supplement with full dependency inventory reconciliation. Include negative permission cases: unauthorized identities still cannot read data post-restore.

### 15.3. Never equate file existence with recoverability

A successful backup upload proves only that the artifact was written per store response. Test integrity, compatibility, bootstrap credentials, and usability at the planned target.

A provider blob unreadable outside its boundary may be intended behavior. Test cases must restore using supported APIs/targets—never conclude a backup is corrupt because a file cannot be decrypted on a laptop.

### 15.4. Inspect failures and post-failure state

After a timeout, inspect which resources the provider created, which keys remain pending, which policies attached, and whether unintended permissions opened. Retries must follow locked-down operation/reconcile rules rather than re-importing repeatedly and overwriting mappings until succeeding.

If a check fails, keep keys/material in a state suitable for investigation and authorized cleanup. There is no blanket rule "on error delete all target keys," because a resource may already be in use or belong to another operation.

### 15.5. Measure human and control-plane execution capability

Drills must verify designated personnel can retrieve runbooks, complete approvals/quorum, access credentials, and operate targets within scope. Having files and APIs while lacking authorized personnel within the RTO window remains a recovery design gap.

Post-drill, document missing dependencies, step timings, unrecoverable data, and action owners. Never merely screenshot a "restore succeeded" message and close the entire requirement.

## 16. Assumptions to discard

**"Since the database is backed up, keys are backed up too."** Ciphertexts, wrapped DEKs, KEKs, and registries may live in different systems on different schedules. Reconcile dependencies.

**"Replication protects against all accidental deletions."** Replication aids availability yet does not isolate against admin rights or erroneous modification events.

**"Non-exportable keys need no DR plan."** Valid provider- and threat-model-aligned recovery/failover mechanisms are needed; never solve via out-of-policy raw export.

**"Having an encrypted blob file means it restores anywhere."** Formats may bind to providers, accounts, regions/geographies, boundaries, or security domains.

**"Restoring a snapshot puts all keys back to active."** Reconcile against current security state and enable only approved operations.

**"Creating a new key with the same name opens old data."** Names/references do not replace material. Logical version mappings and context must be preserved accurately.

**"Keeping more copies is always safer."** Every copy adds recovery privileges and protection obligations; select targeted copy counts, failure domains, and retention.

**"Destroying an active key removes all ability to read ciphertexts."** Backups, archives, wrapped material, and other boundaries may retain recovery paths.

## 17. Practice exercise

A platform stores reports encrypted via envelope encryption. The latest data snapshot uses KEK `v5`, yet the key backup schedule has not confirmed `v5`. An old registry snapshot still lists a compromised signing key as active. The current DR plan merely instructs downloading backup files to an admin workstation and attempting import.

Design a replacement workflow:

1. Build the dependency graph for data snapshots, wrapped DEKs, KEKs, registry, and recovery credentials.
2. Lock down coverage alongside RPO/RTO, specifying gates before using new key versions where policy requires.
3. Select restore targets and mechanisms matching boundaries/providers, without assuming raw material export.
4. Design current-state reconciliation so the compromised signing key is not re-enabled.
5. Separate backup, restore, activate, and usage rights; describe appropriate approvals/quorum.
6. Write three acceptance cases proving data reads cleanly under permissions, missing keys are caught, and partial failures produce no false success state.

Results must prove not merely that a copy exists, but that cryptographic capability recovers for the right data, inside the right boundary, and under proper authority. Key backup delivers value when recovery paths work during incidents while preserving all required security limits.
