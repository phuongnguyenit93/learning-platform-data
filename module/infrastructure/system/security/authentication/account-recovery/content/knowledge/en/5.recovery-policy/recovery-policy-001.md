# Ownership and Review of Account Recovery Policies

An account recovery flow is not merely a password reset email feature. It determines who is re-granted access when a user loses a password, MFA, passkey, or authentication device. That decision can change the principal controlling the account, so it requires a policy with clear accountability that is reviewed throughout the product lifecycle.

In the **Recovery Policy** chapter of the **SECURITY_AUTHENTICATION_ACCOUNT_RECOVERY** module, this lesson focuses on **Policy ownership and review**: who owns the policy, who is authorized to change it, what evidence is used to evaluate it, and what must happen when the policy is no longer fit for purpose.

The scenarios, roles, and thresholds in this lesson are design examples. Organizations must adapt them to their assets, operational capabilities, and risk levels; they are not a uniform set of requirements applicable to every service.

After this lesson, learners will be able to:

- Distinguish the person accountable for the policy from those who implement it and those who handle recovery requests.
- Establish the scope, responsibility matrix, and policy change workflow.
- Design a review schedule along with out-of-band review triggers.
- Manage time-bound exceptions without turning customer support into a control bypass path.
- Reconcile documentation, configuration, and actual behavior to detect policy drift.

## 1. Why Does a Recovery Policy Need an Owner?

Consider a service where three changes happen independently:

1. The engineering team adds passkeys and treats them as the primary sign-in method.
2. The support team still follows old instructions: receiving an email from the right address is sufficient to remove all authentication factors.
3. The operations team increases the recovery token lifetime to reduce resend requests.

Each team may be solving a real problem. However, combined together, the service may allow someone who controls the mailbox to bypass passkeys while simultaneously extending the token usage window. Nobody intentionally approved the entire new risk posture.

A lack of ownership often surfaces in statements such as:

- “That is the rule from the legacy system.”
- “Support has always handled it this way.”
- “It is just a configuration change, not a policy change.”
- “The security team already gave feedback, so they must be responsible.”
- “Recover the account first; file the exception record later.”

A clear owner helps turn fragmented decisions into a coherent policy. However, having an owner's name in a document is not enough; that person must have decision-making authority, coordination mechanisms, and responsibility for monitoring enforcement.

### Ownership Does Not Mean One Person Decides Everything Alone

The policy owner holds ultimate accountability for ensuring the policy is complete, consistent, operated by designated people, and updated on time. They still rely on other roles to validate parts within their respective expertise and authority.

For example, the owner cannot unilaterally declare that the system revokes all refresh tokens if the engineering team does not yet have the capability to do so. The risk acceptor must also sit within the authority level established by the organization, rather than being inferred from the fact that someone wrote the document.

## 2. Distinguishing Policy, Technical Standards, and Runbooks

These three document types are related, but they do not replace one another.

| Component | Question to Answer | Example in Recovery |
|---|---|---|
| Policy | What is permitted, prohibited, what evidence is required, and who has decision authority? | Do not remove strong authentication factors based solely on email when the account segment requires independent evidence |
| Technical standard or design | Through what mechanism must the system enforce the rule? | Purpose-bound, time-limited, single-use tokens enforced via atomic operations |
| Operational runbook | How do staff or on-call operators handle a specific situation? | Steps for intaking a user who lost MFA, collecting permitted evidence, and escalating when requirements are not met |
| Deployment configuration | Which values and behavioral branches are currently active? | Rate-limiting thresholds, accepted evidence types, and waiting periods per account group |

A policy should be specific enough to drive decisions without copying the entire source code or step-by-step operational instructions.

Conversely, a configuration change can alter the effective policy in practice. Lowering evidence requirements, allowing MFA removal through support, or expanding the permissions of a recovery session all require impact assessment, even if no document titled “policy” is edited.

A maintainable structure is:

> Policy rule → technical or operational control → verification evidence → accountable owner.

For example:

> Recovery tokens are single-use only → atomic check-and-consume → concurrency tests with two simultaneous requests and token consumption events → authentication implementation owner.

This linkage helps reviewers know where to look for evidence instead of reading a generic statement that “recovery must be secure.”

## 3. Establishing Scope Before Assigning Responsibilities

A policy that only says “account recovery” easily misses different entry paths. The scope must explicitly list:

- Password reset.
- Loss of MFA or backup codes.
- Loss of a passkey, a device holding a passkey, or access to the associated sync account.
- Loss or change of email, phone number, and recovery channels.
- Recovery through support, administrators, or another self-service portal.
- Enrollment of new factors, handling of old factors, and post-recovery sessions.
- Ownership disputes or suspected account takeover.

Account types and actions must also be distinguished. Administrative accounts, regular consumer accounts, and organization-managed accounts may have different requirements.

If authentication is performed by an external identity provider, responsibilities at the federation boundary must be specified: which party recovers the identity, which party reassigns application permissions, and which party notifies and revokes local sessions. Do not assume that because the provider recovered an account, all application authorization decisions have already been addressed.

### Asking Questions by Resulting Privilege

For each branch, specify clearly:

1. What must the requester prove?
2. What evidence is accepted, and is it independent of the lost factor?
3. Once conditions are met, what are they allowed to change?
4. When may a session be created, and what permissions does that session have?
5. How are pre-existing factors and access rights handled?
6. Who is authorized to handle cases with insufficient evidence?
7. What audit trail must be stored so the decision can be explained?

The scope ends with re-granting access and handling post-recovery effects, not merely at the “password reset successful” screen.

## 4. Required Roles and Corresponding Authority

Job titles may vary across organizations. What must be preserved is that responsibilities and decision-making authority are not left unowned.

| Role | Primary Responsibilities | Boundaries to Clarify |
|---|---|---|
| Policy owner | Maintain scope, organize reviews, coordinate changes, and track open issues | Do not self-certify all technical controls or assume all risk-acceptance authority |
| Technical owner | Translate rules into design, configuration, testing, and monitoring mechanisms | Do not silently lower evidence requirements just to make a flow work |
| Security representative | Assess threat models, evidence independence, and takeover risks | Do not replace product and operational accountability with a one-time review comment |
| Support operations owner | Maintain runbooks, training, permissions, and manual handling quality | Do not invent a verification method outside the policy |
| Product or service owner | Assess user impact, accessibility, and recovery needs | Do not use recovery completion rate as the sole criterion |
| Risk-acceptance authority | Decide whether to accept residual risk within delegated scope | Must specify scope, rationale, and expiration when required |
| Data, privacy, or legal representative when relevant | Assess identity evidence collection, access, and data retention | Participate only on real issues; do not turn every recovery into sensitive document collection |
| System operations or incident response | Monitor deployment, handle failures, and trigger emergency mechanisms | Do not open a weaker privilege-granting path merely to restore availability |

In small teams, one person may hold multiple roles. Role combination must be documented, and an independent reviewer should be arranged for sensitive changes where appropriate, rather than creating the illusion of multi-layer review when one person performs every step.

### Example RACI Matrix

In the matrix below:

- **A — Accountable:** the role ultimately accountable for the outcome of the activity.
- **R — Responsible:** the role directly executing the work.
- **C — Consulted:** the role providing input.
- **I — Informed:** the role kept updated.

Each row designates one A to prevent diffused final accountability. The authority of each A must align with real governance mechanisms.

| Activity | Policy Owner | Engineering | Security | Support | Product | Risk Authority |
|---|---|---|---|---|---|---|
| Maintain scope and review schedule | A/R | C | C | C | C | I |
| Assess risk of a change | A | R | R | C | C | C |
| Verify implementation meets rules | C | A/R | C | C | I | I |
| Update runbooks and training | C | C | C | A/R | I | I |
| Approve risk acceptance beyond normal thresholds | R | C | C | C | C | A |
| Publish approved policy version | A/R | C | C | C | I | I |
| Conduct periodic review | A/R | R | R | R | C | C |

This matrix does not mean a single A replaces all approval gates. For example, the policy owner is accountable for publishing, yet still must obtain mandatory risk-acceptance sign-off before publication.

## 5. Minimum Record of a Recovery Policy

A useful policy record needs enough information for someone else to take over without guessing the original intent.

| Field | Required Content |
|---|---|
| Identifier and version | Stable policy ID, content version, and status |
| Protection objective | Assets, actions, and takeover risks to control |
| Scope | Services, account types, channels, and recovery branches |
| Owner and delegate | Accountable role, contact method, and backup when absent |
| Decision rules | Evidence, restrictions, waiting periods if any, and denial conditions |
| Approval authority | Who may approve changes, exceptions, and residual risk |
| Execution links | Related configuration, design docs, runbooks, and tests |
| Review evidence | Decisions, findings, action items, and verification results |
| Effective status | Start time of enforcement and handling of in-flight cases |
| Review schedule | Next due date, review triggers, and organizer |
| Change history | Summary of changes, rationale, approver, and impact scope |

### Example of a Compact Policy Record

~~~text
Policy ID: AR-POL-01
Name: Access recovery upon loss of authentication factor
Scope: Consumer accounts; self-service and support
Owner: Role responsible for identity platform
Implementation Owner: Role responsible for Authentication service
Operations Owner: Role responsible for account support
Status: Proposed draft, not yet in effect

Rules:
- Email proof does not by itself authorize removal of all MFA/passkeys.
- Sensitive actions require the exact approved evidence set.
- Recovery context has low privilege and is bound to the exact case.
- Explicit decisions apply to post-recovery sessions and old factors.

Exceptions:
- Only within defined scope and approval authority.
- Must have an expiration, compensating controls, and closure criteria.

Review:
- On a schedule commensurate with risk level.
- Out-of-band upon factor changes, incidents, or discovered bypasses.
~~~

This is an illustrative record skeleton, not a policy ready for immediate deployment. Phrases such as “exact approved evidence set” must be replaced with concrete rules or links to an owned decision matrix.

## 6. Turning Policy into Verifiable Decisions

A policy stating “verify thoroughly before recovering” is hard to implement and equally hard to review. Rules should be described by scenario, evidence, and granted privileges.

| Illustrative Scenario | Question the Policy Must Answer | Implementation Evidence to Inspect |
|---|---|---|
| Lost password but still holds passkey | Which actions is the passkey allowed to authorize? | Implemented flow, API authorization decisions, and scope tests |
| Lost MFA, still has email access | Is email sufficient; if not, what evidence is required? | Decision matrix and denial or escalation branches |
| Mailbox suspected compromised | May secrets still be sent and verified via that channel? | Risk evaluation branch, independent channel, and support runbook |
| Lost all factors | Is there an eligible verification path, or must access remain ungranted? | Escalation rules and decision records |
| Token already used or expired | Are there any cases where checks are skipped? | Server-side validation, concurrency handling, and live configuration |
| Recovery completed | How are sessions, backup codes, and existing permissions handled? | Revocation mechanisms, processing events, and enforcement tests |
| Agent wants to remove MFA manually | Who has authority and what evidence is mandatory? | Support tool permissions, approval records, and action logs |

Invariants must be identified. For example:

- An email token must not be misused to remove authentication factors.
- Do not grant a full session simply because a recovery context was created.
- Do not use a newly enrolled factor registered by the requester to prove they were authorized to perform the preceding recovery.
- Do not treat sending a code twice to the same mailbox as two independent evidence sources.
- Do not allow support to bypass mandatory conditions with an uncontrolled action button.

Invariants help evaluate a change independently of screen names or source code structure. If the same privilege can be obtained through an administrative API, the rule must still apply.

Limitations must also be recognized: when a service only has email and lacks independent evidence, the policy cannot claim to reliably distinguish the legitimate user from someone controlling the mailbox. Ownership includes disclosing the actual assurance level and routing risk-acceptance decisions to the proper authority.


## 7. Scheduled and Event-Driven Reviews

Periodic reviews uncover accumulated drift. Event-driven reviews enable responses to changes that cannot wait for the next cycle.

### Choosing a Cadence Based on Risk

Review frequency should consider:

- Sensitivity of data and privileges accessible after recovery.
- Scale and rate of change of the service.
- Proportion of manual handling and dependency on third-party providers.
- Number of exceptions, open issues, and observability of actual behavior.
- Potential damage if the policy is flawed or users cannot recover.

For example, an organization might choose quarterly reviews for a rapidly changing flow and a longer cadence for a stable one. This is an illustrative choice; completing a set number of meetings per year does not imply the policy is secure.

Each cycle needs a due date, an organizer, and an input evidence package. “Review when time permits” is not a trackable plan.

### Events That Should Trigger an Out-of-Band Review

| Event | What Needs to Be Re-examined |
|---|---|
| Adding passkeys or changing MFA models | Does recovery undermine the assurance of the new factor? |
| Modifying the all-devices-lost branch | Alternative evidence, support permissions, and denial conditions |
| Account takeover incident or near-miss | Which rule was bypassed, enforcement gaps, and impact scope |
| Changing email, SMS, or identity providers | Responsibility boundaries, latency, failure modes, and fallbacks |
| Sharp rise in denials or drop-offs | Is the policy blocking legitimate users or is the UI confusing? |
| Repeated exceptions of the same type | Is a legitimate need unmet, or is a bypass path forming? |
| Change in data classification or user base | Are risk level, accessibility, and evidence still appropriate? |
| Changes to support tools or permissions | Do new permissions allow changing email, removing factors, or minting sessions? |
| Owner changes teams or leaves | Who assumes accountability, review schedule, and open issues? |
| Configuration drift from documentation detected | Which behavior is actually live and how must risk be contained? |

A trigger does not necessarily require rewriting the entire policy. Only the affected scope may be reviewed, provided the rationale for leaving the rest unchanged is documented.

### When a Review Becomes Overdue

Do not automatically disable all recovery solely because documentation is overdue; that can cause mass account lockouts without accurately reducing risk.

Instead, escalate through the defined mechanism, assess current risk, assign an owner, and set a remediation deadline. If a dangerous branch must be restricted, that decision requires a defined scope and a concrete support plan.

An overdue policy also does not automatically become “risk accepted.” Acceptance must be decided by the proper authority and formally recorded.

## 8. Review Workflow from Evidence to Action

A review cycle can be carried out in six steps.

### Step 1: Confirm Scope and Active Versions

Gather the policy version, critical configurations, API branches, runbooks, and relevant providers. Determine whether multiple versions are running concurrently across regions, account cohorts, or rollout stages.

If documentation states one waiting period while configuration enforces another, compliance cannot be concluded from documentation alone.

### Step 2: Collect Scoped Evidence

Evidence may include:

- Current decision diagrams and threat models.
- Test results for critical recovery properties.
- Event data and aggregated metrics.
- Support case samples drawn using defined criteria.
- Lists of support tool permissions and administrative actions.
- Active exceptions, expired exceptions, and unfinished action items.
- Incidents, user feedback, and accessibility issues.

There is no need to copy raw tokens or identity documents into the review package. Use case IDs, redacted data, and need-to-know access. Policy review is not a justification for creating another store of recovery secrets.

### Step 3: Reconcile Rules Against Actual Behavior

For each critical rule, determine:

1. Where is it enforced?
2. Who can alter or bypass it?
3. Is there any self-service, support, or administrative path yielding the same outcome with weaker requirements?
4. What evidence confirms the control is effective?
5. When a component fails, what behavior does the system fall back to?

Do not inspect only the happy path. Check expired tokens, concurrent requests, insufficient evidence, provider timeouts, failed session revocations, and recovery disputes.

### Step 4: Evaluate Security and Recoverability Together

A system that rejects every user may reduce recovery abuse, yet fails its recovery purpose. A system that approves every request may achieve high completion rates, yet increases takeovers.

Analyze affected user groups: users who lost devices, users who no longer have their phone number, users relying on assistive technologies, and users with compromised accounts. Real usability difficulties should drive improvements in fallback options, not automatic removal of evidence checks.

### Step 5: Record Decisions and Assign Actions

Outcomes must fall into clear categories:

- Continue the current policy because evidence shows it remains appropriate.
- Amend the policy or its enforcement, with an assigned owner and due date.
- Accept a specific residual risk within an approved scope.
- Restrict or halt a recovery branch, accompanied by a plan for affected users.
- Request additional evidence before concluding.

“Discussed” is not an outcome. A finding is also not closed merely because a work ticket was created.

### Step 6: Verify Remediation and Close the Review

The accountable person verifies that the change is live, runbooks are updated, and appropriate verification evidence exists.

For example, a finding that “agents can remove MFA without an approval record” is only closed once tool permissions and actual workflow have changed—not when a paragraph of guidance is added to a document.

The closing record must list remaining open items. Ending a review cycle must not be used to make unresolved risks disappear.

## 9. Reading Metrics Without Creating Wrong Incentives

Metrics help surface problems, but they do not replace decision analysis.

| Metric | Intended Use | Common Misinterpretation |
|---|---|---|
| Recovery completion rate | Track recoverability by branch and user cohort | Raising the rate by dropping verification steps can weaken the policy |
| Abandonment or denial rate | Locate friction points and mismatched evidence | Not every failure represents a legitimate user being blocked |
| Completion time by percentile | Spot delays; distinguish intentional waiting periods from failures | An average hides cohorts experiencing extreme waits |
| Confirmed recovery-related takeovers | Assess impact and attack paths | Zero reports does not prove zero incidents; confirmation often lags |
| Exception frequency and age | Detect temporary workarounds becoming permanent | Closing an administrative ticket does not guarantee exception access was revoked |
| Support escalation and reopen rate | Find unclear rules or inconsistent decisions | Cases must be sampled; standalone counts do not explain root cause |
| Configuration drift and session revocation outcomes | Verify enforcement reliability | A “revocation command sent” event does not prove old tokens lost access |

When reporting rates, state the denominator and counting unit. One person can generate multiple requests; “100 emails sent” differs from “100 accounts needing recovery.” Measurement windows, incident reporting lag, and data coverage must also be specified.

Segment by branch, account type, and policy version when sufficient data exists. Looking only at system-wide totals can mask a small but dangerous support branch beneath high volumes of ordinary password resets.

Alert thresholds should derive from risk, operational capacity, and baseline data. Do not pick an arbitrary number and use it to automatically lower evidence checks or flag all users as fraudulent.

## 10. Change Management and Policy Versioning

A change must be tracked from proposal to live runtime behavior.

~~~mermaid
flowchart LR
    A["Proposal and rationale"] --> B["Impact and risk assessment"]
    B --> C["Proper authority approval"]
    C --> D["Implementation and verification"]
    D --> E["Version activation"]
    E --> F["Outcome monitoring"]
    F --> G["Review or supersede"]
    B --> H["Revision requested"]
    H --> A
~~~

### Contents of a Change Proposal

A proposal should include:

- The specific problem and affected user groups or assets.
- Rules before and after the change.
- Impact on evidence, support permissions, sessions, and recovery channels.
- New risks, mitigations, and residual risk.
- Plans to update configuration, APIs, runbooks, training, and user communications where needed.
- Activation criteria, monitoring criteria, and safe rollback procedures.
- Handling of in-flight recovery cases.

Do not bundle high-risk changes under generic descriptions like “improve user experience.” For example, reducing screen steps is a UI change; removing a passkey requirement changes the evidence level, even though both shorten the form.

### Classify by Impact, Not Patch Size

Fixing a typo does not need the same workflow as allowing support to remove MFA. Conversely, a single configuration line changing a condition from “email plus independent evidence” to “email” can be a major change.

Organizations should define upfront which change categories require which approvals. The goal is placing controls where they matter, not forcing every edit through the same review chain.

### Bind Versions to Decisions and Configurations

A recovery record should be traceable to:

- The policy version and rule set applied.
- The relevant configuration version or deployment decision.
- The evidence and timestamp of evaluation.
- Any accepted privilege changes.

Recording only “policy v2” while configuration changes independently without a trail is insufficient to explain a past decision.

### In-Flight Cases Need Transition Rules

Suppose a new version requires additional evidence due to a discovered bypass. Pending cases must not automatically complete under the weak rule simply because they were initiated before discovery.

On the other hand, applying new rules should not silently reset all waiting periods or trap legitimate users in an endless loop of demands.

Explicitly decide which cases:

- May continue under the previous decision within an acceptable boundary.
- Must be re-evaluated or provide additional evidence.
- Must be canceled because baseline conditions are no longer safe.
- Need transition support due to version differences.

User-facing changes should be explained appropriately without exposing details that aid abuse.

### Rollback Does Not Mean Restoring a Vulnerability

If a new version causes errors, reverting the entire old configuration may reopen a recovery path known to be unsafe.

A rollback plan may involve temporarily restricting the faulty branch, using an approved fallback channel, or keeping the new control while fixing the UX issue. Rollback criteria should be prepared before activating the change.

## 11. Exceptions, Emergencies, and Support Boundaries

Two cases must be distinguished:

- **Manual handling within policy:** an agent executes a branch whose conditions, evidence, and authority are already clearly defined.
- **Policy exception:** a proposal to deviate from active rules; requires a separate decision under the exception mechanism.

If the workflow already allows an agent to verify using a valid backup code, doing so is not an exception. Conversely, dropping independent evidence because the requester says it is “urgent” is a significant deviation, not routine support work.

### What Must an Exception Record Contain?

| Element | Purpose |
|---|---|
| Deviated rule and rationale | Know precisely what is being waived or altered |
| Scope of accounts, actions, and systems | Prevent the exception from spreading to unintended cases |
| Threat assessment and residual risk | Document potential consequences |
| Requester and approver | Ensure proper authority and accountability |
| Compensating controls | Reduce risk through mechanisms that are genuinely effective |
| Start and expiration times | Prevent temporary workarounds from existing indefinitely |
| Closure or revocation mechanism | Ensure exception privileges are actually removed |
| Outcome verifier | Confirm the exception was genuinely closed |

An extra email alert is not a sufficient compensating control if the risk under consideration is an adversary controlling that exact mailbox. A waiting period also does not create new identity evidence on its own.

Some risks may fall outside acceptable exception tolerances. When sufficient authority or suitable controls are lacking, access must remain ungranted rather than assuming every exception can be approved.

### Example: MFA Provider Outage

Suppose users cannot receive a certain OTP type because a provider is down. A dangerous reaction is temporarily allowing all accounts to remove MFA via email.

Handling should start with pre-approved fallbacks: use another valid independent factor, limit scope strictly to the affected cohort, or route to support under the same evidence requirements. If no sufficiently safe path exists, recovery for certain accounts may have to be delayed.

An emergency procedure needs an on-call authority, change scope, expiration limit, monitoring, and post-incident review. “Emergency” does not prove the requester is the account owner.

Repeated exceptions are input for the review cycle. Either the policy fails to meet a legitimate need, or someone is using exceptions to skirt controls. Find the root cause before turning a temporary workaround into the default.

## 12. Ownership Handover and Detecting Policy Drift

Ownership must be tied to a durable role, with both a current incumbent and a designated backup. A group mailing alias with no named accountable person does not solve the problem.

During handover, transfer at minimum:

- Scope, active versions, and integration points.
- Review schedule, active exceptions, and residual risks.
- Open findings, due dates, and assigned owners.
- Change approval authority, engineering contacts, and support points of contact.
- Access to evidence and monitoring dashboards with appropriate permissions.

The incoming owner must confirm acceptance of responsibility. Updating a name in a document while leaving orphaned exceptions behind is an incomplete handover.

### Signs of Policy Drift

Policy drift is the gap between published rules and effective runtime behavior. Examples:

- Documentation requires single-use tokens, yet two concurrent requests both succeed.
- Policy requires independent evidence, yet the support tool has a bypass button.
- Runbooks require session revocation, yet the application still accepts old refresh tokens.
- Rule sets changed, yet recovery records do not capture the decision version.
- A temporary incident configuration flag was never reverted after the incident ended.

Drift can be detected through configuration comparison, testing of critical properties, administrative permission audits, and case sampling. Automated checks should be complemented by reviewing real decisions, especially for manual recovery.

When drift is detected, determine which behavior is actually live, the impact scope, and whether emergency containment is needed. Simply rewriting documentation to match weaker runtime behavior is not a complete fix.

## 13. End-to-End Example: Deploying Passkeys Without Updating Recovery

A service adds passkeys to protect sign-in. Users may lose devices, so support still needs to assist with recovery.

During a review, the team discovers:

- Self-service sign-in requires a passkey under the new policy.
- The legacy support tool allows deleting all passkeys after the requester replies to an email.
- Newly recovered accounts receive a full session immediately.
- Support tickets do not record the policy version or evidence used.

This is not merely an agent training error. Rules, tool permissions, and session issuance are collectively enabling a weaker path.

A remediation plan with clear ownership might look like:

| Action Item | Accountable Role | Completion Evidence |
|---|---|---|
| Define policy for lost passkeys and loss of all devices | Policy owner with Security and Product | Approved decision matrix |
| Restrict email-only passkey deletion branch | Technical owner and Support owner | Aligned tool permissions, API checks, and runbooks |
| Separate recovery context from full account sessions | Technical owner | Scope checks and session issuance criteria tests |
| Decide handling of sessions, old factors, and in-flight cases | Policy owner with Engineering | Active transition rules and revocation plan |
| Address needs of users who lost all factors | Support owner and Product | Clear escalation path; no promised recovery without sufficient evidence |
| Verify impact and close findings | Policy owner | Deployment evidence, monitoring results, and residual items |

If temporary containment prevents a user cohort from recovering immediately, that impact must be recorded and tracked. Do not report success simply because abuse dropped while recoverability problems were shifted entirely into the support queue.

## 14. Questions for a Review Session

The following questions evaluate governance quality rather than merely checking whether documentation exists:

1. Who holds ultimate accountability if the policy enables account takeover? Does that person have authority to fix the issue?
2. Which recovery paths exist outside the standard user interface?
3. What evidence remains valid when email or a device has already been compromised?
4. Does each sensitive action have explicit conditions, or does one verification unlock every action?
5. Can actual support permissions do more than what the runbook allows?
6. Can a configuration change lower verification requirements without going through the proper process?
7. Which policy version was applied to a specific case, and can that be proven?
8. When a provider fails, what fallback does the system use? Does it silently lower evidence requirements?
9. Which exceptions are currently active, who tracks them, and what ensures they expire?
10. Which legitimate users are struggling to recover, and does the solution preserve required verification?
11. Were findings from the last cycle fixed in the system, or only closed in the issue tracker?
12. If the owner is absent or leaves the team today, who takes over the review schedule and open decisions?

A well-governed policy must answer both sides: **why the system permits re-granting access**, and **who is accountable for proving that the rule remains appropriate, is actively enforced, and will be updated when conditions change**.
