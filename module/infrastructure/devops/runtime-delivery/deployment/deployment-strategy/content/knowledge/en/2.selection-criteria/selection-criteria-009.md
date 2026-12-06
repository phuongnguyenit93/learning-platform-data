# Building a Decision Matrix with Explicit Assumptions and Exclusion Criteria

> **Chapter:** Selection Criteria  
> **Module:** `DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY` — comparing and practicing Recreate, Rolling Update, Blue-Green, and Canary by downtime, resources, and risk on Kubernetes or cloud platforms.

There is no single best deployment strategy for every service. Recreate can be sensible when a maintenance window is acceptable and the system cannot run two versions simultaneously. Canary fits when initial traffic exposure must be limited, yet offers no help if the team cannot do weighted routing or observe per-version errors. Blue-Green supports rapid cutovers, yet requires enough resources to sustain two environments. Rolling Update often balances availability and cost well, provided both versions can run safely during transition.

This lesson builds a matrix to choose a strategy from verifiable constraints. Every decision must explicitly state **the assumptions it relies on**, **conditions that disqualify an option**, and **evidence required prior to release**.

After this lesson, learners can:

- Translate downtime, resource, and risk requirements into concrete selection criteria.
- Compare the four strategies against a uniform criterion set and spot trade-offs.
- Filter options using mandatory constraints before scoring preferences.
- Document assumptions covering workloads, routing, application health, data, and operational capability.
- Propose a primary strategy, fallback option, release gates, and a rehearsable rollback path.

## 1. Defining Matrix Inputs

Before comparing strategies, document the service's requirements. Avoid unmeasurable descriptions like "low downtime," "low resource cost," or "fast rollback."

| Criterion Group | Question to Answer | Verifiable Input Example |
|---|---|---|
| Downtime | How long may the service stop accepting requests? | Zero planned downtime; or max 5-minute maintenance window |
| Availability | How many healthy replicas/endpoints are required throughout rollout? | Always maintain at least 6 ready endpoints |
| Resources | How much CPU, memory, nodes, quotas, and spare capacity exist? | Can allocate at most +20% CPU and memory for the workload |
| Concurrency | Can old and new versions run concurrently? | Can co-read the schema and process events for at least 30 minutes |
| Exposure scope | Must initial user groups or request ratios hitting the new version be capped? | Start with internal group or at most 5% of requests |
| Traffic control | Does the platform support full route flips, weighted splitting, or cohorts? | Load balancer or service mesh supports 95/5 routing |
| Observability | Can errors and latency be segmented by version? | Dashboards have `version` labels, 5xx alerts, p95, and business errors |
| Recovery | What is the recovery time target and allowable data loss? | 10-minute RTO; RPO per service data policy |
| Operations | Are on-call staff, runbooks, and routing permissions ready during release? | Go/no-go approver and rollback executor assigned |

Numbers in this table are examples only. Release teams must derive thresholds from SLOs, product requirements, infrastructure limits, and data criticality.

### 1.1. Distinguishing Hard Constraints from Preferences

**Hard constraints** are non-negotiable requirements an option must meet. If an option violates one, disqualify it regardless of how high its total score is. Example: a payment service forbids planned downtime; Blue-Green requires two full environments while quotas only fit one; Canary needs weighted traffic splitting while the current gateway lacks it.

**Preferences** rank the remaining valid options. Example: preferring faster rollback, lower temporary cost, simpler operations, or fewer requests touching the new version.

Never add points to compensate for a violated hard constraint. An option failing a zero-downtime constraint cannot become valid simply because it is cheap and easy to operate.

## 2. Four-Strategy Comparison Matrix

The table below provides an initial guidance matrix. Statements assume the application can launch from packaged artifacts, exposes health checks, and runs on a suitable deployment platform. Actual outcomes depend on configuration, replica count, workload type, routing, and data compatibility.

| Criterion | Recreate | Rolling Update | Blue-Green | Canary |
|---|---|---|---|---|
| Transition approach | Stop old version, then start new version | Replace Pods/instances in batches | Prepare new environment, then switch routes to it | Send a fraction of traffic to new version, step up gradually |
| Downtime | Usually present; depends on stop, startup, and check times | Can approach 0 if healthy endpoints remain and new Pods take traffic only when ready | Can be very low once new route is ready; still involves route propagation and connection handling | Can approach 0 while stable keeps serving and canary route works properly |
| App resources during transition | Usually does not require two full version sets simultaneously; trades off a serving gap | Needs capacity for surge Pods per `maxSurge` while old Pods remain | Usually needs nearly two full application environments while keeping both | Needs extra capacity for canary group; amount depends on min replicas and shifted load |
| Initial exposure | Nearly the entire service once new version boots | Proportional to new Pods added to Service; not an exact request percentage | Usually shifts most or all traffic at cutover | Can be capped by request weight, user group, or cohort |
| Traffic control | Low | Medium at Pod level; depends on load balancing | High for full-route switch; does not create weighted splits on its own | High if gateway, ingress, service mesh, or rollout controller supports it |
| Version compatibility requirement | Can avoid runtime overlap, yet still needs new data compatible with rollback version | Must verify compatibility while old and new serve concurrently | Needs compatibility across new environment, data, and path back to old environment | Needs compatibility while stable and canary concurrently handle requests, data, or events |
| Typical rollback | Restart old artifact; usually incurs additional downtime | Reverse rollout to prior ReplicaSet/Pod template | Switch route back to healthy old environment | Drop canary weight to 0 or stop canary cohort |
| Operational complexity | Low to medium | Medium | Medium to high due to managing two environments and cutover | Higher due to metric analysis, cohort management, and multi-step ramps |
| Best suited when | Maintenance window acceptable; parallel runs hard or impossible | Sequential updates desired, surge capacity available, versions compatible | Full new environment testing and fast revert path desired | Need to cap exposure and have enough data to evaluate step by step |

### 2.1. Reading the Trade-Offs

- **Zero downtime is an architectural goal, not a promise baked into a strategy name.** Rolling Update can still cause outages if readiness fails, all Pods share a bug, capacity runs short, or a shared dependency breaks. Blue-Green and Canary remain subject to DNS, load balancers, connection draining, sessions, and shared services.
- **Resource estimates must include supporting components.** Beyond Pod CPU and memory, include quotas, node capacity, IPs, storage, database connections, caches, queue consumers, licenses, and cloud service limits. Blue-Green may double application compute without necessarily doubling the database if both share one.
- **Traffic percentage does not bound every impact.** A 5% Canary can still cause massive harm if the new version runs migrations, writes shared data, emits incompatible events, or spikes database load.
- **Code rollback does not equal data rollback.** If the new version altered schemas, wrote new formats, or triggered external side effects, separate plans for compatibility, reconciliation, compensation, or data recovery are mandatory.
- **Rolling Update is not a weighted Canary.** The controller replaces Pods incrementally; requests distribute across ready endpoints per load balancer behavior. Guaranteeing exact request percentages or cohorts requires a supporting routing layer.

## 3. Assumptions and Exclusion Criteria by Strategy

These conditions help teams check feasibility before choosing. "Disqualified" means the option fails current constraints; if architecture or operating conditions change, it can be re-evaluated.

### 3.1. Recreate

**Assumptions to confirm**

- Service owner accepts downtime inside an announced maintenance window.
- New version artifacts and configs exist; old version can still be redeployed if needed.
- Workload can stop and restart without losing unsaved state or corrupting data.
- Stop, startup, readiness, and post-release verification fit within the allowed window.
- Data migrations have a recovery plan or ensure the old version still runs after changes.

**Disqualify when**

- SLO or service contract prohibits planned downtime.
- Service lacks request queuing, maintenance-mode fallback, or proper outage notification.
- Startup, data sync, or health check duration cannot fit inside the maintenance window.
- Stopping all instances drops critical in-memory state with no persistence or recovery path.

Recreate saves parallel compute resources, trading them off against service downtime. Never pick it solely for simple config if downtime impact is unacceptable.

### 3.2. Rolling Update

**Assumptions to confirm**

- Sufficient replicas or capacity exist to keep minimum serving endpoints alive throughout rollout.
- Old and new versions can coexist during the transition period.
- Readiness probes reflect true request-serving readiness; apps handle graceful shutdown and in-flight requests.
- `maxSurge` and `maxUnavailable` match actual capacity, SLOs, and startup speeds.
- Rollout progress can be monitored, halted on failure, and reverted to the previous template.

**Disqualify when**

- Two versions cannot concurrently access schemas, APIs, events, locks, or exclusive resources during rollout.
- Zero capacity exists for new Pods and reducing serving endpoints is unacceptable.
- Workload runs only a single instance, cannot run an extra instance, and forbids any service gap.
- Readiness is unreliable or business errors cannot be detected after Pods become Ready.

Rolling Update suits many stateless Deployments. However, Pod-level rollouts do not strictly cap the share of requests hitting the new version. If a hard rule states "no more than 2% of requests in the first 10 minutes," use another routing or cohort mechanism.

### 3.3. Blue-Green

**Assumptions to confirm**

- Blue and green environments can run simultaneously with enough capacity for required load.
- Green can be tested prior to receiving live traffic.
- A clear, observable route-switching mechanism exists and can revert to blue.
- Blue stays alive long enough; data, sessions, caches, and connections do not make reverting unsafe.
- Both environments match on configs, secrets, permissions, and dependencies per release goals.

**Disqualify when**

- Quotas or budgets cannot sustain two required application stacks.
- An exclusive resource allows only one active version and ownership cannot transfer safely.
- Route switching cannot be executed or verified within target time.
- The new version creates data blue cannot read or process while fast rollback is mandatory.

Blue-Green lets you validate green pre-cutover and provides a relatively fast revert path if blue stays healthy. Still, cutting over all traffic exposes all users at once. Gradual shifting requires adding weighted routing or picking Canary.

### 3.4. Canary

**Assumptions to confirm**

- Traffic can be routed by request weight, user group, header, cookie, or cohort.
- Reliable metrics distinguish stable from canary, covering technical errors and business outcomes.
- Traffic volume or observation duration suffices for evaluation; rules exist for low sample sizes.
- Capacity exists for canary, with caps preventing overload on shared databases, queues, or dependencies.
- Release staff monitor each gate and hold authority to halt ramps and drop canary to 0.

**Disqualify when**

- Platform cannot split traffic or identify which requests hit canary.
- Metrics cannot separate versions, or key product failure signals are missing.
- Traffic is too low to detect errors in the allotted window and no synthetic tests/cohorts compensate.
- Canary can inflict irreversible side effects on shared data or systems before errors are caught.
- Neither humans nor automation evaluate and halt rollout across traffic ramp steps.

Canary reduces initial request exposure when these assumptions hold. It does not automatically isolate databases, queues, caches, or side effects; assess those blast radii separately.

## 4. Filtering and Ranking Workflow

Apply this sequence to avoid picking a high-scoring option that breaks a mandatory constraint.

1. **Document non-negotiable requirements.** Lock max downtime, minimum endpoints, capacity ceiling, traffic exposure limits, data compatibility, and RTO/RPO.
2. **Document system assumptions.** Confirm workload type, replica counts, routing mechanics, readiness, in-memory state, schemas/APIs/events, and shared dependencies.
3. **Eliminate options violating hard constraints.** Record which constraint failed and the evidence. Stop scoring eliminated options.
4. **Score remaining valid options.** Apply a uniform scale and weights across all; record the justification for every score.
5. **Validate the top option.** Rehearse traffic shifts, health checks, release observability, rollback, and incompatible-data scenarios.
6. **Lock fallback and switch conditions.** Example: if the gateway lacks weighted routing, Canary is disqualified; Rolling Update may work if preserving availability and Pod-based distribution are acceptable.

### 4.1. Scoring Matrix Template

Score only options that pass all hard constraints. Use a **1–5** scale, where 1 means very poor fit and 5 means strong fit for release goals. Weights below are starting examples; teams should tune them to their systems.

| Preference Criterion | Example Weight | Score 1 | Score 3 | Score 5 |
|---|---:|---|---|---|
| Downtime compliance | 30% | Misses target | Meets under tight operational control | Reliably meets with test evidence |
| Capacity fit | 20% | Exceeds quota/capacity | Needs tuning or load shedding | Fits inside verified headroom |
| Exposure containment | 20% | Hard to bound | Partially bounded | Controlled per required requests/cohort |
| Rollback capability | 20% | Slow or unrehearsed | Runbook exists with dependencies | Rehearsed, meets RTO, data stays safe |
| Operational simplicity | 10% | Exceeds on-call capability | Needs specialists or extra steps | Current team operates proficiently |

Weighted score formula:

```text
Option score = Σ (criterion weight × fit score) / Σ weights
```

If using percentage weights, divide the sum by 100 to normalize back to a 1–5 scale. Total scores compare valid options; they do not replace risk approvals or technical evidence.

### 4.2. Filtering Illustration

A checkout API has these requirements:

- Zero planned downtime allowed.
- Maximum spare capacity is ~20% above normal load.
- New version must start at no more than 5% of requests in the initial observation phase.
- Gateway supports weighted routing; dashboards track per-version metrics and payment success rate.
- Schema is expanded so `v1` and `v2` can co-read during rollout.
- Canary can run with tested minimum replicas within the 20% capacity cap.

| Option | Filter Outcome | Reason |
|---|---|---|
| Recreate | Disqualified | Fails zero-downtime requirement |
| Rolling Update | Does not fully satisfy | Maintains availability, yet cannot guarantee capping initial new-version requests at 5% |
| Blue-Green | Disqualified under assumptions | Two full environments exceed the 20% spare capacity limit |
| Canary | Retained for evaluation | Weighted routing, per-version metrics, compatible schema, and capacity fit small canary |

Canary is the strongest fit under stated assumptions. Before go-live, the team must still verify 5% traffic does not overload the database and transaction side effects can be reconciled. If the gateway loses weighted routing or business metrics become unreliable, selection assumptions break and must be re-evaluated.

## 5. Cross-Cutting Exclusion Conditions to Check

Some issues belong to no single strategy. They can render all four options unsafe for release.

### 5.1. Cross-Version Data and Contract Compatibility

Before rollout, list changes to database schemas, APIs, messages/events, cache keys, and configs. If old and new coexist, both must handle data or messages produced during that window.

For schemas, consider **expand–migrate–contract**:

1. **Expand:** add new structures in a backward-compatible way; retain old fields during transition.
2. **Migrate:** deploy code understanding old and new formats; backfill in batches, verify outputs, and reconcile as needed.
3. **Contract:** remove old structures only after no versions or consumers need them and the rollback window has closed.

If `v2` stops populating a column `v1` reads, rolling back the app to `v1` can surface corrupted data. In that situation, "having a rollback command" is not recovery proof. Maintain compatibility, prepare reverse conversion, or adopt a dedicated data recovery plan.

### 5.2. Health Checks and Release Observability

Every strategy needs signals proving the new version serves properly:

- **Startup probe:** allows startup duration; prevents premature liveness/readiness failures.
- **Readiness probe:** admits Pods to serving endpoints only when ready for requests.
- **Liveness probe:** detects stuck processes needing restarts; never use it instead of business checks.
- **Per-version metrics:** split requests, 5xx, timeouts, and p95/p99 latency between stable and new versions.
- **Business metrics:** payment success rate, duplicate orders, rejected transactions, or reconciliation errors.
- **Dependency metrics:** database connections/locks, queue lag, cache errors, upstream latency, and saturation.

Predefine proceed, stop, and rollback thresholds. If sample counts are insufficient or metrics cannot isolate versions, hold the current stage and gather more evidence; never advance traffic solely because a timer elapsed.

### 5.3. Capacity and Platform Limits

Size capacity at peak load, not averages. Check:

- CPU, memory, node allocatable capacity, Pod quotas, autoscaling limits, and scheduling feasibility.
- Storage, IPs, load balancer targets, connection pools, database throughput, and queue consumers.
- Added load when both versions run concurrently or when canary takes traffic.
- Scale-up latency and whether capacity will actually be ready before rollout needs it.

If Blue-Green exceeds quotas or Rolling Update cannot create surge Pods, that option is infeasible under current settings. Adjust quotas, add capacity, temporarily scale down replicas if SLO allows, or pick another strategy; re-evaluate every change against availability constraints.

## 6. Applying on Kubernetes and Cloud Platforms

The snippets below illustrate mechanisms needed to execute a choice. They are not production-complete manifests; adjust names, images, namespaces, probes, and policies to your system.

### 6.1. Recreate and Rolling Update in Deployments

Recreate stops old Pods before creating new Pods:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: api
spec:
  replicas: 3
  strategy:
    type: Recreate
  selector:
    matchLabels:
      app: api
  template:
    metadata:
      labels:
        app: api
    spec:
      containers:
        - name: api
          image: registry.example.com/api:v2
```

Use this configuration only when downtime is acceptable. Recreate does not provide a zero-disruption transition.

Rolling Update caps added Pods and unavailable Pods:

```yaml
strategy:
  type: RollingUpdate
  rollingUpdate:
    maxSurge: 1
    maxUnavailable: 0
```

This example needs capacity for one extra Pod and aims to maintain desired available Pods. `maxUnavailable: 0` does not guarantee an error-free application; new Pods must become Ready, nodes must hold resources, and dependencies must stay healthy.

Monitoring and rolling back a Deployment:

```bash
kubectl -n prod rollout status deployment/api --timeout=5m
kubectl -n prod get deployment api
kubectl -n prod get pods -l app=api
kubectl -n prod rollout history deployment/api
kubectl -n prod rollout undo deployment/api
kubectl -n prod rollout status deployment/api --timeout=5m
```

`rollout undo` initiates a rollout back to the prior template. After the command, still verify Pods, endpoints, metrics, and data; it does not undo changes outside the Deployment.

### 6.2. Blue-Green via Service Selectors

Suppose two Deployments share `app: api` with different track labels. The Service initially selects blue:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: api
spec:
  selector:
    app: api
    track: blue
  ports:
    - port: 80
      targetPort: 8080
```

After testing green via an internal route or test endpoint, switch `track: blue` to `track: green` to cut over traffic. To revert while blue remains data-compatible, switch the selector back to `track: blue`.

A Service selector picks a matching endpoint set; it does not split traffic 95/5. Cutover duration also depends on EndpointSlice propagation, load balancers, connection draining, sessions, and DNS caching.

### 6.3. Canary via Weighted Routing

Standard Kubernetes Services do not offer request-weighted routing. Use a supporting ingress controller, API gateway, service mesh, or rollout controller. Example Istio VirtualService routing 95% of requests to stable and 5% to canary:

```yaml
apiVersion: networking.istio.io/v1
kind: VirtualService
metadata:
  name: api-rollout
spec:
  hosts:
    - api.example.com
  http:
    - route:
        - destination:
            host: api-stable
          weight: 95
        - destination:
            host: api-canary
          weight: 5
```

This configuration assumes Istio is installed and target Services exist. Weights represent distribution targets across routed requests, not an exact 5% of unique users over every short window.

Sample traffic ramp workflow: 1% → 5% → 20% → 50% → 100%. Advance each step only with sufficient samples, technical and business metrics within bounds, zero unexplained alerts, and safe capacity. To halt, set canary weight to 0, confirm stable takes traffic, then audit data or transactions processed by canary.

### 6.4. Mapping to Cloud Platforms

On cloud platforms, the same principles map to corresponding primitives:

| Goal | Common Cloud Mechanism | What to Verify |
|---|---|---|
| Recreate | Stop old tasks/instances, then start new tasks/instances | Duration without healthy backends and maintenance handling |
| Rolling Update | Rolling deployment in container service or instance group | Minimum healthy capacity, surge, health checks, and rollback |
| Blue-Green | Two target groups/backend pools or two environments, then switch listener/route | Health checks, connection draining, old-environment retention, and cutover time |
| Canary | Weighted targets, traffic splitting, progressive delivery, or cohort routing | Actual ratios, per-version metrics, stop conditions, and ability to zero out weight |

Service names and exact behaviors vary across providers. When building your matrix, name the real mechanism and configuration limits of your platform; never assume weighted routing exists merely because a load balancer is present.

## 7. Decision Template for the Release Plan

Record the decision in a concise brief usable by on-call engineers and approvers during release.

| Field | Content to Fill |
|---|---|
| Service and version | Service name, current version, and new version |
| Release scope | Feature, schema, API, event, or config changes |
| Max downtime | Allowed seconds/minutes and requirement source |
| Capacity | CPU/memory headroom, replicas, quotas, and dependencies |
| Compatibility conditions | Which data and contracts both versions run on concurrently |
| Hard constraints | Mandatory requirements and disqualified options |
| Chosen strategy | Recreate, Rolling Update, Blue-Green, or Canary |
| Assumptions | Conditions that must hold for the decision to remain valid |
| Release gates | Readiness, metrics, sample counts, observation time, and stop thresholds |
| Rollback | Decision owner, actions, target time, and post-rollback verification |
| Data | Handling generated writes, migrations, reconciliation, or compensation |
| Fallback option | Alternative deployment path if an assumption breaks |

Example decision-switch condition: "Choose Canary starting at 5% because the gateway supports weighted routing and dashboards split metrics by version. If routing weights cannot be verified or checkout business metrics go missing, halt traffic ramps; fall back to internal testing and re-evaluate Rolling Update or Blue-Green based on capacity."

## 8. Hands-On Exercise: Building and Validating the Matrix

Practice in staging or a lab environment with simulated traffic. Never inject faults that destroy real data.

1. **Describe the workload:** pick a stateless API, queue worker, or stateful service. Document replica counts, peak traffic, dependencies, and state storage.
2. **Set constraints:** document max downtime, spare capacity, initial exposure cap, RTO/RPO, and data changes.
3. **Build the matrix:** rate all four strategies; separate hard constraints from preferences.
4. **Record assumptions and exclusions:** for each option, list at least two assumptions to verify and one disqualifying condition.
5. **Select an option:** score valid options; explain why the top option fits release requirements.
6. **Dry run:** configure health checks, shift traffic or roll out using the chosen strategy; watch requests, Pods, per-version metrics, and dependencies.
7. **Rehearse rollback:** inject a controlled fault signal, halt rollout or return traffic to stable; measure actual time and verify data.
8. **Update the decision:** if an assumption proves false, update the matrix and state the fallback option.

Lab results table:

| Item | Recorded Result |
|---|---|
| Target / measured downtime | … |
| Spare capacity / peak usage | … |
| Request ratio to new version | … |
| Failed requests and latency by version | … |
| Business signals checked | … |
| Verified assumptions | … |
| Encountered exclusion conditions | … |
| Time from fault detection to rollout halt | … |
| Rollback time and stability confirmation | … |
| Remaining data impact to resolve | … |

**Completion criteria:** learners can justify the chosen option and disqualified options using measurable constraints; explicitly state assumptions on capacity, routing, health checks, and data; present release observation evidence; and prove the rollback path was tested or identify unrecoverable portions.

## 9. Pre-Finalization Checklist

- [ ] Max downtime and availability targets confirmed with service owner.
- [ ] Capacity calculated including surge, two environments, databases, queues, and relevant quotas.
- [ ] Clarified whether old and new versions must run concurrently.
- [ ] APIs, schemas, events, caches, and new writes checked for compatibility.
- [ ] Confirmed platform supports the traffic shift mechanics required by the strategy.
- [ ] Readiness, liveness, startup probes, and graceful shutdown fit the workload.
- [ ] Technical and business metrics can isolate the new release.
- [ ] Hard constraints and exclusion conditions explicitly documented.
- [ ] Valid options scored against the same criteria and weights.
- [ ] Release gates, on-call staff, runbook, and stop conditions prepared.
- [ ] Rollback rehearsed; data and side effects have dedicated handling plans.
- [ ] Assumptions and fallback option documented in the release plan.

**Decision rule:** first select options satisfying all hard constraints; only then optimize downtime, resources, exposure, and operational simplicity. A sound matrix clearly shows what assumptions a decision rests upon, what invalidates it, and what evidence authorizes advancing the release.
