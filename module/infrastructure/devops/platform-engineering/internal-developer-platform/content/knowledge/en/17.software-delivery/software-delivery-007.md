# Displaying Pipeline, Sync, and Application Health Statuses Separately

A developer opens the portal and sees a status line reading **Deployment: Failed**. Yet what actually failed? The CI pipeline may have built and published the image cleanly; the GitOps controller may have synced manifests to the cluster; meanwhile, the application failed to start because of a missing secret. In another scenario, the pipeline is still running, GitOps already synced the desired revision, yet a canary is returning elevated HTTP errors. If the IDP collapses all of these into a single **Success/Failed** badge, developers cannot tell whether to fix code, wait for the controller, inspect configuration, or page operations.

A trustworthy **Internal Developer Platform (IDP)** must display at least three statuses separately:

1. **Pipeline status:** how far has the CI/CD workflow progressed in receiving, building, testing, packaging, and publishing?
2. **Sync/reconciliation status:** which revision of desired state has the deployment system read, applied, and converged?
3. **Application health:** is the live workload ready, serving correctly, and meeting required operational signals?

These three statuses relate closely yet answer three different questions. They progress at different speeds, have different sources of truth, and require different owners to act. The portal's job is **contextual aggregation**, preserving original sources and observation timestamps so developers know what is happening without fabricating a misleading green or red label.

This lesson belongs to the **Software Delivery** chapter of the **DEVOPS_INTERNAL_DEVELOPER_PLATFORM** module. The module designs an IDP as an internal product helping developers self-create services, provision resources, and deploy along golden paths—combining service catalogs, templates, self-service APIs, guardrails, platform operations, and developer experience measurement. This lesson focuses on **explainable delivery status**: measuring, storing, displaying, and acting on pipeline, sync, and application health as distinct state domains.

The resources, APIs, and <code>idp.example/v1</code> names below are **reference models**, not official APIs of any specific CI engine, GitOps controller, Kubernetes, or monitoring vendor.

> **Principle:** A green pipeline does not mean a healthy application; a successful GitOps sync does not mean rollout finished; passing readiness does not prove the new artifact is running. Every status must retain its own **owner, data source, revision, timestamp, and conclusion criteria**.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **pipeline execution**, **desired-state sync/reconciliation**, and **application/runtime health** statuses.
2. Explain why these three status domains can legitimately differ without contradicting one another.
3. Identify the source of truth and owner for each status without letting the portal guess on behalf of backends.
4. Design a state model carrying phase, conditions, generation, revision, observedAt, and reason codes.
5. Distinguish GitOps **Synced/OutOfSync**, CD **Progressing/Degraded**, and application **Ready/Unhealthy**.
6. Combine readiness/liveness/startup probes with service-level signals, SLOs, and dependency health.
7. Build a Delivery Status screen answering "what is waiting, where did it break, and who handles it?"
8. Handle duplicate/delayed events, polling, stale observations, partial rollouts, and Unknown states.
9. Design aggregation rules preventing false greens and false reds, especially across multiple replicas or backends.
10. Design alert routing, error taxonomies, runbooks, and ownership-based escalations.
11. Write contract tests covering state mapping, freshness, generation guards, and health conditions.
12. Measure feedback latency, sync convergence, rollout speed, application recovery, and self-service rates.

## 2. Scenario: Green Pipeline, Unhealthy Service

Suppose component <code>booking-api</code> belongs to <code>team-rentals</code>. A developer merges commit C; CI runs unit/contract tests, builds image digest D, and publishes to the registry successfully. The GitOps repository updates to D; the controller reads commit G and applies the Deployment. However, the new pods fail Ready due to a missing database secret binding.

| Status layer | Outcome | Authoritative confirmation |
| --- | --- | --- |
| Pipeline | **Succeeded** | CI run and test/build reports |
| GitOps sync | **Synced** | GitOps controller |
| Rollout | **Progressing/Degraded** | CD/controller rollout status |
| Application health | **Unhealthy** | Runtime probes and telemetry |
| Developer action | Check secret binding/config | Team owner + platform support |

Calling this "pipeline deploy failed" is inaccurate. The pipeline succeeded; sync succeeded; the failure sits in **application rollout/health**.

Another scenario: CI is running long tests while GitOps remains synced to the older revision and the older application is healthy. Showing the service as **Healthy** is accurate for the currently running revision—yet never implies the new release has deployed.

### 2.1. Four Questions on Screen

- **Pipeline:** which commit and run are building/testing/publishing? Which stage is active?
- **Sync:** which desired revision did the controller read and apply? Is there drift or a reconcile error?
- **Rollout:** how many replicas updated? Is the new revision receiving traffic?
- **Health:** how is the application serving? Are readiness, error rate, latency, and SLOs healthy?

Separating these questions helps developers take the right action and routes incidents to the right support team.

## 3. Three Status Domains and Separate Responsibilities

| Domain | Tracked subject | Primary question | Authoritative source |
| --- | --- | --- | --- |
| **Pipeline execution** | CI workflows, jobs, stages, artifacts | How did source build/test/publish? | CI engine/test runner/registry |
| **Sync/reconciliation** | Desired revisions and resource state | Has the controller applied desired state? | GitOps/CD controller |
| **Application health** | Pods/instances, endpoints, SLIs/SLOs | Is the application functioning properly? | Runtime, probes, telemetry/monitoring |
| **Release eligibility** | Artifacts, evidence, approvals, targets | Is the artifact permitted to deploy? | Release policy/approval authority |

Release eligibility is a related gate rather than identical to pipeline, sync, or health. An artifact may be eligible yet undeployed; an old app may be healthy while a new artifact is policy-blocked.

### 3.1. Pipeline Status Is Not Deployment Status

A CI run may end in <code>Succeeded</code> once it publishes an image. Even if a pipeline contains a deploy stage, keep **job/stage-level statuses** so users know which step completed. Never infer from CI pipeline success that the CD controller reconciled the runtime.

### 3.2. Sync Status Is Not Health Status

A GitOps controller can apply every resource cleanly and mark <code>Synced</code> while pods crash-loop or fail to reach the database. Sync describes **desired resource state**; health describes **operational capability of the workload/service**.

### 3.3. Health Status Does Not Prove a New Release

An older version may continue serving cleanly while a new revision's rollout stalls. A service-level "Healthy" badge must include revision/digest/observedAt so developers know **which version is healthy**.

## 4. Delivery Status Architecture

~~~mermaid
flowchart TD
    SRC["Source commit C"] --> CI["CI engine"]
    CI --> PIPE["Pipeline run/job status"]
    CI --> REG["Artifact registry: digest D"]
    REG --> REL["Release policy / eligibility"]
    GIT["Desired Git revision G"] --> CD["GitOps/CD controller"]
    REL --> CD
    CD --> SYNC["Sync / reconciliation status"]
    CD --> RUNTIME["Runtime workloads"]
    RUNTIME --> HEALTH["Application health / SLI / SLO"]
    PIPE --> IDP["IDP delivery status projection"]
    SYNC --> IDP
    HEALTH --> IDP
    REL --> IDP
    IDP --> DEV["Developer / owner / on-call"]
~~~

The IDP can build an aggregated **projection** for consistent UX, without becoming the source of truth for CI, CD, or monitoring. It should store links to native runs, Git changes, controller applications, deployment revisions, and health dashboards.

### 4.1. One Deploy Action May Span Multiple Operations

A deployment request may:

1. Reference a previously built artifact.
2. Open a GitOps PR or call a Deployment API.
3. Wait for approval.
4. Wait for controller sync.
5. Wait for rollout.
6. Wait for health analysis.

Never fabricate a single "pipeline run" wrapping independent execution backends. Use a <code>deliveryOperationId</code> linking sub-operations while preserving distinct native IDs.

### 4.2. Source of Truth and Owners

| Field | Source of truth | Failure owner |
| --- | --- | --- |
| CI phase/job | CI engine | CI operator or service owner by stage |
| Test results | Test runner/evidence store | Service owner/test owner |
| Artifact existence/digest | Registry | Registry operator/CI |
| Desired Git revision | Git repository | Repo owner/release owner |
| Sync/drift | GitOps controller | CD/GitOps operator |
| Rollout progress | CD/runtime controller | Workload owner + CD operator |
| Readiness/restarts | Runtime/orchestrator | Service owner/platform runtime |
| Error rate/latency/SLOs | Monitoring/telemetry | Service on-call |
| Release eligibility | Policy/approval service | Security/release authority |

Never route every error to the platform team simply because the portal displays everything on one page.

## 5. State Model: Phases, Conditions, and Revisions

A clear status model carries multiple layers:

- **Phase:** summary state of that specific object (e.g., <code>Running</code>, <code>Progressing</code>, <code>Ready</code>).
- **Conditions:** independent assertions such as <code>Synced</code>, <code>RolloutComplete</code>, <code>Available</code>.
- **Reason:** machine-readable reason code.
- **Message:** concise human explanation for developers.
- **Revision/generation:** which desired revision this status applies to.
- **Source/observedAt:** which system confirmed it and when.
- **Native reference:** links to logs, runs, apps, or dashboards.

### 5.1. Illustrative Condition Contract

~~~yaml
apiVersion: idp.example/v1
kind: DeliveryStatus
metadata:
  componentRef: component:org-rental/booking-api
  environmentRef: environment:org-rental/staging
spec:
  desired:
    artifactDigest: "sha256:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"
    configRevisionRef: config-revision:org-rental/booking-staging-19
    generation: 12
status:
  observed:
    generation: 11
    artifactDigest: "sha256:bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb"
    configRevisionRef: config-revision:org-rental/booking-staging-18
  conditions:
    - type: PipelineSucceeded
      status: "True"
      reason: RequiredJobsPassed
      observedAt: "2026-12-01T09:00:00Z"
      sourceRef: ci-run:org-rental/build-381
    - type: Synced
      status: "True"
      reason: DesiredRevisionApplied
      observedAt: "2026-12-01T09:03:00Z"
      sourceRef: gitops-app:org-rental/booking-staging
    - type: RolloutComplete
      status: "False"
      reason: NewReplicasNotReady
      observedAt: "2026-12-01T09:04:00Z"
      sourceRef: deployment:org-rental/booking-staging
    - type: ApplicationHealthy
      status: "False"
      reason: ReadinessProbeFailing
      observedAt: "2026-12-01T09:04:00Z"
      sourceRef: health:org-rental/booking-staging
~~~

Illustrative schema. Conditions must be updated only by authoritative systems—never accept <code>True</code> values from developer requests.

### 5.2. True, False, and Unknown

- **True:** authoritative source confirmed the condition holds for that revision.
- **False:** authoritative source confirmed the condition failed or was violated.
- **Unknown:** insufficient data, source unavailable, or data too stale.

<code>Unknown</code> does not mean <code>False</code>, nor may it be treated as <code>True</code>. If monitoring disconnects, the app may still be healthy, yet the portal lacks current proof.

### 5.3. Conditions Do Not Replace Phase

A rollout can be <code>Progressing</code> while <code>Synced=True</code> and <code>ApplicationHealthy=Unknown</code>. There is no contradiction; each condition describes a separate dimension.

## 6. Pipeline Status: Tracking Execution Through to the Exact Artifact

Pipeline status must retain essential context:

- Native pipeline/run ID and source commit.
- Trigger: pull request, push, tag, manual, schedule, or promotion.
- Build profile/workflow version.
- Current job/stage and phase.
- Test suites, outcomes, and subjects.
- Artifact digest/publish status.
- Started/finished/queue timestamps.
- Actor/requester and correlation ID.
- Permission-scoped native log URLs or diagnostic references.

### 6.1. Suggested Pipeline Phases

| Phase | Meaning | Terminal? |
| --- | --- | --- |
| <code>Requested</code> | IDP accepted the request | No |
| <code>Queued</code> | CI accepted run, awaiting executor | No |
| <code>Running</code> | Job/stage executing | No |
| <code>Verifying</code> | Aggregating tests/evidence/artifact | No |
| <code>Succeeded</code> | Required pipeline contract complete | Yes |
| <code>Failed</code> | Job/pipeline failed | Yes |
| <code>Cancelled</code> | CI confirmed cancellation | Yes |
| <code>TimedOut</code> | Backend confirmed timeout | Yes |
| <code>Unknown</code> | Backend state unverified | Do not assume terminal |

### 6.2. Aggregate Pipeline Status Can Mask Job-Level Failures

A workflow runs lint, unit, integration, build, and publish. If integration tests are conditionally skipped, the aggregate pipeline may still report green; policy needs to know whether skipping was **valid or accidental**. The portal should display required/optional jobs and skip reasons.

### 6.3. Build Succeeded While Artifact Publish Remains Unfinished

If the build stage finished yet registry push is retrying, the pipeline has not reached <code>ArtifactPublished</code>. Separate <code>BuildSucceeded</code>, <code>TestsPassed</code>, <code>ArtifactPublished</code>, and <code>ArtifactVerified</code> conditions—never let one green checkmark cover every step.

### 6.4. Test Results Bind to Subjects

Test reports can attach to commits, build runs, artifact digests, or deployment revisions. The portal must display the exact subject; unit tests on source never prove an image passed smoke tests. Evidence mismatches are release/policy errors, not merely display quirks.

## 7. Sync Status: Has Desired State Converged?

Under GitOps, controllers watch Git revisions and live resources. Key statuses include:

| Status | Reference meaning |
| --- | --- |
| <code>Unknown</code> | Current state could not be read |
| <code>OutOfSync</code> | Desired and live resources differ per comparison rules |
| <code>Synced</code> | Compared resources match desired revision per controller |
| <code>Progressing</code> | Some resources/rollouts have not stabilized yet |
| <code>Degraded</code> | Controller or health evaluation flagged unhealthy resources |
| <code>Suspended</code> | Reconciliation paused |
| <code>Missing</code> | Desired resource absent or unobserved |

Exact state names and semantics vary by controller. The IDP needs **per-provider adapter mapping** rather than assuming all backends define these identically.

### 7.1. Sync Differs from Rollout

A controller can apply a Deployment spec referencing image D and mark it <code>Synced</code>. Kubernetes then creates a ReplicaSet and pods—which may enter Pending, ImagePullBackOff, or CrashLoopBackOff. Separate rollout/health conditions are therefore mandatory.

### 7.2. Desired Revision and Observed Revision

A GitOps application may have read commit G12 while some resources remain unconverged—or the controller sits on G11 while Git holds G12. The portal must preserve:

- Desired Git commit/revision.
- Controller-observed revision.
- Last-applied revision when provided by backend.
- Resource-level sync conditions.
- Timestamps and reconciliation errors.

Never report "synced new commit" merely because a PR merged.

### 7.3. Drift Requires Interpretation

Drift may stem from manual patches, other controllers, defaulting/mutating admission, or field ownership. Not every field diff is an incident; specify which runtime-managed fields the platform ignores. However, drift in image digests, secret bindings, or security policies is critical.

### 7.4. Sync in API Backends

Deployment APIs need not emit a <code>Synced</code> state. Backends may expose <code>Accepted</code>, <code>Dispatched</code>, <code>Applied</code>, <code>Progressing</code>, or native operation states. Adapters should map these to meaningful conditions like <code>DesiredApplied</code> while preserving native statuses and URLs.

## 8. Application Health: A Running Process Is Not Necessarily a Healthy Service

Application health spans multiple layers:

1. **Process/container state:** is the process running, restarting, or crashing?
2. **Startup/readiness/liveness probes:** has the app finished booting, can it take traffic, and is it alive?
3. **Service routing:** do endpoints, service discovery, and ingress route to instances?
4. **Dependency health:** are databases, queues, caches, and external APIs responding?
5. **Functional health:** are business transactions succeeding?
6. **Service-level indicators:** error rate, latency, saturation, throughput.
7. **SLOs/error budgets:** does user experience meet targets within the measurement window?

A <code>Running</code> pod only states the container's runtime lifecycle state; it guarantees neither readiness nor business functionality.

### 8.1. Three Distinct Probes

| Probe | Question | Action on failure |
| --- | --- | --- |
| **Startup** | Has the app finished initializing? | Runtime waits before running other probes per config |
| **Readiness** | Can this instance receive traffic? | Orchestrator stops routing traffic to the instance |
| **Liveness** | Is the process deadlocked/needing restart? | Runtime restarts the container |

Never wire liveness probes to check every external dependency; a broad database outage failing liveness would trigger mass restart loops across all instances. Readiness may reflect serving capacity, yet must avoid cascading failures on brief dependency blips.

### 8.2. Probe Endpoints Are Not SLOs

<code>/healthz</code> returning 200 may prove only that an HTTP loop responds. <code>/ready</code> verifies prerequisites to accept requests. However, booking success rates or p95 latency SLOs require telemetry/SLIs—never infer them from basic probes.

### 8.3. Business Health

For <code>booking-api</code>, the service may pass readiness while rejecting every booking due to a dependency or business-rule break. Synthetic checks or business metrics like booking success rate help, provided privacy rules are respected and customer data never leaks into portal logs.

## 9. Dependency Health: Locally Healthy, End-to-End Degraded

A service can be healthy at the process level while a dependency fails:

~~~mermaid
flowchart TD
    USER["Client request"] --> API["booking-api"]
    API --> DB["PostgreSQL"]
    API --> QUEUE["Booking event queue"]
    API --> PAY["Payment API"]
    DB --> DBH["DB health"]
    QUEUE --> QH["Queue lag/availability"]
    PAY --> PH["Payment error/latency"]
    API --> APPH["Application health"]
    DBH --> SVC["End-to-end service view"]
    QH --> SVC
    PH --> SVC
    APPH --> SVC
~~~

### 9.1. Do Not Aggregate Dependency Health Mechanically

If an optional dependency fails while core booking continues, the service need not become completely <code>Unhealthy</code>. Distinguish:

- **Critical dependency:** service cannot perform core functions.
- **Degraded dependency:** specific capabilities are impaired.
- **Optional dependency:** fallbacks or feature flags absorb failure.
- **External dependency:** owned outside the team; display owner/incident links.
- **Shared platform dependency:** impacts multiple services simultaneously.

### 9.2. Health Propagation

The portal can show the service as <code>Degraded</code> due to payment API errors while identifying the dependency owner and impact. Never propagate dependency failures backward into pipeline status: CI still Succeeded, Kubernetes deployment may be Ready, while service availability is Degraded.

### 9.3. Avoid Health Check Loops

If service A's health endpoint calls service B, and B's calls A, one fault creates a cascading loop. Health endpoints should check only essential local dependencies without amplifying load or deadlocking during outages.

## 10. Rollout Health and Application Health Are Adjacent Layers

CD controllers track rollout: desired/updated/ready replicas, progress deadlines, canary steps, and analysis outcomes. Monitoring tracks application health: errors/latency/business SLIs, dependencies, and SLOs.

| Scenario | Rollout | Application health |
| --- | --- | --- |
| All new replicas Ready, business errors spike | May be Complete | Degraded/Unhealthy |
| 2/3 new replicas Ready, traffic still served by old | Progressing | May be Healthy at service level |
| Pods fail image pull | Failed/Progressing | Old service may remain Healthy |
| New canary healthy, old replicas healthy | Progressing | May be Healthy |
| HPA scales replicas after rollout completes | Complete | Evaluated independently |
| App Ready yet p99 latency breaches SLO | Complete | Degraded by SLO |
| Controller disconnected, runtime still serving | Unknown/Stale | May be Healthy if monitoring reports |

### 10.1. State Health Scope Explicitly

Every health status must clarify whether it applies to:

- Container/pod/instance.
- Workload/Deployment.
- Component/service.
- Environment/region.
- User journey/business capability.

Never compare <code>pod Ready</code> with <code>service SLO Healthy</code> as equivalent levels.

### 10.2. Traffic Distribution Matters

During rolling updates, 2 new replicas may be Ready before receiving traffic—or a canary takes 10% of traffic while 90% hits the old version. Application health must declare **revision/traffic scope** when conclusions cover only the canary slice.

## 11. State Aggregation: Summary Labels Must Never Hide Truth

Developers want an at-a-glance summary, yet the portal must preserve separate underlying domains.

### 11.1. Interpretation Matrix

| Pipeline | Sync | Rollout | App health | Interpretation |
| --- | --- | --- | --- | --- |
| Running | Synced (old desired) | Stable old revision | Healthy | New release in progress; old service healthy |
| Succeeded | OutOfSync | Not started | Healthy old revision | Artifact ready, desired unconverged |
| Succeeded | Synced | Progressing | Healthy | Rollout swapping versions; app currently serving |
| Succeeded | Synced | Complete | Unhealthy | Deploy applied, application failing |
| Failed | Synced (old) | Stable | Healthy | New pipeline failed; running version healthy |
| Succeeded | Unknown | Unknown | Stale | Insufficient sync/runtime telemetry |
| Succeeded | Synced | Complete | Healthy | Delivery target satisfies defined criteria |
| Blocked | Synced old | Stable old | Healthy | Release policy-blocked; old service running |
| Succeeded | Synced | Degraded | Degraded | New revision applied, rollout/health failing |

This table is not an absolute truth table; backend semantics and service contracts define specifics. The aim is **never inferring one domain from another**.

### 11.2. Suggested Aggregate Labels

You can display:

- **Deploying:** an operation is active, with sub-statuses.
- **Attention required:** a False condition needs action.
- **Blocked:** policy/approval prevents proceeding.
- **Healthy (current revision):** active revision passes health, though it may not be the latest candidate.
- **Unknown/Stale:** insufficient fresh telemetry.
- **Ready for promotion:** artifact/policy eligible, not yet deployed to target.

Never put a single green badge on a service if a new release has not converged or health telemetry is stale.

### 11.3. Prioritize Conditions by User Intent

If the question is "how is the service treating users right now?", application health and SLOs outrank the latest pipeline. If the question is "did release 42 finish deploying?", pipeline/evidence, desired revision, sync, rollout, and observed digest/config matter most. Dashboards must separate **service status** from **release operation status**.

### 11.4. Avoid Naive AND/OR Across All Conditions

An app with a degraded optional dependency is not necessarily down. Conversely, all pods Ready does not guarantee SLO compliance. Define health aggregation by **service criticality, user journeys, dependency weights, and SLOs** approved by owners.

## 12. DeliveryStatus API and UI Contract

An IDP API can expose endpoints such as:

~~~http
GET /api/v1/components/{componentId}/delivery-status
GET /api/v1/environments/{environmentId}/components/{componentId}/status
GET /api/v1/pipeline-runs/{runId}
GET /api/v1/deployments/{deploymentId}/sync-status
GET /api/v1/deployments/{deploymentId}/health
GET /api/v1/operations/{operationId}
~~~

Endpoints are examples, not vendor standards. An aggregated endpoint is fine provided the response cleanly separates <code>pipeline</code>, <code>sync</code>, <code>rollout</code>, <code>health</code>, and <code>release</code> blocks.

### 12.1. Illustrative Response

~~~json
{
  "componentRef": "component:org-rental/booking-api",
  "environmentRef": "environment:org-rental/staging",
  "desired": {
    "generation": 12,
    "artifactDigest": "sha256:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
    "configRevisionRef": "config-revision:org-rental/booking-staging-19"
  },
  "pipeline": {
    "phase": "Succeeded",
    "nativeRunRef": "ci-run:org-rental/build-381",
    "sourceCommit": "2e7b4a8d9350b61e627d0f81b34cfa8d1a24e3cc",
    "artifactDigest": "sha256:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
    "observedAt": "2026-12-01T09:00:00Z"
  },
  "sync": {
    "phase": "Synced",
    "desiredRevision": "git-revision:org-rental/deploy-staging-19",
    "observedRevision": "git-revision:org-rental/deploy-staging-19",
    "observedAt": "2026-12-01T09:03:00Z"
  },
  "rollout": {
    "phase": "Progressing",
    "updatedReplicas": 2,
    "readyReplicas": 2,
    "desiredReplicas": 3,
    "observedDigest": "sha256:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
    "observedAt": "2026-12-01T09:04:00Z"
  },
  "health": {
    "phase": "Degraded",
    "scope": "service",
    "reason": "DependencyErrorRateElevated",
    "observedAt": "2026-12-01T09:04:30Z",
    "sourceRef": "monitoring:org-rental/booking-staging"
  },
  "summary": {
    "phase": "AttentionRequired",
    "message": "Pipeline and sync completed; rollout has 1 replica remaining and service health is degraded."
  }
}
~~~

Hypothetical data. If <code>observedDigest</code> is unconfirmed by runtime, return null/Unknown—never copy desired values.

### 12.2. Per-Domain Source and Freshness

Pipeline may have been observed at 09:00, sync at 09:03, and health at 09:04:30. Never attach one shared timestamp suggesting everything was verified simultaneously. Each domain keeps its own <code>sourceRef</code>, <code>observedAt</code>, and <code>freshness</code>.

### 12.3. Status Endpoints Do Not Replace Native Diagnostics

The portal should provide permission-scoped deep links to CI logs, GitOps application diffs/events, CD rollout details, and monitoring dashboards. Never proxy raw secrets/logs into a broad internal API merely for UI convenience.

## 13. Error Taxonomy: Binding Errors to Stage and Owner

| Illustrative reason code | Domain | Symptom | Owner/next action |
| --- | --- | --- | --- |
| <code>BUILD_FAILED</code> | Pipeline | Compile/package error | Service owner/CI job owner |
| <code>REQUIRED_TEST_FAILED</code> | Pipeline | Test suite failed | Developer/test owner |
| <code>RUNNER_UNAVAILABLE</code> | Pipeline | Job lacks executor | CI operator |
| <code>ARTIFACT_PUBLISH_FAILED</code> | Pipeline/registry | Push/manifest failure | CI/registry operator |
| <code>ARTIFACT_EVIDENCE_MISSING</code> | Release | Missing provenance/test evidence | CI/security owner |
| <code>GIT_REVISION_NOT_OBSERVED</code> | Sync | Controller has not read new revision | GitOps operator |
| <code>RESOURCE_OUT_OF_SYNC</code> | Sync | Live and desired differ | CD/GitOps owner |
| <code>APPLY_PERMISSION_DENIED</code> | Sync | Controller lacks apply rights | Platform/IAM owner |
| <code>RESOURCE_MISSING</code> | Sync | Desired resource absent | Deployment owner |
| <code>IMAGE_PULL_DENIED</code> | Rollout/runtime | Runtime cannot pull image | Registry/runtime owner |
| <code>CONFIG_REFERENCE_NOT_FOUND</code> | Rollout/runtime | Missing config/secret binding | Service/platform owner |
| <code>READINESS_PROBE_FAILED</code> | Health/rollout | Instance cannot take traffic | Service owner |
| <code>RESTART_LOOP</code> | Health | Container crashing repeatedly | Service owner/on-call |
| <code>DEPENDENCY_UNAVAILABLE</code> | Application health | DB/queue/API down | Dependency owner + service owner |
| <code>ERROR_RATE_BREACH</code> | Application health | SLI breached threshold | Service on-call |
| <code>LATENCY_SLO_BREACH</code> | Application health | Latency breached SLO | Service on-call |
| <code>OBSERVATION_STALE</code> | Projection | Source stopped updating | IDP integration/observability |
| <code>STATUS_MAPPING_UNKNOWN</code> | Adapter | Unmapped backend phase | Platform integration owner |

### 13.1. Error Envelope

~~~json
{
  "conditionType": "ApplicationHealthy",
  "status": "False",
  "reason": "DependencyUnavailable",
  "message": "booking-api cannot connect to the production database.",
  "sourceSystem": "monitoring:org-rental/booking-production",
  "observedAt": "2026-12-01T09:04:30Z",
  "ownerRef": "team:org-rental/team-rentals",
  "supportRouteRef": "support:org-rental/booking-oncall",
  "relatedRefs": [
    "deployment:org-rental/booking-production",
    "config-revision:org-rental/booking-production-19"
  ],
  "nextActions": [
    "Check database binding and network policy.",
    "Verify which secret version the workload loaded."
  ]
}
~~~

Reason codes should be stable for automation and dashboards; messages stay developer-friendly. Exclude secret values, PII, or unauthorized internal stack traces.

### 13.2. One Error May Require Coordinating Multiple Owners

A database outage may belong to the database platform team, yet the service owner remains accountable for assessing impact and fallbacks. The portal should display both **primary owner and dependency owner** to avoid ping-ponging tickets.

## 14. Freshness and Unknown: Stale Status Is Not Current Status

A dashboard might show green health from 30 minutes ago even though the monitoring API went down. Without freshness tracking, developers trust outdated conclusions.

### 14.1. Each Source Needs Its Own Freshness Policy

| Source | Freshness considerations | When stale |
| --- | --- | --- |
| CI terminal run | Immutable once terminal; keep native record | Terminal outcome stays valid; aging does not make it stale |
| CI running job | Needs progress updates/heartbeats | Running stale or Unknown per backend |
| GitOps sync | Confirms whether controller reconciled latest revision | Sync Unknown/Stale |
| Rollout | Tracks replicas/conditions during deploy | Progress Unknown/Stale |
| Runtime probes | Follows scrape/health-check intervals | Health Unknown/Stale |
| SLO/SLI windows | Must declare window and update time | Incomplete/Stale window |
| External dependencies | Per telemetry/contract | Unknown if unverifiable |

No single TTL fits all status types. **Terminal CI results** remain valid history long-term; live health demands tight freshness windows.

### 14.2. Last Observed vs Current Status

Store:

- <code>lastObservedAt</code>: last time the source returned a response.
- <code>sourceUpdatedAt</code>: timestamp when the source says state changed, if available.
- <code>ingestedAt</code>: when the IDP received/stored the event.
- <code>freshnessState</code>: Fresh, Stale, or Unknown.
- <code>observationAge</code>: data age calculated at response time.

Never confuse event time with ingest time; a delayed event may carry an old <code>sourceUpdatedAt</code> despite just arriving.

### 14.3. Unknown Means Neither Healthy Nor Failed

If the controller drops off while monitoring still sees normal serving traffic, sync can be Unknown while app health stays Healthy. Conversely, if monitoring disconnects while CD reports rollout complete, application health is Unknown—never infer Healthy from rollout completion.

### 14.4. Terminal History Differs from Current State

Last week's <code>Succeeded</code> pipeline run remains valid history. Last week's <code>Healthy</code> status proves nothing about right now. UIs must display **timestamps and revisions** so historical records are never mistaken for live status.

## 15. Events, Polling, and State Reconciliation

CI, GitOps, CD, and monitoring all emit events that may duplicate, drop, or arrive out of order.

~~~mermaid
sequenceDiagram
    participant CI as CI engine
    participant CD as GitOps/CD controller
    participant MON as Monitoring
    participant AD as IDP adapters
    participant DB as Status projection
    participant UI as Developer portal
    CI-->>AD: PipelineCompleted event
    CD-->>AD: Sync/rollout event
    MON-->>AD: Health/alert event
    AD->>AD: Verify source, scope, revision
    AD->>DB: Guarded update by object/revision
    UI->>DB: Query delivery status
    DB-->>UI: Per-domain state + source + freshness
    AD->>CI: Periodic authoritative query
    AD->>CD: Periodic reconciliation
    AD->>MON: Query current health window
~~~

### 15.1. Minimum Event Handling Safeguards

1. Authenticate senders via signature/mTLS or provider-supported checks.
2. Verify tenant, component, environment, and native object mappings.
3. Deduplicate by event ID or well-defined idempotency key.
4. Compare revision/generation/sequence before transitioning state.
5. Store both source event time and ingest time.
6. Prevent stale events from downgrading terminal/current states.
7. Audit critical state transitions.
8. Poll/reconcile when events drop or critical actions need confirmation.

### 15.2. Delayed Old Event Arriving After Newer Event

Suppose <code>generation=12 Progressing</code> arrived, followed later by a delayed <code>generation=11 Ready</code>. The IDP must never mark generation 12 Ready. Guard by native generation/revision rather than timestamps alone.

### 15.3. Polling Does Not Completely Replace Events

Polling repairs projections after dropped webhooks, yet faces rate limits, pagination, and latency. Combine event-driven updates with periodic reconciliation; before sensitive production actions, query authoritative sources directly if freshness requires.

### 15.4. Health Events Need Scope

Alert events may target one pod, one region, or the whole service. Adapters must map scope accurately. Never mark an entire application <code>Unhealthy</code> over one pod restart when availability policies consider it degraded yet serving normally.

## 16. Rollout Status: Desired Replicas, Updated Replicas, and Traffic

For multi-replica workloads, rollout status should show detailed progress:

~~~yaml
status:
  phase: Progressing
  desiredReplicas: 3
  updatedReplicas: 2
  readyReplicas: 2
  availableReplicas: 3
  oldRevisionReplicas: 1
  conditions:
    - type: UpdatedReplicasAvailable
      status: "True"
      reason: TwoNewReplicasReady
    - type: RolloutComplete
      status: "False"
      reason: OldRevisionStillServing
~~~

Here, 3 replicas remain available because one old replica still serves. Service user traffic may look Healthy while the new revision rollout remains unfinished.

### 16.1. Ready Replicas Do Not Always Mean Active Traffic

Service meshes/ingresses may not route traffic to new instances yet, or a canary controller may send only a small fraction. Read traffic split/routing state when release contracts require it.

### 16.2. HPA and Autoscaling

Desired replica counts can shift dynamically via HPA or autoscalers. Do not flag spec vs observed replica differences as GitOps drift when an autoscaler owns that field. Separate field ownership from rollout tracking.

### 16.3. Stateful Workloads

Databases, brokers, and stateful sets have quorum and partition semantics. Never apply a blanket <code>readyReplicas == desiredReplicas</code> formula across every workload class; define health contracts per class.

## 17. Application Health: From Probes to SLOs

A health model spans multiple tiers and windows:

| Tier | Example signals | Scope |
| --- | --- | --- |
| Process | Process alive, crash counts | Instance |
| Probe | Startup/readiness/liveness | Container/pod |
| Workload | Ready/available replicas | Deployment/workload |
| Service endpoint | Endpoint availability, routing | Service/region |
| Dependency | DB connections, queue lag, payment API | Dependency |
| SLI | Request success ratio, latency, throughput | User traffic |
| SLO | Windowed reliability targets | Service/user journey |
| Business outcome | Booking success, job completion | Business capability |

### 17.1. Keep Health Endpoints Lightweight

Probes run frequently; if every probe executes heavy queries across all dependencies, checks add load and induce cascades when a dependency slows down. Separate liveness, readiness, and deep diagnostics.

### 17.2. SLOs Require Windows and Denominators

"5% error rate" requires a time window, request volume, error classes, and scope. 1 error out of 20 requests differs vastly in impact from 5,000 errors out of 100,000 despite identical percentages. Never aggregate SLOs while dropping sample sizes.

### 17.3. Services Can Be Partially Degraded

If the payment provider is slow while bookings queue safely in pending mode, the service may be <code>Degraded</code> rather than <code>Unhealthy</code>. The portal should display impaired capabilities and fallbacks rather than one opaque red status.

### 17.4. Not Every Alert Equals Health State

Alerts are notification/wake-up conditions; health state is a contract evaluation. A warning alert might not make a service unhealthy; conversely, an SLO burn might demand paging even while all probes pass.

## 18. Health Policies and Thresholds by Service Class

A critical API and a batch job define "healthy" differently.

| Service class | Appropriate health signals | Example states |
| --- | --- | --- |
| HTTP API | Readiness, success rate, latency, saturation, dependencies | Healthy/Degraded/Unhealthy |
| Queue worker | Consumer lag, completion rate, retries/dead-letter, freshness | Healthy/Backlogged/Unhealthy |
| Scheduled batch | Last successful run, duration, output checks, schedule freshness | Healthy/Late/Failed |
| Stateful service | Quorum, replication lag, storage, failover status | Healthy/Degraded |
| Frontend/static | Availability, asset delivery, synthetic user journeys | Healthy/Degraded |
| Internal tool | Availability, auth success, key workflows | Healthy/Unhealthy |

Never force HTTP health checks onto a cron job that opens no port. Service catalogs/templates should declare a **health profile** per workload type.

### 18.1. SLO Owners and Approvals

Service owners propose SLIs/SLOs; the platform supplies templates/telemetry defaults; product/operations/security may mandate baselines by criticality. Never let the portal invent arbitrary thresholds and certify services compliant.

### 18.2. Missing Telemetry

If a service has not instrumented SLIs yet, do not show <code>Healthy</code> merely because zero alerts fired. Show <code>HealthUnknown</code> or <code>TelemetryNotConfigured</code> alongside observability onboarding guidance.

## 19. What Should a Good Delivery Status Page Display?

Suggested layout:

~~~text
Component: booking-api
Environment: staging
Owner: team-rentals

PIPELINE
  Run: build-381 / Succeeded
  Commit: 2e7b4a8...
  Tests: unit Passed, contract Passed
  Artifact: sha256:aaa... / Published and Verified

SYNC
  Desired revision: deploy-staging-19
  Controller observed: deploy-staging-19
  Sync: Synced
  Last observed: 09:03
  Native diff/events: [link]

ROLLOUT
  Updated replicas: 2/3
  Ready replicas: 2/3
  Phase: Progressing
  Reason: OldRevisionStillServing

APPLICATION HEALTH
  Phase: Degraded
  Error rate: above service target
  Dependency: database connection failures
  Last observed: 09:04:30
  Owner: team-rentals/on-call

NEXT ACTION
  Check config/secret binding; inspect rollout events.
~~~

### 19.1. Information Priority Order

1. Current **user-facing impact** and data freshness.
2. Live running revision/digest/config.
3. Pipeline and release status for any incoming candidate.
4. Sync/rollout progress and blockers.
5. Native links, owners, and next actions.

Never let a prominent "Pipeline succeeded" banner overshadow a live application outage lower down the screen.

### 19.2. Separate Service Views from Release Views

- **Service view:** current runtime/health status per environment.
- **Release view:** a candidate/operation's journey from pipeline through rollout.
- **Pipeline view:** CI run/job and artifact history.
- **Environment view:** multiple components and overall target status.

A service can be healthy while a new release fails; a release can finish while the service degrades from an upstream dependency. Separate views answer separate questions.

### 19.3. Displaying Multiple Statuses Side by Side

Instead of one badge:

| Pipeline | Sync | Rollout | App health |
| --- | --- | --- | --- |
| Succeeded | Synced | Progressing | Degraded |

Add an explanation: "Artifact published and desired revision synced; 1 replica remains in rollout; application health is degraded due to database connection errors." Plain explanations help developers act faster.

## 20. Alerting and Routing: Right Person, Right Time

| Signal | Suggested route | Context to attach |
| --- | --- | --- |
| Required CI test failed | Service owner/developer | Commit, run, test report |
| Shared runner unavailable | CI operator | Queue, runner pool, impact |
| Registry publish/pull outage | Registry operator + affected owners | Digest, repository, region |
| GitOps controller sync failure | CD/GitOps operator | App, desired revision, reason |
| Apply permission denied | Platform/IAM owner | Principal, target, policy decision |
| New replicas not Ready | Service owner + runtime platform | Deployment revision, events |
| Error rate/SLO burn | Service on-call | SLI window, affected revision, traffic |
| Shared dependency outage | Dependency owner + affected services | Dependency graph, blast radius |
| Health telemetry stale | Observability owner | Last sample, source, affected dashboards |

### 20.1. Alerts Must Not Flood Without Correlation

One database outage can degrade dozens of services. Correlate/group alerts by dependency/region/incident to prevent paging storms, while preserving **impact context and owner** per service.

### 20.2. Ownership Must Come from a Verified Catalog

If an owner team is missing or an on-call route goes stale, show <code>OwnerUnresolved</code> and escalate to catalog/platform governance—never silently dump every alert onto the platform team.

### 20.3. Developer Feedback Differs from Incident Alerts

A failing unit test belongs in pipeline feedback, not an on-call page. Production SLO burn warrants high-severity alerting. Channels and severities must follow service-class policy.

## 21. RBAC and Protecting Status/Diagnostics

Statuses can expose source repos, artifacts, environment topologies, resource names, errors, and business metrics. Enforce permissions on both **viewing status** and **viewing diagnostic details**.

| Action | Suggested permission |
| --- | --- |
| View service-level health summary | Service/environment visibility |
| View native CI runs/logs | Repository/build scope + log redaction |
| View GitOps sync/diffs | Repo/environment permission |
| View runtime events | Cluster/namespace-scoped read |
| View SLO/business metrics | Service data access/privacy policy |
| View secret reference metadata | Sensitivity-specific permission |
| Request deploy/retry/cancel | Action entitlement |
| Approve production | Release authority |
| Mutate status projections | Disallowed for clients; trusted adapters/controllers only |

### 21.1. Never Leak Plaintext Secrets in Diagnostics

When a config reference is missing, report which secret ref failed to resolve and link to its owner/secret manager per permissions—never print secret values or tokens into events.

### 21.2. Logs Require Redaction

Native CI logs can contain env vars, command output, or test fixtures. Link to authoritative source systems with native permissions or serve sanitized diagnostics—never copy raw logs wholesale into the catalog "for search."

### 21.3. Status Ingestion Is a Privileged Write

Only authenticated adapters/service identities may update pipeline/sync/health conditions. Untrusted webhooks or user inputs must never write <code>ApplicationHealthy=True</code>.

## 22. Operating Adapters: Status Mapping and Capabilities

An adapter bridges providers into the IDP contract. It must declare:

- Provider/backend identity and version.
- Mapping from native phases → IDP phases/conditions.
- Native revision/generation/sequence fields if supported.
- Event types and verification methods.
- Polling/query endpoints and rate limits.
- Freshness/timeout semantics.
- Unsupported capabilities.
- Native links and support owner.
- Retry/idempotency constraints.
- Adapter/schema version.

### 22.1. Example Mapping

| Native source | Native status | IDP condition/phase |
| --- | --- | --- |
| CI engine | queued | Pipeline=Queued |
| CI engine | running | Pipeline=Running |
| CI engine | success | PipelineSucceeded=True |
| GitOps | synced | Synced=True |
| GitOps | out-of-sync | Synced=False / DriftDetected |
| CD rollout | progressing | RolloutComplete=False |
| CD rollout | healthy/complete | RolloutComplete=True (if revision matches) |
| Runtime probe | readiness failed | InstanceReady=False |
| Monitoring | SLO burn | ApplicationHealthy=Degraded per policy |
| Monitoring API timeout | no current data | ApplicationHealthy=Unknown/Stale |

A GitOps controller's native <code>Healthy</code> state often reflects Kubernetes resource health rules rather than business SLOs. Adapters must preserve native meaning without inflating conclusions.

### 22.2. Never Map Unknown to Success

If a backend introduces a new unrecognized status, emit <code>Unknown/UnmappedNativeState</code>, retain the raw native string in scoped diagnostics, and alert the adapter owner. Never fall back to Success just to keep the UI clean.

### 22.3. Adapter Versioning

When upgrading provider APIs, verify state mappings do not silently drift. Contract test suites should pin fixtures for supported native status versions alongside duplicate/out-of-order event cases.

## 23. Reliability: Events, Polling, Caching, and Reconciliation

### 23.1. Caching

Statuses can be cached for snappy portal loads, provided responses include timestamps/freshness. Before sensitive actions like promotions or rollbacks, query authoritative sources when cached data ages out or contracts demand fresh reads.

### 23.2. Polling with Backoff

Heavy polling during rollouts can overload CD APIs. Use adaptive intervals/backoff, prefer events, and increase poll depth while transitions are active. Once terminal, store history and stop polling—while live application health continues via separate telemetry.

### 23.3. Eventual Consistency

Pipeline completion, registry verification, and catalog artifact records may arrive at slightly different moments. Temporarily show <code>AwaitingArtifactEvidence</code> or <code>SyncPending</code> instead of declaring the artifact missing. After policy timeouts, classify as failure/unknown with next actions.

### 23.4. Projection Repair

Projections can be rebuilt from native sources if the event store corrupts, preserving idempotency and audit trails. Never hand-edit database status rows to green without reconciling the real source.

## 24. Incident Runbooks: Reading All Three Domains Properly

### 24.1. Pipeline Failed, Service Still Healthy

1. Identify the failed commit/run and specific stage/job.
2. Inspect test/build logs and owner.
3. Confirm live deployments still serve the older digest/revision.
4. Do not trigger a rollback merely because a candidate pipeline failed while runtime is healthy.
5. Fix source/workflow and re-run per idempotency policy.

### 24.2. Pipeline Succeeded, Sync OutOfSync

1. Confirm artifact digest is published and release-eligible.
2. Compare desired Git revision vs controller-observed revision.
3. Check PR/merge, repo path/branch, controller scope, and permissions.
4. Inspect diff/reconciliation errors.
5. Route to GitOps/CD owner if controller fails reading/applying desired state.
6. Never patch runtime directly "to match" while GitOps manages it.

### 24.3. Sync Synced, Rollout Failed

1. Identify which revision resources applied.
2. Inspect pod events, image pulls, startup/readiness, and config/secret bindings.
3. Verify observed digest against desired digest.
4. Check replicas, scheduling, quotas, and admission.
5. Assign config/runtime issue to the right owner.
6. Pause/roll back per impact against a known-good revision.

### 24.4. Rollout Complete, Application SLO Degraded

1. Identify traffic split and observed revision.
2. Compare errors/latency/throughput against baselines and windows.
3. Inspect dependencies, DB/queue/external APIs, and feature flags.
4. Determine whether errors started with the new revision or pre-existed.
5. Pause progressive rollout or roll back/forward-fix per policy.
6. Leave pipeline status unchanged; it accurately records build completion.

### 24.5. Health Unknown Due to Monitoring Outage

1. Identify affected telemetry source and last sample time.
2. Check alternate signals/health endpoints if permitted by runbook.
3. Keep status Unknown/Stale; never show Healthy simply because alerts stopped.
4. Page observability owners if ingestion/dashboards failed.
5. After recovery, reconcile the window and log the telemetry gap.

### 24.6. Portal and Native Status Diverge

1. Capture request/operation ID, native IDs, revision, and timestamps.
2. Query the authoritative source directly.
3. Inspect webhook signatures, event ordering, adapter mappings, and caches.
4. Fix the projection via reconciliation—never edit native sources to match a buggy portal.
5. Log an incident and add a contract test fixture.

## 25. Service Catalog and Templates Must Declare Health Contracts

A catalog entry should specify:

~~~yaml
apiVersion: idp.example/v1
kind: ComponentDeliveryProfile
metadata:
  id: booking-api-delivery-profile
spec:
  componentRef: component:org-rental/booking-api
  pipelineBindingRef: pipeline-binding:org-rental/booking-api
  deploymentBindingRef: deployment-binding:org-rental/booking-staging
  healthProfileRef: health-profile:http-api-standard
  requiredConditions:
    - PipelineSucceeded
    - ArtifactVerified
    - Synced
    - RolloutComplete
    - ApplicationHealthy
  owners:
    serviceTeamRef: team:org-rental/team-rentals
    platformTeamRef: team:org-rental/team-platform-delivery
    onCallRef: support:org-rental/booking-oncall
~~~

Illustrative contract; different workload types declare appropriate health conditions.

### 25.1. Templates Bake Observability In From Day One

When scaffolding a service, templates can provide:

- Startup/readiness/liveness probe conventions.
- Structured logging with correlation IDs.
- Metrics endpoints and standard labels.
- Trace context propagation.
- Default dashboards and alerts.
- Dependency declarations.
- Starter SLO/SLI definitions.
- Runbook/support ownership metadata.
- Delivery status links in the catalog.

Never wait until production launch to ask "who owns this?" or "where is health measured?"

### 25.2. Workload Class Dictates Conditions

HTTP APIs, batch jobs, queue workers, and stateful services need tailored profiles. A batch job can be healthy when its last scheduled run succeeded with valid output, even with zero long-lived Ready pods.

### 25.3. Missing Health Profiles Are an Explicit State

If a component lacks a declared health contract, the portal should display <code>HealthNotConfigured</code> or <code>Unknown</code> with onboarding guidance—never pretend Healthy due to silent alerts.

## 26. Testing: Proving Mapping and Aggregation Correctness

| Test case | Expected outcome |
| --- | --- |
| CI run Running, older app Healthy | Pipeline Running, service view Healthy on current revision |
| CI Succeeded, digest absent in registry | ArtifactPublished/Verified not True |
| GitOps Synced, rollout replicas 0/3 | Sync=True, RolloutComplete=False |
| GitOps OutOfSync, older app serving | Sync=False, health can be Healthy |
| Rollout Complete, SLO error rate breached | Rollout=True, ApplicationHealthy=Degraded |
| Pod Running, readiness failing | InstanceReady=False |
| Liveness failing, container restarting | RestartLoop/Unhealthy per policy |
| Optional dependency unavailable | Degraded feature or warning per health profile |
| Critical DB dependency unavailable | Service health degraded/unhealthy per contract |
| Monitoring API timeout | Health Unknown/Stale, no fake Healthy |
| Old terminal CI result | Pipeline history stays Succeeded; never used as live health |
| Duplicate events | No duplicate condition transitions |
| Delayed older-generation event | Does not downgrade current generation |
| New unmapped native status | Unknown/UnmappedNativeState |
| Stale portal cache | Freshness warning; queries source when required |
| 2/3 replicas updated, 1 old replica serving | Rollout Progressing, service can be Healthy |
| Canary 10% traffic degraded | Canary degraded; do not mislabel whole service if scoped |
| Service missing health profile | HealthNotConfigured/Unknown |
| GitOps sync API unavailable, monitoring healthy | Sync Unknown, health stays from monitoring |
| CI pipeline failed, older running revision healthy | Candidate failed; current service remains Healthy |
| User submits ApplicationHealthy=True | API rejects status from client |
| Spoofed webhook | Rejected and audited |
| Dependency outage degrades many services | Alerts correlated by dependency, keeping per-service impact |
| Runtime digest differs from desired digest | Observed revision mismatch; not Ready |
| SLO window lacks traffic | Inconclusive/insufficient sample, no fake pass |

### 26.1. Properties to Preserve

- **Status separation:** never infer pipeline, sync, and health from one another.
- **Source authority:** each condition updates only from its designated backend.
- **Revision binding:** statuses bind to exact component/environment/generation/digest.
- **Freshness:** live states carry sources, timestamps, and stale semantics.
- **Unknown safety:** missing data never converts into success.
- **Scope correctness:** pod/rollout/service/region/business health are never mixed.
- **No false Ready:** Ready requires observed target revisions and passing conditions.
- **Ownership:** reason codes carry owners/support routes.
- **Event idempotency:** duplicates/reordering never corrupt state.
- **Authorization:** status/logs/metrics shown only to authorized viewers.

### 26.2. End-to-End Status Test

Create a component from a template, build/publish an artifact, update GitOps/API desired revision, force sync to succeed while readiness fails; verify the portal displays green pipeline, green sync, and red/degraded rollout/health at the proper scope. Fix config, complete rollout, and confirm status advances with the new observed generation rather than request state alone.

## 27. Metrics: Measuring Feedback Quality and Operations

| Metric | Reference definition | What it improves |
| --- | --- | --- |
| **Time to first pipeline feedback** | Commit/PR to first useful error/test signal | Developer feedback speed |
| **Pipeline duration/queue wait** | Job queue and execution times | CI capacity/toolchain |
| **Time from pipeline success to sync** | CI/artifact ready to controller observing desired | Integration/registry/CD |
| **Sync convergence time** | Desired revision to synced/observed | GitOps/controller speed |
| **Rollout completion time** | Apply start to rollout contract complete | Deployment reliability |
| **Time to application healthy** | Deployment to health/SLOs passing | Release quality |
| **Stale status rate** | % of conditions past freshness targets | Adapters/observability |
| **Status mismatch rate** | Projection diverging from native sources | Data mapping quality |
| **False green incidents** | Portal reports pass while revision/health fails | Contract accuracy |
| **Health profile coverage** | % of services with probes/SLIs/owners | Observability adoption |
| **Actionable failure rate** | % of failures carrying reason/owner/next action | Developer self-service |
| **MTTD/MTTR by failure domain** | Detection/recovery times across CI/sync/app | Incident response |
| **Dependency-caused incident count** | Health incidents linked to dependencies | Resilience/coordination |
| **Support tickets per 100 deployments** | Manual escalations | Product friction |
| **Developer satisfaction** | Feedback after building/deploying/diagnosing | DX |

### 27.1. Segment by Failure Domain

Report CI failures, artifact/registry, sync/reconcile, rollout, application health, and telemetry issues separately. A single "deployment failure rate" hides whether to invest in runners, GitOps, runtimes, or observability.

### 27.2. Measure Both Freshness and Accuracy

A real-time status with broken native mapping is still wrong. An old yet accurate terminal pipeline result still has historical value. Apply freshness metrics **per data type**, never one universal TTL.

### 27.3. Never Optimize by Lowering Health Standards

Reducing degraded alerts by relaxing readiness probes or dropping metrics does not improve reliability. Track false greens, SLO breaches, and incident impact alongside timing metrics.

## 28. Common Anti-Patterns

| Anti-pattern | Consequence | Fix |
| --- | --- | --- |
| One "Deployment Success" badge for everything | Masks stage failures | Separate pipeline/sync/rollout/health |
| CI green = app healthy | False green | Derive health from runtime/telemetry |
| GitOps Synced = Ready | Pods may not be running | Separate rollout/app health |
| Pod Running = service available | Readiness/traffic/dependencies can fail | Probes + service SLIs |
| Omitting revision/digest on health | Healthy may describe old version | Bind status to observed revision |
| Missing monitoring data = Healthy | Blindness during outages | Unknown/Stale |
| Single TTL for all statuses | Stale terminal history or eternal stale health | Per-source freshness |
| Delayed events overwrite newer states | Dashboard generation regresses | Revision guards |
| Adapter maps unknown states to Success | Wrong status | Unknown/unmapped + alert |
| Health checks hit every heavy dependency | Cascading load/failures | Scoped probes and dependency policy |
| Any dependency failure marks service Down | False red | Criticality/fallback modeling |
| Reason codes lack owners | Developers ping wrong teams | Catalog ownership/support routes |
| All failures page platform on-call | Alert fatigue | Failure-domain ownership |
| SLOs based solely on readiness probes | Misses user experience | SLI/SLO telemetry |
| Canary healthy = full rollout complete | Confuses traffic/revision scope | Separate canary/full rollout states |
| Manual edits to portal pipeline status | Breaks source authority | Trusted adapter ingestion |
| Copying raw logs/secrets into catalog | Information leaks | Deep links + redaction |
| Templates lack health profiles | New services lack observability | Golden-path defaults |
| HPA changes flagged as GitOps errors | Reconcile tug-of-war | Field ownership |
| Dashboard shows only latest release | Hides which revision runs right now | Service view + release view |
| Alerting per service on shared dependency outage | Alert storm | Correlation/grouping |
| Not testing Unknown/stale states | Infinite green during backend outages | Freshness contract tests |

## 29. Practice Exercise: Designing Delivery Status for booking-api

**Context:** <code>booking-api</code> runs staging on Kubernetes. CI builds commit C into digest D, passing unit/contract tests. The GitOps controller reads desired commit G and marks Synced. The Deployment targets 3 replicas: 2 new replicas are Ready while 1 old replica still serves. Monitoring shows rising error rates from database connection failures. Currently, the portal only shows "Deployment succeeded."

### 29.1. Task A — Separating Statuses

1. Assign sources of truth for pipeline, sync, rollout, and application health.
2. Write a status projection with four domains and individual sources/observedAt timestamps.
3. Specify the pipeline status and test report subjects.
4. Distinguish desired digest D from per-revision/replica observed digests.
5. Write an overall developer message without using a vague single word "Failed."
6. Explain why the service can still serve traffic while rollout remains incomplete.

### 29.2. Task B — Health Contract

1. Define startup/readiness/liveness probes for the API.
2. Determine whether the database is a critical or optional dependency and why.
3. Choose SLIs for booking success, error rate, and latency.
4. Explain how to separate pod readiness from business SLOs.
5. Define health scope for the canary/new revision versus service-wide traffic.
6. Design behavior when the monitoring API goes unavailable.

### 29.3. Task C — APIs and Events

1. Write a DeliveryStatus response covering pipeline/sync/rollout/health.
2. Design event handling when an older generation arrives after a newer generation.
3. Define freshness policies for running pipelines, terminal pipelines, sync, rollout, and health.
4. Show how polling/reconciliation repairs projections after dropped webhooks.
5. Write reason code, owner, and next actions for database connection failures.
6. Design RBAC across CI logs, GitOps diffs, runtime events, and business metrics.

### 29.4. Task D — Operations and Testing

1. Write a runbook for CI Failed while old app remains Healthy.
2. Write a runbook for Synced while pods fail readiness.
3. Write a runbook for Rollout Complete while SLOs degrade.
4. Select 10 contract tests including Unknown/stale, duplicate events, and false Ready.
5. Select 5 metrics measuring feedback and diagnosis speed.
6. Propose dashboard elements helping developers find the right owner independently.

### 29.5. Reference Approach

**Statuses:** Pipeline Succeeded; GitOps Synced; rollout Progressing (2/3 new replicas); application Degraded due to database errors. Summary is **Attention required**, noting the older revision still serves if observed.

**Health:** Readiness proves an instance can accept traffic per contract; liveness indicates whether a process needs restart; business SLOs measure booking success/errors/latency over traffic. The database is critical if core bookings cannot complete without it; if fallback exists, document degraded mode.

**Freshness:** Each domain carries its own source and timestamp. Terminal CI results remain valid history; live health needs tight freshness matching scrape/alert intervals. Monitoring outages yield Unknown/Stale.

**Ownership:** CI test failures route to service/CI job owners; GitOps sync errors to CD owners; DB outages coordinate service on-call and database owners; stale mappings route to integration/observability owners.

**Metrics:** time-to-first-feedback, sync convergence time, time-to-application-healthy, status mismatch/stale rate, and support tickets per 100 deployments.

## 30. Self-Check Questions

**Question 1.** Does CI pipeline Succeeded mean the application is Healthy?  
**Answer:** No. CI reflects execution/tests/builds; health requires runtime and telemetry.

**Question 2.** Does GitOps Synced mean all replicas are Ready?  
**Answer:** No. Sync and rollout are separate conditions.

**Question 3.** Does a Running pod mean the service receives traffic?  
**Answer:** No. Readiness, routing, and dependencies may still be failing.

**Question 4.** Does Application Healthy prove a new candidate pipeline deployed?  
**Answer:** No. The older revision may still be serving.

**Question 5.** Can a monitoring API timeout map to Healthy because no alerts are firing?  
**Answer:** No. Return Unknown/Stale without current evidence.

**Question 6.** Should an old terminal CI result become Stale?  
**Answer:** Not necessarily. Historical terminal outcomes stay accurate; freshness applies to live service states.

**Question 7.** Can a service have Synced=True while ApplicationHealthy=False?  
**Answer:** Yes. Desired manifests applied, yet runtime/dependency issues broke the app.

**Question 8.** Can Rollout Progressing coexist with service Healthy?  
**Answer:** Yes. Older revisions can serve cleanly while newer ones roll out.

**Question 9.** Are readiness probes and SLOs interchangeable?  
**Answer:** No. Probes typically gate instances; SLOs measure windowed user/service outcomes.

**Question 10.** Does an optional dependency outage always mark a service Unhealthy?  
**Answer:** No. Evaluate criticality, fallbacks, and service contracts.

**Question 11.** Should users be allowed to submit <code>ApplicationHealthy=True</code> via self-service APIs?  
**Answer:** No. Only trusted monitoring/runtime sources update that condition.

**Question 12.** Can a generation-10 Ready event arriving after generation-11 Progressing set current status to Ready?  
**Answer:** No. Revision/generation guards must preserve newer state.

**Question 13.** If an adapter encounters a new unmapped native state, should it default to Success?  
**Answer:** No. Emit Unknown/Unmapped and investigate mapping.

**Question 14.** Why store both <code>sourceUpdatedAt</code> and <code>ingestedAt</code>?  
**Answer:** To distinguish when an event occurred from when the IDP received it, surfacing delays and reordering.

**Question 15.** If 2/3 new replicas are Ready while an old replica still serves, can the service be Healthy?  
**Answer:** Yes, though rollout is incomplete; surface both clearly.

**Question 16.** Is a health probe querying databases, queues, payments, and every external API every second always good?  
**Answer:** No. It adds load and triggers cascades; scope probes and frequencies wisely.

**Question 17.** Does a firing alert always equal Unhealthy status?  
**Answer:** No. Alert severities/thresholds relate to health contracts without being identical.

**Question 18.** Who handles unavailable runners?  
**Answer:** CI operators; notify service owners when releases are impacted.

**Question 19.** Why should aggregated status include native deep links?  
**Answer:** So developers can inspect root sources and details without erasing authoritative custody.

**Question 20.** Can one "Healthy" badge cover both the live service and a release candidate?  
**Answer:** No. Service health and release readiness answer two distinct questions.

## 31. Checklist for Implementing Pipeline, Sync, and Application Health Statuses

- [ ] Pipeline, sync, rollout, application health, and release eligibility are modeled separately.
- [ ] Every condition records its source of truth, owner, revision, and timestamp.
- [ ] Native provider statuses map cleanly per contract while preserving native refs.
- [ ] Pipeline status exposes job/stage details and test subjects.
- [ ] Artifact publish/verification is separated from build success.
- [ ] GitOps desired revisions, controller-observed revisions, and last-applied revisions are distinguished.
- [ ] Sync is never conflated with rollout complete.
- [ ] Runtime health distinguishes instance, workload, service, region, and business capability scopes.
- [ ] Startup/readiness/liveness probes have clear purposes and dependency boundaries.
- [ ] SLIs/SLOs define windows, denominators, owners, and service classes.
- [ ] Optional vs critical dependencies have explicit health semantics.
- [ ] Rollouts surface desired/updated/ready replicas and traffic scope.
- [ ] Unknown/Stale states are handled safely without false greens.
- [ ] Freshness rules are defined per source and data type.
- [ ] Events are authenticated, deduplicated, protected from reordering, and reconciled.
- [ ] API responses separate domains, sources, observedAt, and reasons.
- [ ] Status ingestion is restricted to trusted adapters/controllers.
- [ ] Error codes carry owners, support routes, and next actions.
- [ ] Dashboards separate service views, release views, and pipeline views.
- [ ] Native logs/diffs/events/metrics use permission-scoped deep links.
- [ ] Templates bake in probes, telemetry, health profiles, and ownership.
- [ ] Alert routing follows failure domains and groups shared dependency outages.
- [ ] Contract/E2E tests cover false greens, staleness, partial rollouts, and backend outages.
- [ ] Metrics track feedback latency, sync, health, mismatches, diagnosis time, and DX.
- [ ] STEP 4 content/readback completion does not prove production health controls are live.

## 32. Summary

**Displaying pipeline, sync, and application health statuses separately** means designing an **explainable delivery observability contract**. Pipeline answers how CI built/tested/published; sync answers how far the controller read and applied desired revisions; rollout tracks how much of the new revision is active; application health answers whether the live service serves users and meets SLIs/SLOs.

A strong IDP never compresses all of this into a single green or red badge. It preserves **authoritative sources, owners, revisions, conditions, timestamps, and freshness** per domain, synthesizing clear explanations and next actions. Thus a pipeline can be Succeeded while the app is Degraded; GitOps can be Synced while pods fail Ready; and a service can be Healthy on an older revision while a new release stays Progressing. Every combination carries meaning and deserves accurate representation.

When service catalogs/templates include health contracts and ownership from the start, adapters preserve native semantics, event/polling reconciliation fixes stale projections, dashboards separate service views from release views, and platforms measure feedback and recovery times, the **Internal Developer Platform becomes an internal product enabling faster self-service and self-diagnosis**. Software delivery speed then pairs directly with trustworthy status and operational resilience.
