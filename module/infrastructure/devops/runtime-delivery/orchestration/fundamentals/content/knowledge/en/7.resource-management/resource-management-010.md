# Evaluating Cost and Performance When Sizing Workloads or Nodes

Sizing workloads and nodes is a balancing decision across cost, performance, and fault tolerance. Workloads sized too small can run short of CPU, memory, or I/O under load spikes. Workloads sized too large make it harder for the scheduler to pack Pods, lower node utilization, and force organizations to pay for unused capacity. Nodes that are too small increase machine count and system reservation overhead; nodes that are too large can create concentration points, widen the blast radius when a node fails, and waste money if workloads cannot utilize that shape.

Accordingly, sizing is not just picking CPU and RAM from averages. You must understand load profiles, latency targets, growth patterns, resource limits, scheduler bin packing, and infrastructure pricing models. A sound configuration helps workloads meet SLOs at a reasonable cost under both normal and peak conditions.

In the **DEVOPS_ORCHESTRATION_FUNDAMENTALS** module, learners study scheduling, resource management, autoscaling, and workload lifecycles on Kubernetes clusters. This lesson connects those concepts to evaluate cost and performance when choosing sizes for Pods, Deployments, and node pools.

## 1. Two Sizing Levels: Workload and Node

Sizing happens at two interrelated levels:

- **Workload sizing:** determining replica counts, CPU/memory requests and limits, ephemeral storage, extended resources, probes, and application concurrency.
- **Node sizing:** selecting machine types or node shapes matching aggregate workloads, including CPU count, memory, CPU family, networking, storage, GPUs, and platform limits.

Workload sizing answers how many resources a single replica needs and how many replicas the system requires at each load level. Node sizing answers what node type and how many nodes are needed to run those workloads alongside system components.

These two decisions form a feedback loop:

1. Measure load and determine application demand.
2. Set appropriate requests/limits and replica counts.
3. Choose node pools with suitable allocatable capacity and hardware traits.
4. Observe scheduling, utilization, and SLOs.
5. Adjust workloads or nodes to improve cost and performance.

Do not size workloads independently of nodes. A request that fits cleanly on a large node can cause fragmentation on a small node. Conversely, nodes rich in CPU yet low in memory may poorly fit memory-intensive workloads.

## 2. Define Objectives Before Choosing Sizes

Before altering resources, define what the workload must achieve. Common objectives:

| Objective | Metrics to Monitor | Meaning |
|---|---|---|
| User responsiveness | p50, p95, p99 latency, error rate | Evaluate user experience and stability |
| Sufficient throughput | Requests/second, jobs/minute, throughput | Measure real processing capacity |
| Maintain stability | Restarts, OOMKilled, throttling, eviction | Detect resource shortages or overly tight limits |
| Efficient resource use | CPU/memory usage vs. requests and allocatable | Spot overprovisioning or underprovisioning |
| Cost control | Cost per hour, cost per request/job, cost per replica | Compare efficiency across options |
| Fault resilience | SLO during node/zone loss, recovery time | Evaluate headroom and reserves |

SLOs must be defined before optimizing cost. If cutting cost pushes p99 latency past thresholds or increases error rates, that is not a good configuration even if average CPU utilization looks tidier.

A realistic target might be: serve 2,000 requests/second, p95 under 150 ms, error rate under 0.1%, sustain service upon losing one node, and optimize cost per million requests. These figures are only examples; each system must set targets according to business needs.

## 3. Measuring Workload Load Characteristics

Not all applications scale resource consumption the same way. Before sizing, identify which resource constrains the application.

### CPU-Bound

CPU-bound workloads demand heavy CPU processing time. Examples: encryption, compression, image processing, data computation, or algorithmic execution. When CPU is scarce, throughput can drop and latency rises. CPU throttling can also degrade p95/p99.

### Memory-Bound

Memory-bound workloads maintain large working sets, big caches, or process data in RAM. Examples: in-memory caches, data analytics, large-heap JVMs, or databases. Memory scarcity can trigger heavy garbage collection, OS-level paging, OOMKilled, or eviction.

### I/O-Bound

I/O-bound workloads spend time waiting on storage reads/writes or network communication. Adding CPU may yield little gain when time is spent mostly in I/O. Examine storage latency, IOPS, throughput, network RTT, and bottlenecks in downstream dependencies.

### Mixed and Bursty Workloads

Many applications experience load shifts by hour, batch window, or events. Averages can mask short peaks. Measure percentiles, burst durations, and load ramp rates to determine headroom and scaling approaches.

Questions to answer:

- What are CPU and memory levels during normal load, peak hours, and unusual spikes?
- Does load grow with request rate, payload size, or concurrent connections?
- How many requests/second can one replica handle before latency breaches the SLO?
- Can the application scale horizontally, or does shared state limit replica count?
- How long does a new replica take to start?
- Does the application keep local caches or sessions that make scale-in ineffective?
- When a node fails, how long does the workload take to reschedule and become ready elsewhere?

## 4. Choosing Requests and Limits from Data

Requests and limits directly govern the scheduler and runtime. When sizing:

- CPU requests should reflect reasonable CPU demand for scheduling and resource sharing under contention.
- Memory requests should reflect required working set to lower node-pressure and eviction risk.
- CPU limits set a CPU ceiling and can cause throttling when containers exhaust quota.
- Memory limits set a cap; exceeding it can lead to an OOM kill.

Example API container:

~~~yaml
resources:
  requests:
    cpu: 500m
    memory: 768Mi
  limits:
    cpu: "2"
    memory: 1536Mi
~~~

The scheduler counts 500m CPU and 768Mi memory when evaluating Pod placement. At runtime, the container can use more CPU than its request if the node has capacity, up to the limit. Memory can also rise above the request, though hitting the limit risks `OOMKilled`.

Do not set requests purely to simple average CPU. If requests sit well below peak-hour demand, the scheduler can pack too many Pods onto a node and create contention. If requests are too high, nodes appear out of allocatable capacity even while actual resources sit idle.

### Setting Headroom for Variance

Headroom is reserve capacity kept to absorb load growth, fluctuations, and failures. Headroom can be built by:

- Setting requests high enough that workloads have baseline capacity under contention.
- Setting limits aligned with legitimate peaks and acceptable risk.
- Maintaining standby nodes/replicas per SLO requirements.
- Scaling ahead of load if schedules or predictive signals exist.

Headroom does not mean keeping the whole cluster heavily idle. Measure load volatility and the time needed to spin up extra replicas/nodes. Workloads with rapid load spikes may need larger reserves than those that ramp gradually.

### Do Not Overlook Init Containers and Pod Overhead

A Pod's effective resources also depend on init containers, native sidecars, and Pod overhead if declared by a RuntimeClass. An init container needing substantial memory during startup can raise the Pod's scheduling requirement. When calculating total capacity, use effective Pod specifications rather than summing only the main application container requests.

## 5. Cost of Overprovisioning vs. Underprovisioning

### Overprovisioning

When requests sit above actual demand most of the time:

- The scheduler may refuse new Pods even when nodes still have real CPU/memory free.
- The cluster needs more nodes to satisfy aggregate requests.
- Allocatable utilization stays low, increasing cost per unit of work.
- Request-based HPA utilization may appear lower even while the application handles substantial load.

For example, a container requests 2 CPU yet typically uses only 300m. The scheduler still counts 2 CPU for the Pod. Across 20 replicas, total requests equal 40 CPU while sustained usage is only around 6 CPU. That gap can force operations to pay for extra nodes.

### Underprovisioning

When requests sit below actual demand:

- The scheduler can pack too many workloads onto the same node.
- CPU contention increases latency and lowers throughput.
- Memory pressure can trigger evictions.
- Pods hitting memory limits can be `OOMKilled`.
- Workloads take longer to process or recover.

If limits are too low, CPU throttling and OOM kills can degrade performance even when nodes have free resources. If limits are too high or omitted, a container can consume more resources than intended and impact neighboring workloads during node contention.

### Cost Is More Than Node Price

When comparing configurations, include:

- Node/VM cost or provisioned compute capacity.
- Storage, network egress, load balancers, and supporting services.
- Resources reserved for system processes, DaemonSets, and observability agents.
- Reserves needed to tolerate node or zone failures.
- Operational overhead from running too many tiny nodes or too few huge nodes.
- Business cost of latency, retries, timeouts, and failed requests.

An option that looks cheaper per node can cost more overall if it demands more nodes, creates heavier overhead, or drives up failed requests.

## 6. Choosing Node Size: Small, Medium, or Large?

No single node shape is optimal for every workload. Compare packing density, overhead, flexibility, and failure blast radius.

| Characteristic | Small Nodes | Medium Nodes | Large Nodes |
|---|---|---|---|
| Pod density per node | Lower | Moderate | Higher |
| Cluster-wide system overhead | Can rise due to high node count | Balanced | Can lower the number of nodes to manage |
| Workload placement | Flexible in small increments | Balances density and spread | Easily accommodates large workloads |
| Resource fragmentation | Can struggle to place large Pods | Depends on CPU/RAM ratio | Can reduce certain fragmentation |
| Blast radius on node failure | Typically fewer Pods affected | Moderate | Potentially many Pods affected |
| Node pool scaling | Scales in small steps | Medium steps | Changes capacity in large jumps |
| Suitable workloads | Small services, workloads needing pool isolation | General APIs and workers | High memory/CPU, batch, or consolidated workloads |

### Small Nodes

Small nodes allow scaling node pools in fine increments and limit how many workloads are affected when one node fails. However, running many nodes increases resources consumed by kubelet, the OS, DaemonSets, network agents, and monitoring. Those components carry a fixed per-node cost, so clusters with too many tiny nodes use allocatable capacity inefficiently.

Small nodes are also prone to situations where a Pod requests more resources than any single node has remaining, even while cluster-wide totals look sufficient. This is resource fragmentation.

### Large Nodes

Large nodes reduce node management count and pack large workloads better. They suit applications requiring lots of memory or CPU on a single host. However, large nodes carry a wide blast radius during failures, upgrades, or drains. If workloads cannot utilize concentrated capacity, unused headroom still costs money.

Nor does a large node automatically improve performance. If an application is bottlenecked on storage or external dependencies, adding CPU/RAM may not increase throughput proportionally.

### Medium Nodes

Medium nodes are often a sensible starting point for testing because they balance overhead, density, and blast radius. However, the final choice must match workload profiles and infrastructure offerings.

## 7. Bin Packing and Resource Fragmentation

The Kubernetes scheduler places Pods based on requests and placement constraints. Cluster Autoscaler can add nodes when Pending Pods can schedule on suitable new nodes. Node sizing affects bin packing efficiency.

For example, a node has 8 CPU allocatable and 32Gi memory. Suppose workload A needs 3 CPU/4Gi, workload B needs 2 CPU/12Gi, and workload C needs 2 CPU/12Gi. Total requests are 7 CPU/28Gi, arithmetically fitting one node. Yet if Pods carry incompatible affinity, anti-affinity, topology, or volume constraints, the scheduler may still be unable to co-locate them all.

Fragmentation occurs when free resources exist across nodes but not in the shape a Pod needs. For instance, several nodes each have 1 CPU free while a Pod needs 2 CPU; total free CPU across the cluster exceeds 2, yet no individual node qualifies.

Ways to reduce fragmentation:

- Pick node shapes whose CPU/RAM ratio matches workloads.
- Avoid inflating requests far beyond real demand.
- Minimize hard constraints that are not strictly mandatory.
- Use dedicated node pools for workloads with distinct resource profiles.
- Configure autoscalers with node groups large enough to accommodate big Pods.
- Evaluate topology spread and anti-affinity alongside packing efficiency.

Do not optimize bin packing down to zero headroom. A node running near 100% committed requests may look cost-effective on paper yet struggle to absorb bursts, rollouts, or replacement Pods when another node fails.

## 8. Scale Up vs. Scale Out

There are two primary scaling directions:

- **Scale up (vertical):** increase Pod CPU/memory or choose larger nodes.
- **Scale out (horizontal):** increase replica count or node count.

| Criterion | Scale Up | Scale Out |
|---|---|---|
| How capacity grows | Give more resources to one running unit | Add more parallel running units |
| Suitable for | Workloads hard to split, needing large memory, single-threaded | Stateless services, parallel workers, distributed load |
| Constraints | Max node/Pod size, stepwise cost jumps | Load-splitting ability, shared state, connection limits |
| Update impact | May require recreating Pods or replacing nodes | Can add replicas gradually if supported by the app |
| Fault tolerance | One large unit can concentrate failure | Multiple replicas spread failure better |

Scale out is usually effective for stateless workloads that split requests cleanly. However, adding replicas will not help if all replicas wait on a saturated database or hit connection-pool limits. Scale up can fit when a single process requires high memory or cannot parallelize work, though maximum node shapes and recovery speed must still be checked.

### Coordinating HPA and Cluster Autoscaler

HPA adjusts Pod counts from metrics. Cluster Autoscaler adjusts node counts when Pods fail to schedule due to insufficient resources and a matching node group can expand.

A scale-out chain typically proceeds as:

1. Request rate rises, increasing CPU utilization or application metrics.
2. HPA increases desired replicas.
3. Scheduler searches for nodes with enough allocatable capacity and matching placement rules.
4. If no node fits, Pods enter `Pending`.
5. Cluster Autoscaler expands a matching node pool.
6. Pods schedule, start up, and pass readiness probes.

This chain introduces latency. If workload traffic surges faster than nodes can be created and Pods can boot, keep headroom or scale on schedule/forecast. Autoscaling does not replace reserve capacity.

### VPA and Pod Resizing

Vertical Pod Autoscaler can output recommendations or update requests/limits from usage data. Some modes require recreating Pods to apply new sizes. VPA must coordinate with HPA; if both adjust based on CPU/memory, design metrics and control scope to avoid conflicts.

## 9. Calculating Cost per Unit of Work

Absolute node spend is not enough to compare two designs. Measure cost relative to completed work.

Key formulas:

\[
\text{Cost per request} =
\frac{\text{Total cost in period}}{\text{Successful requests in period}}
\]

\[
\text{Cost per job} =
\frac{\text{Total compute and supporting cost}}{\text{Completed jobs}}
\]

\[
\text{Resource utilization} =
\frac{\text{Actual usage}}{\text{Allocatable capacity}}
\]

Illustrative comparison:

| Option | Hourly Cost | Successful Requests/Hour | Cost per 1M Requests |
|---|---:|---:|---:|
| A: many small nodes | 12 units | 1,000,000 | 12 units |
| B: few large nodes | 10 units | 800,000 | 12.5 units |
| C: medium nodes, autoscale | 9 units | 1,000,000 | 9 units |

In this example, option C achieves a lower cost per request, assuming all options meet SLOs and provide equivalent fault tolerance. If option C suffers high p99 latency or cannot survive losing a node, the cost comparison is incomplete.

When computing cost per request, count successful requests rather than total incoming requests. If the system returns many errors or timeouts, cost per completed request rises. For batch jobs, count jobs finished on schedule or units of data processed.

### Allocating Node Cost to Workloads

In shared clusters, node costs can be attributed by requests, actual usage, or a hybrid model:

- **By requests:** predictable and ties accountability to reserved capacity, though may not reflect actual consumed resources.
- **By usage:** reflects real consumption, though can incentivize under-declaring requests and raise contention risk.
- **Hybrid:** allocate capacity reservation costs by requests and variable costs by usage, while accounting for system/overhead costs separately.

These are internal chargeback/showback models and do not necessarily match exact provider invoices. Agree on a consistent methodology so teams compare fairly.

## 10. Reserves, Fault Tolerance, and Cost

Clusters should not be sized solely for all nodes healthy. Define failure scenarios:

- Losing one node in a node pool.
- Losing one zone if running multi-zone.
- Draining a node for upgrades.
- A replica restarting or rolling out.
- A sudden load spike while the autoscaler is provisioning nodes.

Headroom must be sufficient for the scheduler to place replacement Pods or new replicas within SLO targets. If a cluster barely fits requests when every node is healthy, losing one node can leave Pods `Pending` until a new node finishes provisioning.

PodDisruptionBudgets can limit how many available Pods are disrupted concurrently during voluntary disruptions. PDBs do not protect against sudden crashes, create extra capacity, or guarantee replacement Pods can schedule.

When pricing reserves, weigh the cost of idle capacity against the business cost of downtime or service degradation. For critical services, reserves are an integral part of SLO design.

## 11. Repeatable Right-Sizing Workflow

A practical workflow for sizing workloads and nodes:

1. **Define SLOs and target load.** Set throughput, p95/p99 latency, error rate, recovery time, and failure scenarios to survive.
2. **Profile the workload.** Collect CPU, memory working set, I/O, network, request rate, and startup time under representative load.
3. **Find the saturation point.** Ramp load under control to find when latency, error rate, or throughput starts degrading.
4. **Propose requests/limits.** Pick requests adequate for baseline performance and limits suited to CPU throttling/OOM risk.
5. **Sum across replicas.** Multiply requests by target replicas, add overhead, and account for init containers and sidecars.
6. **Select node pools.** Compare CPU/RAM ratios, allocatable capacity, network, storage, GPUs, pricing, and required node count.
7. **Test scheduling.** Simulate or stage deployments to check bin packing, fragmentation, affinity, topology, and volume constraints.
8. **Test autoscaling and failures.** Verify scaling speed, resilience to losing a node/zone, rollouts, and drains.
9. **Compare cost per successful work.** Compare only options that satisfy identical SLOs and fault-tolerance rules.
10. **Roll out in phases.** Adjust one workload group or node pool first, monitor, and roll back if metrics degrade.
11. **Review periodically.** Load, application versions, and infrastructure pricing evolve; revisit sizing with fresh data.

## 12. Diagnosing Poor Sizing Indicators

| Indicator | Possible Cause | Inspection Direction |
|---|---|---|
| Pod Pending with Insufficient cpu/memory | Requests too large for remaining allocatable or mismatched node pool | Events, requests, allocatable, node pools, and fragmentation |
| Rising CPU throttling, degraded p99 latency | Low CPU limit or CPU contention | cgroup throttling metrics, CPU request/limit, node contention |
| Repeated OOMKilled | Low memory limit, leak, or growing working set | Container status, memory usage, heap/profiling, and logs |
| Low node usage yet Pods will not schedule | Requests already consumed capacity or hard constraints fragmented nodes | Requested resources, node labels, taints, affinity, and volumes |
| HPA adds replicas yet Pods stay Pending | Node pool out of capacity or autoscaler lacks matching nodes | HPA events, FailedScheduling, autoscaler events, and node groups |
| Many nodes show low utilization | Requests too high, skewed placement, or oversized/undersized pools | Usage/request ratio, Pod placement, bin packing, and overhead |
| Cost rises without throughput gain | Added resources do not address the bottleneck | Storage/network/dependency latency, profiling, and cost per successful request |
| Slow rollouts during scaling | Insufficient headroom, oversized requests, or tight placement | `maxSurge`, PDBs, scheduling events, node capacity, and startup time |

Helpful commands:

~~~bash
kubectl top nodes
kubectl top pods -A
kubectl describe node <node-name>
kubectl describe pod <pod-name>
kubectl get hpa -A
kubectl describe hpa <hpa-name>
kubectl get events --sort-by=.metadata.creationTimestamp
~~~

`kubectl top` shows usage supplied by Metrics Server. For a full assessment, pair it with requests, limits, throttling metrics, memory working set, node pressure, and SLOs. You cannot conclude a node has surplus capacity from a single low CPU usage reading.

## 13. Common Misconceptions

**"Nodes with more CPU always make applications faster."** Performance also depends on memory, storage, networking, lock contention, and external dependencies. Adding CPU does not fix every bottleneck.

**"Low CPU usage means requests can be cut right away."** Inspect percentiles, bursts, contention levels, and node-loss requirements. Low averages can hide critical short peaks.

**"Lower requests always make the cluster cheaper."** Low requests increase Pod density yet can cause the scheduler to overpack nodes and raise contention, eviction, or latency.

**"Large nodes are always cheaper than many small nodes."** Large nodes reduce overhead yet create a large blast radius and waste money if underutilized. Compare total cost per completed unit of work.

**"Autoscalers can replace headroom."** Autoscalers have startup latency and depend on node-group limits. Fast traffic surges or slow node provisioning still require reserve capacity.

**"Optimizing utilization near 100% is ideal."** Clusters need capacity for bursts, rollouts, drains, and node losses. Running continuously near max utilization undermines reliability and performance.

## 14. Self-Check

1. An API averages 300m CPU usage yet p99 latency spikes sharply during peak hours. What extra data should you collect before changing requests or limits?
2. Two node options offer identical total CPU: one uses many small nodes, the other uses fewer large nodes. What factors beyond node price must be compared?
3. Why does total free CPU across a cluster not guarantee a Pod requesting 4 CPU can be scheduled?
4. A workload requests 2 CPU yet typically uses 400m. How does this impact bin packing, HPA utilization, and cost allocation?
5. When is scaling up preferable to scaling out? Give one workload example.
6. Why does autoscaling not completely replace headroom during rapid load spikes?
7. Propose how to compare two configurations using cost per successful request while preserving SLOs and fault tolerance.

When you evaluate sizing through load, requests, limits, allocatable capacity, bin packing, autoscaling, and cost per unit of work, you can pick workload and node shapes suited to performance targets. Sound decisions not only curb wasted capacity, they also preserve headroom, resilience, and service quality under real-world operating conditions.
