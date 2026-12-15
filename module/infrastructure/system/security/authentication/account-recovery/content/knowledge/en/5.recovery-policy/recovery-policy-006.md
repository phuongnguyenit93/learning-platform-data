# Exceptions in Account Recovery Policy

In the **Recovery Policy** chapter of the **SECURITY_AUTHENTICATION_ACCOUNT_RECOVERY** module, a policy exception is a decision allowing an account recovery case to deviate from standard rules within a pre-defined scope and authority.

Recovery must help users regain accounts when losing a password, MFA, passkey, or authentication device. Yet that exact absence of authentication factors also makes it hard for the system to tell the real user apart from an adversary. An uncontrolled exception can become the simplest path to account takeover: instead of bypassing MFA, an adversary convinces an agent to remove MFA.

This lesson covers how to intake, evaluate, approve, execute, and close exceptions while maintaining clear authorization boundaries. Roles, durations, and scenarios here are design examples, not uniform requirements across every service.

After this lesson, learners will be able to:

- Distinguish manual recovery within policy from a true exception.
- Identify valid exception requests, requests lacking evidence, and pressure tactics.
- Construct a decision with narrow scope, expiration, compensating controls, and an accountable owner.
- Bind approvals to the exact account, case, action, and security conditions.
- Handle expiration, cancellation, revocation, and residual impact after an exception has been used.

## 1. What Is an Exception and What Should It Not Replace?

Suppose policy states that upon losing an MFA app, a user may supply a pre-generated backup code. A support agent verifies the code and guides MFA re-enrollment per the runbook.

This is **a policy-permitted branch**, even with human involvement. It does not become an exception merely because it is not fully automated.

Conversely, if policy requires a waiting period before replacing a factor and the requester asks to shorten it, that may be an exception. If the requester asks to waive evidence requirements altogether without a suitable alternative, that is a proposal to change assurance level, not merely faster support.

| Situation | Classification |
|---|---|
| Using backup codes following the published flow | Handling within policy |
| Agent escalates case to verification team per runbook | Escalation within policy |
| Token expired; issuing new token under same evidence rules | Repeating a valid step |
| Valid token unusable due to software bug | Implementation incident; fix bug or use permitted fallback |
| Shortening waiting period for a specific case | May be an exception if policy permits review |
| Deleting passkey because sender knows info from email | Request to waive evidence; insufficient basis for approval |
| A temporary workaround used routinely for many people | Signal to fix policy or product, not maintain via indefinite exceptions |

### Three Initial Triage Questions

1. Which exact rule is being deviated from?
2. Does policy already provide an eligible handling path?
3. Does the handler hold authority to consider this deviation, or must they deny or escalate?

If the deviated rule cannot be named, staff cannot know what is being approved and enforcement becomes difficult to verify.

“The user needs it urgently” describes priority. It does not specify the waived rule, supply extra evidence, or grant authority to the handler.

## 2. Why Recovery Exceptions Carry Special Risk

Exceptions arise when a requester fails standard requirements. This creates ambiguity favoring adversaries.

A real user can lose their phone without keeping backup codes. An adversary can claim the exact same story. Emotion, plausible narratives, or time pressure cannot reliably separate the two cases.

Common risks include:

- **Deceiving staff:** using transaction history, personal details, or urgent stories to demand bypassing controls.
- **Approver shopping:** opening multiple cases, switching channels, or trying different agents after denial.
- **Borrowing internal prestige:** citing executives, major customers, or an unverifiable approval.
- **Scope creep:** turning permission to continue verification into changing email, removing MFA, and granting full sessions.
- **Establishing persistence:** using a short-lived exception to enroll an adversary passkey or grant app permissions.
- **Hiding trails:** acting outside controlled tools or omitting evidence and rationale.
- **Turning temporary into permanent:** leaving support permissions, config flags, or weak workarounds live post-incident.

A decision signed by an approver can still be wrong if evidence fails to prove ownership or that approver lacked authority for the risk class.

### Approval Does Not Manufacture Missing Evidence

If an adversary controls the mailbox, having a manager confirm “this email looks right” does not turn email into independent evidence.

Similarly, two agents reading the same details pulled from a mailbox only add another reviewer, not another identity proof source.

Separation of duties reduces error and abuse. It complements verification; it never replaces verification.

## 3. Setting Boundaries: What Can Be Flexible, What Must Hold?

Policy should define upfront which exception types may be considered, authority limits, and non-negotiable conditions.

| Rule Group | Examples | Exception Handling |
|---|---|---|
| Process or timing | Submission deadlines, handling order, waiting periods in certain cases | May be flexible if risk is assessed and scope is approved |
| Evidence format | An alternative method reliably bound to the account yet outside self-service | Must assess assurance level, independence, and acceptance authority |
| Post-recovery privilege scope | Permitting one action instead of full rights | Requires real backend enforcement |
| Baseline decision conditions | Exact account, exact case, valid evidence, authorized approver | Never treated as optional solely due to urgency |
| Integrity and accountability | Non-replayable tokens, audit trail, tamper-resistant decisions | Must hold; never use exceptions to waive foundational controls |

Do not allow “exceptions to everything” via a single high-level admin privilege. Define who can accept which risk types and which cases cannot be recovered via exceptions.

### Practical Invariants

An illustrative set of invariants might include:

- An unverified requester must not pick new evidence and use it to prove rights to the old account.
- An approval must not transfer to another account, case, or action.
- An expired or used token must not be re-accepted; to proceed, mint a new grant after checking conditions.
- An exception must not silently grant broader privileges than approved.
- The intake handler must not self-approve cases where policy requires independent review.
- Decisions require grounding and trails; never share raw tokens or secrets to “do it for them” off-process.

If the organization allows altering a core security rule at a higher tier, that must be a separately defined governance decision. Support staff must not infer such authority simply because a tool button exists.

## 4. Evaluate Evidence Before Convenience

Separate two questions:

1. Is there a valid reason not to follow the standard path?
2. Is there sufficient basis to grant the exact privilege requested?

For instance, a broken phone is a valid reason the user cannot receive MFA. It does not prove the person contacting support owns the account.

### Value of Different Inputs

| Input | What It Can Help With | What Must Not Be Inferred |
|---|---|---|
| Lost-device story | Understand need and pick support branch | Does not prove ownership |
| Email from registered address | Proves some mailbox access if channel checked properly | Insufficient against mailbox compromise |
| Invoices, profile info, or contact history | Context matching | May be exposed inside email or elsewhere |
| Pre-registered authentication factor | Can provide strong evidence per config and policy | Not guaranteed independent if sharing a compromised domain |
| Separately kept valid backup code | Ownership evidence usable per policy | Loses independence if stored in compromised mailbox |
| Existing session | Aids assessment if sufficiently fresh and verified | A bare cookie does not equate to strongly verified owner |
| Org admin confirmation | Can carry weight if delegation was established upfront | Someone claiming to be a manager lacks authority to transfer accounts |
| Identity document | Can assist within an appropriate identity model | Does not link to legacy accounts lacking prior identity binding |

For passkeys, examine both the registered factor and recovery mechanisms of the sync account or linked devices. Method name alone cannot prove independence from the incident.

### Do Not Inflate Trust by Counting Weak Details

Multiple answers pulled from the same mailbox do not become multiple independent sources. Risk scores or matching profile fields should also not be called cryptographic evidence.

If no sufficiently strong evidence remains, access may have to remain ungranted. Policy must anticipate that outcome with clear guidance rather than pressuring agents into unreliable verification.

## 5. Exception Record: Describing the Exact Decision Requiring Approval

A record should let anyone understand why the exception is proposed and precisely what will happen if approved.

| Field | Required Content |
|---|---|
| Identifier | Exception ID and linked recovery case ID |
| Target account | Stable internal identifier; not just a mutable email |
| Deviated rule | Rule ID or text, policy version |
| Proposed action | Exactly what changes, with no implied extra privileges |
| Rationale | Real obstacle in standard flow and user need |
| Evidence | Evidence type, verification result, timestamp, and limits |
| Threat assumptions | Which email, device, session, or channel may be compromised |
| Residual risk | What can still happen after compensating controls |
| Compensating controls | Concrete mechanism, executor, and effectiveness evidence |
| Approvals | Proposer, verifier, and risk-accepting authority |
| Scope and lifetime | Account, action, start time, expiration, and usage count |
| Invalidation conditions | Security changes, fraud signals, expiration, or cancellation |
| Post-check plan | Checking persistent rights, notifications, and closing case |

Describing it as “allow recovery by exception” is too broad. A better description is:

> Authorize case R-42 to enroll one MFA factor per the exact approved plan after completing mandatory evidence; apply waiting-period adjustment within decision E-17 scope. Email changes and app permission grants require separate decisions.

IDs R-42 and E-17 are illustrative labels only. Actual approval content must be specific enough for servers and operators to determine valid actions.

### Keep Secrets Out of Administrative Tickets

Never paste OTPs, reset tokens, backup codes, cookies, or private keys into tickets. Record references to verification results and store sensitive data in proper controlled systems only when genuinely necessary.

Cases should also not collect extra identity data merely to feel certain. Evidence must play a clear role in linking the requester to the account.

## 6. Compensating Controls Must Target the Actual Risk

A compensating control is an extra safeguard reducing danger when accepting a deviation. Not every extra step compensates for the increased risk.

| Risk from Exception | Potentially Meaningful Control | Limitations |
|---|---|---|
| Shortened user detection window | Stronger independent evidence, notifications via established channel, and appropriate action limits | Lack of objection does not equal consent |
| Permitting a sensitive manual action | Independent approval, single-use operation grant, account and plan binding | Multiple approvers cannot fix fake evidence |
| Risk of post-recovery persistence | Plan for sessions, refresh tokens, and old factors | Must verify effectiveness; merely sending a revoke command is insufficient |
| Risk of decision reuse | Short validity window, atomic consumption, and current-state checks | Approval expiry does not auto-revoke granted rights |
| Risk of privilege expansion | Narrow-scope recovery context; API accepts only approved actions | Hiding UI buttons does not restrict APIs |
| Hard-to-investigate manual decisions | Full audit trail, evidence references, and post-checks | Logs aid traceability; they do not directly prevent takeover |

### Examples of Insufficient Compensating Controls

- Sending another OTP to the exact mailbox suspected compromised.
- Waiting longer without obtaining any new evidence.
- Blocking email changes while still allowing full sensitive data export.
- Letting the user enroll a new passkey and then using that passkey to prove they were authorized for the preceding recovery.
- Requiring agents to write longer notes while tools still grant full privileges.

A compensating control must answer: which attack path's likelihood or impact does it reduce, through what mechanism, and how do we verify it took effect?


## 7. Lifecycle of an Exception

An exception needs clear states from intake through closure.

~~~mermaid
flowchart TD
    A["Intake request"] --> B["Classify rule and authority"]
    B --> C["Verify evidence and assess risk"]
    C --> D{"Eligible for review?"}
    D -->|No| E["Deny or request more evidence"]
    D -->|Yes| F["Approve scope and compensating controls"]
    F --> G["Await execution conditions"]
    G --> H{"Still valid and conditions hold?"}
    H -->|Yes| I["Execute exactly once"]
    H -->|No| J["Cancel, expire, or re-evaluate"]
    I --> K["Post-check privileges and close case"]
~~~

### Step 1: Intake Through Controlled Channels

Bind the request to the exact recovery case and internal account. Check related requests to avoid a denial being bypassed simply by opening a new ticket.

Case linking requires access controls and handling for legitimate duplicates. Do not automatically label every user reopening a request as fraudulent; they may simply lack clear explanation or proper support.

### Step 2: Classify and Check Authority

Determine whether the request falls within policy or genuinely requires an exception. If outside reviewable categories, escalate to the proper tier or deny.

Do not let tools assume every agent who can edit accounts holds authority to accept exception risk.

### Step 3: Verify and Assess

Document lost factors, potentially compromised channels, and proposed actions. Check evidence validity, freshness, and independence.

Assessment must weigh takeover risk, data loss, and legitimate users being unable to recover. However, harm from delay does not prove the requester owns the account.

### Step 4: Approve a Concrete Decision

The approver reviews the exact plan, evidence, and compensating controls. If the plan changes after approval, the old decision does not cover the new parts.

Another person may be required to execute or verify sensitive actions. This must be backed by system permissions, not merely guidance saying “ask a teammate to take a look.”

### Step 5: Re-Verify Immediately Before Execution

A decision valid at approval time may no longer hold at execution. Examples:

- The real user just changed factors or recovery channels.
- A new takeover alert appeared.
- Evidence freshness expired.
- Another recovery case completed.
- The approval was canceled or expired.

Re-check baseline conditions rather than checking only that the ticket says “approved.”

### Step 6: Execute and Post-Check

Apply only the approved action, mark the exception grant consumed, and handle sessions per plan. Then verify outcomes, notify appropriately, and close the case once required tasks finish.

Do not mark success if session revocation was merely enqueued without knowing whether revocation actually took effect.

## 8. Turning Approval into Scoped Execution Authority

A common design flaw is using a generic flag like `recoveryApproved = true`. That flag fails to say what was approved, for which account, for how long, or whether it was used.

An exception grant record may contain:

~~~text
exception_id
recovery_attempt_id
account_id
policy_version
approved_plan_digest
allowed_actions
evidence_reference
evidence_valid_until
approved_security_version
approved_by
approved_at
not_before
expires_at
state
consumed_at
revoked_at
~~~

This is an illustrative model, not a mandatory field list for every system.

### Key Bindings

**Account and case.** Grants must bind to a stable internal ID. Do not rely solely on a requester-submitted email, especially when the action is changing email.

**Plan and actions.** If an exception adjusts a waiting period to add MFA, it does not allow changing email, exporting data, or minting API tokens. The plan should come from authoritative server state and be tamper-detectable.

**Evidence and security version.** Verification results must remain valid. Changes to factors, recovery channels, or major events may require re-evaluating the decision.

**Timing and state.** Grants not yet active, expired, revoked, or already consumed must not be reused.

**Execution context.** Possessing an exception ID is insufficient alone. The executing user or agent must also satisfy authentication, authorization, and case-binding rules.

**Execution count.** Checking and marking consumption must be atomic with the security change. Two concurrent requests must never turn one approval into two authorizations.

If a token passes authority across components, it must be unpredictable or suitably integrity-protected, with dedicated purpose and expiry. A valid signature does not prove the grant was neither revoked nor used; design still needs live-state checks.

### Pseudocode for Execution Boundary

~~~text
function executeRecoveryException(exceptionId, context, submittedAction):
    require context is authenticated as required
    require validSubmissionContext(context)

    transaction:
        exception = lockException(exceptionId)
        attempt = lockRecoveryAttempt(exception.recoveryAttemptId)
        account = lockAccount(exception.accountId)

        require context is authorized for attempt
        require attempt.accountId == account.id
        require attempt is active
        require exception.state == "APPROVED"
        require exception.revokedAt is null
        require exception.consumedAt is null
        require exception.notBefore <= now
        require now < exception.expiresAt
        require now < exception.evidenceValidUntil

        require account.securityVersion ==
                exception.approvedSecurityVersion

        plan = loadApprovedPlan(exception)
        require digest(plan) == exception.approvedPlanDigest
        require submittedAction is permitted by plan
        require requiredEvidenceStillValid(attempt, plan)
        require compensatingControlsReady(plan)
        require approversRemainAuthorized(exception)

        applyApprovedAction(account, attempt, plan, submittedAction)
        applyRequiredSessionControls(account, plan)

        exception.consumedAt = now
        exception.state = "EXECUTED"
        account.securityVersion += 1

        recordDecisionAndOutcomeWithoutSecrets(exception, plan)
        enqueueRequiredNotification(exception, account)

    return nextStepWithOnlyApprovedPermissions()
~~~

This pseudocode expresses invariants, not full implementation coverage. For multi-step operations like enrolling a new factor, each step must bind to the exact challenge, case, and action; do not trust browser-submitted values alone.

If multiple services manage credentials and sessions, safe idempotency, coordination, and real revocation boundaries are required. You cannot run one local database transaction and assume privileges across other services changed atomically with it.

Lock ordering and retry handling must also be consistent. After a timeout, look up the outcome of the same operation to avoid re-applying, rather than issuing another exception without knowing whether the first already executed.

## 9. Expiration, Cancellation, and Revocation: Three Distinct Actions

An unused exception grant can expire on its own. An already-used decision can leave lasting changes. These are two separate lifecycles.

### Expiring Before Use

Once expired, the grant must not execute. If the user still needs to continue, re-check conditions and issue a fresh decision; never directly edit timestamps to turn an old approval into an indefinite grant.

Extending a deadline is also a decision requiring authority and grounding. Some evidence may require re-verification rather than simply bumping `expires_at`.

### Canceling or Revoking Before Use

An approval must be invalidated when withdrawn by an authorized person, when events invalidate initial assumptions, or when the case closes via another branch.

If privileges live inside self-contained tokens, plan how to invalidate early. Writing “revoked” in a ticket does nothing if APIs check only token signatures without knowing revocation state.

### After Use

Suppose an exception lasted ten minutes, yet within those ten minutes an adversary enrolled a passkey. The passing of ten minutes does not make that passkey disappear.

Post-check plans must examine consequences:

- Which new factors were added and which old factors removed?
- Which sessions or refresh tokens were issued?
- Did recovery channels change?
- Did app permissions, API tokens, or device trust markers appear?
- Was sensitive data accessed or exported?

If a mistaken execution is discovered afterward, treat it as an appropriate security incident: restrict rights, revoke related factors and sessions, re-verify ownership, and investigate impact scope.

Not every change is reversible. Revoking sessions cannot un-read data. Hence, pre-execution controls and immediate post-recovery restrictions serve a different role than post-checks.

### Closing a Case Does Not Mean Erasing the Trail

Cases may close once work finishes, yet decision history must be retained per the service's retention and access policy. Never alter history to make a revoked exception look as if it had never been approved.

## 10. Two Decision Examples

### Example A: Request to Shorten a Waiting Period

A hypothetical service has a rule: adding an MFA factor after recovery requires waiting 24 hours. A user lost the device holding their MFA app yet still has a pre-incident registered security key meeting the service's independent authentication rules.

The user requests shortening the waiting period to resume work. Suppose policy permits reviewing timing exceptions when evidence is sufficient and approved at the proper level.

Analysis should separate:

- **Deviated rule:** the waiting period, not the ownership proof requirement.
- **Evidence:** registered security key verified per service rules; not a new device just added by the requester.
- **Increased risk:** reduced detection and reaction window before the change takes effect.
- **Compensating controls:** compromise checks, notifications via established channels, action restrictions, and appropriate session plan.
- **Scope:** exact case, exact action to add MFA; other changes still follow policy.
- **Execution:** only after the newly approved time, before expiry, single-use, with account state re-checked.

Even with strong evidence, reviewers may still deny if other risk indicators appear. The 24-hour number merely illustrates the rule type, not a universal waiting-period recommendation.

If this scenario occurs frequently and stable safe conditions can be defined, promote it into a managed policy branch rather than repeatedly approving exceptions.

### Example B: Requester Holds Only Mailbox and Invoice History

Someone contacts support stating they lost password, MFA, and all devices. They email from the registered address, read past invoices, and claim delayed recovery causes severe harm.

These details fit both a real user and an adversary controlling the mailbox. If the account requires independent evidence and lacks suitable proof, urgency is insufficient to remove factors.

An appropriate decision might be:

1. Do not grant factor changes or full sessions yet.
2. Explain that current evidence does not meet requirements, without instructing how to bypass controls.
3. Check pre-established fallbacks or delegated authorities if any genuinely exist.
4. Escalate within permitted scope when needed, without promising a recovery outcome.
5. Document limits and guide the user on securing the email channel if compromise is suspected.

Collecting more details from the same mailbox or asking a teammate to click approve does not fix the missing foundational proof.

In a service that intentionally uses email alone as its trust root, decisions may differ because accepted product assurance differs. Even then, never claim that flow resists an adversary who controls email.

## 11. Emergencies and Sensitive Accounts

### Operational Emergencies Are Not Account Authority

An OTP provider outage may prevent many users from recovering. Activate pre-approved fallbacks, restrict scope strictly to the affected cohort, and monitor impact.

Disabling MFA or switching every account to email-only is a broad assurance-level change. It must not be disguised as thousands of tiny exceptions.

An emergency change requires:

- An on-call authority and decision scope.
- Activation criteria, expiration time, and an owner monitoring it.
- Retained controls alongside residual risk.
- A rollback plan that does not reopen a known dangerous path.
- Post-incident review and confirmation that temporary config ended.

### Admin Accounts and Delegated Authority

Sensitive accounts may require higher authority thresholds, independent verifiers, or disallowing certain exception classes entirely.

In organizational environments, an admin's authority to re-provision accounts must be established upfront and verified through trusted channels. Receiving an email claiming to be an executive creates no delegation authority.

Also distinguish:

- Verifying an individual is the former user.
- Exercising valid organizational admin authority to reassign permissions.

These two authorization bases may follow different workflows and must be recorded accurately, rather than calling every admin action proof of the prior user's identity.

If an emergency admin access mechanism exists, it needs its own scope, owner, and lifecycle. Never use a shared break-glass account to arbitrarily recover customer accounts.

## 12. Observability, Anti-Abuse, and Learning from Exceptions

Exception logs must answer: who proposed, who verified, who approved, based on which policy version and evidence, which action executed, and what resulted.

Do not log recovery secrets. Identity, network, and device data require access restrictions and retention tied to real need.

### Patterns Worth Investigating

- One requester opening multiple cases for the same account after denial.
- Multiple accounts using the same story or contact source.
- One agent showing unusually high approval rates for a given exception type.
- Very fast approvals missing mandatory evidence.
- Plans modified after approval.
- Exception grants used repeatedly near expiry or retries with unclear results.
- One exception type continuously extended or lacking revocation proof.

These patterns are signals to inspect, not automatic verdicts about users or staff.

Rate limits can apply to request creation, evidence attempts, and support contact. Avoid letting adversaries easily lock out real users by generating many requests for their accounts; always assess denial-of-service impact and provide suitable handling.

### Reading Metrics in Context

Track request counts, approval rates, denial reasons, handling times, used grants, expired grants, extension counts, and related incidents.

When calculating rates, state the unit: request, exception case, or account. One account can generate many requests. Also account for takeover detection lag; “zero complaints yet” does not prove every decision was right.

Never optimize handling time or acceptance rate in isolation. Those numbers can improve when agents skip controls. Read them alongside evidence quality, privilege impact, and legitimate users wrongly blocked.

If a safe exception repeats frequently, consider turning it into a standard flow with explicit conditions. If an exception mostly exists to skirt an inconvenient yet necessary rule, improve recovery options instead of quietly lowering assurance.

## 13. Pre-Execution Checklist

The list below guides workflow design and operations, not test results for any specific system:

1. Have the exact deviated rule and policy version been identified?
2. Was any eligible standard path or fallback overlooked?
3. Is evidence genuinely bound to the old account, fresh, and independent of the incident?
4. Does the approver hold authority for this account tier and risk level?
5. Do compensating controls reduce the actual attack path rather than adding ceremonial steps?
6. Is the grant bound to the exact account, case, plan, and action?
7. Did the plan change after approval?
8. Does the system re-verify current state right before execution?
9. Is the operation replay-resistant and concurrency-safe?
10. Can the recovery context be used to obtain out-of-scope privileges?
11. Is there a real way to expire, cancel, and revoke at enforcement points?
12. Is exception grant expiry distinguished from revoking factors or sessions created from it?
13. Who checks outcomes and owns closing remaining items?
14. If evidence is insufficient, can access remain ungranted while guiding the user clearly?

Exceptions have value only when resolving a concrete case within an explainable, verifiable boundary. An urgent story, an approved ticket, or broad admin rights must never turn into blanket permission to recover entire accounts.
