# Recording Traffic-Shifting Decisions and Analysis Results with the Release

In the `DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY` module, the Recreate, Rolling Update, Blue-Green, and Canary strategies all generate critical operational decisions: when to begin shifting traffic, how much to shift, which signals justify continuing, and when to hold or roll back. If only a final state such as "deployment succeeded" is stored, the team will not know which version received traffic at each point in time, which analysis data was used, who approved, or why a decision was made.

Therefore, each release needs a **release record** linking the artifact, commit, configuration, traffic-shifting timeline, analysis results, and human or automated decisions. The record must enable anyone to reconstruct the timeline: which version ran where, how traffic was split, which metrics in which window were read, whether quality gates passed, whether data was sufficiently fresh/sampled, and what the next action was.

This lesson presents how to design a traceable and auditable release record, record decisions at each checkpoint, integrate CI/CD with GitOps, link telemetry to artifacts and rollouts, record approvals/exceptions, preserve history during rollback or roll-forward, and build a hands-on Canary example.

## 1. Why Record Decisions Alongside the Release?

A release is not merely a pipeline run. It is a sequence of changes spanning time and state:

1. An artifact is built from a specific commit and dependency set.
2. Manifests/configs are updated and the GitOps controller applies them to the cluster.
3. The new workload starts up, and health checks and readiness are verified.
4. Traffic is shifted across one or more steps.
5. Metrics, logs, traces, and business indicators are analyzed within defined windows.
6. The system decides to promote, hold, pause, abort, roll back, or roll forward.
7. The release completes or an incident is opened for remediation.

If only the final Git state is kept, you can know the current desired state, but not the preceding traffic-shifting steps. If only dashboards are kept, you can see metrics, yet not know which artifact digest the dashboard compared or what traffic weight was active at that time.

A release record connects these sources into a queryable history. It serves:

- **Debugging:** identify after which change and at which traffic checkpoint an error began.
- **Audit:** know who approved, which human/automation executed, and which evidence was used.
- **Reproducibility:** reconstruct the configuration, rules, and analysis window that produced a decision.
- **Incident response:** identify the exact artifact, region, cohort, and traffic to retain or roll back.
- **Learning:** compare expected decisions with actual outcomes to improve guardrails and release processes.

## 2. Unique Identifier for a Release

Each release needs a unique `release_id`, not just a display version like `v2.4.1`. A single version can be built multiple times with different dependencies, configs, or artifacts; thus immutable identifiers must be linked.

Core fields:

| Field | Meaning | Example |
|---|---|---|
| `release_id` | Unique ID for the release | `rel-checkout-20261130-0042` |
| `service` | Service being released | `checkout-api` |
| `source_commit` | Source commit built | Full Git SHA |
| `artifact_digest` | Immutable digest of the image/package | `sha256:...` |
| `version` | Human-readable version for operators | `2.4.1` |
| `build_id` | Build pipeline ID | `build-78123` |
| `config_revision` | Commit or revision of manifest/config | Git SHA or immutable tag |
| `environment` | Environment | `production` |
| `cluster` / `region` | Deployment destination | `prod-region-a` |
| `rollout_id` | ID of the specific controller/rollout | `rollout-5518` |
| `started_at` / `completed_at` | Start/end timestamps | RFC 3339 UTC |
| `initiated_by` | Initiating user or automation | User/service identity |

Do not rely on an overwritable image tag as the sole evidence. The record should keep the actual digest run by Pods, the config commit reconciled by the GitOps controller, and the observed cluster state.

### 2.1. Distinguishing Release, Rollout, and Decision

- **Release:** the logical release unit, tied to an artifact and change goal.
- **Rollout:** one deployment of a release to a specific environment/cluster/region/cohort.
- **Decision:** one decision at a specific checkpoint, e.g., Promote 5% → 20%, Hold, or Abort.

One release can have multiple rollouts across multiple regions; each rollout has multiple decisions. Do not collapse them into a single `status` field, as that loses step-by-step history.

## 3. Recording the Traffic-Shifting Timeline

Traffic shifts must be recorded as chronological events. Each event must state before and after states, scope of application, change source, and verification result.

Example Canary timeline:

| Time UTC | Stable | Canary | Scope | Action |
|---|---:|---:|---|---|
| 09:00 | 100% | 0% | Region A | Pre-release baseline |
| 09:10 | 95% | 5% | Region A | Start canary |
| 09:25 | 80% | 20% | Region A | Promote after gate passes |
| 09:45 | 50% | 50% | Region A | Expand to next checkpoint |
| 10:05 | 0% | 100% | Region A | Complete traffic shift |

This is an illustrative example; actual traffic share may not split evenly due to load balancing algorithms, sticky sessions, retries, or cohort routing. The record must distinguish **desired weight** (configured value) from **observed traffic share** (measured request ratio).

Each traffic event should store:

- `decision_id`, `release_id`, `rollout_id`.
- Timestamp of change request and timestamp controller confirmed application.
- `from_weight`, `to_weight`, stable/canary versions, and artifact digests.
- Environment, cluster, region, route, and tenant/cohort if applicable.
- Desired weight and observed request count/share in the measurement window.
- Executing actor: pipeline, rollout controller, or operator.
- Git commit/config revision associated with the routing change.
- Health/readiness result and reconciliation status.

For Rolling Update, traffic does not necessarily have explicit weights. In that case, store desired/available replicas, Pod counts per revision, `maxSurge`, `maxUnavailable`, Pod Ready timestamps, and request counts by version. For Recreate, record when the old version stopped, the duration with zero ready endpoints, and when the new version began receiving traffic. For Blue-Green, store before/after route state and the active environment at each checkpoint.

### 3.1. Do Not Confuse Configured Weight with Actual Traffic

For example, configuring a 10% canary does not mean exactly 10% of requests reached the canary. Sticky sessions, connection pooling, retries, connection counts, and low traffic can make observed distribution differ from intent.

Record both:

- `desired_weight_percent`: value requested from the controller.
- `observed_request_count` and `observed_share_percent`: actual request count/ratio in the measurement window.

If there is a large discrepancy, the next decision must examine routing propagation, session affinity, retries, or traffic mix before increasing weight.

## 4. Recording Reproducible Analysis Results

A result such as "error rate lower than baseline" is insufficient as evidence. Record the calculation method, input data, and limitations of the analysis.

Required fields:

| Field | Content |
|---|---|
| `analysis_id` | Unique ID of the analysis run |
| `analysis_version` | Version of query, rule, or analysis code |
| `metric_definition` | Definitions of numerator, denominator, aggregation, and unit |
| `baseline` | Stable/control group, version, and scope |
| `candidate` | Canary/treatment group, version, and scope |
| `window_start` / `window_end` | Analyzed event-time window |
| `queried_at` | Timestamp when the query executed |
| `freshness` | Ingestion lag, watermark, or data completeness |
| `sample_count` | Sample count per group and per metric |
| `result` | Point estimate, percentile, delta, or confidence interval |
| `quality_status` | PASS, FAIL, INSUFFICIENT_DATA, or PROVISIONAL |
| `source_refs` | Dashboard/query/run ID or reference snapshot |

### 4.1. Store Metric Definitions Too

Two dashboards both displaying `error_rate` may still compute it differently. One counts 5xx over total requests; another counts any non-2xx/3xx response; one excludes health checks while another includes them. The record must reference the metric definition or query version so the result can be re-interpreted accurately.

For latency, explicitly record units, route grouping, percentile/histogram source, and aggregation method. Never average per-Pod p99 values to produce a service-wide p99; with histograms, buckets can be merged first and percentiles computed on the combined distribution.

### 4.2. Record Freshness and Sample Adequacy

If telemetry arrives late, lacks labels, or has too small a sample size, the result must record the corresponding status. Never turn `INSUFFICIENT_DATA` into `PASS` simply because the pipeline needs a decision.

Example analysis record:

- Canary: 350 requests, 7 errors.
- Stable: 8,000 requests, 32 errors.
- Canary error rate: 2%; stable error rate: 0.4%.
- Canary ingestion lag p95: 4 minutes; stable: 20 seconds.
- 12% of canary records lack `service.version`.
- Quality status: `PROVISIONAL` or `INSUFFICIENT_DATA` per policy.

An appropriate decision may be Hold at current traffic, investigate the collector, and wait for complete data. The record must store both the figures and the reason reliability was insufficient.

## 5. Recording Decision Records at Each Checkpoint

Every Promote, Hold, Pause, Abort, Rollback, or Roll-forward must have its own decision record. A record should answer:

1. **What:** what decision was made?
2. **When:** when did the decision take effect and on which data window was it based?
3. **Who:** which human or automation proposed, approved, and executed it?
4. **Why:** what reasons and rules/thresholds led to the decision?
5. **Evidence:** which analysis ID, dashboard, trace, test report, or incident supports it?
6. **Scope:** which service, artifact, environment, region, cohort, and traffic weight were affected?
7. **Next action:** what is the next checkpoint, owner, and condition to proceed/stop?

Standardize the set of decision values so pipelines and dashboards do not have to infer from free-form text:

| Value | Meaning |
|---|---|
| `PROMOTE` | Permit advancing to the next traffic step |
| `HOLD` | Keep current traffic unchanged and wait for more data/evaluation |
| `PAUSE` | Pause the rollout or controller for investigation |
| `ABORT` | Cancel the current rollout and begin recovery procedures |
| `ROLLBACK` | Switch back to a prior release/artifact verified compatible |
| `ROLL_FORWARD` | Release a fix or change moving forward |
| `COMPLETE` | Finalize the rollout after final conditions pass |

Each decision record must include `actor`, `reason`, `evidence_refs`, `scope`, `occurred_at`, and `recorded_at`; decisions requiring approval must add `approval_ref` and the approver's role. If automation decided, store the policy/rule version and evaluated inputs so the outcome can be reproduced.

Example:

| Decision | Reason | Next Condition |
|---|---|---|
| Promote 0% → 5% | Startup/readiness passed; smoke tests pass | Observe error rate, latency, and data freshness for 10 minutes |
| Hold at 5% | Canary telemetry lagging, insufficient samples | Wait for collector to catch up; do not increase traffic |
| Promote 5% → 20% | Freshness and samples met; guardrails stable | Check by region and route |
| Abort | Payment errors exceed hard threshold | Shift traffic per runbook, open incident, and reconcile transactions |

### 5.1. Automated Decisions vs. Human-Approved Decisions

If the pipeline promotes automatically per policy, the record must still log the policy/rule version, inputs, and outputs. If an operator overrides or approves an exception, store identity, role, reason, expiration, and permitted scope.

Do not store merely `approved=true`. Store actor, timestamp, approval reference, and decision content. If the approver differs from the requester, explicitly record separation of duties per policy.

### 5.2. Store Original Gate Results and Exceptions Separately

If a gate results in Fail or Insufficient Data yet an exception is granted, preserve the original result. An exception is a separate decision tied to the release/rollout with a TTL, scope, evidence, approver, and compensating controls. Do not overwrite a Fail result to Pass, as that erases the truth of the analysis.

## 6. Release Records in GitOps

GitOps uses Git as the declarative source of desired state. However, Git commits alone do not fully describe observed runtime state or traffic decisions executed outside the repository.

Link three layers:

- **Desired state:** commit/manifest/config revision requesting which version and routing the cluster should run.
- **Observed state:** workload status, Pod revision, image digest, health, endpoints, and actual traffic.
- **Decision history:** reasons and evidence for each shift, hold, abort, or rollback step.

A Git commit might request 10% Canary, yet the controller has not reconciled or the load balancer has not applied it. The release record must store both the desired commit and observed timestamps to distinguish requests from actual outcomes.

### 6.1. GitOps Commits and Release Records Do Not Replace Each Other

Git stores reviewed declarative changes; the release record stores the progression and decisions of a release. Do not commit every metric snapshot or log into the repository, as that bloats Git and mixes runtime data with configuration.

Instead, commit manifests/configs and reference the commit from the release record. Store telemetry and analysis snapshots in an observability system or appropriate artifact store; the release record holds the URI/ID, checksum, and metadata needed for retrieval.

### 6.2. Avoiding Drift and Out-of-GitOps Changes

If an operator adjusts traffic directly in the load balancer dashboard without updating Git, the GitOps controller may reconcile it back. The release record must clearly log:

- Which person/automation made the change.
- Whether the change went through a Git commit or a runtime action.
- Which controller applied it and what the observed state is.
- Whether drift occurred and how desired state was re-synchronized.

Emergency out-of-Git changes must be recorded and reconciled back into a reviewed declarative state once the incident stabilizes.

## 7. Release Record Data Model

You can store a release manifest alongside append-only events. The manifest describes identity and scope; the event log records chronological events. Separating the two avoids rewriting history whenever release state changes.

### 7.1. Illustrative Release Manifest

```yaml
apiVersion: delivery.example.io/v1
kind: ReleaseRecord
metadata:
  releaseId: rel-checkout-20261130-0042
  service: checkout-api
  environment: production
spec:
  source:
    repository: platform/checkout-api
    commit: 8f31c2a9d4e5f678901234567890123456789abc
    buildId: build-78123
  artifact:
    image: registry.example.com/checkout-api
    digest: sha256:0123456789abcdef0123456789abcdef
    version: 2.4.1
  configuration:
    gitRevision: 4a8d1f0c
    manifestPath: deploy/production/checkout-api
  rollout:
    strategy: CANARY
    regions:
      - region-a
    trafficPlan:
      - 5
      - 20
      - 50
      - 100
  analysisPolicy:
    version: checkout-canary-v3
    minimumRequestsPerGroup: 1000
    maxErrorRateDeltaPercent: 0.5
    maxP95LatencyRegressionPercent: 10
status:
  phase: ANALYZING
  currentStep: 5
  desiredTrafficPercent: 5
  observedTrafficPercent: 4.7
```

This is an illustrative structure; API names and schemas must be adapted to your system. Do not place passwords, tokens, private keys, or secret values into the release record. Store only secret references/version IDs if needed for traceability.

### 7.2. Illustrative Decision Event

```json
{
  "event_id": "evt-20261130-0091",
  "event_type": "TRAFFIC_PROMOTION_DECIDED",
  "release_id": "rel-checkout-20261130-0042",
  "rollout_id": "rollout-region-a-5518",
  "decision_id": "dec-003",
  "occurred_at": "2026-11-30T09:25:00Z",
  "recorded_at": "2026-11-30T09:25:02Z",
  "actor": {
    "type": "automation",
    "id": "delivery-controller"
  },
  "scope": {
    "environment": "production",
    "region": "region-a",
    "stable_digest": "sha256:stable...",
    "candidate_digest": "sha256:candidate..."
  },
  "traffic": {
    "from_percent": 5,
    "to_percent": 20,
    "observed_percent_before": 4.7
  },
  "analysis": {
    "analysis_id": "analysis-20261130-102",
    "policy_version": "checkout-canary-v3",
    "window_start": "2026-11-30T09:10:00Z",
    "window_end": "2026-11-30T09:25:00Z",
    "quality_status": "PASS",
    "sample_count_candidate": 4200,
    "sample_count_stable": 79600,
    "evidence_ref": "observability://analysis/analysis-20261130-102"
  },
  "decision": {
    "result": "PROMOTE",
    "reason": "All required guardrails passed with sufficient fresh data",
    "next_checkpoint": "50_percent"
  }
}
```

The example shows that when the event occurred (`occurred_at`) differs from when the record was written (`recorded_at`). Distinguishing both timestamps helps detect pipelines writing events late or events arriving out of order.

### 7.3. Append-Only Event History

Do not mutate an old Promote event into Abort when a decision changes. Write a new event referencing the previous event—for example, `ROLLBACK_REQUESTED`, `TRAFFIC_SHIFTED_TO_ZERO`, `ROLLBACK_VERIFIED`. If an earlier event was recorded erroneously, create a correction event with reason and actor; keep the original for auditing.

## 8. Integrating CI/CD and GitOps

A pipeline can populate the release record across these stages:

1. **Build:** record commit, build ID, dependency lock, artifact digest, and provenance.
2. **Pre-deploy checks:** record tests, security scans, schema compatibility, and approvals.
3. **GitOps change:** record config commit, manifest revision, and pull request/change reference.
4. **Reconcile:** record controller, cluster, observed image digest, Pod revision, and health.
5. **Traffic step:** record desired weight, observed share, and timestamp.
6. **Analysis:** record query/rule version, event-time window, freshness, labels, sample count, and results.
7. **Decision:** record Promote/Hold/Pause/Abort along with actor, reason, evidence, and next checkpoint.
8. **Completion:** record final status, timestamp, active artifact, and any open actions.

### 8.1. Example Pipeline Flow

```mermaid
flowchart TD
    A[Build artifact] --> B[Create release record]
    B --> C[Run tests and security gates]
    C --> D[Commit desired state to Git]
    D --> E[GitOps reconcile]
    E --> F[Verify observed state and health]
    F --> G[Apply traffic checkpoint]
    G --> H[Collect metrics/logs/traces]
    H --> I[Run versioned analysis]
    I --> J{Decision}
    J -->|Promote| K[Record decision and next traffic step]
    K --> G
    J -->|Hold| L[Record reason and wait/re-analyze]
    J -->|Abort| M[Record abort and execute rollback/runbook]
    M --> N[Verify and close release]
    L --> H
```

### 8.2. Pipeline Idempotency and Retries

Pipeline jobs can retry after timeouts or worker restarts. If each retry creates a new release record, history becomes fragmented. Use an idempotency key based on release ID, rollout ID, and step ID; give events unique IDs to prevent duplicate writes.

A re-run analysis may create a new analysis run if queries/windows/inputs changed. Do not overwrite old results; link the new analysis to a new decision or correction event. If merely retrying with identical inputs, the same run/result can be returned per system semantics.

## 9. Recording History for Each Deployment Strategy

### 9.1. Recreate

For Recreate, store:

- Timestamp when old workload stopped and remaining serving replicas/endpoints.
- Duration with zero Ready endpoints.
- New version's artifact/config and timestamp when startup/readiness passed.
- Health checks, smoke tests, and errors/latency after opening traffic.
- Decision to continue or restore the old version.

Specifically record observed downtime rather than only planned downtime. If requests were interrupted, link incidents/request metrics and retry handling status.

### 9.2. Rolling Update

Record each batch or revision:

- Desired/available replicas, old/new Pod counts, and actual image digests.
- `maxSurge`, `maxUnavailable`, readiness transitions, and Pod terminations.
- Request share by version, not just replica count.
- Mixed-version compatibility, session/message/schema errors if any.
- Go/Hold/Abort checkpoint for each batch.

A newly Ready Pod does not mean the whole batch is safe; verify sufficient requests and metrics on the new version.

### 9.3. Blue-Green

Store Blue/Green environment IDs, artifact/config revisions, before/after routes, cutover timestamp, and observed traffic. If routing back to Blue, create a new decision/traffic event; do not delete the event where Green was active.

Also record database/schema state and session compatibility. Blue may still be running yet unable to read data written by Green; the release record must link these verification results before declaring rollback feasible.

### 9.4. Canary

Store each weight step, analysis window, sample count, freshness, label completeness, guardrails, approvals, and decision outcome. Analyze by region/route/cohort when traffic mixes differ.

If samples are insufficient, record `INSUFFICIENT_DATA` and decide Hold; never automatically treat missing data as Pass. If a hard guardrail is violated, record Abort along with reason and traffic-reduction actions.

## 10. Recording Rollback and Roll-Forward as Part of Release History

Rollback is a new change in history, not deleting a failed release. Record:

- The incident-causing release and associated artifact digest.
- Rollback reason and corresponding evidence.
- Target version, config revision, and restored traffic route.
- Request timestamp, application timestamp, and observed state.
- Schema, message, session/token, key, and side-effect checks prior to rollback.
- Post-rollback verification results: health, error rate, latency, data, and business logic.

If rollback is unsafe and the team chooses roll-forward, store a `ROLL_FORWARD` decision with reason, current data state, containment, hotfix/migration/compensation, and fix checkpoints. Link the new release to the incident release via `supersedes_release_id` or `remediates_release_id`.

Do not overwrite `release.status = FAILED` to `SUCCESS` just because a subsequent hotfix resolved the bug. The hotfix release is a distinct release; the incident can be closed once both histories are linked.

## 11. Data Integrity, Security, and Retention

Release records can contain sensitive details regarding topology, artifacts, approvers, and incidents. Enforce controls:

- **Authentication:** only valid actors/service identities may create events.
- **Authorization:** requesters, approvers, release controllers, and auditors have distinct permissions.
- **Integrity:** events carry signatures, checksums, or tamper-resistant storage policies per audit requirements.
- **Append-only:** recorded events are not silently deleted or edited; corrections create new events.
- **Confidentiality:** do not store secret values, tokens, private keys, or unnecessary personal data.
- **Retention:** retain records long enough for audits, incident reviews, and regulatory needs; apply matching retention to evidence stores.
- **Availability:** store records where they remain accessible even when pipelines or clusters suffer outages.
- **Clock discipline:** synchronize clocks and store UTC to order events across regions.

If evidence lives on a dashboard with short retention, export snapshots or store query/run references with checksums to ensure later reviewability. Do not rely on a dashboard URL that might expire after a few days.

## 12. Dashboards and Querying Release History

A release dashboard should allow filtering by service, release ID, artifact digest, environment, region, and rollout strategy. Useful panels:

| Panel | Content |
|---|---|
| Release overview | Version, commit, digest, config revision, owner, and status |
| Timeline | Build, deploy, readiness, traffic shifts, analysis, decisions, and rollback |
| Desired vs. observed | GitOps desired state compared against actual Pods/routes/traffic |
| Traffic by version | Request count/share by stable/canary and region |
| Analysis evidence | Error rate, latency, saturation, business metrics, sample count, and freshness |
| Gate/decision history | Rule version, PASS/FAIL/INSUFFICIENT_DATA, actor, reason, and approval |
| Data quality | Missing labels, ingestion lag, late events, and dropped telemetry |
| Recovery | Rollback/roll-forward target, recovery duration, and verification results |

Every panel must display the time window and timezone. Selecting a decision event should allow opening the exact query, artifact, commit, and evidence used for that decision.

## 13. Practical Example: Recording a Canary Release from 5% to 100%

Suppose `checkout-api:v2.4.1` is released in Region A. Stable is `v2.4.0`; canary is `v2.4.1`. Analysis policy requires at least 1,000 requests per group, p95 latency regression no greater than 10%, error rate delta no greater than 0.5 percentage points, and telemetry freshness under 2 minutes.

**Step 1 — Create the release record.** Record release ID, commit SHA, image digest, build ID, GitOps config revision, policy version, and rollout ID. Verify the actual image digest matches the built artifact.

**Step 2 — Record baseline.** Before shifting traffic, save stable request count, error rate, latency histogram, saturation, and business metrics by Region A/route. Record the event-time window, query version, and freshness.

**Step 3 — Shift 5%.** A GitOps commit requests 5%; the controller reconciles and confirms the route. The record saves both desired weight 5% and observed share 4.7%, along with timestamp and config revision.

**Step 4 — Analyze.** After 15 minutes, analysis logs 4,200 canary requests and 79,600 stable requests; error rates, p95/p99, sample sizes, ingestion lag, and missing labels. The evidence link binds to `analysis_id`.

**Step 5 — Promote Decision.** Policy version `checkout-canary-v3` evaluates guardrails as passing. Automation creates decision event Promote 5% → 20%, storing rule inputs, actor, and next checkpoint. If a human operator approves manually, store approver and approval reference.

**Step 6 — Repeat checkpoints.** At 20% and 50%, each window has its own analysis ID; never overwrite prior results. If a window lacks data, record Hold and retain current weight.

**Step 7 — Complete.** When 100% of traffic shifts to v2.4.1 and health/guardrails stabilize, log a Completed event, observed traffic share, completion timestamp, and active artifact.

**Step 8 — If errors occur later.** Create an incident and an Abort/Rollback or Roll-forward decision. Preserve prior Promote events, log new traffic shifts, and link the incident/release so investigators can reconstruct the full timeline.

## 14. Release Record Design Checklist

### Identity and Artifacts

- [ ] Separate release ID, rollout ID, and decision ID exist.
- [ ] Store commit SHA, build ID, artifact digest, and version.
- [ ] Store GitOps config/manifest revision and observed image digest.
- [ ] Distinguish releases from per-region/environment rollouts.

### Traffic and Analysis

- [ ] Store each traffic shift with from/to, desired weight, and observed share.
- [ ] Record region, route, cohort, stable/candidate digests, and timestamps.
- [ ] Store analysis ID, metric/query/rule version, and time window.
- [ ] Store numerator, denominator, sample count, freshness, and label completeness.
- [ ] Distinguish PASS, FAIL, PROVISIONAL, and INSUFFICIENT_DATA.
- [ ] Evidence is accessible and retained per retention policy.

### Decisions and Auditing

- [ ] Every Promote/Hold/Pause/Abort/Rollback/Roll-forward has its own record.
- [ ] Record actor, reason, evidence, scope, approval, and next checkpoint.
- [ ] Preserve original gate results when exceptions exist.
- [ ] Event history is append-only; corrections create new events.
- [ ] Pipeline retries do not create unintended duplicate records.
- [ ] Do not store secret values or unnecessary personal data.

### GitOps and Recovery

- [ ] Distinguish desired state, observed state, and decision history.
- [ ] Record drift or out-of-Git emergency actions.
- [ ] Rollbacks/roll-forwards are recorded as new changes without erasing old release history.
- [ ] Links exist between incidents, migrations, artifacts, and remediation releases.
- [ ] Dashboards reconstruct timelines and open the exact evidence used.

Recording traffic-shifting decisions and analysis results alongside the release gives the release a complete history from artifact to runtime state and operational decisions. Identify each release/rollout/decision, record both desired and observed traffic, store analyses with metric definitions, time windows, freshness, and sample counts, and preserve every action in an auditable event history. That way, the team can explain why a release was promoted, held, or rolled back and accurately reconstruct the evidence that led to each decision.
