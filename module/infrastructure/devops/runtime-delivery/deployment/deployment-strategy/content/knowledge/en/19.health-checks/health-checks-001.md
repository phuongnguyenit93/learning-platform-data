# Distinguishing Startup, Readiness, Liveness, and Post-Deployment Smoke Tests

> **Chapter:** Health Checks  
> **Module:** DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY  
> **Scope:** Distinguishing application lifecycle check signals; configuring startup, readiness, and liveness probes in Kubernetes; designing post-deploy smoke tests over the real traffic path; using health check results as conditions for rollout, promotion, and rollback.

## 1. Learning Objectives

After this lesson, learners can:

1. Distinguish the purposes of startup probes, readiness probes, liveness probes, and smoke tests.
2. Choose endpoints and check conditions appropriate for each probe.
3. Calculate startup time budgets and configure reasonable period, timeout, and failure thresholds.
4. Avoid restart storms, traffic sent to unready Pods, and stalled rollouts caused by misconfigured probes.
5. Design dependency checks without letting a shared incident restart the entire workload.
6. Perform post-deploy smoke tests through Ingress/Gateway using safe test data.
7. Combine health checks with Rolling Update, Canary, Blue-Green, and rollback decisions.

## 2. Four Check Types Answer Four Different Questions

A newly deployed application can be in several states: the process is running but still warming up; the process is active but cannot yet accept requests; the process can receive traffic but has an internal error requiring a restart; or the Pod is Ready yet user traffic still fails at the Gateway, DNS, or a dependency.

You should not use a single endpoint for every purpose. Each type of check has a different operational impact.

| Mechanism | Question to Answer | Action on Failure |
|---|---|---|
| **Startup probe** | Has the application finished initializing and can normal monitoring begin? | Container is restarted if startup does not succeed within the allowed budget |
| **Readiness probe** | Can the Pod accept additional requests right now? | Pod is marked NotReady and is not selected as a normal serving endpoint |
| **Liveness probe** | Is the process still alive and able to continue operating on its own? | Container is restarted after the configured number of failed checks |
| **Smoke test** | Does the release work properly over the real access path and critical business flows? | Pipeline holds promotion, stops rollout, or requires rollback/investigation |

You can remember them with four short questions:

- Startup: **has it finished starting up?**
- Readiness: **can it accept traffic right now?**
- Liveness: **does the process need to be restarted?**
- Smoke test: **can users complete critical flows after deployment?**

Startup, readiness, and liveness are probes executed periodically on the container by kubelet. Smoke tests are typically run by a pipeline, test runner, or synthetic monitoring system after the workload is deployed. Smoke tests do not replace probes, and probes do not prove that the entire business logic works correctly.

## 3. Pod Lifecycle and How Probes Affect Traffic

A typical deployment lifecycle:

```text
Pod is created
    |
    v
Container starts running
    |
    v
Startup probe checks initialization
    |
    +---- fails beyond threshold ----> Restart container
    |
    v
Startup succeeds
    |
    +---- Readiness probe ----------> Pod Ready / NotReady
    |
    +---- Liveness probe -----------> Keep process / Restart container
    |
    v
Pod Ready and added to Service endpoints
    |
    v
Smoke test via Gateway/Ingress
    |
    +---- PASS ---------------------> Can proceed with promotion
    |
    +---- FAIL/INCONCLUSIVE --------> Hold rollout, investigate, or rollback
```

When a startup probe is configured, Kubernetes does not run liveness and readiness probes until the startup probe succeeds. This gives the application a long initialization window without being restarted prematurely by the liveness probe.

Readiness and liveness continue running in parallel after startup succeeds. Readiness failure does not automatically restart the container. Liveness failing for the configured number of consecutive checks causes kubelet to restart the container. Startup probe failing for the configured number of checks also causes the container to be restarted.

When readiness turns false, the Pod is no longer considered a Ready endpoint for a normal Service. This stops sending new requests to a Pod that is starting up or overloaded, but does not automatically resolve in-flight requests, existing connections, or traffic arriving outside that Service.

## 4. Startup Probe: Confirming Initialization Is Complete

A startup probe is meant for applications with long startup times or that must complete initialization steps before accepting traffic, for example:

- Loading configuration and secrets.
- Initializing the runtime, framework, or dependency injection container.
- Loading models, local caches, or reference data.
- Opening connection pools.
- Initializing modules/plugins.
- Checking schema versions and preparing internal resources.
- Warming up JIT or compiling templates.

The startup probe should not wait for all production data to be cached if the application can serve safely before warm-up completes. The endpoint should reflect the mandatory conditions required for the process to begin serving.

### 4.1. Startup Time Budget

When a startup probe is configured, the approximate failure budget is:

```text
startup_budget ≈ failureThreshold × periodSeconds
```

For example, `failureThreshold: 30` and `periodSeconds: 5` allows roughly 150 seconds of failed checks before kubelet restarts the container. This is an estimate; actual time also depends on initial delay, timeout, when the probe is invoked, and scheduling.

Do not set the budget tightly to the average startup time. Measure p95/p99 startup under load, cold start, slow nodes, and empty cache; then add reasonable headroom.

### 4.2. Startup Endpoint Example

A startup endpoint can return HTTP 200 once mandatory steps have completed and the application can transition to normal health checking:

```javascript
let initialized = false;

async function initializeApplication() {
  await loadRequiredConfiguration();
  await initializeRuntime();
  await connectRequiredLocalResources();
  initialized = true;
}

app.get("/health/startup", (req, res) => {
  if (!initialized) {
    return res.status(503).json({ status: "starting" });
  }

  return res.status(200).json({ status: "started" });
});
```

This is illustrative pseudocode. `initialized` must be updated after mandatory steps complete and with initialization error handling. Do not return 200 as soon as the HTTP server opens its port if the application cannot yet handle requests.

### 4.3. When Startup Fails

If the startup probe does not succeed within the budget:

- The container is restarted according to the Pod's restart policy.
- Check startup logs, exit code, and Pod events.
- Check secrets/config, image, permissions, dependencies, and resource limits.
- Determine whether startup is genuinely slow or initialization is hung.
- Increase the budget only when there is evidence of valid startup duration; do not hide deadlocks with an overly large threshold.

## 5. Readiness Probe: Deciding Whether the Pod Receives Traffic

The readiness probe answers whether the container can serve new requests at the current moment. It is the direct signal telling the Service and routing components whether an endpoint is ready.

Valid reasons for a Pod to be NotReady:

- The application has not finished required warm-up.
- Connection pools to mandatory dependencies have not been established.
- The API has not finished loading configuration needed for requests.
- The application is overloaded and proactively stops accepting new requests.
- A critical dependency for this request flow is unavailable and the application has no fallback.
- The application is draining for shutdown or leaving routing.

### 5.1. Readiness Does Not Mean Every Dependency Must Be Healthy

Dependencies must be classified:

- **Mandatory to serve requests:** without it, requests cannot complete properly.
- **Has fallback/degraded mode:** the application can still serve partial functionality.
- **Unrelated to current requests:** should not make the Pod NotReady just because this dependency fails.

For example, if a service can return data from cache when the reporting service temporarily fails, readiness does not necessarily have to fail just because the reporting service is unresponsive. Conversely, if checkout cannot verify inventory and has no safe fallback, readiness can reflect the inability to accept new checkout requests.

Be careful when readiness checks a shared database. If the database experiences an outage, all Pods may become NotReady together. That stops sending traffic to Pods but does not recover the database; at the same time, it may remove the ability to serve requests that could use a fallback. Design readiness around actual serving capability and have a degraded-mode strategy.

### 5.2. Readiness Endpoints Must Be Lightweight

Do not run complex queries, call multiple external APIs, or create real transactions every few seconds in a readiness endpoint. Probes are called continuously on each Pod; if each check generates heavy load, health checks can overload the system further.

An endpoint typically only reads internal state updated by a background health monitor or checks one very lightweight dependency. If deep multi-dependency checks are needed, perform them via synthetic tests/monitoring on a separate schedule.

### 5.3. Readiness and Existing Traffic

When a Pod transitions to NotReady:

- The Ready endpoint is normally removed from the Service's serving endpoint set.
- New requests through the Service should no longer be routed to that endpoint.
- Keep-alive connections, in-flight requests, or traffic reaching the Pod via another path may still exist.
- For shutdown, coordinate readiness false, stopping new requests, connection draining, and termination grace period.

Readiness is not a mechanism to immediately terminate all connections. The application still needs to handle graceful shutdown.

## 6. Liveness Probe: Determining When to Restart

The liveness probe answers whether the process can continue operating or has entered a state that requires a restart. It is suited for detecting hung or deadlocked states from which the process cannot recover on its own.

Examples:

- Event loop is blocked and does not respond to the health endpoint.
- Worker thread pool is deadlocked.
- Internal state machine is permanently stuck.
- Process still exists but no longer processes requests.
- An essential internal resource is corrupted and the application cannot self-recover.

### 6.1. Do Not Put Every Dependency into Liveness

This is a common misconfiguration. If liveness calls the database, cache, payment, or external APIs, a shared dependency outage can cause every Pod to fail liveness and restart repeatedly.

Example when the database temporarily loses connectivity:

1. Liveness on all Pods calls the database and fails.
2. Kubelet restarts the containers.
3. Pods restart together and create a connection burst.
4. The recovering database receives extra initialization load.
5. Applications may keep restarting even though the process could have recovered via retry.

Liveness should check the liveness of the process and essential internal components. Dependency health normally belongs to readiness, degraded-mode logic, or external monitoring. Only include a dependency in liveness if the design proves that restarting the container actually fixes that state.

### 6.2. Liveness Should Not Depend on Business Requests

Do not use the liveness endpoint to run heavy queries, call payment, send notifications, or check every API. A slow business request does not prove the process is hung.

The liveness endpoint should respond as quickly and independently as possible. If the application can suffer background deadlocks, an internal watchdog can update a heartbeat; liveness simply checks whether the heartbeat has progressed within the threshold.

### 6.3. Failure Threshold and Restarts

For example, `periodSeconds: 10`, `timeoutSeconds: 2`, `failureThreshold: 3` allows three consecutive failed checks before restarting. This is not an exact 30-second SLA because probe timing, timeouts, and scheduling can cause actual duration to differ.

Choose thresholds to avoid restarting on a brief spike, while acting quickly enough on a genuinely hung process. Overly sensitive liveness can cause restart loops; overly loose liveness keeps broken processes around too long.

## 7. Kubernetes Probe Types

Kubernetes supports multiple check mechanisms:

| Type | How It Works | Best Suited For |
|---|---|---|
| HTTP GET | Calls a path on the container port; status codes within Kubernetes' accepted success range | HTTP/REST applications |
| TCP Socket | Attempts to open a TCP connection to the port | Services that only need to confirm the port is listening |
| Exec | Runs a command inside the container and evaluates the exit code | Checking local state without an HTTP endpoint |
| gRPC | Calls the gRPC Health Checking Protocol | Applications implementing the gRPC health service |

HTTP probes treat status codes from 200 to 399 as successful by default. Avoid endpoints that redirect to a login page or another page that does not reflect actual health. HTTP probes run from kubelet to the Pod IP; there is no need to expose health endpoints on a public Ingress.

A TCP probe only confirms a connection can be opened to the port; it does not prove the application handles requests properly. Exec probes can consume resources and depend on binaries in the image; avoid running heavy shell scripts at short intervals. gRPC probes require the application to actually implement a compatible health service.

### 7.1. Choosing Probe Type by Signal

- HTTP fits when the application has clear health endpoints.
- TCP is useful for services without an HTTP health endpoint, though the signal is very shallow.
- Exec is used when checking local state without opening an endpoint.
- gRPC fits gRPC services with a health protocol.

Do not choose TCP just because it is easy to configure if the port remains open while the application cannot serve yet. Dedicated startup/readiness endpoints usually express intent much better.

## 8. Configuring Three Probes in Kubernetes

The Deployment example below illustrates an HTTP API with slow startup, readiness checking serving capability, and liveness checking the process:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: checkout-api
  namespace: production
spec:
  replicas: 3
  minReadySeconds: 10
  progressDeadlineSeconds: 600
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  selector:
    matchLabels:
      app: checkout-api
  template:
    metadata:
      labels:
        app: checkout-api
    spec:
      terminationGracePeriodSeconds: 45
      containers:
        - name: api
          image: registry.example.com/checkout-api@sha256:REPLACE_WITH_DIGEST
          ports:
            - name: http
              containerPort: 8080
          startupProbe:
            httpGet:
              path: /health/startup
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
            failureThreshold: 30
          readinessProbe:
            httpGet:
              path: /health/ready
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
            failureThreshold: 3
            successThreshold: 1
          livenessProbe:
            httpGet:
              path: /health/live
              port: http
            periodSeconds: 10
            timeoutSeconds: 2
            failureThreshold: 3
          resources:
            requests:
              cpu: 250m
              memory: 512Mi
            limits:
              cpu: "1"
              memory: 1Gi
```

These numbers are examples only. With a startup probe having `failureThreshold: 30` and `periodSeconds: 5`, the startup budget is roughly 150 seconds. Readiness is checked more frequently to add/remove Pods from the Service quickly. Liveness has a longer period to avoid restarting on a transient error.

`minReadySeconds` requires a Pod to remain continuously Ready for the configured duration before the Deployment considers the replica Available. `progressDeadlineSeconds` limits how long a Deployment is allowed to make no progress; it helps report a stalled rollout but does not fix the underlying cause. These fields do not replace probes.

### 8.1. Sample Endpoints

You can separate three endpoints to prevent a single check from carrying multiple meanings:

```text
GET /health/startup
  200: mandatory initialization completed
  503: still initializing

GET /health/ready
  200: can accept new requests
  503: temporarily not accepting new requests

GET /health/live
  200: process is active and not stuck
  503: process is in a state requiring restart
```

You do not strictly have to use status 503 in every framework, but endpoints must return clear success/failure codes to kubelet. Avoid putting secrets, connection strings, or stack traces in the response.

### 8.2. Protecting Health Endpoints

- Do not require interactive login or redirect to a login page.
- Do not return sensitive data.
- Expose only on required network paths.
- If using HTTP headers/tokens, ensure kubelet can send the proper header without leaking credentials.
- Restrict access from outside.
- Do not allow public clients to call liveness endpoints directly to cause confusion or trigger operational behavior.

## 9. Calculating Probe Timing and Thresholds

Key fields:

| Field | Meaning |
|---|---|
| initialDelaySeconds | Wait time before the first probe; requires special consideration alongside startup probes |
| periodSeconds | Interval between probes |
| timeoutSeconds | Maximum wait time for a single check |
| failureThreshold | Number of consecutive failures before applying the action |
| successThreshold | Number of consecutive successes required to transition to healthy; readiness may use a value greater than 1 |
| terminationGracePeriodSeconds | Time allowed for Pod/container graceful shutdown before being killed |

### 9.1. Avoid Too-Low Timeouts

If a health endpoint takes 300 ms at p99 but the timeout is only 100 ms, the Pod may flap NotReady or restart. Probe endpoints should be lightweight, yet timeouts still need to cover real latency on loaded nodes.

### 9.2. Avoid Overly Frequent Periods

If there are hundreds of Pods and probes run every second, health endpoints can generate substantial load. Pick an interval suited to required failure detection time and fleet scale. Readiness often needs faster reaction than liveness in many systems, though it does not necessarily have to run every second.

### 9.3. Avoid Too-Low Failure Thresholds

A single timeout can happen due to CPU throttling, network jitter, or node pressure. Thresholds distinguish brief glitches from sustained states. For severe faults needing immediate traffic stop, readiness can be more sensitive; liveness should be conservative because restarts carry high cost.

### 9.4. Startup and Liveness Budgets

Without a startup probe, initial delay and liveness thresholds must be long enough for worst-case startup time. A startup probe cleanly isolates the initialization phase and avoids setting overly long liveness delays for all runtime phases.

## 10. Readiness During Shutdown and Rollout

When a Pod is deleted during a Rolling Update or scale-down, Kubernetes sends a termination signal. Applications should follow a graceful shutdown procedure:

1. Receive SIGTERM.
2. Transition readiness to false or enter shutdown state to stop accepting new traffic.
3. Stop picking up new jobs/messages.
4. Wait for in-flight requests and connections to drain within limits.
5. Commit or checkpoint work safely.
6. Close connections, flush telemetry, and exit.
7. If the termination grace period is exceeded, the container may be killed.

A `preStop` hook can be used to coordinate draining, though the hook consumes time from the termination grace period. Do not insert arbitrary sleeps unless tied to actual routing/draining mechanisms.

Readiness false does not guarantee every external load balancer has immediately stopped sending requests. With Ingress, service mesh, or cloud load balancers, understand propagation delay, endpoint removal, connection draining, and keep-alive behavior.

### 10.1. maxUnavailable and maxSurge Do Not Replace Readiness

- `maxSurge` allows creating extra Pods during rollout.
- `maxUnavailable` limits the number of unavailable replicas per Deployment strategy.
- Readiness determines whether a Pod is considered ready.
- `minReadySeconds` helps avoid marking a Pod Available immediately after a brief Ready blip.
- `progressDeadlineSeconds` reports when a rollout stops making progress within the allowed window.

If the readiness endpoint always returns 200 too early, the Deployment may remove old Pods before new Pods actually serve properly. If readiness is too strict, no Pod becomes Ready and the rollout may stall.

## 11. Post-Deployment Smoke Tests

A smoke test is a small, fast, high-value suite of checks confirming that a newly deployed release works over the real access path. Smoke tests typically run after Pods are Ready and before promoting to higher traffic.

A good smoke test verifies the most critical flows:

- DNS/Gateway/Ingress reaches the right service.
- TLS/certificates and routing work.
- Basic authentication and authorization.
- API health/version returns the expected release.
- One critical read flow.
- One safe test write flow if end-to-end verification is needed.
- Connectivity to critical dependencies.
- Events/queues are emitted and processed properly if relevant to the change.

A smoke test is not a full regression test. It does not need to cover every edge case; the goal is to quickly catch configuration, routing, dependency, and core flow errors after deploy.

### 11.1. Running Smoke Tests Over the User Path

Do not call only the Pod IP or ClusterIP. A test over the real path should traverse:

```text
Test runner / CI
       |
       v
Public or internal DNS
       |
       v
TLS / WAF / Global LB
       |
       v
Ingress / Gateway / Service Mesh
       |
       v
Kubernetes Service
       |
       v
Newly deployed Pod version
       |
       v
Critical dependency / datastore
```

If you only call Pods directly, tests can miss DNS, certificate, route, auth, WAF, or load balancer errors. You can run both internal smoke tests and external synthetic tests, as long as you know what each test covers.

### 11.2. Using Safe Test Data

Write-path smoke tests need clear conventions:

- Use dedicated test tenants/accounts.
- Use prefixed resource IDs or a test namespace.
- Use stable idempotency keys so reruns do not create duplicate records.
- Never charge real payments, send real emails/SMS/push notifications, or trigger real partner webhooks.
- Have cleanup/TTL or data reset procedures.
- Avoid real personal data unless strictly necessary.
- Verify side effects via sinks/sandboxes.

If you only need to verify a read API, do not create real write transactions. If you need to verify the write path, use test resources and dependency sandboxes.

### 11.3. Smoke Tests Must Identify the Target Release

You can expose a version/build metadata endpoint only on the internal network or via controlled response headers so the test runner confirms requests hit the right release. Avoid exposing commit details, secrets, or topology publicly.

In Canary/Blue-Green, the test runner must know which track it is testing. If traffic routes randomly across Stable and Canary, a passing smoke test might only have hit Stable. Use protected internal routes/hosts/headers or inspect metrics/traces to prove the test actually reached the new version.

### 11.4. Smoke Test Example with curl

```bash
set -euo pipefail

BASE_URL="https://checkout.example.internal"
TEST_TOKEN="$SMOKE_TEST_TOKEN"

curl --fail --silent --show-error \
  -H "Authorization: Bearer $TEST_TOKEN" \
  "$BASE_URL/health/ready"

curl --fail --silent --show-error \
  -H "Authorization: Bearer $TEST_TOKEN" \
  "$BASE_URL/api/version"

curl --fail --silent --show-error \
  -H "Authorization: Bearer $TEST_TOKEN" \
  "$BASE_URL/api/test-catalog"
```

This example only checks readiness, version, and a read API. Tokens must come from a secret manager/CI secret, never committed to a repository or logged. Endpoints and authentication must be tailored to the system.

A write smoke test can send a request to a sandbox endpoint with a fixed idempotency key, then read back the state and clean up test data. Never execute real financial transactions just to prove the write path works.

## 12. How Smoke Tests Differ from Probes

| Criterion | Probe | Smoke Test |
|---|---|---|
| Runner | Kubelet/container platform | CI/CD, test runner, synthetic monitor |
| Frequency | Continuous on a schedule | Per deploy, promotion, or synthetic schedule |
| Scope | Container/Pod state | Access path and business flows |
| Impact | Readiness affects routing; liveness/startup can restart | Usually affects pipeline/promotion decisions |
| Dependencies | Usually short, selective checks | Can traverse multiple dependencies |
| Data | Should produce no side effects | Can use isolated test data |
| Goal | Keep workload in a suitable serving state | Verify the release functions properly |

Do not put an entire smoke test inside the readiness endpoint. If readiness calls payment sandboxes, sends messages, or runs many queries, every Pod can generate repeated side effects and probes can overload dependencies.

## 13. Using Health Checks as Promotion Gates

In progressive delivery, health checks provide evidence of Pod state; smoke tests provide evidence of the access path and business flows. Promotion needs to combine both.

### 13.1. Minimum Post-Deploy Gate

A pipeline may require:

1. Deployment/ReplicaSet created with the exact image digest.
2. All target replicas reach Ready/Available.
3. No abnormal Pod restarts.
4. Readiness remains stable across `minReadySeconds`.
5. Smoke tests via Gateway pass.
6. Error rate and latency stay within thresholds.
7. Critical dependencies and business metrics show no regression.
8. A rollback plan to the previous version is ready.

### 13.2. Three Evaluation Outcomes

- **PASS:** probes are stable, smoke tests succeed, metrics have sufficient samples and violate no hard gates; promotion can proceed per policy.
- **FAIL:** probes fail continuously, smoke tests confirm errors, or serious regression occurs; stop promotion and rollback/investigate.
- **INCONCLUSIVE:** insufficient samples, test runner unreachable, metrics not yet updated, or routing has not proven it hit the new version; hold rollout and gather more evidence.

Do not treat a smoke test timeout caused by a disconnected CI runner as definitive proof of an application bug. Distinguish test infrastructure faults from service faults. However, an INCONCLUSIVE outcome is also not a reason to auto-promote.

### 13.3. Rollout Status and Smoke Tests Are Two Separate Checks

Commands such as:

```bash
kubectl rollout status deployment/checkout-api -n production --timeout=10m
kubectl get pods -n production -l app=checkout-api -o wide
kubectl describe deployment checkout-api -n production
```

can tell you that the Deployment progressed and Pods reached expected states. They do not prove public endpoints, auth, business workflows, or end-to-end dependencies work. Smoke tests must run separately after the workload is Ready.

## 14. Health Checks Across Deployment Strategies

### 14.1. Recreate

With Recreate, the old version stops before the new version is created. Readiness helps determine when the new version can accept traffic. Startup probes protect slow-starting apps. Smoke tests should finish before announcing the service has recovered.

Because there is a downtime window, prepare maintenance/degraded responses and verify dependencies/data before stopping the old version.

### 14.2. Rolling Update

In a Rolling Update, readiness is a critical condition for the Deployment to mark new replicas Available and continue replacing old replicas. Overly loose readiness lets traffic hit broken Pods; overly strict readiness stalls the rollout.

Liveness should not restart Pods solely because a shared dependency is slow. `maxUnavailable`, `maxSurge`, `minReadySeconds`, and probes must be designed together.

### 14.3. Blue-Green

Blue and Green can coexist. Before cutover:

- Confirm Green startup succeeds and is Ready.
- Run smoke tests directly against Green over a protected test route.
- Verify contract/schema compatibility with shared data.
- Shift traffic after approval/gates pass.
- Continue observing after cutover and preserve the ability to route back to Blue.

Green Pods being Ready does not automatically prove Global LB/DNS switched properly or that all requests reach Green.

### 14.4. Canary

Canary requires readiness on both Stable and Canary, smoke tests targeting Canary specifically, and metrics separated by track. Do not use overall system error rate if Stable holds most traffic, as it can mask Canary regressions.

After each traffic increase step, run or verify appropriate smoke/synthetic tests, wait for sufficient samples, and evaluate error rate, latency, and business metrics. On FAIL, reduce weight/abort via controller mechanisms and inspect any side effects produced.

## 15. Common Configuration Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Using the same endpoint for startup/readiness/liveness despite different semantics | Slow startup gets restarted or dependency errors cause restart storms | Separate endpoints by purpose |
| Liveness calls database/payment/external APIs | Dependency outage restarts all Pods | Liveness checks process only; selective dependencies go in readiness/monitoring |
| Readiness always returns 200 | Broken Pods still get traffic and rollout continues | Check actual serving capability |
| Readiness is too deep and calls many dependencies | Probes generate load and mark Pods NotReady en masse | Use cached state/lightweight health monitor |
| Startup threshold too low | Slow-starting apps enter restart loops | Measure p95/p99 startup and add reasonable budget |
| Timeout too short | Probes flap under load | Measure endpoint latency and choose an appropriate timeout |
| Smoke test only calls Pod IP | Misses DNS/TLS/Gateway/auth failures | Test over the real user path |
| Smoke test routes randomly | May only hit Stable and miss Canary | Route tests deterministically to the target track |
| Smoke test creates real transactions | Charges users, sends real notifications, or creates duplicate data | Use test tenants and dependency sandboxes |
| Treating rollout status as sufficient | Pods are Ready while business logic fails | Run smoke tests and monitor business metrics |
| Not coordinating shutdown/readiness | Requests drop when Pods terminate | Coordinate drain, SIGTERM, and grace period |

## 16. Runbook: New Pods Are Ready but Smoke Test Fails

**Scenario:** Deployment `checkout-api` v2 has all replicas Ready. However, the smoke test through the Gateway returns HTTP 503 on the test order-creation endpoint.

### Step 1 — Hold Rollout

- Stop promotion or traffic increases.
- Do not delete Pods/Deployments before collecting evidence.
- Record release ID, image digest, config version, and timestamp.

### Step 2 — Identify Scope

- Is the test runner calling the right host, path, and credentials?
- Are requests reaching the right Gateway/Ingress?
- Do traces show requests hitting v1 or v2?
- Is the 503 coming from Gateway, Service, or application?
- Is only the write endpoint failing or the entire API?

### Step 3 — Cross-Check Probes and Endpoints

- Run `kubectl describe pod` to inspect probe results and events.
- Check whether `/health/ready` is too shallow or falsely returning 200.
- Check whether readiness verifies dependencies needed for create-order.
- Check whether EndpointSlice lists the right Ready endpoints.
- Check application logs/traces and downstream errors.

### Step 4 — Choose Action

- If config/secret/route error: fix configuration following change process and rerun smoke test.
- If startup or readiness is wrong: fix endpoint/probe rather than blindly raising thresholds.
- If v2 has a regression: abort Canary or route back to Stable/Blue.
- If the smoke test runner failed: fix test infrastructure and rerun; keep status INCONCLUSIVE until evidence exists.

### Step 5 — Verify Recovery

- Smoke test through Gateway passes and confirms the intended release.
- Error rate/latency return within thresholds.
- No lingering side effects from failed tests.
- Rollout/promotion resumes only after an audited decision.

## 17. Lab Exercise: Configuring Probes and Smoke Tests for checkout-api

**Scenario:** `checkout-api` runs on Kubernetes with three replicas. Startup takes 40–100 seconds depending on the node. When the database is slow, the application can still serve the catalog endpoint from cache but cannot create new orders. Release v2 changes order-creation logic and deploys via Rolling Update, then opens Canary.

### Tasks

1. Design three endpoints: `/health/startup`, `/health/ready`, and `/health/live`.
2. Decide how readiness reflects serving capability for catalog and create-order when the database is slow.
3. Explain why liveness does not call the database directly.
4. Choose a startup budget covering p99 startup time with headroom.
5. Configure startup/readiness/liveness in the Deployment.
6. Design `minReadySeconds`, `maxSurge`, `maxUnavailable`, and `progressDeadlineSeconds`.
7. Test with slow startup, dependency timeout, process deadlock, and Pod shutdown.
8. Build a smoke test through the Gateway confirming requests hit image v2.
9. Use a test tenant, idempotency key, and payment sandbox for the write path.
10. Simulate Ready Pods with a misconfigured Gateway route; identify which test catches it.
11. Simulate Canary with a high error rate; hold promotion and abort/rollback.
12. Collect events, probe metrics, traces, and smoke results as evidence.

### Test Matrix

| Scenario | Startup | Readiness | Liveness | Smoke Test |
|---|---|---|---|---|
| App warming up | Not yet passed | Not running while startup probe hasn't succeeded | Not running while startup probe hasn't succeeded | Not yet run |
| Initialization complete, serving | PASS | PASS | PASS | PASS |
| Database temporarily failing, catalog has cache fallback | PASS | Can PASS per degraded capability | PASS | Catalog PASS; create-order per policy |
| Mandatory database for all requests failing | PASS | NotReady if unable to serve safely | Usually still PASS if process is alive | FAIL on DB-dependent flows |
| Process deadlock | May have PASSed | May fail | FAIL after threshold, container restarts | FAIL/timeout |
| Misconfigured Gateway route | PASS | PASS | PASS | FAIL |
| Pod shutdown | Irrelevant after startup | Turns NotReady/drains | Not used to control shutdown | May fail if test runs right at cutover |

### Self-Check Questions

1. **What happens if the startup probe fails beyond its threshold?**  
   *Kubelet restarts the container; liveness and readiness do not start until startup succeeds.*

2. **Does a readiness failure restart the container?**  
   *No. The Pod is marked NotReady to stop receiving new traffic via normal Services.*

3. **Why shouldn't the database be checked in liveness?**  
   *A shared database outage can restart all Pods simultaneously, creating a restart storm without fixing the database.*

4. **Does a Ready Pod prove users can access it via DNS/Gateway?**  
   *No. Smoke tests over the real access path verify routing, TLS, auth, and business flows.*

5. **Should smoke tests create real payments?**  
   *No. Use sandboxes/stubs and test identities with idempotency to avoid real side effects.*

6. **If the smoke test fails while all probes PASS, should you promote?**  
   *No. Hold the rollout, identify route/dependency/logic or test infrastructure faults; only proceed once reliable PASS evidence exists.*

## 18. Pre- and Post-Deployment Checklist

**Probe Design**

- [ ] Startup, readiness, and liveness have distinct semantics.
- [ ] Startup budget is based on measured startup timings.
- [ ] Readiness checks current ability to accept traffic.
- [ ] Liveness focuses on process states recoverable via restart.
- [ ] Dependencies are classified by criticality and fallback.
- [ ] Probe endpoints are lightweight, fast, and side-effect-free.
- [ ] Timeout, period, and failure threshold are tested under load.

**Kubernetes Rollout**

- [ ] Deployment uses clear image digests/versions.
- [ ] `minReadySeconds` and `progressDeadlineSeconds` are appropriate.
- [ ] `maxSurge`/`maxUnavailable` ensure sufficient capacity.
- [ ] New Pods become Ready before old Pods are replaced per policy.
- [ ] SIGTERM, readiness false, and graceful drain coordinate properly.
- [ ] EndpointSlice and actual routing are verified.

**Smoke Tests and Promotion**

- [ ] Tests run through required DNS/TLS/Gateway/Ingress paths.
- [ ] Tests confirm the target release/track.
- [ ] Tests cover read flows and critical business operations.
- [ ] Write tests use test tenants/resources and idempotency keys.
- [ ] Payment, notifications, and webhooks use sandboxes/sinks.
- [ ] Tests do not log tokens or sensitive data.
- [ ] Results are classified as PASS/FAIL/INCONCLUSIVE.
- [ ] Smoke tests PASS and metrics are statistically reliable before promotion.

**Rollback and Post-Verification**

- [ ] Can abort Canary or route back to Stable/Blue.
- [ ] Smoke test side effects and cleanup steps are identified.
- [ ] After rollback, verify probes, Gateway, and business flows.
- [ ] Record release ID, probe events, smoke results, and promotion decision.
- [ ] Monitor long enough post-deploy for delayed errors.

**Conclusion:** startup, readiness, and liveness serve three distinct decisions in the container lifecycle; smoke tests verify the release across the real access path and business flows. Startup protects slow-initializing apps, readiness controls whether a Pod receives traffic, and liveness should only request a restart when the process truly needs restarting. Combining lightweight probes with safe smoke tests, per-release metrics, and clear promotion gates enables rollouts to catch faults early without causing restart storms or unintended side effects.
