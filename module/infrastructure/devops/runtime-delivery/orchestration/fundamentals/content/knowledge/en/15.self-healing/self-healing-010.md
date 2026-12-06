# Monitoring Whether the System Has Truly Converged After an Incident

After a Pod is recreated or a node returns to Ready, an incident may look over. However, a single green status does not prove the entire system has recovered. A Deployment may still have old-version Pods; a Service may still lack enough endpoints; a database may not be synchronized yet; HPA may not have reached the needed replica count; or user requests may still fail even though every Pod is Running.

In Kubernetes, **convergence** is the process by which actual state reaches and sustains desired state. A controller may have finished its portion of work in the control plane, while data, traffic paths, and business behavior still need verification. Therefore, post-incident monitoring must combine resource states, workload states, nodes, endpoints, dependencies, metrics, and user-perspective checks.

In the **DevOps Orchestration Fundamentals** module, learners explore how clusters maintain desired state, self-heal, and diagnose failures. This lesson focuses on verifying that a system has truly converged after recovery, spotting deceptive temporary green states, and deciding when sufficient evidence exists to close an incident.

## Learning Objectives

After this lesson, learners can:

- Explain the difference between a single recovery action succeeding and the system reaching stable convergence.
- Inspect `observedGeneration`, replica status, and workload controller conditions.
- Verify that nodes, Pods, EndpointSlices, HPA, PDBs, and dependencies have returned to their desired states.
- Combine metrics, logs, traces, and synthetic checks to evaluate behavior from the user's perspective.
- Define a stability observation window before concluding an incident is resolved.
- Build a layered recovery verification checklist and archive post-incident evidence.

## 1. What Does True Convergence Mean?

A system is considered converged when relevant components have reached their target states and maintained those states long enough under representative load. To evaluate this, answer at least four questions:

1. **Has the control plane observed the new configuration?** Has the controller processed the resource's current generation, or is it still acting on an old state?
2. **Has the workload reached the desired count and state?** Have replicas been created, updated, made Ready, and made Available in full?
3. **Have traffic paths and dependencies recovered?** Does the Service have matching endpoints, is networking working, is storage mounted, and are dependent services responding?
4. **Is the application serving properly?** Have error rates, latency, throughput, and business checks returned to acceptable levels?

The process can be viewed across layers:

```mermaid
flowchart TD
    A[Desired state changes or recovery begins] --> B[Control plane observes new generation]
    B --> C[Controllers and scheduler reconcile workload]
    C --> D[Nodes and containers reach desired state]
    D --> E[Service and EndpointSlice update traffic path]
    E --> F[Dependencies and data verified]
    F --> G[Metrics and synthetic tests confirm service]
    G --> H{Stable across observation window?}
    H -->|No| I[Continue investigation and monitoring]
    I --> B
    H -->|Yes| J[Record evidence and close incident]
```

Convergence is not simply a controller reporting success. It is the outcome of multiple layers aligning. If a Deployment has enough replicas yet the Service has no Ready endpoints, users still cannot reach it. If endpoints work yet the database is unsynchronized, the application may return stale data or fail transactions.

## 2. Distinguishing Desired State, Observed State, and Actual State

In Kubernetes, `spec` generally describes desired state, while `status` reflects what the controller or node has observed and reported. These fields help determine how far the controller has processed the latest request.

### Generation and observedGeneration

Whenever a resource's spec changes, Kubernetes increments `metadata.generation`. Some resource statuses include `observedGeneration`, indicating which generation the controller has processed. If `observedGeneration` is less than `metadata.generation`, the controller may not yet have finished processing the latest configuration.

This is a useful signal, though not sole proof of convergence. `observedGeneration` matching generation only shows the controller saw that spec version; the workload can still be unready, missing endpoints, or failing business logic.

### Desired Replicas and Replica Status

For replicated workloads, compare desired counts with created, updated, Ready, and Available counts. Different status fields have distinct meanings:

- `replicas`: number of Pods belonging to the workload as tracked by the controller.
- `updatedReplicas`: number of Pods running the new Pod template.
- `readyReplicas`: number of Pods with the Ready condition.
- `availableReplicas`: number of Pods considered Available per controller criteria, potentially affected by `minReadySeconds`.

Never use raw existing Pod count alone to draw conclusions. Pods can exist while unscheduled, before containers start, unready, or not yet Available.

## 3. Verifying a Deployment After Recovery

Deployment is typically the controller managing stateless applications. After an incident or rollout, confirm the controller has observed the new spec and new replicas have replaced old ones.

Example checks when a Deployment expects three replicas:

| Signal | Expected State | Meaning |
|---|---|---|
| `metadata.generation` and `status.observedGeneration` | Equal | Controller has observed the current generation |
| `spec.replicas` | 3 | Desired replica count |
| `status.updatedReplicas` | 3 | All three replicas use the new Pod template |
| `status.readyReplicas` | 3 | All three Pods are Ready |
| `status.availableReplicas` | 3 | All three Pods satisfy the Available condition |
| Old ReplicaSet | Scaled down to 0 if rollout replaced the whole template | No old replicas unexpectedly serving |
| Deployment conditions | No `ProgressDeadlineExceeded` | Rollout has not failed due to exceeding deadline |

Basic commands:

```bash
kubectl rollout status deployment/catalog
kubectl get deployment catalog
kubectl describe deployment catalog
kubectl get replicasets -l app=catalog
kubectl get pods -l app=catalog -o wide
```

`kubectl rollout status` waits for rollout progress to complete per controller status. Afterward, still verify replica status, Pod Ready states, endpoints, and application behavior.

Note: the condition `Progressing=True` can still remain after a rollout finishes, with a reason such as `NewReplicaSetAvailable`. Do not assume Progressing always means a rollout is still in progress. Inspect `reason`, `message`, `observedGeneration`, replica counts, and the `Available` condition together.

To inspect generation and replica counts quickly:

```bash
kubectl get deployment catalog -o jsonpath='{.metadata.generation}{" / "}{.status.observedGeneration}{" replicas="}{.status.replicas}{" updated="}{.status.updatedReplicas}{" ready="}{.status.readyReplicas}{" available="}{.status.availableReplicas}{"\n"}'
```

If the controller has observed the generation yet `updatedReplicas` is below desired replicas, the rollout has not finished replacing Pods. If `updatedReplicas` is complete yet `readyReplicas` is low, investigate startup, readiness, resource pressure, dependencies, or volumes on the new Pods.

## 4. Verifying StatefulSet, Job, and DaemonSet

Not every workload shares the same convergence criteria.

### StatefulSet

StatefulSets should be verified by replica count, Ready state, revision, and Pod identity. Useful fields include `currentReplicas`, `readyReplicas`, `updatedReplicas`, `currentRevision`, and `updateRevision`.

```bash
kubectl get statefulset database
kubectl describe statefulset database
kubectl get pods -l app=database -o wide
kubectl get pvc
```

If `updateStrategy` is RollingUpdate, confirm Pods updated to the new revision and required ordinals are Ready. For databases, Pod Ready does not prove data replicas have synchronized or quorum is stable. Inspect replication status, lag, leader/follower roles, and integrity using the database's native tools.

### Job

For Jobs, convergence criteria are typically reaching `spec.completions` or `Complete=True`. If a Job fails, inspect the `Failed` condition, `backoffLimit`, attempt count, and Pod logs.

```bash
kubectl get jobs
kubectl describe job data-repair
kubectl get pods -l job-name=data-repair
```

A Job with `Complete=True` proves the controller saw Pods complete per Job criteria, not that external side effects are valid. Verify the data or business outcome the Job was supposed to perform.

### DaemonSet

DaemonSets generally need one Pod on every eligible node. Fields such as `desiredNumberScheduled`, `currentNumberScheduled`, `updatedNumberScheduled`, `numberReady`, and `numberAvailable` reveal whether platform agents cover all nodes.

```bash
kubectl get daemonset -A
kubectl describe daemonset <daemonset-name> -n <namespace>
```

If a new node was added yet the DaemonSet has no Ready Pod on it, network agents, log collectors, or security agents may not be fully operational there. Cluster-wide Ready counts can hide a specific node missing its agent; verify node by node.

## 5. Checking Nodes and Cluster Capacity

After a node incident, confirm nodes returned to suitable states and workloads rebalanced properly.

```bash
kubectl get nodes
kubectl describe node <node-name>
kubectl get pods -A -o wide
```

Signals to check:

- Node condition `Ready=True`.
- No unexpected `MemoryPressure`, `DiskPressure`, or `PIDPressure`.
- Kubelet continues sending heartbeats and node leases are updated.
- Nodes have suitable `Allocatable` capacity without severe resource shortages.
- Critical Pods are distributed across nodes/failure domains per design.
- No replacement Pods stuck `Pending` due to missing CPU, memory, volume topology, or taints/tolerations.

A node showing `Ready=True` can still be under heavy load or tight on disk space. Check CPU, memory, filesystem, network, and Pod counts. If a node recovered while all critical replicas remain piled onto one node or zone, the system remains exposed to another similar failure.

## 6. Verifying Service and EndpointSlice

Once Pods are Ready, confirm the Service actually includes those replicas in its endpoint set. Wrong selectors, unmet readiness, or slow EndpointSlice updates can prevent the Service from routing traffic as intended.

```bash
kubectl get service catalog
kubectl get endpointslice -l kubernetes.io/service-name=catalog -o wide
kubectl get endpointslice -l kubernetes.io/service-name=catalog -o yaml
```

Check:

- Service selectors match the labels of the intended Pods.
- EndpointSlice has the expected addresses and ports.
- `ready` condition matches Pod states.
- No unexpected stale or terminating endpoints remain.
- In-cluster clients resolve DNS and connect to the Service successfully.
- If using an ingress/gateway/external load balancer, health checks and backend pools have also updated.

A valid EndpointSlice still does not prove business requests succeed. Call the Service from a representative client and inspect responses, latency, error codes, and target Pod logs.

## 7. Verifying Autoscaling and PodDisruptionBudget

After high load or node failures, HPA may still be adjusting replicas. Check both HPA status and cluster responsiveness.

```bash
kubectl get hpa -A
kubectl describe hpa catalog -n shop
```

Key signals include:

- `currentReplicas` and `desiredReplicas` converging toward expected targets.
- Current metrics being collected cleanly.
- `AbleToScale` and `ScalingActive` conditions free of errors.
- Whether `ScalingLimited` indicates replicas are capped by min/max or policy.
- Whether new Pods are scheduled and Ready rather than stuck Pending.

HPA reaching `desiredReplicas` does not mean all Pods are ready to serve. HPA adjusts desired counts based on metrics; workload controllers, the scheduler, and nodes still have to finish creating and running the Pods.

For PDBs, check allowed disruptions before resuming drains or maintenance:

```bash
kubectl get pdb -A
kubectl describe pdb catalog-pdb -n shop
```

If `disruptionsAllowed` is 0, voluntary evictions may be blocked. PDBs protect ready Pod counts during maintenance; they do not prove the service is healthy or protect against unexpected node failures.

## 8. Checking Dependencies and Data

Ready Pods do not guarantee every dependency is healthy. Post-incident, inspect components the application relies on for business work:

- Database: connection pools, query latency, replication lag, leader/quorum, and transaction errors.
- Message broker: consumer lag, partition assignments, backlogs, and publish/consume health.
- Cache: hit rate, evictions, connectivity, and cache data validity.
- DNS and service discovery: name resolution, endpoints, and response times.
- Storage: Bound PVCs, volume attach/mount, latency, IOPS, free capacity, and read/write ability.
- External services: API providers, secret managers, object storage, and identity systems.

For stateful workloads, verify data rather than Pod status alone:

1. Volumes are attached to the right workload and node/topology.
2. The application completed recovery after restarting.
3. Replication or quorum meets operational criteria.
4. No transactions are hung or abnormally backed up.
5. Safe read/write checks pass procedurally.
6. Latest backups and recovery points still meet policy.

Do not run arbitrary write tests against production volumes. Use native health checks, controlled test transactions, or isolated restore environments to verify data.

## 9. Verifying with Metrics, Logs, Traces, and Synthetic Checks

Kubernetes states show what controllers and nodes observe. Observability shows how the application actually performs.

### Metrics: Measuring Service Quality

Watch signals such as:

- Request rate and throughput.
- Error rate by HTTP status or business error type.
- Latency p50, p95, and p99.
- CPU, memory, throttling, OOMs, disk I/O, and networking.
- Connection counts, queue depth, database connection pools, and consumer lag.
- Pod restart counts, readiness transitions, Pending duration, and eviction counts.

Compare against pre-incident baselines or SLOs. A system can show a low error rate when traffic is near zero; always inspect traffic volume alongside synthetic requests to avoid false conclusions.

### Logs: Finding Remaining Errors

Logs surface lingering errors, retry storms, timeouts, connection refused errors, schema mismatches, or startup faults. After Pods are replaced, check logs of both new Pods and dependent components. An error may have vanished from the workload yet persist in the database, gateway, or worker queue.

### Traces: Inspecting Request Paths

Distributed traces verify requests traversing gateways, services, databases, and brokers. Post-incident, a trace can reveal one hop still running slow even after Pods are Ready—providing concrete evidence of which layer has not converged.

### Synthetic Checks: Testing from the Client Perspective

Synthetic checks send periodic requests across real or representative user paths. A test suite can verify:

- DNS and TLS work.
- Public or internal endpoints return right responses.
- A synthetic read/write business flow completes.
- Requests traverse the gateway and reach the intended backends.
- Response times and error rates stay within thresholds.

Internal Pod probes do not replace synthetic checks. Probes primarily inform local kubelet decisions; synthetic checks verify the broader end-to-end path.

## 10. Using a Stability Observation Window to Avoid Premature Closure

Once statuses turn green, keep monitoring for a window tailored to the system. The window should be long enough to cover:

- At least several metric scrape and alert evaluation cycles.
- A representative traffic period, not just an off-peak lull.
- Time for pending retries/backoff or queues to drain backlogs.
- Health check and endpoint update cycles.
- Time for database replication or cache warm-up to stabilize.

No single fixed duration fits every system. Stateless services with few dependencies may need shorter windows; payment systems, databases, or queue processors may require longer checks to confirm transactions, lag, and backlogs have stabilized.

A practical approach is pre-defining incident closure criteria: error rate below threshold, p95/p99 latency within SLO, all replicas Ready/Available, no abnormal new restarts/evictions, queue lag back to normal, and consecutive passing synthetic checks across the chosen window.

## 11. Example: Verifying a Service After Losing a Node

Suppose the `catalog` service runs four replicas across three nodes. One node disconnects, affecting two Pods. After the control plane detects the failed node, the ReplicaSet creates replacement Pods on the remaining nodes.

Do not declare recovery merely because Deployment shows `4/4`. Verify sequentially:

1. **Workload:** Deployment has observed current generation; `updatedReplicas`, `readyReplicas`, and `availableReplicas` equal four; rollout has no failure conditions.
2. **Nodes:** Remaining nodes are Ready, free of MemoryPressure/DiskPressure, and have enough allocatable capacity for four Pods.
3. **Distribution:** Pods are not all packed onto a single node if design requires dispersion.
4. **Service:** EndpointSlice has four Ready endpoints and clients call the Service successfully.
5. **Dependencies:** Databases, caches, and brokers show no errors or abnormal lag spikes from concentrated load.
6. **Application:** Request rate returns to normal, error rate drops, and p95/p99 latency meets SLO.
7. **Stability:** No new Pod restarts, endpoint flapping, or recurring alerts occur during the observation window.

Inspection commands:

```bash
kubectl get deployment catalog
kubectl rollout status deployment/catalog
kubectl get pods -l app=catalog -o wide
kubectl get nodes
kubectl get endpointslice -l kubernetes.io/service-name=catalog
kubectl get hpa catalog -n shop
kubectl get events -A --sort-by=.lastTimestamp
```

If all Pods are Ready yet latency stays high, remaining nodes may be overloaded or dependencies may be strained under shifted load. In that case, the control plane restored replicas while the user-facing service has not converged. Add capacity, rebalance placement, or remediate dependencies before closing the incident.

## 12. Verification Checklist Before Closing an Incident

| Layer | Verification Question | Suggested Evidence |
|---|---|---|
| Config/controller | Has the controller observed the latest generation? | `observedGeneration`, conditions, rollout status |
| Workload | Are enough new replicas Ready and Available? | Deployment/StatefulSet/DaemonSet status, Pod conditions |
| Node | Are relevant nodes Ready with remaining capacity? | Node conditions, allocatable, pressure, and metrics |
| Scheduling | Are any Pods Pending or placement constraints unmet? | Pod Events, node affinity, taints, topology |
| Storage | Are volumes attached/mounted and data valid? | PVC/PV, CSI events, application recovery checks |
| Network/service | Are EndpointSlice and Service/gateway paths valid? | Endpoint conditions, DNS, connection tests |
| Dependency | Are databases, brokers, caches, and external APIs stable? | Replication lag, queue lag, error/latency metrics |
| Application | Do requests and business operations succeed? | Logs, traces, synthetic checks, business metrics |
| Stability | Has state held steady over the observation window? | No recurring alerts, abnormal restarts, or evictions |
| Operations | Are root cause, actions, and remaining risks documented? | Incident timeline, change records, follow-up actions |

This checklist should be tailored to each service's criticality and architecture. Not every workload needs the same replica count or synthetic test suite, but every criterion needs verifiable evidence.

## 13. Misleading Green Signals

**Deployment Available=True yet requests still fail.** The Available condition reflects Available Pods per the controller; it does not measure full business flows or dependencies.

**Pod Running yet not Ready.** Containers are running, but readiness or readiness gates have not passed; the Pod may not yet participate in the Service.

**HPA increased desiredReplicas yet Pods stay Pending.** HPA decided to scale, but the scheduler has not found nodes or the cluster lacks capacity.

**Node Ready yet still overloaded.** Ready only reflects node health conditions; CPU, memory, disk, or network may still be at critical levels.

**EndpointSlice has enough endpoints yet clients still fail.** Inspect dataplane, network policies, gateways, TLS, DNS, and application logs.

**Backup job Complete yet data unverified.** Job completion does not prove restores work or data is consistent.

**Alerts cleared yet backlogs remain.** Queues, retries, or reconciliation may still have pending work; monitor processing rate and backlog drain.

## 14. Recording Evidence and Post-Recovery Improvements

When concluding the system has converged, record:

- Incident start time, detection time, and recovery times per layer.
- Configuration changes or actions taken.
- Post-recovery generation/revision and replica statuses.
- Related nodes, endpoints, storage, and dependencies.
- Metrics before, during, and after the incident; when alerts returned to normal.
- Synthetic check or business test outcomes.
- Stability observation window and closure criteria used.
- Remaining risks, preventive actions, and owners.

If recovery relied on temporarily adding replicas or nodes, note clearly whether that change is temporary or the new operating baseline. Post-incident, you may need to tune requests, HPA, capacity headroom, topology spread, PDBs, probes, or backup workflows. Track follow-up items as distinct actions with clear goals and verification criteria.

## 15. Operational Principles

- **Confirm controllers saw the new config:** cross-check generation and observedGeneration.
- **Check genuinely ready replicas:** compare desired, updated, ready, and available counts.
- **Verify the full path:** nodes, Pods, EndpointSlices, Services, gateways, and dependencies.
- **Evaluate stateful data:** verify volumes, replication, quorum, backups, and integrity.
- **Use multi-layer observability:** combine metrics, logs, traces, and synthetic checks.
- **Observe through a stability window:** avoid closing incidents on a single green check.
- **Record evidence:** archive states, timestamps, metrics, and business outcomes for audits and improvements.

A system only truly converges after an incident when controllers have processed the latest configuration, workloads and nodes reach desired state, traffic paths and dependencies work, data is valid, and the service meets SLOs across a stability observation window. Combining Kubernetes evidence with application signals lets operators distinguish resource-level recovery from recovery as users actually experience it.
