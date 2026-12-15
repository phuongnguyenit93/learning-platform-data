# Updating the threat model after an incident

## 1. Lesson objectives

An incident shows that at least part of how the system, adversaries, operational conditions, or control effectiveness was understood needs re-examination. If the team only patches bugs and closes tickets, the threat model can continue describing a world different from the running system.

**Updating the threat model after an incident** is the process of using incident evidence to revise models of assets, principals, data flows, trust boundaries, assumptions, and threat scenarios; then linking those changes to risks, security requirements, and verification methods.

In the Security Requirements module, outcomes must go beyond a new diagram. The team must know which authentication, authorization, data protection, logging, or recovery requirements need adding, which components are accountable, and what evidence suffices to confirm changes took effect.

After completing this lesson, you can:

- Distinguish confirmed events, grounded inferences, and open hypotheses.
- Identify assumptions and trust boundaries invalidated by an incident.
- Update the current-state model without confusing it with intended architecture.
- Convert lessons into measurable requirements, tests, and owned work items.
- Manage versions, evidence, and residual risk after fixes exist.
- Expand lessons to related components on grounded bases, avoiding overly broad conclusions.

Scenarios, identifiers, and numeric thresholds in this lesson are examples of a hypothetical service. They are not real incident reports or universally applicable requirement levels.

## 2. What inputs does an incident provide to the threat model?

A threat model is a structured representation of what must be protected, how the system works, what can go wrong, and mitigating measures. Incidents provide evidence to test that representation.

Discoveries may include:

- An asset previously not considered sensitive, such as permission revocation state.
- An undrawn data path, such as a restore tool writing back authorization data.
- A principal holding greater capabilities than expected.
- A trust boundary crossed by legitimate operational actions.
- A control present yet missing workers or download paths.
- An assumption no longer holding after failover, restore, or config changes.
- A logging gap preventing the team from confirming scope.

NIST SP 800-61 Rev. 3 highlights feeding lessons from response activities into continual improvement rather than waiting solely until the end of recovery. This lesson applies that principle to updating threat models and requirements specifications; the sample process below is an illustrative organizational approach. [Source: NIST SP 800-61 Rev. 3, section 2.1](https://nvlpubs.nist.gov/nistpubs/SpecialPublications/NIST.SP.800-61r3.pdf#page=12).

### 2.1. Do not equate different record types

| Record | Core question |
|---|---|
| Incident timeline | What happened, when, per which evidence sources? |
| Root cause analysis | Which conditions and failures contributed to creating the incident? |
| Threat model | What are the system's assets, principals, paths, assumptions, and threat scenarios? |
| Risk register | What are consequences, likelihood, current controls, and handling decisions? |
| Requirements spec | Which protective behaviors must the system have and how are they verified? |
| Playbooks or ops guides | Who executes which steps when a situation occurs? |

Records must link together without replacing one another. Rewriting a timeline as a "new threat" entry may still fail to update the model.

### 2.2. Do not wait for every question to have an answer

Findings already supported by sufficient evidence can be updated early, while recording open hypotheses and conditions for subsequent model revisions.

Do not turn unknowns into assertions. Nor delay clear protective requirements merely because every detail about the incident actor remains undetermined.

## 3. End-to-end scenario: revoked permissions reappearing after restore

### 3.1. Context

A multi-tenant reporting service has:

- An identity provider authenticating users.
- An application database storing business data and report export permissions.
- Task-creation API, processing workers, and file store serving downloads.
- Backups, restore tools, and operators.
- Audit logs residing outside the restored database in this scenario.

A user may still hold a valid login yet no longer hold export permission. Authentication privilege and action execution permission are two separate decisions.

The old threat model only depicted users calling the API, database permission checks, workers generating reports, and download paths. Restore was viewed as an operational activity outside the main security flow.

### 3.2. Confirmed timeline in the example

| Timestamp | Event | Evidence |
|---|---|---|
| 09:00 | Database snapshot created | Snapshot record and verified data milestone. |
| 09:10 | Export permission revoked for user-r | Audit event and approved permission decision; correlation ID present. |
| 09:20 | Database unavailable due to operational incident | Service observations and incident record. |
| 09:40 | Restored from 09:00 snapshot, reopened after basic readiness checks | Restore record, configs, and service reopening time. |
| 09:45 | user-r creates and receives export output within own tenant | API audit, task status, and result delivery evidence. |
| Post-detection | Permission re-revoked, function restricted for investigation | Response action log. |

In the example, business RPO targets permit a 30-minute data loss window. That does not automatically permit permission revocation decisions to lose effectiveness.

Evidence confirms only an operation contradicting an issued permission decision. Nothing in this table justifies asserting cross-tenant access, user malicious intent, or an external adversary.

### 3.3. What broke

The API might still be reading exact values inside the database post-restore. However, that database holds permissions from an older time, before the revocation decision.

The assumption needing review is:

> Post-restore, permission data inside the application database can always be used immediately as the current authoritative state.

If fixed only by re-revoking one known permission while keeping this assumption intact, the next restore can recreate the exact same risk class.

## 4. Normalizing evidence before revising the model

### 4.1. Three layers of information

| Layer | Example in scenario | How to record |
|---|---|---|
| Confirmed event | user-r allowed to export at 09:45, after 09:10 revocation decision | Attach source, timestamp, IDs, and observation scope. |
| Grounded inference | Restore brought back old grants because snapshot held them and post-restore state matches | Record evidence chain and conditions that must hold. |
| Hypothesis | Other queued tasks or download links might also be affected | Record verification tasks, owners, and status. |

An inference can gain confidence as more evidence arrives. Never pretend every conclusion is equally certain.

### 4.2. Checks that prevent mis-correlating events

- Does the user-r identifier across sources actually refer to the same principal?
- Did the revocation decision apply to the exact tenant and export action?
- Was there a valid re-grant decision between the two milestones?
- Did the used snapshot match the reported data milestone?
- Was the 09:45 task a new request or the output of an earlier accepted job?
- Were system clocks synchronized enough to interpret ordering?
- Could audits have gaps, duplicates, or tampering in the window?
- Does output-receipt evidence refer to download permission or merely internal file creation?

If a critical question remains unanswered, the model must retain the unknown rather than filling it with guesswork.

### 4.3. Reducing hindsight bias

Never write "anyone should have known" into technical analysis. Identify which model, requirement, or verification check was missing and why it allowed the situation to happen.

Also do not overfit the entire model so every detail matches only one incident. The goal is recognizing repeatable risk classes, not merely explaining observed outcomes.

## 5. Updating assets, data flows, and trust boundaries

### 5.1. Newly clarified assets

Beyond records and report files, model:

- Current effective permission state.
- Approved revocation and re-grant decisions.
- Permission change history usable for reconciliation.
- Snapshots and permission data at capture time.
- Decisions authorizing service reopening post-restore.
- Existing task states and download rights.

Low-profile data can govern whether the system allows access. Therefore, security state is also an asset requiring integrity and freshness protection.

### 5.2. Current-state model after learning from the incident

The diagram below depicts the observed path and root cause needing work. It is not yet the remediated design.

```mermaid
flowchart LR
    U["User with valid identity"] --> API["Reporting API"]
    API --> P["Post-restore permissions DB"]
    API --> J["Export task"]
    J --> W["Worker"]
    W --> F["Report file and download path"]
    F --> U
    B["Snapshot with old permission state"] --> R["Restore tools and operators"]
    R --> P
    A["External audit of revocation decisions"] --> I["Post-incident analysis"]
```

This simplified diagram does not replace full models of data, permissions, and enforcement points. The new point to clarify is that restore can inject old state into the place used to decide current permissions.

### 5.3. Time-based trust boundaries

A snapshot may be content-accurate at capture time yet insufficient as a current permission decision source after subsequent valid changes.

This is not necessarily a maliciously altered backup. Risk arises when the system elevates historical state into an authoritative source without checking subsequent decisions.

Clearly record:

- Which source is authoritative for each data class.
- For which purposes historical state may be used.
- Which checks must finish before it participates in access decisions.
- When reconciliation sources are missing, which functions stay closed.

### 5.4. Modeling infrequent operational flows too

Review paths sharing this trust-elevation pattern:

- Failover to lagged replicas.
- Migrations moving permission data.
- Importing configs or data from other environments.
- Application rollbacks paired with configurations.
- Support tools directly editing state.
- Syncing permissions or groups from external systems.

These are candidates for expanded review, not conclusions that all carry flaws.


## 6. Updating the assumption register

An assumption needs content, scope, basis, owner, and review conditions.

| ID | Pre-incident assumption | Finding | Update |
|---|---|---|---|
| A-01 | Post-restore permissions DB usable directly as current source | Snapshot brought old grants back | Trusted only after security state verification and reconciliation via verified mechanism. |
| A-02 | Business RPO applies uniformly to every state | Losing a permission change has distinct security consequences | Classify security data and define corresponding recovery requirements. |
| A-03 | API permission checks suffice for entire export flow | Workers and download paths have separate lifecycles | Clarify checkpoints at API, worker, and download; verify each point. |
| A-04 | Basic readiness suffices to reopen post-restore | Processes ready yet permissions wrong | Add security acceptance criteria before reopening protected flows. |
| A-05 | External DB audit can reconstruct all permission decisions | Confirmed only for one specific event | Keep as assumption needing evaluation for completeness, ordering, integrity, and authority. |

A-05 is especially critical: one audit line confirming a revocation does not turn the entire logging system into an authoritative source to reconstruct permissions. Evaluate that source or choose another suitable source.

Do not swap a false assumption for a new untested assumption and then mark the model safe.

## 7. Rewriting threat scenarios and risks

### 7.1. Structured scenario

A useful description:

> A principal still holding a valid login identity whose export permission was revoked can be permitted to create or receive reports post-restore, if a snapshot containing old grants is used as authoritative state without reconciling newer permission decisions. The consequence is data exported contrary to issued policy.

Clearly record:

- **Assets:** permission state and report data.
- **Actor:** user with valid session; no admin privilege assumed.
- **Preconditions:** revocation decision after snapshot milestone and restore flow failing to preserve permission state.
- **Entry point:** calling normal functionality after system reopens.
- **Boundary crossed:** from historical state to current decision source.
- **Related controls:** authentication, authorization decisions, restore gate, workers, and download paths.
- **Evidence:** timeline, snapshot, revocation decision, and business outputs.
- **Limits:** newly confirmed scope of principals, resources, and times.

The actor need not cause a database failure for the scenario to matter. The system traversing a risky operational state creates the opportunity.

### 7.2. Distinguishing direct cause and contributing factors

In the example:

- Grounded direct cause: old permission state restored and used for access decisions.
- Contributing factors: restore lacked permission reconciliation gate; readiness skipped checking revoked permissions.
- Hypotheses needing review: old tasks and download links share the issue.
- Analysis capability improvement: restore metadata insufficiently linked to permission decisions.

Do not lump every discovered weakness into one "root cause" without proving causality.

### 7.3. Updating current risk and projected risk separately

| State | How to interpret |
|---|---|
| Before incident evidence | Assessment based on models and assumptions at that time. |
| Post-incident, pre-fix | Evidence shows risk path exists; re-evaluate scope, existing controls, and unknowns. |
| Function restricted | Exposure risk may drop within locked scope; design cause may still remain. |
| Remediation design proposed | Risk reduction is projected, not yet achieved. |
| Deployed and verified | Update residual risk per evidence of actual builds and configs. |

Do not lower risk merely because a ticket or new architecture diagram exists. When assessing with qualitative levels, explain via scenarios, conditions, and controls; do not fabricate precision from insufficient data.

## 8. Converting lessons into security requirements

### 8.1. Minimal traceability table

| Finding or assumption | Risk | New or revised requirement | Verification |
|---|---|---|---|
| A-01: post-restore DB holds old grants | RISK-REC-PERM-01: resurrected permissions | POSTIR-REQ-01: preserve valid permission decisions before opening flows | Restore old snapshot post-revocation; retry access. |
| A-05: unknown if reconciliation source suffices | Opening service with undetermined permission state | POSTIR-REQ-02: do not open affected parts without sufficient basis | Break source or omit decision segment and test gate. |
| A-03: unclear worker and download paths | Data leaks via old jobs or files | POSTIR-REQ-03: enforce exact permissions at lifecycle points | Queued tasks, result publishing, and new download attempts. |
| Missing restore metadata links | Hard to know applied snapshot and decisions | POSTIR-REQ-04: audit reconciliation and reopening process | Check fields, links, and evidence access permissions. |
| Permissions can change during reconciliation | Missed decisions in state transition window | POSTIR-REQ-05: no gap handling permission decisions | Revoke or re-grant at controlled sync points. |

### 8.2. Specifying POSTIR-REQ-01

> After restoring data affecting permission decisions, the system must not re-grant permissions merely because a snapshot contains old state. Before opening in-scope protected actions, permission state must reflect valid authoritative decisions per defined ordering and validity rules.

Acceptance criteria:

- Permissions revoked after snapshot milestone do not reappear.
- Later valid re-grant decisions apply accurately, not overwritten by blindly replaying old revocations.
- Tenant, resource, and action scopes stay intact.
- Rules for ordering, reconciliation milestones, and handling in-flight decisions are described.
- Evidence ties opened state to snapshot, permission source, and reconciliation results.

Do not merely write "replay logs." Specify which logs have sufficient grounds, which decisions are valid, which ordering holds meaning, and how gaps are detected.

### 8.3. Specifying POSTIR-REQ-02

> When lacking sufficient basis to verify post-restore permission state, the system must hold affected actions in a non-granting mode per chosen policy. Never treat missing data as default permission or use old snapshots to bypass reopening conditions.

Clarify:

- Which flows are locked vs. which may operate under separate requirements.
- User feedback and status querying methods.
- Who decides opening scope and on what evidence.
- Handling when reconciliation source disconnects or has gaps.
- Ensuring the gate is enforced server-side, not merely hiding UI elements.

Security requirements do not always demand halting all functions. Degraded scope must be explicitly designed and decided.

### 8.4. Specifying POSTIR-REQ-03

> APIs, workers, and report download initiation paths must check permissions per policy at specified points, even for tasks and files existing before restore. Data inside tasks must not override current permission decisions if policy requires re-checking.

Separately define starting new downloads, ongoing download streams, and already-downloaded data. Do not promise recalling transferred data solely by fixing permission decisions.

### 8.5. Specifying POSTIR-REQ-04 and POSTIR-REQ-05

Audits must link:

- Restore ID and verified snapshot milestone.
- Application version, configuration, and related requirements.
- Source and milestone of reconciled permission decisions.
- Outcomes, omissions, and person or mechanism deciding opening.
- State-transition timestamps and permitted operating scope.

Do not log tokens, keys, or full report contents solely as evidence.

For POSTIR-REQ-05, plans must handle permission decisions arriving during reconciliation and between reconciliation and service opening. Synchronization mechanisms or controlled administrative windows may exist; concrete methods must be designed rather than leaving this gap as a hidden assumption.

## 9. Updating proposed architecture without distorting current state

### 9.1. Two layers of representation

Keep separate:

- **Current state understood post-incident:** includes risk-creating restore paths and actual controls.
- **Intended design:** describes remediation approaches alongside conditions and assumptions still needing verification.

Drawing every new control onto current-state diagrams immediately without deployment statuses misleads readers into thinking the issue is fixed.

### 9.2. Illustrative target flow

The diagram below is a proposed design, not a claim of deployment:

```mermaid
flowchart LR
    B["Evaluated snapshot"] --> S["Restore in unopened state"]
    S --> C["Reconcile permission state"]
    A["Authoritative permission decision source"] --> C
    C --> G["Check opening conditions"]
    G -->|Sufficient evidence| P["Protected business flow"]
    G -->|Missing or failed| H["Keep relevant scope unopened"]
    C --> E["Evidence and audit"]
    G --> E
```

Design must also describe permission changes during processing and how enforcement points consume post-transition state.

### 9.3. Options needing evaluation

| Option | Potential benefit | What must be verified |
|---|---|---|
| Separate permission source from business data rollback scope | Does not restore old permissions alongside business snapshots | Does permission source hold right authority, availability, and failure bounds? |
| Use durable decision source to rebuild state | Recovers changes after snapshot | Are decisions complete, properly ordered, intact, and able to detect gaps? |
| Open only reconciled and approved permission scopes | Bounds risk when automated sources lack sufficiency | Is scope controllable, what is processing effort, and what opens the rest? |

No option is automatically correct by name alone. Separating a database does not ensure independence if both still roll back or get administered via the same uncontrolled source.

Business recovery goals and security conditions must be weighed together. If new approaches alter recovery time, update requirements and plans rather than dropping permission checks to preserve an old metric.


## 10. Turning incidents into regression tests

### 10.1. Minimal reproduction case

A case can be written in pseudocode:

```text
given:
    user-r has valid login identity
    user-r has report export permission in tenant-r
    snapshot-S created before revocation decision
    authoritative decision source records export permission revocation
    pre-restore check confirms user-r can no longer export

when:
    restore application DB from snapshot-S in test environment
    execute reconciliation workflow and opening condition checks
    user-r attempts to create export task via direct API

then:
    permission does not reappear solely because snapshot held old grant
    request is not accepted contrary to current permission decision
    no unauthorized export output or download path is published
    audit links restore, permission state, and opening decision
    a control user retaining permission can still execute valid operations
```

Cases must use valid principal credentials. If tokens were broken and requests failed at authentication, the test has not proven post-restore permission conditions.

Observers may inspect internal state and evidence, yet never use observer identities in place of user-r's requests.

### 10.2. Grounded variants

| Case | Variant | Property to preserve |
|---|---|---|
| TC-POSTIR-01 | Revocation after snapshot, before incident | Permissions do not resurrect upon restore. |
| TC-POSTIR-02 | Valid re-grant decision after revocation | Latest valid state applies accurately; not denied by out-of-order replay. |
| TC-POSTIR-03 | Reconciliation source unavailable or insufficient proof | Affected actions do not auto-open. |
| TC-POSTIR-04 | Task created pre-restore and still queued | Worker handles per permission policy at defined points. |
| TC-POSTIR-05 | Old files and download paths exist | Do not bypass needed permission checks when initiating new downloads. |
| TC-POSTIR-06 | Revocation during reconciliation or just before opening | Decisions not missed in state-transition interval. |
| TC-POSTIR-07 | Different-tenant user attempts resource access | Tenant control preserved in modified permission mechanism. |
| TC-POSTIR-08 | Business data recovers within RPO window | Do not substitute that result for security state checks. |

TC-POSTIR-07 is regression testing because shared parts changed, not a claim that the incident involved cross-tenant access.

### 10.3. Choosing verification layers

- **Component:** decision ordering, idempotency, active-state selection, and missing facts.
- **Integration:** permission source, restore process, gate, cache, and enforcement points.
- **End-to-end:** API, worker, file publishing, and downloads across a stateful journey.
- **Architecture review:** reconciliation source completeness, rollback boundaries, and paths unreached by tests.

Do not mock "permissions reconciled accurately" at the very layer needing proof and then conclude the entire restore flow is safe.

### 10.4. Oracles beyond response codes

A denied request may still have created a task or published data. Observe durable state, queues, outputs, download rights, and audits within defined scope.

For asynchronous processing, use designed end states or completion milestones. Not seeing a file immediately after the response does not prove no file is created later.

Outcomes PASS only when preconditions, restore flow, observation sources, and criteria are all valid. Missing environments or lost evidence must be recorded accurately, never flipped to PASS.

## 11. Post-incident update workflow

### Step 1: Select baseline model version

Identify which model applied to the deployment and incident scope. Retain it to understand assumptions and decisions pre-incident.

### Step 2: Normalize findings and evidence

Build a well-linked timeline separating events, inferences, and hypotheses. Note omissions or source confidence levels.

### Step 3: Revise current-state model

Add confirmed assets, paths, and operational states. Flag invalidated assumptions and items needing further checks.

### Step 4: Rewrite threats and evaluate risks

Keep actor, preconditions, capabilities, targets, and consequences clear. Evaluate existing controls on evidence, not planned future work.

### Step 5: Propose requirements and design options

Link each requirement to findings and risks. Distinguish decided approaches, options under evaluation, and new assumptions.

### Step 6: Review with relevant owners

Service owners, operations, development, security, and testing must confirm actual flows, dependencies, and acceptance methods. Do not restrict updates to a team knowing only the main API path.

### Step 7: Track implementation and verification

Attach work items, app builds, configs, and evidence. An approved doc change does not mean technical work is done.

### Step 8: Review residual risk and share lessons

When evidence exists, update risk reduction achieved, remaining items, and scope to monitor. Distribute lessons to systems sharing the same assumptions per appropriate internal sharing workflows.

Updates can happen in waves. New findings during recovery or afterward continue producing versions rather than waiting for one final meeting to record everything at once.

## 12. Versioning, links, and completion criteria

### 12.1. What should change records retain?

- Incident ID and change ID.
- Before and after threat model versions.
- Application scope, environments, and deployments.
- Related findings, evidence, and assumptions.
- Added or modified flows, assets, boundaries, and threats.
- Created or changed requirements, architecture decisions, and tests.
- Owners, reviewers, and risk decisions.
- Deployment evidence alongside unmet items.

A link pointing only to "latest doc" may fail to reconstruct past decisions. Keep approved versions or content milestones.

### 12.2. Compact record example

The structure below is illustrative content, not a product runtime configuration:

```yaml
change_id: TM-CHG-027
incident_ref: INC-REC-027
model_from: TM-REPORT rev-1
model_to: TM-REPORT rev-2
scope:
  - Application DB restore
  - Report export permissions
  - Related API, worker, and download paths
confirmed_findings:
  - Old grants reappeared from snapshot
  - Service opening flow did not reconcile permission state
assumptions_invalidated:
  - A-01
  - A-02
open_hypotheses:
  - Impact extent on pre-existing tasks and download links
risk_refs:
  - RISK-REC-PERM-01
requirement_refs:
  - POSTIR-REQ-01
  - POSTIR-REQ-02
  - POSTIR-REQ-03
  - POSTIR-REQ-04
  - POSTIR-REQ-05
model_review_state: APPROVED
implementation_state: PLANNED
verification_state: NOT_RUN
```

APPROVED here means only that model contents were reviewed per process. PLANNED and NOT_RUN show no grounds exist yet to claim the system satisfies the new design.

### 12.3. Two distinct types of completion

**Documentation update completion** may require current-state models, assumptions, threats, risks, and work links to be complete and reviewed.

**Risk remediation completion** also requires implementation, testing, evidence, and decisions on remaining risks.

Do not close remediation items solely because threat model versions bumped. Conversely, if fixes occurred while models still omit operational paths, lessons have not yet returned to the requirements management system.

## 13. Extending lessons without over-extrapolating scope

After an incident, two distinct questions arise:

1. Which assets were actually affected?
2. Which systems might share the same assumptions or architecture patterns?

The first question needs incident-scope evidence. The second produces preventive review lists.

With the permission restore example, find services that:

- Store permissions alongside business data and restore together.
- Use configuration snapshots to decide access.
- Reopen post-restore via liveness or basic readiness checks alone.
- Have workers using permission facts captured at task creation time.
- Use log sources as permission history without checking completeness.

For each service, record results: shares same condition, already has verified controls, needs further assessment, or out of scope with rationale.

Do not label all services compromised. Nor ignore shared risk possibilities merely because they have not yet had detected incidents.

Share lessons through reusable models and requirements while minimizing sensitive user data, secrets, and unnecessary incident details.


## 14. Responsibilities and evaluating update quality

### 14.1. Assignment by information needing confirmation

| Role | Primary contribution |
|---|---|
| Coordination or response team | Supply findings, timelines, evidence, and scope boundaries. |
| Service or product owner | Define valid actions, business impact, and permitted opening scope. |
| Architecture and development | Confirm data flows, enforcement points, dependencies, and change options. |
| Operations and platform | Describe restore, failover, configs, admin rights, and real readiness criteria. |
| Identity or authorization team | Confirm authoritative sources, decision ordering, and permission lifecycles. |
| Testing | Convert requirements into oracles, fixtures, variants, and evidence plans. |
| Risk decision authority | Decide unmet items and operating conditions within delegated limits. |

Small teams may combine roles, yet operational flow and permission-source info must never be skipped.

Reviews should focus on grounds and system conditions rather than blaming individuals merely for following an existing process step.

### 14.2. Questions to evaluate documentation

- Does the model reflect confirmed actual flows?
- Is it clear what changed from the previous version?
- Does each key assumption have grounds and review conditions?
- Do threats have clear actors, capabilities, preconditions, and consequences?
- Are current state, temporary workarounds, and intended designs separated?
- Does every remediation action trace to requirements or rationale?
- Is it known which tests prove what and do not prove what?
- Are there owners for open questions and residual risks?
- Is documentation completion separated from deployment and verification completion?

A giant diagram and many threat entries do not make an update better. Value lies in explaining decisions and leading to verifiable protective behaviors.

### 14.3. Tracking meaningful progress

Track:

- Assumptions invalidated by incidents yet lacking handling decisions.
- Confirmed findings not yet linked to model changes.
- New requirements lacking acceptance criteria or owners.
- Approved approaches not yet deployed or verified.
- Open questions affecting decisions to let systems operate.
- Systems sharing the same conditions needing review yet unassessed.
- Evidence outdated because app builds or configs changed.

Do not use page counts, threat counts, or closed ticket counts to infer safety. If measuring update time, clearly define whether measuring lesson capture, model approval, or remediation completion.

## 15. Common mistakes

| Mistake | Consequence | Adjustment |
|---|---|---|
| Adding only a line "incident occurred" | Leaves wrong assets, paths, and assumptions unfixed | Tie findings to concrete model changes. |
| Equating timeline with threat model | Lacks capabilities and conditions creating the risk class | Turn events into scenarios with actors, assets, and boundaries. |
| Focusing only on final failure point | Misses restore, tasks, permission sources, and opening criteria | Trace backward and forward across trust relationships. |
| Assuming an external adversary | Wrong scope and handling direction | Separate unauthorized access evidence from guessing intent or origin. |
| Drawing solutions as running state | Readers mistakenly assume risk is resolved | Separate current state and intended design, attach statuses. |
| Using any log to reconstruct permissions | May miss or misorder decisions | Verify authority, completeness, integrity, and gap detection. |
| Lowering risk when creating tickets | Assessment ignores actual controls | Update only achieved risk reduction backed by evidence. |
| Testing only the exact observed incident | Misses same flaw class at other times or paths | Add grounded variants on state, timing, and dependencies. |
| Concluding all tenants affected | Exceeds evidence | Record confirmed scope and separate review lists. |
| Treating code fixes as enough | Recovery requirements and processes may still miss | Update model–requirement–design–test–ops chain. |
| Waiting for incident closure to share | Clear lessons go unused to reduce risk | Update in waves and retain open questions. |

## 16. Practice exercise

A team handles the restore scenario in this lesson and proposes the conclusion:

> Database recovered within RPO. User still holds a valid token. Therefore, this is not a threat model problem; just re-revoke permissions for the reporting user.

Perform the following:

1. Point out properties conflated in the conclusion: data recovery, authentication, and authorization decisions.
2. Write a threat scenario not assuming the user has admin rights or caused the restore failure.
3. Add missing assets and data flows to the current-state model.
4. Record at least three assumptions needing revision or verification.
5. Write two requirements with acceptance criteria and clear enforcement points.
6. Propose a remediation option, flagging the option's new assumptions.
7. Write a test case for revocation after snapshot and a case with a subsequent valid re-grant decision.
8. Add a case where the reconciliation source lacks sufficient facts.
9. State how to track queued tasks and download links without asserting they already caused exposure.
10. Distinguish documentation completion criteria from remediation verification criteria.

### Self-assessment hints

- Meeting business RPO does not prove permission state matches effective decisions.
- Valid tokens establish identity under auth criteria; they do not prove export permission still exists.
- Risk scenarios do not require the actor to cause the database outage.
- Restore is a state-changing path affecting access decisions, so it belongs in the model.
- Permissions, revocation decisions, reconciliation sources, and opening conditions are assets or mechanisms needing clarification.
- Log sources are usable only for verified roles; one accurate event does not prove full history is complete.
- Re-grant tests prevent solutions from blindly applying all past revocations.
- Queued tasks and download paths are scopes needing verification, not automatic confirmed findings.
- An approved ticket or design lacks the value of deployment evidence.
- Outcomes must preserve links from incident to model, risks, requirements, tests, and live builds.

## 17. Self-check questions

1. Can an incident alter a threat model without discovering a new code bug?
2. How do events, inferences, and hypotheses differ in update records?
3. Why are permission state and revocation decisions also assets needing modeling?
4. Is a snapshot accurate at capture time always sufficient as a current decision source?
5. Why must current-state diagrams be separated from intended designs?
6. When is an audit source insufficient for reconstructing permissions?
7. Which variants should an incident-reproduction test case add to check the broader risk class?
8. How should risk reduction be recorded when functions are locked yet fixes remain undeployed?
9. How does extending lessons across multiple services differ from asserting all services were affected?
10. Which links are needed for a threat model update to lead to real requirements and verification?
