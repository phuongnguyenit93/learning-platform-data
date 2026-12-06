# Evaluating Capacity, Usage Duration, and Service Tier Choices

A developer needs to create a staging environment for the order processing service. The catalog offers three options: Standard, Performance, and Critical. Standard is cheapest but might lack enough IOPS for migrations; Performance provides more CPU and database throughput; Critical includes multi-zone redundancy, long backup retention, and priority support. At the same time, the developer must pick a duration: a single load-test session, seven days of release testing, or an always-on staging environment. Picking the largest configuration simply to stay safe drives up spend and wastes shared capacity. Picking the cheapest tier can prolong tests, miss SLOs, or force reruns.

This is the challenge of **evaluating capacity, usage duration, and service tier choices**. These three decisions directly govern performance, availability, cost, headroom, and support level. The right choice must fit the actual workload, service objectives, and required operating window.

In the **DEVOPS_INTERNAL_DEVELOPER_PLATFORM** module, the Internal Developer Platform (IDP) is designed as **an internal product** helping developers self-create services, provision resources, and deploy via golden paths. The service catalog and templates must present easily comparable profiles; self-service APIs must compute estimates and verify quotas/capacity; guardrails must protect shared pools; platform operations must track utilization, cost, and developer experience.

Core principle:

> **Choose capacity by demand and SLOs, duration by workload lifecycle, and service tier by required reliability/support/security. Compare options under identical assumptions and evaluate both direct spend and operational cost.**

## 1. Three Decisions That Must Be Evaluated Together

A provisioning request spans at least three dimensions:

1. **Capacity:** CPU, memory, GPU, storage, IOPS, throughput, replicas, and headroom.
2. **Duration:** runtime, usage schedule, TTL, renewal, and post-workload retention.
3. **Service tier:** SLO, availability, backup, security, support, isolation, and capacity guarantees.

For example, the same workload may yield different choices:

| Scenario | Capacity | Duration | Service Tier |
| --- | --- | --- | --- |
| PR preview | Small, scale-to-zero | 48 hours | Preview |
| Migration rehearsal | Large DB IOPS, compute burst | 6 hours | Performance test |
| Staging release | Medium, multi-replica | 7 days | Standard |
| Production checkout | Sized for peak demand and SLOs | Continuous | Critical |

Never treat tier as merely a label for a CPU/memory size. Tier defines the full service contract; capacity defines the resources provisioned; duration defines timing and lifecycle.

## 2. Distinguishing Capacity, Utilization, Throughput, and Performance

These metrics answer different questions:

| Concept | Meaning | Example |
| --- | --- | --- |
| **Capacity** | Maximum or provisioned/reserved capability. | 4 vCPU, 8 GiB RAM. |
| **Utilization** | Share of capacity consumed over an interval. | Average CPU 45%. |
| **Throughput** | Work completed per unit of time. | 800 requests/second. |
| **Latency** | Processing or response time. | p95 120 ms. |
| **Saturation** | How close a resource is to its limit. | CPU throttling, queue backlog. |
| **Availability** | Uptime/serviceability over time. | 99.9% monthly. |
| **Headroom** | Capacity reserved for bursts/failures/growth. | 20% unallocated capacity. |

Low CPU utilization does not prove a service can cut CPU if latency is database-bound or traffic spikes sharply. High throughput does not imply spare capacity if queue depth and p99 latency are climbing.

## 3. Start with the Workload Profile

Before picking a profile, describe the workload:

- Average request rate, peak, and burst duration.
- Concurrent users/connections.
- Payload size and data volume.
- Read/write ratio.
- CPU-bound, memory-bound, I/O-bound, or network-bound.
- Batch, streaming, interactive, or scheduled.
- Statefulness and persistence.
- Traffic seasonality and growth forecast.
- Failure/retry behavior.
- Latency and availability objectives.

### Common Workload Patterns

| Workload | Characteristics | Typically Sensitive Resources |
| --- | --- | --- |
| Stateless API | Variable traffic, scales horizontally. | CPU, network, concurrency. |
| Background worker | Queue-driven, batchable. | CPU, memory, queue throughput. |
| Database | Stateful, IOPS and connection pressure. | Memory, storage, IOPS, backups. |
| Cache | Low latency, working set matters. | Memory, network, eviction rate. |
| Data pipeline | Batch/streaming, heavy throughput. | CPU/GPU, memory, disk/network I/O. |
| CI runner | Job-driven, hourly bursts. | CPU, memory, ephemeral storage. |
| Preview environment | Short-lived, many copies. | Concurrency, TTL, startup time. |
| Control plane | Lower traffic, high stability needs. | Availability, memory, latency. |

Workload profiles prevent choosing tiers purely by service name or team habit.

## 4. Sizing Capacity by SLO and Business Objectives

SLOs should dictate required capacity and resilience:

- Latency targets: p50/p95/p99.
- Availability/error budgets.
- Throughput and peak concurrency.
- Recovery time objective (RTO).
- Recovery point objective (RPO).
- Data durability and retention.
- Degradation behavior under capacity pressure.

A staging environment rarely needs production availability. A migration test may need high IOPS for two hours without needing multi-zone deployment. A production payment service may require redundancy, failover, and after-hours support.

### Capacity and Tiers Must Tie to Outcomes

Never throw extra CPU at a service solely because p95 latency is high. First locate the bottleneck: application code, database, lock contention, network, queues, or resource saturation. Adding capacity will not cure every kind of latency.

## 5. Measure Demand Instead of Guessing

Usable data sources include:

- Production metrics and traces.
- Load tests with representative workload models.
- Historical usage by day/hour/season.
- Queue depth and processing rates.
- Database connections, IOPS, and query latency.
- CPU throttling, memory pressure, and OOM events.
- Autoscaler decisions and replica counts.
- Billing usage and resource requests.

When data is scarce, choose a bounded safe profile, document assumptions, and schedule re-measurement. Never treat one short load test as exact year-round sizing.

## 6. Calculating Baseline, Peak, and Burst

Workloads must separate:

- **Baseline demand:** normal operating load.
- **Peak demand:** cyclical high load.
- **Burst demand:** brief spikes exceeding normal peaks.
- **Growth reserve:** headroom for demand growth.
- **Failure reserve:** remaining capacity if a node/zone/provider segment fails.

A simple planning model:

\[
\text{Required capacity}
=\text{Peak demand}
\times(1+\text{Growth margin})
+\text{Failure reserve}
\]

Do not apply this formula mechanically if autoscaling, redundancy, or capacity reservations already account for margins elsewhere. Avoid double-counting headroom.

### Example

A service needs 12 vCPU at peak, anticipates 20% growth, and retains 3 vCPU for failure reserve:

\[
12\times1.2+3=17.4\text{ vCPU}
\]

You might pick an 18 or 20 vCPU capacity class depending on allocation increments and topology. This is a planning estimate; validate with load tests and placement constraints.

## 7. CPU and Memory Sizing

### CPU

Inspect:

- CPU usage by percentile and peak window.
- Throttling time.
- Run queues and scheduler pressure.
- Per-request CPU cost.
- Replica counts and concurrency.

CPU requests drive scheduling/capacity accounting; overly tight CPU limits can trigger throttling. Monitor requests, limits, and actual usage together.

### Memory

Inspect:

- Working set and peak resident memory.
- Heap/native memory.
- Cache sizes and memory growth.
- OOM kills and garbage collection.
- Memory requests/limits and evictions.

Memory does not degrade as gracefully as CPU. Exceeding limits triggers process kills or node memory pressure. Size profiles with margin for peaks and memory fragmentation.

## 8. Storage, IOPS, and Throughput

Capacity in GB is only one factor:

- Capacity GB/TB.
- IOPS.
- Throughput MB/s.
- Latency.
- Durability/replication.
- Snapshot/backup performance.
- Encryption and access policies.
- Growth rate and retention.

A 500 GB database with insufficient IOPS may miss query latency targets. A build cache may need high throughput without needing database-grade durability.

### Storage Classes

| Class | Characteristics | Use Case |
| --- | --- | --- |
| Ephemeral | Short-lived; may be lost when workloads are replaced. | CI scratch, temporary cache. |
| Standard persistent | Balanced cost/performance. | Development/staging databases. |
| High IOPS | Lower latency/higher throughput, higher price. | OLTP, migration testing. |
| Archive/cold | Low storage cost, slower retrieval. | Retention, audit archives. |

Choose storage classes by access pattern and RPO—not purely by price per GB.

## 9. Database Capacity and Service Tiers

Database tiers typically bundle:

- vCPU/memory.
- Storage capacity and IOPS.
- Max connections.
- Read replicas.
- HA/zone topology.
- Backup frequency and retention.
- PITR/restore capabilities.
- Maintenance windows and support.

A small database with uncontrolled connection pooling can saturate even with idle CPU. A bigger DB will not fix bad query plans or missing indexes.

### Database Selection Checklist

1. Determine read/write throughput and peak concurrency.
2. Measure query latency and lock contention.
3. Estimate data growth and index overhead.
4. Select matching IOPS/throughput.
5. Define HA, backups, and RPO/RTO.
6. Check connection limits and pooling.
7. Estimate retention and restore-testing costs.

## 10. Network and Egress Capacity

Network costs and bottlenecks are often overlooked when picking compute profiles:

- Ingress/egress throughput.
- Cross-zone/cross-region traffic.
- NAT gateway/data processing charges.
- Connection counts and connection churn.
- Load balancer capacity.
- TLS termination overhead.
- Service mesh sidecar overhead.

Request counts cannot predict network costs if payload sizes vary widely. Streaming or file-transfer services must be profiled by bytes/throughput.

## 11. Vertical Scaling vs. Horizontal Scaling

**Vertical scaling** adds resources to a single instance/pod/database. **Horizontal scaling** adds replicas/instances to distribute load.

| Approach | Advantages | Limitations |
| --- | --- | --- |
| Vertical | Simple, minimal coordination. | Hits instance size ceilings; may require restarts. |
| Horizontal | Flexible capacity growth, stronger resilience when designed well. | Requires statelessness, load balancing, and shared state handling. |
| Hybrid | Combines multiple replicas with right-sized nodes/pods. | Requires tuning both sizing and autoscaling policies. |

Databases may not scale horizontally like stateless APIs. Evaluate read replicas, sharding, connection pools, and consistency guarantees.

## 12. Autoscaling and Cost Impact

Autoscaling can trigger on:

- CPU/memory utilization.
- Requests per second.
- Queue depth/lag.
- Custom business metrics.
- Scheduled windows.
- Predictive demand.

Autoscaling policies need min/max replicas, scale-up/down rates, stabilization windows, and cooldowns. Scaling down too aggressively induces constant cold starts; scaling up too slowly spikes latency before capacity arrives.

### Cost Implications

- Minimum replicas set the baseline cost.
- Maximum replicas bound configured exposure.
- Scaling out can multiply database connections and egress.
- Scale-to-zero saves compute while storage/backups keep accruing.
- Aggressive autoscaling increases churn and cache warm-up costs.

Estimates must reflect min/max bounds and expected scaling profiles—not just initial replica counts.

## 13. Headroom and Failure Reserves

Headroom covers:

- Traffic bursts.
- Rolling deployments and surge replicas.
- Node drains/upgrades.
- Zone failures.
- Autoscaling startup lag.
- Incident mitigation.
- Platform/system workloads.

Not all headroom can be handed to new workloads. Capacity held for SLOs or failover must be marked as reserved/safety capacity in the catalog and excluded from available space.

### Types of Headroom

| Type | Purpose | Owner |
| --- | --- | --- |
| Platform safety reserve | Protects shared pools. | Platform capacity owner. |
| Service surge reserve | Enables deploys/scaling without violating SLOs. | Service owner + platform. |
| Failure reserve | Maintains service during node/zone outages. | SRE/platform. |
| Growth reserve | Absorbs projected demand growth. | Product/engineering owner. |

## 14. A Service Tier Is a Service Contract

A service tier should specify a bundle of commitments and capabilities:

- Availability/SLO.
- Support hours and response targets.
- Backup/restore and RPO/RTO.
- Isolation/noisy-neighbor protection.
- Network/security controls.
- Observability and alerting.
- Maintenance windows.
- Capacity reservations/priority.
- Data retention and compliance.

Tiers require an owner, version, eligibility rules, pricing basis, and review date. A tier is far more than a Bronze/Silver/Gold label.

## 15. Example Service Tiers

| Attribute | Sandbox | Standard | Critical |
| --- | --- | --- | --- |
| Purpose | Dev/preview | Typical staging/production | Business-critical workloads |
| Availability target | Best effort | Service-defined SLO | High SLO, redundancy |
| Isolation | Shared pool | Guarded shared/dedicated option | Strong isolation/reserved |
| Backups | On-demand, limited | Scheduled backups | Strict backup/restore policy |
| Support | Business hours/community | Standard support | Priority/on-call |
| Capacity | Best effort | Profile quota | Contracted reservation/priority |
| Cost | Low | Medium | Higher |

Illustrative model. Exact availability percentages, support response SLAs, and backup retention must be spelled out in the real contract rather than inferred from tier names.

## 16. Tiers Do Not Replace Workload Sizing

A service can choose the Critical tier and still pick too little CPU/memory. Tier secures the resilience/support contract; the capacity profile determines whether the workload has sufficient resources.

Conversely, a batch job needing massive GPUs may not require Critical availability. High compute cost does not automatically imply a critical service tier.

When selecting, answer two distinct questions:

1. **How much resource does the workload need to meet performance objectives?**
2. **What reliability, support, and security guarantees does the business need from the platform?**

## 17. Compute Capacity Classes

The catalog can standardize:

| Class | Example | Best Fit |
| --- | --- | --- |
| General purpose | Balanced CPU/RAM | Standard APIs, workers |
| Compute optimized | Higher CPU ratio | Compression, compilation, CPU batches |
| Memory optimized | Large RAM | Caches, analytics, memory-heavy jobs |
| GPU/accelerated | Specific GPU/accelerator | ML inference/training, specialized compute |
| Burstable | Baseline with burst credits | Dev/test, intermittent low workloads |
| Dedicated | Capacity isolation | Workloads needing predictable performance |

Profiles must document limits and regional availability. Never assume every class exists in every zone.

## 18. On-Demand, Reserved, and Preemptible Capacity

| Model | Usage | Benefits | Risks/Conditions |
| --- | --- | --- | --- |
| On-demand | Provisioned as needed, pay-as-you-go. | Flexible. | Higher unit price; capacity may run out. |
| Reserved/committed | Term commitment on capacity/usage. | Better pricing/availability. | Commitment and utilization risk. |
| Preemptible/spot | Reclaimable spare capacity. | Lower cost. | Workloads must tolerate interruptions/retries. |
| Scheduled | Booked time windows. | Fits batches/load tests. | Requires booking and timely release. |
| Dedicated | Isolated capacity. | Predictability/isolation. | Higher cost and potential low utilization. |

Choose based on interruption tolerance, demand predictability, criticality, and duration. Never place a stateful production database on a preemptible tier without proper recovery architecture.

## 19. Usage Duration: Ephemeral, Temporary, and Long-Lived

Classify duration:

- **Ephemeral:** minutes/hours, auto-deleted after job completion.
- **Temporary:** several days, with TTL and renewal.
- **Scheduled:** active within defined time windows.
- **Long-lived:** continuous existence requiring lifecycle/owner reviews.
- **Retained:** workload ends while data/artifacts stay preserved.

Duration must include both runtime and post-runtime retention. An environment may be deleted while database snapshots, object artifacts, or log archives continue incurring charges.

## 20. Choosing Duration by Purpose

| Purpose | Duration Model | Lifecycle Control |
| --- | --- | --- |
| CI job | Job duration | Cleanup upon job finish |
| PR preview | TTL tied to PR state | Renew while PR remains open |
| Integration test | Test window | Cleanup post-test |
| Load test | Booking window | Reserve ahead, release after |
| Staging release | Release calendar | Owner review/renewal |
| Production | Continuous | Capacity reviews and change control |
| Backup/archive | Retention period | Lifecycle policies and legal holds |

Do not apply a single TTL to every environment. Duration must match real lifecycles and data retention obligations.

## 21. Cost Across Duration and Lifecycle

Estimates must cover:

- Provisioning/startup time.
- Runtime hours.
- Scaling profiles over time.
- Idle/sleep periods.
- Storage/backup/snapshot retention.
- Network/IP/load balancer charges.
- Cleanup/termination timing.
- Shared platform allocations.

### Example

A test environment runs a 0.20 USD/hour profile for 8 hours, then retains a 0.02 USD/hour snapshot for 72 hours:

\[
\text{Total}=8\times0.20+72\times0.02=3.04\text{ USD}
\]

Counting only runtime yields 1.60 USD and misses the 1.44 USD retention cost. Illustrative numbers; verify provider billing increments and snapshot pricing.

## 22. Break-Even Between On-Demand and Commitments

A commitment can offer a lower unit rate in exchange for a term or minimum usage.

Suppose:

- On-demand: 0.12 USD/hour.
- Committed equivalent: 0.08 USD/hour.
- Commitment term: 1,000 hours.
- Total commitment: 80 USD.

On-demand cost for 1,000 hours is 120 USD; commitment is 80 USD if fully used. However, at only 400 hours of usage:

- On-demand: 48 USD.
- Commitment: still 80 USD.

Break-even usage:

\[
\text{Break-even hours}
=\frac{\text{Commitment cost}}{\text{On-demand rate}}
=\frac{80}{0.12}\approx667\text{ hours}
\]

This ignores discount stacking, taxes, flexibility, and commitment sharing. Commit only when demand is sufficiently predictable and policies exist for unused commitments.

## 23. How Duration and Service Tiers Interact

A tier may mandate:

- Minimum replica counts.
- Reserved capacity.
- Backup schedules.
- Extended monitoring/retention.
- Support coverage.
- Maintenance windows.

Hourly cost can therefore vary by tier, while duration-based cost may carry minimum charges or commitment discounts.

For instance, a Critical database may impose a monthly minimum and 35-day backup retention. Spinning it up for a single test session can still trigger minimum fees and a retention tail. Estimates must reflect the contract, not simple multiplication of an hourly rate.

## 24. Comparing Options Under Identical Assumptions

When comparing profiles, hold constant:

- Workload/request volume.
- Duration and schedule.
- Region/zone.
- Cost basis/currency.
- SLO/performance target.
- Data/backup retention.
- Shared cost allocations.
- Autoscaling assumptions.

### Decision Matrix

| Criterion | Option A | Option B | Option C |
| --- | --- | --- | --- |
| Capacity | Small | Medium | Large |
| Tier | Sandbox | Standard | Critical |
| Duration | 72 hours | 7 days | 30 days |
| Estimate | Low | Medium | High |
| Availability | Best effort | Standard SLO | Redundant |
| Headroom | Low | Moderate | High/reserved |
| Best Fit | Preview | Staging | Critical workload |

Never pick the cheapest option if it fails objectives; never pick the costliest option if the extra guarantees are unneeded.

## 25. Total Cost of Ownership (TCO) and Hidden Costs

TCO can encompass:

- Direct compute/storage/network costs.
- Shared platform allocations.
- Backups/retention/egress.
- Support/licensing fees.
- Idle capacity and reserved commitments.
- Operational toil and incident recovery.
- Test reruns caused by poor performance.
- Developer wait time and manual provisioning.

A cheaper profile can result in higher total cost if tests take three times as long or trigger incidents. When comparing, separate direct cloud spend from engineering/operational costs, and avoid converting human hours into dollars without an agreed methodology.

## 26. How the Service Catalog Should Present Options

Every catalog offering should display:

- Use cases and workload fit.
- Capacity profiles and min/max bounds.
- Tier contracts/SLOs/support.
- Region/zone availability.
- Duration/TTL/renewal terms.
- Backup/retention/data handling.
- Cost estimate for the chosen duration.
- Quota/capacity availability.
- Assumptions/exclusions and freshness.
- Owner, documentation, and exception route.

### Compare by Need, Not Just by SKU

Developers should select "preview," "staging," or "performance test" first; the IDP recommends a matching profile. Advanced users can tune settings within guardrails. The catalog must explain why an option is recommended.

## 27. Resource Profile Example

~~~yaml
profile:
  id: staging-standard
  version: 3
  environmentClass: staging
  workloadFit:
    - integration-testing
    - release-validation
  compute:
    cpuRequest: 2
    memoryGiB: 4
    minReplicas: 2
    maxReplicas: 4
  database:
    tier: standard
    storageGiB: 100
    backupRetentionDays: 7
  serviceTier: standard
  duration:
    defaultHours: 168
    maxHours: 720
    renewal: owner-approval
  capacityClass: general-purpose
  costEstimateRequired: true
~~~

Illustrative example. Profile versions must bind to pricing snapshots, policies, and contracts. Never alter active profiles without a migration/reconciliation plan.

## 28. Estimate APIs for Capacity-Duration-Tier Scenarios

An estimate request must express all three dimensions:

~~~json
{
  "serviceId": "orders-api",
  "environmentClass": "staging",
  "profileId": "staging-standard",
  "profileVersion": 3,
  "capacity": {
    "cpu": 2,
    "memoryGiB": 4,
    "minReplicas": 2,
    "maxReplicas": 4
  },
  "duration": {
    "expectedHours": 168,
    "retentionDays": 7
  },
  "serviceTier": "standard",
  "region": "region-a"
}
~~~

Responses should include:

- Estimated cost range and cost basis.
- Cost breakdown across compute/database/storage/network/shared.
- Tier premiums/commitment effects.
- Expected runtime and retention costs.
- Quota consumption.
- Capacity availability and freshness.
- SLO/support contract summary.
- Estimate expiry and profile/rule versions.

An estimate informs the decision; it guarantees neither pricing nor capacity without a reservation.

## 29. Guardrails for Profiles, Duration, and Tiers

The IDP can enforce:

- Max CPU/memory/storage by environment class.
- Max replicas and autoscaling bounds.
- Default TTLs and maximum lifetimes.
- Backup retention by data classification.
- Tier eligibility by service criticality.
- Approvals for dedicated/GPU/high-IOPS capacity.
- Bookings for load tests and reserved pools.
- Duration-aware cost thresholds.
- Team/service quotas.

Guardrails need reason codes and remediation paths. If a developer needs a larger profile, tell them whether to reduce demand, change regions, book a slot, or request approval.

## 30. Capacity Admission and Reservations

At submission, the backend must revalidate:

1. Actor/team/service ownership.
2. Profile version and eligibility.
3. Quotas across all dimensions.
4. Capacity by region/zone/resource class.
5. Tier contract and SLO requirements.
6. Duration/TTL/retention limits.
7. Budget/estimate thresholds.
8. Pending reservations and concurrent requests.
9. Approvals/exceptions.

For scarce capacity, create an atomic reservation carrying owner, request ID, amount, region, start/end times, and expiry. Never treat a UI `Available` badge as a guarantee.

## 31. Changing Requirements During Runtime

Workloads can grow or shrink:

- Sudden traffic surges.
- Data volume growth.
- Releases needing extra replicas.
- Tests finishing early.
- Services graduating from staging to production.
- Tiers failing to meet new SLOs.

The IDP should support:

- Preflight-checked resizing (upsize/downsize).
- Scaling policy updates.
- Extending/shortening duration.
- Migration/approval-gated service tier changes.
- Re-estimation showing delta cost.
- Rollbacks or maintenance windows when required.

Every change must log actor, old/new profile, reason, effective time, and cost delta. Never change tiers silently, as doing so alters contracts and billing.

## 32. Rightsizing via Feedback Loops

Once workloads run, compare:

- Requested vs. actual CPU/memory.
- Peak vs. average utilization.
- Throttling/OOMs/evictions.
- p95/p99 latency and throughput.
- Autoscaler events.
- Storage growth/IOPS.
- Cost per request/job/environment-hour.

Base rightsizing suggestions on percentiles and sufficiently long observation windows. Never cut memory solely because average use is low if peaks risk OOMs. Never add replicas if the bottleneck is the database connection pool.

### Feedback Loop

~~~mermaid
flowchart LR
    CHOOSE["Choose profile, tier and duration"]
    EST["Estimate cost and capacity"]
    ADMIT["Policy, quota and capacity admission"]
    RUN["Run workload"]
    OBS["Observe performance and spend"]
    COMPARE["Compare actual with SLO and estimate"]
    TUNE["Right-size or change duration/tier"]
    CHOOSE --> EST --> ADMIT --> RUN --> OBS --> COMPARE --> TUNE
    TUNE -. "new profile decision" .-> CHOOSE
~~~

## 33. Metrics for Evaluating Choices

| Group | Metric | Purpose |
| --- | --- | --- |
| Capacity fit | Requested/actual ratio | Spots over-requesting and under-provisioning. |
| Performance | p95/p99 latency, throughput | Verifies performance objectives. |
| Saturation | CPU throttling, memory pressure, queue depth | Pinpoints bottlenecks. |
| Availability | SLO attainment/error budget | Validates tier contracts. |
| Efficiency | Cost per request/job | Compares cost-performance. |
| Duration | Active hours/TTL utilization | Spots overly long leases. |
| Retention | Post-termination ongoing costs | Reveals lifecycle tails. |
| Reservation | Reserved vs. used capacity | Evaluates commitments/bookings. |
| Tier fit | Incidents/support/backup outcomes | Checks tier suitability. |
| DX | Time to choose/provision, change success | Measures usability. |

Never maximize CPU utilization by squeezing headroom until SLOs become unsafe. Efficiency must consider cost, performance, resilience, and developer productivity together.

## 34. Practical Scenario: Choosing Profiles for Staging and a Performance Test

Team checkout needs two environments:

- Continuous staging for 14 days to validate a release.
- A 4-hour performance test on Friday night.

Options:

- Standard staging: 2 vCPU, 4 GiB, two replicas, standard database, 7-day backups.
- Performance staging: 4 vCPU, 8 GiB, three replicas, high-IOPS database, 7-day backups.
- Critical tier: multi-zone, reserved capacity, priority support, 35-day backup retention.
- Performance test can use preemptible workers, though the database must remain stable.

Hypothetical rates:

- Standard compute + DB + shared allocation: 0.42 USD/hour.
- Performance compute + DB + shared allocation: 0.88 USD/hour.
- Critical tier premium: +0.20 USD/hour.
- Snapshot retention: 0.03 USD/GB/day.
- Staging data snapshot: 40 GB.

### Tasks

1. Select the staging tier based on SLO, backups, and support.
2. Select capacity from workload profile and load-test evidence.
3. Compute runtime cost for 14 days.
4. Compute post-termination snapshot retention cost.
5. Assess whether the Critical tier is justified.
6. Select a capacity model for the performance test and worker interruption tolerance.
7. Decide among on-demand, scheduled reservation, or preemptible.
8. Set TTL, booking, and cleanup policies.
9. Compare cost per test run and test duration.
10. Define metrics for post-release rightsizing.

### Reference Solution Approach

Staging should use Standard if its SLO, backup, and support contracts cover release validation; upgrade to Critical only with explicit justification for multi-zone, reserved capacity, or priority support. If workload evidence confirms 2 vCPU/4 GiB meets p95 targets without throttling or OOMs, do not pick Performance merely for its name. Fourteen days of Standard runtime equals 336 hours, costing 336 × 0.42 = 141.12 USD before retention tails. Retaining a 40 GB snapshot for 7 days costs 40 × 7 × 0.03 = 8.40 USD. Under Critical with 35-day retention, snapshots cost 42 USD plus tier premiums and runtime. The 4-hour performance test can pair a scheduled reservation for the high-IOPS database with preemptible workers if the test runner supports retries/checkpoints; never put stateful databases on preemptible capacity. Release reservations and resources post-test, keeping reports per retention policy. Compare throughput, p95/p99, test duration, and cost per successful run.

## 35. Roadmap for Embedding Capacity-Duration-Tier Decisions in an IDP

### Phase 1 — Standardize Workload Profiles

- Service/environment classes.
- Workload characteristics and SLO inputs.
- CPU/memory/storage/network capacity classes.
- Owners and profile versions.

### Phase 2 — Define Service Contracts

- Tier availability/support/backups/security.
- Eligibility and regional constraints.
- Capacity reservation semantics.
- Retention and lifecycle obligations.

### Phase 3 — Estimates and Comparisons

- Costs by capacity, duration, and tier.
- Runtime/idle/retention breakdowns.
- Scenario comparisons under uniform assumptions.
- Quota/capacity preflights and freshness.

### Phase 4 — Admission and Lifecycle

- Backend revalidation and reservations.
- TTL/booking/renewal/cleanup.
- Resizes/tier changes with cost deltas.
- Guardrails and exception workflows.

### Phase 5 — Feedback and Rightsizing

- Actuals vs. estimates.
- Performance/SLO/cost metrics.
- Rightsizing recommendations.
- Periodic profile/tier catalog reviews based on usage.

~~~mermaid
flowchart LR
    WORK["Workload + SLO"]
    PROFILE["Capacity profile"]
    TIER["Service tier contract"]
    TIME["Duration + retention"]
    EST["Cost/performance comparison"]
    CHECK["Quota + capacity + policy"]
    RUN["Provision and operate"]
    FEEDBACK["Actual usage + SLO + cost"]
    WORK --> PROFILE --> EST
    TIER --> EST
    TIME --> EST
    EST --> CHECK --> RUN --> FEEDBACK
    FEEDBACK -. "right-size catalog" .-> PROFILE
~~~

## 36. Common Pitfalls

| Anti-pattern | Consequence | Improvement |
| --- | --- | --- |
| **Always picking the biggest profile to be safe.** | Inflates spend and ties up shared capacity. | Size by workload/SLO with deliberate headroom. |
| **Choosing tiers by name alone.** | Unclear what the contract actually covers. | Compare SLOs, backups, support, isolation, and capacity. |
| **Tier = CPU/memory size.** | Conflates reliability contracts with resource sizing. | Separate service tiers from capacity profiles. |
| **Low average CPU = over-provisioned.** | Ignores peaks, throttling, and latency. | Check percentiles, saturation, and load tests. |
| **Ignoring storage/retention tails.** | Ongoing charges persist after workloads stop. | Estimate the full lifecycle. |
| **Putting stateful workloads on preemptible capacity.** | Interruptions cause data loss/outages. | Restrict preemptible capacity to retryable workers. |
| **Committing capacity based on one busy month.** | Unused commitments when demand drops. | Break-even analysis and utilization forecasts. |
| **Omitting failure reserve capacity.** | Overcommit and SLO degradation. | Carve out explicit safety headroom. |
| **Unbounded autoscaling.** | Cost spikes and quota exhaustion. | Min/max bounds, rate limits, and budget guardrails. |
| **One TTL for every environment.** | Accidental deletions or stale resource hoarding. | Lifecycles tailored by environment class. |
| **Skipping re-estimates on tier/profile changes.** | Owners miss cost deltas. | Preflight checks and change approvals. |
| **Comparing options under different assumptions.** | Invalid cost/performance conclusions. | Hold workload, duration, region, and cost basis constant. |

## 37. Decision Evaluation Checklist

### Workload and Capacity

- [ ] Workload profile captures baseline, peak, burst, and growth assumptions.
- [ ] SLO/latency/throughput/availability targets are defined.
- [ ] CPU, memory, GPU, storage, IOPS, and network are all evaluated.
- [ ] Requests, limits, utilization, and saturation are inspected together.
- [ ] Vertical/horizontal/autoscaling strategies set min/max bounds and headroom.
- [ ] Failure reserves and shared capacity are accounted for properly.

### Duration and Tiers

- [ ] Duration matches purpose, schedule, and lifecycle.
- [ ] TTL, renewal, booking, and cleanup have explicit owners.
- [ ] Retention, backup, and snapshot tails are calculated.
- [ ] Service tiers specify SLOs, support, backups, security, and isolation.
- [ ] Tier eligibility and capacity guarantees are published.
- [ ] On-demand/reserved/preemptible choices match demand and interruption tolerance.

### Cost and Operations

- [ ] Options are compared using uniform workload, region, duration, currency, and cost basis.
- [ ] Estimates include direct/shared/retention/commitment breakdowns.
- [ ] Quotas, budgets, and capacity pass preflight checks.
- [ ] Resizing/tier changes record cost deltas and audit trails.
- [ ] Actuals vs. estimates and SLOs are reviewed for rightsizing.

## 38. Key Takeaways

- **Capacity, duration, and service tier are three coupled yet distinct decisions.**
- **Workload profiles and SLOs** drive CPU, memory, storage, IOPS, network, replicas, and headroom.
- **Average utilization is insufficient for sizing.** Evaluate peaks, bursts, saturation, latency, and failure reserves.
- **Vertical, horizontal, and autoscaling** carry distinct resilience, complexity, and cost trade-offs.
- **Service tiers are contracts covering availability, support, backups, security, isolation, and capacity priority.** They are not synonyms for CPU sizes.
- **Durations must follow workload lifecycles.** Account for runtime, idle phases, snapshots, backups, and retention tails.
- **On-demand, reserved, scheduled, and preemptible models** fit different demand shapes and interruption tolerances.
- **Commitments require break-even analysis and utilization forecasts.**
- **Compare options using uniform assumptions** for workload, SLO, region, duration, cost basis, and retention.
- **Backend admission must recheck quotas, capacity, policies, and reservations** upon submission.
- **Actual usage, performance, and cost must feed back into the catalog** to rightsize and refine profiles.
- **The IDP is an internal product:** the catalog must guide developers to select the right capacity, duration, and service contract before provisioning.

**Self-review question:** A team needs a 14-day staging environment and a 4-hour performance test; profiles differ in CPU/memory, databases offer standard/high-IOPS tiers, a Critical tier provides multi-zone and extended retention, and workers can run preemptibly. Design the **workload sizing, SLO/tier selection, duration and retention estimate, on-demand/reserved/preemptible selection, break-even analysis, capacity admission, lifecycle controls, and post-run rightsizing metrics**. How do you prove the choice meets performance/reliability objectives while avoiding paying for unneeded capacity and contracts?
