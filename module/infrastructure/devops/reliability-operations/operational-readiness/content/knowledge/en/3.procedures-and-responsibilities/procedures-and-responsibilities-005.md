# Gathering Pre-Review Evidence and Logging Open Clarifications

An Operational Readiness Review (ORR) can only yield trustworthy judgments when participants can inspect evidence of how a service is designed, deployed, and operated. Statements like "alerts are configured", "the team tested recovery", or "the service handles load" are assertions that must be verified against configurations, test results, observability data, and accountable owners. If evidence is missing, inaccessible, or does not directly answer the question, the team must log the gap and clarify it before reaching a conclusion.

In the **DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS** module, ORR preparation connects service ownership, SLI/SLOs, system capacity, observability, alerting, runbooks, and incident response into an auditable workflow. This lesson focuses on planning evidence collection, identifying sources and providers, checking quality, managing open clarifications, and preparing the package so the review session focuses on real risks.

## 1. Purpose of Gathering Pre-ORR Evidence

Collecting evidence ahead of the review helps teams answer three questions:

1. **Which criteria are already met?** Concrete, in-scope, and still-valid evidence must be cited.
2. **What remains unproven?** Distinguish among unlocated documents, nonexistent controls, unexecuted tests, and conflicting data.
3. **Who needs to clarify or decide?** Every unanswered question must have a tracker, due date, and impact on the readiness decision.

A strong evidence package lets reviewers pre-read, cuts time spent hunting for links during meetings, and reserves discussion for items requiring judgment. It also creates an audit trail for tracking post-ORR actions and re-evaluating when the service changes.

**Evidence** is verifiable data or artifacts supporting or refuting a claim about the service. Evidence can be configurations, change records, test results, metrics, dashboards, operational docs, drill records, or direct observation. A statement in a meeting can provide a lead, but is rarely sufficient by itself to prove a control works.

**An open clarification** is a question the team cannot answer conclusively with existing information. Causes may include missing evidence, unaligned definitions, insufficient scope in data, conflicting sources, or unclear decision authority. Clarifications must be tracked separately so they are not overlooked during preparation.

## 2. Start from Review Criteria and Service Boundaries

Do not collect documents on an ad-hoc "send whatever is handy" basis. First, the ORR facilitator needs agreement on which service is being evaluated, which version or change applies, which environment is reviewed, critical user journeys, and applicable readiness criteria.

Review boundaries typically include:

- The service and version planned for production, including new components or significant changes.
- Dependent services, vendors, datastores, networks, platforms, and identity systems affecting operational behavior.
- Critical user or business journeys to protect.
- Teams responsible for development, operations, support, and decision making.
- Load profiles, deployment regions, criticality tiers, and failure scenarios in scope for verification.

Criteria must be phrased as verifiable questions. For instance, "has monitoring" is too broad. Rephrase it as: "Can the on-call team detect when checkout success rate drops below target within the agreed window, receive an alert via the on-call channel, and open the relevant dashboard?". Specific questions pinpoint the right evidence and verification method.

### From Criteria to Evidence Requirements

| Readiness Group | Evaluation Question | Example Evidence to Collect |
|---|---|---|
| Ownership | Who owns service health and who receives alerts? | Service profile, owner assignments, on-call roster, escalation directory. |
| SLI/SLOs | How is service quality defined and measured? | SLI definitions, SLO targets, measurement queries, windows, and dashboards. |
| Capacity | Can the service sustain expected load with adequate headroom? | Load forecasts, limits, load test results, headroom, and scaling plans. |
| Observability | Does the team have sufficient data to detect and investigate degradation? | Metrics, logs, traces, dashboards, and sample traces. |
| Alerting | Do alerts have valid conditions, recipients, and actions? | Alert configs, routing test results, alert history, and response instructions. |
| Runbooks | Can on-call responders execute the documented steps? | Current runbooks, required access permissions, and drill or check results. |
| Incident response | Can the team triage, coordinate, and recover from incidents? | Playbooks, severity model, drill minutes, incident timelines, and related postmortems. |
| Backup and recovery | Can data be restored within agreed targets? | Backup policy, restore test results, RTO/RPO, and known limits. |
| Release | Can deployment occur safely and be halted or rolled back when needed? | Release plan, halt conditions, rollback procedure, and relevant test results. |

This list is a starting point. Services with critical data, external dependencies, or broad impact may require custom criteria. Reviewers should request evidence matching the service's actual boundaries and risks rather than applying an identical checklist mechanically across every system.

## 3. Assigning Preparation Responsibilities

Gathering evidence is collaborative. The facilitator manages progress and package completeness; the service owner ensures content accurately reflects the service; domain owners provide evidence within their areas; reviewers verify suitability and raise questions; and authorized decision makers resolve risks or issue go/no-go conclusions per organizational mechanisms.

| Role | Pre-ORR Responsibilities | Deliverables |
|---|---|---|
| **Service owner** | Confirm scope, criteria, criticality, dependencies, and overall readiness state. | Service profile, domain owner list, and confirmation of known risks. |
| **ORR coordinator / facilitator** | Schedule reviews, break criteria into evidence requests, track progress, and prepare the agenda. | Evidence register, clarification log, agenda, and reviewer roster. |
| **Evidence owner** | Locate, generate, or extract evidence; explain its scope, timestamp, and limitations. | Evidence links or records with metadata and contact details. |
| **Technical lead / development team** | Provide architecture, configuration, release, testing, and failure-behavior info. | Diagrams, relevant configs, test results, and rollback plans. |
| **SRE / operations / platform** | Provide monitoring, capacity, on-call, operational procedures, and recovery info. | Dashboards, alert tests, runbooks, capacity or restore test results. |
| **Security / privacy / compliance** | Review specialist controls when the service carries corresponding requirements. | Assessment results, exceptions, mitigations, and sharing restrictions. |
| **Reviewer** | Compare evidence against criteria, inspect clarifications, and log findings. | Comments referencing specific criteria and evidence. |
| **Decision owner** | Decide risk acceptance or go/no-go within delegated authority. | Decision, attached conditions, and tracking owner. |

One person can cover multiple roles in small teams, provided it is clear which role is being exercised. Evidence providers should not treat submitting a document as confirming a criterion is met; reviewers must verify independently. For high-risk findings, risk acceptance must belong to the properly authorized role.

## 4. Pre-Review Evidence Collection Process

The process below can be scaled to service size and criticality. Timelines are illustrative; organizations must select lead times sufficient for both providers and reviewers to inspect materials.

```mermaid
flowchart TD
    A[Lock ORR scope and criteria] --> B[Break criteria into evidence requests]
    B --> C[Assign evidence owners and due dates]
    C --> D[Collect and register evidence]
    D --> E[Verify source, scope, timestamp, and quality]
    E --> F{Sufficient to evaluate?}
    F -->|Yes| G[Reviewer pre-read]
    F -->|No| H[Log clarification or finding]
    H --> I[Assign owner and due date]
    I --> D
    G --> J[Finalize agenda and package before meeting]
    J --> K[ORR: verify, discuss, and decide]
```

### Step 1: Lock Scope and Criteria

The facilitator and service owner define the service, version, environment, planned release date, critical journeys, and dependencies under review. Next, they align on review criteria, definitions of "met", "unmet", and "not applicable", and any special evidence requirements.

If scope changes during preparation, document the change and re-evaluate affected evidence requests. For instance, adding a new deployment region can raise questions around failover, data, routing, dashboards, and on-call coverage in that region.

### Step 2: Translate Criteria into Evidence Requests

Each criterion should map to one or more concrete requests. A good request specifies what needs proving, acceptable evidence types, required coverage scope, provider, and due date.

Example:

| Element | Example Content |
|---|---|
| Criterion | Alerts for checkout journey degradation reach the right on-call responder. |
| Evidence request | Provide active alert configuration and routing test results in the specified environment. |
| Scope | Checkout service, production routing or staging environment with explicitly stated differences. |
| Evidence owner | Observability/on-call routing owner. |
| Reviewer | Person verifying config, trigger conditions, and actual recipients. |
| Acceptance criteria | Alert condition, exact routing target, context payload, and next action can be verified. |

Not every criterion needs bulky documentation. A test result with full metadata proves more than scattered screenshots. Conversely, a design document cannot prove a live configuration works as intended.

### Step 3: Assign Providers and Due Dates

Every request needs a specific evidence owner. Backup or supporting contacts can be added if data sits with another team. Due dates must leave buffer for reviewer pre-read and follow-up when questions arise.

The coordinator should track statuses using standardized labels, such as:

- **Requested:** request sent, awaiting provider.
- **In progress:** owner is locating or generating evidence.
- **Submitted:** evidence sent, not yet verified by reviewer.
- **Under review:** reviewer is inspecting.
- **Accepted:** evidence satisfies the request within the stated scope.
- **Needs clarification:** open questions remain.
- **Rejected / insufficient:** evidence fails to meet request or lacks essential info.
- **Not applicable:** criterion does not apply with rationale and validator confirmation.

These labels track package progress. `Submitted` does not mean a criterion is met; mark `Accepted` only after reviewer verification.

### Step 4: Gather from Traceable Sources

Prefer evidence pulled from authoritative, re-accessible sources: configuration management systems, monitoring platforms, CI/CD pipelines, testing tools, operational doc repositories, or incident logs. When screenshots are necessary, attach source links or details enabling others to re-verify.

For each piece of evidence, record at minimum:

- Unique evidence ID and the criterion or request it supports.
- Brief description of what the evidence demonstrates.
- Source or access link and provider.
- Creation or extraction timestamp, plus the time window data covers.
- Related service, version, environment, region, or configuration.
- Limitations, assumptions, filters, or uncovered scope.
- Review status, reviewer, and date of latest inspection.

Do not include passwords, tokens, secret keys, personal data, or unnecessary sensitive details in ORR packages. If a security config must be demonstrated, use an extract with secret values redacted while keeping attributes needed for inspection. Share evidence only with users holding appropriate permissions.

### Step 5: Pre-Check Quality Before Sending to Reviewers

The evidence owner self-checks that evidence matches the right service, version, and environment; links resolve; timestamps are current; content answers the question; and limitations are disclosed. The coordinator checks package completeness while reviewers evaluate criterion fulfillment.

### Step 6: Reviewer Pre-Read and Questions

Reviewers should read evidence prior to the meeting, flagging clear items and open discussion points. Questions should point to criterion or evidence IDs, describe what is unclear, and specify what info is needed. Broad questions like "what about monitoring?" are hard to assign and verify as resolved.

### Step 7: Finalize Package and Meeting Agenda

Prior to ORR, the facilitator distributes the agreed package version, clarification list, known findings, agenda, attendee list, and decisions requested. If critical areas remain unproven, the agenda must allocate time to assess impact and next steps.

## 5. Evaluating Evidence Quality

A file's existence does not mean it proves what needs proving. Reviewers should check the following attributes and explain any accepted limitations.

| Attribute | Verification Question | Weak Evidence Signs |
|---|---|---|
| **Relevance** | Does evidence directly address the criterion? | Doc describes general systems without covering the service under review. |
| **Scope accuracy** | Does it match the right service, version, environment, region, and business flow? | Staging results used to claim production readiness without stating differences. |
| **Freshness** | Does evidence reflect current state or release timing? | Old config screenshots, stale runbooks, or metrics from a prior version. |
| **Provenance** | Is it clear who created it, from where, and when? | Unsourced screenshots lacking timestamps or validators. |
| **Completeness** | Does evidence cover all required test conditions? | Load test reports throughput only while omitting latency and errors. |
| **Verifiability** | Can reviewers open sources, see methods, or repeat checks? | Copied conclusions lacking supporting data or methodology. |
| **Consistency** | Does evidence conflict with dashboards, configs, or other docs? | Doc states one SLO target while dashboard queries compute a different definition. |
| **Integrity** | Is there confidence content was not altered or cropped misleadingly? | Extract of unknown origin missing conditions or failure cases. |
| **Security and access** | Do recipients hold viewing rights and is sensitive data minimized? | Package contains tokens, customer records, or info unnecessary for review. |

Freshness must be judged by the nature of the evidence. An approved policy may remain valid for a long period; a dashboard or on-call schedule can change daily. Do not enforce a single age cutoff for all artifacts. Record timestamp, state, and why evidence still represents the system being released.

### Example: Inspecting Evidence for an SLO

Suppose a criterion asks the team to prove valid checkout request success rate is measured and tracked against an SLO. A dashboard screenshot showing only `99.95%` does not tell reviewers enough. The package should include definitions of valid and successful requests, measurement query or config, time window, service/environment, data span, retry handling, and exclusions. If the query measures only HTTP 200 without confirming transaction persistence, the team must disclose that limit and clarify whether the metric reflects user outcomes.

### Example: Inspecting Evidence for a Restore Test

A doc stating "backup succeeded" proves only that the backup job reported success by its own checks. Proving recoverability requires restore test results: selected backup snapshot, data point-in-time, target restore environment, executed steps, verified data integrity, restore duration, and variance against RTO/RPO. If only partial data was restored, state the scope clearly so reviewers do not overgeneralize.

## 6. Logging Open Clarifications and Clarification Requests

Clarifications should be logged as soon as spotted, without waiting for the ORR meeting. Early logging identifies who has answers, gathers the right evidence, and prevents assumptions from hardening into conclusions.

### Classifying Open Clarifications

| Type | Description | Example |
|---|---|---|
| Missing evidence | Required data to verify a criterion has not been located. | Missing results from testing alert delivery to on-call responders. |
| Missing definition | Parties have not aligned on meaning or calculation. | "Successful checkout" does not state whether transaction persisted or just returned HTTP 200. |
| Missing scope | Data exists, yet covered components or environments are unclear. | Load test results do not indicate whether autoscaling or prod-like config was enabled. |
| Conflicting evidence | Two sources show differing results. | Runbook lists one alert threshold while live config uses another. |
| Unclear responsibility | Decision or action owner is undefined. | Unclear which team handles failures from the payment provider. |
| Unclear risk or decision | Issue exists, yet impact is unassessed or lacks an acceptor. | Restore test missed RTO, yet no release-condition decision exists. |

### Structure of a Good Clarification Request

A clarification should be concise, neutral, and actionable. Record:

1. **Reference ID:** related criterion, request, or evidence ID.
2. **What is known:** describe existing data and its source.
3. **What is unclear:** state precisely what is missing, ambiguous, or conflicting.
4. **Question to answer:** ask the recipient to confirm a specific definition, scope, result, or decision.
5. **Additional evidence needed:** type of data, config, test, or doc that can resolve the question.
6. **Owner and due date:** one primary tracker, helpers if needed, and response deadline.
7. **Impact:** which readiness criteria, users, or decisions are affected until clarified.

Example:

> **CL-014 — Calculation of Successful Checkout**  
> Known: dashboard currently counts HTTP 200 responses from the checkout API.  
> Unclear: unconfirmed whether the metric requires the order to be durably persisted.  
> Question: does the current SLI exclude cases where the API returns 200 but order persistence fails or status is indeterminate?  
> Needed: SLI definition, measurement query, and sample reconciliation test cases.  
> Owner: checkout SLI owner.  
> Impact: checkout SLO conclusions may not reflect real user outcomes.

Avoid accusatory phrasing like "why didn't the team do this right?". Describe existing evidence, the gap to resolve, and the decision riding on the answer. If the accountable person is unknown, the coordinator must assign someone to find the right owner rather than leaving the item orphaned.

### Clarification Processing Statuses

- **Open:** logged, awaiting full response.
- **Assigned:** owner and due date designated.
- **Answered:** response provided, pending evidence verification or confirmation.
- **Resolved:** reviewer confirms question is settled within requested scope.
- **Converted to finding:** question exposed a defect or risk requiring management as a finding.
- **Deferred:** postponed with justification, acceptor, and review date.

A verbal reply can add context without necessarily resolving the question. Move to `Resolved` only after reviewers inspect related info and evidence. If the question reveals a control is missing or broken, convert it into a finding rather than closing via explanation.

## 7. Distinguishing Evidence, Clarifications, and Findings

These three record types are related but serve distinct purposes:

| Record | When Used? | Core Contents | Expected Outcome |
|---|---|---|---|
| **Evidence record** | Artifacts or data exist supporting criterion verification. | Source, scope, timestamp, owner, linked criterion, and review status. | Reviewers can verify claims. |
| **Clarification** | Insufficient info to understand or evaluate an item. | Question, known facts, gap, responder, and due date. | Answer backed by evidence, or conversion to a finding. |
| **Finding** | An unmet criterion, missing control, or risk requiring handling is confirmed. | Description, impact, severity, action, owner, due date, and status. | Remediation or authorized risk acceptance. |

Example: a reviewer sees no alert-test evidence and opens a clarification requesting routing test results. If the team runs the test and confirms alerts fail to reach on-call, that item becomes a finding. If alerts work but route to a disbanded team, the finding must capture impact and remediation. Do not mark a criterion met merely because a question was answered.

### Recording Trackable Findings

A finding should include at minimum:

- ID and related criterion.
- Description of the fact or unmet control with supporting evidence.
- Potential impact on users, reliability, data, or recoverability.
- Priority per organizational model and rating rationale.
- Corrective action or mitigation.
- One accountable owner, supporting executors, and due date.
- How closure will be verified.
- Risk acceptance decision, if any, with authorized acceptor, scope, and review window.

A finding should close only upon evidence confirming the action finished and the criterion is satisfied or covered by an approved alternative decision. Creating a ticket or marking it "in progress" does not reduce risk by itself.

## 8. Organizing the Evidence Register and Clarification Log

The evidence register is the central catalog showing which artifact substantiates each criterion, who provided it, and how far reviewers have verified it. The clarification log tracks open questions and their resolution. Both catalogs can live in the same tool, while keeping record types and statuses distinct.

### Sample Evidence Register

| Evidence ID | Criterion | Description / Source | Evidence Owner | Timestamp / Scope | Reviewer | Status |
|---|---|---|---|---|---|---|
| EV-OWN-01 | Ownership | Service profile and on-call roster | Service owner | Current version, production | Reviewer A | Accepted |
| EV-SLO-02 | SLI/SLOs | SLI definition and measurement query | SLO owner | 30 days, checkout | Reviewer B | Under review |
| EV-OBS-03 | Alerting | Alert config and routing test results | Observability owner | Specified config version | Reviewer A | Needs clarification |
| EV-REC-04 | Recovery | Restore test results | Data/platform owner | Specified test data scope | Reviewer C | Submitted |

These IDs are examples. Organizations can use other naming conventions provided they are unique and link across criteria, evidence, questions, and findings. Store links to source systems rather than duplicating unversioned copies. If a snapshot copy is necessary, note extraction date and source location.

### Sample Clarification Log

| Clarification ID | Reference | Question / Open Point | Owner | Due | Impact | Status |
|---|---|---|---|---|---|---|
| CL-014 | EV-SLO-02 | Does the SLI reflect durably persisted orders? | SLO owner | Before review day | Reliability of SLO conclusions | Open |
| CL-015 | EV-OBS-03 | Does test config match production routing? | Observability owner | Before review day | Ability to page right responders | Assigned |

Do not copy entire documents into the register. The catalog needs just enough metadata for reviewers to find sources, grasp scope, and know who can explain details. For rapidly changing data, note version or extraction time so readers do not inadvertently assess stale state.

### Example Evidence Record Structure

```yaml
evidence_id: EV-OBS-03
criterion_id: ORR-ALERT-02
title: Checkout alert routing test results
source: "Link to config and test record in internal system"
evidence_owner: "Observability owner"
captured_at: "2026-11-30T09:30:00+07:00"
scope:
  service: checkout
  environment: staging
  version: "release-candidate"
limitations:
  - "Need to confirm staging alert target matches production"
review:
  status: needs_clarification
  reviewer: "Reviewer A"
```

This illustrates metadata structure, not a mandatory schema. Omit access secrets or customer data from description fields. If one piece of evidence spans multiple scopes or versions, split records or label each scope clearly so reviewers are not misled.

## 9. Preparation Schedule and Pre-Meeting Readiness Criteria

A preparation schedule can be structured around relative milestones as follows:

| Reference Timing | Activity | Expected Output |
|---|---|---|
| T-10 to T-7 days | Lock scope, criteria, reviewers, and evidence owners. | List of evidence requests, owners, and deadlines. |
| T-7 to T-4 days | Gather documents, data, and test results. | Evidence register with sources, scope, and timestamps. |
| T-4 to T-2 days | Reviewer pre-read, issue clarifications, and draft initial findings. | Clarification log, finding list, and meeting questions. |
| T-2 to T-1 days | Supplement evidence, confirm open risks, and lock agenda. | Versioned review package, attendees, and decisions needed. |
| ORR Day | Verify critical items, discuss risks, and record decisions. | Minutes, criterion outcomes, and action register. |
| Post-ORR | Assign actions, track due dates, and verify closure criteria. | Updated findings and auditable decision record. |

Before sending meeting invites or locking the agenda, the facilitator should verify:

- Service scope, version, and review criteria are confirmed.
- Critical criteria have evidence owners and either evidence or clear missing status.
- Source links open for intended reviewers; access permissions tested.
- Evidence includes timestamps, scope, version, and necessary limitations.
- Conflicts and unresolved questions have owners and due dates.
- Known findings include impact, severity, action, and accountable owner.
- Authorized decision makers for risks or go/no-go are identified.
- Sensitive contents are handled appropriately prior to sharing.

If a critical criterion still lacks evidence, highlight it in the agenda and notify the decision owner before the meeting. The organization may proceed with the review to clarify or postpone the deployment decision based on its rules and authorities. Never present an "unknown" item as if it were verified.

## 10. Facilitating Clarifications During the ORR Session

During the meeting, the facilitator keeps discussion anchored to criteria and evidence. For each open clarification, align on:

1. What does existing data prove?
2. Which parts remain assumptions or untested?
3. If an assumption is wrong, what is the impact on users or operations?
4. What evidence or test is needed to conclude?
5. Who is accountable and when can it be completed?
6. Should the decision halt, add conditions, or escalate to risk acceptance?

The facilitator should log conclusions in brief, referenced sentences. Example: "EV-OBS-03 proves alerts route to the staging channel; no evidence confirms production routing yet. Observability owner to check production config before date X; alert routing criterion remains `needs clarification` until reviewer verifies." This clarifies what is known, what is unknown, the owner, and closure conditions.

If the meeting uncovers a new issue, create a clarification or finding immediately in the action log. Avoid capturing critical decisions solely in personal notes or chat messages unlinked to the ORR record.

## 11. Common Mistakes When Preparing Evidence

**Submitting bulky docs unlinked to criteria.** Reviewers are left guessing what each artifact proves. Record criterion IDs and short descriptions for every item.

**Using screenshots without source or timestamp.** Images may be stale or from another environment. Attach links, timestamps, versions, and scope.

**Equating submission with meeting criteria.** `Submitted` means handed in. Reviewers must inspect contents and record verification status.

**Using staging results for production claims without explaining differences.** State where configs match, where they differ, and what remains unproven.

**Closing questions with unsupported verbal explanations.** If a question asks to confirm technical behavior, supply relevant data, configs, or test results.

**Leaving questions unowned.** Every clarification needs one primary owner and deadline; if the right specialist is unknown, the facilitator is responsible for finding them.

**Conflating clarifications and findings.** An unanswered question is not automatically a defect; a finding is a confirmed gap needing remediation or risk acceptance. Separating them sharpens prioritization.

**Omitting evidence limitations.** A narrow test cannot prove all traffic levels or regions. State limits so conclusions do not overreach data.

**Oversharing sensitive data.** ORR packages should hold only necessary data, with secrets masked and access restricted appropriately.

**Failing to update records after changes.** When configs, versions, or dependencies change, prior evidence may become non-representative. Re-evaluate criteria and replace or supplement records accordingly.

## 12. Maintaining Traceability After ORR

Evidence collection does not end when the meeting adjourns. ORR minutes must link to the evidence register, clarification log, findings, and decision. Each action requires an owner, due date, completion criteria, and closure evidence. If a risk is accepted, records must identify the acceptor, rationale, scope, mitigations, and review trigger.

Once an action completes, the reviewer or assigned verifier inspects the new evidence, updates status, and records the check date. When the service changes version, SLOs, architecture, vendors, on-call schedules, or recovery procedures, the service owner must identify outdated evidence and request updates.

A traceable ORR record lets future operators understand why the team judged the service ready, which risks were accepted, and which conditions must be re-checked. That is the foundation for accountable operations and sustained reliability throughout the service lifecycle.
