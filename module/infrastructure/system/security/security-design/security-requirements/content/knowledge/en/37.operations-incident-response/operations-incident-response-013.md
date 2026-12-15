# Updating requirements after an incident

## 1. Objective: turning incident lessons into verifiable obligations

An incident may be contained and the service returned to operation, yet assumptions or gaps that enabled the incident remain in specifications. If the outcome is only "be more careful" or "add security," developers lack clear grounds to alter system behavior.

**Updating requirements after an incident** is the process of using evidence and analysis to decide which requirements need adding, revising, keeping, or replacing; then driving changes through design, implementation, testing, and operations.

Outputs need to answer:

- Which observations indicate a change is needed?
- Which protection objectives and risks are involved?
- Was this a missing requirement or did the system fail to meet an existing requirement?
- To which versions, data, and processing paths do new obligations apply?
- Who confirms content and who implements?
- Which evidence suffices to verify changes took effect?

[NIST SP 800-61 Rev. 3](https://nvlpubs.nist.gov/nistpubs/SpecialPublications/NIST.SP.800-61r3.pdf) places improvements from operations, response, and recovery under ID.IM. Lessons can be shared and used immediately once sufficient basis exists, without waiting for all recovery activities to end.

In this module, the feedback loop must connect:

**Incident → evidence → causes and gaps → risks → requirements → architecture → testing → operational evidence.**

The goal is not creating more requirements after every incident. The goal is fixing the exact protection gaps and proving changes help.

## 2. Activities to distinguish

| Activity | Goal | Example |
| --- | --- | --- |
| Containment | Limit ongoing harm | Hold data export flow in affected scope |
| Technical remediation | Remove specific bug or weakness | Fix worker using stale permissions |
| Recovery | Return operations to acceptable state | Reopen service with verified configuration |
| Post-incident report | Record what happened, actions, and effectiveness | Timeline, scope, evidence, and lessons |
| Requirement update | Change obligations the system or process must meet | Require checking permissions at export delivery time |
| Improvement verification | Confirm changes meet requirements | Test permission revocation while tasks are running |

A hotfix may need deployment before long-term specs finish. Still record rationale, scope, and limitations of the decision, then reconcile it against related requirements and risks.

Conversely, editing documents does not mean the system is fixed. Separate at least three states:

- Requirement content confirmed.
- Satisfying mechanisms deployed in scope.
- Evaluation and operational evidence sufficient per criteria.

Closing an incident in coordination terms also does not close improvement tasks. Those tasks must have separate tracking, owners, and completion criteria.

## 3. Preparing reliable inputs

### 3.1. Gathering what is needed for decisions

Inputs may include:

- Timelines of detection, access, permission changes, containment, and recovery.
- Authentication, authorization, and business action logs.
- Data on tasks, queues, files, and delivery paths.
- Code versions, configs, policies, and feature flags at incident time.
- Requirements, designs, and test criteria then in effect.
- Investigation results and unverified scopes.
- Exception, assumption, or risk acceptance decisions.
- Observability limits affecting conclusions.

Do not copy all incident data into requirements docs. Reference protected artifacts and state necessary conclusions.

### 3.2. Separating facts, inferences, and unknowns

| Information type | Example | How to record |
| --- | --- | --- |
| Evidence-backed observation | Post-revocation, system still delivered an export to the same user | Cite artifact, timestamp, and confirmed scope |
| Tested inference | Worker did not re-check permissions at delivery time | State analysis or reproduction basis |
| Hypothesis | Other download paths might bypass permissions | Assign verifier, do not record as fact |
| Evidence gap | Logs insufficient to link a file to recipient | State limits on scope conclusions |
| Proposal | Add permission check point before delivery | Enter into changes needing assessment and confirmation |

Absence of access logs does not prove absence of access. One confirmed wrong operation also does not prove all data of that type was exposed.

Conclusions need appropriate certainty and bounds. When new info emerges, revise conclusions with versions rather than silently altering old records.

### 3.3. Checking baseline at the right point in time

Know when the incident occurred:

- Which requirements were active?
- Which version was deployed?
- Which exception conditions applied?
- Which evaluation evidence existed and what was its scope?

Do not use newly added requirements to rewrite conclusions that the old build had met them. One can conclude the old build met a narrow requirement yet lacked sufficient protection for a broader objective.

## 4. Analyzing causes and classifying gaps

### 4.1. Do not stop at "human error"

A statement like "staff forgot to lock permissions" fails to explain:

- Did the system reflect permission changes accurately?
- Did the operation have observable results?
- Did any path use caches or previously captured permissions?
- Did the process have accountable owners and suitable tools?
- Did prior testing cover that condition?

Multiple factors may contribute: design assumptions, data, configs, processes, and monitoring capability. Analyze enough to choose impactful changes, without forcing every incident into a single cause.

[NIST SSDF 1.1, group RV.3](https://nvlpubs.nist.gov/nistpubs/SpecialPublications/NIST.SP.800-218.pdf) covers analyzing root causes, finding similar weaknesses, and updating development processes to reduce recurrence. This extends from one specific bug to the class of problems needing prevention.

### 4.2. Choosing the right change type

| Gap | Example | Handling direction |
| --- | --- | --- |
| Clear requirement violated by implementation | API skipped tenant check despite spec requiring it | Keep obligation, fix implementation, and add evidence/regression |
| Requirement lacks scope | Stated permission check only at task intake | Expand scope clearly to processing or delivery times needing protection |
| Ambiguous requirement | "Revoke permissions fast" | Define start event, processing paths, limits, and measurement |
| Missing requirement | No obligation controlling export download paths | Add requirement with source and rationale |
| Design fails requirement | Download mechanism cannot support specified permission limits | Change design or review requirement change under proper authority |
| Process not executed | Permission change never persisted cleanly | Fix process, feedback tools, and accountability |
| Insufficient evaluation | Tests checked task creation, not result downloads | Expand criteria and evaluation plans |
| Risk accepted yet context changed | Past limits insufficient after adding sensitive data types | Re-evaluate decision and measures |
| Obligation source needs clarification | Contractual condition unmapped | Confirm scope with accountable role |

One finding may need multiple action types. Still, do not rewrite all functional requirements if the flaw lies in implementing an already-clear obligation.

### 4.3. Finding places with the same assumption

If the bug came from using queue-time permissions, examine other flows sharing that assumption: sending emails, exporting reports, partner syncs, or file-processing tasks.

This is a scope to analyze, not a conclusion that all those flows have bugs. Each conclusion must be confirmed by suitable evidence.

## 5. Deciding to add, revise, keep, or replace requirements

### Keep unchanged

Choose when the obligation is accurate, sufficiently scoped, and still fits. Update implementation, testing, or operations while linking the incident to the existing requirement.

### Revise a requirement

Choose when needing to clarify scope, conditions, timing, parameters, or criteria. Keep IDs if organizational management rules permit, yet maintain clear versioning and history.

### Add a new requirement

Choose when an independent obligation was unstated, such as bounding pre-issued download paths or auditing delivery decisions.

### Split or merge

Split an overly broad sentence into separate obligations to evaluate individually. Merge duplicates if doing so preserves conditions and protection levels.

### Replace or retire by scope

Execute only when applicability grounds end or obligations transfer cleanly. Never retire a requirement solely because it produces hard-to-fix findings.

Choices must preserve traceability from sources, objectives, and risks to current requirements. Do not let code or doc refactoring drop obligations that still need protection.

## 6. Example: permissions revoked yet export still delivered

### 6.1. Context and evidence

Suppose a project records platform has asynchronous data exports. Users must belong to the tenant and hold Reader permission on the project to request exports.

Current requirement:

**SR-EXP-CREATE-01 v1.0:** Export task creation API must verify requester identity, tenant, and project read permission at intake time.

The protection goal is limiting data delivery to users retaining proper permissions. However, revocation effectiveness time and running task behavior were under-specified.

Hypothetical confirmed facts:

| Code | Observation | Basis |
| --- | --- | --- |
| F-01 | 09:59, user U holds permission and creates task J for project P | Intake audit and permission state |
| F-02 | 10:03, revoking U's Reader on P confirmed successful | Permission change record from authoritative source |
| F-03 | 10:10, worker creates file for J from saved context | Task trace and output info |
| F-04 | 10:11, U still receives P's export data | Delivery evidence and sample data reconciliation |
| F-05 | Worker and delivery path did not re-check revoked status | Implementation analysis and controlled reproduction |

Unconfirmed items, such as whether all old files share the issue or others downloaded, must be recorded separately for investigation.

### 6.2. What actually needs to change?

SR-EXP-CREATE-01 may have been executed accurately at 09:59. Fixing only the task creation API will not stop delivery at 10:11.

Gaps include:

- Spec did not cover delivery time.
- No clear limit for revocation effectiveness across the export flow.
- Issued download paths omitted from permission-maintenance scope.
- Testing used unchanging permissions throughout tasks.
- Operational evidence needs clearer links between permission changes and delivery decisions.

Do not conclude the entire authentication mechanism needs replacing. Here, U may remain a valid user for other projects. The issue is permission on P, not necessarily account-wide identity.

Encryption at rest also does not stop the app from delivering data to someone who lost permission. Changes must target the exact harm path.

## 7. Writing verifiable post-incident requirements

The following requirements are illustrative proposals. Thresholds take effect only when confirmed via organizational processes.

### 7.1. Keeping accurate obligations at intake time

**SR-EXP-CREATE-01 v1.0** remains active because permission checks at task creation are still needed. Do not edit it merely to inflate updated-requirement counts.

Add incident links and related test cases to traceability records if needed.

### 7.2. Clarifying revocation effectiveness

**SR-REV-01 v1.1:** No later than 60 seconds from when revoking Reader permission on a project is confirmed successful by the permission management source, new delivery requests by that principal for that project's data must be denied unless permission is validly re-granted.

The 60-second threshold is a lesson assumption, not a default NIST threshold. Business owners, data owners, and risk managers must weigh transition-window exposure before confirming.

Specification must state:

- Authoritative source confirming permission changes.
- Start milestone and in-scope delivery request types.
- Relevant nodes, caches, and download paths.
- How time skew is managed.
- Behavior for data transfers already underway.
- How permission re-grants are handled to avoid applying stale revocation states.
- Failure conditions and observability methods.

Do not substitute mean duration for maximum limit when the requirement is at most 60 seconds.

### 7.3. Checking permissions before delivery

**SR-EXP-DELIVERY-02 v1.0:** Before every new export delivery request, the system must determine the recipient's effective read permission for resources inside the file per SR-REV-01. If any resource lies outside permission, the system must deny delivery of the entire file and issue no valid download link for that request.

The example chooses a whole-file denial policy; real systems may pick different structures if properly specified and confirmed.

Scope covers:

- Output download APIs.
- Download paths issued prior to permission changes.
- Exports generated before or after revocation time.
- Data serving points under the export function's contract.

An unexpired URL must not excuse bypassing this obligation within scope. If current architecture cannot meet it, change design or handle requirement decisions under proper authority.

This is a protective-outcome obligation, not mandating a specific technology.

### 7.4. Adding decision observability

**SR-EXP-AUDIT-03 v1.0:** Task creation events and delivery decisions must allow linking requester, tenant, project or resource manifest, task ID, timestamp, outcome, and applied policy version.

At the same time, schemas must exclude forbidden data classes such as tokens, session cookies, and record contents from standard audit fields.

Requirements must clarify who may read logs, retention per applicable sources, and outage handling. Do not jump from one incident to "log every request body forever."

### 7.5. Distinguishing confirmed changes from preventive proposals

The team notices restoring old permission data could resurface the issue. If the incident provided no evidence of that scenario yet, record it as a candidate needing analysis:

**Candidate SR-RESTORE-04:** Before reopening delivery functions post-recovery, permission states must be reconciled against authoritative sources within defined scope.

Continue clarifying feasibility, dependencies, and RTO/RPO impact. Never present it as a confirmed cause of the incident.

## 8. Linking changes to design and evaluation criteria

### 8.1. Traceability matrix

| Evidence or lesson | Gap | Requirement decision | Evidence to produce |
| --- | --- | --- | --- |
| F-01 | Intake check remains needed | Keep SR-EXP-CREATE-01 | Authorized and unauthorized cases at creation |
| F-02, F-04 | Revocation lacked clear bound in export flow | Clarify SR-REV-01 | Timing and before/after permission checks |
| F-03 to F-05 | Used stale context at delivery | Add SR-EXP-DELIVERY-02 | Permission change cases while queued, running, and file exists |
| Hard to correlate events during investigation | Missing needed observability info | Add or clarify SR-EXP-AUDIT-03 | Event reconciliation, schema, and log permissions |
| Post-incident architecture analysis | Recovery could reintroduce old permissions | Create candidate SR-RESTORE-04 | Analysis and drill if requirement confirmed |

The matrix must retain rationale, not just link ticket numbers to requirement IDs.

### 8.2. Architectural impacts

Areas potentially needing changes:

- Permission source and state distribution mechanisms.
- Pre-delivery decision points.
- Permission caches and staleness bounds.
- Contents stored inside queue messages.
- File access paths and download links.
- Resource manifests to assess permissions for bundled files.
- Audits and timing observability.
- Recovery and permission synchronization procedures.

Solutions cannot be chosen solely from bug names. For instance, shortening URL lifetimes reduces some exposure yet may fail revocation limits and all download paths in the requirement.

Designs must prove how requirements are met across supported cases, including dependency failures and insufficient state to determine permissions.

### 8.3. Verification criteria for the example

| Scenario | Expected outcome |
| --- | --- |
| U holds permission throughout | Creates and receives export within scope |
| U lacks permission at creation | No unauthorized export task created |
| Permission revoked while task queued | Delivery request after limit denied |
| Permission revoked while task running | Previously captured permissions do not bypass delivery obligation |
| File created before revocation | Download path still enforces active permission limits |
| URL issued before revocation | Does not become bypass around SR-EXP-DELIVERY-02 |
| File contains resource lacking permission | Denied in full per example policy |
| U retains permission on other projects | Not locked out beyond change scope |
| Permission validly re-granted | Applies new state accurately per policy |
| Permission undetermined or source fails | Never defaults to allow; concrete behavior per contract |
| Audit generated | Links decision sufficiently, contains no forbidden data |

Each case needs fixtures, valid identities, existing resources, and clear observation points. A token error or route error does not count as evidence of proper permission denial.

## 9. Prioritizing and managing temporary measures

### 9.1. Do not rank solely by incident visibility

Consider:

- Impact on assets and user groups.
- Whether harm path remains open or is restricted.
- Shared scope of the component.
- Recurrence likelihood and exploitation conditions.
- Reliability of analysis.
- Obligations confirmed applicable.
- Time and dependencies to build durable protection.

A minor bug in a shared component may need broad handling. A major post-incident proposal might also need narrowing if it fails to address the true cause.

### 9.2. Maintaining temporary measures with clear accountability

For example, the organization holds project P's export function. Records need:

- Active measure and scope.
- Residual risk.
- Person accountable for maintaining it.
- Reopening conditions and authority.
- Review deadline.
- Long-term change replacing it.

Never automatically lift measures solely because requirements were approved or code merged. Evidence is needed that target mechanisms took effect per reopening criteria.

[NIST SSDF 1.1, RV.2.2](https://nvlpubs.nist.gov/nistpubs/SpecialPublications/NIST.SP.800-218.pdf) covers planning risk responses and temporary measures when long-term fixes are unavailable. In requirements management, preserve links among temporary decisions, active obligations, and change completion.

### 9.3. Risk acceptance is not a passing test result

If deciding to deploy with limits or exceptions, preserve original findings and evidence statuses. Record authorized party, scope, conditions, and expiration separately.

A signature does not make the system meet a limit it failed. It documents a decision on how risk is handled under permitted mechanisms.

## 10. Controlling versions and entering the baseline

Each change needs:

- Requirement and before/after versions.
- Rationale and incident reference.
- Evidence sources.
- Changed content and unchanged parts.
- Effective scope.
- Impact on design, data, vendors, and operations.
- Verification criteria.
- Confirmer and decision.
- Planned or actual deployment version.

Do not edit old content in ways destroying the ability to know what the system had to satisfy when the incident happened.

### Illustrative change record

~~~text
Change: CR-REQ-EXPORT-07
Source: Incident regarding export delivery after permission revocation

Decisions:
- Keep SR-EXP-CREATE-01 v1.0.
- Clarify SR-REV-01 at v1.1.
- Add SR-EXP-DELIVERY-02 v1.0.
- Add or clarify audit per SR-EXP-AUDIT-03.
- Analyze candidate SR-RESTORE-04 further.

Scope:
Product export creation and delivery paths,
including pre-issued download paths supported by this function.

Basis:
Facts F-01 through F-05 and related impact analysis.

Deployment conditions:
Design satisfying effective permissions, revocation limits,
URL scope, and failure policy confirmed.

Completion:
Evaluation evidence exists for the corresponding deployment
plus updated docs, ops, and traceability.

Owners:
Requirement owner, system owner, implementation team, and evaluator
per organizational assignment.
~~~

The template must be filled with identifiers, concrete scope, timestamps, and confirmation references before coordinating real work.

## 11. Implementing, testing, and confirming changes

### 11.1. Proving the exact bug was handled

For the example, reproduce the core condition: valid permission at creation, revoked prior to delivery, then user tries receiving output.

Verification cases must observe actual data or download capability. Checking only that a worker called a new function does not prove denial decisions were enforced.

Where appropriate in controlled test environments, verify the test detects faulty behavior before the fix and passes after the fix. Failure or pass must occur because of the examined security property, not broken fixtures.

### 11.2. Expanding by root cause

Add checks for paths sharing the same mechanism:

- Synchronous and asynchronous exports.
- Pre-existing files and newly generated files.
- Supported session or token types.
- Permission caches and multiple processing nodes.
- Multi-resource exports.
- Versions and environments serving relevant scope.
- Direct download paths or external integrations supported by the function.

Do not automatically conclude every product using queues shares the same bug. Analyze shared components to decide where assessment is needed.

### 11.3. Retaining regression tests

A resolved flaw needs suitable regression cases so later changes do not recreate the same harm path.

For example, case REG-EXPORT-REVOKE-01 links to SR-REV-01 and SR-EXP-DELIVERY-02, keeping clear:

- Initial identity and permissions.
- Resource and tenant.
- Task creation milestone.
- Confirmed revocation milestone.
- Delivery request milestone.
- Expected outcome.
- Data or links that must not be returned.

Do not reuse incident secrets or customer data as fixtures unnecessarily. Use sample data carrying the same relationships and states.

### 11.4. Evaluating timing and audit requirements

For the 60-second limit, measure from the exact milestone and know when delivery requests start. Check old tokens or sessions to avoid missing state issued pre-revocation.

For audits, reconcile creation, revocation, and delivery decisions via suitable correlation IDs. Test success, denied, and error branches; do not check only one sample log line.

Do not add arbitrary long sleeps and treat them as proof of meeting maximum thresholds. Component layers can use controllable clocks; integration layers must still assess real affecting mechanisms.

### 11.5. Verifying deployed builds and configurations

Evidence must tie to specific software builds, policies, configs, and environments. If a change is not yet enabled for a tenant or version, do not report full scope handled.

Rollouts can proceed in parts, yet unmet parts still require corresponding decisions and measures. Rollbacks must also consider risking restoration of confirmed faulty mechanisms.

## 12. Responsibilities and coordination

| Role | Responsibility in updating requirements |
| --- | --- |
| Incident coordinator | Maintain links to evidence, scope, and response decisions |
| Business owner | Confirm permitted behaviors and impact of new limits |
| Data owner | Confirm data scope and harm to prevent |
| Requirement owner | Manage statements, versions, and change sources |
| Security team | Analyze risks, assumptions, and protection gaps |
| Architecture and development | Assess feasibility, dependencies, and implementation methods |
| QA or evaluator | Build criteria, test cases, and evidence |
| Operations | Update runbooks, alerts, configs, and deployment verification |
| Applicable obligations lead | Clarify policy, contract, or related obligation requirements |
| Vendor | Provide technical capabilities and evidence within their responsibility |
| Authorized decision maker | Confirm changes, scope, and appropriate risk decisions |

One person may hold multiple roles. Even so, it must be clear who decides content, who implements, and who verifies, rather than assigning everything to a generic "security" group.

### 12.1. Communicating the right level of information

Implementers need requirements and verification criteria. Operations needs new states, alerts, and reopening conditions. Decision makers need risks, evidence, and limits.

Detailed descriptions of exploit paths, data, or secrets must be restricted by need. Requirements docs can point to protected investigative artifacts instead of copying every detail.

### 12.2. Do not confuse improvements with notification obligations

An incident may carry separate notification, retention, or coordination obligations. Updating requirements does not replace those activities.

If requirements around notifications or data handling need changes, responsible roles must confirm sources, scope, and applicability conditions. Never grab a familiar deadline and treat it as mandatory for every product.

### 12.3. Synchronizing operational plans

[NIST SP 800-61 Rev. 3, ID.IM-04](https://nvlpubs.nist.gov/nistpubs/SpecialPublications/NIST.SP.800-61r3.pdf) addresses maintaining and improving related plans alongside coordination with business continuity operations.

When new requirements alter permissions, revocation limits, or delivery paths, review:

- Incident handling and containment guides.
- User support documentation.
- Permission-change procedures.
- Recovery criteria.
- Vendor commitments or dependencies.
- Observability tools and drill methods.

Do not let new requirements sit accurate in docs while on-call teams still follow old runbooks.

## 13. Criteria for closing an improvement item

A requirement update work item should not close solely with "met," "wrote doc," or "merged."

Depending on scope, closure conditions may include:

1. Conclusions and evidence sources suffice to explain the change.
2. Requirement has confirmed phrasing, scope, and version.
3. Design and responsibilities are updated.
4. Mechanisms are deployed across committed scope.
5. Related verification and regression cases pass.
6. Blocked or unrun cases are handled transparently.
7. Operational configs and observability are verified.
8. Runbooks, training, or vendor coordination are updated when needed.
9. Residual risks and exception decisions are recorded separately.
10. Accountable owners accept results per defined criteria.

Parts of work, like completing specifications, can close prior to finishing rollout. Yet status names and reports must accurately reflect what was done.

### Checking effectiveness post-deployment

An appropriate observation period helps determine:

- Are delivery requests denied post-revocation as designed?
- Are authorized users unintentionally blocked?
- Do enforcement points exceed latency limits?
- Are audits sufficient for investigation and free of forbidden data?
- Do any download paths or versions bypass the new mechanism?

Having no similar incidents for a while does not by itself prove changes worked. The system may simply not have encountered that condition yet or detection remains limited. Read observations alongside test evidence.

## 14. Tracking improvement portfolios across multiple incidents

### 14.1. Finding recurring patterns

Across multiple incidents, patterns may emerge:

- Requirements cover only direct requests, omitting background tasks.
- Time when permissions take effect goes unspecified.
- Products uniformly overlook pre-issued download paths.
- Audits lack links between decisions and data.
- Recovery workflows use stale configs or permission data.
- Tests include only success flows.

If the same pattern appears across many places, shared specification guides, shared components, or design criteria may need updates. Do not merely spawn tickets with the same root cause without changing prevention methods.

[NIST SSDF 1.1, RV.3.2 to RV.3.4](https://nvlpubs.nist.gov/nistpubs/SpecialPublications/NIST.SP.800-218.pdf) links root-cause pattern analysis to finding similar weaknesses and updating the SDLC.

### 14.2. Meaningful metrics

Track:

- Improvement items with sources, owners, and closure criteria.
- Overdue items or unaddressed risks.
- Time from gap identification to evidence-backed deployment.
- Percentage of deployment scope verified.
- Resolved bugs recurring.
- Candidate requirements still lacking decision info.
- Unintended side effects after enabling new mechanisms.

Number of added requirements is not a direct measure of security posture. Ticket closure speed also lacks meaning without compliance evidence.

### 14.3. Do not blindly apply one lesson to every system

A requirement template can enter shared libraries, yet each project must still define suitable scope, data, principals, and thresholds.

For example, a policy denying the whole export when permission on one resource is lost may fit this product; another product may regenerate exports from remaining permitted resources. Both need clear specs and risk confirmation, never mechanical copy-pasting.

## 15. Common mistakes

| Error | Consequence | Improvement |
| --- | --- | --- |
| Every incident leads to adding requirements | Bloated specs, fails to fix real cause | Separate missing requirements, implementation bugs, and evaluation gaps |
| Writing "strengthen security" | Unclear what to implement or verify | State principal, scope, conditions, and outcome |
| Treating hypotheses as facts | Misdirected investment or missed real cause | Record certainty level and verifier |
| Fixing only the first repro path | Same bug remains in other flows or products | Analyze root cause and shared dependencies |
| Picking technology before defining obligations | Solution may fail to block harm path | Define protection outcomes first |
| Fixing ungrounded deadlines | Unfeasible requirements or unintended exposure | Confirm thresholds with impact and measurement |
| Requiring logging all data for investigation | Creates added data risk and cost | Specify events, fields, permissions, and retention |
| Editing old baselines | Loses ability to explain incidents by point in time | Preserve history and version effectivity |
| Closing work on merge | Real configuration compliance unproven | Bind closure criteria to deployment and evidence |
| Deleting failed cases or flipping expectations to green | Hides persisting gaps | Reconcile requirements and decisions under proper authority |
| Lifting containment because new docs exist | Harm path may remain open | Lift per technical criteria and recovery decisions |
| Applying new policy to all products unanalyzed | Causes disruption or wrong scope | Assess reusability in context |

## 16. Readiness criteria for post-incident requirement changes

This checks feedback-loop completeness, not a conclusion that the system eliminated all risks.

- [ ] Incident ID and protected evidence sources exist.
- [ ] Observations, inferences, hypotheses, and unknowns are distinguished.
- [ ] Active requirements and configs at the time are accurately identified.
- [ ] Root cause and contributing-factor analysis exists.
- [ ] New requirements, revised requirements, and implementation bugs are classified accurately.
- [ ] Links to assets, risks, and protection objectives are maintained.
- [ ] Scope covers key processing paths and points in time.
- [ ] Thresholds have grounds, confirmers, and measurement methods.
- [ ] Authentication, authorization, data, logging, and recovery are reviewed per impact.
- [ ] Solutions are not chosen merely for familiarity or prominence.
- [ ] Impact analysis covers architecture, data, and vendors.
- [ ] New versions, history, and baseline scope exist.
- [ ] Work items have owners, priorities, and closure criteria.
- [ ] Temporary measures and residual risks are managed separately.
- [ ] Verification includes positive, negative, and relevant reproduction cases.
- [ ] Suitable regression tests exist for resolved flaws.
- [ ] Evidence binds to exact deployed builds and configs.
- [ ] Runbooks and operational responsibilities are synchronized.
- [ ] Blocked, unrun, or unconfirmed items are not treated as complete.
- [ ] Effectiveness tracking and re-opening triggers exist when assumptions change.

## 17. References

- [NIST SP 800-61 Rev. 3 — official publication page](https://csrc.nist.gov/pubs/sp/800/61/r3/final): incident response tied to risk management per CSF 2.0.
- [NIST SP 800-61 Rev. 3 — full text](https://nvlpubs.nist.gov/nistpubs/SpecialPublications/NIST.SP.800-61r3.pdf): ID.IM-03 on improvement from operations, response, and recovery; ID.IM-04 on maintaining plans; RC.RP-06 on post-recovery reporting.
- [NIST SP 800-218 — SSDF Version 1.1](https://nvlpubs.nist.gov/nistpubs/SpecialPublications/NIST.SP.800-218.pdf): RV.2.2 on risk response and RV.3 on root causes, similar weaknesses, and SDLC improvement.
