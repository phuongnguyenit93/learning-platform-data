# Determining Required Replica Counts Based on Load and Availability Targets

In the DEVOPS_ORCHESTRATION_FUNDAMENTALS module, a workload's replica count must meet two goals at once: handle expected load and sustain service when part of the infrastructure fails. Picking three replicas simply because it is a common habit does not guarantee sufficient capacity; sizing replicas from current average CPU can also leave a service under-provisioned when traffic spikes or a node goes down.

To determine an appropriate replica count, you need peak load, the safe throughput of a single Pod, the number of failures to tolerate, how replicas are spread across nodes/zones, and the service's availability target. Only then should you translate those findings into replica counts, minReplicas, topology spread, resource requests, PDBs, and rollout policies.

## 1. Availability Is Measured at the Service Level

Availability describes the proportion of time or requests for which a service responds according to defined criteria. A Pod in the Running state is not enough to prove a service is available. Pods must be Ready, have valid endpoints, receive traffic via a Service/Gateway, and process requests within agreed latency and error-rate thresholds.

An SLI can measure the proportion of valid requests that succeed:

\[
\text{Availability} =
\frac{\text{Successful valid requests}}
{\text{Total valid requests}}
\times 100\%
\]

Some systems measure availability by uptime, downtime minutes, or completed transactions. Agree on the definition before choosing a replica count. For example, if an API returns HTTP 200 without durably persisting the transaction, counting only 2xx status codes overstates actual user-experienced availability.

| Target | Meaning |
|---|---|
| 99% | Allows roughly 1% error time or failed requests under the chosen measurement |
| 99.9% | Allows roughly 0.1% errors |
| 99.95% | Allows roughly 0.05% errors |
| 99.99% | Allows roughly 0.01% errors |

When measured by time over a 30-day month, the theoretical downtime budget is:

| Availability SLO | Maximum downtime in 30 days |
|---:|---:|
| 99% | 7 hours 12 minutes |
| 99.9% | 43 minutes 12 seconds |
| 99.95% | 21 minutes 36 seconds |
| 99.99% | 4 minutes 19 seconds |

This is a mathematical budget over a 30-day window; real SLO calculations may be request-based, exclude planned maintenance, or follow specific contractual rules. Replicas are a mechanism supporting availability, not the SLO itself.

## 2. Start from Load and Safe Per-Pod Capacity

Do not size replicas solely by user count or average CPU. Determine the peak load to handle and measure the throughput a single Pod can sustain while still meeting latency and error-rate targets.

Key inputs:

- **Peak load**: requests/second, messages/second, concurrent jobs, connections, or data volume to process.
- **Safe capacity per Pod**: throughput sustained under production-like conditions while meeting SLOs.
- **Target utilization**: the share of capacity intended for normal operation so headroom remains for bursts and variance.
- **Load behavior**: short bursts, steady ramps, hourly cycles, scheduled jobs, or queue-depth driven spikes.
- **Resources and dependencies**: CPU, memory, connection pools, databases, brokers, networking, and external service limits.

Let:

- \(L_{\text{peak}}\): peak load to handle.
- \(C_{\text{safe}}\): safe capacity of one Pod under the selected resource configuration.
- \(N_{\text{load}}\): minimum number of Pods needed to serve load when all are healthy.

Basic formula:

\[
N_{\text{load}} =
\left\lceil \frac{L_{\text{peak}}}{C_{\text{safe}}} \right\rceil
\]

\(C_{\text{safe}}\) should come from benchmarks or load tests at acceptable latency and error-rate bounds, not maximum throughput right before overload. If a safety margin is already baked into \(C_{\text{safe}}\), do not multiply by the same reserve factor a second time.

## 3. Example: Calculating Replicas from Load

Suppose an API must handle 1,200 requests/second during peak hours. Load testing shows one Pod can sustain 200 requests/second within target latency, using production-like CPU/memory and connection pool settings.

\[
N_{\text{load}} = \left\lceil \frac{1200}{200} \right\rceil = 6
\]

Thus, at least six healthy Pods are required to serve peak load under normal conditions. If only six replicas are deployed, losing one Pod leaves five Pods, yielding only about 1,000 requests/second per benchmark. The service may stay up, yet lack capacity for 1,200 requests/second.

To tolerate one Pod failure while still handling peak load, at least:

\[
N_{\text{total}} = N_{\text{load}} + F_{\text{pod}}
\]

With \(F_{\text{pod}}=1\), seven replicas are required. When one Pod fails, the remaining six Pods can still serve peak load. This formula assumes Pods have equal capacity and fail independently; if a single node runs multiple Pods, size for the number of Pods lost simultaneously when that node fails.

## 4. Sizing Redundancy for Node and Zone Failures

A single Pod failure and a node failure have different blast radii. If a node runs two replicas, losing that node removes both Pods at once. To keep six serving Pods after losing that node, you need enough spare Pods to cover the replicas lost on a single node, plus available capacity on other nodes to run workloads.

Across multiple zones, you can size by the fraction of capacity lost. If three zones are roughly balanced and the goal is to survive losing one zone, roughly 2/3 of total replicas remain:

\[
N_{\text{total}} \ge
\left\lceil \frac{N_{\text{required after failure}}}
{1 - Z_{\text{failed fraction}}} \right\rceil
\]

For example, if six healthy Pods are needed after losing one of three zones:

\[
N_{\text{total}} \ge \left\lceil \frac{6}{2/3} \right\rceil = 9
\]

Nine replicas can be placed three Pods per zone; when one zone fails, six Pods in the surviving two zones still meet the target count. If you also want to tolerate one additional Pod failure in the two surviving zones on top of losing a zone, seven Pods must survive:

\[
N_{\text{total}} \ge \left\lceil \frac{7}{2/3} \right\rceil = 11
\]

This calculation is a simplified capacity model. You must still check whole-replica placement, node capacity, quota limits, storage topology, and whether surviving zones actually receive traffic. When zones have unequal capacity, use each zone's real capacity instead of assuming an even split.

## 5. Replica Count Alone Does Not Create Redundancy

Running multiple Pods on the same node does not protect against node failure. Running multiple nodes in the same zone does not protect against zone loss. Replicas must be spread across failure domains matching your fault-tolerance goals.

Common failure domains:

- **Container/process:** failure within a single container or process.
- **Pod:** Pod sandbox failure, misconfiguration, image issue, or Pod deletion.
- **Node:** loss of a VM, physical host, kubelet, or node networking.
- **Rack/host group:** power, switch, or shared infrastructure failure.
- **Zone:** outage of a cloud provider availability zone.
- **Region:** broad outage affecting multiple zones.
- **Shared dependency:** shared database, DNS, identity provider, broker, or gateway.

If the goal is node failure tolerance, spread Pods by hostname. If the goal is zone failure tolerance, spread by zone and ensure backends, storage, and networking can also operate in surviving zones.

## 6. Distributing Pods with Topology Spread Constraints

Kubernetes supports topologySpreadConstraints to distribute Pods across topology domains. The following example requests three API replicas balanced across zones:

~~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: catalog-api
spec:
  replicas: 3
  selector:
    matchLabels:
      app: catalog-api
  template:
    metadata:
      labels:
        app: catalog-api
    spec:
      topologySpreadConstraints:
        - maxSkew: 1
          topologyKey: topology.kubernetes.io/zone
          whenUnsatisfiable: DoNotSchedule
          labelSelector:
            matchLabels:
              app: catalog-api
      containers:
        - name: api
          image: ghcr.io/example/catalog-api:2.0.0
          ports:
            - name: http
              containerPort: 8080
          resources:
            requests:
              cpu: 500m
              memory: 512Mi
~~~~

maxSkew of 1 bounds the Pod count skew across topology domains per the spread rules. DoNotSchedule leaves new Pods Pending if the constraint cannot be satisfied. This enforces strict distribution; if the cluster must keep scheduling when a zone is missing, consider ScheduleAnyway and accept greater skew.

You can add another constraint on kubernetes.io/hostname to spread Pods within each zone. However, verify node topology labels, available node counts, minDomains if used, and behavior when a zone disappears. Constraints do not create new nodes or capacity.

Pod anti-affinity can also prevent replicas from sharing a node. Anti-affinity with requiredDuringSchedulingIgnoredDuringExecution strictly enforces placement but can leave Pods Pending if too few nodes exist. Topology spread is often easier to balance across multiple domains.

## 7. Resource Requests Govern Retained Capacity

The scheduler uses requests to evaluate whether a Pod fits on a node. If per-Pod requests are set too low relative to real usage, the scheduler may pack too many Pods onto one node, causing CPU/memory contention under load. If requests are too high, Pods can stay Pending even when real node utilization is low.

For reliable sizing:

- Benchmark using CPU/memory requests and limits matching production settings.
- Measure throughput alongside p95/p99 latency, not just CPU utilization.
- Monitor CPU throttling, memory working set, GC, and connection counts.
- Include sidecars, init containers, and Pod overhead.
- Check node allocatable capacity after subtracting system reservations and DaemonSets.
- Keep headroom for rollouts, autoscaling, and node maintenance.

CPU limits set too low can trigger throttling and reduce per-Pod capacity. Memory limits set too low can cause OOMKilled events and shrink the number of Ready replicas. Increasing replicas without addressing database connection limits or broker throughput simply shifts the bottleneck from the application to its dependencies.

## 8. Probabilistic Availability and the Independence Assumption

If each replica has availability probability \(p\) and failures are independent, the probability that at least one replica is healthy in a group of \(n\) is:

\[
P(\text{at least one healthy replica}) = 1 - (1-p)^n
\]

For example, if one replica has 99% availability and three replicas fail independently, the modeled probability of at least one healthy replica is:

\[
1 - (1-0.99)^3 = 99.9999\%
\]

This figure is a mathematical illustration, not a real availability guarantee. It assumes independent failures and that any single surviving replica can serve full load. If one remaining Pod lacks capacity, the service still degrades despite having a healthy Pod.

If at least \(k\) of \(n\) replicas must be healthy for sufficient capacity, the probability under the independence model is:

\[
P(\text{sufficient capacity}) =
\sum_{i=k}^{n} {n \choose i}p^i(1-p)^{n-i}
\]

In practice, failures are often correlated: the same buggy image, the same misconfigured Secret, the same unreachable database, the same failing zone, or the same rollout introducing a regression. Therefore, adding replicas in the same failure domain does not improve availability as the independence model predicts.

## 9. SLOs, Error Budgets, and Recovery Objectives

SLOs turn the wish for an "always available service" into measurable targets. When choosing replica counts, clarify:

- Is availability measured by successful requests or uptime?
- Is the measurement window 7 days, 30 days, or quarterly?
- Is announced maintenance excluded?
- Are client-induced errors counted?
- Does a slow request exceeding the latency objective count as a failure?
- Must the target hold during Pod, node, or full-zone loss?

An error budget is the allowable amount of failure within the SLO window. When much of the error budget has been consumed, organizations may prioritize reliability work and slow down risky changes. Replica counts should be reviewed alongside error-budget burn rate rather than a single CPU snapshot.

RTO (Recovery Time Objective) is the target time to restore service after disruption. RPO (Recovery Point Objective) is the maximum acceptable data loss. Stateless replicas help restore serving capacity; database replicas require replication, commit policies, and backups to meet RPO. Adding API Pods does not by itself reduce database RPO.

## 10. Sizing Replicas for a Complete API Example

Suppose the requirements are:

| Input | Value |
|---|---:|
| Peak load | 1,200 requests/second |
| Safe throughput per Pod | 200 requests/second |
| Pods needed in normal operation | 6 |
| Pod failure tolerance target | 1 Pod |
| Zone failure tolerance target | 1 of 3 zones |
| Pods needed after one Pod failure | 7 |
| Pods to survive zone loss while keeping 7 Pods | 11 |

To tolerate only one Pod failure, seven replicas are the starting point. If the service must survive losing one of three zones while retaining seven serving Pods, roughly 11 replicas distributed evenly across the three zones are needed. Final numbers should be verified with load testing after simulating zone loss, because networking, databases, and caches can also be affected.

Do not configure 11 replicas and assume the SLO is automatically met. Verify that each surviving zone has enough nodes and quota to run the Pods, the load balancer routes to the remaining two zones, the database allows enough connections, and essential dependencies do not reside solely in the lost zone.

## 11. HPA Adjusts Replicas to Load

Horizontal Pod Autoscaler (HPA) adjusts workload replica counts based on metrics. For CPU utilization, HPA compares average CPU usage against CPU requests. Without appropriate CPU requests declared, utilization metrics may not be computed for that container.

HPA example:

~~~~yaml
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata:
  name: catalog-api
spec:
  scaleTargetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: catalog-api
  minReplicas: 7
  maxReplicas: 20
  metrics:
    - type: Resource
      resource:
        name: cpu
        target:
          type: Utilization
          averageUtilization: 65
  behavior:
    scaleDown:
      stabilizationWindowSeconds: 300
      policies:
        - type: Percent
          value: 25
          periodSeconds: 60
~~~~

minReplicas of 7 preserves baseline capacity to survive one Pod failure in the six-Pod load example. HPA can scale up when CPU utilization rises, up to 20 replicas. Actual configuration must verify node provisioning capability, quotas, database connection limits, and metric collection.

HPA is a metric-reactive mechanism, not instant reserve capacity. When load spikes suddenly, time is spent collecting metrics, computing scaling decisions, creating Pods, scheduling them, pulling images, and passing startup/readiness checks. If bursts arrive faster than scale-up latency, maintain headroom or use predictive/queue-based scaling signals.

## 12. Choosing Suitable Autoscaling Metrics

CPU utilization fits CPU-bound workloads, but does not always reflect demand. An API waiting on a database or network call may show low CPU even as request queues grow. Workers may need to scale by unacknowledged message count or oldest message age.

Usable metrics include:

- CPU utilization relative to requests.
- Memory utilization, if the workload has a stable relationship between memory and load; use caution because memory rarely drops immediately when load decreases.
- Request rate or concurrency from the monitoring system.
- Queue depth, pending message count, or consumer lag.
- Pending job count and job wait time.
- Business metrics such as active sessions or running tasks.

Custom or external metrics require appropriate adapters and collection pipelines. Metrics must have clear definitions, units, latency, and missing-data behavior. If a metric disappears, HPA may fail to compute desired replicas as expected.

## 13. HPA minReplicas Must Reflect the Availability Baseline

If HPA sets minReplicas to 2 while the design requires seven Pods for fault tolerance and peak load, HPA may scale down below reserve capacity during off-peak hours. When load jumps back or a Pod fails, the system takes time to scale up and can breach its SLO.

minReplicas should reflect baseline load and failure-tolerance goals rather than simply being set to one or two to save resources. Scheduled scaling or appropriate metrics can be used if hourly load is predictable, while keeping enough capacity for unexpected bursts within committed bounds.

HPA only controls replica count. It does not ensure replicas are spread across zones; topology spread and the scheduler decide placement. Also verify that maxReplicas does not exceed namespace quotas, node capacity, Pod IP limits, or dependency limits.

## 14. Cluster Autoscaler and Time to Provision New Capacity

Cluster Autoscaler or platform node autoscaling can add nodes when Pods are Pending due to resource shortages and a matching node group exists. However, new nodes take time to provision, bootstrap, register with the cluster, and become ready for Pods.

Do not treat node autoscaling as capacity immediately available at the moment of failure. If the SLO requires sustaining traffic immediately when a node is lost, you must maintain headroom on surviving nodes or pre-provisioned reserve capacity. Autoscalers help with recovery and sustained load growth, but come with latency and quota/zone constraints.

When Pods are Pending, check the reason:

- Insufficient CPU/memory: current nodes lack available requests.
- Untolerated taint or affinity mismatch: nodes do not satisfy constraints.
- Volume topology conflict: the volume is only available in a specific zone or node.
- Max node group or cloud quota: the autoscaler cannot add nodes.
- Pod IP/ENI limit: the node cannot allocate more network addresses.

## 15. Rolling Updates Also Require Temporary Capacity

During a rolling update, a Deployment may create new Pods before terminating old ones. maxSurge allows Pod count to temporarily exceed desired replicas; maxUnavailable bounds how many Pods may be unavailable during the update.

~~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: catalog-api
spec:
  replicas: 7
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  selector:
    matchLabels:
      app: catalog-api
  template:
    metadata:
      labels:
        app: catalog-api
    spec:
      containers:
        - name: api
          image: ghcr.io/example/catalog-api:2.1.0
          readinessProbe:
            httpGet:
              path: /health/ready
              port: 8080
~~~~

With seven replicas, maxSurge of 1 can require capacity for eight Pods during a phase of the rollout. If the cluster only has capacity for seven, the new Pod may remain Pending and slow down the rollout. maxUnavailable of 0 requires keeping the full count of available Pods throughout the rollout, which depends on accurate readiness probes and adequate headroom.

Deployment rolling updates are governed by the Deployment's strategy. PDBs primarily protect voluntary disruptions through the Eviction API, such as kubectl drain; do not rely on PDBs to substitute for maxUnavailable/maxSurge when designing rollouts.

## 16. PDBs and Node Maintenance

A PodDisruptionBudget limits how many available Pods may be disrupted by supported eviction operations. Example:

~~~~yaml
apiVersion: policy/v1
kind: PodDisruptionBudget
metadata:
  name: catalog-api
spec:
  minAvailable: 6
  selector:
    matchLabels:
      app: catalog-api
~~~~

With seven replicas and minAvailable set to 6, the PDB allows at most one Pod to undergo voluntary disruption at a time if other conditions are met. PDBs do not prevent node crashes, liveness restarts, node-pressure evictions, or all direct Pod deletions. If the workload is already down to six Ready Pods due to an outage, node drains may be blocked to protect availability.

PDBs must be balanced with maintainability. If minAvailable is too high and the cluster lacks capacity, nodes may fail to drain within desired windows. If it is too low, a maintenance pass can remove too many replicas at once.

## 17. Replicas Differ for Stateless and Stateful Applications

For stateless APIs, adding replicas usually increases processing capacity as long as dependencies and networking keep up. Each Pod can serve new requests via the Service; when one Pod fails, the remaining Pods continue serving.

For stateful applications, replica counts often tie directly to replication factor, quorum, and database membership. You cannot scale replicas simply by bumping spec.replicas if the database requires dedicated member addition, data synchronization, and safe membership changes.

| Aspect | Stateless workload | Stateful workload |
|---|---|---|
| Purpose of replicas | Increase throughput and redundancy | Replicate data, tolerate faults, and/or shard data |
| Horizontal scaling | Usually possible to add Pods with load | Depends on protocol and membership workflow |
| Data | Typically in shared services or external stores | May have dedicated PVCs and logs per member |
| Readiness | Ready to accept new requests | May require log replay, sync, or quorum participation |
| Losing one replica | Usually reduces capacity | Can reduce quorum or data redundancy level |

With majority quorum, voting member counts typically use odd numbers \(N=2f+1\) to tolerate up to \(f\) member failures. A three-member group requires two votes and tolerates one failure; a five-member group requires three votes and tolerates two failures. This is a quorum calculation, not a capacity formula for stateless APIs.

A database may need three voters even when a single leader handles writes; growing to five voters increases fault tolerance but also adds replication cost and latency. Follow database or operator documentation when changing membership.

## 18. Shared Dependencies Can Become Single Points of Failure

Multiple application replicas do not help if all depend on a single database, a single broker, a failing DNS resolver, or a single gateway. During sizing, map the dependency graph and evaluate the failure domain of each component.

For example, consider three API Pods across three zones relying on one database primary in Zone A. If Zone A fails, all three APIs may lose write capability even though two zones retain healthy Pods. Evaluate database replication/failover, storage, connection routing, and quorum to secure the entire serving chain.

Questions to ask:

- Do load balancers/Gateways run multi-zone with proper health checks?
- Do DNS/CoreDNS have enough replicas and appropriate placement?
- Does the database have primary/replica setup or managed failover?
- Do brokers have enough partitions/replicas and ISR/quorum matching targets?
- Are secret providers, identity providers, and certificate authorities highly available?
- Do NetworkPolicies, firewalls, and inter-zone routes allow traffic when one zone fails?

End-to-end availability is bounded by the weakest essential dependency if that dependency lacks proper redundancy or failover.

## 19. Readiness and Live Endpoints

Pod count is not the same as serving Pod count. A replica only contributes capacity when:

- Containers have started and readiness probes succeed.
- The Pod is selected as an endpoint by the Service/Gateway.
- Network paths and policies allow traffic.
- The application still has connection pool capacity and healthy dependencies.
- The Pod is not draining or terminating.

When calculating capacity, count Ready/serving replicas rather than desired replicas. After a rollout, new Pods may be Running before becoming Ready. After a node failure, volume attachment or application recovery can delay when a new Pod begins serving.

## 20. Estimating Recovery Time

Recovery time when losing a Pod or node consists of multiple segments:

\[
T_{\text{recover}} =
T_{\text{detect}} +
T_{\text{controller}} +
T_{\text{schedule}} +
T_{\text{start}} +
T_{\text{ready}}
\]

Where:

- \(T_{\text{detect}}\): time to detect that a container or node is no longer active.
- \(T_{\text{controller}}\): time for the controller to create or release a replacement Pod.
- \(T_{\text{schedule}}\): time for the scheduler to select a node and bind the Pod.
- \(T_{\text{start}}\): time to pull the image, mount volumes, and start the process.
- \(T_{\text{ready}}\): time for the application to recover state, connect to dependencies, and pass readiness.

If enough healthy replicas remain to handle load throughout the entire recovery window, users may experience no downtime despite temporarily reduced redundancy. If remaining capacity falls below load, latency will rise or errors will return while waiting for recovery.

To meet RTO, measure each component through Pod, node, and zone failure tests. Do not use container restart time as a proxy for node failure recovery time; node failures also involve taints/tolerations, eviction, scheduling, and volume detach/attach.

## 21. Validating Capacity with Load Tests and Failure Tests

A sizing workflow should include:

1. Define SLIs/SLOs, measurement windows, and peak load.
2. Load test a single Pod using production-like resource requests/limits and dependencies.
3. Find safe throughput at acceptable latency and error-rate thresholds.
4. Calculate the Pods needed for normal peak load.
5. Add capacity to tolerate target Pod, node, and zone failures.
6. Verify topology spread and node capacity in every failure domain.
7. Check rollout surge, PDBs, and maintenance capacity.
8. Test scale-up delay and Cluster Autoscaler behavior.
9. Simulate Pod, node, or zone loss in a controlled environment.
10. Verify request success, latency, queue depth, and dependencies after the failure.

Do not test only single-Pod kills. Test correlated failures such as losing an entire node, losing an entire zone, rolling out a broken image, or an unresponsive shared dependency.

## 22. Commands for Checking Replicas, Capacity, and Placement

~~~~bash
# Desired/current/ready replicas
kubectl get deployment catalog-api

# View Pods, IPs, and node placement
kubectl get pods -l app=catalog-api -o wide

# Check HPA and current metrics
kubectl get hpa catalog-api
kubectl describe hpa catalog-api

# Check node allocatable resources and requests
kubectl describe nodes

# View live usage if Metrics Server is running
kubectl top nodes
kubectl top pods -l app=catalog-api

# Check PDB
kubectl get pdb catalog-api
kubectl describe pdb catalog-api

# View Service endpoints and readiness
kubectl get endpointslice \
  -l kubernetes.io/service-name=catalog-api -o yaml

# View scheduling and eviction events
kubectl get events -A --sort-by=.lastTimestamp
~~~~

To check zone spread, inspect the topology.kubernetes.io/zone label on nodes and match it against Pod node placement. kubectl top shows current usage, yet does not replace load testing, historical metrics, throttling checks, or latency measurements under load.

## 23. Common Mistakes When Selecting Replica Counts

| Mistake | Consequence | Remedy |
|---|---|---|
| Using default or arbitrary familiar numbers | Unknown whether capacity is sufficient | Calculate from peak load and safe per-Pod throughput |
| Relying only on average CPU | Misses bursts, latency, and other bottlenecks | Measure request rate, p95/p99, queues, and dependencies |
| Adding replicas on the same node/zone | Cannot survive shared failure-domain outages | Use topology spread/anti-affinity and multi-zone capacity |
| Setting HPA minReplicas too low | Delayed scale-up breaches SLO | Set baseline for capacity and fault tolerance |
| Treating Cluster Autoscaler as instant capacity | Pods stay Pending while new nodes bootstrap | Maintain headroom or pre-provisioned reserve nodes |
| Checking only desired replicas | Unready Pods get counted as capacity | Track Ready/serving endpoints |
| Scaling stateful replicas arbitrarily | Membership/quorum or data safety may break | Follow database/operator procedures |
| Ignoring shared dependencies | Many healthy Pods yet service still fails | Design end-to-end redundancy |
| Neglecting maxSurge during rollouts | New Pods stay Pending or rollouts stall | Reserve temporary capacity for updates |
| Treating PDB as protection against all failures | Misunderstanding disruption scope | Combine PDBs, rollout strategy, and failure testing |

## 24. Replica Sizing Checklist

- Have peak load and burst patterns been identified?
- Has safe per-Pod throughput been measured under production resource settings?
- Were latency and error-rate targets used to define \(C_{\text{safe}}\)?
- Has the minimum Pod count for load been calculated?
- How many simultaneous Pod, node, and zone failures must be tolerated?
- Are replicas spread across independent failure domains?
- Do surviving nodes have enough CPU, memory, Pod IPs, and quota after a failure?
- Are storage topology and attach/failover capabilities suitable?
- Do HPA min/max, metrics, and scale-up delay meet objectives?
- Do rolling updates have enough capacity for maxSurge?
- Do PDBs protect maintenance without overly blocking operations?
- Do shared dependencies have redundancy and failover?
- Have load tests and failure tests confirmed SLOs after Pod/node/zone loss?

## 25. Key Takeaways

- Replica sizing should start from peak load and safe per-Pod throughput, not just a default number.
- \(N_{\text{load}}=\lceil L_{\text{peak}}/C_{\text{safe}}\rceil\) gives the minimum healthy Pods required to handle load under stated assumptions.
- To tolerate failures, add or distribute capacity for the Pods/nodes/zones that may be lost; replicas in the same failure domain do not provide independent redundancy.
- Availability must be measured at the service level via successful requests or uptime; Pod Running does not equate to meeting SLOs.
- Topology spread and anti-affinity distribute Pods, yet do not create nodes or capacity.
- HPA adjusts replicas based on metrics; minReplicas must preserve baseline availability, and autoscaling has latency.
- Cluster Autoscaler adds nodes when possible, yet does not replace immediate headroom.
- Rolling updates must account for maxSurge; PDBs protect certain voluntary evictions via the Eviction API.
- Stateless replicas generally scale throughput; stateful replicas also face replication, quorum, and membership constraints.
- Shared dependencies, storage, networking, and gateways must be factored into end-to-end availability.
- Test Pod, node, and zone losses to verify capacity, RTO, and SLOs rather than relying solely on formulas.

By sizing replicas from load, fault tolerance, and availability targets, operators can preserve sufficient capacity when part of the cluster fails, plan autoscaling and maintenance safely, and avoid wasting resources on unjustified replica counts.
