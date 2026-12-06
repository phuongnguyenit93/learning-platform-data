# Defining Decision Criteria Before Deployment

When a release encounters problems, the operations team often has to decide in a short time: continue the rollout, pause to investigate, roll back to a previous version, or roll forward with a bug fix. If discussions only begin after an incident has already occurred, the team easily loses time finding decision-makers, assessing impact, and checking whether data is still compatible with the old version.

Therefore, recovery decisions must be prepared before deployment. The team must identify the change's risks, stop conditions, rollback feasibility, data constraints, recovery objectives, authorized decision-makers, and verification steps. In DEVOPS_DEPLOYMENT_FUNDAMENTALS, this forms the basis for choosing the right action when a rollout fails to meet requirements and reduces the time the system spends in an unstable state.

## 1. Why Define Criteria Before Release?

Both rollback and roll-forward can introduce additional risk if executed at the wrong time. Rolling back old code while the schema has changed can prevent the application from reading data. Rolling forward a quick fix when the root cause is unclear can widen the blast radius. Continuing a rollout while metrics degrade can expose the error to more users.

Defining criteria before release helps the team:

- Recognize which signals require an immediate stop and which require further observation.
- Know whether rollback is feasible across artifacts, configuration, schema, and data.
- Choose roll-forward when data changes are irreversible or the old version is no longer compatible.
- Limit blast radius by stopping traffic growth, isolating cohorts, or holding undeployed regions.
- Shorten decision time through pre-agreed thresholds, roles, and runbooks.
- Ensure sufficient personnel, access permissions, artifacts, and resources are available for recovery.

A good recovery plan does not merely state "can roll back." It must describe what state to roll back to, what conditions permit it, what data may be affected, who executes it, and how to confirm the service has recovered.

## 2. Classifying Changes and Risk Levels

Before selecting a rollout strategy, classify the change by its potential impact if an error occurs. Not all releases carry the same level of risk.

| Change Type | Risks to Assess | Required Pre-Release Evidence |
|---|---|---|
| UI or low-state logic changes | Functional, display, or interaction bugs | Smoke tests and regression tests for primary flows |
| API or contract changes | Incompatible old consumers, integration errors | Contract tests and supported version matrix |
| Schema or data changes | Data loss, incorrect mapping, rollback unable to read schema | Migration plan, backup/restore tests, compatibility evidence |
| Routing or network changes | Requests routed to wrong backend, lost connectivity, or boundary violations | Route diff, health checks, and path testing |
| IAM, secret, or policy changes | Loss of legitimate access or overly broad permissions | Policy review, access tests, and audit plan |
| Platform or runtime changes | Multiple services affected, hard to isolate root cause | Compatibility tests, capacity checks, and recovery procedures |

Risk assessment must consider both probability and severity of consequences. A rare bug that could lose transactional data requires stricter controls than a display bug that can be fixed quickly. User scope, number of regions, dependency depth, and recoverability also influence the decision.

## 3. Defining Blast Radius and Isolatable Scope

Blast radius is the scope of systems or users that could be affected if a change causes an error. Before release, know whether the change impacts:

- One service or multiple dependent services.
- One namespace, cluster, region, or all of production.
- One cohort, tenant, or all users.
- One request type or all business flows.
- A subset of data or the entire database.
- One worker pool, queue, or the entire background processing pipeline.

Whenever possible, rollout should start with a small scope: a canary pool, one region, an internal tenant, or a group of nodes. Stop conditions must specify how to prevent further expansion, such as freezing traffic weights, pausing the controller, halting promotion to subsequent regions, or locking migration workers.

Do not treat rollback as the only way to reduce blast radius. Sometimes stopping traffic to the faulty backend, turning off a feature flag, or isolating a consumer is faster and less risky while the team investigates. These operations also need to be prepared and tested.

## 4. Defining Decision States

A release process should clearly define the states that can be chosen when anomalies appear.

| State | When Used | Primary Action |
|---|---|---|
| Continue | Gates pass, signals are stable, and observation sample is sufficient | Continue rollout as planned |
| Pause | Anomalies require investigation or data is not yet reliable enough | Stop expanding, hold current traffic, and gather evidence |
| Stop | Critical conditions fail or risk of escalating impact exists | Prevent subsequent deployment steps and protect the system |
| Rollback | Previous version remains compatible and can safely recover | Restore artifact/config/route to a known-good state |
| Roll-forward | Old version is no longer safe/compatible or fixing is faster and lower risk | Deploy a new fix through required gates |
| Mitigate | Impact can be reduced without needing to swap artifacts yet | Disable feature, reduce traffic, isolate dependency, or limit concurrency |

Pause and stop are not the same. Pause typically holds the current state to investigate; stop prevents subsequent actions because a threshold has been breached. Rollback and roll-forward are recovery options and must be chosen based on compatibility and data state.

## 5. Setting Technical and Business Guardrails

Guardrails are measurable conditions used to decide whether a rollout may proceed or must stop. Combine technical signals with business signals.

### Technical Signals

- Error rate, timeouts, and failed request rate.
- p95/p99 latency by route and version.
- CPU, memory, throttling, connection pools, and disk I/O.
- Readiness, restarts, available replica count, and startup time.
- Queue depth, consumer lag, database locks, and replication lag.
- Smoke test pass/fail rate and contract error count.

### Business Signals

- Payment or order creation success rate.
- Workflow completion rate and abandoned transaction count.
- Duplicate records, invalid states, or quarantined items.
- Increase in support tickets or complaints after release.
- Domain-specific risk metrics such as mispriced transactions or cross-tenant access.

Guardrails need thresholds, evaluation windows, minimum sample sizes, and rules for handling missing telemetry. For example, an elevated error rate over the first few requests may be due to an insufficient sample; however, cross-tenant authorization errors or data loss require an immediate stop regardless of volume.

Thresholds should be based on SLOs, operational history, and service risk. Avoid applying the same percentage threshold uniformly across all APIs and business operations.

## 6. Distinguishing Warning, Stop, and Recovery Thresholds

Some teams use the same number for alerting and rollback, making decisions either overly sensitive or too slow. Distinguish between:

- **Warning threshold:** requires operator review, though not necessarily halting the rollout.
- **Pause threshold:** halts expansion to investigate or wait for more data.
- **Stop/rollback trigger:** a condition severe enough to block the release from continuing and trigger a recovery plan.
- **Recovery threshold:** conditions that must be met after recovery to reopen traffic or resume normal operations.

For instance, a slight rise in p95 latency might trigger a warning; a sustained increase across an observation window might trigger a pause; transaction errors or security violations might require an immediate stop. After a rollback, confirm that error rates and latency return to acceptable ranges, new requests reach the stable version, and no background tasks continue failing.

These criteria must be defined before deployment. Do not adjust thresholds after seeing adverse results merely to let a release pass a gate.

## 7. Assessing Rollback Feasibility Before Deployment

Rollback is only feasible when the components needing restoration still exist and remain compatible. Before release, check at least:

**Artifact:** the previous version remains in the registry, its digest is known, its signature and provenance are verifiable, and it can be pulled within the required recovery time.

**Configuration:** configurations, manifests, secret references, and routing policies of the previous version are saved and still valid.

**Runtime:** the platform, APIs, and dependencies still support the old version; no mandatory runtime change prevents the old artifact from running.

**Data/schema:** the old version can read current data; migrations have not dropped or irreversibly changed data semantics.

**Capacity:** enough resources remain to run the old version again, especially if the new rollout changed replica counts or resource allocations.

**Stateful work:** in-flight sessions, queues, transactions, and jobs can be safely processed or continued.

**Routing:** traffic can be shifted back to the old backend and propagation verified across gateways, load balancers, or service meshes.

If any condition is unmet, explicitly document the rollback limitation and prepare a corresponding roll-forward or data recovery plan. Do not wait until an incident to discover that the old artifact was purged or the schema is incompatible.

## 8. Assessing Roll-Forward Feasibility

Roll-forward involves deploying a fix or newer version to resolve an issue. This approach is typically appropriate when:

- The old version cannot read transformed data.
- A migration has performed an irreversible change.
- A security vulnerability requires a new patch rather than reverting to an exploitable version.
- The bug can be fixed with a small change that can be tested quickly without increasing risk.
- Rollback causes greater downtime or state loss than deploying a fix.

Roll-forward does not mean skipping testing. The fix still needs a new artifact, appropriate tests, compatibility checks, review, and a controlled rollout. If time is critical, a pre-defined streamlined test suite for hotfixes may be used, but security, data, or core checks should not be bypassed.

Before release, define who can approve a hotfix, how emergency artifacts are built, minimum verification steps, and conditions for returning to the standard release process afterward.

## 9. Checking Data and Schema Compatibility

This is often the deciding factor in whether a rollback is safe. Build a matrix mapping application versions to schema/data states throughout the rollout.

| Data State | Old Version | New Version | Handling Approach |
|---|---|---|---|
| Old schema, not yet migrated | Likely compatible | Only compatible if it supports the old schema | Code can be deployed first following the expand pattern |
| Expanded schema, new optional fields | Usually compatible if independent of new fields | Can read/write new fields | Maintain dual-version compatibility |
| Backfill in progress | Must know which data was migrated | Must handle both old and new records | Pause workers, preserve checkpoints, and verify |
| Contracted schema / old fields dropped | Likely incompatible | Compatible with new schema | Code rollback may be unsafe |
| Lossy data transformation | May be unrecoverable by old code | Depends on mapping | Requires backup/restore or roll-forward |

With expand–migrate–contract, the team can add new structures in a way that keeps the old version working, migrate data incrementally, switch the application to read the new structure, and only drop old structures after the rollback window closes. This extends the period during which both versions remain compatible.

If a migration is irreversible, clearly identify the point of no return. Past that point, rolling back the old artifact may be prohibited and roll-forward becomes the primary option.

## 10. Recovery Objectives and Decision Time

Plans must align with the service's recovery objectives:

- **RTO (Recovery Time Objective):** maximum desired time to restore the service to an acceptable operating level.
- **RPO (Recovery Point Objective):** maximum acceptable data loss, typically expressed as time or data volume.
- **Detection time:** time from error onset to detection.
- **Decision time:** time to determine the recovery action.
- **Execution time:** time to perform rollback, roll-forward, or mitigation.
- **Verification time:** time to confirm the service and data have returned to an acceptable state.

RTO is not merely the time to run a rollback command. It encompasses detection, decision, execution, and verification. If a runbook takes 5 minutes to switch routes but 30 minutes to determine whether the schema is compatible, total recovery time still breaches the objective.

RPO must be considered when recovery actions could lose or discard written transactions. For databases, know up to what point backups, snapshots, replication, and transaction logs can recover. Do not claim a zero-data-loss rollback without testing restore and reconciliation.

## 11. Preparing Decision-Makers and Execution Permissions

During an incident, it must be clear who decides to halt a rollout, who approves rollback/roll-forward, and who executes the operations. Roles can be assigned as:

- **Release owner:** understands the change contents, artifacts, and executed gates.
- **Service owner:** assesses business impact and severity.
- **Incident commander or coordinator:** synthesizes information and coordinates decisions during an incident.
- **Operator:** executes operations within granted permissions and verifies state.
- **Data owner/DBA:** evaluates schema, migrations, backups, and data integrity.
- **Security approver:** participates when changes involve permissions, credentials, or security incidents.

For small services, one person may hold multiple roles; however, production permissions and approval conditions must remain clear. If break-glass access exists, it needs trigger conditions, expiration, auditing, and post-incident review.

The runbook must specify contact channels and escalation paths. The team should not have to locate database permission holders or dependency owners for the first time while a release is actively failing.

## 12. Runbooks and Evidence to Prepare

Before release, prepare an immediately usable recovery information package:

- Release ID, current artifact digest, and previous version's digest.
- Deployment plan, target ID, scope, and routing policy revision.
- Before/after configurations and corresponding secret references.
- Migration ID, checkpoints, watermarks, and backfill status.
- Backup/snapshot references along with the latest restore evidence.
- Dashboards, log queries, trace queries, and smoke tests to run.
- Commands or procedures for pause, stop, rollback, roll-forward, and mitigation.
- Recovery confirmation criteria and responsible owners.

Runbooks should be tested in staging or appropriate drills. A documented command that lacks execution permissions, has wrong parameters, or depends on an expired artifact is not a reliable recovery plan.

## 13. Sample Decision Matrix

The matrix below illustrates turning signals into actions. Specific thresholds must be tuned to each service's SLOs and risk level.

| Observed Situation | Additional Checks | Priority Action |
|---|---|---|
| Critical smoke test fails before opening traffic | Verify target, version, dependencies, and test harness | Stop rollout; fix configuration or roll back if the new version cannot recover |
| Canary latency rises slightly, error rate stable, small sample | Extend observation time, segment by route and workload | Pause, do not increase traffic yet |
| Error rate breaches guardrail persistently and traces point to code bug | Verify whether previous artifact, schema, and data are compatible | Roll back if compatible; otherwise, controlled roll-forward |
| Authorization error or cross-tenant access | Verify scope, audit logs, and exposure level | Stop immediately, isolate route/feature, and trigger security incident process |
| Migration already contracted schema, old version cannot read | Check backup/restore and data state | Prioritize roll-forward or controlled data recovery |
| External dependency fails simultaneously across both versions | Compare stable/canary, dependency health, and retry pressure | Mitigate dependency, pause rollout; do not roll back code if unrelated |
| One region fails, other regions stable | Determine infrastructure vs. artifact error and region isolation capability | Halt promotion in failed region, preserve healthy regions, and recover separately |

The matrix is a starting point for discussion, not a substitute for incident assessment. When signs of data loss, unauthorized access, or safety impact appear, prioritize limiting impact and preserving evidence before making changes that could destroy current state.

## 14. Example: Post-Rollout Decision for Orders API

Suppose `orders-api` version `4.3.0` is deployed as a 5% canary. In the first few minutes, p99 latency increases and order creation success rate drops. The team pre-defined three conditions:

- If errors appear only on canary and the schema remains compatible with `4.2.1`, stop canary traffic and roll back.
- If a migration has converted data into a new format unreadable by `4.2.1`, do not roll back code directly; roll forward or recover data per plan.
- If permission errors or severe data discrepancies occur, halt expansion immediately and trigger the incident process regardless of affected request percentage.

The team pauses the rollout, keeps 95% of traffic on stable, and collects traces. Traces show errors occurring when writing the `delivery_state` field; schema inspection confirms the migration added the new field without removing the old one. Version `4.2.1` can still read current data, so code and route rollback are feasible. The team verifies the old artifact, shifts traffic back to stable, runs smoke tests, and reconciles orders created during the canary window.

Had the migration instead dropped the old field and data could not be reversed, the team would keep the rollout halted, evaluate backup recovery feasibility, and prioritize a fix compatible with the current schema. Pre-defined decision criteria enabled the team to choose based on actual data rather than gut reaction.

## 15. Rehearsing and Updating Criteria After Each Release

Rollback/roll-forward criteria can become outdated as artifacts, schemas, dependencies, permissions, or architectures evolve. Re-verify them on every significant-risk release and rehearse periodically.

A drill should verify:

- Does the team detect signals within the target time?
- Do dashboards properly distinguish releases and targets?
- Can the coordinator reach approvers and operators?
- Can the old artifact and corresponding configuration be retrieved?
- Does rollback work with data in its current state?
- If rollback is impossible, can roll-forward complete within RTO?
- Can backups be restored and data reconciled?
- Do smoke tests and recovery checks accurately confirm state?

After a drill or incident, update runbooks, thresholds, owner lists, and dependencies. Note any unclear or unexecutable conditions to fix before the next release.

## 16. Pre-Deployment Decision Checklist

Before approving a release, confirm:

- Change type and risk level have been classified.
- Blast radius, canary scope, and isolation methods are clear.
- Warning, pause, stop, rollback, and recovery thresholds are defined.
- Minimum sample sizes and observation windows exist for guardrails.
- Previous version's artifact, configuration, and routing remain ready.
- Schema, data, and migrations are rollback-compatible or the point of no return is identified.
- Backup/restore or roll-forward plans have been appropriately verified.
- Capacity and dependencies are sufficient for both rollback and roll-forward.
- RTO/RPO and detection, decision, execution, and verification times are understood.
- Decision-makers, approvers, operators, and data owners are identified.
- Runbook covers pause, stop, mitigation, rollback, and roll-forward operations.
- Dashboards, logs, traces, and smoke tests are sufficient to confirm recovery.
- Break-glass access and auditing are prepared if the release is high-risk.
- Recovery completion criteria and data reconciliation methods are documented.

Defining decision criteria before deployment helps the team know when to proceed, when to stop, and which recovery options are truly viable. When guardrails, data compatibility, recovery objectives, owners, and runbooks are prepared alongside the release plan, rollback or roll-forward becomes an evidence-based, executable decision under high pressure.
