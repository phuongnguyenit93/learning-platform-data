# Backend Outage, Disconnect, and Service Recovery Drills

Jaeger v2 is one link in the observability chain: applications emit spans via OpenTelemetry/OTLP, the pipeline receives and processes data, exporters write to storage, and Query service reads data so operators can search traces. A failure at any tier can drop new traces, break queries for old traces, or degrade partial functionality. Incident drills help operations teams understand failure boundaries, locate where data sits during outages, and recover in a controlled order.

A good drill does more than stop the backend and check whether Pods come back up. Define allowed blast radius, test fixtures, detection signals, owners, stop conditions, recovery plans, and post-recovery trace verification upfront. This article guides building backend-unavailable, network-partition, Query-service-failure, and OTLP-interruption scenarios for Jaeger v2, while measuring RTO/RPO and verifying data integrity.

## 1. Objectives of Failure Drills

Drills aim to answer four questions:

1. At which layer and how fast does the system detect an outage?
2. How do applications, Collector/Jaeger, and storage behave when connectivity breaks?
3. Which traces are retained, queued, retried, or at risk of loss?
4. Once the backend recovers, does the system resume ingesting and querying traces without unbounded backlog buildup?

The goal is not to claim every component stays available forever. The goal is to confirm known failure modes, bound impact, make recovery repeatable, and keep runbooks clear enough for on-call responders under pressure.

Metrics to measure:

- Time from fault injection to alert firing.
- Time from detection to responder engagement.
- Time to restore ingest functionality.
- Time to restore query functionality.
- Spans refused or dropped.
- Queue depth and backlog drain duration.
- Test traces still queryable post-recovery.
- Duplicates or partial-span traces caused by retries/replays.

## 2. Understand Jaeger v2 Failure Domains

A deployment may include apps/SDKs, OTLP receivers, processors, exporters, storage backends, and Query service. Some setups put a separate Collector ahead of Jaeger; some pipelines buffer through Kafka. Identify your live topology before drilling.

~~~text
Application SDK
     |
     | OTLP/gRPC or OTLP/HTTP
     v
Collector or Jaeger v2 receiver
     |
     v
Processor pipeline
     |
     +------> Exporter / Kafka producer
     |                 |
     |                 v
     |              Kafka
     |                 |
     |                 v
     |          Jaeger consumer pipeline
     |                 |
     v                 v
                  Storage backend
                       |
                       v
                 Jaeger Query
                       |
                       v
                    Jaeger UI
~~~

Primary failure domains:

| Component | Typical Fault | Observable Impact |
|---|---|---|
| SDK/application | Exporter timeout, process crash | Spans never leave the app or drop from buffer |
| OTLP receiver | Port not listening, TLS/auth error, Pod down | Requests rejected or timed out |
| Processor | Memory pressure, bad filter, batch backlog | Spans dropped or delayed |
| Exporter | Backend timeout, full queue, bad credentials | Retries climb, spans unpersisted |
| Network | DNS, routing, firewall, packet loss | Intermittent connections or timeouts |
| Kafka (if used) | Broker unavailable, partition leader failure | Producers fail writes or consumer lag climbs |
| Storage | Backend unavailable, disk full, write rejections | New traces fail to save |
| Query service | Pod down, storage connection failure | Users cannot search traces even while ingest works |
| Kubernetes/host | Node loss, OOM, volume attach failure | One or more components unavailable |

Do not collapse ingest and query into one metric. Jaeger can continue accepting and writing traces while Query service is down; conversely, Query service can serve legacy traces while ingestion is disrupted.

## 3. Distinguish Ingest Failures from Query Failures

This is the first triage step when an alert fires:

| Observation | Likely Cause | What to Verify |
|---|---|---|
| OTLP errors, rising exporter queues, missing new traces | Ingestion or storage write failure | Receiver, processor, exporter, backend |
| OTLP accepted/sent normal, neither old nor new traces queryable | Query service or storage read failure | Query logs, storage read path, indices |
| Old traces queryable, new traces missing | Ingestion/write path or sampling | Accepted/refused spans, exporter, and sampling |
| New traces written but UI errors | Query/UI/ingress | Query endpoint, proxy, auth, and browser |
| Specific services missing traces | Instrumentation, routing, filters, or tenants | Resource attributes, sampling, and pipeline routes |
| Traces appear late | Queue backlog or index visibility delay | Queue depth, consumer lag, storage refresh |

During drills, emit test traces with known IDs and log send timestamps. Use those Trace IDs to verify sending, writing, and querying independently. A UI returning HTTP 200 does not prove traces are persisted; similarly, an exporter accepting a request does not prove durable backend writes when async queues sit in between.

## 4. Establish Safety Boundaries Before Fault Injection

Run fault injection only in approved environments using test workloads and synthetic data. Never shut down production storage or block shared networks merely to demonstrate failure.

Before the drill:

- Pick staging or an isolated namespace/canary.
- Identify exact target Pods, Services, namespaces, backends, and network policies.
- Create test traces with known IDs, service names, and timestamps.
- Capture baseline ingest rates, query latencies, queue depths, and error rates.
- Verify backups/restores and authorized recovery personnel.
- Set maximum duration and error-budget limits.
- Assign coordinator, executor, observer, and abort authority.
- Prepare rollback or connectivity restoration commands.
- Verify alerts and dashboards before injecting faults.

Never run kills, PVC deletions, index deletions, or broad firewall changes without verifying exact targets. If a fault-injection tool lacks strict blast-radius scoping, do not run that test.

## 5. Build Baselines and Control Data

Before injecting faults, send a sample trace suite including:

- Successful trace through a single service.
- Trace with an error in a downstream dependency.
- Trace with multiple spans and parent-child hierarchy.
- Trace spanning at least two services if testing routing.

Record:

| Data | Values to Save |
|---|---|
| Trace ID | ID of each test trace |
| Send timestamp | UTC timestamp or consistent timezone |
| Service/operation | Span source |
| Expected span count | Number of generated spans |
| OTLP result | Response or exporter status |
| Storage/query result | Whether trace and spans are found |
| Queue baseline | Pre-test depth/lag |
| Latency baseline | Ingest and query p50/p95 if available |

Control data separates traces lost by the drill from traces dropped by sampling or uninstrumented paths. Do not use application request counts as expected span counts when each request creates multiple spans or sampling is active.

## 6. Scenario A: Storage Backend Unavailable

Objective: confirm how Jaeger/Collector reacts when storage cannot accept writes or serve reads.

### Preparation

1. Record backend endpoints, health, write latency, and disk/capacity.
2. Emit a test trace and confirm queryability.
3. Check exporter retry policies and queue capacity.
4. Determine whether storage recovers via failover or operator intervention.
5. Choose a time-bounded method to make the staging backend refuse connections.

### Fault Injection

Sever connections from Jaeger exporters to the backend or switch the test backend to unavailable. Do not delete data, volumes, or schemas. Keep Query operational if testing write paths alone; if one backend serves both read and write, note that both functions are impacted together.

### Observations

- Do exporter send failures and retries rise?
- Does queue depth grow and hit capacity limits?
- Do OTLP clients receive immediate errors or did Collector acknowledge enqueue?
- Does the receiver begin refusing spans when queues fill?
- Can Query service still read legacy traces?
- Do memory/disk spike abnormally as backlog accumulates?

### Recovery

1. Restore the backend or connectivity endpoint.
2. Confirm backend health and write readiness.
3. Watch exporter retries drop and queues drain.
4. Send a fresh trace to confirm ingestion.
5. Query traces sent before, during, and after the outage.
6. Reconcile span counts and duplicates.

Do not set infinite queues or retry durations to mask backend outages. If backend recovery exceeds your outage budget, decide whether to shed ingest, switch to another buffer, or accept bounded telemetry drops.

## 7. Scenario B: Network Disconnect Between Collector and Storage

Objective: distinguish a truly down backend from broken network paths to the backend.

Scenarios testable in staging:

- DNS fails to resolve backend hostnames.
- Network policy blocks egress from the Collector namespace.
- Firewall or security group drops the target port.
- Packet loss or high latency injection.
- Connection resets or dropped idle connections.

Apply network faults strictly to test workloads/namespaces. Never block shared nodes or subnets.

### Observations

- Does DNS resolution fail?
- Do TCP connects time out or get refused?
- Do TLS handshakes or certificate checks fail?
- Do exporters log connection errors or auth errors?
- Do retries trigger a connection storm?
- How fast do queues fill?
- Is the Query path impacted simultaneously?

### Recovery

Restore DNS/network policies/routes and verify fresh connections establish. Do not rely solely on ping or DNS checks; confirm exporters succeed and test traces reach storage. If connection pools hold stale broken sockets, verify whether exporters reconnect via retry policies or require a controlled restart.

## 8. Scenario C: Query Service Loses Storage Connectivity

Objective: verify user impact when ingestion continues working yet queries cannot read data.

In staging, sever Query service's path to storage independently if topology allows. Keep exporter/write paths running to observe whether new traces continue persisting.

Check:

- Does the UI load pages while search/trace lookup fails?
- Which HTTP/gRPC status does Query API return?
- Do Query logs record connection, timeout, or auth errors?
- Does storage read latency spike?
- Do new traces keep persisting during the Query outage?
- Post-recovery, are traces sent during that window queryable?

This scenario proves ingest and query are independent paths. When Query fails, never assume all telemetry is lost. Verify storage using an alternate Query instance or approved inspection tool once connectivity returns.

## 9. Scenario D: OTLP Receiver or Ingress Unavailable

Objective: verify how applications behave when unable to send spans to Jaeger.

Ways to inject faults in test environments:

- Scale the test receiver to 0 for a bounded window.
- Block routing from a test client to the OTLP endpoint.
- Point a test client to a wrong port to verify client timeout/error behavior.
- Intentionally break test TLS/authentication.

Observe:

- Does the SDK exporter retry or drop batches?
- Do `ForceFlush`/`Shutdown` report errors?
- Do applications see higher request latency due to synchronous exports?
- Does Collector/Jaeger receive buffered data once endpoints recover?
- Are duplicates created when old requests succeeded while responses dropped?

Recover by restoring the receiver/route, verifying exporter reconnection, and sending new test traces. If the SDK already dropped batches upon retry exhaustion, those traces cannot be recovered simply by bringing the receiver back up.

## 10. Scenario E: Kafka Broker or Consumer Disruption

Applies only if the live pipeline uses Kafka. Kafka introduces an asynchronous boundary, so test producer acknowledgements, consumer lag, and storage writes separately.

### Producer/Broker Outage

- Record producer errors and broker health.
- Make the test broker unavailable or reject produces.
- Observe exporter retries and queues.
- Restore the broker and confirm producers resend records.

### Consumer Outage

- Stop test consumers or reduce consumer capacity.
- Observe consumer lag, partition assignments, and retention.
- Restore consumers.
- Confirm records are read, written to storage, and offsets commit per designed semantics.

Never equate producer acknowledgement with storage acknowledgement. Records acknowledged by Kafka may still sit unwritten by Jaeger consumers. Verify both offsets and trace queries post-recovery.

## 11. Scenario F: Storage Disk Full or Near Capacity

Objective: test capacity alerts and behavior when the backend cannot accept writes.

Never fill real disks by writing arbitrary files onto shared nodes or volumes. Use low-quota test volumes or environments simulating write rejections.

Observe:

- Disk utilization and available bytes.
- Backend write errors.
- Compaction/WAL/journal behavior if applicable.
- Exporter retries and queue depth.
- Whether old trace queries still work.
- Whether retention cleanup keeps running.

Recover according to backend mechanics: expand volumes if supported, free space via supported retention/APIs, or restore capacity. Never manually delete internal data files while the backend runs. Once space recovers, verify writes and queries using both new and legacy Trace IDs.

## 12. Scenario G: Pod Restart, OOM, or Node Failure

Objective: verify which buffers survive restarts and which lose data.

Distinguish:

- Process restart inside the same container.
- Container restart inside a Pod.
- Pod rescheduled onto a different node.
- Complete node loss.
- Failed PersistentVolume detach/attach.

Questions to answer:

- Are batch processors and in-memory exporter queues lost?
- Are persistent queues re-mounted and resumed?
- Does the PVC remain `Bound` and re-attach cleanly?
- Does local PV node affinity strand Pods in `Pending`?
- Are uncommitted Kafka records replayed?
- Does Query service resume serving once new Pods turn `Ready`?

Never intentionally OOM-kill or delete PVCs in environments holding data you need to keep. Simulate with isolated test workloads and volumes, then reconcile Trace IDs emitted before and during restarts.

## 13. Designing a Drill Matrix

A simple matrix makes testing repeatable across teams:

| Scenario | Injected Fault | Detection Signals | Recovery Evidence |
|---|---|---|---|
| Storage unavailable | Backend rejects writes | Exporter errors, rising queues | New test traces written and queried |
| Network partition | Block exporter connections | Connection timeouts/resets | Connectivity restored, backlog drained |
| Query outage | Query cannot read storage | Query errors/latency | Old and new traces queryable |
| OTLP receiver outage | Client cannot reach receiver | SDK export failures | Exporter resends or logs drops |
| Kafka broker outage | Producer cannot produce | Produce errors | Records acked and consumed |
| Kafka consumer outage | Consumers stopped | Rising lag | Lag drops, offsets and storage reconciled |
| Disk pressure | Backend rejects writes | Disk usage/write errors | Capacity restored, writes succeed |
| Pod/node failure | Process or node stops | Restarts, readiness, volume events | Pods Ready, control traces intact |

Each scenario must record owner, observer, fault window, recovery duration, blast-radius cap, and stop triggers.

## 14. Measuring RTO and RPO for Tracing

RTO (Recovery Time Objective) is the target time to restore functionality. For Jaeger, two separate RTOs may apply:

- Ingest RTO: time until apps/Collectors successfully send traces again.
- Query RTO: time until operators can search and read traces again.

RPO (Recovery Point Objective) is the maximum acceptable data loss in time or data scope. For tracing, express this clearly:

- Test spans/traces sent yet unqueryable post-recovery.
- Time gap missing telemetry.
- Records lost or still pending in queues.
- Presence of duplicates/replays.

Example:

~~~text
Fault start:       10:00:00
Ingest restored:   10:04:00  -> ingest RTO = 4 minutes
Query restored:    10:07:00  -> query RTO = 7 minutes
Trace gap:         10:01-10:03
Lost test spans:   12 of 1,000
~~~

Numbers are illustrative. Never report trace RPO as “0” without reconciling test spans, queues, and storage. An OTLP request acknowledged upon enqueue does not prove durable persistence.

## 15. Backpressure, Retries, and Queues During Backend Outages

When the backend is unavailable, exporters retry and queue data. Observe:

- Queue capacity and queue utilization.
- Enqueue rate vs. drain rate.
- Retry counts, retry durations, and terminal errors.
- Collector memory/disk usage.
- Backpressure or refused spans at receivers.
- Time needed to drain backlogs after recovery.

If ingest rate is \(I\) spans/sec and export rate upon backend recovery is \(E\) spans/sec, backlogs shrink only when \(E > I\). If \(E\) barely equals \(I\), queues never drain while live traffic continues. During draining, you may need controlled capacity boosts, backend scaling, or upstream throttling.

Never raise retries indefinitely. Prolonged retries retain data too long, exhaust resources, and mask permanent errors such as schema mismatches or permission denials. Exhausting retry budgets must trigger alerts and handling procedures.

## 16. Ordered Recovery

A general recovery sequence:

1. Restore required networking, DNS, TLS, or credentials.
2. Confirm storage/Kafka backends are healthy and have capacity.
3. Restore exporters/consumers and verify fresh connections.
4. Watch queues/lag begin draining.
5. Restore OTLP receivers and routes if interrupted.
6. Emit fresh test traces.
7. Restore Query service and confirm storage reads succeed.
8. Query traces sent before, during, and after the outage.
9. Check for duplicates, missing spans, and residual backlogs.
10. Record actual RTO/RPO and update runbooks.

Exact ordering depends on topology. If Query fails while storage and ingestion remain healthy, Query can recover independently. If one backend serves both reads and writes, recover the backend first before evaluating both paths.

## 17. Post-Recovery Data Verification

Do not end a drill simply when Pods turn Ready. Use previously logged test traces:

- Are pre-outage traces still queryable?
- Were traces sent during the fault saved?
- Do post-recovery traces appear within expected visibility delay?
- Are span counts complete compared to test fixtures?
- Are parent-child relationships and timestamps consistent?
- Are there duplicate traces/spans from retries or replays?
- Does Query return accurate service/resource attributes?

If using Kafka, reconcile record counts, consumer offsets, and storage outputs. If using persistent queues, verify backlogs survived restarts and drained. If using memory-only buffers, document lost data as a known boundary.

Never rely solely on service-name searches to verify specific traces survived. Query by test Trace ID and verify expected span counts and attributes.

## 18. Observability Tools During Drills

Prepare these telemetry sources:

| Source | Information to Inspect |
|---|---|
| Jaeger/Collector metrics | Accepted/refused spans, exporter failures, queues |
| Jaeger/Collector logs | Connection errors, retries, component shutdowns |
| Storage metrics/logs | Availability, write/read latency, disk, rejected writes |
| Query metrics/logs | Request rates, latency, errors, timeouts |
| Kubernetes events | Pod restarts, `OOMKilled`, scheduling, PVC attaches |
| Network telemetry | DNS, connections, packet loss, TLS |
| Kafka metrics (if used) | Produce errors, lag, offsets, partition health |
| Synthetic traces | Trace IDs, span counts, and query results |

Exact metric names vary by Jaeger v2 distribution, Collector version, and exporter. Inspect metrics endpoints before relying on dashboards or alerts during a drill. Never take a metric from another Collector build and assume it exists in your current image.

## 19. Incident Response Runbook

When an alert fires:

### Step 1: Determine Scope

- Are ingest, query, or both affected?
- One service, one namespace, or system-wide?
- Are legacy traces queryable?
- Are new traces being accepted?

### Step 2: Locate the Failing Layer

- Inspect receivers and OTLP endpoints.
- Inspect processor drops and memory pressure.
- Inspect exporter errors/retries/queues.
- Inspect networking, DNS, TLS, and authentication.
- Inspect storage/Kafka health.
- Inspect Query service and ingress.

### Step 3: Mitigate Impact

- Avoid mass restarts while queues hold buffered data.
- Never delete PVCs or data directories.
- Shed load or adjust concurrency per runbook.
- Preserve logs/metrics needed for root-cause analysis.
- Notify application teams of telemetry gap windows.

### Step 4: Recover and Verify

- Restore the failing dependency.
- Monitor retries and queue drain.
- Emit fresh test traces.
- Query both old and new traces by ID.
- Reconcile missing/duplicate spans.

### Step 5: Close Incident

- Record timeline and RTO/RPO.
- Document lost or uncertain data windows.
- Identify root cause and contributing factors.
- File action items for capacity, alerts, retries, or architecture.

## 20. Drill Abort Conditions

The drill coordinator must halt fault injection if:

- Impact spreads beyond approved namespaces/services.
- Applications outside test scope experience degradation.
- Production data faces risk of loss or corruption.
- Queues, disk, or memory breach safety thresholds.
- The backend cannot recover via the prepared plan.
- Required alerts or administrative access fail.
- The team loses track of which target currently holds injected faults.

Halting a drill does not mean recovery is finished. After stopping faults, keep verifying networking, backends, queues, and test traces until safety is proven.

## 21. Post-Drill Report

The report should capture:

- Objectives and scope.
- Topology diagram and tested failure domains.
- Jaeger v2, Collector, storage, and Kubernetes versions.
- Fault start/end timestamps.
- Which alerts fired and detection delay.
- Impact on ingest, query, and users.
- Peak queue depth, peak lag, and drain time.
- Measured ingest RTO, query RTO, and actual RPO.
- Test Trace IDs and before/after span counts.
- Missing spans, duplicates, or indeterminate intervals.
- Recovery steps executed.
- What worked well and what needs improvement.
- Owners and due dates for action items.

Separate observed facts from hypotheses. For example, “exporter send failures rose after DNS stopped resolving” is evidence; “DNS was the sole root cause” requires log confirmation and ruling out concurrent faults.

## 22. Drill Cadence and Maturity

You do not need to break everything weekly. Schedule drills by risk significance:

- After storage backend or exporter changes: drill backend outage and restore.
- After network policy/ingress changes: drill connectivity failures.
- After Kafka topology changes: drill broker and consumer interruptions.
- After Kubernetes StorageClass or StatefulSet changes: drill rescheduling/volume recovery.
- Periodically: validate runbooks, synthetic traces, and recovery access rights.

Start with simple scenarios, small scopes, and short windows. Increase complexity only after the team recovers reliably with data proof. Every drill must produce owned action items; never repeat a drill without closing prior findings.

## 23. Pre-Drill Checklist

- Jaeger v2 topology and failure domains documented.
- Ingestion path and query path distinguished.
- Staging/canary scope and fault targets pinpointed.
- Test Trace IDs and baseline span counts ready.
- Baseline metrics/logs and dashboards prepared.
- Retry, queue, retention, and acknowledgement semantics understood.
- Backups/restores and authorized recovery personnel ready.
- Max duration, stop criteria, and rollback ready.
- Coordinator and observers assigned.
- Fault injection strictly bounded to approved scope.

## 24. Post-Recovery Checklist

- Backend, networking, and endpoint health stabilized.
- Receivers accept OTLP cleanly.
- Exporter retries dropped and queues/lag draining or back at baseline.
- Query service reads storage cleanly.
- Pre-outage traces remain queryable.
- Traces emitted mid-fault reconciled.
- Fresh post-recovery traces appear.
- Missing/duplicate spans documented.
- Ingest RTO, query RTO, and RPO calculated.
- Alerts returned to normal.
- Runbooks and action items updated.

## 25. Conclusion

Backend outage and disconnect drills reveal precisely where traces stall: applications, OTLP receivers, processors, exporters, networking, Kafka, storage, or Query service. Ingestion and query are distinct functions; one can fail while the other keeps running. Therefore, rely on test Trace IDs, per-tier metrics, and post-recovery storage/query checks to prove whether data survived.

In Jaeger v2, drill within isolated scopes, bound impact, measure RTO/RPO, watch retries/backpressure/queues, and recover in topology-appropriate order. Close out only after old traces, mid-outage traces, and fresh traces are reconciled. Turn drill findings into concrete improvements to alerts, capacity, backups, retry policies, or architecture so real incidents resolve faster and more safely.
