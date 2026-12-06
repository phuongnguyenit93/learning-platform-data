# Evaluating Load, Concurrency Limits, and the Impact of Slow Work

In the DEVOPS_INTERNAL_DEVELOPER_PLATFORM module, the Internal Developer Platform (IDP) helps developers self-create services, provision resources, and deploy via standardized paths. Self-service operations typically pass through multiple layers: portal, API, policy engine, workflow engine, queues, workers, provider adapters, and external systems such as clouds, Git, registries, or secret managers. As multiple teams adopt the platform simultaneously, request volumes grow and processing durations vary widely across tasks.

A service catalog read may finish in tens of milliseconds; creating a repository may take several seconds; provisioning an environment may take several minutes; and a slow provider may hold workers longer than expected. Testing only single isolated requests can make the platform look healthy while still collapsing under concurrent traffic or when slow jobs monopolize workers and connections.

Load testing measures processing capability under a realistic usage model. Concurrency testing determines how many requests, operations, or workers can run in parallel while still satisfying resource limits and SLOs. Evaluating the impact of slow work reveals how latency, queue backlogs, and resource hold times affect unrelated workloads. The results guide appropriate concurrency limits, quotas, timeouts, worker pools, queue policies, and admission controls.

## 1. Load Testing Objectives for an IDP

The goal is not simply finding maximum requests per second. An IDP serves diverse journeys with distinct characteristics:

- Browsing the service catalog and documentation.
- Creating repositories or projects from templates.
- Creating, updating, or reclaiming environments.
- Running builds, scans, publishes, and deployments.
- Requesting secrets or rotating credentials.
- Tracking operations and inspecting logs/metrics/traces.
- Executing approvals and operational workflows.
- Syncing inventory or running background maintenance.

Each journey consumes different resources and dependencies. A strong test should answer:

1. How many requests or operations can the platform handle under defined conditions?
2. How does latency for each journey type shift as load increases?
3. What is the maximum concurrency before SLOs degrade?
4. Which component becomes the bottleneck: API, database, queue, worker, provider, or network?
5. Do slow jobs starve fast jobs or unrelated capabilities?
6. How do queue backlogs grow and drain when arrival rates exceed processing rates?
7. Do concurrency limits and quotas protect the system?
8. When load drops or dependencies recover, does the system return to normal?

Results must be tied to test configuration, workload mix, run duration, environment, and provider limits. No capacity number is meaningful without stating the measurement conditions.

## 2. Distinguishing Throughput, Concurrency, and Latency

These three metrics are related yet not interchangeable.

- **Throughput:** completed units of work per unit time, e.g., requests/second or operations/minute.
- **Concurrency:** number of tasks actively executing or in-flight inside the system at a given instant.
- **Latency:** elapsed time from when a task starts until it reaches a defined completion milestone.

A system can exhibit high concurrency yet low throughput if each task holds resources for a long time. Conversely, a fast read API can sustain high throughput with low in-flight concurrency.

Measure latency at the right boundaries. For asynchronous APIs, returning HTTP `202` reflects only admission latency; users also care about elapsed time from submission to operation completion. Measure separately:

- Request latency: time for the API to respond.
- Queue wait: time a task waits for a worker.
- Execution time: time a worker spends executing.
- Dependency time: time waiting on providers or other services.
- End-to-end completion time: from submission until postconditions are verified.

Measuring only API latency lets a platform return `202` rapidly while queues grow unboundedly and operations take hours to finish.

## 3. Load Models: Arrival Rate vs. Virtual Users

Two common approaches generate load.

A **closed workload model** uses a fixed number of users or virtual users. Each user sends a request, waits for a response, pauses for think time, and repeats. When the system slows down, that user automatically slows its submission rate because it is waiting for responses. This suits some interactive behaviors yet can mask overload because arrival rates drop as latency rises.

An **open workload model** specifies request arrival rates independently of response times—for example, 20 requests per second. If the system slows down, requests keep arriving and queues clearly expose backlog buildup. This model suits testing admission control, queueing, and API load resilience.

Choose the model matching the question you want to answer. To simulate developers interacting in the portal, a closed model may fit. To test webhooks, automation, or event bursts hitting platform APIs, an open model usually reflects pressure better.

### Load Models Must Describe Behavior

A test profile should specify:

- Number of users, clients, or producers.
- Arrival rate and ramp-up curve.
- Proportion of each operation type.
- Think time or inter-request pauses.
- Burst patterns and sustain durations.
- Expected success/error ratios.
- Payload sizes and resources per operation.
- Dependency profiles and provider limits.
- Run duration and stop criteria.

Do not generate thousands of identical requests if real traffic mixes diverse journeys. A realistic workload mix might combine heavy catalog reads, a modest share of project creations, provisioning workflows, and operation status polling.

## 4. Using Little's Law to Understand Concurrency

Little's Law describes the relationship among average in-system work, arrival rate, and residence time:

`L = λ × W`

Where:

- `L` is the average number of tasks in the system.
- `λ` is the average throughput or arrival rate under steady state.
- `W` is the average time a task spends in the system.

For example, if the system accepts an average of 5 operations per second and each operation spends an average of 20 seconds in the system, the average in-flight operations `L` is roughly 100. This is a steady-state estimate, not a safety threshold or capacity guarantee.

If processing time climbs from 20 seconds to 60 seconds while arrival rate remains 5 operations per second, average in-flight operations can rise to roughly 300. When pools or queues hold fewer slots, the system must reject, delay, or shed load.

Little's Law highlights that slow work drives concurrency upward even when request arrival rates stay constant. Therefore, monitor arrival rates, completion rates, latencies, and waiting/running task counts together.

## 5. Measuring Latency with Percentiles

Averages often conceal the experience of slow requests. Measure latency distributions and percentiles:

- **p50:** half of requests are faster than or equal to this value.
- **p90:** 90% of requests are faster than or equal to this value.
- **p95:** 95% of requests are faster than or equal to this value.
- **p99:** 99% of requests are faster than or equal to this value.

For instance, a catalog API might have a p50 of 80 ms yet a p99 of 4 seconds. Most requests are fast, while a small subset suffers severe delays. For provisioning workflows, p95/p99 completion times reveal operations stalled by providers or retries.

Distinguish percentiles for requests, overall operations, and individual steps. End-to-end workflow percentiles cannot be derived by summing step percentiles. To analyze tail latency, record spans or timings for every step within the same operation.

## 6. Establishing Baselines and Target Capacity

Before ramping load, measure a baseline under low, steady traffic. Baselines establish normal overhead and expose regressions later.

Record:

- Throughput by operation type.
- p50, p95, and p99 latencies.
- Error rates and timeouts.
- CPU, memory, garbage collection, and thread counts.
- Database connections, query latencies, and lock waits.
- Queue depth, oldest message age, and consumer lag.
- Active, idle, waiting, and rejected workers.
- Provider latencies, quotas, and throttling.
- Cache hit ratios and request volumes.
- Operation completion times and active operation counts.

Target capacity should account for projected demand, SLOs, headroom, and failure scenarios. Never set capacity targets equal to the razor-edge maximum that barely passed. Systems need headroom to absorb bursts, deployments, node failures, and provider slowdowns.

Define an operating envelope spanning normal load, expected peak load, short bursts, and the threshold where controlled load shedding begins.

## 7. Types of Load Tests

Each test type answers a distinct question.

| Test Type | Purpose | IDP Example |
|---|---|---|
| Load test | Verify SLOs at expected traffic | 30 provisioning operations/minute for 30 minutes |
| Stress test | Find degradation points and limits | Ramp requests until API or workers saturate |
| Spike test | Test sudden bursts | Multiple teams creating projects simultaneously at start of day |
| Soak test | Detect leaks and long-term degradation | Run mixed workload for 8 hours |
| Capacity test | Estimate maximum sustainable throughput | Step-increase concurrency incrementally |
| Scalability test | Measure efficiency when adding resources | Scale workers from 4 to 8 to 16 |
| Resilience/load test | Measure behavior when dependencies slow/fail | Provider raises latency or returns `429` |
| Recovery test | Verify post-overload recovery | Drain backlog after provider returns |

Do not lump every goal into a single test. Each test needs a hypothesis, profile, pass/fail thresholds, and observability data.

## 8. Building a Realistic Workload Mix

IDPs handle diverse, interdependent workloads. For instance, creating a project can trigger repository creation, template rendering, CI bootstrapping, catalog registration, and secret provisioning. A test hitting only the project-creation endpoint without executing downstream steps underestimates real load.

Specify realistic ratios and action chains:

| Journey | Illustrative Share | Primary Impact |
|---|---:|---|
| Catalog read/search | 55% | API, cache, database |
| Check operation status | 20% | API, operation store |
| Create project/repository | 10% | Template worker, SCM provider |
| Provision environment | 8% | Queue, cloud API, worker |
| Deploy service | 5% | Registry, cluster API |
| Secret/config operations | 2% | Identity, secret manager |

These percentages are illustrative. Use aggregated, privacy-preserving usage data to construct an accurate profile. When real data is unavailable, state assumptions explicitly and run multiple profiles to test sensitivity.

Also simulate correlated concurrent actions: multiple projects using the same template, multiple deployments pulling images from the registry, or multiple workers drawing from one shared provider quota.

## 9. Testing Concurrency at Every Layer

Concurrency is not just HTTP request count. An IDP has multiple parallel limits:

- API request concurrency.
- Database connection pools.
- Thread pools or async task limits.
- Queue consumer concurrency.
- Worker process concurrency.
- Provider API concurrency/quotas.
- Template renderer concurrency.
- Build runner slots.
- Per-tenant operation limits.
- Locks or serialization per resource.

An upstream layer may accept more work than downstream layers can process. Backlogs then pile up in queues or pools. Measure every tier and pinpoint where limits belong.

For example, an API may accept 500 concurrent requests while only 20 provisioning workers exist. Without admission control, the remaining 480 requests wait, bloat the operation store, and create unpredictable experiences.

Place limits closest to the scarcest resource while keeping global limits to protect the platform. Limits need metrics and explicit rejection reasons.

## 10. Distinguishing Concurrency Limits, Rate Limits, and Quotas

Three load-control mechanisms solve different problems:

- **Concurrency limit:** caps how many tasks execute simultaneously.
- **Rate limit:** caps how many requests or operations start per unit of time.
- **Quota:** caps total consumption within a window or scope, such as active environments or build minutes per team.

For example, a team might start up to 10 provisioning operations per minute, run at most 3 concurrently, and hold a quota of 20 active environments. Each mechanism protects a different resource class.

| Mechanism | Caps | Use When |
|---|---|---|
| Concurrency | Simultaneous work | Resources remain held throughout processing |
| Rate limit | Start velocity | Providers enforce API rate quotas or burst protection is needed |
| Quota | Total consumption | Controlling cost and resource allocation |
| Queue capacity | Waiting work | Preventing unbounded backlog growth |
| Timeout | Resource hold duration | Preventing tasks from waiting forever |

Never substitute rate limits for concurrency limits. Even one request per second can fill a worker pool if each request holds a worker for 10 minutes.

## 11. Evaluating the Impact of Slow Work

Slow work can monopolize workers, threads, connections, or slots needed by other jobs. Common causes include:

- High provider API latency or throttling.
- Slow builds/tests from sluggish dependency downloads.
- Template generators processing large repositories.
- I/O-heavy image scans or artifact uploads.
- Slow database queries or prolonged locks.
- Workers waiting on approvals or callbacks.
- Jobs retrying repeatedly.
- Network calls missing timeouts.
- Operations stuck in non-terminal states.

Measure durations per step and categorize by operation type. A 15-minute workflow might consist of 30 seconds of internal processing, 12 minutes waiting on a provider, and 2 minutes of queue wait. Measuring only total duration obscures whether to optimize code, providers, concurrency, or queues.

### Head-of-Line Blocking

Head-of-line blocking occurs when a slow task at the front of a queue or holding a shared resource forces faster tasks behind it to wait.

For instance, a FIFO queue holds a 20-minute build job ahead of quick metadata-sync requests needing workers. If a single shared pool processes both, fast work stalls behind slow work.

Mitigate this by splitting queues by job class, dedicating separate worker pools, capping per-class concurrency, or using fair schedulers. Never simply add more workers if downstream dependencies are already saturated.

## 12. Queueing, Queue Wait, and Backlogs

Queues absorb bursts without creating additional processing capacity. If sustained arrival rates exceed completion rates, backlogs grow.

Metrics to track:

- Queue depth: waiting messages/jobs.
- Oldest message age: age of the longest-waiting task.
- Enqueue rate and dequeue rate.
- Consumer lag.
- Queue wait time percentiles.
- Retry and dead-letter counts.
- Expired or cancelled operations.
- Backlog drain rate when load subsides.

Queue depth alone is insufficient. A queue of 1,000 jobs may be fine if workers clear 2,000 jobs/minute; a queue of 100 jobs may be critical if each job takes 10 minutes against a 5-minute deadline. Oldest message age and estimated drain time capture real impact.

If arrival rate is 12 jobs/minute and completion rate is 8 jobs/minute, the backlog grows by roughly 4 jobs/minute during that window. The system needs admission control or controlled capacity scaling before queues overflow.

## 13. Quantifying Slow Work's Impact on Worker Pools

Suppose 20 worker slots exist and a normal job takes 10 seconds. If a slow dependency stretches a batch of jobs to 120 seconds, those jobs occupy slots 12 times longer.

If slow jobs fill all 20 slots, fast jobs cannot start even though they need only a few seconds. Hence tasks must be classified and slot occupancy measured.

Record:

- Busy vs. idle workers.
- Slot hold duration by operation type.
- Wait time for a slot.
- Jobs rejected due to full pools.
- Dependency call durations within each job.
- Timed-out or cancelled jobs.
- Retried jobs and total attempt counts.

Separating pools by task class isolates slowdowns, though capacity must be sized adequately per class. Dedicated pools for rarely used tasks can sit idle; shared pools with reserved concurrency or weighted scheduling work well when isolation guarantees hold.

## 14. Timeouts, Deadlines, and Cancellations for Long-Running Work

Every job needs operation-appropriate timeouts plus an overall deadline. Deadlines bound the entire step chain rather than letting each dependency wait independently and stretch endlessly.

For example, a workflow has a 10-minute deadline. If 8 minutes were already spent in queue wait and provider calls, remaining steps must check the remaining budget. Never launch a new step likely to take 5 minutes with only 2 minutes left and no post-deadline continuation plan.

Cancellation also needs explicit semantics:

- Cancel request before a worker starts.
- Cancel running job if supported by the provider.
- Mark cancel requested and wait for the current step to finish safely.
- Compensate steps that already created side effects.
- Do not treat client disconnects as operation cancellation.

A timeout does not mean the provider cancelled the action. If a resource-create request times out, the worker must check state before retrying to avoid duplicate resources.

## 15. Admission Control and Load Shedding

Admission control decides whether to accept incoming work based on capacity, queues, quotas, priorities, and dependency health. Load shedding rejects or defers part of the load to preserve system stability.

Options include:

- Return `429` when callers exceed rate limits.
- Return `503` when a capability temporarily stops accepting operations.
- Accept requests and return operation IDs while queues remain within capacity.
- Cap queues per tenant or operation class.
- Reject jobs whose deadlines are already unachievable.
- Prioritize security-critical or recovery actions per policy.
- Lower concurrency when providers throttle.
- Pause background syncs or low-priority tasks.

Responses should include reason codes, retry guidance, or `Retry-After` where possible. Never accept every request only to let them wait indefinitely; that merely moves failures from the API into queues and leaves users guessing when work will finish.

## 16. Backpressure and Producer–Consumer Rate Alignment

Backpressure signals producers to slow down when consumers or downstream dependencies cannot keep up. In an IDP, producers include portal APIs, webhooks, scheduled workflows, and integrations; consumers are workers and provider adapters.

Check:

- Are queues bounded?
- Do producers receive signals when queues fill?
- Does consumer concurrency adapt to provider capacity?
- Do retries amplify producer pressure?
- Are per-tenant backlog limits enforced?
- Are dead-letter and replay policies defined?
- At what rate do backlogs drain during recovery?

If producers lack backpressure support, the API can enforce admission control at intake. If consumers slow down due to provider `429`s, worker schedulers must throttle new provider dispatches rather than pulling more jobs and holding them idle in memory.

## 17. Separating Worker Pools and Queues by Job Class

Tasks with different profiles should be grouped. Examples:

- Interactive/fast: status lookups, validation, small catalog syncs.
- Provisioning: creating networks, compute, databases.
- Build/test: CPU- and disk-intensive work.
- Artifact scans: I/O- and CPU-intensive work.
- Deployment: cluster APIs and rollouts.
- Maintenance: cleanup, reconciliation, periodic syncs.

Use separate queues or dedicated worker pools per group. When sharing pools, enforce per-class concurrency caps so build jobs cannot consume every provisioning slot.

Illustrative configuration:

~~~yaml
workerPools:
  catalog:
    concurrency: 16
    queueLimit: 500
  provisioning:
    concurrency: 8
    queueLimit: 200
  build:
    concurrency: 4
    queueLimit: 40
  cleanup:
    concurrency: 2
    queueLimit: 100
~~~

These numbers are illustrative. Benchmark against CPU, memory, provider quotas, and slot hold durations. Never raise concurrency without measuring downstream saturation.

## 18. Fairness and Limiting Noisy Neighbors

One team may launch many builds or environments at once, forcing other teams to wait. This is the noisy neighbor problem.

Mitigations include:

- Per-tenant concurrency limits.
- Per-tenant rate limits and quotas.
- Weighted fair queueing.
- Reserved capacity for critical operations.
- Priority by operation class and deadline.
- Bounded burst allowances.
- Maximum queue age per tenant.
- Throttling when a team exceeds its allocation.

Fairness does not mean every team always gets identical slot counts. Capacity can be allocated by demand, criticality, or service tier, provided rules are transparent and explainable.

Track wait times per tenant. A system with high aggregate throughput can still be unfair if one team continuously hogs workers while another starves.

## 19. Designing Tests for Slow Dependencies

To understand slow-work impacts, actively simulate dependency latencies and failures:

- Inject fixed delays.
- Inject distributed delays, including heavy tail latency.
- Return `429` based on quota rules.
- Return `503` at a configured rate.
- Reset connections after the provider receives requests.
- Return valid responses slowly.
- Slow down database queries or induce locks.
- Reduce worker capacity.
- Pause queue consumers.
- Build a backlog then recover the dependency.

Test each dependency individually first, then test realistic combinations. Document assumptions and scopes for each run. Never rely solely on a uniform fixed delay, as it hides tail-latency and burst effects.

### Slow Work with Side Effects

If a provider accepted a command while its response is slow or lost, tests must verify idempotency and reconciliation. A test measuring only response time misses duplicate resource creation or inconsistent operation state.

## 20. Staged Load Testing Scenarios

A test can proceed through defined stages:

1. **Warm-up:** establish connections, warm caches, initialize workers.
2. **Baseline:** apply light load to measure normal latency and resource usage.
3. **Ramp-up:** step up arrival rate or virtual users incrementally.
4. **Steady state:** hold target load long enough to observe stability.
5. **Burst:** inject a short sudden traffic spike.
6. **Slow dependency:** add latency or throttling to a provider.
7. **Recovery:** restore the dependency and watch backlog draining.
8. **Ramp-down:** reduce load gradually and verify resource release.
9. **Cool-down:** confirm the system returns to baseline.

Timestamp every stage to align metrics, traces, logs, and operation records. Record configuration changes between runs to keep comparisons fair.

## 21. Example API Load Test Script with k6

k6 can generate load against read or operation-intake endpoints. The following example runs an open workload at a fixed arrival rate against an operation-creation API. Replace endpoints and payloads with your organization's test environment.

~~~javascript
import http from "k6/http";
import { check } from "k6";

export const options = {
  scenarios: {
    create_environment: {
      executor: "constant-arrival-rate",
      rate: 10,
      timeUnit: "1s",
      duration: "5m",
      preAllocatedVUs: 20,
      maxVUs: 100
    }
  },
  thresholds: {
    http_req_failed: ["rate<0.01"],
    http_req_duration: ["p(95)<500"]
  }
};

export default function () {
  const payload = JSON.stringify({
    serviceId: "load-test-service",
    environment: "test",
    profile: "small"
  });

  const response = http.post(
    "https://idp-test.example.internal/platform/v1/operations",
    payload,
    {
      headers: {
        "Content-Type": "application/json",
        "Authorization": "Bearer TEST_TOKEN"
      },
      timeout: "3s"
    }
  );

  check(response, {
    "request accepted": (r) => r.status === 202
  });
}
~~~

The 500 ms threshold here illustrates an admission API target, not provisioning completion time. Measure operation completion separately via status endpoints or telemetry. Tokens must be scoped test credentials; never commit production tokens into scripts or repositories.

With open models, watch for dropped iterations or VU exhaustion, which indicate the load generator could not sustain the target arrival rate. If the generator saturates, measurements no longer reflect IDP capacity.

## 22. Testing Queue and Worker Concurrency

API load tests alone do not determine worker capacity. Submit valid operations through intake or controlled fixtures, then measure queues and workers.

A worker test should capture:

- Arrival rates by operation class.
- Configured vs. actual worker concurrency.
- Queue wait times.
- Per-step execution times.
- Dependency latencies.
- Retries and attempt counts.
- Operation completion rates.
- Oldest message age.
- Blocked, failed, or reconciliation-required operation counts.

Step concurrency from 1, 2, 4, 8, to 16. Hold load at each step long enough to measure throughput and latency. The sweet spot usually lies just before throughput plateaus while latency and error rates climb steeply.

If throughput stops rising as workers increase, the bottleneck likely sits at provider quotas, the database, networking, or locks. Adding more workers only overloads queues and dependencies further.

## 23. Evaluating Databases and Connection Pools

Databases frequently constrain platform APIs and workflow engines. Inspect:

- Connection acquisition latency.
- Active vs. idle connections.
- Pool waiters and timeouts.
- Query latency by query type.
- Lock waits and deadlocks.
- Transaction durations.
- CPU, I/O, and replication lag.
- Connection counts per service/worker class.

If a pool holds 50 connections while 100 workers need database access, half must wait. If workers hold connections open during slow provider calls, the pool starves even though database queries themselves are tiny.

Avoid holding transactions or connections across slow network calls. Read/write operation state in short transactions, release the connection before calling the provider, and update results afterward. Enforce consistency via state transitions and idempotency rather than spanning transactions across external systems.

## 24. Monitoring Resources and Saturation

Saturation shows when a resource nears or exceeds capacity. A system with low average CPU can still be overloaded by connection pools, thread pools, queues, or provider quotas.

Monitor:

| Resource | Metrics |
|---|---|
| CPU | Utilization, throttling, run queue |
| Memory | Working set, heap, GC pauses, OOMs |
| Threads/tasks | Active, queued, blocked |
| Database | Active connections, pool wait, locks |
| HTTP client | Connection pool, pending acquires, timeouts |
| Queue | Depth, oldest age, consumer lag |
| Worker | Busy slots, execution duration, rejections |
| Provider | Rate limits, quotas, latency, errors |
| Storage | IOPS, throughput, free space |
| Network | Throughput, retransmits, connection errors |

Correlate latency with saturation. If p99 climbs alongside queue wait and full worker pools, adding API instances will not help because the bottleneck is in workers. If provider `429`s climb, lower provider concurrency instead of scaling workers up.

## 25. Defining SLOs and Pass/Fail Criteria

Every test needs explicit criteria before execution. Examples:

- API admission latency p95 stays below threshold.
- Operation completion p95 meets class targets.
- Error rates stay below threshold.
- Oldest queue message age stays within deadline.
- Worker pools do not remain continuously saturated beyond limits.
- No tenant exceeds quota.
- Catalog reads still meet SLOs while provisioning providers are slow.
- Operations create no duplicate resources after timeouts/retries.
- Backlogs drain within defined windows after provider recovery.

Split SLOs by capability and operation type. API reads, provisioning, builds, and deployments have distinct latency profiles; never merge them into one global percentile.

Use error budgets to evaluate load and change impacts. If a capability routinely misses SLOs at expected traffic, expand capacity or tighten admission controls before driving further adoption.

## 26. Safety When Running Load Tests

Load tests can provision resources, incur charges, trigger notifications, or affect real providers. Enforce controlled environments and scopes.

Principles:

- Use isolated test tenants, accounts, projects, and clusters.
- Never use production secrets or real personal data.
- Set quotas and cost budgets prior to testing.
- Tag test-created resources clearly.
- Run cleanup workflows and post-test verification.
- Restrict network egress and provider API scopes.
- Do not exceed external provider rate limits without authorization.
- Maintain a kill switch and active monitoring.
- Abort tests if health or blast radius breaches thresholds.
- Record load generator specs and test data.
- Never run unauthorized spike/chaos tests in production.

To test real provider limits, coordinate formal sandbox or quota test allocations. Never assume providers waive costs or rate limits simply because traffic comes from tests.

## 27. Analyzing Results and Finding Bottlenecks

After each test, compare throughput, latency, errors, and saturation across stages. Analysis workflow:

1. Confirm the load generator achieved target arrival rates.
2. Compare accepted, completed, and rejected requests.
3. Inspect p50/p95/p99 by endpoint and operation class.
4. Separate queue wait from execution time.
5. Identify dependencies with highest latency/errors.
6. Cross-reference workers, connection pools, and resource saturation.
7. Inspect retries, timeouts, and operation reconciliation.
8. Compare across tenants to spot noisy neighbors.
9. Verify recovery after load drops or providers heal.
10. Propose changes testable in the next run.

Do not blindly raise timeouts to mask errors. Longer timeouts hold workers longer and inflate concurrency. Likewise, do not blindly add workers when providers are already quota-bound. Fix bottlenecks at the right layer.

## 28. Mistakes to Avoid

- **Measuring only requests/second:** ignores latency, queues, and operation completion.
- **Using only closed workloads:** slow systems throttle arrival rates and hide backlogs.
- **Relying solely on average latency:** obscures tail latency.
- **Load testing only APIs:** misses workers, providers, and queues.
- **Raising concurrency unboundedly:** overwhelms downstream systems.
- **Using rate limits instead of concurrency limits:** slow jobs still monopolize slots.
- **Unbounded queues:** backlogs grow infinitely.
- **Not classifying operations:** long jobs block short jobs.
- **Holding database connections during provider calls:** starves pools needlessly.
- **Retrying every timeout:** risks duplicate side effects.
- **Ignoring generator saturation:** invalidates measurements due to underpowered generators.
- **Running ad-hoc tests on production:** risks outages and runaway spend.
- **Skipping recovery checks:** systems may survive bursts yet fail to drain backlogs.
- **Ignoring fairness:** aggregate throughput looks healthy while one tenant starves.

## 29. Criteria for a Reliable Load and Concurrency Testing Process

An IDP with a sound load evaluation process typically ensures:

- Workload models capture arrival rates, concurrency, mix, bursts, and duration.
- Throughput, request latency, and operation completion are measured separately.
- Percentiles and tail latencies are tracked by capability.
- Baselines and operating envelopes are established.
- Concurrency, rate limits, quotas, and queue capacities have explicit targets.
- Worker pools are segmented by job class and dependency.
- Slow dependencies, timeouts, throttling, and partial failures are simulated.
- Queue wait, oldest age, backlog drain, and reconciliation are measured.
- Database/HTTP pools and system resources are monitored for saturation.
- Admission control, backpressure, load shedding, and fairness are tested.
- Operations define idempotency, deadlines, and cancellation semantics.
- Tests enforce pass/fail criteria, scope, and guardrails.
- Load generators are verified capable of sustaining target load.
- Recovery after bursts and provider outages is verified.
- Results are reproducible and linked to configurations, versions, metrics, and traces.

Evaluating load alongside concurrency limits and slow work lets platform teams establish safe concurrency levels per capability, locate bottlenecks across APIs, queues, workers, and providers, and predict operation completion times. The IDP can admit traffic within real capacity, shield fast tasks from slow ones, allocate resources fairly, and keep operation statuses transparent as the system approaches its limits.
