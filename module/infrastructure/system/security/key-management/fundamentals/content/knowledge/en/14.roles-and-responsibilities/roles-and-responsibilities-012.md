# Break-glass access – Emergency access privileges in cryptographic key management

**Break-glass access** (emergency access privileges) is a mechanism enabling an authorized individual or team to **perform specific privileged operations during extraordinary situations, with explicit bounds on purpose, duration, scope, and audit evidence**. In cryptographic key management, it may be used to **restore decryption capability, isolate an exposed key, repair KMS/HSM configuration, or handle loss of normal administrative paths**.

The name "break glass" evokes breaking a glass box for emergency equipment: used only during genuine incidents, never as a daily shortcut. The crucial distinction is that **opening an emergency path does not mean skipping all security controls**; sound designs switch to a **pre-defined controlled workflow** featuring approvals, bounded privileges, monitoring, revocation, and post-incident review.

This lesson belongs to the **Roles and responsibilities** chapter of **SECURITY_KEY_MANAGEMENT_FUNDAMENTALS**. Break-glass must be designed alongside the full key lifecycle—**generate → provision → store → use → rotate → revoke → destroy**—connecting symmetric cryptography, asymmetric cryptography, digital signatures, KMS/HSM, envelope encryption, IAM, access control, and auditing.

> **Core principle:** Break-glass is a **governed exception**, never an unmonitored "super-admin" account. Emergency recovery capabilities must exist **before an incident**, be tested, rely on independent trust roots, and never accidentally create new exposure points for DEKs, KEKs, private keys, or sensitive data.

## 1. When is break-glass access needed?

Situations that may warrant emergency access include:

1. **Loss of KMS admin path:** normal authorization/provisioning systems fail while decryption must be restored for critical operations.
2. **Indicators of key exposure:** unauthorized signing, decryption, or unwrapping must be blocked faster than routine approval queues complete.
3. **IAM misconfiguration:** operators are locked out of a key management domain and need minimal access restored under approved procedures.
4. **Deployment region failure:** backup paths or HSM/KMS recovery must be activated via provider-supported mechanisms.
5. **DR data recovery:** key access or unwrap operations are needed for a defined dataset and window after verifying authority and incident scope.
6. **PKI or signing incident:** a suspected compromised signing key must be halted, trust transitioned to a new key, and consumers protected.

**Never activate break-glass** simply because a developer wants quick debugging, a pipeline lacks an IAM permission, someone is on vacation, or a routine task is waiting on normal review. Those cases call for fixing **access requests / Just-in-Time (JIT) privileges** or on-call schedules—never turning emergency exceptions into standing access.

### 1.1. Distinguishing privilege types

| Mechanism | Purpose | How granted? |
| --- | --- | --- |
| **Standing role-based privileges** | Routine operations per assigned responsibility. | Restricted via IAM/RBAC/ABAC and key usage; reviewed periodically. |
| **JIT / Privileged Access Management (PAM)** | Temporary elevated access for planned work. | Requires request, duration, approval, and scope; normally non-emergency. |
| **Break-glass access** | High-risk incidents when normal paths cannot respond. | Per emergency runbook, dedicated identities or recovery mechanisms, heightened monitoring. |
| **HSM recovery/quorum** | Recovering or executing multi-party HSM actions. | Per HSM technical mechanism; may form **part** of break-glass. |
| **Cloud root/owner accounts** | Platform-level top administrative authority. | Should not automatically serve as break-glass; follow provider model and org controls. |

**A break-glass account and break-glass permissions are not always identical.** Some platforms maintain pre-provisioned emergency identities; others grant JIT privileges through a special flow or rely on provider-managed recovery mechanisms. Never assume every KMS/HSM exposes a `BreakGlass` API or permits exporting keys to "rescue data."

## 2. Threat model: break-glass mitigates one risk while introducing others

An emergency path protects against **loss of availability**. Yet if abused, it can bypass routine safeguards and threaten **confidentiality, integrity, authenticity, and recoverability**.

| Actor / risk | Scenario | Mandatory countermeasures to consider |
| --- | --- | --- |
| **Privileged insider** | Stages fake "emergency" to access DEKs or sign unauthorized transactions. | Independent approval, duty separation, recorded purpose, continuous monitoring. |
| **Stolen credentials** | Attacker compromises a dormant break-glass account. | Strong independent MFA where possible, vault protection for credentials, alert on every login. |
| **IAM/PAM compromise** | Attacker alters role policies or approval flows. | Independent recovery boundary, actor verification, tamper-resistant logs. |
| **Signing/decryption API abuse** | Key stays non-exportable in HSM yet is abused for Sign/Decrypt. | Restrict key IDs, operations, approvals, and usage monitoring—not just banning ExportKey. |
| **Backup/recovery material leak** | KEK/recovery copies sit outside HSM and get stolen. | Use only supported secure backup/restore mechanisms; isolate protection domains. |
| **Restoring stale policy** | Restore re-enables a previously revoked key for signing. | Reconcile latest revocation/compromise status before enabling permissions. |
| **Cascading destruction** | One person deletes both keys and all backups. | Separation of duties, restrict Delete/Destroy, independent DR plans. |
| **Audit disabled or altered** | Emergency path used leaving no trace. | Ship audits outside potentially compromised domain; event-driven alerts. |

**"Zero risk" cannot be achieved with an emergency account alone.** Explicitly define **which actions the mechanism permits** and **which actions stay blocked** even during emergencies.

### 2.1. Why is "unlimited admin" a weak choice?

An account holding `Sign`, `Decrypt`, `Unwrap`, `ExportKey`, `ChangePolicy`, and `ScheduleDeletion` simultaneously can read data, forge transactions, and wipe recovery options. If that credential or its custodian is compromised, the blast radius is immense.

A stronger design separates **well-defined emergency task profiles**: restoring access configs, disabling an exposed key, running Decrypt/Unwrap on an approved recovery dataset, or restoring HSMs via dedicated procedures. Dangerous actions—**exporting private keys, destroying root KEKs, deleting audits**—need separate policies and may **never be permitted through general break-glass**.

## 3. Who is accountable during a break-glass event?

Break-glass stays safe only if no one can "self-request, self-approve, self-execute, and self-confirm." Roles can follow an **illustrative RACI** (R = Responsible, A = Accountable, C = Consulted, I = Informed).

| Activity | Incident commander | Security approver | KMS/HSM operator | Application owner | Auditor/SOC |
| --- | --- | --- | --- | --- | --- |
| Declare incident and urgency | **A/R** | C | C | C | I |
| Approve permission exception | C | **A/R** | I | C | I |
| Activate emergency credential/session | I | A | **R** | I | I |
| Scope key IDs and operations | C | **A** | **R** | C | I |
| Execute recovery/isolation per runbook | A | C | **R** | **R** when app involved | I |
| Revoke access and inspect aftermath | A | **R** | **R** | C | I |
| Reconcile logs, post-review, remediate | A | C | C | C | **R** |

Organizations may choose different titles, yet must ensure **approvers hold authority**, **executors hold capability**, and **auditors remain independent of the emergency user**.

### 3.1. Dual control, quorum, and separation of duties

- **Dual control:** two independent roles must participate in or approve a sensitive action.
- **Quorum / m-of-n:** certain HSM, recovery, or policy workflows require **m of n authorized people** to satisfy conditions together.
- **Separation of duties:** requester, approver, and post-reviewer should not be the same person where risk demands independent checks.

**Two clicks from the same account do not form dual control.** Likewise, two people typing a string into a UI do not automatically create cryptographic quorum: that depends on platform enforcement, authenticated identities, and independent evidence.

For **unreachable approvers**, runbooks must define pre-approved escalation paths (e.g., designated backup on-call), rather than silently skipping verification under SLA pressure.

## 4. Activation criteria and privilege scope

A break-glass request should specify at minimum:

1. **Incident ID** and exact affected systems.
2. **Trigger evidence:** what broke and why normal permission paths cannot resolve it.
3. **Requester and owner:** identities, teams, contacts, strong authentication per policy.
4. **Key/asset scope:** key ID/version, KMS/HSM environment, account, region, tenant, workload, or dataset.
5. **Operation scope:** e.g., `DescribeKey`, `DisableKey`, `Decrypt`/`Unwrap` on approved data; never wildcards.
6. **Time-to-live (TTL):** minimum valid duration for the goal, start/end times, and early revocation mechanism.
7. **Approvals:** who approved, independence from requester as required, and exact approved scope.
8. **Monitoring:** who receives alerts on activation and sensitive calls; where audits land.
9. **Exit criteria:** when it ends, which rights must be disabled, and which data/keys must be reconciled.
10. **Recovery/rollback:** if execution fails or disrupts service, which safe fallback is permitted.

**TTL is not merely a date on a ticket page.** Privileges in IAM/sessions/KMS must genuinely **expire or be revoked** upon expiry, including issued tokens and active sessions where supported. Never assume deleting a ticket instantly kills active credentials.

### 4.1. How tightly should policies restrict scope?

| Attribute | Broad, hard-to-control access | Bounded emergency scope |
| --- | --- | --- |
| **Resource** | Every key across the organization. | One key family/version or incident-specific key IDs. |
| **Operation** | All administrative and cryptographic APIs. | Operations required by the approved runbook. |
| **Tenant** | Decrypts any tenant. | Only the tenant/dataset inside recovery scope. |
| **Time** | Non-expiring credentials. | Short-lived rights, monitored and revoked. |
| **Identity** | Unattributed shared account. | Attributable personal/actor identity even with emergency accounts. |
| **Approval** | One person self-grants and self-approves. | Two independent parties or risk-calibrated quorum. |
| **Audit** | Local logs deletable by the privileged user. | Centralized/isolated logs, near-real-time alerting. |

During extreme incidents, not every system supports per-record granularity. When technical granularity falls short, policies must **document the broader scope alongside compensating controls**—live observation, tight time limits, senior sign-off—rather than pretending IAM enforces tenant isolation.

## 5. Preparing mechanisms before an incident strikes

Emergency paths must never be invented for the first time while KMS is already down.

### 5.1. Emergency identities and credentials

- Prepare per **provider-supported models**, never planting backdoors in application code.
- Store credentials or recovery mechanisms in an **isolated store/recovery domain**, avoiding shared failure domains with primary IAM.
- Require **MFA or phishing-resistant authentication** compatible with operational constraints, verifying the backup path still works when primary infrastructure fails.
- Restrict access holders and maintain **contact lists and on-call backups**.
- Monitor **failed logins, successful logins, and policy changes** on emergency identities.
- Never use them for routine maintenance; bind every use to a controlled incident/ticket.

**Never store break-glass passwords in wikis, emails, repositories, or unprotected docs.** When using physical seals or managed password vaults, verify unsealing, auditing, and credential rotation post-use.

### 5.2. HSMs and recovery material

In some HSMs, recovery tasks demand **security officer roles, backup tokens, recovery cards, or quorums**. Exact steps depend on the product. Developers and operators **must never assume they can extract plaintext private keys/KEKs** simply because break-glass was activated.

If a key is **non-exportable**, recovery relies on official provider-supported mechanisms. **Non-exportable does not mean automatically backed up/restorable**; test beforehand, track key provenance, and drill procedures safely.

### 5.3. Avoiding circular bootstrap dependencies

Example: all break-glass credentials live inside a vault encrypted by the very KMS that just failed; during an outage, credentials cannot be fetched to fix KMS. That is a **circular dependency**.

A sound recovery design knows: who authenticates when the identity provider fails, where audits go when primary logging goes down, how approvals occur if internal networks are degraded, and which KMS/HSM holds keys protecting recovery copies.

**Never solve bootstrapping by leaving a static plaintext root key lying around uncontrolled.** Fallback paths require protection, bounded privileges, and tested governance.

## 6. Break-glass workflow from activation to post-review

~~~mermaid
flowchart TD
    START["Detect incident potentially needing emergency access"] --> TRIAGE["Incident commander triages severity and scope"]
    TRIAGE --> NEED{"Can normal/JIT rights resolve safely in time?"}
    NEED -->|Yes| NORMAL["Use normal workflow"]
    NEED -->|No| REQUEST["Create request: incident, key scope, operations, TTL"]
    REQUEST --> APPROVE["Authenticate and obtain independent/quorum approval per policy"]
    APPROVE --> GATE{"Criteria met?"}
    GATE -->|No| DENY["Deny or escalate per runbook"]
    GATE -->|Yes| ACTIVATE["Grant time-bound session/rights, emit alerts"]
    ACTIVATE --> EXECUTE["Execute exact runbook and govern key usage"]
    EXECUTE --> AUDIT["Audit every action + out-of-band monitoring"]
    AUDIT --> EXIT["Revoke rights, terminate sessions, rotate credentials as needed"]
    EXIT --> VERIFY["Reconcile IAM, KMS state, data, and consumers"]
    VERIFY --> REVIEW["Independent post-incident review and runbook update"]
~~~

### 6.1. Step 1 – Confirm break-glass is truly necessary

Identify the root issue: missing routine JIT rights, broken IAM, or active data exposure requiring faster key isolation? The incident commander must confirm **no lower-privilege path can meet the objective**.

A slow service alert alone is not grounds to grant `Decrypt` across an entire key store. The fix might just be quotas, queues, or app configuration.

### 6.2. Step 2 – Authenticate and approve

Verify requester and approver against a **trusted identity source or emergency procedure**, ensuring the approver is **a distinct principal**. If an HSM quorum is mandated, satisfy the real HSM quorum rather than just marking `approved=true` in a ticket.

Tickets should capture incident severity, why normal permissions cannot suffice, resource/key ID list, operations, TTL, business risk, and exit criteria—**never secret keys**.

### 6.3. Step 3 – Provision and alert

Activate a **short-lived session or temporary role** via IAM/PAM/provider mechanisms. Fire alerts to the Security Operations Center (SOC), KMS/HSM owners, and application teams. Where platforms lack automatic TTL expiry, enforce **two-person verified manual revocation** with an explicit deadline.

Tie every grant to **principal, incident ID, grant ID, and policy version**. Never rely solely on IP allowlists in place of user authentication.

### 6.4. Step 4 – Execute and monitor

Run only actions specified in the runbook. For instance, to decrypt backup set A, never grant Sign on signing key B. Data-destructive actions like key deletion require separate prerequisites and dependency checks.

Record **KMS request ID, key reference, action, actor, timestamp, and outcome**; never record DEKs/KEKs, private keys, plaintext, seeds, recovery shares, or credentials. For sensitive incidents, apply independent observation or session recording **protected against secret exposure**.

### 6.5. Step 5 – Exit emergency mode

Once the objective completes or TTL expires:

1. Revoke roles/sessions and any lingering tokens per provider mechanisms.
2. Remediate **exposed or used credentials**: rotate/reissue per policy.
3. Verify key policies returned to intended state with no lingering broad permissions.
4. Reconcile all executed `Decrypt`, `Sign`, `Disable`, and `Reenable` calls.
5. Check data, wrapped DEKs, trust mappings, backups, and consumers for unintended side effects.
6. Finalize audits, assess impact scope, and schedule root-cause fixes.

**Permission expiration does not mean the incident is over.** Unauthorized plaintext copies or altered trust policies may still exist; independent post-review is mandatory.

## 7. Break-glass when managing KEKs, DEKs, and envelope encryption

In **envelope encryption**, applications encrypt data with **DEKs** while KMS/HSM protects DEKs under **KEKs**. Emergency tasks may involve restoring `Unwrap`/`DecryptDataKey` access for specified wrapped DEKs and ciphertexts.

~~~mermaid
flowchart LR
    REQ["Incident and approved restore request"] --> GATE["Check identity, key ID, tenant, TTL, approval"]
    GATE --> KMS["KMS/HSM: Unwrap/DecryptDataKey"]
    STORE["Ciphertext + wrapped DEK + key version + AAD"] --> KMS
    KMS --> APP["Authorized app/restore worker"]
    APP --> VERIFY["AEAD tag, encryption context, data authorization"]
    VERIFY --> RESTORE["Restore approved dataset"]
    GATE --> AUDIT["Audit and alerts"]
    KMS --> AUDIT
~~~

Distinguish three control layers:

- **KMS IAM:** which workload may invoke operations on the KEK.
- **Encryption context/AAD:** data bound to **tenant, purpose, object** per protocol/SDK support.
- **Application/data authorization:** whether the recovery operator holds authority over **that exact dataset**.

A successful KMS `Decrypt` **does not prove** the operator may read every ciphertext under that KEK. Scope datasets by incident and owner rather than granting wildcards because "we don't know which DEKs."

### 7.1. When a KEK is suspected compromised

Break-glass may be used to **halt further unauthorized operations, lock or update a key policy, provision a new key version, and coordinate recovery**. However:

- **Rotating the KEK** or **rewrapping DEKs** does not cure old data if DEKs already leaked.
- If the KEK leaked as raw material, historical DEKs wrapped under it require re-evaluation.
- `DisableKey` can block **legitimate applications too**, requiring service continuity and data protection plans.
- `ScheduleKeyDeletion`/destruction can permanently lose data while dependent ciphertexts/backups remain.

Responders and data owners must map **blast radius** using **key inventory, versions/predecessors, wrapped DEK dependencies, and backups** before irreversible steps.

### 7.2. When restoring from backups

A data snapshot may need predecessor KEKs, older DEKs, exact AAD, and ciphertext metadata. Break-glass **must never skip key versions** or adopt "try every key until something decrypts" as a recovery strategy.

Restores must verify:

1. **Consistent restore point:** data and matching key versions exist.
2. **Provider-supported recovery:** key material recovers via tested methods.
3. **Current revocation state:** never accidentally revive revoked signing/identity keys from old snapshots.
4. **Tenant scope:** process only incident-authorized data.
5. **Decryption and integrity:** check AEAD tags, key context, and representative output data.
6. **Cleanup:** emergency rights and temporary secrets removed afterward.

## 8. Break-glass for digital signatures, PKI, and HSMs

For **Ed25519/ECDSA/RSA-PSS** signing private keys, break-glass demands extra caution. Anyone holding `Sign` can mint **cryptographically valid signatures** under organizational identity if business checks are bypassed.

| Need | Sound approach | Never implicitly accept |
| --- | --- | --- |
| Release signing key suspected exposed | Disable signing access, rotate S1 → S2, update verifier trust. | Using private key S1 itself to sign an "expiration notice" without trusted channels. |
| Signing HSM unavailable | Use approved failover/recovery path, or pause releases per policy. | Exporting plaintext private key to sign on an arbitrary laptop. |
| Bulk TLS/mTLS certificates expired | Reissue/roll identities via PKI, verify trust and workload identities. | Disabling certificate or hostname verification. |
| Must verify old signatures | Retain public keys/certificates, time evidence, and historical trust policy. | Re-enabling `Sign` on a retired private key. |
| Verification key/JWKS tampered | Restore trust mapping from authoritative source; investigate forged records. | Trusting a new public key merely because it sits in a key registry. |

**Destroying a private signing key does not stop public keys from mathematically verifying historical signatures.** Yet if compromised, applications must evaluate **signature trustworthiness** by timestamp and policy. Break-glass trust updates need independent evidence so one person cannot swap public keys and legitimize forged signatures.

**Non-exportable HSMs** keep private keys inside hardware boundaries, yet **do not stop abuse of an authorized `Sign` API**. Break-glass should constrain signing by workflow, message type, reason, and time wherever supported, avoiding unbounded `Sign` access merely because an incident is underway.

## 9. Java 17: illustrative policy gate for a break-glass request

The Java 17 example below simulates **metadata checks prior to requesting IAM/PAM/KMS execution**. It demonstrates binding **incident ID, actor, key ID, operation, tenant, duration, and two independent approvals**.

> **Limitation:** This snippet **grants no real KMS permissions, authenticates no real identities, issues no IAM tokens, and executes no HSM quorums**. It illustrates an educational **policy gate** only. Production requires approvals from trusted authentication sources, enforcement in **IAM/PAM/KMS/HSM**, tamper-resistant audit logs, and durable persistence.

~~~java
import java.time.Instant;
import java.time.temporal.ChronoUnit;
import java.util.Set;

public final class BreakGlassPolicyDemo {
    enum Operation {
        DESCRIBE_KEY,
        DECRYPT_FOR_APPROVED_RESTORE,
        SIGN,
        EXPORT_KEY,
        SCHEDULE_KEY_DELETION
    }

    record EmergencyGrant(
            String incidentId,
            String requester,
            String targetKeyId,
            String tenantId,
            Set<Operation> allowedOperations,
            Set<String> verifiedApprovers,
            Instant issuedAt,
            Instant expiresAt,
            boolean active) {}

    record Attempt(
            String actor,
            String targetKeyId,
            String tenantId,
            Operation operation,
            Instant at) {}

    record Decision(boolean allowed, String reasonCode) {}

    // Metadata gate illustration only; grant fields must originate
    // from an authoritative approval/IAM system, never client claims.
    static Decision check(EmergencyGrant grant, Attempt attempt) {
        if (grant == null || attempt == null
                || grant.incidentId() == null
                || grant.incidentId().isBlank()
                || !grant.active()) {
            return new Decision(false, "NO_ACTIVE_INCIDENT_GRANT");
        }

        if (grant.issuedAt() == null || grant.expiresAt() == null
                || !grant.issuedAt().isBefore(grant.expiresAt())
                || grant.expiresAt().isAfter(
                        grant.issuedAt().plus(30, ChronoUnit.MINUTES))
                || attempt.at() == null
                || attempt.at().isBefore(grant.issuedAt())
                || !attempt.at().isBefore(grant.expiresAt())) {
            return new Decision(false, "EXPIRED_OR_INVALID_TTL");
        }

        if (grant.requester() == null
                || !grant.requester().equals(attempt.actor())
                || grant.targetKeyId() == null
                || !grant.targetKeyId().equals(attempt.targetKeyId())
                || grant.tenantId() == null
                || !grant.tenantId().equals(attempt.tenantId())) {
            return new Decision(false, "ACTOR_KEY_OR_TENANT_MISMATCH");
        }

        if (grant.verifiedApprovers() == null
                || grant.verifiedApprovers().contains(grant.requester())
                || grant.verifiedApprovers().stream()
                    .filter(id -> id != null && !id.isBlank())
                    .distinct().count() < 2) {
            return new Decision(false, "INDEPENDENT_APPROVALS_REQUIRED");
        }

        // Demo allows only two operations; Sign, Export, Destroy always blocked.
        if (attempt.operation() == null
                || (attempt.operation() != Operation.DESCRIBE_KEY
                    && attempt.operation()
                        != Operation.DECRYPT_FOR_APPROVED_RESTORE)
                || grant.allowedOperations() == null
                || !grant.allowedOperations().contains(
                        attempt.operation())) {
            return new Decision(false, "OPERATION_NOT_ALLOWED");
        }

        return new Decision(true, "POLICY_METADATA_ACCEPTED");
    }

    public static void main(String[] args) {
        Instant now = Instant.now();

        // Demo: assumes incident and approvers were authenticated
        // by an independent system. Never hardcode identities or
        // blindly trust unvalidated inputs in production.
        EmergencyGrant grant = new EmergencyGrant(
                "INC-2026-017",
                "recovery-operator-1",
                "kms/prod/billing/kek-v4",
                "tenant-billing-A",
                Set.of(Operation.DESCRIBE_KEY,
                       Operation.DECRYPT_FOR_APPROVED_RESTORE),
                Set.of("security-approver-1", "incident-commander-2"),
                now,
                now.plus(15, ChronoUnit.MINUTES),
                true);

        Attempt permitted = new Attempt(
                "recovery-operator-1",
                "kms/prod/billing/kek-v4",
                "tenant-billing-A",
                Operation.DECRYPT_FOR_APPROVED_RESTORE,
                now.plus(1, ChronoUnit.MINUTES));

        Attempt forbidden = new Attempt(
                "recovery-operator-1",
                "kms/prod/billing/kek-v4",
                "tenant-billing-A",
                Operation.EXPORT_KEY,
                now.plus(1, ChronoUnit.MINUTES));

        Attempt expired = new Attempt(
                "recovery-operator-1",
                "kms/prod/billing/kek-v4",
                "tenant-billing-A",
                Operation.DESCRIBE_KEY,
                now.plus(16, ChronoUnit.MINUTES));

        System.out.println(check(grant, permitted));
        // Decision[allowed=true, reasonCode=POLICY_METADATA_ACCEPTED]
        System.out.println(check(grant, forbidden));
        // Decision[allowed=false, reasonCode=OPERATION_NOT_ALLOWED]
        System.out.println(check(grant, expired));
        // Decision[allowed=false, reasonCode=EXPIRED_OR_INVALID_TTL]

        // NEVER print key material, IAM tokens, or plaintext to console.
    }

    private BreakGlassPolicyDemo() {}
}
~~~

### 9.1. Takeaways from the example

1. **Incident binding:** every privilege carries `incidentId`, preventing unmotivated emergency access.
2. **Principal binding:** the requester must match the executing actor; a ticket approved for person A does not authorize person B.
3. **Key/tenant scope:** a grant for Billing tenant A cannot operate on another key or tenant.
4. **TTL:** the demo caps validity at 30 minutes and rejects attempts after `expiresAt`.
5. **Independent approval:** requires two approvers distinct from the requester; approver identities **must be verified in real systems**.
6. **Operation allowlist:** `Sign`, `ExportKey`, and `ScheduleKeyDeletion` are always denied in the demo; no wildcards.
7. **Fail closed:** missing data, inactive grants, or mismatched scope return `allowed=false`.

### 9.2. Why this code cannot protect production alone

- A Java object with `active=true` and `verifiedApprovers` **can be forged by callers** if read straight from requests. Grants must come from a **trusted workflow** with server-side integrity verification.
- **`Decision` true does not grant real privileges.** IAM/PAM must validate principal, action, resource, conditions, and timestamps at **the enforcement point**—not just an `if` in application code.
- Lacks **replay protection, session revocation, persistence, append-only auditing, rate limiting, concurrency, KMS policy enforcement**, and authentication challenges.
- The demo checks `tenantId` merely as metadata; production must enforce **permissions on real datasets/objects**, distrusting caller-asserted tenant strings.
- The code does not execute **physical/cryptographic m-of-n** HSM quorums. `Set<String>` cannot substitute for HSM quorum.
- The **30-minute and 2-approver bounds are illustrative only**; real systems calibrate to sensitivity and operational capabilities.

**Safe design:** Applications express intent via gates, while **IAM/KMS/HSM independently deny** unauthorized principals. When state sync fails, fail closed or fall back to **separately prepared, controlled emergency procedures**, never silently bypassing policy.

## 10. What developers must implement in applications

Even when Security and the KMS/HSM team administer break-glass, developers remain responsible for:

- **Never building backdoor endpoints** like `/admin/decrypt-all` skipping authentication or controls.
- **Enforcing data authorization** in recovery paths, not merely IAM Decrypt on the KEK.
- **Using exact key ID/version and encryption context/AAD**, including for backup records.
- **Never logging plaintext DEKs, KEKs, private keys, emergency tokens, or recovery secrets.**
- **Designing read compatibility** to decrypt older ciphertexts across rotation instead of forcing mismatched `current` aliases.
- **Supporting cache/session invalidation** and halting use of compromised keys post-incident.
- **Separating business privileges** across recovery, digital signing, and key deletion.
- **Monitoring errors/resource limits** so emergency recovery jobs don't exhaust KMS quotas, queues, or memory.
- **Writing negative tests** for wrong actor, wrong tenant, wrong key ID, expired TTL, missing approvers, and forbidden operations.
- **Supplying dependency metadata** to key inventory, data owners, and DR teams for safe decisions.

Developers may build a dedicated **recovery runner mode**, yet it must still use standard crypto libraries and KMS APIs. Never build a "faster" decrypt hack with AES-ECB, private key exports, or disabled tag checks just because it's an emergency.

## 11. Auditing, monitoring, and minimum evidence

Break-glass demands some of the **strictest auditing** because it shifts permission boundaries. Track these events:

| Event | Required metadata | Must never record |
| --- | --- | --- |
| **EmergencyAccessRequested** | Incident ID, requester, reason code, key scope, operations, TTL. | Passwords, recovery tokens, or secrets. |
| **EmergencyAccessApproved/Denied** | Approvers, policy version, timestamp, criteria/quorum. | HSM shares, OTPs, or authentication secrets. |
| **EmergencyAccessActivated** | Principal/session/grant ref, scope, expiry, auth source. | Plaintext access tokens. |
| **KMSOperationExecuted/Denied** | Key ID/version, operation, request ID, actor, outcome, timestamp. | DEKs/KEKs, private keys, plaintext, raw HSM command secrets. |
| **EmergencyAccessExpired/Revoked** | Grant ID, revocation state, timestamp, executing actor. | Sensitive data irrelevant to audit. |
| **PostIncidentReview** | Reconciliation result, impact scope, remediations, owner. | Credential copies or unauthorized customer data. |

Configure **immediate or near-real-time alerts** whenever emergency identities activate, `Decrypt`/`Sign` rates spike, or key policies change. Audit logs must be **protected from alteration by the privileged user**—e.g., shipped to a separate account/admin domain per platform capabilities.

**A "break-glass login succeeded" log is insufficient:** the organization needs to know **what was done, to which keys, why, and with what impact**. Equally, missing logs from one source never prove no action occurred if log delivery failed or retention lapsed.

### 11.1. Filtered event sample

~~~json
{
  "eventType": "BREAK_GLASS_KMS_ACTION",
  "incidentRef": "INC-2026-017",
  "actorRef": "recovery-operator-1",
  "approvalRef": "approved-emergency-grant",
  "keyRef": "kms/prod/billing/kek-v4",
  "operation": "DecryptDataKey",
  "scopeRef": "billing-restore-batch-A",
  "result": "ALLOWED_BY_POLICY",
  "policyVersion": "emergency-kms-policy-v2",
  "requestCorrelationId": "opaque-request-id"
}
~~~

This is **illustrative data only**, not a live audit event. A record stating `ALLOWED_BY_POLICY` does not substitute for KMS proof that the operation ran; reconcile against provider audits and recovery job results.

## 12. Regular drills and recovery objectives

An untested break-glass mechanism may **fail right when needed most**. Run **tabletop exercises** and **approved drills** using synthetic data or isolated environments.

### 12.1. What drills must verify

1. Reaching the right on-call responders/approvers when internal tools are unavailable.
2. Authenticating via fallback paths without bootstrapping through the broken KMS.
3. Activating privileges strictly for approved key IDs/operations.
4. Confirming KMS/HSM genuinely denies other keys, `ExportKey`, or expired TTL calls.
5. Delivering audits and alerts to SOC/owners even if a primary monitoring region fails.
6. Recovering data using exact wrapped DEKs/KEKs and versions.
7. Avoiding accidental reactivation of revoked signing keys or certificates.
8. Revoking all lingering privileges and credentials/sessions afterward.
9. Meeting approved **RTO** and **RPO** targets where applicable.
10. Logging any deviations from the runbook with assigned remediation owners before the next drill.

**Drills are never an excuse to decrypt real production data without authorization.** Use dedicated test keys, synthetic data, and isolated DR environments; when production testing is strictly necessary, obtain special scope approval and safeguards.

### 12.2. Suggested KPIs

| Metric | Meaning | Interpretation caveat |
| --- | --- | --- |
| **Time to authorized activation** | Time from verified trigger to active privilege. | Never optimize by skipping needed approvals. |
| **Grant TTL compliance** | Adherence to grant durations and revocations. | Verify real sessions/tokens, not just tickets. |
| **Approval separation** | % activations meeting independent approvers/quorum. | Must verify authoritative identity sources. |
| **Audit coverage** | % sessions/operations reconciled to source audits. | Missing event streams must not pass as safe. |
| **Recovery success** | % drills restoring data, exact key versions, and right permissions. | Include negative tests and DR cases. |
| **Post-incident review completion** | Completed post-reviews and remediations. | Do not measure merely by ticket closure count. |

Quantitative targets must match key type, data classification, and operational needs; no single fixed TTL/RTO/quorum fits every system.

## 13. Real-world scenario: Billing Service loses its decryption path

**Context:** Billing Service encrypts invoices with **AES-256-GCM**. Each DEK is wrapped under **billing-kek-v4** in KMS. An unintended IAM change blocks production from calling `DecryptDataKey`. Ciphertexts and wrapped DEKs remain intact.

### 13.1. Sound response

1. **SRE confirms error:** `AccessDenied` began after a policy deploy; no sign of lost key material.
2. **Incident commander triages:** critical service impacted; normal policy remediation cannot complete within approved SLAs.
3. **Security approvers validate request:** scoped to **billing-kek-v4**, affected tenant/batch, explicit IAM recovery or Decrypt permissions, short TTL, and named operator.
4. **KMS operator activates access:** uses supported PAM/IAM without exporting KEKs or DEKs to staff laptops.
5. **Billing recovery worker checks data authorization:** decrypts only approved invoices using matching wrapped DEKs, encryption context, and AAD.
6. **Live monitoring:** KMS audits and security monitoring reconcile `DecryptDataKey` by key ID, actor, outcome, and call volume.
7. **Fix root cause:** deploy permanent policy fix through authorized change workflow without unintended privilege expansion.
8. **Exit:** revoke emergency session, reconcile accessed records, inspect IAM diff, update runbooks and tests.

### 13.2. Wrong responses

- **Attaching `kms:*` to every service role** to make Decrypt work again.
- Disabling tenant checks in Billing Service because "it's only for restore."
- Logging plaintext DEKs and full invoices to debug KMS errors.
- Restoring an old IAM snapshot that resurrects revoked signing keys or roles.
- Deleting KEK v4 and creating a new KEK without checking DEKs wrapped exclusively under v4.

**Conclusion:** Fixing permissions never requires opening the whole key vault. Break-glass restores **operational capability** while preserving **data boundaries, key usage policies, and auditing**.

### 13.3. Alternate scenario: private signing key exposed

Suppose Payment Service signs events with S1 while Ledger Service trusts public key S1. When private key S1 is suspected compromised:

- Security may need to urgently **block Sign on S1** or disable principals permitted to use S1.
- The signing team generates/provisions S2 per policy; verifiers obtain public key S2 from a trusted source before cutover.
- Ledger must address **historical signatures** and potential forgeries during S1's exposure window, rather than blindly accepting every signature with `kid=S1`.
- Break-glass must never be used to **export S1** for "investigation" unless a specialized, vetted procedure permits it; most investigations rely on metadata and audits.
- Post-revocation, verify **zero lingering S1 Sign rights** and confirm consumer trust updates across scope.

## 14. Common mistakes

| Mistake | Consequence | Mitigation |
| --- | --- | --- |
| Treating break-glass as a daily root account | Loses exception status; hard to spot abuse. | Dedicated process, incident binding, alert on every use. |
| Storing emergency credentials inside the system they must recover | Inaccessible during outages. | Independent recovery trust domain; bootstrap drills. |
| Sharing one account's password/OTP among staff | Cannot attribute who acted. | Individual identities or designed attribution, vault/PAM. |
| Skipping MFA/approvers when "too urgent" | Raises hijacking and insider abuse risk. | Pre-approved backup escalation procedures. |
| Approver is also the requester | Breaks separation of duties. | Independent approval/quorum per risk level. |
| Granting `*` across all of KMS | Can decrypt, sign, and destroy out-of-scope keys. | Scope by key, action, time, principal, and tenant if supported. |
| Enforcing TTL only in tickets, not IAM sessions | Real credentials stay live. | Real revocation and post-exit verification of tokens/sessions. |
| Allowing ExportKey for faster recovery | Private keys/KEKs may leak permanently. | Use native HSM/KMS recovery, approved wrap/escrow. |
| Skipping AEAD tag or data authorization checks | Accepts tampered data or reads wrong tenant. | Preserve full verification and authorization during restores. |
| Restoring old IAM/trust snapshots without revocation sync | Exposed keys reactivate. | Reconcile against authoritative revocation sources first. |
| Destroying KEK immediately upon compromise | Can lose data and backup readability. | Dependency inventory, rewrap/re-encrypt plan, approvals. |
| Rotating KEK while ignoring exposed DEKs | Old ciphertexts remain readable. | Evaluate DEK replacement and re-encryption across scope. |
| Disabling KMS audits for throughput during emergencies | Blind to unauthorized actions. | Protect independent audit pipelines and monitoring. |
| Failing to clean up grants/caches post-incident | Temporary emergency rights turn permanent. | Expiry, revocation, credential reissue, post-review. |
| Drilling only "login succeeded" | Unknown whether data and exact key versions restore. | Full end-to-end drills, negative tests, RPO/RTO. |
| Pasting emergency secrets into tickets/chat | Leaks credentials/key material out of scope. | Record references and sanitized evidence; never copy secrets. |

## 15. Break-glass design and operations checklist

Before approving a design, verify:

1. **Triggers:** Which situations qualify as emergencies, and who holds authority to declare them?
2. **Fallbacks:** Has the emergency path been tested when primary IAM/IdP/KMS or regions fail?
3. **Identity:** Who holds credentials, and how are MFA and attribution enforced?
4. **Approvals:** Are separation of duties, dual control, and quorums calibrated appropriately?
5. **Scope:** Are privileges restricted by key ID, operation, workload, environment, and tenant where supported?
6. **TTL:** Do IAM/PAM/sessions truly expire and get revoked upon completion?
7. **Recovery material:** If HSM/KMS needs backups, is the method provider-supported and restore-tested?
8. **Non-exportable:** Are out-of-policy exports of private keys/KEKs blocked?
9. **Dependencies:** Can inventory locate affected wrapped DEKs, ciphertexts, archives, signing consumers, and backups?
10. **AEAD/authorization:** Do apps still enforce GCM tags, encryption contexts, and data read authorization?
11. **Trust:** Are revoked signing keys/certificates prevented from reviving during restores?
12. **Auditing:** Are logs protected beyond emergency users' edit reach, with timely alerts?
13. **Destruction:** Do destructive actions still require independent approval and data dependency checks?
14. **Exit:** Do runbooks enforce session revocation, credential rotation, policy checks, and post-reviews?
15. **Drills:** Have both happy paths and failure bounds been safely tested?
16. **Ownership:** Which team owns keeping the runbook updated, drilled, and governing exceptions?

## 16. Self-check questions

1. How does **break-glass access** differ from standing IAM privileges and JIT privileges?
2. Why can an emergency account with unrestricted KMS permissions be riskier than lacking a recovery path?
3. How do **dual control/quorum** differ from one person clicking approve twice?
4. When primary IAM fails, what ensures emergency credentials and approvals still work?
5. Why do `Sign`, `Decrypt`, and `ExportKey` demand different emergency policies?
6. If an application holds KMS Decrypt access, may it skip tenant authorization during recovery?
7. Can a **non-exportable HSM key** still be abused through Sign/Decrypt APIs?
8. When KEK v4 is suspected compromised and wrapped DEKs sit in backups, what must be checked before destruction?
9. Why shouldn't an intact IAM snapshot taken before a revocation be restored verbatim?
10. Is a TTL written inside a ticket enough to ensure emergency privileges expire automatically?
11. If signing key S1 leaks, does rotating to S2 automatically resolve all historical signatures?
12. Why must audit logs sit outside permissions modifiable by break-glass users?
13. Does a successful login drill prove RTO and exact key-version recovery?
14. What must developers support in applications so break-glass never breaks AAD, key usage, or authorization?
15. What must happen right after a break-glass session ends so emergency privileges don't linger?
16. When losing KMS Decrypt due to bad policy, why shouldn't teams export the raw KEK to decrypt temporarily?

**Key takeaway:** **Break-glass access** is an emergency path that is **prepared in advance, reserved for genuine crises, bounded in privilege and duration, independently approved, and strictly audited**. In key management, it never licenses bypassing **key usage, tenant authorization, signature/AEAD tag verification, KMS/HSM custody, or dependency inventory**. A strong mechanism lets organizations **recover safely, isolate exposed keys, revoke access, and sustain the key lifecycle** without turning crises into vectors for secret theft or data destruction.
