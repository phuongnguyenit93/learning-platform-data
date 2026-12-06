# Determining How to Diagnose When the Observability System Itself Is Disrupted

When dashboards stop updating, logs stop appearing, or alerts fail to reach on-call engineers, operations teams lose part of the tooling they normally rely on to diagnose production. A blank chart does not prove a service has stopped; it could mean the application is not emitting telemetry, collectors have failed, network transport is congested, the backend is not ingesting data, or the query interface is experiencing an outage. Conversely, a dashboard still showing old data does not mean the system is healthy.

The observability platform is itself a production system with its own components and dependencies: application instrumentation, agents/collectors, networks, queues, ingestion endpoints, processors, storage, query engines, dashboards, rule evaluation, and notification channels. If these components themselves are disrupted, teams need an independent diagnostic approach to locate the last working hop, estimate the missing telemetry window, and recover in a controlled manner.

Within the `DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS` module, the ability to diagnose observability outages is part of readiness. Services must know how to sustain minimal awareness of their own health even when the telemetry platform fails. The Operational Readiness Review (ORR) must inspect failure domains, independent signal sources, monitoring-of-monitoring alerts, degraded modes, runbooks, and drill evidence.

## 1. Distinguish Application Incidents from Observability Incidents

When telemetry disappears, at least three possibilities exist:

1. **The application or infrastructure actually failed:** processes stopped, nodes lost connectivity, requests errored, or dependencies went down; telemetry vanished because the emitter stopped.
2. **The telemetry path is disrupted:** the application is still serving requests, yet SDKs, agents, collectors, networks, or backends cannot deliver data.
3. **Both occurred simultaneously:** the application degraded and the telemetry pipeline was also impacted, leaving teams without enough data to determine scope.

Never conclude "the service is healthy" merely because no alerts fired; never conclude "the service is down" merely because dashboards have no new points. Verify using at least one source independent of the suspected pipeline.

### 1.1. Easily Confused Symptoms

| Symptom | Possible Observability Failure | Possible Application/Infra Failure | Initial Way to Distinguish |
|---|---|---|---|
| Dashboard has no new data | Query backend, ingestion, or collector stopped | Telemetry-emitting instance or node stopped | Run external synthetic requests and check independent heartbeats |
| Metrics frozen at one value | Scrape/export stopped updating, timestamps delayed | Application hung while process remains alive | Compare external probes, real requests, and sample timestamps |
| Logs not appearing | Agent/file tailer, buffer, or log backend failed | Application stopped logging or process is not running | Check local logs, file descriptors, agents, and log canaries |
| Traces missing spans | SDK/exporter, sampling, or collector drops | Requests did not traverse expected code paths | Send known canary trace and compare gateway requests |
| No alerts despite bad SLIs | Rule evaluator, notifier, or routing failed | Input metrics do not accurately reflect failures | Check independent alert tests and rule evaluation data |
| Alerts arrive late | Queue, evaluation lag, or notification provider slow | Source event was detected late | Compare event, ingest, and delivery timestamps |
| One region lost telemetry | Collector, network, or regional endpoint failed | Region or workload actually lost connectivity | Check from probes outside the region and another control plane |

### 1.2. Use Independent Signals to Verify the Service

When primary observability is unreliable, prioritize sources not sharing the same pipeline:

- External synthetic transactions traversing DNS, TLS, load balancers, and APIs like real users.
- Health endpoints or service status queried directly over an independent network path.
- Metrics provided by the cloud/platform control plane, such as instance states, load balancer health, or managed database status.
- Local logs or log files on nodes, if accessible and authorized.
- Business checks from adjacent systems, such as transaction states or queue acknowledgements.
- Reports from users, support, partners, or dependent teams.
- Audit logs from identity, network, storage, or control planes.

Each source has limits. Internal health endpoints do not prove users can reach the service; cloud metrics do not prove business logic is correct; local logs can be lost if nodes die. Combining sources reduces the risk of false conclusions.

## 2. Understand the Telemetry Path and Failure Domains

To find where a break occurred, know which components observability data traverses. A common pipeline looks like:

```mermaid
flowchart LR
    A[Application instrumentation] --> B[SDK / local exporter]
    B --> C[Agent or sidecar collector]
    C --> D[Gateway / message queue]
    D --> E[Ingestion API]
    E --> F[Processor / enrichment]
    F --> G[Metrics, logs, traces storage]
    G --> H[Query API / dashboard]
    G --> I[Alert rule evaluator]
    I --> J[Notification / on-call]
    K[External synthetic watchdog] --> L[Independent alert channel]
    J --> M[Responder]
    L --> M
```

Not every system contains all layers above. A managed platform may bundle ingestion, processing, and storage; self-managed systems may span multiple clusters. Draw your actual deployed topology and document owners, regions, networks, identities, quotas, and dependencies for each layer.

### 2.1. Sources and Instrumentation

Sources include applications, runtimes, hosts, containers, databases, gateways, and platform components. Failures can start from:

- Uninitialized SDKs or misconfigured exporter endpoints.
- Expired credentials, certificates, or telemetry write permissions.
- Sampling or filter changes stripping required data.
- Instrumentation throwing exceptions or blocking processing flows.
- Agents unable to read files, sockets, or runtime metrics.
- New library versions incompatible with collectors.

To diagnose, check generated telemetry counts, exporter errors, dropped records, retries, and source timestamps. If an application emits no telemetry, distinguish a stopped application from broken instrumentation.

### 2.2. Agents, Sidecars, and Collectors

Collectors receive data from workloads, batch it, add metadata, filter, or forward it to backends. Common failures:

- Collector process stopped, crash-looping, or starved of CPU/memory.
- Receiver failed to bind port or receives no traffic.
- Internal queue full, exporter timing out, or retrying continuously.
- File tailer lost read position, permissions changed, or disk spool filled.
- Misconfigured processor stripping needed attributes or bloating records.
- Collector upgrade incompatible with protocol or schema.

Monitor collector health, receiver accepted/refused, exporter sent/failed, queue size, queue capacity, retries, dropped records, process restarts, and resources separately. A collector reporting `healthy` at the process level may still fail to ship telemetry.

### 2.3. Transport, Gateways, and Queues

Transport can fail due to DNS, TLS, firewalls, routing, proxies, quotas, or network partitions. If message queues are used, queues can fill, consumer lag can grow, or messages can go to dead-letter queues.

Check from both ends: can collectors reach the endpoint, is the endpoint receiving requests, are queue backlogs rising, and are consumers making progress? Distinguish pre-send timeouts, authentication errors, HTTP error responses, throttling, and message acknowledgement failures.

### 2.4. Ingestion and Processing

Ingestion APIs may fail due to rate limits, quotas, authentication, schema validation, or capacity. Processors can bottleneck on enrichment, parsing, cardinality, or schema changes.

Monitor request rates, accepted/rejected counts, status codes by class, ingest latency, processing lag, batch sizes, retries, and dead-letters. If ingestion reports success yet the backend cannot query data, inspect the processing and storage layers next.

### 2.5. Storage, Indexing, and Querying

Data may be ingested yet fail to appear on dashboards because:

- Storage writes or index builds failed.
- Disks, object stores, databases, or shards exhausted capacity.
- Retention/lifecycle policies deleted data prematurely.
- Query engines timed out, cached stale queries, or access permissions changed.
- Skewed timestamps placed data outside the viewed time window.
- Label/schema changes caused dashboard queries to mismatch.

Compare ingest timestamps against query results, search for a known canary record by ID or marker, and run simple direct API queries if authorized. Never rush to restart storage or delete indexes before evaluating data loss risk.

### 2.6. Rule Evaluation and Notification

Alerting is a separate path after data is stored or queried. Metrics may be complete while the rule evaluator stops; rules may run while notifiers fail to send; providers may send while routing or escalation is wrong.

Inspect:

- Rule evaluation timestamps, durations, errors, and rule states.
- Alert queues, deduplication, grouping, and suppression.
- Notification delivery attempts, provider responses, and retries.
- Routing keys, team ownership, schedules, and escalation policies.
- Whether backup channels work when primary channels fail.

Successfully sending a test alert from the UI does not prove the path from metrics to on-call works. Verify end-to-end using canary signals.

## 3. Design Monitoring-of-Monitoring

The observability system should never be the sole authority determining whether it has gone down. If dashboards, rule evaluators, and notifications share one backend, a backend outage can simultaneously wipe out data and alerts about that outage.

### 3.1. Independent Heartbeats

A workload or synthetic agent periodically sends heartbeats with identifiers and timestamps. An independent watchdog monitors heartbeat arrivals; if none arrive within the defined window, it sends an alert over a separate channel.

Heartbeats should traverse most of the real telemetry path to test end-to-end. Checking only the collector process misses storage or query failures. Multiple canaries can be used:

- Metric canary with known value and labels.
- Log canary containing a unique marker without sensitive data.
- Trace canary traversing a controlled test flow.
- Alert canary triggering a rule and reaching designated test recipients.

The watchdog should reside in a different failure domain from the primary observability platform—such as a separate account, region, network, or provider. If the watchdog sends alerts through the very notification service under test, both can fail together and create false assurance.

### 3.2. Measure Data Freshness and Latency

A pipeline may still deliver data yet lag too far for incident response. Therefore, measure:

- **Source-to-ingest lag:** difference between creation time and backend receipt time.
- **Ingest-to-query lag:** time from ingest until queryable.
- **Alert delivery latency:** from condition onset until the recipient is notified.
- **Heartbeat age:** time since the last successful heartbeat.
- **Data completeness:** percentage of expected records/samples reaching the backend.

Synchronize clocks and track clock skew. If source timestamps drift, lag metrics can appear negative or artificially high. Cross-check with server receive times and monotonic durations where appropriate.

### 3.3. Test Each Layer with Canaries

A good canary answers "how far did the data get?" rather than just "is monitoring green?". For example, emit a metric with a unique marker, confirm the collector received it, ingestion accepted it, queries return the exact marker, and the watchdog receives the result within SLA. Log and trace canaries can work similarly.

Canaries should run at low frequency with non-sensitive data and be excluded from business SLIs. When a test fails, record the timestamp and the last confirmed successful hop to shorten isolation time.

### 3.4. Monitor Alerts and Communication Channels

The alerting path needs periodic independent testing:

1. Generate a test event via a dedicated rule or endpoint.
2. Confirm the rule evaluator receives the event.
3. Confirm the notification provider accepts delivery.
4. Confirm the right on-call/team receives the test notification.
5. Record results, timings, and errors in an independent tracking system.

Do not spam real incident channels with frequent test alerts if they cause noise. Use test routes or agreed drill schedules, while still testing actual production routing and escalation mechanics.

## 4. Identify Sources of Truth When Telemetry Is Missing

When the observability system loses partial or full data, teams must know which sources remain trustworthy and their limitations. Prepare this in runbooks ahead of time.

### 4.1. Alternative Sources and Answerable Questions

| Source | What It Can Verify | Limitations |
|---|---|---|
| External synthetic checks | Whether users can reach primary flows | Does not fully explain internal root causes |
| Load balancers/gateways | Request counts, status codes, upstream health | May miss backend business failures |
| Cloud/platform control plane | Instance, node, managed service, and network resource states | Does not prove application logic or data correctness |
| Host/container local state | Processes, current CPU/memory, log files, and agents | Lost if nodes become unreachable; data may remain unshipped |
| Database native diagnostics | Connections, queries, replication, locks, and transaction states | Covers database only and may require special permissions |
| Queue/broker admin metrics | Depth, consumer lag, acks, and dead-letters | Does not confirm downstream finished business work |
| Audit logs | IAM, config, network, deploy, and admin changes | Usually not complete real-time telemetry |
| Support/user reports | Real impact and customer scope | Delayed, biased, and inconsistent information |

### 4.2. Maintain Minimum Diagnostic Tooling

On-call teams need pre-provisioned access to:

- Platform CLI or console to view resource states and events.
- Health/synthetic endpoints protected by appropriate identities.
- Local logs or journals with retention sufficient for short-term debugging.
- Read-only query tools for databases, queues, or gateways where possible.
- Owner directories, incident channels, and vendor contact details.
- Topology documentation, dependency maps, and release history.

Do not wait until monitoring is down to request access. Emergency permissions must be pre-provisioned via policy, audited, and time-bound; break-glass accounts must be controlled and tested regularly.

### 4.3. Document Blind Spots

During an incident, explicitly record:

- Lost telemetry types: metrics, logs, traces, alerts, or everything.
- Affected workloads, regions, tenants, or time windows.
- Timestamp of last reliable data.
- Alternative sources used and confidence levels.
- Conclusions that cannot yet be verified.
- Operational decisions made while lacking evidence.

This prevents incoming responders from misreading stale dashboards as current state and helps post-incident reviews identify blind spots to fix.

## 5. End-to-End Diagnostic Sequence

A clear sequence prevents changing multiple components at once and destroying evidence.

### Step 1: Confirm Symptoms and Scope

Identify who reported the issue, affected dashboards/panels or alerts, start time, which data stopped updating, and affected regions/workloads. Check for recent releases, config changes, certificate rotations, quota changes, or platform incidents around that time.

### Step 2: Verify the Service via Independent Sources

Run synthetic transactions or external checks. Cross-check gateways/load balancers, instance states, and dependencies. Initially classify as application failure, observability failure, or insufficient data to conclude.

### Step 3: Check Heartbeats and Canaries

Identify the last received heartbeat and the last canary to traverse the entire pipeline successfully. If metric canaries reach storage while alert canaries fail to reach on-call, focus on rules/notifications; if they fail to reach ingestion, move back toward collectors/transport.

### Step 4: Locate the Last Working Hop

Trace hop by hop: source → SDK/exporter → agent/collector → network/queue → ingestion → processor → storage/index → query/dashboard → rule → notification. Use request IDs, markers, timestamps, or appropriate counters. Find the first layer where inputs do not match outputs.

### Step 5: Check Capacity and Dependencies

Inspect queue fullness, disk, CPU/memory, connections, quotas, certificates, DNS, IAM, KMS, and network. Determine whether the failure is single-region or global; a failed collector may be local, whereas an expired credential can impact every region.

### Step 6: Preserve Evidence and Limit Blast Radius

Save local logs, events, config versions, queue depths, and timestamps. Do not flush queues, restart whole clusters, delete indexes, or enable unbounded retries before knowing the impact. If changes are needed, log change/incident events and who executed them.

### Step 7: Recover Layer by Layer

Fix the root layer, verify canaries across the entire pipeline, and only then ramp ingestion back up or replay backlogs. When needed, switch to backup signal sources and clearly announce observability is degraded.

### Step 8: Assess Lost Data and Close the Incident

Quantify uncollected or unqueryable data windows; determine whether replay from spools is possible. Update dashboards, alerts, runbooks, and dependent users. Close only once fresh telemetry and end-to-end alerting work—not merely when collector processes report healthy.

```mermaid
flowchart TD
    A[Dashboard/alert/telemetry disrupted] --> B[Identify start time and scope]
    B --> C[Verify application via independent sources]
    C --> D{Signs of application failure?}
    D -->|Yes| E[Coordinate service and observability incidents in parallel]
    D -->|Unclear or appears healthy| F[Check heartbeats and canaries]
    E --> F
    F --> G[Trace source, collector, transport, ingest, storage, query, alert]
    G --> H[Locate last working hop]
    H --> I[Check capacity, permissions, network, and dependencies]
    I --> J[Remediate with control, preserve evidence]
    J --> K[Replay backlog and verify canary end-to-end]
    K --> L{Are telemetry and alerts reliable?}
    L -->|No| G
    L -->|Yes| M[Assess data gap, update incident and runbook]
```

## 6. Degraded Mode When Observability Is Unavailable

Observability cannot always be restored immediately. Services must know what can proceed and what must be restricted when monitoring visibility is lost.

### 6.1. Define Minimum Observability Level

For each service, define the minimum signals needed to operate safely, such as:

- Synthetic availability for critical user flows.
- Error rates and latency at gateways or load balancers.
- Basic process/node health and resource saturation.
- Database/queue status and critical flow backlogs.
- Out-of-band alerts for SLOs or dead-man heartbeats.
- Audit logs for deployments, configs, and administrative permissions.

If detailed dashboards are down while minimum signals remain active, the service may continue temporarily at the discretion of the Service Owner/Incident Commander. If even verifying critical transactions or detecting errors is lost, consider halting rollouts, pausing changes, or shedding risky features.

### 6.2. Prevent Telemetry from Breaking Applications

Applications should never block business requests indefinitely just because exporters fail to ship telemetry. SDK/exporter design requires:

- Asynchronous shipping with short timeouts.
- Memory/disk-bounded buffers.
- Retries with backoff and jitter.
- Policy-driven drops or sampling when buffers fill.
- Internal metrics for dropped records and exporter failures.
- Never recursively logging telemetry errors into the same failing pipeline.

For audits or events requiring durable business retention, never treat best-effort telemetry as an audit store. Use dedicated storage/audit systems with appropriate durability and controls.

### 6.3. Local Buffering and Spooling

Buffers can hold telemetry temporarily during backend outages. Specify:

- Maximum capacity and retention duration.
- Data types prioritized for retention.
- Encryption, read permissions, and spool storage location.
- Behavior when disks fill or nodes restart.
- Replay, deduplication, and resend rate limits.
- Handling of expired or obsolete records.

Never use unbounded disks or infinite buffers. Full spools can exhaust filesystems and crash the application itself. If data must drop, record counts and loss intervals using an independent counter or event if possible.

### 6.4. Controlled Telemetry Load Shedding

When backends lack capacity, reduce trace sampling, lower non-essential log levels, or pause expensive enrichment. Retain essential signals for incidents and security. Every change requires an owner, expiration, and plan to restore sampling afterward.

Do not blindly cut sampling or disable logs. If an incident needs forensics or audits, losing data increases risk. Classify telemetry by purpose, priority, and retention obligations beforehand.

### 6.5. Time-Bound Manual Procedures

If the main platform is down, teams can fall back to:

- Synthetic checks and direct checks from an independent host.
- Cloud consoles or control-plane metrics.
- Local logs and diagnostics on accessible nodes.
- Read-only business checks and reconciliation against source systems.
- Manual logging of timestamps, results, operators, and decisions.

Manual procedures require a unified template or log location, an owner, and a time limit. Once observability recovers, backfill key operational events so incident timelines stay continuous. Never let manual workarounds become permanent.

## 7. Recover the Telemetry Pipeline Safely

Recover layer by layer in order and verify data before reopening full load. If a backend just recovered while every collector replays backlogs simultaneously, that replay surge can overload the backend again.

### 7.1. Fix the Root Layer First

Confirm the failing dependency is resolved: credentials/certificates, DNS/network, quotas, storage capacity, schemas, or configs. Compare config versions against the last known good revision. Change one variable at a time when possible to preserve root-cause clarity.

### 7.2. Ramp Load Back in Stages

Reference sequence:

1. Recover one collector or canary workload.
2. Confirm ingest and query for metric/log/trace canaries.
3. Recover a subset of workloads or one region.
4. Replay backlogs with bounded concurrency and rate limits.
5. Monitor queue depth, ingest lag, storage writes, and query latency.
6. Gradually expand to all emitters.
7. Verify rule evaluation and notifications end-to-end.

Do not simultaneously raise collector counts, batch sizes, and retry concurrency without monitoring backend capacity. Critical telemetry may need priority first while expired records are discarded per policy.

### 7.3. Replay, Duplicates, and Data Ordering

Replays can create duplicates or out-of-order arrivals. Systems must account for each signal's semantics:

- Metrics may require original timestamps, temporality, and duplicate-sample rules.
- Logs require event IDs or metadata to avoid double-counting in analytics.
- Traces require stable trace/span IDs and preserved original timestamps.
- Alert events require deduplication so storms of stale notifications do not fire.

Not all telemetry needs full replay. Some real-time data loses value after a few hours; audit or security events may carry distinct retention mandates. Base replay policies on data type and retention.

### 7.4. Verify Completeness After Recovery

Compare emitted, collector-accepted, backend-ingested, and queryable record/sample counts across time windows. Cross-check heartbeats, queue offsets, and spool metadata. If a window cannot be recovered, mark the data gap rather than interpolating a continuous chart line that misleads viewers into thinking nothing happened.

Inspect alert rules once data flow resumes. A rule might still be muted, silenced, or misconfigured from the incident. Confirm notification routes and verify the actual on-call engineer receives a test alert.

## 8. Health Indicators for the Observability Platform Itself

Observability platforms require their own SLIs/SLOs. Indicators should measure end-to-end and per-layer to distinguish UI availability from data completeness.

### 8.1. Suggested SLIs

| Group | SLI | Meaning |
|---|---|---|
| Source coverage | Ratio of workloads sending timely heartbeats/canaries | How many telemetry sources remain connected |
| Delivery availability | Ratio of canaries reaching the backend | Are transport and ingestion working? |
| Freshness | p95/p99 source-to-query lag | Is data fresh enough for investigation? |
| Completeness | Ratio of expected records/samples received | Is data loss exceeding thresholds? |
| Collector health | Queue utilization, exporter failures, dropped records | Are collectors keeping pace with emitters? |
| Backend health | Ingest errors, storage writes, index/query latency | Can the backend write and query? |
| Alert reliability | Ratio of alert canaries reaching right recipients on time | Is the alerting path working end-to-end? |
| Recovery | Time to restore pipelines and replay backlogs | How quickly are observability outages resolved? |

### 8.2. Set Observability SLOs

SLOs can specify the percentage of canaries reaching queries within a timeframe, maximum lag for critical data, and percentage of test alerts delivered on time. For instance, an organization may require 99% of metric canaries to appear in queries within 2 minutes; logs/traces may carry different thresholds depending on cost and purpose.

Thresholds must reflect incident response needs and platform capabilities rather than generic defaults. Define denominators, measurement windows, maintenance handling, missing canaries, and exceptions. Aggregate SLOs must never mask a region or critical workload losing telemetry.

### 8.3. Monitor Capacity and Growth

Track ingestion bytes/second, samples/second, active time series, log volume, trace spans, queue depths, storage growth, index sizes, query concurrency, and retention. High cardinality, log bursts, or increased trace sampling can degrade backends even with fixed host counts.

Capacity forecasts should account for traffic growth, new workloads, releases adding instrumentation, retention, and post-outage replay windows. Maintain headroom for bursts and recovery rather than running backends continuously near limits.

## 9. Protect Observability and Diagnostic Data

During pipeline outages, teams may route logs to local files or enable debug logging to investigate. These actions elevate data exposure and disk exhaustion risks if unbounded.

Required controls:

- Never log passwords, tokens, secrets, private keys, or sensitive payloads.
- Encrypt spools and restrict read permissions on local diagnostics.
- Enforce retention and rotation for local logs; monitor disk usage.
- Control who can enable debug mode, alter sampling, or change exporter endpoints.
- Audit config changes, alert suppressions, dashboard permissions, and admin actions.
- Protect credentials between collectors and backends; use certificates/identities with lifecycles.
- Never expose detailed diagnostic endpoints to the Internet or untrusted networks.
- When exporting data for incidents, bound scope, recipients, and retention duration.

An observability outage is no excuse to bypass data protection policies. If temporary verbose logging is required, document scope, expiration, owner, and rollback steps.

## 10. Runbooks When the Observability System Is Disrupted

Runbooks must remain usable when primary dashboards are inaccessible. Therefore, keep copies of instructions and contact details outside the observability platform itself.

### 10.1. When Metrics Are Missing or Dashboards Are Stale

1. Record the timestamp of the last reliable sample and affected dashboards/queries.
2. Run synthetic transactions from an independent source to verify the service.
3. Check heartbeats, exporter errors, and collector queues on a representative workload.
4. Check ingestion endpoints, quotas, auth, network, and storage writes.
5. Query canary markers directly if the query API still responds.
6. Switch to cloud/platform metrics or local diagnostics if needed.
7. Announce that data freshness is degraded and never treat stale charts as live state.

### 10.2. When Logs or Traces Are Missing

1. Identify scope across sources, agents, file tailers, or SDKs.
2. Inspect file permissions, disks, spools, exporter retries, and drop counts.
3. Inspect sampling/filters/schemas and recent changes.
4. Use local logs, gateway access logs, or independent audit logs to supplement timelines.
5. Preserve spools and avoid restarting/wiping agents before saving needed evidence.
6. After recovery, verify log/trace canaries and document the data-loss window.

### 10.3. When Alerts Do Not Reach On-Call

1. Check out-of-band heartbeat watchdogs and test notification routes.
2. Verify rule evaluation, alert queues, suppressions/silences, and routing keys.
3. Check provider responses, quotas, credentials, and on-call schedules.
4. Use approved backup communication channels to announce active incidents.
5. Confirm responders actually received information via acknowledgement rather than trusting "sent" status alone.
6. Restore end-to-end test alerts and verify escalations.

### 10.4. When Collectors or Backends Are Overloaded

1. Check queues, disks, memory, CPU, ingestion rates, and storage writes.
2. Prioritize critical telemetry; trim sampling or enrichment per policy.
3. Throttle replays/retries and keep buffers within allowed capacity.
4. Scale capacity or restore underlying dependencies via change processes.
5. Ramp telemetry traffic in batches while watching lag.
6. Confirm no abnormal drops or duplicates occur.

### 10.5. Minimum Information to Record in an Incident

- Incident ID, start/end timestamps, and incident coordinator.
- Affected observability components and failure domain.
- Affected workloads, regions, signal types, and telemetry gap window.
- Service status verified via independent sources.
- Last working hop in the pipeline.
- Data buffered, replayed, dropped, or indeterminate.
- Config/capacity actions taken and approvers.
- Alert fallbacks, owners, operational decisions, and residual risks.
- Recovery evidence for canaries, queries, and notifications.

## 11. Example: Collector Stops Shipping Telemetry While Checkout Keeps Working

Suppose the checkout service continues processing orders normally per synthetic tests, yet metrics dashboards stop updating and alert rules fail to detect issues. A certificate change prevented collectors from authenticating with the ingestion gateway.

**Detection:** an independent watchdog misses metric canaries for three consecutive windows and alerts via a backup on-call channel. External synthetic checkouts continue succeeding; load balancers show healthy upstreams. The team classifies this as an observability incident while continuing to monitor the service via independent sources.

**Isolation:** collectors across multiple workloads report TLS/authentication failures; local queues climb without yet filling. The ingestion gateway records no valid requests. Backend queries still serve older data, making dashboards look normal unless timestamps are inspected.

**Remediation:** Platform/Security verify the certificate chain and collector identity permissions; deploy new certificates in batches starting with a canary collector. The team confirms metric, log, and trace canaries appear in queries, then rolls out to remaining collectors.

**Replay:** backlogs replay under bounded concurrency. The team watches queue depths, ingest lag, and storage capacity to avoid triggering a secondary overload. Test alerts traverse from canaries through rule evaluation to the exact on-call recipient.

**Closure:** document the missing telemetry window and affected workloads; compare spool metadata to estimate replayed versus lost data. Record dashboard gaps, add certificate expiry alerts, and create an action item for collector authentication watchdogs. Inform the Service Owner that application health during the incident was verified via synthetic and control-plane evidence.

This example shows why application status must be separated from observability status. A service can keep running while observability tools fail; teams must maintain independent signal sources and explicitly document evidence limits.

## 12. Evidence in the Operational Readiness Review

ORR must verify the observability platform can be diagnosed and operated when it fails itself. Evidence should include:

| Item | Evidence to Inspect | Readiness Question |
|---|---|---|
| Topology/failure domain | Diagrams of source, collector, transport, ingest, storage, query, alert | Are every hop, owner, and dependency known? |
| Independent signals | Synthetic checks, cloud/control-plane metrics, external watchdogs | Can the service be verified if main dashboards fail? |
| Monitoring-of-monitoring | Heartbeats, metric/log/trace canaries, and alert canaries | Can silent pipelines or broken notifications be detected? |
| Freshness/completeness | Ingest lag, query lag, dropped counts, and data gaps | Is it clear how delayed or incomplete telemetry is? |
| Degraded mode | Buffer/spool limits, sampling policies, manual fallbacks | Does the app stay safe when exporters/backends fail? |
| Recovery | Runbooks, replay plans, rate limits, and capacity headroom | Can recovery occur without causing a second overload? |
| Alert routing | Test events, provider deliveries, and on-call acknowledgements | Do alerts reach the right people over independent channels? |
| Security | Spool encryption, local log retention, access audits | Do backup diagnostics protect sensitive data? |
| Ownership | Platform owner, service owner, observability on-call, escalation | Who coordinates and who confirms service health? |
| Exercises | Results from collector/backend/alert outage drills | Have runbooks been practiced with remediation actions? |

### Readiness Checklist

- [ ] Up-to-date telemetry pipeline diagrams and dependency/failure domain maps exist.
- [ ] Independent synthetic or control-plane sources exist to verify service health.
- [ ] Heartbeat watchdogs exist independent of the same backend and notification path.
- [ ] End-to-end metric/log/trace canaries and alert canaries exist.
- [ ] Freshness, completeness, queues, dropped records, and alert delivery lag are monitored.
- [ ] Runbooks explain how to locate the last working hop.
- [ ] On-call teams have pre-provisioned access to local diagnostics and control planes.
- [ ] Exporters do not block applications; buffers/spools have explicit limits and drop policies.
- [ ] Degraded modes and minimum signal sets exist for critical business flows.
- [ ] Procedures exist to trim sampling/enrichment and restore after incidents.
- [ ] Replays have rate limits, duplicate handling, and backend capacity protection.
- [ ] Backup alerts have owners, escalations, and periodic testing.
- [ ] Local logs/spools are encrypted, rotated, and access-controlled.
- [ ] Procedures exist to record telemetry gaps and communicate evidence limits.
- [ ] Critical failure modes have been drilled and open actions closed.

If an independent signal or backup alert channel is missing, explicitly document the blind spot and compensating controls. For services with strict SLO requirements, losing health verification capability can justify halting rollouts or restricting production changes until minimum signal sources are restored.

## 13. Common Mistakes

- **Using dashboards to monitor the dashboards themselves:** a shared backend outage wipes out both data and alerts. Use out-of-band watchdogs.
- **Treating missing metrics as zero traffic:** emitters or pipelines may have failed. Verify via synthetics and gateways.
- **Checking only collector processes:** a live process does not prove data reaches storage and queries. Use end-to-end canaries.
- **Checking only that alert APIs return success:** providers may accept requests without delivering to responders. Verify actual acknowledgements.
- **Not measuring freshness:** dashboards showing stale data mislead viewers about current state. Display last sample timestamps and ingest/query lag.
- **Unbounded retries:** can fill queues, disks, or backends. Use backoff, jitter, and bounded buffers.
- **Replaying everything at once:** just-recovered backends overload again. Ramp load in batches and prioritize critical telemetry.
- **Restarting or flushing before preserving evidence:** destroys queues/spools and obscures root causes. Record state before making changes.
- **Enabling debug indefinitely:** inflates log volume and sensitive data exposure. Set owners, expirations, retention, and rollback criteria.
- **Failing to prepare backup access:** discovering during an incident that on-call cannot reach cloud consoles or nodes. Provision and test permissions beforehand.
- **Failing to distinguish telemetry from audits:** best-effort logs can drop and cannot replace durable audit stores. Separate storage requirements by purpose.
- **Failing to mark data gaps:** charts interpolating across missing intervals lead readers to assume system stability. Mark gaps and bound conclusions.
- **Not running drills:** runbooks may be outdated or depend on the very dashboards that are down. Test failure modes and independent communication channels.

Diagnosing observability disruptions depends on understanding the telemetry path, verifying services through independent sources, and monitoring the pipeline itself via out-of-band watchdogs and canaries. When runbooks locate the last working hop, buffers and replays are bounded, data gaps are recorded, and owners know how to transition into degraded mode, operations teams can still make safe decisions while restoring the observability platform. That evidence enables ORR to assess the ability to maintain awareness and incident response even when monitoring tools fail.
