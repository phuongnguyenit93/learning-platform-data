# Comprehensive Practice

## Simulating Slow Startup and Failed Readiness Checks

In this lab, you deploy an application version with a longer-than-usual startup time. The application initializes its runtime, loads configuration, connects to the database, and warms up its cache before becoming ready to receive traffic. If probes are misconfigured, Kubernetes may repeatedly restart the container or keep the Pod in a NotReady state. As a result, the Deployment never completes even though the image has been pulled and the process may still be running.

The goal of this capstone is to diagnose root causes from actual state, distinguish **startupProbe**, **readinessProbe**, and **livenessProbe**, adjust configurations appropriately, and verify the rollout. You will also practice distinguishing a slow-starting yet healthy application from one that has started up but cannot serve requests.

This exercise uses a sample service named **orders-api** and a dedicated lab namespace. Illustrative commands use the Kubernetes CLI; adapt resource names and endpoints to your actual application. Perform fault injection only in a controlled test environment.

### 1. Objectives and Expected Outcomes

After this lab, you will be able to:

- Read Deployment, ReplicaSet, Pod, and container status to identify where a rollout is stalled.
- Distinguish Pod `Pending`, `ContainerCreating`, `Running/NotReady`, and `CrashLoopBackOff`.
- Explain the distinct effects of startup, readiness, and liveness probes.
- Calculate the allowed startup budget before probes conclude failure.
- Identify readiness failures caused by an unready application, a mandatory dependency, or misconfiguration.
- Design lightweight probe endpoints with timeouts that accurately reflect health contracts.
- Adjust rollouts so new versions do not eliminate all serving capacity.
- Verify that traffic routes only to Ready endpoints.
- Document the timeline, root cause, configuration changes, and post-remediation evidence.

The final outcome is not just Pods turning Ready. You must prove the rollout completes, all desired replicas operate, test requests succeed, and there are no abnormal restarts or readiness errors.

### 2. Scenario Context

The team releases **orders-api 3.8.0** to staging. The new version adds a cache initialization step and loads metadata from the database. On initial startup, the application takes roughly 140–180 seconds to complete warm-up. Only afterward does the readiness endpoint return HTTP 200.

The current manifest was built for the old version, which normally started in 20 seconds. Probe configuration does not reflect the new startup duration:

- Liveness starts checking early with a low failure threshold.
- Readiness also starts before the application finishes initialization.
- No startup probe protects the initialization phase.
- Rolling updates require preserving old capacity, yet the cluster may lack resources for surge Pods.

Initial observations:

- New Pods are created and the image pulls successfully.
- The container starts running but has not completed warm-up.
- Readiness returns HTTP 503.
- If the liveness probe also fails, the container restarts before warm-up completes.
- The Deployment fails to reach the required Available replicas within the rollout deadline.
- Old-version Pods continue serving part of the traffic if the rollout strategy retains them.

You are tasked with investigating and safely recovering the rollout. Do not assume a readiness failure is always a probe misconfiguration: it may accurately reflect that the application cannot serve yet.

### 3. Probe Model to Understand Before Investigating

The three probes serve different purposes:

| Probe | Question | On Failure | Effect |
|---|---|---|---|
| startupProbe | Has the application finished its startup phase? | After enough failures, container is restarted | Protects slow-starting apps from premature liveness checks |
| readinessProbe | Can this instance currently accept new requests? | Pod is removed from matching Service endpoints | Does not restart the container on its own |
| livenessProbe | Is the process still alive and able to make progress? | Container is restarted after failure threshold | Recovers hung or deadlocked processes |

When a container defines a `startupProbe`, Kubernetes does not run readiness or liveness probes for that container until the startup probe succeeds. This gives startup its own time budget without premature liveness kills.

Readiness failures typically do not restart containers. They prevent Pods from receiving new traffic via Service endpoints. This is the right behavior when the process is running but cannot serve requests yet.

Liveness should not depend directly on every external service. If the database is temporarily slow and liveness checks the database directly, all Pods may restart simultaneously, increasing database load and triggering a cascading failure loop. Liveness should focus on process progress; readiness evaluates mandatory dependencies for serving requests.

### 4. Preparing the Lab Environment

Use a dedicated namespace to bound scope:

~~~bash
kubectl create namespace deployment-lab
kubectl get namespace deployment-lab
~~~

Prepare:

- A lab cluster with enough resources for the old version and at least one surge Pod.
- A sample application image with startup logs and health endpoints.
- Read access to Deployments, Pods, ReplicaSets, Events, Services, and EndpointSlices.
- Permissions to update manifests in the lab namespace.
- A Service or test route to verify endpoints.
- Dashboards or commands to observe restarts, readiness, and requests.

The sample application should expose endpoints with clear semantics:

| Endpoint | Succeeds When | Should Not Check |
|---|---|---|
| /health/startup | Mandatory initialization is complete | Optional dependencies |
| /health/ready | Instance can accept requests per service contract | Heavy tasks or side-effecting transactions |
| /health/live | Process is making progress and not deadlocked | Remote dependencies or expensive queries |

If the application does not yet have three separate endpoints, determine what conditions existing endpoints represent. Never bind the same endpoint to all three probes if their semantics differ.

### 5. Recording Baseline Before Injecting Faults

Before deploying a slow-warming version, capture initial state:

~~~bash
kubectl get deployment,replicaset,pods -n deployment-lab -o wide
kubectl get service,endpointslice -n deployment-lab
kubectl rollout status deployment/orders-api -n deployment-lab --timeout=2m
~~~

Record:

- Desired replicas and Ready/Available replicas.
- Running image digest or revision.
- Restart count per container.
- Nodes/zones running the Pods.
- Typical startup duration.
- Current readiness and liveness probes.
- Baseline error rate, latency, and traffic.
- Number of endpoints advertised by the Service.

A baseline helps separate new failures from pre-existing conditions. Without a baseline, you might mistake an old restart or unrelated resource alert for the cause of the current rollout issue.

### 6. Simulating Slow Startup

In the lab, use an image/harness that supports configurable startup delay. For instance, the sample app might read **SIMULATED_STARTUP_DELAY_SECONDS** and wait before reporting startup completion.

~~~bash
kubectl set env deployment/orders-api SIMULATED_STARTUP_DELAY_SECONDS=180 -n deployment-lab
kubectl rollout status deployment/orders-api -n deployment-lab --timeout=8m
~~~

This command only works if the sample application actually supports that environment variable. Otherwise, use a lab image with equivalent behavior or a dedicated test harness. Never add artificial sleep commands into production images for testing.

Watch Pods during startup:

~~~bash
kubectl get pods -n deployment-lab -w
~~~

In another terminal:

~~~bash
kubectl get events -n deployment-lab --sort-by=.lastTimestamp
kubectl get pods -n deployment-lab -o wide
~~~

Record container start time, first probe attempt, readiness success/failure, and restarts. A timeline is critical evidence for determining whether probes gave the application sufficient time.

### 7. Reading Pod State Before Changing Probes

When a rollout stalls, inspect Deployment and Pod state:

~~~bash
kubectl describe deployment orders-api -n deployment-lab
kubectl get pods -n deployment-lab -o wide
kubectl describe pod <pod-name> -n deployment-lab
kubectl logs <pod-name> -n deployment-lab -c app --since=15m
kubectl logs <pod-name> -n deployment-lab -c app --previous --since=15m
~~~

The `--previous` flag is helpful when a container restarted and you need logs from the prior run. Replace `<pod-name>` with the actual Pod name; if the container has a different name, replace `app` accordingly.

Look for signs:

- `Unhealthy` and probe failed messages.
- `Back-off restarting failed container`.
- Readiness probe failed while restart count stays unchanged.
- Liveness probe failed or Startup probe failed.
- `FailedScheduling`, insufficient CPU/memory, or quota issues.
- `ImagePullBackOff` or secret/config mount errors.
- Logs showing initialization progressing versus hanging.
- Database connection, DNS, TLS, or authentication errors.

Do not immediately tweak timeouts upon seeing readiness 503. First determine whether the application is starting normally, unready due to a dependency, or genuinely broken.

### 8. Distinguishing Common States

| Observed State | Possible Cause | Investigation Path |
|---|---|---|
| Pod Pending | Scheduler cannot find a node, quota or resource shortage | Events, requests/limits, taints, affinity, topology spread |
| ContainerCreating | Pulling image, mounting volumes, or preparing sandbox | Events, registry, CSI/volumes, node conditions |
| Running but 0/1 Ready | Readiness not yet passing or startup probe incomplete | Probe events, app logs, readiness endpoint |
| CrashLoopBackOff | Process exiting or startup/liveness probes repeatedly failing | Previous logs, exit codes, probe thresholds |
| Pod Ready but requests fail | Weak readiness contract, broken dependency, or request bug | Smoke tests, app logs, dependency metrics |
| Deployment ProgressDeadlineExceeded | Rollout made insufficient progress within deadline | Replica status, events, capacity, readiness, and image |

`Running` only indicates the container is running according to the runtime. It does not mean the Pod is `Ready`. Likewise, `Ready` only reflects the configured readiness condition, not that every business flow works.

### 9. Calculating Allowed Startup Budget

For a startup probe, the allowed duration can be estimated as:

~~~text
T_startup ≈ initialDelaySeconds + failureThreshold × periodSeconds
~~~

This is a design estimate, not a second-accurate guarantee. Account for probe processing overhead, scheduling, and real startup variance.

Example:

- Observed startup duration: 140–180 seconds.
- `initialDelaySeconds`: 0.
- `periodSeconds`: 10.
- `failureThreshold`: 30.
- Approximate startup budget: 300 seconds.

This budget gives the application up to roughly 5 minutes to start slowly before the startup probe declares failure. If startup still fails beyond the threshold, investigate the root cause instead of endlessly raising thresholds.

Choose budgets from actual startup distributions, including cold starts, busy nodes, cache warm-ups, and dependency load. Using p95/p99 is far more meaningful than picking a single fastest measurement.

### 10. Configuring Probes for Slow-Starting Applications

The Deployment example below illustrates separating the three probes while preserving capacity during a rolling update:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api
  namespace: deployment-lab
spec:
  replicas: 3
  minReadySeconds: 10
  progressDeadlineSeconds: 600
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxUnavailable: 0
      maxSurge: 1
  selector:
    matchLabels:
      app: orders-api
  template:
    metadata:
      labels:
        app: orders-api
    spec:
      containers:
        - name: app
          image: registry.example.internal/orders-api@sha256:0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef
          ports:
            - name: http
              containerPort: 8080
          startupProbe:
            httpGet:
              path: /health/startup
              port: http
            periodSeconds: 10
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
~~~

This manifest is only an example. Substitute your application's image, digest, port, and endpoints. Probes must be tested against real application behavior; never copy thresholds into production without measuring startup and failure modes.

In this example:

- The startup probe allows up to roughly 5 minutes for initialization to finish.
- Readiness checks ability to serve requests after startup succeeds.
- Liveness checks that the process is alive and making progress.
- `maxUnavailable: 0` keeps existing replicas running while new Pods are not yet Ready.
- `maxSurge: 1` allows creating one additional Pod to roll out without immediately reducing serving replicas.
- `minReadySeconds: 10` requires a Pod to stay Ready before counting as Available.
- `progressDeadlineSeconds: 600` limits how long the Deployment waits for progress before reporting stalled rollout.

`maxSurge: 1` requires extra capacity. If the cluster has no free resources, the new Pod may stay Pending and the rollout will still stall. Thus, probe tuning does not replace capacity planning.

### 11. What Should Readiness Check?

Readiness answers: "If a new request is sent to this instance right now, can it serve according to the service contract?"

It should check:

- Mandatory initialization is complete.
- Required configurations and secrets are loaded.
- Connection pools or mandatory dependencies are ready.
- Instance is not draining or in maintenance mode.
- Internal resources needed for requests are initialized.

It should not:

- Execute heavy queries every few seconds.
- Wait on optional dependencies that do not affect core functionality.
- Use readiness to run transactions with side effects.
- Return 200 merely because the process is running.
- Return prolonged 503 due to a non-serving warning.

If the database is a mandatory dependency for handling requests, readiness can perform a lightweight connectivity check with a timeout. If analytics or an email provider is optional, their outage should not automatically pull all Pods out of traffic.

### 12. What Should Liveness Check?

Liveness detects hung, deadlocked, or non-progressing processes that require a restart. The endpoint should be lightweight, fast, and avoid putting extra pressure on dependencies.

Liveness should not directly check:

- Every database query.
- All external APIs.
- Caches or brokers if the application can continue serving degraded functionality.
- Network operations susceptible to cluster-wide slowdowns.

If the database is temporarily unavailable and liveness fails on every Pod, Kubernetes may restart all containers simultaneously. That wipes connection pools, spikes startup load, and worsens the outage. Readiness can remove instances from traffic during a dependency outage; liveness should only restart a process when there are signs the process cannot recover on its own.

### 13. Analyzing Three Variations of the Incident

**Variant A — Slow Startup That Eventually Succeeds**

- Logs show initialization progressing.
- Startup endpoint does not succeed during the first 150 seconds.
- Container does not crash unless killed by liveness restarts.
- After warm-up, startup succeeds and readiness transitions to Ready.

Resolution: add or tune the startup probe to match actual startup time; keep readiness and liveness separate.

**Variant B — Startup Completes Yet Readiness Still Fails**

- Startup probe succeeds.
- Process stays running and liveness passes.
- Readiness continues returning 503.
- Logs may show database authentication failures, DNS failures, or unresolved secrets.

Resolution: investigate dependencies and configuration. Raising `failureThreshold` will not fix wrong credentials or blocked networks.

**Variant C — Flapping Readiness**

- Pod alternates between Ready and NotReady.
- Endpoint may time out because the probe timeout is too short or the readiness check is too heavy.
- Dependency flaps or connection pools exhaust.
- Endpoint list churns continuously, causing unstable traffic distribution.

Resolution: check readiness handler latency, timeouts, dependency metrics, and status caching. Do not relax probes just to mask real instability.

### 14. Fault Injection for Readiness Failure

If the lab app supports simulation flags, you can trigger a readiness failure after startup completes:

~~~bash
kubectl set env deployment/orders-api READINESS_SIMULATED_FAILURE=true -n deployment-lab
kubectl rollout status deployment/orders-api -n deployment-lab --timeout=8m
kubectl get pods -n deployment-lab -w
~~~

The environment variable only works if the test harness is built to read it. If unavailable, use a dedicated lab build or a test dependency that causes readiness to fail in a controlled way.

Observe:

- Does the startup probe succeed?
- Does the container stay `Running`?
- Does readiness fail without increasing the restart count?
- Is the Pod removed from `EndpointSlice`?
- Does the old version keep receiving traffic?
- Is the Deployment held incomplete?

Never use fault injection flags on production workloads. Never simulate failures by breaking secrets or blocking networks of a real system without an approved scope and plan.

### 15. Observing Service Endpoints and Traffic

Readiness failures must be reflected in endpoint routing. Inspect `EndpointSlice`:

~~~bash
kubectl get endpointslice -n deployment-lab -l kubernetes.io/service-name=orders-api -o wide
kubectl get service orders-api -n deployment-lab -o yaml
~~~

Verify:

- NotReady Pods are excluded from normal serving endpoints.
- Stable-version endpoints remain during the rollout.
- No separate routes or direct Pod IPs bypass readiness.
- Once readiness passes, endpoints are added within a reasonable convergence time.
- Actual traffic matches the rollout strategy and routing policy.

`EndpointSlice` proves endpoint state managed by Kubernetes; still check ingress, gateways, service meshes, or load balancers if traffic flows through those layers.

### 16. Checking Resources and Causes of Slow Startup

If startup takes longer than expected, inspect practical causes:

- CPU throttling slowing down initialization.
- Low memory limits causing garbage collection or OOM.
- Large images or slow registries extending image pull times.
- Slow volume mounts or CSI secret retrieval.
- Slow DNS/TLS handshakes or database connections.
- Migrations or cache warm-ups running synchronously during startup.
- Thread pools or connection pools waiting for resources.
- Overloaded nodes or autoscaler delays adding nodes.

Inspection commands:

~~~bash
kubectl top pods -n deployment-lab
kubectl describe node <node-name>
kubectl get events -n deployment-lab --sort-by=.lastTimestamp
kubectl logs <pod-name> -n deployment-lab -c app --since=15m
~~~

If metrics server or node read access is unavailable in the lab, document that limitation and rely on logs/events instead. Do not blame probes for slow startup when logs show the app waiting on the database or throttled on CPU.

### 17. Tuning Rollout to Preserve Capacity

Proper probes are still insufficient if the rollout strategy drops capacity too early. With `maxUnavailable: 0` and `maxSurge: 1`, the Deployment keeps old replicas until new Pods are Ready, but requires resources for the surge Pod.

Before rolling out:

- Verify nodes have CPU/memory for surge Pods.
- Check quotas, affinity, taints, and topology spread.
- Ensure readiness is not overly strict, keeping healthy Pods NotReady.
- Ensure readiness is not overly loose, sending traffic to unready Pods.
- Set `progressDeadlineSeconds` larger than expected startup and rollout time with reasonable headroom.
- Keep enough stable capacity while new Pods warm up.

Do not inflate `progressDeadlineSeconds` to hide a stalled rollout. The deadline only governs how long the Deployment waits for progress; it does not fix broken probes, dependencies, or resource shortages.

### 18. Distinguishing Probe Failures from Rollout Deadlines

`progressDeadlineSeconds` is not a probe timeout. The two mechanisms solve different problems:

- Probes determine the state of individual containers/Pods.
- The Deployment progress deadline determines whether the rollout has made sufficient progress within a time limit.

For instance, a startup probe may allow 5 minutes, while the Deployment progress deadline is only 120 seconds. The Deployment can report `ProgressDeadlineExceeded` before the startup probe exhausts its budget. Conversely, a long progress deadline does not prevent containers from restarting due to failed startup/liveness probes.

Align the design:

1. Startup budget based on startup latency.
2. Readiness behavior based on dependency/warm-up times.
3. Rollout deadline covering startup, readiness, `minReadySeconds`, and rollout steps.
4. Observation window sufficient to confirm stability before promotion.

### 19. Applying Remediation and Redeploying

After identifying the root cause, apply targeted changes. For example, for a slow yet healthy startup:

1. Add a startup probe matching the measured startup budget.
2. Keep a separate readiness endpoint solely signaling request-serving capability.
3. Keep the liveness endpoint lightweight without direct external dependency checks.
4. Verify requests/limits give the app enough resources to start.
5. Verify capacity for surge Pods.
6. Apply the manifest in the lab namespace.
7. Watch the rollout and record the new timeline.

If the cause is a readiness failure from a dependency:

1. Verify DNS, network, TLS, identity, and secret references.
2. Check whether the database/dependency service is healthy.
3. Assess whether the dependency is truly mandatory for serving requests.
4. Fix configuration or coordinate with the dependency owner.
5. Only adjust the readiness contract if current logic fails to reflect true service behavior.
6. Rerun lab tests and verify endpoints.

Never increase probe thresholds to mask broken dependencies or hung applications.

### 20. Post-Remediation Verification

After applying the updated manifest:

~~~bash
kubectl rollout status deployment/orders-api -n deployment-lab --timeout=8m
kubectl get deployment orders-api -n deployment-lab
kubectl get pods -n deployment-lab -o wide
kubectl get endpointslice -n deployment-lab -l kubernetes.io/service-name=orders-api -o wide
kubectl get events -n deployment-lab --sort-by=.lastTimestamp
~~~

Verify conditions:

- All desired replicas are Available.
- New Pods are running the exact image digest.
- Startup probes succeed within the allocated budget.
- Readiness passes once initialization and mandatory dependencies are ready.
- Liveness does not trigger restart loops.
- Restart counts stop growing abnormally.
- `EndpointSlice` contains only traffic-capable endpoints.
- No old/broken Pods continue receiving unplanned requests.
- Smoke tests return accurate responses and payloads.
- Error rate, latency, and resource saturation stay within thresholds.

If the rollout finishes yet business smoke tests fail, do not mark the release successful. Deployment success and release success are two distinct states.

### 21. Rollback in the Lab

If probe or application changes worsen the situation, halt the rollout and revert to a known stable revision. In the lab, inspect history:

~~~bash
kubectl rollout history deployment/orders-api -n deployment-lab
~~~

If the prior deployment revision is an appropriate stable version, practice rolling back:

~~~bash
kubectl rollout undo deployment/orders-api -n deployment-lab
kubectl rollout status deployment/orders-api -n deployment-lab --timeout=8m
~~~

Run rollback commands only inside the exercise's lab namespace. In GitOps systems, modify desired state in the repository or authoritative declarative source; direct imperative changes may be reconciled back by the controller.

After rolling back, re-verify artifacts, replicas, endpoints, traffic, and smoke tests. Application rollback does not automatically reverse migrations or generated data.

### 22. Timeline and Evidence to Record

Create a brief timeline for each run:

| Milestone | Evidence to Record |
|---|---|
| T0 — rollout requested | Release ID, image digest, manifest revision |
| T1 — Pod scheduled | Node, zone, Pod conditions |
| T2 — container started | Container start time and initial logs |
| T3 — first probe | Probe type, result, latency, and events |
| T4 — startup succeeded | Timestamp when startup probe succeeded |
| T5 — readiness succeeded | Timestamp when Pod was marked Ready |
| T6 — endpoint updated | `EndpointSlice` and routing state |
| T7 — rollout complete | Desired/available/updated replicas |
| T8 — post-deploy verification | Smoke tests, metrics, and business checks |

Also record restart counts, failure reasons, dependency errors, and any configuration changes between runs. Never include secrets or tokens in reports.

### 23. Extended Exercises

After completing the main scenario, perform these lab variants:

**Exercise A — Startup Exceeding Budget**

- Set simulated startup delay greater than the startup budget.
- Observe startup probe failures and container restarts.
- Recalculate the budget based on evidence-backed startup times.
- Identify when to investigate a hung startup instead of increasing timeouts.

**Exercise B — Mandatory Dependency Unreachable**

- Make the test dependency in the lab return errors or time out.
- Verify whether startup completes.
- Observe readiness staying NotReady while liveness keeps passing.
- Restore the dependency and verify Pods become Ready without restarting if the app supports recovery.

**Exercise C — Overly Slow Readiness Endpoint**

- Simulate a readiness handler performing an overly expensive operation.
- Observe timeouts and Ready/NotReady flapping.
- Measure handler latency, reduce work inside the probe, and move deep checks to smoke/monitoring.

**Exercise D — Insufficient Surge Capacity**

- Constrain lab resources so the surge Pod cannot schedule.
- Observe `FailedScheduling` and stalled rollout progress.
- Inspect requests/limits, quotas, topology, and node capacity.
- Restore sufficient capacity and verify the rollout resumes.

**Exercise E — Readiness Passes While Business Logic Fails**

- Use a test harness returning readiness 200 while one business flow returns the wrong result.
- Run smoke tests with payload assertions.
- Explain why readiness does not replace post-deployment verification.

### 24. Capstone Completion Criteria

The capstone is complete when all of the following evidence is present:

- [ ] Lab environment and fault injection scope are defined.
- [ ] Baselines for replicas, digest, restarts, endpoints, and health are recorded.
- [ ] Slow startup or readiness failure is reproduced.
- [ ] Failing probe and its impact are identified.
- [ ] Readiness failure is distinguished from container restarts.
- [ ] Startup budget is calculated and probe parameters are explained.
- [ ] Manifest defines distinct startup/readiness/liveness semantics.
- [ ] Rollout strategy preserves sufficient capacity while new Pods start.
- [ ] Endpoints and traffic route requests only to Ready Pods.
- [ ] Rollout reaches desired replica count.
- [ ] Smoke tests and post-deployment verification pass.
- [ ] No restart loops, probe flapping, or unresolved dependency errors remain.
- [ ] Timeline, root cause, changes, and post-remediation evidence are documented.
- [ ] If rolled back, actual post-rollback state is verified.

### 25. Self-Assessment Questions

1. Why might a Pod in `Running` state still receive no traffic?
2. Does a failed readiness probe restart a container? Explain.
3. What scenario does a startup probe protect slow-starting apps from?
4. Why should liveness not directly check every external dependency?
5. With a p95 startup latency of 160 seconds, what additional evidence would you gather before choosing a startup budget?
6. What happens if `progressDeadlineSeconds` is shorter than the startup budget?
7. Why can `maxUnavailable: 0` still result in a stalled rollout?
8. When readiness flaps continuously, should you inspect the probe handler or dependencies first?
9. Why does a health endpoint returning 200 not prove a release succeeded?
10. After a rollback, which components must be verified besides the main Deployment?

### 26. Evaluation Rubric

| Criterion | Passing | Needs Improvement |
|---|---|---|
| Diagnosis | Uses events, logs, Pod conditions, and timeline to find root cause | Blindly raises timeouts or restarts Pods without finding cause |
| Probe understanding | Properly separates startup, readiness, and liveness | Uses one endpoint/threshold for all probes without semantics |
| Rollout design | Preserves capacity, sizes surge and deadlines reasonably | Ignores resources or replaces stable replicas prematurely |
| Traffic verification | Reconciles `EndpointSlice`/routing and smoke tests | Looks only at Pod Ready or rollout command output |
| Recovery | Executes rollback/fix and verifies actual state | Treats exit code 0 as proof of recovery |
| Evidence | Includes digest, timeline, metrics, logs, and test results | Report merely states "fixed, works fine" |

### 27. Operational Checklist When Readiness Fails

- [ ] Identify Pod, container, node, and release digest.
- [ ] Read Pod conditions, events, and restart count.
- [ ] Distinguish startup, readiness, and liveness failures.
- [ ] Read current logs and `--previous` container logs if restarted.
- [ ] Verify whether initialization is progressing or hung.
- [ ] Check config, secrets, identity, and mandatory dependencies.
- [ ] Check CPU/memory, throttling, OOM, and scheduling.
- [ ] Measure actual startup time before tuning probes.
- [ ] Check `EndpointSlice`, gateway, and traffic routing.
- [ ] Preserve stable capacity while investigating.
- [ ] Change only one targeted group of parameters at a time.
- [ ] Rerun rollout and post-deployment verification.
- [ ] Document timeline, root cause, actions, and results.

### Conclusion

Slow startup and failed readiness are related states, yet not synonymous. Startup probes protect initialization; readiness determines whether an instance can accept requests; liveness detects non-progressing processes. Accurate diagnosis combines Pod conditions, events, logs, resources, dependencies, and endpoint routing. After tuning probes and rollouts, verify every replica, `EndpointSlice`, traffic path, smoke test, and metric. A single successful rollout command is not enough; the capstone is complete only when actual state and application behavior satisfy all defined criteria.
