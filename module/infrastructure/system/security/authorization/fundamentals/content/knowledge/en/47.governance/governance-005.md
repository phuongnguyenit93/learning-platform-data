# Risk acceptance: Controlled acceptance of authorization risk

An organization discovers that part of its authorization system falls short of desired standards. Engineering proposes "temporarily accepting the risk" to keep operations running. That statement carries governance value only when it specifies **which risk**, **who is affected**, **what protections remain**, **who has authority to decide**, **until when**, and **what triggers re-evaluation**.

If "risk accepted" is used as an excuse to skip tenant, owner, or object-level checks, a technical defect can become a **BOLA/IDOR** or cross-tenant vulnerability. Risk acceptance is a **decision to take accountability for residual risk**, not an `ALLOW` effect in the authorization engine.

This lesson belongs to the **Governance** chapter of the **SECURITY_AUTHORIZATION_FUNDAMENTALS** module. Learners combine risk governance with the **subject–action–resource–context** model, RBAC/ABAC, object- and tenant-level permissions, server-side enforcement, policy management, auditing, and testing bypass paths.

## 1. What risk acceptance is—and is not

**Risk acceptance** is an authorized decision allowing an organization **temporarily or within a defined scope** to bear a level of **residual risk** after evaluating the risk, existing controls, and treatment options.

Appropriate example to consider: access-denial audit events in a low-risk flow arrive on a monitoring dashboard with slight delay for a brief window, while **still being durably recorded** and triggering alerts if lag crosses a threshold. The organization can evaluate the delayed-detection risk, set a remediation deadline, and approve a bounded operational exception.

Example **that must never be legitimized with an "accepted" label**: an API allows an editor to modify another user's document in another tenant simply because the PDP service failed to respond. Here **basic authorization boundaries have collapsed**; you must block the operation, isolate the failure path, and fix it—never use a risk record to turn `DENY` into `ALLOW`.

### Commonly confused concepts

| Concept | Question to answer | Example |
|---|---|---|
| **Threat** | What could cause harm? | Caller uses another user's document ID |
| **Vulnerability/control gap** | What weakness lets the threat occur? | Repository update omits `owner_id` check |
| **Inherent risk** | What is the risk before existing controls? | Potential unauthorized edits across multi-tenant data |
| **Compensating control** | What alternative measure reduces likelihood/impact? | Scoped SQL + negative integration tests |
| **Residual risk** | After verifiable controls, what risk remains? | Delayed visibility of deny events |
| **Risk acceptance** | Who agrees to bear residual risk under what conditions? | Owner approves audit-delay risk within a timebox |
| **Policy exception/waiver** | How is a specific control requirement temporarily unmet? | Audit delivery SLA unmet, backed by approved waiver |
| **Authorization decision** | May the subject perform the action on the resource? | PDP returns `ALLOW` or `DENY` |

**Risk acceptance is a governance record**, whereas `ALLOW/DENY` is the runtime outcome of policy enforcement on a request. The two do not substitute for one another.

## 2. Why is risk-acceptance governance needed for authorization?

In real systems, improving authorization faces practical constraints: legacy ACL data not yet normalized, incremental service-by-service policy engine migrations, membership sync lag, missing telemetry in legacy flows, or tools lacking desired controls.

You cannot claim every risk is eliminated overnight. Nor can you let every team mark "accepted" and walk away from accountability. A clear workflow ensures you:

1. Never hide **active vulnerabilities** behind "we already know about it."
2. Identify who holds business accountability for impacts on data and users.
3. Weigh immediate remediation, pausing a feature, narrowing scope, changing architecture, or accepting residual risk.
4. Force exceptions to carry **scope, expiration, monitoring conditions, and a stop point**.
5. Preserve evidence for audits, incident investigations, compliance reviews, and learning from past acceptances.
6. Prevent endless "renewals" from turning temporary compromises into a weaker de facto standard.

A risk-acceptance decision **never erases** legal, contractual, personal-data protection, or mandatory security requirements. If it exceeds authority or conflicts with regulations, escalate to authorized leadership/legal and potentially halt the affected business flow.

## 3. Choose risk treatment options—do not default to accepting

Before requesting acceptance, teams should present alternatives:

| Strategy | Meaning | Authorization example |
|---|---|---|
| **Avoid** | Stop performing the risky activity | Temporarily disable exports from an endpoint lacking object-level checks |
| **Mitigate** | Add controls to cut likelihood or impact | Fix scoped queries, PEP, tenant/owner tests |
| **Transfer/share** | Arrange sharing financial/operational impact with another party where suitable | Insurance or managed service; never transfers core security accountability |
| **Accept** | Bear residual risk within authority and bounds | Accept controlled audit-dashboard lag |
| **Contain/stop pending remediation** | Block access paths or narrow scope while fixing | Disable high-risk actions when PDP/PIP cannot verify permissions |

A better option than "leaving the hole open" is often **reducing the functional surface**. For example, if ACLs cannot yet be applied to a batch export endpoint, temporarily disable batch export while keeping protected single-object reads running. Losing one feature is often a reasonable price compared to a data breach.

**Do not confuse transferring financial risk with permission to allow unauthorized access.** A third party covering part of the damages does not alter the organization's duty to enforce authorization.

## 4. Minimum boundaries that cannot be "accepted" by dropping guards

In this authorization module, certain invariants must be protected even under a risk acceptance:

~~~text
No verified principal        -> do not grant rights requiring authentication
No active tenant membership  -> do not self-grant tenant resource access
Resource tenant mismatch     -> never cross tenant boundaries
Missing required attributes  -> never default to ALLOW
PDP/PIP unavailable          -> never fail open automatically
DENY decision                -> PEP executes no business mutation
No permission for action     -> never infer permission from another action
~~~

**These are secure-design invariants taught in the module**, not claims that every system must use identical HTTP statuses, the same RBAC, or never have a public flow. Genuinely public resources are governed by an **explicit public policy**, not an exception skipping the PEP.

Limits on an acceptance record:

- Never grant extra privileges to a principal in IAM/RBAC simply by setting `accepted`.
- Never let developers use a `skipAuthorization` flag because a ticket was approved.
- Never convert a PDP error into `ALLOW`.
- Never apply tenant A's risk acceptance to tenant B without separate assessment, authority, and scope.
- Never silently alter permissions via caches, workers, or alternate APIs.

If an actual **authorization policy change** is needed, treat it as a separate **policy change**: specified, reviewed, tested, deployed, and audited as a security change. Risk acceptance is not a shortcut around that process.

## 5. Risk assessment tied to subject–action–resource–context

An assessment stating only "there is an IAM bug" is too vague. Document:

| Dimension | What to record | Example |
|---|---|---|
| **Subject** | Which users, roles, groups, service principals, tenant memberships | Active editor in tenant A, export worker |
| **Action** | Read, update, delete, share, export, grant permission | `document.read`, `document.update` |
| **Resource** | Data type and scope; affected assets | Private document, report, object storage |
| **Context** | Tenant, owner, status, ACL, assurance, time, environment | Staging only? Draft only? Tenant A only? |
| **Trust boundary** | Gateway, service, worker, PDP/PIP, repository, cache | Service trusting a client-sent header |
| **Failure/abuse path** | Steps producing impact | Swapping ID → API updates another user's record |
| **Exposure** | Who can trigger it? Frequency/conditions? | Internet, internal network, or CI pipeline |
| **Impact** | Confidentiality, integrity, availability, compliance | PII exposure, data loss, wrong role |
| **Existing controls** | Which **proven** controls are currently active? | SQL tenant scope, alerts, audit |
| **Residual uncertainty** | What remains unknown? | Worker retry behavior during failover untested |

For instance, `GET /tenants/A/documents/{id}` might safely read a document while `/export` reuses `{id}` without checking the owner. Risk cannot be assessed by service name alone: examine **each actual entry point and action**.

### Inherent risk vs. residual risk

A likelihood × impact matrix can help prioritize. An **illustrative** scale:

| Level | Likelihood | Impact |
|---|---|---|
| 1 | Rare, requires special conditions | Minor impact, easy recovery |
| 2 | Unlikely, limited scope | Disruption or low-sensitivity data |
| 3 | Possible in certain scenarios | Significant disruption or data impact |
| 4 | Easy to trigger in realistic conditions | Severe impact across multiple users/tenants |
| 5 | Very easy or already observed recurring | Critical/irreversible consequences |

For example, an initial risk rated likelihood 4, impact 5—scoring 20 under this **illustrative ordinal multiplication**—may be re-evaluated after verified controls are applied. **Scores are not scientific probabilities**; never conclude "20 means 20% probability" or use an average score to mask catastrophic impact.

Data sensitivity, tenant scope, exploitability, presence of bypass paths, detection speed, exposure duration, and regulatory limits all shape the assessment. When evidence is weak, note **uncertainty/confidence** rather than assuming low likelihood.

## 6. Required fields in a risk acceptance record

A minimal template:

| Field | Meaning |
|---|---|
| `riskId` | Stable ID for lookup |
| `title` / `description` | Specific description of the control gap |
| `scope` | Service, environment, tenant/resource/action, relevant versions |
| `threatScenario` | Testable harm scenario |
| `assets/dataClassification` | Data and sensitivity level |
| `inherentRisk` | Risk prior to controls |
| `existingControls` | Current controls and operational evidence |
| `compensatingControls` | Compensating controls, owners, verification sources |
| `residualRisk` | Remaining risk being accepted |
| `riskOwner` | Person accountable to the business for the risk |
| `approvals` | Approvers/tiers per authority |
| `acceptedAt` / `expiresAt` | Acceptance and expiration timestamps |
| `reviewAt` | Re-assessment date prior to expiration |
| `remediation` | Owner, ticket, milestones, and closure criteria |
| `triggers` | Events requiring stop/escalation/re-evaluation |
| `monitoringEvidence` | Metrics, dashboards, audits, or reports |
| `status` | Proposed, accepted, expired, revoked, remediated |
| `decisionRationale` | Why alternative options are unsuitable |

A record lacking an **accountable owner, expiration date, and exit plan** is generally not controlled risk acceptance; it is merely logging that a problem exists.

**Scope is especially critical.** "Accept missing audit" differs dramatically from "accept up to 10 minutes of dashboard delivery lag for low-risk deny events in environment X while events remain durably written."

## 7. Who has authority to accept risk?

Risk acceptance requires clear authority and **separation of duties**:

| Role | Appropriate responsibility |
|---|---|
| **Engineering / control owner** | Identify root cause, control effectiveness, fix timeline, and evidence |
| **Risk owner / business owner** | Accountable for business impact and deciding within authority limits |
| **Security / risk function** | Validate scenario, measure residual risk, require controls and monitoring |
| **Data owner / privacy / legal** | Evaluate sensitive data and contractual/legal duties where applicable |
| **Authorized approver** | Approve or reject per published risk policy |
| **Implementer / release owner** | Execute remediation; never self-expand exception scope |
| **Independent reviewer / audit** | Inspect evidence, expirations/renewals, and process compliance |

Sample rule: the person who discovered or wrote the code **cannot self-accept** a vulnerability they introduced. An approver lacking authority over tenant B data also cannot accept impacts affecting tenant B.

**"Security is aware" does not equal "the risk owner approved."** Distinguish consulted parties, proposers, and final acceptors. If risk exceeds delegated thresholds, escalate; never split tickets to artificially lower severity.

## 8. Lifecycle workflow for risk acceptance

~~~mermaid
flowchart TD
    A[Control gap detected] --> B[Define scope and threat scenario]
    B --> C[Assess inherent risk and existing controls]
    C --> D{Can fix / mitigate / avoid immediately?}
    D -->|Yes| E[Remediate or isolate risk]
    D -->|Not yet| F[Assess residual risk and mandatory obligations]
    F --> G{Within tolerance & proper authority?}
    G -->|No| H[Escalate / disable feature / fix]
    G -->|Yes| I[Propose timebox + compensating controls]
    I --> J{Independent review and approval?}
    J -->|Rejected| H
    J -->|Approved| K[Register + deploy controls + monitoring]
    K --> L{Trigger, expiry, or scope change?}
    L -->|Yes| M[Reassess / revoke / remediate]
    L -->|No| N[Periodic review until closure]
    N --> L
~~~

### Step 1 — Detect and record

Sources include penetration tests, policy diffs, audits, incidents, CI security tests, IAM reviews, `403/404` monitoring, or PEP/PDP reviews. Record reproduction steps in **authorized environments**; avoid putting live tokens, real customer data, or unauthorized exploit instructions in the risk register.

### Step 2 — Determine real impact

Identify affected data and entry points, distinguishing security defects from observability/availability gaps. For instance, authorization decisions remaining accurate while audit logs reach dashboards slowly is a **detection/evidence** risk, not automatically an **unauthorized access** risk.

If unauthorized access has already occurred, handle the **incident** in parallel; never use a retroactive acceptance record to substitute for investigation, notification, or required fixes.

### Step 3 — Choose verifiable compensating controls

Compensating controls must reduce risk via a concrete mechanism, such as a durable outbox, scoped repository, read-only isolation, monitoring, and alerting. "The team will be more careful" is not a sufficiently clear technical control for high risks.

Each control requires an **owner**, verification method, failure conditions, and behavior when dependencies fail.

### Step 4 — Obtain authorized approval

Approval level follows risk appetite and internal delegation. Require verifiable decisions/signatures capturing timestamp, rationale, assessment, and applicability conditions. Adding an approver's name inside a file controlled by the requester does not prove approval.

### Step 5 — Monitor and close

Post-approval, track expiration, triggers, remediation actions, renewal counts, and residual risk. Upon expiration, the exception ceases to be valid; the system must **stop relying on the exception**, escalate, and apply appropriate safeguards.

Never auto-close tickets merely because a dashboard reports no new errors. Require remediation evidence, regression tests, and accountable sign-off.

## 9. Case study: Time-bounded acceptance of audit event delivery lag

An authorization service emits `authorization.decision` events for document reads. Events are written to a **durable outbox** in appropriately guaranteed storage before forwarding to an audit/search system. Under heavy load, the dashboard may receive events slowly; authorization enforcement must stay accurate.

**Hypothetical scenario**, not an actual approval:

- Scope: `document.read` in a defined environment; excludes `admin.grant`, ownership transfers, tenant deletion, or high-risk actions.
- Gap: the dashboard occasionally receives **DENY events** slower than internal targets.
- Threat: on-call staff detect ID or tenant enumeration attempts later than desired.
- Existing controls: PEP/PDP still block DENYs, DB enforces tenant/owner scope; events are durably written with count checks and replay capability.
- Compensating controls: queue-age metrics, threshold alerts, outbox-to-sink reconciliation, on-call runbook, and never dropping undelivered events.
- Excluded scope: high-risk permission changes with mandatory auditing; if durable recording cannot be guaranteed for those, halt the action or use appropriate transactional mechanisms.
- Acceptance window: defined start date, review date, expiration date, and engineering tasks to fix throughput/backpressure.

### Illustrative timeline

~~~text
D0:  Audit sink delivery lag detected.
D1:  Verified source-of-truth events intact, PEP not bypassed.
D2:  Control owner deploys queue-age alerts and dashboard.
D3:  Risk owner reviews record and conditionally approves within authority.
D7:  Review telemetry and pipeline fix progress.
D28: Expiration; prove fix or re-assess through a fresh workflow.
~~~

If the durable outbox fails to write, events are lost, cross-tenant data surfaces, or unauthorized actions appear, these are **mandatory triggers** for immediate reassessment without waiting for D28.

### Why might this be a valid risk acceptance?

Because it defines a **detection-time residual risk**, requires no widening of `ALLOW` permissions, has measurable compensating controls, and has a remediation deadline. The organization must still check compliance obligations per event type and real outbox durability. If regulations mandate shorter delivery bounds, an exception violating those bounds cannot be accepted.

## 10. Counter-example: "Accepting" a BOLA/IDOR API bug

Consider the endpoint:

~~~http
PATCH /tenants/A/documents/doc-bob
Authorization: Bearer <token-for-alice>
Content-Type: application/json

{"title":"Overwritten"}
~~~

The gateway authenticates Alice as an active editor of tenant A, yet the service runs:

~~~sql
UPDATE documents
SET title = $1
WHERE id = $2;
~~~

Even though Alice does not own Bob's document, the query can update it because **owner and tenant guards are missing**. This is an object-level access vulnerability. **Never request risk acceptance to keep allowing this operation in production** simply because "expected exploit frequency is low."

How to handle:

1. Block or disable the defective update path until trusted controls exist.
2. Add a service PEP evaluating **subject–action–resource–context** from authoritative sources.
3. Constrain tenant/owner/role/status/version in the repository/DB per policy to prevent TOCTOU.
4. Add negative tests: Alice editing Bob's doc, editor A editing tenant B doc, suspended user, reader role, locked resource.
5. Check other paths: batch, GraphQL, workers, exports, caches.
6. Review audit logs to check for prior impact before the fix.
7. If logged in a risk register, classify as **open or mitigating risk**, never "accepted" to mask reality.

An illustrative guarded query:

~~~sql
UPDATE documents AS d
SET title = $1,
    version = version + 1
FROM tenant_memberships AS m
WHERE d.id = $2
  AND d.tenant_id = $3
  AND d.owner_id = $4
  AND d.status = 'draft'
  AND d.deleted_at IS NULL
  AND d.version = $5
  AND m.tenant_id = d.tenant_id
  AND m.user_id = $4
  AND m.status = 'active'
  AND m.role IN ('editor', 'admin')
RETURNING d.id, d.version;
~~~

Illustrative policy: editors/admins may update only drafts they own in a verified tenant. If real policy includes ACLs, groups, delegation, or admin overrides, build and test conditions accordingly. **0 rows updated is not success.**

Key point: **risk acceptance must never be implemented as a fallback `ALLOW`** when data-protection controls lack valid evidence.

## 11. Risk acceptance vs. policy exceptions and emergency access

Three distinct scenarios:

| Scenario | Purpose | Conditions |
|---|---|---|
| **Risk acceptance** | Bear identified residual risk | Risk owner, bounds, expiration, monitoring, and evidence |
| **Control exception** | Permit a control to fall short within a defined scope | Separate waiver, safe substitute, authorized approver |
| **Authorized access exception** | Grant special access for business or break-glass | Explicit ALLOW policy, identity/step-up, narrow scope, expiry, audit |

A user may be granted `report.export` via a properly governed **temporary grant**. That is an **authorization policy/permission change**, not something implied by a risk acceptance ticket existing.

**Break-glass** also requires its own security policy: verified principal, approval/step-up when needed, TTL, exact action/scope, audit, and post-action review. Never use unbounded "emergency" accounts to skip tenant checks.

## 12. YAML risk registers: Transparent, yet holding no grant power

Below is an **internal illustrative schema defined for this lesson**, not a configuration for a PDP, Rego, Cedar, or a default feature of any Git host:

~~~yaml
riskId: AUTH-RISK-024
title: "Delayed delivery of document.read DENY events to audit dashboard"
status: accepted
scope:
  environment: production
  service: document-service
  actions:
    - document.read
  excludedActions:
    - tenant.delete
    - permission.grant
    - ownership.transfer
  dataClass: internal
scenario:
  threat: "ID enumeration activity may be detected late"
  controlGap: "Delivery lag from durable outbox to audit sink"
  inherentRisk: high
  residualRisk: low
controls:
  required:
    - "PEP/PDP deny-by-default remains active"
    - "Durable outbox records events without data loss"
    - "Queue-age alerts and event reconciliation"
    - "Does not apply to mandatory high-risk audits"
approval:
  riskOwner: "business-owner-role"
  securityReviewer: "security-risk-reviewer-role"
  approvalReference: "approval-record-024"
dates:
  acceptedAt: "2026-12-01T00:00:00Z"
  reviewAt: "2026-12-08T00:00:00Z"
  expiresAt: "2026-12-29T00:00:00Z"
remediation:
  owner: "audit-pipeline-team"
  ticket: "AUD-438"
  successCriteria: "Event delivery latency meets approved target threshold"
triggers:
  - "Event loss in outbox or sink"
  - "PDP/PEP bypasses DENY"
  - "Queue age exceeds emergency threshold"
  - "Scope expands to high-risk actions"
evidence:
  baseline: "link-to-evidence-bundle"
  monitoring: "link-to-secured-dashboard"
~~~

Role names, ticket IDs, timestamps, and risk levels are **hypothetical data**. Production systems must verify approvals via authoritative sources, signatures, or trusted events and control edits to the record. Someone allowed to edit YAML **does not automatically gain authority to approve their own risk**.

Records may live in GRC tools, issue trackers, or branch-protected repositories. If using Git, require CODEOWNERS, mandatory reviews, and history; however, **a PR approval does not necessarily equal risk-owner approval** unless explicitly defined by organizational process.

## 13. Designing state and validity for risk acceptance

A sample lifecycle:

~~~text
PROPOSED  -> UNDER_REVIEW -> ACCEPTED
       \                    -> REJECTED
        -> MITIGATING
ACCEPTED -> EXPIRED
ACCEPTED -> REVOKED
ACCEPTED -> REMEDIATED -> CLOSED
EXPIRED  -> REASSESSMENT_REQUIRED
~~~

Principles:

- **Proposed** carries no effect.
- **Accepted** holds governance validity only within approved scope, timeframe, and conditions.
- **Expired** is no longer an active exception.
- **Revoked** applies when a serious trigger occurs or an approver revokes.
- **Remediated** requires fix evidence, tests, and closure confirmation.
- **Renewal** is a fresh decision based on updated assessment, never bumping `expiresAt` while keeping an old signature.

If the risk scope changes (adding tenants, actions, resource types, or higher data sensitivity), the old record **does not automatically cover** the new scope. Changes must be reassessed and re-approved before continuing exception use.

### Do not let expiration rely solely on manual action

Tracking systems can send pre-expiry warnings, transition overdue states, and open escalation tasks. Operational responses must be pre-defined: an expired audit-lag exception might trigger a rollback, tighter controls, feature restriction, or a re-approval workflow. Never design "auto-ALLOW when accepted" and "auto-DENY when expired," as that conflates risk governance with access permissions.

## 14. TypeScript example: Checking record validity without granting access

The example below serves **only a GRC dashboard / workflow** and never participates in an API's `ALLOW/DENY` decision. Objects are loaded from a controlled registry, and approvers must be authenticated against real governance sources.

~~~typescript
type RiskAcceptance = {
  id: string;
  state: "proposed" | "accepted" | "expired" | "revoked" | "remediated";
  scope: {
    environment: string;
    service: string;
    actions: readonly string[];
  };
  approvedBy: readonly string[];
  acceptedAt: string;
  reviewAt: string;
  expiresAt: string;
  requiredControlsHealthy: boolean;
};

type GovernanceStatus =
  | "EFFECTIVE_FOR_GOVERNANCE"
  | "REVIEW_DUE"
  | "NOT_EFFECTIVE";

function assessAcceptanceRecord(
  record: RiskAcceptance,
  now: Date
): GovernanceStatus {
  if (record.state !== "accepted") return "NOT_EFFECTIVE";
  if (!record.requiredControlsHealthy) return "NOT_EFFECTIVE";
  if (record.approvedBy.length === 0) return "NOT_EFFECTIVE";

  const acceptedAt = Date.parse(record.acceptedAt);
  const reviewAt = Date.parse(record.reviewAt);
  const expiresAt = Date.parse(record.expiresAt);

  if (![acceptedAt, reviewAt, expiresAt].every(Number.isFinite)) {
    return "NOT_EFFECTIVE";
  }

  const at = now.getTime();
  if (at < acceptedAt || at >= expiresAt || acceptedAt >= expiresAt) {
    return "NOT_EFFECTIVE";
  }

  if (at >= reviewAt) return "REVIEW_DUE";
  return "EFFECTIVE_FOR_GOVERNANCE";
}
~~~

This is an **illustrative dashboard flagging function**, not a complete secure approval verifier. Production must verify approver signatures/roles, revisions, risk thresholds, full scope, triggers, and independent evidence. `approvedBy.length > 0` is **never sufficient** for real approval.

Most importantly:

~~~typescript
// WRONG: a risk acceptance record must never be used to bypass authorization.
if (riskRecord.state === "accepted") {
  return "ALLOW";
}

// RIGHT: authorization is decided solely by active policy.
const decision = await pdp.evaluate({
  subject: verifiedSubject,
  action,
  resource: trustedResource,
  context: verifiedContext
});
if (decision !== "ALLOW") throw new AccessDeniedError();
~~~

If the PDP errors or times out, the PEP must **fail closed** per contract; never read the risk register to infer a fallback `ALLOW`.

## 15. Monitoring residual risk and reassessment triggers

Post-approval, operations must measure whether residual risk stays within accepted conditions.

| Signal source | Example metric/event | Trigger |
|---|---|---|
| **Authorization decisions** | ALLOW/DENY/ERROR by action/resource type | Anomalous rates or decisions missing policy version |
| **Tenant boundary** | Cross-tenant denied attempts in tests/telemetry | Any cross-tenant ALLOW or data leak |
| **Audit pipeline** | Queue age, event mismatch, outbox backlog | Delivery exceeds threshold, dropped events |
| **Permission changes** | Grant/revoke/admin role changes | Revocation fails to take effect on time |
| **Policy lifecycle** | Version skew, policy diff DENY→ALLOW | Out-of-scope expansion or unapproved rule |
| **Exception registry** | Expiring soon, overdue, repeated renewals | No remediation action or re-approval |
| **Incidents** | Incident involving the same control gap | Impact/likelihood requires reassessment |
| **Assets/data** | Classification change, added tenant or data category | Original scope no longer representative |
| **Dependencies** | PDP/PIP timeout, stale cache | Compensating control no longer reliable |

Telemetry must not contain raw tokens, cookies, OTPs, full document payloads, or sensitive data. Log `requestId`, `decisionId`, action, policy version, and minimal references in an access-controlled audit system.

### Two audit layers to distinguish

1. **Runtime authorization audit:** principal performs `permission.grant`, `document.read`, `document.update`, PDP decision, and DB outcome.
2. **Risk governance audit:** who proposed, who challenged, who accepted, scope, timestamp, expiration, renewals, control changes, and closure evidence.

Never use a "risk accepted" event in place of "authorization denied" or "role changed." A GRC record cannot reconstruct a mutation if PEP/DB auditing was skipped.

## 16. Risk acceptance in CI/CD and policy-as-code

A controlled release pipeline should link risk records to releases without turning those records into a **security off-switch**.

Example proper flow:

~~~mermaid
flowchart TD
    A[PR modifying authorization/policy] --> B[Security tests + policy diff]
    B --> C{Control gap?}
    C -->|No| D[Review and merge per branch protection]
    C -->|Yes| E[Assess fix / mitigate / avoid options]
    E --> F{Can residual risk be validly accepted?}
    F -->|No| G[Block release / narrow scope / fix]
    F -->|Yes| H[Risk owner + security review + timebox]
    H --> I[Evidence and compensating controls]
    I --> J[Open only designated non-security gate; keep authz tests]
    J --> D
    D --> K[Deploy controls + monitoring]
    K --> L[Expiry / trigger / remediation]
~~~

A gate eligible for an exception—if organizational policy allows—is an **operational** requirement such as dashboard delivery latency within the scope shown in the case study. However, tests blocking BOLA, tenant isolation, no fail-open, and PEP enforcement must remain mandatory; they do not become optional because a ticket exists.

### Change-control protections

- Required checks come from trusted sources and run on the exact commit/merge candidate.
- CODEOWNERS or security reviewers cover policy, PEP, repository, IAM, workflow, and risk governance files.
- Any change to an exception's scope/expiry/approvers undergoes independent review.
- Bots must not self-approve and merge their own permission changes.
- Deploy from approved artifacts/commits; bind policy version and risk record ID via evidence, never client-declared strings.
- Audit bypassing an **exception-eligible gate** and distinguish it from deleting or spoofing a required check.
- When a risk record expires or is revoked, the release/deployment pipeline must enforce appropriate block/escalate workflows; never let environments run unchecked indefinitely.

## 17. Common governance mistakes

| Mistake | Consequence |
|---|---|
| Marking "accepted" without a risk owner | No one accountable for outcomes |
| Letting the code author self-approve residual risk | Conflict of interest, lacks independent review |
| Omitting tenant/action/resource scope | Exception expands broadly across unrelated data |
| No expiration or review date | Exception becomes permanent unchecked policy |
| Auto-renewing just to keep dashboards green | Masks unresolved risk |
| Using risk acceptance to drop `tenant_id`/owner guards | BOLA/IDOR, data leakage |
| Using `skipAuthorizationOnError` on PDP timeout | Collapses DENY/ERROR boundary, fail-open |
| Assessing risk purely by score without legal duties | Unauthorized out-of-bounds approval |
| Calling a broken alert a "compensating control" | Residual risk artificially underestimated |
| Not verifying approver authority | Anyone able to edit a file can "accept" |
| Failing to link records to PRs/releases and policy versions | Unclear where exceptions apply |
| Not reassessing after incidents or scope changes | Old decisions no longer match reality |
| Mixing business audit with governance audit | Loses evidence of who acted and who approved |
| Disabling required security tests because a ticket was accepted | Fails to detect new bugs/privilege expansion |
| Replacing risk context with "nobody usually calls this API" | Ignores real exploit paths and uncertainty |
| Continuing cached ALLOWs post-revoke due to accepted TTL | Grants access violating revocation effectiveness policy |

## 18. Testing risk acceptance workflows

Governance also needs negative tests, not just happy-path tests for valid records.

| # | Scenario | Expected outcome |
|---|---|---|
| 1 | Proposal with narrow scope, right risk owner, and full evidence | May proceed to review |
| 2 | Record missing threat scenario or residual risk | Not approved |
| 3 | User fills `approvedBy` themselves in YAML | Not treated as trusted approval |
| 4 | Code author acts as approver against segregation policy | Rejected or routed to independent review |
| 5 | Risk exceeds risk owner's approval threshold | Escalated, not self-approved |
| 6 | Risk acceptance conflicts with mandatory obligations | Violation not legitimized |
| 7 | No verified compensating control yet | Cannot assign artificially low residual risk |
| 8 | `expiresAt` before or equal to `acceptedAt` | Invalid |
| 9 | Record still `proposed` yet pipeline tries to bypass gate | Rejected |
| 10 | Record `revoked` or `expired` | No longer holds governance effect |
| 11 | Scope expands from `document.read` to `tenant.delete` | Mandatory new assessment and approval |
| 12 | Tenant B added when record covers only tenant A | Not automatically covered |
| 13 | Audit queue shows dropped events | Urgent trigger and re-assessment |
| 14 | Compensating control alert/monitor disabled | Conditions no longer treated as met |
| 15 | BOLA discovered while a telemetry acceptance exists | Handle BOLA independently; never cite acceptance |
| 16 | PDP times out while risk record is `accepted` | API still fails closed, no ALLOW |
| 17 | Stale cached ALLOW after revoke | Regression test must detect bypass |
| 18 | SQL update omits owner/tenant guard | Security gate fails despite approved risk record |
| 19 | Third renewal with zero remediation progress | Escalate, reassess risk appetite |
| 20 | Record edited post-approval without signature/version check | Old approval does not apply to modified content |
| 21 | API returns 404/DENY yet database still updates | Test FAILS due to broken enforcement |
| 22 | Risk closed when fix merged but not deployed | Insufficient closure evidence |
| 23 | Fix deployed, positive/negative tests and audit pass | May confirm remediated |
| 24 | Incident elevates data classification | Immediately reassess residual risk |
| 25 | Export/worker has entry point bypassing gateway | Must still enforce tenant/object permissions |
| 26 | Reviewer inspects record a year later | Assessment, approvals, evidence, and change history exist |

Integration tests should seed fixtures with at least **two tenants**, two users with the same role but different owners, and multiple entry points (HTTP, worker, batch, export). A test suite checking only that a YAML file exists cannot prove secure authorization.

### Checking for "governance drift"

A risk register may accurately read "accepted" at approval time while real deployment changed:

- A new PEP had its guard removed.
- A new policy version expanded permissions beyond scope.
- Durable outbox processing stopped working.
- A new tenant shares the worker or cache.
- A record expired without its status updating.

Reconcile **governance records ↔ real configuration ↔ telemetry ↔ artifact/release versions**. Never trust a manually updated risk spreadsheet alone.

## 19. Runbook when an acceptance trigger fires

When monitoring signals that acceptance conditions no longer hold:

1. **Identify the trigger:** compensating control outage, data leak detected, policy drift, expiration, or increased impact.
2. **Protect data first:** block the action or restrict scope if permissions cannot be proven; never enable fallback `ALLOW`.
3. **Notify:** risk owner, control owner, security/on-call, and stakeholders per incident severity.
4. **Assess incident:** if unauthorized access occurred, follow incident response and preserve evidence.
5. **Revoke or suspend acceptance:** record timestamp, actor, and reason via a trusted source.
6. **Remediate:** fix controls, restore auditing, patch PEP/PDP/SQL, or roll back release.
7. **Retest:** positive/negative, cross-tenant, owner, cache, worker, outage, and side effects.
8. **Maintain/reinstate acceptance only through a fresh process:** never grant retroactive validity for out-of-bounds exposure windows.
9. **Close:** with deployment evidence, review, and post-incident inspection.

Do not wait for expiration if a severe incident arises or scope/conditions change. Triggers must be written so an on-call operator can recognize and act on them.

## 20. Pre-signature risk acceptance checklist

- [ ] Clearly identifies vulnerability/control gap and abuse scenario, not just a system name.
- [ ] Specifies subject, action, resource, tenant, environment, and exact entry-point scope.
- [ ] Assesses inherent risk, impact/likelihood, data sensitivity, and uncertainty.
- [ ] Evaluates avoid, mitigate, contain, and alternatives before accepting.
- [ ] Checks legal, contractual, customer obligations, and risk appetite limits.
- [ ] Compensating controls have owners, operational evidence, and monitoring metrics.
- [ ] Residual risk is explained, not just reduced to a score.
- [ ] Authorized risk owner and approvers; independent review per separation of duties.
- [ ] Includes start, review, expiration dates, and renewal limits.
- [ ] Defines stop/escalation triggers when monitors fail, data changes, or incidents occur.
- [ ] Includes remediation ticket, owner, milestones, verification criteria, and rollback path.
- [ ] Risk record does not directly grant `ALLOW`, bypass PEP/PDP, or skip SQL tenant guards.
- [ ] CI/CD and policy-as-code retain mandatory security tests.
- [ ] Audits for risk changes, policies, releases, and business actions are stored separately.
- [ ] Tested expired/revoked/scope-expansion/approver-spoofing/trigger and cross-tenant scenarios.
- [ ] Assigned owner for periodic review and closure with real evidence.

### Self-check

1. Why is risk acceptance not an `ALLOW` policy effect in an authorization system?
2. How does inherent risk differ from residual risk? Why shouldn't scores replace control evidence?
3. Which dimensions of subject–action–resource–context must be captured in a multi-tenant risk record?
4. When should you disable a dangerous feature instead of temporarily accepting risk?
5. Why must the code author be separated from the residual-risk acceptor?
6. If a record has an approver and expiry yet its compensating control failed, is it still effectively valid?
7. If an acceptance covers only audit-dashboard lag, can it justify skipping owner checks on an update API?
8. If the PDP times out, may the system read the risk register to decide ALLOW? How should it behave?
9. What evidence is needed to close a risk after a fix merges to `main`?
10. How do you detect an acceptance expanding from `document.read` to `tenant.delete` without fresh approval?
11. How should repeated risk renewals with no remediation progress be handled?
12. Why does auditing risk governance decisions not replace auditing resource access?

**Remember:** **Risk acceptance** is an accountable decision to bear **residual risk within a controlled scope and timeframe**, backed by evidence, owners, reviewers, compensating controls, and monitoring. It is not a way to legitimize losing **subject–action–resource–context** boundaries, dropping tenant/owner guards, or turning PDP failures into `ALLOW`. Good governance clarifies risk; **server and database authorization must still enforce real per-request permissions**.
