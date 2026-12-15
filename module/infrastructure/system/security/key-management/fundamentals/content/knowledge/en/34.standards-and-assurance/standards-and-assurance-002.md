# Key Lifecycle According to NIST

## Learning Objectives

After completing this lesson, you will be able to:

- Explain the cryptographic key lifecycle according to NIST guidance and relate it to real-world operations.
- Distinguish key management phases from the states of an individual key.
- Describe key generation, registration, distribution, installation, activation, use, backup, recovery, rotation, deactivation, and destruction activities.
- Define cryptoperiods and distinguish originator-usage periods from recipient-usage periods.
- Design controls for key inventory, ownership, purpose, access, auditing, and assurance.
- Handle key compromise, revocation, archival, and recovery based on risk and dependencies.
- Map requirements to relevant NIST publications, FIPS standards, and KMS/HSM controls.
- Evaluate assurance evidence without confusing standard algorithm usage with whole-system certification.

## 1. Why Manage the Key Lifecycle?

A key is not simply generated and immediately used to encrypt data. From the moment a need is identified until the key is destroyed, the organization must know who owns the key, what type of data it protects, which operations it is permitted to perform, where it is stored, who can access it, how long it may be used, and how to recover it during an incident.

Weak lifecycle management can cause data loss even when the encryption algorithm is sound. For example, an organization might use AES-GCM properly yet delete the KEK before backups expire; when a restore is needed, ciphertext remains intact, but DEKs cannot be unwrapped. Conversely, keeping keys too long or distributing them too broadly increases compromise risk.

NIST SP 800-57 provides guidance on managing key material, key states, cryptoperiods, protection, backup, recovery, and destruction. The goal is to manage each key as an asset with an owner, purpose, policy, evidence, and tracked state throughout its lifecycle.

## 2. NIST SP 800-57 and How to Read the Guidance

NIST SP 800-57 is the foundational guide for key management. Its main parts cover distinct scopes:

| Publication | Primary Scope |
|---|---|
| SP 800-57 Part 1 Rev. 5 | General recommendations, terminology, key types, states, cryptoperiods, and key protection |
| SP 800-57 Part 2 Rev. 1 | Organizational requirements, policy, planning, and key management practices |
| SP 800-57 Part 3 Rev. 1 | Key management guidance for specific applications and protocols |

SP 800-57 is not a single mandatory state machine for every product. Organizations must define profiles tailored to key type, algorithm, application, threat model, and regulatory requirements. State names in a KMS/HSM may differ from NIST terminology; establish a mapping table rather than assuming exact equivalence.

## 3. Overall Key Lifecycle

The lifecycle can be viewed across four major phases:

- **Pre-operational:** preparing and bringing a key to a ready state, including generation/establishment, registration, distribution, installation, storage, and initial backup.
- **Operational:** the key is authorized to perform cryptographic operations within its approved scope and cryptoperiod.
- **Post-operational:** the key stops providing new protection, yet may still be needed to process previously protected data, perform recovery, or satisfy retention.
- **Destroyed:** key material has been destroyed under appropriate procedures, leaving no reusable copies within controlled scope.

This grouping helps organize operations. Activities such as auditing, inventory, access review, and incident response operate continuously across all phases, rather than in a single stage.

```mermaid
flowchart LR
    PRE[Pre-operational<br/>Generate, register, distribute, install] --> OP[Operational<br/>Activate and use]
    OP --> POST[Post-operational<br/>Deactivate, archive, recover if allowed]
    POST --> DEST[Destroyed<br/>Key material zeroized]
    OP --> COMP[Compromised<br/>Contain and assess]
    COMP --> POST
    COMP --> DEST
    PRE --> DEST
```

## 4. Lifecycle Phases Are Not Key States

Phases describe where a key sits within management workflows. States describe what the key is currently permitted to do and its trustworthiness.

For example:

- A key in the pre-operational phase may be in the pre-activation state.
- A key in the operational phase is typically in the active state.
- A key in the post-operational phase is normally deactivated, though it may be retained to decrypt or verify historical data per policy.
- A compromised key may require containment and emergency response whether it was previously active or deactivated.
- Destroyed is the final state once key material has been destroyed.

Do not overload an ambiguous `status` column to represent lifecycle phase, provider state, approval state, and incident state simultaneously. Separate these concepts in inventory so policies are not misinterpreted.

## 5. Key States in the NIST Model

SP 800-57 Part 1 describes core states commonly used to understand the lifecycle:

| State | General Meaning | Commonly Permitted Actions |
|---|---|---|
| Pre-activation | Key has been generated/established but is not yet permitted for use | Registration, verification, distribution, or preparation for activation |
| Active | Key is authorized for approved cryptographic services | Encrypt, decrypt, sign, verify, or purpose-aligned operations |
| Deactivated | No longer used to apply new protection; may still be needed to process previously protected information | Decrypt/verify old data within the recipient-usage period if policy permits |
| Compromised | Evidence or suspicion exists that key material is no longer trustworthy | Containment, impact assessment, revocation/replacement, and handling affected data |
| Destroyed | Key material has been destroyed per procedure | Cannot be reused; retain only necessary metadata/audit records |

A KMS may use labels such as `Enabled`, `Disabled`, `PendingDeletion`, `Deleted`, or others. These labels must be mapped to internal policy. `Revoked`, `Suspended`, or `Archived` may be product-specific or PKI-specific states; do not assume they are exact substitutes for NIST states.

## 6. State Transitions and Control Conditions

Each state transition must specify preconditions, authorized actors, audit evidence, and operational impact.

```mermaid
stateDiagram-v2
    [*] --> PreActivation
    PreActivation --> Active: approve and activate
    PreActivation --> Destroyed: abort and destroy
    Active --> Deactivated: end cryptoperiod / retire
    Active --> Compromised: compromise suspected or confirmed
    Deactivated --> Compromised: compromise discovered later
    Deactivated --> Destroyed: retention and dependency cleared
    Compromised --> Destroyed: containment and approved destruction
    Destroyed --> [*]
```

Do not permit transitioning directly to the active state merely because a resource exists. Verify key specifications, ownership, distribution, policy, provider state, and approvals. Destroyed is a terminal state; never reactivate a destroyed key.

## 7. Phase 1: Defining Requirements and Purpose

Before generating a key, specify:

- The data or protocol to be protected.
- Security service: confidentiality, integrity, authenticity, or key establishment.
- Appropriate key type and algorithm.
- Workloads/principals permitted to use it.
- Tenant, environment, region, and data classification.
- Allowed usages and prohibited usages.
- Cryptoperiod, rotation triggers, and retention.
- Backup, recovery, revocation, and destruction requirements.
- Owner, custodian, approver, and auditor.

Purpose must be specific. For example, `invoice-data-encryption` and `token-signing` are distinct purposes and should have separate keys and policies. Do not create a "general-purpose" key and allow multiple services to decide how to use it.

## 8. Phase 2: Generation or Key Establishment

Keys can be created via random generation, established through a protocol, derived from other key material, or imported from an approved source. Each origin carries its own threat model and assurance requirements.

When generating:

- Use an approved algorithm and key size per baseline.
- Use a suitable CSPRNG/DRBG; ensure the entropy source meets requirements.
- Generate keys inside a KMS/HSM if non-exportability is required.
- Bind key attributes to purpose and allowed usages.
- Record origin, provider, key ID, and effective parameters.
- Never log raw key material, place it in source code, or store it in pipeline artifacts.

When keys are established via protocol, verify peer identity, authenticated key establishment, transcript/context binding, and downgrade protection per the applicable profile.

## 9. Generation vs. Import and Derivation

| Origin | Characteristics | Assurance Checks Required |
|---|---|---|
| Generated | Key material produced inside the specified provider or boundary | CSPRNG/DRBG, entropy, algorithm, provider, and attributes |
| Imported | Key material brought in from outside | Source, wrapping, integrity, dual control, and import ceremony |
| Derived | Key produced from input key material via a KDF | KDF, salt/context, domain separation, and input key provenance |
| Established | Two parties create/share a key via protocol | Authentication, key agreement/transport, and transcript binding |
| Restored | Key recovered from a backup or replica | Backup integrity, authorization, provenance, and recovery evidence |

Do not label imported or restored keys as `generated`. Origin is critical information when assessing compromises, migrations, and compliance.

## 10. Phase 3: Registration and Inventory

Once a key is generated or established, the system must register metadata so the key can be governed across its lifecycle.

Inventory should include:

- Stable key ID, version, and alias.
- Owner, custodian, tenant, and application.
- Key type, algorithm, size/curve, and provider.
- Origin, purpose, and allowed usages.
- Creation, activation, and deactivation dates.
- Cryptoperiod and rotation policy.
- Exportability/sensitivity and storage location.
- Backup/recovery references.
- State, approvals, audit references, and dependencies.

Never store raw key bytes in inventory. Aliases should not be the sole identifier because they can be reassigned or point to different versions. Retain the immutable resource ID/version provided by the KMS/HSM.

## 11. Phase 4: Distribution and Establishment of Trust

Key distribution must protect confidentiality, integrity, authenticity, and binding between the key and its principal/purpose.

- Secret/symmetric keys must be transferred over authenticated protected channels or secure key establishment mechanisms.
- Private keys should be generated and kept inside a protective boundary; avoid distributing raw private keys.
- Public keys may be made public, but binding to identity, issuer, or certificate chain must be authenticated.
- Key references and metadata must be distributed consistently with key versions.
- Import/export requires wrapping, approval, and auditing per policy.

Never send keys via email, chat, tickets, source control, or command-line arguments. TLS protects transport but does not automatically prove the recipient is authorized to use the key; authorization and identity binding remain mandatory.

## 12. Phase 5: Installation and Activation

Installation places the key where it will be used: HSM object, KMS resource, KeyStore, provider handle, or runtime key reference. Activation is the step authorizing the key to begin providing cryptographic services under policy.

Before activation, verify:

- Key ID/version and metadata match inventory.
- Algorithm, key size/curve, and usages match requirements.
- The key is bound to the proper owner, tenant, environment, and purpose.
- The provider/HSM/KMS is in an authorized state.
- Access policies grant permissions strictly to necessary principals.
- Backup/recovery and auditing are configured if required by policy.
- Required approvals/ceremonies are complete.

Do not activate a key merely because provisioning succeeded. If a critical check fails, keep the key inactive or destroy it per procedure.

## 13. Phase 6: Storage and Protection

Key storage must match data sensitivity and the threat model:

- HSM/KMS for keys requiring non-exportability or centralized cryptographic operations.
- Protected KeyStore for applications requiring local key management.
- Secret manager for secrets read by workloads under policy; distinguish this from KMS keys.
- OS/process memory holding plaintext keys only for the required duration.
- Backups and replicas must have protection equivalent to the original key.

Separate permissions for reading metadata, exporting key material, and invoking key operations. Enforce least privilege, separation of duties, access reviews, and auditing. Do not treat disk encryption at rest as sufficient protection against principals with system access.

## 14. Backup and Recovery

Key backup is sensitive because backups create a secondary access path to key material.

Recommended controls:

- Back up only key types and use cases permitted by policy.
- Protect backups with appropriate wrapping keys or KMS/HSM mechanisms.
- Apply dual control or M-of-N approvals where required.
- Separate backup operators from application operators.
- Verify integrity, provenance, and version.
- Store backups within approved boundaries and regions.
- Conduct periodic restore tests in a controlled environment.
- Audit backup, restore, and backup access operations.

Not every key should be backed up. Ephemeral/session keys should be regenerated rather than recovered. For long-lived data encryption keys, balance recoverability against the risk of backups persisting too long.

## 15. Phase 7: Operational Use

During the operational phase, a key may only be used for approved operations and purposes.

Examples:

- AES key: encrypt/decrypt per mode and nonce policy.
- HMAC key: generate and verify MACs.
- Private signing key: sign; corresponding public key verifies.
- KEK: wrap/unwrap DEKs.
- Key agreement key: establish shared secrets per protocol.

Runtime must verify key state, access policy, tenant/purpose context, and metadata version. Operation audits must record principal, key ID, action, and outcome without logging raw keys or sensitive plaintext.

## 16. What is a Cryptoperiod?

A cryptoperiod is the time span during which a key is authorized for a specific cryptographic purpose. It limits the time window and volume of data protected by a single key, thereby reducing impact if exposed.

Cryptoperiod depends on:

- Key type and algorithm.
- Security strength and adversary capabilities.
- Volume of data or number of operations under the key.
- Data sensitivity and lifetime.
- Protection capabilities within the KMS/HSM.
- Standards, regulatory, and contractual requirements.
- Speed of compromise detection and rotation capability.

No single duration fits every key. A token-signing key, a KEK protecting DEKs, and a session key have vastly different roles and lifetimes.

## 17. Originator-Usage Period and Recipient-Usage Period

NIST distinguishes two usage periods with different meanings:

- **Originator-usage period:** the period during which a key may be used to apply new cryptographic protection, such as encrypting or signing.
- **Recipient-usage period:** the period during which a key may be used to process previously protected information, such as decrypting or verifying.

In many use cases, the originator-usage period ends before the recipient-usage period. After a key stops signing or encrypting new data, the system may still need the corresponding public, private, or symmetric key to verify or decrypt older data.

This is why old keys should not be destroyed immediately upon rotation. Retain old keys in a deactivated/verify-only or decrypt-only state per policy until data, backups, and retention no longer depend on them.

## 18. Defining and Enforcing Cryptoperiods

Cryptoperiods must be documented in policies/inventory and enforced via automation or auditable controls.

Triggers may include:

- Expiration date or scheduled rotation reached.
- Operation count or data volume limit reached.
- Algorithm or security baseline change.
- Change in owner, purpose, or trust boundary.
- Provider/HSM compromise or credential exposure.
- Suspected copying of key material.
- Legal requirements or incident response.

Monitoring must alert prior to cryptoperiod expiration. Recording a date in inventory without enforcement or alerts does not ensure timely key rotation.

## 19. Rotation and Rekeying

Rotation replaces an active key with a new key. Rekeying may generate a new key or re-establish key material per protocol. Rotation does not necessarily mean immediately re-encrypting all data.

Typical workflow:

1. Assess dependencies and ciphertext still using the old key.
2. Generate the new key and register metadata and policies.
3. Distribute new public keys or references to verifiers/workloads.
4. Verify the new key before switching writers.
5. Switch encryption/signing to the new key.
6. Retain capability to decrypt/verify old data during the recipient-usage period.
7. Rewrap DEKs or re-encrypt data if needed.
8. Monitor usage of the old key and resolve dependencies.
9. Deactivate, archive, or destroy the old key per policy.

Do not delete an old key merely because a new key is active. Prove that no valid ciphertexts, backups, or retained records still depend on it.

## 20. Deactivation and Post-Operational Use

Deactivation halts using a key to apply new protection. The key may still be retained to process previously protected data if policy and risk permit.

Examples:

- Symmetric encryption key stops encrypting but still decrypts historical ciphertext.
- Signing private key stops signing; public key is retained to verify previously created signatures.
- Old KEK stops wrapping new DEKs but still unwraps old DEKs during migration.

Strictly restrict remaining permitted operations. Never allow a deactivated key to continue performing all operations simply because the resource still exists.

## 21. Archival and Retention

Archival holds a key or key reference in a protected state for decryption/verification, legal hold, or recovery. Archiving does not mean the key can still be used for new data.

Archive policy must define:

- Reason for retention and owner.
- Which data/ciphertexts remain dependent.
- Which operations are permitted.
- Required principals and approvals.
- Retention duration and review criteria.
- Backups/replicas, locations, and protection.
- Destruction procedures once dependencies expire.

Never archive a key without an owner, purpose, or review date. Conversely, do not destroy a key merely because it is deactivated while data needing decryption remains within retention.

## 22. Recovery and Using Archived Keys

Recovery may bring an archived key or key reference back into a controlled operational environment. This is a sensitive operation and should not be done simply by restoring a backup file.

Before recovery:

- Verify the request, owner, and business need.
- Check backup integrity and provenance.
- Verify key ID/version and compromise status.
- Grant minimum temporary permissions.
- Check environment, tenant, and purpose.
- Audit approvals, restore actions, and operations.
- Upon completion, revoke temporary access and evaluate whether to deactivate the key again.

Never recover a compromised key to resume trusting it as active. If historical data must be accessed, follow a dedicated risk decision and containment process.

## 23. Compromise and Incident Response

Key compromise occurs when key material or usage permissions are exposed, accessed without authorization, or no longer trustworthy. Compromise may be confirmed or suspected; policy must define action thresholds.

When compromise is suspected:

1. Identify key ID/version, purpose, owner, and suspected exposure window.
2. Contain: restrict operations, disable, or revoke based on risk.
3. Preserve audit evidence and examine access logs.
4. Identify ciphertexts, tokens, signatures, or DEKs dependent on the key.
5. Generate a new key and transition workloads under an emergency rotation plan.
6. Revoke related tokens, sessions, certificates, or credentials where appropriate.
7. Evaluate data needing re-encryption/rewrap and notify dependent parties.
8. Destroy key material and copies no longer permitted to remain.
9. Document the incident report, root cause, and corrective actions.

Do not keep using a compromised key merely because rotation causes downtime. Availability must be addressed via standby keys, rollouts, and pre-prepared recovery plans.

## 24. Revocation and Differences by Key Type

Revocation withdraws trust or permission to use a key within a given context. Implementation depends on key type and ecosystem:

- Certificate/public key: update trust/revocation status per PKI profile, such as CRL/OCSP.
- JWT signing key: verifiers remove the `kid` or key from the trust set, refresh caches, and apply token/session responses.
- Symmetric data key: disable operations, rotate the key, and handle dependent ciphertexts/DEKs.
- KMS/HSM key: disable/revoke policies or transition state per product APIs and procedures.

Revocation does not automatically erase exported key copies or make old ciphertexts disappear. Check caches, backups, replicas, offline clients, and previously issued data.

## 25. Destruction and Zeroization

Destruction is the concluding step when key material is no longer needed and is destroyed per policy. The goal is to prevent reuse or recovery from copies within the controlled scope.

Procedures must consider:

- Key objects in HSM/KMS and all versions.
- KeyStore files, secret stores, and local copies.
- Plaintext keys in memory, caches, crash dumps, or swap.
- Backups, replicas, escrow, and export packages.
- Temporary files, CI artifacts, and support bundles.
- Key wrapping hierarchy: destroying a KEK can render data unrecoverable.
- Audit evidence and destruction certificates/records.

Zeroization depends on the module, storage medium, and provider. Overwriting a Java byte array does not prove every copy in the JVM, heap dumps, or provider has been erased. For HSM/KMS, use supported destruction features and store evidence of the result.

## 26. Separation of Duties and Key Custody

Lifecycle governance requires separating roles so no single person or workload can generate, grant access to, export, modify policy for, and erase evidence for a key unchecked.

| Role | Typical Responsibilities |
|---|---|
| Key owner | Define purpose, data dependencies, and retention |
| Key custodian | Perform custody, backup/recovery ceremonies |
| Security administrator | Manage policies, roles, and controls |
| Application operator | Use keys via authorized operations |
| Auditor | Inspect evidence, access, and lifecycle history |
| Approver | Approve sensitive actions based on risk |

For critical keys, enforce dual control or M-of-N for generation/import, backup/restore, export, and destruction where required by profile. Approvers and executors should be independent per the threat model.

## 27. Audit Evidence Across the Lifecycle

Every lifecycle transition and sensitive operation must leave traceable evidence.

Audits should record:

- Event ID, timestamp, principal, and request/correlation ID.
- Key ID/version, owner, purpose, and provider.
- Prior/new states and action.
- Algorithm, usages, and effective attributes where relevant.
- Policy/approval reference and decision.
- Outcome, failure stage, and error category.
- Backup/restore, rotation, revocation, and destruction references.

Never log raw keys, private keys, plaintext DEKs, passwords, or credentials. Protect audits with append-only/WORM or suitable integrity mechanisms; separate write, read, and delete permissions.

## 28. Key Inventory and Lifecycle Automation

Inventory is the authoritative governance record for keys, but must be reconciled against actual KMS/HSM and workload state.

Automation can:

- Alert on keys approaching cryptoperiod expiration.
- Detect keys lacking an owner or purpose.
- Detect active keys outside authorized environments/regions.
- Reconcile allowed usages with effective IAM policies.
- Monitor deactivated keys that still see usage.
- Verify dependencies prior to destruction.
- Detect backups/replicas without retention or recovery tests.
- Raise audit findings when provider state and inventory diverge.

Automation should not automatically destroy keys without verifying dependencies. Destructive changes require approvals and recovery evidence.

## 29. Mapping Related NIST/FIPS Standards

Key lifecycle touches multiple publications; SP 800-57 does not replace technical standards for algorithms, modules, or key establishment.

| Document | Role in Lifecycle |
|---|---|
| NIST SP 800-57 | Key management, states, cryptoperiods, protection, and destruction |
| NIST SP 800-130 | Framework for designing a Cryptographic Key Management System (CKMS) |
| NIST SP 800-152 | CKMS profile for U.S. federal government environments |
| NIST SP 800-131A | Transitioning algorithms and key lengths by security strength |
| NIST SP 800-90A / 90B | DRBGs and entropy sources for key generation |
| NIST SP 800-56A/B/C | Key establishment and key derivation |
| FIPS 140-3 | Security requirements and validation for cryptographic modules |
| FIPS 197 | AES block cipher |
| FIPS 186-5 | Digital Signature Standard |
| NIST SP 800-38D | GCM/GMAC modes and related requirements |

Verify exact revisions, errata, transition schedules, and profiles applicable to the system. Documents may be superseded or updated; never treat an old edition as a current baseline without checking its official status.

## 30. Assurance: Standard Algorithms Do Not Equal System Compliance

A system using AES or RSA is not automatically NIST/FIPS compliant. Assurance has multiple layers:

- Are algorithms and parameters within the accepted profile?
- Is the provider/module FIPS 140-3 validated when required?
- Does the module run in its validated configuration and approved mode?
- Do key generation, storage, distribution, backup, access, and destruction meet policy?
- Are personnel, roles, audits, incidents, and recovery governed?
- Is evidence sufficient to prove controls actually operate?

FIPS 140-3 validation applies to a cryptographic module within a specific scope, not to the entire application or key management program. Using a validated module outside its evaluated configuration/operating mode does not automatically satisfy requirements.

## 31. Java Example: Modeling Key Lifecycle States

The following example illustrates a minimal state model based on core states. Production systems require authorization, persistence, auditing, concurrency control, and mapping to KMS/HSM states.

```java
enum KeyState {
    PRE_ACTIVATION,
    ACTIVE,
    DEACTIVATED,
    COMPROMISED,
    DESTROYED
}

enum KeyEvent {
    ACTIVATE,
    DEACTIVATE,
    MARK_COMPROMISED,
    DESTROY
}

final class KeyLifecycle {
    private KeyLifecycle() {}

    static KeyState transition(KeyState current, KeyEvent event) {
        return switch (current) {
            case PRE_ACTIVATION -> switch (event) {
                case ACTIVATE -> KeyState.ACTIVE;
                case DESTROY -> KeyState.DESTROYED;
                default -> throw invalid(current, event);
            };
            case ACTIVE -> switch (event) {
                case DEACTIVATE -> KeyState.DEACTIVATED;
                case MARK_COMPROMISED -> KeyState.COMPROMISED;
                default -> throw invalid(current, event);
            };
            case DEACTIVATED -> switch (event) {
                case MARK_COMPROMISED -> KeyState.COMPROMISED;
                case DESTROY -> KeyState.DESTROYED;
                default -> throw invalid(current, event);
            };
            case COMPROMISED -> switch (event) {
                case DESTROY -> KeyState.DESTROYED;
                default -> throw invalid(current, event);
            };
            case DESTROYED -> throw invalid(current, event);
        };
    }

    private static IllegalStateException invalid(
            KeyState state, KeyEvent event) {
        return new IllegalStateException(
                "Invalid key transition: " + state + " -> " + event);
    }
}
```

This state model intentionally prohibits automatic reactivation of deactivated or compromised keys. If a product supports reactivation, conditions, approvals, and risk assessments must be defined separately; never add transitions purely for operational convenience. `DESTROYED` is a terminal state.

## 32. Java Example: Checking Cryptoperiod Before Operations

The following example illustrates a policy gate for operations applying new protection. It does not replace KMS/HSM policy enforcement and is not an independent trusted time source.

```java
import java.time.Clock;
import java.time.Instant;

record KeyPolicyMetadata(
        String keyId,
        KeyState state,
        Instant originatorUsageEndsAt,
        Instant recipientUsageEndsAt) {}

final class KeyUsagePolicy {
    private final Clock clock;

    KeyUsagePolicy(Clock clock) {
        this.clock = clock;
    }

    void requireAllowedToEncrypt(KeyPolicyMetadata key) {
        Instant now = clock.instant();
        if (key.state() != KeyState.ACTIVE) {
            throw new SecurityException("Key is not active for new protection");
        }
        if (!now.isBefore(key.originatorUsageEndsAt())) {
            throw new SecurityException("Originator usage period has ended");
        }
    }

    void requireAllowedToDecrypt(KeyPolicyMetadata key) {
        Instant now = clock.instant();
        if (key.state() != KeyState.ACTIVE
                && key.state() != KeyState.DEACTIVATED) {
            throw new SecurityException("Key is not allowed for decryption");
        }
        if (!now.isBefore(key.recipientUsageEndsAt())) {
            throw new SecurityException("Recipient usage period has ended");
        }
    }
}
```

The example separates originator and recipient usage periods: a deactivated key may still be used to decrypt within its permitted window. Compromised keys generally require special handling and must not be allowed to decrypt by default. Production implementations must evaluate compromise policies, data retention, key types, and authorization rather than relying solely on timestamps.

## 33. Testing Lifecycle and State Transitions

Tests must verify both permitted transitions and prohibited transitions:

| Case | Expected Outcome |
|---|---|
| Pre-activation → Active after approval | Allow and audit |
| Pre-activation → Destroyed when aborting provisioning | Allow and audit |
| Active → Deactivated when cryptoperiod ends | Allow, stop creating new protection |
| Active → Compromised during incident | Allow urgently, alert, and contain |
| Deactivated → decrypt within recipient period | Allow if policy permits |
| Deactivated → encrypt new data | Deny |
| Compromised → encrypt/sign | Deny |
| Destroyed → any operation | Deny |
| Destroyed → Active | Deny |
| Destroy while unresolved dependencies exist | Block or require explicit risk approval |

Beyond state transitions, test provider mappings, access policies, audit events, cache invalidation, backup/restore, and concurrent state updates by multiple operators.

## 34. Case Study: Encryption Keys Needed Longer Than Their Cryptoperiod

A system stores financial records for multiple years. The KEK used to wrap DEKs is scheduled for annual rotation. At rotation time, the team creates a new KEK version and switches wrapping of new DEKs to the new version. Older DEKs remain wrapped under the old KEK version.

The team retains the old KEK in a deactivated state for historical data unwrapping, restricts operations, and grants access only to the recovery/decryption service. A pipeline batch-rewraps DEKs under the new KEK, audits each data batch, and verifies plaintext with test fixtures. Once inventory proves no wrapped DEKs, backups, or legal holds depend on the old KEK, the key owner approves destruction.

Had the team deleted the old KEK immediately after rotation, un-rewrapped backups would have become unrecoverable. Keeping the old KEK indefinitely increases blast radius and protection costs. Lifecycle policy must balance cryptoperiod, recipient usage, retention, and recovery evidence.

## 35. Anti-Patterns to Avoid

1. **Treating key creation as the end of the lifecycle.** Keys still need owners, activation, usage policies, rotation, and destruction.
2. **Using a single `active/inactive` flag for everything.** Fails to distinguish lifecycle phase, provider state, and compromise state.
3. **Failing to define purpose.** Keys may be used across unintended services or tenants.
4. **Lacking an inventory.** Unknown which keys exist, who owns them, or what data depends on them.
5. **Time-only rotation without considering volume/risk.** Operation limits may be exceeded ahead of schedule.
6. **Destroying keys immediately after deactivation.** Historical data and backups may lose decryptability.
7. **Allowing deactivated keys to still encrypt/sign.** State is not enforced at runtime.
8. **Not handling compromise distinctly.** Suspected leaked keys remain trusted.
9. **Backups without restore tests.** Having copies does not prove recoverability.
10. **Using a FIPS algorithm to claim whole-system compliance.** Ignores module validation and operational controls.
11. **Not auditing transitions.** Cannot prove who activated, revoked, or destroyed a key.
12. **Reactivating destroyed keys.** Breaks terminal-state semantics and risks reusing untrusted key material.

## 36. NIST-Based Implementation Checklist

- [ ] Maintain a key management policy and accountable owner.
- [ ] Ensure each key has a clear purpose, type, algorithm, usages, and environment.
- [ ] Record key origin accurately: generated, imported, derived, established, or restored.
- [ ] Use an appropriate CSPRNG/DRBG and provider for key generation.
- [ ] Include ID/version, owner, state, cryptoperiod, and dependencies in key inventory.
- [ ] Ensure distribution/establishment protects identity, integrity, and confidentiality.
- [ ] Require policy checks and necessary approvals before activation.
- [ ] Enforce access control and auditing on storage, backup, and recovery.
- [ ] Define originator-usage period and recipient-usage period.
- [ ] Maintain a rotation plan covering rollout, backward decryption/verification, and retirement.
- [ ] Ensure deactivation prevents new protection while preserving old-data processing if permitted.
- [ ] Ensure compromise response covers containment, revocation, replacement, and data impact analysis.
- [ ] Ensure destruction covers HSM/KMS, files, memory, caches, backups, and replicas.
- [ ] Apply separation of duties and dual control to sensitive actions.
- [ ] Audit all lifecycle transitions and critical operations.
- [ ] Periodically reconcile inventory with KMS/HSM and workloads.
- [ ] Map assurance to the exact NIST/FIPS revision and validation scope.
- [ ] Test state transitions, cryptoperiods, recovery, and destruction evidence.

## 37. Self-Check Questions

**1. What does NIST SP 800-57 provide guidance on?**

Managing key material, key states, cryptoperiods, protection, backup, recovery, and destruction.

**2. How do lifecycle phases differ from key states?**

Phases describe where a key sits in management workflows; states describe what a key is currently allowed to do and its trustworthiness.

**3. What are the core key states in the NIST model?**

Pre-activation, active, deactivated, compromised, and destroyed.

**4. What does pre-activation mean?**

The key has been generated or established, but is not yet permitted for cryptographic services.

**5. Can a deactivated key decrypt old data?**

Yes, if the recipient-usage period and policy still permit it.

**6. How does compromised differ from deactivated?**

Deactivated halts applying new protection; compromised means the key is no longer trustworthy and requires containment and incident handling.

**7. Why are registration and inventory necessary?**

To track key ID, owner, purpose, version, state, cryptoperiod, and dependencies.

**8. How does a generated key differ from an imported key?**

Generated keys are produced within the provider/boundary; imported keys bring key material in from an external source.

**9. What is a cryptoperiod?**

The time span during which a key is allowed to be used for a specific cryptographic purpose.

**10. How does originator-usage period differ from recipient-usage period?**

The originator period is for applying new protection; the recipient period is for processing previously protected data.

**11. Why doesn't rotation mean immediately destroying the old key?**

Historical ciphertexts, backups, or signatures may still depend on the old key.

**12. Does archiving mean a key can still be used to encrypt?**

No. Archiving generally retains a key for decryption/verification or recovery per policy.

**13. What risks do key backups introduce?**

Backups create additional copies of key material and require protection, access control, dual control, and auditing.

**14. When should a key be marked compromised?**

When there is evidence or sufficient suspicion per policy that key material or usage permissions have been exposed or are untrustworthy.

**15. Does revocation erase all exported key copies?**

No. Copies, caches, and backups must be handled, and keys/data rotated or re-encrypted based on risk.

**16. What locations must destruction cover?**

HSM/KMS, KeyStores, secret stores, memory/caches, backups, replicas, export packages, and temporary artifacts.

**17. Why is zeroization hard to prove in Java?**

The JVM/provider may create multiple copies in the heap, dumps, or internal memory; overwriting a single array does not erase all copies.

**18. What does FIPS 140-3 validation prove?**

It evaluates a cryptographic module within a specific scope and configuration, not the entire application.

**19. How does SP 800-130 relate to the key lifecycle?**

It provides a framework for designing a Cryptographic Key Management System.

**20. What evidence is required for lifecycle assurance?**

Policies, inventory, approvals, provider/module evidence, audited transitions, access reviews, recovery tests, and destruction records.

## 38. Conclusion

The NIST key lifecycle encompasses the entire journey of a key: defining purpose, generation or establishment, registration, distribution, installation, activation, storage, backup, usage, rotation, deactivation, archival, recovery, compromise handling, and destruction. The pre-activation, active, deactivated, compromised, and destroyed states define which operations are permitted at any given time.

Cryptoperiods must separate the time a key is used to apply new protection from the time it is needed to process previously protected data. Consequently, rotation, deactivation, and destruction are distinct decisions grounded in dependencies, retention, compromise risk, and recovery evidence. Assurance does not stop at picking standard algorithms: it requires policies, KMS/HSM controls, separation of duties, auditing, inventory, and operational evidence aligned with the applicable NIST/FIPS revisions.
