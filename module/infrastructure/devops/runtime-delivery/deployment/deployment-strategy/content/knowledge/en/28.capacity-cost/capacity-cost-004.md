# Calculating the Cost of Maintaining a Blue-Green Environment and Rollback Reserve Window

> **Lesson Scope:** Capacity and Cost in module **DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY**. This lesson guides estimating the incremental cost of maintaining Blue and Green environments concurrently, choosing the standby capacity level for the old environment, and determining the rollback window duration. The focus is linking cost to RTO/RPO, required availability, shared data, scale-up capability, and conditions for retiring the old environment on Kubernetes or cloud platforms.

## 1. Why Does Blue-Green Increase Cost?

Blue-Green keeps two environments capable of running the application in parallel:

- **Blue:** the version serving before the release.
- **Green:** the new version deployed, verified, and then receiving traffic after cutover.

Before shifting traffic, Blue continues serving production while Green must be allocated resources for startup, warm-up, and testing. After cutover, Green becomes the primary environment. Blue is typically retained for a period of time so traffic can be switched back if defects are discovered.

The overlap period and the old environment retention period generate incremental costs:

- Compute for VMs, Pods, container instances, or function capacity.
- Memory, CPU, disks, snapshots, and image storage.
- Load balancers, gateways, service meshes, and routing.
- Database connections, read replicas, caches, and queues.
- Network transfer, replication, and cross-zone/cross-region traffic.
- Logs, metrics, traces, alerting, and retention.
- Per-instance/core/host or per-environment licenses.
- Operational effort, rollback rehearsals, and data verification.

~~~text
Before cutover                   After cutover
---------------                  -------------------------
Blue: 100% traffic               Green: 100% traffic
Green: warm/test, 0%             Blue: standby/rollback
       |                                  |
       +---- dual capacity ----+          +-- reserve capacity
                               |             for rollback window
                               v
                         Traffic cutover
                               |
                         Observe release
                               |
                   +-----------+-----------+
                   |                       |
                 Stable                  Regression
                   |                       |
                   v                       v
             Retire Blue             Route back to Blue
~~~

Blue-Green cost does not necessarily double the entire system cost for the whole month. The increase depends on how long the two environments run concurrently, the capacity kept for rollback, how stateful dependencies are shared, and the provider's billing model.

## 2. Distinguishing Baseline Cost from Incremental Cost

When budgeting, clarify whether you are calculating total operating cost or the incremental cost caused by Blue-Green.

- **Baseline:** the cost of a single environment serving production.
- **Overlap cost:** the incremental cost of creating and running Green while Blue is still serving.
- **Rollback reserve cost:** the cost of retaining Blue after Green has taken traffic.
- **Shared dependency delta:** increases from extra load, replication, connections, or reserve capacity on shared systems.
- **Retirement cost:** costs for draining, snapshotting, retaining artifacts/logs, and cleanup after the rollback window ends.

For example, after cutover Green is the primary production environment. Green's compute is the normal operating cost of the new release. Retaining Blue's compute is the incremental reserve cost. Before cutover, Green is the second environment, so Green's compute is the incremental overlap cost over the Blue-only baseline.

### 2.1. Do Not Mechanically Double Every Component

You may need two application pools while still sharing:

- Database clusters.
- Object storage buckets.
- Message brokers.
- DNS zones.
- Monitoring backends.
- Artifact registries.

Shared components do not necessarily need to be doubled. However, they may need extra capacity, connection limits, replication, or isolation to absorb load from two versions.

Conversely, if Blue and Green use separate databases/caches/queues, costs can increase substantially and must include data synchronization and operational overhead.

### 2.2. Classify Before Calculating

| Component | Common Billing Basis |
| --- | --- |
| Application compute | Instances/Pods/CPU/memory × duration |
| Disk/storage | GB-month, snapshots, IOPS, or provisioned volumes |
| Load Balancer/gateway | Active hours, rules, requests, or capacity units |
| Database | Instance size, replicas, storage, IOPS, connection headroom |
| Cache | Nodes/instances, memory size, replication |
| Queue/event | Throughput, storage, partitions, or requests |
| Network | GB transferred, cross-zone/cross-region, NAT/egress |
| Observability | Ingested logs, metrics, traces, and retention |
| License | Per host, core, instance, request, or environment |
| Operations | Engineer hours, change windows, testing, and rehearsals |

Billing units must match the provider's actual contract and pricing model. Some services bill per second/minute, others per hour or provisioned capacity; minimum charges, reservation discounts, or separate quotas may apply.

## 3. General Cost Model

Define the variables:

- \(T_o\): overlap duration, when Blue and Green are both provisioned before/after cutover.
- \(T_r\): duration for keeping the rollback reserve after cutover.
- \(C_g\): hourly cost of running Green at required capacity during overlap.
- \(C_b(q)\): hourly cost of keeping Blue at reserve level \(q\).
- \(C_{route}\): incremental routing/LB/gateway cost.
- \(C_{state}\): incremental cost for databases, caches, queues, or replication.
- \(C_{network}\): incremental network/data transfer cost.
- \(C_{obs}\): incremental telemetry cost.
- \(C_{storage}\): cost of images, disks, snapshots, and artifact retention.
- \(C_{license}\): incremental licensing cost.
- \(C_{ops}\): allocated labor/maintenance cost.

The incremental cost compared to running a single production environment can be estimated as:

\[
\Delta C_{BG} =
C_g T_o +
C_b(q) T_r +
C_{route} +
C_{state} +
C_{network} +
C_{obs} +
C_{storage} +
C_{license} +
C_{ops}
\]

In this formula, \(C_g\) and \(C_b(q)\) are hourly rates; the remaining terms are total incremental costs over the release period being evaluated. If you want to express every component as a rate, multiply each rate by the exact duration in which it is incurred and sum them. If a component occurs only during overlap, do not multiply it by the rollback window. If a database replica is kept for an entire month, calculate it over that replica's actual duration. When a rollback actually happens, add the costs of scale-up, warm-up, routing, and the time both pools coexist during failback.

### 3.1. Compute Formula by Instance

For an environment with \(n\) instances, each at hourly rate \(r\) running for \(h\) hours:

\[
C_{compute} = n \times r \times h
\]

If instance sizes or counts change over time, split into intervals:

\[
C_{compute} = \sum_{i=1}^{k} n_i \times r_i \times h_i
\]

On Kubernetes, allocated requests/capacity can serve as the basis for internal cost allocation; the actual cloud bill also depends on node utilization, node pools, autoscaling, reservations, and idle capacity. Do not use average CPU utilization as the sole proxy for cost if the cluster still has to hold node capacity.

In a shared cluster, adding Pods to nodes with spare capacity may not immediately raise the cloud bill. Nevertheless, the workload occupies capacity that other services could use and may trigger an earlier node pool scale-out. Separate the provider bill, cost allocated to the service, and opportunity cost of held capacity.

### 3.2. Actual Cost vs. Allocated Cost

- **Provider bill:** the amount charged by the provider for resources and usage.
- **Allocated cost:** internal cost attributed to a service/environment.
- **Opportunity cost:** capacity held for rollback and therefore unavailable to other workloads.
- **Engineering cost:** time spent preparing, operating, and rehearsing.

Do not double-count the same node cost in both direct compute and allocated cluster overhead. Document the allocation method clearly.

## 4. Determining the Capacity to Keep for the Rollback Environment

Do not pick a reserve ratio solely to shrink the bill. Blue's capacity must be enough to meet the RTO and serve the required load if failback is necessary.

There are three common levels:

| Blue Retention Level | State | Expected Recovery Time | Cost |
| --- | --- | --- | --- |
| **Hot standby** | Blue keeps near/full capacity; app and dependencies are warm | Fastest; mainly route switching and verification | High |
| **Warm standby** | Keeps a subset of replicas/instances with image/config ready, able to scale up | Requires time for scale-up, warm-up, and health checks | Medium |
| **Cold standby** | Keeps only artifacts, configs, and required data/backups; compute stopped or near zero | Slower; requires provisioning/starting/warming/validating | Lower |

### 4.1. Hot Standby

Choose when:

- RTO is very short.
- The application carries heavy load or peaks that cannot wait for scale-up.
- Scaling from zero or launching new VMs takes many minutes.
- Quota/capacity limits might cause scale-up to fail.
- Blue needs to maintain connections, caches, or sessions to resume serving immediately.

Hot standby can cost nearly as much as a full environment throughout the rollback window. This is the cost of buying fast recovery time.

### 4.2. Warm Standby

Keep a minimum fraction of capacity—for example, 20–40% depending on the workload—while ensuring it can scale up to target capacity within the RTO.

Before selecting it, measure:

- Actual scale-up duration.
- Quotas and capacity per zone/region.
- Image pull, startup, and warm-up duration.
- Time to initialize connection pools/caches.
- Ability to scale database/cache/queue capacity.
- LB health check and routing propagation time.

A 25% ratio does not automatically mean recovering 25% of traffic. Check request mix, concurrency, and per-instance processing capability.

You can estimate the number of instances to keep from peak demand:

\[
N_{reserve} \geq
\left\lceil
\frac{D_{rollback} \times H}{C_{instance}}
\right\rceil
\]

Where \(D_{rollback}\) is the expected demand Blue must absorb on failback, \(C_{instance}\) is the measured sustainable capacity of one instance under a representative request mix, and \(H\) is a headroom factor. Then validate with load tests and rehearsals; do not use advertised throughput or average CPU as safe capacity.

### 4.3. Cold Standby

Suitable only when RTO allows re-provisioning and warm-up. You must retain artifacts, image digests, config revisions, secret references, infrastructure definitions, and enough data to start up.

Do not call a backup that has never been restore-tested "rollback-ready." Cold standby must be rehearsed to prove it can provision and recover within target time.

## 5. Linking Reserve Capacity to RTO

RTO is the maximum acceptable time to restore service. When Blue has been scaled down, RTO must include the entire time required for Blue to take traffic back:

\[
T_{recovery} =
T_{detect} +
T_{decision} +
T_{scale} +
T_{startup} +
T_{warmup} +
T_{health} +
T_{route} +
T_{verify}
\]

Where:

- \(T_{detect}\): detecting the regression.
- \(T_{decision}\): confirming rollback and obtaining authorization.
- \(T_{scale}\): scaling up Blue capacity.
- \(T_{startup}\): starting instances/Pods.
- \(T_{warmup}\): loading caches, opening pools, and initializing runtime.
- \(T_{health}\): waiting for health/readiness to stabilize.
- \(T_{route}\): switching traffic.
- \(T_{verify}\): confirming SLIs and business flows.

If the RTO is 2 minutes but scale-up, warm-up, and health checks take 8 minutes, that warm reserve fails the RTO despite its lower cost.

### 5.1. Measure p95/p99 of Recovery Time

Do not rely on a single successful scale-up as proof. Rehearse multiple times under varying conditions and measure p95/p99 recovery time. Account for node/zone capacity shortages, slow image pulls, or heavily loaded dependencies.

### 5.2. Quota Is Part of RTO

Providers may enforce instance, vCPU, concurrency, IP, or regional capacity quotas. While Green is running at full scale and Blue is scaled down, scaling Blue back up can hit limits. Check quotas before release; do not assume the cloud will always grant requested capacity immediately.

## 6. How Long Should the Rollback Window Be?

The rollback window is how long Blue is retained after Green takes traffic, in order to catch delayed bugs and allow switching back while compatibility conditions still hold.

Do not pick the duration out of habit. Consider risk windows:

- Time sufficient to pass through peak traffic.
- Batch, cron, billing, or reconciliation cycles.
- Time for users to complete end-to-end journeys.
- Time for events/queues to be processed.
- Attribution windows for business metrics.
- Time for replication/consistency to stabilize.
- Time to observe rare or region-specific errors.
- Time needed for stakeholders to sign off on the release.

For example, a stateless API with minimal side effects may need a shorter rollback window than a payment system with end-of-day reconciliation. A service with business-hours-only traffic must be observed through peak hours before retiring Blue.

### 6.1. Window Does Not Replace Sample Size

You need both a minimum observation time and a minimum sample size. If Blue has been kept for 24 hours yet Green only served a few dozen requests, evidence may still be insufficient. Conversely, millions of requests in 10 minutes do not prove that overnight batch jobs work properly.

### 6.2. When Does the Window Start?

State the starting milestone explicitly. Normally the rollback window starts once Green receives production traffic at the target level or after cutover is confirmed. If traffic ramps over several hours, there can be observation windows per step and rollback retention measured from the final traffic cutover.

### 6.3. Windows Can Vary by Risk Class

| Change Type | Window to Consider |
| --- | --- |
| Static content, minimal state | Through smoke, peak, and cache behavior |
| Stateless API | Through peak traffic and sufficient request samples |
| Database query/index | Through representative read/write load and replication checks |
| Queue/worker | Through at least one relevant processing/retry cycle |
| Billing/payment | Through the relevant transaction/reconciliation cycle |
| Multi-region routing | Through the required failover/regional traffic window |

This is a selection framework, not a default duration. The release owner must document why the window was chosen and the exit criteria.

## 7. Cost Calculation Example: Keeping Blue at 25% Warm

Assume hypothetical cost units for illustration, not a provider's price list:

- Each full-capacity environment has 8 instances.
- Each instance costs 0.10 credits/hour.
- One full-capacity environment costs \(8 \times 0.10 = 0.80\) credits/hour.
- Pre-cutover overlap with both Blue and Green at full capacity: 4 hours.
- Post-cutover, keep Blue at 25% capacity (2 instances) for 48 hours.
- Incremental routing/LB cost: 0.05 credits/hour for 52 hours.

### 7.1. Calculating Incremental Cost

During the 4-hour overlap, Green is the second environment:

\[
C_{overlap} = 8 \times 0.10 \times 4 = 3.20
\]

After cutover, keeping Blue at 2 instances for 48 hours:

\[
C_{reserve} = 2 \times 0.10 \times 48 = 9.60
\]

Incremental routing cost:

\[
C_{route} = 0.05 \times (4 + 48) = 2.60
\]

Total incremental compute and routing cost:

\[
\Delta C = 3.20 + 9.60 + 2.60 = 15.40
\]

**15.40 credits**

This is only a simplified example to illustrate the method. It excludes database/cache capacity, storage, network, logs/traces, licenses, snapshots, data replication, and operational labor.

### 7.2. Comparing with Keeping Blue at Full Capacity

If all 8 Blue instances are kept for 48 hours:

\[
C_{reserve,full} = 8 \times 0.10 \times 48 = 38.40
\]

Total increment:

\[
\Delta C_{full} = 3.20 + 38.40 + 2.60 = 44.20
\]

The 25% warm reserve in this example saves 28.80 compute credits compared to keeping full capacity for 48 hours. In return, RTO is longer and successful scale-up must be proven.

### 7.3. Comparison Table

| Option | Compute Overlap | Blue Reserve 48h | Routing | Illustrative Total |
| --- | ---: | ---: | ---: | ---: |
| Warm 25% | 3.20 | 9.60 | 2.60 | 15.40 |
| Hot 100% | 3.20 | 38.40 | 2.60 | 44.20 |
| Cold 0% compute | 3.20 | 0 | 2.60 | 5.80 |

Cold standby may still incur storage, snapshot, registry, backup, replication, and startup costs upon rollback. The 5.80 credits total does not represent the full cost of cold standby.

## 8. Calculating Cost by Release Phase

Break the release into phases to avoid double-counting:

| Phase | Blue | Green | Primary Incremental Cost |
| --- | --- | --- | --- |
| Provision | Full serving | Being created | Green compute/volumes/images/automation |
| Preflight/warm-up | Full serving | Warm/test | Compute, network, dependency load |
| Pre-cutover dual-run | Full serving | Full candidate | Green compute and shared dependency headroom |
| Traffic ramp | Decreasing traffic | Increasing traffic | Routing, telemetry, two-version capacity |
| Post-cutover | Reserve | Full serving | Compute/storage of Blue reserve |
| Rollback occurs | Re-scale/re-enable | Drain/disable | Traffic shift, scale-up, warm-up, reconciliation |
| Window closes | Retire | Full serving | Cleanup, snapshot retention, resource release |

### 8.1. Do Not Confuse Traffic Weight with Capacity Cost

Blue receiving 0% traffic does not mean its compute cost is 0. If Blue still has 8 running VMs, compute is still billed even though CPU utilization is low. Conversely, serverless or autoscaled services may reduce cost when idle, though minimum instances/provisioned concurrency can still incur charges.

### 8.2. Measure Actual Usage and Provisioned Capacity

Track separately:

- Provisioned vCPU/memory/instance count.
- Actual CPU/memory utilization.
- Requests/invocations and concurrency.
- Idle capacity.
- Storage/IOPS.
- Network egress.
- Database connections and replica utilization.

Costs usually follow provisioned resources or billable usage, not simply the CPU utilization shown on a dashboard.

## 9. Stateful Dependency Costs When Blue and Green Run Together

Application pools can be separated, but stateful dependencies are frequently shared. This is where costs and risks are easily overlooked.

### 9.1. Shared Database

If both versions share a database:

- Connection limits or compute headroom may need to be raised.
- Two versions may generate different query patterns.
- Migrations must be backward-compatible.
- Connection pools of both pools add up.
- New queries may raise CPU/IOPS.
- Green must not write schema changes that Blue cannot read if app rollback is desired.

Incremental cost should reflect the database capacity actually added, rather than doubling the whole database if it remains shared and no separate replica is needed.

### 9.2. Dedicated Database or Dedicated Replica

If Green has a separate database/replica for testing or isolation:

- Count compute, storage, IOPS, and backups.
- Count data replication/CDC.
- Count cross-zone/cross-region network traffic.
- Count lag and consistency monitoring.
- Account for bootstrap/snapshot restore duration.
- Define write ownership and how to reconcile at cutover.

Do not assume two databases can accept independent writes and then merge safely. Blue-Green databases require dedicated replication, fencing, and consistency designs.

### 9.3. Cache

Two versions may share a cache or use separate caches. If shared, verify key/schema compatibility and cache stampedes while both versions warm up. If separated, include extra memory/nodes and preload time.

### 9.4. Queues and Event Brokers

Two versions may consume or publish events concurrently. Check consumer groups, duplicate processing, event schemas, and backlogs. If keeping Blue workers for rollback, they might keep consuming from the queue; define which version is the active consumer and how to pause/drain safely.

## 10. Network, Routing, and Observability Costs

### 10.1. Network

Blue-Green can raise network costs when:

- Green pulls artifacts/images.
- Warm-up loads caches/reference data.
- Database replication or CDC runs.
- Traffic traverses gateways/service meshes.
- Blue and Green reside in different zones/regions.
- Logs/traces are shipped from both pools.
- Snapshots/backups are copied.

Distinguish intra-zone traffic from cross-zone/cross-cloud egress. Network costs can exceed compute if warm-up or replication transfers large volumes of data.

### 10.2. Routing

Account for charges based on:

- Load Balancer/gateway operating hours.
- Rules/listeners/target groups.
- Request counts or capacity units.
- Data processed.
- Health checks and cross-zone routing.

A Load Balancer may be shared, yet extra target/rule configurations can still incur fees or raise capacity requirements.

### 10.3. Observability

During dual-run, logs/traces can grow roughly with total requests across both versions plus warm-up/synthetic traffic. Ensure you:

- Tag release/version to separate candidate and stable.
- Sample appropriately while preserving enough evidence for incidents.
- Align retention with rollback/audit windows.
- Avoid high-cardinality metric labels.
- Account for ingest and dashboard/alert query costs.

Do not cut observability excessively just to save money during a high-risk release. Missing data can prolong the rollback window or make the team hesitant to retire Blue.

## 11. Licensing and Parallel Environment Costs

Some software bills licenses based on:

- Number of VMs/hosts.
- CPU cores/vCPUs.
- Sockets.
- Instances or nodes.
- Production vs. non-production environments.
- Concurrent users or throughput.

Blue-Green can increase licensing costs during overlap even before Green receives production traffic. Check license terms and staging/standby rights. Do not assume standby environments are free.

If licensing is host-based, keeping Blue at full capacity can cost more than the compute itself. Put licensing into the model from the start to avoid budget shortfalls.

## 12. Choosing the Rollback Window Based on Risk and Cost

A long rollback window helps catch delayed defects but raises the cost of retaining Blue. A short window lowers cost but risks retiring the fallback path before enough evidence is gathered.

A systematic selection approach:

1. Classify release risk.
2. List delayed failures that could emerge.
3. Identify load/business cycles that must be observed.
4. Define minimum observation time and samples.
5. Define RTO/RPO.
6. Select hot/warm/cold reserve matching RTO.
7. Calculate the cost of each option.
8. Finalize conditions for retaining, scaling down, and retiring Blue.

### 12.1. Low Risk Class

Stateless changes with no schema alterations and easy routing back to the old version can use a shorter rollback window once peak traffic and sufficient samples have passed.

### 12.2. Medium Risk Class

Query, cache, dependency, or config changes require observing representative load, checking errors/latency, and keeping Blue ready to fail back within RTO.

### 12.3. High Risk Class

Payment, authorization, billing, data migration, or event-semantics changes need a window covering the relevant business cycle plus data reconciliation. Even when reserve compute is expensive, retiring Blue too early can lengthen recovery or force a roll-forward.

### 12.4. Do Not Retain Blue Indefinitely

Set an expiry and owner for the rollback reserve. If old artifacts must be kept long-term, retain images/configs/manifests and backups instead of full compute. Transition from hot to warm and then cold as risk drops and RTO allows.

## 13. Optimizing Cost While Meeting RTO

Options include:

- Scale Blue down from full capacity to warm reserve after Green stabilizes.
- Keep a few warm instances alongside quota-reserved scale-up capacity.
- Separate shared stateful dependencies only when needed, sharing when compatible and headroom exists.
- Use autoscaling with an appropriate minimum capacity.
- Reduce retention of redundant logs/traces while keeping release evidence.
- Stop synthetic/load generators once gates pass.
- Delete temporary resources as soon as the rollback window ends.
- Use immutable artifacts so entire VMs do not have to stay running.
- Schedule rollback windows around business cycles, avoiding unnecessary weekend retention if traffic is absent and risk allows.
- Use reservations/commitment discounts when standby capacity exists regularly, after checking terms and utilization.

### 13.1. Beware of Scale-to-Zero

Scale-to-zero reduces compute cost but increases RTO due to cold starts, image pulls, and dependency initialization. If rollback is needed within minutes, measure actual times and check quotas/capacity.

### 13.2. Capacity Reservation Does Not Mean Instances Are Warm

Some providers guarantee quota/capacity without keeping processes, caches, or connection pools alive. Distinguish:

- Guaranteed capacity.
- Running compute instance.
- Ready process.
- Warmed application.
- Healthy target in LB.

Each tier has a different cost and RTO.

## 14. Exit Criteria for the Rollback Window and Retiring Blue

Retire Blue only when predefined conditions are met:

- Green is stable across the observation window.
- Minimum sample sizes are met for key routes/operations.
- Required peak/batch/cron windows have passed.
- SLIs/SLOs and business guardrails pass.
- No open incidents or pending data reconciliations.
- Events/queues/backlogs have been processed per policy.
- Schemas/configs have passed the period requiring backward compatibility.
- The release owner approves closing the rollback window.
- Required artifacts/configs/manifests/backups are retained per retention policy.

Retiring Blue may involve deregistering targets, draining connections, stopping compute, deleting ephemeral volumes, and retaining snapshots/artifacts per policy. Before deletion, verify Blue is no longer a consumer, writer, or dependency of any background job.

### 14.1. After Retirement, Rollback May Become Roll-Forward

If Blue has been deleted or schemas are no longer compatible, recovery may require rebuilding from artifacts/configs or deploying a forward fix. Update the runbook to reflect this change; do not list the same rollback RTO as when Blue was hot.

### 14.2. Preserve Evidence After Deleting Compute

Retain release manifests, image digests, config revisions, migration states, test reports, deployment events, and needed snapshots. Do not store secret values in artifacts or logs. Retention must comply with security and data policies.

## 15. Blue-Green Cost Calculation Sheet Example

You can build a spreadsheet with columns:

| Resource | Blue Overlap | Green Overlap | Blue Reserve | Unit Price | Hours | Incremental Cost |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| App instances | 8 | 8 | 2 | 0.10/instance-hour | By phase | Quantity × rate × hours |
| LB/routing | Shared | Extra rule/target | Keep rollback route | 0.05/hour | 52 | 2.60 |
| Database headroom | Shared | Dual-run load increase | By load level | By provider | By phase | Delta vs. baseline |
| Cache | Shared or dedicated | Warm candidate | Reserve can drop | Per node/GB-hour | By phase | Delta |
| Network | Images/warm-up | Replication/traffic | Snapshot/standby | Per GB | By usage | Delta |
| Logs/traces | Stable | Candidate | Rollback retention | Per ingest/GB | By phase | Delta |
| License | Host/core | Host/core | Standby host/core | Per contract | By phase | Delta |

Organize sheets or groupings by:

- Resource inventory.
- Unit prices and billing units.
- Phase durations.
- Capacity profile.
- Rollback window.
- Cost baseline.
- Incremental cost.
- RTO measurement.
- Actual vs. forecast.

Do not put assumed prices into official budgets. Pull rates from the billing export/pricing contract for the exact region and resource type.

## 16. Capacity and Cost Planning Runbook

### Before Release

- Record current Blue capacity and target Green capacity.
- Define expected overlap duration.
- Define the rollback window and rationale.
- Choose hot/warm/cold reserve based on RTO.
- Check quotas and scale-up feasibility.
- List shared vs. dedicated stateful dependencies.
- Estimate compute, storage, network, routing, observability, and licensing.
- Assign the owner and retirement criteria.
- Record baseline cost and incremental budget.

### During Release

1. Record actual resource counts and provisioned capacity.
2. Track provisioning, warm-up, and validation times.
3. Log traffic weights at each step.
4. Monitor Blue and Green cost/usage.
5. Confirm Blue capacity remains sufficient for the rollback target.
6. If errors occur, measure scale-up/routing/verification duration.
7. Once stable, transition Blue to the approved reserve.

### On Rollback

- Stop the traffic ramp.
- Verify Blue artifact/config/schema compatibility.
- Scale Blue to required capacity.
- Warm up and wait for health checks.
- Switch traffic back to Blue.
- Reconcile data/events/side effects.
- Record actual RTO and incurred costs.
- Do not retire Green until the incident is contained.

### When the Window Closes

- Verify all gates and owner approvals.
- Confirm no requests, workers, or queue consumers still rely on Blue.
- Deregister/drain Blue.
- Stop compute and release resources no longer needed.
- Retain artifacts, manifests, config metadata, and evidence per retention policy.
- Update actual costs and assumptions for the next release.

## 17. Lab Exercise: Choosing Reserve Level and Calculating Rollback Cost

### Objectives

- Calculate overlap and rollback window costs.
- Compare hot, warm, and cold standby.
- Relate reserve capacity to RTO.
- Calculate stateful dependency and routing costs.
- Determine when to retire Blue.
- Reconcile forecast against actual cost in a rehearsal.

### Lab Prerequisites

- Sandbox Kubernetes cluster or test cloud account.
- Separate Blue/Green deployments.
- Metrics for instance/Pod counts, CPU/memory, latency, and readiness.
- Billing estimator or hypothetical lab unit rates.
- Sandbox database/cache (shared or isolated).
- Load Balancer/gateway with weighted routing.
- Do not modify production capacity during the lab.

### Exercise A — Establish Baseline

1. Record Blue's instance/Pod count and resource requests.
2. Estimate hourly compute cost.
3. Record storage, LB, database/cache, and observability baselines.
4. Select target Green capacity.
5. Record expected provisioning and warm-up durations.

### Exercise B — Calculate Three Reserve Levels

1. Calculate overlap when Blue and Green both run at full capacity.
2. Calculate 100% hot Blue reserve.
3. Calculate 25% warm Blue reserve (or lab-selected level).
4. Calculate 0% compute cold Blue reserve while retaining artifacts/configs/storage.
5. Add routing, network, database/cache, and observability deltas.
6. Compare incremental cost across options.

### Exercise C — Measure RTO

1. Leave Blue at hot reserve and simulate a rollback.
2. Measure time from alert until new requests route to Blue and SLIs recover.
3. Reduce Blue to warm reserve.
4. Scale up and repeat the rehearsal.
5. Test a cold start in the lab environment.
6. Compare p95/p99 recovery times against the target RTO.
7. If RTO is not met, increase the reserve or change the capacity strategy.

### Exercise D — Determine Rollback Window

1. Choose a release risk class.
2. Identify peak windows and batch/queue cycles.
3. Set minimum observation time and sample size.
4. Simulate a delayed post-cutover defect.
5. Evaluate whether the window is long enough to catch it.
6. Adjust Blue retention duration and recalculate cost.

### Exercise E — Retire and Reconcile Cost

1. Confirm gates are complete.
2. Drain and deregister Blue.
3. Stop compute while retaining artifacts/snapshots per policy.
4. Reconcile actual usage against the forecast.
5. Note incremental charges from network, logs, DB headroom, or licenses.
6. Update the model for the next release.

### Lab Log

| Option | Blue Reserve | Measured Rollback RTO | Incremental Cost | Meets Target? |
| --- | --- | --- | --- | --- |
| Hot | 100% | Measured in lab | High | Evaluate vs. RTO |
| Warm | 25% (example) | Includes scale-up/warm-up | Medium | Evaluate vs. RTO |
| Cold | 0% compute | Includes provision/start/warm | Lower | Evaluate vs. RTO |
| Retired | 0% runtime | Requires redeploy/rebuild | Lowest post-window | Fast rollback no longer available |

Do not enter fabricated RTO or cost numbers in lab results. Record actual timestamps, provider bills/estimates, resource counts, traffic, and metric evidence.

## 18. Common Mistakes

| Mistake | Consequence | Prevention |
| --- | --- | --- |
| Assuming Blue-Green always costs double | Wrong estimates due to ignoring phases/shared resources | Calculate incremental cost by phase |
| Counting compute only | Misses DB, network, LB, logs, licenses, and storage | Build a complete inventory |
| Treating 0% traffic as 0 cost | Blue still has provisioned instances/disks/licenses | Use billing units and resource counts |
| Scaling Blue down low while requiring a very short RTO | Fails to recover in time | Measure p95/p99 scale-up/warm-up |
| Skipping quota checks | Rollback scale-up gets rejected | Check and reserve quotas/capacity |
| Picking rollback windows arbitrarily | Held too long or retired too early | Tie to risk, samples, and business cycles |
| Waiting only by hours without checking samples | Insufficient evidence | Use both time and sample gates |
| Duplicating databases unnecessarily | Higher cost and consistency risk | Distinguish shared dependencies vs. isolated copies |
| Sharing DB without accounting for load | Candidate overloads database | Capacity headroom and query monitoring |
| Ignoring network replication | Bill exceeds forecast | Measure actual GB and transfer paths |
| Keeping Blue without checking data compatibility | Rolled-back app cannot read Green data | Expand–Migrate–Contract and compatibility testing |
| Retiring Blue while queues are still active | Lost workers/consumers or difficult replay | Drain and reconcile queues first |
| Keeping full Blue indefinitely | Open-ended reserve spending | Owner, expiry, and retirement criteria |
| Deleting Blue without keeping release evidence | Hard to reproduce or investigate | Keep digests, manifests, configs, and reports |
| Using CPU utilization as sole cost metric | Misses provisioned capacity and licenses | Reconcile provider bills and allocation models |

## 19. Self-Check Questions

1. Distinguish baseline cost, overlap cost, and rollback reserve cost.
2. Why should you not assume Blue-Green doubles every infrastructure component?
3. When should Blue be kept in hot standby?
4. What must warm standby measure to prove it meets RTO?
5. Why cannot cold standby be considered fast rollback without rehearsals?
6. What components belong in the cost model besides compute?
7. Why does a traffic weight of 0 not mean Blue costs 0?
8. What business cycles should a rollback window cover?
9. What roles do minimum observation time and minimum sample size play?
10. Why can a shared database still increase cost when running two versions?
11. When should dedicated database replicas and data replication be costed separately?
12. Why can scale-to-zero lower the bill while increasing RTO?
13. What conditions must pass before retiring Blue?
14. After retiring Blue, how can the recovery path change?

**Reference Answers:** (1) One is primary environment cost, one is parallel execution cost before cutover, and one is keeping the old environment after cutover; (2) databases, storage, queues, and monitoring can be shared; (3) when RTO is short, scale-up is too slow, or quota/capacity is uncertain; (4) scale-up, startup, warm-up, readiness, routing, and verification; (5) provisioning and dependency recovery durations are unmeasured; (6) storage, network, LB, database/cache, queues, observability, licenses, and operations; (7) instances/disks/licenses remain provisioned; (8) peak, batch, billing, queue, attribution, and consistency; (9) ensuring both an observation cycle and sufficient evidence volume; (10) connections, query load, and capacity headroom add up; (11) when state isolation or extra resilience/replication is needed; (12) cold starts and provisioning lengthen recovery; (13) gates, samples, business reconciliation, queues, compatibility, and approval; (14) recovery may require redeploying or rolling forward rather than instant failback.

---

**Operational Principle:** calculate Blue-Green costs by phase and by the resources that genuinely increase. Choose Blue's reserve level from measured RTO, select the rollback window by risk and business cycles, and retire Blue only when samples, observation time, compatibility, and owner approval are all satisfied. Saving compute via scale-down is only valid when scale-up still meets recovery objectives.
