# Impact of Autoscaling During Version Changes

In the **DEVOPS_DEPLOYMENT_FUNDAMENTALS** module, deploying a new version often takes place alongside serving live traffic and adjusting resources. When load changes, autoscaling systems can scale instances, Pods, workers, or nodes up or down. If autoscaling and rollouts are not coordinated, the platform can run short of capacity right when creating the new version, terminate instances before work completes, or oscillate replica counts and drag out the rollout.

Autoscaling and deployment rollouts solve two different goals. Autoscaling adjusts capacity to match demand or resource policies; rollouts replace the running version with a new version. Both controllers can simultaneously affect workload counts and placement, so a deployment plan must account for current load, reserve capacity, startup time, readiness, resource limits, and scale-down behavior.

This lesson explains the interaction between Horizontal Pod Autoscaler (HPA), Cluster Autoscaler, autoscaling VM groups, and rolling, canary, and blue-green strategies. Learners will understand how to set surge/unavailable bounds, prepare resource requests, preserve enough capacity during version transitions, and detect when autoscaling prevents a rollout from progressing.

After this lesson, learners will be able to:

- Distinguish workload autoscaling from infrastructure autoscaling and the role of each controller.
- Explain how HPA and rollouts jointly affect replica counts.
- Estimate capacity required during rolling, canary, or blue-green deployments.
- Design suitable resource requests/limits, min/max replicas, and scale-down policies.
- Identify issues caused by startup, readiness, metrics, quotas, scheduling, and node scale-up.
- Establish observability and coordination rules for stable rollouts under fluctuating load.

## 1. Autoscaling and rollouts have different objectives

**Autoscaling** adjusts the amount of running resources to handle load, latency, queue backlog, or operational policies. **Rollout** progressively replaces the old version with the new version according to a chosen strategy.

| Mechanism | Target adjusted | Goal | Example |
|---|---|---|---|
| Horizontal Pod Autoscaler (HPA) | Workload Pod count | Scale replicas up/down by metric | Scale checkout API from 4 to 8 Pods on high CPU |
| Other platform workload autoscalers | Instance or worker count | Meet load by metric or schedule | Scale workers based on queue backlog |
| Cluster Autoscaler | Node count in cluster | Provision nodes for unschedulable Pods or remove idle nodes | Add a node when new Pods stay Pending due to insufficient CPU |
| Cloud Auto Scaling Group | VM/instance count | Adjust infrastructure capacity | Expand VM group running Kubernetes workers |
| Vertical Pod Autoscaler (VPA) | Pod CPU/memory requests | Tune resources needed per Pod | Recommend raising memory request after observing usage |

These mechanisms do not replace one another. HPA can request more Pods without creating nodes; Cluster Autoscaler or cloud autoscaling must provision machines so new Pods can schedule. VPA can alter resource requests and in certain modes requires restarting Pods, so it must be coordinated separately with rollouts.

In Kubernetes, the Deployment controller manages ReplicaSet transitions while HPA adjusts desired replicas via the workload's scale interface. The two controllers operate independently yet jointly determine final state. When HPA alters desired replicas mid-rollout, the Deployment controller must continue apportioning replicas between old and new versions according to the update strategy.

## 2. Why does autoscaling alter rollouts?

A rollout normally assumes a target replica count and a reserve of capacity to create new Pods before removing old ones. Autoscaling causes that target replica count to shift while the rollout is underway.

For example, a Deployment has 6 replicas. The rolling update is configured to create up to 2 Pods above desired count and allow up to 1 Pod unavailable during replacement. During the update, load increases and HPA raises desired replicas to 10. The rollout controller must adapt to the new target; total Pods can climb substantially because it needs both to reach 10 replicas and potentially surge for safe replacement.

Conversely, if load drops and HPA lowers desired replicas from 6 to 3 before the rollout finishes, Pod counts can shrink while both versions coexist. This can reduce available Pods, alter actual traffic proportions, and prolong verification.

Key interactions to watch:

- Desired replica count changes mid-rollout.
- New-version Pods need time to pull images, start up, and pass readiness.
- HPA may evaluate metrics across a mixed Pod set containing both old and new versions.
- New Pods lacking metrics yet or not yet Ready can skew autoscaling calculations.
- Insufficient node capacity leaves new Pods `Pending` even after HPA requests more replicas.
- Scale-down can terminate Pods mid-request or mid-job if shutdown is poorly designed.
- Rolling, canary, and blue-green strategies consume capacity differently.

Therefore, rollouts must be tested both under normal load and in scenarios where autoscaling scales up or down mid-transition.

## 3. How does HPA behave during a rollout?

HPA observes one or more metrics and adjusts target replicas between `minReplicas` and `maxReplicas`. Metrics can be CPU, memory, custom metrics, or external metrics such as request rate and queue backlog.

For CPU utilization, percentage usage is typically calculated from container CPU usage relative to CPU requests. If requests are declared improperly, HPA may compute meaningless utilization or make decisions that do not reflect real capacity.

During a rollout, the Pod pool may include:

- Old Pods serving full traffic.
- New Pods starting up and not yet Ready.
- New Pods already Ready but not yet receiving much traffic.
- Old Pods draining and awaiting termination.
- Pods failing or missing metric collection.

HPA evaluates metrics across these Pods depending on metric provider mechanics and Pod status. Missing metrics or unstable readiness on new Pods can make scaling react unexpectedly. Never assume HPA looks only at the traffic-serving version or that every Pod carries equal load.

Principles to apply:

1. Declare realistic CPU/memory requests for workloads so utilization metrics are meaningful.
2. Set `minReplicas` high enough to guarantee minimum capacity during rollouts.
3. Set `maxReplicas` aligned with quotas, database connection limits, and infrastructure capacity.
4. Use stabilization windows or behavior policies to curb rapid scale oscillation.
5. Track metrics by version/revision to separate old and new version load.
6. Verify startup and readiness timings so new Pods are not counted as ready capacity too soon.
7. For canaries, measure metrics separately for the canary version or its backend pool.

HPA adjusts replica counts from metrics, but does not verify business correctness of the new version. Rollout controllers and release gates still require dedicated health checks, smoke tests, and proceed/halt criteria.

## 4. Surge capacity and unavailable bounds in rolling updates

Rolling updates create new Pods before removing old ones or interleave both within configured limits. Two common parameters in a Kubernetes Deployment are:

- **maxSurge:** maximum additional Pods allowed above desired replicas during a rollout.
- **maxUnavailable:** maximum Pods allowed to be unavailable relative to desired replicas during a rollout.

For example, a Deployment has 10 replicas, `maxSurge` of 2, and `maxUnavailable` of 1. During updates, the controller can create up to 2 Pods above the target and allow up to 1 Pod unavailable per rollout rules. These settings balance replacement speed, temporary capacity, and acceptable disruption.

| Configuration | Impact | When appropriate |
|---|---|---|
| High surge, low unavailable | Preserves more capacity but requires extra CPU/memory/nodes | Services requiring high availability with sufficient quota |
| Low surge, low unavailable | Slower rollout, less extra capacity needed | Resource-constrained clusters |
| Low surge, higher unavailable | Saves resources but can lower serving capacity | Services accepting reduced capacity during maintenance windows |
| Zero surge | Creates no Pods above desired replicas | Carefully evaluate risk of capacity shortage during replacement |

When HPA increases desired replicas mid-rollout, absolute Pod counts can exceed initial projections. Thus, capacity planning should account for the highest expected desired replicas during the rollout window, plus surge and overhead for other systems.

A simple estimate for peak Pods during a rollout:

\[
N_{peak} \approx N_{desired,max} + N_{surge}
\]

This estimates workload capacity during rollout, excluding failed Pods, DaemonSets, auxiliary systems, or node buffer needs. Also account for each Pod's CPU/memory requests and zone distribution constraints.

## 5. Cluster Autoscaler and node provisioning time

HPA can scale replicas faster than infrastructure can create new nodes. When the cluster runs out of CPU, memory, or other resources, new Pods enter `Pending`. Cluster Autoscaler can detect unschedulable Pods and request more nodes, but creating a VM, bootstrapping the node, pulling images, and starting the workload take time.

A typical sequence of events:

1. Load rises; HPA increases desired replicas.
2. Concurrent deployment rollout needs to create new-version Pods.
3. Scheduler finds no matching node, so Pods stay `Pending`.
4. Cluster Autoscaler requests node group expansion.
5. Cloud provider provisions VM; node joins cluster and becomes Ready.
6. Scheduler places Pods onto the new node.
7. Pods pull images, start up, and run readiness checks.
8. New Pods begin receiving traffic once endpoints are published.

Total time from step 1 to step 8 may exceed the expected rollout window. If a release gate waits on a short timeout, the rollout can be marked failed even while infrastructure is scaling properly. Conversely, waiting indefinitely can hang a release when quotas or cloud limits prevent node creation.

Mitigations:

- Maintain node headroom for critical rollouts.
- Configure node group limits and cloud quotas for expected surge.
- Monitor `Pending` Pods, unschedulable reasons, and node provisioning times.
- Pick instance types compatible with resource requests and topology.
- Use image caches or registries close to the cluster to shorten pull times.
- Set rollout timeouts based on actual startup and node provisioning times.
- Verify Cluster Autoscaler is not blocked by max node limits or scale-down policies.

Cluster Autoscaler typically does not create nodes based on forecasted demand; it reacts to scheduling state and configuration. If guaranteed capacity is needed ahead of a major release, proactively scale the node group or use platform capacity reservations.

## 6. Resource requests, limits, and schedulability

Autoscaling works well only when every workload declares appropriate resources. The scheduler uses requests to decide whether a Pod fits on a node; HPA may use requests as the denominator for CPU utilization. Limits enforce runtime consumption caps, but limits do not substitute for requests.

| Setting | Purpose | Risk if misconfigured |
|---|---|---|
| CPU request | CPU reserved for scheduling and potential utilization baseline | Too high causes `Pending`; too low creates artificially high utilization |
| Memory request | Memory reserved by the scheduler | Too high wastes capacity; too low risks contention and scheduling issues |
| CPU limit | Runtime CPU cap | Too low causes throttling and higher latency |
| Memory limit | Runtime memory cap | Too low risks container `OOMKilled` |
| Pod count | Desired replica count | Too low starves capacity; too high overloads dependencies |
| Topology constraints | Pod spread across zones/nodes | Overly strict constraints leave Pods unschedulable |

For example, if CPU requests are set too low, HPA may observe high utilization and scale out aggressively even when nodes still have plenty of real CPU. This spawns extra Pods, enlarges rollout surge, and adds pressure to databases. If requests are set too high, the scheduler may fail to find nodes for new Pods even while real CPU sits idle.

Validate requests/limits with production measurements or load tests, then verify in a staging environment with similar load.

## 7. Autoscaling and readiness during version transitions

New Pods should not be treated as serving capacity until they are truly ready. Startup probes, readiness probes, and liveness probes serve distinct roles:

- Startup probe gives the application time to boot without premature liveness kills.
- Readiness probe determines whether the Pod can receive traffic.
- Liveness probe detects hung processes and can trigger restarts.

If readiness is too shallow, Pods can enter Service endpoints before caches, connection pools, or dependencies are ready. If readiness is too strict and depends on a slow external service, many Pods can be pulled from traffic simultaneously.

During rollouts combined with autoscaling, track:

- Time from Pod creation to Ready.
- Count of new Pods in Starting, Pending, Ready, and NotReady states.
- Number of endpoints published to the Service.
- Actual requests reaching each revision.
- Error rate and latency of new Pods versus old Pods.
- Restarts and `OOMKilled` counts.
- CPU/memory usage once Pods begin taking traffic.

Passing readiness does not equal full capacity. A Pod can be Ready while its cache is still cold or connection pool is not yet warmed. Latency-sensitive workloads may need a warm-up step or pre-traffic check before entering the pool.

## 8. Scale-down during rollouts: risks and controls

Scale-down can occur because load drops, HPA lowers desired replicas, or Cluster Autoscaler removes idle nodes. If it happens mid-transition, shrinking capacity can disrupt the rollout and in-flight requests.

Common risks:

- HPA reduces replicas while new Pods are not yet Ready, dropping serving Pods below expectations.
- Cluster Autoscaler picks a node hosting draining or new Pods, causing evictions and rescheduling that slow the rollout.
- Pods terminate before completing in-flight requests or jobs.
- Workers scale down while holding messages or leases.
- PodDisruptionBudgets make node drains wait longer than expected.
- Abruptly closing connection pools fails requests or transactions.

Useful controls:

1. Use HPA `behavior` with a stabilization window to avoid rapid scale-down on brief metric dips.
2. Configure stepped scale-down policies to remove replicas gradually.
3. Use readiness and graceful shutdown to stop accepting new work, drain, and checkpoint before process exit.
4. Set `minReplicas` high enough for availability and rollouts.
5. Monitor evictions, drain duration, and Pod termination.
6. Prevent autoscalers from removing nodes running stateful workloads or critical Pods without a migration plan.
7. Verify PDBs and node drain disruption limits.

PDBs and Deployment rollouts govern two different disruption paths. PDBs protect against voluntary evictions initiated by tools such as node drain; Deployment rolling updates are governed by the Deployment's `maxUnavailable` and `maxSurge`. Do not rely on PDBs to replace rolling update policies.

## 9. HPA, VPA, and resource changes in the same release window

HPA adjusts Pod counts; VPA adjusts recommended or applied Pod requests/limits depending on mode. If both change simultaneously, scheduling and autoscaling can oscillate.

For example, VPA raises CPU requests after observing the workload. If HPA scales on CPU utilization, a larger request denominator lowers percentage utilization and can cause HPA to scale down replicas. Yet each Pod is now allocated more CPU, changing aggregate capacity in ways that are hard to predict without analyzing requests and replica counts together.

Guiding principles:

- Do not combine major VPA recommendation changes with a rollout without testing their interaction.
- Use VPA recommendation mode to collect suggestions before applying them.
- If VPA needs to restart Pods, coordinate with rollouts and disruption budgets.
- Avoid having HPA and VPA adjust the same resource in conflicting ways.
- Monitor both total CPU/memory requests and actual usage.
- Separate resource configuration changes from application code changes when attribution clarity is needed.

Not every platform uses Kubernetes-style HPA/VPA. The general principle still holds: know which controller alters workload count, which alters instance size, and how those changes affect scheduling, capacity, and availability.

## 10. Impact by rollout strategy

### 10.1. Rolling deployment

Rolling updates swap groups of old Pods for new Pods. Autoscaling shifts desired replicas while replacement is underway.

Prepare:

- `maxSurge` and `maxUnavailable` suited to available capacity.
- `minReplicas` sufficient to sustain minimum throughput.
- Node headroom or scale-up speed fast enough for surge.
- Measured readiness and startup times.
- Scale-down stabilization to prevent sudden capacity drops.
- Database connection budget covering coexisting old and new Pods.

### 10.2. Canary deployment

Canary directs a portion of traffic to the new version. If autoscaling runs on aggregate service metrics, canary load can be diluted or masked by the old version's load.

Prepare:

- Metrics segmented by version, revision, or backend pool.
- Canary `minReplicas` large enough to serve the test traffic share.
- Scale policies that do not scale the canary down to 0 while evaluation is active.
- Separate measurement of error rates, latency, and business metrics.
- Verification of actual traffic split, especially with sticky sessions or long-lived connections.
- Reserve capacity as canary weight ramps up to higher percentages.

If a canary takes 5% of traffic with only one Pod, a single local failure affects 100% of canary traffic. Choose minimum replicas based on criticality and fault tolerance, not purely on small traffic ratios.

### 10.3. Blue-green deployment

Blue-green maintains two environments or workload groups. During overlap, capacity can nearly double if green is provisioned at full scale while blue remains active.

Prepare:

- Budgets for compute, memory, IPs, load balancers, and database connections for both colors.
- Separate or coordinated autoscaling policies for blue and green.
- Per-color metrics to avoid mixing traffic and error signals.
- Rules keeping blue alive long enough for failback.
- Verification of green capacity prior to traffic cutover.
- A plan to scale down blue once the verification period closes.

Do not tear down blue immediately after shifting traffic to green if an observation window or failback path is required. Conversely, keeping both environments running too long drives up cost and consumes quotas.

| Strategy | Autoscaling capacity impact | Key controls |
|---|---|---|
| Rolling | Surge scales alongside desired replicas | Calculate peak Pods and node capacity |
| Canary | Canary load and metrics cover only a slice of traffic | Separate metrics, minimum replicas, and dedicated policy |
| Blue-green | Both versions may require full capacity together | Plan overlap and old-color scale-down timing |

## 11. Dependency limits when autoscaling increases replicas

Adding Pods does not guarantee the system can handle more requests. Each Pod can open additional connections to databases, brokers, caches, or external APIs. If a dependency has fixed limits, autoscaling can push the system into overload.

For example, a database allows at most 500 connections. Each Pod opens a pool of up to 40 connections. When HPA scales from 8 to 16 Pods, potential connections rise from 320 to 640, exceeding the database limit.

Check:

- Maximum aggregate connection pools at `maxReplicas`.
- External API rate limits and quotas.
- Message broker throughput and partition counts.
- Cache connections, memory, and eviction behavior.
- Database CPU, IOPS, lock contention, and query throughput.
- Network bandwidth, NAT ports, and load balancer capacity.
- Per-request or per-instance costs of dependent services.

Formula estimating maximum connections:

\[
C_{max} = N_{replicas,max} \times C_{pool,pod}
\]

This formula excludes connections from jobs, migrations, monitoring, and other services. Add headroom and verify via load testing.

Autoscaling requires an upper bound grounded in dependency capacity. Otherwise, HPA can amplify outages: rising load spawns more Pods, new Pods open more connections, the database slows down, retries increase, and load climbs further.

## 12. Kubernetes configuration example for a rollout with HPA

The example below illustrates a Deployment with rolling updates and an HPA. Values are starting points for discussion and must be tuned using load tests and cluster capacity.

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: checkout-api
spec:
  replicas: 4
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 2
      maxUnavailable: 1
  selector:
    matchLabels:
      app: checkout-api
  template:
    metadata:
      labels:
        app: checkout-api
    spec:
      containers:
        - name: api
          image: registry.example/checkout-api:3.8.0
          resources:
            requests:
              cpu: 500m
              memory: 512Mi
            limits:
              cpu: "1"
              memory: 1Gi
          startupProbe:
            httpGet:
              path: /startup
              port: 8080
            periodSeconds: 5
            failureThreshold: 30
          readinessProbe:
            httpGet:
              path: /ready
              port: 8080
            periodSeconds: 5
            failureThreshold: 3
      terminationGracePeriodSeconds: 45
---
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata:
  name: checkout-api
spec:
  scaleTargetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: checkout-api
  minReplicas: 4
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
    scaleUp:
      stabilizationWindowSeconds: 0
      policies:
        - type: Percent
          value: 100
          periodSeconds: 60
~~~

Key highlights:

- The Deployment sets `maxSurge` and `maxUnavailable` to pace Pod replacement.
- CPU requests are declared so the scheduler and HPA have a valid calculation baseline.
- HPA preserves at least 4 Pods and caps at 20 Pods.
- Scale-down uses a stabilization window to dampen reactions to temporary metric dips.
- Startup/readiness probes separate booting applications from traffic-ready instances.
- Total node capacity must accommodate up to 20 Pods plus surge and other workloads.

In Kubernetes, `terminationGracePeriodSeconds` belongs to the Pod spec, not the container spec. In production manifests, verify YAML schemas against your API version and configure graceful shutdown inside the application.

## 13. Pre-rollout capacity planning workflow

A practical workflow includes:

1. **Establish baseline:** current replicas, CPU/memory usage, request rate, latency, and dependency usage.
2. **Define autoscaling bounds:** min/max replicas, metrics, stabilization windows, and behavior.
3. **Estimate rollout peak:** maximum desired replicas in the deployment window plus surge.
4. **Calculate resource requests:** aggregate CPU/memory for workloads plus system overhead.
5. **Verify node capacity:** existing nodes, quotas, instance types, zones, and scale-up speed.
6. **Verify dependency budgets:** database connections, broker throughput, API quotas, and network.
7. **Select rollout strategy:** rolling, canary, or blue-green based on availability and capacity.
8. **Set release gates:** readiness criteria, per-version metrics, observation windows, and stop thresholds.
9. **Check scale-down:** graceful shutdown, draining, PDBs, leases, and checkpoints.
10. **Monitor and adjust:** track HPA decisions, Pending Pods, node scale events, rollout status, and SLIs.

A capacity plan table should capture both current figures and a reasonable worst-case scenario:

| Parameter | Example value | Must verify |
|---|---:|---|
| Current desired replicas | 8 | Count of Pods actually Ready |
| HPA `maxReplicas` | 20 | Whether quotas and dependencies tolerate it |
| `maxSurge` | 25% | Peak Pod count during rollout |
| CPU request per Pod | 500m | Validated by load testing |
| Memory request per Pod | 512Mi | Causes no Pending or OOM |
| Node headroom | 4 vCPU, 8 GiB | Can schedule surge Pods |
| Database pool per Pod | 15 | Total connections remain under limit |
| Node provisioning time | 3–5 minutes | Release timeout accounts for this duration |

Replace illustrative figures with measured service data. Never treat HPA `maxReplicas` as guaranteed achievable capacity if quotas or the cluster lack resources.

## 14. Conditions to halt a rollout when autoscaling behaves abnormally

A rollout should pause or halt when autoscaling creates uncontrollable conditions or degrades service reliability.

Signals to watch:

- Prolonged `Pending` Pods due to lack of CPU, memory, quotas, or matching nodes.
- HPA rapidly oscillating replicas up and down in short intervals.
- Ready Pods dropping below safe thresholds.
- Node scale-up failing or hitting max node limits.
- Database connections, queue lag, or API quotas breaching thresholds.
- New version showing markedly different CPU/memory usage from baseline.
- Canary error rate or latency worse than the old version.
- Scale-down evicting Pods with in-flight requests/jobs.
- Rollout making no progress despite desired replicas increasing.

A decision flow:

~~~mermaid
flowchart TD
    A["Start rollout"] --> B["Monitor rollout and autoscaling"]
    B --> C{"Sufficient capacity and new Pods Ready?"}
    C -->|Yes| D["Inspect per-version metrics"]
    D --> E{"SLIs and dependencies within thresholds?"}
    E -->|Yes| F["Continue rollout"]
    E -->|No| G["Stop increasing traffic and investigate"]
    C -->|No| H["Check HPA, Pending Pods, nodes, and quotas"]
    H --> I{"Can capacity be added safely?"}
    I -->|Yes| J["Scale nodes or adjust rollout"]
    J --> B
    I -->|No| K["Pause rollout or lower surge"]
    K --> L["Keep stable version and re-evaluate"]
    G --> L
~~~

Do not blindly raise `maxReplicas` to solve every issue. If dependencies are already overloaded, adding Pods can worsen the outage. If node quotas are exhausted, HPA raising desired replicas only produces more `Pending` Pods. Base actions on the concrete root cause.

## 15. Observing autoscaling and rollouts on a unified timeline

To investigate effectively, correlate autoscaling events with release events. If dashboards only show current replica count, teams struggle to tell whether a change came from HPA, the Deployment controller, or Cluster Autoscaler.

Capture these signals:

| Group | Signals | Question answered |
|---|---|---|
| HPA | Desired/current replicas, metric values, scaling events | Why did HPA scale Pods up or down? |
| Deployment | Desired replicas, updated/available replicas, rollout revision | How far has the rollout progressed? |
| Pod | Pending, Starting, Ready, NotReady, Restarts, `OOMKilled` | Are new Pods actually becoming usable capacity? |
| Cluster | Node count, allocatable CPU/memory, unschedulable Pods | Are there enough nodes to place Pods? |
| Cloud | VM provisioning time, quotas, capacity errors | Is infrastructure scaling fast enough? |
| Traffic | Request rate, error rate, latency by version | How is the new version handling traffic? |
| Dependency | DB connections, queue lag, API quotas, cache saturation | Is autoscaling overloading dependencies? |
| Shutdown | Drain duration, termination timeouts, in-flight work | Is scale-down dropping work? |

Events need timestamps and release IDs or revisions to align on one timeline. This helps determine whether errors began after the new image started, after HPA added replicas, after node scale-up, or after scale-down terminated instances.

## 16. Common pitfalls

| Pitfall | Consequence | Fix |
|---|---|---|
| Sizing capacity only from initial desired replicas | Insufficient room for HPA scale-up and surge | Calculate peak replicas across the rollout window |
| Assuming HPA automatically provisions nodes | Pods stay `Pending` when cluster runs out of capacity | Pair HPA with Cluster Autoscaler and cloud quotas |
| Setting CPU requests too low | HPA scales aggressively or metrics skew | Tune requests via load testing |
| Setting `minReplicas` too low | Minimum capacity inadequate during rollouts | Pick min based on availability and warm capacity |
| Scaling down too fast | Pods removed while serving or rollout unstable | Use stabilization windows and graceful shutdown |
| Using aggregate metrics for canary | Canary errors blend into old version metrics | Segment metrics by revision/backend |
| Raising `maxReplicas` when database is overloaded | Adds connections and worsens dependency degradation | Cap scaling by dependency budgets |
| Ignoring node provisioning time | Rollouts time out even when HPA acts properly | Measure provisioning time and keep node headroom |
| Substituting PDB for `maxUnavailable` | Misunderstands PDB protection scope | Configure rollout strategy separately |
| Running VPA alongside major rollouts | Shifting requests cause scheduling/scale oscillation | Separate phases or rehearse interactions |
| Scaling down blue too early | Loses fast failback path | Retain old environment through verification window |
| Not tracking scaling events | Hard to identify which controller caused changes | Correlate HPA, Deployment, node, and release events |

## 17. Pre-rollout checklist with autoscaling

### Workload and metrics

- [ ] CPU/memory requests reflect actual demand.
- [ ] HPA `minReplicas` and `maxReplicas` are defined.
- [ ] Metrics fit the workload and can be observed per version.
- [ ] Scale-up/scale-down behavior includes stabilization and proper limits.
- [ ] Startup and readiness probes accurately reflect traffic readiness.

### Capacity and infrastructure

- [ ] Peak replicas calculated including max desired and rollout surge.
- [ ] Node headroom or scale-up speed meets peak capacity.
- [ ] Cloud quotas and node group max bounds do not block scale-up.
- [ ] Instance types and topology match resource requests.
- [ ] Node provisioning lead time is built into rollout timeouts.

### Dependencies and data

- [ ] Database connection budget covers `maxReplicas` plus overlapping versions.
- [ ] Brokers, caches, and external APIs have adequate quotas/throughput.
- [ ] Queue backlog and retries do not spike abnormally during rollouts.
- [ ] Workers support checkpoints, ACK/requeue, and graceful shutdown.
- [ ] Safeguards prevent scale-out from amplifying dependency overload.

### Rollout and recovery

- [ ] `maxSurge`/`maxUnavailable` align with availability and capacity.
- [ ] Canaries have separate metrics and minimum replicas.
- [ ] Blue-green has capacity for both versions during overlap.
- [ ] PDB is configured for node drains; rollout strategy is configured separately.
- [ ] Pause/stop conditions exist for `Pending` Pods or dependency overload.
- [ ] Rollback plan and post-recovery traffic verification exist.

### Observability

- [ ] Dashboards show HPA decisions, Pod status, and node scaling events.
- [ ] Metrics are segmented by release/revision.
- [ ] Alerts trigger when HPA hits `maxReplicas` or node groups hit limits.
- [ ] Termination, drain duration, and forced kills are tracked.
- [ ] Release IDs correlate with autoscaling events on one timeline.

## 18. Conclusion

Autoscaling helps workloads adapt to load, while rollouts replace running versions. When both occur together, desired replicas, surge capacity, node provisioning, readiness, and scale-down interact with one another. A safe rollout calculates peak capacity, declares realistic requests, coordinates HPA with Cluster Autoscaler, dampens scaling oscillations, and protects in-flight work during Pod termination.

Critically, evaluate capacity across the entire chain from Pods to nodes and dependencies. Adding replicas only helps when the cluster can schedule them and databases, brokers, caches, and dependent services can absorb the load. When metrics are split by version, release events correlate with scaling events, and clear pause conditions exist, teams can ship updates during fluctuating load while keeping reliability and cost under control.
