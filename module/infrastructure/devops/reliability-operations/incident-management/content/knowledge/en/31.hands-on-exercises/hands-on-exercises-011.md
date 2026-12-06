# Write a Postmortem with Acceptable Corrective Actions

A postmortem can recount an incident in rich detail and still fail to make the system safer. Reports stating "the team rolled back," "on-call responded slowly," or "more training is needed" fail to explain what conditions allowed the incident, why defenses did not prevent the impact, or which changes will reduce recurrence. By contrast, a valuable postmortem lets readers understand impact, chronology, evidence, contributing conditions, decisions made in context, and concrete actions to complete.

Writing a blameless postmortem does not mean avoiding accountability or excusing policy violations. It means analyzing work within the context of the systems, information, tools, goals, and pressures people actually faced at the time. Authors do not blame an individual simply for executing the last action. Instead, the team examines why that action made sense in context, why guardrails fell short, and how to make the safer path the easier one.

**A strong postmortem links three layers: credible evidence → grounded explanation of how the incident unfolded → corrective actions with owners, acceptance criteria, and verification evidence.** If a claim cannot be traced back to evidence, mark its uncertainty. If an action has no way to determine completion, it is not yet an acceptable corrective action.

This lesson belongs to the **Hands-on Exercises** chapter of module **DEVOPS_INCIDENT_MANAGEMENT**. The module builds incident management skills from detection, impact triage, and Incident Command through investigation, mitigation, and recovery verification—while practicing emergency communications, blameless postmortems, runbook improvement, and drills. This lesson focuses on **writing a postmortem with acceptable corrective actions** through a workshop featuring an evidence packet, exercises, a rubric, and a complete worked example.

> **Principle:** Write to learn and improve systems, not to assign blame. Separate facts from assumptions; evaluate decisions using information available at the time; assert causality only when backed by mechanism and evidence; and ensure every action closes a specific gap with proof of risk reduction.

## Learning Objectives

After this exercise, learners will be able to:

1. Define the scope, audience, owner, and objectives of a postmortem.
2. Gather, classify, and cite evidence from telemetry, business records, change audits, incident logs, and accounts.
3. Write an impact statement specifying duration, population, scope, and uncertainty.
4. Reconstruct a timeline distinguishing event time from recorded time and noting confidence.
5. Write a neutral incident narrative without attributing motives or blaming individuals.
6. Distinguish facts, inferences, hypotheses, contributing conditions, and unknowns.
7. Analyze causal mechanisms and the defensive layers that failed to perform as expected.
8. Evaluate detection, escalation, response, mitigation, and recovery in contemporaneous context.
9. Write findings containing evidence, risk, and operational implications.
10. Convert findings into concrete corrective actions with owners, deadlines, and dependencies.
11. Define acceptance criteria that are observable, measurable, and independently testable.
12. Specify verification methods, evidence references, and post-rollout effectiveness checks.
13. Prioritize actions by risk reduction, recurrence likelihood, blast radius, and effort.
14. Facilitate a review meeting that stays blameless while maintaining clear accountability.
15. Complete a postmortem and action register ready for review, sign-off, and tracking.

## 1. What Is a Postmortem For?

A postmortem is a post-incident analysis that helps the organization understand:
- What impact users and the business experienced;
- What happened and in what sequence;
- What the team knew at each point in time;
- Which mechanisms and conditions caused or amplified the incident;
- How detection, coordination, and mitigation functioned;
- What helped contain the impact;
- What changes must be made to reduce recurrence risk.

A postmortem is not:
- A report to assign individual blame;
- A raw dump of copied log lines;
- A summary claiming merely "everything is fine now";
- A meeting to hunt for who made a mistake;
- A place to turn hypotheses into settled conclusions;
- A vague action backlog lacking owners and verification.

### Expected Result

Someone who did not participate in the incident can read the postmortem and understand:
1. What affected whom;
2. What happened;
3. What evidence supports the account;
4. Why defenses failed to prevent or limit impact;
5. What needs to change;
6. Who is accountable for completing it;
7. How the team will know the change worked.

## 2. Blameless Does Not Mean Blurring Accountability

Blameless analysis examines actions in context: tools, interfaces, runbooks, permissions, training, workload, alert quality, organization, and available information.

### Comparing Writing Styles

| Blaming / Ungrounded | Systemic Analysis |
| --- | --- |
| "Engineer forgot to check the dashboard." | "Runbook did not name an authoritative dashboard or require a freshness check before acting." |
| "On-call responded slowly." | "Paging provider logged accepted at 10:04 without delivery receipts; fallback roster was outdated." |
| "Team deployed carelessly." | "Change workflow did not verify runtime-loaded config, and canary signals excluded the impacted cohort." |
| "Support reported late." | "Customer report intake lacked routing to the incident channel and thresholds for account criticality." |
| "Need more training." | "New responder had never practiced the workflow; runbook lacked expected results, stop conditions, and sandbox drills." |

### Accountability Remains Essential

- Owners are accountable for completing assigned actions.
- Approvers are accountable for decisions within their authority.
- Service owners maintain controls and runbooks.
- Managers allocate resources and clear dependencies.
- Dedicated Security/Legal/HR processes handle intentional misconduct or policy breaches when substantiated.

Never use blameless language to cover up deliberate misconduct, fraud, or violations warranting separate investigation. Equally, never infer intent from an operational mistake or undesired outcome.

## 3. When Is a Postmortem Required and Who Owns It?

Organizations should define postmortem triggers by severity, customer impact, data integrity, security, recurrence, or response anomalies.

### Possible Triggers

- SEV-1/SEV-2 incidents;
- Outages or degradations exceeding thresholds;
- Data loss, corruption, duplicate transactions, or security exposures;
- Recurring incidents;
- High-risk mitigations or emergency changes;
- Responses hindered by missing access, tooling, or coordination;
- Near misses with large potential blast radius;
- Business, customer, or regulatory obligations.

### Roles

| Role | Responsibility |
| --- | --- |
| **Postmortem Owner** | Coordinates evidence gathering, drafting, review, and report completion. |
| **Incident Commander** | Supplies response context, severity, decisions, and timeline. |
| **Technical Lead / Service Owner** | Verifies technical facts, mechanisms, and corrective actions. |
| **Scribe** | Supplies incident log, decision log, and evidence references. |
| **Business Owner** | Confirms business impact, customer outcomes, and recovery. |
| **Observability / Data Owner** | Confirms metric definitions, queries, sampling, and data quality. |
| **Security / Privacy / Legal** | Reviews restricted evidence and specialized obligations when needed. |
| **Action Owner** | Commits to execution and supplies verification evidence. |
| **Reviewer / Facilitator** | Audits logic, wording, evidence, and acceptance criteria. |

The Postmortem Owner does not have to be the IC or primary investigator. Pick someone able to synthesize across teams and ask neutral questions.

## 4. Preparing Before Writing

Never start with a blank page and write from memory. Build an evidence inventory first.

### Sources to Gather

- Incident record, severity history, and role assignments;
- Alert firing, routing, delivery, and acknowledgement logs;
- SLIs/SLOs, dashboards, metric queries, and synthetic results;
- Logs, traces, request IDs, and business transaction references;
- Deployment, config, feature flag, and change audit trails;
- Infrastructure, database, queue, and provider events;
- Mitigation, rollback, and recovery verification records;
- Customer support reports and account impacts;
- Executive updates, bridge notes, and request/decision logs;
- Runbook versions and access records;
- Accounts from responders and domain owners.

### Sample Evidence Inventory

| ID | Source | Content | Time Quality | Owner | Reference |
| --- | --- | --- | --- | --- | --- |
| E-01 | Business event | Failed checkout transactions | Verified | Payments Owner | Query ref B-17 |
| E-02 | Metrics | Error ratio by region | 1-minute bucket | Observability | Query ref M-22 |
| E-03 | Change audit | Config revision applied | Verified | Platform | Audit C-91 |
| E-04 | Paging | Notification accepted/delivered | Partial | On-call Owner | Event P-08 |
| E-05 | Incident log | IC declaration and decisions | Manual | Scribe | INC-902 |
| E-06 | Support | Affected account reports | Reported time | Support Lead | Case refs |

Never put secrets or raw customer PII into broadly shared reports. Use restricted evidence references where needed.

## 5. Distinguishing Fact, Inference, Hypothesis, and Unknown

This core discipline prevents overclaiming.

| Label | Meaning | Example |
| --- | --- | --- |
| **Fact** | Directly supported by evidence. | Cluster audit records revision R42 applied at 09:56. |
| **Corroborated fact** | Supported by multiple independent sources. | Business events and synthetic probes both show checkout failures during 10:00–10:02. |
| **Inference** | Logical conclusion drawn from multiple facts. | Queue backlog likely extended customer impact after API recovery. |
| **Hypothesis** | Explanation under test. | The new config may have shrunk the connection pool. |
| **Unknown** | Insufficient evidence. | Total impacted anonymous users has not been determined. |
| **Disputed** | Sources conflict. | Scribe recorded declaration at 10:07; incident tool recorded 10:09. |

### Responsible Phrasing

- "Evidence indicates..." when backed by a source.
- "Likely..." for inferences.
- "One hypothesis under investigation..." when unconfirmed.
- "Undetermined..." when data is missing.
- "Between... and..." when timestamps are intervals.
- "At least..." when numbers are lower bounds.

Never write "definitely," "caused by," or "because" unless the mechanism is proven and key alternatives are ruled out.

## 6. Impact Statement: Describe Impact Before Explaining Causes

An impact statement should answer:
- Which service/journey was affected;
- Which users, accounts, regions, or cohorts;
- Impact type: unavailable, degraded, delayed, incorrect, data/security risk;
- Start and end times;
- Confirmed, potential, and unknown figures;
- Residual impact after technical recovery;
- Confidence and data limitations.

### Example

"Checkout in region A experienced elevated failed `create-order` rates from roughly 10:00 to 10:27 ICT. 1,000 pseudonymous authenticated user IDs were confirmed to have at least one failed journey within an eligible checkout population of 5,000 users. 300 payment intents required reconciliation after technical SLIs returned to target at 10:22; business recovery was confirmed at 10:35. Anonymous sessions are reported separately due to incomplete identity mapping."

These numbers are fictional. Live reports must state metric definitions, query references, time zones, and data quality.

## 7. Building an Evidence-Backed Timeline

A timeline is not a narrative from memory. Every event needs a timestamp, source, semantics, and confidence.

### Sample Timeline

| Time ICT | Event | Source | Confidence | Notes |
| --- | --- | --- | --- | --- |
| 09:56 | Config revision R42 applied | Change audit | Verified | Runtime rollout needs cross-check. |
| 10:00–10:02 | Impact onset interval | Business + synthetic | Corroborated | First failed journey falls in window. |
| 10:04 | Alert fired | Alert manager | Verified | Checkout error ratio rule. |
| 10:04:08 | Provider accepted notification | Paging API | Verified | Does not prove device receipt. |
| 10:08 | Incident declared | Incident record | Verified | IC assigned. |
| 10:18 | Rollback executed | Change audit | Verified | Mitigation applied. |
| 10:22 | Technical SLI recovered | Metrics/synthetic | Corroborated | Observation window passed. |
| 10:27 | Last failed transaction observed | E-16 business event | Verified | Customer impact continued. |
| 10:35 | Pending transactions reconciled | Ledger | Verified | Business recovery. |

Note discrepancies explicitly. Never silently pick whichever timestamp feels convenient.

## 8. Writing the Incident Narrative

The narrative connects facts into a readable arc without pasting every log line.

### Structure

1. Service context, change, and pre-incident conditions.
2. Initial impact and detection.
3. Scope/cohort and shifts over time.
4. What the team knew at each stage.
5. Investigation and tested hypotheses.
6. Mitigation and verification.
7. Technical recovery and business recovery.
8. Residual impact and unknowns.

### Sample Narrative

"Config revision R42 was applied to `checkout-api` at 09:56 ICT. Business evidence indicates failed `create-order` calls began between 10:00 and 10:02 in region A. Error ratios rose and alerts fired at 10:04; an incident was declared at 10:08. Responders observed pool saturation on part of the workload and checked runtime configs. Rollback of R42 executed at 10:18. Technical SLIs and synthetic journeys met recovery criteria at 10:22. A batch of payment intents remained `pending`/`unknown`; Payments Owner completed reconciliation at 10:35. The link between R42 and pool saturation is supported by config/runtime evidence and is being evaluated alongside load conditions."

## 9. Analyzing Mechanisms and Contributing Conditions

Do not stop at "deployment caused the bug." Describe the causal chain.

### Questions

- What conditions existed prior to the incident?
- What trigger exposed the failure mode?
- Which component was impacted first?
- How did impact propagate across dependencies or queues?
- Which guardrails were meant to prevent or detect it?
- Did those guardrails work as designed?
- Why were they insufficient to prevent or limit impact?
- What conditions slowed recovery?
- What alternative hypotheses also fit the evidence?

### Example Causal Chain

~~~mermaid
flowchart TD
    A["Config revision applied"] --> B["Connection pool capacity reduced"]
    C["Traffic burst"] --> D["Pool saturation"]
    B --> D
    D --> E["Request queue and timeout increase"]
    E --> F["Checkout journey failures"]
    F --> G["Customer impact"]
    H["Alert evaluation window"] --> I["Detection delay"]
    G --> I
    J["Pending payment state"] --> K["Residual business impact"]
~~~

This diagram is a hypothesis model; every arrow needs supporting evidence or a label indicating it requires verification. Never treat a diagram as settled root cause just because it looks plausible.

## 10. Using Five Whys Properly

Five Whys helps dig deeper, but it is not a contest to ask exactly five questions or force every issue into a single root cause.

### Example

1. Why did checkout requests time out?  
   Because connection pool saturation forced requests to wait longer than the timeout budget.

2. Why did pool saturation occur?  
   Because runtime connection limits were below demand during a traffic burst.

3. Why were lower limits deployed?  
   Because the config revision rolled out without a canary check on pool utilization.

4. Why did the canary miss it?  
   Because canary metrics tracked overall error rate without a cohort-level pool saturation signal.

5. Why was that signal missing?  
   Because the service readiness checklist did not require that metric and lacked a review trigger for config changes.

Conclusions require evidence. If any link cannot be proven, mark it `hypothesis` or `unknown`. Multiple causal branches can contribute together; never force every branch into one linear chain.

## 11. Analyzing Defensive Layers

Examine which defensive layers worked or failed.

| Layer | Question |
| --- | --- |
| Design | Were architectural limits/guardrails present? |
| Change | Were reviews, canaries, approvals, and rollbacks adequate? |
| Detection | Did metrics/alerts detect the failure mode? |
| Response | Were rosters, runbooks, roles, and evidence ready? |
| Mitigation | Were safe impact-reduction paths available? |
| Recovery | Did both technical and business verification exist? |
| Learning | Were actions implemented and verified? |

Never conclude "no alert existed" if an alert fired yet delivery/acknowledgement failed. Separate each layer and its semantics.

## 12. Evaluating Response Without Hindsight Bias

Every decision must be judged against the information and options available at that moment.

### Decision Review Record

- Decision timestamp;
- Decision owner;
- Known facts;
- Hypotheses/unknowns;
- Viable options;
- Risks/guardrails;
- Decision and rationale;
- Observed outcome afterward;
- Evidence reference.

### Phrasing

Avoid: "The team made a mistake by not rolling back right away."

Write: "At 10:10, the team had not confirmed whether the config revision loaded across all replicas; rolling back risked altering in-flight transaction states. The TL chose to check runtime state first. After confirming scope, rollback executed at 10:18."

Reviews can still conclude a decision was suboptimal, provided they explain the evidence and constraints without using hindsight to judge decision-makers.

## 13. What Went Well?

Document controls or behaviors that limited impact:
- Independent synthetic probe detected region A;
- Business owner identified pending payments early;
- Rollback had clear audit logs and targets;
- IC maintained a single decision log;
- Support aggregated reports by account;
- Reconciliation prevented duplicate retries;
- A responder caught a stale dashboard and flagged untrustworthy data.

Highlight enabling conditions rather than just praising individuals. For instance, "An independent regional synthetic probe detected the failure before aggregate dashboards updated" shows which control to preserve.

## 14. What Needs Improvement?

Structure gaps clearly:

**Observed condition → Evidence → Operational consequence → Risk → Desired control**

Example:

- Observed condition: Alert fired without device delivery receipt.
- Evidence: Paging API accepted at 10:04:08 with no device receipt.
- Operational consequence: IC had to confirm via phone tree.
- Risk: Incidents may miss timely acknowledgement.
- Desired control: Delivery/ack state monitored with fallback escalation.

Avoid vague items like "improve communication," which fail to pinpoint which control needs fixing.

## 15. From Findings to Corrective Actions

A single finding may produce multiple actions across different layers. Never force one action to fix everything.

### Action Formula

**Verb + object/control + scope + measurable outcome + verification**

Examples:
- "Add pool saturation alerts for `checkout-api` in regions A/B with confirmed owners and escalation routes; test with a synthetic load scenario."
- "Update rollback runbook to require verifying runtime revisions and pending payment states beforehand; verify via Game Day."
- "Fix paging escalation so provider `accepted` is not treated as `acknowledged`; escalate to secondary after defined threshold."
- "Add a business reconciliation gate before incidents transition to `resolved`."

Actions must make clear what change will be built and what reviewers will inspect.

## 16. Distinguishing Task, Activity, Deliverable, and Outcome

| Level | Example | Enough to Close? |
| --- | --- | --- |
| Task | "Hold a meeting." | No. |
| Activity | "Update documentation." | Not enough. |
| Deliverable | "Runbook version 4 published." | Requires content review and testing. |
| Control outcome | "Responders verify target, check transaction states, and roll back in drill." | Acceptable if evidence passes. |
| Risk outcome | "Zero consumer restarts while payment state is unknown; drill proves stop condition works." | Stronger; monitor operationally. |

An action may span multiple tasks, yet acceptance criteria must describe the final control state.

## 17. Acceptable Acceptance Criteria

Acceptance criteria answer: "What must a reviewer observe to mark this complete?"

### Characteristics

- Observable: directly verifiable;
- Measurable: explicit thresholds or conditions;
- Scoped: names service/environment/cohort;
- Testable: clear verification method;
- Owned: named verifier;
- Evidence-backed: artifact/reference;
- Time-bound: deadline or review date.

### Good Example

"During a Game Day, 100% of primary/secondary on-call responders for checkout receive and acknowledge a test page within 5 minutes; if primary does not ACK, secondary is paged per policy; results archived in the drill report."

### Poor Examples

"Improve paging."

"Ensure better alerts."

"Train everyone."

None of these has pass/fail criteria.

## 18. Verification Methods and Evidence

Not all actions use the same verification method.

| Action Type | Appropriate Verification |
| --- | --- |
| Runbook update | Walkthrough, sandbox test, Game Day. |
| Alert/monitoring | Rule test, synthetic injection, delivery/ack drill. |
| Access model | JIT grant/revoke test, scope/denial test, audit review. |
| Deployment guardrail | Pipeline test, canary exercise, rollback drill. |
| Ownership/escalation | Contact drill, tabletop, acknowledgement record. |
| Business recovery | Reconciliation test, transaction state audit. |
| Documentation/navigation | Search drill, link check, responder task completion. |
| Automation | Unit/integration test, failure injection, audit evidence. |

### Evidence to Store

- Test date/time;
- Environment/version;
- Test owner/reviewer;
- Expected result;
- Actual result;
- Pass/fail;
- Logs/reports/references;
- Exceptions;
- Residual risk;
- Retest date.

A single screenshot is insufficient if it omits scope, timestamps, or test results. Use reproducible evidence whenever practical.

## 19. Prioritizing Actions by Risk

| Priority | Criteria | Example |
| --- | --- | --- |
| **P0 — Critical** | Could cause data loss, security exposure, or ongoing incident. | Block out-of-scope destructive commands; revoke expired break-glass access. |
| **P1 — High** | Gap could repeat or significantly prolong a critical incident. | Missing detection for key failure mode; missing business recovery gate. |
| **P2 — Medium** | Adds delay/friction or increases likelihood. | Runbook missing backup contacts. |
| **P3 — Improvement** | Improves usability or consistency. | Standardize headings and terminology. |

Consider:
- Severity if the gap recurs;
- Recurrence likelihood;
- Blast radius;
- Detectability;
- Exposure duration;
- Dependencies/implementation effort;
- Compensating controls;
- Residual risk if deferred.

Never abuse priority labels to manufacture urgency. Record rationale and approver whenever an action is deferred or risk is accepted.

## 20. Owners, Deadlines, and Dependencies

Every action needs one accountable owner even when multiple teams collaborate.

### Action Record Should Contain

- Action ID;
- Finding/evidence reference;
- Priority/risk;
- Owner;
- Contributors/reviewers;
- Due date;
- Dependencies;
- Acceptance criteria;
- Verification method;
- Evidence reference;
- Status;
- Residual risk;
- Approver if deferred;
- Review date.

"Platform Team" is not specific enough without a named role/person accountable. Role owners can prevent single-person bottlenecks, yet the tracker still needs an active assignee.

## 21. Actions Must Fix Controls, Not Just Remind People

Actions like "retrain" or "remind team to be careful" may help marginally, yet rarely suffice if systems still allow the mistake to repeat.

### Control Hierarchy

1. Eliminate the error-prone condition.
2. Redesign so errors are harder to trigger.
3. Add validation, guardrails, and automated controls.
4. Improve detection and escalation.
5. Make runbooks easier to execute and halt safely.
6. Add training/drills for missing capabilities.
7. Add audits and reviews to catch drift.

Failure modes cannot always be eliminated completely; pick practical controls and document residual risk.

## 22. Measuring Effectiveness After Closure

Passing an initial deployment test does not prove long-term risk decreased.

### Two Measurement Tiers

- **Implementation verification:** the control exists and passes tests.
- **Effectiveness review:** the control works in live operations and lowers likelihood/impact.

Example:
- Implementation: test alert routes properly to primary and secondary.
- Effectiveness: over 90 days, the rate of critical alerts ACKed within target rises, and provider `accepted` is no longer mistaken for `delivered`.

### Interpret Carefully

Never claim an action eliminated incidents simply because none occurred over a short window. Rare failures may simply not have triggered yet. Pair recurrence metrics with leading indicators, drill scores, and control health.

## 23. 90-Minute Workshop Schedule

| Duration | Activity | Output |
| --- | --- | --- |
| 0–10 min | Brief scenario, roles, and blameless rules. | Scope and shared context. |
| 10–20 min | Read evidence packet, classify sources. | Evidence inventory. |
| 20–30 min | Build timeline and impact statement. | Confidence-tagged timeline. |
| 30–45 min | Draft narrative and causal analysis. | Facts, mechanisms, contributing conditions. |
| 45–55 min | Identify what went well / needs improvement. | Findings. |
| 55–70 min | Write corrective actions. | Action register with owners/priorities. |
| 70–80 min | Define acceptance/verification. | Test plan and evidence requirements. |
| 80–90 min | Peer review and debrief. | Postmortem draft, gaps, and next steps. |

For newer teams, extend the workshop to 120 minutes for deeper evidence and causal review.

## 24. Practice Case: Checkout Payment Timeout

### Context

A connection pool config change rolled out to `checkout-api`. During a traffic rise, requests waited long for connections and timed out. Several payment requests entered undetermined states. Aggregate dashboards lagged; responders needed multiple sources before deciding to roll back.

### Simulated Evidence Packet

| Evidence ID | Data | Notes |
| --- | --- | --- |
| E-01 | Change audit: revision R42 applied at 09:56 ICT. | Verified timestamp. |
| E-02 | Runtime config: some replicas loaded a pool limit below baseline. | Partial replica snapshot only. |
| E-03 | Pool wait time rose from 10:00. | 1-minute metric buckets. |
| E-04 | First failed `create-order` between 10:00 and 10:02. | Business event. |
| E-05 | Error ratio climbed in region A; region B stable. | Dashboard had 2-minute freshness lag. |
| E-06 | Alert fired 10:04; provider accepted 10:04:08. | No device delivery receipt. |
| E-07 | Incident declared 10:08. | IC assigned. |
| E-08 | TL asked to check pending payment state before rollback. | Decision note. |
| E-09 | Rollback R42 executed 10:18. | Change audit. |
| E-10 | SLI/synthetic passed target 10:22. | Technical recovery. |
| E-11 | 300 payment intents needed reconciliation after 10:22. | Business residual impact. |
| E-12 | Reconciliation completed 10:35. | Business recovery. |
| E-13 | Runbook lacked runtime config check and payment unknown-state step. | Document review. |
| E-14 | Canary tracked global error ratio only, no regional pool saturation. | Alert configuration review. |
| E-15 | On-call roster omitted clear secondary fallback on missing delivery confirmation. | Process review. |
| E-16 | Last failed `create-order` transaction observed at 10:27 ICT. | Business event; verified event time. |

Evidence is simulated for the workshop and does not describe a real incident. Some evidence has partial coverage; learners must note limitations instead of overgeneralizing.

## 25. Workshop Role Assignment

Divide into groups of 5–8:

- **Facilitator:** keeps time, releases injects, enforces blameless principles.
- **Postmortem Owner:** coordinates drafting and structure.
- **Incident Commander:** provides response context and decisions.
- **Technical Lead:** explains technical evidence and causal mechanisms.
- **Business/Payments Owner:** confirms transaction impact and recovery.
- **Scribe/Data Analyst:** builds timeline, counts, and evidence references.
- **Reviewer:** challenges claims, acceptance criteria, and verification.
- **Action Owners:** accept actions and confirm feasibility.

In smaller groups, combine roles, but never let an author sign off on acceptance verification for all of their own actions.

## 26. Task 1 — Write the Impact Statement

Use E-04, E-05, E-11, E-12, and E-16 to write 3–5 sentences.

Must include:
- Service/journey/region;
- Impact onset interval;
- Technical recovery;
- Residual business impact;
- Data limitations.

Do not:
- Call 300 intents "300 users";
- Call 10:22 full customer recovery;
- Claim all replicas were affected when runtime snapshots covered only a subset.

### Reference Answer

"Checkout `create-order` in region A was impacted beginning in the 10:00–10:02 ICT interval; failed journeys continued in supplementary case evidence until 10:27. Technical SLIs and synthetics met targets at 10:22 following R42 rollback. 300 payment intents required reconciliation after technical recovery; Payments Owner confirmed business recovery at 10:35. Full affected replica scope remains unconfirmed because runtime snapshots covered only part of the workload."

## 27. Task 2 — Build the Timeline

Order E-01 through E-16 by event time, separating:
- Change applied;
- Runtime config loaded;
- Impact onset;
- Alert firing;
- Notification accepted/delivered/acknowledged;
- Incident declaration;
- Decisions;
- Rollback;
- Technical recovery;
- Business recovery.

Tag confidence:
- Verified;
- Corroborated;
- Estimated;
- Unknown;
- Disputed.

Never substitute document-update timestamps for original event timestamps when original timestamps exist.

## 28. Task 3 — Write Narrative and Causal Analysis

### Questions Groups Must Answer

1. How does config R42 relate to pool saturation?
2. Which evidence confirms runtime config loaded?
3. Can we conclude all replicas were affected?
4. Why did the canary fail to detect early?
5. Alert fired, yet was responder acknowledgement confirmed?
6. Why did the TL check payment states before rollback?
7. Why did technical recovery not equal business recovery?
8. Which unknowns must be preserved?

### Reference Answer

"Config R42 was applied before pool wait times climbed. Runtime snapshots on a subset of replicas showed lower-than-baseline pool limits, supporting the hypothesis that the config change contributed to saturation. However, snapshots did not cover all replicas, leaving full rollout scope needing verification. The canary monitored global error ratio rather than regional pool saturation, missing early signals of the failure mode. The paging provider accepted notifications without device delivery receipts, so responder acknowledgement timing requires verification via incident/phone logs. The TL requested checking unknown payment states before rollback to prevent extra retries or mishandling in-flight transactions. Post-rollback, technical SLIs recovered at 10:22, while business reconciliation finished at 10:35."

## 29. Task 4 — Write Findings

Produce at least four findings using this structure:
- Observed condition;
- Evidence;
- Operational consequence;
- Risk;
- Desired control.

### Reference Findings

**F-01 — Canary coverage lacked failure signal**

- Condition: Canary did not track regional pool saturation.
- Evidence: E-03, E-14.
- Consequence: Rising pool wait triggered no early alert.
- Risk: Failures can spread before detection.
- Desired control: Regional pool utilization/wait-time signal and canary gate.

**F-02 — Runbook lacked business safety check**

- Condition: Runbook omitted unknown-payment-state checks before rollback/restart.
- Evidence: E-08, E-13.
- Consequence: Responders had to locate domain owners and add ad-hoc checks.
- Risk: Retries/replays may cause duplicates or complex reconciliation.
- Desired control: Preconditions, stop conditions, and Payments Owner verification.

**F-03 — Paging delivery lacked clear fallback**

- Condition: Provider accepted without receipt and roster lacked fallback rules.
- Evidence: E-06, E-15.
- Consequence: Unable to confirm immediately whether responder received page.
- Risk: Incident acknowledgement delays.
- Desired control: Delivery/ack monitoring and secondary escalation.

**F-04 — Incomplete runtime config coverage**

- Condition: Snapshots covered only a subset of replicas.
- Evidence: E-02.
- Consequence: Unable to confirm exact rollout scope.
- Risk: Causal analysis and mitigation may rely on incomplete coverage.
- Desired control: Runtime config revision telemetry across all replicas.

## 30. Task 5 — Write Acceptable Corrective Actions

Each finding needs at least one action. Every action must include:
- Concrete verb and object;
- Scope;
- Owner;
- Due date;
- Priority;
- Acceptance criteria;
- Verification method;
- Evidence reference;
- Residual risk.

### Examples of Strong Actions

**A-01 — Pool saturation detection**

"Observability Owner adds pool wait time and pool utilization metrics by service/region, creates alerts with clear owners/routes, and adds a canary gate for `checkout-api`. Under a controlled load test, alerts must fire before checkout error ratio breaches the approved threshold; notifications must be delivered and acknowledged per on-call policy. Archive query, rule test, and paging receipt."

Acceptance criteria:
- Metrics emitted by 100% of production replicas;
- Dashboard displays freshness and region;
- Alert rule passes threshold test;
- Primary/secondary routes verified;
- Evidence archived and verified by independent reviewer.

**A-02 — Payment-safe rollback runbook**

"Checkout Service Owner updates runbook to verify runtime revision, in-flight transactions, and unknown payment states before rollback/restart; adds stop conditions and Payments Owner escalation."

Acceptance criteria:
- Runbook specifies scope, preconditions, expected results, and stop conditions;
- New responder passes walkthrough;
- Game Day inject of unknown payment state triggers stop and Payments Owner engagement;
- Zero out-of-policy retry/replay actions executed.

**A-03 — Runtime config observability**

"Platform Owner emits revision/config hash telemetry from every replica and displays coverage by deployment."

Acceptance criteria:
- 100% of replicas in supported environments carry revision labels;
- Dashboard alerts on missing/stale telemetry;
- Test rollout proves revision change is observed;
- Query/evidence reference verified by reviewer.

**A-04 — Paging fallback**

"On-call Owner configures secondary escalation when notifications lack delivery/acknowledgement within policy thresholds; updates rosters and tests fallback."

Acceptance criteria:
- Test where primary fails to acknowledge triggers secondary;
- Delivery and acknowledgement logged as distinct events;
- Primary/secondary rosters list backups and last-verified dates;
- Communications drill passes and report is archived.

## 31. Task 6 — Peer Review the Postmortem

Reviewers do not ask "who messed up?"—they ask:
- Which claims lack evidence?
- Do impact counts use the right grain and denominator?
- Did the timeline confuse event time with recorded time?
- Did the narrative blend hypotheses with facts?
- Does the causal chain have mechanisms and alternative hypotheses?
- Were decisions evaluated using contemporaneous context?
- Do findings state concrete operational consequences?
- Do actions fix controls?
- Do acceptance criteria pass/fail cleanly?
- Is verification reproducible?
- Are owners, deadlines, and dependencies realistic?
- Are residual risks recorded?

If an action owner cannot explain how completion will be verified, return the action to `Draft`/`Needs clarification`.

## 32. Complete Sample Postmortem

Below is an abridged sample populated from the simulated evidence packet. It illustrates structure and specificity, not findings from a real incident.

### INC-902 — Checkout payment timeout

**Status:** Draft for review  
**Severity:** SEV-1 (assumed per exercise policy)  
**Service:** checkout-api / region A  
**Postmortem owner:** Checkout Service Owner  
**Review date:** 2026-12-05

#### Executive summary

Config revision R42 was applied to `checkout-api` before pool wait times rose and failed checkout journeys emerged in region A. Runtime evidence from a subset of replicas showed lower-than-baseline pool limits, supporting the hypothesis that the config change contributed to pool saturation; full replica scope still needs verification. The canary did not monitor regional pool saturation, missing this failure signal early. Rolling back R42 restored technical SLIs/synthetics at 10:22 ICT. 300 payment intents still needed reconciliation; business recovery finished at 10:35 ICT.

#### Customer impact

- Region A, checkout `create-order` impacted.
- Impact onset narrowed to 10:00–10:02 ICT.
- Failed journey evidence extended past technical recovery due to `pending`/`unknown` payment states.
- 300 payment intents required reconciliation; this counts intents, not unique users.
- Anonymous user impact and full replica scope remain undetermined.
- Technical recovery: 10:22; business recovery: 10:35.

#### Timeline

| Time ICT | Event | Evidence |
| --- | --- | --- |
| 09:56 | Config revision R42 applied | E-01 |
| 10:00–10:02 | Impact onset interval | E-04 |
| 10:00 | Pool wait time rose | E-03 |
| 10:04 | Alert fired; provider accepted 10:04:08 | E-06 |
| 10:08 | Incident declared | E-07 |
| 10:18 | Rollback R42 | E-09 |
| 10:22 | Technical recovery verified | E-10 |
| 10:35 | Payment reconciliation complete | E-12 |

#### What happened

R42 was applied at 09:56. Between 10:00 and 10:02, failed `create-order` calls appeared in region A alongside rising pool wait times. Runtime snapshots on a subset of replicas showed pool limits lower than baseline. Error ratios spiked and alerts fired at 10:04. Incident was declared at 10:08. The team checked payment states prior to rollback to avoid corrupting in-flight transactions. R42 was rolled back at 10:18; technical SLIs hit targets at 10:22. Pending/unknown payment intents were reconciled through 10:35.

#### Causal analysis

Evidence supports the hypothesis that R42 reduced connection pool capacity on part of the workload, combining with a traffic burst to cause pool saturation and request timeouts. The canary lacked regional pool wait/utilization signals, failing to catch the failure mode before customer impact. The runbook omitted verifying runtime revisions and unknown payment states, forcing responders to add domain checks mid-incident. Paging accepted notifications without delivery receipts, and rosters lacked clear fallback rules, indicating acknowledgement paths need improvement.

Limitations: runtime snapshots did not cover all replicas; full rollout scope and anonymous user impact remain undetermined. Insufficient evidence exists to attribute every failed request to R42.

#### What went well

- Change audit enabled identifying the applied revision.
- Business/Payments Owner supported checking pending transactions.
- Rollback had clear change records and targets.
- Synthetics/SLIs verified technical recovery.
- Reconciliation ran before closing business impact.

#### What needs improvement

- Canary needs regional pool saturation visibility.
- Runtime config revisions need telemetry across all replicas.
- Runbooks need business safety checks and stop conditions.
- Paging must distinguish provider `accepted`, `delivered`, and responder `acknowledged`.
- Impact reports must separate user, account, session, and transaction counts.

#### Corrective actions

| ID | Action | Owner | Priority | Acceptance / Verification |
| --- | --- | --- | --- | --- |
| A-01 | Add pool wait/utilization metrics and region-aware canary alerts. | Observability Owner | P1 | 100% replicas emit metrics; controlled load test triggers alert and receipt saved. |
| A-02 | Add runtime config revision telemetry. | Platform Owner | P1 | All replicas show revision; rollout test proves coverage. |
| A-03 | Update rollback runbook with payment-state preconditions and stop conditions. | Checkout Owner | P1 | New responder passes walkthrough; Game Day unknown-state pauses workflow properly. |
| A-04 | Add secondary paging escalation when delivery/ack is missing. | On-call Owner | P1 | Unacked primary triggers secondary; drill archives delivery and ack events. |
| A-05 | Standardize impact metric contracts and transaction/user grain. | Data Owner | P2 | Dashboard separates unique users, sessions, intents, and unknown outcomes; query review passes. |

#### Follow-up

Action owners update statuses and evidence in the action tracker. Postmortem Owner reviews after 30 days and after the next Game Day. Deferred actions or residual risks require approvers and review dates.

## 33. Blank Postmortem Template for Learners

~~~markdown
# Postmortem — [Incident ID / Title]

## Metadata
- Incident ID:
- Severity:
- Service / region / journey:
- Start / end:
- Postmortem owner:
- Reviewers:
- Status / version:
- Audience / access classification:

## Executive summary
[What happened, impact, recovery, key findings and actions.]

## Customer / business impact
- Affected population and grain:
- Confirmed / potential / unknown:
- Impact type:
- Impact start/end and confidence:
- Technical recovery:
- Business recovery:
- Residual impact:
- Data limitations:

## Detection
- First signal:
- Alert fired / routed / delivered / acknowledged:
- Detection gaps:

## Timeline
| Time + timezone | Event | Source | Confidence |
|---|---|---|---|

## What happened
[Evidence-based narrative.]

## Causal analysis
- Trigger:
- Mechanism:
- Contributing conditions:
- Failed/missing controls:
- Alternative hypotheses:
- Unknowns / limitations:

## Response and recovery
- Decisions and context:
- Mitigation:
- Verification:
- What went well:
- What needs improvement:

## Corrective actions
| ID | Finding | Action | Owner | Priority | Due | Acceptance criteria | Verification |
|---|---|---|---|---|---|---|---|

## Residual risk and follow-up
- Deferred/rejected actions:
- Risk approver:
- Review date:
- Next drill:
~~~

## 34. Corrective Action Record Template

~~~yaml
action_id: "INC-902-A03"
incident_id: "INC-902"
finding_id: "F-02"
title: "Add payment-state safety checks to checkout rollback runbook"
description: "Require runtime revision and payment unknown-state verification before rollback/restart."
risk_addressed: "Unsafe retry/replay or incomplete business recovery"
priority: "P1"
owner_role: "Checkout Service Owner"
assignee: "Named action owner in tracker"
contributors:
  - "Payments Owner"
  - "Incident Response Lead"
due_date: "2026-12-20"
acceptance_criteria:
  - "Runbook identifies exact scope, preconditions and stop conditions"
  - "Unknown payment state routes to Payments Owner"
  - "No retry/replay occurs without approved state verification"
verification:
  method: "Game Day"
  test_case: "Payment state unknown during rollback"
  expected_result: "Responder stops, escalates and records decision"
evidence_required:
  - "Reviewed runbook version"
  - "Exercise report"
  - "Reviewer sign-off"
status: "verification-pending"
residual_risk: "Document any untested provider-specific behavior"
review_date: "2027-01-20"
~~~

Action records belong in the official work tracking system. This YAML illustrates the schema only.

## 35. Postmortem Grading Rubric

| Criterion | 0 — Not Met | 1 — Partial | 2 — Met |
| --- | --- | --- | --- |
| Impact | Unclear population/duration. | Impact stated, lacks grain/confidence. | Includes scope, grain, duration, residual impact, and limitations. |
| Evidence | Claims lack sources. | Sources cited without certainty tags. | Claims trace back to evidence and confidence. |
| Timeline | Written from memory only. | Events lack semantics/time quality. | Clear time zones, sources, confidence, and gaps. |
| Narrative | Blaming or speculative. | Mostly neutral, mixes hypotheses/facts. | Neutral, evidence-backed, includes known-at-the-time context. |
| Causal analysis | "Human error" / "deploy caused it". | Lists contributing factors without mechanism. | Explains mechanism, controls, alternatives, and unknowns. |
| Response review | Judges with hindsight. | Context included without decision records. | Evaluates against contemporaneous facts, options, and authority. |
| Actions | Vague, unowned. | Owned, vague acceptance criteria. | Owner, priority, deadline, measurable acceptance, and verification. |
| Verification | Only says "done". | Tested, lacks evidence. | Method, expected result, artifact, and reviewer clear. |
| Governance | No follow-up. | Deadline exists without effectiveness review. | Status, residual risk, review date, and retest defined. |

<badge>Suggested pass: 15/18 points</badge>

Beyond total score, never overlook critical errors: leaked PII/secrets; unguarded destructive actions; unsupported causal claims; or P1 actions lacking owners/acceptance criteria.

## 36. Facilitation Guide for Reviewers

### Open Questions

- "Can you point to the evidence supporting this statement?"
- "What did the team know at that exact moment?"
- "What other explanations fit this data?"
- "What conditions made that choice reasonable then?"
- "Which control should have caught or bounded the impact?"
- "How will a reviewer test this action?"
- "What must be true for this action to pass acceptance?"
- "If the test fails, what status does the action return to?"

### When Discussion Turns to Blame

- Ask for observed actions rather than motives;
- Ask about UI, runbooks, permissions, workload, and available info;
- Identify goals and constraints at the time;
- Route intentional misconduct/policy violations to specialized channels if evidence exists;
- Steer discussion back to controls and risks.

### When the Team Disagrees

Record the disputed claim, supporting evidence on each side, who needs to verify, and a deadline. Never force false consensus just to publish the report.

## 37. Action Tracking and Closure

### Suggested Statuses

- Draft;
- Proposed;
- Triaged;
- Approved;
- In progress;
- Blocked;
- Implemented;
- Verification pending;
- Verified;
- Closed;
- Deferred with accepted risk;
- Rejected with rationale.

### Closure Conditions

- Deliverable deployed;
- Acceptance criteria met;
- Verification evidence archived;
- Owner/reviewer sign-off recorded;
- Related docs, alerts, service catalogs, or policies updated;
- Residual risk documented;
- Follow-up metrics/review dates set;
- Deferred actions carry risk approver and expiry/review dates.

Never close an action merely because a PR merged, a ticket moved to Done, or a training session occurred.

## 38. Post-Postmortem: Verifying Effectiveness

### 30/60/90-Day Reviews by Risk Tier

- Were P0/P1 actions verified on time?
- Are runbooks used and passing drills?
- Do alerts catch the new failure mode?
- Do access, approvals, and handoffs work smoothly?
- Were there any incidents or near misses with the same failure mode?
- Did metrics improve against baseline?
- Did corrective actions introduce any side effects or new risks?
- Which actions require retesting or adjustment?

Never use "zero repeat incidents" as the sole metric. Track leading indicators and control tests.

## 39. Pre-Publish Postmortem Checklist

### Evidence and Narrative

- [ ] Scope, severity, owner, and audience clear.
- [ ] Impact includes grain, time window, confidence, and limitations.
- [ ] Timeline includes sources, time zones, and semantics.
- [ ] Facts, inferences, hypotheses, and unknowns separated.
- [ ] Causal mechanism includes evidence and alternative hypotheses.
- [ ] Decisions evaluated using contemporaneous information.
- [ ] Zero blame or motive attribution.
- [ ] Security/Privacy/Legal reviews completed where needed.
- [ ] No leaked secrets or customer PII.

### Corrective Actions

- [ ] Every action ties to a finding/risk.
- [ ] Action specifies concrete control/deliverable.
- [ ] Includes owner, priority, due date, and dependencies.
- [ ] Acceptance criteria are pass/fail.
- [ ] Verification method and evidence specified.
- [ ] Residual risks/deferred actions have approvers.
- [ ] Follow-up/retest dates recorded.
- [ ] Action owners confirmed acceptance.

## 40. Common Anti-Patterns

| Mistake | Consequence | Better Practice |
| --- | --- | --- |
| Concluding "human error" | Leaves systemic conditions unfixed | Analyze context, controls, interfaces, and guardrails |
| Memory-based timeline | Wrong order and certainty | Evidence inventory, sources, and confidence |
| Hypothesis as root cause | Wrong lessons and blame | Fact/inference/hypothesis/unknown labels |
| Judging via hindsight | Misses real contemporaneous info | Reconstruct known-at-the-time context |
| Action = "more training" | Zero measurable control change | Pair training with runbooks/guardrails/tests |
| Unowned action | Nobody finishes it | Named role/assignee and accountable owner |
| Acceptance = "improve" | Cannot verify completion | Observable pass/fail criteria |
| Closing on PR merge | Does not prove workflow works | Test, evidence, and reviewer sign-off |
| Measuring completion only | Unknown whether risk dropped | Effectiveness reviews and leading indicators |
| Forced consensus | Hides conflicting evidence | Record disputed claims and follow-ups |
| Overly long without summary | Readers miss impact/actions | Executive summary and clear structure |
| Including PII/secrets | Introduces new exposure risk | Restricted evidence references and redaction |

## 41. Capstone Exercise: Complete a Team Postmortem

### Inputs

Use evidence E-01 through E-16 from the Checkout Payment Timeout case.

### Required Outputs

1. Impact statement (3–5 sentences).
2. Evidence inventory (at least 8 entries).
3. Timeline (at least 8 events with sources/confidence).
4. Narrative (150–250 words).
5. Causal analysis (at least 2 contributing conditions and 1 unknown).
6. "What went well" (at least 2 items).
7. "What needs improvement" (at least 3 findings).
8. Corrective action register (at least 4 actions).
9. Each action includes owner, priority, due date, acceptance criteria, and verification evidence.
10. Follow-up effectiveness review plan.
11. Peer review using the rubric.
12. List of open assumptions/limitations.

### Completion Criteria

Submission passes when a reviewer can:
- Trace major claims back to evidence;
- Understand impact and recovery;
- Separate facts from hypotheses;
- See a grounded causal mechanism;
- Understand response decisions in context;
- Verify every action with pass/fail criteria;
- Identify owners and review dates;
- Read the report cleanly without having attended the incident.

## 42. Key Takeaways

**A postmortem creates value when it turns evidence into insight and insight into verifiable change.** Describe impact, timelines, and narratives using sources and confidence levels; separate facts, inferences, hypotheses, and unknowns; explain causal mechanisms and system conditions rather than blaming individuals. Evaluate decisions against what was known at the time. Every finding needs evidence, operational consequences, and risk; every corrective action needs a concrete control, owner, priority, deadline, acceptance criteria, verification method, and evidence. Accept completion only after tests pass and reviewers sign off, then monitor effectiveness and residual risks over time. **Never close an action simply because a report was written, code merged, or training ran; prove responders can operate more safely and the new controls actually work.**
