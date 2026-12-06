# Handling a Failed Batch Without Widening the Blast Radius

> **Lesson scope:** Rolling Update in the **DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY** module. This lesson teaches how to identify a failing batch of new Pods, halt further expansion, preserve stable-version capacity, isolate affected traffic, investigate root causes, and recover safely on Kubernetes. The focus is on containing incident blast radius before deciding whether to roll back or continue releasing.

## 1. Why Can a Failed Batch Spread?

Rolling Update replaces Pods in batches while old and new versions may coexist. Its goal is to keep the service running during a release. However, if the new Pod batch has a bug, continuing to spin up more Pods of that version can increase failed requests, erode serving capacity, or overload shared dependencies.

Consider a `checkout` service with 10 `v1` replicas. The team releases `v2` configured to add at most 2 extra Pods and tolerate at most 1 unavailable old Pod:

~~~text
Before rollout:
  v1: [1][2][3][4][5][6][7][8][9][10]   10 healthy Pods

Rollout starts:
  v1: [1][2][3][4][5][6][7][8][9][10]
  v2: [A][B]                              max 2 surge Pods

If A is not Ready:
  v1: [1][2][3][4][5][6][7][8][9][10]
  v2: [A failing][B starting]

If rollout continues uncontrolled:
  more v2 Pods with the same bug may be created,
  impacting traffic or resources on a much larger scale.
~~~

Kubernetes Deployments limit surge Pods and unavailable Pods, yet those limits do not automatically detect every business logic bug. A Pod can report Ready while miscalculating prices, returning wrong payloads, or calling downstream services with invalid payloads. If a Service selects both `v1` and `v2` Pods, requests can route to any matching Ready Pod.

Therefore, when a failing batch is detected, answer four questions:

1. **Where is the failure?** Did Pods fail to start, fail readiness, fail business logic after becoming Ready, suffer misconfiguration, or hit dependency issues?
2. **How far has it spread?** How many new Pods exist, how many old Pods were removed, and which requests hit the broken version?
3. **How do we stop it from spreading?** Pause rollout progression, keep traffic on the old version, remove the broken version from request paths, or shed dependency load.
4. **Which recovery path applies?** Fix the root cause and continue, roll back, or forward-fix when data prevents reverting to the old version.

The guiding principle is to keep the incident as small as possible, preserve evidence, and bring the service under control before introducing further changes.

## 2. Understanding Rolling Update Mechanics Correctly

### 2.1. Which Limits Govern Deployment Pod Replacement?

A Kubernetes Deployment uses the `RollingUpdate` strategy to spin up a new ReplicaSet and scale down the old ReplicaSet. Two parameters are central:

- **maxSurge:** number of Pods allowed above the desired replica count during rollout.
- **maxUnavailable:** maximum number of Pods allowed below the desired replica count that the Deployment tolerates during rollout.

Example:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: checkout
spec:
  replicas: 10
  minReadySeconds: 15
  progressDeadlineSeconds: 300
  revisionHistoryLimit: 8
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 2
      maxUnavailable: 1
  selector:
    matchLabels:
      app: checkout
  template:
    metadata:
      labels:
        app: checkout
        version: v2
    spec:
      containers:
        - name: checkout
          image: registry.example.com/checkout:v2
          ports:
            - name: http
              containerPort: 8080
          readinessProbe:
            httpGet:
              path: /readyz
              port: http
            periodSeconds: 5
            failureThreshold: 3
          resources:
            requests:
              cpu: 200m
              memory: 256Mi
            limits:
              memory: 768Mi
~~~

With 10 replicas, this configuration allows at most 12 Pods during rollout and at most 1 unavailable Pod under Deployment limits. These are orchestration limits, not a guarantee of 9 healthy request-serving Pods at all times: app bugs, node failures, dependencies, or bad readiness probes can leave fewer working backends.

When percentages are used, Kubernetes rounds **maxSurge up** and **maxUnavailable down**. For example, 25% on 10 replicas yields 3 surge Pods and 2 unavailable Pods.

### 2.2. Deployments Have No Fixed "Batch Size" Concept

When operations teams say "a batch," they usually mean the group of Pods created or replaced in one stage. A Deployment controls progression via surge, availability, and ReplicaSet status; it does not necessarily roll out in user-defined fixed-size waves.

The number of new Pods appearing concurrently depends on:

- desired replicas;
- `maxSurge` and `maxUnavailable`;
- whether new Pods schedule, start, and turn Ready;
- `minReadySeconds`;
- cluster resources, quotas, and autoscaling;
- old Pod states and progress conditions.

Thus, during an incident, inspect actual Pod/ReplicaSet counts rather than assuming every wave has identical size.

### 2.3. Why Readiness Matters

A Deployment counts a new Pod as Available only after it is Ready and satisfies `minReadySeconds`. Unready Pods are not published by Services as normal ready endpoints in EndpointSlices. If new Pods fail readiness, the rollout can block once surge capacity is exhausted or old Pods cannot be scaled down further.

However, readiness is only as useful as its real request-handling check. If `/readyz` always returns 200 even when the checkout flow is broken, the Deployment still marks the Pod Ready and traffic keeps arriving.

Combine readiness with smoke tests, per-version metrics, synthetic checks, and business validations.

## 3. Classifying Symptoms of a Failed Batch

Not every anomaly calls for rollback. Distinguish startup, health, business logic, and dependency failures to choose the right response.

| Symptom | Possible cause | Impact to assess |
| --- | --- | --- |
| Pod Pending | Insufficient CPU/memory, quota, node selector, volume, or IPs | New Pods cannot start; rollout stalls |
| ImagePullBackOff | Wrong image/tag/digest, registry auth, or network | No `v2` containers running |
| CrashLoopBackOff | App crash, bad config, missing Secret, failed migration | Pods restart repeatedly |
| Readiness probe fail | App not ready, wrong path/port, essential dependency disconnected | Pods receive no traffic; rollout slows |
| Liveness probe fail | Hung process or overly sensitive probe | Container restarts, risking crash loops |
| Pod Ready but 5xx rises | Runtime bug, routing error, code path, or dependency failure | Live requests fail |
| Pod Ready but latency rises | Slow queries, CPU throttling, connection pool, or downstream | SLO degrades |
| Wrong business metrics | Broken `v2` logic, serialization, or incompatible data | Severe impact despite HTTP 200 |
| DB connections / queue lag rise | New version raises load or changes access patterns | Impacts `v1` and other services too |
| Errors isolated to one zone/node | Node, network, volume, or zonal config issue | Risk of topology-concentrated outage |

### Distinguishing Two Special Cases

**Case A — Pod `v2` is not Ready:** the Service typically does not route new requests to it. If `maxUnavailable` and `maxSurge` are configured sensibly, healthy `v1` Pods can keep serving while the rollout blocks. Still verify actual endpoint counts and capacity.

**Case B — Pod `v2` is Ready but misbehaving:** the Service can route requests to broken Pods. Pausing the rollout does not remove Ready Pods from the Service. Use feature flags, traffic management, or version isolation to stop requests from reaching those Pods, and assess any data impact already incurred.

This distinction dictates containment. Never assume "once the rollout is paused, users can no longer hit the broken build."

## 4. Initial Response: Stop Expansion and Preserve State

When signals show a new batch failing, act in this sequence.

### 4.1. Confirm and Capture Context

- Record release ID, Deployment, namespace, image digest, revision, and start time.
- Identify old/new ReplicaSets, Ready/Available Pod counts, restarts, and affected nodes/zones.
- Record traffic split, error rate, latency, queue lag, and business metrics per version.
- Collect events, logs, traces, and probe details before Pods are replaced or deleted.
- Identify which requests `v2` Pods handled and whether they wrote data or caused side effects.

Do not delete failing Pods before gathering needed evidence. Deleting Pods destroys local logs, state, and crash clues, and the ReplicaSet will spin up replacement Pods that repeat the failure.

### 4.2. Pause Rollout

Halt Deployment progression:

~~~bash
kubectl -n production rollout pause deployment/checkout
kubectl -n production get deployment checkout
kubectl -n production rollout status deployment/checkout
~~~

Pausing stops the Deployment from advancing the active rollout template while the team investigates. Existing Pods keep running; in-flight requests, health probes, autoscaling, and other controllers remain active. Pause **does not** block traffic, stop the application, or isolate failing Pods from the Service.

If `v2` Pods are Ready with business bugs, add traffic containment steps. If `v2` Pods are not Ready and hold no endpoints, pausing preserves the current Pod set for inspection without removing more old Pods.

### 4.3. Preserve Stable-Version Capacity

- Do not manually scale down healthy `v1` ReplicaSet replicas.
- Do not raise `maxUnavailable` just to "push the rollout through."
- Do not bulk-delete old Pods to free resources without understanding state.
- Check remaining Ready endpoint counts and load capacity.
- To shed load, apply tested rate limits, queue backpressure, or traffic controls.

The Deployment controller owns ReplicaSet scaling. Manually scaling child ReplicaSets while a Deployment manages them causes controller overrides and unpredictable capacity. Make changes through the Deployment or your organization's rollout tool.

### 4.4. Assess Impact Before Proceeding

A failing batch may not affect users if Pods never became Ready. Conversely, a single misbehaving Ready Pod can corrupt critical transactions. Evaluate impact by requests and data, not just Pod count.

Mandatory questions:

- How many `v1` and `v2` endpoints are currently in EndpointSlices?
- Are requests actually routing to `v2` Pods?
- Which version shows changed error rates or latency?
- Was bad data written, bad messages emitted, or background work duplicated?
- Are shared dependencies overloaded by `v2`?
- Can `v2` be isolated while retaining enough `v1` capacity?

## 5. Isolating Traffic When New Pods Stay Ready

This is the step most often missed in Rolling Update incident handling. Normally, a Service selects Pods via a shared label such as `app: checkout`. When both `v1` and `v2` ReplicaSets have Ready Pods with that label, both can receive traffic.

### 5.1. Why Pause Is Not Enough

~~~text
Deployment rollout paused
       |
       +---- v1 Pod Ready  ──┐
       |                    ├── Service ── Client
       +---- v2 Pod Ready  ──┘
             but buggy logic
~~~

Pause stops replacement progress. It changes neither the Service selector nor Pod readiness. As long as `v2` remains Ready, requests can keep reaching `v2`.

### 5.2. Containment Options

| Option | When suitable | Conditions and risks |
| --- | --- | --- |
| Disable feature flag | Bug sits in a new feature with an independent kill switch | Confirm the flag truly disables side effects |
| Weight routing back to stable | Gateway, Ingress, service mesh, or cloud LB supports version routing | Requires separate Services/backends and telemetry confirming traffic shift |
| Shift Service selector to stable | Pods carry stable version labels and stable group has sufficient capacity | Changing selectors shifts the entire backend; verify EndpointSlices |
| Temporarily close route / maintenance | Severe bug with no safe isolation | Causes downtime, yet protects data and users |
| Rate limit / circuit breaker | Dependencies are overloaded or errors respond to load shedding | Does not substitute for code rollback if data logic is wrong |

Never patch Pod labels arbitrarily to strip them from a Service selector; the ReplicaSet will see missing selector matches and launch replacement Pods, worsening chaos. Nor should you rely on manually deleting endpoints, as controllers reconcile them from Pods and selectors.

### 5.3. Example of Version-Split Backend Services

If the system was prepared with versioned backend labels, stable and candidate Services can be separated:

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: checkout-stable
  namespace: production
spec:
  selector:
    app: checkout
    version: v1
  ports:
    - port: 80
      targetPort: 8080
---
apiVersion: v1
kind: Service
metadata:
  name: checkout-candidate
  namespace: production
spec:
  selector:
    app: checkout
    version: v2
  ports:
    - port: 80
      targetPort: 8080
~~~

This requires the two ReplicaSets' Pod templates to actually carry `version: v1` and `version: v2` labels, plus a routing layer selecting which Service receives traffic. In many basic Rolling Update setups, the public Service only selects `app: checkout`; separate routing mechanics must be prepared before release to split traffic by version.

Do not apply the YAML above blindly to an existing Deployment if selectors, labels, or Gateways were not designed for it. Changing selectors mid-incident can leave a Service with zero endpoints and cause an outage.

### 5.4. Verify Containment

After shifting traffic or disabling a feature:

~~~bash
kubectl -n production get endpointslices \
  -l kubernetes.io/service-name=checkout-stable
kubectl -n production get endpointslices \
  -l kubernetes.io/service-name=checkout-candidate
kubectl -n production get pods -l app=checkout -o wide
~~~

Combine access logs, per-version metrics, or traces to confirm new requests no longer hit the broken group. EndpointSlices show advertised backends, not whether existing connections closed; factor in keep-alive, streaming, and connection draining.

## 6. Diagnosing Root Cause Without Increasing Impact

Once progression and traffic are controlled, investigate in layers.

### 6.1. Deployment and ReplicaSet Status

~~~bash
kubectl -n production get deployment checkout -o wide
kubectl -n production describe deployment checkout
kubectl -n production get replicasets -l app=checkout
kubectl -n production rollout history deployment/checkout
kubectl -n production get pods -l app=checkout -o wide
~~~

Cross-check:

- desired, updated, ready, available, and unavailable replicas;
- revisions of new and old ReplicaSets;
- images of each ReplicaSet;
- `Progressing` and `Available` conditions, reasons, and messages;
- how many `v1` Pods are still serving;
- whether failing Pods cluster on a troubled node or zone.

### 6.2. Events, Describe, and Logs

~~~bash
kubectl -n production describe pod POD_NAME
kubectl -n production logs POD_NAME --all-containers=true
kubectl -n production logs POD_NAME --all-containers=true --previous
kubectl -n production get events --sort-by=.lastTimestamp
~~~

Use `--previous` when a container restarted and prior logs are needed. Avoid pasting tokens, passwords, connection strings, or personal data into incident reports.

### 6.3. Checking Readiness and Resources

- Do probe paths/ports match the container?
- Is startup slower than startup thresholds?
- Is CPU throttling occurring; was memory OOMKilled?
- Are Pods Pending because requests exceed capacity?
- Do nodes show DiskPressure, MemoryPressure, or networking issues?
- Are PVCs/volume mounts working?
- Are Pods concentrated in one zone or on one node?

If failure stems from insufficient capacity, rolling back can relieve pressure if `v2` demands more resources, though node/cluster capacity still needs inspection. Do not simply raise `maxSurge`; higher surge can exhaust cluster resources and impact unrelated workloads.

### 6.4. Checking Dependencies and Business Outcomes

- DB connection pools, query latency, lock waits, and errors.
- Cache hit rates, evictions, serialization, and key versions.
- Queue lag, retries, dead-letter queues, and message schemas.
- Downstream API timeouts, circuit breakers, and retry storms.
- Error rates, latency, and success rates per version.
- Business outcomes such as payments, order creation, logins, and message processing.

If `v2` triggers excessive retries, it can overload the DB or downstreams and cause `v1` to start failing too. At that point the incident is no longer confined to `v2` Pods; shed dependency pressure and verify cross-version impact before moving forward.

## 7. Deciding: Continue, Hold, Fix, or Roll Back?

With evidence in hand, pick a clear path. Never leave a rollout paused indefinitely with no owner or review deadline.

| Decision | When to choose | Action |
| --- | --- | --- |
| **HOLD** | Insufficient samples, incomplete telemetry, or unclear cause while service remains under control | Maintain rollout and traffic split; investigate within a timebox |
| **RESUME** | Root cause fixed, new build re-verified, and guardrails pass | Resume rollout and monitor step by step |
| **FORWARD FIX** | Bug can be fixed safely in new build and rollback is unsuitable or unnecessary | Apply fixed template, verify, and proceed via workflow |
| **ABORT / ROLLBACK** | New version causes severe impact or cannot be fixed within limits | Halt expansion, shift traffic to stable, restore template |
| **MITIGATE** | Fault originates in shared dependency or infrastructure | Shed load, trip circuit breakers, coordinate dependency recovery |

### HOLD

HOLD fits when more data is required. For example, one `v2` Pod is unready due to a slow image pull while `v1` retains sufficient capacity, or error rate nudges up without enough samples. Hold the rollout, observe, and set a deadline for the next decision.

### RESUME

Resume only with evidence:

- Root cause identified and resolved.
- New image/config verified.
- New Pods pass startup/readiness and smoke tests.
- Traffic is in a safe state.
- SLIs and business metrics meet guardrails.
- Accountable owner approves the next step.

### FORWARD FIX

Forward fix fits when rollback is unsafe due to schema or data changes, or when a targeted code/config fix resolves the issue without adding risk. Update the template in a controlled way and keep traffic containment active until the fix passes conditions.

### ABORT / ROLLBACK

Choose this when errors are severe, data is corrupted, security is affected, or recovery cannot meet RTO. Before rolling back, confirm the old version can read data and messages produced by the new version.

## 8. Controlled Rolling Update Rollback

### 8.1. Check Revisions Before Rolling Back

~~~bash
kubectl -n production rollout history deployment/checkout
kubectl -n production rollout history deployment/checkout --revision=REVISION
~~~

Confirm the target revision is a known-good build with the right image/config and compatibility with the current schema.

### 8.2. Resuming and Rolling Back While Deployment Is Paused

A paused Deployment cannot perform a rollback via `kubectl rollout undo` while paused. Avoid letting the controller accidentally continue rolling out the broken version.

A controlled method is applying the known-good manifest to the Pod template while the Deployment remains paused, then resuming so the controller rolls out the good template:

~~~bash
# Deployment is paused and known-good manifest is verified
kubectl -n production apply -f checkout-known-good.yaml

# Confirm current template points to known-good artifact/config
kubectl -n production get deployment checkout \
  -o jsonpath='{.spec.template.spec.containers[*].image}{"\n"}'

# Resume so controller applies the restored template
kubectl -n production rollout resume deployment/checkout

# Monitor recovery progress
kubectl -n production rollout status deployment/checkout --timeout=300s
~~~

The `checkout-known-good.yaml` manifest must be a complete, verified definition retaining the intended replicas, selectors, probes, resources, and settings. Changing only the image while the bug lives in a ConfigMap, Secret reference, or other Pod template field will not resolve the root cause.

Another option is resuming and immediately running `kubectl rollout undo` per a tested runbook. Because resuming can briefly let the controller advance before `undo` lands, account for races and rely only on rehearsed procedures—never improvise in production.

### 8.3. Post-Rollback Verification

- Latest ReplicaSet runs the good template.
- Newly created `v1` Pods reach Ready/Available.
- EndpointSlices contain full stable endpoints.
- New traffic no longer reaches the broken build.
- Error rates, latency, and business metrics return to acceptable bands.
- DB, queues, caches, and downstreams show no lingering `v2` impact.
- Data is reconciled; transactions or messages generated during the failure are handled.

Rollback is not complete just because the CLI command succeeds. Verify live requests and business outcomes.

## 9. Limits of maxSurge, maxUnavailable, and PDBs

### 9.1. Choosing Limits to Reduce Blast Radius

For a 10-replica service, a conservative configuration could be:

~~~yaml
replicas: 10
strategy:
  type: RollingUpdate
  rollingUpdate:
    maxSurge: 1
    maxUnavailable: 0
minReadySeconds: 30
progressDeadlineSeconds: 300
~~~

Meaning:

- At most one surge Pod is allowed.
- The Deployment is not permitted to proactively drop Available Pods below desired replicas during rollout.
- New Pods must stay Ready for 30 seconds before being counted Available.
- If no progress occurs within the deadline, the Deployment can report `ProgressDeadlineExceeded`.

This slows rollout speed and requires extra resources for the surge Pod. It does not guarantee zero downtime if nodes, dependencies, or the entire old version fail. If the cluster lacks space for the surge Pod, the rollout stalls.

### 9.2. maxUnavailable Does Not Bound Every Cause of Pod Failure

`maxUnavailable` limits the Deployment's rollout behavior. It does not guard against node failures, post-Ready application crashes, dependency outages, or external administrative actions. Actual serving endpoints can still fall for reasons outside the rollout controller.

### 9.3. PodDisruptionBudget Does Not Replace Rollout Strategy

A PodDisruptionBudget (PDB) regulates certain voluntary disruptions through the Eviction API, such as node drains. Do not rely on a PDB as the sole mechanism limiting ReplicaSet scaling during a Deployment rolling update. Configure `maxSurge`/`maxUnavailable` properly and understand which type of disruption is occurring.

Nor does a PDB stop Pod crashes, node failures, app bugs, or Ready Pods returning wrong results.

### 9.4. Distribution Across Zones and Nodes

To prevent a new batch of Pods from concentrating in one zone, use `topologySpreadConstraints` or appropriate anti-affinity. However, placement rules must consider resources, node counts, zones, autoscaling speed, and storage constraints.

Do not set constraints so tightly that all new Pods stay Pending. Verify scheduling before release and observe actual placement during rollout.

## 10. Data Compatibility When a Batch Has Already Served

A batch of `v2` Pods may have served requests and written data before the bug was spotted. Reverting code to `v1` does not automatically undo those writes.

### 10.1. Compatibility Matrix

| Component | What to verify |
| --- | --- |
| Database schema | Can `v1` still read/write the schema and data created by `v2`? |
| API contract | Do `v1` producers/consumers understand `v2` requests/responses? |
| Event/message | Do emitted messages use a schema current consumers can parse? |
| Cache/session | Are serialization, keys, and tokens compatible? |
| Queue/job | Are jobs mid-flight or could side effects duplicate? |
| Feature flag | Does turning off the flag completely stop new behavior and new-format writes? |
| File/object storage | Can the old version read files written in the new format? |

### 10.2. Expand – Migrate – Contract

- **Expand:** add new schema structures backward-compatibly.
- **Migrate:** move data with checkpoints, idempotency, and retry support.
- **Observe:** reconcile data, errors, and consumers.
- **Contract:** remove old structures only after the rollback window closes.

If a bug corrupted data, stop further writes along the broken path, preserve evidence, and execute an approved repair/compensation procedure. Never run ad-hoc reverse migrations without understanding actual stored data.

## 11. Kubernetes Practice: Simulating a Failed Batch

### Objectives

- Observe Rolling Update with surge/unavailable limits.
- Simulate new Pods failing readiness.
- Pause a rollout and preserve the `v1` group.
- Distinguish readiness failures from business-logic errors on Ready Pods.
- Recover with a good manifest and verify traffic.

### Lab Prerequisites

- Test Kubernetes cluster and `kubectl`.
- Namespace `demo-rolling`.
- Demo application exposing `/readyz`, `/healthz`, `/version`.
- Healthy `v1` image, normal `v2` image, and a lab-specific faulty `v2` image.
- Service selecting `app: checkout` plus per-version dashboards/logs.
- Never run fault simulations in production.

### Lab A — `v2` Pod Not Ready

1. Deploy 5 `v1` replicas with `maxSurge: 1` and `maxUnavailable: 0`.
2. Verify all 5 Pods are Ready and the Service has full endpoints.
3. Update the image to a readiness-failing `v2`.
4. Observe the Deployment creating a new Pod that fails to become Available.
5. Confirm `v1` Pods keep serving and the rollout stops scaling down `v1` when availability limits forbid it.
6. Pause the rollout, gather describe/logs/events, and diagnose the cause.
7. Update the template back to the known-good `v1` manifest while paused, then resume.
8. Watch recovery complete and confirm all endpoints belong to the stable version.

### Lab B — `v2` Pod Ready but Business Logic Fails

1. Use a lab `v2` image whose readiness succeeds while a business endpoint returns wrong results.
2. Start a rolling update and verify the `v2` Pod turns Ready.
3. Observe the Service routing requests to both `v1` and `v2` due to the shared selector.
4. Pause the rollout; verify requests can still reach the Ready `v2` Pod.
5. Use a prepared feature flag or version-based routing to stop requests hitting `v2`.
6. Inspect per-version metrics and reconcile test data.
7. Choose rollback or forward fix based on data compatibility.
8. Confirm new requests no longer reach the faulty build.

### Lab C — Testing Capacity Limits

1. Configure an environment with quota enough for 5 Pods but insufficient for a sixth surge Pod.
2. Set `maxSurge: 1`, `maxUnavailable: 0`.
3. Start the rollout and watch the new Pod stay Pending.
4. Inspect quotas, resource requests, node capacity, and events.
5. Do not lower `maxUnavailable` arbitrarily; evaluate adding capacity or revising the release plan.
6. Record how long the rollout remained blocked and any impact on other workloads.

### Lab Log

| Timestamp | Revision | v1 Ready | v2 Ready | Traffic to v2 | Decision | Evidence |
| --- | --- | ---: | ---: | --- | --- | --- |
| Baseline | v1 | 5 | 0 | No | GO | Endpoints, SLIs |
| Rollout | v2 | 5 | 0 | No | HOLD | Readiness fail |
| Containment | v2 | 5 | 1 | Possible | Pause + isolate | EndpointSlice, route |
| Recovery | v1 template | 5 → stable | 0 | No | Resume/rollback | Manifest, rollout status |
| Verify | v1 | 5 | 0 | No | Complete recovery | Smoke test, metrics |

Numbers and stages in the table are lab illustrations. In practice, record exact Pod-to-ReplicaSet mappings and which version processed which requests.

## 12. Runbook for a Failed Batch

**Within the first 5 minutes (or per service response SLA):**

1. Confirm signals, release ID, revision, and error scope.
2. Pause the rollout if needed to halt progression.
3. Check Ready/Available Pods and EndpointSlices.
4. If failing Pods remain Ready, isolate traffic via prepared routing or feature flags.
5. Preserve stable Pods and avoid manual scale-downs.
6. Save logs, events, traces, metrics, and data evidence.

**During investigation:**

- Categorize the root cause: code, config, image, resources, node, dependency, or data.
- Compare `v1`/`v2` by endpoint, latency, errors, and business outcomes.
- Identify requests and side effects handled by the failing version.
- Choose HOLD, RESUME, FORWARD FIX, or ABORT.
- Assign an owner and decision deadline.

**During recovery:**

- If fixing forward: apply verified template and resume step by step.
- If rolling back: verify data compatibility, apply good template, resume controller, and monitor until stable.
- Verify EndpointSlices, live requests, and SLIs post-recovery.
- Do not delete needed ReplicaSets or artifacts before the investigation concludes.

**Post-incident:**

- Reconcile data, messages, and transactions.
- Document blast radius, time to detect, containment, recovery, and impact.
- Improve readiness checks, smoke tests, metric guardrails, and rollout policies.
- Determine why a Ready Pod caused business failures if applicable.
- Close the incident only after owners confirm service and data stability.

## 13. Common Mistakes

| Mistake | Consequence | Correct approach |
| --- | --- | --- |
| Continuing rollout because only one Pod failed | Expands faulty Pods and traffic impact | Pause, identify root cause and blast radius |
| Assuming pause blocks traffic | Ready faulty Pods keep receiving requests | Isolate traffic separately |
| Checking only Pod Running state | Misses readiness or business logic bugs | Check Ready, EndpointSlice, and SLIs |
| Repeatedly deleting failing Pods | ReplicaSet recreates them, repeating errors and destroying evidence | Keep Pods for debugging; halt progression first |
| Manually scaling down `v1` ReplicaSet | Controller fights back; unpredictable capacity | Operate via Deployment or rollout controller |
| Raising `maxUnavailable` to force rollout through | Erodes stable capacity | Keep guardrails; fix the root cause |
| Using PDB instead of `maxUnavailable` | PDB does not govern all Deployment scale-downs | Configure rolling update properly |
| Rolling back image without checking DB | Old version fails to read new data | Check schemas, events, and side effects |
| Watching aggregate metrics only | `v2` failures masked by `v1` | Split telemetry by version/cohort |
| Resuming without sufficient evidence | Controller resumes replacing Pods while bug persists | Define strict RESUME criteria |

## 14. Knowledge Self-Check

1. With 10 replicas, `maxSurge: 2`, and `maxUnavailable: 1`, what is the maximum total Pod count under rollout config?
2. Why do unready `v2` Pods normally not receive traffic via a Service?
3. Why can a Ready `v2` Pod with broken logic still corrupt requests even after pausing the Deployment?
4. Does pausing a rollout stop the application and in-flight requests?
5. When new Pods are Pending due to quota, should you immediately raise `maxUnavailable`? What must be evaluated?
6. Why should you avoid repeatedly deleting failing Pods managed by a ReplicaSet?
7. Does a PDB replace `maxUnavailable` in a Deployment RollingUpdate?
8. When a Deployment is paused, what must you remember before rolling back?
9. A faulty Pod wrote new data; which components must be checked before reverting to `v1`?
10. What evidence confirms containment and recovery succeeded?

**Answer key:** (1) maximum 12 Pods; (2) unready Pods are not advertised as normal ready endpoints; (3) the Service keeps selecting Ready Pods via selector and pause does not alter routing; (4) no, existing Pods and requests continue running; (5) check capacity, quotas, acceptable availability floor, and user impact; (6) the controller recreates replacement Pods, repeating failures and erasing evidence; (7) no, a PDB primarily regulates voluntary disruptions via the Eviction API; (8) do not run `rollout undo` while paused—restore the Pod template per runbook and then resume; (9) DB, events, queues, caches, sessions, files, and side effects; (10) EndpointSlices, traffic metrics, live requests, SLIs, data, and business outcomes.

---

**Operational principle:** when a Rolling Update batch fails, protect stable Pods, block further expansion, pinpoint affected traffic and data, and only then choose a recovery path. Pausing protects rollout progress; isolating traffic, preserving capacity, and validating business logic still require dedicated steps.
