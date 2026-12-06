# Simulating Rollout Failures, Collecting Evidence, and Verifying Recovery

## 1. Capstone Objectives

This capstone places learners in the on-call role when a release begins failing mid-rollout. The mission is to trigger a controlled incident in a lab environment, detect abnormal signals, halt release expansion, collect evidence, pinpoint root cause, restore a safe version, and prove the service has recovered.

The exercise focuses on investigation workflow and evidence. Learners must answer three questions:

1. **What happened?** Reconstruct a timeline from changes, deployments, traffic, health, logs, metrics, and audit events.
2. **Why did it happen?** Separate symptoms, triggers, root causes, and contributing factors; test hypotheses with evidence.
3. **Has it truly recovered?** Verify workloads, routing, SLOs, business flows, databases, and queues after rollback or remediation.

After this capstone, learners can:

- Organize a safe, tightly scoped incident simulation.
- Gather pre/post-rollout state, logs, events, metrics, traces, and audit records.
- Correlate evidence using release IDs, artifact digests, Pod UIDs, request IDs, and correlation IDs.
- Distinguish readiness failures from business failures undetected by health checks.
- Pause a rollout, decide to roll back, and verify data compatibility.
- Verify recovery across multiple layers instead of checking Pod Ready status alone.
- Write an incident report with timeline, root cause, impact, and corrective actions.

## 2. Simulated Incident Context

An Orders API service runs three replicas on Kubernetes. The team releases a new version via Rolling Update. Candidate Pods pass their readiness probe, yet the business endpoint returns errors because a simulated dependency is unavailable. A slice of requests hits the candidate and receives HTTP 503.

| Attribute | Lab Value |
| --- | --- |
| Service | orders-api |
| Namespace | rollout-lab |
| Stable release | v1.0.0 |
| Candidate release | v2.0.0 |
| Desired replicas | 3 |
| Deployment strategy | RollingUpdate |
| maxSurge | 1 |
| maxUnavailable | 0 |
| minReadySeconds | 60 seconds |
| progressDeadlineSeconds | 600 seconds |
| Fault injection | Business endpoint returns 503; readiness still returns 200 |
| Traffic | Synthetic requests inside lab namespace |
| Recovery target | Revert to v1.0.0 and confirm business endpoint returns 200 |

These values are for lab use only. Never apply lab manifests or fault injections to production. On shared clusters, create an isolated namespace and service account, restrict network policies, and send only synthetic traffic.

### 2.1. Why Simulate Business Failure While Readiness Passes?

Readiness probes typically check whether a process can accept traffic, without necessarily validating every business path or dependency. Here:

- Liveness returns 200 because the process is alive.
- Readiness returns 200 because the HTTP server is up.
- Endpoint `/orders` returns 503 because the fault flag simulates a failed dependency.

Thus, the candidate enters Service endpoints and serves live traffic even though business operations fail. This scenario demonstrates health-check limits and the value of synthetic/business verification.

## 3. Lab Architecture and Incident Flow

~~~mermaid
flowchart TD
    U[Synthetic traffic generator] --> S[orders-api Service]
    S --> P1[Stable Pod v1.0.0]
    S --> P2[Stable Pod v1.0.0]
    S --> P3[Stable Pod v1.0.0]
    S --> C[Candidate Pod v2.0.0]
    C -->|Readiness 200| E[EndpointSlice includes candidate]
    C -->|Orders request 503| M[Metrics and structured logs]
    P1 -->|Orders request 200| M
    P2 --> M
    P3 --> M
    M --> D[Incident diagnosis]
    D --> R[Rollback to v1.0.0]
    R --> V[Recovery verification]
~~~

Rolling Update sets `maxUnavailable` to 0 to keep stable Pods running before the Deployment controller counts the candidate as Available. `minReadySeconds` creates an observation window before the controller replaces more old Pods. Meanwhile, the candidate is already Ready, so the Service can route synthetic requests to it.

This lab intentionally demonstrates mixed-version traffic. Exact timing depends on Kubernetes version, controller loops, and configuration; inspect live state via Pod conditions, EndpointSlices, and Deployment status.

## 4. Safety Rules and Scope

Before starting:

- Run only in `kind`, `minikube`, or a dedicated lab namespace.
- Never point load generators at production endpoints.
- Never use real customer data or real credentials.
- Use self-built lab images or an authorized test registry.
- Keep fault flags scoped to the lab namespace and remove them afterward.
- Never delete namespaces/clusters if the environment hosts other workloads.
- Verify context and namespace before every mutating command.
- Keep the stable manifest and rollback path ready before injecting faults.

If you lack permission to create a cluster, use an assigned lab namespace in a training cluster with bounded quotas and RBAC. Always verify targets before running commands.

## 5. Preparing an Injectable Lab Application

The sample app uses a Node.js HTTP server with no real dependencies. Two environment variables control faults:

- `SIMULATE_BUSINESS_FAILURE=true`: `/orders` returns 503 while readiness still passes.
- `SIMULATE_READINESS_FAILURE=true`: readiness returns 503 to simulate a candidate kept out of normal endpoints.

~~~javascript
const http = require("node:http");
const crypto = require("node:crypto");

const version = process.env.APP_VERSION || "v1.0.0";
const businessFailure = process.env.SIMULATE_BUSINESS_FAILURE === "true";
const readinessFailure = process.env.SIMULATE_READINESS_FAILURE === "true";
let requests = 0;
let errors = 0;

const server = http.createServer((req, res) => {
  const url = new URL(req.url, "http://localhost");
  const requestId = req.headers["x-request-id"] || crypto.randomUUID();
  const path = url.pathname;
  res.setHeader("x-release-version", version);
  res.setHeader("x-request-id", requestId);

  if (path === "/health/live") {
    res.writeHead(200, { "content-type": "text/plain" });
    return res.end("live");
  }

  if (path === "/health/ready") {
    const status = readinessFailure ? 503 : 200;
    res.writeHead(status, { "content-type": "text/plain" });
    return res.end(readinessFailure ? "dependency initialization failed" : "ready");
  }

  if (path === "/version") {
    res.writeHead(200, { "content-type": "application/json" });
    return res.end(JSON.stringify({ version: version }));
  }

  if (path === "/metrics") {
    res.writeHead(200, { "content-type": "text/plain; version=0.0.4" });
    return res.end(
      "rollout_requests_total{version=\"" + version + "\"} " + requests + "\n" +
      "rollout_errors_total{version=\"" + version + "\"} " + errors + "\n"
    );
  }

  if (path === "/orders") {
    requests += 1;
    const status = businessFailure ? 503 : 200;
    if (status >= 500) errors += 1;
    console.log(JSON.stringify({
      timestamp: new Date().toISOString(),
      requestId: requestId,
      version: version,
      route: path,
      status: status,
      simulatedDependencyFailure: businessFailure
    }));
    res.writeHead(status, { "content-type": "application/json" });
    return res.end(JSON.stringify({
      ok: status === 200,
      version: version,
      requestId: requestId,
      error: businessFailure ? "simulated dependency unavailable" : null
    }));
  }

  res.writeHead(404, { "content-type": "text/plain" });
  res.end("not found");
});

server.listen(8080, "0.0.0.0");

function shutdown() {
  server.close(() => process.exit(0));
  setTimeout(() => process.exit(1), 10000).unref();
}
process.on("SIGTERM", shutdown);
process.on("SIGINT", shutdown);
~~~

Dockerfile:

~~~dockerfile
FROM node:22-alpine
WORKDIR /app
COPY server.js /app/server.js
ENV PORT=8080
EXPOSE 8080
USER node
CMD ["node", "/app/server.js"]
~~~

The app only simulates business errors; it executes no real orders, payments, or writes. In real systems, run fault injection solely via approved chaos tools with blast-radius guardrails.

## 6. Building the Image and Preparing the Cluster

Create a lab directory with `server.js` and `Dockerfile`, then build:

~~~bash
docker build -t orders-lab:1.0.0 .
~~~

With `kind`:

~~~bash
kind create cluster --name rollout-lab
kind load docker-image orders-lab:1.0.0 --name rollout-lab
kubectl config use-context kind-rollout-lab
~~~

With `minikube`:

~~~bash
minikube start
minikube image load orders-lab:1.0.0
kubectl config use-context minikube
~~~

If using a test registry, push the image and update the image reference in the manifest. Never rely on mutable tags without recording digests.

Create the namespace:

~~~bash
kubectl create namespace rollout-lab
kubectl config current-context
kubectl get namespace rollout-lab
~~~

Before proceeding, verify context matches the lab cluster. Record context, Kubernetes version, and start timestamp in the evidence record.

## 7. Deploying the Baseline Stable Release

Create `orders-api.yaml`:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api
  namespace: rollout-lab
  labels:
    app: orders-api
spec:
  replicas: 3
  revisionHistoryLimit: 5
  minReadySeconds: 60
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
        release: v1-0-0
    spec:
      terminationGracePeriodSeconds: 10
      containers:
        - name: orders-api
          image: orders-lab:1.0.0
          imagePullPolicy: IfNotPresent
          env:
            - name: APP_VERSION
              value: v1.0.0
            - name: SIMULATE_BUSINESS_FAILURE
              value: "false"
            - name: SIMULATE_READINESS_FAILURE
              value: "false"
          ports:
            - name: http
              containerPort: 8080
          startupProbe:
            httpGet:
              path: /health/live
              port: http
            periodSeconds: 2
            failureThreshold: 15
          readinessProbe:
            httpGet:
              path: /health/ready
              port: http
            periodSeconds: 2
            failureThreshold: 2
          livenessProbe:
            httpGet:
              path: /health/live
              port: http
            periodSeconds: 10
            failureThreshold: 3
          resources:
            requests:
              cpu: 50m
              memory: 64Mi
            limits:
              cpu: 250m
              memory: 128Mi
---
apiVersion: v1
kind: Service
metadata:
  name: orders-api
  namespace: rollout-lab
spec:
  selector:
    app: orders-api
  ports:
    - name: http
      port: 80
      targetPort: http
  type: ClusterIP
~~~

Apply and wait for baseline:

~~~bash
kubectl apply -f orders-api.yaml
kubectl rollout status deployment/orders-api -n rollout-lab --timeout=120s
kubectl get deployment,replicaset,pods -n rollout-lab -o wide
kubectl get service,endpointslice -n rollout-lab
~~~

Confirm 3/3 replicas Available, all Pods carry `release=v1-0-0`, and the Service has Ready endpoints. If baseline is unstable, do not inject faults.

## 8. Verifying Baseline and Saving Pre-Rollout Evidence

Capture pre-change snapshot:

~~~bash
kubectl get deployment orders-api -n rollout-lab -o yaml
kubectl get replicasets -n rollout-lab -l app=orders-api -o wide
kubectl get pods -n rollout-lab -l app=orders-api --show-labels -o wide
kubectl get endpointslice -n rollout-lab -l kubernetes.io/service-name=orders-api -o yaml
kubectl rollout history deployment/orders-api -n rollout-lab
kubectl get events -n rollout-lab --sort-by=.metadata.creationTimestamp
~~~

Send baseline requests from a test Pod:

~~~bash
kubectl run baseline-check -n rollout-lab --image=curlimages/curl:8.12.1 --restart=Never --rm -i -- sh -c 'for i in 1 2 3 4 5; do curl -sS http://orders-api/orders; done'
~~~

Baseline must show HTTP 200 and version `v1.0.0`. Save results, UTC timestamp, request IDs, and Pod/Deployment revisions. Explicitly label this as synthetic traffic.

## 9. Recording Release Metadata and Change Record

Before injecting faults, create a change record:

| Field | Value to Record |
| --- | --- |
| Incident/Exercise ID | Unique lab exercise ID |
| Change ID | Simulated change ID |
| Service/namespace | orders-api / rollout-lab |
| Stable release | v1.0.0 |
| Candidate release | v2.0.0 |
| Image digest | Lab image digest |
| Config revision | Revision with fault flag |
| Deployment revision | Deployment revision number |
| Actor | Operator executing lab commands |
| Started at | UTC timestamp |
| Rollback target | Stable Deployment revision |

In real environments, release identity must include artifact digest and config revision. Recording only tag `v2.0.0` is insufficient to reproduce the exact release.

## 10. Injecting Business Failure and Pausing Promotion

The candidate will pass readiness while `/orders` returns 503. Update the Pod template:

~~~bash
kubectl patch deployment orders-api -n rollout-lab --type=strategic -p '{"spec":{"template":{"metadata":{"labels":{"release":"v2-0-0"}},"spec":{"containers":[{"name":"orders-api","env":[{"name":"APP_VERSION","value":"v2.0.0"},{"name":"SIMULATE_BUSINESS_FAILURE","value":"true"},{"name":"SIMULATE_READINESS_FAILURE","value":"false"}]}]}}}}'
~~~

Wait for the candidate Pod to become Ready:

~~~bash
kubectl wait --for=condition=Ready pod -l app=orders-api,release=v2-0-0 -n rollout-lab --timeout=120s
~~~

As soon as the candidate is Ready, pause the rollout:

~~~bash
kubectl rollout pause deployment/orders-api -n rollout-lab
kubectl get deployment orders-api -n rollout-lab -o wide
kubectl get pods -n rollout-lab -l app=orders-api --show-labels -o wide
~~~

Pausing is containment to prevent the controller from advancing the rollout during investigation. It does not cut traffic to the Ready candidate Pod; the Service can still send requests to it. Record pause timestamp and actor.

Lab `minReadySeconds` is 60 seconds. Pause immediately after `wait` confirms the candidate is Ready to preserve the observation window before the controller marks it Available and scales down stable. If stable replicas already dropped, record that state and restore baseline before re-running.

If no candidate Pod appears or it never becomes Ready, do not proceed assuming a business incident was simulated. Collect Pod events/logs and classify it as a readiness/startup failure.

## 11. Observing Mixed-Version Traffic and Reproducing the Error

### 11.1. Confirming Candidate Presence in EndpointSlice

~~~bash
kubectl get endpointslice -n rollout-lab -l kubernetes.io/service-name=orders-api -o yaml
~~~

Match Pod IPs against the v1 and v2 Pod lists. Inspect Ready conditions for each endpoint. Do not conclude traffic can reach the candidate solely from Deployment status; verify actual endpoints.

### 11.2. Sending Synthetic Requests Through the Service

~~~bash
kubectl run traffic-generator -n rollout-lab --image=curlimages/curl:8.12.1 --restart=Never --rm -i -- sh -c 'i=0; while [ "$i" -lt 100 ]; do curl -sS -o /dev/null -w "%{http_code} " http://orders-api/orders; i=$((i+1)); sleep 0.1; done'
~~~

Save status codes and runtime. Because the Service distributes requests across multiple Pods, results mix 200 from stable and 503 from candidate. Observed ratios need not match Pod counts; connection reuse, kube-proxy, and sample count affect distribution.

### 11.3. Checking the Candidate Directly

Fetch the candidate Pod name:

~~~bash
kubectl get pods -n rollout-lab -l app=orders-api,release=v2-0-0 -o wide
~~~

Open a port-forward in one terminal:

~~~bash
kubectl port-forward -n rollout-lab pod/<candidate-pod> 18080:8080
~~~

In another terminal:

~~~bash
curl -i http://127.0.0.1:18080/health/ready
curl -i http://127.0.0.1:18080/version
curl -i http://127.0.0.1:18080/orders
curl -sS http://127.0.0.1:18080/metrics
~~~

Expected evidence: readiness 200, version `v2.0.0`, and `/orders` 503. This proves the health probe passed while the business endpoint failed.

## 12. Collecting Evidence During an Incident

Collect evidence before rolling back if doing so does not worsen impact. In production, containment takes priority; never delay rollback solely to finish a snapshot.

### 12.1. Kubernetes State and Events

~~~bash
kubectl describe deployment orders-api -n rollout-lab
kubectl get replicasets -n rollout-lab -l app=orders-api -o yaml
kubectl get pods -n rollout-lab -l app=orders-api -o yaml
kubectl describe pods -n rollout-lab -l app=orders-api
kubectl get events -n rollout-lab --sort-by=.metadata.creationTimestamp
kubectl get endpointslice -n rollout-lab -l kubernetes.io/service-name=orders-api -o yaml
~~~

Record desired/updated/ready/available replicas, revisions, Pod UIDs, restart counts, images, env/config revisions, and endpoint addresses. Watch for `FailedScheduling`, `Unhealthy`, `BackOff`, `Killing`, and `ScalingReplicaSet` events.

### 12.2. Application Logs

~~~bash
kubectl logs -n rollout-lab -l app=orders-api --all-containers=true --prefix=true --since=15m
~~~

Look for version, request ID, route, status, and `simulatedDependencyFailure`. If a Pod restarted, fetch previous logs when available:

~~~bash
kubectl logs -n rollout-lab <candidate-pod> --previous
~~~

Never put tokens, secrets, or customer payloads into the evidence bundle.

### 12.3. Metrics and Traffic

Record:

- Request counts by release.
- 5xx counts and error ratios.
- p50/p95/p99 latency.
- Readiness, restarts, and available replicas.
- Candidate/stable traffic exposure.
- Dependency timeouts, connection pool waits, or saturation if applicable.

In the lab, `/metrics` returns per-version counters. In production, query Prometheus or your monitoring system by release/version labels. Avoid relying solely on service-wide aggregates because stable traffic can mask candidate errors.

### 12.4. Audit and Deployment Evidence

Link:

- Change ID, actor, and timestamp of Pod template update.
- Deployment revision and ReplicaSet UID.
- Pause/resume/undo commands and outcomes.
- Kubernetes API audit request IDs if audit logging is enabled.
- CI/CD jobs, artifact digests, and config revisions.
- Incident ID, alert IDs, and decision records.

If the lab lacks a central audit backend, save command transcripts and outputs with timestamps, and note that as a lab environment limitation.

## 13. Building the Incident Timeline

Every entry requires a UTC timestamp, event source, actor, and evidence reference:

| UTC | Event | Source | Evidence |
| --- | --- | --- | --- |
| T0 | Baseline v1.0.0 has 3/3 Ready replicas | Deployment/Pod | Pre-change snapshot |
| T1 | Candidate v2.0.0 applied | API audit/command | Change ID, revision |
| T2 | Candidate Pod Ready | Pod conditions | Pod UID, readiness |
| T3 | Rollout paused | Deployment | Pause command, actor |
| T4 | EndpointSlice includes candidate | EndpointSlice | Endpoint address/condition |
| T5 | Synthetic requests start receiving 503 | Load generator | Request IDs, status |
| T6 | Candidate logs confirm simulated failure | Application logs | Version, route, status |
| T7 | Incident triaged and rollback decided | Incident record | Decision owner/reason |
| T8 | Rollback completed | Deployment/ReplicaSet | Revision, image, replicas |
| T9 | Synthetic/business verification passed | Test report | Request IDs, version, status |

`T0–T9` are sequence labels, not actual timestamps. Fill in real times from collected sources; never fabricate hours/minutes if logs lack them.

## 14. Testing Hypotheses and Determining Root Cause

Do not jump immediately to "the readiness probe is broken" simply because the candidate failed. Test competing hypotheses:

| Hypothesis | Supporting Evidence | Refuting or Distinguishing Evidence |
| --- | --- | --- |
| Candidate business handler failed | v2 Pod returns 503; logs show simulated failure | v1 Pods on the same Service still return 200 |
| Readiness probe too shallow | `/health/ready` returns 200 while `/orders` returns 503 | Probe is designed to check process readiness, not business dependencies |
| Service routed to an unready Pod | EndpointSlice shows candidate Ready=false yet serving | EndpointSlice `Ready=true` confirms routing honored readiness |
| Real database/dependency failed | Dependency metrics or traces show timeouts | Lab fault flag intentionally injects error; no real dependency exists |
| Controller terminated stable too early | Stable replicas dropped during rollout | Snapshot confirms `maxUnavailable=0` and stable remained full |

In the lab, the root cause is intentionally planted: the business fault flag is enabled on the candidate while the readiness endpoint does not check business dependencies. A contributing factor is that the rollout gate lacks a per-release synthetic/business check before advancing promotion.

In production, verify using live traces, metrics, logs, and actual configs. Never carry lab conclusions over as the assumed root cause of a real incident.

## 15. Containment and Rollback Decision

Containment prevents blast radius from growing:

1. Pause promotion or stop traffic-shift steps.
2. Preserve stable capacity and avoid scaling down healthy serving pools.
3. If routing supports it, drop candidate traffic to 0.
4. Capture state before making further changes.
5. Check schemas, events, and side effects before rolling back.

In the Rolling Update lab, the candidate writes no data and returns only synthetic errors. Roll back to the stable revision:

~~~bash
kubectl rollout resume deployment/orders-api -n rollout-lab
kubectl rollout undo deployment/orders-api -n rollout-lab
kubectl rollout status deployment/orders-api -n rollout-lab --timeout=180s
~~~

Resume before undoing because the Deployment rollout is paused. Undo restores the Pod template from the prior revision. Wait for the controller to finish and verify image/config, rather than trusting command exit status alone.

To target a specific revision, inspect rollout history and pass `--to-revision` after confirming it is the stable revision:

~~~bash
kubectl rollout history deployment/orders-api -n rollout-lab
kubectl rollout undo deployment/orders-api -n rollout-lab --to-revision=<stable-revision>
~~~

Never run these commands outside the lab namespace in this exercise. In production, rollback must follow approvals/runbooks and data compatibility checks.

## 16. Verifying Post-Rollback Recovery

Recovery is more than `rollout status` reporting success. Verify multiple layers:

### 16.1. Workload State

~~~bash
kubectl get deployment orders-api -n rollout-lab -o wide
kubectl get replicasets -n rollout-lab -l app=orders-api -o wide
kubectl get pods -n rollout-lab -l app=orders-api --show-labels -o wide
kubectl get endpointslice -n rollout-lab -l kubernetes.io/service-name=orders-api -o yaml
~~~

Passing conditions:

- Deployment desired/updated/available replicas equal 3.
- All Pods are Ready and stable.
- Image/config revision returned to stable.
- Zero candidate Pods remain in EndpointSlice.
- No restart loops or new warning events.

### 16.2. Application and Synthetic Checks

~~~bash
kubectl run recovery-check -n rollout-lab --image=curlimages/curl:8.12.1 --restart=Never --rm -i -- sh -c 'for i in 1 2 3 4 5 6 7 8 9 10; do curl -sS http://orders-api/orders; done'
~~~

Passing conditions: all synthetic requests return 200, response version is `v1.0.0`, and request IDs are logged. Query `/version` and `/health/ready` to confirm the live target.

### 16.3. Metrics and SLOs

Compare against baseline:

- Error ratio returned to normal bounds.
- p95/p99 returned to baseline range.
- Candidate receives zero traffic.
- No retry storms or elevated restarts.
- Service stays stable across the defined bake window.

### 16.4. Business and Data

In this stateless lab app, confirm no business data was written. For real services:

- Reconcile transactions/orders created during the incident window.
- Inspect published events, queue backlog, retries, and DLQ.
- Check idempotency and duplicate side effects.
- Verify database migrations/schemas remain compatible with stable.
- Run business smoke tests using test tenant/data and dedicated idempotency keys.

Close the incident only once services and business flows have recovered, backlogs are under control, and data integrity is confirmed.

## 17. Secondary Fault Scenario: Candidate Fails Readiness

Run this scenario after baseline has recovered. Enable readiness failure:

~~~bash
kubectl patch deployment orders-api -n rollout-lab --type=strategic -p '{"spec":{"template":{"metadata":{"labels":{"release":"v2-1-0"}},"spec":{"containers":[{"name":"orders-api","env":[{"name":"APP_VERSION","value":"v2.1.0"},{"name":"SIMULATE_BUSINESS_FAILURE","value":"false"},{"name":"SIMULATE_READINESS_FAILURE","value":"true"}]}]}}}}'
~~~

Observe Pods:

~~~bash
kubectl get pods -n rollout-lab -l app=orders-api -w
kubectl describe pods -n rollout-lab -l release=v2-1-0
kubectl get endpointslice -n rollout-lab -l kubernetes.io/service-name=orders-api -o yaml
kubectl describe deployment orders-api -n rollout-lab
~~~

Expected outcomes:

- Candidate Pod never reaches Ready.
- Service never adds the candidate to Ready endpoints.
- With `maxUnavailable=0`, stable replicas keep serving while rollout is blocked.
- Deployment reports rollout incomplete or reaches `ProgressDeadlineExceeded` if failure persists.

Contrast this with the business failure scenario: readiness failure keeps the candidate out of normal traffic; the primary scenario's business failure still received traffic because the probe returned 200.

Roll back the secondary scenario to stable before cleanup:

~~~bash
kubectl rollout undo deployment/orders-api -n rollout-lab
kubectl rollout status deployment/orders-api -n rollout-lab --timeout=180s
~~~

## 18. Distinguishing Failures and Recovery Across the Four Strategies

| Strategy | Rollout Failure Signals | Evidence to Preserve | Common Recovery |
| --- | --- | --- | --- |
| Recreate | Zero serving targets, prolonged startup/migration | Maintenance start/end, old/new Pods, migration, readiness | Recreate old release or roll forward; downtime may repeat |
| Rolling Update | Mixed-version errors, stalled rollout, lower replica availability | ReplicaSets, Pod versions, EndpointSlice, per-version metrics | Pause, keep stable replicas, roll back revision |
| Blue-Green | Post-cutover errors, Green traffic failing | Blue/Green identities, target groups/weights, data/session writes | Route back to Blue if data compatibility permits |
| Canary | Candidate errors rising per cohort/weight | Actual exposure, sample sizes, candidate/stable metrics | Set candidate weight to 0, retain stable, investigate |

Across all strategies, inspect databases, caches, sessions, events, and side effects. Switching traffic never automatically reverts written data.

## 19. Common Investigation Mistakes

| Mistake | Consequence | Right Practice |
| --- | --- | --- |
| Checking only Deployment status | Misses business bugs on Ready Pods | Combine endpoint, synthetic, and business checks |
| Checking only service-wide error rate | Stable traffic hides candidate failures | Attach release/version labels |
| Rolling back before saving minimal evidence | Loses Pods/logs/state needed for root cause | Capture quick resource state and logs while prioritizing containment |
| Leaving candidate traffic on during investigation | Blast radius keeps growing | Pause promotion and route to stable if possible |
| Confusing Pod Running with Ready | Routes to unready targets | Inspect conditions and EndpointSlices |
| Confusing Ready with business healthy | Business bugs slip through | Synthetic tests and business invariants |
| Ignoring queues and events | Backlog, retries, or duplicate side effects | Track checkpoints, retries, DLQs, and idempotency |
| Using logs lacking correlation IDs | Cannot tie requests to releases | Propagate request IDs, trace IDs, and release IDs |
| Closing incident right after rollback command | Recovery remains unverified | Run workload, routing, SLO, and business gates |
| Not recording UTC timestamps | Timeline sequence breaks | Synchronize clocks and log source timestamps |

## 20. Evidence Bundle and Incident Report Templates

Create an evidence directory per Incident ID. Suggested layout:

~~~text
INC-ROLLOUT-001/
  incident-summary.md
  timeline.csv
  change-and-approval.json
  deployment-before.yaml
  deployment-after.yaml
  replicaset-and-pod-state.txt
  endpointslice-before-after.yaml
  events.txt
  application-logs.txt
  metrics-before-after.txt
  synthetic-results.txt
  audit-references.md
  rollback-record.md
  recovery-verification.md
~~~

Timeline template:

| UTC timestamp | Event | Source | Actor | Correlation/Release ID | Evidence link |
| --- | --- | --- | --- | --- | --- |
|  |  |  |  |  |  |

Incident summary template:

~~~markdown
# Rollout incident report

## Incident overview
- Incident ID:
- Service / namespace:
- Severity:
- Start and end time (UTC):
- Customer/business impact:

## Release context
- Stable release and digest:
- Candidate release and digest:
- Deployment strategy:
- Change ID / deployment ID:

## Timeline
| UTC | Event | Evidence |
| --- | --- | --- |

## Detection and containment
- First signal:
- Pause/traffic action:
- Decision owner:

## Root cause analysis
- Symptom:
- Trigger:
- Confirmed root cause:
- Contributing factors:
- Counter-evidence considered:

## Recovery
- Rollback or fix:
- Workload and routing verification:
- SLO/synthetic verification:
- Data/queue reconciliation:

## Corrective actions
| Action | Owner | Due date | Verification | Status |
| --- | --- | --- | --- | --- |
~~~

Evidence references must point to raw logs/metrics/audits in an access-controlled system. Never copy secrets or sensitive payloads into reports.

## 21. Root Cause and Corrective Actions

Root causes must describe a verifiable mechanism. For the primary scenario:

- **Symptom:** a slice of Orders requests received HTTP 503.
- **Trigger:** candidate v2.0.0 entered Service endpoints.
- **Root cause in lab:** the business failure flag was enabled on the candidate while the readiness endpoint did not verify business dependencies.
- **Contributing factor:** the promotion gate lacked per-release synthetic/business verification before advancing.
- **Detection gap:** relying solely on Pod Ready or aggregate service health delays catching candidate-specific failures.

Action items require owners, deadlines, and verification methods:

| Finding | Corrective Action | Verification Method |
| --- | --- | --- |
| Shallow readiness | Keep readiness focused on traffic readiness; add separate synthetic dependency/business checks | Candidate business failure puts promotion gate on HOLD |
| Metrics lack release distinction | Add release/version labels to error, latency, and request metrics | Dashboard isolates candidate errors |
| Missing pause/rollback drills | Rehearse pause, evidence capture, and rollback per runbook | Drill finishes within target RTO |
| Recovery checked only Pod Ready | Add business smoke and data reconciliation gates | Incident closes only when all recovery gates PASS |
| Unstandardized timelines | Standardize event timestamps, sources, actors, and correlation IDs | Report sequence reconstructs cleanly from raw evidence |

Never write vague actions like "be more careful" or "monitor more." Every action must improve a guardrail, observability signal, or recovery procedure with a concrete verification test.

## 22. Measuring Time to Detect, Contain, and Recover

Record these milestones:

- `T_first_bad`: first request or signal showing error evidence.
- `T_detected`: alert fires or operator detects issue.
- `T_ack`: incident acknowledged with an assigned owner.
- `T_contained`: promotion/candidate traffic expansion halted.
- `T_rollback_start`: rollback begins.
- `T_recovered`: business verification passes.
- `T_closed`: incident closed after checking data/retries/backlog.

Calculate:

~~~text
Time to Detect = T_detected - T_first_bad
Time to Acknowledge = T_ack - T_detected
Time to Contain = T_contained - T_first_bad
Rollback Duration = T_recovered - T_rollback_start
Time to Recover = T_recovered - T_first_bad
Incident Duration = T_closed - T_first_bad
~~~

Never treat Pod Ready as `T_recovered`. Recovery counts from when service, routing, synthetic/business checks, and related data meet agreed criteria.

## 23. Lab Cleanup and Environment Restoration

After saving evidence:

1. Confirm Deployment runs stable `v1.0.0`.
2. Remove fault environment variables by confirming the stable template rolled back.
3. Delete remaining traffic generator/test Pods.
4. Terminate port-forward processes.
5. Confirm the namespace contains only required lab resources.
6. If the cluster was created solely for this exercise with no other workloads, delete it per lab procedure.
7. Retain the evidence bundle per course retention policy.

Never delete namespaces before exporting required evidence. Never delete shared clusters or clusters running workloads outside the exercise.

## 24. Phased Exercise and Rubric

### Phase A – Baseline and Preparation

1. Create lab cluster/namespace.
2. Build image and deploy stable release.
3. Confirm 3/3 Ready replicas.
4. Run baseline synthetic requests.
5. Save release metadata, resource snapshots, and metrics.

**Deliverable:** baseline evidence bundle.

### Phase B – Fault Injection

1. Change `APP_VERSION` to `v2.0.0` and enable the business failure flag.
2. Wait for candidate Ready.
3. Pause rollout before the controller scales down stable.
4. Inspect EndpointSlice and mixed-version traffic.
5. Send synthetic requests and reproduce 503s.

**Deliverable:** fault injection record, candidate logs, and request results.

### Phase C – Incident Diagnosis

1. Record incident ID and timeline.
2. Collect Deployment, ReplicaSets, Pods, EndpointSlice, and events.
3. Collect logs, metrics, audit references, and request IDs.
4. Write at least three hypotheses.
5. Use evidence to confirm/refute each hypothesis.

**Deliverable:** evidence bundle and root cause statement.

### Phase D – Containment and Recovery

1. Confirm rollout is paused.
2. Check data/queue side effects.
3. Resume and undo to stable revision.
4. Wait for Deployment completion.
5. Run workload, routing, synthetic, and business checks.
6. Confirm candidate receives zero traffic.

**Deliverable:** rollback record and recovery verification.

### Phase E – Reporting and Prevention

1. Finalize the UTC timeline.
2. Compute Time to Detect, Time to Contain, and Time to Recover.
3. Write a blameless post-incident summary.
4. Create corrective actions with owners, due dates, and verification.
5. Propose improvements to readiness, canary gates, metrics, or rollback runbooks.

**Deliverable:** incident report and action register.

### Evaluation Rubric

| Criterion | Points |
| --- | ---: |
| Lab isolation and baseline evidence | 10 |
| Controlled, reproducible fault injection | 10 |
| Collection of workload, routing, logs, metrics, and audit evidence | 20 |
| Timeline with UTC, sources, actors, and correlation | 10 |
| Evidence-backed hypothesis/root cause analysis | 15 |
| Proper rollback sequence and data safety verification | 10 |
| Recovery verification across workload, routing, SLO, and business | 15 |
| Incident report and corrective actions with owners/verification | 10 |
| **Total** | **100** |

**Failing conditions:** running fault injection outside the lab; lacking a stable rollback target; deleting evidence before collection; expanding a failing candidate without justification; or declaring recovery based solely on Pod Running/Ready.

## 25. End-of-Capstone Checklist

### Before Fault Injection

- [ ] Correct lab cluster/context and namespace.
- [ ] Zero production traffic.
- [ ] Stable release has 3/3 Ready replicas.
- [ ] Baseline synthetic results and resource snapshots captured.
- [ ] Release ID, image digest, config revision, and rollback target recorded.

### During Rollout Failure

- [ ] Candidate release clearly identified.
- [ ] Readiness and business endpoints inspected separately.
- [ ] Rollout paused or candidate traffic blocked.
- [ ] EndpointSlice and mixed-version traffic recorded.
- [ ] Logs, metrics, events, audits, and request IDs collected.
- [ ] Timeline uses UTC with sources and actors.

### During Rollback and Recovery Verification

- [ ] Database/event/queue side effects checked prior to rollback.
- [ ] Rolled back to exact stable revision/artifact.
- [ ] Deployment and ReplicaSets reach desired state.
- [ ] Candidate removed from serving endpoints.
- [ ] Synthetic/business checks pass.
- [ ] Error rate/latency return to baseline.
- [ ] Backlog/retries/DLQ and data integrity verified.

### Post-Incident

- [ ] Evidence-backed root cause and contributing factors documented.
- [ ] Incident report and evidence bundle completed.
- [ ] Time to Detect/Contain/Recover metrics calculated.
- [ ] Corrective actions have owners, due dates, and verification.
- [ ] Lab cleaned up safely.

**Remember:** a rollout is considered recovered only when the stable version receives proper traffic, business checks succeed, SLOs return within thresholds, and related data is consistent. Collect timeline-ordered evidence, test hypotheses, and document recovery verification so future incidents resolve faster and more reliably.
