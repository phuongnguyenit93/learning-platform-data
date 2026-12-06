# Distinguishing Progression by Time, Traffic Percentage, and Audience Cohort

> **Chapter:** Progressive Delivery  
> **Module:** DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY — compare Recreate, Rolling Update, Blue-Green, and Canary strategies by downtime requirements, resources, and risk level. Learners practice traffic shifting, health checks, release observation, data compatibility, and rollback on Kubernetes or cloud.

## Learning objectives

After this lesson, learners can:

1. Distinguish the three control dimensions of progressive delivery: **time-based progression**, **traffic-percentage progression**, and **audience-cohort expansion**.
2. Recognize that each dimension answers a different question: when to advance, how much traffic hits the new version, and who uses the new version.
3. Design a release schedule with checkpoints, advancement criteria, hold durations, and pause authority.
4. Distinguish gateway traffic weights from Pod or replica ratios in Kubernetes.
5. Select cohorts by user, tenant, region, client, or workload when blast radius needs to be bounded.
6. Combine all three dimensions into an observable, controllable, and rollback-ready progressive delivery policy.
7. Read Kubernetes/Argo Rollouts progressive rollout examples and identify the limitations of each configuration approach.

## 1. What is progressive delivery?

**Progressive delivery** is the practice of releasing a change in controlled steps, gradually increasing the new version's exposure to users or workloads. At each step, operations teams observe health and business outcomes, then decide whether to continue, hold steady, reduce exposure, or roll back.

Rather than shifting all traffic to the new version at once, teams can:

- Start with an internal group or selected tenants.
- Route a small percentage of production traffic to the candidate.
- Hold that percentage for a period of time or until enough samples accumulate.
- Gradually expand the percentage or user scope as guardrails pass.
- Halt and return traffic to stable if faults are detected.

Progressive delivery is not a single strategy that replaces all deployment methods. It is **an orchestration approach for releases** and can leverage Canary, Blue-Green, traffic splitting, feature flags, rollout controllers, or pipeline approval gates.

Three dimensions to distinguish:

1. **Time:** when is the next step allowed to occur?
2. **Traffic percentage/weight:** how many requests or workloads are routed to the new version?
3. **Audience/cohort:** which users, tenants, regions, or workload types are allowed to use the new version?

Overview diagram:

```mermaid
flowchart TD
    A[Release candidate] --> B[Select audience cohort]
    B --> C[Set initial traffic percentage]
    C --> D[Hold during observation window]
    D --> E[Evaluate health and business metrics]
    E --> F{Guardrails passed?}
    F -->|Yes| G[Expand traffic weight or cohort]
    G --> D
    F -->|Unclear| H[Hold / collect more data]
    H --> E
    F -->|No| I[Pause / return traffic to stable]
    I --> J[Investigate and roll back or forward fix]
```

These three dimensions can work together, but they cannot substitute for one another. Waiting 15 minutes does not guarantee traffic was routed properly; setting a 10% traffic weight does not guarantee a representative cohort; selecting a group of tenants does not specify when expansion is allowed.

## 2. Dimension one: time-based progression

### 2.1. Concept

Time-based progression defines **the timing or wait intervals** between release steps. For example:

- Start with the candidate exposed internally.
- After 10 minutes, move to the next observation step.
- Hold for another 20 minutes to collect metrics.
- After 30 minutes of stability, allow expansion.

A schedule can be fixed, or merely act as a minimum wait period before evaluating criteria. Distinguish between:

- **Time-driven:** advancing automatically once the timer expires.
- **Time-gated:** timer expiration merely makes the next step eligible for evaluation; guardrails or approvals are still required.
- **Metric-gated:** time serves only as an observation window; progression depends on metric results.
- **Manual approval:** advancing only when an accountable person approves.

For critical services, use time as a **minimum observation window**, paired with guardrails and promotion decisions. An expired timer alone does not prove a new version is healthy.

### 2.2. When is time-based progression useful?

- Waiting for startup, cache warm-up, or autoscaling stabilization.
- Faults that emerge only after sustained load or a business cycle.
- Background jobs needing time to process a sufficient message volume.
- Observing peak-hour traffic or batch cycles.
- Giving operations teams time to review dashboards and coordinate.
- Operating within scheduled change windows or deployment time limits.

Observation windows should align with **fault detection cycles**, not guesswork. For example, an API handling thousands of requests per minute can gather enough samples in minutes; a nightly reconciliation job may need an entire batch cycle.

### 2.3. Advantages and limitations

| Advantages | Limitations |
|---|---|
| Easy to schedule and coordinate on-call staff | Timers can expire before metrics have enough samples |
| Provides wait time for startup, warm-up, and observation | Does not guarantee the candidate receives representative traffic |
| Easy to forecast total rollout duration | Rare or peak-hour bugs may not have surfaced yet |
| Applicable to APIs, workers, and batches | Rigid schedules may advance even when guardrails degrade |
| Useful alongside approval gates | Waiting longer does not replace data and business validation |

### 2.4. Example time schedule

| Stage | Minimum window | Evaluation criteria |
|---|---:|---|
| Internal smoke | 5 minutes | Startup, readiness, dependency connectivity |
| Initial canary | 15 minutes | Error rate, latency, saturation, and business metrics |
| Expansion | 30 minutes | Sufficient samples, no per-endpoint/tenant regressions |
| Near full load | 30–60 minutes or per business cycle | Capacity, dependencies, data, and business outcomes |
| Post-promotion | Per SLO/runbook | Post-release monitoring and delayed side effects |

This schedule is illustrative. Do not apply fixed durations uniformly across all services. When traffic is low or bugs take a long cycle to surface, durations must be adjusted.

## 3. Dimension two: traffic-percentage progression

### 3.1. Concept

Traffic-based progression defines **how much actual traffic is routed to the new version** at each step.

Example plan:

- 1% of traffic to candidate.
- 5% of traffic to candidate.
- 10% of traffic to candidate.
- 25%, 50%, then 100% as guardrails pass.

Stable continues serving the remaining traffic during the transition. Percentages are typically enforced at the ingress, gateway, load balancer, service mesh, or progressive delivery controller.

### 3.2. Traffic weight is different from Pod count

Suppose a Deployment has 10 stable Pods and 2 canary Pods. You cannot assume the candidate receives exactly 2/12 = 16.7% of requests in all scenarios.

Actual traffic share also depends on:

- Whether the router supports weighted routing.
- How connections and requests are load-balanced.
- Long-lived connections via keep-alive, HTTP/2, WebSocket, or gRPC.
- Load and processing capacity of individual Pods.
- Sticky sessions, tenant skew, and request distribution.
- Retries, timeouts, and client retry behavior.

**Replica ratio is instance count; traffic weight is the proportion of routed requests/workloads.** Only when a specific routing mechanism guarantees proportional distribution can Pod counts approximate traffic share.

### 3.3. Stepping up traffic

| Step | Candidate traffic | Stable traffic | Objective |
|---|---:|---:|---|
| 1 | 1% | 99% | Detect severe faults with a small blast radius |
| 2 | 5% | 95% | Gather more requests and behavioral variety |
| 3 | 10% | 90% | Test higher load and dependencies |
| 4 | 25% | 75% | Observe candidate under significant load |
| 5 | 50% | 50% | Validate load balancing and coexistence |
| 6 | 100% | 0% | Promotion complete, continue monitoring |

Percentages must be evaluated against **actual traffic volume**. For a system handling 100,000 requests/second, 1% equals 1,000 requests/second—which may no longer be small for databases or downstream services. For a system with only 10 requests/hour, 1% may not produce enough samples to observe.

### 3.4. Advantages and limitations

| Advantages | Limitations |
|---|---|
| Fine-grained control over candidate exposure | Requires router or traffic manager support |
| Gradually increases load on the new version | Configured weight may differ from actual observed ratio |
| Easy to bound blast radius | Does not automatically guarantee a representative cohort |
| Enables side-by-side measurement of stable and canary | Shared dependencies can still be overloaded by the candidate |
| Fits Canary and progressive rollouts | Long-lived connections and sticky sessions skew ratios |

### 3.5. Confirm the denominator

When reporting "candidate receives 5%", specify 5% of what:

- HTTP requests.
- Sessions or users.
- Tenants.
- Messages.
- Jobs.
- Bytes or CPU time.
- Business transactions.

5% of users does not mean 5% of requests; 5% of Pods does not mean 5% of messages. One large tenant can generate the majority of traffic despite representing a tiny fraction of total tenants.

## 4. Dimension three: audience-cohort expansion

### 4.1. Concept

Audience-based progression determines **who or which workloads use the candidate**. Scope can expand from a small selected group to broader cohorts.

For example:

1. Internal staff or synthetic tests.
2. Opted-in pilot tenants.
3. A user cohort sampled across regions/clients.
4. Small and mid-sized tier tenants.
5. All customers.

Cohorts can be defined by user ID, tenant ID, account tier, region, client type, partition, or workload type. Assignment rules must be stable and observable.

### 4.2. Audience expansion differs from traffic ramp

These two concepts are often confused:

- **Audience expansion:** increasing the number or types of entities eligible to use the candidate.
- **Traffic ramp:** increasing the percentage of requests within the eligible audience routed to the candidate.

For example, the candidate is enabled only for 100 pilot tenants. The router may send 100% of those 100 tenants' traffic to the candidate, while 0% of other tenants hit the new version. Expanding to 1,000 tenants increases the audience even if the per-tenant traffic percentage stays unchanged.

Conversely, you can keep the same 100-tenant cohort while ramping their request share from 10% to 50%. Here, traffic ramps up while the audience stays constant.

### 4.3. Common audience types

| Audience | Example | Considerations |
|---|---|---|
| Internal staff | Staff accounts, dogfood groups | Good for smoke tests; behavior does not represent all customers |
| User cohort | 1% of users via stable hashing | Maintain consistent experience across sessions |
| Tenant cohort | Pilot tenants or tier-based tenants | Watch out for large tenants and skewed load distribution |
| Region | A cloud or geographic region | Regions may differ in load, network, and data |
| Client type | Web, mobile, partner API | Verify client versions and contracts |
| Workload cohort | A queue, partition, or worker group | Preserve ordering, ownership, and replay capability |
| Internal/synthetic traffic | Test accounts, synthetic transactions | Isolate side effects and avoid polluting production samples |

### 4.4. Advantages and limitations

| Advantages | Limitations |
|---|---|
| Bounds impact to specific targets | Requires reliable identity and cohort rules |
| Useful for tenant pilots or regional rollouts | Selected groups may suffer from selection bias |
| Preserves consistent user experience | Must handle users/tenants switching groups and active sessions |
| Tests specific clients or workloads | Does not automatically control candidate load |
| Pairs well with feature flags | Requires flag governance, allowlists, and change permissions |

### 4.5. Rules for selecting a meaningful cohort

Evaluate a cohort on:

- Representativeness across endpoints, clients, regions, load, and behaviors.
- Risk impact if the candidate fails.
- Enough users/tenants/jobs to observe.
- Impact on shared databases, caches, queues, and dependencies.
- Ability to return the cohort to stable quickly.
- Cohort stability across restarts, router deploys, or config changes.

Do not pick a cohort merely because it is convenient. Internal staff are a good starting point for smoke testing, but representative production cohorts are usually needed before broad promotion.

## 5. Direct comparison of the three control dimensions

| Criterion | Time-based progression | Traffic-percentage progression | Audience-cohort expansion |
|---|---|---|---|
| Question answered | When to advance? | How much traffic hits candidate? | Who gets to use candidate? |
| Control unit | Minutes, hours, business cycles, checkpoints | Requests, messages, jobs, bytes, or traffic weight | Users, sessions, tenants, regions, clients, partitions |
| Common tools | Pipeline schedules, pause/duration, approval gates | Ingress/gateway, service mesh, load balancer, rollout controller | Feature flags, allowlists, cohort assignments, routing rules |
| Primary effect | Pacing and observation duration | Load level and traffic blast radius | User/workload scope |
| Common risk | Advancing automatically without enough evidence | Actual ratio differs from configured weight | Skewed, unrepresentative, or overloaded cohort |
| When useful | Delayed faults, startup, batches, change-window coordination | Controlling candidate load | Scoping by customer segment or workload type |
| Does not guarantee | Health or accurate traffic | Representative audience | Traffic ratio or sufficient samples |

The three dimensions are conceptually independent:

- Time can advance without changing traffic weight.
- Traffic weight can increase within the same cohort.
- The cohort can expand while keeping traffic weight low.
- All three can be combined in a single policy.

## 6. Combining the three dimensions into a progressive delivery policy

### 6.1. Combination pattern

A policy can be expressed as follows:

1. **Audience:** only internal staff and 10 eligible pilot tenants.
2. **Traffic:** 10% of that group's requests go to candidate.
3. **Time:** hold for at least 15 minutes and until 5,000 requests are reached.
4. **Gate:** error rate, p95 latency, business metrics, and dependencies must pass guardrails.
5. **Expansion:** increase traffic to 50% within the same cohort.
6. **Further expansion:** expand cohort to 100 tenants, reset traffic to 10% and ramp up gradually.
7. **Promotion:** shift full audience and traffic to candidate after all checkpoints pass.

This example shows audience, traffic, and time changing independently so operators know exactly what changed at each step.

### 6.2. Illustrative combined rollout table

| Stage | Audience | Candidate traffic within audience | Minimum window | Step exit criteria |
|---|---|---:|---:|---|
| Smoke | Internal | 100% | 5 minutes | Startup, routes, dependencies |
| Pilot | 10 representative tenants | 10% | 15 minutes + enough samples | Error/latency/business pass |
| Expanded pilot | 10 tenants | 50% | 20 minutes + enough samples | Metrics stable at higher load |
| Expanded cohort | 100 stratified tenants | 10% | 15 minutes + enough samples | No regression across tiers |
| Ramp | 100 tenants | 25% → 50% | Per checkpoints | Capacity and business metrics pass |
| Broad rollout | All tenants | 10% → 50% → 100% | Per SLO | All guardrails pass |

This is only an illustrative example. Sensitive systems may hold small audiences longer; low-traffic services must increase durations or use synthetic traffic to gather sufficient signals.

### 6.3. Change one dimension at a time when isolating root causes

If you simultaneously expand the audience from 10 to 1,000 tenants, increase traffic from 10% to 50%, and skip observation windows, it becomes hard to tell which factor caused degrading metrics.

A helpful rule of thumb:

- Hold audience fixed and increase traffic to test capacity.
- Hold traffic weight fixed and expand audience to test behavioral diversity.
- Hold both fixed and extend time to observe delayed faults or business cycles.

You do not always have to change only one dimension at a time. However, during root-cause isolation or high-risk changes, controlled progression makes results easier to interpret.

## 7. Conditions for promotion, pause, and rollback

### 7.1. Promotion gates

Each step should have clear criteria:

- Candidate receives the intended audience and traffic weight.
- Request/user/job volume is sufficient for evaluation.
- Error rate and timeouts are within guardrails.
- p95/p99 latency shows no unacceptable regression.
- CPU/memory, connection pools, and dependencies retain headroom.
- Business metrics and data correctness meet requirements.
- No duplicate side effects or dropped messages.
- Dashboards, alerts, and on-call staff are ready.

**Wait duration is a minimum condition, never the sole evidence for promotion.**

### 7.2. Pause or hold

Hold at the current step when:

- Metrics lack sufficient samples.
- A business cycle has not finished being observed.
- One tier/cohort shows anomalies with unclear scope.
- Shared dependencies experience rising load.
- Unplanned config or routing changes occur.
- The meaning of a signal is not yet agreed upon.

Hold can keep serving the candidate at the current percentage or temporarily stop sending new traffic depending on the runbook. Distinguish between **holding the percentage** and **reducing candidate traffic to 0**.

### 7.3. Rollback or exposure reduction

When severe guardrails are breached:

1. Stop increasing traffic or expanding the audience.
2. Route candidate traffic back to stable or disable the feature flag per design.
3. Verify stable has adequate capacity and routes actually switched.
4. Inspect in-flight requests/sessions/jobs.
5. Reconcile data and side effects produced by the candidate.
6. Decide on image/config rollback, forward fix, or data recovery.

Route rollback does not undo database migrations, emitted messages, sent emails, or completed transactions.

## 8. Configuration and orchestration examples on Kubernetes

### 8.1. Argo Rollouts: traffic weight combined with time pause

Example Rollout with traffic steps:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: Rollout
metadata:
  name: catalog-api
spec:
  replicas: 10
  selector:
    matchLabels:
      app: catalog-api
  template:
    metadata:
      labels:
        app: catalog-api
    spec:
      containers:
        - name: api
          image: registry.example.com/catalog-api:v2
          ports:
            - containerPort: 8080
  strategy:
    canary:
      canaryService: catalog-canary
      stableService: catalog-stable
      trafficRouting:
        istio:
          virtualService:
            name: catalog-api
            routes:
              - primary
      steps:
        - setWeight: 5
        - pause:
            duration: 10m
        - setWeight: 10
        - pause: {}
        - setWeight: 25
        - pause:
            duration: 20m
        - setWeight: 50
        - pause: {}
```

This example shows traffic weights and pause durations in a single policy. You must configure complete stable/canary Services, VirtualService, selectors, controller, and CRD versions compatible with your actual cluster. A pause without a duration waits for manual promotion; a pause with a duration waits until the configured period elapses.

This configuration **does not automatically create user/tenant audience cohorts**. To control audience, add gateway routing rules, feature flags, or an assignment mechanism.

### 8.2. Feature flags: expanding audience while holding traffic within cohort

A feature flag system can manage which groups have the new capability enabled:

```text
if user.is_internal:
    candidate_enabled = true
elif user.tenant_id in pilot_tenant_allowlist:
    candidate_enabled = true
else:
    candidate_enabled = false

if candidate_enabled:
    evaluate_candidate_path()
else:
    evaluate_stable_path()
```

This is illustrative logic. Production systems require identity verification, allowlist management, change auditing, and consistent flag evaluation across services. Feature flags select code paths; they do not inherently create a separate Deployment or Pod.

### 8.3. Checking rollout status

```bash
kubectl argo rollouts get rollout catalog-api -n production
kubectl argo rollouts get rollout catalog-api -n production --watch
kubectl get pods -n production -l app=catalog-api -o wide
kubectl get events -n production --sort-by=.lastTimestamp
```

Command names and display capabilities depend on the Argo Rollouts CLI version. Confirm the plugin/CLI and RBAC permissions are installed before use.

### 8.4. Increasing traffic weight is not the same as increasing replicas

If a controller only scales up canary Pods without integrating a traffic router, request ratios are only approximated via load balancing. For accurate weighted routing, configure a gateway/service mesh or controller integration and measure actual traffic by version.

## 9. Three scenarios for choosing control dimensions

### Scenario A — High-traffic API with fast-appearing faults

**Context:** the catalog API receives tens of thousands of requests per minute; the candidate changes read queries; per-version metrics are comprehensive.

**Approach:**

- Start with a broad audience but a small traffic weight, such as 1%.
- Hold for at least a window long enough to observe requests across endpoints and clients.
- Step up 5%, 10%, 25%, 50% as guardrails pass.
- No need to narrowly restrict cohorts if traffic routing and version-segmented metrics are reliable.

**Focus:** traffic percentage controls load; time ensures an adequate observation window.

### Scenario B — Multi-tenant SaaS with large and small tenants behaving differently

**Context:** a billing API serves many tenants; some have millions of records and high transaction volumes. The candidate modifies invoicing logic.

**Approach:**

- Start with pilot tenants stratified by size and business type.
- Keep cohorts sticky by tenant ID.
- Limit candidate traffic within the initial cohort.
- Wait at least one billing cycle or use a prepared reconciliation dataset.
- Expand cohorts by tier once results and reconciliations pass.

**Focus:** audience determines who tests; time follows the business cycle; traffic weight must not be mistaken for tenant proportion.

### Scenario C — Nightly batch-processing worker

**Context:** a worker processes large datasets with each job running for tens of minutes; bugs only appear on certain file formats.

**Approach:**

- Select a representative file/dataset cohort with masking and edge-case formats.
- Run the candidate on a small job share or isolated queue/partition.
- Base observation time on job cycles, file counts, and output validation.
- Expand job volume once there are no data errors, duplicate side effects, or abnormal backlogs.

**Focus:** job count and data diversity matter more than Pod percentage; time must allow jobs to complete and reconcile.

## 10. Common mistakes

1. **Scheduling increases purely by time.** Ten minutes elapsing does not prove the candidate meets guardrails; metrics and sufficient samples are needed.
2. **Confusing traffic weight with replica ratio.** Two Pods out of 12 do not always equal 16.7% of requests.
3. **Confusing audience with traffic.** 10% of users does not mean 10% of requests; a single large tenant can generate overwhelming load.
4. **Expanding all three dimensions at once without checkpoints.** When errors emerge, it is hard to tell which change caused them.
5. **Using internal staff as final evidence.** Internal traffic rarely represents full production behavior.
6. **Monitoring only aggregate metrics.** One endpoint or cohort can fail severely while overall metrics look healthy.
7. **Failing to keep cohorts stable.** Users/sessions bouncing between stable and candidate degrade user experience and pollute results.
8. **Not measuring actual traffic share.** Configured router weights can diverge from actual request distribution due to connection reuse and skew.
9. **Promoting based solely on readiness.** Ready Pods do not prove data and business correctness.
10. **Rolling back only by changing routes.** You must inspect schemas, messages, transactions, and side effects created by the candidate.

## 11. Progressive delivery policy template

The following template can be used in a release plan:

```text
Release ID:
Service:
Candidate image digest:
Config revision:
Schema / migration version:
Stable version:
Candidate version:

Audience:
Assignment unit:
Cohort rule / salt version:
Excluded groups:
Traffic measurement unit:

Step 0:
  Audience:
  Candidate traffic:
  Minimum observation window:
  Minimum sample:
  Guardrails:
  Promotion owner:

Step 1:
  Audience:
  Candidate traffic:
  Minimum observation window:
  Minimum sample:
  Guardrails:
  Promotion owner:

Step 2:
  Audience:
  Candidate traffic:
  Minimum observation window:
  Minimum sample:
  Guardrails:
  Promotion owner:

Pause conditions:
Rollback conditions:
Forward-fix conditions:
Stable capacity for rollback:
Data / side-effect reconciliation:
On-call owner:
Final promotion approval:
Release record:
```

The policy must explicitly state the unit of percentage (requests, users, tenants, messages, or jobs), how actual distribution is measured, sample sufficiency criteria, and who holds promotion authority. Missing any of these can cause percentages to be misinterpreted.

## 12. Self-check questions

**Q1.** What question does time-based progression answer, and why is elapsed time insufficient for promotion?

*Suggested answer:* It answers when the next step is eligible for review. Elapsed time does not prove sufficient samples, good health, or completed business cycles; guardrails and evidence are required.

**Q2.** The candidate has 2 Pods out of 12 total Pods. Can we conclude it receives 16.7% of requests?

*Suggested answer:* No. Pod count does not equal traffic weight; you must examine router mechanics, long-lived connections, sticky sessions, Pod capacity, and measure actual requests by version.

**Q3.** There are 100 pilot tenants, and 100% of their requests go to the candidate. Is this a 100% production rollout?

*Suggested answer:* No. The candidate serves only 100% of the pilot cohort's traffic; the remaining tenants may still be on stable.

**Q4.** When testing load-handling capacity, which dimension should change first?

*Suggested answer:* Keep the audience fixed and increase traffic weight to test load, while monitoring dependencies and business metrics.

**Q5.** When testing a large-tenant segment, which dimension should change?

*Suggested answer:* Intentionally expand the audience by adding selected/reconciled large tenants; keep traffic weight and observation windows controlled enough to isolate impact.

**Q6.** Can feature flags perform an audience rollout without creating two Deployments?

*Suggested answer:* Yes. Feature flags can select code paths by user/tenant. However, you must manage shared state, data compatibility, flag permissions, and per-cohort observability.

**Q7.** If the candidate is stable at 10% traffic but fails at 50%, what should be checked?

*Suggested answer:* Capacity, connection pools, dependency saturation, cache/database contention, new request distributions, tenant skew, and downstream limits. Faults may only manifest once load crosses a threshold.

## Conclusion

Progressive delivery has three distinct control dimensions: **time determines when the next step is evaluated; traffic percentage determines how many requests/workloads hit the candidate; audience cohort determines who is exposed to the new version**.

Good design explicitly documents measurement units, cohorts, actual ratios, observation windows, guardrails, and approvers. All three dimensions can be coordinated to limit blast radius and collect stage-by-stage evidence. Expand only when samples, health, and business criteria pass; when anomalies appear, hold or reduce exposure, route traffic back to stable, and reconcile data per the runbook.
