# Workflow Automation for repeatable tasks with controlled permissions

During incident response, many tasks repeat: fetching service metadata, opening metric windows, searching related logs, gathering evidence, posting findings to incidents, or running a runbook-defined mitigation step.

Workflow Automation standardizes that sequence. Automation's value is not merely fewer clicks. A workflow must specify clearly when it runs, under which identity it runs, what it can touch, and which evidence confirms results.

This lesson covers designing repeatable tasks in Datadog with auditable permission boundaries. Two running scenarios are gathering evidence for an incident and proposing a worker-count increase within fixed limits. Resource names, thresholds, and config snippets below are study examples; they are not ready-to-import runnable workflows.

## 1. Pick tasks with clear inputs and outcomes

A workflow-ready procedure usually has:

- Inputs identifiable from a monitor, incident, or operator.
- Steps already understood via a runbook.
- Verifiable preconditions before execution.
- Confirmable outputs.
- Boundable target system scope.
- Clear error handling and escalation to human owners.

Comparing examples:

| Task | Good starting point? | What needs clarifying |
|---|---|---|
| Fetch metrics around an alert window | Yes, if query and scope are explicit | Service, env, time range |
| Post evidence summary into chosen incident | Yes, with right write permissions | Target incident and deduplication |
| Open a templated change request | Yes, if workflow is defined | Target and intake owner |
| Scale workers per runbook step | Needs extra guardrails | Scope, limits, current state, verification |
| "Auto-fix all production errors" | Too vague | Missing action criteria and boundaries |
| Replay all failed orders | Unsuitable without clear semantics | Idempotency and business side effects |

Do not start with a huge action list. Write one sentence first:

> When an incident for the selected service is declared, gather the defined evidence set over a fixed window and post one summary into that exact incident.

That sentence states trigger, scope, behavior, and outcome. It guides deciding permissions for each step.

## 2. Distinguish workflow, action, trigger, and connection

In this lesson:

| Concept | Role |
|---|---|
| Workflow | The end-to-end execution flow |
| Trigger | Event or manual action starting a run |
| Action | A single operation within the flow |
| Input | Data passed into the run |
| Output | Data or result from a step or run |
| Connection | Auth config allowing actions to access target systems |
| Run | One specific execution instance |

Datadog provides the Action Catalog for operations in Workflow Automation and App Builder. Pick actions by system and operation; field names and auth requirements depend on each action. [Action Catalog](https://docs.datadoghq.com/actions/actions_catalog/)

Do not assume every action named "get" is harmless or every action named "update" carries equal impact. Read the target object, returned payload, and real side effects.

For instance, log search mostly reads yet can expose sensitive contents in outputs. Posting a note leaves infrastructure untouched yet alters the incident record. Calling an internal HTTP endpoint can do anything that endpoint supports.

## 3. Map the permission chain of a single run

A helpful model:

```mermaid
flowchart LR
    A[Triggering user or event] --> B[Permission to run workflow]
    B --> C[Run-as identity]
    C --> D[Connection or resource access rights]
    D --> E[Credentials at target system]
    E --> F[Action on specific resource]
    F --> G[Verify and record result]
```

Not every box uses the same identity. The person clicking Run can differ from the workflow's execution identity; credentials inside a connection to a cloud or internal API also carry their own scope.

Therefore answer three separate questions for each flow:

1. Who can trigger or edit the workflow?
2. Which Datadog identity does the run use?
3. Which credentials does the target system receive, and what do they allow?

A common mistake is checking only the first question. Permission to click Run can turn into permission to execute a workflow holding much broader authority than the caller holds directly.

Another mistake is setting tight Datadog permissions while pointing to an over-privileged connection at the target system. Canvas filters do not replace enforcement policies on the target system itself.

## 4. Understand Run as and permissions on workflow assets

Datadog supports Run as Owner, Initiator, or Service Account. Initiator uses the caller's identity and requires triggers with an end user; Owner and Service Account use those respective fixed identities. Run as is chosen under Settings → Edit permissions. Workflows have Viewer, Runner, Editor permissions; connections have Viewer, Resolver, Editor. Resolve includes fetching the connection and related secrets. For service accounts, docs state `workflows_run`, `connections_resolve`, and Resolver on used connections are required. [Access and Authentication](https://docs.datadoghq.com/actions/workflows/access_and_auth/)

From this model, choose identities to fit task needs:

| Design need | Option to consider | What to verify in live env |
|---|---|---|
| Manual run using personal rights | Initiator | Supported trigger, resources and connections the user may access |
| Shared team task, stable across staff changes | Dedicated service account | Appropriately scoped roles and credentials |
| Testing task under author's rights | Owner if fitting | Could it accidentally use broader rights than intended? |
| Event-triggered run without user | Trigger-compatible identity | Do not assume a human initiator exists |

This table guides selection, not a mandatory rule for all workflows.

Notably, Initiator does not automatically turn an external API call into a request authenticated as that person's personal account. Check the connection and how the action authenticates at the target system. If multiple people share one permitted connection, the target may still see the same service identity.

With Owner or service accounts, authorizing runners must mean letting them run a published procedure within controlled input bounds—never becoming an arbitrary API proxy.

## 5. Design permissions from an action inventory

Before granting permissions, tabulate the evidence-gathering workflow:

| Step | Needed operation | Target | Permissions NOT needed for step |
|---|---|---|---|
| Read incident | Fetch incident context | Identified incident | Edit all incident properties |
| Fetch metrics | Read preset series | Standardized service and window | Edit monitors or dashboards |
| Search logs | Read bounded result set | Relevant log source | Alter pipelines or retention |
| Fetch deploy info | Read metadata | Selected deploy source | Deploy new releases |
| Write summary | Post templated content | Target incident or doc | Modify infrastructure |
| Log run outcome | Save status and links | Operations record | Dump secrets or raw payloads |

This is an example requirement model. Concrete permission names must be checked against actions, RBAC, and target systems. Not every platform offers granularity matching every row.

If an API only grants broader permissions than desired, record that limitation. You may need separate connections, separate environments, a scoped intermediary endpoint, or a different design. Never claim "scoped to incident" just because a query passes an incident ID if permissions do not enforce it.

Edit permissions on workflows are also sensitive. Anyone able to edit can swap actions, connections, destinations, or validation logic. Restricting who can run while letting too many edit still fails to keep workflow boundaries stable.

## 6. Separate connections by purpose

Connections apply when dedicated credentials are needed for actions or custom APIs. Datadog recommends granting only needed permissions and using separate appropriately scoped connections per purpose. [Connections](https://docs.datadoghq.com/actions/connections/)

In the study scenario, design:

```text
Connection A:
Read telemetry and metadata for investigation.

Connection B:
Write summary entries to chosen target tools.

Connection C:
Execute bounded worker actions in test environment.
```

Names A, B, and C illustrate separation of purpose. Some actions use integration credentials instead of standalone connections; inspect actual configurations.

A log-reading connection needs no worker-scaling rights. A staging testing connection should not default to touching production.

Never pass secrets via regular workflow inputs or print them into outputs to inspect actions. Pass only needed business inputs; credentials belong inside proper auth mechanisms.

If credentials rotate or expire, the workflow should clearly report which step cannot proceed. Never fall back to a broader-scoped connection just to make a run pass.

## 7. Validate and normalize inputs before touching targets

Triggers supply data that still needs validation. A field inside a monitor message does not become authorization just because the workflow received it.

Illustrative input contract:

```json
{
  "incident_id": "incident-example",
  "service": "queue-worker",
  "environment": "staging",
  "region": "region-a",
  "window_start": "2026-11-29T10:00:00Z",
  "window_end": "2026-11-29T10:15:00Z",
  "operation": "collect_evidence"
}
```

This is a lesson-proposed contract, not a Datadog API schema.

Checks to include:

| Field | Design check |
|---|---|
| Incident ID | Exists and belongs to expected workflow? |
| Service | On the allowlist of services this workflow serves? |
| Environment | Permitted value for this workflow version? |
| Region | Within supported scope? |
| Time range | Valid, non-inverted, not overly wide? |
| Operation | In defined task list, not arbitrary command? |
| Target | Mapped from trusted config rather than freeform URL? |

If an input requests production while the workflow is strictly for staging, reject before any mutating action. Do not switch to a production connection or skip checks because "the incident is urgent."

Datadog supports input/output parameters and context variables to pass data between steps. When configuring, pick variables from the live context shown by the editor; do not assume every trigger shares identical data paths. [Variables and parameters](https://docs.datadoghq.com/actions/workflows/variables/)

## 8. Prevent inputs from becoming arbitrary commands

A bounded workflow loses its bounds if it accepts inputs such as:

```text
api_url = any URL
http_method = any method
body = any payload
command = any command
connection_name = any connection
```

If the goal is gathering evidence, callers do not need to supply full HTTP requests.

A better design accepts structured intent:

```text
operation = collect_evidence
service = queue-worker
environment = staging
region = region-a
```

Then map that to preconfigured targets, preset queries, and connections. Input values only select within the designed workflow bounds.

Likewise, a "scale worker" branch should accept a bounded desired count or preset choice rather than a script string from a monitor.

Never concatenate raw input strings into shell commands or sensitive queries. For internal HTTP calls, the server endpoint should re-verify target objects and permissions. Workflow validation normalizes inputs; target-system policies enforce permission boundaries.

## 9. First flow: automated evidence collection

Start with an investigation task that has clear outputs:

```mermaid
flowchart TD
    A[Incident or manual request] --> B[Normalize inputs]
    B --> C{Scope valid?}
    C -->|No| D[Log rejection reason]
    C -->|Yes| E[Read incident context]
    E --> F[Fetch preset metrics]
    F --> G[Search bounded logs]
    G --> H[Fetch related changes]
    H --> I[Build summary]
    I --> J[Write to target incident]
    J --> K[Return run ID and links]
```

A useful summary:

```text
Service: queue-worker
Environment: staging
Window: 10:00–10:15 UTC

Observations:
- Incoming and completed job rates.
- Queue depth and oldest task age.
- Error groups found within query scope.
- Changes near symptom time, if data source available.

Evidence:
- Graph links with fixed time ranges.
- Log view links with chosen filters.
- Specific change links.

Limitations:
- Missing data sources or failed read steps.
- No root cause concluded and no infrastructure changed.
```

If the log step fails while metrics succeed, the summary must state that explicitly. Do not write "no errors" for a step that failed to read data.

An evidence-gathering workflow still writes to an incident or doc. Grant that write permission deliberately instead of labeling the whole workflow read-only.

## 10. Choose triggers matching where assistance is needed

Datadog can trigger workflows manually, from monitors, dashboards, and incidents; a workflow can support multiple triggers. Triggers without an end user, such as schedules or webhooks, require Owner or service account. [Trigger a workflow](https://docs.datadoghq.com/actions/workflows/trigger/)

For investigation tasks, options include:

| Trigger | Fits when | What to check |
|---|---|---|
| Manual | On-call selects right service and window | Are inputs validated and complete? |
| Monitor | Repeated, well-understood alert type | Which groups and transitions should trigger? |
| Incident | Want evidence attached to active record | Avoid re-triggering on its own posted notes |
| Dashboard | Operator already viewing context | Do not confuse display filters with execution rights |
| Schedule | Standardized periodic task | Should it run when no incident exists? |

Do not start by wiring an infra-mutating workflow to every monitor. Pick one trigger and scope first to observe frequency, inputs, and outputs.

In particular, an incident update written by a workflow can satisfy another trigger condition. Design so "incident updated" never loops on itself.

## 11. Limit the blast radius of a mutating flow

Once the investigation flow is stable, design a mutating flow in the learning environment.

Example: `queue-worker` has 12 workers and needs scaling to 14 per runbook when backlog grows and dependency capacity allows.

Illustrative design bounds:

```text
Single service: queue-worker
Environment: staging
Region: region-a
Operation: set desired worker count
Per-run limit: increase by at most 2 workers
Total cap: never exceed 18 workers
Precondition: current state read and confirmed
Cooldown between actions: per defined policy
Verification outcome: workers ready and backlog trending appropriately
```

These limits are policies set by the example, not features Datadog enforces automatically just because they are written in a description.

Translate them into effective checks: workflow logic, intermediary APIs, target permissions, or coordination locks. If the platform lacks a constraint, state that clearly instead of treating a canvas comment as an enforcement guardrail.

## 12. Build a concrete plan before the mutating step

A change step needs a plan clear enough to inspect:

```json
{
  "operation": "set_worker_count",
  "service": "queue-worker",
  "environment": "staging",
  "region": "region-a",
  "resource_id": "worker-group-example",
  "observed_count": 12,
  "desired_count": 14,
  "maximum_allowed_count": 18,
  "reason": "Backlog exceeded test runbook threshold",
  "incident_id": "incident-example",
  "plan_revision": "plan-example-1"
}
```

This is illustrative plan data, not a payload for a specific scaling API.

The plan must show:

- Exact target resource.
- Observed current state.
- Intended post-action value.
- Scope and bounds.
- Reason for picking that step.
- How results will be verified.
- Stop or escalation conditions.

Avoid writing just "scale service," which hides which resource, how much, and under whose identity.

If policy requires human decision before mutating, present this exact plan. Reviewers should approve concrete actions, not a vague "allow auto-remediation."

## 13. Place human decisions where policy requires them

Not every workflow needs an approval step on every run. Evidence collection inside authorized bounds can run automatically. For mutating steps, pick decision gates matching impact and team policy.

Levels you can design:

| Level | Behavior | Example |
|---|---|---|
| Gather | Read and summarize within set scope | Pull metrics, logs, changes |
| Propose | Produce plan without mutating | Propose scaling 12 to 14 workers |
| Human decision | Execute after role-appropriate approval | Intervention needing context check |
| Bounded automatic | Execute when all preconditions are standardized and permitted | Repeated task verified in operations |

When using interactive steps or change-management systems, verify supported actions, approver identities, rejection states, and timeouts per live integration. Do not treat a casual "OK" in chat as a valid approval.

A decision request should include:

```text
Incident and service:
Resource, environment, region:
Freshly read state:
Desired change:
Limits:
Evidence:
Executing identity:
Verification plan:
Plan expiration time per policy:
```

Approvals must bind to the exact plan. Changing 12→14 into 12→18 makes a different plan needing fresh review, never silently reusing an old approval.

Approval mechanisms carry specific semantics. For instance, with a feature-flag change action requiring approval, Datadog docs explain the action may create a suggested change and return an error with a review link; the workflow does not auto-resume after approval is granted. [Feature Flags and Workflow Automation](https://docs.datadoghq.com/feature_flags/concepts/workflow_automation/)

This example shows "approval granted" and "workflow auto-resumes" are two separate things to verify per action.

## 14. Re-check state right before writing

Time passes between reading state, building a plan, and executing. Meanwhile an autoscaler or another engineer may have changed worker count.

Scenario:

```text
10:00:00 — Workflow reads 12 workers.
10:00:10 — Builds plan 12→14.
10:01:00 — Another system scales up to 16.
10:01:20 — Workflow prepares to execute stale plan.
```

Blindly setting 14 without re-checking would unintentionally scale down resources.

Before a mutating action:

1. Confirm target is still right.
2. Confirm incident and symptom remain relevant.
3. Read or verify current state.
4. Check version, revision, or optimistic concurrency condition if supported by the API.
5. If state drifted from the plan, stop and re-evaluate.

A "read then write" pair still has a race window. When targets support conditional updates by revision, use them. Otherwise use proper execution-side coordination instead of calling two separate calls an atomic transaction.

Bounds must be enforced at execution time, not solely at workflow start. The longer a plan waits, the more likely context shifts.

## 15. Prevent duplicate runs and design idempotent actions

A monitor can emit multiple alerts. On-call might click Run twice. A step might retry after timing out. Design assuming requests can arrive more than once.

Three distinct problems:

| Issue | Example | Mechanism to consider |
|---|---|---|
| Duplicate triggers | Same alert spawns two runs | Deduplication key by event and scope |
| Concurrent runs | Two runs edit same resource | Coordination or per-resource lock |
| Retried action | Request times out and resends | Idempotency or target state check |

A design lock key could combine:

```text
incident + service + environment + region + operation + plan_revision
```

Do not key solely on service if distinct valid tasks must run independently. Nor should you use a fresh run ID as the dedup key for the same intent, since every run gets a new ID.

Setting desired state "worker count = 14" is usually easier to reason about under retries than "add 2." Even then, it is only safe in the right context; stale-state checks from the prior section still apply.

When using idempotency keys or locks, verify which system stores and enforces them. Never assume Datadog automatically provides exactly-once semantics for every external action.

Track state clearly enough to answer:

```text
Not started.
In progress.
Confirmed succeeded.
Known failed.
Outcome unknown; re-read target system.
```

The "unknown" state is vital when a request may have been accepted while the response dropped.

## 16. Configure retries according to operation semantics

Datadog supports configuring Interval and Max retries per step, plus an optional error path. Without an error path, the workflow ends once retries exhaust. [Error handling](https://docs.datadoghq.com/actions/workflows/build/)

Retry config must match error kind and side effects:

| Scenario | Design handling |
|---|---|
| Transient metric read failure | Bounded retry over same window |
| API returns rate limit | Respect API guidance and back off appropriately |
| Invalid input | Fail on input; do not resend identical bad data endlessly |
| Insufficient permissions | Log failing action and identity; never auto-escalate rights |
| Timeout after mutating request | Check real target state before deciding to resend |
| Note posted but response lost | Look up markers to avoid duplicate posts |
| Async job accepted | Poll job status instead of re-calling creation |

For actions with side effects, "client-side error" does not mean "target system did nothing."

A useful error path must:

- Record which step failed.
- Keep target and run ID.
- Distinguish definite failure from unknown outcome.
- State changes that may already have occurred.
- Route follow-up checks to configured operational channels.

Never collapse every error into one "workflow failed" note if responders still need to know whether infrastructure changed.

## 17. Distinguish action success from operational success

An API returning "accepted" may mean only the request entered a queue. New workers might still be booting; backlog might not have shrunk yet.

A worker-scaling flow needs verification steps:

```text
Send set-worker-count request
→ confirm request accepted
→ watch resource status
→ confirm workers ready
→ observe processing rate and backlog
→ log outcomes alongside limits
```

Illustrative criteria:

| Result layer | Question |
|---|---|
| Action | Did the API accept and return a valid response? |
| Resource | Did actual worker count reach desired value? |
| Health | Are workers ready without startup errors? |
| System | Did throughput rise and can dependencies sustain load? |
| User | Are tasks finishing within expected time? |

If scaling workers turns the database into a bottleneck, do not keep scaling upward endlessly just because backlog stays high. Revisit the runbook's preconditions.

Never auto-close an incident just because the final workflow step succeeded. A calibrated entry reads:

> Worker scaling action completed and ready workers reached 14. Backlog is draining within the observation window. Not all older tasks confirmed in terminal state yet.

That conclusion preserves the boundary between automating a step and confirming recovery.

## 18. Build incrementally in the UI with a small scope

Start from a blueprint or blank workflow. In the builder, add triggers, steps, and map inputs using run context. [Build workflows](https://docs.datadoghq.com/actions/workflows/build/)

Suggested practice sequence:

1. Name it clearly with task, service, and environment.
2. Document owner and purpose.
3. Pick appropriate Run as identity.
4. Add a manual trigger first for learning tests.
5. Add input normalization and validation.
6. Add one data-reading step.
7. Add a structured output step.
8. Verify outputs and actual permissions.
9. Only then add a bounded mutating branch if within permitted scope.

A blueprint is a structural starting point, not proof that permissions, targets, and notifications fit your organization.

When mapping variables, rely on fields the actual trigger emits. Incident inputs and monitor inputs may need normalizing into one shared contract before sharing downstream steps.

## 19. Understand test, draft, and publish accurately

Datadog allows testing individual steps with mock outputs from prior steps; branching and logic actions have limits on standalone testing. Run History shows inputs, outputs, execution context, and step error messages. [Test and debug](https://docs.datadoghq.com/actions/workflows/test_and_debug/)

Key point for exercise design: testing an action can truly call the target system. Passing test inputs does not automatically create a simulated sandbox.

For published workflows, edits create a draft; drafts do not alter the live version until Publish Changes. Yet drafts still execute configured steps like a normal workflow. Scheduled and triggered workflows require publishing to auto-trigger. [Publish and drafts](https://docs.datadoghq.com/actions/workflows/build/)

Therefore distinguish:

| Concept | What can be inferred | What must NOT be assumed |
|---|---|---|
| Draft | Edits have not replaced live version | Actions have zero side effects |
| Test step | Runs check on selected step | Simulated only, no real API calls |
| Test input | Supplied test payload | Credentials are disabled |
| Unpublished | Will not auto-trigger per publish rules | Cannot run from editor |
| Team-built dry-run | Can return a plan if logic enforces it | Adding a boolean alone blocks write actions |

If dry-run is needed, implement an effective branch: validate inputs, read state, output plan, then stop before any writes or out-of-scope mutations. For side-effecting branches, use dedicated test targets and credentials.

A `dry_run=true` input only means something when every execution path genuinely honors it.

## 20. Test failure and off-happy paths

A workflow with write rights must be tested for rejections and errors inside a permitted environment.

| Test case | Expected design outcome |
|---|---|
| Valid collection input | Builds accurate summary and links |
| Disallowed environment | Stops prior to mutating action |
| Missing required incident ID | Clear error; does not update wrong record |
| Unlisted URL or operation | Rejects; never calls arbitrary endpoints |
| Resource changed after planning | Re-evaluates per policy |
| Two requests for same plan | Deduplication mechanism behaves as designed |
| Mutating request times out | Re-reads state; avoids blind resend |
| Connection lacks permissions | Reports failing step accurately; never upgrades rights |
| One telemetry source lacks data | Summary explicitly flags missing source |
| Verification step fails | Never logs "recovered" |
| Approval rejected or expired | Skips decision-gated mutating branch |
| Final note-post fails after infra changed | Output reflects infra changed plus logging failure |

No need to simulate every Internet failure. Pick cases able to breach permission boundaries, repeat side effects, or mislead operators on outcomes.

Test logs should record target used, identity, which actions actually fired, and outcomes. That separates "logic generated a good plan" from "flow has accurate permissions and credentials."

## 21. Monitor workflows as operational components

Datadog provides a Workflows Overview dashboard and Audit Trail for workflow edits/runs. Documented metrics include `datadog.workflows.executions.started` and `datadog.workflows.executions.completed`. [Track workflows](https://docs.datadoghq.com/actions/workflows/track/)

A team observability set can watch:

- Run counts by trigger source and task.
- Failure rates and most-failing steps.
- Latency from trigger to outcome.
- Rejections due to invalid input or scope.
- Unknown outcomes needing human inspection.
- Duplicate actions prevented as designed.
- Share of actions with confirmed post-action operational verification.

These metrics are design suggestions. Do not assume all exist with these exact names; inspect real metrics and outputs before building monitors.

In run records, keep identifiers for traceability:

```text
Workflow and configuration version used.
Run ID.
Trigger source.
Executing identity.
Target incident and resource.
Plan and related approvals, if any.
Action timestamps and verification outcomes.
```

Never place secrets into outputs or logs just to make records fuller. Run History aids debugging, yet who holds permission to view run data must factor into what goes into inputs/outputs.

Run IDs belong in detail links; avoid tagging every custom metric with every run ID.

## 22. Tie outcomes back into the incident record

A response-assisting workflow should leave a clear story:

```text
Task:
Evidence gathering or defined intervention.

Trigger:
Source and firing timestamp.

Scope:
Service, environment, region, resource.

Identity:
Executing identity and configured connection, no secrets.

Outcome:
Which steps completed, failed, or ended unknown.

Verification:
Post-action resource state and data.

Links:
Run History, evidence, changes, or plans.

Remaining:
What the incoming responder must check.
```

With Incident Automations, Datadog docs describe runs appearing on the timeline with name, timestamp, detail link, and status. That is an Incident Management integration flow; do not assume every workflow triggered elsewhere automatically posts full explanatory text into incidents. [Incident Automations](https://docs.datadoghq.com/incident_response/incident_management/setup_and_configuration/automations/)

When using standard workflows, design an explicit incident-linking step. Avoid loops where a workflow posts an incident update, that update retriggers the same workflow, and posting repeats.

A passing run without a readable summary still wastes on-call time. Final content should describe operational outcomes, not just technical action names.

## 23. Roll out progressively by scope

A rollout path can follow:

| Phase | Scope |
|---|---|
| Trial | Fixed inputs, test targets, read and plan only |
| Live collection | Selected incident sources, appropriate read and record-write rights |
| Controlled manual intervention | Operator manually triggers one bounded task |
| Bounded automatic | Verified triggers and conditions for one explicit scope |
| Expansion | Add services or environments after re-auditing rights and behavior |

Every expansion requires reviewing connections, targets, permissions, and run frequency. Passing on staging does not prove production safety.

Define how to halt auto-triggers and fall back to manual runbooks. Stopping triggers does not undo an already-sent external action; an issued request may keep running on the target system.

When cancelling a run, confirm real action status before concluding. Cancelling orchestration and rolling back impact are two different operations.

Treat workflow edits to permissions, targets, and actions as seriously as production code changes. One small connection tweak can change which account or infrastructure scope gets touched.

## 24. Control run frequency and execution cost

A click-saving workflow can generate significant load if triggers loop or queries are too wide.

Examples causing high run counts:

- Multi-group monitors.
- Repeated notifications per policy.
- Rapidly updating incidents.
- Failed runs generating events that trigger new runs.
- Multiple responders triggering the same task unaware of existing runs.

Control via trigger scoping, deduplication logic, query time bounds, and shared output records. For collection, prefer targeted preset queries over pulling a full day's logs.

Workflow Automation billing depends on workflow run counts and trigger types under current pricing rules; check your organization's billing policies before scaling usage. [Workflow Automation billing](https://docs.datadoghq.com/account_management/billing/workflow_automation/)

Do not infer cost purely from step count on the canvas. Runs also trigger work in target systems—queries, provisioned resources, or added workers.

Tag or document service, team, environment, and purpose per team conventions so everyone knows who owns each workflow and what value it delivers.

## 25. When target systems sit inside private networks

If actions must hit private resources, execution paths must match network architecture. Datadog provides Execution Policies for private actions and Slack actions to control who runs which actions where. [Execution Policies](https://docs.datadoghq.com/actions/execution_policies/)

Do not assume every workflow needs a Private Action Runner. Add one only when network access, credentials, or execution models require it.

For private systems, clarify:

- Which actions need internal network access.
- Which runner or endpoint executes them.
- Which credentials are used.
- Who can edit or pick execution paths.
- Whether the target system re-validates targets and operations.
- Where logs land when a component fails.

Moving an action into an internal network does not make it least-privilege. Align Datadog permissions with runner, endpoint, and target-system permissions.

## 26. Exercise: automate one task first

Run inside a permitted learning environment using test credentials and resources.

### Step 1: Pick a collection task

For example, collect `queue-worker` metrics and log views over a 15-minute window. Write inputs, outputs, and data sources.

### Step 2: Build a permission table

For each action, identify Datadog identity, connection or integration credentials, and target-system operation. Mark clearly which steps read and which write.

### Step 3: Define the input contract

Constrain service, env, region, operation, and time range. Map targets from trusted configs.

### Step 4: Build the collection flow

Create the workflow, map trigger context, read data, and return a summary. If writing to a test incident, verify the right record and prevent duplicate posts.

### Step 5: Test rejection cases

Pass a bad environment, missing input, or unlisted operation. Confirm the flow stops before unauthorized steps.

### Step 6: Design the mutating branch as a plan

Describe 12→14 workers, bounds, and verification plan. If lacking permissions or environment to execute, the exercise deliverable can stop at a concrete plan; never attach broader credentials just to bypass limits.

### Step 7: Check error handling

Pick one read failure and one unknown-outcome scenario to design error paths. Explain how retries avoid duplicate side effects.

### Step 8: Write an outcome note

Link run, inputs, scope, and observations. Distinguish step success from verified operational outcomes.

Exercise deliverables include contract, permission table, flow diagram, tested case outputs, and one readable summary.

## 27. Design smells needing correction

| Smell | Issue to fix |
|---|---|
| One connection shared across all tasks and environments | Hard to bound credential scope |
| Callers allowed to supply arbitrary URLs or commands | Workflow can become an unintended execution gateway |
| Checking only who can click Run | Execution identity remains unexamined |
| Letting everyone edit high-privilege workflows | Logic and data flows can be altered |
| Retrying all errors identically | Can repeat side effects or mask permission failures |
| Not re-reading state before mutating | Can apply stale plans |
| Treating drafts as dry-runs | Can hit live actions while testing |
| Auto-marking "incident resolved" when step succeeds | User impact remains unverified |
| Logging only "failed" | Unclear whether target resources changed |
| Unknown workflow owner | Hard to maintain credentials, logic, and runbooks |
| Noisy triggers spawning identical runs | Increases load, cost, and record clutter |

A permission-controlled workflow must preserve the link among intent, inputs, identity, and target resources. When errors occur or context shifts, it must produce an outcome clear enough for operators to continue rather than blindly retrying until a green state appears.