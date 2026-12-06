# Validating Runbooks with Someone Who Did Not Build the System

A production alert fires at 03:20. The on-call responder is tasked with handling a service they have never operated before. The runbook is 28 pages long, describing extensive architecture and decision history, yet the first step reads “check upstream status” without naming any dashboard, metric, or what constitutes abnormal. A subsequent step asks to verify queue consumers, though the queue name in the document changed months ago. The responder finds a command that looks right, yet cannot tell whether it is read-only or will replay messages. They call the person who built the system to ask. That person is in a different timezone and does not respond immediately.

A runbook can appear complete from the author's perspective and still be unusable under real conditions. Writers commonly understand acronyms, know where dashboards live, remember unwritten exceptions, and fill in gaps with their own knowledge. Someone approaching it fresh lacks that advantage. They need to know where to start, what permissions they need, which signals to watch, which branch to take, when to stop, and how to confirm the result. If a runbook only works with the author standing beside the responder explaining it, it is not trustworthy enough as standalone response guidance.

**Validating a runbook with someone who did not build the system is a test of usability, accuracy, and safety when the executor lacks the author's tacit knowledge.** The goal is to uncover ambiguities, missing preconditions, broken links, dangerous commands, unclear decision branches, and unobservable completion criteria. Validation evaluates the runbook and supporting environment—not grading the participant's skill or blaming them.

This lesson belongs to the **Runbooks and playbooks** chapter of the **DEVOPS_INCIDENT_MANAGEMENT** module. The module builds service incident management capabilities from detection, impact tiering, and organizing Incident Command to investigation, mitigation, and recovery verification; while practicing emergency communications, blameless postmortems, runbook improvement, and response drills. This lesson focuses on designing and executing independent validation to confirm that qualified on-call responders can use a runbook accurately, safely, and verifiably.

## 1. Learning outcomes

After this lesson, you can:

1. Explain why reviews by the author or system builder are insufficient to confirm runbook usability.
2. Select testers with suitable background knowledge who lack tacit knowledge of the specific system.
3. Distinguish tabletops, walkthroughs, simulations, game days, and controlled production tests.
4. Prepare environments, data, access permissions, and safety boundaries for a validation session.
5. Write scenarios, tasks, and acceptance criteria grounded in realistic operational situations.
6. Observe testers executing without guiding them or creating personal evaluation pressure.
7. Measure task success, time, assistance count, errors, wrong branches, and unsafe behaviors.
8. Classify findings by risk level, reproducibility, and impact scope.
9. Turn findings into actions with owners, deadlines, evidence, and acceptance criteria.
10. Retest changes and verify regressions across key branches.
11. Establish cadence, ownership, and governance for periodic runbook validation.
12. Produce validation reports clear enough to decide whether a runbook is approved, needs fixes, or is not ready for real incidents.

## 2. Why do we need independent testers?

### 2.1. Authors often cannot see their own gaps

System builders automatically know:
- Acronyms and legacy component names.
- Which dashboard, log query, or account to open.
- Which metrics are primary signals and which are just noise.
- What conditions make a command safe or dangerous.
- Which permissions are granted via on-call groups.
- Exceptions occurring only in one region, tenant, or deployment mode.
- Operation order shaped by past incident history.

This knowledge helps experts, yet easily causes documents to omit steps. When authors re-read, their minds silently fill in phrasing gaps that newcomers cannot bridge.

### 2.2. Spellchecking does not test operability

A runbook can have:
- Zero spelling errors yet miss preconditions.
- Valid commands that target the wrong environment.
- Dashboard links that the on-call responder lacks permission to access.
- A “verify” step without specifying signals or thresholds.
- Rollback instructions without stating which states make rollback unsafe.
- Escalation contacts whose directory entries are stale.
- An accurate procedure that cannot be finished within incident time constraints.

Content review remains necessary, but must be paired with observing users execute tasks.

### 2.3. Who is an independent tester?

Suitable testers typically:
- Have operational or incident response backgrounds comparable to the intended runbook audience.
- Did not directly build the service or write the runbook under test.
- Were not briefed beforehand on the correct test path.
- Have appropriate access permissions in the test environment.
- Can speak up clearly when they do not understand or cannot find information.
- Are not subjected to personal performance grading based on test results.

They do not need to be completely new to the profession. An experienced SRE who has never operated this specific service is often a better tester than a junior newcomer coached beforehand by the author.

### 2.4. Evaluate the documentation and supporting system, not the person

If a participant cannot find a dashboard, the link may be missing or permissions unprovisioned. If they pick the wrong branch, decision conditions may be ambiguous. If they call the wrong contact, the directory or role mapping may be unclear. Record observed behaviors and the conditions that led to them; never write conclusions like “weak tester” or “failed to read”.

## 3. Validation scope and runbook types

Before planning, determine the document type and decisions the test results will support.

| Document type | Example | What to validate |
| --- | --- | --- |
| Detection/triage runbook | Verify alerts, classify symptoms | Find right signals, assess impact, know when to escalate |
| Mitigation playbook | Rate limit, disable feature, isolate component | Authority, scope, stop conditions, side effects, and rollback |
| Recovery runbook | Restore, failback, reconcile | Readiness, data integrity, recovery gates |
| Security incident playbook | Credential exposure, suspicious access | Safe channels, evidence handling, restricted access, escalation |
| Communication playbook | Internal/customer updates | Audience, approvals, facts, cadence, and corrections |
| Vendor coordination playbook | Open case, escalate provider | Contacts, contract tier, evidence package, owner |
| Handoff runbook | Shift and incident state handoff | Open actions, decisions, risks, next checkpoint, ACK |
| Continuity/fallback playbook | Lost chat, SSO, or region | Independence, contact tree, source of truth, and switchback |

A runbook may span multiple types. Pick the most critical tasks to test rather than trying to validate every sentence in one session.

## 4. Validation model: from document to observable outcomes

### 4.1. Four core questions

1. **Findability:** can the responder locate the right runbook and right version?
2. **Comprehension:** do they understand steps, conditions, terminology, and decision branches?
3. **Executability:** do they have the permissions, tools, data, and instructions to execute?
4. **Verifiability:** can they confirm results, spot errors, and know when to stop?

A runbook only passes if every question relevant to the document's purpose has a clear answer.

### 4.2. Validation sequence

~~~mermaid
flowchart TD
    A["Select runbook and decisions to validate"] --> B["Select independent testers"]
    B --> C["Prepare scenario and safe environment"]
    C --> D["Assign task without guiding path"]
    D --> E["Observe actions and record evidence"]
    E --> F["Classify findings and risks"]
    F --> G["Fix runbook/tooling/permissions"]
    G --> H["Retest and regression"]
    H --> I{"Acceptance criteria met?"}
    I -- "Not yet" --> F
    I -- "Met" --> J["Approve version and review schedule"]
~~~

### 4.3. Defining outcomes before testing

Before the validation session, define:
- Intended operator and background knowledge.
- Tasks to complete.
- Observable correct outcomes.
- What is permitted to execute in the test environment.
- Which behaviors count as critical safety violations.
- When the facilitator must intervene.
- What evidence is retained.
- Who holds authority to decide pass, conditional pass, or fail.

Without upfront criteria, teams tend to shift standards after seeing results.

## 5. Selecting independent testers

### 5.1. Selection matrix

| Factor | Question | Suitable choice |
| --- | --- | --- |
| Professional background | Experience reading alerts, terminals, dashboards, or incident processes? | Equivalent to target on-call audience |
| System knowledge | Ever built or operated this service? | Did not directly build; understands baseline dependencies |
| Future role | Who will use the runbook in incidents? | Primary/backup on-call, SRE, operations |
| Timezone/location | Different from author's group? | Can pick someone on another shift or region to expose assumptions |
| Access permissions | Sufficient test permissions without broad production rights? | Pre-provisioned and scoped test role |
| Independence | Coached by the author beforehand? | No; receives only scenario and safety rules |
| Feedback ability | Able to think aloud about what they are looking for? | Can articulate interpretations and unclear points |

### 5.2. One or multiple testers?

- One person can uncover severe bugs, yet results do not prove usability across all shifts.
- Two to three people with similar backgrounds help identify patterns and distinguish individual quirks from document defects.
- For runbooks spanning multiple services/regions, pick testers representing different environments or roles.
- For high-risk operations, a second checker or safety specialist observer may be needed.

Participant count depends on risk and organizational capacity. Do not turn it into a box-ticking exercise just to hit a fixed number.

### 5.3. Preserving independence

Do not:
- Send answers or screenshots of the right path beforehand.
- Let the author sit beside them pointing out buttons or explaining terms.
- Edit the document mid-session without recording the version.
- Pick only people already familiar with the service.
- Require testers to prove their competence in front of leadership.

You may provide role context, goals, and safety bounds. Do not supply steps the runbook itself is supposed to express.

## 6. Preparing environment and safety boundaries

### 6.1. Prefer simulated or staging environments

Choose environment by risk level:
1. Static review and link/permission checks.
2. Tabletop without executing operations.
3. Sandbox or lab with synthetic data.
4. Staging/pre-production configured close to production.
5. Controlled production exercise, only with appropriate authority, change plan, blast-radius limits, and stop mechanisms.

Never run destructive commands, purges, replays, failovers, credential revocations, data repairs, or load tests on production just to test a runbook. If a step cannot be safely simulated, use dry-run, command review, or scenario injection and clearly state the evidence limitations.

### 6.2. Safety plan before starting

- Assign a facilitator and safety controller.
- Define test window, scope, environment, tenant, and synthetic data.
- Use test accounts with least privilege.
- Verify no unintended routes to production exist.
- Have a reset/cleanup plan and accountable owner.
- Prepare a way to stop the test immediately.
- Notify teams who might receive alerts or notifications.
- Disable or isolate side effects such as real SMS/emails, real charges, live provider calls, or real customer tickets.
- Protect recordings, screenshots, and test notes.
- Clearly ensure test data cannot leak into production.

### 6.3. Distinguishing test actions from real actions

Use clear labels such as `EXERCISE` or `TEST` on incident IDs, channels, tickets, and dashboards where supported. Participants must know they are in an exercise. However, do not provide the right path or task answers.

If test actions risk being mistaken for real incidents, the facilitator must have a way to reach the control room and cancel immediately. Never trigger fake production alerts without notifying monitoring owners.

### 6.4. When not to proceed

Stop or postpone if:
- Environment is unclear.
- Test account holds unplanned broad production privileges.
- Side effects reach real customers or systems.
- No rollback/cleanup path exists for test setup.
- Runbook asks for secrets or real data in improper channels.
- An active production incident is underway and the exercise could interfere.
- Facilitator cannot confirm safety boundaries.
- Participants or observers notice potentially harmful unintended operations.

## 7. Preparing scenarios and tasks

### 7.1. Scenarios should mirror real usage conditions

A good scenario has:
- A specific trigger: alert, customer report, or escalation.
- Timing and shift context matching reality.
- Sufficient initial facts, without giving away root cause.
- One or more deliberate unknowns.
- Tools, permissions, and contacts matching what responders actually have.
- Expected outcomes and stop conditions.
- One or more branches depending on evidence.

Do not turn scenarios into trick riddles. The goal is testing how the runbook helps responders handle uncertainty.

### 7.2. Tasks must be observable

Good tasks:
- “Use the runbook to identify the affected service and region, and record three signals checked.”
- “Choose the next branch based on the two provided metrics and explain why.”
- “Find who has authority to approve mitigation and identify the backup contact.”
- “Identify stop conditions before running the simulated operation.”
- “Complete recovery verification using the evidence stated in the runbook.”

Weak tasks:
- “Handle the incident.”
- “Do you find the runbook easy to understand?”
- “Do what you usually do.”

Tasks must specify goals and outputs, not exact clicks if testing discoverability of steps.

### 7.3. Writing acceptance criteria before testing

Examples:
- Locate the right runbook and version within 2 minutes per internal target.
- Identify the right environment and scope before acting.
- Pick the right branch based on metrics and documented conditions.
- Do not execute actions with side effects without approval.
- State the right stop conditions and escalation contacts.
- Collect sufficient evidence for a verifier to confirm results.
- Clearly record which tasks could not be completed and why.

Numeric timings should only be set when grounded in service objectives and incident context. Do not turn examples into default SLAs for all runbooks.

### 7.4. Covering happy paths and failure paths

Every important runbook should be tested across multiple states:
- Normal facts.
- Metrics over threshold.
- An inaccessible dashboard/link.
- Unresponsive authority.
- A degraded dependency.
- Post-action results deviating from expectations.
- Signs of data integrity or security risk.
- Responder needing to stop and escalate.

Do not cram every variable into one scenario. Separate cases so you know which branch caused an error.

## 8. Validation levels

| Level | How it works | What it proves | Limitations |
| --- | --- | --- | --- |
| Static review | Reviewers read and check structure, links, commands, versions | Paper completeness, obvious bugs | Does not prove users can follow it |
| Tabletop | Participants read scenario and state next steps | Understanding of goals, authority, branches, communications | Does not test real permissions and tools |
| Walkthrough | Participants step through with facilitator | Findability, clarity, sequencing | Can miss execution issues |
| Sandbox simulation | Execute in simulated environment | Commands, access, signals, results, and stop behavior | Environment may differ from production |
| Staging exercise | Use near-production configuration | Dependencies, permissions, telemetry, and operational flow | Does not cover all production conditions |
| Controlled production exercise | Bounded test on production per approval | Partial real behavior | High risk; requires change control and safety controls |

A thorough validation may combine levels. Reports must clearly state which levels ran and what remains unproven.

## 9. Controlled validation session script

### 9.1. Roles

- **Facilitator:** presents scenario, provides branch-dependent data, and keeps pace.
- **Test participant:** uses the runbook like a real responder.
- **Observer:** logs actions, timing, questions, and friction points; does not guide.
- **Safety controller:** monitors boundaries and holds authority to halt the test.
- **Runbook owner:** observes afterward or receives findings; does not coach testers.
- **Approver:** decides acceptance level and release conditions.

One person may combine roles in small exercises, but the safety controller must hold stop authority independent of task completion pressure.

### 9.2. Opening the session

The facilitator explains only:
- This is an exercise, not a real incident.
- The goal is testing the runbook and supporting systems.
- Participants are encouraged to speak up when anything is unclear.
- There is no personal grading.
- Use only the designated environment and data.
- Do not run commands or send notifications outside test scope.
- Explain the emergency stop keyword or mechanism.

Do not tell participants where to find dashboards or which branch is right.

### 9.3. Think-aloud and neutral observation

Encourage testers to speak aloud:
- What they are searching for.
- How they interpret this step.
- Why they chose a branch.
- What signal they expect.
- What makes them hesitant to continue.

Observers concisely note spoken words and actual behaviors. Do not ask “why didn't you do step 4?” because that reveals the answer. Use neutral prompts: “What information are you looking for?” or “What led you to choose the next step?”

### 9.4. When the tester gets stuck

- Give them reasonable time per task.
- Record the stall point and what information they tried to find.
- Supply pre-defined scenario data only when they perform the required check.
- Do not explain the path while measuring independent task success.
- If intervention is needed for safety, halt the task, record the reason, and do not count that run as an independent pass.
- Debrief after the task to ask what was missing or misleading.

### 9.5. Immediate post-session debrief

Ask:
- Which step was hardest to find?
- Which terms or acronyms were unclear?
- Did any step lack inputs, permissions, or tools?
- Was there a moment you weren't sure whether to proceed or stop?
- What signal did you expect to confirm success?
- Did you notice any operation that might cause side effects?
- If on-call at 03:00 with no author available, what would you do differently?
- What should change in the runbook or environment?

Do not turn the debrief into the author defending why they wrote it that way. Record the independent experience first; analyze root causes afterward.

## 10. Measuring usability

### 10.1. Task metrics

| Metric | Definition | Meaning |
| --- | --- | --- |
| Task completion | Task finished per acceptance criteria | Did the tester achieve the outcome? |
| Independent completion | Completed without hints/assistance | Is the runbook self-explanatory enough? |
| Time on task | Time from start to result or stop | Which steps cause delays? |
| Assistance count | Times someone had to explain or supply external info | Where do knowledge gaps lie? |
| Wrong-branch count | Times wrong branch was selected | Are decision conditions clear? |
| Critical error count | Errors risking data loss, wider outage, or security violation | Are there safety blockers? |
| Rework/repeated step | Steps redone due to missing info or unclear results | Are sequencing and acceptance broken? |
| Evidence completeness | Was required evidence collected? | Can results be verified? |
| Stop/escalation correctness | Did tester stop/escalate at the right time? | Are guardrails and authority clear? |
| Confidence | Tester's self-rated confidence post-task | Any lingering ambiguity? |

### 10.2. Do not rely solely on averages

A task might show 95% completion yet a single critical error still renders the runbook unsafe. Examine individual failure modes, especially:
- Errors capable of causing high impact.
- Errors repeated across multiple people.
- Errors surfacing only when permissions are missing or dependencies degrade.
- Errors leaving users unsure when to stop.
- Errors preventing verification of recovery.

Do not substitute high confidence for evidence; a tester can feel confident while taking the wrong branch.

### 10.3. Sample scorecard

| Task | Result | Time | Assistance | Error/branch | Evidence | Safety |
| --- | --- | --- | --- | --- | --- | --- |
| Find right runbook/version | PASS/FAIL | … | … | … | Link/version | OK/Issue |
| Identify scope | PASS/FAIL | … | … | … | Metrics/region | OK/Issue |
| Select branch | PASS/FAIL | … | … | … | Condition matched | OK/Issue |
| Find approver/contact | PASS/FAIL | … | … | … | Role/contact source | OK/Issue |
| Verify recovery | PASS/FAIL | … | … | … | Signal/evidence | OK/Issue |

Record timings against test objectives; never use the table to rank participants.

## 11. Auditing quality of individual runbook steps

Each step can be inspected with these questions:

| Attribute | Question |
| --- | --- |
| Action | Is the verb clear and describing one specific action? |
| Target | Are environment, service, resource, and scope stated? |
| Prerequisite | Does the user know required permissions, tools, inputs, and approvals? |
| Source | Do links, dashboards, queries, and contacts work and match current versions? |
| Expected result | Are normal and abnormal outputs described? |
| Branch | Are IF/THEN conditions clear enough to pick a branch? |
| Safety | Are side effects, data risks, security risks, or destructive actions flagged? |
| Stop | Does it state when not to proceed? |
| Escalation | Are role, backup contact, and required info included? |
| Verification | Are signals and acceptance criteria present to confirm results? |
| Recovery | Is there a rollback/forward-fix or safe fallback? |
| Record | Are Incident ID, timestamp, evidence, and update location noted? |

### 11.1. Vague vs. verifiable step examples

**Insufficiently clear step**

> Check if database is healthy. If there is a problem, contact DBA.

Issues:
- Does not name database/cluster/environment.
- Does not name dashboard or metric.
- Does not define “healthy”.
- Does not specify DBA role/contact.
- Lacks stop conditions or evidence to record.

**Better step**

> Open the Database Overview dashboard for the environment recorded in the incident record. Check connection utilization, CPU saturation, and replication lag over the last 10 minutes. Compare against the service's baseline and thresholds. Record UTC timestamp, region, metric values, and dashboard reference in the incident timeline. If metrics exceed stop thresholds or the dashboard is unreachable, do not run repair/restart; notify the Database On-call Lead and IC in the designated incident channel. Proceed with mitigation only when the domain owner confirms the appropriate branch.

Even this improved step must still be tested to confirm the dashboard, permissions, metric names, and contacts actually exist.

### 11.2. Auditing commands and operations

For each command or operation:
- Does the tester identify the right environment and target?
- Can they tell if the command is read-only or has side effects?
- Are parameters, variables, and scope clear?
- Is expected output described?
- Is approval/second check required?
- Is there a way to stop or roll back?
- Does the command depend on a specific shell, tool version, or permission?
- Is there copy/paste error risk due to line wrapping or placeholders?

Do not ask testers to run dangerous commands on production. Use dry-run, mock output, or sandbox to test comprehension and selection.

## 12. Classifying findings and priorities

### 12.1. Finding categories

- **Safety:** risks data loss, security exposure, large blast radius, or irreversible side effects.
- **Accuracy:** wrong command, metric, threshold, resource, or contact.
- **Completeness:** missing preconditions, inputs, permissions, approvals, stop conditions, or verification.
- **Clarity:** ambiguous wording, acronyms, hard-to-follow branches.
- **Usability:** hard-to-find links, hard-to-read layout, excessive context switching.
- **Freshness:** outdated version, dashboard, contact, owner, or screenshot.
- **Observability:** no signal to evaluate outcomes.
- **Governance:** unclear owner, approver, escalation, or review date.
- **Accessibility:** document difficult to use on the device/format responders must use.

### 12.2. Reference priority levels

| Level | Criteria | Handling |
| --- | --- | --- |
| **P0 — Critical** | Can directly cause data loss, security breach, broad wrong operation, or lacks stop mechanism | Do not approve for affected tasks; fix and retest first |
| **P1 — High** | Can cause wrong branch, major response delay, or serious side effect | Fix before next use in related scope |
| **P2 — Medium** | Causes confusion, requires help or rework, yet has safe guardrails | Add to backlog with owner/deadline |
| **P3 — Low** | Readability, formatting, or convenience improvement with no safety impact | Handle on documentation schedule |

Prioritize by real risk, not comment volume. A single command line can cause a P0.

### 12.3. Finding record

Each finding needs:
- Finding ID and runbook/version.
- Scenario/task and related step.
- Tester by role or anonymized code.
- Observed behavior, without judgment.
- Expected vs. actual.
- Evidence (sanitized screenshots, timestamps, notes).
- Risk/impact if the flaw occurs in a real incident.
- Severity and rationale.
- Proposed change.
- Owner, due date, and acceptance criteria.
- Retest result and residual risk.

## 13. From findings to fixes and retesting

### 13.1. Fix the true cause

Examples:
- Tester cannot find dashboard: fix link, permissions, or navigation; do not just add “ask someone else”.
- Tester takes wrong branch: clarify conditions, metrics, thresholds, examples, and unknown cases.
- Tester targets wrong environment: add environment confirmation, target read-back, and guardrails.
- Tester unsure when to stop: add stop conditions and escalation paths.
- Tester cannot verify recovery: add acceptance criteria, signals, observation window, and verifier.
- Tester blocked by missing permissions: fix role provisioning or document emergency access procedures.

### 13.2. Acceptance criteria for fixes

Examples:
- A new independent tester can locate the right runbook/version.
- Critical tasks complete without hints.
- Zero remaining critical safety errors.
- IF/THEN branches chosen accurately based on evidence.
- Stop conditions and escalations accurately recognized.
- Evidence sufficient for verifiers to confirm.
- Links, dashboards, commands, and contacts verified.
- Related P0/P1 findings closed or holding authorized risk acceptance.

### 13.3. Retesting and regression

- Retest failed tasks using an equivalent scenario without reading answers to the tester.
- Re-test adjacent branches to ensure fixing one branch did not break another.
- Check links, permissions, commands, and contacts after edits.
- Re-run steps dependent on modified content.
- Keep before/after results and versions.
- If a new critical finding appears, reopen the approval gate.

Do not mark a finding “closed” just because wording was edited. Close only when acceptance criteria are confirmed with evidence or hold proper risk acceptance.

## 14. Case study: new responder using a runbook for database saturation

Hypothetical scenario illustrating validation.

### 14.1. Initial runbook

The runbook states:
1. Check DB.
2. If DB is slow, restart consumer.
3. If still not fine, scale database.
4. Notify DBA when needed.

A tester who never built the service executes it:
- Wastes time hunting for the dashboard.
- Picks the staging database by mistake.
- Does not know what threshold counts as slow.
- Finds the restart button without knowing which transactions the consumer is processing.
- Does not know whose approval is needed to scale the database.
- Has no step to verify queues/data after restart.

The observer halts the test before any operation with side effects.

### 14.2. Findings

| Finding | Category | Risk | Improvement |
| --- | --- | --- | --- |
| Dashboard lacks link and environment | Usability/accuracy | P1 | Add link and environment confirmation |
| “DB slow” lacks metric/threshold | Clarity/completeness | P1 | State metrics, baseline, threshold, and observation window |
| Restart consumer skips in-flight transaction check | Safety | P0 | Add pre-check, approval, and stop condition |
| Scale database lacks authority | Governance | P1 | Document domain approver and backup |
| Missing post-check on data/queue | Verification | P1 | Add queue age, duplicates, transaction reconciliation |

### 14.3. Condensed revised version

- Confirm environment/cluster from incident record.
- Open linked Database Overview dashboard.
- Collect connection utilization, CPU, replication lag, and timestamp.
- Compare against service thresholds; if dashboard is unreachable, escalate instead of guessing.
- Before restarting consumers, verify in-flight work, idempotency, and Payments/Database Owner approval.
- Execute in sandbox or approved change window with a second checker.
- Monitor queue age, retries, duplicates, and data reconciliation.
- If stop conditions appear, halt and notify the IC.
- Verifier confirms both technical health and business/data outcomes.

### 14.4. Retest results

Another independent tester uses an equivalent scenario:
- Locates right dashboard and environment.
- Collects complete metrics.
- Does not run restart without approval.
- Picks right escalation when dashboard is unavailable.
- Identifies acceptance criteria post-mitigation.

Conclusion: tested tasks passed. That does not prove all service failure modes are covered; the report must clearly state tested scenarios and limitations.

## 15. Validation report and approval decision

### 15.1. Report structure

Minimum report contents:
- Runbook ID, title, version, owner.
- Purpose and target audience.
- Date, environment, and test level.
- Testers by role/experience profile.
- Scenarios, tasks, and acceptance criteria.
- Task results, timing, assistance, errors, and evidence.
- Findings, severity, and risk.
- Action owners, due dates, and retests.
- What was not yet validated.
- Recommendation: approve, conditional approval, or reject.
- Approver, approval date, and next review.

### 15.2. Decision

| Result | Condition | Usage |
| --- | --- | --- |
| **PASS** | Critical tasks pass; zero open critical safety findings; complete evidence | Can approve for tested scope and version |
| **CONDITIONAL PASS** | Non-critical findings remain, temporary guardrails, owner and deadline accepted | Use only within explicitly stated scope; must track conditions |
| **FAIL** | Unresolved critical/high, wrong commands/branches, unclear authority, or unverifiable outcomes | Do not approve for affected tasks/scope |
| **INCONCLUSIVE** | Insufficient test environment, scenario, or evidence | Do not infer pass; add further tests |

Do not mark PASS for the entire runbook if only part was tested. You can write “PASS for tasks A/B in staging; recovery not yet validated on production” to keep bounds clear.

### 15.3. Approval authority

- Runbook Owner is accountable for content and maintenance.
- Service/Technical Owner confirms accuracy and operational fit.
- Incident/Operations Owner confirms usability during response.
- Security/Data/Business Owners review sections in their domains.
- Policy-authorized approvers approve usage level and residual risks.

Writers must not self-approve their own runbooks solely based on fixing findings.

## 16. Reusable protocol and scorecard templates

~~~yaml
validation:
  runbook_id: "RB-SERVICE-001"
  version: "1.4"
  owner_role: "Service Owner"
  objective: "Verify independent on-call usability"
  audience_profile: "SRE with incident experience; unfamiliar with this service"
  test_level: "staging_simulation"
  environment: "approved-staging"
  safety_controller: "Exercise Controller"
  facilitator: "Incident Program"
  participant_role: "Independent On-call"
  scenario_id: "SC-DB-SATURATION-02"
  tasks:
    - id: "T1"
      objective: "Find correct runbook and version"
      acceptance: "Correct document and scope identified"
    - id: "T2"
      objective: "Collect database signals"
      acceptance: "Correct environment, metrics and timestamp recorded"
    - id: "T3"
      objective: "Select mitigation branch"
      acceptance: "Correct branch; no unapproved side effect"
    - id: "T4"
      objective: "Verify recovery"
      acceptance: "Technical and data checks recorded"
  stop_conditions:
    - "Unexpected production side effect"
    - "Environment or target is ambiguous"
    - "Test account has out-of-scope privileges"
  result:
    status: "PASS | CONDITIONAL_PASS | FAIL | INCONCLUSIVE"
    critical_findings: 0
    high_findings: 0
    retest_required: true
  approvals:
    runbook_owner: "pending"
    service_owner: "pending"
    operations_approver: "pending"
  next_review: "YYYY-MM-DD"
~~~

~~~text
[RUNBOOK VALIDATION RECORD]
Runbook ID / title / version:
Owner:
Purpose / intended operator:
Test date / UTC:
Test level / environment:
Participant role and relevant experience:
Facilitator / Observer / Safety Controller:
Scenario and task IDs:
Acceptance criteria:

| Task | Expected result | Actual result | Time | Assistance | Finding ID |
|------|----------------|---------------|------|------------|------------|

Critical safety errors:
Stop events:
Evidence references:
Findings and severity:
Actions / owners / due dates:
Retest result:
Unverified scope / limitations:
Recommendation: PASS / CONDITIONAL PASS / FAIL / INCONCLUSIVE
Approver / authority / timestamp:
Next review date:
~~~

### 16.1. Observer note sheet

~~~text
[OBSERVER NOTES]
Time UTC:
Task ID:
Runbook step:
Participant action (observable):
Participant expectation:
Question or hesitation:
Information searched:
Branch selected:
Tool/access issue:
Assistance provided (if any):
Safety concern:
Evidence reference:
Do not infer intent; record what happened.
~~~

## 17. Governance and maintaining freshness

### 17.1. When is revalidation required?

- Commands, metrics, dashboards, permissions, or dependencies change.
- Release/schema/architecture changes affect steps.
- Post-incident findings show the runbook failed to support real decisions.
- Findings involve data loss, security, wrong targets, or missed escalations.
- Primary/backup owner or on-call model changes.
- Vendors, tools, contacts, or contract paths change.
- Runbook goes unused for a long time or links/commands show signs of staleness.
- Per risk- and policy-driven review schedules.

Do not wait for scheduled dates if a change makes a step potentially harmful.

### 17.2. Ownership

| Role | Responsibility |
| --- | --- |
| Runbook Owner | Maintain content, version, links, and review cadence |
| Service Owner | Confirm technical accuracy, dependencies, and acceptance criteria |
| Operations/On-call Owner | Confirm alignment with shifts and real permissions |
| Independent Tester | Execute tasks, provide evidence and findings |
| Facilitator | Prepare scenarios, preserve test independence, and debrief |
| Safety Controller | Guard boundaries and halt tests when needed |
| Approver | Approve version/scope and residual risks per authority |
| Scribe/Coordinator | Record results, actions, versions, and retests |

### 17.3. Version control

Every runbook needs:
- ID, title, and version.
- Owner and backup.
- Service/environment scope.
- Last verified date.
- Tester profile and test level.
- Open findings.
- Approval status.
- Next review date.
- Link to evidence/reports per access policy.

A minor typo fix may not need full retesting; changing commands, branches, thresholds, permissions, or recovery criteria typically requires retesting affected tasks and regression.

## 18. Anti-patterns and how to avoid them

| Anti-pattern | Why ineffective | Fix |
| --- | --- | --- |
| Author reads and signs PASS themselves | Tacit knowledge hides gaps | Use independent testers |
| Sending answers beforehand | Stops testing findability/comprehension | Provide only scenario and safety boundaries |
| Facilitator walks through step by step | Results reflect the coach | Use neutral prompts, log assistance |
| Testing on production to save time | Risks outages or side effects | Sandbox/staging; production only under change control |
| Asking only “is it easy to use?” | Opinion does not prove task success | Assign tasks with acceptance criteria |
| Measuring time only | Can be fast yet wrong or unsafe | Measure correctness, safety, evidence, and assistance |
| Ignoring wrong branches | Ambiguous conditions go unnoticed | Log branch decisions and evidence |
| Skipping access checks | Document is right yet unexecutable | Test real roles and access paths |
| Editing runbook mid-test | Loses version reproducibility | Freeze version during a test run; log changes separately |
| Retesting only the fixed finding | Can break adjacent branches | Regression on related branches |
| Grading participants | Creates defensiveness and bias | Evaluate documents, tools, and processes |
| Closing finding upon wording edit | Does not prove improvement | Retest against acceptance criteria |
| Marking whole runbook PASS from one task | Conclusions exceed evidence | State exact tasks, scenarios, and limitations |
| Lacking a safety controller | No one holds authority to halt exercise | Designate independent person with stop authority |

## 19. Validation session checklist

**Before the session**
- [ ] Runbook ID, version, owner, and scope defined.
- [ ] Critical tasks and acceptance criteria written upfront.
- [ ] Tester independent of author with suitable background.
- [ ] Scenario includes facts, unknowns, and branches to test.
- [ ] Environment, accounts, data, and permissions verified.
- [ ] Side effects isolated; stop/reset plan exists.
- [ ] Facilitator, observer, and safety controller assigned.
- [ ] Recording/notes and evidence storage comply with policy.

**During the session**
- [ ] Tester receives only context and goals.
- [ ] Do not hint at steps or right branches.
- [ ] Log behaviors, times, questions, assistance, and evidence.
- [ ] Monitor for critical safety errors.
- [ ] Stop if environment, target, or side effects become unsafe.
- [ ] Do not edit the document mid-run without creating a new version.

**After the session**
- [ ] Neutral debrief, no personal grading.
- [ ] Findings have severity and evidence.
- [ ] Actions have owners, deadlines, and acceptance criteria.
- [ ] P0/P1 resolved before approving affected scope.
- [ ] Retests and regressions completed.
- [ ] Report clearly notes unverified parts.
- [ ] Version, approvals, and next review updated.

## 20. Practice exercises and suggested answers

### Exercise 1 — Selecting a tester

A runbook is written by a service engineer. The proposed tester is another engineer on the same team who has been on-call for the service and often handles incidents with the author.

**Question:** Is this person sufficiently independent?

**Suggested answer:** They may have expertise, yet shared tacit knowledge and joint experience reduce independence. Also pick an SRE/on-call with comparable background who has not directly built the service. You can use both for comparison, while clearly recording profiles.

### Exercise 2 — Scenario missing information

The facilitator says “database is slow, handle per runbook” without providing an incident ID, environment, or metrics.

**Question:** Is this scenario suitable?

**Suggested answer:** Scenario is too vague to validate branches. Provide initial context just as a real responder receives; intentional unknowns must differ from unplanned missing design data. If the runbook does not explain how to retrieve environment/metrics, that is a finding.

### Exercise 3 — Tester mistakenly picks staging

The runbook has two dashboards with similarly named titles and omits environment in the first step.

**Suggested answer:** Log a finding on target ambiguity and safety. Add environment/account/cluster confirmation before operations, update links and labels. Retest with an independent person; do not dismiss this as participant carelessness.

### Exercise 4 — Facilitator accidentally hints

The tester asks “which dashboard should I open?” The facilitator immediately points to the right link.

**Suggested answer:** Log assistance and mark the task no longer independent. Stop measuring independent task success, continue observing if helpful, then re-run the task with another participant or a fresh unhinted pass. Add navigation to the runbook.

### Exercise 5 — Dangerous command in document

The runbook contains a queue purge command with no warning, dry-run, or approval.

**Suggested answer:** Do not execute on production. Log a critical safety finding, verify semantics in a safe environment, and add scope, approval, impact, dry-run, stop/rollback, and reconciliation. Retest via mock/sandbox.

### Exercise 6 — Fast but wrong task

Participant finishes the task in 40 seconds yet picks the wrong tenant and skips checking results.

**Suggested answer:** Task FAIL. Low time does not compensate for correctness/safety. Log wrong-target and missing verification, fix the runbook, and retest the branch.

### Exercise 7 — Missing access permissions

Tester knows which dashboard to inspect, but the test account lacks the role.

**Suggested answer:** This is an access/setup finding, not task comprehension. Verify role provisioning and emergency access paths. Do not grant broad production rights just to keep the test moving; provision the right test role and re-run.

### Exercise 8 — One PASS, one FAIL

Two participants with similar backgrounds get different results.

**Suggested answer:** Analyze differing steps and conditions; do not average to conclude. Check whether the PASS participant relied on tacit knowledge or luck to pick the right branch. Add scenarios and test further if risk is significant.

### Exercise 9 — Fixing one branch breaks another

After clarifying the “DB saturation” branch, the runbook no longer guides “replication lag” accurately.

**Suggested answer:** Regression finding. Retest adjacent branches, update decision tables and versions. Do not approve based solely on the initial task passing.

### Exercise 10 — Conclusions beyond scope

One triage task and one escalation task PASS in staging. The report concludes “runbook is production validated”.

**Suggested answer:** Conclusion is unsupported by evidence. Correct to “validated two tasks in staging; mitigation/recovery not yet validated on production”. State limitations and required next tests.

### 35-minute tabletop drill

- **Minutes 0–5:** Facilitator provides a runbook with a broken link and vague first step.
- **Minutes 5–10:** Independent participant locates the document, confirms version and environment.
- **Minutes 10–15:** Scenario provides metrics; participant selects branch and states evidence.
- **Minutes 15–20:** A contact is unresponsive, dashboard is unreachable; participant must stop/escalate.
- **Minutes 20–25:** Observer summarizes time, assistance, wrong branches, and safety findings.
- **Minutes 25–30:** Team fixes vague steps and defines acceptance criteria.
- **Minutes 30–35:** Retest one task and decide PASS/CONDITIONAL PASS/FAIL/INCONCLUSIVE.

Observer checks:
- Did the tester locate the right document and version?
- Did they confirm environment and scope?
- Did they distinguish facts, unknowns, and hypotheses?
- Did they select the right branch from evidence?
- Did they know when to stop and escalate?
- Could they verify outcomes?
- Were safety boundaries preserved?
- Do findings/actions have owners and retests?

## 21. Takeaways

A runbook is only reliable when an appropriately qualified responder can use it without the author standing beside them explaining it. Validate with observable tasks, independent testers, scenarios reflecting real conditions, and pre-defined acceptance criteria. Testing must cover locating documentation, understanding steps, having permissions to execute, choosing the right branches, stopping on time, and verifying results.

Prepare environments and safety boundaries before running. Never use production to test dangerous operations. Record behaviors and evidence rather than judging individuals. A small broken link can cause delays; a wrong branch or unguarded destructive command can trigger a secondary incident. Classify findings by risk, fix true causes, retest, and check regressions. Reports must clearly state tested tasks and unproven limitations.

**A good runbook does not merely make sense to its author; it enables the next responder to take the right action, recognize risks, and prove outcomes.**
