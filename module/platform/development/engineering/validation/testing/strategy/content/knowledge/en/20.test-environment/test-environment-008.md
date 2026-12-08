# Allocating Capacity for Load Testing or Concurrent Execution

Load testing and executing multiple test suites concurrently both consume resources, yet pose two distinct problems. Load testing must generate controlled workloads to measure the capacity of the system under test. Concurrent execution of multiple test suites must partition resources among jobs so they do not unintentionally skew results or overload shared environments.

Simply increasing virtual users or parallel jobs without resource budgeting can turn the load generator into a bottleneck, exhaust database connections, cause test suites to contend for CPU or data, and invalidate measurements. Thus, the environment strategy must specify **which resources are allocated, to which workload, for what duration, with what limits and headroom**.

## 1. Distinguishing Two Capacity Problems

### 1.1. Capacity to Generate and Orchestrate Load

This covers resources needed to generate requests, user sessions, events, or background tasks per the designed workload. It may include:

- Machines or containers running load generators.
- Generator CPU, memory, network, and connection counts.
- Workers, threads, event loops, or virtual users.
- Orchestrators, distributed agents, and result storage.
- Input data, files, and tokens needed per session.

If a generator lacks capacity, it may send fewer requests than configured, introduce client-side latency, or miss schedule pacing. Teams may then mistakenly conclude the target system has spare capacity.

### 1.2. Capacity of the System Under Test

This covers resources of the target system (system under test — SUT) being evaluated:

- CPU, memory, disk I/O, and network bandwidth.
- Instances, pods, workers, and thread pools.
- Database connections, connection pools, locks, and I/O.
- Caches, message brokers, partitions, and consumers.
- Quotas, rate limits, and external service limits.
- Storage, queues, and background tasks.

In load testing, SUT resources are the subject of measurement. Teams must record its configuration and limits to interpret results. If the goal is measuring maximum capacity, avoid accidentally capping the SUT via an unintended quota.

### 1.3. Capacity for Concurrent Test Suites

This is the budget allowing multiple test jobs to run together on shared runners or environments. For example, a pipeline may simultaneously run API tests, browser UI tests, data migrations, and a load test. Jobs compete for CPU, memory, database connections, browser instances, test accounts, queues, and external quotas.

These three resource tiers are interconnected yet require separate budgeting. A system may have an adequately sized SUT while the load generator is undersized; or runners may be powerful while the shared test environment is saturated by other jobs.

## 2. Defining Allocation Objectives and Boundaries

Before partitioning resources, clarify the questions to answer:

- Do we need to measure normal load, peak hours, bursts, stress, or sustained soak capacity?
- How many test suites must run concurrently?
- Do jobs share databases, brokers, caches, or accounts?
- Is the goal measuring capacity of one service or an end-to-end journey?
- Is intentional resource contention needed to test concurrency behavior?
- Do results need to reflect production config or simply check correctness in an integration environment?
- What quotas, cloud costs, or vendor limits must be respected?

Distinguish intentional load from unintended contention. When testing race conditions, multiple operations must act on one resource to create contention. When measuring search API latency, however, a heavy UI job on the same runner can distort numbers outside the target workload.

Allocation boundaries should clearly specify:

1. Which resources belong to generators, runners, and orchestrators?
2. Which resources belong to the SUT and dependencies?
3. Which resources are shared with other teams?
4. Which limits are hard, and which are adjustable?
5. Who has authority to grant, alter, or reclaim resources?

## 3. Inventorying Resources to Manage

Do not count only CPU and memory. A test run can be constrained by many resource types.

| Resource Group | Examples | Signs of Shortage or Contention |
|---|---|---|
| CPU | vCPU, cores, container quotas | CPU throttling, high run queue, generator failing target send rate |
| Memory | RAM, heap, browser memory | OOM, prolonged GC pauses, container kills |
| Network | Bandwidth, packet rate, concurrent sockets | Increased network latency, packet drops, socket exhaustion |
| Storage | IOPS, throughput, disk space, inodes | High I/O wait, slow queries or file writes |
| Database | Connection pool, CPU, locks, transactions | Connection exhaustion, lock waits, deadlocks, slow queries |
| Cache | Memory size, connections, eviction rate | Rising cache misses, constant evictions, hot keys |
| Message broker | Partitions, consumers, throughput, queue depth | Growing backlog, consumer lag, uneven load distribution |
| Runtime | Thread pools, workers, event loops, file descriptors | Thread starvation, internal queuing, handle exhaustion |
| Test tools | Virtual users, browsers, agents, licenses | Unable to spawn enough sessions or jobs waiting on licenses |
| External services | API quotas, rate limits, sandbox transactions | HTTP 429, exhausted quotas, vendor rejections |
| Data and identities | Accounts, tenants, test records, tokens | Data collisions, account lockouts, state overwrites |

Every resource needs a unit of measure, current limit, source, and owner. For instance, "database allows 500 connections" must clarify whether that is the cluster-wide limit or one service's connection pool, and how many connections background tasks reserve.

## 4. Estimating Demand Before Allocation

### 4.1. For Load Testing

Estimate from the workload model:

- Arrival rate: requests or events arriving per second/minute.
- Concurrency: sessions or tasks active simultaneously.
- Think time: time users pause between actions.
- Target throughput: transactions to complete.
- Request mix: proportions across endpoints or journeys.
- Payloads: request/response sizes and read/write volumes.
- Duration: warm-up, ramp-up, steady state, ramp-down, and soak.

Do not derive virtual user counts directly from an RPS figure without factoring think time and response time. In a steady-state system, Little's Law gives the average relationship:

\[
L = \lambda W
\]

Where \(L\) is the average number of tasks in the system, \(\lambda\) is the arrival/completion rate in steady state, and \(W\) is the average time a task spends in the system. This serves as a sanity check, not a substitute for measuring actual workloads.

### 4.2. For Concurrent Test Jobs

Each job has a distinct resource profile. For example:

- API regression typically needs CPU and service/database connections.
- UI automation needs browser processes, RAM, CPU, and sometimes GPU.
- Integration tests need databases, brokers, and separate schemas or namespaces.
- Batch tests need CPU, I/O, and large data volumes.
- Load tests need sufficiently strong generators separate from SUT resources.

Estimate from observed usage in pilot runs, then add headroom for variance. Do not use a tool's minimum system requirements as the budget for real workloads.

### 4.3. Separating Minimum Request, Target, and Limit

For each job, record three levels:

- **Request/minimum:** baseline needed for the job to run stably.
- **Target:** expected resources needed under normal workloads.
- **Limit/maximum:** hard cap preventing the job from starving shared resources.

Setting requests too low invites throttling; setting limits too low causes environment-induced test failures; omitting limits lets one job monopolize an entire node or pool. Validate these figures empirically.

## 5. Calculating Resource Budgets with Headroom

For each resource type \(r\), budget using the principle:

\[
B_r = C_r - O_r - H_r
\]

Where:

- \(C_r\): available capacity of the pool or environment.
- \(O_r\): overhead reserved for OS, platform, agents, and management services.
- \(H_r\): headroom reserved to absorb bursts and avoid running at capacity ceilings.
- \(B_r\): allocatable budget for test workloads.

Across jobs \(i\), total allocation of the same resource type must not exceed budget:

\[
\sum_i A_{i,r} \leq B_r
\]

This is a simple planning model. Real scenarios must factor elastic resources, time-varying utilization, namespace quotas, and interdependent limits. Do not apply a fixed headroom percentage blindly across every environment; calibrate from data, variance, and risk.

### 5.1. Weighted Allocation

When multiple jobs share a pool, budget can be divided by priority weights:

\[
A_i = B \times \frac{w_i}{\sum_j w_j}
\]

Where \(w_i\) is the job's weight. Weights can reflect criticality, deadlines, minimum resource needs, or result value. Use this as a planning starting point, then verify each job's min/max bounds.

Do not split resources equally if job demands differ. A browser suite consumes far more RAM than an API suite; a load test needs dedicated generators; a migration job may require exclusive locks briefly.

### 5.2. Maintaining Headroom

Headroom is unallocated capacity left to absorb variance, background jobs, brief spikes, or estimation errors. If every pool runs at 100% allocation, a sudden spike in one job degrades or fails all neighboring jobs.

Headroom must be budgeted per resource type. Spare CPU does not help when database connection pools are exhausted; spare RAM cannot overcome exhausted API quotas.

## 6. Allocating Capacity for Load Generators

Generators must produce the exact configured workload. When distributing load across multiple machines or agents, verify actual total send rate, not merely configured virtual user counts.

### 6.1. Checking Generator-Side Bottlenecks

Monitor:

- Generator CPU and CPU throttling.
- RAM, heap, GC, and browser/process counts.
- Network throughput, packet drops, and sockets.
- File descriptors, ephemeral ports, and concurrent connections.
- Event loop lag, thread pools, and internal queues.
- Actual sent request rate vs. target rate.
- Client-side errors and queuing time before requests leave for the SUT.

If the generator saturates, client-measured latency rises even while the SUT retains spare capacity. Scale out agents, trim script overhead, optimize data, or rebalance workloads.

### 6.2. Distributing Load

Use multiple generators when one host cannot drive required load. When distributing:

- Define total arrival rate and each agent's share.
- Synchronize clocks to compare timestamps and latency.
- Avoid all agents sharing a single account, lock, or record.
- Check aggregate bandwidth and network limits.
- Collect per-agent metrics and aggregate over matching intervals.
- Confirm no single agent bottlenecks or under-delivers load.

Do not add agents blindly without measuring. Multiple generators can contend on shared network links or hammer a dependent service in unintended ways.

### 6.3. Verifying Actual Load

Before official runs, execute pilots at low load and ramp up. Compare:

- Configured rate vs. actual sent request rate.
- SUT completed throughput vs. arrival rate.
- Client-side latency vs. server processing time.
- Generator vs. SUT CPU/RAM/network usage.
- Active sessions, connections, and client errors.

If generators fail to sustain the planned profile, do not use those results to judge SUT capacity.

## 7. Allocating Resources for Concurrent Test Jobs

### 7.1. Choosing a Sharing Strategy

Common allocation approaches:

| Strategy | How It Works | Suitable When | Risks to Control |
|---|---|---|---|
| Static partitioning | Each team/job has dedicated quotas or pools | Need stable results and predictable load | Resources sit idle in one pool while another starves |
| Weighted sharing | Jobs receive shares by priority or demand | Variable workloads across multiple teams | Requires monitoring fairness and max limits |
| Time-window scheduling | Heavy jobs run in dedicated slots | Environments or dependencies unsafe to share | Wait times and scheduling backlogs |
| Semaphores/locks | Cap concurrent jobs on a resource or allow exclusive access | Migrations, shared data, sandbox quotas | Stale locks or stalled jobs |
| Autoscaling | Scale runners dynamically by queue and budget | Platform supports scaling with clear quotas | Cold starts, cost spikes, or scaling lag |
| Hybrid | Dedicated pools for heavy jobs, shared pool for others | Diverse workload mixes | Needs clear scheduling rules and visibility |

Choose strategies based on result sensitivity and sharing degree. Latency benchmarks need quieter environments than routine smoke suites.

### 7.2. Defining Concurrency Limits

Concurrency caps must not count runner counts alone. One runner can spawn multiple processes, each opening multiple connections and browsers. Cap by actual resources:

- Max jobs per node.
- Total allocated CPU and RAM.
- Concurrent browsers/workers.
- Database connections and transactions.
- Active consumers or in-flight messages.
- Requests hitting external sandboxes or APIs.
- Sessions sharing data or accounts.

Use semaphores to throttle scarce resources. For example, allow only two suites to touch the payment sandbox simultaneously even if runners have idle CPU.

### 7.3. Priority and Fairness

Not all jobs carry equal urgency. Pull request pipelines need rapid feedback; soak tests run for hours; release checks need top priority within release windows.

Scheduling policies should specify:

- Priority tiers by job type or release phase.
- Maximum resource caps to prevent starvation/monopolies.
- Handling of long-queued jobs.
- Conditions for pausing or preempting low-priority jobs.
- Safeguards preventing one team from consuming the entire pool.
- Notification rules when capacity runs short or schedules slip.

High priority never justifies bypassing safety limits or corrupting another job's measurements.

## 8. Isolating Environments and Data During Concurrent Runs

Safe parallelism requires isolating shared mutable state:

- Dedicated namespaces, containers, or projects.
- Dedicated database schemas, databases, or tenants.
- Dedicated queues/topics and consumer groups where appropriate.
- Dedicated buckets, directories, or file prefixes.
- Dedicated accounts, tokens, and data per job.
- Dedicated ports, browser profiles, and sessions.
- Run ID tags to trace data and logs.

Complete isolation is not always required. When testing concurrency handling on a single record, data must be shared deliberately. Define worker counts, operation ordering, contention conditions, and expected invariants.

Distinguish:

- **Intentional sharing:** multiple requests mutate one resource to test locking, isolation, idempotency, or race conditions.
- **Accidental sharing:** two test suites share an account or record, causing one suite to corrupt the other's data.

Accidental sharing breeds flaky tests and irreproducible failures. Enforce strict naming, allocation, and data cleanup conventions.

## 9. Protecting Test Result Validity

When multiple jobs run concurrently, verify they do not alter measurement conditions.

### 9.1. Avoiding Interference from Unrelated Workloads

During performance measurements, out-of-profile jobs can inflate CPU, I/O, network, or database load. You should:

- Use dedicated pools or pause competing workloads during precise measurements.
- Log all jobs running concurrently during measurement windows.
- Monitor resources on both generators and the SUT.
- Repeat measurements if unexpected events occur.
- Never compare runs across differing environment conditions without explicitly stating so.

### 9.2. Distinguishing Expected Background Load from Interference

Production systems may continuously run schedulers, consumers, backups, or background tasks. If they belong to real operating conditions, incorporate them into the load model. If they originate purely from another test suite, isolate them or document them as noise.

### 9.3. Time Synchronization and Traceability

To analyze multi-job runs:

- Synchronize clocks across runners and SUT.
- Tag logs and metrics with run ID, job ID, and correlation ID.
- Aggregate figures across matching time windows.
- Record application versions, configuration, and datasets.
- Capture before/after states of critical data.

Without separating requests by job, teams cannot tell which workload triggered latency, errors, or backlogs.

## 10. Example: Capacity Allocation for an E-Commerce Test Environment

Suppose a team operates a shared runner pool with a total budget of 40 vCPU and 96 GB RAM. The runner platform and management agents need 4 vCPU/8 GB; the team reserves 8 vCPU/16 GB as headroom. The remaining allocatable budget is up to 28 vCPU/72 GB for planned test jobs.

Initial allocation example:

| Job | CPU | RAM | Objective |
|---|---:|---:|---|
| Purchase journey load generator | 12 vCPU | 24 GB | Drive workload at planned arrival rate |
| API regression | 8 vCPU | 16 GB | Run API and contract tests |
| UI automation | 4 vCPU | 12 GB | Run bounded browser workers |
| Batch/import tests | 4 vCPU | 8 GB | Verify batch data processing |
| Job total | 28 vCPU | 60 GB | Within workload budget |

Unallocated RAM inside the workload budget and headroom is not automatically handed to other jobs; monitor actual load alongside database, network, browser, and license limits. If the load generator needs more than 12 vCPU to hit target rate, expand the pool or distribute generators after verification rather than simply cranking up virtual users in config.

The load test's SUT sits in a dedicated environment with recorded configuration. During steady state, the team pauses out-of-profile regression and UI suites against that SUT. API and UI tests can target a separate integration environment so measurements stay clean. If the objective is testing resource sharing under realistic conditions, concurrent runs are allowed provided that background load is modeled into the profile and tracked separately.

### 10.1. Tuning When Jobs Queue

If API regression duration climbs, do not blindly add CPU before checking database connections and service quotas. If the UI suite OOMs, lower browser concurrency or raise RAM for the UI pool. If generator CPU pegs while the SUT sits idle, boost generator capacity. Once SUT CPU saturates at target load, scaling generators further cannot bypass SUT limits.

### 10.2. Criteria Confirming Proper Allocation

- Generators sustain configured send rates without saturation.
- SUT runs under its recorded target configuration.
- Other jobs do not unexpectedly distort steady state.
- Databases, brokers, caches, and quotas hold adequate capacity per profile.
- Parallel jobs do not overwrite each other's data.
- Metrics distinguish per-job and per-service load.
- Headroom remains sufficient to absorb variance.

## 11. Monitoring and Tuning During Execution

Resource allocation is not a one-time decision. Monitor and tune from telemetry.

### 11.1. Runner and Generator Metrics

- CPU usage, throttling, and run queues.
- RAM, heap, GC, and process/browser counts.
- Network throughput, packet loss, and sockets.
- Actual sent request rates.
- Active virtual users and client-side errors.
- Runner queue wait times.
- Job startup and teardown durations.

### 11.2. SUT and Dependency Metrics

- Latency p50/p90/p95/p99 per endpoint or journey.
- Completed throughput and error rates.
- CPU, RAM, I/O, and network.
- Connection pools, lock waits, deadlocks, and slow queries.
- Queue depth, consumer lag, and background processing times.
- Cache hit/miss rates, evictions, and hot keys.
- Rate limits, quotas, and vendor errors.
- Saturation and post-load recovery time.

### 11.3. Tuning Rules

When results look anomalous:

1. Identify the saturating job and resource.
2. Verify generators are actually driving full load.
3. Check competing jobs, background tasks, and config changes.
4. Pinpoint whether the bottleneck sits in runners, SUT, or dependencies.
5. Change one variable at a time when isolating root causes.
6. Record the new configuration and rerun comparable profiles.

Never tweak CPU, worker counts, database pools, and arrival rates simultaneously and claim a single change fixed the issue. Keep configuration history for comparisons.

## 12. Scheduling and Orchestrating Concurrent Tests

A solid test schedule balances priority with scarce resources:

- Smoke suites and PR checks can run frequently under small footprints.
- Large regressions can shard and run in parallel if data is isolated.
- Migrations or tests mutating shared schemas usually need locks or dedicated environments.
- Load, stress, and soak tests should reserve dedicated windows if they impact the SUT or dependencies.
- Tests hitting quota-limited sandboxes must cap concurrency.
- New deployments should not occur mid-benchmark unless explicitly part of the test objective.

Schedulers should check capacity availability before launching jobs. When capacity lacks, jobs should wait, route to another pool, or fail cleanly with clear reasons instead of launching and flaking randomly.

For long-running jobs, define safe cancellation rules, state persistence, lock releases, and data cleanup. Never allow hung jobs to hold resources indefinitely.

## 13. Entry, Emergency Stop, and Exit Criteria

### 13.1. Entry Criteria

- Resource budgets and pools confirmed.
- Runners/generators proven adequate via pilot runs.
- SUT at recorded versions and configuration.
- Datasets, accounts, queues, and namespaces prepared.
- Competing jobs scheduled out or isolated.
- Metrics and logs actively collecting.
- Stop thresholds configured to protect environments and dependencies.

### 13.2. Emergency Stop Conditions

Abort execution when:

- Generators or SUT breach dangerous resource ceilings.
- Error rates or latencies exceed defined safety thresholds.
- Shared databases, brokers, or services experience out-of-scope impact.
- Cloud quotas or costs approach caps.
- Real data or wrong-environment accounts are impacted.
- Metrics required to interpret results stop collecting.

### 13.3. Exit Criteria

- Target workloads ran for full planned duration and load levels.
- Actual load generation rates confirmed.
- Post-run data and states verified.
- Generator, SUT, and dependency metrics saved.
- Jobs released all resources and locks.
- Results, limits, and environment discrepancies documented.
- All temporary data cleaned per procedure.

## 14. Common Mistakes

- **Sizing only the SUT while forgetting generators:** saturated generators drive less load than intended.
- **Using virtual user count as the sole proxy:** ignores arrival rate, think time, and request mix.
- **Running every test suite in parallel:** distorts measurements, exhausts database connections, or overwrites data.
- **Splitting resources equally across all jobs:** ignores vastly different footprints among API, UI, batch, and load generators.
- **Omitting headroom:** minor variance destabilizes the entire pool.
- **Monitoring only CPU:** bottlenecks hide in RAM, I/O, networking, databases, brokers, or quotas.
- **Confusing runner limits with SUT limits:** adding runners cannot fix a saturated SUT.
- **Unintentional data sharing:** creates flaky tests and irreproducible results.
- **Failing to measure actual sent load:** trusting tool config even when generators lag behind rate.
- **Lacking schedules and owners:** heavy jobs collide with deployments or other benchmarks.
- **Changing multiple variables simultaneously:** obscures which change improved or degraded metrics.
- **Skipping post-run cleanup:** leftover locks, queues, browsers, and temp data corrupt subsequent runs.

## 15. Capacity Allocation Checklist

- [ ] Load or parallel execution objectives are defined.
- [ ] Generator, runner, and SUT resources are budgeted separately.
- [ ] Inventory covers CPU, RAM, network, I/O, database, broker, cache, quotas, and data.
- [ ] Demand per workload is estimated from profiles and pilots.
- [ ] Requests, targets, limits, and headroom are defined for critical resources.
- [ ] Total allocations never exceed available budget per resource type.
- [ ] Generators are verified capable of driving full target load.
- [ ] Concurrency caps reflect actual resources rather than runner counts alone.
- [ ] Data, accounts, namespaces, and queues are isolated or intentionally shared.
- [ ] Job priorities, schedules, semaphores, and cancellation mechanisms are defined.
- [ ] Separate metrics exist per job and for the SUT.
- [ ] Entry, emergency stop, and exit criteria exist.
- [ ] Results are free from interference by out-of-profile jobs or undocumented environment differences.
- [ ] Post-run resource release and data cleanup procedures exist.

## 16. Capacity Allocation and Verification Flow

~~~mermaid
flowchart TD
    A["Define objectives and workloads"]
    B["Separate generators, runners, SUT, and dependencies"]
    C["Inventory resources and limits"]
    D["Estimate demand per job"]
    E["Subtract overhead and reserve headroom"]
    F["Allocate quotas, pools, schedules, and concurrency"]
    G["Run pilot and measure utilization"]
    H{"Meets target load without interference?"}
    I["Adjust generators, quotas, or schedule"]
    J["Execute official run and collect evidence"]
    K["Clean up resources, review, and update budgets"]
    A --> B --> C --> D --> E --> F --> G --> H
    H -->|No| I --> G
    H -->|Yes| J --> K
    K -. "Workload or platform changes" .-> A
~~~

Sound capacity allocation enables tests to generate accurate workloads, shared jobs to avoid unintended contention, and target systems to be measured under well-defined conditions. When budgets span each resource type with headroom, concurrency caps, isolation mechanisms, and per-job metrics, teams can separate generator bottlenecks from SUT limits, keep results reproducible, and utilize test resources efficiently.
