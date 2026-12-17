# Documenting Exceptions with Rationale, Approver, and Expiration Date

A CI/CD pipeline using **Semgrep** or **CodeQL** can detect known issues that cannot be patched immediately; **OWASP ZAP** may likewise emit an alert needing verification or confirm risky behavior in staging. Sometimes a project team needs to keep shipping while applying mitigations, or exclude a **proven false positive** from blocking gates. Simply adding `// nosemgrep`, dropping a rule from scan policy, or clicking "Dismiss" in a dashboard without recording rationale, approver, and expiration causes an organization to **lose the ability to tell a governed risk decision apart from a testing blind spot**.

This lesson belongs to the **Triage and Prioritization** chapter of the **DEVSECOPS_SAST_DAST** module. It focuses on designing a **security exception record** with **exact scope, evidence, rationale, accountability, approval decision, expiration time, and re-review workflow**. It connects directly to alerts from **Semgrep, CodeQL, and ZAP**, false-positive checks, risk prioritization, reporting, and enforcement inside **CI/CD**.

> **Boundaries and goal:** An exception is a **conditional, time-bounded** risk governance mechanism—not a way to declare a vulnerability gone. Service names, approvers, tickets, and dates below are strictly **simulated mock data**. For severe risks or legal/contractual obligations, decisions must follow organizational policy and authority; this lesson grants no individual permission to bypass controls.

## 1. Learning Outcomes

After this lesson, you will be able to:

1. Distinguish **finding**, **false positive**, **risk acceptance**, **temporary exception**, **compensating control**, **suppression**, and **coverage gap**.
2. Identify when an exception may be proposed versus when you must **stop, fix the bug, or investigate further**.
3. Write **substantiated rationales** covering risk, impact, exploitability, evidence, and operating conditions.
4. Identify **requester, risk owner, independent approver, implementer, and reviewer**.
5. Set **explicit expiration dates**, timezones, effective windows, max durations, and re-approval rules.
6. Narrow exception scope by **asset, environment, rule, finding ID, source->sink/route, role, tenant, endpoint**, and real conditions.
7. Understand how to suppress/dismiss alerts in Semgrep/CodeQL/ZAP while keeping governance records and **scan coverage**.
8. Automatically validate exception records in CI/CD, catching **expired, overly broad, unapproved, or stale-evidence exceptions**.
9. Track decisions across scans, transition states post-fix or on expiry, and preserve audit trails.
10. Evaluate exceptions via scenarios, exercises, and checklists usable by DevSecOps teams.

## 2. Exact Definitions: Exception Does Not Equal False Alarm

Teams may have several reasons not to fix an alert right on first detection. Each reason leads to a **different decision and record**.

| Concept | Meaning | Required action |
|---|---|---|
| **Finding** | Issue or candidate issue recorded by SAST/DAST/manual review | Must triage based on evidence |
| **True positive** | Detection reflects a real bug/risk within verified scope | Fix, mitigate, or seek authorized risk acceptance |
| **False positive** | Tool report does not match an actual risk path after verification | Document rationale and evidence; narrow suppression if policy allows |
| **Risk acceptance** | Authorized entity decides to accept **remaining risk** under specific conditions | Record residual risk, approver, expiry, monitoring, and revocation triggers |
| **Temporary exception / waiver** | Temporarily permits not meeting a specific control or quality gate | Define scope, owner, approval, expiry, and remediation plan |
| **Compensating control** | Alternative or supplementary safeguard cutting risk while primary fix waits | Must prove active effectiveness and monitor |
| **Suppression** | Technical action hiding/muting an alert or preventing gate block | Does not mean the finding is false or approved |
| **Coverage gap** | Required file, rule, endpoint, identity, operation, or check **never observed** | Restore coverage; never treat as false positive/fix |
| **Fix/mitigation** | Code or config altered and verified to reduce/eliminate issue | Run regressions and close per policy; no need to mute scanner forever |
| **Exception renewal** | Extending an exception after re-assessing current risk | New decision, new version, valid approver; never auto-renew |

**Principle:** A real SQL injection still present yet temporarily accepted **remains a vulnerability**, not a false positive. A mis-fired scanner alert can be suppressed with justification, yet that applies strictly to **the inspected code path and assumptions**. A scan that failed to run belongs to neither category.

### 2.1. Easily Confused Examples

```text
Semgrep:
  findById(id) flagged for missing object authorization.
Review:
  service enforces owner+tenant policy verified in both code
  and integration tests.
-> POTENTIALLY FALSE_POSITIVE for that specific risk path.

CodeQL:
  query string concatenates untrusted input to SQL sink;
  unit test proves query can be altered unexpectedly.
-> TRUE_POSITIVE; never flip to FALSE_POSITIVE merely because
  a developer wrote "accepted".

ZAP:
  staging API previously had IDOR; next scan shows no alert
  yet ZAP lost its session.
-> AUTH_NOT_VERIFIED/COVERAGE_GAP; not FIXED,
  never use an exception to report "scan passed".
```

## 3. When Is an Exception Actually Warranted?

A sound workflow starts from **thorough triage**, not the desire to make dashboards green.

### 3.1. Situations Eligible for Proposal

- **Confirmed risk with explained technical blockers:** e.g., authorization redesign across multiple services is needed; temporary blocking controls and a fix plan exist.
- **Proven false detection:** a Semgrep rule flags a dangerous API where input cannot be user-controlled along this code path; to avoid repeat noise, create a reviewed, exact suppression.
- **Control inapplicable due to bounded environment constraints:** e.g., active DAST cannot run side-effecting mutations in production, while substitute checks carry their own scope and schedule.
- **Third-party dependency:** vendor confirmed an SDK bug with no compatible patch yet; compensating controls and review deadlines exist.
- **Time-bounded migration:** a legacy system is actively being replaced by a new service; residual risk of the old system is still governed until retirement.
- **Internal policy standard needing tailoring:** e.g., CSP requirements for an internal embedded app, backed by clear risk review and right-level approval.

### 3.2. Situations That Must NOT Be Disguised as Exceptions

- **Scan skipped due to broken pipeline** while still wanting to declare safety.
- **No evidence or unverified finding reality** marked false positive just to skip work.
- **Disabling an entire rule** over one noisy alert in one snippet.
- **Infinite renewals** by bumping expiry without reviewing risk, controls, and timeline.
- **Owner self-approving** their own exception when policy requires separation of duties.
- **Accepting risk beyond authority** or against legal/contractual mandates.
- **Hiding confirmed flaw evidence** to make metrics look fixed.
- **Creating repo/app-wide exceptions** when the finding hits one call site/endpoint.

Approval can be a well-grounded business decision, yet never turns technical danger into safety. When risk exceeds policy thresholds, **escalate or halt release** rather than dropping in a suppression comment.

## 4. Decision Flow: From Finding to Treatment

```mermaid
flowchart TD
    A["SAST/DAST finding created"] --> B["Verify scope, principal,\nrule, build, evidence"]
    B --> C{"Sufficient evidence to classify?"}
    C -->|"No"| U["INCONCLUSIVE / COVERAGE_GAP\ngather verification"]
    C -->|"Yes"| D{"Actual risk?"}
    D -->|"No"| FP["FALSE_POSITIVE\nreason + evidence + review"]
    D -->|"Yes"| E{"Fixable or mitigable\nbefore deadline?"}
    E -->|"Yes"| F["REMEDIATE / VERIFY\nno exception needed"]
    E -->|"Not yet"| G["Assess residual risk,\nplan, and time limit"]
    G --> H{"Authorized approval?"}
    H -->|"No"| X["ESCALATE / BLOCK"]
    H -->|"Yes"| I["Approval record:\nreason + scope + owner + expiry"]
    I --> J["CI gate applies\nexact-scope exception"]
    J --> K["Monitoring + rescan + deadline"]
    K --> L{"Fixed / expired /\nconditions changed?"}
    L -->|"Fixed verified"| M["CLOSE / revoke exception"]
    L -->|"Expired or scope invalid"| N["REVOKE / BLOCK / ESCALATE"]
    L -->|"Still valid"| K
```

**Two separate branches:** proven false positives may receive scoped suppression; accepted risks require an accountable owner, risk approver, and expiration schedule. Never share one generic "Ignore" button that erases decision semantics.

## 5. Mandatory Fields of an Exception Record

A record should carry **identity, scope, rationale, authority, expiry, plan, and evidence**.

| Group | Recommended fields | Why important |
|---|---|---|
| Identity | `exceptionId` | Unique, durable ID for auditing |
| References | `findingIds`, `riskPathIds`, `ticket` | Binds to real risks, avoiding drift by line/URL |
| Classification | `exceptionType`, `triageVerdict` | Separates accepted risk, false positive, and scan waiver |
| Asset | `serviceKey`, `repositoryKey`, `environment` | Prevents bleeding onto other systems |
| Impact points | `ruleIds`, `source/sink`, `routeTemplate`, `method`, `parameter` | Tight scope avoids hiding other flaws |
| Scenario | `role`, `tenantBoundary`, `dataClass`, `operation` | Privileges and impact differ |
| Reason | `rationale` | Rejects bare excuses like "tool noisy" or "tight deadline" |
| Evidence | `evidenceRefs`, `scanRunIds`, `build/commit` | Enables real decision verification |
| Risk | `severity`, `likelihood`, `impact`, `residualRisk` | Authority and controls must match scale |
| Mitigation | `compensatingControls` | Controls genuinely operating |
| Plan | `remediationTicket`, `targetFixDate`, `owner` | Clear accountability and action |
| Approval | `requestedBy`, `riskOwner`, `approvedBy`, `approvalRecord` | Separation of roles and verified authority |
| Timing | `createdAt`, `effectiveFrom`, `expiresAt` | Exceptions never stay open-ended |
| Maintenance | `reviewCadence`, `revocationTriggers` | Re-assess when conditions shift |
| Status | `status`, `lastReviewedAt`, `renewalHistory` | Validity checks and auditability |

**Sensitive details need not all sit inside repository YAML.** Use IDs/aliases linking to an access-controlled ticketing/risk-register system. Never save bearer tokens, raw session cookies, credentials, or private responses as "evidence".

### 5.1. Minimum Yet Useful Scope

An exception should answer:

> Which finding? On **which app/build/risk path**? What residual risk remains? Why not fixed yet? Who is accountable? Who approved per policy? Valid **from when until when**? What triggers early revocation?

If any core question lacks an answer, do not auto-activate suppression in CI.

## 6. Writing Strong Rationales: Substantiate the Decision, Not Hardships

### 6.1. Rationales That Are Too Weak

Statements like these are **insufficient** alone:

- "False positive."
- "Internal app, nobody attacks it."
- "No time to fix."
- "ZAP reports too many."
- "Previous team approved it."
- "We have a WAF so it's fine."
- "Could not reproduce."
- "Old scanner version skipped it too."

**Problem:** they lack asset, input source, risk conditions, evidence, or authorized decision.

### 6.2. Verifiable Rationale Example

```text
Finding:
  FIND-2841 — suspected SQL injection in OrderService.searchOrders.

Assessment:
  Query-string parameter name flows through SQL-concatenation helper
  into JDBC query. Verified code path at commit abc1234.

Risk:
  Query could be altered unexpectedly; service handles synthetic
  order records. Production exposure and DB privileges assessed
  in the risk record.

Why not fixed immediately:
  Requires refactoring helper and three callers; changes need
  integration regression tests. Insufficient safety proof to ship
  patch in the current release window.

Interim controls:
  DB privilege restriction for service, endpoint monitoring, and rate
  limits verified by ops; NOT treated as removing SQL injection.

Plan:
  Ticket SEC-2841, owner team-orders, target fix 2027-01-31.

Decision:
  Permitted conditionally within specific scope; approver and
  expiresAt recorded per policy. If controls fail or exploitation
  evidence emerges, exception is revoked.
```

This is an **illustrative narrative**, not a claim that WAF/rate limits/least privilege suffice for every SQL injection. Risk and compensating control effectiveness must be verified against the threat model.

### 6.3. For False Positives, Rationale Must Differ

```text
Finding:
  SEMGREP-118 — findById query flagged for missing owner check.

On this code path:
  request enters DocumentService.readAuthorized;
  principal comes from verified security context;
  repository query constrains tenant/owner.
  Integration tests A->B and B->A both DENY;
  positive owner READ controls succeed.

Decision:
  FALSE_POSITIVE for this exact dataflow path,
  not a global exemption for repository.findById.
  Re-review when service/policy/query or rule changes.
```

This rationale **refutes a specific vulnerability hypothesis**. There is no need to pretend an accepted risk was "eliminated", nor apply suppression to other resolvers/entrypoints.

## 7. Assessing Risk Before Approving an Exception

Scanner findings typically carry **tool-estimated severity/confidence**. When approving exceptions, establish **risk in deployment context**.

### 7.1. Dimensions to Inspect

| Dimension | Specific question |
|---|---|
| Exposure | Public Internet, VPN-only, internal, or test-only? |
| Authentication | Anonymous, ordinary user, admin, or service-to-service? |
| Authorization | Risk of bypassing role, owner, tenant, or data classification? |
| Impact | Confidentiality loss, data tampering, disruption, privilege takeover, propagation? |
| Exploitability | Are exploitation prerequisites feasible in the real environment? |
| Reachability | Does the codepath/route run in the deployed build? |
| Existing controls | Are WAF, network segmentation, RLS, least privilege, logging... truly enforced? |
| Detection/response | Are logs, alerts, on-call owners, and response playbooks ready if exploited? |
| Exposure duration | How long does risk persist until patched/retired? |
| Uncertainty | Which assumptions remain unproven? |

**Never decide using CVSS or dashboard "HIGH" alone.** CVSS can serve as one input, yet risk acceptance must weigh business impact, architecture, data context, exploitation, and organizational policy. Conversely, never downgrade severity arbitrarily to pass a gate.

### 7.2. Inherent Risk, Controls, and Residual Risk

```text
Inherent risk:
  danger of the flaw without existing controls.

Existing / compensating controls:
  safeguards proven active at the actual scope.

Residual risk:
  remaining risk after controls; this residual risk is what
  the risk owner/approver evaluates for acceptance.

Acceptance:
  a governance decision, not a state where code became safe.
```

A control merely "planned for next week" cannot count as **active**. If an interim control lacks tests or monitoring owners, the record must note that uncertainty.

### 7.3. Illustrative Decision Matrix

| Risk | Exposure | Typical policy | Note |
|---|---|---|---|
| Critical, public, exploitable | High | Escalate; may block release | Do not default to short waivers |
| High, authenticated with sensitive data | Medium–high | Requires higher owner, security review, strong controls | Approval per org authority |
| Medium, internal feature only | Contextual | Potential time-boxed exception | Monitoring and target fix |
| Low, hardening with other guards | Low | Potential narrow risk acceptance/suppression | Never use "low" as a substitute for evidence |
| Verified false positive | No risk path as hypothesized | Narrow suppression with review | Never treat as accepted residual risk |
| Unscanned | Unknown | Coverage gap, restore scan | Never rate "low risk" due to zero alerts |

**Table is for teaching only, not a corporate approval matrix.** Each organization defines thresholds, approver authorities, and non-exemptible controls under its own standards.

## 8. Requester, Accountable Owner, and Approver

An exception carries governance validity when **the right empowered authority** evaluates and accepts accountability—not merely when a name fills `approvedBy`.

### 8.1. Suggested Roles

| Role | Responsibilities |
|---|---|
| **Requester / Engineering owner** | Describes finding, rationale, remediation plan, proposed expiry |
| **Security analyst** | Verifies source/sink or runtime evidence, severity, and false positives |
| **Risk owner / Business owner** | Understands business impact, owns residual risk |
| **Approver** | Decides within granted authority limits |
| **Control owner / Operations** | Confirms compensating controls are applied and monitored |
| **Compliance / Privacy / Legal** where relevant | Checks non-waivable obligations and contract terms |
| **CI/CD maintainer** | Configures policy engine to enforce exact-scope exceptions without opening gates broadly |
| **Auditor / reviewer** | Audits history, expiries, decisions, and evidence |

One person may hold multiple roles in small teams **if policy allows**, yet high-risk decisions typically demand **separation of duties**: whoever wrote the code or is blocked from deploying should not unilaterally approve risk they introduced.

### 8.2. Sample RACI Matrix

| Activity | Engineer | Security | Risk owner | Approver | CI owner |
|---|---|---|---|---|---|
| Classify false positive | R | A/R | I | — | I |
| Propose accepted risk | R | C | A/R | C/A per policy | I |
| Verify compensating control | C | R | A | I | C |
| Approve exception | I | C | R | **A** | I |
| Apply exact-scope suppression | C | C | I | I | **R** |
| Track expiry and remediate | **R** | C | **A** | I | C |
| Revoke exception | R | R/C | A | per policy | **R** |

`R` = Responsible, `A` = Accountable, `C` = Consulted, `I` = Informed. Reference matrix only, not a replacement for formal processes. Avoid ambiguity where two people appear equally "ultimately accountable" for the same decision.

### 8.3. Approval Must Bind to a Specific Decision

A trustworthy approval contains at least:

```text
Approval record:
  decisionId: APR-2027-014
  exceptionId: EXC-2027-014
  approverId: risk-owner-documents
  approverRole: authorized-service-risk-approver
  decision: APPROVED_WITH_CONDITIONS
  decisionTime: 2027-01-08T09:30:00Z
  approvedScopeHash: fpk:policy-v2:...
  approvedExpiry: 2027-02-01T00:00:00Z
  requiredControls: [rate-limit-v2, least-privilege-db]
  evidenceRefs: [RISK-014, SEC-2841]
```

Values are mock data. **Approval is not merely self-entered text in YAML**, but must tie to a workflow/ticket recording actor identity, timestamp, and permissions—via authorized review or digital signature/approval APIs as mandated.

### 8.4. Changing Scope Can Invalidate Prior Approval

If an approver cleared an exception for `GET /api/reports/{id}` in staging, exposing that endpoint to public production or adding `DELETE` **falls outside the old approval**. Bind approvals to a record version or digest of scope/expiry/controls so requesters cannot edit terms post-approval while retaining `APPROVED`.

## 9. Expiration Dates: Must Be Machine-Evaluatable Instants

Expiration dates must never be free-text notes like "end of next quarter" or "after migration", because CI cannot evaluate them reliably.

### 9.1. Time Fields to Separate

- `createdAt`: when request was created.
- `submittedAt`: when submitted for review.
- `approvedAt`: when approval succeeded.
- `effectiveFrom`: when exception takes effect (not before approval).
- `expiresAt`: exact **expiration instant**, precise with timezone/offset.
- `nextReviewAt`: periodic check **prior to expiry**.
- `targetFixAt`: remediation completion target; may precede expiry.
- `revokedAt` or `closedAt`: when revoked/closed early.

### 9.2. Adopting the `[effectiveFrom, expiresAt)` Convention

Easy-to-verify rule:

```text
Exception is effective only when:
  approval is valid
  AND effectiveFrom <= currentTime
  AND currentTime < expiresAt
  AND state == ACTIVE
  AND scope and conditions still match
```

Using a **half-open** interval `[start, end)`: at exactly `expiresAt`, the exception is **no longer valid**.

Vietnam time example (UTC+07:00, no daylight saving time):

```text
Request: effective through end of 2027-03-31 in Asia/Ho_Chi_Minh.

Unambiguous representation:
  effectiveFrom: 2027-02-01T00:00:00+07:00
  expiresAt:     2027-04-01T00:00:00+07:00

UTC equivalent:
  expiresAt:     2027-03-31T17:00:00Z

At 2027-04-01T00:00:00+07:00: EXPIRED.
```

**Do not guess "end of day" for `2027-03-31`** if the schema stores only bare dates. UIs may let users pick dates in local timezones, while backends normalize to exact, consistent timestamps.

### 9.3. Timing Bugs to Prevent

1. Timezone-less date strings causing UTC CI runners and local devs to disagree.
2. Auto-setting `expiresAt = now + 90 days` without checking policy maximums.
3. Caching decisions too long, letting expired exceptions keep passing.
4. Backdating post-expiry re-approvals to cover a non-compliant gap.
5. Comparing dates as arbitrary strings instead of parsing standard ISO 8601.
6. Trusting untrusted client clocks instead of CI/server time.
7. Failing to send pre-expiry warnings on unfinished tickets.
8. Mixing timezones across services, breaking auditability.
9. Allowing `expiresAt = null` or sentinel `9999-12-31` for permanent exceptions.
10. Retaining old approvals after pushing `expiresAt` later.

### 9.4. Renewal Is a Fresh Decision, Not Quietly Editing a Date

Proper renewal requires:

- Current risk evidence and recent scan results.
- Why the prior fix plan slipped, project impact, and new target fix date.
- Whether controls stay active and effective.
- Whether risk rose due to exposure/attacker capability/environment changes.
- Whether the approver still holds valid authority.
- Renewal rationale, duration, renewal count, and transparent history.
- Whether scope changed; if so, evaluate as a **new approval**.

Never auto-approve simply because a previous exception was once approved.

## 10. Exception Scope Must Be Narrower Than Scanner Scope

**A scanner rule can fire in hundreds of places; an exception rarely justifies covering all of them.**

### 10.1. SAST Scope

Typical dimensions needed:

```text
serviceKey: svc-documents
repositoryKey: repo-documents-api
branchPolicy: main-and-release (if approved)
scanner: Semgrep
ruleId: company.java.authorization.object-check
findingId: FIND-2841
source: request.documentId
sink: DocumentRepository.findById
symbol: DocumentService.readLegacy
pathAnchor: src/main/java/example/DocumentService.java
riskScenario: "legacy read-only endpoint with verified temporary guard"
```

Never rely solely on `startLine=87`, since line numbers shift across commits. Keep lines as evidence while anchoring identity on stable finding IDs/risk paths checked across refactoring.

### 10.2. DAST Scope

Typical dimensions needed:

```text
applicationKey: app-documents
environment: staging
method: GET
routeTemplate: /api/v1/documents/{documentId}
parameterLocation: path
parameterName: documentId
scannerRule: zap-rule-illustrative
authScenario: viewer-alpha-own-object
riskCondition: "missing specific response header"
statusClasses: [2xx]
```

**Never create exceptions spanning `POST/PATCH/DELETE`** just because they share a URL. For BOLA, separating `viewer-own-object` from `viewer-cross-owner` is vital: an exception cleared for a public response must never mask unauthorized cross-user data reads.

### 10.3. Good vs. Bad Scope Comparison

| Phrasing | Assessment | Risk |
|---|---|---|
| "Ignore CWE-79 repo-wide" | Overly broad | Hides new DOM XSS in other components |
| "Ignore all ZAP alerts" | Unacceptable as finding exception | Loses all DAST coverage |
| "Disable SQLi rule on all files" | Improper for one false positive | Hides real bugs on other paths |
| "Only FIND-2841 with reviewed symbol/taint path" | Much better | Still verify after refactors/rule updates |
| "GET `/api/docs/{id}`, specific header, 2xx, staging" | Clear config scope | Does not auto-apply to error pages/production |
| "Test admin account" without tenant/target | Missing context | May mask cross-tenant BOLA |
| "Until specific instant, with active controls" | Enforceable | Requires control monitoring and expiry |

### 10.4. Distinguishing Types of Scope Shifts

- **Lines shifted yet semantic path intact:** exception may still apply if `findingId` stays stable and review policy permits.
- **File/function renamed:** verified remapping allowed; do not block blindly just on rename.
- **Code copied to another service:** new risk; does not auto-inherit old exception.
- **New endpoint calls shared sink:** new risk path requires evaluation; old exception does not cover it.
- **New role/tenant added or app exposed publicly:** changes exposure; requires re-reviewing approval.
- **Rule upgraded and finding description changed:** requires triage; do not auto-suppress via CWE.

## 11. Scoping Exceptions to Logical Findings, Not Ephemeral Alert IDs

Across SAST/DAST runs, display fields can shift:

```text
R1: Semgrep OrderService.java:86
R2: Semgrep OrderService.java:116
R3: CodeQL OrderService.java:118
R4: ZAP GET /api/orders/{id}, runtime evidence

One remediation issue:
  FIND-2841 — query construction risk path
One or more observations:
  OBS-R1, OBS-R2, OBS-R3
DAST evidence:
  reviewed linked/corroborating runtime observation
```

An approved exception for `FIND-2841` should still recognize **that exact issue** across line shifts without **auto-sweeping every ZAP/CWE finding** into scope. Good model:

```text
exceptionId <-> approved logical finding IDs
findingId <-> observations & candidate fingerprints (versioned)
findingId <-> risk paths & remediation tests
exception <-> approval/scope/expiry/controls
```

When a finding splits into two independent risk paths, the old exception **must not auto-copy** onto both. Re-review scope and approvers.

## 12. Exception State Workflow

### 12.1. Recommended Dedicated States

| Status | Meaning | Gate behavior |
|---|---|---|
| `DRAFT` | Drafting record, unsubmitted | Inactive |
| `PENDING_REVIEW` | Submitted, awaiting triage/approval | Inactive |
| `CHANGES_REQUESTED` | Reviewer requested more evidence/scope | Inactive |
| `APPROVED_SCHEDULED` | Approved, before `effectiveFrom` | Not yet active |
| `ACTIVE` | Within approved window and scope, controls active | May suppress/waive exact scope |
| `REJECTED` | Denied | Inactive |
| `EXPIRED` | Reached `expiresAt` | Inactive; escalate |
| `REVOKED` | Revoked early | Inactive |
| `SUPERSEDED` | Replaced by newer decision with lineage | Follow replacement; no implicit inheritance |
| `CLOSED_FIXED` | Finding fixed and verified; exception unneeded | Remove suppression |
| `CLOSED_FALSE_POSITIVE` | Proven nonexistent on specific risk path | Retain audit/suppression per policy |

Not every system needs the full enum; the key is **never mixing finding states** (`OPEN/FIXED`) with exception states (`ACTIVE/EXPIRED`).

### 12.2. State Transition Diagram

```mermaid
stateDiagram-v2
    [*] --> DRAFT
    DRAFT --> PENDING_REVIEW
    PENDING_REVIEW --> CHANGES_REQUESTED
    CHANGES_REQUESTED --> PENDING_REVIEW
    PENDING_REVIEW --> REJECTED
    PENDING_REVIEW --> APPROVED_SCHEDULED
    APPROVED_SCHEDULED --> ACTIVE: effectiveFrom reached, checks pass
    APPROVED_SCHEDULED --> REVOKED
    ACTIVE --> CLOSED_FIXED: fix verified
    ACTIVE --> REVOKED: conditions invalid
    ACTIVE --> EXPIRED: expiresAt reached
    EXPIRED --> PENDING_REVIEW: new renewal application
    ACTIVE --> SUPERSEDED: new approved decision
    CLOSED_FIXED --> [*]
    REJECTED --> [*]
    REVOKED --> [*]
```

Note: never let a user directly set `status: ACTIVE` in a PR to bypass approval. **ACTIVE is a computed evaluation** of approval, time window, and scope—not a self-declared requester flag.

### 12.3. Gate Re-Trigger Thresholds

- `now >= expiresAt` -> exception is **no longer valid**.
- Approval revoked or invalid approver -> inapplicable.
- Scope changed -> requires re-review; inapplicable outside scope.
- Compensating control down -> revoke/escalate per policy.
- Confirmed exploitation or major severity/impact rise -> re-evaluate immediately.
- Finding verified `FIXED` -> close exception; never keep suppressions hiding regressions.
- Missing rule/scan scope -> mark `COVERAGE_GAP`; exceptions never turn missing checks into `PASS`.

## 13. Illustrative YAML Record: Full Rationale, Authority, and Expiry

This is an **example organizational schema**, not direct input syntax for Semgrep/CodeQL/ZAP. User IDs and approval records are synthetic aliases.

```yaml
schemaVersion: security-exception/v1
exceptionId: EXC-2027-014
exceptionType: TEMPORARY_RISK_ACCEPTANCE
stateRequested: PENDING_REVIEW

findingRefs:
  - findingId: FIND-2841
    riskPathId: RPATH-search-order-sql

scope:
  serviceKey: svc-orders
  repositoryKey: repo-orders
  environments: [staging, production]
  scannerFamilies: [Semgrep, CodeQL]
  weaknessClass: sql-injection
  codeAnchor:
    symbol: example.OrderService.searchOrders
    source: request.query.name
    sink: JdbcTemplate.query
  includedOperations:
    - "GET /api/orders/search"
  excludedOperations:
    - "GET /api/admin/orders/export"

rationale:
  classification: TRUE_POSITIVE
  summary: "Legacy query helper requires coordinated remediation."
  evidenceRefs:
    - "SEC-2841:validated-source-sink"
    - "CI-427:regression-baseline"
  inherentRisk: HIGH
  residualRisk: MEDIUM
  assumptions:
    - "Approved endpoint remains behind current auth and rate limits."
  controls:
    - id: CTRL-db-least-privilege
      owner: team-db-operations
      verificationRef: "CTRL-CHECK-019"
    - id: CTRL-endpoint-monitoring
      owner: team-security-ops
      verificationRef: "CTRL-CHECK-020"

accountability:
  requestedBy: engineer-orders
  remediationOwner: team-orders
  riskOwner: owner-orders-business
  securityReviewer: analyst-appsec
  approver: approver-risk-level-2
  approvalRecordId: APR-2027-014
  approvalDecision: APPROVED_WITH_CONDITIONS
  approvalScopeVersion: scope-v1
  approvalVerified: true

timeline:
  createdAt: "2027-01-05T08:00:00Z"
  approvedAt: "2027-01-08T09:30:00Z"
  effectiveFrom: "2027-01-08T09:30:00Z"
  nextReviewAt: "2027-01-20T00:00:00Z"
  targetFixAt: "2027-01-31T00:00:00Z"
  expiresAt: "2027-02-01T00:00:00Z"

remediation:
  ticket: SEC-2841
  plan: "Replace SQL concatenation with bound parameters."
  verificationTests: [IT-orders-search-security]

revocationTriggers:
  - "Compensating control disabled or not verifiable"
  - "Public exposure or new entrypoint outside approved scope"
  - "Confirmed exploitation or material increase in impact"
  - "Approval withdrawn"
```

**Important:** `approvalVerified: true` inside a file **proves nothing** if the requester can edit it. CI must verify `approvalRecordId/decision/scope/version` and actor against a trusted source (e.g., an access-controlled workflow/risk register). For future events, allow effect only after approval is confirmed, never from self-declared status.

### 13.1. Distinctly Scoped False Positive Example

```yaml
schemaVersion: security-exception/v1
exceptionId: EXC-FP-2027-021
exceptionType: VERIFIED_FALSE_POSITIVE

findingRefs:
  - findingId: FIND-118
    riskPathId: RPATH-document-private-read

scope:
  serviceKey: svc-documents
  repositoryKey: repo-documents
  scannerFamilies: [Semgrep]
  ruleIds: [company.java.review-object-access]
  codeAnchor:
    symbol: example.DocumentService.readAuthorized
    source: documentId
    sink: DocumentRepository.findById

triage:
  verdict: FALSE_POSITIVE
  reason: >
    Principal-to-object guard is enforced by the service;
    owner and cross-owner integration tests pass.
  evidenceRefs:
    - "REVIEW-118"
    - "TEST-RUN-530"

approval:
  securityReviewer: analyst-appsec
  approvalRecordId: APR-FP-021
  approvedBy: appsec-triage-lead

timeline:
  effectiveFrom: "2027-02-01T00:00:00Z"
  nextReviewAt: "2027-02-20T00:00:00Z"
  expiresAt: "2027-03-01T00:00:00Z"
```

A false positive may follow different review/expiry rules from accepted risk, yet still needs **scope and review timing**, especially when code/rules can change. Both templates intentionally vary structure to illustrate content; in production, standardize schemas and enforce mandatory fields per `exceptionType`.

## 14. Using Tools Proportionately: Semgrep, CodeQL, and OWASP ZAP

Exceptions may live in a **central manager**, inside **scanners**, or both. The principle is **scanner state must reconcile with approved decisions**, rather than letting one local action self-grant permission.

### 14.1. Semgrep: Inline Suppression Is Not Approval

Semgrep supports several suppression methods, including `nosemgrep` comments/rule IDs and file/rule exclusions depending on version/mode. Structure you might encounter in Java reviews:

```java
// Server-controlled value in this illustrative snippet.
String sql = "SELECT id FROM orders WHERE id = ?";
jdbcTemplate.query(sql, mapper, orderId); // nosemgrep: company.java.review-jdbc
```

**Only illustrate suppression when a rule fires wrongly with proof.** For a real SQL injection finding, adding `nosemgrep` does not make the query safe. Effective comment syntax depends on language, placement, rule ID, and Semgrep engine/version; test with the **exact pinned Semgrep version** on a small fixture.

Sound workflow:

1. Triage code path and scanner rule.
2. Create an exception record with scope, reason, reviewer, approval, and expiry.
3. Apply inline suppression only if policy permits and the comment references `EXC-...`/ticket.
4. Run the scanner to verify suppression **does not hide other findings**.
5. Schedule an independent expiry/validity check, since source comments **never self-expire**.
6. When closed or expired, **remove the comment/exclusion** or fail invalid suppressions at gates as supported by your organization.

**Trap:** excluding entire directories in `.semgrepignore` or disabling rules repo-wide blinds the scanner to new risk paths. That is a **coverage change**, not a finding-scoped exception.

### 14.2. CodeQL/SARIF and Code Scanning Dismissals

CodeQL emits results via SARIF, while code-scanning platforms ingest, triage, and support **dismissing** alerts with reasons/notes per platform capabilities. SARIF also defines suppressions in its spec; never assume every producer/consumer or code-scanning release implements them identically.

Governance design requires:

- Mapping **logical finding IDs** and code paths to matching alerts/SARIF results.
- Storing `ruleId`, `locations`, and `partialFingerprints` (when present) as **matching signals**, not line numbers alone.
- Tracing who dismissed, why, when, scope, and linked approval.
- Never treating a UI dismissal lacking expiry as **perpetual approval**.
- Revalidating when code/rules change rather than assuming dismissals hold forever.
- Keeping scan coverage active even when a finding is exempted at release gates.
- Never forging/editing SARIF files to silently scrub results.

If a platform lacks direct expiry fields, run a **dedicated exception ledger + CI check job** and require reopening/restaging alerts or failing gates on expiry. Exact dismissal APIs and states vary by provider/version; integrate per official platform docs.

### 14.3. OWASP ZAP: Scan Policies and Alert Filtering Are Separate Concepts

ZAP supports scan policies, Contexts, Alert Filters/add-ons, and reporting configs with version-dependent scopes. When a ZAP alert is marked false positive or exempted from release gates:

- Verify **exact target URL, method, parameter, status, role, tenant, and evidence**.
- Maintain an external **logical finding/exemption record** if auditing is required.
- Filter or adjust display level only for the **exact matching alert**, rather than disabling checks across entire endpoints/rules unless scope-approved.
- Never use URL exclusions to mask crawlers/active scans failing to reach mandatory endpoints.
- Report **suppressed alerts** separately from **unrun coverage**.
- Keep scans safe in authorized environments; DAST write/destructive checks need isolated fixtures and rollback.

A ZAP `pluginId` identifies a check type, **not a unique identifier per URL and data flow**. Rule-wide suppression risks hiding future alerts on other endpoints. Match by route/instance and approved policy.

### 14.4. Technical Comparison Table

| Tool | Common way to mute alerts | Risk without governance | Additional controls |
|---|---|---|---|
| **Semgrep** | `nosemgrep`, rule/file exclusions, or platform triage | Hides new patterns at other callsites; no auto-expiry | Exception ID, review, CI expiry check, scan scope |
| **CodeQL/SARIF** | Triage/dismiss code scanning alerts; pipeline suppression metadata | Dismissals live forever; break on code moves | Stable finding identity, audit, revalidation |
| **ZAP** | Alert Filters, report policies, scan policies/Contexts | Skips exact URL/identity yet reports 0 alerts | API/route coverage, session verification, bounded filters |
| **CI gate** | Scoped allowlists by `findingId` or `exceptionId` | Overly broad or non-expiring allowlists | Verified approvals, exact scope, fail closed |

**Do not treat syntax in this table as universal commands across all versions.** Verify exact usage against your pinned scanner test suite.

## 15. Distinguishing "Hiding Alerts" from "Not Scanning"

An exception may allow **not blocking merge/deploy over one approved finding**, yet the pipeline **must still collect the observation**.

```text
Right:
  Scanner runs completely.
  Finding FIND-2841 is detected.
  Exception EXC-2027-014 is active and matches scope.
  Gate reports "allowed by approved exception".
  Dashboard still shows finding OPEN/ACCEPTED_RISK.

Wrong:
  Disable all SQL-injection rules.
  Scanner skips the file holding the finding.
  Pipeline sees 0 alerts.
  Dashboard reports "all vulnerabilities fixed".
```

### 15.1. Four Distinct States to Prevent Confusion

| Observation | Triage | Exception | Gate conclusion |
|---|---|---|---|
| Finding still appears | `TRUE_POSITIVE` | `ACTIVE` & scoped | Allowed with risk explicitly recorded |
| Finding still appears | `TRUE_POSITIVE` | `EXPIRED` | `FAIL` or escalate per policy |
| Finding still appears | Verified `FALSE_POSITIVE` | Valid approved suppression | Do not block this finding; keep log |
| Finding disappears | `UNKNOWN` | Any | Verify coverage/scan before `FIXED` |
| Scan did not run | `UNKNOWN` | Any | `NOT_RUN/COVERAGE_GAP`, never `PASS` |
| Finding verified `FIXED` | `FIXED` | Old `ACTIVE` exception | Close/revoke exception, remove suppression |
| New finding shares CWE | `UNTRIAGED` | Exception for different finding | Do not apply old exception |

**Quality gates must consume both findings and coverage metadata**, not solely pre-filtered reports.

## 16. Designing Policy Enforcement: Deny Invalid Exceptions by Default

An exception is valid only when every prerequisite holds:

```text
EligibleException(exception, finding, run, now) =
    schema valid
    AND type/triage consistent
    AND approval record verified by trusted source
    AND approver authorized for risk level and scope
    AND scope exactly covers finding and run
    AND effectiveFrom <= now < expiresAt
    AND not revoked or superseded
    AND required controls verified
    AND remediation/review obligations not violated
    AND no material change requiring re-approval
```

For false positives, security-reviewer policy may substitute for risk-owner approval, yet **rationale and scope remain mandatory**. Production DAST findings may require higher approval authority than unreachable SAST false positives in unit tests; organizational policy governs the exact tiers.

### 16.1. Never Trust Self-Written `approved: true` in YAML

A requester-edited PR could write:

```yaml
approved: true
approvedBy: ciso
expiresAt: "2099-12-31T00:00:00Z"
```

That carries **zero validation value** without proof from an access-controlled workflow. CI must verify:

- Approval record exists and points to the exact `exceptionId`/scope version.
- Approving actor held valid organizational authority at approval time.
- Approved content matches the current record's digest/version ID.
- Approval was never revoked.
- `expiresAt` stays within policy caps for that risk classification.
- Separation of duties holds if mandated.
- No post-approval edits altered scope/conditions without re-signing.

Query trusted sources such as risk-governance platforms or protected code-review rules enforcing explicit reviewers—**never trust plain text fields inside a file**.

### 16.2. TOCTOU Gaps Between Approval and Deployment

If an exception was approved at commit `abc1234` yet the application changed exposure/routes before deployment, old approval scope may no longer match. Mitigate by:

- Binding approvals to **risk paths/versions** and runtime conditions, not commit SHAs alone.
- Rechecking major diffs prior to deployment.
- Computing expiry at **gate execution time**, never caching stale PR passes.
- Re-verifying post-deploy with authenticated DAST if mandated.
- Revoking when compensating controls or policy prerequisites vanish.

## 17. Pseudocode for Validating Exception Records Before Suppressing

The example below shows **simple structural and time-check logic for illustration**, insufficient alone to replace risk approval or authorization systems.

```javascript
function requireString(value, field) {
  if (typeof value !== "string" || value.trim() === "") {
    throw new Error("Missing or invalid: " + field);
  }
}

// Accept only UTC ISO8601 with trailing Z so CI avoids timezone skew.
function parseUtcInstant(value, field) {
  requireString(value, field);

  if (!/^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$/.test(value)) {
    throw new Error(field + " must be UTC ISO8601 with seconds");
  }

  const epoch = Date.parse(value);
  if (!Number.isFinite(epoch) || new Date(epoch).toISOString() !==
      value.replace("Z", ".000Z")) {
    throw new Error("Invalid timestamp: " + field);
  }
  return epoch;
}

function validateExceptionShape(ex) {
  requireString(ex.exceptionId, "exceptionId");
  requireString(ex.exceptionType, "exceptionType");
  requireString(ex.rationale?.summary, "rationale.summary");
  requireString(ex.accountability?.remediationOwner,
                "accountability.remediationOwner");
  requireString(ex.accountability?.approvalRecordId,
                "accountability.approvalRecordId");

  const begin = parseUtcInstant(ex.timeline?.effectiveFrom,
                                "effectiveFrom");
  const end = parseUtcInstant(ex.timeline?.expiresAt, "expiresAt");

  if (end <= begin) throw new Error("expiresAt must be after effectiveFrom");
  if (!Array.isArray(ex.findingRefs) || ex.findingRefs.length === 0) {
    throw new Error("Missing finding scope");
  }
  return { begin, end };
}

function eligibleByTime(ex, nowUtcMs) {
  const { begin, end } = validateExceptionShape(ex);
  return nowUtcMs >= begin && nowUtcMs < end;
}

// Must still query trustedApprovalService, policy engine,
// scope matcher, risk authority, and compensating-control monitor.
// NEVER decide APPROVED from YAML structure alone.
```

### 17.1. Limitations of This Example

- This is an **illustrative function** for teaching; production needs tests for leap days, leap-second handling, timestamp boundaries, invalid dates, and full schema validation.
- Regex accepts only `...Z` down to seconds without offsets; if UI accepts `+07:00`, backends must normalize to UTC first.
- Valid ISO syntax **never proves** valid approvals, authority, or active controls.
- `eligibleByTime` checks only timestamps and partial shape; **never use it directly to bypass security gates**.
- Never trust client-supplied clocks; use CI/server time or trusted time sources.
- For versioned records, policies must validate digests and revocation status.
- Example rejects records lacking `remediationOwner` even for false positives; production schemas can branch by `exceptionType` to avoid requiring inapplicable fields.

### 17.2. What Else Must Be Checked?

```text
validateException()
  1. Schema + required fields by exception type
  2. Finding IDs exist and link to same asset/risk paths
  3. Scope is neither wildcard nor broader than approval
  4. Evidence exists, is current, and classification verified
  5. Approver identity + authority + separation-of-duties valid
  6. Approval scope digest matches current record
  7. now inside [effectiveFrom, expiresAt)
  8. Compensating controls current
  9. No revocation or material changes
 10. Re-review and remediation obligations met
 11. Scan coverage unaffected by exception mechanism
 12. Audit decision emitted
```

## 18. CI/CD Configuration: Exceptions Must Never Hide Scan Execution Failures

A DevSecOps pipeline can separate **detection**, **normalization/triage**, and **policy enforcement** stages.

```mermaid
flowchart TD
    A["Commit / PR / release"] --> B["Semgrep + CodeQL\nSAST right source/rules"]
    A --> C["Deploy staging + ZAP\nDAST right scope/auth"]
    B --> D["Import raw findings\n+ run coverage"]
    C --> D
    D --> E["Normalize finding IDs\n& risk paths"]
    E --> F["Lookup exception records\ntrusted approval metadata"]
    F --> G{"Exception matches,\nvalid, unexpired?"}
    G -->|"Yes"| H["Allowed with exception\nstill visible in report"]
    G -->|"No"| I["Gate based on untreated finding\nFAIL/REVIEW according to policy"]
    H --> J["Publish: open risk,\nowner, expiration, controls"]
    I --> J
    D --> K{"Scan complete + coverage valid?"}
    K -->|"No"| L["COVERAGE_GAP / NOT_RUN\nno automatic PASS"]
    L --> J
```

### 18.1. Layered Controls

| Stage | Must do | Must NOT happen |
|---|---|---|
| **SAST scan** | Scan rules/sources per policy | Excluding buggy files without logging coverage |
| **DAST scan** | Verify auth, scope, request evidence, safe active scans | Scanning only login page and reporting pass |
| **Import** | Parse raw JSON/SARIF/ZAP, validate schema/version | Treating truncated/missing reports as success |
| **Identity matching** | Match exact logical findings/risk paths | Merging everything by CWE/`ruleId` |
| **Exception lookup** | Verify approval/expiry/scope from trusted source | Trusting `approved: true` inside a PR |
| **Quality gate** | Exempt only policy-compliant findings | Suppressing all HIGHs or an entire scanner |
| **Reporting** | Surface suppressed, untriaged, expired, and coverage gaps | Scrubbing accepted risks from dashboards |
| **Scheduled review** | Warn on upcoming expiries and recheck controls | Auto-renewing indefinitely |

### 18.2. Security Gate Status Set

```text
PASS:
  Scan complete, coverage valid, no blocking untreated findings.

PASS_WITH_APPROVED_EXCEPTIONS:
  Scan complete, coverage valid; some findings are exempted
  under active valid approvals, still fully visible.

FAIL_SECURITY:
  Confirmed/new blocking findings lack valid exceptions.

FAIL_EXCEPTION_POLICY:
  Exception expired, unapproved, overly broad, or revoked.

INCONCLUSIVE_COVERAGE:
  Scanner failed to run or missed files, rules, routes, principals, or artifacts.

REVIEW_REQUIRED:
  Finding/exception/matcher lacks sufficient evidence for automated decision.
```

**Never equate `PASS_WITH_APPROVED_EXCEPTIONS` with "zero risk".** Dashboards must surface residual risk and deadlines; deployments may be allowed per policy without pretending severity dropped to zero.

### 18.3. Task-Oriented Pipeline Example (Pseudo YAML)

```yaml
name: security-assessment
jobs:
  sast:
    steps:
      - run: "semgrep scan ... (configured in real CI)"
      - run: "codeql analyze ... (configured in real CI)"
      - run: "archive raw reports and scan metadata"
  dast:
    needs: [sast]
    steps:
      - run: "deploy approved staging fixture"
      - run: "verify ZAP authentication and target scope"
      - run: "run safe ZAP policy and export raw results"
  policy:
    needs: [sast, dast]
    steps:
      - run: "validate source/target coverage"
      - run: "normalize findings and match stable IDs"
      - run: "retrieve trusted exception approvals"
      - run: "reject expired, wildcard or revoked exceptions"
      - run: "compute gate state and emit redacted audit report"
```

**Strictly a YAML/pseudocode outline**, not runnable GitHub Actions/GitLab CI syntax. Every platform uses distinct schemas, job dependencies, and exit-code handling; never copy verbatim into production pipelines.

## 19. Lifecycle Management: Monitoring, Alerting, Revocation

Approving an exception does not end the work. Throughout its active window, systems must verify it remains valid and track follow-ups.

### 19.1. Review Cadence

Example 60-day exception:

| Milestone | Recommended action |
|---|---|
| On approval | Store scope version, approver, controls, and remediation plan |
| Every scan | Verify finding and exception match; report status separately |
| 30 days before expiry | Remind remediation/risk owner if unfixed |
| 14 days before expiry | Review progress, controls, risk level, and deploy schedule |
| 7 days before expiry | Escalate if no viable plan exists |
| At `expiresAt` | Automatically stop applying suppression/gate waiver |
| Post-expiry | Fail/escalate per policy; keep evidence and decision history |
| Once fix verified | Revoke/close exception; remove remaining suppressions |

30/14/7-day milestones are examples only. For 7-day or critical exceptions, cadences must be much tighter per policy.

### 19.2. Early Revocation

Revoke without waiting for expiry when:

- Finding is verified fixed.
- Vulnerability is exploited or major new threat intelligence emerges.
- Exposure shifts from internal to Internet.
- Affected roles/tenants or data sensitivity expand.
- Promised controls are disabled, broken, or lack evidence.
- Approver/risk owner withdraws consent.
- New code paths fall outside old scope.
- Legal/contractual compliance forbids continued exemption.
- Earlier false-positive evidence proves wrong.

**Changed circumstances are triggers**, not calendar dates alone.

### 19.3. Never Resurrect Old Exceptions After a Fix

Once fixed and verified:

```text
FIND-2841 -> FIXED_VERIFIED
EXC-2027-014 -> CLOSED_FIXED
nosemgrep / UI dismissal / gate allowlist -> removed or invalidated
Regression tests -> remain active
```

If code regresses and the finding returns, mark **REOPENED** and evaluate current risk; old exceptions **do not automatically reactivate** simply by sharing `findingId`. Earlier risk acceptances may have expired or relied on obsolete assumptions.

## 20. Special Risks with DAST in Production

Active DAST scanning can send state-mutating requests or generate heavy traffic. Organizations may **forbid** side-effecting tests on production. That is a decision **limiting testing methodology**, distinct from accepting a real vulnerability.

### 20.1. Grounded Scan Waiver Example

```text
Exception type:
  DAST_TEST_WAIVER

Target:
  POST /api/payments/settle on production.

Reason:
  Active mutation may cause transactional side effects; policy
  forbids direct fuzzing on production.

Alternative:
  Run integration/DAST against payment sandbox fixtures,
  verifying auth, replay/simulation, and side effects.
  Passive review on production per policy.

Approval:
  Product risk owner + security reviewer + operations
  with expiry, scope, and evidence of substitute tests.

Conditions:
  Do not claim "DAST complete" for unrun production mutations.
  Clearly log substitute method and coverage gap/exception status.
```

**Never use a scan waiver to claim an API is safe**, nor substitute it for proper pre-release testing. If only one endpoint is excluded from active testing, ZAP must still scan remaining in-scope endpoints.

### 20.2. Unrun Tests Differ from False Positives

If ZAP cannot scan due to broken authentication:

- There is zero basis to conclude no alert exists.
- There is zero basis to create a false-positive suppression.
- If temporarily proceeding per policy, explicitly log a **coverage exception** and uncertainty rather than calling it a "vulnerability false positive".
- Maintain a plan and deadline to restore auth/scanning.
- Release gates may still fail if coverage is mandatory, depending on risk.

## 21. Situations That Invalidate an Exception

### 21.1. Risk Increases While Record Stays Static

A team obtains an exception for an internal read-only endpoint, then exposes it publicly. Even with `expiresAt` still in the future, **exposure changed** and prior approval may no longer hold. Re-evaluate risk and scope.

### 21.2. Rule Renames While Finding Stays the Same

Semgrep renames a rule, CodeQL updates a query, `partialFingerprints` shift; `findingId` remains equivalent via dataflow. The exception **may** continue if scope and risk path stayed unchanged, yet the matcher must be verified. Never let new rule IDs drop or widen exceptions automatically.

### 21.3. Source Code Gets Copied

A buggy legacy helper gets copied into a second service. The exception for the first service **grants zero permission** to the new service, even with identical code snippets or CWEs.

### 21.4. Compensating Control Disabled During an Incident

A WAF rule or rate limit listed as an approval condition stops running. Transition the exception to **REVIEW_REQUIRED or REVOKED** per policy instead of waiting for expiration.

### 21.5. False-Positive Documentation Becomes Stale

A reviewer previously proved sink input was a constant; new code lets users control the value. The issue is no longer a false positive. Investigate, remove the old suppression, and triage as a real finding.

### 21.6. Risk Moves to Sensitive Data Tenants

Previously touching only synthetic fixtures, the service now handles real PII or financial data. Prior impact-based approvals do not automatically carry over.

## 22. Reading Audit Trails: Must Explain Who Decided What and When

Audit logs should be **append-only or operationally immutable**, not just the final state inside a YAML file.

### 22.1. Key Events

```json
[
  {
    "event": "EXCEPTION_REQUESTED",
    "exceptionId": "EXC-2027-014",
    "actor": "engineer-orders",
    "at": "2027-01-05T08:00:00Z",
    "scopeVersion": "v1"
  },
  {
    "event": "SECURITY_REVIEW_COMPLETED",
    "exceptionId": "EXC-2027-014",
    "actor": "analyst-appsec",
    "at": "2027-01-07T14:00:00Z",
    "evidenceRef": "RISK-014"
  },
  {
    "event": "RISK_ACCEPTED",
    "exceptionId": "EXC-2027-014",
    "actor": "approver-risk-level-2",
    "at": "2027-01-08T09:30:00Z",
    "approvedScopeVersion": "v1",
    "expiresAt": "2027-02-01T00:00:00Z"
  },
  {
    "event": "EXCEPTION_APPLIED_BY_GATE",
    "exceptionId": "EXC-2027-014",
    "actor": "ci-policy-engine",
    "at": "2027-01-09T10:00:00Z",
    "findingId": "FIND-2841",
    "buildId": "preview-427"
  }
]
```

Mock data. Store **evidence references** and checksums/record versions rather than streaming secret-bearing source code or raw requests into audit logs.

### 22.2. Must Answer Three Questions

1. **Why was the scanner finding confirmed or refuted?** Backed by source->sink data or redacted runtime requests/responses.
2. **Why was continuing permitted?** Residual risk, controls, authorized approver, and decision conditions.
3. **Why is the exception valid or expired today?** Time window, revocation status, scope/current build, and approval version.

If any of these three cannot be answered, the exception-tracking system lacks auditability.

## 23. Reports and Dashboards: Never Turn Risk into Zero

### 23.1. Metrics to Publish

| Metric | Meaning | Pitfall to avoid |
|---|---|---|
| Open confirmed findings | Real unfixed issues | Never subtract accepted risks from this count |
| Active approved exceptions | Unexpired waivers/risk acceptances | Never equate with fixed findings |
| Expired exceptions | Past-due exceptions | Never treat as still approved |
| Expiring soon | Needs action ahead of deadline | Group by owner and severity |
| False-positive suppressions | Paths with proven FP evidence only | Never mix with accepted risks |
| Scan waivers / coverage gaps | Restricted or unrun checks | Never count toward satisfied coverage |
| Residual high-risk with exceptions | High risks still retained | Keep transparent to leadership |
| Renewals by finding | Renewal count/duration | Spot "de facto permanent exceptions" |
| Compensating control health | Are controls still working? | Look beyond static ticket plans |
| Exception without valid approver | Decisions lacking authority | Gates should reject |
| Reopened findings after exception | Risks returning post-fix/expiry | Never inherit old approvals |

### 23.2. Release Report

```text
Release preview-427

SAST/DAST:
  Scan execution: completed
  Scan coverage: verified for required scope
  New confirmed blockers: 0

Known security findings:
  OPEN: 7
  FIXED_VERIFIED since previous release: 2
  FALSE_POSITIVE verified: 1

Exceptions:
  ACTIVE time-bounded accepted risks: 2
  ACTIVE false-positive suppressions: 1
  EXPIRED: 0
  EXPIRING_WITHIN_14_DAYS: 1

Gate:
  PASS_WITH_APPROVED_EXCEPTIONS

Disclosure:
  Release still carries 2 approved residual risks,
  with owners, expiry, controls and remediation tickets.
```

This is a **simulated report**. Never report "0 open vulnerabilities" when 2 confirmed findings remain under accepted risks.

## 24. Test Suite for Exception Policies

An exception policy engine is **a security-sensitive component**, requiring unit/integration tests like any critical guard.

### 24.1. Valid/Invalid Test Cases

| ID | Input | Expected |
|---|---|---|
| `EX-01` | Finding matches exact asset/scope, valid approval, unexpired | Eligible per policy |
| `EX-02` | Missing `rationale.summary` | `REJECT` |
| `EX-03` | Missing `approvalRecordId` | `REJECT` |
| `EX-04` | Approver named, yet actor lacks authority | `REJECT` |
| `EX-05` | Requester self-approved when SoD mandatory | `REJECT` |
| `EX-06` | `expiresAt` equals `now` | `EXPIRED` |
| `EX-07` | `expiresAt` precedes `effectiveFrom` | `REJECT` |
| `EX-08` | Missing timezone, ambiguous date string | `REJECT` / require normalization |
| `EX-09` | Expiry exceeds policy max for severity | `REJECT/ESCALATE` |
| `EX-10` | Scope covers `GET` only, finding is `PATCH` | `NOT_MATCH` |
| `EX-11` | Scope is staging, finding is production | `NOT_MATCH` |
| `EX-12` | Same CWE finding in another service | `NOT_MATCH` |
| `EX-13` | Code moved, risk path intact, reviewed matcher | `SAME` finding within approved scope |
| `EX-14` | Code copied to new service | `NOT_MATCH` |
| `EX-15` | Required compensating control stopped operating | `REVOKE/REVIEW` |
| `EX-16` | Approved scope digest mismatches current record | `REJECT` |
| `EX-17` | Approval revoked | `REJECT` |
| `EX-18` | Finding verified fixed | Close exception and remove suppression |
| `EX-19` | Finding regressed after fix | `REOPEN`; never reuse old approval |
| `EX-20` | Scan lacked auth/scope | `COVERAGE_GAP`, never `PASS` |
| `EX-21` | Rule disabled while exception stays `ACTIVE` | Coverage check `FAIL` |
| `EX-22` | Duplicate report ingest retry | No duplicate records or audit events |
| `EX-23` | Renewal lacking fresh review | `REJECT` |
| `EX-24` | Server clock right at expiry boundary | `[start, end)` applies strictly |
| `EX-25` | Valid exception exists, yet new unlisted finding appears | New finding still blocked per policy |

### 24.2. Scanner Regression Tests Must Include Controls

For Semgrep/CodeQL:

- An exempted finding must still be confirmed **present in raw reports** while scans can detect it.
- A **new finding from the same rule on a different codepath** must still alert/block.
- Rule scope and file coverage must not accidentally shrink.
- A false-positive suppression applies solely to the exact symbol/callsite.
- Tool upgrades/rule renames must not widen exceptions automatically.

For ZAP:

- Scanner must hit the exact endpoint, method, and identity.
- Raw alerts/traces must be retained per policy even if release gates waive one finding.
- Unexempted tenants, roles, or URLs remain tested.
- Lost auth must return `INCONCLUSIVE_COVERAGE`.
- Generic active scans remain barred from unauthorized destructive endpoints.

## 25. Case Analyses and Resolutions

### Case A — Accepting SQL Injection "Because We Have a WAF"

**Context:** CodeQL confirms input reaches an SQL sink; engineer asks for a 180-day waiver because "there's a WAF".

**Assessment:** A WAF may stop some payloads yet does not remove the SQL injection root cause; verify rules cover that endpoint, safely test coverage/bypass limits, DB least privilege, impact, and proper authority. If policy sets shorter caps or forbids accepting this risk tier, **reject/escalate**. Never mark false positive.

### Case B — Semgrep `nosemgrep` Without a Ticket

**Context:** A PR adds `nosemgrep` to security-sensitive code without explanation.

**Assessment:** **Ungoverned suppression.** Require code review, create a record with `findingId`, evidence, and approval, or remove the comment. A CI job can detect new suppression comments, validate against approved records, and fail if invalid.

### Case C — CodeQL Alert Dismissed with Wrong Severity Reason

**Context:** Developer picked a dismissal reason, yet AppSec confirmed it remains a real issue.

**Assessment:** Reopen alert, fix triage verdict, and open a remediation ticket. If temporary acceptance is needed, use a dedicated risk acceptance; never use false-positive reasons just to clear a gate.

### Case D — ZAP Cannot Reach the Endpoint

**Context:** ZAP scanned only the login page and missed an IDOR previously seen on a private API.

**Assessment:** `COVERAGE_GAP/AUTH_NOT_VERIFIED`. Never create a false-positive exception for "not reproduced". Fix auth/sessions and scan scope. If an infrastructure outage warrants a temporary test waiver, explicitly state the risk went untested with a recovery plan.

### Case E — One Exception for All of CWE-79

**Context:** Team wants to ignore all XSS to unblock release over one false positive in a React text-rendering component.

**Assessment:** Overly broad scope. Suppress only the exact codepath proven to perform safe text interpolation; other DOM sinks still require triage.

### Case F — Renewing Right Before Expiration

**Context:** Exception expires in 24 hours; owner edits `expiresAt` in a PR to add 90 days without a reviewer.

**Assessment:** Invalid. Renewal requires updated risk review, valid approval, and a new scope version. At expiry, the exception lapses; CI gates or escalation must reflect that.

### Case G — Compensating Control Stops Operating

**Context:** A WAF rule named in the approval record is temporarily disabled during an incident while the bug remains.

**Assessment:** An approval condition changed; transition the exception to **REVIEW_REQUIRED/REVOKED** per policy and trigger response plans immediately rather than waiting for expiry.

### Case H — Bug Fixed Yet Suppression Remains

**Context:** Developer switched to parameterized SQL, tests pass, finding closed; `nosemgrep` still sits on the line.

**Assessment:** Remove suppression so regressions or future flaws aren't masked. Close the exception with fix evidence while preserving reviewer and audit history.

### Case I — Staging-Approved Exception Differs from Production

**Context:** A ZAP staging header finding was waived; production uses a CDN generating error pages lacking headers on a different path.

**Assessment:** Never carry staging exceptions over to production automatically. Identify distinct assets, environments, root causes, and approvals; test with DAST against real origins.

### Case J — Scanner Flags Same Finding on a New Line

**Context:** Semgrep flags a rule on line 86 in R1 and line 116 in R2 with unchanged logic.

**Assessment:** If stable finding matching confirms the same risk path, the exception can stay valid for that `findingId` until expiry. Yet if a new source/sink appears or code was copied to another service, treat it as a separate case requiring re-review.

### Case K — False Positive on GraphQL Root, Different Nested Path

**Context:** AppSec confirms `Query.document` enforces ownership properly, while `Project.documents` queries the repository directly.

**Assessment:** Never grant a module-wide "GraphQL BOLA" exception. Scope the false positive strictly to the verified root path; the nested resolver needs its own finding and tests.

### Case L — Decision Violating Regulations

**Context:** A ticket holds team-lead approval, yet contractual/legal or corporate policy mandates fixing before deployment.

**Assessment:** That approval **lacks authority or is non-exemptible**. Escalate to appropriate governance and enforce mandatory policy. Never legitimize it simply by filling `reason/approvedBy/expiresAt`.

## 26. Practice Exercises

### Exercise 1 — Classify True Nature

Three cases:

1. Semgrep flags `innerHTML`, yet data is a developer-authored constant with zero user input.
2. CodeQL proves SQL injection; the team cannot fix it yet.
3. ZAP skips an endpoint due to login timeout.

**Task:** Choose `FALSE_POSITIVE`, `TEMPORARY_RISK_ACCEPTANCE`, or `COVERAGE_GAP` and justify with evidence.

**Hint:** (1) potentially false positive **for that exact path** post-review; (2) true positive needing remediation/risk acceptance; (3) coverage gap, never fixed.

### Exercise 2 — Write Substantiated Rationale

Rewrite "not fixed due to upcoming release" into an exception request containing risk path, impact, delay cause, verified controls, owner, ticket, `targetFixAt`, expiry, and revocation triggers.

**Additional requirement:** Never call a real risk a false positive.

### Exercise 3 — Verify Scope

Exception applies to:

```text
GET /api/documents/{id}
Role: VIEWER, tenant Alpha, own private document
Environment: staging
```

Scan finds BOLA on `PATCH /api/documents/{id}` in production between tenants Alpha and Beta.

**Question:** Does the exception apply? Why?

**Hint:** No: method, environment, and owner/tenant scenario all differ. Never match solely by URL template or CWE.

### Exercise 4 — Time Boundary

`effectiveFrom=2027-02-01T00:00:00Z`, `expiresAt=2027-03-01T00:00:00Z`. Evaluate state at:

- `2027-02-01T00:00:00Z`
- `2027-02-28T23:59:59Z`
- `2027-03-01T00:00:00Z`

**Hint:** Under `[start, end)`, the first two instants can be active if approval/controls/scope hold; the final instant is already expired.

### Exercise 5 — Who May Approve?

An engineer files a finding, writes `approvedBy=engineer` in YAML, and opens a PR bypassing the gate.

**Task:** Specify checks for trusted identity, scope/version digest, authorization, separation of duties, and auditing.

### Exercise 6 — Conditional Approval

The risk owner approves provided WAF rule X and DB least privilege are verified. Three days later, the WAF rule is disabled.

**Question:** What should CI/review processes do?

**Hint:** Stop applying the exception automatically; check control health, revoke/review/escalate per policy, and find alternative mitigations.

### Exercise 7 — Suppression and Coverage

A PR adds `nosemgrep` on one line and adds an entire directory path to `.semgrepignore`.

**Task:** Distinguish narrow suppression from coverage reduction; design a test proving other code hitting the same rule still gets scanned.

### Exercise 8 — Dismissal Without Expiry

A code-scanning platform lets alerts be dismissed yet lacks a mandatory `expiresAt` field.

**Task:** Design an external risk register plus scheduled CI check tracking expiration dates, review states, and post-expiry reopening.

### Exercise 9 — Production Test Waiver

Payment mutations cause side effects so production cannot be actively fuzzed.

**Task:** Write a testing waiver distinct from vulnerability acceptance, stating sandbox tests, evidence, scope, owner, expiry, and coverage disclosure.

### Exercise 10 — Finding Shifts Line Numbers

An approved exception binds `FIND-2841` to an older code path; after refactoring, line numbers and rule IDs shift.

**Task:** Decide whether exemption continues using stable identity, semantic equivalence, and approval scope; explain when re-review is mandatory.

### Exercise 11 — Dashboard

A project has 7 open confirmed findings, including 2 unexpired accepted risks, 1 expired exception, and 3 false-positive suppressions.

**Question:** Can you report "2 findings fixed because accepted"? How should metrics be reported?

**Hint:** No. Accepted risks remain open confirmed; expired items are tracked separately and may block; false-positive suppressions are a different triage outcome.

### Exercise 12 — Renewal Proposal

An exception has been renewed twice; risk stayed unchanged while target fix dates keep slipping.

**Task:** Write decision criteria requiring higher authority, delay reasons, control proof, alternative mitigations, and hard final deadlines. Never bump expiry while reusing old approvals.

## 27. Pre-Exception Checklist

- [ ] Finding triaged sufficiently to distinguish **true positive, false positive, and coverage gap**.
- [ ] `exceptionType` matches the decision: false-positive suppression, temporary risk acceptance, or test waiver.
- [ ] Stable exception ID, finding ID, and risk path reference included.
- [ ] Exact service/repository/application namespace specified.
- [ ] Scoped by environment, route/method/parameter, or source/sink/symbol where applicable.
- [ ] Never scoped to an entire CWE/rule/repository when rationale covers only one path.
- [ ] Rationale cites facts rather than bare claims like "tool noisy", "deadline", or "internal".
- [ ] Includes evidence from Semgrep/CodeQL or ZAP, control checks, and build version.
- [ ] Includes proper impact, exploitability, exposure, and residual risk assessment.
- [ ] Compensating controls are **verified active** with monitoring owners.
- [ ] Clear remediation ticket/plan, deadline, and accountability present.
- [ ] Requester, risk owner, security reviewer, and approver set per policy.
- [ ] Approver holds authority matching the risk tier.
- [ ] Separation of duties enforced where required by policy.
- [ ] Approval verified from a trusted workflow, not a self-declared YAML flag.
- [ ] Approval bound to scope version/digest to prevent post-sign-off tampering.
- [ ] Parseable `effectiveFrom` and `expiresAt` with explicit timezone.
- [ ] Expiry within policy maximums; no indefinite dates.
- [ ] `nextReviewAt`, monitoring schedule, and pre-expiry warnings configured.
- [ ] At exact `expiresAt`, CI stops honoring the exception.
- [ ] Renewals require fresh rationale/assessment/approval rather than editing dates.
- [ ] Early revocation triggers set: exploit, rising exposure, failed control, scope shift, revoked approval.
- [ ] Scanner suppressions preserve raw evidence and scan coverage.
- [ ] Semgrep `nosemgrep`/exclusions scoped and reviewed alongside ticket references.
- [ ] CodeQL/SARIF dismissals linked to logical findings and governance records.
- [ ] ZAP filters do not mask routes/identities that still require scanning.
- [ ] Scanners never disabled across whole rules/files just to make reports "clean".
- [ ] New code or new findings with the same CWE do not auto-inherit old exceptions.
- [ ] CI distinguishes `PASS_WITH_APPROVED_EXCEPTIONS` from risk-free `PASS`.
- [ ] Coverage gaps, auth failures, and parse errors reported separately rather than passing.
- [ ] Unit tests cover expired/unauthorized/wrong-scope/revoked-approval cases.
- [ ] Audit trail captures actor, timestamp, decision, version, and evidence.
- [ ] Reports/dashboards continue surfacing residual risk, owner, expiry, renewals, and status.
- [ ] Once verified fixed, exceptions and suppressions are closed/removed while regression tests keep running.
- [ ] Zero tokens, cookies, secrets, or PII stored in exception fingerprints/reports.

**Conclusion:** A sound security exception is not merely **"ignoring an alert"**. It is an **evidence-backed, accountable decision**, tightly bounded by **finding/risk path, asset, environment, and operation**, **approved by an authorized party**, carrying an **explicit expiration**, compensating controls, remediation plan, and revocation triggers. For **SAST** (Semgrep/CodeQL), avoid suppressions that blind code scanning; for **DAST** (ZAP), never equate alert filters with missing coverage. Inside **CI/CD**, policy engines must verify approvals, scope, and expiry at enforcement time, keep findings and residual risk honestly visible, and reject expired or tampered exceptions. That foundation lets DevSecOps teams prioritize risks transparently while maintaining test quality and remediation momentum.

## References

- [OWASP Vulnerability Management Guide](https://owasp.org/www-project-vulnerability-management-guide/) — triage, vulnerability management, and remediation lifecycle.
- [OWASP ASVS](https://owasp.org/www-project-application-security-verification-standard/) — application security verification requirements and scope.
- [NIST SP 800-37 Rev. 2 — Risk Management Framework](https://csrc.nist.gov/pubs/sp/800/37/r2/final) — governed risk decisions, acceptance, and monitoring.
- [NIST SP 800-30 Rev. 1 — Guide for Conducting Risk Assessments](https://csrc.nist.gov/pubs/sp/800/30/r1/final) — assessing likelihood and impact.
- [NIST SP 800-53 Rev. 5](https://csrc.nist.gov/pubs/sp/800/53/r5/upd1/final) — control frameworks, authorization, and security governance.
- [NIST SSDF — Secure Software Development Framework](https://csrc.nist.gov/projects/ssdf) — tracking, detecting, fixing, and verifying flaws across the SDLC.
- [MITRE CWE](https://cwe.mitre.org/) — weakness taxonomy; never use CWE alone as an identity key.
- [FIRST CVSS](https://www.first.org/cvss/) — technical severity scoring, best paired with risk context.
- [Semgrep Documentation](https://semgrep.dev/docs/) — rules, suppressions, triage, and version-specific scan configs.
- [CodeQL Documentation](https://codeql.github.com/docs/) and [GitHub Code Scanning Documentation](https://docs.github.com/en/code-security/code-scanning) — SARIF results, triage/dismissal, and alert workflows.
- [OASIS SARIF v2.1.0](https://docs.oasis-open.org/sarif/sarif/v2.1.0/sarif-v2.1.0.html) — results, suppressions, and fingerprints in static analysis reports.
- [OWASP ZAP Documentation](https://www.zaproxy.org/docs/) — alerts, Alert Filters, Contexts, scan policies, and authentication.
