# Evaluating Total Time, Wait Time, and Cost of Distributed Execution

Running tests across multiple workers can shorten CI/CD feedback time, but increasing worker counts does not always lower time and cost. A suite might finish sooner while consuming more worker-minutes; workers can sit idle due to imbalanced shards; or the entire pipeline can be slowed by queues, environment setup, a shared database, and a single long test that cannot be subdivided.

To evaluate a work distribution plan, measure **end-to-end total time**, **wait time**, **useful execution time**, **worker utilization**, and **resource cost** separately. These metrics answer different questions: how long developers wait, how long resources were occupied, which parts lie on the critical path, and how much each test run costs.

## 1. Model of a Distributed Test Run

In a distributed test run, an orchestrator takes a list of tests or jobs, divides them into work groups, places them in a queue, and assigns them to workers. Each worker prepares its environment, runs its assigned work, collects results, and sends them back to the orchestrator.

A run typically includes these stages:

1. **Queue:** waiting for a CI slot, worker, or required resource.
2. **Provision:** allocating the machine/runner/container, pulling images, and starting processes.
3. **Setup:** checking out source, installing dependencies, preparing databases, fixtures, and test environments.
4. **Execution:** running tests, calling services, waiting on I/O, and performing assertions.
5. **Collection:** gathering reports, logs, traces, screenshots, and artifacts.
6. **Teardown:** stopping browsers, releasing containers, deleting fixtures, and reclaiming workers.
7. **Aggregation:** waiting for required shards to finish and combining results.

Not every pipeline separates all these stages distinctly. Some steps may run in parallel or be cached. When measuring, agree on start and end points to compare runs fairly.

```mermaid
flowchart TD
    A[Receive test suite] --> B[Enqueue jobs]
    B --> C[Provision workers and environments]
    C --> D[Split tests into shards]
    D --> E1[Worker 1]
    D --> E2[Worker 2]
    D --> E3[Worker N]
    E1 --> F[Collect reports and artifacts]
    E2 --> F
    E3 --> F
    F --> G[Aggregate results]
    G --> H[Release resources]
```

Work distribution can occur before workers are provisioned, or the orchestrator can create workers first and send tasks dynamically to a queue. The concrete architecture dictates whether setup time overlaps with execution.

## 2. Distinguishing Types of Time

Do not rely on a single duration number to judge efficiency. A 12-minute pipeline may consist of 4 minutes waiting for a runner, 2 minutes of setup, and 6 minutes running tests. Another pipeline takes 10 minutes yet consumes twice the resources. The two pipelines differ in both experience and cost.

| Metric | Definition | Question Answered |
|---|---|---|
| Wall-clock time | Actual elapsed time from start milestone to end milestone | How long does the user wait? |
| Queue wait | Time a job waits before being assigned a worker/slot | Is runner capacity lacking? |
| Provision time | Time to allocate and initialize a worker | How long does creating the environment take? |
| Setup time | Checkout, dependency install, data seeding, and fixture prep | How much time does preparation take? |
| Execution time | Period the worker spends executing tests | How long do tests and related operations take? |
| Internal wait | Time waiting on network, database, services, locks, polling, or backoff | Where are tests blocked? |
| Collection/teardown | Collecting artifacts and releasing resources | How much extra time does wrapping up a run cost? |
| CPU time | Total CPU time actually consumed | What is the compute workload? |
| Worker-minutes | Total time workers are allocated, summed across all workers | How long were resources held? |

Wall-clock time is the elapsed time along the pipeline's actual timeline. CPU time or total worker-minutes can exceed wall-clock time because multiple workers operate concurrently.

### 2.1. End-to-End Total Time Formula

For a pipeline running stages sequentially:

```text
T_end_to_end =
    T_queue
  + T_provision
  + T_setup
  + T_execution
  + T_collection
  + T_teardown
```

This breakdown serves time budgeting. In real systems, stages can overlap. In that case, you cannot sum durations across all workers to get wall-clock time; measure from timestamps of the pipeline and each stage, then determine which intervals sit on the critical path.

For instance, if 4 workers set up concurrently for 2 minutes, wall-clock setup may be only 2 minutes, yet total setup resource consumption is 8 worker-minutes. If workers set up in parallel with another prep step, overall pipeline wall-clock depends on whichever step finishes last.

### 2.2. Wait Times at Multiple Layers

Wait time is not only pre-run queuing:

- **Queue wait:** job waits for a slot due to concurrency limits or busy runners.
- **Provision wait:** waiting for VMs, containers, browser nodes, or databases to become ready.
- **Dependency wait:** waiting for services, APIs, database connections, or locks.
- **Synchronization wait:** worker waiting at a barrier, for other shards, or a dependent step.
- **Polling wait:** test waiting for asynchronous state to meet a condition.
- **Retry backoff:** application or test waiting before the next attempt.
- **Resource contention:** worker slowed by contention over CPU, RAM, disk, network, or connection pools.
- **Tail wait:** most shards finished, yet the pipeline waits on the final shard.

Distinguishing external queue wait from internal wait inside tests is essential. Adding workers can reduce queue wait while increasing database contention; in that case, execution time and internal wait lengthen instead.

## 3. Measuring Time with Timestamps and Traces

Every job and worker must record timestamps for key milestones. Use synchronized clocks or CI-platform-provided timestamps to compare events across machines. Within a single process, monotonic clocks are suited for measuring elapsed duration because they are unaffected by system clock adjustments.

A minimal milestone set:

| Milestone | Meaning |
|---|---|
| `queued_at` | Job entered the queue |
| `worker_assigned_at` | Orchestrator assigned a worker |
| `worker_ready_at` | Worker ready to accept work |
| `setup_started_at` / `setup_finished_at` | Preparation period |
| `test_started_at` / `test_finished_at` | Test execution period |
| `artifact_upload_started_at` / `artifact_upload_finished_at` | Artifact collection period |
| `worker_released_at` | Resources released |
| `pipeline_finished_at` | Pipeline ended and aggregation completed |

From these milestones, compute:

```text
queue_wait = worker_assigned_at - queued_at
provision_time = worker_ready_at - worker_assigned_at
setup_time = setup_finished_at - setup_started_at
execution_time = test_finished_at - test_started_at
collection_time = artifact_upload_finished_at - artifact_upload_started_at
worker_lifetime = worker_released_at - worker_assigned_at
```

In practice, platforms may define "worker ready" differently. Document metric semantics explicitly so you avoid comparing one runner's queue time against another runner's provision time.

### 3.1. Do Not Sum Parallel Durations Misleadingly

Suppose three workers run concurrently:

| Worker | Start | End | Duration |
|---|---:|---:|---:|
| W1 | 0m | 8m | 8m |
| W2 | 0m | 6m | 6m |
| W3 | 0m | 10m | 10m |

Total worker execution is 24 worker-minutes, but wall-clock execution is 10 minutes because the pipeline waits for the last worker. Summing the three workers' durations and reporting "the suite took 24 minutes" is wrong with respect to user wait time.

Conversely, reporting only 10 minutes hides total resource consumption. Keep both wall-clock time and total worker-minutes.

### 3.2. Measuring Wait Time Inside Tests

For API or UI tests, separate request invocation time, server processing time, and client wait time. For example, a test polling a job for 20 seconds may consume only a few hundred milliseconds of CPU yet still occupy a worker and test slot for 20 seconds.

Also record:

- Wait start time and condition being awaited.
- Number of polling attempts and interval between polls.
- Responses/statuses of individual or representative polls.
- Timeout/deadline and remaining time.
- Retry count, backoff, and retry reason.

Do not treat polling or backoff as free time. Even with low CPU usage, it holds workers, browsers, containers, connections, or service quotas.

## 4. Evaluating Completion Time of a Worker Group

When independent tasks are divided across workers, the group's completion time is when the last worker finishes. This quantity is commonly called the **makespan**.

If worker i receives task set S_i, makespan is:

```text
T_makespan = max_i(sum(duration(task) for task in S_i))
```

This formula assumes each worker executes tasks sequentially, tasks are non-preemptive, and separate setup/queue times are excluded. For dependent tasks, include the critical path of the work graph.

### 4.1. Lower Bound on Makespan

With W identical workers, total work P, and longest task L:

```text
T_makespan >= max(P / W, L)
```

`P / W` is the ideal time under perfect balance. `L` is the lower bound imposed because a single indivisible task cannot finish faster than its own duration.

When dependencies exist between tasks, the length of the critical path is also a lower bound. Adding workers cannot shorten a strictly sequential chain of work.

### 4.2. Example Splitting Tests Across 4 Workers

Suppose a suite has 10 tests with the following historical durations:

| Test | Duration |
|---|---:|
| A | 30 min |
| B | 25 min |
| C | 20 min |
| D | 15 min |
| E | 10 min |
| F | 10 min |
| G | 8 min |
| H | 7 min |
| I | 5 min |
| J | 5 min |
| **Total** | **135 min** |

Splitting nearly evenly by duration:

| Worker | Assigned Tests | Total Duration |
|---|---|---:|
| W1 | A + H | 37 min |
| W2 | B + G | 33 min |
| W3 | C + E + I | 35 min |
| W4 | D + F + J | 30 min |

Makespan is 37 minutes, as W1 finishes last. The ideal lower bound is `max(135 / 4, 30) = 33.75` minutes. This distribution is fairly balanced, and worker utilization over the 37-minute run window is:

```text
utilization = total_work / (worker_count * makespan)
            = 135 / (4 * 37)
            = 91.2%
```

Total worker-minutes are 148. Thirteen worker-minutes are unused for tests during the makespan window, mainly because other workers finish earlier than W1. This figure excludes setup, queue, and teardown.

## 5. Static Sharding vs. Dynamic Scheduling

Two distribution approaches are common:

**Static sharding** partitions the test list into fixed shards upfront. Each worker takes one shard and runs through its assigned work. This is simple, reproducible, and convenient when re-running a single shard. However, if test durations shift or shards are balanced by count rather than duration, workers can finish unevenly.

**Dynamic scheduling** places tasks into a shared queue. Idle workers pull the next task. This usually balances better when task durations vary widely, but requires task claiming, state tracking, and worker-failure handling. If tasks are too small, coordination and startup overhead can outweigh the benefits.

| Criterion | Static Sharding | Dynamic Scheduling |
|---|---|---|
| Assignment method | Grouped before execution | Workers pull work when ready |
| Duration balancing | Depends on partitioning algorithm | Self-balances against remaining queue tasks |
| Reproducibility | Easy to keep shard mapping stable | Requires logging claim order and workers |
| Coordination overhead | Low | Higher |
| Worker dies mid-run | Usually must re-run shard | Unfinished tasks can return to queue if safe |
| Suitable for | Stable suites with relatively uniform durations | Suites with skewed or highly variable durations |

### 5.1. Splitting by Duration Rather Than Test Count

If one shard gets 20 small tests and another gets 5 large tests, equalizing test counts does not produce balanced makespans. Use historical durations by test or class to estimate workload.

A simple heuristic is **Longest Processing Time first (LPT)**:

1. Sort tasks in descending order of estimated duration.
2. Assign the next task to the worker currently having the lowest total expected duration.
3. Update that worker's total duration.
4. Repeat until all tasks are assigned.

LPT usually produces better balance than round-robin or count-based splitting, though historical duration is only an estimate. Tests sensitive to environment, cache, network, or data can vary across runs.

### 5.2. Choosing Task Granularity

Tasks that are too large hurt balancing: a 25-minute test class can tie up a worker until the very end. Tasks that are too small inflate scheduling overhead, fixture setup, browser context creation, and artifact uploads.

Choose an appropriate splitting unit:

- By test method if setup is lightweight and tests are independent.
- By test class if the class shares fixtures or expensive setup.
- By package/module if environment isolation is needed.
- By job/stage if separate dependencies or resource profiles apply.

Do not split tests by breaking isolation or unsafely sharing mutable fixtures. Each task's setup and teardown time must factor into granularity decisions.

## 6. Dependencies and the Critical Path

Not all work can run in parallel. Some steps must finish before others start:

- Build artifacts must finish before integration tests.
- Database migrations must finish before tests accessing the new schema.
- Test environments must be ready before launching tests.
- Shard results must be aggregated before evaluating a release gate.

Model dependencies as a directed acyclic graph (DAG). The **critical path** is the chain of tasks with the largest total duration among dependency paths. Minimum completion time cannot be shorter than the critical path length.

```mermaid
flowchart LR
    A[Build 4m] --> B[Deploy test env 5m]
    B --> C[Integration shard 1 12m]
    B --> D[Integration shard 2 8m]
    B --> E[Integration shard 3 10m]
    C --> F[Aggregate 2m]
    D --> F
    E --> F
    F --> G[Release gate 1m]
```

In the diagram, three shards run in parallel once the environment is ready. Shard 1 is longest and therefore sits on the critical path's execution segment. Adding workers to shard 2 or 3 will not speed up the pipeline while shard 1 still takes 12 minutes. To reduce makespan, optimize tasks on the critical path or split long tasks if possible.

## 7. Queue Wait and Runner Pool Capacity

Queue wait climbs when incoming jobs outpace runner pool throughput, when concurrency limits are low, or when a specific runner type is scarce. Adding workers to an active job will not necessarily fix queue wait for other jobs if the pool has already exhausted capacity.

Monitor:

- Queued jobs and busy workers.
- Queue wait p50, p90, p95, and p99.
- Worker distribution by CPU/RAM/OS type.
- Time workers spend in provisioning.
- Share of jobs held by concurrency limits, quotas, or locks.
- Jobs cancelled or expired while queued.

If queue wait is high while worker utilization is low, there may be scheduling issues, mismatched worker labels, or unprovisioned required resources. If queue wait is high and utilization nears 100%, the pool may lack capacity or demand spiked.

### 7.1. Little's Law as a Reasoning Tool

In a stable system, Little's Law relates average work in the system L, average throughput λ, and average time in system W:

```text
L = λ * W
```

For example, if a runner pool receives an average of 6 jobs per minute and each job stays in the system an average of 2 minutes, the average number of jobs running or waiting is roughly 12. Define measurement scope carefully: if W counts only queue wait, L is jobs in the queue; if W covers both queue and execution, L is total jobs in the system.

Little's Law applies to stable systems over an appropriate observation window. Do not extrapolate long-term capacity from a transient burst window or an unstable system without stating limitations.

## 8. Worker Utilization and Parallel Efficiency

**Worker utilization** measures the fraction of allocated worker time spent doing work counted as useful. Define "useful" consistently: a running test process blocked waiting on a database may count as busy time, yet not CPU time.

A simple formula:

```text
U = useful_worker_time / allocated_worker_time

allocated_worker_time = worker_count * wall_clock_window
```

When workers have differing allocation durations, sum each worker's allocated duration instead of multiplying a fixed worker count by wall-clock time.

Low utilization can result from:

- Imbalanced shards.
- Empty task queues caused by an overly long preceding task.
- Barriers waiting on other workers.
- Repeated setup or teardown per worker.
- Worker starvation due to overly large batch sizes.
- Slow dependencies holding slots without advancing.
- Workers provisioned too early before tasks are ready.

High utilization does not automatically mean efficiency. Workers may be busy retrying continuously, polling aggressively, or reprocessing the same data. Combine utilization with throughput, first-attempt pass rate, wait times, and business outcomes.

### 8.1. Speedup and Parallel Efficiency

Speedup compares sequential runtime against parallel runtime:

```text
Speedup(W) = T_serial / T_parallel(W)

Parallel efficiency(W) = Speedup(W) / W
```

If a suite takes 135 minutes on one worker and 37 minutes on 4 workers:

```text
Speedup(4) = 135 / 37 = 3.65
Efficiency(4) = 3.65 / 4 = 91.2%
```

This reflects time efficiency in a simplified example, ignoring machine differences and setup. As worker counts rise, efficiency typically drops due to setup, scheduling, contention, synchronization, and non-parallelizable work.

### 8.2. Amdahl's Law

If fraction p of work is parallelizable and the remainder must run sequentially, ideal speedup with W workers is bounded by:

```text
Speedup(W) = 1 / ((1 - p) + p / W)
```

For example, if 80% of runtime can be parallelized (`p = 0.8`) and 20% must run sequentially, maximum speedup as workers grow very large is 5x. Adding workers beyond a threshold yields diminishing returns until the sequential portion is reduced.

In CI, sequential portions include builds, migrations, environment deployments, an indivisible long test, report aggregation, or release gates. Optimizing these steps is often more valuable than adding workers indefinitely.

## 9. Measuring the Cost of Distributed Execution

Cost is not just wall-clock time. A faster run may hold more workers, use larger machines, or spin up more supporting environments.

General cost model:

```text
Total cost =
    compute cost
  + storage/artifact cost
  + network/data transfer cost
  + orchestration cost
  + shared service/database cost
  + license or capacity cost
```

With worker i billed at rate r_i per minute over allocated duration b_i:

```text
Compute cost = sum(r_i * b_i)
```

If workers share the same type and rate r:

```text
Compute cost = r * total_worker_minutes
```

Platforms may round billing to whole minutes, charge minimums per job, or enforce quotas rather than linear pricing. Use actual billing metrics rather than estimating solely from duration when such rules apply.

### 9.1. Frequently Overlooked Cost Components

- Provisioned workers waiting on queues or dependencies.
- Container/image pulls, cache misses, and repeated dependency installs.
- Shared browser farms, databases, message brokers, and service environments.
- Snapshots, logs, traces, videos, and screenshots retained too long.
- Artifact uploads/downloads across regions or network boundaries.
- Per-worker, concurrent-session, or test-node licensing.
- Retries re-running tests or jobs that already consumed resources.
- Workers not torn down after failures that continue accruing charges.

Distinguish **allocated cost** from **useful cost**. A worker may consume very little CPU yet still be billed for the entire time the machine is held.

### 9.2. Cost per Run and Cost per Successful Result

Two useful metrics:

```text
Cost per run = total run cost / number of completed runs

Cost per successful run =
    total run cost / number of successful runs
```

Cost per successful run exposes the impact of flaky tests, retries, and job failures. A configuration with low cost per run but a low success rate can be more expensive per reliable CI signal.

When comparing, use the same definition of "successful." Do not count a run passing after retries as equivalent to passing on the first attempt if the organization tracks flaky rates.

## 10. Example Trade-Off Between Time and Cost

Suppose a suite has 135 minutes of sequential work. Identical workers have an illustrative rate of 0.04 currency units per worker-minute. The following table is illustrative and excludes queue, setup, storage, or minimum job charges:

| Configuration | Wall-Clock | Worker-Minutes | Compute Cost | Speedup vs. 1 Worker |
|---|---:|---:|---:|---:|
| 1 worker | 135 min | 135 | 5.40 | 1.00x |
| 4 workers | 37 min | 148 | 5.92 | 3.65x |
| 8 workers | 31 min | 248 | 9.92 | 4.35x |

With 4 workers, runtime drops roughly 72.6% versus sequential execution while compute cost rises about 9.6%. With 8 workers, runtime drops only 6 more minutes compared to 4 workers, yet worker-minutes jump by 100 minutes. The 30-minute longest task caps gains; unless that task can be split, 8 workers cannot push execution below 30 minutes in this model.

This is not a recommendation for a fixed worker count. Real results depend on unit pricing, machine types, setup, queues, contention, and test divisibility. Measure on representative workloads before deciding.

## 11. Resource Contention Increases Time and Cost

When concurrency increases, workers can contend over shared resources:

- Database connection pools, CPU, I/O, and locks.
- API rate limits or sandbox quotas.
- Message broker partition/consumer capacity.
- Browser nodes, GPUs, or display servers.
- Filesystems, download directories, and fixed ports.
- Shared test accounts, fixtures, or mutable data.

The consequence is slower individual tests, more timeouts, and more retries. An 8-worker configuration can rack up higher total worker-minutes without matching throughput gains.

Track metrics across concurrency levels:

| Resource | Metrics |
|---|---|
| CPU | Utilization, throttling, load average |
| Memory | Working set, peak memory, OOM/restarts |
| Disk | IOPS, queue depth, throughput, cache hit rate |
| Network | Latency, throughput, retransmissions |
| Database | Active connections, lock waits, query latency, pool saturation |
| API/service | Request rate, 429/5xx responses, p95/p99 latency |
| Browser | Session count, startup time, crashes, and memory |
| Test data | Conflicts, duplicates, cleanup time, and lock contention |

If adding workers causes test p95 execution time to spike, identify the bottleneck before increasing concurrency further.

## 12. Measuring p50, p95, and p99 Instead of Averages Alone

Averages can hide a handful of very slow tests. In distributed pipelines, tail tests often dictate makespan because the pipeline must wait for the last worker.

- **p50:** half of observations finish within this time or less.
- **p95:** 95% of observations finish within this time or less.
- **p99:** 99% of observations finish within this time or less.

Track:

- Queue wait p50/p95/p99 per runner pool.
- Setup/provision duration per worker type.
- Test duration p50/p95/p99 per test ID.
- Shard completion time and tail wait.
- Artifact upload duration.
- End-to-end pipeline duration.

Do not take the p95 of each stage and sum them to claim that is the end-to-end p95. Quantiles of a sum depend on correlation across stages; compute quantiles directly over complete runs.

## 13. Optimizing Work Distribution

Optimization should start from observed data:

1. Measure a single-worker baseline or current configuration.
2. Break wall-clock down into queue, provision, setup, execution, collection, and teardown.
3. Identify the critical path and longest tasks.
4. Inspect duration distributions to spot imbalanced shards.
5. Increase concurrency step by step, recording wall-clock, worker-minutes, utilization, and error rate.
6. Check contention and retry rates after each step.
7. Pick the configuration meeting time targets at acceptable cost.

### 13.1. Improving Shard Balance

- Use historical durations per test or class.
- Use LPT to assign long tasks first.
- Consider a dynamic queue when durations fluctuate heavily.
- Isolate tests needing special environments so they do not hold shared slots.
- Update estimates after runs instead of reusing stale durations indefinitely.
- Avoid splitting tests with expensive setup into overly tiny tasks.

### 13.2. Reducing Setup Time

- Cache dependencies by lockfile and runtime version.
- Use runner images pre-baked with common dependencies.
- Initialize services once for a test group when isolation remains intact.
- Create fixtures in namespaces and clean up in a controlled manner.
- Upload only necessary artifacts; retain traces/videos per policy.
- Provision workers close to when tasks are ready to reduce idle time.

Caches must be keyed on dependencies, OS, runtime, and affecting configuration. Stale caches can cause hard-to-reproduce test failures; include invalidation and fallback paths.

### 13.3. Reducing Dependency Wait Time

- Use sandbox services or stubs when the goal is not testing real integrations.
- Create dedicated databases or schemas per worker where appropriate.
- Avoid sharing mutable test accounts.
- Size connection pools to match worker counts.
- Wait on events or use backoff polling instead of tight polling loops.
- Set per-dependency timeouts and an overall deadline.

Do not stub dependencies in tests meant to verify real integration. Choose isolation levels per test purpose and maintain a representative integration test set.

## 14. Example Run Report

A good report answers: how long the pipeline took, why it took that time, how many resources it consumed, and whether results are trustworthy.

Summary table example:

| Metric | Illustrative Value |
|---|---:|
| End-to-end wall-clock | 46 min |
| Queue wait | 4 min |
| Provision + setup | 5 min |
| Execution makespan | 32 min |
| Collection + aggregation + teardown | 5 min |
| Worker count | 4 |
| Allocated worker-minutes | 160 |
| Useful worker-minutes | 132 |
| Worker utilization | 82.5% |
| Test reruns | 3 |
| Fail-then-pass | 1 |
| Total compute cost | 6.40 currency units |

Numbers are chosen to illustrate reporting structure; when collecting real metrics, confirm whether stages overlap. If 4 minutes of queuing happened before workers were allocated, they are outside worker-minutes. If workers were already allocated while waiting on dependencies, that period may still count toward allocated worker-minutes.

A useful conclusion highlights the dominant factor. For example: "Queue took 4 minutes; execution makespan was 32 minutes; W1 had 9 minutes idle due to shard skew; database lock waits rose at 4 workers." That conclusion guides concrete actions far better than "pipeline is slow."

## 15. Choosing Worker Counts by Goal

No single worker count fits every workload. Identify the priority goal:

| Goal | Configuration Approach |
|---|---|
| Fast pull request feedback | Increase workers until critical path, queuing, or contention becomes the limit |
| Minimize cost | Choose concurrency with low cost per successful run while staying within SLA |
| Data-heavy nightly runs | Prioritize throughput while staying within quotas and retry budgets |
| Heavy database-dependent tests | Cap workers by connection/lock capacity |
| Heavy UI/browser tests | Cap by RAM, browser sessions, and display capacity |
| Release gate | Prioritize reliability, complete artifacts, and first-attempt results |

Operational thresholds can be set such as:

- End-to-end p95 stays within SLA.
- Queue wait p95 remains below a limit.
- Worker utilization falls inside a target band.
- Error/timeout and fail-then-pass rates do not climb with concurrency.
- Cost per successful run stays within budget.

Thresholds must reflect real data and product goals. Do not push utilization to 100% at all costs: a pool with zero headroom can suffer severe queue wait spikes during load bursts.

## 16. Common Pitfalls and How to Avoid Them

| Pitfall | Consequence | Prevention |
|---|---|---|
| Measuring only wall-clock | Unknown resource consumption | Also measure worker-minutes and cost |
| Summing all worker durations as wall-clock | Misjudges user wait time | Use makespan and end-to-end timestamps |
| Splitting shards by test count | Large duration skew across workers | Split by historical duration |
| Raising workers without measuring contention | Slower tests, more timeouts and retries | Scale concurrency incrementally, watch dependencies |
| Ignoring queue wait | Confuses runner shortage with slow tests | Separate queue from execution |
| Ignoring setup/teardown time | Overestimates speedup | Account for full worker lifecycle |
| Looking only at average durations | Misses tail shards | Track p95/p99 and makespan |
| Treating idle workers as pure waste | May miss barriers or critical path | Classify idle by skew, dependency, or scheduling |
| Optimizing only compute cost | Overlooks database, storage, licenses, and retries | Calculate total run cost |
| Using unversioned caches | Non-reproducible results | Pin cache keys and support invalidation |
| Sharing data across all tests | Conflicts, locks, and duplicate side effects | Namespace and isolate fixtures per worker/run |
| Treating pass-after-rerun as clean pass | Masks flakiness and regressions | Preserve first-attempt results and attempt history |

## 17. Workflow for Evaluating a Distributed Approach

1. **Define the workload.** List tests/jobs, dependencies, durations, and resource profiles.
2. **Measure baseline.** Collect wall-clock, queue, setup, execution, collection, worker-minutes, and cost.
3. **Model dependencies.** Identify independent tasks, DAGs, and the critical path.
4. **Select distribution strategy.** Static shards, LPT, or dynamic queue matching workload traits.
5. **Test concurrency steps.** Start from current configuration and scale in increments.
6. **Collect per-worker metrics.** Start/end, idle, busy, wait reasons, resource utilization, and test results.
7. **Compute efficiency.** Makespan, speedup, efficiency, utilization, worker-minutes, and cost per successful run.
8. **Verify quality.** First-attempt passes, retries, duplicate data, flaky rate, and artifact completeness.
9. **Pinpoint bottlenecks.** Queue, long tasks, setup, dependency contention, or aggregation.
10. **Select configuration.** Balance SLA, reliability, and budget; save configuration alongside metrics for future comparison.

## 18. Wait Time and Cost Measurement Checklist

**Timing and Tracing**

- [ ] Timestamps exist for queue, provision, setup, execution, collection, and teardown.
- [ ] Wall-clock start and end milestones are clearly defined.
- [ ] Queue wait is separated from internal wait inside tests.
- [ ] Per-worker test durations and shard completion times are recorded.
- [ ] p50/p95/p99 exist for queues, tests, and pipelines.
- [ ] Data is sufficient to identify the critical path and tail worker.

**Distribution and Worker Utilization**

- [ ] Shards are balanced by estimated duration.
- [ ] Static or dynamic scheduling is intentionally chosen.
- [ ] Worker busy time, idle time, and wait reasons are recorded.
- [ ] Utilization, speedup, and parallel efficiency are calculated.
- [ ] CPU, RAM, disk, network, database, and browser capacities are monitored.
- [ ] Test data and fixtures are isolated across workers.

**Cost and Reliability**

- [ ] Total worker-minutes are tracked per resource type.
- [ ] Cost accounts for setup, idle allocation, artifacts, network, and shared services where possible.
- [ ] Cost per run and cost per successful run are measured.
- [ ] Retries and job failures are included in cost.
- [ ] First-attempt failures and fail-then-pass outcomes are kept separate.
- [ ] Concurrency settings are chosen based on SLAs and budgets backed by metrics.

Evaluating distributed execution requires looking simultaneously at user wait time, total resources held, and result quality. Wall-clock tells when the pipeline finishes; makespan and the critical path show which work dictates time; queue and internal wait pinpoint where execution is blocked; worker-minutes and cost reveal resource burn. Measuring these pieces separately lets teams pick sharding strategies and worker counts backed by data—improving feedback times while keeping cost and reproducibility under control.
