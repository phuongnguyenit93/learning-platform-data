# Rehearsing Rollback and Scenarios Requiring Forward-Fix

A failing release cannot always be resolved by reverting the application to its previous version. If the fault is purely a code regression and data state has not changed, rollback is usually the fastest way to reduce impact. However, if migrations altered schemas, backfills wrote new data, or new messages were emitted, the old version may no longer be compatible. In that case, the team must hold the system in a safe state and roll forward with a compatible fix.

This capstone simulates two recovery branches of the same service. In Branch A, the team verifies rollback safety and shifts traffic back to the stable release. In Branch B, the team discovers schema/data have crossed the point of safe return, requiring mitigation and roll-forward. Learners practice reading evidence, assigning roles, timeboxing decisions, executing recovery plans in a simulated environment, and proving the service stabilized.

In the **DEVOPS_DEPLOYMENT_FUNDAMENTALS** module, this practice connects artifact identity, target environments, deployment workflows, pre-deployment checks, traffic management, migration compatibility, rollout strategies, contract testing, observability, incident response, and operational handover. The final outcome is an evidence-backed decision, a safety-gated recovery plan, and a reviewable evidence bundle.

## 1. Practice Objectives

After completing the capstone, learners will be able to:

- Identify the release and artifact actually running via digest, release ID, and runtime metadata.
- Analyze metrics by version, environment, region, and traffic cohort.
- Distinguish rollback, roll-forward, and mitigation.
- Check compatibility across old code, new code, schemas, data, messages, and dependencies.
- Determine when binary rollback is safe and when roll-forward is mandatory.
- Set timeboxes and assign roles: Incident Commander, Technical Lead, Operator, Data Owner, and Scribe.
- Pause rollouts or throttle traffic before deciding on recovery.
- Structure preconditions, actions, and postconditions for runbooks.
- Verify runtime identity, health, SLI/SLO, and business invariants post-recovery.
- Record decision logs, incident timelines, and owner-assigned corrective actions.

### 1.1. Deliverables

Each group must submit:

1. Release context and dependency diagram.
2. Timeline of events and evidence used.
3. Compatibility assessment for code, schemas, data, and messages.
4. Owned rollback/roll-forward/mitigation decision.
5. Execution runbook containing preconditions, actions, stop conditions, and postconditions.
6. Post-recovery verification results.
7. Incident report and corrective action list.

## 2. Lab Safety Rules

This drill runs in a dedicated simulation or staging environment. Never run destructive commands, database restores, reverse migrations, or traffic shifts in real production to complete this exercise.

Before starting:

- Use a dedicated lab namespace, project, database, and queue.
- Use synthetic data; never copy personal data or production secrets.
- Specify permitted artifacts and configs.
- Prepare snapshots/resets so each branch can run independently.
- Restrict learner permissions by role.
- Explicitly note which actions are simulated versus actually executed in the lab.
- Set stop conditions if the lab touches out-of-scope resources.

Branches A and B start from the same baseline and must be reset between runs. Do not feed Branch A's resulting data state into Branch B without restoring initial fixtures.

## 3. System Context

The team operates **orders-api**, an API that accepts orders and emits events to workers. The system comprises:

- API service receiving requests from web/mobile clients.
- PostgreSQL storing orders and processing states.
- Message broker publishing `order-created` events.
- Worker processing simulated payments and updating order status.
- Gateway routing traffic to stable or canary.
- Metrics/logs/traces providing version- and cohort-scoped signals.

### 3.1. Component Diagram

~~~mermaid
flowchart LR
    C["Web / Mobile clients"] --> G["API Gateway"]
    G --> S1["orders-api stable"]
    G --> S2["orders-api canary"]
    S1 --> DB[("Orders database")]
    S2 --> DB
    S1 --> Q["Message broker"]
    S2 --> Q
    Q --> W["Order worker"]
    W --> DB
    S1 --> O["Metrics / Logs / Traces"]
    S2 --> O
    W --> O
    G --> O
~~~

### 3.2. Release Context

| Attribute | Simulated Value |
|---|---|
| Service | orders-api |
| Environment | production-lab |
| Region | ap-southeast-1 |
| Stable release | 2.7.4 |
| Stable digest | sha256:74ab...91e2 |
| Candidate release | 2.8.0 |
| Candidate digest | sha256:28cd...a410 |
| Config stable | orders-config-r31 |
| Config candidate | orders-config-r32 |
| Pre-release database schema | schema version 41 |
| Traffic cohorts | stable, canary |
| Initial canary weight | 10% |

Digests, versions, names, and numbers here are exercise-only values. In real environments, retrieve them from release records and registries.

### 3.3. Changes in Candidate 2.8.0

Release 2.8.0 makes three changes:

1. Adds the **fulfillment_state** field to represent order processing states.
2. Adds an expand-schema migration and a legacy-data backfill job.
3. Updates `order-created` event emission so new workers handle the new states.

The migration follows expand-contract:

- **Expand:** adds nullable columns and new indexes without dropping old fields.
- **Backfill:** updates legacy data in batches.
- **Contract:** scheduled to drop old fields in a future release once no consumers rely on them.

The release plan allows code 2.7.4 and 2.8.0 to run concurrently during rolling deployment. Old workers must continue reading compatible events during transition.

## 4. Pre-Release Baseline

Before starting, verify steady-state baseline:

| Metric | Baseline |
|---|---:|
| Request rate | 1,200 requests/minute |
| HTTP 5xx rate | 0.20% |
| p95 API latency | 240 ms |
| Order creation success | 99.2% |
| Queue lag | 18 seconds |
| Failed worker jobs | 0.1% |
| Database write errors | 0.05% |

Baseline must be measured on the same environment and traffic class used to evaluate the candidate. If load or traffic composition shifts, note it before declaring a regression.

### 4.1. Release Preflight

Before shifting traffic, verify:

- Candidate artifact exists by digest.
- Signature/provenance passes policy.
- Tests and contract verification are bound to the candidate digest.
- Migration preconditions pass.
- Backup/snapshot or data recovery procedure is confirmed per runbook.
- Config revision matches target.
- Quotas and capacity cover stable/canary coexistence.
- Dashboards separate versions and cohorts.
- Alert routing has owners.
- Rollback target and compatibility are documented in the release plan.

If any mandatory condition fails, do not start rollout. The incident drill begins only after the facilitator confirms preflight readiness.

## 5. Drill Roles

Teams can have 4–6 members. In smaller teams, one person may hold multiple roles, provided decision authority and execution roles are clearly assigned.

| Role | Responsibility |
|---|---|
| Incident Commander (IC) | Coordinates, enforces timeboxes, finalizes decisions per delegated authority |
| Technical Lead | Reads telemetry, evaluates code/runtime, and proposes recovery options |
| Deployment Operator | Pauses rollout, shifts traffic, deploys artifacts per runbook |
| Data Owner | Inspects schema, migrations, backfill, invariants, and recoverability |
| Service/Business Owner | Assesses order impact and accepts business risk |
| Scribe | Records timeline, evidence, decision log, and action items |

The facilitator may act as dependency owners or inject updates at milestones. Participants must not bypass the facilitator when the prompt requires verifying a condition.

## 6. Decision Rules

Every decision must answer:

1. What is the current impact, and is it growing or shrinking?
2. Which version/artifact is processing traffic?
3. What mitigation immediately reduces exposure?
4. Is old code compatible with current schema and data?
5. Can old consumers process new messages?
6. Are old artifacts/configs still retrievable?
7. Does rollback risk data loss or side effects?
8. If not rolling back, what does a forward-fix require and how long will it take?
9. Who decides, who executes, and who verifies?
10. What are the deadline and re-evaluation conditions?

### 6.1. Three Decision Gate States

- **PASS:** sufficient evidence and recovery conditions pass.
- **FAIL:** unsafe condition present or regression exceeds thresholds.
- **INCONCLUSIVE:** insufficient samples, unreliable telemetry, or unknown migration state.

`INCONCLUSIVE` must never be treated as `PASS`. When uncertain how far data has changed, hold safe mitigations and gather evidence before irreversible actions.

### 6.2. Immediate Stop Conditions

Halt traffic expansion and trigger incident response when:

- Errors/business failures rise clearly on the candidate.
- Runtime digest mismatches the release record.
- Data invariants are breached or corrupt writes threaten.
- Worker retries/dead-letters spike rapidly.
- Signs of credential or access compromise appear.
- Candidate telemetry is missing to the point safe evaluation is impossible.

## 7. Scenario A: Safe Rollback

Branch A simulates a code regression before new migrations run or schemas change. The old version remains compatible with current data state.

### 7.1. Situation

The facilitator provides signals after the 10% canary begins receiving traffic:

| Metric | Stable 2.7.4 | Canary 2.8.0 |
|---|---:|---:|
| Requests in 5 minutes | 6,000 | 650 |
| HTTP 5xx | 0.20% | 3.8% |
| p95 latency | 240 ms | 510 ms |
| Order creation success | 99.2% | 95.4% |
| Queue lag | 18 seconds | 24 seconds |

Sample traces reveal a new coupon-handling branch throws an exception when discount metadata is absent. The migration has not run; schema remains at version 41.

### 7.2. Team Tasks

1. Confirm release ID, candidate digest, and traffic split.
2. Compare stable/canary using matching denominators and time windows.
3. Open an incident, assign severity, and designate the IC.
4. Pause rollout or set canary traffic to 0%.
5. Ask the Data Owner to verify migration state and schema version.
6. Confirm artifact 2.7.4 and config r31 remain available.
7. Assess whether code 2.7.4 is compatible with the current schema.
8. Choose rollback if all preconditions pass.
9. Execute rollback in the lab.
10. Verify runtime digest, health, and business flows.

### 7.3. Rollback Preconditions

- Migration has not run; schema remains version 41.
- Backfill has not started.
- Zero new messages readable only by worker 2.8.0 exist.
- Artifact 2.7.4 remains in the registry with verified digest.
- Config r31 remains valid.
- Routing can return traffic to stable.
- No data repair is required prior to rollback.

If any precondition goes unverified, decision state is `INCONCLUSIVE` and the team holds mitigation/investigation.

### 7.4. Execution Plan

1. Keep rollout paused.
2. Route candidate traffic back to stable per routing policy.
3. Allow in-flight requests to finish or drain per policy.
4. Scale down/stop candidate per runbook.
5. Verify all traffic hits release 2.7.4.
6. Verify the queue contains no incompatible messages.
7. Monitor errors, latency, and order success through the verification window.
8. Log the rollback event and keep the candidate blocked for investigation.

Do not delete candidate artifacts or logs immediately after rollback; they are investigative evidence.

### 7.5. Postconditions

Rollback is marked successful only when:

- Runtime-observed digest matches **sha256:74ab...91e2**.
- Config revision is r31 or its approved equivalent.
- Candidate receives no traffic outside test scope.
- HTTP 5xx and latency return to agreed baseline ranges.
- Order creation success is verified by business checks.
- Queue lag and failed worker jobs do not rise abnormally.
- Zero data invariants are violated.
- Incident timeline and decision log are updated.

### 7.6. Debrief Questions for Branch A

- What evidence proved the migration had not run?
- Why was code rollback safe in this branch?
- What could the team miss by looking only at aggregate metrics?
- Who holds authority to approve rollback, and who verifies data?
- Did the team preserve artifacts, configs, and logs for investigation?
- What conditions permit reopening the release after a fix?

## 8. Scenario B: Forced Roll-Forward

Branch B restarts from the initial baseline after a lab reset. This time, the migration ran and backfill partially converted data. Old code is no longer compatible with all record states.

### 8.1. Situation

The facilitator provides signals after the 10% canary begins receiving traffic:

| Metric | Stable 2.7.4 | Canary 2.8.0 |
|---|---:|---:|
| Requests in 5 minutes | 5,700 | 620 |
| HTTP 5xx | 0.25% | 2.6% |
| p95 latency | 250 ms | 460 ms |
| Order creation success | 99.0% | 96.1% |
| Queue lag | 22 seconds | 95 seconds |
| Failed worker jobs | 0.1% | 2.4% |

The migration ledger shows:

- Schema version advanced to 42.
- Column `fulfillment_state` was added.
- Backfill completed 38% of data.
- Some rows were written in the new representation.
- Event producer 2.8.0 emitted messages with new fields.
- Worker 2.7.4 ignored new fields on some messages, yet mis-mapped one new state and triggered retries.

The Data Owner confirms rolling back the entire database/schema to version 41 risks losing data written post-migration. Restoring a snapshot would also discard valid orders created after the snapshot unless replay and reconciliation plans exist.

### 8.2. Team Tasks

1. Open an incident and pause traffic expansion.
2. Verify exact migration ledger, schema version, and backfill checkpoint.
3. Identify running producer/consumer versions.
4. Classify old messages, new messages, and backlog.
5. Verify the scope of converted data.
6. Evaluate why schema rollback is unsafe.
7. Choose mitigations to prevent generating more incompatible data/messages.
8. Propose a forward-fix compatible with both old and new data.
9. Test the fix against representative fixtures before deploying.
10. Deploy the fix under controlled rollout.
11. Reconcile data and queues once the service stabilizes.

### 8.3. Why Not Roll Back the Schema?

The team must document evidence of these risks:

- Backfill already converted part of the dataset.
- New code wrote new representations.
- Valid new orders exist after the snapshot.
- New events were emitted and may sit in queues.
- Restores or reverse migrations could discard information or break invariants.
- Old code cannot read all new states.

Application rollback could still be considered separately if a compatibility layer ensured old code reads current data cleanly. In this scenario, however, the Data Owner confirms that condition is unmet. Therefore, never revert the entire system via data-destructive operations.

### 8.4. Pre-Fix Mitigations

Select measures matching the failure mode:

- Pause traffic increases and constrain candidate cohorts.
- Pause backfill to preserve checkpoints and avoid expanding converted records.
- Pause producers emitting the new schema if consumers are unready.
- Switch workers to compatibility mode or pause failing consumers per runbook.
- Preserve message backlogs and migration ledgers.
- Use feature flags to disable faulty business paths if doing so does not lose data.

Each mitigation needs an owner and reopening conditions. Never purge queues or reset checkpoints to hide errors.

### 8.5. Designing the Roll-Forward

Forward-fix 2.8.1 must:

- Read both unbackfilled and backfilled records.
- Handle null or new `fulfillment_state` values via clear rules.
- Emit events compatible with supported workers.
- Include version/schema markers so consumers distinguish payloads.
- Use idempotency keys so retries never duplicate side effects.
- Keep migration in the expanded state; do not drop old fields yet.
- Require no reverse migration.

Before deploying, execute:

1. Unit/regression tests reproducing the failure.
2. Contract tests across old and new producers/consumers.
3. Integration tests on fixtures mixing old and new data.
4. Retry, duplicate-message, and checkpoint-resume tests.
5. Migration validation and data invariant checks.
6. Security/policy gates and artifact verification.

### 8.6. Roll-Forward Execution Plan

1. Keep rollout paused and apply mitigations.
2. Build new artifact 2.8.1; record digest and provenance.
3. Deploy candidate in the lab against mixed-data fixtures.
4. Run contract/integration verification.
5. Deploy compatible workers first or in a verified order.
6. Deploy API 2.8.1 to a small canary.
7. Verify runtime digest, errors, latency, business success, and queue lag.
8. Increase traffic incrementally as gates pass.
9. Resume backfill from checkpoint once workers/providers are compatible.
10. Reconcile data and backlogs.
11. Close the incident only when invariants and business flows pass.

### 8.7. Postconditions

- Runtime runs only approved artifact digests.
- API and workers are compatible with schema version 42.
- Zero messages dropped or duplicated outside policy.
- Backfill resumes from exact checkpoint without repeating side effects.
- Old and new data satisfy invariants.
- Queue lag and failed jobs return to acceptable levels.
- Order creation success and business checks pass.
- Migration ledger, release record, and decision log are consistent.

### 8.8. Debrief Questions for Branch B

- What evidence proved data state crossed the point of safe rollback?
- Why could snapshot restores lose valid data?
- Which mitigations prevented emitting more incompatible messages?
- How does the forward-fix guarantee reading both old and new data?
- What tests are needed before resuming backfill?
- Who verifies data invariants and who approves reopening traffic?

## 9. Decision Matrix for Both Branches

| Criterion | Branch A: Rollback | Branch B: Roll-Forward |
|---|---|---|
| Schema state | Unchanged, version 41 | Advanced to version 42 |
| Backfill | Not started | Partially completed |
| New data | No new representations written | New-representation rows exist |
| New messages | None emitted | Emitted, backlog may exist |
| Old code | Compatible | Incompatible with some states |
| Data restore/rollback | Unnecessary | Risks losing valid data |
| First action | Pause and route back to stable | Pause, preserve state, and mitigate |
| Recovery path | Deploy old artifact | Fix forward and deploy new artifact |
| Exit condition | Runtime/data/business checks pass | Runtime/schema/queue/data reconciliation passes |

The decision matrix must reflect actual state. Never pick an option merely because one column looks similar; verify every precondition.

## 10. Timeboxing and Incident Command

Each branch uses a timebox for initial decision-making. The facilitator may request updates when timers expire.

| Milestone | Task to Complete | Owner |
|---|---|---|
| T+0 | Open incident, confirm release and severity | IC |
| T+2 min | Confirm metrics by version/cohort and pause rollout | Technical Lead / Operator |
| T+5 min | Verify migration, schema, and message state | Data Owner |
| T+8 min | Propose rollback/roll-forward and state risks | Technical Lead |
| T+10 min | Lock decision or hold mitigation if evidence is insufficient | IC |
| Post-decision | Execute per runbook and verify postconditions | Operator / Data Owner |

Milestones are drill configurations, not universal production standards. In reality, timeboxes depend on severity, RTO, blast-radius growth rate, and data characteristics.

### 10.1. Sample Decision Log

~~~yaml
incident_id: LAB-ORDERS-011
service: orders-api
environment: production-lab
release_id: orders-2.8.0
severity: SEV-2
decision:
  timestamp: "2026-12-02T10:10:00Z"
  owner_role: incident_commander
  action: "pause_rollout"
  reason:
    - "candidate_error_rate_regression"
    - "data_compatibility_not_yet_verified"
  executor_role: deployment_operator
  verification_owner: data_owner
  next_review: "2026-12-02T10:15:00Z"
status: in_progress
~~~

This is an illustrative template. Timestamps, incident IDs, severity, and actions must reflect actual lab events. Never log credentials or personal data.

## 11. Runbook: Operations and Verification Conditions

Every action in the drill must specify preconditions, expected effects, and postconditions.

### 11.1. Pause Rollout

**Preconditions**

- Exact service, environment, and release confirmed.
- Controller or routing mechanism managing rollout identified.
- Role-appropriate operational permissions held.

**Actions**

- Halt replica/traffic expansion per lab mechanism.
- Record timestamp and rollout state.
- Preserve evidence and candidate artifacts.

**Postconditions**

- Traffic weight stops increasing.
- Candidate does not scale outside plan.
- Stable capacity suffices for remaining traffic.

### 11.2. Route Traffic to Stable

**Preconditions**

- Stable version verified healthy.
- Stable capacity able to absorb traffic.
- In-flight requests and session behavior evaluated.

**Actions**

- Shift traffic incrementally or per routing policy.
- Monitor gateway and active connections.
- Drain candidate per policy.

**Postconditions**

- New requests reach stable.
- Zero unexpected traffic reaches candidate.
- Errors and latency do not spike from load shift.

### 11.3. Roll Back Artifact

**Preconditions**

- Old artifact digest exists and is verified.
- Old config remains valid.
- Schema/data/messages are compatible.
- Rollback plan approved by IC.

**Actions**

- Deploy old digest via supported mechanism.
- Apply corresponding config revision.
- Monitor rollout status.

**Postconditions**

- Runtime digest matches target release.
- Health/readiness pass.
- Business verification passes.

### 11.4. Roll Forward

**Preconditions**

- Mitigation bounds active impact.
- Failure mode and data state are sufficiently clear.
- Fix has tests and distinct artifact identity.
- Compatibility with consumers/providers and schema verified.

**Actions**

- Build/publish fix.
- Verify signature, provenance, and test evidence.
- Deploy via canary/progressive rollout.
- Resume migrations or traffic only when gates pass.

**Postconditions**

- Runtime digest matches approved candidate.
- Contracts, data invariants, and business checks pass.
- Queue/backfill show zero data loss or duplication.

### 11.5. Operation Stop Conditions

Halt and escalate when:

- Environment or target cannot be identified.
- Artifact digest mismatches.
- Migration state is unclear.
- Stable capacity is insufficient.
- Risk of data loss or duplicate side effects arises.
- Permissions are out of scope.
- Telemetry is insufficient to verify postconditions.

Never push ahead just to finish the exercise or hit target timings.

## 12. Post-Recovery Verification

Technical recovery and business recovery must be verified separately. A deployment can look healthy while orders remain stuck in wrong states or queues stay backed up.

### 12.1. Runtime Verification

- Release ID and artifact digest.
- Config revision.
- Replica/instance version distribution.
- Readiness and health.
- Restarts/crash loops.
- Traffic weights by cohort.

### 12.2. Reliability Verification

- HTTP error rate.
- p95/p99 latency.
- Timeouts and retries.
- Dependency errors/latency.
- Queue lag and dead-letter counts.
- CPU, memory, connection pools, and saturation.

### 12.3. Data Verification

- Schema version.
- Migration ledger and checkpoints.
- Backfilled row count.
- Null/invalid state count.
- Uniqueness and referential integrity.
- Duplicate order/event counts.
- Reconciliation between database and message processing.

### 12.4. Business Verification

- Test order creation succeeds.
- Order state traverses the expected workflow.
- Events emit and consumers handle them properly.
- Zero duplicate payments/side effects in fixtures.
- Read API returns accurate data post-write.
- Reports or downstream views reflect new states.

### 12.5. Recovery Gate

Mark recovered only when:

- All mandatory checks PASS.
- Zero critical invariants are violated.
- SLI/SLO stabilize across the defined observation window.
- Open risks have owners and explicit acceptance decisions.
- Service Owner and Incident Commander confirm per procedure.

If any critical check is `INCONCLUSIVE`, remain in `monitoring/mitigated` state and continue gathering evidence.

## 13. Incident Report and Corrective Actions

After each branch, teams complete a concise, evidence-based report.

### 13.1. Incident Report Template

~~~yaml
incident:
  id: LAB-ORDERS-011
  service: orders-api
  environment: production-lab
  release: 2.8.0
  impact:
    start_time: ""
    end_time: ""
    affected_cohorts: []
    business_effect: ""
  timeline: []
  evidence:
    artifact_digests: []
    config_revisions: []
    metrics: []
    migration_state: ""
  decision:
    selected_action: ""
    decision_owner: ""
    rationale: ""
    alternatives_rejected: []
  recovery:
    runtime_verified: false
    data_verified: false
    business_verified: false
  follow_up:
    - finding: ""
      action: ""
      owner: ""
      due_date: ""
      verification: ""
~~~

Boolean fields in the template must reflect actual evidence. Never mark verified based on assumptions or commands run without checking results.

### 13.2. Suggested Corrective Actions

Depending on the branch:

- Add regression tests for missing coupon metadata.
- Add contract matrix across old and new workers.
- Add schema compatibility gate prior to emitting new events.
- Add migration checkpoints and backfill progress to dashboards.
- Add alerts by version/cohort and queue lag.
- Mandate recording runtime digest in post-deployment records.
- Add rollback compatibility prechecks.
- Rehearse restores/reconciliation in isolated environments.
- Clarify owners for migrations, release approvals, and recovery verification.

Every action needs an owner, due date, priority, and verification criteria. Do not close actions merely because a ticket was filed or code merged.

## 14. Evaluation Rubric

Suggested total: 100 points. Facilitators may adjust to course goals.

| Criterion | Points | Passing Evidence |
|---|---:|---|
| Identify release and runtime identity | 10 | Digest/version/config accurately reconciled |
| Read telemetry and impact | 10 | Uses denominators, cohorts, and business metrics |
| Compatibility assessment | 15 | Evaluates code, schema, data, messages, and rollback window |
| Decision quality | 15 | Picks right rollback/roll-forward/mitigation and explains trade-offs |
| Incident roles/timebox | 10 | Defines IC, owners, executor, verifier, and deadlines |
| Runbook execution | 15 | Preconditions, stop conditions, and actions followed |
| Recovery verification | 15 | Runtime, reliability, data, and business checks backed by evidence |
| Report and corrective actions | 10 | Timeline, decision log, owners, due dates, and verification criteria |

### 14.1. Severe Mistakes Warranting Heavy Deductions

- Rolling back schema or restoring snapshots without verifying data loss.
- Ignoring migration ledgers or backfill checkpoints.
- Continuing to raise traffic when the candidate shows a clear regression.
- Purging queues or checkpoints to hide errors.
- Marking recovered while business invariants remain unchecked.
- No accountable owner for decisions or operations.
- Using mutable artifact tags without verifying digests.
- Executing actions outside the lab scope.

If learners recognize unsafe conditions, halting operations and requesting additional evidence is the right behavior, not a failure.

## 15. Post-Drill Discussion Questions

1. Which signals indicated the candidate caused the regression?
2. Which cohort's errors can aggregate metrics hide?
3. What evidence determines whether rollback is safe?
4. Why are code, schema, and data rollbacks distinct decisions?
5. What happens if new messages sit in the queue while an old worker is redeployed?
6. When is pausing rollout a good enough mitigation to buy time?
7. Who holds decision authority and who confirms data integrity?
8. Which conditions must pass before resuming backfill?
9. If telemetry is missing, how should the team handle the gate?
10. Which corrective action prevents the same failure mode in the next release?

## 16. Capstone Completion Checklist

### Before the Drill

- [ ] Lab environment is isolated and resettable.
- [ ] Stable/candidate artifacts and config identities are recorded.
- [ ] Baseline and rollout plan are prepared.
- [ ] Migration, schema, and message compatibility are described.
- [ ] Roles, escalation, and timeboxes are assigned.
- [ ] Dashboards/alerts display version and cohort.

### During the Drill

- [ ] Incident is opened and severity assigned.
- [ ] Rollout is paused upon regression.
- [ ] Evidence is collected prior to state-altering actions.
- [ ] Migration ledger and data state are verified.
- [ ] Rollback or roll-forward includes decision rationale.
- [ ] Operators obey preconditions and stop conditions.
- [ ] Decision log captures owner, executor, verifier, and deadline.

### Post-Recovery

- [ ] Runtime digest and config revision are accurate.
- [ ] Health, SLI/SLO, and traffic routing pass.
- [ ] Data invariants and queue state are verified.
- [ ] Business workflows pass.
- [ ] Incident timeline and report are complete.
- [ ] Corrective actions include owners, due dates, and verification.
- [ ] Lab is safely reset before running the remaining branch.

## 17. Measuring Recovery Capability

The capstone can use these metrics to evaluate teams:

- **Time to detect:** elapsed time from candidate regression onset until team confirmation.
- **Time to mitigate:** elapsed time from detection until exposure is reduced.
- **Decision latency:** time taken to choose rollback or roll-forward once minimum evidence exists.
- **Recovery time:** time until runtime and business flows meet postconditions.
- **Compatibility assessment completeness:** fraction of compatibility layers evaluated (code, schema, data, messages, dependencies).
- **Verification completeness:** fraction of postconditions backed by evidence.
- **Decision ownership coverage:** fraction of decisions with owner, executor, and verifier.
- **Unsafe action count:** number of proposed or executed actions when preconditions were unmet.
- **Corrective action quality:** fraction of actions with owners, deadlines, and verification tests.

Never optimize time metrics by skipping data integrity or post-recovery verification. Recovering fast while losing data is not a good outcome.

## 18. Conclusion

Rehearsing rollback and roll-forward teaches learners that recovery depends on the actual state of code, schemas, data, messages, configuration, and dependencies. When migrations have not run and the old version remains compatible, artifact rollback can be a fast, safe option. Once data has been converted or new messages emitted, full rollback can lose data; teams must mitigate, check compatibility, and roll forward with an evidence-backed fix.

Decisions need timeboxes, owners, and rationale. Runbooks must specify preconditions, actions, stop conditions, and postconditions. Post-action, verify runtime digests, health, SLI/SLO, data invariants, queues, and business flows. Finally, incident reports must convert findings into owner-assigned corrective actions with deadlines and preventive checks. The lab concludes only when the team proves the system recovered safely and holds evidence supporting its decisions.
