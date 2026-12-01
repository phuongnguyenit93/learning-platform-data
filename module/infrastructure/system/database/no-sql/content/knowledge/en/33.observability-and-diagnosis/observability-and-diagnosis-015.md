# Controlling Sensitive Data, Cost, and Retention for Logs and Traces

A Java application uses MongoDB for orders, Redis for caching, and Cassandra for event streams. One day p99 spikes sharply. Operations switches on `DEBUG` logging and records request bodies, raw MongoDB queries, Redis keys, stack traces, HTTP headers, and all span attributes. They identify the unindexed query—yet post-incident review discovers access tokens and customer home addresses sitting inside logs, storage bills surging severalfold, and months-long retention of `DEBUG` logs mixed right alongside audit records.

This is a **telemetry data governance** problem, not merely choosing a logging framework. Logs, traces, metrics, database profilers, and audit records are all **data assets with distinct purposes, owners, sensitivity classifications, costs, and retention lifetimes**. They can duplicate personal data and secrets outside your primary database; deleting a business record from MongoDB does not automatically erase copies that flowed into observability backends.

This lesson belongs to the **Observability and Diagnosis** chapter of the **NoSQL Database** module. We will design observability rich enough to investigate slow queries, cache misses, replication lag, timeouts, and data defects while strictly bounding sensitive fields, cardinality, ingest/index/storage costs, retention periods, and access control. Numerical retention, sampling, and cost figures in examples are **illustrative only**, not legal mandates or universal presets.

## 1. Four Signal Classes Cannot Share One Policy

| Signal | Core Question | Example | Risk |
|---|---|---|---|
| **Application log** | How did a processing step execute or fail? | `order.read.failed`, `DB_TIMEOUT` | Easily captures raw DTOs, exceptions, PII |
| **Distributed trace** | Which hops did a request cross, and where did it wait? | API → Redis → MongoDB | Span attributes, baggage, and URLs leaking secrets/PII |
| **Metric** | How are aggregate trends behaving over time? | p99, QPS, retry count | Label cardinality explosion, per-user tracking |
| **Audit / security record** | Who performed what action, on what scope, and when? | `AccessPolicyChanged` | Needs tamper resistance, tight ACLs, dedicated retention |
| **Database profiler / diagnostics** | Which queries incurred heavy execution paths? | `COLLSCAN`, high `keysExamined` | Query literals, raw keys, internal schema names |

Never retain `DEBUG` cache-hit logs for 180 days merely because permission-change audit logs need long retention. Conversely, never randomly sample 1% of security audit events merely because sampled traces suffice for latency tuning.

## 2. Telemetry Data Flow from Application to Storage

~~~mermaid
flowchart LR
    API["Java API"] --> L["Structured logs"]
    API --> T["OpenTelemetry spans"]
    DB["NoSQL database"] --> P["Slow-query diagnostics"]
    CACHE["Redis"] --> M["Cache metrics"]
    L --> C["Collector / processors"]
    T --> C
    P --> C
    M --> C
    C --> H["Hot searchable store"]
    C --> A["Restricted audit / archive"]
    H --> D["Dashboard / alerts / incidents"]
    A --> GOV["Retention / access audit"]
~~~

Places where copies of sensitive data frequently hide:

- Application and database driver loggers.
- Container `STDOUT` buffers and node log agents.
- Local collector memory queues and disk spools.
- Intermediate message brokers.
- Backend log/trace stores and search indexes.
- Alerts sent to email, chat channels, and pagers.
- CSV exports, bug tickets, dashboard screenshots, and notebooks.
- Archives, snapshots, backups, and disaster-recovery replicas.

**Setting a 7-day retention index on the backend never means data vanishes after 7 days across the pipeline.** Inventory every producer, hop, replica, and sink.

## 3. Classify Data Before Collecting It

| Class | Examples | Handling Direction |
|---|---|---|
| Secrets / credentials | Passwords, API keys, session cookies, JWTs, private keys | Never collect; if exposed, treat as credential compromise and rotate |
| Direct PII | Emails, phone numbers, full names, home addresses | Ban by default; collect minimal strictly scoped fields only |
| Indirect PII | IP addresses, user IDs, device IDs, tenant-resource IDs | Govern according to re-identification linkability |
| Financial / highly sensitive | Payment instruments, bank accounts, contracts | Never log raw payloads; enforce strict policy |
| User content | Messages, notes, text blobs, photo metadata | Never log full request/response bodies by default |
| Internal infrastructure | DB URIs, private hostnames, topology details | Restrict access and strip embedded credentials |
| Operational telemetry | Error codes, durations, query shapes, result counts | Generally safe under controlled schemas |
| Correlation IDs | Trace IDs, span IDs, operation IDs | Enforce access control, validation, and bounded retention |

Hashing an email address does not automatically anonymize it: over predictable input domains, attackers run rapid dictionary reversals. Even seemingly harmless pairs can identify individuals once joined with timestamps and resource paths.

## 4. Purpose and Data Minimization Govern Every Field

Before adding a single log or trace field, answer:

1. Which **investigative question** does it help answer?
2. Can you replace raw values with **operation type, query shape, bucketed size, counts, elapsed duration, or safe error codes**?
3. Who needs access? Is it tenant-scoped? What clearance must viewers hold?
4. How will this field be indexed, transmitted, retained, and deleted?
5. Does extra storage/index cost fit the event's frequency?

Hazardous log:

~~~json
{
  "event": "register.failed",
  "email": "person@example.com",
  "password": "my-secret",
  "requestBody": {
    "address": "user's private address",
    "token": "token-value"
  }
}
~~~

Safer alternative:

~~~json
{
  "event": "account.create.failed",
  "service": "account-api",
  "operation": "account.create",
  "errorCode": "DUPLICATE_IDENTITY",
  "durationMs": 38,
  "traceId": "4cf0..."
}
~~~

No personal data appears in the second record, yet `traceId` still merits access controls and bounded retention because it links multiple telemetry records together.

## 5. Source Minimization Beats Post-Hoc Scrubbing

Three designs:

~~~text
A. Log full body -> Collector -> attempt regex redaction of emails/tokens.
B. Serialize body -> regex mask -> emit.
C. Emit only event, operation, duration, errorCode, traceId.
~~~

**Design C wins** because raw sensitive fields never enter the pipeline at all. Design A exposes unredacted payloads across networks, host agents, and disk spools before scrubbing runs. Design B hinges precariously on regexes catching every nested field, stack trace, encoding variant, and newly added DTO field.

Collector-side redaction still helps as a **defense-in-depth safety net**, never as your primary privacy boundary.

## 6. Structured Logging: Record Events, Not Stories Stuffed with Payloads

Avoid free-form strings:

~~~text
Order order-101 of person@example.com failed
with mongodb://user:pass@internal-host and query {"email":"..."}.
~~~

Use a stable schema:

~~~json
{
  "timestamp": "2026-11-14T10:00:00Z",
  "severity": "WARN",
  "event": "order.read.failed",
  "service": "order-api",
  "dependency": "mongodb",
  "operation": "find",
  "errorCode": "DB_TIMEOUT",
  "durationMs": 752,
  "retryAttempt": 2,
  "traceId": "9b0f..."
}
~~~

Structured JSON enables filtering on `errorCode` and `operation` cleanly without brittle regex parsing. **Still, JSON is not inherently safe:** attaching a raw customer DTO as a JSON field leaks PII just as badly.

## 7. Java: Allowlist-Based Logging

Conceptual Java/SLF4J example emitting strictly approved fields:

~~~java
public OrderView readOrder(String orderId) {
    long startNs = System.nanoTime();
    try {
        OrderView result = repository.read(orderId);
        long ms = (System.nanoTime() - startNs) / 1_000_000L;
        log.info("event=order.read.completed dependency=mongodb"
                + " outcome=ok durationMs={}", ms);
        return result;
    } catch (DatabaseTimeoutException e) {
        long ms = (System.nanoTime() - startNs) / 1_000_000L;
        log.warn("event=order.read.failed dependency=mongodb"
                + " errorCode=DB_TIMEOUT durationMs={}", ms);
        throw e;
    }
}
~~~

Notice zero logging of `orderId`, raw request payloads, domain objects, or MongoDB filters. Production code should use structured key-value logger APIs and trace context propagation rather than concatenating into message text. Whenever an entity identifier truly is required for triage, classify its sensitivity and use controlled correlation/tokenized handles.

## 8. Java Logging Anti-Patterns to Ban

~~~java
log.debug("request={}", requestDto);
log.info("customer={}", customerDocument);
log.error("query failed: {}", mongoFilter.toJson(), e);
log.error("database connection failed for uri={}", connectionString);
~~~

Any DTO or document serialized via `toString()` or JSON codecs grows silently over time—one new `email` or `accessToken` field immediately leaks into logs without anyone touching logging statements.

Replace them with bounded operation names, normalized query shapes, and diagnostic counts like `keysExamined`, `docsExamined`, and `returnedCount`.

## 9. Stack Traces and Exception Messages Carry Sensitive Data Too

Even a simple line:

~~~java
log.error("Unexpected database error", exception);
~~~

can print connection URIs, inline query literals, or raw HTTP responses inside driver exception messages. Policies should enforce:

- Emit only allowlisted `errorCode` and safe exception class names on normal log paths.
- Gate full stack traces behind strict access control and shortened retention.
- Keep driver debug flags that print full commands with values turned off.
- Run collector scrubbing over exception attributes as backup defense.
- Unit-test that wrapping library exceptions never leak credentials.
- Never trust regex scrubbing as 100% foolproof.

**Treat exception strings as untrusted input rather than dumping them raw into broad-access logs.**

## 10. Log Levels Are Not Access Controls

| Level | Good Use | What to Avoid |
|---|---|---|
| `ERROR` | Operation failures with safe error codes | Raw payloads, secrets |
| `WARN` | Dependency latency spikes, retries, recoverable issues | Flooding identical errors thousands of times/sec |
| `INFO` | Service lifecycle state transitions, deploys | Logging every healthy `GET` better tracked by metrics |
| `DEBUG` | Tightly scoped, time-boxed diagnostics | Leaving enabled across production indefinitely |
| `TRACE` | Deep temporary instrumentation when strictly approved | Uncontrolled mirroring of requests and DB records |

Never flip production from `INFO` to unbounded `DEBUG` just to chase a stubborn incident. Any **dynamic debug toggle** needs an owner, ticket, allowlisted fields, automatic TTL expiry, and cost guards.

## 11. Distributed Traces Should Map Paths, Not Mirror Data

A request trace:

~~~text
GET /orders/{orderId}
  -> authorize
  -> Redis GET cache
  -> MongoDB find
  -> serialize response
~~~

answers:

- Did time go to Redis or MongoDB?
- Which query triggered repeated retries?
- Which backend shard stalled?
- Did cache misses surge origin traffic?
- Did timeouts happen on networking or connection pool acquisition?

You never need the entire order document or customer PII inside spans to answer any of those questions.

## 12. OpenTelemetry Attribute Allowlists

Safe policy-approved examples:

~~~text
service.name = order-api
db.system.name = mongodb
db.collection.name = orders
db.operation.name = find
app.cache.result = miss
app.retry.attempt = 2
app.error_code = DB_TIMEOUT
~~~

Ban automatic capture of:

~~~text
http.request.header.authorization
http.request.body
db.connection_string
db.query.text containing customer email
enduser.email
payment.cardNumber
user.password
~~~

Auto-instrumentation defaults evolve across OpenTelemetry semantic convention versions; always audit **what attributes your real SDK and collector actually emit** rather than trusting sample defaults.

## 13. Span Names and URLs Commonly Leak PII

Never emit:

~~~text
GET /users/person@example.com/profile
GET /orders/order-101
db.find(customer.email=person@example.com)
~~~

Prefer parameterized route templates and normalized operations:

~~~text
GET /users/{userId}/profile
GET /orders/{orderId}
mongodb.find.orders
~~~

Parameterized route templates prevent PII leaks *and* eliminate span-name cardinality explosions across unique emails or order IDs.

## 14. Baggage Needs Even Stricter Rules Than Span Attributes

Telemetry baggage propagates across network hops, downstream services, and external trust boundaries. Never place:

- JWTs, tokens, or API keys.
- Emails, phones, or street addresses.
- Raw tenant/customer payloads.
- Internal metadata unnecessary for downstream correlation.

Trace context is strictly for correlation—**never treat baggage as proof of identity or authorization**. Never authorize tenant access based on an inbound trace header or baggage key.

## 15. Head Sampling

Suppose 100,000 traces/s with 10% head-sampling probability:

\[
N_{\text{sampled}}\approx100{,}000\times0.1=10{,}000\ \text{traces/s}
\]

Benefit: trims telemetry volume and network transfer right at the edge, reducing collector load.

Trade-off: at request start, the sampler does not yet know whether the request will turn slow or error out, so rare tail bugs can get dropped. Consistent parent-based sampling propagation is required to preserve complete distributed spans.

Always maintain dedicated **unsampled metric counters** across 100% of traffic—never estimate total outages off sampled trace counts alone.

## 16. Tail Sampling

Tail sampling lets collectors retain:

~~~text
Traces with ERROR status.
Traces with duration > threshold.
A small baseline sample of healthy traces.
~~~

Because collectors buffer active spans until trace completion, heavy spikes can cause:

- Collector OOMs or dropped partial traces.
- Trace splits if spans from one `traceId` hit different collector instances without trace-ID routing.
- Incomplete traces under timeouts.
- Collector CPU/latency overhead during sampling evaluation.

Monitor buffered-trace counts, decision latency, dropped spans, and exporter queues alongside explicit collector memory/CPU budgets.

## 17. Trace Sampling Differs from Log Sampling

Illustrative per-signal collection policy:

| Signal | Collection Strategy |
|---|---|
| Healthcheck passes | Metrics only—skip per-hit `INFO` logs |
| Redis cache hits | Counters/histograms instead of logging every hit |
| Unexpected cache misses | Rate-limited / sampled event logs |
| Slow DB queries | Diagnostic summary with safe query shape |
| Critical `ERROR`s | Safe structured error logs with log-storm rate caps |
| `DEBUG` diagnostics | Narrowly scoped and time-boxed |
| Audit / security-critical | Complete durable capture per audit contract—never random sampling |

Never slap one uniform 1% sampler across `INFO` logs, distributed traces, and mandatory compliance audit events.

## 18. High-Cardinality Metric Labels Explode Costs

Good low-cardinality metric:

~~~text
db_request_duration_seconds{
  service="order-api",
  operation="find",
  collection="orders",
  outcome="ok"
}
~~~

Bad high-cardinality metric:

~~~text
db_request_duration_seconds{
  orderId="order-101",
  customerEmail="person@example.com",
  requestId="req-900"
}
~~~

Every unique label tuple spawns a brand-new time series—ballooning memory, index size, and query latency while leaking customer identifiers. High-cardinality request IDs belong in authorized logs and trace exemplars, never metric labels.

## 19. Cardinality Multiplication

Suppose a metric carries:

~~~text
region: 4 values
operation: 8 values
outcome: 5 values
tenantId: 20,000 values
~~~

Theoretical upper bound:

\[
4\times8\times5\times20{,}000=3{,}200{,}000
\]

Drop `tenantId`:

\[
4\times8\times5=160
\]

Not every combination occurs in practice, yet one unbounded label still multiplies active series by orders of magnitude. When per-tenant diagnostics are truly needed, serve them via governed queryable logs/traces with dedicated retention and cost budgets.

## 20. Query Shapes Instead of Query Literals

Dangerous raw NoSQL queries in logs:

~~~javascript
db.users.find({ email: "person@example.com" });
db.orders.find({ customerId: "customer-9", status: "PAID" });
~~~

Safer diagnostic summary:

~~~json
{
  "dbSystem": "mongodb",
  "operation": "find",
  "collection": "users",
  "queryShape": "email_eq",
  "durationMs": 112,
  "indexName": "email_unique",
  "keysExamined": 1,
  "docsExamined": 1,
  "resultCount": 1
}
~~~

A query shape captures predicate/filter/sort structure with zero literal user values. Even collection and index names may need access controls in sensitive environments.

## 21. MongoDB Profiler and Diagnostic Logs

MongoDB profiling and verbose diagnostic settings expose slow queries, plans, and query shapes depending on version, config, and operation.

Before enabling on production:

1. Verify **exact fields logged by the profiler** and whether literal filter values appear.
2. Enable `slowms` thresholds or `sampleRate` instead of profiling 100% of commands.
3. Limit strictly to an approved scope and time window.
4. Restrict read permissions on `system.profile` and profiler logs.
5. Verify capped collection sizing, retention, and log-shipper forwarding.
6. Confirm safe summary stats (`keysExamined`, `docsExamined`, plans) suffice.
7. Disable elevated profiling immediately post-incident and verify reset state.

Never assume `explain` or profiler outputs are automatically PII-free—query filters still carry user literals unless sanitized.

## 22. Redis `MONITOR` and Key Privacy

Redis `MONITOR` streams every executed command with full arguments and imposes heavy server overhead. Whenever keys contain emails or tokens, raw `MONITOR` dumps PII directly.

Prefer:
- Hit/miss ratios, latency, memory, and eviction metrics.
- `SLOWLOG` governed by length/latency policy.
- App instrumentation logging command types and sanitized key namespaces.
- Tightly bounded, approved sampling only during critical incidents.

Never leave `MONITOR` running in production or paste raw command streams into shared tickets.

## 23. Cassandra Query Tracing

Cassandra query tracing illuminates coordinator/replica hops, latencies, and tombstone counts per version/config, while incurring non-trivial overhead and sensitive metadata exposure.

When debugging:
- Target specific slow query shapes only.
- Bound trace probability and active duration strictly.
- Avoid printing raw partition keys if they embed customer PII.
- Enforce cleanup/TTL on `system_traces` tables.
- Watch latency and I/O impact while active.

Seeing high scanned tombstones diagnoses the performance flaw—you rarely need raw column values.

## 24. DynamoDB / Managed NoSQL Telemetry

Managed NoSQL engines hide internal storage buffers, yet applications still safely instrument:
- Operation names (`GetItem`, `Query`, etc.).
- Latency, throttling rates, and retry counts.
- Consumed capacity in appropriate aggregate/bucket views.
- SDK timeouts and safe error codes.
- Access-controlled table aliases.
- Attempt counts per request.

Never log complete `GetItem`/`PutItem`/`UpdateItem` payloads or user-identifying partition keys merely to compensate for opaque managed internals.

## 25. Connection Strings Frequently Embed Credentials

Never log raw connection URIs:

~~~text
mongodb://username:password@db.internal/commerce
redis://:password@cache.internal:6379
~~~

Log safe aliases instead:

~~~json
{
  "dependency": "mongodb",
  "clusterAlias": "commerce-primary",
  "errorCode": "CONNECTION_TIMEOUT"
}
~~~

Even internal hostnames and topology layouts can be confidential. Use safe aliases in diagnostics and manage credentials solely via secret managers. Any raw connection URI appearing in logs is a live credential-leak incident requiring rotation—not merely a line to delete.

## 26. Masking, Tokenization, Hashing, and Encryption

| Technique | Meaning | Limitation |
|---|---|---|
| Masking | Hides part of a field (`p***@example.com`) | Partial fields can still identify users |
| Random token | Swaps value via vault lookup table | Requires securing and scaling the mapping store |
| Unsalted plain hash | Deterministic digest with no secret key | Vulnerable to fast dictionary attacks |
| Keyed HMAC | Controlled deterministic correlation via secret key | Requires key lifecycle management; still linkable PII |
| Encryption | Protects confidentiality from unauthorized readers | Keyholders can decrypt; does not anonymize |
| Omit completely | Zero copy emitted | Trade-off: omits granular entity details |

Sample correlation token:

~~~text
token = HMAC(secretKey, tenantScope + ":" + customerId)
~~~

Enforce domain separation per purpose, versioned key rotation, strict ACLs, and re-identification reviews—and never log `secretKey` itself. **Pseudonymized telemetry can still qualify as personal data** under privacy rules.

## 27. Multi-Layer Defense-in-Depth Redaction

~~~mermaid
flowchart TD
    S["Instrumentation source"] --> A["Field allowlist"]
    A --> C["Collector: drop/redact/transform"]
    C --> R["Route by data class"]
    R --> H["Operational hot store"]
    R --> AU["Audit/restricted archive"]
    H --> TTL["Index lifecycle"]
    AU --> GOV["Retention/legal hold/access audit"]
~~~

Processing order matters critically:

~~~text
If raw data -> Vendor A -> scrubbed at Vendor B,
Vendor A already ingested and stored the raw data.
~~~

Test redaction rules against tricky variants:
- Mixed-case `Authorization` headers.
- Nested JSON arrays and objects.
- URL query parameters.
- Multi-line exception messages.
- Base64-encoded tokens.
- Auto-emitted fields from SDKs and drivers.
- OpenTelemetry span events and baggage.
- Untrusted user input slipping into operation names.

Every regex redactor has false negatives; **strict allowlist emission at the source** remains your strongest safeguard.

## 28. Never Clone Full Input and Subtract "Sensitive" Fields

Fragile denylist pseudo-code:

~~~text
safe = copyAll(request)
delete safe.password
delete safe.email
emit(safe)
~~~

Tomorrow someone adds `request.accessToken`—and it starts streaming into logs immediately.

Prefer strict allowlisting:

~~~text
safe = {
  event: approvedEventName,
  operation: approvedOperation,
  outcome: approvedOutcome,
  errorCode: approvedErrorCode,
  durationMs: measuredDuration,
  traceId: validatedTraceId
}
emit(safe)
~~~

Validate even allowlisted fields so arbitrary user input never becomes an unbounded event name or metric label.

## 29. Log Cost Breakdown

Total cost model:

\[
C_{\mathrm{total}} =
C_{\mathrm{ingest}} +
C_{\mathrm{index}} +
C_{\mathrm{hotStorage}} +
C_{\mathrm{archive}} +
C_{\mathrm{query}} +
C_{\mathrm{egress}} +
C_{\mathrm{collector}} +
C_{\mathrm{operations}}
\]

Depending on your backend, billing weights ingest bytes, event counts, indexed field cardinality, GB-months stored, query scans, archive rehydration, and cross-AZ/region egress.

**Cutting raw bytes rarely cuts bills proportionally** when pricing includes fixed tiers, replication factors, per-query fees, or high-cardinality index surcharges. Verify against real billing drivers.

## 30. Raw Log Ingest Calculation Example

Assume:

~~~text
20,000 requests/second
2 log records/request
1.5 KB (decimal)/record
~~~

Events per second:

\[
E=20{,}000\times2=40{,}000\ \mathrm{events/s}
\]

Raw throughput:

\[
40{,}000\times1.5\ \mathrm{KB/s}
=60{,}000\ \mathrm{KB/s}
=60\ \mathrm{MB/s}
\]

Sustained over 24 hours:

\[
60\times86{,}400=5{,}184{,}000\ \mathrm{MB/day}
\]

roughly **5.184 TB/day raw** (decimal units)—before counting compression, indexing expansion, replica copies, archiving, or peak traffic spikes.

Adding just one chatty `INFO` log line per request generates massive cost on high-QPS services.

## 31. Storage Footprint and Retention Formula

Simple footprint estimate:

\[
S_{\mathrm{retained}} \approx
D_{\mathrm{day}}\times T_{\mathrm{days}}\times F
\]

Where:
- \(D_{\mathrm{day}}\): daily data volume retained after filtering/sampling.
- \(T_{\mathrm{days}}\): retention days.
- \(F\): empirical factor combining compression, index overhead, and replicas.

Illustrative example:

~~~text
100 GB/day ingested/retained
14 days hot searchable
Storage factor F=1.4
~~~

Gives:

\[
100\times14\times1.4 = 1{,}960\ \mathrm{GB}
\]

**1.4 is purely illustrative**, not a universal constant. Note also that many observability vendors charge primarily on ingest volume even with short 3-day retention.

## 32. Trace Volume Calculation Example

Assume:

~~~text
10,000 requests/s
12 spans/request
900 bytes/span
5% head sampling
~~~

Expected retained spans:

\[
10{,}000\times12\times0.05 = 6{,}000\ \text{spans/s}
\]

Raw volume:

\[
6{,}000\times900=5.4\ \mathrm{MB/s}
\]

At flat load over 24 hours:

\[
5.4\times86{,}400=466{,}560\ \mathrm{MB/day}
\]

roughly **466.56 GB/day raw** (decimal). Real pipelines vary with span counts per trace, tail-sampling buffers, dropped spans, and collector metadata.

## 33. Sampling Does Not Replace Payload Size Caps

Even a 1% sampled trace can explode if one span carries:
- Tens of thousands of span events.
- Huge multi-kilobyte attributes.
- Full SQL/NoSQL payloads.
- Full HTTP headers.
- Unbounded user identifiers.

Enforce hard limits on:
- Max attributes, events, and links per span.
- Max string length per attribute.
- Max log line bytes.
- Max baggage size.
- Collector queue/RAM caps.
- Indexed dimension caps.

Sampling lowers **how many traces** ship; **data minimization** governs **what sits inside each trace**.

## 34. Purpose-Driven Retention Matrix

Illustrative table (**not legal compliance advice**):

| Data Class | Purpose | Illustrative Retention | Access Control |
|---|---|---|---|
| `DEBUG` diagnostics | Short-term active triage | 1–3 days | Incident responders scoped by ticket |
| `INFO`/`WARN` operational logs | Recent operations | 7–14 days | Relevant on-call engineers |
| Sampled traces | Latency and hop analysis | 3–14 days | Authorized SREs/developers |
| Slow-query summaries | Index and query tuning | 14–30 days | Database/platform engineers |
| Aggregated metrics | SLOs and capacity planning | 30–90 days (with rollups) | Operations |
| Security / audit events | Compliance and action trails | Per policy/regulation | Restricted auditors |
| Incident evidence | Formal postmortem records | Case duration / hold + review | Time-boxed access |

Assign every telemetry dataset an explicit **owner, classification, purpose, TTL, and verified deletion pipeline**. Never assume vendor default retention policies satisfy your governance rules.

## 35. Hot Searchable Retention Differs from Archives and Backups

Example lifecycle:

~~~text
Hot searchable log index: 7 days
Archive object store: 30 days
Backup snapshots: 14 days
Collector disk spool: a few hours max
~~~

You cannot claim `"logs vanish after 7 days"` if archives and snapshots keep copies for weeks after hot indexes roll off.

Remember deletion from indexes and object stores is often asynchronous across TTL sweeps, compaction, and storage lifecycle policies. Verify **actual end-to-end deletion** across every storage hop.

## 36. Sample Dataset Policy Declaration

~~~yaml
dataset: order-api-operational-logs
purpose: incident-diagnostics
owner: platform-observability
classification: internal-restricted
allowedFields:
  - timestamp
  - severity
  - event
  - operation
  - dependency
  - errorCode
  - durationMs
  - traceId
hotRetentionDays: 7
archiveRetentionDays: 0
accessRole: production-oncall-reader
samplingPolicy: "by event class"
deletionPolicy: "lifecycle + verification"
~~~

This conceptual policy schema documents governance (not vendor config); real production policies add security/privacy sign-off, data residency boundaries, tenant isolation, and legal-hold hooks.

## 37. Keep Diagnostic Logs Separate from Audit Logs

Permission-change audit events need:
- Verified actor/role.
- Exact action and resource scope.
- Timestamp and outcome.
- Tamper resistance, access auditing, and guaranteed completeness.
- Retention aligned with legal/contractual obligations.

Slow-DB `DEBUG` diagnostics need:
- Query shape, duration, and safe `errorCode`.
- Aggressive sampling/throttling.
- Short TTL.
- Zero raw request bodies or personal identities.

**Complete auditing never requires archiving raw passwords or PII payloads.** Record authoritative audit facts cleanly instead of dumping entire payloads.

## 38. Retention, Legal Holds, and Right to Erasure

Legal holds preserve specific forensic records while privacy erasure requests demand removing user personal data. Never reconcile these by keeping `"immutable logs holding raw PII forever."`

Better patterns:
- Keep direct PII out of long-lived telemetry altogether.
- Separate revocable identity lookup mappings from immutable operational event facts.
- Use scoped tokenization or cryptographic erasure controls where valid.
- Bind legal holds to named owners, narrow scopes, and review deadlines.
- Automate lifecycle deletion across hot indexes, archives, and backups.
- Log proof of erasure completion without duplicating erased PII.

Consult legal/compliance teams for regional retention rules rather than guessing fixed day counts.

## 39. Access Control and Multi-Tenant Isolation

When one telemetry store holds logs across tenants, filtering by `?tenantId=` in the UI **is not authorization**—users can tamper with URLs or query APIs.

Enforce:
- Backend RBAC/ABAC evaluated on every query execution.
- Physical or logical tenant isolation per index, dataset, or policy.
- Separate permissions for bulk CSV/JSON downloads and exports.
- Zero public unauthenticated dashboards showing production telemetry.
- Matching strictness on cold archives as on hot searchable stores.
- Audit trails on searches and exports.
- Never treating knowledge of a `traceId` as authorization to read it.

An engineer on call for one product tier does not automatically need read access to every tenant's data.

## 40. Break-Glass Access

Urgent investigations occasionally justify temporarily elevated access:

~~~text
Incident ticket
Role-based approval
Time-limited elevation
Action/export auditing
Automatic expiration
Post-incident review
~~~

Never drop unauthenticated share links to raw stack traces or log dumps into public channels. Treat trace URLs as locators only; the backend must enforce caller permissions on every load.

## 41. Encryption and Secret Management

Across the telemetry pipeline:

~~~text
App -> Agent -> Collector -> Broker -> Backend -> Archive
~~~

enforce:
- TLS encryption in transit on every hop.
- Encryption at rest across disks, indexes, archives, and backups.
- KMS/secret-manager integration with key rotation.
- Least-privilege agent/collector export tokens.
- Controlled external vendor forwarding.
- Encrypted collector disk spools.
- Restricted backup access and key lifecycle management.

Encryption **never replaces data minimization or RBAC**: authorized users decrypting over-collected logs still see unnecessary PII.

## 42. Auditing Telemetry Access

Audit high-risk observability actions proportionally:
- Exporting millions of log records.
- Querying security/audit datasets.
- Granting break-glass production trace access.
- Modifying retention policies or legal holds.
- Disabling redaction rules.
- Turning on wide `DEBUG` logging.
- Minting observability platform API tokens.

Audit records capture actor, action, dataset, outcome, ticket, and timestamp—without mirroring raw sensitive query criteria like searched user emails or tokens.

## 43. Indexing Costs and High-Cardinality Fields

Not every retained field belongs in a search index.

Balanced design:
- Index: `service`, `environment`, `event`, `operation`, `severity`, `errorCode`.
- Retain non-indexed (with ACLs): safe stack fingerprints, bounded trace IDs.
- Omit completely: passwords, tokens, request bodies.
- Ban from metric labels: `requestId`, `orderId`, `userEmail`, `traceId`.

Indexing burns RAM, disk, CPU, and query latency; tune indexed schemas to actual investigation filters rather than indexing everything automatically.

## 44. Log Storms During Retries

When MongoDB hits timeouts:

~~~text
One API request
Three retries
Five ERROR logs each
Collector retries export
~~~

Log volume explodes at the exact moment infrastructure is weakest.

Mitigations:
- Collapse attempts into `retryCount` summaries.
- Use metric counters for repetitive transient errors.
- Rate-limit repetitive diagnostic warnings per error class.
- Keep representative detailed traces rather than identical floods.
- Enforce bounded exporter queues.
- Prioritize critical audit and SLO-impacting logs over noisy chatter.

Never drop critical audit events blindly under load—enforce priority and completeness per signal class.

## 45. Backpressure Inside Observability Pipelines

~~~text
Application exporter queue full
Collector memory high
Backend ingest throttled
Retry buffers growing
Records dropped
~~~

Monitor telemetry pipeline health explicitly:
- Generated, accepted, rejected, and dropped logs/spans.
- SDK exporter queue depth.
- Collector CPU/memory usage.
- Retry delays and oldest buffered record age.
- Backend ingest throttling.
- Partial/truncated trace counts.
- Unshipped mandatory audit counts per policy.

Never block live business threads synchronously on telemetry sinks so a logging outage never takes down checkout APIs. Operational diagnostics generally use **bounded async queues with explicit drop/fail-open semantics**, whereas mandatory audits follow strict durable/fail-closed policies.

## 46. Fail Open vs. Fail Closed?

**Diagnostic logs:**

~~~text
Backend unavailable -> drop or buffer within tight bounds;
business APIs keep serving as permitted by domain rules.
~~~

**Mandatory audit logs:**

~~~text
Cannot durably record required audit -> fail closed or route to
verified durable local spool per security contract.
~~~

No single rule fits both; separate operational debugging from legal/compliance audit obligations cleanly.

## 47. Collector Disk Spools Have Retention Too

Collectors spooling failed batches to disk for retry store real telemetry bytes locally. Enforce:
- Maximum spool size (bytes) and max age.
- Volume encryption and strict OS file permissions.
- Immediate purge once acknowledged downstream.
- Bounded retry budgets.
- Explicit DLQ retention limits.
- Graceful handling of full disks or crashes.
- Monitoring confirming spools drain and never linger past policy.

Claiming `"7-day backend TTL"` breaks if a wedged collector spool keeps old PII sitting on node disks for weeks.

## 48. Alerts, Tickets, and Chat Messages Create Extra Copies

Bad alert payload:

~~~text
Slow MongoDB query for person@example.com,
filter={"email":"person@example.com"}, token="...".
~~~

Clean alert payload:

~~~text
order-api: MongoDB find p99 above SLO.
collection=orders
queryShape=tenant_eq_status_eq
traceLink=restricted-observability-url
~~~

Guard trace links behind RBAC/SSO. Never ship raw PII or credentials into chat tools, email threads, or bug trackers where access scopes are far wider than the database.

## 49. Time-Boxing Dynamic `DEBUG` Logging

Controlled procedure:

1. Attach an incident ID and specific falsifiable hypothesis.
2. Target one narrow service/operation—never `"all tenants everywhere."`
3. Restrict to explicitly allowlisted diagnostic fields.
4. Obtain peer/lead approval and log an audit entry.
5. Set a hard auto-expiring TTL (e.g., 15 minutes).
6. Watch QPS, ingest rates, collector queues, and DLP alerts continuously while active.
7. Confirm log level reverted cleanly at expiry.
8. Purge any temporary diagnostic exports per schedule.

**`DEBUG` mode is never permission to capture raw credentials.**

## 50. Linking Logs and Traces Safely via Correlation IDs

~~~json
{
  "event": "db.query.slow",
  "service": "order-api",
  "dependency": "mongodb",
  "operation": "find",
  "queryShape": "tenant_eq_createdAt_range",
  "durationMs": 380,
  "traceId": "9b0f...",
  "spanId": "5f21..."
}
~~~

`traceId` joins log records to sampled spans while retained. Even when a trace wasn't sampled, safe summary logs remain useful on their own. **Never put `traceId` on Prometheus metric labels**, since every request generates a unique value.

## 51. Safe MongoDB Diagnostics Example

~~~json
{
  "event": "db.query.slow",
  "dbSystem": "mongodb",
  "collection": "orders",
  "operation": "find",
  "queryShape": "tenant_eq_status_eq_createdAt_range",
  "indexUsed": "tenant_status_createdAt",
  "keysExamined": 50000,
  "docsExamined": 18000,
  "returnedCount": 20,
  "durationMs": 310
}
~~~

This immediately reveals excessive key/document scanning without storing `tenantId`, order lists, or raw filter values. Guard internal index/collection names where schema secrecy matters.

## 52. Safe Redis Diagnostics Example

~~~json
{
  "event": "cache.operation",
  "cacheSystem": "redis",
  "command": "GET",
  "cacheNamespace": "product-summary",
  "result": "miss",
  "durationMs": 8,
  "sourceFallback": "mongodb"
}
~~~

Pair with hit/miss ratios, eviction counts, expirations, memory, Redis command latency, and origin QPS. Ban raw Redis keys whenever keys embed customer emails/IDs, and never log cached values.

Track routine cache hits via **metric counters**, never emitting per-hit `INFO` logs.

## 53. Safe Cassandra Diagnostics Example

~~~json
{
  "event": "db.query.slow",
  "dbSystem": "cassandra",
  "table": "events_by_account",
  "queryShape": "partition_eq_time_range",
  "consistency": "QUORUM",
  "durationMs": 190,
  "tombstonesScannedBucket": "1k-10k"
}
~~~

Favor bucketed counts and normalized query shapes over raw partition keys. Correlate with per-node repair/compaction metrics and replica latency rather than printing event payloads.

## 54. Safe DynamoDB Diagnostics Example

~~~json
{
  "event": "dynamodb.operation",
  "operation": "Query",
  "tableAlias": "user-preferences",
  "outcome": "throttled",
  "retryCount": 2,
  "durationMs": 420,
  "consumedCapacityBucket": "1-5"
}
~~~

Policies and API semantics vary across use cases, yet item values, signing credentials, and raw partition keys never belong in standard logs.

## 55. Data Deletion Across the Observability Stack

Handling a user erasure request may touch:

~~~text
Hot log index
Trace backend
Archived object storage
Collector disk spools
Data warehouse exports
Backup snapshots
Alert / chat / ticket copies
Metric exemplars or labels
~~~

Execution workflow:
1. Inventory all datasets and owners.
2. Locate matching copies across every storage hop.
3. Evaluate overlapping legal holds or statutory retention obligations.
4. Execute deletion or cryptographic erasure per policy.
5. Verify completion at *every* sink—not merely the hot search UI.
6. Record completion proof without copying erased raw PII.

Keeping PII out of telemetry at the source shrinks erasure work dramatically.

## 56. DLP / Secret Scanning Is a Supporting Safety Net

Scanners flag email regexes, JWT-like prefixes, credential URIs, and card-like digit patterns. However:
- Scanners produce both false positives and false negatives.
- Encoded or custom-formatted secrets evade signatures.
- Deep nested objects and attachments slip past partial parsers.
- Scanners themselves must run strictly inside trusted boundaries.
- Many sensitive attributes carry zero obvious regex signature.

Combine **source allowlists, integration leak tests, automated DLP scanning, and rapid incident response**—never treat a clean scan report as proof zero leakage occurred.

## 57. Metrics Governing Telemetry Cost and Retention Health

| Metric | Question Answered |
|---|---|
| `ingest_bytes_per_day` | Which dataset is driving billing surges? |
| `log_events_per_second` | Is a log storm firing right now? |
| `avg_event_size` | Did raw payloads creep into logs? |
| `span_count` (exported/dropped) | Is trace sampling dropping spans silently? |
| `indexed_field_cardinality` | Are index dimensions exploding? |
| `active_metric_series` | Is label cardinality multiplying series? |
| `hot_storage_bytes` | Live hot search footprint |
| `archive_bytes` / age | Cold retention compliance |
| `deletion_queue_age` | Are erasure/TTL sweeps lagging? |
| `collector_queue_depth` | Is the pipeline backing up? |
| `ingest_rejections` | Is the backend rate-limiting telemetry? |
| `sensitive_data_detection_count` | Are DLP checks catching leaked fields? |
| `debug_mode_active_count` | Was a temporary `DEBUG` toggle left on? |
| `telemetry_access_exports` | Who is exporting bulk telemetry? |

Never embed the leaked token or user ID itself onto the leakage-detection metric's labels.

## 58. Runbook: Access Token Discovered in Logs

1. Stop the leak source immediately (roll back deploy or patch instrumentation).
2. Identify token type, privilege scope, exposure window, and blast radius.
3. Revoke and rotate the leaked token and any linked credentials per security policy.
4. Lock down access to affected logs, archives, exports, and alert/chat copies.
5. Audit collector spools, backends, cold archives, tickets, and third-party forwarders.
6. Execute deletion/quarantine per incident and privacy procedures.
7. Review access/export audit logs for signs of unauthorized exfiltration.
8. Add leak-regression tests and strict allowlist rules.
9. File formal security incident reporting per policy.

**Deleting a log line without revoking the token leaves the exposed secret completely active.**

## 59. Runbook: Unexpected Telemetry Cost Spike

Suppose daily ingest leaps from 50 GB/day to 2 TB/day:

1. Break down volume by service, environment, severity, and event type.
2. Separate `events/sec` growth from `average bytes/event` growth.
3. Check active `DEBUG` toggles, retry loops, and uncapped exception floods.
4. Hunt newly added large fields or accidental full payload logging.
5. Check indexed field explosions and metric label cardinality.
6. Check duplicate log shipping or collector retry duplication.
7. Throttle or sample low-value chatter per policy.
8. Protect mandatory security audits and critical alerts from drops.
9. Reconcile storage, retention tiers, and budgets.
10. Add anomaly alerts on ingest volume growth and new schema fields.

Never drop all `ERROR` logs blindly mid-outage when on-call needs them to recover.

## 60. Runbook: Missing Trace After an Incident

Possible causes:
- Head sampling skipped the request.
- Collector/exporter dropped spans under backpressure.
- Backend rejected or throttled ingest.
- Short trace TTL expired.
- Cold archive restoration needed.
- Cross-service trace context propagation broke mid-hop.
- Application logs forgot to print the matching `traceId`.

Improvements:
- Keep clean, safe summary error logs for major incident classes.
- Pair tail sampling with strict resource caps.
- Keep 100% unsampled error/latency metrics.
- Track dropped and partial trace counts.
- Maintain approved, time-boxed incident-evidence capture modes.

Never bump trace retention to 365 days permanently over one missed trace.

## 61. End-to-End Governance Design Workflow

~~~mermaid
flowchart TD
    A["Business/incident questions"] --> B["Classify signals & fields"]
    B --> C["Allowlists & privacy review"]
    C --> D["Sampling, cardinality, size caps"]
    D --> E["Estimate volume & costs"]
    E --> F["RBAC, encryption, tenant isolation"]
    F --> G["Retention + archives + erasure"]
    G --> H["Pipeline monitoring & drills"]
    H --> I["Periodic real-data reviews"]
~~~

Concrete steps:
1. List real operational and investigative questions first.
2. Assign the minimal best-fit signal class (metric vs. log vs. trace vs. audit).
3. Define strict allowlisted schemas per dataset.
4. Block secrets and unneeded PII right at producers.
5. Match sampling policies to each signal class.
6. Set hard cardinality and event-size budgets.
7. Model ingest, indexing, hot storage, archive, query, and egress costs.
8. Define retention, named owners, and RBAC per tier.
9. Enforce collector caps, encrypted disk spools, and drop metrics.
10. Govern exports, alerts, archives, and backups identically.
11. Drill simulated token leaks, log storms, and collector outages.
12. Review real volume, costs, and leaks continuously.

## 62. Common Misconceptions

| Misconception | Consequence | Reality |
|---|---|---|
| JSON logs are automatically safe | Tokens and PII still hide in JSON fields | Enforce field allowlists |
| Temporary `DEBUG` is harmless | Peak traffic explodes ingest volume | Scope narrowly and time-box |
| Regex scrubbing catches everything | Nested/encoded secrets leak past | Minimize at the source |
| Plain email hashes anonymize users | Trivially reversed by dictionary | Tokenize safely / privacy review |
| `traceId` proves user identity | Correlation ID is not AuthZ | Enforce independent RBAC/ABAC |
| Baggage stays inside one service | Propagates across trust boundaries | Ban secrets/PII from baggage |
| `db.query.text` is always safe | Often embeds literal user values | Emit normalized query shapes |
| MongoDB profiler contains zero PII | Can record literal command filters | Audit config/version carefully |
| Redis `MONITOR` is free | Heavy CPU impact plus raw keys/args | Avoid in prod; govern strictly |
| Cassandra tracing belongs on 100% | Heavy latency/storage tax | Sample narrowly by target shape |
| `orderId` is a handy metric label | Unbounded cardinality explosion | Keep IDs in authorized logs/traces |
| Head sampling captures all errors | Rare errors get discarded early | Keep full metrics + tail sampling |
| Tail sampling never drops errors | Overloaded collectors drop buffers | Monitor dropped-span telemetry |
| 7-day hot index means 7-day deletion | Archives, backups, spools remain | Govern the full lifecycle |
| TTL deletes physical bytes on the dot | Async cleanup/compaction lags | Verify end-to-end deletion |
| Audit logs must mirror full payloads | Massive breach & storage risk | Capture authoritative audit facts |
| Dropping logs on backend outage is always right | Legal audits may require fail-closed | Define per-signal failure policies |
| Collectors hold zero persistent data | Disk retry spools hold copies | Encrypt and enforce spool TTLs |
| Alerts aren't data storage | Slack/email/tickets store permanent copies | Sanitize notifications |
| Encryption replaces RBAC | Permitted readers still see PII | Combine encryption + RBAC + minimization |
| Sampling shrinks every bill linearly | Fixed fees/indexes/queries scale differently | Model vendor billing accurately |
| Indexing every field aids search | Multiplies RAM, storage, and ingest bills | Index only real query fields |
| Ingest equals generated events | Drops, sampling, and retries skew totals | Track generated vs. dropped vs. ingested |
| Turning on cluster-wide `DEBUG` is fastest | Triggers PII leaks, costs, and outages | Use targeted time-boxed diagnostics |
| Deleting the log line closes a secret leak | Exposed tokens stay valid | Revoke and rotate immediately |
| Privacy applies only in production | Staging often copies prod snapshots | Govern every environment |

## 63. Practice Exercises

### Exercise 1 — Field Classification

Given: `email`, `orderId`, `traceId`, `password`, `errorCode`, `db URI`, `indexName`, `durationMs`, `IP`, `customerAddress`, `sourceVersion`. Classify risk level, decide allowlist vs. tokenize vs. ban, and justify each choice.

### Exercise 2 — Fixing Java Logging

A service logs raw `requestDto` and `customerDocument`. Rewrite using an allowlisted structured event and describe an automated test ensuring newly added DTO secrets never enter logs.

### Exercise 3 — Exception Embedding a DB URI

An exception message embeds `mongodb://user:password@db`. How do you preserve dependency, `errorCode`, and `traceId` without exposing credentials? Draft the response runbook if leaked already.

### Exercise 4 — Query Shapes

Replace MongoDB `email`/`customerId` literal filters with normalized query shapes plus `keysExamined`, `docsExamined`, `indexUsed`, and `duration`. Why does index diagnosis stay fully effective?

### Exercise 5 — Trace Spans

Design a MongoDB `find` span with safe attributes and a parameterized route template. Contrast clean span names against raw request paths.

### Exercise 6 — Baggage

A team injects JWTs and user emails into OpenTelemetry baggage for cross-service tracking. Analyze the risks and design a safer context mechanism.

### Exercise 7 — Cardinality

A metric defines `region` (4), `operation` (8), `status` (5), and `tenantId` (20,000). Compute theoretical time-series count and redesign low-cardinality labels.

### Exercise 8 — MongoDB Profiler

Someone proposes enabling 100% MongoDB profiling for 30 days. Design a safe policy covering `slowms`, sampling, scope, ACLs, retention, and literal checks.

### Exercise 9 — Redis Diagnostics

When Redis p99 climbs, why is `MONITOR` risky? Design a safe metrics, `SLOWLOG`, and governed sampling plan instead.

### Exercise 10 — Cassandra Tracing

A partition/time-range query scans excessive tombstones. Pick safe diagnostic fields pinpointing the bottleneck without emitting raw PII partition keys.

### Exercise 11 — DynamoDB Throttling

Design safe logs for throttled `Query` calls capturing retries, latency, table aliases, capacity buckets, and outcomes with zero raw item values.

### Exercise 12 — Head Sampling

100,000 traces/s at 10% head sampling. Compute expected traces/s and explain why rare failures still vanish.

### Exercise 13 — Tail Sampling

Design a tail-sampling policy prioritizing errors and slow tails while listing required collector memory, timeout, and drop metrics.

### Exercise 14 — Log Sampling vs. Audit Completeness

Someone proposes 1% sampling across *all* telemetry including security audits. Why does that break governance? Separate completeness requirements by signal.

### Exercise 15 — Ingest Math

20,000 req/s, 2 logs/req, 1.5 KB each. Compute events/s, MB/s, and TB/day in decimal units.

### Exercise 16 — Storage Math

100 GB/day, 14-day retention, storage factor 1.4. Compute total footprint; compare 7 vs. 30 days and list billing dimensions omitted from the simple formula.

### Exercise 17 — Trace Math

10,000 req/s, 12 spans/req, 900 bytes/span, 5% head sampling. Compute retained spans/s and raw GB/day.

### Exercise 18 — Cost Modeling

Build a comprehensive model spanning ingest, indexing, hot storage, archives, queries, egress, collectors, and ops. Which billing lines calibrate it?

### Exercise 19 — Retention Matrix

Propose separate retention durations for `DEBUG`, `INFO`, sampled traces, slow-query summaries, metrics, and audits, naming owners and deletion verification checks.

### Exercise 20 — Multi-Tenant Log Isolation

A log UI filters `tenantId` solely via URL parameters. Design backend RBAC/ABAC and cross-tenant negative access tests.

### Exercise 21 — HMAC Correlation Tokens

Correlate incidents per customer without logging clear IDs. Design HMAC tokenization specifying key scoping, rotation, and retention.

### Exercise 22 — Redaction Pipeline

Apps ship raw HTTP bodies downstream where collectors later strip emails. List every hop already exposed to raw data and fix producer emission.

### Exercise 23 — DLP Scanning

Write leak test cases covering `Authorization` headers, nested JSON, connection strings, and base64 tokens. Why does a clean scan still never prove zero PII?

### Exercise 24 — Alert Payloads

An alert leaks raw MongoDB email filters. Rewrite it using query shape, p99, access-controlled trace links, and RBAC rules.

### Exercise 25 — Exposed Access Token Incident

An access token is spotted in 3-day-old logs. Draft a full runbook covering source shutdown, revocation/rotation, copy hunting, archive cleanup, and access audits.

### Exercise 26 — Cost Explosion

Daily ingest jumps from 50 GB to 2 TB. Diagnose event counts, mean event bytes, retry loops, `DEBUG` switches, duplicate shipping, and index inflation.

### Exercise 27 — Collector Outage

Collectors fail for 30 minutes. Contrast bounded fail-open queues for `DEBUG` logs against durable guarantees for mandatory security audits.

### Exercise 28 — Time-Boxing Debug Mode

Design a 15-minute scoped `DEBUG` workflow specifying tickets, approvals, allowlists, cost caps, and automatic expiry.

### Exercise 29 — User Data Erasure

A user requests erasure after PII flowed into hot logs, traces, archives, ticket exports, and backups. Map inventory, policy exceptions, erasure actions, and verification.

### Exercise 30 — Missing Trace Investigation

A `traceId` is absent two days post-incident. Disambiguate sampling, exporter drops, TTL expiration, cold archival, and broken context propagation.

### Exercise 31 — Complete Observability Governance Plan

Architect telemetry for `Java API + MongoDB + Redis + Cassandra + OpenTelemetry`, specifying signal taxonomy, allowlists, query shapes, sampling, cardinality caps, cost estimates, retention tiers, RBAC, encryption, tenant isolation, deletion lifecycles, and collector failure modes.

### Exercise 32 — Critiquing a Flawed Architecture

A proposed spec states:

~~~text
Log every MongoDB command and response body.
Attach userEmail to spans and metric labels.
Enable DEBUG across all tenants for 30 days.
Ship raw logs to Vendor A, redact later at Vendor B.
Retain hot indexes 365 days without checking backups.
Allow viewing any trace via raw URL alone.
Block application logger calls infinitely when the telemetry backend goes down.
~~~

Identify every flaw and risk, then replace them with a policy that delivers **high diagnostic clarity, strict data minimization, budgeted costs, clear retention ownership, and safe API behavior under telemetry failures**.

---

**Conclusion:** Logs, traces, metrics, and database profilers are not harmless technical metadata—they are **replicated copies of operational NoSQL data** carrying distinct lifecycles, linkability risks, billing footprints, and access boundaries. Strong governance begins by **excluding unneeded secrets, PII, and raw payloads at the source**, emitting structured events and normalized query shapes, enforcing strict OpenTelemetry span/attribute allowlists, keeping baggage clean, and bounding sampling and cardinality deliberately. Cost models must include ingest, indexing, hot storage, archives, queries, and collector overhead; retention policies must account for hot indexes, cold archives, collector spools, backups, and exported alert copies alike. **Never blur mandatory security audits with `DEBUG` diagnostics**, and gate every deep diagnostic toggle behind scope, TTL, approval, and budget guardrails. Reliable observability accelerates NoSQL root-cause analysis without becoming a data breach vector or causing a secondary operational outage.
