# Review Closure Criteria

## Learning Objectives

After this lesson, learners can:

1. Explain what **closing a security design review** means; distinguish review completion, conditional design approval, release approval, and risk acceptance.
2. Define verifiable exit criteria covering **scope, threat models, security invariants, architectural decisions, findings, evidence, owners, and deadlines**.
3. Classify findings by risk severity and remediation state; know when to close, when to block, and when an approved exception or compensating control applies.
4. Assemble an evidence package proving **least privilege, secure defaults, defense in depth, failing securely**, trust boundary controls, and attack-surface minimization were addressed.
5. Design a decision gate (*review gate*) specifying accountable owners, continuation conditions, reopen triggers, and post-deployment verification.
6. Practice evaluating a distributed system to decide **CLOSED / CONDITIONAL / BLOCKED** using data rather than intuition.

## 1. Closing a Review Does Not Mean "Zero Vulnerabilities Remain"

A development team builds an on-demand report export API. The architecture uses a gateway, asynchronous workers, and object storage. The review session identifies cross-tenant report access risks, overly long-lived download URLs, and missing export audits.

At the end of the meeting, the team concludes "questions were discussed" and flips the review ticket to `Done`. Yet no permission checks exist in the worker, URL lifetimes remain undecided, and audits lack an owner or plan. Closing at this point turns **having met** into **proof of safety**—an unfounded leap.

In the **Design review** chapter of `SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES`, *closing a review* means issuing a defensible decision that **evaluation requirements have been met with appropriate evidence and remaining risks have been remediated or accepted by the proper authority**. Reviews never guarantee invulnerability; they establish clear decision gates before proceeding with design or deployment.

### 1.1. Statuses to Distinguish

| Status | Meaning | Next action |
| --- | --- | --- |
| **OPEN** | Gathering architecture, threat models, requirements, or evidence | Continue analysis |
| **BLOCKED** | Critical gaps, unresolved risks, or mandatory unmet conditions exist | Do not pass the defined gate; fix and re-evaluate |
| **CONDITIONAL** | Design may proceed **within explicit scope and conditions**, with work remaining before the next gate | Track conditions, owners, deadlines, and release gate |
| **CLOSED / ACCEPTED** | Exit criteria for the **defined review scope** have matching evidence and approvals | Preserve records; proceed with next implementation/testing steps |
| **REOPENED** | Evidence shifts, design changes significantly, or new risks affect prior conclusions | Reopen affected items and re-evaluate before continuing |

Status names are reference models; tracking tools may use different labels. What matters is never conflating **closing discussion** with **approving production release**.

### 1.2. Three Distinct Decisions

- **Design review completed:** scope and options examined; every finding has a clear status, evidence, and decision.
- **Design approved / conditionally approved:** architecture accepted within concrete scope, potentially carrying conditions to finish later.
- **Release/deployment approved:** live artifacts, configs, and tests pass the corresponding release gate.

A diagram can pass a design review while control evidence is still an **owned test plan**, whereas the production gate must prove those controls are genuinely active. Reviews never exempt systems from deployment gates.

## 2. Establish the Evaluated Scope and Architectural Baseline

Without clear scope, closing a review holds only for an ill-defined mental picture. Before concluding, document **which design revision, environments, data flows, and exclusions were reviewed**.

### 2.1. Minimum Scope Profile

| Element | Must specify |
| --- | --- |
| `review_id` | Stable review identifier linked to the change/project |
| `system/service` | System name, owning team, business function |
| `architecture_revision` | Diagrams, ADRs, commit/spec, or referenced design revision |
| `in_scope` | Endpoints, workflows, services, environments, tenants, data, async flows |
| `out_of_scope` | Excluded elements and rationale; whether another review covers them |
| `trust_boundaries` | Client–gateway, service–service, queues, data, third parties, control plane |
| `assumptions` | Identity, permission, config, infrastructure, partner, and default-state assumptions |
| `reviewers` / `owner` | Reviewers, implementation owner, risk approver |
| `decision_gate` | What this decision permits: coding, canary rollout, or production |

Example good scope statement:

> Review of design `report-export v2`, covering job-creation API, queue, worker, object storage, and report download URLs in production; examines tenant isolation, access permissions, resource lifetimes, telemetry, retries, and async failures. Excludes internal report calculation algorithms, which are covered by a separate linked review.

"Reviewed security of the reporting system" is far too vague to prove coverage.

### 2.2. Trust Boundary Diagrams Must Match the Real System

```mermaid
flowchart LR
    U["User / browser"] --> G["API Gateway"]
    G --> A["Report API"]
    A --> DB[("Job / ownership DB")]
    A --> Q[("Message queue")]
    Q --> W["Report worker"]
    W --> OBJ[("Private object storage")]
    OBJ --> D["Download URL / response"]
    D --> U
    ID["Identity / policy service"] --> A
    ID --> W
    A --> LOG["Audit / telemetry"]
    W --> LOG
```

In the review, ask:

1. Where is caller identity verified? Does the worker trust self-declared `user_id` inside messages?
2. At which steps are permissions checked on `report_id`, `tenant_id`, and object keys?
3. Can duplicated, delayed, or tampered messages trigger unauthorized data exports?
4. Does object storage expose any direct access paths outside user-scoped URLs?
5. If the policy service or audit sink fails, how do the API and worker respond?
6. Do admin, batch, webhook, debug, or failover paths bypass the gateway?

**Closure criterion:** all impactful flows and boundaries must be identified, or unexamined areas must be recorded as **explicit limitations and owned tasks** before the relevant gate.

## 3. Security Invariants: Exit Criteria Must Address Protection Outcomes

Checklists listing only "uses TLS," "has logs," or "has a WAF" fail to explain whether an architecture is secure. Those tools are implementation choices; **security invariants** are the properties that must always hold.

### 3.1. Example Invariants for a Report Export Service

- **Identity:** only validly authenticated principals may submit or query their own jobs.
- **Authorization:** users read only reports belonging to their current tenant and permission scope; never treat guessable/unguessable IDs alone as proof of ownership.
- **Async boundary:** workers never trust self-declared `tenant_id` or `role` inside payloads; they verify provenance and authoritative context.
- **Confidentiality/data:** object storage is never public by default; download URLs restrict object, action, and lifetime.
- **Idempotency:** repeated requests/events neither duplicate exports nor broaden permissions.
- **Fail-safe:** when permissions cannot be verified, return no data and never promote jobs to permitted.
- **Accountability:** creation, downloads, permission changes, and security errors leave sufficient investigation trails.
- **Isolation:** one tenant's access never allows reading another tenant's objects, messages, or logs.

### 3.2. Mapping Secure Design Principles

| Principle | Closure question | Appropriate evidence |
| --- | --- | --- |
| **Least privilege** | Do workloads, users, and admin tools hold only required permissions? | Principal–action–resource matrix, IAM policies, negative tests |
| **Secure by default** | Do default configs deny sensitive access and keep data private? | Default configs, tests missing identity/policy |
| **Defense in depth** | When one layer fails or is bypassed, does an independent layer hold? | Flow diagrams, threat scenarios, gateway-bypass tests |
| **Fail-safe error handling** | On missing auth data, policy errors, timeouts, or bad messages, does access stay closed? | Fault injection, error-state decision tables |
| **Trust boundaries** | Are inputs from clients, brokers, and partners verified at receipt? | Data flows, contracts, input validation, source auth |
| **Attack surface reduction** | Are any unneeded endpoints, permissions, routes, secrets, or integrations left open? | Route/IAM inventories, removal/disable decisions |
| **Accountability** | Are trails sufficient to show who changed what, when, and under which policy? | Audit schemas, access controls, integrity/failure tests |

One invariant can be satisfied by various controls. Reviewers reconcile **actual evidence and execution paths**, rather than scoring by layer count.

## 4. Manage Findings Without "Closing Because It Was Noted"

### 4.1. Every Finding Needs a Resolution Record

| Field | Mandatory content |
| --- | --- |
| `finding_id` | Unique ID linking review and documents |
| `scenario` | Actor, preconditions, attack path, and impact |
| `affected_scope` | Flows, endpoints, systems, versions, and environments |
| `security_invariant` | Which protection condition is threatened |
| `risk_rating` | Risk level explaining exposure, exploitability, and impact |
| `remediation` | Planned design change or control |
| `owner` / `due_at` | Accountable person and target completion date |
| `evidence` | Tests, configs, ADRs, code, threat models, or verifications |
| `status` | Open, fixed & verified, not applicable, time-bounded risk accepted |
| `approval` | Who vetted solution adequacy and who accepted any residual risk |

Example of a good finding:

> **DR-017 — Cross-tenant access via report download URL.** API signs URLs from client-sent `report_id` without checking resource ownership. Attackers knowing another tenant's ID can request URLs. **Impact:** financial data exposure. **Fix:** API checks tenant and read rights against authoritative store before signing; signed URL restricts key/action/TTL. **Closure evidence:** cross-tenant integration tests return denied, decision audits present, private object storage verified. **Owner:** Report API team.

"Improve URL security" gives others nothing concrete to verify.

### 4.2. Finding Statuses and Closure Conditions

| Status | When to use | Counts as resolved for review? |
| --- | --- | --- |
| **OPEN / INVESTIGATING** | Design missing, impact preconditions unverified | No; track or block by risk level |
| **FIX PROPOSED** | Solution proposed without evidence yet | Incomplete; viable as a design-gate condition |
| **FIXED / VERIFIED** | Control deployed within required scope, matching tests PASS | Yes, if evidence matches scope |
| **NOT APPLICABLE** | Evidence proves scenario does not exist in review scope | Yes, if assumptions and evidence sources are clear |
| **MITIGATED** | Compensating control lowers risk while root cause persists | Only per policy; retains residual risk and root-fix plan |
| **RISK ACCEPTED** | Authorized party accepts residual risk in concrete scope/timeframe | Conditional; not `FIXED` |
| **DEFERRED** | Shifted to later milestone/gate with owner and blocking criteria | Only if gate policy permits and no forbidden risk opens |
| **FALSE POSITIVE** | Flawed premise proven wrong | Yes; retain rationale and re-checkability |

Never mark `FIXED` when only a PR exists, tests haven't run, or production still runs older artifacts. Conversely, `NOT APPLICABLE` requires system-condition proof—never simply "we don't think it'll be exploited."

### 4.3. Severity Does Not Replace Context Assessment

CVSS or technical severity helps with concrete vulnerabilities, yet design findings involve **authorization logic, data paths, defaults, service privileges, and business abuse**. Risk rating must consider:

- Actors and reachability: Internet, internal networks, partners, admins, other tenants.
- Assets and impact: personal data, payments, elevated privileges, integrity/availability.
- Exploitation conditions: auth required, ID guessing, specific roles or configs.
- Whether existing controls genuinely block the attack path.
- Blast radius if a service or credential is compromised.
- Information trustworthiness and unverified assumptions.

A cross-tenant flaw can block a review even without a CVE or active exploitation. "No attacks observed" is never proof no vulnerability exists.

## 5. Five-Part Review Closure Gate Criteria

Five groups make decisions repeatable across projects and reviewers.

### 5.1. Gate A — Sufficient Scope and System Understanding

Passes when:

1. Clear `architecture_revision` and owner exist, not relying on stale diagrams.
2. Data flows, asset classifications, sensitive data, third parties, and main trust boundaries are identified.
3. Scope includes primary paths, error paths, admin, batch, async, failover, and impactful integrations.
4. Assumptions about service identity, authorization, networking, retention, and deployment are verified or have verification deadlines.
5. Excluded items have separate reviews or explicit acceptance rationale.

**Fails** if the API added direct backend routes behind the gateway while reviewers saw only gateway-routed diagrams.

### 5.2. Gate B — Clear Security Requirements and Architectural Decisions

Passes when:

1. Security invariants are expressed as testable behaviors.
2. Every critical invariant maps to controls and enforcement points.
3. **Least privilege, secure defaults, defense in depth, fail-safe**, tenant isolation, secret handling, and auditing are addressed.
4. Threat scenarios cover new or complex boundaries, especially untrusted inputs, async flows, and partners.
5. Alternatives and major trade-offs are documented in ADRs or linked decision records.

**Fails** if docs say only "authentication exists" without identifying which service checks resource permissions.

### 5.3. Gate C — Traceable Evidence and Verification Plans

Passes when:

1. Evidence fits the risk: threat models, policy reviews, prototypes, security tests, IAM/configs, fault injection, or flow analysis.
2. Each piece of evidence states version/scope/run conditions, owner, and result.
3. Tests specify **expected outcomes on unauthorized paths**, not merely the happy path.
4. For unbuilt controls, test plans and **unbypassable downstream gates** exist prior to PASS.
5. Drift detection catches if controls change or disable post-review.

**Fails** if "tested" lacks build version, tenant, or tested boundary details.

### 5.4. Gate D — Findings Decided and Residual Risks Governed

Passes when:

1. Zero findings exceeding **organization-defined blocking thresholds** remain unhandled or lack authorized exceptions.
2. Fixed findings carry evidence matching invariants and scope.
3. Deferred findings have clear owners, deadlines, and block/proceed gates.
4. Mitigations/compensating controls are tested at actual enforcement points; limits and residual risks stated.
5. Risk acceptances record authorized approver, scope, rationale, expiry, and reopen triggers.

**Fails** if an unauthorized data-access finding remains open while reviewers close the ticket on a promise to "look later."

### 5.5. Gate E — Accountable Decisions, Approvals, and Next Lifecycle

Passes when:

1. Decision record states status, scope, version, decision-makers, and date.
2. Release, migration, rollback/fail-safe, and monitoring conditions are handed off to owners.
3. Residual-risk approvers are **never conflated** with someone merely reviewing code.
4. All `CONDITIONAL` items have automated enforcement blocking premature progression, not merely prose comments.
5. Reopen triggers exist for when architecture, data, or assumptions shift.

**Fails** if a review closes `CLOSED` with nobody accountable for unfinished conditions.

### 5.6. Gate Summary Table

| Gate | Core question | Minimum condition to close |
| --- | --- | --- |
| **A — Scope** | Did we inspect the right system and data flows? | Revision, diagrams, assumptions, and boundaries confirmed |
| **B — Security design** | Do protection goals and controls align? | Clear invariants and enforcement mappings |
| **C — Evidence** | Is there proof validating claims? | Evidence linked to controls, tests, or downstream gates |
| **D — Findings** | How are remaining risks handled? | No unresolved blockers; valid exceptions/owners |
| **E — Decision** | Who approved and what happens next? | Authorized decision, conditions, deadlines, reopen triggers |

Never collapse this table into a percentage score. Completing 95% of items while leaving one cross-tenant data leak still leaves the review **BLOCKED**.

## 6. Close, Conditionally Close, or Block: How to Decide

### 6.1. Illustrative Decision Logic

```text
function decide_review_gate(review):
    if review.scope_unknown_or_stale:
        return BLOCKED("Scope/architecture unconfirmed")

    if review.critical_security_invariant_unaddressed:
        return BLOCKED("Missing mandatory security guarantee")

    if review.has_unresolved_blocker_without_authorized_exception:
        return BLOCKED("Blocking finding unresolved")

    if review.evidence_is_insufficient_for_current_gate:
        return BLOCKED("Control unproven within gate scope")

    if review.has_authorized_deferred_conditions:
        if every_condition_has_owner_deadline_and_next_gate:
            return CONDITIONAL("Proceed only within approved scope/conditions")
        return BLOCKED("Condition lacks accountable owner")

    if review.approvals_complete and review.reopen_triggers_recorded:
        return CLOSED("Current gate criteria satisfied")

    return BLOCKED("Missing approvals or decision record")
```

This is **directional pseudocode**, not mandatory policy for all organizations. Blocker thresholds, risk-acceptance authority, and design-gate vs. release-gate distinctions belong in project governance rules.

### 6.2. When `CONDITIONAL` Is Appropriate

Conditional closure fits when remaining tasks **do not invalidate the design choice** and firm gates guard against premature exposure.

Appropriate:

- Review approves resource-based policy-engine architecture.
- Actual negative test implementation awaits code completion.
- Owner, test cases, "**block production rollout until PASS**" rule, and CI/release gate enforcement exist.
- Review closes at **design phase** as `CONDITIONAL`, never labeled `production ready`.

Inappropriate:

- Unknown whether the policy engine covers batch paths, yet production launch is permitted.
- Reproducible cross-tenant bug gets a "fix later" ticket with no compensating control or valid risk acceptance.
- Time-bound exception lacks expiration enforcement or reopen conditions.

### 6.3. Approving an Exception Does Not Erase the Finding

**Risk acceptance** accepts residual risk within explicit scope and duration; it is not proof the bug is fixed. Minimum exception record:

| Field | Content |
| --- | --- |
| `exception_id` | ID and link to finding |
| `scenario` | Attack path, data/assets, and impact |
| `scope` | System, environment, client/tenant, duration |
| `residual_risk` | Remaining risk level and mitigation limits |
| `compensating_controls` | Location, config, live enforcement evidence |
| `owner` / `risk_approver` | Remediation owner and authorized acceptor |
| `expiry` / `review_date` | Expiration and reassessment milestone |
| `stop_conditions` | When operations must halt or review must reopen |
| `remediation_plan` | Root-cause fix steps and target evidence |

An open-ended exception or "project team accepts it" is weak governance. Where mandatory regulations or controls cannot be waived, internal exceptions **cannot override** them.

## 7. What Evidence Suffices to Prove a Control?

### 7.1. Evidence Ladder by Maturity

| Evidence | Can prove | Cannot prove on its own |
| --- | --- | --- |
| **Design description** | Architectural intent and control placement | Controls running in code or production |
| **Reviewed policy/ADR** | Agreed rules and trade-offs | All call paths enforce the policy |
| **Code/config review** | Intended implementation at a specific version | Deployed version accuracy and zero drift |
| **Unit/security tests** | Certain code-layer behaviors | System-wide boundaries and production rollout |
| **Integration/negative tests** | Multi-component behavior including denied paths | Absence of unknown routes or unlisted dependencies |
| **Fault injection** | Behavior on dependency errors/timeouts/races | Coverage of all production incidents |
| **Production evidence** | Controls active on specific scope/digest now | Immunity to future bypasses |

Reviews combine multiple evidence layers. Required rigor matches the **gate and failure impact**. For customer-data APIs, negative tests and live policy configurations weigh far more than slides claiming "permissions are checked."

### 7.2. Test Cases Must Cover Denied Paths

| Scenario | Expected evidence |
| --- | --- |
| Valid user accesses own resource | Succeeds, accurate principal/action audit |
| Tenant A user accesses Tenant B's `report_id` | Denied; zero URL or sensitive metadata leakage |
| Unauthenticated / expired token | Denied at the right enforcement point |
| Worker receives forged `tenant_id` message | Rejected or re-verified against authoritative source |
| Policy service times out or returns malformed data | Sensitive operations never auto-permitted |
| Object storage URL expired / wrong object | Object unreachable; bounded TTL and permissions |
| Client retries same job | No duplicate side effects violating invariants |
| Direct call to internal / admin route | Cannot bypass authentication and authorization |
| Workload credentials revoked | Corresponding access drops within defined lag |
| Audit sink fails or drops events | Alerts fire and defined behavior holds; never falsely reports full auditing |
| Regional failover | Equivalent security configs preserved; never opens access |
| Role changes right before download | Permissions evaluated at proper boundary, avoiding stale authz |

Test data must be synthetic—never put live credentials or real customer info into logs, screenshots, or review reports.

### 7.3. Evidence Must Be Traceable

A bare `"test passed"` link means little without build context. Record at minimum:

```yaml
# Illustrative sample, not a mandatory tool schema.
evidence_id: E-DR-017-03
finding_id: DR-017
control: per_resource_tenant_authorization
architecture_revision: report-export-v2
artifact_digest: sha256:EXAMPLE_ONLY
environment: staging
test: cross_tenant_download_denied
result: PASS
verified_at: "2026-12-03T05:00:00Z"
owner: report-team
link: "internal://test-artifact/placeholder"
```

Values above are fictional and point to no real resources. In real projects, store links/IDs to appropriately access-controlled evidence tied to artifacts, policy revisions, environments, and verification dates.

## 8. Repeatable Review Closure Workflow

### 8.1. Flow from Preflight to Decision

```mermaid
flowchart TD
    A["Receive scope + architecture revision"] --> B["Confirm data flows, trust boundaries"]
    B --> C["Evaluate invariants and threat scenarios"]
    C --> D["Create / update findings + owners"]
    D --> E["Collect evidence and tests"]
    E --> F{"Unresolved blockers?"}
    F -->|"Yes"| G["BLOCKED: remediate or propose authorized exception"]
    G --> D
    F -->|"No"| H{"Unfinished conditions?"}
    H -->|"Yes"| I["CONDITIONAL: record conditions, owner, deadline, next gate"]
    H -->|"No"| J["CLOSED: approve current scope"]
    I --> K["Track release gates and reopen triggers"]
    J --> K
```

**Running the meeting:**

1. Present scope and changes since the last review.
2. Confirm invariants and critical attack paths.
3. Walk each open finding; ask which evidence proves its status.
4. Assess conditions for unimplemented changes.
5. Clarify residual risks and approval authority.
6. Record one single conclusion with rationale, conditions, and handoff owners.

Narrow changes do not need long synchronous meetings; async reviews work well provided audit trails and decision authority stay clear.

### 8.2. Separating Responsibilities

| Role | Primary responsibility |
| --- | --- |
| **System/feature owner** | Confirms scope, implements controls, leads remediation plans |
| **Security reviewer** | Evaluates threat models, invariants, evidence, and delivers technical assessment |
| **Platform/IAM/SRE owner** | Confirms infra policies, identity, telemetry, rollbacks/fail-safes |
| **Data/privacy owner (when relevant)** | Evaluates data flows, third parties, retention, privacy |
| **Risk approver** | Accepts residual risks within delegated authority when policy allows |
| **Release owner** | Ensures design-gate conditions are verified at the release gate |

In small teams one person may wear multiple hats, yet avoid letting the person proposing an exception self-certify "sufficiently safe" without proper review on major risks.

## 9. Reusable Review Closure Minutes Template

### 9.1. Concise, Actionable Decision Record

```text
REVIEW ID: DR-2026-042 (illustrative)
System: Report Export API + asynchronous worker
Architecture revision: report-export-v2 / ADR-12
Scope: production design, API, queue, worker, object storage, download
Review gate: design approval (not production release)

Security invariants:
  - Resource and tenant authorization at API + worker + download
  - Default deny for unpermitted data
  - Private object storage; signed URLs bounded by scope/lifetime
  - Audits for exports, downloads, and permission changes

Findings:
  DR-017 [HIGH] Cross-tenant signed URL
    Status: FIXED / VERIFIED
    Evidence: integration test E-017-03, policy review, config revision
  DR-018 [MEDIUM] Audit delivery on worker retries
    Status: DEFERRED
    Owner: Worker Team
    Due: before production canary
    Release condition: duplicate/retry + audit integrity tests PASS
  DR-019 [LOW] Metric labels overly detailed on dashboard
    Status: FIX PROPOSED
    Owner: Observability Team
    Due: before production; emit no personal identifiers

Residual risk: Describe test bounds, partner limits, and assumptions.
Decision: CONDITIONAL — code completion allowed;
          production release BLOCKED until DR-018/019 conditions pass.
Approvals: security reviewer + feature owner; risk approval if needed.
Monitoring: cross-tenant denials, job failures, audit pipeline health.
Reopen triggers: altered identity model, storage flow, URL policy, vendor, or scope.
```

Minutes need not copy this exact layout, yet must answer: **what was reviewed, what remains unfinished, who owns what, who decided, with what evidence, and as of when**.

### 9.2. Keep Sensitive Data Out of Review Records

Architecture diagrams, internal endpoints, permission lists, error logs, and authorization-bug proofs can aid attackers. Restrict review packages appropriately, store them in controlled locations, and omit passwords, private keys, live tokens, or unneeded customer data.

For test-environment evidence, use dummy IDs and artifact references. Broadly sharing PoC details creates new risks, making access governance part of the review workflow.

## 10. Practice Scenario: Should the Report Export Review Be Closed?

### 10.1. Context

A multi-tenant SaaS platform prepares to launch **activity data exports**. Design docs cover API, queue, worker, and storage. The first review finds four issues:

| Finding | Initial risk | Latest status |
| --- | --- | --- |
| **DR-101:** Report download API signs URLs from `report_id` without checking tenant | High | Fix PR open; cross-tenant tests not yet run |
| **DR-102:** Worker reads `tenant_id` directly from untrusted message | High | DB owner-lookup mechanism designed; unimplemented |
| **DR-103:** Download URLs carry TTL longer than business need | Medium | Shorter TTL and object-key limits proposed; config undeployed |
| **DR-104:** No alerts when the audit sink stops working | Medium | Health metric deployed in staging; fault injection unrun |

The dev team proposes:

> "Close the review because all four issues are known and have tickets. Remaining work will finish once coding wraps up."

### 10.2. Analysis Across the Five Gates

**Gate A — Scope:** passes if diagrams cover API, worker, storage, direct-access paths, and tenant boundaries. If batch/secondary routes or message producers are missing, scope still needs completion.

**Gate B — Design:** cross-tenant invariants and worker identity sources are written, yet owner lookup at the **execution point** and absence of bypasses need confirmation. Proposed fixes represent progress, not implementation evidence.

**Gate C — Evidence:** PRs are untested, configs undeployed, and fault injection unrun. Insufficient to prove live controls work.

**Gate D — Findings:** DR-101 and DR-102 risk cross-tenant data reads. Never mark "fixed" merely because PRs/tickets exist; both block production release.

**Gate E — Decision:** `CONDITIONAL` can be considered for the **design phase** if reviewers validate the architecture, assign owners/due dates, and enforce automated production blocking. **Never mark `CLOSED`/production approved** under current evidence.

### 10.3. Recommended Outcome

**Conclusion:** `BLOCKED` for production release. At the design gate, `CONDITIONAL` is viable once architectural options are confirmed, with explicit conditions enforced downstream.

**Pre-release conditions:**

1. DR-101: cross-tenant and unauthorized download tests PASS on target artifact; private storage and signed URL scoping verified.
2. DR-102: worker resolves permissions from authoritative store; messages forging `tenant_id` cannot export other tenants.
3. DR-103: TTLs and object-key rights configured, tested for expired URLs and cross-object reuse.
4. DR-104: audit sink outage tested, confirming detection/alerts and policy-aligned app behavior.
5. Owners and build/environment-matched evidence attached per condition; release gate runs final checks.

**Residual risks never vanish completely:** even if all tests pass, storage-provider faults or production–staging config drift can occur. Monitor drift and run canaries with stop conditions.

### 10.4. Self-Practice Question

Suppose DR-101 tests PASS, yet production uses a different ingress than staging that exposes a direct backend route via a legacy endpoint. Should you close the review?

**Hint:** passing tests on the tested route do not prove legacy routes are controlled. Update scope/data flows, test direct-origin calls, enforce backend authorization, reassess risk ratings, and **reopen findings or the review** because a core assumption broke.

## 11. Triggers to Reopen a Closed Review

Closing a review is a decision **bound to one design revision and set of assumptions**, never a blanket pass for arbitrary future edits.

Common re-evaluation triggers:

- Adding APIs, events, workers, cron jobs, or connectivity outside prior diagrams.
- Changing authentication/authorization models, policy engines, trust boundaries, or identity issuers.
- Adding partners, SDKs, storage/AI vendors, or changing data residency or processing purposes.
- Broadening service account rights, opening ingress/egress, or altering secret storage.
- Changing sensitive-data handling, tenant isolation, signed URLs, retention, or audits.
- Discovering bypass paths, high-impact vulnerabilities, security incidents, or invalidated test evidence.
- Changing compensating control nature, expired exceptions, or ineffective risk mitigations.
- Deploying versions/builds/configs materially diverging from the reviewed revision.

### 11.1. Scale Re-Evaluation to Change Scope

You do not always restart from scratch. Use a **delta review** when impact boundaries are provable:

1. Identify the change and affected invariants.
2. Reconcile data flows, trust boundaries, IAM, and dependencies.
3. Reopen affected findings; add new findings if new attack paths emerge.
4. Gather evidence for the new version and re-decide the gate.
5. Link the old review, delta review, and new artifact.

When delta bounds cannot be proven, widen the review rather than clinging to stale conclusions whose conditions no longer hold.

## 12. Common Mistakes That Close Reviews Prematurely

| Mistake | Risk | Fix |
| --- | --- | --- |
| "Meeting ended means review finished" | Findings lack decisions | Require decision records and exit criteria |
| "Ticket filed means handled" | Issues stay open with zero proof | Tie finding statuses to evidence/tests |
| "PR merged means control works" | Production config/artifacts may lag | Bind evidence to digests, revisions, and release gates |
| Reading only happy paths | Misses bypasses, auth bugs, retries, fail-safes | Negative tests, fault injection, cross-tenant checks |
| "WAF compensates for authz bugs" | WAFs struggle with resource-level permissions | Fix enforcement points; evaluate residual risks |
| Relying on single severity scores | Misses exploit paths and context | Analyze exposure, impact, boundaries, and controls |
| Accepting risks in chat comments | Missing scope, owner, expiry, authority | Formal exception records, expirations, triggers |
| Ignoring workers/batches | Async paths still process unauthorized data | Review full data flows |
| Approving production from design drafts | Execution unproven | Separate design gates from release gates |
| "No alerts means safe" | Telemetry may be broken or unprobed | Coverage/health checks and threat models |
| Not recording architecture revisions | Unclear which version conclusions cover | Attach ADRs/specs/builds/configs to decisions |
| Missing reopen triggers | Architecture shifts while stale approvals are cited | Define delta reviews and reopen triggers |
| Reviewers granting out-of-authority exceptions | Risks not accepted by right owners | Separate security assessment from risk approval |
| Marking CLOSED with severe blockers left | Sends false safety signals downstream | Clear blocking gate rules without ad-hoc overrides |

## 13. Security Design Review Closure Checklist

### A. Scope and Threat Model

- [ ] Clear `review_id`, owners, architecture revision, and environment scope exist.
- [ ] Data-flow diagrams, trust boundaries, critical assets, and sensitive data classes are present.
- [ ] APIs, workers, batches, webhooks, admin paths, failovers, and relevant vendors are examined.
- [ ] Key assumptions and out-of-scope items are recorded with rationale or linked reviews.
- [ ] Threat scenarios covering identity, permissions, data, side effects, and faults are identified.

### B. Controls and Invariants

- [ ] Security invariants are testable and mapped to enforcement points.
- [ ] Least privilege is checked across principals, actions, resources, tenants, and environments.
- [ ] Secure defaults, fail-safe handling, and missing identity/policy protections specify concrete behavior.
- [ ] Defense in depth, bypass paths, and attack-surface minimization are evaluated.
- [ ] Secrets, audits, retention, and privacy match processed data.

### C. Findings and Evidence

- [ ] Every finding has ID, scenario, risk rating, owner, deadline, and accurate status.
- [ ] Findings marked `FIXED` or `NOT APPLICABLE` carry verifiable evidence.
- [ ] Tests cover allow, deny, cross-tenant, dependency-failure, and race conditions as appropriate.
- [ ] Evidence matches the architecture revision, artifacts/configs, and target environment.
- [ ] Zero unresolved blockers remain; mitigations/exceptions are vetted and approved by proper authority.
- [ ] Residual risks, assumptions, and compensating control limits are documented.

### D. Decisions and Handoff

- [ ] Design review approval is distinguished from release approval.
- [ ] Clear `CLOSED`, `CONDITIONAL`, or `BLOCKED` status with verifiable rationale is recorded.
- [ ] Remaining conditions carry owners, deadlines, expected evidence, and unbypassable gates.
- [ ] Appropriate approvers signed off; risk acceptance is never merged into security review.
- [ ] Runbooks, monitoring, rollbacks/fail-safes, and drift alerts are handed off.
- [ ] Reopen/delta review triggers cover changes to architecture, permissions, data, partners, or threats.
- [ ] Review records reside under proper access controls without secrets or unneeded sensitive data.

## 14. Post-Lesson Self-Assessment

Try answering three questions before joining a live review:

1. **A "High" finding sits at `MITIGATED` without a root fix. Can the review close?**  
   Depends on policy, gates, risk-reduction proof, residual risk level, and approvers. Never treat mitigation as `FIXED` or bypass gates with unmet mandatory criteria.
2. **If a cross-tenant test PASSES in staging yet production uses different ingress paths, is the test enough?**  
   No. Verify production boundaries and configs, or block the release gate until matching evidence arrives.
3. **Who decides whether residual risk is acceptable?**  
   Authorized personnel under organizational governance; security reviewers provide technical evaluations yet cannot automatically accept every risk on behalf of asset owners.

Key lesson: when preparing to close a review, stop asking only **"Did we discuss everything?"**, and start asking **"Which evidence permits moving forward safely, and what stops the system from progressing if that evidence stops holding true?"**

## Conclusion

**Review closure criteria** transform security design reviews from casual discussions into verifiable architectural decisions. A review should close within its concrete scope only when **the system and trust boundaries are accurately defined, security invariants are clear, controls fit, findings have evidence-backed resolutions, residual risks have owners and authorized sign-offs, and follow-up conditions are gated**. Separating design gates from release gates, keeping decision trails, and defining reopen triggers let systems evolve safely without losing least privilege, secure defaults, defense in depth, and fail-safe execution.
