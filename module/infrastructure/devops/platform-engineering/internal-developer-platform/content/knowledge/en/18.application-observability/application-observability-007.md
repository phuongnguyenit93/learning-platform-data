# Managing Sensitive Data, Retention Periods, and Observability Costs

A development team creates the **billing-api** service through an Internal Developer Platform (IDP) golden path. The template automatically configures structured logs, metrics, and distributed traces; dashboards register in the service catalog; Collectors forward telemetry to a shared backend. Weeks later, the observability bill spikes because every request emits multiple logs and spans, a metric label carrying customer IDs spawns millions of time series, and a debug log accidentally captures an access token. Operations now needs to cut costs while containing risk from data already stored and copies that may have propagated elsewhere.

This scenario shows that observability is not simply **collecting as much data as possible**. A sound platform must decide which data is genuinely needed, what purposes are allowed, who may access it, how long to keep it, how to delete or isolate it, and who owns the cost. Focusing solely on backend dashboards can unintentionally build an expensive sensitive-data warehouse without improving troubleshooting.

In the **DEVOPS_INTERNAL_DEVELOPER_PLATFORM** module, the IDP is designed as an internal product helping developers create services, provision resources, and deploy along paved paths. The service catalog manages service identity and ownership; templates/golden paths provide instrumentation; self-service APIs and policies govern actions; the Platform Team operates the observability pipeline. Therefore, **data governance and cost controls must be built into telemetry profiles and platform guardrails**, giving developers usable telemetry upfront without forcing each team to engineer retention, redaction, and budgets from scratch.

This lesson covers data classification and minimization, secret/PII protection, retention lifecycles, deletion and legal holds, cost models across logs/metrics/traces, cardinality, sampling, query budgets, quotas, showback/chargeback, and testing. Field names, retention windows, numbers, YAML, SQL, and commands below are **design examples**, not legal policies or default production configurations. Verify against organizational data obligations, contracts, backends, and internal policies before adoption.

## 1. Observability Governance Balances Four Simultaneous Goals

A telemetry platform must balance four goals that conflict unless explicitly designed:

1. **Operational usefulness:** enough signal to detect incidents, understand impact, and find root causes.
2. **Data protection:** never collect or spread sensitive data beyond required purposes.
3. **Lifecycle-appropriate retention:** keep data while useful, handle expiration cleanly, and never retain indefinitely out of convenience.
4. **Sustainable cost:** ingest, storage, queries, retention, and operations have budgets and owners without surprising service teams.

| Decision | If Too Little | If Too Much |
|---|---|---|
| Collection | Missing investigation evidence | Data leaks, higher ingest and noise |
| Granularity | Cannot pinpoint which step failed | Cardinality, payloads, and costs climb |
| Retention | Insufficient investigation window | Data kept longer than justified |
| Access | On-call cannot debug | Data spreads to unnecessary groups |
| Sampling | Rare bugs missed | Traces/telemetry balloon |
| Dashboards/queries | Hard to spot issues | Heavy queries overload backends |
| Exports | Hard to share valid evidence | Uncontrolled external copies |

**No single retention window or sampling ratio fits all data.** Classify by purpose, sensitivity, obligations, service criticality, cost, and recoverability.

## 2. Start with a Data Inventory and Classification

Before defining TTLs, map what data the platform collects, from which sources, which fields it contains, who consumes it, and where copies flow.

### 2.1. Minimum Data Inventory

| Inventory Attribute | Question |
|---|---|
| Signal/data class | Logs, metrics, traces, profiles, audits, RUM, support bundles, or dumps? |
| Producer | Application SDK, node agent, gateway, browser SDK, cloud provider? |
| Purpose | Troubleshooting, SLOs, security detection, billing, audit, or product analytics? |
| Resource scope | Tenant, service, environment, workload, region? |
| Field schema | Does it include user IDs, IPs, emails, tokens, queries, request bodies, or free text? |
| Sensitivity | Public/internal/confidential/restricted per org classification? |
| Recipients | Developers, on-call, platform, security, support, vendors? |
| Storage/replicas | Indices, object stores, caches, archives, backups, exports? |
| Retention | Active/archive TTLs, legal holds, backup expiry? |
| Owner | Who owns content vs. who operates the pipeline? |
| Cost dimensions | Bytes, events, series, spans, query compute, exports? |
| Deletion path | Expiration, on-demand deletion, quarantine, replica purging? |

Keep the inventory inside the **telemetry profile/service catalog**, rather than a stale spreadsheet ignored whenever templates change.

### 2.2. Example Classification

Label names vary by organization. An illustrative scheme:

| Class | Examples | Suggested Protection |
|---|---|---|
| Operational summary | CPU, aggregated request rate, SLO status | Share per tenant/service policy |
| Internal diagnostic | Error codes, route templates, service version, trace ID | Service/environment scoped, audited where needed |
| Confidential operational | IPs, account references, raw queries, stack contexts | Field-level access, redaction, tight retention |
| Restricted secret-bearing | Tokens, passwords, private keys, cookies, heap dumps | Never collect by default; quarantine if detected |
| Security/audit evidence | Privilege changes, access decisions, approvals | Separate system/retention, integrity controls |
| Personal data | Emails, user identifiers, browser/session events | Purpose limitation, minimization, access/deletion policy |

One record can span multiple classes. In that case, **the record's protection level must be at least as strict as its most sensitive unremoved field**. Never label an entire log line “internal” simply because most fields are operational.

## 3. Data Minimization: Do Not Collect What You Do Not Need

The most effective way to cut both risk and cost is **not emitting unnecessary data at the source**.

### 3.1. Allowlist-Based Log Design

Example of a clean error log:

~~~json
{
  "timestamp": "2026-12-01T09:20:30.125Z",
  "severity": "ERROR",
  "service.name": "billing-api",
  "deployment.environment.name": "production",
  "message": "payment_authorization_failed",
  "error.code": "PAYMENT_GATEWAY_TIMEOUT",
  "http.route": "/invoices/{invoiceId}/pay",
  "http.response.status_code": 504,
  "trace_id": "4c7a1d94a71b4b3097157ca6d946aa31"
}
~~~

This preserves service, environment, route template, error code, and trace correlation. It **does not need** raw request bodies, card numbers, emails, authorization headers, or tokens.

### 3.2. Avoid Logging These Fields Without Explicit Purpose and Approval

- Passwords, access/refresh tokens, API keys, private keys, cookies, session secrets.
- Authorization headers, connection strings containing credentials.
- Raw request/response bodies—especially payment, health, identity, and form payloads.
- SQL bind values, query text with sensitive literals, or unnecessary table/schema names.
- Emails, phone numbers, addresses, customer IDs, payment IDs, account details.
- Full URLs/query strings that may contain access tokens or PII.
- Environment variables, process arguments, or config dumps holding secrets.
- Baggage and custom span attributes arriving from untrusted clients.

To link events to a business entity, prefer a managed **pseudonymous reference** or correlation ID while keeping reverse lookups in a separately authorized system. Pseudonymization **does not automatically anonymize data**; if records can still link back to an individual, corresponding data policies still apply.

### 3.3. Use Bounded Error Codes Instead of Free-Form Messages

Avoid messages like “Payment failed for customer john@example.com with card details.” Emit **PAYMENT_GATEWAY_TIMEOUT** with bounded technical fields instead. This helps:

- Aggregate metrics and dashboards cleanly.
- Prevent cardinality spikes from error strings.
- Bind alerts and runbooks cleanly to reason codes.
- Lower the chance of PII/secrets entering indices, chat, or exports.

Fetch sensitive details from authorized business systems only when genuinely required, rather than duplicating them into telemetry for convenience.

## 4. Signal-by-Signal Protection: Logs, Metrics, Traces, and Profiles

### 4.1. Logs

Logs contain free text and are the easiest signal to leak sensitive info accidentally.

- Enforce structured logging and field allowlists.
- Normalize route templates instead of raw URLs.
- Do not log request/response bodies by default.
- Never log credentials or full headers.
- Set sensible production log levels; debug overrides need TTLs and authorization.
- Separate security/audit logs from application logs when integrity/access rules differ.
- Redact at source and inspect again at ingest; never rely solely on regexes.
- Avoid emitting multiple duplicate logs per request when metrics/traces suffice.

### 4.2. Metrics

Metrics are aggregated yet can still leak information through labels.

- Never use user IDs, request IDs, trace IDs, payment IDs, or raw URLs as labels.
- Permit only bounded dimensions: service, environment, route template, method, status class, bounded outcomes.
- Cap the number of emitted routes, error codes, and job types.
- Avoid labels containing free-form exception messages or arbitrary tenant input.
- Do not attach PII to exemplars or linked metadata unless policy permits.
- Monitor cardinality and active series per service/team.

### 4.3. Distributed Traces

Traces cross multiple services and carry attributes from clients and dependencies.

- Keep request/response bodies, credentials, and PII out of span attributes.
- Avoid recording raw SQL or bind values.
- Never pass tokens, emails, or customer details via baggage.
- Enforce propagation rules at trust boundaries; trace context is not authorization context.
- Sampling is not a data-protection control: sampled traces can still capture secrets.
- Cross-service trace viewers require per-service/tenant permissions or partial/redacted views.

### 4.4. Profiles, Dumps, and Diagnostic Bundles

CPU profiles, thread dumps, heap dumps, core dumps, and support bundles can expose class names, file paths, stacks, in-memory objects, environment values, or credentials. They are far more sensitive than standard logs.

- Never enable continuous dump collection across all services by default.
- Require distinct operations/roles, justification, and resource scope.
- Prefer scrubbed profiles and short capture windows.
- Heap/core dumps need isolated encrypted storage, access audits, and strict short TTLs per policy.
- Bundles must collect allowlisted files only—never zip entire filesystems or namespaces.
- Define who can download, who handles artifacts, and when they are purged.

## 5. Defense in Depth: Source → Ingest → Storage → Query → Export

No single regex processor can sanitize every sloppy log. Build layered defenses.

~~~mermaid
flowchart TD
    A["Application / SDK / browser / agent"] --> B["Source minimization + structured schema"]
    B --> C["Collector / telemetry gateway"]
    C --> D["Trusted workload and tenant mapping"]
    D --> E["Validation / redaction / quarantine / quota"]
    E --> F["Tenant and sensitivity scoped storage"]
    F --> G["Authenticated query API + policy enforcement"]
    G --> H["Field projection / row scope / query budget"]
    H --> I["Portal / CLI / dashboard"]
    F --> J["Retention / archive / deletion lifecycle"]
    J --> K["Replica, backup, export and legal-hold handling"]
    E --> L["Leak and cost monitoring"]
~~~

### 5.1. At the Source

Applications should use standard loggers/SDKs from templates rather than each team writing custom formatters and exporters. Provide:

- Schema linting or allowlist-enforcing logging helpers.
- Test fixtures containing fake secrets/PII.
- Safe exception formatters.
- Route templating and bounded error codes.
- Version-pinned SDK instrumentation configs.
- TTL- and permission-governed debug override procedures.

### 5.2. At the Collector/Ingest

Collectors and gateways can:

- Authenticate workload identities.
- Validate service, tenant, and environment against trusted deployment/catalog mappings.
- Enforce payload, rate, and attribute size limits.
- Drop or transform prohibited fields per policy.
- Route by tenant and data class.
- Quarantine records with identity mismatches or detected secrets.
- Emit metrics on dropped/rejected/late records and pipeline health.

**Never assume a Collector understands all business semantics.** If an application embeds an email inside a free-text message, regexes may miss it or trigger false positives. The primary defense is not generating that message at the source.

### 5.3. At Storage and Query

- Encrypt at rest and in transit per architecture.
- Isolate tenants/data classes as required.
- Enforce backend RBAC/ABAC and object-level scopes.
- Apply field-level projections before serializing responses.
- Enforce query limits, lookback windows, and row/byte budgets.
- Never give clients broad backend credentials.
- Scope caches by principal/policy or use `no-store` for sensitive data.
- Treat exports as separate audited operations with TTLs.

### 5.4. Downstream

Notifications, tickets, chat, email, screenshots, clipboards, notebooks, and exports all create **data copies**. Keep raw logs and trace payloads out of broad-audience channels. Links should require authentication without embedded URL tokens. Support bundles require manifests, scans, approvals where needed, and artifact lifecycles.

## 6. Redaction, Masking, Hashing, and Tokenization Differ

These techniques behave differently and are not interchangeable.

| Technique | Behavior | Limitations |
|---|---|---|
| Drop | Removes field/event entirely | Loses debugging context from that field |
| Mask | Replaces part of value, e.g., `j***@example.com` | Still re-identifiable in small populations |
| Redact | Replaces value with `[REDACTED]` | Regexes cannot guarantee catching everything |
| Hash | Digests value for equality checks | Unsalted hashes can be reversed over small input spaces |
| Keyed HMAC | Produces stable pseudonymous token with secret key | Can still correlate events; requires key management and rotation |
| Tokenization | Replaces value with token mapped in a vault | Must protect the vault and lookup paths |
| Aggregation | Stores summary statistics only | Can still expose small groups without suppression thresholds |

### 6.1. Choosing by Purpose

- If a field is unneeded, **drop** it—simplest and safest.
- If only error patterns are needed, use reason codes or buckets.
- If correlating an entity across events is required, consider managed HMAC/tokenization rather than bare hashes for emails or phone numbers.
- If partial display is needed for support, assess re-identification risk before masking.
- For small cohorts, aggregations can still single out individuals; apply thresholds/suppression where appropriate.

Pseudonymized data remains sensitive if the organization or third parties can re-identify it. **Never claim data is “anonymized” merely because an ID was hashed.**

## 7. Secret Management and Telemetry Leak Incidents

### 7.1. Secret Detection Does Not Replace Source Prevention

Ingest pipelines can scan for certain token/key patterns, yet:

- Tokens vary widely in format, entropy, and prefixes.
- Secrets may be encoded, split, or buried inside exceptions/messages.
- False positives can strip useful operational data.
- Secret detectors cannot reliably recognize PII or business data.

Combine **secret scanning in code/configs**, logger allowlists, safe SDK instrumentation, and synthetic leak tests, treating ingest detectors as an extra safety net.

### 7.2. When a Secret Appears in Logs

Reference response workflow:

1. **Contain:** quarantine or restrict access to affected records/indices where technically feasible.
2. **Rotate/revoke:** revoke the exposed credential immediately—do not wait for log deletion to finish.
3. **Scope:** trace copies in indices, replicas, caches, exports, alerts, tickets, backups, and downstream tools.
4. **Assess:** determine timeframe, principals with access, intent, and blast radius.
5. **Purge/redact:** execute per policy and verifiable backend capabilities.
6. **Audit/report:** log the incident with minimal metadata; never paste the secret into tickets.
7. **Prevent recurrence:** fix the emitting app, templates, tests, and detection rules.

**Deleting a record from the primary index does not guarantee all copies vanished.** Snapshots, object archives, backups, exports, and caches follow separate lifecycles.

### 7.3. Keep Secrets Out of Examples and Docs

Use fake non-functional tokens in tests. Never paste real tokens into chat, issues, or runbooks. If confirming a specific secret leaked, use official incident processes and secure channels.

## 8. Retention Is a Policy Driven by Purpose and Data Class

Retention answers: where is data stored, in what tier, for how long, and when is it transitioned or deleted? Never set one blanket TTL for metrics, logs, traces, audits, and heap dumps.

| Data Type | Typical Purpose | Retention Design |
|---|---|---|
| High-resolution metrics | Near-real-time triage | Shorter TTL; roll up/aggregate for long-term trends |
| Aggregated metrics/SLOs | Capacity, reliability trends | Longer retention at lower resolution per policy |
| Application logs | Debugging, support, incident investigation | Based on sensitivity, environment, volume, need |
| Distributed traces | Specific request investigation | Based on sampling, criticality, storage budget |
| Security/audit events | Access/action forensics, compliance | Dedicated policy, integrity, obligation-driven retention |
| RUM/browser events | Client experience | Data minimization, consent/purpose, fitting retention |
| Profiles/heap dumps | Deep troubleshooting | Temporary, tight access, strict TTLs |
| Diagnostic exports | Incident support | Artifact TTL, owner, download audits |
| Support bundles | Scoped support | Manifests, approvals, secure storage, deletion |

Actual durations must stem from purpose, contractual/legal obligations, risk, cost, and technical capability. This table does not prescribe universal day counts.

### 8.1. Active, Warm, Archive, and Delete

An illustrative lifecycle:

~~~mermaid
stateDiagram-v2
    [*] --> INGESTED
    INGESTED --> ACTIVE: searchable hot storage
    ACTIVE --> WARM: lower-cost query tier
    WARM --> ARCHIVED: restricted retrieval
    ACTIVE --> EXPIRED: retention deadline
    WARM --> EXPIRED: retention deadline
    ARCHIVED --> EXPIRED: archive deadline
    EXPIRED --> PURGE_PENDING: deletion workflow
    PURGE_PENDING --> PURGED: replicas and artifacts handled
    ACTIVE --> LEGAL_HOLD: authorized hold
    WARM --> LEGAL_HOLD: authorized hold
    LEGAL_HOLD --> ACTIVE: hold released and policy reevaluated
    LEGAL_HOLD --> PURGE_PENDING: retention expired after release
~~~

Tier names vary by backend. Not every platform supports warm/archive tiers or automatic transitions; publish query delays, restore costs, access policies, and TTL calculations clearly.

### 8.2. When Does the TTL Clock Start?

Options include:

- Event time written by the application.
- Ingest time when the backend receives it.
- Processing or archive timestamp.
- Resource decommission time.

If app clocks skew or events arrive late, expiring directly on event time can delete records prematurely or retain them too long. Establish an **authoritative timestamp rule**, late-arrival handling, and bounds against implausible future/past timestamps.

For ephemeral previews, the resource itself has a TTL; preview telemetry may outlive teardown briefly to aid post-mortem debugging. **Deleting a workload does not automatically clean all telemetry copies**, nor should preview TTL expiration delete production telemetry for the logical service.

## 9. Legal Holds, Deletion, and Backups: State Limits Accurately

Investigations, audits, or valid obligations may require preserving a dataset. **Legal holds** must be managed objects, never ad-hoc manual TTL edits without an audit trail.

### 9.1. Hold Metadata

~~~yaml
# Pseudoconfiguration, not a legal policy.
retentionHold:
  id: hold_inc_1042
  purposeRef: incident-or-case-reference
  approvedBy: authorized-data-governance-role
  resourceScope:
    tenantId: org-retail-01
    catalogEntityId: svc_billing_01
    dataClasses:
      - restricted-audit-event
      - selected-application-log
    timeRange:
      from: "2026-12-01T08:00:00Z"
      to: "2026-12-01T12:00:00Z"
  createdAt: "2026-12-01T13:00:00Z"
  reviewAt: "2026-12-15T00:00:00Z"
  state: ACTIVE
  accessPolicy: restricted-investigation-readers
~~~

Holds require scope, justification, authorized approver, review date, and release workflow. Never create indefinite holds “just in case.”

### 9.2. Deletion Workflow

1. Identify the dataset, tenant, data class, and associated copies.
2. Verify active holds and retention obligations.
3. Create a deletion request with requester, purpose, and scope.
4. Execute deletion or crypto-erasure per verified backend capabilities.
5. Handle indices, replicas, caches, export artifacts, and backups per their lifecycles.
6. Audit outcomes, items pending deletion, and copy expiration dates.
7. Verify queries no longer return deleted records once deletion takes effect.

**Never claim instantaneous physical deletion across backups** if the system uses immutable snapshots or rotating backups. State clearly whether data is blocked in production indices versus expired across all scheduled backup cycles.

### 9.3. Deletion and Audits

Access and deletion audits may follow different retention schedules from application telemetry. When purging a sensitive log, you may still need **minimal proof that deletion ran** without retaining the deleted values. Avoid writing raw PII or secrets back into audit records.

## 10. Data Residency, Tenant Isolation, and Storage Regions

When telemetry from many services/tenants enters a shared backend, define where data is ingested, stored, replicated, queried, and exported.

- Attach tenant/resource identities from trusted workload/deployment mappings.
- Route to the right tenant or data-class storage/index.
- Control cross-region replication and archiving.
- Encrypt in transit and at rest with proper key management/rotation.
- Restrict cross-region support access and exports.
- Check vendor/subprocessor data residency when using external observability services.
- Never assume compute region automatically guarantees telemetry storage region.

**Separating indices by tenant** shrinks blast radius yet does not replace service/environment/field authorization. Conversely, sharing one index with tenant query filters still requires strict backend enforcement rather than trusting client-supplied filters.

## 11. Observability Cost Model: More Than Ingest Price

Total cost comprises multiple drivers:

\[
C_{total} = C_{ingest} + C_{storage} + C_{query} + C_{export} + C_{compute} + C_{operations}
\]

This is a conceptual model. Actual billing units depend on your vendor/backend and internal allocation rules.

| Component | What Drives It Up | How to Control |
|---|---|---|
| Log ingest | High volume, duplicate logs, huge payloads, prod DEBUG | Structured logs, purposeful sampling, drop noise |
| Metrics | Active series, label cardinality, scrape frequency | Label allowlists, aggregation, series budgets |
| Traces | Spans/request, sampling rate, attribute size | Head/tail sampling, span limits, scoped instrumentation |
| Storage | Retention, replicas, index bloat, hot tiers | Data-class TTLs, rollups, archive tiers |
| Query | Wide lookbacks, high-cardinality group-by, regex scans | Query budgets, recording rules, top-N, scoped caching |
| Export | Downloads/support bundles, egress, duplicate copies | Permissions, size/TTL limits, artifact policies |
| Collector/gateway | CPU, memory, queues, network, HA replicas | Capacity planning, batching, resource limits |
| Operations | On-call, maintenance, upgrades, incidents | Standard profiles, automation, lifecycle ownership |

Optimizing one cost component can shift costs elsewhere. Compression shrinks storage bytes yet raises CPU; aggressive sampling cuts ingest yet can lengthen incident investigation; cold archiving cuts hot storage yet increases restore latency and egress.

## 12. Cardinality Is a Driver of Cost and Data-Quality Risk

A metric time series is uniquely identified by its metric name and set of label values. Adding a high-cardinality dimension multiplies series counts across the Cartesian product of existing labels.

Hypothetical example:

- 20 services.
- 3 environments.
- 8 route templates.
- 5 status classes.
- 4 HTTP methods.

Simplified upper-bound combinations:

\[
20 \times 3 \times 8 \times 5 \times 4 = 96{,}000
\]

Adding a `customerId` label with 100,000 values pushes the theoretical ceiling astronomically higher; real counts depend on observed combinations and backend internals. Never add such dimensions to metrics just to look up an individual request.

### 12.1. Labels Must Have Bounded Value Sets

| Dimension | Default | Reason |
|---|---|---|
| `service.name`/catalog ID | Yes, from trusted source | Identifies service |
| `environment` | Yes | Separates dev/staging/production |
| `http.method` | Yes, allowlisted | Small finite set |
| `http.route` | Yes, route template | Avoids raw path IDs |
| `status_class` | Yes | Small finite set |
| `error.code` | Conditional, bounded taxonomy | Helps categorize failures |
| `region`/`cluster` | By use case | Location analysis |
| `pod.name` | Drill-down only where needed | Pod churn spawns new series |
| `userId`/`requestId`/`traceId` | No | High cardinality and privacy risk |
| Raw URL/query/SQL | No | Unbounded and sensitive |

### 12.2. Cardinality Budgets and Enforcement

A telemetry profile can specify:

~~~yaml
# Illustrative policy; actual thresholds depend on backend capacity and budgets.
metricsPolicy:
  profile: http-service-v2
  allowedLabels:
    - catalog_entity_id
    - environment
    - route
    - method
    - status_class
  forbiddenLabels:
    - user_id
    - request_id
    - trace_id
    - raw_url
    - email
  route:
    source: normalized-route-template
    maxDistinctValuesPerService: 300
  seriesBudget:
    warningAt: 70
    criticalAt: 90
    actionAtCritical: quarantine-new-dimensions-and-notify-owner
~~~

Warning/critical numbers here represent **percentages of a hypothetical budget**, not universal thresholds. Size budgets to your backend, query patterns, and signal value. When breached, avoid blindly dropping core metrics; emit findings, quarantine dangerous new dimensions, preserve core SLIs, and guide owners to fix instrumentation.

### 12.3. Catch Cardinality Issues Before Production

- Contract tests validating label names and allowed values.
- Synthetic route tests using dynamic IDs to confirm route templating works.
- Monitoring active series and churn per service/profile.
- Detecting labels with spiking entropy or distinct counts.
- Clear owners and remediation docs.
- Query-layer limits on regexes and group-bys so valid labels cannot trigger runaway scans.

## 13. Sampling Traces and Logs: Balancing Investigation and Budget

Sampling lowers volume, yet you must understand **exactly where decisions occur and which signals are dropped**.

### 13.1. Head Sampling

Decided at the start of a trace, typically by ratio or simple rules. Pros: cuts span volume early; Cons: may drop rare failing or slow requests before outcomes are known.

### 13.2. Tail Sampling

Decided after a Collector/processor observes enough spans of the trace. Can retain errors and slow traces while dropping routine traffic, at the cost of buffering, memory, and consistent trace-ID routing across Collector instances.

### 13.3. Combined Policy

Conceptual profile:

~~~yaml
tracingPolicy:
  default:
    headSampler: parentbased_traceidratio
    ratioByEnvironment:
      dev: 1.0
      staging: 0.5
      production: 0.05
  tailRules:
    retain:
      - status: ERROR
      - latencyAboveMs: 1500
      - serviceCriticality: tier-1
    fallback: bounded-probabilistic
  safeguards:
    maxSpansPerTrace: 500
    maxAttributeBytes: 4096
    maxTraceDurationSeconds: 120
    dropSensitiveAttributes: true
~~~

Ratios and limits here are **illustrative**, not production recommendations. Tail rules cannot resurrect traces already discarded by an upstream head sampler. Trace duration caps must also account for async workflows—never keep spans open across hours of queue waiting.

### 13.4. Sampling Is Not a Privacy Control

- Secrets in spans can still be stored whenever that trace is sampled.
- Sampled traces can still hold PII.
- Never sample access audits or required compliance evidence just because traces are sampled.
- Logs may use event-class sampling without dropping mandatory security events.
- Dashboards must distinguish “no trace found” from “zero requests.”

## 14. Log Volume and Retention: Pick Signal Over Verbosity

A service handling 1,000 requests/s, writing 4 log lines per request averaging 1 KB each, produces roughly:

\[
1{,}000 \times 4 \times 1{,}024 = 4{,}096{,}000 \text{ bytes/s}
\]

That is ~4 MB/s before compression and indexing overhead—around 354 GB per 24 hours in raw math. **This is illustrative only**: real storage depends on encoding, compression, replication, indexing, metadata, traffic shapes, and vendor billing units.

### 14.1. Cutting Log Volume Without Losing Value

- Drop repetitive success logs when metrics and traces already capture rates and latencies.
- Emit windowed summaries/aggregations instead of per-event chatter.
- Trim duplicate payloads and repeated stack traces.
- Scope log levels by environment; production DEBUG requires TTLs and approvals.
- Apply controlled sampling to noisy repetitive events while preserving rare errors and security events per policy.
- Use bounded reason codes.
- Throttle repeated retry logs inside tight loops.
- Log a handled exception once at the primary boundary instead of duplicating across layers.

Never drop critical logs simply because a budget is nearly full. Classify critical events, configure fallbacks, and alert on pipeline degradation.

### 14.2. Log Retention by Profile

Illustrative matrix—each organization must approve concrete periods:

| Profile / Data Class | Hot Search | Archive | Conditions |
|---|---|---|---|
| Dev debug logs | Short | None or very short | No secrets/PII |
| Staging application logs | Short–medium | Per testing needs | TTL and test data |
| Production operational logs | Per incident needs | Per policy | Field filtering and access audits |
| Security/audit logs | Separate policy | Longer per obligations | Integrity, restricted access |
| Heap/core dumps | Temporary, tightly capped | None by default | Incident-specific approval |
| Preview logs | Tied to preview lifecycle | Only if needed for review | Must not impact production |

Do not treat this table as a legal retention schedule. Explicitly define clock start, archiving, backups, legal holds, deletion, residency, and ownership.

## 15. Metrics Retention: Rollups Preserve Trends While Cutting Cost

Metrics remain useful at multiple resolutions:

- High-resolution samples for short-term incident triage.
- Minute/hour/day rollups for reliability and capacity trends.
- SLO/error-budget records for reporting across compliance windows.

Conceptual strategy:

~~~text
Raw high-resolution metrics
    -> retain for short operational window
    -> aggregate into 1m/5m rollups
    -> keep selected service-level trends longer
    -> expire raw series under retention policy
~~~

Rollups must preserve **mathematical semantics**. For latency, you cannot average per-pod p95s to compute service-wide p95. Preserve histogram buckets/sufficient statistics or use backend-native rollup mechanisms. Handle counter resets and gaps carefully, and pick `last`, `max`, or `avg` for gauges purposefully.

### 15.1. SLO Data Differs from Raw Metrics

You may keep **SLO calculation results** longer than raw high-resolution metrics for reliability reviews. Store the SLI definition version, exclusions, objective, and calculation method alongside so historical reports reflect which version applied at the time.

Never store a bare “99.9%” number without its denominator, time window, and data source and call it quality evidence.

## 16. Query Costs and Dashboard Design

A dashboard with 50 panels refreshing every 5 seconds, each scanning 30 days grouped by pod/route/version, turns query compute into a major expense.

### 16.1. Dashboard/Query Discipline

- Default time ranges fit the task: short windows for triage, separate views for long-term trends.
- Bounded refresh intervals; avoid aggressive sub-second polling.
- Overview panels use only decision-critical dimensions.
- Show top-N routes/errors rather than plotting every series.
- Precompute frequent SLIs and heavy queries with recording rules/rollups.
- Cap lookback, concurrency, and bytes scanned by role/profile.
- Distinguish query timeouts and backend outages from “no data.”
- Cache only when tenant/actor/policy isolation is guaranteed.
- Dashboard extensions obey the same query budgets as base profiles.

### 16.2. Query Budgets as Policy

~~~yaml
queryPolicy:
  default:
    maxLookbackHours: 24
    maxSeries: 5000
    maxRows: 1000
    maxConcurrentQueriesPerPrincipal: 5
    timeoutSeconds: 20
  privilegedInvestigation:
    requires: incident-scoped-grant
    maxLookbackHours: 2
    maxRows: 5000
    audit: required
  export:
    separatePermission: true
    maxBytes: 104857600
    artifactTtlHours: 24
~~~

Numbers are hypothetical; benchmark against your backend and real workloads. Truncated or throttled queries must display clear notices and suggest narrower drill-downs or rollups instead of silently presenting partial results as complete.

## 17. Cost Attribution: Showback, Chargeback, and Ownership

To give service teams an incentive to manage telemetry, show **who consumes what and why**. Yet attribution should never penalize a team for platform-induced bugs.

### 17.1. Showback First, Chargeback Once Data Is Trustworthy

- **Showback:** consumption reports per service/team so owners see usage and optimize.
- **Chargeback:** allocating spend to budgets/cost centers under agreed rules.
- **Shared platform cost:** allocate common infrastructure via transparent drivers rather than dumping onto one service.
- **Unattributed cost:** track separately to fix missing metadata/routing instead of silently absorbing into Platform Team budgets.

### 17.2. Cost Attribution Drivers

| Component | Suggested Driver | Caveats |
|---|---|---|
| Log ingest/storage | Bytes/event volume by tenant/service | Compression and indexing overhead |
| Metrics | Active series/samples, retention tier | Cardinality can stem from shared templates |
| Traces | Post-sampling spans/bytes, retention | Varying sampling policies |
| Queries | Query compute/bytes scanned/actor scope | Incidents legitimately spike query volume |
| Exports | Egress/artifact bytes | Sensitive-data controls |
| Collectors | CPU/memory/egress by pool | Shared overhead and HA |
| Support/operations | Service count, criticality, or workloads | Avoid allocating by hard-to-measure proxies |

### 17.3. Example Showback Table

~~~text
Reporting period: 2026-11 (illustrative)

Service             Logs GB    Active series    Trace spans M    Query units
billing-api         120        18,000           42               3,200
invoice-worker       55         6,500           18                 900
catalog-api          20         2,100            7                 600
Unattributed         12         1,800            4                 400
Shared collector     -          -                -               shared
~~~

Numbers are hypothetical. Publish units, measurement methods, confidence levels, and shared-cost allocations. **Never use showback figures to judge a team's engineering performance**; use them for capacity planning, telemetry quality, and trade-offs.

### 17.4. When Is Chargeback Unfair?

- Duplicate collection caused by a Platform Team Collector bug.
- Cardinality spikes from default SDK/template labels.
- Major incidents causing legitimate log/query surges during triage.
- Shared services emitting multi-tenant telemetry with incomplete attribution mapping.
- Legal retention mandates forcing longer storage.

Provide **cost dispute and platform-caused adjustment** workflows alongside profile/owner change histories.

## 18. Budgets, Quotas, and Guardrails per Telemetry Profile

An IDP can assign a **default telemetry budget** by workload tier rather than giving every service unlimited ingest.

### 18.1. Budget Components

- Daily log bytes and event rates.
- Metric active series, samples/s, and cardinality.
- Trace spans/s, sampled bytes, and attribute sizes.
- Query concurrency, lookback, and bytes scanned.
- Export bytes, artifact counts, and TTLs.
- Collector CPU/memory and network egress.
- Retention tiers and hot-storage allocations.

Budgets must **distinguish baseline from burst**. A real incident can generate valid spikes; systems should not silently drop critical evidence the instant a threshold is touched.

### 18.2. Behavior When Budgets Are Exceeded

| Level | Suggested Action |
|---|---|
| Warning | Notify owner, surface cost breakdown, suggest noise cuts |
| Near limit | Reduce verbosity per policy, apply published sampling/aggregation |
| Critical | Block new cardinality-exploding dimensions/extensions, require owner fix |
| Hard safety limit | Throttle/quarantine excess per policy; alert clearly on telemetry loss |
| Recovery | Owner fixes instrumentation/profile; verify data quality and restore |

Never drop **mandatory security/audit events** under the same quota as debug logs. Maintain separate protection tiers and outage procedures when audit pipelines degrade.

### 18.3. Illustrative Telemetry Profile Contract

~~~yaml
telemetryProfile:
  id: http-service-v2
  version: 2
  dataPolicy:
    logs:
      format: structured-json
      allowFields:
        - timestamp
        - severity
        - service.name
        - deployment.environment.name
        - error.code
        - http.route
        - trace_id
      denyFields:
        - authorization
        - cookie
        - password
        - access_token
        - request_body
      productionDebugOverride:
        requires: time-bounded-approval
    metrics:
      allowedLabels: [catalog_entity_id, environment, route, method, status_class]
      forbiddenLabels: [user_id, request_id, trace_id, raw_url]
      cardinalityBudgetRef: budget/http-service-default
    traces:
      sensitiveAttributes: drop
      samplingProfileRef: sampling/http-production
      maxAttributeBytes: 4096
  retention:
    logsPolicyRef: retention/production-operational-logs
    metricsPolicyRef: retention/service-metrics
    tracesPolicyRef: retention/production-traces
  access:
    policyRef: observability/service-scope-v3
    exportPermission: separate
  cost:
    budgetRef: telemetry/http-service-tier-2
    owner: serviceCatalog.ownerTeamId
~~~

This is a **pseudo-schema**. Fields like `denyFields` or `productionDebugOverride` only work when generators/collectors/backends enforce and test them; YAML alone filters nothing.

## 19. Testing Retention and Deletion as Operations

Configuring a TTL and assuming the backend deletes accurately is insufficient. Test the full lifecycle from ingest through replicas and exports.

### 19.1. Retention Matrix

| Scenario | Expected Outcome | Evidence |
|---|---|---|
| Newly ingested record | TTL calculated per defined timestamp policy | Metadata/expiry |
| Late-arriving event | Handled per late-arrival rules | Not purged prematurely |
| Preview resource expires past TTL | Workload and telemetry follow distinct lifecycles | Catalog/lifecycle records |
| Log expires from hot retention | Transitions to archive or expires per profile | Tier state/query behavior |
| Metrics rollup | Raw data expires; aggregates persist per policy | Rollup integrity |
| Sampled trace | Retention not confused with audit trail | Data-class policy |
| Legal hold applied | Scoped data preserved, fully audited | Hold record |
| Legal hold released | Retention recalculated per policy | Release event |
| Deletion request | Records excluded from queries within SLA | Post-deletion query check |
| Replicas/indices | Copies handled per lifecycle | Replica deletion evidence |
| Backups | Expire per backup rotation or defined crypto-erasure | Backup policy/report |
| Export artifacts | Expire past TTL or revocation; undownloadable | Artifact access test |
| Caches | Never return expired/unauthorized records | Cache invalidation check |
| Audit events | Retained per separate policy without retaining deleted secrets | Audit schema review |

### 19.2. Honest Scope in Deletion Tests

Deletion tests must document the **verified scope**: primary query index, replicas, object archives, caches, exports, and backups. If immutable backups only clear when rotation completes, report that exact milestone rather than claiming “purged everywhere” after clearing only the primary index.

## 20. Testing Data Protection and Cost Controls

### 20.1. Privacy/Security Tests

1. Send fake token in test request; verify logger omits raw header.
2. Send fake email/phone; test schema and redaction/projection.
3. Send SQL query with sensitive bind literal; verify spans exclude it.
4. Send unexpected baggage; check allowlists/size/trust boundaries.
5. App claims another tenant/service; gateway blocks or quarantines.
6. Non-service actor queries logs/traces; backend denies.
7. Cross-service trace; partial/redacted view hides out-of-scope spans.
8. JIT grant expires or is revoked; new queries are rejected.
9. Export attempted with search-only role; blocked.
10. Support bundle omits env secrets and unallowlisted files.
11. Access audits never record raw queries or secrets.
12. Notifications/chat contain only summaries and authenticated links.
13. RUM events never capture form values or session secrets.
14. Caches never serve another actor's response.

### 20.2. Cost/Quality Tests

1. Routes with dynamic IDs still emit route templates.
2. Prohibited metric labels like `customerId` fail contract tests.
3. Breaching cardinality budgets generates findings and alerts.
4. Retry loops do not emit unbounded log floods.
5. Debug overrides automatically expire.
6. Sampling keeps errors/slow traces per profile while enforcing span/attribute caps.
7. Collector queues/memory limiters never drop silently.
8. Overly broad dashboard queries are bounded and clearly flagged.
9. Query caches preserve tenant/authorization scopes.
10. Rollup histograms preserve semantics instead of averaging p95s.
11. Abnormal ingest volume attributes cleanly to owners.
12. Shared platform costs allocate transparently.

### 20.3. Verifying Through the Service Catalog

From a service's catalog page, developers should see budgets, retention profiles, data classes, dashboard links, and debugging guidance. Verify that:

- Users see active policies and accountable owners.
- Log/trace links open with accurate environment and role scopes.
- Users cannot edit URLs to inspect another tenant/service.
- Profile version upgrades keep dashboards and exporters compatible.
- When budgets breach, users see clear causes and actionable remediation steps.
- When data expires, the UI does not falsely imply the service stopped emitting telemetry.

## 21. Incident: Secret Leaked in Production Logs Alongside a Cost Surge

Suppose a release causes `billing-api` to log authorization headers inside exception contexts while a `customerId` metric label drives active series skyward.

### 21.1. Response Priorities

1. **Stop ongoing emission:** roll back the logging change or disable unsafe instrumentation via authorized workflows.
2. **Restrict access:** quarantine affected indices/partitions where possible without destroying needed forensic evidence.
3. **Rotate secrets:** revoke exposed credentials per security procedures.
4. **Trace copies:** locate indices, replicas, caches, alerts, tickets, exports, and backups.
5. **Assess access:** audit who read or exported during the exposure window.
6. **Cut cardinality:** remove the offending label, check series churn and dashboard queries.
7. **Purge/redact:** execute per policy/backend, documenting any copies pending rotation.
8. **Verify recovery:** run leak tests, verify cardinality budgets, SLIs, and pipeline health.
9. **Harden profiles:** update logger/SDK linters, policies, templates, and regression tests.
10. **Review:** record time-to-detect, containment, blast radius, and preventive fixes.

### 21.2. Do Not Let Cost Cutting Mask a Data Incident

When bills spike, never blindly wipe an index before checking whether **leaked secrets require incident response**. Conversely, avoid hoarding every copy forever “just in case.” Coordinate data owners, security/privacy, platform operators, and the incident commander per procedure.

## 22. Measuring Data Governance and Cost Effectiveness

| Metric | Question |
|---|---|
| % telemetry profiles with data classification and owner | Is data ownership clear? |
| % logs/traces passing schema/secret checks | Are source/ingest controls working? |
| Secret/PII leak findings by data class | Are source bugs recurring? |
| Mean time to contain telemetry leaks | Can we isolate and rotate fast? |
| % datasets with defined retention/expiry | Is anything retained indefinitely? |
| % deletion requests completed within SLA | Does lifecycle automation work? |
| % legal holds with owner and review date | Are holds forgotten? |
| Active series and series churn per service | Is cardinality controlled? |
| Log GB/day, spans/s, bytes/trace | Where is volume growing? |
| Query cost/latency and timeouts | Are dashboards sustainable? |
| Cost per service/profile or per useful signal | Does spend align with value? |
| % unattributed cost | Are metadata/routing gaps shrinking? |
| Budget breaches and remediation times | Do owners know how to fix issues? |
| % export artifacts expiring on schedule | Are external copies governed? |
| Developer time-to-diagnosis | Did data cuts preserve debuggability? |

Never optimize **cost per GB** in isolation. A dirt-cheap platform that drops error traces, misses leaked secrets, or prevents on-calls from debugging has failed.

## 23. Common Mistakes

| Mistake | Consequence | Improvement |
|---|---|---|
| Logging every request/body to “have enough data” | PII/secrets and ingest costs soar | Allowlists, reason codes, trace correlation |
| Using regex redaction as sole secret control | Unfamiliar secret formats slip through | Prevent at source + ingest + query |
| Hashing emails and calling them anonymous | Re-identifiable/linkable | Assess pseudonymization and key management |
| One TTL for all signals | Over-retention or missing evidence | Retention by data class and purpose |
| Deleting only the primary index | Replicas/exports/backups still hold data | Full lifecycle and deletion verification |
| Legal holds with no review date | Indefinite retention | Scope, approver, review/release |
| Using trace sampling for PII protection | Sampled traces still carry PII | Minimize data before sampling |
| Metric labels holding user/request IDs | Cardinality and privacy risks | Bounded dimensions |
| Measuring only ingest bytes | Ignores query/compute/export/ops costs | Full cost model |
| Throttling all telemetry on budget breach | Drops critical signals | Priority/data-class-aware controls |
| Charging entire bill to log-emitting service | Unfair during platform misconfigs | Attribution and shared-cost models |
| Archiving without explaining query delays | Users think data vanished | Tier semantics and restore guidance |
| Non-expiring export links | Copies outlive retention | Artifact TTLs, revocation, audits |
| Sharing `logs.read` role for heap dumps | Process memory exposure | Separate privileged diagnostic operations |
| Caching dashboards without actor scope | Cross-tenant leaks | `no-store` or authorization-aware caches |
| Budgets with no owner | Nobody remediates spikes | Catalog owners and showback |
| Averaging percentiles during rollups | Wrong SLIs/trends | Aggregate histograms properly |
| Warnings with no remediation path | Noise and chronic overruns | Thresholds, owners, remediation guides |

## 24. Pre-Release Checklist for Telemetry Profiles

Before releasing a new template/golden path to developers, verify:

1. **Purpose:** which operational decision does each signal serve?
2. **Inventory:** are producers, schemas, fields, tenants, recipients, and downstream copies documented?
3. **Classification:** are operational, confidential, restricted, personal, and audit data separated?
4. **Minimization:** are unnecessary fields, bodies, and headers excluded?
5. **Source safety:** do loggers, SDKs, RUM, and exception handlers enforce allowlists and leak tests?
6. **Ingest trust:** are workload identity, tenant/service mapping, quarantine, and quotas sound?
7. **Query protection:** do backend authz, projections, exports, and caches share the same scope?
8. **Retention:** are signal/data-class TTLs, clock bases, archives, and backups published?
9. **Deletion/holds:** are deletion workflows, legal holds, releases, and copy verification tested?
10. **Residency:** do ingest, storage, replication, query, and export stay in permitted regions?
11. **Cost model:** are logs, metrics, traces, queries, storage, exports, Collectors, and operations accounted for?
12. **Cardinality:** do label allowlists, series budgets, and enforcement work?
13. **Sampling:** do trace/log policies keep vital signals without pretending to be privacy controls?
14. **Budgets:** do warnings, throttles, critical actions, and exceptions have owners?
15. **Attribution:** are showback/chargeback transparent and fair regarding shared/platform costs?
16. **Lifecycle:** are profile versions, migrations, rollbacks, and decommissions clear?
17. **Evidence:** do tests prove retention, deletion, redaction, access, and cost controls?
18. **DX:** can developers easily see what is collected, how long it stays, what access is needed, and how to cut cost?

### Hands-On Exercise: Telemetry Governance for a Billing Golden Path

The IDP provides `billing-api` and `invoice-worker` in staging and production, plus pull-request preview environments. A release causes three problems: logs quadruple, metric active series surge from `customerId`, and an exception logs a token-like string of unknown validity.

Design the solution:

**A — Data classification:** build an inventory across logs, metrics, traces, RUM, profiles, and audits; specify which fields to drop, mask, HMAC, or gate behind elevated permissions.

**B — Retention:** propose distinct lifecycles for staging logs, production logs, raw metrics, SLO rollups, traces, security audits, heap dumps, and export artifacts. Specify timestamp basis, archiving, backups, and legal holds.

**C — Cost analysis:** estimate rough volume via request rate × log lines/request × average bytes; estimate active series from label dimensions; highlight query/retention/export/Collector costs omitted from raw ingest.

**D — Guardrails:** write a telemetry profile YAML covering allowlists/denylists, retention refs, series budgets, trace sampling profiles, query budgets, and ownership, distinguishing pseudo-schema from live enforcement.

**E — Incident response:** design containment, rotation, scoping, and purging for the suspected leaked token—without claiming all backups are wiped unless verified.

**F — Fair attribution:** allocate showback across service, worker, previews, and shared collectors, accounting for template/platform-driven overhead.

**G — Validation:** design at least twelve tests covering secret leaks, PII, metric cardinality, trace sampling, retention expiry, legal hold/release, replica deletion, export TTLs, cross-tenant queries, caching, query quotas, and budget breaches.

Deliverables should include a **data inventory**, **retention matrix**, **cost model**, **telemetry profile**, **deletion/incident flow**, and **test matrix**. Success means developers have enough telemetry to investigate while clearly knowing **what is collected, who can view it, how long it stays, and which signals consume budget**.

**Managing sensitive data, retention periods, and observability costs is a foundational IDP capability, not cleanup work after backends bloat.** When golden paths minimize data at the source, policies guard ingest and queries, retention and deletion follow clear lifecycles, and budgets tie to owners and operational value, the Platform Team can sustain useful, secure, and affordable observability at scale.
