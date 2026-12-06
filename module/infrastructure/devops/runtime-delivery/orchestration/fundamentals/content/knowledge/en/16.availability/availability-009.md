# Validating Availability Targets Through Controlled Failure Testing

## Why Proactively Test Failures?

A workload configured with multiple replicas, readiness probes, PodDisruptionBudgets, and autoscaling is not guaranteed to meet availability targets during an outage. Those configurations describe how Kubernetes should orchestrate the workload; they do not prove users can still access the application when a Pod disappears, a node goes down, networking flaps, or a database fails over.

**Controlled failure testing** is the practice of deliberately inducing a failure bounded in scope and duration to observe real system behavior. Its goal is to test a concrete hypothesis about service continuity and recovery using measurable metrics. This approach is part of chaos engineering, yet it does not mean injecting unbounded random faults. Every experiment requires a hypothesis, safety conditions, observability signals, abort criteria, and a recovery plan.

In Kubernetes, you can start by deleting one Pod in a test environment to confirm the Deployment creates a replacement and the Service keeps ready endpoints. From there, expand to draining nodes, constraining resources, slowing dependencies, injecting network faults, or testing volume restores. Each step validates a different layer of availability.

An experiment is only valuable if it answers whether, under the defined failure condition, users can still perform critical functions within SLO bounds and whether the system recovers within expected timeframes.

## Start from SLIs, SLOs, and Error Budgets

Before injecting faults, define the targets being verified. Do not use `Running` Pod counts as the sole proxy for availability, because a Pod can be running without receiving traffic, reaching the database, or returning valid results.

- **SLI (Service Level Indicator):** a metric measuring service quality from a chosen perspective, such as request success ratio, latency, or transaction completion.
- **SLO (Service Level Objective):** the target set for an SLI over a time window, such as 99.9% valid requests succeeding over 30 days.
- **Error budget:** the permissible amount of failure within an SLO window. For a success-ratio SLO, the error budget is the share of requests allowed to fail without breaching the objective.

For example, if an SLI measures the ratio of valid requests returning success within 2 seconds, it can be defined as:

\[
\text{Availability SLI} = \frac{\text{Successful requests within threshold}}{\text{Total valid requests}} \times 100\%
\]

If the SLO is 99.9% over a 30-day window, the maximum allowable failure ratio is 0.1%. Over 30 continuous days, that equates to roughly 43.2 minutes of downtime under time-based measurement; for a request-based SLI, the budget counts failed requests rather than necessarily equating to downtime minutes.

SLIs must reflect business reality. Malformed requests or unauthorized rejections can be excluded if they are not service faults, provided the convention is applied consistently. For an order-processing system, a request returning HTTP 200 while persisting bad data should not count as a success. Separate SLIs may be needed for accurate transaction completion, latency, queue processing lag, and data reads.

Before running a test, record a baseline: success rate, p95/p99 latency, throughput, Ready endpoint counts, available replicas, dependency errors, and resource usage. Without a baseline, it is difficult to tell how much the experiment degraded the system.

## Writing a Testable Hypothesis

A hypothesis should clearly specify the event, blast radius, and expected outcome. Avoid vague statements like "the cluster keeps working when something fails."

Example of a strong hypothesis:

> When deleting one API Pod in a three-replica Deployment in staging, the Service retains at least two Ready endpoints, the request success ratio stays above the defined threshold, a replacement Pod becomes Ready within 90 seconds, and no transactions are written twice.

Another hypothesis:

> When a node is drained following maintenance procedures, evicted Pods reschedule onto nodes with sufficient resources; the PDB preserves minimum available replicas as designed, and the SLO does not exceed its budget during the experiment.

Every hypothesis should define:

1. **Failure event:** Pod deletion, node drain, blocked dependency connectivity, added latency, or loss of a failure domain.
2. **Scope:** affected namespace, workload, replica count, node/zone, and environment.
3. **Steady state:** which metrics must hold or what bounded degradation is acceptable.
4. **Recovery time:** how long traffic, replicas, queues, or data take to normalize.
5. **Pass criteria:** specific conditions SLIs/SLOs, data, endpoints, and workload state must satisfy.
6. **Abort criteria:** error thresholds or conditions requiring immediate stop.

## Setting Safety Conditions Before Fault Injection

Failure testing can disrupt real users if scope is uncontrolled. Before starting, verify:

- You are targeting the right cluster, namespace, and workload; verify the `kubectl` context.
- Test data can be restored or contains no sensitive customer records outside approved scope.
- Sufficient replicas and spare nodes exist to absorb the simulated fault.
- Dependencies, quotas, capacity, and autoscalers are not already degraded prior to the test.
- Dashboards, logs, tracing, and an observer are actively watching throughout execution.
- Permissions are ready to stop the experiment, remove fault-injection configs, and restore resources immediately.
- Relevant teams know the schedule and blast radius; production tests require proper operational approval.

Start in dev or production-like staging before considering a tightly scoped production test with clear justification. Never run experiments concurrently with major rollouts, backups, migrations, or peak traffic events if those make root causes hard to separate.

### Choosing the Blast Radius

Blast radius is the scope of resources and users potentially affected. Expand progressively:

1. One specific Pod in a test namespace.
2. One replica within a single Deployment.
3. One workload in a single node pool.
4. One node in a staging cluster.
5. One zone or simulated dependency group.
6. A small user cohort or traffic slice in production.

Never start by taking down an entire zone or cutting cluster-wide networking. Keep scope small enough to control yet representative enough to test the hypothesis. Testing zone-loss tolerance requires a dedicated environment and plan so unrelated workloads are not impacted accidentally.

## Testing Loss of a Single Pod

This is a straightforward test confirming that Deployments, ReplicaSets, readiness, and Services work together properly.

### Pre-Test Conditions

- The Deployment has at least three replicas or enough replicas to handle load while one Pod is missing.
- Pods are Ready and the Service lists matching endpoints.
- The application holds no critical state solely in one Pod's memory.
- Probes and metrics exist to measure endpoint outage duration, replacement readiness time, and request errors.

### Example Verification in Staging

```bash
# Confirm context and namespace
kubectl config current-context
kubectl get deploy orders-api -n staging

# Inspect running Pods and nodes
kubectl get pods -n staging -l app=orders-api -o wide

# Inspect Service endpoints prior to the test
kubectl get endpointslice -n staging -l kubernetes.io/service-name=orders-api

# Pick one specific Pod from the test workload and delete it
kubectl delete pod <pod-name> -n staging

# Watch replacement Pod and rollout status
kubectl get pods -n staging -l app=orders-api -w
kubectl rollout status deployment/orders-api -n staging
```

`kubectl delete pod` affects only the targeted Pod. The Deployment's ReplicaSet creates a replacement Pod to maintain desired replicas. This is a staging test; never substitute a production `<pod-name>` without an approved plan.

### Evaluation Criteria

- Did Ready endpoint count drop during transition?
- Did request success ratio and p95/p99 latency stay within preset bounds?
- Did the new Pod schedule and become Ready within the expected window?
- Were any in-flight requests dropped or processed twice?
- Did image pulls, volume mounts, scheduling, or readiness errors stall the replacement Pod?

If the new Pod starts running yet stays unready, do not declare ReplicaSet recovery successful. Availability must be judged from live endpoints and real requests.

## Testing Node Maintenance and PodDisruptionBudgets

A node drain simulates taking a node out of service for planned maintenance. `kubectl drain` marks the node unschedulable and uses eviction to remove evictable Pods. Workload controllers then create replacements; the scheduler picks other eligible nodes. PodDisruptionBudgets (PDBs) limit how many Pods can undergo voluntary disruption at once.

Example PDB keeping at least two Pods available for a three-replica application:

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

The PDB applies to matching Pods in the namespace. It governs voluntary evictions routed through the Eviction API, such as `kubectl drain`. PDBs do not block every form of Pod deletion, do not prevent sudden node crashes, and do not add capacity. If no suitable node can run replacement Pods, drains can block or the workload can stay degraded longer than expected.

In staging, you can drain a designated node:

```bash
# Inspect Pods on the node before draining
kubectl get pods -A -o wide --field-selector spec.nodeName=<node-name>

# Check disruption budget before draining
kubectl get pdb -n staging
kubectl describe pdb orders-api-pdb -n staging

# Drain the node; the command may wait if the PDB blocks eviction
kubectl drain <node-name> --ignore-daemonsets

# Once testing finishes and the node is ready for workloads again
kubectl uncordon <node-name>
```

Never add flags to bypass eviction or force-delete Pods around a PDB during a test meant to verify the PDB itself; doing so disables the exact mechanism under test. Handle Pods with local storage, DaemonSets, and non-evictable workloads separately. Uncordon the node only once maintenance conditions are cleared.

### What Are the Limits of a PDB?

- PDBs do not protect against node crashes, power outages, or network partitions (involuntary disruptions).
- PDBs do not guarantee replacement Pods can schedule; the cluster still needs sufficient resources and matching topology.
- PDBs do not replace replicas, anti-affinity, topology spread, or health checks.
- PDBs do not guarantee consistent application data or an active database primary.
- PDBs throttle voluntary evictions; they are not an automated workload recovery controller.

Drain tests should measure eviction duration, Ready replicas, rescheduling success, SLI degradation, and PDB state. If a drain blocks, determine whether that is expected protection or an overly restrictive PDB configuration.

## Testing Loss of a Node or Failure Domain

A node failure differs from a node drain. A drain is a planned API-coordinated disruption; a node failure is an involuntary event where kubelet may stop reporting status or fail to terminate processes cleanly.

A node failure test should verify:

- The node transitions to `NotReady` or `Unknown` from the control plane's perspective.
- Pods on the node are handled per node lifecycle and toleration policies.
- Workload controllers create replacement Pods when appropriate.
- The scheduler picks other nodes with enough resources, labels, volume topology, and affinity matches.
- Services drop unready endpoints and add new endpoints once Pods become Ready.
- The application never spawns dual writers or corrupts data if the old node keeps running while cut off from the control plane.

Never simulate production node loss by arbitrarily powering off hosts or blocking networks. Use an isolated environment and approved fault-injection tooling to emulate node/network failures, verifying fencing, storage behavior, and isolation of old nodes beforehand. For stateful workloads, verify data consistency, not just how fast a new Pod appears.

To verify zone-loss tolerance, workloads must be spread across zones using topology spread or pod anti-affinity, while storage and dependencies also support recovery. If all replicas or database volumes live in the same zone, multiple Pods will not survive losing that zone.

## Testing Slow or Unreachable Dependencies

A service can keep running while an external dependency suffers timeouts, DNS errors, or failover. This test confirms the application isolates faults and recovers connections instead of triggering a restart cascade.

Fault patterns to emulate in a test environment:

- Add fixed latency to a database or external API.
- Inject controlled 5xx error rates or connection refusals.
- Temporarily block connectivity from a subset of Pods to a dependency via a test proxy.
- Slow DNS responses or return errors inside a test namespace.
- Stop a broker from accepting messages or delay acknowledgments.

Observe timeouts, retries, exponential backoff, jitter, circuit breakers, connection pools, queue depth, and error rates. Liveness probes should not fail merely because a dependency is temporarily unreachable; readiness may adapt per the application's serving contract, while avoiding dropping all replicas if partial functionality can still be served.

An experiment hypothesis might state: "When the database slows by 500 ms for 60 seconds in staging, the API bounds queued requests, restart counts do not climb, queue depth stays below threshold, and the SLI recovers within two minutes after clearing the fault." Thresholds must come from real system baselines and requirements.

## Testing Networking and Service Discovery

Network failures can happen at multiple layers: Pod-to-Pod, Pod-to-Service, node-to-node, DNS, egress to managed services, or ingress through Ingress/Gateways. Target a specific layer instead of cutting cluster-wide networking.

Example questions to verify:

- If a Pod cannot reach a peer Pod, does the application time out cleanly and keep operating with remaining replicas?
- If CoreDNS temporarily stops responding, do clients cache lookups sensibly and recover once DNS returns?
- If an endpoint fails, does the Service dataplane stop sending new connections there after readiness flips?
- If database egress breaks, does the application safely handle transactions with uncertain outcomes?
- If an Ingress/Gateway or load balancer becomes unavailable, are fallback entry points and alerts working?

Fault proxies or dedicated chaos tools can inject latency, packet loss, or connection resets scoped to selected namespaces/Pods. NetworkPolicies govern traffic flow; policy edits can test partitioning and detect misconfigurations, though they cannot emulate every form of latency or packet loss. Document every rule added and clean it up afterward.

## Testing Storage and Data Integrity

Storage failures can surface as slow mounts, I/O timeouts, detach/attach errors, read-only filesystems, or unreachable backends. These experiments carry higher risk than Pod deletion because they directly touch data.

Start with volumes holding synthetic data and verified snapshots/backups. You can inject I/O latency or errors at a test proxy/driver layer if supported, or test restore procedures onto a new volume. Never deliberately yank production volumes or corrupt filesystems to observe behavior.

Evaluate:

- Do Pods get stuck `Pending` due to volume topology or attach conflicts?
- What errors do kubelet/CSI report, and do retries behave safely?
- Does the application stop writing when storage cannot guarantee commit outcomes?
- After storage recovers, is data readable and do business invariants hold?
- Do restore and verification durations meet RTO/RPO?

A Pod reaching `Running` after a volume mounts does not prove data is valid. Check checksums, transaction logs, row counts, or domain-appropriate validation checks.

## Reference Test Matrix

| Failure layer | Fault injection | Outcomes to observe | SLO questions |
|---|---|---|---|
| Pod | Delete one Pod in a Deployment | ReplicaSet creates a Pod, EndpointSlice updates, traffic continues | Do request success and latency stay within bounds? |
| Container | Kill main process in a test container | Kubelet restarts container per restartPolicy | How long is recovery and how many requests fail? |
| Node | Drain one node | Eviction per PDB, Pods reschedule | Are capacity and Ready replicas sufficient? |
| Node failure | Simulate node disconnect | Node conditions, Pod replacement, fencing | Is there any split-brain or stale writer? |
| Zone | Simulate loss of one failure domain | Surviving replicas and dependencies serve traffic | Does the SLO hold when losing one zone? |
| Dependency | Add latency or return errors from DB/API | Timeouts, retries, circuit breakers, readiness | Is there a restart cascade or retry storm? |
| Network/DNS | Scoped packet loss, resets, or DNS outage | New connections, DNS caching, recovery | Does outage time stay inside the error budget? |
| Storage | I/O latency or test volume restore | Attach/mount, retries, integrity checks | Are RPO/RTO met and is data consistent? |
| Capacity | Reduce node resources or apply bounded load surge | Pending Pods, HPA, scheduling, queues | Does the system degrade gracefully? |

Do not run every test at once. Prioritize experiments by highest risk and concrete hypotheses; restore state and analyze findings after each test before expanding blast radius.

## Measuring Results Throughout the Experiment

Combine telemetry across the application, Kubernetes, and dependencies. Watching `kubectl get pods` alone cannot measure user-facing availability.

### Application Metrics

- Request rate and throughput by workflow.
- Request success ratio, 5xx errors, timeouts, and business errors.
- p50, p95, and p99 latency.
- Rejected, duplicated, or unreconciled transactions.
- Queue depth, consumer lag, and message processing duration.

### Kubernetes Metrics

- Deployment desired, updated, available, and ready replicas.
- Pod conditions, container restart counts, and restart reasons.
- EndpointSlices and Ready endpoint counts.
- Node conditions, allocatable capacity, CPU/memory pressure.
- Pending Pods, scheduling events, volume attach/mount events.
- HPA desired/current replicas and scaling state.
- PDB `disruptionsAllowed` and blocked evictions.

### Dependency and Infrastructure Metrics

- Database connection count, query latency, error rate, replication lag.
- DNS latency and failed lookup rate.
- Network packet loss, connection resets, retransmissions, and latency.
- Storage IOPS, throughput, I/O latency, attach/detach, and filesystem errors.
- Load balancer target health and gateway route status.

Use time-synchronized metrics and traces to correlate when the fault started, when the first errors appeared, when controllers reacted, and when service recovered. Watch for brief spikes hidden by averaged dashboard panels.

## Experiment Abort and Recovery Criteria

Every experiment must define stop triggers before injecting faults. Examples:

- Error rate exceeds a safe threshold for a sustained interval.
- The SLI burns error budget faster than allowed.
- Ready replicas drop below the minimum threshold.
- Out-of-scope databases, queues, or dependencies begin degrading.
- Signs of data loss, duplicate transactions, or integrity drift appear.
- Fault injection escapes its target scope or cannot auto-stop.
- System state becomes unobservable or the experiment owner is unreachable.

Recovery steps should follow a clear order:

1. Stop fault injection or remove the fault configuration.
2. Restore network rules, node scheduling, or dependencies to normal state.
3. Verify Pods, Service endpoints, volumes, and dependencies have recovered.
4. Check data and transactions for consistency.
5. Monitor SLIs until they return to baseline; do not stop just because Pods show `Running`.
6. Record stop time, reason, recovery actions, and actual impact.

If fault injection cannot be stopped or cluster state is unclear, prioritize safe restoration and escalate to the environment's incident procedure. Never widen an experiment just to "see what happens."

## Example Experiment Plan: Losing One API Pod

A concise plan can be documented as follows:

| Item | Illustrative value |
|---|---|
| Environment | `staging` |
| Workload | Deployment `orders-api`, 3 replicas |
| Fault | Delete one selected Pod |
| Hypothesis | Service retains at least 2 Ready endpoints; request success stays at or above 99%; replacement Pod becomes Ready within 90 seconds |
| Baseline | 10 minutes of request rate, error rate, and p95 latency before the test |
| Observation | Application dashboards, EndpointSlice, Deployment status, Pod events, and logs |
| Abort condition | Error rate above 5% for 1 minute or fewer than 1 Ready endpoint |
| Recovery | No manual intervention needed if ReplicaSet creates replacement; confirm new Pod Ready and SLI returns to baseline |
| Evidence | Fault timeline, endpoint counts, request errors, time to Ready, and conclusion |

Thresholds like 99%, 90 seconds, and 5% are illustrative examples for writing a hypothesis; replace them with real system SLOs, baselines, and safety thresholds. If fewer than three replicas or spare nodes exist, do not copy this plan verbatim.

## Game Days and Cross-Team Drills

A game day is a scheduled exercise where operations and development teams jointly observe one or more failure scenarios. The goal is not merely checking whether a controller recreates a Pod, but verifying people can detect, diagnose, coordinate, and restore the service.

An effective game day needs:

- Scenarios and hypotheses shared in advance with participants.
- A facilitator responsible for starting and stopping the test.
- Observers tracking SLIs, metrics, logs, events, and timelines.
- Runbooks detailing actions, abort criteria, rollbacks, and contacts.
- Predefined blast radius and test data boundaries.
- A post-test debrief separating technical bugs, observability gaps, and process gaps.

Start with a simple scenario like Pod deletion, then progress to dependency timeouts or node drains. Avoid combining multiple unfamiliar faults in an initial exercise, as it obscures which cause produced which symptom.

## Analyzing Results and Driving Improvements

Experiment output is more than PASS or FAIL. Record:

1. **Hypothesis:** what was expected before testing.
2. **Actual fault:** timestamp, scope, and duration of the injected fault.
3. **Impact:** SLIs, latency, error rates, Ready replicas, queues, and data.
4. **System response:** what the scheduler, controllers, kubelet, autoscaler, Service, and application did.
5. **Detection and recovery times:** compared against RTO/SLO targets.
6. **Gaps:** missing capacity, absent anti-affinity, flawed readiness, retry storms, delayed alerts, or unclear runbooks.
7. **Follow-up actions:** configuration fixes, added tests, dashboards, alerts, or process updates.

If an experiment fails, do not reflexively bump replica counts. Find the true cause: replacement Pods stayed unscheduled for lack of CPU, volumes were pinned to one zone, PDBs blocked drains, readiness depended too broadly, the database ran out of connections, or Ingress failed to refresh endpoints. Each cause demands its own fix.

After fixing issues, re-run the same scenario to verify improvement. Consider integrating repeatable tests into release pipelines or recurring game days to prevent regressions. Version manifests, cluster settings, fault-injection tooling, and dashboards so findings remain reproducible.

## Common Misconceptions

- **A newly created Pod means the service recovered:** the Pod might not be Ready, lack endpoints, or still fail requests.
- **PDBs protect against every outage:** PDBs mainly cap voluntary evictions via the Eviction API and do not prevent node crashes or all deletions.
- **Multiple replicas mean zone-loss tolerance:** replicas may sit in the same zone or depend on a single-zone database.
- **HPA solves all capacity gaps:** HPA creates Pods, yet nodes may run out of resources and dependencies may overload.
- **Passing a test guarantees the SLO:** tests only validate the specific conditions and scenarios exercised.
- **Chaos engineering means random destruction:** useful experiments require hypotheses, bounded blast radius, measurement, and abort triggers.
- **Checking Kubernetes status alone is enough:** availability must be measured from live requests and business outcomes, not just control plane status.
- **Pod recovery equals data recovery:** data can still be lost, duplicated, or inconsistent even when workloads return to `Running`.

## Standard Workflow for Validating Availability Targets

1. Identify critical business workflows and their corresponding SLIs/SLOs.
2. Capture a baseline and confirm the system is stable.
3. Write a concrete hypothesis specifying scope, timings, and pass criteria.
4. Pick one fault type and the smallest blast radius needed to test it.
5. Verify capacity, data safety, permissions, dashboards, and stop procedures.
6. Trigger fault injection and log timestamps.
7. Observe requests, endpoints, replicas, nodes, dependencies, and data.
8. Stop the fault as scheduled or immediately if danger thresholds trigger.
9. Restore the environment and verify SLIs return to baseline.
10. Compare results against the hypothesis, create action items, and re-test after fixes.

Controlled failure testing turns the claim "our system is highly available" into measurable, repeatable evidence. By testing from Pods, nodes, networking, and dependencies down to storage, teams uncover real recovery limits, expose hidden shared points of failure, and strengthen designs before real users experience an outage. Value comes from crisp hypotheses, safe boundaries, trustworthy telemetry, and concrete follow-up actions after every drill.
