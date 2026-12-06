# Understanding Progressive Delivery as Controlled Scope Expansion Based on Evidence

## 1. What problem does progressive delivery solve?

In the **DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY** module, learners compare Recreate, Rolling Update, Blue-Green, and Canary in terms of downtime, resources, and risk level. These strategies describe how versions are replaced or how traffic is shifted. However, a release is only truly safe when the team knows who the change affects, at what scope, what the operational signals look like, and when to continue or stop.

**Progressive delivery** is the practice of bringing a change into use through controlled steps. At each step, exposure to the new version is expanded when evidence regarding health, performance, and business outcomes meets defined criteria. If signals are bad, the process can pause, narrow the scope, roll back, or move to a fix-forward approach.

Progressive delivery is not just splitting traffic percentages. Scope can be expanded by:

- Percentage of requests routed to the new version.
- User groups, tenants, or internal accounts.
- Geographic regions, clusters, namespaces, or node groups.
- A set of capabilities enabled via feature flags.
- Device types, client versions, or business segments.
- Criticality of the tasks or data being processed.

The core point is that **every expansion has decision criteria and observable evidence**. Teams should not increase scope merely because a wait timer has expired if there is not yet enough data to evaluate.

After this lesson, learners can:

1. Explain progressive delivery and distinguish it from a standard deployment.
2. Choose how to slice release scope by traffic, users, regions, or features.
3. Combine Canary, Blue-Green, Rolling Update, and feature flags in a progressive delivery workflow.
4. Define guardrails, baselines, control groups, and promote/pause/abort criteria.
5. Read release-scoped telemetry to detect the impact of a new version.
6. Design rollbacks and ensure API, session, message, and database compatibility while multiple versions coexist.

## 2. Distinguishing deploy, release, and progressive delivery

These concepts are often used closely together, yet they describe different activities.

| Concept | Meaning | Key question |
|---|---|---|
| Build | Producing an artifact from source code and dependencies | Which artifact was produced? |
| Deploy | Placing the artifact and configuration into the runtime environment | Where has the version been installed? |
| Release | Allowing users or systems to use the change | Who has gained access to the new feature? |
| Rollout | The process of replacing or scaling a version across infrastructure | How many instances have switched to the new version? |
| Progressive delivery | Expanding exposure step by step based on guardrails and evidence | When is it permitted to expand further? |

An artifact may already be deployed across an entire cluster while the new feature remains disabled via a feature flag. Conversely, a small group may be routed to the new version while the majority of users remain on the old version. Therefore, deployment state and release scope must be tracked separately.

Progressive delivery bridges two dimensions of control:

1. **Infrastructure and version:** Which Pods, containers, VMs, functions, routes, or backends are running the new artifact?
2. **Exposure level:** Which requests, users, or features are being handled by the new behavior?

If a dashboard only displays the number of new Pods without identifying which requests or users have been exposed to the change, the team will struggle to assess the actual impact.

## 3. Principles of progressive delivery

### 3.1. Start with a small, meaningful scope

The initial group should be small enough to limit impact yet large enough to generate evaluable signals. A 0.1% traffic canary might receive too few requests to surface rare bugs; a group of 20 internal users might be more useful if they exercise critical business flows.

Choose scope based on three factors:

- **Blast radius:** the number of users, requests, or data items that could be affected if the new version fails.
- **Signal quality:** whether the sample size and behavioral diversity are sufficient to detect issues.
- **Operational cost:** the cost of maintaining two versions, running analysis, supporting users, and rolling back.

There is no single canary percentage that fits every service. 1%, 5%, 10%, or an internal tenant is merely a starting point to consider after understanding traffic and risk.

### 3.2. Expand based on evidence

Each stage needs clear questions. For example:

- Are the new Pods stably Ready?
- Do new requests show increased errors or timeouts?
- Does p95/p99 latency exceed thresholds?
- Are CPU, memory, connection pools, or queue lag increasing abnormally?
- Do critical business flows complete successfully?
- Have conversion rates or transaction success rates changed compared to the baseline?

Evidence should come from release-tagged telemetry, not merely from intuition or a single manual test.

### 3.3. Decide before expanding

Establish thresholds and corresponding actions in advance. Waiting until an incident occurs to agree on what counts as a severe failure can waste time in debate while the blast radius continues to grow.

Common decisions include:

- **Promote:** expand to the next stage when all mandatory guardrails pass.
- **Pause:** hold the current scope to collect more samples or investigate unclear signals.
- **Abort:** stop the rollout or disable the new feature when failure conditions occur.
- **Rollback:** shift infrastructure or routing back to the previous version if the new version causes impact.
- **Roll forward:** deploy a subsequent fix if rollback is unsafe or data has changed in an irreversible way.

### 3.4. Always enforce impact limits

Progressive delivery reduces blast radius by limiting initial exposure. It does not eliminate bugs. If guardrails are not sensitive enough, telemetry is not tagged with release metadata, or traffic is split incorrectly, a faulty release can still spread.

Set a hard cap for the experimental phase: maximum traffic percentage, maximum number of tenants, maximum number of regions, or maximum duration allowed in a mixed-version state. Only authorized people or processes should be allowed to raise the limit.

## 4. Ways to slice release scope

### 4.1. By traffic percentage

A gateway, ingress, service mesh, or traffic controller distributes a portion of requests to the new version. For example: 5% of requests to canary, 95% to stable.

This approach suits services with steady traffic where version can be attached to responses, logs, metrics, or traces. Note that the configured percentage does not always equal the observed request ratio in short windows. Sticky sessions, long-lived connections, load-balancing algorithms, retries, and client counts can all cause actual distribution to deviate from the target ratio.

### 4.2. By user group or tenant

Select a set of internal users, test accounts, or specific tenants. This approach is useful when evaluating complete business flows, such as login, order creation, test payments, or administrative actions.

Verify whether the test users represent real data shapes and behaviors. A group consisting solely of engineering staff may miss bugs related to large tenants, different locales, or special account configurations.

### 4.3. By region or infrastructure

Open first in a single cluster, cloud region, namespace, or node group. This approach is useful when risks relate to infrastructure, networking, CPU architecture, regional configuration, or local dependencies.

Avoid choosing a region with traffic so low that load cannot be evaluated. Also consider data representativeness and differences across regions.

### 4.4. By feature using feature flags

Feature flags allow deploying new code while enabling the new behavior only for a selected group. Flag rollout percentage can be increased from internal groups to broader users without redeploying the application for every scope change.

A feature flag is an exposure control mechanism; it does not replace version and infrastructure controls. The new code still resides inside the deployed artifact, so teams must test both on/off code paths, flag access permissions, default values, and behavior when the flag system is unavailable.

Flags should have an owner, purpose, expiration date, and cleanup plan. Long-lived flags create multiple behavioral branches and increase testing costs.

### 4.5. Shadow traffic

Shadowing sends a copy of requests to the new version to compare results while the primary response still comes from the current version. This evaluates load-handling capacity or compatibility without exposing new responses to users.

Exercise extreme care with side effects. Shadow requests must not send emails, charge money, create orders, emit messages, or write production data like real requests. Use anonymized data, isolated environments, dry-run modes, or side-effect-blocking adapters. Shadow responses are typically compared on content, latency, and errors; they do not automatically become official results.

## 5. Combining progressive delivery with deployment strategies

Progressive delivery is the orchestration of release expansion. Recreate, Rolling Update, Blue-Green, and Canary are strategies or mechanisms that can be used inside that workflow.

| Mechanism | How it integrates | Key considerations |
|---|---|---|
| Recreate | Release during maintenance windows or sequentially across environment groups | Each version replacement incurs downtime; unsuitable if canary traffic is needed within a single Deployment |
| Rolling Update | Gradually increase new Pods or roll out by workload group | Old and new Pods can receive requests simultaneously; requires API and data compatibility |
| Blue-Green | Provision green, test, route a group or entry point first, then expand | Both environments require sufficient resources; manage connection draining and rollback |
| Canary | Increase request percentage to the new version across steps | Requires version-tagged telemetry and controllable traffic routing |
| Feature flag | Enable new behavior for an expanding user group | Flags do not replace deployment, health checks, or artifact rollback |

A real-world workflow might use Rolling Update to roll out an image to Pods while keeping a feature flag off until infrastructure checks pass, then enable the flag for internal staff, then pilot tenants, and then expand gradually. Another workflow might use Blue-Green to stand up green, and then use a gateway to shift 1%, 10%, 50%, and finally 100% of traffic to green. Implementation depends on routing capabilities and service architecture.

### 5.1. Example release stages

The table below illustrates an example for an API with sufficiently high traffic. Percentages and durations must be adjusted based on real data.

| Stage | Scope | Minimum observation time | Promotion criteria |
|---|---|---:|---|
| Pre-release checks | CI, staging, smoke tests | Before opening production | Artifact, probes, and required tests pass |
| Internal | Internal users or pilot tenants | 15 minutes | No severe errors; core business flows pass |
| Small canary | 1% of requests | 10 minutes and sufficient samples | Error rate, latency, saturation within guardrails |
| Expansion | 5% then 20% of requests | Sufficient samples and observation window per step | Compared against stable/control with no regressions |
| Majority traffic | 50% of requests | Based on load and risk | Technical and business metrics continue to pass |
| Completion | 100% of requests | After cutover and verification window | No new requests hitting stable; rollback path remains valid as planned |

Do not treat the durations in the table as defaults. For a service receiving only a few dozen requests per minute, 10 minutes may not generate enough samples. For a payment system with a long business cycle, longer observation is needed to see final outcomes.

~~~mermaid
flowchart TD
    A["Build and test artifact"] --> B["Deploy candidate"]
    B --> C["Health checks and smoke tests"]
    C --> D["Open small scope"]
    D --> E{"Guardrails pass and samples sufficient?"}
    E -->|Yes| F["Promote to next step"]
    F --> G{"Target scope reached?"}
    G -->|No| D
    G -->|Yes| H["Complete release and continue observing"]
    E -->|Unclear| I["Pause and collect more evidence"]
    I --> E
    E -->|Threshold violated| J["Abort / rollback / roll forward"]
~~~

## 6. Designing guardrails and evidence

Guardrails are bounding conditions used to decide whether a release may expand. Guardrails must align with the specific risks of the service.

### 6.1. Technical metric groups

| Group | Common metrics | Question |
|---|---|---|
| Reliability | Request success rate, 5xx, timeouts, retries | Does the new version increase errors? |
| Latency | p50, p95, p99 latency | Do users have to wait longer? |
| Resources | CPU, memory, throttling, file descriptors | Does the new version consume abnormal resources? |
| Pod stability | Restart count, OOMKilled, readiness failures | Do containers start and remain stable? |
| Dependencies | Database latency, connection pool, cache hit, broker errors | Does the new version put pressure on dependencies? |
| Queues | Queue lag, consumer lag, retries/dead-letter | Is work backing up or failing to process? |

### 6.2. Business metric groups

Technical metrics can look normal while users fail to complete their tasks. Choose metrics that reflect outcomes:

- Sign-up or login completion rate.
- Order creation success rate.
- Confirmed transaction rate.
- On-time task processing rate.
- Valid data recording rate.
- Primary user flow completion rate.

Business metrics must be defined with their denominator, time window, and exclusion conditions. For example, "payment success rate" must distinguish application errors from transactions legitimately declined by a bank or user.

### 6.3. Baselines and control groups

To tell whether a candidate introduces a regression, compare it against an appropriate baseline. Options include:

- The stable version receiving traffic at the same time.
- Data from the same time window on comparable days.
- A similar user group without the new feature enabled.
- A pre-release baseline, if traffic and operating conditions are sufficiently similar.

Direct comparison between two groups requires similarity in region, user type, request type, device, and load level. If canary receives only simple requests while stable handles heavy ones, latency differences do not fairly reflect version quality.

### 6.4. Sufficient samples and observation time

Do not promote just because the observed error rate is 0 when the candidate has only received 12 requests. Specify:

- Minimum number of requests or transactions.
- Minimum time window.
- Key segments that must be represented in the sample.
- How to handle low or uneven traffic.
- When results are considered insufficient data.

For rare errors, larger sample sizes are needed for detection. For hourly or daily jobs, the observation window must cover the cycle. If data is insufficient, the right state is pause or continue observing, not automatic promotion.

### 6.5. Hard guardrails and warning signals

These can be categorized as:

- **Hard guardrail:** stop immediately upon violation, such as data loss, critical authentication failures, a 5xx spike, or safety boundary breaches.
- **Soft signal:** requires investigation or extended observation, such as a slight p95 latency increase that has not breached SLO.
- **Business guardrail:** business metrics degrade beyond acceptable limits.
- **Capacity guardrail:** resource usage nears thresholds where the next expansion step could cause overload.

Illustrative policy example:

~~~yaml
releasePolicy:
  candidate: catalog-v2
  stages:
    - exposure: 1
      unit: percent
      minDuration: 10m
      minRequests: 1000
    - exposure: 10
      unit: percent
      minDuration: 15m
      minRequests: 5000
    - exposure: 50
      unit: percent
      minDuration: 20m
      minRequests: 10000
  guardrails:
    max5xxRate: 0.5
    maxP95LatencyRegressionPercent: 10
    maxPodRestartIncrease: 0
    requireBusinessMetricCheck: true
~~~

This is a mock configuration to illustrate the concept, not a schema for Kubernetes or a specific controller. Thresholds like 0.5%, 10%, and request counts must be derived from each service's SLO, baseline, risk profile, and observability capacity. Do not copy these values verbatim to production.

## 7. Tagging telemetry with release and cohort

If metrics only carry a generic service label, teams cannot easily separate stable and candidate signals. Attach consistent version metadata to logs, metrics, and traces.

Useful attributes include:

- Service name and environment.
- Release ID or deployment ID.
- Released image digest or version.
- Cohort, track, or feature flag variant.
- Region/cluster/namespace.
- Request route or operation name.

Avoid putting user IDs, emails, tokens, or personal data into metric labels. High-cardinality labels increase cost and can overload metrics systems. Use controlled identifiers or appropriate sampling in traces and logs.

For example, a JSON log entry might contain:

~~~json
{
  "service": "catalog",
  "environment": "production",
  "release_id": "catalog-2026-11-30.2",
  "version": "2.0.0",
  "track": "canary",
  "region": "ap-southeast-1",
  "request_id": "req-example",
  "status_code": 200,
  "duration_ms": 84
}
~~~

This example illustrates metadata structure only. `request_id` should be a tracing identifier carrying no secrets. Use identical attribute names across stable and candidate so dashboards can compare them directly.

A service-wide aggregate metric can mask errors occurring only in canary. Conversely, looking only at canary can miss rising load on a shared database. Dashboards should include both per-cohort/version views and system-wide/dependency views.

## 8. Decision flow: promote, pause, abort, and rollback

Each release stage requires a clear decision. The following matrix can be used:

| Evidence state | Decision | Action |
|---|---|---|
| All hard/soft guardrails pass, sufficient samples and duration | Promote | Expand scope to the next step |
| No errors seen, but insufficient samples | Pause | Hold exposure, wait for more requests or business cycles |
| Metrics fluctuating, root cause unclear | Pause / investigate | Inspect segments, dependencies, load, and telemetry |
| Hard guardrail violated | Abort | Stop expansion, disable flag, or drain candidate traffic |
| Candidate causes regression and stable remains compatible | Rollback | Route requests back to stable, preserve logs and investigation data |
| Data changed in a way that makes rollback unsafe | Roll forward or recover data | Deploy a compatible fix and handle data per runbook |

### 8.1. Distinguishing pause from abort

Pause keeps the candidate at its current scope. It is useful when more samples or investigation are needed. However, set a time limit on pauses and designate who owns the next decision. A canary paused for many hours can still receive requests and produce side effects.

Abort stops the expansion workflow. Depending on architecture, actions may include setting traffic weight to 0, turning off a feature flag, scaling the candidate to 0, or restoring the stable version. Abort does not necessarily mean deleting the candidate immediately; keeping the environment may be needed to collect evidence.

### 8.2. Rollback is more than swapping an image

A rollback must include:

1. Routing new requests away from the candidate.
2. Confirming stable is Ready and has sufficient capacity.
3. Checking sessions, APIs, schemas, messages, and side effects.
4. Restoring routes or feature flags.
5. Draining in-flight requests on the candidate.
6. Confirming error rate, latency, and business outcomes recover.
7. Recording the release ID, timestamp, impact scope, and cause.

If the candidate wrote data using a new schema, stable must be able to read that data. Otherwise, roll forward or execute a data recovery procedure. Do not delete the candidate before preserving the logs, traces, and state needed for investigation.

## 9. Managing compatibility while multiple versions coexist

Progressive delivery typically creates a window where stable and candidate run or process data concurrently. This requires backward and forward compatibility across relevant contracts.

### 9.1. APIs and clients

If the candidate alters response fields or semantics, older clients may fail to parse the new response. Maintain a compatible contract during the release window or version APIs explicitly.

When mobile clients are distributed through app stores, you cannot assume all users update simultaneously. The backend must support client versions still within the support policy.

### 9.2. Databases

Use expand–migrate–contract:

1. Add the new schema while stable continues to function.
2. Release code capable of compatible reads/writes.
3. Backfill data and verify.
4. Expand the candidate based on evidence.
5. Remove the old schema only after the rollback window closes.

Do not let the candidate perform destructive migrations before the final promotion decision.

### 9.3. Messages and events

Older consumers may receive messages emitted by new producers. Keep message schemas compatible, version events, and handle unknown fields safely. For queues, monitor consumer lag, retries, dead-letter queues, and the handling of messages emitted before cutover.

### 9.4. Caches and sessions

Two versions may use different cache keys or structures. Version cache keys when needed, establish invalidation strategies, and verify session formats. If using sticky sessions, understand how long users may remain pinned to the older version.

## 10. Example progressive delivery setup on Kubernetes

Kubernetes Deployment supports RollingUpdate or Recreate rollouts. Deployment itself does not provide percentage-based traffic splitting for Canary. To control request percentages, teams typically need an ingress/gateway, service mesh, or rollout controller with integrated routing and metric analysis.

A Deployment manifest can explicitly label versions for observability:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: catalog-canary
spec:
  replicas: 2
  selector:
    matchLabels:
      app: catalog
      track: canary
  template:
    metadata:
      labels:
        app: catalog
        track: canary
        app.kubernetes.io/version: "2.0.0"
      annotations:
        delivery.example.com/release-id: "catalog-2026-11-30.2"
    spec:
      containers:
        - name: app
          image: registry.example.com/catalog@sha256:REPLACE_WITH_FULL_DIGEST
          ports:
            - name: http
              containerPort: 8080
          readinessProbe:
            httpGet:
              path: /readyz
              port: http
          resources:
            requests:
              cpu: 200m
              memory: 256Mi
~~~

This manifest only creates the candidate group and attaches metadata. It **does not automatically split 1% of traffic**. Configure routing in a component that supports traffic weights, then confirm the actual ratio using logs or metrics. Replace the placeholder digest with the approved full digest.

### 10.1. Basic observation commands

~~~bash
kubectl get deployments
kubectl get pods -l app=catalog -L track,app.kubernetes.io/version
kubectl get endpointslices -l kubernetes.io/service-name=catalog
kubectl rollout status deployment/catalog-canary
kubectl describe deployment catalog-canary
~~~

Read logs by release:

~~~bash
kubectl logs deployment/catalog-canary --since=10m
~~~

These commands show Kubernetes status and candidate logs. They do not prove that the routing controller distributed the exact percentage or that all production requests follow the plan. Cross-check route configuration, backend health, response versions, and gateway telemetry.

### 10.2. Pseudocode for automated decisions

~~~text
for each release_stage:
    set_candidate_exposure(stage.exposure)
    wait_until(stage.minimum_duration)

    if hard_guardrail_failed:
        abort_release()
        route_traffic_to_stable()
        notify_owner()
        stop

    if sample_count < stage.minimum_samples:
        pause_release()
        collect_more_evidence()
        continue

    if business_or_technical_metrics_are_ambiguous:
        pause_release()
        investigate()
        continue

    if all_required_guardrails_pass:
        promote_to_next_stage()

if all_stages_pass:
    mark_release_complete()
    keep_observing_during_rollback_window()
~~~

The pseudocode illustrates orchestration logic. In real implementations, define timeouts, retries, approval permissions, handling for metrics-system unavailability, and safeguards preventing two pipelines from mutating the same route simultaneously.

## 11. Common design mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Relying solely on traffic percentage | Insufficient samples or unrepresentative test group | Require percentage, sample count, and segment criteria |
| Omitting release IDs | Cannot tell which version owns a metric | Standardize version metadata across logs/metrics/traces |
| Measuring only 5xx errors | Misses latency, bad data, and business failures | Combine technical and business guardrails |
| Increasing exposure on a timer | Expands even when signals are unclear | Timer is only a minimum requirement; require samples and guardrails |
| Canary receives only light requests | Unfair comparison with stable | Stratify by route, tenant, and request type |
| No baseline | Cannot tell if fluctuations come from the release or load | Use stable/control or same-condition baseline |
| Rolling back without checking data | Old version cannot read new data | Design compatible schemas and rehearse rollback |
| Keeping feature flags indefinitely | Increases logic branches and configuration risk | Assign an owner, expiration date, and cleanup task |
| Shutting down candidate too early | Loses investigation evidence | Retain logs, traces, and artifacts per policy |
| Metrics backend fails | Cannot evaluate safety yet pipeline still promotes | Fail-safe: pause when required evidence is unavailable |

A key principle is that **insufficient evidence does not equal evidence of safety**. If the metrics system, tracing, or routing controller is unavailable, the workflow should transition to a pause state or a predefined fallback mechanism.

## 12. Hands-on lab: expanding a release based on evidence

### Objective

Deploy a new catalog version as a candidate, open scope to an internal group, and then gradually increase traffic. Learners must gather evidence at each step, make promote or pause decisions, and rehearse a rollback.

### Prerequisites

- A stable version currently serving traffic.
- A candidate artifact with an immutable digest.
- A routing layer supporting traffic splitting or feature flags capable of cohort selection.
- Responses/logs containing release ID and version.
- A dashboard showing error rate, latency, resource usage, and at least one business metric.
- An endpoint or test case that can simulate faults in a test environment.
- Stable and candidate compatible with the same database/session/messages during the release window.

### Steps

1. **Establish baseline:** record traffic, error rate, p95/p99 latency, CPU/memory, and business outcomes for stable.
2. **Deploy candidate:** push the new image to infrastructure, wait for Pods to be Ready, and run smoke tests via a preview path.
3. **Internal cohort:** enable the feature or route the candidate for an internal group; verify core flows.
4. **Small canary:** open 1% or a small cohort. Wait for the defined duration and request count.
5. **Evaluate:** compare candidate against stable for the same request types and regions; record every guardrail.
6. **Intentional pause:** if samples are insufficient, hold exposure and wait for more data. Do not auto-promote just because a timer expired.
7. **Promote:** if evidence passes, increase to the next step, such as 10% and then 50%.
8. **Simulate regression:** in the lab environment, make the candidate increase latency or return errors for a specific route.
9. **Abort/rollback:** trigger the guardrail, return traffic to stable or turn off the flag; preserve telemetry for analysis.
10. **Confirm recovery:** verify requests, sessions, data, queues, and business metrics.
11. **Complete:** upon reaching 100%, continue monitoring during the rollback window; clean up old versions and flags only as planned.

### Evidence log table

| Stage | Exposure | Sample count | Error rate candidate/stable | p95 candidate/stable | Business outcome | Decision |
|---|---:|---:|---|---|---|---|
| Internal |  |  |  |  |  |  |
| Canary |  |  |  |  |  |  |
| Expansion 1 |  |  |  |  |  |  |
| Expansion 2 |  |  |  |  |  |  |
| Completion |  |  |  |  |  |  |

### Analysis questions

- Why might a test group not represent all users?
- Why are both minimum sample count and observation time required?
- If error rate is stable but p95 latency rises, should you promote?
- If the candidate fails only for tenants with large datasets, how should the dashboard be segmented?
- If the metrics backend is unavailable, how should the pipeline respond?
- When is pause appropriate versus when is immediate abort required?
- If the candidate has written new data, is rolling back to stable safe?
- How do you prove real requests actually reached the candidate at the target exposure?

### Completion criteria

- Release ID and immutable digest identified for the candidate.
- Baseline and telemetry distinguishing stable/candidate in place.
- Each stage has defined exposure, sample count, duration, and guardrails.
- At least one data-driven pause/promote decision recorded.
- Abort/rollback rehearsed with data, sessions, and requests verified.
- Result report and proposed threshold adjustments for the next release documented.

## 13. Pre-expansion checklist

- [ ] Candidate artifact tested and identified by digest.
- [ ] Consistent release ID across logs, metrics, and traces.
- [ ] Initial cohort or exposure percentage defined.
- [ ] Cohort is representative of the behavior under test.
- [ ] Baseline or stable/control group available for comparison.
- [ ] Technical and business guardrails defined.
- [ ] Minimum sample count and observation window set for each step.
- [ ] Blast radius cap and maximum exposure established.
- [ ] Owners assigned for promote, pause, abort, and rollback.
- [ ] Routing or feature flag actual state is verifiable.
- [ ] Stable and candidate are compatible across APIs, databases, sessions, and messages.
- [ ] Fallback plan exists when metrics or controller are unavailable.
- [ ] Rollback rehearsed and data integrity verified.
- [ ] Plan in place for feature flag cleanup and resource reclamation post-release.

## 14. Self-assessment

Learners complete this lesson when they can describe a release workflow that starts with a small scope, gathers evidence, evaluates guardrails, and only then expands. They should distinguish deploy from release, understand cohort selection methods, know how to combine Canary/Blue-Green/feature flags, and define how to roll back when a new version causes a regression.

**Pitfalls to avoid:** treating progressive delivery as merely setting a traffic weight; promoting without enough samples; looking only at health checks or HTTP 200s; failing to separate stable and candidate metrics; forgetting to verify data written during the mixed-version window; and continuing to expand when observability systems do not provide reliable evidence.

The end result is a release policy with clear stages, each having a scope, duration, sample count, guardrails, and actions when thresholds are met or violated. The team can explain why a release was expanded, paused, or rolled back using observable evidence.
