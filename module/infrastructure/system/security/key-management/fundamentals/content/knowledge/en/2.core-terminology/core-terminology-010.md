# Key State — State of a Cryptographic Key

## 1. What Is Key State and Why Is It Important?

**Key state** describes **which lifecycle stage a cryptographic key is in and what kinds of operations are still permitted with that key**. In a secure key management system, state helps answer:

- Has a newly created key been authorized to encrypt or sign data yet?
- Can the key still be used to **protect new data** or is it retained solely to **read old data**?
- When a key is suspected of compromise, which operations must the system halt and how must already-protected data be handled?
- Can a suspended key be re-activated? Can a destroyed key be recovered?
- When KMS/HSM reports different states, how must applications interpret and handle them?

Imagine a payment service using an AES key in KMS to protect millions of records. After a **rotation**, the system creates a new key or version to encrypt subsequent records. The old key **is no longer used for new encryption**, yet remains needed to decrypt unmigrated data. If you label the old key "expired" and destroy it immediately, data access may be permanently lost.

Therefore, **key state is not simply an `enabled/disabled` flag**. It expresses the usage policy, recoverability, and risk of a key at a point in time. State must be combined with **access permissions, key purpose, validity period, version management, KMS/HSM, and auditing**.

> **Remember:** Key state answers *what condition the key is in*; policies and access permissions answer *who can do what*; cryptographic purpose answers *what the key may be used for*. An operation is valid only when **all** relevant conditions are satisfied.

## 2. Related Concepts to Distinguish

| Term | Meaning | Common Confusion |
| --- | --- | --- |
| **Key state** | Lifecycle state and usage conditions of a key/key version | Equating it with user permissions or a provider on/off toggle |
| **Key material** | Actual secret value of the key, such as symmetric key bits or private key | `Destroyed` metadata still existing does not mean key material still exists |
| **Key ID / alias** | Key identifier, or logical name pointing to a key | Changing an alias does not necessarily change key material |
| **Key version** | One version of key material managed inside a logical key group | Each version may have different usage periods and old-data handling conditions |
| **Cryptoperiod** | Time span a key is allowed to be used for specified cryptographic operations | Ending the new-ciphertext period does not mean old ciphertexts cannot be decrypted |
| **Key usage** | Permitted purpose/operations, like encrypt, decrypt, sign, verify, wrap, unwrap | `Active` state does not allow every operation |
| **Key policy / IAM** | Defines principals, actions, resources, and access conditions | A key in `Active` must still reject unauthorized identities |
| **Compromise** | Key has evidence or reasonable suspicion of exposure, unauthorized use, or loss of trustworthiness | Not just a temporary service outage |

A system may manage state at the **logical key level**, **key material version level**, or both. Design documentation must specify which object changes state. For instance, logical key `orders-data-key` remains active, while version `v1` may only decrypt old data and `v2` is selected for new encryption.

## 3. Common States in Key Lifecycle Models

Key lifecycle management models, notably the classification in the NIST SP 800-57 guidance family, describe the states below. **Not every KMS uses these exact names**; this is a conceptual understanding for designing policies and mapping to specific APIs.

### 3.1. Pre-activation

The key has been **generated or imported into the system** but is not yet ready for business use. It may still require verifying the key generation source, confirming the owner, configuring policies, distributing public keys, or waiting for the effective start date.

- **Should do:** Assign owner/custodian, verify algorithm type and purpose, configure least-privilege permissions, test integration flows within permitted scope.
- **Should not do:** Use the key to encrypt or sign production data before activation approval.
- **Example:** A private key for signing releases is generated in an HSM, yet is only permitted to sign after the associated certificate is issued and the release process is approved.

### 3.2. Active

The key has been activated and is within the period permitted for its **defined cryptographic purpose**, such as protecting new data, decrypting old data, or signing messages. `Active` does not mean "anyone can use it": each request must still pass IAM/key policy, context constraints, algorithm, and usage purpose checks.

- Symmetric encryption keys may be granted `Encrypt` and `Decrypt` permissions per business logic.
- Signing private keys may be granted `Sign`; corresponding public keys are typically used to `Verify`.
- Key-wrapping keys (KEK) may be used to `Wrap/Unwrap` DEKs per envelope encryption policy.

### 3.3. Suspended

The key is **temporarily unused** for some or all operations pending investigation or incident handling. The core meaning is **potential to resume operation** if verified safe and approved.

For example, the system detects anomalous decryption requests, so it temporarily suspends key usage permissions and investigates. If the cause was only a configuration bug causing no key exposure, the organization can return the key to `Active` after verification. If there is evidence or reasonable suspicion of key compromise, handle it under `Compromised`; do not automatically re-enable.

In KMS products, `Disable` typically blocks key usage and can be re-enabled, yet **an API's `Disabled` is not always an exact equivalent of the lifecycle model's `Suspended`**. Check product semantics.

### 3.4. Deactivated

The key has finished the phase permitted to **create new cryptographic protection** (e.g., no more new encryption or new signing). Depending on purpose and policy, the key may still be retained to **process previously protected information**: decrypting old ciphertexts, unwrapping old data keys, or verifying historical data/signatures.

For example, after rotating an encryption key from `v1` to `v2`, `v1` becomes a version serving only old data. If the system still has a backup encrypted with `v1`, decryption capability must be maintained per retention rules until no dependencies remain.

**Do not assume every KMS allows `Decrypt` while a key is in `Disabled` state.** Some providers block all cryptographic APIs if a key is disabled. The `Deactivated` lifecycle state may need to be implemented using **restricted usage permissions on a version kept enabled**, or an equivalent platform mechanism.

### 3.5. Compromised

Confidentiality or trustworthiness of the key **can no longer be guaranteed**. This can occur when a private key is stolen, a symmetric key leaks via logs, an identity with signing permission is hijacked, or evidence shows the key was used outside permitted scope.

- **Stop trusting the key** to protect new data; isolate permissions and flows at risk of abuse.
- **Assess affected data, ciphertexts, signatures, and child keys**; generate and distribute replacement keys.
- **Preserve audit evidence**, investigate exposure scope and timeframe; consider rewrapping or re-encrypting necessary data.
- For private keys tied to certificates, consider **revoking the certificate** and updating certificate status-checking mechanisms per PKI policy.

`Compromised` carries a more severe security meaning than `Suspended` and `Deactivated`. Never treat resolving a system incident or toggling a KMS flag back on as sufficient to "prove" a leaked key has become safe again. Recovery workflows usually focus on new keys and handling blast radius.

### 3.6. Destroyed

Key material has been destroyed per applicable mechanisms, typically to prevent using or recovering the key. **Metadata, identifiers, approval history, and audit logs** may still be retained for auditing, yet one must not infer the key remains usable.

For symmetric keys encrypting data, if all copies of key material and recovery paths are genuinely destroyed, data decryptable only via that key **loses the ability to be decrypted by that key**. This is why backups, archived data, and legal requirements must be checked prior to destruction.

Asymmetric keys have a difference: **destroying the private key does not delete the public key**. Recipients can still check historical signatures with the public key and related evidence, though verification results must also weigh certificate status, signing time, and trust policy.

### 3.7. Destroyed-compromised

Some models separately track the state **destroyed after having been compromised** to preserve risk history. No key material remains to be used, yet destroying the key **does not erase the consequences** of prior key exposure: unauthorized decrypted data or forged signatures may still exist.

This state is useful for post-incident impact assessment and auditing; KMS platforms may simply store a destroyed state with a **compromise flag/record** rather than providing a separate state name.

### Summary Table of States

| Conceptual State | Create New Ciphertext/Signature | Process Already-Protected Data | Can Return to `Active`? | Operational Meaning |
| --- | --- | --- | --- | --- |
| **Pre-activation** | Not yet | Not for business use | Yes, after activation approval | Key preparation |
| **Active** | Yes, if policy permits | Yes, if policy permits | Currently active | Use for intended purpose |
| **Suspended** | Paused | Paused or restricted | Conditionally, after verification | Investigating or temporary lock |
| **Deactivated** | No | May be permitted for old data | Typically does not return to protect new data if cryptoperiod ended; policy-dependent | Retired from new use, keeping old-read capability |
| **Compromised** | No | Process only per incident response, do not trust by default | Should not be reactivated | Replace and remediate impact |
| **Destroyed** | No | Cannot use destroyed material | No | Key material destroyed |
| **Destroyed-compromised** | No | Cannot use destroyed material | No | Destroyed with incident record kept |

*Table reflects principles.* KMS APIs, remaining key copies, certificate status, actual permissions, and internal regulations determine exactly which operations remain possible. For old data, never equate **decryption** with **signature verification using a public key**.

## 4. State Transition Diagram

The following diagram shows **a conceptual lifecycle model**; it is not the mandatory state transition command set of a specific KMS:

```mermaid
flowchart LR
    P[Pre-activation] -->|Approved activation| A[Active]
    A -->|Temporary suspension| S[Suspended]
    S -->|Verified safe, approved| A
    A -->|End of new-use phase| D[Deactivated]
    S -->|Retire| D
    A -->|Compromise detected| C[Compromised]
    S -->|Compromise detected| C
    D -->|Compromise detected| C
    D -->|No dependencies, approved destruction| X[Destroyed]
    C -->|Destroy material, keep record| XC[Destroyed-compromised]
    P -->|Destroy before activation| X
```

Three notes when reading the diagram:

1. **Not every path is reversible.** `Suspended → Active` can happen after resolving a non-exposure error. `Destroyed → Active` is impossible if material was genuinely destroyed.
2. **Compromise is security intelligence.** Providers may represent it with alerts, investigation labels, and disabled states simultaneously; there is not necessarily an API value named `Compromised`.
3. **State transitions must not sever dependencies.** Before `Deactivated → Destroyed`, review ciphertexts, wrapped DEKs, backups, archive data, certificates, and recoverability.

## 5. How Does State Affect Cryptographic Operations?

Operations do not have completely identical lifecycles:

| Operation | When Key Is Used to Create New Protection | When Key Is No Longer Used for New Data |
| --- | --- | --- |
| `Encrypt` | Create new ciphertexts with currently permitted key/version | Switch to new key; do not continue encrypting with deactivated key |
| `Decrypt` | Decrypt data per granted permissions | May need to keep decrypting old ciphertexts with old version, if still retained under policy |
| `Sign` | Create new signatures with currently valid private key | Stop creating new signatures with retired or suspected-compromised private key |
| `Verify` | Check signatures with corresponding public key | May need to verify historical signatures; depends on certificate, signing time, and trust level |
| `Wrap` | Use KEK to wrap new DEKs | Use new KEK to wrap new DEKs or rewrap |
| `Unwrap` | Unwrap DEK per permissions | May need old KEK/version to read DEKs of stored data |

A key usage permission check should follow the **principle of intersecting conditions**:

```text
ALLOWED =
    authenticated_identity
    AND iam_and_key_policy_permit
    AND valid_key_purpose
    AND state_permits_operation
    AND valid_validity_period
    AND valid_resource_scope_context
```

This is a **logical model for design**, not a specific provider's policy syntax. Specifically, never build applications around a simplistic rule `if key.state == ACTIVE then allowAll()`: if the key is a signing key, `Decrypt` permission makes no sense; if the key is `Active` yet the caller lacks permission, the system must deny.

## 6. How Does Key State Differ from `Enabled`, `Disabled`, `Pending deletion`, `Revoked`?

KMS/HSM providers and PKI systems have **their own operational state names**. They are useful yet cannot mechanically replace conceptual lifecycle states.

| Commonly Seen Label | Common Meaning | What to Check During Integration |
| --- | --- | --- |
| **Enabled** | Key can be processed by the service for requests when permissions and policies are valid | Does not mean the key may be used for every business case or every version |
| **Disabled** | Temporarily blocks one or more operations using the key | May block **even decrypting old data**, differing from `Deactivated` needs |
| **Pending deletion / Scheduled destruction** | Key is scheduled for destruction after a waiting period | Often has usage restrictions and a cancellation window; must verify product behavior |
| **Destroyed / Deleted** | Key material was destroyed or object no longer exists | Distinguish deleting metadata, deleting material copies, and deleting aliases; recovery capabilities may vary |
| **Revoked** | A grant, certificate, or trust status has been revoked | Revoking a certificate does not delete a private key; removing a grant does not destroy a key |
| **Expired** | A deadline has passed: certificate, imported key, grant, or cryptoperiod | Must know **which object's deadline** and which operations are affected |

**Example:** An application loses `Decrypt` permission because an IAM policy was edited while the key remains `Enabled`. This is a **permission change**, not necessarily a **key state change**. Conversely, a `Disabled` key in KMS may block all identities, including those originally granted `Decrypt`. In a PKI system, a revoked certificate changes trust evaluation for related signatures without necessarily changing the ability to run the algorithm with the public key.

When integrating with a real platform, engineering teams must write a mapping table from **business key state** to **API state**, granted permissions, and required actions. Never infer semantics solely from a field named `state` or `status`.

## 7. Key State in Key Rotation and Envelope Encryption

### 7.1. Rotation Does Not Mean Immediately Destroying the Old Key

Suppose an application uses DEKs to encrypt records with AES-GCM, then uses a KEK in KMS to **wrap DEKs** before saving. This year the system moves from KEK version `v1` to `v2`.

| Point in Time | `v1` | `v2` | Consequence |
| --- | --- | --- | --- |
| Before rotation | Active, wraps/unwraps DEKs per policy | Does not exist yet | New data depends on `v1` |
| After changing version used for new wrapping | No longer used to wrap new DEKs; **still needs ability to unwrap old DEKs** | Active, wraps new DEKs | New data uses `v2`; old data still depends on `v1` |
| After rewrapping/re-encrypting old data and testing backups | Can stop maintaining old DEK unwrapping if no dependencies remain | Active | Full recovery paths must be verified |
| Past retention with no confirmed dependencies | Can proceed to Destroyed per approval | Active | Irreversible destruction if material is genuinely destroyed |

**Note:** Some KMSs perform rotation internally and automatically select the right version to decrypt old ciphertexts. Other systems require applications to manage key IDs/versions and rewrap DEKs. Never assume `Decrypt` will always work on all old keys when enabling rotation.

### 7.2. Distinguishing Rotation from Rewrap and Re-Encryption

- **Rotation:** Changing the key or key material used for subsequent operations; the old key may still be needed to read old data.
- **Rewrap:** Unwrapping DEKs protected by an old KEK and rewrapping them with a new KEK (via a secure process); **does not necessarily re-encrypt all data ciphertexts**.
- **Re-encryption:** Decrypting and then re-encrypting data with a new DEK/key when needed; impact scope and cost can be higher.

If an old KEK is **compromised**, merely pointing an alias to a new KEK does not guarantee old data is protected. You must evaluate which DEKs the old KEK could open, who accessed wrapped DEKs and ciphertexts, and then decide the scope of rewrap/re-encrypt, identity changes, and incident handling.

### 7.3. Signing Keys Also Have Historical Data

A private key `signing-v1` was used to sign releases. When switching to `signing-v2`, **stop creating new signatures** with `v1`, yet users still need to verify old signatures. Public key material, certificates, trust chains, and related timestamp info must be retained per business requirements. If private key `v1` is compromised, evaluating trust of historical signatures becomes complex: you must weigh suspected compromise time, timestamp evidence, and certificate revocation checking rules.

## 8. A Safe State Transition Process

State should not be changed by an unapproved manual action, especially when that change removes the ability to read data.

1. **Define request:** Key owner specifies key/version, current state, target state, reason, dependent systems, and data.
2. **Impact analysis:** Key custodian and system owners identify active operations, old ciphertexts, backups, services, and DR regions dependent on it; estimate outage risk.
3. **Policy check:** Review IAM/key policies, algorithms, cryptoperiod schedules, retention, multi-party approval requirements, or legal conditions.
4. **Approval and planning:** Choose transition schedule, monitoring, verification steps, and rollback path if still possible. Irreversible actions require higher control levels.
5. **Execute with proper admin identity:** Custodian applies changes in KMS/HSM, updates permissions or routing to the new version per runbook; avoid giving application identities permission to alter state themselves.
6. **Practical verification:** Verify permitted operations still work, operations that must be denied are blocked, old data and backups remain decryptable as intended, and all changes are logged.
7. **Update inventory and post-check:** Record final state, timestamp, approver, executor, reason, test evidence, and next review/destruction schedule.

**Emergency exception:** When key compromise is suspected, custodians or incident responders may need permission for **immediate isolation** to halt abuse per pre-approved procedures. Afterward notify the owner, preserve evidence, and plan key replacement. Waiting for full normal approval rounds before blocking dangerous access can escalate damage.

### What Should a Key State Ledger Store?

A metadata record (containing no secret key material) can be represented as:

```yaml
keyId: payment-kek
version: v1
purpose: wrap-and-unwrap-data-keys
environment: production
lifecycleState: deactivated
providerOperationalState: enabled
allowedUse: unwrap-existing-data-keys-only
newEncryptionVersion: v2
owner: payment-platform-owner
custodian: security-platform-team
stateChangedAt: "2026-11-28T02:00:00Z"
changeReference: CHG-EXAMPLE-001
dependenciesReviewed: true
retentionReviewDue: "2027-06-01"
```

This is an **internal data model example**, not a directly applicable KMS configuration. The conceptual `deactivated` state can coexist with the operational `enabled` flag **if** actual permissions prevent wrapping new data while still allowing unwrapping old DEKs. Merely writing `allowedUse` in an inventory does not create a guardrail on its own; conditions must be enforced through policies, configurations, and testing.

## 9. Who Is Responsible for Key State?

| Role | Typical Responsibilities |
| --- | --- |
| **Key owner** | Decides purpose, cryptoperiod, requirements to keep old decryption/signatures; approves state transitions per policy; accepts and reports business risk |
| **Key custodian** | Executes state transitions in KMS/HSM, manages permissions and versions, maintains audit logs, verifies availability and recoverability |
| **Key user (application)** | Only invokes permitted cryptographic operations; handles key-not-ready/blocked errors; migrates to new versions per process |
| **Security/incident responder** | Assesses suspected compromise, coordinates isolation, investigates unauthorized usage scope, and requests key replacement |
| **Auditor** | Checks approval chains, state history, separation of duties, and evidence that keys are not used outside policy |

Separating permissions for **deciding state**, **executing changes**, **using keys**, and **auditing** reduces the risk of one individual self-approving, opening permissions, and misusing keys. In sensitive situations such as destroying root keys, changing broad-access policies, or special key material import/export, two people (**dual control**) may be required.

## 10. Common Mistakes and Their Impact

| Mistake | What Can Happen | Prevention |
| --- | --- | --- |
| Treating `Active` as sufficient for all operations | Applications or users gain excessive permissions, e.g., self-`Sign` or `Decrypt` | Also check identity, IAM/key policy, purpose, context, time |
| Treating `Deactivated` identically to KMS `Disabled` | Old key is completely blocked; applications cannot decrypt stored data | Design old-decryption permissions suited to the product; test before changing state |
| Rotating and immediately destroying the old version | Cannot read records, archives, or backups still depending on the old version | Build dependency inventory, test restore/rewrap, check retention |
| Allowing `Suspended → Active` without investigation | Re-enables a compromised key or hijacked access | Have criteria and approval for re-enabling; treat compromise as a distinct event |
| Only changing an alias and assuming the key was replaced | Old material still exists and can continue protecting/decrypting data | Track key ID, version, cryptoperiod, and actual permissions |
| Confusing certificate `Revoked` with private key destruction | Private key can still be abused to sign, while verifier behavior varies | Address key material, certificate trust mechanisms, and signing permissions together |
| Trusting `Destroyed` state without checking copy scope | Copies of key material persist elsewhere; or data is irreversibly lost | Control copies, destruction evidence, test recovery prior to destruction, and review backups |
| Not storing state history | Hard to prove who activated, suspended, changed versions, or destroyed keys | Admin logs, approvals, timestamps, reasons, and independent reviews |

## 11. Design and Operations Checklist

Before operating a production key, the engineering team should confirm:

1. Are **key states defined at the key level or version level**, along with a state transition diagram and forbidden rollbacks?
2. Are **lifecycle states** separated from **KMS/HSM state flags**, IAM permissions, aliases, and certificate status?
3. Is it clearly defined when a key may **encrypt/sign new data** versus when it may only **decrypt or verify old data**?
4. When a key transitions from `Active` to `Suspended` or `Compromised`, does the system properly block usage flows, alert, and preserve evidence?
5. Does rotation preserve processing of data protected by **old versions**, and has backup restore been tested?
6. Before `Destroyed`, has the owner confirmed zero remaining dependencies, retention, legal hold, and has the custodian verified recoverability?
7. Are there sufficient audit logs to determine **who requested, who approved, who executed, what state changed, when, and why**?

### Remember

**Key state is the language describing a key's lifecycle and trust level.** `Pre-activation` prepares for use, `Active` serves permitted operations, `Suspended` pauses temporarily, `Deactivated` ends protection of new data while potentially continuing to serve old data, `Compromised` triggers risk remediation, and `Destroyed` indicates key material has been destroyed. During implementation, this model must be mapped to actual **KMS/HSM** behavior, access permissions, key versions, and **auditing** requirements; especially protect valid data decryption capability during **rotation, revocation, and key destruction**.
