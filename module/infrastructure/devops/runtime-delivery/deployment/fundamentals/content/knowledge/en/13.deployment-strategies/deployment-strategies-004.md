# Limiting Unavailable and Surge Replicas During Rolling Updates

When deploying a new version using a rolling update strategy, the system typically runs old and new Pods concurrently for a period of time. This partial replacement reduces disruption, but requires balancing two limits: how many replicas may be temporarily unavailable and how many extra replicas may be created beyond the desired count. In a Kubernetes Deployment, the parameters **maxUnavailable** and **maxSurge** govern this balance.

Allowing too many unavailable Pods can leave the service under-provisioned during the rollout. Allowing too few unavailable Pods without enough resources to run extra Pods can stall the rollout because new Pods cannot be scheduled. Consequently, choosing these two parameters must reflect availability requirements, replica count, startup time, readiness, node capacity, and environment quotas.

Within **DEVOPS_DEPLOYMENT_FUNDAMENTALS**, `maxUnavailable` and `maxSurge` are key controls for rolling updates. They define replacement speed, resource headroom, and risk limits when transitioning from the old version to the new one.

## 1. How Does a Rolling Update Replace Pods?

In a Deployment, **spec.replicas** defines the desired Pod count. When the Pod template is updated, the Deployment controller creates a new ReplicaSet for the new version and gradually scales down the old ReplicaSet. For a time, both ReplicaSets coexist.

A simple flow:

1. Deployment receives the new Pod template.
2. Controller creates one or more new Pods within rollout limits.
3. New Pods are scheduled, pull images, start up, and run startup/readiness probes.
4. Once new Pods are considered available, the controller can scale down old Pods.
5. The process repeats until new Pods reach the desired replica count and old Pods are replaced.

~~~mermaid
flowchart TD
    A["Start: N old-version Pods"] --> B["Create new-version Pods"]
    B --> C["New Pods scheduled and started"]
    C --> D{"Readiness and availability met?"}
    D -- "Not yet" --> E["Keep old Pods, wait or report slow rollout"]
    E --> C
    D -- "Met" --> F["Allow scaling down some old Pods"]
    F --> G{"All old Pods replaced?"}
    G -- "Not yet" --> B
    G -- "Yes" --> H["Rollout complete"]
~~~

Creating new Pods and terminating old Pods do not necessarily happen strictly one-for-one. The controller adjusts counts according to limits and current state. `maxUnavailable` and `maxSurge` specify the bounds for those adjustments.

## 2. What Is maxUnavailable?

**maxUnavailable** is the maximum number of Pods allowed to be unavailable during a rolling update, relative to the desired replica count. It controls how much serving capacity reduction the rollout is permitted to cause.

For example, a Deployment has 4 replicas and `maxUnavailable` is 1. During rollout, the controller can let available Pods drop to a minimum of 3 due to intentional replacement. If new Pods have not passed readiness, the controller must retain enough old Pods not to breach the limit.

The availability floor can be expressed conceptually as:

\[
\text{Minimum Available} \approx \text{Desired replicas} - \text{maxUnavailable}
\]

This is a conceptual guideline for rollout design; actual Pod counts also depend on current state, controller progression, and unplanned failures.

### When maxUnavailable Is Low

- Retains more old Pods while new Pods start up.
- Reduces serving capacity degradation caused by the rollout.
- Can prolong deployment time if new Pods start up slowly.
- Requires more spare capacity, especially when combined with a low `maxSurge`.

### When maxUnavailable Is High

- Can replace faster because the controller is allowed to scale down more old Pods.
- Reduces the need to run many new and old Pods concurrently if `maxSurge` is low.
- Lowers the number of serving replicas during the transition phase.
- Increases the risk of overload or disruption if traffic does not drop correspondingly.

If `maxUnavailable` is 0, the rollout cannot intentionally reduce available Pods below the desired count just to advance replacement. This generally requires `maxSurge` > 0 so new Pods can be created before old ones are removed.

## 3. What Is maxSurge?

**maxSurge** is the maximum number of extra Pods allowed to be created above the desired replica count during a rolling update. It provides temporary headroom so new Pods can start and become available before old Pods are terminated.

For example, a Deployment has 4 replicas and `maxSurge` is 1. During rollout, total Pods managed by the Deployment can rise up to 5 under the surge limit. Once the new Pod becomes available, the controller can scale down an old Pod and continue replacement.

### When maxSurge Is Low

- Requires fewer additional resources.
- Reduces concurrent Pods during the transition phase.
- Can slow down rollout if it must wait for each new Pod to become available before removing an old one.
- May lack headroom to preserve availability if `maxUnavailable` is also 0 and the cluster cannot schedule new Pods.

### When maxSurge Is High

- Allows starting multiple new Pods in parallel.
- Shortens rollout duration if the cluster has enough CPU, memory, storage, IPs, and quota.
- Increases temporary load on nodes, registry, network, and dependencies as many Pods start simultaneously.
- Can raise costs or cause resource contention with other workloads.

`maxSurge` caps extra rollout Pods; it is not a guarantee that the cluster actually has enough resources to run them. If new Pods sit in `Pending` due to insufficient CPU, memory, quota, volumes, or suitable nodes, the rollout can stall waiting.

## 4. How the Two Parameters Work Together

`maxUnavailable` and `maxSurge` form a pair of bounds. One governs how far availability may drop; the other governs how far Pod count may rise.

| Configuration | Expected Behavior | Trade-off |
| --- | --- | --- |
| Low `maxUnavailable`, high `maxSurge` | Keeps many Pods available and creates more new Pods | Better availability, but needs more temporary resources |
| High `maxUnavailable`, low `maxSurge` | Scales down old Pods early and replaces in smaller resource footprints | More resource-efficient, but reduces serving capacity |
| `maxUnavailable: 0`, `maxSurge > 0` | Creates new Pods before terminating old Pods | Limits rollout-induced degradation, but requires spare capacity |
| `maxUnavailable > 0`, `maxSurge: 0` | Terminates old Pods before or while creating new Pods | Needs no Pods above desired count, but can reduce availability |
| Both equal to 0 | No valid replacement step possible | Kubernetes rejects this rolling update configuration |

In a Kubernetes Deployment `RollingUpdate`, at least one of `maxUnavailable` or `maxSurge` must be greater than 0. You cannot simultaneously forbid reducing availability and forbid creating extra Pods.

## 5. Integers or Percentages?

Both parameters can be specified as absolute integers or as percentages of desired replicas.

Example:

~~~yaml
strategy:
  type: RollingUpdate
  rollingUpdate:
    maxUnavailable: 1
    maxSurge: 2
~~~

Or:

~~~yaml
strategy:
  type: RollingUpdate
  rollingUpdate:
    maxUnavailable: 25%
    maxSurge: 25%
~~~

When using percentages:

- **maxUnavailable** rounds down.
- **maxSurge** rounds up.

These rounding rules matter for Deployments with small replica counts.

### Examples Across Different Scales

Assume the default 25% for both parameters:

| Desired Replicas | maxUnavailable 25% | maxSurge 25% | Maximum Total Pods Under Surge Limit |
| ---: | ---: | ---: | ---: |
| 1 | 0 | 1 | 2 |
| 3 | 0 | 1 | 4 |
| 4 | 1 | 1 | 5 |
| 5 | 1 | 2 | 7 |
| 8 | 2 | 2 | 10 |
| 10 | 2 | 3 | 13 |

For example, with 3 replicas, 25% of 3 is 0.75. `maxUnavailable` rounds down to 0, while `maxSurge` rounds up to 1. Thus, by default one extra new Pod can be created, while the rollout is not allowed to actively drop available Pods below 3.

With 5 replicas, 25% of 5 is 1.25. `maxUnavailable` becomes 1 and `maxSurge` becomes 2. The Deployment can allow up to 1 Pod unavailable due to the rollout and create up to 2 Pods above desired replicas.

The numbers in the table illustrate configuration limits. Actual Pod counts may be lower if the controller does not yet need the full surge, Pods are unscheduled, readiness has not passed, or the rollout is waiting.

## 6. Example: Choosing Limits for a Five-Replica Service

Suppose `orders-api` has 5 replicas, each serving a portion of traffic. Operations wants to keep at least 4 Pods available during updates and has enough capacity to spin up two new Pods at once.

Configuration:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api
spec:
  replicas: 5
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxUnavailable: 1
      maxSurge: 2
  selector:
    matchLabels:
      app: orders-api
  template:
    metadata:
      labels:
        app: orders-api
    spec:
      containers:
        - name: orders-api
          image: registry.example.com/orders-api@sha256:4d3f...full-digest
          ports:
            - containerPort: 8080
          readinessProbe:
            httpGet:
              path: /health/ready
              port: 8080
            periodSeconds: 5
            timeoutSeconds: 2
            failureThreshold: 3
~~~

With this configuration:

- Desired replicas is 5.
- `maxUnavailable` is 1, so the lowest rollout-permitted available target is 4.
- `maxSurge` is 2, so the Deployment can create up to 2 Pods above the desired count.
- Total Pods accounted for in the rollout can reach 7, not counting old `Terminating` Pods that may still consume resources during their grace period.

An illustrative replacement sequence:

| Stage | Old Pods | New Pods | Notes |
| --- | ---: | ---: | --- |
| Initial | 5 | 0 | Five old Pods serving |
| First creation batch | 5 | 2 | Up to two new Pods may be created |
| New Pods available | 5 | 2 | Two new Pods passed readiness and required available time |
| Scale down old Pods | 3 | 2 | Two old Pods scaled down; remaining Pods keep serving |
| Continue creating & replacing | 3 | 2 or more | Controller proceeds within limits |
| Complete | 0 | 5 | Five new Pods replace all old Pods |

This table is a logical illustration, not a fixed controller schedule. Actual counts and ordering depend on Pod status, availability duration, failures, and Deployment control decisions.

## 7. Choosing Configuration by Availability Requirements

Do not pick `maxUnavailable` and `maxSurge` merely because they are defaults. Start from the minimum replicas required to serve and the resource capacity available during the rollout.

### High-Availability Services

For critical APIs, you can choose:

~~~yaml
rollingUpdate:
  maxUnavailable: 0
  maxSurge: 1
~~~

Or a higher `maxSurge` if the cluster has capacity and rollout speed matters. This configuration requires new Pods to become available before old Pods are scaled down by the rollout progression.

However, it does not guarantee zero disruption. Old Pods can fail independently, nodes can be lost, dependencies can go down, or readiness can be misconfigured. These are bounds on rollout behavior, not an absolute uptime guarantee.

### Services Tolerating Brief Capacity Reduction

For workers or background services that can run fewer replicas temporarily, you can set `maxUnavailable` > 0 and a low `maxSurge`. This reduces temporary capacity demand, though you must verify backlog, throughput, and processing latency stay within limits.

### Services with Expensive Startup Resources

If each Pod requires substantial memory, GPUs, volumes, or licenses, a high `maxSurge` may exhaust cluster capacity. You can pick a small surge, keeping in mind slower rollouts and allowed unavailability. Some workloads may need another strategy like blue-green with separately provisioned capacity or grouped rollouts.

### Stateful Workloads

Deployment rolling updates fit best when workloads can run multiple versions concurrently and do not rely on hard-to-share local state. For databases, brokers, or workloads needing stable identities/volumes, examine `StatefulSet`, dedicated upgrade procedures, quorum, and protocol compatibility. Do not mechanically apply Deployment `maxSurge`/`maxUnavailable` to every workload.

## 8. Readiness and minReadySeconds Determine When a Pod Is Available

A Pod can be `Running` without being `Ready`. A Deployment should not treat a new Pod as available just because its container started.

Readiness probes check whether an instance can accept new requests. When readiness fails, the Pod is not counted as ready for normal serving and the controller may have to retain old Pods.

Deployment also provides **minReadySeconds**, specifying how long a Pod must remain continuously Ready before being considered Available:

~~~yaml
spec:
  minReadySeconds: 10
~~~

This parameter helps avoid treating a Pod that briefly flips Ready as stable. If the container crashes or readiness fails during that interval, the Pod has not yet met the Available condition.

`minReadySeconds` does not replace the readiness probe. The probe decides Ready; `minReadySeconds` adds a stabilization window before the Deployment treats the Pod as Available.

If the readiness endpoint always returns success too early, the rollout can terminate old Pods before the app can actually serve. If readiness is overly strict or depends on optional services, the rollout may stall even though the app can serve most functions.

## 9. Resources and Scheduling Affect maxSurge

`maxSurge` only permits creating extra Pods at the controller level. The scheduler still must find nodes satisfying the new Pods' requirements.

Reasons surge Pods get stuck in `Pending`:

- Insufficient CPU or memory on nodes.
- Insufficient namespace `ResourceQuota`.
- `LimitRange` or policy rejecting resource settings.
- Node selectors, affinity, or taints/tolerations finding no matching node.
- Pod anti-affinity or topology spread restricting scheduling locations.
- `PersistentVolume` unprovisioned or unable to attach concurrently.
- Exhausted IP addresses or network resource limits.
- Required GPUs, devices, or licenses unavailable.

Therefore, calculate capacity before rollout for both the current workload and the surge. Do not just sum Pod CPU/memory; also include DaemonSets, sidecars, runtime overhead, node limits, and shared resources.

### Terminating Pods Can Still Consume Resources

When the controller scales down old Pods, they may remain in `Terminating` while waiting for graceful shutdown. During that window, processes may still consume CPU, memory, volumes, and network. Consequently, actual resource usage can temporarily exceed `replicas + maxSurge` when accounting for terminating Pods.

If the application has a long termination grace period or slow connection draining, budget for those resources. Counting `maxSurge` alone can underestimate peak rollout capacity.

## 10. Relationship with PodDisruptionBudget

`PodDisruptionBudget` (PDB) and `maxUnavailable` have similar names but control different situations.

- **maxUnavailable** on a Deployment controls how many Pods may be unavailable during a rolling update executed by the Deployment controller.
- **maxSurge** caps extra Pods during a rolling update.
- **PDB** limits how many Pods may be disrupted by voluntary evictions, such as draining a node via the Eviction API.

A PDB does not replace `maxUnavailable`/`maxSurge` and does not directly control Deployment rolling updates. The Deployment controller manages availability according to its declared rollout strategy. Conversely, during node maintenance or draining, the PDB protects the serving Pod count.

PDB example:

~~~yaml
apiVersion: policy/v1
kind: PodDisruptionBudget
metadata:
  name: orders-api
spec:
  minAvailable: 4
  selector:
    matchLabels:
      app: orders-api
~~~

This PDB requires at least four matching Pods to remain available during PDB-controlled voluntary evictions. Ensure the selector matches the intended workload and `minAvailable` does not block node drains indefinitely.

## 11. Relationship with Horizontal Pod Autoscaler

Horizontal Pod Autoscaler (HPA) can change desired replicas based on CPU, memory, or custom metrics. When desired replicas change, the required Pod count and percentage-based rollout limit calculations can also change.

When combining HPA with rolling updates:

- Budget capacity for both autoscaling load spikes and surge Pods.
- Avoid setting quotas tight against normal usage so neither HPA nor rollouts fail to create Pods.
- Monitor desired replicas, updated replicas, available replicas, and Pending Pods.
- Verify HPA is not continuously altering replica counts during rollout and obscuring progress.
- Use metrics reflecting actual load and set appropriate min/max replicas.

HPA scaling replicas up does not replace `maxSurge`. HPA adjusts desired count to match load; the Deployment strategy controls the version replacement process.

## 12. Observing Rollout Progress and Detecting Stalls

A rollout can slow down because new Pods fail to start, readiness fails, images fail to pull, or capacity is lacking. Monitor:

- Desired, updated, ready, and available replicas.
- Old and new Pod counts per ReplicaSet.
- `Pending`, `ContainerCreating`, `CrashLoopBackOff`, or `ImagePullBackOff` Pods.
- Scheduling events and reasons resources cannot be allocated.
- Readiness/liveness probe failures.
- CPU, memory, quotas, storage, IPs, and node capacity.
- Error rate, latency, throughput, and queue backlog.
- Rollout status and elapsed time since start.

Useful commands:

~~~bash
kubectl rollout status deployment/orders-api
kubectl describe deployment orders-api
kubectl get rs -l app=orders-api
kubectl get pods -l app=orders-api -o wide
kubectl describe pod <pod-name>
kubectl get events --sort-by=.lastTimestamp
~~~

`kubectl rollout status` shows whether the rollout has completed or is waiting. `describe` and Events help pinpoint scheduling or probe failures. Check application metrics as well, because rollout completion does not automatically prove business quality.

### progressDeadlineSeconds

A Deployment has **progressDeadlineSeconds** to specify the maximum time without progress before reporting a `ProgressDeadlineExceeded` condition. This helps detect stuck rollouts, though it does not roll back automatically. The pipeline or operator must decide whether to halt, investigate, or recover per runbook.

## 13. Example Comparing Three Configurations

Suppose an API has 6 replicas. These three configurations show different trade-offs:

| Goal | maxUnavailable | maxSurge | Characteristics |
| --- | ---: | ---: | --- |
| Maintain high availability | 0 | 2 | Creates up to two new Pods before scaling down old ones; needs ample spare capacity |
| Balanced | 1 | 1 | Allows dropping one available Pod and creating one extra Pod |
| Prioritize capacity savings | 2 | 0 | Creates no Pods above desired; accepts dropping up to two available Pods during rollout |

### High-Availability Configuration

With `maxUnavailable` = 0 and `maxSurge` = 2, the Deployment can create two new Pods. Only after those new Pods become available can the controller scale down old Pods. If the cluster only has capacity for six Pods total, the two surge Pods may stay `Pending` and the rollout will not advance.

### Balanced Configuration

With `maxUnavailable` = 1 and `maxSurge` = 1, the controller can scale down one old Pod or create one new Pod depending on rollout state. This requires less spare capacity while allowing serving capacity to dip temporarily.

### Capacity-Saving Configuration

With `maxUnavailable` = 2 and `maxSurge` = 0, no Pods are created above desired count. The controller must scale down some old Pods to make room for replacements, so at least two replicas may be unavailable per rollout limit. This fits only when the service can tolerate that capacity drop.

## 14. Common Design Mistakes

**Setting both `maxUnavailable` and `maxSurge` to 0:** A Deployment `RollingUpdate` has no valid way to replace Pods. At least one parameter must be greater than 0.

**Setting a large `maxSurge` without checking capacity:** New Pods stay `Pending` due to insufficient resources or quotas, stalling the rollout.

**Setting a high `maxUnavailable` without accounting for load:** Remaining Pods may be too few to handle traffic, spiking latency and errors.

**Believing `maxUnavailable: 0` guarantees zero downtime:** Node failures, dependency outages, app bugs, and misconfigured readiness can still cause disruption.

**Improper readiness design:** New Pods get marked Ready before actually serving, or get marked NotReady due to non-essential dependencies.

**Ignoring terminating Pods:** Resources remain held during graceful shutdown, pushing peak usage higher than expected.

**Confusing PDB with Deployment rollout budget:** PDB primarily governs voluntary evictions; `maxUnavailable`/`maxSurge` control Deployment rolling updates.

**Ignoring HPA and quotas:** Rising desired replicas or hitting quota limits can prevent surge Pods from scheduling.

**Assuming rollout completion means healthy application:** Verify error rates, latency, business transactions, and which version is actually receiving traffic.

## 15. Checklist for Choosing maxUnavailable and maxSurge

- [ ] Determine desired replicas and minimum replicas required to serve.
- [ ] Estimate traffic, throughput, and load per replica.
- [ ] Choose an acceptable unavailability level during rollout.
- [ ] Choose surge based on CPU, memory, storage, IPs, quotas, and node capacity.
- [ ] Account for terminating Pods and graceful shutdown duration.
- [ ] Confirm readiness probe reflects actual ability to serve.
- [ ] Set `minReadySeconds` if stabilization time is needed before treating Pods as Available.
- [ ] Check image pull, startup time, dependencies, and scheduling constraints.
- [ ] Factor in HPA and node autoscaling effects.
- [ ] Distinguish Deployment rollout budget from PDBs for voluntary evictions.
- [ ] Set `progressDeadlineSeconds` and alerts for slow rollouts.
- [ ] Monitor available replicas, error rate, latency, and throughput during rollout.
- [ ] Prepare rollout stop criteria and rollback/roll-forward plans.

## Conclusion

`maxUnavailable` caps the reduction in available Pods during a rolling update; `maxSurge` caps extra Pods created above the desired count. A low `maxUnavailable` protects availability but can slow rollouts; a high `maxSurge` starts new versions in parallel but requires extra resources. The right choice must reflect replica count, load, readiness, startup duration, quotas, capacity, and the service's degradation tolerance. Combining these two bounds with rollout monitoring and post-release verification enables operators to replace versions in a more controlled manner.
