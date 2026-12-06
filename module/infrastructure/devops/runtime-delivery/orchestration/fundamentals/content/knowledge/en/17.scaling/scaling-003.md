# Distinguishing Desired, Created, and Ready Replicas

In the DEVOPS_ORCHESTRATION_FUNDAMENTALS module, scaling is not merely increasing or decreasing Pod counts. Operators must read three states accurately: the desired replica count in configuration, the number of Pods the controller currently maintains, and the number of Pods actually ready to serve. These three numbers often differ during scaling, rollouts, application startup, or incident response.

For a Deployment, the desired count is declared in `spec.replicas`. Controller status reports `status.replicas`, `status.readyReplicas`, `status.availableReplicas`, and `status.updatedReplicas`. Each field answers a different question. Looking only at existing Pods or only at the replica count in a manifest can lead an operator to falsely conclude a service has sufficient capacity.

## 1. Three States to Distinguish

- **Desired replicas:** the number of Pods the user or autoscaler asks the workload to maintain. For a Deployment, this value lives in `spec.replicas`.
- **Current/created replicas (created and managed by the controller):** the current number of Pods belonging to the workload according to controller status. For a Deployment, `status.replicas` counts non-terminating Pods targeted by the Deployment.
- **Ready replicas:** the number of Pods whose `Ready` condition is `True`. A Ready Pod can receive normal traffic for which the Service selects it, depending on endpoint and routing configuration.

A Deployment also has `availableReplicas`: the number of Pods that have been continuously Ready for at least `minReadySeconds`. Thus, `availableReplicas` may be lower than `readyReplicas` during the window right after a Pod transitions to Ready.

| State | Deployment field | Question answered |
|---|---|---|
| Desired | `spec.replicas` | How many replicas am I requesting? |
| Created/current | `status.replicas` | How many non-terminating Pods does the controller currently have for this Deployment? |
| Ready | `status.readyReplicas` | How many Pods currently have condition `Ready=True`? |
| Ready long enough | `status.availableReplicas` | How many Pods have stayed continuously Ready for at least `minReadySeconds`? |
| New version | `status.updatedReplicas` | How many Pods belong to the ReplicaSet of the newest template? |

For example, configuration requests three replicas, yet only two Pods are Ready. This means the controller has not reached full ready capacity, even if three Pods have already been created. The remaining Pod may be Pending, ContainerCreating, starting up, failing its readiness probe, or encountering an error.

## 2. Desired State and Controller Reconciliation

Kubernetes uses a declarative model. Users specify the desired state; controllers observe the actual state and continuously take actions to move the two closer together.

For a Deployment, the typical management chain is:

1. A user creates or updates a Deployment with the desired replica count.
2. The Deployment controller creates or updates a ReplicaSet matching the Pod template.
3. The ReplicaSet controller creates or deletes Pods to converge toward the requested replica count.
4. The scheduler assigns unscheduled Pods to suitable nodes.
5. Kubelet and the container runtime create sandboxes, containers, and mount volumes.
6. Startup/readiness probes and Pod conditions determine when a Pod is Ready.
7. The Deployment controller updates status to reflect progress.

Controller reconciliation is a continuous loop, not a one-shot command. When a Pod is deleted, the ReplicaSet can create a replacement Pod. When desired replicas increase, the controller creates more Pods. When desired replicas decrease, the controller reduces Pod count according to the workload's policy.

~~~~mermaid
flowchart TD
    A[spec.replicas: desired count] --> B[Deployment controller]
    B --> C[ReplicaSet]
    C --> D[Pod objects]
    D --> E[Scheduler and kubelet]
    E --> F[Container starts]
    F --> G[Startup and readiness checks]
    G --> H[Pod Ready]
    H --> I[Deployment status updated]
    I --> J{Current/Ready reached target?}
    J -->|Not yet| B
    J -->|Yes| K[State converged]
~~~~

Desired replicas represent a request; status represents the controller's observation at its latest update. Because controllers, the API, the scheduler, and kubelet operate asynchronously, status fields do not change instantaneously the moment `spec` is updated.

## 3. Reading a Deployment Manifest

Example Deployment requesting three replicas:

~~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: catalog-api
  namespace: shop
spec:
  replicas: 3
  selector:
    matchLabels:
      app: catalog-api
  template:
    metadata:
      labels:
        app: catalog-api
    spec:
      containers:
        - name: api
          image: ghcr.io/example/catalog-api:2.0.0
          ports:
            - name: http
              containerPort: 8080
          readinessProbe:
            httpGet:
              path: /health/ready
              port: http
            periodSeconds: 5
            failureThreshold: 2
          resources:
            requests:
              cpu: 300m
              memory: 384Mi
~~~~

`spec.replicas` set to 3 instructs the controller to maintain three Pods. It does not guarantee three Pods have been created, started, or become ready. `readinessProbe` tells Kubernetes when the application can receive traffic; `resource requests` help the scheduler evaluate whether a node has enough resources to place the Pod.

If a manifest omits `spec.replicas`, the API or controller may apply a default value depending on resource type and creation method. In operational documentation, either declare the replica count explicitly or identify which HPA/GitOps controller owns setting that value.

## 4. `status.replicas`: Current Non-Terminating Pods

In Deployment status, `replicas` is the count of non-terminating Pods targeted by the Deployment. This number reflects the current state observed by the controller; it does not mean every Pod has running, healthy containers.

For example, `status.replicas` can be three while:

- One Pod is Ready.
- One Pod is running but failing its readiness probe.
- One Pod is Pending due to insufficient CPU or unmet node affinity.

In this case, the controller has three matching Pod objects, yet only one Pod is Ready. Looking only at `status.replicas` can cause an operator to overestimate actual capacity.

Terminating Pods may still appear in `kubectl get pods` during their grace period, `preStop` hook execution, or volume detachment. Thus, the number of Pod lines visible in a terminal can differ from `status.replicas`. When investigating scale-down, distinguish non-terminating Pods from Pods currently terminating.

## 5. `readyReplicas`: Pods With Condition Ready

`readyReplicas` counts targeted Pods with condition `Ready=True`. A Pod is considered Ready only when its required containers are ready and any configured readiness gates are also satisfied.

A Pod in phase `Running` is not necessarily `Ready`. For example:

- The container is running, but the readiness probe returns 503.
- A sidecar proxy is not yet ready.
- The application has not finished initialization.
- A Pod readiness gate provided by an external controller has not succeeded.

`Ready` is also not an absolute guarantee that every business request will succeed. An endpoint might return 200 even if a secondary feature is broken; a dependency might fail right after a probe; or external traffic might hit DNS/Gateway issues. Readiness is a Pod-level routing signal and must be paired with SLIs, metrics, and synthetic monitoring.

## 6. `availableReplicas` and `minReadySeconds`

A Deployment can configure `minReadySeconds` to require new Pods to remain continuously Ready for a period before being counted as Available.

~~~~yaml
spec:
  replicas: 3
  minReadySeconds: 20
  selector:
    matchLabels:
      app: catalog-api
  template:
    metadata:
      labels:
        app: catalog-api
    spec:
      containers:
        - name: api
          image: ghcr.io/example/catalog-api:2.0.0
          readinessProbe:
            httpGet:
              path: /health/ready
              port: 8080
~~~~

If a Pod transitioned to Ready five seconds ago, `readyReplicas` may have increased while `availableReplicas` has not, because 20 seconds have not elapsed. If the Pod loses Ready status during this window, the readiness timer resets and the Pod is not yet counted as Available.

`availableReplicas` is useful when assessing rollout progress and initial stability. `minReadySeconds` does not replace a readiness probe: readiness determines when a Pod can receive traffic, while `minReadySeconds` requires that state to persist long enough before marking it Available.

## 7. `updatedReplicas`: Distinguishing New and Old Version Pods

During a rolling update, a Deployment may simultaneously manage Pods from an old ReplicaSet and a new ReplicaSet. `updatedReplicas` indicates how many Pods belong to the latest Pod template version.

For example, a Deployment requests three replicas and is updating its image:

- `spec.replicas = 3`: target total replica count.
- `status.replicas = 4`: four non-terminating Pods may temporarily exist due to `maxSurge`.
- `status.updatedReplicas = 1`: one Pod from the new template has been created.
- `status.readyReplicas = 3`: three Pods are currently Ready, potentially a mix of old and new Pods.
- `status.availableReplicas = 2`: only two Pods have stayed Ready for at least `minReadySeconds`.

This illustrates a single snapshot during a rollout; actual numbers depend on Pod creation speed, readiness, surge, and old ReplicaSet scale-down.

Do not conclude a rollout is finished just because `readyReplicas` equals desired replicas. Verify that `updatedReplicas` has reached the target, the old ReplicaSet has scaled down to 0, and Deployment conditions report progress completion.

## 8. Scale-Up: From Desired Increase to Ready

When desired replicas increase from three to five, the controller cannot instantly materialize two Ready Pods. The process spans multiple steps:

1. `spec.replicas` is updated to five, for example via `kubectl scale` or HPA.
2. The Deployment controller instructs the ReplicaSet to increase Pods.
3. The ReplicaSet creates two new Pod objects.
4. The scheduler selects nodes with sufficient CPU, memory, topology, and other constraints.
5. Kubelet pulls the image, creates the sandbox, mounts volumes, and starts containers.
6. The startup probe waits for initialization; the readiness probe confirms traffic readiness.
7. `readyReplicas` increases when Pods become Ready; `availableReplicas` increases after `minReadySeconds`.

During this interval, desired may be five and current five, while ready is only three or four. If the scheduler cannot find suitable nodes, new Pods stay Pending and current/created may not converge as the operator expects.

~~~~mermaid
sequenceDiagram
    participant User as User/HPA
    participant DC as Deployment controller
    participant RS as ReplicaSet
    participant SCH as Scheduler
    participant KL as Kubelet
    User->>DC: spec.replicas = 5
    DC->>RS: Scale ReplicaSet
    RS->>RS: Create 2 new Pods
    SCH->>SCH: Select feasible nodes
    SCH->>KL: Bind Pods to nodes
    KL->>KL: Create containers and run probes
    KL-->>DC: Pod Ready condition
    DC-->>User: Update readyReplicas/availableReplicas
~~~~

The time from when desired increases to when Pods are Ready depends on image pulls, node capacity, startup, volumes, dependencies, and probes. HPA may detect load growth faster than Pods can be created; therefore, workloads need headroom to absorb bursts during scale-up.

## 9. Scale-Down: Decreasing Desired Does Not Make Pods Vanish Instantly

When desired replicas drop from five to three, the controller selects Pods to terminate and sends delete requests through the API. Pods transition to `Terminating`, `preStop` hooks may execute, containers receive `SIGTERM`, and they are given graceful shutdown time according to `terminationGracePeriodSeconds`. Afterward, kubelet terminates the containers and detaches volumes per procedure.

During scale-down:

- `spec.replicas` is already three.
- `status.replicas` gradually decreases as remaining non-terminating Pods converge to three.
- Terminating Pods may still appear in `kubectl get pods` listings.
- `readyReplicas` may drop as Pods are marked unready or terminated.
- EndpointSlice is updated to remove those endpoints from normal traffic; open connections still need to drain.

Applications should handle `SIGTERM`, stop accepting new work, complete in-flight requests or transactions, and close connections cleanly. If a Pod is killed before finishing work, clients/workers need safe retries and idempotency handling.

## 10. Rolling Updates and `maxSurge`

Deployment `RollingUpdate` allows creating new-version Pods while old Pods still exist. Two key parameters:

- `maxSurge`: maximum additional Pods allowed above desired replicas during an update.
- `maxUnavailable`: maximum Pods allowed to be unavailable during an update.

Example:

~~~~yaml
spec:
  replicas: 4
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
~~~~

The Deployment can temporarily create at most one Pod above the target of four replicas. With `maxUnavailable` equal to 0, the controller tries to keep four Pods Available throughout the update. If node capacity is exhausted and cannot accommodate the surge Pod, the new Pod may stay Pending and slow down the rollout.

During a rollout, `status.replicas` can exceed `spec.replicas` due to surge. `updatedReplicas` increases as new Pods are created; `readyReplicas` and `availableReplicas` increase with Pod health. Only when the new version reaches the required count and the old ReplicaSet scales down is the rollout complete.

## 11. HPA Driving Desired Replicas

Horizontal Pod Autoscaler does not create Pods directly. HPA calculates the desired replica count from metrics and updates the workload's scale subresource. The Deployment/ReplicaSet controller then creates or deletes Pods to reach the new target.

~~~~yaml
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata:
  name: catalog-api
  namespace: shop
spec:
  scaleTargetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: catalog-api
  minReplicas: 3
  maxReplicas: 12
  metrics:
    - type: Resource
      resource:
        name: cpu
        target:
          type: Utilization
          averageUtilization: 65
~~~~

In this example, HPA keeps desired replicas between three and twelve based on CPU utilization. When load rises, HPA may request eight replicas; at that point, the Deployment's `spec.replicas` is updated and the controller begins creating Pods. HPA status also exposes `currentReplicas` and `desiredReplicas` to reflect the autoscaler's observations and decisions.

HPA does not guarantee all new Pods will become Ready. If nodes lack capacity, resource quotas are exhausted, images fail to pull, or readiness fails, desired may be eight while `readyReplicas` is only five. In that case, investigate scheduling and startup instead of merely raising `maxReplicas`.

When HPA manages a workload, avoid repeatedly running `kubectl scale` or letting a GitOps manifest overwrite `spec.replicas` in a conflicting way. Clearly establish whether HPA or a declarative system is the source of truth for replica count, and configure deployment workflows to avoid contention.

## 12. Desired, Current, and Ready in HPA Status

HPA maintains its own status fields:

- `currentReplicas`: current replica count observed by HPA from the target.
- `desiredReplicas`: replica count HPA calculates it wants.
- `conditions`: states such as `AbleToScale`, `ScalingActive`, and `ScalingLimited`.

These are not the same fields as Deployment status. HPA `desiredReplicas` is the autoscaler's decision; Deployment `spec.replicas` is the desired state written on the workload; Deployment `status.replicas`/`readyReplicas` are observations from the Deployment controller. Controllers update asynchronously, so lag can exist between values.

For example, HPA may have already calculated `desiredReplicas` as eight while Deployment `spec.replicas` is still temporarily six because the update has not reached the API or observations have not synced yet. Only after the scale subresource is updated does the Deployment controller create more Pods. When reading state, inspect both HPA and Deployment rather than relying on a single number.

## 13. Resource Quotas and Scheduling Making Current/Ready Lower Than Desired

If desired replicas are eight but the namespace only has quota for six Pods, the ReplicaSet may fail to create enough Pods and emit `FailedCreate` events. If Pod objects are created but no suitable node exists, Pods stay Pending with `FailedScheduling`.

Common causes:

- Insufficient CPU or memory per requests.
- Node taints without matching tolerations.
- Unsatisfied node affinity, pod affinity/anti-affinity, or topology spread constraints.
- ResourceQuota or LimitRange blocking Pod creation or resource allocation.
- Unbound PVCs, incompatible volume topology, or CSI attach/mount errors.
- Pod IP/ENI exhaustion or node Pod count limits reached.
- `ImagePullBackOff`, missing registry permissions, or missing image pull secrets.

Therefore, desired exceeding current often points to controller/API/quota issues; current exceeding ready usually points to scheduling, startup, probes, dependencies, or application issues.

## 14. Ready Pods Are Not Necessarily Available

A Pod with `Ready=True` is counted toward `readyReplicas`. For a Deployment with `minReadySeconds` greater than 0, a Pod must stay continuously Ready for that duration before being counted toward `availableReplicas`.

For example, a Deployment has:

- desired replicas = 4
- `readyReplicas` = 4
- `minReadySeconds` = 30
- `availableReplicas` = 2

This can happen when two Pods became Ready less than 30 seconds ago, while the other two Pods are already Available. This is why `READY` and `AVAILABLE` should not be treated as synonyms.

`Available` reflects a stability criterion during Deployment rollouts; it does not directly measure latency or business success. A Pod may be Available according to its probe while still running slowly due to a database. SLOs and application metrics must still be monitored.

## 15. StatefulSets Have Additional Revision Counters

StatefulSets also have desired replicas and actual status, plus fields reflecting revisions:

- `replicas`: number of Pods managed by the StatefulSet controller in its current state.
- `readyReplicas`: number of Ready Pods.
- `currentReplicas`: number of Pods belonging to the current revision.
- `updatedReplicas`: number of Pods belonging to the update revision.
- `currentRevision` and `updateRevision`: identifiers of the current and target revisions.

A StatefulSet can create Pods in ordinal order and preserve stable identities such as `database-0`, `database-1`. A recreated Pod reuses the ordinal name but receives a new UID. A Pod being Ready does not mean the database has quorum or can accept writes; readiness must accurately reflect the application's role and synchronization state.

Do not arbitrarily increase StatefulSet replicas if the database software requires membership or replication topology changes. Kubernetes replica counts do not replace application-managed member/quorum state.

## 16. Deployment Conditions and `observedGeneration`

Deployment status includes conditions that explain progress:

- `Progressing`: the Deployment is making progress, such as creating a ReplicaSet or scaling Pods.
- `Available`: the Deployment has enough Available Pods per controller criteria.
- `ReplicaFailure`: an error occurred creating or updating replicas, such as quota or admission rejection.

`spec.generation` increments whenever `spec` changes. `status.observedGeneration` shows which generation the controller has observed. If `observedGeneration` is lower than the current generation, the controller may not have finished processing the latest change.

If a rollout makes no progress within `progressDeadlineSeconds`, the Deployment may report condition `Progressing=False` with reason `ProgressDeadlineExceeded`. This helps detect stalled rollouts; the Deployment does not automatically roll back just because this deadline is exceeded. Operators must inspect the cause and decide whether to roll back or fix the configuration.

## 17. Using `kubectl` to Inspect These Counters

The following commands help check desired/current/ready/available counts and actual Pods:

~~~~bash
# View READY, UP-TO-DATE, and AVAILABLE
kubectl get deployment catalog-api -n shop

# View full Deployment status and conditions
kubectl describe deployment catalog-api -n shop

# View exact status fields
kubectl get deployment catalog-api -n shop -o yaml

# View old and new ReplicaSets during rollout
kubectl get replicasets -n shop -l app=catalog-api

# View Pods, nodes, IPs, and status
kubectl get pods -n shop -l app=catalog-api -o wide

# View HPA current/desired and conditions
kubectl get hpa catalog-api -n shop
kubectl describe hpa catalog-api -n shop

# Watch rollout
kubectl rollout status deployment/catalog-api -n shop

# View rollout history
kubectl rollout history deployment/catalog-api -n shop

# View published Service endpoints
kubectl get endpointslice -n shop \
  -l kubernetes.io/service-name=catalog-api -o yaml

# View events related to scheduling and Pod creation
kubectl get events -n shop --sort-by=.lastTimestamp
~~~~

Default output of `kubectl get deployment` typically shows columns `READY`, `UP-TO-DATE`, and `AVAILABLE`. `READY` displays Ready Pods relative to desired; `UP-TO-DATE` reflects Pods matching the newest template; `AVAILABLE` reflects Pods meeting the Available criteria. To inspect the current count and reasons for discrepancies, use `describe` or YAML output.

## 18. Interpreting Common Scenarios

| Desired | Current | Ready | Available | Initial interpretation |
|---:|---:|---:|---:|---|
| 3 | 3 | 3 | 3 | Converged and meets Available criteria |
| 3 | 3 | 2 | 2 | Three Pods exist, one Pod is not Ready |
| 3 | 2 | 2 | 2 | Controller currently maintains two Pods; may be creating the third or hitting creation errors |
| 5 | 3 | 3 | 3 | Scaling up or unable to create/schedule the two missing Pods |
| 3 | 4 | 3 | 2 | Likely rolling out with surge; one new Pod is not Ready or under `minReadySeconds` |
| 3 | 3 | 3 | 2 | All are Ready, but one Pod has not been Ready long enough for `minReadySeconds` |
| 3 | 3 | 1 | 1 | Multiple Pods are not Ready; check startup, probes, dependencies, and nodes |

This table illustrates example states, not rigid diagnostic rules. The same combination of numbers can arise from multiple causes; inspect ReplicaSets, Pod conditions, Events, and EndpointSlices to pinpoint the issue.

## 19. Scenario: Scaling Up, But Ready Does Not Increase

An HPA increases desired replicas from four to eight due to rising request rate. Deployment `spec.replicas` changes to eight, yet `status.replicas` reaches only six and `readyReplicas` stays at four.

Investigation sequence:

1. Check whether HPA has `ScalingLimited` or missing metrics.
2. Check ReplicaSet desired/current counts and `FailedCreate` events.
3. If Pods were not created, check ResourceQuotas, admission webhooks, and controller status.
4. If Pods are Pending, inspect `FailedScheduling`, requests, taints, affinity, and node capacity.
5. If Pods are running but not Ready, check startup/readiness probes, logs, dependencies, and initialization times.
6. Once Pods are Ready, verify EndpointSlices and actual latency/error rates.

Do not keep raising `maxReplicas` when node groups, quotas, or databases have already hit their limits. Scaling further may increase Pending Pods or overload dependencies.

## 20. Scenario: Desired Decreases, But Pods Still Appear

A Deployment scales down from six to three replicas. `spec.replicas` is already three, yet `kubectl get pods` still lists five lines for a period of time.

Three Pods may remain running while two Pods are in `Terminating` and performing graceful shutdown. Terminating Pods remain visible in the API until deletion finishes. The controller may have updated `status.replicas` to reflect non-terminating Pods while the Pod list still displays the terminating objects.

Check:

- Pod `deletionTimestamp` and `Terminating` status.
- `preStop` hooks, `SIGTERM` handlers, and `terminationGracePeriodSeconds`.
- EndpointSlice conditions and connection draining.
- Volume detachment or finalizers delaying Pod deletion.
- ReplicaSet desired count and Deployment status.

Do not force-delete Pods simply to make the Pod line count match `spec.replicas`. Determine why Pods have not finished exiting and whether old processes are still handling work.

## 21. Scenario: Rollout Has Current Greater Than Desired

A Deployment requests four replicas with `maxSurge` equal to one. During a rollout, the new ReplicaSet may create an additional Pod before the old ReplicaSet scales down. Therefore, current replicas can temporarily be five. If the new Pod is not yet Ready, `readyReplicas` may stay at four; `availableReplicas` may also be lower due to `minReadySeconds`.

To verify the rollout:

- Is `updatedReplicas` increasing toward the new version?
- Are `readyReplicas` and `availableReplicas` meeting strategy constraints?
- Is the old ReplicaSet scaling down gradually?
- Is Deployment condition `Progressing` advancing?
- Are new Pods hitting image, probe, or scheduling errors?

When the rollout completes, `updatedReplicas` typically equals desired replicas, the old ReplicaSet has no remaining serving Pods, and the Deployment reports `Available`/`Progressing` completion conditions. Terminating Pods may briefly remain in listings during cleanup.

## 22. Do Not Confuse Replica Count With Serving Capacity

Having a Ready Pod does not mean every request will succeed. Actual capacity depends on:

- Safe throughput per Pod at target latency and error rates.
- CPU/memory usage, CPU throttling, and garbage collection.
- Connection counts to databases, brokers, and external APIs.
- Queue depth, concurrency, and processing time.
- Services/EndpointSlices, Gateways, NetworkPolicies, and network paths.
- Pod distribution across nodes/zones and independent failure domains.

For example, four Ready Pods that each safely handle 100 requests/second yield an approximate total capacity of 400 requests/second assuming even load distribution. If incoming load is 600 requests/second, the Deployment may have all desired Ready replicas per `spec`, yet still lack capacity. Combine sizing with autoscaling rather than reading Ready status alone.

## 23. Checklist for Reading Workload Status

- Is desired replicas set in `spec.replicas` or managed by HPA?
- Do HPA `currentReplicas`/`desiredReplicas` match the Deployment?
- Has `status.replicas` converged with desired?
- Are `readyReplicas` sufficient to serve traffic?
- Is `availableReplicas` lower than `readyReplicas` because of `minReadySeconds`?
- Does `updatedReplicas` reflect the new template during a rollout?
- Has `observedGeneration` caught up with `spec.generation`?
- Which Pending/NotReady/Terminating Pods are causing counter discrepancies?
- Do old and new ReplicaSets coexist due to an active rollout?
- Does EndpointSlice publish the right Ready endpoints?
- Are node capacity, quotas, storage, or dependencies limiting scaling?
- Do business metrics confirm the service has enough capacity and meets SLOs?

## 24. Key Takeaways

- `spec.replicas` is the desired replica count, not the number of running or ready Pods.
- Deployment `status.replicas` reflects non-terminating Pods targeted by the Deployment.
- `readyReplicas` counts Pods with `Ready=True`; a `Running` Pod is not necessarily `Ready`.
- `availableReplicas` counts Pods that have remained continuously Ready for at least `minReadySeconds`.
- `updatedReplicas` shows the number of Pods belonging to the newest template; track it during rolling updates.
- Scale-up requires controllers, scheduler, kubelet, images, volumes, startup, and readiness; raising desired does not raise Ready instantly.
- Scale-down involves `Terminating` time, graceful shutdown, and connection draining; Pods can remain visible after desired drops.
- HPA computes desired replicas and updates the scale target; the Deployment controller creates or deletes Pods.
- Quotas, node capacity, affinity, storage topology, and dependencies can keep current/ready below desired.
- StatefulSets have distinct revisions and identities; Kubernetes replica counts do not replace application quorum or membership.
- Inspect conditions, Events, ReplicaSets, Pods, and EndpointSlices to explain discrepancies between counters.

When operators clearly distinguish desired, created, and ready replicas, they can tell which stage scaling has reached, pinpoint why capacity has not met its target, and avoid drawing wrong conclusions from a single replica number.
