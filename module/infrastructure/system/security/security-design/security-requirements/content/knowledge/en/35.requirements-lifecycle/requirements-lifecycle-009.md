# Approving Requirements

## 1. What Decision Is Security Requirement Approval?

**Requirement approval** is an authorized decision accepting a specific version of a requirement as the basis for design, implementation, and verification within a defined scope.

For security requirements, this decision must answer:

- Which protection goal or risk does the requirement address?
- Are scope, mandatory behavior, and acceptance thresholds clear?
- Do stakeholders share the same understanding of the content?
- Can the requirement be implemented, tested, and operated?
- Who is accountable and who holds authority to accept it?
- Which exact content version is approved and what changes require re-approval?

A signature or "Approved" label does not turn "the system must be secure" into an implementable specification. Decision quality depends on the reviewed content, authority, rationale, and traceability.

In the security requirements lifecycle, approval establishes a milestone so teams work from an agreed understanding. After that milestone, implementation and verification must still proceed.

### Distinguishing Decisions Often Lumped Together

| Activity | Object Under Review | Possible Conclusions |
| --- | --- | --- |
| Requirement review | Content, source, scope, verifiability | Surface gaps, provide comments or recommendations |
| Requirement approval | A requirement version meeting process criteria | Accept as basis within recorded scope |
| Design approval | How architecture fulfills requirements | Accept approach and execution accountability |
| Implementation verification | Actual behavior against acceptance criteria | Pass or fail on tested build, config, and environment |
| Risk acceptance | Remaining risk within a scope and timeframe | Accept per delegated authority and allowed conditions |
| Release authorization | Release artifact and operating conditions | Permit release under organizational process |

Approving an unimplemented requirement is normal. What is accepted is what the system must meet, not a claim that the system already meets it.

IDs, scenarios, records, and numeric thresholds in this lesson are **hypothetical examples for learning**. They are not default procedures or thresholds for every organization.

## 2. Approval Establishes a Traceable Baseline

A **requirements baseline** is a locked set of requirement versions established as the reference point at a given milestone. A baseline can apply to a feature, service, or release.

A baseline should identify:

1. List of requirements and versions within scope.
2. Source objectives, risks, obligations, or related decisions.
3. Approved content and acceptance criteria.
4. Approvers, roles, timestamps, and decision outcomes.
5. Dependencies, conditions, and open items recorded with accurate status.
6. How changes are managed from the approval milestone onward.

Never rely solely on a URL always pointing to "latest version" as the reference. If content there changes, testers may not know whether current criteria match what was approved.

Baselines can live in requirements tools, ticketing systems, or versioned repositories depending on the environment. What matters is preserving historical content and binding decisions to exact versions.

A baselined requirement group can still hold mixed implementation states: not started, in progress, verified, or having gaps. Approval status and fulfillment status must be tracked separately.

## 3. Who Has Authority to Approve?

Before submitting requirements, identify responsible reviewers and authorized decision-makers. Do not assume the document author or tool administrator holds authority to approve everything.

| Role | Content Typically Needing Review |
| --- | --- |
| Business owner | Objectives, impact, outage tolerance, and priority order |
| Data owner | Data scope, usage rights, sharing, retention, and deletion |
| Security lead | Threats, protection levels, bypass paths, and residual risk |
| Architect or tech lead | Feasibility, enforcement points, and dependencies |
| Testing team | Clarity, test data, passing conditions, and evidence feasibility |
| Service operations | Maintainability, monitoring, fault handling, and recovery |
| Applicable obligation owner | Sources, interpretation, scope, and handling authority |

Not all these roles must be final approvers for every requirement. Processes should distinguish input providers, aspect confirmers, and final approvers within scope.

### Scoping Authority

Examples:

- A product owner can approve business goals without necessarily holding authority to alter key-management policy.
- Developers confirming feasibility does not mean they may accept risk on behalf of the service owner.
- Operations reporting actual recovery times does not mean they unilaterally set acceptable business outage levels.
- Meeting attendees agreeing with meeting notes are not necessarily authorized requirement approvers.

For requirements heavily affecting special privileges, sensitive data, or service recovery, multiple roles' viewpoints are usually needed. Review rigor must match impact, not just line count.

A requirement changing permission revocation limits from 5 minutes to 1 hour may alter only a few characters while significantly shifting risk and commitments.

### Keeping Decision Accountability Clear

Records should identify specific individuals or job roles tied to an authorized person, rather than merely "team agreed."

If one person wears multiple hats, record which aspect they confirm. When process requires independent review, relabeling roles on a form does not replace genuine independence.

## 4. Conditions for a Requirement to Be Ready for Approval

Requirements do not need full source code or every implementation detail yet. However, they must be clear enough for parties to understand what they are approving and how outcomes will be judged later.

### 4.1. Has Sources and Purpose

Link to one or more grounds:

- Confirmed protection objectives.
- Threat scenarios or risks.
- Confirmed applicable obligations.
- Authorized business decisions or internal policies.
- Lessons from sourced incidents or assessments.

Unsourced requirements easily become personal technical preferences. Conversely, naming only a risk without mandatory behavior is also insufficient.

### 4.2. Has Scope and Enforcement Points

Know which subjects, data, environments, and access paths the requirement covers.

For example, "check permissions on data export" must clarify whether APIs, workers, download paths, admin tools, and external services participate in supplying data.

Enforcement points can be defined at the architectural-responsibility level. Source-code class names need not be locked yet, but where controls will apply cannot stay blank.

### 4.3. Has Measurable Behavior and Criteria

Words like "fast," "secure," "comprehensive," or "appropriate" must be replaced with observable conditions or a specific version-locked baseline.

If thresholds apply, record:

- Value and unit.
- Start mark and end mark.
- Calculation scope.
- Operating conditions or measurement scenario.
- Evidence collection and error handling as needed.

Unconfirmed thresholds must stay open items. Do not invent numbers to make documents look complete.

### 4.4. Covers Behavior on Failure or Missing Information

Requirements should consider relevant cases such as:

- Unable to verify identity or permissions.
- Key management service unresponsive.
- Log store interrupted.
- Cache holds stale decisions.
- Queue retries jobs.
- System is recovering from backups.
- User switches roles while an operation is underway.

Describing only the happy path lets two teams implement opposing failure behaviors while both believing they complied.

### 4.5. Has Feasibility and Operational Grounding

Tech leads must point out a feasible approach or verification tasks to complete before deciding. For an uncertainty that could alter the requirement's core nature, run a technical spike or extra analysis before locking.

You do not have to finish building a feature to approve requirements. Nor should you lock an ungrounded commitment and leave implementers to solve every contradiction alone.

### 4.6. Has Owners and Verification Methods

Know who owns implementation, who evaluates results, and who operates controls.

Acceptance criteria need planned verification methods: testing, config inspection, permission reviews, record checks, or drills. A claim lacking an evaluation method usually lacks definition.

## 5. Questions to Review by Security Domain

| Domain | Pre-Approval Questions |
| --- | --- |
| Authentication | Which subjects, which operations, which assurance level, and are session lifecycles and account recovery in scope? |
| Authorization | Permissions over which actions and objects, per which customers, who grants, who revokes, and which paths must enforce? |
| Data | Where does data reside, what copies exist, how are transit, storage, keys, deletion, and exceptions defined? |
| Logging | Which events and fields are mandatory, which are banned, retention duration, read access, and disconnect handling? |
| Recovery | Which scenario, which RTO and RPO, which measurement marks, and which dependencies and security controls must recover? |

These questions catch missing scopes; they are not a checklist forcing every single requirement to describe all domains.

A download-path requirement can reference already-approved authentication and logging requirements. Cite exact IDs and versions rather than duplicating copies that diverge over time.

Review data and recovery together. If old backups revive revoked permissions or data marked for deletion, recovery requirements can nullify other requirements' goals.

## 6. Approval Workflow for a Requirement Version

A workflow can follow these steps:

1. **Prepare draft:** includes ID, version, sources, content, and acceptance criteria.
2. **Check submission readiness:** verify mandatory fields, reviewers, and decision scope.
3. **Cross-functional review:** business, security, engineering, testing, data, and operations join per impact.
4. **Address comments:** log feedback, revise text, and retain unresolved items.
5. **Submit exact version:** pinpoint the exact final content proposed for acceptance.
6. **Make decision:** approve, request changes, defer, or reject, with rationale and accountability.
7. **Establish baseline:** lock links between content version and decision.
8. **Hand over for execution:** pass requirements alongside criteria, dependencies, and evidence obligations.
9. **Manage changes:** assess impact and re-approve when required.

```mermaid
flowchart TD
    A[Versioned draft] --> B[Check submission readiness]
    B --> C[Review per impact scope]
    C --> D{Ready for decision?}
    D -->|Needs revision| E[Log comments and create revision]
    E --> A
    D -->|Lacks basis| F[Defer and assign verification]
    F --> A
    D -->|Ready| G[Authorized decision-maker decides]
    G --> H{Approved?}
    H -->|Yes| I[Baseline and decision record]
    H -->|No| J[Log rationale and handle consequences]
    I --> K[Design, implementation, and verification]
```

Do not treat expired response windows or silence as approval proof unless the process explicitly defines that mechanism and applicable authority.

### Separating Review Consensus from Decision

A reviewer may conclude "no further technical comments." That does not automatically mean someone accepted the business scope or related risk.

Conversely, approvers should not bypass an unresolved issue merely by marking all comments closed. Every significant comment needs handling or a grounded decision.

## 7. Decision Outcomes and Using Statuses

Status names depend on the tool. Meanings must be clear enough that every team uses them identically.

| Outcome | Meaning | Next Step |
| --- | --- | --- |
| APPROVED | Accepts exact submitted version and scope | Add to baseline and execute per plan |
| CHANGES_REQUIRED | Not yet accepted; listed issues must be fixed | Revise, respond to comments, and resubmit |
| DEFERRED | Undecided due to missing basis or dependencies | Assign owner and review milestone |
| REJECTED | Rejects submitted requirement approach | Log rationale, address source need, or propose alternative |

Rejecting a specification wording does not erase the source risk or obligation. For example, a requirement rejected as unverifiable still needs a replacement addressing the protection goal.

### Caution with "Conditional Approval"

Use this outcome only when organizational process clearly defines:

- What has been accepted.
- What remaining conditions are.
- Who must complete and who confirms them.
- Deadline and stage by which conditions must be met.
- Which activities may proceed meanwhile.
- Consequences if conditions are not met.

Never use conditional approval to mask unresolved core elements—such as unknown data accessors, revocation timeframes, or behavior when permission checks fail.

Pre-release implementation verification gates should be recorded at their proper stage. An approved requirement does not lose validity merely because implementation tests aren't written yet; equally, a release cannot pass without needed results.

### Avoiding Overloaded Status Fields

Track separately as needed:

```text
Requirement status: approved
Approved version: 3
Implementation status: in progress
Verification status: not run
Release status: not reviewed
```

These statuses depict a requirement's business lifecycle, not the status of a lesson file or document publishing workflow.

## 8. Example: Approving a Data Export Permission Revocation Requirement

Suppose a multi-tenant customer records service. Users request exports via API; a worker generates files; a download gateway delivers results.

Threat modeling flags risk **RISK-DEMO-17**: users who lost permissions continue obtaining data via old sessions, caches, background jobs, or download links.

The business owner and security lead confirmed input decision **BIZ-DEMO-09**: chosen revocation limit for this scenario is at most 5 minutes. This is an example hypothetical threshold.

### 8.1. Unqualified Drafts

**Version 1:**

> Export permissions must be revoked quickly.

Comment: lacks threshold, measurement marks, access paths, and verification method.

**Version 2:**

> The API must deny data exports within at most 5 minutes after permission revocation.

Comment: unclear start mark; omits worker, generated files, download paths, and active transfers. If the API denies new jobs while the download path still serves data, the protection goal fails.

Both versions need fixing before approval. Putting a number in version 2 does not make scope complete.

### 8.2. Version 3 Submitted for Approval

**ID:** SEC-EXP-REV-01.  
**Version:** 3.  
**Sources:** RISK-DEMO-17 v1 and BIZ-DEMO-09 v1.  
**Scope:** affected tenant's export data; export API, worker, and all file-serving paths in the feature's architecture inventory.

**Requirement content:**

> Within at most 5 minutes from mark t0, all in-scope enforcement points must stop delivering data based on the revoked export permission. Mark t0 is when the system durably records a valid revocation command and returns a confirmation ID. The system must persist this mark with command ID for verification.

Additional behavioral rules:

1. API rejects new export requests relying on expired permissions past the revocation limit.
2. Worker checks permissions per defined validity rules before publishing results.
3. Previously generated download links must not bypass current permission decisions.
4. For active downloads, file-serving points must stop transmitting further data before the revocation limit expires.
5. Sessions, caches, and retry mechanisms must not extend permissions past the limit.
6. When permission decisions satisfying validity limits cannot be verified, the system must not continue delivering data on an unverified permission.
7. Denials and halted deliveries must correlate with request or job IDs to aid verification.

This scope governs data still served by the system. Copies users already received earlier must be governed by corresponding data-handling requirements; approving revocation does not create an ability to recall copies that already left the system.

Detailed logging can reference a separately approved requirement. If referenced, cite exact ID and version rather than writing "per logging rules."

### 8.3. Checking Architectural Scope Completeness

Engineering must confirm the enforcement-point catalog is complete:

| Component | Responsibility to Confirm |
| --- | --- |
| Export API | Check permissions at request intake and bind proper tenant scope |
| Worker | Check permissions at result delivery time per spec |
| Permission state store or service | Supply decisions and update mechanisms meeting the limit |
| Caches, sessions, and tokens | Create no stale-permission window exceeding locked limit |
| Download gateway and file store | Control old links, new downloads, and active transfers |
| Logging system | Persist required marks and enforcement outcomes |

If the system issues links allowing direct downloads from object storage lacking suitable control points, that feasibility issue must be solved before accepting the corresponding requirement and design.

Setting cache TTL to 5 minutes alone does not prove whole-system revocation within 5 minutes. Consider update latency, cache start times, retries, queues, and other data-delivery paths.

### 8.4. Accompanying Acceptance Criteria

| Scenario | Expected Outcome | Planned Evidence |
| --- | --- | --- |
| New request after revocation limit | Denied if relying solely on revoked permission | Command ID, t0, check timestamp, and API outcome |
| Session created before t0 | Does not retain export or download ability past limit | Outcome using old session |
| Job queued before t0 | Does not publish data violating rules past limit | Worker processing marks and decisions |
| Old download link | Serves no data once permission is invalid | Download result and related events |
| Active download stream | File-serving point stops transmitting further data within limit | Timestamps at check point and stream observation |
| Cache or node holding stale permissions | Creates no delivery path past limit | Tests across enforcement point groups |
| Permission service fails | Stops serving on unverified permissions | Dependency fault test results |
| Revocation for tenant A | Leaves tenant B permissions outside decision untouched | Tenant isolation tests |

Test suites must agree on clocks, skew tolerance, and observation points. Bytes already buffered to user devices may vary; criteria here measure halting further transmission at system check points.

At requirement approval time, clear specs and verification methods are required. Implementation test results follow once matching implementation exists.

## 9. Review and Decision on the Example

Suppose version 3 goes to relevant roles. Each reviews a concrete area of accountability.

| Role | Review Focus | Output to Record |
| --- | --- | --- |
| Business owner | Do goal and 5-minute limit match input decision? | Confirm scope and business impact |
| Security lead | Do any paths keep serving data post-revocation? | Comments on scope, faults, and residual risk |
| Tech lead | Can components enforce limits and halt active transfers? | Feasibility basis, dependencies, and accountability |
| Testing team | Can t0, deadlines, and per-point behaviors be measured? | Approve verification method or request edits |
| Operations | Can failures be observed and handled if permission service drops? | Monitoring needs and operational duties |

Possible scenario:

> Engineering discovers direct download paths cannot re-check permissions under current design. Outcome is CHANGES_REQUIRED or DEFERRED to analyze options, rather than APPROVED just because most APIs are clear.

If a feasible approach later changes content, submit the exact new version. Approvers must know whether they are accepting v3 or a revised v4.

Once critical comments are resolved, authorized individuals can approve the requirement. Records clearly note which version and baseline the decision covers, without claiming the system is already verified passing.

### Do Not Ignore Risk Merely Because a Limit Was Approved

A 5-minute limit still leaves a designed window where old permissions remain valid. Identify this residual risk and handle it per organizational authority.

If a source obligation demands a tighter limit, an internal 5-minute choice does not alter that obligation. Re-examine the requirement and obligation source rather than just adding an internal signature.

## 10. Minimum Approval Record

Records must let someone absent from meetings understand how the decision was reached.

| Field | Content to Store |
| --- | --- |
| Decision ID | Identifier for linking and lookup |
| Approved object | Requirement ID, version, and retrievable exact content |
| Scope | Related service, feature, data, and environment |
| Basis | Risks, sources, business decisions, or obligations |
| Decision-makers | Identifiers, roles, and basis of authority |
| Timestamp | Time of decision |
| Outcome | Approved, changes required, deferred, or rejected |
| Rationale and notes | Why approved or why not yet approved |
| Conditions and dependencies | Terms, owners, milestones, and consequences if any |
| Baseline link | Version set serving as reference |
| Review trail | Key comments and resolutions |

The YAML snippet below merely illustrates a business record:

```yaml
decisionId: DEC-SEC-DEMO-014
requirement:
  id: SEC-EXP-REV-01
  revision: 3
  artifactRef: BL-SEC-DEMO-03/SEC-EXP-REV-01@3
baselineId: BL-SEC-DEMO-03
scope:
  feature: customer-record-export
  tenantModel: isolated
  enforcementPoints:
    - export-api
    - export-worker
    - file-delivery
sourceRefs:
  - RISK-DEMO-17@1
  - BIZ-DEMO-09@1
decision: APPROVED
decidedAt: "2026-11-20T10:00:00+07:00"
approvers:
  - actor: BIZ-OWNER-DEMO
    authority: business-scope
  - actor: SECURITY-OWNER-DEMO
    authority: security-requirement
reviewRefs:
  - REVIEW-TECH-DEMO-08
  - REVIEW-TEST-DEMO-06
  - REVIEW-OPS-DEMO-04
acceptanceSpecRef: TEST-SPEC-DEMO-REV-01@2
conditions: []
implementationState: NOT_STARTED
verificationState: NOT_RUN
```

Summary enforcement lists in records must link to full descriptions; never drop caches or file stores merely because they lack their own field on a form.

Management systems must protect decision trails and content history appropriately. Version history, immutable artifact IDs, or hashes can verify integrity. Hashes help reconcile content; by themselves they do not prove authorized consent or content correctness.

Do not store secrets, tokens, or customer data inside approval records. Sensitive artifacts should be referenced with proper access controls.

## 11. Managing Changes After Approval

Approved requirements can still require changes. Create new versions and assess impact instead of silently editing old content.

### Changes Commonly Needing Re-Review

| Change | Impact to Analyze |
| --- | --- |
| Raising revocation limit from 5 min to 30 min | Risk window, threshold source, test criteria, and related commitments |
| Adding file delivery via an integration channel | Data delivery points, recipients, copies, and revocation capability |
| Switching from gateway download to direct storage links | Enforcement point, active downloads, and bypass potential |
| Removing permission check in worker | Protection scope and permission evaluation timing |
| Changing data types or user groups | Sensitivity, permissions, and risk |
| Changing obligation source | Applicability and derived requirements |
| Changing backup or recovery approach | Old permissions, deleted data, and safe state restoration |

### Processing Sequence

1. Record the change request and rationale.
2. Identify affected current baseline versions.
3. Analyze impact on risk, design, testing, data, and operations.
4. Create new content version and highlight changes.
5. Route to right review and decision roles per impact level.
6. Establish new baseline if accepted.
7. Update implementation plans, test criteria, and operational docs.
8. Preserve history and verification results attached to the old baseline.

If parallel changes happen, approvers must see the final merged version. Approving v3 while the document moved to v4 does not automatically approve v4.

Meaning-preserving typo fixes can take a lightweight path if process permits and history stays intact. Edits to conditions, scope, timings, or permissions must never be classified as formatting changes merely to dodge review.

## 12. When Implementation Fails an Approved Requirement

Suppose testing finds a download path still serves data at 12 minutes while the approved requirement caps at 5 minutes.

The right way to record this is:

```text
Requirement: approved, version 3
Approved limit: 5 minutes
Verification outcome: failed
Observation: download path still serves data at minute 12
Affected scope: tested build and configuration
Action needed: implementation fix or change proposal with impact analysis
```

Do not edit criteria to 15 minutes merely to flip the current result to pass.

Fixes to implementation, architectural adjustments, or a requirement change request on new grounds may be needed. If a change is accepted, keep historical results: the prior implementation failed the old criteria at check time.

### Exceptions and Release Decisions

When gaps remain, continuing a release requires separate handling under proper authority and applicable constraints.

An exception review record must specify:

- Requirement and unmet part.
- Affected users, data, and environments.
- Consequence, likelihood, and temporary measures.
- Grounds permitting exception consideration.
- Authorized decision-maker.
- Expiration date, termination conditions, and remediation plan.
- Evidence required to close the exception.

Test results remain failed against the active requirement. Allowing limited operations does not turn that technical behavior into passing.

Likewise, an already-approved requirement is no excuse to ignore a newly discovered risk. Assess impact and update decisions through the change lifecycle.

## 13. Signs of Rubber-Stamp Approval

| Symptom | Problem | Improvement |
| --- | --- | --- |
| "We met and everyone agreed" | Unclear who held authority and which version was agreed | Store target, version, decision-makers, and outcome |
| Bare "Approved" tag only | Unclear content and decision rationale | Link tag to versioned record and artifacts |
| Requirements still hold major TBDs | Scope or criteria remain open | Return for revision or defer, assign verification |
| Reviewers close comments by deleting them | Loses problem and resolution history | Keep history, replies, and comment-closure basis |
| Tech team approves business risk levels | Mismatched authority | Separate feasibility confirmation from risk decisions |
| Reviewing UI path only | Misses APIs, workers, or direct downloads | Inspect enforcement-point inventory and data flows |
| Approving "latest" without version lock | Can approve one text and build another | Bind decisions to immutable versions |
| Treating approved as tested | Conflates distinct stages | Track approval, implementation, and verification separately |
| Loosening thresholds after failed tests without review | Decisions omit impact | Create change proposals and retain historical results |
| Exceptions lacking owners or end dates | Gaps become permanent states | Assign accountability, deadlines, and closure criteria |

Good approval processes are not measured by signature counts or transition speed. Evaluate whether decisions are clear, properly authorized, traceable, and align all teams on one shared meaning.

## 14. Self-Checking an Approval Proposal

Consider a draft requirement:

> The system must log access comprehensively and recover quickly after incidents.

Before accepting, recognize at least two distinct requirement groups: logging and recovery. Both still lack verification conditions.

For logging, clarify events, actors, data fields, outcomes, prohibited fields, retention duration, viewing rights, and log-store failure behavior.

For recovery, clarify services, scenarios, RTO, RPO, measurement marks, data states, and security controls needing restoration.

The proper response is requesting splitting and completion, assigning confirmers per part, then resubmitting the exact version. A comment saying "agree in principle" can note goal alignment, yet does not suffice to treat the spec above as a finished baseline.

Once revised, approvers must inspect actual content and resolved items, not merely check that the author clicked "resolved."

## 15. Approval Completion Criteria

A security requirement approval decision can serve as a valid basis when:

- Approved artifact has ID, version, and exact retrievable content.
- Source objectives, risks, or obligations are confirmed within scope.
- Mandatory behavior, targets, enforcement points, and fault cases are clear enough.
- Important thresholds carry values, units, measurement marks, and rationale.
- Suitable verification methods and acceptance criteria exist.
- Stakeholders resolved critical findings and logged open items properly.
- Approvers hold authority for the decision.
- Records show outcome, timestamp, rationale, and conditions if any.
- Baseline, execution accountability, and change workflow are established.
- Requirement status is clearly separated from implementation, verification, and release outcomes.

Approval completes when teams share a clear baseline to build and evaluate the system. The value of the approval milestone lies in traceable decisions and verifiable content maintained across subsequent changes.
