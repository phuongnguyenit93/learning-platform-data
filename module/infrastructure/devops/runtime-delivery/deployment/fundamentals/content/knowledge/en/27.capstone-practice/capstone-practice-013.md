# Writing a Deployment Report with Evidence, Decisions, and Handover Items

A deployment only truly closes when the team can clearly answer: what changed, which steps were actually executed, what state the system is currently in, what evidence justified continuing or stopping, and who owns any remaining work. Pipeline logs, dashboards, and tickets often live in separate places. Without synthesizing them into a structured report, the next shift or support team may have to reconstruct events from scratch, misinterpret release status, or miss critical follow-up work.

This practice guides writing an auditable post-deployment report traceable from the change request to artifacts, environments, actions, test results, and operational decisions. The report must separate plans from actual outcomes, raw measurements from interpretations, and completed items from open work. It must also produce a handover clear enough for recipients to know what needs doing, priorities, due dates, completion criteria, and where to find evidence.

## 1. Practice Objectives

After completion, learners will be able to:

- Consolidate release information from change tickets, source, pipelines, registries, and target platforms.
- Accurately record release identity including commit, artifact digest, config revision, and environment.
- Build a chronological actual timeline covering actions, states, and decisions.
- Attach evidence with sources, timestamps, scopes, and retrieval links.
- Compare planned versus actual execution and explain deviations.
- Report rollout results, health checks, smoke tests, metrics, and business verification.
- Record promote, hold, rollback, forward-fix, or risk-acceptance decisions with rationale.
- Classify errors, incidents, residual impacts, and unverified limitations.
- Create a handover action list with owners, priorities, due dates, and acceptance criteria.
- Close the report only when criteria are met, never marking success just because the pipeline finished.

## 2. Capstone Scenario

The operations team releases `inventory-api` version `3.6.0` to production. The release changes reservation handling and adds an optional field to responses. The planned workflow includes verifying the artifact, validating additive migrations, deploying a 10% canary, observing guardrails, expanding traffic, and running smoke tests.

In this exercise, learners receive a simulated dataset containing:

- Change ticket and approved scope.
- Source commit, pipeline run, and artifact digest.
- Staging and production config revisions.
- Timeline of executed steps.
- Rollout results and replica states.
- Before/after metric snapshots and sample counts.
- Smoke tests, business verification, and migration checks.
- One deviation from plan: traffic expansion was delayed due to rising queue lag.
- One open item: monitoring reservation reconciliation in the next scheduled cycle.

The task is writing a report that faithfully reflects the supplied facts. Values in the illustrative examples below are not real system data. When completing the exercise, use actual lab evidence. Never fabricate digests, approvals, test outcomes, or metrics to fill gaps.

## 3. How Does a Deployment Report Differ from Plans and Logs?

Three document types serve distinct roles:

| Document | Question Answered | Core Contents |
|---|---|---|
| Deployment plan/change ticket | What do we intend to change and what is authorized? | Scope, risks, owners, schedule, steps, criteria, recovery |
| Pipeline logs/telemetry | What did tools record? | Command outputs, operation states, events, metrics, traces |
| Deployment report | What actually happened and what decisions are needed now? | Outcomes, evidence, deviations, decisions, residual impact, handover |

The report uses the plan as a reference baseline and logs/telemetry as evidence sources. It does not copy entire logs verbatim. Instead, it selects key facts, summarizes their meaning, and points back to sources so readers can inspect them.

A plan might say "expand to 50% after 10 minutes". The report must state "held canary at 10% for an extra 18 minutes because queue lag exceeded warning threshold; once consumer throughput recovered and the verifier confirmed backlog dropped, the release owner approved expanding to 50%". The latter documents what actually happened and why the decision was made.

## 4. Principles of a Verifiable Report

A solid report follows these principles:

1. **Identified:** all results tie to change ID, release ID, service, environment, and artifact.
2. **Sourced:** every key conclusion carries an evidence reference.
3. **Timestamped:** records timestamps and timezones, distinguishing event time from record time if needed.
4. **Scoped:** specifies cohort, region, namespace, replicas, or transaction group checked.
5. **Status-explicit:** distinguishes passed, failed, skipped, blocked, unknown, and not applicable.
6. **Owned:** decisions and open items have named owners.
7. **Limitation-aware:** discloses missing data, insufficient observation duration, or untested scope.
8. **Handover-ready:** recipients know next steps and completion criteria.

Never turn an opinion into verified fact. For example, "zero errors" differs from "zero errors observed during 15 minutes over 2,400 requests; overnight queue reconciliation has not yet run". The second phrasing captures both evidence and limitations.

## 5. Release and Environment Identification

The top of the report must precisely identify the deployment. Fields should include:

- Change ID/ticket and release ID.
- Service, owner, and version.
- Environment, cluster/region, namespace, or account.
- Source repository and commit SHA.
- Pipeline/workflow run ID.
- Artifact name, tag, and digest.
- Config/manifest revision.
- Migration version if applicable.
- Executor, verifier, and release decision owner.
- Actual start/end timestamps.

Tags do not replace digests. For container images, record digest-pinned references and reconcile against runtime `imageID`. For packages or VM images, record checksums or equivalent immutable identifiers.

Staging and production configs may differ. The report must list each environment's config revision and highlight meaningful differences. Never log secret values, tokens, private keys, or connection strings; record only reference names and secret versions per organizational rules.

## 6. Executive Summary and Final Status

Managers, service owners, or handover recipients need to grasp status in a few lines. Summaries should cover:

- What changed and where it deployed.
- Which artifact/digest is running.
- Key outcomes: rollout, health, tests, and metrics.
- Final status: `completed`, `completed with follow-up`, `rolled back`, `partially applied`, `failed`, or `needs reconciliation`.
- Known user or business impact.
- Most critical open items and owners.

Do not apply a blanket "success" label everywhere. For instance, rollout might succeed while business reconciliation remains pending. In that case, status may be `deployed; observation pending` or `completed with follow-up` per your organization's state model.

Summaries do not replace details. Every major claim here must be backed by the results section and linked to evidence.

## 7. Scope and Actual Changes

Clearly state:

- Planned changed components.
- Actually changed components.
- Out-of-scope parts.
- Affected users/tenants/regions.
- Altered behaviors or contracts.
- Related migrations, configs, routing, permissions, or dependencies.
- Planned components that were not deployed.

If actual scope differed from the ticket, explain why and cite related approvals or incident records. Never silently widen scope in the report. If a planned step was omitted, mark `skipped` with rationale; never make it look completed.

## 8. Actual Timeline

The timeline is the backbone of the report. Record milestones chronologically as they occurred, rather than copying planned step sequences.

Common milestones include:
- Change approved and release window opened.
- Pre-deployment checks completed.
- Artifact pulled/verified.
- Migration started/completed.
- Deployment request submitted/accepted.
- Rollout started and each traffic step.
- Alerts or deviations raised.
- Hold/continue/promote/rollback decisions.
- Smoke tests and business verification.
- Observation window completed.
- Release closed and handover accepted.

Each row should include timestamp, actor, action, target, outcome, and evidence reference. Use a consistent timezone, ideally UTC or organizational standard; if using local time, include explicit offsets.

| Time | Actor | Action | Outcome | Evidence |
|---|---|---|---|---|
| 09:00 +07:00 | Release owner | Opened deployment window | Started per ticket | E-01 |
| 09:04 +07:00 | Pipeline run | Verified artifact | Digest matches release record | E-02 |
| 09:10 +07:00 | Platform on-call | Deployed 10% canary | Replicas Ready | E-03 |
| 09:16 +07:00 | Observer | Detected rising queue lag | Held traffic at 10% | E-04 |
| 09:38 +07:00 | Release owner | Reviewed guardrails | Approved expansion | E-05 |

The table above is illustrative. Real timelines must include failed steps, retries, wait periods, manual interventions, and asynchronous operations. Never infer timestamps from log ordering if log timestamps are unreliable.

## 9. Evidence Register

Avoid pasting dozens of log pages into the report. Create an evidence register linking every conclusion to its source.

Each evidence item should contain:
- Unique Evidence ID.
- Short name/description.
- Source system and link/path.
- Collection timestamp and covered data window.
- Related environment, service, release/cohort.
- Human or automation that captured the evidence.
- Scope and limitations.
- Access permissions/retention notes if needed.

Example:

| ID | Evidence | Source | Scope | Supports Conclusion |
|---|---|---|---|---|
| E-01 | Change approval | Change system | CHG-042 | Approved scope and window |
| E-02 | Artifact digest | Registry/build record | Release 3.6.0 | Artifact identity |
| E-03 | Rollout status | Deployment platform | Production canary | Replicas and revision |
| E-04 | Queue lag dashboard | Monitoring | 09:10–09:30 | Rationale for holding rollout |
| E-05 | Smoke/business tests | Test report | Candidate cohort | Verification outcomes |

Links must point to sources accessible by report recipients. If evidence has short retention, export or snapshot it per policy. Never edit original logs; if annotating, annotate copies while preserving source links.

## 10. Evidence Quality and Integrity

Evidence supports conclusions only when sourced accurately, timely, and properly scoped.

Verify:
- Was the artifact digest retrieved from a trusted registry?
- Was runtime `imageID` read directly from live Pods/hosts?
- Are dashboards filtered to the exact service, version, environment, and cohort?
- Do metrics include sample counts and full time ranges?
- Do test reports match the exact build and target environment?
- Do audit logs record actors and timestamps?
- Were logs truncated by retention, sampling, or collector outages?
- Were snapshots modified after capture?

If a source cannot be verified, mark the evidence `unverified` or `partial`. Never use an unfiltered dashboard screenshot as proof for all of production.

For critical evidence, store references to original artifacts and checksums if required by process. Reports do not need to invent bespoke evidence-signing schemes; rely on organization-approved audit and retention systems.

## 11. Reporting Pre-Deployment Checks

Document every pre-deployment check with actual results:

| Check | Outcome | Evidence | Notes |
|---|---|---|---|
| Change approval | Passed | E-01 | Matches release and target |
| Artifact signature/provenance | Passed/Not available | E-02 | Note applicable policy |
| Vulnerability policy | Passed | E-06 | Zero blocking findings |
| Config validation | Passed | E-07 | Secrets referenced only |
| Dependency health | Passed | E-08 | Database and broker ready |
| Capacity/quota | Passed | E-09 | Sufficient capacity for rollout |
| Migration compatibility | Passed | E-10 | Expand step compatible |
| Rollback/forward-fix review | Passed | E-11 | Documented constraints |

If a check was bypassed, mark `skipped` along with rationale, approver, and compensating controls. "No result" is not equivalent to "passed".

## 12. Deployment Outcomes and Runtime State

Record what the control plane accepted and the runtime state observed afterward. Fields may include:

- Deployment/resource ID and revision/generation.
- Operation ID for asynchronous tasks.
- Desired replicas, updated replicas, and available replicas.
- Image reference and runtime `imageID`.
- Pod/container restarts, events, and conditions.
- Service endpoints/backend pools.
- Rollout duration and timeouts, if any.
- Unupdated or superseded components.

Distinguish `request accepted` from `rollout completed`. If an apply command returns exit code 0 while rollout remains unfinished, the report must never claim "deployment succeeded" based solely on exit code.

With multiple pipelines or manual operations, record actors and revisions to avoid attributing another release's state. If a resource was superseded by a newer release, mark it accurately rather than claiming the newer release's outcome for the older run.

## 13. Test Results and Business Verification

Reports should cover multi-layered verification:

- Startup/readiness/health.
- Smoke tests over the real access path.
- Integration/contract checks with dependencies.
- Synthetic journeys or representative workflows.
- Data validation and reconciliation.
- Queue/consumer/job verification.
- Security checks if changes touch identity, permissions, or networking.

For each test, record name, target, timestamp, version/digest, outcome, sample or case count, evidence ID, and limitations. For example, "smoke test passed" must name the exact endpoints or journeys tested, not remain vague.

If only one cohort or region was checked, state so explicitly. Never claim an entire service is verified when only a single Pod or endpoint was tested.

## 14. Reporting Metrics and Observation Windows

Metrics require definitions and denominators. At minimum, where relevant:
- Request rate and traffic distribution.
- Error count/error rate.
- Latency percentiles with sample counts.
- CPU, memory, throttling, and saturation.
- Restarts and availability.
- Queue depth, backlog age, retries, and dead-letters.
- Database connections, lock waits, and replication lag.
- Business metrics such as checkout completion, reservation correctness, or settlement mismatches.

Specify baseline, candidate cohort, observation duration, thresholds, and data sources. If traffic is low, metrics lag, or business cycles are incomplete, stay in `observing`/`hold`.

Never write "metrics stable" without stating duration, thresholds, and evidence. A dashboard showing zero errors might reflect broken telemetry. When data is incomplete, document the limitation.

## 15. Decisions and Decision Log

Every decision influencing a release must be recorded. A decision record includes:

- Decision ID and timestamp.
- Authorized decision maker.
- Choice: continue, promote, hold, extend, stop, rollback, forward-fix, or accept risk.
- Signals and evidence reviewed.
- Applied thresholds/criteria.
- Alternatives considered, if any.
- Rationale for selection.
- Impact and residual risks.
- Re-evaluation conditions.

Example: "D-02, 09:16 +07:00: Hold at 10% canary because queue backlog age breached warning threshold across two consecutive windows; zero hard-stop errors. Owner: release owner. Proceed once consumer throughput recovers and backlog drops below threshold for two windows."

Decision logs must also record decisions to take no action when doing so affects state. If an authority accepts risk or waives a gate, record scope, rationale, and waiver expiration. Never write "team agreed" without naming who held decision authority.

## 16. Plan Deviations and Exceptions

Compare planned versus actual:

| Item | Planned | Actual | Reason/Assessment |
|---|---|---|---|
| Start time | 09:00 | 09:03 | Waited for final approval |
| Canary | 10% | 10% | Per plan |
| Expand | After 10 min | After 28 min | Queue lag rose, decision D-02 |
| Verification | Smoke + business tests | Both executed | Evidence E-12/E-13 |
| End time | 09:30 | 09:52 | Extended observation |

Note whether changes were approved. Minor timing slips may require only explanation; changes to artifacts, targets, migrations, or blast radius may require fresh approval per change policy.

Never rewrite the old plan to make it appear aligned with actual execution. Preserve both planned and actual so audits show what changed.

## 17. Incidents, Errors, and Impact

When faults occur, the report must distinguish:

- **Observed symptom:** directly observed behavior.
- **Impact:** affected users, data, traffic, or systems.
- **Scope:** time window, cohort, region, tenant, and resources.
- **Suspected cause:** unverified hypothesis.
- **Confirmed cause:** evidence-backed root cause.
- **Mitigation:** actions limiting impact.
- **Recovery:** how the service returned to an acceptable state.
- **Residual risk:** unresolved exposure.
- **Incident reference:** incident ID and owner, if any.

Never assert a root cause from mere correlation. For instance, "queue lag rose post-deploy" is an observation; "release caused queue lag" is a conclusion requiring checks on throughput, dependencies, and traffic.

If zero incidents occurred, state "no incidents detected within the stated scope and observation window" rather than making an absolute claim of zero impact.

## 18. Rollback, Forward-Fix, and Data Recovery

If rollback or forward-fix occurred, record:
- Trigger and decision ID.
- Before/after artifact and config revisions.
- Start/end timestamps.
- Execution mechanism and operation ID.
- Compatibility checks across schemas, messages, dependencies, and credentials.
- Data state and side effects.
- Health, smoke test, and business verification outcomes.
- Residual impact.

If rollback was not performed when relevant, document why: e.g., schema moved to a state incompatible with old binaries, or the release carried a required security patch. Note alternatives taken, such as disabling features, throttling traffic, holding canary, or forward-fixing.

Never write "rollback available" without verifying old artifacts, data, and procedures. For migrations, backups/PITR, or compensation, link to evidence and owners.

## 19. Handover: Turning Remaining Work into Concrete Actions

Handover is not a vague line reading "monitor further". Every item needs:

- Action ID.
- Action description and rationale.
- Priority/severity.
- Named owner or accountable group.
- Due date/time and timezone.
- Status: `open`, `in progress`, `blocked`, `done`.
- Start preconditions and dependencies.
- Measurable acceptance criteria.
- Evidence required upon completion.
- Escalation path if overdue or guardrails breach.

Example:

| ID | Action Item | Priority | Owner | Due | Completion Criteria |
|---|---|---|---|---|---|
| A-01 | Reconcile reservations after next batch | High | Inventory data owner | 10:00 +07:00 next day | Mismatches within threshold; report E-20 |
| A-02 | Monitor queue backlog | Medium | Platform on-call | 30 min post-handover | Backlog age below warning for 2 windows |
| A-03 | Update runbook for holding on queue lag | Low | Service owner | Current sprint | PR reviewed and merged |

Table values are illustrative. Owners must confirm acceptance. If unassigned, mark `unassigned` with an escalation owner; never assume a task is handed over merely by typing a team name into a table.

## 20. Handover Note for the Next Shift or Team

Handover notes should be shorter than the full report yet sufficient for immediate action. Suggested structure:

1. **Current state:** where the release is running, exact digest/config revision.
2. **User impact:** known impact or "none observed within monitored scope".
3. **Recent decisions:** latest decision and rationale.
4. **Active watch items:** metrics, dashboards, thresholds, and watch duration.
5. **Open actions:** Action IDs, owners, due times, and acceptance criteria.
6. **Escalation:** when to page incident lead/service owner.
7. **Evidence links:** tickets, release records, dashboards, logs, and test reports.

The handoff party must specify escalation triggers. Example: "If backlog age crosses critical threshold or reservation mismatches appear, page Inventory on-call and hold traffic at current cohort." Triggers must come from approved runbooks/guardrails, never improvised thresholds in handover notes.

The recipient should acknowledge understanding state and accepting ownership. Record timestamp, handing-over party, and receiving party per shift procedures.

## 21. Report Closing Statuses

Use states with clear meanings:

| Status | When Used |
|---|---|
| Succeeded | Mandatory gates pass, no release-blocking actions remain |
| Succeeded with follow-up | Release meets operational criteria; follow-up monitoring has clear owners and bounds |
| Rolled back | Reverted target to verified revision and post-recovery checks pass |
| Forward-fixed | Deployed forward fix and verification passes |
| Partially applied | Partial changes took effect; remaining state needs handling |
| Failed | Change failed and has not recovered to an acceptable state |
| Cancelled | Cancelled per procedure; document whether effects/operations stopped |
| Needs reconciliation | Resource, data, or side-effect state remains unverified |
| Observing | Rollout passed yet observation window or business cycle remains incomplete |

The final status must match evidence. A passing pipeline run does not justify `Succeeded` if rollout or business verification failed. If non-blocking actions remain, explain why the release was accepted and who accepted it.

## 22. Deployment Report Template

The template below can structure reports. Adapt fields to organizational workflows without dropping traceability and handover essentials.

~~~yaml
report:
  id: DEPLOY-REPORT-EXAMPLE-042
  change_id: CHG-EXAMPLE-042
  release_id: inventory-api-3.6.0
  status: observing
  created_at: "2026-12-02T09:52:00+07:00"

service:
  name: inventory-api
  owner: inventory-team
  environment: production
  target:
    cluster: prod-region-a
    namespace: inventory

release_identity:
  source_commit: "<COMMIT_SHA>"
  pipeline_run: "<PIPELINE_RUN_ID>"
  artifact:
    image: "registry.example.com/inventory-api"
    tag: "3.6.0"
    digest: "sha256:<ARTIFACT_DIGEST>"
  config_revision: "<CONFIG_REVISION>"
  migration_version: "<MIGRATION_VERSION_OR_NONE>"

execution:
  planned_start: "2026-12-02T09:00:00+07:00"
  actual_start: "2026-12-02T09:03:00+07:00"
  actual_end: "2026-12-02T09:52:00+07:00"
  timeline:
    - at: "2026-12-02T09:10:00+07:00"
      actor: "platform-oncall"
      action: "deploy canary 10%"
      result: "ready"
      evidence: "E-03"

verification:
  rollout: passed
  artifact_identity: passed
  smoke_test: passed
  business_check: pending
  observation_window: "continues until next reservation reconciliation"

decisions:
  - id: D-02
    at: "2026-12-02T09:16:00+07:00"
    owner: "release-owner"
    choice: hold
    reason: "queue backlog age exceeded warning threshold"
    evidence:
      - "E-04"

deviations:
  - planned: "expand after initial 10-minute observation"
    actual: "expanded after 28 minutes"
    reason: "waited for consumer throughput and backlog recovery"
    decision: "D-02"

evidence:
  - id: E-01
    type: change-approval
    reference: "<APPROVAL_LINK>"
  - id: E-02
    type: artifact-digest
    reference: "<REGISTRY_OR_BUILD_LINK>"
  - id: E-03
    type: rollout-status
    reference: "<PLATFORM_LINK>"
  - id: E-04
    type: queue-metrics
    reference: "<DASHBOARD_LINK>"

impact:
  user_impact: "no confirmed customer impact in observed scope"
  known_issues: []
  limitations:
    - "reservation reconciliation cycle not yet completed"

handoff:
  - id: A-01
    action: "reconcile reservations after next batch"
    owner: "inventory-data-owner"
    priority: high
    due_at: "2026-12-03T10:00:00+07:00"
    status: open
    acceptance_criteria: "mismatch count within approved threshold"
    evidence_required: "reconciliation report"

ownership:
  prepared_by: "<REPORT_AUTHOR>"
  verified_by: "<VERIFIER>"
  accepted_by: "<NEXT_SHIFT_OWNER>"
~~~

Placeholders must be replaced with real data. Never mark `passed` without evidence. If a field does not apply, use `not_applicable` with rationale per organization schema; never supply fake values.

## 23. Example Filled Condensed Report

The following illustrates phrasing grounded in simulated facts:

**Release:** inventory-api 3.6.0  
**Environment:** production, region A  
**Artifact:** digest D-EXAMPLE-36 (illustrative value, not for real deployment)  
**Status:** deployed; observation pending

**Results:** 10% canary deployed and target replicas reached Ready. Deployment artifact digest matches release descriptor. Smoke tests for health endpoints and reservation reads passed. Error rate and latency did not breach hard-stop thresholds during the observed window.

**Deviations:** Traffic expansion was delayed 18 minutes vs plan because queue backlog age exceeded warning threshold. Release owner held canary at 10% while platform on-call inspected consumer throughput. After backlog dropped below threshold across consecutive windows, release owner recorded decision D-02 and authorized expansion.

**Limitations:** Next reservation reconciliation cycle has not run as of report creation. Therefore, post-batch reservation correctness is not yet fully concluded.

**Handover:** Inventory data owner accepted A-01 to reconcile after the next batch; platform on-call continues watching the queue dashboard until the recorded checkpoint. If mismatches exceed approved thresholds, hold traffic at current level and escalate per runbook.

This phrasing avoids claiming full business verification before the batch runs. It states what passed, what remains unknown, decisions made, and who owns next steps.

## 24. Practice Exercises

Use the capstone scenario dataset or an approved lab release.

**Exercise A — Gather and Link Evidence**

- Identify change ID, release ID, source commit, pipeline run, artifact digest, and config revision.
- Collect links to approval, build, registry, deployment status, test reports, and dashboards.
- Build an evidence register with unique IDs.
- Verify each piece of evidence matches environment, version, and time window.
- Document unavailable or unverifiable sources.

**Exercise B — Build Timeline and Decision Log**

- Order events by actual timestamp.
- Add actors, targets, outcomes, and evidence references.
- Record at least one evidence-backed decision including choice, owner, and re-evaluation conditions.
- Compare planned versus actual and document deviations.

**Exercise C — Assess Outcomes and Limitations**

- Verify artifact/runtime identity.
- Summarize rollout, readiness, smoke tests, and metrics.
- State sample counts, observation windows, and cohorts.
- Record whether business checks finished or remain pending.
- Select the appropriate report status.

**Exercise D — Handover**

- Create at least two action items with owners, priorities, due times, and acceptance criteria.
- Write a handover note for the next shift.
- Specify escalation triggers based on approved guardrails.
- Have recipients confirm ownership in the lab environment where applicable.

## 25. Self-Assessment Rubric

| Criterion | Passing Standard |
|---|---|
| Release identity | Commit, pipeline run, digest, config revision, and target are traceable |
| Timeline | Events ordered by real time with actors and outcomes |
| Evidence register | Each major conclusion links to proper sources |
| Evidence quality | Exact version, environment, scope, timestamps, and samples |
| Execution results | Distinguishes request accepted, rollout completed, and runtime verified |
| Verification | Includes health, smoke, metrics, and scoped business checks |
| Decision log | Decisions list owner, rationale, timestamp, and conditions |
| Deviations | Planned/actual compared and deviations explained |
| Incidents/impact | Separates observations, hypotheses, confirmed causes, and impacts |
| Handover | Actions include owner, priority, due date, and acceptance criteria |
| Closure | Final status accurately reflects evidence and open items |
| Information safety | Contains no secrets or unnecessary sensitive data |

A submission falls short if a polished-looking report guesses digests, timestamps, results, or accountable people. Marking items `unknown` or `pending` when data is absent is expected; openly stating accurate limitations is far better than inventing unsupported conclusions.

## 26. Common Mistakes When Writing Deployment Reports

| Mistake | Consequence | Fix |
|---|---|---|
| Writing only "deploy success" | Unknown artifact and runtime state | Record digest, revision, rollout, and verification |
| Pasting long logs | Readers miss conclusions | Summarize and link to source evidence |
| Omitting timestamps/timezones | Cannot reconstruct timeline | Record timestamps with consistent offsets |
| Unfiltered dashboards | Metrics may come from other services/versions | Save queries/filters and time ranges |
| Reporting percentages alone | Missing denominators and impact scale | Record counts, denominators, and samples |
| Calling hypotheses root causes | Investigation veers off track | Separate observed, suspected, and confirmed |
| Omitting deviations from plan | Audits miss real decisions | Include planned/actual/deviations |
| Skipping unexecuted steps | Recipients think checks ran | Mark skipped/pending/blocked with reasons |
| Generic rollback notes | Unknown revisions and data state | Record artifacts, configs, operations, and post-checks |
| Handing over "keep monitoring" | No owner or exit criteria | Create time-bound actions with acceptance criteria |
| Closing reports with blocking actions | Incidents get forgotten | Use observing/needs reconciliation status |
| Putting secrets in reports | Credential exposure risk | Use secret references and access controls |

## 27. Pre-Release Report Checklist

- [ ] Change ID, release ID, service, and target environment are accurate.
- [ ] Source commit, pipeline run, artifact digest, and config revision are recorded.
- [ ] Artifact identity is reconciled with runtime.
- [ ] Timeline uses timezone-aware timestamps and actors.
- [ ] Planned and actual execution are compared.
- [ ] Prechecks, rollout, readiness, and operation states have outcomes.
- [ ] Smoke tests and business verification state scope, time, and evidence.
- [ ] Metrics include baselines, cohorts, sample counts, thresholds, and observation windows.
- [ ] Evidence register points to retrievable sources.
- [ ] Decision log includes decision makers and rationale.
- [ ] Deviations, retries, manual actions, and incidents are documented.
- [ ] Rollback/forward-fix and data/side-effect states are noted where relevant.
- [ ] Known impacts and unverified limitations are explicitly stated.
- [ ] Every open item has owner, priority, due time, and acceptance criteria.
- [ ] Handover note includes current state, watch items, and escalation triggers.
- [ ] Handover recipients are identified and acknowledged per workflow.
- [ ] Final status reflects actual results.
- [ ] Report contains zero secrets or unnecessary sensitive data.

## 28. Handover Acceptance Checklist

Report recipients should confirm:

- [ ] I know which release is running and its corresponding digest/config revision.
- [ ] I know current rollout status and traffic scope.
- [ ] I can access dashboards, logs, test reports, and release tickets.
- [ ] I understand the latest decisions and their rationale.
- [ ] I know which metrics to monitor and which thresholds trigger escalation.
- [ ] I clearly accept action items assigned to me or my team.
- [ ] I know due times and completion criteria.
- [ ] I know who the release owner, service owner, and incident contacts are.
- [ ] I know unverified limitations and residual risks.
- [ ] I have acknowledged handover acceptance via the designated channel/process.

A complete deployment report connects approved intent to the actual artifact, executed operations, runtime state, and business outcome. The evidence register enables auditing; the timeline shows sequence; the decision log explains why the team proceeded, held, stopped, or recovered; handover turns remaining work into concrete accountability. Close a report only when its status reflects actual evidence, limitations are transparent, and recipients clearly know what comes next.
