# Runbooks, Recovery Plans, and Checklists

A deployment pipeline may be well automated and still encounter incidents where the operations team does not know how to coordinate. On-call responders may be unsure who has authority to halt a rollout, which commands are safe to run, which dependencies must recover first, which data needs reconciliation, or which conditions allow re-enabling traffic. When knowledge is scattered across chat threads, tickets, and a few individuals' memory, recovery times lengthen and the risk of operator mistakes increases.

In **DEVOPS_DEPLOYMENT_FUNDAMENTALS**, runbooks, recovery plans, and checklists are integral parts of the deployment system. They turn operational knowledge into actionable, verifiable, and maintainable instructions. Good documentation must help responders identify the right situation, understand their authority, execute conditional steps, verify results, and stop safely when evidence does not match expectations.

This lesson covers designing, managing, and using these documents across application deployments, rollbacks, data recovery, and incident handling. The focus is on content concrete enough for action, safe enough to eliminate guesswork, and clear enough that someone who did not build the system can still coordinate effectively.

## 1. Distinguishing runbook, recovery plan, and checklist

The three document types support one another while answering different questions.

### Runbook: executing a specific task

A runbook describes how to execute an operational task with clear objectives and conditions. Examples:

- Deploying a release to staging.
- Halting a rollout when readiness fails.
- Shifting traffic to a standby regional endpoint.
- Rotating a workload's credentials.
- Investigating a registry pull failure.
- Reverting a deployment to a prior artifact.
- Draining a node for maintenance.

A runbook answers: **when to run, who may run it, what to prepare, how to execute, and how to confirm success?**

### Recovery plan: restoring a service or capability

A recovery plan describes how to bring a system or business capability back into service after an incident. Its scope is typically broader than a single operation and spans multiple teams or dependencies.

Examples:

- Recovering a service after losing a region.
- Restoring a database from backups and transaction logs.
- Recovering a release pipeline when a registry or identity provider suffers an outage.
- Recovering an application after a release causes data corruption.
- Restoring the ability to accept and process orders.

A recovery plan answers: **what are the recovery objectives, in what order must components recover, how is data protected, and what conditions permit reopening the service?**

### Checklist: confirming no condition is missed

A checklist is a set of items to confirm before, during, or after an activity. Examples:

- Pre-deployment checklist.
- Production readiness checklist.
- Rollback checklist.
- Database restore checklist.
- Post-incident verification checklist.

A checklist answers: **which critical conditions must be verified?**

A checklist does not replace a runbook when the operator needs exact commands or detailed sequencing. Nor should a runbook turn into an undifferentiated list that blurs conditions, actions, and outcomes.

### Quick comparison

| Document | Scope | Primary question | Output |
|---|---|---|---|
| Runbook | One task or scenario | How to execute? | Verified task state |
| Recovery plan | A service or capability | In what order to recover? | Service/data meeting recovery criteria |
| Checklist | A control checkpoint | Has everything been checked? | Evidence that conditions are met |

## 2. Documentation as part of operational workflows

A runbook is not reference material read only during an outage. It must tie directly into deployment workflows and live systems.

A complete operational workflow typically includes:

1. Trigger or start condition.
2. Owner and decision authority.
3. Prerequisites and required access.
4. Ordered actions.
5. Expected result per step.
6. Stop conditions and escalation paths.
7. Post-change verification.
8. Evidence and records to retain.
9. Cleanup or handoff.
10. How to update the document when the system changes.

If a step merely says "check the system" without naming metrics, endpoints, states, or evidence sources to inspect, the operator is forced to guess. If a step says "run deploy command" without specifying environment, artifact, and namespace, it risks hitting the wrong target.

### Documentation must match automation

If a pipeline already automates part of a workflow, the runbook must explicitly state:

- Which pipeline executes that step.
- Which inputs are passed in.
- How to identify the right run/release.
- How to inspect outputs and exit status.
- Which steps require approval.
- What happens if the pipeline is interrupted.
- How to resume or recover without creating duplicate side effects.

Never instruct operators to manually run a step owned by automation if doing so creates two competing sources of control.

## 3. Standard structure of a runbook

A runbook can follow this structure:

1. **Title and goal:** what problem the task solves.
2. **Scope:** service, environment, region, and related components.
3. **Trigger:** start conditions and activating signals.
4. **Owner:** accountable owner and approver.
5. **Impact:** expected impact and blast radius.
6. **Prerequisites:** required permissions, tools, artifacts, configs, and dependencies.
7. **Pre-checks:** states to confirm before acting.
8. **Procedure:** ordered execution steps.
9. **Expected result:** expected outcome after each step.
10. **Stop conditions:** when to halt or escalate.
11. **Verification:** how to verify technical and business outcomes.
12. **Rollback/recovery:** how to revert or recover.
13. **Evidence:** logs, release IDs, timestamps, and records to capture.
14. **Handoff:** remaining state and tasks for the next shift.
15. **Maintenance:** document owner, version, review date, and change history.

Not every runbook needs many pages. A simple task may fit on a single page, yet must still include trigger, target, stop conditions, and verification.

## 4. Defining triggers and applicability scope

Triggers must describe the scenario clearly enough for an on-call responder to tell whether the document applies.

Triggers may include:

- Pipeline reports rollout failure.
- Error rate breaches guardrail after a release.
- Registry returns Unauthorized on image pull.
- A region fails health policy checks.
- Database restore is requested under an incident.
- A certificate is nearing expiration.
- An approved maintenance change window begins.

### Attaching conditions and exclusions

For instance, a "Rollback orders-api" runbook may apply when:

- The new release is already receiving traffic.
- Evidence links errors to the release.
- The prior artifact still exists and is permitted for deployment.
- Current schema/data remain compatible with the prior artifact.
- The operator holds rollback permissions.

Do not apply automatically if:

- Failures stem from a shared dependency.
- A database migration broke backward compatibility.
- The prior artifact is missing from the registry.
- Two sites currently have ambiguous write ownership.
- The incident commander selected a forward-fix path.

Scope and exclusions prevent applying the right procedure to the wrong situation.

## 5. Assigning roles and decision authority

Deployment incidents often span multiple teams: application, platform, database, network, security, product, and support. Runbooks must clarify who executes and who decides.

Common roles:

- **Incident commander:** coordinates the incident, sets priorities, and owns overall decisions.
- **Service owner:** accountable for application behavior and recovery criteria.
- **Deployment operator:** executes or monitors deployment actions.
- **Database owner:** evaluates consistency, restores, migrations, and write authority.
- **Platform/network owner:** handles clusters, nodes, routing, and connectivity.
- **Security owner:** advises on credentials, access, and containment.
- **Communications lead:** updates affected groups on status.
- **Scribe:** logs timeline, decisions, and evidence.

One person can cover several roles in a small incident. What matters is keeping decision authority unambiguous.

### RACI for an operation

RACI can clarify:

- **Responsible:** directly performs the work.
- **Accountable:** holds final accountability.
- **Consulted:** must be consulted.
- **Informed:** must be kept updated.

Example:

| Activity | Service owner | Platform | Database | Incident commander |
|---|---|---|---|---|
| Pause rollout | A | R | I | C |
| Evaluate replication | C | I | R/A | I |
| Select failover option | C | C | C | A |
| Execute routing change | I | R | C | A |
| Verify business flows | R/A | C | C | I |

This table is illustrative. Actual RACI mappings must match the organization's structure and operational permissions.

## 6. Prerequisites and required access

Before starting, a runbook must list required conditions:

- Access permissions to the right environment and project/account.
- Supported tools/CLI and versions.
- Connectivity to clusters, registries, databases, or control planes.
- Exact artifact digest and config revision.
- Necessary secret references or workload identities.
- Approvals or change records if required by workflow.
- Ready capacity and dependencies.
- Backup/restore points when operations carry data risk.
- Contacts/escalation paths if a step fails.

Never put passwords, tokens, or private keys in a runbook. State only secret reference names, approved retrieval mechanisms, and minimum required permissions.

### Verifying identity before making changes

Production runbooks must require the operator to confirm:

- Current identity.
- Account/project/subscription.
- Cluster/context.
- Namespace.
- Region/site.
- Service and release.
- Artifact digest or package version.

If any value mismatches, stop before any write step. Never rely on default contexts or leftover values from a previous terminal session.

## 7. Designing verifiable steps

Each procedural step should contain four parts:

- **Action:** operation to execute.
- **Target:** exact resource affected.
- **Expected result:** observable state required.
- **Failure path:** action to take if the result is not met.

Example:

| Component | Content |
|---|---|
| Action | Check currently active release |
| Target | `orders-api` / production / region-a |
| Expected result | Release ID and digest match the change record |
| Failure path | Halt runbook; verify environment and release metadata |

Avoid unverifiable instructions such as "wait a bit", "verify it looks fine", or "adjust config if needed". Replace them with explicit timeouts, metrics, thresholds, and conditions.

### Using checkpoints

For multi-step tasks, place checkpoints after key actions:

- Artifact verified.
- Backup/restore point confirmed.
- Old primary fenced.
- Secondary promoted.
- Traffic shifted.
- Smoke tests passed.
- Business verification completed.

If a later step fails, checkpoints show what state the system reached and where resumption or recovery can begin.

## 8. Stop conditions and safety principles

Runbooks must state clearly when not to continue.

Common stop conditions:

- Target/environment mismatch.
- Artifact digest does not match release record.
- Missing permissions or approvals.
- Backup/restore point cannot be verified.
- Replication lag exceeds allowed RPO.
- Write authority cannot be determined.
- Split-brain risk detected.
- Health/metrics degrading past guardrails.
- Required dependency is unavailable.
- Command exits non-zero or output deviates from expectations.
- Operation could destroy data without a recovery path.

### Do not turn alerts or missing signals into a pass

If a check fails to run or telemetry is stale, the state is unknown/hold. Never treat "no errors seen" as proof of success when observability is broken.

### Bounding blast radius

Whenever possible, act on one replica, one node, one tenant, or a small slice of traffic first. Expand only after the checkpoint passes. For broad-impact or irreversible actions, require policy-based review and approval.

## 9. Runbook for deploying a release

A production deploy runbook can be divided into phases.

### Before deployment

- Confirm change record and owner.
- Confirm environment, region, and target.
- Verify artifact digest, signature/provenance, and release metadata.
- Check config revision and secret references.
- Check migration compatibility.
- Verify backup or recovery point if altering data.
- Check capacity, dependencies, and health baseline.
- Confirm rollback artifact and rollback conditions.
- Check dashboards, alerts, and on-call coverage.

### During deployment

- Pause competing releases if needed.
- Execute per the chosen rollout strategy.
- Monitor readiness, error rate, latency, and saturation.
- Confirm expected version/digest in each cohort.
- Do not promote if gates fail.
- Record timestamps, traffic shares, and checkpoint outcomes.

### After deployment

- Verify workloads and endpoints.
- Run safe smoke tests and business checks.
- Inspect metrics by version/cohort.
- Monitor through the observation window and relevant business cycles.
- Confirm migrations/jobs/queues completed.
- Update the release record and change record.
- Hand off to the next shift if monitoring continues.

## 10. Application rollback runbook

Rolling back an application involves more than swapping an image tag.

Before rolling back, verify:

- Does the prior artifact still exist and pull cleanly?
- Is the old configuration still compatible?
- Is the database schema compatible with the old binary?
- Can the old binary handle newly emitted messages/events?
- Which feature flags changed?
- Are background jobs currently running under the new version?
- Do business side effects require reconciliation?

### Sample rollback sequence

1. Confirm the incident and related release.
2. Pause rollout or automated promotion.
3. Capture currently running artifact/config.
4. Verify rollback artifact and compatibility.
5. Select the rollback target from the release record.
6. Update desired state or invoke managed rollback.
7. Monitor rollout back to the prior version.
8. Verify runtime digest and config.
9. Run smoke tests and business verification.
10. Monitor post-rollback guardrails.
11. Document remaining side effects or data reconciliation.

Under GitOps, rollback is usually a commit revert or a new commit restoring desired state. Direct cluster edits may be overwritten by the controller unless Git is updated properly.

### Conditions against blind rollback

Do not roll back to an old binary if the schema changed in a way the old binary cannot read. In that case, a forward fix, bridge release, or dedicated data recovery plan may be required.

Application rollback and data rollback are distinct decisions. Documentation must explicitly distinguish the scope of each.

## 11. Recovery plan for a service

A recovery plan must start from service and data objectives, not a list of commands.

Sections to include:

- Service criticality and owner.
- SLOs and business capabilities to restore.
- RTO/RPO by workload/data class.
- Dependency map and recovery sequence.
- Backup, replica, and restore procedures.
- Standby site/region.
- Identity, secrets, certificates, and network prerequisites.
- Capacity and degraded-mode operation.
- Verification criteria.
- Communication and escalation.
- Failback scenarios.
- Latest exercise results and open gaps.

### Classifying recovery capabilities

Distinguish between:

- **Restart:** restarting a process/instance.
- **Redeploy:** reapplying a known artifact and config.
- **Rollback:** reverting to an earlier app/config version.
- **Failover:** shifting role or traffic to another site/instance.
- **Restore:** restoring data from backups or logs.
- **Rebuild:** recreating resources from desired state/IaC.
- **Reconcile:** auditing and repairing data or event drift.

These actions are not interchangeable. Restarting does not recover lost data; rolling back does not automatically undo schema changes; failing over does not automatically ensure the newest replica state.

## 12. Identifying dependencies and recovery order

Applications typically rely on multiple layers:

- DNS and networking.
- Identity provider and secret manager.
- Registry and package repositories.
- Databases and caches.
- Queues/event brokers.
- Object storage.
- Configuration/feature flag services.
- Certificate authorities.
- Observability and alerting.
- External APIs/payment providers.

A recovery plan should identify which dependencies must be up before the application can start and which are only needed for specific features.

### Dependency graph

Example recovery sequence:

~~~mermaid
flowchart TD
    A[Network and identity] --> B[Secrets and certificates]
    B --> C[Database and storage]
    C --> D[Queue and cache]
    D --> E[Application workloads]
    E --> F[Ingress and traffic]
    F --> G[Smoke tests and business verification]
    G --> H[Resume background jobs]
~~~

This order is illustrative. Some architectures need queues before applications; some workloads can run read-only before write paths are ready. Runbooks must reflect real dependencies and per-capability conditions.

### Avoiding circular dependencies

If an application needs to call service A to start, while service A requires the application to recover, the plan has a circular dependency. Define a bootstrap mode, degraded mode, or decoupling sequence to break the cycle.

## 13. Data recovery and restore controls

A database restore can overwrite live data or rewind the system prior to committed transactions. Thus, runbooks must distinguish restore targets and locations.

Specify clearly:

- Database/cluster and environment.
- Backup ID or snapshot timestamp.
- Log position/LSN/transaction boundary if using point-in-time recovery.
- Target database/namespace.
- Write traffic isolation mechanism.
- Execution permissions and approval.
- Required encryption keys and access.
- Estimated duration and storage capacity.
- Post-restore validation.
- Cutover decision and rollback path.

### Restore is not always an overwrite

You can restore to a separate cluster, validate the data, and then cut over. This preserves the original source for investigation and reduces accidental overwrite risk.

Never run a restore against a production target without confirming backup, target, and data consequences. For point-in-time recovery, explicitly state target timestamp and time zone.

### Post-restore verification

- Database opens and integrity checks pass.
- Schema/version matches expectations.
- Record counts and watermarks look reasonable.
- Constraints/indexes function properly.
- Applications read/write cleanly under safe tests.
- Queue/event offsets are reconciled.
- Critical data undergoes reconciliation.
- New baseline backup taken post-recovery if policy mandates.

## 14. RPO, RTO, and recovery criteria

RTO and RPO must be recorded by service or data class.

- **RTO:** maximum acceptable time to restore a capability.
- **RPO:** acceptable data loss expressed as a time interval or transaction boundary.

Qualitative examples:

| Capability | Target RTO | Target RPO | Verification |
|---|---|---|---|
| Public read API | Short | Brief stale data acceptable | Request success and latency |
| Order creation | Per business requirement | Very low | Transaction and ledger reconciliation |
| Analytics pipeline | Can be longer | Per event retention | Backlog fully processed |
| Audit records | Per policy | Very low | No missing sequence/watermarks |

Do not set a single uniform number across every component. A service might restore its API in 10 minutes yet need extra time to verify data or drain backlogs.

### Technical recovery vs. business recovery

- **Technical recovery:** processes, endpoints, and dependencies operate.
- **Business recovery:** users complete business flows, data is consistent, and backlogs are processed.

Do not close an incident merely because the health endpoint returns 200 if transactions or data remain unreconciled.

## 15. Communication plan during deployment and recovery

Runbooks must specify who gets updated, via which channels, and how often. Updates must enable coordination without leaking secrets or sensitive data.

A status update may include:

- Incident/change ID.
- Affected service and environment.
- Start time and current status.
- Observed impact.
- Actions underway.
- Confirmed decisions.
- Remaining risks or limits.
- Next update time.
- Owner or contact group.

### Distinguishing facts, hypotheses, and decisions

- **Fact:** registry returned Unauthorized on node pool B.
- **Hypothesis:** credential provider may not have received the new token yet.
- **Decision:** pause rollout and inspect identity binding.
- **Outcome:** after fixing binding, pulls succeeded on the test node group.

Separating these categories prevents turning unverified hypotheses into conclusions. Record timestamps and decision-makers.

### Communication with user impact

If an incident affects users, use organizationally approved messaging and avoid asserting root causes or ETAs without evidence. Internal updates and external notices may carry different levels of detail.

## 16. Evidence, timelines, and change records

Important operations must leave traceable evidence.

Useful fields:

- Change/incident ID.
- Service, environment, region, and resource.
- Release ID, artifact digest, and config revision.
- Executing person or automation identity.
- Timestamp and time zone.
- Commands or action identifiers executed.
- Exit status and expected result.
- Before/after metrics.
- Approval and decision records.
- Links to logs, traces, dashboards, or tickets.
- Side effects and follow-up monitoring items.

Never store passwords, tokens, private keys, or Secret contents in records. Use non-sensitive secret references or identifiers.

### Recording incident timelines

Timelines should distinguish:

- Detection.
- Confirmation.
- Incident declaration.
- Rollout pause.
- Technical changes.
- Traffic shifts.
- Service recovery.
- Business verification.
- End of monitoring.

Timelines help measure actual RTO and pinpoint delay sources. Timestamps must be synchronized and include explicit time zones.

## 17. Lifecycle checklists for deployment

Checklists can be split across checkpoints instead of one long list.

### Pre-deployment

- [ ] Change record has owner and scope.
- [ ] Target environment/region/namespace verified.
- [ ] Artifact digest and provenance valid.
- [ ] Config revision and secret references correct.
- [ ] Schema/message compatibility evaluated.
- [ ] Capacity and dependencies ready.
- [ ] Health baseline and guardrails observable.
- [ ] Rollback/recovery path available.
- [ ] On-call and escalation contacts identified.
- [ ] Approval gates passed if required by policy.

### During deployment

- [ ] Rollout matches strategy and cohort.
- [ ] Each gate produces a clear outcome.
- [ ] Exit statuses and controller states checked.
- [ ] Runtime version/digest matches desired state.
- [ ] Readiness and smoke tests pass.
- [ ] Error rate/latency/saturation within guardrails.
- [ ] No unplanned migrations or background jobs running.
- [ ] No promotion while telemetry is stale or samples insufficient.

### Post-deployment

- [ ] Critical business flows verified.
- [ ] Metrics per version/cohort pass.
- [ ] Queues/backlogs and scheduled jobs normal.
- [ ] Data integrity and migration state confirmed.
- [ ] Alerts and dashboards reflect new release.
- [ ] Release/change record updated.
- [ ] Handoff and observation window defined.
- [ ] Docs updated if inaccurate steps were discovered.

## 18. Rollback checklist

Before rollback:

- [ ] Release and linked cause identified.
- [ ] Rollout paused and evidence preserved.
- [ ] Target artifact/config identified.
- [ ] Prior artifact still pullable and verified.
- [ ] Schema/message compatibility assessed.
- [ ] Background jobs and side effects reviewed.
- [ ] Appropriate permissions and approvals obtained.
- [ ] Responder assigned to watch post-rollback metrics.

After rollback:

- [ ] Desired state/runtime version matches target.
- [ ] New replicas Ready.
- [ ] Smoke tests and business checks pass.
- [ ] Error rate/latency back to acceptable levels.
- [ ] No two versions performing uncontrolled concurrent writes.
- [ ] Data reconciliation recorded.
- [ ] Incident/change record updated with outcome.
- [ ] Root cause converted into follow-up action.

## 19. Disaster recovery and failover checklist

### Before failover

- [ ] Incident and failure domain confirmed.
- [ ] Primary/secondary roles identified.
- [ ] Replication lag/watermark checked.
- [ ] Expected RPO and data loss risk documented.
- [ ] Fencing or write ownership protocol ready.
- [ ] Secondary has artifacts/configs/secrets/certificates.
- [ ] Capacity and dependencies sufficient for degraded/full load.
- [ ] Authorized decision-makers engaged.

### During failover

- [ ] Old primary fenced or write access revoked.
- [ ] Secondary promoted per procedure.
- [ ] Database/queue roles and consistency verified.
- [ ] Workload readiness passes.
- [ ] Routing shifted incrementally.
- [ ] Connection draining/reconnection handled.
- [ ] Business transaction tests pass.
- [ ] Per-site metrics and traffic monitored.

### After failover

- [ ] Single write authority confirmed.
- [ ] Transactions/events near watermark reconciled.
- [ ] Queue/scheduler ownership accurate.
- [ ] Actual RPO/RTO recorded.
- [ ] Old site prevented from rejoining as writer prematurely.
- [ ] Failback plan has separate owner and criteria.
- [ ] Incident record and communications updated.

## 20. Database restore checklist

- [ ] Correct database/cluster/environment identified.
- [ ] Backups and log chain verified.
- [ ] Separate restore target used or overwrite approval obtained.
- [ ] Point-in-time and time zone clear.
- [ ] Encryption keys and access ready.
- [ ] Write traffic controlled.
- [ ] Restore completed with successful exit status.
- [ ] Integrity/schema/index validation passes.
- [ ] Record counts/watermarks/business invariants look reasonable.
- [ ] Safe application tests pass.
- [ ] Queue/event offsets reconciled.
- [ ] Cutover and rollback paths confirmed.
- [ ] New backup created per policy.

## 21. Example runbook: halting a rollout and reverting to a prior release

The example below illustrates runbook structure. Service names, environments, and commands must be replaced with verified configurations from the actual system.

### Goal and trigger

- Service: `orders-api`.
- Environment: production.
- Trigger: new rollout violates error-rate guardrail or business smoke tests fail.
- Owner: service owner and deployment operator.
- Decision authority: incident/change authority per policy.
- Expected outcome: prior release restored and business path operating.

### Prerequisites

- Current and prior release IDs identified.
- Prior artifact digest still present in registry.
- Compatible config revision.
- Database/schema compatibility evaluated.
- GitOps repository and controller operational.
- Dashboards and on-call ready to monitor.

### Procedure

1. Confirm service, production target, and release ID.
2. Pause automated rollout or promotion.
3. Capture metrics, events, logs, and digest of current release.
4. Verify artifact/config revision to roll back to.
5. Check compatibility with current schema and messages.
6. Create revert/rollback change via config management mechanism.
7. Review/approve per policy.
8. Let controller reconcile desired state.
9. Monitor rollout and verify runtime digest.
10. Run smoke tests without real transactions or using safe test accounts.
11. Inspect error rate, latency, and business metrics.
12. Record results and side effects needing reconciliation.

### Stop conditions

- Cannot identify prior release.
- Prior artifact missing or signature invalid.
- Current schema incompatible with old binary.
- Write ownership unclear.
- Controller or target environment mismatch.
- Rollback increases errors or introduces data inconsistency.

If a stop condition occurs, hold the rollout in a safe state, escalate to the owner, and select an appropriate forward fix or recovery plan. Do not proceed by guessing digests or directly editing multiple resources.

### Verification

- Runtime image digest matches rollback target.
- Git desired state matches runtime.
- Workloads Ready and endpoints healthy.
- Business smoke tests pass.
- Metrics remain healthy through observation window.
- No rollout controller is still promoting the new release.
- Incident/change record contains complete evidence.

## 22. Example recovery plan: losing a region

### Goal

Restore critical capabilities in the standby region within the service's defined RTO/RPO limits.

### Activation

- Regional health checks fail from multiple vantage points.
- Service owner and incident commander confirm failure.
- Primary cannot serve or is unsafe to continue accepting writes.

### Workstreams

| Workstream | Primary owner | Required outcome |
|---|---|---|
| Incident coordination | Incident commander | Clear scope, priorities, and decisions |
| Data | Database owner | Safe replica/restore and write authority |
| Platform | Platform owner | Workloads and dependencies ready |
| Network/routing | Network/platform | Traffic routed to target site |
| Application | Service owner | Business flows functioning |
| Communication | Communications lead | Stakeholders receive accurate updates |

### Recovery sequence

1. Confirm incident and pause unrelated changes.
2. Identify priority capabilities and data classes.
3. Inspect replication watermark and RPO.
4. Fence old primary or verify protocol revoked write authority.
5. Promote data service via dedicated runbook.
6. Verify queues, object storage, secrets, and certificates.
7. Scale applications in the standby site.
8. Verify readiness and dependencies.
9. Shift traffic incrementally.
10. Run smoke tests and transaction verification.
11. Reconcile data near failover timestamp.
12. Monitor SLOs, capacity, and business outcomes.
13. Record actual RTO/RPO and failback plan.

### Completion criteria

- Target site receives intended traffic.
- Single write authority confirmed.
- Data integrity and reconciliation meet criteria.
- Priority business capabilities operate.
- Metrics and capacity within thresholds.
- Remaining tasks have owners and deadlines.
- Failback is managed as a separate change.

## 23. Testing and rehearsing runbooks

A runbook never exercised in an equivalent environment is merely a hypothesis. Exercises expose outdated commands, missing permissions, overlooked dependencies, and actual durations that run longer than estimated.

Formats:

- **Tabletop exercise:** teams walk through scenarios and decisions without touching live systems.
- **Dry run:** run checks and simulate steps without applying impactful changes.
- **Staging exercise:** rehearse in a representative environment.
- **Game day:** inject a bounded failure condition and observe the response.
- **Restore drill:** restore a real backup into an isolated environment.
- **Failover drill:** shift traffic/roles within an approved scope.

### Scenarios to test

- Registry unreachable.
- Expired credentials.
- Architecture-incompatible image.
- Readiness fails after release.
- Partially completed migration.
- Primary database loses connectivity.
- Replication lag exceeds threshold.
- DNS resolvers retain stale cache.
- Secondary lacks capacity.
- Restore point unusable.
- Operator lacks permissions.
- Automation interrupted between checkpoints.

### Measuring outcomes

Record:

- Time to locate the runbook.
- Time to identify the right owner.
- Time to decision.
- Execution time per step.
- Achieved RTO/RPO.
- Which steps were unclear or failed to run.
- Which decisions lacked clear authority.
- Which evidence was missing.
- Follow-up actions, owners, and deadlines.

Do not judge only the operator. If documentation is wrong or the system lacks permissions, that is a process flaw that must be fixed.

## 24. Versioning and ownership of documentation

Runbooks go stale when services rename, clusters switch contexts, CLI flags change, or secret providers update authentication mechanisms.

Every document should include:

- Document ID.
- Service/component.
- Owner team.
- Technical reviewer.
- Operational reviewer.
- Version or Git revision.
- Last reviewed date.
- Next review trigger/date.
- Related runbooks/recovery plans.
- Change history.

### Event-driven reviews

Beyond scheduled periodic reviews, update documentation when:

- Architecture or dependencies change.
- Deployment strategy changes.
- Registry, identity, or secret manager changes.
- DNS/global routing changes.
- Schema or data recovery procedures change.
- A runbook step proves wrong during an incident/drill.
- RTO/RPO or business priorities change.

Undocumented ownership usually leads to unmaintained docs. Every critical runbook needs an owning team and a change review mechanism.

### Docs as code

Store docs near code/configs when appropriate, use pull requests for reviews, and rely on version history for traceability. Automated checks can verify:

- Links and paths still exist.
- Code blocks have valid syntax.
- Commands contain no secrets.
- Placeholders are clearly marked.
- Mutating operations include targets and expected results.
- Terms/fields remain consistent.
- Owner and review dates are valid.

Operational docs still require live rehearsal; Markdown linting does not prove commands are safe or valid against production.

## 25. Content quality and usability during incidents

Responders read runbooks under time pressure. Content must be scannable and make the next step obvious.

Principles:

- Put triggers, impact, and stop conditions at the top.
- Use action-oriented headings.
- Keep one clear goal per step.
- Specify environment and target explicitly.
- Place commands right next to the step using them.
- Distinguish read-only commands from mutating commands.
- State expected output or observable state.
- Explain placeholders and how to populate values.
- Do not bury critical conditions in footnotes.
- Link to relevant dashboards and owners.
- Provide a quick-path summary for emergencies if the document is long.

### Avoiding vague placeholders

Do not write:

~~~bash
kubectl --context CONTEXT apply -f FILE
~~~

without explaining where `CONTEXT` and `FILE` come from. Explicitly mark placeholders, their source values, and how to confirm the target before running. Never present an example containing a production name as though it can be copied and executed verbatim.

### Separating read-only and mutating actions

Label steps clearly:

- Read-only inspection.
- Reversible change.
- Potentially disruptive change.
- Destructive/irreversible action.

For destructive actions, state approvals, backups, target confirmation, and stop conditions before the command. Readers should never have to infer impact severity.

## 26. Common anti-patterns

- **Runbooks that are just command lists:** missing triggers, targets, expected results, and failure paths.
- **No owner:** nobody knows who maintains it or decides.
- **Relying on default context:** risks operating on the wrong cluster/account.
- **Putting secrets in docs:** credentials copy widely and linger long.
- **No stop conditions:** operators keep going despite mismatched evidence.
- **No verification:** command completion gets mistaken for service recovery.
- **Rollbacks ignoring schemas:** old binary cannot read new data.
- **Recovery plans just saying "restore backup":** missing target, point-in-time, validation, or cutover.
- **Checklists only:** fail to explain what to do when an item fails.
- **Unrehearsed documentation:** commands or permissions may be obsolete.
- **No timeline recorded:** hard to evaluate RTO and delay causes.
- **Blurring facts and hypotheses:** operations teams act on unverified conclusions.
- **No failback plan:** old site brought back prematurely.
- **No evidence saved:** impossible to trace or improve workflows.
- **Overlong docs without table of contents/quick path:** responders cannot find needed steps quickly.

## 27. Runbook and recovery plan governance checklist

### Ownership and scope

- [ ] Every document has an owner and reviewer.
- [ ] Service, environment, region, and component are stated.
- [ ] Triggers and non-applicability conditions are described.
- [ ] RTO/RPO and business priorities have confirmed sources.
- [ ] Roles and decision authorities are clear.

### Execution content

- [ ] Prerequisites and access are listed.
- [ ] Identity and target must be verified.
- [ ] Every action has an expected result.
- [ ] Stop conditions and escalation paths exist.
- [ ] Read-only and mutating actions are distinguished.
- [ ] Rollback/recovery paths are stated.
- [ ] Zero literal secrets or credentials appear.

### Verification and evidence

- [ ] Health, SLI/SLO, and business checks are defined.
- [ ] Data integrity and dependency checks have criteria.
- [ ] Release/incident IDs and timestamps are recorded.
- [ ] Checkpoint outcomes are traceable.
- [ ] Handoff and follow-up owners are clear.

### Maintenance and exercises

- [ ] Version and review dates are recorded.
- [ ] Documentation updates when architecture changes.
- [ ] Links, commands, and placeholders are checked.
- [ ] Rehearsed in an appropriate environment.
- [ ] Actual RTO/RPO measured.
- [ ] Gaps from drills/incidents have owners and deadlines.

## Conclusion

Runbooks guide a specific task; recovery plans coordinate restoring services and data; checklists verify critical conditions. All three rest on the same foundation: clear scope, owners and decision authority, prerequisites, verified targets, steps with expected results, stop conditions, verification, and evidence.

For application deployments, prepare procedures for deploy, rollback, failover, restore, and failback ahead of time. Docs must align with automation, contain no secrets, separate read-only inspections from mutating operations, and clearly define when to stop. Regular drills, measuring actual RTO/RPO, and updating docs after every change enable operations teams to recover consistently, reduce reliance on individual memory, and avoid turning a technical issue into a coordination failure.
