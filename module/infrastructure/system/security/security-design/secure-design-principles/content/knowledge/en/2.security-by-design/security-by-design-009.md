# Trading Off Security Against Usability in Security by Design

**Security** and **usability** often exert competing pressures on the same user journey. An extra authentication check helps curb account takeover, yet if it appears on every minor action, users are easily disrupted. Granular authorization limits over-privileged access, yet if the permission interface is confusing, administrators may grant overly broad permissions just to get work done.

In **Security by Design**, the design team examines these effects **right when defining requirements, trust boundaries, and user flows**, before implementation. The goal is to maintain essential safety guarantees while helping users complete their work properly, with low likelihood of errors or seeking workarounds around controls.

This is a classic scenario in the **Secure Design Principles** module: applying least privilege, secure by default, defense in depth, fail-secure error handling, attack surface minimization, and evaluating architectural decisions before writing code.

## 1. Understanding the Trade-Off Properly

**Usability** includes knowing what to do, completing tasks efficiently, avoiding confusion, recovering from errors, and remaining accessible to user groups with diverse needs. In systems with security requirements, users also need to understand **what permissions they hold, what impact an action has, and how to perform it safely**.

Trade-offs appear when changing a control creates benefits and costs across multiple dimensions:

| Decision | Expected Security Benefit | Possible Usability Impact | Design Direction to Reconcile |
|---|---|---|---|
| Require stronger authentication | Reduces risk of logging in with stolen credentials, depending on method | Extra login steps, difficulty when losing a device | Support suitable phishing-resistant methods, secure enrollment and recovery flows, clear guidance |
| Auto-lock session after inactivity | Shrinks the window for someone else to abuse an open session | Loss of work context, interruption during long tasks | Choose lifetimes based on sensitivity; save non-sensitive drafts; re-authenticate before critical actions |
| Fine-grained role/resource permissions | Restricts users and services from exceeding scope | Hard to understand permissions, increased support requests | Group permissions by task, describe scope in business terms, grant least privilege by default |
| Show minimal error details externally | Reduces leakage of data and system structure | Users struggle to understand how to fix issues | Actionable messages in the UI; store technical details in access-controlled logs |
| Limit attempts or request rates | Reduces credential stuffing and abuse | Legitimate users blocked on typos or unstable connections | Context-adaptive limits; clear feedback and support paths; avoid relying on a single signal |
| Require confirmation for dangerous actions | Curbs accidental deletions, exports, or unintended permission changes | Extra steps, easy habit of clicking through | Confirm only when impact is significant; clearly state target object, scope, and consequence |

Not every usability improvement weakens security. **Good design can improve both**: password managers and suitable phishing-resistant authentication reduce memorization burden; clearly described permissions reduce mis-grants; well-verified recovery workflows reduce the urge to share accounts.

At the same time, "trade-off" never means dropping core requirements just to speed up clicks. Requirements for data separation, authorization, protecting sensitive data, or applicable legal obligations must be codified as **design constraints**, after which convenient UX options can be sought within those bounds.

## 2. Why Hard-to-Use Controls Create New Risks

A mechanism can look strong on paper yet prove ineffective when humans continually have to fight through it to get work done:

- **Alert fatigue:** confirmation dialogs appearing too often condition users to automatically click "Agree."
- **Workarounds:** if permissions are restricted yet the request-access process is too slow, staff may share accounts or move data into external tools.
- **Operator errors:** confusing permission lists cause admins to inadvertently grant higher permissions than needed.
- **Poor accessibility:** authentication flows accepting only one interaction mode can lock out users with motor, visual, or device constraints.
- **Weak account recovery:** if login is strict yet recovery requires only guessable info, attackers can go through the recovery path.
- **Disruption and data loss:** forcing re-login mid-way through a long form without draft saving can push users to record sensitive data elsewhere.

Security analysis must therefore examine **expected behavior and probable behavior** under real conditions. Legitimate users, admins, support teams, and attackers have different goals, conditions, and capabilities; a solution suited only to one group may leave gaps in another.

## 3. Framework for Evaluating Decisions Before Deployment

### Step 1 — Identify Tasks, Assets, and Trust Boundaries

Before debating buttons or timeouts, describe:

1. **Task to complete:** logging in, viewing profiles, paying, downloading reports, granting permissions, or deleting data?
2. **Assets and sensitivity:** public data, personal data, internal documents, admin rights, or system keys?
3. **Principals and context:** regular staff, admins, support agents, new users, users with accessibility needs, managed devices or shared devices?
4. **Trust boundaries:** browser ↔ API, user ↔ identity service, application service ↔ data store, one organization ↔ another.
5. **Threats and likely failures:** session hijacking, phishing, privilege escalation, accidental mistakes, lost devices, auth service disruption.

From there, write **security requirements** as testable behaviors—e.g., "only authorized personnel may export reports for their own organization"—alongside **usability requirements**—e.g., "users are clearly told why re-authentication is needed and can resume the task upon completion."

### Step 2 — Separate Mandatory Constraints from Implementation Choices

**Constraints to preserve:** never return data to unauthorized users; never allow sensitive actions when permission checks fail; never take user roles from browser-submitted fields; never expose secrets in error messages.

**Choices open to optimization:** placing extra verification at session start vs. before sensitive actions; task-based permission presets vs. advanced config screens; when re-confirmation is needed; which guidance messages and recovery paths are easiest to understand.

This separation stops teams from optimizing experience by erasing required safety guarantees.

### Step 3 — Generate Multiple Options and Examine Failure Paths

Do not evaluate only the happy path. For every option, test scenarios: user lacks an authenticator device, expired session, flaky network, authorization check unavailable, admin picks the wrong target, and user wants to cancel.

For instance, instead of repeatedly demanding re-authentication for every document view, maintain sessions appropriate to risk and require **step-up authentication** before exporting bulk data or changing permissions. This works meaningfully only when the backend genuinely enforces authentication assurance levels and policies on each action.

### Step 4 — Evaluate Against Observable Criteria

| Dimension | Evaluation Question | Suggested Metrics / Evidence |
|---|---|---|
| Risk reduction | Which attack scenarios does the option block? Are there bypass paths? | Threat modeling results, privilege-escalation tests, dependency-failure tests, config reviews |
| Task effectiveness | Can legitimate users complete the task? How many steps and how long? | Completion rate, completion time, drop-off rate, repeated-action counts |
| Comprehensibility | Can users predict authorization conditions and consequences? | User testing observations, mistake rates, support questions |
| Recovery and accessibility | Do users losing a device or needing accessibility accommodations have a safe path? | Recovery flow success, keyboard/screen-reader tests, user feedback |
| Operations | Does it raise support requests or create broad permission exceptions? | Support tickets, over-provisioned grants, unlock cases, control failure events |

Never use a single UX metric like "fewest MFA prompts" as a sole target. A change that cuts prompts while driving up account takeover probability can be unacceptable. Conversely, high block counts do not prove good security if many legitimate users are falsely blocked.

### Step 5 — Select an Option, Document Rationale, and Verify

Record the chosen option, addressed risks, user impact, rejected options and why, acceptance conditions, accountable owners, and review plans. An *Architecture Decision Record (ADR)* can be used.

Testing must include both **security testing** (cannot bypass permissions, fails closed on errors) and **usability testing** (users understand, complete, and recover), rather than assuming meeting one side satisfies the other.

## 4. End-to-End Example: Exporting an Organization's Financial Reports

### Context

A SaaS app lets employees view reports they are authorized for. **Exporting all financial reports to a file** is more sensitive than viewing individual entries because data can leave the system and be copied in bulk. Legitimate users need exports for work; attackers can abuse hijacked sessions or over-privileged accounts to download large volumes.

The product team weighs three options:

| Option | Strengths | Limitations / Risks to Consider |
|---|---|---|
| A. Require extra authentication whenever **any** screen opens | Many identity re-check points | Heavy disruption; prompt fatigue; does not replace object-level permission checks |
| B. Maintain normal sessions; require extra verification **when exporting sensitive data** | Friction focused on high-risk actions; easy to explain why | Must accurately identify sensitive actions and protect every corresponding API path |
| C. No extra verification when exporting data | Fast journey | When a session is hijacked, export amplifies damage if relying solely on regular sessions |

In this illustrative context, the team chooses **B**, provided access permissions and authentication recency are still enforced server-side; actual sensitivity and threat levels might lead other systems to stronger policies.

### Requirements and Acceptance Criteria

| Code | Security Requirement | Usability Requirement | Acceptance Checks |
|---|---|---|---|
| S-01 | Only users granted export rights for the right organization can export. | Users understand why the feature is locked and how to request valid access. | Tests with under-privileged roles, cross-organization access, and direct API calls are all blocked. |
| S-02 | Sensitive export actions require recent authentication evidence per risk policy. | Extra verification appears right before the action; upon success the user resumes the task. | Requests lacking assurance level are redirected to verify; never auto-export before meeting conditions. |
| S-03 | When identity, permissions, or step-up state cannot be verified, no data is exported. | Errors are clearly explained, with a safe retry button and support link. | Simulate identity or policy service outage; no data is exported. |
| S-04 | Users losing their primary auth method have a controlled recovery path. | Recovery flow is easy to find, supports accessibility needs, and never requires telling passwords to support staff. | Test lost device, test accessibility; recovery never skips commensurate identity verification. |
| S-05 | Export actions create forensic trails without logging sensitive content. | Display export status, completion time, and clear download instructions. | Cross-check event logs against export outcomes; verify no tokens or report contents leak. |

### Trust Boundaries and Control Placement

```mermaid
flowchart LR
    U["User and browser"] -->|"Export request"| A["Application API"]
    A -->|"Verify session, auth level"| I["Identity service"]
    A -->|"Check report / org permissions"| P["Policy decision engine"]
    A -->|"Only after allowed"| E["Report export service"]
    E -->|"Permitted-scope data"| D[("Report store")]
    A --> L["Secure event log"]
    E --> L
```

**Where trust is placed:** the browser may display prompts and statuses, yet it must never decide "step-up verified" or "export allowed." The API must verify authentication evidence and permissions from trusted sources, never relying on a `stepUpDone=true` flag sent from the client. If exports run via queues, background services must still enforce permitted scope, expiration, and target objects; queues must not become a bypass around controls.

A sensible flow:

1. User selects a report and clicks **Export**. The UI explains this downloads sensitive data and will require extra verification if the current session lacks sufficient assurance.
2. API checks authenticated identity, permissions for the report, and corresponding organization.
3. If policy demands extra verification that the session does not meet, the API returns a verification-required status; the UI launches the identity system's verification flow.
4. Once complete, the user confirms the export. The API **re-verifies** permissions, object, auth recency/level, and current policy before generating the file or export job.
5. Export output is delivered only to the authorized user over an appropriately protected channel; record minimal necessary audit events. If a verification dependency fails, the system creates no export data and guides the user to retry.

The following pseudocode focuses on mandatory server-side checkpoints:

```ts
// Business illustration: dependent functions must be implemented/tested separately.
async function requestReportExport(request: Request, reportId: string) {
  const actor = await requireVerifiedSession(request);
  const report = await reports.findByIdWithinTenant(reportId, actor.tenantId);

  if (!report || !(await policy.canExport(actor, report))) {
    throw accessDenied();
  }

  // Server decides auth level from policy, never reading flags from the UI.
  const needed = await policy.requiredAssurance(actor, report, "export");
  if (!(await identity.meetsAssurance(actor.sessionId, needed))) {
    return stepUpRequired(needed);
  }

  // Export worker must also enforce the authorized scope.
  const job = await exportService.createScopedJob(actor, report);
  await audit.recordExportRequest(actor, report.id, job.id);
  return { jobId: job.id };
}
```

This pseudocode illustrates the **order of protections**, not a complete session or queue implementation. In a real system, precisely define permission policies, how assurance levels and expirations are verified, output protection, check-vs-execution consistency, and service behavior when a dependency is unavailable.

### Failure Experience Is Part of Secure Design

| Scenario | Safe Backend Behavior | User-Supporting UI |
|---|---|---|
| Lacks export permission | Deny before creating any file | State required permission and request channel; show no other organization's data |
| Insufficient auth level | Create no file; require extra verification | Explain why verification is needed and help return directly to the task |
| Lost authenticator device | Never bypass auth just because the user faces difficulty | Offer verified alternate/recovery methods; clearly show how to reach support |
| Identity or policy service errors | Deny or defer sensitive action; log error | Show temporary outage message, allow safe retries; display no internal error codes or secrets |
| User clicks Export multiple times | Do not spawn unintended duplicate jobs | Show processing status; support safe idempotent retries and notify on completion |

## 5. Techniques That Preserve Security While Staying Usable

### Risk-Based and Step-Up Authentication

Not every operation needs the same assurance level. Viewing public info, reading sensitive data, changing payout accounts, and granting admin rights carry different impacts. Step-up authentication can be required for high-risk actions, based on time since strongest auth or suspicious session signals.

Be cautious with "trust known devices": a single signal can be spoofed or altered. Policies must be enforced server-side, tested against session hijacking, and backed by safe recovery paths. Phishing-resistant methods like **passkeys** can lower credential theft risk and reduce memorization burden, while still requiring evaluation of device support, enrollment, and recovery.

### Task-Oriented Permissions, Secure Defaults

Instead of presenting users with dozens of disjointed technical permissions, offer task-based permission presets like "View reports" or "Approve requests." Each preset must have clear scope: which project, which organization, which actions, valid until when. Dangerous permissions must state their impact before confirmation. The API still enforces **least privilege** and **default deny**, regardless of how simple the UI looks.

### Designing Meaningful Notifications and Confirmations

A helpful warning should state the **action**, **target object**, **impact**, and **how to undo/go back**. "You are about to grant full report export access to group X" is more valuable than "Are you sure?".

Reducing trivial confirmations helps users pay closer attention to critical warnings. For high-impact or hard-to-reverse actions, require explicit confirmation, target re-verification, or appropriate approvals. Never substitute a confirmation dialog for server-side permission checks.

### Fail Securely and Recoverability

**Fail secure** means that when security conditions cannot be verified, the system must not execute the action requiring those conditions. It does not demand a useless UI: drafts can be preserved within permitted scope, errors explained, later retries allowed, or users routed to a verified support flow. Avoid exposing tokens, internal policy details, or unauthorized object data to callers.

### Accessibility Is a Practical Design Requirement

Test keyboard navigation, screen readers, understandable error states, reasonable interaction timeouts, and alternative auth methods matching required assurance levels. Never assume everyone has the same phone model, dexterity, or stable network. An accessible auth flow helps users complete security steps properly and reduces the need for workarounds.

## 6. Measuring and Operating Post-Release

Evaluating trade-offs does not stop at architecture review. Post-deployment, observe both control effectiveness and impact on legitimate tasks.

| Signal to Monitor | Useful Interpretation | Cross-Check Against |
|---|---|---|
| Export denial rate | May reflect accurate blocking or a policy causing errors for valid users | Breakdown by cause, role, organization, false-denial cases |
| Step-up completion rate | Reflects friction in the verification path | Account takeover counts, device issues, and accessibility |
| Time from export request to completion | Reflects workflow efficiency | Action sensitivity, system performance, queue failures |
| Account recovery request volume | May indicate enrollment issues or lost authenticators | Identity controls during recovery, abuse events |
| Broad permission exceptions | May show role design does not fit actual work | Effective permission audits, new business needs, exception approvals |

Break down metrics by relevant task groups and user cohorts, avoiding averages that mask a group being systematically excluded. Every change needs pre-agreed acceptance criteria, test results, and a response plan if metrics degrade.

When experimenting with UI variations, **mandatory security constraints must continue to be enforced** across every variant. You can test wording, step ordering, permitted method selection, or prompt timing; never use product experiments to let one user cohort bypass required controls.

## 7. Documenting Trade-Off Decisions with an ADR

Short structural example:

> **Decision:** Require step-up authentication when exporting sensitive reports rather than on every screen.  
> **Context:** Must prevent abuse of hijacked sessions in bulk exports; legitimate users must read reports frequently.  
> **Mandatory requirements:** Server-side object/organization permission checks; deny when assurance level or permissions cannot be verified.  
> **Rationale:** Concentrates extra verification on high-impact actions and reduces repetitive prompts.  
> **Options considered:** Re-authenticate on every screen; rely solely on initial login session.  
> **Residual risk:** Sessions can still be abused in other features; continue protecting those proportionally to their risk levels.  
> **Evidence to collect:** Privilege-escalation and dependency-failure tests, verification completion rates, feedback from users who lose devices.  
> **Approver / review trigger:** Defined by project process; revisit when data types, authentication policies, or access models change.

ADRs help future teams understand **why** a design was chosen, preventing UX tuning from inadvertently removing a control once deemed essential.

## 8. Scenario Exercise

**Scenario:** An HR administration app lets authorized officers approve payroll bank-account changes. Staff complain that requiring extra verification whenever opening any profile slows work down. A new proposal suggests removing all extra verification steps.

Complete:

1. Name at least two assets or consequences to protect and two trust boundaries in this flow.
2. Write one **security requirement** for changing payroll bank accounts and one **usability requirement** for the officer's workflow.
3. Propose two design options; compare their effects on fraud risk, legitimate operations, and recovery when a device is lost.
4. Design at least four test cases: valid operation, unauthorized access, insufficient verification level, and failing verification service.
5. Choose two security metrics and two UX metrics to evaluate post-release.

**Self-assessment hints:** a sensible option allows opening profiles under normal authorization, yet requires step-up authentication and explicit target confirmation **before saving payroll account changes**. The backend must check the officer's permission on that specific profile, verify authentication state, and deny when conditions are unmet or dependencies fail. Account recovery paths must be verified; the UI explains why extra verification is required. Consider anomaly detection for changes, notifications to affected parties, and approval policies matching organizational risk.

## 9. Questions to Answer Before Locking the Design

- Which actions are genuinely sensitive, who holds permission to perform them, and what is the impact if abused?
- Does the control sit at a trusted enforcement point, or only in the UI?
- Do legitimate users understand why they are blocked and have a verified way to resolve it?
- When authentication, authorization, or dependent services fail, does the system stay in a safe state?
- Are any users or circumstances unable to complete the flow due to device, network, or accessibility limits?
- Does the decision have security evidence, usability evidence, and an owner accountable for re-evaluation?

**Core point:** Trading off security against usability is an **architectural decision grounded in risk and real behavior**. Protect assets at trust boundaries, enforce least privilege and secure defaults server-side, and fail securely; then design journeys clear and convenient enough for users to complete their work safely.
