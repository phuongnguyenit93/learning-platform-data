# Verifying Horizontal Scaling, Vertical Scaling, and Provisioning Latency

A service can handle normal traffic smoothly yet degrade during campaigns, user surges, or when a deployment zone fails. When that happens, teams typically add resources or replicas to restore capacity. However, scaling up or scaling out only works when the bottleneck actually resides in the scaled component, the workload can utilize the added resources, and the platform provisions fast enough.

In the **DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS** module, operational readiness evaluation covers ownership, SLIs/SLOs, system capacity, alerting, runbooks, and incident response. Verifying horizontal scaling, vertical scaling, and provisioning latency reveals whether the service can add capacity as expected, how long new resources take to serve traffic, and what happens when scaling is slow or fails.

This guide covers building representative workloads, distinguishing scale-up from scale-out, measuring scaling efficiency, verifying autoscaling, decomposing provisioning latency, locating bottlenecks, and preparing evidence for the Operational Readiness Review (ORR). Thresholds and numbers in examples illustrate methodology only; real targets must come from service SLIs/SLOs, load data, and limits.

## 1. Capacity Scaling Is a Hypothesis to Verify

Scaling means changing resources or workload distribution to meet demand. Adding CPU, memory, or replicas does not automatically raise throughput proportionally. Outcomes depend on parallelizability, application state, shared resources, dependencies, and the time the platform needs to bring new capacity into service.

Examples:

- Adding CPU to an API will not improve latency if requests wait on database locks.
- Adding pods can exhaust database connections because each pod opens its own pool.
- Adding workers will not drain queues if every worker hits a vendor quota cap.
- An autoscaler decides to add replicas after load rises, yet image pulls and startup take several minutes; SLOs can breach during that gap.
- Resizing a VM may speed up processing, yet resizing requires a restart or node replacement, causing disruption without spare capacity.

Therefore, a scaling plan must state its hypothesis explicitly: which component is currently constrained, which resource change will improve which metric, under what load conditions, and what side effects hit other components.

## 2. Distinguishing Vertical Scaling and Horizontal Scaling

### Vertical Scaling (Scale Up)

Scale-up boosts a single instance or node's capacity by adding CPU, memory, IOPS, storage, or network throughput—for example, moving a database from 4 vCPU/16 GB RAM to 8 vCPU/32 GB RAM.

Common advantages:

- Leverages existing application design with minimal changes to load distribution logic.
- Useful for hard-to-shard or centralized-state workloads.
- Can ease contention when bottlenecks sit in single-node CPU or memory.
- Simplifies operations in certain stateful systems.

Limits and risks:

- Instances hit hardware ceilings and step-function cost increases.
- A single large node remains a single point of failure.
- Resizing may require restarts, failovers, or maintenance windows.
- Does not resolve bottlenecks in external dependencies or quotas.
- Larger resources may sit idle if the app cannot exploit extra CPU or memory.

### Horizontal Scaling (Scale Out)

Scale-out increases instance or worker counts to share load—for instance, growing an API from 4 to 12 replicas behind a load balancer, or adding queue consumers.

Common advantages:

- Raises throughput by handling more requests in parallel.
- Distributes workloads across multiple zones to shrink local failure blast radius.
- Enables elastic scale-up and scale-down with traffic.
- Supports rolling updates while keeping serving capacity online.

Limits and risks:

- Applications must be shardable; local state/sessions complicate scaling.
- Shared dependencies like databases, caches, queues, or providers can bottleneck.
- Aggregate connections, threads, requests, and retries grow with replica count.
- Coordination, discovery, load balancing, and consistency become more complex.
- Can hit diminishing returns or even falling throughput as contention climbs.

### Quick Comparison

| Criterion | Scale Up | Scale Out |
|---|---|---|
| Primary change | Increase resources on one instance | Increase instance/worker count |
| Best suited for | Hard-to-distribute workloads, local CPU/memory limits | Stateless or partitionable workloads |
| Limits | Instance ceiling, cost, resize downtime | Shared dependencies, coordination, quotas |
| Fault tolerance | Does not add independent failure domains | Can spread across instances/zones |
| Provisioning time | May require resize/restart/failover | Needs scheduling, provisioning, startup, readiness |
| Measuring impact | Throughput/latency on larger shape | Throughput/latency across replica counts |
| Main risk | Large instance remains a single point of failure | Load amplification and distributed complexity |

Both approaches can be combined. A service may run moderate instance sizes and scale out with load, while its database uses scale-up paired with read replicas or partitioning. Base the choice on bottlenecks, availability targets, and cost.

## 3. Building Workloads and Baselines Before Testing

Scaling effectiveness cannot be judged without knowing what load the system serves. A test firing tiny identical requests does not represent production behavior.

### Defining the Workload Profile

Record at minimum:

- Normal, peak, burst request rates, and growth rate.
- Read/write ratio and distribution across endpoints or use cases.
- Request/response payload sizes and data volume processed.
- Concurrent users or sessions.
- Query complexity and dependency call counts per request.
- Cache hit/miss ratios, hot keys, and data access patterns.
- Message rates, message sizes, processing times, and queue backlogs.
- Retries, timeouts, batches, and concurrency.
- Load distribution across tenants, regions, or customer tiers where relevant.

Use synthetic data handled per security policy. Never place sensitive production data in test environments without proper authorization and safeguards.

### Establishing the Baseline

Before altering resources, measure the current configuration:

- Throughput: requests, transactions, or messages completed successfully per second.
- Latency: p50, p95, p99, and end-to-end journey duration.
- Error rate: technical and business errors, separated by type.
- Saturation: CPU, memory, disk I/O, network, connection pools, threads, and queues.
- Dependency health: latency, errors, quotas, and connections to databases/providers.
- Cost: cost per unit of work or across the measurement window.
- SLIs/SLOs: service target compliance under load.

Baselines must include app version, resource config, machine type, replica count, test dataset, topology, region, and measurement time. If conditions differ between runs, note them explicitly to avoid false conclusions.

### Choosing the Unit of Work

Measurement units must reflect user outcomes or business work. HTTP requests/second might look high while many requests return errors or leave transactions incomplete. For an order service, measure accepted requests, confirmed orders, and end-to-end completion time.

## 4. Designing Scale-Up Tests

Scale-up tests must prove larger instances increase capacity while meeting SLOs without introducing unexpected operational risks.

### Test Procedure

1. Pick a component with evidence that CPU, memory, IOPS, or instance caps are the bottleneck.
2. Hold workload, software version, topology, and dependencies constant.
3. Record baseline configuration and pre-test metrics.
4. Step up one resource tier at a time—e.g., CPU or memory.
5. Re-run the exact workload long enough to smooth short-term noise.
6. Compare throughput, latency, error rates, saturation, and cost.
7. Test behavior during instance resize, restart, or failover.
8. Identify diminishing returns and the maximum verified configuration limit.

Avoid changing CPU, memory, replicas, and caches in a single run and guessing causality. Changing one primary variable clarifies cause and effect.

### What to Measure

| Metric | Question |
|---|---|
| Throughput | Does the larger shape complete more successful work? |
| p95/p99 latency | Does tail latency improve for slow requests? |
| CPU utilization/throttling | Does saturation or CPU throttling drop? |
| Memory/GC | Do memory pressure, allocation pauses, or OOM risk drop? |
| Disk/network | Did the bottleneck shift to I/O or network? |
| Dependencies | Did larger resources drive more connections or load onto dependencies? |
| Cost per unit | How did cost per successful transaction change? |
| Recovery behavior | Do restarts/resizes cause downtime or prolong recovery? |

### When Scale-Up Fails to Help

If CPU scales up while throughput stays flat, inspect thread contention, locks, I/O wait, or dependencies. If extra memory fails to cut latency, the workload may not be memory-bound or GC policies need tuning. If larger instances raise cost steeply without improving SLOs, consider scaling out, optimizing code, or changing architecture.

## 5. Designing Scale-Out Tests

Scale-out tests must prove capacity grows predictably with replica count while shared dependencies withstand the load.

### Test Procedure

1. Confirm the workload distributes across instances and state is managed safely.
2. Record the baseline at initial replica count.
3. Step replicas upward—e.g., 2, 4, 8, and 12.
4. Keep workload and other conditions steady.
5. Measure successful throughput, latency, error rates, saturation, and dependency load.
6. Verify balanced load distribution and that new instances take traffic only after passing readiness.
7. Test scale-down, draining, and in-flight request/message handling.
8. Test removing an instance or availability zone.
9. Find the replica count where throughput plateaus or SLOs begin degrading.

### Scaling Efficiency

For a fixed workload, compare speedup:

**Speedup(N) = Throughput(N) / Throughput(1)**

Where N is instance count. If scaling from 1 to 4 instances only doubles throughput, scaling is sub-linear. That is not always a bug; shared dependencies, coordination, and serial sections cap speedup.

Relative scaling efficiency can be expressed as:

**Efficiency(N) = Speedup(N) / N**

These ratios hold only when workload, success criteria, and test conditions match. Never use raw throughput if error rates or latency have already breached thresholds.

### Checking Shared Dependencies

As replicas scale out, watch:

- Aggregate database connections and connection pool wait.
- Query rates, locks, transaction latency, and replica lag.
- Cache throughput, hot keys, and evictions.
- Queue partitions, consumer lag, and broker throughput.
- Vendor quotas and concurrent requests.
- NAT/SNAT, network bandwidth, and connection tracking.
- Log/metric ingestion and cardinality.

Application-tier scale-out can overload lower tiers. Enforce aggregate caps rather than per-instance caps alone.

### State and Consistency

Scale-out works best when workloads are stateless or state lives in shared stores. If sessions, files, or transaction state reside in local memory, evaluate session affinity, external session stores, replication, or partitioning.

Session affinity cuts code changes yet creates uneven load distribution and drops sessions when instances terminate. External state stores add a new dependency that must enter capacity, availability, and failure analyses.

## 6. Verifying Autoscaling

Autoscaling adjusts resources automatically from metrics or schedules. A policy works only when it tracks the workload accurately, adds capacity before SLOs breach, and scales down without dropping work or thrashing.

### Autoscaling Signals

- CPU or memory utilization.
- Request rate or concurrent requests.
- Queue depth, consumer lag, or oldest message age.
- Busy worker counts or processing duration.
- Custom metrics reflecting business work.
- Load forecasts, events, or peak-hour schedules.

CPU is not right for every workload. A worker bottlenecked by I/O or external quotas can show low CPU. Queue consumers often need to scale on lag or message age rather than CPU.

### Parameters to Document

| Parameter | Meaning |
|---|---|
| Minimum capacity | Minimum instances/resources kept running continuously |
| Maximum capacity | Approved scaling ceiling |
| Target metric | Metric and target value the autoscaler maintains |
| Evaluation window | Time window over which metrics are evaluated |
| Scale-out step | Amount or percentage added per scale-out action |
| Scale-in step | Amount or percentage removed per scale-in action |
| Cooldown/stabilization | Guard window preventing rapid back-to-back changes |
| Provisioning timeout | Max time waiting for new resources to become ready |
| Quota/limit | Platform caps that can block scaling |
| Fallback | Behavior when the autoscaler or metrics become unavailable |

### Scenarios to Test

- Gradual load increase.
- Sudden short spike.
- Sustained high load.
- Load drop and scale-in.
- Delayed or missing metrics.
- Autoscaler blocked from creating instances due to quotas.
- Slow instance startup or readiness failures.
- Zone outage shifting load onto remaining zones.
- Scale-out overlapping with a deployment.

Track scale event counts, actual instances launched, decision latency, provisioning time, time to readiness, time to receive traffic, and SLI/SLO impact.

### Avoiding Scaling Oscillation (Thrashing)

If metrics oscillate around thresholds, autoscalers may add and remove instances repeatedly. Tune evaluation windows, cooldowns, stabilization windows, hysteresis, and minimum scale floors. Scale-in should be more conservative than scale-out whenever terminating instances risks disrupting active requests, sessions, or messages.

## 7. Measuring Provisioning Latency from Request to Serving Traffic

Provisioning latency is the time from when additional capacity is requested or triggered until the resource is actively serving production work. Distinguish it from autoscaler decision time or when a cloud API reports resource creation succeeded.

### Decomposing the Stages

A container workload scale-out may traverse:

1. **Detection delay:** metrics collection and evaluation window lag.
2. **Decision delay:** autoscaler computes and emits the scale request.
3. **Scheduling delay:** scheduler locates a node, IP, quota, and matching resources.
4. **Infrastructure provisioning:** creating VMs/nodes, volumes, networks, or runtimes if needed.
5. **Image/artifact pull:** downloading container images, packages, or artifacts.
6. **Container/process startup:** initializing runtime, loading configs, and fetching secrets.
7. **Dependency initialization:** opening connections, warming caches, loading models, or connecting to brokers.
8. **Readiness delay:** passing health/readiness checks.
9. **Traffic admission:** load balancers, service discovery, or service mesh routing live traffic.

Total provisioning latency from load detection to serving traffic spans the relevant stages. Some stages overlap in parallel, so measure actual end-to-end timelines rather than naively summing isolated numbers.

~~~mermaid
flowchart LR
    A[Load increase detected] --> B[Autoscaler decides]
    B --> C[Scheduler assigns placement]
    C --> D[Create node or resource]
    D --> E[Pull image and config]
    E --> F[Process starts]
    F --> G[Initialize dependencies]
    G --> H[Readiness passes]
    H --> I[Serve traffic]
~~~

### Defining Start and End Milestones

For consistent measurement, specify:

- Start: metric crosses threshold, scaling event is emitted, or autoscaler requests resource creation.
- End: instance exists, process starts, readiness passes, or first target request succeeds.

For operational readiness, the useful end milestone is when the instance is admitted to receive traffic and successfully processes target work. Measuring only until a VM or pod exists understates the delay users actually endure.

### Measuring Percentiles Instead of Averages Alone

Provisioning latency varies widely with control-plane load, image caches, quotas, node capacity, registries, and dependencies. Record p50, p95, and p99 across multiple runs, environments, and change types.

For example, p50 of 45 seconds paired with p95 of 4 minutes means most provisions are fast, yet a meaningful fraction take much longer. If SLOs cannot survive that tail delay, keep warm capacity or shed load while waiting.

## 8. Factors That Slow Provisioning

### Infrastructure and Control Plane

- Lack of node capacity or unavailable instance types.
- Exhausted VM, IP, volume, load balancer, or cloud API quotas.
- Overloaded schedulers or overly tight placement constraints.
- Needing new nodes rather than fitting onto existing nodes.
- Slow network policies, routing updates, or volume attachments.
- Regional/zonal incidents or vendor control-plane throttling.

### Images and Artifacts

- Large images or uncached layers.
- Slow, rate-limited, or unreachable registries.
- Image scanning or signature verification extending startup.
- Installing packages or downloading models/data during startup.

Latency can be reduced via smaller images, layer caching, pre-pulling, nearby registries, and pre-staged artifacts before rollouts. Verify all optimizations for security and version consistency.

### Applications and Dependencies

- Running migrations or loading huge datasets at startup.
- Waiting on dependencies with overly long timeouts.
- Slow secret managers, identity providers, or KMS responses.
- Prolonged cache warm-ups or model loading.
- Connection pools opening too many concurrent connections at once.
- Overly strict readiness checks or checking non-essential secondary services.

Never loosen readiness checks merely to shave provisioning time. An instance must truly be capable of serving the requests load balancers send it.

### Orchestration Design

- Autoscalers reading high-latency metrics.
- Overly long evaluation windows.
- Cooldowns blocking needed scale-out despite climbing load.
- Minimum capacity set too low so every burst waits on provisioning.
- Maximum capacity or quotas insufficient for failure scenarios.
- Placement constraints or anti-affinity rules starving scheduler options.

## 9. Forecasting Demand and Selecting Warm Capacity

When provisioning latency exceeds how long the system can weather a load jump, keep ready capacity or scale proactively ahead of demand.

### Options

- **Minimum replicas:** maintain enough running instances to handle baseline load and fast starts.
- **Warm pools:** pre-provisioned VMs/nodes awaiting workloads.
- **Pre-scaling:** add resources ahead of planned campaigns or events.
- **Scheduled scaling:** adjust capacity on recurring schedules.
- **Queue buffering:** accept work and drain gradually when business rules permit.
- **Rate limiting/load shedding:** cap inbound load to shield core flows while capacity scales.
- **Graceful degradation:** disable or defer secondary features to keep critical journeys running.

Warm capacity raises cost while shrinking wait times. Base minimums on load ramp speed, provisioning latency, backlog tolerance, and SLO targets.

### Estimating Warm Capacity

Suppose load can climb by 400 requests/second while p95 provisioning latency is 120 seconds. Without buffering, existing headroom must absorb that surge over those 120 seconds. A rough backlog or reserve estimate is:

**Work to absorb during provisioning ≈ load increase rate × provisioning latency**

Here: 400 requests/s × 120 s = 48,000 requests must be handled by existing headroom, queues, or load shedding until new instances become ready. This is a rough estimate; requests vary in cost and queues may not fit synchronous operations.

## 10. Testing Degradation and Failure Capacity

Systems must preserve critical capabilities when partial capacity is lost. Scaling cleanly under healthy conditions does not prove fault tolerance.

Scenarios to examine:

- Losing an instance during peak load.
- Losing a node or availability zone.
- Slow database or degraded to a single replica.
- Degraded queue broker or slow consumers.
- External provider rate-limiting or timing out.
- Autoscaler unavailable.
- Quotas blocking additional provisioning.
- Image registry or secret manager unreachable.
- Scale-out overlapping with a rolling deployment.

For each scenario, capture remaining load, SLIs/SLOs, detection time, recovery time, backlog, potential data loss, and test abort conditions.

Never inject faults or drop production resources without authorization, scope, live monitoring, and recovery plans. Use staging, isolated test environments, or strictly scoped per-component drills.

## 11. Troubleshooting Common Scaling Issues

| Symptom | Possible Cause | Where to Check |
|---|---|---|
| Scale-out adds replicas but throughput stays flat | Shared dependencies, locks, local state, or unbalanced load | Traces, database saturation, connection pools, request distribution |
| Throughput rises but p99 worsens | Queuing, contention, GC, slow dependencies | Span-level latency, thread/connection waits, saturation |
| Scale-up yields no gain | Bottleneck is outside instance CPU/memory | I/O wait, locks, query plans, network, provider latency |
| Autoscaler reacts too slowly | Metric lag, long evaluation windows, or cooldowns | Metric, decision, and scale-event timelines |
| Instance created yet receives no traffic | Slow image pull, startup, secrets, dependencies, or readiness | Provision-to-readiness timeline |
| Scale-out fails | Quotas, missing nodes, IPs, volumes, or placement constraints | Scheduler events, cloud quotas, capacity inventory |
| Scale-in causes errors | Incomplete draining, killed workers, or local sessions | Termination events, in-flight requests/messages |
| Adding replicas breaks the database | Total connections or query rate exceeds capacity | Per-replica pools, connection counts, locks, IOPS |
| Warm pool still starts slowly | Image/config/dependency init unready | Startup traces and readiness stages |

Never tweak multiple parameters simultaneously before isolating causes. Change one factor, re-measure, and update capacity records so local tuning does not add system-wide risk.

## 12. Recording Experiment Results and Capacity Decisions

An experiment supports ORR decisions when others can reproduce it or clearly understand the conditions behind its numbers.

### Information to Store

- Experiment objective and hypothesis.
- Service, component, environment, region, and version.
- Workload profile, dataset, and run duration.
- Baseline and scale-up/scale-out configurations.
- Instance/node counts, resource requests/limits, and autoscaling policies.
- Throughput, latency percentiles, error rates, and saturation.
- Dependency load, quotas, and bottlenecks.
- Stage-by-stage provisioning latency and percentiles.
- Cost or cost per successful unit.
- Failure scenarios, outcomes, and recovery times.
- Operator, reviewer, test date, and dashboard/report links.
- Unverified limits and owners.

### Capacity Experiment Record Template

~~~yaml
service: "<service-name>"
environment: "staging"
experiment:
  name: "<scale-up-or-scale-out-test>"
  hypothesis: "<expected-impact>"
  workload_reference: "<workload-profile>"
  release: "<application-version>"
baseline:
  replicas: "<count>"
  instance_shape: "<cpu-memory>"
  throughput: "<measured-value>"
  p95_latency: "<measured-value>"
  error_rate: "<measured-value>"
result:
  replicas: "<count>"
  instance_shape: "<cpu-memory>"
  throughput: "<measured-value>"
  p95_latency: "<measured-value>"
  error_rate: "<measured-value>"
provisioning:
  start_event: "<defined-start>"
  ready_event: "<defined-end>"
  p50: "<duration>"
  p95: "<duration>"
constraints:
  bottleneck: "<verified-or-unknown>"
  quota_reference: "<approved-reference>"
evidence:
  dashboard: "<reference>"
  report: "<reference>"
  verified_by: "<owner-or-reviewer>"
  verified_at: "<YYYY-MM-DD>"
~~~

Never enter hypothetical figures as measured results. Clearly label estimates as estimates and specify how they will be verified.

## 13. Using Results in the Operational Readiness Review

The ORR checks whether verified capacity covers forecast loads and failure scenarios.

### Scale-Up / Scale-Out Questions

- Were bottlenecks pinpointed via metrics or traces?
- Does the test workload represent real user behavior and datasets?
- Did scale-up improve throughput/latency per SLOs?
- Did scale-out add capacity without overloading shared dependencies?
- Are state/sessions and consistency compatible with multiple replicas?
- Are instance, replica, quota, and cost limits approved?

### Autoscaling and Provisioning Latency Questions

- Do autoscaling signals correlate with load and SLOs?
- Was timing measured from load detection until instances serve traffic?
- Are p95/p99 provisioning latencies and stage breakdowns captured?
- Does warm capacity cover provisioning wait times?
- Could quotas, node capacity, registries, or dependencies block scaling?
- Does scale-in drain in-flight requests/messages safely?
- How does the system behave if the autoscaler or metrics backend fails?

### Fault Tolerance Questions

- Does sufficient capacity remain after losing an instance or zone?
- Can backlogs drain once dependencies recover?
- Do runbooks cover quota exhaustion, scaling failures, and degraded modes?
- Are alerts configured for capacity headroom, provisioning latency, and scaling failures?
- Can on-call responders execute and verify scaling actions?

If capacity holds only under ideal conditions or provisioning latency exceeds SLO tolerance, the ORR must log the risk and require warm capacity, pre-scaling, buffering, or load limits before go-live.

## 14. Example: Scaling Out an API During a Traffic Surge

Suppose an order service normally handles 300 requests/second with 4 API replicas. A campaign is forecast to lift traffic to 1,200 requests/second. Load tests show one replica handles ~100 requests/second within SLO. Simple arithmetic suggests 12 replicas for 1,200 requests/second, excluding headroom and failure scenarios.

The team tests:

1. 4 replicas at 300 requests/second to confirm baseline.
2. 8 replicas at 800 requests/second, measuring database connections, p95/p99, and error rates.
3. 12 replicas at 1,200 requests/second.
4. 15 replicas to find diminishing returns.
5. Removing one replica and simulating a zone loss under controlled conditions.
6. Measuring time from autoscaling trigger until new replicas serve traffic.

Hypothetical results show 12 replicas serve 1,200 requests/second while database connections approach limits; 15 replicas yield no throughput gain because the database becomes the bottleneck. Provisioning p95 takes 150 seconds, while campaign traffic can surge in 30 seconds. The team decides to keep warm capacity ahead of campaigns, cap aggregate connections, tune autoscaling on request rate, and prepare rate limits to shield the database.

These figures illustrate the analytical method. In practice, measure on your service's actual version, topology, data, and dependencies. The ORR must review reports, dashboards, quotas, owners, and runbooks before approving capacity.

## 15. Pre-Handover Checklist

Before declaring a scaling strategy operationally ready:

- [ ] Representative workload profiles and baselines are documented.
- [ ] Bottlenecks are identified using metrics/traces.
- [ ] Scale-up is tested across shapes with cost evaluation.
- [ ] Scale-out is tested across multiple replica tiers.
- [ ] Shared dependencies, connection pools, quotas, and state are verified under scale.
- [ ] Autoscaling defines metrics, thresholds, min/max, cooldowns, and failure behavior.
- [ ] Provisioning latency is measured from trigger to serving traffic.
- [ ] Provisioning stages are decomposed with p50/p95/p99 captured.
- [ ] Warm capacity/headroom aligns with load ramp speed and provisioning time.
- [ ] Scale-in, draining, and in-flight work handling are tested.
- [ ] Instance/zone loss or relevant dependency degradation scenarios are tested.
- [ ] Dashboards and alerts cover saturation, capacity headroom, and scaling failures.
- [ ] Runbooks guide handling quotas, slow provisioning, and degraded modes.
- [ ] Reports include versions, configs, workloads, verifiers, and evidence links.

## Conclusion

Scale-up adds resources to one instance; scale-out adds instances to share load. Both deliver value only when they improve throughput or latency per quality goals without pushing bottlenecks onto other dependencies. Autoscaling also depends on detection, decision, infrastructure provisioning, startup, and readiness times before traffic arrives.

By testing with representative workloads, measuring scaling efficiency, decomposing provisioning latency, evaluating headroom, and rehearsing failure scenarios, teams can size warm capacity, safety limits, and fallback actions when scaling cannot keep up. This evidence equips the Operational Readiness Review to confirm the service has sufficient capacity and resilience before entering production.
