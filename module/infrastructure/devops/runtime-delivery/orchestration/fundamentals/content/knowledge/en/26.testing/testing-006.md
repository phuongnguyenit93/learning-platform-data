# Controlled Testing of Replica Loss, Node Loss, and Intermittent Connectivity

## Why Proactively Test These Failure Modes?

In Kubernetes, a workload configured with multiple replicas, a PodDisruptionBudget (PDB), readiness probes, and multi-zone nodes can still stop serving when a Pod disappears, a node loses connectivity, or services lose reachability to one another. Declarative manifests express how the system should behave; fault testing verifies how the application, control plane, network, and storage actually behave when conditions change.

Testing replica loss, node loss, and connectivity interruptions forms the foundation of resilience testing. These tests answer concrete questions:

- When a Pod stops abruptly, does the controller spin up a replacement and does the Service stop routing to unready endpoints?
- When a node stops functioning, do workloads reschedule onto healthy nodes within target time?
- When two services lose connectivity or suffer high latency, does the application time out, retry, and recover properly?
- During the fault, does data stay consistent, are requests duplicated, and do surviving replicas overload?

**Controlled testing** starts from a hypothesis, bounds the fault scope, observes preselected signals, and enforces explicit stop criteria. The aim is verifying a specific operational property—not creating random outages just to see what happens.

## Distinguishing Three Fault Categories to Verify

| Fault Type | What It Simulates | Kubernetes Mechanisms Involved | Application Risks to Verify |
|---|---|---|---|
| Replica loss | A Pod or container stops serving | Deployment/ReplicaSet/StatefulSet, kubelet, readiness, EndpointSlice | Dropped in-flight requests, cold starts, surviving replica overload, duplicate processing |
| Node loss | A worker stops running or loses control plane contact | Node conditions, taints, eviction, scheduler, node controller, storage attach/detach | Simultaneous disruption of multiple Pods, capacity shortfall, split-brain, undetached volumes |
| Connectivity disruption | A path between client and service or between two services drops or slows | CNI, Service dataplane, NetworkPolicy, DNS, Gateway/mesh | Timeouts, retry storms, circuit breakers, stale connections, message redelivery |

All three fault types can produce similar symptoms such as request timeouts, yet their recovery mechanisms differ. Deleting a Deployment-managed Pod normally triggers the ReplicaSet to create a new Pod. Draining a node is a voluntary eviction subject to PDB constraints. Sudden node loss is an involuntary disruption. Connectivity loss between two services can happen while both Pods remain `Running` and `Ready`.

## Designing Hypotheses and Pass Criteria

Never start with vague statements like "the app must stay up forever." Write measurable hypotheses tied to business capabilities and recovery times.

Example hypothesis for replica loss:

> When one API Pod in a three-replica Deployment in staging is deleted, the Service retains at least two Ready endpoints, request success rate stays above the defined threshold, the replacement Pod becomes Ready within 90 seconds, and no duplicate transactions are written.

Example hypothesis for node loss:

> When one worker node in staging is isolated, stateless workloads reschedule onto remaining nodes, serving endpoints stay above the minimum floor, and SLIs return to baseline within RTO. Stateful workloads must never allow two concurrent writers to own the same volume or partition.

Example hypothesis for intermittent connectivity:

> When connectivity from `orders-api` to `inventory-api` drops for 60 seconds, requests terminate within configured timeouts, retries stay bounded without causing a retry storm, and the system recovers once the network path is restored.

Each hypothesis should specify:

1. **Fault:** Pod deletion, node isolation, added latency, packet loss, connection resets, or blackhole.
2. **Target:** Specific workload, namespace, Pod selector, node, or source/destination pair.
3. **Baseline:** Steady-state measurements before injecting the fault.
4. **Expected behavior:** Surviving replicas/endpoints and how the app handles requests and data.
5. **Recovery objective:** Time until Pods, nodes, connectivity, and SLIs return to normal.
6. **Abort condition:** Thresholds requiring the facilitator to halt the experiment.
7. **Evidence:** Metrics, logs, traces, Kubernetes events, and timestamps to archive.

Thresholds must reflect actual SLOs, RTO/RPO, and baselines. Numeric examples here illustrate hypothesis structure, not universal defaults.

## Preparation and Containing Blast Radius

Before triggering any fault, verify the exact cluster, namespace, workload, and target objects. Start in dev/staging mirroring production topology. Any production rehearsal requires approved runbooks, tight scope, active observers, and verified rollback/stop controls.

Conditions to verify beforehand:

- Workloads are healthy, with replicas and endpoints at baseline.
- Remaining nodes have enough CPU, memory, IPs, GPUs, and volume topology for replacement Pods.
- PDBs, topology spread, affinity/anti-affinity, and taints/tolerations are understood.
- Databases, queues, and storage are healthy with backups/restores suited to test data.
- Dashboards, logs, traces, events, and operators are actively watching throughout the test.
- Commands or tools are ready to halt fault injection and restore network/node configuration.
- No concurrent rollouts, migrations, backups, or maintenance could skew results.
- Systems outside test scope do not share test data or unintended traffic paths.

Expand blast radius incrementally: one test Pod, one Deployment replica, one test node, one traffic path between two test workloads, and only later broader node groups or failure domains. Change only one primary variable per test so root causes stay clear.

## Establishing Baselines and Observation Signals

Before injecting faults, capture a representative steady-state window.

### Application Signals

- Request rate, throughput, and in-flight request count.
- Success rate, 5xx errors, timeouts, and business errors.
- p50, p95, and p99 latency.
- Completed, retried, duplicated, or reconciled transactions.
- Queue depth, consumer lag, retry count, and dead-letter count.

### Kubernetes Signals

- Desired, updated, ready, and available replicas.
- Pod phase, readiness condition, restart count, and startup duration.
- EndpointSlices and Ready/Serving endpoint counts.
- Node conditions, taints, allocatable capacity, and `Pending` Pod count.
- PDB `disruptionsAllowed` and eviction status.
- `VolumeAttachment`, PVC events, attach/mount latency, and CSI errors.
- CNI agents, DNS, Service dataplane, and NetworkPolicy status.

### Dependency and Infrastructure Signals

- Database connection count, query latency, lock wait, and replication lag.
- Network latency, packet loss, retransmissions, resets, and DNS failures.
- CPU/memory/network saturation across surviving replicas.
- Storage IOPS, throughput, I/O latency, and filesystem errors.
- Load balancer target health, Gateway route status, and service mesh telemetry.

Record timestamps for fault start, detection, peak impact, fault removal, and SLI return to baseline. Looking solely at long-term averages can hide brief disruptions.

## Experiment 1: Losing One Deployment Replica

This is the first experiment suited for stateless services. It exercises ReplicaSet self-healing, readiness, Service endpoints, and load absorption across surviving replicas.

### Pre-Test Conditions

- Deployment has at least two replicas; three replicas usually make single-replica loss easier to observe.
- Pods are Ready and distributed across nodes as intended.
- Service selector matches Pod labels and EndpointSlice has Ready endpoints.
- Readiness probes reflect actual request-serving readiness.
- Test load stays within the capacity of surviving replicas.
- If the app stores state, sessions, or transactions in memory, expected behavior on Pod loss is defined.

### Execution in Staging

```bash
# Confirm target cluster and workload
kubectl config current-context
kubectl get deployment orders-api -n staging

# Inspect running Pods and nodes
kubectl get pods -n staging -l app=orders-api -o wide

# Record endpoints before the test
kubectl get endpointslice -n staging \
  -l kubernetes.io/service-name=orders-api

# Pick one test Deployment Pod and delete it
kubectl delete pod <pod-name> -n staging

# Watch replacement Pod
kubectl get pods -n staging -l app=orders-api -w
kubectl rollout status deployment/orders-api -n staging --timeout=5m

# Check endpoints once the new Pod is Ready
kubectl get endpointslice -n staging \
  -l kubernetes.io/service-name=orders-api
```

Deleting a Pod above targets a clearly identified test Pod. It tests Kubernetes graceful Pod termination; it is not identical to abrupt process kill or node power loss. The Deployment's ReplicaSet creates a replacement Pod to restore desired replicas. A new Pod appearing does not mean it is ready; wait for readiness and inspect EndpointSlices. Direct Pod deletion also does not test PDBs, since PDBs protect voluntary evictions via the Eviction API; use node drain to test PDB enforcement.

### What to Observe

- Does the deleted Pod stop accepting new connections once readiness changes?
- Are in-flight requests on the lost Pod completed, aborted, or retried by clients?
- How fast does the ReplicaSet create the replacement Pod?
- Does the new Pod stall in `Pending` due to resource shortage or slow image pull?
- Do surviving replicas spike in CPU, memory, connections, or latency past thresholds?
- Does EndpointSlice remove the unready endpoint and add the new endpoint timely?
- Are any requests or messages processed twice due to client retries?

### Pass Criteria

- Deployment returns to desired replica count.
- Ready endpoints stay at or above the defined minimum.
- Error rate and latency remain within test thresholds.
- Replacement Pod becomes Ready within the recovery objective.
- Zero lost or duplicate transactions outside accepted semantics.

## Role of Readiness, Liveness, and Startup Probes

Probes dictate how Kubernetes views container health, each serving a distinct purpose:

| Probe | Question | Action on Failure |
|---|---|---|
| Startup | Has the application finished initializing? | Kubelet keeps checking; liveness/readiness are held until startup succeeds |
| Readiness | Can the Pod accept new traffic? | Pod is marked unready; endpoint may be excluded from serving endpoints |
| Liveness | Is the process still in a healthy running state? | Kubelet restarts the container once failure threshold is exceeded |

Readiness should reflect an instance's own serving ability. If liveness depends directly on a database or external service, a dependency outage can make all Pods restart simultaneously—triggering a restart storm right when surviving replicas need to stay alive.

Probes alone do not handle in-flight requests during Pod termination. Applications need graceful shutdown: stop accepting new requests, finish or cancel in-flight requests within the grace period, close connections, and shut down workers safely. Test both normal Pod deletion and abrupt container termination.

## Experiment 2: Losing a Replica in a StatefulSet

A StatefulSet manages Pods with stable ordinals and identities, usually bound to dedicated PVCs. Deleting a StatefulSet Pod typically triggers the controller to recreate the Pod with the same ordinal and re-attach its corresponding PVC. This differs from stateless Deployments because the replacement Pod resumes using prior data.

Before testing:

- Identify whether the replica is primary, leader, follower, or quorum member.
- Check replication lag, quorum, leader election, and storage health.
- Confirm Pod PVC/PV bindings and node topology.
- Verify how the application prevents two processes from holding write ownership simultaneously.
- Use reconcilable test data with a recovery plan.

Example StatefulSet inspection:

```bash
kubectl get statefulset ledger -n staging
kubectl get pods -n staging -l app=ledger -o wide
kubectl get pvc -n staging
kubectl get pv
kubectl describe pod ledger-1 -n staging
```

If deleting a Pod to verify self-healing, target a single test member and follow database/operator guidance. Never delete multiple members at once or delete a primary/leader without understanding quorum and failover behavior.

### Stateful Workload-Specific Risks

- Replacement Pods may need time for log recovery or data sync before becoming Ready.
- Volumes may still be detaching from the old node or attach slowly to the new node.
- An unreachable node may still be running the old process with storage access.
- Leader election might elect a new leader while the old leader is unaware it lost authority.
- Replicas might recover from stale state and need catch-up before serving reads.
- Without fencing or concurrency control, two active writers can emerge.

Passing requires verifying data consistency, quorum/leader health, and post-recovery read/write capability. Pod `Running` or PVC `Bound` alone does not prove database recovery is safe.

## Experiment 3: Planned Node Drain

Draining simulates scheduled maintenance such as kernel patching, runtime upgrades, or node replacement. `kubectl drain` marks the node unschedulable and uses the Eviction API to evict eligible Pods. Controllers recreate Pods on other nodes if capacity permits.

PDBs constrain voluntary disruptions through the Eviction API. Example PDB for a three-replica Deployment requiring at least two available Pods:

```yaml
apiVersion: policy/v1
kind: PodDisruptionBudget
metadata:
  name: orders-api-pdb
  namespace: staging
spec:
  minAvailable: 2
  selector:
    matchLabels:
      app: orders-api
```

Before draining, inspect node, workloads, PDBs, and capacity:

```bash
# Pods on target node
kubectl get pods -A -o wide --field-selector spec.nodeName=<node-name>

# PDBs and allowed disruptions
kubectl get pdb -A
kubectl describe pdb orders-api-pdb -n staging

# Drain node in test environment
kubectl drain <node-name> --ignore-daemonsets

# Once testing finishes and node is ready for workloads again
kubectl uncordon <node-name>
```

Never pass `--force` or `--disable-eviction` to bypass PDBs during a PDB test. If drain blocks because `disruptionsAllowed` is `0`, that signals a need to evaluate replica counts, PDBs, and capacity. `--ignore-daemonsets` skips DaemonSet-managed Pods because the DaemonSet controller manages those node agents.

### PDBs Do Not Protect Against All Node Loss

PDBs primarily constrain voluntary evictions. They do not prevent node crashes, power loss, or network partitions—those are involuntary disruptions. PDBs also cannot guarantee replacement Pods have nodes to run on, nor do they understand database quorum.

Drain tests should answer:

- How many Pods were evicted and how many Ready Pods remained?
- Did the scheduler find replacement nodes satisfying affinity, taints, resource requests, and volume topology?
- Did the PDB block or permit drains per availability goals?
- Did Services update endpoints properly and did requests keep succeeding?
- Were stateful members decommissioned or failed over per procedure?

## Experiment 4: Abrupt Node Loss

Node failure differs from draining. When a node powers off or loses connectivity, kubelet stops sending heartbeats; the control plane needs time to detect the loss and apply Node conditions and taints. Pod eviction and replacement depend on node lifecycle timings, tolerations, workload controllers, storage, and cluster configuration.

Simulate abrupt node loss only on test nodes or isolated environments. Use infrastructure fault-injection tooling to stop a test VM or block management/control-plane traffic within defined bounds. Never arbitrarily shut down production nodes as a substitute for testing.

### Observation Sequence

1. Record the target node and all running Pods before the fault.
2. Trigger the node fault within test scope.
3. Observe when the Node transitions to `NotReady` or equivalent conditions.
4. Watch taints, evictions, and Pod statuses across node lifecycle phases.
5. Watch replacement Pods, scheduling events, and capacity on remaining nodes.
6. Check Service EndpointSlices and live requests.
7. For stateful workloads, verify volume detach/attach, leader election, fencing, and data integrity.
8. Restore or decommission the failed node per procedure; confirm cluster stability before concluding.

Observation commands:

```bash
# Watch node conditions
kubectl get nodes -w
kubectl describe node <node-name>

# Inspect rescheduling Pods
kubectl get pods -A -o wide
kubectl get pods -A --field-selector status.phase=Pending

# Inspect node and Pod events
kubectl get events -A --sort-by=.metadata.creationTimestamp

# Inspect volume attachments for stateful workloads
kubectl get pvc,pv -A
kubectl get volumeattachments
```

### When an Old Node Reconnects After a Network Partition

A node can lose contact with the control plane while its containers keep running. Meanwhile, the control plane marks the node unhealthy and workload controllers start replacement Pods elsewhere. If the old node later reconnects, old processes may still be alive.

For stateless apps, new traffic normally routes to Ready endpoints; still verify old connections and termination cleanup. For stateful workloads, the hazard is far worse: two processes might simultaneously believe they are leader or write data. Fencing tokens, datastore-enforced leases/locks, or application quorum are required. An old Pod marked `Unknown` does not prove its process has died.

Never force-detach volumes or delete stateful Pods just to speed up a test without verifying the old node's state and storage backend. Doing so risks split-brain or filesystem corruption.

## Experiment 5: Service-to-Service Connectivity Disruption

Network faults can sever communication between two services while both Pods stay `Running` and `Ready`. This tests timeouts, retries, circuit breakers, connection pools, graceful degradation, and handling of ambiguous outcomes.

Common fault types:

| Fault Type | Symptom | What to Verify |
|---|---|---|
| Connection reset/refused | Connections closed or rejected | Client reconnects, bounds retries, and avoids duplicate side effects |
| Packet loss | Partial packets dropped, slow requests or retransmits | Timeouts and latency budgets are sane; requests do not hang indefinitely |
| Added latency | Connectivity works but responses lag | Request deadlines propagate across services; queues and pools do not exhaust |
| Blackhole | Packets dropped silently | Client timeouts are finite; threads/connections do not block forever |
| DNS failure | Service or upstream names fail to resolve | Resolver retries/caches sensibly; app recovers when DNS returns |
| Partial partition | One direction or subset of endpoints loses reachability | Asymmetry detected; neither side assumes symmetric visibility |
| Dependency overload | Reachable yet dependency rejects or slows down | Backpressure, circuit breakers, and rate limits protect the system |

### Scoping the Fault

Prefer fault-injection tools supporting selectors by namespace, Pod labels, source/destination, and duration—for example, adding latency only from `orders-api` to `inventory-api` in staging. Record exact rules and expiration times for clean removal.

NetworkPolicy can allow or block traffic per policy, but cannot simulate packet loss or latency. If using NetworkPolicy to simulate blocked connectivity, verify the CNI enforces policies and remove the test policy afterward. For latency, packet loss, or resets, use test proxies or dedicated network chaos tools; avoid running `tc netem` directly on shared hosts where unrelated workloads could be impacted.

### Pre- and Post-Fault Checks

```bash
# Inspect source and destination Pods and Services
kubectl get pods -n staging -l app=orders-api -o wide
kubectl get pods -n staging -l app=inventory-api -o wide
kubectl get svc,endpointslice -n staging

# Test DNS and HTTP from a test Pod in the namespace
kubectl run netcheck --rm -it -n staging \
  --image=busybox:1.36 --restart=Never -- sh

# Inside test Pod
nslookup inventory-api.staging.svc.cluster.local
wget -S -O- --timeout=3 \
  http://inventory-api.staging.svc.cluster.local/health/ready
```

Test images must be approved in the environment. The snippet above only checks reachability from a test Pod; to verify real application handling, send requests through `orders-api` and inspect metrics, logs, and traces across both services.

## Timeouts, Retries, and Circuit Breakers During Disruptions

Network-resilient systems bound wait times and retry volume.

### Timeouts and Deadlines

Every outbound call requires a finite timeout. Overall request deadlines should propagate downstream so total processing time does not exceed the client's budget. If every hop sets independent long timeouts, work can keep running long after the caller gave up.

For example, given a 2-second request budget: the API gateway sets 2 seconds; `orders-api` reserves time for validation and passes at most the remaining budget to `inventory-api`; downstream services must never hold connections indefinitely. Tune numbers to latency baselines and SLOs.

### Bounded Retries

Retries help transient glitches, yet unbounded retries can overwhelm struggling dependencies. Apply:

- Cap retry attempts and total retry budget.
- Exponential backoff with jitter so clients do not retry in lockstep.
- Retry only errors classified as transient.
- Avoid retrying non-idempotent operations unless protected by idempotency keys or deduplication.
- Avoid multiplying retries at every tier; stacked retries amplify traffic exponentially.
- Respect remaining request deadlines.

### Circuit Breakers and Bulkheads

Circuit breakers pause calls to a dependency when failure rates cross thresholds, then allow controlled probes in half-open state. Bulkheads isolate connection/request pools per dependency so one slow downstream service cannot exhaust the whole application's resources.

Tests must verify that circuit breakers open promptly, do not remain stuck open indefinitely after recovery, and do not flood half-open probes. For non-critical capabilities, applications can degrade gracefully via caches or partial responses when business semantics allow.

## Readiness and Dependency Failures

Whether a Pod should mark itself unready when a dependency disconnects depends on the service contract.

- If the API cannot serve any primary request without the dependency, readiness can reflect that to stop new traffic.
- If the app can serve most features or fall back cleanly, overly strict readiness can take all replicas offline simultaneously.
- Liveness must not fail solely because an external dependency is temporarily unreachable; otherwise all replicas restart together.
- Startup probes protect long initializations, not ongoing serving state.

Network partition tests should check Ready endpoint counts, live requests, and fallback paths. A Pod staying Ready during a dependency fault is not automatically wrong; what matters is aligning readiness with the service contract without triggering domino outages.

## Impact of Replica and Node Failures on Queue Workers

A worker may pull a message and lose its Pod or node before acknowledging it. The broker can redeliver that message to another worker—standard behavior in at-least-once systems.

Tests should verify:

- In-flight messages are acked only after results commit.
- When a worker dies mid-processing, the message is redelivered.
- Consumers enforce idempotency keys or deduplication to prevent duplicate side effects.
- Visibility timeouts/leases match processing durations.
- Retry and dead-letter policies work properly.
- Consumer lag drains back to baseline once replacement replicas stabilize.

Do not treat message redelivery as a broker bug when a consumer dies before acking. What you verify is whether designed semantics preserve data and prevent duplicate side effects.

## Reference Test Matrix

| ID | Fault | Scope | Primary Metrics | Expected Outcome |
|---|---|---|---|---|
| REP-01 | Delete a Deployment Pod | One stateless replica | Ready replicas, EndpointSlice, error rate, latency | ReplicaSet replaces Pod; traffic stays within bounds |
| REP-02 | Kill container in test Pod | One container | Restart count, startup/readiness time | Kubelet restarts per `restartPolicy`; no cascading failures |
| REP-03 | Delete a StatefulSet Pod per runbook | One test member | Quorum, leader, replication lag, PVC | Same ordinal Pod recovers; data consistent |
| NODE-01 | Drain a node | One worker | PDB, `Pending` Pods, reschedule time | Eviction respects budget; workloads reschedule |
| NODE-02 | Simulate abrupt node loss | One test node | Node conditions, taints, endpoints, RTO | System detects and recovers per node lifecycle |
| NODE-03 | Old node reconnects after partition | One test node/stateful member | Leader identity, fencing, storage | Old writer blocked or rejoins safely |
| NET-01 | Connection reset | One service pair | Error rate, retry count, traces | Retries stay bounded; no duplicate side effects |
| NET-02 | Added latency | One service path | p95/p99, timeouts, pool saturation | Deadlines honored; no unbounded queues |
| NET-03 | Packet loss/blackhole | One test service path | Timeouts, retransmissions, request duration | Finite client timeouts and recovery after fault removal |
| NET-04 | DNS failure | Test namespace | DNS errors, cache, recovery time | App surfaces errors cleanly and recovers with DNS |
| QUEUE-01 | Worker lost mid-processing | One consumer | Redelivery, duplicate count, lag | Messages reprocessed safely and idempotently |

You do not need to run every test in a single session. Prioritize by risk, inject one fault at a time, and restore baseline before starting the next test.

## Experiment Abort Conditions

Facilitators must halt fault injection if any pre-agreed abort threshold trips:

- Error rate exceeds safety thresholds or burns error budget too quickly.
- Ready endpoints or available replicas drop below minimum floors.
- Nodes outside test scope transition to `NotReady` or unrelated workloads suffer impact.
- Database replication lag, lock waits, queue lag, or storage errors cross thresholds.
- Evidence of data loss, duplicate transactions, or split-brain appears.
- The fault escapes target bounds or cannot be cleanly reverted per plan.
- Observability goes dark or operators lose control to intervene.

Every abort condition should map to concrete actions: disable fault injection, revert network rules, uncordon nodes if safe, halt further scaling of the test, and trigger recovery runbooks. Never keep running an experiment simply to gather extra data once safety bounds are breached.

## Recovery After Each Fault

After halting a fault, do not end the test the moment Pods or nodes report `Ready`. Verify the entire serving path and data layer:

1. Remove fault injections, proxy rules, or test NetworkPolicies matching exact created objects.
2. Restore nodes, network routes, or dependencies to normal operation.
3. Verify Pods, nodes, EndpointSlices, and PDBs returned to baseline.
4. Check volume attach/mount status and leader/quorum health for stateful workloads.
5. Run business requests and inspect error rate and latency.
6. Reconcile transactions, messages, and records for loss or duplication.
7. Watch SLIs and dependency metrics until steady.
8. Record recovery timestamps, outage duration, and follow-up action items.

If an old node rejoins after a network partition, verify old processes stopped or were fenced before allowing writes. When network rules were applied via automation, remove them with the same automation rather than manual partial edits that leave stale state.

## Example Combined Test Plan

An order API has three replicas, an inventory service has two replicas, and a worker consumes `order.created` messages. The goal is verifying resilience to losing one replica, losing one worker node, and disrupting API-to-inventory connectivity.

| Phase | Fault | Hypothesis | Pass Criteria |
|---|---|---|---|
| 1 | Delete one `orders-api` Pod | Deployment replaces Pod and Service keeps serving | At least two Ready endpoints remain; SLIs within bounds; replacement Ready within target time |
| 2 | Drain node hosting worker | Worker recreates on another node and broker redelivers unacked messages | Consumer lag recovers; zero lost messages; zero duplicate side effects |
| 3 | Inject latency between `orders-api` and `inventory-api` | Client timeouts and retries stay within budget; API avoids holding connections indefinitely | p99 within test limits; dependency suffers no retry storm |
| 4 | Restore network | Connectivity returns; circuit breaker moves through half-open and closes after consecutive successes per policy | Error rate and latency return to baseline; no mass replica restarts needed |

Run each phase independently with a fresh baseline after each recovery. If Phase 1 fails, do not proceed to Phase 2 because the application is not yet in a stable state.

## Reporting Results and Driving Improvements

A test report should capture:

- Test ID, objective, hypothesis, and fault scope.
- Cluster, namespace, workloads, image versions, and relevant configurations.
- Pre-fault baseline and start/end timestamps.
- Fault-injection tool, selectors, and parameters.
- Affected replicas/nodes/endpoints and controller behavior.
- Relevant metrics, logs, traces, events, and business errors.
- Detection time, recovery time, and SLI degradation.
- Data, queue, and consistency verification results.
- Whether abort conditions triggered and how recovery executed.
- PASS/FAIL verdict, root causes, and owned action items.

When a test fails, classify the root cause before blindly raising replica counts or timeouts. For instance:

- Replacement Pod stuck `Pending` for lack of capacity: inspect node pools, requests, affinity, and autoscalers.
- Endpoints still pointing to failing Pods: inspect readiness, selectors, and EndpointSlices.
- Node lost and stateful Pod fails to mount volume: inspect CSI, attachment state, and fencing.
- Network recovers yet requests still fail: inspect connection pools, DNS caches, circuit breakers, and retry state.
- Worker processes duplicate messages: inspect ack timing, idempotency, and deduplication.

After fixing issues, rerun the exact test case against the same criteria to confirm resolution. Critical scenarios can enter periodic game days or scheduled resilience pipelines.

## Common Misconceptions

- **Deleting a Pod fully simulates node loss:** Deleting one Pod does not reproduce multi-Pod loss, node conditions, taints, or storage detach.
- **Drain and node crash are identical:** Drain uses voluntary evictions subject to PDBs; node crash is an involuntary disruption.
- **PDBs stop all Pod deletions:** PDBs primarily protect evictions via the Eviction API; direct Pod deletion is not how PDBs are tested.
- **New Pod `Running` means recovery is complete:** Verify readiness, endpoints, and live business requests.
- **Node `NotReady` proves old processes died:** A node can be partitioned while processes keep running.
- **NetworkPolicy simulates packet loss:** NetworkPolicy enforces allow/deny; latency and loss require dedicated fault-injection tooling.
- **More retries are always safer:** Unbounded retries trigger retry storms and duplicate side effects.
- **Liveness probes should check every dependency:** A dependency outage can restart every replica at once.
- **No alerts means no errors:** Telemetry itself can be disrupted during the test.
- **Pod recovery implies data recovery:** Verify quorum, transactions, messages, and checksums/invariants.

## Self-Check Questions

- How do replica loss, node loss, and network partitions differ in recovery mechanisms?
- Why are a baseline and hypothesis needed before injecting faults?
- When deleting a Deployment Pod, which controller creates the replacement and how does EndpointSlice change?
- Why must StatefulSet ordinals, PVCs, quorum, and fencing be inspected before testing?
- How do PDBs govern voluntary evictions, and why do they not protect against node crashes?
- How does node drain differ from abrupt node loss?
- Why might an old node continue writing data after losing control plane connectivity?
- How do network latency, packet loss, resets, and blackholes create distinct symptoms?
- How do timeouts, retry budgets, exponential backoff, and circuit breakers work together?
- Why should liveness probes avoid depending directly on external databases?
- How do you test losing a queue worker mid-processing without causing duplicate side effects?
- Which conditions compel a facilitator to abort an experiment?

Controlled testing of replica loss, node loss, and intermittent connectivity turns assumptions about self-healing and resilience into operational evidence. With bounded faults, pre-defined baselines, and clear pass criteria, teams observe how controllers, the scheduler, Services, CNI, CSI, and applications interact. Verifying requests, data integrity, and recovery times uncovers weaknesses—such as capacity shortfalls, misconfigured probes, retry storms, slow storage attachments, or unfenced old writers—before users encounter them.
