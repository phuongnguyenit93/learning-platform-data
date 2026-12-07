# Tracking post-incident actions and owning teams

A recovered system does not mean every weakness that prolonged the outage is fixed. A temporary measure can reduce immediate impact while code bugs, telemetry collection gaps, or runbooks missing verification steps remain. Those items must turn into actions with clear owners and completion criteria.

Datadog Incident Management supports **follow-ups** linked to incidents to retain work needed beyond active response. Follow-ups can be logged as discovered mid-incident and tracked after the incident resolves. [Incident Follow-ups](https://docs.datadoghq.com/incident_response/incident_management/post_incident/follow-ups/)

This lesson uses an illustrative scenario: `checkout-api` in `env:prod` suffered rising wait times and failed order submissions. The team mitigated impact, yet needs to fix technical constraints, add observability, and improve response steps. Task names, owners, and deadlines in examples are study data.

## 1. Separate current recovery from follow-on changes

| Work category | Purpose | Post-checkout-outage example |
|---|---|---|
| Response mitigation | Reduce or end ongoing impact | Execute runbook step and verify request recovery |
| Fix technical cause or weakness | Reduce probability same failure mode recurs | Fix execution path holding resources longer than expected |
| Limit blast radius | Keep localized faults from spreading | Tune resource isolation per verified design |
| Improve detection | Catch issues earlier and accurately | Add wait-time measurement for exact workload and suitable monitor |
| Improve investigation | Find causes faster using data | Correlate traces with logs via IDs and preserve accurate timestamps |
| Improve response | Make actions and handoffs clearer | Add stop, rollback, and verification conditions to runbook |
| Clean up temporary changes | Return system to sustainable approved state | Revisit temporarily raised limits with keep-or-revert plan |

Do not push work still needed to stop active impact into a backlog and call the incident done. Conversely, do not keep users marked as impacted solely because a long-term improvement stays open. Track impact status, investigation, and post-incident work according to each object's meaning.

A follow-up should answer: **which weakness is addressed, who owns it, and what evidence proves the change took effect?** "Will be more careful next time" answers none of those.

Google SRE emphasizes action items need owners, priorities, tracking locations, and verifiable outcomes; vague phrasing like "improve" makes completion hard to verify. [Postmortem Culture](https://sre.google/workbook/postmortem-culture/)

## 2. Turn findings into completable actions

Start from incident facts, then express the desired change outcome. Never jump from an untested hypothesis straight to a massive mandatory solution.

| Finding | Vague phrasing | Clearer action |
|---|---|---|
| Pool wait time unseen for exact workload | Improve monitoring | Emit pool wait metric with service/env/workload tags and verify it reflects known scenario |
| Logs lack correlation fields | Add logs | Add fields linking requests to logs, then verify finding matching logs from a trace |
| Runbook step says only "check looks good" | Update docs | Add signals, scope, and recovery check criteria; have another person dry-run the doc |
| Unproven hypothesis of resource leak | Fix pool | Create scoped investigation task outputting evidence and recommendation; split solution rollout until grounded |
| Temporary change still active | Clean up later | Document temporary state, residual risk, decision maker, and milestone to keep or revert |

A task can split into two stages while uncertain:

```text
Investigation task:
    Identify which code path holds resources too long under observed scenario.
    Output: evidence, conclusion limits, and remediation options.

Change task:
    Deploy chosen option with separate scope and verification criteria.
```

An investigation task can complete with the finding that data is insufficient to confirm the initial hypothesis. Record that and the next decision; do not relabel it "fixed" just to close the item.

### Follow-up content template

```text
Title: <specific change outcome>
Related incident: <ID and URL>
Finding/evidence: <timeline milestone or data source>
Goal: <risk or gap to reduce>
Scope: <service, env, component, or process>
Owning team: <team that accepted>
Primary owner: <person driving work to completion>
Helpers/verifiers: <if needed>
Deliverable: <required change or conclusion>
Completion criteria: <specific required evidence>
Priority and rationale: <impact, recurrence likelihood, exposure>
Review milestone or target date: <agreed time>
Dependencies/blockers: <other tasks, missing data, or permissions>
Primary tracking location: <follow-up, work item, or issue and ID>
```

This is an informational template, not an API schema or requirement that every field exists natively in Datadog. Use descriptions, supported attributes, and your organization's work-tracking tools to capture needed details.

## 3. Owning team and individual assignee are two distinct layers

The owning team supplies capacity and long-term maintenance. The primary assignee provides a concrete contact point, tracks next steps, and brings status back to the tracker. Both layers complement each other.

| Responsibility | What must stay clear? |
|---|---|
| Owning team | Holds authority over the component or process and agreed to take the work |
| Primary owner | Maintains momentum, coordinates help, reports outcomes or blockers |
| Implementer | Executes assigned change or investigation |
| Verifier | Reads evidence against agreed completion criteria |
| Priority decision-maker | Balances this item against team risks and other work |

Five different people are not mandatory. One engineer can both implement and coordinate, provided it stays clear who verifies outcomes and who decides if scope or priority shifts.

### "Assigned to team" requires explicit intake

A line saying "database team handles" does not prove that team knows about it, owns the right scope, or scheduled it. When handing off, state incident, evidence, required outcome, and the receiving team's piece. Have an acceptance check or clear triage loop so work does not fall between two teams.

Whoever served as IC or postmortem author does not automatically own every action item. Assign based on which system needs changing and capability to execute, not who happened to be online during the outage.

For cross-team work, designate one primary coordinator alongside clear sub-items or dependency milestones. For example, app team adds runtime telemetry, platform team ensures collection path, and ops team tests the runbook. One generic item "everyone improve observability" rarely keeps anyone accountable through completion.

## 4. Create and link follow-ups to the incident record

In Datadog, open the incident and go to **Post-Incident** to create, view, and manage follow-ups. Follow-ups have two statuses: `Open` and `Done`. [Incident Follow-ups](https://docs.datadoghq.com/incident_response/incident_management/post_incident/follow-ups/)

A sequence to apply per finding:

1. Select supporting evidence or conclusions inside the incident.
2. Write the target outcome in an actionable scope.
3. Identify team and primary owner, adding a review milestone.
4. Preserve links to incident, timeline, and relevant docs inside the item.
5. Choose where the team genuinely tracks daily progress.
6. Audit the record to verify owner, scope, and completion criteria.

Do not wait for a finished postmortem to log obvious work. Capture an initial item while findings are fresh, then refine it once evidence solidifies. Still, a logged idea is not automatically a delivery commitment; triage and scope it before assigning due dates.

### Preserve traceability back to why the work exists

Someone picking up a task two weeks later must see why it matters without polling the entire response crew. Links should trace back to:

- Related incident and service/env.
- Finding or timeline milestone serving as basis.
- Impact or risk the change reduces.
- What was already tried and known investigation limits.

If adding a metric, note which question it answers. If fixing a runbook, note which step caused delay or confusion. If fixing code, link to the confirmed failure mechanism or open investigation piece.

Do not dump full logs into tasks. One explanatory paragraph and curated sources suffice, provided the assignee can open them and see what claims the evidence supports.

## 5. Pick one primary tracker and understand sync behavior

Teams can keep follow-ups inside the incident or export them to their existing work tracker. What needs agreement is the single source of truth for progress, owners, and closing evidence—avoiding three boards all claiming to be current.

Datadog supports manual or template-based automatic export to Work Management or Jira. For Work Management, status and assignee sync bidirectionally per config; a work item receives only the first assignee if a follow-up lists several. For direct Jira export, status syncs one-way from Jira or per mapping—specifically, per docs, status pushes from follow-up to Jira per mapping rather than bidirectional sync. [Incident Follow-ups](https://docs.datadoghq.com/incident_response/incident_management/post_incident/follow-ups/)

These differences affect intake and closure:

| Question | What to verify during setup |
|---|---|
| Where are owners updated? | Is the primary owner accurately represented on the target record? |
| Which status means done? | Does mapping close the follow-up only when workflow criteria are met? |
| Are needed fields mapped? | Do title, description, team, and incident link land properly? |
| How are retries or sync errors caught? | Are failed, duplicate, or out-of-sync records detected? |
| Who edits config? | Is ownership of templates and change control clear? |

When setting up integrations, test one representative item end-to-end in a permitted environment or scope. Successfully creating a target record does not prove every field and state transition will behave right later. Flip status from supported ends, read back the other side, and confirm owner stays intact.

### Teams and assignees in Work Management

Work Management is the current name for Case Management; some APIs and terms still use `case`. It provides status, priority, assignee, and attributes like team, services, and environments to organize work. [Work Management](https://docs.datadoghq.com/incident_response/work_management/), [View and Manage Work Items](https://docs.datadoghq.com/incident_response/work_management/view_and_manage/)

For a checkout work item, keep matching context:

```text
Team: owning team that accepted
Assignee: primary owner of the task
Service: checkout-api
Environment: prod
Incident: link to original record in suitable field/body
```

This block describes required information, not exact API field names. Use actual project attributes and verify how templates populate them.

Never rely solely on an individual assignee for long-term accountability. If that person transfers or goes on leave, the team must still understand the goal and reassign. Conversely, tagging a team while leaving items unassigned is also inadequate without clear triage ownership.

## 6. Prioritize by residual risk and change value

Not every action item from an incident shares the same priority. A fix stopping a recurring failure mode may outrank polishing a dashboard layout, though real value depends on concrete system facts.

Evaluate across these dimensions:

| Dimension | Question |
|---|---|
| Impact | If left undone, which users or operations stay at risk? |
| Recurrence likelihood | Can the failure mechanism still trigger under current conditions? |
| Exposure | Are we relying on temporary workarounds or manual guardrails to avoid faults? |
| Expected effect | How does the change cut probability, blast radius, or detection/recovery time? |
| Certainty | Is there enough evidence for a solution, or is investigation needed first? |
| Dependencies and resources | Which teams, data, permissions, or platform prerequisites exist? |

Document priority rationale via meaningful dimensions rather than a bare label. Incident severity reflects the assessed seriousness of the past event; it does not automatically give every follow-up identical priority.

A short investigation task may need to precede a large implementation task to prevent fixing the wrong problem. Never leave an obvious, exposed risk parked under "needs further investigation" indefinitely. Give the investigation itself a concrete deliverable, scope, and decision date.

### Set meaningful due dates and review milestones

Target completion dates should be agreed upon with the receiving team based on risk, capacity, and dependencies. If data is insufficient to commit a finish date, set a review or solution-lock date and mark explicitly that it is not a deployment deadline.

An illustrative milestone chain:

```text
Milestone 1: finish hypothesis testing and choose approach.
Milestone 2: deploy in defined scope with verification plan.
Milestone 3: confirm completion evidence and close item.
```

Milestones expose real progress. Pushing deadlines silently hides blocked work. If delaying a change, record who approved the deferral, why, residual risk, and next review date instead of leaving items open forever.

## 7. Close items using evidence matching the goal

Completion criteria should be agreed upfront so implementer and verifier share the same bar. Setting "PR merged" lets items close before code runs in the protected environment. Setting "updated runbook" can still leave instructions nobody else can follow.

Four milestones can be separated:

| Milestone | What is confirmed |
|---|---|
| Change authored | Code, config, or doc updated in managed source |
| Reached target scope | Change deployed to required environment, workload, or process |
| Verified | Data or test proves outcome meets criteria |
| Handed over | Operational owners know how to use, monitor, and maintain it |

Not every task hits all four milestones identically. An investigation outputs conclusions and decisions; a metric change outputs live telemetry; a runbook outputs usable instructions. Pick closing evidence to fit the goal rather than forcing one checklist onto every task type.

### Example criteria for telemetry improvements

Illustrative follow-up: "Add production checkout pool wait timing data to distinguish pre-query wait from query execution time."

Criteria could include:

- Metric has explicit definition and unit, emitted from the right workload.
- Data accurately identifies `service:checkout-api`, `env:prod`, and decision-critical dimensions.
- A known scenario cross-checks that readings reflect the intended wait behavior.
- Dashboard displays it in matching time context alongside related requests/traces.
- There is a way to detect missing emission rather than misreading gaps as healthy zero.
- Runbook explains how to read the metric and its measurement limits.

These are illustrative criteria, not built-in Datadog metrics or mandatory constraints. In production, choose metric types and dimensions suited to data. Never put request IDs or user IDs into metric tags just for "granularity"; keep correlation IDs in detailed log/trace sources.

Closing evidence can include repository diffs, applied configs, graphs with fixed timeframes and queries, plus notes validating against a known scenario. A screenshot of a plotted line alone does not prove the measurement means the right thing.

### Example criteria for monitors and runbooks

If the goal is a monitor catching a specific failure, check condition, scope, grouping, missing data, and recovery behavior per definition. If the goal includes paging on-call, test the routing path in an agreed test scope. Merely seeing a monitor listed on a service page does not satisfy the full goal.

If the goal is a runbook helping others mitigate impact, have someone who did not write it read and dry-run it in a suitable scope. They should locate data, understand applicability, know stop conditions, and verify outcomes. Turn unclear spots into concrete doc fixes.

### A merged PR is one piece of evidence, not every outcome

A merged PR proves code landed in the target branch per repository rules. It does not prove the app released, metrics reached Datadog, or intended behavior took effect. In closing notes, clarify what was verified and what follow-on steps remain.

If scope narrowed or another solution replaced the plan, note the decision and reason. Never use Done status to mask an unmet original goal; link the replacement item if the underlying risk remains tracked.

## 8. Example post-checkout-outage action set

Suppose responders confirmed pre-query waits and lacked direct data for fast triage. A temporary measure restored service, yet final technical cause still needs conclusive evidence. The work can organize as follows:

| Illustrative ID | Target outcome | Owning team | Primary | Dependency or closing evidence |
|---|---|---|---|---|
| F01 | Conclusion on resource-holding path and limits | Checkout team | Linh | Based on traces/logs and repeatable check in right scope |
| F02 | Fix mechanism confirmed by F01 | Checkout team | Minh | Waits on F01 conclusion; needs change and verification evidence |
| F03 | Pool wait metric with right scope and unit | Checkout team, with platform | Phuc | Data reaches Datadog, validated against known scenario |
| F04 | Runbook with data reading and recovery checks | Checkout ops | Trang | Needs F03 info; another responder can read and execute steps |
| F05 | Decision to keep or remove temporary measure | Runtime owning team | Nam | Sustainable capacity data and verification outcomes |

Codes are illustrative only; use real IDs from your tracker in practice. Not every assisting team needs co-ownership on every item. Each task needs one accountable lead driving closure alongside collaborating groups on defined pieces.

### Do not let dependencies turn into unmanaged waiting

F02 depends on F01, yet Minh can still prep scope and verification plans once data allows. F04 can draft doc structure first, then plug in metric paths after F03. Dependency status should mark what blocks whom and who notifies when unblocked.

If F01 refutes the initial hypothesis, do not implement F02 out of inertia. Review evidence, choose a new path, and update task goals. Explicit dependencies keep the link intact between investigation findings and deployed fixes.

### Handoff after incident resolves

Before wrapping up urgent coordination, confirm:

```text
Every follow-up has an accepted owner/team.
Uncertain items have investigation outputs and review dates.
Active temporary measures have owners and next decision points.
Links from incident to primary tracker were verified.
Recipients know completion criteria and required evidence.
```

You do not need every item closed before closing customer impact if evidence shows impact ended. Yet open items must live inside active team workflows rather than staying in the former IC's memory.

## 9. Keep a decision-oriented review cadence

An action list only works if someone regularly reviews unfinished items. Set a cadence matched to risk and workload, focusing on decisions rather than reading statuses aloud.

For each open item, ask:

- Are primary owner and owning team still accurate and committed?
- What changed or was tested since the last update?
- Is the next milestone realistic, and what blocks it?
- Does residual risk demand changing priority or temporary mitigations?
- Do completion criteria need sharpening given new facts?

Record review outcomes in the primary tracker: continue with updated date, clear blockers, transfer to an agreeing team, split scope, or replace with another item. Never repeat "in progress" without a concrete next step.

If a primary owner leaves or switches teams, hand off context, evidence, and open milestones to a new recipient. Swapping assignees in the UI requires real acceptance; otherwise a name sits on the record while nobody holds the work.

## 10. Read progress alongside quality and residual risk

A tracking board or dashboard shows open items by team, owner, priority, and due milestone. Work Management Analytics can aggregate work statistics inside dashboards or notebooks when organizations use Work Management. [View and Manage Work Items](https://docs.datadoghq.com/incident_response/work_management/view_and_manage/)

Start with decision-driving views:

| View | Decision supported |
|---|---|
| Unassigned items | Who needs to triage or accept right away? |
| Overdue or stale items | Which blocker needs clearing or priority needs shifting? |
| Work relying on temporary measures | Who owns the ongoing exposed risk? |
| Items blocked on teams/dependencies | Where is coordination needed instead of sliding dates? |
| Closed items with evidence | How were criteria met, and can it be audited? |
| Mechanisms recurring across incidents | Were prior actions sufficient, targeted, and effective? |

Do not optimize purely for closed task count. Nine copy-editing tasks closed while one major technical risk stays open does not mean 90% risk reduction. Volume, age, and completion rate are management signals; read them alongside content and risk exposure.

### Separate completed, superseded, and won't-do decisions

Not every early proposal should be built. Investigation may prove it irrelevant, or a broader change may cover the same goal. Record the true outcome:

- Completed: evidence meets agreed criteria.
- Superseded or duplicate: link the item retaining ownership and show what goal is covered.
- Decided not to do or deferred: log reason, decision maker, residual risk, and review date if needed.

These labels describe work-management outcomes, not new native follow-up statuses. Express them using content and states matching your active tool. Avoid reporting unimplemented items as effective improvements.

### Check effectiveness after closure

Technical evidence at closure proves a change met criteria within tested scope. Ongoing operational data reveals whether it keeps helping later—whether new metrics stay emitted after rollouts, runbooks are found under pressure, and the failure mode stays absent in similar scenarios.

No repeat incident over a short period does not prove a fix worked; triggering conditions may not have recurred. Conversely, a similar outage recurring does not make all prior work useless: blast radius or detection time may have dropped. Compare mechanisms and evidence rather than counting incident titles.

When a closed action proves ineffective, link new facts to the old record and open necessary follow-on work per process. The goal is learning and tuning the system, not keeping Done green by ignoring new evidence.

## 11. Common traps that leave post-incident work abandoned

| Practice | Why it fails | Better way to keep ownership |
|---|---|---|
| Writing actions only at bottom of postmortem | Lives outside daily team queues | Create tracked items with IDs and two-way links |
| Assigning to "everyone" | Nobody owns reporting results | Pick an owning team and confirmed individual lead |
| Marking everything top priority | No basis to sequence work | Give rationale and order by risk and dependencies |
| Vague titles like "improve" or "review" | Unclear what result suffices | State concrete deliverable and verification method |
| Closing on PR merge | May not have deployed or taken effect | Verify against goal and deployment/check evidence |
| Two tools showing different statuses | Unclear what current progress is | Pick one source of truth and audit sync mappings |
| Simply pushing dates every review | Masks blockers or priority shifts | Record decision, unblock owner, and next milestone |
| Fixing people instead of mechanisms | Fails to make system safer next time | Target design, detection, and executable workflows |

Clear, evidence-backed actions turn incident lessons into lasting system improvements. Ownership is more than a name on a ticket: the team commits to the scope, the primary owner drives next steps, and a verifier checks real outcomes.

When handing off post-incident records, recipients must easily see where each goal lives, who owns it, what blocks it, and what evidence closes it. The chain from incident to action, action to team, and change to observed result is how reliability improves incident by incident.