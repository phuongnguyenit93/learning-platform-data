# Key Management Policy

## 1. What Is a Key Management Policy?

A **key management policy (cryptographic key management policy)** is a set of verifiable rules answering: what types of keys the organization may create, who can operate on them, where keys are protected, what purposes they serve, when they must be rotated or disabled, and how compliance with those rules is demonstrated.

A system can use a strong encryption algorithm and still leak data if keys are embedded in source code, decryption permissions are overly broad, or keys are not revoked when personnel leave a project. Therefore, **data security depends on both the algorithm and the key management policy**.

This lesson belongs to the **Key Management Fundamentals** section of module `SECURITY_KEY_MANAGEMENT_FUNDAMENTALS`. The rules connect symmetric cryptography, asymmetric cryptography, digital signatures, KMS/HSM, envelope encryption, access control, and auditing throughout the lifecycle from generation, provisioning, storage, usage, and rotation to revocation and destruction.

After this lesson, learners will be able to:

- Distinguish a policy requirement from technical configuration or operational instructions.
- Identify owners, scopes, and operation permissions for each key type.
- Establish rules for each lifecycle stage, especially rotation, disabling, and destruction.
- Translate policies into enforcement controls, audit events, and evaluation criteria.

### 1.1. How Do Policies, Standards, and Procedures Differ?

| Tier | Question Answered | Example |
| --- | --- | --- |
| **Policy** | What must be guaranteed? | Private keys used for digital signing must be protected and never exported in plaintext. |
| **Standard** | Which technical mechanisms/limits satisfy the policy? | Signing keys are generated and used via an HSM or a KMS service supporting signing, using an algorithm on the approved list. |
| **Procedure / runbook** | Who acts, in what order, and how are errors handled? | Steps to create a key version, update the public key set for verifiers, monitor, and retire the old key. |

A statement like "rotate keys regularly" is not enough to operate. A policy needs to specify the **subject**, **responsible party**, **trigger conditions**, **actions**, **exceptions**, and **evidence of execution**. Specific durations depend on data classification, the system, regulatory requirements, threat model, and recovery capability; no single rotation interval fits every case.

## 2. Managed Objects and Protection Objectives

### 2.1. What Must Be Inventoried?

The policy covers all keys and cryptographic material that can affect the system's **confidentiality**, **integrity**, **authenticity**, or **verifiability**. A minimum inventory should list:

| Object | Role | Rules to Watch |
| --- | --- | --- |
| **DEK** (*Data Encryption Key*) | Symmetric key directly encrypting data | Generated randomly by a trusted cryptographic mechanism; minimize plaintext lifetime. |
| **KEK** (*Key Encryption Key*) | Key wrapping/encrypting DEKs | Managed in KMS/HSM; separate decryption permissions and version tracking. |
| **Asymmetric private key** | Digital signing, authentication, or decryption depending on algorithm | Avoid plaintext export if possible; separate `sign` permission from admin permissions; protect strictly. |
| **Public key / certificate** | Verifying signatures or encrypting to private key owner | Can be distributed publicly, yet provenance, integrity, expiration, and trust status must be ensured. |
| **Root or master key** | Protecting other key tiers | Very narrow access scope; strict recovery and privileged administration controls. |
| **Backup and recovery keys** | Restoring data/keys during incidents | Protected logically separately from the primary system; test recoverability periodically. |

Do not equate **cryptographic keys**, **passwords**, **API tokens**, and **application secrets**: all are secrets requiring governance, yet they have different generation, usage, rotation, and revocation methods. Cryptographic key policies must align with secret management and machine identity policies to avoid overlooking components that can grant key usage rights.

Each key or key version needs an inventory record, minimally containing `key_id`, `version`, type/algorithm, permitted purpose, owning system, environment, data classification, storage location, status, creation date, planned date to stop **new encryption/signing**, conditions under which **decryption/verification** remains allowed, approver, and link to audit logs. Never record plaintext key values in the inventory.

### 2.2. Threats the Policy Must Address

Common risks include: keys leaked via Git or logs; overly broad `decrypt` permissions; one key reused for multiple purposes; keys remaining active after an application retires; uncontrolled key copies in backups; key rotation incidents rendering legacy data unreadable; and compromised KMS admin permissions disabling or mass-deleting keys.

Notably, an HSM does not solve every risk on its own: if an application identity is compromised and remains allowed to call `decrypt` or `sign`, an attacker can abuse the **cryptographic service** even without extracting key material. Policies must protect keys, identities using keys, and administrative operations.

## 3. Foundational Principles of Policy

1. **Dedicated purpose:** keys may only be used for their approved purpose (encryption, decryption, signing, or verification); avoid reusing a single key across multiple purposes, services, or environments.
2. **Least privilege:** grant only the right operations on the right resources to the right identities; avoid wildcards or overly broad unnecessary admin privileges.
3. **Separation of duties:** key lifecycle administrators, key-using applications, and audit-evidence readers must have distinct permission scopes.
4. **Never expose key material:** prefer generating, storing, and executing operations inside KMS/HSM; forbid embedding plaintext keys in source code, config files, CI logs, tickets, or monitoring records.
5. **Defense in depth:** combine IAM, strong authentication, network boundaries, encryption in transit, access limits, and monitoring; do not rely on a single measure.
6. **Replacement and recovery planning:** before disabling/destroying a key, know which data requires it and verify recovery paths.
7. **Traceability:** every permission change and critical lifecycle event must be attributable to a principal, timestamp, resource, outcome, and corresponding change request.
8. **Time-bounded exceptions:** every exception must have a justification, approver, documented risk, compensating controls, and expiration date.

## 4. Defining Responsibilities and Permissions

An effective policy must state **who owns decisions** and **who executes**. The table below illustrates an assignment that can be adapted by organization:

| Role | Primary Responsibility | Boundaries to Maintain |
| --- | --- | --- |
| **Data/System Owner** | Classifies data, defines key purpose, approves access needs and change plans | Not automatically permitted to retrieve or export keys. |
| **Key Administrator** | Creates, labels, enables/disables, schedules rotation, configures key policies per process | Does not automatically have permission to view decrypted data or sign on behalf of apps. |
| **Service Identity** | Calls appropriate encrypt/decrypt/sign operations per business logic | Only uses permitted keys in the defined environment and context. |
| **Security/Compliance** | Approves algorithm standards, reviews permissions, monitors incidents, audits evidence | Log read permissions do not grant key usage permissions. |
| **Incident Responder** | Isolates, revokes permissions, replaces keys, and coordinates recovery on signs of compromise | Time-bounded emergency permissions, logged and reviewed post-incident. |

For example, `billing-prod` may be granted encrypt and decrypt permissions with a specific `prod` KEK. `analytics-dev` does not inherit that permission. Someone deploying an application may have permission to update the `key_id` reference config, yet still lack permission to delete the key.

For emergency (*break-glass*) accounts, require strong authentication, additional approval commensurate with risk, short access sessions, immediate alerts on activation, and post-event review. Rehearse this procedure before an actual incident occurs.

## 5. Policy Across the Key Lifecycle

A useful state model:

```mermaid
flowchart LR
    A[Proposal and approval] --> B[Create key]
    B --> C[Active]
    C --> D[Retire for new data/signatures]
    D --> E[Retain to decrypt/verify legacy data]
    E --> F[Destroy once criteria met]
    C --> G[Emergency disable]
    D --> G
    G --> H[Investigate, replace, recover]
    H --> E
```

This is a conceptual model; real KMS/HSM systems may use different state names. Distinguish **retiring from new encryption or signing**, **disabling all operations**, and **irreversible destruction**. They affect availability very differently.

### 5.1. Proposal, Classification, and Key Generation

Key creation requests must specify owner, consuming application, data type, purpose, environment, storage region if data residency applies, retention period, and key compromise response plan. An authorized person or group approves the request before generation.

- Generate keys using a cryptographically secure random number generator (CSPRNG) or KMS/HSM generation mechanism; never pick guessable strings, system time, `UUID`, or user passwords directly as encryption keys.
- Use algorithms, key sizes, and modes from the organization's approved catalog. For instance, application data encryption typically requires authenticated encryption like **AES-GCM**, where proper nonce/IV management is mandatory.
- Attach `key_id`, `version`, `owner`, `purpose`, `environment`, and `classification` at creation; enable auditing before granting usage permissions.
- If external key material must be imported into KMS/HSM, define the import channel, provenance verification, accountability, and export restrictions; by default, prefer keys generated inside the key management service.

### 5.2. Storage, Provisioning, and Usage

A **KMS** provides APIs, access control, and auditing for key operations; an **HSM** establishes a hardware protection boundary for supported operations and keys. Use KMS/HSM according to risk level, compliance obligations, operational capability, and required features; do not assume all providers share identical permission models or automated rotation support.

With **envelope encryption**, the policy should clearly state the key hierarchy:

```mermaid
flowchart TD
    K[KEK in KMS/HSM] -->|Wrap / unwrap| E[DEK]
    E -->|Authenticated encryption| D[Application data]
    S[(Storage)] --- C[Data ciphertext]
    S --- W[Encrypted DEK]
    S --- M[Key ID, version, nonce, and required metadata]
    D --> C
    E --> W
```

The typical flow is: the application asks the KMS to generate a DEK; uses the plaintext DEK **in memory and briefly** to encrypt data; stores the data ciphertext along with the KEK-wrapped DEK, KEK identifier, and algorithm metadata; and clears plaintext DEK references immediately upon completion if the environment permits. When decrypting, an appropriately authorized application asks the KMS to unwrap the DEK, then decrypts and verifies ciphertext authenticity. Never write plaintext DEKs to logs or disk.

For authenticated encryption like AES-GCM, ensure nonces never repeat under the same key per the mechanism's rules; verify the authentication tag before accepting plaintext. The policy must also specify secure transport, access limits, and memory/process controls because plaintext DEKs still exist at the point of use.

For **digital signing keys**, signing services may only call `sign` for approved payloads and scopes. Verification components use trusted public keys/certificates and must verify algorithm, key identifier, validity period, and trust chain/revocation status where applicable. The fact that a public key is not secret does not mean it can be accepted from an unauthenticated source.

### 5.3. Rotation and Version Transition

**Rotation** replaces the key or key version currently used for new operations. Policies should specify **two trigger types**:

- **Scheduled:** end of cryptoperiod (the authorized period to use a key for new cryptographic operations), standard updates, or internal intervals based on risk assessment.
- **Event-driven:** suspected key compromise, compromised service account, improper access permissions, algorithm deprecation, trust boundary changes, or loss of assured key control.

A safe rotation sequence typically proceeds in order: create new key/version -> test permissions and usage path -> switch **new encryption/signing** operations to the new version -> ensure old data/signatures remain readable/verifiable as long as needed -> migrate or re-encrypt if required -> retire and eventually destroy the old version once criteria are met. Rotation may require phased rollout across multiple applications, data consumers, and caches.

**Rotating a KEK does not mean data has been re-encrypted with a new DEK.** If the goal is simply changing the wrapping key, encrypted DEKs can be *rewrapped*, depending on KMS features and storage format. If a DEK leaked or the data encryption algorithm is flawed, consider generating a new DEK and **re-encrypting the data**, since rewrapping does not remediate exposure of the old DEK. Policies must distinguish these two objectives.

For JWT or document signing keys, publish the new public key before switching to signing with it, attach `kid`/version identifier to signatures, and retain verification capability for the old key until valid tokens/documents expire or are handled per policy. For signatures requiring long-term verification, retention of certificates and verification evidence may far exceed the active signing window.

### 5.4. Disabling, Revocation, and Compromise Response

When an incident is detected, procedures must distinguish:

| Action | Effect | Considerations |
| --- | --- | --- |
| **Revoke access permissions** | Blocks an identity from continuing to call key APIs | Often the fastest response when only a single identity is compromised. |
| **Disable/suspend key** | Blocks operations through the key management service | May prevent applications from reading active data; assess impact scope. |
| **Rotate/replace key** | Shifts new operations to a clean key | A compromised old key can still decrypt old ciphertexts if the attacker obtained both key and ciphertext. |
| **Re-encrypt/re-sign/re-issue** | Replaces affected encrypted data, signatures, or tokens | Must identify all affected assets and consumers. |
| **Revoke certificate/token** | Cancels or withdraws trust in a certificate/token via its mechanism | Must ensure verifiers actually check revocation status or expiration. |

Sample response sequence: capture signals and suspected identities -> scope affected keys and dependent data -> block permissions or pause risky operations -> create replacement key from a clean source -> switch applications to the new key -> re-encrypt/revoke tokens as needed -> verify access and recoverability -> record evidence, notify per rules, and close incident. Never permanently delete a key still needed for decryption before having a tested recovery plan.

**Note:** rotation does not erase a plaintext key copy an attacker already extracted. Revoking KMS calling rights also cannot claw back key material previously exported. The scope of exposed data must be assessed separately.

### 5.5. Retention, Backup, Destruction, and Cryptographic Erasure

Destruction timing must account for data retention periods, backups, audit needs, legal obligations, cross-application dependencies, and legacy signature verification requirements. Destroying a key to make data undecryptable (*cryptographic erasure*) is valid only when **every usable copy of the key** and associated recovery paths are controlled by design; lingering backups, replicas, exported keys, or caches can invalidate this assumption.

Before destroying, require data owner confirmation, an inventory of dependent assets, proof of data/key migration if needed, a waiting period aligned with platform recovery capabilities, and an operation record. If the provider offers a deletion timer, specify conditions for canceling a pending deletion during the waiting window and who is authorized to do so.

Backup/recovery policies must be tested: a system holding ciphertext backups but losing the KEK may be unable to restore data. Conversely, an unprotected KEK backup can nullify the entire point of data encryption.

## 6. Example: Drafting a Policy for a Customer Information Service

Suppose `customer-profile-prod` stores phone numbers and addresses, uses AES-GCM at the application layer, KMS manages the KEK, and envelope encryption manages DEKs. The decisions below are an **illustrative example** and must be tailored before applying to a real system.

| Item | Illustrative Policy Rule | Verification Evidence |
| --- | --- | --- |
| Ownership | Customer data team approves purpose and scope | Owner record and approval ticket. |
| Environments | Production and development use separate keys and permissions | List of `key_id`s, environments, and IAM configs. |
| Key generation | KEK created in KMS; DEK generated via KMS cryptographic mechanism; no plaintext KEK export | Key configuration and creation event. |
| Usage | Service identity has only required operation permissions on the designated KEK | Key policy/IAM policy and negative out-of-scope access tests. |
| Stored data | Store ciphertext, wrapped DEK, and necessary metadata; never store plaintext DEK | Record schema and logging inspection. |
| Rotation | E.g., review KEK every 180 days; rotate immediately on risk events; plan legacy data handling | Schedule, version records, and migration results. |
| Auditing | Log key admin operations and critical cryptographic requests at metadata level | Centralized logs, alerts, and audit queries. |
| Recovery | Rehearse reading back data from backups with authorized KEK access mechanism | Restore logs and sample decryption results. |
| Destruction | Delete KEK only after verifying no valid dependent ciphertexts remain | Deletion approval, inventory report, destruction event. |

### 6.1. A Config-Style Policy Description

The example below expresses *governance intent* so operations teams can translate it into guardrails or automated checks. It is **not** direct deployment syntax for any KMS provider; numbers and role names are illustrative only.

```yaml
policy_id: customer-profile-key-policy-v1
scope:
  service: customer-profile
  environment: production
  data_classification: confidential

ownership:
  data_owner: customer-data-team
  key_administrator: platform-security
  auditor: security-audit

encryption:
  data_algorithm: AES-256-GCM
  dek_generation: trusted-kms
  dek_storage: encrypted-only
  kek_storage: managed-kms
  kek_plaintext_export: forbidden
  separate_keys_per_environment: true

access:
  crypto_callers:
    - customer-profile-prod-identity
  minimum_permissions:
    - generate-data-key
    - decrypt-wrapped-data-key
  separate_key_administration: true
  emergency_access: time-bounded-and-audited

rotation:
  scheduled_review_days: 180  # Example, not a universal standard
  immediate_review_triggers:
    - suspected-key-exposure
    - unauthorized-key-use
    - algorithm-deprecation
  old_version_use: decrypt-existing-data-only
  destruction_requires: owner-approval-and-recovery-check

assurance:
  audit_events:
    - key-created
    - permission-changed
    - crypto-operation
    - key-rotated
    - key-disabled
    - key-destroyed
  never_log:
    - plaintext-keys
    - plaintext-customer-data
```

`scheduled_review_days` is a **review** cycle in this example, not automatically a mandatory key deletion date. When turning this into a real policy, add exact durations per key type, conditions allowing legacy data decryption, log retention rules, exception approvers, and recovery steps. Operations like `generate-data-key` or `decrypt-wrapped-data-key` must map to actual API names and IAM models.

### 6.2. Testing Policy with a Scenario

A developer accidentally grants `analytics-dev` decryption permission using the production KEK. Looking solely at the encryption diagram, the system still looks secure; yet the policy has been violated.

1. **Prevention:** IaC/IAM tests reject cross-environment grants and unapproved changes; automated checks periodically audit the list of principals holding `decrypt` permission.
2. **Detection:** permission-change logs record actor, timestamp, and KEK involved; alerts trigger on grants outside the approved identity allowlist.
3. **Response:** revoke the erroneous grant; query audits to see if that identity called decrypt; assess potentially exposed data; replace keys or re-encrypt if investigation requires.
4. **Recurrence prevention:** add tests on grant-creation paths and update policy approvals.

This scenario shows a policy needs **preventive controls**, **detective controls**, and **remediation procedures**. Simply writing "grant least privilege" in a document is not enough to protect the system.

## 7. From Policy Document to Measurable Controls

A well-run policy links each requirement to its corresponding blocking or verification mechanism:

| Policy Requirement | Enforcement or Verification Mechanism | Signals to Monitor |
| --- | --- | --- |
| Never store plaintext keys in repos/logs | Secret scanning, CI checks, logging rules, build reviews | Secret detections, blocked commit/build events. |
| No key sharing across environments | Separate KMS/IAM by environment, negative access tests | Cross-environment grants, denied requests. |
| No overly broad permissions | Resource- and action-scoped IAM/key policies; change approval | New grants, wildcards, orphaned accounts without owners. |
| Risk-based key rotation | Cryptoperiod inventory, replacement schedule, migration runbooks | Overdue review keys, old versions still encrypting new data. |
| Revoke on incident | Disable/revoke permission procedures, recovery drills | Detection and remediation latency, drill results. |
| Do not destroy while dependent data remains | Key-to-ciphertext dependency inventory, deletion approval, restore tests | Blocked deletion requests, unmigrated assets. |
| Auditability | Centralized logs, tamper controls on logs, viewer access limits | Log gaps, unattributed administrative events. |

When logging cryptographic operations, log only metadata sufficient for investigation such as identity, `key_id`, operation type, timestamp, outcome, request/correlation ID, and environment. Avoid logging plaintext, DEKs, or data contents. Logging frequency, retention duration, and monitoring capability should match risk and service capabilities; check real KMS logging limits.

Useful metrics include percentage of keys with valid owners, number of keys/permissions past review date, out-of-scope grants, unused yet still active keys, recovery drill outcomes, and response latency for suspected key compromise. Do not use "how many times we rotated" as the sole security metric: rotating constantly while losing decryption capability or failing to remediate compromised keys is still a failure.

### 7.1. Approval and Exception Process

A change or exception request should record: affected keys/systems, unmet policy requirement, technical/business rationale, risk, compensating controls, validity window, approver, return-to-compliance plan, and exception closure evidence. Example: a legacy system temporarily cannot switch KEKs without downtime; the exception lasts only until the approved migration window, accompanied by restricted permissions and extra monitoring.

A policy must also have a **version**, **issuer**, **effective date**, **review cycle**, and update process when technology, algorithms, or regulations evolve. If a policy exists in documentation while KMS/IAM configs remain un-updated, treat that as a gap to remediate.

## 8. Common Mistakes

| Mistake | Why Dangerous | Remediation |
| --- | --- | --- |
| "Using AES-256 is secure enough." | Fails to address keys stored in repos or unchecked decryption rights. | Combine key governance, IAM, logging, KMS/HSM, and lifecycle management. |
| Rotating KEK and claiming all data is now secure under the new key | DEKs or data may still be protected by older key layers. | Distinguish DEK rewrap from data re-encryption; check versions and dependencies. |
| Deleting keys as soon as new-usage dates end | Can make legacy data and backups undecryptable. | Separate *encrypt/sign period* from *decrypt/verify retention period*. |
| KMS administrators also holding all decryption permissions | Violates separation of duties, increases blast radius if account is compromised. | Separate roles and grant only required operations. |
| Revoking a signing public key immediately upon issuing a new signing key | Valid signatures/tokens created by the old key may fail verification. | Maintain an overlap period and verification retention policy. |
| Backing up only ciphertext | If the KEK or recovery rights are lost, backups may be useless. | Rehearse full restores including key access paths. |
| Logging decrypted content to make debugging easier | Exposes data and can defeat the purpose of encryption. | Log metadata, use test environments with synthetic data. |

## 9. Pre-Approval Self-Review Framework for Policies

An adequate key management policy must answer these questions:

- **Scope:** are all key types, environments, data classifications, and dependent systems listed?
- **Ownership:** does every key have a clear owner, approver, and operator?
- **Cryptography:** are purposes, algorithms, key generation methods, usage constraints, and approval standards clear?
- **Protection:** where are keys stored, can they be exported, how are secrets delivered to apps, and who holds `decrypt`/`sign` permissions?
- **Lifecycle:** are version transition rules, cryptoperiods, retention, disabling, destruction criteria, and recovery steps tested?
- **Incidents:** on suspected compromise, is there a way to isolate, replace, assess affected data, and revoke tokens/certificates?
- **Auditing:** which events must be logged, where is evidence stored, who may view it, and how are anomalous permissions or activities detected?
- **Enforcement:** are IAM guardrails, automated config checks, drills, and time-bounded exception mechanisms in place?

A sound policy does not merely describe how to keep keys secret. It coordinates **people, services, algorithms, data, versions, access permissions, and evidence** so systems remain secure and recoverable when keys must change or are suspected of compromise.
