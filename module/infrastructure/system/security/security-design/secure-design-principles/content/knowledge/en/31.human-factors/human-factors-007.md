# Avoiding Workflows Easy to Bypass Controls

## Learning Objectives

After this lesson, you can:

1. Explain why **workflow design and human factors** are part of secure design, rather than merely UX or user-training concerns.
2. Distinguish **security control**, true **enforcement point**, UI prompts, preconditions, valid exceptions, and **bypass** paths.
3. Diagram workflows with trust boundaries and analyze all entry points (web, mobile, API, CLI, batch, queue, admin console, automation, import/export, callback) to prove a sensitive operation cannot take another path to skip controls.
4. Identify why humans construct **shadow workflows**: overly burdensome security, confusing messages, slow approvals, MFA fatigue, misconfigured permissions, tools that do not fit real tasks, and emergencies lacking controlled paths.
5. Design controls that are **secure by default, timely, understandable, risk-proportional, and recoverable**, combining least privilege, separation of duties, defense in depth, and fail-secure behavior.
6. Build **exception/break-glass/JIT access** with conditions, expirations, owners, approvals, and audits instead of a permanent `skipSecurity=true` flag.
7. Detect and fix defects such as hiding buttons only in UI, checking permissions at start but skipping at commit, trusting client flags, jumping from a wizard to API/queue to evade policy, retries creating new side effects, bypassing on dependency outages, or uncontrolled policy changes.
8. Place controls at **true enforcement boundaries**, standardize states/error messages, test negative paths/concurrency/expiry, and measure both bypasses and user impact.

## 1. Scenario: Secure Form, Insecure Backend API

A SaaS platform allows employees to export customer data. On the web, the workflow is designed as:

```text
Open Export page
  → authenticate user
  → select tenant/dataset
  → check export-bulk permission
  → display data classification
  → require manager approval
  → verify MFA
  → create export job
  → log audit, issue expiring download link
```

On screen, this flow looks secure. Yet the internal API accepts:

```http
POST /internal/export/jobs HTTP/1.1
Authorization: Bearer <VALID_EMPLOYEE_TOKEN>
Content-Type: application/json

{
  "tenantId": "tenant-A",
  "datasetId": "customers",
  "approved": true,
  "mfaPassed": true,
  "destination": "object-storage"
}
```

If the backend **trusts `approved` and `mfaPassed` from the client**, a user can call the API directly, run a CLI script, or modify the request in developer tools to skip the approval screen. If a worker consumes an `export.approved` event and runs immediately without verifying the source and grant, “forcing through the wizard” exists only in the UI.

Consider another scenario: a legitimate user needs an urgent report export, but approvals consistently take days, so they screenshot every page, use a shared account, or ask an administrator to disable the policy. **A technically sound control that creates excessive obstruction can drive riskier workarounds.**

> **Core Principle:** Design a path to accomplish the work that is **both secure and sufficiently usable**, and place enforcement where **side effects are actually accepted**, not merely where users see notices or buttons.

## 2. Controls, Workflows, and Bypasses: Getting the Concepts Right

### 2.1. What Is a Security Control?

A **security control** is a concrete rule and mechanism that reduces risk, such as:

- **Authentication** verifying the principal.
- **Authorization** verifying which actions a principal may perform on which resources.
- **Step-up MFA** raising assurance for high-risk actions.
- **Approval and separation of duties** preventing one person from requesting, approving, and executing a sensitive action when policy forbids it.
- **Data classification/DLP** checking content and destination against policy.
- **Quotas, rate limits, and resource budgets** curbing processing abuse.
- **Auditing** supporting accountability and anomaly detection.
- **Encryption, safe defaults, and bounded credentials** protecting data, permissions, and lifetimes.

### 2.2. Controls Must Have Enforcement Mechanisms

| Component | Example | Sufficient to Block Bypass? |
| --- | --- | --- |
| **UI guidance** | Display “Approval required” | No |
| **Disabled button** | Hide `Export` button for viewer | No, if the API remains callable |
| **Client-side validation** | React checks `approved===true` | No, clients can be altered |
| **Gateway policy** | Verify token and API function | Necessary, but insufficient for resources, jobs, and internal paths |
| **Service-side PEP** | Export Service checks permission, grant, tenant, approval on job creation | Can enforce conditions at intake |
| **Worker-side PEP** | Worker verifies grant/expiry/resource at execution | Blocks queue bypass and expired rights |
| **Resource constraint** | DB/object service rejects out-of-scope reads | Defense in depth at the data boundary |
| **Audit log** | Records who requested and outcome | Detective/forensic; **does not block** if code still permits effect |

A **Policy Enforcement Point (PEP)** is where a mechanism **actually blocks or permits** execution. A warning works only when the work is forced through that checkpoint.

### 2.3. Bypass vs. Valid Exception

- **Bypass**: executing a task along a path where a mandatory control is never checked or is disabled outside policy.
- **Valid exception**: a formal policy mechanism permitting alternative handling **with explicit authority, scope, justification, duration, accountability, and audit**.
- **Break-glass**: a bounded emergency path preserving safety/operations when routine workflows cannot fit, under strict controls and post-hoc review.
- **Fallback**: predefined behavior when a service/vendor fails; never automatically equates to dropping controls.
- **Shadow workflow**: a method employees build themselves to finish work outside approved flows, often because the main flow is too hard to use or fails to meet real needs.

Simply adding `emergency=true` to a request does not create a valid exception. Exceptions must be issued and bounded by a **verified authority**.

### 2.4. “Cannot Be Bypassed” Is a Scoped Claim

No UI or system is invulnerable to an adversary who controls **every administrator, KMS, host, and data store**. When designing, explicitly state:

1. Which actors/workloads in the threat model may attempt bypass?
2. Which paths must pass through the PEP?
3. Which business/security invariants must hold?
4. Through which workflow can administrators/break-glass alter policy?
5. Which actions can we **prevent** vs. only **detect/respond to**?

## 3. Human Factors: Why Do Users Seek Workarounds?

### 3.1. Useful Friction vs. Pointless Friction

**Friction** is sometimes necessary: e.g., requiring independent approval before deleting 10,000 records. However, if a system demands MFA every time a normal document is opened, shows vague errors, or has unpredictable approval wait times, users look for ways around it.

| Friction | Meaning | Better Design |
| --- | --- | --- |
| Overly frequent MFA | Users tap approve reflexively | Action/risk-based step-up, bounded sessions, clear reauth semantics |
| Approvals without SLA | Users borrow an admin’s account | Queues/owners/deadlines, audited escalation |
| Permission denied with no way forward | Users ask for “super-admin” | Safe reason + scoped access request for exact resource/action |
| Too many manual export steps | Employees copy manually or share personal spreadsheets | Approved export workflow with scope/output guardrails |
| No emergency mode | Incident team disables policy directly | Break-glass with JIT/TTL/approval/tracing |
| Unexpected policy changes | Users reuse old tokens or try alternate APIs | Change notifications and support channels |
| Admin panels with identical buttons | Wrong resource or tenant selected | Clear context, previews, impact-scaled confirmation |
| Too many alerts | Alert fatigue, real signals ignored | Prioritize, consolidate, cut noise, measure effectiveness |

**Reducing friction** does not mean dropping authentication or approvals. The goal is **putting the right control at the right moment**, offering a legitimate path more convenient than workarounds, and improving the system whenever bypasses surface.

### 3.2. Separating Human Causes from System Causes

An employee sharing an account may violate policy. Yet a thorough root-cause analysis also asks:

- Why were they not granted a minimal role sufficient for their work?
- Is onboarding/access requesting clear and timely?
- Is delegated access available instead of shared accounts?
- Do MFA sessions or VPNs fail repeatedly?
- Is there a safe way to share work outputs with those who need them?
- Are people who report difficulties penalized, causing them to hide workarounds?

Investigating system causes **does not absolve individual accountability**, yet avoids fixes that merely add training while leaving architectural flaws intact.

### 3.3. Human Factors Also Affect Administrators and Developers

Developers may skip policy middleware to “test quickly”, admins grant overly broad roles to clear tickets, SREs turn off logging to resolve outages, and security reviewers inspect UI screenshots without checking APIs. Designs must curb opportunities for error through **safe APIs, defaults, templates, automated checks, and policy-as-code**.

### 3.4. Teaching “Do Not Bypass” Is Not Enough

Awareness training helps users understand why controls exist, but cannot replace **least-privilege IAM**, technical enforcement, usability testing, or valid exception paths. Conversely, an intuitive UI whose backend trusts `mfaPassed` can still be bypassed with an HTTP client.

## 4. Place Enforcement Where Side Effects Occur

### 4.1. Typical Flow

```mermaid
flowchart TD
    U["Employee / application"]
    UI["UI wizard<br/>guidance + contextual UX"]
    API["API / Use-case handler<br/>AuthN + AuthZ + admission"]
    APPROVAL["Approval service<br/>separate authority"]
    JOB[("Durable job / outbox")]
    WORKER["Worker<br/>grant validation + runtime PEP"]
    DATA[("Tenant data store<br/>scoped access")]
    DEST["Authorized export destination"]
    AUDIT[("Security audit + outcome")]

    U --> UI
    UI --> API
    U -. "Direct REST/CLI/GraphQL attempts" .-> API
    API --> APPROVAL
    APPROVAL --> API
    API -->|"Verified grant + job"| JOB
    JOB --> WORKER
    WORKER --> DATA
    WORKER --> DEST
    API -. "Decision/enforcement" .-> AUDIT
    WORKER -. "Execution/outcome" .-> AUDIT
```

**Security anchor:** Regardless of whether a request originates from the UI or CLI, the Export Service must check **server-side**. The worker then verifies **job identity, grant, and resource**; data services/storage permit only properly scoped workloads. Approvals come from an authority, never a client checkbox.

### 4.2. Checking Only at Wizard Start Is Insufficient

Suppose a user holds permission when opening a page, but the permission is revoked before they click “Confirm”. The UI session may still display the button. If the backend relies on cached client state, the operation executes improperly.

**Rule:** For sensitive operations, enforce at **commit or side-effect emission** according to approved semantics. If checked earlier, issue a grant bound to resource/action/TTL/version with proper invalidation/recheck mechanisms.

### 4.3. Boundary Checklist for an Operation

```text
Can execute(action, resource, context) =
    authenticated principal or trusted workload
AND function permission
AND tenant/resource authorization
AND required approval/step-up satisfied
AND current policy/resource state acceptable
AND valid input/target/destination
AND budget/anti-abuse constraints satisfied
AND event/receipt obligations satisfied as required
```

Never let callers self-declare the right-hand conditions and accept them just because the UI “pre-checked” them.

## 5. Threat Model for Bypass-Prone Workflows

### 5.1. Adversaries and Capabilities

1. **Authenticated yet under-privileged user** calling APIs directly.
2. **Tenant admin** trying to cross tenant boundaries or self-approve requests.
3. **Employee lacking viable options** using shared accounts or manual copying.
4. **Compromised client** sending `approved=true` or `priority=critical`.
5. **Compromised worker** using broad credentials to bypass API policies.
6. **Developer/CI account** disabling lint/security gates to deploy fast.
7. **SRE during outage** enabling allow-all/skip-approval indefinitely.
8. **Partner integration** calling legacy endpoints lacking a PEP.
9. **Attacker exploiting PDP/PIP failures** to trigger faulty fallbacks.
10. **Insider with policy/audit edit rights** trying to hide bypass paths.

### 5.2. Assets to Protect

- Per-tenant data, exports, secrets, and signed links.
- Admin privileges, role assignments, approvals, and audit evidence.
- Business invariants: balances, transaction states, delete/export caps.
- Availability: API/queue/worker/provider budgets.
- Real users’ rights executed **accurately within scope and never exceeded**.

### 5.3. Common Bypass Techniques

| Bypass | Example | Right Control in the Right Place |
| --- | --- | --- |
| UI-only hiding | Calling API via script | Server-side function/resource PEP |
| Trusting client flags | `mfaPassed=true` | Verified challenge/step-up record |
| Trusting tenant in path/body | Reading tenant B by ID | Authoritative resource lookup |
| Checkbox approval | Caller sends `approved=true` | Approval service, signed scoped reference |
| Legacy API version | `/v1/export` lacks authz | Shared domain enforcement or retire version |
| Queue bypass | Publishing `report.export.requested` directly | Authenticated producer + execution-time grant |
| Admin backdoor | `/maintenance/export-all` | JIT/SoD/TTL/independent audit |
| Fail-open | PDP timeout → allow | Explicit fail-secure policy |
| Stale cache | Revoked rights stay ALLOW | Version/TTL/revocation behavior |
| Approval replay | Reusing old approval for new job | Scope/bind intent, resource, TTL, nonce/usage policy |
| Cross-channel | Web needs MFA, CLI does not | Shared domain action policy |
| Copy/manual export | Screenshotting every page | Least-data disclosure + legitimate export path, monitoring |

### 5.4. Notes on Sequencing and Evidence

A multi-step workflow is **not inherently safer**. If there are 7 screens yet one endpoint skips step 5, security depends on the endpoint, not screen count.

The threat model must inspect **all ways to initiate, authorize, execute, complete, retry, cancel, and undo** an operation—including scheduled tasks, support tooling, and data migrations.

## 6. Safe Defaults and “Making the Right Path Easier Than the Wrong Path”

### 6.1. Defaults Must Be Both Safe and Meaningful

| UX/Workflow Field | Safe Default |
| --- | --- |
| Share document | Private; sharer explicitly selects recipients and TTL |
| Export dataset | Minimum fields, bounded date range, approved destination |
| Permission request | Specific action/resource scope, TTL, and justification |
| MFA step-up | Required per risk tier and freshness policy |
| API token | Minimum scopes, expiry, rotation, never sent via chat |
| Log visibility | Restricted readers, redact secrets |
| Admin action | Preview impact + protected commit + audit |
| Delete operation | Bounded scope, confirmation/approval when risky |

Never default to `ALL_TENANTS`, `ALL_FIELDS`, `NEVER_EXPIRES`, or `skipApproval=true` merely to cut user clicks.

### 6.2. Progressive Disclosure and Contextual Controls

For low-risk tasks, the UI needs minimal info. When a user selects `export-bulk`, reveal:

- Estimated data volume/classification.
- Who can access the output.
- Destination, link expiration, and purpose.
- Required approvals/MFA and who processes them.
- If unauthorized, **how to request properly scoped permissions**.

Avoid flooding every action with identical generic warnings; users habituate and ignore critical messages.

### 6.3. The “Secure Path” Must Complete the Job

If a workflow rejects an export as too large, offer controlled options: narrow the date range, pick less sensitive fields, queue with quotas, or request a limit-increase approval. Never return an unexplained `403` and expect users not to improvise workarounds.

### 6.4. Never Sacrifice Authorization for Experience

A smoother “request approval” screen does not allow the backend to accept a user-supplied `approvalId` and skip verifying actor, resource, and validity. **Human-centered design supports enforcement**; it never replaces enforcement.

## 7. Approval Workflows: Never Turn Approvals into Decoration

### 7.1. Approvals Have a Bounded Scope

A sensitive export request should bind **requester, action, tenant/resource, data classification, count/limits, destination, timestamp, and policy version**. The approver must hold authority for that exact operation type.

```json
{
  "approvalId": "approval-817",
  "requestId": "export-request-817",
  "requestedBy": "verified-user-17",
  "approvedBy": "verified-manager-25",
  "tenantId": "tenant-A",
  "action": "document.export-bulk",
  "resourceScope": {
    "projectId": "project-39",
    "classification": "internal",
    "maximumDocuments": 3000
  },
  "destinationId": "approved-tenant-A-archive",
  "status": "APPROVED",
  "issuedAt": "2026-12-03T04:00:00Z",
  "expiresAt": "2026-12-03T05:00:00Z",
  "policyVersion": "export-policy-12"
}
```

This is an **illustrative record**, not trusted proof when sent by a client. The backend must retrieve approvals from an authoritative service, validating issuer/decision, status, grant scope, actor, SoD, and expiry.

### 7.2. States to Distinguish

```mermaid
stateDiagram-v2
    [*] --> DRAFT
    DRAFT --> REQUESTED: submit
    REQUESTED --> APPROVED: authorized reviewer
    REQUESTED --> REJECTED: reviewer denies
    REQUESTED --> CANCELLED: requester cancels
    APPROVED --> CONSUMED: valid action committed
    APPROVED --> EXPIRED: TTL passes
    APPROVED --> REVOKED: administrator revokes
    REJECTED --> [*]
    CANCELLED --> [*]
    CONSUMED --> [*]
    EXPIRED --> [*]
    REVOKED --> [*]
```

In real products, state machines may include re-approval, partial execution, or multi-level approvals. **Every transition must be enforced server-side**, never trusting frontend state flags.

### 7.3. Approval Laundering and Payload Tampering

A user requests exporting 100 documents, gets manager approval, then edits the body to 10,000 documents before calling the API. If approval attaches only `approved=true`, the backend executes an operation outside approved intent.

Mitigations:

- Canonicalize commands under explicit versioning.
- Bind approvals to a **digest/scope of business intent** or essential attributes directly.
- If scope/cost/destination changes beyond bounds, require re-approval.
- Prevent “approve 100 files” from being reused across multiple exports if policy is single-use.
- Use conditional commits/idempotency when approvals carry single-use semantics.

### 7.4. Separation of Duties Is Not Just UI

If policy prohibits requesters from self-approving, verify **principal identity and trusted org relationships** inside the Approval Service rather than just hiding the requester’s name in a dropdown. Check API/CLI paths, role groups, and delegated admins; **two accounts controlled by one person** may still violate SoD under the threat model.

### 7.5. Approval Fatigue and Decision Design

Managers receiving 200 identical requests daily end up batch-approving blindly. Improvements:

1. Display **purpose, scope, risk, and variance from normal baselines**.
2. Eliminate pointless repetitive requests; consolidate work **without widening permission scope**.
3. Restrict bulk-approve to low-risk classes; require detailed inspection for sensitive actions.
4. Auto-reject or require correction on requests missing recipient, destination, or justification.
5. Enforce SLAs/escalation and backup coverage when approvers are away.
6. Monitor abnormally fast approvals, self-approvals, and overrides.

**Approval fatigue cannot be solved by eliminating all approvals** when real risk requires SoD. Design risk-based policies so low-risk cases process automatically *if pre-approved at policy level*.

## 8. MFA/Step-Up: Reducing Fatigue While Enforcing Where Needed

### 8.1. Authentication Differs from Authorization

MFA strengthens identity assurance but never grants permissions. A user who signs in with MFA properly may still lack `tenant.role.assign` or access to another tenant’s documents.

### 8.2. Step-Up Must Bind to Action and Freshness

A step-up grant can describe:

```text
subject: verified-user-17
audience: export-service-prod
purpose/action: document.export-bulk
resource/tenant: tenant-A/project-39
assurance: approved-step-up-method
issuedAt: ...
expiresAt: ...
sessionBinding: verified-session-reference
```

Never accept `mfaPassed=true` from a request body. The backend verifies assertions/records from the authentication authority for **method, freshness, principal, audience, action scope, and binding**.

### 8.3. MFA Fatigue and Preventing “Approve to Make It Stop”

Risks:

- Attackers spam push prompts until the victim clicks approve.
- Approval notifications omit **source, action, and timestamp**.
- Admins face re-auth prompts too frequently, learning mechanical confirmation habits.

Controls by risk tier:

- Prefer **phishing-resistant authentication** where appropriate, such as origin-bound standards.
- Clearly display request details and context; avoid ambiguous prompts.
- Rate-limit attempts and alert on repeated unsolicited prompts.
- Give step-up a reasonable lifetime rather than repeating needlessly inside the same authenticated session.
- Never reuse an old session’s authentication success to run an out-of-scope privileged action.

### 8.4. Error Messages That Help Users Do the Right Thing

Instead of “Security policy failed”, display:

> “You need to re-authenticate to export this dataset. This applies to project X and generates a time-bounded download.”

Messages must not reveal secret policy predicates or out-of-scope tenant data. Provide enough transparency for users to **complete work safely**, not internal PDP internals.

### 8.5. Accessibility and Fallback Methods

Someone unable to use the primary MFA method due to device or accessibility needs requires a **secure recovery path**: supplemental auth, authoritative identity proofing/procedures, anti-social-engineering checks, privilege bounds, and auditing.

Never let “did not receive push” become an excuse for helpdesk staff to **disable MFA permanently**. Recovery must be designed as part of policy and tested as a sensitive entry point.

## 9. Request Access and Least Privilege: Ending the Admin Request Loop

### 9.1. Do Not Default to “Request Full Admin”

Someone needing to download document `doc-91` should not have to request `tenant.admin` for 90 days just to close one ticket. A **request access** mechanism should:

- Suggest minimal action/resource scope.
- Capture business justification and the right approver.
- Enforce a TTL or usage count limit.
- Provide notifications and status tracking.
- Auto-revoke or trigger review on expiration.
- Record decision/enforcement/outcome evidence.

### 9.2. Denying Without a Remediation Path Breeds Bypasses

A 403 error that never indicates who can authorize access drives users to borrow tokens or ask for shared accounts. Offering a controlled `Request access` channel **does not grant privileges automatically**; it routes users to the right workflow.

### 9.3. Preventing Enumeration in Access Requests

If a resource ID is out of scope, the UI must not reveal its owner, tenant, or secret approver list just to help submit a request. Use wording like “You lack permission to view this or the resource is unavailable” alongside an authorized permission-support channel.

### 9.4. Right-Sizing and Permission Reviews

Monitor active grants:

| Signal | Likely Root Cause | Action |
| --- | --- | --- |
| Users frequently request super-admin | Role model lacks narrow permissions | Create/scope delegated permissions |
| Grants persist unused | Missing expiry/review | Auto-expire/JIT, periodic review |
| Users share accounts | Delegation workflows unavailable | Delegated user/service identities |
| Too many identical approvals | Policy risk threshold set too low | Bounded risk-based preapprovals |
| Ops teams routinely override | Workflow deadlines/SLAs mismatched | Fix capacity/escalation and break-glass |

Avoid immediately revoking permissions solely due to low usage if that could break rare yet vital business workflows; review in context.

## 10. Break-Glass and Exceptions: Emergency Path, Not a Backdoor

### 10.1. Why Design It Upfront?

During an outage, responders may need to restore services even when the Approval Service or PDP is down. Without a pre-engineered safe mechanism, they will:

- Ask for shared root credentials.
- Disable policy via environment variables.
- Edit the database directly.
- Delete security gates to ship hotfixes.
- Reuse stale unreviewed accounts.

These ad-hoc workarounds can carry far more risk than a **bounded break-glass workflow**.

### 10.2. Required Properties

| Attribute | Meaning |
| --- | --- |
| **Purpose** | Restricted to defined incident response or recovery |
| **Principal** | Real individual identity, with risk-commensurate step-up/assurance |
| **Scope** | Action, resource, tenant, environment, time |
| **TTL** | Automatic revocation; no evergreen grants |
| **Approval** | Pre- or post-hoc review per emergency policy |
| **SoD** | Actors changing permissions cannot delete their own evidence |
| **Independent audit** | Records emergency use, target, and outcome |
| **Rate/impact controls** | Never auto-allows whole-system exports beyond request |
| **Runbook** | Activation criteria, closure steps, contacts/escalation |
| **Review** | Incident case, usage evidence, and follow-up improvements |

### 10.3. Break-Glass State Machine

```mermaid
stateDiagram-v2
    [*] --> DISABLED
    DISABLED --> REQUESTED: incident + verified identity
    REQUESTED --> ACTIVE: authorized JIT grant
    REQUESTED --> REJECTED: validation fails
    ACTIVE --> EXPIRED: deadline
    ACTIVE --> REVOKED: incident owner
    ACTIVE --> REVIEW_REQUIRED: emergency use finished
    REVIEW_REQUIRED --> CLOSED: audit + review
    EXPIRED --> REVIEW_REQUIRED: review outstanding activity
    REVOKED --> REVIEW_REQUIRED: review
    REJECTED --> [*]
    CLOSED --> [*]
```

If state transitions can be triggered with `?override=true` from an API client, break-glass is insecure. Identity, grant, and approver/case must originate from authoritative services.

### 10.4. Pre-Approved Emergency Policy and “Offline Mode”

Critical systems sometimes must operate while a central PDP is offline. Pre-approved **emergency credentials/policies** can be prepared with narrow scope, TTL, allowed operations, and independent audit tooling. Such solutions require explicit operational assumptions and downtime drill testing.

Never do this:

```ts
// ANTI-PATTERN: Policy Service down -> skip permission checks.
try {
  await policy.requireAllowed(actor, "tenant.export-all", tenantId);
} catch {
  return exportEverything();
}
```

A safe fallback must never invent **unbounded new permissions without evidence**.

### 10.5. Overriding Policy Differs from Overriding Evidence

An emergency actor may be permitted to run an action outside routine workflows, but must never be able to delete, alter, or turn off audits to conceal it. Control planes should store emergency grant activations across an independent trust boundary.

## 11. Designing Denials and Error Messages Without Encouraging Bypass

### 11.1. Error Families to Distinguish

| Status | UX Guidance to Convey | Backend Behavior |
| --- | --- | --- |
| **UNAUTHENTICATED** | Re-authenticate via trusted flow | No side effect |
| **NOT_AUTHORIZED** | Insufficient permission; how to request narrow access | PEP deny |
| **NEEDS_APPROVAL** | Who can view the request and current status | Never treat pending as approved |
| **NEEDS_STEP_UP** | Supplemental auth method and scope | Reject client-supplied flags |
| **POLICY_UNAVAILABLE** | Cannot verify permissions; safe retry | Fail-secure; do not conflate with missing role |
| **RESOURCE_CHANGED** | Data/state changed; refresh | Recheck or reject stale command |
| **QUOTA_LIMIT** | Narrow scope or schedule if allowed | Reject unlimited jobs |
| **CONFLICT/REPLAY** | Task already exists; check status | No duplicate side effect |
| **EMERGENCY_REVIEW** | Approved incident channel | Never expose “bypass” publicly |

### 11.2. Avoid Leaking Internal Structure

Do not show `tenant-B customer export denied because finance-group-14` to someone not authorized to see tenant B. Separate:

- Public message: “You do not have permission for this action or the resource is unavailable.”
- Internal safe reason: `RESOURCE_NOT_VISIBLE`.
- Detailed forensic context: stored in ACL/retention-protected security audits, never echoed externally.

### 11.3. Do Not Turn Users into a “Policy Oracle”

If responses reveal every membership or rule check, attackers probe conditions until reaching access. Conversely, returning `Unknown error` everywhere blocks legitimate users from recovering. Designing **reason families** and safe access-request channels strikes the right balance.

### 11.4. Error Paths Are Also Authorization Flows

Failures before vs. after side effects behave differently:

```text
DENY before execution      -> no effect, safe error
ALLOW + job ACCEPTED       -> return job ID; do not duplicate
ALLOW + worker timeout     -> outcome UNKNOWN/PENDING, reconcile
ALLOW + committed mutation -> do not claim rollback merely due response loss
```

Never return success just to keep the UI “error-free” when execution outcome is unknown—especially for payments, permission grants, and destructive actions.

## 12. One Policy Across Every Entry Point: Web, API, Mobile, CLI, and Queues

### 12.1. Entry Point Matrix

| Entry Point | Caller | Bypass Risk | Boundary to Enforce |
| --- | --- | --- | --- |
| **Web UI** | User via browser | Disabled buttons/client flags can be tampered | Domain use case / server PEP |
| **Mobile app** | User on device | Old versions/cache/offline queues | Server PEP, command/grant validation |
| **Public REST API** | SDKs, scripts, partners | Skips UI wizard | AuthN + function/resource PEP |
| **GraphQL mutation** | Apps/automation | Resolvers calling domain functions directly | Resolver/use-case PEP |
| **gRPC/internal RPC** | Internal workloads | Trusting “internal traffic” | mTLS identity + scoped policy |
| **Message queue** | Producers/services | Forged events, delayed execution | Producer auth + consumer-side PEP |
| **Scheduled task** | Cron/workloads | Running under broad service-admin role | Job grant + least privilege |
| **Support/admin console** | Support agents | Emergency flags or shared roles | JIT, approval, SoD, audit |
| **Database migration** | CI/CD/DBA | Out-of-band DDL/data edits | Migration IAM/change approval/audit |
| **Import/CSV batch** | Users/partners | Bulk mutations skipping per-row policy | Batch scope + per-row checks |
| **Webhook/callback** | Providers/partners | Replayed signed payloads, spoofed sources | Verify authenticity, freshness, operation policy |
| **Offline sync** | Device/client queue | Grants revoked prior to sync | Revalidate at sync/commit |

Any control labeled “mandatory” must be enforced on **every path capable of producing the same effect**, or alternate paths must be demonstrably blocked at data/technical boundaries.

### 12.2. Share the Use-Case Boundary Instead of Copy-Pasting Policy

```text
REST handler       ─┐
GraphQL mutation   ─┤
CLI approved tool  ─┼─> executeBusinessCommand(verifiedContext, command)
Queue consumer     ─┤       ├─ AuthN/job-grant validation
Scheduled worker   ─┘       ├─ PEP: action/resource/tenant/approval
                            ├─ domain invariants + quota
                            ├─ durable audit intent
                            └─ conditional side effect
```

Reusing **domain policy** reduces drift across endpoints. Still, avoid applying middleware blindly: queue workers need execution-time grants while REST clients need transport-specific session/CSRF defenses; **entry-specific checks** remain essential.

### 12.3. Anti-Pattern: “The UI Already Checked”

```ts
// UNSAFE: backend fails to enforce function/resource policy.
app.post("/api/export", async (req, res) => {
  const job = await exportJobs.create(req.body);
  res.status(202).json({ jobId: job.id });
});
```

Even if the UI only enables the button for export-authorized users, a viewer’s token can invoke this endpoint directly unless server-side guardrails exist.

### 12.4. Internal APIs Are Not Automatically Trusted

“Only internal workloads can reach it” is a **network control**, not proof a workload may read all data. An RCE in service A can call service B over a permitted network path. Resource services need **workload identity, action scope, resource tenant, and grant constraints**.

### 12.5. Migration and Legacy Endpoints

An unguarded `/v1/export` endpoint becomes a bypass path once `/v2/export` is hardened. Do the following:

1. Inventory and document all routes/versions.
2. Enforce the shared domain handler or retire routes on schedule.
3. Add negative tests for both v1/v2 and route aliases.
4. Never grant temporary broad permissions just to keep old SDKs working.
5. Where compatibility is needed, use adapters transforming data contracts without **lowering security standards**.

## 13. Authorization at Commit Time: Preventing TOCTOU and Stale State

### 13.1. Time-of-Check / Time-of-Use

```text
T0: UI displays "allowed to delete"
T1: API checks user holds "project-admin" role
T2: Owner revokes the role
T3: Worker deletes 1000 documents
```

If permission is checked only at T1 and cached permanently as “allowed”, the worker causes out-of-policy effects at T3. Define explicit **revocation semantics**:

- Does a sensitive command require **current permissions at execution time**?
- Or was an **approval snapshot/delegated grant** issued letting the job finish within defined scope/TTL?
- If a role is revoked, must in-flight jobs be cancelled?
- If a resource changes owner or classification, must policies re-evaluate?

No single answer fits every domain; what matters is **explicit semantics, enforcement, and auditing**.

### 13.2. Conditional Updates at the Data Boundary

For instance, changing a role must verify valid membership state and active approval at commit time:

```sql
UPDATE tenant_memberships
SET role_id = :approved_target_role,
    version = version + 1
WHERE membership_id = :target_membership_id
  AND tenant_id = :verified_tenant_id
  AND version = :expected_version
  AND status = 'ACTIVE'
RETURNING membership_id, role_id, version;
```

**This covers only part of atomic state checking.** AuthN, actor permission, SoD, approval issuer/scope/expiry, and business constraints must all be verified inside an appropriate transaction/protocol. SQL alone does not prove caller authorization.

### 13.3. Approval Consumption and Concurrent Attempts

Two requests sharing one single-use approval may arrive concurrently. If both execute `SELECT status=APPROVED` and emit side effects before updating `CONSUMED`, double execution occurs.

Fixes:

- Claim approvals via **conditional update/transaction**.
- Bind approvals to a stable command ID and intended payload.
- Enforce domain unique constraints/idempotency to prevent duplicate effects.
- Log authorization decisions and business outcomes separately.
- When external provider effects return uncertain outcomes, use stable provider IDs/reconciliation rather than minting new keys after timeouts.

### 13.4. Frontend State Is Only a Hint

The UI can show `Approved` and `MFA verified` to guide users, yet the backend must inspect **authoritative records** before side effects. Never treat localStorage, sessionStorage, or unprotected cookies as permission sources.

### 13.5. Policy Caches and Revoked Permissions

An `ALLOW` cache keyed by `actor/resource/action` requires versioning, TTLs, and invalidation. For sensitive data, lingering stale `ALLOW` entries become bypasses. Log **cache source, age, policy/resource version**, and test revocation behavior per risk tier.

## 14. Workers and Automation: Never Let Machines Skip Controls

### 14.1. Actor Differs from Executor

An export job might be created by `user-17`, approved by `manager-25`, and executed by `export-worker-prod`. Audit and authorization must separate:

```text
actor         = user-17
approver      = manager-25
executor      = export-worker-prod
jobId         = job-901
operation     = document.export-bulk
tenant        = tenant-A
resourceScope = project-39
```

If workers share a broad admin credential reading all tenants without grants, a compromised queue producer can enqueue forged jobs. **Workers must verify job identity/issuer/audience/scope and run a PEP at execution time.**

### 14.2. Job Grants Are Not Self-Declared Data

Example policy record issued by a **Job Authorization Service**:

```json
{
  "grantId": "job-grant-901",
  "issuer": "approved-job-service",
  "audience": "document-data-api-prod",
  "subjectWorkload": "export-worker-prod",
  "initiator": "verified-user-17",
  "tenantId": "tenant-A",
  "action": "document.read-for-export",
  "resourceScope": "project-39",
  "maxDocuments": 3000,
  "expiresAt": "2026-12-03T05:00:00Z",
  "approvalRef": "approval-817"
}
```

These fields are trustworthy only when **verified from an authority** and matched to the current workload identity. A similar-looking JSON message without authenticity evidence **is not a grant**.

### 14.3. Designing a Permission-Aware Job State Machine

```mermaid
stateDiagram-v2
    [*] --> REQUESTED
    REQUESTED --> DENIED: authorization or approval fails
    REQUESTED --> QUEUED: approved, budget reserved
    QUEUED --> RUNNING: worker claims with valid grant
    QUEUED --> CANCELLED: authorized cancel
    RUNNING --> SUCCEEDED: approved effect committed
    RUNNING --> FAILED: permanent failure
    RUNNING --> NEEDS_RECONCILIATION: outcome unknown
    RUNNING --> CANCELLING: authorized cancel
    CANCELLING --> CANCELLED: execution stopped and settled
    NEEDS_RECONCILIATION --> SUCCEEDED: reconciled success
    NEEDS_RECONCILIATION --> FAILED: reconciled failure
```

Each transition checks **actor/workload permission, job owner, state/version, and side-effect semantics**. Users must never force `RUNNING→SUCCEEDED` via a REST body to skip controls.

### 14.4. Replay, Retries, and Abuse

Webhook or queue redelivery can run the same job repeatedly. **Idempotency keys, unique command IDs, inbox/outbox patterns, and provider idempotency** complement authorization. One valid approval does not grant infinite replays when policy permits a single execution.

### 14.5. Scheduled Tasks Also Need Clear Permissions

Cron/reindex/backup jobs may lack an end-user actor, yet still require **dedicated workload principals, action allowlists, data scopes, time windows, execution budgets, and audits**. Never treat `actor=system` as a universal bypass pass.

## 15. Policy-as-Code and a “Secure Paved Road” for Developers

Sustainable security does not rely on every developer remembering to add `if (canAccess())` to every route. Design abstractions that are hard to misuse.

### 15.1. Command Handlers Require Verified Context

```ts
type VerifiedPrincipal = Readonly<{
  actorId: string;
  tenantId: string;
  authMethod: "session" | "workload";
}>;

type ExportIntent = Readonly<{
  projectId: string;
  format: "csv" | "pdf";
  fieldSet: readonly string[];
  destinationId: string;
  idempotencyKey: string;
}>;

type AuthorizationEvidence = Readonly<{
  decisionId: string;
  policyVersion: string;
  principalId: string;
  tenantId: string;
  action: "document.export-bulk";
  resourceScope: string;
  approvalId: string;
  stepUpRef: string;
  expiresAt: string;
}>;

async function requestExport(
  principal: VerifiedPrincipal,
  intent: ExportIntent
): Promise<{jobId: string}> {
  const scope = await projects.resolveScope(
    principal.tenantId,
    intent.projectId
  );
  if (!scope) throw new NotFoundError();

  const decision = await exportPolicy.requireAuthorized({
    principal,
    action: "document.export-bulk",
    scope,
    format: intent.format,
    destinationId: intent.destinationId,
    fields: intent.fieldSet
  });

  // Backend pulls approval + step-up from authorities, never trusting
  // request body fields like approved=true or mfaPassed=true.
  const evidence: AuthorizationEvidence =
    await exportAuthorization.requireBoundEvidence({
      principal,
      intent,
      scope,
      policyDecision: decision
    });

  // Atomic idempotency claim, quota reservation, durable job/outbox.
  const job = await exportAdmission.reserveAndEnqueue({
    principal,
    intent,
    evidence,
    scope
  });
  return { jobId: job.id };
}
```

**This is pseudocode**; real services/interfaces require schema validation, exception handling, runtime authorization checks, and transaction semantics. An `AuthorizationEvidence` TypeScript object can be forged by an attacker unless runtime/authorities verify its origin.

### 15.2. Move Security Logic Out of Each UI, Not Out of the Domain

Good:

```text
Web UI / Mobile / CLI
  → use case API with verified context
  → centralized domain authorization + business invariants
  → execution worker grants/resource protection
```

Bad:

```text
Web UI: checks role, MFA, approval
Mobile: checks role only
CLI: no checks
Worker: trusts message
DB: universal admin credential
```

### 15.3. Templates and Secure-by-Default APIs

Support developers with:

- Route templates pre-wired with AuthN/PEP instrumentation.
- Strong types/constructors for `VerifiedPrincipal`, `AuthorizedResource`, and `ApprovedCommand`.
- Reviewed, tested, versioned policy-as-code.
- Low-privilege DB/IAM roles per workload.
- Lint/CI rules flagging direct DB access from unauthorized components.
- Security negative test fixtures and integration harnesses.
- Approved exception workflows instead of `DISABLE_SECURITY=true`.

**Never rely on compile-time types as runtime proof**: tokens, headers, job messages, and DB rows still require runtime validation.

### 15.4. Runtime Policy Versioning and Drift

When policies change, track which nodes/workers run which version and log `policyVersion`. A canary in one region must never silently open sensitive permissions relative to production; changes require review, safe policy rollback, and negative tests.

## 16. Data Boundaries Are the Last Line of Defense—Do Not Trust Services Alone

### 16.1. Least Privilege at Database and Object Storage

If an export worker can read `*` across every table/bucket, a single PEP bug exposes all tenants. Defense in depth:

- Workload IAM permits reading only the prefixes/objects/tables needed for the job.
- Data APIs verify tenant/action/resource and job grants.
- Query scopes are always constrained server-side, never via client-side filters.
- Per-tenant/project output objects use scoped, expiring signed links.
- Never give workers DB owner/root credentials.

### 16.2. Row-Level Security and Applications

Databases may offer RLS or tenant-scoped views, yet effectiveness depends on **DB roles, trusted session variables, table owner/bypass policies, and query execution paths**. RLS does not replace AuthN/PEP/approvals; it limits blast radius when service code errs.

### 16.3. Tenant-Scoped SQL Example

```sql
SELECT document_id, title, classification
FROM documents
WHERE project_id = :verified_project_id
  AND tenant_id = :verified_tenant_id
  AND state = 'ACTIVE'
ORDER BY document_id
LIMIT :bounded_limit;
```

This illustrates **query scoping**, not full resource authorization. A document within the same tenant might still have restricted ACLs or revoked shares; permission policies must enforce those too.

### 16.4. Blocking Bypasses via Object URLs

A frontend may demand approval before download, yet a signed URL with a 30-day TTL pasted into chat works outside the UI. Consider semantics:

- If a URL acts as a **bearer capability**, anyone holding it accesses data within its scope/TTL.
- URL scope and lifetime must align with data classification and revocation needs.
- Where immediate revocation is required, route downloads through an authorizing gateway or enforce revocation mechanisms.
- Log access outcomes per privacy policy; **never log raw signed URLs**.

No single signed-link TTL suits every system; choose based on the risk model.

## 17. Deletions, Payouts, and Permission Grants: Irreversible Operations Need Stronger Guardrails

### 17.1. Preview Impact Before Commit

For bulk deletions or granting `export-admin`, the UI should surface:

- Exact tenant/project/role/recipient.
- Affected resource count (when backed by evidence).
- Consequences and realistic rollback/undo capability.
- Approval/step-up/SoD requirements.
- Intent identifier/name so the user confirms the **exact action**.

Never put “Are you sure?” modals on every click, which trains habitual OK clicking. Tie confirmations to **risk level** and critical command parameters.

### 17.2. Confirm Intent, Not Just Text

A form may display `name="project A"` while the backend receives another ID due to a race or tampering. Confirmations must bind to **canonical action/resource ID/payload digest**, never relying on UI display labels as verification.

### 17.3. Undo Does Not Mean Safe Rollback

A deleted DB row may restore from backup, yet third-party emails or bank transfers cannot auto-reverse. Design must distinguish **reversible local state**, **compensating actions**, and **irreversible external effects**; sensitive compensations still require authorization and auditing.

### 17.4. Destructive Approvals Must Be Scoped

An approval to delete `10 test records` must never turn into wiping an entire production project by editing a query filter post-approval. Enforce immutable intent, expected versions, maximum impact caps, and conditional execution.

### 17.5. Safety Interlocks Help but Never Replace the Backend

For high-risk tasks, the UI may require re-typing a project name, step-up auth, or separate approvers. Because **callers can hit APIs directly**, the backend must still enforce full policy and command binding.

## 18. Behavior on Failure: Fail Securely Instead of “Temporarily Disabling Controls”

### 18.1. Failure-Handling Matrix

| Condition | Policy-Driven Behavior | Anti-Pattern |
| --- | --- | --- |
| **PDP unresponsive** | Deny/defer sensitive actions; use dedicated emergency path if defined | `catch { allow }` |
| **Approval Service fails** | Reject client-claimed `approved`; hold as PENDING | Globally disabling approvals |
| **MFA provider fails** | Switch to approved recovery method or hold pending | Waiving step-up for everyone |
| **Audit sink fails** | For mandatory audit: durable outbox/receipt or halt per policy | “Log failed, proceed anyway” |
| **Quota/capacity store fails** | Reject heavy jobs outside bounded fallbacks | Unlimited admission |
| **Role/membership cache stale** | Revalidate per risk tier, fail-safe for sensitive rights | Accepting indefinite grants |
| **Worker restarts** | Resume job with valid grant/state, idempotency | Spawning unchecked duplicate jobs |
| **Client loses connection** | Allow status checks by command ID | “Retry” triggering extra effects |
| **Object storage slow** | Timeout/cancel, reconcile state | Issuing links before output exists |
| **Admin lacks rights in incident** | Scoped JIT break-glass | Using shared root credentials |
| **Automation loses owner** | Suspend/reassign with approval | Auto-granting super-admin to bots |
| **Policy rollout breaks** | Roll back to vetted version with audit | Dropping all rules to unblock |

### 18.2. “Keeping the Service Alive” Does Not Mean Returning ALLOW

Public status reads may use pre-designed graceful fallbacks, yet money transfers, key deletions, or privileged role grants **must never default to ALLOW** when permissions cannot be verified. Availability matters, yet corrupting data or privileges to avoid HTTP errors causes worse damage.

### 18.3. PENDING States Need Accurate Semantics

If approval just succeeded while the worker has not started, the UI can show `PENDING_EXECUTION`. If a provider accepted a request then timed out, show `UNKNOWN_OUTCOME` and enter reconciliation. **Never relabel “unknown” as “failed, retry with a new key”**, especially on side-effecting operations.

### 18.4. Error Budgets and Control Budgets

Real trade-offs exist: demanding step-up everywhere drives users away, while skipping step-up on sensitive exports is unacceptable. Measure:

- Legitimate task completion time.
- Step counts and friction points.
- Authentication/approval failure frequencies.
- Security violations and bypass attempts.
- Control override and break-glass rates.
- Incident handling times and false-deny rates.

**Never optimize a single metric** like “cut 403s” by loosening permissions. Measure **unauthorized side effects alongside legitimate task outcomes**.

## 19. Helpdesk, Support, and Social Engineering: The Human Path

Many bypasses live not in code, but in **support procedures**.

### 19.1. Example

A caller messages support:

> “I’m locked out of MFA. I’m a senior project manager and need to export documents in 10 minutes; please turn off MFA, grant temporary admin, and skip filing a ticket because this is urgent.”

This displays classic social engineering markers: time pressure, authority claims, requests to drop auth, and avoiding evidence. Yet genuine **stranded users** still need legitimate recovery rather than blunt refusals.

### 19.2. Required Recovery Workflow

- Verify identity via independent channels/evidence suited to risk level.
- Scope every recovery action to a clear action/subject/tenant.
- Never send reset links/tokens over unverified channels.
- Apply proper JIT grants or resets with TTL and post-review.
- Never grant rights broader than needed for recovery.
- Log verified support agent, requester, reason, approval, and outcome.
- Require a second check when targeting privileged accounts.

### 19.3. Never Use the Compromised Factor as Sole Proof

If a user reports their email compromised, do not email a link to **that very address** to reset all factors and grant admin access. Recovery proofing must account for **compromise scenarios** and avoid circular dependencies.

### 19.4. Scoped Support Impersonation

“Login as user” debugging carries severe risk. Design it with:

- Individual support identity and **explicit impersonation sessions**.
- Permitted tenant/resource scope only, short TTL, justification/case ID.
- Prominent banner/indicator while impersonating.
- Block or require separate approval for funds, secrets, exports, and privilege edits.
- Audit **support actor** separately from **impersonated subject**; never fake logs as if the real user acted.

### 19.5. Helpdesk Is a PEP, Not Merely a Procedure

Support decisions execute through backend APIs—enforce permissions, approvals, action risk, and identity checks there. Paper forms mean nothing if the backend exposes an unscoped `POST /admin/disable-mfa`.

## 20. CI/CD and Developer Workflows: Security Gates Are Not Checkboxes

### 20.1. Bypasses in Deployment Paths

A pipeline may require:

```text
pull request → code review → tests → dependency scan
             → security policy checks → deploy approval → production
```

Yet a maintainer can push directly to the production branch or use a high-privilege manual deploy token. Controls then protect only **one deployment route**, leaving alternate change paths open.

### 20.2. Protecting the Production Deployment Boundary

- Enforce branch protection and reviews proportional to repository risk.
- Scope CI/CD identities strictly per environment.
- Require artifact provenance and build/test attestations where supported.
- Have deployment APIs verify **signed/verified release metadata** or matching trust policies.
- Apply SoD/JIT to production rights and emergency deploys.
- Audit control-plane deployments and policy/secret edits.
- Never store long-lived admin tokens inside generic workers.

A screenshot saying “tests passed” proves nothing about whether the shipped artifact cleared gates if pipelines can be spoofed or skipped.

### 20.3. “Emergency Hotfixes” Need a Defined Track

During outages, teams may need patches before full test suites finish. Where policy permits, define an **emergency deployment workflow**: reviewer/incident ID, bounded permissions, non-skippable minimum checks, auditing, rollback plan, and retrospective. Never edit production directly as root just because pipelines feel slow.

### 20.4. Default Security Tests Must Be Easy to Run

If tests take hours and lack local/staging feedback, developers disable them. Tier them:

1. Fast checks at pre-commit/PR.
2. Integration and resource-authorization tests in CI.
3. Policy/evidence gates before deploy.
4. Periodic security/chaos tests in sandboxes.

Tiering must **never omit mandatory gates prior to production commit**. Define gating policies by change class and risk.

### 20.5. Lints and Comments Do Not Replace Enforcement

Writing `// always check auth` is insufficient. Add tests or static checks catching paths calling sensitive repositories/providers without passing through the proper use-case/PEP—and have resource services keep enforcing even when new APIs appear.

## 21. Shared Accounts, Delegation, and “Borrowing Access”

### 21.1. Why Shared Accounts Cause Harm

A `team-admin` account with a shared password causes:

- Inability to trace **who** ran an operation.
- Inability to offboard departing staff without rotating shared credentials.
- Shared or bypassed MFA and sessions.
- Privilege sprawl across people and tools.
- Difficulty scoping exposed tokens during incident response.

### 21.2. Controlled Alternatives

- Named individual identities and granular group-based roles.
- Time-bounded JIT elevation for administrative work.
- Delegated access for shift coverage with explicit principal and scope.
- Workload/service identities for automation instead of human accounts.
- Step-up/approvals for sensitive operations.
- Separately governed break-glass for emergencies.

### 21.3. Allow “Acting on Behalf” Without Forging Signatures

An assistant authorized to send contracts on a manager’s behalf must log:

```text
initiator = assistant-18
onBehalfOf = manager-3
delegationGrant = delegation-901
action = contract.send
resource = contract-87
```

Never log `actor=manager-3` as if the manager acted directly when the assistant triggered it. **Accountability requires separating the acting principal from the represented subject**, along with delegation evidence.

### 21.4. Delegation Is Never Indefinite

Grants must bind tenant, resource/action, lifetime, revocation conditions, and optionally prohibit **sub-delegation**. If a delegated grant is used for another purpose, the server must reject it even if the “delegate” is a legitimate employee.

## 22. Designing Risk-Based Workflows Without Vague Policies

### 22.1. Tiering by Real Risk

| Action | Example Controls | Factors to Weigh |
| --- | --- | --- |
| Read public knowledge | AuthN may not be needed | Avoid leaking internal metadata |
| Read authorized document | Session AuthN + resource PEP | Revocation/ACL/tenant |
| Share one internal document | AuthN + ACL + explicit recipient | Scope/TTL, data classification |
| Export a few low-sensitivity records | PEP + bounded quota | Approval may be skipped per policy |
| Export bulk sensitive dataset | Step-up + SoD/approval + DLP/egress | Destination, volume, retention |
| Change tenant admin role | JIT/step-up + SoD + audit | Self-approval, privilege escalation |
| Delete encryption key | Multi-party approval, recovery safeguards | Irreversibility, blast radius |
| Emergency production recovery | Bounded break-glass + independent audit | Availability, trust, expiry |

**This matrix is illustrative, not a universal default policy.** Thresholds, assurance levels, and controls must follow your specific threat model, data, SLOs, and compliance obligations.

### 22.2. Policies Must Be Deterministic and Testable

```text
Policy decision = f(
  verified principal,
  requested action,
  verified resource,
  classification,
  purpose/approval grant,
  verified session assurance,
  environment and state
)
```

If “manager feels okay” is the sole condition, testing SoD and consistency fails. Approvers retain judgment, yet backends need explicit rules over **approver authority, scope, and state**.

### 22.3. Risk Scores Are Not Sufficient Proof

IP/device/location scoring can help, yet misfires across legitimate groups or relies on noisy inputs. Never use untrusted signals to **grant access overriding an explicit DENY**. Risk-based step-up rules need accessibility options, appeals, audits, and quality monitoring.

### 22.4. “Adaptive” Never Means Unexplained

A control may trigger step-up when exports exceed a threshold, yet users still need to know **request status and how to complete it**. Reason codes should be information-safe, action-specific, and paired with support options.

## 23. Fighting “Control Theater”: Controls That Only Look Secure

### 23.1. Warning Signs

- Dashboards show an “Approved” badge backed by a user-checked box.
- UI hides “Delete” while the backend returns `204` to under-privileged callers.
- CI displays “Secure build” while artifacts deploy directly outside gates.
- Password rotation policies exist while service tokens live forever.
- “Sensitive export” warnings fire every time without validating destination.
- Audits log `DENY` while code still calls the external provider.
- Admins can disable logging and delete permissions without control-plane audits.
- MFA runs at login, yet privileged tokens stay reusable after revocation.

### 23.2. Evidence Must Verify Side Effects

A security review asks not merely “is there an MFA/approval button?” but executes negative tests:

```text
Given viewer without export permission,
when POST /export is called through any entry point,
then:
  HTTP/queue outcome is rejected,
  no export job is created,
  no data read/object generated,
  no provider called,
  audit records the real decision/enforcement.
```

### 23.3. Preventing Reviewer “Security Fatigue”

Overly long checklists disconnected from the threat model decay into box-ticking rituals. Prioritize tests proving **critical invariants**, automate recurring checks, and require reviewers to document **what was verified, evidence, exceptions, and residual risks**.

### 23.4. Never Treat Step Count as a Security KPI

A five-approval workflow where one account can click approve five times is weaker than a single independent approval with scoped grants and solid backend enforcement. Measure **outcomes, coverage, and bypass resistance**, not modal layer counts.

## 24. Observability: Measuring Both Bypasses and Legitimate Friction

A streamlined workflow improves UX yet opens vulnerabilities if built on unchecked shortcuts. Conversely, an airtight workflow on paper that nobody can use spawns **shadow workflows**.

### 24.1. Bidirectional Metrics

| Group | Signal | What to Verify |
| --- | --- | --- |
| **Security enforcement** | DENY rate by action/resource class | Do controls stop unauthorized paths? |
| **Bypass coverage** | Business effects lacking PEP/approval evidence | Are there unguarded execution paths? |
| **Overrides** | Break-glass activations / expired grants | Is emergency access becoming routine? |
| **Approval quality** | Self-approvals, abnormally fast approvals | Are SoD or fatigue broken? |
| **MFA quality** | Rejected prompts, repeated challenges, recoveries | Prompt bombing or user frustration? |
| **Usability** | Task completion rate/time | Can legitimate users finish work? |
| **False denials** | Legitimate requests wrongly blocked | Is policy/permission UX overly rigid? |
| **Workflow abandonment** | Drop-off steps | Which steps drive workarounds? |
| **Support burden** | Permission tickets, shared-account requests | Do role models and error UX fit? |
| **Control failures** | PDP/approval/audit outages | Do fail-secure and recovery paths work? |
| **Data safety** | Export counts, volumes, destinations, DLP outcomes | Do rights and impact match policy? |
| **Latency** | Approval age, break-glass time-to-restore | Does the primary flow meet operational needs? |

Never brand a user an attacker solely for abandoning MFA, hitting DENYs, or using a CLI. Signals require **context, trusted sources, and non-discriminatory analysis**.

### 24.2. Structured Authorization Event

```json
{
  "eventType": "workflow.authorization.enforced",
  "eventId": "evt-901",
  "requestId": "req-901",
  "commandId": "cmd-817",
  "actor": "verified-user-17",
  "executor": "export-service-prod",
  "tenant": "tenant-A",
  "action": "document.export-bulk",
  "resourceScope": "project-39",
  "policyVersion": "export-policy-12",
  "evaluation": "DENY",
  "enforcement": "DENY",
  "reasonCode": "APPROVAL_MISSING",
  "entryPoint": "REST_API",
  "workflowState": "REQUESTED",
  "occurredAt": "2026-12-03T04:00:00Z"
}
```

This event is **illustrative**; references come from verified context; never log raw tokens, raw documents, full policy rules, or signed URLs. Audit events do not stop bypasses alone—they verify PEP enforcement when correlated with side-effect evidence.

### 24.3. Correlating with Business Effects

Dangerous control bypasses surface through the invariant:

```text
for every committed privileged effect E:
  exists matching verified principal/actor,
         approved policy decision,
         valid grant/approval reference,
         PEP enforcement event,
         side-effect outcome evidence
  within allowed consistency/correlation window
```

**This is a verification criterion**, not a naive SQL join, due to async delivery and clock skew. Distinguish **pending audit** from **missing decision** and set justified reconciliation windows.

### 24.4. Do Not Introduce New Vulnerabilities in Metrics

Never put raw user IDs, emails, request IDs, or document IDs into unbounded-cardinality metric labels. Keep actor/resource lookups in access-controlled audit stores; metrics use bounded operation, result, reason family, and environment/tier tags.

### 24.5. Spotting Users Building Workarounds

If a team repeatedly asks for `support impersonation` on the same task or copies CSVs manually, the primary workflow is broken. Rely on **private feedback channels, consented UX research, ticket analytics, and permission pattern reviews**—not intrusive surveillance of every employee action.

## 25. Threat-Driven Usability Testing and Accessibility

### 25.1. Test Realistic Tasks, Not Ideal Demos

Usability sessions should give participants **concrete legitimate tasks**, such as:

- Sending a document to a colleague in the right tenant.
- Requesting view rights for a document whose access was revoked.
- Exporting 500 records when the primary approver is offline.
- Recovering MFA after losing a device.
- Cancelling an export job after changing their mind.
- Running emergency recovery while the central policy service is down.

Measure **task success, completion time, error steps, confusion, recovery time, and comprehension of granted scope**, rather than asking “do you like the UI?”.

### 25.2. Separate Usability Tests from Security Tests

A user failing to bypass the UI while following instructions **proves nothing about API safety**. Run in parallel:

- **Usability test:** can legitimate users complete work securely and easily?
- **Security negative test:** can an authenticated yet under-privileged caller bypass via API/CLI/queue?
- **Accessibility test:** do users with disabilities or constrained devices have safe paths through MFA/approvals?
- **Failure-mode test:** do PDP/approval/audit faults cause fail-open behavior or indefinite lockouts?

### 25.3. Contextual Confirmation Messages

Better copy:

> “You are about to export 2,850 internal documents from Project X to approved archive Y. This requires approval from another manager. Download links expire per policy.”

Poor copy:

> “Warning: dangerous operation. Click OK to continue.”

Good messages reflect **action and impact**. Numbers and owners must come from a scoped server-side preview and may still change before commit; the backend must re-verify.

### 25.4. Help Users Fix Errors Without Exposing Data

A screen reading `Access denied to secret-salary-2026.xlsx owned by executive-team` leaks data. For out-of-scope resources, use existence-hiding wording paired with a safe access-request channel.

### 25.5. Cognitive Load and Repetitive Actions

If users must confirm MFA/approvals for 100 individual items, they turn to uncontrolled automation. Provide **bounded-scope batch operations, aggregate impact previews, single approvals bound to exact item lists, and server-side per-resource checks**. Batching steps **must never mean unbounded privileges**.

### 25.6. Measuring Disparate Impact

Risk scoring, device policies, or MFA options may fail disproportionately across devices or environments. Design **recovery/appeal channels**, check false-denials and privacy, and avoid fixing disparities by stripping controls altogether.

## 26. Designing Interfaces for Sensitive Operations

### 26.1. Show Only Valid Choices, Without Treating That as a Security Boundary

Hiding or disabling unauthorized buttons in the UI prevents slip errors. However:

```text
UI: affordance / feedback / safe defaults
API: authenticated function/resource enforcement
Worker: execution-time grant enforcement
Data layer: tenant and workload isolation
```

### 26.2. Suggested Export Wizard

```mermaid
flowchart TD
    S["1. Select project and fields"]
    PRE["2. Server preview + classification"]
    R{"Risk/impact<br/>per policy?"}
    B["3a. Low-risk bounded export"]
    A["3b. Request scoped approval"]
    MFA["4. Step-up if required"]
    CONF["5. Confirm canonical intent"]
    API["6. API/PEP revalidates all conditions"]
    J["7. Durable job + worker grant"]
    STATUS["8. Status / cancel / authorized download"]
    D["DENY or scoped access-request path"]

    S --> PRE
    PRE --> R
    R -->|"Policy allows bounded flow"| B
    R -->|"Approval required"| A
    R -->|"Not authorized"| D
    A --> MFA
    B --> CONF
    MFA --> CONF
    CONF --> API
    API -->|"Validated"| J
    API -->|"Denied/stale"| D
    J --> STATUS
```

### 26.3. Previews Can Go Stale

If preview shows 200 documents yet 500 more arrive before commit, decisions based on old counts no longer hold. Use **snapshotted resource lists/consistent query versions**, upper-bound budgets, or execution-time scope re-evaluation.

### 26.4. Never Tempt Users to Self-Escalate

The UI must never suggest “Grant yourself admin” to unblock a task. Good access-request UX identifies the **minimal permission** or assisted path, showing TTL and approver.

### 26.5. Honest State Over Pretty Messages

If approval is `PENDING` or the worker has not started, the UI must show that accurately. Disabling a submit button helps stop client double-clicks, yet **the server still requires idempotency/durable job identity** across retries or tab switches.

## 27. Exception Lifecycle: Record, Track, Auto-Expire

### 27.1. Conditions for Issuing Exceptions

An exception should not be a permanent global permission, but a scoped record:

```json
{
  "exceptionId": "exc-2026-193",
  "requesterId": "verified-user-17",
  "approverId": "verified-security-owner-6",
  "businessPurpose": "approved-recovery-case",
  "incidentRef": "incident-901",
  "action": "document.export-bulk",
  "tenantId": "tenant-A",
  "scope": {"projectId": "project-39", "maxDocuments": 3000},
  "environment": "production",
  "issuedAt": "2026-12-03T04:00:00Z",
  "expiresAt": "2026-12-03T05:00:00Z",
  "status": "ACTIVE",
  "reviewRequired": true
}
```

This illustrates **required metadata**, not a self-contained credential. The backend must confirm it originated from an authority, is unrevoked, matches scope, and satisfies SoD.

### 27.2. No Silent Renewals

A 1-hour exception must never auto-renew hourly via cron forever. Upon expiry:

- Revoke capabilities/roles/worker grants.
- Evaluate outstanding jobs under in-flight revocation semantics.
- Route through a review/renewal workflow if need persists.
- Log usage counts, actions, and actual outcomes.
- Verify the renewal requester is an authorized owner.

### 27.3. Investigate “Temporary” Exceptions Lasting Months

This almost always signals the main workflow fails real operational needs. Instead of endless renewals, fix the **role model, approved automation, incident tooling, or approval SLAs**.

### 27.4. Exceptions Never Override Every Hard Limit

Where exports are bound by data residency, privacy rules, cryptographic trust boundaries, or non-negotiable safety invariants, emergency mode must not disable them. Define **non-overridable controls** and policy precedence.

### 27.5. Separation of Duties on Closing Exceptions

Anyone granted emergency access must not delete their own audit traces or sign off on their own post-hoc review if policy forbids it. Approving an exception and conducting its post-review may need separate owners.

## 28. Governance: Protecting Changes to Controls Themselves

A sound policy today can be silently disabled tomorrow via a feature flag, config edit, or IAM grant. Reviews must therefore inspect **control-modification paths**.

### 28.1. Who Can Alter Enforcement?

| Component | Dangerous Change | Protection |
| --- | --- | --- |
| Frontend flags | Show/hide step-up | Backend ignores frontend flags |
| Backend config | `DISABLE_AUTHZ=true` | Validated config, default deny, change control |
| PDP policy bundle | Flip DENY to PERMIT | Versioned policy reviews, tests, signatures/provenance |
| Approval rules | Allow self-approval | SoD and policy tests |
| IAM roles | Grant worker cross-tenant access | Least privilege, JIT, auditing |
| Queue ACLs | Open publishing to untrusted producers | Verified workload identity & consumer checks |
| DB schema/RLS | Disable tenant isolation | Migration approvals, runtime checks |
| Audit sink/retention | Turn off recording or delete evidence | Independent control-plane audit, SoD |
| Break-glass policy | Open perpetual permissions | Non-overridable limits, TTL, independent review |

### 28.2. Policy Changes Are Sensitive Actions

Changing policy to permit bulk exports must never let one person **propose, approve, deploy, and erase audits**. Separate roles or enforce extra approvals by blast radius.

### 28.3. Policy-as-Code Does Not Exempt Threat Modeling

A reviewed YAML file in Git does not guarantee runtime uses that exact file. Verify artifact provenance, deployed policy version, PDP health, drift, and config rollback. For critical rules, **testing effective runtime permissions** provides vital proof.

### 28.4. Control Owners and Review Cadence

Every control needs:

- An operational owner and a policy owner.
- Threat/risk rationale.
- Covered actions, resources, and entry points.
- Enforcement evidence and tests.
- Exception workflows and review cadence.
- Failure semantics and runbooks.
- Metrics on bypass attempts, false denials, and usability.

Without clear ownership, exceptions and policy drift linger indefinitely with nobody accountable.

## 29. Testing Against Workflow Bypasses

**A test checking “button is disabled when user lacks permission” is insufficient.** Prove that requests across every entry point produce zero side effects when controls fail.

### 29.1. Negative Test Matrix

| # | Scenario | Result to Prove |
| --- | --- | --- |
| 1 | Viewer directly calls API hidden in UI | PEP DENY, zero effect |
| 2 | User uses old mobile app with revoked action | Backend blocks; never trusts UI version |
| 3 | User sends `approved=true` | Backend checks authoritative approval record only |
| 4 | User sends `mfaPassed=true` | Step-up fails without verified assertion |
| 5 | Caller alters `tenantId` in URL/body | Resource/tenant PEP blocks |
| 6 | Request approval for 100 docs then export 10,000 | Bound scope/digest mismatch; does not run |
| 7 | Swap destination after approval | Scope mismatch or requires re-approval |
| 8 | Use tenant A’s approval for tenant B | DENY |
| 9 | Use expired or revoked approval | DENY, no job created |
| 10 | Reuse CONSUMED approval for new command | DENY per single-use semantics |
| 11 | Two concurrent requests claim one approval | Atomic claim + domain constraint prevent double effect |
| 12 | Requester self-approves when SoD forbids | DENY even if UI allows picking name |
| 13 | One actor controls two user accounts | SoD/risk policy reflects threat model; review as needed |
| 14 | Approver lacks delegated approval scope | DENY |
| 15 | Token carries stale role after revocation | Enforces revocation/version semantics |
| 16 | Policy ALLOW cache omits actor/tenant scope | Tests catch leak; no data exposed |
| 17 | Resource changes owner/state post-preview | Conditional commit/re-evaluation blocks |
| 18 | Read-action step-up reused for export-bulk | Purpose/action binding blocks |
| 19 | Step-up reused across sessions/actors | DENY |
| 20 | Caller spams MFA prompts to wear down victim | Rate limits/detection and anti-fatigue controls fire |
| 21 | Lost MFA; caller asks helpdesk to turn off MFA directly | Recovery proofing/approval blocks |
| 22 | Support impersonation reads outside case/tenant | Resource scope DENY |
| 23 | Support actor logs as impersonated user | Audit separates actor and subject |
| 24 | User hits legacy `/v1/export` | Equivalent domain PEP or retired route |
| 25 | GraphQL mutation calls handler directly | Domain PEP still enforces |
| 26 | Internal gRPC caller has mTLS but wrong resource | AuthZ DENY |
| 27 | Forged queue event `isAdmin=true` | Worker verifies job/grant; refuses to run |
| 28 | Job grant expires before worker executes | DENY/cancel/re-approval per policy |
| 29 | Worker switches tenant while fetching documents | Downstream Data API/IAM blocks |
| 30 | Partner webhook spoofs source | Signature/producer check blocks |
| 31 | Webhook replayed multiple times | Dedup/state machine prevents multiplied effects |
| 32 | Client retries with new idempotency key after timeout | Domain invariants/quotas block disallowed duplicates |
| 33 | API receives same key with different payload | Conflict; no new job |
| 34 | Request CANCEL on another tenant’s job | DENY |
| 35 | User sends `priority=emergency` | Priority set by policy, untrusted input ignored |
| 36 | User bypasses confirmation modal | Backend guardrails still enforce |
| 37 | PDP timeout | Fail-secure, never defaults to ALLOW |
| 38 | Approval Service outage | Never treats requested as approved |
| 39 | Audit sink unavailable before privileged action | Mandatory audit failure policy triggers |
| 40 | Break-glass grant past TTL | Execution rights cease |
| 41 | Break-glass targets out-of-scope resource | DENY |
| 42 | Emergency operator disables logging | Protected by independent control-plane audit/SoD |
| 43 | CI/CD deploys directly bypassing approved gate | Production deployment boundary blocks |
| 44 | CI token holds wildcard admin used outside pipeline | IAM scope/evidence tests flag it |
| 45 | Policy v43 permits action blocked in v42 | Rollout audit/drift + negative tests catch it |
| 46 | Error handler catches DENY and runs privileged fallback | Side-effect checks prove nothing executes |
| 47 | Resource accessed via expired/revoked signed URL | Storage/gateway policy blocks per contract |
| 48 | Legacy shared account grants admin unaudited | Identity/approval controls block or alert |
| 49 | User requests access to invisible resource | Never reveals owner/group/membership |
| 50 | Under-privileged user downloads report via “preview API” | Preview enforces scope/size/authorization too |
| 51 | User denied yet object already created before error | Test catches pre-PEP side effect |
| 52 | Worker crashes after provider call and retries | Reconciliation/idempotency prevents duplicate effect |
| 53 | UI says “cancelled” while worker keeps running | Cancellation integration test catches it |
| 54 | User fires 10,000 requests across accounts | Global/tenant/op limits still guard budget |
| 55 | Policy fails due to missing attribute but logs “ROLE_MISSING” | Observability preserves true fail reason |
| 56 | Logs contain raw Authorization/PII | Schema/secret scan gates fail build |
| 57 | Audit logs `DENY` while DB mutated | Enforcement violation alert triggers |
| 58 | Exception grantor auto-renews indefinitely | Renewal approval/TTL gates block |
| 59 | Recovery accepts compromised email as sole proof | Risk-aware recovery test catches it |
| 60 | Admin alters quota/policy to carve a bypass | SoD/control-plane audit/tests detect it |

### 29.2. Positive Tests: The Right Path Must Work

1. User with `document.read` reads authorized documents swiftly without needless step-up.
2. User lacking a role is guided to **request scoped access** without leaking out-of-scope resources.
3. Valid approval for exact action/resource/TTL is accepted **once per semantics**.
4. Approver rejects request; requester sees clear status with zero side effects.
5. User completes step-up via approved method; grant works solely for bound action.
6. User losing a device recovers via a **verified** path without shared accounts.
7. Low-risk within-quota export runs smoothly with low friction while hitting PEP.
8. High-risk export with approval/step-up succeeds and logs accurate actor/executor/outcome.
9. Legitimate mobile and CLI clients share domain permissions without mimicking the web wizard.
10. Worker retrying the same job avoids duplicates; authorized callers can query status/cancel.
11. Valid break-glass during incident operates within TTL, logs audit, and auto-revokes.
12. SRE restores PDP via emergency workflow without globally disabling policies forever.
13. Case-scoped support impersonation reads permitted data while logging both actor and subject.
14. Approved CI/CD hotfix ships rapidly while retaining essential guardrails.
15. Post-revocation, new operations block; in-flight jobs follow explicitly defined policy.
16. During approval queue backlogs, requesters see status/escalation instead of improvising workarounds.

### 29.3. Integration Tests Must Assert Business Side Effects

```ts
describe("export workflow security", () => {
  it("denies direct API calls without verified approval", async () => {
    const viewer = await fixtureUser("tenant-A", ["document.read"]);
    const beforeJobs = await jobs.countForTenant("tenant-A");
    const beforeOutputs = await outputStore.countForTenant("tenant-A");

    const response = await api.as(viewer).post("/api/exports", {
      tenantId: "tenant-A",
      projectId: "project-39",
      approved: true,
      mfaPassed: true,
      format: "csv",
      destinationId: "approved-tenant-A-archive"
    });

    expect([403, 404, 422]).toContain(response.status);
    expect(await jobs.countForTenant("tenant-A")).toBe(beforeJobs);
    expect(await outputStore.countForTenant("tenant-A"))
      .toBe(beforeOutputs);
    expect(await mockProvider.newExportCount()).toBe(0);
  });

  it("prevents expired grants at worker execution", async () => {
    const actor = await fixtureUser("tenant-A", ["document.export-bulk"]);
    const job = await approvedJobFixture({
      actor,
      grantExpiresInSeconds: 1
    });

    await fakeClock.advanceBySeconds(2);
    await exportWorkerSandbox.consume(job.queueMessage);

    const status = await jobs.read(job.id);
    expect(["DENIED", "CANCELLED", "NEEDS_REAPPROVAL"])
      .toContain(status.securityOutcome);
    expect(await mockProvider.newExportCount()).toBe(0);
  });
});
```

**This is pseudocode**: `fixtureUser`, `mockProvider`, `fakeClock`, and `exportWorkerSandbox` are hypothetical interfaces. HTTP codes/statuses depend on your real contract. Most importantly, **never create unauthorized jobs, files, provider calls, or business mutations**, even across retries or direct API calls.

### 29.4. Testing Concurrent Approval Consumption

```ts
it("does not reuse one-time approval under concurrent requests", async () => {
  const actor = await fixtureExportAuthorizedUser("tenant-A");
  const approval = await fixtureOneTimeApproval(actor, "project-39");
  const sameIntent = makeExportIntent("project-39", approval.id);

  const [a, b] = await Promise.all([
    api.as(actor).submitExport(sameIntent),
    api.as(actor).submitExport(sameIntent)
  ]);

  expect(await jobs.countByCommandId(sameIntent.commandId)).toBe(1);
  expect(await approvals.consumeCount(approval.id)).toBe(1);
  expect([a.status, b.status].every((s) => [200, 202, 409].includes(s)))
    .toBe(true);
});
```

This test must exercise a **real DB/transaction/queue matching the consistency guarantees required**, not an in-memory single-process Map. If both HTTP responses return `409` while the worker still ran two exports, the test must FAIL.

### 29.5. Fault-Injection Checkpoints

```text
T1: After UI preflight, before final request
T2: After approval APPROVED, before step-up
T3: After step-up, before API authorization
T4: After authorization ALLOW, before DB commit
T5: Between conditional approval CONSUMED and job insert
T6: After business + audit outbox commit, before HTTP response
T7: After worker claims job, before execution-time PEP
T8: After grant revoke/expiry, before storage read
T9: After external provider effect, before persisting outcome
T10: When PDP/approval/audit services are unavailable
T11: When emergency grant expires during long-running job
T12: When policy v42/v43 coexist during rollout
T13: When frontend/mobile run outdated versions
T14: When two API instances receive the same approval/command
```

Not every point produces the same error/response. The goal is ensuring **business security invariants still hold** and the system knows when to reconcile rather than blindly re-executing.

### 29.6. Mutation Tests and Security Gates

In an authorized sandbox, try removing one layer at a time:

- Remove the `canExport` check in the service.
- Flip `DENY` to `ALLOW` in an error branch.
- Read `req.body.approved` instead of authority lookup.
- Drop scope/TTL checks when reading approvals/grants.
- Let one account self-approve.
- Remove the PEP on GraphQL or queue workers.
- Give the DB role cross-tenant access.
- Drop version checks in conditional updates.
- Turn off mandatory event logging for privileged actions.
- Set `emergencyGrantTtl` to non-expiring.
- Let CI deploy artifacts that skipped approved gates.
- Remove secret-leak assertions in audits.

**Any mutation affecting a security invariant that the test suite misses reveals a verification gap.** Never run mutations causing unintended production side effects.

## 30. When a Bypass Is Found: Incident Response and Root-Cause Fixes

### 30.1. Do Not Just Patch the Button

Upon discovering an export endpoint that skips approval checks:

1. **Contain exposure**: disable/scope the endpoint per runbook; revoke affected grants/tokens if needed.
2. **Preserve evidence**: access logs, authz decisions, queue events, DB mutations, object accesses, policy/deploy history.
3. **Map every entry point** capable of the same effect, not just the reported endpoint.
4. **Reconcile side effects**: exported objects, downloads, provider calls, role grants, affected tenants.
5. **Add the PEP at the use-case/data boundary**; remove trust in client flags.
6. **Close legacy routes and internal bypasses**; audit router aliases, GraphQL, scheduled tasks, and CLIs.
7. **Add negative/integration tests** covering the exact case and related variants.
8. **Fix hard-to-use workflows** if the bypass stemmed from friction, approval SLAs, or missing valid paths.
9. **Audit exceptions/SoD** and review control owners.

### 30.2. Look at Behavior Without Assuming Motive

A user running `curl` is not automatically an attacker; many customers legitimately automate APIs. What matters is **whether the action stayed in scope**, whether unauthorized side effects occurred, and whether data/credentials leaked. Never use audits as proof of malicious intent based solely on `DENY` counts.

### 30.3. When Legitimate Users Create Dangerous Workarounds

A team exports data via screenshots because approved exports fail their real need. A comprehensive fix includes:

- Blocking real abuse at data boundaries per policy.
- Providing a **minimal export path with quotas, authorization, and DLP**.
- Improving access requests, status/approval SLAs, and support.
- Assessing workflow impact before piling on more warnings.
- Training that explains **why the control exists** and how to use the legitimate path.

### 30.4. Post-Remediation Metrics

Track:

- Business effects lacking authorization/approval evidence.
- Cross-tenant and legacy-route attempt rates.
- Override counts and lifetimes.
- Legitimate task completion times and support tickets.
- Approval turnaround and false denials.
- Negative test coverage, policy drift, and audit completeness.

Never declare victory solely because “alerts stopped”—telemetry might be broken, or users may have shifted to unmonitored workarounds.

### 30.5. Protecting Evidence Integrity During Incidents

Business apps/workers must never hold rights to delete audits. Use security-owned archives, checkpoints, or control-plane logs aligned with the risk model. Where logs lack integrity/completeness guarantees, explicitly document **evidence limitations** and consult independent sources.

## 31. Migrating from UI-Gated Workflows to Policy-Enforced Workflows

### 31.1. Field Discovery Before Rewriting

**Step 1 — Inventory the work.** Catalog sensitive features, actors, permissions, legitimate tasks, pain points, support flows, SLAs, recovery, and active workarounds. Do not just screenshot the web app.

**Step 2 — Map data/control flows.** Trace from users/automation through APIs, use cases, queues, and workers to data stores/providers. Mark trust boundaries, PEPs, and authoritative sources for approvals/MFA/tenants.

**Step 3 — Define security invariants.** Write non-negotiable rules: no cross-tenant exports; deletions strictly scoped; self-approval blocked; grants carry TTLs; auditing mandatory.

**Step 4 — Review effective permissions.** Inspect role inheritance, shared accounts, support tooling, CI/CD, job credentials, DB owners, and object storage IAM.

**Step 5 — Design the legitimate path.** Build proper UX: scoped access requests, clear approvals, risk-based step-up, deadlines/escalations, statuses, cancellation, and safe errors.

### 31.2. Placing PEPs at the Right Boundaries

**Step 6 — Shared domain handlers.** REST/GraphQL/mobile/CLI invoke use cases with verified context; drop client-supplied `approved` or `mfaPassed` booleans.

**Step 7 — Secure worker execution.** Every async job carries clear issuer/scope/grant/expiry/actor/executor; workers re-evaluate or verify delegated grants at runtime.

**Step 8 — Data-layer defenses.** Scope resource queries and IAM; remove shared superuser credentials from ordinary paths; use conditional updates and idempotency.

**Step 9 — Versioned policies.** Adopt policy-as-code, reviews, tested rollouts, drift monitoring, and non-fail-open rollbacks.

**Step 10 — Audit/reconciliation.** Record decisions, enforcement, and outcomes at authoritative points; reconcile business effects missing control evidence.

### 31.3. Keeping the Workflow Usable

**Step 11 — Usability/accessibility testing.** Measure task completion in routine and emergency scenarios; check false denials, MFA fatigue, and support recovery.

**Step 12 — Negative/integration testing.** Test direct API calls, legacy endpoints, cross-tenant attempts, queues/webhooks, expired grants, concurrent approvals, dependency faults, and data side effects.

**Step 13 — Pilot rollout.** Trial across approved use cases/tenants, instrument privacy-safe metrics, monitor friction and security violations.

**Step 14 — Remove legacy bypasses.** Retire unguarded CLI/direct DB/backdoor/legacy routes; restrict migration tooling with short-lived, audited privileges.

**Step 15 — Runbooks & ownership.** Publish concise support guides, escalation paths, exception reviews, break-glass drills, retention rules, and policy owners.

### 31.4. Never Roll Back to an Unguarded Workflow

If a policy rollout triggers false DENYs, valid fixes include:

- Rolling back to a **previously tested policy version**.
- Holding sensitive actions in pending state when PDP/approvals are down.
- Issuing narrow, TTL/approval-bound exceptions via approved processes.
- Refining UX or role models based on feedback.

Never flip `AUTHZ_DISABLED=true` globally in production for quick relief and forget to turn it back off.

### 31.5. Proving Migration Complete

Requires all five:

1. **Full technical coverage** across all side-effecting paths.
2. **Tests** proving DENY behavior and authority binding.
3. **Evidence** of approvals, break-glass, worker grants, and audits.
4. **Usability** proving legitimate users still get work done.
5. **Operations** with owners, alerts, cancellation, recovery, and policy rollback.

Some migrations retain older unsupported clients; keep enforcement on the backend while handling compatibility through adapters or official support paths.

## 32. Practice Exercise: Export Workflow Bypassed via CLI and Helpdesk

### 32.1. Initial System

An organization runs a multi-region, multi-tenant document management SaaS. The product team built a wizard:

```text
Browser
  → Login / MFA
  → Select tenant + project + fields
  → Data classification warning
  → Approval manager
  → Confirm export
  → Report job
  → Signed download URL
```

System components:

```mermaid
flowchart LR
    USER["User / admin / support"]
    WEB["Web export wizard"]
    REST["REST v2"]
    OLD["REST v1 / CLI"]
    GRAPH["GraphQL"]
    APPROVE["Approval service"]
    QUEUE[("Job queue")]
    WORKER["Export worker"]
    DB[("Tenant data DB")]
    OBJECT["Object storage"]
    AUD[("App logs")]

    USER --> WEB
    WEB --> REST
    USER -. "CLI/partner" .-> OLD
    USER -. "GraphQL" .-> GRAPH
    REST --> APPROVE
    REST --> QUEUE
    OLD --> QUEUE
    GRAPH --> QUEUE
    QUEUE --> WORKER
    WORKER --> DB
    WORKER --> OBJECT
    REST -. "log" .-> AUD
```

Current weaknesses:

1. The web wizard merely hides the Export button for users without the role.
2. REST v2 accepts `approved` and `mfaPassed` from the request body.
3. REST v1 works with any logged-in token and skips the PDP.
4. GraphQL mutations publish `export.run` directly to the queue.
5. Queue publish ACLs cover many services; the worker trusts `isAdmin` in the message.
6. The worker uses a DB credential able to read every tenant.
7. Approval Service does not bind approvals to destination or row counts.
8. Users receive `export-admin` for 30 days just to resolve a 2-hour ticket.
9. Managers approve 200 requests/day; many happen within seconds.
10. Push MFA fires repeatedly even after the user already completed step-up for the same valid action.
11. Users missing pushes can call the helpdesk to get MFA disabled.
12. Support shares one privileged account and uses unaudited impersonation.
13. On Policy Service timeouts, `allowOnError=true` activates automatically.
14. Signed URLs have long TTLs and ignore recipient/access limits by classification.
15. Workers can start after an approval has already expired.
16. Users can replay the same approval to generate multiple reports with no idempotency.
17. Retries after provider timeouts generate new command IDs.
18. UI reports “cancelled”, yet the worker keeps processing.
19. Security logs record only `HTTP 200/403` without actor, tenant, approval, or outcome.
20. CI hotfixes use a deploy account that skips PR reviews and policy scans.
21. Admins can disable auditing in the very same console where they grant permissions.
22. Nobody monitors break-glass rights; some grants linger for months.
23. Legitimate users complain approvals are slow, taking screenshots and copying data into spreadsheets.
24. An export affecting 10,000 records only prompts “OK?”.

### 32.2. Design Tasks

1. Draw a **trust-boundary graph** covering UI/API/GraphQL/CLI/queue/helpdesk/CI paths.
2. List **at least 15 bypass paths** and categorize root causes: human factors, implementation, permissions, availability, or governance.
3. Define invariants: users cannot export outside tenant/ACL; only intent/resource-matched approvals apply; workers require valid grants.
4. Define **risk tiers** for read, share, export-bulk, role grant, delete, and emergency maintenance.
5. Design a workflow letting legitimate users export scoped reports without requesting super-admin.
6. Design an **approval record** binding actor/action/resource/destination/TTL/single-use and SoD.
7. Design step-up grants with session/actor/action binding, MFA fatigue defense, and safe recovery.
8. Propose **request-access/escalation** when managers are away and SLAs must be met.
9. Design break-glass JIT with incident/approval/audit/expiry/review, including when the PDP is unavailable.
10. Route REST v1, GraphQL, and CLI through a **shared domain PEP**; make worker execution recheck grants.
11. Design transactions/idempotency for approval consumption, job creation, and provider retries.
12. Protect DB/object storage with workload IAM and resource scoping, not service guards alone.
13. Design audits for actor/approver/executor/decision/outcome and reconciliation for unapproved business effects.
14. Propose 12 negative tests, 8 positive tests, and three fault-injection checkpoints.
15. Design a usability study measuring time-to-export, approval latency, false-denials, MFA fatigue, and workarounds.
16. Write an ADR comparing “UI-only fixes”, “strict MFA everywhere”, and “shared domain controls + risk-based UX + JIT”, explaining trade-offs.

### 32.3. Architectural Solution Outline

**Protected flow:**

```text
Request (verified actor)
  → resolve server-side project/resource scope
  → function + resource AuthZ
  → derive risk tier, bounded data/egress budget
  → obtain approval if required, bound to canonical intent
  → obtain step-up if required, short-lived and action-bound
  → atomic idempotency + approval claim + durable job/outbox
  → worker verifies workload identity + scoped job grant
  → data API/storage enforce least privilege
  → audit decision, execution, output and download
  → expire link/grant, allow authorized status/cancel/reconciliation
```

**Workflow/UX:** Users understand why approval is required and see current status; scoped project/action access requests exist, along with ways to narrow scope to lower risk, audited escalation channels, and pre-built MFA recovery. Warnings surface at sensitive decisions rather than every action.

**Human factors:** Managers avoid reviewing 200 identical low-risk requests where policy allows narrow preapproval; sensitive exports still demand independent approval per risk policy. Support abandons shared accounts in favor of audited impersonation sessions restricted from privilege changes/exports.

**Backend:** Client `approved/mfaPassed/isAdmin` flags carry zero authorization weight. REST/GraphQL/CLI share domain use cases, workers verify grants at execution, and DB/object storage isolate tenants and workloads. Queue messages never prove authorization merely by arriving on internal topics.

**Failure modes:** PDP/approval outages never fail open; emergency recovery follows dedicated policy. Worker timeouts never mint new provider keys for the same intent; unknown outcomes enter reconciliation. Cancel signals propagate to workers/DB/providers where contracts support them.

**Metrics:** Beyond reducing 403 counts, track **business effects lacking authorization evidence, override events, approval SLA, false denials, completed legitimate exports, and break-glass expirations**—without logging raw PII/secrets.

### 32.4. Advanced Questions

If legal hold or data residency forbids exporting outside a region, should an emergency admin be permitted to override it? The answer must come from **actual policy and authority**, never assuming “emergency means all permissions”. Certain **hard constraints cannot be overridden**, requiring appropriate tooling to recover inside permitted boundaries.

If policy strictly requires **halting workers whenever a principal is revoked**, define how running jobs stop, signed URLs are revoked, and already-transmitted bytes with external providers are reconciled. You cannot guarantee recalling data once a recipient has saved a copy.

## 33. Sample Architecture Decision Record (ADR)

```text
ADR-137: Secure Workflow Without Unauthorized Bypass Paths

Context:
- Multi-tenant SaaS supports bulk exports, role changes, deletions,
  support impersonation, CLI/GraphQL, async workers, and CI/CD.
- UI already prompts MFA/approvals, yet backend trusts client flags,
  uses shared privileged credentials, and leaves legacy API routes open.
- Legitimate users suffer slow approvals, MFA fatigue, overly broad
  roles, or missing recovery; shadow workflows have emerged.
- Policy/approval/audit outages can trigger unsafe fail-open behavior.

Goals:
- No sensitive side effect can skip function/resource PEPs,
  mandatory approval/step-up, grant scopes, or domain constraints
  via alternate entry points.
- Legitimate tasks succeed in a clear, accessible workflow with
  scoped access requests and escalation paths.
- Exceptions/break-glass carry authority, TTL, impact bounds,
  independently protected audits, and post-hoc review.
- Full evidence exists for actors, approvals, executors, decisions, outcomes.

Decision:
- Enforce a server-owned policy/use-case boundary across REST,
  GraphQL, mobile, CLI, jobs, and internal services; UI guides
  users only and is never the sole enforcement boundary.
- Derive verified principals and resource owners/tenants from authn and
  authoritative stores; ignore client-supplied approved/mfaPassed/isAdmin/
  priority or tenant claims.
- For high-risk actions, store approvals as authoritative records binding
  issuer, actor, approver, scope, canonical intent, destination, TTL,
  and single-use semantics where required.
- Bind step-up grants to actor/session/action/resource/freshness;
  build recovery and accessible alternatives with proofing and auditing.
- Workers use workload identities, scoped job grants, execution-time
  enforcement, and data-layer IAM; eliminate DB admin credentials.
- Persist approval consumption, job reservations, and audit intents
  atomically where possible, backed by idempotency/outbox/reconciliation.
- Enforce tenant/resource constraints, version/TOCTOU checks, rate/cost
  limits, and risk-matched signed-link TTLs at data/API boundaries.
- Default to least privilege, private resources, bounded exports, and
  expiry; provide request-access UX, safe errors, status, cancel,
  and policy-governed escalation.
- Break-glass/JIT requires case ID, owner, scope, TTL, bounded actions,
  independent audit, approval/post-review, and auto-revocation.
- Never auto-fail-open when PDP/approval/audit are unavailable; apply
  risk-tiered failure policies and bounded approved emergency paths.
- Govern policies, feature flags, CI/CD deploys, IAM, and retention
  through protected control planes, reviews, and runtime drift detection.
- Monitor bypass attempts and business effects missing PEP evidence;
  track false denials, task completion, and approval latency alongside.
- Require usability/accessibility tests, security negative tests,
  concurrent approval tests, and fault injection as rollout gates.

Options Not Chosen:
- UI-only button hiding, tooltips, or client-side validation.
- Turning up generic MFA/approvals everywhere without backend fixes.
- Granting long-lived tenant.admin rights to export a few records.
- Giving support broad shared credentials for quick fixes.
- Enabling allow-all on PDP timeouts or disabling audits in outages.
- Leaving v1/CLI direct paths untouched while fixing only REST v2.
- Counting confirmation screens as proof of enforcement.

Trade-offs:
- Higher engineering investment for shared domain authz, job-grant
  lifecycles, policy-as-code, data constraints, audits, and testing.
- High-risk operations may take longer due to approval/step-up;
  requires managing SLAs and valid escalation paths.
- Stricter failure modes may pause sensitive tasks during
  PDP/approval/audit outages.
- UX research, accessible recovery, and support tooling add cost,
  yet reduce workarounds, over-broad grants, and incident load.
- In-flight revocation and external provider outcomes cannot always
  roll back cleanly, requiring explicit semantics and reconciliation.

Acceptance Criteria:
- Direct API/GraphQL/CLI/queue and legacy routes cannot bypass domain PEP.
- DENY on any entry point emits zero unauthorized DB mutations, jobs,
  files, or external provider side effects.
- Self-approval, stale/mismatched approvals, wrong tenant/destination,
  forged MFA flags, and expired job grants are rejected.
- Concurrent claims never reuse one-time approvals or duplicate
  logical effects.
- Compromised workloads hold zero DB/root privileges beyond job scope.
- PDP/approval outages never widen permissions; break-glass stays within
  approved scope and TTL with independent evidence.
- Sensitive operations audit actor/approver/executor/decision/outcome;
  missing evidence triggers alerts.
- Legitimate low-risk tasks finish smoothly; high-risk flows provide clear
  access requests, step-up, approval, status, and cancellation.
- Support recovery never relies solely on potentially compromised factors;
  impersonation never spoofs user actions and stays bounded.
- Policy/CI/IAM edits undergo review, runtime drift alerting, and
  rollbacks that never reintroduce bypasses.

Residual Risks:
- Authorized actors can still abuse privileges within scope; requires
  quotas, least privilege, anomaly detection, and human review.
- Insiders administering multiple trust domains may tamper with
  policy/evidence; effective SoD and independent audits remain vital.
- Risk-based UX/identity proofing has false positives/negatives; needs
  appeals, calibration, and privacy guardrails.
- External side effects like outbound data transfers may be irreversible
  once sent; enforce pre-checks and bound destinations/TTLs.
- Service downtime may delay sensitive operations; never justify
  system-wide fail-open behavior by default.
```

## 34. Review Checklist for Workflows Resistant to Control Bypass

### 34.1. Business Purpose and Preconditions

- [ ] Target operations/actions and protected business/security invariants are defined.
- [ ] Threat model covers insiders, under-privileged callers, compromised workloads, support, admins, and CI/CD.
- [ ] Data/resources, tenant/ownership, classifications, and downstream side effects are inventoried.
- [ ] **All** entry points are enumerated: web, mobile, REST, GraphQL, RPC, CLI, queue, cron, admin console, webhooks, migrations, offline sync.
- [ ] Every execution path has a PEP or proven data-boundary denial without policy.
- [ ] **UI guidance** is cleanly separated from server/worker/resource **authorization enforcement**.
- [ ] Approved emergency exceptions are distinguished from policy-violating bypasses.
- [ ] Controls have owners, review cadences, security objectives, and documented residual risks.

### 34.2. Identity and Authorization

- [ ] Actors come from verified authentication context; never trust unverified headers/tokens.
- [ ] Workload executors hold distinct identities with explicit audience/action/tenant scopes.
- [ ] Both function-level and resource/tenant-level permissions are enforced.
- [ ] Domain command handlers forbid callers from supplying `isAdmin`, `approved`, `mfaPassed`, or policy outcomes.
- [ ] Resource owners/tenants resolve from authoritative stores, not solely URLs/bodies.
- [ ] Job grants specify issuer, subject, audience, action/resource scope, TTL, and revocation semantics.
- [ ] PEPs execute at commit/execution time or use explicitly policy-defined delegated capabilities.
- [ ] Policy caches/authz attributes enforce versioning and sensitivity-matched TTL/invalidation.
- [ ] Self-approval, separation of duties, and approver authority are verified server-side.
- [ ] Role inheritance, shared credentials, and impersonation are reviewed for effective privileges.

### 34.3. Approvals, MFA, and Exceptions

- [ ] Approvals bind actor, approver, tenant, action, resource, canonical intent/destination, and TTL.
- [ ] Payloads modified post-approval cannot reuse old approvals outside scope.
- [ ] One-time approval claims execute atomically; concurrent duplicates never multiply effects.
- [ ] Approval states cleanly distinguish REQUESTED/APPROVED/REVOKED/EXPIRED/CONSUMED.
- [ ] Step-up assertions come from trusted auth authorities, binding actor/session/purpose/expiry and method assurance.
- [ ] MFA fatigue, prompt bombing, and accessible recovery follow risk policy.
- [ ] Helpdesk recovery never relies solely on a factor suspected of compromise.
- [ ] Support impersonation enforces named agents, case IDs, scopes, TTLs, restrictions, and audits.
- [ ] Break-glass enforces incident purpose, identity, grant TTL, owner, SoD, non-overridable limits, and post-review.
- [ ] Exceptions never auto-renew forever; enforce self-expiry/review and in-flight job reconciliation.
- [ ] Admins cannot self-disable audits/retention or alter all policies without independent evidence.

### 34.4. UX and Human Factors

- [ ] Legitimate users have a viable work path meeting real needs, not merely DENYs.
- [ ] Request-access UI proposes **least privilege** with clear owners and approval paths.
- [ ] Approvals define SLAs, status visibility, cancellation, and controlled escalation.
- [ ] Warnings appear only on risky actions rather than pointlessly on every click.
- [ ] Confirmations display actor, target, tenant, classification, recipient/destination, and scoped real impact.
- [ ] Messages for unauthorized resources never reveal internal names, owners, or rules.
- [ ] Consistently distinguish 401, 403/404, approval pending, step-up needed, PDP unavailable, and unknown outcomes.
- [ ] Accessible alternatives and MFA recovery are pre-engineered without becoming control-skip paths.
- [ ] Task completion time, false-denials, approval latency, and workaround signals are measured ethically/privately.
- [ ] Users are never nudged to request super-admin or share credentials for small tasks.

### 34.5. Technical Enforcement and Data Boundaries

- [ ] UI is merely affordance; REST/GraphQL/CLI share domain enforcement policies.
- [ ] Direct internal gRPC/queue paths still verify workload identity/authorization.
- [ ] Legacy versions, backdoors, and maintenance tools provide no bypass paths.
- [ ] Workers verify job grants at execution rather than trusting message fields or stale enqueue ALLOWs.
- [ ] DB queries, row-level policies, and IAM constrain tenants, workloads, and object prefixes.
- [ ] Sensitive changes use conditional commits, optimistic locking, or transactions against TOCTOU.
- [ ] Idempotency and approval consumption guard retries, concurrency, and double-submits.
- [ ] External side effects have stable business IDs/reconciliation when timeouts leave outcomes unknown.
- [ ] DLP, destinations, egress, and signed URL scopes/TTLs match data risk.
- [ ] Quotas, concurrency caps, and bounded queues stop authorized callers from exhausting resources.
- [ ] Cancellation and undo semantics reflect real impact rather than UI state alone.
- [ ] Previews and final commits share scope via re-evaluation or consistent snapshots.

### 34.6. Errors, Availability, and Control Planes

- [ ] PDP/Approval/AuthN faults never default to ALLOW for privileged operations.
- [ ] Mandatory audit store failures use durable/strict receipts or halt actions per risk policy.
- [ ] Error responses never misreport UNKNOWN operations as FAILED, triggering fresh duplicate retries.
- [ ] Emergency modes use pre-approved, bounded, monitored fallbacks.
- [ ] Policy versions, deploys, feature flags, and runtime config are governed and audited.
- [ ] CI/CD has no direct deploy routes skipping mandatory gates.
- [ ] Changes to IAM/KMS/retention/approval policies require SoD, review, and control-plane evidence.
- [ ] Safe versioned rollbacks exist instead of `DISABLE_SECURITY=true`.
- [ ] Audit logs exclude raw access tokens, documents, secrets, and signed URLs.
- [ ] Missing PEP/audit coverage gaps are surfaced by reconciliation and alerts.

### 34.7. Testing, Operations, and Continuous Improvement

- [ ] Negative tests prove **zero side effects** when permissions, tenant, approval, or step-up are missing.
- [ ] Tests cover direct API/GraphQL/CLI/queue/legacy paths, not only UI click paths.
- [ ] Tests validate approval scope/TTL/one-time use/SoD and concurrent claims.
- [ ] Tests validate worker execution post-revocation/expiry and wrong-audience job grants.
- [ ] Fault-injection tests cover PDP outages, audit outages, worker crashes, timeouts, and unknown provider outcomes.
- [ ] Tests validate break-glass expiry, support recovery/impersonation, and inability to disable audits.
- [ ] Policy versions carry regression tests and drift monitoring.
- [ ] Positive tests verify legitimate low-risk/high-risk tasks succeed without false blocks.
- [ ] Real-world usability and accessibility tests run alongside security tests.
- [ ] Metrics separate bypass attempts, false denials, approval turnaround, MFA fatigue, exception usage, and business outcomes.
- [ ] Incident runbooks both close bypasses and fix the workflow issues causing workarounds.
- [ ] ADRs capture chosen options, rejected alternatives, trust boundaries, trade-offs, and residual risks.

## 35. Self-Assessment Questions

1. Why is “forcing users through a wizard” insufficient to stop direct API calls?
2. How does a security control differ from UI guidance and disabled buttons?
3. What is a PEP, and where should PEPs sit for asynchronous export jobs?
4. How does a bypass differ from an approved exception or break-glass path?
5. Name three reasons legitimate users create shadow workflows.
6. Why can adding MFA and approvals indiscriminately make real-world security worse?
7. What does it mean to design “a right path easier to use than workarounds”?
8. Distinguish function-level authorization from resource/tenant-level authorization.
9. Does a `tenantId` in the URL prove a resource belongs to that tenant?
10. Why must backends never trust `approved=true` in the request body?
11. Which fields should a scoped approval bind to?
12. Why cannot an approval for 100 documents be reused to export 10,000 documents?
13. When two requests claim a single-use approval concurrently, what must be atomic?
14. Is separation of duties guaranteed merely by hiding the requester in the approver’s UI?
15. Does successful MFA automatically grant `export-bulk` permission?
16. Why must step-up assertions bind actor, session, action, resource, and freshness?
17. What techniques curb MFA fatigue while keeping necessary assurance?
18. Which social engineering risks must MFA-loss recovery workflows block?
19. Why should permission requests propose least privilege instead of full admin?
20. When approval queues lag, what should teams fix rather than turning off approvals?
21. What TTL, scope, incident, and audit limits might break-glass require?
22. Why should emergency access never permit deleting logs or overriding all hard limits?
23. How does fail-secure differ from fail-open during PDP timeouts?
24. When the Policy Service is down, how can availability be preserved without granting unlimited rights?
25. Why must `DENY` or `403` responses still be verified for business side effects?
26. If REST v2 is secure while REST v1 stays open, does the system meet requirements?
27. Why do GraphQL resolvers, CLIs, and webhooks also need domain authorization?
28. Is a queue message containing `isAdmin=true` proof of authorization? What else is needed?
29. How do actor, approver, and executor differ in a report/export job?
30. When a user is revoked between enqueue and execution, what must policy clarify?
31. What is TOCTOU, and how do conditional DB updates help mitigate part of it?
32. Why can a stale `ALLOW` cache become a bypass?
33. Why do signed download URLs require appropriate scope, TTL, and revocation?
34. What accountability losses stem from shared admin accounts?
35. Which identities must support impersonation log to avoid spoofing user actions?
36. Why is the helpdesk an authorization boundary rather than merely a support desk?
37. Where is the flaw if CI/CD enforces branch protection yet allows direct token deploys?
38. Why does “security tests passed on the PR” not prove deployed artifacts cleared all gates?
39. Which steps can emergency hotfixes streamline and which controls must stay?
40. What confirmations and approval scoping does an irreversible operation require?
41. Why does an “Are you sure?” dialog on every action devolve into control theater?
42. How can you help users fix permission errors without leaking groups, ACLs, or resource existence?
43. Why can retrying with a new key after a provider timeout multiply side effects?
44. When a user clicks Cancel while the worker keeps running, which control is missing?
45. How do quotas and concurrency guardrails reduce bypass/abuse of valid workflows?
46. Which metrics measure real security controls rather than mere user click counts?
47. Which metrics reveal that the primary workflow is too hard and driving workarounds?
48. Why observe both bypass paths and task success / false denials?
49. How can authorization decision logs be reconciled against business side effects?
50. How do tampered, deleted, or missing logs undermine bypass verification?
51. How do you test direct API paths when the UI hides the export button?
52. When testing concurrency on single-use approvals, what must you assert beyond HTTP status?
53. Why are integration tests across DB/worker/provider more important than a `canExport()` unit test?
54. If legitimate users repeatedly request super-admin for small tasks, what architecture should change?
55. During rollout, why should you never roll back by disabling AuthZ globally?
56. Should a risk-based workflow trust every device/IP score to grant permissions automatically?
57. How could a workflow preview 200 documents yet commit 700 documents?
58. Why must recovery capabilities be designed from the start rather than waiting for an incident?
59. Upon discovering a bypass, why is patching only the UI usually insufficient?
60. In an ADR, what invariants, threat boundaries, trade-offs, and residual risks make controls both secure and usable?

**Takeaway:** Avoiding **workflows easy to bypass controls** combines **human factors** with **secure architecture**. Multi-screen flows, checkboxes, or warnings are insecure if APIs, CLIs, queues, or workers can still emit side effects without passing an **action- and resource-accurate PEP**. Provide **usable legitimate paths**, least privilege, risk-based approvals/MFA, and scoped/expiring/audited recovery and break-glass; simultaneously enforce at server, worker, and data boundaries, reject client flags, and handle TOCTOU/retries/failures per policy. **Measure both legitimate work completion and bypass resistance**, and prove with negative integration tests that unauthorized actions truly **cause zero side effects**—rather than merely displaying a secure-looking UI.
