# Executing Rolling Update Under Load and Measuring Errors Across Batch Replacements

## 1. Practice Objectives

In the **DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY** module, learners compare Recreate, Rolling Update, Blue-Green, and Canary by downtime, resources, and risk level; practice traffic shifting, health checks, release observability, data compatibility assurance, and rollback on Kubernetes or the cloud.

This capstone requires deploying a new version of `orders-api` using Rolling Update while the system remains under load. Learners must observe each Pod replacement wave, measure failed requests and latency, correlate fluctuations with old/new Pods, determine capacity impact, and decide whether to proceed, pause, or roll back.

A Kubernetes-level rollout success only proves that the Deployment controller reached the desired state. It does not prove users experienced no errors. For example, all new Pods may become Ready while the database connection pool is exhausted, request p99 rises, certain tenants fail, or open connections are dropped when old Pods terminate.

Therefore, this exercise measures three layers simultaneously:

1. **Rollout mechanics:** which Pod is created, which Pod is Ready/Available, which Pod is terminated, and the duration of each replacement wave.
2. **Service behavior:** request rate, 4xx/5xx, timeouts, p95/p99 latency, business success, and active connections.
3. **System capacity:** CPU, memory, database connections, queue lag, node capacity, and available replica count.

After this lesson, learners can:

- Prepare a pre-rollout baseline.
- Generate controlled steady load and burst load.
- Configure `maxSurge`, `maxUnavailable`, and `minReadySeconds` according to capacity.
- Execute a Rolling Update while requests remain in flight.
- Measure errors across each Pod replacement wave.
- Distinguish errors caused by startup, readiness, connection draining, dependencies, and insufficient capacity.
- Halt a rollout when guardrails are breached.
- Roll back a Deployment and verify service recovery.
- Write a report grounded in timestamps, metrics, and evidence.

## 2. Lab Scenario and Architecture

### 2.1. Sample Service

Use an HTTP service named `orders-api` with six replicas. V1 serves read requests for test order data. V2 introduces a small observable change such as a version header or response metadata; business logic and database schema remain compatible in the lab.

Do not use real customer data. The load endpoint should read synthetic data or perform an operation that creates no financial transactions or real side effects.

Components:

- Kubernetes Deployment `orders-api`.
- Internal Service distributing requests to Ready Pods.
- V1 and V2 images pinned by digest.
- Startup, readiness, and liveness probes.
- Prometheus or an equivalent metrics system.
- Per-version/per-Pod dashboard.
- k6 or an equivalent load generator.
- Test database and a simulated dependency if needed.
- Terminal to observe Pods, ReplicaSets, Events, and rollout history.

### 2.2. Flow Diagram

~~~mermaid
flowchart LR
    L["k6 load generator"] --> S["Kubernetes Service"]
    S --> P1["orders-api V1 Pod"]
    S --> P2["orders-api V1 Pod"]
    S --> P3["orders-api V1 Pod"]
    S --> P4["orders-api V1 Pod"]
    S --> P5["orders-api V1 Pod"]
    S --> P6["orders-api V1 Pod"]
    P1 --> D["Test database"]
    P2 --> D
    P3 --> D
    P4 --> D
    P5 --> D
    P6 --> D
    M["Prometheus / dashboards"] -.-> P1
    M -.-> P2
    M -.-> P3
    M -.-> P4
    M -.-> P5
    M -.-> P6
    C["Deployment controller"] --> R["RollingUpdate ReplicaSets"]
    R --> P1
    R --> P2
    R --> P3
    R --> P4
    R --> P5
    R --> P6
~~~

During rollout, the Service continues selecting Ready endpoints. A new Pod is only added to serving endpoints after its readiness probe succeeds. An old Pod is removed from traffic when terminated and EndpointSlice updates its state accordingly.

### 2.3. Lab Assumptions

- Desired replicas: 6.
- Each Pod has a pre-measured safe capacity.
- The node pool has enough resources to schedule at least one surge Pod.
- V1 and V2 read/write the same compatible schema.
- The load generator runs outside the Pods being rolled out.
- Dashboards can distinguish requests by version.
- No autoscaler or other controller alters replicas outside the defined scenario.

If HPA is active, record its configuration and observe HPA-driven replica counts. To keep the experiment easy to interpret, either temporarily fix replica count in the lab or explicitly test HPA in a separate scenario.

## 3. Safety Before Starting

Run this exercise only on test clusters and endpoints you are authorized to control. Never generate heavy load against production or out-of-scope external services.

Before running:

- Confirm the Kubernetes context and namespace are correct.
- Confirm the image registry is a test registry.
- Confirm the database contains only lab data.
- Confirm the load generator enforces a request rate limit.
- Set stop thresholds when error rate or latency exceeds limits.
- Check node quotas and capacity.
- Save the V1 manifest and V1 digest for rollback.
- Do not run destructive migrations in this exercise.
- Do not hit endpoints that create real payments, send emails, or trigger webhooks.

Context inspection commands:

~~~bash
kubectl config current-context
kubectl get nodes
kubectl get namespace
kubectl get deployment orders-api -n production
kubectl get pods -n production -l app=orders-api -o wide
~~~

If your lab namespace is not `production`, replace `production` in the commands with your assigned namespace. Do not run commands until context and namespace are verified.

## 4. Understanding Batches in Rolling Update

### 4.1. maxSurge and maxUnavailable

For desired replicas N:

- `maxSurge` is the number of Pods above N that the Deployment may create during rollout.
- `maxUnavailable` is the number of Available Pods allowed to be missing below N during rollout.
- `minReadySeconds` is how long a Pod must stay continuously Ready before the Deployment counts it as Available.

Example with N=6, maxSurge=1, maxUnavailable=0:

- The Deployment creates at most one new Pod above desired replicas.
- The new Pod must pass readiness and remain Ready for `minReadySeconds`.
- Once the new Pod is Available, the Deployment can terminate one old Pod.
- This repeats until all Pods run the new image.

In this exercise, replacing one Pod per round is treated as one batch/wave. If `maxSurge=2`, a wave may have up to two new Pods created concurrently; requests and errors in that wave must be analyzed across both Pods.

### 4.2. Batch Size Is Not Traffic Percentage

`maxSurge=1` does not mean the candidate receives 1% of traffic. It only caps how many Pods exceed desired replicas during rollout. Traffic depends on Ready endpoint count, request distribution, connection reuse, session affinity, and load balancer behavior.

### 4.3. Why Choose One Pod per Wave?

One Pod per wave provides clear visibility into:

- When the new Pod is scheduled.
- Image pull and startup duration.
- When readiness succeeds.
- When the Pod becomes Available.
- When the old Pod starts terminating.
- Errors/latency during that exact window.

In exchange, the rollout may take longer than replacing multiple Pods in parallel. For this capstone, being able to analyze each wave matters more than completion speed.

### 4.4. Native Deployment Does Not Evaluate Business Metrics

The Kubernetes Deployment controller uses readiness, availability, and rollout progress to orchestrate Pods. It does not natively understand p99 latency, payment success, or application error budgets.

`minReadySeconds` only requires a Pod to stay continuously Ready for a period; it does not replace a custom metric gate. Halting on Prometheus/business metrics requires an operator, external automation, or a progressive delivery controller with an analysis step.

## 5. Pre-Rollout Capacity Planning

### 5.1. Calculating Minimum Capacity

Assume:

- N is desired replicas.
- U is replicas allowed to be unavailable.
- C is safe throughput per Pod.
- R is peak request rate.
- H is required headroom.

Approximate available capacity:

~~~text
available_capacity = (N - U) × C
required_capacity = R / (1 - H)
~~~

Safety condition:

~~~text
available_capacity >= required_capacity
~~~

This is an approximate model. Requests vary in complexity, Pods do not always have uniform throughput, and dependencies may bottleneck before CPU.

### 5.2. Capacity Calculation Example

Assume:

- 6 Pods.
- One Pod safely handles 40 requests/second within SLO.
- Peak traffic is 180 requests/second.
- 20% headroom must be maintained.

Target capacity:

~~~text
required_capacity = 180 / (1 - 0.20) = 225 rps
~~~

If one Pod is allowed to be unavailable:

~~~text
available_capacity = (6 - 1) × 40 = 200 rps
~~~

200 rps is below the 225 rps target. Thus `maxUnavailable=0` fits this scenario better, provided the cluster can accommodate one surge Pod.

### 5.3. Surge Resources

With 6 replicas and `maxSurge=1`, the cluster needs enough CPU/memory to temporarily run at least 7 Pods. Also account for:

- Old Pods in Terminating state whose processes have not exited yet.
- Image pull and unpack.
- Init containers.
- Sidecars.
- DaemonSet overhead.
- Node allocatable after system reservations.
- Pod affinity/anti-affinity and topology spread.
- PVC attachments or network/IP quotas.

If the new Pod stays Pending due to insufficient resources, `maxUnavailable=0` keeps old Pods serving, though the rollout stalls. That is safer than deleting old Pods before new Pods are ready, yet capacity must still be resolved.

### 5.4. Database Connection Budget

If each Pod has a max pool of 20 connections:

~~~text
6 Pods × 20 = 120 connections
7 Pods × 20 = 140 connections
~~~

During surge, the database may receive additional connections. If the database only has 10 connections of headroom left, adding one Pod can exhaust the pool even when Kubernetes CPU remains low.

Reduce pool size, use a connection proxy, or tune surge to match database capacity. Never look at CPU alone to conclude the cluster has enough resources.

## 6. Deployment Configuration for V1

The following manifest illustrates six replicas, replacing one Pod per wave, keeping all replicas Available, and adding a short stability check before counting a Pod as Available.

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api
  namespace: production
spec:
  replicas: 6
  revisionHistoryLimit: 5
  minReadySeconds: 20
  progressDeadlineSeconds: 600
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  selector:
    matchLabels:
      app: orders-api
  template:
    metadata:
      labels:
        app: orders-api
        app.kubernetes.io/version: v1
    spec:
      terminationGracePeriodSeconds: 45
      serviceAccountName: orders-api
      containers:
        - name: app
          image: registry.example.com/orders-api@sha256:REPLACE_WITH_V1_DIGEST
          ports:
            - name: http
              containerPort: 8080
          startupProbe:
            httpGet:
              path: /startupz
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
            failureThreshold: 24
          readinessProbe:
            httpGet:
              path: /readyz
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
            failureThreshold: 2
          livenessProbe:
            httpGet:
              path: /livez
              port: http
            periodSeconds: 10
            timeoutSeconds: 2
            failureThreshold: 3
          lifecycle:
            preStop:
              exec:
                command: ["/bin/sh", "-c", "sleep 10"]
          resources:
            requests:
              cpu: 250m
              memory: 256Mi
            limits:
              cpu: "1"
              memory: 512Mi
~~~

Replace the placeholder digest with the actual digest built and scanned in the lab. Do not use a mutable `latest` tag for reproducible measurements.

### 6.1. Probe Semantics

- Startup probe gives the application time to initialize. While startup probe has not succeeded, liveness and readiness do not evaluate the container normally.
- Readiness probe determines whether the Pod is eligible to receive Service traffic.
- Liveness probe detects a wedged process and may trigger kubelet to restart the container.

Readiness should not merely check that the process exists. It should reflect request-serving capability per the chosen contract. However, if readiness checks a transiently failing dependency and all Pods fail readiness together, the entire service can be pulled from endpoints. Design dependency checks deliberately.

Do not put every dependency check into liveness. A slow database does not necessarily mean the process needs a restart; mass restarts can worsen an outage.

### 6.2. Graceful Termination

When an old Pod is replaced:

1. Pod is marked `Terminating`.
2. EndpointSlice and the data plane update endpoint state.
3. `preStop` hook executes.
4. Container receives the termination signal per lifecycle.
5. Application stops accepting new requests and drains in-flight requests/connections.
6. Container must exit before `terminationGracePeriodSeconds`.

For example, a 10-second `preStop` sleep is only a propagation buffer; it does not implement graceful shutdown by itself. The application must handle `SIGTERM`, stop accepting new requests, and wait for in-flight requests within the grace period.

Drain duration must align with gateway, load balancer, and client timeouts. If a request can run for 60 seconds while the grace period is only 15 seconds, long requests can still be severed.

### 6.3. PodDisruptionBudget Does Not Replace RollingUpdate Settings

A PDB primarily limits voluntary disruptions via the eviction API, such as node drains. A PDB does not replace `maxUnavailable`/`maxSurge` on the Deployment controller during a rolling update. Configure the rollout strategy to fit capacity; do not rely on a PDB to guarantee enough replicas stay up during rollout.

## 7. Service and Endpoint Routing

The Service must select Pods via a stable label, such as `app=orders-api`. Do not put `version` in the Service selector if the goal is for the Service to serve both V1 and V2 Pods during the same Rolling Update.

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: orders-api
  namespace: production
spec:
  type: ClusterIP
  selector:
    app: orders-api
  ports:
    - name: http
      port: 80
      targetPort: http
~~~

Keep the version label on Pods so metrics and logs can distinguish V1/V2. The Service selector uses only the common `app` label.

Inspect EndpointSlice to verify Ready endpoints:

~~~bash
kubectl get endpointslice -n production -l kubernetes.io/service-name=orders-api -o wide
~~~

Do not only check Pod Ready; verify that endpoints are actually published and the gateway/load balancer can connect to the Pods.

## 8. Preparing Observability and Measurement Data

### 8.1. Application Metrics

The application should expose version-distinguishable metrics:

- Total requests by service, version, and status code.
- Request duration histogram by service/version.
- In-flight requests or active connections if available.
- Business operation success/failure.
- Dependency request duration/errors.
- Database connection pool active/idle/wait.
- Graceful shutdown and request drain duration.

Metric names vary by framework. Use conceptual names as examples:

~~~text
http_server_requests_total{service,version,status}
http_server_request_duration_seconds_bucket{service,version,le}
orders_operation_total{service,version,result}
db_pool_connections{service,version,state}
~~~

Do not attach `user_id`, `order_id`, or `request_id` as metric labels because cardinality can explode. Use properly access-controlled traces/logs for per-request analysis.

### 8.2. Kubernetes Metrics

Monitor:

- Desired/updated/ready/available replicas.
- Pod Pending, ContainerCreating, Running, Terminating states.
- Restart counts.
- Probe failures.
- CPU/memory usage and throttling.
- Node allocatable/available resources.
- Pod scheduling failures.
- EndpointSlice ready/not-ready endpoints.
- Deployment rollout progress.

### 8.3. Dependency Metrics

Monitor databases and dependencies:

- Active/max connections.
- Connection acquisition wait time.
- Query p95/p99.
- Lock waits/deadlocks.
- Replication lag if applicable.
- Queue age/consumer lag.
- Downstream errors/timeouts.
- Rate limiting or throttling.

A rollout might not raise CPU yet push database connection counts over threshold. Metrics must be broad enough to catch bottlenecks.

### 8.4. Timestamps and Correlation

All timestamps in the report should use UTC or explicitly state the timezone. For each wave, record:

- Release ID.
- Image digest/version.
- Deployment revision.
- Old and new Pod names.
- Wave number.
- Timestamp when the new Pod was created.
- Startup completion.
- Readiness success.
- Available transition.
- Old Pod termination start/end.
- Request errors/latency in the same window.

## 9. Load Generator with k6

### 9.1. Choosing a Safe Endpoint

Create or select a read-only lab endpoint, such as `/api/rollout-check`. The endpoint should return status, version, and a lightweight check result without creating real orders or side effects.

If the application lacks this endpoint, use an equivalent test GET route. Do not use `/livez` as a business measurement endpoint because it does not represent user flows.

### 9.2. k6 `constant-arrival-rate` Script

The following script generates load at a fixed request rate. Replace `BASE_URL` with the lab service URL reachable from the load generator.

~~~javascript
import http from 'k6/http';
import { check } from 'k6';
import { Rate } from 'k6/metrics';

const failedRequests = new Rate('rollout_failed_requests');

export const options = {
  scenarios: {
    steady_load: {
      executor: 'constant-arrival-rate',
      rate: Number(__ENV.RATE || 50),
      timeUnit: '1s',
      duration: __ENV.DURATION || '20m',
      preAllocatedVUs: 30,
      maxVUs: 150,
    },
  },
  thresholds: {
    http_req_failed: ['rate<0.01'],
    http_req_duration: ['p(95)<300', 'p(99)<800'],
    rollout_failed_requests: ['rate<0.01'],
    dropped_iterations: ['count==0'],
  },
};

export default function () {
  const baseUrl = __ENV.BASE_URL;
  const response = http.get(baseUrl + '/api/rollout-check', {
    timeout: '3s',
    tags: { test: 'rolling-update' },
  });

  const ok = check(response, {
    'status is 200': (r) => r.status === 200,
    'version header exists': (r) => Boolean(r.headers['X-App-Version']),
  });

  failedRequests.add(!ok);
}
~~~

### 9.3. Choosing Request Rate

Do not start at maximum load. Run baseline at about 60–70% of measured safe throughput, then increase load in a separate scenario.

Example environment variables:

~~~bash
BASE_URL=http://orders-api.production.svc.cluster.local
RATE=50
DURATION=20m
~~~

On Windows PowerShell, set environment variables using PowerShell syntax or pass them via a k6 config file. Ensure the load generator runs where DNS/network reachability to the service exists.

### 9.4. Verifying the Load Generator

If k6 reports `dropped_iterations` or has to continuously scale up VUs, the load generator may be unable to sustain the desired request rate. Measurements then no longer represent the planned arrival rate.

Record:

- Configured rate.
- Actual iterations/request rate.
- Dropped iterations.
- VU usage.
- Generator CPU/network.
- Client-observed errors and durations.

Never attribute load generator failures to the service.

### 9.5. Distinguishing Error Types

In the lab, classify:

- 5xx: server errors.
- Timeout: request did not complete within deadline.
- 429: throttling/rate limit.
- Business 4xx: determine whether expected or regression.
- Connection reset/refused: may relate to Pod termination, endpoint propagation, or network.
- Dropped iteration: generator failed to send scheduled load.

Do not lump all 4xx responses into server failures if the endpoint can legitimately return 4xx. Set evaluation rules before running.

## 10. Defining SLOs and Guardrails for the Lab

Illustrative lab thresholds:

| Metric | Illustrative Guardrail | Action on Breach |
|---|---:|---|
| HTTP 5xx ratio | under 1% in a 1-minute window | Pause rollout and investigate |
| Timeout ratio | under 0.5% | Check drain/dependencies |
| p95 latency | under 300 ms | Do not proceed to next wave |
| p99 latency | under 800 ms | Inspect tail latency |
| Available replicas | not below 6 | Stop rollout, check readiness |
| Database connections | under 80% of limit | Reduce surge/pool or load |
| Restart count | no abnormal increase | Check probes and crashes |
| Queue age | within lab SLA | Check dependencies/consumers |

These are sample thresholds, not universal SLOs. Calibrate to baseline, workload, and service objectives. Maintain a hard stop for data, authorization, or business correctness failures even when overall error rate is low.

### 10.1. Error Ratio

Formula:

~~~text
error_ratio =
  failed_requests / total_requests
~~~

Per-wave error ratio:

~~~text
wave_error_ratio =
  failed_requests_during_wave / total_requests_during_wave
~~~

Delta vs. baseline:

~~~text
error_delta = wave_error_ratio - baseline_error_ratio
~~~

Compare both absolute ratio and delta. If baseline already has 0.8% errors and the wave has 0.9%, the delta is small yet the service remains close to SLO. If baseline is 0.01% and the wave is 0.5%, the delta is large even before hitting a 1% cap.

### 10.2. Measurement Windows

Pre-define windows:

- Warm-up: stabilize load generator and caches.
- Baseline: measure before rollout.
- Per-wave: record Pod replacement timestamps and measure around each wave.
- Post-rollout: measure after all new Pods become Available.
- Recovery: measure after pause/rollback if triggered.

Do not alter request rate between baseline and rollout without explicitly documenting it. If testing bursts, run them as a separate phase for fair comparison.

## 11. Sample Prometheus Queries

Metric names below are examples. Adjust labels and metric names to match your service instrumentation.

### 11.1. Service-Wide 5xx Ratio

~~~promql
sum(rate(http_server_requests_total{service="orders-api",status=~"5.."}[1m]))
/
clamp_min(sum(rate(http_server_requests_total{service="orders-api"}[1m])), 1)
~~~

### 11.2. Per-Version 5xx Ratio

~~~promql
sum by (version) (
  rate(http_server_requests_total{service="orders-api",status=~"5.."}[1m])
)
/
clamp_min(
  sum by (version) (
    rate(http_server_requests_total{service="orders-api"}[1m])
  ),
  1
)
~~~

### 11.3. Per-Version p95 Latency

~~~promql
histogram_quantile(
  0.95,
  sum by (le, version) (
    rate(http_server_request_duration_seconds_bucket{service="orders-api"}[5m])
  )
)
~~~

### 11.4. Service-Wide p99 Latency

~~~promql
histogram_quantile(
  0.99,
  sum by (le) (
    rate(http_server_request_duration_seconds_bucket{service="orders-api"}[5m])
  )
)
~~~

### 11.5. Container Restarts

~~~promql
sum by (pod) (
  increase(kube_pod_container_status_restarts_total{
    namespace="production",
    pod=~"orders-api-.*"
  }[5m])
)
~~~

### 11.6. Ready Pod Count

~~~promql
sum(
  kube_pod_status_ready{
    namespace="production",
    pod=~"orders-api-.*",
    condition="true"
  }
)
~~~

Kubernetes metrics may use different labels depending on kube-state-metrics version and scrape configuration. Verify queries return the exact Pod set of the Deployment before using them as gates.

## 12. Executing Pre-Rollout Baseline

### 12.1. Verifying V1 Stability

~~~bash
kubectl get deployment orders-api -n production
kubectl rollout status deployment/orders-api -n production
kubectl get pods -n production -l app=orders-api -L app.kubernetes.io/version
kubectl get endpointslice -n production -l kubernetes.io/service-name=orders-api
~~~

Confirm all six Pods are Ready/Available and the endpoint list contains all backends. Verify no abnormal Pod restarts.

### 12.2. Running Baseline Load

1. Start k6 at the chosen request rate.
2. Warm up for about 2 minutes.
3. Measure baseline continuously for at least 10 minutes.
4. Save error ratio, p95/p99, and throughput.
5. Save CPU/memory, DB connections, and queue lag.
6. Record k6 config and start/end times.
7. Confirm `dropped_iterations` equals 0.

If baseline already breaches guardrails, do not start the rollout. Investigate load, dependencies, or configuration first.

### 12.3. Baseline Report

| Metric | Baseline Value | Guardrail | Pass/Fail |
|---|---:|---:|---|
| Request rate |  |  |  |
| 5xx ratio |  |  |  |
| Timeout ratio |  |  |  |
| p95 latency |  |  |  |
| p99 latency |  |  |  |
| Available replicas |  | 6 |  |
| DB connections |  |  |  |
| Queue age |  |  |  |
| Dropped iterations |  | 0 |  |

## 13. Deploying V2 with Rolling Update

### 13.1. Saving Pre-Change State

~~~bash
kubectl get deployment orders-api -n production -o yaml
kubectl rollout history deployment/orders-api -n production
kubectl get rs -n production -l app=orders-api
~~~

Save the approved manifest, V1 image digest, and release ID to the release record. Do not rely solely on a mutable V1 tag.

### 13.2. Updating the Image

Apply the reviewed V2 manifest pinned by digest:

~~~bash
kubectl apply -f orders-api-v2.yaml
~~~

In production pipelines, prefer changes via GitOps or controlled deployment workflows. Direct `apply` commands are only for authorized lab environments.

### 13.3. Watching the Rollout

~~~bash
kubectl rollout status deployment/orders-api -n production --timeout=10m
kubectl get pods -n production -l app=orders-api -L app.kubernetes.io/version -w
kubectl get rs -n production -l app=orders-api -w
kubectl get events -n production --sort-by=.lastTimestamp
~~~

Correlate new Pods with the new ReplicaSet. Record timestamps for every transition. Do not only record total elapsed time from `apply` to rollout completion.

### 13.4. Identifying a Wave

With `maxSurge=1` and `maxUnavailable=0`, a typical wave:

1. Deployment creates one V2 Pod.
2. Scheduler places the Pod on a node with sufficient resources.
3. Image is pulled and container starts.
4. Startup probe succeeds.
5. Readiness probe succeeds.
6. Pod stays continuously Ready for `minReadySeconds`.
7. Deployment counts the new Pod as Available.
8. Deployment scales down one V1 Pod.
9. The V1 Pod is marked `Terminating` and drains.
10. Next wave begins.

Actual sequences may show delays from scheduling, image pulling, EndpointSlice propagation, and termination. Record observed milestones rather than assuming fixed step durations.

### 13.5. Recording Per-Wave Data

Each time a new V2 Pod becomes Available and a corresponding V1 Pod begins terminating, record:

- Wave number.
- New V2 Pod name and node.
- Replaced V1 Pod name.
- Startup duration.
- Readiness duration.
- Time to Available.
- Termination/drain duration.
- Request rate.
- 5xx/timeout ratio.
- p95/p99.
- DB connections.
- Available replicas.
- Restarts/probe failures.

## 14. Measuring Errors Across Batch Replacements

### 14.1. Timeline Table

| Wave | New Pod | Replaced Old Pod | V2 Available At | V1 Terminating At | 5xx Ratio | p95 | p99 | Decision |
|---:|---|---|---|---|---:|---:|---:|---|
| 1 |  |  |  |  |  |  |  |  |
| 2 |  |  |  |  |  |  |  |  |
| 3 |  |  |  |  |  |  |  |  |
| 4 |  |  |  |  |  |  |  |  |
| 5 |  |  |  |  |  |  |  |  |
| 6 |  |  |  |  |  |  |  |  |

With six replicas and surge of one, there will typically be about six Pod replacement waves. Variations may occur if Pods fail, the controller retries, or replica counts change.

### 14.2. Per-Wave Comparison Windows

For fair comparison, capture:

- A short window before the wave starts.
- The window from new Pod creation until old Pod drain finishes.
- A window after the wave completes.

For example, use a 1-minute window for error ratio and 5-minute window for p95/p99. Ensure each window has enough requests; under low traffic, extend measurement duration or use sample counts instead of drawing conclusions from a handful of requests.

### 14.3. Comparing Service-Wide vs. Per-Version

Service-wide metrics show overall user impact. Per-version metrics pinpoint whether V1 or V2 generates errors.

If V2 has high 5xx yet receives little traffic, the overall service error ratio may not cross thresholds yet. Conversely, if both V1 and V2 show rising latency, a shared dependency or capacity constraint may be impacted.

### 14.4. Comparing by Pod

If metrics carry a Pod label, check whether a specific new Pod has abnormal latency/errors. If errors appear on a single node, inspect node resources, network paths, image cache, or node-local dependencies.

Do not add Pod names to every metric if cardinality explodes; use logs/traces and Pod-scoped dashboards temporarily during investigation.

### 14.5. Capturing Non-HTTP Failures

A request can fail before reaching application handling:

- Connection refused.
- Connection reset.
- DNS failure.
- TLS handshake failure.
- Gateway upstream timeout.
- Client timeout.
- Load generator dropped iteration.

Correlate client, gateway, application, and Kubernetes metrics to pinpoint where failures occur.

## 15. When to Continue, Pause, or Roll Back?

### 15.1. Continue

Proceed to the next wave when:

- New Pod is Ready/Available.
- Available replicas are not below target.
- Errors/timeouts are below guardrails.
- p95/p99 are within SLO.
- Database connections still have headroom.
- No abnormal probes/restarts occur.
- No business/data integrity regressions appear.

### 15.2. Pause

Pause the rollout when:

- Error ratio rises without a clear cause.
- p99 breaches threshold in a window.
- New Pod is Ready but a dependency is overloaded.
- Database connections approach limits.
- A node lacks capacity.
- Restarts or readiness flapping occur.
- Metrics lack sufficient samples or dashboards are stale.

With a native Deployment, you can run:

~~~bash
kubectl rollout pause deployment/orders-api -n production
~~~

Pausing prevents the Deployment controller from advancing the rollout under the new configuration. In-progress Pod operations may not stop instantaneously; check Pod/ReplicaSet states and verify traffic after pausing. Do not treat pause as rollback.

Once root cause is resolved and ready to proceed:

~~~bash
kubectl rollout resume deployment/orders-api -n production
~~~

If automated per-step metric checkpoints are required, use a progressive delivery controller with an analysis step. Native Rolling Update does not automatically pause at each Pod based on Prometheus queries.

### 15.3. Rollback

Roll back on hard failures:

- Error rate exceeds threshold across consecutive windows.
- Business operations fail or corrupted data is written.
- V2 crashes/restarts continuously.
- Pods fail to reach Ready by deadline.
- Dependencies are overloaded by V2.
- Security or authorization regression occurs.
- Safe capacity cannot be maintained.

Rollback command:

~~~bash
kubectl rollout undo deployment/orders-api -n production
kubectl rollout status deployment/orders-api -n production --timeout=10m
~~~

If the Deployment is paused, understand its current state and controller behavior before running undo. After rollback, verify image digest, Pod Ready state, EndpointSlice, error rate, and business flows. Do not rely solely on command exit status.

### 15.4. Rollback Does Not Revert Data

If V2 wrote schema or data incompatible with V1, rolling back the image can break the old application. This lab uses a compatible schema to focus on rollout mechanics; real migrations require a dedicated expand-contract, backup, and forward-fix plan.

## 16. Observing Kubernetes During Rollout

### 16.1. Deployment

~~~bash
kubectl describe deployment orders-api -n production
kubectl get deployment orders-api -n production -o wide
kubectl rollout history deployment/orders-api -n production
~~~

Look for:

- Updated replicas.
- Ready/Available replicas.
- Progressing/Available conditions.
- New and old ReplicaSets.
- Warning events.
- Progress deadline exceeded.

### 16.2. Pods and Containers

~~~bash
kubectl get pods -n production -l app=orders-api -o wide
kubectl describe pod POD_NAME -n production
kubectl logs POD_NAME -n production -c app --since=10m
~~~

Replace `POD_NAME` with the actual Pod name. Check:

- Pending reason.
- ImagePullBackOff.
- Startup/readiness/liveness probes.
- OOMKilled.
- Exit code.
- Termination reason.
- Node assignment.
- Container start/finish times.

### 16.3. ReplicaSet

~~~bash
kubectl get rs -n production -l app=orders-api
kubectl describe rs REPLICASET_NAME -n production
~~~

ReplicaSets show desired/current/ready replica counts and distinguish old/new revisions. Combine image digest with Pod labels and Deployment revision to verify the version.

### 16.4. EndpointSlice

~~~bash
kubectl get endpointslice -n production -l kubernetes.io/service-name=orders-api -o yaml
~~~

Inspect endpoint addresses and ready/serving/terminating conditions if supported by the API version. A Running Pod is not necessarily a serving endpoint.

## 17. Controlled Failure Experiments

Perform only in the lab. Change only one condition at a time so root cause can be isolated.

### 17.1. Slow Startup

Increase V2 startup duration to simulate a slow-starting image.

Observe:

- New Pod takes longer to become Ready.
- Old Pods continue serving due to `maxUnavailable=0`.
- Total rollout duration increases.
- If `progressDeadlineSeconds` is exceeded, Deployment reports rollout stalled.

Never intentionally force startup past thresholds in production.

### 17.2. Readiness Failure

Configure V2 to fail readiness for a period.

Observe:

- Pod remains Running but NotReady.
- Pod is not added to Ready Service endpoints.
- Deployment does not count the Pod as Available.
- Rollout cannot continue replacing old Pods if `maxUnavailable=0` and surge budget is exhausted.

Restore the readiness endpoint and observe whether the controller resumes or requires unpausing depending on pause state.

### 17.3. Insufficient Graceful Shutdown Time

In the lab, issue requests longer than `terminationGracePeriodSeconds` to observe connection resets when old Pods terminate.

Record:

- In-flight requests.
- `preStop` duration.
- `SIGTERM` handling.
- Termination grace period.
- Client errors/timeouts.
- Load balancer deregistration delay.

Then fix graceful shutdown and rerun. Do not rely on a long `preStop` sleep as the sole solution; the application must drain requests properly.

### 17.4. Insufficient Surge Capacity

Constrain node resources so the new Pod stays Pending.

Observe:

- Deployment retains old Pods.
- Available replicas may remain sufficient.
- Rollout stalls.
- Scheduler events clearly indicate insufficient CPU/memory or constraints.

Restore node capacity or reduce resource requests only after verifying real workload needs.

### 17.5. Slow Dependency

Simulate a slow database or exhausted connection pool.

Observe:

- Handler duration increases.
- p95/p99 increase.
- Active/waiting DB connections increase.
- Concurrency rises.
- Errors/timeouts may rise in both V1 and V2.

If both versions fail together, the issue likely lies in a shared dependency or surge-induced load rather than V2 code alone.

### 17.6. V2-Only Fault

Enable a faulty V2 code path in the lab while keeping the schema compatible.

Observe per-version metrics. Pause rollout or roll back based on severity. If the V2 runtime is healthy while a new behavior is gated by a feature flag, disabling the behavior may suffice; distinguish flag rollback from Deployment rollback here.

## 18. Symptom-Based Root Cause Analysis

| Symptom | Possible Cause | Evidence to Inspect |
|---|---|---|
| New Pod Pending | Insufficient node capacity, quota, or scheduling constraint | Pod Events, node allocatable |
| ImagePullBackOff | Wrong registry, secret, or digest | Pod Events, registry access |
| Pod Running but NotReady | Startup/readiness contract unmet | Probe logs, app logs |
| Deployment stalled | Pod not Available or progress deadline exceeded | Deployment conditions, ReplicaSet |
| 5xx spikes when old Pod terminates | Improper drain/connection handling | Gateway resets, SIGTERM, in-flight requests |
| p99 rises on both V1 and V2 | Shared dependency/capacity | DB latency, connection pool, queues |
| 5xx only on V2 | Regression in new artifact/config | Per-version metrics, logs/traces |
| Restarts increase | Crash, OOM, or overly sensitive liveness probe | Container state, memory, probes |
| 429 increases | Rate limits or downstream quotas | Gateway, DB/API quotas |
| Lost requests unseen by app | Network/gateway/load generator | Client, ingress, EndpointSlice |
| Slow rollout while service is healthy | `minReadySeconds`, slow startup, or small batch | Pod transition timestamps |
| Old replicas not scaling down | New Pod not Available or rollout paused | Deployment/ReplicaSet conditions |

## 19. Comparing Multiple Rolling Update Configurations

After completing the safe baseline scenario, rerun the lab with different configurations in the test environment.

| Profile | maxSurge | maxUnavailable | Expected Impact | Risk |
|---|---:|---:|---|---|
| Conservative | 1 | 0 | One Pod at a time, keeps full Available count | Slower, requires surge capacity |
| Balanced | 2 | 1 | Multiple Pods replaced concurrently, faster | Serving capacity dips during waves |
| Fast | 3 | 1 | Faster replacement, larger surge | Higher resource and dependency pressure |
| Recreate | N/A | N/A | Stops old before new serves | Incurs downtime |

With N=6, `maxSurge=2`, and `maxUnavailable=1`, new Pods can scale up faster, yet the service may drop to 5 Available Pods during part of the rollout. Calculate capacity against peak load before choosing.

Do not compare configurations if request rate, dataset, node capacity, or dependency state changed without recording them. Each run should share the same baseline or explicitly document differences.

## 20. Capstone Results Report

The report must include:

### 20.1. Release Information

- Release ID.
- Namespace/cluster context.
- V1 and V2 image digests.
- Desired replicas.
- `maxSurge`/`maxUnavailable`.
- `minReadySeconds`/`progressDeadlineSeconds`.
- Resource requests/limits.
- Node pool capacity.
- HPA/PDB configuration if present.
- Load generator rate and duration.

### 20.2. Per-Wave Results

Complete the table from Section 14 with UTC timestamps and actual Pod names. Highlight which waves exhibited error spikes or latency regressions.

### 20.3. Baseline vs. Rollout Comparison

| Metric | Baseline | Rollout Peak | Post-Rollout | Threshold | Conclusion |
|---|---:|---:|---:|---:|---|
| Request rate |  |  |  |  |  |
| 5xx ratio |  |  |  |  |  |
| Timeout ratio |  |  |  |  |  |
| p95 latency |  |  |  |  |  |
| p99 latency |  |  |  |  |  |
| Available replicas |  |  |  |  |  |
| CPU peak |  |  |  |  |  |
| Memory peak |  |  |  |  |  |
| DB connections |  |  |  |  |  |
| Queue age |  |  |  |  |  |
| Rollout duration |  |  |  |  |  |

### 20.4. Analysis and Decisions

Answer:

- Which wave had the greatest impact?
- Which version experienced elevated errors?
- Did errors coincide with old Pod termination?
- Was the p99 rise caused by the app, DB, or gateway?
- Was surge capacity sufficient?
- Did readiness accurately reflect serving capability?
- Were any requests reset during drain?
- Which configuration best preserved SLOs?
- On a rerun, what `maxSurge`, `maxUnavailable`, or batch strategy would you adjust?
- What conditions would make the team halt the rollout?

Do not conclude "zero downtime" simply because no downtime was observed in one test. Record request count, duration, load, and measurement sensitivity.

## 21. Complete Runbook

### Pre-Rollout

1. Confirm cluster context, namespace, and release ID.
2. Confirm V1 is healthy.
3. Save V1 digest and manifest.
4. Check capacity for surge.
5. Check database connection budget.
6. Confirm API/schema/event compatibility.
7. Verify probes and graceful shutdown.
8. Define guardrails and who holds halt authority.
9. Start dashboards and load generator.
10. Measure baseline and confirm the load generator has zero dropped iterations.

### During Rollout

1. Apply V2 via the approved pipeline.
2. Monitor Deployment, ReplicaSets, Pods, and EndpointSlices.
3. Record timestamps for every wave.
4. Measure error ratio, p95/p99, and business success.
5. Watch database, queues, CPU/memory, and restarts.
6. Continue if guardrails pass.
7. Pause if anomalous signals appear.
8. Roll back if hard gates fail.
9. Retain logs/traces and Pod metadata for investigation.

### Post-Rollout

1. Verify all Pods run the V2 digest.
2. Verify full Available replica count.
3. Verify EndpointSlices and routes.
4. Continue load during the post-rollout observation window.
5. Compare baseline, rollout, and post-rollout.
6. Check business/data integrity.
7. Save the report and release evidence.
8. Retain old revision for the rollback window.
9. Close the rollback window only when compatibility and recovery policies are satisfied.

## 22. Extended Exercises

### Exercise A — Impact of Batch Size

Run three configurations with `maxSurge` 1, 2, and 3. Keep request rate, dataset, and node pool constant. Compare:

- Total rollout duration.
- Peak error ratio.
- Peak p95/p99.
- Peak DB connections.
- Peak CPU/memory.
- Pending/NotReady Pod counts.
- Drain duration.

### Exercise B — Impact of `maxUnavailable`

Run `maxUnavailable=0` and `maxUnavailable=1` in a cluster with sufficient capacity. Observe:

- Lowest Available replica count.
- Throughput per remaining Pod.
- Latency when Pod count drops.
- Rollout completion time.
- Ability to absorb peak request rate.

### Exercise C — Readiness and `minReadySeconds`

Modify readiness behavior and `minReadySeconds`. Determine:

- Does a Pod becoming Ready earlier than real serving readiness cause errors?
- How much does a longer `minReadySeconds` slow down rollout?
- Does it prevent errors appearing after 2 minutes?
- Why is an external metric gate needed?

### Exercise D — Rollback on V2-Only Regression

Inject a controlled V2-only regression. Pause and roll back. Measure:

- Time to detect.
- Time to decide.
- Time from undo until full V1 Available Pods.
- Time for error ratio to return to baseline.
- Failed request count during the recovery window.

### Exercise E — HPA and Rollout

Enable HPA in the lab environment and observe replica counts when load rises during rollout. Distinguish Deployment-rollout changes from HPA scaling changes. Verify HPA does not push capacity past the database budget.

## 23. Completion Criteria

Learners pass the capstone when they prove:

- Baseline has sufficient samples and load generator has zero dropped iterations.
- Rolling Update ran under the defined load.
- New Pods only received traffic after readiness.
- Per-wave replacement timestamps were recorded.
- 5xx, timeouts, p95/p99, and business outcomes were measured.
- Analysis was broken down by version or Pod.
- Capacity, DB connections, and dependencies were verified.
- Pod Ready is distinguished from Deployment Available.
- A pause/rollback runbook exists and at least one scenario was rehearsed.
- Post-rollout service meets guardrails within the observation window.
- A report containing data, timeline, root causes, and recommendations was produced.

Do not mark complete solely for a passing `kubectl rollout status` without load measurements or per-wave error tracking.

## 24. Final Checklist

- [ ] Correct cluster context and test namespace.
- [ ] V1 image digest and manifest saved.
- [ ] V2 image digest immutable and verified.
- [ ] Six V1 replicas healthy before rollout.
- [ ] `maxSurge`/`maxUnavailable` match capacity.
- [ ] Node pool has sufficient surge resources.
- [ ] Database connection budget accounts for surge Pods.
- [ ] Startup/readiness/liveness probes have proper semantics.
- [ ] Graceful shutdown and termination grace period verified.
- [ ] Service selector does not inadvertently exclude new/old versions.
- [ ] Load generator achieves target request rate.
- [ ] Pre-rollout baseline measured.
- [ ] Errors and latency measured per wave.
- [ ] Metrics distinguish versions/Pods.
- [ ] EndpointSlice verified.
- [ ] Continue/Pause/Rollback guardrails defined.
- [ ] At least one failure scenario tested.
- [ ] Rollback executed and verified.
- [ ] Database/schema compatibility confirmed.
- [ ] Post-rollout observation window passed.
- [ ] Report includes timestamps, metrics, and conclusions.

## 25. Self-Assessment

Learners complete this lesson when they can explain why Rolling Update can still cause errors even without intentionally stopping the whole service. Learners must prove via timelines and metrics that each Pod replacement wave did not drop capacity below threshold, new Pods only took traffic after readiness, and old Pods drained properly.

**Pitfalls to avoid:** picking `maxSurge`/`maxUnavailable` without capacity math; treating `maxSurge` as a traffic percentage; looking only at Deployment Available; putting all dependencies into liveness probes; assuming `preStop` drains requests by itself; ignoring load generator dropped iterations; lumping 4xx and 5xx together; overlooking database connection surge; and rolling back images without verifying data compatibility.

The final result is an explainable, verifiable Rolling Update release: each Pod replacement batch has timestamps, load, and error measurements; capacity is maintained within SLO; errors are classified by version and dependency; and continue, pause, or rollback decisions rest on real evidence.
