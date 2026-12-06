# Gradually Replacing Replica Groups with Rolling Deployment

Rolling deployment is a strategy for replacing application versions by groups of replicas. The orchestrator creates some new instances, waits for them to start up and reach a ready state, and only then gradually scales down old instances. The process repeats until the entire serving group is running the new version. During the transition period, both versions can coexist and process traffic together.

This strategy enables updating an application without stopping the entire service at once. However, continuous availability depends on replica count, spare capacity, readiness, traffic routing, and compatibility between the two versions. Rolling deployment does not automatically guarantee zero downtime; the team must design and verify each condition to avoid degrading serving capacity or causing errors during replacement.

## 1. What Problem Does Rolling Deployment Solve?

Suppose a service is running six replicas of version 2.3.0. Stopping all six replicas before starting version 2.4.0 would take the service offline during the replacement window. With rolling deployment, the orchestrator replaces parts incrementally:

1. Create one or a group of replicas of version 2.4.0.
2. Wait for the new replicas to start and pass readiness checks.
3. Allow the new replicas to receive traffic.
4. Stop a portion of version 2.3.0 replicas.
5. Repeat until no old replicas remain.

In this example, the service can keep close to six ready replicas while the number of new replicas grows gradually. If the new version fails to start, the orchestrator can halt replacement progress and keep the remaining old replicas active.

Rolling deployment typically fits services running multiple replicas behind a load balancer or service. It reduces the need to maintain two complete environments like Blue-Green, though it still requires some additional capacity for version overlap.

## 2. Sequence of a Rolling Update

An update can be viewed through the state of the replica pool:

~~~text
Before rollout:
v2.3  v2.3  v2.3  v2.3  v2.3  v2.3

Create new replica:
v2.3  v2.3  v2.3  v2.3  v2.3  v2.3  v2.4

New replica Ready, remove one old replica:
v2.3  v2.3  v2.3  v2.3  v2.3  v2.4

Continue replacing incrementally:
v2.3  v2.3  v2.3  v2.4  v2.4  v2.4

Complete:
v2.4  v2.4  v2.4  v2.4  v2.4  v2.4
~~~

This is a logical illustration; the number of replicas created and stopped at each step depends on rollout policy, readiness status, and actual capacity. An actual rollout may replace multiple Pods simultaneously or pause if the new version fails conditions.

Key states to distinguish:

- **Created:** the new workload has been created.
- **Scheduled:** the new instance has been placed onto a node or host.
- **Started:** the process has started running.
- **Ready:** the instance meets conditions to receive traffic.
- **Available:** the instance has maintained ready status long enough per workload policy.
- **Terminating:** the old instance is draining and closing resources.

Old replicas should not be stopped simply because new ones were created or processes started. Readiness must reflect the minimum condition to serve traffic; with `minReadySeconds`, the controller can also wait for the instance to stay Ready before considering it Available.

## 3. Choosing How Many Replicas to Replace per Batch

Batch size determines rollout speed and risk exposure. Replacing fewer replicas at a time limits blast radius and eases observation, but prolongs release duration. Replacing more replicas finishes faster, but if the new version has a bug, more users or requests can be affected at once.

When selecting batch size, consider:

- Total replica count and current load.
- Remaining capacity if some replicas are temporarily unready.
- Startup and verification time of the new version.
- Acceptable request error rate and latency.
- Compatibility level between old and new versions.
- Ability to halt the rollout upon bad signals.
- Total time required to complete the release.

For services with few replicas, replacing a single replica can represent a large fraction of total capacity. For services with many replicas, replacing a small group can provide a natural canary signal, though the team still needs to ensure new replicas are distributed across appropriate failure domains.

## 4. maxSurge and maxUnavailable in Kubernetes

A Kubernetes Deployment uses two parameters to control rolling updates:

- **maxSurge:** maximum number of extra Pods allowed above the desired replica count during an update.
- **maxUnavailable:** maximum number of Pods allowed to be unavailable relative to the desired replica count during an update.

These two parameters define the trade-off between temporary capacity and the number of replicas that must remain ready. A large `maxSurge` typically requires extra resources to run new Pods while old Pods still exist. A large `maxUnavailable` allows scaling down old Pods sooner, but reduces available capacity during the rollout.

Example with a six-replica Deployment:

| Configuration | Expected Impact |
|---|---|
| `maxSurge: 2, maxUnavailable: 0` | Can create up to two extra Pods; rollout aims not to actively drop Available Pods below six |
| `maxSurge: 1, maxUnavailable: 1` | Allows one extra Pod and at most one unavailable Pod; balances resources and capacity |
| `maxSurge: 0, maxUnavailable: 2` | Creates no Pods above desired replicas; may reduce available Pods by up to two during update |

Kubernetes accepts absolute counts or percentages. With percentages, `maxSurge` rounds up while `maxUnavailable` rounds down. Therefore, check actual outcomes for small replica counts. With one replica, percentage values can effectively translate to one surge Pod and zero unavailable Pods due to rounding rules.

At least one of the two values must allow updates to proceed; a configuration disallowing both extra Pods and reducing old Pods will prevent the rollout from advancing. Choosing values must also factor in capacity, PDBs, autoscaling, and cluster topology.

## 5. Deployment Configuration Example

The manifest below illustrates a rolling update for a six-replica service:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: order-api
spec:
  replicas: 6
  minReadySeconds: 10
  progressDeadlineSeconds: 600
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 2
      maxUnavailable: 0
  selector:
    matchLabels:
      app: order-api
  template:
    metadata:
      labels:
        app: order-api
    spec:
      containers:
        - name: app
          image: registry.example.com/order-api@sha256:VERIFIED_DIGEST
          ports:
            - containerPort: 8080
          readinessProbe:
            httpGet:
              path: /health/ready
              port: 8080
            periodSeconds: 5
            failureThreshold: 3
~~~

`VERIFIED_DIGEST` is a placeholder for the digest verified by the pipeline. The manifest illustrates key fields; real configurations should add resource requests/limits, liveness or startup probes where appropriate, security context, network settings, and other operational attributes.

In this example, the controller can create up to two Pods above the desired count and will not actively reduce Available Pods below six under normal rollout conditions. If the cluster lacks resources to schedule new Pods, the rollout can wait; this is better than stopping old Pods too early and reducing capacity.

## 6. Readiness Determines When Traffic Shifts

The readiness probe answers whether an instance can currently accept requests. When the probe fails, the Pod is not considered a ready Service endpoint in Kubernetes. When the probe succeeds, the endpoint can be added back to the serving pool.

Readiness should check conditions genuinely required to serve, such as:

- Application initialization is complete.
- Required configuration has been loaded and validated.
- Essential dependencies are usable.
- Listeners and request-handling components are active.
- Required schemas or protocols are compatible with the current version.

Readiness should not run heavy queries or depend on every optional service. If a non-essential service fails temporarily while the application has a safe fallback, marking the entire instance NotReady can needlessly reduce capacity.

An overly sensitive probe can cause Pods to flap in and out of endpoints; an overly lenient probe can send traffic to instances not yet able to serve. Test under slow startup, dependency disruption, and high load scenarios.

## 7. Compatibility When Two Versions Run Concurrently

During a rolling update, old and new versions typically coexist for a period. Therefore, all shared interfaces must remain compatible during the transition:

- Clients may send requests to both old and new versions.
- Internal services may call an API currently being updated.
- Old and new workers may consume messages from the same queue.
- Both versions may read from and write to the same database.
- Cache entries may be written by one version and read by the other.

If the new version renames an API field or changes a message schema incompatibly, a service still running the old version may fail when receiving new data. Favor additive changes first, migrate producers/consumers gradually, and only then remove the old format.

For databases, the expand–migrate–contract pattern preserves compatibility: add new structures while old code still works; deploy code capable of reading old and new data; migrate data; and remove old structures only after all old instances are gone. Rolling back an image does not undo a destructive migration.

## 8. Combining Rollout with Graceful Shutdown

When the controller scales down old replicas, removed Pods or instances need to leave the serving pool cleanly. This process includes:

1. Marking the old instance as no longer accepting new traffic.
2. Waiting for routing or the load balancer to update endpoint status.
3. Allowing in-flight requests to finish within the drain window.
4. Stopping new job pickup from queues and finishing or handing off current jobs.
5. Closing listeners, connection pools, and resources.
6. Terminating the process before the termination grace period expires.

If old instances are killed immediately upon replica reduction, in-flight requests may be reset. If draining takes too long, rollout slows down and old resources remain held. Application, load balancer, and platform timings must be coordinated within the same budget.

## 9. Capacity and Placement During the Overlap Period

A rolling update may need more resources than steady state because new Pods are created before old Pods are stopped. Capacity must suffice for:

- Old replicas still serving.
- New replicas starting up or already ready.
- Sidecars, init containers, and platform components.
- Traffic spikes or HPA scaling during the rollout.
- Database connections, caches, brokers, and shared quotas.

A cluster with spare aggregate CPU may still fail to schedule new Pods due to memory, affinity, topology spread, volumes, or quotas. Therefore, check allocatable capacity and placement constraints, not just nominal total resources.

If capacity is tight, reduce `maxSurge`, add nodes, or split the rollout into smaller groups. Increase `maxUnavailable` only if the remaining replicas can still handle load and meet availability requirements. Do not lower resource requests without metrics proving current settings are excessive.

## 10. Tracking Progress and Detecting Stuck Rollouts

A rollout can stall because new Pods are Pending, image pulls fail, readiness fails, dependencies are unavailable, or capacity is lacking. Teams should monitor:

- Desired, current, updated, ready, and available replicas.
- Counts of active old and new Pods.
- Pending Pods and scheduler placement failure reasons.
- Image pull errors, crash loops, and restart counts.
- Readiness probe failures and startup durations.
- CPU, memory, quotas, and connection pools.
- Request rate, error rate, and latency by version.
- Migration status and dependency compatibility.

In Kubernetes, observation commands include:

~~~bash
kubectl rollout status deployment/order-api
kubectl get deployment order-api
kubectl get pods -l app=order-api
kubectl describe deployment order-api
~~~

These commands only read status. When investigating a specific Pod, check events and logs to distinguish scheduling, image pull, startup, probe, or application errors. Avoid repeatedly restarting Pods without identifying the root cause.

`progressDeadlineSeconds` lets a Deployment report when a rollout makes no progress within the configured period. It is a status signal; it does not automatically roll back every application. Pipelines or operators need a clear next action when the deadline is exceeded.

## 11. Pausing, Resuming, and Rolling Back

When a batch of new Pods has been created but metrics are inconclusive, the team can pause the rollout to hold the current state while investigating. Pausing limits the scope of change; it does not automatically shift traffic back to the old version.

Common decisions:

| Situation | Action |
|---|---|
| New Pods not Ready yet due to slow dependency startup, within deadline | Wait within limits and monitor cause |
| New Pods Pending due to lack of capacity | Keep old Pods, add capacity, or adjust batch after review |
| Readiness failing due to misconfiguration | Halt rollout, fix configuration, or re-release |
| Error rate or business failures rising sharply | Halt rollout expansion and evaluate rollback |
| Rollout stable, sufficient verification samples | Proceed with replacing remaining batches |

Rollback usually redeploys the previous revision or artifact. Before doing so, verify that data and APIs remain compatible with the old version. If a migration altered schemas such that the old version cannot read them, rolling back the application can worsen the incident; a forward fix or data recovery per runbook may be needed.

In Kubernetes, rollout management commands can include:

~~~bash
kubectl rollout pause deployment/order-api
kubectl rollout resume deployment/order-api
kubectl rollout history deployment/order-api
kubectl rollout undo deployment/order-api
~~~

These commands illustrate pausing, resuming, viewing history, and undoing a Deployment. Confirm the right cluster, namespace, revision, and release policy before running mutating commands. `rollout undo` does not undo database migrations, sent messages, or external side effects.

## 12. Common Causes of Rolling Deployment Failures

### Readiness Does Not Reflect Serving Ability

Pods are marked Ready too early and receive traffic before initialization completes; or probes are too strict and healthy Pods get dropped repeatedly. Design lightweight check endpoints representative of serving conditions.

### Insufficient Resources for New Pods

New Pods stay Pending, preventing the controller from advancing. Check allocatable capacity, resource requests, topology, quotas, and dependency resources.

### Incompatible Versions

Incompatible API, message, or schema changes cause errors while both versions run together. Design changes for compatibility and contract only after old versions leave the system.

### Application Fails to Shut Down Gracefully

Old Pods are terminated while still processing requests or jobs. Coordinate readiness, connection draining, termination signals, and termination grace period.

### Rollout Too Fast

Too many new Pods receive traffic before the team has enough observation samples. Reduce batch size, add verification time, or use automated metric-based stops.

### Checking Only Controller Status

The Deployment reports completion, yet business flows still fail. Add post-release smoke tests, synthetic checks, metrics, and data verification.

## 13. When Should You Use Rolling Deployment?

Rolling deployment is generally suitable when:

- The application runs multiple replicas and can serve during partial replacement.
- Old and new versions are compatible during the overlap window.
- Reliable health/readiness checks exist.
- Sufficient capacity exists for surge, or a controlled level of unavailability is acceptable.
- The load balancer or service can exclude unready instances.
- Shutdown procedures can drain requests and jobs.
- The team has per-version metrics to detect faults.

This strategy may be unsuitable if the application runs a single instance that cannot run two versions simultaneously, if migrations are incompatible, or if instant cutover requires an isolated replacement environment. In those cases, consider Recreate, Blue-Green, or another rollout approach based on availability requirements and cost.

## 14. Example: Updating a Six-Replica Order API to a New Version

An order API service is running six replicas of version 2.3.0. The team prepares to release 2.4.0, which adds a delivery notes field. The new version can read both old and new schemas; a migration already added the column in a way compatible with the old version.

**Preparation:** CI builds artifact 2.4.0, records the digest in the release manifest, runs tests, and deploys to staging. The team verifies resource requests, readiness probes, database connection budgets, and shutdown durations.

**Start rollout:** The Deployment uses `maxSurge` of 2 and `maxUnavailable` of 0. The controller creates two new Pods while the six old Pods remain. The two new Pods must pass startup and readiness; afterward they are counted as available per policy.

**Replace old batch:** once capacity and health checks pass, the controller scales down a portion of old Pods. The old app stops accepting new requests, drains in-flight requests, and exits. The controller continues creating new Pods and removing old Pods in update waves.

**Monitoring:** the team compares error rate, p95 latency, database connections, order creation rate, and worker errors by version. If a new Pod fails to become Ready due to a config error, the rollout stops advancing and remaining old Pods keep serving.

**Completion:** once all six new replicas are Available, no old Pods remain in the group, and smoke tests pass, the team confirms the release. The old data column is removed only in a subsequent release once no instances depend on it.

This example shows that rolling deployment is a conditional replacement sequence. Each new batch must prove it can serve before old batches are reduced; data and protocols must remain compatible throughout the overlap period.

## 15. Checklist for a Rolling Deployment

Before and during a rollout, the team can review:

- [ ] New artifact has a verified version and digest.
- [ ] Replica count, `maxSurge`, and `maxUnavailable` match capacity and availability requirements.
- [ ] Cluster has sufficient allocatable resources, quotas, and placement conditions for new Pods.
- [ ] Readiness probe accurately reflects traffic-serving readiness; startup probe is used if startup is slow.
- [ ] Old and new versions are compatible across APIs, messages, caches, and data schemas.
- [ ] Migrations are tested and follow an appropriate expand–migrate–contract plan.
- [ ] Load balancer sends traffic only to ready endpoints.
- [ ] Graceful shutdown and connection draining allow in-flight requests/jobs to finish or hand off.
- [ ] Metrics and logs can be segmented by version or release ID.
- [ ] Rollout stop conditions exist when readiness, capacity, or business metrics fail.
- [ ] Rollback plan accounts for schemas, data, and external side effects.
- [ ] After rollout, readback confirms all replicas run the expected digest and smoke tests pass.

Rolling deployment replaces versions by groups of replicas to keep the service running during updates. Its effectiveness comes from coordinating the proper order of creation, readiness verification, traffic shifting, and old-instance termination. When batch size, `maxSurge`, `maxUnavailable`, capacity, and compatibility are planned ahead, teams can limit blast radius, detect issues early, and complete releases in a verifiable state.
