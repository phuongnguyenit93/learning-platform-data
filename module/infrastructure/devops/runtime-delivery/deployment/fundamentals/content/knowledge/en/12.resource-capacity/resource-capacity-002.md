# Resource Limits and Symptoms of Insufficient Capacity During Deployment

An application version can have valid source code and configuration yet still fail to deploy if the target environment lacks enough resources to run it. Even when the application starts successfully, insufficient CPU, memory, storage capacity, network connections, or dependent service quotas can slow down rollouts, increase request errors, or cause instances to restart repeatedly.

**Capacity** is the system's ability to accept and process workload within defined resource limits and operational targets. **Resource limits** specify the maximum amount of resources a workload or group of workloads is allowed to use. In **DEVOPS_DEPLOYMENT_FUNDAMENTALS**, understanding these two concepts helps teams forecast demand for a new version, preserve enough headroom when versions run side by side, and recognize signs of insufficient capacity before expanding a rollout.

## 1. Distinguishing resource demand, limits, and capacity

Three concepts are often confused:

- **Resource request or reservation:** the amount of resources a workload needs allocated or used as the basis for scheduling. This is usually the baseline used to decide whether a workload can be placed onto a node or allocated resources.
- **Resource limit:** the maximum threshold a workload is permitted to use for a constrainable resource. Upon hitting the limit, the workload may be throttled, denied further allocation, or terminated depending on the resource type and platform.
- **Available capacity:** the actual remaining resources that can still be allocated to workloads after subtracting used resources, reserved resources, system reservations, and limits at the node, cluster, account, or service level.

A request is not necessarily actual consumption; a limit does not guarantee the system always has that amount of resources available. For example, a container may have a 1 GiB memory limit, but if the node does not have enough free memory to start a new container, setting a limit does not create more RAM. Similarly, a high CPU limit does not ensure the application gets CPU if the node is overloaded or upstream quotas restrict it.

Capacity must be evaluated across multiple layers: process/container, node or virtual machine, cluster, cloud account, and dependent services like databases, queues, or registries. Spare resources at one layer cannot compensate for another layer hitting its limit.

## 2. Resource types to monitor

### CPU

CPU determines execution speed for threads, request handling, encryption, compression, garbage collection, and background tasks. When CPU is scarce, processing time increases, request queues lengthen, and p95/p99 latency can degrade even before error rates begin to climb.

A workload with a CPU limit can be throttled when exceeding its allocated quota within a throttling interval. Common symptoms are rising throttling rates, CPU usage pinned near the limit for extended periods, and increased response times. Too low a CPU request can cause the scheduler to view a workload as lighter than its real demand, placing too many workloads on the same node and causing CPU contention.

### Memory

Memory is used for the heap, caches, buffers, thread stacks, runtime, and libraries. When approaching the limit, garbage collection may run frequently, the application experiences higher latency, or allocations fail. When exceeding the limit, the runtime or operating system may terminate the process; in container environments, this is commonly surfaced via a status such as `OOMKilled`.

Memory requests should reflect normal usage and reasonable variance. Memory limits must accommodate real peaks, including startup, data loading, cold caches, batch tasks, and times when multiple instances start simultaneously during a rollout. Setting limits too low can cause repeated process kills; setting them too high without corresponding capacity can prevent the scheduler from placing the workload.

### Storage and I/O

Applications may require space for image caches, logs, temporary files, uploads, intermediate processing data, and volumes. Running out of disk space or inodes can cause image pulls to fail, containers to fail writing files, logs to be dropped, or nodes to become unable to accept new workloads.

Free disk capacity does not fully reflect storage performance. Volume IOPS, throughput, and latency can also be bottlenecks. A migration or backfill generating heavy writes can slow down the database even when CPU and memory still have headroom.

### Network and connections

Networking has limits on bandwidth, packet rate, concurrent connections, NAT/conntrack tables, sockets, and file descriptors. When connection counts rise during a rollout, the application can hit timeouts, socket open errors, or exhausted connection pools. A node may have free CPU and RAM yet still be unable to serve additional workloads due to network or OS limits.

### Resources and quotas in dependent services

Databases have limits on connections, transactions, IOPS, or throughput; message brokers have limits on connections, partitions, consumers, or publish rates; external APIs have rate limits; cloud accounts have quotas for IPs, load balancers, volumes, or instances. These limits are also part of capacity.

For example, a rollout scaling pods from 10 to 16 could push total database connection pools past `max_connections`, even when the cluster has plenty of CPU and RAM. Therefore, capacity must be calculated across the entire request path.

## 3. Symptoms of insufficient capacity during deployment

Resource shortages can appear at different stages and produce different symptoms:

| Symptom | Possible cause | Impact |
|---|---|---|
| Workload stays in Pending or unscheduled state | Requests exceed node capacity, quotas, or placement constraints | Rollout cannot create enough new instances |
| Container `OOMKilled` or restarting repeatedly | Memory limit too low, memory leak, or peak exceeds expectations | Unstable instances, readiness failures |
| Rising CPU throttling, rising latency | Insufficient CPU limit or node capacity | Slow requests, growing queues |
| Image pull or file write failures | Lack of disk, inodes, registry bandwidth, or storage permissions | Instances cannot start |
| Timeouts connecting to database/broker | Dependent connection quota, IOPS, or throughput threshold reached | Application fails readiness or errors on requests |
| Error rate rises as traffic increases | Backend or dependency saturated | Canary may look fine under low load but fail when scaled |
| Autoscaler cannot increase replicas | Lack of nodes, cloud quota, or metrics not reflecting true load | Capacity fails to keep up with demand |

A single symptom alone is not enough to conclude the cause. For instance, `Pending` can be caused by a node lacking CPU, but also by node selectors, affinity, taints, storage zones, or quotas. Cross-check events, metrics, and logs at the right resource layer.

## 4. Capacity must include rollout overhead

During version replacement, the system typically runs old and new versions in parallel. As a result, resource demand during a rollout can exceed steady-state operating levels.

With rolling deployments, instance counts can temporarily increase according to surge settings. With blue-green, two pools may coexist until traffic shifts and verification passes. Canary requires dedicated resources for the new backend while stable continues handling most traffic. Migrations, cache warm-ups, and post-deployment tests can also add extra load.

For example, a service has 10 instances, each requesting 500 millicores of CPU and 768 MiB of memory. If the rollout allows 3 additional new instances, declared surge requests alone need an extra 1.5 CPU and 2.25 GiB of memory, not counting daemons, system background processes, image caches, logs, and headroom. Without this reserve, new instances can get stuck in `Pending` and stall the rollout.

Capacity planning must include:

- Old and new instances running concurrently at rollout peak.
- Resources for init containers, sidecars, monitoring agents, and migration tasks.
- Elevated usage during cold caches or simultaneous instance startups.
- Connections to databases, queues, caches, and external APIs from both versions.
- Buffer resources for node failures or concurrent load spikes in other workloads.
- Quota limits at cluster, account, and region levels.

Do not calculate by replica count alone. A new version may consume more memory due to cache or runtime changes; a new sidecar may increase CPU and network usage; a migration may spike database I/O.

## 5. Headroom and safety margins

**Headroom** is the capacity held in reserve to absorb load fluctuations, rollouts, node failures, or sudden spikes in demand. If the system continuously runs right at its limits, a small change or a single failed node can leave multiple workloads unschedulable.

Headroom should be determined by resource type and service criticality. CPU can be shared more flexibly than memory; memory should avoid excessive overcommit if workloads have unpredictable peaks. Database connections need reserves for administrative tasks, migrations, and other services. Storage needs room for log spikes and image replacements.

A simple evaluation method is to compare projected peak demand against allocatable capacity after subtracting system reservations and failure reserves. There is no universal headroom percentage suited to every platform; base it on load history, growth rate, provisioning lead time, and recovery targets.

If a cluster only has enough capacity when every node is healthy, the team must clearly define what happens when a node is lost. For critical services, size capacity for an N-1 scenario or appropriate failure domain: the system can still maintain minimum service levels after losing part of its infrastructure.

## 6. Requests, limits, quotas, and overcommit

In container orchestration platforms, resource requests are typically used for scheduling and allocation; resource limits control maximum usage. Understand the specific platform semantics because CPU, memory, and ephemeral storage behave differently under enforcement.

**Requests too low:** the scheduler may pack too many workloads onto the same node. As load rises, workloads contend for resources, causing throttling or high latency.

**Requests too high:** workloads struggle to be scheduled even though actual usage is low, causing wasted capacity and prolonged `Pending` states.

**Limits too low:** the application suffers throttling, OOM, or insufficient capacity to handle startup/peaks.

**Limits too high or unset:** a misbehaving workload can starve other workloads of resources. If the platform permits overcommit, understand priority mechanisms and behavior under node pressure.

**Namespace/project/account quotas:** total requests, object counts, or resources can be capped even when nodes still have free resources. Upon hitting a quota, creating replicas or auxiliary resources may be rejected.

Requests and limits should be tuned using observed data from production-like environments. Relying solely on averages misses startup peaks and traffic spikes. Look at p95/p99 distributions, peak levels, peak duration, and growth across releases.

## 7. Autoscaling does not replace capacity planning

Autoscaling can add replicas or provision nodes when load increases, but it does not create capacity instantaneously and cannot bypass quotas or dependent service limits.

Horizontal scaling adds instances and fits when workloads can be partitioned and backend dependencies can handle extra connections. Vertical scaling increases CPU or memory per instance, though it may require restarts and is bounded by machine size. Cluster/node autoscaling adds nodes when the scheduler cannot place workloads, but requires provisioning, image pulling, and node initialization time.

Limits to account for:

- Triggering metrics can lag behind actual load.
- Node creation, image pulls, and application startup create delay before new capacity is ready.
- Cloud, IP, volume, or zone quotas can block scale-out.
- Databases or external APIs may saturate before the application reaches desired replicas.
- Scale-out can increase costs or create amplification effects when retries and connection pools are unbounded.

Therefore, autoscaling must be paired with minimum/maximum replicas, quotas, headroom, startup time, connection budgets, and load testing. During rollouts, you may need to pre-provision capacity or throttle traffic ramp speed so the autoscaler has time to react.

## 8. Distinguishing capacity shortage from application bugs

Symptoms can look similar: readiness failures, request timeouts, or process restarts. To tell them apart, correlate signals across multiple layers:

| Observation | Suggests capacity shortage | Suggests application/config bug |
|---|---|---|
| CPU | Throttling or saturated usage alongside rising latency | Low CPU while process crashes or fails to open listener |
| Memory | Working set near limit, OOM events, restarts at peak | Config errors or exceptions occurring with plenty of free memory |
| Scheduler | Pending with insufficient resources/quota events | Pending due to node selector, affinity, or image policy |
| Storage | Disk/inodes full, rising I/O latency | Invalid paths or incorrect file permissions |
| Dependency | Connection count, IOPS, rate limit, or queue backlog hitting limits | Wrong DNS, invalid credentials, or non-existent endpoint |
| Traffic | Errors increase with load or replica count | Errors reproduce even at low load with ample resources |

An effective investigation technique is comparing the new version against the stable version under the same load profile. If both slow down when a node or database saturates, the root cause likely lies in shared capacity. If only the new version increases memory or opens more connections, changes in the artifact or configuration may be the direct cause.

## 9. Example: rolling update stuck in Pending

Suppose `orders-api` is running 12 replicas on a cluster. Each replica declares a 500 millicore CPU request and a 768 MiB memory request. The cluster still has some CPU left, but allocatable memory is nearly exhausted by other workloads. The rolling update is configured to allow 3 new replicas before replacing old instances.

When the rollout starts, the scheduler cannot place enough new replicas because total memory requests exceed available capacity. The new replicas stay `Pending`; the old version continues serving, but the rollout makes no progress. If the team only checks overall CPU, they might conclude the cluster has spare resources and fail to understand why the rollout is stuck.

The team inspects scheduler events and sees an insufficient memory reason. Metrics show nodes have very little headroom; meanwhile, some new replicas show a higher memory peak due to cache initialization. The team can choose one or more actions: add nodes or raise quotas, evict/remove unnecessary workloads, adjust surge to replace fewer instances per batch, or optimize the new version's memory after measurement and testing.

If reducing surge, check whether available replicas still meet capacity and SLOs throughout the rollout. If adding nodes, confirm region quotas, node readiness time, and database connections remain sufficient. Once capacity is available, the team resumes the rollout step by step while monitoring the new version's memory peak.

This example shows that capacity does not just determine whether an application can run; it also dictates the speed and safety of the rollout strategy.

## 10. Mitigations when capacity is insufficient

When insufficient capacity is detected, choose an action matching the constrained layer:

- **Adjust rollout:** reduce surge, use smaller batches, limit canary percentage, or pick a lower-traffic window.
- **Add resources:** add nodes, resize machines, expand volumes, or request quota increases through proper procedures.
- **Reduce demand:** optimize memory/CPU, trim unnecessary caches, cap concurrency, or move batch tasks out of peak hours.
- **Protect dependencies:** cap connection pools, concurrency, retries, and migration speed so databases or brokers are not overloaded.
- **Prioritize workloads:** ensure critical services have appropriate resource reservations and priority policies.
- **Pause rollout:** if minimum serving levels cannot be guaranteed, halt expansion to avoid making the situation worse.

Do not blindly raise limits. If a node lacks capacity, a higher limit does not solve scheduling. If database connections are already exhausted, adding application replicas can worsen the outage. Identify the bottleneck before changing configuration.

## 11. Monitoring capacity and setting alert thresholds

Capacity should be monitored before, during, and after rollouts. Useful signals include:

- CPU usage, throttling, and CPU wait time by workload/node.
- Memory working set, peaks, OOM events, restarts, and cache usage ratio.
- Disk usage, inodes, ephemeral storage, IOPS, throughput, and storage latency.
- Network throughput, packet drops, connection count, sockets/file descriptors, and conntrack pressure.
- Pending workloads, scheduler rejection reasons, and remaining quotas.
- Database connections, query latency, locks, IOPS, and transaction rate.
- Queue depth, consumer lag, broker connections, and publish/consume rates.
- Desired/available replicas, rollout progress, autoscaler activity, and scale-out duration.
- Request rate, error rate, p95/p99 latency, and service saturation.

Metrics should be segmented by version, node, namespace, or environment where appropriate. Cluster-wide aggregates can hide a specific overloaded node or a new version consuming more resources.

Alert thresholds should reflect both usage level and sustained duration. A brief CPU spike may be normal; prolonged high CPU throttling paired with rising latency signals a need for action. For memory, alert well ahead of the limit so there is time to pause the rollout or add capacity before OOM occurs.

## 12. Pre-rollout capacity checklist

Before starting a deployment, the owner should confirm:

- CPU, memory, storage, and network usage have been measured for both the current version and the new workload.
- Requests/limits reflect real usage, including startup and peaks.
- Cluster/node/account quotas are sufficient for old and new instances to coexist.
- Headroom exists for surge, node failures, and system workloads.
- Storage has enough capacity, inodes, and I/O for images, logs, temp files, and migrations.
- Dependent databases, queues, caches, and APIs have remaining connection/concurrency/throughput budget.
- Autoscalers have appropriate limits, quotas allow scaling, and provisioning lead time is accounted for.
- The rollout strategy will not drop available replicas below serving requirements.
- Metrics and alerts are in place to detect Pending, throttling, OOM, saturation, and rising latency.
- Rollout stop conditions and an owner are defined if capacity thresholds are breached.

Resource limits and capacity should be treated as part of the deployment plan. When teams understand requests, limits, quotas, and headroom at every layer—while accounting for the added load of old and new versions running in parallel—rollouts can progress more steadily and reduce the risk of turning a release into a resource-exhaustion incident.
