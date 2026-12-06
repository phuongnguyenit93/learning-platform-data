# Documenting Stop Conditions, Escalation Points, and Reversal Plans

Runbooks and playbooks are only useful when the on-call responder knows when to proceed, when to stop, when to call someone with authority, and how to return the system to a safe state. A command can succeed technically while increasing errors, losing data, or expanding the blast radius. A reversal operation can restore a binary without undoing a database migration or transactions already sent to an external provider. Therefore, runbooks must describe verifiable decision gates, not just list execution steps.

This lesson belongs to the **Runbooks and playbooks** chapter of the **DEVOPS_INCIDENT_MANAGEMENT** module. It guides documenting stop conditions, escalation points, and reversal plans in response runbooks/playbooks. Topics include triggers and thresholds; preconditions; stop/abort conditions; escalation matrices; decision authority and dual control; rollback, restore, and compensating actions; checkpoints/validation; handling failed reversals; command safety; decision logs; runbook testing; and evaluation metrics.

> **Principle:** Every significant action must have start conditions, continuation conditions, stop conditions, a decision owner, a verification method, and a fallback if results deviate from expectations. When uncertain about data state, authority, or impact scope, stop at a safe checkpoint and escalate. Do not continue simply because the runbook has a next step.

Thresholds, durations, roles, and examples in this lesson are training illustrations. Use your organization's real severity matrix, change policy, risk appetite, SLOs, data recovery policy, and approval authorities. Do not copy example thresholds into production thresholds without owner approval and testing.

## 1. Why do runbooks need stop conditions and decision gates?

A pure checklist often assumes every step succeeds and the environment never changes. In real incidents, conditions can change between two steps: a dependency just recovered, a queue built up new backlog, traffic shifted regions, a schema changed, or the responder discovered inconsistent data.

Stop conditions protect the system from continuing operations under conditions that are no longer safe. Escalation points transfer decisions to the right person when exceeding the responder's authority, risk tolerance, or expertise. Reversal plans mitigate consequences when a change fails, while accounting for side effects and actual reversibility.

A mature runbook answers:

- What conditions allow starting?
- What evidence must be checked before acting?
- What conditions allow proceeding to the next step?
- What conditions require stopping or aborting?
- Who has authority to decide to continue, stop, roll back, or accept risk?
- When must it escalate and to which role?
- Which actions are reversible, and which need compensation/restore?
- How are results verified and side effects detected?
- If reversal is impossible, what is the next safe state?

## 2. Distinguishing stop, pause, abort, rollback, and escalate

| Action | Meaning | Example |
|---|---|---|
| **Pause** | Temporarily halt to collect evidence or wait for conditions | Pause rollout at canary |
| **Stop** | Do not execute the next step; hold current state safely | Stop expanding traffic |
| **Abort** | Cancel an in-progress process in a controlled way | Abort migration before destructive phase |
| **Rollback** | Return code/config/resource to prior state when compatible | Revert application release |
| **Compensate** | Execute a business action to fix side effects that cannot be directly undone | Issue refund or adjust ledger |
| **Restore** | Recover data/resources from backup or snapshot | Restore database per recovery plan |
| **Escalate** | Transfer decision or handling to appropriate role/authority | Call IC, service owner, or security lead |

Stop does not automatically mean rollback. When data state is not yet understood, halting operations can be safer than trying to force the system back to an old state. Escalate also does not mean dumping all responsibility; the active operator must still hold the system in a safe state and record context for the recipient.

## 3. Decision gate model for a risky operation

Every operation should pass through these gates:

1. **Intent gate:** are the goal and scope of the operation clear?
2. **Authority gate:** do the executor and approver hold the right permissions?
3. **Precondition gate:** are dependencies, data state, backups, targets, and access ready?
4. **Execution gate:** can blast radius be bounded and execution stopped mid-way?
5. **Validation gate:** do technical, business, and data results meet criteria?
6. **Exit gate:** continue, expand, roll back, compensate, or hold degraded mode?
7. **Handoff gate:** are owner, residual risk, expiry, and next review confirmed?

If a gate fails, the runbook must clearly state the action: pause, stop, escalate, switch options, or terminate safely. Do not use a vague condition like “if there is a problem, contact management”.

## 4. Writing preconditions before execution

Preconditions are conditions that must be true before running an operation. Examples:

- Incident ID, service, environment, region, and change reference verified;
- Executor holds the role and permissions scoped correctly;
- Approval recorded when required by policy;
- Target artifact/config matches checksum/version;
- Backup/snapshot or recovery point is sufficiently fresh and readable;
- Schema/data compatibility checked;
- Target pool/region has capacity;
- In-flight requests, workers, and queues are handled;
- Dashboards/alerts have sufficient freshness to evaluate;
- Monitoring owner and escalation channel exist;
- Stop conditions and reversal/compensation path exist.

A precondition needs a verification method. For instance, “backup exists” is insufficient; timestamp, integrity, restore test, and RPO/RTO fit must be checked.

## 5. Writing continuation conditions and checkpoints

Do not only describe stop conditions. Runbooks must also define when it is safe to continue.

Checkpoints may require:

- Health checks and critical journeys pass;
- Error/latency/saturation within approved thresholds;
- Queue age/backlog not growing beyond limits;
- Data integrity/reconciliation shows no new mismatches;
- Dependencies and target capacity healthy;
- No unresolved security/privacy alerts;
- Change state and runtime version match;
- Authorized owner confirms if the next step carries high risk.

Each checkpoint must record timestamp, metric/source, scope, and verifier. Do not advance steps simply because one health endpoint returns 200.

## 6. Designing measurable stop conditions

A good stop condition describes four parts:

1. **Signal:** which metric, event, or observation is tracked;
2. **Threshold/logic:** what specific condition triggers stopping;
3. **Scope/window:** evaluation scope and time window;
4. **Action/owner:** what stops, who is called, and next safe state.

Illustrative examples:

| Signal | Stop condition | Action |
|---|---|---|
| Error ratio | Exceeds guardrail within defined window | Pause rollout, hold canary scope |
| p99 latency | Exceeds budget and continues climbing | Stop traffic expansion, check dependency |
| Data mismatch | New mismatch after migration | Stop writes/replay, call data owner |
| Queue age | Backlog exceeds capacity/age limit | Stop producer or shed load per policy |
| Payment outcome | Uncertain whether transaction captured | Stop retries, switch to reconciliation |
| Security signal | Unauthorized access/exposure detected | Isolate per security playbook, preserve evidence |
| Target capacity | Traffic-receiving pool lacks headroom | Do not shift more traffic |
| Telemetry freshness | Dashboard/collector stale | Do not use that data to promote/recover |

Thresholds must follow SLO/risk policies and be tested. If a threshold cannot be measured automatically, describe the manual check method and verifier.

## 7. Emergency stop conditions and stop-work authority

Any responder detecting clear risk of data loss, security exposure, unsafe commands, wrong environment, or growing blast radius must have a way to call an immediate stop-work. The runbook should specify:

- Who has authority to stop an operation;
- How to issue the stop signal in the bridge/channel;
- How to move jobs/rollouts into a safe paused state;
- Who is responsible for holding state and preserving evidence;
- Who has authority to decide whether to resume or switch options;
- When dual control or specialist review is required.

Stop-work is not the final decision on the incident. It is a mechanism to halt continuing impact while an authorized person evaluates.

## 8. Classifying stop conditions by failure domain

### 8.1. Application/release

Stop rollout if error rate, latency, crashes, business rejections, or critical journeys worsen against baseline per guardrails; versions are inconsistent; canary is non-representative; or telemetry is missing.

### 8.2. Database/data

Stop migration, replay, or restore if checksum/mapping mismatches occur, replication lag exceeds policy, transaction states are unclear, backup integrity fails, or schema is incompatible with active consumers.

### 8.3. Infrastructure/network

Stop traffic shift if target lacks capacity, routing fails to converge, zone/region health is unstable, or signs of split-brain appear.

### 8.4. Security/privacy

Stop operations and escalate per security playbook upon detecting credential compromise, abnormal access, data exposure, audit gaps, or actions that could destroy evidence.

### 8.5. Operational safety

Stop if the operator cannot identify the target, the command will affect a broader scope than intended, approval is missing, runbook version is wrong, or no one is monitoring the aftermath.

## 9. Escalation points and escalation matrix

### 9.1. Escalating by decision type

| Trigger | Role to call | Decision needing support |
|---|---|---|
| Severity/scope exceeds threshold | Incident Commander / duty manager | Severity, staffing, coordination |
| Root cause/dependency outside team scope | Service owner / technical lead | Architecture, dependency action |
| Data integrity or restore risk | Data owner / DBA / recovery lead | Stop writes, restore, reconciliation |
| Security/privacy indicator | Security incident lead / privacy | Containment, evidence, notification |
| Major customer/business impact | Business owner / communications | Workaround, customer messaging |
| Change exceeds authority or is destructive | Change approver / platform owner | Approval, rollback, maintenance |
| Risk acceptance exceeds appetite | Risk authority / accountable executive | Accept, mitigate, or reject risk |
| Handoff fails | Service owner / operations manager | Ownership, staffing, readiness |

Role names and escalation paths must come from a verified on-call/service catalog. Do not hard-code individual names if rotations change.

### 9.2. Time-based escalation

Alongside signal-based triggers, time-based escalation may apply when:

- Not acknowledged within policy SLA;
- No owner for a critical action;
- Mitigation fails after a defined number of attempts;
- Incident makes no progress across checkpoints;
- Risk review or expiry is overdue;
- No approval for a critical step.

Do not wait for a timer to expire if an urgent trigger has already fired. Timers are backstops, not reasons to delay escalation.

### 9.3. Escalation handoff content

An escalation message should include incident ID/severity/state; signal and threshold crossed; timestamp/scope; halted operation; what was tried and outcomes; data/security concerns; decision needed from the recipient; owner currently holding state; and next checkpoint.

## 10. Distinguishing technical escalation and authority escalation

There are two distinct reasons to escalate:

- **Technical escalation:** needing domain expertise, access, or knowledge of a dependency/domain;
- **Authority escalation:** decision exceeds the responder's authority, such as accepting risk, restoring data, notifying customers, or changing production outside a change window.

Someone with deep technical expertise does not automatically hold authority to accept business/security risk. Runbooks must state both specialists and decision authorities.

## 11. Approval, dual control, and break-glass

### 11.1. When is approval required?

Organizations typically require approval for operations that could cause data loss, affect multiple tenants/regions, change access/security, restore backups, switch write ownership, purge/replay queues, or shift broad routing. The exact list must follow policy.

### 11.2. Dual control

For high-risk operations, the executor and verifier should be separated. The second person checks target, scope, command, preconditions, and rollback plan before execution. Do not practice superficial dual control by merely adding someone to a chat without a read-back.

### 11.3. Break-glass

If standard processes must be bypassed to protect the service, use break-glass per policy: individual identity, reason, scope, expiry, audit, notification, and post-action review. Do not share accounts or common secrets.

## 12. Reversal options: rollback, restore, and compensation

| Option | Use when | Limitations |
|---|---|---|
| **Rollback** | Returning code/config/routing to prior state | May not undo side effects or data migrations |
| **Restore** | Recovering data/resources from snapshot/backup | May lose data after recovery point, requires reconciliation |
| **Compensating action** | Fixing business outcomes that cannot be undone | Needs idempotency, approval, and audit |
| **Forward fix** | Fixing the bug on the current version | Needs testing, rollout, and a new rollback plan |
| **Contain/degrade** | Holding a safe state while reversal is not yet possible | Functionality may be limited |

Runbooks must specify which option applies to each specific change type and data state. Do not write generic “rollback” for databases, payments, and distributed workflows.

## 13. Defining rollback preconditions

Before reversing, verify:

- Target version/config is accurate and still available;
- Old/new schemas are compatible;
- Written state is readable by the target;
- In-flight requests/jobs are drained or can resume safely;
- External side effects have been identified;
- Queues/replays will not create duplicates;
- Capacity and dependencies suffice for traffic;
- Snapshots/backups checked if restoring;
- Approver and operator properly authorized;
- Validation and stop conditions ready.

If preconditions fail, halt rollback and switch to forward fix, isolation, compensation, or specialist review.

## 14. Unsafe rollback: alternative handling

Examples of cases that cannot be directly undone:

- Database migration already deleted or transformed data;
- Payment provider already received capture/refund;
- Events already emitted to external consumers;
- Emails/SMS/notifications already sent;
- Credentials already exposed or rotated;
- Traffic written to two regions with different consistency.

Handling options include forward fix, reconciliation, compensating transactions, controlled restore to a recovery point, or holding degraded/read-only mode. Clearly record data gaps, duplicate risks, and who accepts the consequences.

## 15. Checkpoints and validation after reversal

Validation must inspect multiple layers:

1. **Technical:** process/instance/version/config accurate;
2. **Service:** health, errors, latency, saturation;
3. **Journey:** critical user workflows function;
4. **Data:** integrity, reconciliation, duplicate/missing records;
5. **Dependency:** downstream/providers and queues stable;
6. **Security:** access, audit, and controls not disabled;
7. **Operational:** alerts, paging, runbooks, and ownership active.

Define stability windows per policy. One green health check does not prove system stability. If validation fails, stop expanding, hold safe scope, and escalate.

## 16. Stop conditions after rollback

Rollback can also fail. Stop or do not reopen traffic if:

- Errors/latency worsen;
- Data mismatches appear;
- Version/schema compatibility fails;
- Queue replay creates duplicates;
- Target pool lacks capacity;
- Routing fails to converge;
- Security controls are lost;
- Telemetry is insufficient to verify;
- Operators cannot determine current state.

The runbook must describe the next safe state: hold limited traffic, read-only, isolate dependency, pause workers, stop writes, or hand the incident to recovery specialists. Do not retry rollback repeatedly if each attempt risks extra side effects.

## 17. Designing safe command steps

Every command/action in a runbook should have:

- Objective and impact;
- Environment/account/cluster/project;
- Specific resource selector;
- Read-only precheck;
- Expected output;
- Approval reference;
- Execute step;
- Postcheck;
- Stop condition;
- Undo/compensation path;
- Audit record.

Prefer dry-run/plan/read-only queries before mutation. Use explicit targets rather than wildcards; avoid commands relying on unverified current context. Do not put secrets in command history, output, or incident chat.

### 17.1. Separating precheck and mutation

Conceptual sequence example:

```text
1. Read current deployment and target scope.
2. Verify environment, service, region and artifact digest.
3. Verify schema compatibility and in-flight work.
4. Obtain required approval.
5. Apply change to the smallest safe cohort.
6. Read back actual runtime state.
7. Validate service, journey and data guardrails.
8. Promote, stop or reverse according to the decision gate.
```

This is a training sequence, not production commands. Real runbooks need platform-specific command syntax and permissions.

## 18. Decision logs and audit trails

Every major decision gate should record:

- Incident/change/runbook ID and version;
- Decision ID, timestamp/timezone;
- Signal, threshold, and evidence reference;
- Scope and current state;
- Options considered;
- Decision: continue, pause, stop, abort, rollback, compensate, or escalate;
- Decision owner/approver;
- Operator;
- Expected outcome and stop condition;
- Validation result;
- Residual risk and next checkpoint.

Record decisions *not* to roll back and their rationale. This helps postmortems understand why the team chose forward fix or containment.

## 19. Example stop/escalation/rollback policy

Illustrative YAML:

```yaml
runbook_id: RB-DEPLOY-042
version: 3
service: checkout-api
environment: production

preconditions:
  - "Incident/change reference is valid"
  - "Target artifact digest is verified"
  - "Previous version is schema-compatible"
  - "Receiving pool has sufficient capacity"
  - "Approver and operator are identified"

checkpoints:
  canary:
    scope: "approved canary cohort"
    observe:
      - "HTTP error ratio"
      - "p99 latency"
      - "synthetic checkout"
      - "payment reconciliation"
    promote_only_if: "all approved guardrails pass"

stop_conditions:
  - signal: "data_integrity_mismatch"
    action: "STOP_WRITES_AND_ESCALATE_TO_DATA_OWNER"
  - signal: "security_exposure"
    action: "ISOLATE_AND_TRIGGER_SECURITY_PLAYBOOK"
  - signal: "telemetry_stale"
    action: "PAUSE_PROMOTION_AND_RESTORE_OBSERVABILITY"

escalation:
  - trigger: "decision_exceeds_operator_authority"
    route: "incident_commander"
  - trigger: "data_restore_or_reconciliation_required"
    route: "data_recovery_lead"

reversal:
  strategy: "application_rollback_if_compatible"
  otherwise: "forward_fix_or_compensating_action"
  owner: "service-owner"
  approval_required: true

audit:
  record_decision: true
  preserve_command_output_reference: true
  record_actor_and_approver: true
```

Signals, routes, and actions in the YAML are examples. Real configs require schema validation, severity mapping, owners, thresholds, approvals, timeouts, and test cases.

## 20. Decision record template

```markdown
# Decision Record — INC-EXAMPLE-042

- Decision ID:
- Runbook ID/version:
- Incident severity/state:
- Service/environment/region:
- Timestamp/timezone:
- Decision owner:
- Operator:
- Approver/reference:

## Signal and evidence
- Trigger:
- Threshold/window:
- Evidence links:
- Data/security considerations:

## Decision
- Continue / Pause / Stop / Abort / Rollback / Compensate / Escalate:
- Scope:
- Rationale:
- Preconditions verified:
- Expected outcome:
- Stop conditions:

## Validation
- Technical:
- User journey:
- Data integrity:
- Dependency:
- Security:
- Result:

## Follow-up
- Residual risk:
- Owner:
- Next checkpoint:
- Handoff/escalation:
```

## 21. Testing runbooks and playbooks

### 21.1. Tabletop

Read the scenario and ask responders to identify triggers, preconditions, stop conditions, escalation routes, authorities, and reversal plans. Evaluate their ability to locate information, not memorize step names.

### 21.2. Simulation

Use sandbox or staging to test commands, expected outputs, timeouts, partial successes, rollbacks, and validation. Check that commands target the right environment and do not touch out-of-scope resources.

### 21.3. Game day/failure injection

Test dependency timeouts, full queues, stale telemetry, schema incompatibility, capacity shortages, credential expiry, failed rollbacks, and unavailable approval services. Observe whether responders stop on time and escalate to the right roles.

### 21.4. Review after changes

When architecture, APIs, permissions, thresholds, or on-call rotations change, review the runbook. Attach owner, version, last tested date, and next review. An outdated runbook with wrong commands is more dangerous than having no commands.

## 22. Quality metrics for stop conditions and escalation

| Metric | Meaning | How to use |
|---|---|---|
| **Stop-condition coverage** | Ratio of risky operations with specific stop conditions | Segment by change/runbook class |
| **Precondition pass rate** | Ratio of prechecks passing before execute | Categorize failure reasons |
| **Unsafe continuation findings** | Instances of continuing despite failed guardrails | Review system and usability |
| **Escalation latency** | From trigger to right authority picking up | By role/incident severity |
| **Rollback decision time** | From evidence to decision | Separate decision and execution |
| **Reversal success rate** | Ratio of rollbacks/compensations passing validation | Not just command exit code |
| **Runbook test coverage** | Ratio of runbooks tested via tabletop/simulation/game day | By risk |
| **Stale runbook rate** | Runbooks past review date or with command mismatch | By owner/service |
| **Decision audit completeness** | Ratio of decisions with actor, evidence, approver, and outcome | Supports postmortem |
| **Repeat failure due to missing guardrail** | Incidents recurring due to missing stop/escalation condition | Prioritize improvements |

Do not optimize by increasing rollbacks or stops. The goal is stopping at the right time, escalating to the right person, and recovering safely.

## 23. Eight practice scenarios

### Scenario A — Canary crosses error guardrail

**Observation:** Error ratio exceeds threshold after opening the next cohort.

**Handling:** Pause rollout, hold current cohort, record signal/window/evidence, call rollout owner and IC per policy. Roll back only when preconditions and compatibility pass.

### Scenario B — Migration detects data mismatch

**Observation:** Checksum/reconciliation detects mismatched records.

**Handling:** Stop migration/write path per runbook, preserve logs/snapshots, call data recovery lead. Do not run automatic reverse migration.

### Scenario C — On-call lacks authority to decide restore

**Observation:** Backup needs restoring, but the operation exceeds operator authority.

**Handling:** Hold safe state, escalate to data owner/authority, prepare recovery point and impact analysis; do not borrow accounts.

### Scenario D — Application rollback increases errors

**Observation:** Old version is incompatible with the new schema.

**Handling:** Stop further rollback, isolate traffic, verify state, switch to forward fix/compatibility/compensation; update decision log.

### Scenario E — Payment outcome uncertain

**Observation:** Provider timeout and retries could create duplicate captures.

**Handling:** Stop retries, hold transactions uncertain, run reconciliation per payment playbook, and escalate to data/business owner.

### Scenario F — Telemetry stale during promotion

**Observation:** Dashboard stops ingesting new data while charts appear flat.

**Handling:** Pause promotion, restore observability or use a verified independent source; do not treat flat graphs as pass.

### Scenario G — Security alert appears during emergency operation

**Observation:** Credential used for rollback shows signs of compromise.

**Handling:** Stop operations using the credential, activate security playbook, preserve evidence, and use approved break-glass identity if needed.

### Scenario H — No approver at end of change window

**Observation:** Operator wants to proceed because preparation is done, though approval is missing.

**Handling:** Stop at approval gate, keep current system state, escalate per authority path. Do not interpret silence as approval.

## 24. Exercises and postmortem

### 24.1. Six tabletop exercises

**Exercise A — Rollout guardrail.** Team defines thresholds, stop actions, escalation, and resume conditions.

**Exercise B — Irreversible data migration.** Team distinguishes rollback, restore, and compensation; identifies preconditions and authority.

**Exercise C — Spreading dependency failure.** Team selects isolation/degradation, stop conditions, and escalation owners.

**Exercise D — Break-glass operation.** Team checks identity, approval, audit, expiry, and post-action review.

**Exercise E — Failed rollback validation.** Team decides to hold scope, forward fix, or bring in recovery specialists without retrying repeatedly.

**Exercise F — Stale runbook.** Team detects inaccurate commands/targets, stops, and opens the update/approval process.

### 24.2. Postmortem questions

- Did the runbook have clear preconditions and verification methods?
- Did stop conditions have measurable signals, thresholds, scope, and actions?
- Did on-call responders have stop-work authority?
- Did escalation paths have accurate roles/on-call and suitable response times?
- Were technical escalation and authority escalation distinguished?
- Were approvals/dual control substantive?
- Did rollback check schemas, data, and external side effects?
- Did restore/compensation include RPO/RTO and audits?
- Did checkpoints verify business/data/security alongside health?
- Did the decision log include evidence, owner, approver, and outcome?
- Had the runbook been tested with failure injection/game days?
- Are there action owners and deadlines to fix gaps?

Improvement actions should have owners, deadlines, and acceptance criteria: stop-condition catalog, escalation matrix, approval map, rollback compatibility tests, safe-command templates, decision records, runbook versioning, and game days. Focus on improving systems and guardrails, not blaming individuals.

## 25. Checklist for every runbook/playbook

- [ ] Purpose, scope, service, environment, and owner are clear.
- [ ] Runbook version, last tested date, and source policy are recorded.
- [ ] Preconditions have verification methods and expected results.
- [ ] Triggers include signal, threshold, window, and scope.
- [ ] Continue conditions/checkpoints are defined.
- [ ] Stop/pause/abort conditions have actions and owners.
- [ ] Stop-work authority and signaling method are clear.
- [ ] Escalation matrix includes trigger, role, route, and decision needed.
- [ ] Technical escalation is separated from authority/risk escalation.
- [ ] Approval and dual control match risk class.
- [ ] Break-glass includes identity, reason, scope, expiry, and audit.
- [ ] Rollback/restore/compensation/forward fix are distinguished.
- [ ] Reversal preconditions cover schema, data, side effects, and capacity.
- [ ] Post-reversal stop conditions and alternate safe states are clear.
- [ ] Commands have explicit targets, read-only prechecks, and expected output.
- [ ] Validation checks technical, journey, data, dependency, security, and operations.
- [ ] Decision log records evidence, actor, approver, and result.
- [ ] Manual fallback and failure handling are described.
- [ ] Runbook has undergone tabletop/simulation/game day.
- [ ] Thresholds, owners, links, and commands are reviewed when systems change.
- [ ] Findings have owners, due dates, and verification.

**Takeaway:** A good runbook does not just say what to do; it states when you may do it, when you must stop, who has authority to decide, and how to know the operation is safe. Write measurable stop conditions, escalation points by expertise/authority, and reversal plans accounting for schemas, data, and side effects. When preconditions or evidence fall short, hold a safe state, record the decision, and escalate instead of continuing out of inertia.
