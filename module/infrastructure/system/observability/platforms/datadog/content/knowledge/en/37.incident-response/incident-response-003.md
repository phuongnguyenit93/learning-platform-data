# Assigning Incident Commander and responders

During an incident, adding more people to the same call does not guarantee coordinated work. Two engineers might test the same hypothesis, someone else changes a configuration without telling anyone, and the person responsible for updates gets pulled into fixing code. Assignment must clarify who holds the big picture, who executes each task, and when findings return to the shared context.

The **Incident Commander (IC)** coordinates the response process. **Responders** execute assigned investigation or mitigation tasks. One person can hold multiple roles in a small incident, yet the responsibilities of the two roles still need to stay distinct.

In Datadog, Incident Management has default responder roles `Incident Commander` and `Responder`, and supports custom roles. These roles express responsibility inside an incident, not a user's RBAC permissions. [Responder Roles](https://docs.datadoghq.com/incident_response/incident_management/setup_and_configuration/responder_roles/)

This lesson uses an illustrative scenario: `checkout-api` in `env:prod` experiences rising latency and failure rate. Names, tasks, and timestamps in examples explain how to assign work, not an ongoing outage.

## 1. IC holds response direction; responders produce evidence and outcomes

| Responsibility | Incident Commander | Technical responder |
|---|---|---|
| Focus scope | Impact, priorities, staffing, progress, and overall coordination | A specific task or investigation branch |
| Primary question | What needs doing next, who does it, and is impact decreasing? | What does data say, which hypothesis is tested, and what did the action yield? |
| Output | Clear assignments, grounded decisions, status updates, and handoffs | Findings, actions taken, verification results, and remaining unknowns |
| Working with others | Connects branches, resolves conflicts, and requests help | Reports progress, blockers, and planned changes within assigned scope |
| What must not be inferred | Having IC title does not mean knowing every tech best | Having access does not mean making uncoordinated changes independently |

Google SRE describes a role split with an IC coordinating, Operations Lead focusing on technical activities, and Communications Lead handling updates. Roles can scale with incident size. This is a reference model; in Datadog, additional role names must be defined by the organization if desired. [Incident Response](https://sre.google/workbook/incident-response/)

### Why the person who knows the system best should not always be IC

An expert analyzing complex traces needs to focus on data, code, and dependencies. If that person must simultaneously coordinate every branch, answer stakeholder questions, and track who is changing config, they can easily drop one of those responsibilities.

Let the expert serve as a responder or technical branch lead, while the IC maintains shared state and clears blockers. The IC still needs to understand enough of the situation to ask the right questions, spot missing evidence, and prioritize resources; they do not need to perform every debugging step themselves.

In small teams, the IC may temporarily also respond. As complexity grows, proactively split roles rather than letting the multi-hatted person quietly overload. Warning signs include multiple parallel branches, missed status updates, unrecorded actions, or decisions waiting on someone busy executing changes.

## 2. Select and confirm an IC as soon as response organizes

When declaring an incident, identify who is coordinating per your organization's on-call process. The record creator may cover initially, but check the Incident Commander field and announce clearly who holds the role; do not let everyone guess from whoever speaks most on the call.

A suitable IC for a given situation should:

- Be present and able to follow ongoing developments.
- Know how to use the incident workflow, find owners, and summon needed help.
- Be able to delegate tasks, ask for results, and record clear decisions.
- Understand user impact to keep mitigation prioritized.
- Know when to hand off the role or add coordinators.

Do not wait for a senior manager or a single specific expert before starting coordination. An initial IC can organize early steps and hand off to someone better suited once available.

### Role confirmation is a closed-loop exchange

A complete assignment has three parts:

```text
Proposal: Hanh takes IC role for checkout production incident.
Acceptance: Hanh confirms coordinating as of 09:05.
Announcement: Incident record and shared channel list Hanh as current IC.
```

A name appearing in a field does not prove that person is available. If the selected person does not respond or cannot accept, follow your organization's escalation path and keep explicit who coordinates temporarily. Do not let everyone pause coordination waiting for a UI field assignment.

Datadog allows updating the Incident Commander as investigation progresses; the product's getting-started guide also distinguishes the initial incident creator from the actual investigation lead. [Getting Started with Incident Management](https://docs.datadoghq.com/getting_started/incident_management/)

## 3. Assign roles by need, not by attendee count

For the checkout incident impacting users, assignments might split as follows:

| Role in illustrative plan | Owner | Primary scope |
|---|---|---|
| Incident Commander | Hanh | Hold impact scope, priorities, assignments, and overall decisions |
| Technical response lead | Minh | Coordinate technical branches and propose mitigation options |
| APM and trace investigation | Linh | Compare latency/errors by resource, version, and dependency |
| Infrastructure and database investigation | Phuc | Check resources, connection pool, and related data |
| Status communications | Trang | Draft updates from confirmed facts and hold next update times |

Only `Incident Commander` and `Responder` are the default roles noted earlier. Labels like technical lead, communications, or scribe are process choices; create matching custom responder roles if you want them represented directly in Datadog.

You do not need every role filled from minute one. One person can investigate both APM and infrastructure if scope is small. What to avoid is an important responsibility having no owner, or two people each thinking the other is doing it.

### Separate service owner from task owner

A catalog may identify the team owning `checkout-api`, yet a specific task still needs an assignee. Assigning "checkout team to check" does not tell who is opening traces or when results are expected.

Similarly, a database specialist helping an incident does not automatically become IC or owner of all related tasks. Define the scope they accept, expected output, and connection back to the main branch.

## 4. Represent assignments in Datadog

In an active incident, use the Incident Details record to check the coordinator and response team. Open **Response Team** to view responders, add needed participants, and update roles per the agreed plan. Datadog allows editing responder roles from this tab. [Incident Response Team](https://docs.datadoghq.com/incident_response/incident_management/investigate/response_team/)

A practical sequence:

1. Confirm the right incident, service, and environment are being handled.
2. Check current IC and confirm that person has accepted responsibility.
3. Add responders needed by function, not merely everyone watching.
4. Assign suitable roles to branch leads; record specific tasks in the shared workspace.
5. Review Response Team and announce assignments so everyone knows each branch's contact.

Adding a responder is a product action with notification effects: current docs note Datadog sends email, lets responders view private incidents, and can add them to a linked Slack channel. Assigning a role and that person confirming intake still remain distinct. [Incident Response Team](https://docs.datadoghq.com/incident_response/incident_management/investigate/response_team/)

### Custom roles need responsibility descriptions

Under **Incident Settings → Responder Roles**, additional roles can be defined as single-person or multi-person per incident. IC is a single-person role; its name and type cannot be changed, though its description can be customized. [Responder Roles](https://docs.datadoghq.com/incident_response/incident_management/setup_and_configuration/responder_roles/)

Example organizational custom role descriptions:

| Illustrative role name | Intended type | Responsibility description |
|---|---|---|
| Operations Lead | Single-person | Connects technical branches, proposes options, coordinates interventions, reports results to IC |
| Communications Lead | Single-person | Maintains fact-based updates, tracks questions and next update times |
| Technical Responder | Multi-person | Executes accepted tasks, reports findings, and records actions |

A nice title with a vague description like "supports incident" does not tell newcomers what to do. Descriptions should state outputs, scope, and reporting points. For single-person roles, perform explicit handoffs when rotating so two leads do not run that area simultaneously.

Incident Management roles do not replace Datadog access permissions or production execution rights. Someone holding Operations Lead may still need telemetry viewing rights or execution permissions per organizational controls. Check permissions separately via RBAC and target systems rather than inferring from role names. [Responder Roles](https://docs.datadoghq.com/incident_response/incident_management/setup_and_configuration/responder_roles/)

### The responder list is not an active-work confirmation board

Datadog may add people to the response team when they update an incident or receive notifications through linked mechanisms. Response Team tracks join time and last incident activity. Those timestamps help read history, not prove someone currently holds a specific task. [Incident Response Team](https://docs.datadoghq.com/incident_response/incident_management/investigate/response_team/)

Therefore, the IC must look at roles, accepted tasks, and real updates. Someone might just be observing, gave brief advice, or finished assisting, even while still on the responder list.

## 5. Assign tasks by goal, scope, and output

A request to "check the database" is too broad. The assignee might hunt slow queries while the IC needs to know if the connection pool is blocking requests.

A clear task assignment should include:

```text
Primary owner: <who accepted>
Goal: <question to answer or outcome to reach>
Scope: <service, env, region, version, time range>
Starting data: <monitor, graph, log, trace, or runbook>
Action bounds: <which investigation or intervention is within authority>
Output: <evidence or finding to report>
Check-in time: <timestamp or condition to report early>
```

Sample assignment for Linh:

```text
Linh checks the APM branch of checkout-api, env:prod, region A.
Compare 08:50–09:10 against the window prior to degradation.
Goal: identify which endpoint/version shows increased wait time and related dependencies.
Start from latency graphs and representative traces attached to the incident.
Output: affected resources, supporting facts, and areas lacking evidence.
Update at 09:15 or report early if expanding impact is found.
Linh confirmed intake; configuration changes are outside this investigation task.
```

The 09:15 milestone only illustrates update cadence. In practice, choose check-ins based on urgency, task type, and data latency; do not apply one fixed deadline to every check.

### A single primary owner closes the accountability loop

A task can have multiple helpers, yet it must be clear who reports results back to the IC or technical lead. Assigning only a group makes it hard for the IC to know whom to ask when the check-in arrives.

Assignees must also raise blockers immediately: missing permissions, queries lacking needed tags, delayed data, or scope outside their expertise. Reporting "cannot proceed because data X is missing" is far better than silence until the team assumes someone already checked it.

Assignment does not mean locking down every hypothesis. If new findings make the task unsuitable, the responder proposes a scope change and records the decision rather than quietly pivoting to something else while leaving the original part undone.

## 6. Organize parallel investigation without losing shared state

Independent questions can be split across multiple people:

| Branch | Illustrative question | Expected evidence |
|---|---|---|
| APM | Which endpoint or version drives errors and latency? | Scoped graphs, resources, representative traces, and denominators |
| Logs | Are matching error patterns present during degradation? | Query, time range, error type, and trace correlation |
| Infrastructure | Which resource or limit is under pressure? | Metrics on right workload with before/after trend |
| Dependency | Do errors originate in caller, callee, or link between them? | Comparison of both sides' data and observation limits |
| Changes | Which deployment or config change aligns with timing? | Change timestamp and version actually receiving traffic |

Evidence must refer to the same `service`, `env`, region, and time. If the APM branch inspects prod while logs inspect staging, conclusions will appear contradictory purely from mismatched scope.

Responders should report using a short format:

```text
Observed: <facts, scope, and timeframe>.
Hypothesis: <what is being tested>.
Ruled out in this scope: <if evidence suffices>.
Next step: <what will be done>.
Support needed: <permissions, people, or data>.
```

Separating facts from hypotheses helps the IC avoid merging guesses into a confirmed cause. Not seeing an error in retained traces also does not prove it never occurred; note sampling or collection limits when relevant.

### Coordinate interventions that may affect each other

Read-only investigation branches can run in parallel. Interventions on the same resources must be coordinated so outcomes remain explainable. Changing connection pools, rolling back, and adding replicas simultaneously without timestamps makes it impossible to tell which action helped or caused side effects.

One practice is for the responder to state goal, scope, rollback condition, and verification signal before intervening; the technical lead coordinates related actions while the IC balances priorities and overall impact. Actual autonomy and approval steps still follow organizational operations processes and must not be inferred solely from role names.

## 7. Maintain coordination cadence and bring in help when needed

The IC needs one place to view current status without memorizing an entire chat thread. Use the incident record plus a brief assignment table in shared context:

| Task | Primary | Status | Check-in | Result or blocker |
|---|---|---|---|---|
| Identify affected endpoint/version | Linh | In progress | 09:15 | Has representative traces; checking denominators |
| Check pool and database | Phuc | In progress | 09:15 | Needs permissions to view database metrics |
| Prepare mitigation option | Minh | Waiting on data | After two branches update | Not intervening yet |
| Draft user scope update | Trang | In progress | 09:12 | Waiting to confirm if regions outside A are affected |

This table is a coordination template, not a Datadog data schema. Link it to the incident so newcomers know where the authoritative working state lives.

At each check-in, the IC focuses on decision questions:

- How has impact shifted, and do priorities need changing?
- Which task has sufficient results to pick an action?
- Which item is blocked, and who can unblock it?
- Are any branches duplicated or hypotheses no longer worth pursuing?
- When is the next verification or status update?

Do not ask everyone to read full logs on the main call. Responders can put detailed data in relevant places, report conclusions at the right level, and link evidence. Communications uses confirmed facts to reduce repeated questions across different channels.

### Recognize when more people are needed

Call in additional help based on a missing task, such as needing a database specialist to read contention or someone authorized to deploy a chosen fix. Provide incident ID, impact scope, what was checked, and the exact task you want them to take.

An invitation saying "come take a look" states no expectations. Newcomers may restart debugging from scratch when the team only needs one hypothesis verified. Supply a brief status update and assignment before they open another investigation branch.

If someone paged is unavailable, the IC records a backup or next escalation step. A name on a notification list cannot be used as proof a task has an owner.

### Keep technical info and impact info on the same evidence base

In the example, the trace branch sees higher dependency latency without confirmed cause. Shared updates should say "investigating dependency wait time" rather than "database caused the outage." If updates speak more certainly than evidence allows, decisions and user communications can go astray.

The IC can delegate drafting updates while still aligning on impact scope and confirmed facts. Update intervals are not promises of recovery time without basis. When no new conclusion exists, you can still report active work, unknowns, and the next review time.

## 8. Hand off IC with confirmation and an adequate status brief

Shift changes, fatigue, pivoting to deep technical work, or needing a different coordinator are all reasons to hand off IC. Handoffs require a clear recipient and an announcement to the team.

Google SRE emphasizes live handoff, confirmation by the incoming IC, and notifying participants so it is always clear who coordinates. [Managing Incidents](https://sre.google/sre-book/managing-incidents/)

A handoff sequence you can apply:

1. Outgoing IC confirms incoming person is available and walks through status.
2. Both review impact scope, decisions made, and open tasks.
3. Incoming IC confirms understanding and accepts responsibility from a specific time.
4. Update Incident Commander in Datadog to reflect the current person.
5. Log the handoff timestamp and announce the new assignment in shared context.

During transfer, clarify who is currently coordinating. Avoid a gap where the outgoing IC thinks handoff is done while the incoming person thinks they are only shadowing to prepare.

### Minimum handoff content

```text
Incident: <ID and URL>
Outgoing IC: <current coordinator>
Incoming IC: <confirmed recipient>
Effective from: <timestamp and timezone>

Current impact:
- Confirmed service/env/region/journey
- Scope unknowns

Facts and hypotheses:
- Key evidence and observation limits
- Tested hypotheses, outcomes, and open directions

Actions:
- Executed interventions and timestamps
- Verification results
- Rollback conditions or temporary changes to monitor

Assignments:
- Each open item, primary owner, and check-in time
- Pending support or access blockers

Communications:
- Latest update, owner, and next update time
- Next decision needed
```

This template is a content guide, not an Incident API payload. The effective timestamp helps future readers understand progression, especially if the outgoing IC stays on as a responder or technical helper.

The recipient should repeat back priorities and upcoming decisions to catch missing context. A simple "seen" acknowledgment is insufficient if the handoff omits a user-impacting backlog or an unverified temporary intervention.

### Technical task handoffs also close the loop

If Linh hands APM investigation over to Nam, transfer queries, inspected resources/versions, linked traces, existing results, and open hypotheses. Nam confirms acceptance, and the assignment board is updated. The IC should no longer expect updates from Linh under the old assignment.

If someone switches from IC to technical lead, update both roles. Their experience remains valuable, yet the team must know through whom coordination decisions now flow to avoid two parallel command tracks.

## 9. Operational example with clear assignments and outcomes

Suppose at 09:00, checkout production in region A sees rising failed order submissions and latency. Hanh is on call and organizes initial response.

**09:03 — Confirm IC and scope.** Hanh takes IC, noting known scope as `checkout-api`, `env:prod`, region A. Impact in other regions is unconfirmed. The incident record holds the initial signal and links to the needed dashboard.

**09:05 — Split work.** Linh takes APM investigation by endpoint/version; Phuc takes database and pool checks; Minh synthesizes technical options; Trang maintains status updates. Each confirms their task and check-in time. No config changes decided yet.

**09:12 — Clear blockers.** Phuc cannot read a set of database metrics. Hanh brings in someone with the needed data access to assist on that piece rather than letting Phuc wait silently. Linh reports the new version has higher error rates on one endpoint, though traffic sample is insufficient to conclude cause.

**09:15 — Choose mitigation.** Minh presents options with scope, risks, and verification signals. The team executes per runbook and organizational authority; the operator records timestamp and outcome. Trang updates known facts without turning the new-version hypothesis into a proven conclusion.

**09:20 — Independent verification.** Linh re-reads endpoint data and the impact owner checks user outcomes. Monitor drop is not sole proof: the team also checks pending work and scope beyond region A.

**09:30 — Rotate IC.** Hanh needs to focus on a deep-dive task. Nam receives the status brief and confirms IC as of 09:30; the IC field and assignment board are updated. Hanh continues as a responder with a specific task without keeping a second coordination track.

**After impact ends — Assign owners to remaining work.** Unfinished investigation and improvements get dedicated owners. The coordinator can scale down active responders while keeping clear who confirms investigation completion and who tracks long-term actions.

The key point in this example is that every delegation or change has explicit acceptance and updated state. Datadog provides the place to represent roles and evidence; clarity still comes from how the team confirms real ownership.

## 10. Transfer remaining work to concrete owners

After mitigating impact, teams often uncover extra work: adding metrics, fixing missing log tags, updating runbooks, or fixing deeper causes. Do not let everything default to the IC just because they coordinated the incident.

For each remaining item, record one primary owner, verifiable output, priority, and a suitable review date or deadline. "Improve observability" is too broad; "add checkout pool wait timing data and prove it correlates with traces in a known scenario" helps the assignee know the target outcome.

Datadog supports follow-ups attached to incidents and lets you capture them during response before the incident closes. They suit holding work needed post-recovery without distracting urgent response priorities. [Incident Follow-ups](https://docs.datadoghq.com/incident_response/incident_management/post_incident/follow-ups/)

A closing handoff table might look like:

| Remaining work | Primary | Expected outcome | Tracking point |
|---|---|---|---|
| Complete cause facts | Linh | Document linking error data, times, and behaviors, noting uncertainties | Linked investigation doc or postmortem |
| Fix technical limit | Phuc | Change and verification per agreed plan | Incident follow-up |
| Update runbook | Minh | Reusable detection, mitigation, and stop-condition steps | Follow-up with target doc |
| Review assignments | Nam | Clarify wait times from missing owners or permissions to improve workflow | Improvement action with owner |

Do not assign fixing every cause to whoever made the latest change. Assign based on capability, authority, and defined work scope. Cause finding must rely on system evidence, not who holds a role name.

## 11. Spot common accountability gaps

| Symptom | Gap | How to clarify |
|---|---|---|
| Multiple people ask "who is coordinating?" | IC not announced or unclear handoff | Confirm current person, update record, and effective time |
| IC cannot state overall status | Pulled into a technical branch | Split out execution role or hand off IC with full brief |
| Task assigned to a team yields no result | No primary individual accepted | Name an individual assignee and check-in time |
| Two people edit the same config | Interventions lack coordination point | Halt conflicting edits, log current state, agree execution path |
| Role assignee lacks needed permissions | Confused role with execution rights | Unblock via org access process or assign someone capable |
| Seeing many responders and assuming enough help | Participant list mistaken for task list | Match every open item to a primary owner and actual updates |
| Newcomer restarts investigation from scratch | Missing status brief or task scope | Provide existing evidence, open directions, and expected result |
| Shift ends while items stay under old owner | Unclosed handoff | Incoming person confirms, update roles/tasks, announce change |

These problems are not solved merely by adding more custom roles. Roles group responsibilities; individual tasks still need scope and outcomes. A small set of well-understood roles beats a long list participants do not understand.

When reviewing team practice, trace one task end-to-end: who assigned, who accepted, what data was used, what action ran, who read the result, and how ownership transferred. If that chain breaks, fix the specific intake or handoff point.

Before leaving a response, the coordinator should leave a state the next person can act on: current IC, impact scope, active work, primary owners, check-in times, and incomplete interventions. Good assignment turns metrics, logs, and traces into owned decisions rather than just parallel investigations.