# Rolling Update, Blue-Green, and Canary Deployment on Alibaba Cloud

## 1. Learning Objectives and Context

A Java/Spring Boot application that has already been built, tested, and containerized can still cause outages if a new version replaces every instance simultaneously. The new build might fail connecting to ApsaraDB RDS, consume more RAM, miss configuration, or degrade on a rare request pattern. A **deployment strategy** dictates how the new version enters service, how many users are exposed when failures arise, and how quickly operations can revert to the prior state.

Within the **CI/CD and GitOps** chapter of the `CLOUD_PROVIDERS_ALIBABA` module, this lesson uses Alibaba Cloud Container Service for Kubernetes (ACK) as the primary hands-on environment; the concepts also apply in principle to ECS/Auto Scaling, container services, and managed application platforms with equivalent rollout features. It also connects with Container Registry (ACR), Application Load Balancer (ALB), Alibaba Cloud ARMS/CloudMonitor, Simple Log Service (SLS), RAM, VPC, and operational costs.

After this lesson, learners will be able to:

1. Distinguish **rolling update**, **blue-green deployment**, and **canary deployment** by traffic distribution, resource needs, rollback speed, and risk.
2. Configure Kubernetes Deployment `RollingUpdate` and explain `maxSurge`, `maxUnavailable`, and readiness/liveness/startup probes.
3. Design blue-green deployments using two replica groups and controlled traffic cutover at the Kubernetes Service/ALB layer.
4. Execute measured, step-by-step canary releases, distinguish **Pod ratio** from **HTTP traffic ratio**, and know when a traffic router or progressive delivery controller is required.
5. Combine GitOps with image versions, policies, approvals, SLO monitoring, and rollbacks that do not leave lasting drift.
6. Design functional, performance, data, and safety checks before expanding rollouts.

**Running scenario:** the Spring Boot `order-api` service currently runs `v1` on ACK, receiving traffic via a properly configured Kubernetes Service and ALB/Ingress. The team wants to deploy `v2` under illustrative SLOs: HTTP 5xx rate below 1%, p95 latency under 400 ms, and zero dropped valid requests during transition. These are exercise targets, not Alibaba Cloud default SLOs.

## 2. How Does Deployment Strategy Differ from CI, CD, and GitOps?

**CI (Continuous Integration)** tests and builds artifacts after source changes. **CD (Continuous Delivery/Deployment)** delivers approved artifacts to runtime environments through a controlled process. **GitOps** treats declarative configuration in Git as desired state; controllers like Argo CD or Flux watch Git and reconcile clusters.

**Deployment strategy** answers: *how are traffic and compute shifted from the old version to the new version?* It can be implemented via Kubernetes manifests, progressive delivery controllers, ingress/mesh traffic management, or built-in rollout features of managed platforms.

```mermaid
flowchart LR
    A[Developer commit] --> B[CI: test + build image]
    B --> C[ACR: image tag/digest]
    C --> D[Review and update Git manifests]
    D --> E[GitOps controller]
    E --> F[ACK: Deployment / Rollout]
    F --> G[Service / ALB / Ingress]
    G --> H[Users]
    F --> I[ARMS / SLS / CloudMonitor]
    I --> J[SLOs and continue / rollback decision]
    J -. version config .-> D
```

A direct `kubectl apply` pipeline can perform rolling updates without GitOps. Conversely, GitOps does not inherently provide canaries: if GitOps simply syncs a standard `Deployment`, Kubernetes still executes that `Deployment`'s built-in strategy.

## 3. Comparing the Three Strategies

| Criterion | Rolling Update | Blue-Green | Canary |
| --- | --- | --- | --- |
| Deployment mechanics | Gradually replaces old Pods with new Pods | Prepares full green group alongside running blue group, then switches routing | Routes a slice of requests to new version, expanding gradually after evaluation |
| Traffic to new version | Scales with ready endpoints/Pods; not strictly fixed to request % | Typically shifts from ~0% to 100% at switch point (customizable per router) | Can target 1%, 5%, 20%, 50%, etc. when router supports weighted routing |
| Extra compute needed | Driven by `maxSurge`; may need spare Pods | Often needs nearly double application capacity during transition | Depends on baseline/replica counts and traffic split method |
| Testing window for new build | During rollout | Smoke tests can run on green before live user traffic | Observed per step under live traffic |
| Rollback | Revert Deployment to old template; recreates/swaps Pods | Point traffic back to blue while blue stays warm | Stop increasing weight, route back to stable, scale down canary |
| Key considerations | Probes, capacity, Pod termination, sequential replacement | Config sync, data compatibility, keeping old version running, routing switch | Traffic weights, sample size, per-version telemetry, automation |
| Best fit | Most routine changes, compatible stateless apps | Need fast cutover/rollback with spare capacity | High-risk changes requiring limited blast radius |

These three strategies **are not a strict quality ranking**. Blue-green enables faster rollback at higher compute cost; canary exposes bugs under real traffic yet demands accurate routing and telemetry; rolling updates are simple but cannot isolate impact to an exact user percentage.

A system can also combine them: e.g., provisioning blue-green environments and then using weighted routing to canary a slice of requests onto green. When combining strategies, document which mechanism controls replicas, which controls requests, and what serves as the configuration source of truth.

## 4. Shared Prerequisites for Safe Deployment

Before picking a strategy, ensure `v1` and `v2` can coexist throughout the rollout window—a commonly overlooked requirement.

| Prerequisite | Why Necessary? | How to Verify |
| --- | --- | --- |
| Immutable images | Prevents `latest` from pointing to different code mid-rollout | Use traceable version tags or ACR image digests |
| Accurate readiness | New Pods receive traffic only when truly ready | Probe an endpoint reflecting actual request-serving capability |
| Accurate startup/liveness | Avoids killing slow-starting Pods or leaving wedged Pods alive | Test slow startups, deadlocks, and unserviceable states |
| Graceful shutdown | Avoids dropping in-flight requests when Pods terminate | `terminationGracePeriodSeconds`, `preStop` if needed, server shutdown |
| Spare capacity | New Pods need CPU/RAM, IPs, and quotas; nodes must not saturate | Check requests/limits, autoscaling, zones, HPA |
| Schema & API compatibility | `v1` and `v2` concurrently read/write RDS/queues/caches during rollout | Expand-migrate-contract, integration tests |
| Per-revision telemetry | Distinguishes whether errors come from new or old version | Metrics/logs/traces tagged with stable `service.version` or revision |
| Controlled rollback | Restores old config and traffic without data loss | Rehearse upfront in staging |

### 4.1. Readiness, Startup, and Graceful Shutdown

Spring Boot Actuator can expose probe endpoints like `/actuator/health/liveness` and `/actuator/health/readiness` when configured for your Spring Boot version. Illustrative container configuration:

```yaml
spec:
  terminationGracePeriodSeconds: 45
  containers:
    - name: order-api
      image: registry.example.invalid/team/order-api:v2
      ports:
        - name: http
          containerPort: 8080
      startupProbe:
        httpGet:
          path: /actuator/health/liveness
          port: http
        failureThreshold: 30
        periodSeconds: 5
      readinessProbe:
        httpGet:
          path: /actuator/health/readiness
          port: http
        periodSeconds: 5
        timeoutSeconds: 2
        failureThreshold: 3
      livenessProbe:
        httpGet:
          path: /actuator/health/liveness
          port: http
        periodSeconds: 10
        timeoutSeconds: 2
        failureThreshold: 3
```

This is a **PodSpec snippet**, not a full Deployment manifest. Actuator endpoints and management ports must match application settings. Never include every database/cache check inside liveness: brief dependency hiccups could trigger cluster-wide Pod restarts and worsen outages. Readiness should reflect whether the Pod can serve traffic per its service contract.

Kubernetes marks a Pod unready when readiness fails; the endpoint controller and ingress/load balancer layers take time to propagate changes. Thus, route-update lag always exists and open connections may linger on terminating Pods. Applications should support graceful shutdown, stop accepting new requests cleanly with ingress, and finish in-flight requests within the grace period.

### 4.2. Capacity Headroom During Rollouts

Suppose a Deployment has **4 replicas**, each requesting 500m CPU and 768 MiB RAM. With `maxSurge: 1`, **5 Pods** may coexist temporarily. The cluster needs capacity for that fifth Pod; if unschedulable, the rollout stalls in Pending. With HPA, live replica counts fluctuate, so size capacity for HPA peak plus rollout surge.

PodDisruptionBudget (PDB) protects apps against **voluntary disruptions** like node drains; PDB does not replace `maxUnavailable` in Deployment rolling update mechanics. Coordinate these limits rather than assuming PDB blocks replica drops during a Deployment's own rollout.

## 5. Rolling Update in Kubernetes Deployments

**Rolling update** is the default strategy for many Kubernetes Deployments. The controller creates a new ReplicaSet for the updated template, scaling new Pods up and old Pods down according to `maxSurge` and `maxUnavailable`.

- **`maxSurge`:** maximum Pods allowed above desired replicas during an update; integer or percentage (rounded up).
- **`maxUnavailable`:** maximum Pods allowed unavailable relative to desired replicas during an update; integer or percentage (rounded down).
- Both cannot be zero simultaneously; the controller needs room to either add or remove Pods to proceed.
- **`minReadySeconds`:** seconds a new Pod must remain continuously Ready before counting as available.
- **`progressDeadlineSeconds`:** wait timeout before marking rollout stalled; it is not an auto-rollback timer.

### 5.1. Deployment and Service Example

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: order-api
  namespace: commerce
spec:
  replicas: 4
  revisionHistoryLimit: 5
  minReadySeconds: 10
  progressDeadlineSeconds: 600
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  selector:
    matchLabels:
      app: order-api
  template:
    metadata:
      labels:
        app: order-api
        version: v2
    spec:
      terminationGracePeriodSeconds: 45
      containers:
        - name: order-api
          image: registry.example.invalid/team/order-api:v2
          ports:
            - name: http
              containerPort: 8080
          resources:
            requests:
              cpu: 500m
              memory: 768Mi
            limits:
              memory: 1Gi
          readinessProbe:
            httpGet:
              path: /actuator/health/readiness
              port: http
            periodSeconds: 5
            failureThreshold: 3
          livenessProbe:
            httpGet:
              path: /actuator/health/liveness
              port: http
            periodSeconds: 10
            failureThreshold: 3
---
apiVersion: v1
kind: Service
metadata:
  name: order-api
  namespace: commerce
spec:
  selector:
    app: order-api
  ports:
    - name: http
      port: 80
      targetPort: 8080
```

`registry.example.invalid` is a placeholder and must be replaced with a **real ACR registry and repository** plus built image tag/digest that ACK is authorized to pull. Namespace `commerce` must exist. Complete execution also requires environment-specific image pulls, VPC/ALB, secrets, and ingress configs.

With `replicas: 4`, `maxSurge: 1`, `maxUnavailable: 0`, the goal is maintaining **at least 4 available Pods** while adding at most 1 Pod above desired replicas. That is a controller target, not an absolute zero-dropped-request guarantee: node failures, bad probes, overload, or old-version bugs can still cause outages.

### 5.2. Practical Rollout Steps

```bash
# Apply in an authorized lab namespace when not using GitOps reconciliation.
kubectl -n commerce apply -f order-api.yaml
kubectl -n commerce rollout status deployment/order-api --timeout=10m
kubectl -n commerce get deployment,replicaset,pod -l app=order-api
kubectl -n commerce describe deployment order-api
kubectl -n commerce rollout history deployment/order-api
```

Changing image `v1` to `v2` in `.spec.template` creates a new revision/ReplicaSet. If new Pods fail readiness, `maxUnavailable: 0` keeps old Pods serving, yet the rollout stalls. Once `progressDeadlineSeconds` elapses, the Deployment records `ProgressDeadlineExceeded`; Kubernetes does not automatically revert to the old image.

In non-GitOps workflows, manual rollback uses:

```bash
kubectl -n commerce rollout undo deployment/order-api
kubectl -n commerce rollout status deployment/order-api --timeout=10m
```

**If using GitOps:** after `kubectl rollout undo`, the controller may detect drift and re-sync back to `v2` still defined in Git. The durable rollback workflow is **reverting or updating the manifest/image commit in Git**, reviewing, and letting the GitOps controller apply it. Use `rollout undo` only as temporary emergency mitigation under a runbook that subsequently updates the desired-state source.

### 5.3. When Do Rolling Updates Fail?

| Symptom | Potential Cause | What to Check |
| --- | --- | --- |
| New Pod `ImagePullBackOff` | Wrong ACR registry/credentials/tag | Image digest, imagePullSecret, RAM, network |
| New Pod `Pending` | Insufficient CPU/RAM, IPs, zone, or quota | Node capacity, requests, autoscaler, taints |
| Pod `Running` yet `0/1 Ready` | Failing readiness or app still initializing | Health endpoint, logs, dependencies |
| Deployment `ProgressDeadlineExceeded` | Rollout made no progress within deadline | Events, unavailable replicas, readiness, resource quotas |
| 5xx rises as old Pods stop | Misconfigured graceful shutdown/keep-alive/draining | SIGTERM, preStop if used, LB health, logs |
| Database errors right after deploy | Incompatible schema/config/credentials | Migrations, secrets, RDS connection pool, SQL errors |

## 6. Blue-Green Deployment

**Blue-green** maintains two parallel environments or workload groups:

- **Blue:** version currently serving production traffic, e.g., `v1`.
- **Green:** new version `v2` provisioned independently and testable before user exposure.
- **Cutover:** switch routes or selectors so users reach green.
- **Rollback:** switch traffic back to blue if blue remains warm and data stays compatible.

```mermaid
flowchart TB
    U[Client] --> L[ALB / Kubernetes Service]
    L -->|Before cutover| B[Blue: order-api v1]
    L -. Switch after approval .-> G[Green: order-api v2]
    T[Testers / internal] -->|Preview path / service| G
    B --> DB[(Shared RDS)]
    G --> DB
```

Blue-green typically needs extra capacity so green becomes ready prior to switching—e.g., 4 blue Pods and 4 green Pods coexisting temporarily. Changing a Service selector does not switch **every existing connection instantaneously**: kube-proxy/endpoint propagation, ALB updates, and HTTP keep-alives create an overlap window. WebSockets or long-running requests need dedicated drain policies.

### 6.1. Switching a Kubernetes Service from Blue to Green

Assume two separate Deployments with labels:

```yaml
# Blue Deployment has Pod labels: app=order-api, slot=blue
# Green Deployment has Pod labels: app=order-api, slot=green
apiVersion: v1
kind: Service
metadata:
  name: order-api
  namespace: commerce
spec:
  selector:
    app: order-api
    slot: blue
  ports:
    - port: 80
      targetPort: 8080
```

Once green passes verification and health/metrics checks, update the Service manifest in Git to `slot: green`. GitOps syncs the change, and the Service selects `slot: green` endpoints.

**Important note:** this example illustrates **Service selectors** only and assumes both Deployments exist. Never manually mutate Pod labels to perform blue-green; Deployment selector labels are generally immutable. Keeping the same Service name avoids changing client URLs, but verify ALB/Ingress and DNS point to the right Service before cutover.

Creating a separate **preview Service** targeting green lets teams test without exposing live users to green:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: order-api-preview
  namespace: commerce
spec:
  selector:
    app: order-api
    slot: green
  ports:
    - port: 80
      targetPort: 8080
```

The preview Service should be reachable only from authorized testing networks/identities. If exposed via Ingress/ALB, enforce authentication, IP restrictions, and prevent preview endpoints from leaking production data.

### 6.2. Blue-Green Runbook

1. Build and scan image `v2`; push to ACR with verifiable tags/digests.
2. Create the green Deployment with compatible config, distinct `slot` label, and required replicas/capacity.
3. Wait for green Ready; run smoke/integration tests via preview Service checking RDS, caches, OSS, SLS, and secrets.
4. Run controlled load tests; compare p95, 5xx, CPU/memory, and dependency latency against blue.
5. Upon change approval, update the selector/traffic route in Git; monitor sync and post-cutover metrics.
6. Keep blue running for a defined **rollback window**; never tear down blue immediately after switching if fast rollback is required.
7. If green fails, revert traffic config back to blue; confirm requests return to blue and data remains compatible.
8. After sufficient stability, scale down/remove blue via a reviewed Git change and update cost records.

**Rollback limitation:** if green wrote data under a new schema or caused irreversible side effects, switching traffic back to blue may not restore functionality. Design backward-compatible database migrations and event handling rules while both versions coexist.

## 7. Canary Deployment and Progressive Delivery

**Canary deployment** routes **a small fraction of traffic** to the new version and scales up incrementally if metrics pass criteria. Illustrative canary schedule:

| Stage | Target v2 Request Share | Observation Window | Expansion Criteria |
| --- | ---: | --- | --- |
| Smoke | 0%, preview only | Until tests PASS | Health, API contract, DB/queues |
| Canary 1 | 5% | 10–15 minutes | 5xx/p95 within guardrails |
| Canary 2 | 20% | 15 minutes | No v2 error spike, dependencies healthy |
| Canary 3 | 50% | 20 minutes | Sufficient sample size, resources healthy |
| Promote | 100% | Per monitoring window | All SLOs met, rollback path intact |

Percentages and durations are **policy examples**, not fixed rules. For low-traffic APIs, 5% over 10 minutes might yield only a handful of requests—too few to draw conclusions. Depending on risk, canaries must observe minimum request counts, transactions, and categorized errors before advancing.

### 7.1. Distinguishing Pod Ratio from Request Ratio

If 9 `v1` Pods and 1 `v2` Pod sit behind one Kubernetes Service, **you cannot guarantee exactly 10% of HTTP requests** hit `v2`. Real splits vary due to connection reuse, session affinity, ALB/Ingress routing, connection counts, Pod performance differences, and endpoint update delays.

For tighter weighted traffic control, use a component supporting weighted routing such as:

- ALB/Ingress supporting per-version/controller traffic splitting rules;
- service meshes supporting weighted routing;
- progressive delivery controllers like **Argo Rollouts** paired with a supported traffic provider integrated in your environment;
- native traffic-shifting features offered by managed deployment services where available in your product/region.

Feature names and support levels vary by ACK/Ingress/Argo Rollouts version. **Never assume installing Argo Rollouts automatically provides weighted routing on every ALB Ingress**; verify the integration and traffic-config permissions.

### 7.2. Step-by-Step Argo Rollouts Canary Example

Argo Rollouts is a **custom controller** using the `Rollout` CRD; install CRDs/controllers and configure permissions before using the manifest below. This example illustrates progressive canary by **replica ratio** without a traffic router attached:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: Rollout
metadata:
  name: order-api
  namespace: commerce
spec:
  replicas: 10
  revisionHistoryLimit: 3
  selector:
    matchLabels:
      app: order-api
  template:
    metadata:
      labels:
        app: order-api
    spec:
      containers:
        - name: order-api
          image: registry.example.invalid/team/order-api:v2
          ports:
            - containerPort: 8080
          readinessProbe:
            httpGet:
              path: /actuator/health/readiness
              port: 8080
            periodSeconds: 5
  strategy:
    canary:
      steps:
        - setWeight: 10
        - pause: {duration: 10m}
        - setWeight: 25
        - pause: {duration: 15m}
        - setWeight: 50
        - pause: {}
```

Never run this `Rollout` alongside another `Deployment` **managing the same Pods/labels** without redesigning selectors and owner references. This example assumes matching Services and an active Rollouts controller. In **basic canary without `trafficRouting`**, `setWeight` adjusts desired replica ratios, making actual HTTP ratios approximate. `pause: {}` waits for manual approval; promote via the Argo Rollouts CLI plugin or compatible console.

To split **real traffic** at 5%/20%/50%, configure `strategy.canary.trafficRouting` with a **verified traffic provider supported by Argo Rollouts** (such as a compatible ingress controller or service mesh). Depending on the provider, you will also need stable/canary Services, ingress objects, and provider annotations. Always consult docs for your exact controller version before production rollout.

### 7.3. Grouping Canaries by User Cohort

Random per-request canaries can bounce a single user between `v1` and `v2`. If the app relies on local sessions, inconsistent caches, or multi-step flows, consider **sticky cohort canaries** (cookies, internal headers, or tenant cohorts) if supported by the router.

Cohorts must be assigned by a trusted gateway or backend—never trust client-supplied headers that could bypass security or expose unreleased features. Do not rely on simple random splits if validating stability across multi-step user journeys.

### 7.4. Automated Analysis and Limitations

Argo Rollouts can pair `AnalysisTemplate`, metric providers, and success/failure thresholds to evaluate rollout steps automatically when configured. An inspection plan should include:

- **Canary** 5xx rate compared against stable baseline where available;
- p95/p99 latency broken down by `service.version` or revision;
- canary request volume and sample confidence;
- CPU, memory, OOM/restarts, queues, and RDS connection pools;
- relevant business KPIs like checkout success rate or order creation failures;
- checking system alarms before auto-promoting.

Guard rules must avoid division by zero on zero traffic and avoid deciding from 3 requests. If the metric backend lags, returns delayed data, or yields empty queries, **never default to success**; define an inconclusive state and manual verification path.

## 8. Measuring Rollout Effectiveness with SLOs and Observability

Do not check only whether Pods are `Ready` or `v2` images appeared. Measure real service behavior per version over the **exact time window**.

| Layer | Metrics / Events | Alibaba Cloud or Application Source |
| --- | --- | --- |
| Delivery | Image digest, rollout revision, sync state, Ready replicas | ACK/Kubernetes, GitOps controller, ACR |
| Client/gateway | RPS, HTTP 4xx/5xx, timeouts, latency, traffic split | ALB/Ingress logs/metrics, ARMS/SLS if configured |
| Java service | Request duration histograms, p95/p99, exception rate, JVM heap/GC | Spring Boot Actuator/Micrometer, ARMS |
| Dependencies | RDS query latency, connection pools, cache hit/miss, queue lag | RDS metrics, ARMS traces, CloudMonitor |
| Logs/traces | `trace_id`, `service.version`, rollout ID, business errors | SLS, ARMS/trace backend |
| Operations | Pod restarts, Pending, OOM, node pressure, autoscaling | ACK events, CloudMonitor |

If request count is `total_requests` and `server_errors` is 5xx requests in the same window:

```text
HTTP 5xx error rate = server_errors / total_requests × 100%
```

For instance, if the canary serves 1,000 requests with 20 5xx errors, the error rate is **2%**, exceeding our illustrative `< 1%` SLO; halt expansion and investigate before promoting. If the canary receives only 20 requests with zero errors, evidence is insufficient to declare safety. Compare under comparable workloads, verify counters measure **actual requests** rather than raw log lines, and watch for client retries distorting transaction counts.

**Separating baseline from canary:** a shared RDS failure raises error rates on both versions, whereas errors isolated to `v2` signal a canary regression. Monitor absolute thresholds (SLOs), relative comparisons (vs. stable), and dependency health. When using sampled traces, never compute overall error rates directly from error-biased trace samples.

## 9. Database Migrations and Async Jobs Across Multiple Versions

During rolling, blue-green, and canary releases, **v1 and v2 often run concurrently**. Database migrations must stay backward-compatible using **expand → migrate → contract**:

1. **Expand:** add new tables/columns/indexes compatibly without dropping columns `v1` still reads; execute migrations with controlled privileges.
2. **Deploy v2:** `v2` handles both old and new data on the expanded schema; `v1` keeps operating while still receiving traffic.
3. **Migrate data:** run controlled, idempotent backfills while monitoring RDS latency, locks, and IOPS.
4. **Promote and observe:** once all traffic stabilizes on `v2`, verify zero workers/jobs still read the old schema.
5. **Contract:** drop old columns/APIs in a separate change after the rollback window closes and recovery plans are in place.

Never assume `rollout undo` rolls back data. A schema migration dropping columns or transforming data one-way can prevent `v1` from reading data after an application downgrade.

**Message queues and background jobs:** when `v1`/`v2` consume messages concurrently, event schemas, idempotency keys, retries, and deduplication must remain compatible. If `v2` emits a message format `v1` cannot parse, `v1` consumers fail. Use schema evolution, isolated consumer groups, or tested transition paths. Side effects like payments, emails, or order writes must prevent duplicate execution across retries and rollbacks.

## 10. GitOps and Rollback to the Source of Truth

In GitOps, the manifest repository is the **desired state**. CI pipelines push images with immutable tags/digests to ACR, open PRs updating image references or `Rollout`/routing manifests, and the GitOps controller syncs the cluster post-review.

Illustrative release flow:

```text
Commit code → CI test/build/scan → push image to ACR
→ PR updates Git manifest (v1 → v2)
→ review approval
→ Argo CD/Flux syncs to ACK
→ rolling/blue-green/canary executes per manifest and controller
→ SLO gate / promote or rollback decision
```

To roll back:

- **Rolling:** revert image digest or template to the previously verified stable version, review, and re-sync.
- **Blue-green:** revert selector/traffic target back to blue; after triage, revert green config and clean up.
- **Canary:** halt promotion, shift weight back to stable or abort via controller, then update Git to match the desired version.

Emergency commands like `kubectl patch` or `rollout undo` help during incident response, yet must be synced back into Git. Otherwise, the GitOps controller may overwrite manual fixes and reintroduce the outage.

**Clear ownership:** a Kubernetes object must not have conflicting fields mutated continuously by three separate controllers/pipelines. For example, if Argo Rollouts manages traffic weights while GitOps sync keeps resetting ingress annotations back to old values, progressive delivery breaks; configure field ownership/`ignoreDifferences` or keep traffic policies under one controlled source of truth.

## 11. Supply Chain Security and Deployment Permissions

- **Image provenance:** attach commit SHAs, build IDs, SBOMs where available, vulnerability scans, and image digests instead of mutable tags; restrict ACR access via scoped RAM/credentials.
- **CI permissions:** build runners should not hold production deploy rights by default; deployment stages use least-privilege roles or temporary credentials.
- **GitOps:** scope controller cluster privileges to specific namespaces/resources, protect branches/environments, and audit desired-state changes.
- **Secrets:** never commit DB passwords, AccessKeys, or JWT keys into Helm values/manifests; use Secrets Manager/KMS and per-environment workload secret injection.
- **Network:** enforce auth/TLS/rate limits on blue-green previews and canary routes; connect RDS/OSS backends over private endpoints where appropriate.
- **Policies:** admission controls can block untrusted images, privileged Pods, and missing resource limits; test policies against new rollout controllers.

In ACK, changing rollout strategies may introduce new permissions (e.g., controllers writing Ingress/Service objects). Review RBAC and RAM whenever controllers integrate with cloud services; never grant cluster-admin or account-wide ALB admin just to deploy one app.

## 12. Resources and Costs Across the Three Strategies

| Cost / Risk | Rolling | Blue-Green | Canary |
| --- | --- | --- | --- |
| Temporary compute | Governed by `maxSurge` and rollout overhead | May hold two nearly full replica groups | Depends on replicas and traffic-splitting setup |
| Network/LB | Often unchanged, though draining needs checks | Needs preview and switch routes; extra rules/backends | Needs weighted router/mesh or extra controller |
| Storage/images | Multiple image versions in ACR | Two environments coexisting | Both stable and canary revisions retained |
| Observability | Rollout status metrics | Per-color telemetry and cutover | Per-version SLOs/metrics, sampling/sample size |
| Operational effort | Relatively low | Verify two environments and decommission post-window | Higher due to staged measurement/approvals |

Example with 4 `v1` Pods, each reserving 1 vCPU and 2 GiB RAM:

- Rolling with `maxSurge: 1` may temporarily require resources for **5 Pods**.
- Blue-green with 4 blue Pods and 4 green Pods may require **8 Pods** during preparation/cutover.
- Canary may require extra replicas or baseline headroom depending on controller; a 5% traffic share **does not mean** costs rise by only 5%.

These are Pod counts, not official pricing. Actual costs depend on ECS/ACK node capacity, cluster autoscaling, reserved capacity, ALB, cross-zone traffic, SLS/ARMS logs, and runtime duration. Decommission spare blue or canary capacity after the approved rollback window while retaining images and release records per policy.

## 13. Lab Exercise: Comparing the Three Strategies on ACK

**Goal:** use a lab Spring Boot `order-api` with `/api/orders/ping`, an authorized load generator, and per-revision telemetry. Create `v2` with an observable difference (e.g., response header `X-App-Version: v2`) to measure real traffic splits; never induce errors on production services.

### Part A — Preparation

1. Pick a dedicated ACK namespace, ACR repository, and test network; verify quotas and RAM/RBAC.
2. Build, scan, and push `v1` and `v2` images with immutable tags/digests.
3. Configure readiness/liveness/startup probes, graceful shutdown, and resource requests/limits.
4. Expose the test endpoint via Service/Ingress; enable SLS/ARMS/CloudMonitor or equivalent telemetry.
5. Prepare a load script measuring RPS, HTTP 5xx, p95, and distribution by `X-App-Version`.

### Part B — Rolling Update

1. Deploy `v1` with 4 replicas and verify 4 Pods Ready.
2. Update the image to `v2` with `maxSurge: 1` and `maxUnavailable: 0`.
3. Observe ReplicaSets/Pods, `rollout status`, Ready counts, errors, latency, and node capacity.
4. Test a `v2` build with perpetually failing readiness in the test environment; verify the Deployment stalls while old Pods continue serving per controller rules.
5. Restore `v1` via Git commit revert if using GitOps; record recovery duration.

### Part C — Blue-Green

1. Deploy `order-api-blue` running `v1` and `order-api-green` running `v2` with distinct `slot` labels.
2. Point the main Service to blue; point a restricted preview Service to green.
3. Smoke/load test green, then commit a Service selector switch from blue to green.
4. Record request counts hitting each version during cutover and measure endpoint/Ingress propagation lag.
5. Revert the selector back to blue; confirm rollback works and data stays compatible.

### Part D — Canary

1. Install Argo Rollouts in the lab (or use cluster-supported progressive deployment) with scoped permissions.
2. Step `setWeight 10 → 25 → 50`; measure actual request shares hitting `v2` and note if splitting occurs only by replica count.
3. If the cluster supports ALB/Ingress/mesh weighted routing, configure a dedicated test and compare request percentages against requested weights.
4. Inject a controlled error on a test subset of `v2`; verify alerts detect it and test abort/rollback.
5. Tear down lab resources and verify no Service/Ingress/ALB rules remain exposed unintentionally.

### Results Table

| Metric | Rolling | Blue-Green | Canary |
| --- | --- | --- | --- |
| Peak v1/v2 replicas | Fill measurement | Fill measurement | Fill measurement |
| Actual RPS to v2 | Fill measurement | Fill measurement | Fill measurement |
| p95 latency v1/v2 | Fill measurement | Fill measurement | Fill measurement |
| HTTP 5xx v1/v2 | Fill measurement | Fill measurement | Fill measurement |
| Rollout duration | Fill measurement | Fill measurement | Fill measurement |
| Rollback duration | Fill measurement | Fill measurement | Fill measurement |
| Standby compute | Fill measurement | Fill measurement | Fill measurement |
| Observed issues | Fill notes | Fill notes | Fill notes |

**Acceptance criteria:** the app has working probes; manifests accurately reflect each strategy; `v1/v2` routing is observed under load; regressions are caught via metrics; rollback is verified; Git and cluster states realign post-rollback; capacity and cost impacts are documented.

## 14. Common Mistakes and How to Avoid Them

1. **Confusing Pod count with user traffic share:** 1/10 canary Pods does not guarantee exactly 10% of requests.
2. **Broken readiness checks:** Pods report Ready before business APIs work or while missing secrets.
3. **Forgetting surge/green capacity:** Pods stick in Pending due to missing nodes/IPs, stalling rollouts.
4. **Missing graceful shutdown:** in-flight requests fail when controllers terminate old Pods.
5. **Assuming ProgressDeadlineExceeded auto-rolls back:** Deployments only flag stalled progress; explicit automation/action is needed.
6. **Using app rollback to undo database changes:** schemas/data may be incompatible or unrecoverable.
7. **Insufficient canary request volume:** zero errors across a few dozen requests proves nothing.
8. **Missing per-version telemetry:** unable to tell if errors come from stable or canary.
9. **Using mutable `latest` tags:** impossible to verify all Pods run the same artifact, complicating audits and rollbacks.
10. **Editing the cluster directly while GitOps syncs:** controllers may overwrite hotfixes and redeploy the broken version.
11. **Leaving green previews public without auth:** expands attack surface or leaks real data.
12. **Keeping both blue-green stacks forever:** incurs ongoing double costs without extra rollback value.
13. **Ignoring long-running requests/queues:** apps shut down mid-message or mid-WebSocket session.
14. **Unclear traffic routing ownership:** ALB annotations, GitOps, and Rollouts overwrite one another.

## 15. Self-Check Questions

1. Why do rolling updates usually need less temporary capacity than blue-green yet cannot guarantee instant rollback?
2. With `replicas: 4`, `maxSurge: 1`, `maxUnavailable: 0`, what is the maximum number of Pods that can exist mid-update?
3. When readiness fails, does `ProgressDeadlineExceeded` automatically revert the Deployment back to `v1`?
4. Why doesn't switching a Service selector from blue to green move all HTTP connections instantaneously?
5. What differs between `setWeight: 10` in Argo Rollouts without a traffic router versus ingress/mesh weighted routing?
6. A canary handles 30 requests with zero errors. Do you have enough evidence to promote to 100%? What else is needed?
7. When is a cohort-based canary needed instead of per-request random routing?
8. Why is expand-migrate-contract required when `v1`/`v2` coexist and rollbacks might occur?
9. When Argo CD auto-syncs from Git, what consequences can running `kubectl rollout undo` cause?
10. Which metrics show rising HTTP 500s are caused by `v2` rather than a shared RDS outage?
11. What roles do ACR image digests, RAM roles, and audits play in GitOps workflows?
12. When would you choose rolling, blue-green, or canary for a payment-processing service requiring rapid rollback?

## 16. References

- [Kubernetes — Deployment](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/): RollingUpdate, ReplicaSets, maxSurge, maxUnavailable, and rollout conditions.
- [Kubernetes — Configure liveness, readiness and startup probes](https://kubernetes.io/docs/tasks/configure-pod-container/configure-liveness-readiness-startup-probes/): determining Pod readiness and health.
- [Kubernetes — Pod termination](https://kubernetes.io/docs/concepts/workloads/pods/pod-lifecycle/#pod-termination): SIGTERM, graceful shutdown, and termination grace periods.
- [Argo Rollouts documentation](https://argo-rollouts.readthedocs.io/): canary steps, blue-green, traffic routing, analysis, and rollback.
- [Argo CD documentation](https://argo-cd.readthedocs.io/): GitOps reconciliation and desired-state management.
- [Alibaba Cloud ACK documentation](https://www.alibabacloud.com/help/en/ack/): deploying Kubernetes, node pools, ingress traffic, security, and observability.
- [Alibaba Cloud Container Registry](https://www.alibabacloud.com/help/en/acr/): image storage, governance, and security.
- [Alibaba Cloud ARMS documentation](https://www.alibabacloud.com/help/en/arms/): metrics, tracing, and application monitoring.
- [Alibaba Cloud Simple Log Service](https://www.alibabacloud.com/help/en/sls/): centralizing application logs and per-version investigation.

**Key takeaway:** rolling updates replace replicas gradually, blue-green provisions two parallel groups and switches routes, and canary ramps measured traffic incrementally. On Alibaba Cloud, each strategy's effectiveness depends on **readiness and graceful shutdown, ACK capacity, data compatibility, real traffic routing, per-version telemetry, and GitOps reconciliation**. Always use traceable images, reviewed changes, and rehearsed rollbacks to release applications with controlled risk and cost.
