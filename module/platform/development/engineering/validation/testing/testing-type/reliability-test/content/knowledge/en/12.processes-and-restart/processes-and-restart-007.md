# Restart Loops and the Impact of Multiple Processes Starting Simultaneously

A process can start up cleanly when running alone yet fail when the entire system starts together. When databases, caches, message brokers, workers, and APIs restart nearly simultaneously, they may all reconnect, run migrations, load caches, recover queues, and execute health checks at once. The startup load spike overloads dependencies that are not yet ready; dependent processes time out and get restarted; the next restart wave generates even more load. An initial incident can turn into a prolonged restart loop or startup storm.

A restart loop is a state where a process repeatedly exits or is restarted by the system without reaching stable serving condition. A startup storm is a phenomenon where multiple processes or instances start concurrently and contend for CPU, memory, I/O, network, connections, locks, or dependencies within a short window. Both phenomena can amplify each other: restart loops increase startup counts; startup storms make each startup less likely to succeed.

This lesson belongs to the `VALIDATION_TESTING_TYPE_RELIABILITY_TEST` module, focusing on SLIs/SLOs, long-duration testing, fault injection, failover, and post-failure recovery. Within the Processes and Restart chapter, it explains how to analyze restart loops, identify why processes exit, measure the impact of simultaneous startups, design startups with backoff/jitter and concurrency limits, and verify readiness, data, dependencies, and recoverability using operational metrics.

## 1. Distinguishing Restart Loops and Startup Storms

The two concepts are related yet describe distinct problems.

| Phenomenon | Symptoms | Consequences |
|---|---|---|
| Restart loop | A process/instance starts, fails, then exits or restarts repeatedly | Fails to reach readiness, rising restart count, repetitive logs |
| Startup storm | Multiple processes/instances start simultaneously | Bursts across CPU, I/O, connections, and dependencies |
| Dependency startup race | Process depends on a service not yet ready | Startup timeouts, rapid retries, or premature exits |
| Cascading restart | Failure in one dependency causes multiple consumers to restart one after another | Blast radius spreads across the dependency graph |
| Probe-induced crash loop | Probe marks an unready process unhealthy and restarts it | Startup gets cut off before completion |
| Boot-time resource exhaustion | Multiple processes simultaneously load data/caches or open connections | OOMs, throttling, disk saturation, or connection rejections |

A process can loop through restarts without any startup storm—for example, due to a bad configuration or missing secret. Multiple processes can also trigger a startup storm yet eventually recover, albeit with extended time to readiness. Testing must identify the exact mechanism rather than lumping every restart into one generic error.

### 1.1. Self-Terminating vs. Supervisor-Triggered Restarts

A process may exit on its own due to initialization errors, uncaught exceptions, panics, bad configuration, missing files, or unavailable dependencies. A supervisor/orchestrator may also stop and recreate processes on health check failures, container OOM kills, node drains, or deployment changes.

These two sources leave different traces. Collect exit codes/signals, termination reasons, restart policies, probe outcomes, supervisor events, process start times, and final logs before exit. Looking solely at restart count is insufficient to conclude a process crashed due to a bug.

### 1.2. Restart Loops Can Resolve or Persist

Some processes fail transiently and start successfully once dependencies recover. Others always fail due to deterministic errors such as misconfiguration, schema mismatch, or missing permissions. Some processes succeed only after multiple retries, yet an external restart policy resets retry state and forces them to start over from scratch.

Testing must measure restart counts, intervals between attempts, time to readiness, and the cause of each exit. Distinguish internal process retries from the supervisor spawning new processes; two nested retry layers can make recovery times unpredictable.

## 2. Startup Lifecycle of a Process

A service typically progresses through several steps before accepting traffic:

1. Supervisor creates the process/container.
2. Runtime loads binaries, libraries, and configuration.
3. Process validates environment variables, secrets, certificates, and file mounts.
4. Process initializes thread pools, connection pools, and telemetry.
5. Process connects to dependencies such as databases, caches, or brokers.
6. Process checks schema/version and recovers local state.
7. Process loads caches or synchronizes required data.
8. Process registers membership, leases, or consumer subscriptions if applicable.
9. Readiness passes and traffic is routed to the process.

Not every service requires every step. Exact ordering and completion criteria must be defined per service contract.

### 2.1. Successful Startup Differs From a Live Process

A process can be running yet unready. For instance, an API has opened its HTTP port while the database connection pool holds no valid connections; a worker is running without partition assignments; a cache node has started without finishing essential data loading.

Separate states:

- `STARTING`: process is performing initialization.
- `INITIALIZED`: configuration and local components loaded.
- `DEPENDENCIES_READY`: mandatory dependencies satisfy contract.
- `RECOVERING`: recovering state, replaying logs, or warming caches.
- `READY`: capable of accepting the defined workload class.
- `DEGRADED`: partially serving while some capabilities are unmet.
- `STOPPING`: stopped accepting new work and handling in-flight work.

Readiness must bind to capabilities. A service may be ready for reads while not yet ready for writes; if so, separate routing and SLIs instead of relying on an ambiguous `healthy` boolean.

### 2.2. Startup Probes, Liveness, and Readiness

- **Startup probe** grants the process an initial startup window before liveness checks apply in full.
- **Liveness probe** answers whether the process needs restarting to escape a non-progressing state.
- **Readiness probe** answers whether the process should receive new traffic/work.

If liveness checks external dependencies, a briefly slow database can restart entire fleets of APIs even though processes are functioning. Those APIs then all restart together and pile more load onto the struggling database. Readiness is usually more appropriate to pull an instance out of traffic when dependencies are unready; liveness should focus on internal process progress.

### 2.3. Startup Timeouts Must Reflect Real Initialization Time

An overly short startup timeout kills processes still performing valid recovery. An overly long timeout delays detection of deterministic errors. Measure startup duration distributions across cold/warm starts, data sizes, node types, and dependency states; choose budgets with explicit timeout criteria.

Never increase timeouts merely to mask a deadlocked process. If a process fails to progress, use phase telemetry, progress markers, and watchdogs to distinguish slow startup from a hung startup.

## 3. Dependency Startup Races and Startup Ordering

A service typically depends on multiple components. For example, an API needs secrets/configs, a database, and a cache; a worker needs a broker, database, and lease authority. If a process starts before its dependencies, it may fail or spam connection requests.

A simple dependency graph:

```mermaid
flowchart TD
    S[Secrets and config] --> D[Database]
    S --> B[Message broker]
    D --> A[API service]
    B --> W[Worker]
    D --> W
    A --> G[Gateway receives traffic]
    W --> Q[Queue processed]
```

The graph illustrates logical dependency relationships, though it does not necessarily require starting the entire system sequentially. Many components can start concurrently given bounded retries, proper readiness, and load kept within capacity.

### 3.1. Bounded Wait-for-Dependency

A process may wait for mandatory dependencies before marking itself ready. Waiting must use deadlines, backoff, and error classification. Never use an infinite connect loop with a tiny fixed delay.

Example pseudocode:

```text
deadline = monotonic_now() + startup_budget
attempt = 0

while monotonic_now() < deadline:
    result = probe_required_dependency()
    if result.ready:
        initialize_dependent_component()
        break

    delay = min(max_delay, base_delay * 2^attempt)
    wait(random_between(0, delay))
    attempt += 1
else:
    report_startup_timeout(dependency, last_error)
    exit_with_classified_reason()
```

This pseudocode is illustrative. Deadlines should use a monotonic clock; backoff must be bounded and jittered. Config/credential errors generally should not be retried like transient network glitches.

### 3.2. Dependency Readiness and Dependency Liveness

A dependency may be alive yet unready for workload. A database process may open a port during log recovery; a broker may accept connections before completing leader election; a cache may answer pings before loading state.

Probes should test required capabilities while avoiding heavy queries or circular dependencies. If API readiness calls a worker endpoint while the worker waits for the API, the system can create a startup deadlock.

### 3.3. Optional Dependencies and Degraded Mode

Not every dependency must block startup. If analytics or recommendations are unavailable while the core API can still serve, the service can enter `DEGRADED` and bypass optional capabilities per policy.

Explicitly define:

- Which dependencies are mandatory for reads/writes or individual endpoints.
- Which capabilities can be disabled temporarily.
- Time bounds and maximum staleness limits for fallbacks.
- When degraded mode is no longer safe and must fail closed.
- Whether readiness/routing reflects actual capabilities.

## 4. Why Multiple Processes Starting Together Cause Overload

When multiple processes start simultaneously, they consume far more than CPU for application code. Startup typically generates bursts across multiple layers:

- Reading binaries, image layers, configs, secrets, and certificates.
- Loading large files, indexes, models, or cache snapshots.
- JIT compilation, class loading, and runtime initialization.
- Opening connections to databases, brokers, caches, and control planes.
- Authentication/TLS handshakes and DNS resolution.
- Running migrations, schema checks, leader elections, or consumer rebalances.
- Initializing thread pools, timers, telemetry exporters, and background jobs.
- Replaying queues, WALs, or local journals.
- Concentrating health checks and readiness probes.

A newly restarted node may take extra traffic from an autoscaler while older nodes are still retrying dependencies. If all act simultaneously, resources suffer contention and startup duration stretches. Slow startups cause orchestrators to restart additional processes, creating an amplification loop.

### 4.1. Thundering Herd

A thundering herd occurs when many clients/processes react to one event and simultaneously hit the same resource. For example, a database recovers and 200 application instances open connections at once; a cache key expires causing multiple workers to reload it; a new broker leader is elected causing many consumers to rebalance together.

Symptoms:

- Sudden spikes in connection creation or authentication rates.
- Simultaneous surges in CPU, disk I/O, network, and queue depth.
- Dependency latency spiking immediately after readiness flips healthy.
- Retry counts and timeouts scaling with instance count.
- Later-starting processes exhibiting longer startup durations than early ones.
- Autoscaler adding instances while the dependency is already overloaded.

### 4.2. Cascading Restarts

A slow dependency can make consumers time out. If liveness probes treat dependency timeouts as dead processes, consumers get restarted. New consumers open fresh connections/retries and weaken the dependency further. Failure ripples down the dependency graph.

To investigate cascading restarts, trace event ordering between dependencies and consumers. If multiple services restart following one dependency failure, determine whether restarts are root causes or secondary reactions. Disabling a probe or bumping timeouts may hide symptoms without resolving capacity or retry storms.

### 4.3. Startup Resource Contention

Startup storms can cause:

- Increased CPU throttling and run-queue depth.
- Memory pressure, page faults, and OOM kills.
- Slow disk queues, image extraction, and log replay.
- File descriptor/socket exhaustion.
- Hitting database session/connection limits.
- Prolonged broker rebalances or leader elections.
- Lock contention on migrations/schema initialization.
- Backlogs of DNS/control-plane requests.

Measure at both process level and node/dependency level. A process can be OOM-killed due to rising total node memory even when its individual usage sits below its limit.

## 5. Restart Policies and Backoff

Supervisors/orchestrators typically offer restart policies: always restart, restart on non-zero exit codes, or never auto-restart. Policies must suit the process type and failure mode.

### 5.1. Restart Policies Do Not Replace Error Handling

Restarts help when a process crashes or gets wedged in an unrecoverable state. However, repeatedly restarting a deterministic config error makes no progress. If a process exits over a transient dependency outage, restart policies can help only when paired with retry/backoff and readiness.

Classify exit reasons:

- Incompatible config/credentials/schemas: typically halt with explicit errors and await fixes.
- Temporarily unavailable dependencies: retry with deadlines or let the supervisor restart with backoff.
- Unexpected process crashes: rate-limited/capped restarts while preserving crash evidence.
- OOM/resource limits: address capacity or leaks; restarting alone will likely repeat.
- Intentional shutdowns/deployments: must not be misclassified as crashes.

### 5.2. Exponential Backoff

Backoff increases wait intervals between attempts to avoid overly rapid retries. A basic form:

\[
delay_n = min(maxDelay, baseDelay \times 2^n)
\]

If every process uses the same base without jitter, they continue retrying in lockstep. Adding jitter spreads retry timestamps out.

### 5.3. Jitter

Full jitter picks a random delay between 0 and the current backoff cap. Equal jitter or decorrelated jitter are alternatives. Choose based on semantics and observed retry load; never add arbitrary random delays without an overall bound.

Example pseudocode:

```text
cap = min(max_delay, base_delay * 2^attempt)
sleep_for = random_between(0, cap)
wait(sleep_for)
```

When tests must be reproducible, save random seeds and schedules. In production, seeds should avoid cross-instance synchronization; in deterministic tests, seeds can be fixed for replay.

### 5.4. Resetting Backoff at the Right Time

Some supervisors reset backoff once a process stays running steadily; if reset as soon as the process opens a port before becoming ready, restart loops can continue with tiny delays. Base reset conditions on readiness/stability windows rather than a few seconds of process existence.

### 5.5. Capping Total Retry Budgets

Retries across layers can multiply. For example, supervisor restarts processes, process retries dependencies, drivers retry connections, and request handlers retry queries. Every layer needs explicit deadlines/budgets; total attempts and elapsed time must not exceed allowable limits. Record attempt IDs and reasons so one logical operation is not confused with multiple attempts.

## 6. Coordinating Startups and Limiting Concurrency

Processes do not always have to start strictly sequentially. The goal is spreading startup load within capacity limits while ensuring mandatory dependencies are ready before consumers rely on them.

### 6.1. Staggered Startup

Staggered startup spreads startup timings across instances. Techniques include:

- Small-batch rollouts.
- Bounded max unavailable / max surge.
- Startup delays with jitter.
- Queues or semaphores capping concurrent warm-ups.
- Rate limits on connection creation, migrations, and cache loading.
- Progressive load warm-up rather than exposing full capacity instantly.

Staggering lowers bursts yet lengthens total cluster readiness time. Balance against RTO and spare capacity.

### 6.2. Per-Work-Type Concurrency Limits

Do not cap only process counts. One process can open many connections, run multiple migrations, or load caches in parallel. Separate budgets for:

- Process/container startup.
- Database connection creation.
- Schema migration/initialization.
- Cache/model warm-up.
- Queue replay/consumer catch-up.
- Background reconciliation.

A per-instance semaphore does not enforce a global limit across hundreds of instances. Use global coordinators/rate limits or capacity partitioning when dependencies have cluster-wide ceilings.

### 6.3. Autoscaling During Dependency Degradation

Autoscalers driven by queue depth or CPU may add instances when a dependency slows down. That launches more processes and opens more connections, weakening the dependency further.

Testing must verify scaling policies enforce max replicas, scale-up stabilization, connection budgets, and dependency saturation signals. Decouple frontend and worker scaling, or throttle consumer concurrency when brokers/databases slow down.

### 6.4. Rollout Batches and Capacity Headroom

When restarting an entire cluster, maintaining full capacity is not always possible. When restarting in batches, surviving instances absorb higher load. Before starting, verify CPU, memory, connection, and throughput headroom; if surviving capacity cannot serve the workload, reduce batch sizes or shed/limit load.

## 7. State Initialization, Migrations, and Singleton Tasks

Multiple instances starting simultaneously might all attempt migrations, index creation, data seeding, or cache rebuilds. Certain tasks must execute once per release/cluster, not once per process.

### 7.1. Contending Migrations

If multiple instances detect an old schema version and run migrations concurrently, they can fight for locks, issue duplicate DDL, or overload the database. Design requirements:

- Migration runner with clear ownership or fenced locks/leases.
- Idempotent migrations wherever possible.
- Persisted schema version and migration status.
- Timeouts and recovery if a process dies mid-migration.
- Schema compatibility between old/new versions during rollouts.
- Migration status verification before the application admits traffic.

Never use an in-memory boolean inside each process to guarantee cluster-wide single execution of migrations.

### 7.2. Singleton Jobs and Leader Election

Tasks like compaction, seeding, or index rebuilding may require a single owner. Use an appropriate coordinator/lease and resource-side fencing so stale processes cannot keep writing after lease expiry. When processes restart, verify stale leases release/expire and new jobs continue safely.

### 7.3. Idempotent Initialization

Initialization may re-execute after crashes. Steps should be safe to repeat: create resources via upserts/conditional creates, verify versions before migrating, persist completion markers, and handle partial state. Idempotency does not mean ignoring errors; verify actual outcomes from prior runs.

### 7.4. Cache Warm-Up and State Replay

If many instances load full datasets simultaneously, databases/object stores can suffer bursts. Warm caches by shard, cap concurrency, use snapshots, or lazy-load. Distinguish cache warm-up mandatory for readiness from performance-optimization warm-up; do not block the entire service over optional caches not yet full.

## 8. Graceful Shutdown and Safe Restarts

Restarts involve more than startup. Unsafe shutdowns can lose messages, transactions, or recoverable state.

A typical graceful shutdown sequence:

1. Mark the instance unable to accept new traffic (readiness false).
2. Stop fetching new messages/jobs.
3. Wait for in-flight requests within the grace period.
4. Commit or roll back transactions per contract.
5. ACK/negative-ACK messages per semantics.
6. Flush required telemetry/logs.
7. Release leases/locks and close connection pools.
8. Exit the process before the termination deadline.

If the grace period is too short, the supervisor may kill the process mid-transaction. If too long, rollouts or failovers stall. Measure shutdown durations and handle intentional force kills.

### 8.1. Signals and Process Trees

In supervised environments, main processes may spawn child processes. During restarts, verify which signals are sent, whether child processes receive them, and whether process groups are cleaned up. Orphan processes left running can continue holding ports, locks, or connections, causing replacement instances to fail startup.

### 8.2. In-Flight Requests and Messages

Tests must hold active requests or messages at shutdown time, then inspect post-restart outcomes. A message may be ACKed only when side effects are durable per contract; if a crash occurs before ACK, redelivery must be handled idempotently. A client timeout does not prove a transaction rolled back.

## 9. Designing Restart Loop Test Scenarios

Every test must specify restart cause, stop conditions, and oracles. Use isolated environments with run IDs and test data.

### 9.1. Process Exiting Due to Deterministic Errors

Inject an intentionally invalid config or missing startup dependency. Verify the process reports clear errors, the restart policy does not create an unbounded loop, and alerts distinguish configuration failures from dependency outages.

### 9.2. Slow or Unavailable Dependencies

Make a dependency return timeouts/connection-refused during a window. Observe the process waiting with backoff/deadlines, readiness staying false, and liveness not triggering mass restarts while the process progresses. Once the dependency recovers, the process must resume and achieve readiness.

### 9.3. Overly Sensitive Liveness Probes

Inject latency/CPU pressure during startup. Verify probes do not restart the process before a reasonable startup budget expires. At the same time, ensure probes still catch genuinely hung processes once past the startup phase.

### 9.4. Crash After Creating Partial State

Crash the process after creating resources or writing partial markers before initialization completes. Restart the process and verify initialization is idempotent, partial state reconciles, and no duplicates or skipped steps occur.

### 9.5. Premature Backoff Reset

Allow the process to start just long enough for liveness to pass without reaching readiness, then crash it. Verify restart backoff does not reset prematurely and does not create rapid restart cadences.

## 10. Designing Simultaneous Startup Test Scenarios

Startup storm tests must generate representative process counts and concurrency while bounding blast radius.

### 10.1. Baseline

Before restarting:

- Record process/instance counts and readiness states.
- Record dependency topology, connection/session counts, and capacity limits.
- Record CPU, memory, disk I/O, network, queue depth, and request latency.
- Record pool sizes, cache states, migration versions, and consumer lag.
- Run baseline workload and check data markers.

### 10.2. Controlled Simultaneous Restarts

Select a test group of instances, stop/restart per the defined profile, and observe startup events. Never impact all production nodes. Step concurrency upward to map the capacity envelope—for example 1, 2, 4, 8, then scaling within budget; this is an experimental progression, not a default threshold.

### 10.3. Observing Dependencies and Processes

Measure connections created per second, retries, queued requests, migration lock waits, cache queries, queue replays, and readiness time per instance. Check whether dependencies saturate before processes reach ready.

### 10.4. Checking Autoscalers and Rollout Controllers

Inject simultaneous multi-instance restarts or node drains. Verify rollout batches, max surge/unavailable, backoff, autoscaling, and connection budgets coordinate properly. If controllers keep spawning instances while dependencies are overloaded, stabilization or caps are required.

### 10.5. Measuring Stable Recovery

Do not stop measuring as soon as ready process counts hit target. Monitor a stability window to confirm CPU/I/O, connection rates, queue lag, error rates, and latency return within thresholds. A cluster with enough ready instances whose database remains saturated has not recovered.

## 11. Failure Mode and Evidence Matrix

| Scenario | What to Verify | Evidence |
|---|---|---|
| Invalid config | Process fails explicitly, no infinite restarts | Exit reason, restart count, config error, and alert |
| Dependency unavailable | Retries bounded by deadline/backoff, readiness false | Attempt timeline, dependency errors, readiness state |
| Dependency recovers | Process reaches ready without looping restarts | First success, restart count, startup duration |
| Overly sensitive liveness | Startup not killed before budget | Probe events, startup phase, and termination reason |
| Concurrent multi-process boot | Dependencies suffer no connection storm | Connection rate, sessions, queue, and DB latency |
| Migration contention | Only valid owner runs migrations | Lock owner, schema version, migration history |
| Cache warm-up storm | Source load and concurrency stay in budget | Cache misses, rebuild count, source QPS |
| Concurrent queue replay | Consumer catch-up does not overload broker/DB | Consumer lag, rebalances, processing rate |
| Process crash mid-init | Safe restart and idempotent initialization | State markers, duplicate resources, and recovery logs |
| Graceful shutdown timeout | In-flight work neither lost nor duplicated per contract | Signals, drain duration, transaction/message markers |
| Autoscale during dependency outage | Load not amplified while dependency saturated | Replica count, scaling events, dependency saturation |
| Repeated restarts | No leaks or abnormal restart cadences | FD/socket/thread/memory trends and restart timeline |

## 12. SLIs/SLOs and Metrics to Monitor

Metrics should cover startup, dependencies, process lifecycles, and user journeys.

| Group | Metrics/Events | Question |
|---|---|---|
| Process lifecycle | Start count, restart count, exit reason, uptime | Are processes stable or looping? |
| Startup | Startup duration, phase durations, time to readiness | Which step slows down startup? |
| Probes | Startup/liveness/readiness results and failure counts | Do probes reflect actual state? |
| Dependencies | Connect latency, error rate, retry count, readiness | Are dependencies experiencing bursts or overload? |
| Resources | CPU throttling, memory/OOM, disk queue, FD/sockets | Does startup exhaust resources? |
| Connections | Creation rate, active sessions, acquire wait | Is there a connection storm? |
| Initialization | Migration duration, lock wait, cache warm-up, replay | Which startup tasks cause contention? |
| Workload | Request success, p95/p99 latency, queue age | Are users impacted? |
| Recovery | First success, stable recovery, backlog drain | When does the service genuinely recover? |
| Data correctness | Missing/duplicate markers, versions, unresolved operations | Did restarts corrupt data? |

### 12.1. Startup Time and Recovery Time

Measure separately:

\[
T_{startup} = t_{ready} - t_{process\_start}
\]

\[
T_{recovery} = t_{stable\_user\_success} - t_{first\_impact}
\]

Startup duration of a single process does not equal service RTO. An instance can become ready quickly yet need extra time for full capacity, queue draining, and steady user journeys.

### 12.2. Restart Rate and Restart Amplification

Track restarts per instance and cluster-wide over a window. If a dependency outage causes each instance to restart multiple times, total process starts can multiply well beyond the original instance count.

A simple descriptive ratio can be:

\[
Restart\ amplification = \frac{Total\ process\ starts\ during\ incident}{Affected\ instances}
\]

This metric describes repetition intensity, not root cause analysis. State the incident window explicitly and count pre-/post-incident process starts if retries occurred.

### 12.3. SLIs/SLOs by Capability

An API may reach readiness while some endpoints still fail due to an optional dependency. Define SLIs per user journey or protected capability. For example, read availability, write availability, message processing success, and recovery duration may have separate targets.

## 13. Example: 100 Workers Starting Together After a Broker Restart

Suppose a system has 100 workers, each opening 4 connections to the broker and database before consuming partitions. A broker restart drops existing connections. When the broker becomes ready, all 100 workers reconnect, authenticate, subscribe, and rebalance at once.

If every worker retries immediately, the broker receives a burst of 100 simultaneous reconnects, the database receives initialization queries, and the consumer group rebalances continuously. Some workers time out, get restarted by supervisors, and trigger another wave of reconnects. The service may delay backlog processing long after the broker is up.

### 13.1. Test Design

1. Provision an isolated test broker/database and marked queues.
2. Start 100 workers with current concurrency settings.
3. Record baseline connections, subscriptions, consumer lag, and processing rates.
4. Restart the broker while workload is running.
5. Observe reconnect bursts, rebalances, worker restarts, and database load.
6. Reconcile acknowledged messages, redelivered messages, and side effects.
7. Measure time until consumer group stabilizes and backlog drains.

### 13.2. Testing Burst Mitigation

Rerun the exact workload with startup jitter, bounded concurrent reconnects, and backoff. Compare connection creation rates, broker CPU, rebalance counts, worker restart counts, queue age, and user-facing recovery.

Do not judge only by ready worker count. A worker can be ready without partition assignments; a consumer group can report stable while backlog still grows faster than processing throughput.

### 13.3. Pass Criteria

- No prolonged restart loop.
- Reconnect rates stay within capacity budgets.
- Consumer group stops thrashing rebalances.
- Acknowledged messages are never lost; duplicate side effects are prevented per contract.
- Queue age and backlog drop within thresholds within target RTO.
- Workers achieve genuine readiness and processing capability.
- No orphaned connections, threads, or subscriptions remain after cleanup.

## 14. Example: Multiple APIs Starting Together After a Database Restart

A cluster has 30 API instances, each with a max pool of 15 connections. The database enforces a connection cap shared with workers and admin tools. When the database restarts, all APIs reopen pools concurrently.

If each instance immediately opens 15 connections, the cluster can request up to 450 new connections before even counting workers. A freshly recovered database may lack CPU to handle authentication alongside warm-up queries.

### 14.1. Configuration Checks

- Cluster-wide total max pool size.
- Min idle and pool initialization behavior.
- Connection creation concurrency per instance.
- Retry/backoff/jitter.
- Acquire timeouts and request deadlines.
- Readiness behavior when database is unready.
- Autoscaler/rollout behavior during outages.

### 14.2. Scenario

1. Bring the API cluster to steady load and record connection baselines.
2. Restart the database in the test environment.
3. Sustain request workload per the defined profile.
4. Record stale/evicted pool connections, connection creations, and DB sessions.
5. Once database is ready, measure pool warm-up rate and first successful request.
6. Verify transaction markers, duplicates, and error budget.
7. Compare against staggered startup and reconnect limit configurations.

### 14.3. Interpretation

If the database is ready in 20 seconds while API requests stabilize only after 90 seconds, user-facing RTO is not 20 seconds. Analyze whether the remaining delay came from pool warm-up, retry storms, queues, capacity, or probes. If some instances turned ready prematurely and errored on incoming traffic, adjust the readiness contract.

## 15. Process for Testing and Investigating Restart Loops

1. **Identify processes and owners:** service, supervisor/orchestrator, instance counts, and restart policy.
2. **Map dependency graph:** mandatory/optional dependencies, readiness, and capacity limits.
3. **Measure baseline:** startup phases, resources, connections, queues, workload, and SLIs.
4. **Collect exit evidence:** exit codes/signals, probe events, OOMs, final logs, and supervisor events.
5. **Classify restarts:** process crashes, probe restarts, deployments, node failures, or dependency timeouts.
6. **Inject single faults:** dependency outages, startup delays, resource pressure, or process crashes.
7. **Create startup concurrency:** restart in batches or simultaneously within test scope.
8. **Observe backoff/jitter:** retry rates, restart cadences, and dependency load.
9. **Verify state initialization:** migrations, caches, queue replays, leases, and idempotency.
10. **Measure recovery:** readiness, first user success, stable window, RTO/RPO, and backlog drain.
11. **Clean up:** remove faults, stop child processes, delete fixtures, and verify resource baselines.
12. **Report:** timeline, root causes, SLIs/SLOs, evidence, and action items.

Overall flow:

```mermaid
flowchart TD
    A[Restart loop or startup storm] --> B[Collect exit reasons and dependency graph]
    B --> C[Measure process/resource/SLI baseline]
    C --> D[Inject faults and coordinate startup]
    D --> E[Observe retries, backoff, probes, and dependency load]
    E --> F[Verify state initialization and data correctness]
    F --> G[Measure readiness and user-facing recovery]
    G --> H{Stable within targets?}
    H -->|No| I[Classify root cause and adjust]
    I --> C
    H -->|Yes| J[Clean up, reconcile, and preserve evidence]
```

## 16. Common Mistakes

- **Using liveness to check dependencies:** slow dependencies trigger unnecessary mass restarts.
- **Marking ready on open port alone:** processes may still be incapable of handling real workloads.
- **Infinite retries with fixed delays:** processes synchronize retries and create thundering herds.
- **Backoff without jitter:** instances keep retrying in lockstep.
- **Resetting backoff too early:** unstable processes revert to rapid restart loops.
- **Uncapped startup concurrency:** databases, brokers, or caches overload at boot.
- **Every process running migrations:** lock contention and schema races.
- **Autoscaling while dependencies are saturated:** spawns even more consumers and connections against struggling dependencies.
- **Failing to separate config errors from transient errors:** retrying deterministic bugs achieves nothing.
- **Skipping graceful shutdown tests:** in-flight transactions/messages can be lost or duplicated.
- **Measuring only process readiness:** misses backlogs, roles, capacity, and user journeys.
- **Discarding exit evidence:** restart counts alone do not explain causes.
- **Not cleaning up child processes/resources:** orphan processes hold ports, locks, or connections.
- **Concluding recovery from a single probe:** fails to prove stability windows and SLOs.

## 17. Reporting and Evidence

A reviewable report should preserve:

- Service/build versions, process topology, instance counts, and restart policies.
- Dependency graph, dependency types, and readiness contracts.
- Startup phases, startup budgets, and liveness/readiness/startup probe configs.
- Exit codes/signals, OOM/probe/supervisor events, and restart timelines.
- CPU, memory, disk I/O, network, FDs/sockets, and queue depths.
- Connection creation/reconnect rates, sessions, pool stats, and dependency latencies.
- Backoff, jitter, retry budgets, concurrency limits, and autoscaling events.
- Migration/initialization owners, lock waits, state markers, and versions.
- Request/operation outcomes, duplicate/missing markers, and data correctness.
- Startup duration, first user success, stable recovery, backlog drain, and RTO/RPO.
- Fault profiles, target scopes, kill switches, and cleanup results.
- Logs, traces, metrics, run IDs, seeds, and telemetry limitations.

Clearly distinguish process running, process ready, and capabilities recovered. Reports should separate directly observed timestamps, derived metrics, and estimates. If clocks skew across nodes, note offsets and use sequence/correlation IDs to establish causality.

## 18. Completion Criteria

A restart-loop/startup-storm test passes when:

- Restart reasons and sources are classified with evidence.
- Startup/readiness contracts reflect required serving capabilities.
- Dependency retries use proper deadlines, backoff, and jitter.
- Startup/reconnect/migration/cache warm-up enforce concurrency budgets.
- Processes do not mass-restart solely because dependencies are temporarily slow.
- Initialization/migrations are safe when processes crash mid-way and rerun.
- Graceful shutdown handles in-flight requests/messages per contract.
- No connection storms, resource exhaustion, or cascading restarts breach thresholds.
- User-facing SLIs recover within target RTO and sustain a stability window.
- Data markers, transactions, and queues reconcile against RPO/correctness contracts.
- Zero orphaned processes/resources or lingering fault rules remain after cleanup.
- Evidence suffices to reproduce and compare across test runs.

Never conclude a restart loop is fixed merely because restart counts dipped during one window. Verify processes achieve readiness, dependencies stabilize, user journeys succeed, and data is accurate. Never conclude a startup storm is controlled merely because a rollout finished; prove connection/retry bursts stayed within capacity, queues/backlogs drained, and SLIs recovered.

Restart loops and startup storms typically result from multiple layers reacting to a single event: process restarts, probes, retries, autoscaling, and dependency recovery. Testing each mechanism independently and then combining them in a controlled scenario allows teams to pinpoint amplification points, bound startup load, protect dependencies, and measure real recovery times against reliability targets.
