# Handling Proofing Failures in IAM Identity Lifecycle Management

## Learning Objectives

After this lesson, learners will be able to:

1. Explain why **identity proofing** can fail and distinguish unverifiable outcomes from confirmed fraud.
2. Categorize root causes by **data, evidence, matching, risk, technical, and workflow** to choose appropriate responses.
3. Design proofing states, retry policies, supplemental verification, manual review, and controlled appeal mechanisms.
4. Ensure **no access is granted beyond the verified trust level** in Joiner–Mover–Leaver (JML) flows.
5. Connect proofing outcomes to source systems, IAM/IGA, IdP, provisioning, SSO, SCIM, and RBAC/ABAC.
6. Record audit evidence, monitor quality metrics, and handle personal data safely during failure investigations.

## 1. What Is Identity Proofing and What Does "Failure" Mean?

**Identity proofing** is the process of collecting and evaluating evidence to establish confidence that an entity being registered genuinely holds the claimed identity. In enterprise identity lifecycle management, proofing may occur when onboarding new hires, registering contractors, restoring access after hiatuses, resolving duplicate profiles, or performing sensitive changes.

Example: HR records a person as a new employee. IAM must check whether the HR record has a valid provenance, whether the account recipient matches the hired person, and whether policy-defined checks pass. Only with sufficient evidence may the system proceed to account creation and corresponding access grants.

**A proofing failure does not automatically mean the requester is an attacker.** It may result from:

- Blurry ID photos, malfunctioning devices, or dropped network connections.
- Source records having typos, unaccented names, or unrecorded legal updates.
- Expired evidence, missing attributes, or evidence unacceptable at the required assurance level.
- Inconclusive matching requiring authorized human review.
- Detected signs of document forgery, wrong-subject identity use, or anomalous behavior.
- User inability to complete a verification method due to accessibility barriers or special circumstances.

Distinguishing causes helps systems **stay secure without falsely rejecting legitimate users**.

### 1.1. Distinguishing Three Often-Conflated Processes

| Process | Question to Answer | Example | Consequence on Failure |
|---|---|---|---|
| **Identity proofing** | Does the claiming person/entity have sufficient evidence tied to this identity? | Cross-checking HR details and ID evidence at signup | Insufficient basis to activate identity at target trust level |
| **Authentication** | Does the accessing party control the account's credentials? | Using passkey, MFA, certificate, or token | Deny that authentication attempt, or require another method |
| **Authorization** | Which actions on which resources may the authenticated principal perform? | RBAC/ABAC checks permission to open accounting records | Deny the unauthorized action |

Someone can pass initial proofing yet enter a wrong password at login; that is an **authentication failure**, not a proofing failure. Conversely, an account being able to log in does not prove **assigning that account to the right person** was thoroughly checked.

Proofing also differs from **account correlation**: two records sharing a name do not prove they belong to one person. Mislinking can expose another person's access and data.

## 2. Objectives of a Failure-Handling Workflow

A sound workflow balances four simultaneous objectives:

1. **Security:** do not activate sensitive accounts/rights when evidence falls short; do not build workarounds lowering verification rigor.
2. **Recoverability:** let legitimate users fix data, supply alternative evidence, or receive manual review assistance.
3. **Traceability:** know which step failed, why, who decided, which permissions stayed blocked, and how the case resolved.
4. **Privacy and accessibility:** collect only needed data, restrict storage, avoid exposing fraud-detection logic, and never force everyone onto one inaccessible channel.

If a system merely displays "Verification failed" without next steps or support, valid workers may fail to start on time. If it ignores errors to push onboarding through, a mislinked account could gain system access.

## 3. Classifying Proofing Failure Causes

Group causes based on **observed signals** and check results; never slap a single "fraud" label on every situation.

| Error Category | Illustrative Scenario | Nature | Appropriate Handling |
|---|---|---|---|
| **Missing evidence** | Mandatory document/method not yet provided | Incomplete | Guide supplementation, set deadline, allow session continuation |
| **Poor evidence quality** | Blurry photo, covered corners, unreadable | Recoverable | Allow recapture/resubmission within reasonable limits |
| **Invalid evidence** | Expired, unacceptable document type | Fails rules | Explain valid evidence types; offer alternative options |
| **Information mismatch** | Name, birth date, or worker ID differs from HR | Uncorrelated | Verify source, fix per data ownership, manual review |
| **Inconclusive matching** | Photo/face or attribute match lacks confidence | Inconclusive | Supplemental verification or alternative support channel |
| **High risk** | Forged document signals, inconsistent flow, suspected takeover | Needs investigation | Hold pending, route to authorized reviewer, limit signal disclosure |
| **Integration failure** | HR API, verification vendor, or vault unresponsive | Technical error | Safe retry, circuit breaker, log error codes and fallback path |
| **Operational / process error** | Unhandled review queue, breached SLA, lost mapping | Operational drift | Escalate, restore record, and reconcile |
| **Accessibility barrier** | Device lacks camera, physical constraints, unable to visit site | Channel mismatch | Equivalent support method maintaining verification rigor |
| **Cancelled / expired request** | User did not finish before deadline | Session ended without verdict | Allow re-initiation per policy, preserve required audit |

"Data not found" and "data explicitly false" **differ**. For example, if the HR source times out, we cannot conclude the requester is not an employee. When fraud is suspected, user-facing explanations must not reveal exploitable anti-fraud signals.

### 3.1. Failing Evidence Criteria vs. Genuine Risk

A low-quality document scan proves only that the system **could not read it**, not that the document is fake. Name spelling differences can stem from typos or transliteration. An inconclusive biometric check also does not prove spoofing; lighting, cameras, accessibility, and algorithmic accuracy all influence it.

Therefore, record **specific reason codes** and maintain appropriate review/appeal mechanisms. Never turn a single risk score into an absolute verdict on a human being.

## 4. State Model: Separating Pending, Recoverable Errors, and Rejections

To keep workflows observable, state models should separate the **proofing session** from the **identity/account**. A failed proofing attempt does not automatically mean the entire identity is deleted or the person loses all prior valid access.

Example internal states:

| State | Meaning | Access Impact |
|---|---|---|
| `NOT_STARTED` | Request exists but verification not started | Cannot use this request to grant access |
| `IN_PROGRESS` | Collecting or inspecting evidence | Target trust level not yet confirmed |
| `ACTION_REQUIRED` | Requester must supplement or fix data | Keep waiting, provide specific guidance |
| `RETRYABLE_ERROR` | Temporary technical issue or recoverable input error | Await retry per policy |
| `MANUAL_REVIEW` | Reviewer needed to adjudicate evidence or exceptions | Do not auto-conclude success |
| `VERIFIED` | Meets active proofing criteria | May proceed to policy-permitted IAM steps |
| `REJECTED` | Evidence fails requirements after valid evaluation | Do not grant access from this proofing; support policy-based review/appeal |
| `EXPIRED` | Session timed out; needs restart or review | Do not reuse incomplete outcomes |
| `CANCELLED` | Request cancelled | Stop workflow, retain required audit trail |

These state names are **reference design**, not mandatory values across SCIM, IdP, or identity verification standards.

```mermaid
stateDiagram-v2
    [*] --> NOT_STARTED
    NOT_STARTED --> IN_PROGRESS: Start proofing
    IN_PROGRESS --> VERIFIED: Passes policy
    IN_PROGRESS --> ACTION_REQUIRED: Missing/poor evidence
    IN_PROGRESS --> RETRYABLE_ERROR: Temporary error
    IN_PROGRESS --> MANUAL_REVIEW: Needs evaluation
    ACTION_REQUIRED --> IN_PROGRESS: Valid supplement
    RETRYABLE_ERROR --> IN_PROGRESS: Safe retry
    MANUAL_REVIEW --> VERIFIED: Justified reviewer approval
    MANUAL_REVIEW --> REJECTED: Insufficient basis
    IN_PROGRESS --> REJECTED: Valid policy decision
    ACTION_REQUIRED --> EXPIRED: Timed out
    RETRYABLE_ERROR --> EXPIRED: Limit reached
    IN_PROGRESS --> CANCELLED: Cancelled
    REJECTED --> MANUAL_REVIEW: Appeal accepted
    VERIFIED --> [*]
    REJECTED --> [*]
    EXPIRED --> [*]
    CANCELLED --> [*]
```

In real models, if a `REJECTED` request is appealed, a **new appeal session** linked to the old one can be opened rather than mutating stored terminal states. Preserving history and decision-makers is key for accountability.

### 4.1. Never Lump Every Failure Into "Permanent Deny"

Distinguish:

- **Attempt failure:** a single photo capture or API call fails.
- **Session failure:** proofing session expires, exhausts retries, or cannot finish.
- **Decision failure/rejection:** after evaluation, required trust level remains unmet.
- **System incident:** vendor/connector outage blocks reaching a decision.

This distinction matters operationally: retries suit network glitches, whereas rejected or high-risk decisions must never loop endlessly automatically.

## 5. Decision Gates: Fail Closed Yet Keep Support Paths

**Fail closed** in proofing means when evidence falls short, the system **does not emit a "verified" outcome or grant access relying on it**. It does not require locking every system or deleting existing identities immediately.

Joiner example:

```mermaid
flowchart TD
    A["Request from HR / authoritative source"]
    B["Collect evidence and proof"]
    C{"Reached target proofing level?"}
    D["Record VERIFIED + minimal evidence"]
    E["Proceed to account creation / policy access"]
    F{"Recoverable error?"}
    G["ACTION_REQUIRED / bounded retry"]
    H["Manual review / alternative method"]
    I["REJECTED or EXPIRED"]
    J["Keep proofing-dependent access blocked"]
    A --> B
    B --> C
    C -->|"Met"| D
    D --> E
    C -->|"Not met"| F
    F -->|"Yes"| G
    G --> B
    F -->|"Unclear / risk"| H
    H -->|"Sufficient basis"| D
    H -->|"Insufficient"| I
    I --> J
```

For active employees needing **re-proofing** due to sensitive changes, systems must predefine **whether existing rights remain usable**. A failed supplemental proofing should not strip all valid ongoing permissions unless risk assessment or policy demands suspension. Restrict only the pending operation, require step-up, or hold the permission change.

### 5.1. Handling HR Source vs. Evidence Mismatches

Suppose HR lists `personId=P-8401`, name "Nguyễn Văn Bình", while submitted documents show a legally changed name. IAM must not change the person ID itself or let the recipient edit authoritative IdP fields to "force a match".

Recommended flow:

1. Halt provisioning of permissions dependent on verification.
2. Log the **mismatching attribute category** and sources, avoiding spreading photos/evidence.
3. Route a request to the HR data owner or authorized reviewer.
4. Check legal-change evidence, reconcile the HR record, and verify the person–identity link.
5. Update only the proper authoritative data owner; resync and re-evaluate proofing per policy.
6. Confirm no second account was created or someone else's old account misbound.

**Never auto-merge identities based on matching email, full name, or phone number.**

## 6. Retry Policies by Error Category

Retries help with recoverable failures yet must avoid weakening anti-fraud controls or leaking sensitive data.

| Scenario | Auto-Retry Appropriate? | Controls |
|---|---|---|
| Vendor API temporary timeout | Yes, per policy | Exponential backoff, attempt cap, idempotency key, circuit breaker |
| Device upload failed due to network drop | Let user resubmit | Validate session and upload origin, limit size/duration |
| Blurry or obscured photo | Allow recapture | Quality guidance, attempt cap, offer alternative method |
| Expired document | Do not retry same evidence | Request another valid evidence type |
| HR data mismatch | Do not mutate data and retry | Verify source, reviewer, or record-correction flow |
| Forgery signals / severe risk | Do not auto-retry indefinitely | Escalate to authorized risk checks, restrict public details |
| Reviewer requests supplements | Allow targeted submission | Track request ID, evidence version, response deadline |
| Vendor proved criteria unmet | Depends on cause and policy | Consider appeal rights, equivalent alternative method |

### 6.1. Retries Must Be Idempotent

If a vendor call times out, never assume the vendor **did not process it**. Spawning fresh requests repeatedly creates duplicate proofing sessions, double billing, and conflicting results.

Attach keys such as:

- `proofingCaseId`: logical case record.
- `attemptId`: specific verification attempt.
- `providerRequestId`: vendor-supplied ID if available.
- `idempotencyKey`: key ensuring repeated calls avoid unintended side effects when vendor supports it.
- `sourceEventId`: link to originating HR/IAM event.

Before retrying, query the status of the prior request via correlation IDs. Workflows must tolerate delayed callbacks and never let an **old outcome** overwrite a newer session's approval or rejection.

### 6.2. Retry Limits and Abuse Mitigation

Cap attempts per session, account, or legitimate signal mix; alert on anomalous volumes; re-authenticate permission to initiate proofing if needed. Never expose fraud-detection thresholds to end users.

However, overly rigid caps lock out users with poor cameras or weak connections. Provide **alternative verification channels of equivalent trustworthiness**, such as trained staff assistance, intake counters, or other policy-accepted evidence methods.

## 7. Manual Review: Controlled Human Verification

Algorithms cannot solve everything. **Manual review** lets reviewers assess supplemental evidence and legitimate contexts, yet is never a "skip proofing" button.

### 7.1. Escalation Criteria

Route to review when:

- Authoritative HR data conflicts or requires correction.
- Name, document, or birth-date differences have plausible legal explanations.
- Automated results remain inconclusive after compliant attempts.
- Users require accessibility accommodations.
- Risk signals require deeper inspection by authorized specialists.
- A user appeals a rejection decision.

### 7.2. Reviewer Roles and Separation of Privileges

One reviewer must not freely edit identities, approve evidence, and grant all app permissions. Depending on risk, require **independent checkers and approvers** or dual-control for sensitive decisions.

| Role | Permitted Capabilities | Boundaries |
|---|---|---|
| Support agent | Intake requests, guide supplements, open tickets | Cannot mark VERIFIED or view all sensitive payloads |
| Proofing reviewer | Inspect needed evidence, evaluate per checklist | Cannot create privileged accounts or override policy |
| Risk/security specialist | Investigate risk, view authorized advanced signals | Restrict leaking data and fraud rules |
| HR data owner | Edit HR records within HR scope | Cannot alter proofing verdicts without evidence |
| Approver | Approve decisions within authority limits | Decisions require rationale and audit trails |
| IAM automation | Execute upon valid decisions | Must verify current state before provisioning |

### 7.3. Reviewer Checklist

A quality manual decision should document:

1. Did this case genuinely originate from an authoritative request/event?
2. Which evidence types were submitted; are any expired or altered?
3. Which attributes mismatched; is there a verified legal reason?
4. Is there suspected duplicate identity/account or impersonation of someone else's record?
5. Were policy-permitted alternative methods applied?
6. Does post-review confidence satisfy the **required level of the target task**?
7. Who made the decision, and under which rule/policy version?
8. Is the verdict VERIFIED, more info needed, rejected, or escalated?

**Reviewers must never flip a `proofingStatus = VERIFIED` variable just to "unblock" an app** without proper evidence and approval steps.

## 8. Appeals, Support, and Accessibility Mechanisms

Rejecting proofing can block onboarding, data access, or fulfilling obligations. Workflows need ways for requesters to understand **next steps** while protecting anti-fraud mechanisms.

An appeal channel can include:

- Case ID and current status.
- Appropriate explanatory reason, e.g., "info does not match HR record" or "evidence does not meet requirements".
- List of valid supplemental options or support channels.
- Response SLA and how to request re-evaluation.
- Data management, privacy, and complaint policies.
- For suspected fraud: safe-level notice without leaking detection indicators/rules or someone else's details.

Never force users to retry a biometric method repeatedly when infeasible. Provide in-person checks or suitable alternative evidence while maintaining required trust levels.

### 8.1. Distinguishing Appeal Rights From Access Rights

Having an appeal channel **does not mean granting immediate access**. While pending, IAM maintains restrictions on proofing-dependent rights. If an active user is re-proofing for a sensitive transaction, block only that transaction rather than disabling the entire account, if policy and risk permit.

### 8.2. Avoiding Bias and False Rejections

Automated techniques may exhibit varying error rates across lighting, devices, documents, and user populations. Measure **false rejection** rates, track feasibility of alternatives, and audit manual decision quality. Never infer fraudulent intent merely from low automated confidence.

## 9. Integrating Proofing Failures Into the Joiner–Mover–Leaver Lifecycle

### 9.1. Joiner: Unverified Means No Sensitive Access

A Joiner flow may receive HR-approved data before proving the account recipient is the hired person. Manage separately:

- **HR record:** employment relationship status and start date.
- **Identity record:** managed subject, correlation, and trust level.
- **Proofing case:** verification outcome/conditions.
- **Account provisioning:** created, unactivated, or pending verification.
- **Access entitlements:** baseline and sensitive permissions per policy.

Some systems permit **pre-provisioning** accounts before start dates for infrastructure readiness. While proofing remains unmet, ensure the account cannot access excess rights. Separate "creating the account object" from "enabling login/granting access".

### 9.2. Mover: Role Changes Do Not Always Require Full Re-Proofing

Routine transfers may only update HR sources and RBAC/ABAC permissions. Yet if Mover brings exceptionally sensitive rights or raises correlation doubts, policy may require supplemental checks.

If re-proofing fails:

1. Do not grant new access demanding higher trust.
2. Retain or adjust old permissions per Mover policy and effective timestamps; never accumulate indefinitely.
3. Raise `ACTION_REQUIRED` or `MANUAL_REVIEW`, clearly logging blocked actions.
4. Review cases showing account-takeover signs for dedicated suspension under security policy.
5. Once resolved, apply exact target entitlements and read back actual app state.

### 9.3. Leaver: Never Let Proofing Failures Delay Revocation

**Leaver is triggered by authoritative termination status and revocation policy, regardless of whether proofing finished.** Once HR confirms departure, IAM must revoke accounts/rights, tokens, and related sessions on schedule.

For example, an identity with incomplete proofing that holds a pre-provisioned account: on Leaver, disable/delete the account per policy rather than letting a stuck proofing case turn it into an orphan account.

Similarly, if a departed user becomes unreachable, never cite "unable to contact for proofing" to delay deprovisioning.

### 9.4. Contractors and Service Accounts

Contractors may use verification sources or sponsors distinct from regular HR; define authorized verifiers, contracts, durations, and corresponding assurance levels. Avoid demanding rigid document/channel paths unnecessarily if policy permits equivalent evidence.

**Workload identities/service accounts** attest differently from humans: owner, runtime resources, certificates, federation, workload attestation. A failed proofing check on a service account's human manager **does not mean the service account was spoofed**, though it may prompt reviewing admin access and transferring ownership. Never use personal ID documents for runtime workload proofing.

## 10. Roles of IdP, SSO, SCIM, RBAC, and ABAC When Proofing Fails

| Component | Role | Behavior to Enforce When Proofing Unmet |
|---|---|---|
| **HRIS / identity source** | Supplies authoritative records and HR events | Fix data via proper owner; block client self-overwrites |
| **IAM / Identity registry** | Manages identity, proofing state, evidence, and policies | Never flip to VERIFIED without a valid decision |
| **IGA / Access governance** | Requests/approves access and runs reviews | Hold sensitive access requests awaiting proofing; audit approvals |
| **IdP** | Login and issuing tokens/claims | Issue credentials/tokens only as permitted by state and policy |
| **SSO** | Federated login | Never treat successful SSO login as proof of successful initial proofing |
| **SCIM / provisioning connector** | Creates/updates/disables target accounts or groups | Ensure activation/access reflects state; verify readback |
| **RBAC** | Role-based decisions | Do not assign gated roles while profile fails requirements |
| **ABAC** | Attribute- and context-based decisions | Trust proofing claims/attributes only from reliable sources and timestamps |
| **Audit / Security monitoring** | Tracks changes, investigates, and reconciles | Log causes and verdicts without exposing sensitive evidence |

**SSO and SCIM do not perform identity proofing for IAM by default.** SCIM merely manages identity resources in target systems; it does not prove someone holds the identity they claim.

### 10.1. Separating Proofing Trust From Account Permissions

Illustrative internal JSON structure:

```json
{
  "identityId": "IDN-6025",
  "personSource": {
    "system": "HRIS",
    "personId": "P-9041"
  },
  "proofing": {
    "caseId": "PF-2026-0182",
    "status": "MANUAL_REVIEW",
    "requiredAssurance": "ORG_LEVEL_2",
    "achievedAssurance": null,
    "policyVersion": "proof-v5"
  },
  "account": {
    "idpAccountId": "ACC-1602",
    "provisioningState": "PREPROVISIONED",
    "loginEnabled": false
  },
  "entitlements": {
    "requested": ["finance-basic"],
    "active": []
  }
}
```

This schema and assurance values are **example-defined**, not a default mapping to an external standard's IAL. Distinguish `requiredAssurance` from `achievedAssurance`, avoiding equating document counts to achieved assurance.

### 10.2. Policy Checks at Grant and Access Time

An engine can enforce policies along these lines:

```text
function mayGrantAccess(identity, requestedRole):
    if identity.lifecycleState != ACTIVE:
        return DENY

    if requestedRole.requiresProofing:
        if identity.proofing.status != VERIFIED:
            return HOLD_FOR_PROOFING
        if not meetsAssuranceRequirement(identity, requestedRole):
            return HOLD_FOR_ADDITIONAL_VERIFICATION

    if violatesSoD(identity, requestedRole):
        return DENY_PENDING_GOVERNANCE

    if not approvalsSatisfied(identity, requestedRole):
        return HOLD_FOR_APPROVAL

    return ELIGIBLE_FOR_PROVISIONING
```

This pseudocode does not replace authorization at target apps. In apps with long-lived tokens or cached claims, ensure **proofing/risk status updates propagate promptly**, e.g., shorter token lifetimes, session revocation where supported, or per-request policy checks for high-risk actions.

## 11. Architecture Design for Failure Handling

A typical flow:

```mermaid
sequenceDiagram
    actor U as Requester
    participant IAM as IAM / Proofing Orchestrator
    participant V as Proofing Provider
    participant H as HR / Data Source
    participant R as Reviewer / Risk
    participant P as IdP / Provisioning
    participant A as Audit / Monitoring

    U->>IAM: Start session with caseId
    IAM->>H: Cross-check personId and authoritative info
    H-->>IAM: Info + source + version
    IAM->>V: Create attempt with correlation/idempotency
    V-->>IAM: Error / insufficient / risk signal result
    IAM->>IAM: Classify cause, retry/review policy
    alt Recoverable error
        IAM-->>U: Safe supplement guidance
        U->>IAM: Resubmit per policy
    else Needs evaluation
        IAM->>R: Route case and access-restricted evidence
        R-->>IAM: Decision, reason, approver
    end
    IAM->>A: Log events, decision, and state
    alt VERIFIED per policy
        IAM->>P: Allow proceeding with appropriate account/access
        P-->>IAM: Execution status
    else Not VERIFIED
        IAM->>P: Hold proofing-dependent activation/access
    end
    IAM->>A: Readback / reconciliation of outcome
```

Systems may run some branches in parallel, yet aggregate outcomes must tie to clear **case and policy versions**. Vendor callbacks arriving after a session was cancelled or closed must be logged for investigation without reopening access.

### 11.1. Minimal Data for a Proofing Case

Illustrative JSON example:

```json
{
  "caseId": "PF-2026-0182",
  "identityId": "IDN-6025",
  "sourceSystem": "HRIS",
  "sourcePersonId": "P-9041",
  "purpose": "JOINER_ACCOUNT_ACTIVATION",
  "status": "ACTION_REQUIRED",
  "reasonCategory": "EVIDENCE_QUALITY",
  "reasonCode": "IMAGE_NOT_READABLE",
  "attemptCount": 2,
  "policyVersion": "proof-v5",
  "createdAt": "2026-11-23T01:00:00Z",
  "expiresAt": "2026-11-30T01:00:00Z",
  "providerCorrelationId": "external-request-812",
  "evidenceReference": "restricted-evidence-ref",
  "decision": null
}
```

Never place ID images, ID numbers, facial scans, passwords, or access tokens inside standard audit JSON. `evidenceReference` should point to separate storage with access controls, encryption, and retention policies, never a public URL.

### 11.2. Idempotent Processing Flow

```text
onProofingResult(event):
    case = loadCaseByCorrelation(event.caseId)

    if case == null:
        recordOrphanCallback(event.metadata)
        alertInvestigation()
        return

    if event.attemptId != case.currentAttemptId:
        recordLateResultWithoutChangingDecision(event)
        return

    if case.status in [CANCELLED, EXPIRED, VERIFIED]:
        recordResultForAuditOnly(event)
        return

    outcome = evaluateAgainstPolicy(event, case.policyVersion)

    if outcome == VERIFIED:
        commitDecisionWithProof(case)
        publishProofingVerifiedEvent(case.id, case.identityId)
    else if outcome == RETRYABLE_ERROR:
        scheduleBoundedRetryOrRequestNewEvidence(case)
    else if outcome == REQUIRES_REVIEW:
        assignAuthorizedReviewer(case)
    else:
        recordRejectedOrActionRequired(case)

    auditStateTransition(case)
```

This is conceptual pseudocode: real applications need transactions, version comparisons/optimistic locking, callback authentication, and event producer authorization. Crucially, **never trust a VERIFIED event merely because its payload says "verified"**; authenticate the sender and verify linkage to an active session.

## 12. Information Security and Privacy in Failure Handling

Proofing may handle ID documents, photos, biometrics, addresses, or HR details. Risk lies not only in misprovisioning accounts but also in **exposing sensitive data** in logs, tickets, and support emails.

Principles:

- **Data minimization:** request only information genuinely required for the specific trust level and purpose.
- **Purpose limitation:** do not use proofing records for unrelated purposes outside permitted scope.
- **Access control:** only accountable reviewers/staff may view evidence; enforce per-case permissions.
- **Encryption & secrets hygiene:** encrypt in transit and at rest, manage keys, keep raw data out of logs.
- **Retention & deletion:** set retention/destruction periods per policy and applicable laws; summary audit outcomes may remain after raw evidence expires.
- **Audit reviewer access:** log who opened evidence, when, what verdict they reached, and whether data was exported.
- **Notification:** state status and next steps clearly without leaking full ID numbers or fraud rules.
- **Incident response:** upon evidence exposure or identity takeover, execute organizational security and privacy response workflows.

### 12.1. External Error Codes vs. Internal Reason Codes

Separate:

| Category | Example | Purpose |
|---|---|---|
| `publicMessage` | "Unable to complete verification. Please supply different evidence or contact support." | Guide requester |
| `publicReasonCategory` | `DOCUMENT_UNREADABLE` | Explain enough to fix non-sensitive issues |
| `internalReasonCode` | `PROVIDER_FACE_COMPARISON_INCONCLUSIVE` | Orchestrate workflow and investigate |
| `riskSignalReference` | Controlled signal reference | Prevent disclosing fraud-detection methods |
| `correlationId` | `PF-2026-0182` | Help trace cases without personal info |

Do not let users probe fraud rules across repeated tries via shifting error messages. Yet also avoid generic "failed" messages for every evidence-quality issue, as users need actionable remediation steps.

## 13. Operational Observability and Quality Metrics

A proofing system may operate cleanly technically yet produce high false-rejection rates or prolonged review backlogs. Monitor **security, completion capability, and user experience** together.

| Metric | Meaning and Interpretation |
|---|---|
| **Completion rate** | Rate of profiles reaching verified outcomes within defined scope and timeframe |
| **First-attempt pass rate** | Pass rate on initial attempt; does not equal overall quality if users drop off |
| **Retry rate** | Frequency of retries broken down by reason category |
| **Inconclusive/technical error rate** | Rate of inconclusive outcomes and system failures |
| **Manual review volume** | Volume and causes of cases requiring human review |
| **Review latency/SLA** | Wait time for review compared to operational targets |
| **False rejection indicators** | Rate of initially failing cases later validly verified through subsequent channels |
| **Appeal overturn rate** | Rate of decisions reversed after evidence-backed appeals |
| **Orphan/pending case age** | Ownerless or overdue processing cases |
| **Unauthorized activation count** | Accounts/permissions activated out of alignment with proofing status/level |
| **Evidence retention exceptions** | Records holding evidence past retention or accessed beyond privilege |

Define each metric's **denominator, user scope, proofing channel, timeframe, and request type**. Low completion on camera channels may indicate device or accessibility issues, not user fraud.

### 13.1. Alerts and Reconciliation

Alert when:

- Proofing provider timeout rates spike abnormally.
- `MANUAL_REVIEW` cases exceed SLA.
- Callbacks arrive after case closure and alter decisions.
- IdP accounts show `loginEnabled=true` while mandatory proofing is not VERIFIED.
- Sensitive rights are granted without finding a valid proofing decision.
- Reviewers self-approve cases with conflicting privileges.
- HR sources change JML statuses while proofing workflows fail to ingest or act.
- Sensitive evidence is accessed beyond role bounds or retained past expiration.

Reconciliation must compare **desired state** against **actual state** in the IdP, applications, and connectors—not merely inspect workflow status.

## 14. Practical Scenario: New Employee Fails Proofing

**Context:** Employee Lan is hired by HR into Finance, starting Monday. The system auto-creates a pending identity and IdP account. During remote proofing, Lan's document photo is blurry twice. Then the verification provider times out. Support considers immediately enabling the account and adding the `finance-reviewer` group so Lan can start work on time.

**Analysis Questions:**

1. Are the three outcomes "blurry photo", "timeout", and "cannot start work yet" equivalent to an identity rejection?
2. Should `finance-reviewer` be granted before verification finishes simply because HR created the record?
3. How should retry, manual review, and support for Lan be handled?
4. If the vendor delivers an old result after the case closes, what must the system do?
5. What must IAM verify before reporting onboarding complete?

**Solution Approach:**

**Step 1 – Classify causes.** Blurry photo is a recoverable evidence-quality error; timeout is an inconclusive technical error. Do not label Lan fraudulent.

**Step 2 – Hold access gates.** The identity/IdP account may remain staged if policy permits, yet do not activate proofing-dependent access. In particular, `finance-reviewer` may be a sensitive permission needing role attestation and separate approval.

**Step 3 – Provide continuation paths.** Let Lan resubmit photos with clear guidance within reasonable limits, retry the provider using idempotency/correlation, or use a policy-accepted support channel.

**Step 4 – Verify authoritative data.** Cross-check `personId`, start date, and HR details without altering data to force proofing through.

**Step 5 – Handle late callbacks.** Check `caseId`, `attemptId`, and decision version. A callback from an old attempt must be audited yet never flip terminal states or grant permissions.

**Step 6 – Verify outcomes.** Once proofing passes, run access approvals, apply roles, and read back account/entitlement state in target systems. If any step lags, keep tracking and alerting.

### 14.1. Another Scenario: Re-Proofing on Mover

Employee Minh transfers from operations to financial administration. Policy requires supplemental evidence to grant `payment-admin`. Minh already holds a normal account and valid read permissions; re-proofing fails because an ID card reflects a recent name change.

The proper handling is keeping the `payment-admin` request pending, routing name-change verification through the HR owner/reviewer, handling legacy permissions per Mover plan, and checking SoD. Never auto-grant `payment-admin`, nor wipe Minh's existing account unless risk policy requires it.

## 15. Self-Check Exercises

Determine **True/False** and briefly explain:

1. "A single blurry document scan proves the requester is forging identity."
2. "A vendor timeout is inconclusive; the system needs safe retry/correlation handling."
3. "Once an account is created in the IdP, identity proofing succeeded by default."
4. "A manual reviewer can bypass all evidence as long as there is a ticket from a manager."
5. "A proofing failure at Joiner can block access activation while keeping the staged account per policy."
6. "When Leaver is confirmed by an authoritative source, a stuck proofing workflow must not slow down access revocation."
7. "During an appeal, all proofing-dependent permissions must be temporarily granted for user experience."
8. "A proofing provider returning VERIFIED on an older attempt can immediately override a newer case verdict."
9. "If automated evidence is inconclusive, an alternative verification channel of equivalent assurance may be used."
10. "Systems must reconcile actual accounts and permissions in IdP/apps after a proofing decision."

**Answers:** 1 False; 2 True; 3 False; 4 False; 5 True; 6 True; 7 False; 8 False; 9 True; 10 True.

Key explanation: **proofing is only an input regarding trust level**, whereas account activation and access provisioning must additionally verify lifecycle state, policy, approvals, SoD, and target-system execution outcomes.

## 16. Principles to Remember

- **Never conflate technical errors, missing evidence, and fraud.** Accurate classification keeps workflows fair and safe.
- **Fail closed for proofing-dependent access:** until VERIFIED at the required level, keep those permissions disabled.
- **Bounded, idempotent retries; authorized, evidenced manual reviews.** Never use a "skip verification" button for exceptions.
- **Give legitimate users remediation and appeal paths**, including options when digital methods are infeasible.
- **Preserve JML consistency:** Joiner awaits verification, Mover withholds new access prematurely, Leaver revokes promptly on schedule.
- **IdP, SSO, SCIM, and RBAC/ABAC are distinct links.** Account creation or SSO success does not confirm identity was fully proofed.
- **Protect evidence and audit deliberately**, reconciling drift between workflow state and actual accounts/permissions, especially after errors or delayed callbacks.

Handling identity proofing failures is part of trustworthy identity lifecycle governance. Good design prevents granting wrong permissions to unsubstantiated identities while offering recovery, accountability, and reconciliation to curb orphan accounts and residual access in IAM.
