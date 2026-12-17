# Incident Response Procedures, Operational Ownership, and Evidence Preservation

Jaeger v2 is a key link in distributed observability: applications generate spans, OpenTelemetry SDKs or agents export OTLP, Collector pipelines ingest and process data, exporters write to storage, and Query and UI serve searches. Failures at any tier can cause traces to drop, arrive late, fail queries, or display broken relationships across services. A strong operational process enables on-call teams to scope impact quickly, route tasks to the right owners, preserve evidence, and verify recovery using verifiable data.

This procedure applies not only when Jaeger goes completely dark. It also covers degraded ingestion, unexpected span drops by sampling or processors, rising Kafka consumer lag, storage bulk rejections, slow Query responses, expired credentials, cross-tenant leakage, and upgrade-induced behavioral shifts. Every incident needs a coordinator, a shared source of truth, clear timestamps, and documented decisions.

## 1. Purpose and Scope of the Procedure

The goal is to restore trace ingestion and queryability within agreed RTO/RPO bounds while preserving enough evidence to explain what happened. Scope spans all components directly involved in tracing:
- Applications, SDKs, and auto-instrumentation generating spans, injecting/extracting trace context, and exporting OTLP.
- Collector/Jaeger v2 receivers, processors, exporters, extensions, and queues.
- Kafka or intermediate message buffers if used in the architecture.
- Ingesters/consumers writing traces to storage when Kafka is used.
- OpenSearch/Elasticsearch or other deployed storage backends.
- Jaeger Query, UI, ingress, gateways, authentication, and authorization.
- Kubernetes Deployments, Services, ConfigMaps, Secrets, NetworkPolicies, nodes, and volumes.
- Related dashboards, alerts, logs, sample traces, change records, and backups/snapshots.

Scope must map each subsystem to its owning team. An incident may involve multiple teams, yet every action needs one execution owner and one central coordinator.

## 2. Incident Classification and Severity Levels

Classify by user and data impact, not solely by failed Pod counts. Jaeger UI loading cleanly while ingestion silently drops traces system-wide can be far worse than a single Query Pod restarting while sibling replicas serve normally.

| Severity | Reference Impact | Examples |
|---|---|---|
| SEV-1 | Widespread loss or severe degradation of observability; blocks production incident triage or risks major data loss | Collector drops traces across multiple namespaces; storage stops writing as buffer retention nears expiry; sensitive data exposed |
| SEV-2 | Major tracing functionality down or trace loss/delay exceeds targets | A service group fails exports; Kafka lag rises persistently; Query fails on a data region |
| SEV-3 | Bounded impact with workaround and no threshold-breaching data loss | Single Query replica unhealthy; one tenant dashboard slow; misconfigured alert threshold |
| SEV-4 | Minor anomaly or operational request with negligible impact | Config warning, isolated warning log, storage well below limits |

Exact thresholds must be defined by your organization via SLOs, RTO, RPO, affected service counts, rejected span ratios, backlog age, and data sensitivity. Do not substitute this table for your organization's official incident classification policy.

When severity is uncertain, err toward protecting data and engaging required teams. Downgrade severity only after gathering proof of actual scope and impact. If unauthorized access or trace leakage is suspected, trigger the security incident workflow in parallel, restrict access, and preserve evidence intact.

## 3. Roles and Operational Ownership

An incident needs a coordinator and technical owners. For small incidents, one person may wear multiple hats; for SEV-1/SEV-2, assign roles explicitly so responders fixing systems are not simultaneously coordinating and taking notes.

| Role | Responsibilities | Deliverables or Evidence |
|---|---|---|
| Incident Commander (IC) | Confirm severity, coordinate, prioritize actions, decide escalations, publish status updates | Timeline, decisions, owners, and next update time |
| Observability on-call | Triage OTLP, Collector pipelines, sampling, exporters, Query, and sample traces | Logs/metrics, test Trace IDs, hypotheses, and verification results |
| Application owner | Inspect instrumentation, propagation, SDKs, service versions, and app errors | Sample requests, trace context, pods/versions, correlated logs |
| Kubernetes/platform owner | Inspect Pods, nodes, Services, DNS, NetworkPolicies, resources, and rollouts | Pod events, deployment revisions, endpoints, and cluster changes |
| Storage owner | Inspect cluster health, shards, disks, bulk rejections, mappings, snapshots, and restores | Backend health, error responses, snapshot/restore records |
| Security/privacy owner | Handle credentials, authorization, tenant isolation, and sensitive data | Audit trails, access scope, containment, and data preservation decisions |
| Scribe/communications | Record timeline, symptoms, decisions, notices, and action items | Incident log and stakeholder updates |

The IC coordinates rather than making every technical decision personally. Component owners must report facts, risks, and check outcomes. Every production-impacting change must respect organizational permissions and change/incident governance.

## 4. Pre-Incident Preparation

A procedure works only when operational readiness precedes the outage. Before production launch, prepare:
- Architecture diagram covering OTLP, Collector, Kafka if any, Ingester, storage, Query, and UI.
- Roster of service owners, on-call contacts, and storage/platform/security escalation paths.
- SLOs, RPO/RTO targets, and retention for Kafka and storage.
- Dashboards for ingestion, refused spans, exporter failures, queue age, consumer lag, bulk rejections, Query latency, and storage health.
- Runbooks for OTLP, propagation, sampling, storage, Kafka, Query, certificate, and capacity failures.
- Versions of Jaeger v2, Collector components, SDKs/agents, charts/manifests, and backends.
- Emergency access, credential rotation, snapshot, and restore procedures.
- A safe, reproducible synthetic request or test Trace ID.
- Incident record repository and sensitive-data classification rules.

Ensure dashboards and logs share synchronized clocks, consistent timezones, and enough retention to span incident detection windows. Without baselines, on-call teams struggle to separate organic traffic drops from broken ingestion.

## 5. End-to-End Incident Response Workflow

```mermaid
flowchart TD
    A["Alert / user report"] --> B["Open incident and assess scope"]
    B --> C["Set severity, assign IC and owners"]
    C --> D["Preserve initial evidence"]
    D --> E["Triage along path: app → Collector → buffer → storage → Query"]
    E --> F{"Root cause and fix identified?"}
    F -->|No| G["Gather more facts / escalate"]
    G --> E
    F -->|Yes| H["Apply controlled remediation"]
    H --> I["Verify ingestion, storage, and query"]
    I --> J{"Recovery criteria met?"}
    J -->|No| E
    J -->|Yes| K["Monitor stability, update stakeholders"]
    K --> L["Close incident and hold post-incident review"]
```

Operational steps:
1. Log the alert or report, start timestamp, and reporter.
2. Open an incident record, designate IC, and set initial severity.
3. Document symptoms, affected services/namespaces/tenants, and data impact.
4. Capture initial evidence before restarting, rolling out, resetting offsets, or editing configs.
5. Triage sequentially along the trace path from applications to Query.
6. State hypotheses, assign owners, and run targeted checks; avoid concurrent uncoordinated edits.
7. Select mitigation actions and record any data-loss risks.
8. Execute approved changes with a rollback plan ready.
9. Verify new data is ingested, persisted, and queried cleanly.
10. Watch backlogs, retries, and post-recovery errors.
11. Record closure decision, final impact, and action items.

## 6. Triaging Along the Trace Flow

Walk from source to destination to pinpoint exactly which layer drops or stalls data:

| Layer | Initial Questions | Evidence to Collect |
|---|---|---|
| Application/SDK | Do requests hit instrumented code? Does SDK export? | Service version, SDK config, exporter logs, trace context |
| Network/Service | Can Pods resolve and reach Collector? Do proxies preserve headers? | DNS/connectivity, Service endpoints, NetworkPolicies, `traceparent` |
| OTLP receiver | Does Collector accept requests and authenticate callers? | Receiver metrics/logs, HTTP/gRPC statuses, auth failures |
| Processor | Are batching, filters, memory limiter, or sampling dropping spans? | Pipeline config, processor metrics, sampled/refused counts |
| Exporter/queue | Are batches exporting? Are queues growing or full? | Queue utilization/age, retries, timeouts, exporter logs |
| Kafka/Ingester | Are producers writing? Is consumer lag growing? | Broker health, partitions, offsets, lag, consumer errors |
| Storage | Does backend accept bulk requests and write items? | Cluster health, bulk item errors, disk, shards, mappings |
| Query/UI | Does Query read the right backend and time range? | Query logs, statuses, index prefix, Trace ID, refresh delay |

When traces go missing, do not start by restarting all of Jaeger. Restarts wipe in-memory queues, destroy evidence, and widen data gaps. Identify the failing layer and preserve state before acting.

## 7. Runbook: OTLP Fails to Reach Collector

Symptoms: apps log export errors, OTLP requests time out, or Collector shows zero accepted spans.

1. Identify affected service, namespace, Pod, SDK/agent version, and start time.
2. Check endpoint, protocol, port, TLS/mTLS, tokens, and certificate expirations.
3. Check DNS from source Pods and Collector Services/EndpointSlices.
4. Check NetworkPolicies, service mesh authorization, ingress, and proxy header behavior.
5. Compare a failing Pod against a healthy Pod on the same deployment revision.
6. Send a synthetic OTLP request where permitted and record response status.
7. Fix the endpoint, credential, or policy; roll out narrowly.
8. Confirm Collector accepted spans climb and test Trace IDs appear in Query.

Evidence to save: secret-masked endpoints, Pod/deployment revisions, gRPC/HTTP errors, DNS outputs, Service endpoints, relevant NetworkPolicies, timestamps, and synthetic test results. Never save tokens, private keys, or full authorization headers in incident records.

## 8. Runbook: Split Traces or Missing Spans

Symptoms: business requests succeed, yet Jaeger displays multiple Trace IDs, missing downstream spans, or broken parent relationships.

1. Pick a reproducible request and log the business request ID and timestamp.
2. Extract the Trace ID at the origin service and inspect trace context headers/metadata at service boundaries.
3. Compare propagators, instrumentation, and SDK versions across both services.
4. Check whether ingress, gateways, service meshes, or message brokers preserve carrier headers.
5. Confirm the target service creates a server span with the matching Trace ID.
6. Inspect SDK sampling and Collector tail sampling; confirm all spans of a trace route to the right sampler if needed.
7. Cross-check `service.name`, `service.version`, Pod, and namespace to avoid confusing instances.
8. Fix instrumentation or propagation in a small scope and re-run the synthetic request.

Evidence to save: safeguarded Trace IDs, relevant Span IDs/parent Span IDs, service versions, redacted headers, timestamps, and test results. If traces contain personal data or secrets, never paste raw span payloads into tickets.

## 9. Runbook: Growing Queues, Exporter Errors, or Storage Rejections

Symptoms: exporter retries/timeouts climb, queue utilization and oldest item age rise, backends return 429/5xx or bulk item failures.

1. Inspect storage cluster health, disk watermarks, heap, indexing pressure, and write latency.
2. Distinguish request-level failures from item-level failures inside bulk responses.
3. Separate transient errors (timeouts/429/5xx) from permanent errors (mapping, permissions, or TLS).
4. Check queue capacity, arrival rate, drain rate, retry duration, and exporter consumer counts.
5. If the backend is overloaded, throttle concurrency/replay load and apply backoff; never scale workers unboundedly.
6. If mappings or permissions are broken, fix root causes before replaying failed batches.
7. Assess whether queues are persistent or memory-only; note data-loss risk on restarts.
8. Once the backend recovers, monitor queue drain and verify sample Trace IDs in Query.

Never commit Kafka offsets or mark batches successful solely from HTTP 2xx if bulk responses contain failed items. Document exact exporter/component versions because retry and partial-failure semantics depend on implementation.

## 10. Runbook: Kafka Consumer Lag and Replay

Symptoms: Collector produces cleanly yet Kafka consumer lag grows, traces arrive late, or storage stops receiving new data.

1. Identify topic, partitions, consumer group, and per-partition lag.
2. Check broker health, ISR, disk, replication, and producer errors.
3. Check ingester logs, rebalances, processing times, offset commits, and storage write errors.
4. Pinpoint whether the bottleneck is partition count, consumer capacity, or storage throughput.
5. Before resetting/replaying offsets, save committed offsets and define the target range.
6. Confirm retention covers the range and no unintended overlapping replay occurs.
7. Verify the storage sink is idempotent or duplicates are handled.
8. Replay in small bounded slices, rate-limited, while monitoring live traffic.
9. Reconcile sample Trace IDs, processed counts, and lag post-replay.

Never rewind offsets or delete topics without formal approval and matching backup evidence. Resetting offsets can reprocess messages; committing out of order can drop data. Log operator identity, command/operation, partitions, before/after offsets, and timestamps.

## 11. Runbook: Query/UI Cannot Find Traces

Symptoms: ingestion looks healthy, yet users cannot locate traces.

1. Confirm Query points to the right storage endpoint, tenant, and index prefix.
2. Search by test Trace ID across a slightly wider time window and verify timezones.
3. Check storage refresh/indexing delays and bulk item failures.
4. Inspect Query logs, HTTP statuses, timeouts, and index read permissions.
5. Confirm UI targets the right Query API without ingress/auth proxies rewriting paths incorrectly.
6. Check sampling/filters and span creation timestamps.
7. If storage holds data that Query fails to read, escalate to storage/query owners with exact indices and errors.

Distinguish “accepted by exporter,” “persisted by backend,” and “searchable.” Never conclude traces were lost solely because the UI does not show them immediately after an OTLP ACK.

## 12. Evidence Required for Every Incident

Every incident needs a minimum evidence bundle stored with proper access control, retention, and auditing:

| Evidence Category | Contents | Purpose |
|---|---|---|
| Incident identity | ID, severity, IC, owners, detection timestamp | Link activities and accountability |
| Scope | Services, namespaces, environments, tenants, regions/clusters | Identify impacted users and datasets |
| Versions | Jaeger v2 image, Collector components, SDK/agents, charts, config revisions | Reproduce system state |
| Timeline | Alert, onset, changes, restarts, recovery, verification | Reconstruct sequence of events |
| Metrics | Accepted/refused spans, queue age, retries, lag, bulk errors, Query latency | Quantify impact and progression |
| Logs | Collector, apps, ingester, storage, Query, Kubernetes events | Pinpoint root cause and specific errors |
| Sample traces | Redacted Trace IDs, Span IDs, parent links, timestamps | Verify propagation and completeness |
| Backend | Cluster health, shards, disk, mappings, bulk item results, snapshot IDs | Establish storage state |
| Changes | Commit/config diffs, rollout revisions, commands/operations, executors | Correlate incidents with changes |
| Recovery | Test requests, fresh Trace IDs, queue drain, Query results, snapshot/restore status | Prove service restoration |

You do not need to dump all raw data if metadata and redacted samples answer the questions. Evidence must be proportional to incident severity and data policies.

## 13. Timelines, Integrity, and Evidence Protection

Record timestamps in UTC or one uniform standard, noting local timezone offsets if systems display local times. Synchronize clocks across nodes, Pods, brokers, and backends via infrastructure time services. Clock skew distorts trace timelines and complicates log correlation.

To preserve integrity:
- Store original logs/exports/metrics in systems with proper access control and retention.
- Record collector identity, timestamp, source, and extraction method.
- Never alter originals; if redacting or transforming, store derivatives separately and document actions.
- Use checksums or immutable storage if required by evidence policies.
- Restrict evidence read access by incident role.
- Never post raw trace payloads or credentials in public chat channels or tickets.
- Audit all access to or sharing of sensitive evidence.

Traces can contain URLs, query strings, user identifiers, emails, accidentally captured tokens, transaction details, or stack traces. Inspect and redact sensitive data before attaching. Never collect `Authorization` headers, cookies, private keys, or secrets. If sensitive data was persisted into traces, handle it as a privacy/security issue under approved retention/deletion workflows.

## 14. Role-Based Evidence and Responsibilities

| Owner | Evidence to Supply | Decisions Not to Take Unilaterally |
|---|---|---|
| Application owner | SDK config, service version, propagation tests, request correlation | Do not change global sampling or disable instrumentation broadly without coordination |
| Observability on-call | Pipeline config, receiver/exporter metrics, queues, test traces | Do not wipe queues or reset state before capturing evidence |
| Platform owner | Pod events, Services/EndpointSlices, node/resource metrics, rollout diffs | Do not mass-restart or alter NetworkPolicies outside approved scope |
| Storage owner | Cluster health, bulk responses, shards, disk, mappings, backups | Do not delete indices, apply major mapping changes, or overwrite data with restores without approval |
| Security/privacy | Audits, identities, access scope, credential status, data exposure | Drive containment, credential revocation, and evidence handling per policy |
| Incident Commander | Severity, impact, timeline, owners, decisions, stakeholder updates | Do not allow multiple teams to modify the same layer uncoordinated |

This assignment is illustrative. Organizations must map each role to concrete teams/on-call rotations, production privileges, and backup owners when primaries are unavailable.

## 15. Remediation, Rollback, and Recovery Verification

Choose the smallest verifiable change. Before altering configs, record current revisions, expected impact, executor, stop triggers, and rollback steps. For storage or offset changes, state data-loss and duplicate risks explicitly.

Recovery criteria should include:
1. New synthetic requests traverse expected services.
2. Fresh Trace IDs are generated and propagate cleanly across HTTP/gRPC/messaging.
3. Collector accepts spans, processors drop nothing outside policy, and exporter errors stay low.
4. Queue utilization and oldest item age return to normal operating ranges.
5. Kafka lag drops if the architecture uses Kafka.
6. Storage cluster is healthy, shards allocated, and bulk rejections back within thresholds.
7. Jaeger Query retrieves test traces with expected span counts and parent relationships.
8. Reader/writer authorization remains intact post-change.
9. No new alerts or retry storms trigger once production load returns.
10. Responders observe stability for the duration mandated by severity policy before closing.

Roll back if a change increases errors, drops traces, widens permissions unexpectedly, or destabilizes the backend. Never discard evidence on rollback; save both before/after states and decision rationale.

## 16. Incident Communications

Updates should be concise, consistent, and fact-based. Every update should state:
- Confirmed severity and impact scope.
- User-visible symptoms, e.g., new traces delayed or a service group missing spans.
- Components under investigation and assigned owners.
- Mitigations applied so far, if any.
- Remaining data risk or query unavailability.
- Time of next update.

Distinguish facts from hypotheses. For instance: “Kafka consumer lag increased on three partitions” is a fact; “overloaded storage caused it” remains a hypothesis until backend metrics or logs confirm it. Never declare data recovered just because Pods turn Ready; require a test trace verified through Query.

## 17. Post-Incident Review and Action Items

After closing an incident, conduct a systems- and process-focused review without blaming individuals. Reports should answer:
1. What happened and which services/data were affected?
2. When did the incident start and end?
3. What symptoms did users or application teams observe?
4. What were the direct root cause and contributing factors?
5. Did alerts fire quickly and accurately enough?
6. Did runbooks and role assignments support effective handling?
7. Which evidence confirmed root cause and recovery?
8. Was any data lost, duplicated, delayed, or exposed outside scope?
9. What should be automated or tested before next time?
10. Who owns each action item and what is the due date?

Action items must be concrete and measurable—for example, adding a queue-age alert, drilling storage outages, adding a three-service synthetic trace, tightening writer permissions, or testing snapshot restores. Assign owner, priority, due date, and completion criteria. Avoid vague entries like “improve monitoring” without specifying metrics, thresholds, and owners.

## 18. Incident Record Template

Use the template below in your organization's ticketing or incident system. Never store secrets or unredacted trace payloads inside the form:

```text
Incident ID:
Severity / status:
Incident Commander:
Technical owner(s):
First detected (UTC):
Mitigated / recovered / closed (UTC):
Environment / cluster / namespace:
Affected services / tenants:
User-visible impact:
RPO / RTO target and observed impact:
Jaeger v2 / Collector / SDK versions:
Last known good config or deployment revision:
Symptoms and alert links:
Trace ID sample(s) - redacted or access-controlled:
Metrics / logs / storage evidence links:
Timeline of observations and changes:
Root cause / contributing factors:
Mitigation and rollback details:
Recovery verification and trace test result:
Data loss / duplicate / privacy assessment:
Follow-up actions, owners and due dates:
```

Forms should link to properly access-controlled evidence stores rather than copying sensitive data into tickets. For security incidents, use dedicated evidence stores and chain-of-custody workflows if required by policy.

## 19. Operational Checklist Before and During Incidents

- Flow diagram covering SDK/OTLP → Collector → buffer → storage → Query exists.
- Severity criteria tied to SLOs, RPO, and RTO exist.
- Incident Commander, component owners, and escalation paths assigned.
- Dashboards cover ingestion, queues, retries, consumer lag, storage, and Query.
- Cross-service synthetic traces and test Trace IDs prepared.
- Jaeger v2, Collector components, SDK, and config revisions recorded.
- Logs, metrics, sample traces, Kubernetes events, and storage states preserved before edits.
- Consistent UTC/timezone and evidence collector identity recorded.
- Tokens, cookies, PII, and sensitive payloads redacted.
- No mass restarts, offset resets, or index deletions before risk review and evidence capture.
- Recovery verified with fresh traces through Query, not solely Pod Ready state.
- Action items with owners, due dates, and completion criteria recorded post-incident.

Incident response for Jaeger v2 connects three pillars: restoring trace flow, clarifying operational ownership, and preserving sufficient evidence to explain outcomes. Triaging from applications through OTLP, Collector, queues/Kafka, storage, and Query isolates where spans stall or drop. Timelines, logs, metrics, sample traces, versions, and change records reconstruct events; access controls, redaction, and retention safeguard data during investigations. Close an incident only once fresh test traces traverse the entire system, backlogs settle, and all owners confirm recovery criteria.
