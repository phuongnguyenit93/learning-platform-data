# Setting Stop Points and Handling Unexpected Results

An operating procedure typically consists of multiple interdependent steps: verifying conditions, changing configuration, deploying, verifying, shifting traffic, and handing off. Each step can affect production differently. If the executor continues down a command list even though the latest result differed from expectations, a minor deviation can escalate into an outage, data loss, or loss of rollback capability.

A safe procedure must pre-define **stop points**, expected results at each step, conditions permitting continuation, and how to handle actual observations that diverge from plan. Stop points create an opportunity to verify state before taking the next action. When a deviation occurs, operators must preserve evidence, contain impact, assess state, and choose to continue, hold, abort, or recover within their authority.

In Operational Readiness Review (ORR), teams must demonstrate that runbooks include risk-appropriate stop points, clear go/no-go criteria, accountable decision makers, and response plans when outcomes deviate from expectations.

## 1. What Is a Stop Point in an Operating Procedure?

A stop point is a pre-defined boundary where the executor must pause the sequence of operations to inspect state and decide whether to proceed. Stop points may appear:

- Before a high-impact or hard-to-reverse action.
- After a change to verify the system reached the desired state.
- Before expanding scope to more instances, regions, or tenants.
- Before shifting traffic or enabling features for users.
- After detecting metrics, outputs, or states diverging from expectations.
- Before closing a change and handing off to on-call.

A stop point is not merely a line saying "double-check." It must specify:

1. Which step the executor must stop at.
2. Which state or evidence to observe.
3. Which results count as passing.
4. Which results require holding state or halting changes.
5. Who holds authority to continue, roll back, or escalate.
6. Wait duration and what to do if verification fails or cannot complete.

A good stop point turns a long procedure into small, verifiable stages. Executors never have to guess whether a new alert is serious enough to stop.

## 2. Distinguishing Checkpoints, Stop Points, and Rollback Boundaries

These related concepts serve different purposes:

| Concept | Purpose | Example |
|---|---|---|
| Checkpoint | Record state or evidence at a milestone | Log migration version and processed record count |
| Stop point / hold point | Force a pause to assess before proceeding | Wait to confirm health and error rate after canary |
| Rollback boundary | Milestone beyond which returning to prior state is unsafe or unfeasible | After dropping an old column or emitting incompatible events |
| Go/no-go gate | Formal decision permitting progression to the next phase | Approve expanding rollout from 5% to 50% traffic |

Checkpoints provide information; stop points mandate verification actions; rollback boundaries mark recovery limits; go/no-go gates record authorization. A single milestone can act as both a checkpoint and a stop point.

Runbooks must clearly flag steps that are destructive or cross a rollback boundary. Never allow executors to cross a rollback boundary simply because the preceding command returned exit code 0.

## 3. Designing Stop Points by Risk

Not every step needs manual approval. Stop points should concentrate where impact could be significant or where state is hard to observe.

Evaluation factors:

- Impact on users and SLIs/SLOs.
- Number of affected instances, regions, tenants, or data records.
- Reversibility and recovery time.
- Risk of data loss or corruption.
- Degree of external system dependency.
- Ability to detect errors before impact spreads.
- Certainty of operation outcomes.
- Required permissions and availability of a second reviewer.

| Risk Level | Example | Stop Point Control |
|---|---|---|
| Low | Changing an internal dashboard unrelated to paging | Automated check and evidence logging |
| Medium | Restarting a stateless worker | Verify health, backlog, and error rate post-restart |
| High | Shifting traffic, altering database config, or rotating certificates broadly | Hold point, independent reviewer, and rollback criteria |
| Very High | Destructive migrations, broad access changes, or irreversible data operations | Approved go/no-go gate, verified recovery, and accountable owner |

Classification must reflect actual system impact. A short command can carry high risk if it deletes data or alters routing across all of production.

## 4. Defining Expected Results Before Running Commands

Deviations cannot be detected if the procedure fails to describe the target state. Each critical step should document:

- Operation objective.
- Scope of affected resources.
- Pre-operation state.
- Expected post-operation state.
- Convergence wait window.
- Data sources used for verification.
- Acceptance thresholds and stop thresholds.
- Conditions permitting the next step.

For example, instead of writing "restart worker and check stability," a runbook should state: new workers must be Ready within 3 minutes; consumer lag must not climb continuously; zero duplicate processing; healthy worker count meets minimum; error rates and task failures stay within baseline.

Thresholds must align with baselines, SLOs, and workload characteristics. Never apply a single universal number to every service. If baselines or safe thresholds are unknown, explicitly note limits and require authorized assessment before changing production.

## 5. Distinguishing Success, Warnings, and Deviations

A command can succeed at the tool level while failing the operational goal. For instance, a deployment controller accepts a manifest yet new pods stay `NotReady`; a migration command finishes yet record counts mismatch; a health endpoint returns 200 yet business transactions fail.

Classify results as:

| Outcome | Indicators | Action |
|---|---|---|
| Expected success | Output and actual state fall within defined criteria | Log evidence and advance to next checkpoint |
| Acceptable variance | Minor anticipated discrepancy within bounds | Record, monitor, and continue if permitted by runbook |
| Warning / degraded | System still serves traffic, but a metric degrades or condition is only partly met | Hold, assess impact, and decide per criteria |
| Unexpected but contained | Output differs from expectations, scope is contained with no spreading impact | Stop procedure sequence, preserve state, and investigate |
| Failure / unsafe state | Operation fails or state poses harm | Halt, trigger recovery plan, and escalate |
| Unknown | Insufficient evidence to tell whether operation succeeded or side effects occurred | Do not blindly repeat commands; verify state before next action |

The `Unknown` state must be treated as a distinct operational state. A client timeout does not prove the server failed to execute the operation. Re-sending a resource-creation or payment command can cause duplicates if the first attempt succeeded.

## 6. Decisions After a Stop Point

When outcomes deviate from expectations, operators must select one of the options permitted by the runbook:

- **Continue:** proceed when variance falls within accepted bounds and downstream conditions remain valid.
- **Hold / pause:** keep current state, stop expanding changes, await further evidence or authorized decision.
- **Abort:** stop unstarted work or cancel the plan if no state requiring recovery has been altered.
- **Rollback:** return to the prior state when compatibility and recovery are verified.
- **Roll forward:** fix current state via a new change when rollback is unsafe or impossible.
- **Escalate:** transfer the decision to the Service Owner, Incident Commander, change approver, or dependency specialist.

Not every deviation calls for rollback. If a migration already wrote new data unreadable by old code, rolling back the binary can worsen the outage. If a command outcome is unknown, the right action may be to hold and inspect state rather than re-running.

## 7. Procedure for Handling Unexpected Results

A general workflow applies across deployments, maintenance, migrations, and recovery actions:

1. **Stop at the defined point:** do not automatically run the next step.
2. **Preserve state:** do not delete logs, reset data, or run ad-hoc fixes before understanding the deviation.
3. **Record time and scope:** identify affected service, region, workload, version, and users.
4. **Collect evidence:** store command, non-sensitive parameters, exit code, outputs, events, logs, metrics, traces, and resource states.
5. **Classify outcome:** expected success, acceptable variance, degraded, failure, or unknown.
6. **Assess impact:** check SLIs, business flows, data integrity, and dependencies.
7. **Select option:** continue, hold, abort, roll back, roll forward, or escalate within authority.
8. **Verify before acting next:** check preconditions and approvals if needed.
9. **Execute step by step under control:** after each critical step, return to checkpoints to verify.
10. **Record decisions and hand off:** log actor, rationale, evidence, final state, and action items.

If signs of data loss, unauthorized access, or spreading impact appear, activate incident/security processes per the corresponding runbook. Do not wait to finish a standard change workflow before reporting an incident.

## 8. When Must You Stop Immediately?

Runbooks need explicit immediate stop conditions. Examples:

- Error rate, latency, or saturation crosses defined thresholds.
- Business success rate drops or business data skews.
- Ready instance count falls below minimum.
- Replica lag, queue lag, or backlog climbs continuously.
- Migration lock duration exceeds limits or resources approach exhaustion.
- Independent health checks fail.
- Security errors, anomalous access, or secret exposures occur.
- Output shows resources, tenants, or regions outside expected scope.
- Unable to determine whether a command committed.
- Required evidence is missing or telemetry is unreliable.

Each stop condition should map to a concrete action: pause rollout expansion, halt new task dispatch, hold traffic at current ratio, lock contract steps, or transition to incident response.

Do not write vague conditions like "stop if system looks unstable." Specify signals, measurement windows, thresholds, and escalation recipients.

## 9. Holding Safely During Investigation

Holding means keeping the change in its current state to avoid complicating the situation. Holding does not mean abandoning the service.

While on hold:

- Halt subsequent steps or stop widening rollout scope.
- Keep serving components running if that state is safe.
- Do not release resources or delete data needed for investigation.
- Ensure on-call staff still receive critical alerts.
- Explicitly assign who owns the investigation.
- Set the next review time and exit criteria for the hold.
- Monitor SLIs, business metrics, and dependencies while waiting.

If current state cannot be held safely, transition to mitigation or recovery per runbook. For example, a failing canary may require shifting traffic back to the stable version; a migration holding locks may require cancellation via a tested database procedure.

## 10. Verifying State Before Retrying a Command

Retries are safe only when prior execution is known not to have caused side effects or idempotency is guaranteed.

Before re-running:

1. Check whether the command returned a timeout or a clear failure.
2. Query target resource state via API or destination system.
3. Look up operation ID, request ID, or idempotency key.
4. Determine whether the operation could have committed even though the client missed the response.
5. Check whether another execution is running the same task.
6. Retry only if current state and policy permit.

For resource-creation commands, use stable names or idempotency keys and check if the resource already exists. For database migrations, inspect schema history and transaction state. For payments or external APIs, query status by business reference before resending.

Never use unbounded automatic retries for operations with side effects. If state cannot be determined, remain in `Unknown` and escalate.

## 11. Deciding Between Rollback and Roll Forward

Rollback is appropriate only when the prior version operates cleanly against current schema, data, configuration, and dependencies. Before rolling back, verify:

- Which changes have already been applied?
- Was new data written in a new format?
- Were new events or messages published?
- Did irreversible external side effects occur?
- Does the old schema still exist and remain compatible?
- Will rollback drop new transactions?
- Are backup/recovery points and RPO/RTO appropriate?

Roll forward is typically appropriate when state has crossed a rollback boundary or data cannot safely revert. The team then releases a fix moving the system to a valid state.

Do not roll back solely because a release has bugs without confirming compatibility. Decisions must rely on actual state and authorized approvers.

## 12. Setting Stop Points Before Irreversible Operations

Actions such as dropping columns, deleting data, rotating keys, revoking certificates, transferring ownership, or broadly altering routing require a hold point prior to execution.

At the hold point, verify:

- Correct environment and resource scope.
- Correct artifact, version, or target object.
- Valid backup or recovery path.
- Readiness of dependencies and consumers.
- Independent reviewer separate from the executor if required by policy.
- Stop conditions and rollback boundaries understood.
- Actual command matches the approved plan.
- Post-operation verification methods exist.

For destructive operations, perform double verification at both command and target levels. For example, before deleting a resource, display its ID, environment, owner, and dependencies rather than relying on an easily confused short name.

## 13. Unexpected Results During Deployment

For example, a release rolls out to 10% traffic, but p95 latency doubles and payment success drops.

At the stop point:

1. Do not increase traffic to 50%.
2. Record release ID, artifact digest, region, route, and start time.
3. Compare canary against baseline and traffic still on the old version.
4. Inspect traces to pinpoint slow dependencies or operations.
5. Determine whether data errors or irreversible side effects occurred.
6. If rollback is safe, shift traffic back to the prior version per runbook.
7. If rollback is unsafe, hold rollout and coordinate a fix/roll forward.
8. Verify SLI and business metric recovery before closing the change.

Do not treat `Pod Ready` or `deployment complete` as proof of release success. Verify business flows and user signals.

## 14. Unexpected Results During Database Migration

A migration adds an index to a large table, yet lock wait exceeds thresholds, replication lag climbs, and query latency begins degrading.

The runbook must pre-define:

- Lock wait or lag thresholds forcing the migration to pause.
- How to determine whether DDL can cancel safely or is in an indeterminate state.
- How to check whether the index was created completely.
- How to handle a partially built index per the specific database engine.
- Conditions for resuming or running a new migration.
- Who holds authority to decide continuation within the change window.

Operators must not kill processes arbitrarily while the database handles DDL or transactions. Use database engine semantics and tools, inspecting catalogs and logs before retrying.

After stopping, verify service SLIs, replication health, and query plans. If users are already impacted, open an incident alongside the change record.

## 15. Unexpected Results During Backup and Restore

A restore rehearsal may report success yet recover data missing a time slice, or the application may fail to start due to schema/config mismatches.

Stop points must verify:

- Backup set and recovery point match the intended source.
- Timestamps and transaction logs/binlogs were fully applied.
- Data checksums or validation checks pass.
- Actual RPO meets targets.
- The application can read the restored schema.
- Secrets, certificates, and configurations are compatible.
- Synthetic transactions and business invariants pass.

Do not route production traffic to a restored environment merely because the database process started. If outcomes differ from expectations, keep the restored environment isolated, document deviations, and determine the next recovery option.

## 16. Classifying Deviations and Required Evidence

When deviations occur, evidence must be sufficient for another responder to take over without reproducing the failure.

| Deviation Category | Evidence to Store |
|---|---|
| Command/tool failure | Command, non-sensitive parameters, exit code, stdout/stderr, operation ID |
| Runtime/deployment | Release ID, digest, workload, events, readiness, and rollout state |
| Performance | Dashboard snapshots, metric window, baseline, and traffic mix |
| Data integrity | Reconciliation queries, record scope, checksums, and transaction references |
| Dependency | Endpoint/service, timeouts, response codes, traces, and provider status |
| Security | Audit events, actor, resource, timestamp, and incident reference; preserve per security process |
| Unknown outcome | Request ID, idempotency key, target system state, and inspection timestamp |

Never put secrets or unnecessary personal data into tickets. When logs or traces must be kept, use access-controlled links with appropriate retention.

## 17. Recording Go/No-Go Decisions

Decisions to proceed require evidence and an accountable owner. A go/no-go record may include:

- Change/operation ID.
- Step just completed and next step.
- Expected result versus actual result.
- Metrics or queries used to verify.
- Remaining deviations and impact level.
- Decision: go, hold, abort, roll back, roll forward, or escalate.
- Proposer, approver, and timestamp.
- Conditions for re-evaluation.
- Links to logs, dashboards, traces, or artifacts.

If a decision relies on an exception, state who accepts the risk and the exception expiration. Never use "discussed in chat" as the sole evidence for a critical production change.

## 18. Roles and Decision Authority

Roles must be defined in the service profile and change process:

| Role | Responsibility |
|---|---|
| Procedure Executor | Executes steps, pauses at hold points, and logs evidence |
| Independent Reviewer | Checks scope, commands, and results at high-risk steps |
| Change Owner | Coordinates change, tracks progress, and manages go/no-go decisions |
| Service Owner | Accountable for service risk and impact |
| On-call Responder | Assesses production impact and executes authorized runbooks |
| Incident Commander | Coordinates response when deviations become an incident |
| Dependency Owner | Verifies or remediates dependent components |

The executor does not automatically hold authority to accept all risks or bypass hold points. If the approver is unavailable and the runbook defines no authorized delegate, maintain hold and escalate.

## 19. Communicating When Halting an Operation

Brief, structured updates help teams understand what is happening:

- Change/operation ID and affected service.
- Step halted and timestamp.
- Expected versus actual results.
- Confirmed blast radius.
- What is being held or stopped.
- Who is investigating and who holds decision authority.
- Next update timestamp.
- Assistance needed from dependency owners or the incident team.

Do not speculate on root causes without evidence. Clearly separate "confirmed," "under investigation," and "undetermined." If user impact crosses incident thresholds, use official incident channels instead of updating only inside change chat.

## 20. Template Structure for a Runbook with Stop Points

An operational step should be structured as follows:

~~~yaml
step:
  id: verify-canary-health
  objective: "Verify canary before expanding traffic"
  preconditions:
    - "Release is approved"
    - "Dashboards and alerts are active"
  action:
    - "Hold canary at current traffic level"
    - "Observe SLIs and business metrics during observation window"
  expected:
    - "Error rate within approved threshold"
    - "p95 latency does not exceed limit"
    - "Business success rate does not degrade"
  stop_conditions:
    - "SLI breaches threshold"
    - "Insufficient telemetry to verify"
    - "Data or security error appears"
  on_deviation:
    - "Do not increase traffic"
    - "Preserve evidence and assess rollback safety"
    - "Escalate to Release Owner and On-call"
  approval:
    continue: "Release Owner"
    rollback: "Authorized person per change policy"
  evidence:
    - "Dashboard snapshot"
    - "Release ID and artifact digest"
    - "Decision record"
~~~

This is a content template, not a machine-loadable schema. Field names should be adapted to the organization's runbook or change management tooling.

## 21. Do Not Improvise Changes to Procedures Mid-Execution

When output differs from expectations, executors may be tempted to add commands for a "quick fix." Doing so breaks traceability and risks exceeding approved scope.

Rules:

- Never add production-impacting steps without assessment and approval per policy.
- Never alter parameters to force a command past an error without understanding why it failed.
- Never skip preconditions or verification steps.
- Never delete logs, events, or resources needed for investigation.
- Never use higher privileges merely to bypass a guardrail.
- Document workarounds and time limits if approved.
- After emergency actions, update the change/incident record and review the runbook.

In situations requiring urgent mitigation to protect users or data, on-call staff may take actions authorized in the incident runbook. Record rationale, scope, and evidence as soon as possible.

## 22. Common Mistakes

- **Runbooks listing only commands:** executors do not know what output proves success.
- **No stop points:** command sequences continue even after diverging from plan.
- **Vague check thresholds:** each on-call shift makes different decisions.
- **Relying only on exit codes:** the command succeeds while the operational goal fails.
- **Retrying when outcomes are unknown:** creates duplicate resources or side effects.
- **Reflexive rollbacks:** older versions are incompatible with current schemas or data.
- **Ownerless holds:** changes stay paused with no one monitoring.
- **Not saving evidence:** the next shift must restart the investigation from scratch.
- **Failing to separate warnings from failures:** either continuing while degraded or halting unnecessarily.
- **Ignoring rollback boundaries:** running destructive steps before verifying recovery conditions.
- **Not notifying dependency owners:** deviations in downstream/upstream systems go unaddressed.
- **Closing changes immediately upon command success:** skipping observation windows and handoffs.

## 23. Integrating Stop Points into Operational Readiness Review

ORR must verify runbooks can be executed consistently by on-call engineers, even when outcomes differ from expectations.

| Review Domain | Questions to Answer | Suitable Evidence |
|---|---|---|
| Stop points | Which risky steps have stop points? | Runbooks with clear hold points and checkpoints |
| Expected results | Does each step define outputs, states, and acceptance thresholds? | Acceptance criteria and dashboards/queries |
| Stop conditions | Which conditions mandate stopping? | Thresholds, alerts, and decision tables |
| Unknown outcomes | What to do on timeout or unclear commit state? | Operation lookups, idempotency, and reconciliation procedures |
| Recovery | Are rollback/roll-forward safe for schemas and data? | Recovery plans, rehearsals, and rollback boundaries |
| Authority | Who can go/no-go, hold, abort, or roll back? | RACI, approval matrices, and escalation |
| Evidence | Which logs, metrics, traces, and outputs must be stored? | Evidence checklists and change records |
| Communication | Who must be notified on halt? | Contact trees, incident channels, and update templates |
| Handover | How are holds or action items handed off? | Owners, due dates, and next review times |
| Training | Have on-call staff drilled deviations and recovery? | Tabletops, runbook exercises, and review results |

Before the review, the Technical Owner should prepare at least one example runbook with stop points, a scenario with unexpected output, a sample decision record, and rollback/recovery evidence. Drills should cover `Unknown` outcomes, not only clear command failures.

If a procedure lacks continuation criteria or authorized decision makers, ORR must log the gap and prerequisites before approving the operation for production.

## 24. Checklist Before Executing a Production Procedure

1. Operation goal, scope, and owner are clear.
2. Preconditions and baseline state are verified.
3. Risky steps include stop points or go/no-go gates.
4. Expected results, wait times, and verification sources are explicitly stated.
5. Continue, hold, and stop thresholds align with SLIs/SLOs and business metrics.
6. Persons authorized to continue, abort, roll back, or roll forward are identified.
7. Rollback boundaries and irreversible actions are marked.
8. State-inspection methods exist before retrying commands with side effects.
9. On `Unknown` outcomes, the procedure holds state and queries status before acting next.
10. Evidence from logs, metrics, traces, command outputs, and resource states is saved.
11. Holds have an owner, review timestamp, and exit criteria.
12. Severe deviations have escalation and incident paths.
13. Communication templates and contact routes exist.
14. Post-recovery SLIs and business flows are verified before closing the change.
15. Go/no-go decisions, exceptions, and action items are recorded in the change record.
16. Handoffs state current status, residual risks, and receiving owners.

Setting stop points and defining how to handle deviations prevents operating procedures from depending on arbitrary judgment by the executor. When every step defines expected results, stop conditions, decision authority, and evidence, teams detect deviations early, bound impact, and recover production in a verifiable manner.
