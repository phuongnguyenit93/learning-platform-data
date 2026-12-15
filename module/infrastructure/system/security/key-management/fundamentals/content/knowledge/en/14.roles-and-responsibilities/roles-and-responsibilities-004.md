# Cryptographic Officer — Cryptographic administration role and key protection responsibilities

Within the **Roles and responsibilities** chapter of **SECURITY_KEY_MANAGEMENT_FUNDAMENTALS**, the **Cryptographic Officer (CO)** is a role entrusted with privileged cryptographic administration duties or permissions, particularly when an organization uses an **HSM** (*Hardware Security Module*), **KMS** (*Key Management Service*), PKI systems, or critical key management workflows. Depending on the device and policy, the CO may perform initial setup, manage key policies, participate in key generation or import, operate rotation, backup, recovery, and prepare keys for destruction.

**Key point to get right:** A Cryptographic Officer is not automatically the owner of every key, the approver of every transaction, an independent auditor, or someone allowed to use every private key. In some cryptographic modules, **Crypto Officer** is a technical role defined inside the device's *security policy*; at the enterprise level, a similar title may carry a different scope. Never assume every HSM/KMS exposes an exact role named `CryptoOfficer` or that every such role grants identical permissions.

This lesson ties the CO role to the **key lifecycle—from generation, provisioning, storage, usage, rotation, and revocation through destruction**—and connects symmetric cryptography, asymmetric cryptography, digital signatures, KMS/HSM, envelope encryption, IAM, and auditing. The goal is to build a system where **authority to act on keys is granted to the right person, for the right operation, at the right time, and with verifiable evidence**.

## 1. Learning objectives

After this lesson, you will be able to:

- Explain the **Cryptographic Officer** role within cryptographic modules and enterprise governance models.
- Distinguish the CO from **Key Owner**, **Key Custodian**, **Crypto User**, **Security Officer**, **Business Approver**, **Auditor**, and infrastructure operators.
- Design **separation of duties (SoD)**, **least privilege**, **RBAC/ABAC**, **dual control**, and **M-of-N** quorums calibrated to operation sensitivity.
- Allocate administrative duties across signing key pairs, AES DEKs, KEKs, HMAC keys, KEM private keys, key backups, and digital certificates.
- Build a **RACI** for key generation, permission granting, rotation, deactivation, storage, recovery, and destruction.
- Organize a **key ceremony** with approvals, witnesses, and evidence without exposing key material.
- Understand the risks when administrators can **self-grant `Sign`/`Decrypt`**, or when a workload holding signing permissions is compromised even if the private key is non-exportable in an HSM.
- Read a Java 17 example modeling independent approvals before scheduling key destruction and identify the limits of application-level policy gates.

## 2. Who is a Cryptographic Officer?

A **Cryptographic Officer** is a **functional role concerned with cryptographic administration**. When discussing an HSM or cryptographic module in a FIPS 140 context, CO typically denotes the role authorized to access **administrative services specified in the module's security policy**. However, exact services, authentication methods, operating modes, and key export or usage capabilities must be verified against the security policy of **the specific product, firmware, and configuration**.

A CO may be assigned the following duties, though **not all are available by default**:

1. Initializing/provisioning an HSM or domain/partition per approved procedures.
2. Creating and administering identities, roles, policies, authenticators, or key access grants within assigned scope.
3. Generating, importing, registering, classifying, and tagging cryptographic keys with metadata.
4. Configuring key operations: permissions for encryption, signing, wrapping/unwrapping, backups, and usage windows.
5. Executing rotation, transitioning keys to deactivated states, or assisting with key recovery per runbook.
6. Operating key ceremonies, backups/replication, and M-of-N procedures where supported by the device.
7. Configuring or verifying audit sources and monitoring key-management operations and anomalous events.
8. Executing key destruction **after** approvals and prerequisite evidence are satisfied.

**What a CO does not decide unilaterally:** whether a payment transaction should be approved, which customer records may be read, how long business documents must be retained, or whether a compromised private key can continue to be trusted. Those decisions belong to **key owners, business owners, security approvers, compliance, and incident response** under the organizational model.

### 2.1. Module role vs. organizational title

| Context | How CO is typically understood | What must be verified? |
|---|---|---|
| **HSM/cryptographic module** | Role accessing administrative services per the security policy. | Actual APIs, role authentication, key import/export/backup capabilities, and quorums. |
| **Cloud KMS** | Administrative function expressed via IAM/key policies; role may not be named CO. | Who can edit policies, grants, aliases, key states, or schedule deletion? |
| **Enterprise** | Person/team operating cryptographic administration under policy. | Separation from key owner, business approver, and auditor. |
| **PKI/CA** | Role coordinating HSM initialization, CA keys, backups, or trust operations. | CA procedures, certificates, attestation, key ceremonies, and revocation. |
| **Payment systems with key ceremonies** | Role operating devices and approved steps alongside key custodians. | How split knowledge, dual control, and witnesses are actually enforced. |

A product claiming certification or compliance does not mean **every CO privilege is automatically safe**. Assessment must tie to the *exact module*, operating mode, version, and organizational processes.

### 2.2. Distinguishing responsibility, authority, and capability

Three independent layers exist:

- **Responsibility:** e.g., coordinating KEK rotation, maintaining key inventory, ensuring auditing.
- **Authority:** e.g., who approves changing key policy or permitting KEK destruction post-retention review.
- **Capability:** e.g., an account technically able to call `CreateKey`, `PutKeyPolicy`, `Sign`, `Decrypt`, or `ScheduleDeletion`.

A CO may hold **responsibility to execute** an action while lacking **authority to self-approve**. Conversely, an account holding the technical capability `DeleteKey` does not mean deletion is authorized by the organization. Governance, approvals, IAM, and auditing must align across all three layers.

## 3. Related roles in key management

| Role | Primary responsibility | Should not have by default |
|---|---|---|
| **Cryptographic Officer** | Configures/updates key mechanisms and states per policy; operates HSM/KMS. | Arbitrarily `Sign` transactions, `Decrypt` customer data, self-approve deletions. |
| **Key Owner / Data Owner** | Defines purpose, ownership, cryptoperiod, dependent data, and risk tolerance. | Exporting private keys or operating HSM beyond authority. |
| **Security Officer / Policy Approver** | Sets standards, approves algorithms, exceptions, sensitive operations, and risk acceptance. | Directly viewing all plaintext or using all private keys. |
| **Key Custodian** | Holds assigned key components, backup media, smart cards, or recovery tokens. | Holding the entire secret or reconstructing keys alone when policy requires quorum. |
| **Crypto User / Workload** | Uses keys per purpose: `Encrypt`, `Decrypt`, `Sign`, MAC, verify. | Administering policies, deleting keys, unnecessary key material export. |
| **Business Approver** | Approves transaction/document content prior to signing or decryption. | HSM administrative rights merely from business approval authority. |
| **Platform Operator** | Maintains servers, patching, monitoring, and infrastructure capacity. | Default access to secrets or signing permissions. |
| **Incident Responder** | Investigates, isolates permissions, rotates keys, and recovers during incidents. | Indefinite permissions or access outside incident scope. |
| **Auditor** | Evaluates logs, procedures, SoD, permissions, and evidence. | Modifying key policies, deleting logs, or reading private keys. |

**One person may hold multiple roles on paper, yet duty conflicts must never be ignored.** In small teams with limited staff, compensating controls are required: independent approval from another level, recorded sessions, short privilege TTLs, audits stored outside self-deletion reach, and periodic reviews.

### 3.1. How CO differs from Crypto User

```text
CO is granted on a need-to-administer basis:
  ConfigureKey, RotateKey, ChangeKeyState, ManageGrant

Workload payments-signer is granted:
  Sign on payments/sign-v4
  only when business policy approves the transaction

Must not be default:
  CO allowed to sign transactions on behalf of the workload.
  Workload allowed to modify policies or export private keys.
```

Major risk arises when a CO can **edit a policy to grant `Sign` or `Decrypt` to themselves**. Therefore, beyond role separation, enforce **permission boundaries** or independent approvals on grant/key-policy modifications, combined with externalized auditing beyond the CO's edit reach.

## 4. RACI for the key lifecycle

**RACI** is a tool for allocating tasks:

- **R — Responsible:** executes the task.
- **A — Accountable:** holds ultimate accountability for a specific decision.
- **C — Consulted:** consulted for input.
- **I — Informed:** kept informed.

The table below is an **example** to adapt to each organization. For decisions spanning both business and security aspects, split them into smaller decisions so a single row does not accumulate multiple A's with unclear final ownership.

| Task | Key Owner | CO | Security Approver | Crypto User | Auditor |
|---|---|---|---|---|---|
| Define purpose/tenant/data scope | **A/R** | C | C | C | I |
| Approve algorithm/cryptoperiod | R | C | **A** | C | I |
| Create key pair / key version | **A** | **R** | C | I | I |
| Configure IAM/grants | **A** on scope | **R** | C | I | I |
| Sign/encrypt business data | **A** on data | I | I | **R** | I |
| Rotation and rollout | **A** | **R** | C | R on consumer | I |
| Deactivate old key | **A** | **R** | C | I | I |
| Controlled backup/archive/restore | **A** on deps | **R** | C or independent approval | C | I |
| Isolate key on compromise | C | **R** | **A** on security response | C | I |
| Destroy post-retention | **A** on data | **R** | Security approval per policy | I | I |
| Compliance audit | C | C | I | I | **R** |

**RACI does not replace IAM.** Listing CO as R and key owner as A does nothing to enforce policy if the CO can still unilaterally call delete APIs and purge logs.

### 4.1. Permission flow from request to audit

```mermaid
flowchart TD
    A["Key Owner requests key and purpose"] --> B["Security approves algorithm, cryptoperiod, policy"]
    B --> C["Cryptographic Officer creates/configures in KMS/HSM"]
    C --> D["Registry: actualKeyId, owner, version, state"]
    D --> E["Crypto User operates per IAM and business policy"]
    E --> F["Audit/monitor key operations"]
    F --> G{"Rotation, deactivation, or incident?"}
    G -->|"Routine"| H["Owner and Security approve transition"]
    G -->|"Compromise"| I["Incident team isolates and investigates"]
    H --> J["CO executes and reconciles with provider"]
    I --> J
    J --> K["Consumer verifies new/old data"]
    K --> L["Auditor reviews evidence"]
```

## 5. Least privilege and operation-scoped policies

A CO often holds permissions affecting most of an organization's cryptographic safeguards. Restrict privileges by **operation, key ID, algorithm, purpose, tenant, environment, change request, and time**.

| Permission group | Example tasks | Risks |
|---|---|---|
| **Read metadata** | List keys, view state/alias/algorithm. | Sensitive metadata leakage; usually lower risk than secret access. |
| **Create/import** | Generate key pairs, DEKs/KEKs, import key material. | Wrong key provenance, importing externally exposed secrets. |
| **Policy/grant management** | Modify key policies, grant `Sign`/`Decrypt`, alter trust. | **Privilege escalation** and bypassing separation of duties. |
| **Export/backup/restore** | Backup/import/export keys via API. | Key material exposure; creating unmanaged copies. |
| **Rotate/disable** | Change aliases, states, cryptoperiods. | Can cause service outages or re-enable old keys. |
| **Destroy/schedule deletion** | Schedule or execute key deletion. | Permanent loss of decryption/recovery capability. |
| **Crypto operations** | `Sign`, `Decrypt`, `Unwrap`, `GenerateMac`. | Abuse of business payloads; should not reside in general admin roles. |
| **Audit configuration** | Change log destinations or retention. | Enables covering administrative tracks. |

### 5.1. RBAC and ABAC

**RBAC** assigns permissions by role, such as `RotationOperator`. **ABAC** adds conditions from trusted attributes:

```text
principal.role       == "KeyRotationOperator"
principal.mfa        == verified
key.environment      == "production"
key.purpose          == "wrap-billing-dek"
action               == "DEACTIVATE"
key.actualId         == approvedChange.keyId
approvedChange.validUntil > trustedServerNow
change.approvers     satisfies independent policy
```

This is **policy pseudocode**, not syntax for any KMS provider. Attributes must never be read straight from client JSON: roles, owners, approvals, key IDs, and timestamps must be verified via IAM, registries, and approval workflows.

### 5.2. Time-bounded privileges

Useful mechanisms include:

- **Just-in-time access (JIT):** grant CO privileges only for an approved task, then revoke.
- **Just-enough-access:** scope to exact key IDs and actions, avoiding wildcards across all tenants.
- **Strong authentication:** MFA, hardware tokens where appropriate, isolated sessions, and short lifetimes.
- **Privileged Access Management (PAM):** monitor and record administrative sessions.
- **Break-glass:** emergency access with alerts, auditing, and post-incident review.
- **Permissions boundary:** prevent COs from exceeding ceiling permissions or granting themselves `Decrypt`.

An API gateway adds value only when **direct calls to KMS/HSM cannot bypass** the approval checks. Permissions and sessions must be verified at the actual trust boundary.

## 6. Separation of duties, dual control, and quorum

**Separation of duties (SoD)** reduces the risk of a single actor unilaterally performing an entire sensitive operation.

Duty pairs that commonly require separation:

1. Proposing a key policy change **and** approving that same change.
2. Generating a key and unilaterally placing it into the production trust store.
3. Self-granting `Decrypt` and accessing business data without oversight.
4. Executing KEK destruction and self-confirming all backups were rewrapped.
5. Administering KMS while holding permission to silently delete KMS audit logs.
6. Holding a key component while also being able to generate all remaining components alone.

**Dual control** typically requires participation by two independent principals. **M-of-N quorum** requires at least M of N authorized principals or factors; depending on the system, quorum may apply to login, backup, restore, activation, or specific cryptographic operations.

### 6.1. Do not confuse quorum with key splitting

| Mechanism | Meaning | Does not automatically guarantee |
|---|---|---|
| **Dual approval** | Two independent people approve a request. | Does not split key material or block API bypasses. |
| **M-of-N authorization** | At least M principals/factors approve or authenticate per policy. | Does not inherently imply secret sharing. |
| **Split knowledge** | Secret portions are held so no single party knows the whole secret by design. | Does not inherently provide authorization or auditing. |
| **Secret sharing** | Splits a secret into shares with a reconstruction threshold per scheme. | Does not provide business authorization or prevent post-reconstruction misuse. |
| **Threshold cryptography** | Multiple parties jointly perform cryptographic operations without assembling the raw private key per scheme. | Does not replace approval workflows. |
| **Witness/Auditor** | Observes and verifies procedures. | Does not replace technical key access controls. |

A product advertising "M-of-N" provides insufficient detail to conclude it uses threshold cryptography. The CO must verify **which operations M-of-N protects, where shares live, how recovery works, and who can alter quorum settings**.

## 7. Key ceremony — critical cryptographic rituals

A *key ceremony* is a prepared procedure for generating/manipulating critical keys with role separation and evidence capture. Common scenarios include initializing an HSM, generating a CA root key, loading key components into a payment HSM, establishing backup quorums, or migrating key protection environments.

A key ceremony should include:

1. **Plan approval:** purpose, algorithm, key type, cryptoperiod, owner, participants, dependencies, and success/abort criteria.
2. **Environment controls:** location, devices, firmware, security policy, operating mode, and device identity attestation.
3. **Role separation:** CO operates, custodians hold components/tokens, witness observes, approver owns decisions.
4. **Participant authentication:** verify identities/quorum; never share one account across multiple independent roles.
5. **Secure generation/import:** use approved device mechanisms and randomness sources/wrapping formats; never invent key generation algorithms.
6. **Key verification:** record key handle, public key, fingerprint, or key check value evidence; never print private keys.
7. **Backup and replication:** execute via HSM/KMS-supported mechanisms with authorization and logs.
8. **Procedure sealing:** inventory components, lock privileged sessions, secure documentation.
9. **Minutes and audit:** change ID, key ID/version, policy, actors, outcomes, device operation references, witness sign-offs.
10. **Restore drill:** validate recovery path within approved bounds without exposing secrets.

### 7.1. Participant responsibilities during a ceremony

```mermaid
sequenceDiagram
    participant Owner as Key Owner
    participant Sec as Security Approver
    participant CO as Cryptographic Officer
    participant Cust as Key Custodians
    participant HSM as HSM
    participant Audit as Witness/Auditor
    Owner->>Sec: Propose ceremony and policy
    Sec-->>CO: Approved plan
    Cust->>HSM: Quorum/tokens/components per design
    CO->>HSM: Initialize / GenerateKey per permissions
    HSM-->>CO: Key handle + public evidence / status
    CO->>Audit: Supply metadata, results, operation refs
    Audit->>Audit: Reconcile participants and steps
    CO->>Owner: Hand over key ID, state, and recovery reference
```

Never invent "secret sharing" by chopping key bytes into three slices and handing them to three people. If policy mandates secret sharing, use an evaluated scheme or device with verified reconstruction and trust boundaries.

### 7.2. Evidence to retain

| Evidence | Purpose |
|---|---|
| Ceremony/change ID | Links requests, approvals, and operations. |
| Device identity, firmware, and config | Verifies authorized hardware/operating mode. |
| Key ID/algorithm/purpose/owner | Identifies the exact key and usage scope. |
| Participants and roles | Proves SoD/quorum execution. |
| Policy version and key state | Detects unplanned permission shifts. |
| Publishable public key/fingerprint | Confirms key identity without exposing the private key. |
| Provider operation IDs | Reconciles actual executed operations. |
| Backup/restore references and test results | Supports recoverability claims. |
| Integrity-protected minutes and audits | Demonstrates accountability. |

Never record **raw private keys, plaintext DEKs/KEKs, HMAC secrets, PINs, seeds, recovery phrases, or secret components** in ceremony minutes.

## 8. CO responsibilities across the key lifecycle

### 8.1. Key generation (Generate)

The CO verifies the plan specifies **owner, purpose, algorithm, key size/curve, source of randomness, exportability, and cryptoperiod**. Once approved, the CO invokes KMS/HSM or an appropriate key generation API.

For AES/HMAC keys, use a CSPRNG or provider generation mechanism. For RSA/EC/Ed25519, use dedicated key-pair generation; never construct private keys from timestamps/UUIDs. For non-exportable HSM keys, verification relies on key handles, public keys, and test operations **without exporting the private key**.

### 8.2. Provisioning and activation (Provision)

A CO may create a policy allowing `payments-signer` to call `Sign` on `payments/sign-v4`. Yet the business owner must still govern **who may request signing which transactions**.

```text
CO:
  Create signing key, key ID/version, policy, auditing.
  Grant Sign to exact workload and purpose.
  Never self-grant Sign without independent approval.

Signing workload:
  Validate business request, canonically encode signing input.
  Call KMS/HSM Sign using granted key.
  Audit target object, actor, and outcome.

Verifier:
  Use trusted public key, verify signature and business constraints.
```

**A mathematically valid signature does not prove a transaction was authorized by the business.** The CO protects the signing capability, while the business service protects the legitimacy of what gets signed.

### 8.3. Usage and monitoring (Operate)

The CO monitors:

- Key state, **cryptoperiod** deadlines, usage counts, policy errors, or abuse indicators.
- KMS/HSM operation logs, key policy edits, grants, and permission drift.
- Signs of out-of-scope key material export/cloning or non-exportability violations.
- **AES-GCM nonce reuse** risk and encryption counts per DEK; primary controls belong to Crypto Users and owners, while the CO coordinates policy.
- Anomalous signature/MAC generation, deactivated key usage, or requests from unexpected tenants/regions.

The CO does not need to hold plaintext secrets or directly encrypt data when those operations belong to applications.

### 8.4. Rotation (Rotate)

A safe rotation procedure:

1. Key Owner proposes and Security approves scope, schedule, algorithm, and rollback plan.
2. CO creates the new key, registers **actual key ID/version**, and updates IAM/key policies.
3. For signing keys, **publish the new public key before** switching signers.
4. For KEK/DEK, coordinate data rewrapping or re-encryption as required by purpose.
5. Writers/signers cut over to the new key at the cutoff point.
6. CO blocks new `Encrypt`/`Sign`/`Wrap` calls on the old key at the enforcement point.
7. Readers/verifiers confirm legacy data/signatures remain readable/verifiable where permitted by policy.
8. Audits record change ID, approvers, cutover milestone, key references, and outcomes.

**Rotation is not merely updating an alias.** The `current-key` alias might move from v1 to v2 while direct usage permissions on v1 remain active. Both policies and direct bypass paths must be addressed.

### 8.5. Deactivate, archive, and destroy

- **Deactivate:** stop creating new protections; historical data processing may remain enabled per policy.
- **Archive:** retain key material or verification evidence inside secure boundaries; govern retention, restore rights, and backups.
- **Destroy:** destroy key material once dependent data/backups are cleared, legal holds are resolved, and proper approvals are obtained.

A KMS `DisableKey` toggle may block **both `Decrypt` and `Encrypt`**, which is not always equivalent to logical deactivation. The CO must understand provider behavior before acting, especially when a KEK still wraps DEKs inside backups.

## 9. Responsibilities differentiated by key type

| Key type | What the CO must govern | What must not be confused |
|---|---|---|
| **AES DEK** | Generation source, purpose/tenant, access scope, cryptoperiod. | DEKs must not be logged or suffer GCM nonce reuse. |
| **Symmetric KEK** | `Wrap`/`Unwrap` key policies, backups, rotation, dependencies. | Deleting a KEK can permanently lock old DEKs. |
| **Private signing key** | HSM protection, `Sign` grants, rotation, public-key distribution. | Private key need not be retained just to verify old signatures. |
| **HMAC key** | Generation/distribution to authorized parties, rotation schedule, verify overlap. | Anyone holding the secret can forge MACs; replay protection is needed. |
| **RSA/KEM recipient private key** | `Decrypt`/`Decapsulate` rights, key references, legacy ciphertexts. | KEM does not authenticate senders; static key exposure affects past ciphertexts. |
| **CA/root key** | Key ceremonies, HSM, quorum, backup, trust lifecycle. | Never allow one CO to self-sign CAs or arbitrarily add trust anchors. |
| **Root/KDF key** | Purpose separation, key hierarchy, blast radius. | Compromising one root can expose many derived keys. |
| **Password pepper** | Secret storage, HMAC permissions, versioning/rotation. | Losing a pepper can break verification of legacy hashes. |

### 9.1. Envelope encryption: who does what?

```mermaid
sequenceDiagram
    participant Owner as Key Owner
    participant CO as Cryptographic Officer
    participant KMS as KMS/HSM
    participant Writer as Data Writer
    participant Storage as Storage
    participant Reader as Data Reader
    Owner->>CO: DEK/KEK policy, scope, retention
    CO->>KMS: Create KEK, configure grants and audit
    Writer->>KMS: GenerateDataKey per permissions
    KMS-->>Writer: Plain DEK + wrapped DEK (API-dependent)
    Writer->>Writer: AES-GCM Encrypt, nonce, AAD, tag
    Writer->>Storage: Ciphertext + wrappedDEK + actualKeyId
    Reader->>Storage: Read authorized object
    Reader->>KMS: Unwrap DEK per key policy
    KMS-->>Reader: DEK via API if authorized
    Reader->>Reader: Verify tag and Decrypt
    CO->>KMS: Rotation/deactivation per approval
```

The CO administers **the KEK and permissions**, while writers/readers manage data protection and **nonces/tags**. The Key Owner owns retention and migration decisions. Auditors inspect processes without holding plaintext DEKs.

**Rewrap vs. re-encrypt:** rewrapping changes which KEK wraps the same DEK; re-encrypting generates a new DEK and encrypts the data anew. If **the DEK is exposed**, rewrapping it does not restore confidentiality. If **the KEK is exposed**, past wrapped DEKs may already have been unwrapped by an adversary; incident response is required rather than merely swapping an alias.

## 10. Java 17: policy gate requiring two approvals

The snippet below **simulates only an administrative decision** for `SCHEDULE_DESTROY`. It does not call KMS APIs or touch key material. `Actor`, `Approval`, and `KeyRecord` inputs must originate from **trusted server-side systems**, never client claims.

Objectives:

- The executor holds the `CryptoOfficer` role and management scope for **the exact key ID**.
- The key is deactivated/archived; all dependencies are cleared, retention is complete, and no legal hold applies.
- Two valid, unexpired approvals match the change ID/action/key ID and come from **two distinct individuals**, neither of whom is the executor or requester.
- Only when all conditions pass can the workflow advance to requesting actual KMS execution under real permissions.

```java
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.HashSet;
import java.util.List;
import java.util.Set;

public final class CryptoOfficerApprovalDemo {
    enum State { ACTIVE, DEACTIVATED, ARCHIVED, COMPROMISED, DESTROYED }
    enum Action { SCHEDULE_DESTROY }

    record Actor(String id, Set<String> roles, Set<String> scopes) {
        Actor {
            roles = Set.copyOf(roles);
            scopes = Set.copyOf(scopes);
        }
        boolean canManage(String keyId) {
            return roles.contains("CryptoOfficer") && scopes.contains(keyId);
        }
    }

    record KeyRecord(
            String keyId, State state,
            boolean dependenciesCleared,
            boolean retentionComplete,
            boolean legalHold) {}

    record Change(
            String changeId, String keyId,
            Action action, String requesterId) {}

    record Approval(
            String approverId, String approverRole,
            String keyId, String changeId,
            Action action, Instant expiresAt) {}

    static boolean mayScheduleDestroy(
            Actor officer, KeyRecord key, Change change,
            List<Approval> approvals, Clock clock) {

        if (!officer.canManage(key.keyId())) return false;
        if (!key.keyId().equals(change.keyId())
                || change.action() != Action.SCHEDULE_DESTROY) return false;

        if (key.state() != State.DEACTIVATED
                && key.state() != State.ARCHIVED) return false;

        if (!key.dependenciesCleared()
                || !key.retentionComplete()
                || key.legalHold()) return false;

        Instant now = clock.instant();
        Set<String> approvedBy = new HashSet<>();

        for (Approval approval : approvals) {
            boolean valid =
                    approval.keyId().equals(key.keyId())
                    && approval.changeId().equals(change.changeId())
                    && approval.action() == change.action()
                    && now.isBefore(approval.expiresAt())
                    && Set.of("SecurityApprover", "RecordsApprover")
                            .contains(approval.approverRole())
                    && !approval.approverId().equals(officer.id())
                    && !approval.approverId().equals(change.requesterId());
            if (valid) approvedBy.add(approval.approverId());
        }

        // Demo: requires two independent approving identities.
        return approvedBy.size() >= 2;
    }

    public static void main(String[] args) {
        Clock clock = Clock.fixed(
                Instant.parse("2026-11-28T00:00:00Z"), ZoneOffset.UTC);

        Actor officer = new Actor("co-01",
                Set.of("CryptoOfficer"), Set.of("billing/kek-v2"));
        KeyRecord key = new KeyRecord(
                "billing/kek-v2", State.ARCHIVED, true, true, false);
        Change change = new Change(
                "chg-0042", "billing/kek-v2",
                Action.SCHEDULE_DESTROY, "owner-01");

        List<Approval> approvals = List.of(
                new Approval("security-01", "SecurityApprover",
                        "billing/kek-v2", "chg-0042",
                        Action.SCHEDULE_DESTROY,
                        Instant.parse("2026-11-29T00:00:00Z")),
                new Approval("records-01", "RecordsApprover",
                        "billing/kek-v2", "chg-0042",
                        Action.SCHEDULE_DESTROY,
                        Instant.parse("2026-11-29T00:00:00Z"))
        );

        System.out.println("Two approvals: " +
                mayScheduleDestroy(officer, key, change, approvals, clock));
        System.out.println("One approval: " +
                mayScheduleDestroy(officer, key, change,
                        approvals.subList(0, 1), clock));

        KeyRecord hold = new KeyRecord(
                key.keyId(), key.state(), true, true, true);
        System.out.println("Legal hold: " +
                mayScheduleDestroy(officer, hold, change, approvals, clock));
    }
}
```

Expected output:

```text
Two approvals: true
One approval: false
Legal hold: false
```

### 10.1. Limitations to address before production

1. **Approval provenance:** `Approval` records must originate from an authenticated workflow with signatures/evidence and logs, never from client input.
2. **Role diversity:** the code currently verifies *two distinct identities*, without enforcing **one `SecurityApprover` and one `RecordsApprover`**. If policy requires both groups, enforce per-role checks.
3. **Identity governance:** two usernames may still belong to one person; organizational identity controls must prevent this.
4. **Single-use and replay:** approvals should bind to key version, state version, change revision, expiration, and replay protection.
5. **Dependency evidence:** `dependenciesCleared` must be backed by verified inventory, backup/DR, and real data checks.
6. **TOCTOU:** legal holds, backups, or key states can change after checks. Re-verify at grant/execution time using transactions/versioning.
7. **KMS semantics:** scheduling deletion does not mean the key is destroyed; providers may enforce waiting windows, restore paths, and distinct states.
8. **Bypass paths:** the CO must not hold direct broad destroy permissions that bypass the policy gate.
9. **Auditing:** record actor, change, approval refs, key ID/version, provider operation ID, and outcome without logging secrets.
10. **Break-glass:** emergencies use a dedicated workflow; never use break-glass to bypass data integrity or legal holds wholesale.

### 10.2. Separating rotation operations from destruction rights

```text
RotationOperator:
  creates new key versions, updates key aliases per change
  stops new protection under old keys
  has no ExportPlaintext or Destroy permission

KeyDestructionOperator:
  schedules destroy once retention + dependencies + approvals pass
  does not inherently have Sign/Decrypt data permissions

CryptoUser:
  calls Sign/Encrypt/Decrypt per purpose
  cannot modify IAM, key policies, backups, or destroy keys

Auditor:
  reads audits and metadata
  cannot modify key states, delete logs, or use secrets
```

These are **illustrative permission names**, not assertions about every KMS's exact APIs. The core principle is separating *management plane* from *data plane* and scoping each role tightly.

## 11. Onboarding and offboarding a Cryptographic Officer

### 11.1. Onboarding

- Record justification, business rationale, and scope of keys and environments.
- Obtain independent approval from an authorized authority.
- Provision a dedicated administrative identity separate from daily user accounts; enforce MFA/hardware tokens.
- Grant JIT/JEA or least-privilege access with TTL and logging.
- Check SoD conflicts against existing roles: signer, key owner, auditor, approver.
- Train on key ceremonies, incident handling, non-exportable policies, and backup/restore.
- Test that the CO **cannot self-grant `Sign`/`Decrypt` outside policy**.
- Record grant evidence and schedule **access recertification**.

### 11.2. Role change or departure

When a CO changes teams or leaves the organization:

1. Revoke IAM/PAM roles, sessions, API tokens, smart cards, HSM logins, and physical access.
2. Update key custodian rosters, quorums, backup holders, and recovery procedures.
3. Check for unmanaged secret/key component copies or long-lived grants.
4. Review historical `ModifyKeyPolicy`, `Export`, `Backup`, and `Destroy` actions and anomalies.
5. If credentials are suspected compromised, isolate and rotate credentials; if **key material was exposed**, follow key incident response.
6. Test restore/quorum procedures after personnel changes to avoid dependency on departed staff.

**Never assume changing a CO password suffices** if the account could have exported private keys or added trust anchors/grants.

## 12. CO and incident response

### 12.1. When a private signing key is exposed

- **Incident lead:** directs containment, investigation, notification decisions, and risk acceptance.
- **CO:** revokes key grants, disables `Sign`, generates a new key pair, and updates policies.
- **Issuer/Service Owner:** switches signers, publishes trusted public keys, updates JWKS/certificates.
- **Verifier Owner:** checks old tokens/documents, issuer/algorithm/trust, and revocation policies.
- **Auditor/Forensics:** reconciles logs, time evidence, and signed objects.

If an attacker holds a copy of the **private key**, disabling the `Sign` API on the HSM **does not** stop them from signing externally. Trust/acceptance policies must be updated and forged signatures evaluated.

### 12.2. When a KEK/DEK is exposed

If a **DEK is exposed**, rewrapping under a new KEK does not restore confidentiality; consider re-encrypting with a new DEK. If a **KEK is exposed**, previously collected wrapped DEKs can be unwrapped. The CO coordinates with the Data Owner and Incident team to determine affected data, backup handling, key material replacement, and notifications.

### 12.3. When a workload holding `Decrypt` or `Sign` is compromised

An HSM may keep a private key **non-exportable**, yet a compromised workload with active permissions can still call the API to forge signatures or decrypt data. The CO helps revoke grants, inspect operation logs, and restore configurations. The business owner must still determine **which transactions/data were affected**.

### 12.4. Break-glass

Emergency access requires:

- Clear purpose and scope, short TTL, strong authentication.
- Immediate independent notification and audit upon activation.
- Limits on high-impact actions, especially export or destroy.
- Post-incident review and revocation of all grants/sessions.
- Never treating break-glass as standing admin access.

## 13. Auditing and monitoring CO privileges

Activities requiring alerts:

| Signal | What to investigate |
|---|---|
| Key policy/grant edit without a change ticket | Self-granting `Decrypt`/`Sign` or widening tenant scope. |
| Attempted export of private key/KEK | Non-exportability enforcement, secret copying, provider export capabilities. |
| Unscheduled backup/restore | Were new copies approved and stored inside trusted boundaries? |
| Unexpected key disable/delete | Dependent data/backups, outage impact, and approval evidence. |
| Trust anchor or public key registry edit | Risk of substituting an adversary's verification key. |
| Multiple failed HSM logins | Credential error, brute-force attack, or device issue. |
| CO access from unusual device/location | Session compromise and MFA bypass risk. |
| Logging/retention modification | Possible attempt to erase audit trails? |
| Using deactivated key for `Sign`/`Encrypt` | Policy bypass, stale caches, or privilege abuse. |
| CO permissions persisting post-offboarding | Identity governance and key management gap. |

Audit records should include `actor`, `sessionId`, `actualKeyId`, `operation`, `tenant`, `changeId`, `approvalRefs`, `policyVersion`, `timestamp`, `providerOperationId`, and `result`. **Never log** raw keys, PINs, tokens, plaintext DEKs, HMAC secrets, or unnecessary sensitive data.

Periodic audits should verify **effective permissions** in IAM/KMS/HSM rather than just role diagrams. Auditors generally do not need to read plaintext keys; metadata, device evidence, approval history, and audit logs can provide sufficient process evidence.

## 14. Scenario: payment platform with multiple key types

An invoicing and payment system uses:

- **AES-256-GCM DEKs** encrypting invoices, with a KEK in KMS.
- **Private signing key** in HSM for payment documents.
- **JWT signing key** with public key published via trusted JWKS.
- **Per-partner HMAC keys** for webhooks.
- **Key inventory** tracking key ID/version, purpose, owner, cryptoperiod, state, and dependencies.

### 14.1. Assignments

| Group | Responsibilities |
|---|---|
| **Billing Key Owner** | Decides invoice retention, DEKs/KEKs, and backup dependencies. |
| **Identity Key Owner** | Defines JWT issuer, TTL, trust, and signing key lifetime. |
| **Crypto Officer** | Generates/configures KEKs, signing keys, grants, HSM key ceremonies, rotation, and approved backups. |
| **Payments Business Approver** | Approves transaction payloads requiring signatures. |
| **Crypto User Workloads** | Executes authorized crypto calls, manages AAD, nonces, signing inputs, and business checks. |
| **Security Approver** | Approves policies, exceptions, exports, and destructive operations. |
| **Independent Auditor** | Verifies SoD, logs, inventory, and evidence. |

### 14.2. KEK rotation example

```text
1. Billing Owner proposes migrating kek-v3 -> kek-v4.
2. Security approves algorithm, scope, and change window.
3. CO creates v4 in KMS, configures grants, audits, and key reference.
4. Writers start wrapping new DEKs with v4.
5. Readers verify unwrapping historical DEKs under v3 still works.
6. CO blocks new wraps with v3 at enforcement points.
7. Recovery rewraps legacy wrapped DEKs as needed; checks backups.
8. Auditor verifies policy version and operation logs.
9. Owner + Security decide archiving/destroying v3 once dependencies clear.
```

If the old KEK was **compromised**, this is not a routine rotation; wrapped DEKs held by an adversary and the corresponding data must be assessed.

### 14.3. Payment document signing example

```text
User -> Business approval -> Payment Service -> Signing Service -> HSM

Business layer:
  authenticates approver, amount, transaction ID, tenant, status
  canonicalizes signing input and prevents replay

CO / key-management layer:
  restricts Sign capability, non-exportable private key, cryptoperiod
  auditing, key version, rotation, and trust distribution

Verification layer:
  verifies signature with trusted public key
  verifies context and business authorization
```

**The CO is accountable for safeguarding cryptographic capabilities, not guaranteeing every business decision is legitimate.**

## 15. Common mistakes

| Mistake | Consequence | Prevention |
|---|---|---|
| Treating CO as super-admin over all keys and data. | One compromised account exposes multiple domains. | Scope by key/purpose/operation, JIT, and SoD. |
| Confusing HSM CO role with org chart job title. | Effective permissions drift from policy. | Reconcile module security policy and IAM. |
| CO proposes, self-approves, executes, and deletes logs. | Zero independent oversight. | Dual control, separate auditor, tamper-evident logs. |
| Two approvals use two accounts controlled by one person. | Quorum exists only on paper. | Identity governance and independent authentication. |
| Assuming M-of-N approval automatically means secret sharing. | Wrong secret protection mechanism chosen. | Clearly distinguish quorum, split knowledge, threshold. |
| Recording private keys/key components in ceremony reports. | Secrets leak via documents/tickets. | Record only non-secret metadata and evidence. |
| Letting CO self-grant `Decrypt`/`Sign`. | Privilege escalation and unauthorized data access. | Boundaries, independent policy approval, alerts. |
| Skipping business approval because private key is non-exportable. | Workloads can still generate unauthorized signatures. | Validate transactions and signing payload scope. |
| Disabling KEK post-rotation without checking legacy data. | Backups may become unreadable. | Rewrap/restore plans, distinguish disable vs. deactivate. |
| Destroying signing private key on token expiry without checking evidence. | Conflating JWT, certificate, and signing key lifecycles. | Separate signing/verification policies, retain public keys as needed. |
| Destroying KEK without inventorying wrapped DEKs. | Loss of historical decryption capability. | Dependency inventory, DR drills, and approvals. |
| Forgetting to revoke tokens/quorums when a CO departs. | Old credentials can still administer HSM. | Offboarding, roster updates, recertification. |
| Blocking old key only in registry while KMS allows direct calls. | Unmonitored policy bypass. | Enforce exclusively at IAM/KMS/proxy. |
| Break-glass without TTL or post-use audit. | Emergency account becomes a backdoor. | Short TTL, audit/alerts, and review. |

## 16. Implementation checklist for the Cryptographic Officer role

1. **Role definition:** Are module/HSM CO roles clearly distinguished from enterprise CO responsibilities?
2. **Key ownership:** Does every key have an owner, purpose, environment, algorithm, and tenant scope?
3. **SoD:** Is the CO separated from key owner, business approver, crypto user, and auditor for sensitive actions?
4. **Least privilege:** Are admin permissions scoped by key ID/operation, avoiding wildcards and default `Decrypt`/`Sign`?
5. **Self-escalation:** Can the CO self-grant key usage or purge audits, and are permission boundaries enforced?
6. **Strong authentication:** Are MFA, session TTLs, PAM, and admin workstations hardened?
7. **Approvals:** Do export/backup/recovery/destroy operations enforce dual control/quorums matching the threat model?
8. **Key ceremonies:** Are roles and witnesses clear, logs kept secret-free, and restores tested?
9. **Generation:** Do algorithms, entropy/providers, key origin/exportability, and key IDs comply with policy?
10. **Provisioning:** Do `Sign`/`Decrypt`/`Wrap`/`Unwrap` grants match principals, scopes, and cryptoperiods?
11. **Business gates:** Do signers and decryption services check payload authorization, tenants, and replay?
12. **Rotation:** Are publish-before-use for public keys, rewrap/re-encrypt migration, and actual key ID tracking implemented?
13. **Historical processing:** Are legacy decrypt/verify operations bounded without confusing logical deactivation with provider disable?
14. **Destruction:** Are backups/retention/legal holds reviewed, with approvals and provider destruction evidence?
15. **Auditing:** Are key actions, grants, exports, backups, deletions, and policy edits protected outside CO deletion rights?
16. **Incidents:** Do procedures isolate CO credentials/key material and assess impacted data?
17. **Offboarding:** Are accounts, cards/tokens, and HSM grants revoked, and quorums/backup holders updated?
18. **Access reviews:** Are effective permissions and SoD exceptions reviewed periodically?

## 17. Self-check questions

1. Does an HSM's Crypto Officer role necessarily match an enterprise's key administrator job title?
2. Why is a CO able to edit key policies dangerous even without direct `Decrypt` permission?
3. How do Key Owner, Crypto User, Key Custodian, Security Approver, and Auditor differ?
4. Can a RACI table replace KMS key policies? Why or why not?
5. How do dual control, M-of-N quorum, split knowledge, and threshold cryptography differ?
6. Why does a CA root key ceremony require separating CO, custodian, and witness roles?
7. Is a non-exportable private signing key inside an HSM sufficient to prevent unauthorized transaction signing?
8. In envelope encryption, why must the CO distinguish KEK rewrap from re-encrypting with a new DEK?
9. Why should a KEK not be destroyed while wrapped DEKs remain in cold backups?
10. When a JWT signing key stops signing, why might its public verification key still need retention?
11. How could two valid approvals under the Java record model be forged if they originate from an untrusted client?
12. What controls does the Java demo still lack regarding approval replay, role diversity, TOCTOU, and provider state?
13. If a CO is compromised and previously exported key material, is revoking the CO's login sufficient?
14. When is break-glass justified, and how do you keep it from becoming permanent super-admin access?
15. What evidence lets an auditor verify a key ceremony succeeded without reading plaintext keys?
16. Why can an application policy gate not stop a CO who still holds direct KMS API permissions?
17. In a multi-tenant system, through which mechanisms can a CO manage tenant A's keys while being denied access to tenant B?

**Key takeaway:** **The Cryptographic Officer is an administrative role for cryptographic mechanisms—not ownership of all keys or authority to self-approve every action.** Safe key operations require **least privilege, separation of duties, appropriate approvals/quorums, evidenced key ceremonies, IAM/KMS/HSM enforcement at execution points, independent auditing, and complete lifecycle governance**. Protection rests not solely on holding private keys inside an HSM, but on **who may request, who may approve, which actions the device permits, and what evidence proves it**.
