# Writing Incident Reports with Versions, Secret-Redacted Configs, and Trace IDs

A tracing incident report must enable responders to reconstruct what happened without ad-hoc access to production systems or sensitive data. In Jaeger v2, evidence is often spread across instrumented apps, OpenTelemetry SDKs, Collector pipelines, Kafka/Ingester if present, storage backends, Jaeger Query, and Kubernetes. If a report states only “traces missing” without versions, effective configs, timestamps, and trace IDs, operations teams struggle to separate propagation, sampling, exporter, storage, and query failures.

A good report contains enough detail to reproduce and cross-check without leaking passwords, tokens, private keys, personal data, or unnecessary trace payloads. Record exact component versions, config sources, and deployed revisions; attach secret-redacted configs preserving structure; supply controlled trace IDs, span IDs, and time ranges; and clearly separate verified facts, hypotheses, and remediation outcomes.

## 1. Purpose and Scope of the Report

A tracing incident report serves three purposes:

- **Response coordination:** describes impact severity, failing components, owners, and active actions.
- **Technical reconstruction:** enables other teams to understand versions, configs, data flows, sample traces, and timelines without guessing.
- **Evidence preservation:** supports post-incident reviews, trend analysis, audits, and runbook improvements.

Scope should span the path from applications to Jaeger Query:

```mermaid
flowchart LR
    A["Application / SDK"] --> B["OTLP receiver"]
    B --> C["Collector processors"]
    C --> D["Exporter / queue"]
    D --> E["Kafka / Ingester if present"]
    E --> F["Storage backend"]
    F --> G["Jaeger Query / UI"]
```

Not every deployment includes Kafka or Ingesters. The report must clearly mark which components actually exist in the architecture, which are N/A, and which endpoints sit on the live data path.

## 2. Identification and Incident Severity

Start the report by identifying the incident and scope. Avoid vague titles like “Jaeger broken”; state verified symptoms and scope—for example, “Traces from checkout to inventory missing server spans after rollout revision 42”.

| Field | Details to record |
|---|---|
| Incident ID | Unique ticket/incident identifier |
| Title | Symptom, component, and affected scope |
| Severity | Organizational SEV level |
| Status | Investigating, Mitigating, Monitoring, or Resolved |
| Coordinator | Incident Commander or responsible lead |
| Technical owners | Application, observability, platform, storage, security |
| Detection time | ISO 8601 timestamp with UTC offset or UTC |
| Estimated start time | Based on metrics/logs, noting confidence level |
| Mitigation/recovery times | Record mitigation and full recovery separately |
| Environment | Dev, staging, production; cluster, region, namespace |
| Scope | Affected services, tenants, APIs, request share, or data window |

Distinguish alert detection time from when the incident actually began. If start time is unknown, record “unknown” and specify the data window under investigation. Never invent a start timestamp from a single sample trace.

## 3. Quantify Impact with Metrics

Describe what users or application teams observed—for example, new traces missing, traces missing downstream spans, rising p95 query latency, one tenant seeing empty results, or Collectors refusing OTLP.

Quantify impact using available metrics:
- Count of affected services/namespaces/tenants out of total services in scope.
- OTLP accepted, refused, or export failure rates.
- Spans/sec before, during, and after the incident.
- Queue utilization, oldest item age, retry counts, and Kafka consumer lag if applicable.
- Storage bulk rejections, indexing latency, shard health, and disk usage.
- Query success rate, latency, and delay from OTLP ACK until traces become searchable.
- Time window during which traces were missing or delayed.

Do not infer trace loss rates from UI result counts without checking sampling, time ranges, query limits, and tenant filters. Cite formulas or dashboard sources for key numbers.

## 4. Record Exact Versions Across the Entire Chain

Versions are part of the evidence. Writing merely “Jaeger v2” or “latest OpenTelemetry” is insufficient to reproduce behavior. Record versions, image tags, and preferably image digests for every workload.

| Component | Details to preserve |
|---|---|
| Jaeger v2 | Release/version, image repository, tag, digest, build/distribution |
| Collector components | OpenTelemetry Collector version or distribution version; involved receivers, processors, exporters, extensions |
| Application | Service name, release/build, image tag/digest, deployment revision |
| OpenTelemetry SDK/agent | Language, SDK version, auto-instrumentation agent version, exporter/protocol |
| Kafka and Ingester | Broker version, client version, consumer image/version, topics, and consumer group |
| Storage | OpenSearch/Elasticsearch or other backend, version, plugin versions, index template revision |
| Kubernetes | Cluster version, node OS/runtime, namespace, workload revision |
| Gateway/proxy/mesh | Ingress controller, service mesh, proxy image/version, and policy revision |

Record tags and digests separately. Tags can be mutated or reassigned over time; digests uniquely identify running image content. If Pods in the same Deployment run mixed digests during a rollout, list each revision/Pod involved.

Compact inventory table example:

```text
Jaeger: jaegertracing/jaeger:<release-tag> @ sha256:<image-digest>
Collector distribution: <distribution-name> <version>
Application: checkout <release> @ sha256:<image-digest>
OpenTelemetry SDK: <language> <sdk-version>
Storage: <backend> <version>
Kubernetes: <cluster-version>
```

These are illustrative placeholders, not real versions. Replace with values pulled from image metadata, Pod specs, build manifests, or release systems. Never infer versions from Deployment names alone.

## 5. Record Effective Configuration and Config Sources

Jaeger v2 uses OpenTelemetry Collector-based configuration. Save the actual configuration loaded by the workload rather than only raw initial values files. Effective configs may assemble from ConfigMaps, Secret references, environment variable expansion, Helm values, Kustomize overlays, CLI flags, and component defaults.

For each relevant config, record:
- File path or ConfigMap/Secret resource and key names, without secret values.
- Deployed Git commit, release tag, or revision.
- Namespace, Deployment/StatefulSet, and Pod revision running that config.
- Involved components: receivers, processors, exporters, extensions, service pipelines.
- Endpoints, protocols, ports, batching, queues, retries, sampling, and storage backend names.
- Timestamp of changes and person/automation applying them.
- Which settings rendered at deploy time vs. loaded at runtime.

Never attach an outdated repository file and call it the effective config if Pods mounted a different ConfigMap. If the live loaded config cannot be exported, state the fallback source and limitations of that evidence.

## 6. Redact Secrets While Preserving Config Structure

Before pasting configs into tickets or incident reports, review and redact credentials. Fields requiring redaction include:
- Passwords, API keys, bearer tokens, OAuth client secrets, and authorization headers.
- Private keys, client certificates holding sensitive details, and kubeconfig credentials.
- URLs embedding user/password or query parameters containing tokens.
- Cookies, session IDs, signing secrets, and encryption keys.
- PII or business data inside attributes, resource attributes, logs, and span events.

Preserve key names, data types, YAML hierarchy, and component wiring so readers still understand the configuration. Replace secret values with a consistent marker such as `<REDACTED>`; if the original format affects parsing, note the redacted value's type.

Example config before sharing:

```yaml
exporters:
  jaeger_storage:
    trace_storage: primary
extensions:
  jaeger_storage:
    backends:
      primary:
        elasticsearch:
          server_urls:
            - https://search.internal.example:9200
          username: <REDACTED>
          password: <REDACTED>
```

This example illustrates redacting username/password in a report. Never edit live running configs just to create a redacted copy; create a copy strictly for reporting and label it sanitized. Keep the original in an access-controlled config store if needed for investigation.

### 6.1. Verifiable Redaction

Apply consistent rules:

| Data | Handling in reports |
|---|---|
| Passwords/tokens | Replace entirely with `<REDACTED>` |
| Private keys | Never attach contents; record Secret/key name and fingerprint if allowed |
| Internal hosts | Keep classified hostnames or substitute stable aliases if required |
| Namespaces/services | Keep if non-sensitive; if masking needed, use consistent aliases across report |
| User IDs/emails/personal IPs | Strip or pseudonymize per policy |
| Trace/span IDs | Retain inside protected incident systems; partially mask when sharing broadly |
| Query strings | Strip tokens and parameters carrying personal data |

Do not over-redact to the point diagnostics break. For example, stripping receiver names, ports, processors, and exporters from YAML prevents readers from knowing which pipeline ran. Keep structure and config names; redact only sensitive values.

## 7. Supply Trace IDs and Span IDs Properly

Trace IDs link spans belonging to the same trace. In W3C Trace Context, a trace ID is 32 hex characters (16 bytes) and a span ID is 16 hex characters (8 bytes). The `traceparent` header carries version, trace ID, parent span ID, and flags. Never confuse business request IDs, correlation IDs, or Kafka message keys with trace IDs.

Reports should record:
- Trace ID of sample requests and where the ID was captured.
- Relevant Span IDs, especially missing or errored spans.
- Parent Span IDs if needed to prove inter-service links.
- Service name, operation/span name, and environment.
- Start/end timestamps in UTC.
- Expected vs. actual Trace IDs if propagation split.
- Jaeger UI/API links only when the ticketing system enforces matching access permissions.

Trace IDs are normally not authentication secrets, yet act as identifiers capable of exposing sensitive data when combined with the Query API. Never post trace IDs alongside internal access links in public channels. Respect access controls and retention of your incident system.

Placeholder format example:

```text
trace_id: 4bf92f3577b34da6a3ce929d0e0e4736
span_id: 00f067aa0ba902b7
parent_span_id: 00f067aa0ba902b8
service.name: checkout
service.version: 2.8.1
deployment.environment.name: production
timestamp_utc: 2026-12-09T10:15:30.125Z
```

The IDs above are formatting placeholders, not a real incident. In real reports, supply verified sample traces and enforce read access controls.

## 8. Which Trace IDs Make Good Evidence?

Select one or a few traces capable of reproducing the symptom. Good report traces have:
- An identifiable business request pinned by time and service without unnecessary PII.
- A Trace ID pulled from instrumentation or Jaeger Query, never invented by guessing.
- Spans covering errors and adjacent calls sufficient to understand flow.
- Service/version/Pod metadata identifying which workload produced the spans.
- Tight enough timing and query scope to locate again.
- Clear notes indicating whether the trace is complete, missing spans, split, or merely delayed.

If no trace exists, write “no trace ID produced” and provide redacted business request IDs, timestamps, services, endpoints, and OTLP evidence. Never fabricate trace IDs or substitute a trace ID from an unrelated request.

When multiple trace IDs matter, label each one's role: one successful trace, one failing trace, one post-fix verification trace. Never blend separate requests into one description that misleads readers into thinking they share a single trace.

## 9. Record Timestamps and Query Criteria

Timestamps matter because Jaeger Query typically searches by time range. Record ISO 8601 timestamps with UTC offsets, ideally normalized to UTC throughout the report. Also note any known clock skew between nodes or services.

For each sample trace, store:
- Request start/end time and timezone.
- Span start/end times per trace data.
- When the app exported OTLP if logged.
- When the Collector received and exporter sent spans.
- When storage indexed/refreshed or Query first found the trace.
- Time range parameters used when searching in the UI/API.

Do not conclude a trace vanished solely because a narrow time window missed it. Timestamps can shift due to clock skew, UI timezone rendering, or requests spanning minute/hour boundaries. If Query misses a trace right after exporter success, note potential indexing/refresh delay rather than lumping it under ingestion failure.

## 10. Kubernetes Configuration Evidence

For each involved workload, record namespace, Deployment/StatefulSet name, revision, Pod name, node, image tag/digest, and Pod creation time. Configs can differ between Pods during rolling updates, so a generic manifest is insufficient if the incident occurred mid-rollout.

Details to preserve:
- `kubectl get deploy,statefulset,daemonset` output stripped of sensitive fields if needed.
- Pod descriptions and events covering readiness, restarts, `OOMKilled`, scheduling, or volumes.
- Services and EndpointSlices for OTLP, Query, and dependencies.
- ConfigMap/Secret metadata: names, key names, `resourceVersion`, or checksums; never dump Secret data.
- HPA/PDB and replica counts at incident time.
- Related NetworkPolicies, ingress/gateway revisions, or service mesh policies.
- Node conditions, resource pressure, and PVC/PV states if applicable.

Never attach raw `kubectl get secret -o yaml` or kubeconfigs. To prove a Secret changed, record metadata, `resourceVersion`, key names, and rollout timestamps; never paste base64 data because base64 is not encryption.

## 11. Logs and Metrics to Link

Reports do not need thousands of log lines. Excerpt brief snippets around the failure timestamp, retaining timestamps, logger/component, severity, error codes, and redacted request/trace correlations.

Evidence groups:

| Component | Logs/metrics to link |
|---|---|
| Application/SDK | Export errors, propagation diagnostics, service version, request correlation |
| OTLP receiver | Accepted/refused spans, authentication, protocol errors, receiver logs |
| Processor | Batching, memory limiter, filter/sampling decisions, dropped spans |
| Exporter | Queue utilization/age, retries, timeouts, request failures |
| Kafka/Ingester | Producer errors, broker/partition health, consumer lag, rebalances, offsets |
| Storage | Cluster health, shards, disk, bulk item errors, indexing latency |
| Query/UI | Query statuses, latency, backend/index selection, time range |
| Kubernetes | Pod restarts, OOMs, events, rollout revisions, Service endpoints |

Include internal dashboard URLs or log search queries when readers hold access permissions. When pasting log lines into reports, preserve enough context to understand errors while redacting tokens, URL query secrets, PII, and unneeded span payloads.

## 12. Timeline Separating Facts from Decisions

Build a chronological timeline. Each row needs a timestamp, observation, source, actor, and outcome. Separate “observed” from “hypotheses” and “actions”.

| UTC Time | Type | Event | Source/owner |
|---|---|---|---|
| 10:12:04Z | Observation | OTLP refused spikes on collector-a | Collector dashboard |
| 10:14:20Z | Observation | checkout exporter reports deadline exceeded | Application logs |
| 10:18:00Z | Hypothesis | New NetworkPolicy may block egress to collector | Platform owner |
| 10:21:15Z | Action | Rolled back identified policy revision | Platform owner |
| 10:23:40Z | Verification | Synthetic trace appears in Query | Observability on-call |

Timestamps above only illustrate formatting. Real reports must cite real timestamps and sources. Never promote a hypothesis to root cause without supporting evidence.

## 13. Distinguish Facts, Hypotheses, and Conclusions

To keep reports verifiable, use explicit labels:
- **Observed:** direct measurements from metrics, logs, traces, events, or inspected configs.
- **Hypothesis:** explanation currently under test.
- **Confirmed cause:** cause backed by supporting evidence after ruling out primary alternatives.
- **Mitigation:** action reducing impact without necessarily fixing the root cause.
- **Recovery evidence:** test results proving the service functions again.

Example: “Exporter queue reached 100% capacity” is an observation if confirmed by metrics. “Backend disk full” remains a hypothesis until storage metrics/events prove it. “Expanding volume capacity drained queues and cleared bulk rejections” is mitigation/recovery evidence; confirming root cause still requires the timeline and triggering change.

Avoid certainty phrasing like “caused by rollout” when you only know timing coincided with a rollout. Record correlation and what extra evidence is needed to establish causation.

## 14. What Should a Redacted Config Preserve?

A useful redacted config keeps enough detail to show pipelines and operational values without secrets:
- Component types and names of receivers/processors/exporters/extensions.
- Traces pipeline and processor ordering.
- Classified endpoint hosts/ports or stable aliases.
- Batch sizes, timeouts, queue sizes, consumer counts, and retry policies.
- Storage backend names, approved shareable index prefixes, and TLS modes.
- Environments, namespaces, and resource attributes.
- Secret reference names/key names, never secret values.
- Image versions, config revisions, and original file checksums if permitted.

When comparing before/after states, supply two redacted snapshots sharing the same schema and highlight changed fields. You can record checksums of original configs in restricted-access repos; checksums do not replace securing originals, yet verify exact artifact identity.

Example change summary:

```text
Before: batch.timeout = 5s; exporter.queue_size = 500
After:  batch.timeout = 2s; exporter.queue_size = 1500
Secret: jaeger-storage-credentials/password = <REDACTED>
Config revision: git:<commit-id>; rollout revision: <deployment-revision>
```

Keys above illustrate meaning only. Use exact field names from your running component schema; do not assume every exporter defines `queue_size` or identical units.

## 15. Protecting and Sharing Reports

Incident reports can reveal internal infrastructure, trace IDs capable of querying data, and topology configs. Classify reports under organizational policy and store them in access-controlled systems.

Before sharing:
1. Check whether recipients genuinely need trace IDs, internal hosts, or detailed configs.
2. Redact credentials and personal data with consistent rules.
3. Inspect code blocks, URLs, log lines, annotations, and screenshots; secrets often hide outside main config snippets.
4. Strip tokens from query strings and authorization headers.
5. Scope Jaeger UI and log search links to authorized groups.
6. Keep originals in an audited evidence vault if needed for forensics.
7. Log who shared, when, and access scope whenever sensitive data is involved.

Never post production reports carrying raw trace payloads to public channels or unapproved ticketing tools. For external sharing, generate a de-identified summary and clear privacy/security review per policy.

## 16. Reusable Incident Report Template

The template below structures tickets or incident docs. Replace placeholders with real facts; write `N/A` if inapplicable rather than omitting fields unexplained.

```text
INCIDENT
ID: <incident-id>
Title: <symptom + component + scope>
Severity / Status: <SEV-x / investigating|mitigating|monitoring|resolved>
Incident Commander: <owner>
Technical owners: <application / observability / platform / storage / security>
Environment / Cluster / Namespace: <environment>
First detected (UTC): <timestamp>
Estimated start (UTC): <timestamp or unknown>
Mitigated / Recovered (UTC): <timestamps>

IMPACT
Affected services / tenants: <list>
User-visible symptom: <what failed or degraded>
Scope and duration: <requests, spans, services, time window>
RPO/RTO impact: <target vs observed>

VERSIONS
Jaeger v2 image/tag/digest: <value>
Collector distribution/components: <versions>
Application image/build: <value>
OpenTelemetry SDK/agent: <language + version>
Kafka/Ingester: <version or N/A>
Storage backend/plugin: <version>
Kubernetes/ingress/mesh: <versions>

CONFIGURATION (SANITIZED)
Config source and revision: <Git commit / ConfigMap / rollout revision>
Collector pipeline: <receivers, processors, exporters>
OTLP endpoint/protocol: <redacted or internal alias>
Batch/queue/retry/sampling: <effective values>
Storage backend/index prefix: <approved alias>
Secret references: <resource/key names only>
Redaction performed by / at: <owner + timestamp>

TRACE EVIDENCE
Trace ID: <32 hex chars or not available>
Span ID(s): <16 hex chars>
Parent span ID(s): <if relevant>
Service / operation: <values>
Request correlation ID: <redacted or access-controlled>
Trace timestamps (UTC): <start/end>
Expected vs actual spans: <difference>
Jaeger query scope/link: <restricted link or query details>

OBSERVATIONS AND TIMELINE
<timestamp UTC> | <observation/action> | <source> | <owner>

ROOT CAUSE / HYPOTHESES
Confirmed cause: <evidence-backed statement or pending>
Contributing factors: <list>
Open hypotheses: <list and next test>

MITIGATION / RECOVERY
Actions and change references: <details>
Rollback plan/result: <details>
Recovery verification: <new trace ID, expected spans, query result>
Data loss/duplicate/privacy assessment: <result>

FOLLOW-UP
<action> | <owner> | <priority> | <due date> | <success criteria>
```

Never put real credentials into templates. If trace IDs or links expose sensitive records, keep them in protected fields or link to access-controlled evidence stores.

## 17. Pre-Submission Checklist

- Incident ID, severity, status, and owners are clear.
- Symptoms, scope, timing, and impact are quantified with metrics.
- Jaeger v2, Collector distribution, SDK/agent, storage, and Kubernetes versions include tags/digests or exact versions.
- Configurations reflect the live Pod revision active during the incident.
- Redacted configurations keep structure while removing passwords, tokens, private keys, and unnecessary PII.
- Secrets are referenced strictly by resource/key name without dumping Secret data.
- Trace IDs are verified real IDs; Span IDs and parent relationships are unambiguous.
- When no trace ID exists, that is stated explicitly alongside redacted request correlations and timestamps.
- Timestamps use UTC or state explicit timezones.
- Log/metric/trace evidence cites sources and properly scoped links.
- Timeline separates observations, hypotheses, actions, and recovery.
- Gaps in uncollected evidence are explicitly noted.
- Report is stored with appropriate access controls and retention.
- Follow-up action items have owners and completion criteria.

A Jaeger v2 incident report is valuable when others can reconstruct data flow and verify conclusions without ad-hoc production access. Record exact versions and image digests, effective configs and deployed revisions; produce secret-redacted configs preserving structure; supply verified trace IDs/span IDs alongside timestamps and query scopes; and link logs, metrics, Kubernetes events, and timelines. Separate facts from hypotheses, protect reports per sensitivity, and declare recovery only once a fresh trace passes through the pipeline and is retrieved by Jaeger Query.
