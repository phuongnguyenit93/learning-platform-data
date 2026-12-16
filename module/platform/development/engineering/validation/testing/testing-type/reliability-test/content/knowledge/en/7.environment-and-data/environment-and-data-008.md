# Capturing Required State for Post-Incident Reconciliation

*Chapter: Environment and Data*

In the `VALIDATION_TESTING_TYPE_RELIABILITY_TEST` module, reliability testing must verify how a service behaves before, during, and after process, host, dependency, network, or data incidents. When a test injects a fault, the team needs to know what state existed before the incident, which components changed, which transactions were acknowledged, and to what point the system recovered. Therefore, **state capture** is a critical part of test design and incident investigation.

State capture is the deliberate collection of needed information at a specific point in time or over a defined window, tagged with the same run ID and timestamps so it can be reconciled. Captured state may include configuration, topology, application version, data, transaction IDs, log positions, queue offsets, replication positions, metrics, logs, traces, and operational events.

A state capture is valuable when it answers: **what state was the system in at the inspection point, what changed after the incident, and what evidence confirms the recovery outcome?** Saving a single dashboard screenshot or a database dump is usually insufficient. The team must define upfront the purpose, scope, consistency level, data sources, capture timestamps, and evidence protection.

## 1. Why Capture State Before and After an Incident?

An incident can alter state rapidly. A process restart can wipe in-memory data; consumers keep processing messages; replicas catch up; caches reload; operators change configs; systems automatically elect new leaders. If data is gathered only after everything settles, many clues explaining root causes will have vanished.

Capturing state at predefined checkpoints helps:

- Establish a baseline before injecting faults.
- Record state right before or during failure occurrence.
- Identify which requests, transactions, or messages were in flight.
- Distinguish committed data from in-progress data.
- Compare primary, replicas, caches, queues, and derived data stores.
- Detect unplanned configuration or topology changes.
- Measure RTO, RPO, and time for backlogs to return to baseline.
- Prove post-recovery data satisfies business invariants.
- Reproduce scenarios and compare across runs.

For example, an order-creation API times out during a database failover. API logs alone may not reveal whether the transaction committed. If transaction IDs, idempotency keys, and commit sequences were captured beforehand, post-recovery reconciliation can verify whether the order exists, was lost, was duplicated, or remains pending.

### 1.1. State Capture Checkpoints

Not everything needs continuous capture. Define checkpoints according to test objectives:

| Checkpoint | What to Record | Purpose |
|---|---|---|
| T0 — pre-run | Build, config, topology, dataset, resource and data state | Establish initial conditions |
| T1 — pre-fault injection | SLIs, queues, transaction inventory, replica position, workload | Create baseline right before impact |
| T2 — fault start | Timestamp, fault type, scope, intensity, injector ID | Link cause to events |
| T3 — during failure | Metrics, logs, traces, process/dependency state, in-flight transactions | Observe failure and propagation |
| T4 — immediately post-mitigation/failover | Leader, replicas, endpoints, queue offsets, recovered data | Determine post-switch state |
| T5 — when service restored | Business probes, SLIs, latency, error rate | Confirm service resumes serving |
| T6 — when fully recovered | Backlog, replica lag, cache, reconciled data, resources | Confirm complete recovery |
| T7 — post-test closure | Final artifacts, deviations, cleanup, and decisions | Preserve reproducible record |

Some checkpoints may be milliseconds or minutes apart depending on the system. Synchronize clocks and state measurement precision. If capturing exact fault-time state is impossible, record the collection window and measurement limits rather than presenting an approximate snapshot as exact state.

### 1.2. Pre-Incident State vs. Post-Recovery State

Both evidence sets answer different questions:

- **Pre-incident:** which version and config was running, where was the data point, and what state were queues and replicas in?
- **Post-recovery:** which components were replaced or changed roles, what data remains, what needs replay, which transactions were lost/duplicated, and which thresholds have metrics returned to?

Saving only post-recovery state leaves the team unaware of lost data. Saving only pre-incident state fails to prove proper recovery. At least one linkable evidence set must bridge both sides.

## 2. Defining State Capture Scope from Test Questions

Do not capture everything just because it is possible. Overly broad capture increases overhead, generates unnecessary sensitive data, and buries important signals. Start from failure modes and hypotheses to verify.

Examples:

| Test Question | State to Capture |
|---|---|
| Does a process crash lose in-progress tasks? | Process ID, restart reason, request/message IDs, acknowledgements, transaction state |
| Does database failover lose acknowledged writes? | Transaction ID, commit sequence/LSN, replica position, primary/standby roles |
| Does consumer restart process duplicate messages? | Topic/partition, offset, message ID, consumer group, idempotency key |
| Does a network partition create split-brain? | Node membership, leader/term/epoch, quorum, routes, and partition timestamps |
| Does restore meet RPO? | Snapshot timestamp, log range, latest consistent point, transaction inventory |
| Did the service recover within RTO? | Incident timeline, business probes, SLIs, latency, and traffic-open timestamp |
| Does a soak test leak resources? | Memory, GC, connection/thread pools, file descriptors, and queues over time |

A useful state capture typically spans four layers:

1. **Environment description:** build, config, topology, dependencies, and resources.
2. **Operational state:** processes, hosts, leaders, replicas, queues, connections, and schedulers.
3. **Data state:** transactions, snapshots, sequences, offsets, checksums, and invariants.
4. **Observability evidence:** metrics, logs, traces, events, and operator actions.

Use a shared run ID to join layers. Where individual systems generate separate IDs, maintain a mapping table linking run ID, incident ID, request ID, trace ID, transaction ID, and fault injection ID.

## 3. Capturing Configuration, Versions, and Topology

Configuration and topology are part of the state to reconcile. Incidents can stem not from code, but from config changes, feature flags, routes, or resource limits.

### 3.1. Application and Component Versions

Record:

- Commit SHA, build number, and artifact digest.
- Runtime, framework, and key library versions.
- Schema version and migration status.
- Database, cache, broker, and dependent service versions.
- Feature flags and rollout states.
- Image/container versions and deployment manifests.
- Deployment, restart, and version-change timestamps.

Do not record only labels like `latest` or `stable`. Use immutable identifiers or traceable artifact references. If versions change between checkpoints, note whether it was scripted or unexpected.

### 3.2. Operational Configuration

Fields to capture based on objective:

- Timeouts, deadlines, and retry/backoff settings.
- Connection pools, thread pools, and concurrency limits.
- Circuit breaker thresholds and open/closed states.
- Autoscaling policies, min/max replicas, and triggers.
- CPU/memory requests, limits, and quotas.
- Queue retention, visibility timeouts, and acknowledgement policies.
- Database replication modes, quorum, and failover policies.
- Cache TTLs, eviction policies, and invalidation rules.
- DNS, routing, load balancers, and endpoints.
- Schedulers, crons, backups, and cleanup schedules.

Capture effective runtime values if configuration can be overridden from multiple sources. A config file in a repository may not reflect what the running process actually used during the incident.

### 3.3. Topology and Failure Domains

Capture a diagram or component inventory:

- Service instances, processes, containers, and hosts.
- Zones, regions, clusters, and network segments.
- Primary, standby, replicas, leaders, and followers.
- Databases, caches, brokers, storage, and API dependencies.
- Load balancers, DNS, gateways, and routes.
- Shared components or potential common-cause failure points.

Record locations and roles at each checkpoint. After failover, leader/primary roles may change. Saving only static pre-test topology leaves the team blind to actual post-failover orchestration state.

~~~mermaid
flowchart TD
    A["Run ID and timeline"] --> B["Build / config / topology"]
    A --> C["Processes / hosts / dependencies"]
    A --> D["Transactions / queues / replica positions"]
    A --> E["Metrics / logs / traces"]
    B --> F["Evidence bundle"]
    C --> F
    D --> F
    E --> F
    F --> G["Reconcile before, during, and after incident"]
    G --> H["Conclude RTO / RPO / data integrity"]
~~~

## 4. Capturing Data and Transaction State

Data requires the strictest protection and reconciliation. A dump taken while writes continue can mix states across timestamps. A snapshot is meaningful only when its consistency level is known and linkable to corresponding transaction logs or sequences.

### 4.1. Transaction Inventory

A transaction inventory lists in-scope transactions with states and identifiers for post-incident reconciliation.

Useful fields:

- Transaction ID or business key.
- Request ID and trace ID.
- Idempotency key.
- Request arrival timestamp and response timestamp.
- Processing state: received, pending, committed, acknowledged, rejected, or unknown.
- Commit timestamp, sequence number, or LSN where available.
- Recorded business and system outcomes.
- Message ID, topic/partition, and offset for asynchronous flows.
- References to corresponding records or events.

Do not store full payloads if IDs and statuses suffice for reconciliation. When payloads are required, apply data protection rules and retain minimal fields.

A pre-incident transaction inventory helps classify:

- Transactions acknowledged as succeeded.
- Transactions committed whose response did not reach the client.
- Transactions in progress when the fault struck.
- Transactions explicitly rejected.
- Transactions in an unknown state requiring post-recovery lookup.

Crucially, a client timeout does not prove a transaction failed to commit. Retain identifiers to query status instead of blindly retrying non-idempotent operations.

### 4.2. Database Snapshots and Consistency Points

When capturing database state, document how the snapshot was taken:

- Physical volume or storage snapshot.
- Logical table or schema snapshot.
- Transactionally consistent backup.
- Snapshot paired with transaction logs/WAL/binlog for replay.
- Replica snapshot at a specific replication position.

Record start/end timestamps, snapshot ID, database role, transaction sequence, and replication state. For multi-volume or multi-database snapshots, ensure they represent a consistent point aligned with the business flow.

A snapshot taken while related transactions are committing may not reflect globally consistent cross-system state. Use platform-supported snapshot/quiesce mechanisms or transaction logs to establish usable recovery points.

### 4.3. Derived Data and Multiple Data Stores

One business action may update a primary database, emit an event to a broker, update a search index, and populate a cache. Capturing each independently at different times can yield an inconsistent evidence set.

Record:

- Authoritative data source per entity.
- Transaction ID linking changes.
- Event IDs, sequences, and broker offsets.
- Consumer checkpoints and processing timestamps.
- Replication positions or watermarks.
- Cache versions/TTLs if relevant.
- Status of event-built indexes or projections.

If a data store syncs slowly, mark its state as lagging or pending rather than data loss. Run post-recovery reconciliation to determine whether the system converged.

### 4.4. Checksums and Invariants

Checksums or hashes help detect unintended content changes. However, checksums are useful only when scope, canonicalization method, and creation time are exact.

Business invariants verify whether data remains semantically valid:

- One payment ID never has two final recorded outcomes.
- Line-item sums match order totals per rounding rules.
- Allocated quantities do not exceed inventory.
- Confirmed messages are processed per chosen semantics.
- A committed transaction never reverts to a prior state.
- Foreign keys or business links remain valid.

Do not compare total row counts alone. Two datasets can share identical counts while missing records are offset by duplicate records. Compare by business keys, transaction IDs, or appropriate checksum sets.

## 5. Capturing Queues, Messages, and Asynchronous Processing State

For event-driven systems, queues and consumer offsets are essential parts of state capture. Recording queue depth alone cannot prove which messages were processed.

### 5.1. Broker and Consumer State

Depending on the broker, record:

- Cluster, topic, queue, and partition.
- Consumer group and active members.
- Committed offsets or sequences.
- Read offsets and in-flight positions if observable.
- Backlogged message count and oldest message age.
- Redelivery counts and dead-letter counts.
- Producer acknowledgements and transaction state.
- Retention policy and message expiration times.

Record both pre-fault and post-fault states. When a consumer restarts, messages may be redelivered from the last committed offset. If processing and offset commits are not atomic with business side effects, duplicates or missing effects can occur.

### 5.2. Message Reconciliation

Use message IDs or business keys to classify:

| State | Meaning | Reconciliation Check |
|---|---|---|
| Published | Producer sent message | Does a broker acknowledgement or corresponding record exist? |
| Delivered | Consumer received message | Is there a trace or delivery record? |
| Processing | Consumer is handling message | Is there a checkpoint or intermediate business state? |
| Committed | Business side effect persisted | Do transaction ID and target records exist? |
| Acknowledged | Broker received processing confirmation | Was the offset/ack saved? |
| Redelivered | Message delivered again | Did repeated handling produce duplicate effects? |
| Dead-lettered | Message routed to error flow | Were identifiers and reasons preserved? |

Never assume a message was processed just because the offset advanced. Verify business side effects or target states. Conversely, a message may have committed while its acknowledgement was lost; redelivery is expected if consumers are idempotent.

### 5.3. Backlogs and Recovery

Capture queue depth, oldest message age, arrival rate, and processing rate across checkpoints. Post-incident, backlogs may keep growing even after dependencies recover. Record when consumers resume, when processing rate exceeds arrival rate, and when backlogs return to acceptable thresholds.

This separates service restored from fully recovered. An API may accept new requests while older messages remain unprocessed.

## 6. Capturing Process, Host, and Dependency State

### 6.1. Processes and Runtime

Record:

- Process ID, container ID, host, and start timestamp.
- Exit code, termination reason, and restart count.
- Heap, working set, GC pauses, and memory pressure.
- Thread counts, blocked threads, lock waits, and worker pools.
- Connection pools, sockets, and file descriptors.
- In-flight requests, deadlines, and task states.
- Health/readiness/liveness and transition timestamps.

When processes crash or restart, in-memory state is lost afterward. If tests depend on in-flight work, capture state at the application layer or use tracing/transaction logs to link pre- and post-restart tasks.

### 6.2. Hosts and Infrastructure

Record:

- Node ID, zone/region, and scheduler state.
- CPU usage, throttling, run queues, and memory pressure.
- Disk latency, I/O errors, filesystem state, and free space.
- Network interfaces, packet loss, retransmissions, and connection state.
- Container evictions, OOM events, kernel events, and node conditions.
- Volume attachments, storage snapshots, and mount states.

If a host disappears completely, final metrics cannot be fetched from that host directly. Rely on off-node telemetry such as control-plane events, hypervisor events, monitoring agents, or centralized logs.

### 6.3. Dependencies

For databases, caches, brokers, and external APIs, capture:

- Current endpoints and roles.
- Connection counts, limits, latency, and error rates.
- Replication lag, leader terms, quorum, or health states.
- Quotas and throttling.
- Circuit breaker states, retry counts, and timeouts.
- Snapshot/backup/log positions.
- Timestamps when dependencies started degrading and recovering.

If a dependency is operated by another team or vendor, save correlation IDs and timestamps to match against their evidence. Capture only data the team is authorized to collect.

## 7. Metrics, Logs, Traces, and Event Timelines

State capture does not replace observability. Metrics track trends and counts; logs record events; traces connect request steps; timelines align everything chronologically.

### 7.1. Metrics

Capture metrics across pre-fault, during-fault, and post-fault windows:

- SLIs: availability, error rates, latency percentiles.
- Throughput: requests/s, completed transactions/s, messages/s.
- Resources: CPU, memory, disk I/O, network.
- Pools: connections, threads, workers, and saturation.
- Queues: depth, oldest age, arrival rate, and processing rate.
- Dependencies: latency, timeouts, quotas, and errors.
- Recovery: restart counts, replica lag, backlog clearance, and probe success times.

Save raw data or reproducible queries, not only dashboard screenshots. Record units, labels, sampling intervals, aggregation windows, and missing-data handling.

### 7.2. Logs

Logs need timestamps, service, instance, severity, run ID, and correlation IDs. Key events include:

- Fault injection start and end.
- Process crashes, restarts, and readiness transitions.
- Dependency timeouts, connection resets, and retries.
- Leader elections, failovers, and route changes.
- Backups, snapshots, restores, and replays.
- Transaction commits, rollbacks, or unknown states.
- Operator actions and config changes.
- Business probes and reconciliation outcomes.

Full payloads are unnecessary if IDs and metadata suffice for investigation. Redact or mask sensitive information per policy before saving or sharing.

### 7.3. Traces

Traces stitch requests across multiple services. Capture trace ID, span ID, parent span, service, dependency calls, statuses, and durations. During fault injection, attach run IDs or fault scenario IDs to traces where supported.

Sampling can miss rare but critical requests. For tests, consider appropriate sampling settings in permitted environments and document sampling rates. Do not compare raw trace counts across runs with different sampling rates.

### 7.4. Event Timeline

Build a unified timeline to correlate events:

| UTC Timestamp | Run ID | Component | Event | Evidence |
|---|---|---|---|---|
| 09:00:00 | run-42 | Test harness | Baseline started | Run metadata |
| 09:15:00 | run-42 | Injector | Injected database latency | Fault event |
| 09:15:03 | run-42 | API | p95 begins rising | Metrics/traces |
| 09:16:10 | run-42 | Database | Connection wait increases | DB metrics |
| 09:18:00 | run-42 | Operator | Failover initiated | Operator logs |
| 09:23:00 | run-42 | API | Business probe succeeds | Probe results |
| 09:28:00 | run-42 | Broker | Backlog returns to baseline | Queue metrics |

Table timestamps illustrate the format only. In actual captures, record timestamp sources and precision. If host clocks drift, do not sort events by raw timestamps without accounting for clock skew.

## 8. Ensuring Snapshot Consistency

A state capture bundle may contain components captured at different times. Without controls, reconciliation can yield false conclusions.

### 8.1. Crash-Consistent vs. Application-Consistent

- **Crash-consistent snapshot:** reflects a state that could exist if the system halted abruptly at one instant. Filesystems or storage may be block-consistent while applications still require recovery logs.
- **Application-consistent snapshot:** coordinated with the application or database so data aligns with transactional mechanisms and can recover via supported rules.

Storage snapshots are not automatically application-consistent. For instance, copying a database volume mid-write may require WAL or recovery processing before use. Use database- or storage-supported snapshot mechanisms and state the consistency type.

### 8.2. Quiesce and Checkpoints

Some tests can pause new work or wait for in-flight tasks to reach a checkpoint before capturing. This yields cleaner state for reconciliation, though it may alter the behavior under test.

- **Quiesce:** temporarily pausing or throttling writes to take a consistent snapshot.
- **Checkpoint:** recording a progress point from which the system can resume or replay.
- **Barrier:** coordinating multiple components to mark a shared logical boundary.
- **Log position:** recording offsets, sequences, or LSNs corresponding to a snapshot.

If testing sudden crashes, avoid quiescing in ways that eliminate the very in-flight state you need to observe. Pick capture mechanisms matching the test question.

### 8.3. Cross-System Snapshots

In flows spanning databases, brokers, and search indexes, individual snapshots may not share the same logical point. Use transaction IDs, event sequences, watermarks, or barriers to correlate them.

Example: a database writes an order and outbox event in one transaction; a publisher emits the event with an event ID; a consumer updates a projection and commits its offset. State capture must store transaction IDs, event IDs, offsets, and projection state to determine which events were emitted, processed, or remain pending.

Without cross-system snapshot mechanisms, document each component's capture window and use post-recovery reconciliation to determine final states. Never claim independent snapshots form a global consistent point without evidence.

## 9. Capturing State to Verify RTO and RPO

### 9.1. RTO Evidence

RTO is the duration from a defined start marker until the service meets recovery criteria. State capture must record:

- Time service impact begins or policy-defined start marker.
- Incident detection time.
- Time mitigation/failover/restore began.
- Time processes and dependencies became ready.
- Time consecutive business probes succeeded per criteria.
- Time latency/error rates returned within thresholds.
- Time backlogs and background jobs recovered if included in criteria.

Do not use process restart time as the RTO end marker if business flows are not yet serving. Track `service restored` and `fully recovered` separately.

### 9.2. RPO Evidence

RPO is the rollback interval from disruption time to the nearest recoverable consistent data point. State capture needs:

- Conventional incident timestamp.
- Snapshot ID and timestamp.
- LSN, sequence, transaction ID, or log position.
- Pre- and post-failover replica positions.
- List of writes acknowledged before the incident.
- Pending or in-flight transactions.
- Post-recovery reconciliation outcomes.

Time formula:

Observed RPO = Disruption timestamp − Timestamp of nearest recoverable consistent data point.

This is a time window. Reports should add exact counts of transactions lost, duplicated, or pending. Do not assume every transaction within the RPO window was lost.

### 9.3. Example Pre- and Post-Failover Reconciliation

Suppose pre-incident, the team saved a transaction inventory up to sequence 8,420; the primary database reported commit position 8,425; and the standby had received up to 8,421. Post-failover, the new database recovers to sequence 8,421.

Reconciliation shows:

- Transactions up to sequence 8,421 exist in the recovered database.
- Sequences 8,422–8,425 must be queried for status to determine whether they were acknowledged writes.
- Any transaction confirmed by the service that is missing post-recovery counts as data loss.
- Transactions committed whose responses were lost must be queried by transaction ID before retrying.
- Events emitted whose consumer offsets were not committed may be redelivered; verify idempotency and duplicate effects.

This example illustrates why both transaction inventories and replication positions are needed. Checking snapshot timestamps alone cannot identify which exact transactions were acknowledged.

## 10. Post-Incident State Reconciliation

Reconciliation compares pre-incident captured state against post-recovery state according to defined invariants and criteria.

### 10.1. Reconciliation Layers

1. **Configuration and versions:** were there unplanned changes? Are post-recovery builds and feature flags right?
2. **Topology and roles:** are leaders/primaries, replicas, endpoints, and routes right?
3. **Processes and resources:** are instances in restart loops, leaking memory, or exhausting pools?
4. **Transactions:** do acknowledged writes survive? Are any lost, duplicated, or pending?
5. **Messages:** are offsets, redeliveries, dead-letters, and side effects consistent?
6. **Derived data:** have caches, indexes, and projections converged?
7. **SLIs/SLOs:** have availability, error rates, and latency returned to thresholds?
8. **Recovery:** were RTO, RPO, and backlog clearance achieved?

### 10.2. Sample Reconciliation Table

| Component | Pre-Incident | Post-Recovery | Conclusion |
|---|---|---|---|
| Application build | Build A | Build A | No unplanned change |
| Database role | Primary-1 | Primary-2 | Failover occurred |
| Commit position | LSN 8,425 | LSN 8,421 | Reconcile final commits |
| Consumer offset | 12,800 | 12,795 | Potential redelivery of 5 messages |
| Queue oldest age | 1 second | 14 seconds then declining | Monitor backlog to threshold |
| Acknowledged transactions | 500 IDs | 500 IDs found | Pass if states and contents match |
| Duplicate effects | 0 | 2 | Fail on idempotency |
| API p95 | 180 ms | 220 ms | Evaluate against thresholds and windows |
| Service probe | Pass | Pass after failover | Determine service restored timestamp |

Numbers are illustrative only. In real reconciliation, use actual system identifiers and data sources. If a value cannot be collected, mark `unknown` or `unavailable` rather than guessing.

### 10.3. Classifying Discrepancies

Outcomes can be classified as:

- **Expected:** changes within expected behavior—e.g., consumer redelivery without duplicate effects.
- **Recovered:** temporary discrepancies fixed or converged per policy.
- **Data loss:** acknowledged data missing post-recovery.
- **Duplicate:** one business side effect occurring multiple times.
- **Divergence:** replicas or data stores have not converged.
- **Pending/unknown:** insufficient evidence to determine final state.
- **Unexpected configuration drift:** configuration or topology changed outside the script.
- **Evidence gap:** missing logs, metrics, timestamps, or transaction inventory to conclude.

Do not lump `pending` with `data loss`. Pending items must be queried or replayed per procedure before concluding. Similarly, immediate post-failover replica lag is not data loss if data is syncing and eventually converges within limits.

## 11. Securing, Retaining, and Accessing Evidence Bundles

State capture may contain internal configurations, customer identifiers, tokens, endpoints, payloads, or infrastructure details. Treat it as a controlled operational artifact.

### 11.1. Minimal Collection Principles

- Capture only fields necessary to answer the test hypothesis.
- Prefer IDs, timestamps, statuses, and checksums over full payloads.
- Mask tokens, secrets, credentials, cookies, and authentication details.
- Use synthetic or anonymized data whenever possible.
- Restrict read access to artifacts.
- Record source, timestamp, creator person/system, and tool version.
- Define retention periods and secure deletion methods.
- Do not place secrets in logs, traces, tickets, or reports.

If payloads must be kept for investigation, state the rationale, field scope, and retention period. Follow the environment's data policy; never copy sensitive data to less-controlled storage.

### 11.2. Evidence Integrity

To verify whether artifacts were altered after collection:

- Generate checksums/hashes for files or manifests.
- Record creation timestamps and collection sources.
- Record tools/versions and queries/filters used to export data.
- Store artifacts in locations with proper access controls and auditing.
- Log all transformations, anonymizations, or extractions.
- Use a manifest listing files, sizes, checksums, and run IDs.

Checksums prove current content matches what was hashed at creation time; they do not independently prove source accuracy or snapshot consistency. Combine with provenance and collection procedures.

### 11.3. Evidence Bundle Structure

An evidence bundle can be organized as follows:

~~~text
run-<id>/
  manifest.yml
  timeline.csv
  environment/
    build-and-config.yml
    topology.yml
    resource-state.json
  data/
    transaction-inventory.csv
    database-position.yml
    broker-offsets.yml
    reconciliation-report.json
  observability/
    metrics/
    logs/
    traces/
  recovery/
    failover-events.json
    probe-results.csv
    rto-rpo-summary.yml
  integrity/
    checksums.txt
~~~

This structure is illustrative. Choose formats suited to your tools and retention policies. Manifests must record mandatory files, absent files, reasons for absence, and source locations.

### 11.4. Sample Manifest

~~~yaml
capture:
  run_id: "<run-id>"
  scenario_id: "<scenario-id>"
  service: "<service-name>"
  environment: "<environment-id>"
  captured_at_utc: "<timestamp>"
  capture_phase: "baseline | pre_fault | during_fault | post_recovery"
  collector_version: "<tool-version>"
  operator: "<role-or-system>"

application:
  build: "<commit-or-digest>"
  config_version: "<reference>"
  schema_version: "<version>"
  feature_flags: "<state-reference>"

topology:
  nodes: ["<node-id>"]
  zones: ["<zone>"]
  dependencies: ["<dependency>"]
  primary_or_leader: "<role-and-id>"

data_state:
  snapshot_id: "<snapshot-id>"
  snapshot_consistency: "crash_consistent | application_consistent"
  database_position: "<LSN-or-sequence>"
  broker_offsets: "<topic-partition-offsets>"
  transaction_inventory: "<artifact-reference>"
  checksum_manifest: "<artifact-reference>"

observability:
  metric_window: "<start/end UTC>"
  log_query: "<query-reference>"
  trace_filter: "<filter-reference>"
  sampling_rate: "<rate>"

integrity:
  artifact_count: "<count>"
  manifest_hash: "<hash>"
  missing_artifacts: ["<artifact and reason>"]
  redaction_applied: true
  retention_until: "<date-or-policy>"
~~~

Do not populate secrets or sensitive values in the manifest. If a field does not apply, mark `not_applicable`; if unavailable, mark `unavailable` with a reason.

## 12. State Capture Workflow in a Reliability Test

### Step 1: Define Hypothesis and Reconciliation Criteria

Specify failure modes, data or states to prove, RTO/RPO where relevant, and business invariants. Select capture fields accordingly.

### Step 2: Build Capture Plan

Define checkpoints T0–T7, data sources, sampling frequencies, run ID, and responsible owners. Identify mandatory artifacts and fields requiring anonymization.

### Step 3: Prepare Environment and Permissions

Check permitted scope, accounts, storage, quotas, and collection capabilities. Verify tools can be stopped without imposing unintended load or impact.

### Step 4: Capture Baseline

Save build/config/topology, data state, transaction inventory, queue/replica positions, and baseline metrics. Verify manifest and checksums if applicable.

### Step 5: Capture Pre- and During-Fault

Record injector start time, process/dependency state, in-flight requests, metrics, logs, traces, and role changes. If exact point-in-time snapshots are impossible, record collection windows and lags.

### Step 6: Capture Post-Mitigation or Post-Failover

Record new leader/primary, endpoints, replica positions, queue offsets, transaction states, and operator actions. Do not overwrite or delete pre-incident artifacts.

### Step 7: Capture After Service Restored and Fully Recovered

Run business probes, collect SLIs, inspect latency/error rates, backlogs, replica lag, and data. Distinguish service restoration time from full cross-component convergence time.

### Step 8: Reconcile and Conclude

Compare artifacts by run ID and timeline. Classify transactions, discrepancies, RTO/RPO, and evidence gaps. Conclude pass, fail, or inconclusive per pre-defined criteria.

### Step 9: Package and Retain

Generate manifest, checksums, missing-artifact list, redaction rules, and retention metadata. Verify access controls and retrievability before closing the run.

## 13. Common State Capture Mistakes

- **Capturing only the database:** overlooks queues, offsets, caches, configs, and in-flight transactions. Capture across the full end-to-end business flow.
- **Capturing only after recovery:** loses failure-time state clues. Define capture checkpoints before running.
- **Not recording snapshot positions:** dumps exist without knowing which commits they reflect. Record LSNs, sequences, timestamps, and consistency levels.
- **Treating storage snapshots as application snapshots:** data may need recovery logs. Document snapshot type and recovery steps.
- **Not saving acknowledged transactions:** makes identifying lost confirmed writes impossible. Build a pre-fault transaction inventory.
- **Saving only queue depth:** cannot tell which messages were processed or redelivered. Save offsets, message IDs, and side-effect states.
- **Unsynchronized timestamps:** timelines scramble event order. Use UTC, reliable clocks, and document clock skew.
- **Saving only dashboard screenshots:** cannot recalculate numbers or verify denominators. Save raw metrics/queries and metadata.
- **Collecting excessive payloads:** increases exposure risk and slows retrieval. Minimize collection, anonymize, and restrict permissions.
- **Skipping checksums/provenance:** cannot tell if artifacts changed or lack origins. Use manifests and record collection methods.
- **Equating pending with data loss:** skews RPO conclusions. Query states and replay per procedure before classifying.
- **Skipping post-fully-recovered capture:** misses un-drained backlogs or unconverged replicas. Monitor until final recovery criteria pass.

## 14. Checklist for Verifying Sufficient State Capture

- [ ] Test objective and failure modes are defined.
- [ ] Checkpoints T0–T7 and timestamp sources are recorded.
- [ ] Run ID links injectors, services, transactions, and artifacts.
- [ ] Builds, configs, feature flags, and topology are saved.
- [ ] Processes, hosts, dependencies, and primary/leader roles are recorded.
- [ ] Transaction inventory covers acknowledged, in-flight, and pending states as appropriate.
- [ ] Snapshots include consistency levels, timestamps, and log/sequence positions.
- [ ] Queues, consumer offsets, redeliveries, and backlogs are captured.
- [ ] Metrics, logs, traces, and infrastructure events have clear windows.
- [ ] Post-recovery data is reconciled by IDs, checksums, or invariants.
- [ ] RTO, RPO, and fully recovered timestamps are backed by evidence.
- [ ] Artifacts include manifests, provenance, checksums, and missing-file lists.
- [ ] Sensitive data is minimized, masked, or anonymized per policy.
- [ ] Access permissions, retention, and cleanup are defined.
- [ ] Conclusions state what was proved and any evidence gaps.

Planned state capture turns an incident test into reconcilable, reproducible evidence. By recording initial conditions, transaction states, data positions, queues, configurations, timelines, and post-recovery outcomes, teams can determine what actually happened, what data survived or needs handling, and to what extent the service met RTO/RPO.
