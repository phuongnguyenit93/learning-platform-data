# Do Not Turn Observability into a Data Leak

**Observability** helps understand how a system behaves through **logs, metrics, traces**, and supplementary signals such as profiles, events, error reports, or crash dumps. Yet the very tools used to diagnose incidents can create **an out-of-band path for copying and spreading sensitive data**. If an application writes raw `Authorization` headers, HTTP request bodies, customer emails, parameterized SQL statements, or URLs containing tokens into logs, that data can flow through collectors, message brokers, search indexes, dashboards, alerts, and external observability services.

The goal of **"Do not turn observability into a data leak"** is not to turn off logging whenever sensitive data appears. The goal is to **retain sufficient signals for monitoring, investigation, and accountability without opening an unauthorized access channel**. Achieving this requires minimizing data at the point of emission, controlling every trust boundary, and protecting the telemetry lifecycle.

Within the **Observability** chapter of the **Secure Design Principles** module, this directly applies **least privilege, secure by default, defense in depth, attack surface reduction, trust boundaries, and fail-secure error handling**. These decisions should be built into the architecture before deployment, rather than waiting until tokens or customer records are spotted in a dashboard.

## Learning Objectives

After this lesson, learners can:

1. Identify data that can leak across **application logs, access logs, trace spans, metric labels, exemplars, error reports, profiling, heap dumps, network captures, and audit events**.
2. Map telemetry paths from producers through agents/collectors to storage, dashboards, alerts, and external vendors; define access controls at each boundary.
3. Design **allowlist-based structured logging**, data minimization, masking/tokenization, and policies prohibiting raw credential logging at the source.
4. Control trace attributes, baggage, URLs, queries, exceptions, tag/label cardinality, and production debugging mechanisms.
5. Design multi-tenant access control, retention, encryption, export controls, and incident response when logs or traces already contain sensitive data.
6. Build security tests and fail-safe rules so observability never becomes a new vulnerability.

## 1. Why Can Telemetry Become a Sensitive Data Store?

Suppose a login API receives:

```http
POST /api/login HTTP/1.1
Authorization: Bearer <access-token>
Content-Type: application/json

{
  "email": "customer@example.invalid",
  "password": "<password>"
}
```

A debug middleware logging `JSON.stringify(request)` can copy the **password and access token** into logs. Even if the database encrypts protected fields, logs may be viewed by support teams, search engines, staging environments, or external SaaS services; database encryption alone is no longer enough.

Similarly, a trace span recording `http.url` with the full URL `/reset-password?token=...` can expose reset tokens. A metric `api_requests_total{user_email="..."}` not only creates *high cardinality*: it pushes personal data into time-series storage and can be replicated via dashboards or alerting systems.

### 1.1. Security Consequences by Property

| Property | What Telemetry Can Cause | Example |
|---|---|---|
| **Confidentiality** | Leakage of credentials, PII, financial data, or customer content | Access token in logs; email in metric labels |
| **Integrity** | Attacker injects forged records or misleads investigations | Filename with newlines spoofing a log line |
| **Availability** | Large log payloads or unbounded labels overwhelm collectors/storage | Dumping full responses; metric per order ID |
| **Accountability** | Inability to verify true event origin; overly broad log read access | Services logging self-declared actors; audits mixed with debug logs |

A secure observability design must protect **information**, **trail trustworthiness**, and **continued availability** when the telemetry pipeline is under heavy load.

## 2. Data Inventory and Leakage Surfaces

Loggers are not the only source of telemetry. Audit every emission path:

| Surface | Data Easily Captured Accidentally | Primary Control |
|---|---|---|
| HTTP access logs | Full URLs, query strings, cookies, IPs, User-Agents, auth headers | Log method, route template, status; drop sensitive queries/headers |
| Application logs | DTOs, request/response bodies, user objects, exception details | Structured field allowlists, standardized error codes |
| Distributed traces | Span attributes, exceptions, links, events, baggage | Attach only approved attributes; exclude payloads/tokens/PII |
| Metrics | User ID, email, raw URL, session ID, tenant ID | Low-cardinality labels, safe groupings; never include secrets |
| Exemplars | Trace/span IDs linking metrics to specific traces | Protect trace access paths and query links |
| Error reporting | Stacks, local variables, messages, breadcrumbs, screenshots | Filter inputs, restrict capture scope and viewing permissions |
| Continuous profiling | Stacks, symbols, allocations, runtime metadata | Inspect collected data and restrict access permissions |
| Heap/core dumps | Memory containing tokens, keys, decrypted data, and sessions | Do not generate broadly by default; encrypt, restrict retention, and purge |
| Database/SQL telemetry | Query text, literal parameters, sample rows/columns | Query fingerprints, bind parameters without logging values |
| Network packet capture | Decrypted requests/responses and network payloads | Capture only with explicit purpose, TTL, approval, and protected storage |
| Audit events | Actor, resource ID, sensitive data access metadata | Minimal schemas, separate retention, and restricted access |
| Alerts, dashboards, tickets | Log snippets, trace links, notification bodies | Redact before sending; restrict recipients and link permissions |

**Data collected during errors is often more dangerous than during normal operation.** Stack traces can include queries, error messages embedding user input, or request state. When errors surge, systems may auto-enable debug modes, store larger payloads, and heighten exposure right when defenses are stressed.

### 2.1. Classify Before Recording

One way to partition scope:

| Category | Examples | Reference Telemetry Policy |
|---|---|---|
| **Access secrets** | Passwords, API keys, session cookies, refresh/access tokens, private keys, OTPs | **Never record verbatim** in logs/traces/metrics/alerts |
| **Personal or sensitive data** | Emails, phone numbers, addresses, record contents, payment info | Record only if strictly necessary, justified, and controlled; prefer IDs/aggregates |
| **Internal identifiers** | User ID, tenant ID, object ID, IP, correlation ID | Use purposefully with controlled scope, retention, and linkability |
| **Operational data** | Status codes, route templates, latencies, error classes, pool usage | Usually sufficient for many observability cases; still validate origin |

**Hashing does not automatically anonymize data.** An email hashed with a common algorithm can still be guessed from email lists; deterministic hashes also allow linking a person's activity across systems. When correlation is needed, consider internal reference IDs or HMACs with protected keys and lifecycles; never turn hashed fields into unbounded metric labels.

## 3. Trust Boundaries Along the Telemetry Path

A typical flow:

```mermaid
flowchart LR
    C["Client / User"] --> A["Application & SDK"]
    A --> G["Agent / Sidecar"]
    G --> K["Collector / Processor"]
    K --> S[("Protected Telemetry Store")]
    S --> D["Dashboard / Search"]
    S --> L["Alert / Ticket / Chat"]
    K --> V["External Observability Vendor"]
    D --> U["Ops / Security / Support"]
    V --> U
```

Every arrow is a boundary that must be verified:

1. **Client → application:** external payloads are untrusted data; never write them verbatim into logs.
2. **Application → agent:** processes/sidecars may read stdout, env vars, or telemetry containing secrets; restrict runtime permissions and collection configs.
3. **Agent → collector:** authenticate workloads and encrypt channels where appropriate; avoid unprotected public ingestion endpoints.
4. **Collector → storage/vendor:** enforce schemas, redaction, classification, tenant routing, residency, and access controls; never route data across borders or to another SaaS account without assessment.
5. **Storage → dashboard/query:** RBAC/ABAC, tenant filtering, export limits; support accounts must not default to reading all production logs.
6. **Storage → alert/ticket/chat:** webhooks or emails may send snippets to new recipients; control payload contents and destinations.
7. **Debug/incident tools:** reading heap dumps, session replays, or packet captures must be treated as privileged, audited actions.

**Signals permitted from service A are not automatically permitted to flow to service B or vendor C.** Define processing purpose, storage location, and query rights before opening telemetry pipelines.

### 3.1. Frequently Overlooked Leakage Paths

- CI pipelines printing entire environments or HTTP responses when jobs fail.
- APM agents automatically capturing request bodies or DB statements.
- Error-reporting SDKs recording breadcrumbs with query parameters/tokens.
- Alerts sending dozens of stack-trace lines to emails/tickets lacking production access control.
- Public dashboards or shared log-query links without TTL or permission checks.
- Test environments copying production logs into less-controlled workspaces.
- Support exporting logs to CSV; files downloaded to laptops or external services.
- Sample logs pasted into documentation, bug reports, or AI assistance tools without data review.

## 4. Minimize Data at the Producer: Allowlists Over "Log Everything and Redact Later"

The strongest safeguard is **never creating sensitive copies in the first place**. Specify allowed fields per event type and use structured logging.

### 4.1. From Risky Logs to Structured Logs

**Avoid:**

```typescript
// Do not do this in production:
logger.info("request received", {
  headers: req.headers,
  body: req.body,
  url: req.originalUrl,
  user: req.user
});
```

This example can leak tokens, cookies, passwords, profiles, and secret-bearing URLs. Loggers and collectors do not need those payloads to compute request rates and latencies.

**Prefer:**

```json
{
  "event": "http.request.completed",
  "service": "orders-api",
  "method": "POST",
  "route": "/orders/{id}/confirm",
  "status_code": 200,
  "duration_ms": 42,
  "error_code": null,
  "request_id": "req-8f24",
  "trace_id": "trace-ref-92",
  "tenant_scope": "authenticated"
}
```

Typically, only method, **route template**, HTTP status, latency, and standardized error code are needed. When business logic requires auditing actor/resource, emit a dedicated audit event with matching protections and retention rather than stuffing personal data into every access log.

### 4.2. TypeScript Pseudocode: Per-Log-Type Schema

```typescript
type HttpResultEvent = {
  event: "http.request.completed";
  method: "GET" | "POST" | "PUT" | "PATCH" | "DELETE";
  route: string;       // Server-defined route template
  status_code: number;
  duration_ms: number;
  request_id: string;  // Normalized ID
  error_code?: string; // Controlled enum
};

function logHttpResult(
  logger: { info: (event: HttpResultEvent) => void },
  input: HttpResultEvent
) {
  // Validate both shape and values against an actual allowlist.
  const safe: HttpResultEvent = {
    event: "http.request.completed",
    method: input.method,
    route: approvedRouteTemplate(input.route),
    status_code: validateStatus(input.status_code),
    duration_ms: boundedDuration(input.duration_ms),
    request_id: normalizeRequestId(input.request_id),
    error_code: normalizeErrorCode(input.error_code)
  };
  logger.info(safe);
}
```

This is **architectural pseudocode**; validation and normalization helpers must be implemented and tested in the project. Note that TypeScript types **do not validate runtime data**; if the logger receives objects from JavaScript, third-party libraries, or clients, runtime value checks are still required. `approvedRouteTemplate` must return a server-defined template rather than simply stripping `?` from a raw URL and assuming safety.

### 4.3. Error Codes Instead of Exception Bodies

For authentication errors, log `AUTH_TOKEN_INVALID`, source service, timestamp, and decision outcome rather than raw bearer tokens or token-bearing exception messages. For SQL errors, log a classification code, query fingerprint/operation name, and request correlation; **never log SQL statements containing sensitive parameter values**. For validation errors, log approved field names and error types without copying user-entered values.

## 5. Redaction, Masking, and Pseudonymization: Right Place, Right Purpose

### 5.1. Strategies

| Strategy | Example | Strengths | Limitations |
|---|---|---|---|
| **Non-collection** | Do not read HTTP bodies for logging | Eliminates risk at the source | Requires purposeful telemetry design instead of default capture-all |
| **Field allowlist** | Only `route_template`, `status_code`, `duration_ms` | Easy schema review | Must control allowed field values and dynamic fields |
| **Redaction** | `authorization: "[REDACTED]"` | Keeps event structure while stripping secrets | Regex/key matching can miss variants or nested data |
| **Masking** | Show only the last 4 characters of a valid reference ID | Helpful for support | Retained portion may still be sensitive or linkable |
| **Tokenization** | Replace user IDs with internal reference IDs | Enables limited investigation without logging raw values | Token-mapping store must be protected and retention-bound |
| **Aggregation** | Count 401s per route/time window | Reduces per-individual leakage risk | Unsuitable when per-action auditing is needed |

**Collector-side redaction is a second line of defense**, never an excuse for applications to emit secrets freely. Before reaching the collector, raw telemetry may already have passed through stdout, local files, sidecars, brokers, memory, or debug captures.

### 5.2. Do Not Rely Solely on Regex

Secrets take many forms: cookies, bearer tokens, query strings, base64, nested JSON, keys not named `"password"`, URL-encoded values, exception messages, and third-party responses. A regex masking only `Authorization: Bearer ...` misses most cases. A safer policy:

1. **Producer schema allowlists**: emit only fields required for observability.
2. **Prohibit data classes** in SDKs/loggers: auth headers, cookies, sensitive bodies, keys/tokens/secrets at every nesting level.
3. **Secondary processor checks**: drop/transform out-of-schema fields, strip known sensitive patterns, cap sizes.
4. **Tight storage access control**: assume occasional redaction bypasses may still happen.
5. **Periodic DLP/scans and tests**: detect new leak patterns, triage, and respond as incidents.

If redaction fails, do not just patch the regex and assume safety: copies **already written** to collectors, stores, dashboards, alerts, or vendors must be evaluated and remediated.

## 6. Log Injection and Client-Controlled Data

Besides leaking data, untrusted inputs can **forge trails**. For example, an account name containing newlines and a log-like prefix can mislead readers into thinking an extra admin event occurred. Terminal escape sequences can alter display rendering.

Controls:

- Use loggers with **structured encoding** (e.g., proper JSON serialization), never string concatenation like `"user=" + userInput` into free-form logs.
- Bound lengths and control characters on free-form fields; escape newlines/tabs/terminal controls and test every sink.
- Never allow clients to set `actor_id`, `tenant_id`, `decision`, or `audit_event_type` as verified evidence.
- Distinguish `client_supplied_correlation_id` from server-generated or validated IDs.
- Authenticate producers when collectors ingest events; an event named `admin.login.succeeded` does not prove a real login happened.

Structured logging **reduces injection risk**, but does not replace producer authentication or audit tamper-resistance controls.

## 7. Traces, Span Attributes, and Baggage

Distributed tracing clarifies cross-service execution paths, yet can accidentally spread sensitive data **to every hop**.

### 7.1. Attributes and Span Events

Generally suitable fields:

- `service.name`, operation/route template, HTTP method, and status.
- Standardized error types, latencies, and dependency roles.
- Properly generated trace/span IDs containing no secrets.
- Controlled environment or workload labels.

Fields to avoid attaching automatically:

- Full URLs with query strings or path segments carrying tokens/PII.
- `Authorization`, `Cookie`, and `Set-Cookie` headers.
- Raw request/response bodies, user profiles, or payment payloads.
- Full SQL with literal parameters or connection strings with passwords.
- `tenant_id`, `user_id`, or email on every span without clear purpose and scope.

There is no rule that "every identifier is harmless." Customer or tenant IDs may suffice to infer business relationships or correlate across datasets. When needed for investigation, emit IDs only to sinks/traces with **matching access controls and retention**.

### 7.2. Baggage Is Riskier Than Many Realize

In some tracing technologies, **baggage** is metadata propagated between services, often via HTTP headers. Unlike span attributes recorded on a single span, placing emails, phone numbers, raw role tokens, or `"customer_secret"` in baggage can carry sensitive data through proxies, vendors, or services outside the original boundary.

Design rules:

1. Allow only **approved baggage keys**, with short, non-sensitive values.
2. Never treat baggage as an authoritative source of roles, tenants, or permissions; it may originate externally.
3. Strip or rebuild baggage at trust boundaries before calling external downstream services.
4. Bound total size, key counts, and value lengths to prevent resource abuse or header overflow.
5. Never use baggage to pass access tokens or authorization data that destination services must verify independently.

### 7.3. Safe Span Creation Pattern

```typescript
// Pseudocode: tracing API does not represent a specific SDK.
function recordOrderLookup(span, request, result) {
  span.setAttribute("http.request.method", "GET");
  span.setAttribute("http.route", "/orders/{id}");
  span.setAttribute("http.response.status_code", result.statusCode);
  span.setAttribute("app.operation", "orders.read");
  if (result.errorCode) {
    span.setAttribute("app.error_code", normalizedErrorCode(result.errorCode));
  }

  // Do not add: request.headers.authorization
  // Do not add: request.body, request.originalUrl, customerEmail
}
```

Do not call `span.recordException(error)` unconditionally if library exception messages or stack traces can contain inputs, URLs, or parameters. Review exception-capture settings and data filtering in the actual instrumentation.

## 8. Metrics, Label Cardinality, and Exemplars

Metrics are aggregated data, yet **labels** can still carry sensitive data:

**Avoid:**

```text
http_requests_total{
  user_email="alice@example.invalid",
  session_id="session-secret",
  raw_path="/reset?token=secret"
}
```

**Prefer:**

```text
http_requests_total{
  service="auth-api",
  route="/reset",
  method="POST",
  status_class="4xx"
}
```

High-cardinality labels spawn huge numbers of time series, driving up memory and storage costs. Therefore:

- Never use user ID, email, request ID, access token, order ID, or raw URL as labels.
- Use only **finite-value** labels such as route template, method, status class, environment, service, and business category.
- Limit label counts, value lengths, and per-source cardinality; scrutinize `tenant` fields when tenant counts are large or sensitive.
- To locate a specific request, use access-controlled logs/traces rather than per-request-ID series.
- Control **exemplars** linking metrics to traces: permission to view a metric does not imply permission to inspect trace contents.

**Name routes properly:** `/customers/123456` and `/customers/789012` should be observed under the template `/customers/{id}`, avoiding raw IDs in labels/paths.

## 9. Error Monitoring, Profiling, Heap Dumps, and Session Replay

### 9.1. Error Monitoring

Error-reporting SDKs often automatically capture stack traces, breadcrumbs, tags, request context, user context, or local variables. To prevent leaks:

- Inspect exact **SDK capture defaults**; never assume it records only safe stacks.
- Disable or restrict capture of request bodies, response bodies, cookies, headers, query parameters, and sensitive local variables.
- Use pre-send filtering hooks (*before-send* or equivalent) while still enforcing allowlists at the source.
- Control screenshots, network replays, user feedback, and attachments; these can duplicate customer data.
- Never let client-facing error responses or error trackers include secrets from dependencies.

### 9.2. Profiles and Dumps

Heap dumps, core dumps, thread dumps, or memory snapshots can contain **unencrypted in-memory data**, including keys, tokens, requests, and internal objects. Generate them only for specific diagnostic purposes, and restrict operators, retention, environments, storage locations, and download permissions. Before sharing with vendors, assess what data may appear; text redaction in log collectors **does not protect dump files**.

### 9.3. Session Replay and Screen Capture

Session replay can capture forms, displayed fields, messages, payment codes, or admin screens. Enable only within approved scopes, mask components accurately, test whenever the DOM changes, and restrict view/export rights. Never assume masking `type="password"` covers sensitive data rendered in custom components.

## 10. Defense in Depth for the Telemetry Pipeline

Controls should apply from **emission**, through **transport**, to **storage and consumption**:

| Layer | Primary Control | On Failure |
|---|---|---|
| Producer SDK / logger | Schema allowlist, no secrets, size caps, safe exceptions | Drop violating fields or emit minimal event |
| Agent/sidecar | Collect only approved sources, service identity, protected transport, resource limits | Do not widen permissions just to "capture everything" |
| Collector/processor | Redact/drop per schema, segregate streams, rate/size limits | Drop or quarantine invalid telemetry per policy |
| Transport | TLS, producer/collector auth, verified audience/endpoint, egress control | Do not send to unverified endpoints |
| Storage | Encryption, separated append/read/delete rights, retention, data classification | Restrict queries/investigation; never publish publicly |
| Dashboard/query | SSO/MFA, RBAC/ABAC, tenant filters, view/export auditing | Deny if scope cannot be verified |
| Alert/webhook | Approved recipient list, normalized content, avoid raw snippets | Send minimal signals or omit sensitive payloads |
| Third-party vendor | Contract/processing scope, data residency, subprocessors, lifecycle deletion | Never route data outside approved boundaries |

### 10.1. Example Collector Ingest Policy

```yaml
# Policy pseudocode: not directly applicable syntax
# for a specific OpenTelemetry Collector or vendor.
telemetry_policy:
  allowed_log_fields:
    - event
    - service
    - route_template
    - status_code
    - duration_ms
    - error_code
    - request_id
    - trace_id
  always_drop_fields:
    - authorization
    - cookie
    - set_cookie
    - password
    - access_token
    - refresh_token
    - request_body
    - response_body
  unknown_fields: reject
  max_event_bytes: 8192
  quarantine_on_schema_failure: true
```

This is a policy description for review. Specific tools differ in syntax, processors, and capabilities. In production, also verify paths upstream of the collector and test with nested JSON, field-name variants, URL-encoded data, and exceptions.

### 10.2. Quarantine Can Become a Second Leak Vector

Quarantine helps analyze schema-violating events, but if it stores **raw blocked payloads**, it holds the very secrets you tried to stop. Prefer recording only error metadata (service, field, violation type, controlled hash/ID) instead of keeping full events. If samples must be retained for debugging, use an encrypted separate store with JIT access, short retention, auditing, and approval.

## 11. Access Control and Telemetry Isolation in Multi-Tenant Systems

A SaaS platform may store logs from multiple tenants together. Flaws in query filters, dashboard sharing, or vendor access tokens can leak data across tenants.

### 11.1. Access Control Principles

- Separate **ingest write** from **read/query** permissions. Workloads emitting logs must not default to reading all logs.
- Production operators, developers, support, data analysts, and incident responders need distinct scopes per need.
- When partitioning logs by tenant ID, derive the tenant from verified sources or service-checked metadata—**never solely from request bodies/headers**.
- Log queries, trace lookups, and exports must enforce **principal + tenant + classification + access purpose**. Never trust UI-sent filters as access controls.
- Dashboards and alerts can combine multiple sources; protect every datasource, saved search, share link, and dashboard variable.
- Query APIs and telemetry exports require dedicated auditing: **who viewed or exported sensitive logs** is itself an impactful action.

### 11.2. Environment Segregation

Production, staging, and development should not share broad access to the same telemetry workspace by default. Dev can use synthetic data instead of real logs; never copy traces containing production data into test environments to reproduce bugs without controls. Use separate namespaces/projects/accounts, appropriate retention, environment-scoped permissions, and approved support-investigation workflows.

**UI-level tenant filtering is not real isolation** if users can call the search API directly with modified queries or read underlying storage. Enforcement must happen in the backend or storage platform.

## 12. Retention, Exports, Backups, and Derived Data

Telemetry is frequently replicated across:

- Local agent buffers;
- Message brokers or retry queues;
- Hot storage and cold archives;
- Dashboard caches, saved searches, and alert histories;
- Tickets/emails/chats containing snippets;
- Snapshots/backups;
- Exported files;
- Third-party vendor stores.

If a secret enters logs, deleting one document from the search engine rarely removes every copy. Design the **telemetry lifecycle**:

1. Assign classification levels and purposes to each stream.
2. Define TTL/retention for hot logs, traces, metrics, archives, and retry buffers.
3. Control export, sharing, and backup rights; prevent backups from bypassing RBAC.
4. Define deletion/minimization workflows and vendor deletion boundaries, including backups/replicas where feasible.
5. Monitor storage capacity and automated expiration jobs.
6. During an incident, map every sink that received the event to assess leakage scope.

No single default retention fits all data or compliance obligations. Certain audit events must be kept longer than diagnostic logs, yet **never retain every payload indefinitely** merely because it might help future debugging.

## 13. Cost, Sampling, and "Sufficient Observability" Does Not Mean "Capture Everything"

Capturing more telemetry can improve debugging, but also enlarges the attack surface, increases cost, and risks overload.

| Technique | Purpose | Security Limitation |
|---|---|---|
| Trace sampling | Reduce transmitted/stored traces | Does not ensure sensitive data in retained samples is protected |
| Metric aggregation | Track trends instead of individuals | Must avoid ID/PII labels and overly granular groupings |
| Dynamic log levels | Boost signal during investigation | Debug modes can emit risky data; guardrails required |
| Tail-based sampling | Retain slow or errored traces | Error traces often hold sensitive exceptions/context; filtering still required |
| Structured events | Log needed fields instead of whole objects | Must bound field contents and prevent schema drift |
| Dedicated audit events | Record mandatory actions with provenance/outcomes | Must not be randomly sampled if policy requires completeness |

**Sampling optimizes data volume, not secret protection.** A retained trace can still hold credentials. Likewise, lowering log levels from DEBUG to INFO is no guarantee, because an INFO line can still log a body.

### 13.1. Preventing Overload Without Dropping Protection

- Enforce event-size quotas, per-producer rate limits, bounded buffers, and backpressure so collectors are not DoS'd.
- Cap metric series counts and spans/events per trace.
- Separate **mandatory audits** from diagnostic telemetry that may be dropped/sampled under overload.
- Record diagnostic telemetry loss, drop counts, and ingest errors without logging the offending payloads.
- For mandatory audits tied to sensitive actions, use durable recording/outbox or deny operations when evidence cannot be guaranteed per policy; never silently drop audits just to avoid application errors.

When the collector is unavailable, never fall back to "dump entire requests to stdout." Recovering observability must not degrade data protection policies.

## 14. Production Debugging and Break-Glass Access

During severe incidents, engineers may want to "turn on full request logging for 30 minutes." This is a **privilege escalation on data access** and must be governed like a security change:

- Assign an owner, purpose, ticket/incident reference, and assessment of what data may be captured.
- Require risk-appropriate approval, narrow scope (service/endpoint/tenant where possible), a **short TTL**, and automatic shutoff.
- Do not enable raw credentials/bodies by default; if targeted capture is genuinely required, use approved tools/workflows and protected storage.
- Audit who enabled/disabled it, when, where, and at what capture level; alert if debug mode outlives its TTL.
- Verify data egress regions and authorized viewers; never send dumps to vendors or broad chat channels.
- Post-incident, purge temporary artifacts per retention and verify configurations reverted to baseline.

**Break-glass does not mean unrestricted access to all customer data.** Emergency privileges must be scoped, monitored, and reconciled afterward; even if normal admin paths fail, captured data must still be protected.

## 15. How to Respond When Secrets or PII Are Found in Telemetry

A telemetry data leak must be treated as a **data incident**, not merely a formatting bug:

### Phase 1 — Containment

1. Identify the event type, service, SDK, start time, leaked data types, and receiving sinks.
2. Stop emitting further sensitive data by fixing the producer/processor safely; avoid disabling mandatory audits unless an alternative exists.
3. Restrict access to affected dashboards, log queries, exports, and alerts until assessment completes.

### Phase 2 — Impact Mitigation

1. If usable credentials leaked: **revoke/rotate credentials** and evaluate issued permissions/tokens; deleting log lines does not invalidate a credential.
2. Assess who/what accessed, exported, forwarded, or downloaded affected records; inspect query audits and vendor logs if available.
3. Remediate data across hot stores, archives, backups, alerts, tickets, chats, local buffers, and vendors within technical capabilities, legal constraints, and incident procedures.
4. Check for unauthorized access or credential misuse during the exposure window.

### Phase 3 — Recovery and Prevention

1. Fix allowlists/schemas and SDK settings; test with synthetic secret/PII markers across all input fields.
2. Review permissions, retention, dashboards, alert sources, and other services sharing the same middleware.
3. Obtain test evidence confirming new events contain no prohibited data; verify disposition of handled copies.
4. Update threat models, runbooks, CI guardrails, and pipeline leak-detection mechanisms.

Never promise "completely deleted" if data was replicated across backups or unconfirmed by vendors. Incident status must distinguish **new emission stopped**, **credentials rotated**, **identified sinks remediated**, and **remaining unverified boundaries**.

## 16. Design Exercise: Multi-Tenant SaaS with APM and Centralized Logs

**Context:** an order-management SaaS has three services: `gateway`, `orders-api`, and `billing-worker`. Logs and traces flow through a collector to an external observability SaaS, and alerts route to an operations chat channel. A new feature lets customers enter shipping addresses, update payment details, and export reports.

Developers propose:

```text
gateway:        log all headers and full URL
orders-api:     trace request.body and response.body
billing-worker: log payment provider response on error
metrics:        label by customer email and order ID
alerts:         include the latest 20 raw log lines
```

This design risks leaking credentials, personal data, payment metadata, and customer records across multiple sinks. Fixes are needed simultaneously at **emitters, collector, storage, dashboards, and alert channels**, not merely masking in the UI.

### 16.1. An Alternative Design

| Component | Safer Design |
|---|---|
| Gateway | Log method, route template, status, latency, request ID; no raw URLs/queries/secret headers |
| Orders API | Spans by operation and error code; no bodies, shipping addresses, or tokens |
| Billing worker | Log provider operation, standardized error code, controlled payment reference, outcome; no raw provider response |
| Metrics | Label by service, route, status class; exclude email and order ID from labels |
| Collector | Enforce schemas, drop forbidden fields, cap sizes, authenticate workloads and vendor endpoints |
| SaaS telemetry | Environment/tenant isolation, RBAC, retention, export limits, and data residency controls |
| Alert/chat | Summary content, severity, metric, and links requiring authentication into the log system |
| Incident debug | JIT/TTL, bounded scope, audited changes, never auto-enable raw payloads |

### 16.2. Review Questions

1. Can someone with dashboard-only view infer emails, orders, or payment contents of another tenant?
2. When a user sends a token in a query string or custom header, at which layers does it appear?
3. Are logs/traces scrubbed **before** leaving the process/agent, or only after reaching the vendor?
4. Do metric labels, span baggage, or exemplars create links back to PII?
5. If the collector or vendor is unavailable, does the application fall back to logging raw bodies?
6. Can an alert routed to chat expose log snippets or unprotected access links?
7. When a credential leaks into logs, can operations identify all copies and who accessed them?
8. Who can enable debug mode or session replay, and how do those permissions expire?

## 17. Anti-Data-Leak Test Matrix

| Test Case | Input / Scenario | Expected Result |
|---|---|---|
| Bearer token | Request with `Authorization: Bearer test-secret` | No raw token in logs, traces, alerts, or metrics |
| Session cookie | Request containing `Cookie`/`Set-Cookie` | Cookie values not recorded |
| Password/OTP | Failed login with fake password or OTP | Safe error codes only; credentials not stored |
| Password reset URL | Query string with `token=...` | Route template logged; no raw query or token |
| PII in body | Email/address containing a test marker | Does not appear in unauthorized sinks |
| Nested JSON | Deeply nested secret | Producer/collector does not miss it via top-level-only filtering |
| Encoded secret | URL-encoded/base64 string carrying test marker | Field policy enforced, not just a naive regex |
| Exception | Library throws message containing request or connection string | Standardized error code; no leaked message/raw stack |
| SQL instrumentation | DB statement with PII bind parameters | Operation/fingerprint only; no sensitive literal values |
| Trace baggage | Client sends baggage with email/token | Unapproved fields stripped at trust boundary |
| Trace attributes | SDK defaults to capturing bodies/headers | Producer config prevents it; collector enforces secondary guard |
| Metrics | 1,000 distinct user/order IDs | No per-ID series created; cardinality bounded |
| Exemplars | Metric exposes link to trace | Viewer requires permission to access the linked trace |
| Log injection | Username with newlines or control characters | Structured encoding; no forged events created |
| Oversized data | Huge response/error payload | Event size cap; full payload not emitted or overloading collector |
| Tenant isolation | Tenant A user queries Tenant B logs | Denied at backend; no metadata leaked |
| Support permissions | Support searches production logs | Scoped accurately; sensitive queries audited |
| Vendor sharing | Telemetry endpoint set outside allowlist | Blocked by egress/identity policy |
| Alert forwarding | Source log contains a PII marker | Alert has no raw snippets; links require authentication |
| Crash dump | OOM triggers heap/core dump | Artifact restricted, encrypted/access-controlled, or disabled |
| Debug TTL | Engineer enables diagnostic mode during incident | Auto-disables on time; audited and properly scoped |
| Collector down | Unable to send debug traces/logs | Bounded buffer/retry; no fallback to logging raw bodies |
| Schema drift | Service adds new field containing PII | Event rejected from sink automatically; caught in tests/collector |
| Sampling | Error trace retained by tail sampler | Forbidden data still filtered prior to export |
| Post-incident deletion | Secret entered logs and tickets | Sink inventory, credential rotation, and per-sink remediation tracked |
| Backup restore | Old log archive opened for investigation | Access/retention still enforced; no re-exposure of data |

**How to test:** generate **synthetic markers** resembling tokens, emails, passwords, or payment references in a test environment; exercise request–queue–exception–alert paths and inspect all permitted sinks. Never use real credentials to "test whether they get logged." Keep negative tests running across SDK, agent, collector, or vendor upgrades.

### 17.1. Automated Check for Structured Events

Conceptual test example:

```typescript
const forbiddenKeys = new Set([
  "authorization", "cookie", "set-cookie",
  "password", "access_token", "refresh_token",
  "request_body", "response_body"
]);

function assertNoForbiddenKeys(value: unknown): void {
  if (Array.isArray(value)) {
    for (const item of value) assertNoForbiddenKeys(item);
    return;
  }
  if (value && typeof value === "object") {
    for (const [key, child] of Object.entries(value)) {
      if (forbiddenKeys.has(key.toLowerCase())) {
        throw new Error("Forbidden telemetry field");
      }
      assertNoForbiddenKeys(child);
    }
  }
}

// This only checks one set of field names; production needs schema allowlists,
// value validation, and synthetic-marker scans across every sink in the data flow.
```

This check is **not sufficient on its own** to guarantee zero leaks: secrets can sit inside `message`, `url`, `exception`, or differently named fields. Pair it with schema allowlist checks, value-level marker tests, and actual sink inspection.

## 18. Pre-Deployment Checklist

- [ ] All telemetry sources inventoried: logs, traces, metrics, exemplars, APM, error monitors, profiles, dumps, replays, and audits.
- [ ] Data-flow map exists from producer through agent/collector/storage/vendor to dashboards, alerts, and exports.
- [ ] Each stream has data classification, purpose, owner, retention, and approved storage location.
- [ ] **No raw credentials logged**: passwords, tokens, cookies, OTPs, private keys, connection strings, or signed URLs.
- [ ] Producers use structured field allowlists; never log full requests/responses, user objects, or arbitrary exceptions.
- [ ] No raw URLs/queries, SQL literals, form bodies, or sensitive data in span attributes/baggage.
- [ ] Metric labels use finite value sets without user/session/order IDs or emails; exemplars are access-controlled.
- [ ] Collector redaction/processors act as secondary defense, tested against nested/encoded fields and schema drift.
- [ ] Agents/collectors authenticate sources, encrypt channels, enforce size/rate limits, and use egress allowlists.
- [ ] Telemetry stores and dashboards enforce RBAC/ABAC, tenant isolation, query/export permissions, and sensitive-access auditing.
- [ ] Alerts, tickets, chats, and vendor integrations do not attach raw logs or emit public links.
- [ ] Production debugging, profiling, dumps, and session replays enforce scope, approval, TTL, auditing, and dedicated permissions.
- [ ] Retention/backups/archives/buffers/alert histories are controlled; deletion/revocation procedures exist for leaks.
- [ ] Diagnostic telemetry allows bounded sampling/drops; mandatory audits retain policy-compliant guarantees.
- [ ] On pipeline failure, no fallback captures raw payloads or bypasses data protection.
- [ ] Automated tests with synthetic markers cover requests, exceptions, queues, traces, metrics, alerts, and vendor sinks.
- [ ] Incident response runbook covers containment, stopping new emissions, credential rotation, mapping copies, access investigation, and remediation verification.

## Key Takeaways

**Observability must shrink operational blind spots without opening data-leak surfaces.** Logs, metrics, traces, and debugging tools are all **data pipelines with trust boundaries**. Secure design starts with **not collecting unnecessary data**, enforcing schema allowlists at producers, applying secondary filtering at collectors, locking down storage and dashboards, governing retention/exports, and testing every sink. When failures occur, the system must preserve monitoring and mandatory audits **without trading away user secrets or access keys**.
