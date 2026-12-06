# Estimating CPU, Memory, Connections, IPs, and Platform Resource Quotas

## 1. Why Estimate Resources Before Deployment?

In the **DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY** module, you learn to compare Recreate, Rolling Update, Blue-Green, and Canary by downtime, resources, and risk level; and practice traffic shifting, health checks, release observation, data compatibility assurance, and rollback on Kubernetes or cloud platforms. Each deployment strategy creates a different load shape and resource consumption profile. If you size capacity only for normal steady-state execution, the system can run out of CPU, memory, connections, IPs, or quotas right when a rollout needs additional resources the most.

For example, a service runs steadily with 8 replicas. When a Rolling Update uses `maxSurge` of 25%, the scheduler needs room for 2 additional Pods during the transition phase. If the cluster is already nearly out of CPU requests, new Pods can stay `Pending` even while average CPU usage is low. If Canary creates an extra group of instances, database connection pool usage can rise. If Blue-Green provisions an entire new pool before shifting traffic, VM quotas, subnet IPs, load balancer targets, or disks can be exhausted.

Capacity planning must therefore account for normal load, peaks, background jobs, rollout surges, rollback windows, failure scenarios, and reserves. A sound design answers not only "how much CPU does the service need?" but also "is there enough room to deploy, shift traffic, and return to a safe state?".

After this lesson, you will be able to:

- Collect baselines and identify workload peaks.
- Estimate CPU, memory, and network capacity based on actual load.
- Calculate total connection budgets for applications, workers, databases, and proxies.
- Estimate Pod IPs, node IPs, subnets, load balancers, and ephemeral ports.
- Understand Kubernetes requests, limits, allocatable capacity, and quotas.
- Calculate incremental resources for Recreate, Rolling Update, Blue-Green, and Canary.
- Check cloud quotas by region, account/project, and resource type.
- Define headroom, autoscaling thresholds, and capacity gate criteria.
- Estimate costs and complete a release capacity sizing exercise.

## 2. What Is Capacity Planning?

Capacity planning is the process of determining the resources required to serve a workload at committed performance and availability levels, both in normal operation and during transition states.

Distinguish three concepts:

- **Demand:** what the workload needs to consume, such as CPU cores, RAM, throughput, connection counts, or IP addresses.
- **Capacity:** the amount of resources available within a specific scope, after subtracting overhead and reservations for other workloads.
- **Headroom:** remaining spare capacity available to absorb peaks, rollouts, failovers, or growth.

Do not treat the total resources shown on a cloud dashboard as usable capacity. A node with 16 vCPUs reserves part of that for the OS, kubelet, system daemons, and other workloads. A subnet with many theoretical addresses may already have them allocated to VMs, Pods, load balancers, or other services.

### 2.1. Scopes to Calculate

| Scope | Example Resources |
| --- | --- |
| Application | CPU, memory, processes/threads, file descriptors |
| Container/Pod | Requests, limits, ephemeral storage, Pod IPs |
| Node/VM | vCPU, RAM, disk, NIC, conntrack |
| Cluster | Node capacity, Pod density, IP pools, scheduler capacity |
| Network | Bandwidth, packets per second, NAT, ephemeral ports |
| Data services | DB connections, IOPS, storage, replication |
| Cloud account/project | vCPU quota, VM count, IP quota, LB, disk quota |
| Region/zone | Subnet IPs, zonal quota, placement capacity |
| Release | Surge replicas, duplicate environments, rollback capacity |

### 2.2. Capacity Must Be Tied to SLOs

Resources are not an independent goal. Start from serving requirements: request rate, latency, error rate, concurrency, batch completion time, availability, and RTO. Then use load tests and production telemetry to determine the required resources.

A service may add CPU without improving latency if the bottleneck is in the database connection pool or an external provider. Conversely, adding replicas can overload the database because each replica opens additional connections.

## 3. Collecting Baselines and Identifying Workloads

Before calculating, understand how the system is currently running.

### 3.1. Data to Collect

| Data | Source | Purpose |
| --- | --- | --- |
| Request rate/throughput | Metrics, load balancer | Determine average and peak load |
| p50/p95/p99 latency | APM, histograms | Determine performance and saturation |
| CPU usage/throttling | Container/node metrics | Estimate CPU demand |
| Memory working set/RSS | Container/OS metrics | Estimate actual RAM needs |
| Replica/instance count | Orchestrator/cloud inventory | Calculate current capacity |
| Connection count/pool usage | App, DB, proxy | Calculate connection budget |
| Network bytes/packets | NIC, LB, flow metrics | Calculate bandwidth and packet rates |
| IP usage | IPAM, subnet, CNI, cloud inventory | Estimate remaining free addresses |
| Queue depth/oldest age | Broker metrics | Calculate worker capacity and backlog |
| Build/deploy duration | Pipeline, release events | Calculate overlap duration |
| Quota usage | Cloud quota API/console | Verify platform limits |

### 3.2. Measure Peaks Instead of Using Only Averages

Daily averages can hide hourly, day-of-week, campaign, or batch peaks. Use windows suited to the workload: 1 minute for short spikes, 5 minutes for sustained load, 1 hour for hourly peaks, and longer cycles for batch jobs.

Distinguish between:
- Recurring, predictable peaks.
- Short bursts that can be absorbed by headroom or queues.
- Monthly/quarterly growth requiring forecasting.
- Abnormal traffic from retry storms or bots, which should not be treated as valid baseline demand by default.

### 3.3. Classify Workloads by Type

API request/response services, workers, stream consumers, scheduled jobs, and databases have different characteristics. Do not add up average CPU across all of them into a single number and divide evenly by replicas. Identify which workloads scale independently, which share dependencies, and which can run simultaneously during a rollout.

### 3.4. Use Load Testing to Find Saturation Points

Increase load in steps and observe throughput, latency, errors, CPU, memory, connections, queue lag, and dependencies. The capacity point is not when CPU hits 100%; it is where SLOs begin to degrade or critical resources run out of headroom.

Document test configuration, dataset, concurrency, request mix, warm/cold cache state, replica count, and dependency limits. Tests that do not represent real workloads can lead to wrong sizing.

## 4. Overall Estimation Methodology

You can follow this sequence:

1. Determine target peak request rate and concurrency.
2. Select SLOs for latency, errors, and availability.
3. Measure CPU and memory per replica at multiple load levels.
4. Calculate replicas required for peak and redundancy.
5. Calculate total connections, network, IPs, and storage.
6. Calculate temporary resources for each rollout strategy.
7. Subtract overhead and resources already used by other workloads.
8. Check account/project/region quotas and actual zone capacity.
9. Estimate costs based on runtime and overlap duration.
10. Validate via load testing, staging rehearsals, and production telemetry.

Do not apply a single fixed safety factor to every resource type. CPU, memory, IPs, and DB connections have different bottlenecks. A subnet can run out of IPs while CPU is still at 60%; DB connections can exhaust even when nodes have plenty of memory.

## 5. Estimating CPU

CPU demand depends on request mix, algorithms, serialization, encryption, compression, garbage collection, background jobs, and concurrency levels.

### 5.1. Estimating from Benchmarks

Measure CPU seconds consumed per request or unit of work. If a service consumes an average of 4 millicore-seconds per request (0.004 CPU-seconds) and peak load is 2,000 requests/second, CPU demand is approximately:

\[
2{,}000 \times 0.004 = 8\ \text{CPU cores}
\]

This is estimated demand at the benchmarked load. You must add background workloads, sidecars, runtime overhead, and headroom, while also checking whether latency targets are met using that core count.

### 5.2. Calculating Replicas

If one replica is safely benchmarked at 1.5 cores for the target request mix and total demand is 8 cores, the replica count by CPU is:

\[
N = \left\lceil \frac{8}{1.5} \right\rceil = 6
\]

If you want to keep 25% headroom for peaks or rollouts, target capacity can be computed as:

\[
C_{target} = \frac{C_{demand}}{1-h}
\]

With headroom \(h = 25\%\), target capacity is \(8 / 0.75 = 10.67\) cores. The replica count is then \(\lceil 10.67 / 1.5 \rceil = 8\). This is an illustrative calculation; verify it with load tests and service availability rules.

### 5.3. CPU Requests and CPU Limits

In Kubernetes:
- CPU request affects the scheduler when placing Pods onto nodes.
- CPU limit caps the CPU time a container can consume per quota period.
- CPU usage is actual consumption.
- CPU throttling shows how much a container is constrained by its CPU limit.

Setting requests too low allows the scheduler to pack too many Pods onto a node, causing contention. Setting limits too low causes throttling and increases latency. Do not set requests to the lowest average usage; base them on target load, peaks, and benchmark results.

### 5.4. CPU for Background Tasks

Include cron jobs, batch jobs, log processing, backup agents, security scanners, and deployment hooks. These workloads may run at the same time as a rollout. If they share nodes or databases with APIs, cap their concurrency or stagger their schedules.

## 6. Estimating Memory

Memory demand consists of heap, stack, native memory, caches, buffers, runtime, shared libraries, sidecars, and page cache. Memory peaks can occur during startup, cache warmup, batch processing, or garbage collection.

### 6.1. Measuring Working Set and Peaks

Track RSS/working set and memory limit usage over time. Distinguish memory genuinely needed by the process from reclaimable page cache. For JVM, Node.js, or managed runtimes, heap is not all of memory; native buffers, thread stacks, and metaspace must also be counted.

### 6.2. Calculating Memory per Replica

If a replica has a steady working set of 650 MiB, a startup peak of 850 MiB, and needs roughly a 15% buffer, requests/limits should be chosen based on tested behavior. Do not set limits right at the average because startup or cache warmup can cause `OOMKilled`.

Illustrative example: peak memory 850 MiB × 1.15 = 977.5 MiB. You might consider a 1 GiB limit or higher depending on headroom, node sizes, and tests; the final number must be confirmed by load tests rather than mechanical rounding.

### 6.3. OOM and Memory Pressure

Monitor:
- Container `OOMKilled` events and restarts.
- Node memory pressure.
- Working set versus request/limit.
- Heap occupancy and GC pauses.
- Cache evictions.
- Page faults and swap behavior if the OS allows swap.
- Memory leaks over time.

A Pod can run fine for 10 minutes yet grow memory continuously over several hours. Therefore, run soak tests and observe long enough.

### 6.4. Memory During Rollout

Rolling Update, Canary, and Blue-Green can run old and new processes concurrently. Sum total memory across all replicas existing at peak overlap. Do not add only new Pods; sidecars, init container peaks, and cache warmup can also raise node memory usage.

## 7. Estimating Network, Bandwidth, and Packet Rate

Network capacity is not just Mbps. Limits may lie in NIC bandwidth, packets per second, connection tracking, NAT, load balancers, firewalls, or service quotas.

### 7.1. Estimating Bandwidth

If an average request transfers 24 KiB inbound/outbound and peak is 1,000 requests/second, approximate payload throughput is:

\[
24\ \text{KiB} \times 1{,}000 = 24{,}000\ \text{KiB/s} \approx 23.4\ \text{MiB/s}
\]

Calculate ingress and egress separately, along with protocol overhead, TLS, retries, replication, logging, and inter-service traffic. Cross-check against actual NIC/LB metrics.

### 7.2. Packet Rate and Connection Tracking

Many small requests or short-lived connections can produce high packet rates even at low bandwidth. Monitor packet drops, conntrack table usage, NAT port allocations, retransmissions, and connection churn.

### 7.3. East-West Traffic

Rolling Update or Blue-Green can increase traffic between versions, services, caches, and databases. Service mesh sidecars add CPU, memory, and network overhead. Include internal traffic and telemetry export.

### 7.4. Network Policies and Routing

Verify that security groups, firewalls, route tables, network policies, DNS, and load balancers have enough rule/target capacity. A new instance can boot successfully yet fail to serve because it is not yet permitted to reach the database or health checker.

## 8. Estimating Connection Counts

Connections are constrained across multiple layers: application processes, file descriptors, OS, NAT, load balancers, proxies, databases, and external providers.

### 8.1. Calculating Connection Pools from Replica Count

If each Pod opens a max pool of 30 connections and the service has 12 replicas, the application can open:

\[
12 \times 30 = 360\ \text{connections}
\]

If Rolling Update adds 3 surge Pods, peak can reach:

\[
(12 + 3) \times 30 = 450\ \text{connections}
\]

This figure excludes workers, migration jobs, admin sessions, monitoring, and other services sharing the database.

### 8.2. Database Connection Budget

Create a budget:

\[
C_{available} = C_{max} - C_{reserved} - C_{other}
\]

Where:
- `Cmax` is the database/proxy limit.
- `Creserved` is connections reserved for admin, failover, maintenance, and critical systems.
- `Cother` is connections used by other workloads.

The application's total max connections must stay within the remaining budget with headroom. Do not configure a large per-replica pool without multiplying by maximum replicas under autoscaling and rollouts.

### 8.3. Connection Pool Does Not Equal Concurrency

A 30-connection pool does not mean the service handles at most 30 total requests. Connections may be held briefly, multiplexed through a proxy, or used with async I/O. However, if queries hold connections long, high concurrency causes pool waiting. Measure pool wait time, active/idle counts, timeouts, and query durations.

### 8.4. Connection Storms

During scale-out or rollout, many Pods start simultaneously and open pools together. This can create a connection storm against the database. Use startup jitter, sensible pool sizing, connection proxies, concurrency caps, and small rollout batches to reduce spikes.

### 8.5. Other Connection Layers

Also account for:
- HTTP keep-alive and upstream pools.
- Redis/cache connections.
- Kafka/broker connections and consumers.
- gRPC channels/streams.
- WebSockets and long-lived sessions.
- External API concurrency/quotas.
- OS file descriptor and socket limits.

## 9. Estimating IPs and Subnets

IP addresses can become a bottleneck before CPU or memory, especially when every Pod requires its own IP address.

### 9.1. Address Types to Account For

| IP Type | Where Used | Notes |
| --- | --- | --- |
| Node/VM private IP | Each VM or node | Include new nodes during autoscale |
| Pod IP | Each Pod in per-IP CNI modes | Surge Pods increase demand |
| Load balancer IP | Frontend/internal LB | May have separate limits and quotas |
| Public IP | NAT, bastion, gateway, or public VMs | Subject to account/region quotas |
| NAT/egress IP | Outbound traffic | Must size ports and throughput |
| Private endpoint IP | Managed service endpoints | Depends on network design |
| Reserved/managed IP | Platform infrastructure | May be reserved or unusable |

### 9.2. Calculating Subnet Headroom

General formula:

\[
IP_{needed} = IP_{nodes} + IP_{pods} + IP_{LB} + IP_{other} + IP_{headroom}
\]

Actual usable IPs depend on the provider, subnet mask, reserved addresses, CNI mode, secondary ranges, and how services allocate IPs. Do not apply one universal reserved-IP rule across all clouds; check the policy of your provider and active IPAM.

### 9.3. Kubernetes Pod IPs

With a CNI assigning one IP per Pod, count:
- Currently running Pods.
- Rollout `maxSurge`.
- DaemonSets and system Pods.
- Jobs/CronJobs that may overlap.
- Extra Pods from HPA.
- Pods on new nodes when cluster autoscaler scales out.
- IPs reserved for node replacement or failover.

If the CNI uses an overlay or allocates IPs by node blocks, subnet calculations differ. Verify the actual CNI mode instead of assuming every Pod takes an address directly from the VM subnet.

### 9.4. Ephemeral Ports and NAT

Many short-lived outbound connections through a single NAT IP can exhaust ephemeral ports or mapping limits. Connection pooling, keep-alive, and NAT gateway scaling affect usage. Monitor port allocation failures, NAT connection counts, dropped packets, and retries. Adding egress IPs can help, subject to quotas, partner allowlists, and security policies.

## 10. Kubernetes Requests, Limits, and Allocatable Capacity

To size a cluster, distinguish physical capacity from allocatable capacity and scheduler accounting.

### 10.1. Node Capacity and Allocatable

Node capacity is the total resources reported by the node. Allocatable is the portion available for Pods after subtracting reserves for the OS, kubelet, and system components per node configuration. The scheduler places Pods based on resource requests and allocatable capacity, not simply instantaneous CPU usage.

For example, a node has 8 vCPUs and 32 GiB RAM, but allocatable is only 7.5 CPU and 29 GiB after reserves. If DaemonSets and other Pods already request 5 CPU, only about 2.5 CPU of request capacity remains for new Pods on that node.

### 10.2. Requests

Requests are the resources the scheduler uses to decide where a Pod can be placed. Total requests of scheduled Pods on a node affect whether subsequent Pods can fit. Requests are not actual consumption and do not automatically guarantee the application will meet SLOs.

### 10.3. Limits

CPU limits cap CPU time; exceeding memory limits can trigger OOM kills. Limits that are too low cause throttling or restarts; limits that are too high do not create extra physical capacity. Choose limits based on testing and node density.

### 10.4. QoS Classes

Kubernetes classifies Pods by requests/limits as `Guaranteed`, `Burstable`, or `BestEffort`. QoS affects eviction behavior when a node runs low on resources. Do not use `BestEffort` for critical production workloads requiring capacity guarantees.

### 10.5. Namespace Quotas and LimitRanges

A `ResourceQuota` can cap total requests/limits, Pod count, PVCs, or object types within a namespace. A `LimitRange` can enforce default/min/max values for containers. A namespace can still fail to create new Pods when its quota is exhausted even if the cluster overall has free CPU. Check both quotas and scheduler capacity.

## 11. Calculating Capacity per Deployment Strategy

Deployment resources must be sized for peak overlap, not only steady-state replicas.

### 11.1. Recreate

Recreate typically stops the old workload before starting the new workload. Peak compute might not need two groups running concurrently, but you need capacity to create the new group and absorb downtime during boot/readiness.

Account for:
- Number of new VMs/Pods to create.
- CPU/memory startup peaks.
- IPs required for the new group.
- Disk and instance quotas.
- Recovery time if the new image fails.
- Where artifacts and data are kept during machine replacement.

If zero downtime is required, Recreate may be unsuitable even though it saves overlap resources.

### 11.2. Rolling Update

With desired replicas `R` and `maxSurge` `S`, maximum Pods during rollout are approximately:

\[
P_{peak} = R + S
\]

If `maxSurge` is a percentage `p`, surge Pods are calculated using Kubernetes rounding rules; check actual values and rollout state. Calculate requests, memory, Pod IPs, connection pools, and node capacity for all peak Pods.

`maxUnavailable` reduces how many old Pods can be unavailable, but it does not eliminate resource needs for surge Pods. Readiness, termination, and scheduling can extend overlap longer than expected.

### 11.3. Blue-Green

Blue-Green requires two pools capable of running concurrently before cutover. If each pool has `R` replicas, peak compute can be close to `2R` replicas, plus jobs, sidecars, and routing infrastructure. Account for IPs, load balancer targets, disks, database connections, and VM quotas.

If Green starts with small capacity for smoke tests and scales up before cutover, you must prove it can scale in time and will not hit bottlenecks as traffic increases. Blue must retain sufficient capacity throughout the rollback window.

### 11.4. Canary

Canary typically spins up a new group of replicas alongside the stable pool. If Canary has `C` replicas, peak Pod count is close to `R + C`. However, resource demand depends on the workload: 5% traffic does not mean only 5% CPU if startup, cache warmup, or background jobs run on every replica.

Calculate separately:
- Canary replicas and sidecars.
- Canary max connection pool.
- Cache warmup and replication traffic.
- Telemetry/analysis workload.
- Traffic weight and actual request count.
- Stable pool capacity if it must take back 100% of traffic.

### 11.5. Quick Comparison

| Strategy | Compute Overlap | IP/Connection Pressure | Temporary Cost | Common Bottlenecks |
| --- | --- | --- | --- | --- |
| Recreate | Lower if old stops first | Lower during overlap, though IPs may be reallocated | Lower | Downtime, boot, readiness |
| Rolling Update | R + surge | Increases with Pod/VM surge | Moderate | Scheduler, quota, DB connections |
| Blue-Green | Nearly two pools | Can nearly double | High | VM quota, subnet, LB, DB capacity |
| Canary | Stable + Canary group | Increases with Canary pool | Low to moderate | Connection storms, shared dependencies |

These levels are typical tendencies, not guarantees. A Canary can consume substantial resources if it duplicates the data plane or mirrors shadow traffic; a Blue-Green rollout can be cheaper if Green scales up in steps.

## 12. Calculating Node Capacity and Cluster Headroom

### 12.1. Capacity by Requests

Sum the expected workload requests, add rollout peaks and system workloads, and compare against the total allocatable capacity of eligible node pools. Do not add capacity from incompatible node pools where workloads cannot schedule due to taints, affinity, architecture, or zone constraints.

### 12.2. Required Node Count

If a node has 7.5 CPU and 29 GiB RAM allocatable, and you want to cap requests at 70% of allocatable to leave room for bursts and system variance, capacity planning can use 5.25 CPU and 20.3 GiB as the target budget. Required node count is the maximum across CPU, memory, IPs, or other constraints:

\[
N_{nodes} = \max(N_{CPU}, N_{memory}, N_{IP}, N_{placement})
\]

Then add spare nodes per availability requirements. This is a planning model; scheduler bin-packing, Pod anti-affinity, and topology spread can require more capacity than simple division indicates.

### 12.3. Node Failure and Zone Failure

If one node loss must be tolerated, calculate remaining capacity after removing the largest node or an arbitrary node per the failure model. If one zone loss must be tolerated, remaining zones must have enough capacity to absorb the workload per policy. Do not assume the node autoscaler can always add machines immediately: quotas, subnet IPs, and provider capacity can block scale-out.

### 12.4. DaemonSets and System Overhead

Every new node may run additional DaemonSets such as CNI, log agents, security agents, monitoring agents, and storage plugins. Include their requests in the node pool budget. A new node does not contribute 100% of its CPU/RAM to applications.

## 13. Cloud Quotas and Platform Limits

Quotas are resource limits enforced by the provider on an account/project, region, zone, or service. Quotas can differ from the physical capacity actually remaining in a region.

### 13.1. Quota Categories to Check

| Category | Example Limits |
| --- | --- |
| Compute | Total vCPUs per family/region, VM count, dedicated hosts |
| Storage | Disk count, volume size, snapshots, IOPS/throughput |
| Network | VPC/subnet, private/public IPs, NAT gateways, load balancers |
| Kubernetes/managed services | Clusters, node pools, node counts, services/LBs, Pod IP ranges |
| Database | Instance sizes, storage, connections, read replicas |
| API/control plane | API rates, operation concurrency, resource counts |
| Security | Certificates, secrets, keys, policy attachments |
| Observability | Log ingest, metric series, retention, trace volume |

### 13.2. Quotas by Scope

A quota may apply per region, zone, resource family, or project. Check the exact scope of production and DR environments. Account-wide remaining quota does not guarantee that a specific region or instance family has enough quota.

### 13.3. Quota and Provider Capacity Are Two Different Things

Quota allows an account to request up to a maximum amount of resources; provider capacity is actual provisioning availability at request time. Having quota does not guarantee a VM type or zone is always available. For critical workloads, consider multiple instance types, zones, capacity reservations, or appropriate fallback plans.

### 13.4. Request Quota Increases Before Release

If estimates exceed quotas, submit increase requests ahead of the release and wait for confirmation. Do not treat submitting a ticket as the quota already being raised. Record current quota, needed quota, scope, owner, and required completion deadline.

### 13.5. API Rate Limits and Control Plane

Large rollouts can generate many simultaneous API calls: creating VMs, attaching disks, updating load balancers, creating targets, attaching policies, or syncing resources. Control-plane rate limits can slow down or time out a rollout. Batch operations and cap concurrency if the platform throttles APIs.

## 14. Storage and Ephemeral Disk

Although this lesson focuses on CPU, memory, connections, and IPs, storage can block a rollout if images or workloads require large disks.

Account for:
- OS/root disk per VM.
- Ephemeral storage for container writable layers, logs, and temporary files.
- Persistent volumes/PVCs and storage class quotas.
- IOPS, throughput, and latency.
- Snapshot/image build storage.
- Log volume during debugging or rollout.
- Capacity for database migrations, backups, and cache warmup.

Rolling or Blue-Green can temporarily double disks/volumes. If each VM has a 100 GiB disk and Blue-Green runs two 10-VM pools, instance-attached disk demand can approach 2 TiB, excluding snapshots and independent data. Shared data vs. per-instance attached volumes must be calculated according to the actual architecture.

## 15. Autoscaling and Headroom

Autoscaling helps adjust capacity with load, but it does not replace capacity planning.

### 15.1. Horizontal Scaling

HPA or autoscaling groups adjust replica/VM counts based on metrics. Define:
- Min/max replicas.
- Scale-up rate and stabilization window.
- Startup/boot time.
- Warmup and readiness.
- Quotas, subnet IPs, and node capacity.
- Impact on DB connections and downstreams.

If the autoscaler adds replicas faster than IPs or DB connections can be allocated, scale-out can worsen an incident.

### 15.2. Vertical Scaling

Increasing CPU/memory for an instance or Pod can reduce required replica count, but increases cost, reduces placement flexibility, and may require restarts. Identify limits of node flavors, VM families, and the application runtime.

### 15.3. Headroom by Failure Mode

Headroom must cover selected scenarios:
- Peak traffic.
- Loss of one node/zone.
- Rolling surge.
- Blue-Green overlap.
- Canary pool and retries.
- Queue backlog catch-up.
- Scale-out delay.

Do not mechanically add up mutually exclusive scenarios, yet do not ignore cases that can happen concurrently. Document planning scenarios and assumptions explicitly.

### 15.4. Warm Capacity vs. Cold Capacity

Warm capacity consists of resources already running or ready to take load; cold capacity requires provisioning, booting, and warmup time. With low RTOs, you cannot rely solely on available quota or scaling from zero. Measure VM provisioning, boot, image pull, readiness, and cache warmup times.

## 16. Estimating Rollout Cost

Release costs include steady-state and temporary incremental portions.

### 16.1. Cost Components

- Compute instances/nodes during the overlap window.
- Memory/CPU overprovisioning and reserved capacity.
- Disks, snapshots, and image storage.
- Load balancers, NAT, public IPs, and data transfer.
- Managed database connections/proxies or read replicas.
- Observability ingest during rollout.
- Per-core/per-instance licenses.
- DR or Blue-Green environment costs.
- Idle resource costs during the rollback window.

### 16.2. Simple Estimation Formula

\[
Cost_{release} = \sum_i (Rate_i \times Quantity_i \times Duration_i)
\]

For example, if Green needs 4 extra VMs for 2 hours at 0.20 currency units/hour per VM, overlap compute cost is:

\[
4 \times 0.20 \times 2 = 1.60
\]

Add disk, LB, network, and other services. Actual pricing depends on provider, region, discounts, commitments, and billing granularity.

### 16.3. Comparing Cost Against Risk

Recreate can be cheaper but introduces downtime. Blue-Green consumes more resources but enables rapid traffic switching if the old pool remains ready. Canary usually saves overlap compute but requires solid telemetry, routing, and automation. Decisions must balance cost against downtime and failure impact.

## 17. Pre-Release Capacity Gates

Before promoting, establish capacity gates for every critical resource.

| Resource | Pre-Release Condition | In-Rollout Condition |
| --- | --- | --- |
| CPU requests | Schedulable capacity exists for peak replicas | No Pending Pods due to CPU; throttling within threshold |
| Memory | Nodes have remaining memory headroom | No OOM/restarts or node memory pressure |
| Connections | Total max pools below DB/proxy budget | Active/waiting connections within guardrails |
| IP | Subnet/CNI has enough IPs for peak Pods/VMs | No IP allocation failures |
| Network | NIC/NAT/LB has enough throughput and ports | No drops, NAT exhaustion, or packet loss |
| Quota | Quota sufficient for the right region/family | Create/attach/update APIs not quota/throttle-limited |
| Storage | Disk/IOPS/volume quota sufficient | No disk pressure or abnormal latency |
| Cost | Overlap cost within budget | Owner and cleanup conditions defined |

If capacity metrics are missing or stale, the status must be insufficient evidence. Do not treat "no alerts seen" as confirmation of available capacity.

## 18. Service Capacity Calculation Example

Suppose `orders-api` runs 10 production replicas. Load testing shows each replica sustains 500 requests/second with 1 CPU core request and 1.5 GiB memory request within SLO. Expected peak is 4,000 requests/second. Rolling Update uses `maxSurge` 30%. Each Pod has a max DB pool of 20 connections and needs one Pod IP.

### 18.1. Steady-State Replicas

\[
N = \left\lceil \frac{4{,}000}{500} \right\rceil = 8
\]

However, the organization wants to keep 10 replicas for headroom and zone distribution. Use 10 as `desiredReplicas`.

### 18.2. Peak Pods During Rolling Update

30% surge on 10 is 3 Pods. Peak is roughly 13 Pods. CPU requests are 13 cores; memory requests are 19.5 GiB. Add sidecar/system overhead and check node allocatable capacity.

### 18.3. Connection Budget

10 steady-state Pods have up to 200 DB connections. During a 13-Pod surge, pools can reach 260. If the database allocates only 220 connections to this service, the current pool configuration exceeds the budget by 40 connections. You must shrink the pool, use a proxy/multiplexer, increase the budget in a controlled manner, or adjust rollout concurrency.

### 18.4. Pod IPs

If each Pod requires a dedicated IP, at least 13 IPs are needed for this service at peak, plus other Pods, jobs, HPA, and headroom. Verify that IPAM/CNI can still allocate this count on the relevant nodes/zones.

### 18.5. Blue-Green

If Blue has 10 Pods and Green creates 10 Pods in parallel, peak can be 20 Pods, 20 CPU requests, 30 GiB memory requests, and up to 400 DB connections if each Pod opens a pool of 20. The database connection budget may become the bottleneck before CPU. You can shrink Green's pool during the smoke phase and scale it up per the cutover plan, but you must verify behavior when Green takes full traffic.

This example shows that for the exact same service, the rollout strategy substantially changes temporary resource demand.

## 19. Lab Exercise: Capacity Review Before Canary and Blue-Green

A checkout system runs 12 replicas. Load testing shows each replica needs 1.2 CPU and 2 GiB memory at target load. Each replica opens up to 25 DB connections. The system requires:
- Canary adding 3 replicas.
- Blue-Green potentially running 12 additional replicas.
- DB allocating a maximum of 360 connections to checkout.
- Subnet/CNI having 40 Pod IPs available.
- Node pool having 10 CPU request capacity and 16 GiB memory request capacity remaining after steady state.
- Cloud quota having enough VMs, while the load balancer target group quota has zero remaining capacity.

Answer:

1. Calculate steady-state CPU and memory requests for 12 replicas.
2. Calculate peak CPU, memory, and DB connections when Canary adds 3 replicas.
3. Calculate peak CPU, memory, and DB connections when Blue-Green adds 12 replicas.
4. Does the subnet/CNI have enough IPs for each scenario, counting checkout Pods alone?
5. Does the node pool have enough request capacity for Canary and Blue-Green?
6. Which quota is blocking Blue-Green even though compute quota is sufficient?
7. Propose a deployment approach and prerequisites to complete before release.

### Reference Solution

Steady-state:
- CPU requests = 12 × 1.2 = 14.4 CPU.
- Memory requests = 12 × 2 = 24 GiB.
- Max DB connections = 12 × 25 = 300.

Canary with 15 replicas:
- CPU = 18 CPU.
- Memory = 30 GiB.
- Max DB connections = 375.
- Minimum Pod IPs = 15.

The node pool has 10 CPU and 16 GiB request capacity left, which covers Canary's extra 3.6 CPU and 6 GiB if placement and headroom constraints are met. The 360 DB budget is insufficient for 375 connections; pool size must be reduced or connection architecture adjusted before rollout. The subnet's 40 remaining IPs cover 15 Pods alone, though other workloads and headroom must be added.

Blue-Green with 24 replicas:
- CPU = 28.8 CPU.
- Memory = 48 GiB.
- Max DB connections = 600.
- Minimum Pod IPs = 24.

The additional Green pool needs 14.4 CPU and 24 GiB, exceeding the remaining 10 CPU and 16 GiB capacity. The 360 DB budget cannot cover 600. The load balancer has no remaining target group quota to create the Green pool. You must add node/cluster capacity, adjust connection pools or proxies, verify IPs, and request a target group quota increase before selecting that option.

Do not conclude capacity is sufficient from total CPU/RAM alone. Check node placement, zones, autoscaler delays, CNI, LB, database, and shared workloads. While blockers remain unresolved, you can choose Canary with a smaller pool once the connection budget is met, or split the release into controlled batches.

## 20. Checklist and Operational Principles

### Before Calculating

- [ ] Peak baseline and workload mix available.
- [ ] Load test performed at target load.
- [ ] SLOs, concurrency, and growth forecast defined.
- [ ] Workloads sharing dependencies inventoried.

### CPU and Memory

- [ ] Demand calculated from benchmarks or telemetry.
- [ ] Requests, limits, and usage separated.
- [ ] Startup/peak memory and OOM risks accounted for.
- [ ] Sidecars, DaemonSets, workers, and system overhead added.
- [ ] Headroom included for node/zone failures as required.

### Connections and Network

- [ ] Total pools calculated for max replicas and surge.
- [ ] Worker, job, admin, and monitoring connections added.
- [ ] DB/proxy budget and reserved connections defined.
- [ ] Pool waits, timeouts, and connection storms monitored.
- [ ] Bandwidth, packet rates, NAT, conntrack, and ephemeral ports estimated.

### IPs and Quotas

- [ ] Node, Pod, LB, public/private, and egress IPs counted.
- [ ] CNI/IPAM mode and subnet headroom verified.
- [ ] Quotas checked for the exact account/project, region, and resource family.
- [ ] VM, vCPU, disk, LB, NAT, IP, and API rate limits checked.
- [ ] Quota increase confirmation obtained before release day if needed.

### Rollout and Cost

- [ ] Peak overlap calculated across Recreate/Rolling/Blue-Green/Canary.
- [ ] Storage/IOPS and observability overhead estimated.
- [ ] Capacity gates and telemetry freshness checks in place.
- [ ] Overlap and rollback window costs estimated.
- [ ] Scale-out, rollback, and cleanup plans defined.

### Operational Principles

Estimate capacity from measured workloads and SLOs, then include peaks and temporary resource increases during rollouts. CPU and memory are only two parts of the equation; connections, IPs, networks, storage, and quotas can become limits before compute does. On Kubernetes, use allocatable capacity and requests to assess schedulability; use usage, throttling, OOMs, and latency to assess runtime behavior.

Calculate connections from maximum replicas, not just steady-state replicas. Calculate IPs based on how CNI and the cloud provider actually allocate them. Check quotas per exact region/family and distinguish quotas from provider capacity. Finally, run rehearsals to verify the system can actually provision resources, shift traffic, and roll back within required timeframes.
