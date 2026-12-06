# Mapping Recreate and Rolling Update to Deployment Strategies

Kubernetes Deployment provides two primary ways to replace the Pod versions it manages: **Recreate** and **RollingUpdate**. Recreate stops Pods of the old version before creating new Pods; RollingUpdate gradually scales up new Pods and scales down old Pods within availability and capacity limits. Choosing the right option directly affects downtime, reserve resource requirements, the ability to run multiple versions concurrently, and how failed rollouts are handled.

This lesson belongs to the **Kubernetes Deployment** chapter of `DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY`, a module comparing Recreate, Rolling Update, Blue-Green, and Canary by downtime, resources, and risk level. Learners will map Recreate and Rolling Update to the Deployment `strategy` field, calculate `maxSurge`/`maxUnavailable`, configure readiness and graceful shutdown, monitor rollouts, handle errors, and identify the limits of rollback on Kubernetes.

## 1. How Does a Deployment Manage Application Versions?

A Deployment is a Kubernetes workload controller commonly used to manage stateless applications. It declares desired state such as replica count, Pod template, and update policy. The Deployment controller creates and manages ReplicaSets; each time the Pod template changes, a new ReplicaSet represents a new revision.

Related components:

- **Deployment:** describes the desired state and update strategy.
- **ReplicaSet:** maintains the number of Pods corresponding to a Pod template/revision.
- **Pod:** runs the application containers.
- **Service:** provides a stable endpoint and selects Pods by label.
- **EndpointSlice:** reflects the endpoints managed by a Service.
- **Readiness probe:** indicates whether a Pod can receive traffic yet.

When the image or Pod template changes, the Deployment creates a new revision. The controller adjusts the replica count between the new and old ReplicaSets according to the declared strategy.

~~~text
Deployment: checkout-api
        |
        +-----------------------+
        |                       |
        v                       v
   ReplicaSet v1            ReplicaSet v2
   Old Pod template         New Pod template
        |                       |
      Pods                    Pods
        \                       /
         \                     /
          +---- Service -------+
                 |
           Ready endpoints
~~~

A Service typically selects Pods using a stable label such as `app=checkout-api`. During a RollingUpdate, old and new Pods can coexist; only Pods meeting the Ready condition are added to serving endpoints according to the Service configuration and routing mechanism.

Deployment is suitable for stateless applications that can run multiple interchangeable replicas. Workloads requiring stable identity, ordered startup/termination, or per-replica attached storage usually need a StatefulSet and StatefulSet-appropriate procedures—not every workload should be forced into a Deployment.

## 2. Two Strategies in the `strategy` Field

Deployment supports the field:

~~~yaml
spec:
  strategy:
    type: Recreate
~~~

or:

~~~yaml
spec:
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
~~~

If `strategy` is not declared, Deployment defaults to `RollingUpdate`. The two values of `type` mean:

| Value | How the controller replaces Pods | Key characteristics |
| --- | --- | --- |
| Recreate | Scales the old ReplicaSet down to 0 first, then creates Pods of the new version | No old/new Pod overlap phase from the same Deployment; may cause downtime |
| RollingUpdate | Scales up the new ReplicaSet and scales down the old ReplicaSet incrementally | Can keep the service operating during rollout if readiness, capacity, and compatibility are appropriate |

Recreate is not an atomic cutover for the entire system. It only controls the Pods belonging to that Deployment. Other services, regions, or independent Deployments can continue serving.

## 3. Recreate: Stopping the Old Version Before Creating the New Version

With Recreate, the Deployment controller deletes the Pods of the old ReplicaSet before creating Pods of the new revision. During the period when no Pods are ready, the Service may have no serving endpoints.

### Sequence of Operations

~~~text
Running old version
        |
        v
Scale old ReplicaSet to 0
        |
        v
Wait for old Pods to terminate
        |
        v
Create new ReplicaSet/Pods
        |
        v
Startup and warm-up
        |
        v
Readiness achieved
        |
        v
Service routes traffic to new version
~~~

### Example Recreate Configuration

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: report-worker
  namespace: analytics
spec:
  replicas: 2
  strategy:
    type: Recreate
  selector:
    matchLabels:
      app: report-worker
  template:
    metadata:
      labels:
        app: report-worker
    spec:
      terminationGracePeriodSeconds: 45
      containers:
        - name: worker
          image: registry.example.com/report-worker:v4
          imagePullPolicy: IfNotPresent
~~~

In this example, two Pods of the current version are terminated before Pods of the new version are created. If the worker is the sole component processing jobs, throughput can drop to 0 during replacement.

### When Should Recreate Be Used?

- The application cannot run two versions concurrently due to locks, singletons, or exclusive resources.
- Two versions are incompatible at the runtime layer and Pod overlap must be avoided.
- Workers must stop all old consumers before starting new consumers according to business rules.
- Test environments or low-criticality workloads that accept downtime.
- A scheduled maintenance window exists and users have been notified.

Recreate can also fit when the new version requires a synchronized restart and the system already has an external downtime-tolerance mechanism outside the Deployment. However, you must verify that the fallback mechanism actually works; Recreate itself does not maintain availability.

### Downtime and Risks of Recreate

With a single Deployment and no backup backend, the outage duration depends on:

- Time for old Pods to drain and terminate.
- Time for the scheduler to find suitable nodes for new Pods.
- Image pull time.
- Startup, initialization, and warm-up.
- Time for the readiness probe to pass.
- Time for endpoints/routing to converge.

If the application has only one replica, the service gap can be clearly visible. If it has two replicas but Recreate applies to the entire Deployment, both are still replaced under the Recreate strategy; a larger replica count does not eliminate downtime on its own.

The advantage is having no phase where old and new Pods run together in the same Deployment. This reduces some process-level version skew risks, though it does not solve database, message, cache compatibility issues or previously created side effects.

## 4. RollingUpdate: Replacing Pods Incrementally

With RollingUpdate, the Deployment controller maintains both the old and new ReplicaSets concurrently during the transition. It creates additional new Pods within the `maxSurge` limit and scales down old Pods within the `maxUnavailable` limit.

### Sequence of Operations

~~~text
Initial: 4 old Pods, 0 new Pods
        |
        v
Create new Pods within maxSurge limit
        |
        v
Wait for new Pods to become Ready and Available
        |
        v
Scale down a portion of old Pods per maxUnavailable
        |
        v
Repeat until new Pods reach desired replicas
        |
        v
Old ReplicaSet at 0, new ReplicaSet serving
~~~

The Service can serve from both old and new Pods during the same phase. This helps maintain capacity, but requires both versions to communicate with dependencies and data in a compatible manner.

### Example RollingUpdate Configuration

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: checkout-api
  namespace: checkout
spec:
  replicas: 4
  minReadySeconds: 10
  progressDeadlineSeconds: 600
  revisionHistoryLimit: 10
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
      terminationGracePeriodSeconds: 60
      containers:
        - name: api
          image: registry.example.com/checkout-api:v5
          ports:
            - name: http
              containerPort: 8080
          startupProbe:
            httpGet:
              path: /startupz
              port: http
            periodSeconds: 5
            failureThreshold: 30
          readinessProbe:
            httpGet:
              path: /readyz
              port: http
            periodSeconds: 3
            timeoutSeconds: 2
            failureThreshold: 2
          livenessProbe:
            httpGet:
              path: /livez
              port: http
            periodSeconds: 10
            timeoutSeconds: 2
            failureThreshold: 3
~~~

This is an illustrative configuration. Endpoints must be implemented by the application. Readiness should only succeed when the instance can serve requests; liveness should not be used to check every external dependency.

## 5. Understanding `maxSurge` and `maxUnavailable`

These two parameters control rollout speed and the minimum availability level the Deployment controller tries to maintain.

- **maxSurge:** maximum number of additional Pods that can be created above the desired `replicas` during a rollout.
- **maxUnavailable:** maximum number of Pods that can be in an unavailable state during a rollout compared to the desired `replicas`.

Both parameters accept integers or percentages. When using percentages:

- `maxSurge` is rounded up.
- `maxUnavailable` is rounded down.

Both `maxSurge` and `maxUnavailable` must not be set to 0 simultaneously.

### Example with 4 Replicas

Suppose:

~~~yaml
replicas: 4
strategy:
  type: RollingUpdate
  rollingUpdate:
    maxSurge: 1
    maxUnavailable: 0
~~~

Meaning:

- At most 1 Pod can be created above the 4 desired replicas, meaning up to 5 Pods belonging to the rollout can exist under the surge limit.
- The Deployment tries to maintain all 4 Available Pods.
- New Pods must be Ready and satisfy `minReadySeconds` before being counted as Available.
- Afterward, the controller can scale down old Pods and proceed to the next batch.

With `maxUnavailable` set to 0, if new Pods do not become Ready, the controller cannot continue removing old Pods in a way that reduces Available Pods below the target. The rollout may stop progressing while the old version continues serving.

### Comparing Common Configurations

| maxSurge | maxUnavailable | Impact | Suitable when |
| ---: | ---: | --- | --- |
| 1 | 0 | Creates one extra Pod, waits for the new version to become Available before scaling down the old version | Prioritizing availability, with resource headroom |
| 1 | 1 | Can add one Pod and allow one Pod to be unavailable | Wanting a faster rollout, accepting brief capacity reduction |
| 25% | 25% | Values scale automatically with `replicas`; surge rounds up, unavailable rounds down | Workloads of varying scale with tested defaults |
| 0 | 1 | Does not create Pods above `replicas`; must reduce old Pods before creating new ones | Tight resources, accepting capacity reduction |
| 2 | 0 | Can warm two new Pods in parallel while maintaining Available count | Cluster has sufficient capacity and startup can run in parallel |

Values like 0/1/25% are only examples. Choose based on replica count, startup time, node capacity, dependency budget, and load level.

### Percentage Rounding Rules

With 3 replicas and the default 25%:

- `maxSurge` = ceil(3 × 25%) = 1.
- `maxUnavailable` = floor(3 × 25%) = 0.

With 1 replica:

- `maxSurge` = ceil(1 × 25%) = 1.
- `maxUnavailable` = floor(1 × 25%) = 0.

Therefore, default RollingUpdate typically creates one new Pod before scaling down an old Pod on small workloads. However, if the cluster lacks capacity to schedule the extra Pod, the rollout can still get stuck.

## 6. Calculating Capacity Before Choosing RollingUpdate

RollingUpdate may temporarily run more Pods than the desired replica count. You need to calculate CPU, memory, ephemeral storage, network, and connections to dependencies.

Estimating the number of Pods requiring capacity:

$$
N_{peak} \approx N_{desired} + N_{maxSurge}
$$

If a Deployment has 12 replicas and `maxSurge` is 2, plan for scheduling up to 14 Pods during the rollout. Old Pods that are Terminating may continue consuming resources during the grace period, so actual resource load can briefly exceed the simple calculation.

### Capacity Is Not Only Pod Resources

Check:

- Do nodes have enough CPU/memory according to `requests`?
- Does the namespace `ResourceQuota` allow surge Pods?
- Does `LimitRange` apply unexpected default values?
- Do Pod anti-affinity/topology spread rules prevent new Pods from scheduling?
- Can the image registry handle concurrent pulls?
- Does the database have enough connections for both old and new Pods?
- Can Redis, brokers, and downstream APIs handle the increased client count?
- Can HPA increase replicas at the same time as the rollout?

A rollout might succeed in creating additional Pods yet push database connections past the limit. Calculate max connections based on the total replicas that can coexist, pool size per Pod, and other clients.

### Connection Budget Example

Suppose `checkout-api` has 12 replicas, each Pod has a maximum pool of 15 connections, and `maxSurge` is 2. During the rollout, the potential connections from this service alone are:

$$
(12 + 2) \times 15 = 210
$$

This figure excludes workers, migration jobs, admin tools, and other services. If the database only has headroom for 150 connections, the surge/pool configuration must be adjusted before the rollout.

## 7. Readiness Is Essential for a Safe RollingUpdate

The Deployment controller needs to know whether a new Pod is truly ready. If the readiness probe only checks whether the process opened an HTTP port, the Pod may receive traffic before connection pools, caches, or configuration have finished loading.

A Pod should only become Ready when:

- Required configuration and secrets have been loaded and validated.
- Connections to critical dependencies have been initialized.
- Mandatory warm-up has completed.
- The instance can handle requests per the service contract.
- It is not in a draining or failed-initialization state.

### Distinguishing the Three Probes

| Probe | Role | Misuse to avoid |
| --- | --- | --- |
| startupProbe | Gives the application time to complete initial startup | Do not use as a long-term replacement for readiness |
| readinessProbe | Determines whether the Pod can receive traffic | Do not run heavy queries or repeat full warm-up on every probe |
| livenessProbe | Detects hung/unrecoverable processes | Do not depend on every external database/API to avoid mass restarts |

`minReadySeconds` tells the Deployment that a Pod must remain Ready for at least that duration before being counted as Available. The default value is 0. It helps avoid treating a Pod that briefly flashed Ready as stable, but it does not replace soak tests or business metric checks.

### Do Not Equate Ready with a Successful Release

Ready is only a Pod-level condition. After rollout, still verify:

- Error rate and timeouts.
- p95/p99 latency.
- Traffic mix.
- CPU, memory, throttling, and connection pools.
- Database/cache/downstream health.
- Queue lag, retries, and DLQ if workers exist.
- Data correctness and critical business journeys.

## 8. Graceful Shutdown and Draining Old Pods

During RollingUpdate, old Pods are scaled down and terminated. The application must stop accepting new requests, finish in-flight requests, and close connections in an orderly manner.

A reference shutdown procedure:

1. Receive a termination signal or drain request.
2. Transition readiness to NotReady.
3. Stop accepting new requests/work.
4. Wait for in-flight requests, transactions, or messages to complete within limits.
5. Close connection pools, HTTP clients, and workers.
6. Exit the process before `terminationGracePeriodSeconds` expires.

A `preStop` lifecycle hook can be used to trigger draining, but the hook's execution time counts against the termination grace period. Design the total drain time and grace period accordingly.

EndpointSlice/load balancer propagation is not instantaneous. Requests using keep-alive, HTTP/2, gRPC, or WebSockets may still be attached to old Pods. Applications need to handle late-arriving requests and long-lived connections.

### Lifecycle Example

~~~yaml
spec:
  terminationGracePeriodSeconds: 60
  containers:
    - name: api
      lifecycle:
        preStop:
          httpGet:
            path: /drain
            port: 8080
~~~

The `/drain` endpoint is application logic—for example, switching internal state to Draining and stopping intake of new work. Do not assume Kubernetes automatically knows how to complete business transactions.

### PodDisruptionBudget and `maxUnavailable`

PodDisruptionBudget (PDB) helps limit voluntary disruptions via the Eviction API, such as during node drain. PDB does not replace a Deployment's `maxUnavailable` and is not the primary mechanism controlling how the Deployment controller replaces Pods during a rollout. Use `maxUnavailable` to tune RollingUpdate; use PDB for appropriate eviction operations.

## 9. RollingUpdate and Version Compatibility

During a rollout, old and new Pods can receive traffic simultaneously. Therefore, APIs, schemas, caches, and events must be compatible during the overlap window.

Principles:

- Prefer additive API changes before removing old fields.
- Keep the database schema compatible with both old and new versions.
- Use expand–migrate–contract for schema changes.
- Keep consumers able to understand both old and new events during transition.
- Version cache keys when formats change.
- Ensure retries/idempotency when requests may be resent.
- Do not assume an image rollback will undo already-written data.

### Compatible Migration Example

Suppose checkout v5 requires column `delivery_window`, while checkout v4 still reads `shipping_window`.

Safe sequence:

1. Expand database: add `delivery_window`, keep `shipping_window`.
2. Deploy code that reads both fields and writes according to compatibility rules.
3. Backfill data with checkpoints and reconciliation.
4. Roll out checkout v5 via RollingUpdate.
5. Wait until the rollback window ends and confirm no v4 code remains.
6. Only then consider a contract migration to drop the old field.

If `shipping_window` is dropped before all v4 Pods stop, some requests may fail during the rollout.

## 10. How Do Recreate and RollingUpdate Differ in Rollback?

Deployment stores ReplicaSet history so it can revert to a previous Pod template if the old revision still exists.

Common commands:

~~~bash
kubectl rollout status deployment/checkout-api -n checkout
kubectl rollout history deployment/checkout-api -n checkout
kubectl rollout history deployment/checkout-api --revision=3 -n checkout
kubectl rollout undo deployment/checkout-api -n checkout
kubectl rollout undo deployment/checkout-api --to-revision=3 -n checkout
~~~

With RollingUpdate, `undo` normally creates a new rollout that reverts the Pod template to the previous revision. Rollback also requires readiness, capacity, and strategy compliance. It is not an instantaneous operation.

With Recreate, rollback must also terminate current Pods before creating old Pods. Downtime can repeat.

### Limitations of `kubectl rollout undo`

This command restores the Pod template from Deployment history. It does not automatically:

- Undo database migrations.
- Restore written or deleted data.
- Reverse payments, emails, shipments, or emitted events.
- Restore in-place modified ConfigMaps/Secrets if those changes are not captured in Pod template history.
- Revert feature flags or remote configuration.
- Guarantee the old version is compatible with current state.

Therefore, store immutable config revisions, migration IDs, and recovery plans alongside release records. Do not treat `rollout undo` as a data recovery plan.

### `revisionHistoryLimit`

`revisionHistoryLimit` specifies the number of old ReplicaSets retained to support rollback. The default value is 10. If set to 0, old ReplicaSet history may be cleaned up after rollout completion and the ability to undo old revisions is lost. Choose retention based on deployment frequency, storage, and rollback policy.

## 11. Monitoring Rollouts and Handling Stuck Rollouts

A Deployment has conditions such as `Progressing`, `Available`, and `ReplicaFailure`. A rollout can get stuck due to:

- New Pods failing to schedule due to insufficient resources or quota.
- Image pull errors.
- Startup/readiness probe failures.
- Missing config/secret or insufficient read permissions.
- Unavailable dependencies causing readiness to keep Pods NotReady.
- Pods crashing or being OOMKilled.
- `maxSurge`/`maxUnavailable` misaligned with capacity.
- Admission policies or security contexts blocking Pods.

Inspection commands:

~~~bash
kubectl get deployment checkout-api -n checkout -o wide
kubectl get rs -n checkout -l app=checkout-api
kubectl get pods -n checkout -l app=checkout-api -o wide
kubectl describe deployment checkout-api -n checkout
kubectl describe pod <pod-name> -n checkout
kubectl get events -n checkout --sort-by=.lastTimestamp
kubectl rollout status deployment/checkout-api -n checkout --timeout=5m
~~~

### `progressDeadlineSeconds`

`progressDeadlineSeconds` is the maximum time a Deployment waits for progress before reporting the `ProgressDeadlineExceeded` condition. The default value is 600 seconds. When the deadline is exceeded, Kubernetes records that the rollout is not progressing; it does not automatically roll back the application. Operations teams must inspect conditions/events, identify the root cause, and decide whether to pause, fix, undo, or roll forward.

### Pause and Resume

~~~bash
kubectl rollout pause deployment/checkout-api -n checkout
kubectl rollout resume deployment/checkout-api -n checkout
~~~

Pause prevents the Deployment from continuing the rollout during investigation. It does not automatically shift traffic back to the old version and does not fix failing Pods. After fixing the Pod template/config per plan, resume to continue progress.

## 12. Choosing Recreate or RollingUpdate?

| Criterion | Recreate | RollingUpdate |
| --- | --- | --- |
| Downtime | May have a noticeable outage gap when no Pods are serving | Can avoid downtime if enough Pods stay Ready and routing works |
| Resources | Minimal need to run old and new Pods concurrently | Needs headroom for `maxSurge` and terminating Pods |
| Version overlap | Avoids Pod overlap within the same Deployment | Has overlap; requires API/schema/event compatibility |
| Rollout speed | Depends on time to stop all Pods then restart | Tunable via batch/surge/unavailable |
| Failure visibility | Failures may appear only after all old Pods have stopped | Failures on new Pods can be detected before replacing all old Pods |
| Rollback | Needs to stop current version then create previous version, potentially causing downtime | Can roll back incrementally; still requires capacity and compatibility |
| Suitable cases | Workloads disallowing overlap or accepting maintenance windows | Stateless APIs needing availability with compatible contracts |

### Choose Recreate When

- Two versions cannot run together due to locks or exclusive resources.
- The workload tolerates planned downtime.
- There is insufficient capacity for surge and an appropriate maintenance approach exists.
- Old Pods must be guaranteed stopped before the new version starts.

### Choose RollingUpdate When

- The service must remain available during updates.
- The application can run multiple replicas.
- Old and new versions are compatible during the overlap period.
- The cluster and dependencies have headroom for surge.
- Readiness, graceful shutdown, and monitoring are well designed.

Neither strategy guarantees zero downtime on its own. Recreate can be placed behind an independent failover system; RollingUpdate can still cause disruption if readiness is misconfigured, capacity is lacking, dependencies overload, or the app is incompatible.

## 13. Deployment Does Not Natively Provide Full Blue-Green or Canary

This module covers four deployment strategies. Distinguish Deployment's two native strategies from advanced deployment patterns:

| Strategy | Directly supported by Deployment? | Common implementation |
| --- | --- | --- |
| Recreate | Yes, `strategy.type: Recreate` | Single Deployment, stops old version then creates new version |
| Rolling Update | Yes, `strategy.type: RollingUpdate` | Single Deployment, tunes `maxSurge`/`maxUnavailable` |
| Blue-Green | Not a native Deployment strategy type | Two separate Deployments, two Services/subsets, and traffic switching at Gateway/Ingress/mesh |
| Canary | Not a native weighted Deployment strategy | Separate candidate Deployment and traffic splitting via Gateway/service mesh or dedicated rollout controller |

Do not call RollingUpdate with a small `maxSurge` "Canary". RollingUpdate may create just one new Pod first, but Services normally distribute requests across Ready endpoints by default mechanics; it does not guarantee the candidate receives exactly 1%, 5%, or 10% of traffic.

If you need traffic weights, promotion gates, and isolated candidate analysis, use routing/controller mechanisms designed for Blue-Green or Canary. Deployment can still serve as the underlying primitive running the ReplicaSets/Pods of each color or cohort.

## 14. Key Deployment Parameters During Rollout

| Parameter | Default | Impact |
| --- | --- | --- |
| `strategy.type` | RollingUpdate | Selects Recreate or RollingUpdate |
| `maxSurge` | 25% replicas | Number of Pods allowed above desired replicas |
| `maxUnavailable` | 25% replicas | Maximum unavailable Pods during rollout |
| `minReadySeconds` | 0 | Duration a Pod must remain continuously Ready to count as Available |
| `progressDeadlineSeconds` | 600 seconds | Deadline to detect a stalled rollout |
| `revisionHistoryLimit` | 10 | Number of old ReplicaSets retained for history/rollback |
| `replicas` | 1 if omitted | Desired number of Pods |

Default values can be overridden by manifests, Helm charts, or admission policies. Inspect the actual rendered/applied configuration, not just values files.

### HPA and Rollouts

HorizontalPodAutoscaler can change `replicas` during a rollout. When that happens, surge Pods and capacity must be calculated against the new desired replicas. If HPA scales up while the cluster lacks resources, new Pods may stay Pending; if it scales down, the availability budget also changes. Monitor HPA, Deployment, and node capacity together.

### Resource Requests and Limits

The scheduler relies primarily on `requests` to place Pods. If requests are too high, surge Pods may fail to schedule; if too low, multiple Pods on the same node may contend for CPU/memory. Set requests/limits based on workload characteristics and verify node headroom before release.

## 15. Common Configuration Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Readiness probe only checks port | Pod becomes Ready before dependency/warm-up finishes | Include critical initialization in readiness state |
| `maxSurge` too high | Sudden spike in DB connections, memory, or CPU | Calculate capacity and limit batch size |
| `maxSurge=0`, `maxUnavailable=0` | Invalid configuration | Allow at least one of the two values > 0 |
| `maxUnavailable` too large | Serving capacity drops sharply during rollout | Set according to SLO and replica count |
| Missing graceful shutdown | In-flight requests/messages may be disrupted | Drain, idempotency, and grace period |
| Liveness depends on database | DB outage triggers mass Pod restarts | Decouple liveness from readiness/dependency health |
| Old app incompatible with new schema | Requests fail during version overlap or rollback | Expand–migrate–contract and contract tests |
| `revisionHistoryLimit` set to 0 | No old ReplicaSet left to undo | Retain enough history for the rollback window |
| Mutable image tags | Hard to determine exact artifact during rollback | Use immutable tags or digests |
| Looking only at rollout status | Fails to detect business errors post-deploy | Check smoke tests, SLOs, data, and dependencies |
| Using PDB instead of `maxUnavailable` | Rollout does not follow availability expectations | Configure Deployment strategy separately; use PDB within its proper scope |

## 16. Lab: Deploying Checkout API with RollingUpdate

**Context:** Checkout API is running 4 replicas of version v4. The team needs to update to v5 on Kubernetes. The new version increases cache initialization time, uses the same database schema, and requires a sufficient connection pool before receiving traffic.

### Part A — Preparation

1. Confirm image v5 is immutable and verified in a prior environment.
2. Verify the current schema is concurrently compatible with both v4 and v5.
3. Calculate the connection budget for 4 replicas plus `maxSurge`.
4. Choose `maxSurge` and `maxUnavailable` based on capacity/SLO.
5. Configure separate startup, readiness, and liveness probes.
6. Set `terminationGracePeriodSeconds` sufficient for request draining.

### Part B — Executing the Rollout

1. Apply the Deployment with image v5 and RollingUpdate.
2. Monitor old/new ReplicaSets and Ready Pod counts.
3. Confirm new Pods only receive traffic after critical warm-up completes.
4. Monitor error rate, p95/p99, CPU, memory, and DB connections.
5. Pause the rollout if gates fail or signs of dependency overload appear.

### Part C — Post-Rollout Verification

1. Confirm all desired replicas are running the v5 image digest.
2. Check that no unexpected old Pods remain.
3. Run the critical checkout journey with a test identity.
4. Reconcile order/event data and check queue workers.
5. Observe SLOs over an appropriate soak window.

### Part D — Practicing Rollback in Lab Environment

1. Create a new revision with a readiness failure or smoke-test-detectable issue.
2. Observe the rollout pausing or failing to progress.
3. Use `rollout history` to identify the previous revision.
4. Execute `undo` per the runbook.
5. Confirm old Pods become Ready, traffic recovers, and data is unaffected.
6. Document the limitation: Deployment `undo` does not automatically roll back schemas or side effects.

### Results Record Sheet

| Item | Evidence to capture |
| --- | --- |
| Deployment strategy | Recreate/RollingUpdate and surge/unavailable settings |
| Capacity | Desired replicas, peak Pod count, CPU/memory, and DB connection budget |
| Readiness | Startup/readiness/liveness results and Available timestamp |
| Rollout | Old/new ReplicaSets, Ready/Unavailable Pods, rollout duration |
| Routing | EndpointSlice, request distribution, and drain behavior |
| Service health | Error rate, p95/p99, traffic, and saturation |
| Data compatibility | Schema version, contract tests, and business invariants |
| Rollback | Source revision, command/execution path, result, and limitations |
| Final state | Image digest, replica count, SLO, and verifier |

## 17. Lab Completion Criteria

Learners complete the lab when they can:

1. Explain Deployment, ReplicaSet, Pod, Service, and EndpointSlice during a rollout.
2. Map Recreate and RollingUpdate to `spec.strategy.type`.
3. Describe the Pod creation/deletion sequence of each strategy.
4. Calculate `maxSurge`, `maxUnavailable`, and percentage rounding rules.
5. Estimate capacity for surge Pods and dependency connections.
6. Configure appropriate startup, readiness, liveness probes, and `minReadySeconds`.
7. Design graceful shutdown and understand the role of the termination grace period.
8. Distinguish PDB from a Deployment's `maxUnavailable`.
9. Monitor rollouts, recognize `ProgressDeadlineExceeded`, and troubleshoot stuck Pods.
10. Use `rollout history`/`undo` and understand rollback limitations.
11. Ensure API/schema/event compatibility when old and new Pods run concurrently.
12. Distinguish Deployment RollingUpdate from Blue-Green/Canary with traffic splitting.

Recreate and RollingUpdate are the two direct update mechanisms of Kubernetes Deployment. Recreate fits when all old Pods must stop before creating the new version and a service gap is acceptable; RollingUpdate fits when replacing Pods in batches, maintaining capacity, and safely running multiple versions during the transition. A safe rollout combines the strategy with readiness, capacity, graceful shutdown, compatibility, and post-deploy observation; `rollout complete` status alone is not enough to prove business health.
