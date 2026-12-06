# Simulating Slow Startups, Readiness Failures, and Load-Dependent Bugs

Within module `DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY`, deployment strategy testing must prove the system behaves properly even when a new version starts slowly, Pods fail readiness, or bugs surface only under elevated concurrency and traffic. A controller-level rollout success does not guarantee healthy application serving: a Pod may report Ready yet return errors under high load; conversely, a slow-starting Pod can stall a rollout even when the code contains no bugs.

This lesson guides you through injecting intentional fault scenarios in a test environment, observing how Kubernetes and routing layers react, comparing Recreate, Rolling Update, Blue-Green, and Canary, and defining Go/Hold/Abort criteria. Learners practice distinguishing startup, readiness, and liveness probes; simulating readiness flapping; triggering concurrency-threshold errors; running multi-stage load profiles; and validating traffic retention, shifting, and rollback.

## 1. Objectives and Testing Scope

A deployment strategy test suite should answer:

1. How long does the new version take from Pod creation until it can serve traffic?
2. If startup takes longer than expected, does the old workload continue serving?
3. Do continuous or intermittent readiness failures properly remove the Pod from Service endpoints?
4. Does the Deployment halt scaling out when new Pods are not yet Available?
5. When errors occur only above a concurrency threshold or within a request cohort, does telemetry isolate them by version?
6. Does each strategy provide appropriate blast-radius containment and recovery behavior?
7. Are promote, hold, abort, and rollback decisions backed by sufficiently fresh data and adequate sample counts?

This lesson focuses on testing rollout behavior and runtime observability. Tests must run in an isolated namespace/cluster or staging environment using test loads and synthetic data. Injected faults must include kill switches, time limits, and resource caps so out-of-scope workloads remain unaffected.

## 2. The Three Probe Types and Their Distinct Roles

Kubernetes provides three primary probes for container lifecycle evaluation:

| Probe | Question Answered | On Failure | Used to Test |
|---|---|---|---|
| `startupProbe` | Has the application finished initializing? | After consecutive failures reach threshold, container is restarted | Slow startup, init routines, loading models/caches, or warm-up |
| `readinessProbe` | Can the Pod currently accept new requests? | Pod transitions to NotReady and is removed from ready Service endpoints | Transient dependency failures, unready connection pools, readiness flapping |
| `livenessProbe` | Is the process still alive and able to recover? | Container is restarted after reaching failure threshold | Deadlocks or wedged processes unable to self-recover |

Readiness failure does not restart the container on its own. This is crucial during fault simulation: a Pod can stay running while temporarily barred from receiving traffic. Only liveness (or startup) failure triggers kubelet container restarts. Using liveness to check all external dependencies means a database outage could restart every Pod simultaneously and amplify system strain.

When a container defines a `startupProbe`, kubelet holds off running readiness and liveness probes for that container until the startup probe succeeds. Thus, a startup probe grants sufficient initialization time without premature liveness restarts.

## 3. Designing Appropriate Probes Before Injecting Faults

An illustrative manifest for an API with a slow startup of up to roughly two minutes:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: strategy-test-api
spec:
  replicas: 4
  minReadySeconds: 10
  progressDeadlineSeconds: 420
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  selector:
    matchLabels:
      app: strategy-test-api
  template:
    metadata:
      labels:
        app: strategy-test-api
        version: candidate
    spec:
      containers:
        - name: api
          image: registry.example.com/strategy-test-api:1.0.0
          ports:
            - name: http
              containerPort: 8080
          startupProbe:
            httpGet:
              path: /startupz
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
            failureThreshold: 30
          readinessProbe:
            httpGet:
              path: /readyz
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
            failureThreshold: 2
            successThreshold: 1
          livenessProbe:
            httpGet:
              path: /livez
              port: http
            periodSeconds: 10
            timeoutSeconds: 2
            failureThreshold: 3
          resources:
            requests:
              cpu: 250m
              memory: 256Mi
            limits:
              cpu: "1"
              memory: 512Mi
```

With `periodSeconds: 5` and `failureThreshold: 30`, the startup probe tolerates roughly 150 seconds of consecutive failures before restarting the container; exact duration also depends on timeouts and initial probe timing. `progressDeadlineSeconds` tracks how long a Deployment goes without making progress—not the total release deadline—and it does not trigger automatic rollback. Example values must be tuned for p95/p99 startup times, scheduling/image-pull durations, and `minReadySeconds`.

`minReadySeconds: 10` requires a Pod to stay continuously Ready for 10 seconds before the Deployment counts it as Available. This catches Pods that go Ready and immediately flap, though it slows rollout progression.

### 3.1. Health Endpoints Should Have Clear Semantics

- `/startupz`: succeeds only once mandatory initialization completes.
- `/readyz`: succeeds when the instance can serve the request types routed to it by the Service.
- `/livez`: checks that the process is responsive and not deadlocked; avoid depending on every external service.

Do not return an identical aggregate status from all three endpoints. If the database experiences a brief outage, readiness may need to fail so write requests pause; liveness should keep passing if the process will recover once the database returns.

## 4. Creating Controllable Faults in the Test Environment

For repeatable tests, control faults via environment variables or dedicated test configurations:

| Test Parameter | Behavior | What to Observe |
|---|---|---|
| `STARTUP_DELAY_MS` | Delays successful startup state | Time from Pod creation to Ready and rollout progress |
| `READINESS_FAIL_AFTER_MS` | Causes readiness to fail after a set duration | Pod removed from endpoints; rollout stalls or halts |
| `READINESS_FAIL_EVERY_N` | Fails readiness every Nth probe | Pod Ready/NotReady flapping and `minReadySeconds` |
| `LOAD_ERROR_THRESHOLD` | Returns errors when concurrency exceeds threshold | Error rate by version and concurrency |
| `WORK_DELAY_MS` | Extends per-request processing time | In-flight requests, latency, and saturation |
| `RESPONSE_ERROR_RATE` | Produces a deterministic test error rate | Alert and quality gate sensitivity |

Enable these flags only in test builds or testing namespaces. Never ship arbitrary fault switches in production configs. When testing in production-like environments is required, use approved fault-injection mechanisms with narrow scopes, TTLs, and kill switches.

### 4.1. Small Test Server Example

The following Node.js snippet illustrates three scenarios: slow startup, periodic readiness failure, and request errors above a concurrency threshold. It is a simple test harness for isolated environments, not a production server.

```javascript
const http = require("node:http");

const startedAt = Date.now();
const startupDelay = Number(process.env.STARTUP_DELAY_MS || 0);
const readinessFailAfter = Number(process.env.READINESS_FAIL_AFTER_MS || -1);
const readinessFailEvery = Number(process.env.READINESS_FAIL_EVERY_N || 0);
const loadErrorThreshold = Number(process.env.LOAD_ERROR_THRESHOLD || 0);
const workDelay = Number(process.env.WORK_DELAY_MS || 100);

let readinessChecks = 0;
let inFlight = 0;

const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms));

const server = http.createServer(async (req, res) => {
  const elapsed = Date.now() - startedAt;

  if (req.url === "/startupz") {
    res.writeHead(elapsed >= startupDelay ? 200 : 503);
    return res.end(elapsed >= startupDelay ? "started" : "starting");
  }

  if (req.url === "/livez") {
    res.writeHead(200);
    return res.end("alive");
  }

  if (req.url === "/readyz") {
    readinessChecks += 1;
    const failedByTime = readinessFailAfter >= 0 && elapsed >= readinessFailAfter;
    const cyclePosition = readinessFailEvery > 0
      ? (readinessChecks - 1) % readinessFailEvery
      : -1;
    const failedByCycle = readinessFailEvery >= 2 && cyclePosition < 2;
    const ready = elapsed >= startupDelay && !failedByTime && !failedByCycle;
    res.writeHead(ready ? 200 : 503);
    return res.end(ready ? "ready" : "not-ready");
  }

  if (req.url === "/work") {
    inFlight += 1;
    const concurrencyAtStart = inFlight;
    await sleep(workDelay);
    const overloaded = loadErrorThreshold > 0 && concurrencyAtStart > loadErrorThreshold;
    inFlight -= 1;
    res.writeHead(overloaded ? 503 : 200, { "content-type": "application/json" });
    return res.end(JSON.stringify({
      outcome: overloaded ? "overloaded" : "ok",
      concurrencyAtStart
    }));
  }

  res.writeHead(404);
  res.end("not-found");
});

server.listen(8080, "0.0.0.0");
```

Examples: set `STARTUP_DELAY_MS=90000` to simulate a 90-second startup; set `READINESS_FAIL_EVERY_N=4` so the first two probes of every four-probe cycle fail consecutively while the next two succeed, testing readiness flapping against `failureThreshold: 2`; set `LOAD_ERROR_THRESHOLD=20` and drive concurrency above 20 to induce 503 errors. In real tests, emit version/build ID and caller group in responses/logs for accurate per-version analysis.

## 5. Scenario A: Simulating Slow Startup

### 5.1. Setting Up the Condition

Create candidate versions with escalating startup delays—for instance, 30, 60, 90, and 150 seconds. Simulate via init routines, test fixture loading, or `STARTUP_DELAY_MS` in the test harness.

Test across multiple levels:

1. Startup faster than the probe budget.
2. Startup near the probe budget.
3. Startup exceeding the startup probe budget.
4. Variable startup across Pods to model cold caches or fresh nodes.

### 5.2. Signals to Collect

- Timestamps for Pod creation, scheduling, image pull completion, and container start.
- Time of first passing startup probe.
- Time of first passing readiness probe.
- Time the Pod counts as Available after `minReadySeconds`.
- `updatedReplicas`, `readyReplicas`, `availableReplicas`, and the `Progressing` condition.
- Count of old Pods continuing to serve and request success rate while waiting.

### 5.3. Expected Results

When startup stays within budget, the startup probe continues polling without restarting the container just for needing initialization time. Once the startup probe passes, readiness and liveness probes begin.

When startup exceeds budget, the startup probe hits `failureThreshold` and kubelet restarts the container. The Deployment stalls and eventually reports `ProgressDeadlineExceeded`. This does not roll back automatically; pipelines must observe the condition and execute Hold/Abort per policy.

## 6. Scenario B: Simulating Readiness Failures and Flapping

### 6.1. Continuous Readiness Failure

Configure `/readyz` to return 503 after startup completes while the container stays alive and `/livez` returns 200.

Observe:

- The Pod enters NotReady.
- EndpointSlice/Service removes the Pod from ready endpoints for new traffic.
- Deployment does not count the Pod as Available.
- Rolling Update stops scaling down old Pods if `maxUnavailable` protects availability.
- If no candidate Pods become Available within the deadline, the rollout stalls.

### 6.2. Readiness Flapping

Alternate readiness pass/fail—such as failing every fourth probe—to test a Pod receiving traffic intermittently before being pulled from endpoints.

Observe:

- Number of Ready/NotReady transitions.
- Longest continuous Ready duration.
- Effect of `minReadySeconds` on Available replicas.
- Whether in-flight requests are disrupted when endpoints are removed.
- Whether traffic concentrates onto remaining Pods and spikes concurrency.

Readiness `failureThreshold` and `periodSeconds` prevent overreacting to single transient errors. Raising the threshold too high keeps faulty Pods in rotation longer; lowering it too far causes flapping on brief spikes.

### 6.3. Testing Liveness Independently

During the readiness failure test, keep `/livez` passing to prove the container should not restart. Afterward, run a separate deadlock test to verify liveness restarts the container on schedule.

Never point liveness at the same database-dependent readiness endpoint. During a prolonged database outage, liveness will restart all Pods and hamper recovery.

## 7. Scenario C: Failures That Appear Only Under Load

A release can pass smoke tests and readiness probes yet fail when concurrency climbs. Common causes include:

- Race conditions or shared mutable state.
- Connection pool exhaustion or opening connections too aggressively.
- CPU throttling, memory pressure, or OOMs.
- Lock contention or exhausted thread/worker pools.
- Downstream queue backlogs and timeouts.
- External API rate limits.
- Large payloads or specific caller-group workloads.
- Retry storms, duplicate side effects, or broken idempotency.

### 7.1. Load Profiles

| Profile | Execution | What It Uncovers |
|---|---|---|
| Baseline | Normal load over a steady window | Baseline error rates, latency, and resource consumption |
| Ramp-up | Stepwise concurrency increase | Concurrency point where errors/latency start rising |
| Spike | Rapid surge several times baseline | Burst tolerance and autoscaling delay |
| Sustained | Hold high load long enough | Leaks, pool exhaustion, queue buildup, and throttling |
| Soak | Hold moderate load for extended duration | Memory leaks, connection leaks, latency drift |
| Mixed workload | Mix light/heavy requests and caller groups | Regressions limited to specific payloads or routes |
| Recovery | Drop load after a spike | Queue draining and latency/error recovery |

### 7.2. Defining Intentional Load Thresholds

In the test harness, set `LOAD_ERROR_THRESHOLD=20` and `WORK_DELAY_MS=500`. When concurrent requests exceed 20, new requests receive 503. Run load sequentially at concurrency 5, 10, 20, 25, and 40 to measure:

- Concurrency level where errors begin.
- Error rate by version.
- p50/p95/p99 duration.
- In-flight requests and queue depth.
- CPU/memory, throttling, and connection pools.
- Time to return to baseline after load drops.

Do not inspect error rates alone. A workload may return 200s while latency balloons to seconds, or show few errors while backlogs grow continuously.

### 7.3. Illustrative k6 Smoke/Load Test

Simple k6 script stepping up VUs and tagging caller groups:

```javascript
import http from "k6/http";
import { check, sleep } from "k6";
import { Rate, Trend } from "k6/metrics";

const failed = new Rate("request_failed");
const duration = new Trend("request_duration_ms", true);

export const options = {
  stages: [
    { duration: "1m", target: 5 },
    { duration: "2m", target: 10 },
    { duration: "2m", target: 20 },
    { duration: "2m", target: 40 },
    { duration: "1m", target: 0 }
  ],
  thresholds: {
    http_req_failed: ["rate<0.02"],
    http_req_duration: ["p(95)<800"]
  }
};

export default function () {
  const callerGroup = __ENV.CALLER_GROUP || "test-client";
  const version = __ENV.TEST_VERSION || "candidate";
  const response = http.get(`${__ENV.BASE_URL}/work`, {
    tags: { caller_group: callerGroup, test_version: version }
  });
  const ok = check(response, { "status is 200": (r) => r.status === 200 });
  failed.add(!ok, { caller_group: callerGroup, test_version: version });
  duration.add(response.timings.duration, {
    caller_group: callerGroup,
    test_version: version
  });
  sleep(0.1);
}
```

This is an illustrative script; `BASE_URL` must point to the test endpoint and thresholds must match your SLO. For comparative stable/candidate load tests, run both groups concurrently with matching workload mixes. The load generator's `test_version` tag is only a scenario label; executed versions must be verified via server response headers, logs, or telemetry.

## 8. Strategy Testing Matrix

| Scenario | Recreate | Rolling Update | Blue-Green | Canary |
|---|---|---|---|---|
| Slow startup | Old workload already stopped; causes downtime until new version is Ready | Old Pods keep serving if `maxUnavailable` and capacity are configured properly; rollout waits | Green starts slowly while Blue serves before cutover | Unready candidate must receive no traffic; stable keeps serving |
| Readiness fail | Service may have zero endpoints until new version is Ready | Candidate Pods stay Not Available; controller holds at checkpoint | Do not switch route to Green until readiness passes | Do not increase weight; keep candidate at 0% or safe baseline |
| Readiness flapping | Can prolong downtime or restart serving startup | `minReadySeconds` and probe thresholds block early promotion; rollout may stall | Block cutover if Green is not stable long enough | Analyze candidate specifically; hold or abort if endpoints flap |
| Load-dependent bugs | Detected only after traffic opens; large blast radius | Mixed versions take load; metrics must split by version | Test Green with synthetic/pre-cutover traffic; post-switch route back if compatible | Limit blast radius with small weights and gradual increments |
| Rollback | Must restart old revision; can extend downtime | Revert Deployment to prior revision if data is compatible | Route back to Blue if Blue remains compatible with current state | Set candidate weight to 0 if side effects/data allow |

No single strategy detects all errors automatically. Probes evaluate Pod capability; load tests and telemetry evaluate application behavior; traffic controllers govern exposure. All three must work together.

## 9. Testing Recreate

Recreate scales down the old workload before bringing up the new version. It is easy to observe but introduces a service interruption window.

Practice:

1. Record baseline request rate, error rate, latency, and Ready endpoint count.
2. Start a Recreate rollout with a candidate having a 60–90 second startup delay.
3. Log timestamps when old Pods terminate, the last endpoint is removed, and new Pods become Ready.
4. Send continuous synthetic traffic throughout the window to measure true downtime.
5. Repeat with readiness failures and load-dependent bugs.
6. Verify whether rollback requires restarting the old version and adds extra downtime.

Expected outcome: observed downtime reflects the entire window lacking serving endpoints, not just container startup time. If zero downtime is required, Recreate needs a maintenance window or external traffic failover.

## 10. Testing Rolling Update

Rolling Update replaces Pods in batches. It fits when old and new versions can coexist and capacity covers surge.

Practice:

1. Set `maxUnavailable: 0` and `maxSurge: 1` to prioritize keeping old Pods Available.
2. Deploy a slow-starting candidate; observe old Pods serving while new Pods initialize.
3. Inject a readiness failure; confirm new Pods never become Available and old Pods are not scaled down past limits.
4. Enable readiness flapping; inspect `minReadySeconds` and the `Progressing` condition.
5. Run load tests during mixed-version coexistence; compare errors by version label.
6. Trigger candidate errors at high concurrency; confirm the rollout halts or rolls back per policy.

Note: `maxUnavailable: 0` can prevent rollout progress if the cluster lacks capacity for surge Pods. That is a valuable test finding indicating a need for headroom or batch adjustments—not a reason to remove readiness checks.

## 11. Testing Blue-Green

Blue is the active environment; Green holds the new version. Running both in parallel requires extra compute capacity.

Practice:

1. Keep Blue serving 100% of traffic.
2. Start Green with production-like startup delays and readiness probes.
3. Once Green is Ready, run smoke tests and synthetic load directly against Green via an internal route.
4. Inject readiness failures; confirm the router does not switch traffic to Green.
5. Ramp load against Green to locate concurrency thresholds and downstream errors.
6. Cut over only when Green passes gates; record desired routes and observed traffic.
7. If post-cutover errors appear, test routing back to Blue and verify schema/session/data compatibility.

Blue-Green provides fast traffic switching only as long as Blue can handle current data state. If Green wrote schemas or events Blue cannot parse, routing back fails even though Blue is running.

## 12. Testing Canary

Canary directs a small share of traffic to the candidate before widening exposure. It excels at isolating version- or cohort-specific regressions, provided telemetry distinguishes stable from candidate.

Practice:

1. Start candidate at 1–5% traffic or a test cohort.
2. Verify the actual executed version and observed traffic share.
3. Drive enough requests for representative samples across key caller groups and payload classes.
4. Monitor readiness, error rates, p95/p99, throttling, saturation, and business metrics.
5. Increase weight at checkpoints only when freshness and sample adequacy pass.
6. When load-dependent errors surface, hold weight or abort per hard guardrails.
7. Under readiness flapping, never promote based on a brief window of successful requests.

Example weight schedule: 1% → 5% → 10% → 25% → 50% → 100%. Each step requires its own observation window whose duration depends on traffic volume and risk rather than a fixed timer across all services.

## 13. Designing Measurements and Go/Hold/Abort Criteria

Define baselines and thresholds before running tests:

| Measurement Group | Metrics | Example Criteria |
|---|---|---|
| Startup | Time to container started, startup probe pass, time to Ready | p95 startup within budget; zero restart loops |
| Availability | Ready/Available replicas, endpoint count, request success | Above configured availability floor |
| Errors | 5xx, timeouts, application exceptions, throttles | Candidate stays below hard error-delta threshold |
| Latency | p50/p95/p99, end-to-end duration | p95 regression within SLO; no severe p99 tail spikes |
| Capacity | CPU/memory, throttling, OOMs, concurrency, connection pools | No sustained saturation or OOMs |
| Dependency | DB errors, queue age, downstream latency | Downstream stays within guardrails |
| Data quality | Version/caller labels, ingestion lag, sample counts | Sufficiently fresh, labeled, and sampled for comparison |
| Business | Payment success, order completion, duplicates, reconciliation | Zero hard business invariant violations |

Decisions:

- **GO/PROMOTE:** startup/readiness stable, sufficient capacity, error/latency/business guardrails satisfied, and reliable analytics data.
- **HOLD:** Pods not Ready, delayed metrics, insufficient samples, or longer observation needed; maintain current exposure.
- **ABORT:** hard guardrails breached, data corruption, severe auth/payment failures, or candidate causing an outage.
- **ROLLBACK:** only when the older version is compatible with schemas, messages, sessions, and side effects already produced.
- **ROLL-FORWARD:** when reverting is unsafe, contain blast radius and ship a fix compatible with current state.

Never treat `no data` as `0% error`. When requests are absent, version labels are missing, or telemetry is stale, the outcome must be Insufficient Data.

## 14. Observing and Querying in Kubernetes

The following commands help inspect rollout and probe state:

```bash
kubectl rollout status deployment/strategy-test-api --timeout=8m
kubectl get deployment strategy-test-api -o wide
kubectl describe deployment strategy-test-api
kubectl get rs -l app=strategy-test-api -o wide
kubectl get pods -l app=strategy-test-api -o wide
kubectl describe pod <pod-name>
kubectl logs <pod-name> -c api
kubectl logs <pod-name> -c api --previous
kubectl get endpointslices -l kubernetes.io/service-name=strategy-test-api
kubectl get events --sort-by=.lastTimestamp
```

When checking readiness, inspect both Pod conditions and EndpointSlices. A NotReady Pod must be reflected in the Service's ready endpoints. EndpointSlices expose `ready`/`serving`/`terminating` conditions depending on Kubernetes version and Pod state.

When `kubectl rollout status --timeout` expires, that is only the client wait timeout; the Deployment may still be progressing. Inspect `Progressing` conditions and `ProgressDeadlineExceeded` to distinguish a stalled rollout from a CLI wait timeout.

## 15. Common Test Design Mistakes

- **Checking only Pod Ready:** misses bugs triggered only under load or on specific routes.
- **Using readiness logic as liveness:** slow dependencies trigger mass container restarts.
- **Startup budget too short:** healthy slow-starting apps get restarted before initializing.
- **Startup budget too long:** genuine startup failures take too long to detect.
- **Omitting version tags in telemetry:** impossible to attribute errors to stable vs. candidate.
- **Watching only aggregate error rates:** high-volume traffic masks failures in small caller groups.
- **Testing at only one load level:** fails to locate concurrency error thresholds.
- **Skipping recovery checks:** load drops yet queues or connection pools stay wedged.
- **Promoting with insufficient samples:** a tiny request window proves nothing about safety.
- **Rolling back without compatibility checks:** old binaries may fail to read new data or side effects.
- **Injecting faults without TTLs/kill switches:** faults linger after the test finishes.

## 16. Integrated Lab Walkthrough: Readiness Flapping and Concurrency Errors in Candidate

Suppose `checkout-api` has stable version `1.8.4` and candidate `1.9.0`. Candidate exhibits a 60-second startup delay, fails readiness on every fifth probe, and returns 503 above 30 concurrent requests. The test runs 4 stable Pods with `maxSurge: 1` and `maxUnavailable: 0`.

**Step 1 — Baseline.** Run 10 VUs for 5 minutes; record request rate, error rate, p95/p99, CPU/memory, and EndpointSlices. Verify every request carries a version tag.

**Step 2 — Slow startup.** Begin candidate rollout. Record times from Pod creation to startup probe pass, readiness pass, and Available. Confirm stable handles traffic while candidate initializes.

**Step 3 — Readiness flapping.** When candidate begins failing readiness periodically, watch Pod NotReady transitions and endpoint removal from the Service. Confirm the Deployment does not reduce stable replicas without a qualified Available candidate.

**Step 4 — Hold rollout.** While candidate fails to hold Ready for `minReadySeconds`, do not advance the next batch. Inspect probe events, readiness transitions, and the `Progressing` condition.

**Step 5 — Rising load.** Once readiness stabilizes, route 5% traffic to candidate and ramp concurrency from 10 to 20, 30, and 40. Above 30, candidate starts returning 503. Dashboards must isolate errors to version `1.9.0` rather than only service-wide averages.

**Step 6 — Decision.** Hold or drop candidate weight to 0 per policy; capture traces, concurrency, and error classes. Never push more traffic just to reach sample targets once a hard error threshold is breached.

**Step 7 — Fix and re-run.** Adjust connection pools, concurrency handling, or faulty code paths, build a new candidate, and repeat startup, readiness, ramp-up, sustained, and recovery tests.

**Step 8 — Final verification.** Promote only when the candidate holds Ready stably, errors/latencies meet guardrails at target loads, downstream saturation is absent, and coverage exists across critical routes and caller groups.

## 17. Deployment Strategy Testing Checklist

### Preparation

- [ ] Execute within bounded test namespaces/clusters and test datasets.
- [ ] Identify stable/candidate using immutable versions or artifact digests.
- [ ] Capture baseline request rate, error rate, latency, and resource usage.
- [ ] Define distinct semantics and justified thresholds for startup/readiness/liveness probes.
- [ ] Configure fault injection with TTLs and kill switches.
- [ ] Prepare traffic generators with representative caller groups and payload classes.

### Startup and Readiness

- [ ] Measure startup duration until first startup probe pass.
- [ ] Measure duration from startup to Ready and Available.
- [ ] Test slow startups both under and over the probe budget.
- [ ] Test continuous readiness failure and readiness flapping.
- [ ] Verify NotReady Pods are removed from ready traffic endpoints.
- [ ] Verify readiness failures do not restart containers.
- [ ] Test liveness failures separately and confirm expected restarts.
- [ ] Verify `minReadySeconds` and progress deadlines.

### Load and Rollout

- [ ] Run baseline, ramp-up, spike, sustained, soak, mixed workload, and recovery profiles.
- [ ] Identify the concurrency threshold where errors start.
- [ ] Track p50/p95/p99, 5xx, timeouts, throttling, CPU/memory, and downstream health.
- [ ] Segment metrics by version, route, region, and caller group.
- [ ] Test Recreate, Rolling Update, Blue-Green, and Canary under the same fault profile.
- [ ] Record desired traffic vs. observed traffic share.
- [ ] Verify hold/abort/rollback or roll-forward behavior against guardrails.

### Closure

- [ ] Disable fault injection and verify test configs are removed.
- [ ] Verify queues, connection pools, and resource usage return to baseline.
- [ ] Archive timelines, artifacts, test profiles, metric windows, and decision records.
- [ ] Document test limitations, sample counts, and untested scenarios.
- [ ] Declare a strategy compliant only when controller states, traffic behavior, and business metrics align.

Simulating slow startups, readiness failures, and load-dependent bugs exposes gaps that standard smoke tests miss. Inject controllable faults, decouple startup/readiness/liveness checks, ramp load stepwise, and tag all results by executed version. Compare how Recreate, Rolling Update, Blue-Green, and Canary contain impact; promote only when Pods are stable, observed traffic matches plan, telemetry is reliable, and both technical and business guardrails pass.
