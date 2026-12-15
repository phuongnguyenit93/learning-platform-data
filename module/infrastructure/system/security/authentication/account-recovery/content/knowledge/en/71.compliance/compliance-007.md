# Compliance exception handling

## 1. Where do exceptions arise in account recovery?

A user loses their phone holding MFA, no longer has a laptop with a passkey, and also cannot access their registered mailbox. Support staff receive a request: "unlock the account immediately because I need to finish work". Standard workflows cannot run to completion, yet re-granting access based solely on the caller's story can lead to account takeover.

In the `SECURITY_AUTHENTICATION_ACCOUNT_RECOVERY` module, **compliance exception handling** is how requests deviating from approved controls are received, classified, evaluated, decided, and controlled. It must bind to the exact account, recovery flow, applicable obligations, and role authorized to accept risk.

A valid exception is not merely a ticket stamped "approved". It must clearly describe which control changes, why, within what scope, with what compensating controls, who is accountable, and how the system actually constrains execution.

This lesson aims at designing exception workflows for password, MFA, passkey, and device recovery while preserving single-use token controls, anti-abuse, decision evidence, and session handling.

### 1.1. Exceptions differ from pre-approved recovery options

| Scenario | Classification |
|---|---|
| User lost phone but still has registered recovery codes | Standard recovery option if already permitted by policy |
| User cannot use current UI and is assisted via a designed accessibility option | Approved support flow or equivalent option |
| Verification provider has an outage; operations proposes a temporary method outside current policy | Request for exception evaluation or policy change |
| User asks to disable MFA because they are in a hurry | A request, not identity evidence or an approved exception |
| An obligation contains a specific statutory exception clause | Must verify eligibility and legal authority, not rely solely on an internal ticket |
| Support edits the database directly to bypass checks | Uncontrolled change; handle under incident or violation procedures |

If a safe alternative was pre-approved, the system should call it by its proper name and execute under the matching policy. Do not push every user with different circumstances into an ad-hoc "special exception" workflow.

### 1.2. Three decisions that must not be merged into one

Separate:

1. **Is modifying this control even permissible to consider?** Question of obligations and authority.
2. **Is current evidence sufficient to accept the risk?** Question of identity and takeover risk.
3. **Which exact action is permitted right now?** Question of system permissions, scope, and current state.

A manager agreeing to help a customer does not answer all three questions. A risk-acceptance signature also does not turn weak identity evidence into strong evidence.

## 2. Establish the baseline before evaluating exceptions

**Baseline** is the set of controls and obligations currently applicable to the specific service and case. It may include legal conditions, contractual commitments, assurance profiles, security policies, privacy rules, and operational limits.

A baseline table should include:

| Component | What must be known before evaluation |
|---|---|
| Service scope | Product, tenant, account class, and role |
| Recovery type | Password, MFA, passkey, device loss, or combination |
| Affected control | Exact policy clauses and versions |
| Constraint source | Internal, contractual, regulatory, or committed profile |
| Decision authority | Roles able to approve and assigned limits |
| Permitted alternatives | Which standard options remain usable |
| Non-waivable conditions | Requirements that still must be met |
| Post-recovery impact | Special privileges, sessions, transactions, and data potentially affected |

"VIP customer" or "agent confirmed over the phone" is not a constraint source that can replace this table.

### 2.1. Understanding tailoring in standards properly

NIST SP 800-63-4 describes tailoring as a governed process for evaluating and documenting adjustments to assurance levels, supplemental controls, or compensating controls. Related decisions and rationales must be captured in a Digital Identity Acceptance Statement per applicable guidance. That does not mean a support agent can alter standards per phone call. [NIST SP 800-63-4 — Digital Identity Risk Management](https://pages.nist.gov/800-63-4/sp800-63/dirm/)

NIST SP 800-63B-4 also requires alternative recovery methods to be based on risk analysis and documented, with account recovery notifications sent to subscribers. When relying on this profile, all relevant conditions must be evaluated—do not pull out one sentence about alternative methods to justify skipping checks. [NIST SP 800-63B-4 — Account Recovery](https://pages.nist.gov/800-63-4/sp800-63b.html#account-recovery)

In this lesson, matrices, durations, schemas, and technical rules are **illustrative designs**. They do not create compliance certifications or replace obligation determination for real services.

### 2.2. Internal approvals have bounds

Authorized personnel may accept a portion of operational risk within delegated limits. They cannot alter conditions of an external obligation simply by clicking Approve.

If a request appears to conflict with an applicable obligation, escalate to the role responsible for determining scope and basis to decide whether any valid option exists. The result may be denial, choosing another option, seeking contract amendments, or following another formal process. Do not create a `legalOverride=true` field usable across every situation.

## 3. Classify requests to prevent misplaced ad-hoc bypasses

A useful classification set:

| Category | Example | Handling direction |
|---|---|---|
| `APPROVED_ALTERNATIVE` | Recovery codes or support channel already in policy | Run proper flow, record evidence normally |
| `TEMPORARY_POLICY_EXCEPTION` | Temporarily using a separately assessed method because a component failed | Evaluate scope, approvals, time limits, and revocation |
| `ACCESSIBILITY_REVIEW` | User cannot complete a step due to accessibility barriers | Find appropriate safe option, avoid arbitrary check reductions |
| `INCIDENT_COORDINATION` | Many accounts unable to recover due to provider outage | Coordinate incident and controlled changes, avoid blanket approvals |
| `OBLIGATION_REVIEW` | Request involves unclear legal or contractual obligations | Establish conditions and authority before acting |
| `PROHIBITED_REQUEST` | Asking to view passwords, reuse consumed tokens, access another tenant | Reject; log and investigate if needed |
| `INSUFFICIENT_EVIDENCE` | No way to link requester to account reliably enough | Request eligible options or deny recovery |

A provider outage does not prove everyone calling support is an account owner. A legitimate accessibility request also does not mean the user must provide unnecessary extra sensitive data.

### 3.1. Evaluate risk along concrete attack paths

Ask questions framed as observable behavior:

- Can someone knowing email and public info pass the alternative step?
- Was the proposed channel just added by the requester?
- Are proofs independent, or do they come from the same potentially compromised mailbox?
- Does the account hold admin, billing, or security-changing rights over others?
- Are there concurrent requests, unusual logins, or recent contact-channel changes?
- Do support agents or approver accounts show signs of compromise?
- If recovery is wrong, how far can privileges be revoked or damage bounded?

Do not sum document counts or approver headcounts and treat that as absolute confidence. Two proofs pulled from the same controlled source are not two independent layers.

## 4. Controls preserved in the illustrative model

Organizations must define upfront which conditions exception flows may not bypass. For this educational design:

- Every action must bind to the exact tenant, account, and recovery case.
- Staff must never ask users to read out secret OTPs, passwords, or recovery codes.
- There must be verification and account linkage matching the accepted method.
- Requesters must never self-approve their own requests.
- Exception permissions have scope, validity windows, revocability, and audit trails.
- Tokens and single-use privileges must still be consumed properly without replay.
- Security notifications and session handling still execute per approved policy.
- Do not disable controls tenant-wide just to resolve a single case.

This is the invariant set of the illustrative design, not an assertion that every system must have the exact same approval matrix.

OWASP emphasizes that MFA reset or bypass workflows can be exploited; if assisted recovery is used, a rigorous identity verification process is needed. This lesson translates that principle into scoped permission flows rather than giving agents a generic MFA-off switch. [OWASP Multifactor Authentication Cheat Sheet — Resetting MFA](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html#resetting-mfa)

### 4.1. Compensating controls must address the increased risk

| Control to alter | Increased risk | Measures worth evaluating |
|---|---|---|
| Registered recovery channel temporarily unavailable | Wrong requester or new channel controlled by attacker | Assessed alternative verification linked to data predating the request |
| Skipping an automated step due to provider failure | Missing check the system relied upon | Alternative workflow with trained staff and matching evidence |
| Shortening wait window | Reduces account owner's window to detect fraud | Consider only within allowed scope; add independent checks and limit impact |
| Granting permission to enroll new authenticator | Attacker may gain persistent control | Restricted recovery session, exact account binding, and managed revocation |
| Allowing off-hours emergency handling | Fewer reviewers and higher social-engineering pressure | On-call approver roster, separation of duties, temporary rights, and monitoring |

"Manager approved", "has logs", or "has CAPTCHA" does not compensate for missing proof linking the requester to the account. Explain which measure blocks which attack path and what residual risk remains.

## 5. An exception record is a structured decision

A record needs enough context for someone else to reconstruct the decision:

```json
{
  "exceptionId": "ex_demo_503",
  "tenantId": "tenant_demo",
  "accountRef": "acct_random_73",
  "recoveryCaseId": "rc_demo_281",
  "exceptionType": "TEMPORARY_POLICY_EXCEPTION",
  "baselinePolicyVersion": "recovery-v8",
  "affectedControl": "RECOVERY_PROVIDER_METHOD",
  "requestedAlternative": "ASSISTED_VERIFICATION_PROFILE_B",
  "reasonCode": "PROVIDER_UNAVAILABLE",
  "riskAssessmentRef": "risk_demo_18",
  "compensatingControlProfile": "comp-profile-b-v3",
  "evidenceManifestRef": "manifest_demo_84",
  "requesterRef": "staff_demo_12",
  "requiredApproverRoles": ["SECURITY_REVIEWER", "SERVICE_RISK_OWNER"],
  "notBefore": "2026-11-24T03:00:00Z",
  "expiresAt": "2026-11-24T03:30:00Z",
  "allowedAction": "ENROLL_REPLACEMENT_AUTHENTICATOR",
  "state": "PENDING_REVIEW",
  "revision": 1
}
```

The 30-minute window is merely an assumption for the example. Choose durations based on action type and policy; do not treat it as a standard threshold.

Records must exclude passwords, OTPs, reset tokens, ID photos, or unfiltered chat transcripts. Use references to protected evidence with separate retention schedules. Free-text fields require length limits, entry guidance, and sensitive-data handling.

`requestedAlternative` is a proposal, not execution authority. `requiredApproverRoles` also merely states requirements; final decisions must rely on actual approvals, current approver permissions, and the exact record version they reviewed.

## 6. Exception handling lifecycle

An explicit lifecycle prevents closed tickets from leaving bypass privileges active.

```mermaid
stateDiagram-v2
    [*] --> REQUESTED
    REQUESTED --> CLASSIFIED: Determine type and baseline
    CLASSIFIED --> REJECTED: Request not permitted
    CLASSIFIED --> NEEDS_EVIDENCE: Missing suitable evidence
    NEEDS_EVIDENCE --> CLASSIFIED: Supplement and re-evaluate
    CLASSIFIED --> PENDING_APPROVAL: Eligible for review submission
    PENDING_APPROVAL --> REJECTED: Risk not accepted
    PENDING_APPROVAL --> APPROVED: Sufficient valid approvals
    APPROVED --> EXPIRED: Window elapsed before execution
    APPROVED --> REVOKED: Risk or conditions changed
    APPROVED --> EXECUTING: Grant issued and execution claimed
    EXECUTING --> REMEDIATION_REQUIRED: Incomplete outcome
    EXECUTING --> EXECUTED: Permitted scope completed
    EXECUTED --> CLOSED: Post-execution conditions verified
    REMEDIATION_REQUIRED --> CLOSED: Resolved and verified
```

The diagram is a conceptual model. Real implementations also need retry, cancellation, and incident-escalation states matching the specific architecture.

### 6.1. Intake and classification

Support agents gather problem type and requested scope without promising outcomes. Services identify accounts under proper privacy workflows; public responses must avoid over-disclosing whether an account exists, has MFA, or is under investigation.

Requests must enter through the same managed portal even if they arrive via internal email, executive calls, or a large tenant. Private chat messages do not automatically become executable approvals.

### 6.2. Evaluation and approval

Reviewers inspect baseline, alternatives, and evidence. If eligible, they submit a concrete proposal: which action, which target, for how long, and what pre/post-conditions apply.

Approvers must see what differs from baseline and what residual risk remains. A UI showing only "Approve customer recovery" can easily hide proposals that simultaneously remove MFA, change email, and issue full sessions.

If account, method, scope, duration, or compensating controls change after approval, increment the revision and determine which approvals must be re-acquired. Do not apply old sign-offs to new content.

### 6.3. Execution and case closure

Only after sufficient approvals can the system mint narrow execution privileges. When used, services re-verify current state before committing operations.

Closing a record requires verifying:

- Actual action matches approved action.
- Tokens, recovery sessions, or temporary grants are properly consumed or revoked.
- Authenticator replacement and session handling completed per policy.
- Required notifications were dispatched and related statuses recorded.
- No leftover bypass configs, feature flags, or out-of-scope temporary admin rights remain.
- Evidence and remediation plans have owners and proper review schedules.

Closing a support ticket is not evidence of all conditions above.

## 7. Separation of roles and decision authority

The matrix below is an organizational example, not a universal legal mandate:

| Role | Responsibilities | Limits |
|---|---|---|
| Support requester | Intake, locate case, record structured rationale | Cannot self-grant restored access |
| Identity reviewer | Evaluate evidence and verification options | Not automatically empowered to accept all business risks |
| Security reviewer | Examine attack paths, sessions, scope, and compensating controls | Cannot determine legal exceptions outside authority |
| Service risk owner | Accept delegated risk and remediation plans | Cannot exceed bounds of applicable obligations |
| Privacy or legal reviewer | Resolve specialist questions when raised | Need not join every case in one rigid mold |
| Recovery executor | Service performing authorized actions | Cannot expand account, method, or duration on its own |
| Independent reviewer | Inspect outcomes and abuse trends | Cannot rewrite history to legitimize decisions |

### 7.1. Two approvals must be independent under the chosen model

If policy requires two people, the system must verify two distinct actors with matching roles and neither matching the requester. Two accounts controlled by one person or a shared account do not create separation of duties.

Approvals should include:

```text
approvalId
exceptionId
reviewedRevision
reviewedProposalDigest
approverSubject
approverRole
decision
decidedAt
validUntil
authenticationContextRef
```

`reviewedProposalDigest` links to the inspected content; integrity of the approval itself still needs protection. Do not trust an arbitrary client-sent digest without reconciling against the server-managed proposal.

When an approver loses permissions, their account is locked, or the record changes, apply corresponding invalidation rules. Stale permission caches must not allow approving sensitive recovery actions.

### 7.2. Absent approvers do not alter identity standards

Prepare on-call rosters and scoped delegation mechanisms in advance. If no authorized person is available and no approved emergency workflow exists, the right outcome may be holding the request pending or routing to another safe option.

Time pressure must be logged as operational context, not converted into authentication evidence. A manager knowing a user needs funds or is traveling does not prove the caller is that person.

## 8. From approval to bounded execution privilege

### 8.1. Do not use generic bypass flags

Designs like the following create severe risk:

```text
account.mfaBypass = true
tenant.disableRecoveryChecks = true
supportAgent.canResetAnyAccount = true
```

They typically lack action bounds, time limits, and case linkage. If any flag exists in a system, it requires dedicated governance, scope control, and revocation evidence; never treat it as the default mechanism for exceptions.

A narrow **exception grant** can be represented as:

```json
{
  "grantId": "grant_demo_19",
  "exceptionId": "ex_demo_503",
  "exceptionRevision": 4,
  "tenantId": "tenant_demo",
  "accountRef": "acct_random_73",
  "recoveryCaseId": "rc_demo_281",
  "audience": "recovery-executor",
  "action": "ENROLL_REPLACEMENT_AUTHENTICATOR",
  "notBefore": "2026-11-24T03:05:00Z",
  "expiresAt": "2026-11-24T03:20:00Z",
  "maxUses": 1,
  "requiredProfile": "comp-profile-b-v3",
  "state": "ISSUED"
}
```

This grant can be a server-side record paired with a random reference. JWTs are not mandatory. If using self-contained tokens, signatures and expiry do not solve instant revocation, single-use enforcement, or exception state changes on their own.

### 8.2. Grants are not identity evidence

Internal approval is authorization for a service to perform an action under specific conditions. It does not replace checking the user or proving channel control required by the recovery method.

A design should separate:

- Internal staff work sessions.
- Exception approval records.
- User recovery sessions with restricted permissions.
- Service-to-service grants to execute the exact action.

Do not send an internal grant to users and treat whoever holds it as the account owner. References users receive to continue flows must also be protected, expiring, unguessable, and bound to exact context.

### 8.3. Verify at execution time

The executor must re-verify:

1. Tenant, account, recovery case, audience, and action match completely.
2. Exception remains `APPROVED`, at the exact revision, and unrevoked.
3. Current time falls within the validity window.
4. Sufficient valid approvals exist under current rules for that proposal.
5. Verification conditions and compensating controls remain satisfied.
6. No new security changes force re-evaluation.
7. Grant is unused and no other execution is currently committing.

Only then consume the grant via atomic mechanics or concurrency-controlled protocols.

UI-only checks are insufficient. Direct API calls, queue retries, or stale workers must traverse the same authorization logic.

### 8.4. Single-use and retries must work together

Suppose the system marks a grant used and then loses network connectivity before returning the result. A user retry should not accidentally trigger a second MFA removal, yet also must not lose visibility into whether the prior operation succeeded.

An `executionId` or idempotency key bound to the grant and action payload can be used. The same valid execution returns the recorded state; a different payload attempting to reuse the grant is rejected.

If the operation modifies only one database, grant claiming, authenticator updates, and execution recording can share an appropriate transaction. Across multiple services, durable state, outboxes, and partial-failure rules are needed. Never claim "exactly once" merely because a `used=true` column exists.

## 9. Post-conditions: once the exception ends, residual risk still needs management

### 9.1. Recovery sessions hold only necessary privileges

A session used to enroll a new authenticator should not by default change payout addresses, view all documents, or export sensitive data. Recovery authorization differs from full access after policy-compliant authentication.

For high-risk accounts, organizations can evaluate additional transaction limits or approved waiting periods. Explicitly note these are supplemental controls—never assume they compensate for missing identity verification.

### 9.2. Old sessions and tokens

Post-execution flows must make explicit decisions on lost authenticators, existing sessions, refresh tokens, and dangling recovery requests. Do not lump everything under a "reset completed" label.

In suspected-compromise situations, OWASP recommends pairing recovery with invalidating active sessions and any still-valid recovery links or codes so they cannot restore attacker access. Exact handling scope must be designed and documented per service policy. [OWASP Forgot Password Cheat Sheet — Account Recovery After Suspected Compromise](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html#account-recovery-after-suspected-compromise)

If session revocation runs asynchronously, records must distinguish "requested" from "confirmed". The system may need to block risky actions until post-recovery conditions are met.

### 9.3. Grant expiration does not undo effects

Once a grant expires, it cannot be used for new actions. Yet if a new authenticator was already enrolled, that credential does not vanish merely because the grant expired.

To reverse effects, perform a separate policy-driven action: disable the relevant authenticator, revoke sessions, secure the account, and coordinate incident handling. Rollbacks must also be careful not to restore a device already reported lost or harm the rightful owner.

That is why execution-privilege `expiresAt` must be distinguished from the lifetime of changes that privilege authorized.

## 10. Emergency exceptions, wide outages, and accessibility

### 10.1. Emergencies require pre-built design

"Break glass" is a governed emergency access mechanism, typically serving operational continuity. It does not automatically become a valid recovery method for arbitrary end-user accounts.

If a service maintains an emergency procedure, predefine triggering event classes, authorized actors, action bounds, durations, alerting, and reviews. Post-event reviews catch mistakes; they do not retroactively validate an unauthorized action.

### 10.2. Widespread provider outages

Instead of opening thousands of "bypass MFA" tickets, use one incident as a coordination record and one assessed temporary option. Each recovery must still bind to its own account, verification results, and execution record.

Enforce suitable volume or rate limits, a kill switch for the temporary option, notifications to monitoring teams, and an end date. Feature flags require explicit scope; tenant-wide rollouts occur only if that exact scope was approved.

### 10.3. Accessibility

Someone unable to use a camera, lacking a compatible phone, or unable to complete a UI step does not carry higher fraud risk merely due to that barrier. Designs should provide assessed accessible options and plain-language support.

However, staff must not arbitrarily substitute public knowledge questions or ask for extra documents over unprotected channels. Measure friction points and improve policy rather than making "ad-hoc exceptions" the only routine way to use the service.

## 11. Evidence and compliance trails for exceptions

A useful audit trail must link three layers:

```text
Baseline and proposal
    -> risk assessment, approvals, and grant
    -> actual actions and post-conditions
```

### 11.1. Events to record

| Event | Recommended contents |
|---|---|
| Intake | Case, tenant, request type, intake source, and timestamp |
| Classification | Baseline version, affected control, classification result |
| Evidence addition | Manifest reference, source, and evaluation outcome |
| Approval or denial | Actor, role, revision, decision, structured reason |
| Proposal change | Changed fields, editor, new revision, and invalidated approvals |
| Grant issuance | Scope, action, validity window, profile, and correlation ID |
| Execution | Execution ID, grant ID, outcome, and actual change |
| Revocation or expiration | Cause, timestamp, in-flight jobs needing handling |
| Closure | Session results, notifications, remediation plan, and verifier |

Record events for rejections and unauthorized execution attempts, not only successful exceptions. However, do not log passwords, OTPs, private keys, bearer tokens, or ID images in the name of "completeness".

### 11.2. Proportionate collection and access protection

Structured verification conclusions and document references often beat duplicating full files across multiple tickets. Who can view evidence, export data, or alter lifecycle metadata must also be controlled.

Retention durations for exception decisions, raw documents, execution events, and exports may differ. Each class needs purpose, duration, and disposal workflows per approved policy; never retain forever merely because a record carries a "compliance" label.

Post-event corrections should append a supplemental event stating the amendment. Do not rewrite original actors, timestamps, or reasons to make an old decision look valid.

## 12. Java example: pre-claim execution guard

The Java 17+ example below illustrates conditions to **propose claiming a grant**. Objects must be loaded by the service from trusted sources; approvals must already be verified for required roles, independence, and exact proposal before constructing snapshots.

The function does not verify identity itself, does not authorize via client-asserted fields, and does not perform atomic writes. Its purpose is clarifying scope, revision, and time constraints.

```java
import java.time.Instant;
import java.util.Objects;

public final class ExceptionExecutionGuard {
    private ExceptionExecutionGuard() {
    }

    public enum GrantState {
        ISSUED, CLAIMED, CONSUMED, REVOKED
    }

    public enum ApprovalState {
        APPROVED, REVOKED, SUPERSEDED
    }

    public enum Decision {
        REJECT_SCOPE,
        REJECT_STALE_APPROVAL,
        REJECT_TIME_WINDOW,
        REJECT_GRANT_STATE,
        ELIGIBLE_TO_REQUEST_ATOMIC_CLAIM
    }

    public record Scope(
            String tenantId,
            String accountRef,
            String recoveryCaseId,
            String action
    ) {
        public Scope {
            requireText(tenantId);
            requireText(accountRef);
            requireText(recoveryCaseId);
            requireText(action);
        }
    }

    public record Grant(
            Scope scope,
            long exceptionRevision,
            Instant notBefore,
            Instant expiresAt,
            GrantState state
    ) {
    }

    public record Approval(
            Scope scope,
            long reviewedRevision,
            Instant validUntil,
            ApprovalState state
    ) {
    }

    public static Decision evaluate(
            Grant grant,
            Approval approval,
            Scope authorizedRequestScope,
            Instant now
    ) {
        Objects.requireNonNull(grant, "grant");
        Objects.requireNonNull(approval, "approval");
        Objects.requireNonNull(authorizedRequestScope, "scope");
        Objects.requireNonNull(now, "now");

        if (!authorizedRequestScope.equals(grant.scope())
                || !authorizedRequestScope.equals(approval.scope())) {
            return Decision.REJECT_SCOPE;
        }

        if (approval.state() != ApprovalState.APPROVED
                || grant.exceptionRevision() < 1
                || grant.exceptionRevision() != approval.reviewedRevision()) {
            return Decision.REJECT_STALE_APPROVAL;
        }

        if (grant.notBefore() == null
                || grant.expiresAt() == null
                || approval.validUntil() == null
                || !grant.notBefore().isBefore(grant.expiresAt())
                || now.isBefore(grant.notBefore())
                || !now.isBefore(grant.expiresAt())
                || !now.isBefore(approval.validUntil())) {
            return Decision.REJECT_TIME_WINDOW;
        }

        if (grant.state() != GrantState.ISSUED) {
            return Decision.REJECT_GRANT_STATE;
        }

        return Decision.ELIGIBLE_TO_REQUEST_ATOMIC_CLAIM;
    }

    private static void requireText(String value) {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException("EMPTY_SCOPE_FIELD");
        }
    }
}
```

### 12.1. Reading time boundaries accurately

The grant validity interval is `[notBefore, expiresAt)`: eligible at `notBefore`, rejected exactly at `expiresAt`. The approval must also remain valid.

If the approval expires before the grant, the approval condition still blocks execution. Never take the longer expiry of the two objects to extend privileges.

`authorizedRequestScope` is the request's already-authorized scope, not an object deserialized directly from JSON and trusted blindly. If a client can supply arbitrary tenants or accounts without service authorization checks, comparisons inside this function cannot protect the system.

### 12.2. Eligible result is not final authorization

Between guard evaluation and execution, an approver may lose permissions, the exception may be canceled, or the account may enter suspected-compromise state.

At the claim point, the service must coordinate:

1. Read or lock relevant states under the chosen protocol.
2. Reconcile revision, approval status, grant state, and risk conditions.
3. Claim uniquely for an execution with a defined ID.
4. Commit the change or record durable work to execute.
5. Persist results so retries with the same execution return the exact prior state.

A conditional update on the grant helps prevent two workers from consuming concurrently, yet must coordinate with exception and revocation states. Updating `ISSUED -> CLAIMED` alone without checking related states still leaves races.

If a request retries after the grant is `CONSUMED`, the system may return the prior execution result after verifying scope and idempotency. Never re-run the workflow and auto-issue a new grant just to make a retry "succeed".

### 12.3. The rest of an implementation

This example excludes policy engines, approver authentication, user verification, CSRF protection, service-channel security, session handling, and audit logging. Those parts must be implemented accordingly; no single guard replaces the entire exception workflow.

A design using signed tokens still must check issuer, audience, and allowed algorithms, while reconciling revocation and single-use state when policy requires. Do not trust fields inside a token merely because JSON decoded cleanly.

## 13. End-to-end scenario: lost MFA during a provider outage

Suppose a platform has an assisted verification option for previously verified accounts. A provider is experiencing an outage; operations proposes applying an assessed alternative profile for a concrete case.

### 13.1. Initial request

The caller knows the email, name, and purchase history, and states they lost their phone. They ask to change the recovery email to a new address and then remove MFA.

These details provide context, yet do not suffice to establish ownership. Changing the channel and using that very new channel to verify creates a self-constructed trust loop.

The agent logs the request, avoids promising MFA removal, and checks registered options or policy-permitted alternatives. If a suitable standard option exists, do not create an exception merely because the customer contacted support.

### 13.2. Scoped proposal

Suppose after evaluation a suitable option exists and authorized roles accept the change. The proposal permits only enrolling a replacement authenticator for that exact account after completing the defined verification profile.

The proposal excludes changing email, unlocking payout features, or disabling MFA tenant-wide. Two approvers per the illustrative matrix inspect the same revision, evidence, and residual risk.

A single-use grant is issued for an approved short window. The recovery session holds only permissions needed to complete enrollment and subsequent flow steps.

### 13.3. Risk shifts before execution

Right before grant use, the system detects an anomalous profile change or signs an approver account was compromised. The decision can be revoked and require re-evaluation.

A ticket stamped "approved" does not force the executor to proceed. Execution authority depends on current state and conditions of the approved decision.

### 13.4. After completion

The system reconciles the new authenticator, deactivation state of the reported-lost factor, sessions needing handling, and security notifications. If a revocation step fails, retain remediation-required status and bound impact per policy—do not close the case as if everything succeeded.

If many users hit the same issue, service owners evaluate policy improvements or adding a standard option. Never extend an old exception indefinitely or copy approvals across other accounts.

### 13.5. When evidence remains insufficient

If no verification option meets conditions, the outcome may be recovery currently unavailable. Explain next steps in plain language, provide policy-based appeal or support paths, and avoid disclosing details that aid attackers.

Accepting that some cases cannot yet re-grant access is part of secure design. Granting access simply out of feeling "they need immediate help" can directly harm the rightful account owner.

## 14. Mistakes to catch during design review

| Mistake | Risk | Remediation |
|---|---|---|
| A `complianceOverride=true` field | Bypass privilege hides scope and obligations | Use decisions with explicit control, action, scope, and conditions |
| Requester self-approves | Breaks separation of duties | Verify actor, role, and independence per policy |
| Approval not bound to revision | Altered proposals still reuse old sign-offs | Bind approvals to immutable proposals or reviewed revisions |
| Grant missing account or tenant | Can execute against wrong target | Enforce scope across APIs, queues, and executors |
| JWT with expiry but no revocation state | Privilege remains usable after exception cancellation | Design state checks or suitable revocation mechanisms |
| Retries create new executions | Repeats security changes or loses outcome tracking | Use execution IDs, idempotency, and durable outcomes |
| UI-only checks | APIs or workers bypass conditions | Enforce at the action commit point |
| Verifying via email changed in the same request | Attacker creates their own trusted channel | Require linkage basis matching approved options |
| Adding logs seen as enough compensation | Post-hoc detection fails to block bad grants | Evaluate controls against concrete attack paths |
| Grant expiration treated as rollback | Created authenticators or sessions remain | Reverse effects via separate controlled actions |
| Emergency approval legitimizes post-facto | Unclear authority at action time | Design emergency workflows prior to use |
| Repeated exceptions with no end date | Temporary bypass becomes silent policy | Review root causes, fix policy, or retire option |

A complete audit trail does not make a weak decision safe. Conversely, strict technical workflows without accountable baseline owners also fail to establish compliance.

## 15. Verification scenarios

The table below lists verification requirements for a future implementation, not a test report for a specific system.

| Scenario | Expected outcome |
|---|---|
| Requester submits approval for their own request | Rejected per separation-of-duties matrix |
| Only one approver when policy requires two | Grant not yet issued |
| Two approvals belong to the same actor | Not counted as two independent individuals |
| Proposal changes from MFA enrollment to email change | New revision; old approvals do not authorize new action |
| Tenant A submits grant naming tenant B's account | Not executed and properly traced |
| Exactly at `notBefore` | Eligible to proceed if all conditions hold |
| Exactly at `expiresAt` | Rejected for new execution |
| Approval expires before grant | Grant expiry not used to extend approval |
| Exception revoked before commit point | Executor blocks per designed protocol |
| Two workers claim the same grant | Only one execution can validly claim |
| Retry same execution after timeout | Returns or resumes prior state without new side effects |
| Same idempotency key with different payload | Conflict rejected |
| Approver account locked mid-flow | Re-evaluation rule applied; stale cache not trusted unconditionally |
| Session revocation fails after authenticator enrollment | Shows incomplete state and triggers remediation |
| Temporary profile feature flag disabled | New executions blocked per policy |
| Support attempts to type OTP into ticket | Blocked or scrubbed per designed data-protection controls |
| Grant expires after authenticator already enrolled | Does not claim credential self-deleted |
| Insufficiently strong evidence | Access not restored merely because enough people clicked approve |

Pay special attention to verifying races between revoke and execute. Sequential API tests alone do not prove the protocol handles concurrent operations safely.

## 16. Monitoring, reviewing, and retiring exceptions

### 16.1. Useful metrics

Track by flow type, policy, and appropriate operational scope:

- Rate of requests requiring exceptions and top reason codes.
- Rejection rates due to insufficient evidence, lack of authority, or wrong scope.
- Counts of expired approvals, unused grants, and overdue exception reviews.
- Counts of replays, idempotency conflicts, or executions blocked after revocation.
- Time from execution to session and post-condition completion.
- Counts of disputes or account takeovers tied to exception flows.
- Renewal counts for the same exception type.
- Friction points where users stall due to accessibility or recovery design.

Do not make "highest possible approval rate" support's sole target. Such metrics create pressure to skip verification. Metrics should also never carry emails, document numbers, or tokens as labels.

### 16.2. Renewal is a new decision

Renewals must revisit baseline, current risk, scope, compensating controls, and why the original solution remains unrestored. Never merely edit `expiresAt` in the database.

If profiles must change or expand to multiple accounts, that may be a policy change or rollout requiring separate governance. Approval for one case never grants authority to alter system-wide behavior.

### 16.3. When exception abuse is detected

It may be necessary to revoke unused grants, disable temporary profiles, restrict affected account rights, and coordinate incident response. Preserve evidence per authoritative decisions and avoid erasing history to "clean up" configuration.

Restoring the baseline does not necessarily erase consequences. Inventory authenticators, sessions, and data changes created while the exception ran, then handle according to actual impact scope.

## 17. Design exercise

Build a workflow for a platform with three user groups: regular accounts, tenant admins, and support staff. Some users lose passwords, some lose MFA, and some lose passkey devices.

Pick a scenario requiring evaluation of an option outside current policy, then produce:

1. Baseline table, affected controls, and authority limits.
2. Attack-path assessment and corresponding compensating controls.
3. Exception record free of authentication secrets.
4. Approval matrix, versioning, and approval invalidation rules.
5. Grant scope, time bounds, and single-use protocol.
6. Post-conditions for authenticators, sessions, notifications, and temporary rights.
7. Evidence for decision reconstruction, review schedule, and closure criteria.
8. A scenario in which the request must be denied despite business pressure.

A defensible design must clearly state: who may decide what, which evidence is trusted, where services verify, and how privileges terminate.

## 18. References

- [NIST SP 800-63-4 — Digital Identity Risk Management](https://pages.nist.gov/800-63-4/sp800-63/dirm/): refer to tailoring, governance, and Digital Identity Acceptance Statement.
- [NIST SP 800-63B-4 — Authentication and Authenticator Management](https://pages.nist.gov/800-63-4/sp800-63b.html): refer to Account Recovery and related conditions.
- [OWASP Multifactor Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html): refer to Resetting MFA and Changing MFA Factors.
- [OWASP Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html): refer to recovery design, tokens, and post-suspected-compromise handling.

The examples of states, schemas, roles, and Java code are educational models to clarify how to enforce an exception decision established with proper authority and scope.
