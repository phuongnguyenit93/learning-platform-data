# Verifying the New Version Before Reopening Access

> **Lesson scope:** Recreate deployment in the **DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY** module. This lesson guides preparing an outage window, stopping the old version, deploying the new version, verifying health and business logic while users remain on a maintenance page, and only then reopening access. Hands-on examples run on Kubernetes and apply similarly to VMs, container services, or cloud load balancers.

## 1. What Does Recreate Solve?

Recreate is a version replacement strategy following the order **stop the old version first, then create the new version**. With a Kubernetes Deployment, when the Pod template changes and the strategy is `Recreate`, the Deployment controller scales down the old ReplicaSet's Pod group before scaling up the new Pod group. During the transition, the service may have no ready application backends remaining.

Example: a checkout service has three v1 Pods. When releasing v2:

~~~text
Before release:
  Client → Service → [v1] [v1] [v1]

Start Recreate:
  Client → Service → [stopping v1] [stopping v1] [stopping v1]

Initialize v2:
  Client → Service → [v2 starting] [v2 starting] [v2 starting]

Verification:
  Users       → Maintenance page
  Engineers   → Candidate endpoint → [v2 Ready] → smoke test

Reopen access:
  Client → Service / Gateway → [v2] [v2] [v2]
~~~

The key point of this lesson is that **Pod Ready does not mean user access should be reopened yet**. Readiness probes only verify readiness conditions declared by the application. Before ending maintenance, the team still needs to verify the returned version, business flows, dependencies, permissions, metrics, and data constraints.

Recreate suits systems that accept planned downtime, applications needing to avoid running two versions concurrently, or simple environments that do not need two parallel generations of Pods. It usually requires fewer overlapping resources than Rolling Update with surge or Blue-Green, trading off against an outage duration and a blast radius that can encompass all users.

## 2. Lifecycle of a Recreate Deployment

A controlled release should have clear phases:

1. **Preparation:** finalize artifacts, maintenance window, accountable owners, capacity checks, backups, and data compatibility.
2. **Close access:** switch the Gateway/load balancer to maintenance or a notice page; stop accepting new work and drain in-flight requests.
3. **Record old state:** save image digest, revision, configuration, replica count, metrics, and data state for comparison.
4. **Execute Recreate:** update the Pod template; the controller stops v1 Pods before creating v2 Pods.
5. **Wait for startup and health:** monitor scheduling, image pull, startup probes, readiness, restarts, and endpoints.
6. **Verify application:** run smoke tests, synthetic tests, dependency checks, and critical business flows through an internal candidate path.
7. **Decision:** if all gates pass, route public traffic to v2; if not, keep maintenance active and investigate or roll back.
8. **Reopen and monitor:** open access, inspect live requests, error rate, latency, and business metrics during an observation window.
9. **Close release:** document logs, hand over, and release old artifacts/resources only after the rollback retention window expires.

~~~text
                    PRE-FLIGHT
                        |
                        v
               Enable maintenance mode
                        |
                        v
                Drain old requests
                        |
                        v
             Recreate: stop v1 Pods
                        |
                        v
              Create & start v2 Pods
                        |
                        v
                Pod Ready + Endpoint
                        |
                        v
               Smoke test / verification
                   /          \
                FAIL          PASS
                 |              |
                 v              v
          Keep maintenance   Open public route
          Investigate/rollback     |
                 |                 v
                 +----------> Monitor production
                                   |
                                   v
                               COMPLETE
~~~

Do not treat the steps as a blind script. If a severe data error or security issue is detected, stop immediately and trigger the appropriate incident process.

## 3. Preparing Before Closing Access

### 3.1. Lock Down Release Scope

Before scheduling, confirm:

- Affected service, namespace/cluster, environment, region, and user groups.
- Current and target versions, immutable image digest, commit, or release ID.
- Configuration changes, Secrets, certificates, permissions, network policies, and feature flags.
- Expected maintenance duration, maximum allowed duration, and who holds authority to proceed or roll back.
- Related APIs, jobs, queue consumers, scheduled tasks, and downstream systems.
- Notification channels and user guidance if downtime affects business operations.

Distinguish expected maintenance duration from recovery commitments. Estimates must include Pod stop time, image pull, application startup, permitted migrations, smoke tests, and route reopening.

### 3.2. Verify Artifacts and Configuration

- The v2 image has been built, scanned, and tested in the pipeline.
- Registry is reachable from the cluster; image digest matches the approved build.
- ConfigMaps, Secrets, environment variables, and certificates are present and match the environment.
- Resource requests/limits, service accounts, ports, volume mounts, and permissions have been reviewed.
- v1 artifacts and corresponding configuration exist for recovery.
- Do not rely on mutable tags like `latest` as the sole basis for rollback.

### 3.3. Check Infrastructure and Dependencies

- Nodes have enough CPU, memory, ephemeral storage, and Pod capacity to create all new replicas.
- Quotas, IPs, volumes, registry, DNS, network, and load balancers are healthy.
- Databases, caches, queues, identity providers, and downstream services are healthy.
- No concurrent incidents or other changes elevate risk.
- Required Kubernetes/cloud permissions and backup administrative access paths exist.

Even though Recreate does not require running two Pod generations simultaneously, capacity must still suffice to create all new Pods. If the application needs heavy resources during startup or cache warm-up, low capacity can prolong downtime.

### 3.4. Data Compatibility and Background Tasks

This is the most critical condition for rollback. Recreate prevents v1 and v2 from running concurrently inside the Deployment, but does not stop other systems from reading/writing the same data.

Verify:

- Are migrations compatible with the old version if rollback is needed?
- Does data written by v2 use a format v1 can understand?
- Can new messages in queues be processed by old consumers?
- Have cache keys, sessions, tokens, or serialization formats changed?
- Can running jobs be safely stopped, resumed, or rerun without duplicate side effects?
- Can in-flight transactions be completed, reconciled, or compensated?

Prefer the **Expand → Migrate → Contract** model: expand schemas compatibly first, convert data in stages, and drop old structures only after rollback is no longer needed. If a migration is destructive or irreversible, an approved forward-fix or data-restore plan is required; do not assume `rollout undo` reverses the DB.

### 3.5. Define RTO and Downtime Acceptance Criteria

- **RTO (Recovery Time Objective):** target time to restore the service after an outage.
- **RPO (Recovery Point Objective):** maximum acceptable data loss in an incident.

For example, a team might set targets to restore service within 10 minutes and lose zero confirmed transactions. This is only an example: actual RTO/RPO must be confirmed by the service owner and business owner based on architecture and recovery capabilities.

Do not calculate RTO solely from container startup time. Actual RTO includes failure detection, decision-making, recovery execution, data verification, and confirming successful requests.

## 4. Safely Closing Access Before Recreate

### 4.1. Why Is a Maintenance Gate Needed?

When v1 Pods are stopped, the Service may have no healthy endpoints left. If users keep sending requests, they may hit connection errors, 503s, or timeouts. Therefore, close or redirect public traffic before starting Recreate.

This can be done by:

- Gateway/Ingress switching routes to a maintenance page.
- Load balancer shifting targets to a maintenance page or standby backend.
- API gateway returning a maintenance status code with clear content and retry guidance.
- Pausing new job intake at schedulers/queue producers per runbook.
- For internal systems, clearly announcing stop and reopen times.

Do not rely solely on a Service running out of endpoints as your maintenance mechanism. When no backend exists, user-facing behavior depends on the Gateway, Ingress, load balancer, and client; it may show confusing errors instead of a controlled maintenance notice.

### 4.2. Draining In-Flight Requests and Tasks

Before stopping Pods:

1. Stop accepting new requests or put the system into maintenance.
2. Allow in-flight requests to complete within the defined deadline.
3. Stop pulling new work from queues/schedulers.
4. Wait for workers to finish or hand over tasks per application design.
5. Confirm no critical transactions remain in an indeterminate state.
6. Only then begin replacing Pods.

Kubernetes applications should handle SIGTERM, set an appropriate `terminationGracePeriodSeconds`, and implement graceful shutdown logic. A `preStop` hook can assist draining in some cases, but does not replace the application actively stopping new work and closing connections cleanly.

For WebSockets, gRPC streaming, or long-lived connections, define a policy for notifying clients to reconnect, draining, or capping duration. Not all connections disappear immediately when a Pod enters terminating state.

## 5. Kubernetes Configuration for Recreate

### 5.1. Deployment with Recreate Strategy

The example below assumes the checkout app exposes `/startupz`, `/healthz`, `/readyz`, and `/version` endpoints. Images are placeholders and must be replaced with built, tested images.

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: checkout
  namespace: demo-recreate
spec:
  replicas: 3
  revisionHistoryLimit: 5
  minReadySeconds: 10
  progressDeadlineSeconds: 300
  strategy:
    type: Recreate
  selector:
    matchLabels:
      app: checkout
  template:
    metadata:
      labels:
        app: checkout
        release: v2
    spec:
      terminationGracePeriodSeconds: 45
      containers:
        - name: checkout
          image: registry.example.com/checkout:v2
          ports:
            - name: http
              containerPort: 8080
          startupProbe:
            httpGet:
              path: /startupz
              port: http
            periodSeconds: 5
            failureThreshold: 24
          readinessProbe:
            httpGet:
              path: /readyz
              port: http
            periodSeconds: 5
            failureThreshold: 3
          livenessProbe:
            httpGet:
              path: /healthz
              port: http
            periodSeconds: 10
            failureThreshold: 3
          resources:
            requests:
              cpu: 200m
              memory: 256Mi
            limits:
              memory: 768Mi
~~~

Meaning of key fields:

- `strategy.type: Recreate`: stops Pods of the old ReplicaSet before creating Pods from the new template.
- `replicas: 3`: desired Pod count after deployment.
- `revisionHistoryLimit: 5`: retains several old ReplicaSets for history viewing and rollback; not a data backup.
- `minReadySeconds: 10`: Pods must remain Ready for enough time before being counted as Available.
- `progressDeadlineSeconds: 300`: progress tracking time limit; exceeding it can trigger `ProgressDeadlineExceeded` but does not auto-rollback.
- `startupProbe`: gives the application time to boot before applying liveness/readiness.
- `readinessProbe`: determines whether the Pod can receive traffic via the Service.
- `livenessProbe`: detects a stuck container needing restart; should not be used to check every external dependency.
- `terminationGracePeriodSeconds`: duration the application is allowed for orderly shutdown.

With Recreate, do not use `maxSurge` and `maxUnavailable` as RollingUpdate parameters. If you want to create a new Pod group concurrently for testing while the old group still serves, that is a different deployment model and must be designed explicitly.

### 5.2. Separating Public Service and Candidate Service

To verify the new version before reopening public traffic, you can label Pods by release and use a separate internal Service for the candidate.

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: checkout-public
  namespace: demo-recreate
spec:
  selector:
    app: checkout
    release: v1
  ports:
    - name: http
      port: 80
      targetPort: http
---
apiVersion: v1
kind: Service
metadata:
  name: checkout-candidate
  namespace: demo-recreate
spec:
  type: ClusterIP
  selector:
    app: checkout
    release: v2
  ports:
    - name: http
      port: 80
      targetPort: http
~~~

This pattern must be deployed alongside the prepared Gateway/Ingress maintenance mechanism:

- The public route currently points to `checkout-public`, and the Gateway is configured to serve maintenance during the change window.
- `checkout-candidate` is used strictly internally for engineers to test the new version.
- During Recreate, v1 Pods are stopped, so `checkout-public` temporarily has no v1 endpoints.
- New v2 Pods carry label `release: v2`; when Ready, `checkout-candidate` gains endpoints for smoke testing.
- Only after verification passes is `checkout-public`'s selector switched to v2 and maintenance disabled.

Service selectors are Pod-selection mechanisms, not weighted routing tools. The two Services in this example serve to isolate public traffic from candidate traffic; ensure the Gateway actually holds the public route in maintenance before stopping v1.

### 5.3. Note on Deployment Selector

In this example, the Deployment's selector only selects `app: checkout`, while the `release` label sits on the Pod template to distinguish Services. When updating the Pod template from v1 to v2, the Deployment selector stays unchanged. Do not modify a Deployment's `spec.selector` after creation because this field is immutable in current Kubernetes versions.

## 6. Step-by-Step Deployment Execution

### Step 1 — Record Pre-Release State

~~~bash
kubectl create namespace demo-recreate

kubectl -n demo-recreate get deployment,replicaset,pod,service
kubectl -n demo-recreate rollout history deployment/checkout
kubectl -n demo-recreate get deployment checkout -o wide
kubectl -n demo-recreate get endpointslices
kubectl -n demo-recreate get events --sort-by=.lastTimestamp
~~~

The namespace only needs to be created once. Before starting, verify the v1 Deployment and Services are created, three v1 Pods are Ready, the public route is serving v1, and the candidate Service has no endpoints yet.

Save the image, revision, replicas, timestamp, baseline metrics, and dependency status. If using GitOps or CI/CD, record the commit and release ID rather than relying solely on terminal output.

### Step 2 — Enable Maintenance and Drain

Execute according to the environment's Gateway/Ingress/load balancer mechanism. Confirm from a client perspective that users see the maintenance notice, new requests no longer hit checkout v1, and critical requests/jobs have drained or been handed over.

This step is platform-dependent. No single generic Kubernetes command enables maintenance identically across all Ingress controllers or cloud load balancers.

### Step 3 — Apply the v2 Pod Template

Save the reviewed v2 Deployment manifest in the repository/release artifacts, then apply:

~~~bash
kubectl -n demo-recreate apply -f checkout-deployment-v2.yaml
kubectl -n demo-recreate rollout status deployment/checkout --timeout=300s
kubectl -n demo-recreate get pods -l app=checkout -w
~~~

When the template changes, the Recreate Deployment stops old Pods before creating new Pods. Watch states to verify:

- Old Pods are terminating/terminated.
- The new ReplicaSet is created.
- New Pods are scheduled and pull the image successfully.
- Startup probes succeed.
- Readiness passes and Available replicas advance toward 3.
- No CrashLoopBackOff, OOMKilled, ImagePullBackOff, or repeated probe failures appear.

If image pull fails, nodes lack resources, or the app fails to start, downtime may lengthen. Keep maintenance enabled throughout the investigation.

### Step 4 — Verify Candidate Endpoints

~~~bash
kubectl -n demo-recreate get pods -l app=checkout,release=v2
kubectl -n demo-recreate get endpointslices \
  -l kubernetes.io/service-name=checkout-candidate
kubectl -n demo-recreate describe service checkout-candidate
~~~

The expected result is that the candidate Service has endpoints pointing to Ready v2 Pods. If endpoints are empty, do not open the public route. Check selectors, Pod labels, readiness, and port/targetPort.

### Step 5 — Smoke Test via Candidate

You can port-forward the candidate Service from an operator workstation:

~~~bash
kubectl -n demo-recreate port-forward service/checkout-candidate 18080:80
~~~

In another terminal, call the endpoints:

~~~bash
curl.exe -i http://127.0.0.1:18080/readyz
curl.exe -i http://127.0.0.1:18080/version
~~~

The `curl.exe` command fits Windows PowerShell; on Linux/macOS, use `curl`. Verify `/version` returns v2 or the expected build ID.

Smoke tests should cover:

- Health endpoints returning success codes and accurate bodies.
- Application loading configuration and Secrets properly.
- Authentication and authorization working correctly.
- Safe reading/writing of a test record without unintended side effects.
- Connections to database, cache, and essential dependencies.
- Key APIs returning responses matching the expected schema.
- Queue producers/consumers operating per policy with no duplicate processing.
- Logs, metrics, and traces carrying version/release labels for correlation.

Smoke tests should be small, repeatable, and include cleanup. Do not run live payments, send real emails, or create irreversible transactions just to verify an endpoint works.

### Step 6 — Decide to Reopen Access

Open public traffic only when the following conditions pass:

| Condition | Required Evidence |
| --- | --- |
| New Pods healthy | Desired/Ready/Available replicas met; no abnormal restarts |
| Candidate endpoints | EndpointSlice contains Ready v2 endpoints |
| Exact version | `/version` or metadata returns the expected release ID |
| Health and dependencies | Readiness, smoke tests, and dependency checks pass |
| Business logic | Critical flows and test data return accurate results |
| Observability | Dashboards, logs, alerts, and metrics are active |
| Data | Migrations and rollback compatibility confirmed |
| Decision | Service owner/release owner approves opening access |

Once met, switch the public Service selector to release v2:

~~~bash
kubectl -n demo-recreate patch service checkout-public --type=merge \
  -p '{"spec":{"selector":{"app":"checkout","release":"v2"}}}'

kubectl -n demo-recreate get endpointslices \
  -l kubernetes.io/service-name=checkout-public
~~~

Next, switch the Gateway/Ingress/load balancer from maintenance back to the public route. Route order and operations must match the actual architecture; never open the public route before v2 endpoints are ready.

Patching the Service updates the selector in the Kubernetes API, but EndpointSlices and dataplane components need time to sync. Existing connections, DNS caches, or proxy connection pools can make cutover non-instantaneous. Verify with real requests after opening.

### Step 7 — Monitor After Reopening

During the observation window, check:

- Request rate and 4xx/5xx rates by endpoint.
- p50/p95/p99 latency, timeouts, and retries.
- Business transaction success rate.
- CPU, memory, connection pools, DB locks, and queue lag.
- Pod restarts, readiness/liveness failures, and new events.
- Logs/traces for exceptions or anomalous data.

If errors exceed thresholds, switch the Gateway back to maintenance and roll back per the runbook. Do not wait for the soak window to finish when severe data, security, or transaction errors occur.

## 7. Verifying Health Properly

### 7.1. Three Probes Have Different Roles

| Probe | Question | On Failure |
| --- | --- | --- |
| Startup | Has the application finished initial startup? | Container may be restarted if failure threshold exceeded |
| Readiness | Can the Pod handle useful requests yet? | Pod is excluded from ready Service endpoints |
| Liveness | Is the process stuck and in need of restart? | Kubelet restarts container |

Readiness should check loaded configuration, opened listeners, and truly mandatory request dependencies. However, probes must not run heavy queries or overload the DB every few seconds. Liveness should not fail just because an external dependency briefly drops; if all Pods restart together, the outage can worsen.

### 7.2. Ready Does Not Mean All Business Logic Is Correct

A Pod can be Ready yet still:

- Return incorrect prices or taxes.
- Have authorization bugs on a subset of endpoints.
- Fail to read a type of legacy record.
- Emit messages with the wrong schema.
- Hit bugs that only appear under load or with warmed caches.
- Have high latency on an endpoint rarely hit by readiness.

Therefore, multi-layer verification is needed: health checks, synthetic requests, business tests, metrics, and logs. With Recreate, the team can test the candidate while the public route remains closed; that is a major operational benefit of separating candidate endpoints from the public route.

### 7.3. Detecting a Stalled Rollout

Common symptoms:

| Symptom | Possible Cause | Where to Check |
| --- | --- | --- |
| Pod Pending | Insufficient CPU/memory, quota, node affinity, volumes | `describe pod`, events, quota, and node capacity |
| ImagePullBackOff | Wrong tag/digest, registry auth, network | Image reference, imagePullSecret, and registry |
| CrashLoopBackOff | App crash, bad config, missing Secret, migration error | Container logs, previous logs, config, and events |
| Readiness fail | Wrong endpoint, dependency unready, app not done loading | Probe path/port, logs, and readiness condition |
| Empty candidate endpoints | Mismatched selector or Pod not Ready | Pod labels, Service selector, EndpointSlice |
| ProgressDeadlineExceeded | Deployment made no progress within deadline | Deployment conditions, events, Pod status |

Useful commands:

~~~bash
kubectl -n demo-recreate describe deployment checkout
kubectl -n demo-recreate describe pods -l app=checkout
kubectl -n demo-recreate logs deployment/checkout --all-containers=true
kubectl -n demo-recreate get events --sort-by=.lastTimestamp
kubectl -n demo-recreate rollout status deployment/checkout --timeout=300s
~~~

If logs from a recently restarted container are needed, run `kubectl logs POD_NAME --previous` after identifying the specific Pod. Never print Secrets or sensitive data into logs while investigating.

## 8. Rollback When the New Version Fails Verification

### 8.1. When Must You Roll Back?

- v2 Pods fail to start or cannot achieve readiness within the time limit.
- Smoke tests fail on core functionality.
- Dependencies or databases are severely impacted.
- Business metrics are wrong, data is lost/duplicated, or authorization fails.
- The new version cannot serve within the agreed RTO.
- Insufficient evidence exists to reopen access and issues cannot be fixed within the maintenance window.

Keep maintenance enabled until the recovered version has been verified. Do not reopen access solely because v1 Pods are Running; endpoints and business logic must be verified.

### 8.2. Rollback Workflow

1. Keep the public route in maintenance.
2. Save logs, events, metrics, image digest, revision, and failure timestamp.
3. Check how far v2 migrations/data changes progressed.
4. Confirm v1 remains compatible with schemas, messages, caches, and new data.
5. If safe, roll back the Deployment to the previous revision.
6. Wait for v1 Pods to be Ready/Available; verify v1 candidate endpoints.
7. Run smoke tests and business reconciliation.
8. Switch the public Service back to release v1, then disable maintenance.
9. Monitor and record recovery outcomes.

Example commands:

~~~bash
# View history to identify the previous revision
kubectl -n demo-recreate rollout history deployment/checkout

# Run only after confirming data-compatible rollback
kubectl -n demo-recreate rollout undo deployment/checkout

# Watch until the old version recovers
kubectl -n demo-recreate rollout status deployment/checkout --timeout=300s
kubectl -n demo-recreate get pods -l app=checkout
~~~

After rolling back, the Pod template and release label revert to the previous revision (e.g., v1). If the candidate Service is selecting release v2, patch the candidate selector back to v1 to verify the recovered version:

~~~bash
kubectl -n demo-recreate patch service checkout-candidate --type=merge \
  -p '{"spec":{"selector":{"app":"checkout","release":"v1"}}}'

kubectl -n demo-recreate get endpointslices \
  -l kubernetes.io/service-name=checkout-candidate
~~~

After verifying v1, switch the public Service back to v1:

~~~bash
kubectl -n demo-recreate patch service checkout-public --type=merge \
  -p '{"spec":{"selector":{"app":"checkout","release":"v1"}}}'
~~~

Only after public v1 endpoints are healthy and smoke tests pass should Gateway/Ingress exit maintenance.

### 8.3. When Should You Not Roll Back the Application?

If v2 executed a destructive migration or wrote data that v1 cannot read, rolling back the image can worsen failures. Choose one of the prepared alternatives instead:

- **Forward fix:** patch v2 to restore compatibility and functionality.
- **Data repair/compensation:** repair data or compensate transactions per approved procedure.
- **Restore:** restore a backup/PITR per RPO/RTO, understanding data generated after the backup timestamp.
- **Reverse migration:** execute only if pre-designed, tested, and proven safe; never ad-lib a reverse migration command mid-incident.

Kubernetes rollback only changes Pod templates/ReplicaSets. It does not automatically revert databases, emitted messages, emails, payment transactions, or external service side effects.

## 9. Managing Data and Background Tasks in Recreate

### 9.1. Expand – Migrate – Contract

Suppose v2 renames column `customer_name` to `display_name`:

1. **Expand:** add `display_name` while keeping `customer_name`; ensure v1 continues working.
2. **Migrate:** v2 reads data using compatibility rules; backfill old rows to the new column with checkpoints and safe idempotent reruns.
3. **Observe:** reconcile row counts, null counts, conversion errors, and business results.
4. **Contract:** drop `customer_name` only in a later release after the rollback window to v1 expires.

With Recreate, v1 and v2 do not serve concurrently inside the Deployment during replacement, yet compatibility remains essential for rollback and for other services sharing the DB.

### 9.2. Queues, Schedulers, and Workers

Before stopping:

- Pause producers or job creation schedules if required by the runbook.
- Wait for workers to finish in-flight messages or let visibility timeouts/leases expire per design.
- Use idempotency keys to prevent duplicate processing on retries.
- Check dead-letter queues and pending message counts.
- Ensure v2 can read unprocessed messages created by v1.
- After reopening, monitor queue lag and retry rates.

Do not scale up v2 workers while leaving v1 workers processing the same queue without coordination. Recreate reduces the risk of two worker versions running concurrently, but does not guarantee exactly-once message processing by itself.

## 10. Comparing Recreate with Other Strategies

| Criterion | Recreate | Rolling Update | Blue-Green | Canary |
| --- | --- | --- | --- | --- |
| Replacement method | Stop old then create new | Replace Pods in batches | Two environments coexist, switch route | Gradually shift traffic to new version |
| Downtime | Can be significant during stop/startup | Can be near-zero with enough replicas and readiness | Can be near-zero if routes and backends ready | Can be near-zero if routes stable |
| Overlapping resources | Low within Deployment | Moderate, by surge | High, often nearly two environments | Moderate to high depending on Canary |
| Blast radius | Can affect all users upon reopening | Grows gradually with replaced Pods | Can be wide on route cutover | Initially limited by cohort/percentage |
| Pre-traffic verification | Needs separate maintenance/candidate path | Can test new Pods via readiness and tests | Can test Green separately | Tested via small traffic slice and metrics |
| Rollback | May need to stop v2 then bring v1 back up | Roll Pods back to previous revision | Switch route back to old environment | Set Canary weight to 0 |
| Best fit | Downtime acceptable, no concurrent runs needed | Versions compatible with each other | Need fast cutover and sufficient capacity | Have telemetry and cohort-based routing |

Recreate is reasonable when simplifying operations and accepting an outage window. If zero interruption is mandatory, evaluate Rolling Update, Blue-Green, or Canary and assess capacity, compatibility, and routing capabilities accordingly.

## 11. Practice Lab: Verifying v2 Before Opening the Public Route

### Objectives

- Configure a Deployment with Recreate.
- Maintain maintenance mode during Pod replacement.
- Confirm candidate endpoints point only to Ready v2 Pods.
- Run smoke tests before opening the public route.
- Simulate readiness failure and perform a safe rollback.

### Lab Prerequisites

- A test Kubernetes cluster and `kubectl`.
- v1/v2 images of a demo app with health/version endpoints.
- Namespace `demo-recreate`.
- Gateway/Ingress or simulated maintenance mechanism.
- Deployment, `checkout-public`, and `checkout-candidate` following the lesson's templates.
- Do not run this lab in production without an approved release process.

### Lab A — Successful Release

1. Deploy v1 and confirm 3 Pods Ready and public Service has v1 endpoints.
2. Send baseline requests and record version, error rate, and latency.
3. Enable maintenance at Gateway/Ingress; confirm clients receive the maintenance page.
4. Drain requests and background tasks per runbook.
5. Apply the v2 Deployment with `strategy.type: Recreate`.
6. Watch old Pods stop and new Pods start; confirm v1 and v2 do not coexist in the Deployment during transition.
7. Confirm the candidate Service has Ready v2 endpoints.
8. Port-forward candidate, verify health, version, dependencies, and test business flows.
9. Patch the public Service selector to v2; confirm EndpointSlice updates.
10. Take Gateway/Ingress out of maintenance, send live requests, and monitor metrics.

**Results to record:** maintenance start time, when v1 Pods terminated, when v2 Pods became Ready, smoke test duration, route open time, total downtime, and post-open request results.

### Lab B — Readiness Failure

1. Use a test image whose readiness endpoint returns errors or misconfigure the probe in the lab environment.
2. Enable maintenance and start Recreate.
3. Observe new Pods failing Ready and candidate Service having no ready endpoints.
4. Confirm the public route remains in maintenance.
5. Inspect events, logs, and Deployment conditions to identify the root cause.
6. If unfixable within limits, verify v1 data compatibility and roll back.
7. Wait for v1 Ready, switch candidate selector back to v1, run smoke tests, and only then open the public route.

**Results to record:** readiness failure root cause, time to detection, rollback duration, data state, and when service resumed.

### Lab C — Data Compatibility Check

1. Prepare a schema-expansion migration that retains old fields.
2. Deploy v2 and write a test record using the new format.
3. Verify v1 can read that record in the test environment.
4. Roll back to v1 and re-verify the record.
5. Document fields/messages/caches that must remain compatible throughout the rollback retention period.

Do not run destructive migrations on real data in this lab. The goal is to prove rollback capability before a production release.

### Lab Log Template

| Milestone | State | Ready Pods | Public Route | Candidate | Evidence |
| --- | --- | ---: | --- | --- | --- |
| Baseline | v1 stable | 3 | v1 | — | Health, version, metrics |
| Maintenance | Access closed | 3 or draining | Maintenance | — | Client receives notice |
| Recreate | Replacing Pods | 0 → 3 | Maintenance | v2 starting | Pods/events |
| Validation | Verifying | 3 | Maintenance | v2 | Smoke tests, dependencies |
| Open | Resumed serving | 3 | v2 | v2 | Live requests, SLI |
| Soak | Monitoring | 3 | v2 | v2 | Errors, latency, business |

If rollback occurs, also record milestones for v2 failure, undo start, v1 Ready, candidate test pass, and public route reopen.

## 12. Abbreviated Runbook for Production Deployment

**Before maintenance window**

- Confirm release ID, artifact digest, configuration, and decision-maker.
- Check cluster, capacity, dependencies, backups, and data compatibility.
- Verify health probes, candidate Service, maintenance route, and rollback.
- Confirm RTO/RPO, downtime window, and user notifications.

**Start**

- Enable maintenance, verify from client side.
- Drain requests, queues, and jobs per plan.
- Record old state and begin Recreate.
- Monitor Pods, events, image pull, probes, and EndpointSlices.

**Verify**

- Wait for all new replicas Ready/Available.
- Check candidate endpoints and version.
- Run smoke tests, synthetic tests, dependency tests, and data checks.
- Cross-check technical and business metrics.
- Record GO/NO-GO decision with approver.

**Reopen**

- Switch public selector/target to new version.
- Verify endpoints and live requests.
- Disable maintenance.
- Monitor during defined soak window.

**If failed**

- Keep maintenance active.
- Save evidence.
- Check data compatibility.
- Roll back to v1 or forward fix per runbook.
- Run smoke tests on recovered version before reopening.

**Post-release**

- Record actual downtime and compare against RTO.
- Confirm business operations and reconcile data.
- Hand over dashboards, alerts, and runbook.
- Retain old artifacts/revisions for the rollback retention period.
- Clean up resources and close release only after owner confirmation.

## 13. Common Mistakes

| Mistake | Consequence | Prevention |
| --- | --- | --- |
| Starting Recreate before enabling maintenance | Users hit errors when old Pods stop | Close public route and verify first |
| Treating Pod Running as healthy | App may not be ready for requests yet | Use startup/readiness and business checks |
| Opening public route as soon as Pod is Ready | Business or config bugs may go undetected | Use candidate endpoints and smoke tests |
| Not checking capacity | New Pods stay Pending, downtime extends | Check nodes, quotas, requests, and image pull |
| Forgetting Service selector after changing release label | Public Service has no endpoints | Verify selector and EndpointSlice before opening |
| Using liveness to check all dependencies | Mass Pod restarts when DB/network flakes | Separate readiness, liveness, and dependency monitoring |
| Rolling back image only after a destructive migration | Old version cannot read data | Expand–Migrate–Contract and compatibility checks |
| Not draining queues/jobs | Tasks aborted or processed twice | Graceful shutdown, idempotency, and reconciliation |
| Opening route and clearing maintenance without watching | Production bugs aren't caught early | Smoke test via public path and soak window |
| Deleting old revisions too early | Losing ability to roll back app | Retain revisions/artifacts per policy |

## 14. Knowledge Self-Check

1. A Kubernetes Deployment uses `strategy.type: Recreate`. In what order does the controller replace old and new Pods?
2. Why is it necessary to enable maintenance before starting Recreate?
3. v2 Pods are Ready, but the payment smoke test fails. What state should the public route remain in?
4. The candidate Service has selector `release: v2` but EndpointSlice is empty. What should you check?
5. Why can't `progressDeadlineSeconds` replace a rollback procedure?
6. When can rolling back an image cause severe data errors?
7. Why must queues and in-flight requests be drained before stopping Pods?
8. After patching the public Service to v2, why must live requests still be verified?
9. If v2 fails to become Ready and RTO is nearly exhausted, what conditions does the team need before rolling back to v1?
10. When is it permissible to turn off maintenance and mark the release complete?

**Reference answers:** (1) stops Pods belonging to the old ReplicaSet first, then creates new Pods; (2) prevents users from sending requests during a period with no healthy backends; (3) keep maintenance active, investigate or roll back; (4) Pod labels, selector, readiness, port, and targetPort; (5) Kubernetes reports stalled rollout progress but does not auto-rollback the Deployment; (6) when new schemas/messages/state are incompatible with v1; (7) avoids losing or duplicating tasks; (8) EndpointSlices and the dataplane need time to sync, and old connections may persist; (9) confirm data compatibility, old revision/artifact availability, and recoverability; (10) all new Pods healthy, candidate tests and business checks pass, public route points properly, and metrics stabilize over the soak window.

---

**Operational principle:** Recreate should begin only after preparing the downtime window, maintenance gate, recovery artifacts, and data conditions. Keep public traffic closed while replacing Pods and verifying the candidate; reopen only when evidence confirms the new version is healthy, functionally correct, and safe to operate.
