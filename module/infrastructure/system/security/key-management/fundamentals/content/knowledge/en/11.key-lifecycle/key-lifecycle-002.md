# Active state

> **Chapter:** Key lifecycle  
> **Module:** SECURITY_KEY_MANAGEMENT_FUNDAMENTALS — Cryptographic Key Management Fundamentals

## 1. What is the Active state?

The **Active state** is the state in the **cryptographic key lifecycle** in which a key has been generated, provisioned, verified, and **authorized by the system for specified cryptographic operations**. In other words, the key does not merely exist as bytes or a KMS/HSM object; it has entered the phase where it can actually be used according to **policy, purpose, and validity period**.

For example, a KEK (Key Encryption Key) version is generated in KMS today but only begins wrapping DEKs (Data Encryption Keys) starting tomorrow. Before that time, the KEK may be in the **pre-active** state; once the system verifies all prerequisites, the KEK transitions to **active**. When rotating to a new KEK, the old version may stop wrapping new DEKs while still being used to unwrap existing DEKs, depending on policy.

**Active does not mean "anyone can use it" or "it can be used for anything."** An operation should only be permitted when all of the following are satisfied simultaneously:

1. The state of the **exact key/key version** permits that operation.
2. The **key usage** and algorithm are appropriate.
3. The request time falls within the permitted **cryptoperiod** for that operation.
4. The calling principal has **IAM/KMS/HSM permissions** and corresponding business permissions.
5. No blocking condition exists, such as **key compromise, suspension, revocation, exceeded usage limits**, or another security policy.

Concrete example: **ACTIVE + a service account's `Encrypt` permission** is still insufficient to encrypt another tenant's data if the business layer forbids it; likewise, the ACTIVE state does not automatically turn a key dedicated to **`SIGN`** into a key allowed to **`DECRYPT`**.

### Learning objectives

- Define the Active state and its position among **generation, provisioning, usage, rotation, revocation, and destruction**.
- Distinguish Active from **Pre-active, Suspended, Deactivated, Compromised, and Destroyed**, while understanding that naming depends on the system.
- Understand the relationship between **key state, cryptoperiod, usage policy, key version, IAM, and key material**.
- Design **new encryption / old data decryption** and **new signing / old signature verification** operations without downtime during rotation.
- Implement a pre-operation policy check model in Java 17 and recognize the limitations of an illustrative model.

## 2. The Active state in the key lifecycle diagram

A key management lifecycle typically includes milestones for key generation, placement into secure storage, permissioning, activation, usage, rotation, retirement, incident response, and destruction. **Specific state machines are not identical** across standards, KMS/HSMs, and applications, so the following diagram is a **conceptual model**:

~~~mermaid
flowchart TD
    NEW[Created / Generated] --> PRE[Pre-active]
    PRE --> ACT[Active]
    ACT --> SUS[Suspended]
    SUS -->|Only when recovery conditions are met| ACT
    ACT --> DEACT[Deactivated]
    DEACT --> DEST[Destroyed]
    ACT --> COMP[Compromised]
    SUS --> COMP
    DEACT --> COMP
    COMP --> DEST
~~~

### Meaning of each state

| State | Cryptographic business meaning | Behavior to consider |
| --- | --- | --- |
| **Created / Generated** | Key material or key object was just created | Not automatically granted permission for real data |
| **Pre-active** | Prepared, awaiting activation or approval | Do not create newly protected content before the activation time |
| **Active** | Usable for **permitted tasks and timeframes** | Enforce controls by usage, IAM, cryptoperiod, and quotas |
| **Suspended** | Temporarily paused during investigation or pending remediation | Typically denies sensitive operations; restored only after approval |
| **Deactivated** | No longer used for creating new protections | May allow processing old data per policy and platform capability |
| **Compromised** | Known/suspected that the secret is no longer protected | Stop trusting per policy; investigate, replace key, handle dependent data |
| **Destroyed** | Key material has been destroyed per procedure | Cannot use that key anymore; evaluate impact on backups/old data |

**Technical note:** some KMS platforms only have states like `Enabled`, `Disabled`, `PendingDeletion`, `Deleted`, or other state variants; the **Active** state in this lesson is a **lifecycle policy** concept. Do not automatically translate those terms one-to-one into the standard states of every cloud provider.

In some designs, **deactivated** still allows verifying old signatures with a public key or decrypting old data with a retired key. In other designs, a KMS "disabled" state blocks **all APIs**; in that case, to decrypt old data, there must be a mechanism to maintain a readable version or a **rewrap/re-encrypt** plan before full disablement.

## 3. Key activation: from pre-active to active

Transitioning to Active is a **governance decision**, not merely renaming a field in a database. Before allowing a key to process real data, the system needs to verify prerequisites.

### 3.1. Activation conditions

| Check group | Questions to answer |
| --- | --- |
| **Generation source** | Was the key generated by a trusted CSPRNG/KMS/HSM with the right length and algorithm? |
| **Purpose** | Is the key intended for `ENCRYPT`, `DECRYPT`, `WRAP`, `UNWRAP`, `SIGN`, `VERIFY`, or key agreement? |
| **Ownership** | Are owner, system, environment, tenant, and administrative roles identified? |
| **Identification** | Are key ID, version, and lookup/alias rules clearly established? |
| **Timeframes** | Are `activationAt`, `newUseUntil`, legacy data processing window, and retention appropriate? |
| **Permissions** | Do IAM/KMS policies and application permissions follow least privilege? |
| **Recovery** | For keys serving long-lived data, have backups, key archives, and key-loss plans been verified? |
| **Monitoring** | Are audit events, usage metrics, and anomaly alerts in place? |
| **Approval** | Has the state change been approved/recorded by an authorized principal? |

Not every key requires a manual approval workflow. TLS session keys can be generated and activated automatically during the handshake; KEKs protecting enterprise data may have more tightly controlled rotation and permissioning workflows.

### 3.2. Activation does not increase key strength

If a DEK was generated from `Math.random()` or weak entropy, switching `PRE_ACTIVE` to `ACTIVE` **does not turn it into a strong key**. The Active state only confirms operational readiness; the quality of cryptographic material must be ensured from **generation**.

Similarly, an RSA/ECDSA private key in the Active state that sits in logs or Git is a **compromised or exposed key**, not "safe" because KMS metadata shows Enabled.

## 4. What is permitted while a key is Active?

An Active key must be controlled according to its **specific purpose**. Even under the same term Active, key groups have very different operational models.

| Key type | Operations that may be permitted in Active | What must not be inferred |
| --- | --- | --- |
| **Symmetric DEK** | Encrypt new data and decrypt authorized data | Permission to read every record/tenant just by holding the DEK |
| **KEK in KMS** | Wrap/unwrap DEKs per IAM and policy | Permission to export raw KEK or use it for signing |
| **Digital signing private key** | Create new signatures per role/cryptoperiod | Verifier also needs `Sign` permission or the private key |
| **Verification public key** | Verify signatures associated with the right signer and trust policy | A valid signature means the transaction is legally valid |
| **RSA decryption private key** | Decrypt secrets/unwrap keys per permissions | Can be substituted for an RSA-PSS signing key |
| **PSK / HMAC key** | Authenticate or derive per designated protocol | Safe to share one common key across all tenants |
| **TLS session key** | Protect traffic of the current connection/epoch | Can keep traffic keys forever or reuse for databases |

### 4.1. Key usage permission ≠ business permission

Suppose an API has permission to call `Decrypt` in KMS. The API must still check **whether the user is authorized to read that order**. KMS authenticates the workload and key policy; the application layer evaluates **owner/tenant, resource, purpose, and request**. Omitting application authorization turns holding a valid DEK/KEK into a way to cross data boundaries.

### 4.2. Active does not mean Active forever

Even while in the Active state, a key can still be constrained by:

- **Usage count/data volume:** e.g., record limits, nonce limits, or cryptographic operation counts per algorithm.
- **Start/end times:** policy may stop creating new protections before the actual state transition.
- **Algorithm and usage:** restricted to AEAD, signing, unwrapping, or approved purposes only.
- **Environment boundaries:** staging keys must not be used in production.
- **Incidents:** suspected key exposure may trigger emergency blocking before the system fully synchronizes state.

**Do not rely on a single `isActive=true` flag** to decide whether to permit an operation.

## 5. Active state and cryptoperiod

**Cryptoperiod** is the time span during which a key is authorized for **a defined set of cryptographic operations**. The Active state is usually closely tied to the cryptoperiod, but is **not synonymous with the entire lifespan** of the key.

For many key types, it is necessary to distinguish:

- **Originator-usage period:** the period during which the key is allowed to **create new protections**, such as encrypting new records, signing new documents, or wrapping new DEKs.
- **Recipient-usage period:** the period during which it remains allowed to **process previously protected objects**, such as decrypting old data, unwrapping old DEKs, or verifying historical signatures per policy.
- **Retention / archival period:** the period required to maintain auditability, recovery, or evidence preservation; this can be longer than the period for creating new protections.

~~~text
Time ---------->

Pre-active     Active: create new protection     Retired/Deactivated     Destroyed
    |                 |                                 |                  |
    +----activation---+---------newUseUntil-------------+------------------+
                      |                                 |
                      +------ process old data -------->|----oldUseUntil---+

Note: the timeline above is illustrative. Milestones are defined by policy.
~~~

### Example timeline

A KEK version `kek-v4` is activated on **2026-12-01** to wrap new DEKs. Starting **2027-03-01**, `kek-v5` takes over new wrapping; `kek-v4` is retained only to unwrap previously wrapped DEKs during migration. Only after all relevant DEKs and backups have been handled are unwrap permissions closed and the old key material considered for destruction.

These dates are **design examples**, not a standard duration applicable to every KEK. A KMS mechanism might not support separating `Wrap` and `Unwrap` by state; applications must combine IAM, aliases/versions, and migration plans matching provider capabilities.

### Do not equate expiration with losing decryption capability

If a key has passed its originator-usage period, we **should not continue encrypting new data** with that key. However, **immediately deleting the key material** can render old ciphertexts and backups unrecoverable. The decision to destroy a key must be based on dependent data, retention, recovery, and risk assessment.

Conversely, if a key is **compromised**, you cannot simply keep all decrypt/sign permissions open until the end of retention: incident response, isolation, key replacement, and special handling for old data are required.

## 6. Active version, alias, and rotation

In systems storing multiple key versions, there is usually a **preferred version for new operations**. However, **primary/current version** and **Active state** are not the same concept.

| Term | Meaning |
| --- | --- |
| **Key ID** | Logical identifier to locate a key within a domain |
| **Key version** | Specific version of key material |
| **Active state** | Version permitted for operations under policy |
| **Primary/current** | Version selected **by default** for a type of new operation |
| **Alias** | Reference name that can point to a key/version or managed object depending on the provider |
| **Retired/deactivated** | Not used to create new protections; may still process old data per policy |

**Multiple versions can remain permitted for decryption** while only one version is selected for **new encryption**. This is very common in safe rotation.

~~~mermaid
sequenceDiagram
    participant App as Application
    participant Registry as Key metadata / policy
    participant KMS as KMS/HSM
    participant DB as Data store
    App->>Registry: Get active version for ENCRYPT_NEW
    Registry-->>App: key-v2
    App->>KMS: Encrypt/Wrap with key-v2 and permissions
    KMS-->>App: Ciphertext or wrapped DEK
    App->>DB: Store ciphertext + keyVersion=key-v2
    DB-->>App: Read old ciphertext + keyVersion=key-v1
    App->>Registry: Check DECRYPT_OLD policy for key-v1
    Registry-->>App: Permitted within recipient period
    App->>KMS: Decrypt/Unwrap using key-v1 per permissions
    KMS-->>App: Result if policy allows
~~~

**Do not decrypt old ciphertext using the "active alias" if it currently points to a new key.** Payloads must store **key ID/version**, algorithm, nonce/tag, and necessary metadata; then select the **exact version** to process. With KMS platforms offering internal versioning, use the provider's native version identification mechanism rather than inferring from alias names.

### Low-disruption rotation path

1. **Create new:** generate `key-v2` in the appropriate protection boundary; in pre-activation state.
2. **Approve and grant permissions:** validate metadata, policy, IAM, and applications' ability to read key versions.
3. **Activate:** allow `key-v2` to perform new protection operations once prerequisites are met.
4. **Switch primary:** all **new encrypt/wrap/sign** tasks begin using `key-v2`.
5. **Stop new creation with `key-v1`:** move `key-v1` out of the originator-usage period while retaining legacy operations per policy.
6. **Migration:** rewrap DEKs, re-encrypt data, or adjust signature verification mechanisms if required.
7. **Recovery verification:** verify snapshots, backups, infrequently accessed data, and rollback flows.
8. **Close and destroy:** only when no dependencies remain and approval is obtained, revoke remaining permissions and destroy key material.

**Do not treat swapping an alias as the entire rotation.** If an alias changes while applications still cache the old key version, in-flight requests remain, or permissions to call KMS with the old ID persist, the system can continue generating new ciphertexts under the old key. Requests during the transition period must be observed and handled.

## 7. How do Suspended, deactivated, and compromised differ from Active?

### 7.1. Suspended: temporary halt for verification

An Active key may be **suspended** when investigating configuration, suspected authorization issues, or anomalous signals insufficient to confirm key exposure. Suspended usually means **no new cryptographic operations under conservative policy**, until an authorized party permits restoration.

Restoration **SUSPENDED → ACTIVE** should only be permitted after verifying prerequisites, assessing risk, and recording approval. Do not automatically re-enable because "a timeout expired" if the root cause has not been resolved.

### 7.2. Deactivated: stop creating new protections

A **deactivated** key may still remain valuable for:

- **Decrypting/unwrapping data previously encrypted/wrapped** with that key version.
- **Verifying historical signatures** using a public key bound to an identity with a time-based verification policy.
- **Restoring backups** within authorized scope.

However, these operations **are not universal defaults across all KMS services**. Some providers reject all operations when a key is Disabled; in that case, applications must apply a separate state mechanism or migrate data beforehand.

### 7.3. Compromised: risk changes fundamentally

When a private key or secret key is **exposed or credibly suspected of exposure**, the key must be treated as compromised and **no longer trusted** for related tasks; prioritize isolation, permission revocation, key replacement, and assessment of affected ciphertexts/signatures/PSKs.

**Do not transition COMPROMISED → ACTIVE merely by flipping a flag back on.** If the earlier alert is confirmed to be a false positive, an explicit incident/approval procedure is required; under many policies, a key considered exposed is **never reused** and is replaced by a new key.

**Digital signatures are a special case:** the public key may still be retained to check historical signatures alongside **trusted timestamp evidence**, but a signature yielding `verify=true` after private key exposure **is insufficient to prove it was created before the compromise**. Mathematical verification must be separated from historical trust decisions.

## 8. Java 17: Active state policy example before key usage

The following example models **operation-control metadata** for a symmetric key protecting data. Two operations are considered:

- `ENCRYPT_NEW`: creating new ciphertexts, only when **state is ACTIVE** and still within the originator-usage period.
- `DECRYPT_EXISTING`: decrypting previously stored ciphertexts, potentially permitted when **ACTIVE** or **DEACTIVATED** if still within the recipient-usage period.

**This is an illustrative policy gate, not performing actual AES-GCM/KMS.** Production implementations must check **IAM, resource/tenant authorization, KMS key usage, ciphertext key ID information, and incident status**. Those checks cannot be replaced by a single `if`.

~~~java
import java.time.Instant;
import java.util.EnumSet;
import java.util.Set;

public class ActiveKeyStateDemo {
    enum State {
        PRE_ACTIVE, ACTIVE, SUSPENDED, DEACTIVATED, COMPROMISED, DESTROYED
    }

    enum Operation {
        ENCRYPT_NEW, DECRYPT_EXISTING
    }

    record KeyRecord(
            String keyId,
            String version,
            State state,
            Instant activatedAt,
            Instant newUseUntil,
            Instant oldUseUntil,
            Set<Operation> permittedOperations) {
        KeyRecord {
            if (keyId == null || keyId.isBlank()
                    || version == null || version.isBlank()
                    || state == null || activatedAt == null
                    || newUseUntil == null || oldUseUntil == null
                    || permittedOperations == null
                    || !activatedAt.isBefore(newUseUntil)
                    || !newUseUntil.isBefore(oldUseUntil)) {
                throw new IllegalArgumentException("Invalid key policy");
            }
            permittedOperations = Set.copyOf(permittedOperations);
        }
    }

    static boolean mayUse(KeyRecord key, Operation op, Instant now) {
        if (op == null || now == null
                || !key.permittedOperations().contains(op)
                || now.isBefore(key.activatedAt())) {
            return false;
        }

        return switch (op) {
            case ENCRYPT_NEW ->
                    key.state() == State.ACTIVE
                    && now.isBefore(key.newUseUntil());

            case DECRYPT_EXISTING ->
                    (key.state() == State.ACTIVE
                            || key.state() == State.DEACTIVATED)
                    && now.isBefore(key.oldUseUntil());
        };
    }

    public static void main(String[] args) {
        Instant activatedAt = Instant.parse("2026-12-01T00:00:00Z");
        Instant newUseUntil = Instant.parse("2027-03-01T00:00:00Z");
        Instant oldUseUntil = Instant.parse("2027-09-01T00:00:00Z");

        Set<Operation> permissions = EnumSet.allOf(Operation.class);
        KeyRecord active = new KeyRecord(
                "customer-dek", "v4", State.ACTIVE,
                activatedAt, newUseUntil, oldUseUntil, permissions);
        KeyRecord retired = new KeyRecord(
                "customer-dek", "v4", State.DEACTIVATED,
                activatedAt, newUseUntil, oldUseUntil, permissions);

        Instant duringActive = Instant.parse("2027-01-15T00:00:00Z");
        Instant afterRotation = Instant.parse("2027-04-01T00:00:00Z");

        if (!mayUse(active, Operation.ENCRYPT_NEW, duringActive)) {
            throw new AssertionError("Should encrypt during active period");
        }
        if (mayUse(retired, Operation.ENCRYPT_NEW, afterRotation)) {
            throw new AssertionError("Old key cannot encrypt new data");
        }
        if (!mayUse(retired, Operation.DECRYPT_EXISTING, afterRotation)) {
            throw new AssertionError("Old data should remain readable");
        }
        if (mayUse(retired, Operation.DECRYPT_EXISTING, oldUseUntil)) {
            throw new AssertionError("Recipient period must end");
        }
        System.out.println("Active state policy checks passed");
    }
}
~~~

### Explanation of design choices

1. **Half-open intervals `[start, end)`:** `newUseUntil` and `oldUseUntil` **exclude the end instant**. This avoids ambiguity right at the 00:00:00 boundary.
2. **Separating originator from recipient:** the `DEACTIVATED` state forbids `ENCRYPT_NEW` while permitting `DECRYPT_EXISTING` up to the defined deadline; this is an **example rule**, not to be assumed for every KMS.
3. **Deny by default:** states such as `SUSPENDED`, `COMPROMISED`, and `DESTROYED` are rejected by both branches.
4. **Usage checks:** even the ACTIVE state rejects operations not listed in `permittedOperations`.
5. **Version matching:** `keyId/version` must be extracted from ciphertexts with valid metadata and current policy; the example does not perform direct decryption so it does not show this step.
6. **Trusted time:** use trusted system time and a clock-skew handling policy; do not accept a client-supplied `now` as the basis for authorization.
7. **State must be the source of truth:** if state/policy is cached in applications, expiration, invalidation, and emergency blocking mechanisms are required; **KMS/HSM policies must still enforce server-side permissions**.

**Note:** the Java demo assumes `oldUseUntil` is after `newUseUntil`. If an architecture needs no old-data read window, the two timestamps could be equal under a dedicated policy; the constraint must be adapted before use. The demo does not implement state transitions, audit trails, or distributed state handling.

## 9. Consistency, race conditions, and rollback

In distributed systems, the Active state can easily become **inconsistent among the registry, application caches, and KMS**. For example:

1. The registry switches primary from `key-v1` to `key-v2`.
2. Node A still caches `key-v1` and keeps encrypting.
3. Node B is already using `key-v2`.
4. KMS disables `key-v1` before old requests finish.
5. Some operations fail or produce ciphertexts using a version no longer permitted for new creation.

There is no single solution for every infrastructure, but designs should include:

- **Versioned policies and atomic updates** for primary/active decisions.
- Clear **TTL and cache invalidation**, especially for emergency revocation.
- **Auditing actual key ID/version** used per operation, not just logical aliases.
- **Idempotency** for encryption/rewrap operations per data model, avoiding duplicate processing on retries.
- **Controlled rollback paths:** code rollback must not automatically reactivate a compromised key.
- **Cutover time bounds:** define when no new ciphertexts are guaranteed to be produced with the old version.

### Avoiding TOCTOU in state checks

**TOCTOU (time-of-check to time-of-use)** occurs when an application checks ACTIVE at time A, yet the state changes before the `Encrypt` command reaches KMS at time B. Therefore, an application-layer policy gate **is insufficient**; the key management service must check permissions/state at execution time if platform capabilities permit.

Especially for **compromise**, prioritize a cut-off path effective close to the execution source and verify that caches do not create a window accepting policy-violating operations.

## 10. KMS/HSM and envelope encryption in the Active state

**KMS** manages key state, policies, permissions, and auditing per each product's API. **HSM** can hold non-exportable key material and execute `Encrypt`, `Decrypt`, `Sign`, and `Unwrap` inside a purpose-built protected boundary.

**Three state layers must be distinguished:**

1. **Key material state:** key exists, is destroyed, is hardware-locked, or has lost usability.
2. **Business lifecycle state:** active, deactivated, compromised, etc., and cryptoperiod.
3. **Permission state:** IAM, key policy, approvals, tenant authorization, and access conditions.

These three layers can live in **different systems**. For instance, KMS may hold a KEK in the Enabled state while the application specifies that version **may only unwrap old DEKs**, not wrap new ones. The business-layer Active decision must be **enforced** by appropriate architecture, not just stored as display metadata.

### 10.1. Envelope encryption scenario

~~~mermaid
flowchart LR
    Client[Valid request] --> Policy[Check permissions + key version + state]
    Policy -->|New encrypt: active DEK/KEK| Encrypt[AEAD protects data]
    Encrypt --> DB[(Ciphertext + tag + nonce + wrapped DEK)]
    DB -->|Read old record| Reader[Select stored key version]
    Reader -->|Old decrypt if policy allows| KMS[KMS/HSM holding KEK]
    KMS --> Data[Recover DEK and verify AEAD]
    Policy -.-> Audit[Audit state/version/operation]
    KMS -.-> Audit
~~~

When the **active KEK** changes, encrypting new data can move to the new KEK. However, **old wrapped DEKs** must still be unwrapped using the old version or have been properly **rewrapped**. If the **DEK** changes, **decrypting and re-encrypting the data** may be necessary, not just rewrapping.

**Do not destroy old private keys/KEKs** while backups still depend on them without a verified recovery plan. However, if a key is compromised, retaining it for legacy decryption must be controlled as an **incident handling exception** under the threat model, rather than continuing to trust it as before.

### 10.2. Active signing keys and public key verification

A digital signing private key can be **ACTIVE** to sign new documents during its cryptoperiod. After rotation, the old private key can be deactivated or destroyed per retention. The **public key** may still be retained to **verify historical signatures** along with certificates, timestamp evidence, and revocation info.

Do not conclude "old signatures are invalid" merely because the signing private key is no longer active. Conversely, if the private key was compromised, `Signature.verify() = true` is not enough to prove the signature was created **before the compromise**; trusted evidence and an appropriate evaluation policy are required.

## 11. Auditing and observing the Active state

A key management system must record **state transitions** and **key usage behavior** without leaking key material.

### Audit fields to include

| Group | Suggested fields |
| --- | --- |
| **Key identification** | `keyId`, `keyVersion`, `algorithm`, `purpose` |
| **State transition** | `fromState`, `toState`, `reason`, `approvedBy`, `changedAt` |
| **Operation request** | `operation`, `principal`, `tenantId`, `resourceId`, `requestId` |
| **Policy decision** | `policyVersion`, `effectiveAt`, `allowed`, denial reason code |
| **Operational security** | Detecting old key use after rotation, unauthorized access, KMS failures, anomalous retries |

**Do not log** raw DEKs/KEKs, private keys, secret keys, plaintext, passwords, secret tickets, or sensitive tokens. Log only the metadata genuinely needed for investigation, with access controls and appropriate retention.

### Valuable alerts

- A key is **deactivated** yet still receives **new encrypt/sign** requests.
- A key version is nearing the end of its **new-use period** with no successor activated yet.
- Sudden spike in **Decrypt/Unwrap** calls from an atypical principal.
- Anomalies around **Enable/Disable**, key policy edits, alias mappings, or IAM permissions.
- Ciphertext volume under one key approaches **nonce/cryptoperiod** limits.
- A key is about to be **destroyed** while backups or records still require it.
- Caches/nodes still call the old key after switching primary.

Auditing must correlate **KMS/HSM metadata** with application-layer **request/tenant authorization** to distinguish legitimate technical operations from unauthorized data access.

## 12. Real-world scenario: rotating KEKs for a multi-tenant platform

Suppose a platform has three tenants and encrypts customer information with DEKs. Each DEK is wrapped by a **KEK in KMS**. The system has version `kek-v8` active and is preparing to switch to `kek-v9`.

**Phase 1 — Preparation:**

- Generate `kek-v9` in the KMS/HSM, verify algorithm, permissions, and auditing.
- Place `kek-v9` in **pre-active** until testing and approval are complete.
- Ensure services can write/read **key version** in payloads rather than relying solely on aliases.

**Phase 2 — Activation:**

- Transition `kek-v9` to **active** and have the system prefer it to **wrap new DEKs**.
- Stop using `kek-v8` for **new wrapping**. Keep `Unwrap` for old DEKs only if policy and KMS support it.
- Audit records the primary switch timestamp, approving owner, request counts by version, and error events.

**Phase 3 — Migration:**

- Locate DEKs wrapped under `kek-v8` and rewrap under `kek-v9` using a process that verifies integrity and permissions.
- Ensure rewrapping does not drop ciphertext, nonce, AAD, or record identifiers.
- Test **backup restores**, since backups may contain DEKs wrapped under the old version even after production finishes switching.

**Phase 4 — Closing the old key:**

- When no dependencies remain and the recipient period has ended, revoke old permissions and destroy per policy.
- If `kek-v8` shows signs of exposure, trigger an investigation, check for exfiltrated wrapped DEK copies, and consider **rotating DEKs / re-encrypting** affected data; merely rewrapping current copies may not address old copies already collected.

### Two incidents to test

**Incident A — stale alias cache:** one node keeps wrapping new DEKs with `kek-v8` after the primary switch. The system must detect this via auditing, stop the invalid operation, and remediate DEKs just wrapped in violation of policy.

**Incident B — KMS locks the old key too early:** KMS disables `kek-v8` before backups are rewrapped, causing some restores to fail. Rotation plans must include **dependency checks**, not just a deadline to delete the old key.

This scenario shows that **Active state is an inspectable and enforceable governance state**, not a display flag on a dashboard. It must link to key versions, usage permissions, dependent data, and incident response procedures.

## 13. Common mistakes

| Mistake | Consequence | Remediation |
| --- | --- | --- |
| Treating `Active=true` as the entire authorization condition | Key may be used for wrong purpose/tenant | Check usage, cryptoperiod, IAM, and business authorization |
| Treating KMS `Enabled` as business `Active` everywhere | Cannot enforce originator/recipient policies | Map states accurately per provider and enforce dedicated policy |
| Creating a new key and assuming it is active | Key skipped provisioning/approval and checks | Run activation preflight proportional to risk |
| Changing an alias without updating policy/version on nodes | Reuses old key for new data | Versioned registry, cache invalidation, audit actual key |
| Destroying old key immediately after rotation | Loses ability to decrypt old data and backups | Rewrap/re-encrypt, retention, and restore testing |
| Keeping all old keys active indefinitely to be "safe" | Increases blast radius, no clear cryptoperiod | Separate read-old/write-new, stop creating new protections on schedule |
| Using one key for both signing and decryption because both are Active | Wrong purpose, expands impact on exposure | Separate keys by `SIGN`, `DECRYPT`, `WRAP`, etc. |
| Suspending and auto-reenabling without investigation | May reopen a suspected compromised key | Require recovery criteria, approval, and audit |
| Compromised key handled by changing display alias only | Attacker still has secret and old ciphertexts | Real incident response, revoke, rotate, assess re-encrypt |
| Checking state from cache and assuming it is always current | Race/TOCTOU when state changes | Enforce near execution point and invalidate caches |
| Assuming destroying a signing private key prevents verifying old signatures | Loses ability to validate historical records | Retain appropriate public key/evidence and time policy |
| Not auditing `Decrypt/Unwrap` operations | Hard to detect abuse after key activation | Log request ID, principal, key version, outcome |
| Managing key state without managing nonces | AEAD nonce reuse, breaking ciphertext confidentiality/integrity | Control key scope, nonce uniqueness, and usage limits |

## 14. Active state operations checklist

- [ ] Distinguished **generated / pre-active / active / suspended / deactivated / compromised / destroyed** according to the system model?
- [ ] Before ACTIVE, verified generation source quality, purpose, owner, key ID/version, policy, and audit?
- [ ] Explicitly defined **permitted operations** in ACTIVE instead of a generic Boolean flag?
- [ ] Separated **originator-usage period** from **recipient-usage period** and data retention?
- [ ] Clearly mapped KMS/HSM states and application lifecycle states without assuming `Enabled=Active` in all cases?
- [ ] Verified both IAM/KMS policies and application-layer authorization following least privilege?
- [ ] During rotation, separated the primary version for new operations from versions used to read old data?
- [ ] Do encrypted payloads store the exact key ID/version, algorithm, nonce, tag, and required metadata?
- [ ] Are cache invalidation, policy versioning, and emergency revocation in place to handle TOCTOU?
- [ ] Have keys slated for destruction been checked for DEK/KEK, backup, snapshot, and cold-data dependencies?
- [ ] For signing keys, is there a policy for public key verification, certificates, and historical timestamp evidence?
- [ ] Is there a COMPROMISED handling path distinct from normal DEACTIVATED, including assessment of exposed ciphertexts?
- [ ] Does auditing capture both key transitions and key usage without logging raw keys, secrets, or plaintext?
- [ ] Tested boundary conditions for timing, races, failover, restores, and stale aliases?

## 15. Self-check questions

**1. Why can a key in the ACTIVE state still be denied an Encrypt operation?**  
Because the ACTIVE state does not grant unconditional permission. The key may lack `ENCRYPT` usage, have passed its new-use period, the caller may lack IAM permission, or business rules may forbid data access.

**2. How does Active state differ from primary key version?**  
Active concerns the usage authorization of **a version** under policy; primary selects the **default version** for new operations. A new version can be primary while an old version remains permitted to decrypt old data.

**3. Why not delete key-v1 immediately after activating key-v2?**  
Because ciphertexts, wrapped DEKs, backups, or historical records may still need key-v1. Dependencies, rewrap/re-encrypt capability, retention, and recovery must be evaluated.

**4. Can decrypting old data with a DEACTIVATED key be allowed?**  
It can under a lifecycle policy that separates a recipient period. However, a KMS in the Disabled state may reject all operations, so designs must match infrastructure capabilities.

**5. When a private key is exposed, is changing state from ACTIVE to SUSPENDED enough?**  
No. You must assess compromise, block continued use, replace the key, examine affected data/signatures/PSKs, and run incident response.

**6. Why is verifying old signatures different from allowing a private key to sign new ones?**  
Creating new signatures requires an authorized private key, whereas verifying old signatures uses the public key and historical trust policy. A retired private key does not automatically invalidate all old signatures.

**7. If the registry reports ACTIVE at check time, is KMS guaranteed to permit key usage 10 seconds later?**  
No. State, permissions, or policies may have changed; TOCTOU controls and enforcement close to the execution source are required.

**8. What is a cryptoperiod in the context of Active?**  
It is the time span during which a key is permitted for defined cryptographic operations; the window for creating new protections and the window for processing old data can be separated.

## Key takeaway

**The Active state is the phase when a cryptographic key is permitted for specified purposes, principals, timeframes, and permissions — not an unconditional license to use the key.** A secure system must combine **key state, key ID/version, cryptoperiod, operation-level policy, IAM, business authorization, and auditing**. During rotation, separate keys used for **new encrypt/wrap/sign** from the ability to **decrypt/unwrap/verify old data**; do not destroy keys while backups depend on them, nor reuse compromised keys. Proper implementation of Active connects **symmetric cryptography, asymmetric cryptography, digital signatures, KMS/HSM, envelope encryption, nonce uniqueness, incident management, and the key lifecycle** from generation to destruction.
