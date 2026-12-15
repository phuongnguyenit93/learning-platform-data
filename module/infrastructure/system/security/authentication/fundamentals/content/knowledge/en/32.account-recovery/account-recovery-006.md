# Recovery Approval — Approving Account Recovery Requests

## Learning Objectives

Users can lose a phone holding a passkey, forget their password, lose access to a recovery email, or suspect an authenticator was stolen. Systems need to help legitimate account owners regain access while preventing attackers from exploiting support workflows to take over accounts.

**Recovery approval** is the controlled decision step for an account recovery request. An authorized person or policy engine evaluates evidence, account state, risk, request history, and change scope before permitting the recovery workflow to proceed. Approval only authorizes a specifically defined recovery action; it does not by itself prove the person holding a device is the account owner, nor does it directly grant access.

A secure workflow separates three concerns: verifying the requester, approving the request per policy, and completing recovery via a short-lived challenge bound to the exact account and request. After completion, the system must manage old credentials, sessions, tokens, and security notifications according to policy.

This lesson belongs to the **Account recovery** chapter of the **SECURITY_AUTHENTICATION_FUNDAMENTALS** module. The module explores credentials, passwords, MFA, passkeys, certificates, tokens, sessions, identity linking, and account recovery. Recovery approval ties these elements into an auditable decision workflow when normal authentication methods are no longer usable.

After this lesson, you will be able to:

- Distinguish recovery approval from authentication, identity proofing, account recovery, and authorization.
- Design the recovery request lifecycle from initiation through approval, rejection, expiration, and completion.
- Evaluate account ownership evidence and required assurance levels for each recovery type.
- Choose automated policy, single reviewer, dual control, or quorum models based on risk.
- Apply separation of duties, reviewer reauthentication, and anti-collusion controls.
- Bind approval decisions to the exact subject, request, target credential, and expiration.
- Defend against social engineering, request flooding, replay, race conditions, and recovery abuse.
- Design notifications, cooling-off periods, fallbacks, and dispute/appeal workflows.
- Revoke at-risk credentials/sessions and securely issue new authenticators.
- Build an audit trail, a Java policy model, and a test suite for recovery approval.

## 1. What Problem Does Recovery Approval Solve?

Account recovery restores account control when users cannot complete normal sign-in. Triggers include a forgotten password, lost passkey device, lost security key, lost TOTP phone, changed phone number, or suspected account compromise.

If the process is too permissive, attackers can persuade support to change an email, reset MFA, or issue new credentials to them. If it is too rigid, legitimate users get locked out and may look for ways to circumvent controls.

Recovery approval establishes a controlled decision checkpoint. Before permitting changes affecting access, the system must know:

- Which account the request targets and who initiated it.
- What evidence the requester still holds to prove account control.
- Which credentials are lost, suspected compromised, or need replacement.
- Whether proposed changes affect email, phone number, passkeys, MFA, sessions, or admin privileges.
- Whether indicators of compromise, social engineering, unfamiliar devices, or anomalous requests exist.
- Which person or policy has authority to decide.
- Whether approval is bounded in scope, time, and usage count.
- What steps the requester must complete post-approval to finish recovery.

### Example

An employee loses the phone holding their sole passkey. They call the help desk asking to remove the old passkey, add a personal email as the recovery address, and restore sign-in access.

If support agents check only name and employee ID before approving, any attacker knowing those details can seize the account. A better controlled workflow will:

1. Create a recovery case with a unique ID specifying the lost credential.
2. Collect remaining evidence, such as a pre-issued recovery code, a backup authenticator, or verification via a registered organizational channel.
3. Evaluate risk signals and inspect recent account changes.
4. Route to an independent reviewer for approval if the request exceeds automated thresholds.
5. Approve with strict scope: permit enrolling a new passkey after the claimant completes a challenge; do not automatically alter the recovery email without separate evidence.
6. Notify old and appropriate organizational channels.
7. Upon completion, revoke the lost passkey, at-risk sessions, and related token families.

Approval is a workflow decision, not a "trust the caller" button, and must never rest solely on information an attacker can easily look up.

## 2. Distinguishing Approval, Proofing, Authentication, and Authorization

| Concept | Question answered | Example |
| --- | --- | --- |
| **Identity proofing** | Was the initial identity profile established with appropriate evidence? | Cross-checking employee records against an authoritative source |
| **Authentication** | Does the accessor control an enrolled authenticator? | Signing in with a passkey |
| **Account recovery** | How do we restore control when normal sign-in is no longer feasible? | Replacing a lost passkey with a new credential |
| **Recovery approval** | Does a specific recovery request satisfy policy to proceed? | A reviewer approves an authenticator replacement case |
| **Authorization** | Which actions is a principal or reviewer permitted to take? | Support agents can create cases but cannot self-approve |
| **Credential enrollment** | How is a new credential registered and bound to the account? | User creates a new passkey after recovery is permitted |

These concepts complement each other. Someone may pass identity proofing at account creation yet lose an authenticator years later. Recovery approval does not repeat full proofing in every instance; it evaluates evidence and risk for the specific recovery request. If initial evidence is questionable or identity binding appears wrong, the workflow may require re-proofing.

### Approval Does Not Replace Authentication

A reviewer can approve a case, yet the requester must still complete a recovery ceremony designed to bind the outcome to the account. Never grant a login session merely because a staff member clicked Approve.

### Approval Does Not Replace Authorization

A reviewer allowed to view cases is not automatically allowed to approve them. A system administrator is not allowed to self-approve recovery for their own account. Role, scope, tenant, separation of duties, and conflict-of-interest must all be verified independently.

## 3. Classifying Recovery Requests Before Approval

Not every request carries identical risk. Resetting a password while holding an active passkey differs sharply from stripping all MFA and changing the primary contact channel.

| Request type | Available evidence | Key risks | Suggested controls |
| --- | --- | --- | --- |
| Forgotten password, passkey still held | Existing passkey or trusted session | Old credential exposed | Passkey reauthentication, reset with notification |
| Lost one authenticator, backup method remains | Recovery code or other authenticator | Attacker abuses fallback | Verify backup method, revoke exact credential |
| Lost all authenticators | Independent evidence, supplemental proofing, review | Account takeover via help desk | Enhanced review, dual control, or in-person workflow |
| Change recovery email/phone | Existing session and current evidence | Attacker switches channel to suppress alerts | Step-up, notify old channel, cooling-off |
| Privileged account | Hardware key, organizational verification, manager/security approval | Admin or production plane compromise | Multi-party approval, phishing-resistant evidence |
| Suspected compromised account | Incident evidence, logs, trusted device | Attacker maintaining active sessions | Freeze sensitive changes, incident review |
| Corporate/service account | Owner, manager, system owner, certificate inventory | Wrong owner or workload credential swap | Owner approval and PKI/workload workflow |
| Deceased or incapacitated user account | Legal records or authorized representative | Data disclosure, improper ownership transfer | Dedicated legal workflow; never use standard recovery |

Route cases by request type and impact. Never let requesters select a low-risk category to bypass stronger approval workflows.

## 4. Evidence Used in Recovery Review

Reviewers must evaluate evidence by what it proves, its issuing source, and whether an attacker could control it. A verified contact channel proves only channel access at verification time; it does not inherently prove legal identity or account ownership.

### Evidence Categories

- **Active authenticator:** passkey, security key, TOTP, or another trusted device. Typically direct proof of control over an enrolled credential.
- **Recovery code:** pre-issued backup code stored privately by the user. Codes need high entropy, single-use enforcement, and revocability.
- **Active session:** a previously authenticated session, though session age, device, assurance, and takeover signs must be checked. A stolen cookie is not trustworthy evidence simply because the server still accepts it.
- **Verified contact channel:** previously bound email/phone. Useful for notifications or challenges, but should not be sole evidence for high-risk recovery.
- **Organizational sources:** HR records, managers, directory, or service owners. Reviewer and contact channels must be verified via independently managed sources.
- **Identity proofing evidence:** government IDs, authoritative data sources, or in-person verification when required by policy. Verify validity, claimant binding, and privacy.
- **Registered device/credential:** device certificates or security keys can help prove control; check revocation status and scope.
- **Incident evidence:** login alerts, credential modifications, user reports, or incident records. These are investigative signals and do not by themselves prove the requester owns the account.

### Multi-Dimensional Evaluation

| Dimension | Question reviewers should ask |
| --- | --- |
| Source | Who issued or confirmed the evidence? Is the source authoritative for this attribute? |
| Freshness | When was the evidence verified? Could it have changed or been revoked since? |
| Independence | Are the pieces of evidence truly independent, or do they depend on one email/device? |
| Binding | Is the evidence bound to the right subject and recovery request? |
| Integrity | Could it have been altered, replayed, or transferred from another case? |
| Purpose | Does the evidence actually prove what policy requires? |
| Conflicts | Is any data contradictory or anomalously changed? |
| Fallbacks | Does the user have another valid method if they cannot use the default evidence? |

### Avoid Mechanical Point-Scoring

Three weak signals do not necessarily equal one strong piece of evidence. Knowing a name, birth date, and email proves nothing if all three can be scraped from public or breached sources. Policy may use risk scores for routing, yet mandatory controls such as an existing authenticator, independent evidence, or dual-role approval must still be satisfied.

## 5. Recovery Request Lifecycle

Every request needs explicit states and controlled transitions. Never use a single boolean `APPROVED` flag for the entire workflow.

### Suggested States

| State | Meaning | Suggested valid transitions |
| --- | --- | --- |
| `INITIATED` | Request newly created | `EVIDENCE_PENDING`, `CANCELLED`, `EXPIRED` |
| `EVIDENCE_PENDING` | Waiting for claimant to submit evidence | `UNDER_REVIEW`, `CANCELLED`, `EXPIRED` |
| `UNDER_REVIEW` | Policy/reviewer evaluating | `APPROVED`, `REJECTED`, `NEEDS_MORE_EVIDENCE` |
| `NEEDS_MORE_EVIDENCE` | Insufficient basis for decision | `EVIDENCE_PENDING`, `EXPIRED`, `REJECTED` |
| `APPROVED` | Recovery permitted within defined scope | `COMPLETION_PENDING`, `EXPIRED`, `REVOKED` |
| `REJECTED` | Request denied | `APPEAL_PENDING` or `CLOSED` |
| `COMPLETION_PENDING` | Waiting for claimant to complete challenge and enrollment | `COMPLETED`, `EXPIRED`, `REVOKED` |
| `COMPLETED` | Recovery completed | Terminal state |
| `CANCELLED` | Cancelled by user or system | Terminal state |
| `EXPIRED` | Deadline passed | Terminal state |
| `REVOKED` | Decision revoked due to new evidence/risk | Investigation or new case |

State names may vary by implementation, but approval must remain distinct from completion. An `APPROVED` case does not mean the account has been recovered.

### Workflow Diagram

```mermaid
stateDiagram-v2
    [*] --> INITIATED
    INITIATED --> EVIDENCE_PENDING
    EVIDENCE_PENDING --> UNDER_REVIEW
    UNDER_REVIEW --> NEEDS_MORE_EVIDENCE
    NEEDS_MORE_EVIDENCE --> EVIDENCE_PENDING
    UNDER_REVIEW --> APPROVED
    UNDER_REVIEW --> REJECTED
    APPROVED --> COMPLETION_PENDING
    COMPLETION_PENDING --> COMPLETED
    INITIATED --> CANCELLED
    EVIDENCE_PENDING --> CANCELLED
    UNDER_REVIEW --> CANCELLED
    APPROVED --> EXPIRED
    COMPLETION_PENDING --> EXPIRED
    APPROVED --> REVOKED
    COMPLETION_PENDING --> REVOKED
    REJECTED --> [*]
    COMPLETED --> [*]
    CANCELLED --> [*]
    EXPIRED --> [*]
    REVOKED --> [*]
```

Every state transition must log actor, timestamp, reason code, policy version, and correlation ID. Clients must never submit the next state directly. The backend must verify the current state and perform conditional updates.

## 6. Automated Decision vs. Human Approval?

Simple recoveries can be handled automatically when remaining evidence is sufficiently strong and policy permits. High-risk cases, conflicting evidence, or privileged accounts typically require human review.

| Model | When appropriate | Risks to manage |
| --- | --- | --- |
| Automated policy | Strong authenticator remains, valid recovery code, bounded changes | Rule bugs, stale data, automation abuse |
| Single reviewer | Moderate-risk cases, small organizations, audited | Insider threat, social engineering, human error |
| Two independent reviewers | Privileged accounts or loss of all authenticators | Collusion, both reviewers relying on the same weak evidence |
| Multi-role quorum | Critical accounts, owner changes, or production privileges | Processing delays, coordination, and availability |
| Security/legal review | Fraud indicators, identity disputes, or legal requirements | Extended timelines, data protection needs |

### Criteria for Selecting an Approval Model

- Asset value and impact of mistakenly granting access.
- Assurance level of available evidence.
- Number of lost or suspected compromised authenticators.
- Account role: regular user, admin, finance approver, service owner.
- Whether the change is reversible.
- Fraud, insider threat, or social engineering signals.
- Legal, contractual, and organizational policy requirements.
- Ability to meet SLAs without degrading assurance.

Policies must specify clear thresholds, roles, and exceptions. Avoid vague rules like "a manager may approve if needed" without specifying which manager, how they are verified, and when a second reviewer is mandatory.

## 7. Separation of Duties and Dual Control

**Separation of duties** isolates the initiator, verifier, and approver so no single individual can fabricate evidence, self-verify, and grant access. **Dual control** requires at least two independent people or roles to approve a critical action together.

### Principles

- Requesters must never approve their own requests.
- Agents opening a case do not automatically hold approval rights for that case.
- Reviewers must hold the proper role and reauthenticate before approving.
- Under dual control, the two reviewers must be distinct individuals; two accounts belonging to the same person do not count.
- The second reviewer must independently examine evidence and decide, not rubber-stamp the first reviewer.
- Managers must not approve if they stand to benefit or have a conflict of interest.
- Emergency overrides require a dedicated policy, justification, time limit, and heightened auditing.

### Quorum

For privileged accounts, policy might require 2 of 3 roles: account owner manager, security reviewer, and system owner. Quorum must draw from a predefined eligible reviewer pool; requesters cannot add arbitrary reviewers after creating a case.

Define:

- Minimum required affirmative votes.
- Mandatory participating roles.
- Which reviewers are barred due to conflicts.
- Whether a single rejection acts as a veto or triggers escalation.
- How to handle a reviewer losing permissions mid-review.
- Vote and case expiration windows.
- Rules if policy changes while a case is open.

### Do Not Let Two Reviewers Rely on One Weak Source

Dual control does not create assurance by itself. If both reviewers call the exact same phone number controlled by an attacker, both are deceived identically. Require independence of both roles and evidence sources, and evaluate evidence lineage.

## 8. Reviewer Authentication and Approval Console

Reviewers are high-privilege principals within the workflow. If a reviewer's account is compromised, an attacker can approve recoveries across other accounts.

### Protecting Reviewers

- Require strong MFA, preferring phishing-resistant authentication for sensitive cases.
- Enforce recent reauthentication immediately prior to approving or rejecting.
- Validate role, tenant, case scope, and conflict-of-interest server-side.
- Restrict approval permissions by recovery type and risk level.
- Prevent reviewers from editing evidence or target accounts without creating a revision/audit entry.
- Separate sensitive data viewing rights from approval rights where viewing is unnecessary.
- Alert on anomalous reviewer sign-ins and role changes.
- Enforce shorter session timeouts on high-privilege approval consoles.

### What the Reviewer Console Must Display

- Internal subject/account ID and account sensitivity tier.
- Request type, lost credential, and proposed replacement credential.
- Inspected evidence, its source, timestamp, outcome, and limitations.
- Risk signals and unresolved contradictions.
- Recent recovery history and related security modifications.
- Policy version, approval requirement, and quorum status.
- Exact action permitted upon approval.
- Approval expiration and conditions.
- Mandatory justification when approving, rejecting, or requesting more evidence.

Do not expose full national ID numbers, document photos, or raw biometric data if the reviewer does not need them. Mask sensitive details and audit every evidence access.

### Approving Inside a Trusted Console

Email or chat notifications should only alert reviewers of pending cases and direct them to the official console. Never use an email button as the final approval mechanism without strong authentication, anti-CSRF, case scope verification, and reauthentication. Never accept decisions based solely on unverified calls or messages.

## 9. Binding Approval to the Exact Recovery Request

An approval becomes dangerous if it merely records "approved user X" without specifying credentials, actions, and expiration. An attacker could swap the target after the reviewer approves.

### Approval Scope

An approval record should bind at least:

- Unique recovery request ID.
- Subject/account ID.
- Recovery type and credentials to revoke/replace.
- Permitted action: reset password, enroll passkey, replace TOTP, update recovery channel, or another specific action.
- Evidence references and evaluation results.
- Risk classification and policy version.
- Reviewer IDs, roles, and decision timestamps.
- Required vote count and quorum status.
- Expiry, single-use completion limit, and usage status.
- Target authenticator/channel, where known and safely bindable.
- Justification and audit correlation ID.

Approval for "password reset" must never automatically authorize changing recovery email, deleting all MFA, or granting admin roles. Each change must be covered by its own policy and approval scope.

### Snapshots and Immutability

When review begins, capture an immutable snapshot of the request and evidence references. If the requester subsequently changes the recovery type, target credential, email, or device, create a new revision or return the case to review. Never silently mutate request data underneath an existing approval.

### One-Time Completion Token

Once approval is reached, the server may issue a random completion token:

- High entropy and short-lived.
- Single-use only.
- Bound to request ID, subject, and appropriate session or transaction context.
- Authorizes only the exact approved action.
- Stored server-side as a hash/token reference rather than raw token.
- Avoid placing tokens in URLs exposed to browser history, referrers, or analytics when safer alternatives exist.
- Invalidated when the request is revoked, expired, or completed.

A completion token is not a general login session; it only allows completing one specific recovery step.

## 10. Risk Signals, Social Engineering, and Abuse Prevention

Attackers regularly target support workflows because they can exploit time pressure, empathy, or gaps in a reviewer's context.

### Signals to Evaluate

- Multiple recovery requests for the same account within a short window.
- Multiple accounts sharing the same device, phone number, or evidence.
- Requests to simultaneously change email, phone, and all authenticators.
- Requests immediately following password changes, credential additions, or anomalous logins.
- New device/IP paired with credential compromise or unusual activity.
- Requester pressuring staff to skip steps, keep requests secret from the account owner, or shift approvals to personal channels.
- Reviewers receiving out-of-band requests from callers claiming senior rank.
- Conflicting evidence, unavailable sources, or tampering indicators.
- Target account or credential changes occurring post-approval.

IP, geolocation, ASN, and device fingerprints are supporting signals; none prove identity alone. Evaluate holistically, recognizing that legitimate users travel, share networks, or replace devices.

### Help Desk Anti-Social-Engineering Controls

- Use published workflows and authoritative verification sources; never treat caller-supplied info as sole evidence.
- Never call back a phone number just read by the caller; use numbers already recorded in a trusted directory.
- Never bypass dual control for "emergencies" over phone or chat.
- Never send OTPs or completion tokens to reviewers or managers.
- Never disclose account existence or recovery status prior to proper authentication.
- Empower staff to halt and escalate cases when pressured.
- Train staff on scenarios impersonating executives, vendors, colleagues, or support staff.
- Audit all overrides and review clusters of unusual cases handled by the same agent.

### Rate Limiting and Anti-Enumeration

- Limit request rates by account, IP/device, and other relevant dimensions.
- Use external messages that do not disclose whether an account exists.
- Prevent requesters from probing which email or phone number is attached to an account.
- Enforce cooldowns after repeated failed attempts.
- Detect automation and duplicate evidence.
- Do not permanently lock accounts solely because an attacker spams recovery requests; avoid denial-of-service risks.

## 11. Cooling-Off Periods and Security Notifications

Certain recovery changes warrant a waiting period so the rightful owner can spot and contest them. Cooling-off periods are especially valuable when changing recovery email/phone numbers, removing the last authenticator, or recovering privileged accounts.

### When to Use a Waiting Period

- Loss of all authenticators requiring manual review.
- Changing the primary recovery channel.
- Adding a new credential after risky remote proofing.
- Admin accounts or accounts with financial authority.
- Suspicious device/session signals.
- Inability to verify via previously enrolled methods.

Waiting periods must align with risk and legal rules rather than a single arbitrary duration across all services. Emergency procedures may allow exceptions, provided they require stronger evidence, independent approvers, and dedicated auditing.

### Notifications

Notify previously verified channels on recovery requests, approvals, new credential enrollments, or recovery channel updates. Messages should state:

- That a recovery request or security change occurred.
- Timestamp and action type.
- How to report if the recipient did not initiate the request.
- Official channels to reach support.
- Whether the state is completed or pending.

Never include completion tokens, OTPs, passwords, or sensitive data in notifications. Never send links containing bearer tokens that directly grant control.

### Dispute Mechanism

If the account owner reports they did not initiate recovery, the system should:

1. Halt or freeze pending actions per policy.
2. Flag the case for security review.
3. Gather incident context without asking the user for secrets.
4. Revoke unused challenges and completion tokens.
5. Inspect active sessions and credentials.
6. Alert security/help desk per workflow.
7. Prevent the original requester from proceeding using an old approval.

## 12. Completing Recovery After Approval

Approval only unlocks the next step. The claimant must still complete a secure ceremony to provision new credentials and bind them to the exact subject.

### Completion Workflow

1. The user accesses the official recovery channel.
2. The backend validates completion token, request ID, subject, expiry, and approval/quorum state.
3. The backend confirms the case is unrevoked, the account is unsuspended, and risk policy has not changed.
4. The user proves control over the final challenge via a policy-approved method.
5. The user enrolls a new authenticator or resets credentials within approved scope.
6. The backend persists the new credential and verifies enrollment succeeded.
7. The backend revokes lost/compromised authenticators and related tokens/sessions per policy.
8. The backend consumes the completion token and transitions the case to `COMPLETED` via transaction/CAS.
9. Notifications are sent to appropriate old and new channels.
10. The user signs in with the new authenticator; only then is a normal session issued under standard authorization.

### Do Not Over-Reset Everything Automatically

- If only one passkey is lost, resetting the password may be unnecessary.
- If the recovery email is suspected compromised, do not send the completion token there.
- Upon takeover signs, revoke other sessions and at-risk credentials.
- If the account is suspended, recovery must not automatically lift the suspension.
- If approved only for password reset, never allow changing owner, role, or payment destinations.

### Revoking Old Credentials

Upon completion, evaluate old credentials by type and status:

- Passkey on a lost device: remove that credential from the registry.
- Lost TOTP device: revoke the seed/credential and associated recovery codes.
- Exposed refresh tokens: revoke the token family.
- At-risk session cookies: revoke sessions and increment session version/auth epoch.
- Exposed certificate: revoke via PKI process and verify CRL/OCSP or status propagation.
- Exposed API key: revoke the key and audit activity performed with it.

Never delete audit records of revoked credentials. Retain metadata required to detect reuse or support investigations.

## 13. Account State and Recovery Locks

Account state can change after a recovery request is approved. The backend must recheck eligibility at completion time.

Account states may include `ACTIVE`, `SUSPENDED`, `LOCKED`, `DEPROVISIONED`, or `PENDING_DELETION` depending on organizational design. Recovery approval must never transition an account back to `ACTIVE` without separate authority and workflow.

If an account is suspended for fraud or an incident:

- Users may submit an appeal or provide evidence.
- No new credentials or sessions are issued until the suspension is resolved per policy.
- Preserve the audit trail and related evidence.
- If suspended in error, require an authorized reviewer to lift it via a separate decision.
- Separate credential-loss recovery from suspension appeals.

Recovery locks can prevent concurrent cases for the same subject. When a new case opens, pending older cases may be cancelled or merged per policy, preventing two concurrent cases from approving conflicting emails or credentials for the same account.

## 14. Java: Modeling Recovery Approval

The following example illustrates decision policy and separation of duties. It does not verify documents, perform WebAuthn, compute fraud scores, or replace database transactions.

```java
import java.time.Instant;
import java.util.Set;

enum RecoveryStatus {
    INITIATED,
    EVIDENCE_PENDING,
    UNDER_REVIEW,
    NEEDS_MORE_EVIDENCE,
    APPROVED,
    REJECTED,
    COMPLETION_PENDING,
    COMPLETED,
    EXPIRED,
    CANCELLED,
    REVOKED
}

enum RecoveryAction {
    RESET_PASSWORD,
    REPLACE_PASSKEY,
    REPLACE_TOTP,
    CHANGE_RECOVERY_CHANNEL,
    REVOKE_SESSIONS
}

enum ReviewerRole {
    SUPPORT_AGENT,
    SECURITY_REVIEWER,
    ACCOUNT_OWNER_MANAGER,
    SYSTEM_OWNER
}

enum ApprovalDecision {
    APPROVE,
    REJECT,
    REQUEST_EVIDENCE
}

record RecoveryRequest(
        String requestId,
        String subjectId,
        RecoveryAction action,
        RecoveryStatus status,
        String policyVersion,
        Instant expiresAt
) {}

record Reviewer(
        String reviewerId,
        String personId,
        Set<ReviewerRole> roles,
        boolean stronglyAuthenticated,
        boolean active
) {}

record ApprovalVote(
        String reviewerId,
        ApprovalDecision decision,
        Instant decidedAt,
        String reasonCode
) {}

record ApprovalPolicy(
        Set<ReviewerRole> eligibleRoles,
        int requiredApprovals,
        boolean requireIndependentReviewers
) {}

class RecoveryApprovalPolicy {

    boolean canVote(
            RecoveryRequest request,
            Reviewer reviewer,
            String requesterId,
            String requesterPersonId,
            Set<String> existingReviewerIds,
            Set<String> existingReviewerPersonIds,
            Instant now,
            ApprovalPolicy policy) {

        if (request == null || reviewer == null || policy == null
                || now == null || requesterId == null
                || requesterPersonId == null
                || reviewer.reviewerId() == null
                || reviewer.reviewerId().isBlank()
                || reviewer.personId() == null
                || reviewer.personId().isBlank()
                || reviewer.roles() == null || reviewer.roles().isEmpty()
                || policy.eligibleRoles() == null
                || policy.requiredApprovals() < 1
                || existingReviewerIds == null
                || existingReviewerPersonIds == null
                || !reviewer.active()
                || !reviewer.stronglyAuthenticated()
                || request.status() != RecoveryStatus.UNDER_REVIEW
                || request.expiresAt() == null
                || !now.isBefore(request.expiresAt())) {
            return false;
        }

        if (reviewer.reviewerId().equals(requesterId)
                || reviewer.personId().equals(requesterPersonId)
                || existingReviewerIds.contains(reviewer.reviewerId())) {
            return false;
        }

        boolean hasEligibleRole = reviewer.roles().stream()
                .anyMatch(policy.eligibleRoles()::contains);

        if (!hasEligibleRole) {
            return false;
        }

        return !policy.requireIndependentReviewers()
                || !existingReviewerPersonIds.contains(reviewer.personId());
    }
}
```

This covers only a portion of voting eligibility checks. Production code must enforce conflict-of-interest absence, role/tenant scope, distinct reviewer identity, recorded vote counts, policy version, evidence completeness, and case status. Quorum calculations must occur server-side; never accept vote counts or reviewer lists from clients.

### Atomic Approval Pseudocode

```sql
-- SQL pseudocode: lock case or use optimistic version/CAS.
BEGIN;

-- Verify case is UNDER_REVIEW, unexpired, and matching policy version.
-- Verify reviewer is authorized, not the requester, and has not yet voted.
INSERT INTO recovery_approval_votes (
    request_id, reviewer_id, decision, reason_code, decided_at
) VALUES (
    :request_id, :reviewer_id, 'APPROVE', :reason_code, :now
);

-- Compute quorum from persisted valid votes server-side.
-- If quorum is met, transition status conditionally:
UPDATE recovery_requests
SET status = 'APPROVED',
    approved_at = :now,
    version = version + 1
WHERE request_id = :request_id
  AND status = 'UNDER_REVIEW'
  AND expires_at > :now
  AND version = :expected_version;

COMMIT;
```

If zero rows are updated or the transaction conflicts, do not issue a completion token. Retries must re-read persisted state and votes rather than inserting duplicate votes or executing twice.

### Completion Pseudocode

```sql
-- SQL pseudocode: complete only an approved, unexpired request.
BEGIN;

UPDATE recovery_requests
SET status = 'COMPLETED',
    completed_at = :now,
    version = version + 1
WHERE request_id = :request_id
  AND subject_id = :verified_subject_id
  AND status = 'COMPLETION_PENDING'
  AND expires_at > :now
  AND version = :expected_version;

-- Only if exactly one row was updated:
-- consume completion token, persist new credential,
-- revoke old credentials/sessions per policy in the same transaction
-- or use a transactional outbox for external systems.

COMMIT;
```

Calls to IdPs, email providers, or token services may live outside the database transaction. Use an outbox, idempotency keys, and bounded retries; track per-step status so a case never reports `COMPLETED` while an old credential remains unrevoked.

## 15. Common Implementation Mistakes

| Mistake | Consequence | Prevention |
| --- | --- | --- |
| Requiring only email OTP to reset MFA | Email compromise leads to account takeover | Independent evidence and risk-based policy |
| Reviewers trusting caller-supplied info | Help desk social engineering | Verified sources and reliable callback workflows |
| Case creator self-approving | Single insider can seize accounts via workflow | Separation of duties and conflict checks |
| Dual control sharing the same weak evidence | Both reviewers deceived together | Independence of both roles and evidence sources |
| Approval bound only to subject | Target credential/action altered post-approval | Bind request, action, credential, policy, and expiry |
| Non-expiring approvals | Old decisions reused months later | Short expiry and re-evaluation when risk changes |
| Treating `APPROVED` as `COMPLETED` | Session issued before enrollment/recovery ceremony | Separate approval from completion |
| Reusable completion tokens | Replay to change credentials repeatedly | Single-use tokens with atomic consumption |
| Client-asserted quorum state | Bypassing reviewers or votes | Compute quorum server-side from persisted votes |
| Reviewers without reauthentication | Hijacked reviewer session approves cases | Strong authentication and freshness |
| Notifications containing bearer links | Tokens leak via email/history/referrer | Keep secrets out of notifications; complete via secure flow |
| No cooling-off for major changes | Attacker switches contacts and suppresses alerts | Cooling-off periods and old-channel alerts |
| Recovery failing to revoke old credentials | Attacker keeps using lost authenticators | Revoke credentials/sessions/token families per policy |
| Ignoring account suspension checks | Recovery inadvertently unlocks suspended accounts | Recheck account state prior to completion |
| Concurrent cases running in parallel | Two conflicting credentials or channels provisioned | Recovery locks, version/CAS, and deduplication |
| Treating provider failures as success | Old tokens remain valid while UI shows complete | Outbox, retries, and explicit partial states |
| Logging raw evidence | Exposes IDs, OTPs, tokens, and sensitive data | Redaction, access control, and retention |
| No appeals path | Legitimate users denied without recourse | Review/appeal using alternative evidence |
| Unaudited emergency overrides | Insiders bypass controls silently | Dedicated policy, dual control, and enhanced auditing |

## 16. Recovery Approval Test Matrix

| Case | Action/input | Expected outcome |
| --- | --- | --- |
| Recovery with backup authenticator | Claimant verifies using active passkey | Flow permitted per policy without bypass |
| Loss of all authenticators | Only self-declared email supplied | Sensitive recovery not auto-approved |
| Valid recovery code | Unused code bound to subject | Accepted per policy and consumed once |
| Recovery code replay | Resubmit consumed code | Rejected |
| Expired evidence | Stale document or expired approval | Require fresh evidence/approval |
| Conflicting evidence | Organizational source disagrees with claimant | `NEEDS_MORE_EVIDENCE` or review |
| Verification source unavailable | Authoritative API times out | Defer/pending; never auto-approve |
| Requester self-approval | Reviewer ID matches requester | Vote rejected |
| Reviewer lacks role | Agent authorized only to open cases | Cannot approve |
| Stale reviewer session | Reauthentication outside freshness window | Require reviewer to reauthenticate |
| Two reviewers, same person | Two accounts belonging to one principal | Does not satisfy dual control |
| Quorum unmet | Missing one mandatory vote | Case remains `UNDER_REVIEW` |
| Quorum met | Enough independent reviewers and required roles | Transitions to `APPROVED` once |
| Duplicate vote | Reviewer submits identical vote again | Idempotent or duplicate rejected |
| Expired approval | Completion attempted past expiry | Rejected |
| Target credential changed post-approval | Request modifies action or email | Invalidate approval or create new revision/review |
| Completion token replay | Reuse consumed token | Rejected |
| Completion token wrong subject | Token for user A used for user B | Rejected |
| Account `SUSPENDED` | Case `APPROVED` but account suspended pre-completion | Does not complete |
| Session revoked | Old session revoked mid-recovery | Cannot use old session to finish |
| User disputes request | Account owner reports unauthorized request | Cancel/revoke pending approval and escalate to security review |
| Recovery channel change | Update email/phone | Notify old channel and enforce cooling-off per policy |
| Old credential unrevoked | Token service fails after new enrollment | Do not report `COMPLETED`; hold partial/retry state |
| Two concurrent cases | Same subject has two active requests | Lock/deduplication prevents competing credentials |
| Privileged account recovery | Admin loses all MFA | Dual control/quorum and strong evidence |
| Help desk social engineering | Caller demands skipping steps | Agent halts and escalates for review |
| Account enumeration | Request recovery for nonexistent email | External response discloses no account state |
| Audit redaction | Inspect events and logs | No OTPs, tokens, passwords, or raw evidence |

Beyond unit tests, run integration tests covering multiple reviewers, slow callbacks, retries, concurrent cases, account suspension, IdP/token-service outages, notification failures, outbox replays, and evidence-store access control. Use simulated accounts and evidence in fixtures; never place production secrets into test data.

## 17. Recovery Approval Design Checklist

Before shipping the workflow, answer:

1. **Scope:** What type of recovery is requested, and which credentials/actions will change?
2. **Evidence:** Which authenticators, recovery codes, sessions, or organizational sources remain? What does the evidence prove?
3. **Risk:** What privileges does the account hold? Are there signs of takeover, fraud, insider threat, or request flooding?
4. **Decision model:** Automated, single reviewer, dual control, or quorum? Why is that level appropriate?
5. **Separation:** Are requester, agent, reviewer, and approver independent? Are conflicts of interest blocked?
6. **Reviewer assurance:** Do reviewers hold the right roles and recent strong reauthentication?
7. **Approval scope:** Is the decision bound to request ID, subject, action, credential, policy version, and expiry?
8. **State machine:** Are states and transitions enforced server-side?
9. **Completion:** How does the claimant complete the final challenge/enrollment? Are tokens single-use and short-lived?
10. **Revocation:** How are old credentials, sessions, refresh-token families, or certificates revoked?
11. **Notification:** How are old channels notified? Are cooling-off and dispute mechanisms included?
12. **Failure handling:** How are provider outages, reviewer timeouts, or revocation failures represented?
13. **Privacy:** What data do reviewers see? How long is evidence kept? Are logs redacted?
14. **Auditing:** Are actor, decision, reason, policy version, votes, and correlation IDs captured?
15. **Appeals:** Do wrongly rejected legitimate users have an alternative path and appeals workflow?

## 18. Applied Exercise

An enterprise system lets employees sign in with a passkey and TOTP. An employee loses their phone, calls the help desk, and asks to delete all MFA, change the recovery email to a personal address, and receive a new session. Currently, the help desk checks only name, employee ID, and manager name. The agent creating the case can also click Approve themselves. Approvals never expire and omit which credential is being changed. After approval, the system sends a reusable reset token link to the new email.

**Tasks:**

1. Identify at least eight weaknesses in the current workflow.
2. Design suitable evidence both when a backup passkey remains and when all authenticators are lost.
3. Propose approval models for regular employees, administrators, and service owners.
4. Design separation of duties, reviewer reauthentication, and dual control.
5. Specify fields that must be bound in the approval record and completion token.
6. Design the state machine from `INITIATED` to `COMPLETED`, including `NEEDS_MORE_EVIDENCE`, `EXPIRED`, and `REVOKED`.
7. Add old-channel notifications, cooling-off, and how account owners contest fraudulent requests.
8. Describe the completion ceremony, new passkey enrollment, and revocation of old credentials/sessions.
9. Write tests for self-approval, duplicate-person reviewers, token replay, account suspension, concurrent cases, and provider revocation failures.

**Self-assessment hints:** Name and employee ID can be public; knowing a manager's name does not prove the caller is the employee. Approvals must be independent, scope-limited, and time-bounded. A new email supplied by the requester cannot be the sole recipient of completion tokens. Approval does not mean recovery is finished; new credentials must be enrolled safely and old credentials handled per policy.

---

**Key takeaway:** Recovery approval is a controlled decision specifying **who may proceed with account recovery, which credentials may change, based on what evidence, and within what time window**. Secure designs separate requesters from reviewers, authenticate reviewers, enforce immutable approval scope, defend against replay and social engineering, apply appropriate notifications and cooling-off, and finish with enrollment plus old credential revocation. An approved case is not yet a recovered account; status reaches `COMPLETED` only once every step is verified and recorded.
