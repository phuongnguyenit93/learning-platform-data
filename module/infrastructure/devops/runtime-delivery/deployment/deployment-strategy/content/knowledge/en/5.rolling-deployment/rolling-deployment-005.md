# Waiting for Startup, Warm-Up, and Readiness Before Replacing the Next Batch

**Chapter: Rolling Deployment**

This lesson belongs to the `DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY` service. During a Rolling Update, Kubernetes replaces Pods in batches. To prevent any batch from excessively degrading serving capacity, operations teams must govern startup duration, application warm-up, readiness, and the moment the Deployment is allowed to scale down old Pods.

A new Pod in the `Running` state is not guaranteed to serve requests yet. A Pod that is already `Ready` is not guaranteed to be stable under load either. This lesson clarifies how to coordinate `startupProbe`, `readinessProbe`, and `minReadySeconds` with `maxSurge` and `maxUnavailable` to wait for the new version to meet all conditions before moving to the next batch.

## 1. What Stages Must a New Pod Batch Pass Through?

A Pod replacement in a Rolling Update typically goes through these stages:

1. **Created:** the Deployment controller creates a new Pod from the new revision's Pod template.
2. **Container initialization:** Kubernetes schedules the Pod, pulls the image, mounts volumes, provides configs, and starts the container.
3. **Startup:** the application loads configuration, initializes its runtime, connects to dependencies, and completes required startup steps.
4. **Warm-up:** the application populates caches, loads models, compiles code, establishes connection pools, or performs preparation tasks to reach steady performance.
5. **Readiness:** the readiness probe confirms the Pod can accept requests. Once Ready, the Pod's endpoint can be added to the Service.
6. **Stabilization:** the Pod stays continuously Ready for `minReadySeconds` so the Deployment counts it as Available.
7. **Next batch:** when the availability budget permits, the Deployment can scale down another old ReplicaSet Pod and continue the rollout.

Diagram:

~~~mermaid
flowchart TD
    A["Create new version Pod"] --> B["Schedule, pull image, mount volumes"]
    B --> C["Startup probe"]
    C -->|Not yet succeeded| C
    C -->|Succeeded| D["Application performs warm-up"]
    D --> E["Readiness probe"]
    E -->|Not ready| E
    E -->|Ready| F["Pod can receive traffic via Service"]
    F --> G["Remain Ready for minReadySeconds"]
    G -->|Lost Ready| E
    G -->|Duration met| H["Pod counted as Available"]
    H --> I["Deployment can scale down old Pod and advance next batch"]
~~~

These stages are related but not synonymous. The startup probe controls when other probes begin. Warm-up is the responsibility of the application or initialization process. Readiness controls traffic admission. `minReadySeconds` instructs the Deployment to wait longer before treating the Pod as Available.

## 2. Distinguishing Running, Ready, and Available

These three states answer three distinct questions:

| State | Meaning | Sufficient to replace old Pods? |
|---|---|---|
| Running | Pod is bound to a node and at least one container is running or starting per Pod status | No |
| Ready | Pod readiness conditions are met; Pod is eligible to join serving endpoints | Not necessarily |
| Available | Pod has been continuously Ready for at least `minReadySeconds` | Signal the Deployment uses to calculate rollout availability |

A container can be Running while the application is still loading data, has not opened its port, or has not connected to dependencies. Therefore, never use `Running` as the completion criterion for a Pod replacement step.

Readiness directly controls traffic: when the readiness probe fails, the Pod is removed from Ready endpoints of a standard Service. When the probe succeeds, the Pod can begin receiving traffic. Thus, the readiness endpoint must reflect actual request-handling capability.

Available adds a time requirement. With `minReadySeconds: 20`, a Pod must remain continuously Ready for 20 seconds before the Deployment counts it as Available. If the Pod loses Ready status during that window, the stabilization timer resets according to the new state.

**Important point:** `minReadySeconds` does not delay when the Service begins sending traffic to the Pod. A Pod can receive traffic immediately upon becoming Ready while the Deployment is still waiting for `minReadySeconds` to elapse to mark it Available. If warm-up must finish before receiving traffic, keep readiness false until warm-up completes.

## 3. Roles of startupProbe, readinessProbe, and livenessProbe

### Startup Probe: Protecting the Startup Phase

The startup probe is intended for applications that take a long time to start. When defined, Kubernetes delays running readiness and liveness probes on the container until the startup probe succeeds. This prevents liveness from prematurely concluding the application has failed during valid startup.

Example:

~~~yaml
startupProbe:
  httpGet:
    path: /startupz
    port: http
  periodSeconds: 5
  timeoutSeconds: 2
  failureThreshold: 36
~~~

With a 5-second period and a threshold of 36 failures, this configuration allows a long startup window before Kubernetes declares startup failure; actual duration also depends on timeouts, probe scheduling, and other timing fields.

The startup probe should verify that the application has completed foundational initialization. Do not use it as a substitute for readiness if the application has started up but is not yet ready to accept requests.

### Readiness Probe: The Traffic Gate

The readiness probe answers: "Can the Pod accept requests right now?"

~~~yaml
readinessProbe:
  httpGet:
    path: /readyz
    port: http
  periodSeconds: 5
  timeoutSeconds: 2
  failureThreshold: 2
  successThreshold: 1
~~~

The `/readyz` endpoint should return success only when the application has:

- Loaded required configuration.
- Initialized components needed to handle requests.
- Established required dependencies or entered an accepted degraded mode.
- Completed required pre-traffic warm-up.
- Verified it can process the types of requests the Service will send.

The readiness probe continues running throughout the Pod's lifecycle. If the application becomes temporarily overloaded or loses a required dependency, readiness can return false to temporarily stop receiving requests from the Service.

### Liveness Probe: Detecting a Stuck Process

The liveness probe checks whether the process is still functioning properly under defined criteria. If consecutive failures exceed the threshold, Kubernetes restarts the container.

~~~yaml
livenessProbe:
  httpGet:
    path: /healthz
    port: http
  periodSeconds: 10
  timeoutSeconds: 2
  failureThreshold: 3
~~~

Liveness should not check every dependency in a way that causes a database or external API outage to restart all containers simultaneously. Readiness can reflect dependencies needed to serve traffic; liveness should focus on process health issues that a restart can actually fix.

## 4. Where Should Warm-Up Be Designed?

Warm-up is the process of bringing an application from freshly started to steady-state serving performance. Kubernetes has no generic Deployment field named warm-up duration. Development teams must design warm-up for the application and wire it into readiness.

Examples:

| Warm-up task | Common implementation | Readiness condition |
|---|---|---|
| Load config and metadata | Performed during application startup | Required configuration validated |
| Initialize connection pool | Application opens and tests connections to DB or cache | Pool holds minimum connections and dependency responds as required |
| Populate cache | Fetch required data or build background cache | Cache reaches defined readiness threshold |
| Load model or rule engine | Download model, compile rules, or initialize runtime | Model/rules can process requests |
| JIT or hot compilation | Compile critical code paths or run controlled warm-up | Required operations finish and latency reaches acceptable range |
| Integration self-check | Run internal smoke checks or synthetic requests | Mandatory paths return valid results |

Three common organizational patterns:

**Approach 1 – In-app warm-up before readiness succeeds.**

The application starts, loads data, and warms caches. Meanwhile, `/readyz` returns unready. Once finished, the endpoint returns success. This fits cases where a Pod must not receive production requests before warm-up completes.

**Approach 2 – Use an init container for pre-run preparation before the main container starts.**

An init container can check dependencies, download artifacts, or prepare volumes. The application container starts only after all init containers complete. However, init containers do not replace readiness: the main application may still need initialization time afterward.

**Approach 3 – Controlled synthetic-request warm-up.**

A process inside the application or deployment pipeline calls critical paths before enabling readiness. Ensure these requests do not create real transactions, send emails, trigger payments, or produce side effects. Use test payloads or a controlled internal warm-up endpoint.

Do not hardcode an arbitrary sleep duration and assume the application is definitely ready. Startup times vary by node, load, cache state, and dependency health. Checking real state with reliable probes is safer.

## 5. Using minReadySeconds to Wait for Pod Stability

`minReadySeconds` is the minimum number of seconds a Pod must stay continuously Ready before the Deployment considers it Available. The default value is 0.

~~~yaml
spec:
  minReadySeconds: 20
  progressDeadlineSeconds: 600
~~~

Example with `minReadySeconds: 20`:

- A new Pod passes readiness at T0 and can start receiving traffic.
- Over the next 20 seconds, the Deployment does not yet count the Pod as Available.
- If readiness succeeds continuously through T0 + 20 seconds, the Pod is counted as Available.
- If the Pod loses Ready status before then, it has not met the Available condition; once Ready again, the stability timer restarts.

This window is useful when a Pod reports Ready quickly but needs extra observation time to catch delayed startup failures, unstable caches, or connections that drop shortly after initialization.

However, `minReadySeconds` does not replace the readiness probe. If readiness succeeds too early, the Pod can still receive traffic during the wait window. Configure readiness accurately first, then use `minReadySeconds` as an additional stability confirmation period.

Also avoid setting `minReadySeconds` excessively long without reason. It lengthens rollouts and can extend release windows. Base it on observed warm-up times, late-onset errors, and application stability.

## 6. Coordinating Batches with maxSurge and maxUnavailable

Rolling Update uses two parameters to bound added Pods and Pods allowed to be unavailable during a rollout:

- `maxSurge`: number of Pods above desired replicas the Deployment may create during an update.
- `maxUnavailable`: maximum number of Pods allowed to be unavailable relative to desired replicas during an update.

With easy-to-calculate integer values:

~~~yaml
replicas: 6
strategy:
  type: RollingUpdate
  rollingUpdate:
    maxSurge: 1
    maxUnavailable: 0
minReadySeconds: 20
~~~

Assuming 6 replicas:

- The Deployment can run at most 7 Pods during the rollout.
- The goal is to maintain all 6 Available Pods.
- One new Pod is created. Once Ready, it can receive traffic.
- The new Pod must remain continuously Ready for 20 seconds to count as Available.
- Because `maxUnavailable: 0`, the Deployment cannot proactively drop available Pods below 6 during the rollout.
- Once the new Pod reaches Available, the controller can scale down one old Pod, freeing surge room to create the next new Pod.
- The cycle repeats until new Pods replace all old Pods.

Illustrative batch diagram:

~~~text
Initial:       OLD OLD OLD OLD OLD OLD       (6 Pods)
Create surge:  OLD OLD OLD OLD OLD OLD NEW   (7 Pods)
Wait startup:  NEW initializing, OLD still serving
Warm-up:       NEW not Ready yet, OLD keeps serving
Readiness:     NEW Ready, starts receiving traffic
Stabilize:     NEW stays Ready for minReadySeconds
Replace batch: OLD OLD OLD OLD OLD NEW       (6 Pods)
Repeat:        create next NEW and keep checking
Complete:      NEW NEW NEW NEW NEW NEW       (6 Pods)
~~~

This is an explanatory model. Actual Pod counts and scaling sequence are orchestrated by the Deployment controller based on observed state, replica counts, surge/unavailable budgets, and availability conditions.

If `maxUnavailable` is greater than 0, the Deployment may scale down old Pods before new Pods become Available, as long as it stays within the unavailability budget. Therefore, if the goal is to wait for a new Pod to stabilize before scaling down a corresponding old Pod, setting `maxUnavailable: 0` with a small surge is easier to control.

With `replicas: 6`, `maxSurge: 1` and `maxUnavailable: 0` creates a one-Pod-at-a-time replacement rhythm. Increasing `maxSurge` to 2 allows up to two new Pods concurrently, and each must pass readiness/availability conditions before the controller frees enough capacity to continue.

When percentages are used, Kubernetes rounds `maxSurge` up and `maxUnavailable` down. When a predictable rollout cadence is needed, integers usually make capacity and availability calculations clearer for operators.

## 7. Sample Rolling Update Manifest

The full example below combines startup, readiness, liveness, stabilization time, and one-by-one Pod replacement:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: catalog-api
  namespace: staging
spec:
  replicas: 6
  revisionHistoryLimit: 5
  progressDeadlineSeconds: 600
  minReadySeconds: 20
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  selector:
    matchLabels:
      app: catalog-api
  template:
    metadata:
      labels:
        app: catalog-api
        version: "2.3.0"
    spec:
      terminationGracePeriodSeconds: 45
      containers:
        - name: api
          image: registry.example.com/catalog-api:2.3.0
          ports:
            - name: http
              containerPort: 8080
          startupProbe:
            httpGet:
              path: /startupz
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
            failureThreshold: 36
          readinessProbe:
            httpGet:
              path: /readyz
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
            failureThreshold: 2
          livenessProbe:
            httpGet:
              path: /healthz
              port: http
            periodSeconds: 10
            timeoutSeconds: 2
            failureThreshold: 3
          resources:
            requests:
              cpu: 200m
              memory: 256Mi
            limits:
              cpu: "1"
              memory: 768Mi
~~~

In this example:

- `startupProbe` gives the application a long startup window.
- The application enables readiness only after warm-up finishes.
- New Pods can receive traffic after readiness succeeds.
- `minReadySeconds: 20` requires a Pod to stay continuously Ready for 20 seconds to count as Available.
- `maxSurge: 1` limits extra Pods to one.
- `maxUnavailable: 0` instructs the Deployment to maintain full desired available Pods during the rollout.
- `terminationGracePeriodSeconds: 45` gives old Pods a controlled shutdown window.

This manifest is a staging sample. Adjust resources, probe paths, timings, and images to match the real application. The `/startupz`, `/readyz`, and `/healthz` endpoints must be properly implemented by the application.

## 8. Observing and Deciding Whether to Advance to the Next Batch

Do not look solely at Ready Pod counts. Observe both Kubernetes state and the quality of requests handled by new Pods.

| Group | Observable data | Condition to proceed |
|---|---|---|
| Startup | Scheduling time, image pull, startup probe | Pods start within expected time without repeated errors |
| Warm-up | Cache hits, connection pool, model load, CPU | Components reach steady thresholds |
| Readiness | Ready condition, probe failures | Pods remain Ready and endpoints are accurate |
| Availability | Available replicas, `minReadySeconds` duration | Available Pod count satisfies rollout budget |
| Request quality | 5xx, timeouts, p95/p99 latency | Within agreed alert thresholds |
| Resources | CPU, memory, throttling, OOM, network | No signs of abnormal saturation |
| Business | Transaction success rate, job completion | No drop relative to baseline |
| Dependencies | Database latency, queue lag, cache | Dependencies retain sufficient capacity |

Observation commands:

~~~bash
kubectl rollout status deployment/catalog-api -n staging --timeout=10m
kubectl get deployment catalog-api -n staging
kubectl describe deployment catalog-api -n staging
kubectl get pods -n staging -l app=catalog-api -L version -w
kubectl get replicasets -n staging -l app=catalog-api
kubectl get endpointslice -n staging -l kubernetes.io/service-name=catalog-api
kubectl get events -n staging --sort-by=.lastTimestamp
~~~

A new Pod being counted as Available does not mean all business metrics are healthy. Additional observation time after receiving traffic may be necessary, especially for workloads with periodic load or infrequently called paths. Understand `minReadySeconds` as a Pod-level stability condition; advancing based on business metrics may require a progressive delivery controller or additional release workflow steps.

Decision workflow:

1. Wait for new Pods to be created and started.
2. Confirm the startup probe succeeds.
3. Confirm warm-up completes and readiness turns on.
4. Watch the Pod stay Ready for `minReadySeconds`.
5. Confirm Available replicas do not fall below the allowed threshold.
6. Verify metrics and representative requests.
7. Allow advancing the next batch when all conditions pass.
8. Pause the rollout and investigate if Pods repeatedly lose Ready, errors climb, or the rollout stalls.

## 9. Handling New Pods That Fail Conditions

| Symptom | Possible cause | Remediation |
|---|---|---|
| Pod Pending | Insufficient CPU/memory, quota, nodes, or PVC not ready | Check events, requests/limits, quotas, and storage |
| ImagePullBackOff | Wrong image, registry auth, or network issue | Verify image digest, secret, and pull permissions |
| Startup probe failing | Application startup failure or timeout configured too short | Read logs, check dependencies, and tune thresholds using data |
| Readiness probe failing | Warm-up incomplete, bad config, or unresponsive dependency | Inspect readiness endpoint and application logs |
| Pod Ready then loses Ready | Application overloaded or unstable cache/dependency | Check metrics, load limits, and readiness conditions |
| Available replicas not increasing | Pods not staying Ready for `minReadySeconds` or insufficient capacity | Inspect describe Deployment, Pod conditions, and events |
| Rollout stuck for long | Probes, image, resources, or dependencies prevent new Pods from becoming available | Pause release per runbook and find root cause before further changes |
| Errors rise after new Pods take traffic | Insufficient warm-up or runtime bug in new version | Hold rollout, reduce traffic if routing supports it, or roll back |

When a rollout is blocked, `progressDeadlineSeconds` causes the Deployment to report a failed progress condition after the configured duration. Kubernetes does not automatically roll back a Deployment simply because this deadline expires. Operators must inspect status and decide to pause or roll back per the runbook.

Pause an ongoing rollout with:

~~~bash
kubectl rollout pause deployment/catalog-api -n staging
~~~

After investigating and preparing a fix, resume the rollout:

~~~bash
kubectl rollout resume deployment/catalog-api -n staging
~~~

If the previous revision must be restored:

~~~bash
kubectl rollout history deployment/catalog-api -n staging
kubectl rollout undo deployment/catalog-api -n staging
kubectl rollout status deployment/catalog-api -n staging --timeout=10m
~~~

Pause only stops the controller from progressing the active rollout change; it does not automatically shift traffic back to the old version and does not replace a rollback.

## 10. Limitations to Understand Correctly

- `minReadySeconds` is how long a Pod must remain Ready before counting as Available; it does not delay traffic once readiness succeeds.
- Readiness only controls Pod endpoints in a standard Service; it does not create weighted traffic or percentage-based traffic splitting.
- Warm-up must be implemented by the application or preparation workflow; Kubernetes does not automatically know when caches or models are warm.
- `maxUnavailable: 0` requests preserving full Available Pods during rollout, but requires surge capacity and does not prevent service failures from dependencies, node failures, or non-rollout incidents.
- `progressDeadlineSeconds` reports stalled rollout progress; it does not automatically roll back.
- `minReadySeconds` and probes only verify the signals defined. They do not replace smoke tests, metrics, logs, traces, and business checks.
- Rolling Update can run old and new versions concurrently. APIs, database schemas, and message formats must remain compatible during that phase.

## 11. Practice: Waiting for Pod Stability Before Replacing the Next Batch

Perform this in a lab or staging namespace using a service with startup, readiness, and liveness endpoints plus an observable warm-up indicator.

**Step 1 – Establish a baseline**

- Deploy the current version with 6 replicas.
- Record startup time, warm-up time, and p95 latency.
- Confirm the Service has full Ready endpoints.
- Save the current image digest and revision.

**Step 2 – Configure Rolling Update**

- Set `maxSurge: 1` and `maxUnavailable: 0`.
- Set `minReadySeconds: 20` for the exercise.
- Configure startup, readiness, and liveness probes.
- Ensure readiness succeeds only after warm-up finishes.

**Step 3 – Update the version**

- Update the image to the new version.
- Monitor old and new Pod counts.
- Record timestamps when new Pods become Running, pass startup, finish warm-up, become Ready, and become Available.
- Observe that the Deployment scales down a corresponding old Pod only when the availability budget permits.

**Step 4 – Simulate extended warm-up**

- In the lab environment, configure the new version to warm up longer than normal.
- Confirm readiness stays false during warm-up.
- Observe old Pods continuing to serve and the rollout waiting.
- Once warm-up finishes, readiness succeeds, and the Pod stays Ready for `minReadySeconds`, observe the rollout resuming.

**Step 5 – Simulate loss of readiness**

- In the lab, inject a controlled failure that causes readiness to fail before `minReadySeconds` elapses.
- Confirm the Pod is not yet counted as Available.
- Observe the Deployment retaining old Pods per the `maxUnavailable` budget.
- Restore readiness and re-observe the stabilization window.

**Step 6 – Verify or roll back**

- Verify all replicas are running the new version.
- Compare error rate, latency, CPU, memory, and business indicators against the baseline.
- If errors are detected, roll back to the old revision.
- Confirm old Pods are Ready, the Service has endpoints, and data remains compatible.

### Observation Sheet

| Item | Result to record |
|---|---|
| Replicas / maxSurge / maxUnavailable | Pod counts and rollout budget |
| Startup duration | Time from Pod creation to startup success |
| Warm-up duration | Time to populate cache, pool, or model |
| Readiness | Ready timestamp and probe failures |
| minReadySeconds | Duration Ready maintained before Available |
| Next batch | Timestamp old Pod scaled down and new Pod created |
| Availability | Available Pod count at each stage |
| Service quality | Error rate, p95/p99 latency, and business indicators |
| Rollback | Revision, recovery time, and verification results |

## 12. Completion Criteria

A rolling rollout with stabilization waits is considered satisfactory when:

- New Pods are created from the specified image and configuration.
- The startup probe passes only after application startup completes.
- Warm-up completes before readiness allows traffic.
- Readiness reflects real serving capability.
- Pods remain Ready for `minReadySeconds` before counting as Available.
- `maxSurge` and `maxUnavailable` keep available Pods within selected limits.
- Operators can observe each batch replacement and have clear stop conditions.
- Metrics, logs, and business checks confirm the new version is stable.
- Previous revisions and images are available for rollback; data remains compatible with the target recovery version.

Kubernetes provides batch orchestration and Pod availability tracking. The application provides readiness signals and proper warm-up. Operations teams combine both with service-quality observation to advance to the next batch only after the new version has demonstrated stable serving capability.
