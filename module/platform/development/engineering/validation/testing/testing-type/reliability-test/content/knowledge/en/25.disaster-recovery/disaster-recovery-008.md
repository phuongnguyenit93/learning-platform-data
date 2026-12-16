# Verifying Runbooks with Repeatable Operations

A disaster recovery runbook describes the decisions and actions required when a system loses a region, database, service cluster, or subset of data. A document whose steps sound plausible is not enough to prove operations can restore the service. A runbook is trustworthy only when another person can follow it under the same conditions, produce observable results, know when to stop, and gather evidence that data and functionality have been restored.

Verifying a runbook with repeatable operations means executing its steps in a controlled environment with explicitly documented inputs, initial state, versions, permissions, and exit criteria. Results must be repeatable by another person or in the next drill. If a step relies on tacit knowledge, undocumented manual work, ambiguous resource names, or a command that runs only on the author's laptop, the runbook is not yet verifiable.

This lesson presents how to turn a runbook into an executable, testable procedure: defining incident scope, prerequisites, operation ordering, safely repeatable commands, checkpoints, stop criteria, data verification, and recovery evidence. The material ties directly to RTO/RPO targets, failover, restore, reconciliation, and periodic drills to catch stale runbooks before real incidents strike.

## 1. What is a repeatable runbook?

A repeatable runbook provides enough detail for a suitably skilled person to run the same procedure in an equivalent environment and verify the result via objective criteria. Repeatability does not mean every run uses identical timestamps or resource IDs. It means conditions, decisions, and outcomes are clearly defined while variations are recorded.

A good runbook answers:

- Which incident triggers the procedure and what scope is authorized for impact?
- Who holds authority to start, continue, stop, or roll back?
- Which environment and resources are the targets?
- What initial state is required?
- Which inputs, permissions, and expected results does each operation require?
- How do you know a step completed, is running, or failed?
- When must you stop to avoid corrupting data?
- How do you verify service, data, and dependencies after recovery?
- What evidence proves RTO/RPO and business criteria?

A runbook should not rely on one person remembering a cluster name, knowing hidden commands, or guessing the next step. Every environment-dependent value must be parameterized and validated prior to execution.

## 2. Distinguishing runbooks, playbooks, and architecture docs

| Document type | Purpose | Core contents |
|---|---|---|
| Runbook | Specific operational instructions for a scenario | Commands, parameters, order, conditions, results, rollback |
| Playbook | Coordinates response by incident type and role | Triage, decisions, communication, handling branches |
| Architecture/design document | Explains structure and technical choices | Components, data flows, trade-offs, failure domains |
| Checklist | Brief confirmation of conditions | Pass/fail items, owners, and evidence |

A runbook may link to playbooks and architecture docs, but it must still specify exact operations. Do not replace a recovery step with “follow the database guide” if executors do not know which document, version, and section to open.

## 3. Defining scope and triggers

Before writing commands, define the scenario the runbook handles. Examples:

- Primary database is unavailable and requires replica promotion.
- A deployment region loses connectivity.
- Backups must be restored to a clean environment.
- A service lost ephemeral state and needs rebuilding from durable sources.
- Replication lag exceeds thresholds and requires redirecting reads/writes.
- A release corrupted data and requires recovery or running reconciliation.

Triggers must be measurable, such as repeated health-check failures, lost quorum, error budget burn exceeding thresholds, replication lag past limits, or disaster declared by authorized personnel. Avoid vague triggers like “database looks slow.”

The runbook must also state non-applicable conditions. For example, promoting a replica is appropriate only when the replica meets freshness requirements; if replica data misses RPO, halt and escalate to an authorized decision branch.

## 4. Setting RTO, RPO, and business criteria

RTO is the target time to restore defined functionality. RPO is the maximum acceptable data loss, typically expressed as a data time window or recovery point. Both objectives must bind to specific business scope.

| Objective | Question to answer | Evidence |
|---|---|---|
| RTO | Which functions must resume within how long? | Incident start timestamp, time service-restored gate is reached |
| RPO | Up to what point can data be lost? | Backup/replication watermark, transaction IDs, or log sequences |
| Data integrity | Does post-restore data satisfy invariants? | Reconciliation, checksums, constraints, and sample checks |
| SLO | Does the service meet post-recovery quality? | Success rate, latency, error budget |
| Business recovery | Do transactions and workflows resume properly? | Operation status, pending/unknown reconciliation |

Do not use process startup time as RTO if users still cannot perform functions. Do not use a backup timestamp as RPO without proving which transactions the backup contains.

Separate milestones: service restored, data verified, backlog drained, redundancy re-established, and steady state confirmed. The runbook must state which milestone marks completion for each objective.

## 5. Standard structure of a runbook step

Every step should follow a consistent structure so executors and reviewers can inspect easily:

| Element | Contents |
|---|---|
| ID | Stable step identifier for reference in logs and incident reports |
| Objective | Why this step needs to run |
| Owner | Role responsible for executing or approving |
| Preconditions | Conditions that must hold before running |
| Inputs | Cluster, namespace, backup ID, region, version, deadline |
| Action | Specific command or operation |
| Expected result | Expected state or output |
| Verification | Independent way to verify the outcome |
| Stop condition | Conditions requiring halt and escalation |
| Rollback/compensation | How to revert or handle if the step fails |
| Evidence | Logs, command output, timestamps, IDs, or snapshots |

A step without verification usually proves only that a command was sent, not that the target state was achieved.

## 6. Preconditions and verifying the right target

Before actions that can affect data, the runbook must confirm:

- Right environment, account, project, region, and cluster.
- Right database, namespace, tenant, or resource ID.
- Right backup ID, snapshot timestamp, and encryption key.
- Right schema, application, and restore tool versions.
- Right execution permissions and approver.
- Right replication, quorum, and replication lag status.
- Sufficient capacity, network routes, and quotas for recovery.
- Place to archive evidence and incident ID.

Target confirmation steps should display both human-readable names and immutable IDs. Do not rely on a default environment variable that might mistakenly point to production or another cluster.

### 6.1. Fail closed on invalid inputs

If a backup ID is missing, the region is ambiguous, or the watermark is untrustworthy, the runbook must halt. Never pick the “latest” backup automatically if “latest” might be incomplete or belong to the wrong system.

### 6.2. Confirming permissions and approvals

Operations such as promoting replicas, changing routing, overwriting restores, or reopening traffic require explicit roles and approvals. The runbook must specify who can approve and how decisions are recorded. Never share credentials inside documents; use environment-scoped temporary privilege grants.

## 7. Designing safely repeatable operations

During drills or when an operation times out, executors may not know whether a command completed. A safely repeatable step must handle re-execution without causing unintended extra side effects.

Useful patterns:

- **Idempotent set:** set configuration to a deterministic value instead of relative increments/decrements.
- **Create-if-absent:** create resources with stable IDs and check if the resource already exists.
- **Compare-and-set:** update only if the current version matches expectations.
- **Operation ID:** attach an ID to each recovery operation to query status.
- **Checkpoint:** record the last completed step and verification output.
- **Reconciliation:** read actual state before deciding to rerun.

Not every operation is idempotent. Promoting replicas, rotating keys, replaying messages, or restoring databases can mutate state in ways that cannot be repeated unconditionally. For these operations, the runbook must inspect current state and require approval before retrying.

## 8. Timeouts do not prove operations failed

A command may have been received and completed by the server while the client lost connectivity before receiving the response. If the runbook immediately reruns it, it can trigger two promotions, two restore jobs, or two replays.

Safe workflow:

1. Record the operation ID before sending the command if the tool supports it.
2. Send the operation with an appropriate deadline.
3. On timeout, query operation status using the ID.
4. Inspect actual resource state.
5. Retry only after confirming the operation was not applied or retry is guaranteed safe.
6. Record attempts, outcomes, and decisions.

If no operation ID exists, use traceable artifacts such as job IDs, audit events, resource versions, or timestamps from the control plane. Do not treat client exit codes as sole evidence of server-side state.

## 9. Example: replica promotion runbook

The example below illustrates structure; real commands must be replaced with verified tools and APIs of the deployment platform.

### 9.1. Preconditions

- Primary confirmed no longer serving writes.
- Target replica has the right identity and region.
- Replication lag and last-applied sequence read from a trustworthy source.
- Watermark meets approved RPO.
- No other primary is accepting writes.
- Authorized personnel approve failover.

### 9.2. Operations

~~~text
recoveryctl replica inspect
  --cluster <cluster-id>
  --target <replica-id>

recoveryctl failover plan
  --cluster <cluster-id>
  --target <replica-id>
  --operation-id <incident-operation-id>

recoveryctl failover execute
  --plan <plan-id>
  --operation-id <incident-operation-id>
~~~

This is hypothetical syntax for illustration; do not run directly if the platform lacks an equivalent CLI. Real runbooks must reference deployed tools, versions, parameter schemas, and sample output.

### 9.3. Verification

- Operation ID shows completed status.
- Target replica becomes primary per control plane.
- Only one primary is allowed to accept writes.
- Write endpoints and health checks point to the new primary.
- Read/write smoke tests pass on test data.
- Last-applied sequence and transaction reconciliation satisfy RPO.
- Audit logs record actor, target, timestamp, and approval.

### 9.4. Stop conditions

Stop if the replica misses the watermark, the control plane reports two primaries, write smoke tests are inconsistent, or routing cannot be confirmed. Do not proceed with opening traffic merely because the promote command returned success.

## 10. Example: backup restore runbook into a clean environment

Restores must clearly identify the backup, recovery point, and how to avoid accidentally overwriting data.

### 10.1. Preparation

1. Create an isolated target environment with a dedicated ID.
2. Check capacity, database version, and encryption keys.
3. Verify backup completion and valid checksums.
4. Record backup timestamp, log sequence, and transaction watermark.
5. Determine target schema and migration compatibility.
6. Confirm no production workloads point to the target environment.

### 10.2. Execution

~~~text
restorectl inspect-backup
  --backup-id <backup-id>

restorectl plan
  --backup-id <backup-id>
  --target <isolated-target-id>
  --point-in-time <recovery-timestamp>

restorectl execute
  --plan-id <plan-id>
  --operation-id <incident-operation-id>
~~~

Commands are conceptual examples. Real runbooks must use exact tool syntax without forcing executors to guess parameters.

### 10.3. Post-restore verification

- Database opens with the right schema version.
- Checksums or integrity checks report zero errors.
- Record counts and key aggregates match the watermark.
- Business invariants hold.
- Transactions within RPO bounds are reconciled.
- Application smoke tests pass over isolated read/write paths.
- Backups and logs are preserved for investigation.

Restore succeeding at the storage layer does not prove applications can use the data. Test from application access paths and perform business reconciliation.

## 11. Verifying through real operations in a safe environment

A runbook needs execution in an environment sufficiently representative of production in architecture, versions, permissions, data scale, and dependencies. Copying all real data is unnecessary; synthetic data works as long as characteristics affecting timing and correctness are preserved.

Verification levels:

1. **Static review:** inspect logic, order, parameters, permissions, and error branches.
2. **Dry run/plan:** tools compute actions without mutating state.
3. **Component drill:** test individual operations in an isolated environment.
4. **End-to-end exercise:** run the entire workflow from trigger to verification.
5. **Timed exercise:** measure durations and compare against RTO/RPO.
6. **Repeatability exercise:** hand off to another executor or rerun under the same conditions.

A dry run does not replace an end-to-end exercise. It only proves tools can generate a plan, not that every real step completes or post-restore data is accurate.

## 12. Controlling risk during drills

Before running:

- Define blast radius and permitted target environments.
- Use dedicated accounts and resource IDs for drills.
- Establish load limits and stop thresholds.
- Confirm rollback or compensation.
- Notify participants per internal procedures.
- Assign a coordinator and an independent observer.
- Ensure no production traffic is misrouted.
- Prepare a safe abort mechanism if the drill loses control.

With chaos or fault injection, inject faults only within approved scope. Start in staging or an isolated slice; expand scope after steps and guardrails are verified.

### 12.1. Stop-the-line

Runbooks must specify immediate stop conditions, such as:

- Wrong target resource.
- Invalid backup or watermark.
- Two primaries or split-brain observed.
- Signs of data loss or version regression beyond limits.
- Error rate/latency crossing stop thresholds.
- Inability to determine state of an operation with side effects.
- Loss of telemetry needed to evaluate safety.

Executors should not override stop conditions simply to finish a drill.

## 13. Evidence and audit trail

Each runbook execution needs a traceable execution record:

- Runbook ID and version/commit.
- Incident or experiment ID.
- Executor, reviewer, and approver.
- Environment, region, cluster, and resource IDs.
- Application, schema, and tool versions.
- Inputs used, with sensitive data redacted.
- Start/end timestamps of each step.
- Operation IDs, job IDs, and command outputs.
- Verification outputs and relevant metrics.
- Stop/rollback decisions and rationale.
- RTO/RPO, reconciliation, and SLO results.

Never store credentials, tokens, private keys, or unnecessary personal data in runbooks or execution records. Record references to secret managers and granted identities, never secret values.

### 13.1. Evidence must prove state

Examples:

- “Promote command ran” proves only that the client sent the command.
- “Control plane confirms new primary and no second primary” proves role state.
- “Read/write smoke tests and reconciliation passed” adds application and data evidence.

Every completion criterion requires a trustworthy observation source. Screenshots can assist, but retain outputs with timestamps, IDs, and repeatable queries.

## 14. Measuring runbook execution time

Measure step by step rather than only total duration:

| Milestone | Meaning |
|---|---|
| T0 | Incident or drill triggered |
| T_detect | Trigger confirmed |
| T_decide | Decision to run runbook approved |
| T_action | First recovery operation starts |
| T_service | Target functions resume serving |
| T_data | Data verified against invariants |
| T_backlog | Critical backlog processed or within threshold |
| T_steady | SLIs/SLOs and resources remain stable over window |

Total time can be broken into detection, decision, action, system wait, and verification. If a runbook meets RTO only by skipping approvals or reconciliation, results do not represent real operations.

RPO must be calculated from transaction watermarks or recovered data points, not inferred from command runtime. Explicitly note missing or uncertain data spans and how they are reconciled.

## 15. Testing repeatability across executors

A valuable verification technique is having someone who did not write the runbook execute it in a drill environment. The author only observes and notes where the executor had to ask questions or guess.

Evaluate:

- Can resources be identified accurately from the document?
- Is it clear which commands only inspect versus mutate state?
- Are expected outputs and verification methods understood?
- Are stop conditions recognized?
- Does the executor know how to handle timeouts/unknown operations?
- Can it be completed without tacit knowledge from the author?
- Is enough evidence gathered for a reviewer to sign off?

If two people follow the same procedure yet choose different targets, backups, or ordering, the runbook must clarify parameters and decision gates. Do not treat “the executor already knew how” as proof that the runbook is complete.

## 16. Change control and staleness

Runbooks go stale after changes to topology, resource names, APIs, permissions, schemas, backup policies, or tool versions. Bind each runbook to:

- Owner responsible for content.
- Version or commit.
- Date of last verification.
- System version used for verification.
- Related dependencies and documents.
- Review cadence or change-driven review triggers.
- Pass/fail status and action items from the latest drill.

When deployments change failover paths or backup formats, linked runbooks must be re-evaluated. Do not wait for scheduled reviews if a change invalidates prerequisites or commands in the document.

### 16.1. Avoiding duplicate configuration

Values such as region, cluster name, bucket, retention, or endpoints should not be manually copied across many places if an authoritative configuration source exists. Use parameters or controlled inventories, while always printing resolved targets for executor confirmation prior to action.

### 16.2. Managing secrets and permissions

Instructions must state required role or permission names, grant durations, and where credentials are obtained. Secrets must never be embedded in sample commands, shell history, or logs. Runbook verification must also prove least-privilege permissions suffice and actors are audited.

## 17. Runbook test scenarios

| Scenario | How to execute | What to verify |
|---|---|---|
| Backup restore | Restore backup into isolated target | Right backup chosen, integrity, and RPO |
| Replica failover | Promote replica after checking watermark | No split-brain, valid write path |
| Command timeout | Drop response after server receives operation | Operation queried before retrying |
| Partial failure | Fail a mid-procedure step | Stop conditions and compensation work |
| Wrong target input | Intentionally pass mismatched resource ID | Runbook fails closed before side effects |
| Permission failure | Revoke a required permission | Clear error, no half-finished state |
| Stale runbook | Run against environment with different version | Mismatch detected and halted |
| Missing telemetry | Drop a critical metric source | Recovery not confirmed when evidence lacks |
| Operator handoff | Second person resumes from checkpoint | Status and next steps are clear |
| Repeat execution | Rerun same drill or operation ID | No duplicate side effects created |
| RPO boundary | Restore from watermark near limit | Lost/retained transactions reconciled |
| RTO timing | Measure from trigger to recovery gates | Process-start not used as completion |

## 18. Example: restore runbook verification checklist

A checklist may include:

### Before restore

- [ ] Runbook ID/version and incident ID recorded.
- [ ] Target environment and resource ID confirmed.
- [ ] Backup ID, timestamp, checksum, and encryption key valid.
- [ ] Database/schema versions compatible.
- [ ] Capacity and permissions checked.
- [ ] No production traffic pointing to isolated target.

### After restore

- [ ] Restore operation completed with job ID.
- [ ] Database opens and integrity check passes.
- [ ] Schema/migrations in expected state.
- [ ] Watermark determines actual RPO.
- [ ] Business invariants reconciled.
- [ ] Application smoke tests pass.
- [ ] Evidence includes timestamps and confirmer.
- [ ] Target kept isolated until traffic-switch decision.

Checklists do not replace operational details. They help reviewers confirm critical conditions were checked.

## 19. Pass criteria

A runbook can be considered technically verified when:

- Triggers, scope, owners, and permissions are defined.
- Preconditions verify right environment and resources.
- Every step has action, expected result, verification, and stop conditions.
- Operations are safely repeatable or include pre-retry inspection procedures.
- Timeouts/unknown outcomes are handled via operation status or reconciliation.
- Restore/failover is verified across control plane, application, and business data.
- RTO/RPO are measured against defined milestones and watermarks.
- Evidence is traceable and reproducible.
- Another person can execute it without tacit knowledge.
- Failure branches, partial failures, and rollback/compensation have been drilled.
- Runbook version and owner are maintained.

If a step is marked pass merely because a command exited 0 without state verification, the runbook has not met verification criteria. If the drill environment differs from production in a material factor, document the limitation instead of claiming production recoverability is proven.

## 20. Common mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Describing intent only without commands or actions | Executors must guess | Record concrete actions and inputs |
| Using default targets | Impacts wrong cluster/region | Confirm IDs and fail closed |
| Checking only command exit codes | Unknown actual server state | Verify via control plane and applications |
| Retrying immediately after timeout | Can execute side effects twice | Query operation status first |
| Omitting stop conditions | Executors continue in unsafe states | Define stop points and escalation |
| Picking latest backup without inspecting | Picks incomplete or wrong backup | Check ID, checksum, and watermark |
| Measuring RTO until process start | Reports recovery sooner than reality | Measure until service/data/steady-state gates |
| Skipping data reconciliation | Service runs while business state is wrong | Check invariants and transactions |
| Only the author runs drills | Tacit knowledge goes undetected | Rotate executors |
| Not versioning runbooks | Stale instructions stay in use | Owner, version, and review triggers |
| Writing secrets into docs | Credential leaks and audit gaps | Use secret manager and temporary roles |
| Failing to archive execution evidence | Cannot prove or improve | Archive timestamps, IDs, outputs, and results |

## 21. Pre-conclusion checklist

- [ ] Runbook has clear ID, owner, version, and incident scope.
- [ ] Triggers and non-applicable conditions are defined.
- [ ] SERVICE/region/cluster/resource/backup confirmed by ID.
- [ ] Preconditions, permissions, and approvals explicitly stated.
- [ ] Every step has objective, inputs, action, and expected result.
- [ ] Every step has independent verification and stop conditions.
- [ ] Operations have idempotency or pre-retry inspection procedures.
- [ ] Timeouts are not treated as failures by default.
- [ ] Clear rollback/compensation or stop decision exists.
- [ ] Restore/failover verified across control plane, application, and data.
- [ ] Business invariants and transaction reconciliation pass.
- [ ] RTO/RPO calculated from evidenced milestones and watermarks.
- [ ] Another person executed or reviewed against the runbook.
- [ ] Partial failure, wrong target, and missing telemetry scenarios tested.
- [ ] Evidence archived securely without secrets.
- [ ] Runbook versioned with re-verification triggers when system changes.

A runbook is trustworthy only when actions are described clearly enough to repeat, outcomes are verified independently, and failure branches have safe stop points. Verifying through controlled drills exposes missing parameters, tacit knowledge, stale commands, and data verification gaps. When every step is tied to operation IDs, timestamps, expected results, stop conditions, and evidence, operations can repeat the procedure, measure real RTO/RPO, and improve recovery capabilities from data rather than guesswork.
