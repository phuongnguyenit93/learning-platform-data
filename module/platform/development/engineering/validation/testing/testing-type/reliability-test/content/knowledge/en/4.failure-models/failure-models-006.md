# Failures in Processes, Hosts, Dependencies, Networks, and Data

*Chapter: Failure Models*

In the `VALIDATION_TESTING_TYPE_RELIABILITY_TEST` module, reliability testing examines how a service maintains quality when load increases, components stop operating, dependencies degrade, networks are disrupted, or data becomes incorrect. After understanding the fault, error, and failure chain, the next step is identifying **fault domains** to build scenarios that are observable, controllable, and repeatable.

A service typically depends on multiple layers: application processes running on hosts, communicating over a network, calling databases or message brokers, and reading and writing data. A fault at one layer can manifest at another layer. For example, an API timeout can result from a hung process, a resource-starved host, a slow database, or a partitioned network connection. Therefore, test cases must specify the injection point, verification signals, expected behavior, and recovery evidence for each domain.

## 1. Map of failure domains

Five main domains in this lesson:

1. **Process:** application or worker crashes, hangs, runs out of internal resources, enters restart loops, or shuts down improperly.
2. **Host:** virtual machine, physical server, container host, operating system, or infrastructure resources fail.
3. **Dependency:** database, cache, message broker, internal service, or external API fails to meet its contract.
4. **Network:** slow connections, packet loss, partitions, DNS errors, TLS errors, or routing breakdowns.
5. **Data:** lost, corrupted, stale, duplicate, out-of-order, schema-invalid, or replica-inconsistent data.

~~~mermaid
flowchart TD
    U["Client / user"] --> G["Gateway / service"]
    G --> P["Application process"]
    P --> H["Host / runtime / OS"]
    P --> N["Network"]
    N --> D["Dependency"]
    D --> DB["Database / cache / broker"]
    DB --> V["Persisted and synchronized data"]
    P --> O["Metrics / logs / traces"]
    H --> O
    N --> O
    D --> O
    V --> O
~~~

The diagram illustrates the typical layers of a service. In practice, gateways, hosts, and dependencies may be distributed across multiple regions. A fault can traverse multiple layers before becoming a user-visible failure.

| Fault domain | Examples of abnormal conditions | Observable symptoms | Core question |
|---|---|---|---|
| Process | Crash, deadlock, OOM, exhausted thread pool | Process restarts, hung or failed requests | Does the application self-recover and preserve correct state? |
| Host | Node power loss, disk error, CPU steal, kernel or runtime anomaly | Multiple processes lose connectivity together, node unhealthy | Is the failure isolated within the expected failure domain? |
| Dependency | Slow database, unavailable broker, external API throttling | Timeouts, retries, growing queues, fallback | Does the main service bound impact and uphold its contract? |
| Network | Packet loss, latency, partition, DNS failure | Flaky connections, timeouts, partition errors | Does the system handle unstable connectivity and uncertain state? |
| Data | Corruption, lost records, stale reads, duplicates | Wrong results, reconciliation mismatches, unrecoverable state | Does data preserve integrity and recover within RPO? |

Do not conclude the fault domain from a single symptom alone. An unresponsive process could stem from a deadlock, an overloaded host, or a dependency causing all workers to wait indefinitely. Combine metrics across layers with logs, traces, and infrastructure events along a single timeline.

## 2. Failures in the application process

A process is the execution unit of an application or worker. Process failures usually affect in-flight requests, in-memory state, connection pools, and the ability to accept new work directly.

### 2.1. Crashes and abrupt termination

A crash occurs when a process exits unexpectedly, e.g., due to an unhandled exception, runtime error, OS termination, or container stop. In-flight requests may fail; consumed messages may be redelivered depending on acknowledgement mechanisms.

Things to verify:

- Do health checks and orchestrators detect the stopped process?
- Does a new process start within the allowed timeframe?
- Is readiness enabled only after required dependencies and state are ready?
- Are in-flight requests or messages safely reprocessed?
- Does restarting lose data that existed only in memory?
- Is there a restart loop caused by an unresolved root cause?

A successfully restarted process does not prove the service has recovered. Confirm that new requests are served, queues are consumed, business state is valid, and no transactions were lost or processed twice.

### 2.2. Hangs, deadlocks, and starvation

**Hang** is a state where a process stays alive yet makes no useful progress. **Deadlock** occurs when threads or tasks wait on resources in a cycle so neither side can proceed. **Starvation** occurs when a workflow is continually denied the resources it needs.

Examples:

- A worker holds a lock while waiting for a dependency response.
- Two threads acquire locks in opposite orders.
- The thread pool is occupied by long I/O waits, leaving no workers for new requests.
- A high-priority queue continually consumes resources, starving background tasks.

Signals to observe include active and waiting thread counts, lock wait times, in-flight request counts, queue depth, CPU usage, and completion progress. Low CPU does not rule out deadlock: a process may use nearly zero CPU while every thread is waiting.

Test scenarios must explicitly specify wait-inducing conditions, observation duration, detection thresholds, and stop criteria. Pass criteria may require a watchdog to detect lack of progress, requests to terminate by deadline, and resources to be freed.

### 2.3. Resource exhaustion inside the process

A process can keep running yet gradually lose processing capacity due to:

- Memory leaks or unbounded memory growth.
- File descriptors or sockets held open without closing.
- Exhausted connection pools, thread pools, or worker pools.
- Heap growth causing frequent or prolonged garbage collection.
- In-memory buffers or queues growing beyond limits.
- Unreleased runtime handles or resources.

Soak tests should track trends across multiple time windows. Compare baseline, steady-state usage, and state after load drops. A metric rising under higher load is not necessarily a leak; the concerning sign is resources failing to return to steady levels after load subsides or drifting upward across equivalent cycles.

### 2.4. Improper startup and shutdown

Shutdown can be interrupted before in-flight requests or messages complete. Startup can accept traffic too early before caches, schemas, connections, or consumers are ready.

Things to verify:

- Do readiness and liveness serve distinct purposes with proper thresholds and timeouts?
- Upon receiving a shutdown signal, does the process stop accepting new work and finish or release in-flight work?
- Are unacknowledged messages redelivered under chosen semantics?
- Does graceful shutdown time fit platform deadlines?
- When startup fails on a dependency, does the process retry with bounds or restart endlessly?
- Does a rolling restart drop capacity below required levels?

Do not merely check whether the process has a PID or the container is in running state. Readiness must tie to the ability to complete business flows.

### 2.5. Process testing matrix

| Simulated fault | Errors to monitor | Failures to inspect | Recovery evidence |
|---|---|---|---|
| Stop a process | In-flight requests, lost worker | Failed requests or lost/duplicate messages | New process ready, requests and messages processed properly |
| Hang worker | Growing queue, long-waiting threads | Violated processing deadlines or SLAs | Worker resumes progress, queue drains |
| Increase memory usage | Rising heap and GC | OOM or sharp latency spikes | Resources stabilize after load, no restart loops |
| Exhaust connection pool | Rising wait time and pool saturation | Request timeouts | Pool released, new flows work |
| Shutdown mid-task | Interrupted in-flight tasks | Incomplete transactions or lost messages | Safe retry, consistent business state |

## 3. Failures at the host and infrastructure level

The host provides CPU, memory, storage, OS, and networking for one or more processes. A host failure can affect multiple processes, containers, or services co-located on the same node simultaneously.

### 3.1. Host or node loss

A host can lose power, lose management connectivity, suffer a kernel panic, have its VM reclaimed, or be evicted from a cluster. Processes on the host may vanish simultaneously.

Testing should answer:

- Does the orchestrator detect that the node is unavailable?
- Are workloads rescheduled onto other hosts?
- Is there sufficient spare capacity to absorb the workload?
- Does the load balancer stop routing traffic to the failed node?
- How is local data or host-attached storage handled?
- Can running tasks continue, require retry, or require recovery from checkpoints?

If all replicas sit on the same host or in the same failure domain, losing one host can take down the entire service regardless of replica count. Verify actual placement and replica independence.

### 3.2. CPU, memory, and resource pressure

CPU saturation can increase queues and latency. Memory pressure can force heavy swapping, runtime OOM kills, or kernel process termination. CPU steal in virtualized environments can also inflate processing time even when guest CPU utilization does not fully reflect it.

Monitor simultaneously:

- CPU usage, CPU throttling, run queues, and CPU wait times.
- Memory working set, heap, swap, page faults, and OOM events.
- I/O wait, disk latency, throughput, and remaining capacity.
- Process, thread, file descriptor, and socket counts on the host.
- Number of co-located workloads sharing resources and contention levels.

Overload scenarios must ramp load stepwise with bounds and stop conditions. The goal is to verify admission control, autoscaling, backpressure, or degraded modes. Never let tests exhaust shared host resources beyond defined scope.

### 3.3. Storage and filesystem failures

Storage failures can appear as high latency, read/write errors, filesystems switching to read-only, detached volumes, or disk exhaustion. These symptoms affect both applications and databases.

Distinguish:

- **Capacity exhaustion:** out of disk space or inodes.
- **I/O degradation:** slow read/write operations, unstable latency.
- **I/O error:** failed operations or unreadable data.
- **Volume detach/loss:** process can no longer see the volume.
- **Filesystem state:** filesystem enters protective state or requires checking.

Testing can use test volumes, synthetic data, and isolated I/O latency or error simulation. Verify the application detects write errors, avoids reporting false success, preserves evidence, and recovers data per defined procedures.

### 3.4. Clocks and system time

Clock skew or system time jumps can affect token expiration, leases, certificates, event ordering, schedulers, and log reconciliation. Unsynchronized clocks also distort incident timelines.

Verify:

- Hosts synchronize time against managed sources.
- Timestamps in logs, traces, and events have explicit timezones and precision.
- Leases and timeouts do not improperly rely on wall-clock time.
- Tokens or certificates are not rejected due to unexpected clock drift.
- RTO/RPO measurements use consistent time sources.

When testing, simulate clock skew only in isolated test environments. Do not alter clocks on shared hosts, as doing so can impact multiple workloads and dependent systems.

## 4. Dependency failures

A dependency is a component a service calls or relies upon to complete business logic. Dependencies can belong to the same system, be managed by another team, or be operated by external providers.

A dependency can fail completely or degrade partially. For example, a database still accepts connections yet write queries are slow; a cache runs yet returns stale data; an external API responds yet quota limits cause some requests to be rejected.

### 4.1. Database

Common failure modes:

- Database unavailable or refusing connections.
- Query latency spikes due to lock contention, heavy queries, or I/O.
- Connection limit reached.
- Primary failover dropping old connections.
- Replica lag breaking read-after-write requirements.
- Transaction timeout or uncertain commit outcome from the client's view.
- Incompatible schema or migrations across application versions.

During testing, track connection pools, query latency, lock waits, transaction outcomes, replication lag, and business results. In particular, if a client disconnects during commit, the application may not know whether the transaction was written. Retries must rely on idempotency or status lookup mechanisms to avoid creating duplicate transactions.

### 4.2. Cache

Cache failures can include cache unavailability, sudden miss rate spikes, stale data, excessive evictions, or cache stampedes when many requests reload the same key simultaneously.

Verify:

- Can the service continue with the primary data source when cache is lost?
- Do cache misses create a stampede onto the database?
- Does stale data exceed committed consistency bounds?
- Does cache invalidation occur after data updates?
- Does fallback enforce concurrency limits and timeouts?

A fallback reading directly from the database may keep functions working during short outages, yet can also overload the database if all requests bypass cache simultaneously. Thus, test both the fallback mechanism and secondary impacts.

### 4.3. Message brokers and asynchronous processing

Brokers can become unavailable, reject publishes, suffer consumer lag, deliver duplicate messages, or redeliver messages after consumer crashes. Malformed or toxic messages can become poison messages that stall a partition.

Important checks:

- Publish acknowledgements reflect the required durability level.
- Consumers acknowledge messages only after processing reaches the required state.
- Retries are bounded and use backoff.
- Dead-letter queues have monitoring and handling processes.
- Reprocessed messages do not produce duplicate side effects.
- Ordering and partition keys satisfy business requirements.
- Backlogs can drain within expected recovery timeframes.

Measuring queue depth alone is insufficient; also measure oldest message age, arrival rate, processing rate, and estimated backlog drain time.

### 4.4. External APIs or services

External services can return 429 due to quotas, 5xx, timeouts, malformed schema responses, contract changes, or slower-than-SLA responses. Errors may occur per tenant, zone, or request type.

Determine:

- Overall timeouts and deadlines of the business flow.
- Whether retries respect `Retry-After` or provider limits.
- Whether circuit breakers prevent retry storms.
- Whether fallback data or results are clearly marked.
- When the provider recovers, whether the system drains backlogs and reconciles uncertain transactions.
- Whether transaction status can be looked up before resending an operation.

Do not count an external API call as "successful" simply because TCP or TLS handshakes succeeded. Verify results at the business contract level.

### 4.5. Dependency testing matrix

| Dependency | Injectable faults | Signals to observe | Expected behavior |
|---|---|---|---|
| Database | Latency, connection refusal, failover, replica lag | Pool wait, query latency, transaction status, lag | Bounded deadlines, safe retry, reconciled data |
| Cache | Unavailable, miss storm, stale values | Hit/miss rate, origin load, stale reads | Bounded fallback, data within committed freshness |
| Broker | Publish failure, consumer pause, redelivery | Publish errors, queue age, consumer lag | No lost messages, safe reprocessing, backlog recovery |
| External API | Timeout, 429, 5xx, schema change | Dependency latency, status, retry count | Backoff, circuit breaker, clear transaction state |
| Internal service | Instance loss, degraded response | Cross-service traces, error rate, saturation | Failure isolated, independent flows still serve |

## 5. Network and inter-component communication failures

The network is the transport layer between clients, services, and dependencies. An unstable connection can leave systems unsure whether a request arrived or whether results committed. This is a common source of uncertain states and duplicate retries.

### 5.1. Latency, jitter, and packet loss

- **Latency:** network transmission and processing time increases.
- **Jitter:** latency fluctuates sharply across transmissions.
- **Packet loss:** some packets are dropped, forcing retransmissions or connection failures.
- **Reordering:** packets arrive out of send order and must be handled by the protocol.
- **Bandwidth saturation:** bandwidth fills up, increasing queues and transmission times.

Scenarios should measure latency percentiles, packet loss, retransmissions, throughput, and business completion time. Average latency can mask jitter bursts that push p99 past deadlines.

### 5.2. Network partitions and asymmetric connectivity

**Network partition** occurs when groups of nodes cannot communicate with each other or can communicate only in one direction. In distributed systems, an isolated node may keep running and believe it still holds a valid role.

Risks include:

- Two nodes both claim leadership.
- Both sides accept conflicting writes.
- Quorum cannot be reached, forcing operations to be rejected.
- Lost heartbeats cause healthy nodes to be marked faulty.
- After connectivity resumes, data between sides must sync and resolve conflicts.

Tests must verify the chosen consistency and availability policy. One cannot demand all sides always accept writes under every network partition while still guaranteeing strong consistency properties. Contracts must define which side holds write authority, which operations are rejected or enter degraded mode, and how synchronization occurs once connectivity returns.

### 5.3. DNS, routing, and TLS

Network failures at naming or security layers are often mistaken for unavailable dependencies:

- Slow DNS lookups, stale IP responses, or resolution failures.
- Routes or security groups blocking part of traffic flows.
- Expired TLS certificates, mismatched hostnames, or invalid certificate chains.
- Connection pools caching old IP addresses after endpoint changes.
- Connectivity failing from only one subnet or zone.

Check DNS resolution times, handshake errors, certificate validity, connection resets, and cross-zone differences. Do not disable TLS verification just to make a test "pass"; simulate certificate failures in test environments and verify clients reject connections per policy.

### 5.4. What should network tests specify?

| Condition | Signals | Outcomes to verify |
|---|---|---|
| Added latency | p95/p99, timeouts, queue wait | Deadlines respected, resources not held infinitely |
| Packet loss | Retransmissions, connection resets, request errors | Connections recover or errors reported clearly |
| Partition | Heartbeats, quorum, leader state | No split-brain; operations follow consistency policy |
| DNS failure | Lookup errors, stale endpoints | Endpoint failover and DNS caching work properly |
| TLS failure | Handshake errors, certificate validation | Connections safely rejected, contextual alerts emitted |
| Bandwidth saturation | Throughput, network queues, latency | Backpressure and load limits prevent propagation |

## 6. Data errors and integrity

Data is the durable outcome on which many services depend. A system can return to healthy status after an incident yet still contain corrupted data. Therefore, reliability testing must verify data before, during, and after failures.

### 6.1. Forms of data errors

**Data loss:** a confirmed record or change no longer exists after an incident or recovery.

**Corruption:** contents are altered unintentionally, fail decoding, fail checksums, or violate schemas.

**Stale data:** a component reads a version older than the committed consistency level.

**Duplication:** the same business operation creates multiple records or side effects.

**Reordering:** events are processed in an order different from business requirements.

**Partial write:** part of an update succeeds while the rest fails, leaving overall state invalid.

**Schema incompatibility:** producers and consumers or application versions interpret data structures differently.

**Replica divergence:** replicas fail to converge or converge to an incorrect state after reconnecting.

### 6.2. Business invariants and reconciliation

To detect data errors, define invariants—conditions that must always hold under business rules. Examples:

- One payment ID has only one final recorded outcome.
- Total allocated quantity does not exceed inventory quantity.
- A confirmed order must have valid line items.
- Total debits and credits in an accounting transaction must balance.
- Messages with the same idempotency key do not create a second side effect.
- Every confirmed event is persisted or traceable per retention policy.

Reconciliation should compare the source of truth against replicas or derived outcomes. Define matching keys, time windows, handling rules for pending transactions, and discrepancy classifications. Do not merely count total rows; two tables with identical row counts can still contain wrong records or offsetting missing/extra rows.

### 6.3. Backups, restores, and RPO

A backup is evidence of recoverability only when a restore has been executed and data verified. Verify:

- Backups complete and include metadata identifying version, timestamp, and scope.
- Restores execute cleanly in the target environment.
- Restored data passes checksums, schemas, and business invariants.
- The last recovery point satisfies RPO.
- Service and data recovery time satisfies RTO.
- Transactions occurring after the snapshot are handled via replay or reconciliation processes.

RPO measures maximum acceptable data loss per target. For transactional data, identify the last surviving commit point or sequence number and compare it against incident time. RTO must be measured until business flows work properly, not just until the database process starts.

### 6.4. Consistency testing under fault conditions

A test can run a representative business sequence:

1. Write a record with a unique identifier.
2. Read back via supported read paths.
3. Generate subsequent updates or events.
4. Simulate disconnects, retries, or failover at a selected point.
5. Read back from primary, replicas, or business APIs.
6. Reconcile records, states, and side effects.
7. Verify no loss, duplication, or out-of-order violations beyond contract bounds.

Record request IDs, idempotency keys, transaction IDs, message IDs, and timestamps to correlate steps. When an operation's outcome is uncertain due to client disconnect, query status before retrying non-idempotent operations.

## 7. Combined faults and multi-domain propagation

In practice, major incidents rarely stay confined to one domain. For example:

- Network latency slows down database calls.
- Processes hold connections longer and exhaust pools.
- Retries spike request rates.
- Host CPU saturates.
- Message backlogs grow and data updates lag.
- Users receive timeouts or indeterminate transaction states.

~~~mermaid
flowchart TD
    A["Network latency increases"] --> B["Dependency calls slow down"]
    B --> C["Processes hold connections"]
    C --> D["Connection and thread pools exhaust"]
    D --> E["Retries increase load"]
    E --> F["Host saturation"]
    F --> G["Request timeouts / failures"]
    E --> H["Message backlog"]
    H --> I["Delayed data updates"]
    G --> J["Incident impacts SLI/SLO"]
    I --> J
    J --> K["Recovery and data reconciliation"]
~~~

When analyzing an incident, identify the **initiating point**, **amplification mechanism**, **observed failure**, and **recovery-prolonging conditions**. Do not assume the first component emitting an alert is the root cause. For instance, high CPU might merely be a consequence of a retry storm originating from dependency timeouts.

### 7.1. Failure domains and common-cause failures

A failure domain is the scope of components that can be impacted together by a single incident. Analysis can break down by:

- Process or container.
- Host or node.
- Rack, availability zone, or region.
- Network segment, DNS, or control plane.
- Shared dependencies.
- Shared accounts, quotas, or configurations.
- Shared data stores, backup systems, or key management.

Multiple replicas increase fault tolerance only when sufficiently independent across critical domains. If all replicas share one network route, one database, or one bad config, a common-cause fault can fail the entire cluster.

When designing tests, map dependencies and mark shared components. Test each domain individually first, then choose combined scenarios grounded in real risks.

## 8. Designing a test matrix by fault domain

A matrix ensures every test has a clear goal, scope, and evidence. You do not need to run every scenario at once; prioritize by impact, likelihood, and detectability.

| ID | Domain | Simulated fault | Failure to observe | Recovery criteria |
|---|---|---|---|---|
| PROC-01 | Process | Stop a worker mid-processing | In-flight requests/messages | Safe retry, no loss/duplication, new worker ready |
| PROC-02 | Process | Hung worker | Growing queue age, breached deadlines | Watchdog detects, worker recovers, backlog drains |
| HOST-01 | Host | Node becomes unavailable | Reduced capacity, failed traffic | Workloads rescheduled within RTO |
| HOST-02 | Host | Disk latency or low space in test environment | Slow or failed writes | No false success reported, data verifiable |
| DEP-01 | Dependency | Database timeout | API errors, rising pool wait | Bounded timeouts, safe retry, accurate reconciliation |
| DEP-02 | Dependency | Broker stops consuming | Growing queue backlog | Consumer recovers, all messages processed |
| NET-01 | Network | Latency and packet loss | Timeouts, retries, higher latency | Proper deadlines and backoff, no retry storm |
| NET-02 | Network | Partition between nodes | Quorum or leader state changes | No split-brain, synced upon reconnect |
| DATA-01 | Data | Simulated replica lag | Stale reads | Reads follow consistency policy, replicas converge |
| DATA-02 | Data | Restore from backup | Missing or wrong data | RTO/RPO met, invariants and reconciliation pass |

Each row in the matrix should expand into a test case detailing environment, version, data, load level, injection duration, operator, stop conditions, and artifacts to save. Recovery criteria must be defined before execution.

## 9. Workflow for running a fault test

### Step 1: Define business flow and commitments

Select a user-meaningful flow. Document SLIs/SLOs, deadlines, data consistency levels, and allowed behavior when dependencies are unavailable.

### Step 2: Map dependencies and failure domains

Record involved processes, hosts, network paths, dependencies, and datastores. Mark shared components, replicas, deployment zones, and potential common-cause points.

### Step 3: Select one fault with a clear hypothesis

Describe the fault, trigger conditions, expected errors, and failures to prevent. Start with a single fault to establish causality; then test combinations where justified.

### Step 4: Prepare environment and data

Use an isolated environment, synthetic or anonymized data, load limits, and verified stop mechanisms. Prepare baselines, snapshots, or initial state resets. Ensure operators and recovery runbooks are ready.

### Step 5: Record baseline

Measure latency, error rates, throughput, resource utilization, queues, dependency health, and data state before injection. If the baseline is already abnormal or telemetry is insufficient, do not start the test yet.

### Step 6: Inject fault and observe

Record start time, scope, intensity, and scenario ID. Monitor signals in the injected domain, related domains, and service boundaries. Stop when end criteria are met or safety thresholds are hit.

### Step 7: Remove fault and recover

Stop injection and verify configurations and components return to normal. Monitor queues, replicas, pools, requests, and data until recovery criteria are met. Measure RTO/RPO and run reconciliation.

### Step 8: Conclude and archive evidence

Classify the outcome as pass, fail, or insufficient evidence. Store timelines, metrics, logs, traces, reconciliation data, configs, and versions for repeatability.

## 10. Stop conditions and test-scope protection

Fault injection can disrupt services if scope is unbounded. Before running, clearly define:

- Permitted environments, clusters, tenants, and data.
- Maximum load rates and fault intensity bounds.
- Observers responsible and authority to halt the test.
- How to stop the injector and restore configuration.
- Automatic stop conditions, e.g., error rate exceeding safety thresholds, test data corruption, telemetry loss, or out-of-scope spillover.
- Post-stop verification steps: healthy processes, serving dependencies, drained backlogs, and consistent data.

Do not inject faults into production or shared systems without approvals, scope limits, and corresponding response plans. If an experiment lacks a stop mechanism or verified recovery path, treat that as a blocker in the test plan.

## 11. Evidence and metrics to collect

| Evidence group | Data examples | Purpose |
|---|---|---|
| Process | Restart count, exit reasons, threads, heap, GC, pools | Identify process crashes, hangs, or resource exhaustion |
| Host | CPU, memory, disk I/O, node conditions, scheduling events | Identify infrastructure-layer impact |
| Dependency | Latency, timeouts, quotas, connections, replica lag | Identify unavailable or degraded dependencies |
| Network | RTT, packet loss, retransmissions, DNS/TLS errors | Distinguish connectivity issues from processing issues |
| Data | Checksums, invariants, transaction IDs, replication position | Verify integrity, loss/duplication, and recovery |
| Service | SLIs, SLOs, p95/p99, throughput, error rate | Measure failures at user boundaries |
| Recovery | RTO, RPO, backlog clearance, reconciliation | Prove service and data have recovered |

Each run needs a run ID, application version, configuration, environment, timestamps, load profile, and fault injection ID. Synchronize clocks across components for accurate correlation. When metrics are missing or load generators bottleneck, explicitly record evidence limitations.

## 12. Domain-based fault scenario specification template

The following template can be used for test planning. Replace placeholders with confirmed data and select only one fault domain per single-fault scenario:

~~~yaml
scenario:
  id: "<scenario-id>"
  service: "<service-name>"
  business_flow: "<business flow>"
  failure_domain: "process | host | dependency | network | data"
  environment: "<isolated environment>"
  build: "<commit or version>"

fault:
  component: "<injected component>"
  type: "<crash, hang, latency, partition, stale-data...>"
  trigger: "<start condition>"
  intensity: "<magnitude>"
  duration: "<duration>"
  scope: "<impact scope>"

expected_behavior:
  internal_error_signals:
    - "<internal metric or state>"
  user_visible_failure:
    - "<failure to detect>"
  allowed_degradation:
    - "<allowed behavior per contract>"
  forbidden_outcomes:
    - "<data loss, duplicates, split-brain...>"

protection:
  timeout_deadline: "<time limit>"
  retry_policy: "<attempts, backoff, retry conditions>"
  isolation_or_fallback: "<protection mechanism>"
  idempotency: "<duplicate operation rule>"

recovery:
  fault_removal: "<how to stop injection>"
  rto_target: "<recovery time target>"
  rpo_target: "<data target>"
  backlog_target: "<backlog drain criteria>"
  reconciliation: "<reconciliation rule>"

evidence:
  metrics: ["<metric>"]
  logs_traces: ["<log/trace source>"]
  run_id: "<run identifier>"
  stop_conditions: ["<stop condition>"]
~~~

## 13. Common mistakes

- **Looking only at processes:** ignoring hosts, networks, or dependencies causing waits. Cross-check signals across layers.
- **Equating host failure with process crash:** a host can stay up while one process hangs; or losing a host vanishes multiple processes together. Identify the true failure domain.
- **Treating timeout as proof the dependency did not process:** clients can lose responses after operations commit. Look up transaction status and guard retries.
- **Testing networks only with ping:** successful pings do not prove DNS, TLS, connection pools, or application flows work properly. Test real business requests in test environments.
- **Checking only whether the database accepts connections:** ignoring locks, replica lag, commit outcomes, and data correctness. Run post-test reconciliation.
- **Assuming a successful restore means valid data:** a database can start up while records are missing or wrong. Check checksums, invariants, and representative transactions.
- **Measuring only process startup time:** skipping when the service actually serves correctly. Measure RTO until business flows and data meet criteria.
- **Injecting multiple faults without baselines:** making it impossible to know which fault caused the impact. Form hypotheses and save baselines per scenario.
- **Not monitoring backlogs after recovery:** the dependency is healthy yet queues remain backed up. Verify processing rate and when backlogs return to thresholds.
- **Ignoring common-cause failures:** replicas sharing a single point of failure. Evaluate independence across hosts, zones, networks, dependencies, and configurations.

## 14. Checklist for completing a fault-domain test

- [ ] Fault domain and failure domain are identified.
- [ ] Business flow, SLIs/SLOs, and allowed behaviors are documented.
- [ ] Fault, intermediate errors, and failures to observe have concrete hypotheses.
- [ ] Environment, data, load level, and baseline are ready.
- [ ] Scope bounds, stop conditions, and injector stop methods are defined.
- [ ] Metrics, logs, traces, and timelines are collected synchronously.
- [ ] Retries, fallbacks, isolation, or failover are verified against contracts.
- [ ] Data is verified via invariants, checksums, or appropriate reconciliation.
- [ ] RTO, RPO, and backlog clearance have evidence.
- [ ] Results are classified as pass, fail, or insufficient evidence.

A failure model is valuable when it links the origin domain to internal manifestations, service-boundary impact, and post-recovery state. By testing processes, hosts, dependencies, networks, and data separately before running well-founded combined scenarios, teams can uncover real weaknesses, limit propagation scope, and prove services recover accurately against reliability targets.
