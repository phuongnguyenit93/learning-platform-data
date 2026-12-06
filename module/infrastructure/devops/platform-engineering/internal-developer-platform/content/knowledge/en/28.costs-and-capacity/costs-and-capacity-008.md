# Managing Execution Capacity of the Platform Task System

An Internal Developer Platform (IDP) exposes self-service APIs to create databases, initialize repositories, run policy checks, build images, deploy applications, and reconcile infrastructure state. During an onboarding wave, hundreds of requests arrive almost simultaneously. Provisioning workers stall waiting on cloud APIs, build runners fill up, deployment queues grow, and controllers fall behind on state changes. Developers stare at "in progress" for many minutes even though application clusters still have plenty of CPU and memory.

The bottleneck here is **the execution capacity of the platform system itself**. An IDP does not merely allocate capacity for application workloads; it also needs sufficient worker slots, queue throughput, API concurrency, CPU, memory, network, and dependency call budgets to execute provisioning, builds, deployments, policy evaluations, and reconciliation.

In the **DEVOPS_INTERNAL_DEVELOPER_PLATFORM** module, the IDP is designed as **an internal product** helping developers self-create services, provision resources, and deploy via golden paths. Consequently, control-plane and execution-plane capacity directly governs wait times, self-service reliability, operating costs, and developer experience.

Core principle:

> **Execution system capacity must be planned by job class, arrival rate, service time, concurrency, and dependency limits. Measure both queue time and execution time; enforce fairness and backpressure; never let a single workload class starve the entire platform.**

## 1. Scope of Platform Execution Capacity

Platform execution capacity is the platform's ability to accept and complete tasks requested by developers or controllers.

Common tasks include:

- Provisioning cloud resources and managed services.
- Creating repositories, branches, CI configs, and service metadata.
- Building container images and publishing artifacts.
- Deploying, rolling out, rolling back, and running migrations.
- Evaluating policies, scanning security, and validating configs.
- Reconciling desired state with observed state.
- Running scheduled tasks, cleanups, and lifecycle workflows.
- Syncing service catalogs, ownership, and resource inventories.
- Dispatching notifications, webhooks, and audit events.
- Orchestrating backups, restores, and operational workflows.

Each class behaves differently. A build job can consume heavy CPU for minutes; a provisioning workflow may block on provider APIs for tens of seconds; policy evaluations are tiny yet arrive at high frequency; reconciliation controllers run continuously on events and resync intervals.

## 2. Separating Control Plane, Execution Plane, and Application Workload Plane

These three planes interact yet carry distinct capacity goals:

| Plane | Responsibility | Capacity Examples |
| --- | --- | --- |
| **Control plane** | Accepts requests, authenticates, schedules, tracks state, and orchestrates. | API concurrency, database connections, scheduler throughput. |
| **Execution plane** | Runs concrete workflow steps. | Worker slots, runner CPU/memory, workflow concurrency. |
| **Application workload plane** | Runs developer-created services. | App pods, databases, caches, and application networks. |

A platform might co-locate its control plane and execution workers on the same Kubernetes cluster, yet still requires separate quotas, priorities, and observability. If build runners exhaust node capacity, APIs and controllers can become unresponsive.

### Example Request Flow

~~~mermaid
flowchart LR
    DEV["Developer / API client"]
    API["Platform API"]
    SCHED["Admission + scheduler"]
    QUEUE["Work queues"]
    WORKER["Execution workers"]
    PROVIDER["Cloud / Git / CI / Registry APIs"]
    STATE["Workflow state + catalog"]
    DEV --> API --> SCHED --> QUEUE --> WORKER --> PROVIDER
    WORKER --> STATE
    STATE --> API
~~~

API acceptance does not mean execution has started. Separate `accepted`, `queued`, `running`, `waiting-on-dependency`, `retrying`, and `completed` states so developers know where their request is consuming or waiting on capacity.

## 3. Classifying Workloads by Execution Characteristics

| Workload Class | Characteristics | Common Bottlenecks |
| --- | --- | --- |
| API/control operations | Fast, many small requests, needs low latency. | API threads, database, connection pools. |
| Provisioning workflows | Multi-step, waits on providers or external APIs. | Dependency rate limits, worker concurrency. |
| Build/test jobs | High CPU/memory/disk, long durations. | Runner slots, caches, artifact network. |
| Deployment/rollout | Bursty around releases, requires ordering and coordination. | Cluster APIs, registry pulls, rollout controllers. |
| Policy/security checks | Many tiny tasks or heavy scans. | CPU, scanner capacity, external feeds. |
| Reconciliation loops | Continuous state reads and drift fixes. | API QPS, watch events, controller throughput. |
| Scheduled/cleanup jobs | Clustered at schedules or TTL expirations. | Scheduler bursts, provider throttling. |
| Notifications/webhooks | Small yet prone to retries or slow recipients. | Outbound rate limits and retry queues. |

Never lump all classes into a single worker pool. Build/test jobs tie up CPU for minutes; notifications need fast turnaround; provisioning workflows need per-provider concurrency caps; reconciliation needs QPS budgets so it does not overload the API server.

## 4. Determining Demand: Arrival Rate and Service Time

To plan capacity, measure:

- **Arrival rate (\(\lambda\)):** jobs arriving per unit time.
- **Service time (S):** time a worker actively holds/processes a job.
- **Queue wait:** time a job sits queued before running.
- **Concurrency:** jobs running simultaneously.
- **Throughput:** jobs completed per unit time.
- **Backlog:** count or total work volume awaiting execution.

For example, a provisioning queue receives an average of 12 jobs/minute. Each job occupies a worker for 20 seconds on average. By Little's Law, average steady-state concurrency demand is:

\[
L=\lambda W=0.2\text{ jobs/s}\times20\text{ s}=4\text{ jobs}
\]

This is average steady-state concurrency—not sufficient for bursts or p95 latency targets. When arrivals burst or job durations vary widely, add headroom and model distributions.

## 5. Little's Law and Queue Implications

Little's Law:

\[
L=\lambda W
\]

Where:

- \(L\): average number of jobs in the system.
- \(\lambda\): steady-state throughput/arrival rate.
- \(W\): average time spent in the system.

Measured strictly on the queue:

\[
L_q=\lambda W_q
\]

where \(L_q\) is average queue depth and \(W_q\) is average queue wait.

This law cross-checks consistency between queue depth, arrival/completion rates, and latency. It does not by itself size for bursts, tail latency, priority scheduling, or failure scenarios.

## 6. Estimating Initial Worker Concurrency

A baseline estimate:

\[
C\approx\frac{\lambda\times S}{\rho}
\]

Where:

- \(C\): required worker slots/concurrency.
- \(\lambda\): arrival rate in jobs/second.
- \(S\): average busy worker time per job.
- \(\rho\): target utilization strictly below 1.

For example, average demand of 0.5 jobs/second, service time 30 seconds, target utilization 0.65:

\[
C\approx\frac{0.5\times30}{0.65}\approx23.1
\]

Roughly 24 worker slots are needed for average demand under these assumptions. Next evaluate peaks, duration variance, provider throttling, per-worker CPU/memory, and failure headroom. Never ship this raw calculation as a production limit without load testing.

### Why Avoid Running Near 100% Utilization?

Near saturation, even a tiny burst or a handful of slow jobs drives queue lengths up sharply. Workers lose slack to absorb variability, retries, and scheduled jobs. Target utilization must retain headroom matched to latency objectives and workload variance.

## 7. Size Capacity by Work Volume, Not Job Count Alone

Ten jobs are not necessarily equal:

- A policy check might finish in 200 ms.
- An image build might burn 8 vCPU for 6 minutes.
- A provisioning workflow might tie up a slot waiting on APIs.
- A database migration might require locks and exclusive execution.

Queues should track:

- Job class/type.
- Estimated work units or expected duration.
- Resource requirements.
- Priority and deadline.
- Dependency/concurrency keys.
- Retry budget and idempotency keys.

Backlog can be measured in **estimated work seconds** instead of raw job counts. A queue of 100 tiny checks behaves completely differently from 100 heavy builds.

## 8. Dedicated Worker Pools by Workload Class

A reference architecture:

| Pool | Workloads | Resources/Characteristics |
| --- | --- | --- |
| API workers | Request validation, catalog reads, status queries. | Light CPU, low latency, fast scaling. |
| Provisioning workers | Cloud resource creation, workflow steps. | Network/API concurrency, bounded waits. |
| Build runners | Build, test, package. | High CPU/memory/disk, strong isolation. |
| Deployment workers | Apply manifests, rollouts, release orchestration. | Cluster API limits, release coordination. |
| Policy workers | Policy evaluation, scanning. | CPU-bound or external scanner capacity. |
| Reconciliation workers | Drift detection, state convergence. | API QPS budgets, fairness, continuous load. |
| Cleanup workers | Expiry, detach, delete, retention tasks. | Rate-limited provider operations. |

Separate pools allow distinct autoscaling, concurrency, retry policies, and SLOs. Compute substrates can be shared so long as isolation holds across queues, schedulers, and resource quotas.

## 9. Queue Topology and Partitioning

Queues can be partitioned by:

- Workload class.
- Provider/region.
- Team/tenant.
- Priority.
- Resource class.
- Workflow stage.

### Trade-Offs

- One global queue is easy to operate yet vulnerable to noisy neighbors.
- Per-team queues improve isolation yet risk fragmentation and idle pools.
- Per-dependency queues help enforce provider rate limits.
- Priority queues serve urgent tasks yet must guard against starvation.

Partition around actual bottlenecks and fairness goals. Avoid exploding into too many queues without tooling to manage routing, retries, visibility, and independent capacity.

## 10. Worker Sizing by CPU, Memory, Disk, and Network

Every job class needs a resource profile:

- CPU requests/limits.
- Memory requests/limits.
- Ephemeral disk/cache.
- Network bandwidth/connections.
- Timeouts/deadlines.
- Max concurrent jobs per worker.
- Isolation/security class.

Examples:

| Worker Type | CPU Request | Memory Request | Notes |
| --- | ---: | ---: | --- |
| API task | 0.25 vCPU | 512 MiB | Short execution, stateless. |
| Provisioning | 0.5 vCPU | 1 GiB | Waits on external APIs, bounded concurrency. |
| Policy evaluation | 1 vCPU | 1 GiB | Potentially CPU-bound. |
| Container build | 4 vCPU | 8 GiB | Heavy disk/cache, isolated. |
| Image scan | 2 vCPU | 4 GiB | Depends on database/signature feeds. |

Illustrative values. Measure peak working sets, CPU throttling, disk pressure, and network. A worker executing multiple concurrent jobs must size for the combined resource envelope, not a single job.

## 11. Worker Concurrency and Downstream Limits

Worker capacity is constrained by more than compute. External dependencies impose:

- Cloud API request quotas.
- Git provider rate limits.
- Kubernetes API QPS/burst caps.
- Container registry pull limits.
- Database connection limits.
- Secret manager throttling.
- Scanner service concurrency.

Adding workers when a downstream dependency is capped worsens retries, throttling, and overall latency. Enforce concurrency caps per dependency and operation type.

### Example

A provisioning pool runs 40 workers, yet the cloud API allows only 10 concurrent create operations in an account/region. Keep 40 workers if helpful, but gate create calls with a semaphore/admission limit while idle workers handle validation, waits, or unrelated tasks.

## 12. Backpressure and Admission Control

When demand outstrips capacity, the platform must regulate incoming work:

- Fail fast with a reason code when hard limits are exceeded.
- Queue requests when SLAs and queue retention permit.
- Cap concurrency per tenant/provider.
- Throttle enqueue rates or return `Retry-After`.
- Prioritize production-critical tasks per policy.
- Reject jobs whose deadlines are already unachievable.
- Trip circuit breakers when downstream dependencies are unhealthy.

Backpressure shields the control plane and dependencies. Never accept unbounded requests into an ever-growing queue where everything eventually times out.

## 13. Rate Limits Differ from Concurrency Limits

These two controls constrain different dimensions:

- **Rate limit:** operations started per time window (e.g., 60 calls/minute).
- **Concurrency limit:** operations executing simultaneously (e.g., max 8 active creates).

An API with a low rate limit yet slow operations still needs a concurrency cap. Conversely, ultra-fast operations need rate limits to avoid exhausting provider burst quotas.

Combine token/leaky buckets for rate control with semaphores/leases for concurrency. Scope limits by provider account, region, tenant, and operation.

## 14. Retries, Timeouts, and Idempotency

Retries absorb transient errors yet can amplify load:

- Workers retrying en masse after an outage.
- Retries without jitter creating synchronized spikes.
- Local job timeouts leaving provider-side operations running.
- Worker crashes occurring after provider creation but before saving state.

Required safeguards:

1. Exponential backoff with jitter.
2. Max attempts and retry budgets.
3. End-to-end workflow deadlines.
4. Idempotency keys on create/update operations.
5. Checkpoints and persisted workflow state.
6. Reconciling provider state before retrying creating/destructive steps.
7. Dead-letter queues and operator review for permanent failures.

Do not retry every failure. Authorization denials, invalid configurations, or policy rejections are permanent errors requiring developer fixes.

## 15. Long-Running Workflows and Worker Leases

Provisioning workflows can run for minutes or hours. Do not pin a process/thread merely waiting through every step.

Resilient designs:

- Persist workflow state and step outputs.
- Split activities into short discrete jobs.
- Resume via events/callbacks when dependencies finish.
- Have workers claim jobs with expiring leases.
- Heartbeat/renew leases while active.
- Reclaim jobs after lease expiry if a worker dies.
- Checkpoint completed steps to avoid re-running them.

Leases need fencing/versioning so a zombie worker cannot commit state after another worker takes over. Every external side effect requires idempotency or reconciliation.

## 16. Fairness Across Teams and Tenants

One team onboarding hundreds of services can monopolize build runners while another team waits to deploy a hotfix behind routine jobs.

Fairness mechanisms:

- Per-team concurrency quotas.
- Weighted fair queuing.
- Per-tenant queue partitions.
- Policy-governed priority classes.
- Per-team backlog/work-unit caps.
- Reserved slots for critical operations.
- Time-bounded burst allowances.
- Aging so long-waiting jobs gain controlled priority boosts.

Fairness does not mean equal slot splits. It reflects criticality, entitlements, SLOs, and legitimate demand while protecting low-priority work from starvation.

## 17. Priority and Deadline Scheduling

Priorities can reflect:

- Production incidents/hotfixes.
- Release/deployment windows.
- Security remediation.
- Standard provisioning.
- Preview/test jobs.
- Background reconciliation/cleanup.

Deadlines indicate how long a job remains valuable. A preview build becomes pointless once the PR closes; a security patch carries a strict SLA; cleanup jobs can wait briefly without being dropped forever.

Schedulers should:

- Derive priority from trusted policies rather than trusting client flags.
- Cap critical-lane volume to curb abuse.
- Use aging or weighted scheduling to prevent starvation.
- Cancel/expire jobs whose purpose has ended.
- Separate deadline expiry from execution timeouts.

## 18. Autoscaling Worker Pools

Worker pools can scale on:

- Queue depth.
- Oldest job age.
- Estimated backlog work seconds.
- Arrival/completion rates.
- Worker utilization.
- CPU/memory saturation.
- Dependency throttling rates.
- Deadline miss risk.

Scaling purely on queue depth misbehaves when job sizes vary widely. Scaling purely on CPU fails to add capacity when workers block on network/APIs.

### Scale-Up and Scale-Down

- Scale up quickly when backlog or oldest job age breaches targets.
- Keep warm workers for latency-sensitive jobs.
- Scale down more slowly than scaling up to prevent thrashing.
- Never scale past downstream concurrency/rate budgets.
- Enforce min/max replicas and cost guardrails.
- Tune autoscaling independently per worker class.

## 19. Warm Pools and Cold-Start Trade-Offs

Build runners or deployment workers often spend time pulling images, toolchains, credentials, and caches.

Warm pools slash startup latency at the expense of idle costs. Scale-to-zero saves money at the expense of slower first jobs.

Decide based on:

- Arrival predictability.
- Startup duration.
- Job SLOs.
- Security patch cadence.
- Cache locality.
- Idle cost.
- Scheduled peak events.

You can pre-warm capacity ahead of scheduled release windows while maintaining a small baseline for latency-sensitive operations.

## 20. Capacity Planning for Peak Events

Peak demand hits during:

- Large onboarding waves.
- Monorepo migrations.
- Release trains.
- Security patch rollouts.
- CI backlogs following outages.
- Simultaneous TTL environment cleanups.
- Scheduled load tests.

Planning should incorporate:

- Peak arrival rates per class.
- Job service-time distributions.
- Worker startup times.
- Downstream provider/API quotas.
- Retry amplification factors.
- Failure reserves.
- Queue deadlines/SLOs.

Never size strictly from daily averages. A system averaging 10 jobs/minute yet peaking at 200 jobs/minute requires bursting strategies or admission controls.

## 21. Sizing Queue Capacity and Backlog Budgets

Queues must cap:

- Max queued jobs.
- Max estimated work seconds.
- Max queue age.
- Per-tenant backlog.
- Job payload sizes/retention.
- Retry/dead-letter storage.

Queues are not infinite holding pens. If a job misses its deadline or its parent environment is canceled, the scheduler should cancel or expire it to stop wasting capacity.

### Backlog Growth

\[
\text{Backlog growth rate}
=\text{Arrival rate}-\text{Completion rate}
\]

Whenever arrivals persistently outpace completions, backlogs climb. Scaling workers helps only when workers are the bottleneck and downstream systems still have headroom.

## 22. SLOs for Platform Execution

Define SLOs by job class:

- API acceptance latency.
- Queue wait p50/p95/p99.
- Time to start.
- Execution duration.
- End-to-end workflow duration.
- Success rate.
- Deadline miss rate.
- Retry rate.
- Cancellation rate.
- Dependency throttling rate.

Illustrative targets:

| Job Class | Queue Wait Target | End-to-End Target |
| --- | --- | --- |
| Policy check | p95 under 5 seconds | p95 under 10 seconds |
| Standard provisioning | p95 under 30 seconds | p95 under 8 minutes |
| Deployment orchestration | p95 under 20 seconds | Per rollout size/SLO |
| Build job | p95 under 2 minutes | Per build class |
| Cleanup | Within 15 minutes of expiry | Per provider lifecycle |

Never apply one SLO across all classes. Build times depend on codebase/caches; end-to-end provisioning depends on provider APIs; queue wait directly measures execution platform capacity.

## 23. Observing Queue and Worker Saturation

Dashboards should display:

- Queue depth by class/tenant/priority.
- Oldest job age.
- Estimated backlog work seconds.
- Arrival, start, and completion rates.
- Worker replicas/slots and busy/idle ratios.
- CPU/memory/disk/network saturation.
- Retries, timeouts, dead-letters, and cancellations.
- Downstream API latency/throttling.
- Deadline misses and SLO burn.

Flat queue depth paired with climbing oldest job age hints at long-running jobs or priority starvation. Low worker CPU paired with growing queues hints at downstream API throttling or blocked workers.

## 24. Separating Queue Time, Execution Time, and Dependency Wait

End-to-end duration:

\[
T_{total}=T_{queue}+T_{execution}+T_{dependency\ wait}+T_{finalization}
\]

Instrument each phase independently:

- Queue time: waiting for a worker slot.
- Execution time: worker running internal logic.
- Dependency wait: waiting on cloud/Git/registry/Kubernetes APIs.
- Finalization: saving state, emitting events, updating the catalog.

Measuring only total duration can trick teams into adding workers when the real bottleneck is a provider API or database lock.

## 25. Failure Modes and Overload Behavior

Define platform behavior when:

- Worker pools lose partial capacity.
- Queue brokers/databases go unavailable.
- Cloud APIs throttle or go down.
- Git providers hit rate limits.
- Registry pulls crawl.
- Schedulers or controllers restart.
- A tenant unleashes an unusual burst.
- Retry storms hit as dependencies recover.

Mitigations:

- Circuit breakers and bounded retries.
- Per-dependency concurrency/rate budgets.
- Backpressure and queue admission controls.
- Bulkheads across workload classes.
- Controlled dead-letter/replay tooling.
- Worker lease recovery and checkpoints.
- Reserved capacity for critical control operations.
- Runbooks and manual drain/pause switches.

## 26. Build Runners and Artifact Pipelines

Build workloads often dominate execution capacity:

- CPU for compiling/testing.
- Memory for compilers and test workers.
- Ephemeral disk for sources/build caches.
- Network for pulling base images and pushing artifacts.
- Cache hit/miss rates and registry throughput.
- Job concurrency and per-repository limits.

Separate runner classes by trust boundary and workload. Never share host-level caches or credentials across tenants when data leakage is a risk. Untrusted PR builds require strong sandboxing.

### Optimizing Build Capacity

- Cache dependencies and image layers.
- Version runner images.
- Measure queue wait and build duration separately.
- Cap parallelism per repository/team.
- Scrub workspaces post-job.
- Use preemptible runners for retryable/checkpointed builds.
- Reserve warm capacity for release-critical builds.

## 27. Provisioning and Deployment Workers

Provisioning/deployment jobs often touch multiple APIs:

- Cloud resource managers.
- Kubernetes API servers.
- Git providers.
- Container registries.
- Secret managers.
- DNS/network controllers.
- Policy and approval services.

Capacity models must enforce limits per dependency. Workflows can parallelize steps, yet fan-out concurrency must be bounded to prevent API storms.

### Reconciliation Controllers

Controllers should:

- Prefer events/watches over tight polling loops.
- Set sensible resync intervals.
- Apply exponential backoff on errors.
- Limit workqueue retries.
- Prevent concurrent reconciliation on the same resource.
- Monitor queue depth, reconcile duration, and error rates.

## 28. Security and Tenant Isolation

Execution capacity doubles as a security boundary:

- Isolate worker identities per workload class.
- Enforce short-lived credentials and least privilege.
- Sandbox build runners.
- Enforce network egress policies.
- Scope secret mounts strictly per job.
- Never reuse sensitive workspaces across tenants.
- Enforce resource quotas and process/container limits.
- Audit every privileged operation.

Fairness and security go together. Prevent tenants from flooding worker slots or tricking workers into unauthorized actions.

## 29. Cost Model for Execution Capacity

Execution platform spend includes:

- Always-on control plane.
- Warm worker baselines.
- On-demand worker bursts.
- Build runner CPU/memory/disk.
- Artifact/cache storage and network transfer.
- Queue brokers/databases.
- Workflow state stores.
- Observability/logging.
- Licenses and managed service fees.

Unit economics can track:

\[
\text{Cost per completed job}
=\frac{\text{Execution platform cost pool}}
{\text{Successful completed jobs}}
\]

Segment by job class. Heavy builds and millisecond policy checks cannot share a raw job-count denominator. Use weighted work units or cost per successful provisioning/deployment/build minute.

## 30. Separating Platform Baseline and Variable Execution Costs

Baseline:

- Minimum API/scheduler replicas.
- Queue brokers/control plane.
- Minimum warm workers.
- Workflow databases.
- Monitoring/alerting.

Variable:

- Burst workers.
- Build minutes.
- Image scanning.
- Artifact storage/transfer.
- Incremental workflow executions.
- Peak event capacity.

Dashboards should expose idle warm capacity and utilization to balance latency against spend. Never scale every pool to zero if cold starts break SLOs.

## 31. Admission Policies by Workload Class

Before accepting a job, verify:

- Actor/team/service is authorized for the operation.
- Job class and priority are valid.
- Per-tenant concurrency/backlog quotas pass.
- Dependency rate/concurrency budgets have headroom.
- Remaining deadline is realistic.
- Required worker class has capacity.
- Approvals/reservations exist if needed.
- Idempotency key and request deduplication pass.

Admission responses should return request ID, queue class, estimated start/expiry, or a reason code. Never accept jobs into unbounded queues with no expiry.

## 32. APIs and Job States

APIs can expose:

- `POST /platform-jobs`: submit a job.
- `GET /platform-jobs/{id}`: inspect state and timeline.
- `POST /platform-jobs/{id}/cancel`: request cancellation.
- `GET /execution-capacity`: inspect capacity status by class.
- `GET /queues`: queue/backlog views for authorized scopes.
- `POST /capacity-reservations`: reserve execution capacity per policy.

### Example Job Request

~~~json
{
  "jobType": "provision-environment",
  "serviceId": "orders-api",
  "environmentId": "orders-staging",
  "priorityClass": "standard",
  "deadlineAt": "2026-12-01T12:00:00Z",
  "idempotencyKey": "orders-staging-create-v3",
  "requirements": {
    "workerClass": "provisioning",
    "estimatedWorkSeconds": 90
  }
}
~~~

### Example Status Response

~~~json
{
  "jobId": "job-4821",
  "state": "queued",
  "queueClass": "provisioning-standard",
  "submittedAt": "2026-12-01T10:00:00Z",
  "estimatedWorkSeconds": 90,
  "deadlineAt": "2026-12-01T12:00:00Z",
  "attempt": 0,
  "reason": null
}
~~~

Illustrative example. Display ETAs only when backed by a reliable model; otherwise surface queue position, oldest job age, or waiting state.

## 33. Capacity Reservations for Peak Workloads

Release trains, onboarding waves, or security rollouts may demand guaranteed execution capacity:

- Reserved build slots.
- Deployment concurrency windows.
- Provisioning worker budgets.
- Provider API quota allocations.
- Warm runner pools.
- Scheduled database migration slots.

Reservation records require owner, job class, amount, region, start/end times, expiry, and cancellation policy. Never hold reservations indefinitely; release unused reservations once the window passes.

Never reserve worker slots while ignoring downstream provider quotas. A deployment slot means nothing if the Kubernetes API or registry is saturated.

## 34. Practical Scenario: Onboarding Burst Congests the IDP

A company onboards 80 services in a single morning. The IDP has:

- 20 provisioning workers, averaging 45 seconds per job.
- Cloud API cap of 8 concurrent create operations.
- 12 build runners, averaging 6 minutes per build.
- 40 build jobs enqueued within 5 minutes.
- Deployment controller sharing the Kubernetes API with reconciliation.
- Queue scheduler lacking per-tenant fairness.
- Retries on provider throttling using a fixed 5-second delay.
- API returning accepted without deadlines or queue age.
- One team submitting 50 preview requests that swallow most workers.
- Insufficient warm workers for release-critical deployments.

### Tasks

1. Estimate concurrency/throughput for provisioning and build pools.
2. Determine whether the bottleneck is worker capacity or the provider API.
3. Design queue partitions and per-team fairness.
4. Set provider concurrency/rate limits.
5. Fix retry policies to stop synchronized retry storms.
6. Design priority handling for release-critical deployments.
7. Set backlog/deadline limits and admission responses.
8. Separate deployment traffic from reconciliation API budgets.
9. Plan warm capacity for onboarding/release windows.
10. Select SLOs and dashboards to catch saturation.

### Reference Solution Approach

The 20 provisioning workers yield a theoretical ceiling of 20/45 = 0.444 jobs/second if continuously busy without dependency blocks; however, the cloud API caps create calls at 8 concurrently, so a concurrency gate must enforce that ceiling. Build demand is 40 jobs over 300 seconds, averaging 0.133 jobs/second in that window; at 6-minute service times, Little's Law implies roughly 48 concurrent jobs. Twelve runners cannot clear that burst immediately, so queue wait climbs. Add per-team quotas and weighted fair scheduling so the 50-preview team cannot starve others, while reserving deployment slots for release-critical work. Replace fixed retries with exponential backoff, jitter, and retry budgets. Split Kubernetes API QPS budgets between deployments and reconciliation. Have admission return queued status with oldest age/deadlines, rejecting or expiring stale jobs. Pre-warm pools ahead of onboarding per forecast and scale down with cooldowns. Track p95 queue wait, backlog work seconds, completion rates, provider throttling, and deadline misses.

## 35. Roadmap for Implementing Execution Capacity Management

### Phase 1 — Workload Taxonomy and Telemetry

- Classify API, provisioning, build, deployment, policy, reconcile, and cleanup jobs.
- Measure arrival rates, service times, queue wait, and resource usage.
- Tag tenant, job class, priority, deadline, and dependencies.

### Phase 2 — Queue and Worker Isolation

- Split worker pools by workload class.
- Partition queues by bottleneck/tenant.
- Define concurrency, rate limits, and resource profiles.
- Establish fairness and priority policies.

### Phase 3 — Admission and Resilience

- Backpressure and backlog budgets.
- Retry budgets, jitter, idempotency, and deadlines.
- Worker leases, checkpoints, and dead-letter handling.
- Dependency circuit breakers.

### Phase 4 — Autoscaling and Capacity Planning

- Scale on work backlog, oldest age, and saturation.
- Warm pools for latency-sensitive jobs.
- Forecast peak events and reserve capacity.
- Control downstream quotas and costs.

### Phase 5 — SLOs and Continuous Improvement

- Per-job-class SLOs.
- Queue/worker/dependency dashboards.
- Cost per successful job.
- Fairness, utilization, and developer feedback.
- Periodic profile and limit reviews.

~~~mermaid
flowchart LR
    TAX["Workload taxonomy"]
    MEASURE["Arrival, service time, queue and resource metrics"]
    POOLS["Isolated worker pools"]
    ADMIT["Admission, fairness and backpressure"]
    SCALE["Autoscale and reservations"]
    SLO["SLO, cost and DX feedback"]
    TAX --> MEASURE --> POOLS --> ADMIT --> SCALE --> SLO
    SLO -. "revisit profiles and policy" .-> TAX
~~~

## 36. Common Pitfalls

| Anti-pattern | Consequence | Improvement |
| --- | --- | --- |
| **One worker pool for every job.** | Builds block provisioning and API tasks. | Pool isolation by workload class. |
| **Monitoring only CPU.** | Misses queue wait and dependency throttling. | Measure end-to-end and per-phase latencies. |
| **Sizing by daily job averages.** | Fails under bursts and tail latencies. | Use peak arrivals, duration distributions, and headroom. |
| **Unbounded queues.** | Expired jobs waste storage and inflate latency. | Backlog budgets, expiry, and admission controls. |
| **Worker concurrency exceeding provider quotas.** | Throttling and retry storms. | Per-dependency semaphores/rate limits. |
| **Fixed-interval retries.** | Synchronized bursts when dependencies recover. | Exponential backoff, jitter, and retry budgets. |
| **No idempotency.** | Duplicate resources after retries/crashes. | Idempotency keys and reconciliation. |
| **Client-assigned priority.** | Abuse of urgent lanes. | Trusted policy mappings and quotas. |
| **No tenant fairness.** | One team monopolizes workers. | Per-tenant limits and weighted scheduling. |
| **Scaling purely on queue depth.** | Varying job sizes distort scaling. | Estimated work seconds and oldest age. |
| **Scaling every pool to zero.** | Cold starts break SLOs. | Class-appropriate warm baselines. |
| **No worker leases/fencing.** | Two workers execute overlapping side effects. | Leases, fencing tokens, and idempotency. |
| **Lumping queue time into execution time.** | Hides the true bottleneck. | Instrument each phase separately. |
| **No failure capacity reserve.** | Losing a subset of workers collapses queues. | Failure reserves and degraded modes. |

## 37. Operational Checklist

### Workloads and Sizing

- [ ] Job classes have dedicated workload profiles, owners, and SLOs.
- [ ] Arrival rates, service times, queue wait, and throughput are measured.
- [ ] Worker CPU/memory/disk/network are sized per job class.
- [ ] Concurrency respects downstream provider/API limits.
- [ ] Peaks, bursts, failure reserves, and warm capacity are planned.

### Queues and Resilience

- [ ] Queues enforce backlog/work-time limits and deadline expiry.
- [ ] Tenant fairness, priority, and anti-starvation are defined.
- [ ] Backpressure/admission returns reason codes and `Retry-After`.
- [ ] Retries enforce exponential backoff, jitter, and retry budgets.
- [ ] Idempotency, checkpoints, leases, and fencing protect side effects.
- [ ] Dead-letter/replay and partial failures have runbooks.

### Autoscaling, Security, and Cost

- [ ] Autoscaling uses work backlog, oldest age, and saturation.
- [ ] Warm pools, min/max replicas, and cooldowns follow policy.
- [ ] Worker identities, sandboxes, and network egress are isolated.
- [ ] Dependency rate/concurrency budgets are monitored.
- [ ] Cost per completed job is tracked by workload class.
- [ ] SLOs, deadline misses, fairness, and DX are reviewed periodically.

## 38. Key Takeaways

- **Platform execution capacity** is the capacity to accept and complete provisioning, build, deployment, policy, reconciliation, and platform tasks.
- **Control plane, execution plane, and application workload plane** carry different capacity goals; isolate them so heavy jobs never stall self-service.
- **Arrival rate, service time, queue wait, concurrency, and throughput** form the foundation of planning.
- **Little's Law** links job counts, throughput, and time in system; it does not replace peak planning or load testing.
- **Worker capacity must reflect workload classes and work units**, not raw job counts.
- **Downstream rate/concurrency limits** can bottleneck the system even when worker CPU sits idle.
- **Backpressure, backlog budgets, and deadlines** prevent unbounded queues and stale work.
- **Retries require jitter, retry budgets, idempotency, and reconciliation** to avoid amplifying outages or duplicating side effects.
- **Fairness, priorities, aging, and reservations** safeguard release-critical jobs without starving other tenants.
- **Autoscaling should monitor estimated backlog, oldest age, and dependency health** while keeping warm capacity where SLOs demand it.
- **Queue time, execution time, and dependency wait** must be measured separately to pinpoint true bottlenecks.
- **The IDP is an internal product:** execution capacity directly drives self-service speed, golden-path reliability, and developer experience.

**Self-review question:** An IDP receives simultaneous provisioning, build, deployment, and reconciliation jobs; one team triggers a burst of previews, cloud APIs begin throttling, retries spike, and release-critical deployments sit waiting. Design the **workload taxonomy, Little's Law/concurrency sizing, queue partitioning, tenant fairness, dependency limits, backpressure, retries/idempotency, warm pools, autoscaling, SLOs, and cost metrics**. How do you pinpoint the real bottleneck and guarantee one workload class cannot stall the entire platform?
