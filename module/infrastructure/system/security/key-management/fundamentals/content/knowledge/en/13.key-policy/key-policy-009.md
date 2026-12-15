# Backup policy – Cryptographic key backup and recovery policies

**Backup policy** in cryptographic key management is the set of rules determining **which keys require recoverability, which data and metadata must be protected, who may back up or restore, via what mechanisms, where, for how long, when backups are tested, and when copies must be deleted**. The goal is never simply making extra copies: an unprotected key backup can expose every ciphertext or signature across the system.

In the **Key policy** chapter of the **SECURITY_KEY_MANAGEMENT_FUNDAMENTALS** module, backup policy must span the full key lifecycle: **generation, provisioning, storage, usage, rotation, revocation, and destruction**. It connects AES/DEKs, KEKs, asymmetric signing keys, HMAC, KMS/HSM, envelope encryption, access control, **Disaster Recovery (DR)**, and auditing.

> **Key principle:** **Not every key should be backed up as raw key material.** Some keys must recover solely through official KMS/HSM mechanisms; ephemeral session keys must be destroyed once sessions end; losing certain secrets can make protected data permanently unrecoverable. Safe backups must be designed around **key purpose, provider capabilities, and real data dependencies**.

## 1. Which risks does a backup policy address?

Suppose Billing Service uses AES-GCM to encrypt invoice data with a **DEK (Data Encryption Key)**, and each DEK is wrapped under a **KEK (Key Encryption Key)** in KMS. Losing the DEK or losing the ability to unwrap it leaves ciphertexts intact yet **undecryptable**. Conversely, if a backup holding a plaintext KEK is stolen, an attacker can unwrap many DEKs and read the data.

A key backup policy must address all of these together:

1. **Key or metadata loss:** accidental deletion, hardware failure, region outage, operator mistakes.
2. **Service disruption:** KMS/HSM/PKI unavailability, region failover failures, workload recovery errors.
3. **Ransomware and sabotage:** attackers wiping both active keys and backups residing in the same privilege domain.
4. **Backup exposure:** an exported private key, KEK, or MAC key copy becoming a shortcut bypassing KMS/HSM controls.
5. **Version mismatch on restore:** new data depends on a newly minted key version missing from older backups.
6. **Resurrecting revoked keys:** a DR environment restores an old truststore/policy and re-enables signing, decrypting, or verifying with a compromised key.
7. **Incomplete destruction:** secrets lingering inside backups after the system claims to have crypto-shredded data.

**Availability** and **confidentiality** can conflict: more copies aid recovery yet create more exposure points. Backup policy balances them via **key classification, copy protection, and restore drills**.

## 2. Distinguishing what needs to be backed up

"Key backup" can refer to very different artifacts. Record precisely **what is backed up** and **how it recovers**.

| Artifact | Needs backup? | Protection and notes |
| --- | --- | --- |
| **Secret key material** | Depends on key type and approved export/recovery options. | Back up only via approved KMS/HSM mechanisms, key wrapping, or escrow; avoid plaintext. |
| **Public keys/certificates** | Yes, to maintain trust and historical verification. | Need not stay secret like private keys, yet **origin, integrity, and revocation status** must be protected. |
| **Key ID, version, alias, and ownership** | Yes, usually essential. | Must accurately link ciphertexts or signatures to the right key version. |
| **IAM policies/key usage/approvals** | Yes, as governed configuration and history. | Restores must never re-open previously revoked permissions. |
| **Wrapped DEKs, ciphertexts, nonces/tags/AAD** | Yes, per data protection policy. | Missing any required piece can render data unreadable. |
| **Backup manifests and dependency graphs** | Yes, to map which backups need which keys. | Tamper-protect and avoid circular recovery dependencies. |
| **Audit logs/destruction evidence** | Yes, per retention and compliance. | Integrity-protect; never include plaintext secrets. |
| **Session traffic keys/ephemeral ECDH secrets** | Normally **no**. | Should stay short-lived; backing up widens exposure and can weaken forward secrecy. |

A **database snapshot** full of ciphertexts is not a recoverable backup if decryption keys and **key versions** become inaccessible. Conversely, backing up KEKs without wrapped DEKs, contexts, or encrypted data leaves DR incomplete.

### 2.1. Key backup, key replication, and redundancy

- **Backup:** a protected copy capable of restoring a required state, usually isolated from operational mistakes.
- **Replication:** copying/syncing across nodes/regions for availability; errors or deletions may propagate to replicas.
- **High availability (HA):** the system continues serving operations when a component fails.
- **Escrow/recovery material:** material or mechanisms retained for policy-governed recovery, typically under stricter access controls than daily operations.

**HA or replication alone does not equal an independent backup.** For instance, if key deletion replicates across regions, multi-region keys alone do not guarantee recoverability. Inspect the **capabilities, limits, retention windows, and deletion semantics** of each KMS/HSM.

## 3. Classifying keys to decide backup treatment

| Group | Example | Recommended purpose-based policy |
| --- | --- | --- |
| **Storage KEK/master key** | KMS key for WRAP/UNWRAP DEKs. | Require **provider-supported DR**, dependency inventories, and ciphertext recoverability; strictly minimize raw export. |
| **Symmetric DEK** | AES-256-GCM encrypting files, tables, records. | Preserve **wrapped DEK** and decryption metadata alongside data; keep raw DEKs in RAM only when needed. |
| **Long-term decryption private key** | RSA-OAEP or private key for long-lived data. | Needs a recovery plan because key loss can permanently lock out historical data. |
| **Digital signing private key** | Ed25519/ECDSA/RSA-PSS for releases and events. | Balance availability vs. forgery risk; choose HSM-protected backup or fresh key-pair issuance per historical/legal needs. |
| **TLS/mTLS identity key** | Private key bound to workload certificate. | Many systems prefer **reissuing key pairs/certificates** rather than exporting private keys; ensure trust update workflows. |
| **HMAC/KMAC key** | MAC for webhooks or internal services. | To verify older tags, retain versions safely for the allowed window; partition by tenant and purpose. |
| **PSK/recovery secret** | Pre-shared secret or recovery material. | Very tight permissions, clear retention/versions, recoverable or re-issuable per protocol. |
| **Ephemeral/session secret** | ECDHE private keys, TLS traffic keys. | Never back up unless an evaluated special design requires it; wipe when lifecycle ends. |
| **Password hashing pepper** | Auxiliary secret in password verification. | Needs dedicated availability and rotation plan; losing pepper can break verification of dependent records. |

**Never assume "non-exportable" keys cannot be protected against outages.** Some HSMs support **internal backup/restore** via vendor-designed mechanisms keeping secrets inside a secure domain; some cloud KMS services offer availability/recovery invisible to apps. Still, **never infer restore capability without verifying docs and testing configs**.

Likewise, **BYOK (Bring Your Own Key)** or imported key material can carry different backup/restore rules than KMS-generated keys. Know **who holds the original, whether a source copy must be retained, and whether deleted imported material can be re-imported**.

## 4. Minimum components of a backup policy

An actionable policy defines **who does what, to which keys, and what evidence proves recoverability**.

| Clause group | Questions to answer |
| --- | --- |
| **Scope** | Which accounts, regions, environments, tenants, key families, and secret types are covered? |
| **Owner** | Who is accountable, who approves, and who may execute restores? |
| **Classification** | Which keys require recovery; which must never be exported/backed up? |
| **Custody/backup method** | Provider-managed recovery, HSM secure backup, or approved wrapped-key escrow? |
| **Key versions** | How are versions still needed for decrypt/verify retained, not just the current alias? |
| **Dependencies** | Which ciphertexts/DEKs, backups, archives, consumers, and truststores depend on the key? |
| **Protection** | Copy encryption, recovery-KEK protection, integrity, isolation, immutability, and access control? |
| **RPO/RTO** | Max tolerable loss of metadata/key versions; target recovery time? |
| **Frequency/triggers** | Scheduled backups or triggered on Create/Import/Rotate/PolicyChange? |
| **Retention/deletion** | How long kept, when all copies are revoked/destroyed, legal exceptions? |
| **Testing** | How often are real restores tested and who signs off results? |
| **Incident response** | If a backup or key leaks, how are copies isolated, revoked, and replaced? |
| **Auditing** | Who exported, backed up, viewed metadata, restored, changed policy, and destroyed? |

Concrete targets depend on **data criticality, compliance policies, provider capabilities, and empirical testing**; one RPO/RTO cannot fit every key type.

### 4.1. YAML policy template example

This is a **business illustration template**, not runnable config for a KMS/HSM:

~~~yaml
policyId: "key-backup-policy/billing-prod/v1"
scope:
  owner: "billing-security"
  environment: "production"
  keyFamilies: ["billing-kek", "billing-identity"]
  tenantBoundary: "billing"
rules:
  preserveDecryptDependencies: true
  preserveMaterialVersionsUntilSafeRetirement: true
  forbidPlaintextKeyExport: true
  requireIndependentRecoveryTrustDomain: true
  requireRestoreDrill: true
recovery:
  method: "PROVIDER_SUPPORTED_RECOVERY"
  backupLocationRef: "approved-dr-location"
  protectorRef: "independent-recovery-domain"
  rpoTarget: "policy-defined-and-tested"
  rtoTarget: "policy-defined-and-tested"
authorization:
  requestedByRole: "recovery-operator"
  approvedByRole: "security-approver"
  requireSeparationOfDuties: true
retention:
  rule: "until-dependencies-and-retention-verified"
  deletionRequiresApproval: true
audit:
  enabled: true
  immutableEvidenceRef: "approved-audit-store"
~~~

Labels like **PROVIDER_SUPPORTED_RECOVERY** and **independent-recovery-domain** state requirements. Real implementation must verify that the **provider supports that path, actual permissions are restricted, and restores have succeeded in testing**. `forbidPlaintextKeyExport` in YAML does not prevent secret export if IAM/HSM policies still allow it.

## 5. Backup architecture: preserving recoverability without leaking keys

An architecture can separate **normal runtime services** from the **recovery control domain**.

~~~mermaid
flowchart TD
    APP["Billing Service"] --> DB["Ciphertext + nonce/tag + wrapped DEK"]
    APP --> KMS["KMS/HSM: KEK and unwrap permissions"]
    DB --> DATA_BACKUP["Versioned data backups"]
    KMS --> RECOVERY["Provider-supported recovery mechanism"]
    INVENTORY["Key inventory: owner/version/dependencies"] --> META_BACKUP["Protected metadata & audit backups"]
    DATA_BACKUP --> DR["Isolated DR environment"]
    RECOVERY --> DR
    META_BACKUP --> DR
    POLICY["Approvals, IAM, multi-party controls"] --> DR
    DR --> VERIFY["Reconcile keys/versions/trust and test decrypt"]
~~~

**Data backups and key recovery must be designed together.** Storing ciphertexts in another region gives no availability if every protecting key sits in the same lost failure domain with no valid recovery path.

### 5.1. Securing backups

- **Confidentiality:** back up key material only via appropriate **wrapping/secure backup** mechanisms; never generate plaintext key dumps.
- **Integrity/authenticity:** protect metadata and backup manifests with suitable authentication such as digital signatures, MACs, or AEAD per protocol; bare checksums do not prove issuer authenticity.
- **Isolation:** store backups in an **independent admin account/domain or separate device/region** per threat model so one stolen credential cannot wipe both production and backups.
- **Immutability:** keep copies tamper- and delete-resistant for required windows, with governed exceptions for secret lifecycles and mandatory deletion.
- **Access control:** separate **Backup, Restore, Export/Import, Destroy, and Approve** permissions; audit sensitive actions.
- **Least exposure:** keep backup files out of repositories, CI artifacts, emails, tickets, and dev environments.
- **Key separation:** keys protecting backups need distinct scopes and custodians by design.

**An encrypted backup is only as secure as the key protecting it and the access controls guarding that key.** Using a weak passphrase stored beside the backup file creates no useful security boundary.

### 5.2. Circular recovery dependencies (bootstrap problem)

Suppose an organization uses **KEK A** to encrypt backups of **KEK A** itself, leaving no other way to obtain A once the primary KMS is lost. The backup exists yet cannot be opened.

~~~text
Backup KEK A --encrypted with--> KEK A
          ^                        |
          +------------------------+
                 Circular dependency
~~~

Design a **recovery root** or provider-native mechanism with an **independent trust domain and reachability** separate from the component that could fail. This could be an HSM backup domain, provider-supported KMS recovery resource, or an approved escrow scheme.

**Never improvise key escrow by splitting a secret string into plaintext slices.** When policy mandates **m-of-n recovery/quorum**, use standardized, product-supported threshold/secret sharing or multi-party authorization schemes, and test recovery when one participant or device is unavailable.

## 6. RPO, RTO, and key versions

**RPO (Recovery Point Objective)** defines tolerable state loss on recovery; **RTO (Recovery Time Objective)** is the target time to restore function. For key management, also measure **accurate recovery of every active key version** protecting stored data.

Example: at 10:00 the system backs up metadata; at 10:05 it creates **KEK v5** or **DEK v27** and encrypts new records; at 10:08 an incident destroys unbacked-up state. If backups only hold v4/v26, data encrypted after 10:05 may be unreadable even if the database restores cleanly.

Thus, for keys that represent **irreplaceable data dependencies**, policy may mandate:

1. Generating keys in systems with **appropriate recovery durability**.
2. **Persisting metadata/key version/backup references durably** before letting keys protect non-recreatable data.
3. Verifying the recovery mechanism is tested and policy-compliant.
4. Only then marking the version **ACTIVE** for target workloads.
5. Aligning data snapshots and key-version snapshots to a **consistent recovery point**.

Never assume "daily backups" yield an acceptable **RPO** for every key. Losing a newly minted DEK can forfeit every record encrypted under it.

### 6.1. RTO must measure the full dependency chain

Recovery time is not just when KMS starts answering APIs. Real DR may require:

- Restoring accounts/roles/permissions and secure networking.
- Restoring **metadata, wrapped DEKs, ciphertexts, and matching versions**.
- Activating KMS/HSM or provider-supported recovery flows.
- Approving access and re-issuing workload identities.
- Reconciling **revoked/retired/compromised** states before opening traffic.
- Running authorized decrypt/verify checks on test samples and resuming apps.

**RTO must include human approval latency** if escrow/quorum requires multiple participants. Never strip out security approvals just to hit a paper RTO metric.

## 7. Backup policy and DEK/KEK relationships in envelope encryption

In **envelope encryption**, **DEKs** encrypt data and **KEKs** protect DEKs. Recovery plans must manage both keys and versions.

~~~mermaid
flowchart LR
    K1["KEK v1: predecessor"] --> K2["KEK v2: current"]
    K1 --> W1["Wrapped DEK A under v1"]
    K2 --> W2["Wrapped DEK B under v2"]
    W1 --> D1["Ciphertext/backup A"]
    W2 --> D2["Ciphertext/backup B"]
    I["Inventory: key version mapping"] --> W1
    I --> W2
~~~

**Arrows from KEK to wrapped DEKs denote protection relationships**, whereas v1 -> v2 denotes predecessor/version progression. Never conflate these two when deciding retirement or destruction.

### 7.1. When rotating a KEK

- **KEK rotation:** use the new KEK for new wrap operations.
- **Rewrap DEK:** update the DEK's wrapper under the new KEK if needed, without necessarily changing DEK or ciphertext.
- **Dual-read/multi-version recovery:** during transitions, keep unwrap access on old KEKs for unmigrated records/backups.
- **Reconciliation:** inventory must locate all wrapped DEKs, snapshots, archives, and backups still referencing old versions.
- **Retire/destroy:** destroy the old KEK only once all dependencies and retention are settled, or an approved decision accepts losing readability.

Some KMS platforms manage backing material versions automatically under one key ID, sparing applications from specifying versions on decrypt. Backup policy must still document **what the vendor guarantees and which key deletions permanently break recovery**.

### 7.2. When a DEK or KEK is compromised

**Rotating the KEK does not make old data safe if the DEK leaked.** Rewrapping the same DEK under a new KEK only changes the outer lock; data exposed under that DEK must be scoped and potentially **re-encrypted under a new DEK**.

If a **KEK leaked**, investigate which DEKs could have been unwrapped, which backups were accessible, and which actors held access. Recovery must include **compromise scoping**, not merely switching to a fresh key ID.

### 7.3. Intentional crypto-shredding

**Crypto-shredding** renders encrypted data practically undecryptable by destroying essential key material. Backup policy must align with this goal:

- Identify **exactly which DEKs/KEKs must become unrecoverable**.
- Inventory **all key copies, escrow, provider backups, HSM replicas, and recovery secrets** within control.
- Account for **exported DEKs, plaintext data copies, and re-encrypted copies** if any exist.
- Verify retention rules, legal holds, and when backup copies can be purged.
- Retain **destruction evidence** without keeping secret copies capable of reconstructing the key.

**Never declare crypto-shredding complete while backups remain that can reconstruct the destroyed key.** If a platform cannot selectively destroy individual material versions, document that limit and scope encryption boundaries accordingly from day one.

## 8. Digital signing keys, certificates, and historical verification

Backing up signing private keys carries different trade-offs than decryption private keys:

- For **decryption private keys**, losing the key can make historical ciphertexts permanently unreadable.
- For **signing private keys**, verifying old signatures normally needs only the **trusted public key/certificate**, not the private key.
- Backing up private signing keys **multiplies places capable of forging valid signatures**, raising forgery risk.
- Sensitive signing workflows may mandate HSM-protected backups/escrow; others may prefer **issuing a fresh key pair** over backing up the private key.

**Keeping signing private keys does not equal keeping historical proof.** Systems may need to preserve **public keys, certificates, chains, revocation statuses, manifests, trusted timestamps, and issuance logs**. Depending on protocol/law, verifiers evaluate trust state as of signing time rather than solely today.

### 8.1. Never blindly restore revoked keys

A pre-incident backup might contain private key S1 and an IAM policy allowing **SIGN**. After S1 was suspected compromised, the organization switched to S2 and revoked S1. If DR restores the old snapshot, **S1 must never regain Sign permissions automatically**.

Restore procedures must reconcile **latest revocation state, trusted signer registries, certificates, and incident records** from authoritative sources, and **fail closed** on sensitive operations until verified.

**Backup integrity does not guarantee current validity of old policies.** An intact pre-revocation snapshot still holds forbidden permissions.

## 9. Secure restore procedures

A **restore drill** proves far more than a "backup successful" alert. Practice restoring inside controlled boundaries following approved procedures.

### 9.1. Recommended steps

1. **Trigger DR event:** classify the outage/incident, define recovery scope, and confirm approvers.
2. **Lock risky paths:** isolate the DR environment; never auto-enable SIGN/DECRYPT/UNWRAP for unverified workloads.
3. **Verify backups:** check origin, signatures/MACs/AEAD or integrity mechanisms, and version manifests per standard.
4. **Select recovery point:** match data snapshots with **key/material versions**, wrapped DEKs, ciphertexts, certificates, and policy states.
5. **Restore trust/custody:** run provider-native restores or approved HSM/escrow workflows without exporting raw secrets to operator workstations.
6. **Restore config under control:** IAM/key usage, owners, tenant mappings, truststores; re-apply latest revocation states.
7. **Cryptographic verification:** on approved sample/test data, verify decrypt/unwrap, signatures/certificates, exact key IDs, and encryption contexts.
8. **Security policy checks:** confirm zero compromised keys are active, no banned signers/algorithms are trusted, and no cross-tenant permissions opened.
9. **Cut over traffic per approval:** start apps/consumers only after evidence passes, never just because an API reports `ACTIVE`.
10. **Audit and post-incident review:** record actors, backup IDs, outcomes, timings, RPO/RTO variance, and remediation items.

**A restore test proves only what was actually tested.** Recovering one sample DEK does not prove every backup or tenant decrypts; test representative samples across **key families, versions, providers, data ages, and failure domains**.

### 9.2. Testing failure cases

| Test case | Expected safe outcome |
| --- | --- |
| Backup with tampered manifest | Reject, audit, refuse to restore key material. |
| Missing predecessor KEK still needed by retained data | Report recovery BLOCKER for affected data; never declare DR PASS. |
| Old IAM policy permits a revoked app | Keep that permission disabled after restore. |
| Restorer lacks required approval/quorum | Deny operation without disclosing secrets. |
| Loss of entire production region | Tested recovery path exists outside failure domain per policy. |
| One backup copy deleted or ransomware-altered | Locate intact valid copy or clearly report unrecoverability. |
| Compromised signing key exists inside old snapshot | Never allow new signing under that key; enforce updated trust policy. |
| New key version used right before outage | Detect and reconcile exact version or log RPO breach. |
| Secret slated for crypto-shredding | Unrecoverable from any managed copy once destruction completes. |

## 10. Java 17: evaluating metadata against backup policy

The Java example below simulates a **policy gate** checking backup metadata and recovery evidence. It **calls no export/import APIs and holds no key material**. It demonstrates how systems can catch gaps before declaring a key family "DR ready."

Assumptions: evidence records come from previously authenticated authoritative systems. In reality, fields like `restoreTestPassed` must originate from **verified restore drill results**, never a caller-supplied boolean.

~~~java
import java.time.Instant;
import java.time.temporal.ChronoUnit;
import java.util.HashMap;
import java.util.List;
import java.util.Map;

public class KeyBackupPolicyDemo {
    enum Kind { KEK, DEK, SIGNING, EPHEMERAL }
    enum Method { PROVIDER_RECOVERY, HSM_SECURE_BACKUP,
                  APPROVED_WRAPPED_ESCROW, NONE }

    record KeyRef(String family, String version) {}

    record KeyAsset(
            KeyRef ref,
            Kind kind,
            boolean exportable,
            boolean hasHistoricalDependencies,
            Method recoveryMethod,
            String recoveryProtectorId,
            boolean providerSupportsRestore) {}

    record BackupEvidence(
            KeyRef ref,
            Instant verifiedAt,
            Instant lastRestoreTestAt,
            boolean integrityVerified,
            boolean isolatedCopy,
            boolean restoreTestPassed) {}

    static List<String> evaluate(
            KeyAsset key, BackupEvidence evidence, Instant now) {
        java.util.ArrayList<String> problems = new java.util.ArrayList<>();

        if (key.kind() == Kind.EPHEMERAL) {
            if (key.recoveryMethod() != Method.NONE) {
                problems.add("EPHEMERAL_MUST_NOT_BE_BACKED_UP");
            }
            return problems;
        }

        if (!key.exportable()
                && key.recoveryMethod() == Method.APPROVED_WRAPPED_ESCROW) {
            problems.add("NON_EXPORTABLE_KEY_CANNOT_BE_EXPORTED");
        }

        if (key.recoveryMethod() == Method.PROVIDER_RECOVERY
                && !key.providerSupportsRestore()) {
            problems.add("PROVIDER_RESTORE_NOT_SUPPORTED");
        }

        if (key.recoveryMethod() != Method.NONE
                && key.ref().family().equals(key.recoveryProtectorId())) {
            problems.add("CIRCULAR_RECOVERY_DEPENDENCY");
        }

        // Only keys with historical/recovery needs require backup evidence
        // in this illustrative policy.
        if (!key.hasHistoricalDependencies()) {
            return problems;
        }
        if (key.recoveryMethod() == Method.NONE) {
            problems.add("NO_RECOVERY_METHOD_FOR_DEPENDENCIES");
            return problems;
        }
        if (evidence == null || !key.ref().equals(evidence.ref())) {
            problems.add("MISSING_VERSION_MATCHED_EVIDENCE");
            return problems;
        }
        if (!evidence.integrityVerified() || !evidence.isolatedCopy()) {
            problems.add("BACKUP_PROTECTION_NOT_VERIFIED");
        }
        if (!evidence.restoreTestPassed()
                || evidence.lastRestoreTestAt() == null
                || evidence.lastRestoreTestAt().isBefore(
                        now.minus(90, ChronoUnit.DAYS))) {
            problems.add("RESTORE_DRILL_MISSING_OR_STALE");
        }
        if (evidence.verifiedAt() == null
                || evidence.verifiedAt().isBefore(
                        now.minus(7, ChronoUnit.DAYS))) {
            problems.add("EVIDENCE_NOT_RECENT");
        }
        return problems;
    }

    public static void main(String[] args) {
        Instant now = Instant.now();
        KeyRef kekV3 = new KeyRef("billing-kek", "v3");
        KeyRef kekV4 = new KeyRef("billing-kek", "v4");
        KeyRef session = new KeyRef("tls-session", "transient");

        List<KeyAsset> keys = List.of(
                new KeyAsset(kekV3, Kind.KEK, false, true,
                        Method.PROVIDER_RECOVERY, "independent-dr", true),
                new KeyAsset(kekV4, Kind.KEK, false, true,
                        Method.PROVIDER_RECOVERY, "independent-dr", true),
                new KeyAsset(session, Kind.EPHEMERAL, false, false,
                        Method.NONE, null, false));

        Map<KeyRef, BackupEvidence> evidence = new HashMap<>();
        evidence.put(kekV3, new BackupEvidence(
                kekV3, now.minus(1, ChronoUnit.DAYS),
                now.minus(30, ChronoUnit.DAYS), true, true, true));
        // Intentionally omit evidence for v4 to catch unprotected versions.

        for (KeyAsset key : keys) {
            List<String> errors = evaluate(
                    key, evidence.get(key.ref()), now);
            String result = errors.isEmpty() ? "POLICY_METADATA_PASS"
                    : String.join(",", errors);
            System.out.println(key.ref() + ": " + result);
        }
    }
}
~~~

### 10.1. Interpreting the results

- **KEK v3** meets all illustrative fields and returns `POLICY_METADATA_PASS`, yet **does not prove real data restores cleanly**; external restore tests verify that.
- **KEK v4** has dependencies yet lacks version-matched evidence, so it gets flagged `MISSING_VERSION_MATCHED_EVIDENCE` rather than relying on v3's backup.
- **Ephemeral session keys** are not backed up and hold no key material in the example.
- When marked **non-exportable**, the check rejects escrow methods requiring **exporting** key material. That alone does not prove provider-native recovery works: verify separately.
- **7-day/90-day** limits are **illustrative values** demonstrating freshness checks. Real cadences follow risk and policy and vary by key type.
- `recoveryProtectorId` catches only **direct** circular dependencies, not multi-hop dependency graphs.
- The demo does not verify IAM policies, real backup manifests, multi-region setups, secret leaks, revocation status, or crypto-shredding; **never treat it as production DR PASS sign-off**.

## 11. Lifecycle and retention of key backup copies

Backup policy must track lifecycle transitions closely:

| Key phase | Backup/recovery condition | Warning |
| --- | --- | --- |
| **Generate** | Decide whether recoverability is required; verify entropy source and custody. | Never let long-lived data use keys whose recovery fails policy. |
| **Register/Provision** | Record owner, key ID/version, usage, recovery method, origin, and approver. | Missing metadata risks restoring wrong keys or wrong tenants. |
| **Store** | Protect copies via supported mechanisms, IAM, isolation, integrity. | Plaintext backups or sharing delete permissions with production. |
| **Use** | Tag data/ciphertexts/signatures with key versions; monitor new dependencies. | Using a new key version before its recovery path is ready. |
| **Rotate** | Protect successor and preserve predecessor needed for historical read/verify. | Deleting old copies as soon as `current` alias flips. |
| **Retire/Disable** | Restrict new operations while considering historical decryption/verification needs. | Backup restores re-enabling old rights against policy. |
| **Revoke/Compromise** | Isolate and assess copies, update trust and permissions, audit backup leaks. | Old backups holding exposed secrets or stale trust. |
| **Destroy** | Inventory and destroy all scoped copies, save evidence, check retention. | Claiming crypto-shredding while recovery paths remain intact. |

### 11.1. Retention is more than a calendar rule

A rule saying "keep backups 30 days" conflicts with 7-year data retention, or conversely retains signing private keys far longer than needed. Policy must factor in:

- **Cryptoperiod/key lifetime** and new-operation cutoffs.
- **Data retention horizons**, copies, snapshots, and archives.
- **Historical signature/certificate verification** and timestamp proof needs.
- **Legal obligations or legal holds** where applicable.
- **Secret destruction plans** and whether the platform truly purges all copies within desired timeframes.

**Retention of encrypted data does not automatically set retention of signing private keys.** Each follows distinct recovery and evidence criteria.

## 12. Access control, auditing, and internal controls

Because key recovery can restore data decryption or signature creation, it is a **high-privilege action**. Backup policy must define roles:

| Role | Appropriate permissions | Do not grant by default |
| --- | --- | --- |
| **Service owner** | Declare dependencies, DR needs, evaluate RPO/RTO. | Unilateral root key export rights. |
| **Backup operator** | Execute backups/health checks per procedure. | Default ability to decrypt or view secrets. |
| **Recovery approver** | Approve restores with clear justification and scope. | Unilateral policy changes. |
| **KMS/HSM administrator** | Manage key objects/policies per assigned tasks. | Reading application data or bypassing quorum. |
| **Security/incident responder** | Order isolation, revoke trust, assess incidents. | Unilaterally re-enabling compromised keys. |
| **Auditor** | Review logs, evidence, restore drill results. | Sign/Decrypt/Unwrap/Export permissions. |

In high-risk environments, enforce **separation of duties**, **dual control/quorum**, strong authentication, and independent approvals for restores, copy exports, or destruction.

### 12.1. What should audits record?

- **BackupCreated:** backup reference, key family/version, method, actor, policy ID, timestamp, and outcome.
- **BackupIntegrityVerified:** manifest version, verification mechanism, result, evidence location.
- **RestoreRequested/Approved/Denied:** requester/approver, rationale, scope, related incident.
- **RestoreTested:** test environment, sampled versions/datasets, RTO duration, outcome, and errors.
- **KeyPolicyReconciled:** active identities/authorizations post-restore, revocation state.
- **BackupDeleted/KeyDestroyed:** retention clearance, resolved dependencies, and execution evidence.

**Never log raw keys, sensitive HSM backup blobs, plaintext passphrases, seeds, DEKs, or private keys.** Even recovery locations and key dependency graphs may require appropriate read-access controls.

## 13. Real-world scenario: recovering a payment platform

An organization operates three systems:

- **Billing Service:** AES-GCM invoice data, DEKs wrapped by KMS KEKs.
- **Payment Service:** Ed25519 private key signing events; Ledger Service holds public keys and verification policies.
- **API Gateway:** TLS/mTLS and workload certificates.

### 13.1. KMS region outage incident

**Before the incident:** the organization tested provider-supported KMS recovery/region resilience; inventory recorded key families/versions, owners, wrapped DEKs, and backup dependencies. Public keys, certificates, and trust policies were also safely backed up.

**During the incident:**

1. Block unauthorized sensitive operations and hand coordination to the DR team.
2. Restore data stores to a **recovery point reconcilable with key versions**.
3. Restore KEK usability via approved KMS/HSM recovery without exporting plaintext KEKs to operator laptops.
4. Apply current IAM/trust and revocation lists before allowing Decrypt/Sign.
5. Unwrap representative DEKs, decrypt ciphertexts verifying nonces/tags/AAD, and compare against known test expectations.
6. Verify Payment signed events using historically trusted public keys.
7. Measure RTO and log any unrecovered key versions or backups; open traffic only when exit criteria pass.

**Conclusion:** If **KEK v5 lacked a recovery path**, a DB backup holding DEKs wrapped under v5 could be undecryptable. Policy must catch that gap **before** v5 encrypts irreplaceable data.

### 13.2. Suspected compromise of a signing key

Signing private key S1 was suspected compromised; Payment Service rotated to S2. An older DR snapshot still holds a policy giving S1 SIGN permissions.

- Restoring the snapshot **must never re-enable Sign permission for S1**.
- Ledger Service must apply updated **trust/revocation policies**, rather than running mathematical signature checks alone.
- Historical signatures may still need public key S1 with timestamp/status evidence per policy.
- Backups holding private key S1 must be isolated, evaluated, and destroyed per incident response and retention rules.

**This is why backup policy must align with incident response and key rotation policies**, rather than operating as an isolated infrastructure task.

## 14. Common mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Backing up plaintext private keys/KEKs "just in case" | Adds data breach or signature forgery vectors. | Provider-native secure backups, approved wrapped import/export, or standard escrow when permitted. |
| Assuming multi-region replication equals immutable backups | Accidental deletion or compromise replicates across regions. | Analyze failure domains and delete propagation; add independent recovery layers as needed. |
| Backing up ciphertexts while forgetting wrapped DEKs/key versions | Data survives yet cannot be decrypted. | Protect metadata and DEK/KEK recovery paths alongside data snapshots. |
| Backing up only current alias, dropping predecessors | Historical signed/encrypted data loses verify/decrypt capability. | Retain key material version mappings and dependencies. |
| Restoring old policies without reconciling revocations | Previously leaked keys regain permissions. | Reconcile IAM/trust and incident status before opening use. |
| Encrypting a KEK backup with that same KEK | Cannot bootstrap once original KEK is lost. | Independent recovery root; eliminate circular dependencies. |
| One admin holds backup, export, restore, and delete rights | Compromised admin can steal or wipe all keys. | Dual control, quorum, least privilege, auditing. |
| Backups succeed yet restores were never tested | Unknown whether keys and data actually open. | Test representative restores, failure modes, and RPO/RTO. |
| Activating key version before recovery readiness | New ciphertexts become unrecoverable in an outage. | Gate activation on readiness and key-version evidence. |
| Sharing secrets across production and DR without isolation | Expands compromise blast radius. | Separate trust domains, access controls, and secure recovery paths. |
| Assuming non-exportable means keys can never be lost | Missing restore options or provider-side deletion risks. | Verify service DR capabilities and test restores via supported flows. |
| Deleting an alias and claiming crypto-shredding | Secrets persist in key objects, backups, or replicas. | Inventory all copies and verify true destruction evidence. |
| Destroying KEK v1 while backups hold v1-wrapped DEKs | Archives become unrecoverable. | Dependency inventory and restore testing before destruction. |
| Only rotating KEK after DEK leaks | Old ciphertexts remain decryptable. | Evaluate DEK replacement/re-encryption and leaked copy scope. |
| Using public checksums as backup authenticity proof | Attacker alters both backup and checksum. | Cryptographically authenticate manifests/backups with proper trust. |
| Retaining backups indefinitely without purging revoked keys | Exposed secrets linger or risk reactivation. | Lifecycle-driven retention, compromise handling, and destruction controls. |

## 15. Checklist for approving a backup policy

Before adopting the policy, verify:

1. **Scope:** Are protected keys, data, certificates, and metadata clearly defined?
2. **Classification:** Are **DEKs, KEKs, signing keys, identity keys, MAC keys, and ephemeral secrets** classified separately?
3. **Recovery paths:** Which keys have real recovery paths? **Has the provider confirmed and have tests proven restore capability?**
4. **Versioning:** Are **key material versions**, predecessors, and ciphertext/backup dependencies tracked?
5. **Protection:** Do backups use **secure wrapping/escrow/provider-native recovery** with zero plaintext key dumps?
6. **Independence:** Is the recovery root **isolated from the failure domain** being recovered and free of circular dependencies?
7. **Separation of duties:** Are Backup/Restore/Export/Approve/Destroy permissions split with appropriate quorum?
8. **Integrity & audit:** Are backups protected against tampering/deletion, manifests origin-authenticated, and actions audited?
9. **RPO/RTO:** Does RPO cover **newly minted key material versions right before outages**? Does RTO include approvals and testing?
10. **Testing:** Have restores been tested with **old and new keys**, backed-up data, and across tenants/regions?
11. **Post-restore state:** Do restore workflows apply **current revocations/trust/IAM** before enabling usage?
12. **Rotation:** When rotating KEKs, does policy distinguish **rewrapping DEKs** from **replacing DEKs and re-encrypting**?
13. **Compromise:** When a key leaks, can all copies be located and reuse blocked?
14. **Crypto-shredding:** When needed, are **all secret recovery paths** inside scope identified and verified purged?
15. **Governance:** Are owners, review cadences, KPIs, and recoverability evidence in place?

## 16. Self-check questions

1. How do backup policy, replication, and high availability differ in objective?
2. Why can backing up ciphertexts without DEKs/KEKs still result in data loss?
3. Does a **non-exportable** KMS key automatically guarantee recoverability? What must be verified?
4. In envelope encryption, what metadata must backups preserve to find the exact decryption key version?
5. Why must **RPO for new key material versions** sometimes be stricter than database backup schedules?
6. What is a **circular recovery dependency**? How do you avoid it?
7. Why does backing up a signing private key carry different risks than backing up a decryption private key?
8. Should an integrity-verified old backup be allowed to restore SIGN permissions on a revoked key?
9. Why is `"backup completed"` insufficient to prove RTO compliance?
10. How does **rotating a KEK** differ from **rotating a DEK** when a DEK leaked?
11. For **crypto-shredding**, why must backups and escrow be included in the inventory scope?
12. How should permissions differ among backup operators, restore approvers, and key destroyers?
13. Why does recovering key inventory metadata and certificate trust still matter even though public keys are not secret?
14. When restoring a multi-tenant system, what prevents tenant A from gaining permission to decrypt tenant B's data?

**Key takeaway:** **Backup policy** ensures **essential keys and metadata remain recoverable without exposing secrets or reactivating forbidden keys**. Sound design combines **key classification, key ID/version and dependency inventories, supported KMS/HSM recovery, backup protection, RPO/RTO, restore drills, separated permissions, auditing, rotation, revocation, and destruction**. Measure success not by how many files were copied, but by **the proven ability to recover the right data, right versions, and right permissions during a real incident**.
