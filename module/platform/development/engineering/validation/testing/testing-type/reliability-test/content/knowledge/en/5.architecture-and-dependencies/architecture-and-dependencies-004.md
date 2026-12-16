# Failure Scope by Process, Host, Zone, or Region

A service can run across multiple processes, multiple hosts, multiple availability zones, and even multiple regions. Distributing workloads helps the system continue serving when part of the infrastructure experiences an outage, yet the level of protection depends on the scope a failure can impact. If multiple replicas reside on the same host, one host failure can take them all down. If hosts span multiple zones yet share a single database or control plane, that dependency failure can still stop the service across all zones.

When designing and testing reliability, it is essential to understand **failure scope**: the set of components, resources, users, or features that can be affected by an event. Scope is typically analyzed from smallest to largest: process, container or workload, host/node, rack or infrastructure cluster, availability zone, region, and geographic area or provider. These boundaries do not automatically guarantee isolation; they must be verified through architecture, configuration, dependencies, and testing.

This lesson belongs to the **Architecture and Dependencies** chapter of the **Reliability Testing** module. Its goal is to determine blast radius at each layer, design test scenarios ranging from localized failures to wide-area outages, and collect evidence for failover, data consistency, and recoverability.

## 1. Failure Scope, Failure Domain, and Blast Radius

These three related concepts answer different questions:

- **Failure scope:** the scope of components or features impacted in a specific incident or in a hypothesized scenario.
- **Failure domain:** the set of resources that can be affected together by a single type of event or a shared dependency point. For example, processes running on the same host may belong to the same host failure domain.
- **Blast radius:** the extent of actual impact, such as the number of affected instances, services, tenants, requests, users, regions, or data.

For example, a crashed process is a small failure scope at the process level. If that process is the sole replica serving a tenant, the blast radius for that tenant can be large. Conversely, a region outage may have a very wide infrastructure failure scope yet affect only a subset of features if the system has a multi-region architecture and shifts traffic successfully.

A failure domain is well isolated when an incident inside that domain does not spread to a standby domain in a way that disables the shared feature. Isolation is not merely placing two machines in two locations. Consider power, network, storage, DNS, identity, control plane, configuration, deployment workflows, and operational permissions.

When describing a failure scope, record at least:

1. **Target:** process, container, host, node, rack, zone, region, or provider.
2. **Event:** crash, reboot, network loss, power outage, storage failure, misconfiguration, dependency outage, or wide-area incident.
3. **Direct scope:** which resources become unavailable?
4. **Indirect scope:** which services or journeys are affected via dependencies, retries, backlogs, or failover?
5. **Duration and conditions:** how long the fault lasts, under what load, and in what state?
6. **Redundancy mechanism:** which components absorb traffic or data when the failure domain goes down?
7. **Recovery criteria:** which SLIs/SLOs, RTO/RPO, and data invariants must be met?

## 2. Failure Scope Layers from Smallest to Largest

The following layers represent a common analysis framework. Exact naming and boundaries depend on the deployment platform; for example, a cloud provider may define zone, cluster, or region in its own specific way.

| Layer | Objects that can fail | Common direct impact | Redundancy question |
|---|---|---|---|
| Process | An application process, worker, or agent | One instance stops processing; in-flight requests fail | Can other processes absorb the work? |
| Container/workload | Container, pod, or task | Workload stops, gets evicted, or fails to start | Does the scheduler launch a replacement workload in an independent location? |
| Host/node | VM, physical machine, or cluster node | Multiple processes/containers on the host are lost together | Are workloads distributed across other hosts? |
| Rack/cluster | Rack, compute cluster, storage cluster, or network cluster | Multiple hosts or nodes are affected together | Is there an independent standby cluster and separate network path? |
| Availability zone | An infrastructure zone with a distinct failure domain by provider design | Multiple racks, nodes, or services in the zone may be lost or isolated | Does another zone have sufficient capacity, data, and dependencies to serve? |
| Region | A cloud region or geographic data center | Multiple zones and services in the region may become unusable | Is there another region, replicated data, and a traffic-shifting mechanism? |
| Geographic area/provider | Multiple regions, wide-area network, provider, or shared infrastructure | Broad outage, regulatory, network, identity, or provider issues can span regions | Is a multi-area/multi-provider strategy viable and rehearsed? |

Not every system needs redundancy at every layer. Choices must reflect business requirements, criticality, RTO/RPO, cost, and failure modes to withstand. However, if a design claims to survive a failure layer, test evidence must exist at that layer or from an equivalent test model with clearly documented limitations.

## 3. Process-Level Failures

A process is an isolated OS execution unit, such as an API process, worker, or queue processor. Process failures include crashes, deadlocks, memory exhaustion, unhandled exceptions, stuck thread pools, or kills triggered by exceeding resource limits.

### 3.1. Behaviors to Verify

- Do health checks detect the process and mark it unhealthy?
- Does the orchestrator or process supervisor restart it properly?
- Does the load balancer stop routing requests to the failed process?
- Do in-flight requests time out or return clear status?
- Are in-flight messages lost, duplicated, or acked at the wrong time?
- Does the new process start fast enough and load configs/secrets successfully?
- Does restarting cause a retry storm or overload dependencies?
- Do remaining processes have enough capacity to absorb the traffic?

A successful process restart does not prove the service has recovered. Check new requests, in-flight work, data state, and backlog after the restart.

### 3.2. Example

A service runs three API processes. When process A crashes, the load balancer must stop sending requests to A, the remaining two processes continue serving, and the scheduler launches a replacement process. The scenario passes when success rate and latency stay within agreed thresholds, no duplicate transactions are created, and the replacement process returns to healthy status within the target time.

Also test cases where a process does not crash but hangs or responds very slowly. A TCP port health check may keep passing while business functionality is broken. Readiness/liveness probes must match the failure modes and avoid mass restarts when a shared dependency slows down temporarily.

## 4. Container- or Workload-Level Failures

Containers typically package the application and runtime dependencies, while workloads may be managed by a scheduler as pods, tasks, or service replicas. A container can stop due to a process crash, exceeding memory limits, bad images, failed volume mounts, or replacement by the orchestrator.

A container is not necessarily a failure domain independent of its host. Multiple containers on the same node can suffer together when the node goes down, the kernel panics, the disk fills up, or the node network fails.

Verify:

- Does a container restart preserve necessary data, or is ephemeral data lost with the container lifecycle?
- Are persistent volumes re-mounted properly when a workload moves nodes?
- Does the scheduler place replacement replicas on different hosts/zones per policy?
- Are the image registry, secret store, and control plane available when the workload needs to restart?
- Do liveness, readiness, and startup probes distinguish slow-starting processes from truly broken ones?
- Do CPU/memory limits trigger throttling or cascading OOM kills?

A deployment specifying three replicas does not mean three replicas sit on three distinct hosts. Inspect placement, anti-affinity, topology spread constraints, or equivalent rules, then verify using actual deployment data.

## 5. Host- or Node-Level Failures

A host is a physical or virtual machine running workloads. A node is a unit participating in an orchestration cluster; in many systems, a node corresponds to a host, though the concepts are not always identical. A host can lose power, reboot, hit a kernel panic, suffer disk failure, lose its network interface, fill its filesystem, or be reclaimed by the hypervisor/provider.

One host can run many processes and containers. Thus, a host failure typically takes out multiple workloads simultaneously, even when individual processes have no bugs of their own.

### 5.1. Risk When Replicas Share a Host

Suppose a service has two replicas A and B, yet the scheduler places both on the same host. A test stopping A might pass because B keeps running. However, if the host fails, both A and B vanish together.

This is a replica placement design flaw. To reduce this risk:

- Spread replicas across different hosts.
- Verify actual placement after every deploy or scale event.
- Use appropriate anti-affinity or topology spread rules.
- Maintain spare capacity so remaining hosts can absorb workloads.
- Check whether storage and network share a single failure point.
- Verify the scheduler can recreate workloads when a host is marked unavailable.

### 5.2. Host Failure Test Scenario

A scenario can isolate or simulate losing one node in an appropriate environment. Observe:

- Remaining healthy replica count and time to detect node loss.
- Time for the scheduler to replace workloads.
- Traffic redistribution and latency/error rate.
- CPU, memory, network, and queue depth on remaining hosts.
- Requests or messages in flight when the host went down.
- Volumes, data replicas, and transaction state after workloads shift nodes.
- Time to return to baseline and whether RTO is exceeded.

If remaining hosts overload while absorbing all traffic, one host failure has triggered a second failure. Therefore, run tests under representative or peak load, not just when idle.

## 6. Rack- or Infrastructure Cluster-Level Failures

A rack can hold multiple hosts, top-of-rack switches, power distribution, and shared interconnects. A power, cooling, switch, or storage incident in a rack can disable multiple hosts simultaneously.

A cluster can also be a failure domain if multiple nodes depend on the same control plane, storage backend, quorum, or cluster network. Logical cluster boundaries do not guarantee physical independence.

Determine:

- Do nodes share a rack, power source, switch, or storage array?
- How many nodes does cluster quorum require, and can it survive losing one failure domain?
- Does the control plane or metadata store have a single point of failure?
- When a rack is lost, does the cluster retain enough nodes and capacity to continue?
- Are data replicas placed across physical failure domains or only logical nodes?
- Does post-incident rebalancing overload storage/network?

If you cannot actively trigger a physical rack outage, use network-level fault injection or simulate losing a group of nodes. Conclusions must clearly state what the simulation covered and what it did not represent, such as untested shared power or physical storage.

## 7. Availability Zone-Level Failures

An availability zone (AZ) is typically an isolated infrastructure area within a region, designed to reduce certain common-cause failures between zones. Each provider has its own definitions and isolation guarantees; never assume zones are always completely independent across network, management services, or provider layers.

Zone failures can manifest in multiple ways:

- All workloads in the zone become unavailable.
- The zone stays running yet suffers a network partition from other zones.
- Certain managed services inside the zone degrade.
- Cross-zone latency spikes or packet loss causes replication and request timeouts.
- The control plane cannot provision new resources in the zone.
- Storage or databases in the zone lose quorum or fail over to a replica in another zone.

### 7.1. Requirements for Multi-Zone Architecture

Surviving a zone failure generally requires:

- Application replicas distributed across multiple zones.
- Load balancers or routing able to exclude the failing zone.
- Databases, caches, queues, and storage with appropriate redundancy mechanisms.
- Quorum and replication designed around zone topology.
- Remaining zones having enough compute, connections, and throughput to handle the load.
- Critical dependencies not residing solely inside the zone that can fail.
- Monitoring that distinguishes application errors from cross-zone connectivity failures.

Putting two replicas in two AZs only solves the compute piece. If the primary database, NAT gateway, DNS resolver, identity service, or queue endpoint has a single-AZ dependency, the service can still suffer disruption.

### 7.2. Zone Failure Scenario

A test can simulate zone A no longer receiving traffic or losing connectivity to other zones. Evaluation criteria include:

- Does traffic shift to zones B/C?
- Do in-flight requests fail or retry safely?
- Do remaining zones have enough capacity under the increased load?
- Does database failover preserve consistency and RPO?
- Do queues and workers continue processing without duplicate or lost messages?
- Do managed dependencies remain reachable?
- When the zone recovers, is failback safe without causing split-brain?

A test that merely removes a zone from a load balancer is not equivalent to losing the entire zone. Specify the fault injection method: traffic drain, network partition, resource outage, or simulated zone loss.

## 8. Region-Level Failures

A region is a geographic infrastructure area that may contain multiple zones and many services. Region incidents can stem from wide-area connectivity loss, platform bugs, managed service outages, DNS issues, control plane failures, network faults, or operational incidents spanning multiple zones.

Multi-region architectures usually carry higher cost and complexity than multi-zone setups. Cross-region data replication can incur lag; failover may require updating DNS, routing, endpoints, permissions, and configurations. Never claim "survives region loss" if you only have data replicas without testing applications, dependencies, and traffic-shifting procedures.

### 8.1. Common Deployment Models

| Model | How it works | What to test |
|---|---|---|
| Active-passive | Primary region serves traffic; standby region waits to take over on outage | Detection time, data promotion, traffic shift, capacity, and failback |
| Active-active | Multiple regions serve traffic simultaneously | Routing, consistency, conflict resolution, user partitioning, and concurrent errors |
| Pilot light | Minimal core platform runs in standby region; scales up when needed | Provisioning time, quotas, dependencies, startup, and recovery |
| Warm standby | Standby region runs at reduced scale and scales out when needed | Scaling duration, real capacity, data, and configuration |
| Backup/restore | Service recovers from backups and newly provisioned infrastructure | Restore capability, recovery order, RTO/RPO, and data reconciliation |

### 8.2. Region Failure Scenario

A drill can simulate the primary region becoming unable to serve. Verify:

1. Which signals does the system use to detect a region outage?
2. Is the failover decision automatic or manual, and who is authorized to execute it?
3. Does the standby region have sufficient quotas, capacity, secrets, certificates, network, and dependencies?
4. Is the latest data replicated and promotable?
5. Do DNS, routing, endpoints, callbacks, and external integrations switch to the standby region?
6. Can users continue completing critical journeys?
7. Do actual RTO and RPO meet targets?
8. When the primary region recovers, how are data from both sides reconciled and failed back?

Do not stop measuring RTO when DNS switches or VMs boot. The end milestone must be when the business journey operates stably and data is verified as required.

## 9. Geographic Area- or Provider-Level Failures

A geographic area can encompass multiple regions. Events such as wide-area telecom cuts, natural disasters, supply failures, regulatory mandates, or provider outages can affect multiple regions in the same area. A multi-region system where every region shares the same provider, identity provider, DNS, CI/CD, or SaaS service can still share a common cause.

Questions to ask:

- Do regions share the same cloud provider or control plane?
- Do they share DNS, identity provider, certificate authority, KMS, or secret store?
- Do management channels and deployment pipelines depend on the same area?
- Can data be accessed and restored in another area?
- Are there data residency, sovereignty, or legal rules restricting cross-region transfers?
- Does a backup provider have sufficient quotas, capacity, networking, and compatibility?
- Can operations teams access and execute procedures if the primary area loses connectivity?

Multi-cloud or multi-provider does not automatically raise reliability. It may eliminate some shared failure points while adding complexity in data, security, operations, skills, and synchronization. Test real paths and verify dependencies still function when losing one provider.

## 10. Distinguishing Failure Scope from Dependency Blast Radius

A failure can start in a small scope yet propagate widely through dependencies or recovery mechanisms.

For example, a request-handling process hangs. The load balancer removes it and routes traffic to another replica. The remaining replica receives high load, exhausts its connection pool, and begins timing out on the database. Clients retry, amplifying database and queue load. An initial process failure has produced service-level and shared-dependency impact.

This propagation chain can be illustrated as:

~~~mermaid
flowchart TD
    A[Process A hangs] --> B[Traffic shifts to replica B]
    B --> C[Replica B overloads]
    C --> D[Database timeout]
    D --> E[Client and worker retries]
    E --> F[Queue and database load surge]
    F --> G[User journey degrades]
~~~

This diagram illustrates a cascading failure. During testing, observe the starting point, propagation path, and containment mechanisms:

- Are timeouts and deadlines bounded within the end-to-end request budget?
- Are retries bounded with backoff and jitter?
- Do circuit breakers isolate failing dependencies?
- Do backpressure and load shedding protect core features?
- Do standby replicas have enough capacity to absorb shifted load?
- Are queues bounded and able to drain backlogs after recovery?

Do not inspect only the directly failed component. Measure dependent services, shared components, and end-user journeys as well.

## 11. Failure Scope Matrix and Evidence to Collect

The matrix below helps plan tests. Criteria should be tailored to architecture and service commitments.

| Scope | How to simulate or test | Observed signals | Recovery evidence |
|---|---|---|---|
| Process | Kill/crash a process, induce deadlock or hung process in test env | Process health, restarts, request errors, queues | Requests succeed again, work is processed/reconciled |
| Container/workload | Stop or evict a container/pod/task | Scheduler events, readiness, restart count, placement | Replacement workload healthy and traffic stable |
| Host/node | Isolate or simulate losing a host/node | Node status, replica count, resource saturation | Replicas placed on other nodes, SLIs recover |
| Rack/cluster | Isolate a group of nodes or simulate shared storage/network failure | Quorum, storage latency, node reachability | Cluster maintains quorum, data and workloads stabilize |
| Availability zone | Block traffic or simulate losing one zone as planned | Routing, cross-zone latency, replica placement | Other zones absorb load, dependencies and data available |
| Region | Rehearse failover to standby region | Replication lag, DNS/routing, capacity, RTO/RPO | Business journeys operate and data is reconciled |
| Area/provider | Test multi-region loss scenarios or shared dependency/provider loss | Connectivity paths, identity, DNS, control plane, quotas | Backup procedures outside affected scope are verified |

Each test run must capture at least: fault start time, detection time, switchover time, journey recovery time, affected traffic scope, missing or inconsistent data, configuration, and system versions. When measuring RTO/RPO, calculate from actual timestamps and inspect post-recovery data.

## 12. Designing Tests by Expanding Failure Scope

A safe approach is starting with a small scope, verifying mechanisms, and then expanding to larger failure domains as environment and conditions allow.

1. **Process:** stop one process and verify restart, routing, and in-flight requests.
2. **Workload:** delete or evict one workload and verify the scheduler creates a replacement.
3. **Host/node:** simulate an unavailable node and verify placement, capacity, and volumes.
4. **Zone:** isolate a zone in a drill environment to verify failover and cross-zone dependencies.
5. **Region:** execute a drill shifting traffic and data to the standby region.
6. **Area/provider:** tabletop exercises or bounded drills to verify dependencies outside the primary area.

Each step requires a hypothesis, initial conditions, load, SLIs/SLOs, stop conditions, and a recovery plan. Do not widen fault injection when the prior step still exhibits data errors, lacks observability, or has not demonstrated recoverability.

Some region- or geographic-level failures cannot be fully simulated in a test environment. In those cases, combine fault injection on representative components, operational procedure drills, backup configuration checks, and dependency reviews. State the fidelity of simulation clearly to avoid drawing conclusions beyond the evidence.

## 13. Example Specification of a Host Failure Test

The example below assumes a service runs three replicas on three separate hosts. The goal is verifying that losing one host does not cause the order placement journey to violate agreed objectives.

~~~yaml
scenario: order-service-host-failure
objective: Verify order flow remains available after one host is lost
failure_scope:
  level: host
  target: one-test-node
preconditions:
  - Three replicas are healthy
  - Replicas are placed on separate hosts
  - Baseline SLI and representative load are recorded
  - Test traffic is isolated from unrelated tenants
injection:
  fault: host-unavailable
  duration: controlled-test-window
observations:
  - healthy_replica_count
  - order_success_rate
  - order_latency_p95
  - cpu_and_memory_per_host
  - connection_pool_usage
  - queue_depth
  - scheduler_replacement_events
acceptance:
  - Remaining replicas continue serving the critical order journey
  - Error rate and latency remain within the approved objective
  - No duplicate or missing order is detected
  - Replacement workload becomes healthy within the recovery target
  - Service returns to stable baseline after the host is restored
stop_conditions:
  - Critical SLI exceeds the agreed safety threshold
  - Data inconsistency or duplicate order is detected
  - Remaining hosts approach unsafe saturation
recovery:
  - Stop fault injection and restore node availability
  - Verify replica placement and health
  - Reconcile in-flight requests and order records
evidence:
  - Metrics, logs, traces, scheduler events, timestamps, reconciliation
~~~

The scenario must run in an authorized environment with clear stop mechanisms. If a real host cannot be made unavailable, node loss can be simulated at the orchestration layer; when reporting, clearly distinguish node simulation from physical host outage.

## 14. Common Mistakes

- **Equating containers with hosts:** multiple containers can share the same host's kernel, disk, and network.
- **Assuming different nodes are completely independent failure domains:** nodes can share a rack, zone, storage, switch, or control plane.
- **Assuming multiple AZs protect all dependencies:** shared databases, DNS, identity, secrets, or endpoints can remain common points of failure.
- **Treating multi-region as ready disaster recovery:** data, quotas, secrets, networking, routing, and runbooks must all be tested.
- **Testing only stopping a single process:** does not prove tolerance for host, zone, or region failures.
- **Skipping representative load:** failover might succeed when idle yet fail when remaining replicas absorb full traffic.
- **Checking only health checks:** green health checks do not prove business journeys or data have recovered.
- **Ignoring dependencies and the control plane:** the data plane may run briefly yet fail to scale, replace workloads, or receive configs.
- **Skipping failback tests:** switching to standby may succeed while failing back to primary causes split-brain or divergent writes.
- **Overclaiming results:** simulating a network block does not fully represent a power, storage, or physical outage of an entire zone.

## 15. Failure Scope Assessment Checklist

- [ ] Relevant process, workload, host/node, rack/cluster, zone, region, and geographic domains have been identified.
- [ ] Failure scope, failure domain, and blast radius have been distinguished.
- [ ] Placement has been mapped and replicas verified to reside in intended failure domains.
- [ ] Shared dependencies have been listed: network, storage, DNS, identity, secrets, control plane, and providers.
- [ ] Direct failures and propagation risks via retries, backlogs, or overload have been identified.
- [ ] Scenarios exist for each failure layer aligned with service requirements.
- [ ] Test load represents operating conditions and post-failover load.
- [ ] SLIs/SLOs, stop conditions, and responsible owners are defined.
- [ ] In-flight requests/messages, idempotency, and data consistency have been verified.
- [ ] Detection, failover, recovery times, and RTO/RPO have been measured where applicable.
- [ ] Business journeys have been verified stable after the fault is removed.
- [ ] Failback or topology restoration procedures have been checked where needed.
- [ ] Conclusions explicitly state simulation type, tested scope, and evidence limitations.

## 16. Key Takeaways

Failure scope describes the scope of affected components and features; failure domain describes a group of resources exposed to a common incident; blast radius describes the actual extent of impact. Analyzing from process up through container, host, rack/cluster, availability zone, region, and geographic area/provider uncovers shared failure points that raw replica counts alone cannot eliminate.

Reliability testing must verify each redundancy boundary with appropriate scenarios, representative load, dependency monitoring, data checks, and recovery evidence. A conclusion holds only within the tested scope and conditions; claiming resilience at a larger layer requires corresponding evidence of failover, capacity, RTO/RPO, and end-user journeys.
