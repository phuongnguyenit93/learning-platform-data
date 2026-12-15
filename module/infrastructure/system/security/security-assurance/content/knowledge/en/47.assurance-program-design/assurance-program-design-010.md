# Recording Decisions in Security Assurance Program Design

## 1. Why Must an Assurance Program Record Decisions?

A **security assurance** program does more than run control checks and store reports. It must also make decisions: is the system ready for release, which findings must be fixed first, when to retest, which risks are accepted, which controls must change, and who holds decision authority. Storing only fragmented scan outputs, logs, and emails may tell an organization *what happened*, yet fails to explain *why an action was permitted*.

**Recording decisions** (decision recording) is the activity of creating, governing, and protecting structured records of major choices or approvals in an assurance program: the issue, scope, options, criteria, reviewed evidence, decision authority, conclusion, conditions, deadlines, and verification method. Such artifacts are commonly called **decision records** or **decision log entries**.

In the `SECURITY_SECURITY_ASSURANCE` module, decision records connect **security objectives → risks → requirements and security controls → testing/audits → decisions → remediation actions → post-verification evidence**. Without that decision link, identical evidence can trigger inconsistent actions across teams with unclear accountability.

**Example:** Before a release, testing finds a service account holds broader read access than least privilege allows. The product team requests shipping anyway because supplemental monitoring exists; security wants to hold the release. Three months later, auditors ask why that version deployed to production. A chat message saying "agreed to push to production" fails to show which risks were weighed, who held acceptance authority, whether compensating measures worked, or when a permanent fix was due. A timely decision record answers all of these.

### Learning Objectives

After this lesson, learners will be able to:

1. Classify decisions in security assurance and distinguish decision records from tickets, findings, reports, or execution logs.
2. Identify authorized decision makers, consulted roles, executors, and verifiers.
3. Design decision records with sufficient context, options, rationale, residual risk, conditions, and lifecycle.
4. Link decisions to objectives, assets, risks/controls, evidence, changes/releases, and remediation.
5. Build automated validation rules detecting unauthorized decisions, missing evidence, or overdue items.
6. Operate review, revocation/superseding, and auditing of decisions in a continuous assurance program.

## 2. Which Decisions Must Be Recorded?

You do not need separate records for trivial actions. Focus on decisions that **materially affect security posture, assurance scope, responsibility allocation, or residual risk**, especially those needing justification in future audits or investigations.

| Decision Category | Typical Questions | Related Records |
| --- | --- | --- |
| **Assurance scope** | Which assets, environments, and data flows are included or excluded? | System boundary, asset inventory, scope decision |
| **Objectives and controls** | Which controls mitigate a risk scenario, and why? | Security objective, risk register, control mapping |
| **Assessment methodology** | Which tests, pass/fail criteria, and evidence reliability bars apply? | Test plan, assurance case, evaluation record |
| **Architectural design** | Why was a given authorization, encryption, or network isolation design chosen? | Security Architecture Decision Record (SADR/ADR) |
| **Finding acceptance/remediation** | Must a finding block release or follow a remediation plan? | Finding, remediation ticket, risk treatment |
| **Control exceptions** | Is temporary baseline deviation permitted, and in what scope? | Exception request, compensation evidence, expiry |
| **Residual risk acceptance** | Who accepts remaining risk, and against which criteria? | Risk acceptance, risk owner approval |
| **Releases and changes** | Does this build qualify for promotion/deployment/acceptance? | Release gate, deployment verification, change ID |
| **Incident handling** | Isolate a service, revoke credentials, or roll back? | Incident decision log, runbook execution, post-review |
| **Closing assurance gaps** | What evidence proves a finding was resolved? | Verification record, closure decision |
| **Third parties** | Which assurances suffice for a dependency and what remains unknown? | Vendor assessment, contract scope, shared responsibility |

Decisions may reside in work-tracking tools, risk registers, or architecture repos. What matters is **traceability, accountability, history, and integrity**, not the storage tool's brand name.

### Distinguishing Decision Records from Related Artifacts

- **Risk register** captures risk scenarios, risk levels, owners, and current treatments. Decision records explain *why* a treatment was selected at a point in time.
- **Security finding** is an issue needing review/remediation. Decision records capture the conclusion and authority governing that finding.
- **Audit/test evidence** proves an observation or check outcome. Decision records capture how that evidence was interpreted and what decision followed.
- **Change ticket** coordinates rollout. Decision records clarify rationale, security constraints, and approval/rejection.
- **ADR** focuses on architectural rationale. A **Security assurance decision record** can be broader, covering risks, verification criteria, post-checks, and authority.

A ticket can embed the full decision record structure; there is no need to duplicate everything into a second document, provided data is versioned and traceable.

## 3. Properties of a Strong Decision Record

A trustworthy record exhibits six properties:

1. **Specific:** defines exact subjects, environments, actions, and limits; never write "approved deployment" when approving only a 5% canary.
2. **Evidence-backed:** links actual evidence, specifying versions, statuses, and timestamps of that evidence.
3. **Authorized:** the decision maker holds delegated authority for that risk category, system, and impact level.
4. **Actionable:** specifies accountable owners, conditions, deadlines, and verification criteria.
5. **Historical:** preserves prior decisions and subsequent updates; separates accepted, rejected, deferred, expired, and superseded.
6. **Reviewable:** states assumptions, re-evaluation triggers, and effective/expiration dates where applicable.

Compare two notes:

**Weak note**

> "Security reviewed. Approved to deploy; will check later."

Missing identity, authority, release version, finding, environment, evidence, risk, deadline, and post-verification criteria.

**Auditable record**

> "Approved 5% canary rollout of `REL-2026-021` to `payments-prod` with artifact digest `sha256:...` after authn/authz and artifact provenance checks passed per `RUN-891`; traffic expansion not yet authorized. Conditions: audit events ingested within 10 minutes per approved policy, owner `team-release`, check deadline 16:00 UTC. If unmet: halt rollout and execute linked recovery plan. Decision `DEC-073`, approver authority, and timestamp recorded in approval system."

The second example is illustrative; timing thresholds and canary sizes must follow each organization's policies. Records should link real evidence and real approvers rather than treating sample names or digests as production data.

## 4. Decision Authority and Segregation of Duties

**Participating in a discussion does not authorize someone to approve risk.** Before launching a decision log, programs need **decision rights**: rules specifying which roles decide which issues, at what impact and scope, along with escalation paths.

| Role | Typical Responsibility |
| --- | --- |
| **Decision owner / accountable approver** | Accountable for conclusion, verifying conditions and authority prior to deciding |
| **Risk owner** | Decides treatment or accepts residual risk within delegated scope |
| **Control owner** | Confirms control objective, effectiveness, checks, and remediation plans |
| **System/service owner** | Provides business context, impact, dependencies, and operability |
| **Security assurance assessor** | Evaluates evidence quality, remaining uncertainty, and objective conformance |
| **Implementer/remediation owner** | Executes decided actions and supplies outcome evidence |
| **Independent reviewer/auditor** | Reviews process, provenance, and decision completeness when needed |

An illustrative RACI matrix for decisions on a critical data-processing service:

| Activity | Service Owner | Control Owner | Security Assurance | Risk Owner | Platform |
| --- | :---: | :---: | :---: | :---: | :---: |
| Propose control change | R | **A** | C | I | R |
| Review control evidence quality | C | R | **A/R** | I | C |
| Remediate configuration finding | **A** | C | C | I | R |
| Accept residual risk within authority | C | C | C | **A** | I |
| Authorize deployment within defined gate scope | **A** | C | C | I | R |
| Verify runtime post-deployment | C | C | C | I | **A/R** |

This table is illustrative; actual approval authority depends on change type and risk level. Avoid letting the same person propose, approve, and independently evaluate an entire major decision when policy requires segregation of duties.

### Authority Must Bind to Scope

A risk owner may hold authority to accept risk for their own service yet lack authority over risks spanning multiple business units. A release manager may approve rollout steps without holding authority to waive data-protection obligations. Decision records must capture **delegation basis and authority scope**, not merely the name of who clicked Approve.

## 5. Minimum Structure of a Decision Record

A practical schema uses stable IDs and machine-checkable fields. Avoid stuffing everything into a single `comment` box.

| Information Group | Suggested Fields | Question to Answer |
| --- | --- | --- |
| Identification | `decision_id`, type, version, status | Which decision is this? |
| Problem | `problem_statement`, context, driver | What needs deciding and why now? |
| Scope | Asset/service, environment, system boundary, release/change | Where and to which version does it apply? |
| Assurance links | Risk ID, control ID, finding, exception, objective | Which objectives and risks are affected? |
| Options | Alternatives, benefits, costs, consequences | Which paths were weighed? |
| Basis | Evidence IDs, test outcomes, timestamps, and versions | What is known, and at what confidence? |
| Assessment | Impact, likelihood/exposure, uncertainty, residual risk | On what conditions and assumptions does it rest? |
| Decision | Accepted/rejected/deferred, selected option, rationale | What is permitted or prohibited? |
| Authority | Approver identity/role, approval scope, timestamp | Who is accountable and authorized to decide? |
| Conditions | Scope bounds, compensation, actions, owners, due dates | What must hold for the decision to remain valid? |
| Lifecycle | Effective/expiry/review dates, triggers, supersedes/superseded_by | When must it be revisited? |
| Closure | Implementation, verification, evidence, closure | Was it executed properly and did risk fall? |

Not every decision type requires an expiration date. For instance, an architectural ADR can remain `accepted` until superseded. However, **time-bound exceptions and risk acceptances** require expiry dates or review cycles per policy; never treat them as perpetual approvals merely because a tool lacks an `expires_at` field.

### Recording Uncertainty

Evidence may be incomplete. Explicitly capture `unknown`, missing sources, and assumptions that could flip the conclusion. Never infer "no alerts" means "no risk," especially when tools lack coverage or log sources dropped.

## 6. Decision Lifecycle: From Proposal to Re-Evaluation

```mermaid
flowchart TD
    P["Propose decision\n+ objective, scope, owner"] --> E["Gather evidence\n+ options + risk"]
    E --> V["Consult and verify authority"]
    V --> D{"Conclusion"}
    D -->|Accepted| A["Record conditions, expiry, accountability"]
    D -->|Rejected| R["Record rejection rationale and next options"]
    D -->|Deferred| F["Record missing info, owner, deadline"]
    A --> X["Execute / communicate"]
    R --> H["Retain decision record"]
    F --> E
    X --> C["Verify effectiveness and outcomes"]
    C --> O{"Conditions still hold?"}
    O -->|Yes| M["Maintain and review on triggers"]
    O -->|No| N["Revisit, revoke, or supersede"]
    M --> N
    N --> P
    M --> H
```

Statuses need consistent definitions:

| Status | Meaning | Transition Criteria |
| --- | --- | --- |
| `proposed` | Not yet approved | Needs evaluation, consultation, and option documentation |
| `under_review` | Examining evidence and decision authority | Awaiting authorized conclusion |
| `accepted` | Option approved within scope and conditions | Moves to execution; does not automatically mean conditions are satisfied |
| `rejected` | Option denied | Record rationale and alternative actions as needed |
| `deferred` | Insufficient conditions to conclude | Record missing data, owner, and deadline |
| `effective` | Applicability conditions met and decision active | Distinguish from accepted if both statuses are used |
| `expired` | Validity period/conditions elapsed | Must not be used as active approval |
| `superseded` | Replaced by a newer decision | Link new decision; preserve history of old one |
| `revoked` | Withdrawn early by authorized party | Record rationale, impact, and recovery actions |

Some systems use a shorter status set. Pick a fitting model while keeping **approved** distinct from **executed and verified**. Never edit an old decision's contents to "retroactively justify" new facts; create a new version or change event with history.

## 7. Preparing Evidence and Evaluating Options

Reliable decisions require **clear problems, clear criteria, viable options, and properly scoped evidence**. Proposing one option is not always wrong, yet decision makers must record why alternatives were unsuitable or infeasible in context.

Option-analysis template:

| Criterion | A. Fix Before Release | B. Deploy with Temporary Mitigation | C. Defer / Strip Feature |
| --- | --- | --- | --- |
| Security risk reduction | Resolves root cause if tests pass | Partial reduction; residual risk remains | Avoids exposure if path is cleanly blocked |
| Business impact | Depends on fix/test duration | Keeps schedule yet requires monitoring | Delays or narrows functionality |
| Required evidence | Regression tests, permission readback | Compensating control evidence, privilege bounds, telemetry | Proof route/feature disabled and unreachable |
| Dependencies | Engineers to fix and release process | Authorized risk acceptor, expiry, and owner | Release/ops signoff on scope |
| Applicability conditions | Fixed and verified on exact artifact | Only if policy permits, monitoring holds, and valid risk acceptance exists | Verified feature isolation and operability |

Decisions must weigh both **functional impact and security impact** across options. Delaying a release can carry operational risk; rolling back can be unsafe if database schemas changed. Key costs and assumptions must be recorded, rather than saying only "because of the deadline."

### Evidence Quality

Attached evidence should include:

- Trusted IDs and sources: test runs, pipeline runs, log events, configuration snapshots, reports, assessments.
- Timestamps and timezones, environment, subject, and version/commit/artifact digest.
- Inspection scope, test cases or criteria, and `pass/fail/unknown` outcomes.
- Missing-data conditions, limitations, and confirmers where needed.
- Retrievability of the exact version viewed at approval time—not just a URL to a live-changing dashboard.

**Evidence quality** differs from **decision quality**: accurate data can still be misinterpreted; a reasonable initial decision may need re-evaluation when new risks appear.

## 8. Risk Acceptance, Control Exceptions, and Release Approvals Are Not Equivalent

These distinct decisions are often mixed in a single chat thread:

| Type | Meaning | Typical Authority | Key Conditions |
| --- | --- | --- | --- |
| **Risk acceptance** | Authorized party agrees to bear residual risk within defined scope | Risk owner per authority matrix | Risk scenario, residual risk, rationale, scope, duration/review triggers |
| **Control exception** | Temporarily permits non-conformance to a specific requirement/control | Exception approver plus risk owner when residual risk exists | Control ID, rationale, compensation, owner, remediation deadline |
| **Release approval** | Permits a release or rollout phase under defined criteria | Release/change approver per policy | Artifact/release ID, gate outcomes, environment, post-checks |
| **Finding closure** | Confirms finding was treated/assessed against closure criteria | Delegated control owner/assessor | Version-matched evidence, verification outcomes, residual findings |
| **Architectural decision** | Selects a long-term technical approach after weighing trade-offs | Architecture/security decision authority | Assumptions, options, consequences, and review triggers |

**Approving a release does not automatically accept all risks.** If a release fails an important control, disposition it under the matching authority. Likewise, a valid exception never waives the obligation to collect evidence proving compensating controls work.

In emergencies, certain steps may be streamlined under emergency-change policy, provided urgency rationale, decision maker, timestamps, limits, and post-verification are recorded. Never backdate approvals to pretend standard steps finished prior to deployment.

## 9. Practical Example: Temporarily Accepting Over-Broad IAM Permissions

Suppose service `reporting-api` has service account `reporting-exporter` holding read privileges across a data zone beyond requirements. Cutting permissions immediately could break reporting jobs because dependency analysis is incomplete. Yet keeping broad permissions creates out-of-purpose data-read risk.

**Step 1 — Define the problem.** Link `RISK-DATA-012`, `CTRL-IAM-04`, finding `FND-204`, and affected production assets. Describe the gap between effective permissions and baseline, rather than saving only policy text diffs.

**Step 2 — Gather evidence.** Record pre/post IAM policy revisions, effective-permissions test results, allowed and denied access paths, data classification, job dependencies, log/audit coverage, and verification timestamps.

**Step 3 — Evaluate options.** Tighten permissions and test pre-release; isolate the job from sensitive data; or temporarily accept broad permissions with compensating controls if policy allows.

**Step 4 — Authorized decision.** The delegated risk owner decides residual risk and scope. Control owner/assurance records the baseline deviation and inspection conditions. Implementers execute strictly what the decision authorizes.

**Step 5 — Post-verification and expiry.** Link full fix schedule, negative permission tests, runtime permission readback, and post-deploy evidence. Upon expiry without fixes, automatically escalate or terminate the exception per policy rather than renewing by default.

The YAML sample below illustrates structure only—**it is not a production-applicable decision**:

```yaml
schema_version: "1.0"
decision_id: DEC-2026-071
title: "Temporary handling of broad read permissions for reporting-exporter"
decision_type: risk_acceptance_with_control_exception
status: accepted
created_at: "2026-11-18T08:00:00Z"
decided_at: "2026-11-18T09:30:00Z"
scope:
  service_id: svc-reporting-api
  asset_ids: [iam-role-reporting-exporter]
  environment: production
  cloud_account: acct-reporting-prod
  change_id: CHG-2026-490
context:
  problem: "Effective permissions exceed the baseline required by the export job"
  risk_ids: [RISK-DATA-012]
  control_ids: [CTRL-IAM-04, CTRL-LOG-03]
  finding_ids: [FND-204]
  data_impact: high
alternatives:
  - id: fix_now
    description: "Reduce permissions and complete full testing before release"
  - id: isolate_and_monitor
    description: "Restrict access sources and monitor during remediation"
  - id: defer_release
    description: "Defer the report-export job"
decision:
  selected_option: isolate_and_monitor
  rationale: "Temporary option assessed as controllable over a short window"
  residual_risk: high
  uncertainty: "Not all scheduled-job dependency paths have been tested yet"
  approver_role: delegated-business-risk-owner
  approval_record: approval-982
  conditions:
    - "Only the designated service identity may use the temporary privilege"
    - "Security audit ingestion is active and probe-verified"
    - "Do not expand data scope beyond the assessed boundary"
evidence:
  - id: iam-effective-permissions-221
    observed_at: "2026-11-18T08:15:00Z"
    environment: production
  - id: logging-ingestion-probe-772
    observed_at: "2026-11-18T08:30:00Z"
owners:
  remediation_team: team-data-platform
  control_owner_team: team-iam-security
  reviewer_team: team-security-assurance
validity:
  effective_from: "2026-11-18T09:30:00Z"
  expires_at: "2026-11-25T09:30:00Z"
  review_trigger:
    - "IAM policy or data flow changes"
    - "Audit logging stops operating"
verification:
  required: "Permission negative tests and runtime readback post-remediation"
  due_at: "2026-11-24T18:00:00Z"
  completion_evidence: null
supersedes: null
```

In practice, `approval_record` must trace to approver identity, timestamp, authority, and signature or audit trail per organizational rules. `residual_risk: high` is not validly acceptable in every organization; check risk appetite and authority policies. Because this sample has no completion evidence yet, **the finding cannot be considered closed**.

## 10. Architectural Example: Choosing a Secrets Management Approach

Suppose a team chooses between two options:

- **Option A:** secrets stored encrypted in application config and decrypted at deploy time.
- **Option B:** workload identity retrieves secrets from a secret manager at runtime with access controls and audit events.

A security ADR might record:

| Item | Illustrative Content |
| --- | --- |
| Decision ID | `SADR-014` |
| Problem | Reduce risk of storing/transmitting secrets across the release chain |
| Boundaries | `payments-api`, production, and deployment pipeline |
| Criteria | Least privilege, rotation lifecycle, runtime reliability, logging/auditing, ops cost |
| Choice | Select B, conditioned on sufficient readiness of secret manager and workload identity |
| Evidence | Threat model, secret-read tests with valid/invalid roles, availability tests |
| Consequences | Adds runtime dependency on secret manager and required caching/fail-safe behavior |
| Owner | Delegated architecture decision authority, consulting Security/SRE |
| Review triggers | Platform IAM changes, rotation failures, new risk findings, or migrations |

**Recording decisions means capturing trade-offs and consequences**, not merely stamping "best practice." Option B reduces distributing secrets through pipelines yet creates new dependencies on identity and the secret manager. Those risks must be tracked and verified in assurance design.

## 11. Linking Decisions to Assurance Cases and the Evidence Chain

An assurance program regularly answers: "Based on which evidence, within which scope, who concluded that security objectives were satisfied?" Decision records bridge **evidence** and **governance decisions**.

```mermaid
flowchart TD
    O["Security objective"] --> R["Risk scenario"]
    R --> C["Control requirement"]
    C --> T["Test / audit / monitoring"]
    T --> E["Evidence by asset, revision, time"]
    E --> D["Decision record\noptions + rationale + authority"]
    D --> A["Approved action / exception / release gate"]
    A --> I["Implementation / remediation"]
    I --> V["Verification evidence"]
    V --> F["Review: accept, reopen, supersede"]
    F --> R
```

Bidirectional traceability example:

- **Forward:** `CTRL-IAM-04` → `TEST-IAM-37` → `RUN-118` → `FND-204` → `DEC-2026-071` → `CHG-2026-490` → `VERIFY-992`.
- **Backward:** role running in production → resource revision → deployment/change → approval decision → finding/risk/control → evidence and authorized approver.

A record pointing only to a `main` branch link or live dashboard may fail to reflect the exact evidence reviewed when deciding. Use commits/digests, run IDs, time-bounded snapshots, and access-controlled evidence stores.

### When Must a New Decision Be Created?

If material evidence shifts, original assumptions are refuted, assets/versions fall outside scope, or exceptions expire, re-evaluate. Create a new revision or replacement record linked via `supersedes/superseded_by`; never quietly alter old decisions and distort history.

## 12. Separating Decisions, Conditions, and Execution Outcomes

A frequent error is equating `approved` with `effective` or `resolved`. In reality, three distinct events exist:

1. **Decision event:** authorized party picks an option with scope, conditions, and timestamp.
2. **Execution event:** ops team performs the change, deploy, configuration, or finding fix.
3. **Verification event:** tests/live observations confirm conditions, control state, and remaining risk.

Events must link by ID, carry separate timestamps, and may have different actors.

| Scenario | Decision Made | Still Requires Verification |
| --- | --- | --- |
| Approve IAM config change | Permits applying policy revision X to production | Live policy matches revision X; effective permissions right |
| Approve canary rollout | Permits opening 5% traffic | Approved artifact serves 5%; probes/telemetry pass |
| Accept 7-day logging exception | Permits compensating controls and bounded duration | Compensation works, expiry monitored, logging restored |
| Select secret-manager architecture | Approves design direction | Implementation, negative-path tests, rotation, and recovery |
| Decide to close finding | Agrees evidence meets closure criteria | Store closure evidence; update risk/control state |

Unverified outcomes must stay `unknown` with rationale. Conditional decisions are never complete until conditions are actually verified.

## 13. Systematizing the Decision Log to Prevent Loss

Decision records can live in repositories, GRC tools, structured tickets, or dedicated databases. Choose a fitting platform meeting:

- **Canonical identifier:** unique `decision_id` linked to assets, risks, controls, findings, releases, and incidents.
- **Identity source:** approvers are verifiable identities/roles, not plain text strings in Markdown.
- **Integrity:** versioning, audit trails, and role-based edit rights; approval history cannot be overwritten.
- **Searchability:** queryable by asset, risk/control ID, status, owner, expiry date, and decision type.
- **Data minimization:** keep sensitive details in access-controlled evidence stores; decision logs hold metadata and references.
- **Appropriate retention:** retention aligned with policies, obligations, and historical reconstruction needs.
- **Workflow integration:** connected to approvals, CI/CD, risk registers, remediation tracking, and evidence repositories.

### Choosing Between Markdown and Structured Records

Git-backed Markdown ADRs are easy to review alongside architecture or code changes. However, major risk approvals may demand authenticated identities, signatures/audit events, and strict expirations that Git alone cannot enforce. In such cases, keep **rationale** in Markdown and **approval events** in a controlled workflow system, linked by ID.

Avoid maintaining two conflicting sources of truth; designate one authoritative system for **decision status**, treating other artifacts as references or snapshots.

## 14. Automated Checks and Policy Gates

When organizations manage many decisions, manual record reviews scale poorly. Automate validation per decision type, for example:

```text
validate_decision(d):
    require d.id and d.type and d.status
    require d.scope.assets and d.scope.environment
    require d.problem_statement and d.rationale
    require d.decision_owner and d.decided_at
    require d.evidence_refs or documented_evidence_gap(d)

    if d.type == "risk_acceptance":
        require d.risk_ids
        require authorized_risk_owner(d)
        require d.residual_risk and d.review_trigger
        require d.expires_at or policy_allows_review_based_validity(d)

    if d.type == "control_exception":
        require d.control_ids and d.exception_scope
        require d.compensating_controls or approved_reason_for_absence(d)
        require d.remediation_owner and d.expires_at

    if d.type == "release_approval":
        require d.release_id and d.artifact_digest
        require tests_match_artifact_and_environment(d)
        require required_security_gates_resolved(d)

    if d.status == "accepted":
        require approver_signature_or_audit_event(d)
        require approvals_were_valid_at_decision_time(d)

    if expired(d) or key_assumptions_invalidated(d):
        flag_for_review_and_apply_policy(d)

    return validation_report_with_source_evidence()
```

This is conceptual pseudocode. **Never infer authority merely from an approver name existing**: verify delegated role at decision time against system and risk scope. Checking `tests_match_artifact_and_environment` requires inspecting versions, test types, results, and limitations; a bare URL to a test report is insufficient.

### Findings Automated Checks Can Generate

| Finding | Example | Action |
| --- | --- | --- |
| Missing decision record | Production deploy with blocking finding lacks disposition decision | Hold or investigate per policy |
| Wrong authority | Release approver self-signs risk acceptance outside mandate | Require authorized decision tier |
| Scope mismatch | Staging approval reused to deploy production | Halt promotion and obtain valid decision |
| Version-mismatched evidence | Tests ran on commit A; artifact deployed from commit B | Add tests/review on real build |
| Expired exception | Broad privileges linger past expiry | Alert/revoke/re-evaluate per policy |
| Unmet conditions | Approval mandated audit logs yet log source remains down | Keep decision non-effective; hold/fix |
| Unlogged record edits | Risk verdict altered post-audit without revision | Audit integrity and create valid revision |
| Decision lacks action owner | Concluded "will fix" without accountable party | Assign owner, due date, and closure criteria |
| Unretrievable evidence | Report link deleted or permissions lost | Restore snapshot/reference per procedure |

## 15. Recording Decisions Under Emergency Conditions

During security incidents, teams must act fast: revoke credentials, block endpoints, disable features, or roll back. Emergency processes must stay agile while preserving minimum audit trails.

A **concise emergency decision log** might record:

```text
INC-2026-048 / 2026-11-20T10:42:00Z
Situation: reporting endpoint shows evidence of returning data without authorization.
Decision: temporarily block route /internal/report in production.
Decision maker: incident commander authorized under runbook IR-02.
Basis: negative-authz-test/run-092, gateway-log/event-332.
Impact: authorized users also temporarily lose report-export function.
Execution owner: API platform on-call.
Authority/conditions: invoke emergency change, record audit log.
Required post-check: confirm route blocked, inspect remaining access paths.
Re-evaluate: after patching/testing and deciding to reopen route.
```

Record **during response or immediately after acting under defined emergency procedures**, capturing real timestamps for each step. Never fabricate approvals timestamped before the event. Once stabilized, link the decision to incident reports, root-cause analyses, findings, changes/releases, and recovery verification evidence.

For actions with hard-to-reverse data impacts, clarify authority, recovery plans, and customer consequences explicitly. Speed never eliminates accountability.

## 16. Maintaining Quality: Review, Superseding, and Expiration

Decisions can become invalid as systems, data, permissions, threats, obligations, or evidence change. Define **review triggers** beyond fixed calendar reviews.

Key triggers:

- **Scope changes:** adding accounts, regions, tenants, sensitive data, or downstream systems.
- **Technical changes:** releases, IAM policies, network boundaries, secret managers, CI/CD, or cloud controls.
- **Risk changes:** exploitable vulnerabilities, active attack signs, severe findings, failing compensating controls.
- **Evidence changes:** scanners lose coverage, log ingestion breaks, tests report `unknown`, old reports mismatch revisions.
- **Ownership changes:** risk owners/approvers leave roles or services transfer teams.
- **Expirations:** exceptions hit expiry or remediation misses conditional deadlines.
- **Policy changes:** security standards, obligations, risk appetite, or control baselines shift.

When issuing a new decision, link the prior record via `supersedes` or `superseded_by`. Preserve historical status and approved facts, including point-in-time evidence. A newer decision does not automatically render the old decision historically "wrong"; assess what conditions existed originally and what changed with new data.

### When Is a Decision Record Closed?

For event-bound decisions, close once actions execute, conditions verify, residual risk is treated or handed to an appropriate owner, and evidence is retained properly. For long-lived architectural decisions, keep status accepted and monitor until superseded or triggered for review; "closed" never means deleted.

## 17. Common Pitfalls in Recording Decisions

| Anti-Pattern | Consequence | Fix |
| --- | --- | --- |
| Writing only "agreed" in chat | Unclear approver, conditions, and scope | Create decision record with ID, authority, rationale |
| Storing only who clicked Approve | Wrong decision authority or timing | Verify authorization and audit trail |
| Linking live dashboard URLs | Unknown what evidence existed at decision time | Snapshot/run ID/time range and artifact revision |
| Omitting alternatives | Fails to explain trade-offs or why options failed | Document real options, criteria, and consequences |
| Treating release approval as risk acceptance | Risk unaccepted by proper authority | Separate decision types and approval rules |
| Over-broad approvals like "allowed all environments" | Decision reused out of scope | Specify assets, environments, artifacts, and conditions |
| Exceptions lacking expiry/owners | Residual risk persists indefinitely | Enforce expiry, remediation owner, review triggers |
| Editing old records to fit today's state | History lost; audits cannot reconstruct | Versioning, append-only events, supersede |
| Deciding without notifying executors | Actions never occur or get misread | Owners, workflow routing, acknowledgments |
| Marking "approved" as "resolved" | Zero proof controls were fixed | Separate decision, execution, and verification |
| Omitting uncertainty | Creates illusion of full evidence during outages | `unknown` statuses, assumptions, verification tasks |
| Putting raw secrets/sensitive logs in records | Leaks via governance tools | Access-controlled references, filter sensitive data |

## 18. Measuring Decision-Recording Effectiveness

Assurance programs should not measure success merely by record count. Metrics must reflect **decision quality and execution/verification reliability**.

| Metric | Suggested Definition | Meaning |
| --- | --- | --- |
| **Decision coverage** | Mandatory decisions with valid records / total events requiring records | Are there governance blind spots? |
| **Authority validity** | Decisions verified with proper authority/scope / decisions inspected | Prevent unauthorized approvals |
| **Evidence completeness** | Decision records with sufficient scoped evidence / total needing evidence | Can audits reconstruct? |
| **Conditional follow-up rate** | Conditional decisions verified on time / total conditional decisions due | Do decisions translate into action? |
| **Expired exception backlog** | Open overdue expired exceptions, segmented by risk | Is residual risk lingering? |
| **Decision-to-action delay** | Time from approval until executor acknowledges/acts | Are handoffs bottlenecked? |
| **Review trigger latency** | Time from trigger occurrence to record review | Adapting fast enough to new risks? |
| **Audit reconstruction time** | Time to retrieve scope, basis, approver, and post-checks | Are records genuinely usable? |

Denominators must specify decision type, environment, and assessment period. You cannot claim "100% decision coverage" by measuring only ticketed decisions while omitting unrecorded releases or exceptions. Reconcile against independent sources like deployment logs, risk registers, and finding trackers.

## 19. Applied Exercises

### Exercise 1 — Unclear Approval Authority

On a project, a dev lead comments "OK for production" on a finding carrying data-exposure risk. Tests still fail and no risk acceptance record exists. The release team plans to treat the comment as approval.

**Question:** What elements are missing? Who can make the next decision?

*Hint:* Missing authorized risk acceptor, release/artifact scope, evidence, residual risk, conditions, and post-checks. Route through the authority matrix, evaluate options, and resolve the finding/gate before promotion.

### Exercise 2 — Old Decision Reused on a New Version

ADR `SADR-014` selected a secret manager for `v1`. Later, the service adds a new region with a different authorization model; ops cites the old ADR as security evidence for all of `v2`.

**Question:** Does the old decision record suffice? What must happen?

*Hint:* Not necessarily. Reconcile scope, assumptions, and the new environment; update or create a superseding decision with threat model, permission tests, and evidence for the new region/version.

### Exercise 3 — Expired Exception

An exception allowed expanded privileges for a service account until Nov 15. On Nov 18, the privilege remains active; the assignee says "working on it," and last month's logging evidence is green.

**Question:** What should the decision and risk statuses be?

*Hint:* The exception expired; never auto-renew. Log finding/coordinate by risk, inspect actual privilege state and compensating controls, seek a fresh decision from proper authority if policy permits, and apply urgent measures if needed.

### Exercise 4 — New Evidence Invalidates Earlier Conclusion

A release was accepted after security probes passed. Two days later, monitoring discovers log ingestion had failed prior to approval, meaning "no security alerts" at decision time was unreliable.

**Question:** Should approval history be edited?

*Hint:* Preserve the original record and timestamp; create a new assessment stating the evidence gap, affected scope, uncertainty, treatment decision, and `supersedes`/review event link. Never pretend approvers knew the new facts earlier.

### Exercise 5 — Write Your Own Decision Record

Draft a decision for `orders-api` when a negative authorization test fails right before expanding canary from 5% to 25%.

Minimum elements: `decision_id`, type, asset/environment, artifact, risk/control ID, test evidence, three options, authorized approver, chosen option, rollout limits, post-check conditions, execution owner, and review milestone. Explain why `rollout status: success` alone is insufficient basis for approval.

### Self-Assessment Checklist

- [ ] Major decision categories and mandatory recording triggers are clearly defined.
- [ ] Decision records include ID, scope, problem statement, options, rationale, and timestamps.
- [ ] Approvers have verified authority for the decision type, environment, and risk level.
- [ ] Evidence includes IDs, versions, sources, timestamps, and verification limits.
- [ ] Linked to assets, risks, security controls, findings, changes/releases, and remediation where applicable.
- [ ] Separates approved, executed, verified, expired, revoked, and superseded states.
- [ ] Conditional decisions specify owner, deadline, inspection method, and failure reaction.
- [ ] Exceptions/risk acceptances carry bounds, risk-reduction measures, and review triggers.
- [ ] Decision history preserved intact; updates have audit trails and superseding links.
- [ ] Reconciliation checks events that should have produced decision records and verifies quality periodically.

**Recording decisions** turns an assurance conclusion from an untestable claim into a traceable record: the organization knows **who decided what, on what evidence, for which scope, with what risks and conditions**, and then verifies actions actually produced desired outcomes. Linked to risks, controls, testing, audits, and remediation, decision records form an essential pillar of a continuous security assurance program.
