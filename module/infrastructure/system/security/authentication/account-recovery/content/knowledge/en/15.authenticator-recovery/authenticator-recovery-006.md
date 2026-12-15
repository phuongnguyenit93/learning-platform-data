# Authenticator Reset Approval — Approving Authentication Factor Resets

## 1. Lesson Objectives and Scope

Within the **Authenticator Recovery** chapter of the **SECURITY_AUTHENTICATION_ACCOUNT_RECOVERY** module, this lesson addresses one question: **who is permitted to approve an authenticator reset, based on what evidence, and within what bounds?**

An authenticator is a means of proving account access, such as a TOTP app, security key, or passkey. When a user loses a phone, loses a key, or can no longer access an authentication factor, permitting enrollment of a new factor can hand over the entire account to the claimant. Therefore, reset approval is a security decision with a specific scope.

After this lesson, learners can:

- Distinguish claimant verification, reset approval, reset execution, and login session issuance.
- Build a decision policy based on evidence, assurance level, and account takeover risk.
- Design permissions for support staff, approvers, and execution services.
- Bind decisions to the exact account, factor, request revision, and expiration.
- Handle concurrency, single-use tokens, session revocation, and multi-service failures.

The decision tables, states, API names, and pseudocode below are **reference designs for this lesson**. They must be tailored to the threat model, identity verification workflow, and deployment architecture. Illustrative timelines are not mandatory thresholds from NIST or OWASP.

## 2. What Exactly Does Approval Authorize?

A clear decision can be expressed as follows:

> Permit account U, within tenant T, to replace authenticator A reported lost with an authenticator of type B, through limited enrollment flow R, before timestamp E, after satisfying conditions C.

This decision does not mean "whoever holds a code gets full control of the account."

| Stage | Question to Answer | Appropriate Output |
| --- | --- | --- |
| Request intake | What does the claimant want to replace, and why? | Pending recovery case |
| Verification | Is evidence sufficient to link the claimant to the account? | Verification result with method, timestamp, and scope |
| Approval | Does policy permit replacing this factor in the current context? | Scoped decision that can expire or be revoked |
| Execution | Is the decision still valid and has control of the new factor been proven? | Authenticator update and protective fences |
| Post-reset login | Can the user authenticate with the new configuration? | New application session per login policy |

Someone may pass verification yet still not be allowed to reset immediately—for example, because the account has an ownership dispute. Conversely, an authorized approver must never skip verification merely because they know the claimant.

If the user can still authenticate at a sufficient assurance level using another registered factor, the situation may belong to the normal authenticator binding or replacement flow. NIST distinguishes this case from recovery when sufficient factors for the desired assurance level are no longer available. [NIST SP 800-63B-4, Authenticator Event Management](https://pages.nist.gov/800-63-4/sp800-63b/events/)

**Reset scope must be minimal:** losing one security key does not automatically lead to deleting all passkeys, changing email, changing the password, and disabling MFA. Every additional change requires its own basis and authority.

## 3. Threat Model Specific to Reset Approval

### 3.1. Typical Attack Path

An attacker has a leaked password without the second factor. They call support, claim they just lost their phone, and request removing TOTP. If support treats knowing the password, date of birth, or employee ID as sufficient, the attacker turns recovery into an MFA bypass path.

Other scenarios to include in design:

| Adversary Capability | Exploitable Point | Control in Reference Design |
| --- | --- | --- |
| Controls victim's email | Receives both verification codes and notification emails | Do not add two signals from the same mailbox as two independent proofs |
| Hijacks an open session | Requests adding a passkey then deleting the old key | Require fresh evidence appropriate to the handling branch |
| Spoofs voice, video, or uses public data | Persuades helpdesk with an urgent story | Fixed verification scripts; re-verify via established channels |
| Compromises support staff account | Self-creates and self-approves cases | Narrow permissions, tenant checks, separation of handlers |
| Sends parallel requests | Reuses evidence or exploits double approvals | Bind evidence to request, lock, and check revisions |
| Modifies request after approval | Turns single-key reset into full MFA reset | Bind decision to an immutable snapshot |
| Enrolls extra credential during recovery | Retains access after victim recovers | Inventory authenticators and detect version changes |

### 3.2. Evidence and Risk Signals Are Two Different Things

Verification evidence supports conclusions about ownership or control. Risk signals inform decisions on whether further checks are needed or fraud indicators exist.

- A pre-issued recovery code that was successfully verified is a form of evidence.
- An identity check outcome following an accepted workflow is a form of evidence.
- Familiar IP, usual country, or a device with an old cookie are contextual signals.
- A plausible story, a manager's name, or a cooperative attitude do not create technical evidence.

Never let a low risk score compensate for missing minimum evidence. Two favorable signals also do not automatically constitute MFA.

OWASP views changing authentication factors as a high-risk operation, recommending re-authentication and warning against relying solely on an existing session. [OWASP Multifactor Authentication Cheat Sheet, Changing MFA Factors](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html#changing-mfa-factors)

## 4. Decision Policy

### 4.1. Preconditions Before Review

The reference design uses five groups of conditions:

1. **Right target:** account and tenant are resolved server-side; the actor is authorized to act on that target.
2. **Sufficient evidence:** a recovery method accepted by the organization for the target assurance level, still valid, and matching the request.
3. **Right scope:** the list of authenticators to replace or revoke is explicitly specified.
4. **Sufficient authority:** the approver has the appropriate role; satisfies separation of duties if policy requires.
5. **No blocking conditions:** no unresolved disputes, revoked evidence, or unassessed security changes.

Condition 2 is a mandatory gate. Only after passing this gate does risk assessment decide whether extra approvers, a cooldown period, or an investigation is required.

### 4.2. Illustrative Decision Table

| Circumstance | Handling Direction | Condition to Proceed |
| --- | --- | --- |
| Another authenticator meeting assurance level remains | Route to re-authenticated factor replacement flow | Prove control of remaining factor and check policy |
| No MFA remains, but policy-compliant recovery evidence set exists | May auto-approve per rules | No blocking condition; decision remains scoped and audited |
| Knows only password and public profile data | Not eligible for approval | Supply an accepted recovery method |
| Code-receiving email was recently changed | Pause review; inspect change chain | Independent basis; do not trust the new address merely because it is on profile |
| Privileged admin account with valid evidence | Route to privileged approval branch | Two qualified, independent people retaining valid authority at execution time |
| Signs of credential compromise or ownership dispute | Route to incident response; do not grant reset | Investigation and incident policy determine next steps |
| No accepted recovery method remains | Reject approval in current state | Guide to organization-approved alternative workflow, if any |

"Not eligible" differs from "proven the claimant is an attacker." The product should state clearly what is missing while avoiding leaking details that help the next attempt spoof better.

If using the **AAL** (Authenticator Assurance Level) concept, evaluate the entire recovery method and authenticator binding workflow against applicable requirements. Having two staff members click approve or picking a long cooldown does not by itself raise AAL.

### 4.3. Do Not Assume Evidence Independence

Confirmation emails and notification emails sent to the same mailbox share a single control point. SMS and an authenticator app on the same phone can both be lost or accessed when the phone is compromised.

In the case record, describe common failure modes rather than merely counting pieces of evidence. A manager confirming employment can add context; it does not implicitly prove the caller is the account owner.

## 5. Case Dossier for Approvers to Make Decisions

The review UI must display sufficient facts and the impact of the action.

| Data Group | Recommended Content |
| --- | --- |
| Case identifiers | Request ID, tenant, partially masked account, creation timestamp |
| Actual request | Lost authenticator type; IDs slated for revocation; factor types permitted to enroll |
| Verification | Method, verifier, outcome, timestamp, expiration, evidence reference |
| Risk | Device changes, recovery channel changes, recent requests, flags needing investigation |
| Policy | Policy version, mandatory conditions, approver count, cooldown duration |
| Impact | Which sessions are revoked; whether sensitive actions are restricted post-recovery |
| Accountability | Intake handler, verifier, prior decisions, and reasons |

Approvers should see a concrete description such as:

> Revoke security key ending in 81D2; permit enrolling one passkey with user verification; terminate old sessions upon completion. Request does not include changing email or lowering MFA requirements.

Free-form notes are untrusted data: escape content in the UI, control links and attachments, and prevent HTML execution. Never display TOTP QR codes, recovery codes, reset tokens, or full identity documents to people who do not need access.

Cases should store references to an access-controlled evidence store rather than copying sensitive identity data across multiple ticket systems.

## 6. Roles, Separation of Duties, and Privileged Approvals

The reference design divides permissions as follows:

| Role | Permitted Actions | Restrictions |
| --- | --- | --- |
| Claimant | Submit evidence, view appropriate progress, cancel own request | Cannot self-confirm evidence validity |
| Intake staff | Create case, guide user, route to group | Cannot grant reset authority themselves |
| Verification staff | Execute assigned workflow, record outcome | Cannot lower passing standards or alter history |
| Approver | Approve or reject within assigned scope | Cannot approve outside tenant or above authority |
| Execution service | Consume valid decisions and apply changes | Cannot skip missing preconditions |
| Security team | Investigate disputes, handle governed exceptions | Every action still carries identity, basis, and audit |

For privileged accounts, a two-person rule must check **two distinct human identities**, not merely two usernames. Do not let the same person use a secondary account for the second approval. Requiring one person from the security team may be mandated depending on the organization.

Approvers need sufficiently fresh re-authentication for sensitive actions. The server checks authority at each decision and re-checks at execution if approval authority could have been revoked.

A user having no remaining authenticator is no reason to relax requirements for approving staff. Staff are a separate trust boundary and must still use internal account protections.

Emergency flows need their own policy: time-bounded grants, controlled scope, and post-event review trails. Do not implement a flag allowing any staff member to bypass verification citing "emergency."

## 7. Request and Decision Lifecycle

### 7.1. States With Clear Business Meaning

~~~mermaid
stateDiagram-v2
    [*] --> SUBMITTED
    SUBMITTED --> VERIFYING
    VERIFYING --> UNDER_REVIEW: Evidence meets conditions
    UNDER_REVIEW --> COOLDOWN: Quorum met, wait required
    UNDER_REVIEW --> APPROVED: Quorum met, no wait required
    COOLDOWN --> APPROVED: Wait ended and re-check passed
    APPROVED --> ENROLLING: Issue scoped enrollment grant
    ENROLLING --> FINALIZING: Control of new factor proven
    FINALIZING --> COMPLETED: Mandatory fences effective
    FINALIZING --> RECOVERY_REQUIRED: Error needing safe continuation
    RECOVERY_REQUIRED --> FINALIZING: Resume with same operation
    VERIFYING --> REJECTED
    UNDER_REVIEW --> REJECTED
    APPROVED --> STALE: Conditions changed
    ENROLLING --> STALE: Conditions changed
~~~

The condensed diagram omits some edges. States prior to applying changes can transition to **CANCELED** or **EXPIRED** per policy. Inside **FINALIZING**, cancellation must become a controlled incident or compensating operation; never merely delete the request once credentials have changed.

- **COOLDOWN:** preliminary decision reached, but using reset authority is not yet permitted.
- **APPROVED:** eligible to issue enrollment grant; no application session created yet.
- **ENROLLING:** claimant is allowed only to perform authenticator binding steps within the approved scope.
- **FINALIZING:** applying configuration and synchronizing security fences.
- **COMPLETED:** changes and completion conditions are all confirmed.
- **STALE:** decision is no longer applicable because the snapshot changed; requires re-evaluation and re-approval.
- **RECOVERY_REQUIRED:** progress may have partially applied; the system holds fences and transitions to safe handling.

The first approval under a two-person policy only adds one sub-decision to the case. It must not move the request to APPROVED before quorum is met.

### 7.2. Waiting Periods Do Not Substitute for Evidence

For example, a product chooses a 12-hour wait for the total-factor-loss branch and permits the enrollment grant to live for 10 minutes. These two numbers merely illustrate two distinct goals: creating a window to detect fraud and limiting the usage window of issued authority.

When the waiting period ends, the system must re-check:

- Are the evidence and decisions still unexpired?
- Have any new objections or alerts arrived?
- Do the approvers' authorities and current policy still permit it?
- Does the account's security configuration still match the snapshot?

If evidence expires before the wait finishes, re-verification is required. Never extend evidence merely by extending the request TTL.

## 8. Binding Decisions to the Exact Operation

### 8.1. Approved Snapshot

An approval should reference an immutable snapshot containing:

~~~text
tenant_id
account_id
request_id
request_revision
operation = REPLACE_AUTHENTICATOR
target_authenticator_ids
allowed_replacement_type
required_verification_properties
evidence_bundle_digest
policy_version
security_config_version
session_revocation_plan
not_before
expires_at
~~~

**security_config_version** represents changes affecting recovery: adding or removing authenticators, changing recovery channels, changing dispute status, and similar events. Do not use a counter that increments on every login if that causes all pending requests to keep invalidating.

**request_revision** increments when the content requiring approval changes. Editing the list of keys to revoke, changing the new factor type, or swapping the evidence bundle must invalidate prior decisions.

If computing a digest, the server must serialize data deterministically. A digest only detects differences when the original is protected; it does not itself prove who approved. Decision authenticity comes from access control, durable records, or signing mechanisms suited to service boundaries.

### 8.2. Checking at Time of Use

Suppose a request is approved at 09:00 to replace key A. At 09:05, the account changes its recovery email or an unconfirmed passkey B appears. At 09:06, the claimant uses the old grant.

If the system only checks the `APPROVED` status, the decision could be applied to a situation different from what the approver reviewed. This is a **time-of-check to time-of-use** bug, where conditions change between checking and using the outcome.

The reference design blocks this with two layers:

1. Bind the decision to the revision and security configuration version.
2. Check current conditions at sensitive state transitions, including the final change commit.

A persisted policy version helps explain historical decisions. It does not allow bypassing a newly effective emergency block. When policy changes, compatibility rules must be defined; if undetermined, route the request back for re-evaluation.

Server-side execution authorization checks and protection of approved data align with OWASP transaction authorization guidance. [OWASP Transaction Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Transaction_Authorization_Cheat_Sheet.html)

## 9. Single-Use Reset Grants and Scoped Recovery Sessions

### 9.1. Distinguishing Three Types of Data

| Component | Role | Usable for Application Login? |
| --- | --- | --- |
| Recovery evidence | Supports verifying the request | Per recovery workflow; not implicitly a session |
| Approval decision | Records authorization of a change | No |
| Grant or recovery session | Permits executing the exact approved enrollment flow | No, holds only limited recovery privileges |

An email saying "your request was approved" is also not login authority.

If implementing grants as opaque tokens, an illustrative choice is generating 32 bytes via a cryptographic random generator, Base64URL-encoding, and storing only the digest server-side. Digests of high-entropy tokens differ from storing passwords or short OTPs; do not mechanically apply the same algorithm to every type of secret.

Server-side records should contain request, revision, tenant, account, scope, expiration, and consumption status. Scope may be **ENROLL_REPLACEMENT_AUTHENTICATOR**; business APIs must reject this credential.

For password reset tokens, OWASP requires secure randomness, expiration, and single-use behavior. This lesson applies those properties to stateful recovery grants while adding bindings to the reset decision. [OWASP Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html)

### 9.2. Atomic Exchange and Consumption

An easy-to-control model:

1. The claimant presents the grant to a dedicated endpoint.
2. The server locks related records and re-checks approval conditions.
3. In the same transaction, mark the grant used and create a limited recovery session.
4. The client receives a dedicated recovery cookie with appropriate protective attributes.
5. The recovery session is usable only to complete the corresponding request.

If the transaction fails, do not leave the grant consumed without a recovery session. If the response is lost after commit, continuation mechanisms must re-authenticate the exact claimant; never hand a recovery session to anyone merely knowing an idempotency key.

"Single-use" must be enforced via atomic state transition or conditional updates. Checking unused then updating in two separate transactions creates a window where two requests both get accepted.

Challenge creation and new-factor verification steps can validly be called repeatedly inside the recovery session. That differs from allowing the original grant to be exchanged multiple times.

### 9.3. Do Not Trigger Changes From Scanned Links

A GET from an email should open an explanatory page, never directly approve or reset. Link scanners and previewers can fetch URLs before the user intentionally confirms.

State-changing steps use appropriate HTTP methods, explicit action confirmation, and CSRF protection if cookie-based. Recovery pages load no third-party trackers; tokens must never enter logs, telemetry, support history, or Referer headers. HTTPS, caching controls, and token-to-session exchange are mandatory implementation details.

An email address or phone number freshly provided by the claimant in a ticket does not automatically become the grant delivery destination. Changing the recovery destination is a separate decision.

## 10. Processing Sketch in a Java Service

The pseudocode below illustrates transaction boundaries and invariant checks. Types and repositories are design symbols, not copy-paste runnable libraries.

### 10.1. Recording an Approval Decision

~~~java
@Transactional
ApprovalOutcome approve(ApproveCommand command, StaffPrincipal staff) {
    // Account is resolved from the request server-side.
    RequestLocator locator = requests.locate(command.requestId());
    access.requireCanReview(staff, locator.tenantId(), locator.accountId());

    // All related write paths use the same lock order: account -> request.
    AccountSecurity account = accounts.lockSecurity(locator.accountId());
    ResetRequest request = requests.lock(command.requestId());

    request.requireSameTarget(locator);
    request.requireRevision(command.expectedRevision());
    request.requireState(UNDER_REVIEW);

    Policy policy = policies.currentFor(account);
    staffAuth.requireFreshAuthentication(staff, policy.approverAuthRule());
    access.requireCurrentApprovalAuthority(staff, request, account);
    separation.requireEligiblePerson(staff.personId(), request, policy);

    evidence.requireSufficientAndFresh(request, account, policy);
    risk.requireNoBlockingCondition(request, account, policy);
    snapshots.requireMatchesCurrentSecurity(request, account);

    // Unique constraint on request + revision + personId.
    approvals.insertUniqueDecision(
        request.id(), request.revision(), staff.personId(),
        request.snapshotDigest(), command.reasonCode()
    );

    Quorum quorum = approvals.validQuorum(request, account, policy);
    if (quorum.isSatisfied()) {
        request.recordApprovalWindow(
            policy.notBefore(clock.instant()),
            policy.expiresAt(clock.instant())
        );
        request.moveTo(policy.requiresCooldown() ? COOLDOWN : APPROVED);
    }

    audit.appendDecision(request, staff.personId(), command.reasonCode());
    return ApprovalOutcome.from(request);
}
~~~

Helpers in the example have explicit business contracts: checking evidence is not merely comparing a `verified` column to `true`; quorum must check decisions matching the exact snapshot, unexpired, with approvers still holding valid authority.

A unique constraint helps prevent two approvals by the same person from counting as two. Decision records and audits must persist within the same transaction. If forwarding audits to another system, write an outbox record in the transaction to avoid losing events if the process crashes after commit.

### 10.2. Committing the Replacement Factor

Proving control of the new factor runs beforehand; the result is stored as a server-side pending record bound to the challenge and recovery session. Never accept a client flag saying "verified."

~~~java
@Transactional
FinalizeOperation beginFinalize(
        UUID recoverySessionId,
        UUID pendingEnrollmentId,
        String idempotencyKey) {

    RecoveryLocator locator =
        recoverySessions.locateAuthenticated(recoverySessionId);

    AccountSecurity account = accounts.lockSecurity(locator.accountId());
    ResetRequest request = requests.lock(locator.requestId());
    RecoverySession session = recoverySessions.lock(recoverySessionId);

    session.requireMatches(request, account);
    session.requireNotRevokedAndScoped(ENROLL_REPLACEMENT_AUTHENTICATOR);

    // Retry only reads back the exact operation for the same session, request, and payload.
    var prior = operations.findBoundOperation(
        request.id(), session.id(), pendingEnrollmentId, idempotencyKey);
    if (prior.isPresent()) {
        return prior.get();
    }

    session.requireActiveAndUnexpired(clock.instant());
    request.requireState(ENROLLING);
    Policy policy = policies.currentFor(account);
    approvals.requireStillUsable(request, account, policy, clock.instant());
    snapshots.requireMatchesCurrentSecurity(request, account);
    risk.requireNoBlockingCondition(request, account, policy);

    PendingEnrollment pending =
        enrollments.lockVerifiedPending(pendingEnrollmentId);
    pending.requireBoundTo(session, request);
    pending.requireFreshAndUnconsumed(clock.instant());
    pending.requireMeets(request.replacementRequirements());

    FinalizeOperation operation = operations.createBound(
        request, session, pending, idempotencyKey);

    // Block old sessions/credentials per plan before opening normal access.
    account.beginRecoveryFence(operation.id());
    account.incrementSessionEpoch();
    authenticators.revokeApprovedTargets(request.targetAuthenticatorIds());
    authenticators.attachPendingReplacement(pending, account, operation.id());

    pending.consume();
    session.consumeFor(operation.id());
    request.moveTo(FINALIZING);
    account.incrementSecurityConfigVersion();

    audit.appendFinalizeStarted(request, operation);
    outbox.appendRequiredSecurityActions(operation, request.sessionPlan());
    return operation;
}
~~~

In this example, the replacement is not yet usable to create an application session until mandatory fences complete. Reusing the same idempotency key with a different payload must be rejected; unique constraints and locks ensure only one operation is created.

Tables in the same database can be updated atomically. Systems outside the transaction require the completion mechanism in the next section. Never invoke a series of remote revocation APIs inside a transaction and assume a database rollback can undo them all.

If the account only lost a device with no signs of credential compromise, revocation timing can attach to successful replacement. If credential compromise is confirmed, suspension or revocation must follow the incident branch promptly when appropriate, without waiting for the claimant to finish recovery.

## 11. Completing Across Multiple Services

Resets typically involve credential stores, session stores, refresh token services, trusted devices, and notification systems. A single database transaction cannot guarantee all remote components change simultaneously.

The reference design uses a **recovery fence**: a temporary barrier blocking issuance or use of sensitive privileges while recovery is not yet complete.

Completion workflow:

1. Persist the operation, fence, and local changes atomically.
2. Workers read the outbox and apply required actions using the operation ID to prevent duplication.
3. Each component confirms it applied the corresponding revocation version.
4. The orchestrator checks confirmations, incident status, and validity of the post-reset configuration.
5. Only when conditions pass does it transition to COMPLETED, open appropriate login privileges, and send result notifications.

**Architectural precondition of the Java example:** token issuers and protected APIs must enforce the fence or session epoch from an authoritative source. If they rely only on stale caches, incrementing the epoch in the database will not yet block sessions at those APIs.

When centralized state lookups are impossible, a phase is needed to raise the fence and wait for enforcement points to confirm before letting the flow cross the security boundary. Never treat pushing an event onto a queue as proof that all services have revoked access.

| Failure | How to Keep State Safe |
| --- | --- |
| Email sending failed | Persist event for retry; monitor latency and apply fallback-channel policy |
| Session revocation service unconfirmed | Hold FINALIZING and fence; do not report completion |
| Process crashed after commit | Worker resumes from persisted outbox and operation |
| Client resends request after lost response | Return operation progress bound to exact caller; do not reset again |
| New factor verification failed | Do not commit replacement changes; rate-limit attempts |
| Fraud detected during FINALIZING | Hold or tighten restrictions; route to incident response |
| Partial completion then prolonged error | RECOVERY_REQUIRED; operators remediate from saved trail |

A transient notification provider error must not drop the notification event. For branches where policy requires prior notice plus a waiting period, until the notification condition is met, the branch's timer does not start. Explicitly define whether the milestone is system acceptance for sending or provider delivery confirmation; never rely on the user opening the email.

Never auto-restore an old credential determined to be compromised just to "roll back easily." Compensating actions must preserve security goals and may require fresh verification.

## 12. New Factors and Sessions Post-Reset

### 12.1. Proving Control of the Replacement Authenticator

Approval alone is insufficient to conclude the new factor works properly.

- For TOTP, generate a new secret and require a valid code before activation; protect pending secrets, limit attempts, and cancel expired pending records.
- For passkeys, use a single-use challenge bound to the account, request, and recovery session; verify the registration result server-side, including origin, RP ID, and policy-required attributes.
- If the approved passkey type requires user verification, verify the user verification flag/result; do not merely trust that the client displayed a biometric prompt.
- For hardware keys or organization-issued factors, include appropriate custody handoff and binding steps; staff clicking "handed over" does not replace necessary technical checks.

After replacement, specify clearly which credential IDs are revoked. For synced passkeys, apps typically manage credentials registered at the relying party; do not promise disabling only one specific phone if synced copies share the same credential and the system cannot distinguish them.

### 12.2. Do Not Inherit Trust From Pre-Recovery Sessions

A reference policy for suspected-takeover branches:

1. Invalidate old sessions and refresh-token families within incident scope.
2. Revoke corresponding trusted-device or remember-MFA grants.
3. Close the recovery session once the operation begins and allow reading progress only via a scoped mechanism.
4. Require a fresh login using the post-reset configuration.
5. For high-value actions, retain post-recovery restrictions per dedicated policy.

One implementation option is session epoch: tokens carry the version at issuance, and the server checks against the account's current version. If checking only JWT signatures and expiration without checking revocation state, old tokens can remain usable until expiry.

OWASP emphasizes server-side session invalidation; clearing browser cookies does not invalidate a stolen session ID copy. [OWASP Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html#expire-and-max-age-attributes)

For federated login systems, consider both application sessions and sessions at the identity provider. Logging out in one place does not guarantee termination everywhere. API keys, personal access tokens, or OAuth grants have their own lifecycles and must also be included in incident remediation when warranted; they do not vanish simply because passwords or MFA changed.

If merely swapping a device under low-risk conditions, the organization may choose a narrower revocation scope. That decision must be encoded in the approved session plan so the execution service does not guess.

## 13. Notifications, Objections, and Abuse Prevention

### 13.1. Notifications Are a Detection Mechanism

A helpful notification states the change type, timestamp, appropriately masked request identifier, and how to report "I did not make this request." Never include reset tokens, TOTP secrets, or identity documents.

NIST requires notifications for recovery and new authenticator binding; guidance also emphasizes independent notification channels. Notifications support fraud detection; they do not replace the evidence required for approval. [NIST SP 800-63B-4, Account Notifications](https://pages.nist.gov/800-63-4/sp800-63b/events/#notification)

Notification milestones in the reference design include: receiving a meaningful request, reaching approval quorum, starting cooldown, and completing the change. Notifications can be batched to reduce noise while keeping audit trails of each event.

Notification channels must be evaluated for possible compromise. Do not automatically send all sensitive evidence to every old address: an old address may have been changed due to loss of control. Channel selection policy relies on history and verification state.

### 13.2. Objections Are Not Unlimited Admin Power

A suspicious-activity report link can raise an alert or pause the specific recovery request. It must not be used to grant login privileges or change email.

If an unauthenticated person can click a link to lock the entire account indefinitely, the system creates another denial-of-service vector. Impact must be bounded, objection sources recorded, and extra verification required before broader actions.

Conversely, the absence of any objection during the cooldown must not be interpreted as proof that the claimant is the account owner.

### 13.3. Abuse Prevention on Both Claimant and Approver Sides

Reference operational measures:

- Rate-limit by account, tenant, device, network, and submission source to curb both spam and distributed attacks.
- Cap active cases; link or merge requests instead of issuing multiple independent grants.
- Never let an unverified request automatically revoke a legitimate in-progress request.
- Provide intake responses that avoid disclosing whether an email has an account.
- Monitor staff approving abnormally high case volumes or repeatedly approving at unusual off-hours.
- Protect the review UI against CSRF, clickjacking, and XSS; restrict bulk approval features.
- When verification services or the policy engine fail, hold cases pending; never turn technical failures into default approvals.

Account-level rate limits must avoid turning into a way to lock out legitimate users. You can slow down new requests, batch notifications, and route to manual review instead of locking normal login.

## 14. Audits and Decision Explainability

A useful audit record must answer:

- Who received intake, who verified, who approved, and which service actor executed?
- Which snapshot did the approver see; which policy was in effect?
- Which evidence was used, from where, and until when was it valid?
- What did the decision authorize replacing, within what interval, and with what session plan?
- What did the operation actually revoke, add, or restrict?
- If errors occurred, which parts applied and which remain pending?

Reason codes such as **INSUFFICIENT_EVIDENCE**, **QUORUM_PENDING**, **APPROVAL_EXPIRED**, **SECURITY_CONTEXT_CHANGED**, **OWNER_DISPUTE**, and **SESSION_REVOCATION_PENDING** can be used. Internal reason codes can be more detailed than messages returned to unauthenticated callers.

Audits need tamper resistance and reader access controls. Never log tokens, recovery codes, secrets, document images, or biometric content in regular logs. Sensitive evidence requires separate storage, retention limits, and governed access control.

Metrics to examine together: approval wait times, insufficient-evidence request rate, stale case count, session revocation latency, objection rate, and post-recovery takeover incidents. Optimizing turnaround time in isolation can pressure approvers into skipping checks.

## 15. End-to-End Walkthrough: Lost Phone With TOTP

User Lan reports losing the phone containing her TOTP app. Lan still remembers her password but can no longer use her second factor. The account has pre-issued recovery codes.

1. **Intake:** the server creates a request to replace the exact TOTP authenticator; it does not auto-change email and does not disable MFA.
2. **Verification:** Lan submits evidence via a secure UI. The server verifies the evidence bundle against target policy and consumes the used recovery code atomically; staff do not ask Lan to read the code over the phone.
3. **Evaluation:** password plus recovery code is accepted only if that method satisfies account policy. A familiar IP cannot rescue wrong evidence.
4. **Approval:** the system or authorized staff records a decision for the current revision. If this is a privileged account, enforce quorum per the privileged branch.
5. **Notification and wait:** if policy requires, send notifications and hold `COOLDOWN`. Evidence must remain valid when advancing.
6. **Scoped enrollment:** the grant is exchanged once for a recovery session; Lan holds authority solely to enroll the approved replacement factor.
7. **Prove new factor:** Lan completes the corresponding challenge. The pending record is bound to the exact request.
8. **Execution:** re-check the snapshot and decision; begin the operation, revoke old TOTP per plan, update configuration, and raise the session fence.
9. **Completion:** wait for mandatory confirmations, close the recovery flow, and require a fresh login. Review recovery methods; if issuing a new code set per policy, invalidate the old set accordingly.

Three variant branches must be clearly understood:

- If the recovery email changes while waiting, the request must not use the old approval to proceed without re-evaluation.
- If Lan still has another security key meeting the assurance level, the system prioritizes the factor-replacement branch after appropriate re-authentication.
- If no accepted evidence remains, support guides through an organization-approved alternative verification workflow; job title, urgent pleas, or knowing the password never create exceptions.

In this example, consuming a valid recovery code does not mean full application sessions are immediately granted. Evidence is bound to the case, while granting authority still follows approval and execution steps.

## 16. Questions to Answer When Designing

To turn this lesson into a concrete design, determine:

1. Which authenticators are replaced and which must be retained?
2. What is the minimum evidence per account type; can sources be compromised together?
3. Who can verify, who can approve, and when are two people required?
4. Which changes invalidate a prior approval?
5. How is a single-use grant exchanged atomically?
6. At which step does the new factor prove control?
7. Where are sessions, refresh tokens, and trusted devices revoked?
8. Which enforcement points might still accept stale cached state?
9. If a reset applies only partially, how is the operation resumed or handled as an incident?
10. Through which channels are users notified and able to object without creating takeover or denial-of-service paths?

A design that can explain every decision must link **evidence → authority → scope → execution → post-reset access control**. The "Approve" button is merely the UI surface of that control chain.
